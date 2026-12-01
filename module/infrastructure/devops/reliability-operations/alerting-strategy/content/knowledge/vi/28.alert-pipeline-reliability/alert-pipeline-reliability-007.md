# Thiết kế dự phòng và tránh phụ thuộc vòng vào hệ thống đang giám sát

Một hệ thống cảnh báo chỉ có ích khi thông báo vẫn đến được người chịu trách nhiệm trong lúc dịch vụ gặp sự cố. Nhưng pipeline cảnh báo thường chạy trên chính hạ tầng mà nó theo dõi: Prometheus scrape metrics từ cluster, Alertmanager chạy trong cluster đó, notification gateway dùng DNS và identity nội bộ, còn kênh gửi có thể phụ thuộc vào mạng hoặc nhà cung cấp đang bị gián đoạn. Nếu một thành phần nền tảng hỏng đồng thời làm hỏng cả cơ chế phát hiện và gửi cảnh báo, đội vận hành có thể mất tín hiệu đúng lúc cần nhất.

Bài học này thuộc chương **Độ tin cậy luồng cảnh báo** của module **DEVOPS_ALERTING_STRATEGY** — thiết kế cảnh báo vận hành có thể hành động dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Trọng tâm là thiết kế đường dự phòng theo failure domain, giữ khả năng phát hiện khi monitoring plane suy giảm và loại bỏ các vòng phụ thuộc khiến cảnh báo không thể tự báo về lỗi của chính nó.

Sau bài học, người vận hành có thể:

- Vẽ dependency graph của toàn bộ đường phát hiện, xử lý và gửi alert.
- Nhận diện single point of failure và vòng phụ thuộc giữa monitoring plane với workload.
- Thiết kế kênh cảnh báo ngoài băng (out-of-band) và heartbeat để phát hiện pipeline bị im lặng.
- Dùng buffer, queue bền vững, retry có giới hạn và cơ chế idempotency để bảo vệ notification.
- Xây dựng fallback theo mức độ nghiêm trọng và failure domain.
- Kiểm thử mất DNS, mạng, identity, queue, Alertmanager, provider và vùng triển khai.
- Đặt SLI/SLO cho chính pipeline cảnh báo và viết runbook khôi phục.

## 1. Xem pipeline cảnh báo như một dịch vụ production

Một pipeline cảnh báo có vòng đời tương tự một dịch vụ nghiệp vụ. Nó nhận dữ liệu, đánh giá điều kiện, tạo sự kiện, định tuyến, gửi notification và xác nhận kết quả. Một đường đi thường gặp:

~~~mermaid
flowchart LR
  A["Metrics / Events"] --> B["Prometheus / Rule evaluator"]
  B --> C["Alertmanager"]
  C --> D["Notification gateway"]
  D --> E["Durable queue"]
  E --> F["Delivery workers"]
  F --> G["Email / SMS / Paging provider"]
  G --> H["On-call acknowledgement"]
~~~

Mỗi chặng có thể lỗi theo cách khác nhau:

| Chặng | Lỗi có thể xảy ra | Hậu quả |
|---|---|---|
| Thu thập metrics/events | Target, exporter hoặc scrape path mất kết nối | Không có dữ liệu để phát hiện |
| Rule evaluation | Prometheus dừng, rule không được nạp hoặc dữ liệu stale | Alert không được tạo hoặc firing chậm |
| Alertmanager | Process dừng, peer partition, cấu hình sai | Alert không được xử lý hoặc notification bị trễ |
| Notification gateway | DNS, TLS, identity hoặc gateway lỗi | Không tiếp nhận được yêu cầu gửi |
| Queue/buffer | Hết dung lượng, mất quorum, disk lỗi | Sự kiện bị mất hoặc bị từ chối |
| Delivery worker | Lỗi mạng, rate limit, credential hết hạn | Notification không tới provider |
| Provider | API gián đoạn hoặc quota cạn | Người trực không nhận được thông báo |
| Acknowledgement | Link, ứng dụng hoặc identity không truy cập được | Không xác nhận hoặc chuyển cấp được |

Độ tin cậy của pipeline không bằng độ sẵn sàng của riêng Prometheus hoặc Alertmanager. Nếu nhiều chặng bắt buộc phải hoạt động đồng thời, một lỗi đơn lẻ ở chặng đó có thể làm mất toàn bộ đường cảnh báo. Vì vậy, phải xác định những thành phần nào nằm trên đường găng, thành phần nào có thể retry và thành phần nào cần đường dự phòng độc lập.

