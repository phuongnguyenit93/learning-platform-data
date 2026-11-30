# Đánh giá kế hoạch sửa dữ liệu chỉ khi có nguyên nhân và hướng dẫn phù hợp

## 1. Bối cảnh: khi nào Nexus cần sửa dữ liệu?

Sonatype Nexus Repository lưu nội dung artifact trong blob store và lưu metadata, cấu hình, thông tin component trong database. Ba phần này phải nhất quán để Nexus có thể browse, search, download và quản lý artifact đúng cách.

Một số sự cố có thể làm chúng lệch nhau:

- Database được restore từ backup tạo vào thời điểm khác với blob store backup.
- Failover sang region khác sau khi database và storage được chốt ở hai thời điểm khác nhau.
- Một số binary còn trong storage nhưng metadata database bị mất.
- Database có record nhưng metadata file hoặc binary bị thiếu.
- Artifact bị soft-delete trong khi quá trình recovery cần khôi phục trạng thái trước đó.
- Restore hoặc migration bị gián đoạn, để lại dữ liệu không nhất quán.

Khi gặp hiện tượng search không thấy artifact, component count sai hoặc file không tải được, có thể nghĩ ngay đến task repair. Tuy nhiên, triệu chứng đơn lẻ chưa đủ chứng minh database và blob store bị lệch. Search index, repository metadata, permission, network, storage backend và client cache cũng có thể gây biểu hiện tương tự.

Đề bài của bài học là **đánh giá kế hoạch sửa dữ liệu chỉ khi có nguyên nhân và hướng dẫn phù hợp**. Trọng tâm là xác định bằng chứng, phân loại sự cố, chọn đúng quy trình repair theo Nexus version, giới hạn phạm vi và có điểm dừng trước khi thay đổi dữ liệu.

Bài thuộc chương **Sao lưu và phục hồi** trong module vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành.

Sau bài này, bạn có thể:

1. Phân biệt database row, component metadata file và artifact binary.
2. Nhận diện các nguyên nhân tạo sai khác database/blob store.
3. Phân biệt lỗi search index với mất component metadata.
4. Xác định khi nào cần Data Repair Plan và khi nào không cần repair dữ liệu.
5. Hiểu quy trình hai bước tạo kế hoạch và thực thi data repair từ Nexus 3.83/3.84.
6. Dùng Dry Run, time window, blob store và repository scope để giới hạn tác động.
7. Đánh giá báo cáo plan trước khi thực thi.
8. Dùng Recovery Mode theo procedure phù hợp.
9. Phân biệt quy trình mới với task reconcile cũ trên phiên bản trước.
10. Chuẩn bị backup, restore, evidence, approval và verification sau phục hồi.

> Quy trình repair phụ thuộc Nexus Repository version, database, blob store và deployment model. Từ nhánh Nexus Repository 3.83/3.84, task reconcile cũ được thay thế bằng Data Repair Plan và Execute Data Repair Plan. Kiểm tra tài liệu đúng version và làm theo hướng dẫn Sonatype Support đối với sự cố có nguy cơ mất dữ liệu. Không chạy repair task như tác vụ bảo trì định kỳ.

## 2. Mô hình dữ liệu cần hiểu trước khi repair

### 2.1. Ba nguồn thông tin liên quan một artifact

Khi artifact được thêm vào Nexus, có ba phần thông tin cần được đồng bộ:

1. **Binary:** file nội dung artifact được ghi vào blob storage.
2. **Metadata file:** file metadata đi cùng binary, mô tả thông tin tĩnh của artifact.
3. **Database row:** entry trong database để Nexus quản lý component, asset, repository và trạng thái.

Quy trình lưu có thể bị ngắt giữa các bước hoặc backup/restore lấy ba nguồn ở các thời điểm khác nhau. Khi recovery, repair task so sánh và reconcile các khác biệt.

### 2.2. Ví dụ một Maven component

Một component Maven có thể gồm:

~~~text
com.acme:billing-core:3.4.1
  billing-core-3.4.1.pom
  billing-core-3.4.1.jar
  billing-core-3.4.1-sources.jar
~~~

Mỗi asset liên quan tới binary trong blob store và metadata/database. Nếu database row biến mất nhưng binary/metadata còn, Nexus có thể cần tái tạo record dựa trên thông tin hiện có.

Nếu binary đã mất nhưng database row còn, data repair không thể tự tạo lại bytes artifact. Cần restore blob từ backup hoặc republish artifact có nguồn gốc tin cậy.

### 2.3. Ma trận trạng thái khái quát

| Database row | Metadata file | Binary | Nhận định |
| --- | --- | --- | --- |
| Có | Có | Có | Trạng thái đầy đủ, thường không cần action |
| Thiếu | Có | Có | Có thể khôi phục record từ metadata/binary |
| Có | Thiếu | Có | Cần đánh giá khả năng tái tạo metadata |
| Có | Có | Thiếu | Database/metadata tham chiếu nội dung không còn |
| Thiếu | Thiếu | Có | Binary còn nhưng thiếu thông tin nhận diện; repair có giới hạn |
| Thiếu | Có | Thiếu | Metadata không có binary để phục hồi nội dung |
| Có | Thiếu | Thiếu | Record có thể là stale reference; cần xác minh |
| Thiếu | Thiếu | Thiếu | Không có dữ liệu để repair; cần tìm backup/source khác |

