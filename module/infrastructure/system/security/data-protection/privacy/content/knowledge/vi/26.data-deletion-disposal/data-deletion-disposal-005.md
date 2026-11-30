# Xóa trong backup và archive

> **Chương:** Xóa và hủy dữ liệu  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — tìm hiểu bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, thực hiện quyền, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động.  
> **Trọng tâm:** Xử lý dữ liệu cá nhân trong **backup, snapshot, point-in-time recovery, bản sao lưu ngoài địa điểm và archive**, từ quyết định xóa hợp lệ đến kiểm soát thời hạn, quyền truy cập, khôi phục, ngoại lệ pháp lý, xóa/hủy phương tiện và bằng chứng. Đặc biệt chú ý sự khác biệt giữa **xóa khỏi hệ thống vận hành**, **ngăn dùng lại dữ liệu trong bản sao**, **hết hạn bản backup**, **xóa một đối tượng khỏi archive** và **xóa vật lý/cryptographic erase theo phạm vi chứng minh được**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **backup** và **archive** vẫn có thể chứa dữ liệu cá nhân, kể cả khi hồ sơ đã được xóa khỏi database chính.
2. Phân biệt **backup, disaster recovery, snapshot, replica, archive, log/PITR và export**, xác định mục đích và vòng đời riêng của chúng.
3. Nhận diện rủi ro từ **full/incremental/differential backup, snapshot bất biến, deduplication, object versioning, WORM/immutability, băng từ và cloud backup**.
4. Áp dụng **storage limitation, purpose limitation, data minimization, kiểm soát quyền và quyền xóa** mà không tự bịa thời hạn hoặc miễn trừ pháp lý chung cho backup.
5. Xây dựng **backup/archive inventory** liên kết loại dữ liệu, nguồn, nơi lưu, chủ sở hữu, người nhận, mức định danh, retention, ngoại lệ, key, khả năng xóa và restore.
6. Phân biệt **logical deletion, snapshot expiry, index removal, physical sanitization và cryptographic erasure**, biết khi nào một thao tác chưa đủ để tuyên bố đã xóa.
7. Thiết kế quy trình **xóa dữ liệu ở nguồn → xử lý bản sao đang dùng → áp vòng đời backup/archive → bảo vệ khi restore → đối soát**.
8. Ngăn dữ liệu đã xóa hoặc hoạt động đã bị đình chỉ **hồi sinh khi khôi phục snapshot, replay log, rehydrate archive hoặc import dataset cũ**.
9. Quản trị **legal hold, retention ngoại lệ, backup bất biến, vendor/subprocessor và các vùng xử lý khác** theo phê duyệt, phạm vi và thời gian review.
10. Thiết kế **runbook, mô hình trạng thái, event/tombstone ledger, bằng chứng per destination và kiểm thử DR** thể hiện trung thực những gì đã hoàn tất và giới hạn kỹ thuật.

## 1. Tình huống: người học đã được thông báo xóa nhưng dữ liệu xuất hiện lại

Nền tảng học trực tuyến giả định **LearningHub** có chức năng đóng tài khoản. Học viên L-24 yêu cầu xóa dữ liệu theo quyền được xác minh và đánh giá hợp lệ. Nhóm vận hành:

- Xóa profile và sự kiện không còn căn cứ giữ khỏi database chính.
- Xóa các bản ghi tương ứng khỏi search index.
- Gửi instruction tới vendor analytics.
- Cập nhật dashboard thành `ACCOUNT_DELETED`.
- Trả lời rằng dữ liệu của học viên đã được xóa.

Ba tuần sau có sự cố hạ tầng. Đội SRE khôi phục database từ snapshot cũ **trước thời điểm xóa**. Sau khi hệ thống mở lại, profile của L-24 tái xuất hiện. Một job CDC tiếp tục phát bản ghi cũ sang warehouse và search; dữ liệu có thể bị dùng hoặc tiết lộ lần nữa.

Điều gì sai?

- Quy trình xóa chỉ xem **các datastore đang chạy**.
- Snapshot chứa dữ liệu cũ được giữ mà thiếu **ràng buộc khi restore**.
- Không có nguồn đáng tin cậy ghi nhận **quyết định xóa mới hơn snapshot** để phát lại.
- Thời điểm báo cáo “xóa toàn bộ” vượt quá phạm vi chứng minh.
- Data map không thể hiện hết backup, archive và nguồn tái nạp.

> **Thông điệp chính:** Với backup không thể chỉnh sửa từng bản ghi, nhiệm vụ không dừng ở việc “chờ backup hết hạn”. Phải **đánh giá nghĩa vụ xóa, giới hạn sử dụng bản sao, quản lý retention, bảo vệ bản khôi phục khỏi phục vụ dữ liệu cũ và chứng minh kết quả theo từng đích**. Nếu kiến trúc không đáp ứng nghĩa vụ áp dụng, đó là rủi ro cần được xử lý, không phải mặc nhiên có ngoại lệ.

## 2. Backup và archive phục vụ những mục đích khác nhau

**Backup** là bản sao được tạo nhằm **phục hồi sau lỗi, mất dữ liệu hoặc sự cố**. **Archive** là nơi lưu dữ liệu ít dùng hơn, thường để **tra cứu, bảo lưu hồ sơ hoặc đáp ứng mục đích/nghĩa vụ còn tồn tại**. Cả hai có thể chứa dữ liệu cá nhân và phải được quản trị.

| Đặc điểm | Backup / disaster recovery | Archive |
| --- | --- | --- |
| Mục đích điển hình | Khôi phục hệ thống hoặc dữ liệu | Giữ hồ sơ có chủ đích để tra cứu/bằng chứng |
| Đường truy cập thông thường | Qua restore workflow, quyền hẹp | Có thể có API, truy vấn, dashboard, request để lấy hồ sơ |
| Độ chi tiết | Thường là bản sao rộng của dataset/hạ tầng | Có thể chọn hồ sơ hoặc tài liệu theo mục đích |
| Khả năng xóa từng cá nhân | Tùy công nghệ; snapshot bất biến có thể không hỗ trợ | Thường có thể thiết kế xóa theo object/document nếu không bị hạn chế hợp lệ |
| Retention | Theo khả năng phục hồi và nghĩa vụ liên quan | Theo lý do giữ hồ sơ, sự kiện kết thúc và ngoại lệ |
| Rủi ro nổi bật | Khôi phục làm hồi sinh dữ liệu đã xóa | Giữ hồ sơ định danh lâu, truy vấn lại, dùng cho mục đích mới |
| Evidence | Snapshot lifecycle, restore drill, access logs | Record-level lifecycle, access/retrieval logs, end action |

### 2.1. Những thứ hay bị gọi nhầm là backup

- **Read replica** đang phục vụ truy vấn là bản sao vận hành, không nên mặc định áp ngoại lệ backup.
- **Warehouse** chứa raw history để phân tích là kho phục vụ mục đích phân tích, không phải backup chỉ vì có bản copy.
- **Export CSV** gửi đối tác là một hoạt động chia sẻ và tạo bản sao ở bên nhận.
- **Soft-deleted table** trong database còn được query là lưu dữ liệu, không tự chuyển thành backup.
- **Search snapshot** phục vụ khôi phục index là backup của index, còn search index đang truy vấn là datastore đang hoạt động.
- **Archive có search/BI** là dữ liệu có thể tiếp tục được sử dụng; không thể gọi chung là “bản sao tĩnh nên không cần retention”.

### 2.2. Tên sản phẩm không quyết định nghĩa vụ

Một bucket có tên `backup-archive` có thể chứa cả snapshots, reports, logs và bằng chứng pháp lý. Phân loại phải dựa vào **mục đích, thao tác thực tế và khả năng truy cập**, không dựa vào tên thư mục.

## 3. Nguyên tắc privacy: giữ đủ để phục hồi, không giữ tùy tiện

Nguyên tắc **storage limitation** trong GDPR Điều 5(1)(e) nhấn mạnh không giữ dữ liệu cá nhân ở dạng có thể nhận diện **lâu hơn mức cần thiết cho mục đích xử lý**, với một số trường hợp đặc thù được quy định điều kiện riêng. Các nghĩa vụ về xóa, bảo vệ, minh bạch và giải trình phải được xem đồng thời theo pháp luật áp dụng.

### 3.1. Backup có mục đích hợp lệ không tự là lý do giữ vô hạn

Backup có thể phục vụ mục đích phục hồi. Nhưng cần quyết định:

1. Hệ thống/dataset nào cần khả năng khôi phục?
2. Mức mất dữ liệu và thời gian khôi phục chấp nhận được theo nghiệp vụ?
3. Giữ bao nhiêu thế hệ snapshot, theo lịch nào?
4. Có cần giữ dữ liệu định danh nguyên trạng không?
5. Có thể giảm phạm vi/loại trừ dữ liệu không cần?
6. Những bản sao nào ở region/vendor khác?
7. Khi snapshot hết kỳ hoặc mục đích, có cơ chế loại bỏ không?
8. Nếu có yêu cầu xóa, bản backup được xử lý thế nào theo **luật, kỹ thuật và rủi ro thực tế**?
9. Ai có quyền restore và dùng dữ liệu sau restore?
10. Bằng chứng nào chứng minh những kiểm soát đó hoạt động?

### 3.2. Archive phải có lý do lưu riêng

Một archive “để tiện tra cứu sau này” không tự là mục đích đủ cụ thể. Cần chỉ ra **nghĩa vụ lưu, nhu cầu phục vụ nghiệp vụ, phạm vi hồ sơ, thời gian/tiêu chí và truy cập cần thiết**, không sao chép mọi trường của tài khoản vào archive.

### 3.3. Không đặt số năm/chính sách từ ví dụ học tập

Thời hạn backup, archive, legal hold hoặc xóa dữ liệu phụ thuộc **luật, loại hồ sơ, vai trò xử lý, hợp đồng, mục đích và rủi ro**. Bài này không mặc định có một mốc ngày/tháng/năm áp dụng chung cho mọi tổ chức và quốc gia.

### 3.4. Nguyên tắc không biến thao tác vận hành thành miễn trừ

Câu “backup bất biến nên không xóa được ngay” mô tả một **giới hạn kỹ thuật**, không đủ để kết luận việc giữ dữ liệu là hợp pháp. Cần **đánh giá ngoại lệ/cơ sở giữ, giảm thiểu, bảo vệ, thời hạn và phương án thiết kế đáp ứng nghĩa vụ**.

## 4. Bản đồ vòng đời: dữ liệu cá nhân được nhân bản ở đâu?

~~~mermaid
flowchart LR
    U["Người học / DSAR"] --> API["Application API / Rights Workflow"]
    API --> DB[("Primary DB")]
    DB --> REP[("Read Replica")]
    DB --> CDC["WAL / CDC / PITR Logs"]
    DB --> BK[("Full + Incremental Backup")]
    BK --> DR[("Off-site / DR Backup")]
    BK --> SNAP[("Immutable Snapshot / WORM")]
    API --> FILE[("Object Storage / Exports")]
    API --> ARCH[("Records Archive")]
    ARCH --> AIDX[("Archive Search / Metadata Index")]
    BK --> CAT[("Backup Catalog / Restore Points")]
    DR --> VEND["Vendor / Subprocessor"]
    RULE["Retention + Deletion Policy"] --> ORCH["Deletion / Reconciliation"]
    ORCH --> DB
    ORCH --> REP
    ORCH --> FILE
    ORCH --> ARCH
    ORCH --> BK
    ORCH --> CAT
    ORCH --> LOG[("Evidence / Exception Registry")]
    BK --> RES["Restore Quarantine"]
    RULE --> RES
    RES --> GATE{"Apply newer deletion / rights state?"}
    GATE -->|"PASS"| PROD["Controlled Production Reopen"]
    GATE -->|"FAIL / UNKNOWN"| HOLD["Block + Investigate"]
