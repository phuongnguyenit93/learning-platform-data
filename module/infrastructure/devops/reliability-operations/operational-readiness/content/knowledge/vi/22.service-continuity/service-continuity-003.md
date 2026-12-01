# Xác định thứ tự khôi phục theo quan hệ phụ thuộc

Khi một sự cố làm gián đoạn nhiều thành phần, khôi phục từng máy chủ hoặc dịch vụ theo thứ tự tùy ý có thể khiến hệ thống vẫn không hoạt động, tạo thêm lỗi hoặc làm dữ liệu mất nhất quán. Ứng dụng có thể đã chạy nhưng chưa kết nối được identity provider; worker có thể tiêu thụ message trước khi database sẵn sàng; API có thể nhận traffic trong khi cache hoặc schema chưa được khôi phục; một dịch vụ downstream có thể xử lý dữ liệu trước khi nguồn dữ liệu chuẩn được xác minh.

Thứ tự khôi phục cần dựa trên quan hệ phụ thuộc và mục tiêu nghiệp vụ. Nhóm phải biết thành phần nào cần thành phần nào để khởi động, xác thực, xử lý dữ liệu và phục vụ hành trình quan trọng; thành phần nào có thể phục hồi song song; điều kiện nào phải đạt trước khi mở traffic; và cách xử lý khi một dependency chưa thể khôi phục. Dependency map giúp biến những hiểu biết rời rạc thành kế hoạch có thể diễn tập, có owner và có tiêu chí xác minh.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, xác định recovery order là một phần của chuẩn bị liên tục dịch vụ. Mục tiêu của module là đánh giá khả năng vận hành trước production, từ ownership, SLI/SLO, capacity đến alert, runbook và incident response. Một dịch vụ chỉ có thể bàn giao an toàn khi nhóm chứng minh được các dependency thiết yếu, thứ tự khôi phục, RTO/RPO, data consistency và các bước kiểm tra sau phục hồi. Operational Readiness Review (ORR) cần xem bằng chứng từ kiến trúc, cấu hình, diễn tập và kết quả restore thay vì chỉ dựa vào sơ đồ lý thuyết.

## Vì sao thứ tự khôi phục quan trọng?

Một hệ thống production thường gồm nhiều lớp và luồng dữ liệu. Ứng dụng phụ thuộc vào network, DNS, identity, secret, database, queue, object storage, cache, external API và nền tảng triển khai. Các thành phần này lại có dependency riêng. Khi xảy ra outage vùng, hỏng dữ liệu, lỗi control plane hoặc sự cố bảo mật, không phải tất cả thành phần đều có thể phục hồi đồng thời.

Khôi phục sai thứ tự có thể gây ra:

- Ứng dụng khởi động liên tục rồi crash vì database, secret hoặc identity chưa sẵn sàng.
- Worker tiêu thụ queue khi schema, consumer contract hoặc dữ liệu nguồn chưa được xác minh.
- API nhận traffic trước khi dependency downstream đạt capacity, gây retry storm và quá tải dây chuyền.
- Cache được dựng lại từ dữ liệu chưa hoàn chỉnh, khiến kết quả sai tiếp tục được phục vụ.
- DNS hoặc routing trỏ đến endpoint chưa khỏe, tạo lỗi kéo dài dù backend đang phục hồi.
- Hai region cùng ghi vào một dataset sau failover, gây split-brain hoặc conflict.
- Một dịch vụ phụ thuộc vào chính công cụ điều phối hoặc identity bị gián đoạn, khiến nhóm không thể thực hiện recovery.
- Nhóm dùng hết thời gian RTO cho các bước không quan trọng trong khi hành trình nghiệp vụ cốt lõi chưa được khôi phục.

Recovery order giúp xác định prerequisite, đường găng, bước có thể chạy song song và điều kiện chuyển sang giai đoạn tiếp theo. Mục tiêu cuối cùng là khôi phục năng lực nghiệp vụ theo thứ tự ưu tiên, không phải đưa mọi component lên cùng một thời điểm.

## Phân biệt dependency và thứ tự khôi phục

Dependency là mối quan hệ trong đó một thành phần cần thành phần khác để thực hiện một chức năng. Thứ tự khôi phục là trình tự đưa các thành phần đó về trạng thái đủ khỏe để dependency được đáp ứng. Không phải mọi mối liên kết trong sơ đồ kiến trúc đều tạo ra một thứ tự tuần tự.

| Loại quan hệ | Ý nghĩa | Ảnh hưởng đến recovery |
|---|---|---|
| Hard runtime dependency | Thành phần không thể cung cấp chức năng nếu dependency không sẵn sàng | Phải khôi phục dependency trước hoặc dùng phương án thay thế đã kiểm thử |
| Startup dependency | Cần dependency trong lúc khởi động, nhưng có thể không cần liên tục sau đó | Phải xác minh startup path; tránh restart loop khi dependency chưa sẵn sàng |
| Data dependency | Thành phần cần dữ liệu, schema, event hoặc object từ thành phần khác | Phải xác minh nguồn dữ liệu, consistency và thứ tự replay/consumer |
| Control-plane dependency | Công cụ quản lý, identity, deployment hoặc orchestration cần để điều khiển recovery | Phải có recovery path độc lập hoặc phương án bootstrap |
| Soft/optional dependency | Chức năng chính vẫn hoạt động khi dependency mất, có thể degrade | Có thể phục hồi sau nếu degraded mode an toàn và được chấp nhận |
| External dependency | Dịch vụ bên ngoài tổ chức hoặc nhà cung cấp | Cần xác định support path, SLA/entitlement, fallback và giới hạn kiểm soát |
| Shared dependency | Nhiều service cùng sử dụng một thành phần | Có thể trở thành bottleneck hoặc failure domain chung; cần ưu tiên theo blast radius |
| Recovery-only dependency | Chỉ cần cho backup, restore, failover hoặc điều tra | Phải sẵn sàng đúng lúc cần; thường bị bỏ sót trong sơ đồ runtime |

Một dependency có thể thuộc nhiều loại. Ví dụ, secret manager vừa là startup dependency vừa là control-plane dependency. Database có thể là hard runtime dependency cho API, nhưng một số endpoint đọc có thể dùng replica hoặc cache trong degraded mode. Hãy ghi rõ điều kiện thay vì gán một nhãn chung.

### Dependency không đồng nghĩa với thứ tự triển khai

Một thành phần có thể được triển khai trước nhưng không cần phục hồi trước trong mọi tình huống. Ví dụ, observability platform quan trọng để xác minh nhưng có thể được phục hồi song song với database; một API phục vụ health endpoint có thể khởi động trước khi worker được phép nhận message. Kế hoạch cần mô tả trạng thái sẵn sàng theo chức năng, không chỉ theo tiến trình process.

### Khởi động được không đồng nghĩa sẵn sàng phục vụ