Cần tách hai mục tiêu:

- **Detection reliability:** hệ thống có phát hiện được sự cố không, dữ liệu có đủ mới và rule có được đánh giá không?
- **Delivery reliability:** alert đã tạo có đến đúng người, đúng thời gian và có xác nhận không?

Dashboard xanh ở lớp delivery không chứng minh detection đang hoạt động. Tương tự, Prometheus có alert firing không chứng minh notification đã tới on-call.

## 2. Vẽ dependency graph và tìm vòng phụ thuộc

Trước khi thêm replica hoặc receiver dự phòng, hãy vẽ đồ thị các thành phần mà pipeline cần để hoạt động. Ghi rõ cả dependency trực tiếp và dependency nền tảng:

- Monitoring: Prometheus, Alertmanager, rule storage, service discovery và exporters.
- Compute/network: Kubernetes API, scheduler, node, network policy, load balancer và DNS.
- Identity/security: IAM, service account, certificate authority, secret manager và token refresh.
- Data/delivery: queue, database, object storage, notification gateway và provider.
- Human access: VPN, SSO, incident management, paging app và thiết bị nhận cảnh báo.

Một vòng phụ thuộc xảy ra khi A cần B để báo lỗi của B, trong khi B lại cần A để hoạt động. Ví dụ:

~~~mermaid
flowchart TD
  A["Alertmanager"] --> B["Internal notification gateway"]
  B --> C["Internal DNS"]
  C --> D["Cluster control plane"]
  D --> A
  style A stroke:#dc6b4a,stroke-width:2px
  style D stroke:#dc6b4a,stroke-width:2px
~~~

Nếu cluster control plane hoặc DNS nội bộ hỏng, gateway có thể không phân giải được địa chỉ, Alertmanager không gửi được notification và chính hệ thống cần báo sự cố lại không thể gửi cảnh báo. Replica của từng thành phần trong cùng cluster không giải quyết được vòng phụ thuộc chung đó.

Hãy đánh dấu mỗi dependency theo ba thuộc tính:

1. **Failure domain:** cùng process, node, cluster, vùng, tài khoản cloud, mạng, nhà cung cấp hay tổ chức?
2. **Criticality:** dependency đó có bắt buộc để tạo alert, gửi alert hay xác nhận alert không?
3. **Fallback:** nếu dependency mất, đường thay thế nào vẫn hoạt động và nó có phụ thuộc vào cùng failure domain không?

Một đường dự phòng chỉ có giá trị khi nó tránh được nguyên nhân có thể làm hỏng đường chính. Hai gateway trên hai pod nhưng cùng một node pool, cùng DNS, cùng IAM và cùng một nhà cung cấp mạng vẫn có thể cùng hỏng. Cần kiểm tra độc lập cả compute, network, identity, storage, region và provider.

Không nhất thiết loại bỏ mọi dependency chung. Hãy ưu tiên tách những dependency có khả năng hỏng đồng thời với sự cố cần cảnh báo, đặc biệt là DNS, identity, control plane, queue và kênh notification.

## 3. Xác định failure domain và thiết kế đường dự phòng

Một thiết kế dự phòng tốt bắt đầu bằng cách phân loại mức lỗi và chọn phương án phù hợp:

| Failure domain | Ví dụ | Phương án dự phòng |
|---|---|---|
| Process/container | Prometheus hoặc gateway crash | Replica, restart policy và health check |
| Node/zone | Node pool hoặc một availability zone mất | Placement khác node/zone và endpoint đa vùng |
| Cluster/control plane | Kubernetes API hoặc cluster network lỗi | Monitoring stack độc lập ngoài cluster hoặc cluster quản trị riêng |
| Network/DNS | DNS nội bộ hoặc route mạng lỗi | Endpoint ngoài băng, DNS/provider độc lập và địa chỉ đã kiểm soát |
| Identity/secrets | IAM, SSO hoặc secret manager lỗi | Credential/workload identity được cấp trước theo chính sách và kênh quản trị độc lập |
| Storage/queue | Disk đầy, quorum mất hoặc queue không ghi được | Replication theo failure domain, buffer cục bộ có giới hạn và cảnh báo capacity |
| Notification provider | SMS, email hoặc paging API lỗi | Provider thứ hai hoặc kênh liên lạc độc lập |
| Region/account | Một vùng hoặc tài khoản cloud không truy cập được | Secondary region/account với quyền và mạng được kiểm thử |

