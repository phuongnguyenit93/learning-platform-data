# Vẽ kiến trúc triển khai và luồng xử lý của các chức năng quan trọng

Khi một dịch vụ gặp sự cố, người trực cần nhanh chóng trả lời được ba câu hỏi: chức năng nào đang bị ảnh hưởng, yêu cầu của người dùng đi qua những thành phần nào và thành phần hoặc phụ thuộc nào có thể là nguyên nhân. Nếu chỉ có một sơ đồ tổng quan với vài hộp “frontend”, “backend” và “database”, đội ngũ khó xác định phạm vi lỗi, đường đi của dữ liệu, miền lỗi hoặc thứ tự khôi phục.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, đánh giá mức sẵn sàng vận hành bao gồm quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố. Sơ đồ kiến trúc triển khai và luồng xử lý của các chức năng quan trọng là bằng chứng kết nối các yếu tố đó. Chúng giúp đội ngũ hiểu dịch vụ được triển khai ở đâu, thành phần nào phụ thuộc vào nhau, dữ liệu đi qua đâu và điều gì xảy ra khi một mắt xích chậm hoặc ngừng hoạt động.

Bài học này hướng dẫn cách chọn chức năng cần mô tả, thu thập thông tin, vẽ các góc nhìn phù hợp, kiểm chứng sơ đồ với hệ thống thật và sử dụng kết quả trong Operational Readiness Review (ORR). Các sơ đồ và tên thành phần trong ví dụ là mô hình minh họa; khi áp dụng cần thay bằng bằng chứng từ dịch vụ cụ thể.

## 1. Hai góc nhìn bổ sung cho nhau

### Kiến trúc triển khai (deployment architecture)

Kiến trúc triển khai mô tả các thành phần phần mềm và hạ tầng được đặt ở đâu, kết nối qua những ranh giới nào và được vận hành như thế nào. Sơ đồ này trả lời các câu hỏi:

- Workload chạy trong tài khoản/project, môi trường, region, zone hoặc cluster nào?
- Người dùng và hệ thống bên ngoài đi vào dịch vụ qua DNS, load balancer, gateway hay endpoint nào?
- Những service, worker, database, queue, cache và storage nào đang tồn tại?
- Các thành phần được phân bố, nhân bản, mở rộng và chuyển vùng ra sao?
- Ranh giới mạng, danh tính và quyền truy cập nằm ở đâu?
- Các phụ thuộc dùng chung hoặc điểm lỗi đơn nào có thể ảnh hưởng nhiều chức năng?

Góc nhìn này giúp hiểu footprint, miền lỗi, năng lực dự phòng và phạm vi tác động khi một thành phần hạ tầng gặp sự cố.

### Luồng xử lý (processing flow)

Luồng xử lý mô tả cách một chức năng thực hiện công việc từ lúc được kích hoạt đến khi tạo ra kết quả. Nó tập trung vào thứ tự tương tác, quyết định nghiệp vụ, lời gọi đồng bộ, sự kiện bất đồng bộ, ranh giới giao dịch và cách xử lý lỗi.

Sơ đồ luồng xử lý trả lời:

- Ai hoặc hệ thống nào khởi tạo hành động?
- Yêu cầu đi qua các bước xác thực, kiểm tra, xử lý và lưu dữ liệu nào?
- Thành phần nào gọi thành phần nào, theo giao thức gì?
- Bước nào đồng bộ, bước nào chạy bất đồng bộ?
- Khi nào hệ thống xác nhận thành công với người dùng?
- Nếu một bước thất bại, dữ liệu và trạng thái nghiệp vụ được xử lý ra sao?

Một chức năng có thể chạy qua nhiều thành phần triển khai và một thành phần triển khai có thể phục vụ nhiều chức năng. Vì vậy, hai góc nhìn không thể thay thế nhau. Deployment diagram cho biết các thành phần nằm ở đâu; processing flow cho biết chúng phối hợp để tạo ra kết quả nào.

## 2. Chọn chức năng quan trọng cần mô tả

Không cần vẽ mọi endpoint hoặc mọi thao tác nội bộ ngay từ đầu. Hãy ưu tiên những chức năng mà khi gián đoạn hoặc xử lý sai sẽ gây tác động đáng kể đến người dùng, dữ liệu, doanh thu hoặc nghĩa vụ vận hành.

Các tiêu chí lựa chọn gồm:

- **Tầm quan trọng với người dùng:** chức năng có nằm trên hành trình thiết yếu như đăng nhập, thanh toán, đặt hàng, tra cứu hoặc cập nhật dữ liệu không?
- **Mức độ ảnh hưởng:** lỗi có làm người dùng không thể hoàn thành công việc, mất dữ liệu hoặc tạo kết quả sai không?
- **Mục tiêu dịch vụ:** chức năng có SLI/SLO riêng hoặc đóng góp lớn vào SLO của dịch vụ không?
- **Phụ thuộc:** chức năng có đi qua nhiều hệ thống, nhà cung cấp hoặc miền lỗi không?
- **Rủi ro vận hành:** có xử lý giao dịch, dữ liệu nhạy cảm, tác vụ nền hoặc thao tác khó hoàn tác không?
- **Lịch sử sự cố:** chức năng có từng là nguồn gây lỗi, độ trễ hoặc cảnh báo nghiêm trọng không?

