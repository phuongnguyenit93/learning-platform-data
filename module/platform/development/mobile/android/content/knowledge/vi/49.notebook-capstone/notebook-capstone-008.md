# Nâng cấp bản cũ có bản nháp, tệp đính kèm và lệnh chưa gửi

Trong một ứng dụng sổ tay có hỗ trợ ngoại tuyến, cập nhật phiên bản không đơn giản là thay APK rồi mở lại màn hình. Người dùng có thể đang sửa một bản nháp chưa được máy chủ xác nhận, đã thêm ảnh từ Photo Picker và có nhiều lệnh nằm trong hàng đợi WorkManager/Room. Nếu phiên bản mới thay schema, đường dẫn file, mô hình tài khoản hoặc định dạng command mà không có kế hoạch nâng cấp, dữ liệu có thể **biến mất, bị gửi trùng, gắn sai chủ sở hữu hoặc bị hiển thị thành “Đã đồng bộ” dù chưa có ACK**.

Bài **“Nâng cấp bản cũ có bản nháp, tệp đính kèm và lệnh chưa gửi”** thuộc chương **Hoàn thiện sổ tay**, trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Đây là một bài *capstone* kết hợp Kotlin, Jetpack Compose, ViewModel/StateFlow, Room, file storage, WorkManager, kiểm thử trên thiết bị và đường cập nhật qua Google Play. Trọng tâm không phải chỉ viết một câu lệnh `ALTER TABLE`, mà là xây **hợp đồng bảo toàn dữ liệu xuyên suốt cơ sở dữ liệu, filesystem, phiên tài khoản, hàng đợi đồng bộ và UI**.

> **Nguyên tắc xuyên suốt:** Một bản nâng cấp chỉ đạt khi nội dung đã được báo “Lưu trên thiết bị” vẫn đọc được, tệp đính kèm đã cam kết lưu vẫn còn hoặc có trạng thái phục hồi minh bạch, và mỗi lệnh chưa được xác nhận vẫn giữ **đúng định danh, chủ sở hữu, thứ tự/phụ thuộc và khả năng retry an toàn**. Cài đặt thành công, Room mở được hoặc WorkManager trả `Result.success()` không tự chứng minh các điều đó.

Các mã phiên bản, tập dữ liệu, kích thước file và kết quả trong bài là **tình huống học tập giả định**. Mọi quy định Google Play, Android API và giao diện công cụ cần được kiểm theo phiên bản thực đang phát hành; bài này không tuyên bố đã cài đặt, tải lên Play hoặc chạy kiểm thử trên thiết bị thật.

## 1. Kết quả học tập và phạm vi

Hoàn thành bài, bạn cần có khả năng:

1. Xác định phiên bản **thực sự đang cài** trên máy có dữ liệu cũ, phân biệt app `versionCode` với Room schema version.
2. Dựng đường nâng cấp trực tiếp từ nhiều bản cũ, không giả định người dùng từng mở tất cả bản trung gian.
3. Thiết kế migration Room giữ body, note ID, owner, local/ACK revisions, outbox command, attachment metadata và index/foreign key.
4. Tách **migration schema trong transaction SQLite** khỏi **chuyển file đính kèm** vốn không nằm trong cùng một transaction.
5. Thiết kế quy trình sao chép, kiểm hash, công bố đường dẫn mới, cleanup có thể retry sau process death.
6. Phân biệt URI hệ thống do picker cấp với bản sao bền trong app-private storage.
7. Chuyển các lệnh chưa gửi ở schema cũ sang trạng thái mới **không ACK giả, không mất identity và không đổi owner**.
8. Xử lý WorkManager work đã enqueue từ bản cũ khi tên Worker, unique work hoặc input Data thay đổi.
9. Ngăn **lost ACK**, retry trùng và ACK của revision cũ làm mất revision mới.
10. Bảo vệ tài khoản A/B trong ViewModel, DAO, WorkManager và backend khi app đang nâng cấp.
11. Xây state machine Compose cho bản nháp, file copy và sync không đồng nghĩa với nhau.
12. Kiểm nguồn dữ liệu bằng exported schemas, Room migration tests, snapshot DB thật và test trước–sau cập nhật.
13. Thử crash ở từng điểm chuyển trạng thái để chứng minh idempotency và recoverability.
14. Kiểm cấp quyền file, giới hạn dung lượng, không gian đĩa, token hết hạn, chuyển tài khoản và khôi phục app offline.
15. Định nghĩa release gate, mức độ lỗi, kế hoạch forward fix và báo cáo QA có thể tái hiện.

## 2. Ca xuyên suốt: StudyNotes bản 206 → 207

StudyNotes là ứng dụng ghi chú giả định. Room là **nguồn sự thật cục bộ**; ViewModel collect DAO Flow rồi phát `StateFlow<EditorUiState>`; Compose hiển thị editor; WorkManager schedule gửi lệnh từ outbox khi đủ điều kiện. Máy chủ xác nhận thay đổi dựa trên command identity và revision/base version.

### 2.1. Hai bản ứng dụng

| Thuộc tính | Bản đang cài | Bản chuẩn bị nâng |
|---|---|---|
| App | StudyNotes | StudyNotes |
| Package | `com.example.studynotes` | Giữ nguyên |
| `versionCode` | **206** | **207** |
| `versionName` | 2.0.6 | 2.0.7 |
| Room schema | **4** | **5** |
| File layout | `attachments_v1` | `attachments_v2` (migration từng file) |
| Outbox representation | `QUEUED/SENDING/ACKED` | Có `WAITING_AUTH/CONFLICT/RETRY_PENDING` và migration |
| Sync scheduling | Worker class cũ | Worker class mới có lớp tương thích/reconciliation |
| `minSdk` ví dụ | 26 | 26 |
| `targetSdk` ví dụ | 34 | 35 (chỉ là mốc học tập) |
| Đường phân phối | Testing track phù hợp | Cập nhật trong testing track, cùng package/signing |

Bản 205 còn ở một số máy có **Room schema 3**. Vì thế bài cũng xét đường `205→207` cần `3→4→5`. Không tự suy thông số schema từ số phiên bản ứng dụng.

### 2.2. Tập dữ liệu A trước khi cập nhật

| Đối tượng | Giá trị |
|---|---|
| Tài khoản | `A` |
| Sổ tay | `A/S12` |
| Ghi chú | `A/S12/N42` |
| Body | Hai dòng `Kotlin Flow` và `- Ôn lại StateFlow` |
| Local revision | **6** |
| Last acknowledged local revision | **5** |
| Server/base version giả định | **18** |
| Lệnh sửa ghi chú | `C6`, loại `NOTE_UPSERT`, revision 6, trạng thái `QUEUED` |
| Attachment | `T3`, thuộc A/N42, ảnh `image/jpeg` |
| File đã lưu | App-private `attachments_v1/T3.blob`, **1.200.000 byte** (dữ liệu giả định) |
| Hash | `H3` = SHA-256 của đúng 1.200.000 byte; là ký hiệu, không phải digest hợp lệ |
| Lệnh upload attachment | `C7`, loại `ATTACHMENT_UPLOAD`, trạng thái `QUEUED` |
| Phụ thuộc lệnh | `C7` phụ thuộc `C6` được máy chủ chấp nhận hoặc có note remote ID hợp lệ |
| Mạng | Offline, máy chủ **chưa ACK C6/C7** |
| UI trước cập nhật | “Đã lưu trên thiết bị”, “Chưa đồng bộ”, ảnh xem offline được |

**Chú ý:** Hai lệnh độc lập về identity nhưng có **phụ thuộc nghiệp vụ**. Không coi C7 là đã ACK chỉ vì C6 được xác nhận. Cũng không gửi C7 trước khi server có note/attachment context cần thiết. Trong ứng dụng thật, thứ tự có thể khác, nhưng phải được mô tả rõ trong contract.

### 2.3. Dữ liệu đối chứng B

Tài khoản `B` cũng có note `N42`, nhưng body là “Ghi chú riêng của B”. T3/C6/C7 đều thuộc **A**. Việc tester logout A rồi login B sau cập nhật không được khiến DAO/Worker dùng `noteId=N42` đơn lẻ để đọc hoặc gửi dữ liệu A bằng credential B.

### 2.4. Kỳ vọng ngay sau cập nhật khi vẫn offline

~~~text
App mới: versionCode 207, Room schema5.

A/S12/N42:
  body               = "Kotlin Flow\n- Ôn lại StateFlow"
  localRevision      = 6
  lastAckedRevision  = 5
  baseServerVersion  = 18

Attachment T3:
  owner               = A/N42
  byteCount           = 1200000
  expectedHash        = H3
  status              = AVAILABLE_LOCAL
  location            = v1 hoặc v2 đã được kiểm hợp lệ
  uploadAcknowledged  = false

Outbox:
  C6 NOTE_UPSERT: unresolved
  C7 ATTACHMENT_UPLOAD: unresolved, dependsOn=C6

UI:
  "Đã lưu trên thiết bị"
  "Chưa đồng bộ: 2 lệnh"
  Preview T3 vẫn mở được.
  Không có thông báo “Đã tải ảnh lên máy chủ”.
~~~

Khi file migration chưa hoàn tất nhưng file v1 còn nguyên, app207 có thể tiếp tục đọc v1 qua adapter. **Không buộc mọi file phải được chuyển sang v2 trước khi hiển thị editor** nếu việc đó làm màn bị khóa lâu hoặc dễ mất dữ liệu.

## 3. Hai bề mặt nâng cấp: schema và nội dung file

~~~mermaid
flowchart TD
    Old["Bản 206: Room schema4 + files v1"] --> DB["Room migration 4→5"]
    DB --> Open["App207 mở DB và đọc note/outbox"]
    Open --> Read["Read attachment qua v1/v2 resolver"]
    Open --> Jobs["Attachment migration jobs"]
    Jobs --> Copy["Sao chép vào .tmp + kiểm byte/hash"]
    Copy --> Publish["Công bố file v2 hợp lệ"]
    Publish --> Switch["Room transaction đổi location có điều kiện"]
    Switch --> Cleanup["Xóa file v1 sau khi an toàn"]
    Open --> Sync["Reconcile pending C6/C7"]
    Sync --> Server["Gửi/ACK đúng command và owner"]
~~~

Sơ đồ tách rõ **migrating schema** khỏi **copying files**. Room transaction không bao trùm được một cách nguyên tử cả SQLite, filesystem, WorkManager internal database và HTTP server.

### 3.1. Đừng cố copy 1.200.000 byte trong `Migration.migrate`

Room migration nên xử lý cấu trúc và chuyển đổi dữ liệu SQLite cần thiết. Nếu bên trong migration còn duyệt toàn bộ ảnh lớn, ghi file và gọi network, quá trình mở DB có thể bị kéo dài, khó recover hoặc chạy lỗi trên thiết bị thiếu dung lượng. Giải pháp capstone là **schema v5 tương thích việc đọc metadata cũ**, sau đó chạy file relocation riêng có thể retry.

### 3.2. Snapshot đúng thời điểm

Đầu vào migration phải là **dữ liệu đã bền trước khi cài bản207**. Nếu người dùng mới gõ chữ nhưng autosave chưa commit, không thể nói Room migration làm mất bản nháp chỉ vì sau update text chưa có. Đó là race của save-before-replace/process termination và cần một ca kiểm riêng.

### 3.3. Hợp đồng ACK không thay bởi file copy

Chuyển T3 từ v1 sang v2 chỉ là thay đổi vị trí lưu **trên thiết bị**. Nó không đồng nghĩa file đã được server upload. C7 vẫn pending cho tới khi server xác nhận theo contract; không viết `status=SYNCED` ngay sau copy.

## 4. Định danh bền: Account + Notebook + Note + Attachment + Command

| Khóa | Ví dụ | Bảo đảm |
|---|---|---|
| Account ID | A | Ranh giới bảo mật và sync owner |
| Notebook ID | S12 | Ngữ cảnh hiển thị và quan hệ |
| Note key | (A,N42) | Không nhầm B/N42 |
| Attachment key | (A,T3) | Không đính T3 của A vào B |
| Command ID | C6, C7 | Server idempotency và log retry |
| Local revision | 6 | Phiên bản chỉnh sửa local |
| Base server version | 18 | Điều kiện ghi/giải quyết conflict |
| Blob SHA-256 | H3 | Kiểm file không bị đổi/hỏng khi copy |
| File location version | 1 hoặc 2 | Chọn resolver phù hợp, không là owner |

### 4.1. Identity của lệnh không được tái tạo trong migration

Nếu trước update C7 đã gửi tới server nhưng ACK thất lạc, bản207 phải retry với **cùng command identity** để backend dedupe hoặc trả kết quả trước đó. Tạo `C7-new` từ payload cũ làm tăng nguy cơ upload trùng, tính phí trùng hoặc tạo hai attachment.

