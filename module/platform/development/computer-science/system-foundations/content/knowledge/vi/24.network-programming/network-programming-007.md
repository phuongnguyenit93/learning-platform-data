# Bộ đệm gửi, nhận, áp lực ngược và giới hạn dữ liệu đang chờ

Một máy chủ có thể nhận dữ liệu nhanh hơn tốc độ ứng dụng xử lý. Một client có thể tạo request nhanh hơn tốc độ mạng truyền đi. Nếu hệ thống chỉ tiếp tục nhận và xếp dữ liệu vào hàng đợi, bộ nhớ sẽ tăng cho đến khi tiến trình hoặc máy chủ cạn tài nguyên. Nếu hệ thống loại bỏ dữ liệu tùy tiện, kết nối có thể lỗi hoặc ứng dụng mất thông tin. Vì vậy, lập trình mạng cần quản lý **buffer gửi, buffer nhận, hàng đợi ứng dụng và áp lực ngược (backpressure)** như những phần của cùng một thiết kế.

Khi dùng TCP, kernel duy trì các hàng đợi gửi và nhận cho từng socket. Buffer gửi giữ dữ liệu đang chờ truyền hoặc chờ được xác nhận; buffer nhận giữ byte đã đến nhưng ứng dụng chưa đọc. TCP dùng cửa sổ nhận (receive window) để báo cho phía gửi biết lượng dữ liệu nó có thể nhận thêm. Nếu ứng dụng đọc chậm, buffer nhận đầy dần, cửa sổ nhận thu hẹp và cuối cùng có thể về zero; bên gửi phải giảm hoặc tạm dừng gửi theo cơ chế flow control.

UDP không có cơ chế flow control và retransmission tích hợp như TCP. Nếu ứng dụng nhận không kịp, datagram có thể bị drop khi hàng đợi socket đầy. Vì vậy, hệ thống UDP cần tự thiết kế pacing, giới hạn queue, cơ chế phản hồi hoặc chính sách bỏ gói phù hợp.

**Buffer lớn không tự làm mạng nhanh hơn.** Buffer quá nhỏ có thể làm đường truyền không được sử dụng hết; buffer quá lớn có thể giữ dữ liệu chờ quá lâu, tăng latency và tạo bufferbloat. Thiết kế tốt phải giới hạn lượng dữ liệu đang chờ ở cả ứng dụng và kernel, đo throughput cùng tail latency, và tạo backpressure trước khi bộ nhớ tăng không kiểm soát.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt buffer trong ứng dụng, thư viện, kernel socket và thiết bị mạng.
2. Mô tả đường đi của dữ liệu qua TCP send buffer, receive buffer và NIC.
3. Giải thích ý nghĩa của SO_SNDBUF, SO_RCVBUF và cách Linux báo kích thước buffer.
4. Phân biệt socket buffer với TCP receive window, congestion window và hàng đợi của ứng dụng.
5. Giải thích TCP flow control và cách cửa sổ nhận tạo áp lực ngược tới sender.
6. Phân biệt hành vi buffer và drop của UDP với TCP.
7. Xử lý partial send/recv, EINTR, EAGAIN và EWOULDBLOCK trên socket non-blocking.
8. Thiết kế bounded queue, high/low watermarks và chính sách backpressure.
9. Ước lượng buffer cần thiết bằng bandwidth-delay product (BDP).
10. Nhận diện bufferbloat và đánh đổi giữa throughput, latency, memory footprint.
11. Giới hạn dữ liệu đang chờ theo từng kết nối và toàn máy chủ.
12. Quan sát socket queue, socket memory, TCP/UDP drop và network throughput trên Linux.
13. Thiết kế benchmark và xử lý sự cố khi sender/receiver không theo kịp nhau.

## 1. Các tầng buffer trong đường truyền mạng

### 1.1. Buffer của ứng dụng

Ứng dụng thường có queue riêng trước khi gửi dữ liệu và sau khi nhận dữ liệu. Ví dụ, một server có thể nhận request từ socket, đưa request vào work queue rồi giao cho worker xử lý.

Buffer ứng dụng giúp tách tốc độ mạng khỏi tốc độ xử lý nghiệp vụ. Nhưng nếu queue không giới hạn, client có thể tiếp tục đẩy request vào trong khi worker đã quá tải. Khi đó RAM tăng theo số request chờ và latency tăng theo độ dài queue.

Một queue ứng dụng nên có giới hạn rõ:

- Số message tối đa.
- Tổng số byte tối đa.
- Kích thước message tối đa.
- Thời gian chờ tối đa.
- Giới hạn riêng từng client và giới hạn toàn server.

Giới hạn theo byte thường quan trọng hơn giới hạn theo số message, vì một message có thể nhỏ vài chục byte hoặc lớn nhiều megabyte.

### 1.2. Buffer của thư viện và runtime

Một số thư viện mạng, TLS stack hoặc runtime có buffer riêng. Ví dụ, TLS có thể giữ record đang được mã hóa/giải mã; runtime async có thể giữ task queue hoặc buffer pool.

Các buffer này nằm ngoài socket buffer của kernel. Tăng SO_SNDBUF không làm queue của ứng dụng hoặc TLS tự động tăng theo. Ngược lại, queue ứng dụng lớn có thể tiêu thụ nhiều RAM ngay cả khi socket buffer nhỏ.

### 1.3. Kernel socket send buffer

Với TCP, dữ liệu gửi qua send()/write() thường được kernel nhận vào bộ đệm gửi của socket. TCP stack quản lý byte chưa được xác nhận, segment hóa dữ liệu, điều khiển truyền lại và phối hợp với congestion control.

Send buffer có thể chứa dữ liệu chưa gửi được vì cửa sổ hoặc congestion window chưa cho phép, dữ liệu đang chờ ACK và các cấu trúc kernel phục vụ quản lý packet. Bộ nhớ kernel tính cho socket còn bao gồm overhead của packet/metadata, không chỉ payload byte.

### 1.4. Kernel socket receive buffer

Dữ liệu nhận được kernel giữ trong các hàng đợi socket cho đến khi ứng dụng gọi recv()/read() lấy ra. Với TCP, đây là byte stream đã được sắp thứ tự và kiểm tra theo giao thức. Với UDP, queue giữ các datagram riêng biệt.

Nếu ứng dụng không đọc đủ nhanh, receive queue tăng. Khi TCP receive buffer gần đầy, TCP giảm advertised receive window để sender điều chỉnh tốc độ. Với UDP, datagram đến khi queue đầy có thể bị drop.

### 1.5. Buffer và queue ở NIC

Network interface card (NIC) có receive/transmit descriptor ring và buffer DMA. Driver, NAPI/interrupt processing và kernel network stack cùng quản lý dữ liệu vào/ra.

NIC ring không giống socket buffer. NIC ring đầy có thể gây drop trước khi packet tới socket; socket receive queue đầy gây drop ở tầng socket. Chẩn đoán cần xác định drop xảy ra ở tầng nào.

### 1.6. Sơ đồ đường đi dữ liệu

~~~text
Ứng dụng gửi
    │
    ▼
