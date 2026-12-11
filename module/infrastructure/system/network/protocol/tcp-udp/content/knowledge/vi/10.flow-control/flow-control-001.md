# Bộ đệm gửi và bộ đệm nhận

Mỗi TCP socket có các hàng đợi bộ nhớ do hệ điều hành quản lý để tách tốc độ xử lý của ứng dụng khỏi tốc độ truyền trên mạng. **Bộ đệm gửi** giữ byte ứng dụng đã ghi nhưng TCP chưa hoàn tất việc truyền và xác nhận; **bộ đệm nhận** giữ byte đã đến máy cục bộ nhưng ứng dụng chưa đọc hết. Kích thước và trạng thái của các bộ đệm ảnh hưởng đến khả năng truyền dữ liệu liên tục, độ trễ, mức sử dụng bộ nhớ và cơ chế điều khiển luồng TCP.

Bài học thuộc module **NETWORK_PROTOCOL_TCP_UDP**, giúp hiểu TCP truyền luồng byte có kết nối và UDP chuyển datagram riêng biệt, cùng các đánh đổi về thứ tự, độ tin cậy và độ trễ. Bài này tập trung vào bộ đệm gửi/nhận, cách chúng liên hệ với `send()`, `recv()`, ACK và receive window, cũng như cách quan sát chúng khi chẩn đoán mạng.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt bộ đệm gửi và bộ đệm nhận của socket TCP.
- Giải thích vì sao `send()` thành công không có nghĩa dữ liệu đã đến ứng dụng ở máy kia.
- Mô tả cách dữ liệu được lưu trong bộ đệm nhận và vì sao `recv()` có thể trả về ít byte hơn yêu cầu.
- Giải thích receive window (`rwnd`), window scaling, zero window và window update.
- Phân biệt flow control với congestion control.
- Ước lượng ảnh hưởng của RTT, băng thông và kích thước cửa sổ đến throughput.
- Cấu hình và quan sát `SO_SNDBUF`, `SO_RCVBUF` cùng các giới hạn của hệ điều hành.
- So sánh cách bộ đệm UDP xử lý datagram và nhận biết tình trạng tràn bộ đệm.

## 1. Bộ đệm socket nằm ở đâu?

Khi ứng dụng tạo TCP socket, kernel cấp các cấu trúc quản lý kết nối và bộ nhớ để lưu dữ liệu gửi/nhận. Ứng dụng thao tác với socket qua các API như `send()`, `write()`, `recv()` hoặc `read()`. Kernel quản lý việc phân đoạn TCP, sequence number, ACK, truyền lại và trao đổi dữ liệu với card mạng.

Mô hình khái quát:

~~~text
Ứng dụng A
   | send()/write()
   v
[Bộ đệm gửi TCP của A]
   | TCP segment -> IP packet -> liên kết mạng
   v
====================== Mạng ======================
   |
   v
[Bộ đệm nhận TCP của B]
   | recv()/read()
   v
Ứng dụng B
~~~

Các bộ đệm là bộ nhớ trong hệ điều hành, không phải một gói tin cụ thể. Chúng có thể chứa nhiều byte thuộc nhiều segment, hoặc dữ liệu đến từ một segment có thể được ứng dụng đọc thành nhiều lần.

Ngoài bộ đệm socket còn có những hàng đợi khác như hàng đợi truyền của giao diện mạng, bộ đệm DMA của card mạng, hàng đợi qdisc và bộ đệm của ứng dụng. Không nên gọi tất cả các vùng nhớ này là “TCP socket buffer”; chúng nằm ở những điểm khác nhau trong đường đi dữ liệu và có giới hạn riêng.

## 2. Bộ đệm gửi TCP

Bộ đệm gửi (send buffer) là vùng bộ nhớ kernel dùng để giữ dữ liệu ứng dụng ghi vào socket TCP. Khi ứng dụng gọi `send()` hoặc `write()`, kernel có thể nhận một phần hoặc toàn bộ byte vào bộ đệm gửi. TCP sau đó đưa dữ liệu vào các segment, truyền đi và theo dõi phần dữ liệu chưa được xác nhận.

