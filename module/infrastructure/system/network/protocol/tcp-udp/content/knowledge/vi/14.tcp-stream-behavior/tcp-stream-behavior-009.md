# Kết nối nửa sống, mất mạng im lặng và phát hiện lỗi

Một socket TCP có thể vẫn ở trạng thái **ESTABLISHED** trong khi đường truyền đã hỏng, máy bên kia đã tắt hoặc thiết bị NAT đã xóa trạng thái kết nối. Ứng dụng nhìn thấy socket còn mở nhưng không nhận được phản hồi. Đây là tình huống thường được gọi là **kết nối nửa sống (half-alive connection)** hoặc kết nối stale. TCP không có cách thông báo tức thời rằng peer đã biến mất nếu không có segment nào được gửi và không có phản hồi nào đến.

Khi ứng dụng gửi dữ liệu, TCP có thể phát hiện sự cố qua retransmission và timeout. Khi kết nối nhàn rỗi, cơ chế TCP keepalive hoặc heartbeat ở tầng ứng dụng có thể chủ động kiểm tra. Thiết kế phát hiện lỗi cần cân bằng giữa thời gian phát hiện, lưu lượng probe, khả năng chịu lỗi tạm thời và nguy cơ kết luận nhầm một peer chậm là peer đã chết.

Trong module NETWORK_PROTOCOL_TCP_UDP, TCP cung cấp luồng byte tin cậy giữa hai đầu, nhưng trạng thái kết nối ở một đầu không chứng minh toàn bộ đường truyền và tiến trình ở đầu kia vẫn hoạt động. Bài học này phân biệt kết nối half-open với half-closed, giải thích mất mạng im lặng, keepalive, heartbeat, timeout và cách phục hồi an toàn.

## 1. Kết nối TCP có thể stale dù vẫn ở ESTABLISHED

Sau three-way handshake, hai TCP stack lưu trạng thái kết nối. Mỗi bên biết sequence number, cửa sổ nhận, các bộ định thời và trạng thái đóng của peer. Nếu không có FIN hoặc RST đến, một đầu có thể tiếp tục hiển thị socket ở trạng thái **ESTABLISHED**.

Tuy nhiên, trạng thái này chỉ phản ánh điều mà TCP stack cục bộ biết. Nó không phải phép kiểm tra liên tục rằng:

- Máy bên kia vẫn bật và tiến trình ứng dụng vẫn chạy.
- Đường truyền hai chiều còn hoạt động.
- Router, firewall, NAT, proxy hoặc load balancer vẫn giữ trạng thái kết nối.
- Ứng dụng ở peer vẫn đọc và xử lý dữ liệu.
- Yêu cầu nghiệp vụ gần nhất đã được thực hiện thành công.

Ví dụ, client kết nối đến server qua Wi-Fi. Sau đó laptop chuyển sang mạng khác hoặc router bị mất điện. Không có FIN hay RST được gửi về client. Socket ở client có thể vẫn hiển thị ESTABLISHED cho đến khi có dữ liệu cần truyền, retransmission thất bại hoặc một probe phát hiện peer không phản hồi.

Một lời gọi send() thành công cũng không chứng minh peer đã nhận dữ liệu. Lời gọi này thường chỉ cho biết dữ liệu đã được chấp nhận vào bộ đệm gửi của kernel cục bộ. Dữ liệu còn phải đi qua mạng, được TCP ở peer nhận và có thể cần ứng dụng peer đọc hoặc xử lý.

## 2. Phân biệt half-open và half-closed

Hai thuật ngữ này mô tả hai hiện tượng khác nhau và không nên dùng thay thế cho nhau.

### Half-open connection

**Half-open** là tình huống trạng thái kết nối ở hai đầu không còn đồng bộ. Một đầu vẫn tin rằng kết nối đang tồn tại, trong khi đầu kia đã mất trạng thái TCP hoặc đã khởi động lại. Ví dụ:

1. Client và server đã thiết lập TCP thành công.
2. Server bị reboot hoặc tiến trình/hệ điều hành mất trạng thái socket đột ngột.
3. Client không nhận được FIN hay RST vì đường truyền bị gián đoạn đúng lúc server biến mất.
4. Client vẫn giữ socket ESTABLISHED trong khi server không còn socket tương ứng.
5. Khi client gửi dữ liệu, nó có thể nhận RST, không nhận ACK và phải retransmit cho đến khi timeout, tùy trạng thái mạng và peer.

