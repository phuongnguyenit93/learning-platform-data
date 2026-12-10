# Thứ tự đưa các thành phần trở lại hoạt động

## Mục tiêu bài học

Trong kiểm thử độ tin cậy (VALIDATION_TESTING_TYPE_RELIABILITY_TEST), một hệ thống sau thảm họa không thể được xem là phục hồi chỉ vì các máy chủ đã khởi động hoặc mọi container đều ở trạng thái running. Các thành phần thường phụ thuộc lẫn nhau: mạng và DNS cần có trước khi dịch vụ kết nối; hệ thống định danh và secrets cần sẵn sàng trước khi ứng dụng xác thực; storage và database cần được phục hồi trước các dịch vụ đọc/ghi dữ liệu; message broker cần có trạng thái và offset phù hợp trước khi consumer xử lý sự kiện; cuối cùng ingress và worker mới được mở theo từng giai đoạn.

Bài học này hướng dẫn cách xác định và kiểm thử thứ tự đưa các thành phần trở lại hoạt động sau sự cố diện rộng. Trọng tâm là xây dựng dependency graph, xác định lớp nền tảng và dịch vụ cốt lõi, chọn recovery point tương thích, đặt điều kiện cho từng giai đoạn, kiểm soát traffic và background processing, rồi chứng minh hành trình nghiệp vụ đã phục hồi theo RTO/RPO.

Sau bài học, bạn có thể:

- Lập bản đồ phụ thuộc giữa hạ tầng, control plane, dữ liệu, nền tảng dùng chung và ứng dụng.
- Xác định thành phần phải phục hồi trước, thành phần có thể phục hồi song song và thành phần cần trì hoãn.
- Xây dựng recovery dependency graph và thứ tự khởi động có thể kiểm chứng.
- Phân biệt trạng thái process running, service ready, data consistent và business service restored.
- Đặt recovery gate trước khi mở traffic, consumer, scheduler hoặc tích hợp bên ngoài.
- Tránh split brain, replay sai thứ tự, event storm, cache stale và side effect trùng.
- Thiết kế kịch bản kiểm thử thứ tự phục hồi, failover và failback.
- Đo RTO/RPO theo từng dịch vụ và toàn bộ hành trình nghiệp vụ, lưu bằng chứng phục hồi.

## 1. Vì sao thứ tự phục hồi quyết định kết quả?

Một hệ thống phân tán có nhiều lớp phụ thuộc. Nếu đưa một thành phần hoạt động trước khi dependency của nó sẵn sàng, thành phần đó có thể khởi động thất bại, ghi dữ liệu vào nguồn sai, xử lý sự kiện không đúng thứ tự hoặc tạo tải lớn lên một dịch vụ đang phục hồi.

Ví dụ, sau khi một vùng triển khai bị mất:

- Ứng dụng có thể khởi động nhưng không phân giải được DNS của database.
- Database có thể chạy nhưng volume chưa được gắn đúng hoặc recovery log chưa replay xong.
- Message broker có thể nhận kết nối nhưng topic, partition hoặc offset chưa được khôi phục.
- Consumer có thể chạy trước khi database và broker đạt cùng recovery point, dẫn đến ghi trùng hoặc bỏ sót.
- Ingress có thể mở traffic khi chỉ một phần replica đã sẵn sàng.
- Scheduler có thể phát lại các công việc hết hạn trong nhiều giờ, tạo burst và làm quá tải hệ thống.
- Cache có thể chứa dữ liệu từ trước thảm họa và ghi đè hoặc che khuất trạng thái mới khôi phục.
- Dịch vụ thanh toán hoặc gửi thông báo có thể thực hiện side effect lần nữa nếu không đối soát giao dịch chưa rõ.

Vì vậy, thứ tự phục hồi không chỉ là danh sách lệnh khởi động. Đó là kế hoạch điều phối trạng thái, dữ liệu, lưu lượng và side effect theo các điều kiện phụ thuộc.

### 1.1 Bốn trạng thái không nên nhầm lẫn

| Trạng thái | Ý nghĩa | Bằng chứng |
|---|---|---|
| Process running | Tiến trình hoặc container đã chạy | Process status, container state |
| Service ready | Dịch vụ có thể nhận loại request đã định | Readiness probe, dependency check |
| Data consistent | Dữ liệu đã được phục hồi đến recovery point và vượt qua kiểm tra | WAL/LSN, manifest, checksum, consistency check |
| Business service restored | Hành trình nghiệp vụ thực hiện đúng và đạt tiêu chí phục vụ | Smoke test, SLI/SLO, transaction reconciliation |

Một service có thể chạy nhưng chưa ready. Một database có thể ready cho kết nối đọc nhưng chưa được phép nhận ghi. Một broker có thể nhận producer nhưng consumer vẫn phải dừng. Một ứng dụng có thể trả health check thành công nhưng thao tác đặt hàng vẫn không thể hoàn tất. Kế hoạch DR phải nêu rõ trạng thái nào được phép chuyển tiếp và bằng chứng nào cho phép chuyển.

### 1.2 Mục tiêu của thứ tự phục hồi

Một thứ tự tốt cần đáp ứng:

- Phục hồi các dependency nền trước những thành phần cần chúng.
- Bảo toàn dữ liệu và tránh ghi vào hai nguồn sự thật cùng lúc.
- Chọn đúng recovery point cho database, object storage, broker và các thành phần liên quan.
- Giới hạn tải trong giai đoạn hệ thống chưa đủ năng lực.
- Mở các hành trình ưu tiên trước, sau đó mới mở chức năng phụ.
- Cho phép kiểm tra và dừng ở từng cổng phục hồi.
- Đạt RTO mà vẫn giữ RPO và tính đúng đắn nghiệp vụ.

Thứ tự cần phản ánh kiến trúc thực tế. Không có một trình tự cố định phù hợp mọi hệ thống; dependency graph và điều kiện phục hồi mới là cơ sở quyết định.

## 2. Lập bản đồ thành phần và dependency graph

Trước khi xác định thứ tự, hãy liệt kê thành phần và các quan hệ cần thiết để chúng hoạt động.

