# Connection Pool, kết nối dài và phát hiện kết nối hỏng

Thiết lập TCP connection cần một quá trình bắt tay và tạo trạng thái ở hai đầu. Nếu ứng dụng mở một kết nối mới cho từng request ngắn, nó liên tục trả chi phí handshake, TLS handshake (nếu có), cấp phát socket và đóng kết nối. **Connection pool** và **kết nối dài (persistent connection)** giúp tái sử dụng kết nối đã mở, giảm độ trễ khởi tạo và giới hạn số socket đồng thời.

Kết nối dài cũng có rủi ro: peer có thể đóng kết nối khi ứng dụng không hoạt động, NAT hoặc firewall có thể hết hạn mapping, máy chủ có thể restart, hoặc mạng có thể đứt mà client chưa nhận được tín hiệu ngay. Một socket còn được giữ trong pool chưa chắc vẫn dùng được. Ứng dụng cần timeout, kiểm tra sức khỏe phù hợp và cách xử lý kết nối hỏng an toàn.

Bài học này giải thích vòng đời connection pool, các giới hạn pool, TCP keepalive và kiểm tra ở tầng ứng dụng, cách phát hiện stale connection, lựa chọn retry và công cụ chẩn đoán. Trọng tâm là quản lý kết nối có giới hạn trong môi trường TCP thực tế.

## 1. Vì sao cần tái sử dụng TCP connection?

Một TCP connection mới thường cần three-way handshake trước khi truyền dữ liệu ứng dụng. Nếu dùng TLS, hai phía còn phải thực hiện TLS handshake hoặc quá trình resume phù hợp. Mở rồi đóng kết nối cho từng request ngắn có thể tạo nhiều gói điều khiển và làm tăng độ trễ.

Ví dụ một client gọi cùng dịch vụ nhiều lần:

~~~text
Không tái sử dụng:
Request 1 -> TCP handshake -> TLS handshake -> request/response -> close
Request 2 -> TCP handshake -> TLS handshake -> request/response -> close
Request 3 -> TCP handshake -> TLS handshake -> request/response -> close

Tái sử dụng:
TCP handshake -> TLS handshake
                    |
                    +-> Request 1 / Response 1
                    +-> Request 2 / Response 2
                    +-> Request 3 / Response 3
                    |
                 close khi hết nhu cầu
~~~

Khi giữ kết nối, handshake được chia sẻ cho nhiều request. Ứng dụng cũng giảm việc tạo socket liên tục và giảm số lần chuyển trạng thái kết nối. Lợi ích thực tế phụ thuộc số request trên mỗi kết nối, thời gian idle, tải server và chính sách timeout.

### Persistent connection và connection pool

Hai khái niệm liên quan nhưng không giống nhau:

- **Persistent connection** là một kết nối được giữ mở để dùng cho nhiều lần trao đổi.
- **Connection pool** là tập hợp các kết nối đã mở hoặc sẵn sàng mở, được quản lý để nhiều request có thể mượn và trả lại.

Một ứng dụng đơn luồng có thể giữ một persistent connection. Một server có nhiều request đồng thời thường cần pool hoặc cơ chế multiplexing để quản lý nhiều kết nối. Pool thường cung cấp giới hạn số kết nối, thời gian chờ mượn, thời gian idle, thời gian sống tối đa và quy tắc loại bỏ kết nối hỏng.

Pool không làm TCP trở thành giao thức không kết nối. Mỗi socket TCP trong pool vẫn là một connection riêng có sequence number, ACK state, send/receive buffer và trạng thái TCP.

## 2. Vòng đời của một kết nối trong pool

Một connection pool thường quản lý các trạng thái logic sau:

1. **Tạo mới:** mở socket, kết nối TCP đến endpoint và thực hiện TLS nếu cần.
2. **Sẵn sàng (idle):** kết nối đang mở nhưng chưa được request nào mượn.
3. **Đang sử dụng (leased/in use):** một request hoặc worker đang dùng kết nối.
4. **Trả lại:** request hoàn tất và trả kết nối về pool nếu giao thức cho phép tái sử dụng.
5. **Loại bỏ:** đóng kết nối khi peer đã đóng, có lỗi, quá hạn, không còn phù hợp hoặc pool cần giảm kích thước.