~~~

Sơ đồ minh họa một kiến trúc tổng quát. **Mỗi hệ thống cần thể hiện rõ nơi lưu, ai có quyền đọc, cách xóa/hết hạn và nguồn dữ liệu tạo bản sao**. Nếu tài liệu backup thực tế còn băng từ, storage lạnh, object versioning hay snapshots của vendor, chúng cũng cần vào data map.

### 4.1. Những dữ liệu nằm ngoài “bản sao database”

- Metadata của backup catalog: tên tài khoản/tenant, object paths.
- Audit log của thao tác backup và restore.
- Key material hoặc thông tin tham chiếu giải mã.
- Manifest và chunk map của backup deduplicated.
- Temporary restore volume/disk.
- Object versions và replication targets.
- Notebook hoặc môi trường thử nghiệm phục hồi từ snapshot.
- Email/ticket chứa đường dẫn hoặc bản export dữ liệu.
- Archive index/suggest/search cache.
- Snapshot của search/warehouse.
- Các file do vendor nhận khi hỗ trợ sự cố.

### 4.2. Đối tượng cần quản lý là “chuỗi bản sao”

Không đủ biết `learner_profile` ở DB-A; cần biết DB-A được sao lưu qua **dịch vụ backup nào, snapshot nằm ở đâu, backup có version/chunk nào, ai có quyền restore, restore đi đâu và có job nào đọc bản cũ để tái tạo dữ liệu**.

## 5. Những công nghệ backup và hệ quả đối với xóa

| Cơ chế | Mô tả | Hệ quả xóa/retention |
| --- | --- | --- |
| **Full backup** | Bản sao toàn dataset tại một mốc | Có thể chứa tất cả hồ sơ lúc chụp; xóa một người có thể đòi rebuild hoặc hết hạn bản sao tùy công nghệ. |
| **Incremental backup** | Chỉ thay đổi sau mốc trước | Khôi phục cần chuỗi; dữ liệu cũ có thể nằm trong base backup hoặc các increment. |
| **Differential backup** | Thay đổi so với full backup nền | Cần kiểm soát cả full base và diff tương ứng. |
| **Snapshot block-level** | Ảnh trạng thái volumes/disk | Có thể giữ block cũ với copy-on-write hoặc cơ chế tương đương. |
| **DB logical dump** | Bản SQL/JSON/CSV từ dữ liệu DB | Có thể dễ lọc trước khi xuất, nhưng file dump vẫn là bản sao nhạy cảm. |
| **Continuous/PITR** | Logs/WAL và restore point trong cửa sổ | Khôi phục mốc trước xóa có thể hồi sinh dữ liệu. |
| **Object versioning** | Nhiều phiên bản object | Delete marker không nhất thiết xóa version cũ. |
| **WORM/immutable backup** | Không thể sửa/xóa trước mốc hoặc theo cơ chế khóa | Cần xem thiết kế, nghĩa vụ và vòng đời ngay trước khi tạo. |
| **Deduplicated backup** | Chunks được chia sẻ nhiều phiên | Xóa một file tham chiếu chưa chắc loại chunk; cần garbage collection/compaction. |
| **Tape/offline/off-site** | Sao lưu ngoại tuyến hoặc qua nhà cung cấp | Có thể khó sửa lẻ, phải quản lý kiểm kê, phương tiện, tiêu hủy và bằng chứng. |
| **Cold archive** | Kho ít truy cập, thời gian khôi phục dài | Vẫn cần retention và end action; khả năng khôi phục chậm không đồng nghĩa được giữ vô hạn. |

### 5.1. Xóa ở primary không sửa lịch sử snapshot

Snapshot chụp vào ngày A có thể giữ nội dung từ trước yêu cầu xóa ngày B. Chạy `DELETE FROM learners` tại ngày B **không viết lại snapshot ngày A**.

### 5.2. Xóa index backup không xóa dữ liệu nguồn

Một catalog entry bị xóa có thể làm snapshot khó truy cập hơn, nhưng storage blocks/chunks vẫn còn tùy công nghệ. Ngược lại, xóa dữ liệu vật lý mà không cập nhật catalog có thể làm xuất hiện restore point không hợp lệ. Cần hiểu semantics và evidence của nền tảng thực.

### 5.3. Xóa một version có thể không đủ

Object được versioned có thể vẫn có các phiên bản cũ sau khi thêm delete marker. Cần kiểm soát **noncurrent versions, delete markers, replicas, multipart uploads, caches và backup của bucket** theo khả năng dịch vụ thực tế.

## 6. Xóa logic, xóa vật lý, sanitize và cryptographic erase

Các từ “delete” và “destroy” có ý nghĩa khác nhau trong database, object store, thiết bị lưu và pháp luật.

### 6.1. Phân loại minh họa

| Thao tác | Điều đạt được | Điều chưa chứng minh |
| --- | --- | --- |
| **UI hide / account deactivation** | Người dùng không thấy hoặc không đăng nhập | Dữ liệu không còn trong DB/archive/backup |
| **Soft delete** | Bản ghi được đánh dấu | Byte và bản sao đã bị loại |
| **Logical deletion** | Bản ghi không còn có thể truy cập qua đường đọc đã xử lý | Từng block/snapshot/version đã bị ghi đè/xóa |
| **Object lifecycle expiration** | Vòng đời bucket/object áp thao tác được cấu hình | Mọi bản sao, version hoặc bản đã tải bị loại |
| **Backup expiry** | Restore point không còn được giữ/khôi phục theo chính sách | Mọi chunk vật lý đã bị sanitization ngay |
| **Media sanitization** | Xử lý phương tiện theo mục tiêu và kỹ thuật thích hợp | Mọi bản copy trên nhà cung cấp khác đã bị xóa |
| **Cryptographic erase** | Vô hiệu khả năng giải mã bằng cách loại khóa phù hợp trong điều kiện xác định | Ciphertext được xóa vật lý; không còn khóa/bản plaintext nào khác |
| **Anonymization** | Loại khả năng nhận diện ở mức phù hợp sau đánh giá | Chỉ đổi mã định danh/hash là đủ |
| **Archive restriction** | Hạn chế đối tượng và mục đích được truy cập | Dữ liệu đã xóa hoặc hết nghĩa vụ giữ |

### 6.2. Physical delete phụ thuộc tầng lưu

Với ổ SSD, copy-on-write filesystem, cloud object storage hoặc snapshot, thao tác xóa file có thể chỉ thay đổi **metadata/lớp truy cập**. Không tuyên bố ghi đè vật lý ngay trừ khi có cơ chế sanitization, quyền kiểm soát và bằng chứng phù hợp.

### 6.3. Cryptographic erase có điều kiện chặt

Xóa khóa có thể hữu ích khi toàn bộ dữ liệu cần loại đã được **mã hóa đầy đủ, không còn khóa có thể khôi phục hoặc plaintext copy, không dùng khóa chung làm ảnh hưởng dữ liệu còn cần và cơ chế hủy khóa đáng tin cậy**.

Nếu một key bảo vệ backup của cả 100.000 người, xóa key để thực hiện yêu cầu của một cá nhân có thể **làm hỏng toàn bộ khả năng khôi phục** và không phải biện pháp phù hợp. Thiết kế key granularity ngay từ đầu nếu định dùng crypto-erasure ở mức đối tượng.

### 6.4. Mã hóa khi lưu không tự tương đương xóa

Backup mã hóa nhưng tổ chức/vender vẫn giữ khóa hợp lệ và có quyền restore thì dữ liệu **vẫn có thể khôi phục**. Không báo “đã hủy dữ liệu” chỉ vì storage có encryption-at-rest.

## 7. Backup retention và quyền xóa: không có quy tắc miễn trừ mặc định

Một yêu cầu xóa theo quyền chủ thể dữ liệu cần được **xác minh, xác định phạm vi, điều kiện và ngoại lệ** theo pháp luật áp dụng. Backup có thể tạo khó khăn kỹ thuật khi xóa từng record, nhưng không tự được miễn mọi nghĩa vụ xóa.

### 7.1. Bốn khả năng sau khi đánh giá

1. **Có thể xóa từng record an toàn:** thực hiện theo cơ chế đã đánh giá, bảo toàn integrity của backup và bản khác.
2. **Có thể xây backup mới đã giảm dữ liệu:** cân nhắc rebaseline/rotate để các backup tương lai không chứa hồ sơ không còn cần, kết hợp xử lý các bản cũ.
3. **Backup cũ bất biến hoặc không hỗ trợ sửa lẻ:** đánh giá điều kiện pháp lý và phương án quản trị, hạn truy cập, cấm sử dụng khác, retention hữu hạn và restore guard; **không tự kết luận việc giữ đến hết kỳ luôn được phép**.
4. **Có nghĩa vụ giữ riêng hợp lệ:** hạn phạm vi, mục đích và quyền; review khi nghĩa vụ kết thúc, không áp cho mọi bản sao không cần.

### 7.2. Quy trình ra quyết định

| Câu hỏi | Người tham gia cần thiết |
| --- | --- |
| Có yêu cầu quyền hoặc hết retention thông thường không? | Rights team, Data Owner |
| Loại dữ liệu/bản sao nào liên quan? | Data Engineering, SRE, Vendor Owner |
| Luật và ngoại lệ nào thực sự áp dụng? | Privacy/Legal và người có thẩm quyền |
| Backup có sửa/xóa granular được không? | Backup Platform/Infrastructure |
| Nguy cơ với cá nhân nếu giữ trong backup? | Privacy + Security + Processing Owner |
| Hạn chế sử dụng, mã hóa, quyền và TTL nào cần? | SRE/Security/Operations |
| Restore có chặn dữ liệu hồi sinh không? | SRE, Engineering, QA |
| Bằng chứng phản hồi cá nhân sẽ nêu đến đâu? | Rights Owner + Privacy |

### 7.3. Không tự bịa “thời hạn luật cho backup”

Trong phạm vi GDPR, Điều 17 quy định quyền xóa **trong những điều kiện nhất định** và có những ngoại lệ được quy định; Điều 5(1)(e) yêu cầu giới hạn lưu. Không có một mệnh đề phổ quát rằng **mọi backup được giữ bao lâu tùy ý** hoặc **mọi yêu cầu xóa phải làm thay đổi mọi byte của immutable snapshot lập tức**.

### 7.4. Phương án kỹ thuật là một phần hồ sơ pháp lý

Nếu việc xóa tức thời không khả thi, tổ chức cần có **đánh giá cụ thể, quyết định được phê duyệt, kiểm soát có thể kiểm chứng và kế hoạch giảm rủi ro**. Khi khả năng hiện tại không đáp ứng nghĩa vụ áp dụng, phải thiết kế lại hoặc xử lý khoảng trống; không hợp thức hóa bằng một dòng chú thích.

