# Đánh giá tác động dây chuyền khi một thành phần bị chậm hoặc mất kết nối

Một dịch vụ hiếm khi hoạt động độc lập. API, cơ sở dữ liệu, broker, dịch vụ định danh, hệ thống thanh toán, DNS, mạng và nhà cung cấp bên ngoài cùng tham gia tạo nên một hành trình nghiệp vụ. Khi một thành phần bị chậm hoặc mất kết nối, ảnh hưởng có thể vượt khỏi ranh giới của chính thành phần đó: request chờ lâu hơn, thread và connection bị giữ, retry làm tăng tải, hàng đợi tích tụ, các dịch vụ phụ thuộc cũng suy giảm. Operational Readiness Review (ORR) cần đánh giá được chuỗi ảnh hưởng này trước khi đưa dịch vụ vào production.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, đánh giá kiến trúc và phụ thuộc giúp trả lời những câu hỏi vận hành quan trọng: thành phần nào là thiết yếu, lỗi ở đâu có thể lan đến hành trình nào, nhóm có thể phát hiện và cô lập ảnh hưởng ra sao, và có thể khôi phục dịch vụ trong giới hạn đã cam kết hay không. Sơ đồ kiến trúc chỉ là điểm bắt đầu. Cần kết hợp luồng request thực tế, cấu hình timeout/retry, giới hạn tài nguyên, dữ liệu telemetry, kịch bản lỗi và kết quả diễn tập để có kết luận đáng tin cậy.

## 1. Tác động dây chuyền là gì?

Tác động dây chuyền (cascading failure) xảy ra khi sự cố hoặc suy giảm của một thành phần làm giảm khả năng phục vụ của các thành phần khác, khiến phạm vi hoặc mức độ ảnh hưởng tăng dần. Thành phần ban đầu có thể vẫn hoạt động nhưng phản hồi quá chậm; các caller chờ kết quả, giữ tài nguyên và phát sinh thêm request. Khi nhiều caller cùng làm như vậy, hệ thống có thể cạn thread, connection, bộ nhớ hoặc worker, rồi tiếp tục làm hỏng các thành phần vốn ban đầu vẫn khỏe mạnh.

Phân biệt ba trạng thái:

- **Chậm (degraded/slow):** Thành phần vẫn phản hồi nhưng latency tăng, throughput giảm hoặc tỷ lệ timeout tăng. Đây là trạng thái dễ bị đánh giá thấp vì health check đơn giản có thể vẫn báo healthy.
- **Mất kết nối (unreachable/disconnected):** Caller không thể thiết lập hoặc duy trì kết nối do lỗi mạng, DNS, TLS, firewall, service discovery, quá tải hoặc thành phần đích ngừng hoạt động.
- **Ngừng phục vụ (unavailable):** Thành phần không đáp ứng chức năng hoặc không thể cung cấp kết quả hợp lệ, dù tiến trình có thể vẫn chạy.

Một thành phần có thể chuyển qua lại giữa các trạng thái. Ví dụ, database quá tải làm truy vấn chậm; connection pool đầy khiến API timeout; client retry làm request tăng; database càng quá tải và cuối cùng không thể phục vụ. Nếu chỉ theo dõi tiến trình còn sống, nhóm có thể không phát hiện được sự suy giảm cho đến khi người dùng bị ảnh hưởng.

Tác động dây chuyền không chỉ là lỗi kỹ thuật. Nó có thể làm khách hàng không hoàn tất giao dịch, dữ liệu không được đồng bộ, nhân viên không thể xử lý công việc, hoặc nhóm vận hành mất khả năng quan sát và điều khiển hệ thống. Vì vậy, cần mô tả hậu quả theo hành trình nghiệp vụ và thời gian, không chỉ theo số lượng pod hoặc mã HTTP.

## 2. Lập bản đồ kiến trúc và phụ thuộc thực tế

Trước khi phân tích sự cố, hãy xác định các thành phần tham gia vào hành trình quan trọng. Một dependency map hữu ích thể hiện:

- Thành phần cung cấp chức năng và thành phần tiêu thụ chức năng đó.
- Chiều gọi hoặc chiều dữ liệu, giao thức và loại tương tác.
- Phụ thuộc đồng bộ và bất đồng bộ.
- Ranh giới sở hữu: nhóm nội bộ, nền tảng dùng chung hay nhà cung cấp bên ngoài.
- Điểm quan sát, giới hạn tài nguyên và cơ chế xử lý lỗi.
- Hành trình nghiệp vụ bị ảnh hưởng nếu phụ thuộc suy giảm.

Không nên chỉ dùng sơ đồ deployment để mô tả phụ thuộc. Hai service chạy trên hai cụm khác nhau vẫn có thể cùng phụ thuộc một DNS, một identity provider, một vùng mạng hoặc một database. Một job không nằm trên request path nhưng có thể tiêu thụ chung connection pool hoặc worker với API trực tiếp. Những phụ thuộc dùng chung như vậy thường tạo ra blast radius lớn hơn dự kiến.

### Phân loại phụ thuộc

| Loại phụ thuộc | Ví dụ | Điều cần làm rõ |
|---|---|---|
| Runtime đồng bộ | HTTP/gRPC API, truy vấn database, gọi dịch vụ định danh | Timeout, retry, connection pool, latency budget và fallback |
| Bất đồng bộ | Message broker, event stream, task queue | Durability, backlog, consumer lag, replay, dead-letter queue và idempotency |
| Hạ tầng dùng chung | DNS, mạng, load balancer, service mesh, storage, compute | Failure domain, giới hạn dùng chung, redundancy và cách phát hiện |
| Bảo mật và danh tính | Identity provider, secret manager, KMS, certificate authority | Hành vi khi token/certificate hết hạn, cache, quyền khẩn cấp và rotation |
| Dữ liệu và lưu trữ | Database, cache, object storage, search index | Tính nhất quán, stale data, failover, backup và khả năng khôi phục |
| Bên ngoài | Payment gateway, email/SMS provider, SaaS API | SLA/giới hạn nhà cung cấp, rate limit, timeout, phương án thay thế và liên hệ hỗ trợ |
| Vận hành | Monitoring, alerting, deployment control plane, artifact registry | Nếu mất công cụ vận hành thì phát hiện, triển khai hoặc rollback bằng cách nào |

