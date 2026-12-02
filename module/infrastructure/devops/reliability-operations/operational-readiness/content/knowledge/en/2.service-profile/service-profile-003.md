# Lập danh mục điểm vào, API, luồng dữ liệu và tác vụ nền

Một dịch vụ chỉ sẵn sàng vận hành khi đội ngũ hiểu được cách lưu lượng đi vào, cách các thành phần giao tiếp, dữ liệu di chuyển qua hệ thống và những công việc vẫn tiếp tục chạy khi không có yêu cầu trực tiếp từ người dùng. Vì vậy, hồ sơ dịch vụ cần mô tả được toàn bộ bề mặt vận hành này bằng một danh mục có chủ sở hữu, có bằng chứng và có thể cập nhật.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, việc lập danh mục là một phần của Operational Readiness Review (ORR). Mục tiêu của module là đánh giá mức sẵn sàng vận hành trước khi đưa dịch vụ vào production, từ quyền sở hữu, SLI/SLO và năng lực hệ thống đến cảnh báo, runbook và ứng phó sự cố. Danh mục điểm vào, API, luồng dữ liệu và tác vụ nền cung cấp bản đồ để nhóm ORR xác định điều gì cần được bảo vệ, đo lường, vận hành và khôi phục.

Danh mục tốt phải trả lời được các câu hỏi thực tế: Ai gọi dịch vụ? Lời gọi đi qua những lớp nào? Giao diện nào được hỗ trợ? Dữ liệu nào được đọc, ghi hoặc chuyển tiếp? Công việc nền nào có thể làm tăng tải hoặc gây trễ? Khi một phụ thuộc gặp lỗi, phần nào của dịch vụ bị ảnh hưởng và ai chịu trách nhiệm xử lý?

## 1. Phân biệt bốn nhóm cần kiểm kê

Các nhóm dưới đây có liên quan nhưng không đồng nghĩa. Một điểm vào là nơi lưu lượng hoặc sự kiện đi vào ranh giới dịch vụ; API là hợp đồng giao tiếp được cung cấp hoặc tiêu thụ; luồng dữ liệu mô tả dữ liệu đi từ đâu đến đâu; tác vụ nền là công việc được kích hoạt theo lịch, theo hàng đợi hoặc theo điều kiện nội bộ.

| Nhóm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Điểm vào (entry point) | Lưu lượng hoặc sự kiện đi vào dịch vụ bằng đường nào? | Gateway, webhook, message consumer, cổng quản trị, lịch chạy batch |
| API và hợp đồng | Thành phần nào gọi giao diện nào, theo giao thức và quy tắc gì? | `POST /orders`, gRPC method, GraphQL query, event contract |
| Luồng dữ liệu | Dữ liệu được tạo, đọc, biến đổi, lưu trữ và chuyển giao ra sao? | Request ghi cơ sở dữ liệu rồi phát `OrderCreated` |
| Tác vụ nền | Công việc nào chạy độc lập với request đồng bộ? | Consumer xử lý sự kiện, tác vụ đối soát, job dọn dữ liệu |

Một API có thể được truy cập qua nhiều điểm vào, chẳng hạn qua gateway nội bộ và gateway công khai. Một luồng dữ liệu có thể đi qua nhiều API và hàng đợi. Một consumer vừa là điểm vào của dịch vụ theo nghĩa vận hành, vừa kích hoạt một luồng dữ liệu và một xử lý nền. Khi kiểm kê, hãy ghi nhận mối liên hệ giữa các nhóm thay vì cố ép mỗi thành phần chỉ thuộc một nhóm.

## 2. Xác định ranh giới và phạm vi kiểm kê

Trước khi thu thập danh sách, cần xác định dịch vụ đang được đánh giá gồm những thành phần nào. Ghi rõ tên dịch vụ, mục đích nghiệp vụ, môi trường, nhóm sở hữu, ranh giới triển khai và các thành phần được vận hành cùng nhau. Làm rõ những hệ thống nào nằm ngoài ranh giới nhưng là phụ thuộc của dịch vụ, ví dụ nhà cung cấp định danh, cổng thanh toán, dịch vụ email hoặc nền tảng dữ liệu.

Không nên dùng tên repository hay tên deployment làm ranh giới duy nhất. Một dịch vụ có thể gồm nhiều workload, worker và datastore; ngược lại, một workload có thể phục vụ nhiều chức năng. Hãy dùng cách phân chia phản ánh trách nhiệm vận hành và đường đi của lưu lượng trong production.