Một process có thể chạy nhưng chưa đáp ứng dependency hoặc chưa an toàn để nhận traffic. Phân biệt:

- **Created/started:** tài nguyên hoặc process đã được tạo và khởi động.
- **Healthy:** các kiểm tra sức khỏe cục bộ đạt.
- **Dependency-ready:** dependency thiết yếu đã kết nối và đáp ứng hợp đồng.
- **Data-ready:** schema, dữ liệu, replication và consistency đã đạt điều kiện.
- **Operationally-ready:** alert, dashboard, quyền vận hành và runbook hoạt động.
- **Traffic-ready:** có thể nhận một phần hoặc toàn bộ traffic theo tiêu chí đã phê duyệt.

Readiness probe hoặc health check cần phản ánh đúng trạng thái cần thiết. Không đưa traffic chỉ vì container đã ở trạng thái Running.

## Xây dựng dependency inventory

Trước khi tính thứ tự, cần có danh mục dependency đủ đầy và cập nhật. Inventory nên mô tả cả phụ thuộc trực tiếp lẫn gián tiếp, bao gồm các dịch vụ chỉ xuất hiện khi khôi phục.

### Thành phần cần kiểm kê

Tùy kiến trúc, danh mục có thể gồm:

- **Network foundation:** routing, subnet, firewall/security group, load balancer, private connectivity và service mesh.
- **Name resolution:** DNS zone, resolver, service discovery và certificate endpoint.
- **Identity and access:** identity provider, federation, IAM, workload identity, KMS và secret manager.
- **Compute/platform:** cloud account/project, cluster control plane, node pool, hypervisor, container registry và orchestration.
- **Data systems:** database, storage, object store, backup catalog, snapshot, replication và key encryption.
- **Messaging:** broker, queue, stream, schema registry, consumer group và dead-letter queue.
- **Application services:** API, worker, scheduler, batch job, frontend, internal service và shared library/config service.
- **Observability:** metric, log, trace, alert manager, paging và incident platform.
- **External providers:** payment, email, identity verification, CDN, SaaS, vendor support và partner API.
- **Operational tooling:** CI/CD, artifact registry, source of truth, configuration management, bastion và recovery automation.
- **Business capabilities:** đăng nhập, đặt hàng, thanh toán, đối soát, fulfillment, báo cáo hoặc chức năng mà người dùng cần.

Đừng chỉ liệt kê những gì chạy trong production. Một backup có thể nằm trong object storage riêng, cần KMS và catalog để restore; nếu các dependency này không có trong recovery plan, backup tồn tại nhưng không thể sử dụng. Một cluster có thể cần identity provider để người vận hành truy cập; nếu identity provider cũng bị sự cố, phải có đường break-glass đã được kiểm soát.

### Trường thông tin cho mỗi dependency

| Trường | Câu hỏi cần trả lời |
|---|---|
| Dependency ID/name | Thành phần nào được tham chiếu? |
| Owner/team | Ai vận hành và ai có quyền quyết định phục hồi? |
| Type | Runtime, startup, data, control-plane, optional, external hay recovery-only? |
| Direction | Service này cần dependency nào; dependency nào cần service này? |
| Criticality | Mất dependency ảnh hưởng chức năng hoặc dịch vụ nào? |
| Scope/failure domain | Region, zone, account, cluster, tenant hoặc vendor nào? |
| Interface/contract | API, protocol, schema, identity, topic hoặc storage path nào được dùng? |
| Recovery target | RTO/RPO hoặc thời gian sẵn sàng cần đạt của dependency? |
| Recovery method | Restore, failover, rebuild, redeploy, replay hay chuyển sang fallback? |
| Prerequisites | KMS, DNS, network, approval, capacity hoặc dữ liệu nào cần trước? |
| Readiness evidence | Health check, smoke test, consistency check, audit hoặc owner confirmation nào? |
| Fallback/degraded mode | Có thể vận hành khi dependency chưa sẵn sàng không? Giới hạn nào? |
| Contact/escalation | Kênh gọi owner, specialist hoặc vendor là gì? |
| Last verified | Dependency map và recovery procedure được kiểm tra lần cuối khi nào? |

Ghi rõ dependency thuộc team khác hoặc vendor; không suy ra rằng nhóm service owner có quyền khôi phục thành phần đó. Liên kết đến service catalog, contract/support reference hoặc runbook có kiểm soát.

## Mô hình hóa dependency graph

Dependency graph biểu diễn các thành phần và mối quan hệ giữa chúng. Mỗi node là một hệ thống, capability hoặc resource; mỗi edge thể hiện một quan hệ có hướng và có ý nghĩa. Graph giúp nhìn ra dependency bắc cầu, điểm tập trung rủi ro, vòng phụ thuộc và các nhánh có thể phục hồi song song.

### Quy ước hướng cạnh

Để tránh hiểu nhầm, chọn một quy ước và ghi rõ trên sơ đồ. Trong bài này, cạnh `A -> B` có nghĩa **A cần B**. Vì vậy, khi khôi phục, B thường phải đạt điều kiện trước A. Ví dụ:

```mermaid
flowchart BT
    DNS[DNS / Network]
    IAM[Identity / KMS / Secrets]
    DB[Database]
    MQ[Message Broker]
    API[Orders API]
    WORKER[Orders Worker]
    WEB[Customer Web]
    DNS --> API
    IAM --> API
    DB --> API
    MQ --> WORKER
    DB --> WORKER
    API --> WEB
```

Sơ đồ trên thể hiện quan hệ “thành phần ở đầu mũi tên cần thành phần ở cuối mũi tên” theo hướng phục vụ minh họa; nếu dùng công cụ graph khác, cần chú giải tương đương. Trên sơ đồ thực tế, nên ghi edge label như `resolves`, `authenticates`, `reads/writes`, `publishes`, `consumes`, `encrypts/decrypts` hoặc `routes` để biết dependency cần gì.

### Phân biệt dependency trực tiếp và bắc cầu

Orders API có thể gọi Payment API, trong khi Payment API lại cần DNS, identity và database riêng. Nếu chỉ ghi API phụ thuộc Payment API, kế hoạch có thể bỏ qua những prerequisite gián tiếp. Dependency closure là tập hợp tất cả thành phần cần thiết để một capability hoạt động, bao gồm cả các dependency bắc cầu.

Tuy nhiên, không nên mở rộng graph vô hạn đến mọi dịch vụ nền tảng. Chọn boundary theo mục tiêu recovery và ghi rõ những dependency được cung cấp như managed service hoặc nằm ngoài quyền kiểm soát. Với dependency ngoài phạm vi, cần có trạng thái/contract và phương án liên hệ.

### Phát hiện vòng phụ thuộc

Một graph có vòng, ví dụ A cần B để khởi động nhưng B lại cần A, có thể khiến recovery bị deadlock. Vòng có thể xuất hiện vì:

- Service discovery cần application service để cung cấp DNS record động.
- Monitoring/incident tool chạy trong cluster đang cần khôi phục.
- Secret manager cần identity provider, nhưng identity provider lại cần secret manager.
- Hai service cần nhau để hoàn thành startup hoặc health check.
- Migration/job khởi động trước khi database hoặc schema tương thích.

Khi phát hiện cycle, xác định bootstrap path hoặc phá vòng bằng thành phần độc lập: static endpoint dự phòng, cached credential có thời hạn và kiểm soát, local break-glass, control plane ngoài failure domain, startup mode không yêu cầu dependency tùy chọn hoặc quy trình thủ công được diễn tập. Không che vòng phụ thuộc bằng cách xóa một cạnh khỏi sơ đồ.

### Xác định dependency bắt buộc và tùy chọn theo chức năng

Một service có thể có dependency bắt buộc cho một số endpoint nhưng tùy chọn cho endpoint khác. Ví dụ, recommendation service có thể không cần để người dùng xem đơn hàng; payment provider có thể không cần để người dùng xem lịch sử giao dịch; cache có thể mất nhưng dữ liệu chuẩn vẫn ở database. Hãy lập dependency theo capability hoặc user journey, không chỉ theo service name.

## Từ dependency graph đến recovery order

Khi graph đã đủ, nhóm xác định những prerequisite cần đạt trước từng capability. Với graph không có cycle, có thể dùng topological ordering để tạo một thứ tự hợp lệ: node không còn prerequisite chưa phục hồi có thể được đưa vào wave tiếp theo. Nếu nhiều node độc lập, có thể khôi phục song song.

Thứ tự hợp lệ về mặt graph chưa chắc là thứ tự tối ưu về nghiệp vụ. Cần kết hợp criticality, RTO, RPO, capacity, shared dependencies, data consistency và thời gian thực hiện để quyết định ưu tiên.

### Quy trình xác định thứ tự

1. Xác định business service và capability cần khôi phục trước.
2. Liệt kê dependency closure cho từng capability.
3. Gắn loại dependency, owner, failure domain và trạng thái hiện tại.
4. Xác định prerequisite về identity, network, key, control plane, data và capacity.
5. Kiểm tra graph có cycle, single point of failure hoặc dependency chưa có owner không.
6. Đặt điều kiện readiness cho từng node và edge.
7. Nhóm các node có thể phục hồi song song thành recovery wave.
8. Sắp xếp wave theo critical path, RTO/RPO và business priority.
9. Xác định gate trước khi mở traffic hoặc cho phép data processing.
10. Diễn tập, đo thời gian thực tế và cập nhật graph/runbook.

### Recovery wave

Recovery wave là nhóm thành phần có thể được khôi phục trong cùng giai đoạn vì prerequisite đã sẵn sàng. Một mô hình tham khảo:

| Wave | Mục tiêu | Thành phần thường gặp | Gate trước wave tiếp |
|---|---|---|---|
| 0. Mobilize and access | Nhóm phản ứng có thể truy cập và điều phối | Incident channel, paging, break-glass, recovery credentials, vendor contact | Người có thẩm quyền và đường liên lạc hoạt động |
| 1. Foundation | Khôi phục nền tảng và control cần thiết | Network, DNS, IAM bootstrap, KMS, secret access, cluster/control plane | Quản trị viên truy cập được, route và key hoạt động |
| 2. Data and shared services | Khôi phục dữ liệu và dependency dùng chung | Database, object storage, broker, schema registry, shared config | Integrity, replication, schema và capacity đạt |
| 3. Core application | Khôi phục capability nghiệp vụ cốt lõi | API, authentication integration, critical workers | Dependency-ready, smoke test và business validation đạt |
| 4. Supporting capabilities | Khôi phục chức năng phụ trợ | Reporting, analytics, recommendation, non-critical batch | Core flow ổn định, tài nguyên còn đủ |
| 5. Full traffic and reconciliation | Mở rộng vận hành và hoàn tất đối soát | Traffic ramp-up, backlog replay, downstream sync, reporting | SLO, data consistency và backlog đạt ngưỡng |

Đây là cấu trúc gợi ý, không phải thứ tự cố định cho mọi hệ thống. Một số workload cần broker trước database; một số hệ thống dùng managed identity phụ thuộc vào control plane cloud; một số database cần network, KMS và storage nhưng không cần application cluster. Điều chỉnh wave theo dependency graph thật.

### Topological ordering và parallel recovery

Nếu A cần B và C, còn B và C độc lập, có thể phục hồi B và C song song; chỉ khi cả hai đạt gate mới phục hồi A. Không cần chờ một nhánh không liên quan nếu nó không nằm trong dependency closure của capability đang ưu tiên.

Ví dụ:

```mermaid
flowchart TD
    N[Network and DNS] --> DB[Orders Database]
    K[KMS and Secrets] --> DB
    N --> MQ[Message Broker]
    K --> MQ
    DB --> API[Orders API]
    N --> API
    K --> API
    DB --> W[Orders Worker]
    MQ --> W
    API --> WEB[Customer Web]
    W --> F[Fulfillment flow]
```

Trong ví dụ, Network/DNS và KMS/Secrets có thể là prerequisite chung. Database và broker có thể được khôi phục song song nếu không có phụ thuộc lẫn nhau. API cần database, network và secrets; worker cần database và broker; web cần API; fulfillment cần worker. Gate cần xác minh từng dependency thực tế trước khi bật workload.

## Ưu tiên theo business capability, RTO và RPO

Recovery order cần bắt đầu từ điều doanh nghiệp cần phục hồi. Một hệ thống có thể có nhiều service nhưng không phải tất cả đều có cùng mức quan trọng.

### Business capability và criticality

Xác định các hành trình cần khôi phục: đăng nhập, tạo đơn, thanh toán, tra cứu, fulfillment, đối soát hoặc báo cáo. Ghi tác động khi capability bị mất, nhóm người dùng bị ảnh hưởng, thời gian có thể chấp nhận gián đoạn và dependency của capability đó.

Một dependency dùng chung có thể có criticality cao dù bản thân nó không phải sản phẩm hướng người dùng. Identity provider, KMS, DNS hoặc database platform có thể chặn nhiều capability. Tuy nhiên, không nên ưu tiên chỉ dựa trên số lượng service phụ thuộc; cần tính đến blast radius, workaround, thời gian phục hồi và khả năng khôi phục độc lập.

### RTO và thứ tự khôi phục

Recovery Time Objective (RTO) là mục tiêu thời gian tối đa để khôi phục một dịch vụ hoặc capability sau gián đoạn, theo định nghĩa của tổ chức. Recovery order cần bảo đảm tổng thời gian prerequisite, restore, validation và traffic ramp-up nằm trong mục tiêu. Nếu dependency mất phần lớn thời gian RTO, nó là một phần của critical path.

