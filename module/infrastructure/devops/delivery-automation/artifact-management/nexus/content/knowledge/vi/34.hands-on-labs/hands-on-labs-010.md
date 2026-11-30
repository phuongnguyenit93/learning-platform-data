# Thiết kế chính sách lưu giữ cùng kế hoạch sao lưu và phục hồi

Trong vận hành Sonatype Nexus Repository, chính sách lưu giữ quyết định artifact nào còn được giữ trong repository; kế hoạch sao lưu và phục hồi bảo vệ khả năng lấy lại metadata, cấu hình và nội dung artifact khi có sự cố. Hai việc này cần được thiết kế cùng nhau: nếu cleanup xóa nhầm component hoặc backup không chứa đúng blob store tương ứng với database, tổ chức có thể mất artifact cần cho build và phát hành.

Bài thực hành này đưa người học qua một tình huống giả lập: xây dựng retention policy cho Maven SNAPSHOT và proxy cache, bảo vệ release, lập backup set có mốc nhất quán, sau đó diễn tập restore trên môi trường cô lập. Người học sẽ tạo bằng chứng bằng preview cleanup, backup manifest, kết quả restore và kiểm tra checksum.

Bài áp dụng cho Sonatype Nexus Repository 3 self-hosted. Các bước giao diện, tính năng cleanup và tên task có thể thay đổi theo phiên bản và entitlement đang sử dụng. Hãy kiểm tra license/edition, database backend và phiên bản Nexus của lab trước khi thực hiện.

## 1. Mục tiêu và kết quả cần nộp

Sau khi hoàn thành lab, người học có thể:

- Phân loại repository theo mức độ quan trọng và thời gian cần giữ artifact.
- Thiết kế cleanup policy riêng cho hosted SNAPSHOT, proxy cache và release.
- Đọc preview để xác nhận policy chỉ chọn component dự kiến.
- Phân biệt soft delete với việc compact blob store để giải phóng dung lượng.
- Xác định RPO, RTO và các thành phần cần có trong backup set.
- Lập kế hoạch backup nhất quán giữa database, blob store và filesystem.
- Phục hồi bản sao Nexus trong môi trường cô lập và xác minh artifact sau restore.

**Kết quả thực hành cần lưu:**

1. Bảng inventory và retention matrix cho các repository trong lab.
2. Cleanup policy đã tạo, repository được gán và preview report.
3. Backup runbook nêu RPO/RTO, thành phần backup, thời điểm và nơi lưu.
4. Backup manifest ghi mốc thời gian, dung lượng, checksum và trạng thái từng phần.
5. Biên bản restore drill với thời gian thực tế, kết quả kiểm tra và sai lệch còn lại.

## 2. Bối cảnh và chuẩn bị môi trường

### 2.1. Kịch bản giả lập

Một nhóm phát triển sử dụng Nexus để quản lý artifact cho build và phát hành. Môi trường có các repository sau:

| Repository mẫu | Loại | Nội dung | Mức độ quan trọng |
|---|---|---|---|
| **maven-releases** | Maven hosted | Release nội bộ đã được kiểm thử và dùng trong production | Rất cao |
| **maven-snapshots** | Maven hosted | Bản build phát triển được cập nhật thường xuyên | Trung bình |
| **maven-central-proxy** | Maven proxy | Dependency được cache từ Maven Central | Trung bình |
| **maven-public** | Maven group | Endpoint đọc chung cho developer và CI | Cao |
| **npm-hosted** | npm hosted | Package nội bộ | Cao |
| **docker-hosted** | Docker hosted | Image nội bộ được phát hành | Cao |

Tên repository chỉ là ví dụ. Thay bằng repository thực tế trong lab và ghi rõ Blob Store mà từng repository sử dụng.

Giả định mục tiêu khôi phục của môi trường lab:

- **RPO mục tiêu: 24 giờ.** Dữ liệu phát sinh sau recovery point gần nhất có thể phải tạo lại, tối đa theo mục tiêu này.
- **RTO mục tiêu: 4 giờ.** Dịch vụ cần hoạt động trở lại trong khoảng thời gian này sau khi bắt đầu phục hồi.

Đây là con số giả lập để luyện tập, không phải giá trị mặc định hay cam kết của Nexus. Môi trường production cần xác định RPO/RTO theo yêu cầu nghiệp vụ, dung lượng dữ liệu, thời gian truyền blob store và tốc độ restore thực tế.

### 2.2. Điều kiện tiên quyết

Chuẩn bị:

- Một Nexus Repository 3 self-hosted không phục vụ production, có quyền quản trị cần thiết.
- Quyền chỉnh sửa repository và quyền quản lý task.
- Cleanup Policies entitlement phù hợp. Tính năng này phụ thuộc edition/license; xác nhận trong môi trường trước khi bắt đầu.
- Một repository Maven hosted dành cho SNAPSHOT, một Maven proxy và một Maven hosted dành cho release.
- Quyền đọc thông tin database backend: PostgreSQL hoặc H2.
- Quyền truy cập file system hoặc object storage chứa blob store.
- Một vùng backup độc lập với máy chủ Nexus và quyền đọc/ghi vào vùng đó.
- Một môi trường Nexus cô lập để diễn tập restore, không kết nối load balancer hoặc CI production.
- Một số component mẫu đã có độ tuổi và lịch sử tải xuống đủ để preview cleanup.

Không thực hiện cleanup, compact hoặc restore trên repository production trong lab. Nếu chưa có dữ liệu đủ tuổi để thỏa điều kiện cleanup, hãy dùng repository thử nghiệm riêng và chờ dữ liệu mẫu đạt tuổi yêu cầu; không chỉnh đồng hồ hệ thống hoặc sửa trực tiếp blob để tạo dữ liệu giả.

## 3. Bước 1 — Lập inventory và phân loại dữ liệu

Trước khi tạo cleanup policy, hãy ghi lại dữ liệu cần bảo vệ và nhu cầu sử dụng của từng repository. Đừng đặt cùng một thời hạn lưu giữ cho mọi loại artifact: release production, SNAPSHOT và proxy cache có vòng đời khác nhau.

Điền bảng inventory sau cho môi trường lab:

| Repository | Owner | Consumer | Blob Store | Dữ liệu cần giữ | Rủi ro khi xóa |
|---|---|---|---|---|---|
| **maven-releases** | Release team | Production, UAT | [blob-store-name] | Release đã phát hành và dependency lịch sử | Build/deploy cũ không tái lập được |
| **maven-snapshots** | Development team | CI, integration test | [blob-store-name] | SNAPSHOT đang được nhánh hoạt động tham chiếu | CI hoặc test branch không resolve được |
| **maven-central-proxy** | Platform team | Developer, CI | [blob-store-name] | Dependency thường dùng hoặc cần build offline | Cache miss làm tăng thời gian tải và phụ thuộc upstream |
| **maven-public** | Platform team | Maven clients | Không có blob riêng nếu chỉ là group | Endpoint và membership đúng | Client không tìm thấy nguồn artifact |
| **npm-hosted** | Package owner | Application build | [blob-store-name] | Package nội bộ đang được ứng dụng sử dụng | Build ứng dụng không cài được package |
| **docker-hosted** | Container team | Runtime, CI | [blob-store-name] | Image đang triển khai và image rollback | Không thể pull image để rollback |

Với mỗi repository, xác định:

- Artifact nào bắt buộc phải giữ vì đang chạy trong production.
- Artifact nào có thể tái tạo từ source hoặc upstream.
- Artifact nào phải giữ vì yêu cầu kiểm toán, hợp đồng hoặc thời gian hỗ trợ.
- Ai phê duyệt việc thay đổi retention.
- Repository có được backup trong cùng một backup set hay dùng cơ chế snapshot/replication riêng.
- Ai có quyền chạy cleanup, compact, backup và restore.

**Phân biệt ba nhóm dữ liệu:**

- Release đã phát hành cần chính sách bảo vệ nghiêm ngặt. Không dùng cleanup dựa trên tuổi hoặc lượt tải nếu chưa xác định được nghĩa vụ lưu giữ.
- SNAPSHOT là dữ liệu phát triển có thể thay đổi và thường cần retention ngắn hơn.
- Proxy cache có thể tải lại từ upstream, nhưng cần giữ đủ lâu để hỗ trợ build lặp lại, build offline hoặc upstream tạm thời không sẵn sàng.

## 4. Bước 2 — Thiết kế retention matrix

Dùng các chính sách mẫu dưới đây làm điểm bắt đầu cho lab. Các mốc 30 và 120 ngày là giả định thực hành; điều chỉnh theo nhịp release, tần suất build và nhu cầu sử dụng của nhóm.

| Nhóm dữ liệu | Chính sách mẫu | Repository áp dụng | Lý do |
|---|---|---|---|
| Maven SNAPSHOT | Xóa SNAPSHOT cũ hơn 30 ngày | **maven-snapshots** | Giảm các bản build phát triển không còn được dùng |
| Maven proxy cache | Xóa component không được tải trong 120 ngày | **maven-central-proxy** | Giữ cache đang được dùng và loại nội dung ít truy cập |
| Maven release | Không áp dụng cleanup tự động trong lab | **maven-releases** | Bảo vệ khả năng tái lập build và rollback |
| npm hosted | Giữ theo vòng đời package và chính sách deprecation của tổ chức | **npm-hosted** | Tránh xóa package vẫn được ứng dụng tham chiếu |
| Docker hosted | Giữ image đang triển khai và các tag rollback đã duyệt | **docker-hosted** | Bảo đảm có thể pull image theo tag/digest |

