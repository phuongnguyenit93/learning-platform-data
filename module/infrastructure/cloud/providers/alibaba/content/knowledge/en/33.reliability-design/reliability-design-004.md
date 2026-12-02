# Active-passive và active-active giữa nhiều region trên Alibaba Cloud

## 1. Bài toán thiết kế độ tin cậy đa region

Một ứng dụng chạy trên **Alibaba Cloud** có thể có nhiều ECS instance, nhiều Pod trong ACK, cân bằng tải và cơ sở dữ liệu High Availability nhưng vẫn chịu ảnh hưởng nghiêm trọng nếu toàn bộ **region** đang phục vụ không còn truy cập được. Tách workload qua hai **zone** trong cùng một region giảm rủi ro của một zone; đó **không** phải thiết kế dự phòng khi lỗi ảnh hưởng cả region.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng từ tài khoản, RAM, VPC, ECS, OSS, RDS đến container, serverless, tích hợp sự kiện, giám sát và kiểm soát chi phí. Chương **Thiết kế độ tin cậy** tập trung vào việc duy trì hoạt động khi một thành phần hoặc miền lỗi mất khả dụng. Bài này phân tích hai mô hình phổ biến:

- **Active-passive:** một region chính phục vụ phần lớn hoặc toàn bộ traffic; region dự phòng được chuẩn bị để tiếp quản khi cần.
- **Active-active:** từ hai region trở lên cùng tiếp nhận traffic sản xuất, thường theo định tuyến địa lý, trọng số hoặc phân vùng nghiệp vụ.

Mục tiêu học tập:

1. Phân biệt multi-zone, multi-region, High Availability và Disaster Recovery.
2. Chọn active-passive hoặc active-active dựa trên **RPO, RTO, SLO, consistency, chi phí và yêu cầu dữ liệu**.
3. Thiết kế đường đi traffic qua DNS/Global Traffic Manager hoặc giải pháp điều phối phù hợp, WAF/CDN và load balancer của từng region.
4. Xây chiến lược RDS, OSS, message/event và session phù hợp với topology.
5. Phòng chống **split-brain**, ghi trùng, xung đột dữ liệu và các tác dụng phụ nghiệp vụ.
6. Viết runbook failover/failback, thiết lập quan sát, diễn tập và đánh giá chi phí thực tế.

Tất cả ví dụ số liệu, ngưỡng, tên miền và cấu hình là **giả định để giảng dạy**, không phải SLA, hạn mức hay giá chính thức của Alibaba Cloud. Khả năng hỗ trợ cross-region replication, health check, traffic steering, các loại database và tính năng mạng thay đổi theo region, edition, phiên bản và gói.

## 2. Các khái niệm nền tảng

### 2.1. Region, zone và miền lỗi

- **Region:** khu vực địa lý triển khai dịch vụ cloud; thường là ranh giới độc lập cho nhiều tài nguyên và API.
- **Zone:** miền triển khai nằm trong một region; nhiều zone giúp tăng khả năng chịu lỗi cục bộ nếu dịch vụ và kiến trúc hỗ trợ.
- **Failure domain:** phạm vi các thành phần có thể cùng hỏng vì một nguyên nhân chung như điện, mạng, control plane, IAM, DNS, khóa mã hóa hoặc một thay đổi cấu hình.
- **Multi-zone High Availability:** dùng các zone khác nhau để giảm ảnh hưởng lỗi zone; không bảo đảm chống lỗi cả region.
- **Multi-region Disaster Recovery:** có kế hoạch khôi phục dịch vụ hoặc chuyển traffic sang region khác khi region chính không thể phục vụ.

Hai region không đồng nghĩa mọi phụ thuộc đều độc lập. Nếu cùng sử dụng một DNS provider, một hệ thống CI/CD, cùng identity trung tâm hoặc một API thanh toán bên ngoài, các thành phần chung đó vẫn có thể là **single point of failure**.

### 2.2. RPO, RTO, SLA và SLO

| Chỉ số | Câu hỏi | Cách đánh giá |
| --- | --- | --- |
| **RPO** — Recovery Point Objective | Chấp nhận mất tối đa bao nhiêu dữ liệu? | Khoảng chênh giữa dữ liệu được ghi bền vững và điểm phục hồi khả dụng |
| **RTO** — Recovery Time Objective | Dịch vụ phải hoạt động lại trong bao lâu? | Thời gian phát hiện, quyết định, chuyển traffic, khôi phục dữ liệu và xác nhận |
| **SLO** — Service Level Objective | Mục tiêu chất lượng phục vụ là gì? | Availability, latency, error rate của hành trình người dùng |
| **SLA** — Service Level Agreement | Cam kết dịch vụ theo hợp đồng là gì? | Điều kiện và phạm vi cam kết được công bố |
| **Error budget** | Được phép vi phạm SLO bao nhiêu? | Phần ngân sách lỗi theo cửa sổ SLO |

Ví dụ nghiệp vụ đặt hàng yêu cầu **RPO tối đa 5 phút** và **RTO tối đa 30 phút** trong một kịch bản region outage. Hai mục tiêu này không tự được thỏa mãn chỉ nhờ nhân bản ứng dụng; phải kiểm tra riêng tốc độ đồng bộ RDS, thời gian traffic switch, tính đúng đắn của payment và các dependency.

### 2.3. Ba topology phổ biến

| Topology | Region phục vụ traffic | Dữ liệu ghi | Ưu điểm chính | Đánh đổi |
| --- | --- | --- | --- | --- |
| Active-passive, cold | A hoạt động, B chỉ có hạ tầng/kế hoạch khôi phục | Chủ yếu ở A | Chi phí standby thấp | RTO có thể dài |
| Active-passive, warm/hot | A hoạt động, B có dịch vụ dự phòng sẵn một phần/toàn bộ | Một writer chính, B nhận đồng bộ | Failover nhanh và dễ giữ single-writer | Tốn tài nguyên dự phòng, cần promote đúng |
| Active-active | A và B cùng phục vụ | Có thể single-writer chung hoặc phân vùng writer/multi-writer có kiểm soát | Phân tán tải và giảm phụ thuộc một điểm vào | Phức tạp consistency, dữ liệu, chi phí và xử lý lỗi |

**Active-active về tầng ứng dụng không bắt buộc active-active về tầng database.** Hai region có thể cùng phục vụ request đọc nhưng mọi request ghi vẫn được chuyển về một writer chính. Ngược lại, hai database nhận ghi đồng thời đòi hỏi mô hình đồng bộ và phân xử xung đột được thiết kế rõ ràng.

## 3. Kiến trúc tham chiếu trên Alibaba Cloud

Giả sử ứng dụng thương mại điện tử có:

- Frontend và API chạy trên **ACK hoặc ECS**; mỗi region có cụm/nhóm máy riêng.
- **ALB/CLB/NLB** hoặc entrypoint được hỗ trợ tại từng region.
- **ApsaraDB RDS MySQL** cho đơn hàng, thanh toán và tồn kho.
- **OSS** cho ảnh sản phẩm và hóa đơn.
- Message queue hoặc dịch vụ sự kiện cho tác vụ bất đồng bộ.
- Lớp DNS/traffic steering, bảo vệ WAF, giám sát và quản lý secret.

Sơ đồ logic:

~~~mermaid
flowchart TB
    U["Web / Mobile / API clients"] --> G["DNS / Global Traffic Steering"]
    G --> W1["WAF / public entry A"]
    G --> W2["WAF / public entry B"]
    subgraph A["Region A"]
        W1 --> LB1["ALB A"]
        LB1 --> APP1["ACK / ECS A"]
        APP1 --> DB1["RDS A"]
        APP1 --> O1["OSS A"]
    end
    subgraph B["Region B"]
        W2 --> LB2["ALB B"]
        LB2 --> APP2["ACK / ECS B"]
        APP2 --> DB2["RDS B"]
        APP2 --> O2["OSS B"]
    end
    DB1 -. "Data sync / DR theo khả năng dịch vụ" .-> DB2
    O1 -. "Cross-region replication nếu cấu hình" .-> O2
    APP1 -.-> M["Health, logs, metrics, tracing"]
    APP2 -.-> M