Application output queue
    │ send()/write()
    ▼
TCP socket send buffer
    │ TCP/IP stack, congestion control
    ▼
qdisc / NIC transmit queue
    │ DMA
    ▼
Network
    │
    ▼
NIC receive ring / driver
    │
    ▼
IP/TCP processing
    │
    ▼
TCP socket receive buffer
    │ recv()/read()
    ▼
Application input queue
    │
    ▼
Worker / business logic
~~~

Mỗi tầng có giới hạn và cách báo lỗi riêng. Backpressure có hiệu quả khi được truyền ngược từ worker tới application input, rồi tới TCP receive window hoặc giao thức điều khiển phía gửi.

## 2. TCP send buffer và ý nghĩa của send()

### 2.1. send() không có nghĩa dữ liệu đã tới ứng dụng bên kia

Khi send(fd, data, length, 0) trả về số byte dương, kết quả thường chỉ cho biết kernel local đã chấp nhận số byte đó để xử lý gửi. Nó không chứng minh:

- Dữ liệu đã rời NIC.
- Dữ liệu đã tới host đích.
- TCP phía nhận đã ACK.
- Ứng dụng phía nhận đã gọi recv().
- Ứng dụng phía nhận đã xử lý hoặc lưu dữ liệu.

TCP ACK xác nhận dữ liệu đã được TCP stack phía nhận tiếp nhận theo giao thức; ACK cũng không chứng minh ứng dụng đã xử lý message. Nếu cần xác nhận nghiệp vụ, ứng dụng phải có response/ack ở tầng giao thức.

### 2.2. Partial send

send() có thể trả về ít byte hơn số byte yêu cầu. Điều này bình thường, đặc biệt với socket non-blocking hoặc khi buffer/queue không còn đủ chỗ.

Ứng dụng phải ghi nhớ offset đã gửi và tiếp tục phần còn lại. Nếu bỏ qua giá trị trả về, phần cuối message có thể bị mất.

### 2.3. Send buffer đầy

Với socket blocking, send() có thể chờ cho đến khi có chỗ hoặc điều kiện gửi thay đổi. Với socket non-blocking, thao tác có thể trả -1 và errno là EAGAIN hoặc EWOULDBLOCK.

Không nên xử lý bằng cách lặp liên tục gọi send khi vẫn chưa có chỗ; cách đó tạo busy loop và tiêu tốn CPU. Hãy chờ socket writable bằng poll, epoll hoặc cơ chế event loop tương ứng.

### 2.4. TCP Send-Q

Trong ss, Send-Q của kết nối TCP established thường phản ánh dữ liệu đang chờ được phía bên kia xác nhận theo cách công cụ báo. Nó không đồng nhất với tổng queue ứng dụng và cũng không phải dung lượng tối đa của send buffer.

Nếu Send-Q tăng kéo dài, có thể sender đang tạo dữ liệu nhanh hơn tốc độ ACK/đường truyền, receiver bị giới hạn cửa sổ, congestion control giảm tốc độ hoặc đường mạng có vấn đề. Cần xem thêm RTT, retransmission, congestion window và ứng dụng có tiếp tục enqueue dữ liệu hay không.

### 2.5. TCP giữ thứ tự byte, không giữ ranh giới message

TCP là byte stream. Một lần send không tương ứng một lần recv. Phía nhận có thể nhận một phần message, nhiều message gộp chung hoặc các đoạn byte có kích thước khác nhau.

Ứng dụng cần framing như length-prefix, delimiter có escaping hoặc fixed-size record. Parser cũng phải có giới hạn độ dài frame để một peer không thể khai báo message khổng lồ rồi khiến server cấp phát bộ nhớ vô hạn.

## 3. TCP receive buffer và flow control

### 3.1. Receive-Q

Với kết nối TCP established, Recv-Q trong ss thường biểu thị số byte đã nhận nhưng chưa được ứng dụng đọc khỏi socket. Nếu Recv-Q liên tục tăng, ứng dụng có thể đang đọc chậm hoặc bị nghẽn ở tầng xử lý sau khi đọc.

Với socket đang LISTEN, Recv-Q có ý nghĩa khác: số kết nối đang chờ accept trong hàng đợi accept đã hoàn tất; Send-Q thường biểu thị giới hạn backlog theo cách ss báo. Đừng dùng cách diễn giải Recv-Q của socket established cho listening socket.

### 3.2. TCP advertised receive window

TCP receiver quảng bá receive window (rwnd) để cho sender biết lượng dữ liệu bổ sung mà nó có thể nhận. Khi ứng dụng đọc dữ liệu khỏi socket, chỗ trống trong receive buffer được giải phóng và cửa sổ có thể mở rộng.

~~~text
Ứng dụng đọc chậm
       │
       ▼
TCP receive buffer tăng dần
       │
       ▼
Free space giảm
       │
       ▼
Advertised receive window thu hẹp
       │
       ▼
Sender giảm lượng dữ liệu được phép gửi
~~~

Đây là TCP flow control. Nó bảo vệ receiver khỏi bị sender làm tràn buffer.

Advertised receive window không đơn giản là giá trị SO_RCVBUF trừ đi Recv-Q. Kernel còn tính overhead của packet, vùng nhớ đã dùng và các quy tắc TCP/window scaling; vì vậy không nên suy ra rwnd chính xác chỉ từ một socket option hoặc một con số queue.

### 3.3. Zero window

Nếu receive buffer không còn chỗ, receiver có thể quảng bá cửa sổ bằng zero. Sender tạm dừng gửi dữ liệu mới và dùng cơ chế persist/zero-window probe để kiểm tra khi nào receiver mở cửa sổ lại.

Zero window là dấu hiệu receiver không thể nhận thêm dữ liệu tại thời điểm đó. Nó không nhất thiết là lỗi mạng; có thể ứng dụng phía nhận đang chậm, bị pause hoặc worker queue đã đầy.

### 3.4. Receive window khác congestion window

Hai cửa sổ có vai trò khác nhau:

- **Receive window (rwnd):** giới hạn do receiver quảng bá để bảo vệ buffer nhận.
- **Congestion window (cwnd):** giới hạn do sender congestion control duy trì để tránh làm quá tải mạng.

Lượng dữ liệu TCP có thể đưa vào mạng bị ràng buộc bởi cả hai, cùng với dữ liệu chưa được ACK và các giới hạn khác. Tăng receive buffer không loại bỏ giới hạn congestion window; tăng congestion window cũng không cho phép vượt receive window.

### 3.5. TCP window scaling

Trường window trong TCP header có độ rộng giới hạn. Window scaling extension được thương lượng khi bắt tay để biểu diễn receive window lớn hơn, cần thiết cho đường truyền bandwidth cao và RTT lớn.

Nếu window scaling không được thương lượng, cửa sổ nhận có thể trở thành giới hạn throughput trên đường truyền có BDP lớn. Việc tăng SO_RCVBUF cần đi cùng việc kiểm tra window scaling, autotuning và giới hạn hệ thống.

## 4. UDP receive queue và giới hạn mất gói