### Redundancy không chỉ là tăng số replica

Hai replica trong cùng một failure domain tăng khả năng chịu lỗi process. Chúng không bảo vệ khỏi sự cố ở domain chung. Khi đánh giá một phương án dự phòng, hỏi:

- Replica có nằm trên node và zone khác nhau không?
- Hai đường gửi có dùng cùng DNS resolver, NAT, firewall hoặc proxy không?
- Credential của cả hai có được cấp bởi cùng một identity service đang có nguy cơ lỗi không?
- Queue dự phòng có nằm trong cùng cluster hoặc cùng storage account không?
- Provider thứ hai có dùng cùng upstream carrier hoặc API gateway không?
- Đội trực có thể nhận thông báo khi SSO, VPN hoặc ứng dụng nội bộ không hoạt động không?

Đối với cảnh báo critical, có thể cần hai đường gửi khác loại, ví dụ paging provider chính và SMS/voice provider phụ. Hai đường cần có thông tin người nhận, credential, quota và cách kiểm thử riêng. Tránh gửi mọi alert warning qua tất cả kênh vì điều đó tạo tải, gây mệt mỏi và làm mất ý nghĩa của đường khẩn cấp.

### Primary và fallback

Chính sách nên nêu rõ điều kiện chuyển sang fallback:

- Notification gateway không nhận được yêu cầu hoặc không xác nhận đã lưu sự kiện.
- Queue không ghi được sau số lần retry có giới hạn.
- Provider trả lỗi tạm thời kéo dài, rate limit hoặc lỗi xác thực.
- Notification critical chưa được acknowledge trong thời gian quy định.
- Heartbeat của pipeline không tới được hệ thống giám sát độc lập.

Không dùng cùng một tiêu chí cho mọi severity. Warning có thể chấp nhận gửi trễ và gom nhóm; critical cần chuyển kênh nhanh hơn. Fallback phải được kiểm soát để tránh một sự cố gây notification storm trên tất cả provider.

## 4. Tạo kênh giám sát ngoài băng

**Out-of-band monitoring** là lớp quan sát độc lập với hệ thống đang được giám sát. Nó có thể chạy ở tài khoản, cluster hoặc nhà cung cấp khác và chỉ nhận các tín hiệu sức khỏe tối thiểu của monitoring plane.

Một hệ thống ngoài băng có thể kiểm tra:

- Prometheus endpoint có phản hồi và rule evaluation còn tiến triển.
- Alertmanager API hoặc health endpoint có thể truy cập.
- Notification gateway có nhận yêu cầu thử nghiệm và ghi được vào queue.
- Một canary notification có tới receiver kiểm thử.
- Heartbeat định kỳ từ monitoring plane có đến hệ thống bên ngoài.
- Queue age, delivery latency và provider failure có vượt ngưỡng.

Không nên sao chép toàn bộ monitoring stack sang hệ thống ngoài băng rồi tạo thêm một vòng phụ thuộc phức tạp. Bắt đầu bằng vài tín hiệu quan trọng và đường báo lỗi độc lập. Hệ thống ngoài băng cần có DNS, identity, storage và notification path riêng đủ để báo về tình trạng mất pipeline chính.

### Heartbeat và dead man's switch

Một cách đơn giản để phát hiện pipeline im lặng là gửi heartbeat định kỳ tới một dịch vụ bên ngoài. Prometheus có thể duy trì một alert luôn firing khi hệ thống hoạt động:

~~~yaml
groups:
  - name: alert-pipeline-watchdog
    rules:
      - alert: AlertPipelineWatchdog
        expr: vector(1)
        labels:
          severity: none
          alert_family: watchdog
        annotations:
          summary: "Heartbeat xác nhận alert pipeline còn hoạt động"
          description: "Alert này phải được gửi định kỳ tới hệ thống heartbeat bên ngoài."
~~~

Alertmanager gửi alert watchdog qua một receiver riêng tới dịch vụ heartbeat ngoài băng. Dịch vụ đó ghi nhận thời điểm nhận cuối cùng; nếu heartbeat không đến trong khoảng cho phép, chính dịch vụ bên ngoài phát cảnh báo qua kênh độc lập.

Luồng này có hai điều kiện quan trọng:

1. Heartbeat phải đi qua đường Alertmanager và delivery mà bạn muốn kiểm tra. Nếu chỉ probe Prometheus trực tiếp, bạn không kiểm tra được các chặng phía sau.
2. Hệ thống phát cảnh báo khi heartbeat mất phải độc lập với Alertmanager, gateway, DNS và provider đang được kiểm tra. Nếu nó gửi thông báo qua cùng pipeline, vòng phụ thuộc vẫn còn.

Heartbeat chỉ chứng minh đường gửi canary đang hoạt động tới điểm nhận đã chọn. Nó không chứng minh mọi route, mọi receiver hoặc mọi đội trực đều hoạt động. Nên kết hợp heartbeat với canary theo từng provider và kiểm tra acknowledgement định kỳ trong môi trường thử nghiệm.

Chọn chu kỳ heartbeat và timeout theo thời gian phát hiện mong muốn. Timeout quá ngắn tạo false positive khi mạng chập chờn; quá dài khiến pipeline mất khả năng cảnh báo trong thời gian đáng kể. Dùng nhiều lần mất liên tiếp hoặc cửa sổ trễ có kiểm soát trước khi page.

## 5. Buffer và queue để chịu được gián đoạn tạm thời

Một notification không gửi được ngay không nhất thiết phải mất. Queue bền vững cho phép tách thời điểm tiếp nhận alert khỏi thời điểm provider sẵn sàng nhận notification.

~~~mermaid
flowchart LR
  A["Alertmanager"] --> B["Gateway"]
  B --> C["Durable queue"]
  C --> D["Worker primary"]
  C --> E["Worker fallback"]
  D --> F["Provider A"]
  E --> G["Provider B"]
  D --> H["Delivery status"]
  E --> H
~~~

Thiết kế queue cần làm rõ:

- **Durability:** sự kiện đã được xác nhận ghi queue phải tồn tại qua restart hoặc mất node theo mức bảo đảm đã chọn.
- **Replication:** bản sao queue nằm ở failure domain khác nếu cần chịu lỗi zone hoặc region.
- **Capacity:** dung lượng đủ cho khoảng gián đoạn dự kiến, có giới hạn rõ ràng và cảnh báo khi gần đầy.
- **Retention/TTL:** alert cũ có thể hết giá trị sau một khoảng thời gian; không gửi một cảnh báo đã lỗi thời như thể nó vẫn đang xảy ra.
- **Ordering:** quyết định có cần giữ thứ tự theo incident/group hay không; nhiều alert có thể được gửi song song.
- **Backpressure:** khi provider chậm, worker giảm tốc và queue tăng có kiểm soát thay vì làm gateway hoặc Alertmanager cạn tài nguyên.
- **Acknowledgement:** chỉ đánh dấu hoàn tất khi nhận được xác nhận theo hợp đồng của provider hoặc hệ thống trung gian.

Không coi việc API gateway trả HTTP 200 là bằng chứng người trực đã nhận notification. Hãy phân biệt các trạng thái: accepted, persisted, dispatched, provider-accepted, delivered (nếu có bằng chứng) và acknowledged by human. Mỗi trạng thái cần có ý nghĩa đo lường rõ ràng.

### Buffer cục bộ và giới hạn mất dữ liệu

Nếu gateway hoặc agent dùng buffer cục bộ, xác định dung lượng, vị trí lưu và hành vi khi disk đầy. Buffer cục bộ có thể giúp vượt qua một đợt mất mạng ngắn nhưng không bảo vệ khi node hoặc volume mất. Với alert critical, không nên chỉ lưu trong memory queue không bền vững.

Không tạo một queue duy nhất làm single point of failure cho mọi provider. Có thể dùng queue replicated theo vùng, nhiều partition hoặc một gateway dự phòng có khả năng tiếp nhận. Dù chọn kiến trúc nào, phải kiểm tra hành vi khi quorum không đủ và tránh xác nhận accepted trước khi dữ liệu thực sự được lưu theo mức durability đã cam kết.

## 6. Retry, backoff, circuit breaker và idempotency

Retry giúp vượt qua lỗi tạm thời nhưng có thể làm sự cố nặng hơn nếu mọi worker retry đồng thời. Chính sách nên có:

- Exponential backoff để tăng dần khoảng cách giữa các lần thử.
- Jitter để phân tán thời điểm retry, tránh đồng bộ tải.
- Giới hạn số lần thử hoặc thời gian retry tổng thể.
- Tôn trọng Retry-After khi provider trả rate limit và có hướng dẫn.
- Phân loại lỗi tạm thời với lỗi vĩnh viễn.
- Circuit breaker để ngừng gọi provider đang lỗi và cho phép thử lại có kiểm soát.
- Giới hạn concurrency theo quota và khả năng của provider.

