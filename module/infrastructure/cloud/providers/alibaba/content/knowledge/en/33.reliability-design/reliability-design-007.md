# Graceful degradation và ưu tiên chức năng cốt lõi

## 1. Graceful degradation là gì và vì sao cần thiết?

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học thiết kế và vận hành ứng dụng trên Alibaba Cloud với RAM, VPC, ECS, OSS, cơ sở dữ liệu, ACK, serverless, tích hợp sự kiện và khả năng giám sát, kiểm soát chi phí. Một ứng dụng có nhiều thành phần phụ thuộc có thể rơi vào tình huống: dịch vụ gợi ý sản phẩm chậm, hàng đợi xử lý nền tăng đột biến, Redis không sẵn sàng hoặc một node ACK gặp lỗi. Nếu mọi request đều chờ các thành phần yếu, lỗi nhỏ có thể lan sang chức năng chính.

**Graceful degradation (giảm cấp dịch vụ có kiểm soát)** là cách duy trì **những chức năng quan trọng nhất** khi một phần hệ thống suy yếu, bằng cách tạm thời giảm tính năng, giảm mức chi tiết, chuyển sang dữ liệu thay thế đã được xác định hợp lệ hoặc từ chối một phần lưu lượng với thông điệp minh bạch. Mục tiêu là bảo vệ **tính đúng đắn và độ sẵn sàng có ích**, chứ không chỉ cố trả HTTP 200.

Ví dụ một nền tảng thương mại điện tử:

- Khi **recommendation service** lỗi, trang sản phẩm vẫn hiển thị thông tin chính và bỏ phần "Có thể bạn thích".
- Khi pipeline phân tích hành vi bị chậm, đơn hàng vẫn được ghi bền vững; event analytics có thể được ghi vào hàng đợi có giới hạn để xử lý sau.
- Khi hệ thống gửi email hóa đơn gặp lỗi, thanh toán đã được xác nhận vẫn thành công, còn email được retry qua workflow bền vững.
- Khi **cơ sở dữ liệu đơn hàng** không thể bảo đảm ghi giao dịch, API phải từ chối thao tác đặt hàng và báo lỗi rõ ràng; **không được tạo cảm giác đã thanh toán thành công**.

Graceful degradation **không đồng nghĩa** với graceful shutdown (dừng tiến trình có trật tự), high availability (dự phòng), autoscaling hay disaster recovery. Chúng bổ sung cho nhau: degradation giữ trải nghiệm tối thiểu khi phụ thuộc suy yếu; các cơ chế khác giúp phân phối tải, mở rộng tài nguyên hoặc phục hồi điều kiện vận hành bình thường.

Sau bài học, người học có thể:

1. Phân cấp chức năng theo **giá trị nghiệp vụ, yêu cầu tính đúng đắn và phụ thuộc**.
2. Xác định điểm cần **fail-open** cho tiện ích tùy chọn và điểm phải **fail-closed** để bảo vệ dữ liệu/tiền/quyền truy cập.
3. Thiết kế các tầng giảm cấp, trigger, thời gian chờ, ngưỡng thoát và cơ chế tránh dao động liên tục.
4. Áp dụng timeout, retry có giới hạn, circuit breaker, bulkhead, load shedding, queue và fallback hợp lệ.
5. Ánh xạ giải pháp vào **MSE, ALB, ACK, CDN, ARMS, CloudMonitor, SLS** và ứng dụng Spring Boot trên Alibaba Cloud.
6. Kiểm thử failure injection, đo **SLI/SLO của luồng lõi** và viết runbook phục hồi.

## 2. Ưu tiên chức năng cốt lõi trước khi viết fallback

### 2.1. Chia nhóm theo tác động kinh doanh

Với một trang thương mại điện tử, có thể xây dựng ma trận:

| Mức | Chức năng | Độ quan trọng | Ứng xử khi thành phần phụ thuộc lỗi |
| --- | --- | --- | --- |
| **P0 – Bảo vệ tính đúng đắn và an toàn** | Xác thực, phân quyền, tính tiền, xác nhận thanh toán, chống ghi trùng | Không được tạo dữ liệu sai hoặc lộ thông tin | **Fail-closed** ở điểm không thể kiểm chứng; trả lỗi rõ ràng, không tự bỏ kiểm tra bảo mật |
| **P1 – Luồng nghiệp vụ cốt lõi** | Xem sản phẩm có thông tin còn hợp lệ, giỏ hàng, tạo đơn khi hệ thống giao dịch khỏe | Duy trì nếu có thể, với đầu vào hợp lệ | Ưu tiên CPU, connection pool và băng thông; từ chối có kiểm soát nếu dependency bắt buộc lỗi |
| **P2 – Chức năng hỗ trợ** | Gợi ý, đánh giá, tìm kiếm nâng cao, thống kê ít quan trọng | Có thể tắt tạm thời hoặc dùng dữ liệu stale trong giới hạn | Circuit breaker, fallback, giới hạn độ trễ và số request |
| **P3 – Tác vụ nền không khẩn** | Email tiếp thị, cập nhật dashboard phân tích, reindex, xuất báo cáo | Có thể dời hoặc giảm tần suất | Tạm dừng consumer/scheduler, queue có kiểm soát, xử lý bù sau |

**P0, P1, P2, P3 là phân loại do nhóm thiết kế**, không phải nhãn mặc định của Alibaba Cloud. Từng hệ thống có thể có ưu tiên khác: ở dịch vụ y tế, tra cứu dữ liệu cấp cứu là P0; trong hệ thống đặt vé, giữ chỗ có TTL có thể không được dùng dữ liệu stale.

### 2.2. Ba câu hỏi cho mỗi chức năng

1. **Nếu trả kết quả sai, hậu quả gì?** Lộ dữ liệu, ghi giao dịch kép, tính giá sai hoặc chỉ thiếu một banner quảng cáo?
2. **Nếu không trả kết quả, hậu quả gì?** Mất doanh thu trực tiếp, giảm trải nghiệm hay chỉ hoãn tác vụ báo cáo?
3. **Có đường thay thế được chứng minh an toàn không?** Cache với TTL/AAD phù hợp, dữ liệu tĩnh, queue bền vững hoặc thông báo "tạm chưa khả dụng"?

Ví dụ:

| Dependency | Request phụ thuộc | Có thể giảm cấp? | Điều kiện an toàn |
| --- | --- | --- | --- |
| Recommendation service | Xem trang sản phẩm | **Có** | Bỏ gợi ý; không đổi giá/tồn kho |
| CDN/OSS ảnh sản phẩm | Xem trang sản phẩm | **Có** | Hiện ảnh placeholder; không dùng ảnh lỗi làm căn cứ xác nhận hàng hóa |
| Dịch vụ đánh giá sản phẩm | Xem trang | **Có** | Ẩn đánh giá hoặc đánh dấu số liệu không cập nhật |
| RDS đơn hàng | Xem lịch sử đã lưu | **Có điều kiện** | Chỉ cache cho phép, không hiển thị sai tenant và phải nói rõ độ cũ |
| RDS đơn hàng | Tạo đơn hàng có ghi | **Không nếu không có đường ghi bền vững được thiết kế** | Báo tạm không nhận đơn; không giả thành công |
| Payment provider | Thanh toán | **Không thể tự giả kết quả** | Đánh dấu trạng thái chưa rõ, dùng idempotency và reconciliation |
| Identity provider | Xác thực/ủy quyền | **Không được bỏ qua** | Từ chối khi không thể xác minh, ngoại trừ phiên/token đã được thiết kế xác minh độc lập và còn hiệu lực |
| Email service | Gửi xác nhận sau giao dịch | **Có** | Ghi durable outbox/event trước, thông báo trạng thái gửi chậm |

