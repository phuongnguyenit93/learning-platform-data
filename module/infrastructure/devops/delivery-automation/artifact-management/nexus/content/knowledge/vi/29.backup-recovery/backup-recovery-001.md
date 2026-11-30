# Xác định mục tiêu mất dữ liệu cho phép và thời gian khôi phục

## 1. Vì sao cần xác định RPO và RTO trước khi chọn cách backup?

Nexus Repository lưu metadata và cấu hình trong database, còn nội dung nhị phân của component/asset nằm trong blob store. Các thành phần này liên kết với nhau: database tham chiếu tới artifact trong storage; blob store có metadata đi kèm binary; cấu hình repository và node identity giúp Nexus diễn giải dữ liệu sau khi khởi động.

Vì vậy, một bản backup chỉ có database hoặc chỉ có blob store không đủ để khôi phục một Nexus instance hoàn chỉnh. Ngay cả khi cả hai bản backup đều tồn tại, nếu chúng được tạo tại những thời điểm không tương thích, database có thể tham chiếu blob chưa được backup hoặc blob được restore nhưng database không còn metadata tương ứng.

Trước khi chọn lịch backup, storage replication hay disaster recovery (DR), operator phải trả lời hai câu hỏi:

- **Recovery Point Objective (RPO):** tổ chức chấp nhận mất tối đa bao nhiêu dữ liệu hoặc thay đổi phát sinh trước thời điểm sự cố?
- **Recovery Time Objective (RTO):** tổ chức chấp nhận dịch vụ cần bao lâu để phục hồi tới mức nghiệp vụ có thể sử dụng lại?

Hai mục tiêu này là yêu cầu nghiệp vụ, không phải thông số tự động được Nexus bảo đảm. Công nghệ backup/replication, kích thước database/blob store, mạng, quy trình restore, năng lực vận hành và thời gian xác minh đều quyết định kết quả thực tế.

Bài học thuộc chương **Sao lưu và phục hồi**, trong module vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong build và release. Bài tập trung vào cách xác định RPO/RTO có thể đo được, chuyển yêu cầu thành kiến trúc backup, tính ngân sách thời gian phục hồi và kiểm chứng bằng restore drill.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt RPO, RTO, MTD/MAO và backup retention.
2. Xác định dữ liệu và luồng nghiệp vụ quan trọng cần bảo vệ trong Nexus.
3. Tính RPO từ tần suất backup/replication và dữ liệu có thể mất.
4. Tính RTO bằng tổng thời gian phát hiện, quyết định, khôi phục, kiểm tra và mở lại dịch vụ.
5. Phân biệt yêu cầu consistency giữa database, blob store và file-system data.
6. Chọn mức backup/DR phù hợp với H2, PostgreSQL, File store, S3 và Azure.
7. Viết service tier, recovery matrix và tiêu chí nghiệm thu.
8. Chứng minh RPO/RTO bằng restore test thay vì chỉ dựa vào trạng thái job backup.

> **Phạm vi:** Nexus Repository 3 self-hosted. Quy trình phụ thuộc database, blob store, deployment pattern và phiên bản. Các mục tiêu 15 phút/5 phút/1 giờ được Sonatype công bố cho một kiến trúc Cross-Region DR AWS cụ thể; đây không phải cam kết mặc định cho mọi Nexus deployment.

## 2. Định nghĩa chính xác các mục tiêu

### 2.1. Recovery Point Objective (RPO)

RPO là khoảng thời gian tối đa dữ liệu được phép mất khi phục hồi từ sự cố. Có thể diễn đạt thành:

~~~text
RPO = khoảng cách thời gian tối đa giữa thời điểm xảy ra sự cố
      và recovery point hợp lệ cuối cùng mà hệ thống có thể sử dụng
~~~

Ví dụ:
- RPO = 24 giờ: doanh nghiệp chấp nhận mất tối đa một ngày thay đổi.
- RPO = 4 giờ: recovery point phải đủ mới để giới hạn phần thay đổi bị mất trong bốn giờ.
- RPO = 15 phút: dữ liệu cần được bảo vệ/replicate đủ thường xuyên để giới hạn khoảng mất dữ liệu ở mức này.

RPO không có nghĩa cứ chạy backup mỗi bốn giờ thì chắc chắn đạt RPO bốn giờ. Backup có thể thất bại, kéo dài nhiều giờ, không nhất quán giữa database và blob store hoặc không restore được. Cần tính theo **recovery point hoàn chỉnh, đã xác minh**, không theo lịch dự kiến.

### 2.2. Recovery Time Objective (RTO)

RTO là thời gian tối đa từ khi dịch vụ bị gián đoạn cho tới khi khôi phục được mức dịch vụ đã định nghĩa.

~~~text
RTO = thời gian phát hiện
    + thời gian xác nhận và quyết định phục hồi
    + thời gian chuẩn bị môi trường
    + thời gian restore database
    + thời gian restore/attach blob store và file-system data
    + thời gian khởi động và kiểm tra Nexus
    + thời gian xác minh artifact/client
    + thời gian mở lại traffic
~~~

Nếu tổ chức chỉ đo tới lúc process Nexus chuyển sang Running, RTO sẽ bị đánh giá thấp. Consumer có thể vẫn không resolve được component, registry chưa phục vụ đúng digest hoặc search/browse metadata chưa nhất quán.

Cần định nghĩa rõ **service restored**. Ví dụ: user đăng nhập được, consumer resolve package, tải được artifact quan trọng, publisher test có thể publish vào repository phù hợp, request error rate trở về ngưỡng chấp nhận và monitoring hoạt động.