Không cộng máy móc RTO của mọi dependency nếu các nhánh có thể chạy song song. Với các nhánh tuần tự, thời gian đường găng thường là tổng thời gian các bước liên tiếp; với các nhánh song song, thời gian chờ gate phụ thuộc nhánh chậm nhất. Cần cộng cả thời gian phê duyệt, truy cập, kiểm tra consistency và xác minh nghiệp vụ.

### RPO và data dependency

Recovery Point Objective (RPO) là mức mất dữ liệu tối đa có thể chấp nhận theo khoảng thời gian hoặc cách đo đã định nghĩa. RPO của database, queue, object store và hệ thống downstream có thể khác nhau. Khi phục hồi nhiều kho dữ liệu, cần chọn recovery point tương thích hoặc có quy trình reconciliation để xử lý độ lệch.

Ví dụ, database được restore đến 10:00 nhưng queue được replay từ 10:15 có thể tạo event tham chiếu đến bản ghi chưa tồn tại. Ngược lại, queue được đưa về thời điểm cũ hơn database có thể làm mất sự kiện cần xử lý. Recovery plan cần xác định nguồn dữ liệu chuẩn, thứ tự restore/replay, checkpoint và cách loại bỏ duplicate.

### Ma trận ưu tiên

| Tiêu chí | Câu hỏi | Ảnh hưởng đến thứ tự |
|---|---|---|
| Business impact | Capability nào gây tổn thất lớn nếu chưa phục hồi? | Ưu tiên dependency closure của capability quan trọng |
| RTO | Cần phục hồi trong bao lâu? | Ưu tiên critical path và prerequisite có thời gian dài |
| RPO | Có thể mất bao nhiêu dữ liệu? | Chọn recovery point và thứ tự đồng bộ dữ liệu phù hợp |
| Dependency centrality | Thành phần nào chặn nhiều capability? | Cân nhắc phục hồi shared dependency sớm |
| Restore duration | Thành phần nào cần nhiều thời gian? | Có thể khởi động sớm nếu prerequisite đã đạt |
| Data consistency | Có thể ghi/đọc/replay an toàn chưa? | Giữ consumer/traffic đến khi integrity gate đạt |
| Capacity | Thành phần nào cạnh tranh tài nguyên? | Điều chỉnh wave để tránh gây quá tải |
| Reversibility | Hành động có thể đảo ngược không? | Đặt approval/gate chặt cho hành động destructive |
| Fallback | Có thể vận hành ở degraded mode không? | Có thể trì hoãn dependency tùy chọn nếu giới hạn được chấp nhận |
| Ownership | Ai có thể thực hiện và phê duyệt? | Không lên kế hoạch dựa trên bước chưa có owner hoặc quyền |

## Phân tích critical path và bottleneck

Critical path là chuỗi bước phụ thuộc quyết định thời gian sớm nhất để một capability trở lại trạng thái phục vụ. Một dependency có thời gian restore dài hoặc phải chờ approval có thể kéo dài toàn bộ recovery dù các thành phần khác đã sẵn sàng.

### Ví dụ tính đường găng

Giả sử capability checkout cần network (15 phút), KMS/secret access (10 phút), database restore (45 phút), API deploy (10 phút) và validation (15 phút). Network và KMS có thể phục hồi song song; database chỉ bắt đầu sau khi network và key sẵn sàng; API sau database; validation cuối cùng.

Thời gian từ đầu đến khi traffic-ready trong mô hình đơn giản là:

\[
T = \max(15, 10) + 45 + 10 + 15 = 85\text{ phút}
\]

Nếu RTO mục tiêu là 60 phút, kế hoạch hiện tại không đạt. Nhóm cần giảm thời gian restore, dùng replica/failover đã chuẩn bị, pre-provision network/key access, tối ưu validation hoặc thay đổi capability recovery path. Không thể đạt RTO chỉ bằng cách yêu cầu mọi người thao tác nhanh hơn nếu critical path vẫn dài hơn mục tiêu.

Con số trên chỉ minh họa. Kế hoạch thực tế cần đo bằng diễn tập, bao gồm thời gian phát hiện, gọi người, truy cập, approval, restore, replay, kiểm tra và mở traffic. Đừng bỏ thời gian chờ vendor hoặc thời gian xác minh dữ liệu khỏi phép tính.

### Shared dependency và blast radius

Một shared dependency có thể chặn nhiều service. Ưu tiên nó sớm có thể mở đường cho nhiều capability, nhưng cũng có thể trở thành bottleneck nếu nhiều team cùng yêu cầu tài nguyên hoặc thao tác trên đó. Cần có owner điều phối, giới hạn concurrency, capacity cho restore và thứ tự cấp tài nguyên.

Không phục hồi shared dependency chỉ dựa trên trạng thái process. Ví dụ, database platform đã online nhưng replication lag lớn, KMS key chưa mở hoặc storage IOPS bị giới hạn thì chưa sẵn sàng cho toàn bộ workload. Định nghĩa gate theo khả năng thực tế và tải dự kiến.

## Thứ tự khôi phục theo lớp kiến trúc

Các lớp dưới đây là checklist định hướng. Kiến trúc thật có thể khác, dùng managed service hoặc gộp nhiều lớp.

### 1. Kênh điều phối và quyền truy cập recovery

Trước khi thay đổi production, nhóm cần có incident channel, paging, quyền truy cập khẩn cấp được kiểm soát, danh sách owner và runbook. Nếu identity provider chính bị sự cố, cần phương án truy cập break-glass và audit dự phòng. Nếu incident platform nằm trong failure domain bị ảnh hưởng, phải có cách ghi timeline/decision tạm thời.

### 2. Network, DNS và connectivity

Khôi phục routing, subnet, firewall, private endpoint, VPN/bastion, load balancer, DNS và service discovery cần thiết. Kiểm tra route hai chiều, name resolution, TLS path và kết nối giữa các zone/region. DNS record có thể còn trỏ đến endpoint cũ; không chuyển traffic chỉ vì record đã cập nhật, cần kiểm tra TTL, propagation và health của target.

### 3. Identity, KMS và secrets

Xác minh identity provider, workload identity, IAM policy, key management và secret retrieval. Không bật ứng dụng nếu nó chưa thể lấy secret đúng hoặc quyền workload quá rộng. Với key bị thu hồi hoặc nghi lộ, dùng key/credential mới theo quy trình bảo mật; không khôi phục key cũ chỉ để nhanh hơn.

### 4. Compute và control plane

Khôi phục cloud account access, cluster control plane, node, container runtime, registry, orchestration và configuration management. Xác minh đủ capacity, image có thể pull, policy/admission hoạt động và người vận hành có thể điều khiển hệ thống. Control plane cần recovery path riêng nếu nó phụ thuộc vào chính cluster đang bị gián đoạn.