## 8. “Lưu offline, không ai truy cập” vẫn cần quản trị

Backup ngoại tuyến hoặc ở kho lạnh có thể giảm bề mặt tấn công, nhưng dữ liệu vẫn có thể được **khôi phục, sao chép, giải mã hoặc mang đi**. Retention và trách nhiệm không biến mất.

### 8.1. Những kiểm soát cho bản sao ít truy cập

- Tách quyền backup/restore khỏi quyền dùng dữ liệu nghiệp vụ.
- Mã hóa thích hợp, quản lý khóa theo chức năng.
- Cấm dùng backup làm nguồn analytics hoặc test tùy tiện.
- Hạn đường restore và đích restore.
- Lưu inventory, chủ sở hữu, lịch hết hạn, snapshot ID.
- Theo dõi nơi lưu vật lý, region, vendor và subprocessor.
- Bảo đảm xóa/hủy khi hết thời hạn phù hợp.
- Review các trường hợp legal hold.
- Kiểm thử restore trong môi trường hạn chế.
- Ghi evidence về truy cập, xuất kho, tiêu hủy.

### 8.2. Air-gapped không tương đương không thể khôi phục

Air gap có thể tăng khả năng chống ransomware nhưng không có nghĩa không ai được đọc dữ liệu; khi cần phục hồi, hệ thống lại kết nối. **Restore gate phải làm việc được khi bản sao không có mạng tại thời điểm tạo**.

### 8.3. Dữ liệu trong phương tiện thất lạc

Băng từ, ổ lưu rời hoặc thiết bị backup bị mất không chỉ là sự cố “khả dụng”; nếu dữ liệu có thể bị truy cập/giải mã thì có thể là vấn đề an ninh và privacy. Cần quản lý custody, khóa và phản ứng sự cố.

## 9. Immutable backup, WORM và Object Lock

**Immutability/WORM** thường được dùng để ngăn thao tác sửa hoặc xóa trong một khoảng/khi điều kiện được cấu hình, hỗ trợ chống ransomware và bảo vệ chứng cứ. Nó cũng có thể khiến xử lý yêu cầu xóa ở từng bản sao **khó hơn**.

### 9.1. Những câu hỏi phải trả lời trước khi bật khóa

1. Bản sao giữ dữ liệu của ai, trong phạm vi nào?
2. Có cần immutable cho toàn bộ backup hay chỉ nhóm có rủi ro xác định?
3. Thời hạn/điều kiện khóa được quyết định theo mục đích nào?
4. Quy định/hợp đồng có cho phép cách xử lý này trong phạm vi không?
5. Có thể tách dữ liệu ít cần/nhạy cảm khỏi backup không?
6. Khi quyền xóa phát sinh, phương án nào vẫn đáp ứng được nghĩa vụ áp dụng?
7. Ai có quyền đặt hoặc kéo dài retention/hold?
8. Có cơ chế review tránh giữ vô hạn không?
9. Khi hết hạn, object/version/chunk được xử lý thế nào?
10. Restore từ bản immutable được kiểm tra theo quyết định xóa mới ra sao?

### 9.2. Governance mode và compliance mode không giống nhau

Một số dịch vụ object storage có các chế độ khóa và cách ghi đè/gỡ khác nhau. Không suy đoán quyền bypass, xóa hoặc thời hạn từ tên tính năng; phải kiểm tra **tài liệu phiên bản và cấu hình provider**, cùng sự cho phép pháp lý.

### 9.3. Không tăng thời hạn khóa từ dashboard tùy ý

Một thao tác gia hạn immutability có thể khiến bản sao không thể bị loại khi mục đích kết thúc. Yêu cầu **phê duyệt thay đổi retention, tác động quyền, evidence và phân quyền**; không để admin tự chọn “forever”.

### 9.4. Immutability không tự bảo vệ khỏi truy cập trái phép

Một bản backup có thể bất biến nhưng người có quyền vẫn có thể **đọc hoặc restore**. Cần IAM, mã hóa, giám sát, kiểm soát đích khôi phục và giới hạn việc tái sử dụng dữ liệu.

## 10. Archive: đừng biến dữ liệu ít dùng thành kho lưu mãi

Kho archive khác backup ở chỗ dữ liệu thường được **lựa chọn để giữ với mục đích xác định**, ví dụ hồ sơ cấp chứng chỉ, giao dịch, nội dung case hoặc chứng cứ.

### 10.1. Thiết kế archive theo record class

| Record class | Mục đích minh họa | Quy tắc cần định nghĩa |
| --- | --- | --- |
| **Certificate record** | Xác minh một chứng chỉ còn hiệu lực | Dữ liệu cần xác minh, thời hạn, cách hiển thị và quyền |
| **Transaction evidence** | Nghĩa vụ tài chính/giao dịch | Loại hồ sơ, căn cứ, mốc thời gian, ngoại lệ |
| **Support dispute** | Điều tra/tranh chấp hợp lệ | Case scope, legal hold, review, release |
| **Learning completion** | Nhu cầu học vụ hoặc hợp đồng | Mức định danh/độ chi tiết cần, thời gian |
| **Security incident evidence** | Phân tích sự cố và giải trình | Need-to-know, integrity, retention riêng |
| **Research dataset** | Nghiên cứu theo điều kiện được đánh giá | Anonymization/minimization, quyền, thời hạn/điều kiện |
| **Decommissioned service data** | Chuyển đổi hệ thống | Exit scope, lịch xóa, owner; không lưu vô hạn |

### 10.2. Không copy toàn bộ profile vào mọi archive

Nếu cần giữ chứng chỉ, có thể chỉ cần các trường chứng minh **chứng chỉ nào được cấp cho ai, khi nào và trạng thái xác minh**, tùy mục đích và nghĩa vụ. Không tự giữ **mật khẩu, device ID, lịch sử click và support notes** chỉ vì hồ sơ chứa khóa `learner_id`.

### 10.3. Archive có thể còn searchable và exportable

Một archive có API truy vấn hoặc search index là **đường sử dụng dữ liệu có thể nhận diện**, không phải “dữ liệu đã ngủ” được miễn authorization. Quyền theo tenant/record/field và mục đích phải được kiểm tra.

### 10.4. Kết thúc archive cần end action

Ví dụ khi hết nghĩa vụ lưu:

- Xác định tập record đã đến hạn.
- Kiểm tra legal hold hoặc căn cứ giữ còn hiệu lực.
- Thực hiện delete/anonymization/biện pháp đã duyệt.
- Xử lý metadata, search index, snapshots, exports.
- Đối soát những đích còn mở.
- Ghi kết quả tối thiểu, không tái sao chép nội dung.

## 11. Xóa theo đối tượng trong archive và bản sao dẫn xuất

Archive không nhất thiết là một file khổng lồ; có thể là tập objects/documents có metadata riêng. Khi thiết kế đúng, việc xóa theo subject/record class có thể dễ hơn sửa immutable full backup.

### 11.1. Object-level lifecycle

Mỗi object hoặc nhóm hồ sơ nên có:

- `object_ref` không chứa PII trực tiếp.
- `processing_activity_id` và `purpose_id`.
- Record class và mức nhạy cảm.
- `retention_trigger` / `expires_at` hoặc tiêu chí được phê duyệt.
- Legal hold reference nếu hợp lệ.
- Vùng lưu và replication policy.
- Quyền đọc/export.
- Chủ sở hữu và end action.
- Metadata về index/derivative.
- Bằng chứng khi xóa hoặc bảo lưu ngoại lệ.

### 11.2. Archive index là bản sao khác

Xóa object nhưng search metadata index còn `full_name`, email hoặc nội dung OCR thì thông tin cá nhân vẫn có thể truy vấn. Cần làm sạch **archive catalog, full-text index, thumbnails, previews, caches và reports** theo scope.

### 11.3. File duy trì chain of custody khi là chứng cứ

Khi giữ chứng cứ hợp lệ, việc thay đổi file hoặc xóa sai có thể ảnh hưởng khả năng chứng minh. Cần phân biệt **bảo lưu vì yêu cầu hợp lệ** với **lưu tất cả để tiện điều tra**, xác định thẩm quyền và kết thúc hold rõ.

## 12. Dữ liệu trong backup chain: full, incremental và PITR

Một chuỗi backup có quan hệ phụ thuộc. Xóa một file incremental hoặc snapshot nền có thể làm các điểm khôi phục khác **không còn sử dụng được**. Quy trình xóa cần tính cả khả năng phục hồi theo mục đích đã được duyệt.

### 12.1. Ví dụ chuỗi khôi phục

~~~text
B0: Full backup ngày A
D1: Incremental backup ngày B
D2: Incremental backup ngày C
L1: Transaction log ngày C -> D

Yêu cầu xóa L-24: ngày C+1
Khi restore về ngày B:
  B0 + D1 -> hồ sơ L-24 có thể còn
Khi replay log cũ:
  Dữ liệu từng tồn tại vẫn có thể được khôi phục
~~~

### 12.2. Không xóa chunk tùy ý

Với deduplicated backup, một chunk có thể được nhiều snapshot tham chiếu. Xóa chunk chỉ vì nó chứa một phần dữ liệu đã hết hạn có thể phá các backup còn có mục đích hợp lệ. Cần dùng **cơ chế lifecycle/garbage collection có semantics đáng tin cậy** hoặc thiết kế khác, không sửa thủ công chuỗi restore.

### 12.3. Rút ngắn lịch backup không tự xóa bản cũ

Đổi retention từ policy P1 sang P2 chỉ tác động các bản đã có nếu dịch vụ và quy trình hỗ trợ. Cần kiểm tra **snapshots tồn trước ngày đổi, retention lock, archival tier và copied snapshots**, không kết luận đã làm sạch chỉ vì cấu hình hiện tại đúng.

### 12.4. Đọc log và export cho backup

PITR/WAL, binlog, transaction archive cũng có thể chứa dữ liệu cũ, kể cả giá trị trước khi sửa. Chúng có retention và quyền riêng, cần có trong data map và restore runbook.

## 13. Thiết kế “deletion state” không phụ thuộc bản backup

Nếu một quyết định xóa xảy ra **sau** thời điểm snapshot, khi restore snapshot cần biết quyết định đó vẫn có hiệu lực. Có thể xây **deletion/rights ledger** hoặc nguồn trạng thái tương đương độc lập với snapshot được phục hồi.

### 13.1. Các trường cần có trong ledger

~~~json
{
  "decision_id": "PRIVACY-DECISION-EXAMPLE-771",
  "resource_scope_ref": "restricted-subject-ref-24",
  "tenant_ref": "school-a",
  "processing_activity_id": "learner_profile",
  "purpose_scope": ["account_service", "optional_analytics"],
  "decision": "DELETE_OR_RESTRICT_AS_APPROVED",
  "effective_revision": 45,
  "effective_at": "2026-11-30T03:00:00Z",
  "policy_version": "2026.11",
  "valid_exception_refs": [],
  "status": "APPROVED",
  "audit_evidence_ref": "restricted-approval-evidence"
}
~~~

