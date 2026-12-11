# Vòng đời kết nối dài và lựa chọn tái sử dụng

TCP được thiết kế để duy trì một kết nối hai chiều giữa hai đầu cuối. Sau khi hoàn tất three-way handshake, hai ứng dụng có thể trao đổi nhiều lần trên cùng một kết nối mà không phải thiết lập lại TCP cho từng thông điệp. Cách làm này thường được gọi là **kết nối dài hạn (long-lived connection)** hoặc **kết nối bền vững (persistent connection)**.

Giữ kết nối mở giúp giảm chi phí bắt tay, giảm số lần cấp phát socket và hạn chế việc tạo rồi đóng liên tục các kết nối mới. Tuy nhiên, kết nối dài hạn cũng cần được quản lý: một đầu có thể mất mạng mà đầu kia chưa biết, thiết bị trung gian có thể xóa trạng thái kết nối nhàn rỗi, máy chủ có thể triển khai phiên bản mới, hoặc socket có thể đã hết hạn trong pool trước khi ứng dụng dùng lại.

Trong module NETWORK_PROTOCOL_TCP_UDP, TCP cung cấp luồng byte tin cậy, có thứ tự và song công. Việc tái sử dụng kết nối phải tôn trọng vòng đời TCP, trạng thái đóng từng chiều, timeout và giới hạn tài nguyên. Bài học này tập trung vào cách một kết nối được duy trì, đóng, kiểm tra và đưa trở lại sử dụng an toàn.

## 1. Một kết nối TCP được nhận diện như thế nào?

Một kết nối TCP thường được nhận diện bằng bộ bốn giá trị (four-tuple):

- Địa chỉ IP nguồn.
- Cổng TCP nguồn.
- Địa chỉ IP đích.
- Cổng TCP đích.

Ví dụ, máy khách 192.0.2.15 dùng cổng nguồn 51000 kết nối đến máy chủ 198.51.100.20 ở cổng 443. Bộ bốn này phân biệt kết nối với một kết nối khác từ cùng máy khách đến cùng máy chủ nhưng dùng cổng nguồn khác.

Một tiến trình có thể mở nhiều kết nối TCP đồng thời đến cùng dịch vụ. Mỗi kết nối có trạng thái, sequence number, cửa sổ nhận, bộ đệm và các bộ định thời riêng. Một listening socket có thể nhận nhiều kết nối; mỗi lần ứng dụng gọi accept thành công, nó nhận một socket mới cho một kết nối cụ thể.

Kết nối TCP là song công (full-duplex): hai phía có thể gửi dữ liệu độc lập theo hai hướng. Vì vậy, kết thúc chiều gửi của một phía không nhất thiết kết thúc ngay chiều gửi của phía còn lại.

## 2. Vòng đời kết nối từ lúc mở đến lúc đóng

Một vòng đời thông thường gồm các giai đoạn:

1. Ứng dụng tạo socket và kết nối đến peer; TCP thực hiện three-way handshake.
2. Hai bên trao đổi dữ liệu theo luồng byte. Kết nối có thể được giữ mở để xử lý nhiều yêu cầu.
3. Một bên quyết định ngừng gửi và phát FIN để đóng chiều gửi của mình.
4. Bên kia xác nhận FIN, có thể tiếp tục gửi dữ liệu còn lại, rồi phát FIN khi đóng chiều gửi của nó.
5. TCP hoàn tất đóng kết nối và giải phóng trạng thái theo các quy tắc của giao thức.

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng A
    participant TA as TCP A
    participant TB as TCP B
    participant B as Ứng dụng B
    A->>TA: connect()
    TA->>TB: SYN
    TB-->>TA: SYN-ACK
    TA->>TB: ACK
    Note over TA,TB: Kết nối established
    A->>TA: Dữ liệu
    TA->>TB: TCP segments
    TB->>B: Luồng byte
    A->>TA: shutdown(SHUT_WR)
    TA->>TB: FIN
    TB-->>TA: ACK
    Note over TB,B: B vẫn có thể gửi dữ liệu
    B->>TB: Dữ liệu còn lại
    TB->>TA: TCP segments
    B->>TB: Đóng chiều gửi
    TB->>TA: FIN
    TA-->>TB: ACK
    Note over TA,TB: Kết nối đi vào trạng thái kết thúc