### 4.2. Không dùng đường dẫn file như khóa nghiệp vụ

`attachments_v1/T3.blob` chỉ là nơi lưu bytes; khi chuyển v2, attachment ID vẫn là T3. Đừng lấy file path làm primary key rồi tạo một attachment mới chỉ vì đổi thư mục. Cũng không dùng tên file do người dùng cung cấp để tạo path nội bộ mà không chuẩn hóa/tránh path traversal.

### 4.3. Không coi URI từ picker là permanent

Picker có thể trả `content://` và cấp quyền đọc theo điều kiện. Nếu bản206 đã **copy đủ bytes** vào app-private storage và commit sau kiểm hash, bản207 có dữ liệu bền để migrate. Nếu bản206 chỉ lưu URI tạm rồi thông báo “Đã lưu”, đó là bug ở bản cũ; bản207 cần phát hiện mất quyền/không còn file và đưa ra đường chọn lại/tải lại nếu hợp pháp, **không giả vờ phục hồi được bytes không tồn tại**.

## 5. Bất biến dữ liệu sau nâng cấp

Bộ bất biến dùng cho toàn bài:

**I1 – Local draft:** body, localRevision, note owner và notebook relationship phải giữ nguyên nếu user không sửa trong lúc test.

**I2 – Attachment:** T3 vẫn là cùng một attachment, có đúng bytes SHA-256 `H3`, hoặc trạng thái khôi phục minh bạch nếu file nguồn vốn đã hỏng/truy cập bất khả thi.

**I3 – Outbox:** C6 và C7 giữ command ID/owner/payload/base version/dependency; status có thể được ánh xạ nhưng phải vẫn là **unresolved** khi chưa ACK.

**I4 – Auth:** B không đọc được A/N42/T3, Worker không dùng credential B cho lệnh A.

**I5 – Progress:** Có thể lặp lại migration mà không tạo blob/command trùng hoặc mất file; crash tại bất kỳ bước đã định vẫn có đường resume.

**I6 – UI:** “Lưu trên thiết bị”, “Ảnh khả dụng trên máy” và “Đã đồng bộ lên server” là ba trạng thái khác nhau.

**I7 – Server:** ACK C6 không tự ACK C7; ACK revision6 không tự ACK revision7 được tạo sau đó.

**I8 – Install:** Test thực sự nâng từ code206 (hoặc205) lên code207 **trên cùng app/package/data**, không cài sạch.

### 5.1. Kiểm theo domain state thay vì số dòng

Sau update còn hai outbox rows không đủ chứng minh đúng, vì có thể C6/C7 đã đổi owner hoặc payload. Sau update file có đúng 1.200.000 byte không đủ chứng minh đúng, vì hai file khác nội dung có thể cùng length. Kiểm content digest và metadata trên một fixture an toàn.

### 5.2. Fixture độc lập

Ca offline pending, ca server đã ACK, ca file corrupted, ca account B active và ca crash giữa copy là **các fixture riêng**. Không chạy tất cả lên cùng một DB đã bị test trước đó sửa, rồi trộn expected outcomes.

## 6. Kiến trúc mục tiêu sau cập nhật

~~~text
UI Compose:
  NotebookScreen / NoteEditorScreen
      ↓ events
ViewModel:
  StateFlow<NoteEditorUiState>
      ↓ commands
Repository:
  Room NoteDao + AttachmentDao + OutboxDao
  AttachmentStore (v1/v2 resolver, safe copy)
  SessionManager (account boundary)
  SyncScheduler (idempotent scheduling)
      ↓
WorkManager:
  AttachmentMigrationWorker (local bytes only, if needed)
  SyncOutboxWorker (network + auth + server ACK)
      ↓
Backend:
  Authorization per account
  Idempotent command endpoint
  Server version / conflict response
~~~

### 6.1. Phân tách công việc local với network

Chuyển file v1→v2 không cần mạng. Không bắt người học phải online để xem ảnh đã lưu cục bộ. `AttachmentMigrationWorker` có thể dùng WorkManager cho tác vụ cần bền/khởi động lại, nhưng có thể cần xử lý truy cập file ngay khi UI mở; cơ chế tương tác phải thread-safe và không block Main.

### 6.2. Read compatibility trong giai đoạn chuyển đổi

Repository đọc T3 dựa trên `storageVersion` hoặc location được xác minh:

~~~kotlin
sealed interface LocalBlobLocation {
    data class Legacy(
        val relativePath: String
    ) : LocalBlobLocation

    data class Current(
        val relativePath: String
    ) : LocalBlobLocation
}
~~~

Đây là mô hình domain ví dụ; repository phải giới hạn path trong app-private folder và xác minh MIME/byte count/hash theo chính sách. Không cấp quyền file của A cho B chỉ vì UI biết path.

### 6.3. Tránh làm quá nhiều thứ trong Activity.onCreate

Nếu lúc khởi động app207 cố migrate toàn bộ DB, copy mọi ảnh, upload outbox và tái xây session đồng thời, first launch có thể bị block hoặc chạy nhiều tác vụ trùng. Phân tách: Room migration cần thiết để DB mở; file migration và sync được schedule/reconcile có kiểm soát; UI đọc dữ liệu có sẵn và hiển thị trạng thái tương ứng.

## 7. Lập ma trận phiên bản thật trước khi viết migration

| Máy/nhóm | App đang cài | DB schema | Dạng file | Đường đến bản207 |
|---|---:|---:|---|---|
| T1 | 205 | 3 | v1 | `3→4→5` + file v1→v2 |
| T2 | 206 | 4 | v1 | `4→5` + file v1→v2 |
| T3 | 206 | 4 | v1, một file copy dở | `4→5` + recover file v1 |
| T4 | Chưa cài | Không có | Không có | Fresh install schema5/v2, **không là migration test** |
| T5 | 207 từ track khác | 5 | v2 | Không giả định Play downgrade về 206/207 candidate khác |
| T6 | 206 | 4 | v1 | C6/C7 đã gửi nhưng ACK response thất lạc |

### 7.1. App version và DB version độc lập

Nếu app206 và app205 dùng cùng một schema thì đường migration khác so với ví dụ này. Luôn dựa vào metadata/exports thực, không áp số schema theo cách suy từ tên release. Tester có thể bỏ qua mọi version trung gian.

### 7.2. VersionCode, package và chữ ký trước hết

Bản cập nhật Play cần cùng app ID và signing lineage hợp lệ theo phân phối; versionCode phải đáp ứng quy tắc cập nhật. Nếu tester đang cài APK debug khác chữ ký với Play-signed release, lỗi update có thể xảy ra **trước khi Room chạy**. Phân loại install/signing blocker riêng, không gọi đó là migration fail.

### 7.3. Không xóa dữ liệu trong ca nâng cấp

`pm clear` và uninstall thường làm mất app data; không được dùng giữa hai pha trước/sau. Nếu test chỉ fresh install app207 rồi seed dữ liệu mới, bạn mới kiểm luồng tạo dữ liệu schema5 chứ **chưa kiểm** bản cũ có file và commands.

## 8. Thiết kế Room schema v5 theo bất biến

Ví dụ schema4 của ứng dụng giả định đã có notes, attachments và outbox. Schema5 bổ sung columns giúp theo dõi storage và retry mà **không thay owner hoặc identity**.

| Bảng | Trường quan trọng đã có ở schema4 | Bổ sung schema5 |
|---|---|---|
| `notes` | accountId, notebookId, noteId, body, localRevision, lastAckedRevision, baseServerVersion | `lastOpenedAt` default 0 |
| `attachments` | accountId, noteId, attachmentId, relativePath, byteCount, sha256, localState | `storageVersion` default 1, `relocationState` default PENDING |
| `outbox` | commandId, accountId, noteId, type, payload, localRevision, baseServerVersion, status, dependsOnCommandId | `attemptCount` default 0 |

### 8.1. Giữ khóa chính/unique đúng owner

Trong ví dụ, `notes` có composite key `(accountId,noteId)`, `attachments` có khóa `(accountId,attachmentId)`; `outbox.commandId` là định danh toàn cục trong app. Các foreign keys cần tham chiếu đúng composite owner/note khi schema có quan hệ. Bản triển khai thực cần khai báo indices/foreign keys khớp SQL và test valid/invalid owners.

### 8.2. Tránh thêm cột non-null không default

SQLite có thể không thể thêm cột `NOT NULL` cho bảng đang có dữ liệu nếu không cấp default phù hợp. Nếu schema5 cần trạng thái file cũ, default `storageVersion=1` cho dữ liệu cũ, còn **file mới được repository ghi rõ version2**. Đừng đặt default2 vì sẽ khiến metadata cũ giả vờ đang ở v2, dẫn đến FileNotFound hoặc cleanup nhầm.

### 8.3. Trạng thái outbox phải ánh xạ thận trọng

Bản cũ có `QUEUED/SENDING/ACKED`; bản mới có thể thêm trạng thái `RETRY_PENDING/WAITING_AUTH/CONFLICT`. Nếu migration rewrite `SENDING→QUEUED` để cho phép retry sau process death, phải dựa trên **stable commandId** và server idempotency; không đổi `SENDING→ACKED` chỉ vì worker cũ không còn chạy.

## 9. Migration Room: phần thực hiện bên trong SQLite

Đoạn Kotlin minh họa Room dùng `SupportSQLiteDatabase` (phù hợp với một số phiên bản AndroidX Room); API/migration signature có thể khác khi dùng các thế hệ Room/KMP mới. Không copy nguyên xi nếu tên bảng/entity khác.

~~~kotlin
val MIGRATION_4_5 = object : Migration(4, 5) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            "ALTER TABLE notes " +
                "ADD COLUMN lastOpenedAt INTEGER NOT NULL DEFAULT 0"
        )
        db.execSQL(
            "ALTER TABLE attachments " +
                "ADD COLUMN storageVersion INTEGER NOT NULL DEFAULT 1"
        )
        db.execSQL(
            "ALTER TABLE attachments " +
                "ADD COLUMN relocationState TEXT NOT NULL " +
                "DEFAULT 'PENDING'"
        )
        db.execSQL(
            "ALTER TABLE outbox " +
                "ADD COLUMN attemptCount INTEGER NOT NULL DEFAULT 0"
        )
    }
}
~~~

**Giả định minh bạch:** Bảng `notes`, `attachments` và `outbox` đã tồn tại đúng tên; schema4 không có những cột mới. Entity schema5 phải khai báo default/indices phù hợp với schema Room sẽ validate. Nếu ứng dụng dùng auto migrations hoặc Room 3/KMP SQLite APIs, sử dụng cấu hình/constructor và signatures đúng dependency.

### 9.1. Đăng ký toàn bộ đường cần hỗ trợ

~~~kotlin
Room.databaseBuilder(
    appContext,
    StudyNotesDatabase::class.java,
    "studynotes.db"
)
    .addMigrations(
        MIGRATION_3_4,
        MIGRATION_4_5
    )
    .build()
~~~

`MIGRATION_3_4` phải có logic thực từ exported schema3; bài không bịa SQL khi chưa có schema3 nguồn. Nếu người dùng đang ở version205/schema3, Room cần được mở bằng đường **3→4→5** hoặc một direct migration 3→5 đã được thiết kế và test đúng. Không giả định người dùng đã chạy app206 trước khi cài 207.

### 9.2. Không dùng fallbackToDestructiveMigration để “sửa”

Nếu thiếu migration 3→4, `fallbackToDestructiveMigration()` có thể khiến ứng dụng tạo DB mới và **mất bản nháp/outbox** trong những điều kiện áp dụng. Với StudyNotes offline-first, đây là lỗi P0 trừ khi có cơ chế dữ liệu/consent thực sự được phê duyệt. Bản release không được đạt chỉ vì không còn exception.

### 9.3. SQLite transaction không xử lý file

Các `ALTER TABLE` và chuyển đổi rows trong SQLite thuộc phạm vi migration DB. Không copy ảnh, thực hiện network upload hoặc xóa file v1 ngay bên trong `migrate`. Để schema mới đủ để mở app, lưu `storageVersion=1` và giải quyết file relocation theo một tiến trình riêng.

### 9.4. Kiểm cột cũ không bị thay đổi

Sau migration, assert:
- A/N42 body, localRevision6, lastAckedRevision5, baseServerVersion18.
- T3 vẫn owner A, byteCount 1.200.000, expected hash H3, v1/PENDING.
- C6/C7 vẫn distinct, owner A, chưa ACK và dependency C7→C6.
- B/N42 vẫn là dữ liệu riêng của B, không bị hợp nhất.

## 10. Exported schema và MigrationTestHelper: kiểm bằng dữ liệu cũ thật