Đây là mô hình khái niệm để hiểu báo cáo. Hành động cụ thể cho từng tình huống phụ thuộc phiên bản task, artifact type và dữ liệu phát hiện được. Không tự suy đoán action từ bảng này để sửa production.

### 2.4. Repair metadata khác phục hồi binary

Data repair có thể phục hồi metadata khi artifact binary còn trong storage và có thông tin đủ để tái tạo. Nếu binary bị mất, task không thể tái tạo nội dung chỉ từ database path hoặc checksum. Khi đó cần:

- Khôi phục blob store từ backup/snapshot đúng.
- Restore từ bản sao object storage/replica có tính nhất quán.
- Republish artifact từ build output tin cậy nếu phù hợp.
- Kiểm tra checksum/signature trước khi cho consumer sử dụng.

Không coi một record được tái tạo là bằng chứng artifact bytes đã được khôi phục.

## 3. Phân biệt repair dữ liệu với các lỗi khác

### 3.1. Search index lỗi

Triệu chứng:
- Component có trên Browse/direct download nhưng Search API không trả.
- Search result cũ sau upload/delete.
- Search index không đồng bộ với repository contents.

Hướng xử lý có thể là Repair - Rebuild repository search hoặc Rebuild Index theo tài liệu version. Đây là repair index; nó không đồng nghĩa data repair database/blob store.

Task rebuild search có thể kéo dài và nếu cancel có thể để index được xây lại một phần. Không chạy Data Repair Plan chỉ vì Search API trả ít kết quả.

### 3.2. Browse tree lỗi

Triệu chứng:
- Search hoặc direct path vẫn hoạt động nhưng Browse tree thiếu/không cập nhật.

Có thể cần Repair - Rebuild repository browse. Task này tái tạo browsing data từ database; nó không phục hồi binary đã mất.

### 3.3. Blob store usage metrics sai

Nếu dung lượng hiển thị không đúng nhưng download vẫn hoạt động, cần phân biệt metric sai với blob thực sự mất. Task Repair - Recalculate blob store storage được thiết kế để sửa số liệu storage size không chính xác và chạy lâu; chỉ dùng khi có bằng chứng metric sai, không phải thay thế data repair.

### 3.4. Cleanup/soft delete

Cleanup Policy có thể làm component biến mất khỏi active Browse trong khi blob còn soft-deleted. Đây là lifecycle cleanup được thiết kế, không mặc nhiên là inconsistency. Trash/Purge và Compact blob store cũng có lifecycle riêng.

Trước repair cần xác định artifact đã bị cleanup, purge hay hard-delete theo policy. Không khôi phục một component đã được chủ ý xóa nếu owner/retention policy không chấp thuận.

### 3.5. Permission hoặc repository state

401/403, repository Offline, group member order, proxy auto-block và upstream errors không phải bằng chứng database/blob inconsistency. Trước repair:
- Kiểm tra identity và privileges.
- Kiểm tra repository state và group membership.
- Kiểm tra proxy remote state.
- Kiểm tra direct asset URL và logs.
- Kiểm tra client cache.

### 3.6. Bảng quyết định ban đầu

| Triệu chứng | Kiểm tra đầu tiên | Data repair có phù hợp ngay? |
| --- | --- | --- |
| Search không thấy nhưng direct download được | Search index | Không |
| Browse thiếu nhưng Search có | Browse tree | Không |
| 403 khi download | RBAC/anonymous/content selector | Không |
| Proxy unavailable | Remote/network/TLS/auto-block | Không |
| Blob size metric sai nhưng download tốt | Storage metrics task/log | Không |
| Artifact mất sau cleanup | Cleanup/Trash/Purge/retention | Chưa, cần xác minh chủ đích |
| Database restore và blobstore snapshot khác thời điểm | Backup timeline, DB/blob evidence | Có thể cần data repair |
| Failover region, binary có nhưng metadata thiếu | Failover timeline, storage/DB evidence | Có thể cần data repair |
| Database row tham chiếu asset có binary không tồn tại | Backup, object storage, file evidence | Cần phục hồi binary hoặc xử lý reference theo plan |

## 4. Nguyên nhân tạo ra sai khác

### 4.1. Database và blob store backup khác thời điểm

Ví dụ:
- Database backup lúc 01:00.
- Blob store snapshot lúc 01:20.
- Artifact upload lúc 01:10.

Khi restore:
- Database backup chưa có row của artifact mới.
- Blob store snapshot có binary và metadata của artifact.
- Nexus có thể nhìn thấy binary nhưng thiếu database record.

Chiều ngược lại cũng có thể xảy ra: database backup chứa record nhưng blob snapshot cũ hơn nên binary chưa tồn tại.