Đây là dữ liệu giả để mô tả. Ledger **không cần giữ lại nguyên hồ sơ đã xóa**, và bản thân reference/ID cũng có thể là dữ liệu cá nhân nên phải được bảo vệ và có retention phù hợp.

### 13.2. Thuộc tính quan trọng

- **Nguồn có thẩm quyền:** sự kiện chỉ được phát sau khi có quyết định hợp lệ.
- **Tính mới hơn snapshot:** xác định một restore point không chứa các quyết định sau thời điểm chụp.
- **Monotonic revision hoặc sequence:** tránh sự kiện đến muộn ghi đè trạng thái mới.
- **Tính toàn vẹn:** quyền ghi hẹp, audit và kiểm soát sửa/rollback.
- **Độ sẵn sàng trong DR:** ledger không nằm độc quyền trong đúng snapshot cũ đang được restore.
- **Phạm vi:** tenant, subject, purpose, dataset và exceptions.
- **Dữ liệu tối thiểu:** không sao chép full profile/token; retention riêng.
- **Khả năng đối soát:** áp lại cho DB, index, cache và consumer.

### 13.3. Không để ledger giữ vô hạn theo mặc định

Nếu ledger có thể liên kết tới cá nhân, phải xác định **mục đích chống hồi sinh, cửa sổ restore/replay, nghĩa vụ chứng minh, thời hạn/tiêu chí và end action**. Thiết kế có thể dùng mã tham chiếu hạn chế và dữ liệu điều khiển, nhưng không tự gọi là vô danh.

## 14. Restore-to-quarantine: đừng đưa snapshot cũ vào production ngay

Một kiến trúc thận trọng khôi phục bản sao vào **môi trường cách ly**, kiểm tra trạng thái quyền/retention mới hơn và chỉ mở dịch vụ sau khi đối soát.

~~~mermaid
sequenceDiagram
    participant OPS as SRE / DR Owner
    participant BK as Backup Catalog
    participant Q as Isolated Restore Environment
    participant LED as Authoritative Rights / Deletion Ledger
    participant REC as Reconciliation Engine
    participant SEC as Security / Privacy Gate
    participant PROD as Production Services

    OPS->>BK: Chọn restore point và phiên bản policy
    BK-->>OPS: Snapshot ID + thời điểm + dependencies
    OPS->>Q: Restore với network/access bị giới hạn
    Q->>REC: Báo dataset, source revision, vị trí và trạng thái
    REC->>LED: Lấy quyết định xóa/hạn mới hơn restore point
    LED-->>REC: Scope + revisions + exceptions được phê duyệt
    REC->>Q: Replay delete/restrict/minimize theo policy
    REC->>Q: Kiểm tra dữ liệu còn hợp lệ và schema quyền hiện hành
    REC->>SEC: Evidence + failures + unknowns
    alt Tất cả release gates bắt buộc PASS
        SEC-->>OPS: Cho phép mở sau quyết định
        OPS->>PROD: Cutover có kiểm soát
    else Còn mismatch hoặc thiếu evidence
        SEC-->>OPS: BLOCK / REPAIR
        OPS->>Q: Tiếp tục khắc phục, không mở dữ liệu cũ
    end
~~~

### 14.1. Môi trường cách ly cần kiểm soát gì?

- Không nhận traffic từ người dùng.
- Không phát event tới vendor/analytics/email bình thường.
- IAM và network egress theo allowlist cần thiết.
- Không cấp mặc định cho dashboard, BI và support tools.
- Key/secret chỉ trong phạm vi được duyệt.
- Ghi audit kỹ thuật nhưng tránh full payload PII.
- Có lịch xóa dữ liệu restore tạm.
- Cho phép Privacy/Security review các tình huống có rủi ro cao.
- Có phương án giữ evidence khi cần điều tra nhưng với scope và quyền hẹp.

### 14.2. Vì sao chỉ replay SQL DELETE là chưa đủ?

Snapshot có thể chứa:

- Hồ sơ đã bị xóa sau mốc backup.
- Consent/choice hoặc quyền hạn chế xử lý đã đổi.
- Quan hệ tenant/class đã chuyển.
- Data schema hoặc purpose policy mới.
- Hàng đợi event cũ có thể upsert lại.
- Tài khoản vendor/API key đã bị thu hồi.
- Những bản export và index cũ được tái tạo.

Phải đối soát **trạng thái privacy hiện hành**, không chỉ một tập primary keys bị xóa.

### 14.3. DR khẩn cấp không nên bỏ qua release gate

Nếu cần phục hồi nhanh trong sự cố, nên có runbook và phương án kỹ thuật đã kiểm thử trước để vừa đáp ứng tính khả dụng vừa bảo vệ quyền. Không mặc định “khẩn cấp nên bỏ qua mọi quyết định xóa”; nếu thật sự phát sinh xung đột nghĩa vụ, cần escalation có thẩm quyền và bằng chứng.

## 15. State machine cho xóa backup/archive và phục hồi

Một task có thể có trạng thái:

~~~text
REQUESTED
  -> IDENTITY_SCOPE_AND_BASIS_REVIEWED
  -> APPROVED
  -> PRIMARY_APPLIED
  -> ACTIVE_COPIES_RECONCILED
  -> BACKUP_AND_ARCHIVE_INVENTORIED
  -> BACKUP_POLICY_AND_EXCEPTION_REVIEWED
  -> BACKUP_EXPIRY_OR_ALLOWED_ACTION_SCHEDULED
  -> RESTORE_GUARD_VERIFIED
  -> DESTINATIONS_RECONCILED
  -> CLOSED_WITH_VERIFIED_SCOPE

Nhánh:
  DENIED / OUT_OF_SCOPE
  LEGAL_HOLD_ACTIVE
  IMMUTABILITY_CONFLICT_NEEDS_REVIEW
  TECHNICAL_BLOCKER
  VENDOR_PENDING
  RESTORE_TEST_FAILED
  PARTIALLY_APPLIED
~~~

### 15.1. Những trạng thái dễ nhầm

| Trạng thái | Ý nghĩa đúng | Không có nghĩa |
| --- | --- | --- |
| `PRIMARY_DELETED` | Nguồn chính đã xử lý | Backup/archive đã hết |
| `BACKUP_CATALOG_UPDATED` | Catalog có thay đổi | Mọi chunk đã bị sanitize |
| `RESTORE_POINT_EXPIRED` | Restore point không còn hiệu lực theo chính sách | Tất cả bản sao ngoài hệ thống biến mất |
| `IMMUTABLE_UNTIL_DATE` | Có khóa tới mốc cấu hình | Giữ như vậy tự hợp pháp |
| `ARCHIVE_RECORD_DELETED` | Archive record được xử lý | Archive index/preview/snapshot cũng đã xóa |
| `CRYPTO_ERASURE_APPLIED` | Đã áp hủy khóa theo phạm vi | Không còn khóa/bản plaintext khác mà không kiểm chứng |
| `RESTORE_GUARD_TEST_PASSED` | Test chống hồi sinh đạt phạm vi thử | Mọi kịch bản DR tương lai đều chắc chắn |
| `VENDOR_ACCEPTED` | Vendor nhận/chấp nhận yêu cầu | Vendor đã xóa mọi bản copy |
| `VERIFIED_IN_SCOPE` | Bằng chứng đạt tiêu chí được xác định | Đã hủy mọi byte ở mọi nơi |
| `EXCEPTION_APPROVED` | Có quyết định giữ có điều kiện | Được phép dùng dữ liệu cho mọi mục đích |

### 15.2. Outcome per destination

Một đối tượng có thể đã xóa ở DB, vẫn nằm trong immutable snapshot trong cửa sổ được đánh giá, và còn archive record cần xử lý theo nghĩa vụ khác. Một status chung `DELETED` không truyền đạt chính xác điều đó. Cần lưu **trạng thái từng nguồn/bản sao/ngoại lệ**.

## 16. Pseudocode: kiểm soát dữ liệu khi restore

~~~text
function restoreWithPrivacyGate(restorePointId, requestedPurpose):
    requireAuthorizedDrOperator()
    restorePoint = backupCatalog.resolve(restorePointId)

    assertApprovedRestorePurpose(requestedPurpose)
    target = provisionIsolatedRestoreTarget(
        noPublicAccess = true,
        noAutomaticVendorEgress = true,
        strictIam = true
    )

    restoreBackupInto(target, restorePoint)

    latestPolicy = loadTrustedCurrentPolicy()
    decisions = loadAuthoritativeRightsDecisionsAfter(
        restorePoint.createdAt,
        datasets = target.datasets
    )

    if policyOrDecisionSourceUnavailable():
        return BLOCK_RESTORE_RELEASE

    for decision in decisions:
        applyScopedActionIdempotently(target, decision)

    reconcileSchemaPurposesAccessAndTenantScopes(target, latestPolicy)
    verifyNoStaleConsumersOrEventsCanRecreateDeletedData(target)

    results = runPrivacyReleaseTests(
        target,
        knownDeletedSubjects = restrictedTestReferences(),
        revokedConsentAndAccess = true,
        downstreamPaused = true
    )

    if not results.allMandatoryChecksPass:
        quarantineAndEscalate(target, results)
        return BLOCK_RESTORE_RELEASE

    recordMinimalEvidence(
        restorePointId, latestPolicy.version, results
    )
    return APPROVED_FOR_CONTROLLED_CUTOVER
~~~

Mã giả diễn tả **mục tiêu kiểm soát**, không thay thiết kế transaction, atomicity, idempotency, khôi phục đa dịch vụ hoặc kiểm chứng tính toàn vẹn ở hệ thống thực.

### 16.1. Điểm race condition quan trọng

Giữa lúc tải ledger và cutover, có thể phát sinh quyết định xóa mới. Cần thiết kế **watermark/cutover barrier**, đồng bộ sự kiện có thứ tự hoặc cơ chế tương đương để không mở bản phục hồi với state đã lỗi thời.

### 16.2. Event replay sau restore

Nếu queue cũ chứa `UPSERT revision 20` và quyết định xóa ở revision 21, consumer phải **không cho UPSERT cũ tái tạo hồ sơ**. Điều này có thể dùng source revision, tombstone/current policy từ nguồn có thẩm quyền và idempotent handlers.

### 16.3. Test phải xét cả bản sao downstream

Một DB đã reconcile nhưng worker bắt đầu lại và đẩy full hồ sơ cũ sang search/warehouse vẫn là thất bại. Cần giữ **outbound integrations bị chặn** cho tới khi điều kiện và dữ liệu đều được xác minh.

## 17. Tombstone, suppression list và chống hồi sinh không biến thành lưu vô hạn

Một bản ghi tối thiểu về dữ liệu đã xóa có thể cần cho việc chặn **re-import/reindex/restore**. Nhưng cơ chế chống hồi sinh cũng cần bảo vệ quyền riêng tư.

### 17.1. Hai vai trò khác nhau

- **Deletion ledger:** những quyết định xóa/hạn chế theo scope có thẩm quyền.
- **Tombstone/suppression marker:** tín hiệu kỹ thuật ngăn một ID hoặc version cũ được tái đưa vào hệ thống.

Có thể kết hợp hoặc tách theo kiến trúc. Tránh dùng danh sách email raw vô hạn làm “deletion ledger”.

### 17.2. Chọn dữ liệu tối thiểu