~~~

Ứng dụng có thể dùng kết nối trong nhiều phút hoặc nhiều giờ nếu cả hai đầu và các thiết bị trung gian cho phép. TCP không tự đóng kết nối chỉ vì không có dữ liệu trong một khoảng thời gian ngắn. Việc duy trì hay đóng kết nối còn phụ thuộc chính sách ứng dụng, timeout của hệ điều hành và timeout của proxy, firewall, NAT hoặc load balancer trên đường đi.

## 3. FIN đóng một chiều, không nhất thiết đóng cả kết nối

FIN cho biết một đầu không còn dữ liệu nào để gửi theo chiều tương ứng. Khi TCP nhận FIN, nó báo cho ứng dụng rằng peer đã kết thúc luồng byte gửi sang phía mình. Ứng dụng vẫn có thể gửi phản hồi hoặc dữ liệu theo chiều ngược lại nếu socket chưa đóng hoàn toàn.

Ví dụ, máy khách gửi một yêu cầu rồi gọi shutdown với SHUT_WR. Máy chủ đọc đến EOF, xử lý yêu cầu và gửi kết quả về. Máy khách vẫn đọc được kết quả trước khi đóng chiều nhận. Đây là cách đóng có trật tự khi ứng dụng muốn báo rằng mình đã gửi xong nhưng vẫn cần nhận dữ liệu.

~~~c
/* Minh họa: ngừng gửi nhưng tiếp tục nhận */
if (shutdown(sock, SHUT_WR) < 0) {
    perror("shutdown");
}

/* Tiếp tục recv() để đọc phản hồi cho đến EOF hoặc lỗi */
~~~

**shutdown(SHUT_WR)** ngừng gửi dữ liệu ở chiều của socket và khởi động quá trình gửi FIN khi dữ liệu đã xếp hàng được xử lý theo quy tắc TCP. **close()** giải phóng descriptor của tiến trình; việc TCP phát FIN ngay hay xử lý dữ liệu đang chờ còn phụ thuộc trạng thái socket và tùy chọn cấu hình như SO_LINGER.

Nếu ứng dụng đóng socket mà không đọc hết dữ liệu nhận hoặc dùng cách đóng abortive, peer có thể quan sát RST thay vì một quá trình đóng có trật tự. RST kết thúc kết nối đột ngột và có thể khiến dữ liệu chưa đọc bị loại bỏ. Vì vậy, khi cần bảo toàn dữ liệu, ứng dụng nên thiết kế quy trình shutdown và xác nhận ở tầng ứng dụng rõ ràng.

## 4. Các trạng thái đóng TCP thường gặp

TCP có nhiều trạng thái để hai đầu phối hợp kết thúc kết nối. Một số trạng thái thường gặp trong chẩn đoán:

| Trạng thái | Ý nghĩa khái quát | Điều cần chú ý |
|---|---|---|
| ESTABLISHED | Kết nối đang hoạt động | Có thể truyền dữ liệu hai chiều |
| FIN-WAIT-1 | Đầu chủ động đóng đã gửi FIN và chờ xác nhận | FIN có thể đang chờ ACK hoặc phản hồi FIN đồng thời |
| FIN-WAIT-2 | FIN của đầu chủ động đóng đã được xác nhận; đang chờ FIN từ peer | Nếu peer không đóng chiều gửi, trạng thái có thể tồn tại lâu |
| CLOSE-WAIT | Đã nhận FIN từ peer và đã gửi ACK; ứng dụng cục bộ chưa đóng socket | Nhiều CLOSE-WAIT kéo dài thường gợi ý ứng dụng chưa close |
| LAST-ACK | Đầu đã nhận FIN, ứng dụng đã đóng chiều gửi và TCP chờ ACK cho FIN của mình | Nếu ACK bị mất, FIN có thể được truyền lại |
| CLOSING | Hai phía gửi FIN gần như đồng thời và đang chờ xác nhận | Có thể xuất hiện trong simultaneous close |
| TIME-WAIT | Đầu đóng cuối cùng giữ trạng thái chờ trước khi giải phóng hoàn toàn | Giúp xử lý segment cũ còn trên mạng và retransmit FIN cuối |

