# Kiểm thử database hỏng, đầy dung lượng và migration thất bại

Ứng dụng di động lưu những thứ người dùng khó tạo lại: biên bản hiện trường, ghi chú chưa đồng bộ, ảnh vừa chụp, trạng thái upload và các thao tác đang chờ gửi lên máy chủ. Một cơ sở dữ liệu có thể đọc bình thường trong hàng nghìn lần chạy, nhưng chỉ một lần thiếu dung lượng khi tạo WAL, một file bị hỏng, hoặc nâng cấp schema thất bại cũng đủ khiến ứng dụng không mở được, hiện danh sách rỗng hoặc báo “Đã lưu” trong khi giao dịch chưa thành công.

Chất lượng lưu trữ không được đánh giá chỉ bằng happy path **INSERT → SELECT**. **Kiểm thử lỗi lưu trữ** cần chứng minh: (1) lỗi được phát hiện và phân loại đúng; (2) dữ liệu đã xác nhận lưu được bảo vệ, dữ liệu chưa commit không bị báo thành công; và (3) có đường khôi phục an toàn khi người dùng offline hoặc tiến trình bị hệ điều hành kết thúc.

Bài thuộc chương **Lưu trữ cục bộ** của module **MOBILE_APPLICATION_DEVELOPMENT**, trong phạm vi thiết kế, kiểm thử, phát hành ứng dụng Android/iOS, sử dụng SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời cân nhắc giải pháp đa nền tảng. Ví dụ xuyên suốt là **FieldNotes**: kỹ thuật viên tạo phiếu, chụp ảnh, nhấn **Lưu trên thiết bị** và đồng bộ khi có mạng. Trọng tâm là **phương pháp thử nghiệm, hợp đồng dữ liệu và xử lý lỗi an toàn**, không chỉ cách mở SQLite.

> **Giới hạn an toàn:** mọi thao tác cố ý làm hỏng file, ép disk full hoặc migration lỗi chỉ chạy trên **bản sao dữ liệu giả trong emulator/simulator hay môi trường kiểm thử cô lập**. Không sửa database đang dùng của người thật, không lấp đầy ổ đĩa dùng chung, không tự xóa dữ liệu để mô phỏng recovery. Các đoạn mã minh họa cần tích hợp theo phiên bản Room/SQLite, Core Data/SwiftData, Android/iOS SDK của dự án. Những test được mô tả là **kịch bản và kỳ vọng**, không phải kết quả đã chạy.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **corruption**, **SQLITE_FULL/ENOSPC**, **I/O/permission**, **schema mismatch**, **migration failure** và lỗi dữ liệu nghiệp vụ.
2. Giải thích transaction/WAL, thời điểm trước commit, trong commit, sau commit và cơ chế kiểm chứng sau khi mở lại.
3. Xây **fixture chuẩn**, kiểm ID, nội dung, version, foreign keys, outbox, attachments và tình trạng quyền tài khoản.
4. Thiết kế **fault injection** từ unit test, database integration đến môi trường gần với lỗi storage thật.
5. Kiểm thử database không mở được **mà không tự thay thế bằng database rỗng**.
6. Kiểm thử hết dung lượng trước/trong/sau transaction, bao gồm file ảnh, WAL/temp file và checkpoint.
7. Kiểm thử migration thành công, rollback và thất bại giữa chừng trên **Android Room** và **iOS Core Data/SwiftData**.
8. Phân biệt **schema engine hợp lệ** với **dữ liệu nghiệp vụ còn đúng**.
9. Đề xuất UX phục hồi, phân loại severity, bảo mật log/backup và phương án hỗ trợ người dùng.
10. Thiết lập ma trận test có expected/observed, nguồn bằng chứng và release gates.

## 2. Không phải lỗi đọc nào cũng là database hỏng

| Nhóm | Biểu hiện | Nguyên nhân có thể | Cách chẩn đoán |
|---|---|---|---|
| **Corrupt/not a database** | SQLite không đọc page/header/index | File lỗi, hỏng cấu trúc, file không phải SQLite | Engine error, integrity check trên bản sao |
| **Storage full/quota** | Không ghi được, tạo WAL/temp file thất bại | Hết dung lượng, quota, allocation | SQLITE_FULL, filesystem capacity |
| **I/O hoặc permission** | Không mở/đọc/ghi được | File protection, quyền OS, I/O error | SQLITE_IOERR/READONLY/CANTOPEN và ngữ cảnh |
| **Busy/locked** | Transaction chờ khóa | Nhiều connections/processes, transaction dài | SQLITE_BUSY/LOCKED, contention traces |
| **Migration/schema** | Không mở được sau update app | Thiếu đường migration, SQL lỗi, schema mismatch | Version history, migration logs, schema validation |
| **Dữ liệu sai ngữ nghĩa** | SQL đọc được nhưng phiếu/outbox sai | Record cũ, codec lỗi, quan hệ sai | Domain invariants, kiểm dữ liệu |
| **Encryption/key** | Store không giải mã được | Key không có, key rotation, logout | Keystore/Keychain state và quyền |
| **Logic/cache/UI** | UI rỗng dù DB có bản ghi | Filter/scope sai, cache cũ | Query, account, source of truth |

### 2.1. Các mã lỗi SQLite cần nhận diện

- **SQLITE_CORRUPT:** engine phát hiện database có cấu trúc không nhất quán.
- **SQLITE_NOTADB:** file không có định dạng SQLite hợp lệ.
- **SQLITE_FULL:** hết dung lượng có thể cấp cho thao tác SQLite.
- **SQLITE_IOERR:** lỗi I/O; extended codes có thể bổ sung chi tiết.
- **SQLITE_READONLY:** không được phép ghi vào database hoặc file liên quan.
- **SQLITE_BUSY / SQLITE_LOCKED:** tranh chấp khóa, không phải corruption.
- **SQLITE_CONSTRAINT:** vi phạm ràng buộc dữ liệu, không đồng nghĩa disk full.
- **SQLITE_CANTOPEN:** không mở được file; kiểm path, permission, file protection, quota.

Ở Android, exception có thể đến từ Android framework SQLite hoặc driver AndroidX SQLite tùy cấu hình Room. Trên iOS Core Data, framework có thể bọc lỗi SQLite thành NSError của persistent store/migration. **Đừng chỉ kiểm substring của exception.message** rồi kết luận chắc chắn thiết bị hỏng. Tầng repository chuyển lỗi thành **domain error phân loại** và giữ nguyên nguyên nhân gốc trong log được kiểm soát.

### 2.2. Retry không phải biện pháp chung

| Lỗi | Retry ngay có hợp lý? | Cần làm trước |
|---|---|---|
| SQLITE_BUSY do khóa ngắn | Có thể, với backoff và giới hạn | Kiểm contention |
| Network offline khi sync | Retry khi mạng phù hợp | Giữ outbox |
| SQLITE_FULL | Không spam retry | Giải phóng dung lượng có kiểm soát |
| SQLITE_CORRUPT | Không retry vòng lặp | Cô lập, bảo vệ bản gốc, recovery |
| Thiếu migration | Không giúp bằng retry mạng | Sửa schema path |
| Key/permission không sẵn | Chỉ khi điều kiện thay đổi | Unlock/permission/key recovery |
| Constraint/validation | Không retry y nguyên | Sửa input hoặc schema |

**Danh sách thực sự rỗng là một trạng thái hợp lệ; không đọc được danh sách là lỗi.** Ứng dụng không được chuyển mọi exception thành emptyList() rồi hiện “Chưa có phiếu”.

## 3. Hợp đồng dữ liệu và fixture trước khi thử lỗi

FieldNotes giả định lưu ba nhóm dữ liệu:

~~~text
inspections
  local_id TEXT PRIMARY KEY
  server_id TEXT NULL
  title TEXT NOT NULL
  note TEXT NOT NULL
  revision INTEGER NOT NULL
  sync_state TEXT NOT NULL

outbox_operations
  operation_id TEXT PRIMARY KEY
  inspection_local_id TEXT NOT NULL
  payload_version INTEGER NOT NULL
  delivery_state TEXT NOT NULL

attachments
  attachment_id TEXT PRIMARY KEY
  inspection_local_id TEXT NOT NULL
  relative_path TEXT NOT NULL
  checksum TEXT NULL
~~~

Đây là **schema minh họa**, không phải Room/Core Data schema hoàn chỉnh: sản phẩm cần foreign keys, chỉ mục, transaction và chính sách lưu file tương ứng.

### 3.1. Dữ liệu chuẩn kiểm thử

| local_id | Nội dung | revision | sync_state | Outbox | Ảnh giả |
|---|---|---:|---|---|---|
| **L-101** | Kiểm tra máy bơm | 4 | synced | Không pending | 1 |
| **L-102** | Đo áp suất | 7 | pending | **OP-102** | 2 |
| **L-103** | Kiểm tra tủ điện | 2 | needsAttention | **OP-103** | 0 |
| **L-104** | Biên bản vừa lưu | 1 | pending | **OP-104** | 1 |

Các bản ghi, ảnh, ID là **dữ liệu giả**; test cần có checksum/expected values để so trước và sau lỗi.

### 3.2. Bất biến không được phá

1. Phiếu đã báo **“Đã lưu trên thiết bị”** phải đọc lại được sau khởi động lại trong phạm vi bảo đảm storage/transaction đã thiết kế.
2. Lưu chưa commit mà gặp lỗi **không được báo success**.
3. Mỗi pending operation giữ **operation_id duy nhất**, không nhân bản khi retry, migration hoặc sync.
4. Migration phải giữ nội dung phiếu, revision, quan hệ FK, số attachment và trạng thái pending.
5. Không biến pending thành synced nếu chưa có server acknowledgement.
6. Lỗi mở database phải có trạng thái lỗi; **không âm thầm tạo database trống tại đường dẫn cũ**.
7. Backup/recovery phải chứng minh có snapshot nhất quán và đúng account/key.
8. Dùng lại recovery không làm hỏng thêm dữ liệu hoặc gửi lại thao tác không idempotent.

### 3.3. Mẫu hồ sơ test

~~~text
TEST_ID        : STORAGE-CORRUPT-01
FIXTURE        : fieldnotes-fixture-v1 (dữ liệu giả)
EXPECTED_IDS   : L-101, L-102, L-103, L-104
EXPECTED_OUTBOX: OP-102, OP-103, OP-104
SCHEMA_BEFORE  : 1
FAULT_POINT    : open / in-transaction / commit / migration
EXPECTED       : bất biến cụ thể và UX/recovery tương ứng
OBSERVED       : [Điền sau khi chạy thực tế]
EVIDENCE       : [Log đã ẩn bí mật, kết quả query/checksum]
~~~