Half-open cũng có thể xuất hiện sau network partition hoặc khi một thiết bị trung gian loại bỏ trạng thái kết nối. Một đầu tiếp tục giữ socket, còn đầu kia hoặc đường đi không còn khả năng tiếp tục phiên TCP cũ.

### Half-closed connection

**Half-closed** là trạng thái đóng có chủ đích ở một chiều của kết nối TCP song công. Một ứng dụng gọi shutdown(SHUT_WR) để báo rằng nó đã gửi xong dữ liệu. TCP phát FIN ở chiều gửi đó, nhưng ứng dụng vẫn có thể tiếp tục nhận dữ liệu từ peer.

Ví dụ client gửi hết yêu cầu rồi half-close chiều gửi. Server đọc đến EOF, xử lý yêu cầu và gửi kết quả về. Client vẫn đọc kết quả cho đến khi server đóng chiều gửi còn lại.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Request bytes
    C->>S: FIN (shutdown chiều gửi)
    S-->>C: ACK
    Note over C,S: Client không gửi thêm nhưng vẫn có thể nhận
    S-->>C: Response bytes
    S-->>C: FIN
    C->>S: ACK
    Note over C,S: Hai chiều đã đóng
~~~

Half-close là hành vi TCP hợp lệ và có ích trong một số giao thức. Half-open thường là trạng thái mất đồng bộ hoặc stale do một đầu mất trạng thái. Một kết nối half-closed không tự động là lỗi; một kết nối half-open có thể khiến ứng dụng chờ vô thời hạn nếu không có timeout hoặc probe.

## 3. Mất mạng im lặng khác với đóng kết nối bình thường

Khi ứng dụng đóng socket bình thường, TCP thường trao đổi FIN và ACK để kết thúc hai chiều. Nếu có lỗi nghiêm trọng hoặc một đầu hủy kết nối, peer có thể nhận RST.

Mất mạng im lặng (silent failure) khác ở chỗ packet không đến được peer và cũng không có thông báo lỗi quay lại. Ví dụ:

- Router hoặc đường truyền bị ngắt điện.
- Firewall âm thầm drop packet.
- NAT hết hạn ánh xạ kết nối nhàn rỗi.
- Máy tính chuyển mạng hoặc mất sóng.
- Máy chủ bị treo khiến TCP stack không phản hồi.
- Một chiều của đường truyền bị lỗi, tạo ra blackhole một chiều.

| Quan sát ở client | Có thể giải thích bởi |
|---|---|
| Nhận FIN | Peer chủ động đóng chiều gửi; thường là đóng có trật tự |
| Nhận RST | Peer hoặc thiết bị mạng từ chối/hủy kết nối |
| Retransmission liên tiếp, không có ACK | Packet hoặc ACK không đi qua được; peer có thể mất hoặc đường truyền bị blackhole |
| Socket vẫn ESTABLISHED nhưng nhàn rỗi | Chưa có sự kiện nào khiến TCP phát hiện peer/đường truyền đã mất |
| send() thành công nhưng response không đến | Kernel cục bộ đã nhận dữ liệu vào buffer; chưa có xác nhận từ tầng ứng dụng |

Một RST cũng không luôn có nghĩa ứng dụng peer chủ động từ chối. Firewall hoặc thiết bị trung gian có thể tạo RST. Cần kiểm tra địa chỉ nguồn, vị trí capture và log ở hai đầu trước khi xác định nguyên nhân.

## 4. TCP không thể phát hiện tức thời peer đã chết

TCP được thiết kế để truyền dữ liệu tin cậy qua một mạng có thể mất, trễ và đảo thứ tự packet. Nó dùng ACK, retransmission, RTO và trạng thái kết nối để phục hồi. Nhưng TCP không thể luôn phân biệt ngay:

- Peer đã tắt hoàn toàn.
- Peer đang bị treo tạm thời.
- Đường truyền bị mất trong vài giây.
- ACK bị drop nhưng dữ liệu đã đến.
- Peer đang xử lý chậm hoặc bị quá tải.