### 4.1. UDP không có flow control tích hợp

UDP gửi datagram độc lập. Sender không biết receiver đã đọc datagram hay chưa trừ khi ứng dụng tự xây dựng phản hồi. UDP không tự giảm tốc độ theo receive buffer của peer như TCP.

Nếu datagram tới nhanh hơn tốc độ ứng dụng xử lý, socket receive queue tăng. Khi queue đầy, kernel có thể drop datagram mới hoặc drop theo cơ chế liên quan đến tài nguyên và đường xử lý.

### 4.2. Datagram boundary

Khác TCP, UDP bảo toàn ranh giới datagram. Một lần recvfrom()/recvmsg() nhận một datagram; nếu buffer user-space nhỏ hơn datagram, phần còn lại có thể bị cắt bỏ theo semantics API/flag. Ứng dụng cần đặt kích thước buffer đủ cho datagram hợp lệ và kiểm tra MSG_TRUNC khi dùng recvmsg() nếu cần phát hiện truncation.

### 4.3. SO_RCVBUF với UDP

Tăng receive buffer có thể giúp hấp thụ burst ngắn trong khi worker xử lý. Nhưng nó không làm UDP đáng tin cậy hơn và không giải quyết tình trạng receiver liên tục chậm hơn sender. Nếu tốc độ đến trung bình vẫn cao hơn tốc độ tiêu thụ, queue cuối cùng vẫn đầy.

Cần kết hợp buffer với:

- Rate limiting hoặc pacing phía gửi.
- Giới hạn datagram/giây và byte/giây.
- Worker pool có capacity xác định.
- Drop policy rõ ràng khi quá tải.
- Sequence number để phát hiện mất gói.
- Retransmission hoặc repair ở tầng ứng dụng nếu dữ liệu cần độ tin cậy.

### 4.4. UDP drop ở những tầng khác nhau

Datagram có thể bị drop ở NIC ring, softnet backlog, firewall, socket receive queue hoặc ứng dụng do buffer không đủ. Tăng SO_RCVBUF chỉ xử lý một số tình huống ở socket receive queue; nó không sửa drop tại NIC hoặc network path.

## 5. SO_SNDBUF và SO_RCVBUF trên Linux

### 5.1. Đọc và đặt socket buffer

Ứng dụng có thể đặt socket option bằng setsockopt() và đọc giá trị hiện tại bằng getsockopt().

~~~c
#include <stdio.h>
#include <sys/socket.h>
#include <sys/types.h>

int show_socket_buffers(int fd) {
    int send_size = 0;
    int recv_size = 0;
    socklen_t len = sizeof(int);

    if (getsockopt(fd, SOL_SOCKET, SO_SNDBUF,
                   &send_size, &len) != 0) {
        perror("getsockopt SO_SNDBUF");
        return -1;
    }

    len = sizeof(int);
    if (getsockopt(fd, SOL_SOCKET, SO_RCVBUF,
                   &recv_size, &len) != 0) {
        perror("getsockopt SO_RCVBUF");
        return -1;
    }

    printf("SO_SNDBUF reported: %d bytes\n", send_size);
    printf("SO_RCVBUF reported: %d bytes\n", recv_size);
    return 0;
}
~~~

Đặt giá trị:

~~~c
#include <stdio.h>
#include <sys/socket.h>

int set_socket_buffers(int fd, int send_size, int recv_size) {
    if (setsockopt(fd, SOL_SOCKET, SO_SNDBUF,
                   &send_size, sizeof(send_size)) != 0) {
        perror("setsockopt SO_SNDBUF");
        return -1;
    }

    if (setsockopt(fd, SOL_SOCKET, SO_RCVBUF,
                   &recv_size, sizeof(recv_size)) != 0) {
        perror("setsockopt SO_RCVBUF");
        return -1;
    }

    return 0;
}
~~~

Đây là giá trị yêu cầu, không phải cam kết kernel sẽ cấp đúng số byte payload. Kernel có thể áp dụng giới hạn hệ thống và overhead kế toán.

### 5.2. Linux báo kích thước đã nhân đôi

Trên Linux, giá trị đưa vào SO_SNDBUF và SO_RCVBUF được kernel nhân đôi để tính overhead quản lý socket; getsockopt() thường trả về giá trị đã nhân đôi. Do đó, nếu ứng dụng yêu cầu 256 KiB, giá trị đọc lại có thể gần 512 KiB, tùy giới hạn hệ thống.

Đây là chi tiết kế toán của Linux, không phải quy tắc portable cho mọi hệ điều hành. Khi đo, cần phân biệt requested value, reported socket limit và lượng payload thực tế có thể giữ.

### 5.3. Giới hạn hệ thống

Linux có các tham số ảnh hưởng socket memory, gồm:

- net.core.rmem_max: giới hạn receive buffer được ứng dụng yêu cầu qua socket option.
- net.core.wmem_max: giới hạn send buffer được ứng dụng yêu cầu qua socket option.
- net.core.rmem_default và net.core.wmem_default: giá trị mặc định ở một số đường socket.
- net.ipv4.tcp_rmem: min/default/max cho TCP receive buffer autotuning.
- net.ipv4.tcp_wmem: min/default/max cho TCP send buffer.
- net.ipv4.tcp_moderate_rcvbuf: bật/tắt cơ chế tự điều chỉnh TCP receive buffer trên Linux.

Giá trị và semantics có thể thay đổi theo kernel, distribution và cấu hình network namespace. Dùng sysctl để quan sát; không thay đổi tham số toàn máy chỉ để thử một ứng dụng production.

### 5.4. Autotuning của TCP

Linux có thể tự điều chỉnh TCP receive buffer dựa trên điều kiện kết nối và tốc độ dữ liệu. Khi ứng dụng đặt SO_RCVBUF tường minh, cơ chế autotuning receive buffer của socket đó bị vô hiệu hóa theo semantics Linux.

Điều này có nghĩa một giá trị cố định quá nhỏ có thể ngăn kernel tăng receive buffer cho đường truyền BDP lớn. Trước khi đặt cứng SO_RCVBUF, hãy đo và hiểu lý do cần giới hạn. Với nhiều kết nối, giới hạn theo từng socket có thể ảnh hưởng tổng RAM đáng kể.

### 5.5. Không phải cứ tăng buffer là tốt

Buffer lớn có thể:

- Hấp thụ burst.
- Cho phép nhiều dữ liệu outstanding trên đường RTT dài.
- Giảm việc sender/receiver phải chờ vì queue quá nhỏ.

Nhưng cũng có thể:

- Tăng memory footprint mỗi socket.
- Che giấu consumer chậm.
- Tăng queueing latency và bufferbloat.
- Làm nhiều dữ liệu chưa xử lý tích tụ trước khi hệ thống phản ứng.
- Tăng thời gian phục hồi sau burst.

Cần đặt giới hạn theo workload, số kết nối đồng thời và ngân sách RAM.

## 6. Ước lượng buffer bằng Bandwidth-Delay Product

### 6.1. BDP là gì?