- ID tham chiếu trong phạm vi tenant/purpose.
- Revision có thẩm quyền.
- Action và thời gian hiệu lực.
- Policy/decision reference.
- Expiry/review phù hợp với cửa sổ restore/replay.
- Integrity/authorization của ledger.
- Không giữ nguyên profile, điểm, nội dung hỗ trợ hoặc tài liệu định danh.

### 17.3. Khó khăn với định danh thay đổi

Email có thể đổi; một học viên có thể có nhiều ID ở các vendor. Cần hệ thống mapping có quyền để truyền xóa đúng đối tượng. Hash email theo cách dễ đoán có thể bị khôi phục bằng thử đoán; không mặc định hash là ẩn danh.

### 17.4. Mốc lưu suppression phải tính toán

Nếu backup có thể restore từ quá khứ xa hơn retention của tombstone, dữ liệu có thể hồi sinh. **Vòng đời của quyết định chống hồi sinh phải được thiết kế cùng khả năng restore thực tế**, nhưng vẫn cần data minimization và tiêu chí xóa/tái thiết lập phù hợp.

## 18. Backup catalog, integrity và khả năng xác minh

Backup catalog thường ghi những restore points, snapshot IDs, datasets, dependency chains, storage location, tạo lúc nào, thời hạn và trạng thái. Nó giúp biết **những bản nào còn có thể khôi phục dữ liệu cá nhân cũ**.

### 18.1. Metadata inventory minh họa

~~~yaml
backup_record_id: BACKUP-EXAMPLE-204
protected_resource_ref: learning_database
processing_activities:
  - learner_account_service
  - course_progress
backup_type: incremental_chain
created_at: "2026-11-27T01:00:00Z"
source_revision_watermark: "trusted-revision-ref"
storage:
  location_ref: approved-backup-region
  provider_legal_entity_ref: approved-cloud-provider
  replica_locations_ref: reviewed-backup-copy-list
security:
  encryption_policy_ref: approved-backup-encryption
  key_management_ref: restricted-key-reference
  restore_access_policy_ref: dr-operator-jit-policy
retention:
  policy_ref: APPROVED_BACKUP_RETENTION_REQUIRED
  expires_at: APPROVED_EXPIRY_REQUIRED
  immutability_ref: CONDITIONAL_APPROVAL_IF_USED
  legal_hold_refs: []
restore:
  quarantine_required: true
  replay_privacy_decisions_required: true
  latest_restore_test_ref: PENDING_VERIFICATION
governance:
  accountable_owner: infrastructure_data_owner
  privacy_assessment_ref: REVIEW_REQUIRED
  evidence_ref: restricted-inventory-and-job-results
status: ACTIVE_UNDER_REVIEW
~~~

Các giá trị `REQUIRED`/`PENDING_VERIFICATION` không phải cấu hình thực. Mẫu **không ghi trực tiếp hồ sơ cá nhân vào catalog**.

### 18.2. Integrity và privacy cần đi cùng nhau

Checksum, signature, backup verification có thể giúp xác định bản sao khôi phục được và không bị sửa sai. Tuy nhiên, **backup toàn vẹn vẫn có thể chứa dữ liệu đã quá hạn hoặc thuộc yêu cầu xóa**. Đừng đồng nhất integrity PASS với privacy PASS.

### 18.3. Backup catalog cũng có retention

Catalog có thể chứa resource paths, tenant names hoặc mã liên kết cá nhân. Hạn trường/độ chi tiết, quyền đọc và thời hạn lưu metadata theo mục đích vận hành/giải trình.

## 19. Object storage versioning: xóa object chưa xóa mọi version

Một file chứng chỉ, export CSV hoặc attachment có thể được lưu trong object storage có **versioning, lifecycle, replication và object lock**. Mỗi tính năng có tác động riêng.

### 19.1. Những mốc thao tác

~~~text
PUT object v1: certificate_learner_24.pdf
PUT object v2: certificate_learner_24.pdf (updated)
DELETE current object name
    -> Có thể tạo delete marker, tùy cách versioning hoạt động
Noncurrent v1/v2:
    -> Có thể vẫn tồn tại và được đọc bằng quyền/version ID
Replication target:
    -> Có thể có policy/lifecycle riêng
Backup/archive tier:
    -> Có thể có bản sao khác nữa
~~~

Ví dụ chỉ mô tả **nguy cơ nhiều version**, không phải cú pháp một provider cụ thể.

### 19.2. Checklist cho một object

- Object có version nào còn tồn?
- Có delete marker và noncurrent versions không?
- Có lifecycle hết hạn cho từng loại version không?
- Replication có giữ bản ở bucket/vùng khác không?
- Object lock/legal hold nào đang ngăn xóa?
- Preview, thumbnail, CDN cache hoặc file export nào liên quan?
- Có quyền tải qua signed URL còn hiệu lực không?
- Người nhận đã tải bản copy chưa, giới hạn thu hồi là gì?
- Evidence xóa/hạn/ngoại lệ là gì?

### 19.3. Xóa object theo prefix cần đúng scope

Không nên xóa hàng loạt `tenant-A/*` chỉ vì một người rút yêu cầu nếu nhiều record khác còn mục đích hợp lệ. Cần metadata, quyền và cơ chế xóa theo resource/subject/purpose có kiểm soát.

## 20. Cryptographic erasure: lựa chọn mạnh nhưng không phải “phép màu”

Xóa hoặc vô hiệu khóa mã hóa có thể làm dữ liệu mã hóa không còn giải mã được trong những điều kiện kỹ thuật cụ thể. Cần đánh giá đúng **khóa bảo vệ bản sao nào, có ai giữ bản dự phòng/khóa khác không và bản plaintext nào còn tồn**.

### 20.1. Những điều kiện thường phải xem

| Điều kiện | Câu hỏi |
| --- | --- |
| Bao phủ mã hóa | Toàn bộ bản cần loại có thực sự được mã hóa từ trước? |
| Key granularity | Key cho một người, một object hay cả tập backup? |
| Bản sao khóa | Có bản recovery, escrow, KMS replica, wrapped key không? |
| Cache/plaintext | Có bản giải mã trong RAM, temp files, logs, snapshots khác không? |
| Quyền hủy | Ai được quyết định, có chống thao tác phá hoại không? |
| Kiểm chứng | Chứng cứ nào về key deletion và khả năng không phục hồi? |
| Recovery obligations | Hủy khóa có phá bản dữ liệu còn phải giữ không? |
| Vendor | Ai quản lý key, có thể tự giữ/giải mã bản sao khác không? |

### 20.2. Hủy shared key có thể là mất dữ liệu trái mục đích

Không xóa master key của toàn backup để đáp ứng một quyền xóa cá nhân khi hành động ấy cũng làm mất dữ liệu còn cần cho hàng nghìn người. Muốn crypto-erasure theo chủ thể, cần **kiến trúc phân cấp key/wrapping và phân vùng dữ liệu được thiết kế trước**, không áp đặt sau khi đã lưu.

### 20.3. Dẫn chiếu chuẩn hủy phương tiện phải đúng phạm vi

Hướng dẫn media sanitization của NIST có thể là tài liệu tham khảo cho phương pháp xác định mục tiêu hủy thông tin trên phương tiện phù hợp. Tuy nhiên, **cloud backup đa bản sao, khóa và legal obligations** còn cần đánh giá riêng; một chứng nhận hủy ổ đĩa không chứng minh vendor khác đã xóa object trong bucket.

## 21. Băng từ, thiết bị lưu và hủy phương tiện

Một số hệ thống sử dụng backup offline trên băng từ, ổ cứng tháo rời hoặc phương tiện vận chuyển đến kho lưu.

### 21.1. Yêu cầu inventory và chain of custody

- Mã phương tiện, phiên bản và nguồn dữ liệu.
- Chủ sở hữu, đơn vị giữ, vị trí lưu.
- Thời điểm tạo/đưa vào kho.
- Retention/hold và lịch kiểm tra.
- Mã hóa, cách quản lý khóa, người có quyền.
- Đường vận chuyển và bàn giao.
- Lịch hết hạn và phương pháp xử lý.
- Biên bản/đầu mối xác nhận hủy khi cần.
- Bản copy/clone của phương tiện nếu có.

### 21.2. Không dùng “đã tiêu hủy” khi chỉ chuyển kho

Chuyển băng từ sang kho ngoài, dán nhãn `expired` hoặc xóa tên khỏi inventory **không tự là tiêu hủy vật lý**. Cần xác nhận quá trình được áp dụng theo kỹ thuật, phương tiện và nghĩa vụ liên quan.

### 21.3. Tiêu hủy phương tiện và quyền riêng tư của các chủ thể

Phương tiện có thể chứa dữ liệu của nhiều người và nhiều record class. Hủy vật lý có thể phù hợp lúc toàn bộ dữ liệu hết kỳ; nếu không, cần có phương án giữ phục hồi hợp lệ hoặc migration an toàn trước khi tiêu hủy theo quyết định có thẩm quyền.

## 22. Nhà cung cấp backup, archive và nhà xử lý phụ

Dữ liệu có thể được sao lưu bởi cloud provider, managed backup service, offsite vault hoặc vendor hỗ trợ khôi phục. Mỗi mắt xích cần được xác định theo **vai trò pháp lý thực tế và xử lý cụ thể**, không mặc định “vendor = processor” cho mọi hoạt động.

### 22.1. Những điều cần đưa vào đánh giá/thỏa thuận

- Backup/archival datasets và nhóm dữ liệu cá nhân.
- Vị trí lưu, vùng xử lý và quyền hỗ trợ từ xa.
- Mục đích, thời hạn, retention lock và recovery policy.
- Mã hóa, KMS, key management và phân quyền restore.
- Replicas/cold tiers và những nhà xử lý phụ liên quan.
- Cơ chế request xóa/trả, khả năng xóa granular và limitations.
- Hỗ trợ DSAR, withdrawal và quy trình chống hồi sinh.
- Kết quả per destination và bằng chứng xác minh.
- Incident notification và phối hợp điều tra.
- Return/delete khi chấm dứt dịch vụ; xử lý backup còn lại.
- Quyền audit hoặc thông tin chứng minh phù hợp, không đòi raw data của người khác.
- Điều kiện khi vendor thay vị trí, sản phẩm hoặc subprocessor.

### 22.2. Thời hạn provider mặc định không thay quyết định của tổ chức

Một dịch vụ backup có default “giữ X ngày”; tổ chức phải đánh giá nó **phù hợp với mục đích, luật, hợp đồng và khả năng xóa/restore**. Không dùng cấu hình mặc định làm căn cứ pháp lý.

### 22.3. Trạng thái API từ vendor

`DELETE_ACCEPTED`, `DELETION_APPLIED`, `COPY_EXPIRED` và `VERIFIED` có thể là các trạng thái khác nhau. Một HTTP 202 hoặc email “acknowledged” chỉ chứng minh kênh tiếp nhận trong phạm vi ngữ nghĩa của nó.

## 23. Chuyển dữ liệu xuyên biên giới trong backup và archive

Backup/DR thường được đặt **ở vùng khác** để tăng khả năng phục hồi. Archive cũng có thể nằm ở object storage hoặc vendor tại quốc gia khác.

### 23.1. Cần ghi vị trí cho từng bản sao

