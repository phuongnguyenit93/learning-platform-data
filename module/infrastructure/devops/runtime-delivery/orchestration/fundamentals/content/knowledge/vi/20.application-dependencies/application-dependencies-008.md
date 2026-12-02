# Kiểm tra tác động dây chuyền khi một dịch vụ dùng chung gặp sự cố

Một ứng dụng thường phụ thuộc vào nhiều dịch vụ dùng chung như DNS, identity provider, database, cache, message broker, API gateway hoặc hệ thống lưu trữ. Khi một dependency gặp sự cố, tác động có thể vượt khỏi workload trực tiếp gọi nó. Request bị treo, retry tăng, connection pool cạn, queue backlog phình to và các dịch vụ khác mất tài nguyên để tiếp tục phục vụ. Đây là tác động dây chuyền (cascading failure).

Trong cluster Kubernetes, nhiều replica không tự loại bỏ rủi ro này. Nếu tất cả replica cùng phụ thuộc một database, một DNS resolver hoặc một identity provider, dependency đó vẫn là điểm lỗi chung. Thậm chí, autoscaling và retry thiếu giới hạn có thể làm sự cố nặng hơn bằng cách tạo thêm kết nối và request tới thành phần đang quá tải.

Mục tiêu của thiết kế resilience là nhận diện dependency quan trọng, xác định blast radius, giới hạn mức lan truyền và duy trì các chức năng thiết yếu ở chế độ suy giảm có kiểm soát. Cần kết hợp kiến trúc ứng dụng, timeout/retry, circuit breaker, bulkhead, backpressure, health checks và quan sát xuyên suốt dependency graph.

## 1. Dependency dùng chung và tác động dây chuyền

Dependency là thành phần mà một workload cần để hoàn thành một phần hoặc toàn bộ chức năng. Dependency có thể nằm trong cùng namespace, namespace khác, cluster khác hoặc bên ngoài tổ chức.

Ví dụ một hệ thống thương mại điện tử có luồng:

- Web/API gọi identity provider để xác thực người dùng.
- Order API đọc và ghi database đơn hàng.
- Order API gọi inventory service để giữ hàng.
- Payment service gọi nhà cung cấp thanh toán bên ngoài.
- Các dịch vụ phát sự kiện qua message broker.
- Worker đọc sự kiện và cập nhật trạng thái đơn.
- Các workload cùng dùng DNS, ingress, secrets và observability platform.

Một dịch vụ dùng chung có thể có rất nhiều consumer. Khi nó lỗi, nhiều nhánh trong dependency graph có thể bị ảnh hưởng đồng thời.

### 1.1. Dependency graph

Dependency graph mô tả thành phần nào gọi hoặc cần thành phần nào. Hãy ghi nhận cả dependency trực tiếp và gián tiếp:

| Consumer | Dependency | Vai trò | Nếu dependency lỗi |
| --- | --- | --- | --- |
| Order API | Identity provider | Xác thực request | Đăng nhập/token refresh thất bại; request hiện có có thể vẫn hoạt động tùy cách xác minh token |
| Order API | Order database | Lưu đơn hàng | Không thể tạo hoặc cập nhật đơn; request ghi cần fail an toàn |
| Order API | Inventory service | Kiểm tra/giữ hàng | Checkout có thể không hoàn tất; có thể dùng trạng thái chờ nếu nghiệp vụ cho phép |
| Payment service | Payment gateway | Xử lý giao dịch | Không xác định kết quả giao dịch nếu timeout xảy ra sau khi gateway đã nhận request |
| Worker | Message broker | Nhận công việc | Queue backlog tăng, thời gian xử lý kéo dài |
| Nhiều workload | Cluster DNS | Phân giải tên service | Kết nối dependency mới thất bại dù Pod và Service vẫn tồn tại |
| Nhiều workload | Shared cache | Đọc dữ liệu nóng | Latency và tải database có thể tăng đột biến khi cache mất |

Không chỉ ghi tên dependency. Cần biết:

- Consumer nào sử dụng nó và theo luồng nghiệp vụ nào.
- Giao thức, endpoint, port và phương thức xác thực.
- Tần suất gọi, concurrency, timeout và retry policy.
- Dependency có đồng bộ hay bất đồng bộ.
- Có cache, queue, fallback hoặc bản sao dự phòng không.
- Ai sở hữu dịch vụ và runbook liên hệ khi sự cố.
- SLI/SLO nào thể hiện dependency đang ảnh hưởng consumer.

### 1.2. Blast radius