Ví dụ chính sách retry minh họa:

~~~yaml
delivery:
  max_attempts: 8
  initial_backoff: 2s
  max_backoff: 5m
  jitter: true
  respect_retry_after: true
  circuit_breaker:
    failure_threshold: 5
    open_interval: 60s
    half_open_probe_limit: 1
~~~

Đây là cấu trúc minh họa cho một delivery worker tự xây dựng; không phải cấu hình chuẩn của Alertmanager. Các giá trị cần điều chỉnh theo SLA, quota và thời gian hữu ích của alert. Với alert critical, thời gian chờ retry phải ngắn hơn thời hạn mà đội trực cần biết sự cố.

### At-least-once và idempotency

Khi worker gửi notification nhưng mất phản hồi, nó không thể biết provider đã nhận hay chưa. Retry có thể tạo bản sao. Vì vậy, nhiều pipeline thực tế cung cấp ngữ nghĩa at-least-once thay vì exactly-once.

Dùng một idempotency key ổn định để receiver hoặc gateway nhận biết cùng một lần gửi logic. Key có thể được tạo từ alert fingerprint, group key, trạng thái firing/resolved và incident window tùy chính sách. Không dùng timestamp của mỗi lần retry làm key vì mỗi lần thử sẽ trở thành một sự kiện mới.

Idempotency cần có thời hạn lưu đủ dài để bao phủ retry và thời gian outage. Khi cùng key được nhận lại, hệ thống nên trả kết quả đã biết hoặc liên kết với notification trước đó thay vì tạo ticket mới. Nếu provider không hỗ trợ idempotency, lưu trạng thái gửi tại gateway và chấp nhận rằng vẫn có một cửa sổ nhỏ có thể gửi trùng.

### Dead-letter queue

Sau khi hết retry hoặc gặp lỗi không thể tự khôi phục, chuyển sự kiện vào dead-letter queue (DLQ) với lý do, thời điểm, provider và số lần thử. DLQ phải có owner, cảnh báo độc lập, quy trình replay và chính sách hết hạn. Không replay hàng loạt alert đã hết giá trị hoặc đã resolved; kiểm tra trạng thái incident trước khi gửi lại.

## 7. Tránh phụ thuộc vòng vào DNS, identity, secrets và control plane

Các dịch vụ nền tảng thường xuất hiện ở nhiều chặng trong pipeline. Hãy kiểm tra chúng như dependency riêng, không giả định chúng luôn sẵn sàng.

### DNS và service discovery

Nếu gateway chỉ gọi một hostname nội bộ và DNS nội bộ bị lỗi, tất cả notification có thể thất bại dù provider bên ngoài vẫn hoạt động. Phương án dự phòng có thể gồm endpoint đã được phân giải và quản lý trước, resolver ngoài failure domain hoặc một đường gửi trực tiếp có kiểm soát. Không hardcode IP lâu dài nếu provider dùng địa chỉ động; phải có quy trình cập nhật và kiểm tra chứng thư TLS.

### Identity và secrets

Nếu notification gateway cần gọi IAM hoặc secret manager đang bị lỗi để lấy credential, đường gửi có thể bị chặn. Có thể dùng workload identity và token được làm mới trước, cache credential trong thời gian ngắn theo chính sách, hoặc một credential khẩn cấp có phạm vi tối thiểu được quản lý riêng. Không nhúng secret lâu dài vào image, source code hoặc log. Credential dự phòng phải được xoay vòng, audit và kiểm thử; không để nó trở thành quyền truy cập rộng không kiểm soát.

### Control plane và orchestration

Nếu Prometheus, Alertmanager và notification gateway đều chạy trong cùng Kubernetes cluster, sự cố control plane, CNI hoặc node pool có thể làm tất cả cùng mất. Một lớp giám sát nhỏ ngoài cluster nên theo dõi health endpoint, node/cluster reachability và heartbeat của pipeline chính. Có thể dùng cluster quản trị riêng hoặc dịch vụ bên ngoài, nhưng cần đánh giá dependency của chính lớp đó.

### Thời gian và chứng thư