Thông thường, đầu chủ động bắt đầu đóng sẽ đi qua FIN-WAIT và TIME-WAIT; đầu nhận FIN trước có thể ở CLOSE-WAIT rồi LAST-ACK. Tuy nhiên, hai phía có thể đóng gần như đồng thời nên đường đi trạng thái có thể khác.

### TIME-WAIT có mục đích gì?

TIME-WAIT thường được giữ trong khoảng 2MSL (hai lần Maximum Segment Lifetime) theo mô hình TCP cổ điển. Nó giúp:

- Cho phép đầu đóng cuối cùng truyền lại ACK nếu FIN cuối bị retransmit.
- Giảm nguy cơ segment cũ của kết nối trước bị nhầm vào một kết nối mới dùng lại cùng bộ bốn địa chỉ/cổng.

TIME-WAIT không tự nó là dấu hiệu rò rỉ bộ nhớ hay lỗi máy chủ. Một máy chủ hoặc máy khách tạo nhiều kết nối ngắn có thể có nhiều socket TIME-WAIT trong hoạt động bình thường. Cần xem tốc độ tạo kết nối, số lượng kết nối đồng thời và giới hạn cổng trước khi tìm cách thay đổi hành vi.

### CLOSE-WAIT kéo dài có ý nghĩa gì?

CLOSE-WAIT thường cho biết peer đã gửi FIN nhưng ứng dụng cục bộ chưa đóng socket. Nếu số socket CLOSE-WAIT tăng liên tục, hãy kiểm tra đường đi xử lý EOF, nhánh lỗi và việc giải phóng tài nguyên trong ứng dụng. Đây thường là vấn đề ở logic ứng dụng hoặc vòng đời socket, không phải bằng chứng rằng peer không gửi FIN.

## 5. Vì sao nên tái sử dụng kết nối?

Thiết lập TCP cần trao đổi handshake trước khi có thể truyền dữ liệu ứng dụng theo cách thông thường. Nếu dùng TLS, ứng dụng còn có thể phải thực hiện thêm quá trình thương lượng bảo mật. Đóng kết nối rồi mở kết nối mới cho mỗi yêu cầu làm tăng số lần handshake, số socket được tạo và số trạng thái phải quản lý.

Tái sử dụng kết nối có thể mang lại các lợi ích:

- Giảm độ trễ thiết lập cho các yêu cầu tiếp theo.
- Giảm số packet handshake và tải xử lý trên client, server, proxy và load balancer.
- Giảm số kết nối ngắn, giảm áp lực lên cổng nguồn tạm thời và trạng thái TIME-WAIT.
- Giữ một phiên xác thực hoặc ngữ cảnh giao thức ở tầng ứng dụng khi thiết kế cho phép.
- Tận dụng congestion window và các ước lượng RTT đã học được trên kết nối đang hoạt động, thay vì khởi đầu lại trên mỗi kết nối mới.

Tuy vậy, tái sử dụng không miễn phí. Một kết nối lâu ngày có thể đi qua một route hoặc backend đã thay đổi, bị thiết bị trung gian hết hạn, hoặc giữ trạng thái không còn phù hợp sau khi dịch vụ triển khai phiên bản mới. Pool kết nối cần giới hạn tuổi thọ và có cách xử lý kết nối stale.

## 6. Persistent connection và connection pool

**Persistent connection** là kết nối được giữ mở để phục vụ nhiều lần trao đổi. **Connection pool** là nhóm kết nối đã được thiết lập và được quản lý để nhiều yêu cầu trong ứng dụng có thể mượn rồi trả lại.