Từ góc nhìn một đầu, việc không nhận được phản hồi trong một khoảng thời gian có thể do nhiều nguyên nhân. Muốn phát hiện nhanh hơn, ứng dụng phải chọn timeout hoặc gửi probe chủ động. Timeout ngắn giúp phát hiện nhanh nhưng dễ báo lỗi giả khi mạng chỉ chậm tạm thời; timeout dài giảm false positive nhưng làm tài nguyên bị giữ lâu hơn.

Không tồn tại một timeout phù hợp cho mọi ứng dụng. Hệ thống cần chọn dựa trên yêu cầu độ trễ, thời gian phục hồi, mức chịu lỗi tạm thời và số lượng kết nối đồng thời.

## 5. TCP retransmission và RTO phát hiện lỗi khi có dữ liệu

Khi sender gửi dữ liệu mà không nhận ACK, TCP có thể retransmit segment. Bộ định thời retransmission (RTO) được tính dựa trên các ước lượng RTT và độ biến thiên RTT, cùng quy tắc của TCP stack. Nếu các lần truyền lại tiếp tục không được xác nhận, khoảng chờ thường được kéo dài theo backoff.

Điều này giúp TCP chịu được mất gói tạm thời. Nhưng nếu đường truyền bị blackhole, ứng dụng có thể phải chờ khá lâu trước khi kernel báo lỗi. Thời gian thực tế phụ thuộc hệ điều hành, cấu hình, trạng thái kết nối, dữ liệu đang chờ và các giới hạn timeout.

Một điểm cần phân biệt:

- **RTO** là cơ chế TCP chờ ACK cho dữ liệu đã gửi.
- **Keepalive** là probe kiểm tra kết nối nhàn rỗi khi được bật.
- **Application heartbeat** là thông điệp do ứng dụng định nghĩa để kiểm tra peer hoặc dịch vụ.
- **Application deadline** là giới hạn thời gian mà ứng dụng chấp nhận chờ một thao tác.

Nếu ứng dụng không có deadline, nó có thể tiếp tục chờ ngay cả khi kernel đang thử retransmission. Một deadline ở tầng ứng dụng cho phép hệ thống dừng chờ, hủy thao tác hoặc reconnect theo chính sách.

## 6. TCP keepalive hoạt động như thế nào?

**TCP keepalive** là cơ chế ở tầng vận chuyển để kiểm tra một kết nối TCP đang nhàn rỗi. Ứng dụng bật tùy chọn SO_KEEPALIVE cho socket. Khi kết nối không có hoạt động trong khoảng thời gian được cấu hình, TCP stack gửi keepalive probe đến peer.

Nếu peer còn giữ trạng thái TCP và đường đi hoạt động, nó thường phản hồi probe. Nếu không có phản hồi sau số lần thử được cấu hình, TCP stack có thể báo lỗi cho ứng dụng và đóng socket.

Keepalive có một số đặc điểm:

- Chỉ hoạt động khi ứng dụng bật SO_KEEPALIVE hoặc nền tảng bật theo cơ chế tương ứng.
- Thường chỉ bắt đầu probe sau một thời gian nhàn rỗi; không phải heartbeat liên tục.
- Có thể phát hiện peer hoặc đường truyền không phản hồi khi socket không có dữ liệu ứng dụng.
- Không chứng minh tiến trình ứng dụng đang xử lý nghiệp vụ bình thường. TCP stack có thể trả lời probe dù tiến trình ứng dụng đang bị treo.
- Cấu hình mặc định thường khá dài; cần kiểm tra hệ điều hành cụ thể.

### Keepalive trên Linux

Trên Linux, các tham số hệ thống thường gặp:

~~~bash
sysctl net.ipv4.tcp_keepalive_time
sysctl net.ipv4.tcp_keepalive_intvl
sysctl net.ipv4.tcp_keepalive_probes
~~~

Ý nghĩa:

| Tham số | Ý nghĩa |
|---|---|
| tcp_keepalive_time | Thời gian kết nối phải nhàn rỗi trước khi gửi probe đầu tiên |
| tcp_keepalive_intvl | Khoảng thời gian giữa các probe khi chưa nhận phản hồi |
| tcp_keepalive_probes | Số probe chưa được xác nhận trước khi kết luận kết nối không phản hồi |