Một luồng đơn giản:

1. Ứng dụng gọi `send(fd, data, length, ...)`.
2. Kernel nhận một số byte vào bộ đệm gửi nếu còn tài nguyên và dung lượng.
3. TCP chọn byte phù hợp để truyền, dựa trên trạng thái kết nối, cửa sổ nhận, cửa sổ tắc nghẽn và điều kiện đường truyền.
4. Các segment được gửi đi.
5. Khi ACK xác nhận byte, kernel có thể giải phóng phần bộ nhớ tương ứng khỏi hàng đợi gửi.
6. Ứng dụng có thể tiếp tục ghi thêm dữ liệu khi bộ đệm có chỗ.

### send() không chờ ACK của peer

Trong trường hợp thông thường, `send()` trả về khi một số byte được kernel chấp nhận để gửi. Nó không đợi peer nhận byte, cũng không đợi ứng dụng peer đọc hoặc xử lý byte.

Ví dụ:

~~~c
const char *message = "hello";
ssize_t n = send(fd, message, 5, 0);
~~~

Nếu `n` bằng 5, điều đó cho biết 5 byte đã được chấp nhận ở phía cục bộ theo API. Nó không chứng minh 5 byte đã được gửi qua mạng hoặc đã được peer đọc. Nếu kết nối gặp lỗi sau đó, ứng dụng vẫn có thể nhận lỗi ở thao tác tiếp theo.

Ứng dụng cũng phải xử lý **partial write**: `send()` có thể trả về một số byte nhỏ hơn độ dài yêu cầu. Khi đó, ứng dụng cần tiếp tục gửi phần còn lại. Trên socket nonblocking, nếu bộ đệm gửi không còn chỗ, lời gọi có thể trả `EAGAIN` hoặc `EWOULDBLOCK` thay vì chờ.

### Khi nào bộ đệm gửi đầy?

Nếu ứng dụng ghi dữ liệu nhanh hơn tốc độ TCP có thể truyền và được xác nhận, dữ liệu tích tụ trong bộ đệm gửi. Khi không còn chỗ:

- Socket blocking có thể khiến `send()` chờ đến khi có dung lượng hoặc xảy ra lỗi.
- Socket nonblocking có thể trả `EAGAIN`/`EWOULDBLOCK`; ứng dụng cần chờ socket sẵn sàng ghi rồi thử lại.
- Một số API có thể trả số byte đã ghi một phần trước khi hết chỗ.

Đây là một dạng backpressure: tốc độ ghi của ứng dụng phải thích nghi với tốc độ mà hệ thống có thể chuyển dữ liệu đi. Nếu ứng dụng bỏ qua backpressure và tiếp tục tích lũy dữ liệu trong hàng đợi riêng của mình, độ trễ và mức sử dụng bộ nhớ có thể tăng.

## 3. Bộ đệm nhận TCP

Bộ đệm nhận (receive buffer) giữ dữ liệu TCP đã đến máy cục bộ nhưng chưa được ứng dụng đọc. TCP kiểm tra sequence number, xử lý dữ liệu đến sai thứ tự, loại bỏ bản sao và đưa byte vào luồng nhận theo thứ tự.

Khi ứng dụng gọi `recv()`, kernel lấy byte từ luồng nhận và trả cho ứng dụng. Nếu ứng dụng đọc chậm, dữ liệu tiếp tục tích tụ trong bộ đệm nhận.

Ví dụ:

~~~c
char buffer[4096];
ssize_t n = recv(fd, buffer, sizeof(buffer), 0);
~~~

Nếu `n` bằng 1200, ứng dụng đã đọc được 1200 byte. Không có yêu cầu rằng `recv()` phải trả đủ 4096 byte. Nó có thể trả về ít hơn vì lượng dữ liệu hiện có, trạng thái socket hoặc điều kiện thực thi. TCP là luồng byte nên một lần `recv()` không tương ứng với một thông điệp hoặc một TCP segment.