Ví dụ, với một nền tảng thương mại điện tử, các luồng thường cần ưu tiên là đăng nhập, tìm kiếm sản phẩm, đặt hàng, thanh toán, cập nhật trạng thái đơn và hoàn tiền. Một chức năng quản trị ít sử dụng vẫn có thể quan trọng nếu nó là con đường duy nhất để khôi phục dữ liệu hoặc quản lý quyền truy cập.

Nên lập danh sách chức năng theo mức độ quan trọng và liên kết từng chức năng với SLI/SLO, owner và runbook hiện có. Việc lựa chọn giúp giới hạn phạm vi ban đầu, sau đó có thể mở rộng theo rủi ro và bằng chứng vận hành.

## 3. Xác định phạm vi và các thành phần của sơ đồ

Trước khi vẽ, hãy thống nhất sơ đồ đang mô tả dịch vụ nào, phiên bản nào, môi trường nào và chức năng nào. Một sơ đồ không có phạm vi rõ ràng dễ bị hiểu nhầm là mô tả toàn bộ production trong khi thực tế chỉ thể hiện một luồng hoặc một region.

### Bắt đầu từ ranh giới dịch vụ

Ghi nhận:

- Tên dịch vụ và owner.
- Môi trường hoặc các môi trường được mô tả.
- Phiên bản ứng dụng hoặc commit/release có liên quan.
- Region, zone, cluster và tài khoản/project.
- Chức năng hoặc hành trình người dùng nằm trong phạm vi.
- Những hệ thống bên ngoài được xem là dependency.
- Ngày cập nhật, người xác minh và nguồn dữ liệu.

Xác định rõ đâu là ranh giới do đội ngũ quản lý, đâu là dịch vụ bên ngoài và đâu là thành phần dùng chung của nền tảng. Ranh giới này quan trọng khi xác định quyền thay đổi, đầu mối hỗ trợ và cách chuyển cấp khi có sự cố.

### Các nhóm thành phần thường xuất hiện

| Nhóm | Ví dụ | Thông tin nên thể hiện |
|---|---|---|
| Điểm vào | DNS, CDN, WAF, load balancer, API gateway, ingress | Đường lưu lượng, vùng phục vụ, health check, policy |
| Ứng dụng | Web frontend, API service, microservice, serverless function | Vai trò, runtime, replica, version, owner |
| Tác vụ nền | Worker, scheduler, consumer, batch job | Trigger, concurrency, queue, retry và lịch chạy |
| Dữ liệu | Database, replica, cache, object storage, search index | Vị trí, loại dữ liệu, consistency, backup |
| Giao tiếp | Message broker, event stream, service mesh | Topic/queue, giao thức, delivery semantics |
| Danh tính và bảo mật | Identity provider, IAM, secrets manager, KMS | Trust boundary, service identity, key reference |
| Phụ thuộc bên ngoài | Payment gateway, email/SMS, SaaS, API đối tác | Owner, SLA, timeout, quota, escalation |
| Vận hành | Monitoring, logging, tracing, alert manager | Nguồn tín hiệu, điểm nhận cảnh báo, liên kết runbook |

Chỉ đưa các thành phần cần thiết để giải thích chức năng hoặc rủi ro đang xem xét. Tránh biến sơ đồ thành bản kiểm kê mọi tài nguyên trong tài khoản cloud.

### Phân biệt thành phần logic và tài nguyên triển khai

Tên một service trong kiến trúc logic có thể được triển khai bằng nhiều replica, pod, VM hoặc function. Ngược lại, một cluster có thể chứa nhiều workload. Hãy thể hiện đúng cấp độ:

- Sơ đồ logic: service, chức năng, API, queue và kho dữ liệu.
- Sơ đồ triển khai: account/project, network, region/zone, cluster, workload và tài nguyên.
- Sơ đồ luồng: actor, message, lời gọi, quyết định và kết quả theo thời gian.

Khi sơ đồ logic liên kết tới tài nguyên triển khai, dùng tên hoặc ID nhất quán để người trực có thể lần từ thành phần nghiệp vụ đến nơi đang chạy. Nếu một hộp đại diện cho nhiều replica, ghi rõ số lượng hoặc chính sách mở rộng thay vì để người đọc tự suy đoán.

## 4. Vẽ kiến trúc triển khai

Một deployment diagram hữu ích cần cho thấy đường lưu lượng và các ranh giới triển khai đủ để hiểu vùng lỗi, điểm kết nối và cách mở rộng.

### Thông tin cần thu thập

Với mỗi thành phần quan trọng, thu thập:

- Tên, vai trò nghiệp vụ và owner.
- Môi trường, tài khoản/project và nhà cung cấp.
- Region, zone, cluster, namespace hoặc runtime.
- Số replica/instance và chính sách autoscaling.
- CPU, memory, quota hoặc giới hạn quan trọng nếu cần cho capacity review.
- Ingress/egress, port/protocol và network boundary ở mức phù hợp.
- Endpoint và phụ thuộc trực tiếp.
- Health check, load balancing, failover và deployment strategy.
- Nguồn khai báo hạ tầng (IaC/manifest) và phiên bản đang chạy.

Không đưa secret, token, private key hoặc thông tin xác thực vào sơ đồ. Nếu cần thể hiện nơi cấp phát bí mật, ghi tên dịch vụ quản lý secret và tham chiếu an toàn.

### Bố cục theo ranh giới

Nên nhóm thành phần theo các ranh giới có ý nghĩa:

1. Người dùng hoặc hệ thống gọi bên ngoài.
2. Điểm vào công khai hoặc private endpoint.
3. Ranh giới mạng và vùng triển khai.
4. Workload ứng dụng và tác vụ nền.
5. Dữ liệu và dịch vụ dùng chung.
6. Hệ thống bên ngoài.
7. Hệ thống quan sát và quản trị.

Gắn nhãn môi trường, region và zone vào nhóm chứa thành phần. Nếu workload chạy đa zone, thể hiện phân bố. Nếu có DR region, thể hiện replica, backup hoặc workload dự phòng cùng điều kiện kích hoạt. Không vẽ mũi tên failover nếu cơ chế đó chưa được triển khai hoặc kiểm chứng.

### Ví dụ deployment architecture

Sơ đồ dưới đây minh họa một dịch vụ đặt hàng chạy trong một region chính, phân bố qua hai zone, dùng database, queue và các dịch vụ bên ngoài. Các nhãn chỉ có tính ví dụ.

~~~mermaid
flowchart TB
    USER[Người dùng] --> DNS[DNS / CDN / WAF]
    DNS --> LB[Load balancer / API Gateway]
    subgraph PROD[Production - Region chính]
        subgraph ZA[Availability Zone A]
            APIA[Order API replica A]
            WORKA[Order Worker A]
        end
        subgraph ZB[Availability Zone B]
            APIB[Order API replica B]
            WORKB[Order Worker B]
        end
        LB --> APIA
        LB --> APIB
        APIA --> DB[(Order Database)]
        APIB --> DB
        APIA --> Q[Message Queue]
        APIB --> Q
        Q --> WORKA
        Q --> WORKB
        WORKA --> DB
        WORKB --> DB
        APIA --> CACHE[(Cache)]
        APIB --> CACHE
    end
    WORKA --> PAY[Payment Provider]
    WORKB --> PAY
    WORKA --> MSG[Email / Notification Provider]
    WORKB --> MSG
    APIA -. telemetry .-> OBS[Logs / Metrics / Traces]
    APIB -. telemetry .-> OBS
    WORKA -. telemetry .-> OBS
    WORKB -. telemetry .-> OBS
~~~

Khi chuyển ví dụ thành sơ đồ thực tế, cần bổ sung account/project, subnet hoặc network boundary cần thiết, region/zone thực, replica policy, data store location, service owner và các phụ thuộc dùng chung. Cần chỉ rõ nếu database hoặc cache chỉ nằm trong một zone, vì điều đó có thể tạo giới hạn về khả năng chịu lỗi.

### Thể hiện khả năng mở rộng và miền lỗi

Sơ đồ nên trả lời được:

- Khi tải tăng, thành phần nào được scale ngang/dọc và giới hạn là gì?
- Load balancer có loại bỏ instance lỗi không?
- Database có replica, failover tự động hay thao tác thủ công?
- Queue có thể tích tụ khi worker ngừng không?
- Có quota hoặc giới hạn kết nối ở dịch vụ bên ngoài không?
- Một region hoặc dependency dùng chung có thể làm toàn bộ chức năng dừng không?

Đừng đánh đồng nhiều replica với high availability. Nếu mọi replica cùng phụ thuộc vào một database đơn vùng, một DNS zone, một KMS endpoint hoặc một nhà cung cấp duy nhất, đó vẫn có thể là điểm lỗi đơn. Hãy ghi rõ miền lỗi và phụ thuộc chung.

## 5. Vẽ luồng xử lý đầu cuối cho chức năng quan trọng

Luồng xử lý nên bắt đầu từ mục tiêu của người dùng và kết thúc tại kết quả mà hệ thống cam kết. Đừng chỉ vẽ chuỗi lời gọi API; cần thể hiện các quyết định nghiệp vụ, cập nhật dữ liệu và thời điểm xác nhận.

### Xác định actor và sự kiện khởi đầu

Actor có thể là người dùng, hệ thống đối tác, lịch chạy hoặc một worker. Sự kiện khởi đầu cần rõ ràng, ví dụ “người dùng gửi yêu cầu đặt hàng hợp lệ” thay vì “API được gọi”.

Xác định điều kiện đầu vào, danh tính, quyền, dữ liệu bắt buộc và trạng thái trước khi xử lý. Nếu luồng có nhiều điểm bắt đầu, hãy vẽ các luồng riêng hoặc chỉ rõ nhánh.