Giá trị mặc định Linux thường gặp là 7.200 giây cho tcp_keepalive_time, 75 giây cho tcp_keepalive_intvl và 9 probe. Đây là giá trị mặc định phổ biến, không phải cam kết cho mọi kernel hoặc bản phân phối; hãy đọc giá trị thực trên máy đang vận hành.

Nếu dùng các giá trị trên, thời gian phát hiện có thể kéo dài hơn hai giờ kể từ lúc kết nối bắt đầu nhàn rỗi, tùy cách kernel tính bộ định thời và thời điểm nhận phản hồi. Vì vậy, keepalive mặc định thường không đáp ứng yêu cầu phát hiện lỗi trong vài giây.

Ứng dụng Linux có thể bật keepalive và đặt các tùy chọn theo từng socket khi hệ điều hành hỗ trợ:

~~~c
int enabled = 1;
setsockopt(fd, SOL_SOCKET, SO_KEEPALIVE,
           &enabled, sizeof(enabled));

int idle_seconds = 60;
int interval_seconds = 10;
int probe_count = 3;

setsockopt(fd, IPPROTO_TCP, TCP_KEEPIDLE,
           &idle_seconds, sizeof(idle_seconds));
setsockopt(fd, IPPROTO_TCP, TCP_KEEPINTVL,
           &interval_seconds, sizeof(interval_seconds));
setsockopt(fd, IPPROTO_TCP, TCP_KEEPCNT,
           &probe_count, sizeof(probe_count));
~~~

Đây là ví dụ dành cho Linux; các hằng số và ngữ nghĩa socket option có thể khác trên Windows, BSD hoặc nền tảng khác. Ứng dụng cần kiểm tra lỗi trả về từ setsockopt() và không giả định mọi hệ điều hành hỗ trợ cùng bộ tùy chọn.

## 7. Keepalive có thể giúp duy trì NAT mapping nhưng không bảo đảm

NAT, firewall, proxy và load balancer thường lưu trạng thái cho kết nối TCP. Một số thiết bị xóa trạng thái nếu kết nối không hoạt động trong thời gian idle timeout. Sau khi entry bị xóa, một socket ở client vẫn có thể hiển thị ESTABLISHED, nhưng packet gửi tiếp theo không còn được chuyển tiếp đúng cách.

Keepalive probe có thể tạo lưu lượng đủ để một số thiết bị trung gian giữ mapping hoạt động. Tuy nhiên:

- Probe phải được gửi trước khi thiết bị xóa trạng thái.
- Thiết bị trung gian có thể không tính keepalive theo cách mong đợi.
- Chính sách timeout có thể khác theo hướng, loại kết nối và tải.
- Một thiết bị có thể chủ động drop hoặc reset kết nối dù keepalive còn hoạt động.
- Keepalive chỉ xác nhận phản hồi TCP, không chứng minh ứng dụng xử lý request.

Do đó, cần biết idle timeout của hạ tầng và kiểm thử trên đường đi thực tế. Không nên mặc định rằng bật SO_KEEPALIVE là đủ để giữ mọi kết nối sống mãi.

## 8. Application heartbeat kiểm tra điều gì?

**Heartbeat** là thông điệp do giao thức ứng dụng định nghĩa. Một bên gửi thông điệp nhỏ như PING, HEARTBEAT hoặc một request kiểm tra; peer phản hồi PONG hoặc ACK ở tầng ứng dụng.

Heartbeat có thể kiểm tra nhiều mức khác nhau tùy cách triển khai:

1. **TCP path:** peer nhận được byte và phản hồi được.
2. **Application process:** tiến trình ứng dụng đang chạy và event loop có thể xử lý heartbeat.
3. **Service readiness:** các thành phần cần thiết để phục vụ request, như database hoặc dependency, có thể hoạt động.
4. **Session liveness:** phiên người dùng hoặc trạng thái ứng dụng vẫn hợp lệ.

Heartbeat chỉ kiểm tra được những gì handler của nó thực sự thực hiện. Nếu handler trả PONG ngay trong event loop mà không kiểm tra database, PONG thành công không chứng minh database khỏe. Nếu heartbeat đi qua cùng một worker pool đang bị nghẽn, việc không nhận PONG có thể phản ánh quá tải chứ không phải peer đã chết.