**Một app không crash nhưng tự thay thế DB hỏng bằng DB trống vẫn thất bại.** Test phải kiểm cả trạng thái UI và dữ liệu bền vững.

## 4. SQLite transaction, journal và WAL

SQLite hỗ trợ transaction để nhóm các thao tác ghi liên quan. Nhưng để kiểm lỗi đúng, cần phân biệt **trước commit**, **trong commit**, **commit đã trả thành công**, và **mở lại sau khi process bị kết thúc**. Journal mode/WAL và các thiết lập đồng bộ I/O ảnh hưởng bảo đảm thực tế.

### 4.1. Một giao dịch lưu phiếu và outbox

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as Giao diện
    participant R as Repository
    participant DB as SQLite
    U->>UI: Nhấn Lưu
    UI->>R: saveDraft(L-104)
    R->>DB: BEGIN TRANSACTION
    R->>DB: UPDATE inspections
    R->>DB: INSERT outbox(OP-104)
    R->>DB: COMMIT
    alt Commit thành công
        DB-->>R: Success
        R-->>UI: Đã lưu trên thiết bị
    else Lỗi trước khi commit thành công
        DB-->>R: Error
        R-->>UI: Lưu thất bại; giữ dữ liệu có thể giữ
    end
~~~

Transaction cần giữ **phiếu và outbox** nhất quán. Nếu ảnh lưu ở một file khác, hoặc các thành phần được ghi ở hai database độc lập, SQLite transaction **không tự bảo đảm atomicity xuyên các nơi đó**.

### 4.2. WAL không phải file phụ có thể xóa tùy ý

~~~text
fieldnotes.db
fieldnotes.db-wal
fieldnotes.db-shm
~~~

Với WAL, file **-wal** có thể giữ giao dịch đã commit nhưng chưa checkpoint về file chính; **-shm** phục vụ coordination trong cấu hình phù hợp. Chỉ copy file database chính khi đang mở/ghi có thể cho backup thiếu dữ liệu hoặc không nhất quán. Muốn sao lưu nhất quán, dùng **SQLite Online Backup API**, cơ chế backup chính thống của framework hoặc snapshot sau khi đóng database/checkpoint an toàn.

**Không xóa file WAL, SHM, không copy đè database đang mở, không VACUUM mù quáng** khi có lỗi. Những thao tác đó có thể phá dữ liệu đã commit.

### 4.3. Kiểm crash consistency theo fault point

~~~text
A. Lỗi trước BEGIN                 -> không có thay đổi
B. Lỗi sau UPDATE, trước COMMIT    -> kiểm rollback cả giao dịch
C. COMMIT trả lỗi                   -> không báo Saved; reopen kiểm
D. COMMIT trả success               -> reopen và đối chiếu bất biến
E. Kill process trong transaction  -> kiểm journal recovery
F. Worker cập nhật synced          -> chỉ sau ack thật của server
~~~

SQLite có cơ chế bảo vệ transaction, nhưng **không được hứa chống mọi lỗi flash, OS hoặc mất điện**. Độ bền thực tế phụ thuộc journal mode, synchronous setting, filesystem, thiết bị và phần cứng. Một lần kill app thành công không chứng minh mọi hoàn cảnh power-loss.

### 4.4. File ảnh và DB không cùng transaction

Nếu ghi file ảnh trước khi DB commit rồi rollback, có thể còn **file mồ côi**. Nếu ghi path vào DB trước khi file ảnh hoàn tất, phiếu có thể trỏ tới ảnh thiếu. Cần chiến lược staging → kiểm checksum → liên kết DB bằng transaction/manifest → cleanup/repair có kiểm soát. Không xóa nhầm ảnh gốc người dùng chỉ vì phát hiện file tạm chưa được tham chiếu.

## 5. Test pyramid và fault injection an toàn

Một fake repository ném DiskFullError chỉ chứng minh **UI xử lý lỗi mô phỏng**; không chứng minh SQLite thật rollback khi volume hết dung lượng.

| Tầng test | Phương pháp | Chứng minh | Giới hạn |
|---|---|---|---|
| Unit | Fake repository trả StorageError | UI không báo Saved sai, retry/action logic | Không chứng minh SQLite transaction |
| DB integration | SQLite/Room thật trên test DB | Constraint, migration, rollback, schema | Chưa chứng minh OS ENOSPC |
| Storage fault | Volume/quota test cô lập, DB hỏng copy | Engine behavior khi open/write lỗi | Không bao phủ mọi flash/hardware |
| Lifecycle | Emulator/simulator restart/process kill | Reopen/recovery và UI đúng | Không thay power-loss vật lý |
| Sync E2E | Fake server + outbox + retry | Tránh gửi trùng, giữ pending | Không thay test storage thấp |
| Release rehearsal | Backup/restore fixture lớn | Recovery có thể thực hiện | Không bảo đảm mọi dữ liệu thật |

### 5.1. Quy trình tạo fixture an toàn

1. Tạo database **chứa dữ liệu giả** ở đường dẫn test riêng.
2. Đóng kết nối và tạo **snapshot nhất quán** bằng cơ chế phù hợp.
3. Lưu một bản chuẩn kèm schema version, danh sách ID và checksum.
4. Tạo **working copy riêng cho từng test**, không sửa bản chuẩn.
5. Chỉ gây lỗi trên working copy hoặc fake I/O layer của test.
6. Chạy test, ghi observed và bằng chứng.
7. Xóa working copy trong vùng disposable, giữ fixture chuẩn.
8. Xác nhận đường dẫn không trỏ tới app sản phẩm hoặc dữ liệu thật.

**Không thử disk full bằng cách lấp đầy ổ hệ thống/máy CI dùng chung.** Nếu cần thử quota thật, dùng storage biệt lập, có giới hạn và có thể hủy an toàn.

### 5.2. Ba loại fault không thể thay thế nhau

- **Synthetic/domain fault:** fake save trả StorageFull hoặc CorruptStore; nhanh, dự đoán được.
- **SQL/database fault:** test DB thực có constraint, corrupted fixture, migration cố tình fail.
- **OS/storage fault:** filesystem quota, I/O error hoặc low storage thật trong môi trường kiểm thử cô lập.

Ba lớp bổ sung cho nhau. **Không đánh đồng “fake trả lỗi” với “đã kiểm chứng an toàn của database khi thiết bị đầy”.**

## 6. Database bị hỏng: phát hiện và bảo toàn bằng chứng

Corruption có thể xuất hiện ở header, một page, index, schema, journal hoặc dữ liệu ứng dụng. **Một lần SELECT thành công không chứng minh toàn bộ database lành**; truy vấn chưa chạm vào page bị lỗi vẫn có thể trả dữ liệu bình thường.

### 6.1. Các fixture corruption nên có

| Fixture | Cách chuẩn bị trong môi trường test | Kỳ vọng |
|---|---|---|
| **Không đúng định dạng** | Copy một file giả không phải SQLite thành file DB ở sandbox | App báo không thể mở/đọc, không tạo DB trống |
| **SQLite header hỏng** | Làm thay đổi một bản sao DB đã đóng trong test harness | Engine báo lỗi phù hợp, giữ bản copy chuẩn |
| **Index/page lỗi** | Dùng fixture hỏng có thể tái hiện tại một truy vấn cụ thể | Đọc liên quan thất bại, không trả empty giả |
| **Schema hợp lệ, nội dung sai** | Tạo bản ghi orphan trong test DB đã vô hiệu FK có kiểm soát | Domain check phát hiện, không coi integrity_check là đủ |
| **Key không sẵn có** | Dùng test encryption/key provider mô phỏng unavailable | Không tự xóa/cấp key mới để đọc sai |
| **File WAL từ snapshot không khớp** | Tạo fixture có trạng thái file không nhất quán chỉ trong phòng test | Open/recovery thất bại có kiểm soát |

Tuyệt đối không sửa byte file DB trong khi connection đang hoạt động hoặc trên dữ liệu cá nhân. Một corrupted fixture cần lưu mô tả **đã hỏng phần nào** để tránh test ngẫu nhiên không thể tái lập.

### 6.2. SQLite quick_check, integrity_check và foreign_key_check

Trong một **bản sao kiểm thử** có thể mở được, các PRAGMA sau giúp chẩn đoán:

~~~sql
PRAGMA quick_check;
PRAGMA integrity_check;
PRAGMA foreign_key_check;
~~~

- **quick_check** thử nhiều điều kiện cấu trúc và thường nhanh hơn full integrity_check.
- **integrity_check** thực hiện kiểm tra sâu hơn, có thể tốn chi phí trên database lớn.
- **foreign_key_check** giúp phát hiện vi phạm quan hệ FK theo schema, kể cả khi cấu trúc page SQLite vẫn bình thường.
- Kết quả “ok” của integrity_check **không chứng minh mọi invariant nghiệp vụ đúng** (ví dụ outbox thiếu operationID, trạng thái pending bị đổi thành synced).
- Khi database quá hỏng không thể open, **ngay chính PRAGMA cũng không thể chạy**.
- Không chạy PRAGMA toàn DB trên main thread trong mỗi màn hình mở và gọi đó là phòng ngừa lỗi.

### 6.3. Kế hoạch phản ứng với corruption

~~~mermaid
flowchart TD
    A["Mở/đọc database lỗi"] --> B["Dừng ghi phá hoại; bảo vệ bản đang có"]
    B --> C["Phân loại corruption, key, permission, I/O"]
    C --> D{"Có backup nhất quán và hợp lệ?"}
    D -- "Có" --> E["Kiểm checksum, schema, owner, outbox"]
    E --> F["Recovery theo quy trình kiểm soát"]
    D -- "Không" --> G["Giữ bản gốc, hiện lỗi, cung cấp hỗ trợ"]
    F --> H["Đối chiếu ID/ảnh/outbox/sync state"]
    G --> I["Có thể tải lại dữ liệu server khi được phép"]
    I --> H
~~~

**Đường sai cần cấm:** bắt mọi exception rồi xóa file database, tạo một database rỗng và trả Empty UI. Những phiếu offline chưa sync có thể **không tồn tại trên server**, nên “tải lại từ cloud” không đồng nghĩa khôi phục đầy đủ. Trước khi đụng file lưu trữ, cần có căn cứ pháp lý/kỹ thuật và chính sách sản phẩm.

### 6.4. Kết quả test corruption cần chứng minh

- Database lỗi được nhận diện là **lỗi đọc/mở**, không phải một danh sách rỗng.
- App không crash-loop vĩnh viễn khi splash khởi tạo DB thất bại; có đường hiển thị recovery hoặc hỗ trợ.
- Không có lệnh **destructive migration** hoặc xóa file tự động nhằm che lỗi.
- Nếu backup không hợp lệ/không cùng account, không tự restore.
- Không ghi thêm thao tác vào store nghi corrupt.
- Outbox pending không được tự báo Synced sau khi khởi tạo lại.
- Bằng chứng test lưu checksum của fixture chuẩn, error category và kết quả đọc lại trên working copy.