Với mỗi phụ thuộc, ghi rõ owner và cách liên hệ. Một dependency không có owner hoặc không có thông tin hỗ trợ là rủi ro vận hành, ngay cả khi hiện tại nó hoạt động ổn định.

### Xác định phụ thuộc trực tiếp và gián tiếp

Phụ thuộc trực tiếp là thành phần dịch vụ gọi hoặc sử dụng ngay. Phụ thuộc gián tiếp nằm phía sau một thành phần trung gian. Ví dụ, Order API gọi Inventory API; Inventory API lại truy vấn database và gọi Identity Service. Khi Identity Service chậm, Order API có thể bị ảnh hưởng dù không gọi identity trực tiếp.

Sơ đồ cần thể hiện ít nhất các đường đi quan trọng. Với kiến trúc lớn, có thể lập bản đồ theo từng hành trình và phân rã dần đến các phụ thuộc kỹ thuật. Tránh vẽ tất cả thành phần vào một sơ đồ khổng lồ khiến người đọc không nhận ra critical path.

~~~mermaid
flowchart LR
    U[Khách hàng] --> W[Web / Mobile]
    W --> O[Order API]
    O --> I[Inventory API]
    O --> P[Payment API]
    O --> D[(Order Database)]
    O --> B[Event Broker]
    B --> F[Fulfillment Service]
    I --> ID[Identity Provider]
    P --> PG[Payment Gateway]
    F --> N[Notification Provider]
~~~

Sơ đồ minh họa một luồng đơn hàng. Khi đánh giá hệ thống thực tế, cần bổ sung hướng dữ liệu, ranh giới sở hữu, timeout, retry, pool, queue, failure domain và các thành phần dùng chung.

## 3. Xác định critical path, blast radius và mức độ quan trọng

Critical path là chuỗi bước mà hành trình nghiệp vụ cần hoàn thành để tạo ra kết quả mong muốn. Một phụ thuộc nằm trên critical path thường có thể trực tiếp chặn hành trình. Một phụ thuộc ngoài critical path vẫn có thể gây ảnh hưởng nếu dùng chung tài nguyên hoặc xử lý tác vụ hậu kỳ thiết yếu.

Blast radius là phạm vi người dùng, chức năng, dữ liệu hoặc hệ thống bị ảnh hưởng khi một thành phần lỗi. Để ước lượng blast radius, hãy xem:

1. Có bao nhiêu dịch vụ và consumer phụ thuộc vào thành phần?
2. Thành phần có được dùng chung giữa nhiều sản phẩm, vùng hoặc tenant không?
3. Request có đi qua thành phần trong mọi trường hợp hay chỉ một số tính năng?
4. Lỗi có làm mất dữ liệu, tạo dữ liệu sai, trì hoãn xử lý hay chỉ giảm trải nghiệm?
5. Có thể cô lập tenant, route, vùng hoặc loại request bị ảnh hưởng không?
6. Khi khôi phục, backlog hoặc retry có tạo ra đợt tải thứ hai không?

Đánh giá mức quan trọng của phụ thuộc không chỉ dựa vào số lượng kết nối. Một dependency có ít caller nhưng nằm trên hành trình thanh toán có thể quan trọng hơn một dịch vụ được nhiều hệ thống gọi nhưng có cache và phương án thay thế. Hãy kết hợp vai trò trong hành trình, mức ảnh hưởng, khả năng thay thế, thời gian phục hồi và độ không chắc chắn.

### Mẫu bảng phụ thuộc

| Thành phần | Quan hệ với dịch vụ | Hành trình bị ảnh hưởng | Mức quan trọng | Owner / hỗ trợ |
|---|---|---|---|---|
| Inventory API | Đồng bộ, kiểm tra tồn kho | Đặt hàng | Cao nếu không thể xác nhận tồn kho | Nhóm Inventory |
| Payment Gateway | Bên ngoài, xác nhận giao dịch | Thanh toán | Cao; cần tránh giao dịch không rõ kết quả | Nhà cung cấp thanh toán |
| Order Database | Lưu trạng thái đơn | Đặt hàng, tra cứu | Rất cao; ảnh hưởng tính toàn vẹn | Nhóm Data Platform |
| Event Broker | Bất đồng bộ, chuyển giao đơn | Thực hiện đơn | Cao; có thể trễ nếu backlog tăng | Nhóm Messaging |
| Notification Provider | Gửi email/SMS | Thông báo trạng thái | Có thể trung bình nếu thông báo được trì hoãn | Nhóm tích hợp |

Mức quan trọng trong bảng là ví dụ, phải được xác nhận dựa trên hành trình và chính sách thực tế. Không nên coi notification luôn ít quan trọng: trong một số dịch vụ, thông báo là kênh xác nhận giao dịch hoặc cảnh báo an toàn.

## 4. Các cơ chế khiến lỗi lan truyền

Hiểu cơ chế lan truyền giúp nhóm xác định đúng điểm cần kiểm soát. Một sự cố thường kết hợp nhiều cơ chế thay vì chỉ có một nguyên nhân.

### Latency tăng làm cạn tài nguyên caller

Khi một request chờ dependency lâu hơn, thread hoặc event loop, connection, memory và request slot có thể bị giữ lâu hơn. Theo định luật Little, với lưu lượng ổn định, số request đồng thời tăng theo throughput nhân với thời gian xử lý trung bình. Nếu latency tăng nhiều lần mà lưu lượng không đổi, số request đang chờ cũng tăng, làm pool hoặc giới hạn concurrency bị đầy.

Ví dụ, Order API thường xử lý một request trong 100 ms nhưng Inventory API bắt đầu phản hồi trong 4 giây. Request handler của Order API phải chờ lâu hơn; nếu connection pool hoặc worker pool có giới hạn nhỏ, các request mới có thể bị xếp hàng hoặc từ chối dù Order API không có lỗi nội bộ.

### Timeout không đồng nhất làm request chờ quá lâu

Timeout ở client, gateway, service và database cần được cấu hình theo một ngân sách thời gian nhất quán. Nếu gateway timeout sau 2 giây nhưng service tiếp tục chờ dependency 10 giây, công việc phía sau vẫn giữ tài nguyên sau khi client đã bỏ cuộc. Ngược lại, timeout quá ngắn có thể cắt request hợp lệ trong thời điểm tải cao.