### Ứng dụng đọc dữ liệu sẽ giải phóng dung lượng

Khi ứng dụng đọc byte khỏi bộ đệm nhận, kernel có thêm không gian để nhận dữ liệu mới. Điều này liên quan trực tiếp đến flow control: TCP phía nhận quảng bá receive window để bên gửi biết lượng dữ liệu chưa được xác nhận mà nó còn có thể gửi vào phía nhận.

Nếu ứng dụng B ngừng đọc trong thời gian dài, bộ đệm nhận có thể đầy. B sẽ quảng bá cửa sổ nhỏ dần, cuối cùng có thể quảng bá zero window. A phải giảm hoặc tạm dừng gửi dữ liệu mới cho đến khi B có thể nhận thêm.

Bộ đệm nhận không nhất thiết chỉ chứa byte đã sắp xếp liên tục. TCP có thể tạm giữ các segment đến ngoài thứ tự trong khi chờ phần byte còn thiếu. Dù vậy, ứng dụng vẫn chỉ đọc được luồng byte theo thứ tự.

## 4. Receive window và flow control

TCP dùng **receive window (`rwnd`)** để bảo vệ máy nhận khỏi bị tràn bộ đệm. Bên nhận quảng bá giá trị cửa sổ trong TCP header; giá trị này cho bên gửi biết lượng byte tiếp theo mà nó có thể gửi mà chưa được xác nhận, tính từ acknowledgment point hiện tại.

Một cách hình dung đơn giản:

~~~text
Bộ đệm nhận của B
+------------------------------------------+
| Byte đã nhận, ứng dụng chưa đọc          |
+------------------------------------------+
                                           | vùng còn trống
                                           v
                                Receive window (rwnd)
~~~

Khi ứng dụng đọc dữ liệu, vùng trống tăng lên. B có thể quảng bá cửa sổ lớn hơn trong ACK hoặc một segment window update. A dùng thông tin đó để tiếp tục gửi.

### Ví dụ cửa sổ thay đổi

Giả sử bộ đệm nhận có dung lượng được phép quảng bá là 16 KiB:

| Sự kiện | Dữ liệu đang chiếm dụng | Cửa sổ còn quảng bá |
|---|---:|---:|
| Ban đầu | 0 KiB | 16 KiB |
| B nhận dữ liệu | 8 KiB | 8 KiB |
| Ứng dụng đọc 6 KiB | 2 KiB | Có thể tăng lên 14 KiB |
| Ứng dụng ngừng đọc, B nhận thêm dữ liệu | 16 KiB | 0 KiB |
| Ứng dụng đọc thêm dữ liệu | 10 KiB | Có thể mở lại cửa sổ |

Các số trên chỉ minh họa. Cách tính cửa sổ thực tế còn phụ thuộc TCP window scale, bộ nhớ socket được cấp phát, ngưỡng quảng bá và chính sách của hệ điều hành.

### Cửa sổ 16 bit và Window Scale

Trường Window trong TCP header cơ bản có độ dài 16 bit, nên giá trị chưa scale tối đa là 65.535 byte. Với kết nối có băng thông cao hoặc RTT lớn, kích thước đó có thể quá nhỏ để giữ đủ dữ liệu đang bay trên đường truyền.

TCP có tùy chọn **Window Scale** được thương lượng trong SYN/SYN-ACK. Hệ số scale áp dụng cho các trường Window sau khi bắt tay hoàn tất, cho phép quảng bá receive window lớn hơn 65.535 byte. Tùy chọn này không thể được bật tùy ý giữa kết nối nếu hai đầu chưa thương lượng trong handshake.

### Zero window

Nếu bộ đệm nhận không còn chỗ để nhận thêm byte, receiver có thể quảng bá cửa sổ bằng 0. Sender phải ngừng gửi dữ liệu mới vượt quá cửa sổ đó. Tuy nhiên, TCP vẫn cần cơ chế để phát hiện khi receiver đã có chỗ trở lại.

