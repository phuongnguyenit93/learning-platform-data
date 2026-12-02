# Giới hạn thời gian chờ, số lần thử và tốc độ gọi lại của ứng dụng

Trong module DEVOPS_ORCHESTRATION_FUNDAMENTALS, một ứng dụng trên Kubernetes thường gọi nhiều dependency như database, cache, message broker, service nội bộ hoặc API bên ngoài. Một dependency chậm hoặc mất kết nối có thể giữ request và connection quá lâu, làm cạn thread, worker, connection pool và khiến lỗi lan sang các thành phần khác.

Ba cơ chế cần phối hợp là timeout, retry và rate limit. Timeout giới hạn thời gian chờ một thao tác; retry quyết định có thử lại khi thất bại hay không; rate limit giới hạn tốc độ gửi request để bảo vệ dependency và caller. Nếu cấu hình thiếu hoặc không nhất quán, retry có thể khuếch đại tải, tạo retry storm và làm hệ thống vốn chỉ suy giảm trở thành mất khả năng phục vụ.

## 1. Ba cơ chế giải quyết ba vấn đề khác nhau

- **Timeout:** giới hạn thời gian ứng dụng sẵn sàng chờ một thao tác hoặc toàn bộ request. Khi hết hạn, caller ngừng chờ và xử lý lỗi hoặc hủy công việc nếu giao thức hỗ trợ.
- **Retry:** thử lại một thao tác thất bại khi lỗi có khả năng tạm thời và thao tác có thể chạy lại an toàn.
- **Rate limit:** giới hạn số request hoặc đơn vị công việc được phép gửi trong một khoảng thời gian, thường theo client, tenant, API, dependency hoặc toàn hệ thống.

| Cơ chế | Câu hỏi chính | Thiếu cơ chế sẽ dẫn tới |
|---|---|---|
| Timeout | Chờ tối đa bao lâu? | Request treo, giữ tài nguyên và làm tăng latency |
| Retry | Lỗi nào được thử lại, tối đa bao nhiêu lần? | Lỗi tạm thời làm mất request hoặc retry vô hạn gây tải tăng |
| Rate limit | Gọi nhanh tới mức nào? | Dependency bị quá tải và các caller tranh nhau capacity |

Không cơ chế nào thay thế hai cơ chế còn lại. Timeout không giảm tốc độ gọi; retry không bảo đảm dependency phục hồi; rate limit không tự giải quyết một request đang treo.

## 2. Phân biệt các loại timeout

Một request gọi dependency thường đi qua nhiều giai đoạn. Cần chọn timeout phù hợp cho từng giai đoạn và cho toàn bộ thao tác:

| Timeout | Phạm vi | Mục đích |
|---|---|---|
| DNS timeout | Phân giải tên miền | Giới hạn thời gian tìm địa chỉ dịch vụ |
| Connect timeout | Thiết lập TCP connection | Tránh chờ vô hạn khi không thể kết nối |
| TLS handshake timeout | Bắt tay TLS | Giới hạn thời gian thiết lập kênh mã hóa |
| Request/write timeout | Gửi request hoặc dữ liệu | Phát hiện kết nối ghi bị chậm hoặc tắc |
| Response/read timeout | Chờ byte hoặc response | Giới hạn thời gian chờ dữ liệu trả về |
| Idle timeout | Khoảng thời gian không có hoạt động | Đóng kết nối hoặc stream không còn tiến triển |
| Pool acquisition timeout | Chờ lấy connection từ pool | Tránh chờ vô hạn khi pool cạn |
| Overall deadline | Toàn bộ thao tác end-to-end | Giới hạn tổng thời gian từ đầu tới kết quả |

Một số HTTP client định nghĩa read timeout là thời gian tối đa chờ mỗi lần đọc dữ liệu, không phải tổng thời gian tải toàn bộ response. Một response streaming có thể kéo dài lâu nếu mỗi chunk vẫn đến trước read timeout. Vì vậy, nếu cần giới hạn tổng thời gian, phải cấu hình thêm overall deadline.

Timeout phải được đặt ở từng client/library theo đúng semantics của nó. Tên trường giống nhau giữa các thư viện không bảo đảm hành vi giống nhau; cần đọc tài liệu và kiểm thử.

## 3. Deadline end-to-end và ngân sách cho dependency

Một request người dùng có thể gọi nhiều dependency tuần tự hoặc song song. Nếu mỗi dependency tự dùng timeout dài mà không xét deadline tổng, thời gian xử lý có thể vượt mục tiêu của API.