### 2.3. Các khái niệm liên quan

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| RPO | Chấp nhận mất bao nhiêu dữ liệu? | Tối đa 30 phút thay đổi |
| RTO | Chấp nhận mất dịch vụ bao lâu? | Dịch vụ trở lại trong 2 giờ |
| MTD/MAO | Thời gian gián đoạn tối đa trước khi tác động nghiệp vụ không thể chấp nhận | 8 giờ |
| Backup retention | Giữ được các recovery point trong bao lâu? | 35 ngày daily, 12 tháng monthly |
| Backup frequency | Tạo recovery point thường xuyên đến mức nào? | Mỗi 4 giờ |
| Replication lag | Dữ liệu secondary chậm hơn primary bao lâu? | p95 8 phút |
| Restore time | Mất bao lâu để restore một thành phần? | PostgreSQL 25 phút |
| Service recovery | Mất bao lâu tới lúc consumer dùng được? | 95 phút |

Retention và RPO không giống nhau. Giữ backup 90 ngày giúp quay về nhiều thời điểm cũ hơn, nhưng nếu chỉ tạo backup mỗi ngày thì RPO theo lịch backup vẫn có thể gần 24 giờ.

### 2.4. RPO và RTO là hai trục độc lập

Một hệ thống có thể:
- RPO thấp nhưng RTO cao: replication gần liên tục, nhưng failover/restore mất nhiều giờ.
- RPO cao nhưng RTO thấp: có bản snapshot gần đây được phục hồi nhanh, nhưng dữ liệu phát sinh sau snapshot có thể mất.
- Cả hai thấp: cần kiến trúc replication/failover được thiết kế và diễn tập kỹ.
- Cả hai cao: phù hợp dữ liệu ít quan trọng hoặc có thể tái tạo dễ dàng, nhưng phải được owner chấp thuận.

~~~mermaid
quadrantChart
    title Đánh giá phương án theo RPO và RTO
    x-axis RPO thấp --> RPO cao
    y-axis RTO thấp --> RTO cao
    quadrant-1 Mất dữ liệu ít, downtime dài
    quadrant-2 Mục tiêu khôi phục tốt
    quadrant-3 Mất dữ liệu nhiều, downtime dài
    quadrant-4 Mất dữ liệu nhiều, phục hồi nhanh
~~~

## 3. Xác định phạm vi dữ liệu cần phục hồi

Trước khi chọn con số RPO/RTO, lập inventory thành phần. Nexus không chỉ là một database hoặc một thư mục artifact.

| Thành phần | Nội dung | Tác động nếu thiếu |
|---|---|---|
| Database | Component/asset metadata, repository config, security/configuration state và các tham chiếu | Nexus không biết đầy đủ artifact hoặc cấu hình |
| Blob store | Binary artifact, metadata file liên quan, nội dung package/image | Download lỗi hoặc database tham chiếu tới blob không tồn tại |
| Application/data configuration | Cấu hình triển khai, plugin/configuration cần thiết, keystore/certificates theo thiết kế | Khởi động sai hoặc behavior khác trước sự cố |
| Node ID | Identity của Nexus instance | Blob storage metrics và một số report có thể không hoạt động đúng sau restore/move |
| External secrets | Credential, token, encryption material và certificate được quản lý ngoài Nexus | Client/proxy/integration không kết nối được |
| DNS/ingress/load balancer | URL, TLS và routing tới instance | Dịch vụ đã chạy nhưng consumer không truy cập được |
| CI/CD và automation config | Pipeline, publisher identity, deployment URL | Không thể publish/release như trước |
| Monitoring/logging | Metrics/log shipping, alert rules, dashboards | Khó phát hiện service đã phục hồi đầy đủ |

Sonatype yêu cầu xem xét database, blob stores và file-system data trong backup plan. Node ID nằm trong thư mục data directory:

~~~text
$data-dir/keystores/node/
~~~

Khi restore hoặc chuyển server, đặt lại các file node ID đúng location trước khi khởi động Nexus theo tài liệu tương ứng. Bảo vệ application directory và data directory theo đúng cách triển khai; xác minh đường dẫn thực tế thay vì giả định mọi installation dùng default.

### 3.1. Phân loại dữ liệu theo khả năng tái tạo

Không phải mọi repository có cùng giá trị nghiệp vụ:

- **Proxy cache:** một số nội dung có thể tải lại từ upstream, nhưng không phải lúc nào upstream cũng còn giữ version cũ hoặc luôn sẵn sàng. Cần xác định dependency quan trọng.
- **Hosted release:** artifact nội bộ đã phát hành có thể không tái tạo chính xác nếu thiếu source/build environment hoặc dependency cũ. Thường có yêu cầu bảo vệ cao.
- **Snapshot/incoming:** có thể tái tạo từ source và pipeline, nhưng mất dữ liệu có thể làm gián đoạn QA hoặc điều tra.
- **Container images:** digest, manifest và layer đã được production tham chiếu có thể rất khó tái tạo sau khi image bị xóa.
- **Metadata/configuration:** không thể suy ra đầy đủ chỉ từ file binary; database backup là thiết yếu.

Phân loại theo owner, criticality, khả năng tái tạo và consumer thực tế. Không mặc định proxy cache có thể bỏ qua backup trong mọi hệ thống.

## 4. Đo mức độ quan trọng của Nexus đối với nghiệp vụ

Xác định consumer và chi phí gián đoạn trước khi đề xuất RPO/RTO.

### 4.1. Câu hỏi với owner

1. Có bao nhiêu team/pipeline phụ thuộc Nexus?
2. Production deployment có kéo artifact trực tiếp từ Nexus không?
3. Build release có thể dừng bao lâu trước khi ảnh hưởng lịch phát hành?
4. Artifact hosted có thể build lại từ source không? Dependency bên ngoài có còn tồn tại không?
5. Có repository dùng trong môi trường regulated/audit không?
6. Có thể chuyển consumer sang instance/region dự phòng không?
7. Ai có quyền quyết định failover và ai thực hiện restore?
8. Consumer cần những thao tác nào để xác nhận Nexus đã phục hồi?

### 4.2. Ma trận tác động