Với một request đi qua nhiều dependency tuần tự, tổng latency có thể là tổng thời gian các bước cộng với overhead. Mỗi dependency cần có budget phù hợp với deadline tổng thể. Với lời gọi song song, thời gian hoàn tất thường bị chi phối bởi nhánh chậm nhất và cách tổng hợp kết quả.

### Retry tạo ra tải khuếch đại

Retry có thể giúp vượt qua lỗi tạm thời, nhưng khi nhiều client retry đồng thời, tải lên dependency tăng đúng lúc dependency đang yếu. Nếu retry ở nhiều tầng, một request bên ngoài có thể tạo ra nhiều request nội bộ. Ví dụ ba tầng đều retry hai lần có thể tạo tối đa nhiều lần số lần gọi ban đầu, tùy cách triển khai.

Retry không giới hạn, retry ngay lập tức hoặc retry cho lỗi không thể khắc phục có thể biến sự cố ngắn thành outage diện rộng. Chỉ retry lỗi có khả năng tạm thời, giới hạn số lần, dùng exponential backoff có jitter, có retry budget và tôn trọng deadline còn lại. Với thao tác ghi, cần idempotency key hoặc cơ chế bảo đảm xử lý trùng an toàn.

### Queue và worker bị nghẽn

Trong kiến trúc bất đồng bộ, consumer xử lý chậm hơn tốc độ producer tạo dữ liệu khiến backlog tăng. Nếu queue không có giới hạn hoặc retention phù hợp, backlog có thể tiêu thụ storage, làm tăng thời gian xử lý và khiến sự kiện hết hạn. Khi consumer phục hồi, xử lý backlog quá nhanh có thể gây tải đột biến lên database hoặc downstream.

Theo dõi queue depth cùng với tuổi của message lâu nhất, consumer lag, tốc độ vào/ra và tỷ lệ dead-letter. Chỉ nhìn số lượng message có thể bỏ qua tình trạng queue nhỏ nhưng chứa một số message đã chờ quá lâu.

### Connection pool và giới hạn tài nguyên dùng chung

Một dependency chậm có thể giữ connection lâu hơn, làm pool cạn. Các request không liên quan nhưng dùng chung pool cũng bị chặn. Tình huống tương tự xảy ra với thread pool, file descriptor, CPU, memory, ephemeral port hoặc giới hạn API của nhà cung cấp.

Bulkhead giúp tách pool hoặc concurrency theo dependency, tenant hay loại công việc để một nhóm request không chiếm hết tài nguyên của nhóm khác. Tuy nhiên, chia pool quá nhỏ có thể gây từ chối sớm; cần chọn giới hạn dựa trên tải, latency và năng lực thực tế.

### Failover làm tăng tải lên phần còn lại

Khi một replica hoặc vùng lỗi, lưu lượng được chuyển sang các replica còn sống. Nếu hệ thống đã hoạt động gần hết capacity, phần còn lại có thể quá tải và lần lượt lỗi. Đây là lý do cần kiểm thử tình huống mất một phần capacity, không chỉ kiểm thử tải bình thường.

Failover cũng có thể tạo split-brain, mất dữ liệu hoặc ghi trùng nếu cơ chế leader election, fencing và tính nhất quán không được thiết kế đúng. Không giả định rằng có nhiều replica đồng nghĩa failover an toàn.

### Retry storm sau khi phục hồi

Khi dependency vừa hoạt động trở lại, hàng nghìn request đang chờ hoặc retry có thể cùng đổ về. Nếu không có ramp-up, rate limit hoặc giới hạn concurrency, dependency lại quá tải. Kế hoạch khôi phục phải tính cả giai đoạn hồi phục, không chỉ thời điểm phát hiện lỗi.

## 5. Phân tích riêng hai tình huống: chậm và mất kết nối

### Khi dependency bị chậm

Hãy kiểm tra:

- Latency p50/p95/p99 thay đổi thế nào, ở endpoint hoặc operation nào?
- Caller có timeout đúng deadline hay tiếp tục giữ tài nguyên sau khi caller bên ngoài đã bỏ cuộc?
- Request concurrency, queue, thread pool và connection pool có tăng bất thường không?
- Retry có tăng, có retry nhiều tầng hoặc đồng bộ theo chu kỳ không?
- Có thể trả dữ liệu cache/stale, giảm tính năng không thiết yếu hoặc giới hạn tải không?
- Chỉ một tenant, vùng hoặc loại request bị ảnh hưởng hay toàn bộ dịch vụ?

Chậm thường cần biện pháp degrade có kiểm soát: giới hạn concurrency, timeout phù hợp, circuit breaker, bulkhead, cache có quy tắc freshness hoặc tắt tính năng phụ. Fallback phải đúng ngữ nghĩa nghiệp vụ. Ví dụ, hiển thị trạng thái tồn kho cũ có thể chấp nhận trong một số trang danh mục, nhưng dùng dữ liệu tồn kho cũ để xác nhận một đơn hàng có thể tạo oversell.

### Khi dependency mất kết nối

Hãy phân biệt nguyên nhân:

- DNS không phân giải được hoặc service discovery trả endpoint cũ.
- Kết nối TCP không thiết lập được, bị reset hoặc bị firewall chặn.
- TLS handshake, certificate hoặc mTLS thất bại.
- Endpoint không tồn tại, load balancer lỗi hoặc toàn bộ replica không khỏe.
- Credential hết hạn, token không được cấp hoặc quyền bị thu hồi.
- Dependency bị dừng, quá tải hoặc giới hạn rate/connections.

Mỗi loại nguyên nhân cần cách chẩn đoán khác nhau. Không nên kết luận mọi lỗi kết nối đều là “service down”. Telemetry cần ghi được endpoint hoặc dependency đích, loại lỗi, thời gian kết nối, thời gian xử lý, retry count và trace context mà không làm lộ secrets hay dữ liệu nhạy cảm.

Khi dependency không thể truy cập, cần xác định hành vi của từng loại request: từ chối nhanh, xếp hàng, dùng cache, chuyển sang provider dự phòng hay tiếp tục với tính năng suy giảm. Không phải chức năng nào cũng có fallback an toàn. Với thao tác ghi tiền hoặc thay đổi trạng thái, phản hồi “không rõ kết quả” cần có quy trình đối soát thay vì tự động gửi lại vô hạn.