Bandwidth-delay product (BDP) là lượng dữ liệu có thể nằm trên đường truyền trong một vòng RTT khi đường truyền chạy ở tốc độ mục tiêu:

\[
BDP = Bandwidth \times RTT
\]

Nếu bandwidth đo bằng bit/giây và RTT bằng giây, kết quả là bit. Chia cho 8 để đổi sang byte.

BDP giúp ước lượng lượng dữ liệu outstanding cần thiết để giữ đường truyền bận. Nó không phải con số bắt buộc cho SO_RCVBUF hay SO_SNDBUF, vì còn phụ thuộc TCP window, congestion control, overhead, số luồng và hệ điều hành.

### 6.2. Ví dụ 1 Gbit/s và RTT 40 ms

\[
BDP = 1,000,000,000 \times 0.04
= 40,000,000\ bits
\]

\[
40,000,000 / 8 = 5,000,000\ bytes
\]

Đường truyền cần khoảng 5 MB dữ liệu outstanding để có thể lấp đầy băng thông trong một RTT, theo đơn vị thập phân. Nếu cửa sổ TCP nhỏ hơn đáng kể, throughput có thể bị giới hạn dù link còn dư năng lực.

### 6.3. BDP không phải mục tiêu tăng buffer vô hạn

BDP mô tả dữ liệu đang bay trên đường truyền, không nói rằng mọi socket phải có buffer bằng nhiều lần BDP. Nếu có 1.000 kết nối, mỗi socket giữ vài MB, tổng memory budget có thể rất lớn.

Cần xem:

- RTT thực tế và phân phối RTT.
- Băng thông mục tiêu trên mỗi kết nối và tổng host.
- Số kết nối đồng thời.
- Receive window và congestion window.
- Memory overhead cho packet/metadata.
- Giới hạn RAM và cgroup.
- Queue ứng dụng trước/sau socket.

### 6.4. Throughput, RTT và cửa sổ

Một mô hình đơn giản:

\[
Throughput \lesssim \frac{Window}{RTT}
\]

Trong đó Window là lượng dữ liệu outstanding bị giới hạn bởi cửa sổ nhận, cửa sổ congestion và các ràng buộc khác. Nếu RTT tăng gấp đôi trong khi window không đổi, throughput tối đa theo mô hình này có thể giảm một nửa.

Đây là xấp xỉ để hiểu mối quan hệ, không thay thế congestion-control model hoặc đo thực tế.

## 7. Backpressure trong ứng dụng

### 7.1. Backpressure là gì?

**Backpressure** là cơ chế khiến producer giảm hoặc dừng tạo dữ liệu khi consumer không còn khả năng nhận thêm. Nó truyền tín hiệu quá tải ngược về phía tạo dữ liệu để giới hạn queue.

Ví dụ server:

1. Socket nhận request.
2. Parser đưa request vào worker queue.
3. Worker queue gần đầy.
4. Server tạm ngừng đọc socket hoặc từ chối request mới.
5. TCP receive buffer dần đầy và advertised window thu hẹp.
6. Client TCP giảm tốc hoặc phải chờ.

Backpressure giúp hệ thống giữ bộ nhớ trong giới hạn và làm quá tải biểu hiện thành chờ hoặc từ chối có kiểm soát thay vì OOM.

### 7.2. Bounded queue

Một queue nên giới hạn cả số phần tử và số byte. Ví dụ:

- Tối đa 1.000 message.
- Tối đa 16 MiB payload.
- Một message không vượt 256 KiB.
- Mỗi client có quota riêng.
- Toàn server có tổng quota.

Các con số chỉ là ví dụ. Cần chọn theo RAM, kích thước message, số worker và SLA.

### 7.3. High watermark và low watermark

Dùng hai ngưỡng để tránh bật/tắt đọc liên tục:

- **High watermark:** khi queue vượt ngưỡng này, tạm dừng nhận thêm dữ liệu hoặc không đọc thêm socket.
- **Low watermark:** khi queue giảm xuống dưới ngưỡng này, cho phép đọc trở lại.

~~~text
Queue bytes
    ▲
    │       PAUSE reads
HIGH├────────────────────────
    │       queue drains
    │
LOW ├────────────────────────
    │       RESUME reads
    └────────────────────────> time
~~~

Khoảng giữa high và low tạo hysteresis, tránh dao động liên tục khi queue ở sát một ngưỡng.

### 7.4. Backpressure theo từng tầng

- Nếu output queue của ứng dụng đầy, ngừng nhận thêm công việc tạo output.
- Nếu worker queue đầy, tạm ngừng đọc socket hoặc từ chối request.
- Nếu socket send buffer đầy, giữ phần dữ liệu chưa gửi trong queue có giới hạn và chờ writable event.
- Nếu UDP receiver quá tải, giảm tốc sender hoặc drop theo chính sách.
- Nếu tổng server gần hết memory budget, áp dụng admission control toàn cục.

Chỉ dừng recv() không đủ nếu ứng dụng vẫn tiếp tục enqueue dữ liệu từ nguồn khác. Backpressure phải nối được producer và consumer thực sự.

### 7.5. Drop, reject hay block?

| Chính sách | Khi phù hợp | Rủi ro |
| --- | --- | --- |
| Block producer | Producer có thể chờ và có kiểm soát | Có thể gây deadlock nếu khóa/worker phụ thuộc vòng |
| Pause socket reads | TCP service có thể dùng flow control | Giữ kết nối lâu, tăng số connection đang mở |
| Reject request | API có thể trả overload/busy | Client phải retry có backoff |
| Drop dữ liệu | Dữ liệu telemetry/metrics có thể mất | Mất mẫu, cần đếm drop |
| Shed load theo ưu tiên | Có request quan trọng và request phụ | Chính sách phức tạp |
| Persist queue | Cần chịu được restart và burst dài | Thêm I/O, durability và vận hành |

Retry phía client cần exponential backoff và jitter. Nếu tất cả client retry cùng lúc, hệ thống có thể gặp retry storm.

## 8. Socket non-blocking và xử lý partial I/O

### 8.1. Non-blocking send

Với socket non-blocking, send() có thể gửi một phần dữ liệu. Phần còn lại phải được giữ trong application output queue.

~~~c
#include <errno.h>
#include <stddef.h>
#include <sys/socket.h>
#include <sys/types.h>

int flush_output_queue(int fd, struct output_queue *q) {
    while (!queue_empty(q)) {
        const void *data;
        size_t length;

        queue_peek_contiguous(q, &data, &length);

        ssize_t n = send(fd, data, length, MSG_NOSIGNAL);

        if (n > 0) {
            queue_consume(q, (size_t)n);
            continue;
        }

        if (n < 0 && errno == EINTR) {
            continue;
        }

        if (n < 0 &&
            (errno == EAGAIN || errno == EWOULDBLOCK)) {
            /* Giữ phần còn lại; chờ EPOLLOUT rồi thử tiếp. */
            return 0;
        }

        /* Lỗi kết nối hoặc lỗi gửi khác. */
        return -1;
    }

    /* Queue rỗng: bỏ đăng ký EPOLLOUT để tránh busy loop. */
    return 0;
}
~~~

