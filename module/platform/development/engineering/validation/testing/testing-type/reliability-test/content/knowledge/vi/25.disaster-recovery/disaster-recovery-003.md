# Khôi phục hạ tầng, cấu hình và dữ liệu theo đúng dependency

*Chương: Khôi phục thảm họa*

Trong mô-đun VALIDATION_TESTING_TYPE_RELIABILITY_TEST, kiểm thử độ tin cậy cần chứng minh hệ thống có thể tiếp tục hoặc khôi phục dịch vụ sau khi một failure domain, dependency hoặc vùng triển khai gặp sự cố. Khôi phục thảm họa (disaster recovery, DR) không chỉ là khởi động lại ứng dụng hay nạp một bản backup. Hệ thống chỉ có thể hoạt động đúng khi các thành phần nền tảng, quyền truy cập, mạng, khóa mã hóa, storage, dữ liệu, middleware, cấu hình và ứng dụng được phục hồi theo một thứ tự phù hợp với quan hệ phụ thuộc.

Một ứng dụng có thể cần database để khởi động; database lại cần volume, network, DNS, identity và encryption key; secret của ứng dụng có thể nằm trong secret manager; secret manager lại phụ thuộc KMS và identity provider. Nếu khôi phục sai thứ tự, thành phần phía trên có thể khởi động khi dependency chưa sẵn sàng, ghi dữ liệu vào một endpoint sai hoặc không thể giải mã backup. Ngay cả khi mọi process đều running, dịch vụ vẫn có thể chưa phục vụ nghiệp vụ đúng.

Bài học này trình bày cách lập dependency graph, xác định thứ tự phục hồi hạ tầng, cấu hình và dữ liệu, xử lý dependency vòng, đặt readiness gate, bảo đảm tính nhất quán và xác minh kết quả theo RTO/RPO. Mục tiêu là biến runbook DR thành một quy trình có thể diễn tập, đo lường và tái lập.

## 1. Khôi phục theo dependency có nghĩa gì?

Dependency là một thành phần, tài nguyên hoặc điều kiện mà thành phần khác cần để hoạt động đúng. Quan hệ phụ thuộc có thể là trực tiếp hoặc gián tiếp.

Ví dụ:

- API đơn hàng phụ thuộc database đơn hàng, cache, broker và identity provider.
- Database phụ thuộc storage volume, network, DNS, credential và encryption key.
- Secret manager phụ thuộc control plane, KMS, identity và network.
- Ứng dụng phụ thuộc cấu hình endpoint, secret, certificate và schema tương thích.
- Consumer phụ thuộc broker, database đích, quyền truy cập và offset/checkpoint.
- Monitoring phụ thuộc collector, network, storage metric và đồng bộ thời gian.

Khôi phục theo dependency nghĩa là chỉ phục hồi hoặc mở traffic cho một thành phần khi các điều kiện nền mà nó cần đã đạt tiêu chí sẵn sàng. Thứ tự này không đơn thuần là thứ tự khởi động process. Nó bao gồm cả:

- Tạo lại tài nguyên nền tảng và quyền truy cập.
- Khôi phục network, routing, DNS và certificate.
- Khôi phục khả năng giải mã backup và truy cập secret.
- Gắn storage và phục hồi database hoặc object data.
- Khôi phục broker, cache và các middleware.
- Nạp cấu hình đúng phiên bản và endpoint.
- Khởi động service theo dependency.
- Đồng bộ dữ liệu, kiểm tra schema và đối soát.
- Mở traffic theo từng giai đoạn và xác minh SLI.

### 1.1. Vì sao thứ tự phục hồi quan trọng?

Giả sử một database được restore trước khi network và identity sẵn sàng. Database có thể không truy cập được storage hoặc không thể xác thực với dịch vụ quản lý khóa. Nếu ứng dụng được khởi động cùng lúc, nó có thể tạo connection retry liên tục, làm cạn pool và phát sinh alert giả.

Một số hậu quả khi phục hồi sai thứ tự:

- Backup không giải mã được vì KMS key hoặc key policy chưa được khôi phục.
- Database không mount được volume hoặc mount nhầm snapshot.
- Service dùng endpoint cũ do DNS hoặc configuration chưa cập nhật.
- Consumer chạy trước khi database đích sẵn sàng và liên tục retry message.
- Ứng dụng ghi vào primary cũ hoặc một replica chưa được promote.
- Migration chạy trước khi database đạt đúng phiên bản dữ liệu.
- Cache được nạp từ nguồn chưa nhất quán và giữ dữ liệu sai.
- Traffic được mở trước khi replica, queue và dependency đạt capacity.
- Secret được tạo lại nhưng certificate hoặc service account chưa có quyền sử dụng.

### 1.2. Phục hồi process và phục hồi dịch vụ khác nhau

Cần phân biệt các mốc:

- **Infrastructure available:** network, compute, storage và control plane đủ hoạt động.
- **Dependency ready:** database, broker, identity, KMS và middleware đáp ứng probe kỹ thuật.
- **Application ready:** ứng dụng khởi động, nạp cấu hình và kết nối dependency.
- **Service restored:** luồng nghiệp vụ quan trọng đã phục vụ thành công theo tiêu chí.
- **Fully recovered:** dữ liệu đã đối soát, replication/backlog đã hội tụ, capacity và các tác vụ nền đã trở về trạng thái chấp nhận được.

Một process có trạng thái running không chứng minh service restored. Tương tự, API có thể nhận traffic trong khi consumer backlog còn lớn hoặc replica chưa bắt kịp. Runbook cần ghi riêng các mốc để tính RTO và xác nhận phục hồi hoàn tất.

## 2. Lập dependency graph trước khi diễn tập

### 2.1. Thu thập dependency từ nhiều nguồn

Không chỉ dựa vào sơ đồ kiến trúc hoặc trí nhớ của người vận hành. Hãy kết hợp:

- Architecture diagram và service catalog.
- Infrastructure as Code (IaC) và module dependency.
- Deployment manifest, Helm chart hoặc orchestration config.
- Runtime configuration và environment variables.
- Secret reference, certificate và identity policy.
- Database connection, broker topic và storage mapping.
- Service discovery, DNS, routing và firewall rule.
- Backup catalog, encryption metadata và restore procedure.
- Monitoring, tracing và incident timeline.
- Runbook vận hành và kết quả DR exercise trước đó.