Code `MIGRATION_4_5` có thể chạy không lỗi nhưng vẫn sai nghiệp vụ. Việc kiểm migration cần cả **schema validation** và **data assertions**, bắt đầu từ đúng database version đã từng được phát hành.

### 10.1. Xuất schema từ từng bản đã phát hành

Cấu hình Room `exportSchema=true` và version control JSON schema tương ứng. Cấu hình thư mục schema và test assets tùy Room/Gradle plugin/KSP/KAPT; không tự chỉnh tay `4.json` để làm migration mới pass.

~~~text
Ví dụ schema snapshots:
  schemas/.../StudyNotesDatabase/3.json
  schemas/.../StudyNotesDatabase/4.json
  schemas/.../StudyNotesDatabase/5.json

Bản 205: xác minh đúng schema3.
Bản 206: xác minh đúng schema4.
Bản 207: xác minh đúng schema5.
~~~

**Lưu ý:** file JSON được tạo bởi Room compiler là đại diện cho schema định nghĩa bởi code của phiên đó. Khi thử dữ liệu legacy, cần thêm rows phù hợp với schema cũ, và tốt nhất có database fixture tạo bởi binary cũ.

### 10.2. Skeleton migration test

~~~kotlin
@RunWith(AndroidJUnit4::class)
class StudyNotesMigrationTest {
    private val dbName = "upgrade-capstone-test"

    @get:Rule
    val helper = MigrationTestHelper(
        InstrumentationRegistry.getInstrumentation(),
        StudyNotesDatabase::class.java,
        FrameworkSQLiteOpenHelperFactory()
    )

    @Test
    fun schema4To5KeepsDraftBlobAndOutbox() {
        val legacy = helper.createDatabase(dbName, 4)
        seedLegacyFixture206(legacy)
        legacy.close()

        val updated = helper.runMigrationsAndValidate(
            dbName,
            5,
            true,
            MIGRATION_4_5
        )
        try {
            assertCapstoneFixtureAfterMigration(updated)
        } finally {
            updated.close()
        }
    }
}
~~~

`seedLegacyFixture206` và `assertCapstoneFixtureAfterMigration` là helper **do dự án viết**. Constructor hoặc SQLite driver APIs của `MigrationTestHelper` phụ thuộc phiên bản Room/Testing; đây là skeleton phương pháp, không phải đoạn code khẳng định có thể chạy thiếu import/schema fixture.

### 10.3. Bài test bỏ qua phiên bản trung gian

~~~kotlin
@Test
fun schema3To5KeepsOldTesterData() {
    val legacy = helper.createDatabase(dbName, 3)
    seedRealSchema3Fixture205(legacy)
    legacy.close()

    val updated = helper.runMigrationsAndValidate(
        dbName,
        5,
        true,
        MIGRATION_3_4,
        MIGRATION_4_5
    )
    updated.use {
        assertLegacy205DataEquivalent(it)
    }
}
~~~

Nếu schema3 chưa có cột `storageVersion`, test không được seed cột đó vào DB cũ. Tương tự, `MIGRATION_3_4` cần viết từ cấu trúc thực của code205; không giả lập bằng `PRAGMA user_version=4` trên schema3 rồi coi như đã test.

### 10.4. Assert theo identity và checksum

Với T3, việc migration DB chỉ cần giữ metadata `sha256=H3` và `storageVersion=1`; không nên assert `storageVersion=2` trước khi file relocation chạy. Sau khi test file relocation, kiểm bytes/hash từ storage thật; MigrationTestHelper không tự tạo hoặc copy blob file từ DB.

### 10.5. Dữ liệu đối chứng làm test mạnh hơn

Tạo thêm B/N42 với body khác A, một note đã ACK hoàn toàn, một attachment bị xóa/tombstone chưa upload và một command đang `SENDING` ở thời điểm app cũ bị kill. Chúng giúp bắt lỗi migrate status/owner lẫn nhau mà dataset chỉ có A/N42/C6 không nhìn thấy.

## 11. Whole-app update test: Room xanh chưa đủ

`MigrationTestHelper` không kiểm DataStore/session, filesystem hay WorkManager internal DB. Vì vậy cần một protocol **trước–sau cài đặt**, với chính binary cũ chứa dữ liệu đã commit.

### 11.1. Phase Before trên app206

~~~text
1. Cài code206 cùng applicationId và signing path hợp lệ.
2. Login tài khoản test A.
3. Tạo A/S12/N42, chỉnh body hai dòng.
4. Chờ Room đã commit localRevision6 / ACK5.
5. Dùng Photo Picker chọn ảnh fixture.
6. Chờ app đã copy đủ T3 (1.200.000 byte)
   vào app-private storage v1, kiểm hash H3.
7. Ghi metadata T3 và enqueue C7 trong Room.
8. Giữ mạng offline để C6/C7 chưa được ACK.
9. Xác nhận UI thể hiện "Đã lưu trên thiết bị" và
   "Chưa đồng bộ: 2 lệnh".
10. Ghi versionCode206, DB schema4, device API, work IDs.
~~~

Điều kiện cuối bước 6 rất quan trọng: không được gọi “attachment đã lưu” khi mới nhận `content://` nhưng chưa copy bytes, trừ khi use case định nghĩa một grant bền phù hợp.

### 11.2. Install phase

- Cập nhật qua đường Google Play testing track thật, hoặc local in-place update với signing tương thích khi mục tiêu chỉ là migration kỹ thuật.
- Không uninstall, không `pm clear`, không xóa database, WorkManager state hoặc files v1.
- Xác minh `installedVersionCode==207` sau update. Nếu vẫn là 206, **chưa có phép thử migration**.
- Ghi code/version/track/OS và lỗi install/signature nếu có.

### 11.3. Phase After trên app207

~~~text
1. Launch app207, DB mở được theo MIGRATION_4_5.
2. Đọc A/N42, C6, C7, T3, B/N42 bằng DAO.
3. Mở editor, thấy đúng body và 2 lệnh pending.
4. Mở ảnh T3; bytes/hash vẫn hợp lệ.
5. Bật worker relocation hoặc kích hoạt khi đọc T3;
   kiểm state v1→v2 không hỏng.
6. Giết process theo phương pháp test an toàn rồi cold launch.
7. T3 và body còn, worker/migration có thể resume.
8. Login B; không thấy A/N42/T3, không gửi C6/C7 bằng token B.
9. Khi cho mạng hoạt động, kiểm C6 và C7 hoàn tất
   theo dependency và ACK thật.
~~~

### 11.4. Ba bằng chứng khác nhau

**Install PASS:** bản mới được cập nhật hợp lệ. **Data PASS:** Room+file+outbox còn đúng. **UX PASS:** người dùng thấy đúng nội dung và trạng thái; có thể mở ảnh, tiếp tục chỉnh ghi chú. Không gộp ba kết quả thành một dấu tích.

## 12. Nhập tệp đính kèm mới: chỉ báo “đã lưu” sau commit bền

Trước khi bàn chuyện migrate file cũ, capstone cần rõ hợp đồng **lưu ảnh mới** trong app207; nếu không, một bản nâng cấp đúng vẫn sẽ tiếp tục tạo dữ liệu dễ mất.

### 12.1. Luồng từ Photo Picker đến app-private storage

~~~mermaid
flowchart TD
    Picker["Picker trả URI với grant phù hợp"] --> Read["Kiểm MIME, size, access"]
    Read --> Temp["Sao chép bytes vào staging file"]
    Temp --> Verify["Hash SHA-256, length, fsync"]
    Verify --> Publish["Publish blob app-private"]
    Publish --> Tx["Room transaction: T3 metadata + outbox C7"]
    Tx --> UI["UI báo lưu trên thiết bị"]
    Tx --> Sync["Scheduler đảm bảo C7 được xử lý"]
~~~

Nếu crash trước Room transaction, temp/published file chưa được tham chiếu có thể được cleanup sau kiểm bằng chứng; không có metadata sai báo thành công. Nếu crash sau DB commit nhưng trước enqueue, app bootstrap cần reconcile outbox.

### 12.2. Metadata không chứa secrets hoặc tên đường dẫn tùy ý

~~~kotlin
data class StoredAttachment(
    val accountId: String,
    val noteId: String,
    val attachmentId: String,
    val relativePath: String,
    val byteCount: Long,
    val sha256: String,
    val contentType: String,
    val storageVersion: Int
)
~~~

Blob nên được đặt tên nội bộ ổn định từ attachment ID đã kiểm, không tin file name nhận từ URI. Không lưu raw access token vào metadata hay WorkManager Data; file system của app phải kiểm quyền truy cập và owner.

### 12.3. Giới hạn chi phí trước và trong khi copy

- Không đọc toàn bộ ảnh lớn vào RAM chỉ để hash; stream theo buffer.
- Giới hạn kích thước đầu vào theo sản phẩm, xử lý provider không cho biết size upfront.
- Kiểm đủ dung lượng/trạng thái lỗi IO và quyền URI.
- Không render bitmap gốc kích thước rất lớn trên Main chỉ để tạo preview.
- Xóa temp file không còn tham chiếu theo TTL/quy tắc an toàn; không tự xóa file đã commit.

### 12.4. Một URI là tham chiếu, không là bytes

Nếu app cũ chỉ lưu `content://...`, có thể sau update/khởi động lại URI không được cấp quyền nữa. Bản mới không thể biến một URI mất quyền thành ảnh gốc. UI cần trạng thái `NEEDS_RESELECT` hoặc `MISSING_LOCAL`, cho user chọn lại ảnh; giữ note và command tương ứng không được ACK giả.

## 13. Chuyển file v1 → v2 an toàn: trạng thái và thứ tự

Một file migration tốt là **idempotent**: chạy lại sau crash cho cùng một kết quả cuối, không mất bytes và không tạo attachments mới.

### 13.1. State machine file relocation

~~~mermaid
flowchart LR
    L["LEGACY_READY: file v1 + DB ref v1"] --> C["COPYING: temp v2"]
    C --> V["VERIFIED: temp length/hash đúng"]
    V --> P["PUBLISHED: blob v2 hoàn chỉnh"]
    P --> D["DB_SWITCHED: DB chỉ v2"]
    D --> G["GC_ELIGIBLE: v1 có thể dọn"]
    C -->|Crash| L
    V -->|Crash| L
    P -->|Crash trước DB switch| L
    D -->|Crash trước cleanup| D
~~~

Không bắt buộc lưu mọi transition thành DB enum; nhưng code và test phải phân biệt **nguồn còn hợp lệ**, **file đích đã được publish** và **DB đang tham chiếu chỗ nào**. Tên `relocationState` schema5 có thể dùng `PENDING/IN_PROGRESS/DONE/NEEDS_REPAIR`, nhưng chỉ là một indicator—không suy từ state mà bỏ kiểm file tồn tại/hash.

### 13.2. Quy tắc triển khai

1. Lấy row T3 và kiểm owner A, `storageVersion=1`.
2. Resolve file v1 trong app-private root bằng **relative path hợp lệ**, không traversal.
3. Sao chép tới temp v2, **không ghi đè file đã publish**.
4. Hash stream và kiểm byte count SHA-256 theo metadata cũ H3.
5. Hoàn tất/flush temp theo chiến lược durability phù hợp; publish file đích **chỉ khi đã verify**.
6. Đổi DB pointer sang v2 trong Room transaction có điều kiện **row vẫn là v1 và cùng identity/hash/version**.
7. Sau khi không còn tham chiếu v1 và không có reader đang dùng, dọn v1 theo chính sách an toàn.
8. Nếu crash, dựa DB pointer hiện tại và hash của published/legacy file để resume.

### 13.3. Sao chép không tương đương move một lần

Dùng một thao tác move trực tiếp từ v1 sang v2 trước khi đổi DB pointer có thể để DB trỏ file **không tồn tại** nếu process chết giữa hai bước. **Copy-and-verify trước, DB switch sau, cleanup cuối** thường dễ chứng minh hơn, dù cần thêm dung lượng đĩa tạm.

### 13.4. Tài nguyên cần đủ chỗ

Với T3 dài 1.200.000 byte, khi copy sang v2 có thể cần thêm ~1.200.000 byte (cộng overhead) trong một khoảng thời gian. Nếu storage gần đầy, **không xóa v1** để lấy chỗ trước khi đảm bảo có thể tạo v2. UI có thể tiếp tục đọc v1, hiển thị “Đang tối ưu dữ liệu” hoặc “Cần thêm dung lượng”, không mất attachment.

## 14. Pseudocode Kotlin cho một relocation có điều kiện

Đoạn này mô tả contract, **không phải thư viện hoàn chỉnh**: `AttachmentStore`, `AttachmentDao` và các hàm kiểm/công bố file phải được dự án cài đặt, đảm bảo atomic publish phù hợp filesystem và xử lý lỗi.