~~~

Mũi tên giữa hai RDS là **luồng đồng bộ dữ liệu mang tính khái niệm**, không có nghĩa hai RDS tự trở thành multi-master. Các thao tác đồng bộ dữ liệu liên region có thể cần **Data Transmission Service (DTS)**, cơ chế database replication hoặc tính năng DR riêng của sản phẩm; phải xác minh hỗ trợ cho engine, edition, region, topology và đối tượng dữ liệu thực tế.

### 3.1. Tài nguyên cần chuẩn bị riêng theo region

| Tầng | Region A | Region B | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| Network | VPC, vSwitch đa zone, route, NAT/endpoints | VPC và vSwitch độc lập | CIDR không chồng khi cần kết nối, băng thông và đường đi |
| Compute | ECS/ACK, autoscaling, image | ECS/ACK đủ capacity theo DR plan | Quota, instance class, bootstrap time |
| Ingress | ALB/Ingress, TLS, WAF policy | ALB/Ingress, TLS, WAF policy | Health check, host/certificate, origin bảo vệ |
| Database | RDS writer chính hoặc phân vùng ghi | Replica/recovery target hoặc writer của phân vùng B | Replication lag, schema, permission, promote |
| Object | OSS A | OSS B | Replication direction, versioning, object consistency |
| Secrets/keys | RAM, KMS, secret references | Quyền và key khả dụng tại B | Không phụ thuộc key không thể dùng khi A hỏng |
| Observability | Dashboard, alert, tracing, logs | Dashboard, alert, tracing, logs | Nhìn được B khi A mất kết nối |
| Delivery | Artifact digest và manifest | Artifact digest và manifest tương thích | CI/CD và GitOps không chỉ chạy ở A |

Không chỉ sao chép file Terraform rồi kết luận hai region tương đương. Những phần khác nhau về availability, image ID, ECS class, quota, KMS và database engine/edition phải được khai báo rõ.

## 4. Active-passive: một region chính, một region dự phòng

### 4.1. Cơ chế hoạt động

Trong active-passive, **Region A** giữ vai trò active: nhận request, ghi database và phát sinh sự kiện. **Region B** là standby: giữ hạ tầng, bản sao dữ liệu và khả năng tiếp nhận khi A gặp sự cố. Luồng thông thường:

~~~mermaid
flowchart LR
    C["Clients"] --> T["DNS / traffic policy"]
    T --> A["Region A\nActive"]
    A --> D["Writer DB A"]
    D -. "Replication / backups" .-> B["Recovery DB B"]
    B --> S["Region B\nStandby app"]
    T -. "Failover sau kiểm tra" .-> S
~~~

Một **Region B sẵn ứng dụng** chưa đủ để failover: database phải ở mốc dữ liệu chấp nhận được, load balancer phải healthy, DNS có đường chuyển, tài khoản có quota và ứng dụng không tự gọi các dịch vụ chỉ tồn tại ở A.

### 4.2. Cold, warm và hot standby

| Mô hình | Tài nguyên ở B trước sự cố | RTO thường chịu ảnh hưởng bởi | Chi phí |
| --- | --- | --- | --- |
| **Cold standby** | Backup, IaC, artifact và cấu hình tối thiểu | Tạo RDS/ECS/ACK, restore, boot, kiểm tra rồi chuyển traffic | Thấp hơn nhưng phục hồi chậm |
| **Warm standby** | RDS standby/replica phù hợp, compute tối thiểu, ingress sẵn | Promote DB, tăng compute, kiểm thử và traffic switch | Trung bình |
| **Hot standby** | Compute và dữ liệu dự phòng gần như sẵn phục vụ | Quyết định failover, promote/fencing, chuyển traffic | Cao hơn, tiềm năng RTO ngắn |

Không có định nghĩa SLA cố định cho cold/warm/hot trên mọi sản phẩm. Muốn khẳng định RTO 15 phút cần đo thật từng pha; chỉ thấy tài nguyên B đang chạy không chứng minh toàn bộ quy trình nhanh.

### 4.3. Single-writer và phòng chống split-brain

Khi A và B không liên lạc được, B có thể bị nhầm tưởng A đã hỏng. Nếu B được promote thành writer mà A vẫn nhận ghi, hệ thống có **hai nguồn dữ liệu có thể phân kỳ** (*split-brain*). Đây là nguy cơ nghiêm trọng đối với đơn hàng, tồn kho và thanh toán.

Trước khi cho B nhận ghi:

1. Xác nhận điều kiện sự cố bằng nhiều tín hiệu, không dựa vào một ping hoặc một health check.
2. **Fencing** writer A: ngắt đường ghi, vô hiệu quyền, tách traffic hoặc biện pháp được hỗ trợ để đảm bảo A không tiếp tục ghi.
3. Xác định **điểm dữ liệu cuối đã nhân bản** ở B và RPO thực tế.
4. Promote/khôi phục database B theo quy trình được sản phẩm hỗ trợ.
5. Cấp quyền ghi tại B **sau khi** xác nhận A không còn là writer hợp lệ.
6. Chuyển traffic, theo dõi nghiệp vụ và giữ bằng chứng để failback.

Một hệ thống quản lý vai trò writer có thể dùng **epoch/fencing token/lease với cơ chế đồng thuận đáng tin**. Không tự tạo khóa bằng một biến trong bộ nhớ của hai ứng dụng: khi network partition xảy ra, mỗi bên đều có thể tin rằng mình là active.

### 4.4. Active-passive với read replica không đồng nghĩa DR

Read replica có thể giảm tải truy vấn và phục vụ dữ liệu đọc, nhưng:

- Replica cùng region có thể không hữu ích khi cả region bị mất.
- Replica bất đồng bộ có thể trễ, gây RPO lớn hơn dự kiến.
- Replica không nhất thiết tự được promote hoặc tương thích mọi thao tác ghi.
- Hành vi replicate DDL, user/privileges, backup và encryption tùy engine/edition.
- Lỗi logic như DELETE/UPDATE sai có thể được replicate sang standby.

Vì vậy nên có **backup/PITR độc lập** bên cạnh replication, và luôn kiểm tra khả năng promote/restore tại region dự phòng thực tế.

## 5. Active-active: hai region cùng phục vụ traffic

### 5.1. Những cách active-active khác nhau

**Active-active ở tầng compute:** mỗi region có web/API và nhận request. Có thể:

1. **Read locally, write centrally:** truy vấn đọc từ nguồn tại region gần người dùng, mọi ghi đi về writer chính.
2. **Partition ownership:** mỗi tenant hoặc nhóm đơn hàng có writer cố định tại một region; các region khác có thể đọc bản sao hoặc route ghi về owner.
3. **Multi-writer thật:** hai region được phép ghi cùng tập dữ liệu theo cơ chế database/ứng dụng hỗ trợ, có mô hình conflict resolution và consistency cụ thể.

Ba cách trên khác nhau rất lớn về rủi ro. Không gọi hai RDS MySQL độc lập cùng cho ghi vào một schema rồi nhân bản hai chiều là “active-active an toàn” nếu chưa chứng minh xử lý được xung đột, thứ tự giao dịch và bất biến nghiệp vụ.

### 5.2. Ví dụ phân vùng writer theo tenant

Giả sử ứng dụng SaaS có khách hàng thuộc hai phân vùng:

| Tenant | Region xử lý write | Region đọc chính | Đường khi region owner lỗi |
| --- | --- | --- | --- |
| T-001 đến T-500 | A | A | Theo policy failover tenant A → B với fencing và recovery |
| T-501 đến T-900 | B | B | Theo policy failover tenant B → A với fencing và recovery |