| Mức | Đặc điểm | Ví dụ yêu cầu khởi đầu |
|---|---|---|
| Critical | Production runtime hoặc nhiều release pipeline phụ thuộc trực tiếp; không có workaround | RPO tính bằng phút, RTO tính bằng giờ hoặc thấp hơn theo business case |
| High | Nhiều team build/release bị dừng; có workaround ngắn hạn | RPO dưới vài giờ, RTO trong cùng ngày làm việc |
| Standard | Chủ yếu ảnh hưởng development/test; có thể dùng cache/alternate source | RPO trong ngày, RTO trong ngày hoặc ngày kế tiếp |
| Low | Dữ liệu dễ tái tạo, gián đoạn ít tác động | RPO/RTO dài hơn theo thỏa thuận |

Đây là phân loại để khởi tạo cuộc trao đổi, không phải SLA mặc định hoặc khuyến nghị chung cho mọi tổ chức. Owner nghiệp vụ phải xác nhận mức chấp nhận rủi ro.

### 4.3. Chọn dịch vụ theo consumer, không theo một con số chung

Nếu production image và Maven release đều phụ thuộc Nexus, có thể cần mục tiêu khác nhau theo loại dữ liệu hoặc repository:
- Database metadata có thể được replicate với RPO riêng.
- Blob store có thể có replication lag khác database.
- Release repositories cần integrity/retention cao hơn cache có thể tải lại.
- Monitoring, DNS và ingress cần được phục hồi cùng dịch vụ.

Một service-level RPO tổng thể chỉ đạt khi các phần dữ liệu cần cho cùng recovery point được phục hồi nhất quán. Không lấy RPO 5 phút của database làm RPO tổng thể nếu blob store lag 30 phút.

## 5. Xác định RPO từ backup và replication

### 5.1. Backup định kỳ

Với full backup định kỳ, một ước lượng RPO đơn giản là khoảng thời gian giữa hai recovery points thành công. Nếu backup chạy mỗi 6 giờ và mọi lần đều thành công, điểm backup gần nhất trước sự cố có thể cũ gần 6 giờ.

Nhưng thực tế còn có:
- Backup duration.
- Task bị trễ hoặc fail.
- Khoảng chênh giữa database và blob store backup.
- Replication lag.
- Thời gian phát hiện sự cố.
- Khả năng restore và xác minh.

Không dùng công thức tần suất backup = RPO làm cam kết. Đo age của **recovery set hoàn chỉnh**.

Ví dụ:
- Database backup hoàn tất 01:00.
- Blob store snapshot/backup tương ứng hoàn tất 01:18.
- Sự cố xảy ra 04:50.
- Recovery set gần nhất được xác nhận phù hợp bắt đầu lúc 01:00.

Khoảng mất dữ liệu có thể gần 3 giờ 50 phút, nhưng phải xác định consistency window và dữ liệu phát sinh trong 18 phút backup lệch nhau. Chỉ khi phương pháp backup hỗ trợ recovery point tương ứng mới được công bố RPO như một giá trị tin cậy.

### 5.2. Continuous replication

Replication có thể giảm RPO bằng cách truyền thay đổi liên tục hoặc gần liên tục sang vùng/đích dự phòng. Tuy nhiên cần theo dõi:
- Database replication lag.
- Blob/object replication lag.
- Replication failures/retries.
- Backlog và thời gian catch-up.
- Các object mới upload nhưng metadata chưa đồng bộ hoặc ngược lại.
- Thời điểm recovery point có thể được chọn an toàn.

Với Nexus, database và blob store có thể có RPO khác nhau. Khi failover, cần audit/reconcile dữ liệu hai phía; replication không đồng nghĩa consistency hoàn hảo.

### 5.3. Công thức theo dõi RPO thực tế

Định nghĩa cho monitoring:

~~~text
backup_age = now - timestamp_of_latest_verified_recovery_set

RPO_observed = time_of_incident - timestamp_of_latest_recoverable_consistent_point
~~~

Đối với replication:

~~~text
replication_lag = source_latest_committed_time - target_latest_confirmed_time
~~~

Đây là các đại lượng vận hành. Cần xác định timestamp dựa trên backup catalog/replication watermark, không dựa vào thời gian file được copy xong nếu database/blob chưa đạt điểm nhất quán.

## 6. Tính RTO bằng ngân sách thời gian

RTO phải bao gồm toàn bộ quá trình từ phát hiện tới consumer hoạt động.

Ví dụ ngân sách minh họa:

| Công đoạn | Thời gian kế hoạch |
|---|---:|
| Detect và declare incident | 5 phút |
| Chọn restore/failover và phê duyệt | 10 phút |
| Chuẩn bị compute/network/secrets | 10 phút |
| Restore database | 20 phút |
| Attach/restore blob store và file-system data | 25 phút |
| Khởi động Nexus và chờ startup | 10 phút |
| Data consistency check và repair nếu cần | 15 phút |
| Smoke test package/container clients | 10 phút |
| Mở traffic và xác nhận consumer | 5 phút |
| **Tổng** | **110 phút** |

Nếu RTO cam kết là 2 giờ, ngân sách 110 phút chỉ còn 10 phút dự phòng. Nếu thời gian restore thực tế dao động lớn, thiết kế này chưa đủ margin.

### 6.1. Các yếu tố làm RTO dài hơn dự kiến

- Database lớn hoặc restore throughput thấp.
- Blob store nhiều TB, object count rất lớn hoặc hàng triệu file nhỏ.
- Cross-region bandwidth bị giới hạn.
- Cloud API throttling hoặc replication chưa catch up.
- Thiếu compute/network/permissions ở DR region.
- TLS, DNS, load balancer hoặc secret chưa sẵn sàng.
- Nexus startup/reindex/repair tốn thời gian.
- Metadata và blob store không đồng bộ, cần Data Repair.
- Người có quyền phê duyệt không sẵn sàng.
- Smoke test chỉ bắt đầu sau khi mở toàn bộ traffic thay vì chuẩn bị song song.

### 6.2. Chia RTO thành các mốc