Phạm vi kiểm kê nên bao gồm:

- Lưu lượng từ người dùng, hệ thống đối tác, dịch vụ nội bộ và công cụ quản trị.
- Giao diện đồng bộ như HTTP, gRPC hoặc GraphQL, cùng giao diện bất đồng bộ như topic, queue và event subscription.
- Dữ liệu đi qua cơ sở dữ liệu, cache, object storage, data lake hoặc hệ thống bên ngoài.
- Tác vụ theo lịch, consumer, worker, tác vụ khởi chạy thủ công và tiến trình định kỳ.
- Các đường quản trị và vận hành có thể thay đổi trạng thái production, chẳng hạn endpoint quản trị, lệnh vận hành hoặc thao tác replay thông điệp.

Ghi rõ điều gì nằm ngoài phạm vi và lý do. Nếu một thành phần dùng chung do nhóm khác quản lý, vẫn ghi nó như một phụ thuộc và liên kết đến chủ sở hữu hoặc hồ sơ tương ứng. “Không thuộc dịch vụ” không có nghĩa là “không ảnh hưởng đến dịch vụ”.

## 3. Thu thập bằng chứng từ hệ thống thực tế

Danh mục chỉ đáng tin khi có thể lần theo bằng chứng. Tài liệu thiết kế có thể mô tả ý định, trong khi cấu hình triển khai hoặc lưu lượng production cho thấy hệ thống đang hoạt động như thế nào. Hãy đối chiếu nhiều nguồn và ghi ngày xác minh.

Các nguồn thường hữu ích gồm:

| Nguồn | Thông tin có thể xác minh |
|---|---|
| API specification, schema registry | Route, method, message schema, phiên bản và hợp đồng |
| Cấu hình gateway, ingress, service mesh | Host, path, routing, TLS, authentication, timeout và rate limit |
| Cấu hình ứng dụng và dependency injection | Listener, controller, client, scheduler và cấu hình kết nối |
| Hạ tầng triển khai và orchestration | Workload, replica, port, service account, autoscaling và health check |
| Broker, queue và event platform | Topic, subscription, consumer group, retention, partition và DLQ |
| Cơ sở dữ liệu và storage | Schema, quyền truy cập, bản sao, backup và nơi lưu dữ liệu |
| Metrics, logs, traces và dashboard | Lưu lượng thực, lỗi, độ trễ, tần suất chạy và quan hệ giữa các thành phần |
| Runbook, lịch trực và service catalog | Chủ sở hữu, cách xử lý, escalation và phụ thuộc vận hành |

Nên phân biệt ba trạng thái bằng chứng:

- **Đã xác minh:** có cấu hình hoặc quan sát runtime khớp với mô tả, có nguồn và thời điểm kiểm tra.
- **Được khai báo:** xuất hiện trong tài liệu hoặc cấu hình nhưng chưa xác nhận đang hoạt động trong môi trường mục tiêu.
- **Chưa rõ:** chưa tìm được nguồn đáng tin hoặc các nguồn đang mâu thuẫn.

Không tự đánh dấu một endpoint là đã ngừng sử dụng chỉ vì không thấy traffic trong một khoảng ngắn. Có thể endpoint chỉ được gọi theo mùa, bởi một đối tác ít hoạt động hoặc trong quy trình khôi phục. Việc loại bỏ cần bằng chứng về chủ sở hữu, người tiêu thụ và kế hoạch deprecation.

Mỗi bản ghi nên có nguồn tham chiếu cụ thể, chẳng hạn đường dẫn OpenAPI, tên cấu hình, dashboard, trace hoặc runbook. Ghi nhận cả người xác minh và ngày xác minh để reviewer biết thông tin còn mới hay không.

## 4. Lập danh mục điểm vào

Điểm vào là nơi một luồng bên ngoài hoặc một tiến trình độc lập bắt đầu tương tác với dịch vụ. Kiểm kê điểm vào giúp phát hiện các đường truy cập bị bỏ quên, các chính sách bảo vệ không đồng nhất và các đường vận hành có thể gây tác động lớn.

### 4.1. Các loại điểm vào phổ biến