~~~text
                 +--------------------+
                 | Tạo socket / connect|
                 +----------+---------+
                            |
                            v
                      +-----+-----+
             +------->| Idle pool |<----------------+
             |        +-----+-----+                 |
             |              | borrow                | release
             |              v                       |
             |        +-----+------+                |
             |        | In use     |----------------+
             |        +-----+------+
             |              |
             |              | lỗi / stale / hết hạn
             |              v
             |        +-----+------+
             +--------| Close      |
                      +------------+
~~~

Không phải mọi thư viện đều dùng đúng tên trạng thái này, nhưng chu trình mượn, sử dụng, trả lại và loại bỏ là ý tưởng phổ biến.

### Khi nào không được trả kết nối về pool?

Kết nối cần bị loại bỏ nếu:

- Peer đã gửi FIN hoặc reset kết nối.
- Lời gọi đọc/ghi gặp lỗi cho thấy socket không còn dùng được.
- TLS session hoặc giao thức ứng dụng báo lỗi khiến stream không thể tiếp tục an toàn.
- Request timeout và trạng thái stream không thể xác định hoặc không thể đồng bộ lại.
- Kết nối đã vượt quá max lifetime hoặc bị pool đánh dấu không còn hợp lệ.
- Ứng dụng đã đọc một phần response nhưng bỏ dở theo cách làm mất đồng bộ framing.

Đặc biệt với TCP stream, nếu một request bị hủy giữa lúc đang đọc response, byte còn lại có thể vẫn nằm trong stream. Nếu trả socket đó về pool mà không tiêu thụ hoặc đồng bộ phần dữ liệu còn lại, request kế tiếp có thể đọc nhầm response cũ. Trong trường hợp không thể khôi phục framing chắc chắn, đóng socket an toàn hơn.

## 3. Các giới hạn quan trọng của connection pool

Pool cần giới hạn để tránh tạo quá nhiều kết nối hoặc để request chờ vô hạn. Những tham số thường gặp:

| Tham số | Ý nghĩa | Khi cấu hình sai |
|---|---|---|
| Maximum pool size | Số kết nối tối đa trong pool | Quá lớn gây áp lực lên server, file descriptor và bộ nhớ; quá nhỏ gây chờ mượn |
| Minimum idle | Số kết nối nhàn rỗi muốn duy trì | Quá lớn giữ nhiều socket không cần thiết; quá nhỏ làm tăng thời gian tạo kết nối khi có burst |
| Connection acquire timeout | Thời gian request chờ lấy kết nối | Không giới hạn có thể giữ request/worker quá lâu |
| Idle timeout | Thời gian một kết nối nhàn rỗi trước khi pool cân nhắc đóng | Quá dài dễ giữ stale connection; quá ngắn làm mất lợi ích tái sử dụng |
| Maximum lifetime | Tuổi tối đa của kết nối tính từ lúc tạo | Không giới hạn có thể giữ kết nối qua thay đổi hạ tầng; quá ngắn làm churn |
| Validation timeout | Thời gian tối đa cho thao tác kiểm tra kết nối | Quá dài làm chậm borrow; quá ngắn tạo false failure |
| Connect timeout | Thời gian tối đa để thiết lập kết nối mới | Quá dài làm request chờ lâu khi endpoint không thể tiếp cận |

Tên tham số và cách tính có thể khác giữa các thư viện. Ví dụ, một thư viện có thể tính idle timeout từ lần trả kết nối gần nhất; thư viện khác có thể dùng thời điểm hoạt động cuối cùng. Hãy đọc tài liệu của pool cụ thể thay vì giả định tên giống nhau đồng nghĩa hành vi giống nhau.

### Pool size không nên chọn chỉ theo số thread

Một pool quá nhỏ có thể làm request xếp hàng chờ kết nối dù server còn khả năng xử lý. Một pool quá lớn có thể tạo nhiều kết nối đồng thời, tăng bộ nhớ và làm server quá tải. Số kết nối cần dựa trên latency, concurrency, throughput, giới hạn server và số instance của ứng dụng.