Với các giao dịch tiền, tồn kho, phân quyền hoặc dữ liệu cá nhân, **cố hiển thị thành công bằng fallback sai còn nguy hiểm hơn báo lỗi tạm thời**.

## 3. Xác định ranh giới suy giảm trong kiến trúc Alibaba Cloud

### 3.1. Ví dụ kiến trúc

Giả sử ứng dụng Spring Boot phục vụ checkout trên ACK, phía trước có WAF và Application Load Balancer (ALB), sử dụng RDS MySQL lưu đơn hàng, OSS lưu hình ảnh/hóa đơn, ApsaraDB for Redis làm cache, một dịch vụ gợi ý sản phẩm và Message Queue để xử lý tác vụ nền. Các thành phần này chỉ là **kiến trúc tham khảo**, không bắt buộc cho mọi ứng dụng Alibaba Cloud.

~~~mermaid
flowchart LR
    U["Người dùng"]
    EDGE["WAF + ALB"]
    API["ACK / Spring Boot API"]
    DB[("RDS MySQL<br/>đơn hàng, giao dịch")]
    CACHE[("ApsaraDB for Redis<br/>cache phù hợp")]
    REC["Recommendation API<br/>P2"]
    OSS[("OSS + CDN<br/>tài nguyên tĩnh")]
    MQ["Message Queue<br/>sự kiện nền"]
    WORKER["Worker xử lý email/analytics"]
    OBS["ARMS + CloudMonitor + SLS"]
    U --> EDGE --> API
    API -->|"P0/P1: truy vấn/ghi dữ liệu"| DB
    API -->|"P1: cache có TTL"| CACHE
    API -.->|"P2: timeout/fallback"| REC
    EDGE -.->|"static assets"| OSS
    API -->|"P3: durable event"| MQ --> WORKER
    API -.->|"metric/trace/log"| OBS
    REC -.-> OBS
    DB -.-> OBS
~~~

Các **ranh giới giảm cấp** nằm ở chỗ:

- **API → gợi ý:** đóng circuit / bỏ dữ liệu tùy chọn mà không cản hiển thị đơn hàng.
- **API → cache:** có thể truy cập nguồn gốc nếu còn capacity và bảo đảm dữ liệu đúng; không được khiến database bị stampede.
- **API → RDS:** đối với thao tác ghi, cần giữ transaction semantics; nếu bất khả dụng thì lỗi phải được thể hiện.
- **API → Message Queue:** nếu chỉ phục vụ analytics có thể tạm dừng/drop theo chính sách; nếu event cần cho xử lý nghiệp vụ sau commit, phải có outbox/retry bền vững.
- **ALB → API:** health check, readiness và tài nguyên dự phòng giúp tránh backend lỗi đơn lẻ; khi tất cả backend suy yếu, cần bảo vệ tầng ứng dụng bằng quota/load shedding.

### 3.2. Phân biệt strong và weak dependency

| Loại | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| **Strong dependency** | Không có nó thì thao tác không còn đúng về nghiệp vụ | Bảo vệ bằng timeout, admission control, replication/failover và **từ chối có kiểm soát** khi không bảo đảm |
| **Weak dependency** | Mất nó vẫn trả được kết quả cốt lõi đúng | Circuit breaker, fallback, cache, bỏ bớt tính năng |

Theo tài liệu **Microservices Engine (MSE) Microservices Governance**, circuit breaking được thiết kế đặc biệt cho weak dependency; **concurrency isolation** cũng có thể dùng để cô lập strong dependency chậm, tránh nó chiếm hết thread. Không đặt một fallback giả giá trị vào strong dependency chỉ để ứng dụng không trả lỗi.

### 3.3. Xác định blast radius

Một timeout ở recommendation service có thể giữ thread của Order API, khiến connection pool và ALB backend bị quá tải. Thời gian chờ này còn làm queue request tích tụ, CPU/heap tăng, dẫn tới lỗi ở các endpoint P0/P1 vốn không cần recommendation. Vì vậy ta cần **cô lập tài nguyên của P2** khỏi **P0/P1**, đo riêng từng luồng thay vì chỉ theo dõi tổng CPU.

## 4. Thiết kế các mức giảm cấp có thể điều khiển

### 4.1. Định nghĩa trạng thái theo chất lượng dịch vụ

| Chế độ | Tình trạng hệ thống | Hành vi được phép | Hành vi không được phép |
| --- | --- | --- | --- |
| **L0 – Normal** | Các thành phần đạt SLO | Trải nghiệm đầy đủ | Không cần fallback |
| **L1 – Trim optional** | P2 chậm/lỗi hoặc hệ thống bắt đầu quá tải | Bỏ recommendation, review, ảnh phụ; giữ P0/P1 | Không thay giá, thông tin tồn kho, quyền |
| **L2 – Protect core** | Capacity/latency chạm ngưỡng cao | Dừng tác vụ P3, giảm refresh, throttle P2, ưu tiên P0/P1 | Không dồn request bị chặn sang RDS làm sập core |
| **L3 – Core at risk** | Luồng giao dịch suy yếu hoặc backend cốt lõi chạm giới hạn | Admission control theo quota, trả 429/503 đúng trường hợp, bảo vệ dữ liệu | Không trả HTTP 200 cho giao dịch chưa commit hoặc bỏ xác thực |
| **Recovery** | Phụ thuộc khỏe lại theo điều kiện liên tiếp | Mở dần traffic/tính năng, kiểm tra SLI | Không bật đồng loạt gây thundering herd |

Không buộc mọi ứng dụng phải có đúng năm mức. Quan trọng là **mỗi mức có trigger, action, owner, rollback và tiêu chí thoát** rõ ràng.

~~~mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> Trim: P2 lỗi/chậm quá ngưỡng
    Trim --> ProtectCore: tải cao hoặc core bắt đầu giảm SLO
    ProtectCore --> CoreRisk: core latency/connection vượt ngưỡng
    CoreRisk --> Recovering: core ổn định liên tục
    ProtectCore --> Recovering: tải trở về ngưỡng an toàn
    Trim --> Recovering: dependency ổn định
    Recovering --> Normal: mở dần traffic và đủ thời gian quan sát
    Recovering --> ProtectCore: lỗi tái diễn
    state "L0: Normal" as Normal
    state "L1: Trim optional" as Trim
    state "L2: Protect core" as ProtectCore
    state "L3: Core at risk" as CoreRisk
    state "Recovery" as Recovering