### Ghi thứ tự xử lý và ranh giới giao dịch

Với mỗi bước, ghi:

- Thành phần thực hiện.
- Hành động hoặc quyết định nghiệp vụ.
- Dữ liệu được đọc/ghi.
- Lời gọi đồng bộ hay thông điệp bất đồng bộ.
- Điều kiện thành công và thất bại.
- Timeout, retry, idempotency hoặc cơ chế chống trùng.
- Kết quả được trả cho người dùng hoặc chuyển sang bước kế tiếp.

Phân biệt “đã nhận yêu cầu”, “đã ghi nhận giao dịch”, “đã xử lý xong” và “đã hoàn tất với hệ thống bên ngoài”. Những trạng thái này không đồng nghĩa. Ví dụ, API có thể trả về HTTP 202 sau khi ghi một yêu cầu vào queue; điều đó chỉ xác nhận đã tiếp nhận, chưa khẳng định thanh toán hoặc giao hàng đã hoàn tất.

### Luồng đồng bộ và bất đồng bộ

Trong luồng đồng bộ, caller chờ kết quả từ dependency. Độ trễ hoặc lỗi của dependency có thể trực tiếp ảnh hưởng trải nghiệm người dùng. Cần thể hiện timeout, retry, circuit breaker và thời hạn xử lý tổng.

Trong luồng bất đồng bộ, caller thường nhận xác nhận sau khi sự kiện hoặc công việc được ghi nhận. Worker xử lý sau đó. Cần thể hiện queue/topic, consumer, delivery semantics, retry, dead-letter queue, replay và cách người dùng tra cứu trạng thái cuối cùng.

Một message broker không tự đảm bảo nghiệp vụ chỉ chạy một lần. Nhiều hệ thống cung cấp giao nhận ít nhất một lần, nên consumer cần idempotency hoặc cơ chế đối soát để xử lý thông điệp lặp.

### Ví dụ sequence diagram: đặt hàng

Luồng sau minh họa một cách thiết kế phổ biến. Hệ thống thật có thể dùng kiến trúc khác; cần thể hiện đúng thứ tự và cam kết thực tế.

~~~mermaid
sequenceDiagram
    actor User as Người dùng
    participant API as Order API
    participant Auth as Identity Service
    participant DB as Order Database
    participant Q as Message Queue
    participant Worker as Payment Worker
    participant Pay as Payment Provider
    participant Notify as Notification Service

    User->>API: Gửi yêu cầu đặt hàng + idempotency key
    API->>Auth: Xác thực và kiểm tra quyền
    Auth-->>API: Danh tính hợp lệ
    API->>DB: Kiểm tra và tạo đơn ở trạng thái PENDING
    API->>DB: Ghi outbox event trong cùng transaction
    DB-->>API: Commit thành công
    API-->>User: Trả mã đơn và trạng thái PENDING
    Q->>Worker: Chuyển event từ outbox
    Worker->>Pay: Yêu cầu thanh toán
    Pay-->>Worker: Kết quả thanh toán
    Worker->>DB: Cập nhật trạng thái đơn
    Worker->>Notify: Yêu cầu gửi thông báo
    Notify-->>User: Thông báo kết quả
~~~

Sơ đồ cần được bổ sung các nhánh lỗi: xác thực thất bại, database không ghi được, event chưa được publish, payment timeout nhưng kết quả chưa rõ, thông điệp bị gửi lại và notification thất bại. Đặc biệt, timeout từ payment provider không nhất thiết có nghĩa là thanh toán thất bại; hệ thống có thể cần truy vấn trạng thái hoặc đối soát trước khi thử lại.

### Ví dụ flowchart: trạng thái xử lý đơn hàng

~~~mermaid
flowchart TD
    A[Nhận yêu cầu đặt hàng] --> B{Xác thực hợp lệ?}
    B -- Không --> X[Trả lỗi xác thực]
    B -- Có --> C{Idempotency key đã xử lý?}
    C -- Có --> D[Trả lại kết quả đã lưu]
    C -- Không --> E[Kiểm tra dữ liệu và tồn kho]
    E --> F{Có thể tạo đơn?}
    F -- Không --> Y[Trả lỗi nghiệp vụ]
    F -- Có --> G[Ghi đơn PENDING và outbox event]
    G --> H{Commit thành công?}
    H -- Không --> Z[Trả lỗi / cho phép thử lại an toàn]
    H -- Có --> I[Trả mã đơn PENDING]
    I --> J[Worker xử lý thanh toán]
    J --> K{Kết quả thanh toán?}
    K -- Thành công --> L[Cập nhật CONFIRMED]
    K -- Thất bại rõ ràng --> M[Cập nhật PAYMENT_FAILED]
    K -- Chưa rõ --> N[Đối soát / truy vấn trạng thái]
    L --> O[Thông báo kết quả]
    M --> O
    N --> J
~~~