### 5. Data stores và shared data services

Khôi phục database, object storage, file system, search index, cache và backup catalog theo thứ tự phù hợp với nguồn dữ liệu chuẩn. Với database, xác minh recovery point, schema, replication, transaction log, consistency và quyền truy cập. Với object storage, xác minh bucket/policy/versioning/encryption và object cần thiết. Cache hoặc index thường có thể rebuild sau khi nguồn chuẩn đạt.

### 6. Messaging và event infrastructure

Khôi phục broker, queue, stream, schema registry, consumer group và DLQ. Xác định producer/consumer nào được bật trước, offset nào được dùng, message nào cần replay và cách chống duplicate. Không cho consumer chạy tự động trước khi database/schema và event contract sẵn sàng.

### 7. Core application và authentication integration

Khôi phục API và service cốt lõi theo dependency closure. Kiểm tra startup, readiness, authentication, database query, downstream call, feature flag và business flow. Mở traffic từng bước nếu cần; giới hạn chức năng phụ thuộc vào component chưa sẵn sàng.

### 8. Worker, scheduler và batch processing

Khởi động worker sau khi data store, broker, schema và idempotency controls đạt. Kiểm tra consumer lag, queue age, retry/DLQ, lock/lease, scheduled job và khả năng xử lý lại. Cân nhắc rate limit để backlog không làm quá tải database hoặc downstream.

### 9. Supporting service và analytics

Khôi phục reporting, analytics, recommendation, notification hoặc chức năng không cản trở hành trình cốt lõi sau khi core flow ổn định. Nếu một supporting service là dependency bắt buộc cho capability cụ thể, đưa nó vào dependency closure của capability đó.

### 10. Mở rộng traffic và hoàn tất đối soát

Chỉ mở traffic theo từng bước sau khi gate kỹ thuật, dữ liệu và nghiệp vụ đạt. Theo dõi SLI/SLO, saturation, queue age, error budget và business KPI. Hoàn tất reconciliation, replay và kiểm tra các giao dịch chưa rõ kết quả trước khi tuyên bố phục hồi hoàn toàn.

## Xử lý data dependency và consistency trong recovery

Data dependency thường phức tạp hơn dependency network hoặc compute vì khôi phục một hệ thống có thể thay đổi trạng thái của hệ thống khác. Cần xác định nguồn dữ liệu chuẩn, quan hệ transaction và thứ tự replay.

### Source of truth và recovery point

Với mỗi dataset, xác định hệ thống nào là nguồn chuẩn. Cache, search index, analytics store và materialized view thường là bản sao/dữ liệu dẫn xuất; có thể rebuild từ nguồn chuẩn nếu đủ dữ liệu. Không restore một bản sao cũ rồi coi nó là nguồn chuẩn khi database chính đã có giao dịch mới hơn.

Ghi rõ:

- Recovery point/time và nguồn snapshot/log.
- Transaction cuối cùng được xác nhận.
- Replication lag và consistency model.
- Dữ liệu nào được phép mất hoặc cần replay.
- Dataset phụ thuộc và cách tái tạo.
- Cách xác định duplicate, missing, out-of-order và orphan record.
- Quy trình reconciliation và người xác nhận nghiệp vụ.

### Database trước application

Ứng dụng chỉ nên nhận traffic khi database đã phục hồi đến recovery point được chọn, schema tương thích với phiên bản app, replication ổn định và integrity check đạt. Nếu schema migration được triển khai trước sự cố, cần xác định phiên bản app nào tương thích với schema hiện tại. Không chạy down migration destructive chỉ để làm database “giống phiên bản cũ”.

### Broker, event và consumer

Broker có thể giữ message được tạo trước hoặc trong thời gian sự cố. Trước khi bật consumer:

- Xác minh schema registry và event version.
- Xác định offset/checkpoint và thời điểm replay.
- Kiểm tra database có chứa trạng thái tương ứng không.
- Xác minh consumer idempotent hoặc có deduplication.
- Chọn tốc độ replay để không gây saturation.
- Giữ message lỗi trong quarantine/DLQ thay vì xóa vội.
- Đối soát side effect đã phát ra downstream.

### Cache và index sau restore

Cache có thể được xóa và rebuild, nhưng warm-up đồng thời có thể gây cache stampede. Search index có thể cần rebuild từ database hoặc event log; xác minh mapping và watermark. Không phục vụ kết quả từ index cũ nếu nó không đồng bộ với nguồn chuẩn. Có thể bật read-only hoặc giới hạn chức năng trong lúc rebuild.

### Split-brain và failover

Khi chuyển giữa primary/secondary hoặc region, phải xác nhận chỉ một writer có quyền ghi hoặc cơ chế multi-writer được thiết kế rõ. Fencing token, lease, quorum, replication role và network isolation giúp tránh hai primary cùng hoạt động. Không mở lại writer ở site cũ chỉ vì site đó đã online; xác nhận nó đã bị fence hoặc đồng bộ về trạng thái hợp lệ.

## Degraded mode và dependency chưa sẵn sàng

Không phải lúc nào mọi dependency cũng phục hồi cùng lúc. Degraded mode cho phép cung cấp một phần chức năng trong giới hạn an toàn, ví dụ chỉ đọc, tạm dừng thanh toán, queue công việc để xử lý sau hoặc ẩn recommendation. Degraded mode cần được thiết kế trước và có tiêu chí bật/tắt; không ứng biến trong incident nếu chưa hiểu side effect.

Với mỗi optional dependency, ghi:

- Chức năng nào vẫn hoạt động khi dependency mất?
- Chức năng nào bị tắt hoặc giới hạn?
- Dữ liệu có được ghi tạm hoặc xếp hàng không?
- Thời hạn tối đa có thể giữ dữ liệu chờ?
- Khi dependency phục hồi, replay/reconciliation theo thứ tự nào?
- Người dùng và stakeholder được thông báo ra sao?
- Điều kiện nào buộc ngừng toàn bộ capability để tránh dữ liệu sai?

Một fallback chỉ được coi là sẵn sàng khi đã kiểm thử giới hạn, capacity và phục hồi trở lại chế độ bình thường. Ví dụ, queue tạm có thể giữ request trong vài giờ nhưng phải có giới hạn dung lượng, expiry, idempotency và cơ chế xử lý khi quá hạn.

## Recovery gate và tiêu chí readiness

Mỗi wave cần có gate rõ ràng. Gate không chỉ là “service healthy”; nó phải xác minh prerequisite thực sự đáp ứng hợp đồng và tải cần thiết.

