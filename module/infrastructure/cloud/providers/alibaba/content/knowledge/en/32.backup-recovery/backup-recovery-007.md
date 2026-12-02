# Bản sao lưu khác region và giới hạn băng thông sao chép

Một hệ thống **Spring Boot** xử lý đơn hàng trên Alibaba Cloud có thể hoạt động tốt trong một Availability Zone (AZ), có RDS High-availability, OSS và ECS snapshots mỗi ngày. Tuy nhiên, khi cả **Region nguồn** gặp sự cố hoặc một thao tác xóa nhầm lan sang bản sao đồng bộ, doanh nghiệp có thể phát hiện rằng dữ liệu quan trọng **không tồn tại ở Region khôi phục** hoặc đã có nhưng quá cũ. Trường hợp khác: backup có dung lượng 500 GiB, đường sao chép chỉ đạt 200 Mbit/s ở hiệu suất thực tế 70%; để chuyển xong lần đầu có thể mất khoảng **8,5 giờ**. Nếu người vận hành hứa RPO 15 phút trong khi dữ liệu còn đang xếp hàng sao chép nhiều giờ, thiết kế chưa đáp ứng mục tiêu.

Bài học thuộc chương **Sao lưu và khôi phục** của module **CLOUD_PROVIDERS_ALIBABA**. Trong lộ trình xây dựng và vận hành hạ tầng Alibaba Cloud — từ RAM, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless, tích hợp sự kiện, bảo mật, quan sát và chi phí — bài tập trung vào **bản backup được lưu ở Region khác**, đường đi của dữ liệu, **băng thông/độ trễ sao chép**, khả năng đáp ứng **RPO/RTO**, bảo vệ bản backup và diễn tập phục hồi. Các ví dụ đề cập **ApsaraDB RDS for MySQL, Object Storage Service (OSS), Elastic Compute Service (ECS) snapshots, Cloud Backup, Data Transmission Service (DTS)** và ứng dụng Java trên ECS/ACK.

**Lưu ý về tài liệu:** Các cơ chế nêu dưới đây khác nhau theo sản phẩm, storage type, Region pair, edition và thời điểm. Đặc biệt, **không được đồng nhất RDS cross-region backup, OSS Cross-Region Replication (CRR), Cloud Backup vault replication và DTS database synchronization**. Có chức năng là bản sao khôi phục tại thời điểm, có chức năng là đồng bộ các thay đổi gần thời gian thực; nhiều cơ chế sao chép cả thao tác xóa. Bật một tính năng không tự bảo đảm khôi phục được toàn bộ ứng dụng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **backup**, **copy/replication**, **PITR**, **DR replica**, **archive** và **immutable recovery point**.
2. Xác định mất Region/AZ, xóa nhầm, ransomware, credential compromise, lỗi dữ liệu và mất kết nối mạng ảnh hưởng tới cơ chế backup nào.
3. Thiết kế RPO/RTO theo **điểm phục hồi hoàn chỉnh thực sự ở Region đích**, không lấy thời gian bắt đầu backup làm bằng chứng.
4. So sánh phương án cross-region của RDS MySQL, Cloud Backup, ECS snapshot copy, OSS CRR và DTS; nhận diện ràng buộc Region/engine/storage.
5. Tính thời gian truyền tối thiểu theo **dung lượng, Mbps, hiệu suất và cửa sổ backup**, ước lượng backlog khi tốc độ thay đổi nguồn vượt tốc độ chuyển.
6. Phân tích bottleneck ở disk read/DB, compress/encrypt, QPS/API, network bandwidth/RTT, throttling và tốc độ ghi ở đích.
7. Thiết lập ưu tiên và throttling để sao chép không làm chậm giao dịch Java production; đo bằng metrics thay vì áp một mức Mbps tùy tiện.
8. Bảo vệ bản backup với RAM/KMS, versioning, backup lock/immutability, quyền cross-account và retention độc lập khi được hỗ trợ.
9. Xây runbook restore tại Region dự phòng gồm RDS, OSS, ECS/ACK, VPC, IAM, application secrets, DNS và business consistency.
10. Thực hành đo replication lag, diễn tập restore, failover/failback và lập báo cáo về chi phí, rủi ro cùng giới hạn đã kiểm chứng.

## 2. Backup khác replication và high availability như thế nào?

| Cơ chế | Mục đích | Dữ liệu ở Region khác? | Rủi ro chính |
|---|---|---|---|
| **Local RDS backup** | Khôi phục dữ liệu/điểm trước đó trong Region | Không mặc định | Mất cả Region hoặc backup không đủ thời gian lưu |
| **RDS cross-region backup** | Sao chép **backup sets** tới Region khác | Có khi bật và hỗ trợ | Lịch backup thưa, copy trễ, log backups chưa bật |
| **OSS CRR** | Đồng bộ object thay đổi qua Region bằng cơ chế bất đồng bộ | Có | Xóa/ghi đè hỏng cũng có thể được replicate |
| **Cloud Backup vault replication** | Sao chép restore points trong vault tới vault Region khác | Có với loại nguồn/vault hỗ trợ | Lag, retention/source-tier, nhầm vault đích là nguồn backup độc lập |
| **ECS cross-region snapshot copy** | Sao chép snapshot disk sang Region khác | Có | Disk snapshot không bảo đảm application consistency |
| **DTS migration/sync** | Đồng bộ database full/incremental, hỗ trợ DR/cutover | Có nếu cấu hình target Region | Replicate lỗi logic/xóa; destination không phải backup PITR |
| **Multi-AZ HA** | Chuyển sang AZ khác trong cùng Region | Không đủ để chống lỗi cả Region | Common-mode regional failure |
| **Archive / Object Lock** | Lưu lâu/khống chế xóa tùy dịch vụ | Tùy vị trí lưu | Thời gian retrieval, chính sách retention và key access |

**Backup** tạo ra một **điểm khôi phục có thể chọn**. **Replication** chuyển các thay đổi sang vị trí khác, có thể đồng bộ cả dữ liệu sai hoặc lệnh xóa. **HA** giảm gián đoạn, nhưng không nhất thiết giúp quay lại dữ liệu trước khi bị mã hóa/xóa. Phương án tốt thường phối hợp **backup phiên bản theo retention**, một **đích Region khác**, và **replication** nếu cần RPO ngắn.

Ví dụ khi ứng dụng vô tình ghi `status=PAID` sai cho 100.000 đơn hàng, replica đồng bộ hoàn hảo sẽ nhân bản lỗi ngay. Để sửa cần **điểm phục hồi trước thời điểm lỗi**, hoặc journal/change log và quy trình reconciliation phù hợp.

## 3. Những sự cố cần đưa vào threat model

1. **AZ failure:** một zone mất mạng/điện; có thể đủ với HA cùng Region nếu được thiết kế.
2. **Region outage:** mất toàn bộ khả năng dùng dịch vụ tại Region nguồn; cần dữ liệu và hạ tầng ở Region đích.
3. **Corrupt logical data:** Java bug, migration SQL, queue consumer ghi sai; replica có thể bị sai cùng.
4. **Accidental deletion:** OSS objects/versions, RDS tables, snapshot, vault bị xóa do RAM role quá rộng.
5. **Ransomware/compromised account:** attacker có quyền xóa dữ liệu lẫn backups; cần tách quyền và immutability phù hợp.
6. **Network partition/limited bandwidth:** nguồn vẫn phục vụ nhưng backup lag liên tục tăng; RPO thực tế không đạt.
7. **Destination outage/quota:** đích chưa đủ storage/KMS permissions hoặc không tạo được RDS/ECS trong DR test.
8. **Cross-border transfer restrictions:** Region pair/chính sách lưu trú dữ liệu/consent hoặc yêu cầu transfer acceleration thay đổi lựa chọn.
9. **Backup silently failed:** job báo xanh cũ nhưng không có restore point mới; agent, scheduler hoặc permission bị lỗi.
10. **Recovery failure:** snapshot tồn tại nhưng key KMS bị vô hiệu hóa, image không boot, DB schema không tương thích, app secrets bị mất.

Với mỗi rủi ro, xác định **điểm khôi phục**, **thời gian phục hồi**, owner, mức độ dữ liệu mất tối đa được phép và bằng chứng kiểm thử.

## 4. RPO, RTO, replication lag và backup freshness

- **RPO (Recovery Point Objective):** khoảng dữ liệu tối đa doanh nghiệp chấp nhận mất sau sự cố, ví dụ 15 phút.
- **RTO (Recovery Time Objective):** thời gian tối đa để chức năng thiết yếu phục hồi, ví dụ 2 giờ.
- **Backup interval:** khoảng giữa các điểm backup nguồn; nếu backup hàng ngày, khoảng cách dữ liệu có thể lớn dù copy nhanh.
- **Copy delay / replication lag:** chênh thời gian giữa thay đổi/backup nguồn và việc dữ liệu tương ứng hiện diện, bền vững, khôi phục được ở đích.
- **Recovery point freshness:** thời điểm cuối cùng **đã kiểm chứng có thể khôi phục** tại Region đích, không phải timestamp job vừa được xếp hàng.
- **Achieved RPO:** độ trễ dữ liệu thực đo được khi thử phục hồi tại một thời điểm; không tự suy ra từ marketing SLA.

Ví dụ lúc **12:00** Region nguồn hỏng; backup RDS nguồn gần nhất chứa dữ liệu đến **09:00**, và bản sao mới nhất **đã hoàn thành ở Region đích** là bản đến **06:00**. Cho dù transfer job `in_progress` từ 09:00, **RPO quan sát theo điểm backup hiện có ở đích** là khoảng **6 giờ**, không phải 3 giờ hay 0 phút.

~~~text
06:00    09:00       11:00       12:00
 |--------|-----------|------------|
 Đích có  Backup      Copy đang    Sự cố
 backup   nguồn mới   chạy         Region