| Loại | Nội dung cần ghi nhận | Rủi ro vận hành cần xem xét |
|---|---|---|
| Public ingress hoặc API gateway | Host, path, route đích, TLS, WAF, xác thực | Lưu lượng đột biến, tấn công, cấu hình route sai |
| Internal ingress hoặc service mesh | Caller được phép, policy mạng, identity dịch vụ | Truy cập ngang không mong muốn, phụ thuộc mesh |
| Webhook | Nhà gửi, cơ chế xác minh chữ ký, retry của bên gửi | Gửi trùng, giả mạo, burst traffic |
| Message consumer | Broker, topic/queue, consumer group, subscription | Backlog, poison message, rebalance, DLQ |
| Kênh quản trị | Người dùng/nhóm được phép, cách xác thực, audit log | Thao tác nhầm hoặc đặc quyền quá rộng |
| CLI hoặc tác vụ thủ công | Lệnh, quyền thực thi, tham số, môi trường đích | Chạy nhầm môi trường, lặp thao tác, thiếu audit |
| Scheduler hoặc trigger định kỳ | Lịch, timezone, điều kiện kích hoạt | Chạy đồng thời, lệch lịch, dồn tải sau gián đoạn |

### 4.2. Trường thông tin cho từng điểm vào

Một bản ghi điểm vào nên có tối thiểu:

| Trường | Ý nghĩa |
|---|---|
| `entry_id` | Mã định danh ổn định trong danh mục |
| Tên và loại | Tên dễ hiểu cùng loại điểm vào |
| Nguồn gọi | Người dùng, hệ thống, workload, broker hoặc operator |
| Đích xử lý | Workload, handler hoặc consumer nhận lưu lượng |
| Giao thức và địa chỉ | HTTP host/path, gRPC service, topic, queue hoặc lệnh |
| Kiểm soát truy cập | Authentication, authorization, network policy, chữ ký hoặc quyền IAM |
| Giới hạn lưu lượng | Rate limit, concurrency, quota, payload size hoặc giới hạn broker |
| Timeout và retry | Thời gian chờ, số lần thử, backoff và nơi kết thúc khi thất bại |
| Quan sát | Metric, log, trace, dashboard và alert liên quan |
| Chủ sở hữu | Nhóm chịu trách nhiệm kỹ thuật và nhóm vận hành |
| Bằng chứng | Nguồn cấu hình/runtime, người xác minh và ngày kiểm tra |

Với điểm vào công khai, kiểm tra TLS, xác thực, phân quyền, giới hạn tốc độ, kích thước request và cơ chế chống lạm dụng. Với điểm vào nội bộ, xác định rõ workload nào được gọi và quyền cần thiết; nhãn “internal” không thay thế cho xác thực và phân quyền. Với webhook, kiểm tra chữ ký, timestamp hoặc nonce chống replay, cách xử lý request trùng và cách phản hồi khi xử lý bất đồng bộ.

Với consumer, ghi rõ cách broker phân phối thông điệp, quy tắc acknowledgment, thời gian visibility/lease, số lần retry, backoff và chính sách DLQ. Nếu consumer xử lý theo batch, hãy ghi kích thước batch và hành vi khi chỉ một phần bản ghi thất bại.

## 5. Lập danh mục API và hợp đồng giao tiếp

Danh mục API cần bao gồm cả API dịch vụ cung cấp và API mà dịch vụ tiêu thụ. API tiêu thụ là phụ thuộc có thể làm gián đoạn dịch vụ, vì vậy không được bỏ qua chỉ vì nó không xuất hiện trong tài liệu public.

### 5.1. Thông tin cần có

| Trường | Nội dung |
|---|---|
| Tên, phiên bản và mục đích | API giải quyết chức năng nào, phiên bản hợp đồng nào đang dùng |
| Consumer và provider | Ai gọi, ai cung cấp, nhóm nào sở hữu mỗi phía |
| Giao thức và operation | HTTP method/path, gRPC method, GraphQL operation hoặc loại message |
| Schema | Request, response, event schema, trường bắt buộc và giới hạn payload |
| Bảo mật | Identity, scope/role, cơ chế truyền credential và dữ liệu nhạy cảm |
| Hiệu năng | Timeout, giới hạn kích thước, rate limit, concurrency và pagination |
| Ngữ nghĩa lỗi | Mã lỗi, retryable/non-retryable, error mapping và fallback |
| Tính nhất quán | Đồng bộ/bất đồng bộ, consistency, thứ tự và khả năng đọc lại |
| Tính lặp an toàn | Idempotency key, deduplication hoặc quy tắc xử lý request trùng |
| Vận hành | SLI, SLO liên quan, dashboard, alert, runbook và quy trình deprecation |