Các nguồn này có thể không đồng bộ. IaC cho biết tài nguyên mong muốn; runtime state cho biết tài nguyên thực tế; monitoring cho biết dependency nào đang được sử dụng. Ghi rõ nguồn và thời điểm lấy thông tin.

### 2.2. Mô hình node và edge

Dependency graph có thể biểu diễn bằng directed graph:

- **Node:** service, database, storage, network, secret, identity, KMS, broker, DNS, certificate hoặc một điều kiện vận hành.
- **Edge A → B:** A cần B sẵn sàng trước khi A có thể hoạt động đúng.

Ví dụ:

~~~mermaid
flowchart TD
    A["Cloud account / project"] --> B["IAM / service identity"]
    A --> C["Network / subnet / route"]
    B --> D["KMS / key policy"]
    C --> E["DNS / service discovery"]
    C --> F["Storage connectivity"]
    D --> G["Backup decryption"]
    F --> H["Database volume"]
    G --> I["Database restore"]
    H --> I
    B --> I
    I --> J["Database ready / primary selected"]
    E --> K["Broker and middleware"]
    B --> K
    J --> L["Application configuration"]
    K --> L
    L --> M["Application services"]
    M --> N["Consumers / background workers"]
    M --> O["Ingress / traffic"]
~~~

Sơ đồ là ví dụ đơn giản. Trong hệ thống thực tế, một dependency có thể được dùng bởi nhiều service; một service có thể cần nhiều dependency cùng lúc. Hãy ghi cả dependency bắt buộc để bootstrap lẫn dependency chỉ cần cho một chức năng tùy chọn.

### 2.3. Phân loại dependency

Có thể chia dependency thành các nhóm để dễ lập thứ tự:

| Nhóm | Ví dụ | Vai trò khi phục hồi |
|---|---|---|
| Account/control plane | Cloud project, subscription, cluster control plane | Tạo và điều phối tài nguyên |
| Identity và access | IAM, service account, role, policy | Cấp quyền cho operator và workload |
| Cryptographic services | KMS, HSM, key policy, certificate authority | Giải mã backup, secret và thiết lập TLS |
| Network | VPC/VNet, subnet, route, firewall, peering | Cho phép các thành phần liên lạc |
| Naming và discovery | DNS, private zone, service registry | Tìm đúng endpoint |
| Storage | Volume, object storage, filesystem | Cung cấp dữ liệu và backup |
| Data services | Database, search, cache, object catalog | Khôi phục trạng thái nghiệp vụ |
| Messaging | Broker, queue, topic, stream | Phục hồi luồng bất đồng bộ |
| Configuration/secrets | Config store, secret manager, certificate | Cung cấp cấu hình và thông tin xác thực |
| Application | API, worker, scheduler, frontend | Phục vụ nghiệp vụ |
| Observability | Metrics, logs, traces, alerting | Xác minh và điều phối phục hồi |

Một số nhóm có thể song song. Ví dụ, DNS zone và network rule có thể được tạo cùng lúc nếu chúng không phụ thuộc lẫn nhau. Database restore chỉ bắt đầu khi storage, key và network path cần thiết đã sẵn sàng.

### 2.4. Ghi dependency bắt buộc và tùy chọn

Không phải mọi dependency đều phải phục hồi trước khi mở toàn bộ dịch vụ. Phân loại:

- **Hard dependency:** thiếu nó thì thao tác cốt lõi không thể hoạt động an toàn.
- **Conditional dependency:** chỉ cần cho một nhóm chức năng hoặc một giai đoạn.
- **Degraded-mode dependency:** có thể tạm thiếu nếu service có chế độ suy giảm được thiết kế và SLO cho phép.
- **Operational dependency:** cần cho quản trị, quan sát, backup hoặc điều phối dù không nằm trên đường request thông thường.

Ví dụ, API đọc sản phẩm có thể hoạt động với cache rỗng nếu database đã sẵn sàng; nhưng luồng thanh toán cần payment provider và key material. Monitoring có thể không nằm trên đường request, nhưng nếu mất hoàn toàn quan sát thì người vận hành có thể không đủ điều kiện an toàn để mở traffic.

## 3. Xác định thứ tự phục hồi bằng dependency graph

### 3.1. Quy tắc topological order

Nếu A phụ thuộc B, hãy đảm bảo B đạt readiness trước khi mở A. Với một graph không có chu trình, có thể tạo thứ tự topological: các node không còn dependency chưa sẵn sàng được phục hồi trước.

Quy trình đơn giản:

1. Liệt kê toàn bộ node trong phạm vi DR.
2. Ghi edge từ thành phần phụ thuộc đến dependency cần có.
3. Đánh dấu node đã sẵn sàng hoặc đã được phục hồi.
4. Tìm các node có toàn bộ hard dependency đã sẵn sàng.
5. Phục hồi các node đó theo nhóm có thể chạy song song.
6. Chạy readiness check và cập nhật trạng thái graph.
7. Lặp lại cho đến khi các luồng nghiệp vụ mục tiêu có thể khởi động.
8. Nếu còn node không thể tiến triển, kiểm tra dependency vòng hoặc thiếu edge.

Có thể dùng công cụ quản lý dependency hoặc runbook thủ công. Điều quan trọng là quan hệ phụ thuộc được thể hiện rõ và mỗi bước có điều kiện hoàn tất kiểm chứng được.

### 3.2. Ví dụ thứ tự phục hồi

Một ứng dụng thương mại điện tử có API, database, broker, cache, search index và payment integration. Một thứ tự khái quát có thể là:

| Giai đoạn | Thành phần | Điều kiện để chuyển bước |
|---|---|---|
| 1 | Account/project và control plane | Operator truy cập được, tài nguyên có thể quản lý |
| 2 | IAM, KMS và key policy | Workload identity hợp lệ; key có thể sử dụng đúng quyền |
| 3 | Network, firewall, route và DNS nền | Các endpoint nội bộ phân giải và kết nối được |
| 4 | Storage và backup catalog | Volume/object backup truy cập được, checksum/metadata hợp lệ |
| 5 | Database restore và replication | Database mở được, recovery log áp dụng đúng, primary được xác định |
| 6 | Broker và middleware | Cluster healthy, topic/queue và retention đúng |
| 7 | Secret/configuration và certificate | Endpoint, credential và version khớp môi trường DR |
| 8 | Core API và service nghiệp vụ | Dependency probe đạt, schema tương thích |
| 9 | Consumer, scheduler và search projection | Offset/checkpoint và dữ liệu dẫn xuất được kiểm soát |
| 10 | Ingress và traffic ramp-up | Probe nghiệp vụ, SLI và capacity đạt ngưỡng |
| 11 | Đối soát và fully recovered | Không còn sai lệch trọng yếu; backlog/replication trong giới hạn |