## 6. Các mẫu kiểm soát để hạn chế lan truyền

Không có một cơ chế duy nhất giải quyết mọi lỗi. Cần kết hợp phòng ngừa, phát hiện, cô lập, suy giảm có kiểm soát và khôi phục.

| Cơ chế | Mục đích | Điều cần xác minh |
|---|---|---|
| Timeout / deadline | Giới hạn thời gian chờ và giữ tài nguyên | Timeout các tầng phù hợp với deadline tổng, request dừng đúng cách |
| Retry có kiểm soát | Vượt qua lỗi tạm thời | Chỉ retry lỗi phù hợp, có backoff/jitter, retry budget và idempotency |
| Circuit breaker | Ngừng gọi dependency đang lỗi trong một khoảng thời gian | Ngưỡng mở/đóng, half-open probe, metric và hành vi fallback |
| Bulkhead | Cô lập tài nguyên giữa các dependency hoặc loại request | Pool/concurrency tách biệt, giới hạn và hành vi khi pool đầy |
| Rate limiting | Giới hạn lưu lượng vào hoặc ra | Key theo tenant/client, phản hồi quá giới hạn và bảo vệ downstream |
| Backpressure | Báo caller giảm tốc khi hệ thống không theo kịp | Producer/consumer điều chỉnh tốc độ, không tích tụ vô hạn |
| Bounded queue | Giới hạn backlog và bộ nhớ/storage | Capacity, retention, overflow policy và cảnh báo tuổi message |
| Load shedding | Từ chối sớm công việc ít ưu tiên để giữ năng lực cho critical path | Ưu tiên nghiệp vụ, phản hồi rõ và tránh bỏ công việc quan trọng |
| Cache/fallback | Giảm phụ thuộc hoặc duy trì chức năng giới hạn | Freshness, stale policy, tính nhất quán và điều kiện không được fallback |
| Redundancy/failover | Tiếp tục phục vụ khi một instance/zone/provider lỗi | Failure domain, capacity còn lại, fencing, dữ liệu và failback |
| Graceful degradation | Duy trì phần chức năng quan trọng | Danh sách chức năng có thể tắt, hành vi UI/API và thông báo cho người dùng |
| Idempotency/deduplication | Ngăn xử lý trùng khi retry hoặc replay | Key, thời gian lưu, phạm vi duy nhất và cách đối soát |

### Timeout và deadline

Đặt deadline ở ranh giới request và truyền thời gian còn lại xuống các lời gọi nội bộ nếu framework hỗ trợ. Không để mỗi tầng tự đặt timeout dài hơn tổng thời gian mà người dùng chấp nhận. Khi deadline hết, hủy công việc có thể hủy và giải phóng tài nguyên. Với thao tác không thể hủy an toàn, phải có cơ chế theo dõi kết quả và đối soát.

### Retry với backoff và jitter

Một chiến lược thường dùng là tăng dần khoảng chờ giữa các lần thử và thêm jitter để các client không retry cùng thời điểm. Retry phải có giới hạn và chỉ áp dụng cho lỗi có khả năng tạm thời. Không retry lỗi validation, quyền truy cập sai hoặc thao tác ghi chưa có idempotency. Cần tránh retry ở mọi tầng cùng lúc vì hiệu ứng nhân tải.

### Circuit breaker và bulkhead

Circuit breaker có thể mở khi tỷ lệ lỗi hoặc timeout vượt ngưỡng, ngăn caller tiếp tục tạo tải lên dependency. Sau thời gian chờ, một số probe được phép thử lại ở trạng thái half-open. Ngưỡng cần tránh quá nhạy gây mở mạch liên tục hoặc quá chậm khiến caller cạn tài nguyên trước khi mở.

Bulkhead tách giới hạn tài nguyên cho các dependency hoặc loại request. Ví dụ, lời gọi đến hệ thống thông báo không được chiếm hết worker phục vụ đặt hàng. Khi một pool đầy, hệ thống từ chối có kiểm soát hoặc xếp hàng trong giới hạn thay vì làm nghẽn mọi request.

### Backpressure và hàng đợi có giới hạn

Producer cần biết khi consumer không thể xử lý kịp. Có thể giảm tốc, tạm dừng nhận, từ chối request hoặc đưa vào queue có giới hạn. Xác định chính sách khi queue đầy: từ chối, lưu bền vững, chuyển dead-letter hay bỏ loại sự kiện không thiết yếu. Không tự động bỏ sự kiện quan trọng mà không có cơ chế đối soát.

### Fallback và graceful degradation

Fallback phải giữ đúng hợp đồng và ý nghĩa nghiệp vụ. Một số lựa chọn:

- Trả dữ liệu cache với timestamp và thông tin stale nếu nghiệp vụ cho phép.
- Ẩn hoặc tạm tắt tính năng không thiết yếu.
- Xếp công việc vào queue bền vững và thông báo xử lý chậm.
- Trả lỗi có thể retry ở phía client với hướng dẫn rõ ràng.
- Chuyển sang provider dự phòng nếu dữ liệu, bảo mật và tính nhất quán được bảo đảm.

Không trả kết quả giả như thành công khi công việc chưa được thực hiện. Không dùng cache cũ để xác nhận giao dịch nếu tính chính xác hiện thời là bắt buộc.

## 7. Thiết kế hành vi cho phụ thuộc đồng bộ và bất đồng bộ

### Luồng đồng bộ

Với HTTP/gRPC hoặc truy vấn database, request thường chờ kết quả trực tiếp. Cần kiểm tra deadline tổng, timeout theo dependency, concurrency, pool, retry và fallback. Một luồng có nhiều lời gọi tuần tự phải chia ngân sách latency cho từng bước. Một lời gọi song song phải xử lý trường hợp một nhánh chậm trong khi các nhánh khác đã hoàn tất.

Ví dụ, checkout gọi Inventory, Pricing và Payment. Nếu Inventory chậm, hệ thống có thể không nên giữ request vô hạn. Tuy nhiên, nếu Payment đã nhận giao dịch nhưng response bị mất, việc retry phải dựa trên idempotency key và quy trình truy vấn trạng thái giao dịch để tránh trừ tiền hai lần.

### Luồng bất đồng bộ

