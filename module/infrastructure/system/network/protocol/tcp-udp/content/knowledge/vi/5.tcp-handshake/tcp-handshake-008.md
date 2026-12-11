# SYN backlog, hàng đợi accept và giới hạn tiếp nhận

Khi một máy chủ TCP nhận nhiều yêu cầu kết nối trong thời gian ngắn, khả năng tiếp nhận không chỉ phụ thuộc vào băng thông hay số luồng xử lý của ứng dụng. Ngăn xếp TCP của hệ điều hành còn phải giữ trạng thái cho các kết nối đang bắt tay và xếp những kết nối đã hoàn tất bắt tay để ứng dụng gọi **accept()**. Hai hàng đợi này thường được gọi là **SYN backlog** và **accept queue**.

Hiểu rõ hai hàng đợi giúp giải thích vì sao máy khách có thể gặp timeout hoặc kết nối chậm dù máy chủ vẫn ping được, vì sao **listen(backlog)** không đồng nghĩa với số kết nối đang phục vụ, và vì sao tăng backlog đơn thuần không giải quyết được tình trạng ứng dụng xử lý kết nối quá chậm.

Trong module NETWORK_PROTOCOL_TCP_UDP, TCP là giao thức truyền luồng byte có kết nối. Trước khi ứng dụng trao đổi luồng dữ liệu, hai đầu hoàn thành three-way handshake. Hệ điều hành quản lý phần lớn trạng thái bắt tay và hàng đợi kết nối; ứng dụng nhận socket đã kết nối thông qua API **accept()**.

## 1. Ôn lại three-way handshake

Một kết nối TCP mới thường được thiết lập qua ba segment:

1. Máy khách gửi **SYN** để yêu cầu mở kết nối và thông báo số thứ tự khởi đầu (Initial Sequence Number, ISN).
2. Máy chủ phản hồi **SYN-ACK**, xác nhận SYN của máy khách và thông báo ISN của máy chủ.
3. Máy khách gửi **ACK** để xác nhận SYN-ACK. Sau khi bắt tay hoàn tất, hai phía có thể truyền dữ liệu theo luồng TCP.

~~~mermaid
sequenceDiagram
    participant C as Máy khách
    participant K as TCP stack máy chủ
    participant A as Ứng dụng máy chủ
    C->>K: SYN
    Note over K: Tạo trạng thái yêu cầu kết nối
    K-->>C: SYN-ACK
    C->>K: ACK
    Note over K: Kết nối hoàn tất, chờ accept()
    K->>A: accept() trả về socket mới
    Note over C,A: Ứng dụng trao đổi dữ liệu
~~~

Ứng dụng máy chủ thường gọi **socket()**, **bind()** và **listen()** trước khi gọi **accept()** trong một vòng lặp. Socket truyền cho **listen()** là **listening socket**. Mỗi lần **accept()** thành công, hệ điều hành trả về một socket mới đại diện cho một kết nối TCP cụ thể; listening socket tiếp tục chờ các kết nối khác.

Điểm quan trọng là quá trình bắt tay TCP được xử lý bởi ngăn xếp mạng của hệ điều hành. Ứng dụng không phải tự đọc từng SYN rồi gửi SYN-ACK. Tuy nhiên, ứng dụng phải gọi **accept()** để lấy các kết nối đã hoàn tất bắt tay và bắt đầu xử lý chúng ở tầng ứng dụng.

## 2. Hai hàng đợi có vai trò khác nhau

Trên Linux, có thể hình dung việc tiếp nhận kết nối bằng hai hàng đợi riêng:

- **SYN backlog (hàng đợi kết nối chưa hoàn tất):** giữ trạng thái các yêu cầu đã nhận SYN và đang chờ hoàn thành bắt tay, thường là các yêu cầu ở trạng thái SYN-RECEIVED.
- **Accept queue (hàng đợi kết nối đã hoàn tất):** giữ các socket đã hoàn tất bắt tay TCP nhưng ứng dụng chưa lấy ra bằng **accept()**.