Ví dụ, API có deadline 2 giây và cần gọi hai dependency tuần tự. Nếu mỗi dependency có timeout 2 giây, tổng thời gian có thể vượt 4 giây, chưa tính xử lý nội bộ và trả response. Cần chia ngân sách thời gian:

\[
T_{\text{total}} =
T_{\text{internal}} +
T_{\text{dependency A}} +
T_{\text{dependency B}} +
T_{\text{response}}
\]

Nếu API có deadline tổng là 2.000 ms, có thể dành 200 ms cho xử lý nội bộ và response, 700 ms cho dependency A, 700 ms cho dependency B, còn 400 ms làm headroom. Đây chỉ là ví dụ phân bổ; ngân sách thực tế dựa trên latency percentile và yêu cầu nghiệp vụ.

Khi một dependency cần retry, mỗi lần thử và khoảng backoff đều tiêu thụ cùng deadline tổng. Không được cấp lại toàn bộ timeout cho mỗi lần thử nếu điều đó khiến request vượt deadline của caller.

~~~~mermaid
flowchart LR
    A[Request vào API] --> B[Deadline tổng bắt đầu]
    B --> C[Dependency A]
    C --> D[Dependency B]
    D --> E[Xử lý và response]
    B -. giới hạn toàn bộ .-> E
    C --> F[Timeout hoặc retry trong ngân sách còn lại]
    F --> D
~~~~

## 4. Propagate deadline giữa các service

Nếu Service A gọi Service B rồi B gọi Service C, mỗi service nên biết thời gian còn lại của request. Nếu B không biết deadline của A, B có thể tiếp tục xử lý sau khi A đã trả timeout cho người dùng, gây tốn tài nguyên cho công việc không còn giá trị.

Thiết kế nên:

- Truyền deadline hoặc timeout còn lại qua protocol/metadata được thống nhất.
- Khi nhận request, tính thời gian còn lại bằng đồng hồ monotonic trong process.
- Trừ thời gian xử lý nội bộ và thời gian dự phòng trước khi gọi dependency tiếp theo.
- Không đặt deadline con dài hơn deadline cha.
- Hủy request downstream khi caller đã timeout nếu thư viện và protocol hỗ trợ cancellation.
- Kiểm tra cancellation trong các bước xử lý dài, query và vòng lặp batch.

Không nên truyền một timestamp đồng hồ máy tuyệt đối mà không xử lý sai lệch clock. Có thể truyền deadline theo protocol có semantics rõ hoặc truyền timeout còn lại, rồi dùng monotonic clock để đo thời gian trong từng process.

## 5. Chọn timeout từ số liệu thay vì đoán

Timeout quá ngắn làm request bình thường bị hủy khi có jitter; timeout quá dài giữ tài nguyên trong lúc dependency đã không thể đáp ứng. Hãy dùng số liệu latency thực tế:

- p50 cho biết hành vi phổ biến.
- p95/p99 thể hiện phần request chậm mà người dùng vẫn có thể gặp.
- Timeout nên cao hơn latency bình thường ở percentile mục tiêu, có headroom cho biến động có thể chấp nhận.
- Đối chiếu timeout với SLO end-to-end, không chỉ latency riêng dependency.
- Theo dõi timeout rate và phân biệt connect timeout, pool timeout, read timeout và overall deadline.

Ví dụ, p99 của một lời gọi nội bộ là 120 ms. Timeout 150 ms có thể phù hợp nếu deadline tổng cho phép và các request vượt ngưỡng có thể retry an toàn. Nếu p99 tăng lên 400 ms trong giờ cao điểm, cần điều tra nguyên nhân thay vì tự động tăng timeout để che saturation.

Timeout nên có giá trị hữu hạn cho mọi network call, database query, lock acquisition và thao tác chờ tài nguyên. Các API đồng bộ, async task và streaming có thể cần chính sách khác nhau.

## 6. Retry chỉ dành cho lỗi có khả năng tạm thời

Không phải mọi lỗi đều nên thử lại. Phân loại lỗi trước khi retry:

| Loại lỗi | Ví dụ | Hành vi thường phù hợp |
|---|---|---|
| Lỗi mạng tạm thời | Connection reset, timeout ngắn | Có thể retry nếu thao tác an toàn và còn deadline |
| Dependency quá tải | HTTP 429, một số HTTP 503 | Giảm tốc độ, tôn trọng Retry-After và retry có backoff |
| Lỗi gateway tạm thời | Một số HTTP 502/503/504 | Có thể retry có giới hạn với request an toàn |
| Lỗi xác thực/phân quyền | HTTP 401/403 | Không retry liên tục; sửa credential hoặc quyền |
| Lỗi dữ liệu/validation | HTTP 400/422, schema không hợp lệ | Không retry cùng input |
| Không tìm thấy tài nguyên | HTTP 404 | Thường không retry; ngoại lệ phụ thuộc eventual consistency và hợp đồng API |
| Xung đột nghiệp vụ | HTTP 409 | Chỉ retry khi có quy trình xử lý xung đột cụ thể |
| Quota hoặc giới hạn cố định | Vượt quota tenant | Chờ quota reset hoặc yêu cầu thay đổi; không retry dồn dập |

Mã HTTP chỉ là một tín hiệu. Cần xét error code, semantics của dependency và loại thao tác. Ví dụ HTTP 503 có thể là lỗi tạm thời, nhưng nếu service đang bị cấu hình sai hoặc mất credential thì retry sẽ không giải quyết được nguyên nhân.

## 7. An toàn của thao tác khi retry

Retry một thao tác đọc thường an toàn hơn retry thao tác ghi, nhưng vẫn cần xem xét side effect và semantics của API.

- GET thường được thiết kế safe và idempotent theo HTTP semantics.
- PUT và DELETE được định nghĩa idempotent về hiệu ứng dự kiến, nhưng ứng dụng vẫn cần kiểm tra cách triển khai thực tế.
- POST thường không idempotent; retry có thể tạo hai đơn hàng, hai khoản thanh toán hoặc hai email.
- Một request ghi có thể đã commit ở server nhưng response bị mất trên mạng. Caller nhìn thấy timeout không biết thao tác đã thành công hay chưa.

Với thao tác ghi, dùng idempotency key hoặc request ID duy nhất. Hệ thống đích lưu key cùng kết quả; nếu nhận lại cùng key, trả kết quả đã ghi nhận thay vì thực hiện side effect lần nữa.

Không tự động retry một thao tác không idempotent chỉ vì client không nhận được response. Trước tiên cần hợp đồng idempotency, trạng thái truy vấn để đối soát hoặc một cơ chế giao dịch phù hợp.

## 8. Exponential backoff

Nếu dependency đang quá tải, retry ngay lập tức làm tăng thêm request đúng lúc hệ thống cần giảm tải. Exponential backoff tăng khoảng chờ sau mỗi lần thất bại.

Một công thức đơn giản:

\[
T_n = \min(T_{\max}, T_{\text{base}} \times 2^n)
\]

Trong đó:

- \(T_{\text{base}}\): thời gian chờ ban đầu.
- \(n\): số thứ tự lần retry, bắt đầu từ 0.
- \(T_{\max}\): giới hạn thời gian chờ tối đa.

Ví dụ base là 100 ms và cap là 2 giây:

| Lần retry | Backoff trước jitter |
|---:|---:|
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1.600 ms |
| 6 trở đi | 2.000 ms |

Backoff cần tính trong deadline tổng. Nếu thời gian chờ tiếp theo cộng timeout của lần thử mới vượt thời gian còn lại, nên dừng retry và trả lỗi phù hợp.

## 9. Jitter để tránh retry đồng loạt

Nếu hàng trăm Pod cùng gặp lỗi và dùng backoff giống nhau, tất cả có thể retry tại cùng thời điểm. Khi dependency phục hồi, một đợt request đồng bộ có thể làm nó quá tải trở lại. Hiện tượng này gọi là thundering herd.

Jitter thêm độ ngẫu nhiên vào thời gian chờ. Một dạng full jitter:

\[
T_{\text{wait}} \sim U(0,\min(T_{\max},T_{\text{base}}\times 2^n))
\]

Mỗi client chọn thời gian chờ ngẫu nhiên trong khoảng từ 0 tới backoff hiện tại. Các chiến lược equal jitter hoặc decorrelated jitter cũng được dùng; quan trọng là không để mọi client retry cùng nhịp.

Jitter không thay thế rate limit hoặc retry budget. Nó chỉ phân tán thời điểm thử lại.

## 10. Giới hạn số lần thử và retry budget

Retry phải có giới hạn. Một chính sách cần xác định:

- Số lần thử tối đa, tính cả lần đầu hay chỉ các lần retry.
- Timeout mỗi lần thử.
- Backoff tối đa và jitter.
- Deadline tổng.
- Loại lỗi được retry.
- Retry budget theo thời gian hoặc theo tỷ lệ request gốc.

Ví dụ chính sách cho một lời gọi đồng bộ:

~~~~yaml
dependency:
  inventory-api:
    overall-timeout: 1200ms
    per-attempt-timeout: 300ms
    max-attempts: 3
    backoff:
      initial: 80ms
      maximum: 250ms
      multiplier: 2
      jitter: full
    retryable-errors:
      - connection-reset
      - connect-timeout
      - http-503
~~~~

Đây là cấu hình minh họa; cần bảo đảm tổng timeout của các lần thử và backoff không vượt overall-timeout. Không phải mọi thư viện dùng tên max-attempts theo cùng cách: có thư viện tính lần đầu là attempt 1, có cấu hình chỉ nói số lần retry. Phải xác nhận semantics trước khi triển khai.

Retry budget giới hạn tổng lượng retry so với request gốc, ví dụ chỉ cho phép một tỷ lệ nhỏ request phát sinh retry trong một cửa sổ. Khi budget cạn, client dừng retry và trả lỗi để tránh khuếch đại tải. Có thể áp dụng budget theo dependency hoặc theo process/cluster tùy kiến trúc.

## 11. Tránh retry ở nhiều tầng cùng lúc

Một request có thể đi qua Gateway, API, SDK và service nội bộ. Nếu mỗi tầng đều thử lại ba lần, số lần gọi dependency có thể nhân lên.

Ví dụ ba tầng, mỗi tầng cho phép ba attempts:

\[
3 \times 3 \times 3 = 27 \text{ lần gọi ở tầng sâu nhất}
\]

Nếu mỗi tầng hiểu ba attempts là ba lần retry cộng thêm lần đầu, số lần thực tế còn có thể cao hơn. Hãy chọn một tầng chịu trách nhiệm retry chính cho từng dependency và truyền deadline/budget rõ ràng.

Không bật retry mặc định ở Gateway, service mesh, SDK và ứng dụng mà không tính tổng số lần thử. Retry ở proxy có thể không hiểu semantics nghiệp vụ của request; retry POST có thể tạo side effect trùng nếu không có idempotency key.

## 12. Rate limiting bảo vệ dependency

Rate limit giới hạn tốc độ gọi trong một cửa sổ hoặc theo thuật toán kiểm soát token. Mục tiêu có thể là:

- Bảo vệ database khỏi số query đồng thời quá lớn.
- Giới hạn API bên ngoài theo quota nhà cung cấp.
- Công bằng giữa tenant hoặc client.
- Ngăn một Pod hoặc một tenant chiếm hết capacity.
- Giảm tải trong lúc dependency phục hồi.

Rate limit có thể được áp dụng ở nhiều tầng:

| Vị trí | Phạm vi kiểm soát | Ví dụ |
|---|---|---|
| Client SDK | Một process hoặc client instance | Giới hạn số call mỗi giây |
| Ứng dụng | Một Pod | Giới hạn request nội bộ của Pod |
| Gateway/Ingress | Traffic đi vào cluster | Giới hạn theo IP, token hoặc route |
| Service mesh/proxy | Traffic giữa service | Chính sách theo service/route tùy nền tảng |
| Dependency | Toàn hệ thống đích | Quota API, connection limit hoặc query limit |
| Distributed limiter | Nhiều Pod cùng chia sẻ quota | Redis hoặc dịch vụ rate limit trung tâm |

Rate limit đặt trong từng Pod là giới hạn cục bộ. Nếu có 10 Pod và mỗi Pod cho phép 100 request/giây, tổng lưu lượng có thể đạt khoảng 1.000 request/giây. Nếu dependency chỉ chịu được 300 request/giây, cần giới hạn toàn cục hoặc chia quota rõ ràng giữa các Pod.

## 13. Token bucket và burst capacity

Token bucket là thuật toán rate limit phổ biến. Bucket chứa tối đa một số token; token được thêm theo tốc độ cố định. Mỗi request tiêu thụ một hoặc nhiều token. Nếu bucket không đủ token, request bị từ chối, trì hoãn hoặc đưa vào queue tùy chính sách.

Hai tham số quan trọng:

- **Rate:** tốc độ token được bổ sung, ví dụ 100 token/giây.
- **Burst:** sức chứa tối đa, ví dụ 200 token.

Bucket cho phép một burst ngắn tới 200 request khi đã tích đủ token, nhưng tốc độ dài hạn vẫn bị giới hạn quanh 100 request/giây. Burst lớn quá có thể làm dependency bị sốc tải; burst nhỏ quá có thể làm traffic hợp lệ bị từ chối trong các đợt tăng ngắn.

~~~~mermaid
flowchart LR
    A[Request đến] --> B{Bucket có token?}
    C[Refill theo rate] --> D[Token bucket]
    D --> B
    B -->|Có| E[Trừ token]
    E --> F[Cho phép gọi dependency]
    B -->|Không| G[Reject / wait / queue]
~~~~

Leaky bucket hoặc queue có tốc độ xử lý cố định phù hợp khi muốn làm phẳng burst. Tuy nhiên, queue cần giới hạn độ dài và thời gian chờ; nếu không, nó chỉ biến lỗi quá tải thành backlog lớn và latency kéo dài.

## 14. Xử lý HTTP 429 và Retry-After

HTTP 429 Too Many Requests cho biết caller đã vượt giới hạn rate/quota. Server có thể trả header Retry-After để hướng dẫn thời điểm thử lại.

Client nên:

- Đọc và tôn trọng Retry-After nếu có.
- Không retry trước thời điểm server yêu cầu.
- Kết hợp jitter để các client không cùng thức dậy và gửi lại.
- Giữ retry trong deadline và retry budget.
- Phân biệt quota theo tenant với giới hạn toàn hệ thống.
- Ghi metric về 429 và số lần retry.

Retry-After có thể biểu diễn số giây chờ hoặc HTTP-date theo định dạng được chuẩn HTTP hỗ trợ. Client cần parse đúng và có giới hạn an toàn để tránh chờ vượt deadline hoặc xử lý sai clock.

Nếu không có Retry-After, dùng backoff có jitter theo chính sách client. Không dùng retry ngay lập tức khi nhận 429.

## 15. Kết hợp timeout, retry và rate limit

Ba cơ chế cần được thiết kế cùng nhau:

1. Deadline tổng xác định thời gian tối đa caller có thể chờ.
2. Per-attempt timeout giới hạn mỗi lần gọi.
3. Retry policy xác định lỗi nào có thể thử lại và số attempts tối đa.
4. Backoff/jitter phân tán thời điểm thử lại.
5. Retry budget giới hạn tải phát sinh từ retry.
6. Rate limit giới hạn tổng tốc độ gửi tới dependency.
7. Circuit breaker tạm ngừng gọi khi dependency liên tục lỗi.

Một request có thể bị từ chối do rate limit trước khi gọi dependency. Một request đã được gửi có thể timeout và được retry nếu còn budget. Khi circuit breaker mở, client nên fail fast hoặc dùng fallback thay vì tiếp tục gửi request.

## 16. Circuit breaker ngăn gọi vào dependency đang lỗi

Circuit breaker thường có ba trạng thái:

- **Closed:** cho phép request đi qua và theo dõi tỷ lệ lỗi.
- **Open:** ngừng gọi dependency trong một khoảng thời gian hoặc khi điều kiện mở được thỏa; trả lỗi nhanh hoặc dùng fallback.
- **Half-open:** cho phép một số probe/request giới hạn để kiểm tra dependency đã phục hồi chưa.

Circuit breaker không thay thế timeout. Mỗi request khi breaker Closed vẫn cần timeout. Nó cũng không thay thế rate limit hoặc retry budget; khi breaker Half-open, số probe cần được giới hạn để không tạo đợt tải lớn.

Chỉ tính các lỗi phù hợp vào breaker. Ví dụ lỗi validation 400 do input không hợp lệ không nhất thiết chứng minh dependency đang hỏng. Timeout, connection failure và một số lỗi 5xx có thể là tín hiệu phù hợp.

## 17. Bulkhead và giới hạn concurrency

Rate limit giới hạn tốc độ request theo thời gian; concurrency limit giới hạn số thao tác đang chạy đồng thời. Hai cơ chế bổ sung nhau.

Nếu một dependency có latency 2 giây và ứng dụng gửi 500 request/giây, số request đang chờ có thể tăng rất nhanh. Giới hạn concurrency, connection pool và worker pool giúp ngăn dependency chậm chiếm toàn bộ tài nguyên của ứng dụng.