Để điều hành sự cố, đặt mốc:
- T0: alert/incident detected.
- T1: quyết định restore hoặc failover.
- T2: database và storage đã sẵn sàng.
- T3: Nexus khởi động và không có lỗi startup nghiêm trọng.
- T4: kiểm tra metadata/blob consistency đạt.
- T5: client tiêu biểu resolve/download thành công.
- T6: traffic production được mở và owner xác nhận.

Dashboard hiển thị thời gian mỗi mốc; sau mỗi drill, so với ngân sách. Nhờ vậy có thể chỉ ra bước nào làm RTO vượt mục tiêu.

## 7. Backup consistency: database và blob store phải đi cùng nhau

Database và blob store là hai nguồn dữ liệu có liên hệ. Sonatype yêu cầu lên lịch backup database và repository data ở thời điểm gần nhau để giảm khác biệt state.

Trong PostgreSQL-backed deployments, Nexus không cung cấp global read-only mode. Ngay cả một số download request cũng có thể cập nhật metadata trong database. Nếu cần consistency mạnh nhất giữa PostgreSQL và blob store, tài liệu Sonatype khuyến nghị dừng Nexus trong backup window.

Có ba chiến lược thường gặp:

### 7.1. Quiesce/stop Nexus rồi backup

- Đưa client/pipeline vào maintenance hoặc read-only ở lớp ingress phù hợp.
- Dừng Nexus theo runbook.
- Backup PostgreSQL và blob store/file-system data tại cùng cửa sổ.
- Backup configuration và node ID.
- Xác minh artifact/backup metadata.
- Khởi động lại và kiểm tra request.

Ưu điểm là tạo một khoảng nhất quán mạnh hơn. Nhược điểm là có downtime, backup window có thể dài với blob store lớn.

### 7.2. Snapshot/backup gần đồng thời khi có cơ chế nhất quán của hạ tầng

Có thể dùng snapshot database và storage theo quy trình provider hỗ trợ. Phải hiểu rõ:
- Snapshot là crash-consistent hay application-consistent.
- Database có cần WAL/PITR không.
- Blob object mới/đang upload được xử lý thế nào.
- Replication lag giữa database và object storage.
- Khả năng restore cả hai về recovery point tương ứng.

Không gọi hai snapshot “đồng thời” chỉ vì chúng được tạo trong cùng một giờ. Phải ghi timestamp/watermark và kiểm tra consistency.

### 7.3. Replication đa vùng với reconciliation

Kịch bản DR có thể dùng PostgreSQL replication và blob storage replication. Trong failover, secondary có thể nhận database và blob store ở những recovery point khác nhau. Cần:
- Lưu watermark replication.
- Xác định thời gian outage.
- Giữ evidence để truy vết asset có thể mất.
- Chạy workflow data repair/reconciliation được Sonatype hỗ trợ.
- Sau reconciliation, chạy các task metadata/index rebuild cần thiết theo tài liệu phiên bản.

Không mở lại toàn bộ consumer trước khi hiểu tác động consistency.

## 8. RPO/RTO theo database backend

### 8.1. PostgreSQL

PostgreSQL là lựa chọn được Sonatype khuyến nghị cho production deployments. Backup database được thực hiện ngoài Nexus bằng công cụ native của PostgreSQL hoặc dịch vụ backup của infrastructure provider.

Kế hoạch cần:
- Xác định RPO/RTO trước khi chọn backup method.
- Chọn physical backup, snapshot, WAL archiving/PITR hoặc managed database backup phù hợp.
- Đồng bộ database recovery point với blob store/file-system data.
- Kiểm tra restore procedure ở phiên bản PostgreSQL mục tiêu.
- Xác định failover endpoint/credential/network.
- Đo database restore và recovery time dưới kích thước gần production.

Không có một task backup PostgreSQL chung trong Nexus tương đương H2 Backup task. Không tìm một nút Nexus UI để thay thế trách nhiệm backup của DBA/provider.

### 8.2. H2

Nexus cung cấp Admin - Backup H2 Database task. Khi task chạy, quyền ghi database tạm bị suspend; vì vậy task nên chạy off-hours. Task tạo file backup database, nhưng không tự backup blob store.

Sonatype cũng khuyến nghị regular offline backups của H2 database files khi Nexus đã dừng:
1. Stop Nexus.
2. Backup toàn bộ thư mục database theo quy trình.
3. Backup custom configurations và blob stores tương ứng.
4. Backup các data cần thiết khác.
5. Lưu tất cả thành một backup set.
6. Start Nexus lại.

Khi restore offline H2, phải restore toàn bộ các file database cùng một point-in-time; không ghép từng file từ nhiều bản backup. Khôi phục blob store tương ứng và node ID trước khi khởi động.

### 8.3. Database legacy

Nếu instance dùng database legacy không còn nằm trong support path của phiên bản hiện tại, phải xem ma trận upgrade/migration và backup tương ứng. Không áp dụng trực tiếp quy trình H2/PostgreSQL cho một database engine khác. Xác định database backend thực tế trước khi tính RPO/RTO.

## 9. RPO/RTO theo loại blob store

| Blob store | Bảo vệ nội dung | Thành phần cần đo |
|---|---|---|
| File-based | Snapshot/backup filesystem hoặc volume theo consistency procedure | Snapshot age, copy throughput, volume restore time |
| AWS S3 | Backup/replication bucket và versioning theo thiết kế | Replication lag, object count, bytes, restore/copy time |
| Azure Blob | Provider backup/versioning/replication theo kiến trúc | Replication lag, retention, soft-delete/restore time |
| Blob store group | Backup toàn bộ member theo đúng mapping | Member state, repository mapping, restore order |

Không chỉ ghi “S3 replication enabled”. Cần đo lag trong tải cao, thời gian catch-up, quyền IAM, destination access và khả năng đọc object sau failover.

Sonatype nêu đối với S3 replication, cả bucket nguồn và bucket đích cần bật versioning. Quy trình AWS-specific phải được kiểm tra cùng tài liệu provider hiện hành.

## 10. Xác định service tier và mục tiêu phù hợp

Ví dụ bảng phân tầng để thảo luận với business owner:

| Tier | Tác động nghiệp vụ | RPO mục tiêu ví dụ | RTO mục tiêu ví dụ | Pattern có thể đánh giá |
|---|---|---:|---:|---|
| Tier 0 | Nexus trực tiếp phục vụ release/production critical | 5–15 phút | 1–2 giờ | DB replication + blob replication + tested failover |
| Tier 1 | Nhiều team build/release phụ thuộc | 1 giờ | 4 giờ | Frequent DB/blob backups hoặc replication |
| Tier 2 | Development/test có thể trì hoãn | 4–8 giờ | 1 ngày làm việc | Scheduled backup + same-site restore |
| Tier 3 | Nội dung dễ tái tạo, ảnh hưởng thấp | 24 giờ | 2 ngày | Daily backup và documented rebuild/restore |

Các con số chỉ minh họa cách phân tầng. Một hệ thống không thể chọn Tier 0 chỉ bằng cách đặt cron 5 phút; phải có replication, capacity, operator, runbook, quyền và test đủ chứng minh.

### 10.1. Ví dụ kiến trúc AWS Cross-Region DR của Sonatype

Sonatype công bố hướng dẫn Cross-Region Disaster Recovery mới từ Nexus Repository 3.83.0 cho môi trường AWS. Trong pattern được tài liệu hóa, mục tiêu nêu:
- Blob store RPO khoảng 15 phút.
- PostgreSQL database RPO khoảng 5 phút khi dùng RDS replication.
- RTO full-service availability khoảng 1 giờ.
- Lưu audit list về asset bị mất trong failover.

Đây là mục tiêu của pattern AWS cụ thể với điều kiện replication và quy trình được tài liệu thiết kế/test; không áp dụng như cam kết cho File store, Azure, on-premises hoặc deployment không có hạ tầng tương ứng. Cần xem cả phần synchronization tasks và recovery tasks sau failover.

### 10.2. Không chọn RTO thấp hơn thời gian restore vật lý

Nếu 10 TB blob store phải copy qua đường truyền 1 Gbps, thời gian truyền lý thuyết đã là hàng chục giờ trước overhead. Chọn RTO 1 giờ trong tình huống này đòi hỏi storage đã sẵn sàng ở vùng DR hoặc dùng replication/pre-provisioned architecture; không thể giải quyết bằng tăng mức độ ưu tiên ticket.

## 11. Ví dụ tính RPO/RTO

### 11.1. Tình huống A — backup mỗi 4 giờ

Giả sử:
- PostgreSQL backup theo lịch 4 giờ.
- Blob store backup gần cùng thời điểm.
- Backup được xác minh và restore test thành công.
- Không có WAL/PITR hoặc replication bổ sung.

Nếu sự cố ngay trước lần backup kế tiếp, recovery point gần nhất có thể cũ gần 4 giờ. RPO thực tế còn phải tính backup lag, consistency window và các lần backup thất bại. Mục tiêu công bố ban đầu có thể là RPO xấp xỉ 4 giờ, nhưng phải kiểm chứng bằng timestamp của recovery set thực tế.

### 11.2. Tình huống B — database nhanh hơn blob store

Giả sử:
- PostgreSQL replication lag tối đa 5 phút.
- S3 replication lag quan sát được tới 25 phút.
- Failover chọn database recovery point mới nhất.

Không thể tuyên bố RPO tổng thể 5 phút. Blob store mới là giới hạn ở khoảng 25 phút và recovery có thể cần reconciliation để xử lý phần chênh lệch. Đặt RPO theo thành phần và giải thích khả năng mất component/metadata theo recovery design.

### 11.3. Tình huống C — tính ngân sách RTO

Giả sử:
- Detect/decision: 15 phút.
- Prepare target: 10 phút.
- Database recovery: 20 phút.
- Blob store available/attach: 15 phút.
- Nexus startup: 10 phút.
- Reconcile/repair: 20 phút.
- Smoke test và open traffic: 10 phút.

Tổng:

~~~text
RTO = 15 + 10 + 20 + 15 + 10 + 20 + 10
    = 100 phút
~~~

Nếu mục tiêu là 90 phút, thiết kế không đạt trên giấy. Cần giảm thời gian một số bước, chạy song song những bước độc lập an toàn, chuẩn bị sẵn infrastructure hoặc điều chỉnh RTO qua business approval.

### 11.4. Ví dụ báo cáo sau sự cố

| Chỉ số | Mục tiêu | Thực tế | Kết quả |
|---|---:|---:|---|
| Database RPO | 15 phút | 8 phút | Đạt |
| Blob store RPO | 15 phút | 22 phút | Không đạt |
| Service RTO | 120 phút | 108 phút | Đạt |
| Artifact integrity test | 100% mẫu critical pass | 100% | Đạt |
| Consumer smoke test | 5 client pass | 5/5 | Đạt |

RTO đạt không đồng nghĩa toàn bộ recovery objective đạt. Báo cáo phải chỉ ra RPO thành phần nào vượt mục tiêu và business impact của phần dữ liệu bị mất.

## 12. Thiết kế backup và DR option

| Pattern | RPO kỳ vọng | RTO kỳ vọng | Chi phí/độ phức tạp | Khi phù hợp |
|---|---|---|---|---|
| Scheduled backup, same-site restore | Theo tần suất backup/consistency | Phụ thuộc kích thước và restore workflow | Thấp đến trung bình | Dữ liệu có thể chịu downtime/mất một khoảng thay đổi |
| Frequent snapshot + tested restore | Theo snapshot/consistency window | Có thể ngắn hơn nếu restore nhanh | Trung bình | Cần recovery point tốt hơn nhưng chưa cần failover liên tục |
| Cross-zone HA + database/blob redundancy | Phụ thuộc replication semantics | Thấp hơn khi chỉ một zone lỗi | Cao | Availability trong cùng region |
| Cross-region replication/failover | Theo lag từng hệ thống | Có thể giảm nếu secondary đã sẵn sàng | Rất cao | Regional disaster/mission-critical |
| Rebuild from source + restore release artifacts | Phụ thuộc khả năng tái tạo và release retention | Có thể dài | Thấp hơn về storage nhưng mất nhiều công build | Chỉ phù hợp dữ liệu có thể tạo lại và business chấp nhận |