struct output_queue và các hàm queue_* là giao diện giả định của queue ứng dụng. Điểm quan trọng là chỉ loại khỏi queue số byte send() thực sự chấp nhận. Khi nhận EAGAIN, không xóa phần còn lại và không lặp nóng; chờ socket writable.

MSG_NOSIGNAL tránh phát SIGPIPE trên Linux khi peer đóng kết nối; các nền tảng khác có thể dùng cơ chế khác. Ứng dụng vẫn cần xử lý EPIPE hoặc lỗi kết nối.

### 8.2. EPOLLOUT chỉ bật khi cần

Socket TCP thường writable phần lớn thời gian. Nếu luôn đăng ký EPOLLOUT trong edge-triggered hoặc level-triggered event loop, ứng dụng có thể nhận event liên tục và lãng phí CPU.

Một chính sách phổ biến:

1. Khi output queue chuyển từ rỗng sang có dữ liệu, thử send ngay.
2. Nếu send hết, không cần EPOLLOUT.
3. Nếu send trả EAGAIN hoặc còn dữ liệu chưa gửi, bật EPOLLOUT.
4. Khi queue đã rỗng, tắt EPOLLOUT.
5. Nếu socket writable lại, tiếp tục drain queue đến khi hết hoặc gặp EAGAIN.

Với edge-triggered epoll, cần drain đến EAGAIN trước khi chờ event tiếp theo để không bỏ lỡ dữ liệu sẵn sàng.

### 8.3. Non-blocking receive

Khi đọc TCP, ứng dụng thường đọc lặp cho đến EAGAIN hoặc đến khi bounded queue đạt high watermark.

~~~c
#include <errno.h>
#include <stddef.h>
#include <sys/socket.h>
#include <sys/types.h>
#include <unistd.h>

int read_socket(int fd, struct input_queue *q) {
    unsigned char buffer[16 * 1024];

    while (!input_queue_at_high_watermark(q)) {
        size_t capacity = input_queue_writable_capacity(q);
        if (capacity == 0)
            return 0;

        size_t want = capacity < sizeof(buffer) ? capacity : sizeof(buffer);
        ssize_t n = recv(fd, buffer, want, 0);

        if (n > 0) {
            if (input_queue_append(q, buffer, (size_t)n) != 0) {
                /* Không đủ capacity: áp dụng backpressure. */
                return -1;
            }
            continue;
        }

        if (n == 0) {
            /* Peer đã đóng chiều gửi một cách có trật tự. */
            return 1;
        }

        if (errno == EINTR) {
            continue;
        }

        if (errno == EAGAIN || errno == EWOULDBLOCK) {
            return 0;
        }

        return -1;
    }

    /* Queue đầy: tạm tắt EPOLLIN, bật lại dưới low watermark. */
    return 0;
}
~~~

Queue và parser phải có giới hạn riêng. Nếu parser có thể tạo một object lớn từ byte stream, cần kiểm tra length prefix trước khi cấp phát. Khi queue đạt high watermark, tạm ngừng đọc; khi worker tiêu thụ xuống dưới low watermark, bật EPOLLIN trở lại.
Trong ví dụ, input_queue_writable_capacity() là helper giả định trả về số byte còn trống trước hard limit của queue. recv() được giới hạn theo capacity đó để không đọc mất dữ liệu từ socket rồi mới phát hiện queue không đủ chỗ. Event loop nên bảo đảm thao tác kiểm tra capacity và append được tuần tự hóa hoặc có reservation tương ứng nếu nhiều thread cùng truy cập queue.

### 8.4. TCP half-close

recv() trả 0 nghĩa peer đã đóng chiều gửi (FIN đã được nhận) và không còn byte nào để đọc ở thời điểm đó. Kết nối TCP vẫn có thể cho phép chiều gửi local hoạt động tùy trạng thái; ứng dụng không nên luôn coi recv=0 là toàn bộ hai chiều đã đóng ngay lập tức.

## 9. UDP và backpressure ở tầng ứng dụng

### 9.1. sendto không bảo đảm giao hàng

sendto() thành công thường chỉ nói datagram đã được kernel local chấp nhận để gửi. UDP không chờ ACK từ peer và không tự truyền lại nếu datagram mất.

Nếu send buffer local đầy hoặc tài nguyên không đủ, sendto có thể block hoặc trả lỗi tùy socket mode. Nhưng việc sendto thành công không cho biết receiver có còn chỗ trong queue hay không.

### 9.2. Receive queue đầy

Khi UDP receive queue đầy, datagram mới có thể bị drop. Sender không tự nhận được tín hiệu flow-control chuẩn như TCP. Nếu cần điều tiết:

- Gửi phản hồi credit/window ở tầng ứng dụng.
- Dùng rate limit/pacing.
- Giới hạn burst.
- Ưu tiên loại message có giá trị cao.
- Đếm drop và báo trạng thái quá tải.
- Thiết kế retransmission hoặc repair nếu dữ liệu quan trọng.

### 9.3. Phát hiện UDP receive queue overflow

Linux hỗ trợ ancillary data SO_RXQ_OVFL trên một số socket để cung cấp bộ đếm số packet bị drop tại socket receive queue. Ứng dụng bật socket option và đọc control message từ recvmsg().

Bộ đếm này giúp xác định socket queue drop, nhưng không bao gồm mọi packet mất ở NIC, mạng hoặc tầng khác. Cần kết hợp số liệu interface và kernel.

### 9.4. Không dùng queue vô hạn để che mất gói

Một queue lớn có thể trì hoãn drop nhưng không giải quyết tốc độ tiêu thụ thấp hơn tốc độ nhận trong thời gian dài. Với dữ liệu realtime như telemetry, audio hoặc game state, drop dữ liệu cũ để giữ dữ liệu mới đôi khi tốt hơn xử lý backlog đã lỗi thời. Với dữ liệu tài chính hoặc lệnh điều khiển, chính sách drop có thể không chấp nhận được; cần reliable transport hoặc protocol-level acknowledgment.

## 10. Bufferbloat và latency do queueing

### 10.1. Bufferbloat là gì?

**Bufferbloat** xảy ra khi các queue mạng giữ quá nhiều dữ liệu, khiến packet phải chờ lâu trước khi được truyền. Throughput có thể vẫn cao nhưng latency và jitter tăng đáng kể.

Một đường truyền có buffer nhiều megabyte không nhất thiết nhanh hơn. Nếu queue đã đầy, packet mới phải chờ sau lượng dữ liệu lớn; ứng dụng tương tác có thể thấy độ trễ tăng dù không mất packet.

### 10.2. Queueing delay

Nếu queue giữ Q byte và link phục vụ với tốc độ R byte/giây, thời gian chờ xấp xỉ:

\[
Queueing\ delay \approx \frac{Q}{R}
\]

Ví dụ queue 2 MB trên link 10 MB/s có thể tạo khoảng 0,2 giây chờ nếu queue phải được truyền hết trước packet sau. Đây là ước lượng đơn giản, chưa xét scheduling, packet priority và nhiều luồng.