Blast radius là phạm vi workload, người dùng, dữ liệu hoặc chức năng bị ảnh hưởng khi một thành phần lỗi. Một dependency có nhiều consumer, ít phương án thay thế và nằm trên đường đi của chức năng quan trọng thường có blast radius lớn.

Có thể đánh giá theo các chiều:

| Chiều | Câu hỏi |
| --- | --- |
| Phạm vi consumer | Bao nhiêu service, namespace hoặc team dùng dependency này? |
| Mức quan trọng | Dependency có nằm trên đường đi của đăng nhập, thanh toán hoặc ghi dữ liệu không? |
| Mức phụ thuộc | Consumer có thể tiếp tục ở degraded mode hay phải dừng hoàn toàn? |
| Thời gian chịu đựng | Có thể dùng cache hoặc queue trong bao lâu trước khi ảnh hưởng người dùng? |
| Khả năng thay thế | Có replica, vùng dự phòng, provider khác hoặc dữ liệu fallback không? |
| Khả năng phục hồi | Khi dependency trở lại, backlog và kết nối có phục hồi mà không tạo tải đột biến không? |

Một dependency có blast radius lớn cần giới hạn quyền truy cập, bảo vệ capacity, giám sát riêng và kế hoạch failover/khôi phục được diễn tập.

## 2. Các cơ chế lan truyền sự cố

### 2.1. Timeout dài giữ tài nguyên quá lâu

Khi dependency chậm, request của consumer có thể giữ thread, goroutine, connection, memory hoặc slot trong connection pool. Nếu mỗi request chờ vài chục giây, số request đang chờ có thể tăng nhanh hơn khả năng xử lý.

Ví dụ API có 100 worker xử lý đồng thời. Nếu mỗi request giữ worker 20 giây để chờ một dependency, throughput tối đa của nhóm worker bị giới hạn mạnh ngay cả khi CPU còn thấp. Request mới xếp hàng, latency tăng và timeout ở lớp gọi phía trên tiếp tục xảy ra.

Timeout cần được đặt cho từng hop và nằm trong ngân sách thời gian tổng thể của request. Nếu client có deadline 3 giây, không nên để một dependency call có timeout 10 giây rồi kỳ vọng request hoàn tất đúng hạn.

### 2.2. Retry storm

Retry giúp vượt qua lỗi tạm thời, nhưng retry không giới hạn có thể khuếch đại tải:

1. Dependency chậm hoặc trả lỗi.
2. Nhiều consumer retry gần như cùng lúc.
3. Số request tăng dù khả năng xử lý của dependency đang giảm.
4. Queue, connection pool và thread của dependency bị bão hòa.
5. Thời gian phản hồi tăng, dẫn tới nhiều timeout và retry hơn.

Đây là vòng phản hồi dương. Nếu nhiều service cùng retry theo một chu kỳ cố định, chúng có thể đồng bộ và tạo đợt tải lớn lặp lại.

Biện pháp giảm rủi ro:

- Đặt giới hạn số lần retry.
- Dùng exponential backoff và jitter để phân tán thời điểm thử lại.
- Chỉ retry lỗi có khả năng tạm thời; không retry lỗi xác thực hoặc request không hợp lệ.
- Dùng retry budget theo request hoặc theo thời gian.
- Không retry đồng thời ở mọi tầng nếu mỗi tầng đã có retry riêng.
- Giữ idempotency cho thao tác có side effect.

### 2.3. Connection pool exhaustion

Khi database hoặc API dùng chung chậm, kết nối không được giải phóng đủ nhanh. Consumer mở thêm kết nối hoặc giữ connection lâu hơn, làm pool cạn. Request mới chờ lấy connection, khiến latency tăng ở cả những truy vấn vốn nhanh.

Nếu autoscaler tăng số Pod API mà mỗi Pod có pool riêng lớn, tổng số kết nối có thể vượt giới hạn database. Tăng replica khi dependency đã cạn capacity có thể làm sự cố trầm trọng hơn.

### 2.4. Queue backlog và xử lý phục hồi

Khi broker hoặc consumer ngừng hoạt động, message tích tụ. Khi hệ thống trở lại, nhiều worker có thể xử lý backlog đồng thời và làm quá tải database hoặc API phía sau. Cần giới hạn consumer concurrency, tốc độ drain backlog và batch size.

Backlog cũng có thể làm dữ liệu cũ được xử lý quá muộn. Với sự kiện có deadline nghiệp vụ, phải xác định cách bỏ qua, bù trừ hoặc ưu tiên theo tuổi message.

### 2.5. Cache failure làm tăng tải nguồn dữ liệu