~~~

### 4.2. Trigger phải dựa vào đo đạc, không chỉ một exception

Những chỉ số có thể dùng:

- **P0/P1:** tỷ lệ giao dịch thành công, p95/p99 latency, số request bị từ chối, độ sâu hàng chờ, transaction failures.
- **Downstream:** timeout/error ratio, số circuit open, lượng in-flight, pool connection, CPU/heap, queue backlog.
- **Capacity:** ALB healthy targets, ACK Ready replicas, số Pod Pending, CPU throttling, HPA desired/current replicas.
- **User experience:** phần trăm trang tải được thông tin cơ bản, phần trăm request ở chế độ degraded, số request hiển thị dữ liệu stale.

Ngưỡng **minh họa, cần hiệu chỉnh theo dữ liệu thật**:

~~~yaml
# Chính sách khái niệm, KHÔNG phải cấu hình MSE/ARMS import trực tiếp.
service: shop-api
evaluateWindowSeconds: 60
minimumSamples: 100
enter:
  L1:
    recommendationErrorRate: 0.20
    recommendationP95Ms: 400
  L2:
    coreP95Ms: 700
    inflightUtilization: 0.85
  L3:
    coreErrorRate: 0.03
    orderDbPoolUtilization: 0.95
exit:
  healthyWindows: 5
  resumeFeaturePercentPerStep: 10
manualOverride:
  owner: oncall-sre
  expiresAfterMinutes: 30
~~~

Các điều kiện và phép gộp **AND/OR** phải được thiết kế rõ. Chẳng hạn L1 có thể bật khi một trong hai điều kiện (error rate hoặc p95) vượt ngưỡng và đủ mẫu. Tránh bật degrade bởi một request lỗi riêng lẻ hoặc khi hệ thống không có lưu lượng.

### 4.3. Hysteresis và cool-down

Nếu bật/tắt chế độ theo một ngưỡng duy nhất, hệ thống có thể dao động nhanh: tải cao → bật degrade → tải giảm → bật lại mọi tính năng → tải lại cao. **Hysteresis** dùng ngưỡng vào xấu hơn ngưỡng ra; **cool-down** yêu cầu duy trì trạng thái khỏe trong vài cửa sổ và mở chức năng từng bước.

Ví dụ: vào L1 khi recommendation error rate lớn hơn 20% trong 60 giây đủ mẫu, chỉ trở lại bình thường khi thấp hơn 5% liên tục 5 phút và downstream latency cũng đạt ngưỡng. Tỷ lệ mở lại traffic khởi đầu 10%, sau đó 25%, 50%, 100% khi SLI vẫn ổn.

## 5. Những kỹ thuật cốt lõi để giảm cấp an toàn

### 5.1. Timeout và deadline budget

Không chờ vô hạn một dependency. Một HTTP request có deadline 800 ms nên chia ngân sách cho auth, DB, downstream và serialization, chừa phần dự phòng cho network:

| Bước | Ngân sách minh họa |
| --- | ---: |
| Xác thực, phân quyền | 80 ms |
| Lấy dữ liệu đơn hàng từ RDS | 200 ms |
| Recommendation (tùy chọn) | 150 ms |
| Xử lý, serialization, network và buffer | 170 ms |
| **Dự phòng** | 200 ms |
| **Tổng** | **800 ms** |

Các con số chỉ để minh họa. Nếu recommendation chạm 150 ms, **ngừng chờ phần tùy chọn và trả kết quả cốt lõi**; đừng dùng retry khiến tổng deadline vượt 800 ms. Phân biệt **connect timeout**, **read/response timeout**, **pool acquire timeout** và **deadline end-to-end**.

**Lưu ý:** hủy một `CompletableFuture` hay timeout trong thread gọi không nhất thiết ngừng tác vụ I/O đang chạy ở upstream. Cần đặt timeout ngay tại HTTP/RPC client, giới hạn concurrent requests và giám sát số kết nối còn treo.

### 5.2. Retry chỉ dành cho lỗi tạm thời và thao tác an toàn

Retry có thể hữu ích với timeout ngắn, lỗi mạng tức thời hoặc 503 từ dependency vừa hồi phục. Nhưng nếu hàng nghìn client retry đồng thời, nó làm quá tải hệ thống nặng hơn.

- Giới hạn **số lần và tổng deadline**; dùng exponential backoff có **jitter**.
- Chỉ retry với lỗi được phân loại là tạm thời. Không retry vô điều kiện với 400/401/403 hoặc lỗi validation.
- Với thao tác ghi, dùng **idempotency key**, request ID, trạng thái giao dịch và reconciliation; không tự retry nếu không biết kết quả commit.
- Tránh retry ở nhiều tầng (client → gateway → service → DB), vì số lần gọi có thể nhân lên theo cấp số nhân.
- Ngừng retry khi circuit đang open hoặc đã vượt deadline.

Một ví dụ: client retry tối đa 2 lần, còn gateway và service không retry thêm. Hai tầng cùng retry 3 lần có thể tạo đến 9 lần gọi cho một request ban đầu.

### 5.3. Circuit breaker và fallback

Circuit breaker bảo vệ downstream suy yếu:

1. **Closed:** gọi bình thường, theo dõi error/slow ratio và request count.
2. **Open:** tạm dừng gọi dependency đã lỗi vượt ngưỡng và chuyển sang fallback phù hợp.
3. **Half-open:** cho một lượng rất nhỏ request thử; thành công liên tiếp thì closed, lỗi lại thì open.

Ví dụ recommendation bị chậm và error ratio trên 30% trong cửa sổ đủ mẫu: mở circuit cho lời gọi gợi ý, trang sản phẩm vẫn sử dụng RDS/OSS chính. Khi recommendation hồi phục, cho phép probe dần. **Chỉ áp dụng fallback đối với dependency được phép suy giảm**. Không trả "thanh toán thành công" khi payment provider bị open circuit.

### 5.4. Bulkhead và concurrency isolation

Một dependency không nên chiếm hết thread/connection của ứng dụng. **Bulkhead** tách quota đồng thời cho nhóm endpoint hoặc downstream:

| Nhóm | Giới hạn minh họa | Hành vi khi đầy |
| --- | ---: | --- |
| P0/P1 tạo/đọc đơn | 80 request in-flight | Giới hạn theo SLO, trả 503 có kiểm soát khi vượt |
| P2 recommendation | 12 request in-flight | Bỏ gợi ý và ghi metric fallback |
| P3 xuất báo cáo | 4 worker | Xếp hàng có giới hạn hoặc hoãn |

Giới hạn là ví dụ phụ thuộc capacity thực tế. **MSE isolation rule** có thể giới hạn concurrent threads cho interface/downstream, trong khi ứng dụng có thể dùng semaphore/thread pool riêng. Đặt giới hạn quá cao không bảo vệ được core, quá thấp gây loại bỏ request hữu ích dù hệ thống còn năng lực.

### 5.5. Load shedding và admission control