Một hệ thống thường có các nhóm sau:

| Nhóm | Thành phần điển hình | Vai trò trong phục hồi |
|---|---|---|
| Hạ tầng nền | Compute, storage, network, firewall, load balancer | Cung cấp tài nguyên và đường kết nối |
| Control plane | Cluster control plane, orchestration, service discovery | Điều phối workload và định vị dịch vụ |
| Network naming | DNS, routing, certificates, ingress network | Cho phép các thành phần tìm và xác thực lẫn nhau |
| Identity and access | IAM, identity provider, KMS, secrets | Cấp quyền và giải mã dữ liệu |
| Data foundation | Persistent volume, database, object storage | Khôi phục nguồn dữ liệu chính |
| Messaging | Message broker, event log, schema registry | Khôi phục luồng sự kiện và vị trí xử lý |
| Shared platform | Config service, API gateway, observability, feature flags | Cung cấp năng lực dùng chung |
| Core application | Authentication-facing APIs, order, account, inventory | Phục hồi hành trình nghiệp vụ cốt lõi |
| Derived services | Search, cache, analytics, recommendation | Tái tạo hoặc đồng bộ dữ liệu dẫn xuất |
| Background processing | Consumers, workers, schedulers, batch jobs | Tiếp tục công việc bất đồng bộ |
| External integrations | Payment, shipping, email, partner APIs | Đồng bộ với hệ thống ngoài |
| User entry points | Public DNS, CDN, ingress, web/mobile backend | Đưa người dùng vào dịch vụ đã sẵn sàng |

### 2.1 Vẽ quan hệ phụ thuộc

Dependency graph biểu diễn một thành phần cần thành phần nào trước khi có thể phục hồi an toàn. Mũi tên đi từ prerequisite đến thành phần phụ thuộc.

Ví dụ:

~~~mermaid
flowchart TD
    A[Compute, network, storage] --> B[Cluster control plane]
    A --> C[DNS, routing, certificates]
    B --> D[Secrets and identity]
    C --> D
    A --> E[Persistent volumes]
    D --> F[Database recovery]
    E --> F
    D --> G[Object storage recovery]
    F --> H[Message broker and event state]
    G --> I[Core application services]
    F --> I
    H --> I
    C --> I
    I --> J[Search and cache rebuild]
    H --> K[Consumers and background workers]
    I --> K
    I --> L[Ingress and user traffic]
    J --> L
    K --> M[Full business processing]
~~~

Đây là ví dụ đơn giản. Trong hệ thống thực, có thể có nhiều nhánh chạy song song, dependency vòng hoặc thành phần dùng chung. Hãy xác định chính xác điều kiện cần thiết thay vì chỉ ghi “khởi động A trước B”.

### 2.2 Phân loại dependency

Có thể chia quan hệ thành các loại:

- **Hard dependency:** thành phần không thể hoạt động đúng nếu dependency chưa sẵn sàng. Ví dụ, order service cần database để đọc/ghi trạng thái đơn.
- **Readiness dependency:** tiến trình có thể chạy nhưng chưa được phép nhận traffic đến khi dependency đạt điều kiện.
- **Soft dependency:** chức năng có thể suy giảm hoặc dùng fallback khi dependency thiếu. Ví dụ, recommendation service không bắt buộc cho đặt hàng.
- **Recovery dependency:** cần cho thao tác phục hồi nhưng không nhất thiết cần cho hoạt động bình thường. Ví dụ, backup catalog hoặc key management phục vụ restore.
- **Operational dependency:** cần để quan sát và điều phối an toàn, như monitoring, log collection, alerting và access control.
- **External dependency:** nằm ngoài quyền điều khiển trực tiếp và cần kiểm tra trạng thái trước khi bật tích hợp.

Không nên biến mọi dependency thành hard dependency. Điều đó có thể khiến toàn bộ hệ thống chờ một chức năng phụ. Ngược lại, phân loại một dependency bắt buộc thành soft có thể làm ứng dụng khởi động nhưng gây hỏng dữ liệu.

### 2.3 Ghi điều kiện sẵn sàng

Với mỗi thành phần, ghi rõ:

- dependency bắt buộc;
- trạng thái cần đạt;
- dữ liệu hoặc checkpoint cần xác minh;
- phép health/readiness check;
- tải tối đa ban đầu;
- hành động khi gate không đạt;
- người hoặc vai trò được phép xác nhận.

Ví dụ, database không chỉ cần process running. Điều kiện có thể gồm volume đúng identity, recovery hoàn tất, WAL replay đến marker đã chọn, không còn trạng thái recovery bất thường, read/write probe thành công và replication policy được thỏa mãn.

## 3. Xác định ưu tiên và recovery tier

Không phải mọi thành phần đều có cùng mức ưu tiên. Chọn thứ tự dựa trên giá trị nghiệp vụ, phụ thuộc kỹ thuật, RTO/RPO và khả năng phục hồi.

### 3.1 Phân loại theo tier

Một mô hình tham khảo:

| Tier | Mục tiêu | Ví dụ |
|---|---|---|
| Tier 0 — Recovery foundation | Cho phép điều phối và khôi phục các lớp khác | Network, storage access, identity, KMS, control plane, DNS |
| Tier 1 — Data and transaction core | Khôi phục nguồn sự thật và khả năng ghi nhận giao dịch | Database, object storage, transaction log, broker state |
| Tier 2 — Critical business path | Khôi phục hành trình thiết yếu | Account, order, inventory, payment orchestration |
| Tier 3 — Shared and derived services | Phục hồi năng lực phụ trợ hoặc tái tạo được | Search, cache, analytics, reporting |
| Tier 4 — Deferred processing and integrations | Tiếp tục công việc nền và chức năng không thiết yếu | Bulk consumers, scheduler, email, batch, partner sync |

Tier không phải thứ tự khởi động tuyệt đối. Một hệ thống có thể cần observability từ Tier 0 để giám sát database recovery, dù observability service có một phần phụ thuộc vào database. Hãy khôi phục tối thiểu năng lực quan sát độc lập trước các thao tác có rủi ro.

### 3.2 Ưu tiên theo hành trình nghiệp vụ