### 10.3. Nhiều tầng queue cộng dồn

Một request có thể chờ trong:

- Application output queue.
- TCP send buffer.
- qdisc.
- NIC transmit ring.
- Queue trên router/modem.
- Receive queue ở host đích.
- Application worker queue.

Nếu mỗi tầng đều đặt giới hạn rất lớn, tổng queueing delay có thể vượt SLA. Tối ưu cần xác định queue nào đang giữ dữ liệu và tại sao consumer không theo kịp.

### 10.4. Biện pháp giảm bufferbloat

- Đặt bounded queue ở ứng dụng.
- Giới hạn số byte đang chờ trên mỗi kết nối.
- Dùng pacing để phân phối dữ liệu đều hơn.
- Dùng queue management phù hợp ở bottleneck.
- Tránh enqueue dữ liệu đã lỗi thời.
- Giữ buffer đủ để hấp thụ burst ngắn nhưng không che giấu quá tải kéo dài.
- Đo p95/p99 latency cùng throughput.

Các thuật toán như FQ-CoDel hoặc CAKE có thể giúp quản lý queue ở một số router/Linux traffic-control setup; lựa chọn phụ thuộc topology và quyền quản trị thiết bị mạng.

## 11. Giới hạn dữ liệu đang chờ và ngân sách bộ nhớ

### 11.1. Giới hạn theo kết nối

Một server có 10.000 kết nối, mỗi kết nối giữ tối đa 1 MiB output queue thì ngân sách payload tối đa đã là khoảng 10 GiB, chưa tính object, allocator, kernel socket memory và metadata.

Do đó, đặt giới hạn per-connection là chưa đủ. Cần cả giới hạn tổng.

### 11.2. Giới hạn toàn server

Một mô hình ngân sách:

\[
M_{total} =
M_{app\ queues} +
M_{socket\ buffers} +
M_{TLS} +
M_{workers} +
M_{runtime} +
M_{reserve}
\]

Mỗi thành phần cần có giới hạn hoặc được ước lượng từ số kết nối đồng thời và kích thước queue tối đa. Cần dành headroom cho kernel, page cache, stack, heap và các workload khác.

### 11.3. Admission control

Khi server gần đạt memory budget, có thể từ chối kết nối hoặc request mới, giảm concurrency, hạ chất lượng dịch vụ hoặc áp dụng quota theo tenant.

Admission control nên được thực hiện trước khi cấp phát buffer lớn. Kiểm tra giới hạn sau khi đã allocate toàn bộ payload thì không bảo vệ được bộ nhớ.

### 11.4. Giới hạn frame và decompression

Một TCP peer có thể gửi length prefix rất lớn. Parser cần kiểm tra giới hạn trước khi cấp phát. Nếu payload được nén, kích thước sau giải nén có thể lớn hơn rất nhiều; cần giới hạn decompressed bytes, nesting depth và thời gian xử lý.

### 11.5. Slowloris và slow consumer

- **Slow consumer:** peer đọc dữ liệu rất chậm, làm send queue của server tích tụ.
- **Slow sender:** peer gửi từng phần nhỏ rất chậm, làm server giữ connection và parser state lâu.
- **Slowloris:** một kiểu khai thác giữ nhiều kết nối mở bằng cách gửi request không hoàn chỉnh rất chậm.

Biện pháp gồm timeout đọc/ghi, giới hạn số kết nối, giới hạn request header/frame, quota per-client, rate limit và bounded queue.

## 12. Quan sát socket buffer và queue trên Linux

### 12.1. ss -tinm

~~~sh
ss -tinm
~~~

Lệnh này hiển thị kết nối TCP, thông tin TCP và socket memory. Tùy phiên bản iproute2/kernel, có thể thấy RTT, retransmission, congestion information và skmem.

Với TCP established:

- Recv-Q thường là byte đã nhận nhưng chưa được ứng dụng đọc.
- Send-Q thường là byte đang chờ ACK theo cách ss thể hiện.
- skmem cho biết các trường bộ nhớ socket như lượng đang dùng và giới hạn buffer theo kernel.

Ý nghĩa chính xác của các trường phụ thuộc phiên bản. Dùng ss -h hoặc man page trên máy để kiểm tra format.

### 12.2. ss -lnt

~~~sh
ss -lnt
~~~

Với listening socket, Recv-Q và Send-Q liên quan tới backlog accept: số kết nối đang chờ accept và giới hạn backlog theo cách công cụ báo. Nếu Recv-Q thường xuyên gần Send-Q, ứng dụng có thể accept không đủ nhanh hoặc bị thiếu worker.

### 12.3. UDP socket

~~~sh
ss -u -a -m
~~~

Có thể dùng để xem UDP socket và memory queue. Kết hợp netstat -su hoặc nstat để quan sát lỗi receive buffer và packet drop theo counter kernel.

### 12.4. /proc/net/sockstat

~~~sh
cat /proc/net/sockstat
cat /proc/net/sockstat6
~~~

Các file này cho số lượng socket và mức sử dụng bộ nhớ mạng ở phạm vi host/network namespace theo kernel. Chúng hữu ích để xem áp lực tổng thể, nhưng không thay thế số liệu từng socket.

### 12.5. netstat và nstat

~~~sh
netstat -s
nstat
~~~

Có thể quan sát các counter TCP/UDP như retransmission, segment error, receive buffer error, listen overflow hoặc drop. Tên counter và tập metric phụ thuộc kernel. So sánh delta trước/sau workload thay vì chỉ nhìn tổng tích lũy từ lúc boot.

### 12.6. sar và ethtool

~~~sh
sar -n DEV,TCP,ETCP 1
ethtool -S eth0
~~~

sar giúp xem throughput interface, TCP activity và error theo thời gian nếu sysstat được cài. ethtool -S hiển thị counter riêng của driver/NIC; tên trường khác nhau theo thiết bị. Dùng để phân biệt drop ở NIC với drop ở socket.

### 12.7. Kết hợp số liệu

Không kết luận socket buffer quá nhỏ chỉ từ một counter. Hãy đối chiếu:

- Recv-Q/Send-Q theo từng kết nối.
- Socket memory và buffer limit.
- TCP RTT, retransmission, zero-window hoặc receive-window.
- CPU của event loop và worker.
- Application queue length/bytes.
- NIC drop, softnet drop và UDP receive errors.
- Throughput, p95/p99 latency và số kết nối.

## 13. Tình huống chẩn đoán

### 13.1. TCP server nhận chậm

Triệu chứng: Recv-Q tăng, latency request tăng, CPU worker cao.

Khả năng:

- Worker xử lý request chậm.
- Queue ứng dụng đầy.
- Parser hoặc database phía sau bị nghẽn.
- Event loop đọc socket nhanh nhưng worker queue không tiêu thụ kịp.

Cách xử lý:

1. Đo queue bytes và processing time theo worker.
2. Đặt high/low watermark.
3. Tạm dừng EPOLLIN khi downstream đầy.
4. Giới hạn request/frame và số kết nối.
5. Tăng worker chỉ khi downstream có capacity và CPU còn headroom.