Khi hệ thống không có đủ capacity, **từ chối sớm** tốt hơn giữ request trong hàng đợi cho đến khi timeout:

- **429 Too Many Requests:** khách hàng/tenant/token vượt quota hoặc rate limit đã công bố; có thể kèm `Retry-After` hợp lý.
- **503 Service Unavailable:** dịch vụ tạm không thể xử lý do quá tải hay dependency bắt buộc lỗi; nếu biết thời điểm thử lại, cung cấp `Retry-After` phù hợp.
- **202 Accepted:** chỉ dùng nếu request đã được **nhận bền vững** để xử lý sau, có cơ chế tra cứu trạng thái, dedup và điều kiện lỗi. Không trả 202 chỉ vì đã đẩy một event không được bảo đảm lưu.

Ưu tiên thiết lập **tenant fairness** và phân loại endpoint. Một client flood vào P3 không được làm cạn quota của P0. Rate limit ở gateway/WAF giúp chặn lưu lượng dư từ ngoài, nhưng ứng dụng vẫn cần kiểm soát concurrency và tài nguyên.

### 5.6. Cache và stale-while-revalidate

Cache làm giảm dependency calls, nhưng cần quy định **TTL và mức stale chấp nhận được theo dữ liệu**:

| Dữ liệu | Có thể dùng stale? | Điều kiện |
| --- | --- | --- |
| Hình ảnh sản phẩm, CSS/JS versioned | **Có** | CDN/OSS, invalidation theo version, tránh rò thông tin cá nhân |
| Mô tả sản phẩm | **Có giới hạn** | Hiển thị nhãn thời điểm cập nhật nếu cần |
| Gợi ý/các sản phẩm liên quan | **Có** | Không ảnh hưởng giá, tồn kho hoặc quyền |
| Giá/tồn kho quyết định checkout | **Cẩn trọng** | Phải kiểm tra nguồn có thẩm quyền ngay trước xác nhận giao dịch |
| Số dư, trạng thái thanh toán, quyền truy cập | **Thường không** | Không dùng cache stale để quyết định giao dịch, thanh toán hoặc phân quyền |

**Alibaba Cloud CDN có tính năng Serve Stale Content** khi origin gặp lỗi, nhưng tài liệu xác định nó áp dụng cho **nội dung tĩnh đã cache**, **không áp dụng cho nội dung động**. Không dùng cơ chế này để mặc định phục vụ dữ liệu giỏ hàng hoặc hồ sơ cá nhân khi backend lỗi. Với cache miss lớn, dùng request coalescing, TTL jitter và giới hạn lượng truy vấn về RDS để tránh **cache stampede**.

### 5.7. Queue và xử lý bù cho tác vụ nền

Khi email hoặc analytics chậm, có thể tách khỏi request chính qua Message Queue, EventBridge hoặc outbox đã xác nhận. Cần phân biệt:

- **Best-effort telemetry:** một phần log/metric phụ có thể được sampling/drop theo chính sách nếu hệ thống đã có nguồn audit cần thiết khác.
- **Business-critical event:** event phản ánh đơn hàng đã commit phải được ghi **bền vững và có khả năng replay**, ví dụ transactional outbox. Không tùy tiện drop event giao hàng/thanh toán.
- **Worker P3:** có thể giảm concurrency hoặc tạm dừng, nhưng theo dõi backlog, TTL, DLQ, độ trễ và chi phí tích lũy.

Không giả định có thể nhận vô hạn request vào queue: queue có giới hạn lưu giữ, dung lượng, quota và nguy cơ tăng latency sau khi hệ thống khỏe trở lại.

## 6. Ánh xạ biện pháp vào dịch vụ Alibaba Cloud

| Lớp | Dịch vụ / tính năng | Ứng dụng đối với graceful degradation | Giới hạn phải nhớ |
| --- | --- | --- | --- |
| **Edge / ingress** | WAF, ALB health checks, rate limiting theo công cụ được hỗ trợ | Chặn traffic bất thường, chuyển request khỏi backend lỗi | ALB health check không thay thế SLO nghiệp vụ và có tình huống **fail-open** |
| **Traffic governance** | **MSE Microservices Governance** | Throttling, concurrency isolation, circuit breaking, routing và system protection | Cần bật governance, kiểm tra edition/region, cấu hình rule theo interface |
| **Ứng dụng** | Spring Boot, client timeout, feature flags, resilience library | Bỏ tính năng P2, giới hạn retry, cache hợp lệ, trả trạng thái rõ ràng | Không được bypass authorization và transaction |
| **Compute** | ACK HPA, cluster autoscaling, ECS Auto Scaling | Tăng replica/capacity khi có tải tăng | Scaling có độ trễ; HPA cần node capacity và metric đúng |
| **Dữ liệu/cache** | RDS, ApsaraDB for Redis, OSS | Cache các read phù hợp, giảm tải DB, cung cấp static fallback | Cache và DB có giới hạn throughput; stale có thể sai nghiệp vụ |
| **Static content** | CDN Serve Stale Content | Dùng asset đã cache khi origin lỗi | Tính năng dùng cho **static resources**, không áp dụng dynamic content |
| **Event/async** | Message Queue, EventBridge | Hoãn tác vụ P3, xử lý bù và replay theo policy | Backlog, DLQ, idempotency, TTL và quota cần quan sát |
| **Observability** | ARMS Application Monitoring, CloudMonitor, SLS | Phân tách metric P0/P1/P2, trace lỗi downstream, alert | Chỉ số bình quân toàn service có thể che lỗi luồng core |

### 6.1. ALB health check có ngoại lệ fail-open

ALB theo dõi health của backend và tránh chuyển request mới vào backend bị đánh dấu unhealthy khi **còn backend khỏe**. Theo tài liệu ALB cập nhật tháng 11/2026, nếu **tất cả server trong một server group đều thất bại health check**, ALB có thể tiếp tục phân phối request đến toàn bộ server theo thuật toán cân bằng tải (**fail-open**).

Điều này dẫn tới hai nguyên tắc:

1. Không xem health check là **công tắc bảo đảm cắt hoàn toàn lưu lượng** trong mọi tình huống.
2. Ứng dụng phải có admission control, timeout, bảo vệ resource và khả năng từ chối có kiểm soát nếu toàn bộ backend cùng quá tải.

Health check nên phân biệt **liveness** (tiến trình còn sống) với **readiness** (có khả năng tiếp nhận request được thiết kế). Đừng làm readiness phụ thuộc vào mọi P2 downstream, vì recommendation hỏng không có nghĩa Order API phải bị rút khỏi pool.

### 6.2. MSE cho service-to-service resilience

MSE hỗ trợ ba nhóm quy tắc chính:

- **Throttling / flow control:** giới hạn QPS và bảo vệ endpoint khỏi tăng tải đột biến.
- **Isolation:** giới hạn số thread/concurrency dùng cho interface hoặc downstream, giúp lỗi chậm không chiếm hết tài nguyên.
- **Circuit breaking:** theo dõi slow/error ratio với số request tối thiểu, mở circuit khi vượt ngưỡng và thử phục hồi sau cooldown.