Đây là lý do Sonatype khuyến nghị database và repository data backup xảy ra xấp xỉ cùng thời điểm để giảm sai khác. Trong recovery vẫn có thể tồn tại khác biệt; Data Repair Plan giúp phân tích và xử lý theo dữ liệu sẵn có.

Nguồn: [Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html), [Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html).

### 4.2. Failover sang region khác

Failover có thể dùng database replica và blob store replica có replication lag khác nhau. Một artifact đã ghi vào storage nhưng database chưa replicate đầy đủ, hoặc database đã replicate mà blob chưa có, tạo trạng thái không nhất quán.

Không chỉ chạy repair ngay sau failover. Trước hết xác định:
- Region nguồn/đích.
- Thời điểm database recovery point.
- Storage replication status.
- Network/replication lag.
- Write freeze hoặc fencing có được tuân thủ không.
- Có writer nào tiếp tục hoạt động ở region cũ không.

Nếu hai region vẫn ghi cùng lúc, reconcile có thể không giải quyết được nguồn gốc consistency và có thể làm recovery phức tạp hơn.

### 4.3. Restore nhầm hoặc thiếu một phần backup

Ví dụ:
- Database được restore nhưng blob store không được restore.
- Chỉ một phần database files cùng timestamp được khôi phục.
- Một blob store bị bỏ qua.
- Node ID/configuration cần thiết không được restore.
- Object storage version/lifecycle không tương thích backup.

Data repair chỉ nên chạy sau khi xác nhận đã restore những thành phần cần thiết. Không dùng repair để che việc thiếu backup.

### 4.4. Storage backend có lỗi

Blob store có thể chứa object thiếu, corrupt hoặc không thể đọc do quyền IAM, network, disk failure hoặc lifecycle policy bên ngoài. Trước repair:
- Kiểm tra backend health.
- Kiểm tra object/file tồn tại.
- Xác minh quyền read/write.
- Kiểm tra provider versioning/replication/lifecycle.
- Kiểm tra checksum hoặc corruption evidence.
- Đảm bảo storage ổn định trước khi tạo data repair plan.

Nếu lỗi vẫn đang tiếp diễn, repair plan có thể phản ánh trạng thái tạm thời và dẫn đến hành động không phù hợp.

## 5. Quy trình Data Repair theo Nexus version

### 5.1. Nexus Repository 3.83.0 trở lên

Sonatype giới thiệu quy trình Data Repair mới trong Nexus Repository 3.83.0 và task được đổi tên trên UI từ Nexus 3.84.0:

| Tên cũ | Tên mới |
| --- | --- |
| Verify and Repair Data Consistency | Repair - Data Repair Plan |
| Execute Plan Data Repair | Repair - Execute Data Repair Plan |
| Repair - Reconcile Component Database From Blob Store | Được thay thế cho các recovery scenario bởi quy trình Data Repair Plan/Execute |

Các task legacy Reconcile Component Database From Blob Store được tự động loại bỏ khi upgrade lên Nexus Repository 3.83.0 trở lên theo tài liệu release. Không tạo lại task cũ bằng cách sao chép cấu hình cũ sau upgrade.

Nguồn: [Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html), [Nexus Repository 3.83.0–3.83.3 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-83-0-release-notes.html).

### 5.2. Quy trình gồm hai giai đoạn

**Giai đoạn 1 — Repair - Data Repair Plan**

- Chọn blob store cần phân tích.
- Giới hạn khoảng thời gian blob được tạo nếu phù hợp recovery scope.
- Có thể ưu tiên repository để artifact quan trọng được xử lý trước.
- Chạy plan ở chế độ Dry Run khi cần preview.
- Đọc plan details và reconciliation report.
- Xác nhận hành động dự kiến trước khi execute.

**Giai đoạn 2 — Repair - Execute Data Repair Plan**

- Chọn plan đã tạo và được review.
- Xác nhận blob store/repository/time range.
- Thực thi theo kế hoạch đã duyệt.
- Theo dõi task state/log/report.
- Xác minh component/asset sau repair.

Cả hai giai đoạn có thể tốn thời gian đáng kể. Tài liệu Sonatype khuyến nghị scope task để giới hạn thời gian và ưu tiên repository quan trọng. Mỗi blob store được phân tích lần lượt; chọn nhiều blob store có thể kéo dài thời gian.

### 5.3. Vì sao phải tạo plan trước khi execute?

Plan giúp operator:
- Biết có bao nhiêu blob cần phân tích.
- Xem database row, metadata và binary khác nhau ở đâu.
- Xác định candidate action.
- Giới hạn repository/time window.
- Phát hiện dữ liệu không đủ để restore.
- Lập approval trước khi thay đổi database/metadata.

Không thực thi ngay một plan chưa được review. Dry Run và plan details là điểm kiểm soát quan trọng để hạn chế hành động sửa sai.

### 5.4. Phạm vi theo thời gian

Data Repair Plan có thể tập trung vào blob được tạo trong số ngày hoặc khoảng thời gian cấu hình. Điều này giúp giảm phạm vi phân tích và ưu tiên dữ liệu của lần recovery gần đây.