Khi cache dùng chung mất kết nối hoặc bị xóa dữ liệu, nhiều consumer đồng loạt gọi database. Cache stampede có thể xảy ra khi nhiều request cùng tải lại một key vừa hết hạn.

Có thể giảm tác động bằng TTL jitter, request coalescing/singleflight, stale-while-revalidate, giới hạn concurrency khi refill và bảo vệ database bằng rate limit. Dữ liệu cũ chỉ nên được phục vụ nếu nghiệp vụ chấp nhận rõ độ stale.

### 2.6. Fan-out làm tăng tải theo cấp số nhân

Một request có thể gọi nhiều dependency song song. Nếu một API fan-out tới 10 dịch vụ, mỗi dịch vụ lại gọi thêm nhiều thành phần, số request nội bộ có thể tăng mạnh. Một dependency chậm làm request cha giữ tài nguyên trong khi các nhánh khác đã hoàn thành.

Giới hạn fan-out, concurrency, deadline và kích thước batch. Với dependency không thiết yếu, cân nhắc bỏ qua hoặc trả kết quả một phần thay vì chờ mọi nhánh.

## 3. Phân loại dependency theo mức độ thiết yếu

Không phải dependency nào lỗi cũng cần làm toàn bộ ứng dụng ngừng nhận traffic.

| Loại dependency | Ví dụ | Hành vi khi lỗi |
| --- | --- | --- |
| Thiết yếu cho mọi request | Database chính của API ghi đơn | Không nhận request ghi nếu không thể bảo đảm commit; trả lỗi rõ ràng |
| Thiết yếu cho một chức năng | Inventory service chỉ cần khi checkout | Tắt/đánh dấu unavailable riêng chức năng checkout; vẫn phục vụ tra cứu catalog |
| Không thiết yếu cho response | Analytics, audit phụ, recommendation | Đưa sự kiện vào queue hoặc bỏ qua theo policy; không chặn response chính nếu an toàn |
| Có thể dùng dữ liệu cache | Product catalog, cấu hình đọc | Phục vụ dữ liệu stale trong giới hạn TTL nếu nghiệp vụ cho phép |
| Có thể xử lý bất đồng bộ | Email, báo cáo, export | Ghi yêu cầu vào queue/outbox và xử lý sau |
| Provider ngoài có kết quả không xác định | Payment gateway | Tra cứu trạng thái bằng idempotency/reference trước khi thử lại |

Phân loại phải dựa trên hợp đồng nghiệp vụ. Không được coi một dependency là optional nếu bỏ qua nó có thể gây sai lệch dữ liệu hoặc tạo side effect không thể hoàn tác.

## 4. Timeout và deadline propagation

Timeout là giới hạn chờ một thao tác. Deadline là thời điểm muộn nhất mà toàn bộ request còn được phép hoàn thành. Deadline propagation truyền ngân sách thời gian còn lại qua các service thay vì để mỗi hop tự chờ một khoảng cố định.

Ví dụ request có deadline 3 giây:

| Thành phần | Ngân sách minh họa |
| --- | ---: |
| Gateway và xác thực | 300 ms |
| Order API xử lý nội bộ | 400 ms |
| Inventory service | 700 ms |
| Database transaction | 800 ms |
| Dự phòng serialize/network | 500 ms |
| Tổng | 2.700 ms |

Các con số là ví dụ; cần lấy từ latency thực tế và SLO. Mỗi hop phải dừng trước deadline tổng thể để tầng gọi có thời gian trả response hoặc thực hiện cleanup.

Nguyên tắc:

- Timeout kết nối, TLS handshake, request và response body cần được phân biệt nếu thư viện hỗ trợ.
- Deadline của dependency call không vượt thời gian còn lại của request cha.
- Hủy request phải truyền cancellation xuống các lời gọi con khi có thể.
- Không giữ thread/connection trong lúc chờ vô hạn.
- Đặt timeout cho cả thao tác nội bộ như lấy connection từ pool và chờ lock.
- Theo dõi timeout theo dependency và operation, không chỉ tổng HTTP 5xx.

## 5. Retry an toàn

Retry chỉ phù hợp khi lỗi có thể tạm thời và thao tác có thể thực hiện lại an toàn.

### 5.1. Phân biệt loại lỗi