Một pool thường cần các giới hạn và chính sách:

- **Maximum connections:** giới hạn số kết nối tối đa đến một máy chủ hoặc một nhóm đích.
- **Minimum idle connections:** số kết nối nhàn rỗi tối thiểu nếu ứng dụng cần sẵn sàng cho burst.
- **Idle timeout:** thời gian một kết nối không được sử dụng trước khi pool đóng nó.
- **Maximum lifetime:** tuổi thọ tối đa của một kết nối, kể cả khi vẫn hoạt động.
- **Borrow validation:** cách kiểm tra kết nối có thể dùng trước khi giao cho yêu cầu mới.
- **Acquire timeout:** thời gian tối đa một yêu cầu chờ mượn kết nối khi pool đã hết chỗ.

Không có một bộ giá trị phù hợp cho mọi hệ thống. Nếu pool quá nhỏ, yêu cầu phải chờ và throughput giảm. Nếu pool quá lớn, server, database hoặc proxy có thể bị quá tải vì số kết nối đồng thời. Cần đặt giới hạn dựa trên năng lực backend, mô hình tải và số instance ứng dụng.

### Quy trình mượn và trả kết nối

~~~mermaid
flowchart TD
    A["Yêu cầu ứng dụng"] --> B["Mượn kết nối từ pool"]
    B --> C{"Có kết nối khả dụng?"}
    C -->|Có| D["Kiểm tra trạng thái / thời hạn"]
    C -->|Không| E["Chờ đến acquire timeout"]
    D --> F{"Kết nối còn dùng được?"}
    F -->|Có| G["Gửi yêu cầu và đọc đủ phản hồi"]
    F -->|Không| H["Đóng kết nối cũ, tạo kết nối mới"]
    H --> G
    G --> I{"Giao dịch hoàn tất an toàn?"}
    I -->|Có| J["Trả kết nối về pool"]
    I -->|Không / socket lỗi| K["Loại bỏ kết nối khỏi pool"]
    E --> L["Báo lỗi quá thời gian chờ"]
~~~

Khi trả kết nối về pool, ứng dụng phải bảo đảm giao thức trên kết nối đã ở trạng thái có thể tái sử dụng. Với TCP byte stream, không được trả socket về pool khi còn phản hồi chưa đọc, dữ liệu thừa chưa xử lý hoặc một giao dịch đang dang dở. Nếu hai yêu cầu dùng chung một kết nối mà không có cơ chế multiplexing, cần bảo đảm không có hai thao tác cùng đọc/ghi khiến byte của chúng bị trộn.

Kết nối lỗi hoặc có trạng thái không xác định cần được loại khỏi pool. Ví dụ, nếu máy chủ đóng kết nối trong lúc client đang chờ phản hồi, ứng dụng phải xác định yêu cầu có thể gửi lại an toàn hay không trước khi retry. TCP không thể tự quyết định một thao tác nghiệp vụ có được thực hiện hai lần hay không.

## 7. Phát hiện kết nối đã chết hoặc hết hạn

Một socket có thể vẫn hiển thị ESTABLISHED ở máy cục bộ dù peer đã tắt nguồn, mất mạng hoặc thiết bị NAT đã xóa trạng thái. TCP chỉ biết sự cố khi có dữ liệu cần gửi/nhận và cơ chế timeout hoặc keepalive phát hiện được vấn đề.

Có ba cách thường được dùng để kiểm tra khả năng tiếp tục giao tiếp:

### TCP keepalive

TCP keepalive là cơ chế ở tầng TCP. Khi socket được bật SO_KEEPALIVE, hệ điều hành có thể gửi probe sau một khoảng thời gian kết nối không có hoạt động. Nếu peer còn phản hồi TCP, kết nối tiếp tục được xem là còn sống ở tầng vận chuyển. Nếu không nhận được phản hồi sau số lần thử theo cấu hình, TCP có thể báo lỗi cho ứng dụng.

Trên Linux, các tham số thường gặp gồm:

~~~bash
sysctl net.ipv4.tcp_keepalive_time
sysctl net.ipv4.tcp_keepalive_intvl
sysctl net.ipv4.tcp_keepalive_probes
~~~

Ứng dụng cũng có thể cấu hình theo từng socket bằng SO_KEEPALIVE và các tùy chọn TCP_KEEPIDLE, TCP_KEEPINTVL, TCP_KEEPCNT trên hệ điều hành hỗ trợ.

Keepalive thường có chu kỳ khá dài theo mặc định trên nhiều hệ điều hành. Nó phù hợp để phát hiện peer hoặc đường truyền đã mất trong thời gian dài, nhưng không nên mặc định rằng keepalive sẽ phát hiện lỗi trong vài giây. Cấu hình cụ thể khác nhau theo hệ điều hành.

### Heartbeat ở tầng ứng dụng

Heartbeat là thông điệp do giao thức ứng dụng định nghĩa, ví dụ client gửi PING và server trả PONG. Ứng dụng có thể dùng heartbeat để kiểm tra dịch vụ ở đầu kia có còn xử lý được yêu cầu hay không, đo RTT ở tầng ứng dụng và duy trì trạng thái qua một số thiết bị trung gian.

Heartbeat có ý nghĩa cao hơn TCP keepalive trong việc xác nhận tiến trình ứng dụng có phản hồi, nhưng nó cũng có giới hạn. Nếu heartbeat chỉ được xử lý bởi một event loop khỏe mạnh trong khi database hoặc một dịch vụ phụ trợ đang lỗi, PONG vẫn có thể thành công dù nghiệp vụ thực tế không hoạt động.

Hãy đặt chu kỳ heartbeat, timeout và số lần bỏ lỡ dựa trên yêu cầu độ trễ, chi phí mạng và thời gian phục hồi. Heartbeat quá dày có thể tạo tải đáng kể khi có hàng triệu kết nối.

### Timeout ở tầng ứng dụng và thiết bị trung gian

Proxy, NAT, firewall và load balancer có thể xóa trạng thái kết nối nhàn rỗi sau một khoảng thời gian. Thời gian này có thể ngắn hơn nhiều so với TCP keepalive mặc định. Khi client gửi lại dữ liệu trên socket đã hết hạn ở thiết bị trung gian, nó có thể thấy timeout, RST hoặc lỗi ghi/đọc.

Ứng dụng cần biết idle timeout của các thành phần trên đường đi. Nếu cần giữ kết nối lâu hơn timeout đó, có thể dùng heartbeat phù hợp hoặc chủ động đóng và tạo lại kết nối trước khi hết hạn. Không nên gửi heartbeat thường xuyên hơn mức cần thiết nếu không có yêu cầu cụ thể.

## 8. Tái sử dụng kết nối trong giao thức ứng dụng

### HTTP/1.1

HTTP/1.1 thường hỗ trợ kết nối persistent theo mặc định trừ khi một bên yêu cầu đóng. Nhiều request/response tuần tự có thể dùng chung một TCP connection. Connection pool ở client giúp tái sử dụng socket đến cùng origin. Server vẫn có thể đóng kết nối theo idle timeout hoặc chính sách giới hạn số request.

Client cần xử lý trường hợp server đóng kết nối sau khi một response hoàn tất hoặc khi client đang chờ dùng lại. Một request gửi lại chỉ an toàn khi ngữ nghĩa HTTP và nghiệp vụ cho phép; các phương thức có tác dụng phụ cần xem xét idempotency.

### HTTP/2

HTTP/2 cho phép nhiều stream đồng thời trên một TCP connection. Điều này giảm nhu cầu mở nhiều kết nối để thực hiện các request song song. Tuy nhiên, các stream vẫn chia sẻ một TCP byte stream. Khi một segment TCP bị mất, dữ liệu phía sau trong cùng kết nối có thể bị chặn cho đến khi khoảng trống được phục hồi. Đây là một dạng head-of-line blocking ở tầng vận chuyển.

### HTTP/3 và QUIC