Định luật Little cung cấp một ước lượng hữu ích:

\[
L = \lambda W
\]

Trong đó:

- \(L\) là số request trung bình đang ở trong hệ thống.
- \(\lambda\) là throughput trung bình (request mỗi giây).
- \(W\) là thời gian trung bình một request chiếm tài nguyên.

Ví dụ, nếu dịch vụ xử lý trung bình 200 request/giây và mỗi request giữ kết nối 50 ms (0,05 giây), số kết nối đang được sử dụng trung bình xấp xỉ:

\[
L = 200 \times 0.05 = 10
\]

Đây là mức trung bình, không phải pool size tối ưu. Cần thêm headroom cho burst, tail latency và thời gian kết nối không sẵn sàng, nhưng cũng phải giới hạn tổng kết nối ở cấp toàn hệ thống.

Nếu có 20 instance ứng dụng và mỗi instance đặt max pool size là 50, tổng khả năng mở kết nối có thể lên đến 1.000. Server upstream phải chịu được tổng tải đó, không chỉ con số của một instance.

## 4. Kết nối dài có thể bị hỏng như thế nào?

Một TCP socket có thể vẫn tồn tại trong bộ nhớ client dù peer hoặc đường mạng đã thay đổi. Một số trường hợp thường gặp:

**Peer đóng bình thường.** Server gửi FIN khi đóng kết nối. Client có thể nhận EOF khi đọc sau khi dữ liệu còn lại đã được tiêu thụ. Kết nối không còn phù hợp để gửi request mới.

**Peer reset.** Server hoặc thiết bị mạng gửi RST. Lời gọi đọc/ghi có thể trả lỗi reset hoặc broken pipe tùy hệ điều hành và thời điểm.

**Mạng bị đứt im lặng.** Router, Wi-Fi hoặc đường truyền biến mất mà không có FIN/RST đến client. Socket có thể ở trạng thái tưởng như còn mở cho đến khi có thao tác I/O, retransmission timeout hoặc probe phát hiện lỗi.

**NAT/firewall hết hạn state.** Một mapping hoặc trạng thái firewall cho kết nối idle có thể bị xóa. Khi client gửi dữ liệu tiếp, packet có thể bị drop hoặc nhận RST/ICMP tùy thiết bị.

**Server restart hoặc deploy.** Kết nối cũ bị đóng, reset hoặc trở nên không dùng được. Pool cần loại các socket cũ và tạo kết nối mới khi có nhu cầu.

**Quá tải hoặc timeout ở tầng ứng dụng.** Server có thể còn giữ TCP connection nhưng không xử lý request đúng hạn. TCP connection đang ESTABLISHED không chứng minh dịch vụ ứng dụng khỏe.

### FIN, RST và trạng thái socket

- **FIN** báo một phía đã kết thúc gửi dữ liệu theo chiều của mình. TCP hỗ trợ half-close: phía còn lại vẫn có thể gửi cho đến khi chiều đó cũng đóng.
- **RST** hủy kết nối ngay ở mức TCP; dữ liệu chưa được xử lý có thể bị mất.
- **EOF khi đọc** thường cho biết peer đã đóng chiều gửi và không còn byte nào để đọc. Ứng dụng vẫn cần xử lý trạng thái ghi và giao thức ở tầng trên.
- **ESTABLISHED** chỉ mô tả trạng thái TCP tại thời điểm quan sát. Một đường mạng có thể đã hỏng nhưng kernel chưa phát hiện.

Đừng chỉ kiểm tra một cờ hoặc một trạng thái rồi kết luận kết nối dùng được. Tính hợp lệ của kết nối còn phụ thuộc thời điểm, thao tác tiếp theo và giao thức ứng dụng.

## 5. TCP keepalive: phát hiện peer không phản hồi

TCP keepalive là cơ chế probe ở tầng TCP. Khi kết nối đủ lâu không có hoạt động, kernel có thể gửi probe để kiểm tra peer còn phản hồi hay không. Nếu không nhận được phản hồi sau số lần thử và khoảng thời gian được cấu hình, hệ điều hành có thể báo lỗi cho socket.

Keepalive hữu ích với kết nối dài ít lưu lượng, nhưng có một số giới hạn:

- Không nhất thiết được bật mặc định cho mọi socket.
- Timer mặc định của hệ điều hành có thể rất dài.
- Probe chỉ kiểm tra phản hồi TCP ở peer/path; không chứng minh ứng dụng server đang xử lý request.
- Một peer vẫn có thể ACK TCP dù thread xử lý ứng dụng bị treo hoặc service phụ thuộc đã lỗi.
- NAT và firewall có thể có timeout riêng; khoảng probe cần phù hợp môi trường mạng.

### Cấu hình keepalive ở mức socket

Trên nhiều hệ thống POSIX, ứng dụng có thể bật SO_KEEPALIVE:

~~~c
int enabled = 1;
setsockopt(fd, SOL_SOCKET, SO_KEEPALIVE,
           &enabled, sizeof(enabled));
~~~

Một số hệ điều hành còn cho phép cấu hình thời gian idle trước probe, khoảng cách giữa các probe và số lần thử. Tên option và đơn vị khác nhau; ví dụ Linux thường có TCP_KEEPIDLE, TCP_KEEPINTVL và TCP_KEEPCNT. Windows có cơ chế cấu hình keepalive riêng qua Winsock. Không nên sao chép các giá trị hoặc tên option giữa nền tảng mà không kiểm tra tài liệu.

Keepalive phù hợp để phát hiện kết nối đã chết sau thời gian idle. Nó không thay thế request timeout, health check ứng dụng hoặc deadline của toàn bộ công việc.

## 6. Phát hiện kết nối hỏng ở tầng ứng dụng

Ứng dụng có thể cần phát hiện sớm hơn TCP keepalive hoặc kiểm tra sâu hơn khả năng phản hồi của service. Một số cách:

### Health check hoặc heartbeat

Client gửi một thông điệp nhỏ ở tầng ứng dụng, server trả lời theo giao thức. Ví dụ:

~~~text
Client                         Server
  |                               |
  |-------- PING / nonce -------->|
  |                               |
  |<------- PONG / nonce ---------|
  |                               |
~~~

Heartbeat xác nhận nhiều hơn TCP keepalive nếu server chỉ trả PONG sau khi ứng dụng đã xử lý thông điệp. Tuy nhiên, nó vẫn cần được thiết kế cẩn thận: PONG có thể chỉ xác nhận event loop đang chạy, không đảm bảo database hoặc dịch vụ phụ thuộc khỏe.

Heartbeat cần có:

- ID hoặc nonce để ghép phản hồi với lần probe.
- Timeout rõ ràng.
- Giới hạn số probe đồng thời.
- Chu kỳ gửi phù hợp với idle timeout của mạng.
- Quy tắc xử lý phản hồi trễ hoặc trùng.
- Cơ chế tránh mọi client gửi heartbeat đồng thời gây burst.

### Kiểm tra khi mượn kết nối

Pool có thể kiểm tra một kết nối idle trước khi giao cho request. Có hai cách phổ biến:

- **Validation query/message:** gửi thông điệp kiểm tra theo giao thức và chờ phản hồi.
- **Lightweight socket check:** kiểm tra một số trạng thái hoặc dùng API thư viện để phát hiện socket đã đóng.

Validation query có thể kiểm tra peer ở tầng ứng dụng tốt hơn, nhưng tốn một lượt trao đổi và có thể làm tăng latency khi borrow. Kiểm tra trạng thái socket cục bộ thường nhanh nhưng không thể chứng minh peer còn sống nếu đường mạng bị đứt im lặng.

Không có phép kiểm tra nào loại bỏ hoàn toàn race condition: kết nối có thể khỏe lúc validation nhưng bị peer đóng ngay sau đó, trước khi request gửi xong. Vì vậy, ứng dụng vẫn cần xử lý lỗi I/O trong lúc sử dụng.

### Kiểm tra chủ động và thụ động