Với message broker hoặc queue, producer và consumer tách rời theo thời gian nhưng vẫn có phụ thuộc về schema, durability, throughput và vận hành. Cần xác định:

- Ai sở hữu topic/queue, schema và retention?
- Message được xác nhận khi nào: khi nhận, khi lưu bền vững hay sau khi xử lý?
- Consumer có thể xử lý lặp không; idempotency key hoặc deduplication được giữ bao lâu?
- Backlog tối đa và message age nào còn phù hợp với yêu cầu nghiệp vụ?
- Dead-letter queue được theo dõi và xử lý bởi ai?
- Khi replay, có giới hạn tốc độ để không gây quá tải downstream không?
- Nếu broker mất kết nối, producer dừng, buffer hay ghi vào outbox?

Transactional outbox có thể giúp đồng bộ việc ghi dữ liệu nghiệp vụ với việc phát sự kiện: ứng dụng ghi trạng thái và bản ghi outbox trong cùng transaction, sau đó publisher chuyển sự kiện sang broker. Cơ chế này không tự loại bỏ duplicate; consumer vẫn cần idempotency và quy trình xử lý sự kiện lặp.

### Ví dụ luồng lỗi bất đồng bộ

Giả sử Order API ghi đơn thành công nhưng broker tạm thời không khả dụng. Nếu ứng dụng chỉ ghi database rồi cố gửi message một lần, sự kiện có thể bị mất. Nếu retry không giới hạn, thread và connection có thể bị giữ. Một thiết kế có outbox, retry có backoff, cảnh báo tuổi bản ghi chưa phát và consumer idempotent giúp hệ thống tiếp tục an toàn hơn. ORR cần bằng chứng rằng backlog có thể được phát lại, được xử lý đúng thứ tự khi cần và không tạo đơn hoặc tác vụ trùng.

## 8. Đánh giá lỗi của thành phần dùng chung và failure domain

Một thành phần dùng chung có thể tạo blast radius rộng. Ví dụ, nhiều service phụ thuộc cùng DNS resolver, secret manager hoặc identity provider. Nếu dependency này lỗi, các service có thể đồng loạt mất khả năng thiết lập kết nối hoặc xác thực, dù từng service có nhiều replica.

Hãy xác định failure domain:

- **Process/container:** Một tiến trình hoặc pod lỗi.
- **Node/host:** Máy chủ hoặc worker node lỗi.
- **Zone/rack:** Một vùng hạ tầng hoặc nhóm mạng lỗi.
- **Region:** Một vùng địa lý hoặc control plane lỗi.
- **Network/DNS/identity:** Dịch vụ nền tảng dùng chung bị lỗi.
- **Provider/account/quota:** Nhà cung cấp, tài khoản hoặc giới hạn dùng chung bị ảnh hưởng.
- **Data/control plane:** Hệ thống quản lý cấu hình, điều phối hoặc dữ liệu trung tâm lỗi.

Redundancy chỉ có ý nghĩa khi các bản sao không cùng chịu một nguyên nhân lỗi. Hai replica ở hai zone vẫn có thể phụ thuộc cùng một DNS, credential, KMS key hoặc quota. Cần xác định cả failure domain kỹ thuật lẫn ranh giới quản trị.

Với từng phụ thuộc dùng chung, hãy hỏi:

1. Có dự phòng thực sự độc lập không?
2. Dự phòng có đủ capacity khi nhận toàn bộ tải chuyển sang không?
3. Dữ liệu hoặc trạng thái có được đồng bộ và có nguy cơ split-brain không?
4. Cơ chế phát hiện và chuyển đổi có được kiểm thử không?
5. Nếu cả primary lẫn backup cùng lỗi, chức năng nào cần duy trì?
6. Nhóm nào có quyền và khả năng thực hiện failover/failback?

Không nên giả định nhà cung cấp có SLA đồng nghĩa ứng dụng sẽ tự phục hồi. SLA mô tả cam kết của nhà cung cấp theo điều kiện hợp đồng; kiến trúc và quy trình của dịch vụ vẫn cần xử lý timeout, giới hạn, thông báo và phục hồi.

## 9. Đo lường và quan sát tác động dây chuyền

Để phát hiện tác động trước khi người dùng báo lỗi, cần kết hợp chỉ số trải nghiệm, chỉ số thành phần và tín hiệu về tài nguyên.

### Chỉ số theo dõi quan trọng

| Nhóm | Chỉ số gợi ý | Tín hiệu cần chú ý |
|---|---|---|
| Trải nghiệm | Tỷ lệ hoàn thành hành trình, request success, latency p95/p99 | Người dùng thất bại hoặc phải chờ lâu |
| Dependency | Latency theo dependency, timeout, connection error, retry count | Một phụ thuộc bắt đầu suy giảm trước service chính |
| Tài nguyên caller | Active request, thread/worker saturation, connection pool usage, CPU/memory | Caller bị giữ tài nguyên và không nhận request mới |
| Queue | Depth, oldest message age, consumer lag, throughput vào/ra, DLQ | Backlog tích tụ hoặc xử lý không theo kịp |
| Resilience | Circuit state, rejected request, fallback count, shed load | Cơ chế cô lập hoặc degrade đang được kích hoạt |
| Hạ tầng | DNS error, TLS handshake, network retransmit, connection reset | Sự cố ở lớp kết nối hoặc nền tảng dùng chung |
| Khôi phục | Failover duration, replay rate, restore duration, duplicate count | Quá trình phục hồi có thể gây tác động thứ cấp |

Đặt metric theo từng dependency và theo từng hành trình. Một metric tổng hợp toàn service có thể che giấu việc chỉ một downstream chậm. Distributed tracing giúp xác định span nào chiếm thời gian và request đi qua thành phần nào, nhưng cần sampling, retention và bảo vệ dữ liệu phù hợp.

Log cần có correlation/trace ID, dependency name, operation, error class, timeout/retry count và thời gian kết nối/xử lý. Không ghi token, password, secret, dữ liệu thẻ hoặc payload nhạy cảm vào log. Thông tin định danh phải đủ để điều tra mà vẫn tuân thủ chính sách dữ liệu.

### Cảnh báo theo triệu chứng và nguyên nhân