### 4.1. Hiểu các tiêu chí cleanup

Các tiêu chí phổ biến có ý nghĩa khác nhau:

- **Component Age (Days):** dựa trên tuổi component. Với hosted repository, tuổi tính từ lúc upload hoặc cập nhật; với proxy repository, tính từ lần đầu được tải xuống.
- **Component Usage (Days):** dựa trên lần tải gần nhất. Nếu component chưa từng được tải, ngày publish hoặc update được dùng làm mốc.
- **Release Type:** phân biệt release và prerelease theo format. Với Maven, version chứa chuỗi **-SNAPSHOT** được xem là prerelease.
- **Retain Select Versions:** giữ lại số phiên bản mới nhất theo format được hỗ trợ; khả năng này phụ thuộc edition, database và phiên bản Nexus.

Các điều kiện trong cùng một cleanup policy được kết hợp theo logic AND: component phải thỏa mọi tiêu chí đã chọn mới được đánh dấu cleanup. Nhiều policy có thể cùng gán vào repository và có thể có điều kiện chồng lấn, vì vậy cần xem xét tổng hợp các policy trước khi áp dụng.

### 4.2. Tạo policy cho Maven SNAPSHOT

Mục tiêu là chỉ chọn các SNAPSHOT cũ hơn 30 ngày trong repository **maven-snapshots**.

Trong Nexus:

1. Mở **Settings → Cleanup Policies** ở giao diện mới. Với Classic UI, mở **Settings → Repository → Cleanup Policies**.
2. Chọn **Create Cleanup Policy**.
3. Đặt tên **maven-snapshots-30d**.
4. Chọn format **Maven**.
5. Chọn Release Type là **Pre-releases**.
6. Chọn tiêu chí **Component Age (Days)** và nhập **30**.
7. Lưu policy.
8. Mở **maven-snapshots**, vào phần **Cleanup**, gán policy vừa tạo và lưu repository.

Với Maven, Release Type Pre-releases chọn version chứa **-SNAPSHOT**. Component Age trên hosted repository được tính từ lúc component được upload hoặc cập nhật. Vì vậy, policy này nhắm tới SNAPSHOT đã cũ hơn ngưỡng đã chọn.

### 4.3. Tạo policy cho Maven proxy cache

Mục tiêu là đánh dấu component proxy không được tải trong 120 ngày.

1. Mở **Settings → Cleanup Policies**.
2. Tạo policy tên **maven-proxy-unused-120d**.
3. Chọn format **Maven**.
4. Chọn tiêu chí **Component Usage (Days)** và nhập **120**.
5. Không chọn Release Type nếu chính sách muốn áp dụng cho cả release và SNAPSHOT trong cache.
6. Lưu policy.
7. Mở **maven-central-proxy**, vào phần **Cleanup**, gán policy và lưu.

Tiêu chí Component Usage sử dụng lần tải cuối. Với component chưa từng được tải, ngày publish/update được dùng làm mốc. Hãy kiểm tra lịch sử tải của các dependency quan trọng trước khi dùng ngưỡng này.

### 4.4. Bảo vệ release và các image production

Trong lab, không gán cleanup policy cho **maven-releases**. Ghi rõ ngoại lệ này trong retention matrix và yêu cầu phê duyệt riêng nếu sau này tổ chức muốn dọn release cũ.

Với Docker, phải xem xét cách tag và digest tham chiếu manifest/layer. Cleanup policy có thể nhắm đến tag/manifest theo tiêu chí của format; các image được pull theo digest nhưng không còn tag cần được đánh giá riêng. Không áp dụng quy tắc xóa theo tuổi đơn giản lên repository image production khi chưa biết tác động đến tag, manifest và layer.

## 5. Bước 3 — Preview và phê duyệt cleanup

Preview là bước bắt buộc trong lab trước khi chạy cleanup trên repository có dữ liệu cần giữ.

Với từng policy:

1. Mở trang Cleanup Policies và chọn policy.
2. Chọn repository cần preview trong **Preview Cleanup Policy Results**.
3. Tạo preview hoặc CSV report tùy giao diện.
4. Đọc danh sách namespace, component name, version và path.
5. Đối chiếu các component được chọn với inventory và danh sách artifact cần giữ.
6. Ghi lại số lượng dự kiến, thời điểm preview và người review.
7. Nếu có component cần giữ bị chọn, chỉnh policy hoặc tách repository/phạm vi trước khi tiếp tục.