Router phải tra **tenant ownership** từ nguồn metadata được kiểm soát. Mỗi thay đổi ownership cần gắn version/epoch; request gửi từ region khác phải chuyển về writer có quyền, không được tự ghi vào replica bất kỳ.

Ưu điểm: giảm tranh chấp ghi trong trường hợp bình thường, cho phép traffic phân phối đa region. Đánh đổi: truy cập cross-tenant, báo cáo tổng hợp, giao dịch liên phân vùng và failover ownership trở nên phức tạp.

### 5.3. Khi nào thực sự cần multi-writer?

Multi-writer phù hợp hơn nếu nghiệp vụ và nền tảng dữ liệu có cơ chế rõ:

- Dữ liệu cho phép **eventual consistency** hoặc có phép gộp mang tính giao hoán/nhất quán đã chứng minh.
- Có định danh sự kiện ổn định, causal ordering/version vector hoặc phương án giải xung đột phù hợp.
- Conflict có thể kiểm tra và giải quyết theo quy tắc nghiệp vụ, không tùy tiện “last write wins”.
- Có kiểm tra giới hạn trễ và cách hoạt động khi network partition.
- Database hoặc ứng dụng có hỗ trợ topology multi-region nhiều writer **đã được nhà cung cấp công bố và kiểm thử**.

Ngược lại, với **số dư tiền, tồn kho duy nhất, hạn mức tín dụng hoặc quyền sở hữu tài nguyên**, hai writer độc lập không có cơ chế phân quyền/đồng thuận sẽ dễ vi phạm bất biến. Thường nên dùng single-writer cho đối tượng hoặc partition owner và thực hiện saga/outbox cho quy trình xuyên dịch vụ.

### 5.4. CAP và những lựa chọn khi mạng bị chia cắt

Khi có network partition, hệ thống dữ liệu phân tán phải có chính sách rõ giữa **giữ consistency chặt** và **tiếp tục chấp nhận ghi**. Không thể yêu cầu “mọi region luôn ghi được và luôn đọc dữ liệu mới nhất như một database duy nhất” mà không chịu đánh đổi về latency, availability hoặc loại giao dịch.

Ví dụ:

- Giỏ hàng có thể cho phép sửa cục bộ và gộp sau với rule nghiệp vụ; cần chấp nhận một số xung đột.
- Dữ liệu giá sản phẩm có thể dùng phiên bản và mô hình owner để phát hành nhất quán.
- Thanh toán và tồn kho thường cần một ranh giới ghi rõ ràng; khi không xác định writer hợp lệ, **từ chối ghi hoặc xử lý hàng đợi** có thể an toàn hơn chấp nhận mất tính đúng đắn.

### 5.5. Active-active không tự giảm mọi độ trễ

App server gần client có thể giảm thời gian mạng ở chặng đầu, nhưng nếu **mọi ghi vẫn tới RDS ở region A**, request từ B sẽ có round-trip liên region. Các dependency có thể gây tăng p95:

- Authentication hoặc session lưu tập trung.
- Database/Redis nằm ở region xa.
- Dịch vụ thanh toán, queue, KMS hoặc OSS chỉ có ở một region.
- Network cross-region có độ trễ, jitter và giới hạn băng thông.

Do đó phải đo **end-to-end latency**, không chỉ RTT client tới ALB gần nhất.

## 6. Dữ liệu đa region: thách thức lớn nhất

### 6.1. Replication đồng bộ và bất đồng bộ

| Cơ chế | Đặc tính | Tác động RPO/latency |
| --- | --- | --- |
| Synchronous/strongly coordinated write | Chờ xác nhận từ những thành phần cần thiết trước khi coi ghi thành công | Có thể giảm nguy cơ mất dữ liệu nhưng tăng latency và phụ thuộc link |
| Asynchronous replication | Writer phản hồi rồi mới truyền sang B | Độ trễ thấp hơn ở writer; có thể mất phần dữ liệu chưa replicate khi failover |
| Backup + PITR | Dùng bản sao và transaction logs để dựng lại điểm phục hồi | RPO/RTO tùy lịch, log retention và tốc độ restore |
| Eventual consistency + reconciliation | Các bên có thể lệch tạm thời rồi hội tụ | Phải thiết kế conflict/idempotency theo nghiệp vụ |

Không đánh đồng “lag bình thường dưới 2 giây” với **RPO cam kết 2 giây**. Khi mất kết nối, replication lag có thể tăng rất mạnh; cần xem **mốc commit đã tới standby**, chất lượng dữ liệu và khả năng promote.

### 6.2. RDS và Data Transmission Service (DTS)

Với **ApsaraDB RDS**, tổ chức có thể khảo sát các khả năng backup, cross-region backup/replication và đồng bộ/migration dữ liệu bằng **Data Transmission Service (DTS)** hoặc công cụ database tương thích. Việc lựa chọn phải xác minh:

1. Nguồn/đích: engine, version, edition, instance class và region được hỗ trợ.
2. Hình thức **data migration**, **data synchronization** hoặc **change tracking** đang dùng.
3. Điều kiện full load ban đầu, checkpoint, DDL/schema changes và quyền đọc log.
4. Replication latency, error handling, khả năng resume, data validation.
5. Cơ chế cắt chuyển writer và điều kiện đồng bộ chiều ngược khi failback.
6. Cách kiểm soát dữ liệu nhạy cảm, mã hóa truyền, firewall/RAM và phí truyền dữ liệu.

**DTS không mặc định cung cấp distributed transactions hay multi-master conflict resolution.** Đồng bộ hai hướng phải được thiết kế rõ quy tắc ghi, đối tượng dữ liệu và xử lý xung đột; nếu không, nên giới hạn một writer cho từng tập dữ liệu.

### 6.3. Đánh giá độ trễ dữ liệu

Giả sử:

~~~text
latest_committed_in_A = 10:05:40 UTC
latest_confirmed_in_B = 10:05:34 UTC
observed_replication_lag = 6 seconds
~~~

Đây chỉ là phép đo tại một thời điểm. Nếu A biến mất lúc 10:05:42, phần dữ liệu ghi trong khoảng B chưa nhận có thể cần khôi phục riêng từ nguồn khác hoặc chấp nhận mất theo policy. Để đánh giá RPO thực, cần so **commit/sequence/checkpoint** đã được áp dụng an toàn ở B, không chỉ so đồng hồ giữa hai máy.

Nếu hệ thống có nhiều bảng, transaction hoặc dịch vụ, một con số lag trung bình chưa bảo đảm **điểm cắt nhất quán** cho toàn bộ nghiệp vụ.

### 6.4. Database transaction và tác dụng phụ bên ngoài

Một đơn hàng có thể ghi trong RDS, phát message, gọi thanh toán và upload hóa đơn OSS. Các bước này thường không nằm trong một ACID transaction chung.

Để giảm rủi ro khi failover:

- Ghi trạng thái đơn và **transactional outbox** trong cùng transaction database khi phù hợp.
- Event có **event_id/idempotency_key** ổn định; consumer xử lý lại an toàn.
- Payment/fulfillment sử dụng khóa giao dịch đáng tin, đối soát với provider trước khi retry.
- Có nguồn sự thật cho từng sự kiện và mốc phục hồi; không tự coi queue đã phát là database đã commit.
- Thiết kế business reconciliation cho dữ liệu ở B chưa nhận đủ khi A hỏng.

Ngay cả khi hai RDS có cùng dữ liệu đến một thời điểm, hệ thống thanh toán ngoài cloud có thể đã thu tiền **sau** thời điểm đó. Sau failover không được phát lệnh thu tiền lại chỉ dựa trên trạng thái đơn cũ.

### 6.5. OSS cross-region replication (CRR)