Sai lệch thời gian có thể làm token, TLS certificate hoặc timestamp của alert không hợp lệ. Theo dõi đồng bộ thời gian trên các node quan trọng. Certificate renewal và secret rotation phải có đường xử lý khi control plane hoặc identity service bị gián đoạn; không để quá trình gia hạn phụ thuộc hoàn toàn vào chính endpoint đang mất.

## 8. Fallback notification mà không tạo vòng lặp

Fallback không có nghĩa là mọi lỗi gửi lại được gửi qua một notification receiver khác nằm trong cùng hệ thống. Nếu primary gateway và fallback receiver đều phụ thuộc vào cùng DNS, cluster, IAM hoặc provider, chúng không phải hai đường độc lập.

Một chiến lược có thể chia theo severity:

| Mức | Đường chính | Fallback | Hành động |
|---|---|---|---|
| Info | Dashboard hoặc event log | Không cần gửi khẩn cấp | Giữ dữ liệu và theo dõi |
| Warning | Email/chat provider chính | Queue và retry; digest sau khi phục hồi | Gửi theo nhóm, tránh paging |
| Critical | Paging provider chính | SMS/voice hoặc thiết bị/kênh ngoài băng | Chuyển kênh khi không có acknowledgement |
| Pipeline critical | Alertmanager/gateway chính | Watchdog ngoài băng độc lập | Báo mất heartbeat qua hệ thống khác |

Không cấu hình hai receiver cùng gửi một notification critical ngay lập tức nếu điều đó tạo hai page cho mỗi alert bình thường. Có thể dùng escalation dựa trên acknowledgement hoặc trạng thái delivery. Nếu không có acknowledgement trong thời gian chính sách, fallback mới được kích hoạt.

Đặt giới hạn cho mỗi incident: số lần gửi, khoảng cách nhắc lại, số kênh fallback và thời gian dừng. Khi primary phục hồi, tránh replay toàn bộ backlog cũ cùng lúc. Ưu tiên alert vẫn firing, incident chưa resolved và sự kiện có tác động còn hiện hữu; bỏ hoặc đánh dấu stale các alert đã hết hạn theo chính sách.

## 9. Đo SLI/SLO cho pipeline cảnh báo

Cần đo độ tin cậy của pipeline như một dịch vụ. Một số SLI hữu ích:

| SLI | Định nghĩa | Điều cần quan sát |
|---|---|---|
| Alert evaluation freshness | Tuổi dữ liệu và độ trễ từ điều kiện đúng tới alert firing | Scrape lag, rule evaluation duration |
| Ingestion success | Tỷ lệ alert được gateway/queue chấp nhận và lưu bền vững | Accepted/persisted trên tổng yêu cầu hợp lệ |
| Notification delivery latency | Thời gian từ alert firing đến provider-accepted hoặc delivered | p50/p95/p99 theo severity và provider |
| Delivery success rate | Tỷ lệ notification được provider chấp nhận trong thời hạn | Success/failure theo loại lỗi |
| Acknowledgement latency | Thời gian từ notification đến khi người trực xác nhận | Phân vị thời gian acknowledge |
| Watchdog availability | Tỷ lệ heartbeat được hệ thống ngoài băng nhận đúng hạn | Missed heartbeat và thời gian gián đoạn |

Một SLO ví dụ có thể yêu cầu 99.9% alert critical được provider chấp nhận trong vòng 60 giây trong một cửa sổ 30 ngày. Đây chỉ là ví dụ; cần xác định mốc kết thúc đo là provider-accepted hay human-acknowledged, vì hai sự kiện này khác nhau. Với notification quan trọng, có thể đặt thêm SLO acknowledgement riêng.

Đừng chỉ đo tỷ lệ thành công tổng hợp. Phân tách theo provider, severity, vùng và loại alert để một provider lỗi không bị che bởi lượng lớn notification warning gửi thành công. Theo dõi cả missing alert: nếu không có alert nào được tạo trong một khoảng dài bất thường, heartbeat và canary giúp phát hiện pipeline im lặng.

Các chỉ số cần có cảnh báo riêng cho:

- Queue depth và tuổi sự kiện cũ nhất.
- Tỷ lệ retry, DLQ và provider error theo mã lỗi.
- Circuit breaker đang mở và thời gian mở.
- Alertmanager peer health và notification send failure.
- Heartbeat bị trễ hoặc mất.
- Credential sắp hết hạn, DNS resolution failure và certificate expiry.
- Số notification fallback và số alert stale bị loại.

