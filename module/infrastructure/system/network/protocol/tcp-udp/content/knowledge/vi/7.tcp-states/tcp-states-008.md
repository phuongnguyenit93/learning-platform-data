# TIME-WAIT, 2MSL và ngăn đoạn cũ lẫn vào kết nối mới

Khi một kết nối TCP đóng bình thường, một đầu có thể phải giữ lại trạng thái trong một khoảng thời gian dù ứng dụng đã gọi close() và không còn dùng socket nữa. Trạng thái đó là **TIME-WAIT**. Đây là một phần quan trọng của thiết kế TCP: nó giúp đầu cuối gửi lại ACK cuối nếu FIN bị truyền lại, đồng thời tạo khoảng chờ để các segment cũ của kết nối trước biến mất khỏi mạng trước khi cùng một bộ địa chỉ và cổng được dùng cho kết nối mới.

Thời gian chờ thường được mô tả là **2MSL**, tức hai lần Maximum Segment Lifetime. MSL là giới hạn thời gian tối đa một segment được giả định có thể tồn tại trong mạng. 2MSL không phải thời gian chờ cố định giống nhau trên mọi hệ điều hành; cách triển khai và giá trị timer có thể khác nhau.

Trong module NETWORK_PROTOCOL_TCP_UDP, cần hiểu TCP là luồng byte có thứ tự và mỗi kết nối có trạng thái riêng. TIME-WAIT bảo vệ vòng đời kết nối ở tầng vận chuyển, đặc biệt khi một bộ bốn IP nguồn, cổng nguồn, IP đích và cổng đích có thể được dùng lại. Bài học này giải thích vì sao trạng thái tồn tại, cách 2MSL hoạt động và cách chẩn đoán khi có nhiều socket TIME-WAIT.

## 1. TIME-WAIT xuất hiện ở giai đoạn nào?

TCP là giao thức song công. Mỗi đầu có thể gửi dữ liệu độc lập, vì vậy đóng kết nối thường là quá trình kết thúc hai chiều gửi. FIN của một phía chỉ có nghĩa phía đó không còn gửi thêm byte nào; phía kia vẫn có thể gửi dữ liệu còn lại trước khi phát FIN của mình.

Trong một lần đóng bình thường, một phía thường chủ động bắt đầu bằng FIN. Phía này được gọi là **active closer**. Phía nhận FIN trước được gọi là **passive closer**. Trong trường hợp đóng thông thường, active closer là phía đi vào TIME-WAIT sau khi nhận FIN của peer và gửi ACK cuối cùng.

~~~mermaid
sequenceDiagram
    participant A as Active closer
    participant B as Passive closer
    A->>B: FIN
    B-->>A: ACK
    Note over A: FIN-WAIT-2
    B->>A: FIN
    A-->>B: ACK cuối
    Note over A: TIME-WAIT trong 2MSL
    Note over B: LAST-ACK rồi CLOSED
    Note over A: Hết timer, CLOSED
~~~

Các bước trạng thái ở phía active closer thường là:

1. Ứng dụng ngừng gửi và TCP phát FIN; kết nối chuyển sang FIN-WAIT-1.
2. Peer xác nhận FIN bằng ACK; phía chủ động chuyển sang FIN-WAIT-2.
3. Peer gửi FIN khi đã đóng chiều gửi của mình.
4. Active closer gửi ACK cuối và chuyển sang TIME-WAIT.
5. Sau khi hết thời gian chờ, TCP giải phóng trạng thái kết nối và chuyển sang CLOSED.

Ở phía passive closer, TCP nhận FIN và gửi ACK, chuyển sang CLOSE-WAIT. Khi ứng dụng đóng chiều gửi, TCP phát FIN và chuyển sang LAST-ACK. Sau khi nhận ACK cho FIN, phía này chuyển sang CLOSED.

Đây là luồng điển hình. Nếu hai bên gửi FIN gần như đồng thời, kết nối có thể đi qua CLOSING trước khi một hoặc cả hai đầu vào TIME-WAIT. Vì thế, không nên giả định chỉ máy khách hoặc chỉ máy chủ mới có thể giữ TIME-WAIT; phía nào thực hiện bước đóng cuối theo state machine có thể phải giữ trạng thái này.