~~~kotlin
suspend fun relocateAttachment(
    accountId: String,
    attachmentId: String,
    db: StudyNotesDatabase,
    dao: AttachmentDao,
    store: AttachmentStore
) {
    val old = dao.find(accountId, attachmentId)
        ?: return

    if (old.storageVersion == 2) {
        store.verifyCurrentBlob(old)
        return
    }

    require(old.storageVersion == 1)

    // Không sửa hoặc xóa nguồn v1 ở bước này.
    val published = store.copyVerifyAndPublish(
        sourceRelativePath = old.relativePath,
        attachmentId = attachmentId,
        expectedBytes = old.byteCount,
        expectedSha256 = old.sha256
    )

    // Hàm update trả số row đổi được nếu pointer còn là v1.
    val switched = db.withTransaction {
        dao.switchLocationIfUnchanged(
            accountId = accountId,
            attachmentId = attachmentId,
            expectedLegacyPath = old.relativePath,
            expectedSha256 = old.sha256,
            newRelativePath = published.relativePath,
            newStorageVersion = 2
        ) == 1
    }

    if (switched) {
        store.scheduleSafeLegacyCleanup(
            accountId,
            old.relativePath
        )
    } else {
        // Có worker khác vừa đổi row hoặc row đã bị xóa.
        // Không xóa file dùng chung/đang được tham chiếu;
        // cleanup orphan bằng GC riêng có kiểm tham chiếu.
        store.scheduleOrphanInspection(
            published.relativePath
        )
    }
}
~~~

### 14.1. Điều kiện hàm publish phải đáp ứng

`copyVerifyAndPublish` phải stream bytes và tính digest thực, báo lỗi nếu nguồn thiếu/hỏng, temp được ghi đủ và đã hoàn tất, published path nằm trong app-private root, không bị dùng bởi owner khác. Phần **temp→published** nên dùng rename/move phù hợp cùng filesystem; atomic move có thể không được hỗ trợ, nên phải có fallback mà không cho DB tham chiếu file chưa hoàn tất. Không đánh dấu file đã publish chỉ vì `File.renameTo` được gọi mà không kiểm kết quả.

### 14.2. So sánh pointer trong transaction

Khi hai Worker cùng xử lý T3, cả hai có thể copy từ v1, nhưng chỉ một được cập nhật row bằng điều kiện expectedPath/version/hash. Worker còn lại không được xóa v1 hoặc v2 đang dùng. Cần unique path/publish policy và cleanup theo **reachability từ DB**, không cleanup tùy tiện theo thứ tự workers hoàn thành.

### 14.3. Cleanup legacy file sau DB switch

Ngay sau transaction đổi pointer, có thể còn reader UI đang mở input stream v1. Một thiết kế an toàn là chỉ dọn v1 khi không còn DB reference và sau cửa sổ/lifecycle phù hợp, hoặc mở stream giữ file handle đúng. Việc xóa file v1 không làm C7 được ACK; ảnh vẫn pending upload.

### 14.4. File missing hoặc hash sai

Nếu `store.copyVerifyAndPublish` phát hiện v1 không tồn tại/hash không khớp, không cập nhật pointer sang v2 và không xóa metadata. Đặt `NEEDS_REPAIR` theo policy, giữ note body, cho UI hướng khôi phục/reselect; giữ outbox C7 unresolved với reason tương ứng, không retry nóng vô hạn.

## 15. Bảng điểm crash cần kiểm

| Điểm process chết | Dữ liệu còn | Khi app207 khởi động lại |
|---|---|---|
| F0: trước copy | DB→v1, file v1 nguyên | Thử copy lại |
| F1: đang ghi temp | DB→v1, file v1 nguyên, temp dở | Bỏ/cleanup temp sau xác minh; retry |
| F2: temp đã đủ/hash đúng, chưa publish | DB→v1, v1 nguyên | Publish lại hoặc retry copy/verify |
| F3: v2 publish xong, DB vẫn trỏ v1 | Cả v1/v2 có thể tồn tại | Verify, switch DB, tránh xóa v2 tùy tiện |
| F4: DB đã trỏ v2, v1 chưa xóa | v2 hợp lệ, v1 dư | Read v2; GC v1 sau kiểm |
| F5: đã dọn v1 | DB→v2, v2 hợp lệ | Bình thường; không cần chuyển lại |
| F6: thiếu dung lượng | DB→v1, v1 phải còn | UI cảnh báo, retry khi đủ chỗ |
| F7: hash nguồn sai | DB→v1, dữ liệu lỗi trước/sau | NEEDS_REPAIR, không claim đã lưu trọn vẹn |

**Điều kiện pass cho mọi F0–F6:** Không trạng thái nào để DB trỏ duy nhất vào một file chưa hoàn tất hoặc xóa cả hai nguồn hợp lệ. Nếu F7 đã có file hỏng từ bản cũ, kết quả đúng là **phát hiện được lỗi và không mất thêm dữ liệu**, không thể giả vờ hash hợp lệ.

### 15.1. Test file di chuyển và người dùng mở ảnh đồng thời

Khi UI đọc T3 trong lúc relocation đang diễn ra, resolver nên chọn vị trí DB hiện đang tham chiếu, mở file theo quyền phù hợp và xử lý chuyển trạng thái atomically. Nếu v1 được dọn quá sớm, viewer có thể báo file mất dù v2 tồn tại. Test với stream giữ mở và worker copy, không chỉ test hai thao tác tuần tự.

### 15.2. Kiểm disk pressure và cancel

Giả lập thiếu dung lượng, Worker bị stop, reboot, process death và retry. Các yêu cầu dọn temp/GC không được chạy trước khi xác minh published path và DB reference. File migration có thể tiến hành theo batch để tránh làm app chậm hoặc chiếm 2× tổng ảnh cùng lúc.

## 16. WorkManager từ phiên cũ: công việc và lệnh là hai thứ khác nhau

Bản206 có thể đã enqueue `SyncNotesWorkerOld` để gửi C6/C7. Bản207 thay lớp thành `SyncOutboxWorker`, nhưng WorkManager internal DB có thể vẫn giữ tên worker cũ.

### 16.1. Rủi ro khi đổi class

Persisted work có thể không khởi tạo được do class name cũ, WorkerFactory/Hilt binding đã đổi hoặc cấu trúc input Data khác. Không sửa SQL trong WorkManager internal DB để “đổi tên” như một migration thông thường; đó là dữ liệu do thư viện quản lý.

### 16.2. Hai giải pháp chính

- **Compat bridge:** giữ một lớp/tên cũ hoặc WorkerFactory mapping có contract rõ, khi chạy delegate sang cơ chế mới, không làm trùng business command.
- **Outbox reconciliation:** khi app khởi động và ở những điểm thích hợp, scan unresolved commands từ Room, đảm bảo schedule sync bằng unique work account-scoped, xử lý work cũ/cancel nếu có chính sách an toàn.

Có thể cần kết hợp. WorkManager work có thể biến mất/thất bại, nhưng **Room outbox vẫn là nguồn sự thật của việc phải gửi C6/C7**.

### 16.3. Ví dụ bootstrap đảm bảo có work

~~~kotlin
suspend fun reconcileSync(
    activeAccountId: String,
    dao: OutboxDao,
    scheduler: AccountSyncScheduler
) {
    if (dao.hasUnresolved(activeAccountId)) {
        scheduler.ensureEnqueued(activeAccountId)
    }
}
~~~

`AccountSyncScheduler.ensureEnqueued` cần idempotent với chính sách `ExistingWorkPolicy` phù hợp, nhưng **unique work name không thay server idempotency**. Nếu có commands của A nhưng session B active, không gọi `reconcileSync("B")` để gửi các rows A; cần một policy xử lý từng owner và credential hợp lệ.

### 16.4. Transaction Room trước enqueue

Lưu note revision mới và outbox command trong **cùng Room transaction**; enqueue WorkManager sau commit. Nếu process chết sau commit nhưng trước enqueue, bootstrap reconciliation sẽ tìm command unresolved và re-enqueue. Không đưa note body, token hay toàn bộ binary file vào `WorkManager Data`.

### 16.5. Không đòi work chạy đúng giây

WorkManager phụ thuộc constraints, OS scheduling, quota/background policies và runtime state. Test cần chứng minh **sẽ có đường tiến triển khi điều kiện cho phép**, còn offline thì dữ liệu vẫn bền; không đặt một `Thread.sleep(3000)` rồi coi job chậm là lỗi dữ liệu.

## 17. Outbox C6/C7: phụ thuộc và idempotency

Sau nâng cấp, cả C6/C7 còn unresolved. Một sync loop cần tôn trọng thứ tự nghiệp vụ:

~~~text
C6: NOTE_UPSERT revision6, baseServerVersion18
  → khi được server chấp nhận và xác nhận:
    lấy serverNoteVersion/remoteNoteId thích hợp.

C7: ATTACHMENT_UPLOAD T3, dependsOn C6
  → chỉ thực hiện khi dependency C6 đạt điều kiện.
  → đọc file T3 từ local store đã verify.
  → gửi cùng stable commandId C7 và account A.
  → ACK C7 chỉ khi server xác nhận attachment tương ứng.
~~~

### 17.1. Không lấy WorkInfo.State.SUCCEEDED để gán SYNCED

Worker có thể hoàn thành một lượt khi C6 đang WAITING_AUTH/CONFLICT hoặc khi C7 chưa đủ điều kiện phụ thuộc. `Result.success()` là kết quả **một lượt work**, không phải ACK toàn bộ domain commands. ViewModel cần tổng hợp từ Room note revisions, pending outbox và attachment statuses.

### 17.2. Lost ACK là một tình huống bình thường của mạng

C6 đã được server chấp nhận nhưng response thất lạc trước khi app206 chết. App207 retry **cùng C6**. Server có thể dedupe theo idempotency key và owner (tránh scope chỉ bởi ID không bảo mật), rồi trả kết quả đã xử lý. Nếu client tạo command mới khi migrate, nguy cơ ghi trùng tăng.

### 17.3. C7 không bị xóa khi C6 ACK

Khi C6 ACK và server đã có note, C7 mới đủ điều kiện upload. UI chuyển “Ghi chú đã đồng bộ, còn 1 ảnh chờ tải” nếu app định nghĩa state đó; không hiển thị “Hoàn tất mọi đồng bộ” trước ACK C7.

### 17.4. ACK revision cũ không clear local mới

Nếu người dùng sửa tiếp N42 tạo revision7/C8 trước khi ACK C6 đến:

~~~text
T0: C6 gửi revision6.
T1: User sửa tiếp, Room localRev7, C8 QUEUED.
T2: Server ACK C6.
Expected:
  C6 được ACK.
  lastAckedRevision có thể tiến tới 6.
  Body rev7 và C8 còn unresolved.
  C7 vẫn phụ thuộc C6/remote note phù hợp.
  UiState note không tự thành SYNCED.
~~~

Không dùng một câu lệnh “SET pending=0 WHERE noteId=N42” bất kể local revision, owner và pending attachment. Server cần kiểm base version/conflict theo contract của hệ thống.

## 18. Account scoping, session và bảo vệ dữ liệu A/B

Đường nâng cấp có thể thay cách lưu session, DataStore key hoặc route, nhưng không được đánh mất ranh giới account.

### 18.1. Test session B sau app update

~~~text
Before:
  Account A lưu note N42 + T3 + C6/C7.
  Logout A, login B.

Update:
  App206 → app207, giữ dữ liệu theo privacy policy.

After:
  B chỉ thấy B/N42.
  Không render thumbnail T3 của A.
  Không upload C6/C7 với credential B.
  B không đọc file private của A qua URI/path do app cung cấp.
~~~

### 18.2. DAO queries luôn có owner key

~~~kotlin
@Query(
    "SELECT * FROM notes " +
        "WHERE accountId = :accountId " +
        "AND noteId = :noteId LIMIT 1"
)
fun observeNote(
    accountId: String,
    noteId: String
): Flow<NoteEntity?>
~~~

Chỉ truyền `noteId` đơn lẻ là không đủ nếu N42 có thể trùng giữa hai tài khoản. Repository kiểm current authorized account và backend cũng phải thực thi access control; input accountId từ deep link không tự là quyền.

### 18.3. DataStore/SharedPreferences và token rotation

Nếu app207 chuyển session từ SharedPreferences sang DataStore, migration cần idempotent và bảo vệ secret. Token có thể đã hết hạn khi người dùng mở app sau update; bảo vệ local note theo policy, đưa C6/C7 vào `WAITING_AUTH` thay vì dùng token account B hoặc xóa command.

### 18.4. Không dùng file path để vượt qua authorization