Một giao thức heartbeat cần xác định:

- Ai gửi probe và ai phản hồi.
- Chu kỳ gửi.
- Deadline chờ phản hồi.
- Số lần bỏ lỡ cho phép.
- Cách phân biệt phản hồi cũ với phản hồi của probe hiện tại, thường bằng sequence hoặc nonce.
- Hành động khi timeout: đánh dấu unhealthy, đóng socket, reconnect hoặc chuyển traffic.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Service
    loop Theo chu kỳ heartbeat
        C->>S: PING(id=42)
        alt Service phản hồi
            S-->>C: PONG(id=42)
            Note over C: Cập nhật thời điểm peer còn phản hồi
        else Không có phản hồi trước deadline
            Note over C: Tăng bộ đếm miss
            C->>C: Đánh giá timeout / reconnect policy
        end
    end
~~~

Heartbeat cần có timeout và giới hạn số lần bỏ lỡ. Nếu chỉ gửi PING mà không đặt deadline, nó không giúp ứng dụng phát hiện lỗi.

## 9. TCP keepalive và application heartbeat khác nhau thế nào?

| Khía cạnh | TCP keepalive | Application heartbeat |
|---|---|---|
| Tầng hoạt động | TCP stack / hệ điều hành | Giao thức ứng dụng |
| Nội dung | Probe TCP, không phải request nghiệp vụ | Thông điệp do ứng dụng định nghĩa |
| Bật bằng | SO_KEEPALIVE và tùy chọn nền tảng | Logic và cấu hình ứng dụng |
| Kiểm tra peer | TCP stack ở đầu kia có phản hồi hay không | Handler ứng dụng có phản hồi theo quy ước hay không |
| Phát hiện app bị treo | Không chắc chắn | Có thể, nếu handler phụ thuộc vào thành phần cần kiểm tra |
| Giữ NAT mapping | Có thể, tùy thiết bị và chu kỳ probe | Có thể, nếu tạo lưu lượng qua đường đi |
| Mục đích chính | Phát hiện kết nối TCP nhàn rỗi không còn phản hồi | Phát hiện trạng thái dịch vụ hoặc phiên theo logic ứng dụng |

Hai cơ chế có thể được dùng cùng nhau. Keepalive phát hiện một số tình huống peer/đường truyền không phản hồi; heartbeat kiểm tra dịch vụ theo ngữ nghĩa ứng dụng. Ứng dụng vẫn nên có deadline cho từng request để tránh phụ thuộc hoàn toàn vào các probe nền.

## 10. TCP_USER_TIMEOUT giới hạn thời gian chờ dữ liệu chưa được xác nhận

Trên Linux, tùy chọn TCP_USER_TIMEOUT cho phép ứng dụng đặt khoảng thời gian tối đa mà dữ liệu đã truyền có thể vẫn chưa được ACK, hoặc dữ liệu đã xếp hàng có thể vẫn chưa gửi được do peer quảng bá zero window, trước khi TCP buộc đóng kết nối và báo lỗi.

Khác với keepalive:

- TCP_USER_TIMEOUT không tạo probe định kỳ cho một kết nối nhàn rỗi.
- Nó giới hạn thời gian dữ liệu đang chờ được xác nhận hoặc bị chặn bởi zero window.
- Nó không thay đổi lịch retransmission; nó giới hạn thời gian ứng dụng chấp nhận việc dữ liệu vẫn chưa được xác nhận.
- Nó hữu ích khi ứng dụng không muốn giữ kết nối quá lâu trong lúc dữ liệu bị mắc kẹt.

Ví dụ Linux:

~~~c
unsigned int timeout_ms = 15000;
setsockopt(fd, IPPROTO_TCP, TCP_USER_TIMEOUT,
           &timeout_ms, sizeof(timeout_ms));
~~~

Đoạn mã minh họa đặt giới hạn 15 giây. Cần kiểm tra giá trị trả về và tài liệu của kernel đang dùng. Tùy chọn này không phải một deadline cho toàn bộ request ở tầng ứng dụng; ứng dụng vẫn cần quản lý thời gian xử lý và phản hồi riêng.

## 11. Zero Window và persist probe không đồng nghĩa peer chết