## 2. MSL là gì?

**MSL (Maximum Segment Lifetime)** là khoảng thời gian tối đa mà TCP giả định một segment có thể tồn tại trong mạng trước khi bị loại bỏ. Khái niệm này giúp giao thức suy luận khi nào các bản sao cũ của segment không còn có thể xuất hiện.

MSL không phải TTL trong header IP:

- **TTL** của IPv4 hoặc **Hop Limit** của IPv6 giới hạn số lần chuyển tiếp qua router. Giá trị giảm theo từng hop, không phải bộ đếm thời gian trực tiếp.
- **MSL** là giới hạn thời gian tồn tại được TCP dùng trong quy tắc vòng đời kết nối.
- Một packet có TTL/Hop Limit còn hiệu lực không có nghĩa nó chắc chắn tồn tại đến hết một khoảng thời gian cụ thể; ngược lại, MSL không được mã hóa thành một trường trong IP packet.

MSL là khái niệm trong đặc tả giao thức. Giá trị được dùng trong triển khai có thể phụ thuộc hệ điều hành và phiên bản. Do đó, khi thấy một socket ở TIME-WAIT, không nên tự suy ra rằng nó sẽ tồn tại chính xác 60, 120 hay một số giây cố định nếu chưa kiểm tra nền tảng.

## 3. Vì sao phải chờ 2MSL?

TIME-WAIT giải quyết hai vấn đề liên quan nhưng khác nhau.

### Bảo đảm có thể gửi lại ACK cuối

Trong quá trình đóng, active closer gửi ACK để xác nhận FIN cuối của peer. Nếu ACK này bị mất, peer không biết FIN đã được xác nhận và có thể truyền lại FIN sau khi hết thời gian chờ retransmission.

Nếu active closer đã xóa hoàn toàn trạng thái kết nối ngay sau khi gửi ACK đầu tiên, nó có thể không nhận diện được FIN truyền lại thuộc kết nối cũ và không gửi lại ACK đúng cách. Giữ TIME-WAIT cho phép TCP nhận segment FIN lặp, gửi lại ACK cuối và tiếp tục duy trì trạng thái trong khoảng cần thiết.

Khi nhận FIN lặp trong TIME-WAIT, TCP phản hồi bằng ACK và khởi động lại thời gian chờ theo quy tắc của giao thức. Nhờ đó, nếu FIN tiếp tục được truyền lại do ACK bị mất, phía đã đóng vẫn có thể xác nhận cho đến khi quá trình kết thúc ổn định.

### Để segment cũ biến mất trước khi dùng lại cùng kết nối

TCP nhận diện một kết nối bằng bộ bốn (four-tuple):

| Thành phần | Ví dụ |
|---|---|
| IP nguồn | 192.0.2.15 |
| Cổng nguồn | 51000 |
| IP đích | 198.51.100.20 |
| Cổng đích | 443 |

Nếu một kết nối mới sử dụng lại đúng bộ bốn này quá sớm, segment trễ từ kết nối cũ có thể đến trong lúc kết nối mới đã bắt đầu. Segment cũ mang sequence number của phiên trước. Nếu nó bị hiểu nhầm là dữ liệu thuộc phiên mới, luồng byte của ứng dụng có thể bị sai lệch.

TCP dùng sequence number, cửa sổ nhận và các kiểm tra khác để loại dữ liệu không hợp lệ. Tuy nhiên, sequence number chỉ có 32 bit và được tăng theo modulo 2^32; một bộ bốn kết nối có thể được dùng lại theo thời gian. TIME-WAIT tạo một khoảng cách an toàn để các segment cũ của phiên trước hết thời gian tồn tại giả định trước khi cùng bộ bốn được tái sử dụng.

~~~mermaid
flowchart TD
    A["Kết nối cũ đóng"] --> B["Active closer vào TIME-WAIT"]
    B --> C["Giữ trạng thái và chờ 2MSL"]
    C --> D{"Có FIN cũ được truyền lại?"}
    D -->|Có| E["Gửi lại ACK cuối và khởi động lại timer"]
    E --> C
    D -->|Không| F["Segment cũ hết thời gian tồn tại"]
    F --> G["Hết TIME-WAIT, giải phóng trạng thái"]
    G --> H["Có thể thiết lập kết nối mới dùng lại bộ bốn"]