~~~mermaid
flowchart TD
    S["SYN từ máy khách"] --> Q1["SYN backlog<br/>Yêu cầu đang bắt tay"]
    Q1 -->|Gửi SYN-ACK, nhận ACK hợp lệ| Q2["Accept queue<br/>Kết nối đã established"]
    Q2 -->|Ứng dụng gọi accept()| A["Socket kết nối được trả cho ứng dụng"]
    A --> W["Ứng dụng xử lý kết nối"]
    Q1 -->|Hết thời gian / bị loại bỏ| X["Yêu cầu không được hoàn tất"]
    Q2 -->|Hàng đợi đầy| Y["Áp lực tiếp nhận / overflow"]
~~~

Tên gọi và cách triển khai nội bộ có thể khác giữa các hệ điều hành. Mô hình hai hàng đợi trên mô tả cách Linux tổ chức các yêu cầu bắt tay chưa hoàn tất và các kết nối đã hoàn tất đang chờ **accept()**. Không nên áp dụng nguyên xi tên sysctl hoặc cách đếm của Linux cho Windows, BSD hay các hệ điều hành khác.

### SYN backlog

Khi SYN đến, TCP stack cần lưu trạng thái để biết đã nhận yêu cầu từ địa chỉ và cổng nào, sequence number nào đã được đề xuất, và cần xử lý ra sao nếu SYN-ACK phải gửi lại. Trạng thái này chiếm bộ nhớ và tài nguyên kernel.

Nếu máy chủ nhận nhiều SYN cùng lúc, hàng đợi yêu cầu chưa hoàn tất có thể tăng nhanh. Một số yêu cầu là kết nối hợp lệ nhưng máy khách phản hồi chậm; một số có thể bị mất gói; một số có thể là lưu lượng giả mạo trong một cuộc tấn công SYN flood.

Nếu hàng đợi SYN không còn khả năng tiếp nhận, kernel có thể bỏ qua hoặc xử lý hạn chế các yêu cầu mới tùy hệ điều hành và cấu hình. Máy khách hợp lệ có thể phải retransmit SYN hoặc gặp timeout. SYN backlog quá nhỏ khiến máy chủ dễ bị ảnh hưởng bởi các đợt kết nối dồn dập.

### Accept queue

Sau khi bắt tay hoàn tất, kết nối cần chờ ứng dụng gọi **accept()**. Nếu ứng dụng xử lý kết nối mới chậm, hoặc vòng lặp accept bị chặn quá lâu, số kết nối hoàn tất đang chờ sẽ tăng lên.

Khi accept queue đầy, kernel không thể xếp thêm kết nối mới vào hàng đợi theo cách bình thường. Máy khách có thể thấy kết nối bị trì hoãn, retransmission hoặc reset tùy hệ điều hành và cấu hình. Trên Linux, hành vi khi accept queue tràn còn chịu ảnh hưởng của **tcp_abort_on_overflow**.

Một kết nối đã hoàn tất bắt tay ở tầng TCP không đồng nghĩa ứng dụng đã gọi **accept()** và sẵn sàng xử lý yêu cầu. Socket có thể đang nằm trong accept queue trong lúc máy khách đã nhận được phản hồi của handshake.

## 3. listen(backlog) điều khiển điều gì?

Trong socket API, **listen()** chuyển một socket đã bind sang trạng thái lắng nghe kết nối. Tham số **backlog** yêu cầu hệ điều hành dành chỗ cho số lượng kết nối đang chờ ứng dụng chấp nhận.

Ví dụ:

~~~c
int backlog = 256;
if (listen(server_fd, backlog) < 0) {
    perror("listen");
}
~~~

Trên Linux hiện đại, tham số **backlog** chủ yếu giới hạn số kết nối đã hoàn tất bắt tay nhưng chưa được ứng dụng **accept()**. Giá trị thực tế còn bị giới hạn bởi **net.core.somaxconn**. Nếu ứng dụng yêu cầu backlog lớn hơn mức hệ thống cho phép, kernel có thể áp dụng giới hạn hệ thống.