Không nhầm HA với backup. HA giảm downtime cho một số loại failure; backup bảo vệ khả năng quay về recovery point khi dữ liệu bị xóa/hỏng. Replication có thể sao chép cả thao tác xóa hoặc corruption, nên cần backup độc lập.

## 13. Recovery workflow và consistency validation

### 13.1. Trình tự khôi phục tổng quát

~~~mermaid
flowchart TD
    A["Declare incident and freeze risky changes"] --> B["Choose recovery point within RPO"]
    B --> C["Prepare isolated target infrastructure"]
    C --> D["Restore database"]
    C --> E["Restore or attach corresponding blob stores"]
    C --> F["Restore required config and node ID"]
    D --> G["Start Nexus in controlled mode"]
    E --> G
    F --> G
    G --> H["Check startup and logs"]
    H --> I["Check DB/blob consistency"]
    I --> J{"Consistent?"}
    J -->|"No"| K["Recovery Mode / Data Repair workflow"]
    K --> L["Review and execute approved repair plan"]
    J -->|"Yes"| M["Critical artifact/client smoke tests"]
    L --> M
    M --> N["Enable ingress and consumer traffic"]
    N --> O["Record RPO/RTO and close recovery"]
~~~

### 13.2. Chọn recovery point

Chọn database và blob store backup/replica tương ứng. Ghi:
- Database recovery timestamp/LSN/backup ID theo công nghệ.
- Blob store snapshot/replication watermark.
- File-system data timestamp.
- Node ID/configuration version.
- Replication lag hoặc backup completion time.
- Các component được tạo/xóa trong khoảng chênh lệch.

Không chọn bản mới nhất của mỗi thành phần một cách độc lập nếu chúng không tạo thành recovery set nhất quán.

### 13.3. Recovery Mode và Data Repair

Khi database và blob storage không đồng bộ sau restore hoặc failover, Sonatype cung cấp Recovery Mode và Data Repair Tasks cho workflow phục hồi được tài liệu hóa.

Từ Nexus Repository 3.84.0, tên UI task đổi:
- Verify and Repair Data Consistency → Repair - Data Repair Plan.
- Execute Plan Data Repair → Repair - Execute Data Repair Plan.

Các task so sánh database row, blob metadata và binary content, giúp lập kế hoạch và xử lý khác biệt. Cần xem scope, thời gian blob và repository trước khi execute.

**Data Repair không phải giải pháp thay backup nhất quán.** Đây là bước xử lý inconsistency trong recovery theo hướng dẫn Sonatype; có thể phát hiện/thêm metadata cho dữ liệu còn ở storage nhưng không có database row. Không tự chạy như routine task và không thực thi kế hoạch chưa review.

### 13.4. Smoke test trước khi mở traffic

Chọn test theo format đang sử dụng:
- Maven: resolve một release coordinate quan trọng và tải POM/JAR.
- npm: metadata/package tarball có thể truy cập qua registry endpoint.
- NuGet/PyPI/Helm: restore/pull package thử.
- Docker: pull image theo tag và digest critical.
- Raw: download bundle và so checksum.
- REST: repository/component API trả kết quả đúng.
- Publish: chỉ thực hiện trong repository test hoặc theo runbook được phê duyệt; không tạo release giả trên production.

Kiểm tra:
- Authentication và repository permissions.
- TLS certificate/hostname.
- Component/asset path.
- Checksum/digest.
- Error rate/latency.
- Backup/monitoring/alert pipeline sau restore.

## 14. Định nghĩa recovery success

Một incident không được đóng chỉ vì Nexus process đã start. Xác định tiêu chí nghiệm thu:

| Lớp | Tiêu chí |
|---|---|
| Compute/network | Instance running, DNS/ingress/TLS route đúng |
| Database | Kết nối được, integrity/consistency theo phương pháp backup |
| Blob store | Các store cần thiết mounted/accessible, không missing critical blob |
| Repository | Hosted/proxy/group status đúng |
| Artifact | Critical component/asset tải được và checksum khớp |
| Client | Maven/npm/NuGet/PyPI/Helm/Docker/Raw test đạt theo scope |
| Security | Identity, role, certificate, secret và anonymous policy đúng |
| Observability | Metrics/logs/alerts gửi về hệ thống monitoring |
| Backup | Backup job tiếp tục chạy và recovery point mới được ghi nhận |
| Business | Owner xác nhận pipeline/consumer quan trọng hoạt động |

Có thể chia mức phục hồi:
- **Technical up:** process và endpoint health.
- **Repository usable:** metadata và download hoạt động.
- **Business restored:** consumer critical và publish/release workflow hoạt động.

RTO nên được đo tới mốc mà SLA định nghĩa; thường cần business restored, không chỉ technical up.

## 15. Restore drill: chứng minh RPO và RTO

### 15.1. Tần suất

Chọn lịch diễn tập theo criticality, thay đổi kiến trúc và yêu cầu audit. Một kế hoạch có thể gồm:
- Tabletop exercise hằng quý.
- Component restore test theo tháng.
- Full Nexus restore vào môi trường isolated theo quý hoặc sau thay đổi lớn.
- Cross-region failover drill định kỳ cho deployment DR.

Đây là ví dụ governance. Tần suất thực tế do business continuity policy và rủi ro quyết định.

### 15.2. Kịch bản kiểm thử

1. **Database corruption:** restore DB tới recovery point hợp lệ; kiểm tra metadata.
2. **Blob store unavailable:** khôi phục hoặc attach blob backup; xác minh asset.
3. **Site/region failure:** chuyển sang vùng DR; ghi replication lag và consistency.
4. **Accidental delete:** phục hồi component đã xóa từ recovery point phù hợp; kiểm tra data repair nếu cần.
5. **Credential/config loss:** khôi phục config, certificates/secrets và node ID qua quy trình quản lý an toàn.