Newest restorable remote point = 06:00
Observed age at incident 12:00  = 6 hours
~~~

Đối với log-based recovery/PITR, điểm phục hồi có thể muộn hơn bản full backup nếu **full backup cùng chuỗi incremental/log đủ liên tục ở Region đích** và engine/edition thực sự hỗ trợ. Không coi một file binlog đến nơi là có thể restore nếu thiếu base snapshot hoặc chuỗi log liên tục.

### 4.1. RPO là yêu cầu nghiệp vụ, không phải thời gian định kỳ backup

| Loại dữ liệu | RPO minh họa | RTO minh họa | Cách đặt kỳ vọng |
|---|---:|---:|---|
| Database đơn hàng thanh toán | 5–15 phút | 1–2 giờ | Cần log continuity, DR replication và kế hoạch xử lý giao dịch chưa đồng bộ |
| OSS hóa đơn/biên bản | 15–60 phút | 2–4 giờ | CRR/backup có versioning và verify object |
| Java stateless API | 24 giờ cho image/config, nhưng artifact phải còn | 30–60 phút | Build artifact/ACR replicas/IaC, không dựa vào local disk |
| Báo cáo có thể tạo lại | 24 giờ | 8–24 giờ | Có thể restore từ RDS/OSS, ưu tiên chi phí |
| Audit/security logs | Theo quy định | Theo yêu cầu truy vấn | Retention, immutability và đối soát timestamps |

Đây là các ngưỡng **đề xuất minh họa**, không phải cam kết dịch vụ Alibaba Cloud. Mục tiêu phải do chủ dữ liệu và doanh nghiệp phê duyệt, có bằng chứng kiểm thử.

## 5. Kiến trúc khôi phục khác Region cho hệ thống Java

~~~mermaid
flowchart LR
    subgraph SOURCE["Region A - Production"]
      ALB["ALB / Ingress"] --> JAVA["Spring Boot ECS/ACK"]
      JAVA --> RDS["RDS MySQL"]
      JAVA --> OSS["OSS invoices"]
      JAVA --> MQ["Queue / Events"]
      DISK["ECS disks / snapshots"]
      VAULT["Cloud Backup source vault"]
    end
    RDS -. "Cross-region backup sets + log backups" .-> BKR["RDS backup sets Region B"]
    OSS -. "CRR async" .-> O2["OSS destination bucket Region B"]
    DISK -. "Snapshot Copy" .-> S2["Copied snapshots Region B"]
    VAULT -. "Vault replication" .-> V2["Replication target vault Region B"]
    subgraph TARGET["Region B - DR"]
      VPC["VPC / vSwitch / Security Groups / RAM"]
      J2["Java / ACK standby"]
      RD2["Restored RDS"]
      O2
      S2
      BKR
      V2
    end
    BKR -->|"Restore when needed"| RD2
    VPC --> J2
    J2 --> RD2
    J2 --> O2
    DNS["DNS / Traffic Manager failover"] -. "Reroute after verification" .-> J2
~~~

Các nét đứt chỉ **sao chép dữ liệu bất đồng bộ**, không phải traffic của app đang chạy. Một DR Region chỉ có backup data **chưa phải hệ thống khôi phục được** nếu thiếu VPC, image, container registry, DNS, RAM roles, TLS certificates, KMS keys, secrets, event consumers hoặc đủ ECS/RDS capacity.

Với ứng dụng nhận đơn hàng có writes ở RDS và files trên OSS, phải kiểm tra **tính nhất quán giữa database và object storage**. Nếu RDS restore tới 11:00 nhưng OSS chỉ được đồng bộ tới 10:30, bản ghi DB có thể tham chiếu hóa đơn chưa xuất hiện. Thiết kế cần business reconciliation, retry/outbox và cutover point được thống nhất.

## 6. Chọn cơ chế theo loại dữ liệu và khả năng khôi phục

| Nguồn | Phương án off-region | Độ trễ điển hình | Điều cần test |
|---|---|---|---|
| RDS MySQL | Cross-region backup/log copy trong RDS console | Theo lịch backup nguồn + copy delay; log có chế độ riêng | Restore đúng engine/storage, full+logs, user/privileges, endpoint |
| OSS bucket | Cross-Region Replication | Async, có thể phút đến giờ; RTC theo Region pair | Historical objects, deletes, versioning, replication progress, overwrite |
| ECS disk | Cross-region snapshot copy | Theo snapshot size/limits | New snapshot ID, KMS, create disk/boot, filesystem consistency |
| ECS/NAS/OSS files | Cloud Backup vault replication | Backup point creation + async replication | Target vault nhận điểm và restore được tại Region B |
| Database live | DTS full + incremental sync | Theo RPS/throughput/lag | Data verification, lag cap, transactions, mapping & writes cutover |
| ACK PVC/PV | Cloud disk snapshot/backup strategy theo CSI & sản phẩm hỗ trợ | Theo storage mechanism | Rebind PV, key, storage class/AZ và app-level consistency |
| Spring Boot image/config | ACR image replication/cross-region artifact distribution, Git/IaC | Theo artifact pipeline | Digest present, registry access, secrets, deployment and probes |
| Message Queue | Tính năng DR/replication riêng từng sản phẩm hoặc app journal | Không tự được bảo vệ bởi RDS/OSS | Offset, ack, message loss/duplication, producer/consumer switch |

**Không dùng OSS CRR làm bằng chứng database đã có point-in-time backup.** **Không dùng DTS sync như immutable backup** khi deletion/SQL bug có thể được đồng bộ. **Không dùng snapshot ECS như backup nhất quán nhiều transaction** nếu app vẫn ghi liên tục mà chưa quiesce hoặc dùng cơ chế snapshot consistency được sản phẩm hỗ trợ.

## 7. Băng thông và thời gian sao chép: mô hình cơ bản

Một đơn vị thường bị nhầm:

- **MB/s**: megabyte mỗi giây; 1 MB/s = 8 Mbit/s khi cùng hệ đơn vị thập phân.
- **Mbps hoặc Mbit/s**: megabit mỗi giây, đơn vị throughput mạng.
- **GiB**: 2³⁰ bytes, khác với GB = 10⁹ bytes.
- **TiB**: 2⁴⁰ bytes. Dung lượng displayed của disk/snapshot và bytes billed có thể khác nhau vì nén, incremental, metadata.

Với D là **số GiB phải truyền thực tế**, B là **Mbps khả dụng**, hiệu suất thực tế \(\eta\) (0–1):

\[
T_{\min}\,[\mathrm{seconds}] \approx
\frac{D\,[\mathrm{GiB}]\times 2^{30}\times 8}
{B\,[\mathrm{Mbps}]\times 10^6\times\eta}
\]

Đây là **cận dưới theo bandwidth**, không bao gồm thời gian tạo backup, snapshot scan, queue wait, retry, indexing, restore, kiểm thử hoặc lúc provider giới hạn tốc độ riêng. Nếu service-managed replication không dùng đường ECS Internet mà dùng hạ tầng nội bộ của sản phẩm, B là **throughput đã quan sát của cơ chế đó**, không mặc định là bandwidth của NIC ECS.

### 7.1. Ví dụ: 500 GiB qua đường 200 Mbit/s

Giả sử cần chuyển 500 GiB thực, link đạt 200 Mbps, hiệu suất 70% (140 Mbps):

\[
T\approx
\frac{500\times 2^{30}\times 8}{200\times 10^6\times0.70}
\approx30{,}678\ \mathrm{s}\approx8.52\ \mathrm{giờ}
\]

Nếu bỏ qua overhead, vẫn khoảng **5,97 giờ** ở 200 Mbps. Do đó RTO 1 giờ **không thể** dựa vào việc chờ chuyển full backup 500 GiB sau khi Region lỗi, trừ khi đã đặt dữ liệu ở Region đích từ trước hoặc có kiến trúc khác. Bắt buộc **pre-position backups/replicas** và chuẩn bị compute ở đích.

### 7.2. Bảng tham khảo, không phải benchmark Alibaba Cloud

| Dữ liệu cần truyền | Băng thông vật lý | Hiệu suất giả định | Thời gian tối thiểu theo công thức |
|---|---:|---:|---:|
| 50 GiB | 100 Mbps | 70% | ≈ 1,70 giờ |
| 100 GiB | 100 Mbps | 70% | ≈ 3,41 giờ |
| 500 GiB | 200 Mbps | 70% | ≈ 8,52 giờ |
| 500 GiB | 500 Mbps | 70% | ≈ 3,41 giờ |
| 1 TiB | 1 Gbps | 70% | ≈ 3,49 giờ |

Các giá trị là **tính lý thuyết** từ giả định eta = 0,70, làm tròn, không bao gồm API throttling hoặc startup latency. Đừng biến 70% thành một đặc tính được Alibaba Cloud cam kết.

## 8. Thông lượng nguồn thay đổi liên tục: bản copy có theo kịp không?

Sao chép lần đầu có thể kéo dài vài giờ; sau đó hệ thống vẫn sinh thêm dữ liệu. Xét:

- `r_change` = tốc độ dữ liệu nguồn cần replicate (GiB/giờ).
- `r_copy` = tốc độ truyền và ghi bền vững ở đích (GiB/giờ).
- `backlog` = dữ liệu chưa sao chép.

Khi `r_change > r_copy` trong một khoảng đủ dài, backlog **tăng**. Khi `r_copy > r_change`, backlog **có thể giảm** nếu không có bottleneck khác.

\[
\Delta\mathrm{backlog}\approx
(r_{\rm change}-r_{\rm copy})\,\Delta t
\]

Ví dụ nguồn tăng **50 GiB/giờ** trong peak và tốc độ replicate ổn định chỉ **29 GiB/giờ**: backlog tăng khoảng **21 GiB mỗi giờ peak**. Với 4 giờ peak, có thêm khoảng 84 GiB cần catch-up. Nếu lưu lượng thấp giờ đêm, có thể tranh thủ bandwidth để rút backlog, nhưng phải đo xem tổng dữ liệu mới/ngày có vượt tổng năng lực copy/ngày không.