Cảnh báo theo triệu chứng phản ánh người dùng hoặc hành trình bị ảnh hưởng, ví dụ tỷ lệ checkout thành công giảm. Cảnh báo theo nguyên nhân chỉ ra dependency timeout, pool saturation hoặc queue age tăng. Cả hai đều cần thiết:

- Cảnh báo triệu chứng giúp xác định tác động nghiệp vụ và kích hoạt ứng phó.
- Cảnh báo nguyên nhân giúp khoanh vùng thành phần gây ra vấn đề.

Tránh cảnh báo cho mọi lần retry hoặc mọi lỗi đơn lẻ nếu không có hành động tương ứng. Ưu tiên tín hiệu có mức ảnh hưởng, xu hướng và ngưỡng hành động rõ. Với dependency quan trọng, cảnh báo cần chỉ ra owner, runbook và bước kiểm tra đầu tiên.

## 10. Phân tích kịch bản lỗi và kiểm thử khả năng cô lập

Một dependency map chỉ có giá trị khi được dùng để kiểm tra kịch bản. Hãy chọn các tình huống dựa trên rủi ro và xác định:

- Thành phần bắt đầu lỗi và kiểu lỗi: chậm, mất kết nối, trả lỗi, dữ liệu sai hay quá tải.
- Hành trình và consumer có thể bị ảnh hưởng.
- Cơ chế bảo vệ nào phải kích hoạt.
- Metric/cảnh báo nào phải thay đổi và ai nhận được.
- Hành vi người dùng nhìn thấy.
- Điều kiện khôi phục, backlog hoặc request đang dở.
- Bằng chứng cần lưu sau thử nghiệm.

### Ma trận kịch bản mẫu

| Kịch bản | Tác động có thể xảy ra | Kiểm soát cần kiểm tra | Bằng chứng |
|---|---|---|---|
| Inventory API tăng latency | Order API giữ request, pool đầy, checkout chậm | Deadline, bulkhead, circuit breaker, fallback nghiệp vụ | Trace, pool metric, kết quả checkout và cảnh báo |
| Database mất kết nối | Request ghi/đọc thất bại, kết quả ghi có thể không rõ | Timeout, retry an toàn, failover, đối soát và recovery | Kết quả failover, tính toàn vẹn dữ liệu, thời gian phục hồi |
| Broker không khả dụng | Sự kiện chưa phát, outbox/backlog tăng | Durable outbox, retry có giới hạn, alert tuổi message | Outbox age, replay test, duplicate handling |
| Payment Gateway chậm | Không rõ giao dịch đã được xử lý hay chưa | Idempotency, query trạng thái, deadline và quy trình đối soát | Test timeout sau khi gateway nhận giao dịch |
| DNS hoặc identity provider lỗi | Nhiều service không kết nối/xác thực được | Cache có giới hạn, redundancy, token lifecycle, break-glass | Test phân giải/xác thực, log và quy trình escalation |
| Một zone mất | Replica còn lại nhận tải tăng | Capacity headroom, failover và giới hạn tải | Game day mất zone, latency và error rate |
| Consumer xử lý chậm | Queue tăng, dữ liệu đến muộn | Bounded queue, backpressure, scaling và DLQ | Message age, consumer lag, replay/rate limit |

### Thực hiện thử nghiệm an toàn

Fault injection hoặc game day có thể kiểm tra cách hệ thống phản ứng khi dependency chậm hoặc mất kết nối. Thử nghiệm cần có phạm vi, owner, thời gian, môi trường, giới hạn tác động, điều kiện dừng và phương án khôi phục. Bắt đầu ở môi trường kiểm thử đại diện; chỉ thử trong production khi có phê duyệt, kiểm soát và khả năng dừng rõ ràng.

Ví dụ các thử nghiệm:

- Thêm độ trễ có giới hạn vào một dependency và xác nhận deadline/circuit breaker hoạt động.
- Chặn kết nối từ một service đến một endpoint thử nghiệm và kiểm tra phản hồi, alert, retry và resource release.
- Dừng một consumer để quan sát queue age, backlog, cảnh báo và cách scale lại.
- Mô phỏng mất một replica hoặc zone trong môi trường phù hợp để kiểm tra capacity còn lại.
- Làm cho provider trả lỗi rate limit để xác nhận backoff và không tạo retry storm.

Không gây lỗi diện rộng hoặc phá hủy dữ liệu chỉ để chứng minh resilience. Mỗi thử nghiệm phải có giả thuyết, tiêu chí thành công, người giám sát và kế hoạch dừng. Nếu hệ thống không có đủ guardrail để thử an toàn, đó là một phát hiện cần được ghi nhận và xử lý.

## 11. Runbook khi dependency chậm hoặc mất kết nối

Runbook cần giúp người trực xác định tác động, cô lập vấn đề và phối hợp đúng owner. Hướng dẫn chung “kiểm tra service” không đủ để xử lý sự cố dây chuyền.

### Trình tự xử lý tham khảo

1. **Xác nhận triệu chứng:** Kiểm tra SLI hành trình, tỷ lệ lỗi, latency và thời điểm bắt đầu.
2. **Khoanh vùng dependency:** Dùng trace, metric theo dependency, log kết nối và dashboard của thành phần liên quan.
3. **Đánh giá blast radius:** Xác định consumer, tenant, vùng, chức năng và loại request bị ảnh hưởng.
4. **Ngăn lan truyền:** Kiểm tra retry, concurrency, pool và queue; áp dụng rate limit, load shedding, circuit breaker hoặc tắt tính năng theo runbook được phê duyệt.
5. **Phối hợp owner:** Gọi nhóm sở hữu dependency hoặc nhà cung cấp, cung cấp thời điểm, trace ID, error class và mức ảnh hưởng.
6. **Khôi phục có kiểm soát:** Chỉ mở lại lưu lượng hoặc replay backlog theo tốc độ giới hạn; theo dõi retry storm và tải downstream.
7. **Xác minh kết quả:** Kiểm tra SLI, dữ liệu, giao dịch đang dở, duplicate, queue age và phản hồi người dùng.
8. **Ghi nhận và học hỏi:** Lưu timeline, quyết định, tác động, bằng chứng và hành động phòng ngừa.

### Thông tin runbook cần có