| Gate | Điều cần xác minh | Bằng chứng |
|---|---|---|
| Access gate | Người vận hành và automation có quyền đúng, break-glass hoạt động nếu cần | Access test, JIT/PAM audit, owner confirmation |
| Network gate | DNS, route, firewall, TLS và kết nối hai chiều đúng | Connectivity test, DNS lookup, certificate check |
| Identity/secret gate | Workload identity, KMS key và secret retrieval hợp lệ | Auth test, key access event, secret reference/version |
| Platform gate | Control plane, compute, registry và orchestration sẵn sàng | Cluster health, node capacity, image pull và policy check |
| Data gate | Recovery point, schema, replication và integrity đạt | Restore report, migration ledger, integrity query, RPO result |
| Messaging gate | Broker/schema/offset và consumer contract phù hợp | Queue/stream health, lag, schema compatibility, replay plan |
| Application gate | Startup, readiness, dependency call và smoke test đạt | Health endpoint, trace, synthetic/business test |
| Traffic gate | Có thể mở traffic theo tỷ lệ mà không vượt capacity | Load test, SLI/SLO dashboard, routing check |
| Business gate | Hành trình cốt lõi và invariant nghiệp vụ đúng | Business validation, reconciliation, owner sign-off |
| Operational gate | Alert, runbook, paging, support và incident record hoạt động | Test page, dashboard, runbook exercise |

Gate cần có owner, điều kiện pass/fail, nguồn evidence và người có quyền cho phép chuyển wave. Nếu chưa đủ dữ liệu, trạng thái là `PENDING` hoặc `INCONCLUSIVE`, không mặc định pass.

## Lập recovery runbook theo wave

Runbook cần cho phép người trực biết thành phần nào được khôi phục trước, ai thực hiện, điều kiện bắt đầu, lệnh hoặc thao tác được phép, kết quả cần thấy và điều kiện dừng.

Mỗi bước nên có:

1. Step ID và recovery wave.
2. Dependency prerequisite và trạng thái phải đạt.
3. Owner/role và người phê duyệt.
4. Input, credential/reference và công cụ cần dùng.
5. Hành động hoặc procedure tham chiếu.
6. Thời gian ước tính và timeout.
7. Validation command/test và expected result.
8. Điều kiện dừng, rollback hoặc escalation.
9. Evidence cần lưu và nơi lưu.
10. Bước tiếp theo được mở khi gate đạt.

Các thao tác destructive như restore database, promote replica, purge queue, đổi DNS hoặc fence writer phải có cảnh báo, approval và xác minh target. Không đưa secret trực tiếp vào runbook. Link đến credential manager hoặc quy trình JIT phù hợp.

### Mẫu recovery plan

```yaml
recovery_plan:
  service: orders-platform
  owner: commerce-platform
  business_capability: checkout
  targets:
    rto: "approved-target"
    rpo: "approved-target"
  dependency_convention: "A requires B"
  waves:
    - id: wave-0
      name: mobilize-and-access
      steps:
        - id: access-001
          component: recovery-access
          owner: platform-operations
          prerequisites: []
          validation: "On-call can access incident record and approved recovery path"
          gate: access-ready
    - id: wave-1
      name: foundation
      steps:
        - id: foundation-001
          component: network-dns
          owner: network-team
          prerequisites: [access-ready]
          validation: "Required routes and DNS names resolve to intended endpoints"
          gate: network-ready
        - id: foundation-002
          component: kms-secrets
          owner: security-platform
          prerequisites: [access-ready]
          validation: "Approved workload identity can access required key and secret references"
          gate: identity-ready
    - id: wave-2
      name: shared-data
      steps:
        - id: data-001
          component: orders-database
          owner: database-team
          prerequisites: [network-ready, identity-ready]
          validation: "Recovery point, schema, replication and integrity checks pass"
          gate: database-ready
    - id: wave-3
      name: core-application
      steps:
        - id: app-001
          component: orders-api
          owner: commerce-platform
          prerequisites: [database-ready, network-ready, identity-ready]
          validation: "Dependency checks and checkout smoke test pass"
          gate: api-traffic-ready
  traffic:
    initial_scope: "approved-cohort"
    expansion_requires:
      - api-traffic-ready
      - business-validation-passed
      - slo-guardrails-passed
  evidence_location: "approved-incident-evidence-store"
```

Các giá trị RTO/RPO, tên team, component và validation trong ví dụ là placeholder. Kế hoạch thật cần dùng target đã được phê duyệt, dependency thực tế, test có thể thực hiện và evidence reference. Không xem tên gate trong YAML là một workflow tự chạy nếu chưa có orchestrator hoặc người chịu trách nhiệm thực hiện.

## Ví dụ: khôi phục nền tảng xử lý đơn hàng

Giả sử nền tảng gồm Customer Web, Orders API, Orders Database, Message Broker, Orders Worker, Payment Provider, Identity Provider, DNS/Network và Observability. Customer Web cần Orders API; API cần database, identity và network; worker cần database và broker; fulfillment cần worker; thanh toán phụ thuộc payment provider bên ngoài. Observability cần để theo dõi nhưng không phải dependency runtime bắt buộc cho mọi request.

### Xác định capability ưu tiên

Nhóm nghiệp vụ chọn capability cần khôi phục trước là đăng nhập và tạo đơn hàng. Reporting và recommendation có thể chờ. Thanh toán có thể cần được khôi phục theo một luồng riêng; nếu payment provider chưa sẵn sàng, hệ thống chỉ được lưu đơn ở trạng thái pending nếu business process và idempotency cho phép.

### Xác định prerequisite

- Incident team cần có quyền truy cập recovery và kênh phối hợp.
- Network/DNS và identity cần hoạt động để người dùng/workload xác thực và kết nối.
- Database phải được restore đến recovery point đã chọn và vượt integrity check.
- Broker cần sẵn sàng với schema/offset đã xác minh trước khi bật consumer.
- Orders API có thể khởi động sau database, identity và network.
- Worker chỉ được bật sau khi database, broker và idempotency check đạt.
- Customer Web mở traffic sau khi API vượt smoke test.
- Payment Provider được xác minh độc lập; nếu chưa sẵn sàng, chỉ bật degraded flow đã được phê duyệt.
- Observability được phục hồi song song hoặc dùng monitoring fallback để kiểm soát traffic.

### Recovery waves

| Wave | Hành động | Gate |
|---|---|---|
| 0 | Mở incident record, xác minh quyền, gọi owner database/platform và kiểm tra vendor contact | Có người điều phối, quyền và runbook |
| 1 | Khôi phục network/DNS và identity/secret song song | Connectivity, authentication và key access đạt |
| 2 | Restore Orders Database; khôi phục broker và schema registry theo dependency thực tế | Recovery point, schema, data integrity và broker health đạt |
| 3 | Khởi động Orders API với traffic nội bộ/synthetic; giữ worker ở trạng thái pause | API dependency-ready, smoke test và business validation đạt |
| 4 | Bật worker với concurrency giới hạn, kiểm tra queue age và duplicate protection | Consumer xử lý đúng, backlog không gây saturation |
| 5 | Mở Customer Web theo cohort; xác minh payment provider hoặc giữ payment ở degraded mode | Checkout flow và SLI/SLO đạt theo phạm vi đã phê duyệt |
| 6 | Tăng traffic, replay backlog và đối soát giao dịch | Data consistency, business KPI và capacity đạt |