| Cách kiểm tra | Khi nào xảy ra | Ưu điểm | Giới hạn |
|---|---|---|---|
| TCP keepalive | Kernel probe sau thời gian idle | Không cần giao thức ứng dụng riêng | Có thể phát hiện chậm; không kiểm tra sức khỏe logic ứng dụng |
| Heartbeat ứng dụng | Theo chu kỳ hoặc khi idle | Kiểm tra được xử lý ở tầng ứng dụng | Tạo traffic và cần xử lý timeout/false positive |
| Validate on borrow | Ngay trước khi pool giao socket | Giảm khả năng giao stale connection | Tăng thời gian borrow; vẫn có race sau validation |
| Phát hiện qua I/O thật | Khi request đọc/ghi | Không cần probe riêng | Request đầu tiên sau khi kết nối hỏng có thể thất bại |

Thiết kế tốt thường kết hợp timeout cho request, xử lý lỗi I/O và một chính sách kiểm tra idle phù hợp. Không cần bật mọi cơ chế cho mọi ứng dụng.

## 7. Timeout cần phối hợp với pool

Một request dùng pool có thể chờ ở nhiều giai đoạn:

1. Chờ lấy connection từ pool.
2. Nếu không có connection phù hợp, chờ tạo TCP connection mới.
3. Thực hiện TLS handshake nếu có.
4. Gửi request và chờ response.
5. Đọc response đến khi hoàn tất.

Các timeout cần có phạm vi rõ:

| Timeout | Phạm vi |
|---|---|
| Acquire timeout | Thời gian chờ lấy socket từ pool |
| Connect timeout | Thời gian thiết lập TCP connection mới |
| TLS handshake timeout | Thời gian bắt tay bảo mật |
| Write timeout | Thời gian thao tác ghi có thể tiến triển hoặc hoàn tất |
| Read/idle timeout | Thời gian chờ dữ liệu hoặc khoảng không có dữ liệu |
| Request deadline | Tổng thời gian từ đầu đến cuối, gồm cả thời gian chờ pool và các bước I/O |

Không nên đặt mỗi bước một timeout độc lập rồi để tổng request kéo dài không giới hạn. Tạo một deadline ở đầu request, sau đó mỗi giai đoạn chỉ dùng phần thời gian còn lại:

~~~text
deadline = monotonic_now() + request_budget

remaining = deadline - monotonic_now()
connection = pool.acquire(timeout=min(acquire_limit, remaining))

remaining = deadline - monotonic_now()
if remaining <= 0:
    fail_deadline()

perform_request(connection, timeout=remaining)
~~~

Đây là pseudocode. Mã thật cần truyền cancellation/deadline xuống thư viện I/O và bảo đảm kết nối đang dùng được đóng hoặc loại khỏi pool nếu trạng thái stream không còn an toàn.

### Idle timeout và max lifetime

Idle timeout giới hạn thời gian kết nối không được mượn hoặc không có hoạt động theo định nghĩa của pool. Max lifetime giới hạn tổng tuổi kết nối kể từ khi tạo, kể cả khi kết nối vẫn hoạt động. Hai giá trị này giải quyết hai vấn đề khác nhau:

- Idle timeout giảm số kết nối nhàn rỗi và hạn chế giữ socket qua thời gian dài không hoạt động.
- Max lifetime giúp xoay vòng kết nối trước khi hạ tầng trung gian hoặc server chủ động hết hạn chúng.

Nếu load balancer hoặc firewall đóng kết nối idle sau 10 phút, pool có thể đặt idle timeout thấp hơn ngưỡng đó với một khoảng đệm. Nếu server chủ động giới hạn tuổi kết nối, max lifetime của client nên phù hợp để tránh dùng socket sắp bị server đóng. Các giá trị cần lấy từ cấu hình thực tế của hạ tầng, không đoán theo mặc định chung.

## 8. Xử lý stale connection và retry an toàn

**Stale connection** là kết nối mà pool nghĩ còn dùng được nhưng peer hoặc đường truyền đã làm nó không còn hợp lệ. Lỗi thường chỉ lộ ra khi request tiếp theo đọc hoặc ghi.

Khi I/O thất bại:

1. Đánh dấu socket không còn sử dụng được.
2. Không trả socket đó về pool.
3. Đóng hoặc giải phóng socket theo API.
4. Phân loại lỗi và xác định request đã gửi đến server đến đâu.
5. Chỉ retry nếu thao tác có thể lặp an toàn và còn deadline.
6. Nếu retry, lấy một connection khác hoặc tạo connection mới.