**OSS Cross-Region Replication** có thể sao chép các đối tượng theo cấu hình và phạm vi dịch vụ hỗ trợ, giúp dữ liệu object sẵn tại region dự phòng. Khi thiết kế cần xác minh:

- Bucket nguồn/đích, account, region và chính sách quyền.
- Hình thức replication, trạng thái job, đối tượng được sao chép, metadata/ACL/phiên bản và các giới hạn cụ thể.
- Độ trễ đồng bộ và cơ chế khôi phục khi object chưa tới đích.
- Versioning, lifecycle, delete marker/operation, retention và các quy định dữ liệu.
- Khóa mã hóa/KMS ở region đích và quyền sử dụng khi region nguồn gặp sự cố.

**CRR thường không tạo một transaction nguyên tử giữa RDS và OSS**. Ví dụ DB B đã tham chiếu một hóa đơn nhưng object tương ứng chưa được sao chép; ứng dụng cần dùng trạng thái tài liệu, retry hoặc tạo lại an toàn. Không dùng sự tồn tại của một bucket B để chứng minh mọi object đã được đồng bộ.

### 6.6. Cache, session, queue và secret

| Thành phần | Khuyến nghị |
| --- | --- |
| Session | Ưu tiên token/identity phù hợp hoặc session store có kế hoạch cross-region; tránh giữ phiên chỉ trong memory Pod |
| Redis/cache | Xem cache là dữ liệu có thể tái tạo khi phù hợp, đặt TTL và chống cache stampede khi switch |
| Queue/event | Xác định retention, replay, checkpoint, deduplication; không giả định queue cùng bản sao ở B |
| Search index | Có cơ chế rebuild từ nguồn dữ liệu và xác minh độ trễ |
| Secrets/KMS | Đảm bảo key, chứng chỉ và quyền sử dụng có sẵn ở B; không phụ thuộc duy nhất key unavailable khi A hỏng |
| Feature flags/config | Trạng thái phù hợp ở hai region, tránh một region bật tính năng chưa tương thích schema |

## 7. Định tuyến traffic và health checks

### 7.1. DNS/GTM và chuyển vùng

Alibaba Cloud có các giải pháp quản lý DNS và **Global Traffic Manager (GTM)** hoặc chức năng điều phối tương đương theo sản phẩm/gói. Chúng có thể giúp giám sát endpoint và trả lời DNS/điều phối traffic theo policy, nhưng **không nên coi DNS failover là chuyển traffic tức thì hoặc tuyệt đối**.

DNS resolver/client có thể cache câu trả lời dù TTL đã thấp; kết nối keep-alive/WebSocket hiện hữu không tự chuyển tới endpoint mới. Một số resolver còn có hành vi cache riêng. Vì vậy:

1. Chọn traffic policy phù hợp: primary/backup, weighted hoặc regional/latency-aware khi được hỗ trợ.
2. Health check từ nhiều vị trí và theo đúng **hành vi ứng dụng**, không chỉ TCP connect.
3. Đặt TTL theo yêu cầu và quan sát độ trễ thực tế, không hứa “mọi client đổi sau TTL”.
4. Cân nhắc client retries, connection draining, session affinity và việc một phần traffic vẫn vào A sau failover.
5. Thiết kế endpoint ở B nhận đúng domain, TLS, WAF và headers.
6. Giữ cách **manual override** có quyền khi automatic decision bị sai.

### 7.2. Health check theo nhiều tầng

| Tầng | Kiểm tra | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| Network | TCP/TLS handshake đến entrypoint | Phát hiện mất kết nối cơ bản | Backend có thể vẫn lỗi |
| HTTP liveness | Endpoint trả 200 và process sống | Nhanh, ít phụ thuộc | Không chứng minh luồng đơn hàng hoạt động |
| Readiness | Ứng dụng có thể nhận traffic theo policy | Giúp LB chọn backend | Nếu phụ thuộc DB quá chặt có thể làm tất cả Pod NotReady |
| Synthetic transaction | Đăng nhập test, đọc sản phẩm, tạo đơn giả lập trong môi trường kiểm soát | Phát hiện lỗi nghiệp vụ | Tốn tài nguyên, cần tránh side effect thật |
| Data readiness | Writer/quyền và mức lag đạt điều kiện | Giảm switch sang dữ liệu sai | Cần kiểm tra checkpoint/consistency |

**Không chỉ dựa vào GET /health trả 200 để promote B thành writer.** Một health check “OK” của web server không đảm bảo RDS B đã sẵn ghi, có đủ dữ liệu hoặc payment integration hoạt động.

### 7.3. Phòng chống flapping

Nếu chuyển A/B liên tục mỗi khi một request health check lỗi, hệ thống dễ bị **flapping** và gây gián đoạn nhiều hơn bản thân sự cố. Thiết kế:

- Số lần lỗi liên tiếp và khoảng xác nhận hợp lý.
- Hysteresis/cooldown trước khi chuyển trạng thái tiếp theo.
- Điều kiện **failover** khác điều kiện **failback**.
- Xác minh từ nhiều nguồn để giảm false alarm.
- Có owner quyết định trong trường hợp replication lag hoặc dữ liệu không an toàn.

**Auto failover của traffic không tự động an toàn cho database write promotion.** Nếu không có fencing và cơ chế xác định writer, nên dùng quy trình promote có kiểm soát.

## 8. RPO và RTO thực tế: tính toán và trade-off

### 8.1. Công thức phân rã RTO

~~~text
RTO quan sát =
    detect_time
  + triage_and_decision_time
  + data_promotion_or_restore_time
  + traffic_switch_time
  + business_validation_time
~~~

Ví dụ **giả định** active-passive warm standby:

| Bước | Phút |
| --- | ---: |
| Phát hiện và xác minh lỗi region | 3 |
| Quyết định + fencing writer A | 4 |
| Xác minh log và promote RDS B | 6 |
| Cập nhật traffic + chờ client chuyển | 5 |
| Kiểm tra đặt hàng, thanh toán thử, latency | 7 |
| **Tổng RTO đo theo kịch bản** | **25** |

Nếu mục tiêu **RTO ≤ 30 phút**, kịch bản này đạt trên giấy. Nhưng chỉ khi chạy drill thực tế trong điều kiện tương đương mới có thể xác nhận; từng thành phần có thể chậm hơn, đặc biệt chuyển kết nối và xác minh dữ liệu.

### 8.2. Đo RPO theo dữ liệu thực

RPO chỉ có ý nghĩa khi gắn với **committed business transactions**:

~~~text
last_durable_commit_before_failure = sequence 10520
last_applied_commit_in_recovery_B   = sequence 10512
missing_transactions_to_reconcile  = 8
~~~

Chênh 8 transaction không tự quy đổi thành 8 giây. Cần đối chiếu commit timestamp/sequence và kiểm tra liệu các transaction chưa tới B có thể phục hồi từ logs/event/provider bên ngoài hay không.

Đối với nhiều dịch vụ, có thể có **RPO riêng cho đơn hàng, payment, hóa đơn OSS và messaging**. RPO của nghiệp vụ phụ thuộc khả năng đồng bộ và tái dựng xuyên các thành phần, không chỉ một con số RDS replication lag.

### 8.3. Trade-off trong thiết kế

| Quyết định | Tác động tích cực | Chi phí/rủi ro |
| --- | --- | --- |
| Hot standby thay cold | RTO thấp hơn | Hạ tầng B hoạt động thường xuyên |
| Đồng bộ dữ liệu dày hơn | RPO tiềm năng tốt hơn | Network/IO/chi phí, vẫn có lag khi outage |
| Active-active compute | Tận dụng cả hai region, latency đọc gần client | Quản lý session, dữ liệu và policy khó hơn |
| Multi-writer | Giảm độ trễ ghi trong một số bài toán | Consistency, conflict, fencing phức tạp |
| Multi-zone trong mỗi region | Giảm rủi ro lỗi zone | Thêm chi phí trong từng region |
| Canary/traffic shifting | Giảm rủi ro chuyển traffic lớn | Cần health và chỉ số có phân giải tốt |