Receiver có thể quảng bá **zero window** khi bộ đệm nhận đã đầy. Sender tạm ngừng gửi dữ liệu mới vì receiver chưa có chỗ tiếp nhận. TCP có thể dùng **persist timer** và zero-window probe để kiểm tra khi nào receiver mở lại cửa sổ.

Đây là tình huống flow control, không tự động là lỗi kết nối:

- Receiver có thể đang bận và chưa đọc dữ liệu khỏi socket.
- Ứng dụng receiver có thể tạm dừng xử lý.
- Bộ đệm nhận có thể đầy vì sender gửi nhanh hơn tốc độ tiêu thụ.
- Receiver có thể gửi window update sau khi ứng dụng đọc thêm dữ liệu.

Nếu zero window kéo dài, ứng dụng có thể cần timeout hoặc chính sách backpressure. Không nên kết luận peer đã chết chỉ vì sender không thể gửi thêm dữ liệu. Hãy phân biệt zero window với không có ACK do blackhole.

## 12. Thiết kế timeout và heartbeat

Một chính sách phát hiện lỗi cần cân bằng giữa tốc độ và độ tin cậy. Giả sử ứng dụng gửi heartbeat mỗi 10 giây, chờ phản hồi tối đa 3 giây và đánh dấu peer nghi ngờ sau ba lần bỏ lỡ. Khi đó, ứng dụng có thể mất vài chục giây mới kết luận peer không phản hồi, tùy thời điểm sự cố xảy ra.

Các nguyên tắc thiết kế:

- Chọn chu kỳ heartbeat phù hợp với idle timeout của hạ tầng và yêu cầu phát hiện.
- Đặt deadline rõ ràng cho từng probe và từng request.
- Cho phép một số lần bỏ lỡ để chịu được jitter và mất packet tạm thời.
- Dùng jitter cho chu kỳ hoặc thời điểm reconnect để tránh hàng loạt client gửi probe/reconnect cùng lúc.
- Không gửi heartbeat quá dày trên hàng triệu kết nối nếu không cần thiết; tính tổng packet rate và CPU.
- Phân biệt trạng thái healthy, suspect, unhealthy thay vì đóng mọi kết nối sau một lần miss.
- Khi reconnect, dùng backoff và jitter để tránh tạo reconnect storm.
- Với request có tác dụng phụ, chỉ retry khi có idempotency hoặc cơ chế xác định kết quả lần gửi trước.

Ví dụ pseudocode:

~~~text
missed = 0

định kỳ:
    id = tạo_probe_id()
    gửi PING(id)

    nếu nhận PONG cùng id trước deadline:
        missed = 0
        trạng thái = healthy
    nếu hết deadline:
        missed = missed + 1
        nếu missed < ngưỡng:
            trạng thái = suspect
        nếu missed >= ngưỡng:
            trạng thái = unhealthy
            đóng hoặc loại socket khỏi pool
            reconnect theo backoff + jitter
~~~

Đây là logic khái quát. Một triển khai thực tế cần xử lý phản hồi đến muộn, probe chồng lấn, race condition khi socket đóng, hủy timer và trạng thái chuyển tiếp khi kết nối mới được thiết lập.

## 13. Phát hiện lỗi không giống với xác định kết quả nghiệp vụ

Giả sử client gửi lệnh tạo đơn hàng. Server đã xử lý và commit dữ liệu, nhưng response bị mất khi mạng đứt. Client timeout và không biết lệnh đã thành công hay chưa.

Nếu client lập tức gửi lại lệnh mà không có idempotency key, server có thể tạo đơn hàng thứ hai. TCP đảm bảo byte được truyền tin cậy trong kết nối, nhưng không thể bảo đảm ứng dụng biết kết quả nghiệp vụ khi kết nối đứt giữa lúc xử lý và phản hồi.

Ứng dụng cần thiết kế:

- Request ID hoặc idempotency key để nhận diện thao tác gửi lại.
- API tra cứu trạng thái theo request ID khi kết quả chưa rõ.
- Phản hồi ứng dụng xác nhận thao tác đã được xử lý theo định nghĩa nghiệp vụ.
- Chính sách retry phân biệt thao tác đọc an toàn với thao tác ghi có tác dụng phụ.
- Deadline tổng thể bao gồm thời gian chờ pool, connect, gửi, xử lý và đọc response.