Preview là ảnh chụp tại một thời điểm, không phải audit cố định. Component mới có thể được publish hoặc tải xuống giữa lúc preview và lúc cleanup chạy; số lượng thực tế có thể khác preview. Với repository lớn, truy vấn preview cũng có thể mất thời gian.

**Bài kiểm tra phê duyệt:**

| Policy | Repository | Component dự kiến | Có component cần giữ bị chọn? | Quyết định |
|---|---|---:|---|---|
| **maven-snapshots-30d** | **maven-snapshots** | [điền từ preview] | Có/Không | Approve/Revise |
| **maven-proxy-unused-120d** | **maven-central-proxy** | [điền từ preview] | Có/Không | Approve/Revise |
| Không áp dụng | **maven-releases** | 0 | Không | Excluded |

Nếu preview không có dữ liệu, xác nhận repository có component phù hợp với điều kiện tuổi/lượt tải chưa. Không hạ ngưỡng trên repository thật chỉ để tạo ra kết quả preview.

## 6. Bước 4 — Chạy cleanup và hiểu thời điểm giải phóng dung lượng

Cleanup policy không tự xóa binary khỏi blob store ngay lập tức. Nexus dùng các task theo từng giai đoạn:

1. **Admin - Cleanup repositories using their associated policies** đánh dấu component phù hợp là soft-deleted.
2. **Admin - Cleanup unused asset blobs** đánh dấu các asset blob mồ côi không còn được component tham chiếu.
3. **Admin - Compact blob store** loại bỏ blob đã soft-delete khỏi storage để thu hồi dung lượng.

Soft delete giúp component biến mất khỏi giao diện và cho phép khôi phục trong giai đoạn còn giữ blob. Dữ liệu soft-deleted vẫn chiếm dung lượng. Compact blob store là bước xóa vật lý; sau khi blob bị hard-delete, việc khôi phục cần bản backup hoặc bản sao hợp lệ khác.

Trong giao diện **Settings → Tasks**:

- Kiểm tra task **Admin - Cleanup repositories using their associated policies**.
- Kiểm tra task **Admin - Cleanup unused asset blobs** cho format liên quan.
- Kiểm tra task **Admin - Compact blob store** cho từng blob store cần thu hồi dung lượng.
- Đọc trạng thái, thời điểm chạy, log và phạm vi repository/blob store.
- Với Compact Blob Store, cân nhắc cấu hình **Blobs Older Than** để giữ blob đã soft-delete trong một khoảng thời gian trước khi hard-delete. Thuộc tính này có từ Nexus Repository 3.80.0; xác minh giao diện và hành vi theo phiên bản đang chạy.

Trong lab, sau khi preview được phê duyệt, chạy cleanup policy trên repository thử nghiệm. Xác nhận component mục tiêu đã bị soft-delete và không còn xuất hiện trong browse. Kiểm tra log và số lượng component bị tác động.

Nếu mục tiêu là luyện khôi phục soft-deleted component, dừng trước bước compact. Nếu muốn luyện thu hồi dung lượng, chỉ chạy compact trên blob store thử nghiệm sau khi đã xác nhận backup và thời gian giữ soft-delete.

Không kết luận dung lượng đã giảm chỉ vì component biến mất khỏi UI. Kiểm tra storage metrics và dung lượng blob store sau khi các task tương ứng hoàn tất.

## 7. Bước 5 — Xác định RPO, RTO và backup set

### 7.1. RPO và RTO

- **RPO (Recovery Point Objective):** mức dữ liệu tối đa có thể chấp nhận mất, đo bằng khoảng thời gian từ thời điểm sự cố đến recovery point gần nhất.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ và đưa nó trở lại trạng thái phục vụ.

Ví dụ trong lab:

| Thông số | Mục tiêu giả lập | Cách đáp ứng |
|---|---|---|
| RPO | 24 giờ | Backup database, blob store và filesystem tối thiểu mỗi ngày theo cùng recovery point |
| RTO | 4 giờ | Chuẩn bị runbook, tài nguyên restore, quyền truy cập và diễn tập theo lịch |
| Backup retention | 30 bản daily, 12 bản weekly, 12 bản monthly | Giữ nhiều mốc để phục hồi về trước thời điểm dữ liệu hỏng |
| Restore test | Mỗi quý | Khôi phục vào môi trường cô lập, đo thời gian và xác minh artifact |

Retention của backup khác retention của component. Cleanup policy có thể xóa artifact khỏi repository đang chạy, còn backup retention quyết định còn bao nhiêu mốc lịch sử để phục hồi. Cần bảo đảm backup có thể khôi phục các artifact phải giữ theo chính sách lưu trữ.

### 7.2. Các thành phần cần backup