HTTP/3 chạy trên QUIC, sử dụng UDP làm nền và cung cấp nhiều stream có cơ chế phục hồi độc lập ở tầng QUIC. Mất dữ liệu của một stream không nhất thiết chặn việc giao dữ liệu của các stream khác theo cách một TCP connection đơn lẻ có thể gặp. QUIC có quản lý kết nối, mã hóa và điều khiển tắc nghẽn riêng; UDP cơ bản không tự cung cấp những chức năng này.

Các ví dụ trên cho thấy lựa chọn tái sử dụng phụ thuộc cả giao thức ứng dụng và yêu cầu về song song, độ trễ, tương thích và khả năng vận hành.

## 9. Cổng nguồn tạm thời và chi phí tạo kết nối liên tục

Khi client mở kết nối outbound, hệ điều hành thường cấp một cổng nguồn tạm thời (ephemeral port). Cổng này cùng với IP/cổng đích tạo thành bộ bốn nhận diện kết nối.

Nếu ứng dụng tạo rồi đóng rất nhiều kết nối ngắn đến cùng một dịch vụ, nó có thể sử dụng nhiều cổng nguồn và tạo nhiều socket TIME-WAIT. Trong một số tình huống, client có thể tạm thời không còn đủ cổng nguồn khả dụng để tạo kết nối mới đến cùng đích. NAT ở giữa cũng có bảng ánh xạ cổng riêng và có thể cạn tài nguyên trước máy client.

Trên Linux, có thể quan sát cổng nguồn tạm thời và trạng thái TIME-WAIT bằng:

~~~bash
sysctl net.ipv4.ip_local_port_range
ss -tan state time-wait
ss -s
~~~

Tạo kết nối mới liên tục còn tăng chi phí handshake, TLS handshake nếu có, cấp phát bộ nhớ và xử lý ở server. Connection reuse và pool được giới hạn hợp lý thường giảm churn. Tuy nhiên, tăng pool quá mức có thể làm số kết nối đồng thời đến backend tăng cao.

Không nên cố giải quyết port exhaustion bằng cách tùy tiện giảm TIME-WAIT hoặc bật các tùy chọn tái sử dụng cũ. TIME-WAIT có vai trò bảo vệ tính đúng đắn của TCP. Trước tiên hãy giảm connection churn, kiểm tra giới hạn cổng, NAT, số kết nối đến từng đích và chính sách pool.

## 10. Các tùy chọn socket thường bị nhầm với tái sử dụng kết nối

Tên gọi socket option có thể khiến người vận hành nhầm rằng chúng cho phép tái sử dụng một kết nối TCP đang hoạt động. Thực tế, các tùy chọn sau chủ yếu ảnh hưởng đến bind và listener:

| Tùy chọn | Công dụng khái quát | Không có nghĩa |
|---|---|---|
| SO_REUSEADDR | Cho phép bind lại địa chỉ/cổng trong một số tình huống theo quy tắc hệ điều hành, thường hữu ích khi khởi động lại server | Không cho phép hai kết nối TCP có cùng bộ bốn đang hoạt động dùng chung một socket |
| SO_REUSEPORT | Cho phép nhiều socket bind cùng địa chỉ/cổng trong điều kiện hệ điều hành cho phép, thường dùng để phân phối kết nối đến nhiều listener | Không phải connection pool và không tái sử dụng luồng byte của một kết nối |
| SO_KEEPALIVE | Bật TCP keepalive cho socket nếu hệ điều hành hỗ trợ | Không phải heartbeat nghiệp vụ và không xác nhận dịch vụ ứng dụng khỏe mạnh |
| SO_LINGER | Điều chỉnh hành vi close liên quan đến dữ liệu đang chờ và thời gian chờ đóng | Không phải cách chung để làm kết nối persistent hoặc giải phóng an toàn mọi socket |

Hãy phân biệt **tái sử dụng kết nối** ở tầng ứng dụng với **tái sử dụng địa chỉ/cổng khi bind** ở tầng socket. Chúng giải quyết các vấn đề khác nhau và có ngữ nghĩa phụ thuộc hệ điều hành.