Khi timeout xảy ra, trạng thái đúng có thể là **unknown** chứ không phải **failed**. Cần có cách giải quyết kết quả không xác định thay vì giả định server chắc chắn chưa thực hiện thao tác.

## 14. Chẩn đoán kết nối nửa sống

Khi ứng dụng báo socket vẫn mở nhưng request bị treo, hãy kiểm tra cả trạng thái TCP, packet và logic ứng dụng.

| Dấu hiệu | Khả năng cần kiểm tra | Bằng chứng hữu ích |
|---|---|---|
| Socket ESTABLISHED, không có packet mới | Kết nối nhàn rỗi; chưa có probe hoặc request | ss, log thời điểm hoạt động cuối |
| Gửi dữ liệu, không nhận ACK và retransmit lặp | Mất mạng, blackhole, peer chết hoặc firewall drop | Capture hai đầu, RTO/retransmission counters |
| Nhận RST ngay khi gửi sau idle lâu | NAT/proxy đã xóa trạng thái hoặc peer không còn socket | Capture ở client/server và log thiết bị trung gian |
| FIN đến từ peer | Peer đóng chiều gửi bình thường | TCP flags, trạng thái ứng dụng |
| Zero Window kéo dài | Receiver không đọc dữ liệu hoặc buffer đầy | Window field, zero-window probe, log ứng dụng |
| TCP keepalive thành công nhưng request vẫn timeout | TCP stack peer còn phản hồi nhưng ứng dụng/dependency có thể bị treo | Heartbeat ứng dụng, health check dependency |
| Heartbeat miss nhưng sau đó phản hồi | Jitter, quá tải hoặc timeout quá ngắn | RTT phân vị, CPU, queue và lịch sử heartbeat |

Trên Linux, các lệnh thường hữu ích:

~~~bash
ss -tin
ss -tinm
sysctl net.ipv4.tcp_keepalive_time
sysctl net.ipv4.tcp_keepalive_intvl
sysctl net.ipv4.tcp_keepalive_probes
~~~

Các trường ss và tham số sysctl phụ thuộc kernel/iproute2. Cần so sánh giá trị theo thời gian và kiểm tra đúng socket, địa chỉ peer, cổng và tiến trình.

## 15. Phân tích packet capture

Wireshark có thể giúp nhận diện FIN, RST, retransmission, keepalive và zero window. Một số display filter hữu ích:

~~~text
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.keep_alive
tcp.analysis.zero_window
tcp.analysis.window_update
~~~

Khi đọc capture:

1. Xác định bộ bốn IP/cổng của kết nối và chiều truyền.
2. Tìm segment cuối cùng được ACK thành công trước khi sự cố xuất hiện.
3. Kiểm tra có FIN hoặc RST hay không.
4. Nếu có dữ liệu được gửi nhưng không có ACK, theo dõi retransmission và khoảng cách giữa các lần thử.
5. Nếu thấy keepalive probe, kiểm tra có phản hồi tương ứng không.
6. Nếu thấy zero window, xem receiver có gửi window update sau đó không.
7. So sánh capture ở hai đầu để xác định packet rời sender có đến receiver hay không.

Capture ở một phía không thể luôn xác định packet bị mất ở đâu. Nếu sender capture thấy segment đi ra nhưng receiver không thấy, có thể mất trên đường truyền hoặc tại một thiết bị trung gian. Nếu receiver thấy segment và phản hồi nhưng sender không thấy ACK, có thể đường về bị lỗi. Capture cũng có thể bị ảnh hưởng bởi TSO, GSO, GRO và vị trí hook của hệ điều hành.

## 16. Tình huống thực tế

### Laptop chuyển từ Wi-Fi sang mạng di động

Client đang giữ TCP connection đến API. Khi chuyển mạng, địa chỉ IP hoặc tuyến đường thay đổi; NAT cũ không còn mapping. Socket có thể vẫn ở ESTABLISHED cục bộ. Request tiếp theo bị retransmit nhưng không nhận ACK. Deadline ứng dụng hết hạn, client loại socket stale và reconnect trên mạng mới. Request ghi cần idempotency để xử lý trường hợp response trước đó bị mất.