Cảnh báo về các chỉ số này phải có đường gửi độc lập phù hợp. Nếu chỉ gửi qua chính gateway đang được cảnh báo, cần bổ sung watchdog ngoài băng.

## 10. Runbook khi pipeline cảnh báo suy giảm

Runbook phải giúp người trực phân biệt lỗi phát hiện, lỗi tiếp nhận, lỗi queue và lỗi provider. Một trình tự xử lý thực tế:

1. **Xác định phạm vi:** alert không được tạo, không tới Alertmanager, không được gateway nhận, không ghi được queue hay không tới provider?
2. **Kiểm tra heartbeat ngoài băng:** xác nhận monitoring plane còn gửi canary; xem thời điểm heartbeat cuối cùng và provider nào được kiểm tra.
3. **Kiểm tra dữ liệu đầu vào:** scrape freshness, target health, rule evaluation và trạng thái firing.
4. **Kiểm tra Alertmanager:** peer membership, route match, notification log, receiver configuration và send errors.
5. **Kiểm tra gateway/queue:** health, disk/quorum, queue depth, oldest age, DLQ, worker concurrency và backpressure.
6. **Kiểm tra nền tảng:** DNS, network route, TLS, IAM, credential, secret mount và đồng bộ thời gian.
7. **Chuyển đường dự phòng:** kích hoạt provider hoặc kênh ngoài băng theo severity; xác nhận một notification thử nghiệm tới receiver kiểm soát.
8. **Khôi phục backlog:** phân loại firing/resolved/stale, kiểm tra idempotency, replay theo tốc độ giới hạn và theo dõi quota.
9. **Xác nhận phục hồi:** heartbeat trở lại, canary thành công, queue giảm, provider nhận thông báo và đội trực acknowledge.
10. **Ghi nhận hậu kiểm:** lưu timeline, thời gian mất cảnh báo, số alert trễ/mất/trùng, failure domain gốc và hành động phòng ngừa.

Runbook cần có quyền truy cập khẩn cấp được kiểm soát, thông tin liên hệ của provider, endpoint kiểm thử, dashboard ngoài băng và hướng dẫn replay. Không đặt secret hoặc token trực tiếp trong runbook; ghi rõ nơi lấy credential và người được phép truy cập.

## 11. Kiểm thử khả năng chịu lỗi

Kiểm thử dự phòng phải xác nhận cả phát hiện lẫn delivery. Thực hiện trong staging hoặc diễn tập được phê duyệt, có giới hạn blast radius và người điều phối.

| Ca kiểm thử | Kỳ vọng | Bằng chứng |
|---|---|---|
| Dừng một Prometheus | Replica còn lại tiếp tục đánh giá rule | Alert firing và heartbeat không mất |
| Dừng một Alertmanager | Peer còn lại tiếp nhận alert | Notification vẫn tới receiver |
| Cô lập mạng gossip | Watchdog báo trạng thái cluster bất thường; ghi nhận khả năng duplicate | Peer health và notification log |
| DNS nội bộ lỗi | Kênh ngoài băng vẫn báo được sự cố | Canary qua resolver/provider độc lập |
| Secret manager không truy cập được | Credential đã cấp theo chính sách còn hiệu lực trong thời gian cho phép hoặc fallback được kích hoạt | Gateway auth result và audit |
| Queue không ghi được | Gateway từ chối hoặc buffer theo chính sách; không xác nhận persisted sai | Queue error, buffer utilization |
| Provider chính trả 429/5xx | Backoff, Retry-After và fallback đúng điều kiện | Attempt log, queue age, provider response |
| Provider chính mất hoàn toàn | Kênh dự phòng nhận critical alert | Delivery record và acknowledgement |
| DLQ tăng | Alert pipeline báo độc lập và có owner xử lý | DLQ depth, oldest age, replay record |
| Heartbeat ngừng | Dịch vụ ngoài băng phát cảnh báo qua đường riêng | Timestamp mất heartbeat và notification độc lập |
| Backlog sau outage | Replay theo giới hạn, bỏ stale và không tạo incident trùng | Idempotency result, backlog drain rate |

Không chỉ thử một thành phần tắt. Cần thử lỗi kết hợp có khả năng xảy ra, ví dụ mất DNS cùng lúc với provider chính lỗi, hoặc cluster control plane mất trong khi queue đầy. Các bài diễn tập phải xác định rõ tiêu chí dừng và phương án rollback.