| Thành phần | Vị trí cần kiểm tra |
| --- | --- |
| Primary DB | Region lưu và xử lý chính |
| Backup store | Vùng bucket/snapshot, có replication không |
| DR target | Region và pháp nhân thực hiện restore |
| Backup catalog/control plane | Metadata và công cụ quản trị |
| Vendor support | Phạm vi truy cập từ xa và bên nhận |
| Archive system | Storage, search/index, compute xử lý |
| Tape/offsite vault | Kho vật lý và tổ chức giữ |
| Temporary restore environment | Compute, logs, các bản copy tạm |

### 23.2. Không suy rằng chọn một region đã khóa mọi luồng

Managed backup service có thể có **metadata, telemetry, support và subprocessors** ngoài storage region. Cần đọc tài liệu dịch vụ, hợp đồng và kiểm chứng config; không kết luận chỉ bằng tên datacenter.

### 23.3. Nghĩa vụ pháp lý về transfer cần xem riêng

Dữ liệu sao lưu ở nước ngoài có thể phát sinh yêu cầu theo luật chuyển dữ liệu áp dụng; việc backup được mã hóa không tự loại mọi nghĩa vụ. Trong phạm vi GDPR có thể cần đánh giá Chương V; với dữ liệu liên quan Việt Nam, phải đối chiếu quy định đang có hiệu lực và bối cảnh cụ thể.

## 24. Legal hold: giữ vì lý do hợp lệ nhưng phải có phạm vi

Khi có tranh chấp, yêu cầu pháp lý hoặc nghĩa vụ bảo lưu được đánh giá hợp lệ, một số dữ liệu có thể cần giữ lâu hơn retention thông thường. Tuy nhiên **không phải mọi hồ sơ và mọi bản sao** đều phải bị khóa vô hạn.

### 24.1. Những thuộc tính tối thiểu của hold

~~~yaml
hold_id: HOLD-EXAMPLE-015
case_ref: restricted-approved-case
authorized_owner_ref: legal-hold-authority
reason_category: SPECIFIC_BASIS_REQUIRES_APPROVAL
subject_scope_refs:
  - restricted-subject-ref
dataset_scope:
  - transaction_evidence
  - specific_support_case_attachment
storage_targets:
  - restricted_archive
  - backup_copies_requiring_review
allowed_purposes:
  - defined_case_preservation
prohibited_uses:
  - marketing
  - unrelated_analytics
state: ACTIVE_PENDING_PERIODIC_REVIEW
review_trigger_ref: APPROVED_EVENT_OR_INTERVAL
release_conditions_ref: APPROVED_LEGAL_DECISION_REQUIRED
evidence_ref: restricted-hold-record
~~~

Ví dụ không phải hồ sơ phê duyệt thật. Một hold cần **thẩm quyền, căn cứ, phạm vi, ngày/điều kiện review, bảo vệ dữ liệu và quy trình gỡ**.

### 24.2. WORM cho legal hold không phải luôn thích hợp

Một hold liên quan hai tài liệu không tự cho phép đặt toàn bộ backup của hàng triệu học viên vào trạng thái không thể xóa vô hạn. Cần **phân vùng dữ liệu/bản sao và giới hạn giữ theo đối tượng/mục đích** khi khả thi.

### 24.3. Khi hold kết thúc

Hệ thống phải **đánh giá lại retention bình thường**, thay đổi quyền và end action. Không giữ `hold=true` mãi vì không có automation nhắc người duyệt.

## 25. Delete/return khi chấm dứt hợp đồng và di chuyển archive

Khi LearningHub đổi cloud backup vendor hoặc hệ thống lưu trữ hồ sơ, dữ liệu có thể đồng thời ở **hệ cũ và hệ mới**.

### 25.1. Exit plan cần bao phủ

1. Những dataset và restore points liên quan.
2. Thời điểm ngừng tạo backup mới ở vendor cũ.
3. Quyền xuất, import và đối chiếu package.
4. Encryption, key transfer hoặc key retirement.
5. Retention/hold hợp lệ có cần giữ một số bản không.
6. Xóa/trả các bản sao và subprocessors theo điều kiện.
7. Temporary migration copies, logs và reports.
8. Quyền IAM/API keys và thiết bị sau cutover.
9. Khả năng restore tại vendor mới và gate privacy.
10. Evidence về bản cũ còn giữ hoặc đã xử lý; owner của các ngoại lệ.

### 25.2. “Đã chuyển đủ dữ liệu” khác “đã xóa khỏi bên cũ”

Một migration thành công không chứng minh vendor cũ đã xóa snapshot hoặc storage lạnh. Cần **yêu cầu end action riêng và đối soát**.

### 25.3. Không xóa sớm bản cần phục hồi trước cutover

Nếu chưa xác nhận hạ tầng mới đáp ứng yêu cầu phục hồi, xóa mọi backup cũ có thể gây mất dữ liệu với người dùng còn hoạt động. Thiết kế cần cân bằng mục đích phục hồi và storage limitation **theo quyết định có căn cứ**, tránh giữ vô thời hạn “để dự phòng”.

## 26. Bằng chứng xóa và audit: đo đúng điều đã xảy ra

Một báo cáo `backup deletion complete` không hữu ích nếu không nêu **bản nào, nguồn nào, phương pháp nào và những ngoại lệ nào**.

### 26.1. Mẫu record kết quả

~~~json
{
  "deletion_case_id": "PRIVACY-CASE-EXAMPLE-305",
  "tenant_ref": "school-a",
  "subject_scope_ref": "restricted-ref-24",
  "policy_version": "2026.11",
  "decision_ref": "approved-rights-decision",
  "targets": [
    {
      "target": "primary_profile_db",
      "state": "APPLIED",
      "verified_at": "2026-11-30T03:30:00Z"
    },
    {
      "target": "certificate_archive",
      "state": "APPROVED_EXCEPTION_WITH_RESTRICTED_ACCESS",
      "review_ref": "restricted-retention-decision"
    },
    {
      "target": "immutable_dr_snapshot",
      "state": "LIFECYCLE_AND_RESTORE_GUARD_IN_FORCE",
      "verification_ref": "dr-test-evidence"
    },
    {
      "target": "backup_subprocessor",
      "state": "PENDING_VENDOR_EVIDENCE"
    }
  ],
  "overall_status": "PARTIAL_WITH_OPEN_TARGETS",
  "full_personal_payload_logged": false
}
~~~

Dữ liệu giả. `LIFECYCLE_AND_RESTORE_GUARD_IN_FORCE` **không tự có nghĩa đã xóa bản snapshot** hoặc rằng cách giữ đó hợp pháp; cần evidence của đánh giá/điều kiện và hết hạn thực tế.

### 26.2. Các bằng chứng có ích

- Quyết định quyền và phạm vi xóa đã được phê duyệt.
- Data map và danh sách các restore points/archives.
- Backup lifecycle config version và thời điểm.
- Object/version deletion events.
- Vendor confirmations có nêu phạm vi.
- Key destruction evidence khi dùng crypto-erasure.
- Restore-to-quarantine test kết hợp newer decisions.
- Lịch và kết quả legal hold review.
- Job cleanup của temporary restore disks.
- Snapshot/copy expiration và đối soát catalog.
- Incident findings và remediation khi có sai lệch.

### 26.3. Không log full hồ sơ để chứng minh đã xóa

Audit log không nên chứa lại tên, email, điểm, file chứng chỉ hoặc backup manifest thô có dữ liệu cá nhân khi có thể dùng reference. Audit cũng cần **quyền, retention và owner**.

## 27. Metrics và SLO nội bộ: không thay thời hạn pháp lý

Các chỉ số giúp phát hiện rủi ro nhưng không tự kết luận tuân thủ.

| Metric | Theo dõi | Không tự chứng minh |
| --- | --- | --- |
| Số snapshot quá retention được duyệt | Backlog vòng đời backup | Từng subject được xử lý theo quyền |
| Restore points không có owner | Governance gap | Mọi bản khác đã có chính sách |
| Immutable backup gần hết hạn | Nhu cầu cleanup/renewal | Được phép gia hạn |
| Tỷ lệ restore drill kiểm tra deletion ledger | Độ phủ chống hồi sinh | Mọi kịch bản DR đã an toàn |
| Thời gian từ yêu cầu xóa đến per-target outcome | Độ trễ workflow | Một SLA luật chung cho mọi case |
| Số vendor targets Pending | Đối soát bên xử lý | Accepted đã là Applied |
| Số archive records quá hạn | Backlog xóa/ẩn danh archive | Toàn bộ legal hold hợp lệ |
| Tỷ lệ crypto-erasure evidence được xác nhận | Mức kiểm chứng phương pháp hủy khóa | Không còn plaintext/copy khác |
| Số lần re-import dữ liệu đã xóa | Khả năng chống hồi sinh | Toàn bộ sources đã được rà |
| Số restore temporary volumes không được cleanup | Vùng dữ liệu tạm ngoài kiểm soát | Có quyền giữ các volumes này |

### 27.1. Một lỗi nhỏ có thể ảnh hưởng lớn

Một snapshot còn chứa dữ liệu nhạy cảm của nhóm dễ bị tổn thương và được restore ngoài quyền có thể nghiêm trọng hơn hàng nghìn bản copy vô hại bị trễ xóa ngắn. Ưu tiên theo **rủi ro tới cá nhân và nghĩa vụ**, không chỉ tổng số bản đã xử lý.

### 27.2. SLO phải có đường escalation

Nếu restore guard thất bại hoặc vendor không xác nhận lifecycle, quy trình phải có **owner, trạng thái chặn, bước khắc phục và quyết định tiếp tục**, không chỉ gửi alert hàng ngày không ai xử lý.

## 28. RACI cho backup deletion và archive disposal

| Đầu ra | A minh họa | R minh họa | C/I |
| --- | --- | --- | --- |
| Xác định mục đích/retention của dataset | Processing/Data Owner | Data Governance | Privacy, Legal |
| Đánh giá quyền xóa và ngoại lệ | Privacy Rights Owner | Rights Team | Legal, Service Owner |
| Thiết kế backup/DR policy | Infrastructure Owner | SRE/Backup Platform | Security, Privacy |
| Xóa dữ liệu active/restore state | Service Owner | Engineering + Data Platform | Rights Team |
| Xóa/hạn chế archive records | Archive/Records Owner | Archive Operations | Legal, Privacy |
| Quản lý immutable/WORM hoặc legal hold | Authorized Governance Owner | Legal + Backup Admin | Privacy, Security |
| Thiết kế deletion ledger và restore barrier | Engineering/Platform Owner | SRE + Engineering | Privacy, Security |
| Chạy DR test có privacy gate | DR Owner | SRE + QA | Security, Privacy |
| Theo dõi vendor/subprocessors | Vendor Relationship Owner | Vendor Operations | Legal, Privacy |
| Key management và media sanitization | Security/Infrastructure Owner | KMS/Operations Team | Privacy, Legal |
| Audit/outcome reconciliation | Control Owner | QA + Data + Operations | Rights Team |
| Xử lý sự cố hồi sinh dữ liệu | Incident Owner | Security + Privacy + Engineering | Legal |

Đây là **bảng điều phối công việc**, không tự chuyển các nghĩa vụ pháp lý của pháp nhân cho một chức danh nội bộ.