Thứ tự cụ thể phụ thuộc dependency thực tế. Ví dụ, broker có thể cần database metadata hoặc secret manager; service config có thể cần DNS trước; một số ứng dụng cần broker trước khi readiness đạt. Hãy xây graph từ quan hệ thật, không áp dụng bảng này như thứ tự cứng cho mọi hệ thống.

### 3.3. Phục hồi song song có kiểm soát

Các nhánh độc lập có thể phục hồi song song để giảm RTO. Ví dụ, sau khi control plane và identity sẵn sàng, network foundation và KMS policy có thể được tạo đồng thời nếu không phụ thuộc nhau.

Trước khi chạy song song, kiểm tra:

- Hai bước không ghi đè cùng tài nguyên.
- Không có shared quota hoặc API rate limit gây tranh chấp.
- Các bước không cần cùng một lock hoặc state file.
- Một bước thất bại không làm bước khác tạo trạng thái không nhất quán.
- Có cách xác định rõ mỗi bước đã hoàn tất hay chưa.

Không chạy song song chỉ vì muốn nhanh. Mục tiêu là giảm thời gian trên critical path mà vẫn giữ tính đúng đắn.

### 3.4. Critical path và RTO

Critical path là chuỗi dependency có tổng thời gian phục hồi quyết định thời gian sớm nhất để service sẵn sàng. Nếu một bước nằm trên critical path chậm, tối ưu các bước ngoài critical path có thể không giảm RTO.

Ví dụ:

- Khôi phục network: 10 phút.
- Khôi phục KMS access: 8 phút, có thể song song với network.
- Restore database: 35 phút, cần network và KMS.
- Restore broker: 12 phút, cần network.
- Khởi động API: 8 phút, cần database và broker.
- Probe và mở traffic: 5 phút.

Trong ví dụ, database restore nằm trên critical path. Cải thiện thao tác broker từ 12 xuống 6 phút có thể không giảm thời điểm API sẵn sàng nếu database vẫn mất 35 phút. Có thể giảm RTO bằng cách cải thiện database restore, chuẩn bị sẵn network/KMS hoặc duy trì replica DR có thể promote.

## 4. Xử lý dependency vòng và điều kiện bootstrap

### 4.1. Dependency cycle là gì?

Một chu trình xuất hiện khi A cần B, B cần C, nhưng C lại cần A. Nếu không có chế độ bootstrap, không thành phần nào có thể đạt readiness đầu tiên.

Ví dụ:

- Service A cần config từ service B.
- Service B cần database C.
- Database C cần secret do service A cấp.

Hoặc:

- Cluster control service cần DNS nội bộ.
- DNS nội bộ được host trên cluster đó.
- Cluster cần DNS để khởi động các thành phần.

Đây là lỗi kiến trúc hoặc mô hình vận hành cần được giải quyết rõ, không nên xử lý bằng cách khởi động đồng loạt rồi hy vọng hệ thống tự hội tụ.

### 4.2. Cách phá chu trình

Các cách phổ biến:

- **Bootstrap identity:** dùng một identity tối thiểu độc lập với service cần phục hồi để khởi tạo quyền và secret.
- **Bootstrap configuration:** lưu một tập cấu hình tối thiểu, đã ký/kiểm soát phiên bản, đủ để khởi động dependency nền.
- **Out-of-band DNS:** dùng resolver hoặc zone bootstrap không phụ thuộc vào workload đang được phục hồi.
- **Break-glass access:** quyền khẩn cấp được kiểm soát để operator truy cập và phục hồi, có audit và thời hạn.
- **Degraded mode:** service khởi động với chức năng hạn chế trong khi dependency tùy chọn chưa sẵn sàng.
- **Manual seed:** tạo một trạng thái ban đầu nhỏ và có thể kiểm chứng, sau đó chuyển sang quản lý tự động.
- **Separate control/data plane:** bảo đảm công cụ điều phối và truy cập không phụ thuộc hoàn toàn vào data plane đang phục hồi.

### 4.3. Kiểm tra bootstrap path

Runbook cần có một đường bootstrap có thể thực hiện khi phần lớn hệ thống đang mất. Hãy diễn tập:

1. Operator xác thực bằng phương thức được phê duyệt.
2. Truy cập control plane hoặc tài khoản quản trị.
3. Tạo network/identity tối thiểu.
4. Khôi phục key access và secret bootstrap.
5. Khôi phục storage/backup access.
6. Phục hồi data services cốt lõi.
7. Nạp cấu hình đầy đủ và khởi động service.
8. Thu hồi hoặc giới hạn quyền break-glass sau khi hoàn tất.

Nếu một bước cần secret nằm trong hệ thống đang hỏng, hãy tìm cách lưu bootstrap credential độc lập, có mã hóa, kiểm soát truy cập và quy trình rotation.

## 5. Khôi phục hạ tầng nền tảng

### 5.1. Account, project và control plane

Trước tiên, xác định tài khoản, project, subscription, cluster hoặc control plane cần dùng ở môi trường DR. Xác minh:

- Operator có quyền quản trị đúng phạm vi.
- Quota và giới hạn tài nguyên đủ cho workload phục hồi.
- Provider/region cần thiết đang khả dụng.
- IaC state và module version có thể truy xuất.
- Policy, tag, ownership và audit được khôi phục.
- Các tài nguyên phụ thuộc có thể được tạo lại.

Không giả định cloud account hoặc control plane luôn sẵn sàng trong mọi kịch bản. Nếu mục tiêu DR bao gồm mất region hoặc mất quyền truy cập, cần có phương án quản trị độc lập.

### 5.2. IAM và service identity

Khôi phục identity trước khi khởi chạy workload cần truy cập storage, KMS, database hoặc secret manager.

Kiểm tra:

- Service account hoặc workload identity.
- Role và permission boundary.
- Trust relationship và federation.
- Policy truy cập backup, key và secret.
- Quyền của operator và automation.
- Credential expiry và cơ chế rotation.
- Audit log và break-glass policy.

Ưu tiên identity ngắn hạn hoặc cơ chế federation phù hợp. Không sao chép secret quản trị vào file cấu hình hoặc script phục hồi không được bảo vệ.

### 5.3. Network, routing và DNS

Network foundation thường là dependency của hầu hết thành phần khác. Cần khôi phục hoặc xác minh:

- VPC/VNet, subnet và address range.
- Route table, gateway, NAT và peering.
- Firewall/security group và network policy.
- Private endpoint và service endpoint.
- VPN hoặc kết nối site-to-site nếu cần.
- DNS zone, resolver, record và TTL.
- Load balancer và health check.
- Network path đến storage, KMS, database và broker.

Không chỉ kiểm tra ping. Dùng probe theo protocol và port thực tế, xác minh TLS, DNS resolution và quyền truy cập. Một route có thể tồn tại nhưng firewall vẫn chặn; DNS có thể trả địa chỉ đúng nhưng endpoint chưa sẵn sàng.

### 5.4. KMS, HSM và certificate

Khóa mã hóa là dependency quan trọng thường bị quên trong DR. Backup có thể tồn tại nhưng không thể restore nếu key, key version, policy hoặc HSM access không sẵn sàng.

Ghi và kiểm tra:

- Key ID, version và algorithm.
- Key policy và principal được phép sử dụng.
- Region/replica hoặc cơ chế backup key được hỗ trợ.
- HSM quorum hoặc thao tác phê duyệt nếu có.
- Certificate authority, certificate chain và private key access.
- Expiry, rotation và trust store.
- Quy trình kiểm tra giải mã bằng một artifact thử nghiệm.

Không export hoặc di chuyển private key trái chính sách. Dùng cơ chế replication/backup key được nền tảng hỗ trợ và kiểm tra quyền sử dụng trước khi restore dữ liệu thật.

### 5.5. Compute và orchestration

Khôi phục cluster, node pool, container runtime, scheduler và resource quota. Xác minh:

- Control plane và worker node ready.
- Storage/network plugin hoạt động.
- Admission policy và secret/config mount.
- Resource request/limit và autoscaling.
- Node affinity, taint/toleration và placement.
- Image registry và image digest có thể truy xuất.
- Monitoring agent và log collector hoạt động.

Tránh mở traffic ngay khi pod/container vừa running. Cần readiness gate ở cấp dependency và nghiệp vụ.

## 6. Khôi phục storage và dữ liệu theo đúng điểm nhất quán

### 6.1. Khôi phục storage trước data service

Database hoặc broker có thể cần volume, filesystem, object storage hoặc snapshot. Trước khi khởi động data service, xác minh:

- Volume đúng ID, loại, vùng và encryption key.
- Snapshot đúng thời điểm và nguồn.
- Filesystem có thể mount và có dung lượng.
- IOPS/throughput đủ cho recovery.
- Permission và ownership đúng.
- Backup catalog và metadata còn truy cập được.
- Checksum hoặc integrity metadata hợp lệ.

Không mount nhầm volume hoặc restore lên storage đang chứa dữ liệu cần bảo toàn. Xác định rõ source, target, snapshot ID và phương án rollback.

### 6.2. Chọn backup và recovery point

Một chiến lược có thể gồm full backup, incremental backup, snapshot và transaction log/WAL/binlog. Để khôi phục đến một điểm thời gian, cần biết chuỗi backup và log nào liên tục, có thể giải mã và tương thích.

Kiểm tra:

- Backup ID và timestamp.
- Database/schema version.
- Encryption key/version.
- Backup chain đầy đủ.
- Log sequence range liên tục.
- Snapshot consistency level.
- Retention và trạng thái lưu trữ.
- Checksum và kết quả kiểm tra restore trước đó.

Backup thành công không đồng nghĩa restore thành công. Bài DR cần thực hiện restore thật trong môi trường được phép và đo thời gian, điểm dữ liệu cũng như lỗi phát sinh.

### 6.3. Restore database và chọn primary

Một quy trình khái quát:

1. Chuẩn bị network, identity, KMS và storage.
2. Chọn backup phù hợp với recovery point mục tiêu.
3. Restore database vào target cô lập.
4. Replay transaction log đến điểm nhất quán đã chọn.
5. Kiểm tra database recovery và schema.
6. Xác định primary/leader duy nhất theo cơ chế được hỗ trợ.
7. Thiết lập replica và replication policy.
8. Chạy integrity check và probe đọc/ghi có kiểm soát.
9. Mở quyền truy cập cho service phụ thuộc.

Nếu có primary cũ vẫn có thể hoạt động, cần fencing hoặc cơ chế ngăn nó tiếp tục nhận ghi sau khi DR primary được promote. Không chỉ đổi DNS rồi giả định primary cũ sẽ không ghi nữa.

### 6.4. Replication và split-brain

Khi phục hồi từ replica, xác minh:

- Replica position/LSN/sequence.
- Replication lag tại thời điểm promote.
- Quorum hoặc leader term.
- Fencing của primary cũ.
- Read/write endpoint sau failover.
- Chính sách đồng bộ lại node cũ.
- Khả năng phát hiện và xử lý divergent writes.

Không cho hai primary cùng nhận ghi nếu hệ thống không có cơ chế hợp nhất được thiết kế. Nếu primary cũ quay lại, nó cần được cách ly và đồng bộ lại theo quy trình, không tự động trở thành nguồn dữ liệu chuẩn.

### 6.5. Khôi phục dữ liệu object và file

Đối với object storage hoặc file store, kiểm tra:

- Bucket/container và policy.
- Versioning, retention lock và lifecycle.
- Object version hoặc manifest.
- Metadata, content type và encryption.
- Multipart upload chưa hoàn tất.
- Checksum và số lượng object.
- Quyền đọc/ghi và endpoint.
- Liên kết giữa object và record trong database.

Một database record có thể tham chiếu đến object chưa được restore. Vì vậy, cần đối chiếu các tham chiếu và xác minh object thực sự đọc được trước khi mở chức năng phụ thuộc.

## 7. Khôi phục middleware và dịch vụ nền

### 7.1. Message broker

Broker thường phụ thuộc network, identity, storage và KMS. Khôi phục:

- Cluster metadata và node membership.
- Topic/queue/partition.
- Replication factor và leader assignment.
- Retention, ACL và consumer group.
- Offset/checkpoint và transaction metadata.
- Schema registry nếu có.
- Dead-letter queue và retry topic.

Không reset offset chỉ để làm queue trống. Việc thay offset có thể làm mất hoặc lặp message. Ghi offset trước/sau, xác định điểm replay và đối chiếu message ID với business state.

### 7.2. Cache

Cache thường có thể được tạo lại từ nguồn dữ liệu chuẩn, nhưng cần xác minh:

- Cache endpoint và cluster topology.
- Authentication và network.
- TTL, eviction policy và namespace.
- Invalidation event và version.
- Dữ liệu cache có thể stale hay không.
- Warm-up strategy và tải phát sinh lên database.

Nếu cache chưa sẵn sàng, service có thể hoạt động degraded mode nhưng database có thể chịu tải tăng đột ngột. Cần ramp-up và admission control để tránh cache stampede sau DR.

### 7.3. Search index và projection

Search index thường là dữ liệu dẫn xuất. Có thể restore snapshot hoặc rebuild từ nguồn chuẩn/event log. Chọn phương pháp dựa trên RTO, kích thước dữ liệu và độ tin cậy của event history.

Kiểm tra:

- Index mapping và analyzer version.
- Snapshot compatibility.
- Document count và checksum/sample.
- Event sequence hoặc watermark đã áp dụng.
- Consumer lag và lỗi projection.
- Query quan trọng và kết quả đối chiếu với database.

Không mở chức năng search với index cũ mà không thể hiện rõ độ mới dữ liệu. Nếu chấp nhận degraded search, ghi tiêu chí và thời gian tối đa.

### 7.4. Scheduler và background worker

Scheduler có thể kích hoạt job ngay khi khởi động, dẫn đến chạy trùng một tác vụ đã chạy ở vùng cũ. Cần kiểm tra:

- Leader/lease và ownership của scheduler.
- Job execution history.
- Idempotency key của job.
- Last successful checkpoint.
- Missed schedule và catch-up policy.
- Retry queue và dead-letter.
- Khả năng ngăn hai scheduler cùng thực hiện job độc quyền.

Trước khi bật scheduler ở DR, xác nhận vùng cũ đã được fencing hoặc không còn quyền thực thi. Job có tác dụng phụ cần idempotency và audit.

## 8. Khôi phục cấu hình, secret và certificate

### 8.1. Cấu hình phải khớp với topology DR

Cấu hình của primary region có thể chứa endpoint, hostname, subnet, storage path hoặc feature flag không hợp lệ ở DR. Khôi phục cấu hình cần chọn đúng environment overlay và version.

Ghi lại:

- Config bundle/version và checksum.
- Environment-specific endpoint.
- Database primary/read replica endpoint.
- Broker bootstrap server và topic.
- DNS name và service discovery.
- Timeout, retry, pool size và circuit breaker.
- Feature flag và degraded mode.
- Resource limit và autoscaling.
- Schema version và compatibility requirement.

Không thay thế chuỗi endpoint bằng tìm/replace tùy tiện. Dùng cấu hình có version và kiểm tra schema để tránh tạo ra một bộ config hợp lệ về cú pháp nhưng sai về ý nghĩa.

### 8.2. Thứ tự secret và config

Một thứ tự phổ biến:

1. Khôi phục identity và quyền truy cập secret manager.
2. Khôi phục KMS/key policy cần thiết để giải mã secret.
3. Khôi phục certificate hoặc trust material.
4. Nạp secret cho data services.
5. Khởi động database/broker nếu chúng cần credential hoặc TLS.
6. Nạp cấu hình endpoint và secret cho ứng dụng.
7. Kiểm tra workload identity và secret rotation.
8. Mở traffic sau khi xác minh cấu hình hiệu lực.

Thứ tự thật có thể khác. Ví dụ, secret manager có thể là dịch vụ nền cần bootstrap bằng một identity độc lập. Hãy mô hình hóa dependency để tránh vòng phụ thuộc.

### 8.3. Không phục hồi secret bằng cách sao chép tùy tiện

Secret cần được lấy từ nguồn được phê duyệt hoặc khôi phục bằng cơ chế backup/replication chính thức. Kiểm tra:

- Secret version và rotation state.
- Principal có quyền đọc.
- Certificate chain và hostname.
- Credential có hết hạn hoặc bị revoke không.
- Secret có gắn với environment hoặc region cụ thể không.
- Audit log ghi nhận truy cập.
- Secret cũ có cần rotate sau incident không.

Không ghi giá trị secret vào manifest, log hoặc báo cáo. Chỉ ghi reference/version và kết quả kiểm tra truy cập.

## 9. Khởi động ứng dụng theo dependency và readiness gate

### 9.1. Không mở traffic chỉ dựa vào process state

Mỗi service nên có các gate phù hợp:

- **Infrastructure gate:** network, storage, identity và compute đạt.
- **Dependency gate:** database, broker, KMS và service bắt buộc kết nối được.
- **Configuration gate:** endpoint, secret, certificate và feature flag hợp lệ.
- **Data gate:** schema, recovery point và dữ liệu cần thiết đã được kiểm tra.
- **Application gate:** process ready, worker pool và connection pool ổn định.
- **Business gate:** probe nghiệp vụ thành công và invariant quan trọng đúng.
- **Traffic gate:** capacity và SLI đạt ngưỡng khi mở tải tăng dần.

Readiness nên phản ánh khả năng nhận traffic an toàn. Không đưa mọi dependency tùy chọn vào readiness nếu điều đó làm service không thể phục vụ degraded mode đã thiết kế; nhưng hard dependency phải được xác minh trước khi nhận request phụ thuộc.

### 9.2. Thứ tự khởi động service

Khởi động theo dependency graph, ví dụ:

1. Shared platform services.
2. Data services và broker.
3. Service nền cung cấp identity/config hoặc service discovery.
4. Core domain services.
5. API gateway và ingress.
6. Consumer và background worker theo checkpoint.
7. Search, reporting và chức năng tùy chọn.
8. Scheduler và job có tác dụng phụ.
9. Traffic theo từng nhóm/tenant/percentage.

Một số kiến trúc cần API gateway trước để phục vụ health check hoặc control route. Khi đó, gateway có thể chạy ở chế độ chưa nhận traffic hoặc chỉ phục vụ endpoint quản trị. Ghi rõ khác biệt giữa khởi động process và mở luồng người dùng.

### 9.3. Khởi động consumer và scheduler có kiểm soát

Consumer có thể replay một lượng lớn message sau khi broker phục hồi. Bắt đầu toàn bộ worker cùng lúc có thể làm database hoặc dependency quá tải.

Cần:

- Kiểm tra offset và checkpoint trước khi consumer chạy.
- Xác định replay range và chính sách ordering.
- Bắt đầu với concurrency giới hạn.
- Theo dõi backlog, oldest age và processing rate.
- Xác minh deduplication/idempotency.
- Tăng worker theo capacity thực tế.
- Chỉ bật scheduler khi ownership và job history đã rõ.

