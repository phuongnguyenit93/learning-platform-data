# Timeout kết nối, timeout thao tác và giới hạn thời gian toàn yêu cầu

## Mục tiêu học tập

Trong chương **Mạng** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Phân biệt timeout phân giải tên, timeout lấy connection, timeout kết nối, timeout TLS và timeout thao tác đọc/ghi.
2. Hiểu khác biệt giữa timeout cho một thao tác, timeout nhàn rỗi và deadline của toàn bộ yêu cầu.
3. Giải thích vì sao timeout ở một tầng không tự động dừng công việc ở các tầng khác.
4. Thiết kế deadline và ngân sách thời gian cho request đi qua nhiều dịch vụ.
5. Dùng đồng hồ monotonic để tính thời gian chờ và truyền deadline qua các bước xử lý.
6. Kết hợp timeout với cancellation, cleanup, retry, idempotency, backoff và circuit breaker.
7. Đo lường và chẩn đoán timeout mà không nhầm lẫn giữa lỗi DNS, transport, server, queue hay xử lý ứng dụng.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Tên gọi và semantics cụ thể của timeout khác nhau giữa thư viện mạng, runtime, hệ điều hành và giao thức. Luôn kiểm tra API đang dùng để biết timeout đo giai đoạn nào, có bao gồm DNS/TLS/queue không và khi hết hạn thì thao tác có được hủy hay chỉ ngừng chờ.

## 1. Vì sao kết nối và yêu cầu cần giới hạn thời gian?

Một ứng dụng mạng thường phải chờ nhiều thành phần:

- Resolver phân giải hostname.
- Connection pool cấp một kết nối có sẵn hoặc chờ tạo kết nối mới.
- TCP thực hiện quá trình thiết lập kết nối.
- TLS thực hiện handshake và xác thực peer.
- Client gửi dữ liệu và chờ phản hồi.
- Server xếp request vào queue, xử lý rồi truy cập database hoặc dịch vụ khác.
- Client nhận và giải mã response.

Nếu một bước không hoàn tất, công việc có thể giữ thread, task, socket, connection, buffer hoặc vị trí trong queue. Không có giới hạn thời gian, tài nguyên có thể bị giữ rất lâu và làm các request khác không còn khả năng tiến triển.

**Timeout** đặt giới hạn cho một khoảng chờ hoặc một thao tác. Nó giúp ứng dụng quyết định khi nào cần dừng chờ, báo lỗi, hủy công việc hoặc thử một đường khác.

Timeout quan trọng vì:

- Giới hạn thời gian tài nguyên bị chiếm bởi thao tác không phản hồi.
- Ngăn request tồn tại vô hạn trong hệ thống.
- Tạo điều kiện để retry hoặc fallback trong một ngân sách thời gian xác định.
- Giúp phát hiện dịch vụ phụ thuộc chậm hoặc không khả dụng.
- Hỗ trợ thực hiện SLA và giới hạn latency.

Tuy nhiên, timeout không làm mạng nhanh hơn và không tự chứng minh thao tác bên kia đã dừng. Nó là một quy tắc quản lý thời gian chờ ở phía áp dụng timeout.

## 2. Timeout không phải một khái niệm duy nhất

Một request có thể đi qua nhiều giai đoạn, mỗi giai đoạn có một loại timeout:

| Loại timeout | Giới hạn phần nào? | Ví dụ |
| --- | --- | --- |
| **DNS/name-resolution timeout** | Thời gian chờ phân giải hostname | Resolver không trả kết quả |
| **Connection-pool acquire timeout** | Thời gian chờ lấy connection từ pool | Tất cả connection đang được sử dụng |
| **Connect timeout** | Thời gian chờ thiết lập transport connection | TCP handshake không hoàn tất |
| **TLS handshake timeout** | Thời gian chờ thiết lập phiên TLS | Peer không hoàn tất handshake |
| **Write timeout** | Thời gian chờ thao tác gửi dữ liệu hoàn tất theo semantics API | Socket không thể nhận thêm dữ liệu |
| **Read timeout** | Thời gian chờ dữ liệu đọc được hoặc một lần đọc hoàn tất | Server không gửi thêm dữ liệu |
| **Idle timeout** | Thời gian kết nối hoặc stream không có hoạt động | Connection keep-alive không được sử dụng |
| **Operation timeout** | Thời gian tối đa cho một thao tác logic | Một truy vấn hoặc một lần gọi API |
| **Request timeout / deadline** | Thời gian tối đa cho toàn bộ request từ đầu tới cuối | Request phải hoàn tất trước hạn chót |

Các API có thể gộp hoặc tách những loại trên. Ví dụ, một thư viện HTTP có thể cung cấp một timeout cho toàn bộ request, trong khi thư viện khác cung cấp connect timeout, response timeout và read timeout riêng. Tên trường cấu hình không đủ để biết chính xác semantics.

### Sơ đồ các giai đoạn