Xác định các hành trình quan trọng và thành phần tối thiểu cần để hoàn thành chúng.

Ví dụ:

| Hành trình | Dependency bắt buộc | Có thể trì hoãn |
|---|---|---|
| Đăng nhập | DNS, identity, account store, secrets | Analytics, recommendation |
| Tra cứu tài khoản | Identity, database/replica hợp lệ | Search index nếu có đường đọc thay thế |
| Tạo đơn | Identity, inventory, order database, payment theo chính sách | Email, analytics, recommendation |
| Tìm kiếm | Search index và nguồn dữ liệu đồng bộ | Reporting |
| Gửi báo cáo | Data warehouse, batch worker | Public ingress cho khách hàng |

Điều này giúp phục hồi một tập chức năng có giá trị trước khi toàn bộ nền tảng đã sẵn sàng. Tuy nhiên, chỉ công bố chức năng nếu dữ liệu và dependency của hành trình đó đã vượt qua recovery gate.

### 3.3 RTO/RPO tác động đến thứ tự

Thành phần có RTO ngắn hoặc là prerequisite của nhiều dịch vụ cần được ưu tiên trong kế hoạch. Thành phần có RPO chặt cần chọn recovery point và xác minh dữ liệu trước khi mở consumer hoặc ghi mới.

Một dịch vụ có thể khởi động sớm nhưng vẫn bị giữ ở read-only nếu cần đối soát. Điều này có thể đáp ứng mục tiêu tra cứu trong khi chưa đáp ứng mục tiêu ghi. RTO cần được định nghĩa theo từng khả năng và hành trình, không chỉ theo một trạng thái chung.

## 4. Phục hồi lớp hạ tầng và control plane

Lớp nền cung cấp tài nguyên và khả năng điều phối. Nếu lớp này chưa ổn định, những dịch vụ phía trên có thể khởi động lặp, bị reschedule hoặc mất kết nối.

### 4.1 Compute, network và storage

Xác minh trước khi triển khai workload:

- compute capacity đủ cho recovery workload và dự phòng;
- network route, firewall, subnet và security policy đúng;
- persistent volume đã attach vào đúng node hoặc vùng;
- volume identity và filesystem mount đúng;
- storage class, encryption và key access sẵn sàng;
- clock synchronization đủ tin cậy cho certificate, token và log correlation;
- DNS nội bộ có thể phân giải tên dịch vụ;
- các endpoint cần thiết không trỏ về site cũ đã hỏng.

Không mở traffic công khai chỉ vì network link đã hoạt động. Cần kiểm tra đường đi đến đúng vùng phục hồi và xác minh không còn đường ghi đến primary cũ.

### 4.2 Cluster control plane và orchestration

Control plane cần đủ ổn định để scheduling, service discovery và health checks hoạt động. Xác minh:

- API/control plane sẵn sàng;
- node đủ điều kiện chạy workload;
- persistent volume claim được bind đúng;
- network plugin và service routing hoạt động;
- admission policy và secret mounting hoạt động;
- autoscaling không tạo quá nhiều workload khi capacity còn thấp;
- workload không bị restart loop do prerequisite chưa sẵn sàng.

Đối với hệ thống có nhiều cluster hoặc region, kiểm tra cluster đích có đúng cấu hình và phiên bản trước khi phục hồi ứng dụng.

### 4.3 DNS, certificates và routing

DNS và certificate thường bị quên trong DR vì ứng dụng có thể vẫn chạy nhưng client không thể kết nối hoặc xác thực TLS.

Kiểm tra:

- zone và record phục hồi đúng;
- TTL và cache DNS được tính đến trong thời gian chuyển hướng;
- internal service discovery trỏ đến endpoint phục hồi;
- certificate còn hiệu lực và SAN phù hợp hostname;
- chain và private key được nạp đúng;
- route, ingress và load balancer health check dùng đúng backend;
- không còn record trỏ nhầm về primary cũ.

DNS propagation có thể kéo dài sau khi thay đổi. Kế hoạch cần xác định thời điểm chuyển hướng và cách xác minh client thực sự kết nối site phục hồi.

## 5. Khôi phục identity, secrets và quyền truy cập

Dịch vụ có thể không đọc được backup nếu thiếu encryption key, hoặc không thể kết nối database nếu secret và certificate chưa được phục hồi.

Trước khi khôi phục dữ liệu và ứng dụng, xác minh:

- identity provider hoặc cơ chế xác thực quản trị;
- KMS/HSM và key version cần để giải mã backup;
- secrets của database, broker và ứng dụng;
- service account và workload identity;
- quyền truy cập storage và backup repository;
- certificate, token signing key và rotation state;
- audit log cho các thao tác phục hồi.

Không thay thế key hoặc secret một cách tùy tiện trong lúc restore. Key version không khớp có thể khiến backup không giải mã được; token signing key không nhất quán có thể làm session hoặc token đã phát không còn hợp lệ.

Thiết kế quyền truy cập khẩn cấp cần có kiểm soát và ghi audit. Quyền break-glass nên được thử trong diễn tập để bảo đảm người vận hành có thể phục hồi khi identity service thông thường cũng bị ảnh hưởng.

## 6. Khôi phục storage và nguồn dữ liệu chính

Data foundation thường quyết định liệu hành trình nghiệp vụ có thể mở lại hay không. Trước khi khởi động service phụ thuộc, xác minh nguồn dữ liệu và recovery point.

### 6.1 Xác minh volume và backup artifact

- Volume được gắn đúng thiết bị và vùng.
- Filesystem không ở trạng thái lỗi hoặc read-only ngoài dự kiến.
- Backup artifact đầy đủ và checksum hợp lệ.
- Manifest và encryption key có sẵn.
- Phiên bản database và schema tương thích.
- Transaction log/WAL liên tục đến recovery point.
- Snapshot thuộc recovery set phù hợp với object storage và broker nếu cần.

Không khôi phục nhiều bản backup không tương thích rồi hy vọng ứng dụng tự đồng bộ. Chọn một recovery set có manifest hoặc quy tắc replay rõ.

### 6.2 Khôi phục database

Một trình tự tham khảo:

1. Chặn ứng dụng và consumer ghi vào database.
2. Chọn backup base và recovery point theo RPO.
3. Restore data files và transaction log.
4. Replay WAL/log theo cơ chế của engine.
5. Xác minh recovery hoàn tất và database ở trạng thái dự kiến.
6. Kiểm tra schema, constraint, index và consistency.
7. Xác minh replication hoặc quyết định node nào là nguồn chính.
8. Chạy probe đọc/ghi giới hạn.
9. Chỉ mở quyền truy cập cho dịch vụ cần thiết sau khi gate đạt.

Có thể phục hồi database ở read-only trước để kiểm tra dữ liệu. Chỉ bật ghi khi đã loại trừ khả năng primary cũ vẫn nhận write hoặc dữ liệu cần đối soát.

### 6.3 Khôi phục object storage và file

Nếu database tham chiếu object, cần khôi phục object version và metadata tương ứng. Kiểm tra object key, version ID, checksum, retention và quyền truy cập. Không mở dịch vụ cho người dùng nếu các object bắt buộc của hành trình đã phục hồi chưa sẵn sàng.

### 6.4 Chọn nguồn chính và ngăn split brain

Khi primary cũ có thể còn hoạt động, phải fencing hoặc cô lập nó trước khi cho site phục hồi nhận ghi. Nếu hai site cùng chấp nhận write, dữ liệu có thể phân nhánh và khó hợp nhất.

Cần có bằng chứng:

- primary cũ đã bị ngăn nhận write;
- lease, quorum hoặc cơ chế leader election chỉ chọn một nguồn;
- endpoint ghi trỏ về đúng primary;
- replica và consumer không tự bầu nhiều leader;
- DNS và routing không phân phối write về cả hai site.

Không xem failover là hoàn tất chỉ vì endpoint mới trả lời. Cần xác minh quyền sở hữu nguồn dữ liệu và fencing.

## 7. Khôi phục message broker và trạng thái sự kiện

Message broker thường là prerequisite cho các service phát hoặc nhận sự kiện. Tuy nhiên, broker sẵn sàng không có nghĩa consumer được phép chạy ngay.

Trước khi mở broker:

- xác minh cluster metadata, topic, partition và replication;
- khôi phục event log hoặc backup phù hợp;
- xác định offset và watermark của từng consumer group;
- kiểm tra schema registry và schema version;
- xác minh retention đủ để replay phần sự kiện cần thiết;
- xác định dead-letter queue và retry topic;
- kiểm tra producer/consumer ACL và credential.

### 7.1 Phục hồi broker trước consumer

Khởi động broker và xác minh metadata trước. Sau đó, khôi phục các producer/consumer cần thiết ở trạng thái dừng hoặc paused. Chỉ mở consumer khi database và nguồn dữ liệu liên quan đã sẵn sàng tại recovery point tương thích.

Nếu consumer chạy quá sớm, nó có thể:

- ghi vào database chưa hoàn tất recovery;
- đọc event mới hơn recovery point của database;
- xử lý lại event đã commit;
- phát side effect đến hệ thống ngoài trước khi giao dịch nội bộ được đối soát.

### 7.2 Xác định offset và replay strategy

Offset có thể cần bắt đầu từ checkpoint đã ghi nhận hoặc vị trí sớm hơn để replay. Quyết định cần dựa trên trạng thái database, event archive, inbox/outbox và idempotency.

Với mỗi consumer group, ghi:

- offset hoặc watermark được chọn;
- sự kiện đã xử lý trước sự cố;
- sự kiện cần replay;
- quy tắc deduplication;
- thứ tự partition hoặc key cần bảo toàn;
- số lượng backlog dự kiến;
- tốc độ tiêu thụ an toàn.

Không đặt tất cả consumer về offset đầu hoặc latest mà không phân tích tác động nghiệp vụ. Có thể mất event hoặc tạo side effect lặp.

## 8. Khôi phục shared platform và observability

Một số dịch vụ dùng chung cần thiết để ứng dụng phục hồi đúng:

- config service và feature flag;
- service discovery;
- API gateway;
- schema registry;
- secrets/config distribution;
- logging, metrics, tracing và alerting;
- job orchestration;
- artifact/container registry.

Nên khôi phục tối thiểu observability trước khi mở các thành phần có side effect. Nếu không có log, metric hoặc trace, đội vận hành khó xác định consumer đang replay, database có lag hay request đang bị retry.

Observability có thể có dependency riêng. Ví dụ, dashboard có thể dùng database hoặc object storage. Hãy duy trì đường quan sát độc lập tối thiểu: log ra ngoài vùng bị ảnh hưởng, metric scrape từ control plane hoặc kênh alert độc lập.

Config và feature flag cần được kiểm tra theo environment. Không dùng nhầm cấu hình production cũ trỏ về primary đã mất hoặc vô tình bật toàn bộ consumer cùng lúc.

## 9. Khôi phục core application services

Sau khi hạ tầng, identity, data foundation và messaging đạt gate cần thiết, mới đưa các dịch vụ nghiệp vụ cốt lõi vào hoạt động.

### 9.1 Khởi động theo dependency graph

Một thứ tự tham khảo:

1. Dịch vụ xác thực nội bộ và account lookup.
2. Các dịch vụ dữ liệu nguồn như inventory, customer và order.
3. Dịch vụ điều phối giao dịch.
4. Dịch vụ thanh toán hoặc adapter đến nhà cung cấp.
5. API phục vụ hành trình cốt lõi.
6. Search/read model và cache nếu đã đồng bộ hoặc có fallback rõ.

Thứ tự thực tế phải theo dependency graph. Nếu order service cần inventory và payment adapter, hai dependency phải ready hoặc có chính sách degraded được phê duyệt trước khi order service nhận request.

### 9.2 Readiness gate của ứng dụng

Readiness không nên chỉ kiểm tra process hoặc port. Có thể gồm:

- cấu hình đã nạp đúng;
- secrets và certificate hợp lệ;
- database kết nối được và schema đúng;
- dependency bắt buộc trả response hợp lệ;
- migration hoặc startup task đã hoàn tất;
- message producer có thể ghi nếu hành trình cần;
- trạng thái recovery không còn bị khóa;
- capacity ban đầu phù hợp với traffic được mở.