Ví dụ cấu hình khái niệm, **không phải lệnh import MSE**:

~~~yaml
application: shop-api
resource: recommendation-service/suggest
mode: circuit-breaking
minimumRequestCount: 30
statWindowSeconds: 60
slowCallThresholdMs: 350
slowCallRatio: 0.5
openDurationSeconds: 20
recoveryProbeRequests: 5
fallback: omit-recommendations
~~~

Các trường trong YAML là **mô hình tư duy**, phải cấu hình đúng các trường thật trên console/API MSE. Tên và giá trị hỗ trợ có thể khác theo edition. Trước khi bật rule, quan sát baseline và triển khai canary để tránh mở circuit vì traffic thấp hoặc lỗi của một tenant nhỏ.

### 6.3. ACK HPA không thay thế load shedding

HPA có thể tăng Pod khi CPU, memory hoặc custom metric cao. Nhưng nếu cluster hết node, Pod mới sẽ `Pending` cho đến khi node autoscaling bổ sung capacity; việc mở rộng mất thời gian và có giới hạn quota. Trong thời gian đó cần:

- Giữ **minReplicas** cho P0/P1 đủ chịu lỗi một node/zone khi có thể.
- Tách pool hoặc namespace/resource quota cho P2/P3, tránh tác vụ nền tranh CPU/memory của core.
- Đảm bảo Pod startup/readiness và node capacity cho HPA tăng replica thực sự hữu ích.
- Dùng load shedding khi cạn tài nguyên; không chờ HPA giải quyết mọi đỉnh tải tức thời.

## 7. Ví dụ Spring Boot: bỏ recommendation nhưng giữ dữ liệu đơn hàng đúng

### 7.1. Thiết kế API

Endpoint `GET /api/orders/{id}` bắt buộc xác thực và kiểm tra quyền sở hữu đơn hàng. Thông tin đơn hàng lấy từ RDS, còn recommendation chỉ là phần bổ sung. Khi recommendation lỗi, API trả về dữ liệu đơn hàng chính xác kèm **trạng thái giảm cấp**:

~~~json
{
  "order": {
    "id": "ord-001",
    "status": "PAID",
    "totalAmount": 420000,
    "currency": "VND"
  },
  "recommendations": [],
  "degradation": {
    "active": true,
    "omittedFeatures": ["recommendations"],
    "message": "Gợi ý sản phẩm tạm thời chưa khả dụng"
  }
}
~~~

Nếu yêu cầu đọc đơn hàng thất bại do RDS hoặc do phân quyền, **không dùng dữ liệu fake hay trả lại JSON trên**; API phải xử lý lỗi của chức năng core đúng HTTP status và quy tắc nghiệp vụ.

### 7.2. Code minh họa tách core và optional

Ví dụ dưới đây dùng Java/Spring Boot theo **mô hình kiến trúc**, các interface như `OrderReader`, `RecommendationClient`, `DegradationPolicy`, `CurrentUser` là thành phần do dự án định nghĩa. `RecommendationClient` phải tự cấu hình HTTP client timeout/concurrency và circuit breaker ở tầng gọi ra ngoài.

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderViewController {
    private final OrderReader orders;
    private final RecommendationClient recommendations;
    private final DegradationPolicy policy;

    public OrderViewController(
            OrderReader orders,
            RecommendationClient recommendations,
            DegradationPolicy policy) {
        this.orders = orders;
        this.recommendations = recommendations;
        this.policy = policy;
    }

    @GetMapping("/{id}")
    public OrderView getOrder(
            @PathVariable String id,
            @AuthenticationPrincipal CurrentUser user) {

        // Core: luôn kiểm tra cả ID đơn và tenant đã xác thực.
        // Nếu DB lỗi hoặc user không có quyền, truyền lỗi đúng lên API.
        OrderDto order = orders.findOwnedBy(id, user.tenantId());

        if (policy.skipRecommendations()) {
            return OrderView.withoutRecommendations(order);
        }

        try {
            // Client phải có deadline, timeout mạng và concurrency limit riêng.
            List<String> items = recommendations.findFor(user.userId());
            return OrderView.complete(order, items);
        } catch (RecommendationUnavailableException ex) {
            // Chỉ bắt lỗi đã phân loại ở dependency tùy chọn.
            policy.recordFallback("recommendations", ex);
            return OrderView.withoutRecommendations(order);
        }
    }
}
~~~

Điểm thiết kế quan trọng:

- Không bắt `Exception` chung rồi trả HTTP 200 cho mọi tình huống; lỗi phân quyền, RDS, validation hoặc mã hóa dữ liệu **không được biến thành fallback thành công**.
- `RecommendationUnavailableException` nên đại diện cho timeout, open circuit, resource rejection hoặc 5xx downstream đã được phân loại; không che lỗi lập trình nghiêm trọng.
- `withoutRecommendations` cần trả `degradation.active=true` và danh sách chức năng bị lược bỏ; người dùng không nên hiểu rằng không có recommendation là kết quả đầy đủ.
- Cấu hình timeout và bulkhead ở HTTP/RPC client, không chỉ dựa vào `try/catch` trong controller.
- Không đưa access token, dữ liệu thanh toán hoặc lý do hạ tầng nhạy cảm vào JSON phản hồi.

### 7.3. Khi xử lý giao dịch cốt lõi không thể thực hiện

Với `POST /api/orders`, nếu chưa thể xác nhận đã ghi bền vững vào RDS hoặc transaction state chưa rõ, ứng dụng **không được trả "PAID" / "ORDER_CREATED"**. Đường an toàn có thể là:

~~~json
{
  "code": "ORDER_TEMPORARILY_UNAVAILABLE",
  "message": "Chúng tôi chưa thể xác nhận đơn hàng. Vui lòng kiểm tra trạng thái trước khi thử lại.",
  "retryable": true,
  "requestId": "req-example-123"
}
~~~

HTTP status chọn theo nguyên nhân và quy ước API, thường là **503** nếu dịch vụ tạm không xử lý được. Đối với thao tác có khả năng commit đã xảy ra nhưng phản hồi bị mất, cần **idempotency key + API tra trạng thái + reconciliation**, tránh khuyến khích retry tạo giao dịch trùng. Một fallback hợp lệ ở đây là **báo chưa xác định**, không phải tạo đơn giả.

## 8. Bảo vệ giao dịch, dữ liệu và quyền khi giảm cấp

### 8.1. Những ranh giới không được vượt qua

**Authentication/authorization:** không bỏ kiểm tra token/tenant chỉ vì identity provider hoặc cache quyền đang lỗi. Chỉ dùng phương án xác thực offline nếu đã được thiết kế đầy đủ (chữ ký, thời hạn token, khóa, revocation policy và phạm vi quyền).

**Thanh toán và đơn hàng:** gateway timeout không cho phép kết luận giao dịch chưa thu tiền; phải truy vấn trạng thái và đối soát. Retry không có idempotency có thể tạo giao dịch kép.