TCP sử dụng **zero-window probing** hoặc persist mechanism: sender định kỳ gửi probe để hỏi xem cửa sổ đã mở chưa. Receiver trả lời bằng ACK/window update với giá trị cửa sổ hiện tại. Cơ chế này tránh tình huống cả hai đầu chờ mãi nếu một window update bị mất.

Khi ứng dụng đọc dữ liệu và giải phóng bộ đệm, receiver quảng bá cửa sổ dương. Sender có thể tiếp tục truyền dữ liệu theo cửa sổ mới.

## 5. Flow control khác congestion control

Hai cơ chế này đều giới hạn lượng dữ liệu đang truyền nhưng bảo vệ những thành phần khác nhau.

| Cơ chế | Bảo vệ | Tín hiệu/chính sách |
|---|---|---|
| Flow control | Bộ đệm và khả năng xử lý của receiver | Receive window (`rwnd`) do receiver quảng bá |
| Congestion control | Mạng và các router trên đường truyền | Congestion window (`cwnd`) do sender điều chỉnh theo thuật toán TCP |

Lượng dữ liệu TCP có thể đang bay (in flight) thường bị giới hạn bởi cả `rwnd` và `cwnd`. Có thể hình dung giới hạn hiệu dụng xấp xỉ cửa sổ nhỏ hơn trong hai cửa sổ này:

\[
\text{effective send window} \approx \min(rwnd, cwnd)
\]

Đây là mô hình khái quát để hiểu giới hạn dữ liệu chưa được xác nhận; các thuật toán TCP và điều kiện triển khai có thêm chi tiết.

Ví dụ:

- Nếu receiver chỉ quảng bá `rwnd = 8 KiB` nhưng `cwnd = 64 KiB`, sender vẫn bị giới hạn bởi 8 KiB để bảo vệ bộ đệm nhận.
- Nếu receiver quảng bá `rwnd = 128 KiB` nhưng congestion control chỉ cho phép `cwnd = 24 KiB`, sender bị giới hạn bởi 24 KiB để tránh làm mạng quá tải.

Tăng bộ đệm nhận không tự động làm tăng tốc độ nếu bottleneck nằm ở congestion control, băng thông, RTT hoặc ứng dụng gửi.

## 6. Kích thước bộ đệm, RTT và throughput

Một kết nối TCP cần có đủ dữ liệu đang bay để tận dụng băng thông trên đường truyền. Một đại lượng hữu ích là **Bandwidth-Delay Product (BDP)**:

\[
BDP = \text{bandwidth} \times RTT
\]

Nếu băng thông tính bằng bit/giây và RTT tính bằng giây, chia kết quả cho 8 để đổi sang byte.

Ví dụ, đường truyền có băng thông 100 Mbit/s và RTT 40 ms:

\[
BDP = \frac{100\,000\,000 \times 0.04}{8}
= 500\,000 \text{ byte}
\]

Để giữ đường truyền bận liên tục, kết nối cần có khả năng duy trì lượng dữ liệu đang bay cùng bậc với BDP, nếu các yếu tố khác cho phép. Nếu receive window hoặc congestion window nhỏ hơn nhiều BDP, throughput có thể bị giới hạn vì sender phải chờ ACK trước khi gửi thêm.

BDP là công cụ ước lượng, không phải hướng dẫn rằng mọi socket phải đặt bộ đệm đúng bằng con số đó. TCP autotuning, window scaling, ứng dụng đọc/ghi, giới hạn bộ nhớ và chính sách hệ điều hành đều ảnh hưởng kích thước cần thiết.

### Bộ đệm quá nhỏ hoặc quá lớn