### 5.2. Đánh giá hợp đồng từ góc nhìn production

Một endpoint trả về HTTP 200 chưa chắc đã hoàn thành nghiệp vụ. Ví dụ, endpoint có thể chỉ tiếp nhận yêu cầu và đưa message vào queue. Hãy phân biệt rõ “đã nhận”, “đã xử lý” và “đã hoàn tất” trong hợp đồng cũng như trong metric.

Đối với API đồng bộ, xác định timeout ở từng lớp: client, gateway, service và dependency. Timeout của các lớp cần được phối hợp để tránh client bỏ cuộc trong khi server vẫn tiếp tục thực hiện thao tác không cần thiết. Kiểm tra retry ở client có thể nhân tải khi server đang quá tải hay không. Không tự động retry thao tác ghi nếu chưa có cơ chế idempotency hoặc cách xác định kết quả lần gọi trước.

Đối với API bất đồng bộ, xác định ai chịu trách nhiệm retry, thời gian lưu message, khả năng xử lý trùng, thứ tự message và cách phát hiện message bị kẹt. Nếu schema thay đổi, ghi rõ quy tắc tương thích ngược, cách triển khai producer/consumer và cách xử lý consumer phiên bản cũ.

Với API tiêu thụ từ nhà cung cấp bên ngoài, lưu lại quota, giới hạn tốc độ, thời gian bảo trì nếu được công bố, cơ chế xác thực, timeout và đầu mối hỗ trợ. Đưa các giới hạn này vào kế hoạch tải và phương án suy giảm chức năng khi nhà cung cấp không sẵn sàng.

## 6. Mô tả luồng dữ liệu từ đầu đến cuối

Luồng dữ liệu cần cho thấy dữ liệu được tạo ở đâu, đi qua thành phần nào, được biến đổi như thế nào, lưu ở đâu và rời khỏi hệ thống theo đường nào. Hãy mô tả cả đường đi bình thường và các nhánh lỗi có ý nghĩa vận hành.

### 6.1. Những thuộc tính cần ghi nhận

| Thuộc tính | Câu hỏi kiểm kê |
|---|---|
| Nguồn và đích | Thành phần nào tạo, đọc hoặc nhận dữ liệu? |
| Trigger | Request, event, lịch chạy hay thao tác thủ công kích hoạt luồng? |
| Kiểu xử lý | Đồng bộ, bất đồng bộ, streaming hay batch? |
| Dữ liệu và schema | Trường dữ liệu nào được truyền, biến đổi hoặc loại bỏ? |
| Phân loại dữ liệu | Có dữ liệu cá nhân, bí mật, thông tin xác thực hay dữ liệu nhạy cảm nghiệp vụ không? |
| Truyền và lưu trữ | Dữ liệu được mã hóa khi truyền/lưu trữ ở đâu? |
| Vòng đời | Retention, archival, deletion và backup được quản lý thế nào? |
| Tính nhất quán | Có transaction, eventual consistency, deduplication hay reconciliation? |
| Xử lý lỗi | Retry, compensation, DLQ, replay hoặc manual repair được thực hiện ra sao? |
| Quan sát | Correlation ID, trace, metric và audit event nào giúp lần theo dữ liệu? |
| Chủ sở hữu | Ai chịu trách nhiệm schema, chất lượng và quyền truy cập dữ liệu? |

Không đưa giá trị bí mật, token hoặc dữ liệu cá nhân thật vào tài liệu kiểm kê. Chỉ mô tả loại dữ liệu, trường liên quan và biện pháp kiểm soát cần thiết. Khi liên kết đến log hoặc trace, bảo đảm liên kết tuân theo quyền truy cập và chính sách lưu giữ dữ liệu.

### 6.2. Vẽ luồng và ranh giới tin cậy

Sơ đồ nên chỉ ra các thành phần, hướng di chuyển dữ liệu, điểm lưu trữ, giao thức và ranh giới tin cậy. Đánh dấu nơi dữ liệu rời khỏi quyền kiểm soát của đội ngũ, ví dụ khi gọi nhà cung cấp hoặc gửi sự kiện sang nền tảng dùng chung. Với luồng bất đồng bộ, thể hiện broker, consumer, retry và DLQ nếu các thành phần này ảnh hưởng đến độ tin cậy.