~~~

Vì vậy, 2MSL vừa giúp xử lý việc retransmit FIN cuối, vừa giúp bảo đảm các bản sao cũ không làm nhiễu một kết nối mới dùng lại cùng địa chỉ và cổng.

## 4. Ví dụ về việc segment cũ lẫn vào kết nối mới

Giả sử máy khách A mở kết nối đến máy chủ B bằng bộ bốn:

~~~text
192.0.2.15:51000  ->  198.51.100.20:443
~~~

Kết nối truyền dữ liệu rồi đóng. Sau đó, một ứng dụng trên A lập tức cố mở kết nối mới đến cùng địa chỉ và cổng, đồng thời hệ điều hành muốn sử dụng lại cổng nguồn 51000.

Trong mạng vẫn có thể còn một segment cũ bị trễ hoặc một bản retransmission. Segment đó có cùng bộ bốn nhưng mang sequence number thuộc phiên cũ. Nếu nó đến sau khi phiên mới bắt đầu, máy nhận phải phân biệt được nó với dữ liệu hợp lệ của phiên mới.

TIME-WAIT giúp tránh tình huống này bằng cách giữ trạng thái của kết nối cũ trong một khoảng thời gian. Trong khoảng đó, yêu cầu tái sử dụng đúng bộ bốn bị kiểm soát bởi TCP stack. Sau khi hết thời gian chờ, các segment cũ được giả định đã biến mất theo MSL, giảm nguy cơ nhầm lẫn.

Đây là lý do TIME-WAIT không chỉ là một khoản thời gian “ngủ” sau khi đóng socket. Nó là hàng rào thời gian bảo vệ tính đúng đắn của sequence space khi một bộ bốn có thể được tái sử dụng.

## 5. TIME-WAIT và sequence number

Mỗi chiều truyền của TCP có sequence number riêng. SYN tiêu thụ một vị trí trong sequence space; mỗi byte dữ liệu cũng tiêu thụ một vị trí; FIN cũng tiêu thụ một vị trí. Vì sequence number là 32 bit, sau khi tăng đủ lớn nó quay vòng về đầu không gian số thứ tự.

TCP không chỉ dựa vào giá trị sequence number đơn lẻ. Bên nhận kiểm tra segment có nằm trong cửa sổ nhận hợp lệ không, xét trạng thái kết nối và các trường liên quan. Một kết nối mới cũng có ISN mới cho mỗi chiều.

Tuy nhiên, sequence number mới không loại bỏ hoàn toàn nhu cầu TIME-WAIT:

- Một segment cũ có thể đến trễ trong khoảng thời gian mạng còn giữ nó.
- Kết nối mới có thể dùng lại cùng bộ bốn.
- Sequence number có độ rộng hữu hạn và có thể lặp lại theo thời gian.
- TCP cần xử lý cả trường hợp FIN cuối bị retransmit sau khi ACK bị mất.

TCP timestamps và cơ chế PAWS (Protection Against Wrapped Sequences) có thể giúp phát hiện một số segment cũ bằng cách so sánh timestamp, nếu hai đầu đã thương lượng và sử dụng tùy chọn này. Đây là lớp bảo vệ bổ sung; không nên xem timestamps là lý do để bỏ qua các quy tắc TIME-WAIT.

## 6. TIME-WAIT khác gì CLOSE-WAIT?

Hai trạng thái này thường bị nhầm vì đều xuất hiện sau khi một phía bắt đầu đóng kết nối, nhưng ý nghĩa rất khác:

| Trạng thái | Điều đã xảy ra | Việc cần kiểm tra |
|---|---|---|
| TIME-WAIT | Phía cục bộ đã gửi ACK cuối cho FIN của peer và giữ trạng thái theo timer | Thường là hành vi TCP bình thường; xem tốc độ tạo kết nối và nhu cầu tái sử dụng cổng |
| CLOSE-WAIT | Phía cục bộ đã nhận FIN và ACK, nhưng ứng dụng chưa đóng socket của mình | Nếu kéo dài hoặc tăng liên tục, kiểm tra logic ứng dụng có gọi close() hay không |