- **Quá nhỏ:** có thể giới hạn dữ liệu đang bay, làm giảm throughput trên đường truyền RTT cao.
- **Quá lớn:** có thể cho phép hàng đợi dữ liệu tích tụ lâu, làm tăng độ trễ khi ứng dụng hoặc đường truyền không theo kịp. Đây là một nguyên nhân góp phần vào bufferbloat.
- **Không cân đối:** bộ đệm gửi lớn trong khi peer đọc chậm có thể giữ nhiều dữ liệu chưa được ứng dụng xử lý; bộ đệm nhận quá nhỏ có thể làm sender thường xuyên bị giới hạn bởi `rwnd`.

Kích thước hợp lý phụ thuộc workload. Một dịch vụ truyền tệp lớn, một API tương tác và một ứng dụng thời gian thực có đặc điểm dữ liệu khác nhau.

## 7. Cấu hình SO_SNDBUF và SO_RCVBUF

Các API socket thường cung cấp:

- `SO_SNDBUF`: yêu cầu kích thước bộ đệm gửi.
- `SO_RCVBUF`: yêu cầu kích thước bộ đệm nhận.

Ví dụ C:

~~~c
#include <sys/socket.h>
#include <stdio.h>

int send_size = 256 * 1024;
int recv_size = 256 * 1024;

if (setsockopt(fd, SOL_SOCKET, SO_SNDBUF,
               &send_size, sizeof(send_size)) == -1) {
    perror("SO_SNDBUF");
}

if (setsockopt(fd, SOL_SOCKET, SO_RCVBUF,
               &recv_size, sizeof(recv_size)) == -1) {
    perror("SO_RCVBUF");
}
~~~

Để đọc lại giá trị mà hệ điều hành báo:

~~~c
int actual_size;
socklen_t size_len = sizeof(actual_size);

if (getsockopt(fd, SOL_SOCKET, SO_SNDBUF,
               &actual_size, &size_len) == 0) {
    printf("send buffer: %d\n", actual_size);
}
~~~

Giá trị yêu cầu không nhất thiết bằng giá trị được cấp. Kernel có thể áp dụng giới hạn tối thiểu/tối đa, tính thêm overhead quản lý bộ nhớ hoặc điều chỉnh tự động.

### Khác biệt của Linux

Linux có các giới hạn hệ thống liên quan đến socket memory và TCP buffer. TCP có thể tự điều chỉnh receive buffer trong một khoảng cấu hình. Việc ứng dụng đặt `SO_RCVBUF` có thể ảnh hưởng hoặc giới hạn cơ chế autotuning tùy cách cấu hình và phiên bản kernel.

Trên Linux, giá trị `SO_SNDBUF`/`SO_RCVBUF` đọc lại có thể lớn hơn giá trị yêu cầu vì kernel nhân đôi giá trị để tính overhead quản lý. Vì vậy, không nên so sánh trực tiếp con số trả về giữa các hệ điều hành mà không xem tài liệu.

Các tham số hệ thống Linux thường được xem xét gồm `net.core.rmem_max`, `net.core.wmem_max` và các ngưỡng TCP receive/send buffer trong `net.ipv4`. Chỉ quản trị viên có hiểu biết về tải thực tế mới nên thay đổi giới hạn toàn hệ thống; tăng các giá trị này có thể làm tăng mức dùng RAM.

### Windows và các nền tảng khác

Winsock cũng cung cấp `SO_SNDBUF` và `SO_RCVBUF`, nhưng giá trị mặc định, cách cấp phát, giới hạn và tương tác với autotuning khác Linux. BSD và macOS cũng có chính sách riêng.

Ứng dụng đa nền tảng nên:

1. Gọi `setsockopt()` và kiểm tra lỗi.
2. Đọc lại giá trị bằng `getsockopt()` nếu cần xác minh.
3. Đo throughput, độ trễ và bộ nhớ dưới tải thực.
4. Kiểm tra tài liệu của hệ điều hành đích thay vì giả định cùng một giá trị có cùng ý nghĩa trên mọi nền tảng.

## 8. Blocking, nonblocking và backpressure

Cách ứng dụng gọi socket quyết định cách nó phản ứng khi bộ đệm đầy hoặc rỗng.

### Socket blocking

Với socket blocking:

- `send()` có thể chờ khi bộ đệm gửi không đủ chỗ.
- `recv()` có thể chờ khi chưa có dữ liệu để trả về.
- Lời gọi có thể trả về ít byte hơn yêu cầu; blocking không đồng nghĩa phải chờ đủ toàn bộ buffer ứng dụng.

Nếu một thread bị chặn trong `send()`, điều đó thường cho thấy dữ liệu chưa thể được nhận thêm vào bộ đệm cục bộ. Ứng dụng nên có timeout hoặc kiến trúc xử lý phù hợp để tránh giữ thread vô thời hạn.

### Socket nonblocking

Với socket nonblocking:

- `send()` có thể trả về một phần dữ liệu hoặc lỗi `EAGAIN`/`EWOULDBLOCK` khi không còn chỗ.
- `recv()` có thể trả về `EAGAIN`/`EWOULDBLOCK` khi hiện chưa có byte nào để đọc.
- Ứng dụng dùng `select()`, `poll()`, `epoll` hoặc cơ chế tương đương để chờ socket sẵn sàng.

Sẵn sàng ghi không có nghĩa toàn bộ thông điệp lớn sẽ được gửi trong một lần. Ứng dụng vẫn cần theo dõi offset và gửi phần còn lại khi socket có thể ghi tiếp.

### Backpressure ở tầng ứng dụng

Nếu ứng dụng nhận dữ liệu nhưng xử lý chậm, hãy giới hạn hàng đợi nội bộ thay vì đọc vô hạn từ socket rồi giữ mọi dữ liệu trong RAM. Khi hàng đợi ứng dụng đạt ngưỡng, ứng dụng có thể tạm dừng đọc socket. Bộ đệm nhận TCP dần đầy và receive window giảm, khiến sender tự giảm hoặc tạm dừng tốc độ gửi.

Đây là cách backpressure lan từ ứng dụng nhận qua TCP đến ứng dụng gửi. Nó giúp hệ thống giữ bộ nhớ trong giới hạn và tránh để producer tạo dữ liệu nhanh hơn consumer có thể xử lý.

## 9. Bộ đệm UDP khác TCP như thế nào?

UDP cũng có bộ đệm gửi và nhận ở tầng socket, nhưng ngữ nghĩa dữ liệu khác TCP.

| Đặc điểm | TCP | UDP |
|---|---|---|
| Đơn vị ứng dụng nhận | Luồng byte | Datagram riêng biệt |
| Ranh giới gửi/nhận | Không giữ ranh giới thông điệp | Giữ ranh giới datagram |
| Bộ đệm nhận đầy | Receive window giảm; có thể quảng bá zero window | Datagram đến có thể bị drop nếu không còn chỗ |
| Flow control | Có `rwnd` tích hợp | Không có receive-window flow control ở tầng UDP |
| Gửi khi buffer đầy | Blocking có thể chờ; nonblocking có thể trả EAGAIN hoặc gửi một phần | Thường một datagram được gửi toàn bộ hoặc lời gọi thất bại; không có partial datagram theo ngữ nghĩa thông thường |
| Truyền lại | TCP tự xử lý | Ứng dụng tự thiết kế nếu cần |

Nếu bộ đệm nhận UDP đầy, kernel có thể loại bỏ datagram mới đến. Sender không tự nhận được một thông báo chuẩn rằng datagram đã bị drop do receive buffer đầy. Ứng dụng có thể dùng sequence number ở payload, số liệu socket hoặc thống kê hệ thống để phát hiện mất datagram.

Nếu buffer mà ứng dụng truyền cho `recvfrom()` nhỏ hơn datagram, dữ liệu datagram có thể bị cắt cụt theo API/hệ điều hành. Một số API cho phép phát hiện tình trạng truncation, ví dụ cờ `MSG_TRUNC`. Ứng dụng cần cấp buffer đủ lớn cho datagram dự kiến và kiểm tra cờ/kết quả nhận.