### NAT xóa kết nối nhàn rỗi

Một ứng dụng giữ socket nhiều giờ nhưng không gửi dữ liệu. NAT xóa mapping sau idle timeout. Client vẫn tin socket còn mở. Khi gửi request tiếp theo, packet không đến server hoặc bị drop. Có thể dùng heartbeat/keepalive với chu kỳ phù hợp, hoặc đóng và tạo lại connection trước idle timeout. Cần kiểm thử chính sách NAT thực tế vì không phải mọi thiết bị xử lý probe giống nhau.

### Server reboot trong lúc client đang giữ socket

Server mất trạng thái kết nối đột ngột. Client không nhận FIN vì server đã dừng trước khi gửi. Khi client gửi dữ liệu, có thể nhận RST nếu server đã hoạt động lại và không còn socket tương ứng, hoặc chỉ thấy retransmission timeout nếu đường truyền không phản hồi. Client phải coi socket là không thể dùng lại sau lỗi và tạo kết nối mới.

### TCP keepalive trả lời nhưng dịch vụ không phục vụ request

Kernel server vẫn hoạt động và trả lời keepalive, nhưng thread xử lý request bị deadlock hoặc dependency database bị treo. TCP keepalive không phát hiện được vấn đề nghiệp vụ. Heartbeat ở tầng ứng dụng cần đi qua đúng thành phần cần kiểm tra, hoặc health check riêng phải xác minh dependency thiết yếu.

### Receiver bị zero window

Client gửi dữ liệu nhanh, server không đọc socket kịp. Server quảng bá zero window; client tạm ngừng gửi dữ liệu mới và thực hiện persist probe theo TCP. Đây là flow control đang bảo vệ receiver, không nhất thiết là mất mạng. Ứng dụng cần đọc dữ liệu, áp dụng backpressure hoặc đóng kết nối theo deadline nếu trạng thái kéo dài bất thường.

## 17. Ghi nhớ

- Socket ESTABLISHED chỉ cho biết TCP stack cục bộ chưa ghi nhận việc đóng hoặc lỗi; nó không chứng minh peer và toàn bộ đường truyền còn khỏe.
- Half-open là trạng thái kết nối mất đồng bộ giữa hai đầu; half-closed là đóng có chủ đích một chiều bằng FIN và vẫn có thể nhận dữ liệu chiều ngược lại.
- Mất mạng im lặng có thể khiến không có FIN/RST; lỗi chỉ lộ ra khi gửi dữ liệu, retransmission hết hạn hoặc probe phát hiện.
- send() thành công thường chỉ xác nhận kernel cục bộ nhận dữ liệu vào buffer, không chứng minh peer hoặc ứng dụng peer đã xử lý.
- TCP keepalive kiểm tra phản hồi ở tầng TCP sau thời gian nhàn rỗi; mặc định có thể rất dài và không chứng minh ứng dụng đang khỏe.
- Application heartbeat kiểm tra logic ở tầng ứng dụng theo phạm vi handler thực hiện; cần probe ID, deadline và ngưỡng miss.
- TCP_USER_TIMEOUT trên Linux giới hạn thời gian dữ liệu đã gửi chưa được ACK hoặc dữ liệu bị chặn bởi zero window; nó không phải keepalive và không thay đổi lịch retransmission.
- Zero Window/persist probe là cơ chế flow control, không tự động có nghĩa peer đã chết.
- NAT, firewall, proxy và load balancer có idle timeout riêng; keepalive chỉ có thể giúp giữ mapping nếu thiết bị chấp nhận lưu lượng probe.
- Timeout không chứng minh một thao tác nghiệp vụ thất bại. Dùng request ID/idempotency để xử lý kết quả không xác định và retry an toàn.
- Khi chẩn đoán, kết hợp ss, sysctl, packet capture hai đầu, log ứng dụng và thời điểm hoạt động cuối.

Khi một kết nối TCP có vẻ vẫn mở nhưng không còn phản hồi, hãy xác định liệu đây là half-open, half-close hợp lệ, zero window hay lỗi đường truyền im lặng. Chọn keepalive, heartbeat và deadline theo tầng cần kiểm tra; sau timeout, loại bỏ socket stale và phục hồi theo chính sách retry an toàn của ứng dụng.