## 10. Kiểm tra tính nhất quán sau khi phục hồi

### 10.1. Kiểm tra theo nguồn dữ liệu chuẩn

Xác định nguồn dữ liệu chuẩn cho từng thực thể. Database chính có thể là source of truth cho đơn hàng; payment provider là nguồn xác nhận charge; broker giữ event history; search index là projection.

Không so sánh hai bản sao như thể chúng có cùng vai trò. Nếu một projection chưa hội tụ, xác minh watermark và cho phép rebuild theo chính sách.

### 10.2. Đối soát dữ liệu

Kiểm tra:

- Số lượng bản ghi theo partition/tenant.
- Transaction ID và acknowledged writes.
- Unique key và duplicate effect.
- Foreign key và quan hệ aggregate.
- Tổng tiền, số dư hoặc invariant nghiệp vụ.
- Checksum theo partition hoặc object manifest.
- Event sequence, offset và consumer checkpoint.
- Replication lag và dữ liệu pending.
- Tham chiếu giữa database và object storage.

Tổng số dòng không đủ để chứng minh đúng. Hãy đối chiếu theo business key, transaction ID và các invariant có ý nghĩa.

### 10.3. Replay và chống trùng

Khi cần replay event hoặc transaction log, xác định:

- Điểm bắt đầu và kết thúc.
- Event/transaction nào đã được áp dụng.
- Consumer nào đã commit offset.
- Idempotency/inbox state có được restore cùng business data không.
- Event có ordering requirement không.
- Có thể replay nhiều lần an toàn không.
- Tác dụng phụ bên ngoài có được bảo vệ bằng key hoặc lookup không.

Nếu dữ liệu nghiệp vụ được restore về snapshot cũ hơn nhưng inbox record được restore từ snapshot mới hơn, consumer có thể bỏ qua event cần replay. Ngược lại, nếu business data mới hơn nhưng inbox cũ hơn, event có thể được áp dụng lặp. Hai phía cần cùng recovery boundary hoặc có quy trình reconciliation.

### 10.4. Replication và hội tụ

Sau khi service hoạt động, theo dõi replica lag, queue backlog, cache rebuild và projection watermark. Fully recovered chỉ được công nhận khi các chỉ số này nằm trong giới hạn và các invariant quan trọng đúng.

Một dịch vụ có thể đạt RTO nhưng chưa đạt trạng thái fully recovered. Ghi riêng hai mốc và các giới hạn chức năng còn lại.

## 11. Đo RTO, RPO và thời gian phục hồi theo dependency

### 11.1. RTO

RTO là thời gian tối đa mục tiêu để khôi phục dịch vụ theo tiêu chí đã định. Trong DR exercise, đo:

- Thời điểm disruption hoặc mốc bắt đầu theo quy ước.
- Thời điểm incident được phát hiện.
- Thời điểm bắt đầu khôi phục.
- Thời điểm hạ tầng nền sẵn sàng.
- Thời điểm data services sẵn sàng.
- Thời điểm ứng dụng ready.
- Thời điểm probe nghiệp vụ thành công.
- Thời điểm traffic đạt mức mục tiêu.
- Thời điểm backlog và replication trở về ngưỡng.

Công thức cần dùng theo định nghĩa tổ chức. Không dùng thời điểm VM running hoặc database process started làm thời điểm kết thúc nếu service chưa phục vụ nghiệp vụ.

### 11.2. RPO

RPO là khoảng dữ liệu có thể mất tối đa theo mục tiêu. Xác minh bằng:

- Snapshot timestamp.
- Transaction log position/LSN.
- Replica position.
- Danh sách acknowledged write trước sự cố.
- Transaction inventory sau restore.
- Kết quả đối soát và số giao dịch thiếu.

RPO theo thời gian không nói chính xác giao dịch nào mất. Hãy bổ sung số lượng và danh sách giao dịch bị mất/trùng/pending. Nếu không có bằng chứng về acknowledged writes, kết quả RPO phải được đánh dấu inconclusive.

### 11.3. Đo thời gian theo từng dependency

Ghi thời gian bắt đầu và hoàn tất cho từng bước:

| Dependency | Start | Ready | Thời lượng | Gate/bằng chứng |
|---|---|---|---:|---|
| IAM/KMS | T1 | T2 | 8 phút | Identity probe và decrypt test |
| Network/DNS | T1 | T3 | 10 phút | DNS, route và TLS probe |
| Storage | T3 | T4 | 6 phút | Mount và checksum |
| Database | T4 | T5 | 35 phút | Recovery, primary và query |
| Broker | T3 | T6 | 12 phút | Cluster health và offset |
| Core API | T6 | T7 | 8 phút | Business probe |
| Traffic ramp | T7 | T8 | 5 phút | SLI và capacity |

Các mốc chỉ là ví dụ. Dùng timestamp thực tế và ghi bước nào chạy song song. Tổng các duration không nhất thiết bằng RTO nếu có concurrency; hãy tính critical path từ dependency graph.

## 12. Kiểm soát thay đổi và an toàn khi phục hồi

### 12.1. Chống ghi đồng thời ở hai site

Trong DR, nguy cơ lớn là primary cũ vẫn nhận ghi trong khi site mới được promote. Cần fencing bằng cơ chế được nền tảng hỗ trợ: revoke lease, quorum/term, disable endpoint, isolate network hoặc cơ chế khác có thể kiểm chứng.

Không chỉ dựa vào việc đổi DNS vì client có thể cache endpoint cũ. Kiểm tra kết nối cũ, credential, route và role database để xác nhận site cũ không thể tạo ghi mới ngoài ý muốn.

### 12.2. Change freeze và run ownership

Trong cửa sổ DR:

- Ghi rõ người chỉ huy và người thực hiện từng bước.
- Chỉ một nguồn điều phối trạng thái runbook.
- Ghi mọi thay đổi thủ công và thời điểm.
- Kiểm soát deploy, migration và config drift.
- Lưu checkpoint trước bước có thể phá hủy hoặc ghi đè.
- Có tiêu chí rollback hoặc dừng.
- Không chạy cleanup tự động trước khi đối soát xong.

Mọi thao tác nên có run ID và tham chiếu change/incident. Nếu cần hành động khẩn cấp ngoài runbook, ghi lại và cập nhật dependency graph sau diễn tập.

### 12.3. Quyền truy cập và secret