Nhánh “chưa rõ” cần giới hạn số lần truy vấn và có quy trình chuyển cấp khi trạng thái không thể xác định. Không nên tự động lặp yêu cầu thanh toán khi chưa biết lần trước đã được nhà cung cấp xử lý hay chưa.

## 6. Mô tả dependency và mức độ quan trọng

Một dependency là thành phần hoặc hệ thống mà chức năng cần để hoàn thành công việc. Dependency có thể nằm trong cùng dịch vụ, do nền tảng nội bộ cung cấp hoặc thuộc bên thứ ba.

### Phân loại dependency

| Loại | Ví dụ | Câu hỏi vận hành |
|---|---|---|
| Runtime dependency | Database, cache, queue, identity, payment API | Nếu không khả dụng, chức năng nào dừng hoặc suy giảm? |
| Control-plane dependency | DNS, secrets manager, KMS, container registry, deployment platform | Có thể triển khai, xác thực, scale hoặc phục hồi khi thành phần này lỗi không? |
| Data dependency | Master data, search index, object storage, data stream | Dữ liệu có đủ mới, đúng và sẵn sàng không? |
| External dependency | Nhà cung cấp thanh toán, email/SMS, SaaS, đối tác | SLA, quota, support và escalation path là gì? |
| Human/operational dependency | On-call, approver, nhóm hỗ trợ, thao tác thủ công | Có người và quyền phù hợp khi cần hành động không? |

Một số dependency không nằm trên đường đi của từng request nhưng vẫn quan trọng trong sự cố. Ví dụ, KMS có thể không được gọi cho mọi thao tác đọc dữ liệu, nhưng nếu KMS không khả dụng khi khôi phục database thì quy trình DR có thể thất bại.

### Đánh giá criticality

Với mỗi dependency, hãy ghi:

- Chức năng nào phụ thuộc vào nó.
- Có bắt buộc để hoàn tất hay có thể suy giảm chức năng?
- Lời gọi đồng bộ hay bất đồng bộ.
- Mức độ quan trọng với SLI/SLO.
- Timeout, retry, quota và giới hạn.
- Cách phát hiện lỗi và người nhận cảnh báo.
- Fallback, cache, queue, circuit breaker hoặc phương án thay thế.
- Owner nội bộ và đầu mối hỗ trợ của nhà cung cấp.
- Hệ quả dữ liệu nếu dependency trả kết quả chậm, lặp hoặc sai.

Có thể phân loại đơn giản:

- **Critical:** không thể hoàn thành hành trình thiết yếu nếu dependency lỗi; cần cảnh báo, runbook và phương án giảm thiểu rõ ràng.
- **Important:** chức năng có thể suy giảm hoặc chậm, nhưng có cách duy trì một phần dịch vụ.
- **Optional:** chức năng phụ có thể tắt hoặc trì hoãn mà không làm hỏng giao dịch cốt lõi.

Mức phân loại phải gắn với từng chức năng. Cùng một dịch vụ gửi email có thể là optional đối với thao tác đặt hàng nhưng critical đối với quy trình xác nhận một hành động bảo mật. Không nên gán criticality chỉ theo tên sản phẩm hoặc hợp đồng nhà cung cấp.

### Bảng dependency mẫu

| Dependency | Chức năng sử dụng | Criticality | Failure mode cần xét | Kiểm soát cần ghi |
|---|---|---|---|---|
| Identity provider | Đăng nhập, xác thực API | Critical với luồng có bảo vệ | Timeout, từ chối token, key rotation lỗi | Cache/JWKS phù hợp, timeout, alert, fallback an toàn |
| Order database | Tạo và đọc đơn hàng | Critical | Mất kết nối, failover, lock, hết connection | Replica, backup, pool limit, restore runbook |
| Message queue | Xử lý tác vụ nền | Critical với bước bất đồng bộ | Queue unavailable, backlog, duplicate, poison message | Retry policy, DLQ, idempotency, lag alert |
| Payment provider | Thu tiền | Critical với thanh toán | Timeout, quota, trạng thái không xác định | Idempotency, status inquiry, reconciliation, escalation |
| Notification provider | Gửi email/SMS | Có thể optional sau khi ghi nhận đơn | Rate limit, outage, bounce | Queue, retry, DLQ, gửi lại |

## 7. Thể hiện lỗi, timeout và hành vi suy giảm

Sơ đồ chỉ mô tả đường thành công chưa đủ để hỗ trợ readiness. Người vận hành cần biết các lỗi có thể xảy ra ở đâu và hệ thống sẽ phản ứng thế nào.

### Các failure mode thường gặp

- **Unavailable:** dependency không nhận kết nối hoặc trả lỗi ngay.
- **Slow response:** dependency phản hồi quá chậm, giữ connection/thread và gây nghẽn dây chuyền.
- **Partial failure:** một phần replica, zone hoặc partition lỗi trong khi phần còn lại vẫn hoạt động.
- **Stale data:** replica hoặc cache chưa cập nhật, khiến quyết định nghiệp vụ dựa trên dữ liệu cũ.
- **Duplicate delivery:** message được xử lý nhiều lần hoặc caller gửi lại yêu cầu sau timeout.
- **Unknown outcome:** caller không biết thao tác đã được thực hiện ở dependency hay chưa.
- **Capacity exhaustion:** hết connection, thread, queue quota, storage hoặc rate limit.
- **Credential/configuration failure:** secret hết hạn, certificate lỗi, policy thay đổi hoặc cấu hình sai.
- **Cascading failure:** retry, timeout dài hoặc backlog làm lỗi lan sang các thành phần khác.