Không nhất thiết phải gọi mọi dependency ở mỗi readiness probe. Probe quá sâu có thể tạo tải và làm một dependency chậm khiến mọi pod đồng loạt bị đánh dấu not ready. Hãy phân biệt startup, liveness và readiness, chọn check ổn định và có timeout nhỏ.

### 9.3 Mở traffic theo đợt

Khi core service ready, không mở toàn bộ traffic ngay. Có thể:

1. Chạy synthetic transaction nội bộ.
2. Mở traffic cho nhóm người dùng hoặc tỷ lệ nhỏ.
3. Theo dõi error rate, latency, database load và queue.
4. Tăng dần tỷ lệ nếu gate tiếp tục đạt.
5. Dừng tăng hoặc rollback routing nếu chỉ số vượt ngưỡng.

Traffic ramp giúp tránh tạo tải lớn khi cache còn lạnh, replica chưa bắt kịp hoặc connection pool vừa khởi động.

## 10. Khôi phục cache, search và read model

Cache, search index và read model thường là dữ liệu dẫn xuất. Chúng có thể được restore từ snapshot hoặc tái tạo từ nguồn chính. Thứ tự phụ thuộc vào thời gian rebuild và yêu cầu RTO.

### 10.1 Cache

Không nên tự động đưa cache cũ trở lại phục vụ nếu dữ liệu có thể mới hơn database đã khôi phục. Cần xác định:

- cache snapshot thuộc recovery point nào;
- key có version hoặc TTL không;
- cache có chứa trạng thái session hoặc lock không;
- dữ liệu có thể rebuild từ nguồn chính không;
- có cần invalidate toàn bộ hoặc theo namespace không;
- warm-up có tạo tải lớn lên database không.

Với dữ liệu nhạy cảm như số dư hoặc tồn kho, cache stale có thể gây quyết định sai. Có thể mở chức năng đọc khác trước và giữ thao tác ghi/đặt hàng chờ đến khi cache đồng bộ.

### 10.2 Search index và read model

Nếu index là dữ liệu dẫn xuất, có thể rebuild từ database và event log. Trước khi mở tìm kiếm:

- xác định watermark đã index;
- xác minh schema/mapping;
- so sánh document count và checksum/sample;
- replay event từ watermark tương thích;
- kiểm tra không có document mới hơn recovery point;
- đo tốc độ rebuild và ảnh hưởng lên nguồn chính.

Nếu rebuild lâu, có thể mở các hành trình không phụ thuộc search trước. Khi search hoạt động ở chế độ degraded, giao diện phải thể hiện giới hạn dữ liệu.

### 10.3 Analytics và reporting

Analytics thường không phải prerequisite để xử lý giao dịch. Có thể trì hoãn ingestion hoặc rebuild sau khi core path ổn định. Tuy nhiên, phải giữ event archive và watermark để không mất dữ liệu phân tích. Tránh cho batch analytics cạnh tranh I/O với database đang phục hồi.

## 11. Khôi phục consumer, worker và scheduler

Background processing có thể tạo tải lớn và side effect. Vì vậy, đây thường là nhóm cần bật có kiểm soát sau khi core service và dữ liệu đã ổn định.

### 11.1 Consumer

Trước khi mở consumer:

- database đích đã sẵn sàng và ở recovery point tương thích;
- broker metadata và offset đã được xác minh;
- idempotency/inbox/deduplication hoạt động;
- downstream dependency đã ready hoặc có retry policy;
- concurrency và rate limit ban đầu thấp;
- dead-letter và poison message được kiểm soát.

Bật từng consumer group theo ưu tiên. Theo dõi backlog, oldest message age, processing rate, error rate và side effect. Tăng concurrency theo từng đợt thay vì bật tất cả cùng lúc.

### 11.2 Worker và batch job

Worker có thể xử lý file, email, thanh toán hoặc đồng bộ dữ liệu. Kiểm tra trạng thái job trước khi resume:

- job đang chạy tại thời điểm sự cố;
- job đã commit nhưng chưa ghi nhận hoàn tất;
- job có thể chạy lại an toàn hay cần resume từ checkpoint;
- lock hoặc lease cũ còn tồn tại không;
- output đã tạo có cần kiểm tra trùng không.

Batch không idempotent cần checkpoint và reconciliation. Không khởi động lại toàn bộ batch từ đầu nếu nó đã tạo side effect một phần.

### 11.3 Scheduler và công việc quá hạn

Sau một khoảng downtime, scheduler có thể có nhiều lịch đã đến hạn. Nếu tất cả được chạy ngay, hệ thống có thể tạo burst.

Quy định rõ:

- lịch nào cần catch-up;
- lịch nào bỏ qua nếu quá hạn;
- lịch nào chỉ chạy một lần;
- lịch nào cần coalesce nhiều lần thành một;
- concurrency và rate limit;
- thứ tự ưu tiên;
- giới hạn backlog;
- thời điểm mở scheduler bình thường.

Không bật scheduler cùng lúc với tất cả consumer nếu database và downstream vẫn đang phục hồi.

## 12. Khôi phục external integrations

Các dịch vụ ngoài có thể không bị thảm họa cùng site nhưng trạng thái giao dịch của chúng vẫn tiếp tục thay đổi. Ví dụ, nhà cung cấp thanh toán có thể đã xác nhận giao dịch trong lúc hệ thống nội bộ offline.

Trước khi bật tích hợp:

- xác minh endpoint và credential;
- kiểm tra quota và rate limit;
- xác định external transaction ID chưa đối soát;
- lấy trạng thái giao dịch theo API hoặc báo cáo đối tác;
- xác định webhook/callback đã được gửi và lưu trữ;
- bảo đảm idempotency key và deduplication hoạt động;
- bắt đầu với lưu lượng thấp.

Không phát lại mọi request chưa có response như thể chúng chưa từng xảy ra. Một request có thể đã được nhà cung cấp xử lý. Đưa các giao dịch UNKNOWN vào reconciliation trước khi cho phép retry tạo side effect.