TIME-WAIT thường do TCP stack duy trì sau khi ứng dụng đã đóng socket. Ứng dụng không nhất thiết còn giữ file descriptor mở. CLOSE-WAIT thường cho biết socket vẫn còn được ứng dụng giữ và ứng dụng chưa hoàn tất đóng chiều gửi.

Không nên dùng số lượng CLOSE-WAIT để suy luận TIME-WAIT đang quá nhiều hoặc ngược lại. Hai trạng thái cần cách chẩn đoán khác nhau.

## 7. TIME-WAIT có phải rò rỉ tài nguyên?

Không. Một số lượng TIME-WAIT đáng kể có thể là kết quả bình thường khi hệ thống tạo và đóng nhiều kết nối TCP ngắn. Kernel giữ một lượng trạng thái tối thiểu trong thời gian chờ, nhưng ứng dụng thường đã đóng descriptor của mình.

TIME-WAIT chỉ trở thành vấn đề vận hành khi số lượng và tốc độ phát sinh gây áp lực lên tài nguyên hoặc giới hạn cổng, chẳng hạn:

- Client tạo quá nhiều kết nối mới đến cùng một dịch vụ và tạm thời hết cổng nguồn khả dụng cho các bộ bốn cần dùng.
- NAT hoặc proxy có giới hạn số lượng ánh xạ kết nối và không còn đủ cổng/entry.
- Máy chủ có connection churn lớn, làm tăng chi phí xử lý handshake và trạng thái kernel.
- Một hệ thống giám sát cảnh báo chỉ dựa trên số lượng TIME-WAIT tuyệt đối mà không xét tốc độ request, số kết nối mới và dung lượng tài nguyên.

Điều cần quan tâm là xu hướng và tác động. Một máy chủ có nhiều TIME-WAIT nhưng độ trễ, tỷ lệ lỗi và mức sử dụng tài nguyên ổn định có thể đang hoạt động bình thường. Ngược lại, số TIME-WAIT thấp vẫn có thể đi cùng port exhaustion nếu phạm vi cổng nguồn nhỏ hoặc tốc độ kết nối rất cao.

## 8. Tác động đến ephemeral port và tái sử dụng kết nối

Khi client tạo kết nối outbound, hệ điều hành thường chọn một cổng nguồn tạm thời (ephemeral port). Kết nối được phân biệt bằng bộ bốn địa chỉ và cổng. Khi một kết nối đóng và để lại TIME-WAIT, cùng bộ bốn đó không thể được dùng lại tùy ý ngay lập tức.

Ví dụ, một tiến trình gọi API bằng cách mở một kết nối TCP mới cho mỗi request. Nếu request rate cao và tất cả kết nối đều đi đến cùng IP/cổng đích, nhiều bộ bốn có thể ở TIME-WAIT cùng lúc. Khi cổng nguồn tạm thời bị chiếm bởi các kết nối đang hoạt động hoặc trạng thái chờ, client có thể gặp lỗi cấp phát cổng hoặc không mở được kết nối mới.

Các cách giảm connection churn thường hữu ích hơn việc cố xóa TIME-WAIT:

- Dùng persistent connection để gửi nhiều request trên một TCP connection.
- Dùng connection pool có giới hạn, idle timeout và maximum lifetime phù hợp.
- Dùng HTTP/2 multiplexing khi giao thức và hạ tầng hỗ trợ để nhiều stream chia sẻ một kết nối TCP.
- Giới hạn concurrency và tốc độ tạo kết nối mới.
- Dùng backoff và jitter khi reconnect sau sự cố để tránh nhiều client tạo kết nối cùng lúc.
- Kiểm tra ephemeral port range, NAT table và số lượng kết nối đến từng đích.

Tăng phạm vi cổng nguồn có thể giúp trong một số tình huống, nhưng không thay thế việc giảm số kết nối ngắn và phải được đánh giá cùng giới hạn của NAT, firewall và backend.

## 9. Các tùy chọn thường bị nhầm với thời gian TIME-WAIT

Một số cấu hình TCP trên Linux có tên gần với việc đóng kết nối nhưng điều khiển trạng thái khác nhau:

| Tham số | Vai trò khái quát | Lưu ý |
|---|---|---|
| net.ipv4.tcp_fin_timeout | Liên quan đến thời gian giữ một số socket FIN-WAIT-2 mồ côi | Không phải timer TIME-WAIT |
| net.ipv4.tcp_tw_reuse | Cho phép kernel tái sử dụng một số socket TIME-WAIT cho kết nối outbound trong điều kiện nhất định | Ngữ nghĩa và mặc định phụ thuộc phiên bản kernel; không bật tùy tiện |
| net.ipv4.ip_local_port_range | Phạm vi cổng nguồn tạm thời được phép cấp phát | Điều chỉnh chỉ có ích khi hiểu rõ xung đột cổng và giới hạn mạng |
| net.ipv4.tcp_max_tw_buckets | Giới hạn số lượng socket TIME-WAIT mà hệ thống giữ | Không phải cách đặt thời gian sống cho từng socket |

Không nên chỉnh các tham số trên chỉ vì lệnh thống kê hiển thị nhiều TIME-WAIT. Đặc biệt, **tcp_fin_timeout không rút ngắn TIME-WAIT**. Việc giảm hoặc bỏ qua thời gian chờ không đúng cách có thể làm tăng nguy cơ segment cũ lẫn vào kết nối mới hoặc làm mất khả năng xử lý FIN cuối bị retransmit.

SO_REUSEADDR và SO_REUSEPORT cũng không phải công tắc xóa TIME-WAIT. Chúng ảnh hưởng đến quy tắc bind địa chỉ/cổng theo nền tảng và cách phân phối listener; chúng không biến hai kết nối có cùng bộ bốn đang bị TCP quản lý thành một kết nối an toàn để dùng chung.

Nếu cân nhắc một cơ chế tái sử dụng TIME-WAIT của hệ điều hành, hãy đọc tài liệu đúng phiên bản kernel, kiểm tra điều kiện timestamp/sequence number, thử trong môi trường tải đại diện và theo dõi lỗi kết nối ở cả hai đầu. Không có một giá trị sysctl chung phù hợp cho mọi hệ thống.

## 10. Quan sát TIME-WAIT trên Linux

Các lệnh sau giúp đếm và xem các kết nối ở trạng thái TIME-WAIT:

~~~bash
ss -tan state time-wait
ss -s
~~~

Lệnh đầu liệt kê các socket TCP TIME-WAIT mà hệ thống hiển thị. Lệnh thứ hai cung cấp thống kê tổng quan theo trạng thái. Có thể chạy định kỳ để quan sát xu hướng thay vì dựa vào một lần chụp.

Xem phạm vi cổng nguồn:

~~~bash
sysctl net.ipv4.ip_local_port_range
~~~

Kiểm tra số lượng kết nối mới và đóng trong một khoảng thời gian bằng hệ thống giám sát, log ứng dụng hoặc công cụ thống kê mạng. Đừng chỉ đếm TIME-WAIT; cần đối chiếu số kết nối ESTABLISHED, tốc độ connect/close, lỗi connect() và tình trạng cổng nguồn.

### Đọc packet capture

Trong Wireshark, các bộ lọc sau giúp tìm segment đóng kết nối:

~~~text
tcp.flags.fin == 1
tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
~~~

Khi phân tích một kết nối, hãy tìm FIN đầu tiên, ACK xác nhận, FIN từ chiều còn lại và ACK cuối. Nếu ACK cuối bị mất, có thể thấy peer retransmit FIN; phía đang ở TIME-WAIT phản hồi bằng ACK. Hãy kiểm tra timestamp và sequence number để chắc chắn các segment thuộc cùng một bộ bốn và cùng một lần kết nối.

Capture ở một điểm duy nhất có thể bỏ lỡ segment hoặc ACK. Khi cần xác định mất gói trên đường truyền, nên đối chiếu capture ở hai đầu và log TCP của hệ điều hành. TIME-WAIT là trạng thái nội bộ của TCP stack; packet capture không nhất thiết hiển thị trực tiếp sự kiện chuyển trạng thái hay timer 2MSL.

## 11. Các tình huống thực tế