Bulkhead tách tài nguyên theo dependency hoặc nhóm chức năng. Ví dụ, lời gọi tới dịch vụ báo cáo có thể dùng pool riêng để không chiếm hết worker phục vụ API thanh toán.

Khi pool đầy, ứng dụng nên từ chối nhanh hoặc xếp hàng có giới hạn với timeout rõ ràng. Không để hàng đợi vô hạn. Theo dõi queue depth, thời gian chờ pool và số request bị từ chối.

## 18. Kubernetes Service và dependency trong cluster

Ứng dụng thường gọi service bằng DNS nội bộ như inventory-api.shop.svc.cluster.local. Kubernetes Service cung cấp tên ổn định và chọn endpoint phù hợp. Pod có thể thay đổi IP sau khi được tạo lại; không nên lưu Pod IP cố định trong cấu hình client.

Service discovery không đảm bảo endpoint luôn khỏe hoặc request sẽ thành công. Client vẫn cần timeout, xử lý DNS/connect failure, retry an toàn và quan sát latency. EndpointSlice phản ánh endpoint được Service công bố, nhưng connection đang mở hoặc cache DNS có thể tồn tại trong thời gian chuyển đổi.

Nếu dependency không có endpoint Ready, client có thể gặp connection error hoặc timeout tùy giao thức và đường mạng. Readiness của dependency giúp tránh gửi traffic thông thường tới Pod chưa sẵn sàng, nhưng không thay thế chính sách timeout và retry của caller.

## 19. Không dùng liveness probe để retry dependency

Khi database tạm thời mất kết nối, readiness của API có thể chuyển false nếu database là dependency thiết yếu cho mọi request. Liveness nên tiếp tục phản ánh tiến triển nội bộ của process; nếu liveness phụ thuộc trực tiếp vào database, mọi API Pod có thể bị restart đồng loạt.

Restart không sửa được database và có thể tạo connection storm khi database phục hồi. Hãy xử lý lỗi dependency ở tầng client bằng timeout, retry có backoff, rate limit, circuit breaker và giới hạn connection.

Startup probe có thể kiểm tra điều kiện bắt buộc khi ứng dụng khởi động, nhưng không nên giữ Pod ở trạng thái khởi động mãi chỉ vì một dependency tùy chọn đang bảo trì. Cần phân biệt điều kiện cần để process khởi tạo với điều kiện nhận từng loại traffic.

## 20. Ví dụ chính sách client cho một dependency

Giả sử API gọi inventory service. Deadline của request người dùng là 1.500 ms. Client dành tối đa 900 ms cho dependency, mỗi attempt tối đa 250 ms, nhiều nhất ba attempts và backoff có jitter. Phần thời gian còn lại dành cho xử lý nội bộ và response.

~~~~text
overall deadline:          1500 ms
dependency budget:          900 ms
per-attempt timeout:        250 ms
max attempts:                 3
backoff base:                50 ms
backoff cap:                150 ms
jitter:                      full
retryable: connection reset, connect timeout, selected 503
non-retryable: 400, 401, 403, 422
write operation: idempotency key required
rate limit: shared quota for inventory dependency
concurrency: bounded connection and worker pools
~~~~

Các giá trị trên là ví dụ để minh họa cách phân bổ. Tổng thời gian thực tế cần tính cả connect, TLS, pool acquisition, response, backoff và xử lý nội bộ. Nếu không đủ ngân sách cho attempt tiếp theo, client dừng retry.

## 21. Pseudocode cho retry có deadline

~~~~text
function callDependency(request, deadline):
    attempt = 0

    while attempt < maxAttempts:
        remaining = deadline - monotonicNow()
        if remaining <= 0:
            return DeadlineExceeded

        if retryBudgetExhausted():
            return RetryBudgetExceeded

        if circuitBreakerIsOpen():
            return DependencyUnavailable

        attempt = attempt + 1
        attemptTimeout = min(perAttemptTimeout, remaining)

        result = sendWithTimeout(request, attemptTimeout)

        if result.success:
            return result

        if not isRetryable(result.error):
            return result

        if not isIdempotentOrProtected(request):
            return result

        wait = backoffWithJitter(attempt)
        remaining = deadline - monotonicNow()

        if wait >= remaining:
            return DeadlineExceeded

        sleep(wait)

    return AttemptsExhausted
~~~~