## 7. Hết dung lượng: nơi lỗi xuất hiện quan trọng hơn số byte còn trống

“Còn 100 MB” không bảo đảm transaction sẽ thành công. Hệ thống có thể không cấp phát được WAL/temp, filesystem/quota có điều kiện riêng; ảnh/thumbnail và database có thể ở các vị trí khác nhau. Dung lượng luôn có thể thay đổi từ lúc kiểm trước tới lúc ghi (time-of-check/time-of-use).

### 7.1. Bản đồ vị trí lỗi

~~~text
User nhấn Save
  |
  +-- Ghi ảnh staging                 -> ENOSPC có thể xảy ra
  +-- Tạo thumbnail                   -> có thể thiếu dung lượng
  +-- BEGIN SQLite transaction
       |
       +-- UPDATE inspections         -> SQLITE_FULL hoặc IOERR
       +-- INSERT outbox_operation    -> SQLITE_FULL hoặc IOERR
       +-- COMMIT                     -> có thể thất bại
  |
  +-- WAL/checkpoint/file sync       -> có lỗi tùy cấu hình
  |
  +-- UI chỉ báo thành công sau kết quả bền vững theo hợp đồng
~~~

### 7.2. Ma trận theo fault point

| Vị trí fault | Điều phải kiểm |
|---|---|
| Trước mở DB | Không làm giả trạng thái Empty |
| Trước ghi ảnh staging | Không tạo attachment “đã lưu” |
| Giữa ghi ảnh | Không để partial file được tham chiếu là ảnh hoàn chỉnh |
| Sau UPDATE, trước outbox INSERT | Toàn giao dịch rollback hoặc state được xử lý rõ |
| Trong COMMIT | Không báo Saved sai; reopen và đối soát |
| Sau commit thành công | Phiếu + outbox tồn tại ở reopen |
| Khi tạo WAL/temp | Không xóa database để thoát lỗi |
| Trong cleanup | Không xóa ảnh gốc hoặc bản backup duy nhất |
| Khi worker đang sync | Giữ pending/needsAttention, không báo Synced sớm |

### 7.3. Preflight dung lượng chỉ là tín hiệu UX

Android có thể đọc số byte khả dụng của volume bằng **StatFs** hoặc cơ chế storage theo nhu cầu; iOS có các URL resource capacity keys tương ứng. Tuy nhiên:

1. Dung lượng có thể giảm sau thời điểm đo.
2. Chi phí ghi WAL, temporary index, database auto-vacuum hoặc file ảnh khác với kích thước payload.
3. Storage và attachments có thể nằm ở volume/quota khác.
4. Ngay cả khi preflight báo “đủ”, **write phải xử lý lỗi thật**.
5. Không lấy một giá trị dung lượng còn trống để suy rằng DB chắc chắn lỗi do disk full khi gặp một IOException.

### 7.4. Dọn file nào là an toàn?

Những dữ liệu có thể dọn theo chính sách: thumbnail có thể tái tạo, HTTP cache đã hết hạn, file staging không còn được tham chiếu và **đã được đối soát**. Những thứ không được âm thầm xóa:

- Database chính và các file WAL/SHM đang hoạt động.
- Phiếu/ảnh gốc chưa sync.
- Outbox pending, dữ liệu migration cần phục hồi.
- Khóa Keychain/Keystore và metadata xác thực.
- Bản backup duy nhất hoặc bản recovery chưa được xác minh.

Thực tế khi disk full, ngay cả việc lưu telemetry, xuất backup hoặc sửa index cũng có thể thất bại. UI nên hướng dẫn giải phóng dung lượng phù hợp, nhưng **không khẳng định nháp chưa commit đã bền vững**.

### 7.5. Thiết kế thử lỗi full thật có cô lập

- Dùng emulator/test-only profile với filesystem/quota riêng theo hướng dẫn của môi trường kiểm thử.
- Có giám sát để không tác động ổ hệ thống hoặc tiến trình CI dùng chung.
- Tạo fixture và backup hợp lệ *trước* khi ép quota.
- Đo dung lượng còn lại và tiến trình ghi trong test.
- Tạo lỗi ở vị trí cần kiểm: ghi ảnh, INSERT, COMMIT, reopen hoặc migration.
- Giải phóng điều kiện quota một cách xác định và xác minh app có thể retry/recover.
- Mỗi test dùng working copy riêng, không chỉnh fixture chuẩn.

Một **fake StorageFull** vẫn rất hữu ích cho unit test UX, nhưng không được gọi đó là kiểm tra ENOSPC thực tế.

## 8. Android: ánh xạ lỗi database sang trạng thái ứng dụng

Không phải mọi cấu hình Room đều đi qua cùng một exception class: Android framework SQLite và các driver SQLite mới có thể khác cách biểu diễn lỗi. Repository nên giữ **domain contract**, còn lớp adapter cụ thể ánh xạ exception theo engine/version thực tế.

### 8.1. Kết quả nghiệp vụ có kiểu dữ liệu

~~~kotlin
sealed interface SaveDraftResult {
    data object SavedLocally : SaveDraftResult

    data class Failed(
        val kind: StorageFailure,
    ) : SaveDraftResult
}

enum class StorageFailure {
    FULL,
    CORRUPT,
    NOT_WRITABLE,
    BUSY,
    MIGRATION,
    UNAVAILABLE,
    UNKNOWN,
}
~~~

Ví dụ dùng data object yêu cầu Kotlin toolchain hỗ trợ; có thể dùng object nếu dự án cũ. Không trả trực tiếp nội dung SQLite exception ra UI, vì nó có thể chứa path, SQL hoặc giá trị không nên hiển thị.

### 8.2. Android framework SQLite: adapter minh họa

~~~kotlin
import android.database.sqlite.SQLiteDatabaseCorruptException
import android.database.sqlite.SQLiteFullException
import android.database.sqlite.SQLiteReadOnlyDatabaseException
import android.database.sqlite.SQLiteException
import kotlinx.coroutines.CancellationException

fun classifyFrameworkSQLite(error: Exception): StorageFailure =
    when (error) {
        is SQLiteFullException ->
            StorageFailure.FULL

        is SQLiteDatabaseCorruptException ->
            StorageFailure.CORRUPT

        is SQLiteReadOnlyDatabaseException ->
            StorageFailure.NOT_WRITABLE

        is SQLiteException ->
            StorageFailure.UNAVAILABLE

        else ->
            StorageFailure.UNKNOWN
    }
~~~

**Giới hạn:** Đây là adapter cho exception từ **android.database.sqlite**. Với Room chạy qua **AndroidX SQLite driver khác**, cần adapter theo class/error code thực của phiên bản driver. Những lỗi open/migration còn có thể nằm trong exception cause chain; hãy phân loại nguyên nhân được xác minh, không tự động coi tất cả SQLException là corruption. Không bắt rồi nuốt **CancellationException** từ coroutine trong luồng save.

### 8.3. Room repository: transaction phiếu và outbox

~~~kotlin
import androidx.room.withTransaction
import kotlinx.coroutines.CancellationException

class DraftRepository(
    private val database: FieldNotesDatabase,
) {
    suspend fun saveDraft(
        item: InspectionEntity,
        operation: OutboxEntity,
    ): SaveDraftResult {
        return try {
            database.withTransaction {
                database.inspectionDao().upsert(item)
                database.outboxDao().insert(operation)
            }
            SaveDraftResult.SavedLocally
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: Exception) {
            SaveDraftResult.Failed(
                classifyStorageException(error)
            )
        }
    }
}
~~~

Các type **FieldNotesDatabase**, **InspectionEntity**, **OutboxEntity** và DAOs cần định nghĩa trong dự án. **classifyStorageException** là adapter thực cần được triển khai theo engine, không có sẵn từ Room; snippet mô tả thứ tự transaction và error boundary, không phải một source file độc lập biên dịch ngay.

**Chú ý về cancellation trong transaction:** nếu caller bị hủy đúng ranh giới commit, trạng thái giao dịch quan sát ở client có thể không hiển nhiên. Với các thao tác tạo bản ghi quan trọng, dùng **operationID ổn định** và cơ chế **đọc lại/đối soát** thay vì retry mù có thể tạo trùng. Không dùng kết quả của một callback UI bị hủy để khẳng định DB chắc chắn đã rollback.

### 8.4. UI trạng thái cần nêu khả năng lưu thực tế

~~~text
Save started:
  Đang lưu...

Transaction success:
  Đã lưu trên thiết bị.
  Chờ đồng bộ nếu outbox còn pending.

Storage full:
  Không thể lưu vì thiết bị không còn đủ dung lượng.
  Các thay đổi hiện tại chưa được xác nhận lưu.
  Giải phóng dung lượng rồi thử lại.

Corrupt/unavailable:
  Không thể đọc bộ nhớ cục bộ.
  Không tự xóa dữ liệu. Hướng dẫn khôi phục/hỗ trợ.
~~~

Không hiển thị “Đã lưu” vì người dùng đã nhấn nút hoặc vì UI state thay đổi. Nếu giao diện vẫn giữ text input trong RAM, nó **có thể mất khi app bị kill**; thông báo phải trung thực.

## 9. Android Room migration: đường nâng cấp phải được định nghĩa

**Schema migration** chuyển dữ liệu từ một version sang version khác. Nó có thể do code migration do nhóm viết hoặc cơ chế auto-migration khi schema hỗ trợ. Một DB có dữ liệu cũ **không nên bị thay bằng DB mới rỗng** khi không có migration path.

### 9.1. Ví dụ schema v1 → v2

Giả định database v1:

~~~sql
CREATE TABLE inspections (
  id TEXT NOT NULL PRIMARY KEY,
  title TEXT NOT NULL
);
~~~

Ứng dụng v2 cần thêm trường trạng thái đồng bộ:

~~~sql
ALTER TABLE inspections
ADD COLUMN sync_status TEXT NOT NULL DEFAULT 'pending';
~~~

Quy định **DEFAULT 'pending'** cho bản ghi cũ phải là một **quyết định nghiệp vụ**. Nếu các bản ghi v1 vốn đã đồng bộ, việc gán pending có thể khiến worker gửi lại không cần thiết. Bài tập dùng pending như một mặc định giả định; sản phẩm thật cần logic chuyển trạng thái dựa dữ liệu đã có và policy.

### 9.2. Room Migration minh họa

~~~kotlin
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_1_2 = object : Migration(1, 2) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            "ALTER TABLE inspections " +
            "ADD COLUMN sync_status TEXT NOT NULL " +
            "DEFAULT 'pending'"
        )
    }
}
~~~