~~~mermaid
flowchart TD
    A["Nhận request"] --> B["Queue / acquire connection"]
    B --> C["DNS resolution"]
    C --> D["TCP hoặc QUIC connect"]
    D --> E["TLS handshake nếu cần"]
    E --> F["Write request"]
    F --> G["Server queue và xử lý"]
    G --> H["Read response"]
    H --> I["Hoàn tất"]
    J["End-to-end deadline"] -. "giới hạn toàn bộ" .-> A
    J -.-> I
~~~

Deadline toàn yêu cầu bao trùm các giai đoạn mà ứng dụng đưa vào phạm vi đo. Nếu chỉ cấu hình connect timeout, request vẫn có thể chờ vô hạn ở bước đọc response hoặc ở một queue khác.

## 3. Connect timeout

**Connect timeout** giới hạn thời gian chờ một thao tác thiết lập kết nối tới endpoint từ xa. Với TCP, thao tác connect thường chờ quá trình bắt tay TCP hoàn tất hoặc thất bại.

Connect timeout có thể xảy ra khi:

- Địa chỉ đích không thể định tuyến tới.
- Firewall âm thầm drop gói tin.
- Server không phản hồi SYN.
- Mạng bị mất gói hoặc quá tải.
- Server backlog hoặc tài nguyên kết nối bị quá tải.
- Client đang thử một địa chỉ IP không hoạt động.

Nếu cổng đích từ chối kết nối rõ ràng, client có thể nhận lỗi connection refused trước khi hết timeout. Nếu gói tin bị drop mà không có phản hồi, thao tác có thể chờ đến khi timeout.

### Connect timeout không nhất thiết bao gồm DNS

Thông thường, ứng dụng cần phân giải hostname trước khi có địa chỉ để connect. Một số API có timeout bao trùm cả resolver; một số API chỉ bắt đầu tính connect timeout sau khi đã có địa chỉ IP.

Vì vậy, một lời gọi “connect tới hostname” có thể mất thời gian ở:

1. DNS resolution.
2. Thử một hoặc nhiều địa chỉ IP.
3. Thiết lập transport connection.

Phải xem tài liệu API để biết connect timeout có tính cả DNS hay không. Nếu resolver có thể block riêng, cần có giới hạn cho bước đó hoặc deadline bao trùm.

### Nhiều địa chỉ và Happy Eyeballs

Hostname có thể trả về nhiều địa chỉ IPv4/IPv6. Client có thể thử lần lượt hoặc khởi tạo các lần thử có độ trễ theo chính sách Happy Eyeballs. Nếu mỗi địa chỉ có timeout độc lập dài, tổng thời gian thiết lập có thể vượt xa dự kiến.

Một deadline chung nên bao trùm tất cả lần thử. Khi một kết nối thành công, các lần thử còn lại cần được hủy hoặc đóng theo đúng API.

## 4. TLS handshake timeout

Sau khi TCP kết nối thành công, HTTPS truyền thống còn cần TLS handshake. Bước này có thể bao gồm:

- Trao đổi thông điệp handshake.
- Thỏa thuận phiên bản và bộ mật mã.
- Xác thực chứng thư và tên máy chủ.
- Trao đổi khóa và thiết lập khóa phiên.
- Các bước xác thực bổ sung nếu giao thức yêu cầu.

Nếu peer chậm, không gửi đủ dữ liệu hoặc quá trình xác thực bị treo, kết nối TCP đã tồn tại nhưng ứng dụng vẫn chưa thể gửi request an toàn ở tầng HTTP.

Do đó:

- Connect timeout thành công không có nghĩa TLS đã hoàn tất.
- TLS handshake timeout khác read timeout cho response HTTP.
- Timeout không thay thế việc kiểm tra certificate, hostname và trust chain.
- Với QUIC, quá trình thiết lập transport và TLS được tích hợp theo semantics QUIC; không nên giả định có một TCP connect trước.

Một số thư viện gộp connect và TLS handshake vào một timeout thiết lập kết nối; số khác tách riêng. Cần hiểu ranh giới cụ thể.

## 5. Read timeout và idle timeout

**Read timeout** thường giới hạn thời gian một thao tác đọc chờ dữ liệu. Nhưng cách tính khác nhau:

- Có API đo thời gian chờ cho từng lần đọc.
- Có API đo khoảng thời gian không nhận được byte nào.
- Có API đo thời gian chờ tới byte đầu tiên hoặc tới response headers.
- Một số client dùng response timeout cho một mốc cụ thể trong quá trình nhận response.

Đặc biệt, read timeout kiểu inactivity có thể được đặt lại mỗi khi nhận thêm dữ liệu. Nếu server gửi một byte định kỳ trước khi hết hạn, thao tác đọc có thể kéo dài rất lâu.

**Idle timeout** thường giới hạn khoảng thời gian không có hoạt động trên connection, stream hoặc session. Nó thường được dùng để thu hồi kết nối nhàn rỗi trong pool hoặc đóng session không còn được sử dụng.