SYN backlog là cơ chế riêng cho các yêu cầu bắt tay chưa hoàn tất. Trên Linux, nó chịu ảnh hưởng của **net.ipv4.tcp_max_syn_backlog**, cùng với tài nguyên kernel và các cơ chế bảo vệ khác. Vì vậy, không nên diễn giải tham số **listen(backlog)** như một con số duy nhất đại diện cho tổng số kết nối đang bắt tay cộng với kết nối chờ accept.

Chi tiết chính xác của **backlog** và cách kernel giới hạn hàng đợi phụ thuộc hệ điều hành, phiên bản và cấu hình. Tài liệu của nền tảng đang triển khai là nguồn chuẩn để xác định ngữ nghĩa và giới hạn cụ thể.

## 4. Phân biệt hàng đợi với số kết nối đang hoạt động

Backlog không phải là giới hạn tổng số socket đang kết nối và cũng không phải số lượng worker của ứng dụng. Cần phân biệt ít nhất bốn nhóm:

| Nhóm | Trạng thái | Ai đang quản lý chính? |
|---|---|---|
| Yêu cầu SYN chưa hoàn tất | Bắt tay chưa hoàn thành | TCP stack/kernel |
| Kết nối đã hoàn tất, đang chờ accept | TCP established nhưng ứng dụng chưa lấy socket | TCP stack/kernel |
| Kết nối đã được accept | Ứng dụng đã nhận socket và đang xử lý hoặc chờ xử lý | Ứng dụng và TCP stack |
| Kết nối đã đóng hoặc đang đóng | Đang giải phóng tài nguyên hoặc chờ trạng thái TCP kết thúc | TCP stack/kernel |

Một máy chủ có thể có hàng nghìn kết nối đã được accept đang hoạt động trong khi accept queue gần như rỗng, nếu ứng dụng tiếp nhận kết nối nhanh và giữ socket lâu. Ngược lại, accept queue có thể đầy dù tổng số kết nối đang phục vụ chưa lớn, nếu ứng dụng ngừng gọi **accept()** trong một khoảng thời gian.

Vì vậy, khi điều tra lỗi, cần đo riêng số yêu cầu bắt tay chưa hoàn tất, số kết nối chờ accept, số kết nối đã accept và số worker thực sự đang bận.

## 5. Điều gì làm hàng đợi bị đầy?

### Lưu lượng kết nối tăng đột biến

Một đợt truy cập đồng thời, reconnect sau sự cố hoặc tác vụ retry từ nhiều máy khách có thể làm lượng SYN tăng mạnh trong thời gian ngắn. Ngay cả khi lưu lượng dữ liệu sau đó thấp, chi phí tạo kết nối và hoàn thành handshake vẫn có thể làm hàng đợi tăng.

### Ứng dụng accept quá chậm

Ví dụ, một vòng lặp accept nhận kết nối rồi thực hiện truy vấn cơ sở dữ liệu đồng bộ mất vài giây trước khi quay lại nhận kết nối tiếp theo. Trong thời gian đó, các kết nối mới tiếp tục hoàn tất bắt tay và chờ trong accept queue.

Một lỗi khác là ứng dụng chỉ gọi **accept()** sau khi hoàn tất công việc của một kết nối trước đó. Nếu công việc này có thời gian xử lý không ổn định, hàng đợi có thể đầy khi có burst traffic.

### Máy chủ thiếu tài nguyên

CPU quá tải, thiếu bộ nhớ, giới hạn file descriptor hoặc lỗi cấp phát socket có thể làm ứng dụng không lấy được kết nối mới đủ nhanh. Tăng backlog có thể tạm hấp thụ burst nhưng cũng làm nhiều kết nối chờ lâu hơn và tiêu thụ thêm tài nguyên.

### SYN flood

Trong một cuộc tấn công SYN flood, kẻ tấn công gửi nhiều SYN nhưng không hoàn tất bắt tay. Nếu nguồn giả mạo hoặc không phản hồi, máy chủ phải giữ trạng thái yêu cầu trong một khoảng thời gian và có thể chịu áp lực lên SYN backlog.

SYN flood chủ yếu nhắm vào trạng thái bắt tay chưa hoàn tất, khác với tình trạng accept queue đầy do ứng dụng không accept kịp. Hai hiện tượng có thể cùng xảy ra trong một đợt quá tải nhưng cần được chẩn đoán riêng.