Email, notification hoặc analytics có thể được mở sau core path. Payment, inventory reservation và shipping có thể là dependency quan trọng hơn, tùy hành trình.

## 13. Recovery gate và tiêu chí chuyển giai đoạn

Mỗi giai đoạn cần có gate rõ ràng. Gate là điều kiện phải đạt trước khi chuyển sang giai đoạn kế tiếp.

| Gate | Điều kiện | Bằng chứng |
|---|---|---|
| G0 — Environment isolated | Site cũ được fencing; vùng phục hồi đúng identity | Routing, leader/quorum, storage identity |
| G1 — Foundation ready | Compute, network, storage, control plane, DNS hoạt động | Health checks và kết nối kiểm tra |
| G2 — Access ready | Identity, KMS, secrets và certificates hợp lệ | Auth probe, decrypt test, audit |
| G3 — Data ready | Database/object store phục hồi đúng recovery set | WAL/LSN, checksum, constraint, manifest |
| G4 — Messaging ready | Broker, topic, schema và offset được xác minh | Broker health, offset manifest |
| G5 — Core services ready | Dịch vụ cốt lõi qua readiness và synthetic test | API probes, transaction test |
| G6 — Controlled traffic | Traffic ramp đạt error/latency/capacity threshold | SLI, load, pool và queue |
| G7 — Background processing ready | Consumer, worker và scheduler chạy theo ngân sách | Backlog, deduplication, job checkpoint |
| G8 — Business restored | Hành trình ưu tiên hoàn tất đúng | End-to-end transaction, reconciliation, RTO |

Không bỏ qua gate chỉ vì thời gian RTO đang gần hết. Nếu gate chưa đạt, cần công bố rõ chức năng nào chưa phục hồi và áp dụng degraded mode theo chính sách.

### 13.1 Quyền xác nhận gate

Ghi rõ vai trò chịu trách nhiệm:

- Infrastructure owner xác nhận network, compute và storage.
- Database owner xác nhận recovery point và consistency.
- Platform owner xác nhận control plane, identity, broker và observability.
- Application owner xác nhận readiness và hành trình nghiệp vụ.
- Incident commander hoặc người được phân quyền xác nhận mở traffic theo từng giai đoạn.

Không để một health check tự động duy nhất mở toàn bộ hệ thống mà không xét điều kiện dữ liệu và side effect.

## 14. Kiểm soát traffic và tránh phục hồi gây quá tải

Sau thảm họa, hệ thống có thể bắt đầu với cache lạnh, connection pool rỗng, replica lag, backlog lớn và downstream chưa đạt năng lực bình thường.

Các biện pháp cần cân nhắc:

- mở traffic theo tỷ lệ;
- ưu tiên hành trình quan trọng;
- giới hạn request rate;
- giới hạn consumer concurrency;
- bật bulkhead và circuit breaker;
- làm nóng cache có kiểm soát;
- trì hoãn batch và báo cáo;
- áp backpressure khi queue tăng;
- theo dõi capacity theo node và vùng;
- giữ một phần tài nguyên dự phòng cho recovery và reconciliation.

### 14.1 Tránh retry storm

Khi dịch vụ phục hồi, nhiều client có thể đồng loạt retry. Dùng exponential backoff, jitter, retry budget và rate limiting. Nếu có Retry-After, client cần tuân thủ. Không mở circuit breaker hoặc tăng concurrency đồng loạt khi dependency mới phục hồi.

### 14.2 Tránh event storm

Consumer backlog có thể rất lớn. Tính tốc độ tiêu thụ an toàn dựa trên năng lực database và downstream. Tách topic hoặc nhóm ưu tiên nếu cần. Theo dõi tuổi message lâu nhất, không chỉ tổng số lượng.

### 14.3 Tránh cache stampede

Nếu cache bị xóa hoặc hết hạn đồng loạt, nhiều request có thể cùng tải dữ liệu từ database. Dùng warm-up, request coalescing, TTL jitter và rate limit cho cache miss. Không để warm-up cạnh tranh với transaction recovery.

## 15. Kiểm thử thứ tự phục hồi

Một bài kiểm thử DR cần chứng minh thứ tự được thực thi và mỗi gate ngăn chuyển giai đoạn khi điều kiện chưa đạt.

### 15.1 Kiểm thử prerequisite chưa sẵn sàng

Chọn một prerequisite như database hoặc KMS. Giữ nó chưa sẵn sàng và khởi động service phụ thuộc. Xác minh:

- service không nhận traffic sớm;
- readiness phản ánh đúng dependency;
- retry khởi động có backoff;
- không tạo log storm hoặc restart loop;
- khi prerequisite ready, service chuyển trạng thái đúng;
- không cần thao tác thủ công ngoài runbook nếu không được quy định.

### 15.2 Kiểm thử sai thứ tự

Ví dụ, cố tình cho consumer chạy trước khi database recovery hoàn tất trong môi trường thử. Hệ thống cần chặn consumer hoặc từ chối chuyển gate. Xác minh không có event bị ghi vào database sai recovery point và không có side effect bên ngoài.

Các trường hợp khác:

- mở ingress trước khi core API ready;
- bật scheduler trước khi reconciliation hoàn tất;
- khởi động search trước khi data source được xác minh;
- mở producer trước khi broker metadata sẵn sàng;
- cho site mới nhận write khi site cũ chưa bị fencing.

### 15.3 Kiểm thử thành phần phục hồi chậm

Làm một dependency phục hồi chậm hơn dự kiến. Xác minh các nhánh độc lập vẫn có thể tiến triển, còn nhánh phụ thuộc chờ đúng gate. Không để một thành phần không thiết yếu chặn toàn bộ recovery plan.

### 15.4 Kiểm thử failover và split brain

Mô phỏng mất kết nối giữa primary và site phục hồi. Xác minh chỉ một node được quyền nhận write. Kiểm tra lease, quorum, fencing token hoặc cơ chế leader election theo thiết kế. Sau khi kết nối trở lại, xác minh node cũ không tự nhận lại vai trò primary và dữ liệu được đối soát trước khi tái gia nhập.