Chỉ cấp quyền cần thiết cho người và workload tham gia. Break-glass access cần audit, thời hạn và quy trình thu hồi. Không đặt credential vào script, log hoặc manifest. Sau khi phục hồi, kiểm tra rotation nếu secret hoặc key có khả năng bị lộ trong incident.

## 13. Mẫu dependency recovery plan

Mẫu dưới đây mô tả một phần dependency graph và thứ tự phục hồi. Thay placeholder bằng thông tin của hệ thống thực tế.

~~~yaml
recovery:
  run_id: "<dr-run-id>"
  service: "<service-name>"
  environment: "<dr-environment>"
  recovery_objective:
    rto: "<target-duration>"
    rpo: "<target-duration>"
    service_restored_criteria: "<business probe and SLI>"
    fully_recovered_criteria: "<data, backlog and replica conditions>"

dependencies:
  - id: "identity"
    type: "iam"
    depends_on: []
    recovery_action: "<restore roles and workload identity>"
    readiness_gate: "<authorized identity probe>"
    required_for:
      - "kms"
      - "storage"
      - "database"

  - id: "kms"
    type: "key-management"
    depends_on:
      - "identity"
    recovery_action: "<restore key policy and key access>"
    readiness_gate: "<approved decrypt test>"
    required_for:
      - "backup-restore"
      - "secrets"

  - id: "network"
    type: "network"
    depends_on:
      - "account-control-plane"
    recovery_action: "<restore subnet route firewall and private endpoints>"
    readiness_gate: "<protocol and endpoint probes>"
    required_for:
      - "database"
      - "broker"
      - "application"

  - id: "database"
    type: "data"
    depends_on:
      - "identity"
      - "kms"
      - "network"
      - "storage"
    recovery_action: "<restore backup and replay logs>"
    readiness_gate: "<primary role query and integrity checks>"
    required_for:
      - "core-api"

  - id: "core-api"
    type: "application"
    depends_on:
      - "database"
      - "secrets"
      - "network"
    recovery_action: "<deploy pinned build and DR config>"
    readiness_gate: "<business transaction probe>"
    required_for:
      - "ingress"

execution:
  parallel_groups:
    - ["identity", "network"]
    - ["kms", "storage"]
    - ["database", "broker"]
  traffic_policy:
    initial_percentage: "<small controlled share>"
    ramp_steps: ["<step>"]
    stop_conditions: ["<observable threshold>"]

data_validation:
  snapshot_id: "<backup-reference>"
  recovery_position: "<LSN-sequence-or-offset>"
  acknowledged_write_inventory: "<artifact-reference>"
  invariants: ["<business invariant>"]
  reconciliation_method: "<query and report reference>"

evidence:
  timeline: "<timeline-reference>"
  configuration_versions: "<manifest-reference>"
  dependency_readiness: "<probe-results>"
  rto_observed: "<duration>"
  rpo_observed: "<duration>"
  known_gaps: ["<evidence-gap>"]
~~~

Đây là cấu trúc minh họa. Với môi trường thật, cần khai báo đủ node, dependency, action, owner, readiness gate và điều kiện dừng. Các nhóm song song chỉ hợp lệ nếu không có edge phụ thuộc giữa các node trong cùng nhóm.

## 14. Ví dụ phục hồi một dịch vụ đơn hàng

Giả sử một vùng triển khai bị mất. Dịch vụ đơn hàng gồm API, database quan hệ, broker, cache, search projection và payment integration. Backup database được mã hóa; secret và certificate được quản lý tập trung.

### 14.1. Dependency graph rút gọn

- DR control plane cần account và operator identity.
- Network cần project và policy.
- KMS cần identity và key policy.
- Backup cần storage access và KMS.
- Database cần backup, storage, network và credential.
- Broker cần network, storage, identity và certificate.
- API cần database, broker, config, secret và service discovery.
- Consumer cần broker, database và inbox state.
- Search projection cần database/event source và index mapping.
- Ingress cần API readiness, DNS và certificate.

### 14.2. Kế hoạch phục hồi

| Bước | Hành động | Gate trước khi tiếp tục |
|---|---|---|
| 1 | Xác nhận DR owner, run ID và quyền truy cập | Operator và audit hoạt động |
| 2 | Tạo/kiểm tra account, IAM và network | Identity, route, DNS và firewall probe đạt |
| 3 | Khôi phục KMS policy và secret bootstrap | Decrypt test được phép thành công |
| 4 | Khôi phục storage và backup catalog | Snapshot và checksum hợp lệ |
| 5 | Restore database, replay log và chọn primary | Query, schema, LSN và role được xác minh |
| 6 | Khôi phục broker và topic/offset | Cluster healthy, offset được ghi |
| 7 | Nạp config, secret và certificate DR | Endpoint và identity đúng |
| 8 | Khởi động API với traffic nội bộ | Business probe đạt, không có duplicate |
| 9 | Khởi động consumer ở concurrency thấp | Inbox/dedup đúng, backlog giảm |
| 10 | Rebuild cache/search và bật scheduler theo thứ tự | Projection watermark và job ownership đúng |
| 11 | Mở traffic tăng dần | SLI, error rate và capacity đạt |
| 12 | Đối soát toàn bộ dữ liệu | Acknowledged write còn đủ, không duplicate |
| 13 | Đóng DR exercise và lưu evidence | RTO/RPO và khoảng trống được báo cáo |

### 14.3. Các tình huống phải xử lý riêng

- Nếu KMS không sẵn sàng, không thể giải mã backup; cần khôi phục key access trước.
- Nếu database đã restore nhưng primary cũ chưa bị fencing, không mở ghi ở site mới.
- Nếu broker offset được restore mới hơn database snapshot, cần đánh giá nguy cơ bỏ qua event.
- Nếu consumer inbox không cùng recovery point với business table, replay có thể tạo duplicate hoặc bỏ sót effect.
- Nếu cache rỗng, giới hạn traffic ramp để tránh database quá tải.
- Nếu payment provider trả trạng thái unknown, tra cứu theo reference và không gửi thao tác mới bằng key khác.
- Nếu search index chưa rebuild xong, có thể mở chức năng core nhưng phải áp dụng degraded mode theo chính sách.

### 14.4. Xác nhận phục hồi

Service restored khi luồng tạo/đọc đơn quan trọng hoạt động theo tiêu chí, database đúng primary, dependency bắt buộc sẵn sàng và SLI trong ngưỡng. Fully recovered chỉ khi consumer backlog, search projection, replication, cache, scheduler và đối soát dữ liệu đạt các điều kiện đã đặt.