Ví dụ giả định về dịch vụ đặt hàng: request được tiếp nhận qua gateway, dịch vụ ghi đơn hàng, phát sự kiện để worker gửi thông báo và một job định kỳ đối soát trạng thái thanh toán. Sơ đồ này chỉ minh họa cách ghi nhận; khi áp dụng cần thay bằng tên thành phần và hợp đồng đã xác minh của hệ thống thực tế.

```mermaid
flowchart LR
    U[Client] --> G[API Gateway]
    G --> A[Order API]
    A --> DB[(Order Database)]
    A -->|OrderCreated| Q[(Event Broker)]
    Q --> N[Notification Worker]
    N --> E[Email Provider]
    J[Reconciliation Scheduler] --> R[Reconciliation Worker]
    R --> P[Payment Provider]
    R --> DB
    P --> R
```

Từ sơ đồ, reviewer có thể đặt câu hỏi cụ thể: nếu broker ngừng hoạt động thì API có từ chối tạo đơn hay lưu trạng thái chờ phát sự kiện? Nếu nhà cung cấp email lỗi, backlog tăng đến mức nào và thông báo có thể gửi trùng không? Nếu job đối soát chạy lại, thao tác cập nhật có an toàn không? Mỗi câu trả lời cần được liên kết với cấu hình, metric, runbook hoặc bằng chứng thử nghiệm.

## 7. Lập danh mục tác vụ nền

Tác vụ nền thường ít xuất hiện trong luồng người dùng nhưng có thể ảnh hưởng lớn đến độ ổn định production. Một job chạy trùng có thể ghi dữ liệu lặp; một consumer bị kẹt có thể làm backlog tăng; một batch lớn có thể chiếm tài nguyên của API trực tuyến.

### 7.1. Các loại tác vụ

- **Scheduled job:** chạy theo cron, lịch cố định hoặc cửa sổ nghiệp vụ.
- **Queue/event consumer:** nhận và xử lý message từ broker.
- **Worker pool:** xử lý công việc được đưa vào hàng đợi nội bộ.
- **Batch hoặc data pipeline:** xử lý tập dữ liệu lớn theo lô hoặc theo cửa sổ thời gian.
- **Maintenance task:** dọn dữ liệu, compact, rotate, reindex hoặc kiểm tra tính toàn vẹn.
- **Manual operation:** replay, backfill, repair hoặc chạy lại một tác vụ theo yêu cầu có kiểm soát.

### 7.2. Trường thông tin cho từng tác vụ

| Trường | Ý nghĩa vận hành |
|---|---|
| `job_id` và mục đích | Định danh ổn định và kết quả nghiệp vụ mong đợi |
| Trigger và lịch | Cron/timezone, event, queue hoặc người khởi chạy |
| Owner | Nhóm chịu trách nhiệm và đầu mối on-call |
| Input/output | Nguồn dữ liệu, phạm vi xử lý và kết quả ghi ra |
| Tần suất và thời lượng | Lịch chạy, thời gian thường lệ, thời gian tối đa cho phép |
| Concurrency | Số worker, partition, batch size và giới hạn song song |
| Timeout và retry | Deadline, số lần thử, backoff và điều kiện dừng |
| Idempotency | Cách tránh tác dụng phụ lặp khi chạy lại |
| Lock/checkpoint | Cách tránh chạy chồng và cách tiếp tục sau khi dừng |
| Failure handling | DLQ, quarantine, partial failure, compensation hoặc manual repair |
| SLI và alert | Success rate, duration, lag, backlog, tuổi bản ghi cũ nhất |
| Runbook | Cách kiểm tra, dừng, tiếp tục, replay và xác minh kết quả |

### 7.3. Các tình huống cần kiểm tra

**Chạy trùng:** hai replica cùng nhận một lịch hoặc cùng xử lý một bản ghi. Xác minh cơ chế distributed lock, lease, partition assignment hoặc idempotency thực sự bảo vệ thao tác. Một mutex trong bộ nhớ của một instance không ngăn được hai instance chạy đồng thời.

**Chạy lâu hơn chu kỳ:** job trước chưa kết thúc khi lịch tiếp theo đến. Xác định hệ thống bỏ lượt, xếp hàng, chạy song song hay chồng lấn; kiểm tra tác động lên database, downstream và giới hạn tài nguyên.