Đây là ví dụ cho cấu hình Room dùng **SupportSQLiteDatabase**. Với những phiên bản/driver có API migration khác, cần điều chỉnh kiểu và callback theo tài liệu đang dùng. Không kết luận chỉ vì câu lệnh SQL chạy được thì schema cuối khớp Room model: Room còn kiểm **cột, nullable, index, foreign keys, default values** theo schema mong đợi.

### 9.3. Đăng ký đường migration khi mở database

~~~kotlin
val database = Room.databaseBuilder(
    applicationContext,
    FieldNotesDatabase::class.java,
    "fieldnotes.db",
)
    .addMigrations(MIGRATION_1_2)
    .build()
~~~

Đoạn này cần imports Room/FieldNotesDatabase; chỉ minh họa việc **đăng ký migration**. Khi v1→v3 hoặc v2→v4, cần đường migration hợp lệ cho **mọi version có thể tồn tại ngoài thực tế**, không chỉ version ngay trước release mới nhất.

### 9.4. Tránh fallbackToDestructiveMigration với dữ liệu không thể tạo lại

Một tùy chọn destructive migration có thể **xóa bảng hoặc database để tái tạo schema**, tùy API/phiên bản và cấu hình. Nó chỉ có thể chấp nhận nếu **dữ liệu rõ ràng có thể tái tạo**, người dùng đã biết hậu quả, và không chứa nháp/outbox chưa sync. Với FieldNotes, nơi có phiếu và ảnh offline, **không bật fallback destructive để che lỗi thiếu migration**.

### 9.5. Những tình huống migration thực sự dễ hỏng

- Thêm cột NOT NULL không có default hợp lệ cho bản ghi cũ.
- Đổi kiểu trường nhưng dữ liệu lịch sử không parse được.
- Tạo UNIQUE index khi dữ liệu cũ đã có duplicate.
- Thêm foreign key khi có bản ghi orphan.
- Đổi tên/xóa cột mà không cập nhật query, index, trigger hoặc mapping.
- Chuyển ID local→server nhưng làm mất quan hệ outbox/attachments.
- Sai thứ tự migration v1→v2→v3 hoặc bỏ version trung gian.
- Thay enum/state giá trị cũ thành giá trị mới nhưng chưa có converter.
- Database quá lớn, migration cần thêm dung lượng cho bảng tạm và vượt quota.
- Bị hủy hoặc hết pin giữa migration, lần mở sau không có đường recovery.

**Cơ sở dữ liệu có thể có schema v2 hợp lệ nhưng data sai.** Do đó test migration phải đối chiếu cả schema lẫn dữ liệu, không chỉ kiểm app lên màn hình danh sách.

## 10. Android: kiểm thử migration bằng MigrationTestHelper

**MigrationTestHelper** trong bộ công cụ kiểm thử Room hỗ trợ tạo một database ở schema version cũ rồi chạy đường migration sang version mới và **xác minh schema cuối**. Đây là bước quan trọng để tránh tình trạng thử migration chỉ bằng việc xóa app và cài lại — cài mới trực tiếp schema mới **không kiểm thử đường nâng cấp**.

### 10.1. Chuẩn bị các version có thể tồn tại

Ví dụ giả định:

~~~text
v1 (đã phát hành):
  inspections(id TEXT PRIMARY KEY, title TEXT NOT NULL)

v2 (phiên bản đang phát triển):
  inspections(id TEXT PRIMARY KEY, title TEXT NOT NULL,
              sync_status TEXT NOT NULL DEFAULT 'pending')
~~~

Trong Room Entity của v2, field tương ứng phải khai báo đúng **default value** theo cơ chế Room đang dùng. Nếu schema export của Room không khớp cột, nullable hoặc DEFAULT trong migration SQL, **schema validation có thể thất bại dù SQLite chấp nhận ALTER TABLE**.

Giả định lớp database bật schema export:

~~~kotlin
@Database(
    entities = [InspectionEntity::class],
    version = 2,
    exportSchema = true,
)
abstract class FieldNotesDatabase : RoomDatabase() {
    abstract fun inspectionDao(): InspectionDao
}
~~~

Đây là khung minh họa; InspectionEntity v2 phải có các cột phù hợp. MigrationTestHelper cần **schema JSON cũ** đã được xuất/lưu làm test assets theo phiên bản thư viện, không tự viết một file giả cùng tên rồi coi là schema thật của bản phát hành cũ.

### 10.2. Test đường v1 → v2 có dữ liệu

~~~kotlin
import androidx.room.testing.MigrationTestHelper
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class FieldNotesMigrationTest {
    private val testDb = "fieldnotes-migration-test"

    @get:Rule
    val helper = MigrationTestHelper(
        InstrumentationRegistry.getInstrumentation(),
        FieldNotesDatabase::class.java,
    )

    @Test
    fun migrateV1ToV2PreservesRows() {
        helper.createDatabase(testDb, 1).apply {
            execSQL(
                "INSERT INTO inspections (id, title) " +
                "VALUES ('L-101', 'Kiểm tra máy bơm')"
            )
            execSQL(
                "INSERT INTO inspections (id, title) " +
                "VALUES ('L-102', 'Đo áp suất')"
            )
            close()
        }

        helper.runMigrationsAndValidate(
            testDb,
            2,
            true,
            MIGRATION_1_2,
        ).apply {
            query(
                "SELECT id, title, sync_status " +
                "FROM inspections ORDER BY id"
            ).use { cursor ->
                assertEquals(2, cursor.count)
                if (cursor.moveToFirst()) {
                    assertEquals("L-101", cursor.getString(0))
                    assertEquals(
                        "Kiểm tra máy bơm",
                        cursor.getString(1)
                    )
                    assertEquals("pending", cursor.getString(2))
                }
            }
            close()
        }
    }
}
~~~

Đây là **instrumentation test skeleton**, không phải test đã được thực thi. Cần kiểm constructor/signature MigrationTestHelper theo phiên bản Room và chuẩn bị đúng exported schemas. Chỉ thêm assert cho một hàng **chưa đủ**: bản production phải kiểm toàn bộ ID, dữ liệu, foreign keys, counts và outbox/attachments. Mỗi test dùng một database riêng/cấu hình cleanup theo test runner để tránh ảnh hưởng dữ liệu thật.

### 10.3. Assert schema khác assert dữ liệu

Sau **runMigrationsAndValidate**, còn cần kiểm:

~~~sql
SELECT COUNT(*) FROM inspections;
PRAGMA foreign_key_check;
PRAGMA table_info(inspections);
~~~

Nên kiểm thêm:

- Title, note, revision, server_id có giữ nguyên nội dung/chữ Unicode không.
- Số operation pending và mọi operation_id có còn duy nhất không.
- Attachments còn quan hệ đúng local_id không.
- Các enum cũ sau converter/migration có map thành giá trị hợp lệ không.
- Các index/UNIQUE/FK/NOT NULL mới tương ứng với Room schema không.
- Khi mở lại lần nữa **không chạy migration lại**, không gửi Create/Upload trùng.

### 10.4. Đường nâng cấp dài hơn một bước

Một người dùng có thể nâng cấp trực tiếp từ app **v1 → v4**, không phải ai cũng cài v2/v3. Cần test tất cả điểm xuất phát còn được hỗ trợ:

| DB cũ | Đường dự kiến | Nội dung kiểm |
|---|---|---|
| v1 | v1→v2→v3→v4 hoặc direct v1→v4 | Không mất dữ liệu cũ |
| v2 | v2→v3→v4 | Không chạy lại migration v1 |
| v3 | v3→v4 | Cột/index/enum chuyển đúng |
| v4 | Không migration | Mở bình thường, không rebuild |

Với **auto-migration**, kiểm thêm thay đổi tên cột/bảng cần khai báo rename/delete spec phù hợp. Auto-migration không tự hiểu **ý nghĩa** của dữ liệu, ví dụ phân biệt pending và synced hay localDraft vs serverRecord.

## 11. Migration thất bại giữa chừng: rollback và recovery

Một migration có thể thất bại ở bước 1, ở một câu DDL/DML giữa chừng, tại schema validation, hoặc do storage/quota khi bảng tạm phình to. Test cần xác định **database đang ở trạng thái nào sau thất bại**, không chỉ assert có exception.

### 11.1. Kịch bản migration hai bước có lỗi cố ý

Trong **môi trường test-only**, có thể tạo một migration cố tình ném lỗi sau một câu SQL:

~~~kotlin
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val TEST_ONLY_FAILING_MIGRATION =
    object : Migration(1, 2) {
        override fun migrate(db: SupportSQLiteDatabase) {
            db.execSQL(
                "ALTER TABLE inspections " +
                "ADD COLUMN sync_status TEXT " +
                "NOT NULL DEFAULT 'pending'"
            )

            // Fault injection CHỈ trong test, không ship production.
            throw IllegalStateException(
                "Simulated migration interruption"
            )
        }
    }
~~~

Khi chạy với Room open helper hỗ trợ migration transaction, kỳ vọng migration thất bại không để lại schema mới nửa vời; **phải verify bằng mở lại database fixture và query schema/version**. Đừng suy rằng mọi wrapper/engine đều có cùng ranh giới transaction trong mọi cấu hình. Không tự “đánh dấu version=2” sau exception để vượt qua schema validation.

### 11.2. Timeline lỗi và các bất biến

~~~mermaid
sequenceDiagram
    participant App as App v2
    participant Room as Room open helper
    participant DB as DB v1
    App->>Room: Mở database version=2
    Room->>DB: Bắt đầu migration v1 -> v2
    Room->>DB: ALTER TABLE
    Note over Room,DB: Fault injection sau bước ALTER
    Room-->>App: Migration error
    App->>App: Hiển thị trạng thái Recovery, không xóa DB
    App->>DB: Đường kiểm chứng an toàn trên bản test
    DB-->>App: Schema + version sau lỗi
~~~

Các câu hỏi cần được assert:

1. Database còn mở/đọc được bằng công cụ kiểm tra an toàn không?
2. Version còn là **v1** hay đã trở thành một trạng thái trung gian (đó là lỗi cần xử lý)?
3. Các bản ghi L-101/L-102 và outbox còn không?
4. Nếu thử mở lại cùng app v2, có lặp phá dữ liệu hay báo lỗi có kiểm soát?
5. Sau khi thay bằng **migration đúng**, có thể nâng cấp thành công không?
6. App có cho người dùng xem dữ liệu riêng tư khi key/permission không hợp lệ không?

### 11.3. Khi database đã được migrate thành công rồi app crash

Một trường hợp khác: **schema migration đã commit**, nhưng app bị kill **trước khi hiển thị home screen**. Ở lần mở tiếp, app phải nhận biết DB đã ở schema mới và **không áp migration lần thứ hai**. Nếu code hậu migration thực thi những mutation không idempotent trong onCreate/onOpen/UI startup, có thể tạo duplicate outbox. Test cần phân biệt **migration schema** với **data backfill/initialization** sau migration.