### 13.2. TCP sender gửi nhanh hơn đường truyền

Triệu chứng: application output queue và Send-Q tăng, send() thường trả EAGAIN.

Khả năng:

- Sender tạo dữ liệu nhanh hơn network throughput.
- Receiver quảng bá receive window nhỏ/zero.
- RTT cao hoặc congestion control hạn chế.
- Packet loss gây retransmission và giảm congestion window.

Cách xử lý:

1. Giới hạn output queue per-connection và toàn server.
2. Đo RTT, retransmission, cwnd/rwnd nếu công cụ cung cấp.
3. Pacing hoặc giảm tốc producer.
4. Loại bỏ dữ liệu đã lỗi thời nếu semantics cho phép.
5. Không tăng send buffer vô hạn để che giấu bottleneck.

### 13.3. UDP receive drop

Triệu chứng: ứng dụng thiếu datagram, UdpRcvbufErrors tăng hoặc SO_RXQ_OVFL counter tăng.

Khả năng:

- Worker không đọc socket đủ nhanh.
- Receive buffer quá nhỏ so với burst.
- NIC/softnet backlog drop trước socket.
- Sender burst vượt khả năng xử lý.

Cách xử lý:

1. Xác định counter drop ở socket hay NIC.
2. Tăng receive buffer có giới hạn nếu vấn đề chỉ là burst ngắn.
3. Tối ưu batch receive bằng recvmmsg nếu phù hợp.
4. Điều tiết sender và phân phối worker.
5. Đếm sequence gap và định nghĩa drop/recovery policy.

### 13.4. Throughput tốt nhưng latency xấu

Triệu chứng: MB/s cao, p99 latency tăng, queue dài.

Khả năng:

- Buffer quá lớn.
- Nhiều tầng queue tích tụ.
- Worker queue không có backpressure.
- Một số kết nối lớn chiếm tài nguyên của request nhỏ.

Cách xử lý:

- Giảm queue limit và batch size.
- Dùng fair scheduling hoặc quota per-client.
- Áp dụng high/low watermark.
- Đo queueing delay ở từng tầng.
- Ưu tiên deadline hoặc bỏ dữ liệu realtime đã lỗi thời.

## 14. Kiểm thử và benchmark

### 14.1. iperf3

iperf3 có thể đo TCP/UDP throughput giữa hai host:

~~~sh
# Server
iperf3 -s

# TCP client
iperf3 -c 192.0.2.10 -t 30

# UDP client với tốc độ mục tiêu
iperf3 -c 192.0.2.10 -u -b 100M -t 30
~~~

Địa chỉ 192.0.2.10 là địa chỉ tài liệu minh họa; thay bằng địa chỉ server trong môi trường thử nghiệm. Với UDP, chọn bitrate và datagram size phù hợp, quan sát loss/jitter; không tăng tốc độ vượt khả năng mạng production.

### 14.2. Thêm RTT/loss trong môi trường thử nghiệm

Linux tc netem có thể mô phỏng delay, jitter hoặc loss trên interface thử nghiệm:

~~~sh
sudo tc qdisc add dev eth0 root netem delay 40ms 5ms loss 0.1%
~~~

Lệnh có thể ảnh hưởng toàn bộ lưu lượng đi qua interface; chỉ dùng trên máy/lab thử nghiệm có quyền kiểm soát. Xóa cấu hình sau khi test:

~~~sh
sudo tc qdisc del dev eth0 root
~~~

### 14.3. Ma trận thử nghiệm

Thay đổi từng yếu tố để tìm điểm cân bằng:

| Thử nghiệm | Biến thay đổi | Chỉ số cần theo dõi |
| --- | --- | --- |
| Buffer nhỏ/lớn | SO_SNDBUF/SO_RCVBUF | Throughput, queue, latency, memory |
| Consumer nhanh/chậm | Worker rate | Recv-Q, backpressure, p99 |
| RTT thấp/cao | Network delay | BDP, window, throughput |
| TCP/UDP | Transport | Retransmission, loss, ordering |
| Queue limit thấp/cao | App queue bytes | Memory, rejection, latency |
| Một/nhiều client | Concurrency | Fairness, CPU, per-client queue |
| Burst/steady | Arrival pattern | Drop, queue peak, recovery time |

### 14.4. Warm-up và lặp lại

Chạy nhiều lần, warm-up trước khi đo, ghi rõ kernel, NIC, MTU, congestion control, RTT, socket options và số kết nối. Đo p50/p95/p99 thay vì chỉ trung bình. Một thử nghiệm chỉ đo throughput có thể bỏ sót queueing latency nghiêm trọng.

## 15. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| send() thành công nghĩa peer đã nhận message | Kernel local chỉ chấp nhận byte; TCP ACK và ứng dụng xử lý là các mốc khác |
| Một send tương ứng một recv | TCP là byte stream, không giữ ranh giới message |
| Send-Q là toàn bộ dữ liệu trong app queue | Send-Q chỉ là metric của socket/TCP theo cách ss báo |
| Receive buffer lớn hơn luôn tốt | Có thể tăng memory và queueing latency |
| Tăng SO_RCVBUF giúp UDP không mất gói | Chỉ hấp thụ được burst trong giới hạn; UDP vẫn có thể drop |
| TCP flow control và congestion control là một | rwnd bảo vệ receiver; cwnd bảo vệ mạng |
| TCP zero window luôn là lỗi mạng | Có thể do ứng dụng nhận chậm hoặc receive queue đầy |
| Non-blocking send luôn gửi đủ dữ liệu | Có thể partial send hoặc EAGAIN |
| EPOLLOUT nên bật liên tục | Chỉ bật khi còn dữ liệu chờ gửi để tránh busy loop |
| Queue vô hạn giúp xử lý burst | Chỉ trì hoãn quá tải và có thể gây OOM |
| BDP là kích thước buffer bắt buộc | BDP là ước lượng dữ liệu outstanding cần để lấp đầy đường truyền |
| Linux getsockopt luôn trả đúng giá trị setsockopt đã truyền | Linux thường báo giá trị SO_SNDBUF/SO_RCVBUF đã nhân đôi |
| Dừng recv() là đủ để backpressure | Producer khác vẫn có thể tiếp tục enqueue; cần nối backpressure xuyên pipeline |
| UDP mất gói chỉ xảy ra ở mạng | Drop có thể xảy ra ở NIC, kernel backlog hoặc socket receive queue |

## 16. Quy trình thiết kế backpressure

1. **Đo tốc độ producer và consumer:** byte/giây, message/giây và processing time.
2. **Xác định mọi queue:** app input/output, TLS/runtime, socket, NIC và worker.
3. **Đặt giới hạn byte:** per-message, per-connection, per-client và toàn server.
4. **Chọn high/low watermark:** xác định khi pause và resume đọc/nhận.
5. **Xác định chính sách quá tải:** block, pause, reject, drop hoặc persist.
6. **Xử lý partial I/O:** giữ offset, không bỏ byte chưa gửi và chờ readiness.
7. **Điều tiết sender:** pacing, rate limit, credit hoặc application ACK nếu cần.
8. **Theo dõi TCP/UDP riêng:** flow control/retransmission cho TCP; loss/sequence gap cho UDP.
9. **Đo queueing latency:** không chỉ throughput và CPU.
10. **Thử tải đồng thời:** nhiều client, burst, slow consumer và RTT cao.
11. **Kiểm tra phục hồi:** queue phải giảm sau burst, không bị kẹt ở watermark.
12. **Cảnh báo sớm:** queue bytes, drop, zero-window, send EAGAIN, p99 latency và memory pressure.