### Client có nhiều TIME-WAIT sau khi gọi API

Một client tạo kết nối mới cho từng request rồi đóng ngay sau response. Khi lưu lượng tăng, số TIME-WAIT tăng theo. Nếu client bắt đầu gặp lỗi cấp phát cổng hoặc connect timeout, hãy kiểm tra ephemeral port range, tốc độ tạo kết nối, số kết nối đến cùng đích và bảng NAT. Dùng persistent connection hoặc pool có giới hạn thường giảm áp lực đáng kể.

### Server chủ động đóng kết nối sau mỗi response

Một server cấu hình đóng TCP sau từng response có thể là phía active closer và giữ nhiều TIME-WAIT. Đây không nhất thiết là lỗi. Nếu ứng dụng cần phục vụ nhiều request liên tiếp, cân nhắc persistent connection và chính sách idle timeout phù hợp.

### ACK cuối bị mất

Client nhận FIN từ server và gửi ACK cuối, nhưng ACK bị mất. Server chưa nhận được xác nhận nên retransmit FIN. Client vẫn ở TIME-WAIT, nhận FIN lặp và gửi lại ACK. Đây là một trong những lý do cần giữ trạng thái TIME-WAIT sau khi ứng dụng đã đóng socket.

### Cố tái sử dụng ngay cùng bộ bốn

Ứng dụng mở kết nối đến một dịch vụ bằng cổng nguồn cố định, đóng kết nối rồi lập tức mở lại với cùng IP/cổng nguồn và IP/cổng đích. TCP stack có thể từ chối hoặc trì hoãn việc tái sử dụng do trạng thái TIME-WAIT. Thiết kế nên dùng cổng nguồn do hệ điều hành cấp, giảm connection churn và để TCP quản lý thời gian chờ.

### Nhiều TIME-WAIT nhưng không có lỗi

Một dịch vụ có lượng request lớn, pool được cấu hình chưa tối ưu nhưng ephemeral port và NAT vẫn còn đủ. Số TIME-WAIT cao là tín hiệu cần xem xét connection churn, không phải lý do tự động rút ngắn timer. Theo dõi độ trễ, lỗi kết nối, cổng nguồn và mức sử dụng tài nguyên để quyết định có cần thay đổi kiến trúc hay không.

## 12. Ghi nhớ

- TIME-WAIT thường xuất hiện ở phía gửi ACK cuối trong quá trình đóng TCP; đó thường là active closer, nhưng đóng đồng thời có thể tạo đường đi trạng thái khác.
- 2MSL là hai lần Maximum Segment Lifetime, giúp xử lý FIN cuối bị retransmit và chờ các segment cũ biến mất trước khi tái sử dụng cùng bộ bốn.
- MSL là khái niệm thời gian tồn tại tối đa của segment trong TCP; nó không phải TTL hoặc Hop Limit của IP.
- Sequence number TCP có 32 bit và quay vòng theo modulo; TIME-WAIT giúp tránh segment cũ bị hiểu nhầm trong một kết nối mới dùng lại cùng bộ bốn.
- TIME-WAIT là trạng thái do TCP stack duy trì sau khi ứng dụng đã đóng socket; nó không đồng nghĩa với rò rỉ file descriptor.
- CLOSE-WAIT khác TIME-WAIT: CLOSE-WAIT kéo dài thường yêu cầu kiểm tra ứng dụng chưa đóng socket.
- Nhiều TIME-WAIT có thể bình thường khi connection churn cao. Hãy kiểm tra tốc độ kết nối, ephemeral port, NAT và lỗi thực tế trước khi điều chỉnh.
- Ưu tiên giảm kết nối ngắn bằng persistent connection và connection pool có giới hạn; không tùy tiện rút ngắn hoặc bỏ qua TIME-WAIT.

Khi thấy nhiều TIME-WAIT hoặc client không thể mở kết nối mới, hãy xác định bên nào chủ động đóng, bộ bốn nào đang được dùng lại và liệu cổng nguồn có thực sự cạn hay không. Hiểu vai trò 2MSL giúp bảo vệ tính đúng đắn của TCP trong khi vẫn tối ưu được cách ứng dụng quản lý kết nối.