| Lỗi | Có nên retry? | Lưu ý |
| --- | --- | --- |
| Connection reset hoặc timeout trước khi gửi request | Có thể | Xác định request đã tới server chưa |
| HTTP 429 hoặc 503 | Có thể | Tôn trọng Retry-After nếu có; dùng backoff và budget |
| HTTP 400 do dữ liệu sai | Không | Sửa request hoặc dữ liệu |
| HTTP 401/403 | Thường không retry liên tục | Kiểm tra credential, scope và policy |
| Database deadlock/transient serialization conflict | Có thể | Retry transaction toàn bộ với giới hạn và idempotency |
| Timeout sau khi gửi payment request | Chưa thể kết luận | Tra cứu trạng thái bằng reference/idempotency key trước khi gửi lại |
| Bug logic hoặc schema mismatch | Không | Sửa code/config/schema; retry chỉ lặp lỗi |

### 5.2. Exponential backoff và jitter

Backoff tăng khoảng chờ giữa các lần thử. Một dạng exponential backoff có thể tính:

~~~text
delay = min(max_delay, base_delay * 2^attempt)
wait  = random(0, delay)  # full jitter
~~~

Jitter tránh nhiều consumer cùng retry đúng một thời điểm. Cần đặt số lần retry tối đa, tổng thời gian retry và ngân sách request. Retry phải nằm trong deadline của request hoặc được chuyển sang queue nếu nghiệp vụ cho phép xử lý sau.

### 5.3. Tránh retry ở mọi tầng

Giả sử gateway retry 3 lần, API retry 3 lần và SDK database retry 3 lần. Một request gốc có thể tạo nhiều lần thử ở mỗi tầng. Retry lồng nhau làm tổng số lời gọi tăng nhanh và khó dự đoán.

Chọn một tầng chịu trách nhiệm retry cho từng loại lỗi, hoặc phân định rõ retry transport với retry transaction. Ghi log attempt number và correlation ID để nhìn được số lần gọi thực tế.

## 6. Circuit breaker

Circuit breaker ngăn consumer tiếp tục gọi dependency đang lỗi trong một khoảng thời gian. Nó thường có ba trạng thái:

- **Closed:** cho phép request đi qua và theo dõi lỗi.
- **Open:** chặn request mới tới dependency, trả fallback hoặc lỗi nhanh.
- **Half-open:** cho phép một số probe/request thử để xác định dependency đã phục hồi chưa.

Luồng khái quát:

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Lỗi vượt ngưỡng
    Open --> HalfOpen: Hết thời gian chờ
    HalfOpen --> Closed: Thử thành công
    HalfOpen --> Open: Thử thất bại
~~~

Circuit breaker cần được cấu hình theo dependency và operation. Một lỗi ở chức năng recommendation không nhất thiết mở circuit cho chức năng thanh toán nếu chúng gọi các endpoint độc lập.

Các yếu tố cần chọn:

- Ngưỡng lỗi hoặc latency để mở circuit.
- Cửa sổ thống kê và số request tối thiểu.
- Thời gian giữ trạng thái Open.
- Số request thử trong Half-open.
- Hành vi fallback khi circuit Open.
- Cách tránh mọi Pod cùng thử lại tại một thời điểm.

Circuit breaker không sửa dependency. Nó bảo vệ consumer khỏi chờ và gọi liên tục, đồng thời cho dependency thời gian phục hồi.

## 7. Bulkhead và giới hạn concurrency

Bulkhead chia tài nguyên thành các vùng độc lập để lỗi ở một dependency không chiếm hết tài nguyên của toàn ứng dụng. Ví dụ API có pool thread riêng cho database, inventory và recommendation; nếu recommendation chậm, nó không chiếm hết worker cần cho thao tác tạo đơn.

Các cơ chế có thể dùng:

- Thread pool hoặc worker pool riêng theo dependency.
- Connection pool riêng với giới hạn phù hợp.
- Semaphore giới hạn số lời gọi đồng thời.
- Queue riêng theo loại công việc.
- Rate limit theo consumer hoặc tenant.
- CPU/memory requests và limits để hạn chế tranh chấp tài nguyên trong Pod.

Giới hạn phải được tính theo tổng số replica. Nếu mỗi Pod có 50 connection tới database và HPA tăng lên 20 Pod, tổng pool có thể lên 1.000 kết nối. Hãy tính capacity toàn hệ thống, không chỉ từng Pod.

## 8. Backpressure, load shedding và graceful degradation

### 8.1. Backpressure

Backpressure làm chậm hoặc từ chối công việc mới khi consumer/downstream không còn capacity. Thay vì nhận vô hạn rồi để queue hoặc memory tăng, hệ thống kiểm soát tốc độ đầu vào.

Ví dụ:

- Giới hạn số request đồng thời.
- Giới hạn queue length và thời gian chờ.
- Từ chối sớm với mã lỗi có thể retry sau.
- Giảm batch size hoặc tốc độ consumer.
- Tạm dừng producer khi broker/downstream bị nghẽn.

### 8.2. Load shedding

Load shedding loại bỏ công việc ít quan trọng để bảo vệ chức năng cốt lõi. Khi quá tải, hệ thống có thể từ chối recommendation, export hoặc báo cáo trước khi ảnh hưởng tới tạo đơn và thanh toán.

Chính sách cần công khai với caller và có metrics cho số request bị shed. Không nên âm thầm bỏ thao tác ghi dữ liệu quan trọng.

### 8.3. Graceful degradation

Graceful degradation giữ một phần chức năng khi dependency không sẵn sàng:

- Recommendation lỗi: hiển thị sản phẩm phổ biến hoặc bỏ khối gợi ý.
- Analytics lỗi: ghi sự kiện vào outbox/queue và xử lý sau.
- Cache lỗi: dùng database nếu còn capacity và giới hạn tốc độ truy cập.
- Inventory chậm: cho phép xem catalog nhưng tạm dừng xác nhận tồn kho/checkout.
- Email provider lỗi: lưu yêu cầu gửi và retry sau, không rollback đơn hàng đã commit nếu email chỉ là thông báo phụ.

Fallback phải có giới hạn. Phục vụ cache quá cũ hoặc bỏ qua kiểm tra inventory có thể làm sai nghiệp vụ. Mỗi degraded mode cần xác định dữ liệu nào được dùng, trong bao lâu và chức năng nào bị tắt.

## 9. Health checks và dependency failure trong Kubernetes

Kubernetes probes không tự kiểm tra toàn bộ dependency graph. Ứng dụng quyết định endpoint startup, readiness và liveness trả kết quả như thế nào.

### 9.1. Liveness không nên phụ thuộc dịch vụ dùng chung

Nếu liveness endpoint gọi database hoặc identity provider, sự cố của dependency có thể khiến tất cả Pod consumer liveness fail và restart đồng loạt. Restart không làm dependency khỏe lại, đồng thời làm mất cache, connection pool và tạo startup storm.

Liveness nên tập trung vào trạng thái nội bộ mà restart có khả năng khắc phục, như event loop bị kẹt hoặc worker nội bộ không còn tiến triển.

### 9.2. Readiness cần phản ánh khả năng phục vụ chức năng

Readiness có thể xét dependency thiết yếu nếu không có dependency đó thì Pod không thể xử lý request chính một cách an toàn. Nhưng nếu chỉ một chức năng phụ bị lỗi, không nhất thiết đánh dấu toàn bộ Pod NotReady.

Ví dụ API có hai chức năng:

- Đọc catalog từ cache/database.
- Tạo đơn cần inventory và order database.

Nếu inventory lỗi, có thể chỉ tắt checkout và vẫn phục vụ catalog. Một readiness endpoint toàn cục có thể không đủ để mô tả hai trạng thái; ứng dụng có thể cần health/status theo chức năng, gateway routing hoặc trả lỗi riêng cho operation bị ảnh hưởng.

Nếu tất cả Pod cùng NotReady do một shared dependency lỗi, Service không còn endpoint Ready. Đây có thể là hành vi đúng nếu mọi request đều không thể xử lý, nhưng có thể gây outage rộng hơn nếu ứng dụng vẫn có chức năng độc lập phục vụ được.

### 9.3. Startup và dependency race

Pod có thể khởi động trước database, DNS hoặc broker. Không nên giả định thứ tự khởi động của Pod trong cluster. Ứng dụng cần retry kết nối có backoff, readiness chưa thành công khi dependency bắt buộc chưa sẵn sàng và tránh crash loop do một dependency khởi động chậm.

Init container có thể đợi một điều kiện đơn giản trước khi khởi động ứng dụng, nhưng không nên dùng nó như cơ chế duy nhất cho dependency availability: dependency có thể lỗi sau khi Pod đã chạy. Ứng dụng vẫn cần xử lý mất kết nối trong runtime.

## 10. Kubernetes Service discovery, DNS và network

### 10.1. Service DNS không bảo đảm backend khỏe

Kubernetes DNS cung cấp tên cho Service và các endpoint liên quan. Tên Service có thể phân giải đúng trong khi không có endpoint Ready hoặc backend không xử lý được request.

Khi DNS lỗi:

- Ứng dụng mới tạo kết nối có thể không phân giải được tên service.
- Cache DNS trong runtime có thể giữ kết quả cũ theo TTL.
- Retry DNS quá thường xuyên có thể làm tăng tải resolver.
- Kết nối đã thiết lập có thể tiếp tục hoạt động trong khi kết nối mới thất bại.

Chẩn đoán cần tách DNS resolution, TCP connection, TLS handshake và ứng dụng trả lời. Đừng kết luận “Service down” chỉ từ một lỗi DNS ở một Pod.

### 10.2. NetworkPolicy có thể tạo lỗi giống dependency outage

NetworkPolicy hoặc policy của CNI có thể chặn traffic từ namespace/Pod tới dependency. Khi rollout thay label hoặc namespace, policy selector có thể không còn khớp.

Kiểm tra:

- Pod labels và namespace labels.
- Ingress/egress rules.
- DNS egress tới resolver.
- Port/protocol thực tế của dependency.
- CNI policy và flow logs nếu có.

Không mở toàn bộ egress chỉ để chữa nhanh lỗi kết nối. Xác định đúng nguồn, đích và port cần thiết.

## 11. Ví dụ: identity provider dùng chung bị chậm

Giả sử nhiều API gọi identity provider để introspect token cho từng request. Identity provider tăng latency từ 50 ms lên 5 giây.

Nếu mỗi API request chờ 5 giây, thread/connection pool bị giữ lại. Client timeout rồi retry, tạo thêm request introspection. Nhiều Pod tăng CPU và HPA tạo thêm replica; mỗi replica lại mở pool mới và tăng số kết nối tới identity provider. Sự cố ban đầu lan sang API gateway, database session và các dịch vụ khác.

Một thiết kế giảm tác động có thể gồm:

1. Dùng token có chữ ký và xác minh cục bộ nếu giao thức/kiến trúc cho phép, thay vì introspection cho mọi request.
2. Cache kết quả xác thực trong giới hạn TTL và chính sách thu hồi phù hợp.
3. Đặt timeout ngắn trong ngân sách request.
4. Retry rất hạn chế với backoff/jitter; không retry mọi lỗi 401/403.
5. Circuit breaker theo endpoint introspection.
6. Bulkhead giới hạn số request xác thực đồng thời.
7. Nếu identity provider lỗi, chỉ cho phép các phiên đã xác minh và còn hiệu lực theo policy; không bỏ qua xác thực.
8. Theo dõi auth success rate, introspection latency, cache hit rate và số request bị circuit breaker chặn.

Degraded mode phải giữ nguyên yêu cầu bảo mật. Không được cho phép request không xác thực chỉ để duy trì availability.

## 12. Ví dụ: database dùng chung quá tải

Nhiều API cùng gọi database. Một truy vấn chậm làm connection pool đầy; request chờ connection, latency tăng và client retry. HPA tăng số API Pod nhưng tổng số connection pool tăng theo, làm database càng quá tải.

Biện pháp:

- Giới hạn pool tổng theo số replica tối đa.
- Đặt timeout khi lấy connection và timeout truy vấn.
- Dùng bulkhead hoặc semaphore cho nhóm query nặng.
- Dùng cache cho dữ liệu đọc phù hợp, có TTL và invalidation rõ ràng.
- Tách workload báo cáo/batch khỏi database giao dịch nếu có thể.
- Load shed hoặc rate limit operation không thiết yếu.
- Scale database hoặc read replica dựa trên metric phù hợp, không chỉ tăng API Pod.
- Theo dõi active connections, pool wait, query latency, lock wait, replication lag và error rate.

Khi database phục hồi, không mở lại toàn bộ traffic ngay lập tức nếu backlog lớn. Tăng tải dần, kiểm tra connection churn và giới hạn retry để tránh tái diễn quá tải.

## 13. Dependency failure runbook

Khi một dịch vụ dùng chung gặp sự cố, thực hiện theo thứ tự:

1. **Xác định dependency và triệu chứng:** lỗi DNS, connect, TLS, timeout, 429/5xx hay dữ liệu sai?
2. **Xác định blast radius:** consumer, namespace, zone, chức năng và nhóm người dùng bị ảnh hưởng.
3. **Đo mức độ:** request rate, error rate, latency, connection count, queue depth và retry volume.
4. **Ngăn khuếch đại:** giới hạn retry/concurrency, mở circuit, load shed hoặc giảm producer rate.
5. **Bảo vệ nghiệp vụ:** không retry side effect chưa rõ kết quả; dùng idempotency và tra cứu trạng thái.
6. **Chọn degraded mode:** giữ chức năng độc lập, tắt chức năng phụ hoặc dùng cache trong giới hạn được duyệt.
7. **Phục hồi dependency:** failover hoặc khôi phục theo runbook của chủ sở hữu dịch vụ.
8. **Phục hồi traffic từ từ:** đóng circuit theo half-open, tăng concurrency dần và theo dõi backlog.
9. **Đối soát dữ liệu:** kiểm tra giao dịch chưa xác định, message tồn đọng và thao tác có thể bị lặp.
10. **Đánh giá sau sự cố:** xác định điểm lỗi chung, retry amplification, capacity và thay đổi cần thiết.