**Tồn kho và giá:** có thể dùng danh mục cache để hiển thị, nhưng quyết định chốt đơn cần kiểm tra lại giá/tồn kho phù hợp với quy tắc nghiệp vụ. Nếu kho dữ liệu authoritative lỗi, tạm dừng hành động chốt đơn.

**Dữ liệu nhạy cảm:** cache fallback không được trả dữ liệu của người dùng khác hoặc dữ liệu stale vượt quy định retention. Cache key phải bao gồm namespace/tenant nếu dữ liệu có tính riêng tư; dữ liệu cá nhân không nên được cache ở CDN dùng chung.

**Audit:** những sự kiện cần kiểm toán theo pháp luật/chính sách không được tùy tiện drop; nếu audit sink gián đoạn, phải có hàng đợi bền vững hoặc fail-closed đối với thao tác đặc biệt.

### 8.2. HTTP response và contract của ứng dụng

| Trạng thái | Khi nào dùng | Điều cần tránh |
| --- | --- | --- |
| **200 OK + degradation metadata** | Luồng cốt lõi hoàn thành, P2 bị bỏ theo contract | Giấu lỗi P0/P1 hoặc nhầm dữ liệu stale với realtime |
| **202 Accepted** | Công việc được nhận bền vững và có API theo dõi trạng thái | Dùng 202 cho thao tác chưa ghi vào queue/outbox |
| **429 Too Many Requests** | Quota/rate limit chạm ngưỡng | Retry-After vô lý gây đồng loạt retry |
| **503 Service Unavailable** | Hệ thống/core tạm không phục vụ được | Trả 200 với nội dung "thành công" giả |
| **403/401** | Không đủ quyền hoặc chưa xác thực | Fallback bỏ auth để giữ availability |

Không dùng **206 Partial Content** để biểu thị JSON nghiệp vụ "thiếu một trường"; mã 206 có ý nghĩa về **HTTP range request**. Hãy dùng contract riêng cho degraded response hoặc thiết kế API rõ ràng phù hợp với giao thức cụ thể.

## 9. Quan sát chất lượng ở chế độ degraded

### 9.1. SLI/SLO phải theo luồng cốt lõi

Giả sử mục tiêu hệ thống là **99,9% request xem đơn hàng hoàn tất chính xác** và P95 latency dưới 500 ms trong cửa sổ đo được thống nhất. Nếu recommendation lỗi và API vẫn trả đơn hàng đúng, luồng xem đơn có thể tiếp tục đạt SLO core. Nhưng nếu API trả 200 với order giả, **tỷ lệ HTTP 200 vẫn cao** trong khi SLO nghiệp vụ đã thất bại.

Các SLI nên đo riêng:

| SLI | Ý nghĩa | Nguồn quan sát |
| --- | --- | --- |
| `core_order_read_success_ratio` | Đơn hàng hợp lệ được trả đúng quyền và trạng thái | Business event + API logs |
| `checkout_commit_success_ratio` | Giao dịch được commit và xác nhận, không duplicate | RDS/transaction logs + ứng dụng |
| `optional_recommendation_fallback_ratio` | Tỷ lệ response bỏ recommendation | Custom metric/trace tag |
| `degradation_mode_duration_seconds` | Thời gian ở L1/L2/L3 | Mode controller metric |
| `shed_requests_by_priority` | Request bị từ chối theo nhóm P0–P3 | Gateway/application counters |
| `downstream_timeout_ratio` | Tỷ lệ timeout theo dependency | ARMS traces, HTTP client metrics |
| `queue_lag_seconds` | Độ trễ backlog nghiệp vụ | Message Queue metrics + worker |
| `cache_stale_age_seconds` | Độ cũ tối đa của dữ liệu fallback | Cache metadata + app metrics |

Metric **custom** có tên trong bảng là gợi ý triển khai ở ứng dụng, **không phải tên metric mặc định** của Alibaba Cloud.

### 9.2. Dùng ARMS, CloudMonitor và SLS

- **ARMS Application Monitoring:** xem application topology, dependency, error rate, response time, slow traces và business traces nếu edition/region hỗ trợ; tách luồng checkout khỏi request P2.
- **CloudMonitor:** theo dõi ECS/ACK/RDS/network resource, instance events, alarm và những dấu hiệu capacity đang cạn.
- **SLS:** thu log có `traceId`, `requestId`, `degradationMode`, `fallbackReason`, `dependencyName` và thời điểm; loại bỏ token/secret/PII.
- **MSE metric/rule events:** quan sát rule throttle/circuit breaker được kích hoạt, số rejected calls và trạng thái downstream.

Nên báo động không chỉ khi P0 lỗi mà còn khi **fallback ratio kéo dài**. Một hệ thống sống ở L2 suốt ba ngày có thể vẫn trả nhiều HTTP 200 nhưng trải nghiệm đã suy giảm nghiêm trọng; phải có owner và thời hạn khôi phục chất lượng.

### 9.3. Ví dụ dashboard

~~~text
Shop API - Region ap-southeast-1 - giả định
-------------------------------------------------------
Checkout commit success      99.96%  (mục tiêu 99.95%)
Order read p95               310 ms  (mục tiêu < 500ms)
Recommendation fallback      78.0%   (đang lỗi)
API degraded mode            L1      (13 phút)
ALB healthy targets          6 / 6
RDS connection utilization   48%
Queue event lag              42 s
-------------------------------------------------------
Nhận định: core còn khỏe, P2 recommendation giảm cấp.
Hành động: tiếp tục bảo vệ core và xử lý dependency P2.
~~~

Thông số trên hoàn toàn **minh họa**, không phải dữ liệu thật từ Alibaba Cloud. Dashboard phải cho phép phân đoạn theo account/region, service, endpoint, tenant tier (khi phù hợp) và mốc thời gian để tránh lấy chỉ số tổng che giấu một nhóm khách hàng bị lỗi.

## 10. Quy trình kích hoạt và thoát chế độ giảm cấp

### 10.1. Runbook vận hành theo giai đoạn

1. **Phát hiện:** hệ thống báo động hoặc SRE thấy error/latency/in-flight/queue vượt ngưỡng; xác minh không phải lỗi thu thập metric.
2. **Định vị:** truy vết request bằng ARMS và log, phân biệt dependency P2 đang lỗi với RDS/payment/auth P0/P1.
3. **Kích hoạt đúng mức:** L1 bỏ feature tùy chọn; L2 tạm dừng tác vụ nền và giảm concurrency P2; L3 bảo vệ P0 bằng admission control nếu thật sự thiếu capacity.
4. **Thông báo:** ghi incident/change ID, mode, tác động tới người dùng, owner, thời điểm bắt đầu và đường khôi phục; thông điệp khách hàng phải trung thực.
5. **Giám sát:** SLI core, số request reject, cache stale age, backlog, database health, trạng thái circuit breaker.
6. **Khôi phục có kiểm soát:** khi downstream khỏe liên tiếp đủ lâu, đóng circuit bằng probe, mở 10% rồi 25%/50%/100% theo evidence.
7. **Hậu kiểm:** bảo đảm queue backlog đã được xử lý, không có giao dịch thiếu/nhân đôi, dữ liệu cache đã cập nhật và chế độ degrade trở về Normal.