## 6. SYN cookies giúp gì và không giúp gì?

**SYN cookies** là kỹ thuật giảm nhu cầu lưu trạng thái cho từng yêu cầu SYN trước khi máy khách chứng minh có thể nhận SYN-ACK. Thay vì lưu toàn bộ trạng thái bắt tay ngay lúc nhận SYN, máy chủ mã hóa một phần thông tin cần thiết vào giá trị sequence number trong SYN-ACK. Khi ACK cuối cùng quay lại hợp lệ, máy chủ có thể kiểm tra cookie và tạo trạng thái kết nối.

~~~mermaid
sequenceDiagram
    participant C as Máy khách
    participant K as TCP stack có SYN cookies
    C->>K: SYN
    Note over K: Tạo cookie trong sequence number
    K-->>C: SYN-ACK chứa cookie
    C->>K: ACK hợp lệ
    Note over K: Kiểm tra cookie, tạo trạng thái kết nối
    Note over K: Kết nối hoàn tất, chờ accept()
~~~

SYN cookies giúp giảm áp lực bộ nhớ của hàng đợi SYN trong tình huống nhiều yêu cầu chưa hoàn tất. Chúng không làm tăng tốc độ xử lý của ứng dụng và không giải quyết trực tiếp accept queue bị đầy. Khi ACK hợp lệ đến, kết nối vẫn cần được tạo và đưa vào quy trình tiếp nhận thông thường.

Vì cookie phải mã hóa thông tin vào sequence number, một số tùy chọn TCP có thể khó bảo toàn đầy đủ trong các triển khai hoặc chế độ cũ. Các hệ điều hành hiện đại có thể hỗ trợ một số tùy chọn qua cơ chế cookie mở rộng, nhưng mức hỗ trợ phụ thuộc phiên bản. Không nên coi SYN cookies là giải pháp thay thế cho việc theo dõi tải và cấu hình tài nguyên.

SYN cookies là một lớp phòng vệ cho tình trạng SYN backlog chịu áp lực. Chúng không phải bộ lọc chống mọi loại DDoS, không ngăn lưu lượng lớn làm nghẽn băng thông và không thay thế firewall, rate limiting, lọc ở biên mạng hoặc năng lực hấp thụ của hạ tầng.

## 7. Quan sát hàng đợi trên Linux

Các công cụ sau giúp xác định hàng đợi và trạng thái kết nối. Tên lệnh, trường hiển thị và bộ đếm có thể khác trên hệ điều hành khác.

### Xem listening socket

~~~bash
ss -lnt
~~~

Trên Linux, với socket đang LISTEN, cột **Recv-Q** thường thể hiện số kết nối đã hoàn tất đang chờ ứng dụng accept; **Send-Q** thể hiện giới hạn backlog đang áp dụng cho hàng đợi này. Nếu **Recv-Q** thường xuyên tiến sát **Send-Q**, ứng dụng có thể đang accept không kịp hoặc backlog được cấu hình quá thấp so với burst.

Ví dụ đầu ra minh họa:

~~~text
State  Recv-Q Send-Q Local Address:Port
LISTEN  180    256   0.0.0.0:8080
~~~

Trong ví dụ, 180 kết nối đang chờ accept trên một backlog tối đa 256 theo cách hiển thị của Linux. Đây là ảnh chụp tại một thời điểm; cần quan sát theo thời gian để xác định hàng đợi có liên tục đầy hay chỉ tăng ngắn hạn.

### Xem các yêu cầu bắt tay chưa hoàn tất

~~~bash
ss -nt state syn-recv
~~~

Lệnh này liệt kê các socket hoặc yêu cầu TCP đang ở trạng thái SYN-RECV mà công cụ có thể quan sát. Số lượng lớn kéo dài có thể gợi ý SYN backlog chịu áp lực, máy khách phản hồi chậm, mất gói hoặc SYN flood. Cần đối chiếu với lưu lượng thực tế và bộ đếm kernel trước khi kết luận là tấn công.

Có thể lọc theo cổng dịch vụ:

~~~bash
ss -nt state syn-recv sport = :8080
~~~

### Xem giới hạn và bộ đếm kernel

Trên Linux, các tham số thường được kiểm tra gồm:

~~~bash
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_max_syn_backlog
sysctl net.ipv4.tcp_syncookies
sysctl net.ipv4.tcp_abort_on_overflow
~~~

Ý nghĩa khái quát:

- **net.core.somaxconn**: giới hạn trên hệ thống cho backlog mà ứng dụng truyền vào **listen()**.
- **net.ipv4.tcp_max_syn_backlog**: giới hạn/cấu hình liên quan đến số yêu cầu kết nối chưa hoàn tất được giữ cho mỗi listener.
- **net.ipv4.tcp_syncookies**: điều khiển hành vi SYN cookies theo hỗ trợ của kernel.
- **net.ipv4.tcp_abort_on_overflow**: điều khiển cách kernel phản ứng với một số trường hợp accept queue bị tràn.

Các bộ đếm TCP mở rộng có thể cung cấp thêm bằng chứng:

~~~bash
nstat -az | grep -E 'TcpExt(ListenOverflows|ListenDrops|Syncookies)'
~~~

Trong đó, **ListenOverflows** và **ListenDrops** có thể giúp nhận diện áp lực hoặc loại bỏ liên quan đến hàng đợi lắng nghe; **SyncookiesSent**, **SyncookiesRecv** và **SyncookiesFailed** cung cấp thông tin về hoạt động SYN cookies. Đây là các bộ đếm tích lũy kể từ thời điểm khởi động hoặc lần reset tương ứng; hãy so sánh mức tăng trong một khoảng thời gian, không chỉ nhìn một giá trị tuyệt đối.

## 8. Đọc dấu hiệu trong packet capture

Một capture ở phía máy chủ hoặc cổng mirror có thể giúp phân biệt lỗi ở giai đoạn bắt tay và lỗi sau khi kết nối đã thiết lập.

| Dấu hiệu | Khả năng cần kiểm tra |
|---|---|
| Nhiều SYN đến nhưng ít SYN-ACK phản hồi | Máy chủ quá tải, SYN backlog chịu áp lực, firewall hoặc chính sách lọc |
| SYN-ACK được gửi lặp lại | ACK cuối bị mất, máy khách không phản hồi hoặc đường truyền có vấn đề |
| Three-way handshake hoàn tất nhưng ứng dụng phản hồi chậm | Kết nối có thể đang chờ trong accept queue hoặc ứng dụng chưa xử lý |
| Nhiều kết nối SYN-RECV tồn tại lâu | Máy khách không hoàn tất bắt tay, mất gói hoặc SYN flood |
| Recv-Q của listener thường xuyên bằng Send-Q | Accept queue chạm giới hạn; kiểm tra vòng lặp accept và tải ứng dụng |
| ListenOverflows/ListenDrops tăng | Có áp lực tiếp nhận ở listener; đối chiếu hàng đợi và thời điểm tải tăng |

Không nên kết luận accept queue đầy chỉ từ việc thấy nhiều SYN-ACK. SYN-ACK có thể được retransmit vì ACK cuối bị mất trên đường truyền. Cần kết hợp capture hai đầu, **ss**, bộ đếm kernel và log ứng dụng.

Một số display filter Wireshark hữu ích:

~~~text
tcp.flags.syn == 1
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.ack == 1 && tcp.flags.syn == 0
tcp.analysis.retransmission
tcp.analysis.syn_retransmission
~~~

Các filter này giúp tìm segment theo cờ và nhãn phân tích của Wireshark. Nhãn retransmission là suy luận từ capture; nếu điểm bắt gói bỏ lỡ một segment, kết quả phân tích có thể không phản ánh chính xác những gì hai đầu đã nhận.

## 9. Thiết kế ứng dụng để accept kịp thời

Một máy chủ TCP có tải lớn nên tách việc nhận kết nối khỏi công việc xử lý dài. Vòng lặp accept cần lấy socket mới nhanh chóng, thiết lập trạng thái tối thiểu rồi chuyển công việc cho worker pool hoặc event loop.