### 8.1. “Backup mỗi ngày” chưa chắc truyền 100% dữ liệu mỗi ngày

- Snapshot có thể là incremental, bản copy đầu là full và bản sau là incremental theo điều kiện sản phẩm.
- RDS backup sets có cơ chế physical/log và storage behavior riêng.
- OSS CRR gửi các object changes, nhưng overwrite một object lớn có thể khiến phải chuyển một lượng dữ liệu đáng kể.
- Compression có thể tiết kiệm network với text, ít tác dụng với ảnh/video/JPEG/PDF đã nén hoặc encrypted ciphertext.
- Một triệu objects nhỏ có thể chậm bởi **API/QPS/listing/metadata overhead**, dù tổng GB nhỏ.

Muốn ước lượng phải đo **bytes actually transferred per window**, không chỉ dung lượng bucket hoặc logical DB size.

## 9. Băng thông hiệu dụng bị giới hạn ở đâu?

~~~mermaid
flowchart LR
    SRC["Source disk/DB read"] --> CPU["Encode/compress/encrypt"]
    CPU --> LIMIT["Client/provider throttling"]
    LIMIT --> NET["Network path: RTT + available bandwidth"]
    NET --> API["Destination API/QPS/quota"]
    API --> WRITE["Destination write + indexing"]
    WRITE --> READY["Durable, usable recovery point"]
~~~

Có thể mô hình hóa:

\[
R_{\mathrm{effective}}
\leq\min(R_{\mathrm{read}},R_{\mathrm{encode}},
R_{\mathrm{throttle}},R_{\mathrm{network}},R_{\mathrm{API}},
R_{\mathrm{write}})
\]

Một vài giới hạn điển hình:

| Nút thắt | Biểu hiện | Bằng chứng cần xem |
|---|---|---|
| Source I/O | DB CPU/IOPS/slow queries tăng khi backup | RDS/ECS CloudMonitor, backup job read rate |
| CPU/nén/mã hóa | CPU agent gần 100%, transfer Mbps thấp | ECS node metrics, agent diagnostics |
| Network/RTT | Throughput thấp dù NIC chưa đầy | Round-trip, retransmit, congestion, route |
| Provider/service bandwidth | Replication progress chậm, quota riêng | OSS CRR progress/RTC, support limitations |
| API QPS/objects nhỏ | Số object/giây thấp, 429/throttling | API metrics, request counts, SDK retry logs |
| Destination write | Đích CPU/storage/write capacity bão hòa | RDS target metrics, disk throughput |
| Concurrency chưa hợp lý | Quá ít workers hoặc quá nhiều 503/retry | In-flight jobs, error rate, queue |
| Data encryption/KMS | Permission denied/rotate key giữa quá trình | KMS key status, RAM audit và job logs |

**Không thể sửa mọi vấn đề bằng cách tăng ECS public bandwidth.** OSS CRR, RDS cross-region backup và Cloud Backup vault replication là dịch vụ quản lý có đường truyền, quota và lịch nội bộ riêng. Cần xem metric/chỉ dẫn của **từng sản phẩm**; với OSS CRR chậm do quota bandwidth, tài liệu khuyến nghị gửi ticket tăng bandwidth khi phù hợp.

## 10. RDS MySQL: cross-region backup thực sự sao chép gì?

Trong **ApsaraDB RDS for MySQL**, cross-region backup là tính năng **phải bật riêng**, không mặc định theo local backup:

1. RDS tạo local backup theo backup policy hiện tại.
2. Sau khi local backup hoàn tất, hệ thống **copy backup set sang Region đích**.
3. Tùy loại instance, có thể bật **cross-region log backup** để bổ sung khả năng phục hồi ở thời điểm mới hơn.
4. Tại Region đích, chọn bộ backup tương thích và thực hiện **restore** theo điều kiện engine/storage.

**Không có một lịch backup cross-region độc lập** trong chế độ này: nếu local backup chạy mỗi 24 giờ, việc bật cross-region không biến nó thành backup mỗi 10 phút. Với RDS MySQL **cloud disk**, theo tài liệu tháng 9/2026, hệ thống chỉ sao chép log backup **được tạo sau thời điểm bật tính năng**; phải kiểm tra chuỗi log trước khi cam kết PITR.

### 10.1. Khác biệt quan trọng theo storage type

| Mục | RDS MySQL cloud disk | RDS MySQL Premium Local SSD |
|---|---|---|
| Engine/edition hỗ trợ | MySQL 5.7/8.0/8.4 trong các edition được liệt kê, không phải mọi serverless | Các phiên bản/edition cụ thể theo docs |
| Đích restore | **Chỉ tạo instance mới ở Region đích** trong chế độ được mô tả | Có thể có các tùy chọn restore nguồn/đích tùy cấu hình |
| Lưu backup khi instance nguồn bị release | **Backup off-region hiện có không được giữ** theo tài liệu hiện hành | Giữ tới hết retention, có phí |
| Cross-region log backup | Tính năng riêng, có điều kiện thời điểm bật | Có điều kiện chuỗi log liên tục |
| Đường truyền | Managed transfer; region pairs được giới hạn | Managed transfer và billing riêng |
| TDE | Kiểm tra hạn chế phục hồi qua Region theo storage/engine | Với một số trường hợp TDE, restore chỉ về Region nguồn |

Một khác biệt cực kỳ nguy hiểm: **với RDS cloud disk, đừng giải phóng instance nguồn rồi mới định dựa vào bản cross-region backup của nó**. Tài liệu hiện hành nêu bản cross-region backup không được giữ sau release của instance loại này. Trước bước xóa, cần **khôi phục hoặc tạo bản backup độc lập được hỗ trợ và kiểm chứng** theo runbook.

### 10.2. Quy trình bật an toàn

1. Xác nhận Region A/Region B được hỗ trợ cho loại RDS/engine/storage thực.
2. Ghi database size, backup frequency, size backup sets, change rate, target RPO/RTO.
3. Trong **RDS console → Backup and Restoration → Backup Strategy**, tìm **Cross-region Backup Settings**.
4. Chọn bật, chọn Region đích, retention, cân nhắc bật **Cross-region Log Backup** khi phù hợp.
5. Kiểm tra service-linked role/quyền, dữ liệu xuyên biên giới và billing acknowledgement.
6. Chờ **một backup set mới thực sự hiện trong danh sách Cross-region Backups**; ghi backup ID, start/end time, destination Region và restore-point range.
7. Diễn tập restore sang **RDS instance sandbox mới ở Region B**, không overwrite instance production.
8. Kết nối Java test bằng JDBC, so row counts/checksum/records và đo thời gian.
9. Xác minh theo dõi backup failure và age của newest restorable remote backup set.

Đừng lấy trạng thái nút **Enabled** làm bằng chứng đã có recovery point ở đích.

### 10.3. Không suy đoán copy size từ dung lượng DB

Bộ backup có thể được nén, lưu dạng incremental/log, và tính phí khác theo loại. Đường truyền managed replication không nhất thiết đi qua ECS chạy Java; **không áp `tc`/NIC bandwidth limit lên Java ECS** rồi kỳ vọng điều tiết được RDS managed copy. Nếu cần kiểm soát source load của hoạt động migration, cân nhắc cơ chế DTS throttle hoặc chọn backup schedule/instance size phù hợp, theo chức năng được hỗ trợ.

## 11. OSS Cross-Region Replication (CRR) và Replication Time Control

OSS CRR tự động sao chép **objects** từ bucket A sang bucket B ở Region khác, có thể **cùng hoặc khác Alibaba Cloud account**. Đây là cơ chế **asynchronous eventual consistency**, không phải immutable archive hay point-in-time backup mặc định.

### 11.1. Các lựa chọn quan trọng khi tạo rule

- Source bucket và destination bucket, Region pair và quyền cross-account nếu có.
- **Replicate historical data**: có sao chép objects tồn tại trước khi tạo CRR rule không?
- **Replicate delete operations/delete markers** hay chỉ creates/updates: quyết định xóa nhầm có lan sang đích hay không.
- Versioning enabled/disabled phải phù hợp giữa nguồn/đích; không tự thay versioning state của buckets khi đã có active CRR rule.
- Encryption: SSE-OSS/SSE-KMS ở nguồn/đích, quyền KMS key và key Region đích khi cần.
- Prefix filter, object type/storage class, exclude rules và supported Region pair.
- Cross-border transfer acceleration nếu cặp Region thuộc hai phía trong/ngoài Trung Quốc đại lục theo docs.
- Replication Time Control (RTC) theo Region pair và điều kiện phí, khi cần mục tiêu độ trễ.

### 11.2. Xóa nhầm và ransomware có thể lan sang DR bucket

Giả sử app hoặc attacker xóa `invoice/2026/11.pdf` ở nguồn. Nếu CRR rule sao chép deletes/delete markers theo lựa chọn hiện tại, bản sao đích có thể cũng không còn thấy object ở current version. Khi DR mục tiêu là chống xóa nhầm, nên:

1. Bật **versioning** khi được hỗ trợ, hiểu semantics của delete markers và permanent version deletion.
2. Chọn **không replicate destructive delete** cho phương án bảo vệ dữ liệu nếu policy và sản phẩm hỗ trợ.
3. Dùng **Object Lock/WORM** hoặc backup vault immutable theo yêu cầu tuân thủ và điều kiện bucket.
4. Tách quyền IAM/RAM nguồn và đích, tránh một compromised principal có thể xóa cả hai.
5. Có restore drill theo **version ID và logical timestamp**, không chỉ thử tải current object.

Dù có CRR, vẫn cần backup độc lập cho mục tiêu ransomware/logic corruption.