**Thất bại một phần:** một batch gồm nhiều bản ghi có một số bản ghi lỗi. Ghi rõ checkpoint, cách lưu lỗi, cách chạy lại phần thất bại và cách tránh ghi lại phần đã thành công.

**Backlog sau gián đoạn:** consumer dừng trong một khoảng thời gian rồi khởi động lại. Ước lượng tốc độ tiêu thụ cần thiết để bắt kịp, giới hạn tải lên dependency và điều kiện cảnh báo khi tuổi message vượt ngưỡng.

**Replay hoặc backfill:** thao tác chạy lại dữ liệu cũ có thể tạo tải lớn hoặc phát lại side effect. Cần xác định người được phép thực hiện, phạm vi, giới hạn tốc độ, cách theo dõi tiến độ và cách dừng an toàn.

## 8. Liên kết danh mục với phụ thuộc và chủ sở hữu

Mỗi điểm vào, API, luồng dữ liệu và tác vụ nền phải có owner có thể liên hệ. Tách biệt owner của dịch vụ, owner của hợp đồng, owner của dữ liệu và owner của nền tảng phụ thuộc khi chúng thuộc các nhóm khác nhau. Nếu không xác định được owner, ghi đây là khoảng trống cần xử lý trong ORR.

Với mỗi phụ thuộc, ghi tên hệ thống, mục đích, giao thức, mức độ quan trọng, timeout, quota, cơ chế retry, phương án fallback, cách phát hiện lỗi và đầu mối hỗ trợ. Phân loại tác động khi phụ thuộc mất kết nối: dịch vụ ngừng hoàn toàn, chỉ một chức năng suy giảm, request được xếp hàng hay dữ liệu được xử lý bù sau đó.

Đối với phụ thuộc dữ liệu, cần làm rõ hệ thống nào là nguồn dữ liệu chuẩn (source of truth), thành phần nào có bản sao/cache và cách xử lý dữ liệu không đồng bộ. Đối với phụ thuộc nền tảng, ghi rõ những giả định về broker, database, DNS, identity provider, secrets manager và observability platform.

Ma trận phụ thuộc nên giúp người trực biết thứ tự điều tra khi có sự cố. Ví dụ, lỗi API có thể bắt nguồn từ gateway, identity provider, database hoặc nhà cung cấp bên ngoài. Trace và dashboard nên cho phép phân biệt các trường hợp này mà không cần suy đoán.

## 9. Ví dụ bản ghi kiểm kê

Bảng dưới đây là ví dụ giả định để minh họa mức chi tiết. Tên route, topic và job không đại diện cho một hệ thống cụ thể.

| ID | Nhóm | Thành phần | Owner | Kiểm soát/vận hành cần xác minh | Bằng chứng |
|---|---|---|---|---|---|
| EP-01 | Điểm vào | `POST /orders` qua gateway | Order Team | OIDC, rate limit, request timeout, metric theo route | OpenAPI, gateway config, dashboard |
| API-01 | API cung cấp | Tạo đơn hàng | Order Team | Schema, idempotency key, mã lỗi, SLO latency và success | API spec, contract test |
| API-02 | API tiêu thụ | Payment Provider API | Payments Integration Team | Quota, timeout, retry có giới hạn, circuit breaker | Client config, vendor contract |
| DF-01 | Luồng dữ liệu | Order API → Order DB | Order Team | Transaction, quyền DB, backup, retention | DB schema, backup dashboard |
| DF-02 | Luồng dữ liệu | Order API → `order.created` | Order Team / Platform Team | Schema compatibility, publish failure, retention | Schema registry, broker config |
| JOB-01 | Tác vụ nền | Notification consumer | Messaging Team | Deduplication, retry, DLQ, backlog alert | Consumer config, runbook |
| JOB-02 | Tác vụ nền | Payment reconciliation | Order Team | Lịch, lock, idempotency, duration, manual replay | Scheduler config, job dashboard |

Một bản ghi thực tế cần thêm liên kết trực tiếp đến bằng chứng, ngày xác minh, trạng thái bằng chứng và ghi chú về khoảng trống. Nếu nhiều nhóm cùng sở hữu, ghi rõ trách nhiệm từng phía thay vì chỉ ghi tên một nhóm chung chung.

## 10. Dùng danh mục trong Operational Readiness Review