### 11.4. Migration gặp disk full

Migration thêm cột, tạo index, chuyển toàn bộ table hoặc copy sang bảng tạm có thể cần thêm dung lượng lớn hơn chênh lệch kích thước schema cuối. Một DB 1 GiB không có nghĩa cần đúng 1 GiB storage khi chuyển schema; overhead journal/WAL/temp/index có thể lớn.

Nên thử trên fixture đủ lớn theo quy mô thực tế (trong quota cô lập), đặt fault tại:

- Đầu migration khi storage không đủ.
- Giữa INSERT INTO new_table SELECT ... .
- Trong CREATE INDEX hoặc rebuild index.
- Trước COMMIT hoặc khi checkpoint.
- Trong migration attachment/file metadata ngoài DB.

Sau lỗi, không dọn sạch DB cũ ngay để “giải phóng chỗ”. Nếu backup cần thêm dung lượng nhưng volume đã đầy, cần kế hoạch an toàn: dừng writes, yêu cầu user giải phóng dung lượng, rồi mới khôi phục/migrate.

### 11.5. Thay đổi khóa và encryption migration

Nếu ứng dụng dùng encrypted database hoặc file-level encryption, nâng cấp key/schema là **hai loại thay đổi có liên hệ nhưng không giống nhau**. Test gồm:

- Key hiện tại còn truy cập được sau nâng cấp app không?
- Nếu key chưa khả dụng do thiết bị khóa, app có phân loại là **temporarily unavailable** thay vì corrupt không?
- Key rotation thất bại ở giữa có đường phục hồi không?
- Backup có đủ metadata/key để giải mã trên thiết bị/hồ sơ cho phép không?
- Logout/tài khoản mới có khiến DB cũ bị lộ hoặc mở nhầm không?

Không ghi key/secret vào test logs, không vô hiệu encryption chỉ để test migration nhanh.

## 12. iOS: Core Data persistent store không mở được

Trên iOS, ứng dụng có thể dùng **Core Data với SQLite persistent store**, SwiftData hoặc SQLite trực tiếp. Core Data quản lý object graph và persistent store qua API framework; lỗi load/migration có thể là NSError với domain/code/userInfo và underlying errors, không nhất thiết hiện ra dưới tên SQLITE_CORRUPT.

### 12.1. Đừng dùng fatalError làm phương án khôi phục

Mẫu project đơn giản đôi khi dùng:

~~~swift
container.loadPersistentStores { _, error in
    if let error {
        fatalError("Could not load store: \(error)")
    }
}
~~~

Đây là anti-pattern cho sản phẩm cần bảo vệ dữ liệu offline: app có thể rơi vào **crash-loop** ở mọi lần mở. Chỉ vì database không load được không có nghĩa cho phép xóa rồi tạo store mới.

### 12.2. Core Data load có đường báo lỗi

~~~swift
import CoreData
import Foundation

enum LocalStoreState {
    case opening
    case ready(NSPersistentContainer)
    case failed(Error)
}

func makeFieldNotesContainer(
    storeURL: URL,
    completion: @escaping (LocalStoreState) -> Void
) {
    let container = NSPersistentContainer(name: "FieldNotes")

    let description = NSPersistentStoreDescription(
        url: storeURL
    )
    description.type = NSSQLiteStoreType
    description.shouldMigrateStoreAutomatically = true
    description.shouldInferMappingModelAutomatically = true

    container.persistentStoreDescriptions = [description]

    container.loadPersistentStores { _, error in
        if let error {
            completion(.failed(error))
        } else {
            completion(.ready(container))
        }
    }
}
~~~

Điều kiện để dùng: dự án có **model FieldNotes** và đường dẫn store thuộc container ứng dụng hợp lệ; chỉ dùng một owner để quản lý Core Data stack; callback cần được chuyển về **MainActor/main thread** khi cập nhật SwiftUI/UIKit. Ví dụ không tự cấu hình concurrency của NSManagedObjectContext, CloudKit hay file protection. Khi lỗi, completion cung cấp trạng thái để app hiển thị recovery UI, không xóa dữ liệu.

### 12.3. Core Data migration: lightweight và mapping

Core Data có cơ chế **lightweight migration** cho những thay đổi model đủ điều kiện; không phải mọi chuyển đổi đều infer được. Đối với thay đổi phức tạp, có thể cần **mapping model** hoặc chiến lược chuyển đổi tùy kiến trúc. Việc đặt:

~~~swift
description.shouldMigrateStoreAutomatically = true
description.shouldInferMappingModelAutomatically = true
~~~

**không bảo đảm mọi migration đều thành công**. Nếu model không tương thích, thiếu mapping, dữ liệu không đáp ứng constraint, disk full hoặc persistent store lỗi, **loadPersistentStores có thể trả error**. Cần test với store thật tạo bằng bản app/schema cũ.

### 12.4. SwiftData versioned migration cần test tương tự

Với **SwiftData**, có cơ chế versioned schemas/migration plans trên các phiên bản OS hỗ trợ; cách mô tả model và migration khác Core Data. Nhưng hợp đồng sản phẩm không thay đổi:

- Dữ liệu ở version cũ phải đi qua đường migration được hỗ trợ.
- Không tự tạo ModelContainer mới rỗng thay vì xử lý lỗi migration.
- Kiểm ID, quan hệ, giá trị optional/default, unique constraints, local drafts.
- Tạo store fixture bằng schema/app cũ, không chỉ thử cài mới app mới.
- Test lỗi storage/quota và quyền file khi container được mở.
- Giữ user-facing state trung thực nếu migration không thể hoàn tất.

**Đừng chép mã SwiftData migration của một OS/toolchain mới** vào ứng dụng có deployment target không hỗ trợ mà không kiểm availability.

### 12.5. iOS Data Protection và Keychain không phải corruption

Một persistent store hoặc file attachment có thể chưa truy cập được khi thiết bị bị khóa tùy cấu hình **file protection**. Một key trong Keychain cũng có availability/accessibility riêng. Test các trạng thái:

~~~text
A. Mở app khi thiết bị đã unlock
B. App rời foreground, thiết bị lock, tác vụ nền muốn đọc file
C. Mở lại sau unlock
D. Đổi tài khoản và quyền truy cập store
E. Key/credential tạm không khả dụng hoặc đã bị thu hồi
~~~

Nếu file chỉ chưa thể đọc trong trạng thái locked, **không phân loại nó là corrupt rồi xóa**. Kiểm cả metadata file protection, quyền tài khoản và các chính sách privacy/backup của dự án.

## 13. iOS: kiểm thử migration, corruption và thiếu dung lượng

### 13.1. Tạo fixture từ model version cũ

Quy trình thực tế:

1. Dùng test target hoặc bản build cũ tạo một Core Data SQLite store **v1** với dữ liệu giả đầy đủ.
2. Đóng các context/store đúng cách, tạo snapshot nhất quán của store và các file liên quan.
3. Ghi phiên bản model, ID, số entity/relationship, checksum và trạng thái outbox.
4. Sao chép store đó vào container **test target của app v2**, không sửa bản chuẩn.
5. Thử mở v2 với migration options và mapping tương ứng.
6. Truy vấn lại cả dữ liệu và relationships; so với expected.
7. Đóng/reopen store một lần nữa để phát hiện bước migration lặp.
8. Chạy lại với fixture thiếu dữ liệu bắt buộc, corrupt file hoặc low-space test environment.

**Chú ý:** không tạo fixture bằng cách chạy thẳng model v2 trên database trống rồi “đổi số version” thủ công; cách đó không đại diện cho store v1 từ sản phẩm đã phát hành.

### 13.2. So sánh migration Core Data đúng/sai

| Tình huống | Kỳ vọng |
|---|---|
| v1 có 4 phiếu, v2 thêm optional field | Đủ 4 phiếu, field có giá trị mặc định/optional đúng |
| v1 có duplicate, v2 thêm unique constraint | Có chính sách conflict/mapping, không xóa bản ghi âm thầm |
| v1 có quan hệ attachment | v2 giữ đúng số ảnh/relationship |
| v1 có pending outbox | v2 không tự đổi thành synced |
| Migration mapping bị thiếu | Load lỗi có kiểm soát, không crash-loop |
| Disk full khi tạo intermediate store | Không báo migration thành công; giữ đường recovery |
| App bị kill sau migration thành công | Mở lại không lặp chuyển đổi |
| File protection gây unavailable | Xử lý theo unlock, không xóa như corrupt |

### 13.3. Đọc lỗi một cách có kiểm soát

~~~swift
import Foundation

func reportStoreError(_ error: Error) {
    let nsError = error as NSError

    // Chỉ ghi metadata đã được phép ghi log.
    let domain = nsError.domain
    let code = nsError.code

    print("Store load failure domain=\(domain) code=\(code)")
}
~~~

Trong production, hệ thống log cần giới hạn dữ liệu, sampling và privacy redaction phù hợp. **Không in toàn bộ userInfo/error.localizedDescription** nếu có thể chứa file path, SQL, thuộc tính cá nhân hoặc thông tin tài khoản. Error code chỉ là **một tín hiệu**; cần kiểm underlying error trong khu vực vận hành có kiểm soát khi cần chẩn đoán.

### 13.4. Khi recovery cần thay store

Nếu ứng dụng đã có backup chính thống và một quy trình restore được phép, recovery có thể cần đóng mọi context/connection trước khi thay store và phối hợp sidecar files. **Không dùng FileManager.replaceItemAt hay copy thủ công trên database đang mở** rồi giả định Core Data sẽ tự nhận file mới. Với persistent stores, dùng cơ chế coordinator/framework hoặc quy trình offline đã xác minh, kiểm quyền/backup trước khi thay đổi.

Sau restore, không chỉ đếm phiếu: cần đối chiếu **local edits chưa sync, server mapping, attachment files, outbox ID và trạng thái tài khoản**. Nếu backup cũ hơn một số lần Save, UI phải giải thích khả năng thiếu dữ liệu, không tuyên bố phục hồi đầy đủ.

## 14. Fault injection ở tầng repository: kiểm đúng phản hồi trước khi thử OS

Một fake repository ném lỗi có thể kiểm trạng thái UI rất nhanh. Tuy nhiên, **nó không thay database test thật**. Cần giữ sự khác biệt giữa lỗi giả lập ở tầng nghiệp vụ và lỗi từ SQLite hoặc filesystem.

### 14.1. Có hợp đồng save để thay fake

~~~kotlin
data class DraftInput(
    val localId: String,
    val note: String,
)

interface DraftWriter {
    suspend fun save(input: DraftInput)
}