Đây là một phương án minh họa, không phải thứ tự bắt buộc. Nếu broker là prerequisite của API startup trong kiến trúc thật, phải chuyển broker lên wave phù hợp. Nếu database và broker dùng chung storage hoặc KMS, cần xét dependency và capacity của nền tảng đó. Nếu Identity Provider phụ thuộc một dịch vụ khác, bổ sung dependency closure.

### Kiểm soát mở traffic

Sau khi API và worker chạy, không mở toàn bộ traffic ngay. Bắt đầu bằng synthetic request hoặc cohort nhỏ, theo dõi error rate, latency, database saturation, queue age và business success. Worker có thể cần xử lý backlog theo tốc độ giới hạn để tránh tạo tải lớn hơn traffic mới. Payment flow cần idempotency key và reconciliation cho các request có kết quả chưa rõ trước khi mở lại giao dịch thật.

## Các tình huống đặc biệt

### Dependency ngoài tổ chức không phục hồi đúng hạn

Liên hệ vendor theo escalation matrix, kiểm tra status và support entitlement, xác định phạm vi bị ảnh hưởng. Đánh giá fallback hoặc degraded mode; không tự chuyển sang endpoint thay thế chưa được xác minh bảo mật và dữ liệu. Ghi rõ phần nào nằm ngoài quyền kiểm soát và ai quyết định chấp nhận giới hạn.

### Recovery tool phụ thuộc vào hệ thống bị lỗi

Nếu CI/CD, cluster control plane, secret manager hoặc incident platform nằm trong failure domain bị ảnh hưởng, kế hoạch phải có bootstrap path. Có thể cần artifact đã lưu ngoài cluster, recovery workstation, break-glass identity, static configuration được bảo vệ hoặc quy trình manual đã diễn tập. Những công cụ này cũng cần owner, kiểm soát truy cập và kiểm tra tính toàn vẹn.

### Dependency dùng chung bị quá tải

Khi nhiều service phục hồi đồng thời, database, KMS, DNS, registry hoặc broker có thể trở thành bottleneck. Đặt concurrency limit, ưu tiên capability, reserve capacity và stagger các wave. Không để tất cả consumer replay backlog cùng lúc.

### Vòng phụ thuộc giữa hai service

Xác định chức năng bootstrap tối thiểu của mỗi bên. Có thể khởi động một service ở chế độ read-only hoặc health-only, tạm tắt integration không bắt buộc, dùng endpoint tĩnh hoặc queue trung gian. Ghi điều kiện chuyển từ bootstrap mode sang normal mode và kiểm thử việc đóng fallback.

### Khôi phục một phần region hoặc tenant

Dependency có thể khác theo region/tenant. Ghi mapping theo failure domain, xác định dữ liệu có thể được phục hồi độc lập và tránh mở traffic vào một vùng chưa có key, DNS, network hoặc data replica phù hợp. Đánh giá ảnh hưởng cross-region replication và consistency.

### Dependency có trạng thái không thể đảo ngược

Một thao tác promote database, rotate key, migrate schema hoặc replay message có thể làm thay đổi trạng thái không dễ rollback. Xác định điểm không thể quay lại, snapshot/evidence trước hành động, người phê duyệt và forward recovery plan. Không chỉ dựa vào thứ tự kỹ thuật; cần quyết định theo rủi ro dữ liệu và nghiệp vụ.

## Kiểm thử dependency map và recovery order

Dependency map phải được kiểm chứng bằng test, game day hoặc restore exercise. Một sơ đồ được vẽ từ trí nhớ có thể thiếu đường quản trị, dependency bắc cầu hoặc luồng dữ liệu ít dùng.

### Các loại kiểm thử

- **Architecture walkthrough:** owner của từng dependency xác nhận node, edge, interface và failure domain.
- **Startup/restart test:** xác nhận thứ tự khởi động, readiness và hành vi khi dependency chưa sẵn sàng.
- **Dependency failure test:** ngắt hoặc giả lập dependency trong môi trường an toàn để xác minh degraded mode và alert.
- **Restore exercise:** phục hồi database, object, broker hoặc platform theo runbook và đo thời gian.
- **Failover test:** chuyển primary/secondary, xác minh fencing, replication và consistency.
- **Recovery orchestration test:** chạy các wave theo thứ tự, kiểm tra parallelism, gate và owner.
- **Capacity test:** nhiều dependency phục hồi đồng thời và backlog replay có gây saturation không.
- **Vendor exercise:** xác minh contact, escalation, support response và evidence request.
- **Bootstrap test:** kiểm tra có thể truy cập recovery tool khi control plane hoặc identity chính bị gián đoạn.
- **Business validation:** xác nhận hành trình, invariant, giao dịch và đối soát sau phục hồi.

### Đo thời gian thực tế

Ghi thời điểm bắt đầu, thời điểm mỗi prerequisite đạt, thời điểm restore bắt đầu/kết thúc, thời gian validation, approval wait và traffic ramp-up. So sánh với RTO/RPO và kế hoạch. Nếu một bước mất lâu hơn dự kiến, xác định nguyên nhân: thiếu quyền, thiếu capacity, phụ thuộc vendor, thao tác thủ công, dữ liệu lớn hay kiểm tra không tự động.

### Cập nhật graph sau thay đổi

Thay đổi kiến trúc, region, vendor, identity, data flow, queue, schema hoặc recovery tooling đều có thể làm graph cũ sai. Gắn dependency review vào design review, production change, service onboarding và post-incident action. Mỗi node/edge cần owner hoặc nguồn xác nhận và ngày kiểm tra gần nhất.

## Operational Readiness Review cho recovery order

ORR cần xác minh dịch vụ có thể khôi phục theo thứ tự có cơ sở và có thể thực hiện. Người đánh giá nên hỏi:

1. Business capability nào phải được khôi phục trước và ai xác định ưu tiên?
2. Dependency inventory có bao phủ runtime, data, control plane, recovery-only và external dependency không?
3. Dependency graph có chú giải hướng cạnh, interface, owner và failure domain không?
4. Dependency bắc cầu và shared dependency đã được tính vào closure chưa?
5. Có vòng phụ thuộc hoặc bootstrap dependency không? Đã có recovery path độc lập và diễn tập chưa?
6. Hard/soft dependency được phân loại theo từng capability và degraded mode chưa?
7. RTO/RPO của capability và dependency có nhất quán với critical path không?
8. Các recovery wave có prerequisite, owner, gate, timeout và evidence rõ ràng không?
9. Có xác định bước nào chạy song song và giới hạn concurrency để tránh bottleneck không?
10. Data restore, schema, replication, broker offset, replay và reconciliation có thứ tự an toàn không?
11. Có kiểm soát split-brain, fencing và single-writer khi failover không?
12. Traffic gate có xác minh SLI/SLO, capacity, business flow và data integrity không?
13. Vendor/support và dependency ngoài tổ chức có contact, escalation và fallback không?
14. Recovery tools có hoạt động khi control plane hoặc identity chính gặp sự cố không?
15. Recovery exercise đã đo thời gian thực tế và cập nhật runbook/dependency map chưa?