AttachmentStore chỉ nên mở T3 sau khi xác thực owner/khóa note trong repository. `relativePath` do DB cấp cũng phải được kiểm canonical containment trong app-private root và không để path traversal trỏ sang file khác. Không đưa full file path hoặc app-private content lên clipboard/notification tùy ý.

## 19. Compose UiState phải tách lưu local, file và remote ACK

Sau cập nhật, N42 có thể đã lưu Room nhưng chưa gửi server; T3 có file v1 còn đọc được nhưng đang chuyển sang v2; C6 đã ACK trong khi C7 chưa ACK. Một Boolean `isSaved` không biểu diễn đủ các điều kiện này.

~~~kotlin
sealed interface EditorLoadState {
    data object Loading : EditorLoadState

    data class Ready(
        val body: String,
        val savedLocally: Boolean,
        val sync: SyncBadge,
        val attachment: AttachmentBadge
    ) : EditorLoadState

    data class Error(val reason: String) : EditorLoadState
}

enum class SyncBadge {
    PENDING, SENDING, WAITING_AUTH, CONFLICT, SYNCED
}

enum class AttachmentBadge {
    LEGACY_AVAILABLE, RELOCATING, LOCAL_AVAILABLE,
    NEEDS_REPAIR, UPLOAD_PENDING, UPLOADED
}
~~~

Các kiểu là minh họa. Trong sản phẩm thật có thể dùng `sealed class` để mang error/owner/status chi tiết hơn. `savedLocally=true` xác nhận Room commit, không xác nhận server đã có dữ liệu.

### 19.1. UI ngay sau nâng cấp offline

~~~text
┌──────────────────────────────────────┐
│ Sổ tay S12                           │
│                                      │
│ Kotlin Flow                          │
│ - Ôn lại StateFlow                   │
│                                      │
│ ✓ Đã lưu trên thiết bị               │
│ ↻ Chưa đồng bộ: 2 lệnh              │
│                                      │
│ [Ảnh T3 — xem offline được]          │
│ Đang tối ưu lưu trữ ảnh trên máy     │
│                                      │
│ [Lưu]           [Hàng đợi]           │
└──────────────────────────────────────┘
~~~

UI có thể tiếp tục xem file v1 trong khi WorkManager chuyển sang v2. Nếu T3 không còn, hiển thị “Cần khôi phục/chọn lại ảnh”, **không ẩn note text** hoặc báo đã upload ảnh.

### 19.2. UI từ Room Flow, không từ WorkInfo đơn độc

~~~kotlin
val editorState: StateFlow<EditorLoadState> =
    combine(
        noteDao.observeNote(accountId, noteId),
        attachmentDao.observeForNote(accountId, noteId),
        outboxDao.observeUnresolved(accountId, noteId)
    ) { note, attachments, commands ->
        mapDomainToEditorState(
            note, attachments, commands
        )
    }.stateIn(
        viewModelScope,
        SharingStarted.WhileSubscribed(5_000),
        EditorLoadState.Loading
    )
~~~

`mapDomainToEditorState` là hàm do dự án định nghĩa. Khi DAO chưa phát note, hiển thị Loading, không lấy empty body mặc định rồi ghi đè draft. Khi session không thuộc A, repository/access gate không cho đọc A/N42 dù route có ID.

### 19.3. Tránh đọc file trên Main

Compose không `File.readBytes()` mỗi recomposition và không đẩy 1.200.000 byte vào `SavedStateHandle`. Repository/loader dùng I/O dispatcher thích hợp, memory cache có key/version rõ và đóng stream. Khi T3 đổi location, loader cần invalidate path cache cũ phù hợp; không tự xóa file v1 khi viewer còn đọc.

## 20. Ba chiều state độc lập

| Chiều | State hợp lệ | Nguồn xác nhận |
|---|---|---|
| Note local | DIRTY_BUFFER, SAVING, SAVED_LOCAL, FAILED | Room transaction |
| File T3 | LEGACY_READY, COPYING, V2_READY, NEEDS_REPAIR | DB pointer, file, SHA |
| Remote C6/C7 | QUEUED, SENDING, WAITING_AUTH, CONFLICT, ACKED | Room outbox, server ACK |

### 20.1. Một số tổ hợp đúng

- `SAVED_LOCAL + LEGACY_READY + QUEUED`: vừa nâng cấp, có thể mở ảnh v1.
- `SAVED_LOCAL + COPYING + QUEUED`: file relocation chạy, note không bị khóa.
- `SAVED_LOCAL + V2_READY + SENDING`: đã chuyển file nhưng đang upload.
- `SAVED_LOCAL + V2_READY + WAITING_AUTH`: thiếu credential A, bytes vẫn còn.
- `SAVED_LOCAL + NEEDS_REPAIR + QUEUED`: ảnh hỏng/mất, không gán ACK C7.

### 20.2. Những state sai cần bắt

- `V2_READY` khi file v2 chưa publish/hash mismatch.
- `SYNCED` dù C7 pending mà nhãn UI hứa “mọi dữ liệu đã đồng bộ”.
- `SAVED_LOCAL` khi nội dung chỉ nằm trong ViewModel, chưa commit Room.
- B active nhưng thumbnail/note của A xuất hiện.
- WorkManager Success được dùng thay ACK domain.

## 21. Lưu revision mới bằng một Room transaction

Khi user sửa tiếp A/N42 sau update, body revision7 và command C8 phải được tạo nhất quán.

~~~kotlin
suspend fun updateDraft(
    owner: String,
    noteId: String,
    newBody: String
) {
    val newCommandId = idGenerator.newCommandId()

    database.withTransaction {
        val old = noteDao.find(owner, noteId)
            ?: error("Note không tồn tại")
        val nextRevision = old.localRevision + 1

        noteDao.updateBodyAndRevision(
            owner, noteId, newBody, nextRevision
        )
        outboxDao.insertNewEdit(
            commandId = newCommandId,
            owner = owner,
            noteId = noteId,
            localRevision = nextRevision,
            bodySnapshot = newBody,
            baseServerVersion = old.baseServerVersion
        )
    }

    scheduler.ensureEnqueued(owner)
}
~~~

Đây là skeleton với các DAO/ID generator tự định nghĩa. Trong production cần bảo đảm concurrency/optimistic locking để hai nguồn không cùng tạo revision7, và `ensureEnqueued` idempotent. Nếu process chết sau DB commit nhưng trước enqueue, bootstrap reconciliation phải nhận ra C8 unresolved.

### 21.1. Không liên kết command identity với file path

C7 vẫn là lệnh upload T3 dù file đổi `attachments_v1` sang `attachments_v2`. Command payload nên mang attachmentId/checksum/owner, không phụ thuộc absolutePath. Nếu legacy payload chứa path cũ, migration phải chuyển theo quy tắc rõ và giữ stable commandId; không tạo lệnh mới làm server tưởng là một ảnh khác.

### 21.2. Thao tác xóa ảnh khi đang pending

Nếu user xóa T3 sau update trong lúc C7 còn queued, phải có tombstone/cancel/dependency policy. Không xóa file ngay rồi để Worker tiếp tục upload không còn bytes. Cần xác định nội dung nào là đã commit cục bộ và thứ tự các commands remote.

## 22. Upload ảnh trong lúc relocation chạy

C7 có thể thức khi relocation T3 đang copy từ v1 sang v2. Worker không được giữ một path stale cho đến khi đọc rồi thấy file đã bị GC.

### 22.1. Hợp đồng đọc file

1. Worker đọc metadata T3 với account A đã được xác thực.
2. Resolver lấy location đang được DB tham chiếu.
3. Mở stream theo path được validate trong app-private root.
4. Relocation/GC không xóa source khi còn reader hoặc thiếu cơ chế safe grace/lease.
5. Stream bytes/verify digest và length nếu cần; khi mismatch thì dừng upload.
6. ACK server phải gắn C7/T3/A/checksum đúng contract.

### 22.2. Không gửi file rỗng khi source thiếu

Nếu không tìm thấy v1/v2, đưa attachment vào NEEDS_REPAIR; note body và C7 vẫn được giữ. Có thể đề nghị user chọn lại ảnh, nhưng nếu bytes mới khác H3 thì không tự claim H3 đã đúng; cần cập nhật revision/command theo policy.

### 22.3. Hash không thay authorization

SHA-256 giúp kiểm file nguyên vẹn, nhưng server phải xác thực owner/token, kích thước, MIME và note access; người biết hash không có quyền đọc A/N42.

## 23. Session/notification/deep link qua nâng cấp

Sau update, có thể còn notification cũ mở A/N42 và `lastOpenedNote=A/N42` trong DataStore. Nếu user đã logout A, login B hoặc token A hết hạn, app không mở dữ liệu A bằng session B.

~~~text
Cold start từ notification:
  1. Đọc route IDs như input không tin cậy.
  2. Kiểm session hiện tại và account được phép.
  3. Nếu không có quyền A: yêu cầu login/switch account.
  4. Nếu A hợp lệ: DAO tìm A/N42 theo composite key.
  5. ViewModel đọc pending C6/C7 và T3 từ Room.
  6. Compose render đúng nội dung và nhãn.
~~~

### 23.1. DataStore migration phải idempotent

Nếu bản207 chuyển key tài khoản hoặc từ SharedPreferences sang DataStore, không xóa source trước khi commit dữ liệu mới. Khi app chết giữa chuyển đổi, lần sau phải resume an toàn. Không lưu token rõ vào logs/WorkManager Data.

### 23.2. Notification permission không là trạng thái sync

User có thể từ chối `POST_NOTIFICATIONS` trên OS áp dụng. Điều đó không cho phép xóa C6/C7 hoặc ngừng lưu local; người dùng vẫn xem pending qua UI.

## 24. Kiểm thực sự nâng từ bản người thử đang cài

Một bài capstone không thể chỉ chạy `bundletool validate` hay cài sạch app207. Cần protocol trước và sau trên cùng device với dữ liệu cũ.

~~~text
BEFORE app206:
  installedCode=206, Room schema4, package đúng.
  Account A, note N42 rev6/ACK5.
  T3 v1 size1200000, SHA H3.
  C6/C7 QUEUED, chưa có ACK.
  B/N42 có body khác.

INSTALL:
  Play testing track đang available cho tester.
  App signing/versionCode/package đủ điều kiện.
  Update đến code207 không uninstall, không pm clear.
  Xác minh installedCode=207.

AFTER:
  Room schema5 mở và giữ dữ liệu.
  File T3 vẫn đọc được qua v1/v2.
  C6/C7 còn unresolved đến ACK thật.
  Cold launch và relocation retry hoạt động.
  B không thấy A và Worker không dùng token B.
~~~

### 24.1. Lỗi cài đặt trước khi Room chạy

Nếu signing mismatch, applicationId khác, Play track chưa publish, tester chưa opt-in, hoặc đã cài versionCode cao hơn, bản207 có thể chưa cài. Ghi `INSTALL_BLOCKER` hoặc `ELIGIBILITY_BLOCKER`, không nói migration lỗi.

### 24.2. Test local bổ sung nhưng không thay Play

Exported schema tests, snapshot database và local signed APK update giúp phát hiện lỗi sớm. Nhưng `adb install -r` trên máy lab không chứng minh tester nhận đúng Play-signed release; khi mục tiêu phát hành Play, phải kiểm ít nhất đường thực.

### 24.3. Không “sửa” bằng cách đổi applicationId

Đổi package khiến Android xem như ứng dụng khác, không tự giữ Room files của app cũ. Không giải quyết signing/package mismatch bằng cách tạo app mới rồi gọi là update.

## 25. Các điều kiện thiết bị cần kiểm

| Điều kiện | Trọng tâm |
|---|---|
| Android API thấp nhất còn hỗ trợ | SQLite migrations/API guards và storage |
| Android API mới/target mới | Insets/IME, FGS/notification behavior nếu áp dụng |
| Thiếu dung lượng | Không xóa v1 khi không copy v2 được |
| Process bị kill | Resume F0–F5, không mất path hợp lệ |
| Network offline | C6/C7 vẫn pending, editor và ảnh vẫn mở |
| Network reconnect | ACK C6 rồi mới C7 theo dependency |
| Account switch | Không lộ file, note, lệnh của A cho B |
| Corrupted JPEG/URI mất quyền | NEEDS_REPAIR, không ACK giả |
| UI đọc đồng thời với file migration | Không phá stream hoặc path |
| Native libs/ABI nếu có | Kiểm riêng runtime compatibility, không quy nhầm Room |

### 25.1. OS upgrade khác app upgrade

Nâng app206→207 trên cùng OS kiểm schema/files/outbox. Nâng Android OS cùng lúc đưa thêm biến permission/background policies; tách test để quy nguyên nhân. `minSdk` và `targetSdk` không cùng nghĩa.

### 25.2. Disk pressure là case quan trọng của file migration