class TestStorageFullException :
    RuntimeException("TEST_ONLY_storage_full")

class FakeFailingWriter : DraftWriter {
    var attempts = 0
        private set

    override suspend fun save(input: DraftInput) {
        attempts += 1
        throw TestStorageFullException()
    }
}
~~~

Đây là **test-only synthetic exception**, không phải SQLiteFullException. Nó cho phép xác minh app **không hiển thị SavedLocally khi thao tác save chưa thành công**, có thông báo storage full và giữ dữ liệu form hiện tại trong RAM nếu còn khả năng.

### 14.2. State lưu cần phân biệt rõ

~~~kotlin
sealed interface SaveUiState {
    data object Editing : SaveUiState
    data object Saving : SaveUiState
    data object SavedLocally : SaveUiState
    data class Failed(val kind: StorageFailure) : SaveUiState
}
~~~

Dòng trạng thái:

~~~text
Editing -- Save click --> Saving
Saving -- transaction success --> SavedLocally
Saving -- SQLITE_FULL --> Failed(FULL)
Failed -- user resolves + retry --> Saving
~~~

Nếu user nhấn Save hai lần, một guard UI có thể tránh thao tác lặp trong khi pending; transaction/operation ID vẫn cần bảo vệ nghiệp vụ khi callback đến muộn hoặc app tái tạo màn hình.

### 14.3. Fault hook ngay giữa transaction

~~~kotlin
interface StorageFaultHook {
    fun afterDraftUpsert()
}

class NoFault : StorageFaultHook {
    override fun afterDraftUpsert() = Unit
}

class FailAfterUpsert : StorageFaultHook {
    override fun afterDraftUpsert() {
        throw IllegalStateException(
            "TEST_ONLY_before_outbox_insert"
        )
    }
}
~~~

Đưa hook vào **trong** transaction của DB test:

~~~kotlin
database.withTransaction {
    inspectionDao.upsert(draft)
    faultHook.afterDraftUpsert()
    outboxDao.insert(operation)
}
~~~

Kỳ vọng khi hook throw: **không còn draft update riêng lẻ** nếu transaction rollback đúng. Test phải đóng và mở lại database test để đối chiếu trạng thái trước/sau. Không đóng gói hook vào production API mà người ngoài có thể gọi để cố ý làm lỗi.

### 14.4. Khi commit outcome chưa rõ

Nếu thread/task bị hủy hoặc I/O fail đúng biên commit, một caller có thể chưa biết giao dịch thành công hay thất bại. Quy trình an toàn:

1. Dùng **local ID và operation ID ổn định** cho một ý định save.
2. Nếu có thể mở DB, **đọc lại theo ID** để xác định kết quả.
3. Nếu DB không đọc được, báo **chưa xác nhận**, không tự tuyên bố rollback.
4. Với server sync, retry bằng **idempotency key cũ**.
5. Tránh vòng lặp Save tự động vô hạn ở lỗi full, corrupt hoặc migration.

## 15. Ảnh, file và database: atomicity không tự xuyên ranh giới

FieldNotes lưu metadata trong SQLite và ảnh ở filesystem. Giao dịch SQLite chỉ bao trùm database tương ứng; cần **staging + manifest/transaction + reconciliation** nếu muốn bảo vệ attachment.

### 15.1. Mô hình file staging

~~~text
1. Sinh attachment_id ổn định.
2. Ghi file staging riêng, kiểm kích thước/checksum.
3. Ghi metadata liên quan vào DB bằng transaction.
4. Hoàn tất file/rename theo chiến lược filesystem đã xác minh.
5. Startup/recovery đối soát giữa file và DB manifest.
6. Dọn orphan chỉ sau khi chắc chắn không còn được tham chiếu
   và không phải nháp/outbox pending.
~~~

Bước 3–4 không tự trở thành một transaction chung. Dù rename có thể atomic trong cùng filesystem ở những điều kiện nhất định, **SQLite commit và file rename vẫn là hai operation khác nhau**, cần test crash ở khoảng giữa.

### 15.2. Các lỗi attachment phải giả lập

| Fault point | Kỳ vọng |
|---|---|
| Ghi ảnh mới hết dung lượng | Không báo ảnh đã lưu đầy đủ |
| Partial staging file | Không đưa vào attachment hợp lệ |
| DB commit nhưng rename lỗi | Có trạng thái cần repair, không giấu lỗi |
| Rename thành công nhưng DB rollback | Orphan có thể dọn theo chính sách |
| App kill giữa hai bước | Reconcile khi app mở lại |
| Attachment còn outbox pending | Không xóa ảnh gốc trước sync |
| Checksum mismatch | Báo lỗi integrity/retry, không dùng file hỏng |
| Đổi tài khoản trong restore | Không gắn ảnh người trước cho account mới |

Không lấy **danh sách item đang hiện trên màn hình phân trang** làm cơ sở dọn ảnh. Những phiếu chưa tải trang hoặc đang bị filter vẫn có thể có attachment hợp lệ.

## 16. Outbox, idempotency và migration thất bại

Một phiếu lưu cục bộ có thể được sync sau nhiều lần retry. Migration hoặc disk full có thể làm gián đoạn worker ngay khi server đã xử lý request nhưng DB chưa ghi nhận ACK.

### 16.1. Bộ ba phải còn nguyên qua migration

~~~text
Draft:
  local_id = L-102
  revision = 7
  sync_state = pending

Outbox:
  operation_id = OP-102
  inspection_local_id = L-102
  delivery_state = pending

Attachment:
  attachment_id = IMG-102-1
  inspection_local_id = L-102
  uploaded = false
~~~

Test v1→v2 phải chứng minh: L-102 còn nội dung/revision; OP-102 vẫn trỏ đúng L-102; IMG-102-1 còn file; không tạo operation trùng; không đổi pending→synced nếu chưa có server acknowledgement.

### 16.2. Server thành công nhưng local DB hết dung lượng

~~~mermaid
sequenceDiagram
    participant W as Sync Worker
    participant API as Server
    participant DB as SQLite
    W->>API: Upload OP-102 với idempotency key
    API-->>W: Thành công, serverId=S-102
    W->>DB: Commit mapping + synced
    DB-->>W: SQLITE_FULL hoặc IOERR
    W->>W: Chưa thể ghi ACK bền vững
    Note over W: Sau phục hồi, reconcile cùng OP-102
~~~

Nếu retry bằng operation ID mới, có nguy cơ tạo bản ghi trùng trên server. Test cần fake server có khả năng dedupe theo **idempotency key** và xác minh **một hành động logic có thể có nhiều network attempts nhưng không tạo nhiều kết quả nghiệp vụ**.

### 16.3. Migration không được kích hoạt Create/Upload tùy ý

Khi migration thêm cột sync_state mặc định pending, nhiều bản ghi cũ có thể xuất hiện pending. **Không tự phát upload Create** chỉ vì đọc được pending. Outbox phải có operation hợp lệ và version/ID rõ, tránh biến việc mở DB sau update app thành một loạt request ghi server.

### 16.4. Restore backup cũ cần conflict policy

Nếu backup có L-102 revision 6 nhưng server đã có revision 7, không thể tự động phục hồi rồi upload tất cả. Cần kiểm account, mapping local/server ID, revision và local edits; nếu xung đột không thể hợp nhất, dùng trạng thái cần người dùng xử lý. Không được lấy giờ nhận backup trên điện thoại thay cho server revision.

## 17. UX khi storage không sẵn sàng

Ứng dụng cần một đường hiển thị **recovery state ngay tại startup**, kể cả khi persistent store chưa mở được. Một splash screen chỉ chờ khởi tạo DB mãi mãi không phải xử lý lỗi.

### 17.1. Các trạng thái nên phân biệt

| Trạng thái | Ý nghĩa | Hướng xử lý |
|---|---|---|
| **Opening** | Đang mở DB/kiểm schema | Indicator, chưa thao tác cần store |
| **Ready** | Có store hợp lệ và quyền | Hiển thị dữ liệu |
| **Full** | Ghi thất bại do storage full | Giữ form nếu có thể, hướng dẫn free space |
| **Corrupt** | Lỗi cấu trúc/không đọc được | Dừng writes, giữ nguồn, recovery/support |
| **MigrationNeeded** | Đang nâng schema | Progress, tránh concurrent writers |
| **MigrationFailed** | Không nâng cấp được | Không xóa DB, chỉ rõ đường hỗ trợ |
| **KeyUnavailable** | File/key chưa truy cập được | Unlock/auth theo policy, không coi corrupt |
| **Restoring** | Đang restore bản sao hợp lệ | Progress/validation/account scope |
| **RecoveredPartial** | Chỉ phục hồi một phần | Nêu hạn chế, không cam kết dữ liệu đầy đủ |

### 17.2. Thông điệp phù hợp với disk full

~~~text
Không thể lưu phiếu lúc này.

Thiết bị không còn đủ dung lượng để hoàn tất việc lưu.
Các thay đổi mới nhất chưa được xác nhận lưu.
Vui lòng giải phóng dung lượng rồi thử lại.

[Thử lưu lại]  [Trợ giúp]
~~~

Nếu dữ liệu nhập đang còn trong RAM, app có thể nói điều đó, nhưng **không hứa nó còn sau khi process bị kill**. Không tự biến UI Failed thành Saved chỉ vì người dùng đóng dialog.

### 17.3. Thông điệp khi store không mở được

~~~text
Không thể truy cập dữ liệu đã lưu trên thiết bị.

Ứng dụng chưa thể mở kho dữ liệu cục bộ.
Để tránh mất dữ liệu, ứng dụng sẽ không tự tạo
một kho rỗng thay thế kho hiện tại.

[Thử lại khi điều kiện thay đổi]  [Trợ giúp khôi phục]
~~~

Nếu lỗi do file protection hoặc key tạm unavailable, thông điệp phải khác corruption. Retry nên có điều kiện và giới hạn; đừng gửi người dùng vào một vòng lặp migration không thể hoàn tất chỉ bằng nhấn lại.

### 17.4. Không bắt đăng xuất hoặc xóa app để “sửa”

Logout/uninstall có thể làm mất bản nháp offline và khóa giải mã trong những thiết kế cụ thể. Nếu muốn gợi ý một thao tác có thể phá dữ liệu, phải có quy trình sản phẩm đã đánh giá hậu quả, backup và quyền. Trình bày một **mã hỗ trợ không nhạy cảm** thay vì stack trace, SQL hoặc thông tin người dùng.

## 18. Backup, restore và bảo mật dữ liệu phục hồi

Một backup đáng tin phải nhất quán, có schema version, đúng tài khoản, kiểm được checksum, có khóa giải mã và có đường test restore. Copy file SQLite đang ghi có thể thiếu WAL; backup sai đôi khi nguy hiểm hơn không backup.