### 28.1. Quyền RESTORE phải tách khỏi quyền xem dữ liệu

Người được thực hiện DR không tự cần quyền đọc mọi hồ sơ. Có thể thiết kế restore vào môi trường hạn, quy trình hai người cho case nhạy cảm và audit/approval tương xứng.

### 28.2. Chỉ người có thẩm quyền mới phê duyệt ngoại lệ

SRE biết backup không hỗ trợ xóa granular, nhưng không tự quyết định đây là ngoại lệ hợp pháp đối với quyền dữ liệu. Legal/Privacy phải xem luật, phạm vi và biện pháp, phối hợp cùng kỹ thuật để lựa chọn cách đáp ứng.

## 29. Ma trận kiểm thử kỹ thuật và governance

| Test case | Kết quả mong đợi |
| --- | --- |
| Delete ở primary DB | Chỉ kết luận primary đã xử lý, không tự claim mọi backup |
| Snapshot chụp trước khi delete | Bản cũ được kiểm kê, policy/restore guard rõ |
| Incremental chain phụ thuộc full base | Không xóa chunk làm hỏng restore points còn hợp lệ |
| Backup retention thay đổi | Các bản cũ được rà riêng, không chỉ cấu hình mới |
| Object versioning bật | Check noncurrent versions và delete markers |
| Replicated object ở region phụ | Xác minh lifecycle và quyền bản replica |
| WORM lock đến ngày X | Có thẩm quyền, phạm vi và review quyết định trước khi khóa |
| Legal hold do nhân viên không có quyền tạo | Từ chối; không giữ dữ liệu vô hạn |
| Legal hold được release | Đánh giá lại retention và end action |
| Archive xóa một subject | Archive metadata/index/preview được đối soát |
| Archive có hồ sơ còn nghĩa vụ giữ | Chỉ giữ scope cần, hạn truy cập và review |
| Restore snapshot cũ | Hệ thống vào quarantine, không mở ngay cho người dùng |
| Deletion ledger unavailable khi restore | Chặn release hoặc áp phương án đã duyệt đảm bảo tương đương |
| Replay UPSERT cũ sau DELETE mới | Không hồi sinh hồ sơ trong DB/search |
| Quyết định quyền đến giữa restore và cutover | Có watermark/barrier để áp trạng thái mới |
| Worker sau restore tự gửi event vendor | Outbound bị khóa tới khi privacy gate PASS |
| Backup catalog bị lệch với actual objects | Có reconciliation và xử lý sai lệch |
| Hủy khóa backup chung để xóa một người | Ngăn thao tác phá dữ liệu còn cần |
| Crypto erase per-object | Xác minh encryption coverage/key copies/plaintext |
| Tệp tạm khi restore bị bỏ quên | Cleanup và quyền/TTL được kiểm chứng |
| Recovery từ băng từ offline | Chain of custody và gate privacy vẫn hoạt động |
| Vendor trả HTTP 202 | Không ghi deletion verified |
| Subprocessor giữ bản sao ngoài registry | Incident/gap review, không tự claim complete |
| Storage region mới khi bật DR | Data map và đánh giá transfer khi áp dụng |
| Test rollback ứng dụng bằng snapshot cũ | Không khôi phục trạng thái quyền/consent cũ ngoài quyết định hiện hành |
| Audit log deletion chứa full PII | Phát hiện và loại dữ liệu thừa theo chính sách |
| Archive phục vụ search cho role thường | Enforce row/field/purpose hoặc hạn truy cập |
| Cleanup toàn bộ snapshot theo yêu cầu một người | Phòng xóa nhầm dữ liệu còn mục đích hợp lệ |
| Hết hạn signed URL của file archive | Không coi object đã bị xóa |
| Vendor exit thành công | Xác minh bản cũ, subprocessors, keys và ngoại lệ |
| Disaster recovery test PASS availability | Vẫn cần privacy/rights release gate |
| Legacy backup ngoài inventory | Finding, owner và xử lý trước khi kết luận coverage |
| DSAR được phản hồi | Nội dung phản hồi chỉ khẳng định phạm vi evidence có căn cứ |

### 29.1. Điều kiện PASS của một test

Cần lưu: dataset/tenant, restore point, policy version, luật/decision reference khi liên quan, tool/version, môi trường, thời điểm, thao tác, expected/actual, kết quả per destination, owner và giới hạn test. Không dùng dữ liệu cá nhân thật chỉ để kiểm thử nếu có thể dùng dữ liệu giả và các decision references được kiểm soát.

### 29.2. Test âm tính quan trọng hơn một lần restore thành công

Kiểm tra trường hợp **ledger lỗi, event đến trễ, policy mâu thuẫn, bản copy chưa biết, legal hold thiếu thẩm quyền hoặc người restore muốn bỏ qua gate**. Những lỗi này không lộ ra khi chỉ thử khôi phục rồi đăng nhập thành công.

## 30. Tình huống tổng hợp LearningHub: xóa, giữ chứng cứ và DR

### 30.1. Kiến trúc giả định

LearningHub có hai khách hàng `School-A` và `School-B`, hệ thống:

- `learner_profile` và `course_progress`.
- Search index, cache và warehouse.
- Managed database với full/incremental/PITR backups.
- Object storage có versioning cho chứng chỉ.
- Archive hồ sơ giao dịch, một số support cases.
- Vendor analytics và offsite backup provider.
- DR site ở region thứ hai.
- Privacy Rights Workflow và deletion ledger được thiết kế riêng.

### 30.2. Yêu cầu từ học viên L-24

L-24 yêu cầu xóa dữ liệu thuộc quyền phù hợp và đóng tài khoản. Rights Team xác minh và rà:

- Profile, tiến độ, event không còn căn cứ giữ.
- Bản chứng chỉ có thể có mục đích/nghĩa vụ khác cần đánh giá riêng.
- Hồ sơ giao dịch có thể chịu nghĩa vụ lưu cụ thể theo luật áp dụng.
- Một ticket đang là đối tượng tranh chấp có thể có hold hẹp được phê duyệt.
- Event analytics và derived records ở vendor cần chỉ dẫn và đối soát.
- Backup cũ có thể chứa dữ liệu đã được xóa ở nguồn.

**Không được kết luận mọi loại dữ liệu phải xóa đồng loạt hoặc được giữ đồng loạt.**

### 30.3. Bước 1 — Lập scope per dataset

| Dataset/bản sao | Quyết định minh họa | Kiểm soát cần thiết |
| --- | --- | --- |
| Profile active | Xóa/hạn theo quyết định | DB, replica, cache và index |
| Raw lesson events | Xóa khi hết mục đích/đủ điều kiện | Warehouse, broker, vendor |
| Certificate document | Đánh giá mục đích lưu/xác minh | Archive rights, file versions, link |
| Transaction records | Có thể giữ phần cần theo luật riêng | Hạn trường và quyền, review expiry |
| Dispute attachment | Hold hẹp nếu được duyệt | Restricted archive, case reference |
| Database backups | Quản lý theo policy và phân tích nghĩa vụ | Snapshot inventory, expiry, restore gate |
| Backup logs/PITR | Thuộc đường restore | Lifecycle riêng, guard chống hồi sinh |
| Vendor/offsite copy | Theo hợp đồng/instruction | Evidence và region/subprocessor review |

### 30.4. Bước 2 — Thực thi và xác minh active data

Engineering xóa theo decision scope tại nguồn có thẩm quyền, cập nhật quyền, dừng các mục đích không còn điều kiện, gửi event sang index/warehouse/vendor và đối soát. Phản hồi **`PRIMARY_APPLIED`** chỉ sau khi primary đạt, không trả `ALL_COPIES_DELETED`.

### 30.5. Bước 3 — Quản trị backup

SRE kiểm kê snapshot hiện tồn:

- `BK-A`: trước quyết định xóa.
- `BK-B`: sau quyết định xóa, nhưng có thể chứa logs hoặc dữ liệu khác.
- `BK-C`: offsite/immutable theo chính sách đã được đánh giá.

Đối với từng bản, cần:

1. Nêu dữ liệu/purpose và nguồn.
2. Xác định thời hạn/ngoại lệ hợp lệ.
3. Khả năng xóa granular hoặc cần xử lý qua lifecycle.
4. Mã hóa/quyền và hạn việc sử dụng.
5. Đường phục hồi cho phép.
6. Restore guard phiên bản hiện hành.
7. Evidence thời điểm hết hạn hoặc end action.
8. Người chịu trách nhiệm và follow-up.

Nếu một snapshot không thể được xóa theo nghĩa vụ áp dụng, mở **legal/privacy/engineering remediation**, không chỉ đánh dấu “technical limitation – done”.

### 30.6. Bước 4 — DR test trước khi cho phép release

SRE thử khôi phục `BK-A` vào quarantine. L-24 xuất hiện trong bản DB được restore, điều **có thể xảy ra ở snapshot lịch sử**. Nhưng:

- Outbound tích hợp bị chặn.
- Latest deletion ledger được tải từ nguồn tin cậy.
- Delete/restriction decision của L-24 được replay.
- Các mối quan hệ lớp và quyền cũ được đối soát.
- Search/index/queue được xử lý theo trạng thái hiện hành.
- Test xác minh L-24 không thể được phục vụ theo phạm vi đã quyết định.
- Chỉ khi gate PASS mới cho phép cutover có kiểm soát.

Điểm thành công không phải “snapshot không hề chứa L-24”, mà là **phương án xử lý backup đã được đánh giá đáp ứng nghĩa vụ và bản restore không làm sống lại dữ liệu trái quyết định**.

### 30.7. Bước 5 — Sự cố giả định

Trong một diễn tập, bản snapshot được restore và job data warehouse tự chạy trước khi privacy gate hoàn thành. Một số sự kiện cũ của L-24 được nhập lại vào kho phân tích.

Cần:

1. Chặn luồng tái nạp và giới hạn quyền trên warehouse.
2. Xác định dữ liệu, số đối tượng, nơi đã đi tới và thời gian.
3. Phân loại sự cố privacy/security và nghĩa vụ áp dụng.
4. Xóa/hạn lại theo decision, đối soát các consumer mới.
5. Đưa warehouse/ETL vào danh sách **downstream paused until gate PASS**.
6. Sửa runbook và policy-as-code.
7. Test replay, concurrency, failure và staging/DR.
8. Ghi evidence, chủ sở hữu và nguyên nhân gốc.
9. Kiểm tra những restore/migration tương tự.
10. Không đóng hồ sơ khi còn vendor hoặc đích chưa xác minh.

### 30.8. Bước 6 — Phản hồi trung thực

Một báo cáo nội bộ phù hợp có thể nói:

> “Hồ sơ thuộc phạm vi quyết định đã được xử lý tại các datastore vận hành đã kiểm chứng. Một số bản backup lịch sử được quản trị theo retention và đánh giá ngoại lệ tương ứng, với quyền truy cập hạn chế và restore gate đã kiểm thử. Danh sách bản sao, trạng thái vendor và các phần chưa có bằng chứng hoàn tất được theo dõi riêng.”

Đây là **cấu trúc minh họa**, không phải câu trả lời pháp lý mẫu cho mọi DSAR. Nếu việc giữ bản backup không phù hợp nghĩa vụ áp dụng, không được dùng câu chữ này để che khoảng trống.