Với mỗi failure mode, ghi dấu hiệu phát hiện, tác động đến người dùng, cách giảm thiểu, người xử lý và điều kiện phục hồi.

### Timeout và retry

Timeout cần được thiết lập theo ngân sách độ trễ đầu cuối. Nếu một request có deadline 3 giây, không thể để ba dependency lần lượt chờ 3 giây mỗi dependency. Cần phân bổ timeout theo từng bước, tính cả network và thời gian xử lý, đồng thời truyền deadline hoặc cancellation khi nền tảng hỗ trợ.

Retry có thể giúp vượt qua lỗi tạm thời nhưng cũng có thể khuếch đại tải. Cần:

- Chỉ retry các lỗi có khả năng tạm thời và thao tác có thể thử lại an toàn.
- Dùng giới hạn số lần retry, backoff và jitter.
- Có ngân sách retry và deadline tổng.
- Tránh retry ở nhiều lớp cùng lúc gây nhân số request.
- Dùng idempotency key hoặc deduplication cho thao tác ghi.
- Với kết quả không xác định, truy vấn hoặc đối soát trạng thái trước khi gửi lại.

### Circuit breaker, bulkhead và fallback

- **Circuit breaker:** tạm ngừng gọi dependency đang lỗi để tránh tiếp tục tạo tải; cần có trạng thái half-open và cách phục hồi.
- **Bulkhead:** cô lập pool kết nối, thread hoặc queue để một dependency không chiếm hết tài nguyên của toàn dịch vụ.
- **Fallback:** dùng dữ liệu cache, kết quả gần nhất hoặc chức năng thay thế khi phù hợp. Fallback phải công bố giới hạn và không làm sai nghiệp vụ.
- **Rate limit/load shedding:** giới hạn lưu lượng khi gần cạn năng lực để bảo vệ chức năng cốt lõi.
- **Queue và DLQ:** tách xử lý khỏi request người dùng, giữ lại thông điệp lỗi để điều tra và phát lại có kiểm soát.

Không phải chức năng nào cũng nên fail open. Với kiểm tra quyền truy cập hoặc giao dịch tài chính, cho phép tiếp tục khi dependency bảo mật không khả dụng có thể tạo rủi ro nghiêm trọng. Cần ghi rõ lựa chọn fail-open/fail-closed và người phê duyệt.

### Bảng failure analysis mẫu

| Điểm lỗi | Triệu chứng | Tác động | Hành vi mong muốn | Bằng chứng |
|---|---|---|---|---|
| Identity timeout | Đăng nhập/API chậm hoặc lỗi | Không thể xác thực | Timeout ngắn, cảnh báo, xử lý cache/token theo chính sách | Test outage, dashboard latency |
| Database unavailable | Ghi/đọc đơn lỗi | Không thể tạo hoặc tra cứu đơn | Failover/rollback phù hợp, bảo toàn tính toàn vẹn | Restore/failover exercise |
| Payment timeout | Trạng thái thanh toán chưa rõ | Nguy cơ tính tiền trùng hoặc đơn treo | Inquiry/reconciliation trước retry | Test idempotency và trạng thái không xác định |
| Queue backlog | Đơn ở trạng thái chờ lâu | Chậm xác nhận | Alert theo lag/age, scale consumer, DLQ | Diễn tập backlog và replay |
| Notification outage | Không gửi được email/SMS | Người dùng chậm nhận thông tin | Giữ tác vụ và retry có giới hạn | Test retry/DLQ |

## 8. Bảo đảm tính nhất quán giữa sơ đồ, dữ liệu và hệ thống thật

Sơ đồ chỉ đáng tin khi có thể đối chiếu với triển khai. Sơ đồ vẽ từ trí nhớ hoặc từ kiến trúc dự kiến có thể bỏ sót tài nguyên cũ, dependency mới hoặc luồng dữ liệu phát sinh sau khi go-live.

### Thu thập bằng chứng từ nhiều nguồn

Các nguồn thường dùng:

- Infrastructure as Code, manifest và pipeline: cấu hình mong muốn và thay đổi đã khai báo.
- Cloud inventory hoặc API quản trị: tài nguyên thực tế, region, network và dịch vụ được cấp phát.
- Cluster/runtime inventory: workload, replica, namespace, version và trạng thái.
- Service catalog/CMDB: owner, quan hệ dịch vụ và phân loại.
- API specification và contract: giao diện, giao thức và dependency.
- Distributed trace: đường đi thực tế của request và thời gian từng span.
- Application log và audit log: nhánh xử lý, lỗi và thao tác thay đổi.
- Metrics và dashboard: lưu lượng, latency, saturation, error rate và queue lag.
- Network flow hoặc service mesh telemetry: kết nối giữa workload và endpoint.
- Tài liệu nhà cung cấp: giới hạn, vùng phục vụ, SLA và hỗ trợ.