### 11.3. RTC không phải cam kết mọi object xong trong 10 phút

Theo tài liệu OSS RTC cập nhật tháng 10/2026, sau khi RTC **có hiệu lực** và trong các giới hạn QPS/bandwidth, tính năng nhằm bảo đảm **99,99% newly written objects trong vòng 10 phút**. Điều này:

- **Không áp cho mọi Region pair**.
- **Không đồng nghĩa 100% objects đúng 10 phút**.
- **Không áp tức thì** khi còn đang historical replication: RTC bắt đầu có hiệu lực theo điều kiện sau khi historical data copy hoàn tất.
- Không chứng minh application restore được nếu database RDS và OSS chưa có consistent recovery point.
- Có thể làm tăng chi phí replication/traffic theo mức sử dụng.

Với CRR thông thường không bật RTC, thời gian sao chép có thể **từ vài phút tới vài giờ**, tùy dữ liệu, số objects và service bandwidth. Kiểm chứng bằng **lag/progress metrics**, không dựa vào nhãn “near real-time”.

### 11.4. Historical replication bị kẹt 0%?

Tài liệu OSS giải thích progress hiển thị có thể **không cập nhật real time** cho tới khi việc scan historical objects hoàn tất, đặc biệt bucket có hàng trăm triệu objects. Nhưng cũng có trường hợp permission nguồn sai làm data không replicate. Cách điều tra:

- Xem source/destination capacity và object counts thay đổi.
- Kiểm tra CRR rule đang active, destination bucket quyền phù hợp.
- Xem sync progress của **historical và incremental** riêng.
- Kiểm tra KMS/SSE permission, storage class/object limitations.
- Theo dõi lỗi permission và service bandwidth; gửi ticket khi đúng bottleneck.
- Không xóa rồi tạo lại rule trên production để “reset progress”; nhiều loại CRR rule có giới hạn chỉnh sửa/xóa sau khi tạo.

## 12. Cloud Backup: replication target vault ở Region khác

**Cloud Backup** tổ chức dữ liệu trong **backup vault**; khi hỗ trợ, có thể bật **Cross-region backup/vault replication** để sao chép các recovery points sang **replication target vault** ở Region B cùng account.

### 12.1. Cơ chế chính

1. Tạo backup plan cho ECS files, OSS, NAS hoặc nguồn được hỗ trợ tại Region A.
2. Backup points được ghi vào **source standard-tier vault**.
3. Cấu hình cross-region replication tới **replication target vault** ở Region B.
4. Cơ chế **async** sao chép dữ liệu hiện có trong standard tier và các backup points mới theo điều kiện.
5. Khi Region A không dùng được, chạy **restore job** từ replication target vault tới ECS/OSS/NAS hoặc đích tương ứng trong Region B.

Replication target vault **read-only khi đang replicate**, dùng cho restore và không dùng làm nơi tạo backup plan mới. Một số vault type như archive/DB/container hoặc trial backup vault **không hỗ trợ kiểu replication này**. Với **ECS whole-instance backup**, cấu hình cross-region được đặt trong **backup policy**, không phải mọi nơi trong console đều có wizard tương tự.

### 12.2. Các giới hạn ảnh hưởng DR nghiêm trọng

- Cross-region vault replication chỉ hỗ trợ **các nguồn/vault types** được công bố và Region pairs cho phép.
- Trong tài liệu hiện hành: một source vault chỉ liên kết **một replication target vault**; một target vault có ràng buộc về reuse relationship.
- Backup data chuyển sang **archive tier** của source vault **không được replicate**; khi source standard backup chuyển sang archive, bản tương ứng ở target có thể bị xóa theo lifecycle.
- Khi replication relationship đang hoạt động, lifecycle của target theo source, không tự đặt retention độc lập tùy ý.
- Dừng replication không xóa target vault và backup points đã tới; nhưng **không thể resume chính relationship cũ** theo quy định hiện hành, phải lập kế hoạch trước.
- Khi phục hồi ECS files, cần **ECS instance mới tại Region B**, target vault cùng Region; khi phục hồi OSS cần bucket tại Region B.
- Backup Lock/immutability của target có điều kiện theo vault lifecycle và trạng thái replication; kiểm tra docs trước khi kỳ vọng bất biến khi sync đang diễn ra.

Điểm mấu chốt: **tồn tại vault ở Region B không chứng minh mọi recovery points còn đó**. Phải kiểm tra **restore point list, lifecycle và khả năng restore thực tế**.

### 12.3. Khi nào chọn Cloud Backup thay vì OSS CRR?

Nếu mục tiêu là **khôi phục phiên bản dữ liệu đã được backup, giữ trong retention** thì Cloud Backup phù hợp theo loại nguồn, nhưng phải kiểm tra target lifecycle. Nếu mục tiêu là **đồng bộ object mới sang bucket phục vụ workload ở Region khác** thì OSS CRR có lợi, song cần đề phòng replicate lỗi/xóa. Hai cơ chế có thể bổ sung cho nhau, nhưng phát sinh thêm lưu trữ và phí transfer.

## 13. ECS snapshot copy: khôi phục disk ở Region B

Đối với ECS system/data disks, có thể tạo snapshots và **copy snapshot sang Region B** để dự phòng. Quy trình khái quát:

1. Tạo **snapshot nguồn** ở trạng thái hoàn tất; nếu nhiều disks cùng một ứng dụng, dùng snapshot consistency/quiesce strategy khi cần.
2. Trong **ECS → Snapshots**, chọn snapshot và **Copy Snapshot** tới Region B được hỗ trợ.
3. Với encrypted disk/snapshot, chọn **Copy and Encrypt** và **KMS key tại đích** theo yêu cầu sản phẩm.
4. Theo dõi copy progress ở Region B tới trạng thái **Available**.
5. Chuyển snapshot đích thành disk/image theo use case phù hợp, attach vào ECS phục hồi và test filesystem/application.
6. Thiết lập retention **riêng tại Region B**, cleanup schedule và audit.

### 13.1. Những gì không được kế thừa tự động

Tài liệu ECS cập nhật 23/10/2026:

- **Retention period và tags của snapshot nguồn không được copy**; snapshot sao chép qua console **mặc định được giữ vĩnh viễn** nếu không đặt chính sách khác, gây rủi ro chi phí.
- Snapshot ở đích có **snapshot ID khác**. Không thể dùng chính nó rollback disk nguồn như thể cùng snapshot.
- Copied snapshots **không hỗ trợ instant access**.
- **Source archived snapshot không thể copy** theo chức năng này.
- First copy/copy khi đổi KMS key có thể mang tính **full** thay vì incremental; cần dự phòng bandwidth/cost lớn hơn.
- Disk snapshot không tự chứa mọi cấu hình VPC, ECS instance profile, EIP, Security Group, DNS hoặc RAM role.

### 13.2. Snapshot consistent chưa chắc database consistent

Một snapshot crash-consistent có thể chứa dữ liệu disk tại thời điểm chụp nhưng không bảo đảm transaction đã flush, filesystem mount state và database logs đồng nhất giữa các disks. Khi restore:

- DB engine có thể phải replay WAL/binlog và kiểm tra crash recovery.
- Nếu data + logs phân tán trên nhiều disks, cần snapshot set nhất quán theo chức năng hỗ trợ.
- Với RDS managed, **ưu tiên cơ chế backup/restore của RDS**, không dùng giả định copy ECS disk thay cho RDS backup.
- Java app chứa file upload local nên ưu tiên di chuyển dữ liệu tới OSS/NAS và dùng backup riêng; ECS rebuild từ image/IaC cho nhanh.

## 14. DTS full + incremental synchronization: phù hợp DR nào?

**Alibaba Cloud Data Transmission Service (DTS)** có thể thực hiện full migration/synchronization và sau đó incremental synchronization giữa database nguồn và đích theo engine/topology hỗ trợ. Đây có thể là thành phần **warm standby** giúp giảm RPO, nhưng không phải backup khôi phục tại thời điểm độc lập.

Các yếu tố cần xem:

- Source RDS read workload và target write capacity.
- DTS instance specification/records per second (RPS) ceiling.
- Initial full sync, incremental updates, long transactions, large tables và DDL compatibility.
- Lỗi schema mapping, permissions, binlog/WAL requirements.
- Source/target Region networking/latency.
- Data verification/row counts/checksums, conflict handling và failover sequencing.
- Có/không **reverse synchronization** cho failback, tránh dual-write conflicts.

### 14.1. Throttling của DTS

Tài liệu DTS 2026 cho phép đặt giới hạn theo từng phase:

| Phase | Các giới hạn có thể cấu hình | Ý nghĩa |
|---|---|---|
| Full synchronization/migration | Source QPS, full migration RPS, migration speed MB/s | Giảm load DB production/target |
| Incremental synchronization | Incremental RPS và sync speed MB/s | Bảo vệ destination, nhưng có thể tăng lag |
| Runtime adjustment | Thay đổi giới hạn với một số jobs theo điều kiện docs | Cần theo dõi side effect và subtask behavior |

Throttling mặc định có thể **không bật**, khiến DTS đọc/ghi nhanh gây áp lực production. Nhưng hạ giới hạn xuống thấp hơn tốc độ thay đổi nguồn khiến **replication lag tăng vô hạn** nếu không có catch-up window.

Khi thay đổi các đối tượng đồng bộ, các subtasks mới **có thể không kế thừa** throttling từ giai đoạn full sync, theo tài liệu. Do đó sau mỗi thay đổi task/objects phải kiểm tra lại giới hạn.

### 14.2. DTS không phải backup sau ransomware

Nếu người dùng hoặc attacker chạy SQL `DELETE FROM orders`, một pipeline đồng bộ thay đổi có thể chuyển deletion sang Region B. Cần **RDS backups/PITR** hoặc recovery points độc lập để quay lại trước thao tác đó. Một warm DB replica có thể tối ưu RPO/RTO khi Region lỗi, nhưng phải có **khả năng ngừng replication và cô lập dữ liệu hỏng** khi phát hiện sự cố logic.