Không tối ưu availability bằng cách bỏ qua tính đúng đắn tài chính hoặc quy định dữ liệu. Hệ thống có thể trả HTTP 200 liên tục nhưng ghi trùng đơn và mất tiền; đó không phải độ tin cậy nghiệp vụ.

## 9. Runbook active-passive failover

### 9.1. Trước sự cố

- Có lịch backup, PITR và replication; đã đo lag/độ đầy đủ dữ liệu.
- Region B có network, image, certificate, quyền và quota đã kiểm tra.
- Có người chịu trách nhiệm **điều phối writer**, điều phối traffic, database và nghiệp vụ.
- Có thủ tục giảm tác dụng phụ: tạm dừng worker, queue, scheduled jobs, webhook outbound.
- Có đường liên lạc độc lập với region A và hệ thống log/monitoring dùng được khi A hỏng.
- Có checklist rollback/failback, số liên hệ và tiêu chí dừng.

### 9.2. Các bước chuyển vùng

1. **Declare incident:** xác nhận ảnh hưởng người dùng, phạm vi A, thời điểm và mức ưu tiên.
2. **Freeze thay đổi:** dừng deploy hoặc batch job nguy hiểm; thông báo trạng thái cho các nhóm.
3. **Chặn split-brain:** xác minh writer A không còn ghi; thực hiện fencing/disable write theo cơ chế được phê duyệt.
4. **Xác định recovery point:** ghi last applied transaction/checkpoint ở B và estimated RPO.
5. **Promote hoặc restore DB B:** theo phương án RDS/replication đã diễn tập, xác minh connection, quyền và schema.
6. **Khởi động workload B:** scale node/Pod đủ năng lực, chờ readiness, kiểm tra secret và dependencies.
7. **Xác thực nghiệp vụ:** chạy smoke tests được phép, các bất biến đơn hàng/thanh toán/outbox, không kích hoạt giao dịch tiền thật ngoài ý muốn.
8. **Chuyển traffic:** cập nhật policy điều phối DNS/GTM hoặc entrypoint thích hợp; theo dõi tỷ lệ traffic và kết nối cũ.
9. **Giám sát:** theo dõi error rate, latency, data lag, queue backlog, DB connections và các giao dịch chưa đối soát.
10. **Ghi nhận sự kiện:** lưu timeline, quyết định promote, mức dữ liệu có thể mất và owner xử lý reconciliation.

Không được ép chuyển vùng chỉ vì health check thất bại nếu B chưa có writer/data đáng tin; với nghiệp vụ nhạy cảm có thể chọn **tạm thời chỉ đọc** hoặc tạm dừng đặt hàng để giữ tính đúng đắn.

### 9.3. Mô hình trạng thái vận hành

~~~mermaid
stateDiagram-v2
    [*] --> NormalA
    NormalA: A writer / B standby
    Suspected: Lỗi A cần xác minh
    Fenced: A bị chặn ghi
    ActiveB: B writer / traffic B
    Reconcile: Đối soát dữ liệu và side effects
    RestoreA: Rebuild A từ nguồn B đã xác nhận
    NormalA --> Suspected: Health + SLO lỗi
    Suspected --> NormalA: False alarm
    Suspected --> Fenced: Declare failover
    Fenced --> ActiveB: Promote B, verify
    ActiveB --> Reconcile: Restore service
    Reconcile --> RestoreA: Chọn failback
    RestoreA --> NormalA: Controlled return if approved
~~~

Sơ đồ đơn giản hóa; thực tế sau failover có thể duy trì B là primary lâu dài, không bắt buộc phải chuyển về A.

### 9.4. Failback: không chỉ đổi DNS ngược

Khi A trở lại, dữ liệu A có thể **cũ hơn** B hoặc chứa transaction chưa có ở B trước sự cố. Quy trình failback:

1. Giữ **B làm writer** trong khi xác minh tình trạng A; không tự bật lại A như writer.
2. Xác định những transaction có ở A mà B chưa có và đưa vào kế hoạch đối soát theo nghiệp vụ.
3. Dựng lại database A từ dữ liệu chính thức của B hoặc cơ chế reverse sync được hỗ trợ.
4. Kiểm tra schema, dữ liệu, replication/checkpoint, quyền và ứng dụng ở A.
5. Chỉ khi đủ điều kiện, lập kế hoạch fencing B, promote A và chuyển traffic có kiểm soát.
6. Tiếp tục theo dõi, không bật auto-switch liên tục khi vừa failover xong.

Một số hệ thống gọi failback là **planned switchover**. Hãy tách thủ tục **unplanned failover** (một bên mất liên lạc) và **planned switchover** (cả hai bên hợp tác được).

## 10. Active-active: quản lý sự cố và business consistency

### 10.1. Mất một region khi cả hai đang phục vụ

Ví dụ traffic bình thường được phân chia A 60%, B 40%. Nếu A mất khả dụng, B phải chịu phần traffic còn lại; region B có thể thiếu capacity nếu chỉ được provision cho mức 40%.

Để thiết kế khả năng chịu lỗi:

- Benchmark B tại **100% traffic cần thiết**, kể cả dependency DB và queue.
- Dự trữ capacity, autoscaling headroom, quota ECS/vCPU, IP/vSwitch và băng thông.
- Kiểm tra gateway/LB/WAF rule và DNS có thể tiếp nhận lượng traffic mới.
- Xác định chế độ **degrade** khi không thể phục vụ toàn bộ: tắt tác vụ không thiết yếu, chuyển sang read-only, giảm mức cá nhân hóa hoặc dùng queue.
- Phân biệt traffic failover tự động với việc **chuyển quyền ghi** dữ liệu.

### 10.2. Chống ghi trùng và xung đột

Ví dụ người dùng gửi **POST /orders** ở A, client timeout rồi retry ở B. Nếu cả hai cùng chấp nhận request, có thể tạo hai đơn hoặc hai lần thu tiền.

Cần phối hợp:

1. **Idempotency key** ổn định từ client hoặc cấp ở gateway, xác thực scope người dùng/operation.
2. **Unique constraint/business key** tại writer được công nhận.
3. Chỉ một vùng hoặc một phân vùng dữ liệu có quyền ghi đối tượng đó tại một thời điểm.
4. Outbox/event ID để replay an toàn và deduplication phía consumer.
5. Reconciliation với payment provider, không chỉ dựa vào trạng thái database được replicate.

Một tình huống xung đột khác là tồn kho 1 sản phẩm nhưng A và B cùng bán cho hai người dùng từ các bản sao đọc cũ. Nếu nghiệp vụ yêu cầu không oversell, phải dùng **reservation/quyền sở hữu tồn kho** hoặc giao dịch có ranh giới ghi chặt, thay vì hai region tự trừ tồn kho dựa vào số liệu eventual consistency.

### 10.3. Khi partition xảy ra

Đặt chính sách rõ cho từng operation:

| Nghiệp vụ | Khi không xác định writer hợp lệ | Ưu tiên |
| --- | --- | --- |
| Xem danh mục | Có thể dùng dữ liệu cache trong giới hạn độ cũ cho phép | Availability |
| Tìm kiếm sản phẩm | Có thể degrade/tạm thiếu kết quả mới | Availability và latency |
| Đặt hàng | Route đến partition owner, hoặc từ chối/queue nếu owner không xác định | Không tạo đơn trùng |
| Trừ tồn kho | Chỉ writer có quyền thực hiện | Consistency |
| Thu tiền | Không charge lại nếu chưa xác minh trạng thái provider | Financial correctness |
| Xem hóa đơn | Có thể hiển thị trạng thái đang đồng bộ | Eventual consistency có kiểm soát |