Với T3 1.200.000 byte, copy-and-verify có thể cần tối thiểu dung lượng tương đương một bản sao cộng overhead. Nếu dung lượng không đủ, giữ file v1, báo trạng thái phù hợp và retry khi có chỗ. Không dùng đường tắt “xóa file v1 trước để có chỗ”.

### 25.3. 16 KB memory page không phải lỗi migration

Nếu app có native libraries và chạy trên một số thiết bị có 16 KB memory pages, cần kiểm binary alignment/runtime riêng. App crash trước khi Room mở chưa đủ căn cứ để sửa SQL schema.

## 26. Đo hiệu năng lần mở đầu sau cập nhật

| Mốc | Điều cần đo |
|---|---|
| Launch app207 | First start sau install |
| Room open/migration | Thời gian schema chuyển 4→5 |
| DAO first emission | Có A/N42 và outbox |
| Compose meaningful frame | Người dùng nhìn thấy body thực |
| T3 migration | Số bytes/ảnh chuyển, lỗi/retry |
| Work reconciliation | C6/C7 được schedule đúng owner |
| Remote sync | Chỉ khi network/credential cho phép |

Không đo “mở nhanh” bằng cách xóa DB cũ hoặc trì hoãn hiển thị note vô thời hạn. Nếu có hàng nghìn ảnh, ưu tiên ảnh người dùng đang mở, batch/giới hạn concurrency và giữ legacy reader; không copy toàn bộ vào `Application.onCreate` rồi gây ANR. Perfetto/System Trace và Macrobenchmark có thể hỗ trợ khi cần, nhưng phải báo latency **cùng assertions về dữ liệu**.

## 27. Phân loại lỗi theo lớp

| Triệu chứng | Kiểm |
|---|---|
| Version207 chưa được cài | Play track/eligibility/signature/package/code |
| App crash mở DB | Missing migration, schema, encryption/SQLite |
| Note mất trên UI nhưng DB còn | Session, DAO query, Flow, Compose |
| T3 metadata còn, ảnh không đọc | File resolver, URI grant, hash/path |
| V2 publish rồi crash, DB còn v1 | Resume F3, không xóa v2 tùy tiện |
| WorkManager old Worker fail | WorkerFactory/worker class/compat bridge |
| C6/C7 biến mất | Outbox migration/cleanup/compaction |
| C7 gửi trước C6 | Dependency scheduling |
| Server nhận upload hai lần | Stable command ID/idempotency/two workers |
| ACK C6 làm UI báo hoàn tất hết | Reducer, C7 pending |
| B thấy A/N42/T3 | Account isolation/security |
| API thấp crash nhưng API cao pass | API guard/SQLite/native libs khác |

### 27.1. Quy trình điều tra

1. Xác minh update thực được cài.
2. Xác định Room open/schema migration có chạy thành công không.
3. Kiểm note/attachment/outbox identities theo owner.
4. Kiểm path v1/v2 và SHA thực, không chỉ file size.
5. Xem session/DAO/Flow và UI.
6. Xem scheduler, dependency, lost ACK và backend idempotency.
7. Sửa một vấn đề có bằng chứng rồi chạy lại.
8. Không log raw token, body ghi chú hoặc tệp cá nhân vào công cụ chia sẻ công khai.

## 28. Ma trận 80 tình huống hồi quy cho capstone

Đây là **test inventory để lựa chọn**, không phải 80 ca đã chạy. Các tình huống offline pending, server ACK, file hỏng, account B và crash F0–F7 là **fixture độc lập**; chỉ cộng dồn trạng thái theo timeline trong cùng một ca. Nếu app thật không có một tính năng, đánh dấu N/A kèm lý do thay vì tạo test giả.

| # | Điều kiện / thao tác | Bằng chứng cần có |
|---:|---|---|
| 1 | Bản206 đang cài | Xác minh installed versionCode206 |
| 2 | Bản207 đúng package | Không tạo ứng dụng khác |
| 3 | Signing path update hợp lệ | Không signature mismatch |
| 4 | Tester chưa được vào track | Ghi ELIGIBILITY_BLOCKER |
| 5 | Release207 còn draft/review | Không coi upload là cài đặt |
| 6 | Máy đã cài code208 | Không tự downgrade về 207 |
| 7 | Fresh install207 | Không xem là migration test |
| 8 | Uninstall206 rồi cài207 | Reject in-place update test |
| 9 | `pm clear` giữa hai pha | Reject vì xóa dữ liệu |
| 10 | Bản205/schema3→207/schema5 | Chạy 3→4→5 thực |
| 11 | Bản206/schema4→207/schema5 | Chạy 4→5 thực |
| 12 | Schema JSON cũ bị sửa tay | Không dùng fixture giả |
| 13 | Migration không được đăng ký | Không auto-delete DB |
| 14 | Destructive fallback bật | No-Go nếu còn offline data |
| 15 | Schema5 thêm columns | Defaults đúng cho rows cũ |
| 16 | Indices/foreign keys đổi | Schema và data validation |
| 17 | A/N42 body rev6 | Body được giữ |
| 18 | Last acknowledged rev5 | Không tự nhảy ACK lên 6 |
| 19 | Base server version18 | Không reset validator |
| 20 | A/N42 thuộc S12 | Quan hệ notebook đúng |
| 21 | B/N42 trùng noteId | Không merge hai accounts |
| 22 | Tombstone chưa sync | Không resurrect note |
| 23 | C6 NOTE_UPSERT pending | Giữ ID/owner/payload |
| 24 | C7 ATTACHMENT_UPLOAD pending | Giữ ID/T3/owner |
| 25 | C7 dependsOn C6 | Dependency được bảo toàn |
| 26 | C6 SENDING lúc update | Retry cùng ID, không ACK giả |
| 27 | C7 lost ACK | Server dedupe/reconcile |
| 28 | Worker Result.success() | Không clear pending bừa |
| 29 | T3 v1 dài 1.200.000 bytes | Byte count đúng |
| 30 | T3 SHA H3 | Hash thực của fixture trùng |
| 31 | DB pointer v1 sau Room migration | Vẫn đọc legacy file được |
| 32 | F0: crash trước copy | Resume an toàn |
| 33 | F1: temp copy dang dở | Không publish temp |
| 34 | F2: temp verified | Publish/retry an toàn |
| 35 | F3: v2 publish, DB vẫn v1 | Không xóa v1; resume switch |
| 36 | F4: DB v2, v1 còn | Read v2; cleanup an toàn |
| 37 | F5: v1 đã dọn | v2 còn hash đúng |
| 38 | F6: storage thiếu | Giữ v1, retry khi đủ chỗ |
| 39 | F7: source SHA sai | NEEDS_REPAIR, không ACK |
| 40 | Hai Worker relocate T3 | CAS DB, không xóa file đang dùng |
| 41 | UI đọc T3 khi relocation | Stream không hỏng |
| 42 | C7 upload khi relocation | Byte stream đúng/ổn định |
| 43 | File v2 cùng length nhưng khác bytes | SHA bắt được lỗi |
| 44 | RelativePath chứa traversal | Reject không mở file ngoài root |
| 45 | Legacy picker URI mất grant | Không coi URI là bytes bền |
| 46 | T3 metadata còn, file mất | Có đường recovery/reselect |
| 47 | File publish orphan | GC kiểm DB refs |
| 48 | DB commit trước enqueue, process chết | Reconcile C6/C7 |
| 49 | Worker cũ bị rename | Compat bridge/reconcile |
| 50 | Đổi unique work name | Không upload duplicate |
| 51 | Hai sync Workers chạy | Lease/idempotency an toàn |
| 52 | Network mất giữa gửi C6 | Giữ unresolved |
| 53 | Server ACK C6 | Chỉ C6 được ACK |
| 54 | Server ACK C7 | Chỉ khi đó mới clear ảnh pending |
| 55 | C7 chạy trước C6 | Dependency ngăn upload sớm |
| 56 | Server trả conflict 409/412 | Không overwrite local |
| 57 | Token A hết hạn | WAITING_AUTH, giữ dữ liệu |
| 58 | B active, C6 của A pending | Không gửi token B |
| 59 | B mở N42 | Chỉ thấy B/N42 |
| 60 | Deep link A/N42 khi B active | Session gate |
| 61 | DataStore key thay đổi | Migration idempotent |
| 62 | Encryption key unavailable | Không auto-drop encrypted DB |
| 63 | DAO chưa phát NoteUiState | Loading, không save body rỗng |
| 64 | T3 relocating | UI vẫn đọc v1/v2 |
| 65 | UI báo “Đã lưu trên thiết bị” | Có Room commit |
| 66 | UI báo “Đã upload ảnh” | Có ACK C7 thật |
| 67 | User sửa rev7/C8 khi C6 gửi | Giữ rev7 |
| 68 | ACK C6 đến sau C8 | C8 vẫn pending |
| 69 | User xóa T3 khi C7 pending | Tombstone/cancel đúng |
| 70 | Process kill trước autosave commit | Test save-before-kill riêng |
| 71 | API26 update | SQLite/API guards đúng |
| 72 | API35 target35 | Insets/permissions/FGS khi áp dụng |
| 73 | Native libs trên máy 16 KB pages | Test native compatibility riêng |
| 74 | 3.000 ảnh legacy | Batch migration, không ANR |
| 75 | First launch latency tốt | Có assertions dữ liệu kèm |
| 76 | Local update pass, Play chưa test | Report đúng phạm vi |
| 77 | Pre-launch report xanh | Không thay old-data tests |
| 78 | Mất note/owner/command | P0, No-Go |
| 79 | Bản lỗi đã tới tester | Forward fix, không hứa downgrade |
| 80 | Mở rộng release207 | Có evidence I1–I8 |

### 28.1. Các tầng kiểm chứng

| Nhóm | Hàng tương ứng | Công cụ / evidence |
|---|---|---|
| Artifact/installer | 1–9 | PackageManager, Play testing track, signing |
| Room | 10–28 | Exported schema, MigrationTestHelper, DAO |
| Filesystem | 29–47 | Crash injector F0–F7, SHA, storage pressure |
| Worker/backend | 48–56 | Fake HTTP, scheduler, idempotency |
| Session/security | 57–62 | Auth, owner DAO, deep link |
| UI/concurrency | 63–70 | Compose tests, read/write races |
| Devices/release gate | 71–80 | Emulator, device, performance, QA reports |

Không dùng một **test tổng hợp duy nhất** để thay tất cả các câu hỏi: nếu fail, phải biết lỗi ở installer, Room, filesystem, WorkManager hay UI. Với mỗi kết quả PASS, ghi version nguồn/đích, OS API, fixture, assertions, artifact test và người xác nhận. Một ca chưa chạy là NOT_RUN, không phải PASS.

## 29. Bài thực hành capstone: tám tình huống độc lập

**Dữ liệu gốc:** app206/schema4 chứa A/S12/N42 localRev6/ACK5, baseServerVersion18; C6 NOTE_UPSERT và C7 ATTACHMENT_UPLOAD đều chưa ACK; C7 phụ thuộc C6. T3 thuộc A/N42, đã có blob v1 1.200.000 byte, SHA-256 ký hiệu H3. B/N42 có body khác A. Bản207/schema5 chuyển blob sang v2 theo giao thức copy/verify/publish/DB switch/cleanup. **Mỗi ca A–H bắt đầu fixture mới**, trừ timeline T0–Tn trong chính ca đó.

### Ca A — In-place update qua Play

~~~text
T0: Tester T1 có app206 Play-signed, schema4.
T1: A/N42 rev6/ACK5, T3 xem offline, C6/C7 pending.
T2: Tester opt in; release207 available đúng track.
T3: Play update cùng app ID, không clear app data.
T4: App207 mở database/schema5 và màn editor.

Yêu cầu:
  Nêu ít nhất ba bằng chứng trước và ba bằng chứng sau.
  Phân biệt install PASS, data PASS, UX PASS.
~~~

### Ca B — Di chuyển sai thứ tự

~~~text
T0: Room đã thêm storageVersion=1 cho T3.
T1: Code xóa blob v1 trước khi DB đổi sang v2.
T2: Process chết ngay sau T1.

Yêu cầu:
  Chỉ ra bất biến bị đe dọa.
  Viết thứ tự chuyển file đúng.
  File nào phải còn để resume?
~~~

### Ca C — Crash sau v2 publish

~~~text
T0: v1 hash H3.
T1: Copy verified + publish v2 hợp lệ.
T2: DB vẫn storageVersion1 và trỏ v1.
T3: Process chết.

Yêu cầu:
  UI sau restart đọc từ đâu?
  Có thể xóa v1 ngay không?
  Resume Worker thế nào?
~~~

### Ca D — Hết dung lượng khi copy

~~~text
T0: T3 v1 hợp lệ.
T1: Không đủ chỗ cho bản sao 1.200.000 byte.
T2: Copy lỗi ENOSPC.