## 15. Cửa sổ backup và tốc độ copy: tối ưu có kiểm soát

Một chương trình cross-region backup không thể chỉ tối ưu throughput, vì backup competition có thể làm **Java API tăng latency**. Hãy xác định:

- **Backup window:** khoảng thời gian cho phép nặng I/O, ví dụ 00:00–05:00 theo múi giờ production.
- **Performance budget:** DB CPU/IOPS, app p95, queue lag và throttling threshold tối đa.
- **Recovery objective:** newest remote restore point phải đạt RPO khi sự cố.
- **Bandwidth budget:** tốc độ trung bình/peak dành cho copy, không làm nghẽn network dịch vụ.
- **Catch-up reserve:** năng lực xử lý backlog sau busy hours hoặc retry.
- **Destination quota:** đủ RDS/OSS/ECS capacity, QPS và key permissions.

### 15.1. Giải bài toán capacity ngược

Giả sử mỗi ngày có **30 GiB dữ liệu thay đổi cần copy**. Chỉ tính mức throughput cần thiết để chuyển trong 24 giờ:

\[
B_{\min}=\frac{30\times2^{30}\times8}
{24\times3600\times10^6}\approx2.98\ \mathrm{Mbps}
\]

Nếu hiệu suất 70%, cần khoảng **4,26 Mbps danh nghĩa trung bình** để truyền hết dữ liệu thay đổi trong 24 giờ. Nhưng nếu phải hoàn tất **trong cửa sổ 2 giờ**, cần khoảng **35,8 Mbps throughput dữ liệu hữu ích**, tương đương **51,1 Mbps băng thông danh nghĩa** khi hiệu suất vẫn là 70%. Mức thực tế cần có thêm dự phòng cho đột biến và retry.

Do đó luôn viết đơn vị, cửa sổ và phép tính rõ ràng:

\[
B_{\mathrm{nominal}} \approx
\frac{D_{\mathrm{GiB}}\times2^{30}\times8}
{\mathrm{windowSeconds}\times10^6\times\eta}
\]

Với 30 GiB, 2 giờ, eta 0,70: **51,1 Mbps** danh nghĩa. Đây là sizing cận dưới, cần cộng buffer cho burst, scan, retry và thao tác managed-service.

### 15.2. Điều chỉnh giờ cao điểm và thấp điểm

- Giảm concurrency hoặc throttling DTS/client backup trong giờ mua sắm cao điểm.
- Tăng mức cho phép sau khi peak kết thúc, miễn là hoàn thành RPO.
- Duy trì đủ worker để xử lý incremental changes trước ngưỡng backup lag.
- Đặt **global bandwidth/concurrency budget** cho nhiều jobs trên cùng network path thay vì từng job đều dùng hết quota.
- Có chiến lược ưu tiên: DB logs/trạng thái đơn hàng có RPO nhỏ hơn cache/report.
- Giới hạn retry để không tự khuếch đại network congestion.
- Đo latency/error của ứng dụng Java trước–sau thay đổi giới hạn.

**Không dùng `--bwlimit` từ rsync để “giới hạn OSS CRR/RDS managed backup”**: đó là công cụ khác và không điều khiển tốc độ dịch vụ quản lý. Chỉ áp giới hạn kiểu client/tool khi tự triển khai data transfer job do chính bạn điều khiển.

## 16. Quy tắc ưu tiên và thuật toán throttling cho job tự quản

Một tool backup chạy trên ECS/ACK có thể cần **token bucket**, giới hạn requests/bytes hoặc semaphore concurrency. Nhưng với RDS/OSS/Cloud Backup managed replication, sử dụng **tùy chọn chính thức** và support quotas của từng sản phẩm.

### 16.1. Token bucket khái niệm

~~~text
budget = 20 MiB/s
tokens = min(bucketCapacity, tokens + rate * elapsedSeconds)

for each chunk:
    wait until tokens >= bytesInChunk
    tokens -= bytesInChunk
    upload chunk
    retry with backoff only if transient error
~~~

Cần chú ý:

1. Giới hạn theo **bytes thực đã truyền**, không theo số files nếu size rất lệch.
2. Semaphore giữ số concurrent uploads trong quota của source/destination.
3. Retry có exponential backoff + jitter cho 429/503 theo API semantics, không retry vô hạn.
4. Checkpoint/resume tránh gửi lại cả 100 GiB nếu đứt mạng.
5. Source checksum hoặc part ETag/checksum phải được kiểm tra theo API; **ETag không luôn tương đương MD5 object content**, nhất là multipart/encryption.
6. Bảo vệ credential via RAM/STS role, không dùng static AccessKey trong code/log.
7. Encryption, KMS và TLS phải hợp lệ ở cả hai Regions.
8. Khi ứng dụng Java phục vụ người dùng và backup dùng chung ECS, tránh cho backup chiếm hết CPU/disk memory.

### 16.2. Không dùng throttling làm mục tiêu tự thân

Có nơi bandwidth cap phù hợp để giữ SLO production, có nơi cần tăng bandwidth để đạt RPO. Quyết định phải dựa vào **tổng chi phí và độ trễ thực**. Nếu queue tăng lâu dài, các giải pháp là tăng capacity, giảm data rate hoặc thay kiến trúc replication; không thể giải quyết bằng lowering throttle nữa.

## 17. Tính nhất quán giữa RDS, OSS và sự kiện

Một ứng dụng Spring Boot thường tạo transaction:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant J as Spring Boot
    participant D as RDS MySQL
    participant O as OSS
    participant Q as Event Queue
    C->>J: POST /orders
    J->>D: Insert order / outbox
    D-->>J: Commit
    J->>O: Upload invoice
    J->>Q: Publish order event
    J-->>C: Success
    Note over D,O: RDS backup và OSS CRR có độ trễ khác nhau
    Note over Q: Queue offsets/messages cần kế hoạch DR riêng
~~~

Lưu ý sơ đồ đơn giản: trong thực tế nên dùng **transactional outbox/inbox** thay vì giả định DB commit + OSS upload + queue publish là một atomic transaction. Khi restore:

- RDS có order row nhưng OSS invoice chưa được replicate.
- OSS có invoice nhưng RDS mới restore trước lúc order commit.
- Event producer đã gửi message nhưng consumer ở Region B replay trùng.
- Email/payment callback đã thực hiện bên ngoài cloud và không thể “rollback” bằng restore DB.
- Idempotency keys, object version IDs, event IDs và reconciliation jobs giúp khôi phục toàn vẹn.

### 17.1. Recovery manifest cho các hệ thống liên kết

Lưu manifest **ngoài Region nguồn** với metadata không nhạy cảm:

~~~yaml
# Mẫu tài liệu vận hành; KHÔNG phải API chính thức của Alibaba Cloud.
recoverySetId: "dr-2026-11-29-01"
sourceRegion: "example-region-a"
targetRegion: "example-region-b"
rdsBackupId: "example-backup-id"
rdsRestorePointUtc: "2026-11-29T01:00:00Z"
ossReplicationWatermarkUtc: "2026-11-29T00:55:00Z"
ecsSnapshotCopyId: "example-snapshot-id"
imageDigest: "sha256:replace-with-real-digest"
sourceGitCommit: "replace-with-commit"
keyPolicyVersion: "approved-v3"
outboxCheckpoint: "example-offset"
verifiedAtUtc: "2026-11-29T02:10:00Z"
verifiedBy: "team-sre"
~~~

Thời gian **watermark** phải dựa trên nguồn dữ liệu có thể kiểm chứng. Tránh tự đặt watermark bằng “job đã start lúc 01:00”. Các identifiers và object references ở trên chỉ minh họa.

## 18. Bảo mật backup khi chuyển khác Region

Mục tiêu không chỉ tránh nghe lén, còn ngăn **xóa, sửa, thay thế hoặc đọc trái phép** bản sao:

| Lớp | Biện pháp | Điều cần kiểm tra |
|---|---|---|
| IAM/RAM | Least privilege riêng cho backup, restore và read metadata | Role nguồn không tự xóa/khóa được bản copy đích nếu policy yêu cầu |
| Cross-account | Tách backup destination account và approval | CRR/backup vault có hỗ trợ account topology hay không |
| Encryption at rest | SSE-KMS/OSS-managed encryption/ECS snapshot encryption | Key Region B còn active, quyền decrypt khi restore |
| Data in transit | Transport security của service-managed transfer hoặc HTTPS/TLS ở client copy | Cross-border route, chứng chỉ, managed product guarantees |
| Immutable/retention | OSS Object Lock, Cloud Backup Backup Lock theo điều kiện hỗ trợ | Retention được áp cho đúng đối tượng, không tự suy luận target vault khi sync |
| Versioning | OSS bucket versioning và phục hồi version | Deletes/delete markers và lifecycle không phá retention |
| Audit | ActionTrail/SLS/CloudMonitor/backup operation history | Ai đổi policy, disable job, xóa set hoặc đổi KMS |
| Data residency | Region pair, pháp luật và hợp đồng dữ liệu | Cross-border copy đã được duyệt, thông báo/consent cần thiết |

### 18.1. KMS keys phải khôi phục được ở Region đích

ECS encrypted snapshot copy và OSS SSE-KMS CRR có yêu cầu **KMS key** và quyền tương ứng. Nếu source key bị vô hiệu hóa, đích thiếu key hoặc policy không cấp `Decrypt` cho restoration role, dữ liệu có thể tồn tại nhưng **không đọc/restore được**. Không tin việc backup status SUCCESS là đủ; phải **thử tạo disk/đọc object/restore DB bằng đúng DR role**.

Cân nhắc key separation: không chia sẻ quyền disable/delete KMS key production với người vận hành backup hằng ngày. Khi rotation, kiểm tra ảnh hưởng các bản copy cũ và lưu key material/metadata theo chính sách được hỗ trợ.