### 18.1. Kịch bản backup/restore

1. Tạo fixture DB có outbox/attachment giả từ mục 3.
2. Tạo snapshot nhất quán bằng cơ chế backup thích hợp với SQLite/Core Data.
3. Lưu metadata schemaVersion, appBuild, createdAt, accountScope, checksum.
4. Validate bản backup độc lập trước khi dùng thay store hiện có.
5. Restore sang một môi trường test mới.
6. Mở lại bằng phiên bản app hỗ trợ.
7. Đối chiếu toàn bộ IDs, note/revision, FK, outbox và file ảnh.
8. Thử backup corrupt, hết hạn, sai tài khoản, thiếu key và schema mới hơn app.
9. Thử disk full giữa lúc tạo backup hoặc restore trong môi trường cô lập.
10. Đóng/mở app lần nữa, bảo đảm không tự chạy migration/restore lặp.

### 18.2. Backup nào phải từ chối?

| Trường hợp | Quy tắc an toàn |
|---|---|
| Checksum không khớp | Không overwrite store hiện tại |
| Khác account/tenant | Không restore vào phiên người khác |
| Schema mới hơn app | Không tự downgrade phá dữ liệu |
| Không có key hợp lệ | Không tạo key mới rồi nói dữ liệu đã mất |
| Snapshot thiếu transaction đã commit | Không dùng như backup nhất quán |
| Không đủ dung lượng restore | Không bắt đầu thao tác phá trạng thái |
| Backup cũ xung đột server | Reconcile trước khi upload |
| Bản backup duy nhất | Không xóa trước khi xác minh restore |

### 18.3. Android/iOS backup và key không đồng nghĩa nhau

**Android:** Room DB có thể nằm trong vùng dữ liệu app, nhưng chính sách Android backup, exclusions, Android Keystore key portability và dữ liệu nhạy cảm phải được thiết kế rõ. Không giả định DB được sao lưu là có thể giải mã trên mọi thiết bị mới.

**iOS:** Core Data/SwiftData stores, Application Support/Documents/Caches, file protection và Keychain có chính sách riêng. Cache có thể tái tải thường khác nháp offline không thể tạo lại. Test backup/restore theo cấu hình app/OS thực, không dựa vào tên thư mục để tuyên bố mọi thứ tự đồng bộ.

### 18.4. Telemetry không được thành bản sao dữ liệu cá nhân

~~~text
storageFailure.category = MIGRATION
schema.from = 1
schema.to = 2
appBuild = [phiên bản]
engine = SQLite
faultPoint = TEST_ONLY_after_ddl
errorCode = [mã không nhạy cảm]
readbackAfterRestart = FAILED
~~~

Không tự gửi SQL chứa nội dung thật, raw database, file ảnh, Keychain data hoặc bản ghi cá nhân qua analytics/crash report. Nếu recovery cần chuyển dữ liệu tới nhóm hỗ trợ, phải có cơ chế **bảo mật và đồng ý thích hợp**.

## 19. Ma trận kiểm thử corruption, disk full và migration

Mỗi test phải đối chiếu **hành vi ứng dụng, bản ghi sau khi mở lại, outbox, attachment và trạng thái quyền tài khoản**. Chỉ xác nhận exception đúng loại hoặc ứng dụng không crash là chưa đủ.

### 19.1. Corruption và lỗi mở database

| ID | Điều kiện mô phỏng | Kỳ vọng |
|---|---|---|
| **C01** | Working copy không phải SQLite | Không tự tạo DB rỗng, có trạng thái lỗi |
| **C02** | DB header bị hỏng | Không crash-loop, giữ nguồn recovery |
| **C03** | Page/index bị hỏng | Query thất bại có kiểm soát, không trả empty giả |
| **C04** | Integrity check không chạy được | Không coi database healthy |
| **C05** | SQLite cấu trúc đúng nhưng orphan outbox | Business validation phát hiện |
| **C06** | File chỉ đọc | Phân loại permission, không tự coi disk full |
| **C07** | Key tạm thời unavailable | Chờ điều kiện hợp lệ, không xóa DB |
| **C08** | Hai connection tranh khóa | BUSY/LOCKED có timeout/backoff giới hạn |
| **C09** | Backup thuộc account khác | Từ chối restore, không lộ dữ liệu |
| **C10** | Backup sai trạng thái WAL | Không overwrite bản đang tốt |
| **C11** | DB corrupt lúc offline | Không báo outbox đã synced |
| **C12** | Lỗi mở DB ngay startup | Recovery UI thay vì crash-loop |

### 19.2. Disk full và transaction

| ID | Điểm gây lỗi | Kỳ vọng |
|---|---|---|
| **F01** | Trước ghi ảnh | Không tạo attachment record đã lưu |
| **F02** | Giữa ghi staging file | Không dùng partial image như file hoàn chỉnh |
| **F03** | Trong UPDATE phiếu | Không báo Saved, kiểm rollback |
| **F04** | Sau UPDATE trước outbox INSERT | Transaction không bị half-commit |
| **F05** | Trong INSERT outbox | Không để draft mới thiếu pending operation |
| **F06** | COMMIT trả lỗi | Không báo success, reopen để kiểm |
| **F07** | COMMIT success rồi kill process | Reopen đọc đúng dữ liệu đã commit |
| **F08** | Không tạo được WAL/temp | Không xóa database/WAL để che lỗi |
| **F09** | Không đủ dung lượng tạo backup | Giữ nguyên bản hiện có |
| **F10** | Cleanup staging cũng lỗi | Có cơ chế reconcile khi restart |
| **F11** | Server ACK rồi DB không ghi được | Retry cùng operationID, không Create trùng |
| **F12** | User Save hai lần khi full | Không nhân thao tác nghiệp vụ |
| **F13** | Dung lượng được giải phóng | Retry đúng nháp/operation hiện hành |
| **F14** | DB và ảnh dùng khác volume | Phân loại đúng nơi phát sinh lỗi |
| **F15** | App background khi lưu | Không nói Saved khi chưa có kết quả tin cậy |

### 19.3. Migration và recovery

| ID | Test | Kỳ vọng |
|---|---|---|
| **M01** | Room v1→v2 chính xác | Schema lẫn tất cả dữ liệu đúng |
| **M02** | Upgrade trực tiếp v1→v4 | Có đường migration mọi version hỗ trợ |
| **M03** | Cài mới v4 | Không nhầm fresh install với migration |
| **M04** | Thiếu migration path | Không destructive fallback |
| **M05** | ALTER TABLE lỗi | Không để half-migration |
| **M06** | Data backfill fail giữa chừng | Rollback/recovery rõ ràng |
| **M07** | Schema validation fail | Không bỏ qua mismatch |
| **M08** | UNIQUE/NOT NULL mới không tương thích | Policy conflict, không xóa records âm thầm |
| **M09** | New FK gặp orphan | Test phát hiện quan hệ sai |
| **M10** | Legacy enum/status | Chuyển giá trị đúng ngữ nghĩa |
| **M11** | Disk full trong CREATE INDEX | Không phá dữ liệu cũ |
| **M12** | Kill app giữa migration | App mở lại an toàn, không crash-loop |
| **M13** | Migration commit rồi kill trước home | Không chạy lại migration |
| **M14** | Core Data lightweight migration hợp lệ | Giữ entities và relationships |
| **M15** | iOS model/mapping thiếu | Load error có recovery UI |
| **M16** | SwiftData migration không tương thích | Không tạo container rỗng giả |
| **M17** | Restore backup đúng account/key | ID/outbox/ảnh/checksum chính xác |
| **M18** | Restore backup corrupt/sai key | Từ chối, không overwrite |
| **M19** | Backup từ schema mới hơn app | Không tự downgrade phá data |
| **M20** | Account đổi sau restore | Không render dữ liệu ngoài quyền |

### 19.4. Tổ hợp rủi ro cao

Các ca riêng lẻ cần được bổ sung bằng những tổ hợp:

- **Migration + low storage + process bị kill** đúng lúc tạo index.
- **DB corrupt + offline + outbox chưa gửi** nên server không có đủ bản nháp.
- **Room migration + map attachment ngoài database** có thể tạo đường dẫn sai.
- **Core Data + thiết bị locked/file protection** có thể bị nhầm với corruption.
- **Server ACK + local commit full + worker retry** phải giữ idempotency.
- **Logout/account switch + restore backup** phải bảo vệ thông tin cá nhân.
- **Double tap Save + callback muộn** phải tránh tạo nhiều outbox operations.
- **App extension/multi-process cùng dùng store khi migration** phải có chính sách phối hợp quyền ghi.

### 19.5. Mẫu ghi bằng chứng

~~~text
Test ID       : DB-MIGRATION-FAIL-06
Build         : [phiên bản thật khi chạy test]
Device/OS     : [điền thiết bị]
Schema before : v1
Schema after  : v2
Fixture       : L-101..L-104, OP-102/103/104
Fault         : test-only throw sau ALTER TABLE
Expected      : Không mất record, không half-migrated
Observed      : [Chỉ điền sau khi chạy]
Data checks   : IDs, note, revision, FK, outbox, checksum
Evidence      : log đã ẩn dữ liệu, readback sau reopen
Status        : NOT_RUN trước khi chạy
~~~

Không tự ghi PASS khi chưa thực thi test. Cần đối chiếu **Observed** với **Expected** và lưu cách tái hiện.

## 20. Bài tập thực hành: FieldNotes gặp ba loại lỗi độc lập

### 20.1. Bộ dữ liệu thực hành

Các giá trị dưới đây là **dữ liệu giả định**, không chứa thông tin thật:

| Phiếu | revision | sync_state trước lỗi | outbox | Attachment |
|---|---:|---|---|---|
| L-101 | 4 | synced | Không pending | IMG-101-1 |
| L-102 | 7 | pending | OP-102 | IMG-102-1, IMG-102-2 |
| L-103 | 2 | needsAttention | OP-103 | Không có |
| L-104 | 1 | pending | OP-104 | IMG-104-1 |

Trong bài tập, schema v1 lưu trạng thái sync theo cấu trúc legacy; schema v2 thêm **sync_state** vào bảng inspections. Một ALTER TABLE có default pending **không đủ để bảo toàn trạng thái lịch sử**: v2 phải map được L-101 = synced, L-102 = pending, L-103 = needsAttention, L-104 = pending.

Giả định server dùng idempotency key theo operationID. **Chỉ OP-102** có tình huống server đã xác nhận trong một ca test riêng; OP-103/104 chưa có ACK. Không có thông tin cho rằng bản backup trên thiết bị sản phẩm đã hợp lệ. **Các ca A/B/C dưới đây độc lập, không cộng dồn hậu quả.**

### 20.2. Ba ca thử lỗi