| Khái niệm | Ví dụ |
| --- | --- |
| Read timeout | Chờ dữ liệu tiếp theo tối đa một khoảng thời gian |
| First-byte/response timeout | Chờ byte đầu tiên hoặc response headers |
| Idle timeout | Đóng connection nếu không có hoạt động trong một khoảng thời gian |
| Total response deadline | Giới hạn toàn bộ thời gian nhận response, kể cả khi dữ liệu vẫn nhỏ giọt |

Không dùng idle timeout thay cho total deadline khi cần giới hạn thời gian hoàn tất response. Hai mục tiêu này khác nhau.

## 6. Write timeout và ý nghĩa của “gửi thành công”

**Write timeout** giới hạn thời gian thao tác ghi dữ liệu chờ được chấp nhận hoặc hoàn tất theo hợp đồng của API.

Với socket, một thao tác write thành công thường chỉ có nghĩa dữ liệu đã được chấp nhận vào buffer của hệ thống hoặc được xử lý theo semantics của API. Nó không tự chứng minh:

- Dữ liệu đã tới máy đích.
- Ứng dụng bên kia đã đọc dữ liệu.
- Server đã xử lý request.
- Giao dịch đã được commit.

TCP ACK xác nhận dữ liệu ở tầng TCP đã được peer TCP nhận theo giao thức, nhưng không đồng nghĩa ứng dụng phía peer đã xử lý xong nghiệp vụ.

### Partial write

Một lần write có thể chỉ chấp nhận một phần dữ liệu. Client cần tiếp tục phần còn lại, chờ socket writable hoặc xử lý trạng thái would-block theo API.

Nếu timeout xảy ra sau khi một phần dữ liệu đã được gửi, client phải biết số byte đã được chấp nhận và trạng thái thao tác. Không thể luôn gửi lại toàn bộ buffer như thể chưa có gì xảy ra.

### Write timeout không phải server processing timeout

Nếu server nhận đủ request nhưng xử lý lâu, client thường sẽ thấy read/response timeout hoặc request deadline hết hạn, không phải write timeout. Phân biệt đúng loại timeout giúp xác định nút thắt nằm ở truyền dữ liệu hay xử lý phía server.

## 7. Operation timeout và request deadline

**Operation timeout** giới hạn một thao tác logic cụ thể, ví dụ:

- Một truy vấn database.
- Một lần gọi API.
- Một thao tác đọc tệp.
- Một bước upload.
- Một lần chờ connection pool.

**Request timeout hoặc end-to-end deadline** giới hạn toàn bộ thời gian từ lúc request được nhận hoặc bắt đầu cho tới khi hoàn tất hoặc bị hủy.

Ví dụ, một request có deadline 2 giây:

~~~text
Queue wait:             100 ms
DNS + connect + TLS:    300 ms
Gửi request:             20 ms
Server processing:     1100 ms
Nhận response:          200 ms
Tổng:                  1720 ms
Thời gian còn lại:      280 ms
~~~

Nếu mỗi bước được cấp timeout 2 giây riêng, tổng thời gian có thể dài hơn nhiều so với 2 giây. Deadline toàn yêu cầu tránh tình trạng mỗi tầng tiêu hết một ngân sách độc lập.

### Timeout không nhất thiết bắt đầu tại cùng một mốc

Một API có thể bắt đầu tính timeout khi gọi hàm; API khác chỉ tính sau khi lấy connection hoặc sau khi gửi request. Nếu queue wait không nằm trong timeout, request có thể đã chờ lâu trước khi timeout của thao tác mạng bắt đầu.

Hãy xác định rõ mốc bắt đầu:

- Khi ứng dụng nhận request?
- Khi request vào queue?
- Khi bắt đầu xử lý?
- Khi lấy connection?
- Khi gửi byte đầu tiên?

Đối với SLA end-to-end, thời gian queue thường cũng phải được tính vào deadline.

## 8. Deadline và timeout budget

Một **deadline** là thời điểm tuyệt đối mà công việc phải hoàn tất hoặc dừng. **Timeout budget** là thời gian còn lại cho công việc tại một thời điểm.

Nếu deadline là D và thời điểm hiện tại là T, budget còn lại:

\[
B = \max(0, D - T)
\]

Mỗi bước nhận budget còn lại thay vì được cấp lại toàn bộ timeout ban đầu.

~~~mermaid
flowchart TD
    A["Deadline tổng D"] --> B["Queue / pool acquisition"]
    B --> C["DNS và connect"]
    C --> D["TLS và gửi request"]
    D --> E["Server / downstream"]
    E --> F["Nhận response"]
    F --> G["Hoàn tất trước D"]
    A -. "budget giảm theo thời gian" .-> G
~~~

Ví dụ, request có 1 giây còn lại khi gọi service B. Service B không nên tự cấp 1 giây cho từng bước DNS, connect, database và response; tất cả phải chia sẻ ngân sách còn lại.

### Phân bổ budget

Có thể chia budget theo:

- Thời gian tối đa cho từng giai đoạn.
- Phần dự phòng cho cleanup và trả response.
- Độ quan trọng và độ biến động của từng dependency.
- Deadline của request cấp trên.

Không nên chia đều một cách máy móc. DNS có thể thường nhanh nhưng đôi khi chậm; database có thể là bước tốn thời gian chính; cleanup cần đủ thời gian để đóng tài nguyên.

Nếu một bước có timeout riêng nhỏ hơn budget còn lại, timeout riêng đó vẫn có thể kết thúc bước trước deadline tổng. Deadline tổng là giới hạn trên; timeout từng bước là giới hạn chi tiết hơn.

## 9. Truyền deadline qua nhiều dịch vụ

Một request có thể đi qua gateway, service A, service B và database. Nếu mỗi dịch vụ bắt đầu lại một timeout đầy đủ, tổng thời gian cộng dồn có thể vượt deadline mà client mong muốn.

~~~mermaid
flowchart LR
    C["Client<br/>deadline D"] --> G["Gateway"]
    G --> A["Service A"]
    A --> B["Service B"]
    B --> DB["Database"]
~~~

Mỗi tầng nên:

1. Nhận deadline hoặc timeout budget từ caller.
2. Tính thời gian còn lại bằng đồng hồ phù hợp.
3. Trừ thời gian đã dùng cho queue và xử lý tại tầng hiện tại.
4. Truyền deadline/budget còn lại cho dependency tiếp theo.
5. Dừng hoặc hủy công việc khi deadline hết.
6. Dành thời gian cần thiết cho cleanup và ghi nhận kết quả.

### Truyền deadline hay truyền duration?

Hai cách có khác biệt:

- **Truyền absolute deadline:** các tầng cùng biết thời điểm hết hạn theo một clock domain phù hợp. Trong hệ phân tán, đồng hồ máy có thể lệch nhau, nên không thể tùy tiện so sánh monotonic timestamp giữa máy.
- **Truyền remaining duration:** caller gửi thời gian còn lại. Receiver bắt đầu đo bằng monotonic clock cục bộ và tiếp tục trừ thời gian xử lý của mình. Cần tính đến thời gian truyền thông điệp và cách cập nhật budget.

Một giao thức có thể truyền deadline theo thời gian tường minh hoặc duration; phải quy định semantics rõ để tránh cộng thêm ngân sách ở mỗi hop.

### Deadline propagation không thay thế cancellation

Biết deadline đã hết không có nghĩa downstream tự động dừng. Caller và callee cần giao thức cancellation hoặc timeout riêng để ngừng công việc, giải phóng tài nguyên và tránh tiếp tục xử lý vô ích.

## 10. Dùng monotonic clock để đo thời gian

Khi tính elapsed time, timeout và deadline nội bộ, nên dùng **monotonic clock** nếu nền tảng cung cấp.

Monotonic clock được thiết kế để thời gian không chạy ngược do chỉnh đồng hồ hệ thống. Nó phù hợp để đo khoảng thời gian:

~~~text
start = monotonic_now()
deadline = start + budget

khi cần kiểm tra:
    remaining = deadline - monotonic_now()
    nếu remaining <= 0:
        timeout
~~~

Đồng hồ thời gian thực (wall clock) có thể thay đổi do đồng bộ NTP, chỉnh tay, thay đổi múi giờ hoặc điều chỉnh hệ thống. Nếu dùng wall clock để đo timeout, một thay đổi đồng hồ có thể làm thời gian chờ dài hoặc ngắn bất thường.

### Monotonic clock trong hệ phân tán

Monotonic timestamp của máy A không thể mặc định so sánh trực tiếp với monotonic timestamp của máy B. Mỗi máy có clock domain riêng. Khi truyền qua mạng, dùng deadline protocol có quy tắc rõ hoặc truyền duration còn lại và tính lại theo clock cục bộ.

## 11. Timeout, cancellation và cleanup

Timeout và cancellation liên quan nhưng không đồng nhất:

- **Timeout:** điều kiện thời gian đã hết.
- **Cancellation:** yêu cầu công việc dừng hoặc không tiếp tục.
- **Cleanup:** giải phóng socket, buffer, connection, lock, temporary file hoặc trạng thái đã cấp.

Khi timeout xảy ra, ứng dụng thường cần:

1. Đánh dấu request hết hạn.
2. Ngừng khởi tạo bước mới.
3. Gửi cancellation tới task hoặc dependency nếu API hỗ trợ.
4. Đóng hoặc hủy socket theo hợp đồng.
5. Trả connection về pool chỉ khi trạng thái của nó an toàn; connection lỗi có thể phải loại bỏ.
6. Giải phóng buffer sau khi không còn thao tác I/O sử dụng.
7. Rollback hoặc đánh dấu kết quả chưa xác định nếu có transaction.
8. Ghi nhận timeout ở đúng giai đoạn.

### Timeout không đảm bảo công việc bên kia đã dừng