### 18.2. Xóa nhầm không nên đồng bộ một cách mù quáng

Nếu mục tiêu chính là chống sự cố xóa hàng loạt, giữ một **điểm backup độc lập có retention đủ dài** và **không để quyền xóa nguồn áp lên cả bản sao**. Với OSS CRR, kiểm tra config replicate delete; với Cloud Backup, kiểm tra target vault lifecycle/backup lock; với RDS, hiểu backup set retention có thể mất khi nguồn được release theo storage type.

### 18.3. Bảo vệ từ trước khi sự cố xảy ra

Trong một sự cố ransomware, không nên đến lúc đó mới thu hồi credential hoặc tạo Region B mới. Chuẩn bị sẵn:
- Roles break-glass với MFA và audit.
- VPC/SG/route/DNS/KMS/ACR ở Region đích.
- Versioned IaC manifests và image digests.
- Backup isolation, service quotas, support escalation.
- Offline/immutable recovery evidence và owner approvals.

## 19. Monitoring: chứng minh bản sao thực sự mới và khôi phục được

Một dashboard backup “OK” không đủ. Cần các tín hiệu:

| Tín hiệu | Định nghĩa | Hành động cảnh báo |
|---|---|---|
| Last source backup success | Giờ hoàn thành backup hợp lệ ở nguồn | Báo khi lịch backup trễ |
| Last destination recovery point | Timestamp dữ liệu cuối **restore được** ở đích | Báo khi age vượt RPO budget |
| Transfer queue/backlog | Bytes/objects/backup sets còn chờ | Tăng liên tục → bandwidth/capacity issue |
| Effective throughput | Bytes transferred / elapsed (loại thời gian không truyền nếu cần) | Thấp hơn baseline → diagnostics |
| Replication lag p95/max | Age of copied object/log points | Vượt ngưỡng theo nguồn RPO |
| Retry/errors | Timeout/429/503/KMS/RAM permission errors | Failures cần phân loại |
| Destination storage | Free capacity, snapshot counts, vault retention | Quota/price/deletion risk |
| Restore success rate | Drill job pass, data validation result | Restore fail → backup chưa đạt chuẩn |
| Recovery elapsed time | Time-to-operational-service sau DR drill | Vượt RTO → đổi thiết kế |
| Monthly cost | Cross-region traffic + storage + replication add-ons | Vượt budget, cần optimize |

### 19.1. Định nghĩa trạng thái rõ ràng

Một dashboard chuẩn phải tách:

- **Source backup SUCCESS**.
- **Copy/replication RUNNING**.
- **Destination backup AVAILABLE**.
- **Restore job COMPLETED**.
- **Application/business validation PASS**.

Không coi `AVAILABLE` hay `100% copied` = `application recovered`. Nếu log hệ thống sao chép trễ, metrics ingestion cũng có thể trễ; đặt alert **telemetry silence** độc lập.

### 19.2. Cảnh báo latency

Ví dụ policy minh họa:

~~~yaml
# SLO policy nội bộ; không phải SLS/CloudMonitor API object.
alerts:
  - name: remote-backup-age
    thresholdMinutes: 30
    consecutiveWindows: 3
    severity: critical
    owner: sre-data
  - name: replication-backlog-growing
    thresholdGiB: 100
    observationMinutes: 60
    severity: warning
    owner: cloud-platform
  - name: restore-drill-failed
    severity: critical
    owner: recovery-operations
~~~

Chọn ngưỡng dựa vào RPO/SLO thật và metric được sản phẩm expose. Với backup RDS chạy mỗi 24 giờ, đặt alert `remoteBackupAge > 30 phút` sẽ luôn nhiễu; phải thiết kế **nguồn có khả năng đạt mục tiêu trước khi đặt ngưỡng**.

## 20. Runbook phục hồi khi Region nguồn không dùng được

### Giai đoạn 0: chuẩn bị trước sự cố

1. Xác định Region B và các services/quotas/Region pair đã hỗ trợ.
2. Tạo DR VPC, vSwitch, security groups, NAT/PrivateLink nếu phù hợp, DNS, TLS/CA, RAM/KMS và private registry access.
3. Thử restore RDS, OSS, ECS/ACK và dependency với **identity đúng cho sự cố**.
4. Giữ IaC configuration, container image digests, secrets references và recovery manifest ở nơi truy cập được ngoài Region A.
5. Có danh sách ứng dụng ưu tiên, runbook và người phê duyệt failover.

### Giai đoạn 1: xác nhận sự cố và đóng băng thay đổi

1. Ghi **incident time UTC**, phạm vi tác động, người chịu trách nhiệm quyết định và kỳ vọng RPO.
2. Xác minh data correctness: Region A mất kết nối thật hay chỉ DNS/network issue?
3. Dừng automation ghi/xóa nguy hiểm, backup policy change hoặc bi-directional replication chưa được thiết kế.
4. **Tránh split-brain**: không cho cả Region A và B nhận writes cùng dữ liệu khi chưa có consensus/fencing.
5. Chọn **newest complete and restorable recovery point** của từng dataset ở đích.

### Giai đoạn 2: khôi phục nền tảng và dữ liệu

1. Xác minh KMS keys/roles và quota đích.
2. Tạo RDS instance Region B từ cross-region backup theo engine/storage constraints.
3. Khôi phục OSS data qua destination CRR bucket hoặc Cloud Backup restore job, kiểm tra versions/metadata.
4. Tạo ECS disks từ copied snapshots hoặc triển khai Java/ACK bằng IaC và image ở ACR.
5. Restore NAS/PVC và event data theo kế hoạch cụ thể.
6. Đối chiếu database schema, IAM/DB accounts, secrets và external APIs.
7. Kiểm tra restore consistency theo manifest, row counts, checksums và business invariants.

### Giai đoạn 3: phục hồi ứng dụng

1. Deploy Spring Boot với cấu hình Region B, endpoint RDS/OSS mới và service roles đã cấp.
2. Kiểm tra readiness/liveness, logs, traces và HTTP smoke tests.
3. Chạy **synthetic business transactions không có tiền thật**, test upload invoice, outbox, event consumer idempotency.
4. Gắn ALB/Ingress/Global Traffic Manager hoặc DNS failover khi dịch vụ thực sự sẵn sàng.
5. Kiểm soát client DNS cache/connection pooling, TTL và traffic drains.
6. Giám sát 5xx, p95/p99, RDS connections và queue lag trong observation window.
7. Công bố **RPO thực đo và RTO thực đo**, dữ liệu mất hoặc chờ reconciliation.

### Giai đoạn 4: chống tác động dây chuyền

- Đảm bảo Region A không tự phục hồi và bắt đầu nhận writes song song khi Region B đã active.
- Đảm bảo CRR hoặc DTS cũ không overwrite dữ liệu Region B bằng trạng thái cũ/sai.
- Không tự xóa backup set hoặc restore volume sau smoke test một lần.
- Lưu incident timeline, evidence và action IDs để audit.

## 21. Failback: quay về Region A còn khó hơn failover

Khi Region A khỏe lại, dữ liệu production đã tiếp tục thay đổi tại Region B. Không thể chỉ đổi DNS về Region A vì sẽ **mất các writes mới**.

Quy trình gợi ý:

1. Region B tiếp tục là **source of truth**; xác định commit/transaction checkpoint.
2. Chuẩn bị Region A bằng restore/rebuild mới, tránh dùng bản database cũ làm active.
3. Thiết kế **reverse synchronization** (DTS hoặc migration phù hợp), kiểm tra topology/engine/routing và conflicts.
4. Kiểm tra consistency RDS/OSS/events, replay hoặc reconciliation cho eventual workflows.
5. Freeze hoặc drain writes trong change window, đợi replication catch-up và xác minh zero/acceptable lag.
6. Chuyển traffic về Region A; quan sát và rollback theo tiêu chí định lượng.
7. Chỉ dừng reverse sync/xóa Region B sau thời gian giữ backup và approval riêng.

Một kiến trúc chỉ có **one-way cross-region backup** chưa tự hỗ trợ reverse sync/failback. Điều này phải được thiết kế từ đầu, bao gồm chi phí và các ca failback drill.

## 22. Dự toán chi phí sao chép và khôi phục khác Region

Các khoản phí thường có:

| Hạng mục | Ví dụ | Lưu ý |
|---|---|---|
| Source backups | RDS automatic backups, Cloud Backup, ECS snapshots | Có quota miễn phí/giá khác theo engine/storage |
| Cross-region transfer | OSS CRR traffic, RDS geo-backup network, ECS snapshot copy traffic | Giá Region pair khác nhau |
| Destination storage | OSS bucket, RDS backup sets, copied snapshots, target backup vault | Retention có thể độc lập hoặc theo nguồn |
| RTC/acceleration | OSS RTC, transfer acceleration | Chỉ bật khi mục tiêu RPO và Region pair phù hợp |
| Encryption/KMS | CMK/API usage và key management | Khác theo sản phẩm và lựa chọn key |
| Compute standby | ECS/ACK/RDS warm-standby, ALB, NAT, ACR | Tăng tốc RTO nhưng tốn tiền |
| Restore drill | RDS instance, data retrieval, bandwidth outbound, testing | DR test cần ngân sách thường xuyên |
| Logs/monitoring | SLS, ARMS, CloudMonitor storage/query | Cần retention và access policy |
| Cleanup/retention | Snapshot copy giữ vô thời hạn nếu bỏ quên | Đặt policy riêng ở Region B |

Dự toán nên theo **dung lượng backup thực, số phiên bản giữ, incremental changes/day và peak traffic** thay vì giả sử “Region B bằng đúng 100% cost của Region A”. Ví dụ OSS CRR có phí traffic và request; Cloud Backup cross-region có storage + transfer; ECS snapshot copy có snapshot storage + transfer + KMS tùy chọn; RDS cross-region có storage và network tương ứng.