Yêu cầu:
  File và DB giữ trạng thái gì?
  UI cần nói gì?
  Vì sao không xóa v1 để lấy chỗ?
~~~

### Ca E — Chỉ C6 được ACK

~~~text
T0: C6/C7 cùng QUEUED, C7 dependsOn=C6.
T1: Network trở lại; server ACK C6.
T2: C7 vẫn chưa upload.

Yêu cầu:
  Còn mấy pending commands?
  UI có được hiển thị tất cả đã đồng bộ không?
  Khi nào C7 có thể gửi?
~~~

### Ca F — ACK thất lạc qua phiên bản

~~~text
T0: App206 gửi C7, server đã commit.
T1: Response ACK thất lạc.
T2: App207 cài, Worker cũ không load được.
T3: Reconciliation scheduler thấy C7 unresolved.

Yêu cầu:
  Có đổi commandId không?
  Server phải có contract gì?
  WorkInfo Success có đủ để nói uploaded không?
~~~

### Ca G — Revision7 đến sau C6

~~~text
T0: C6 rev6 đang gửi; C7 chờ.
T1: User sửa tiếp, tạo rev7/C8.
T2: Server ACK C6.

Yêu cầu:
  ACK floor tiến tới đâu?
  Có xóa C8 được không?
  UI pending còn đúng không?
~~~

### Ca H — Session B nhận link cũ của A

~~~text
T0: A có T3/C6/C7 chưa đồng bộ.
T1: User logout A, login B.
T2: App update206→207.
T3: Notification cũ mở A/N42.

Yêu cầu:
  UI có được render note/ảnh của A không?
  Worker có dùng token B gửi A commands không?
  Kiểm quyền tại những lớp nào?
~~~

### 29.1. Hướng tự đối chiếu

| Ca | Kết luận |
|---|---|
| A | Trước: version206/schema4 + body/hash/commands; sau: version207/schema5 + dữ liệu/UX đúng; ba PASS riêng |
| B | Đe dọa I2/I5; copy temp, verify SHA, publish v2, DB CAS, cleanup v1 sau |
| C | DB trỏ v1 nên đọc v1; Worker verify v2 rồi switch DB an toàn, không xóa v1 trước |
| D | Giữ v1, DB version1, trạng thái pending/retry; báo thiếu dung lượng, không claim v2 READY |
| E | Còn **1** pending C7; không SYNCED toàn bộ; gửi C7 khi note remote/dependency hợp lệ |
| F | Giữ C7 và owner A, server dedupe/idempotent ACK; WorkInfo Success không là ACK |
| G | ACK floor tối đa lên **6** theo policy; rev7/C8 còn, UI pending |
| H | Không render A cho B, không dùng token B; kiểm session/repository/DAO/backend và file authorization |

### 29.2. Bảng trạng thái mở rộng

Hãy tự ghi trước/sau cho `installedCode`, `dbSchema`, `noteLocalRev`, `noteAckRev`, `blobStorageVersion`, `blobHashOK`, `C6State`, `C7State`, `activeAccount`, `uiBadge`. Ví dụ ca E ngay sau C6 ACK: C6=ACKED, C7=QUEUED, badge vẫn chưa SYNCED toàn bộ. Không dùng kết quả ca E để thay initial state ca A.

### 29.3. Tiêu chí đạt

Người học phải chứng minh T3 có bytes bền hoặc lỗi khôi phục minh bạch qua F0–F7; command giữ identity và dependency; A/B không lẫn; update là **in-place**; UI không gộp “đã lưu local”, “đã chuyển file” và “đã upload” thành một Boolean.

## 30. Tổ chức test harness theo những ranh giới thật

Capstone có nhiều trạng thái phải giữ, nên mỗi test cần đo đúng ranh giới trách nhiệm. Một test vừa cài APK, copy hàng nghìn ảnh, gửi backend và assert UI sẽ khó xác định nguồn lỗi nếu thất bại.

~~~mermaid
flowchart TD
    A["Schema exports & DB fixtures v3/v4"] --> B["Room migration 3→5, 4→5"]
    B --> C["DAO & account-scoped data assertions"]
    C --> D["Attachment relocation: crash F0–F7"]
    D --> E["WorkManager + mock server/idempotency"]
    E --> F["Compose state & UI tests"]
    F --> G["Full in-place update app206→207"]
    G --> H["Play tester update trên thiết bị"]
    H --> I{"Đạt tất cả P0 invariants?"}
    I -->|Không| J["No-Go / fix"]
    I -->|Có| K["Release review & monitoring"]
~~~

### 30.1. Bảng phân lớp

| Lớp | Điều chứng minh | Giới hạn |
|---|---|---|
| JVM unit | State reducer, phụ thuộc C6→C7, ACK order | Không có Android filesystem/Play thật |
| Room MigrationTestHelper | Schema + rows chuyển đúng | Không tự copy blob T3 |
| Repository integration | DAO/Flow/transaction/owner | Không chứng minh Play package update |
| AttachmentStore tests | SHA/copy/publish/CAS/GC/crash | Phải có filesystem tương ứng |
| WorkManager test | Worker logic/constraints/retry | Không thay mọi scheduler OS |
| Fake backend | Lost ACK, idempotency, conflict | Không thay toàn bộ auth production |
| Compose UI | Màn Loading/local pending/attachment | Không thay file integrity test |
| Device/instrumentation | Cold launch, URI, process death | Cần hai pha khi thay APK |
| Play testing track | Tester nhận update hợp lệ | Cần kiểm domain data sau khi cài |

### 30.2. Harness hai pha cài đặt

~~~text
PHASE BEFORE — binary206:
  installedCode206, schema4.
  Seed/commit A/N42 rev6/ACK5.
  T3 v1 size1200000/SHA H3, mở offline được.
  C6 và C7 pending; B/N42 riêng.

INSTALL:
  Cập nhật qua Play track hoặc local signature path hợp lệ.
  Không uninstall hoặc pm clear.
  Xác minh installedCode207.

PHASE AFTER — binary207:
  Room schema5 mở đúng.
  A/N42/T3/C6/C7 giữ đúng owner/identity.
  File v1/v2 có đường đọc và relocation retry.
  UI hiển thị hai lệnh pending khi offline.
  Cold restart rồi thử reconnect/ACK/account B.
~~~

Một instrumentation test đang chạy bên trong app206 có thể bị dừng khi package bị thay thế. Dùng external runner hoặc kiểm thủ công có protocol **trước/sau**; không giả định một JUnit method có thể tiếp tục bình thường sau install.

### 30.3. Crash injection theo checkpoint

~~~kotlin
interface RelocationCheckpoint {
    suspend fun reached(stage: String)
}

class NoOpCheckpoint : RelocationCheckpoint {
    override suspend fun reached(stage: String) = Unit
}
~~~

Trong test, injector có thể ném exception tại bước copy/verify/publish/DB switch; để mô phỏng **process death thật** cần external harness kết thúc process rồi khởi động lại. Hai cách bổ sung nhau, không đồng nhất coroutine cancel với mọi kiểu OS kill.

### 30.4. Assertions bắt buộc sau F0–F6

Sau mỗi crash/restart:
- DB còn A/N42, T3, C6/C7 cùng owner và revision.
- Có ít nhất một blob hợp lệ đang được resolver truy cập, hoặc cơ chế retry từ nguồn còn đúng.
- DB không trỏ duy nhất tới file temp chưa hoàn tất.
- Không ACK C6/C7 nếu server chưa xác nhận.
- B không đọc được A/T3.
- Cleanup không xóa file còn được DB hoặc reader tham chiếu.

Với F7 vốn đã corruption, **đạt** nghĩa là phát hiện lỗi, báo NEEDS_REPAIR và không phá thêm bản nháp, không phải tạo được SHA H3 từ bytes không còn.

## 31. Những lỗi thiết kế thường gặp

### 31.1. “Room mở được nên data an toàn”

Schema validation không chứng minh owner/body/outbox đúng. Migration có thể vẫn làm mất C7 hoặc gán ACK giả. Cần data assertions.

### 31.2. “Copy xong thì xóa v1 ngay”

Chưa đủ. Phải verify SHA, publish v2 hoàn chỉnh, chuyển DB pointer có điều kiện và kiểm không còn reader/reference trước cleanup.

### 31.3. “Hết dung lượng thì xóa v1 lấy chỗ”

Nếu v1 là bản hợp lệ duy nhất, đây là mất dữ liệu. Giữ v1 và retry khi đủ chỗ, hoặc thiết kế journal/recovery nâng cao được chứng minh; không tự áp dụng move phá nguồn.

### 31.4. “Size đúng nghĩa là bytes đúng”

Hai file cùng size có thể khác nội dung. SHA-256 từ bytes thực là kiểm tra riêng, không thay owner authorization.

### 31.5. “Lưu URI từ picker là đã lưu ảnh offline”

Grant có thể không còn; nếu app hứa bền, phải copy bytes hoặc persist URI grant khi hợp đồng provider cho phép. Khi quyền mất, báo cần chọn lại, không giả vờ uploaded.

### 31.6. “WorkManager Success là lệnh đã ACK”

Success chỉ kết thúc một lượt work. C6/C7 domain state phải được cập nhật khi server xác nhận; nếu C7 còn pending, UI vẫn có trạng thái cần đồng bộ.

### 31.7. “Đổi tên Worker nghĩa là bỏ hết work cũ”

Room outbox vẫn phải được giữ và reconcile. Không can thiệp WorkManager internal SQLite theo cách không được thư viện hỗ trợ.

### 31.8. “Unique work name là exactly-once”

Tên unique không giải quyết lost ACK, hai tên cũ/mới hoặc nhiều workers. Stable command IDs và server idempotency/lease là cần thiết.

### 31.9. “B đang login, cứ gửi mọi lệnh bằng token B”

Đó là lỗi bảo mật nếu C6/C7 thuộc A. WAITING_AUTH hoặc policy cho A, không tự chuyển owner.

### 31.10. “onDestroy sẽ lưu nháp trước khi update”

Không bảo đảm callback được gọi trong mọi kiểu process death; chỉ nói SAVED_LOCAL sau Room commit hợp lệ.

### 31.11. “Cài sạch app207 đủ kiểm nâng cấp”

Không. Fresh install không có schema4, file v1 hoặc WorkManager work persisted.

### 31.12. “Destructive fallback là cách sửa crash migration”

Không được với draft offline chưa ACK. Cần migration đúng và recovery, không xóa user data để đổi lấy màn khởi động thành công.

### 31.13. “Preview ảnh xuất hiện nghĩa là server đã nhận”

Preview chỉ chứng minh có thể đọc local v1/v2; ACK C7 là điều kiện riêng.

## 32. Go/No-Go trước mở rộng release

### 32.1. Những blocker P0

- Mất note A/N42 hoặc outbox C6/C7 trên đường nâng cấp vẫn còn tester.
- Room migration 3→5 hoặc 4→5 lỗi với schema nguồn được hỗ trợ.
- File T3 nguồn hợp lệ bị xóa/hỏng vì relocation/cleanup.
- DB trỏ v2 chưa publish/verify; app báo file khả dụng sai.
- A/B bị lẫn dữ liệu, URI/path bị mở trái quyền hoặc Worker gửi dưới token B.
- C6/C7 được ACK giả, ACK rev6 xóa rev7 hoặc server xử lý lệnh trùng không có phương án.
- Bản207 không cài/start trên thiết bị thuộc phạm vi hỗ trợ.
- Lỗi file/crash F0–F6 không có đường resume và để mất nguồn bytes duy nhất.

### 32.2. Các cổng phê duyệt

| Cổng | Điều cần PASS |
|---|---|
| G1 Artifact | Package, signing, versionCode, target policy |
| G2 Database | Schema migration và data owner/revision đúng |
| G3 Files | v1/v2 resolver, hash, F0–F7, cleanup |
| G4 Outbox | C6/C7 identity, dependency, retry/ACK |
| G5 Security | Session, DAO, Worker, backend auth |
| G6 UX | Compose phản ánh local/attachment/remote state |
| G7 Play | Tester nhận update đúng qua track hợp lệ |
| G8 Operations | Monitoring, incident response, forward fix |

Nếu một P0 chưa đạt, **No-Go** dù Play Console đã chấp nhận AAB. Những lỗi UX nhỏ/performance cần phân loại và có owner; không lấy chúng làm lý do bỏ qua mất dữ liệu.

### 32.3. Rollback không tự hoàn nguyên DB/files

Khi app207 đã mở schema5 hoặc chuyển file v2, binary206 có thể không đọc được dữ liệu mới; Play/Android cũng có hạn chế downgrade version/signing. Cần chuẩn bị **forward fix** (ví dụ app208) và recovery, không hứa cài lại app206 sẽ an toàn.