Nexus lưu nội dung repository trong blob store, metadata và cấu hình trong database. Backup chỉ database hoặc chỉ blob store đều không đủ.

| Thành phần | Nội dung | Cách bảo vệ |
|---|---|---|
| Database | Component metadata, asset references, repository configuration và security data | PostgreSQL-native backup hoặc dịch vụ backup của nhà cung cấp; H2 dùng quy trình H2 tương ứng |
| File blob store | Binary artifact trong thư mục blob | Filesystem snapshot/backup |
| S3 hoặc object storage | Blob artifact trong bucket | Snapshot, versioning/replication và cơ chế backup của cloud provider |
| Nexus data directory | Repository data và các dữ liệu do Nexus quản lý | Backup filesystem; loại trừ thư mục blobs nếu đã backup riêng |
| Node ID | ID riêng của instance | Giữ thư mục **$data-dir/keystores/node/** và phục hồi đúng vị trí |
| Application/configuration | Application directory, cấu hình, plugin/capability và thiết lập môi trường cần thiết | Backup cấu hình và ghi lại phiên bản, tham số triển khai |
| Secrets và certificates | Credential database, object storage, TLS, external auth | Lưu trong secret manager/backup được mã hóa và kiểm soát quyền |

Database có tham chiếu đến blob store. Nếu database và blob store được backup tại các thời điểm không tương ứng, metadata có thể trỏ đến blob không tồn tại hoặc blob còn nhưng thiếu database record.

Lên lịch backup database và repository data ở thời điểm gần nhau để giảm sai lệch. Với PostgreSQL-backed deployment, Nexus không hỗ trợ global read-only mode; ngay cả một số download request cũng có thể cập nhật metadata. Nếu cần mức nhất quán cao nhất giữa PostgreSQL và blob store, dừng Nexus trong backup window theo hướng dẫn Sonatype.

### 7.3. Lập lịch backup cho PostgreSQL

Với production, PostgreSQL là backend được khuyến nghị. Backup PostgreSQL được thực hiện bên ngoài Nexus bằng công cụ PostgreSQL hoặc khả năng backup của hạ tầng.

Ví dụ dùng **pg_dump** định dạng custom:

~~~bash
pg_dump -h <db-host> -U <backup-user> -d <nexus-db> -Fc -f nexus-db-YYYYMMDD.dump
~~~

- Thay placeholder bằng host, user, database và đường dẫn backup của lab.
- Cấp credential qua cơ chế an toàn như secret manager hoặc **.pgpass**; không ghi mật khẩu trực tiếp vào command line hoặc script được commit.
- Định dạng custom đã được nén; không cần gzip thêm.
- Lưu thời điểm bắt đầu/kết thúc, kích thước file, mã thoát và kết quả kiểm tra backup.
- Với database lớn hoặc yêu cầu PITR, đánh giá **pg_basebackup**, WAL archiving và quy trình của PostgreSQL/nhà cung cấp hạ tầng.

Để có consistency mạnh nhất, đưa Nexus vào maintenance window, dừng ứng dụng, tạo backup PostgreSQL và snapshot/copy blob store cùng filesystem data, sau đó mới khởi động lại. Nếu sử dụng backup trực tuyến, phải hiểu rõ consistency guarantees của database và storage snapshot; ghi nhận recovery point của từng phần.

### 7.4. Backup blob store và filesystem

Với File blob store, backup thư mục chứa blob; cấu hình phổ biến nằm dưới:

~~~text
$data-dir/blobs/
~~~

Với S3 hoặc cloud storage, dùng công cụ backup/replication được nhà cung cấp hỗ trợ. Nếu dùng S3 replication, bật versioning ở cả bucket nguồn và bucket đích theo yêu cầu của Sonatype.

Khi backup toàn bộ data directory và blob store riêng, loại trừ **$data-dir/blobs** khỏi bản backup data directory để tránh lưu trùng dữ liệu lớn. Đồng thời giữ:

~~~text
$data-dir/keystores/node/
~~~

Nếu phục hồi hoặc chuyển instance sang máy khác, đặt lại Node ID vào đúng vị trí trước khi Nexus khởi động.

Backup application directory và các file cấu hình cần thiết để tái tạo đúng phiên bản, Java/runtime, plugin, certificate và tham số khởi động. Secret cần được bảo vệ riêng với quyền truy cập hạn chế.

### 7.5. Trường hợp H2

Nếu lab dùng H2 thay vì PostgreSQL:

- Sonatype khuyến nghị backup offline thư mục **$data-dir/db** khi Nexus đã dừng.
- Có thể dùng task **Admin - Backup H2 Database**; quyền ghi sẽ tạm thời bị đình chỉ trong lúc task chạy, nên đặt vào giờ thấp điểm.
- Backup blob store tương ứng với cùng thời điểm backup database.
- Giữ Node ID và các dữ liệu filesystem cần thiết.
- Khi restore offline, phục hồi đầy đủ các file database từ cùng một mốc; không ghép từng file từ các lần backup khác nhau.
- Khôi phục blob store tương ứng trước khi khởi động Nexus.

## 8. Bước 6 — Tạo backup manifest và xác minh bản backup

Một backup job có trạng thái Success chưa chứng minh rằng có thể restore. Tạo manifest cho mỗi lần backup để nhận biết các thành phần có cùng recovery point.

Mẫu manifest:

~~~text
Backup ID: nexus-lab-2026-11-30T0200Z
Nexus version: <version>
Database type: PostgreSQL
Database recovery point: <timestamp>
Blob store snapshot: <snapshot-id-or-timestamp>
Filesystem backup: <backup-id-or-timestamp>
Node ID included: yes/no
Configuration backup: <backup-id>
Encryption: <method/key-reference>
RPO target: 24h
RTO target: 4h
Backup validation: pass/fail
Restore test date: <date>
Owner: <team-or-person>
~~~

Kiểm tra:

1. Database backup tồn tại, có kích thước hợp lý và đọc được bằng công cụ kiểm tra tương ứng.
2. Blob store snapshot/backup tồn tại cho tất cả blob store đã inventory.
3. Filesystem backup chứa cấu hình cần thiết và Node ID.
4. Thời điểm database và blob store khớp recovery point theo kế hoạch.
5. Backup được mã hóa và có quyền truy cập/khôi phục khóa.
6. Bản backup được sao chép tới vùng lưu trữ độc lập, có kiểm soát truy cập.
7. Manifest, checksum file backup và log job được lưu cùng backup set.

Ví dụ tạo SHA-256 cho file dump:

~~~bash
sha256sum nexus-db-YYYYMMDD.dump
~~~

Lưu hash trong manifest hoặc file checksum. Hash giúp phát hiện file backup bị thay đổi trong quá trình lưu/chuyển; nó không thay thế việc restore test.

## 9. Bước 7 — Diễn tập phục hồi trên môi trường cô lập

Mục tiêu là chứng minh backup có thể tạo lại một Nexus hoạt động, có repository và artifact đúng. Dùng môi trường restore riêng, tách khỏi load balancer, DNS và CI production.

### 9.1. Chuẩn bị restore target

- Cài đúng phiên bản Nexus tương thích với backup và quy trình nâng cấp đã được hỗ trợ.
- Chuẩn bị PostgreSQL tương thích nếu backup dùng PostgreSQL.
- Chuẩn bị dung lượng cho blob store và filesystem.
- Chuẩn bị credential, certificate, plugin và cấu hình cần thiết.
- Chặn traffic production và ngăn CI/CD tự động publish vào restore target.
- Ghi nhận thời điểm bắt đầu để đo RTO.

### 9.2. Phục hồi PostgreSQL-backed deployment

Theo quy trình backup đã chọn, thực hiện ở mức tổng quát:

1. Dừng Nexus trên restore target.
2. Phục hồi PostgreSQL database từ backup hoặc recovery point đã chọn.
3. Phục hồi blob storage tương ứng với cùng recovery point.
4. Phục hồi các filesystem data cần thiết, application/configuration và Node ID.
5. Kiểm tra owner, permission, mount và credential truy cập storage/database.
6. Khởi động Nexus trong mạng cô lập.
7. Kiểm tra log startup và trạng thái database/blob store.
8. Xác minh repository, component, asset và quyền truy cập.

Với File blob store, phục hồi đúng thư mục blob. Với S3/object storage, trỏ cấu hình tới bucket/prefix đã phục hồi và xác nhận credential cùng version/replication state. Không trộn blob store từ recovery point khác với database mà chưa đánh giá consistency.

### 9.3. Phục hồi H2-backed deployment

Nếu sử dụng backup H2:

1. Dừng Nexus.
2. Xác định gói backup H2 và thời điểm tương ứng.
3. Phục hồi đầy đủ các file database thuộc cùng timestamp vào **$data-dir/db**.
4. Phục hồi blob store được backup cùng thời điểm.
5. Phục hồi Node ID vào **$data-dir/keystores/node/**.
6. Kiểm tra permission và cấu hình.
7. Khởi động Nexus và kiểm tra log.

Không khôi phục riêng lẻ các file H2 từ các timestamp khác nhau. Nếu database và blob store lệch thời điểm, cần đánh giá quy trình reconciliation phù hợp trước khi mở dịch vụ.

### 9.4. Xử lý database và blob store không đồng bộ

Nếu restore cho thấy blob tồn tại nhưng database thiếu record, hoặc database tham chiếu nội dung không còn trong blob store, dừng việc mở traffic và lập kế hoạch xử lý.

Từ Nexus Repository 3.84.0, tên task trong UI gồm:

| Tên cũ | Tên từ 3.84.0 |
|---|---|
| Verify and Repair Data Consistency | Repair - Data Repair Plan |
| Execute Plan Data Repair | Repair - Execute Data Repair Plan |

Data Repair Plan tạo kế hoạch các hành động reconciliation để xem xét. Đọc chi tiết plan qua API trước khi thực thi. **Không cần execute chỉ để xem plan.**

Khi thực sự cần áp dụng:

1. Giữ nguyên backup và log trước repair.
2. Xác định blob store, repository và khoảng thời gian cần reconcile.
3. Chọn blob store và repository ưu tiên phù hợp.
4. Tạo Data Repair Plan và đọc các hành động được đề xuất.
5. Kiểm tra các mục tạo lại database record, metadata hoặc báo thiếu binary.
6. Thực hiện review và phê duyệt.
7. Bật Recovery Mode theo khuyến nghị Sonatype khi execute reconciliation plan.
8. Chạy Repair - Execute Data Repair Plan và thu thập kết quả.
9. Kiểm tra lại component và tải artifact thực tế.

Data Repair không thể tái tạo binary đã mất nếu không còn bản sao hợp lệ. Với database failure hoặc sai lệch lớn, thực hiện theo hướng dẫn Sonatype Support. Không dùng repair task như tác vụ bảo trì định kỳ.

## 10. Bước 8 — Xác minh artifact và đo RTO/RPO

Sau khi Nexus khởi động, chạy kiểm tra theo từng lớp.

### 10.1. Kiểm tra dịch vụ và repository

- Gọi Status API để xác nhận Nexus có thể phục vụ request.
- Kiểm tra log startup, database connection và blob store initialization.
- Mở giao diện và xác nhận repository quan trọng ở trạng thái phù hợp.
- Kiểm tra group membership và Remote Storage URL của proxy.
- Xác minh user, role và service account có quyền đúng.

Status API trả 200 chỉ chứng minh một phần trạng thái. Cần thực hiện request thực tế bằng tài khoản consumer và publisher thử nghiệm.

### 10.2. Kiểm tra artifact mẫu

Chọn ít nhất một component đại diện từ mỗi loại:

| Format | Thao tác | Bằng chứng |
|---|---|---|
| Maven | Tải POM và JAR qua hosted/group | GAV đúng, file mở được, SHA-256 khớp |
| npm | Cài package qua npm group | Package metadata và tarball đúng |
| Docker | Pull image theo tag hoặc digest | Manifest và digest khớp |
| Proxy | Tải component qua proxy | Cache hit hoặc upstream fetch thành công |

Ví dụ so sánh SHA-256 cho Maven:

~~~bash
sha256sum payment-api-2.4.0.jar
~~~

So sánh hash với baseline trước backup hoặc nguồn phát hành có thẩm quyền. Với Docker, ghi digest; với npm, đối chiếu integrity/tarball theo lockfile. Nếu không có baseline, ghi rõ giới hạn xác minh.

### 10.3. Đo RPO và RTO thực tế

Ghi lại:

- Thời điểm backup database và blob store.
- Thời điểm sự cố giả lập.
- Recovery point được chọn.
- Thời điểm Nexus sẵn sàng đọc.
- Thời điểm repository/client smoke test đạt.
- Thời điểm dịch vụ được xác nhận đủ điều kiện phục vụ.

Tính:

- **RPO thực tế:** thời gian từ dữ liệu cuối cùng có thể khôi phục đến thời điểm sự cố giả lập.
- **RTO thực tế:** thời gian từ lúc bắt đầu phục hồi đến lúc hoàn thành các kiểm tra bắt buộc và có thể mở traffic theo quy trình.

Nếu RPO thực tế lớn hơn 24 giờ hoặc RTO lớn hơn 4 giờ trong kịch bản lab, đề xuất thay đổi tần suất backup, phương án storage snapshot, dung lượng mạng, tài nguyên restore hoặc mức độ tự động hóa runbook.

## 11. Bảng xử lý lỗi trong lab

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Cleanup preview chọn release cần giữ | Policy áp dụng nhầm repository hoặc tiêu chí quá rộng | Gỡ policy khỏi release repository, điều chỉnh criteria và preview lại |
| Component bị soft-delete nhưng dung lượng không giảm | Blob chưa được compact | Kiểm tra cleanup unused asset blobs và Compact Blob Store |
| Compact task không chạy | Thiếu quyền, task chưa cấu hình cho blob store hoặc storage lỗi | Kiểm tra task log, quyền và blob store state |
| Proxy cache bị xóa quá nhiều | Component Usage threshold quá ngắn hoặc component ít được tải nhưng vẫn cần cho build | Tăng thời hạn, thêm ngoại lệ hoặc giữ component quan trọng trong hosted |
| Backup database thành công nhưng artifact tải lỗi | Blob store không cùng recovery point hoặc thiếu backup | Đối chiếu manifest, snapshot timestamp và storage restore |
| Nexus khởi động nhưng component biến mất | Database và blob store không đồng bộ hoặc metadata thiếu | Kiểm tra log và lập Data Repair Plan |
| Restore báo không truy cập blob store | Sai mount, bucket, credential hoặc permission | Kiểm tra storage endpoint, secret, owner và cấu hình blob store |
| Node ID metrics không đúng sau restore | Thiếu hoặc đặt sai Node ID files | Phục hồi **$data-dir/keystores/node/** đúng vị trí trước startup |
| RTO vượt mục tiêu | Blob store lớn, restore chậm, thiếu tài nguyên hoặc runbook chưa đầy đủ | Đo riêng thời gian DB, storage, startup và validation; tối ưu từng giai đoạn |
| Backup không thể giải mã hoặc đọc | Thiếu key, checksum lỗi hoặc backup không đầy đủ | Kiểm tra secret/key escrow, backup manifest và restore thử định kỳ |

## 12. Bài nộp và tiêu chí đánh giá

Hoàn thiện biên bản thực hành với các mục sau:

### A. Retention policy

- [ ] Inventory có owner, consumer, blob store và mức độ quan trọng.
- [ ] Có retention matrix cho SNAPSHOT, proxy cache và release.
- [ ] Đã tạo policy **maven-snapshots-30d**.
- [ ] Đã tạo policy **maven-proxy-unused-120d**.
- [ ] Policy được gán đúng repository.
- [ ] Preview report được lưu và đã kiểm tra component bị chọn.
- [ ] Release production được bảo vệ khỏi cleanup ngoài ý muốn.
- [ ] Đã phân biệt soft delete và hard delete/compact.

### B. Backup và restore

- [ ] RPO/RTO mục tiêu được xác định.
- [ ] Database backend và backup method được ghi rõ.
- [ ] Tất cả blob store được đưa vào backup plan.
- [ ] Filesystem data và Node ID được bảo vệ.
- [ ] Backup database và blob store có recovery point tương ứng.
- [ ] Backup manifest có checksum và trạng thái từng thành phần.
- [ ] Đã restore vào môi trường cô lập.
- [ ] Đã kiểm tra Maven/npm/Docker artifact theo format đang dùng.
- [ ] Đã đo RPO/RTO thực tế.
- [ ] Có danh sách sai lệch, người phụ trách và hành động tiếp theo.

### C. Mẫu kết quả nghiệm thu

| Chỉ số | Kết quả lab | Đạt/Không đạt |
|---|---|---|
| RPO mục tiêu | 24 giờ | — |
| RPO thực tế | [điền] | [điền] |
| RTO mục tiêu | 4 giờ | — |
| RTO thực tế | [điền] | [điền] |
| Cleanup preview reviewed | [điền] | [điền] |
| Database restore | [điền] | [điền] |
| Blob store restore | [điền] | [điền] |
| Artifact checksum/digest | [điền] | [điền] |
| Client smoke tests | [điền] | [điền] |
| Open issues | [điền] | [điền] |

Bài thực hành đạt khi policy chỉ nhắm đúng nhóm artifact đã duyệt, backup set có thể khôi phục database cùng blob store, artifact quan trọng tải lại được và RPO/RTO thực tế được đo bằng bằng chứng. Một backup job báo Success nhưng chưa từng restore thử chưa đủ để kết luận kế hoạch phục hồi đã sẵn sàng.

## Tài liệu tham khảo

- [Sonatype: Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html) — tạo/gán policy, criteria theo format, preview, soft delete và compact blob store.
- [Sonatype: Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html) — blob store, Node ID, application/data directory và database backup.
- [Sonatype: Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html) — phương án backup/restore theo database và storage backend.
- [Sonatype: Backup and Restore a PostgreSQL-Backed Deployment](https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html) — phối hợp PostgreSQL, blob store, filesystem và recovery point.
- [Sonatype: Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html) — offline backup, Backup H2 Database task và restore.
- [Sonatype: Tasks](https://help.sonatype.com/en/tasks.html) — cleanup, compact blob store và các task bảo trì.
- [Sonatype: Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html) — tạo kế hoạch và thực thi reconciliation khi database và blob store không đồng bộ.
- [Sonatype: Backup/Same-Site Restore](https://help.sonatype.com/en/backup-same-site-restore.html) — RPO/RTO và yêu cầu diễn tập phục hồi.