**Chú ý về giá/đơn vị:** bảng giá nhà cung cấp có thể khác Region, edition, billing model và giai đoạn. Không đưa một mức USD/GB cố định từ ví dụ này vào ngân sách production; lấy bảng giá chính thức tại thời điểm mua.

## 23. Troubleshooting khi bản backup khác Region chậm hoặc thiếu

| Triệu chứng | Khả năng nguyên nhân | Bước kiểm tra ưu tiên |
|---|---|---|
| RDS cross-region bật nhưng chưa có backup set | Local backup chưa hoàn tất, storage/engine không hỗ trợ | Kiểm tra local backup policy và Region pair |
| RDS không có log recovery point mới | Cross-region log backup chưa bật hoặc mới bật | Kiểm tra log switch, thời điểm bật và chuỗi logs |
| RDS cloud disk source bị release | Backup cross-region có thể không được giữ | Kiểm tra docs storage type, không release khi chưa có backup độc lập |
| OSS CRR historical 0% lâu | Scan object list chưa cập nhật progress hoặc quyền sai | Kiểm tra destination objects/capacity, RAM policy |
| OSS CRR lag nhiều giờ | Service bandwidth/RTC unsupported, nhiều objects, quota | Xem progress/bandwidth, support escalation |
| OSS destination thiếu object | Prefix rule, storage class unsupported, KMS, deletion propagated | Kiểm tra versioning, filters, source event |
| OSS object bị overwrite | CRR destination có object cùng key, write trực tiếp | Kiểm tra version IDs/destination write policy |
| Cloud Backup target vault thiếu restore point | Source archive tier, unsupported vault type hoặc replication lag | Kiểm tra standard-tier points và target vault |
| ECS snapshot copy failed | Snapshot archived, encryption/KMS, Region/quota | Kiểm tra source state/key/console errors |
| DTS incremental lag tăng | Source write > throughput/RPS, target slow, large transactions | Xem DTS task specs, throttling, destination DB |
| Copy Mbps thấp nhưng link idle | QPS/CPU/disk/API bottleneck chứ không phải network | Bảng throughput theo từng stage |
| Tăng concurrency làm lỗi 429/503 | Vượt quota hoặc rate limit | Giảm concurrency, backoff+jitter |
| Restore job completed nhưng app lỗi | Thiếu secrets/roles, schema, DNS, queue or files | Business smoke + consistency tests |
| RPO dashboard đẹp nhưng restore thiếu dữ liệu | Dùng backup job start time thay restore point | Đổi metric sang verified recovery point |
| Bản copy tồn tại nhưng không decrypt được | Destination KMS key bị vô hiệu/hạn quyền | Thử restore với DR role, audit key |
| Region B thiếu capacity lúc thảm họa | Chưa reserve/quota hoặc Region support thay đổi | Pre-provision critical resources và DR drill |

### 23.1. Quy trình chẩn đoán ngắn

~~~mermaid
flowchart TD
    L["Recovery point Region B quá cũ"] --> S{"Source backup/job OK?"}
    S -- "Không" --> SX["Sửa source backup policy/agent"]
    S -- "Có" --> T{"Transfer job/progress có chạy?"}
    T -- "Không" --> PERM["Kiểm tra supported route, RAM/KMS/vault policy"]
    T -- "Có" --> B{"Backlog có giảm?"}
    B -- "Không" --> BOT["Đo bottleneck read/network/API/write và throttle"]
    B -- "Có" --> REST["Kiểm tra destination recovery set usable"]
    REST --> TEST["Restore drill + business consistency"]
    BOT --> SUP["Tăng capacity/đổi window/escalate support"]
~~~

Luôn bắt đầu từ **mốc thời gian và loại recovery point cần khôi phục**, rồi mới điều tra throughput. Có hệ thống đang chậm thật; cũng có hệ thống copy xong nhưng không index/hiển thị progress theo thời gian thực.

## 24. Bài thực hành: phục hồi Spring Boot tại Region dự phòng

**Kịch bản sandbox:** App Java `order-api` chạy trên ECS hoặc ACK ở Region A, dữ liệu đơn hàng trong RDS MySQL, hóa đơn trong OSS, một ECS data disk giả lập chứa files. Region B là vùng khôi phục được phép theo tài khoản. Dữ liệu là giả, không dùng tên khách hàng/credit card thật.

### Phần A — Inventory và thiết kế mục tiêu

1. Vẽ sơ đồ Region A/B, dependency/backup paths, VPC/SG/KMS/ACR và destination services.
2. Chọn RPO/RTO minh họa: orders 1 giờ, invoices 2 giờ, Java stateless 4 giờ.
3. Thu thập baseline: DB logical size, OSS object sizes/counts, snapshot size, changes/day và peak changes/hour.
4. Tạo bảng tính lý thuyết 500 GiB/200 Mbps/70% và sizing 30 GiB trong 2 giờ.
5. Xác định phương án theo loại tài nguyên và supported Region pair, quotas và data residency.

### Phần B — Tạo bản sao ở Region B

1. RDS sandbox: tạo một backup hợp lệ và bật **cross-region backup** khi instance/Region hỗ trợ; bật log copy nếu cần và được hỗ trợ.
2. OSS sandbox: tạo bucket B khác Region, bật versioning và CRR theo lựa chọn **không replicate destructive deletions** nếu chính sách DR yêu cầu và dịch vụ hỗ trợ.
3. ECS sandbox: tạo snapshot data disk, copy sang Region B; với encrypted snapshot, cấu hình KMS key và thử decrypt.
4. Cloud Backup sandbox: tạo backup vault và replication target vault khi nguồn và vùng được hỗ trợ.
5. Ghi start/completion timestamps, volume/objects, restore-point IDs, cost estimate và phát hiện errors.

### Phần C — Kiểm tra băng thông và backlog

1. Theo dõi RDS cross-region backup sets, OSS historical/incremental progress, ECS snapshot copy progress và Cloud Backup target points.
2. Ghi **bytes transferred** và elapsed time; tính throughput hiệu dụng, so với ước lượng.
3. Tạo object changes giả lập để đo incremental lag, ghi timestamp nguồn/đích.
4. Với job do người học tự điều khiển, thử giới hạn concurrency/bandwidth; không áp bandwidth limit vào service-managed copy khi không có API hỗ trợ.
5. Nếu dùng DTS sandbox, đặt throttle full/incremental nhỏ hơn load capacity và quan sát lag khi tăng nguồn writes.
6. Đối chiếu p95 Java/RDS CPU trước–sau để biết copy có ảnh hưởng workload không.

### Phần D — Diễn tập restore

1. Giả định Region A không dùng được, **không xóa Region A thật**.
2. Khôi phục RDS vào **instance mới** ở Region B từ backup set; ghi version, restore time và tính dữ liệu thiếu.
3. Đọc OSS objects ở destination bucket hoặc chạy Cloud Backup restore sang bucket mới.
4. Tạo ECS từ image/IaC và attach disk phục hồi từ snapshot; deploy image Java có digest biết trước.
5. Kết nối Spring Boot với RDS/OSS B bằng RAM/KMS/DB accounts đúng; chạy test orders/invoices/outbox.
6. So record counts, object checksums/version IDs và một loạt business invariants.
7. Ghi RPO/RTO **đạt được**, mọi khác biệt dữ liệu, không ghi “đạt” nếu restore chưa xong.
8. Dọn **đúng resource sandbox** sau khi giữ evidence theo chính sách; không xóa production backup set/vault.

### Phần E — Báo cáo

Một báo cáo đạt yêu cầu phải có:

- Topology/Region pairs và danh sách datasets.
- RPO/RTO objectives đối chiếu actual restore results.
- Bảng sizes/throughput/backlog có đơn vị và assumptions.
- Backup/replication configuration theo từng sản phẩm, các giới hạn và permission.
- Source point, destination point, restore job ID, restore validation.
- Security/KMS/immutability checks và chi phí/retention.
- Runbook failover/failback, rủi ro split-brain và owner.

## 25. Ma trận kiểm thử bảo vệ và hiệu năng

| ID | Điều kiện | Kết quả mong đợi |
|---|---|---|
| B01 | RDS chỉ bật local backup | Không mặc định có cross-region recovery point |
| B02 | RDS bật cross-region nhưng local backup chưa xong | Không coi transfer đã có điểm hoàn chỉnh |
| B03 | RDS cloud disk cross-region restore | Chọn **instance mới ở đích** theo điều kiện docs |
| B04 | RDS cross-region log copy bật sau khi log cũ đã sinh | Không giả định backfill tất cả logs cũ |
| B05 | RDS instance nguồn bị release | Kiểm tra storage-type retention trước, không xóa mù |
| B06 | OSS CRR mới, historical data chưa bật | Objects cũ có thể chưa nằm ở đích |
| B07 | OSS CRR source delete | Xác nhận delete markers/config và khả năng recover version |
| B08 | OSS CRR xóa vĩnh viễn version | Không để destructive deletion lan sang bản sao chống mất dữ liệu |
| B09 | OSS RTC không thuộc Region pair hỗ trợ | Không hứa 99,99% trong 10 phút |
| B10 | OSS bucket có rất nhiều objects nhỏ | QPS/listing/metadata gây bottleneck |
| B11 | CRR progress 0% lâu | Xem source permissions và destination traffic trước khi kết luận stuck |
| B12 | Cloud Backup target vault nhận điểm standard tier | Restore point xuất hiện và restore được |
| B13 | Cloud Backup source chuyển sang archive tier | Kiểm tra target point lifecycle/deletion |
| B14 | Cloud Backup replication relationship stopped | New backups không tiếp tục tự replicate |
| B15 | ECS snapshot archived | Copy cross-region bị hạn chế theo tính năng hiện hành |
| B16 | ECS copied snapshot thiếu source retention/tags | Đặt policy đích, không tích phí vô thời hạn |
| B17 | ECS encrypted snapshot copy | KMS key/Decrypt tại đích hợp lệ |
| B18 | DTS full sync không throttle | Phát hiện source/target DB load bất thường |
| B19 | DTS incremental throttle thấp hơn write rate | Lag/backlog tăng, alert phát hiện |
| B20 | 500 GiB qua 200 Mbps ở 70% | Cận dưới khoảng 8,5 giờ |
| B21 | Giảm băng thông nhưng muốn RPO 5 phút | Policy gate yêu cầu thiết kế lại capacity |
| B22 | Copy metrics thiếu source data | Không coi zero errors là copy success |
| B23 | RDS restored nhưng OSS invoice thiếu | Business consistency test FAIL |
| B24 | Restore chỉ có backup set nhưng thiếu KMS key | Không thành công; bảo vệ key & roles |
| B25 | Failover mà cả Regions nhận writes | Split-brain được ngăn bởi fencing/ownership |
| B26 | Failback khi Region B đã có writes | Reverse sync/reconciliation trước khi chuyển |
| B27 | Admin xóa backup source | Target data policy phải được kiểm tra độc lập |
| B28 | Cross-border transfer chưa được phê duyệt | Compliance gate FAIL |
| B29 | Restore job success nhưng Java smoke test lỗi | Không đánh dấu DR PASS |
| B30 | Cleanup sandbox | Chỉ xóa ID tài nguyên test, giữ backup production |