Client có thể hết hạn và đóng socket trong khi server đã nhận đủ request và vẫn đang xử lý. Server có thể tiếp tục ghi dữ liệu, commit transaction hoặc gọi downstream nếu không có cơ chế hủy riêng.

Vì vậy:

- Client timeout không tự rollback side effect trên server.
- Đóng kết nối không luôn dừng công việc đang chạy phía server.
- Cancellation có thể chỉ là best-effort.
- Cần deadline và cancellation propagation ở từng tầng nếu muốn giới hạn tài nguyên end-to-end.

## 12. Kết quả không xác định khi timeout

Timeout thường tạo ra một tình huống **ambiguous outcome**: caller không biết thao tác đã được thực hiện ở phía server hay chưa.

Ví dụ:

1. Client gửi yêu cầu tạo đơn hàng.
2. Server nhận request và commit giao dịch.
3. Response bị mất hoặc đến sau deadline.
4. Client hết timeout và chỉ thấy lỗi.

Client không thể suy ra rằng đơn hàng chưa được tạo. Nếu retry mù quáng, có thể tạo đơn hàng thứ hai.

### Idempotency

Một thao tác **idempotent** có thể được lặp lại mà không làm thay đổi kết quả nghiệp vụ ngoài lần thực hiện đầu tiên theo hợp đồng của nó.

Để retry an toàn với thao tác có side effect, hệ thống có thể dùng:

- Idempotency key duy nhất cho một ý định nghiệp vụ.
- Request ID được server ghi nhận và chống xử lý trùng.
- Transaction hoặc unique constraint bảo vệ tính duy nhất.
- Truy vấn trạng thái trước khi gửi lại nếu kết quả lần đầu không rõ.
- Thiết kế API để thao tác lặp có cùng kết quả.

Không phải mọi thao tác đều idempotent. Tạo mới, trừ tiền, gửi thông báo hoặc phát lệnh thiết bị có thể tạo side effect lặp nếu không có cơ chế bảo vệ.

## 13. Retry sau timeout

Retry có thể giúp vượt qua lỗi tạm thời, nhưng cũng có thể làm hệ thống quá tải hơn.

Trước khi retry, cần hỏi:

- Lỗi có khả năng tạm thời không?
- Thao tác có thể retry an toàn không?
- Request còn đủ deadline không?
- Server có thể đã thực hiện side effect chưa?
- Retry có làm tăng tải lên dependency đang quá tải không?
- Có retry ở nhiều tầng cùng lúc không?

### Exponential backoff và jitter

Một chính sách thường gặp tăng dần thời gian chờ giữa các lần retry:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Sau đó thêm jitter để các client không đồng loạt retry cùng thời điểm:

~~~text
delay = min(max_delay, base_delay * 2^attempt)
wait = random_between(0, delay)
~~~

Đây là mã giả minh họa; công thức jitter cụ thể có thể khác.

### Retry phải nằm trong deadline tổng

Nếu request còn 150 ms nhưng backoff dự kiến 500 ms, không nên bắt đầu lần retry mới rồi vượt deadline. Cần kiểm tra budget còn lại trước khi chờ và trước khi gửi lại.

Retry policy nên có:

- Số lần retry tối đa.
- Deadline tổng.
- Backoff và jitter.
- Phân loại lỗi có thể retry.
- Idempotency hoặc cách xử lý ambiguous outcome.
- Retry budget để giới hạn tổng tải phát sinh.

### Tránh retry storm

Nếu nhiều client cùng timeout rồi retry ngay, tải lên dịch vụ đã chậm sẽ tăng thêm. Điều này có thể tạo vòng phản hồi xấu: quá tải → timeout → retry → quá tải nặng hơn.

Backoff, jitter, circuit breaker, rate limit và load shedding có thể giúp giảm khuếch đại tải.

## 14. Circuit breaker và bulkhead

**Circuit breaker** theo dõi lỗi hoặc timeout tới dependency. Khi tỷ lệ lỗi vượt ngưỡng, nó tạm ngừng gửi request mới tới dependency trong một khoảng thời gian, sau đó thử lại có kiểm soát.

Các trạng thái thường dùng:

- **Closed:** cho request đi qua và ghi nhận kết quả.
- **Open:** từ chối nhanh hoặc fallback thay vì tiếp tục gọi dependency đang lỗi.
- **Half-open:** cho một số request thử nghiệm để xác định dependency đã phục hồi chưa.

Circuit breaker giảm việc chờ vô ích và bảo vệ tài nguyên caller. Nó không thay thế timeout cho từng request; một request đã được gửi vẫn cần deadline.

**Bulkhead** giới hạn tài nguyên dành cho từng dependency hoặc nhóm công việc. Ví dụ, database A và service B có pool/queue riêng để sự cố ở một dependency không chiếm hết worker của toàn ứng dụng.

Timeout, retry, circuit breaker và bulkhead nên được thiết kế cùng nhau:

| Cơ chế | Câu hỏi nó giải quyết |
| --- | --- |
| Timeout/deadline | Chờ tối đa bao lâu? |
| Cancellation | Làm sao yêu cầu công việc dừng? |
| Retry | Có nên thử lại khi lỗi tạm thời? |
| Idempotency | Thử lại có gây side effect trùng không? |
| Circuit breaker | Khi dependency liên tục lỗi, có nên tạm ngừng gọi? |
| Bulkhead | Một dependency có thể chiếm tối đa bao nhiêu tài nguyên? |
| Backpressure/rate limit | Tốc độ gửi công việc cần bị giới hạn thế nào? |

## 15. Timeout của TCP, keepalive và timeout của ứng dụng

Không nên nhầm timeout ứng dụng với các bộ đếm thời gian của TCP hoặc hệ điều hành:

- **TCP retransmission timeout (RTO):** điều khiển thời điểm TCP truyền lại segment chưa được xác nhận theo thuật toán của TCP.
- **TCP keepalive:** cơ chế kiểm tra một kết nối TCP có thể đã mất peer hay không sau khoảng thời gian nhàn rỗi và theo chính sách cấu hình.
- **Application read/write timeout:** giới hạn thao tác đọc/ghi theo semantics của API.
- **HTTP idle/keep-alive timeout:** quản lý thời gian connection hoặc session nhàn rỗi ở tầng HTTP/client/server.
- **Request deadline:** giới hạn toàn bộ công việc ở tầng ứng dụng.

TCP keepalive không phải deadline cho request. Một connection có thể còn sống nhưng server không xử lý request; ngược lại, một request có thể hết deadline trong khi TCP connection vẫn hoạt động bình thường.

RTO cũng không phải thời gian tối đa toàn bộ kết nối. TCP có thể tiếp tục retransmit trong khi ứng dụng đã quyết định timeout và đóng socket.

## 16. Timeout trong connection pool

Ứng dụng dùng connection pool có thể phải chờ trước khi bắt đầu connect hoặc gửi request.

Các khoảng thời gian riêng:

1. Chờ một connection rảnh trong pool.
2. Tạo connection mới nếu pool cho phép.
3. DNS/connect/TLS.
4. Gửi request và nhận response.
5. Trả connection về pool hoặc loại bỏ connection lỗi.

Nếu chỉ có connect timeout và read timeout mà không có **pool-acquire timeout**, request có thể chờ vô hạn trong queue của pool.

Pool nên có:

- Giới hạn số connection.
- Timeout chờ acquire.
- Deadline tổng cho request.
- Chính sách validate hoặc loại bỏ connection hỏng.
- Giới hạn thời gian connection nhàn rỗi và tuổi tối đa nếu cần.
- Metric về pool utilization, pending acquire và acquire latency.

Khi request hết deadline trong lúc chờ pool, nó cần được loại khỏi queue hoặc đánh dấu cancellation để không chiếm slot sau đó.

## 17. Timeout trong streaming và kết nối dài hạn

Không phải mọi kết nối đều là request-response ngắn:

- WebSocket.
- Server-sent events.
- Streaming response.
- Video/audio stream.
- Message consumer.
- Kết nối thiết bị hoặc telemetry lâu dài.

Với kết nối dài hạn, một total request timeout ngắn có thể không phù hợp. Thay vào đó, hệ thống có thể cần:

- Connect/handshake timeout cho giai đoạn thiết lập.
- Idle timeout nếu không có dữ liệu hoặc heartbeat.
- Per-message timeout hoặc processing deadline.
- Maximum session lifetime nếu chính sách yêu cầu.
- Cancellation và reconnect policy.

Một stream có thể gửi dữ liệu nhỏ giọt liên tục để không vi phạm inactivity timeout nhưng vẫn không đạt tốc độ xử lý mong muốn. Nếu cần giới hạn tổng thời gian hoặc tốc độ tối thiểu, phải có deadline hoặc throughput policy riêng.

## 18. Chọn timeout như thế nào?

Không nên chọn timeout chỉ bằng một con số phổ biến trên Internet. Cần dựa vào:

- SLA và yêu cầu latency của người dùng.
- Phân bố latency thực tế của dependency.
- Số hop và thời gian xử lý ở mỗi tầng.
- Thời gian queue, pool acquisition và cleanup.
- Khả năng retry và tính idempotent.
- Deadline của caller.
- Mức độ biến động tải và hành vi khi quá tải.

### Timeout quá ngắn

- Request hợp lệ bị hủy trước khi server kịp xử lý.
- Retry tăng và khuếch đại tải.
- Connection bị đóng sớm, làm mất cơ hội nhận response.
- Tạo nhiều lỗi giả trong giai đoạn tải cao hoặc GC pause.

### Timeout quá dài

- Thread, task, socket và connection bị giữ lâu.
- Queue tích lũy và latency tăng.
- Hệ thống phát hiện dependency lỗi chậm.
- Nhiều request cũ tiếp tục tiêu thụ tài nguyên dù caller không còn chờ.

### Một cách phân bổ