Danh mục là đầu vào để reviewer kiểm tra các năng lực vận hành. Không nên đánh giá hoàn tất chỉ vì tất cả bảng đã có dòng dữ liệu; cần xác minh rằng các đường đi quan trọng được bao phủ và có thể vận hành khi xảy ra lỗi.

| Góc đánh giá | Câu hỏi ORR | Bằng chứng nên có |
|---|---|---|
| Phạm vi và ownership | Mọi điểm vào và tác vụ quan trọng đã có owner chưa? | Service catalog, danh sách owner, lịch trực |
| Bảo mật | Điểm vào được xác thực/phân quyền đúng? Dữ liệu có kiểm soát phù hợp? | Gateway/IAM policy, threat review, data classification |
| Năng lực | Giới hạn request, concurrency, quota và tốc độ xử lý đã biết? | Load test, capacity model, dashboard saturation |
| Độ tin cậy | Timeout, retry, idempotency và xử lý lỗi có nhất quán? | Cấu hình, contract test, fault-injection result |
| Quan sát | Có thể đo lỗi và độ trễ theo API, consumer và job? | SLI dashboard, trace, log và alert |
| Khôi phục | Có thể khởi động lại, replay, backfill hoặc phục hồi dữ liệu an toàn? | Runbook, backup/restore evidence, recovery exercise |
| Thay đổi | Schema/API có quy trình tương thích và deprecation? | Version policy, migration plan, change record |

### 10.1. Chuyển danh mục thành SLI

Danh mục giúp xác định đơn vị đo phù hợp cho từng đường xử lý. Với API trực tuyến, thường cần theo dõi request rate, tỷ lệ lỗi, latency theo percentile và saturation. Với consumer, theo dõi message throughput, processing error, consumer lag, tuổi message cũ nhất và số lượng DLQ. Với job định kỳ, theo dõi success rate, thời điểm hoàn tất, duration, số bản ghi xử lý và độ trễ so với lịch dự kiến.

Chỉ số cần phản ánh kết quả mà người dùng hoặc nghiệp vụ quan tâm. Một API có thể trả lời nhanh nhưng liên tục đẩy công việc vào queue đang tắc; khi đó latency của API không đủ mô tả sức khỏe toàn bộ luồng. Cần có chỉ số cho thời gian từ lúc tiếp nhận đến lúc hoàn tất nghiệp vụ. SLO và ngưỡng cảnh báo phải dựa trên mục tiêu dịch vụ, hành vi tải và tác động nghiệp vụ, không sao chép một ngưỡng chung cho mọi endpoint hoặc job.

### 10.2. Xác định đường đi quan trọng

Không phải thành phần nào cũng có mức độ quan trọng như nhau. Xác định các luồng nghiệp vụ quan trọng, các điểm vào có thể làm thay đổi dữ liệu, các tác vụ phục hồi và những phụ thuộc tạo thành single point of failure. Ghi rõ chức năng nào có thể suy giảm có kiểm soát, chức năng nào phải dừng để bảo vệ tính toàn vẹn dữ liệu.

Đường đi quan trọng cần được ưu tiên trong kiểm thử tải, kiểm thử lỗi, diễn tập khôi phục và theo dõi sau triển khai. Các đường quản trị và replay cũng cần kiểm soát vì chúng có thể tác động trực tiếp đến production dù tần suất sử dụng thấp.

## 11. Cập nhật danh mục theo vòng đời dịch vụ

Danh mục sẽ nhanh chóng lỗi thời nếu chỉ được tạo một lần trước ngày phát hành. Cần gắn việc cập nhật với các thay đổi làm biến đổi bề mặt vận hành, bao gồm:

- Thêm hoặc bỏ route, webhook, topic, subscription hay cổng quản trị.
- Thay đổi API schema, phiên bản, authentication, timeout, retry hoặc quota.
- Thêm consumer, scheduler, worker, batch hoặc thay đổi concurrency.
- Thay đổi nơi lưu dữ liệu, loại dữ liệu, retention, backup hoặc luồng chia sẻ dữ liệu.
- Thay đổi owner, nhà cung cấp, hạ tầng triển khai hoặc cách trực vận hành.

Trong quy trình review thay đổi, yêu cầu cập nhật hồ sơ cùng với API specification, cấu hình triển khai và runbook. Có thể tự động phát hiện một phần danh mục từ OpenAPI, gateway config, scheduler registry, broker metadata hoặc service catalog, nhưng vẫn cần owner xác nhận ý nghĩa nghiệp vụ, mức độ quan trọng và cách xử lý sự cố.