**Ca A — Corruption:** Working copy của database v1 có page bị hỏng và truy vấn đọc bảng quan trọng không thành công. Test fixture chuẩn còn nguyên trong test harness, nhưng trong tình huống sản phẩm giả định **không biết có bản backup hợp lệ hay không**.

**Ca B — Disk full:** Khi lưu chỉnh sửa L-104, repository đã gọi UPDATE rồi INSERT OP-104 trong **cùng một transaction** gặp lỗi full trước COMMIT.

**Ca C — Migration failure:** Migration v1→v2 chạy ALTER TABLE rồi một test-only fault hook ném exception trước backfill và validate. App v2 không mở được database; cần xác minh trạng thái store sau lỗi thay vì đoán rollback.

### 20.3. Yêu cầu học viên

1. Phân loại A/B/C thành lỗi storage/engine/migration.
2. Nêu **bốn bất biến dữ liệu** bắt buộc giữ trong mọi ca.
3. Với A, lập quy trình chẩn đoán/recovery không xóa DB.
4. Với B, xác định trạng thái L-104/OP-104 khi transaction rollback đúng và cách kiểm sau reopen.
5. Viết thông điệp UI khi user chưa được xác nhận Save.
6. Với C, thiết kế migration test có fault hook và các assert schema/version/data.
7. Đề xuất mapping legacy sync state sang v2 cho cả bốn phiếu.
8. Trình bày cách tạo backup WAL-consistent.
9. Đưa ra ba lỗi do attachment lưu ngoài SQLite transaction.
10. Tạo tối thiểu **12 test cases** từ mục 19 có fault point, expected và evidence.
11. Viết pseudocode giao dịch Save với operationID ổn định.
12. Giải thích tại sao server đã xử lý OP-102 thì retry phải dùng **cùng operationID**.
13. So sánh cách phát hiện migration failure giữa Room và Core Data/SwiftData.
14. Xây **release gates** liên quan mất dữ liệu, crash-loop, duplicate và quyền tài khoản.
15. Nêu cách xử lý lỗi khi user muốn tiếp tục làm việc offline nhưng store chưa mở được.

### 20.4. Đáp án tự đối chiếu cho Ca A

~~~text
Open error
  -> classify: CORRUPT, NOTADB, IOERR, key unavailable?
  -> stop destructive writes
  -> protect original store
  -> check official backup/recovery path
  -> validate version/account/key/checksum
  -> restore only if backup is safe
  -> recheck IDs/outbox/attachments and permissions
~~~

Không được kết luận đã khôi phục đủ bốn phiếu khi đề bài **không cung cấp bản backup đáng tin trên thiết bị sản phẩm**. Server có thể đã có L-101 nhưng chưa chắc có L-102/103/104. Tạo database rỗng rồi báo “Chưa có phiếu” là lỗi.

### 20.5. Đáp án cho Ca B

Nếu UPDATE và INSERT thuộc cùng transaction và rollback đúng khi lỗi trước COMMIT, trạng thái sau reopen phải bằng trạng thái **trước giao dịch**; không còn update lẻ thiếu outbox. Nhưng nếu lỗi xảy ra ở ranh giới commit và outcome không rõ, phải đọc lại theo localId/operationId, không tự suy rằng transaction chắc chắn thành công hoặc thất bại.

Thông điệp:

~~~text
Không thể lưu phiếu L-104 vì thiết bị thiếu dung lượng.
Những thay đổi mới nhất chưa được xác nhận lưu.
Giải phóng dung lượng rồi thử lại.
~~~

Nội dung có thể còn trong form RAM nhưng không được hứa sẽ sống qua process death nếu chưa commit.

### 20.6. Đáp án cho Ca C

Một bài làm đạt phải kiểm **error state**, **version/schema thực sau thất bại**, **các ID/nội dung/outbox/ảnh vẫn được bảo vệ**, và test chạy lại migration đúng. Không được sửa schema version thủ công để vượt validation, cũng không bật destructive migration.

Mapping kỳ vọng:

~~~text
L-101 -> synced
L-102 -> pending
L-103 -> needsAttention
L-104 -> pending
~~~

Default pending có thể là bước trung gian, không phải kết quả cuối. Nếu backfill không hoàn tất, migration phải fail có kiểm soát.

### 20.7. Đáp án về server ACK và idempotency

~~~text
OP-102 gửi server -> server xử lý đúng một nghiệp vụ
Local DB full -> chưa ghi nhận ACK
Worker restart -> reconcile hoặc retry với OP-102
~~~

Nếu retry bằng một operationID mới, server có thể hiểu đó là **ý định tạo mới**, gây duplicate. Chỉ khi repository đã ghi nhận ACK bền vững mới hiển thị trạng thái synced theo hợp đồng.

### 20.8. Tiêu chí chấm bài

Bài đạt khi phân biệt được **corruption / disk full / migration**, có invariant và readback sau restart, không che lỗi bằng empty DB, không xóa WAL, hiểu giới hạn transaction với file ảnh, giữ outbox idempotent, xử lý đúng business state qua migration và có kế hoạch kiểm thử tái hiện dùng dữ liệu giả. Không được tự tuyên bố test đã PASS hoặc đã phục hồi đủ dữ liệu khi thiếu bằng chứng.

## 21. Những anti-pattern thường gặp

1. Bắt mọi exception rồi trả **emptyList** và hiện “Chưa có phiếu”.
2. Xóa database khi corrupt để app khởi động lại.
3. Copy chỉ file DB chính trong khi WAL vẫn còn các commit.
4. Xóa WAL/SHM hoặc chạy VACUUM bừa bãi để “sửa”.
5. Tưởng chỉ khi còn 0 byte mới gặp SQLITE_FULL.
6. Dựa vào preflight capacity, không bắt write error thực.
7. Báo Saved ngay khi user nhấn nút.
8. Báo Synced khi server ACK nhưng DB chưa lưu kết quả.
9. Retry Create với operationID mới sau timeout.
10. Test migration bằng cách **gỡ app rồi cài mới**.
11. Chỉ kiểm schema mà không kiểm dữ liệu/outbox/ảnh.
12. Cho mọi legacy record thành pending mà không xét state cũ.
13. Bật **fallbackToDestructiveMigration** cho dữ liệu offline không thể tạo lại.
14. Dùng **fatalError** khi Core Data persistent store load fail.
15. Tạo Core Data/SwiftData store rỗng thay store lỗi.
16. Tự sinh encryption key mới khi key cũ tạm unavailable.
17. Ghi file ảnh + DB nhưng không có staging/reconciliation.
18. Xóa ảnh dựa vào những row đang xuất hiện ở viewport.
19. Làm đầy ổ phát triển/CI dùng chung để thử lỗi.
20. Gọi fake StorageFull test là “đã kiểm lỗi ENOSPC thật”.
21. Đưa raw DB, SQL, ảnh, token hoặc key vào crash report.
22. Không phối hợp migration khi nhiều process/extension dùng cùng store.
23. Coi một lần process death test bằng chứng chống mọi power loss.
24. Chỉ kiểm app không crash, bỏ qua dữ liệu bị mất/sai quyền.

## 22. Checklist trước khi phát hành

### 22.1. Giao dịch và dữ liệu

- [ ] Có fixture schema cũ, IDs, outbox, attachments và checksum.
- [ ] Các ghi nghiệp vụ liên quan dùng transaction đúng phạm vi.
- [ ] UI chỉ báo Saved sau commit được xác nhận.
- [ ] UI chỉ báo Synced sau server ACK được lưu đúng hợp đồng.
- [ ] OperationID ổn định và server idempotency khi retry.
- [ ] Có readback sau restart, không chỉ bắt exception.
- [ ] File ảnh có staging và recovery/reconciliation.
- [ ] Không dựa vào state RAM để bảo vệ dữ liệu đã hứa bền vững.

### 22.2. Corruption, disk full và migration

- [ ] Test corrupt file trên bản sao, không dùng dữ liệu production.
- [ ] Không tự xóa DB/WAL khi mở hoặc đọc thất bại.
- [ ] Phân loại CORRUPT/NOTADB/FULL/IOERR/READONLY/BUSY đúng.
- [ ] Test full trước/trong commit và khi ghi ảnh.
- [ ] Không dựa riêng vào số byte khả dụng.
- [ ] Có migration path cho mọi schema version còn hỗ trợ.
- [ ] Test Room migration/Core Data model fixture từ phiên bản cũ.
- [ ] Test lỗi giữa migration và restart sau migration thành công.
- [ ] Không dùng destructive fallback với local pending data.
- [ ] Migration không tự phát side effects network không idempotent.
- [ ] iOS store load failure có UI phục hồi, không crash-loop.
- [ ] Phân biệt key unavailable/file protection với corruption.

### 22.3. Backup, quyền và vận hành

- [ ] Backup nhất quán với WAL, có version/account/checksum.
- [ ] Backup sai account, key hoặc checksum bị từ chối.
- [ ] Quy trình phục hồi một phần có thông báo trung thực.
- [ ] Thử lỗi trên emulator/simulator hoặc volume test cô lập.
- [ ] Không làm đầy ổ hệ thống chung.
- [ ] Logs/telemetry không lộ token, SQL data, file ảnh hoặc khóa.
- [ ] Có chính sách Keystore/Keychain/backup portability.
- [ ] Không mất outbox/nháp offline do restore hoặc logout.
- [ ] Có owner, severity và đường hỗ trợ khi không thể tự phục hồi.

### 22.4. Evidence và release gates

- [ ] Test report có build, OS/device, schema before/after, fixture, fault point.
- [ ] Expected và Observed tách biệt; chỉ PASS sau chạy thực tế.
- [ ] Có regression test cho corruption, full, migration và account switch.
- [ ] **Chặn release** nếu dữ liệu đã báo lưu mất ngoài hợp đồng.
- [ ] **Chặn release** nếu app tự xóa local offline data để che lỗi.
- [ ] **Chặn release** nếu retry/migration gây duplicate operations.
- [ ] **Chặn release** nếu restore làm lộ dữ liệu khác tài khoản.
- [ ] **Chặn release** nếu lỗi storage phổ biến gây crash-loop không có recovery.

**Kết luận:** kiểm thử **database hỏng, hết dung lượng và migration thất bại** không kết thúc ở việc nhận đúng exception. Kết quả cần chứng minh **transaction, outbox, attachment và dữ liệu đã lưu có còn đúng**, người dùng được thông báo trung thực và recovery an toàn. Với SQLite/Room trên Android hay Core Data/SwiftData trên iOS, nguyên tắc chung là **không che lỗi bằng kho rỗng, không xóa nguồn khi chưa xác minh khả năng phục hồi, và không hứa đã lưu hoặc đã đồng bộ khi chưa có bằng chứng tương ứng**.