| Trường | Nội dung |
|---|---|
| Điều kiện kích hoạt | Alert, SLI hoặc triệu chứng người dùng |
| Dependency liên quan | Tên, endpoint/service, owner và kênh liên hệ |
| Dấu hiệu xác nhận | Metric, trace, log và lỗi thường gặp |
| Phạm vi ảnh hưởng | Consumer, hành trình, vùng và dữ liệu có thể bị tác động |
| Biện pháp cô lập | Circuit breaker, rate limit, feature flag, route hoặc queue policy |
| Quyền thực hiện | Ai được phép thay đổi, giới hạn hoặc failover |
| Hành động phục hồi | Thứ tự khôi phục, ramp-up, replay và đối soát |
| Điều kiện dừng | Ngưỡng cần rollback hoặc escalation |
| Xác minh sau phục hồi | SLI, dữ liệu, backlog, giao dịch và thông báo |

Không nên đưa credential hoặc secret trực tiếp vào runbook. Hãy liên kết đến quy trình truy cập an toàn và xác nhận quyền truy cập của người trực trước khi bàn giao.

## 12. Bằng chứng cần có trong Operational Readiness Review

ORR cần chứng minh rằng nhóm hiểu phụ thuộc, biết tác động khi chúng lỗi và có khả năng kiểm soát tình huống. Tài liệu kiến trúc tĩnh là chưa đủ.

| Chủ đề | Bằng chứng cần xem | Câu hỏi đánh giá |
|---|---|---|
| Dependency map | Sơ đồ luồng, danh sách phụ thuộc, owner và failure domain | Có biết các phụ thuộc trực tiếp, gián tiếp và dùng chung không? |
| Critical path | Hành trình, request path, dữ liệu và điểm bắt buộc | Thành phần nào có thể chặn hành trình quan trọng? |
| Timeout/retry | Cấu hình thực tế, deadline, retry policy, idempotency | Có nguy cơ chờ vô hạn hoặc khuếch đại tải không? |
| Isolation | Circuit breaker, bulkhead, rate limit, bounded queue | Lỗi một dependency có làm cạn tài nguyên của service khác không? |
| Degradation/fallback | Hợp đồng API, cache policy, feature flag và hành vi UI | Fallback có giữ đúng ngữ nghĩa nghiệp vụ và dữ liệu không? |
| Capacity/failover | Kiểm thử tải, headroom, failover test và giới hạn quota | Phần còn lại có chịu được tải sau khi mất một failure domain không? |
| Async processing | Queue depth/age, DLQ, replay, outbox và deduplication | Backlog có thể tăng vô hạn hoặc replay gây duplicate không? |
| Observability | Dashboard, trace, log, alert test và owner | Có thể nhận ra thành phần gây lỗi và tác động người dùng không? |
| Incident readiness | Runbook, lịch trực, escalation và game day | Nhóm có thể cô lập và khôi phục theo trình tự đã thử không? |
| Recovery/data integrity | Restore, reconciliation, RTO/RPO nếu áp dụng | Sau phục hồi, dữ liệu và trạng thái giao dịch có nhất quán không? |

Mỗi bằng chứng cần đúng dịch vụ, phiên bản, môi trường và thời điểm. Nếu kiến trúc hoặc cấu hình thay đổi đáng kể sau khi kiểm thử, cần xác định phần bằng chứng nào phải làm lại.

### Tiêu chí sẵn sàng tối thiểu cho phụ thuộc quan trọng

Với mỗi dependency nằm trên critical path hoặc có blast radius lớn, nhóm cần:

- Owner và kênh hỗ trợ được xác nhận.
- Hành vi khi chậm, timeout và mất kết nối được mô tả.
- Giới hạn tài nguyên và chính sách retry được biết.
- Có cách phát hiện tác động đến hành trình.
- Có biện pháp cô lập hoặc quyết định rõ vì sao không cần.
- Có hành vi fallback/degradation phù hợp với nghiệp vụ.
- Có cách phục hồi, replay hoặc đối soát nếu dữ liệu/công việc bị gián đoạn.
- Có kết quả kiểm thử hoặc diễn tập tương xứng với mức rủi ro.

Nếu một dependency quan trọng không có owner, không có phương án khi lỗi hoặc chưa thể quan sát, ORR cần ghi nhận blocker/risk theo chính sách và chuyển đến người có thẩm quyền quyết định.

## 13. Ví dụ tổng hợp: Inventory API chậm làm checkout suy giảm

Giả sử checkout của một cửa hàng trực tuyến gọi Order API. Order API gọi Inventory API để xác nhận tồn kho và Payment API để xử lý thanh toán. Inventory API thường phản hồi trong 80 ms nhưng đột ngột tăng lên 5 giây.

**Giai đoạn đầu:** Inventory API vẫn trả kết quả nên health check báo healthy. Order API giữ các request chờ tồn kho. Active request và connection pool tăng, p95 của checkout tăng. Người dùng bắt đầu gửi lại yêu cầu vì giao diện phản hồi chậm.

**Giai đoạn lan truyền:** Client retry cùng lúc làm số request tăng. Một số retry xảy ra ở gateway và service layer, khiến một hành động của người dùng tạo nhiều lần gọi Inventory. Pool của Order API bị chiếm dụng, các request khác cũng chậm. Payment có thể đã xử lý một số giao dịch trong khi response tổng thể timeout, làm kết quả giao dịch trở nên không rõ đối với client.

**Tín hiệu cần quan sát:** Inventory latency p95/p99, timeout theo dependency, retry count, active request, pool utilization, checkout success rate, Payment transaction status và số yêu cầu chưa xác định kết quả.

**Biện pháp kiểm soát:** Deadline tổng cho checkout; timeout Inventory ngắn hơn deadline tổng; retry giới hạn với backoff/jitter và không retry thao tác ghi thiếu idempotency; bulkhead cho lời gọi Inventory; circuit breaker khi dependency suy giảm; thông báo người dùng rõ ràng khi chưa thể xác nhận tồn kho. Với Payment, dùng idempotency key và truy vấn trạng thái giao dịch trước khi thử lại.

**Khôi phục:** Khi Inventory ổn định, đóng circuit theo cơ chế half-open, tăng lưu lượng từ từ, theo dõi pool và retry. Đối soát các payment có kết quả không rõ, kiểm tra đơn trùng và xác minh trạng thái tồn kho. Không chỉ xác nhận rằng tất cả pod đã healthy.