Pseudocode cần bổ sung cancellation, xử lý Retry-After, token bucket và circuit breaker theo thư viện thực tế. Không nên tự viết retry loop nếu HTTP client, gRPC library hoặc SDK đã có cơ chế chuẩn; tránh bật retry ở cả client và wrapper mà không tính tổng attempts.

## 22. Những lỗi cấu hình thường gặp

| Cấu hình sai | Hậu quả | Hướng xử lý |
|---|---|---|
| Không có timeout | Request treo và giữ tài nguyên | Đặt timeout hữu hạn ở từng tầng |
| Mỗi attempt dùng full deadline | Tổng thời gian vượt SLO | Dùng deadline tổng và ngân sách còn lại |
| Retry mọi lỗi | Lặp lỗi cấu hình/validation | Phân loại lỗi retryable |
| Retry tức thì | Tăng tải khi dependency đang lỗi | Exponential backoff và jitter |
| Retry vô hạn | Request không kết thúc, tải tăng | Giới hạn attempts và deadline |
| Retry ở nhiều tầng | Khuếch đại số lần gọi | Chọn một tầng retry chính và tính tổng |
| Retry POST không idempotency | Tạo side effect trùng | Idempotency key hoặc đối soát |
| Rate limit cục bộ nhưng tưởng toàn cluster | Tổng traffic vượt quota | Chia quota hoặc dùng limiter phân tán |
| Queue không giới hạn | Backlog và latency tăng vô hạn | Giới hạn queue, concurrency và thời gian chờ |
| Liveness phụ thuộc dependency ngoài | Restart storm | Liveness kiểm tra tiến triển nội bộ |
| Bỏ qua Retry-After | Vi phạm quota và retry dồn | Tôn trọng hướng dẫn server cùng jitter |

## 23. Quan sát timeout, retry và rate limit

Nên đo theo dependency và theo operation:

- Request count, success/error rate và status code.
- Latency p50, p95, p99.
- Timeout theo loại: DNS, connect, pool, read và overall deadline.
- Retry attempts trên mỗi request gốc.
- Retry budget đã sử dụng và số request bị từ chối vì hết budget.
- Số request bị rate limit, HTTP 429 và thời gian chờ Retry-After.
- Circuit breaker state và số lần chuyển trạng thái.
- Số connection đang dùng, pool wait time và pool exhaustion.
- Concurrency, queue depth, queue wait và dropped work.
- Dependency saturation như CPU, connection count, query latency và quota.

Metric nên có nhãn service, dependency, operation và error class. Tránh dùng user ID, request ID hoặc URL có giá trị động làm label vì cardinality cao. Dùng trace/correlation ID trong log để theo dấu một request qua nhiều service.

Alert nên tập trung vào tác động: timeout rate tăng, p99 vượt SLO, retry amplification tăng, 429 kéo dài, circuit breaker mở lâu hoặc queue age vượt ngưỡng. Một số lần retry đơn lẻ không nhất thiết cần alert.

## 24. Chẩn đoán khi dependency chậm hoặc không phản hồi

Điều tra từ caller tới dependency:

1. Xác định operation, dependency và thời điểm bắt đầu tăng lỗi.
2. Kiểm tra deadline tổng và loại timeout nào kích hoạt.
3. Kiểm tra DNS, Service name, EndpointSlice và NetworkPolicy.
4. Xem connection pool có cạn hoặc thời gian chờ lấy connection tăng không.
5. So sánh latency caller với latency dependency để tìm tầng giữ thời gian.
6. Kiểm tra retry attempts, backoff, jitter và retry budget.
7. Kiểm tra HTTP 429/Retry-After, 5xx và quota của dependency.
8. Kiểm tra circuit breaker, concurrency limit và queue depth.
9. Đối chiếu tải trên dependency: CPU, memory, connection, query latency và saturation.
10. Xác nhận request ghi có idempotency key và không tạo side effect trùng khi retry.

Các lệnh Kubernetes hữu ích:

~~~~bash
# Xem Service và ClusterIP
kubectl get service inventory-api -n shop -o wide

# Xem endpoint được Service công bố
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=inventory-api -o wide

# Xem Pod và node của dependency
kubectl get pods -n shop -l app=inventory-api -o wide

# Xem readiness, restart và Events của một Pod
kubectl describe pod <pod-name> -n shop

# Xem log caller
kubectl logs <caller-pod> -n shop --since=15m

# Xem log dependency
kubectl logs <dependency-pod> -n shop --since=15m