## 11. Thiết kế retry và reconnect an toàn

Kết nối dài hạn có thể bị đứt do mạng, máy chủ khởi động lại, idle timeout hoặc thay đổi định tuyến. Client cần có chiến lược reconnect để phục hồi mà không tạo một đợt kết nối dồn dập.

Một số nguyên tắc:

- Dùng exponential backoff: tăng dần khoảng chờ giữa các lần thử khi thất bại liên tiếp.
- Thêm jitter ngẫu nhiên để nhiều client không cùng reconnect đúng một thời điểm.
- Đặt giới hạn trên cho thời gian chờ và giới hạn tổng số lần thử theo ngữ cảnh nghiệp vụ.
- Phân biệt lỗi tạm thời, lỗi xác thực và lỗi cấu hình; không retry vô hạn với lỗi không thể tự phục hồi.
- Khi reconnect, thiết lập lại trạng thái phiên và xác thực theo giao thức ứng dụng.
- Chỉ retry yêu cầu khi biết yêu cầu an toàn để gửi lại hoặc có mã định danh/idempotency để tránh thực hiện nghiệp vụ hai lần.

Ví dụ một chính sách backoff đơn giản:

~~~text
attempt 1: chờ khoảng 1 giây
attempt 2: chờ khoảng 2 giây
attempt 3: chờ khoảng 4 giây
attempt 4: chờ khoảng 8 giây
...
giới hạn thời gian chờ tối đa, rồi thêm jitter
~~~

Các con số chỉ minh họa. Dịch vụ thời gian thực có thể cần thời gian phục hồi ngắn hơn; hệ thống nền hoặc client hàng loạt có thể chờ lâu hơn để tránh gây tải lên dịch vụ đang khôi phục.

## 12. Chẩn đoán kết nối dài hạn

Khi một ứng dụng thỉnh thoảng gặp lỗi trên socket được tái sử dụng, hãy thu thập bằng chứng ở cả TCP và tầng ứng dụng.

| Dấu hiệu | Khả năng cần kiểm tra | Cách xác minh |
|---|---|---|
| Socket hiển thị ESTABLISHED nhưng lần ghi tiếp theo thất bại | Peer hoặc thiết bị trung gian đã mất trạng thái | Bắt gói hai đầu, kiểm tra RST, retransmission và timeout |
| Lỗi chỉ xuất hiện sau thời gian nhàn rỗi | Idle timeout của NAT, proxy hoặc load balancer | So sánh thời điểm lỗi với timeout cấu hình và thử heartbeat |
| Nhiều CLOSE-WAIT kéo dài | Ứng dụng chưa đóng socket sau khi nhận FIN | Kiểm tra đường xử lý EOF, exception và giải phóng descriptor |
| Nhiều TIME-WAIT | Nhiều kết nối ngắn hoặc ứng dụng chủ động đóng thường xuyên | Đo connection churn, số kết nối mới mỗi giây và pool hit rate |
| Pool trả về socket lỗi | Kết nối stale hoặc phản hồi chưa đọc hết | Kiểm tra trước khi mượn, trạng thái giao thức và log lần sử dụng trước |
| Client hết cổng nguồn | Mở quá nhiều kết nối outbound hoặc NAT cạn mapping | Kiểm tra ephemeral range, TIME-WAIT và bảng NAT |
| Độ trễ tăng dù TCP vẫn established | Server xử lý chậm hoặc hàng đợi ứng dụng bị nghẽn | Đo latency theo request, worker queue và thời gian chờ backend |

Các lệnh Linux thường hữu ích:

~~~bash
ss -tan
ss -tan state established
ss -tan state close-wait
ss -tan state time-wait
ss -s
~~~

Trong Wireshark, có thể lọc FIN, RST và retransmission:

~~~text
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.keep_alive
~~~

Capture ở một phía có thể không cho biết segment đã bị mất trên mạng hay bị bỏ qua tại điểm bắt gói. Hãy đối chiếu capture hai đầu, bộ đếm socket, log ứng dụng và thời điểm các thiết bị trung gian hết hạn kết nối.