ORR cho kịch bản này cần bằng chứng rằng nhóm đã thử tình huống Inventory chậm, quan sát được tác động, circuit breaker và bulkhead hoạt động, cảnh báo đến đúng người trực, và quy trình xử lý payment không tạo giao dịch trùng. Nếu chưa có bằng chứng cho các điểm này, sơ đồ kiến trúc đẹp hoặc test chức năng thành công không đủ để chứng minh readiness.

## 14. Mẫu hồ sơ phân tích phụ thuộc

Có thể dùng mẫu sau để ghi lại một dependency quan trọng và kịch bản lỗi. Điều chỉnh các trường theo kiến trúc và quy trình quản trị thực tế.

~~~yaml
dependency_assessment:
  service: "Order API"
  dependency:
    name: "Inventory API"
    type: "synchronous_http"
    owner: "Inventory team"
    critical_journeys:
      - "Checkout"
  contract:
    operation: "Check available stock"
    timeout_ms: 800
    retry:
      max_attempts: 2
      backoff: "exponential_with_jitter"
      idempotent: true
  failure_modes:
    - mode: "slow_response"
      impact: "Checkout latency tăng; request có thể giữ connection"
      controls:
        - "Deadline propagation"
        - "Bulkhead"
        - "Circuit breaker"
    - mode: "connection_lost"
      impact: "Không xác nhận được tồn kho"
      controls:
        - "Bounded retry"
        - "Fail fast"
        - "Clear user-facing response"
  observability:
    metrics:
      - "dependency_latency"
      - "dependency_timeout_rate"
      - "retry_count"
      - "checkout_success_rate"
    alert_owner: "Application on-call"
  recovery:
    runbook: "[liên kết runbook đã được xác nhận]"
    reconciliation: "Kiểm tra đơn đang ở trạng thái chưa xác định"
  evidence:
    - "Latency injection test"
    - "Circuit breaker test"
    - "Alert delivery test"
  open_risks:
    - "Xác nhận capacity khi mất một zone"
~~~

Các giá trị timeout, số lần retry và tên owner trong ví dụ không phải khuyến nghị mặc định. Cần xác định từ deadline nghiệp vụ, latency thực tế, năng lực hệ thống, chính sách của provider và kiểm thử. Không sao chép cấu hình mẫu vào production mà chưa đánh giá.

## 15. Những sai lầm thường gặp

**Chỉ lập sơ đồ service-to-service.** Sơ đồ bỏ qua DNS, identity, network, quota, secret manager hoặc connection pool dùng chung có thể đánh giá thấp blast radius. Bổ sung phụ thuộc hạ tầng, dữ liệu và vận hành.

**Chỉ kiểm tra dependency có hoạt động hay không.** Một dependency phản hồi thành công nhưng quá chậm vẫn có thể làm caller cạn tài nguyên. Theo dõi latency distribution, timeout và concurrency, không chỉ availability.

**Retry mọi lỗi.** Retry không giới hạn hoặc retry ở nhiều tầng tạo tải khuếch đại. Phân loại lỗi, giới hạn số lần, backoff/jitter, deadline và idempotency.

**Cho rằng có replica là đủ.** Replica có thể cùng failure domain hoặc không đủ capacity khi failover. Kiểm thử mất một phần capacity và xác minh dữ liệu, fencing cùng khả năng failback.

**Fallback trả dữ liệu sai ngữ nghĩa.** Dữ liệu cache cũ có thể phù hợp để hiển thị danh mục nhưng không phù hợp để xác nhận số dư hoặc tồn kho. Xác định rõ trường hợp được dùng stale data.

**Chỉ theo dõi queue depth.** Queue có thể nhỏ nhưng chứa message cũ. Theo dõi oldest message age, consumer lag, throughput và DLQ.

**Khôi phục toàn bộ tải ngay lập tức.** Sau khi dependency hồi phục, retry và backlog có thể tạo đợt quá tải mới. Ramp-up, rate limit và replay có kiểm soát.

**Runbook không chỉ ra quyền và owner.** Hướng dẫn không thể thực hiện nếu người trực thiếu quyền hoặc không biết gọi ai. Xác nhận quyền truy cập và diễn tập bàn giao.

**Dùng test chức năng để kết luận resilience.** Test thành công trên dependency khỏe không chứng minh hệ thống chịu được latency, connection loss hoặc partial failure. Cần kịch bản lỗi tương xứng với rủi ro.

## 16. Checklist kết thúc đánh giá tác động dây chuyền

Trước khi ORR kết luận dịch vụ sẵn sàng, hãy xác nhận:

- Dependency map bao gồm phụ thuộc trực tiếp, gián tiếp, dùng chung và bên ngoài.
- Critical path, blast radius, failure domain và owner đã được xác định.
- Đã phân tích riêng tình huống dependency chậm, mất kết nối và phục hồi.
- Timeout/deadline, retry, concurrency và connection pool có giới hạn phù hợp.
- Cơ chế circuit breaker, bulkhead, rate limit, backpressure hoặc load shedding được chọn theo rủi ro và đã kiểm chứng khi cần.
- Fallback/degradation giữ đúng ngữ nghĩa nghiệp vụ và không tạo dữ liệu sai.
- Queue có giới hạn; backlog, message age, DLQ, replay và duplicate được quản lý.
- Failover có đủ capacity, failure domain độc lập và quy trình failback an toàn.
- Dashboard, trace, log và cảnh báo cho biết cả triệu chứng người dùng lẫn nguyên nhân dependency.
- Runbook nêu owner, quyền thực hiện, biện pháp cô lập, phục hồi và xác minh dữ liệu.
- Kịch bản thử nghiệm có giả thuyết, tiêu chí thành công, giới hạn tác động và kết quả lưu vết.
- Các rủi ro chưa xử lý có owner, biện pháp, thời hạn và quyết định chấp nhận đúng thẩm quyền.

Nếu một thành phần quan trọng bị chậm hoặc mất kết nối, tổ chức cần biết ảnh hưởng lan đến đâu, cách ngăn sự cố lan rộng và cách khôi phục mà không tạo lỗi thứ cấp. Đánh giá được các câu hỏi này bằng bằng chứng thực tế giúp ORR đưa ra quyết định triển khai có cơ sở và giúp nhóm vận hành tiếp nhận dịch vụ với hiểu biết rõ về các phụ thuộc của nó.