Với request deadline D, hãy ước lượng:

| Giai đoạn | Câu hỏi khi phân bổ |
| --- | --- |
| Queue/acquire | Request có thể chờ pool hoặc worker tối đa bao lâu? |
| DNS/connect/TLS | Cần bao nhiêu thời gian để tìm và thiết lập endpoint? |
| Write | Payload có thể mất bao lâu để được gửi? |
| Server processing | Dependency cần ngân sách bao nhiêu? |
| Read/response | Cần thời gian nhận và giải mã response bao lâu? |
| Cleanup | Cần bao nhiêu thời gian để hủy, đóng và trả tài nguyên? |

Đây là ngân sách, không phải cam kết mỗi bước được dùng hết thời gian được phân bổ. Nếu bước trước nhanh, budget còn lại có thể được dùng cho bước sau trong giới hạn deadline tổng.

## 19. Đo lường và chẩn đoán timeout

Ghi nhận một metric chung tên “request timeout” thường chưa đủ để tìm nguyên nhân. Nên phân loại theo giai đoạn.

| Metric | Ý nghĩa |
| --- | --- |
| **DNS latency / timeout count** | Thời gian và số lỗi phân giải tên |
| **Pool acquire latency / timeout** | Thời gian chờ connection |
| **Connect latency / timeout** | Thời gian thiết lập transport |
| **TLS handshake latency / failure** | Thời gian và lỗi handshake |
| **Write duration / partial write** | Thời gian gửi và số lần ghi một phần |
| **Time to first byte (TTFB)** | Thời gian từ mốc request được gửi/nhận theo định nghĩa metric tới byte đầu tiên |
| **Read idle timeout** | Số lần không có dữ liệu trong khoảng quy định |
| **Total request duration** | Thời gian end-to-end |
| **Deadline remaining at each hop** | Ngân sách còn lại khi request tới từng tầng |
| **Cancellation completion time** | Thời gian từ yêu cầu cancel tới khi công việc dừng/cleanup |
| **Retry count and retry budget** | Số lần thử lại và tải phát sinh |
| **Connection pool utilization** | Mức sử dụng và số waiter của pool |

### Log cần có gì?

- Request/correlation ID.
- Hostname và endpoint đã chọn, tránh ghi dữ liệu nhạy cảm.
- Giai đoạn timeout.
- Timeout cấu hình và deadline còn lại.
- Thời gian đã dùng ở các giai đoạn.
- Số lần retry và loại lỗi.
- Trạng thái cancellation/cleanup.
- Dependency hoặc pool liên quan.

### Trình tự chẩn đoán

1. Xác định timeout xảy ra ở DNS, pool, connect, TLS, write, read hay deadline tổng.
2. Kiểm tra request đã chờ trong queue bao lâu trước khi bắt đầu thao tác.
3. Đối chiếu địa chỉ IP, route, port và transport đã chọn.
4. Xem server có nhận request không và có bắt đầu xử lý không.
5. Kiểm tra queue, CPU, connection pool và dependency downstream.
6. Xác định client timeout có gửi cancellation và server có nhận được không.
7. Kiểm tra retry có tạo thêm tải hoặc side effect trùng không.
8. So sánh p50/p95/p99, timeout rate và throughput theo thời gian.

Nếu connect nhanh nhưng TTFB dài, vấn đề có thể ở server queue hoặc xử lý. Nếu pool acquire chậm nhưng connect latency thấp, vấn đề có thể là pool quá nhỏ hoặc connection bị giữ quá lâu.

## 20. Ví dụ thực tế

### Ví dụ A — API gọi database

Một request có deadline 1,5 giây. Nó chờ pool 100 ms, gửi truy vấn mất 50 ms và chờ database 900 ms. Khi nhận kết quả còn khoảng 450 ms cho xử lý và response.

Nếu database query timeout được đặt thành 1,5 giây độc lập, nó có thể chạy quá deadline của request. Query cần nhận budget còn lại, và khi request hết hạn, client nên hủy query nếu driver/database hỗ trợ.

### Ví dụ B — DNS thành công nhưng connect timeout

Hostname phân giải thành IP hợp lệ, nhưng firewall drop gói TCP. DNS latency thấp, còn connect timeout cao. Tăng DNS timeout không giúp; cần kiểm tra route, firewall, listener và network path.

### Ví dụ C — Connect thành công nhưng read timeout

TCP và TLS đều hoàn tất. Client gửi request, server nhận nhưng xử lý database lâu nên chưa gửi response. Connect timeout không liên quan; cần xem read/response timeout, server processing và downstream latency.

### Ví dụ D — Client timeout nhưng giao dịch đã commit

Client gửi lệnh tạo giao dịch. Server commit thành công nhưng response bị mất. Client timeout rồi retry. Nếu API không có idempotency key hoặc cơ chế tra cứu trạng thái, giao dịch có thể bị tạo trùng.

### Ví dụ E — Streaming gửi dữ liệu nhỏ giọt