Không có một chính sách “mọi API luôn 200” phù hợp cho toàn bộ ứng dụng.

## 11. Thiết kế quan sát đa region

### 11.1. Golden signals theo region và hành trình người dùng

| Tín hiệu | Thu thập | Tại sao quan trọng |
| --- | --- | --- |
| Availability | Synthetic checks từ nhiều vị trí, success rate tại edge | Tránh chỉ nhìn health trong region đã hỏng |
| Latency | p50/p95/p99 theo region, client và route | Phát hiện cross-region dependency gây chậm |
| Errors | 5xx, timeout, retry, payment failures | Nhìn tác động thực tế |
| Saturation | CPU/memory, Pod Pending, queue depth, DB pool | B có đủ capacity khi A hỏng? |
| Replication lag | Commit/checkpoint lag, backlog, sync errors | Theo dõi RPO tiềm năng |
| Traffic distribution | Request share A/B, DNS/edge decisions | Xác nhận traffic steering hiệu quả |
| Data correctness | Duplicate payment/order, reconciliation backlog | Phát hiện lỗi nghiệp vụ sau failover |

Trên Alibaba Cloud có thể kết hợp **CloudMonitor**, **Simple Log Service (SLS)**, **Managed Service for Prometheus**, **ARMS**, RDS/DTS metrics và log/health của dịch vụ liên quan, tùy tài khoản đã triển khai. Không mặc định mọi metric đều xuất hiện tự động: phải cấu hình instrumentation, quyền và hệ thống quan sát xuyên region.

### 11.2. Cảnh báo có phân cấp

Ví dụ **ngưỡng giảng dạy**, không phải khuyến nghị cố định:

| Alert | Điều kiện khái niệm | Hành động |
| --- | --- | --- |
| Region A synthetic failures | Lỗi liên tục từ nhiều probe độc lập | Kích hoạt xác minh sự cố, chưa auto promote DB |
| Replication lag vượt RPO budget | Lag hoặc dữ liệu chưa áp dụng tăng trong nhiều phút | Tăng mức theo dõi, xem điều kiện DR |
| Standby B unavailable | Health fail, thiếu quota hoặc DB B không sẵn | Block failover tự động nếu không an toàn |
| Traffic skew sau switch | B chưa nhận tỷ trọng dự kiến | Kiểm tra DNS, cache, CDN, kết nối client |
| B saturation | CPU/memory/DB pool vượt ngưỡng | Giảm tải, scale theo kế hoạch |
| Data divergence | Ledger, outbox, object mismatch | Dừng tác vụ rủi ro và chạy reconciliation |
| Failback drift | A/B schema/checkpoint khác | Không chuyển writer ngược |

Nếu mọi alert và log đều lưu trong region A, khi A hỏng đội vận hành có thể **mất khả năng quan sát chính lúc cần nhất**. Chọn cách truy cập dữ liệu quan sát có phạm vi lỗi phù hợp, song vẫn tuân thủ phân quyền và quy định lưu trữ dữ liệu.

### 11.3. Health nên tách liveness và business readiness

Trong ACK, readiness kiểm tra Pod có sẵn phục vụ hay không; liveness kiểm tra nên khởi động lại process hay không. **Không tạo liveness phụ thuộc tất cả các dịch vụ ngoài**, vì khi DB tạm chậm có thể dẫn tới restart loop hàng loạt.

Kiểm tra cấp region nên bao gồm một **synthetic user journey** được phép và không tạo dữ liệu thanh toán thật. Việc đánh giá dữ liệu standby có sẵn sàng cho write promotion cần cơ chế riêng; không thay bằng HTTP health của Pod.

## 12. Bảo mật, tuân thủ và mạng liên region

### 12.1. Tách identity và quyền

- Dùng **RAM roles/policies** theo account, region, workload và trách nhiệm; không chia sẻ AccessKey dài hạn trong manifest.
- Định nghĩa riêng người được phép cập nhật GTM/traffic policy, promote DB, xóa backup và sửa DNS.
- Sử dụng **KMS/secrets** tương thích ở từng region; kiểm tra key rotation, policy và khả năng truy cập khi A không có sẵn.
- Bảo vệ artifact, container registry, Terraform state và GitOps repo để có thể triển khai/khôi phục B từ nguồn đáng tin.
- Audit mọi thao tác chuyển quyền writer và traffic, lưu request ID, thời điểm UTC, người phê duyệt.

### 12.2. Kết nối VPC và sao chép dữ liệu

Luồng đồng bộ RDS hoặc service-to-service có thể sử dụng khả năng mạng riêng của Alibaba Cloud, chẳng hạn các hình thức kết nối VPC/cross-region được dịch vụ hỗ trợ và **Cloud Enterprise Network (CEN)** khi phù hợp kiến trúc. Không có nghĩa chỉ tạo hai VPC thì tự thông mạng:

1. Thiết kế CIDR không chồng lấn nếu có routing trực tiếp.
2. Kiểm tra route, security group, network ACL, firewall và DNS resolution.
3. Xác định băng thông, độ trễ, phí truyền cross-region và chính sách mã hóa.
4. Kiểm tra sao chép khi link chậm/ngắt, khả năng resume và log.
5. Đảm bảo traffic replication không mở database public ra Internet ngoài chủ đích.

### 12.3. Dữ liệu và chủ quyền region

Một số dữ liệu chịu yêu cầu lưu trữ hoặc xử lý ở vị trí địa lý cụ thể. Không tự nhân bản toàn bộ dữ liệu cá nhân, sổ cái, log hoặc backup sang bất kỳ region nào nếu chưa xác minh yêu cầu **data residency, bảo mật, hợp đồng và pháp lý**.

Active-active với users toàn cầu thường phải phân vùng dữ liệu hoặc có chính sách chuyển dữ liệu phù hợp, chứ không đơn thuần bật replication hai chiều.

## 13. Chi phí của multi-region

Chi phí không chỉ là “gấp đôi ECS”. Tổng chi phí có thể gồm:

| Thành phần | Active-passive | Active-active |
| --- | --- | --- |
| ECS/ACK | B tùy cold/warm/hot, có thể chạy ít | Hai region luôn phục vụ và phải có capacity khi lỗi |
| RDS/DB | Backup, standby và đồng bộ | Writer/replica hoặc phân vùng dữ liệu phức tạp |
| OSS | Backup/CRR, storage tại B | Object replica hoặc phân vùng nội dung |
| Network | Cross-region sync và traffic failover | Thường xuyên cross-region calls/replication |
| Traffic steering | DNS/GTM và health checks | DNS/GTM weighted/geo, failover, health |
| Quan sát | Dashboard DR và drill | Dashboard nhiều region, quan sát consistency |
| Security | IAM/KMS/backup ở B | Quản lý policy, key và bí mật ở cả hai |
| Vận hành | Failover/failback drill | Conflict resolution, deployment và incident triage phức tạp hơn |

Một công thức dự toán khái quát:

~~~text
Monthly_DR_Cost =
    compute_and_cluster_A
  + compute_and_cluster_B
  + database_and_backup_A_B
  + object_replication_and_storage
  + cross_region_network_traffic
  + global_traffic_and_security
  + observability_and_dr_drills
  + engineering_operations
~~~

Không đưa giá tiền vào bài vì pricing theo edition, region, lưu lượng và kỳ tính phí thay đổi. Đối chiếu **Alibaba Cloud Pricing Calculator**, hợp đồng và bill thực tế; đặc biệt kiểm tra egress/cross-region traffic, chi phí replication, dự phòng capacity và việc tạm tăng tải trong drill.

### 13.1. Hiệu quả đầu tư theo yêu cầu nghiệp vụ