Tuy nhiên, time window quá hẹp có thể bỏ sót artifact bị lệch từ trước đó. Xác định khoảng thời gian dựa trên:
- Timestamp backup database.
- Timestamp snapshot/replication blob store.
- Thời điểm failover/restore.
- Upload window có nguy cơ.
- Reconciliation evidence/log.

Không chọn 1 ngày chỉ vì task chạy nhanh hơn nếu sự cố kéo dài 1 tuần.

### 5.5. Ưu tiên repository

Tất cả repository trong blob store được xác minh theo quy trình; có thể ưu tiên repository cụ thể để chúng được xử lý sớm hơn trong blob store lớn. Ưu tiên không có nghĩa các repository khác bị bỏ qua.

Chọn thứ tự theo:
- Artifact phục vụ production.
- Repository có incident impact cao.
- Repository có pipeline cần khôi phục trước.
- Dependency của hệ thống quan trọng.
- Repository có evidence rõ nhất về sai khác.

### 5.6. Legacy blob layout

Từ Nexus 3.83.0, Sonatype giới thiệu date-based blob store layout để tăng tốc recovery. Blob được thêm sau upgrade dùng layout mới, nhưng blob cũ vẫn có thể ở layout legacy vol/chap.

Với dữ liệu legacy, Data Repair Plan sử dụng reconciliation log files để xác định mismatch trong khoảng thời gian. Theo tài liệu hiện hành, log nằm dưới thư mục reconciliation trong blob store. Nếu binary chỉ tồn tại trên disk mà không có trong reconciliation log, task có thể không nhận diện được nó theo cách của layout mới.

Vì vậy, không diễn giải “plan không tìm thấy blob cũ” là bằng chứng blob không còn tồn tại. Với dữ liệu legacy, làm theo hướng dẫn Sonatype cho log/layout cụ thể.

## 6. Recovery Mode và kiểm soát tác vụ xung đột

### 6.1. Recovery Mode là gì?

Recovery Mode là trạng thái vận hành hỗ trợ reconcile database và blob storage. Khi bật, Nexus:
- Đặt cờ Recovery Mode.
- Hiển thị cảnh báo cho administrator.
- Tự động cancel các background tasks xung đột được tài liệu liệt kê, như Asset Blob Cleanup, Compact Blob Store, Repository Move và Blob Store Group Member Removal.

Mục đích là tránh các task tiếp tục thay đổi storage/metadata trong lúc repair consistency.