Không scale tất cả consumer lên ngay khi dependency phục hồi. Một lượng lớn Pod vừa khởi động có thể tạo connection storm và làm dependency vừa hồi phục lại quá tải.

## 14. Metrics và tracing cho dependency graph

Theo dõi từng dependency ở cấp operation, không chỉ trạng thái Pod.

| Tín hiệu | Metric/field gợi ý | Ý nghĩa |
| --- | --- | --- |
| Availability | Success rate, error rate, status code | Dependency có đáp ứng được yêu cầu không |
| Latency | p50/p95/p99, timeout count | Dependency chậm tới mức nào |
| Saturation | Active connections, pool wait, thread usage, queue depth | Capacity đang cạn ở đâu |
| Retry | Attempts/request, retry rate, retry budget consumed | Consumer có khuếch đại tải không |
| Circuit breaker | State, open count, rejected calls, half-open success | Bảo vệ consumer có hoạt động không |
| Cache | Hit/miss, stale response, refill concurrency | Cache failure có đẩy tải xuống nguồn không |
| Queue | Backlog age, oldest message age, consumer lag | Công việc đang tích tụ tới mức nào |
| Business | Checkout success, payment outcome, order completion | Người dùng còn hoàn tất chức năng không |

Distributed tracing nên ghi span cho mỗi dependency call, bao gồm service name, operation, timeout, status và attempt number. Tránh ghi token, password hoặc dữ liệu nhạy cảm vào span/log. Dùng correlation ID để nối request qua gateway, API, broker và worker.

Alert nên gắn với SLO và ảnh hưởng người dùng. Một dependency có thể có CPU thấp nhưng latency cao do lock hoặc network; một Pod có thể Ready trong khi mọi request tới database đều timeout.

## 15. Kiểm thử khả năng chịu lỗi

Kiểm thử dependency failure giúp xác nhận timeout, circuit breaker và degraded mode thực sự hoạt động. Thực hiện trong môi trường lab/staging hoặc theo kế hoạch chaos engineering có giới hạn.

Các kịch bản nên thử:

- Dependency từ chối kết nối.
- DNS trả NXDOMAIN hoặc timeout.
- TCP connect thành công nhưng response chậm.
- Dependency trả 429/503 trong một khoảng thời gian.
- Database hết connection hoặc có lock contention.
- Message broker ngừng nhận message rồi phục hồi.
- Cache mất toàn bộ key nóng.
- Identity provider chậm trong khi token cũ vẫn còn hiệu lực.
- Một zone mất kết nối tới dependency.

Đo:

- Tỷ lệ request bị ảnh hưởng.
- Thời gian tới khi circuit mở.
- Số retry phát sinh.
- Thread/connection pool còn lại.
- Tác động tới service không liên quan.
- Thời gian phục hồi và tốc độ drain backlog.
- Tính đúng đắn dữ liệu sau khi retry hoặc failover.

Không tạo sự cố đồng thời trên nhiều dependency nếu chưa hiểu blast radius. Bắt đầu bằng một lỗi có phạm vi nhỏ, có điều kiện dừng và khả năng khôi phục rõ ràng.

## 16. Những lỗi thiết kế thường gặp

- **Mọi Pod dùng chung một dependency mà không có phương án thay thế:** replica nhiều nhưng điểm lỗi chung vẫn tồn tại.
- **Timeout quá dài:** request giữ tài nguyên và làm pool cạn.
- **Retry vô hạn hoặc đồng bộ:** tạo retry storm.
- **Retry thao tác không idempotent:** có thể ghi trùng, gửi tiền hoặc phát thông báo lặp.
- **Liveness kiểm tra dependency ngoài:** sự cố một dịch vụ làm nhiều Pod restart đồng loạt.
- **Readiness gộp mọi chức năng:** một dependency phụ lỗi làm toàn bộ API ngừng nhận traffic.
- **Autoscale consumer không giới hạn:** tăng kết nối tới dependency đang quá tải.
- **Không giới hạn queue:** backlog tiêu thụ storage và làm phục hồi kéo dài.
- **Fallback không có TTL hoặc policy:** phục vụ dữ liệu stale vô hạn hoặc bỏ qua kiểm tra bắt buộc.
- **Circuit breaker dùng một ngưỡng cho mọi operation:** chức năng ít quan trọng có thể làm ngắt chức năng quan trọng.
- **Không có bulkhead:** một dependency chậm chiếm hết worker/connection của ứng dụng.
- **Chỉ theo dõi Pod health:** không nhìn thấy latency, retry, backlog hoặc lỗi nghiệp vụ.
- **Khôi phục traffic quá nhanh:** dependency vừa phục hồi lại bị connection storm.