Server gửi một phần dữ liệu mỗi vài giây. Read inactivity timeout không hết hạn vì luôn có byte mới; nhưng toàn bộ stream kéo dài quá lâu. Nếu yêu cầu giới hạn tổng thời gian, cần total deadline hoặc maximum session duration.

## 21. Nguyên tắc thực hành

1. **Phân biệt từng loại timeout:** DNS, pool, connect, TLS, read, write, idle, operation và request deadline.
2. **Xác định mốc bắt đầu:** timeout có tính queue wait và DNS hay không?
3. **Có deadline end-to-end:** không để mỗi tầng tự cấp lại toàn bộ ngân sách.
4. **Dùng monotonic clock:** đo elapsed time và deadline nội bộ.
5. **Truyền budget còn lại:** downstream phải biết thời gian còn lại của request.
6. **Kết hợp cancellation và cleanup:** timeout phải dẫn tới xử lý tài nguyên rõ ràng.
7. **Không giả định server đã dừng:** client timeout có thể xảy ra sau khi server đã thực hiện side effect.
8. **Retry có điều kiện:** chỉ retry lỗi phù hợp, trong deadline và với idempotency khi cần.
9. **Dùng backoff/jitter và retry budget:** tránh retry storm.
10. **Bảo vệ dependency:** dùng circuit breaker, bulkhead, rate limit và queue có giới hạn khi phù hợp.
11. **Phân biệt keepalive với request deadline:** connection còn sống không có nghĩa request sẽ hoàn tất.
12. **Đo theo giai đoạn:** ghi nhận pool, DNS, connect, TLS, TTFB, read và total latency.

## 22. Bài tập tự kiểm tra

**Câu 1.** Connect timeout có nhất thiết bao gồm DNS resolution không?

**Gợi ý trả lời:** Không. Tùy API; một số timeout chỉ bắt đầu sau khi đã có IP, trong khi API khác bao gồm cả resolver. Cần kiểm tra semantics.

**Câu 2.** Connect thành công có nghĩa request HTTPS đã sẵn sàng gửi không?

**Gợi ý trả lời:** Chưa chắc. TLS handshake và xác thực peer có thể vẫn chưa hoàn tất.

**Câu 3.** Read timeout kiểu inactivity có thể không hết hạn trong trường hợp nào?

**Gợi ý trả lời:** Khi server gửi dữ liệu nhỏ giọt thường xuyên hơn khoảng timeout, dù tổng thời gian response rất dài.

**Câu 4.** Vì sao timeout từng bước đều là 2 giây không bảo đảm request hoàn tất trong 2 giây?

**Gợi ý trả lời:** Mỗi bước có thể tiêu hết 2 giây riêng; tổng thời gian cộng dồn vượt deadline. Cần một deadline chung và budget còn lại.

**Câu 5.** Vì sao nên dùng monotonic clock để đo timeout?

**Gợi ý trả lời:** Wall clock có thể bị chỉnh hoặc đồng bộ làm nhảy thời gian; monotonic clock phù hợp đo elapsed time.

**Câu 6.** Client timeout có chứng minh server chưa commit giao dịch không?

**Gợi ý trả lời:** Không. Server có thể đã commit nhưng response bị mất hoặc đến muộn; kết quả là ambiguous outcome.

**Câu 7.** Khi nào retry có thể tạo side effect trùng?

**Gợi ý trả lời:** Khi lần đầu đã được server thực hiện nhưng caller không nhận response rồi gửi lại một thao tác không idempotent.

**Câu 8.** TCP keepalive có thay thế request deadline không?

**Gợi ý trả lời:** Không. Keepalive kiểm tra tình trạng peer/kết nối theo chính sách TCP; request deadline giới hạn thời gian hoàn tất công việc ứng dụng.

**Câu 9.** Nếu pool acquire timeout tăng nhưng connect latency vẫn thấp, nên điều tra điều gì?

**Gợi ý trả lời:** Số connection, connection bị giữ lâu, request đang chờ pool, giới hạn concurrency và việc connection có được trả về đúng lúc không.

## 23. Ghi nhớ

Timeout có thể áp dụng cho DNS, chờ connection pool, connect, TLS, read, write, idle hoặc một thao tác logic. **Deadline toàn yêu cầu** giới hạn tổng thời gian từ mốc bắt đầu tới khi hoàn tất; các bước con phải dùng ngân sách còn lại thay vì tự cấp lại timeout đầy đủ. Dùng monotonic clock để đo thời gian nội bộ và truyền deadline/budget qua các tầng theo một giao thức rõ ràng.

Timeout chỉ cho biết phía áp dụng đã hết thời gian chờ; nó không chứng minh server đã dừng hoặc side effect chưa xảy ra. Cần kết hợp cancellation, cleanup, idempotency và retry có giới hạn. Khi chẩn đoán, hãy xác định chính xác giai đoạn timeout, thời gian queue, trạng thái dependency và deadline còn lại thay vì gom mọi lỗi thành một nhãn “network timeout”.