### 15.5 Kiểm thử rollback giai đoạn

Nếu traffic ramp làm error rate hoặc latency vượt ngưỡng, kế hoạch cần có cách dừng tăng traffic hoặc chuyển về trạng thái hạn chế. Kiểm tra thao tác rollback không làm mất transaction đã nhận và không tạo hai endpoint ghi đồng thời.

## 16. Ví dụ tổng hợp: khôi phục nền tảng đặt hàng ở site dự phòng

Giả sử site chính bị mất khả năng phục vụ. Site dự phòng có bản backup database, object storage và broker. Mục tiêu là khôi phục tra cứu tài khoản và tạo đơn trong giới hạn RTO/RPO đã thống nhất.

### Giai đoạn A — Cô lập và nền tảng

1. Xác nhận sự cố và chọn site phục hồi.
2. Fencing site cũ để ngăn write song song.
3. Kiểm tra compute, network, firewall, storage và cluster control plane.
4. Khôi phục DNS nội bộ, service discovery và certificates.
5. Khôi phục identity, KMS và secrets.
6. Khởi động observability tối thiểu để ghi log và metric từ xa.

**Gate A:** site mới có tài nguyên đúng, volume đúng identity, truy cập quản trị và quan sát hoạt động; site cũ không thể nhận write.

### Giai đoạn B — Dữ liệu và messaging

1. Chọn recovery set theo manifest.
2. Restore database và replay transaction log đến recovery point.
3. Restore object storage theo version và checksum.
4. Kiểm tra constraint, index, transaction ID và bất biến nghiệp vụ.
5. Khởi động broker và khôi phục topic, schema, partition, offset.
6. Giữ consumer ở trạng thái paused.
7. Xác minh database và broker có checkpoint tương thích.

**Gate B:** dữ liệu nguồn nhất quán, broker có metadata và offset được xác minh, giao dịch chưa rõ được liệt kê để đối soát.

### Giai đoạn C — Core services

1. Khởi động account và identity-facing APIs.
2. Khởi động inventory và order services.
3. Khởi động payment adapter nhưng giữ thao tác ghi ở chế độ kiểm soát.
4. Chạy synthetic read và transaction test trong phạm vi nội bộ.
5. Xác minh đơn, tồn kho và payment status không mâu thuẫn.

**Gate C:** hành trình tra cứu và tạo đơn thử đạt tiêu chí; không có side effect trùng; API readiness và SLI đạt ngưỡng mở traffic ban đầu.

### Giai đoạn D — Traffic và chức năng phụ

1. Chuyển một tỷ lệ nhỏ traffic đến site phục hồi.
2. Theo dõi latency, error rate, database connections và queue.
3. Tăng traffic theo các mốc đã định.
4. Khởi động search rebuild và cache warm-up có giới hạn.
5. Bật consumer ưu tiên theo từng nhóm.
6. Đối soát payment và các external transaction chưa rõ.
7. Bật email, analytics, reporting và scheduler theo ngân sách.

**Gate D:** các hành trình ưu tiên ổn định; backlog giảm theo tốc độ dự kiến; downstream không quá tải; chức năng phụ được mở theo thứ tự và có trạng thái rõ.

### Giai đoạn E — Hoàn tất phục hồi

1. Chạy end-to-end test cho các hành trình ưu tiên.
2. Đối soát giao dịch trước, trong và sau sự cố.
3. Xác minh RPO/RTO thực tế.
4. Kiểm tra backup mới tại site phục hồi.
5. Cập nhật trạng thái dịch vụ và giới hạn còn lại.
6. Lập kế hoạch failback riêng sau khi site chính được kiểm tra.

Không tự động failback ngay khi site chính hoạt động lại. Failback là một chuyển đổi dữ liệu và quyền sở hữu khác, cần đồng bộ, fencing và kiểm thử riêng.

## 17. Failback và tái gia nhập site cũ

Failback đưa workload trở lại site chính hoặc chuyển nguồn chính sang một site khác sau khi sự cố được xử lý. Đây không đơn giản là đảo ngược thứ tự startup.

Trước failback:

- xác minh nguyên nhân sự cố tại site cũ đã được xử lý;
- kiểm tra storage, network, control plane và identity;
- xác định dữ liệu mới phát sinh tại site phục hồi;
- đồng bộ dữ liệu về site đích theo quy trình;
- xác minh log position, replication lag và consistency;
- xác định thời điểm ngừng hoặc hạn chế write;
- chuẩn bị fencing và chuyển quyền primary;
- kiểm tra DNS, routing và cache;
- chuẩn bị rollback nếu gate không đạt.

Sau failback, xác minh chỉ một nguồn nhận write, consumer không xử lý lại event đã hoàn tất và các tác vụ nền tiếp tục từ checkpoint hợp lệ. Đo thời gian gián đoạn và đối soát transaction ở cả hai phía.

## 18. Đo RTO, RPO và bằng chứng theo giai đoạn

RTO/RPO cần được đo ở cấp thành phần và cấp hành trình. Một database có thể đạt RTO nhưng hệ thống vẫn chưa phục vụ được vì identity hoặc broker chưa sẵn sàng.

### 18.1 RTO theo mốc

Ghi thời điểm:

- phát hiện sự cố;
- quyết định chuyển site;
- fencing site cũ;
- hạ tầng sẵn sàng;
- identity/KMS sẵn sàng;
- database recovery hoàn tất;
- broker sẵn sàng;
- core services ready;
- traffic đầu tiên được mở;
- hành trình nghiệp vụ đầu tiên thành công;
- SLI trở lại ngưỡng mục tiêu.

RTO nghiệp vụ nên được đo đến khi hành trình ưu tiên đạt điều kiện phục vụ, không chỉ đến khi process chạy hoặc endpoint health trả 200.

### 18.2 RPO theo dữ liệu

Ghi:

- recovery point được chọn;
- transaction cuối cùng được xác nhận trước sự cố;
- transaction cuối cùng có mặt sau restore;
- event offset và watermark;
- object version/checksum;
- giao dịch cần đối soát;
- dữ liệu bị thiếu hoặc phải tái tạo.