### 15.3. Đo thời gian và điểm dữ liệu

| Mốc | Timestamp | Duration | Evidence |
|---|---|---:|---|
| Incident declared | | | Alert/ticket |
| Recovery approved | | | Approval |
| Target ready | | | Infrastructure event |
| Database restored | | | DB log/backup ID |
| Blob store ready | | | Storage metrics |
| Nexus started | | | nexus.log/health |
| Consistency passed | | | Repair/validation report |
| Client smoke tests passed | | | Test report |
| Business service restored | | | Owner sign-off |

Tính RTO bằng chênh lệch từ incident start tới service restored. Tính RPO từ thời điểm sự cố tới recovery point thực tế, riêng database và blob store nếu khác nhau.

### 15.4. Điều kiện đạt

- Recovery point không vượt RPO đã phê duyệt.
- Service restored trước RTO.
- Critical component/asset có checksum/digest hợp lệ.
- Không có missing blob ngoài danh sách được chấp nhận.
- Consumer quan trọng resolve/download thành công.
- Secrets/config/node identity hoạt động.
- Observability và backup sau restore hoạt động.
- Runbook và contact/escalation được cập nhật.

Nếu không đạt, ghi rõ bước nào vượt ngân sách, nguyên nhân và action owner. Không điều chỉnh số liệu báo cáo để “đạt” mục tiêu.

## 16. Runbook xác định và phê duyệt RPO/RTO

### Bước 1 — Thu thập yêu cầu

Phỏng vấn service owner, release manager, platform operations, security và consumer teams. Xác định:
- Business impact theo thời gian gián đoạn.
- Artifact/repository critical.
- Consumer runtime/build/release.
- Thời gian tối đa có thể dùng workaround.
- Dữ liệu có thể tái tạo và không thể tái tạo.
- Yêu cầu audit/retention/legal hold.

### Bước 2 — Xác định service tier

Phân loại Critical/High/Standard/Low. Nêu rõ scope nào thuộc tier; đừng chỉ gắn một tier chung cho toàn Nexus nếu repository có vai trò rất khác nhau.

### Bước 3 — Đề xuất RPO/RTO

- RPO cho database.
- RPO cho mỗi blob store hoặc replication domain.
- RPO tổng thể của recovery set.
- RTO tới technical up, repository usable và business restored.
- Retention window và số recovery points.

### Bước 4 — Chọn backup/DR pattern

Chọn phương pháp phù hợp backend:
- PostgreSQL native/managed backup, WAL/PITR hoặc replication.
- H2 offline backup hoặc Backup H2 Database task và blob backup tương ứng.
- File snapshot/volume backup.
- S3/Azure object backup/replication và provider retention.
- Configuration/node ID backup.
- Same-site restore hoặc cross-region DR.

### Bước 5 — Chứng minh bằng test

Chạy restore drill với dữ liệu và kích thước gần production. Đo:
- Backup completion.
- Recovery point age/lag.
- Database restore.
- Blob store restore/attach.
- Data repair/validation.
- Nexus startup.
- Client smoke tests.
- Business sign-off.

### Bước 6 — Phê duyệt và review

Lưu owner, approver, ngày phê duyệt, RPO/RTO target, test result và exception. Review lại sau:
- Tăng kích thước blob store/database.
- Đổi database/backend.
- Đổi vùng cloud hoặc replication topology.
- Thay đổi repository critical.
- Nâng cấp Nexus có ảnh hưởng backup/repair.
- Restore drill không đạt mục tiêu.

## 17. Mẫu RPO/RTO record

| Trường | Giá trị cần ghi |
|---|---|
| Service / Nexus instance | |
| Owner / approver | |
| Nexus version / edition | |
| Database backend | |
| Blob store IDs/types | |
| Critical repositories/consumers | |
| Business impact / MTD | |
| Database RPO target | |
| Blob store RPO target(s) | |
| Overall consistent recovery RPO | |
| Service RTO target | |
| Definition of service restored | |
| Backup frequency / replication | |
| Backup retention | |
| Consistency method | |
| Node ID/configuration protection | |
| Restore target/site | |
| Last restore drill | |
| Actual RPO / actual RTO | |
| Exceptions / action owner | |
| Next review date | |

Không ghi secret, password hoặc private key vào record.

## 18. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hành động |
|---|---|---|
| Backup frequency đạt nhưng RPO không đạt | Backup job fail, backup set không đồng bộ hoặc restore không dùng được | Đo verified recovery set age, không chỉ cron |
| RPO DB thấp hơn blob store | Replication/backup lag khác nhau | Công bố RPO theo thành phần; reconcile trước khi mở traffic |
| RTO vượt dù database restore nhanh | Blob copy, startup, repair hoặc smoke test kéo dài | Đo từng mốc, tối ưu bottleneck và pre-stage storage |
| Nexus start nhưng download 404/5xx | Metadata/blob mismatch hoặc repository mapping sai | Kiểm tra logs, blob store availability và data repair guidance |
| DB có component nhưng blob thiếu | Database recovery point mới hơn blob backup hoặc storage object mất | Dừng cleanup, giữ evidence, đánh giá recovery/reconciliation |
| Blob tồn tại nhưng component không xuất hiện | Metadata database cũ hơn blob state | Data Repair Plan theo hướng dẫn được hỗ trợ |
| H2 backup tạo request latency | Database write access tạm suspend | Chạy off-hours và đo impact |
| RTO không lặp lại giữa các drill | Dữ liệu tăng, network/cloud throttling, quy trình phụ thuộc người | Đo percentile, chuẩn bị automation và capacity |
| Failover secondary nhưng client không truy cập | DNS/TLS/secret/ingress chưa chuyển | Thêm network/security checklist vào RTO |
| Restore node mới thiếu metrics/report | Node ID chưa được restore đúng path | Khôi phục data-dir/keystores/node theo docs |
| RPO bị phá vỡ do replication backlog | Đích không theo kịp nguồn | Alert lag, giảm load/điều tra và chọn recovery point an toàn |
| Backup thành công nhưng restore test thất bại | Backup thiếu data/config hoặc quy trình restore sai | Coi backup chưa usable; sửa pipeline và test lại |