## 26. Checklist triển khai production

- [ ] Có inventory datasets, chủ sở hữu, dữ liệu nhạy cảm và source/destination Region.
- [ ] Chọn Region pair và storage/engine support cho **từng sản phẩm**, không suy từ việc Region B tồn tại.
- [ ] RPO/RTO do business phê duyệt và được kiểm chứng theo actual restore points.
- [ ] Phân biệt backup điểm thời gian với replication async và warm standby.
- [ ] Biết backup schedule nguồn, target lag và retention của mỗi nguồn.
- [ ] RDS cross-region backup đã bật, log copy theo yêu cầu và có recovery point ở Region đích.
- [ ] RDS storage type/engine và retention sau release được kiểm tra trước thay đổi destroy.
- [ ] OSS CRR historical/delete/versioning rules được duyệt và thử nghiệm.
- [ ] Với yêu cầu RPO ngắn, đã kiểm tra OSS RTC/Region support và điều kiện billing/limits.
- [ ] Cloud Backup target vault loại đúng, standard-tier copy/retention/lifecycle đã xác minh.
- [ ] ECS snapshots ở đích có policy retention riêng, không copy archived snapshot sai kỳ vọng.
- [ ] KMS keys, RAM/STS roles và khả năng decrypt tại Region B đã được kiểm thử.
- [ ] Đã đo effective transfer throughput, source change rate, backlog và peak window.
- [ ] Có bandwidth/concurrency budget, không khiến Java/RDS production vượt latency/CPU SLO.
- [ ] Có cảnh báo backup/job failure, data freshness, missing telemetry và restore drill failures.
- [ ] Có retention/immutability/off-account separation khi chính sách dữ liệu yêu cầu.
- [ ] Có VPC/SG/DNS/TLS/ACR/IaC, quotas và cost budget cho Region dự phòng.
- [ ] Có business consistency checks giữa RDS, OSS, event queue và outbox.
- [ ] Có runbook failover/failback, fencing chống split-brain và quản lý writes trong cutover.
- [ ] Diễn tập restore được trên Region B bằng role/khoá/capacity thực sự có quyền.
- [ ] Không xóa source backup hoặc resource data khi chưa có bằng chứng khôi phục độc lập.
- [ ] Có lịch kiểm tra/retention cleanup để tránh snapshot copy giữ vô thời hạn.

## 27. Câu hỏi tự kiểm tra

1. Vì sao HA multi-AZ không đủ khi toàn bộ Region gặp sự cố?
2. Backup khác OSS CRR và DTS synchronization như thế nào trong tình huống xóa nhầm?
3. RPO được đo từ thời điểm bắt đầu backup hay newest restorable recovery point?
4. Vì sao bật cross-region RDS backup không tự tạo một lịch mới mỗi 10 phút?
5. Với RDS MySQL cloud disk, có điều gì đặc biệt khi release source instance?
6. Vì sao RDS cloud disk cross-region restore phải chọn instance mới ở đích theo tài liệu?
7. OSS CRR replicate deletion có thể làm suy yếu mục tiêu DR ra sao?
8. RTC có bảo đảm mọi object và mọi Region pair trong 10 phút không?
9. Khi OSS historical progress 0%, hai nguyên nhân cần kiểm tra là gì?
10. Cross-region Cloud Backup target vault có thể dùng làm nơi chạy backup plan mới không?
11. Khi source vault chuyển backup từ standard sang archive, điều gì cần kiểm tra ở target?
12. ECS copied snapshot có kế thừa retention và tags từ source không?
13. Vì sao snapshot disk tồn tại chưa chứng minh database Java application restore consistent?
14. Tại sao 500 GiB qua 200 Mbps, eta 70% mất khoảng 8,5 giờ theo cận dưới?
15. Mbps khác MB/s ra sao, tại sao phải phân biệt GiB và GB?
16. Nếu nguồn đổi 50 GiB/giờ mà chỉ copy được 29 GiB/giờ, backlog tăng thế nào?
17. Những bottlenecks nào ngoài network có thể làm replication chậm?
18. Vì sao tăng số concurrent transfers có thể làm throughput giảm?
19. DTS throttling giảm load production nhưng tác động gì đến RPO?
20. Vì sao copy RDS/OSS managed service không nhất thiết đi qua ECS NIC?
21. Backup KMS encrypted nhưng Region B không có quyền decrypt sẽ gặp gì?
22. Region B có RDS backup và OSS CRR nhưng Java mất image/secret thì có DR chưa?
23. Tại sao phải giữ recovery manifest liên kết timestamps của RDS/OSS/queue?
24. RTO bao gồm những bước nào ngoài thời gian restore dữ liệu?
25. Vì sao sau failover không thể chỉ đổi DNS quay Region A để failback?
26. Backup lock/immutability khác versioning và delete marker thế nào?
27. Trong restore drill, những chỉ số và business invariants cần kiểm tra là gì?
28. Đâu là các khoản chi phí thường bị bỏ sót khi dùng backup khác Region?

## 28. Tài liệu tham khảo chính thức

Tài liệu dưới đây được tham chiếu theo nội dung Alibaba Cloud năm 2026. Thực tế hỗ trợ, menu, billing và Region pair thay đổi theo dịch vụ/engine/edition. Cần đọc phiên bản hiện hành trước khi bật production hoặc xóa resource nguồn.

### ApsaraDB RDS và backup database

- [RDS MySQL — Cross-region backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-cross-region-backup-feature-of-an-apsaradb-rds-for-mysql-instance) — cơ chế copy local backups, Region, storage constraints, log backup, retention và chi phí.
- [RDS MySQL — Restore data across regions](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-the-data-of-an-apsaradb-rds-for-mysql-instance-across-regions) — restore workflows và restore-instance limitations.
- [RDS MySQL — Backup guide](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/backup-guide) — lịch backup, data/log backups và performance impact.
- [DTS — Enable throttling for data migration](https://www.alibabacloud.com/help/en/dts/user-guide/enable-throttling-for-data-migration) — giới hạn full/incremental và ảnh hưởng tới workload.
- [DTS — Configure data synchronization task](https://www.alibabacloud.com/help/en/dts/user-guide/configure-a-data-synchronization-task) — full/incremental sync speed/QPS/RPS, data validation và alerts.
- [DTS — Troubleshoot incremental synchronization lag](https://www.alibabacloud.com/help/en/dts/support/an-incremental-migration-or-synchronization-task-of-dts-is-delayed) — RPS/transaction load, task specification và diagnostics.

### OSS cross-region replication

- [OSS — Cross-region replication overview](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-overview/) — async consistency, history, delete, encryption, Region support và billing.
- [OSS — CRR within the same account](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-with-the-same-account) — Region pair, config, versioning và cảnh báo rule.
- [OSS — CRR across accounts](https://www.alibabacloud.com/help/en/oss/user-guide/cross-account-cross-region-replication) — cross-account permissions, deletion semantics và replication acceleration.
- [OSS — Replication Time Control](https://www.alibabacloud.com/help/en/oss/user-guide/rtc) — 99,99% trong 10 phút với điều kiện và Region pair được hỗ trợ.
- [OSS — Data replication troubleshooting](https://www.alibabacloud.com/help/en/oss/user-guide/data-replication-troubleshooting) — historical progress, permissions, slow replication và event notifications.
- [OSS — Limits](https://www.alibabacloud.com/help/en/oss/user-guide/limits) — requests, bandwidth và replication quota riêng.

### Cloud Backup và ECS snapshots

- [Cloud Backup — Cross-region backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/cross-region-backup) — backup vault, replication target vault, supported sources, retention và restore.
- [ECS — Copy a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/copy-a-snapshot) — KMS, retention/tags không copy, bản đầu full và pricing.
- [ECS — Snapshot overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-overview/) — snapshot data security, storage tiers và source limitations.

**Ghi nhớ:** mục tiêu của bản sao ở Region khác là **có thể khôi phục hệ thống theo RPO/RTO đã cam kết khi nguồn gặp sự cố**. Để đạt được, phải chọn đúng cơ chế theo dữ liệu, tính **băng thông thực/burst/backlog**, đo **newest complete recovery point ở đích**, bảo vệ quyền/KMS/retention, và thường xuyên **restore drill toàn ứng dụng**. Một nhãn “replication enabled” hoặc “snapshot copied” tự nó không bảo đảm dữ liệu đúng, mới hoặc khôi phục được.