## 17. Checklist đánh giá dependency

- [ ] Dependency graph có liệt kê cả phụ thuộc trực tiếp và gián tiếp chưa?
- [ ] Đã xác định owner, endpoint, giao thức, xác thực và SLO của từng dependency chưa?
- [ ] Đã đánh giá blast radius theo consumer, chức năng, zone và người dùng chưa?
- [ ] Dependency nào thiết yếu cho mọi request, dependency nào chỉ phục vụ chức năng phụ?
- [ ] Timeout có nằm trong deadline tổng thể và được truyền xuống các hop không?
- [ ] Retry có giới hạn, backoff, jitter và retry budget không?
- [ ] Thao tác có side effect có idempotency key và cách tra cứu trạng thái không?
- [ ] Connection pool, thread pool và concurrency có giới hạn tổng theo số replica không?
- [ ] Có circuit breaker và bulkhead cho dependency có rủi ro cao không?
- [ ] Có backpressure, queue limit và load shedding không?
- [ ] Fallback/cache có giới hạn stale time và được nghiệp vụ chấp nhận không?
- [ ] Readiness chỉ xét dependency thiết yếu; liveness có độc lập với dịch vụ ngoài không?
- [ ] DNS, Service discovery, NetworkPolicy và endpoint được kiểm tra riêng không?
- [ ] Có metrics/traces theo dependency và correlation ID không?
- [ ] Có runbook giảm tải, failover, phục hồi traffic và đối soát dữ liệu không?
- [ ] Đã diễn tập dependency outage và kiểm tra service không liên quan có bị ảnh hưởng không?

## 18. Bài thực hành

### Bài 1: Vẽ dependency graph

Chọn một ứng dụng gồm API, database, cache, broker và identity provider. Vẽ quan hệ gọi trực tiếp/gián tiếp, đánh dấu dependency dùng chung và xác định chức năng nào bị ảnh hưởng nếu từng thành phần lỗi.

Trả lời: Dependency nào có blast radius lớn nhất? Có chức năng nào vẫn có thể phục vụ mà không cần dependency đó không?

### Bài 2: Quan sát retry storm

Trong môi trường lab, cấu hình một service giả lập trả 503 và tạo nhiều client gọi đồng thời. So sánh retry cố định với exponential backoff có jitter và retry limit. Quan sát request rate, latency và thời gian dependency phục hồi.

### Bài 3: Thêm circuit breaker và bulkhead

Tách pool gọi recommendation khỏi pool gọi order database. Làm recommendation chậm và quan sát khả năng tạo đơn. Bổ sung circuit breaker và fallback cho recommendation.

### Bài 4: Mô phỏng cache failure

Xóa cache key nóng trong môi trường thử nghiệm. Đo database QPS trước và sau khi thêm request coalescing, TTL jitter và giới hạn refill concurrency.

### Bài 5: Kiểm thử degraded mode

Cho inventory service ngừng phản hồi. Xác định API nào vẫn có thể phục vụ, API nào cần trả lỗi và dữ liệu nào không được phép stale. Kiểm tra readiness, endpoint và business metrics.

## 19. Kết luận học tập

Người học nắm vững chủ đề khi có thể vẽ dependency graph, xác định blast radius của một dịch vụ dùng chung, giải thích cách timeout/retry/connection pool làm sự cố lan rộng và chọn được cơ chế bảo vệ phù hợp. Trong Kubernetes, cần phân biệt trạng thái Pod với khả năng hoạt động của dependency; readiness có thể điều tiết traffic nhưng không thay thế circuit breaker, backpressure hay kiểm chứng nghiệp vụ. Mục tiêu là giới hạn sự cố trong phạm vi nhỏ nhất, giữ các chức năng độc lập tiếp tục phục vụ và phục hồi traffic có kiểm soát khi dependency trở lại.