UDP không có flow control tích hợp như TCP. Nếu receiver xử lý chậm, sender vẫn có thể tiếp tục gửi cho đến khi các datagram bị drop hoặc ứng dụng tự điều tiết. Giao thức ứng dụng thời gian thực thường cần giới hạn tốc độ, theo dõi mất gói và tránh dồn quá nhiều datagram vào receiver.

## 10. Đọc dấu hiệu bộ đệm và flow control trong Wireshark

Khi phân tích TCP stream, hãy quan sát:

- `tcp.window_size_value`: giá trị window được quảng bá trong header.
- `tcp.window_size`: cửa sổ đã được Wireshark tính đến window scaling nếu có.
- `tcp.analysis.zero_window`: Wireshark phát hiện receiver quảng bá zero window.
- `tcp.analysis.window_update`: segment được phân tích là cập nhật cửa sổ.
- `tcp.analysis.zero_window_probe`: probe liên quan đến zero window nếu được nhận diện.

Tên trường filter có thể thay đổi theo phiên bản Wireshark. Có thể chọn trường trong packet details và dùng chức năng tạo filter thay vì đoán tên.

Một tình huống điển hình:

1. Receiver quảng bá receive window nhỏ dần.
2. Receiver gửi window bằng 0 vì buffer đầy.
3. Sender tạm dừng dữ liệu mới và có thể gửi zero-window probe.
4. Ứng dụng receiver đọc dữ liệu, giải phóng buffer.
5. Receiver gửi window update với cửa sổ dương.
6. Sender tiếp tục truyền theo giới hạn mới và congestion window.

Không nên kết luận chỉ từ zero window rằng mạng bị tắc nghẽn. Zero window thường chỉ ra receiver không còn chỗ hoặc ứng dụng nhận không đọc đủ nhanh. Congestion control là vấn đề khác, liên quan đến khả năng của đường truyền.

## 11. Ví dụ chẩn đoán: ứng dụng nhận đọc chậm

Một dịch vụ TCP nhận dữ liệu từ client nhưng CPU của worker bận xử lý một tác vụ khác. Worker không gọi `recv()` trong một khoảng thời gian.

Có thể quan sát chuỗi sau:

- Bộ đệm nhận của server dần tích tụ dữ liệu.
- Receive window server quảng bá giảm.
- Khi bộ đệm đạt giới hạn, server quảng bá zero window.
- Client ngừng gửi dữ liệu mới, dù ứng dụng client vẫn muốn gửi.
- Khi worker tiếp tục đọc, server quảng bá window update.
- Client tiếp tục gửi.

Cách điều tra:

1. Kiểm tra capture để xác định zero window bắt đầu ở thời điểm nào.
2. Xem tiến trình server có đang đọc socket hay bị chặn trong xử lý khác.
3. Kiểm tra kích thước bộ đệm và số lượng byte ứng dụng đang giữ trong queue.
4. Đo thời gian xử lý từng message và tốc độ tiêu thụ dữ liệu.
5. Kiểm tra liệu tăng concurrency, giảm tốc độ producer hoặc giới hạn hàng đợi nội bộ có giải quyết bottleneck tốt hơn tăng buffer hay không.

Nếu chỉ tăng `SO_RCVBUF`, vấn đề đọc chậm có thể xuất hiện muộn hơn nhưng vẫn xảy ra. Bộ đệm lớn hơn cũng có thể làm tăng thời gian dữ liệu chờ trong hàng đợi trước khi ứng dụng xử lý.

## 12. Những nhầm lẫn thường gặp