## 15. Diễn tập và cải thiện runbook

Một runbook chỉ có giá trị khi được thực hiện trong môi trường đại diện và được đo. DR exercise cần bao gồm cả dependency bị thiếu, thứ tự khởi động và trạng thái dữ liệu thực tế.

### 15.1. Các loại diễn tập

- **Tabletop:** đi qua dependency graph và quyết định, không thay đổi hệ thống.
- **Restore test:** khôi phục backup vào môi trường cô lập và kiểm tra tính đọc được.
- **Component failover:** kiểm tra database, broker hoặc một dependency cụ thể.
- **Regional recovery:** phục hồi dịch vụ ở failure domain khác theo topology được phép.
- **Full service recovery:** thực hiện chuỗi từ hạ tầng đến ứng dụng, dữ liệu và traffic.
- **Failback exercise:** đưa workload về site chính sau khi DR site ổn định, có fencing và đối soát.

Không phải mọi bài diễn tập đều phải làm full recovery. Chia nhỏ giúp xác minh từng dependency và giảm phạm vi tác động; diễn tập end-to-end vẫn cần thiết để đo critical path và phối hợp.

### 15.2. Thu thập bằng chứng

Mỗi bước runbook cần ghi:

- Step ID và owner.
- Dependency prerequisite.
- Start/end timestamp.
- Action và kết quả.
- Readiness probe.
- Artifact/reference.
- Lỗi hoặc retry.
- Quyết định tiếp tục/dừng.
- Thay đổi thủ công và lý do.

Lưu build, config, IaC version, backup ID, key reference, database position, broker offset và transaction inventory cùng run ID.

### 15.3. Sau diễn tập

Cập nhật:

- Dependency bị thiếu hoặc phát hiện muộn.
- Bước runbook sai thứ tự.
- Thời gian thực tế khác ước lượng.
- Gate không đủ để xác định readiness.
- Backup hoặc key không truy cập được.
- Cấu hình DR bị lệch với production.
- Dữ liệu không nhất quán hoặc thiếu inventory.
- RTO/RPO không đạt và nguyên nhân trên critical path.
- Bước thủ công có thể tự động hóa.
- Quyền truy cập hoặc người phụ trách còn thiếu.

Không sửa runbook chỉ để ghi nhận diễn tập là thành công. Ghi rõ kết quả thực tế, khoảng trống và hành động cải thiện có owner.

## 16. Những sai lầm thường gặp

- **Khởi động tất cả service cùng lúc:** dependency chưa sẵn sàng làm retry storm và lỗi dây chuyền. Phục hồi theo graph và readiness gate.
- **Chỉ dựa vào sơ đồ kiến trúc:** bỏ sót secret, DNS, KMS, scheduler hoặc dependency runtime. Đối chiếu IaC, config và telemetry.
- **Quên KMS và key policy:** backup tồn tại nhưng không giải mã được. Diễn tập decrypt test trước restore.
- **Restore database trước storage/network:** database không thể truy cập tài nguyên hoặc tạo trạng thái lỗi. Chuẩn bị hạ tầng và volume trước.
- **Mở traffic khi process vừa running:** service có thể chưa ready hoặc dữ liệu chưa đúng. Dùng probe nghiệp vụ và traffic ramp.
- **Promote primary mà không fencing site cũ:** hai nơi có thể cùng nhận ghi. Xác minh quyền ghi duy nhất.
- **Restore offset không cùng điểm với database:** consumer bỏ event hoặc áp dụng lặp. Đối chiếu recovery boundary của business data và inbox/outbox.
- **Bật scheduler quá sớm:** job có thể chạy trùng ở hai site. Kiểm tra lease, job history và idempotency.
- **Warm cache đồng loạt:** tạo cache stampede và làm database quá tải. Warm-up theo tốc độ kiểm soát.
- **Coi backup thành công là DR thành công:** chưa chứng minh restore, key, config, network và ứng dụng. Thực hiện restore end-to-end.
- **Không tính critical path:** tối ưu bước không ảnh hưởng RTO. Đo dependency timing và song song hóa an toàn.
- **Không đối soát sau phục hồi:** service trả response nhưng giao dịch có thể thiếu/trùng. Kiểm tra invariant và transaction inventory.
- **Không ghi trạng thái fully recovered:** backlog hoặc replica lag còn tồn tại. Theo dõi đến khi mọi tiêu chí cuối đạt.

## 17. Checklist xác nhận phục hồi đúng dependency

- [ ] Dependency graph được lập từ kiến trúc, IaC, runtime config và telemetry.
- [ ] Hard, conditional, degraded-mode và operational dependency được phân loại.
- [ ] Dependency vòng và bootstrap path đã được giải quyết.
- [ ] Account/control plane, identity và quyền operator sẵn sàng.
- [ ] Network, route, firewall, DNS và endpoint được kiểm tra.
- [ ] KMS, key policy, certificate và secret có thể sử dụng đúng quyền.
- [ ] Storage, backup catalog, snapshot và checksum hợp lệ.
- [ ] Database restore, log replay, primary và replica position được xác minh.
- [ ] Broker, topic, offset, consumer group và retention được khôi phục.
- [ ] Cấu hình đúng version, endpoint, feature flag và environment.
- [ ] Service khởi động theo dependency và readiness gate.
- [ ] Consumer/scheduler được bật có kiểm soát, tránh replay hoặc job trùng.
- [ ] Cache/search projection được rebuild hoặc đánh dấu degraded rõ ràng.
- [ ] Site cũ được fencing trước khi site DR nhận ghi.
- [ ] Acknowledged writes, transaction, event và object được đối soát.
- [ ] RTO, RPO, service restored và fully recovered có timestamp/bằng chứng.
- [ ] Traffic ramp-up và stop condition được xác định.
- [ ] Evidence bundle, run ID, owner và các khoảng trống được lưu.
- [ ] Runbook được cập nhật từ kết quả diễn tập.

Khôi phục thảm họa thành công phụ thuộc vào việc đưa các thành phần trở lại đúng thứ tự và đúng trạng thái. Khi dependency graph đầy đủ, bootstrap path rõ, hạ tầng và quyền truy cập được chuẩn bị trước, dữ liệu được restore theo recovery point nhất quán, cấu hình trỏ đúng topology DR và ứng dụng chỉ nhận traffic sau readiness gate, nhóm có thể giảm lỗi dây chuyền và chứng minh kết quả theo RTO/RPO.