## 31. Bài tập thực hành

### Bài tập A — Sự khác nhau giữa delete và expiry

Một quản trị viên nói: “Tôi đã xóa object ở bucket, nên mọi bản copy của chứng chỉ biến mất”. Bucket có versioning, replication và Object Lock.

Hãy xác định:

1. Delete marker có ý nghĩa gì trong cấu hình thực?
2. Những version cũ có còn được đọc bằng quyền khác không?
3. Replication và backup của bucket đang ở đâu?
4. Object Lock có cho phép xóa trước mốc không?
5. File đã tải qua URL hoặc email thì sao?
6. Những bằng chứng nào cần thu?
7. Phát biểu chính xác về trạng thái xóa là gì?

### Bài tập B — Thiết kế restore gate

Hệ thống có snapshot lúc 01:00 và yêu cầu xóa hợp lệ được áp lúc 10:00. Đến 15:00 xảy ra DR, phải khôi phục snapshot 01:00.

Thiết kế:

- Nơi đặt deletion ledger độc lập.
- Cách xác định quyết định sau mốc snapshot.
- Quarantine access/network policy.
- Idempotent replay/ordering.
- Barrier chống quyết định mới phát sinh trước cutover.
- Cách chặn queue/event cũ.
- Các test để bảo đảm hồ sơ đã xóa không phục vụ trở lại.
- Bằng chứng và điều kiện cấp phép release.
- Điều cần làm nếu ledger không thể truy cập.

### Bài tập C — Đánh giá một ngoại lệ backup

Vendor nói: “Mọi backup đều immutable nên chúng tôi được giữ tùy ý, không cần xử lý yêu cầu xóa cá nhân”. Phân tích:

- Tại sao giới hạn kỹ thuật không tự thành ngoại lệ pháp lý?
- Mục đích và thời hạn backup được xác định thế nào?
- Có thể phân vùng/giảm dữ liệu hoặc đổi kỹ thuật không?
- Quyền, encryption và restore safeguards cần gì?
- Backups ở subprocessor/region nào?
- Khi nào phải escalate thay vì đóng ticket?
- Bằng chứng nào chứng minh bản backup đã hết hạn hoặc được xử lý theo decision?

### Bài tập D — Đọc báo cáo per-target

~~~json
{
  "primary_db": "APPLIED",
  "active_search": "APPLIED",
  "archive_record": "LEGAL_REVIEW_PENDING",
  "offsite_backup": "IMMUTABLE_UNTIL_APPROVED_DATE",
  "backup_vendor": "ACCEPTED",
  "restore_guard": "NOT_TESTED",
  "overall": "PARTIAL"
}
~~~

Hãy trả lời:

1. Có được nói “đã xóa mọi nơi” không?
2. Những trạng thái nào chưa phải bằng chứng hoàn tất?
3. Ai phải review archive và immutability?
4. Có thể mở lại production từ snapshot trước decision không?
5. Những bằng chứng nào cần bổ sung trước khi đóng task?
6. Cách phản hồi người yêu cầu quyền nên phản ánh những điều chưa thể xác minh ra sao?

### Bài tập E — Lựa chọn phương án hủy

Một hệ thống có backup được mã hóa bằng **một shared key duy nhất** cho toàn bộ tenant. Một người yêu cầu xóa hồ sơ. Đội vận hành muốn xóa shared key.

Phân tích: tác động tới bản backup của người khác, yêu cầu phục hồi, liệu còn plaintext/khóa dự phòng không, khả năng thiết kế granular keys trong tương lai, các phương án giảm rủi ro và quyết định có thẩm quyền.

## 32. Checklist triển khai xóa trong backup và archive

### Phạm vi và nghĩa vụ

- [ ] Phân biệt backup, active replica, archive, export và snapshot trong data map.
- [ ] Mỗi bản sao có mục đích, data category, owner, retention/tiêu chí và nơi lưu.
- [ ] Có quyết định quyền xóa/retention rõ theo dataset, subject và purpose.
- [ ] Đã đánh giá pháp luật, hợp đồng và ngoại lệ cần giữ trước khi quyết định.
- [ ] Không tự áp một thời hạn luật cố định hoặc ngoại lệ backup mặc định.
- [ ] Có đánh giá khi giới hạn kỹ thuật ngăn đáp ứng nghĩa vụ.

### Backup và hủy bản sao

- [ ] Full/incremental/differential chains và PITR logs được kiểm kê.
- [ ] Có danh sách snapshots, replicas, regions, catalogs, versions và subprocessor.
- [ ] Retention áp cho bản cũ và các thế hệ restore points theo điều kiện thực tế.
- [ ] Object versioning, noncurrent versions, replication và delete markers được rà.
- [ ] Immutable/WORM/Object Lock có thẩm quyền, phạm vi và hạn review.
- [ ] Cryptographic erasure chỉ được kết luận khi coverage/key/plaintext copies được kiểm chứng.
- [ ] Media sanitization/tape disposal có chain of custody và chứng cứ thích hợp.
- [ ] Không xóa tùy tiện chunks/backup base làm hỏng dữ liệu còn phải phục hồi.

### Archive và bản sao dẫn xuất

- [ ] Archive có record class, mục đích, trường tối thiểu và thời hạn riêng.
- [ ] Quyền tra cứu/export archive theo tenant, case, record và field đã được kiểm tra.
- [ ] Khi xóa archive object, metadata/index/preview/cache có task tương ứng.
- [ ] Legal hold hẹp, có case, thẩm quyền, review và release.
- [ ] Dữ liệu archive không tự dùng lại cho mục đích mới ngoài điều kiện áp dụng.

### Restore và chống hồi sinh

- [ ] Restore từ snapshot cũ diễn ra trong vùng cách ly với quyền và network hẹp.
- [ ] Quyết định quyền/xóa mới hơn snapshot được lưu tin cậy và có thể replay.
- [ ] Có source revision, idempotency và kiểm tra event đến muộn.
- [ ] Có barrier/watermark khi chuyển restored environment về production.
- [ ] Trước khi gate PASS, outbound integrations và consumer không được tự phát dữ liệu cũ.
- [ ] Test restore xác minh deletion, withdrawal, access và tenant state hiện hành.
- [ ] Temporary restored copies có TTL, owner và cleanup evidence.
- [ ] Thiếu ledger/policy hoặc test FAIL thì không tự công bố hệ thống an toàn.

### Vendor, bằng chứng và vận hành

- [ ] DPA/instructions bao phủ backup/archive, location, subprocessors và exit.
- [ ] Vendor `ACCEPTED` không bị nhầm với `APPLIED/VERIFIED`.
- [ ] Audit ghi per-target outcome, decision, version, timestamp và exceptions.
- [ ] Audit không tạo bản sao full hồ sơ cá nhân đã được xử lý.
- [ ] Có monitor snapshot quá hạn, hold quá hạn review và vendor pending.
- [ ] Có runbook sự cố khi restore làm sống lại dữ liệu cũ.
- [ ] Có ownership, RACI, test định kỳ và review khi đổi vendor, policy hoặc DR.
- [ ] Phản hồi cho cá nhân và báo cáo nội bộ chỉ nêu **phạm vi đã được chứng minh**.

## Tài liệu tham khảo định hướng

- **GDPR — Regulation (EU) 2016/679:** [Văn bản chính thức EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), nhất là Điều 5(1)(e) về giới hạn lưu, Điều 5(2) về trách nhiệm giải trình, Điều 17 về xóa trong điều kiện áp dụng, Điều 25 về bảo vệ dữ liệu theo thiết kế, Điều 28 về bên xử lý, Điều 32 về an ninh và Điều 89 cho một số trường hợp giữ dữ liệu theo điều kiện đặc thù.
- **European Data Protection Board (EDPB):** [Trang hướng dẫn chính thức](https://www.edpb.europa.eu/) về nguyên tắc bảo vệ dữ liệu, quyền của cá nhân, quan hệ controller–processor và quản trị dữ liệu theo GDPR. Luôn đối chiếu tài liệu mới nhất khi áp dụng.
- **NIST SP 800-88 — Media Sanitization:** [Ấn phẩm NIST về media sanitization](https://csrc.nist.gov/pubs/sp/800/88/r1/final), dùng như điểm xuất phát để nghiên cứu phương pháp hủy dữ liệu/phương tiện và kiểm chứng; cần kiểm tra **phiên bản hướng dẫn còn hiện hành** và giới hạn áp dụng với cloud, snapshot và crypto-erasure.
- **NIST Privacy Framework:** [Tài liệu NIST](https://www.nist.gov/privacy-framework), tham khảo quản trị vòng đời dữ liệu, quan hệ bên nhận, kiểm soát và đánh giá rủi ro privacy.
- **Cloud/backup vendor docs:** Tài liệu dịch vụ và phiên bản thực về snapshot retention, object versioning/locking, replicas, backup chain, key management, expiration và restore semantics. Một tài liệu sản phẩm khác không thay được bằng chứng cấu hình hệ thống đang dùng.
- **ISO/IEC 27001 và ISO/IEC 27701:** Các tài liệu tham khảo về bảo mật, dữ liệu, retention, phương tiện lưu và trách nhiệm; cần xác minh phiên bản, phạm vi áp dụng thực tế.
- **Việt Nam:** Đối chiếu Luật Bảo vệ dữ liệu cá nhân số **91/2025/QH15**, quy định chi tiết và pháp luật chuyên ngành theo hiệu lực tại thời điểm xử lý. Quyền xóa, nghĩa vụ lưu, căn cứ giữ và trách nhiệm của bên xử lý phải được đánh giá theo hoạt động và loại dữ liệu cụ thể.

Các nguồn ở đây chỉ để học tập; **không có một hướng dẫn backup hoặc câu trả lời DSAR phù hợp mặc định với mọi công nghệ và pháp luật**. Thiết kế cần được kiểm chứng bằng dữ liệu, nghĩa vụ áp dụng, hợp đồng và hệ thống thực tế.

## Ghi nhớ

**Xóa trong backup và archive là bài toán vòng đời bản sao, quyền, phục hồi và bằng chứng**, không phải một lệnh DELETE duy nhất. **Backup phục vụ khôi phục; archive phục vụ mục đích lưu hồ sơ** — cả hai cần retention, hạn quyền, end action và chủ sở hữu rõ. Một snapshot bất biến hoặc backup chain có thể không hỗ trợ xóa riêng từng người; đó là **giới hạn kỹ thuật cần đánh giá**, không tự cho phép giữ vô hạn hoặc miễn mọi nghĩa vụ xóa. Đừng nhầm **delete marker, snapshot expiry, catalog removal, encryption, key destruction, physical sanitization** với nhau. Hãy lập inventory, đối soát các bản sao, quản lý legal hold và nhà xử lý phụ; đặc biệt thiết kế **restore-to-quarantine, deletion ledger, revision/tombstone, replay guard và cutover barrier** để dữ liệu đã xóa không hồi sinh. Cuối cùng, **chỉ báo hoàn tất trong phạm vi được chứng minh**, nêu rõ bản sao còn phụ thuộc lifecycle, nghĩa vụ lưu hoặc kết quả vendor, và tiếp tục khắc phục những khoảng trống chưa đáp ứng yêu cầu bảo vệ quyền riêng tư.