### Vì sao retry có thể gây tác dụng phụ lặp?

Giả sử client gửi yêu cầu tạo đơn hàng. Server xử lý và commit thành công, nhưng phản hồi bị mất khi đường truyền hỏng. Client thấy timeout và không biết server đã thực hiện hay chưa. Nếu gửi lại trên kết nối mới, server có thể tạo đơn hàng thứ hai.

TCP retransmission chỉ xử lý việc truyền byte trong cùng kết nối; nó không bảo đảm một thao tác nghiệp vụ chỉ được thực hiện một lần. Khi connection bị reset sau khi gửi request, client thường không thể suy ra chắc chắn server chưa nhận hoặc chưa commit.

Với thao tác có tác dụng phụ, hãy dùng idempotency key hoặc request ID do ứng dụng định nghĩa. Server lưu kết quả theo key và trả lại kết quả đã có khi nhận lại cùng thao tác. Với thao tác đọc hoặc thao tác idempotent, retry thường đơn giản hơn nhưng vẫn cần giới hạn số lần và deadline.

### Retry không nên tạo bão kết nối

Nếu upstream đang lỗi, tất cả client cùng loại stale connection và mở kết nối mới liên tục có thể tạo connection storm. Dùng backoff có jitter, giới hạn số lần retry, giới hạn tốc độ tạo connection và circuit breaker phù hợp. Pool cũng cần tránh nhiều thread đồng thời tạo quá nhiều kết nối vượt max pool size.

## 9. TCP keepalive, heartbeat và HTTP keep-alive không giống nhau

Các thuật ngữ có tên gần nhau nhưng khác phạm vi:

| Cơ chế | Lớp | Ý nghĩa |
|---|---|---|
| TCP keepalive | TCP/kernel | Probe kết nối idle để phát hiện peer hoặc đường truyền có thể đã mất |
| Application heartbeat | Giao thức ứng dụng | Thông điệp PING/PONG hoặc health request để kiểm tra peer theo logic ứng dụng |
| HTTP persistent connection / keep-alive | HTTP trên TCP hoặc transport phù hợp | Tái sử dụng kết nối cho nhiều trao đổi HTTP theo quy tắc phiên bản HTTP |
| Connection pool | Thư viện/ứng dụng | Quản lý nhiều kết nối để request mượn và trả lại |

HTTP/1.1 thường dùng persistent connection theo mặc định trừ khi đóng rõ ràng; HTTP/2 multiplex nhiều stream trên một connection TCP; HTTP/3 dùng QUIC trên UDP. Pool và keepalive trong từng giao thức có semantics khác nhau. Không nên nhầm HTTP keep-alive với TCP SO_KEEPALIVE.

## 10. Quan sát kết nối bằng công cụ hệ thống

### Linux

Xem TCP connection và trạng thái:

~~~bash
ss -tan
ss -tan state established
ss -tan state time-wait
~~~

Xem thông tin tiến trình giữ socket (cần quyền phù hợp):

~~~bash
ss -tanp
~~~

Các lệnh giúp kiểm tra số kết nối ESTABLISHED, TIME-WAIT, CLOSE-WAIT và endpoint. Nhiều socket CLOSE-WAIT kéo dài có thể gợi ý ứng dụng chưa đóng socket sau khi peer gửi FIN. Nhiều TIME-WAIT có thể xuất hiện khi ứng dụng tạo và đóng nhiều kết nối; cần xem vai trò chủ động đóng và tốc độ tạo connection trước khi kết luận có lỗi.

### Windows

~~~powershell
Get-NetTCPConnection
Get-NetTCPConnection -State Established
Get-NetTCPConnection -State TimeWait
netstat -ano
~~~

Đối chiếu PID với tiến trình ứng dụng để tìm pool nào đang giữ nhiều kết nối. Một số trạng thái và tên hiển thị khác nhau giữa hệ điều hành.

### Wireshark và tcpdump

Trong Wireshark, có thể lọc:

~~~text
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
~~~