Bằng chứng có thể gồm dependency inventory, architecture/data flow, graph đã được owner xác nhận, recovery plan, RTO/RPO analysis, restore report, failover exercise, data integrity/reconciliation result, capacity test, vendor exercise, runbook và incident timeline. Bằng chứng phải gắn với phiên bản kiến trúc, môi trường, scope và ngày kiểm tra.

Nếu một dependency quan trọng không có owner, một vòng phụ thuộc chưa có bootstrap path hoặc thứ tự replay dữ liệu chưa được xác minh, đây là khoảng trống readiness. Nhóm cần sửa kế hoạch, diễn tập hoặc giới hạn capability/traffic theo quyết định có thẩm quyền. Không đánh dấu đạt chỉ vì các service đều có thể khởi động riêng lẻ.

## Checklist xác định và kiểm chứng thứ tự khôi phục

- [ ] Đã xác định business capability và user journey cần khôi phục theo thứ tự ưu tiên.
- [ ] Dependency inventory bao gồm runtime, startup, data, control-plane, external và recovery-only dependencies.
- [ ] Mỗi dependency có owner, interface, failure domain, recovery method và contact.
- [ ] Dependency graph có quy ước hướng cạnh và edge label rõ ràng.
- [ ] Dependency bắc cầu và shared dependency được đưa vào dependency closure.
- [ ] Hard/soft dependency được đánh giá theo capability; degraded mode có giới hạn cụ thể.
- [ ] Vòng phụ thuộc được phát hiện và có bootstrap/recovery path đã diễn tập.
- [ ] RTO/RPO được gắn với capability, data store và dependency liên quan.
- [ ] Critical path bao gồm thời gian truy cập, approval, restore, validation và traffic ramp-up.
- [ ] Recovery waves có prerequisite, owner, gate, timeout, evidence và escalation.
- [ ] Các bước có thể chạy song song được xác định; concurrency và shared capacity được kiểm soát.
- [ ] Database, object, broker, schema, offset, replay và reconciliation có thứ tự an toàn.
- [ ] Failover có fencing/single-writer control và kiểm tra consistency.
- [ ] Application/worker chỉ nhận traffic hoặc xử lý message khi dependency/data gate đạt.
- [ ] Traffic ramp-up có SLI/SLO, capacity, business validation và điều kiện dừng.
- [ ] Vendor và control-plane recovery path có contact, quyền và fallback.
- [ ] Recovery exercise đo thời gian thực tế và xác nhận runbook có thể thực hiện.
- [ ] Dependency map được review sau thay đổi kiến trúc, release, incident hoặc vendor.
- [ ] Finding có owner, deadline, residual risk và tiêu chí đóng.

Mục không áp dụng cần ghi lý do. Mục đạt cần có bằng chứng từ owner, test hoặc diễn tập. Một node `healthy` không tự chứng minh toàn bộ capability đã traffic-ready; phải kiểm tra các dependency, data gate và hành trình nghiệp vụ ở phạm vi cần khôi phục.

## Những sai lầm thường gặp

- **Khôi phục theo thứ tự danh sách server:** bỏ qua quan hệ prerequisite và capability. Dùng dependency graph có hướng và recovery wave.
- **Chỉ liệt kê dependency trực tiếp:** bỏ sót identity, KMS, DNS, registry, backup catalog hoặc tool gián tiếp. Tính dependency closure.
- **Không phân biệt startup với runtime dependency:** chờ một hệ thống không cần thiết hoặc khởi động quá sớm. Ghi rõ dependency cần ở giai đoạn nào.
- **Coi mọi dependency đều bắt buộc:** trì hoãn core service dù có thể chạy degraded mode an toàn. Phân loại theo capability và giới hạn fallback.
- **Bỏ qua control-plane/recovery-only dependency:** không thể truy cập hoặc thực hiện restore khi sự cố xảy ra. Diễn tập bootstrap path.
- **Không phát hiện vòng phụ thuộc:** các service chờ nhau và không khởi động được. Xác định bootstrap mode hoặc dependency độc lập.
- **Coi process Running là sẵn sàng:** traffic đi vào khi data, identity hoặc downstream chưa đạt. Dùng readiness gate theo hợp đồng.
- **Khôi phục database mà không đối soát queue:** event có thể trỏ đến dữ liệu không tồn tại hoặc bị xử lý trùng. Đồng bộ recovery point, offset và replay.
- **Bật worker quá sớm:** backlog tạo tải lớn và ghi dữ liệu sai. Giữ consumer pause đến khi schema, idempotency và database đạt.
- **Phục hồi nhiều shared dependency đồng thời không giới hạn:** KMS, registry, database hoặc broker bị quá tải. Đặt concurrency và reserve capacity.
- **Tính RTO chỉ theo thời gian restore:** bỏ qua phát hiện, access, approval, validation và traffic ramp-up. Đo end-to-end theo critical path.
- **Không kiểm soát split-brain:** hai writer cùng hoạt động sau failover. Dùng fencing, lease/quorum và xác minh single-writer.
- **Coi vendor dependency là ngoài phạm vi:** không có contact, entitlement hoặc fallback. Ghi shared responsibility và diễn tập escalation.
- **Không cập nhật graph sau thay đổi:** recovery plan không còn phản ánh production. Gắn review với change và incident.
- **Không có gate hoặc owner cho từng wave:** nhóm không biết khi nào được tiếp tục. Ghi pass criteria, evidence và người quyết định.
- **Mở toàn bộ traffic sau smoke test đơn giản:** lỗi tải, dữ liệu và business flow có thể xuất hiện muộn. Ramp-up và đối soát theo tiêu chí.

Thứ tự khôi phục đáng tin cậy bắt đầu từ capability nghiệp vụ, mở rộng qua dependency closure và kết thúc bằng các gate chứng minh dịch vụ có thể phục vụ an toàn. Khi dependency graph có owner, recovery wave có prerequisite và thời gian đo được, dữ liệu được phục hồi nhất quán, còn traffic chỉ mở khi SLI/SLO và business validation đạt, nhóm có thể khôi phục dịch vụ theo một kế hoạch rõ ràng và bàn giao production với bằng chứng kiểm chứng được.