### 10.2. Kiểm soát feature flag và manual override

Nếu thiết kế `DegradationPolicy` theo feature flag, mỗi flag cần: **owner, scope (account/region/service/tenant), lý do, thời gian bắt đầu, TTL tự hết hạn, điều kiện thoát và audit trail**. Quyền bật/tắt production phải được cấp tối thiểu. Không nên lưu khóa flag chỉ trong bộ nhớ một Pod nếu hệ thống có nhiều replica; trạng thái phân tán cần nhất quán hoặc giới hạn sai lệch được thiết kế.

Tránh hai controller tranh quyền: một rule MSE circuit breaker và một flag do on-call bật thủ công phải có **thứ tự ưu tiên rõ ràng**, ví dụ manual emergency flag buộc bỏ P2 được ưu tiên trong TTL đã duyệt.

### 10.3. Từ degraded về normal có rủi ro riêng

Hệ thống có thể bị **thundering herd** khi dependency phục hồi: hàng nghìn request gợi ý hoặc worker đồng loạt chạy lại. Phải có:

- Rate limit khi reopen, bulkhead và warmup cache.
- Replay queue theo batch và kiểm tra idempotency/DLQ.
- Capacity theo dõi trước khi tăng phần trăm traffic.
- Hysteresis và thời gian ổn định; không bật tính năng sau một request probe thành công.

## 11. Kiểm thử failure injection và load

Graceful degradation cần được **kiểm chứng trước production**. Thử trong môi trường được cho phép và phù hợp với quy trình kiểm thử; không tạo lỗi có tác động ngoài phạm vi.

| Kịch bản | Cách giả lập an toàn | Kỳ vọng |
| --- | --- | --- |
| Recommendation latency 2 giây | Test double/proxy trong staging thêm trễ | API trả core trong deadline; recommendation bị bỏ; circuit mở đúng ngưỡng |
| Recommendation trả 5xx | Stub dependency với 5xx theo tỷ lệ | Metric fallback tăng, không làm 5xx core tăng |
| Redis không sẵn sàng | Disable cache test có kiểm soát | Fallback vào RDS có bounded concurrency; không tạo stampede |
| RDS đơn hàng không khả dụng | Dùng test DB/proxy staging | Checkout trả 503/chưa xác nhận, không ghi đơn giả |
| Worker P3 xử lý chậm | Giới hạn consumer trong test | Queue backlog đo được, không chiếm thread P0 |
| Load tăng 3 lần | Load test có quota, ramp-up và stop condition | HPA/bulkhead/load shedding phối hợp, SLI core trong giới hạn |
| Mọi backend ALB unhealthy | Staging riêng, cô lập traffic | Kiểm chứng hành vi fail-open và admission control app |
| MSE circuit chuyển half-open | Test dependency hồi phục từng bước | Probe giới hạn, không gọi ồ ạt lại |
| Feature flag hết TTL | Thử trên staging | Tự về trạng thái được duyệt hoặc có cảnh báo/owner xử lý |

### 11.1. Bộ tiêu chí chấp nhận

Ví dụ định nghĩa trước cho một bài test:

~~~text
Tình huống: recommendation lỗi 100% trong 5 phút
Tải: 150 RPS vào GET /api/orders/{id} (staging)
Điều kiện đạt:
  - Không trả sai tenant/giá/trạng thái đơn hàng.
  - Core order reads đạt success ratio mục tiêu đo trên request hợp lệ.
  - p95 response <= deadline đã duyệt.
  - >= 95% request sau khi circuit mở không gọi recommendation.
  - Bản ghi fallback có traceId, reason, mode, không có PII.
  - Khi downstream phục hồi, reopen có giới hạn và không tạo spike.
Điều kiện dừng:
  - RDS pool vượt 85%, lỗi core tăng liên tục hoặc staging ảnh hưởng dịch vụ khác.
~~~

Các ngưỡng là **giả định cho bài tập**; phải đối chiếu SLO và capacity thực tế. Đánh giá riêng **thời điểm bật degrade**, **tác động trong degrade** và **giai đoạn phục hồi**.

## 12. Thực hành: thiết kế chế độ ưu tiên checkout trên Alibaba Cloud

**Tình huống:** ứng dụng Spring Boot trong ACK có 4 Pod, sử dụng ALB, RDS MySQL, ApsaraDB for Redis, OSS/CDN, recommendation service, Message Queue cho email và phân tích. Trong giờ bán hàng, recommendation latency tăng lên 2 giây; sau đó Redis mất kết nối, request tăng 2,5 lần. Mục tiêu là **không ghi đơn sai hoặc thanh toán sai**, duy trì chức năng đặt hàng theo SLO nếu hệ thống cốt lõi còn đủ capacity.

### Nhiệm vụ 1 — Phân loại chức năng

Liệt kê ít nhất **8 chức năng/luồng** và gán P0–P3. Với mỗi mục ghi tài sản, dependency, SLO, liệu có được dùng stale cache, fallback, queue hoặc buộc fail-closed. Giải thích vì sao recommendation có thể bỏ nhưng xác nhận thanh toán không thể giả.

### Nhiệm vụ 2 — Vẽ dependency và blast radius

Vẽ sơ đồ **ALB → ACK API → RDS / Redis / recommendation / MQ / OSS**. Đánh dấu strong/weak dependencies và đường tài nguyên có nguy cơ dùng chung: thread pool, DB connection, CPU/memory, node capacity, network egress. Nêu điều gì xảy ra nếu 4 Pod đều chờ recommendation 2 giây.

### Nhiệm vụ 3 — Viết degradation policy

Đề xuất L0–L3 với **trigger, action, hysteresis, TTL override, owner và điều kiện thoát**:

| Mode | Điều kiện minh họa | Hành động |
| --- | --- | --- |
| L0 | SLI core và P2 bình thường | Bật tất cả tính năng |
| L1 | Recommendation lỗi/chậm vượt ngưỡng trong 60 giây | Bỏ gợi ý, dùng ảnh tĩnh/cache hợp lệ |
| L2 | Redis lỗi và tải core gần bão hòa | Tạm hoãn P3, giới hạn P2, ngăn stampede về RDS |
| L3 | Pool RDS hoặc core latency vượt ngưỡng | Admission control; 429/503 phù hợp, giữ dữ liệu đúng |

### Nhiệm vụ 4 — Thiết kế giải pháp và cấu hình

Xác định biện pháp ở:

- **Ứng dụng:** per-dependency timeout, retry budget, circuit breaker, fallback type, HTTP contract.
- **MSE:** throttling/isolation/circuit rules cho interface phù hợp, giới hạn edition và nguồn metric.
- **ACK:** min replicas, HPA metrics, node autoscaling, resource requests/limits, readiness.
- **ALB/CDN:** health check, giới hạn của fail-open, static serve-stale có TTL.
- **ARMS/CloudMonitor/SLS:** metric/trace theo chức năng core, degradation ratio và cảnh báo.