## 33. Checklist nghiệm thu capstone

### 33.1. Phiên bản và Room

- [ ] Đã xác minh app206/schema4 và app205/schema3 trên các nguồn còn hỗ trợ.
- [ ] App207 cùng applicationId/signing path, versionCode hợp lệ.
- [ ] Không uninstall/clear data trong in-place update.
- [ ] Room migration 3→4→5 và 4→5 có schema fixtures thật.
- [ ] Không bật destructive fallback để che thiếu migration.
- [ ] A/S12/N42 body rev6/ACK5/baseVersion18 còn nguyên.
- [ ] C6/C7 giữ ID, owner, payload, dependency và trạng thái unresolved.
- [ ] B/N42 không bị merge vào A/N42.
- [ ] Tombstones/indices/foreign keys còn đúng nếu sản phẩm dùng.

### 33.2. File đính kèm

- [ ] T3 v1 có 1.200.000 byte, hash fixture được tính thực.
- [ ] Legacy reader xem được ảnh khi file chưa chuyển.
- [ ] Copy dùng temp file, verify hash/length, publish đích hoàn chỉnh.
- [ ] DB CAS switch theo identity/location/version cũ.
- [ ] GC v1 chỉ sau khi không còn DB ref/reader.
- [ ] F0–F6 crash/retry không mất bản blob hợp lệ.
- [ ] F7 source corruption dẫn NEEDS_REPAIR, không ACK giả.
- [ ] Disk full giữ v1 và có đường phục hồi.
- [ ] T3 không thể được đọc trái owner/qua path traversal.
- [ ] UI preview/upload đồng thời relocation không hỏng.
- [ ] URI provider mất quyền có trạng thái khôi phục trung thực.

### 33.3. Đồng bộ và UI

- [ ] WorkManager cũ có compat bridge hoặc reconciliation.
- [ ] Commit DB trước enqueue có thể reschedule sau process death.
- [ ] Hai Workers không tạo duplicate commands.
- [ ] C7 chờ C6 đúng nghiệp vụ.
- [ ] Lost ACK retry dùng stable command ID.
- [ ] WAITING_AUTH đúng owner, không dùng token B cho A.
- [ ] ACK rev6 không clear rev7/C8.
- [ ] Compose đọc Room thay vì đặt SYNCED mặc định.
- [ ] UI phân biệt “Lưu local”, “Ảnh khả dụng”, “Đồng bộ”.
- [ ] Cold launch thứ hai vẫn mở A/N42/T3 và status đúng.
- [ ] Có test Back khi edit chưa commit, không mất chữ theo policy.

### 33.4. Thiết bị, phát hành, quyền riêng tư

- [ ] Đã test OS thấp nhất và OS mới đại diện.
- [ ] Đã kiểm Play testing-track update nếu phát hành qua Play.
- [ ] Không nhầm fresh install với in-place update.
- [ ] Có kết quả hiệu năng first launch kèm data correctness.
- [ ] Không có note body/token/private URI trong log/telemetry.
- [ ] Chính sách Play hiện hành và form data/privacy đã được rà soát.
- [ ] Không còn P0; có owner Go/No-Go và kế hoạch forward fix.
- [ ] Các test PASS/FAIL/NOT_RUN/N/A có bằng chứng và run ID.

## 34. Báo cáo bàn giao capstone cho nhóm phát hành

Báo cáo cần giúp người duyệt biết **bản nào đã cài, đã kiểm dữ liệu nào, ở đâu, bằng cách nào và còn rủi ro gì**. Mẫu dưới dùng trạng thái `NOT_RUN` hoặc `NOT_VERIFIED` vì bài này **không thực sự chạy test hay upload Play**.

~~~text
CAPSTONE RELEASE VALIDATION — EXAMPLE

ARTIFACT:
  App: StudyNotes / com.example.studynotes
  Source: 206 / schema4 / file layout v1
  Target: 207 / schema5 / file layout v2
  Extra path: 205 / schema3 -> 207 / schema5
  Source commit / artifact SHA: <actual values>
  Device OS / model / ABI: <actual values>
  Install path: <Play internal test or local-signed update>
  Installed versionCode verified: NOT_VERIFIED

TEST FIXTURE:
  A/S12/N42
  localRevision=6 / lastAckedRevision=5
  baseServerVersion=18
  T3 attachment: 1200000 bytes, SHA marker H3
  C6 NOTE_UPSERT QUEUED
  C7 ATTACHMENT_UPLOAD QUEUED, dependsOn=C6
  B/N42 separate
  Network: offline during initial assertions

DATA ASSERTIONS:
  Room migration 4→5: NOT_RUN
  Room migration 3→5: NOT_RUN
  Note body/owner/ACK preserved: NOT_RUN
  T3 file bytes/hash before and after: NOT_RUN
  DB pointer v1/v2 consistency: NOT_RUN
  F0–F7 crash recovery: NOT_RUN
  WorkManager persisted-work compatibility: NOT_RUN
  C6→C7 dependency and ACK: NOT_RUN
  Lost ACK and idempotency: NOT_RUN
  Local rev7/C8 race: NOT_RUN
  A/B security isolation: NOT_RUN
  Compose pending/upload UI: NOT_RUN
  Cold restart + network reconnect: NOT_RUN

BLOCKERS:
  <record actual issues and risk owners>

DECISION:
  NO-GO pending mandatory verification.
~~~

### 34.1. Một PASS cần evidence đúng loại

- Room: DB/schema fixture, SQL assertions và DAO results.
- File: SHA-256 **thực** từ bytes, size và current pointer.
- Outbox: command ID, owner, dependency và server result trong fake backend.
- Play: track/release state, installed versionCode và signing path.
- UI: screenshot/semantics/interaction trên thiết bị QA, không lấy note thật.
- Crash: checkpoint F0–F7, state sau cold restart và kết quả retry.

**H3** ở bài là ký hiệu chứ không phải digest 64 ký tự hex, nên trong test thật cần tính/ghi hash thực hoặc so với fixture digest đã biết. Không đưa dữ liệu người dùng ngoài phạm vi đã cho phép vào báo cáo.

### 34.2. Định nghĩa mức tin cậy

`LOCAL_VALIDATED` nghĩa là test Room/files/WorkManager chạy trên lab. `PLAY_UPDATE_VALIDATED` nghĩa là có bằng chứng tester nhận/cài từ Play. `RELEASE_READY` cần các cổng G1–G8 và owner duyệt. Không gán cấp sau chỉ vì cấp trước pass.

### 34.3. Khi phát hiện dữ liệu legacy đã hỏng

Cần phân biệt file T3 đã sai hash **trước update** và file mất **do update**. Với nguồn đã hỏng, khả năng sửa có thể phụ thuộc máy chủ/backup/user reselect; app207 không được xóa thêm dữ liệu hoặc ghi đè bản nháp. Báo hạn chế phục hồi trung thực và theo chính sách privacy/support.

## 35. Câu hỏi đánh giá thiết kế mở rộng

### 35.1. Lazy hay eager file migration?

- **Lazy/on-access** cho phép người dùng mở ghi chú sớm, chuyển T3 khi cần; đòi legacy reader và kiểm concurrency.
- **Eager/batch** có thể đơn giản hóa trạng thái sau một thời gian nhưng cần thêm storage/I/O và phải không khóa startup lâu.

Với hàng nghìn attachments, nhiều sản phẩm nên mở DB trước, dùng resolver tương thích và migrate theo batch có thể resume. Tuy nhiên lựa chọn phải dựa trên SLA, dung lượng, quyền truy cập, pin và nhu cầu sản phẩm; không có giải pháp đúng cho mọi app.

### 35.2. Có cần WorkManager cho chuyển file không?

Một file nhỏ mới được chọn có thể copy trong coroutine I/O được quản lý bởi use case và chỉ báo thành công sau commit. Hàng nghìn file legacy cần bền qua process death có thể dùng WorkManager. Dù chọn gì, **protocol temp/verify/publish/DB switch/cleanup** mới đảm bảo không mất dữ liệu, không phải chỉ tên scheduler.

### 35.3. Nếu thiếu chỗ cho hai bản file?

Có thể thiết kế journal/rollback nâng cao để tránh double-space nhưng phức tạp và phải chứng minh sau crash không mất bytes. Với capstone này, chính sách an toàn là **giữ v1 và báo cần dung lượng**, không di chuyển phá nguồn.

### 35.4. Nếu backend không hỗ trợ idempotency?

Client giữ command ID cố định và hạn chế parallel workers vẫn chưa loại trừ tình huống server đã commit nhưng ACK thất lạc. Phải báo **khoảng trống backend contract** và thiết kế endpoint idempotent/lookup/reconciliation phù hợp, không tuyên bố “exactly once” chỉ nhờ WorkManager.

### 35.5. Nếu token A không còn hợp lệ?

Không dùng token B để gửi C6/C7. Có thể giữ queue trong WAITING_AUTH và yêu cầu người dùng xác thực lại A theo policy, đồng thời bảo vệ cache offline. Nếu tài khoản A bị xóa/thu hồi, cần quy trình privacy/retention riêng thay vì tự gán quyền cho B.

### 35.6. Tại sao phải kiểm UI cùng dữ liệu?

Một database bảo toàn đúng nhưng ViewModel lọc sai owner hoặc UI hiển thị SYNCED giả vẫn làm người học hiểu sai và có thể gây mất thêm bản nháp. Một màn nhìn đúng vì giữ cache RAM nhưng Room đã mất dữ liệu cũng sẽ fail sau restart. Capstone phải kiểm **domain state, file integrity và trải nghiệm người dùng** như một hợp đồng liên tục.

## 36. Tài liệu tham khảo chính thức

Các trang dưới là điểm tra cứu kỹ thuật, không thay việc kiểm phiên bản AndroidX/Room/AGP đang dùng hoặc chính sách Google Play tại thời điểm phát hành.

- [Android Developers — Save data in Room](https://developer.android.com/training/data-storage/room): entity, DAO, SQLite và Flow.
- [Android Developers — Migrate Room databases](https://developer.android.com/training/data-storage/room/migrating-db-versions): exported schemas, defaults và migration.
- [Android Developers — Test Room databases](https://developer.android.com/training/data-storage/room/testing-db): MigrationTestHelper, DAO/data assertions.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room source of truth và sync.
- [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore): lưu trạng thái và chuyển preference.
- [Android Developers — Save UI state](https://developer.android.com/topic/libraries/architecture/saving-states): phân biệt transient/persistent.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): durable work, constraints và retry.
- [Android Developers — Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent-testing): worker/test driver.
- [Android Developers — Android Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker): URI grants và chọn ảnh.
- [Android Developers — App-specific storage](https://developer.android.com/training/data-storage/app-specific): private file storage.
- [Android Developers — Secure file sharing](https://developer.android.com/training/secure-file-sharing): FileProvider/URI permissions.
- [Android Developers — Android Keystore](https://developer.android.com/privacy-and-security/keystore): key protection.
- [Android Developers — Compose UI testing](https://developer.android.com/develop/ui/compose/testing): semantics/assertions.
- [Android Developers — Navigation Compose](https://developer.android.com/develop/ui/compose/navigation): route IDs và back stack.
- [Android Developers — System tracing](https://developer.android.com/topic/performance/tracing): đo performance/first launch.
- [Android Developers — Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): đo hành trình trên thiết bị.
- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing): Play App Signing và đường cập nhật.
- [Android Developers — Android App Bundle](https://developer.android.com/guide/app-bundle): upload và phân phối.
- [Google Play Console Help](https://support.google.com/googleplay/android-developer/): testing track và release states.
- [Google Play Console](https://play.google.com/console/): kiểm bản thực được phát.
- [Google Play — Target API requirements](https://support.google.com/googleplay/android-developer/answer/11926878): chính sách target hiện hành.
- [Google Play Policy Center](https://play.google.com/about/developer-content-policy/): yêu cầu app content và privacy.

**Ghi nhớ:** nâng cấp sổ tay offline-first là **một chuỗi chuyển trạng thái phải bảo toàn**, không chỉ thay schema Room. Hãy bắt đầu từ phiên bản **thực sự đang cài** của người thử; giữ A/N42 rev6/ACK5, T3 đã được kiểm hash, C6/C7 pending đúng owner và dependency. Tách Room migration khỏi sao chép file và HTTP sync; chỉ chuyển DB pointer sau khi file v2 đã verify/publish, chỉ dọn v1 khi an toàn và chỉ báo SYNCED sau ACK đúng lệnh. Bản capstone được coi là đạt khi người học có thể **mở lại ghi chú và ảnh ngoại tuyến, tiếp tục chỉnh sửa, phục hồi sau crash và đồng bộ an toàn mà không mất dữ liệu hoặc lẫn tài khoản**.