Nếu hệ thống chấp nhận ngưng 4 giờ và mất tối đa 1 giờ dữ liệu, cold/warm standby có thể hợp lý hơn active-active. Nếu cần RTO rất thấp và người dùng phân tán, active-active compute có thể đáng giá; tuy nhiên giao dịch tài chính vẫn nên có chiến lược writer/consistency riêng.

Đừng chọn active-active chỉ vì thuật ngữ nghe “cao cấp”: mô hình không được vận hành/diễn tập tốt có thể kém tin cậy hơn active-passive đơn giản nhưng kiểm soát chặt.

## 14. Infrastructure as Code và đồng nhất triển khai

### 14.1. Dùng hai provider aliases

Terraform có thể khai báo nhiều cấu hình **Alibaba Cloud provider** khi triển khai các tài nguyên thuộc nhiều region. Ví dụ khái niệm sau chỉ thể hiện cách truyền provider vào child modules; **không tự tạo hệ thống DR hoàn chỉnh**:

~~~hcl
terraform {
  required_providers {
    alicloud = {
      source  = "aliyun/alicloud"
      version = "~> 2.3"
    }
  }
}

provider "alicloud" {
  alias  = "region_a"
  region = "cn-hangzhou"
}

provider "alicloud" {
  alias  = "region_b"
  region = "cn-shanghai"
}

module "stack_a" {
  source = "../../modules/regional-stack"
  providers = {
    alicloud = alicloud.region_a
  }
  environment = "production"
  region_role = "primary"
}

module "stack_b" {
  source = "../../modules/regional-stack"
  providers = {
    alicloud = alicloud.region_b
  }
  environment = "production"
  region_role = "standby"
}
~~~

Ví dụ chỉ hợp lệ khi **modules/regional-stack** được đội dự án xây dựng với inputs tương ứng và không có ràng buộc provider alias trái thiết kế. Trước khi áp dụng phải xác minh instance types, zone, image IDs, KMS, quotas và state; không coi hai region sẽ dùng cùng ID hoặc cùng mức năng lực.

### 14.2. Hạ tầng giống nhau, dữ liệu không thể “terraform apply” ra được

IaC tái tạo network, compute và cấu hình, nhưng **dữ liệu giao dịch, log, replication checkpoint và external side effects** cần quy trình data recovery riêng. Sử dụng GitOps cho ACK để giữ application versions/manifest tương thích ở cả hai region; kiểm soát image digest, DB schema migrations và feature flags.

Một rollout an toàn nên:

1. Kiểm tra backward/forward compatibility của schema trước khi triển khai khác region.
2. Triển khai canary với health và business SLO.
3. Không thay đổi cả hai region đồng thời nếu cần giữ vùng ổn định để rollback.
4. Bảo đảm standby có thể chạy cùng schema hoặc có runbook nâng cấp riêng.
5. Lưu release version/digest và trạng thái đồng bộ để phục vụ recovery.

## 15. Bài thực hành: so sánh active-passive và active-active

### 15.1. Đề bài

Một cửa hàng online trên Alibaba Cloud có:

- Website + API Spring Boot trong ACK tại **Region A**.
- RDS MySQL giữ đơn hàng, OSS giữ hóa đơn/ảnh, message queue xử lý shipping.
- Lưu lượng bình thường: **600 request/giây**, peak có thể **1.200 request/giây**.
- Mục tiêu minh họa: **availability 99,9% theo tháng**, **RPO ≤ 5 phút**, **RTO ≤ 30 phút** cho mất region.
- Yêu cầu không thu tiền hai lần và không phát hai shipment cho cùng đơn.

Nhiệm vụ: đề xuất một topology active-passive và một topology active-active, so sánh mức đạt mục tiêu, rủi ro consistency và chi phí.

### 15.2. Phương án A — Active-passive warm standby

Thiết kế:

1. Region A có ACK/ALB, RDS writer, OSS, queue và WAF đã cấu hình.
2. Region B có ACK/ALB sẵn phiên bản ứng dụng, compute tối thiểu, database recovery target và OSS backup/replica theo tính năng hỗ trợ.
3. RDS A → B đồng bộ dữ liệu bất đồng bộ có giám sát lag, kết hợp backup/PITR.
4. Traffic policy ưu tiên A; B chỉ nhận traffic khi đã kiểm tra data readiness, promote DB và được phê duyệt.
5. Sau failover, outbox và payment reconciliation chạy trước khi mở các tác vụ có side effects.

**Câu hỏi:** nếu quan sát replication lag 2 phút trước sự cố, dữ liệu thanh toán có thể bị mất bao nhiêu? Trả lời: không thể suy ra chắc chắn chỉ từ một mẫu lag; phải biết checkpoint cuối B nhận và lịch sử payment/provider. Yêu cầu RPO ≤ 5 phút cần được kiểm tra trên dữ liệu thực, đặc biệt khi link đã mất trước khi A hỏng.

### 15.3. Phương án B — Active-active compute, single-writer theo đơn hàng

Thiết kế:

1. A và B đều có ACK/ALB, nhận traffic (ví dụ 60/40 khi bình thường).
2. Các API đọc có thể phục vụ từ data cache/read replica có quy định độ cũ; mọi ghi đơn hàng đi tới **writer được chỉ định**.
3. Có thể dùng phân vùng tenant để giảm request ghi xuyên region, nhưng cần registry ownership và fencing.
4. OSS có chính sách định tuyến object, replication hoặc tái tạo; session không phụ thuộc một region.
5. Khi A hỏng, B nhận 100% traffic sau kiểm tra capacity, nhưng chuyển quyền ghi cần xử lý data consistency giống active-passive.

**Câu hỏi:** tăng ứng dụng B lên đủ 1.200 RPS có bảo đảm hoàn toàn active-active chưa? Không. Nếu tất cả write vẫn đi A, hệ thống có một **data-writer failure domain**; bài toán writer failover chưa được giải quyết.

### 15.4. Bảng đánh giá

| Tiêu chí | A: warm active-passive | B: active-active compute |
| --- | --- | --- |
| Traffic thường ngày | Chủ yếu A | A và B cùng phục vụ |
| Khả năng dùng capacity B | Dự phòng | Sử dụng thường xuyên |
| Chuyển traffic | Sau điều kiện failover | Có thể dịch trọng số nhưng data switch vẫn cần |
| Data writer | A, promote B khi an toàn | Single-writer/owner vẫn cần chính sách |
| RTO phụ thuộc | Detection, promote, scale B, DNS | B capacity, DB writer, routing, validation |
| Độ phức tạp | Trung bình | Cao, nhất là session/consistency |
| Chi phí | Standby + replication | Hoạt động đa vùng và traffic liên vùng |
| Nguy cơ chính | Replication lag, promote nhầm | Hai writer, xung đột, cross-region latency |

### 15.5. Thiết kế bài kiểm thử

**Kiểm thử chỉ thực hiện trên lab/staging được phép**, dùng dữ liệu giả hoặc sandbox thanh toán:

| Thử nghiệm | Cách mô phỏng có kiểm soát | Tiêu chí quan sát |
| --- | --- | --- |
| ALB/ứng dụng A không phản hồi | Tắt target lab hoặc cấu hình fault ở endpoint test | Health checks, traffic policy, error rate |
| RDS replication lag | Tạo workload thử và kiểm tra lag/alert | RPO estimate, khả năng giữ writer |
| Region A không sẵn | Mô phỏng bằng traffic policy/đường lab, không phá hạ tầng thật | RTO, B capacity, data readiness |
| DNS cache dài | Client thử cố giữ DNS answer hoặc kết nối cũ | Lượng traffic còn vào A sau switch |
| Retry tạo đơn giữa failover | Gửi lại idempotency key qua B | Không có duplicate order/payment |
| Outbox replay | Dừng worker, phục hồi checkpoint trong lab | Không tạo shipment trùng |
| Failback | Rebuild A từ nguồn hợp lệ rồi chuyển có kiểm soát | Không có hai writer, data divergence |