Sau mỗi lần kiểm thử, ghi lại:

- Thời gian phát hiện lỗi pipeline.
- Thời gian tới notification dự phòng.
- Số alert bị trễ, mất, trùng hoặc stale.
- Failure domain dùng chung được phát hiện.
- Hành động khôi phục cần thao tác thủ công.
- Thay đổi runbook, topology hoặc quota cần thực hiện.

## 12. Những lỗi thiết kế thường gặp

- **Chạy toàn bộ monitoring trong cluster được giám sát:** lỗi cluster làm mất cả phát hiện và cảnh báo. Bổ sung watchdog hoặc monitoring ngoài cluster.
- **Hai provider nhưng cùng dependency:** cùng DNS, mạng hoặc gateway khiến cả hai đường cùng hỏng. Tách failure domain và kiểm thử độc lập.
- **Heartbeat đi qua một đường không đại diện:** probe Prometheus trực tiếp nhưng không thử Alertmanager và provider. Gửi canary qua toàn bộ pipeline cần bảo vệ.
- **Watchdog dùng lại pipeline chính:** mất pipeline thì watchdog cũng im lặng. Dùng hệ thống nhận heartbeat và notification ngoài băng.
- **Queue không giới hạn:** outage kéo dài làm queue tăng vô hạn, hết disk và gây sự cố lan rộng. Đặt capacity, TTL, backpressure và cảnh báo.
- **Retry không có jitter hoặc giới hạn:** khôi phục provider tạo retry storm. Dùng backoff, jitter, quota và circuit breaker.
- **Coi HTTP 200 là đã tới người trực:** gateway có thể chỉ nhận request. Theo dõi từng trạng thái persisted, provider-accepted, delivered và acknowledged.
- **Replay toàn bộ backlog:** alert stale gây page dồn dập sau outage. Lọc theo trạng thái incident, TTL và severity.
- **Credential dự phòng không được kiểm thử:** tới lúc cần mới phát hiện hết hạn hoặc thiếu quyền. Kiểm thử định kỳ và audit rotation.
- **Fallback tạo vòng lặp:** alert về gateway được gửi qua chính gateway. Dùng đường ngoài băng độc lập.
- **Không có idempotency:** timeout làm retry tạo nhiều ticket. Dùng key ổn định và trạng thái xử lý có thời hạn.
- **Không đo missing alert:** hệ thống im lặng bị hiểu nhầm là không có sự cố. Dùng watchdog, canary và SLI freshness.

## 13. Checklist trước khi đưa pipeline vào vận hành

- [ ] Có dependency graph cho đường metrics, rule, Alertmanager, gateway, queue, provider và acknowledgement.
- [ ] Các failure domain chung đã được đánh dấu và có phương án xử lý.
- [ ] Có ít nhất một watchdog ngoài băng không phụ thuộc vào pipeline chính.
- [ ] Heartbeat đi qua đường gửi thực tế và được nhận bởi hệ thống độc lập.
- [ ] Kênh fallback có provider, DNS, identity và credential được kiểm tra riêng.
- [ ] Queue có durability, replication, capacity, TTL, backpressure và DLQ.
- [ ] Retry có giới hạn, exponential backoff, jitter và tôn trọng rate limit.
- [ ] Receiver có idempotency hoặc quy trình xử lý notification trùng.
- [ ] Có phân biệt accepted, persisted, provider-accepted, delivered và acknowledged.
- [ ] SLI/SLO đo freshness, delivery latency, success rate và acknowledgement.
- [ ] Runbook mô tả chuyển kênh, replay backlog, loại stale và xác nhận phục hồi.
- [ ] Đã diễn tập mất Prometheus, Alertmanager, DNS, identity, queue, provider và network partition.
- [ ] Có kiểm thử kết hợp lỗi và kiểm tra định kỳ credential, certificate, quota, queue capacity.

Một pipeline cảnh báo đáng tin cậy phải tiếp tục báo được khi một phần của monitoring plane hoặc hạ tầng nền tảng suy giảm. Điều đó đòi hỏi hiểu failure domain, giữ đường heartbeat ngoài băng, buffer có giới hạn, retry có kiểm soát, receiver idempotent và runbook khôi phục rõ ràng. Quan trọng nhất, hệ thống kiểm tra sức khỏe của chính nó phải có một đường quan sát và thông báo độc lập; nếu không, lỗi lớn nhất của pipeline có thể chính là việc nó im lặng.