Các filter giúp nhận diện mở kết nối, đóng kết nối, reset và retransmission. Khi điều tra stale connection, tìm xem peer gửi FIN/RST trước request mới hay client chỉ phát hiện lỗi sau một khoảng retransmission.

Trên Linux:

~~~bash
sudo tcpdump -nn -i any 'host 198.51.100.20 and tcp'
~~~

Địa chỉ 198.51.100.20 thuộc dải dành cho tài liệu, dùng làm ví dụ. Thay bằng địa chỉ server trong môi trường kiểm thử. Capture ở client và server giúp xác định packet có rời client, đến server và có phản hồi quay về hay không.

## 11. Quy trình chẩn đoán connection pool

Khi request thỉnh thoảng thất bại sau một thời gian idle, hãy kiểm tra:

1. **Pool có cấp socket cũ không?** Ghi tuổi kết nối, thời điểm hoạt động cuối, thời điểm trả vào pool và thời điểm mượn lại.
2. **Peer hoặc middlebox có đóng trước không?** Tìm FIN/RST hoặc khoảng im lặng trong packet capture; đối chiếu idle timeout của server, NAT và firewall.
3. **TCP keepalive có được bật không?** Xác định timer thực tế của hệ điều hành và thời gian probe so với idle timeout mạng.
4. **Có heartbeat hoặc validate on borrow không?** Kiểm tra chi phí, timeout và khả năng phát hiện ứng dụng không khỏe.
5. **Timeout tổng có được áp dụng không?** Đảm bảo acquire, connect, TLS, write và read cùng nằm trong request deadline.
6. **Socket lỗi có bị trả lại pool không?** Một socket đã nhận RST hoặc stream mất đồng bộ phải bị loại bỏ.
7. **Retry có an toàn không?** Xác định request có thể đã được server xử lý; dùng idempotency key nếu có tác dụng phụ.
8. **Pool có quá tải không?** Theo dõi active, idle, pending acquire, acquire latency, connection creation rate và số lần timeout.
9. **Tổng kết nối có vượt giới hạn upstream không?** Nhân max pool size với số instance và tính cả các service client khác.

### Metric nên theo dõi

| Metric | Điều nó giúp phát hiện |
|---|---|
| Active connections | Số kết nối đang được request sử dụng |
| Idle connections | Số kết nối đang nằm chờ trong pool |
| Pending acquires | Số request đang chờ mượn kết nối |
| Acquire latency / timeout | Pool có quá nhỏ hoặc upstream giữ kết nối quá lâu không |
| Connection creation rate | Kết nối có bị churn hoặc liên tục bị đóng không |
| Connection validation failures | Tỷ lệ socket stale được phát hiện trước khi dùng |
| I/O errors theo loại | Reset, broken pipe, EOF, timeout hoặc lỗi TLS |
| Retry rate và request deadline exceeded | Retry có khuếch đại sự cố hoặc request kéo dài quá hạn không |

Log nên có connection ID nội bộ, peer IP/port, tuổi socket, thời điểm mượn/trả, request ID và lý do loại bỏ. Không ghi dữ liệu nhạy cảm hoặc payload bí mật chỉ để chẩn đoán.

## 12. Ví dụ chính sách pool

Giả sử một client gọi một upstream nội bộ thường xuyên. Một chính sách ban đầu có thể gồm:

| Tham số | Giá trị minh họa |
|---|---:|
| Max pool size mỗi instance | 30 |
| Min idle | 3 |
| Acquire timeout | 200 ms |
| Connect timeout | 500 ms |
| Validation timeout | 150 ms |
| Idle timeout | 4 phút |
| Max lifetime | 25 phút |
| Request deadline | 1,5 giây |

Các con số này chỉ minh họa cách phân biệt tham số, không phải khuyến nghị mặc định. Cần hiệu chỉnh bằng latency thực tế, giới hạn upstream, timeout của load balancer/NAT, số instance và tải đồng thời. Nếu có 10 instance, max pool size 30 có thể tạo tối đa 300 kết nối từ dịch vụ này.