### 15.6. Đo RTO/RPO trong drill

Ví dụ một drill active-passive:

~~~text
T0 = 14:00:00  Bắt đầu mô phỏng lỗi region A
T1 = 14:03:00  Incident xác nhận
T2 = 14:07:00  Fencing A hoàn thành
T3 = 14:13:00  Writer B được xác minh
T4 = 14:18:00  Phần lớn client traffic vào B
T5 = 14:25:00  Luồng đặt hàng và đối soát test đạt

Observed RTO theo drill = T5 - T0 = 25 phút
~~~

Để đo RPO, tạo một dãy transaction test có số thứ tự liên tục, ghi committed timestamps/IDs, so sánh vùng A và B sau chuyển. Ghi rõ những transaction mất và những transaction có thể tái dựng từ outbox/provider; không đánh giá chỉ bằng log timestamp của Pod.

### 15.7. Bằng chứng bàn giao

| Hạng mục | Bằng chứng |
| --- | --- |
| Topology | Sơ đồ mỗi region, miền lỗi, phụ thuộc chung |
| Mục tiêu | RPO/RTO/SLO theo nghiệp vụ và cửa sổ đo |
| Traffic | GTM/DNS policy, health checks, ngưỡng chuyển |
| Database | Writer owner, replication checkpoint, backup/PITR và failover plan |
| OSS/queue | Object/data sync, replay, idempotency, reconciliation |
| Split-brain | Fencing và bảo đảm không có hai writer |
| Capacity | Quota, IP, ECS/ACK, ALB/DB/queue tại B ở 100% tải cần |
| Security | RAM, KMS, TLS, WAF và compliance tại hai region |
| Drill | RTO/RPO đo được, lỗi phát sinh và runbook mới |
| Cost | Dự toán compute, dữ liệu, cross-region traffic, backup và quan sát |

## 16. Sai lầm thiết kế thường gặp

1. **Tưởng multi-zone bằng multi-region:** lỗi toàn region vẫn gây gián đoạn.
2. **Active-active app bị nhầm với multi-writer database:** hai API region cùng chạy không bảo đảm dữ liệu được ghi an toàn.
3. **Auto-promote dựa trên một health check:** dễ split-brain nếu A chỉ bị mất đường mạng tới probe.
4. **Không fencing writer cũ:** sau switch có thể có hai nơi nhận ghi.
5. **Đọc một giá trị replication lag rồi cam kết RPO:** không có checkpoint và kiểm tra theo transaction.
6. **Không có backup/PITR:** lỗi xóa dữ liệu lan sang replica, không còn đường quay lại.
7. **Chỉ dự phòng 40% capacity tại B:** khi A hỏng B không chịu được toàn bộ tải.
8. **Giả định DNS TTL là giới hạn chuyển traffic cứng:** cache và kết nối cũ vẫn tồn tại.
9. **Bỏ quên secret, certificate và KMS tại B:** ứng dụng/decryption có thể thất bại dù compute sẵn.
10. **Không tính IP/vSwitch, ECS quota và DB class tại B:** autoscaling thất bại khi cần.
11. **Đồng bộ OSS nhưng không kiểm tra object/metadata:** DB tham chiếu file chưa tới region dự phòng.
12. **Session chỉ có ở A:** đăng nhập mất khi chuyển sang B, không có chính sách graceful recovery.
13. **Không xử lý outbox và payment idempotency:** failover có thể tạo thu tiền hoặc shipment trùng.
14. **Failback chỉ đổi DNS:** A có dữ liệu cũ, nguy cơ ghi đè hoặc hai writer.
15. **Phụ thuộc chung ở region A:** hệ thống CI, DNS, log, registry hoặc admin access cũng mất khi A hỏng.
16. **Không diễn tập theo lỗi thực:** trên giấy RTO tốt nhưng thời gian điều tra, validate và chuyển client bị bỏ qua.
17. **Bỏ qua data residency và chi phí liên region:** nhân bản dữ liệu sai phạm vi hoặc chi phí vượt ngân sách.

## 17. Checklist trước khi triển khai multi-region

- [ ] Đã phân biệt failure domain của zone, region, DNS, identity, pipeline và dependency bên ngoài.
- [ ] SLO, RPO, RTO được định nghĩa theo hành trình nghiệp vụ và tình huống lỗi cụ thể.
- [ ] Đã chọn active-passive hoặc active-active với lý do về latency, consistency và chi phí.
- [ ] Có sơ đồ traffic, health checks, điều kiện failover và cách manual override.
- [ ] B biết nhận traffic bao nhiêu, có đủ ECS/ACK/ALB/DB, IP và quota theo peak/failover.
- [ ] RDS/data replication có checkpoint, quan sát lag và backup/PITR riêng.
- [ ] Quyền writer và cơ chế fencing/ownership được thiết kế, không cho phép split-brain.
- [ ] OSS replication/backup, object references và độ trễ dữ liệu được xác minh.
- [ ] Queue, session, cache và external payment có chiến lược idempotency/reconciliation.
- [ ] Ứng dụng, schema, image digest, TLS, RAM và KMS có thể dùng trong region dự phòng.
- [ ] Có dashboard độc lập và synthetic checks từ nhiều vị trí; alert cho data lag và traffic divergence.
- [ ] Có runbook failover/failback, người phê duyệt, cách dừng side effect và rollback.
- [ ] Đã diễn tập outage, DNS cache, data lag, retry giao dịch và chuyển ngược region.
- [ ] Đã đánh giá data residency, retention, encryption và chi phí tài nguyên/cross-region.
- [ ] Kết quả drill chứng minh RPO/RTO thực tế, không chỉ ghi mục tiêu trên tài liệu.

**Kết luận:** Active-passive và active-active đều giúp tăng khả năng chịu lỗi đa region trên Alibaba Cloud, nhưng phục vụ hai kiểu ưu tiên khác nhau. **Active-passive** thường dễ giữ ranh giới single-writer và kiểm soát quá trình phục hồi hơn; **active-active** có thể tận dụng năng lực nhiều region và đưa dịch vụ đến gần người dùng, đổi lại phải đầu tư vào phân vùng dữ liệu, consistency và xử lý lỗi. Một thiết kế đáng tin không chỉ chuyển được DNS mà còn **chuyển đúng quyền ghi, khôi phục dữ liệu theo RPO/RTO, giữ bất biến nghiệp vụ và chứng minh được kết quả qua diễn tập**.

## Tài liệu tham khảo để đối chiếu

- [Alibaba Cloud — Regions and zones](https://www.alibabacloud.com/help/en/ecs/user-guide/regions-and-zones)
- [Alibaba Cloud — Container Service for Kubernetes](https://www.alibabacloud.com/help/en/ack/)
- [Alibaba Cloud — Server Load Balancer](https://www.alibabacloud.com/help/en/slb/)
- [Alibaba Cloud — DNS / Global Traffic Manager](https://www.alibabacloud.com/help/en/dns/)
- [Alibaba Cloud — ApsaraDB RDS](https://www.alibabacloud.com/help/en/rds/)
- [Alibaba Cloud — Data Transmission Service](https://www.alibabacloud.com/help/en/dts/)
- [Alibaba Cloud — Object Storage Service](https://www.alibabacloud.com/help/en/oss/)
- [Alibaba Cloud — Cloud Enterprise Network](https://www.alibabacloud.com/help/en/cen/)
- [Alibaba Cloud — CloudMonitor](https://www.alibabacloud.com/help/en/cloudmonitor/)

Các đường dẫn là điểm xuất phát để kiểm tra tính năng theo dịch vụ. Khả năng đồng bộ/DR, traffic steering, giới hạn và cách tính phí cần được đối chiếu với **region, edition, thời điểm và kiến trúc thực tế** trước khi triển khai production.