## 13. Tình huống thực tế

### API client gọi dịch vụ liên tục

Một client gửi hàng trăm request mỗi phút đến cùng API. Nếu mỗi request tạo một TCP connection mới, client và server phải thực hiện nhiều handshake, đồng thời phát sinh nhiều socket ngắn và TIME-WAIT. Dùng HTTP persistent connection hoặc connection pool có giới hạn có thể giảm độ trễ và connection churn.

Pool vẫn phải xử lý server chủ động đóng kết nối sau idle timeout. Khi mượn một socket đã nhàn rỗi lâu, client cần phát hiện lỗi và chỉ retry request nếu an toàn về mặt nghiệp vụ.

### Dịch vụ thông báo giữ kết nối hàng giờ

Một hệ thống notification giữ kết nối TCP để server có thể gửi sự kiện khi cần. Nếu mạng di động chuyển vùng hoặc NAT xóa mapping do nhàn rỗi, socket có thể trông như còn mở ở một đầu nhưng không còn đường truyền thực tế. Heartbeat định kỳ và timeout phù hợp giúp phát hiện kết nối chết; reconnect có backoff và jitter giúp tránh dồn tải sau khi mạng phục hồi.

### Máy chủ có nhiều CLOSE-WAIT

Sau một đợt client ngắt kết nối, số socket CLOSE-WAIT tăng và không giảm. Peer đã gửi FIN, nhưng ứng dụng server không đóng socket ở một nhánh xử lý lỗi. Kiểm tra log EOF và đường cleanup, bảo đảm mọi đường thoát đều giải phóng socket sau khi dữ liệu cần thiết đã được xử lý.

### TIME-WAIT tăng sau một chiến dịch gọi API

Một tác vụ batch mở kết nối mới cho từng bản ghi. Sau khi hoàn thành, máy chạy tác vụ chủ động đóng hàng nghìn kết nối và tạo nhiều TIME-WAIT. Có thể cải thiện bằng pool có giới hạn, tái sử dụng persistent connection và giới hạn concurrency. Cần kiểm tra backend có chịu được số kết nối đồng thời của pool hay không.

## 14. Ghi nhớ

- Kết nối TCP được nhận diện bằng bộ bốn IP nguồn, cổng nguồn, IP đích và cổng đích; mỗi kết nối có trạng thái riêng.
- TCP song công; FIN đóng chiều gửi của một phía và không nhất thiết kết thúc ngay chiều ngược lại.
- TIME-WAIT giúp xử lý FIN cuối và tránh nhầm segment cũ với kết nối mới; CLOSE-WAIT kéo dài thường cần kiểm tra việc ứng dụng close socket.
- Tái sử dụng kết nối giảm handshake và connection churn, nhưng pool cần giới hạn số lượng, idle timeout, lifetime và cách loại bỏ socket stale.
- TCP keepalive kiểm tra khả năng phản hồi ở tầng vận chuyển; heartbeat ứng dụng kiểm tra thông điệp ở tầng ứng dụng. Cả hai cần timeout phù hợp.
- NAT, proxy và load balancer có idle timeout riêng; socket ESTABLISHED tại một máy không chứng minh toàn đường đi vẫn còn trạng thái.
- Mở quá nhiều kết nối ngắn có thể gây áp lực lên ephemeral port, TIME-WAIT và bảng NAT.
- Retry cần backoff, jitter và kiểm tra tính an toàn nghiệp vụ để tránh reconnect storm hoặc thực hiện một thao tác nhiều lần.

Khi quyết định giữ hay tái sử dụng một kết nối TCP, hãy cân nhắc chi phí handshake, độ dài phiên, idle timeout trên đường đi, năng lực backend và cách phục hồi khi socket đã hết hạn. Một chính sách pool và reconnect có giới hạn giúp duy trì hiệu năng mà vẫn kiểm soát được tài nguyên và lỗi kết nối.