# Kiểm tra DNS từ một Pod có công cụ phù hợp
kubectl exec <caller-pod> -n shop -- nslookup inventory-api.shop.svc.cluster.local

# Kiểm tra sự kiện namespace
kubectl get events -n shop --sort-by=.lastTimestamp
~~~~

Các lệnh exec phụ thuộc image có sẵn công cụ như nslookup. Trong môi trường production, dùng ephemeral debug container hoặc image chẩn đoán được phê duyệt nếu image ứng dụng tối giản.

## 25. Kiểm thử lỗi có kiểm soát

Chính sách timeout/retry chỉ đáng tin khi được kiểm thử trong điều kiện lỗi:

- Dependency phản hồi chậm hơn connect/read timeout.
- Connection bị reset sau khi request đã gửi.
- Dependency trả 429 kèm Retry-After.
- Dependency trả 503 trong một khoảng ngắn rồi phục hồi.
- DNS không phân giải được hoặc endpoint không có Pod Ready.
- Connection pool cạn do concurrency cao.
- Một request ghi commit thành công nhưng response bị mất.
- Nhiều Pod đồng thời retry sau khi dependency phục hồi.
- Deadline cha hết hạn khi request đang ở service con.

Đo request count ở dependency để xác nhận retry không tạo tải vượt dự kiến. Kiểm tra log/trace để xác định số attempts, thời gian backoff và lý do dừng. Với thao tác ghi, đối soát dữ liệu để chứng minh retry không tạo bản ghi hoặc side effect trùng.

## 26. Checklist thiết kế lời gọi dependency

- Có deadline tổng cho request hoặc tác vụ không?
- Có timeout hữu hạn cho DNS, connect, TLS, pool, read/write và thao tác phù hợp không?
- Timeout mỗi attempt có nằm trong deadline còn lại không?
- Có phân loại lỗi retryable và non-retryable không?
- Số attempts tối đa đã rõ semantics, tính cả lần đầu hay chưa?
- Backoff có exponential growth, cap và jitter không?
- Retry có tôn trọng Retry-After không?
- Có retry budget để giới hạn tải phát sinh không?
- Thao tác ghi có idempotency key hoặc cách đối soát không?
- Có tránh retry trùng ở Gateway, mesh, SDK và ứng dụng không?
- Rate limit có đúng phạm vi: Pod, tenant, service hay toàn cluster?
- Có giới hạn concurrency, connection pool và queue không?
- Circuit breaker có fail fast và giới hạn half-open probe không?
- Readiness/liveness có tách biệt với lỗi dependency tạm thời không?
- Metrics, logs, traces và alert có đủ để tìm tầng gây chậm không?

## 27. Những điểm cần nắm vững

- Timeout giới hạn thời gian chờ; retry quyết định thử lại lỗi tạm thời; rate limit giới hạn tốc độ gửi request.
- Deadline end-to-end phải bao gồm thời gian xử lý nội bộ, mọi dependency, retry, backoff và response.
- Không đặt timeout mới vượt thời gian còn lại của caller; cần truyền deadline/cancellation giữa service.
- Chỉ retry lỗi có khả năng tạm thời và thao tác có thể chạy lại an toàn.
- Exponential backoff cùng jitter giảm retry đồng loạt; retry budget giới hạn tải khuếch đại.
- Retry ở nhiều tầng có thể nhân số lần gọi; cần một chính sách retry thống nhất cho từng dependency.
- POST hoặc thao tác ghi cần idempotency key hoặc cơ chế đối soát trước khi retry.
- Rate limit có thể theo Pod, tenant hoặc toàn cluster; limiter cục bộ không tự tạo quota toàn cục.
- Token bucket kiểm soát tốc độ dài hạn và burst; concurrency limit/bulkhead bảo vệ tài nguyên đang bị chiếm dụng.
- Circuit breaker giúp fail fast khi dependency lỗi; không thay thế timeout và retry budget.
- Kubernetes Service discovery và readiness hỗ trợ định tuyến nhưng không thay thế timeout, retry và quan sát ở client.
- Liveness không nên phụ thuộc trực tiếp vào dependency ngoài vì có thể tạo restart storm.

Khi phối hợp timeout, retry có giới hạn, backoff/jitter và rate limit, ứng dụng có thể xử lý lỗi dependency có kiểm soát, giữ thời gian phản hồi trong SLO và tránh khuếch đại sự cố giữa các workload trên cluster.