Một quy tắc thời gian hữu ích là để idle timeout của pool ngắn hơn timeout idle của hạ tầng trung gian một khoảng an toàn, để pool chủ động đóng socket trước khi NAT/firewall âm thầm loại mapping. Max lifetime cũng nên nhỏ hơn giới hạn tuổi kết nối của upstream nếu upstream áp dụng giới hạn đó. Không đặt giá trị chỉ dựa trên phỏng đoán; xác minh bằng cấu hình hạ tầng hoặc quan sát packet.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Socket đang ESTABLISHED thì chắc chắn gửi request tiếp theo thành công. | Đường mạng có thể đã hỏng nhưng kernel chưa phát hiện; I/O tiếp theo mới lộ lỗi. |
| TCP keepalive kiểm tra server application khỏe. | Nó kiểm tra phản hồi TCP ở peer/path, không chứng minh logic ứng dụng hoặc dependency khỏe. |
| HTTP keep-alive và TCP SO_KEEPALIVE là một. | Một cơ chế tái sử dụng kết nối HTTP; cơ chế kia là probe TCP ở kernel. |
| Validate on borrow loại bỏ mọi stale connection. | Có race giữa lúc kiểm tra và lúc sử dụng; vẫn phải xử lý lỗi I/O. |
| Request lỗi sau khi gửi thì retry luôn an toàn. | Server có thể đã xử lý nhưng phản hồi bị mất; thao tác có tác dụng phụ cần idempotency. |
| Pool càng lớn thì throughput càng cao. | Pool quá lớn có thể quá tải server và tài nguyên; cần đo concurrency và latency. |
| Mỗi instance có max pool size 50 nghĩa server chỉ có 50 kết nối. | Tổng kết nối có thể bằng max pool size nhân số instance, cộng các client khác. |

## 14. Ghi nhớ

- Persistent connection giữ một TCP connection mở để tái sử dụng; connection pool quản lý nhiều kết nối cho các request mượn và trả lại.
- Tái sử dụng kết nối giúp chia sẻ chi phí TCP/TLS handshake, nhưng mỗi socket vẫn có trạng thái TCP riêng.
- Pool cần giới hạn max size, acquire timeout, idle timeout, max lifetime và chính sách validation phù hợp.
- Kết nối có thể hỏng do FIN, RST, mạng đứt im lặng, NAT/firewall timeout, server restart hoặc lỗi ứng dụng.
- TCP keepalive probe ở tầng kernel; application heartbeat kiểm tra theo giao thức; HTTP keep-alive là cơ chế persistent connection của HTTP.
- Không phép kiểm tra nào loại bỏ hoàn toàn race condition. Phải xử lý lỗi đọc/ghi ngay cả sau khi validation thành công.
- Khi stream đã mất đồng bộ hoặc socket bị lỗi, không trả nó về pool.
- Retry sau lỗi kết nối có thể lặp tác dụng phụ nếu server đã xử lý request. Dùng idempotency key và retry budget.
- Đo active/idle/pending connections, acquire latency, connection churn, validation failure và lỗi I/O để chẩn đoán.
- Tổng số kết nối từ nhiều instance phải nằm trong giới hạn mà upstream và hạ tầng mạng chịu được.

### Tự kiểm tra

1. Connection pool giảm chi phí nào khi một client gửi nhiều request đến cùng server?
2. Phân biệt persistent connection và connection pool. Một ứng dụng có thể dùng persistent connection mà không cần pool trong trường hợp nào?
3. Vì sao một socket ở trạng thái ESTABLISHED vẫn có thể là stale connection?
4. TCP keepalive khác application heartbeat và HTTP keep-alive như thế nào?
5. Vì sao validate on borrow không thể bảo đảm tuyệt đối request kế tiếp sẽ thành công?
6. Một request gửi lệnh tạo giao dịch rồi bị timeout. Vì sao không thể kết luận server chưa thực hiện giao dịch và cần cơ chế nào để retry an toàn?
7. Nếu 12 instance đều có max pool size 40, số kết nối tối đa từ dịch vụ có thể là bao nhiêu? Cần kiểm tra thêm giới hạn nào ở upstream?
8. Khi packet capture thấy server gửi FIN trong lúc socket nằm idle, pool nên xử lý kết nối đó thế nào trước lần borrow tiếp theo?