### Nhiệm vụ 5 — Kiểm thử và đo kết quả

Viết 5–8 kịch bản failure injection trong staging; ghi baseline, thời gian trigger, fallback ratio, core success rate/p95, queue lag, số request shed và thời gian trở về Normal. Thử cả trường hợp **RDS lỗi** để xác nhận hệ thống không tạo kết quả giao dịch giả.

### Nhiệm vụ 6 — Runbook và bàn giao

Nộp một change/incident playbook gồm người trực, cách bật/tắt chế độ, mốc TTL, ngưỡng escalation, thông báo người dùng, bước reopen và checklist chống xử lý event trùng. Kèm kết quả test và rủi ro còn lại.

**Sản phẩm học tập cần có**:

| Artifact minh họa | Nội dung |
| --- | --- |
| `feature-priority.md` | Ma trận P0–P3 và ranh giới fail-open/fail-closed |
| `dependency-map.md` | DFD, strong/weak dependency, blast radius |
| `degradation-policy.md` | Trigger, mode, threshold, owner, hysteresis, audit |
| `failure-test-plan.md` | Kịch bản, baseline, stop conditions, evidence |
| `recovery-runbook.md` | Mở lại traffic, drain backlog, kiểm tra dữ liệu và SLO |

Các tệp trên là **đầu ra minh họa của bài thực hành**; không cần tạo chúng khi biên soạn bài Markdown này.

## 13. Những sai lầm thường gặp

| Sai lầm | Tác động | Cách tránh |
| --- | --- | --- |
| Trả HTTP 200 cho mọi lỗi để tăng availability | SLO giả tốt, dữ liệu sai, mất tiền | Đo business SLI, chỉ fallback ở weak dependency |
| Không đặt timeout ở HTTP client | Thread bị giữ, upstream vẫn chạy dù controller timeout | Timeout đầu cuối và từng client, bulkhead |
| Retry vô hạn ở gateway và service | Retry storm nhân tải | Retry budget, backoff+jitter, idempotency |
| Dùng circuit breaker cho mọi thứ rồi fallback giá trị giả | Làm sai transaction/authorization | Phân loại strong/weak dependency |
| Cache mọi dữ liệu khi RDS lỗi | Giá/tồn kho/quyền/đơn hàng stale | TTL theo dữ liệu, kiểm tra nguồn có thẩm quyền khi cần |
| Giữ readiness phụ thuộc P2 | Rút mọi backend khi recommendation lỗi | Readiness phản ánh khả năng phục vụ core |
| Tin ALB sẽ luôn chặn toàn bộ backend unhealthy | Gặp tình huống fail-open | Admission control và kiểm thử khi tất cả backend lỗi |
| Tin HPA sẽ giải quyết tải tức thì | Pod Pending/node scale chậm, core vẫn sập | Dự phòng capacity và shed load |
| Drop mọi event nền khi queue lỗi | Mất giao dịch/không thể audit | Phân biệt best-effort và business-critical event |
| Bật feature lại 100% khi một probe khỏe | Thundering herd, circuit mở lại | Hysteresis và progressive recovery |
| Chỉ theo dõi CPU/HTTP 200 | Bỏ qua P0 nghiệp vụ sai, degrade kéo dài | Theo dõi business SLI và fallback ratio |
| Không có người chịu trách nhiệm flag/rule | Mắc kẹt ở degraded mode | Owner, TTL, change ID, audit và runbook |

## 14. Câu hỏi tự kiểm tra

1. Vì sao hệ thống trả 99,99% HTTP 200 vẫn có thể vi phạm SLO nghiệp vụ?
2. Nếu recommendation chậm 2 giây và API có 200 request đồng thời, vì sao lỗi P2 có thể gây sập luồng đọc đơn?
3. Phân biệt **fail-closed**, **load shedding** và **circuit breaker** trong trường hợp payment provider bị lỗi.
4. Tại sao cần phân biệt 429 và 503, và tại sao 202 chỉ hợp lệ sau khi công việc đã được nhận bền vững?
5. ALB có thể làm gì khi **toàn bộ backend cùng unhealthy**? Biện pháp bảo vệ nào cần ở tầng ứng dụng?
6. Khi Redis lỗi, vì sao mọi Pod chuyển ngay về RDS có thể làm tình huống xấu hơn?
7. Tính năng CDN Serve Stale Content có phù hợp với giỏ hàng động và trạng thái thanh toán không? Vì sao?
8. HPA tăng desired replicas nhưng Pod vẫn Pending; nên theo dõi những gì?
9. Sau khi recommendation hồi phục, vì sao phải reopen theo phần trăm và có cool-down?
10. Khi nhận request đặt hàng nhưng DB mất kết nối trước khi phản hồi, làm thế nào để tránh ghi trùng khi user retry?

## 15. Tài liệu tham khảo chính thức

Các nguồn Alibaba Cloud dưới đây dùng để kiểm tra hành vi dịch vụ, edition và vùng triển khai trước khi áp dụng:

1. [MSE — Traffic protection (throttling, isolation, circuit breaking)](https://www.alibabacloud.com/help/en/mse/user-guide/traffic-protection/).
2. [MSE — Configure circuit breaking rules](https://www.alibabacloud.com/help/en/mse/user-guide/configure-circuit-breaking-rules-1).
3. [MSE — Configure isolation rules](https://www.alibabacloud.com/help/en/mse/user-guide/configure-isolation-rules-1).
4. [MSE — Traffic governance overview](https://www.alibabacloud.com/help/en/mse/user-guide/traffic-governance/).
5. [ALB — Configure and manage health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check).
6. [ALB — Troubleshoot backend health check failures](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/how-do-i-troubleshoot-health-check-errors).
7. [ACK — Horizontal Pod Autoscaling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/horizontal-pod-autoscaling).
8. [ACK — Workload and node autoscaling overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-scaling-overview/).
9. [CDN — Serve stale content when origin is unavailable](https://www.alibabacloud.com/help/en/cdn/user-guide/serve-stale-content).
10. [ARMS — Application Monitoring overview](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/application/).
11. [ARMS — Application Monitoring alert rules](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/create-and-manage-alert-rules-in-application-monitoring-new/).
12. [ARMS — Trace Explorer](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/trace-explorer).
13. [ARMS — Business traces](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/business-traces-list).

**Kết quả mong đợi:** graceful degradation không phải là "cho hệ thống chạy bằng mọi giá". Một thiết kế đáng tin cậy phải chứng minh được **tính năng nào luôn phải đúng → tính năng nào có thể giảm cấp → dependency và tài nguyên nào cần cô lập → điều kiện bật/tắt → cách phản hồi minh bạch → metric đo đúng nghiệp vụ → thử nghiệm và phục hồi có kiểm chứng**. Khi có sự cố từng phần trên Alibaba Cloud, hệ thống giữ được chức năng cốt lõi ở mức an toàn và bảo đảm không làm sai dữ liệu để đổi lấy vẻ ngoài sẵn sàng.