- **“send() trả về nghĩa là peer đã nhận dữ liệu.”** Sai. Dữ liệu có thể mới chỉ được kernel phía gửi nhận vào bộ đệm.
- **“recv() luôn trả về đúng số byte đã gửi.”** Sai. TCP là byte stream; một lần nhận có thể trả ít byte hơn yêu cầu.
- **“Bộ đệm gửi đầy nghĩa là mạng chắc chắn bị nghẽn.”** Chưa chắc. Peer đọc chậm, receive window nhỏ, ứng dụng gửi quá nhanh hoặc congestion control đều có thể giới hạn tốc độ.
- **“Zero window là congestion window bằng 0.”** Sai. Zero window là receive window do peer quảng bá; congestion window là giới hạn do sender quản lý.
- **“Tăng SO_RCVBUF luôn tăng throughput.”** Sai. Nó chỉ giúp khi receive buffer/window là bottleneck; throughput còn phụ thuộc RTT, congestion window, CPU và ứng dụng.
- **“SO_SNDBUF bằng số byte dữ liệu còn chưa được ACK chính xác.”** Không nhất thiết. Kernel có overhead, dữ liệu có thể đang ở nhiều trạng thái và cách tính bộ nhớ phụ thuộc hệ điều hành.
- **“UDP cũng tự dừng khi receiver hết buffer.”** Sai. UDP không có flow control tích hợp; datagram có thể bị drop khi buffer nhận đầy.
- **“Bộ đệm lớn luôn tốt.”** Sai. Bộ đệm lớn có thể tăng mức dùng RAM và độ trễ do hàng đợi dài.

## 13. Tự kiểm tra

**Câu 1:** `send()` trả về số byte bằng độ dài dữ liệu. Điều đó chứng minh điều gì?

**Trả lời:** Kernel phía gửi đã chấp nhận số byte đó theo API. Nó không chứng minh peer TCP đã nhận hoặc ứng dụng peer đã xử lý dữ liệu.

**Câu 2:** Vì sao ứng dụng đọc chậm có thể khiến sender TCP ngừng gửi?

**Trả lời:** Dữ liệu tích tụ trong receive buffer. Receiver giảm `rwnd`, có thể quảng bá zero window, khiến sender phải giảm hoặc tạm dừng lượng dữ liệu chưa được xác nhận.

**Câu 3:** `rwnd` và `cwnd` khác nhau thế nào?

**Trả lời:** `rwnd` do receiver quảng bá để bảo vệ bộ đệm nhận; `cwnd` do sender điều chỉnh để kiểm soát tắc nghẽn mạng. Lượng dữ liệu đang bay bị giới hạn bởi cả hai.

**Câu 4:** Nếu UDP receive buffer đầy, điều gì thường xảy ra?

**Trả lời:** Datagram mới có thể bị drop. UDP không tự quảng bá receive window hoặc truyền lại datagram bị mất.

**Câu 5:** Vì sao cần đo BDP khi đánh giá buffer trên đường truyền RTT cao?

**Trả lời:** BDP ước lượng lượng dữ liệu cần đang bay để tận dụng băng thông. Cửa sổ quá nhỏ so với BDP có thể giới hạn throughput, nhưng giá trị buffer vẫn phải phù hợp bộ nhớ và workload.

**Câu 6:** Muốn xác nhận peer đã xử lý một yêu cầu quan trọng, chỉ chờ TCP ACK có đủ không?

**Trả lời:** Không. TCP ACK xác nhận byte ở ngăn xếp TCP peer; ứng dụng cần phản hồi ở tầng nghiệp vụ để xác nhận yêu cầu đã được xử lý.

## Ghi nhớ

Bộ đệm gửi giữ byte ứng dụng đã giao cho kernel để TCP truyền và chờ xác nhận; bộ đệm nhận giữ byte đã đến để ứng dụng đọc theo thứ tự. `send()` không đồng nghĩa peer đã nhận, còn `recv()` không giữ ranh giới thông điệp. Receive window (`rwnd`) phản ánh khả năng nhận của peer và tạo flow control; congestion window (`cwnd`) giới hạn gửi theo tình trạng mạng. Khi receiver đọc chậm, cửa sổ có thể giảm về zero và sender tạm dừng cho đến window update. UDP giữ datagram riêng biệt nhưng không có flow control tích hợp, nên buffer nhận đầy có thể làm mất datagram. Hãy đo workload và BDP trước khi chỉnh kích thước buffer, đồng thời kiểm tra khác biệt giữa các hệ điều hành.