Đặt chu kỳ rà soát định kỳ phù hợp với tốc độ thay đổi của dịch vụ. Trước một đợt phát hành lớn hoặc ORR, đối chiếu danh mục với cấu hình production và quan sát runtime. Khi phát hiện chênh lệch, ghi rõ mức độ ảnh hưởng, người xử lý và thời hạn khắc phục.

## 12. Các lỗi kiểm kê thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ liệt kê API public | Bỏ sót consumer, webhook, job và kênh quản trị | Kiểm kê mọi nguồn kích hoạt và đường truy cập |
| Chỉ dựa vào tài liệu thiết kế | Danh mục không phản ánh cấu hình đang chạy | Đối chiếu cấu hình triển khai và runtime evidence |
| Chỉ ghi tên thành phần | Không biết ai xử lý, cách bảo vệ và cách khôi phục | Bổ sung owner, hợp đồng, giới hạn, telemetry và runbook |
| Bỏ qua API tiêu thụ | Không thấy rủi ro từ nhà cung cấp hoặc dịch vụ nội bộ | Ghi cả provider và consumer dependency |
| Không mô tả retry/idempotency | Có thể tạo tải khuếch đại hoặc tác dụng phụ lặp | Ghi rõ retry owner, backoff, deduplication và giới hạn |
| Bỏ qua tác vụ thủ công | Replay hoặc backfill có thể gây sự cố | Đưa thao tác vận hành vào danh mục và kiểm soát quyền |
| Không phân loại dữ liệu | Có thể lộ dữ liệu hoặc giữ dữ liệu quá hạn | Ghi loại dữ liệu, quyền, retention và đường chia sẻ |
| Không cập nhật sau thay đổi | Runbook, alert và hồ sơ trở nên sai lệch | Gắn cập nhật hồ sơ vào quy trình change/release |

## 13. Tiêu chí hoàn thành danh mục

Một hồ sơ có thể được đưa ra ORR khi đáp ứng các điều kiện sau:

1. Ranh giới dịch vụ, môi trường, owner và các phụ thuộc chính được mô tả rõ.
2. Các điểm vào công khai, nội bộ, bất đồng bộ và quản trị đã được kiểm kê hoặc có lý do rõ ràng cho phần không áp dụng.
3. API cung cấp và API tiêu thụ có hợp đồng, consumer/provider, cơ chế bảo mật và hành vi lỗi được ghi nhận.
4. Các luồng dữ liệu quan trọng thể hiện nguồn, đích, schema, phân loại dữ liệu, vòng đời và nhánh lỗi.
5. Tác vụ nền có trigger, lịch, concurrency, timeout, retry, idempotency, cơ chế phục hồi và owner.
6. Các bản ghi quan trọng có bằng chứng, ngày xác minh và trạng thái rõ ràng; mục chưa rõ có người chịu trách nhiệm và kế hoạch xử lý.
7. Các đường đi quan trọng được liên kết với dashboard, SLI/SLO, alert và runbook phù hợp.
8. Có quy trình cập nhật danh mục khi API, luồng dữ liệu, tác vụ hoặc phụ thuộc thay đổi.

Nếu còn điểm chưa xác minh, ORR cần đánh giá tác động của khoảng trống đó. Một endpoint quản trị không rõ owner, một consumer không có DLQ hoặc một job không có cách chạy lại an toàn có thể là rủi ro chặn phát hành tùy mức độ quan trọng. Ghi quyết định, người chấp nhận rủi ro và điều kiện khắc phục vào biên bản ORR để việc triển khai và bàn giao có thể truy vết.

## Kết luận

Danh mục điểm vào, API, luồng dữ liệu và tác vụ nền tạo ra bức tranh vận hành có thể kiểm chứng của một dịch vụ. Khi mỗi đường đi đều có owner, hợp đồng, giới hạn, tín hiệu quan sát và cách xử lý lỗi, nhóm vận hành có thể đánh giá chính xác hơn năng lực production, chuẩn bị ứng phó sự cố và bàn giao trách nhiệm sau triển khai. Hãy duy trì hồ sơ như một phần của vòng đời phát triển và vận hành để ORR luôn dựa trên trạng thái thực tế của hệ thống.