Ví dụ minh họa:

~~~c
for (;;) {
    int client_fd = accept4(
        server_fd,
        NULL,
        NULL,
        SOCK_NONBLOCK | SOCK_CLOEXEC
    );

    if (client_fd >= 0) {
        if (enqueue_connection(client_fd) < 0) {
            close(client_fd);
        }
        continue;
    }

    if (errno == EINTR) {
        continue;
    }

    if (errno == EAGAIN || errno == EWOULDBLOCK) {
        break;
    }

    perror("accept4");
    break;
}
~~~

Đây là phần minh họa cho vòng lặp accept không chặn, giả định **server_fd** đã được cấu hình phù hợp và **enqueue_connection()** là hàm của ứng dụng. Trong máy chủ dùng edge-triggered event loop, cần tiếp tục accept cho đến khi nhận **EAGAIN**/**EWOULDBLOCK**, nếu không có thể bỏ lỡ việc xử lý các kết nối đang chờ. Với mô hình thread-per-connection hoặc blocking accept, cách tổ chức vòng lặp sẽ khác.

Các biện pháp thiết kế thường hữu ích:

- Giữ phần xử lý ngay sau **accept()** ngắn; không chạy truy vấn dài hoặc gọi dịch vụ ngoài đồng bộ ngay trong vòng lặp nhận kết nối.
- Dùng worker pool hoặc event loop với giới hạn rõ ràng cho số công việc đồng thời.
- Theo dõi số socket đã accept, số worker bận, độ dài hàng đợi nội bộ và thời gian chờ trước khi xử lý.
- Đặt timeout và giới hạn tài nguyên cho kết nối nhàn rỗi hoặc gửi dữ liệu quá chậm.
- Khi worker queue nội bộ đầy, có chính sách từ chối hoặc đóng kết nối phù hợp thay vì giữ socket vô hạn.
- Dùng cơ chế backpressure để ứng dụng và upstream không tạo thêm kết nối nhanh hơn khả năng xử lý.

Tăng số worker không phải lúc nào cũng giúp. Nếu CPU, cơ sở dữ liệu hoặc dịch vụ phụ trợ đã quá tải, nhiều worker hơn có thể làm tranh chấp tài nguyên và tăng độ trễ. Hãy tìm nút thắt trước khi thay đổi mức đồng thời.

## 10. Điều chỉnh backlog có kiểm soát

Trên Linux, ứng dụng đặt backlog trong lời gọi **listen()**, còn hệ thống áp dụng giới hạn như **somaxconn**. Nếu thấy accept queue thường xuyên đầy trong khi ứng dụng vẫn accept đều và tài nguyên còn dư, có thể cần xem xét tăng backlog và giới hạn hệ thống tương ứng.

Trước khi tăng, hãy kiểm tra:

1. Ứng dụng có đang gọi **accept()** liên tục không?
2. Worker pool hoặc hàng đợi nội bộ có đang đầy không?
3. CPU, bộ nhớ và giới hạn file descriptor còn đủ không?
4. Tình trạng đầy là burst ngắn hay kéo dài?
5. Các bộ đếm ListenOverflows/ListenDrops tăng vào cùng thời điểm nào?
6. SYN backlog có chịu áp lực riêng hay vấn đề chỉ nằm ở accept queue?

Backlog lớn hơn có thể hấp thụ burst trong thời gian ngắn, nhưng cũng cho phép nhiều kết nối chờ hơn. Nếu ứng dụng xử lý chậm kéo dài, người dùng chỉ phải chờ lâu hơn trước khi timeout. Backlog không tạo thêm CPU, worker, bộ nhớ hoặc thông lượng cho dịch vụ.

Không nên thay đổi **tcp_max_syn_backlog**, **somaxconn**, **tcp_syncookies** hay **tcp_abort_on_overflow** một cách máy móc. Ghi lại giá trị trước khi đổi, thay đổi có kiểm soát, quan sát bộ đếm và thử tải, rồi xác minh hành vi kết nối ở cả phía máy khách lẫn máy chủ.

## 11. Tình huống thực tế

### Máy chủ vừa khởi động nhận một đợt truy cập lớn

Nhiều máy khách đồng thời reconnect sau khi dịch vụ khôi phục. SYN backlog và accept queue đều tăng trong thời gian ngắn. Nếu SYN backlog chạm giới hạn, một số yêu cầu có thể bị trì hoãn hoặc mất. Nếu accept queue chạm giới hạn, các kết nối đã bắt tay có thể không được ứng dụng lấy ra kịp.

Hướng điều tra là quan sát riêng số SYN-RECV, Recv-Q/Send-Q của listener và các bộ đếm ListenOverflows/ListenDrops. Ứng dụng có thể cần stagger reconnect ở máy khách, tăng năng lực accept hoặc điều chỉnh backlog sau khi xác định tài nguyên còn đủ.

### connect() thành công nhưng dịch vụ phản hồi chậm

Máy khách gọi **connect()** và hoàn thành handshake, nhưng ứng dụng máy chủ đang bận hoặc không gọi **accept()** đủ nhanh. Kết nối có thể nằm trong accept queue trước khi tiến trình nhận socket. Điều này giải thích vì sao handshake thành công không chứng minh tầng ứng dụng đã sẵn sàng xử lý yêu cầu.

Hãy so sánh timestamp của handshake trong capture với log lúc ứng dụng gọi **accept()** và thời điểm gửi phản hồi đầu tiên. Nếu khoảng cách lớn, cần xem vòng lặp accept, worker pool và hàng đợi xử lý nội bộ.

### SYN flood làm tăng SYN-RECV

Máy chủ ghi nhận nhiều yêu cầu SYN-RECV kéo dài, trong khi số kết nối hợp lệ thấp. Cần kiểm tra nguồn và mẫu lưu lượng, bộ đếm SYN cookies, firewall và hệ thống bảo vệ ở biên. SYN cookies có thể giảm áp lực trạng thái bắt tay, nhưng vẫn cần lọc lưu lượng và bảo vệ năng lực mạng tổng thể.

### Accept queue liên tục chạm giới hạn

**ss -lnt** cho thấy **Recv-Q** thường xuyên bằng **Send-Q**; ListenOverflows tăng cùng lúc. Nếu SYN-RECV không tăng tương ứng, vấn đề có thể nằm ở tốc độ ứng dụng accept hoặc xử lý kết nối. Kiểm tra thời gian CPU trong callback accept, việc gọi dịch vụ phụ trợ đồng bộ, số worker và giới hạn hàng đợi nội bộ trước khi tăng backlog.

## 12. Ghi nhớ

- SYN backlog giữ các yêu cầu kết nối chưa hoàn tất bắt tay; accept queue giữ các kết nối đã hoàn tất nhưng ứng dụng chưa **accept()**.
- Trên Linux, **listen(backlog)** chủ yếu giới hạn hàng đợi kết nối hoàn tất đang chờ accept và bị giới hạn bởi **net.core.somaxconn**.
- **net.ipv4.tcp_max_syn_backlog** liên quan đến hàng đợi SYN chưa hoàn tất; nó không thay thế backlog của **listen()**.
- Backlog không phải tổng số kết nối đang hoạt động và không phải số worker của ứng dụng.
- SYN cookies giảm nhu cầu giữ trạng thái cho yêu cầu SYN chưa hoàn tất; chúng không giải quyết accept queue đầy.
- **ss**, **nstat**, sysctl, packet capture và log ứng dụng cần được dùng cùng nhau để tìm đúng hàng đợi đang chịu áp lực.
- Tăng backlog chỉ giúp hấp thụ burst trong giới hạn tài nguyên; ứng dụng vẫn phải accept nhanh và xử lý kết nối có kiểm soát.

Khi chẩn đoán một máy chủ TCP không tiếp nhận được kết nối mới, hãy xác định yêu cầu đang mắc ở giai đoạn SYN hay đã hoàn tất bắt tay và đang chờ **accept()**. Phân biệt đúng hai hàng đợi sẽ giúp chọn biện pháp phù hợp ở kernel, cấu hình listener và kiến trúc ứng dụng.