RPO có thể khác nhau giữa database, object storage, broker và external provider. Cần đánh giá cả consistency giữa chúng.

### 18.3 Bằng chứng bắt buộc

Một hồ sơ phục hồi nên lưu:

- dependency graph và recovery plan version;
- danh sách component, owner và tier;
- thời điểm bắt đầu/kết thúc từng bước;
- recovery gate và người xác nhận;
- backup manifest, LSN, offset, version và watermark;
- fencing/leader/quorum evidence;
- readiness, health và synthetic test;
- traffic ramp, rate limit và consumer concurrency;
- queue backlog, oldest age và retry metrics;
- transaction reconciliation;
- RTO/RPO thực tế và giới hạn còn lại.

### 18.4 Bảng báo cáo gate

| Giai đoạn | Bắt đầu/kết thúc | Gate | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| Foundation | Timestamp | Network/storage/control plane | Health và volume identity | Pass/Fail |
| Access | Timestamp | Identity/KMS/secrets | Auth/decrypt probe | Pass/Fail |
| Data | Timestamp | Recovery point và consistency | Manifest, LSN, checksum | Pass/Fail |
| Messaging | Timestamp | Topic/offset/schema | Broker validation | Pass/Fail |
| Core services | Timestamp | Readiness và synthetic flow | API/transaction evidence | Pass/Fail |
| Traffic | Timestamp | Error/latency/capacity | SLI và traffic ramp | Pass/Fail |
| Background | Timestamp | Replay và backlog | Consumer/job metrics | Pass/Fail |
| Business restored | Timestamp | Hành trình đạt SLO | E2E và reconciliation | Pass/Fail |

## 19. Sai lầm thường gặp

- **Khởi động mọi thành phần cùng lúc:** dependency chưa sẵn sàng gây restart loop, retry storm và dữ liệu sai. Dùng dependency graph và recovery gate.
- **Coi process running là phục hồi:** process có thể chưa đọc được dữ liệu hoặc chưa đạt business readiness. Kiểm tra theo từng lớp.
- **Mở ingress trước core service:** người dùng tạo tải lên endpoint chưa sẵn sàng. Dùng traffic ramp sau synthetic test.
- **Bật consumer quá sớm:** event được xử lý trên database hoặc recovery point chưa đúng. Giữ consumer paused đến khi gate đạt.
- **Bật scheduler cùng lúc:** job quá hạn tạo burst và side effect trùng. Catch-up theo ưu tiên và concurrency limit.
- **Bỏ qua fencing:** primary cũ và site mới cùng nhận write. Chứng minh chỉ một nguồn có quyền ghi.
- **Dùng offset latest hoặc earliest tùy tiện:** có thể mất hoặc phát lại event. Chọn offset theo checkpoint và reconciliation.
- **Khôi phục cache cũ mà không kiểm tra freshness:** dữ liệu stale có thể làm sai quyết định. Invalidate hoặc rebuild theo nguồn chính.
- **Mở toàn bộ traffic ngay:** cache lạnh và replica lag làm hệ thống quá tải. Tăng traffic theo đợt.
- **Không có observability độc lập:** không thể xác minh gate và tiến trình phục hồi. Chuẩn bị log/metric ngoài phạm vi sự cố.
- **Coi failback là đảo ngược startup:** dữ liệu và quyền primary đã thay đổi. Lập kế hoạch đồng bộ và fencing riêng.
- **Đo RTO đến lúc máy chủ chạy:** hành trình nghiệp vụ có thể vẫn lỗi. Đo đến khi SLI và transaction test đạt.
- **Không đối soát external side effect:** giao dịch đã xử lý ở nhà cung cấp có thể bị gửi lại. Reconcile trước khi retry.
- **Không thử thứ tự sai:** runbook có thể không ngăn được operator bật sai thành phần. Kiểm thử negative gate trong diễn tập.

## 20. Checklist hoàn tất

Trước khi kết luận thứ tự phục hồi đã được kiểm chứng, hãy xác nhận:

- [ ] Đã lập dependency graph cho hạ tầng, control plane, identity, data, messaging và ứng dụng.
- [ ] Mỗi dependency được phân loại hard, soft, readiness, recovery, operational hoặc external.
- [ ] Có recovery tier và ưu tiên theo hành trình nghiệp vụ.
- [ ] Có điều kiện ready và bằng chứng cho từng thành phần.
- [ ] Site cũ được fencing trước khi site mới nhận write.
- [ ] Network, storage, DNS, certificates, KMS và secrets được xác minh.
- [ ] Database, object storage và broker phục hồi đến recovery point tương thích.
- [ ] Consumer, worker và scheduler được giữ dừng cho đến khi dependency và dữ liệu sẵn sàng.
- [ ] Cache, search và read model được rebuild hoặc xác minh freshness.
- [ ] Traffic được mở theo đợt với giới hạn tải và điều kiện dừng.
- [ ] Retry storm, event storm, cache stampede và backlog được kiểm soát.
- [ ] External transaction và side effect chưa rõ được đối soát trước khi retry.
- [ ] Đã kiểm thử prerequisite chưa sẵn sàng và trường hợp khởi động sai thứ tự.
- [ ] Đã kiểm thử failover, fencing, split brain prevention và failback.
- [ ] RTO/RPO được đo ở cấp component và business journey.
- [ ] Báo cáo lưu gate, timeline, manifest, offset, transaction và SLI/SLO evidence.

## Kết luận

Thứ tự đưa các thành phần trở lại hoạt động phải xuất phát từ dependency graph, recovery point và điều kiện nghiệp vụ. Hạ tầng, quyền truy cập và nguồn dữ liệu cần sẵn sàng trước các dịch vụ phụ thuộc; broker cần được xác minh trước consumer; core services cần qua readiness và synthetic test trước khi mở traffic; worker, scheduler và tích hợp ngoài cần được bật theo giới hạn để tránh tạo tải hoặc side effect trùng. Khi mỗi giai đoạn có recovery gate, fencing, đối soát và bằng chứng RTO/RPO, đội vận hành có thể phục hồi có kiểm soát và chứng minh các hành trình quan trọng đã hoạt động đúng.