## 19. Checklist phê duyệt mục tiêu

### Business requirement
- [ ] Có service owner và consumer list.
- [ ] Business impact và MTD được xác định.
- [ ] RPO/RTO được phê duyệt, không suy ra từ tool.
- [ ] Định nghĩa rõ “service restored”.
- [ ] Xác định artifact/repository critical và khả năng tái tạo.

### Technical design
- [ ] Database backend và backup method được xác định.
- [ ] Blob store/file-system data được bảo vệ.
- [ ] Database và blob store recovery points tương ứng.
- [ ] Node ID và configuration được bảo vệ.
- [ ] External secrets/certificates có recovery path.
- [ ] Replication lag/backup age có monitoring.
- [ ] Data repair/reconciliation runbook có owner.

### Validation
- [ ] Full restore drill đã thực hiện.
- [ ] RPO thực tế được đo cho DB và blobs.
- [ ] RTO được đo tới business restored.
- [ ] Critical artifact download và checksum đạt.
- [ ] Client smoke test đạt.
- [ ] Actual result được so với target.
- [ ] Action plan tồn tại cho mọi objective không đạt.

## 20. Câu hỏi tự kiểm tra

**Câu 1.** RPO và RTO trả lời hai câu hỏi gì?

*Gợi ý:* RPO là lượng dữ liệu/thay đổi tối đa có thể mất; RTO là thời gian tối đa để khôi phục dịch vụ về mức sử dụng được xác định.

**Câu 2.** Backup chạy mỗi 4 giờ có tự động chứng minh RPO 4 giờ không?

*Gợi ý:* Không. Cần tính backup completion/failure, consistency giữa DB/blob, replication lag và khả năng restore.

**Câu 3.** Vì sao không dùng RPO database làm RPO tổng thể khi blob store có replication lag dài hơn?

*Gợi ý:* Component cần cả metadata lẫn binary. Recovery set có consistency bị giới hạn bởi các thành phần cần thiết và recovery design.

**Câu 4.** RTO có kết thúc khi process Nexus chuyển sang Running không?

*Gợi ý:* Không. Phải đạt mốc service restored đã định nghĩa, bao gồm metadata/blob consistency và consumer smoke tests.

**Câu 5.** Vì sao Sonatype khuyến nghị backup database và repository data tại thời điểm gần nhau?

*Gợi ý:* Giảm khác biệt giữa database references và blob content khi restore.

**Câu 6.** PostgreSQL-backed Nexus có global read-only mode để backup không?

*Gợi ý:* Tài liệu Sonatype nói không có global read-only mode. Muốn consistency mạnh nhất giữa DB và blob store, dừng Nexus trong backup window.

**Câu 7.** H2 Backup Database task có backup blob store không?

*Gợi ý:* Không. Task backup database; blob stores, node ID và các data cần thiết phải được backup riêng.

**Câu 8.** Sonatype công bố RPO 15 phút cho blob, 5 phút cho PostgreSQL và RTO 1 giờ trong trường hợp nào?

*Gợi ý:* Trong Cross-Region DR pattern AWS được tài liệu hóa từ Nexus 3.83.0, với các điều kiện replication tương ứng; không phải SLA mặc định cho mọi deployment.

**Câu 9.** Khi database và blob store không đồng bộ sau restore, operator nên làm gì?

*Gợi ý:* Theo Recovery Mode/Data Repair workflow được Sonatype hỗ trợ; review plan và scope trước khi execute, không tự sửa storage file.

### Ghi nhớ cuối bài

RPO xác định **mức mất dữ liệu có thể chấp nhận**; RTO xác định **thời gian dịch vụ phải phục hồi**. Hãy lấy hai mục tiêu từ business impact và consumer, sau đó thiết kế backup/replication cho database, blob store, file-system data, node ID và configuration. Đo recovery point hoàn chỉnh thay vì chỉ đếm lịch backup; đo RTO đến khi artifact và consumer thực sự hoạt động. Với Nexus, database và blob store phải được phục hồi ở các recovery point tương ứng; mọi chênh lệch cần xử lý theo quy trình recovery/data repair được hỗ trợ. Chỉ restore drill có thể chứng minh RPO/RTO đã phê duyệt có thể đạt trong thực tế.

## 21. Tài liệu tham khảo

1. [Sonatype – Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html): nguyên tắc backup database và repository data tại thời điểm gần nhau, phân biệt PostgreSQL/H2 và DR.
2. [Sonatype – Backup and Restore a PostgreSQL-Backed Deployment](https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html): xác định RPO/RTO, phối hợp backup, hạn chế global read-only và restore order.
3. [Sonatype – Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): database, blob stores, node ID và file-system data cần bảo vệ.
4. [Sonatype – Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html): offline H2 backup, Backup H2 Database task, write suspension và restore.
5. [Sonatype – Backup/Same-Site Restore](https://help.sonatype.com/en/backup-same-site-restore.html): vai trò RPO/RTO, chi phí, downtime và restore test.
6. [Sonatype – Cross-Region Disaster Recovery](https://help.sonatype.com/en/cross-region-disaster-recovery.html): AWS-specific DR pattern từ Nexus 3.83, replication RPO, RTO và audit asset loss.
7. [Sonatype – Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html): reconciliation khi database và blob store khác recovery point; task names từ 3.84.
8. [Sonatype – Resiliency and High Availability](https://help.sonatype.com/en/resiliency-and-high-availability.html): database failure, recovery và consistency sau restore.
9. [Sonatype – Storage Guide](https://help.sonatype.com/en/storage-guide.html): quan hệ repository/blob store và nguyên tắc bảo vệ binary data.
10. [Sonatype – Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): database backend, giới hạn H2 và khuyến nghị PostgreSQL.