Nguồn: [Recovery Mode](https://help.sonatype.com/en/recovery-mode.html).

### 6.2. Khi nào bật?

Chỉ bật khi đang thực hiện recovery procedure có yêu cầu dùng Recovery Mode theo tài liệu/support guidance. Không bật để kiểm tra thường xuyên hoặc thay cho maintenance mode thông thường.

Trước khi bật:
1. Thông báo incident/change owner.
2. Xác định tác động tới consumer.
3. Kiểm tra backup và storage consistency.
4. Dừng hoặc xử lý task không thuộc nhóm tự động cancel.
5. Ghi lại task state trước khi recovery.
6. Bảo đảm admin có thể quản lý Nexus trong thời gian recovery.

Recovery Mode không tự sửa data. Nó giúp kiểm soát tác vụ xung đột trong khi operator chạy Data Repair Plan và Execute Data Repair Plan.

### 6.3. Rời Recovery Mode

Theo hướng dẫn hiện hành:
- Administrator cần có quyền admin.
- Cả hai reconciliation tasks phải đã dừng hoặc hoàn tất.
- Dùng Management Page hoặc API được tài liệu cung cấp để thoát.
- Sau khi thoát, xác nhận task state và Nexus health.

Không thoát Recovery Mode trong khi plan/execute còn đang chạy hoặc chưa có reconciliation report hoàn chỉnh.

### 6.4. Task xung đột và task chưa được tự động cancel

Recovery Mode nêu cụ thể một số background tasks được tự động cancel. Vẫn phải kiểm tra toàn bộ task list và maintenance automation để không có job khác tiếp tục thay đổi dữ liệu.

Nếu task schedule tự bật lại trong recovery, tạm dừng theo change procedure và bật lại sau khi recovery hoàn tất.

## 7. Phiên bản cũ và task legacy

### 7.1. Trước Nexus 3.83

Các phiên bản cũ có task Repair - Reconcile component database from blob store. Tài liệu mô tả task này dùng để khôi phục component metadata bị mất khi restore nội dung từ backup và database/blob store không đồng bộ.

Task cũ:
- Tìm blob thiếu metadata liên kết.
- Khôi phục component metadata dựa trên thông tin trong blob store.
- Không được chạy trong hoạt động bình thường.
- Có thể tốn tài nguyên và không có scope/preview linh hoạt như Data Repair Plan mới.

Chỉ dùng khi phiên bản thực tế hỗ trợ task này và tài liệu version đó hướng dẫn. Không áp dụng tên task cũ cho bản 3.83+.

### 7.2. Nexus 3.83/3.84 trở lên

Dùng quy trình Data Repair Plan và Execute Data Repair Plan. Tên task trên UI được đổi ở 3.84.0 theo tài liệu Sonatype. API operation và response schema cũng cần lấy từ Swagger/REST API Reference của đúng instance.

### 7.3. Bảng chọn quy trình

| Nexus version | Hướng xử lý |
| --- | --- |
| Trước 3.83.0 | Đọc hướng dẫn version; legacy reconcile task chỉ dùng khi có recovery cause và approval |
| 3.83.0 | Data Repair Plan/Execute được giới thiệu; UI naming có thể theo tên giai đoạn chuyển tiếp |
| 3.84.0 trở lên | Dùng tên mới Repair - Data Repair Plan và Repair - Execute Data Repair Plan |
| Version không rõ | Xác minh version/build trước khi tạo hoặc gọi task |

Không nâng cấp giữa chừng trong khi repair đang chạy. Nếu cần upgrade, hoàn tất hoặc dừng recovery theo chỉ đạo hỗ trợ trước.

## 8. Backup và chuẩn bị trước khi sửa dữ liệu

### 8.1. Bảo vệ cả database và blob store

Nexus lưu metadata/configuration trong database và binary trong blob store. Backup phải bao gồm cả hai cùng các data/configuration files cần thiết.

Sonatype khuyến nghị backup database và repository data vào khoảng cùng thời điểm để giảm khác biệt khi restore.

Nguồn: [Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html).

### 8.2. H2

Với H2:
- Có thể dùng offline backup khi Nexus đã dừng.
- Hoặc dùng Admin - Backup H2 Database task.
- Task H2 tạm ngưng database writes trong lúc tạo backup.
- Restore phải dùng đầy đủ các database files cùng timestamp, không khôi phục từng file riêng lẻ.
- Restore blob store tương ứng với thời điểm database backup.
- Khi chuyển sang server khác, cần restore Node ID theo procedure.

Nguồn: [Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html).

### 8.3. PostgreSQL

Với PostgreSQL-backed deployment:
- Dùng công cụ native PostgreSQL hoặc backup capability của infrastructure provider.
- Phối hợp database recovery point với blob store snapshot/replication.
- Kiểm tra database integrity sau restore.
- Theo dõi replication lag và write fencing trong failover.
- Restore cùng cấu hình/file system cần thiết theo deployment guide.

Không copy database files đang hoạt động như cách tạo backup PostgreSQL. Dùng quy trình database-native phù hợp.

Nguồn: [Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html).

### 8.4. Lưu bằng chứng backup

Ghi:
- Backup ID và timestamp.
- Database type/version.
- Blob store name/backend/snapshot ID.
- Region/account/bucket hoặc filesystem path.
- Encryption/key reference.
- Node ID/configuration backup.
- RPO/RTO dự kiến.
- Kết quả restore test.
- Người sở hữu backup.

Không ghi secret, access key hoặc private key vào recovery ticket.

### 8.5. Backup không nhất quán cũng cần được nhận diện

Nếu database và blob store backup lệch thời gian, không che giấu vấn đề bằng cách chỉ restore một phía rồi giả định Nexus tự đồng bộ. Ghi lại khoảng sai khác và dùng Data Repair Plan để đánh giá các tình huống được hỗ trợ. Một plan không thể tạo lại binary đã mất khỏi mọi backup/replica.

## 9. Cây quyết định: có nên sửa dữ liệu không?

~~~mermaid
flowchart TD
  A["Có triệu chứng artifact/search/browse/download"] --> B["Xác minh version, logs, repository và permissions"]
  B --> C{"Artifact có tồn tại qua direct path hoặc storage evidence?"}
  C -->|"Có, chỉ Search lỗi"| D["Kiểm tra/rebuild search index"]
  C -->|"Có, chỉ Browse lỗi"| E["Kiểm tra/rebuild browse data"]
  C -->|"Có, storage metric sai"| F["Đánh giá recalculate storage metrics"]
  C -->|"Không rõ / restore / failover"| G["Đối chiếu DB, metadata, binary, backup timeline"]
  G --> H{"Có bằng chứng DB/blobstore không đồng bộ?"}
  H -->|"Không"| I["Không chạy data repair; tiếp tục điều tra"]
  H -->|"Có"| J["Backup, change approval, version-specific guidance"]
  J --> K["Recovery Mode nếu procedure yêu cầu"]
  K --> L["Data Repair Plan / Dry Run"]
  L --> M["Review plan và reconciliation report"]
  M --> N{"Action hợp lệ và nằm đúng scope?"}
  N -->|"Không"| O["Dừng, thu thập thêm evidence/escalate"]
  N -->|"Có"| P["Execute Data Repair Plan"]
  P --> Q["Verify artifact, checksums, search và consumers"]
  Q --> R["Exit Recovery Mode và đóng incident"]
~~~

Cây quyết định nhấn mạnh repair dữ liệu là lựa chọn sau khi đã xác định cause, không phải phản xạ đầu tiên khi một endpoint lỗi.

## 10. Đánh giá plan trước khi thực thi

### 10.1. Kiểm tra scope

Đọc plan và xác minh:
- Blob store nào được chọn?
- Repository nào được ưu tiên?
- Time window có bao phủ backup/failover mismatch không?
- Có component production ngoài scope bị match không?
- Có artifact đã chủ ý soft-delete/purge không?
- Có blob/metadata legacy không được task nhận diện không?

Nếu plan bao phủ toàn bộ blob store lớn trong khi sự cố chỉ xảy ra ở một time window hẹp, thu hẹp scope nếu procedure cho phép.

### 10.2. Kiểm tra từng scenario/action

Xem các tình huống DB row, metadata và binary:
- No action khi cả ba có đầy đủ.
- Restore metadata/DB row khi nguồn dữ liệu còn đủ.
- Notify/report khi không thể tự xác định action.
- Xử lý soft-deleted artifact theo action được task/support guidance cho phép.
- Tránh giả định mọi mismatch đều được repair tự động.

Đọc plan-details và báo cáo notify/action. Nếu action không rõ hoặc dữ liệu không đủ, dừng và hỏi Sonatype Support.

### 10.3. Dry Run

Dùng Dry Run để preview thay đổi trước khi execute khi task/version hỗ trợ. Dry Run không phải backup và không thay approval. Lưu:
- Plan ID.
- Start/end.
- Scope.
- Summary action.
- Report details.
- Operator.
- Review/approval.
- Quyết định execute/hold.

### 10.4. Không mở rộng scope tùy tiện

Nếu một repository có lỗi, không chọn tất cả blob stores chỉ để tăng khả năng tìm thấy. Chọn scope dựa trên evidence. Với nhiều blob stores, tài liệu ghi mỗi store được phân tích lần lượt, nên thêm store làm tăng thời gian recovery.

## 11. Thực thi và xác minh sau repair

### 11.1. Trước execute

Checklist:
1. Đúng Nexus version và Data Repair task.
2. Backup cần thiết được bảo vệ.
3. Recovery Mode đang đúng trạng thái theo procedure.
4. Conflicting background tasks đã được xử lý.
5. Data Repair Plan đã hoàn tất.
6. Plan details được review và approved.
7. Maintenance/incident owner đang theo dõi.
8. Consumer impact và communication đã được thống nhất.

### 11.2. Trong execute

Theo dõi:
- Task ID/plan ID.
- Blob store hiện đang xử lý.
- Repository priority.
- Progress/time.
- Errors/warnings.
- Database/storage health.
- Nexus logs.
- Consumer request failures.
- Các task xung đột.

Không restart Nexus hoặc cancel task chỉ vì tiến độ chậm. Đọc task semantics, support guidance và log trước khi quyết định.

### 11.3. Sau execute

Xác minh:
- Repository browse và search.
- Component/asset count theo scope.
- Direct download URL.
- Checksum với bản backup/build output.
- Không còn missing blob error.
- Consumer Maven/npm/Docker/Raw hoạt động.
- Repository/group permissions vẫn đúng.
- Reconciliation reports được lưu.
- Recovery Mode được thoát theo procedure.
- Scheduled tasks đã được khôi phục nếu từng tạm dừng.

### 11.4. Kiểm tra artifact đại diện

Chọn artifact từ mỗi repository đã repair:
1. Lấy component/asset identity.
2. Tải qua repository endpoint.
3. Tính SHA-256 cục bộ.
4. So với digest đáng tin cậy từ build/manifest/backup.
5. Kiểm tra client resolve theo format.
6. Kiểm tra artifact release quan trọng không bị thay đổi.

Một số checksum metadata có thể được tái tạo từ file hiện có; điều đó không chứng minh file có provenance tin cậy. So sánh với nguồn digest độc lập.

## 12. Không chạy repair khi chưa có nguyên nhân

### 12.1. Các tín hiệu chưa đủ

Không chạy Data Repair chỉ vì:
- Search chậm.
- Browse tree không cập nhật.
- Component count thay đổi sau cleanup.
- Disk usage sai.
- Một client nhận 404.
- Proxy upstream timeout.
- Repository offline.
- User không có quyền read.
- Một task cleanup đang chạy.
- Dashboard metrics trễ.

Mỗi triệu chứng có hướng kiểm tra riêng.

### 12.2. Những trường hợp cần escalation trước

Escalate Sonatype Support hoặc DBA/storage owner khi:
- Có dấu hiệu database corruption.
- Blob store chứa binary nhưng không có metadata/reconciliation logs.
- Có missing blob hoặc checksum corruption diện rộng.
- Restore từ backup khác thời điểm gây mất dữ liệu.
- Recovery Mode không hoạt động như tài liệu.
- Data Repair Plan đề xuất action ngoài dự kiến.
- Task fail hoặc không tiến triển với lỗi không giải thích được.
- Nexus HA/failover có writer ở nhiều region.
- Cần sửa database trực tiếp hoặc thao tác file/object storage ngoài Nexus.

Không chạy SQL trực tiếp để insert/delete component rows hoặc sửa blob metadata bằng tay nếu không có procedure hỗ trợ rõ ràng từ Sonatype.

### 12.3. Các hành động bị cấm trong runbook thông thường

- Chỉnh database trực tiếp để làm component xuất hiện.
- Xóa file/blob object theo path đoán.
- Chạy legacy reconcile task trên version mới.
- Chạy Repair - Reconcile Component Database From Blob Store trong hoạt động bình thường.
- Chạy data repair định kỳ.
- Thực thi plan chưa review.
- Chạy repair song song với compact/cleanup/repository move đang thay đổi cùng dữ liệu.
- Restore database và blob store không tương ứng mà không có kế hoạch reconciliation.

## 13. Troubleshooting và các câu hỏi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Data Repair Plan không xuất hiện | Nexus version/edition/task UI khác | Kiểm tra version, release notes và task docs |
| Legacy reconcile task biến mất sau upgrade | Được thay thế từ 3.83+ | Dùng Data Repair Plan/Execute |
| Plan không tìm blob cũ | Legacy vol/chap layout thiếu reconciliation logs | Kiểm tra layout và log theo hướng dẫn Sonatype |
| Plan kéo dài | Nhiều blob stores hoặc time window rộng | Thu hẹp scope/ưu tiên repo nếu phù hợp |
| Plan báo no action | Ba nguồn dữ liệu đã đồng bộ | Không execute chỉ để thử |
| Dry Run action không rõ | Thiếu dữ liệu hoặc scenario cần review | Dừng và hỏi Support |
| Execute fail | DB/blobstore/network/permission hoặc task conflict | Giữ log, không retry mù |
| Artifact binary còn nhưng DB row thiếu | Backup/failover mismatch | Data Repair Plan có thể phục hồi metadata |
| DB row còn nhưng binary mất | Blob backup/replication thiếu | Restore blob từ backup/replica hoặc republish có kiểm soát |
| Search vẫn không thấy sau repair | Search index chưa rebuild hoặc client cache | Tách kiểm tra index khỏi data repair |
| Recovery Mode không thoát | Task reconciliation vẫn chạy hoặc admin privilege thiếu | Kiểm tra task state và điều kiện exit |
| Consumer tải sai artifact | Group order/cache/manifest/checksum issue | Verify direct repository và digest |
| Repair tạo lại artifact đã soft-delete | Cleanup semantics và recovery scope chưa rõ | Review report, retention và intended delete state |
| Database và blob store tiếp tục lệch | Writer/replication còn hoạt động hoặc backup không đồng bộ | Dừng recovery, xử lý write fencing/replication |
| Restore H2 lỗi | Thiếu database files cùng timestamp hoặc blob backup tương ứng | Làm lại theo H2 restore procedure |

### 13.1. Runbook điều tra ban đầu

1. Ghi Nexus version, database type và blob store backend.
2. Ghi incident time, restore/failover timeline và recent changes.
3. Xác định artifact/repository cụ thể bị ảnh hưởng.
4. Kiểm tra direct download, Search, Browse và RBAC riêng.
5. Kiểm tra Nexus logs, task logs và storage provider logs.
6. Xác định cleanup/Trash/Purge có liên quan không.
7. Đối chiếu database backup, blob snapshot/replication và Node ID/config.
8. Xác nhận có bằng chứng DB/metadata/binary mismatch.
9. Tra quy trình repair đúng version và chuẩn bị plan.
10. Review plan/Dry Run trước khi execute.

### 13.2. Runbook phục hồi có kiểm soát

1. Thông báo incident/recovery owner.
2. Bảo vệ bản backup và giữ evidence.
3. Dừng write/failover ambiguity theo recovery architecture.
4. Bật Recovery Mode nếu procedure yêu cầu.
5. Chạy Repair - Data Repair Plan.
6. Review plan details và reconciliation report.
7. Phê duyệt scope/action.
8. Chạy Repair - Execute Data Repair Plan.
9. Theo dõi task và Nexus health.
10. Xác minh artifact/checksum/consumer.
11. Thoát Recovery Mode khi cả hai task đã dừng/hoàn tất.
12. Khôi phục scheduler/traffic và đóng incident.

## 14. Bài thực hành: quyết định có cần data repair không

### 14.1. Bối cảnh lab

Một Nexus lab dùng Nexus Repository 3.84+ và PostgreSQL, có:
- Maven hosted repository.
- npm hosted repository.
- Một file blob store.
- Một S3 blob store.
- Database backup và blob store snapshot khác timestamp.

Không thực hành trên production. Tạo artifact thử nghiệm riêng và giữ một bản checksum độc lập.

### 14.2. Phần A — Phân loại triệu chứng

Tạo hoặc mô phỏng các tình huống:
1. Search không thấy component nhưng direct download được.
2. Browse tree thiếu component.
3. Database backup cũ hơn blob snapshot; binary/metadata tồn tại nhưng DB row không có.
4. DB row có nhưng file test không còn trong blob store.
5. Một component bị cleanup/soft-delete theo policy.

Với mỗi tình huống, ghi rõ có bằng chứng cần data repair hay cần một task khác.

### 14.3. Phần B — Tạo Data Repair Plan

Trong lab có backup/snapshot có thể phục hồi:
1. Ghi thời điểm database và storage snapshot.
2. Chọn blob store liên quan.
3. Chọn time range phù hợp.
4. Ưu tiên repository đang cần phục hồi.
5. Bật Dry Run.
6. Tạo plan và lưu ID/report.

### 14.4. Phần C — Review plan

Review từng action:
- DB row tồn tại hay thiếu?
- Metadata tồn tại hay thiếu?
- Binary tồn tại hay thiếu?
- Action là restore, notify hay no action?
- Có component ngoài time window không?
- Có asset soft-deleted cần giữ trạng thái xóa không?
- Có legacy blob layout/logging limitation không?

Chỉ approve nếu hành động nằm trong recovery scenario đã xác nhận.

### 14.5. Phần D — Execute và verify

1. Dùng Recovery Mode theo hướng dẫn lab nếu procedure yêu cầu.
2. Xác nhận task xung đột đã được xử lý.
3. Execute plan đã được duyệt.
4. Đọc task logs và reconciliation reports.
5. Xác minh component/asset xuất hiện đúng repository.
6. Download và so SHA-256 với artifact gốc.
7. Kiểm tra Maven/npm client resolve.
8. Thoát Recovery Mode khi các task kết thúc.

### 14.6. Phần E — Kiểm thử tình huống không cần repair

Với search index lỗi nhưng direct path hoạt động, lập kế hoạch rebuild index thay vì data repair. Với repository 403, sửa RBAC trong lab. Với component đã cleanup có chủ đích, kiểm tra Trash/retention và không tự khôi phục.

Mục tiêu là chứng minh người học biết dừng và chọn task phù hợp, không phải chạy repair càng nhiều càng tốt.

### 14.7. Phiếu bằng chứng

~~~text
Nexus version/build:
Database type/version:
Blob store name/type:
Incident ID:
Affected repository:
Affected component/asset:
Symptom:
Direct download result:
Search/Browse result:
RBAC check:
Cleanup/Trash/Purge check:
Database backup timestamp:
Blob store snapshot timestamp:
Failover/replication timeline:
DB row state:
Metadata file state:
Binary state:
Repair task version/name:
Recovery Mode state:
Plan ID:
Dry Run enabled:
Time range:
Repository priority:
Planned actions:
Review/approval:
Execute result:
Reconciliation report:
Checksum verification:
Consumer verification:
Known gaps:
Owner/support case:
~~~

### 14.8. Checklist nghiệm thu

| Hạng mục | Bằng chứng đạt |
| --- | --- |
| Root cause | Có timeline backup/restore/failover |
| Ba nguồn dữ liệu | DB row, metadata và binary được phân biệt |
| Lỗi không liên quan | Search/Browse/RBAC/proxy/cleanup đã được loại trừ |
| Version | Task đúng với Nexus version |
| New repair plan | Có plan ID và Dry Run khi hỗ trợ |
| Scope | Blob store/time window/repository được review |
| Action | Từng scenario được đánh giá |
| Recovery Mode | Bật/thoát theo procedure |
| Backup | DB và blob store có thể phục hồi |
| Execute | Có approval và task log |
| Integrity | Digest/checksum và client resolve được xác minh |
| Audit | Reconciliation report, owner và incident ID được lưu |
| Không repair vô cớ | Trường hợp không cần được xử lý bằng đúng task khác |

## 15. Câu hỏi tự đánh giá

1. Vì sao Nexus cần database row, metadata file và binary đồng bộ?
2. Data repair có thể phục hồi trường hợp nào khi binary còn nhưng DB row thiếu?
3. Vì sao database backup và blob store snapshot khác thời điểm có thể tạo mismatch?
4. Search index lỗi khác data inconsistency thế nào?
5. Khi nào dùng Repair - Rebuild repository search thay cho Data Repair Plan?
6. Nexus 3.83/3.84 thay đổi quy trình reconcile ra sao?
7. Hai giai đoạn Data Repair Plan và Execute Data Repair Plan có vai trò gì?
8. Dry Run giúp giảm rủi ro thế nào?
9. Time window và repository prioritization ảnh hưởng recovery ra sao?
10. Recovery Mode làm gì với background tasks xung đột?
11. Vì sao không chạy reconcile component database trong hoạt động bình thường?
12. Legacy vol/chap blob layout có giới hạn gì trong việc nhận diện blob?
13. Nếu database row tồn tại nhưng binary mất, data repair có thể tái tạo bytes không?
14. Những điều kiện nào cần thỏa trước khi thoát Recovery Mode?
15. Bằng chứng nào xác nhận repair thành công và artifact vẫn toàn vẹn?

**Tiêu chí hoàn thành:** người học chỉ đề xuất data repair khi đã có bằng chứng database/metadata/blob mismatch do backup, restore hoặc failover; chọn đúng task theo Nexus version; tạo và review Data Repair Plan/Dry Run trước khi execute; kiểm soát Recovery Mode và task xung đột; xác minh artifact bằng download, checksum và reconciliation report; đồng thời biết dừng/escalate khi plan không đủ căn cứ.