Không nguồn nào tự nó đầy đủ. IaC mô tả trạng thái mong muốn nhưng có thể chưa phản ánh drift; trace chỉ cho thấy đường đi đã quan sát trong khoảng thời gian thu thập; service catalog có thể chưa cập nhật owner. Hãy đối chiếu và ghi rõ phần chưa xác minh.

### Quy trình xác minh sơ đồ

1. Chọn một chức năng và một môi trường cụ thể.
2. Lần theo request hoặc event từ điểm khởi đầu đến kết quả.
3. Đối chiếu từng thành phần với inventory và cấu hình runtime.
4. So sánh lời gọi thể hiện trên sơ đồ với trace, log hoặc network flow.
5. Xác minh data store, transaction boundary và cơ chế đồng bộ/bất đồng bộ.
6. Kiểm tra các dependency đã khai báo có thực sự được gọi, và có dependency nào chưa được ghi nhận.
7. Kiểm tra owner, cảnh báo và runbook của các thành phần critical.
8. Ghi ngày xác minh, người xác minh, nguồn bằng chứng và sai lệch cần xử lý.

Nếu không thể quan sát một dependency do giới hạn của nhà cung cấp, hãy ghi rõ đây là giả định hoặc thông tin do nhà cung cấp cung cấp, cùng cách kiểm tra thay thế. Không trình bày giả định như sự thật đã xác minh.

### Quản lý phiên bản sơ đồ

Nên lưu sơ đồ cùng repository hoặc hệ thống tài liệu có kiểm soát phiên bản. Mỗi thay đổi cần cho biết:

- Ngày và người cập nhật.
- Thành phần, dependency hoặc flow thay đổi.
- Liên kết change request/release liên quan.
- Nguồn bằng chứng.
- Người review và trạng thái xác minh.

Sơ đồ nên được cập nhật trong cùng thay đổi làm biến đổi kiến trúc hoặc luồng xử lý. Có thể tự động phát hiện diff IaC hoặc manifest để nhắc cập nhật, nhưng vẫn cần review của người hiểu nghiệp vụ và vận hành.

## 9. Dùng sơ đồ trong Operational Readiness Review

ORR dùng sơ đồ để kiểm tra các giả định về kiến trúc và luồng xử lý có phù hợp với cách dịch vụ sẽ vận hành hay không.

### Câu hỏi về kiến trúc triển khai

- Sơ đồ có đúng môi trường, phiên bản và phạm vi dịch vụ không?
- Region, zone, cluster, network boundary và endpoint có được xác minh không?
- Các thành phần critical có owner và số lượng replica/cơ chế mở rộng rõ ràng không?
- Có điểm lỗi đơn hoặc dependency dùng chung chưa được kiểm soát không?
- Có phân biệt rõ runtime dependency và control-plane dependency không?
- Cơ chế failover, backup và DR trên sơ đồ đã được thử nghiệm chưa?

### Câu hỏi về luồng xử lý

- Các chức năng quan trọng đã có luồng đầu cuối từ actor đến kết quả chưa?
- Có thể xác định bước nào đồng bộ, bất đồng bộ và ranh giới transaction không?
- Thời điểm xác nhận với người dùng có được mô tả chính xác không?
- Timeout, retry, duplicate, unknown outcome và dead-letter path đã được xem xét chưa?
- Trạng thái dữ liệu có thể đối soát sau lỗi không?
- Luồng lỗi có dẫn tới cảnh báo và runbook cụ thể không?

### Câu hỏi về dependency và vận hành

- Dependency có criticality, owner, giới hạn và escalation path không?
- Hệ thống có bảo vệ khỏi cascading failure không?
- Dashboard có quan sát được các bước quan trọng trong flow không?
- Alert có phản ánh triệu chứng người dùng và tín hiệu nguyên nhân không?
- Người trực có thể dùng sơ đồ để khoanh vùng và xử lý sự cố không?
- Các phát hiện từ ORR có owner, deadline và bằng chứng đóng không?

Nếu sơ đồ chỉ thể hiện luồng thành công, không có dependency owner hoặc không thể xác định vị trí dữ liệu, đó là khoảng trống readiness cần được xử lý trước khi bàn giao.

## 10. Ví dụ: phân tích một sự cố theo sơ đồ

Giả sử sau khi triển khai phiên bản mới, tỷ lệ đơn hàng được xác nhận giảm. API vẫn trả về HTTP 202 nên dashboard kiểm tra HTTP success chưa phát hiện ngay vấn đề. Sơ đồ flow cho thấy API chỉ ghi đơn PENDING và phát sự kiện qua outbox; worker mới gọi payment provider và cập nhật trạng thái cuối cùng.

Người trực có thể điều tra theo thứ tự:

1. Kiểm tra SLI tỷ lệ đơn hoàn tất và độ trễ từ PENDING đến trạng thái cuối.
2. Kiểm tra queue lag, tuổi thông điệp cũ nhất, số lần retry và DLQ.
3. Dùng trace/log để xác định worker có nhận thông điệp và có gọi payment provider không.
4. Kiểm tra timeout, quota và lỗi từ payment provider.
5. Xác minh trạng thái giao dịch trước khi phát lại thông điệp để tránh tính tiền trùng.
6. Nếu backlog tăng, đánh giá capacity của worker và database trước khi scale.
7. Cập nhật trạng thái đơn, thông báo cho nhóm hỗ trợ và xác nhận người dùng có thể tra cứu kết quả.

Nếu sơ đồ chỉ vẽ “API → Database” thì đội vận hành có thể kết luận sai rằng đơn hàng đã hoàn tất khi API ghi thành công. Sơ đồ flow chỉ rõ queue, worker và payment provider giúp xác định đúng ranh giới hoàn tất và nơi cần quan sát.

## 11. Mẫu thông tin cho một sơ đồ

Có thể lưu metadata kèm sơ đồ để thống nhất phạm vi và trách nhiệm. Ví dụ YAML sau chỉ là mẫu mô tả, không phải cấu hình hạ tầng:

~~~yaml
service: "<service-name>"
owner: "<service-owner>"
environment: "production"
version_or_release: "<release-id>"
last_verified_at: "<YYYY-MM-DD>"

views:
  - name: "deployment"
    purpose: "Thể hiện footprint, network boundary và miền lỗi"
    source_references:
      - "<iac-or-inventory-reference>"
    verified_by: "<reviewer>"
  - name: "critical-order-flow"
    purpose: "Theo dõi yêu cầu đặt hàng từ tiếp nhận đến kết quả"
    source_references:
      - "<api-contract-reference>"
      - "<trace-or-runbook-reference>"
    verified_by: "<reviewer>"

critical_functions:
  - name: "place-order"
    sli_reference: "<sli-definition>"
    slo_reference: "<slo-definition>"
    dependencies:
      - "<order-database>"
      - "<message-queue>"
      - "<payment-provider>"
    runbook_reference: "<runbook-location>"

known_gaps:
  - description: "<unverified-dependency-or-flow>"
    owner: "<responsible-team>"
    due_date: "<YYYY-MM-DD>"
~~~

Giữ các giá trị nhạy cảm ở hệ thống có kiểm soát truy cập. Sơ đồ dùng cho nhiều đối tượng có thể cần bản tổng quan không chứa chi tiết nội bộ nhạy cảm và bản vận hành chi tiết dành cho người có quyền.

## 12. Checklist trước khi bàn giao

Trước khi xem sơ đồ là bằng chứng readiness, hãy xác nhận:

- [ ] Phạm vi dịch vụ, môi trường, release và chức năng được mô tả rõ.
- [ ] Deployment architecture có điểm vào, workload, runtime, region/zone, network boundary và data store.
- [ ] Các thành phần logic liên kết được với tài nguyên triển khai và owner.
- [ ] Replica, autoscaling, miền lỗi, điểm lỗi đơn và cơ chế failover được thể hiện chính xác.
- [ ] Các chức năng quan trọng có processing flow từ actor đến kết quả cuối cùng.
- [ ] Lời gọi đồng bộ/bất đồng bộ, transaction boundary, event, queue và thời điểm xác nhận được mô tả.
- [ ] Dependency có criticality, owner, timeout, retry, quota và escalation path.
- [ ] Các failure mode quan trọng có hành vi suy giảm, fallback, đối soát và cách phục hồi.
- [ ] Sơ đồ được đối chiếu với IaC, inventory, runtime, trace/log hoặc bằng chứng phù hợp.
- [ ] Có ngày cập nhật, người xác minh và liên kết runbook/SLI/SLO.
- [ ] Không có secret hoặc thông tin xác thực trong sơ đồ.
- [ ] Các sai lệch và khoảng trống có owner, thời hạn và tiêu chí đóng.

## Kết luận

Kiến trúc triển khai và luồng xử lý là hai góc nhìn cần thiết để hiểu một dịch vụ trong production. Sơ đồ triển khai cho biết workload và dependency nằm ở đâu, kết nối qua ranh giới nào và chịu ảnh hưởng bởi miền lỗi nào. Sơ đồ luồng xử lý cho biết chức năng quan trọng được thực hiện qua những bước nào, dữ liệu thay đổi ra sao và khi lỗi xảy ra hệ thống phản ứng thế nào.

Khi sơ đồ được chọn theo hành trình người dùng, đối chiếu với inventory và telemetry, gắn với owner, SLI/SLO và runbook, đội ngũ có thể dùng chúng để phát hiện điểm yếu trước go-live, khoanh vùng sự cố và chứng minh mức sẵn sàng trong Operational Readiness Review. Sơ đồ cần được cập nhật cùng thay đổi hệ thống để tiếp tục phản ánh đúng dịch vụ đang vận hành.