## 17. Bài tập tự kiểm tra

### Bài 1: Ý nghĩa của send()

Một server gọi send() và nhận về đủ số byte yêu cầu. Có thể kết luận ứng dụng client đã xử lý dữ liệu chưa?

**Gợi ý:** Chưa. Điều đó chỉ cho biết kernel local chấp nhận byte; cần ACK tầng ứng dụng nếu muốn biết nghiệp vụ phía client đã xử lý.

### Bài 2: Partial send

Socket non-blocking có 10 KiB trong output queue. send() trả về 4 KiB. Ứng dụng phải làm gì với 6 KiB còn lại?

**Gợi ý:** Giữ nguyên phần chưa gửi trong queue, cập nhật offset 4 KiB và tiếp tục khi socket writable.

### Bài 3: Receive-Q tăng

ss cho thấy Recv-Q của TCP established tăng liên tục. Một nguyên nhân có khả năng là gì?

**Gợi ý:** Ứng dụng không đọc socket đủ nhanh hoặc downstream worker đang chậm.

### Bài 4: Zero window

Receiver quảng bá TCP window bằng zero. Điều này bảo vệ thành phần nào?

**Gợi ý:** Bảo vệ receive buffer của receiver khỏi bị sender làm tràn; sender tạm dừng dữ liệu mới và thăm dò khi cửa sổ mở lại.

### Bài 5: rwnd và cwnd

Đường truyền không mất gói nhưng throughput thấp. Receive window lớn còn congestion window nhỏ. Giới hạn có thể nằm ở đâu?

**Gợi ý:** Congestion control của sender có thể đang giới hạn lượng dữ liệu outstanding; rwnd lớn không loại bỏ giới hạn cwnd.

### Bài 6: UDP queue overflow

UDP server tăng SO_RCVBUF nhưng vẫn mất datagram khi burst dài. Vì sao?

**Gợi ý:** Buffer chỉ hấp thụ burst hữu hạn; nếu tốc độ đến trung bình vượt tốc độ xử lý, queue vẫn đầy. Drop cũng có thể ở NIC hoặc tầng khác.

### Bài 7: Tính BDP

Một đường truyền 500 Mbit/s có RTT 80 ms. BDP xấp xỉ bao nhiêu byte?

**Gợi ý:** 500.000.000 × 0,08 / 8 = 5.000.000 byte, khoảng 5 MB thập phân.

### Bài 8: Backpressure

Worker queue đã đạt high watermark. Event loop nên làm gì với EPOLLIN của socket TCP?

**Gợi ý:** Tạm dừng đọc socket; khi queue xuống dưới low watermark thì bật đọc lại. TCP receive window sẽ dần truyền áp lực ngược tới sender.

### Bài 9: Bufferbloat

Throughput cao nhưng p99 latency tăng mạnh khi queue lớn. Vì sao?

**Gợi ý:** Packet phải chờ lâu trong các queue; buffer lớn có thể tăng queueing delay dù không mất gói.

### Bài 10: Ngân sách RAM

Server có 5.000 kết nối, mỗi kết nối được phép giữ tối đa 256 KiB application output queue. Chỉ riêng payload queue tối đa là bao nhiêu?

**Gợi ý:** 5.000 × 256 KiB = 1.280.000 KiB, khoảng 1,22 GiB. Chưa tính socket buffer, object, TLS và allocator overhead.

## 18. Thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Socket send buffer** | Bộ nhớ kernel giữ dữ liệu socket đang chờ gửi/được xử lý |
| **Socket receive buffer** | Bộ nhớ kernel giữ dữ liệu đã nhận chờ ứng dụng đọc |
| **Application queue** | Hàng đợi dữ liệu trong user space |
| **TCP Send-Q** | Số liệu dữ liệu gửi đang chờ ACK theo cách công cụ ss báo |
| **TCP Recv-Q** | Byte đã nhận nhưng ứng dụng chưa đọc ở socket established |
| **Receive window (rwnd)** | Cửa sổ receiver quảng bá để điều tiết sender |
| **Congestion window (cwnd)** | Cửa sổ sender dùng để kiểm soát tắc nghẽn mạng |
| **Flow control** | Cơ chế điều tiết tốc độ để bảo vệ receiver |
| **Congestion control** | Cơ chế điều tiết gửi để tránh làm quá tải mạng |
| **Zero window** | Receiver thông báo hiện không còn receive window khả dụng |
| **Window scaling** | TCP extension cho phép biểu diễn cửa sổ nhận lớn |
| **Partial send** | Một lần send chỉ chấp nhận một phần byte yêu cầu |
| **Backpressure** | Cơ chế làm producer chậm lại khi consumer quá tải |
| **Bounded queue** | Queue có giới hạn số phần tử hoặc số byte |
| **High/low watermark** | Ngưỡng tạm dừng và tiếp tục nhận dữ liệu |
| **BDP** | Bandwidth-delay product, lượng dữ liệu tương ứng bandwidth nhân RTT |
| **Bufferbloat** | Latency tăng do queue mạng giữ quá nhiều dữ liệu |
| **UDP receive drop** | Datagram bị loại khi một tầng nhận không có đủ tài nguyên |
| **Autotuning** | Kernel tự điều chỉnh kích thước buffer theo điều kiện kết nối |
| **EAGAIN/EWOULDBLOCK** | Socket non-blocking hiện chưa thể tiến hành thao tác |
| **EPOLLIN/EPOLLOUT** | Sự kiện socket có thể đọc/có thể ghi trong epoll |
| **Admission control** | Từ chối hoặc giới hạn công việc mới khi tài nguyên gần cạn |
| **Slow consumer** | Peer hoặc worker tiêu thụ dữ liệu chậm hơn tốc độ tạo |
| **Queueing delay** | Thời gian dữ liệu chờ trong hàng đợi trước khi được xử lý/truyền |

Buffer gửi/nhận chỉ là một phần của toàn bộ pipeline mạng. TCP có flow control để bảo vệ receiver và congestion control để bảo vệ đường truyền; UDP cần ứng dụng tự điều tiết và xác định chính sách khi queue đầy. SO_SNDBUF/SO_RCVBUF điều chỉnh giới hạn socket theo semantics của hệ điều hành, nhưng không thay thế bounded queue và backpressure ở ứng dụng. **Hãy giới hạn dữ liệu đang chờ theo byte ở từng tầng, truyền áp lực ngược tới producer, và đo cả throughput lẫn p95/p99 latency**; mục tiêu là hấp thụ burst ngắn mà không biến quá tải kéo dài thành hàng đợi vô hạn.
