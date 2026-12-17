# Quản lý migration dữ liệu cục bộ và chiến lược phục hồi

## 1. Một lần nâng cấp ứng dụng có thể làm mất những dữ liệu nào?

Ứng dụng di động thường có dữ liệu **không thể khôi phục chỉ bằng tải lại từ máy chủ**: bản nháp chưa đồng bộ, thao tác lưu đang chờ mạng, ảnh được chụp nhưng chưa upload, cấu hình bảo mật theo tài khoản, token được bảo vệ bằng Keychain/Keystore và metadata để chống gửi trùng. Khi đổi schema, thay thư viện lưu trữ hoặc phát hành bản mới, một lỗi migration có thể khiến ứng dụng **không mở được cơ sở dữ liệu**, đọc dữ liệu sai tài khoản, hiển thị danh sách rỗng giả hoặc xóa thao tác chưa gửi.

**Migration tốt không chỉ tạo được bảng mới; nó phải giữ đúng nghĩa của dữ liệu và có đường xử lý khi thất bại.** Nếu không chứng minh được rằng một bản nháp của người dùng vẫn thuộc đúng tài khoản và còn chờ đồng bộ sau khi nâng cấp, việc ứng dụng khởi động nhanh hơn không phải là thành công.

Bài thuộc chương **Bảo trì và nâng cấp** của học phần **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS native, làm việc với SDK, vòng đời ứng dụng, quyền, lưu trữ ngoại tuyến, background jobs và lựa chọn đa nền tảng khi phù hợp. **SPECIAL_NOTE được giao rỗng**; không có PRACTICE_CONTEXT bổ sung. Dữ liệu của ứng dụng **FieldNotes** phía dưới là **fixture tổng hợp độc lập do bài này tạo**, không phải số liệu hay hệ thống đang hoạt động.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **schema migration, data migration, file layout migration, encryption-key migration, cache rebuild và restore**.
2. Lập **version graph** để nâng từ nhiều bản cũ tới bản mới, kể cả skip-version upgrades.
3. Định nghĩa **invariants**: số bản ghi, owner isolation, stable IDs, nội dung nguyên vẹn, pending operations và quan hệ foreign key.
4. Thiết kế migration có **transaction, validation, error classification, free-space check, cancellation/restart policy** và idempotency hợp lý.
5. Sử dụng **Room migrations/AutoMigration/MigrationTestHelper** trên Android; **Core Data lightweight/staged/manual migrations** và **SwiftData VersionedSchema/SchemaMigrationPlan** trên iOS.
6. Nhận biết rủi ro **fallbackToDestructiveMigration, auto-delete-and-recreate, xóa dữ liệu để chữa crash** và các trường hợp chỉ được phép reset cache tái tạo được.
7. Bảo vệ **SQLite WAL/shm, attachments, outbox, key material, backup consistency và privacy** khi sao lưu/khôi phục.
8. So sánh **rollback binary, downgrade schema, forward-fix, restore verified snapshot** trong các tình huống khác nhau.
9. Xây bộ **migration tests, fault injection, Gherkin và release gate** trước khi rollout.
10. Tính toán đúng fixture V4→V5→V6, đánh giá kết quả có điều kiện và giữ lịch sử bằng chứng.

## 2. Migration là gì, restore là gì và thao tác nào không nên gọi là migration?

| Thuật ngữ | Mục tiêu | Ví dụ FieldNotes | Rủi ro |
|---|---|---|---|
| **Schema migration** | Đổi cấu trúc DB mà giữ semantic data | Tách nội dung ghi chú khỏi metadata | Mất cột, lỗi khóa ngoại. |
| **Data migration** | Chuyển giá trị/ý nghĩa, backfill, normalize | Chuyển trạng thái PENDING thành persistent outbox | Mất operation hoặc gửi trùng. |
| **File layout migration** | Chuyển directory/tên file/metadata | Đổi nơi lưu ảnh chưa upload | File mồ côi, mất attachment. |
| **Key/crypto migration** | Chuyển encryption format hoặc key envelope | Rewrap DB key bằng khóa mới | Mất key, DB không thể giải mã. |
| **Cache rebuild** | Xóa/recompute dữ liệu *có thể tái tạo* | Cache ảnh thumbnails từ remote | Tốn mạng, ảnh remote có thể không còn. |
| **Backup** | Tạo bản sao nhất quán trước sự cố | Snapshot SQLite và attachments đã xác minh | Snapshot không nhất quán/lộ dữ liệu. |
| **Restore** | Phục hồi từ backup được xác minh | Khôi phục trước migration hỏng | Dữ liệu mới có thể bị ghi đè. |
| **Rollback app** | Phát lại binary phiên bản cũ | Quay R6→R5 sau UI bug | Binary cũ có thể không đọc DB V6. |
| **Forward-fix** | Phát bản mới sửa lỗi mà giữ schema hiện có | R6.1 đọc V6 và sửa editor | Cần test/hạ tầng phát hành. |

### 2.1. Data migration không đồng nghĩa đồng bộ với server

Migration chuyển biểu diễn local **V4→V5** dù điện thoại hoàn toàn offline. Sync gửi thay đổi đã lưu lên server sau này; hai hoạt động khác nhau về **giao dịch, retry và tính nhất quán**. Không buộc migration phải đợi Internet nếu dữ liệu local có thể được chuyển an toàn.

### 2.2. Không coi xóa app rồi cài lại là phục hồi

Uninstall thường xóa dữ liệu trong sandbox ứng dụng; backup của OS/cloud có thể không tồn tại hoặc không bao gồm tất cả dữ liệu. Nếu người dùng có **bản nháp chưa sync**, câu “đăng nhập lại sẽ tải hết từ server” có thể sai và gây mất dữ liệu vĩnh viễn.

### 2.3. Tên version của app khác version schema

**App 6.0.0** có thể đọc **DB schema V5**; **App 6.0.1** có thể vẫn dùng V5; một bản **6.1.0** mới tạo V6. Tách **app build/versionCode/buildNumber, database schema version, payload protocol version, encryption format version**. Không lấy tên release để tự tăng schema version khi cấu trúc không đổi.

## 3. Bất biến dữ liệu cần được ký thành hợp đồng trước khi nâng cấp

Với FieldNotes, những điều dưới đây là **bắt buộc**:

- **I01 – No loss:** Một ghi chú local hợp lệ tồn tại trước migration vẫn tồn tại sau migration, trừ khi sản phẩm có quy tắc xóa được phê duyệt riêng.
- **I02 – Content equality:** Title, body, note ID, owner ID và timestamp của ghi chú giữ nguyên theo loại dữ liệu/encoding đã định.
- **I03 – Owner isolation:** Ghi chú tài khoản **USER-A** không được hiển thị hoặc đồng bộ qua session **USER-B**.
- **I04 – Pending durability:** Mọi ghi chú **PENDING** còn một đường gửi lại hợp lệ sau migration.
- **I05 – No false success:** Không biến trạng thái **PENDING** thành **SYNCED** chỉ vì copy bảng thành công.
- **I06 – Exactly-once local identity:** Không thêm bản ghi note/content/outbox trùng do app crash và mở lại.
- **I07 – Relational integrity:** Khóa ngoại, uniqueness và check constraints vẫn hợp lệ.
- **I08 – Recoverable failure:** Khi migration chưa hoàn thành, app không tự tạo DB trống đè lên DB của người dùng; phải có state lỗi/khôi phục an toàn.
- **I09 – Minimal disclosure:** Backup/diagnostics không chứa bản nháp, token hoặc key nhạy cảm không được phép.
- **I10 – Forward compatibility:** App và server/worker trong rollout hiểu đúng payload/outbox version ở phạm vi đã công bố.

**Thành công không chỉ là đếm số bản ghi.** Một DB có 6 ghi chú sau migration vẫn có thể hỏng nếu 1 body bị cắt, owner đổi hoặc thao tác PENDING mất. Cần kiểm **row counts + per-record IDs/owner/body + outbox semantics + FK + restore**.

### 3.1. Đặt oracle có thể kiểm bằng truy vấn

Ví dụ **notes_count_before = notes_count_after**, **outbox_after = PENDING_before**, và mỗi note có đúng **một note_content**. Kiểm tập **(note_id, owner_id, title, body, updated_at_ms)** trước/sau, không chỉ tổng COUNT.

### 3.2. Không tính dữ liệu server như một bản sao bảo đảm

Một bản nháp PENDING có thể **chưa từng đến server**. Nếu reset DB rồi re-download từ API, chỉ thấy ghi chú đã sync, các bản pending sẽ mất. Phân loại rõ **remote-reconstructable cache** và **user-authored unsynced state** trước khi đề xuất reset.

### 3.3. Dữ liệu cá nhân và local encryption là một bất biến riêng

Giữ nguyên dữ liệu không có nghĩa sao chép file SQLite vào chỗ bất kỳ, log nội dung hoặc bỏ khóa mã hóa để đọc nhanh. Một phương án phục hồi phải **duy trì key ownership, encryption, access control, retention và user consent** như trước.

## 4. Fixture FieldNotes V4: sáu ghi chú, hai tài khoản

Giả định app có một cơ sở dữ liệu **V4** với bảng:

~~~sql
-- Schema V4 synthetic, không phải lược đồ sản xuất.
CREATE TABLE notes (
    note_id TEXT NOT NULL PRIMARY KEY,
    owner_id TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    updated_at_ms INTEGER NOT NULL,
    sync_state TEXT NOT NULL
        CHECK (sync_state IN ('SYNCED', 'PENDING'))
);
~~~

**note_id** là ID ổn định và duy nhất toàn bộ local DB trong fixture; **owner_id** là danh tính tài khoản nội bộ. **updated_at_ms** được giữ dưới dạng số nguyên epoch milliseconds và **không đổi nghĩa/timezone** trong migration. V4 chưa có bảng persistent outbox: các note **PENDING** dựa vào cột **sync_state** để được worker tìm khi có mạng.

### 4.1. Dữ liệu đầu vào cố định

| note_id | owner_id | title | body | updated_at_ms | sync_state |
|---|---|---|---|---:|---|
| **N01** | USER-A | Họp | A-local-1 | 1700000001000 | SYNCED |
| **N02** | USER-A | Bản nháp | A-local-2 | 1700000002000 | PENDING |
| **N03** | USER-A | Đi thực địa | A-local-3 | 1700000003000 | PENDING |
| **N04** | USER-B | Công việc | B-local-4 | 1700000004000 | SYNCED |
| **N05** | USER-B | Chưa gửi | B-local-5 | 1700000005000 | PENDING |
| **N06** | USER-B | Danh sách | B-local-6 | 1700000006000 | SYNCED |

### 4.2. Kết quả bắt buộc trước khi chuyển phiên bản

| Chỉ số | Kết quả V4 |
|---|---:|
| Tổng ghi chú | **6** |
| Ghi chú USER-A | **3** |
| Ghi chú USER-B | **3** |
| SYNCED | **3** |
| PENDING | **3** |
| PENDING USER-A | **2** |
| PENDING USER-B | **1** |

Không cộng số của các bài độc lập khác vào fixture này. **N02/N03/N05** là ba ghi chú cần giữ đường gửi lại sau migration; các trường hợp fail, empty database và downgrade ở những phần sau được nêu **riêng**, không phải đã xảy ra cho bộ sáu ghi chú này.

### 4.3. Vì sao chọn hai tài khoản?

Một migration có thể giữ đủ sáu bản ghi nhưng join/sync không lọc **owner_id**. Nếu app vừa chuyển từ USER-A sang USER-B, một worker cũ của A có thể gửi note B hoặc cập nhật cache A vào UI B. Bài bắt buộc kiểm **row ownership** và **session generation** sau mở DB.

## 5. Đích V5 và V6: từ một bảng sang source of truth và outbox

Mục tiêu **V5** tách body khỏi metadata, đồng thời bổ sung **outbox bền vững** cho ghi chú đang chờ sync:

~~~sql
-- Đích V5 trong fixture (schema được dùng để mô tả migration).
CREATE TABLE notes (
    note_id TEXT NOT NULL PRIMARY KEY,
    owner_id TEXT NOT NULL,
    title TEXT NOT NULL,
    updated_at_ms INTEGER NOT NULL,
    sync_state TEXT NOT NULL
        CHECK (sync_state IN ('SYNCED', 'PENDING'))
);

CREATE TABLE note_content (
    note_id TEXT NOT NULL PRIMARY KEY
        REFERENCES notes(note_id) ON DELETE CASCADE,
    body TEXT NOT NULL
);

CREATE TABLE outbox (
    op_id TEXT NOT NULL PRIMARY KEY,
    owner_id TEXT NOT NULL,
    note_id TEXT NOT NULL
        REFERENCES notes(note_id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind = 'UPSERT_NOTE'),
    status TEXT NOT NULL CHECK (status IN ('PENDING', 'IN_FLIGHT')),
    payload_version INTEGER NOT NULL DEFAULT 5
);
~~~

**Sơ đồ định nghĩa đúng ba bảng mới; không thực thi trực tiếp trên V4 đang có bảng notes cùng tên.** Quy trình thực tế tạo bảng tạm, copy/validate, đổi tên hoặc dùng migration framework trong transaction; xem mục 9–11.

### 5.1. ID của thao tác khôi phục từ V4

Quy ước **chỉ trong fixture**: với mỗi note V4 có **sync_state=PENDING**, tạo **một op_id**:

| note_id | owner_id | op_id | kind | status | payload_version |
|---|---|---|---|---|---:|
| N02 | USER-A | migrate-v5:N02 | UPSERT_NOTE | PENDING | 5 |
| N03 | USER-A | migrate-v5:N03 | UPSERT_NOTE | PENDING | 5 |
| N05 | USER-B | migrate-v5:N05 | UPSERT_NOTE | PENDING | 5 |

**op_id deterministic** trong fixture giúp đối chiếu; production cần một **stable, collision-safe operation ID** từ domain rule/UUID, không nối tùy tiện dữ liệu user vào tên toàn cục. Server phải hỗ trợ **idempotency** hoặc deduplication theo operation identity và owner. Một outbox row thể hiện **cần đồng bộ**, không phải chứng cứ server đã nhận.

### 5.2. Kết quả V5 đúng

| Bảng/chỉ số | Expected |
|---|---:|
| notes | **6** |
| note_content | **6** |
| outbox | **3** |
| outbox USER-A | **2** |
| outbox USER-B | **1** |
| Ghi chú bị đổi nội dung | **0** |
| Ghi chú bị đổi owner | **0** |
| Trạng thái tự chuyển PENDING→SYNCED | **0** |
| Vi phạm foreign key | **0** |

V5 **không tự đẩy sync** trong transaction migration. App chỉ bắt đầu worker sau khi DB V5 được mở, validation và account/sync policy cho phép.

### 5.3. V6 bổ sung metadata để xử lý retry

V6 **không tách/chuyển thêm note**. Nó thêm vào outbox cột **retry_after_ms INTEGER NOT NULL DEFAULT 0** và vào notes cột **server_revision TEXT NULL**. Do đó sau V5→V6: notes=6, note_content=6, outbox=3, các op IDs/owners không đổi, mọi retry_after_ms=0, server_revision=NULL. **NULL revision** có nghĩa chưa biết revision từ server, không phải giá trị revision “0”.

~~~sql
-- Bước bổ sung V5 -> V6 (trên lược đồ V5 hợp lệ).
ALTER TABLE outbox
    ADD COLUMN retry_after_ms INTEGER NOT NULL DEFAULT 0;
ALTER TABLE notes
    ADD COLUMN server_revision TEXT;
~~~

**Không coi hai lệnh ALTER độc lập là một migration atomic nếu tự chạy ngoài transaction.** Room/Core Data/SwiftData có cơ chế migration riêng; cần triển khai theo framework và test state sau crash.

## 6. Đường đi phiên bản và bài toán người dùng bỏ qua nhiều bản cập nhật

~~~mermaid
flowchart LR
    V4["DB V4: 1 notes table"] --> M45["MIGRATION 4 → 5: split + outbox"]
    M45 --> V5["DB V5: notes, content, outbox"]
    V5 --> M56["MIGRATION 5 → 6: add retry/revision"]
    M56 --> V6["DB V6: latest"]
    X["App R4 with DB V4"] --> A["User skips R5"]
    A --> B["Installs R6 directly"]
    B --> M45
    B --> M56
~~~

Một ứng dụng có thể ở **DB V4** rồi nâng trực tiếp lên **app có schema V6**. Cần có **đường migration đầy đủ 4→5→6** hoặc một **4→6** được thiết kế/kiểm thử tương đương. Không chỉ test 5→6 vì đó là phiên bản developer đang sử dụng.

### 6.1. Các đường cần test

| Nguồn | Đích | Kỳ vọng |
|---|---|---|
| V4 | V5 | Split body + 3 outbox ops đúng invariant. |
| V5 | V6 | Có retry/revision fields, không mất records. |
| V4 | V6 | Chạy đủ path, preserve note/content/outbox. |
| Empty V4 | V6 | Không crash/không sinh phantom operations. |
| Fresh install V6 | V6 | Tạo schema mới với 0 notes/outbox. |
| V6 | V6 mở lại | Không chạy lại migration/copy. |
| V6 | App chỉ hiểu V4 | **Downgrade incompatibility** phải được xét, không tự reset. |

### 6.2. “Đã chạy migration một lần” là điều kiện về schema

Migration framework theo version graph và version metadata giúp tránh chạy lại đường cũ sau thành công. Với migration tự viết, **không chỉ lưu Boolean migrationDone ở SharedPreferences/UserDefaults**: flag ngoài DB có thể cập nhật lệch với transaction SQLite. Dùng **schema version & transaction** làm nguồn sự thật, còn checkpoint phụ cần có protocol crash-safe.

### 6.3. Không ghi đè DB mới bằng bản backup cũ không kiểm version

Restore một snapshot V4 sau khi app R6 đã mở V6 có thể cần chạy lại 4→5→6. Nếu một backup của **USER-A** bị restore vào session **USER-B** mà không kiểm owner/encryption key, ứng dụng có thể lộ dữ liệu. **Version và owner là metadata bắt buộc của recovery**, không phải chỉ tên file.

## 7. Migration order trong vòng đời ứng dụng

**Trước khi UI cho đọc/ghi**: xác nhận store/version, kiểm policy, thực hiện migration, validate, rồi mới cung cấp repository cho người dùng. Không chạy migration dài trên main thread làm app ANR/hang; đồng thời không render nội dung cũ chưa phân quyền vào màn hình trước khi local database được xác nhận.

~~~mermaid
flowchart TD
    START["Cold launch / process recreate"] --> LOCK["Single migration owner / pause writers"]
    LOCK --> SPACE{"Storage, key access, store version valid?"}
    SPACE -- "No" --> HOLD["Safe recovery UI; preserve original"]
    SPACE -- "Yes" --> SNAP["Optional consistent encrypted checkpoint"]
    SNAP --> MIG["Migrate V4 → V5 → V6"]
    MIG --> CHECK{"Data/owner/FK/outbox validation PASS?"}
    CHECK -- "No" --> HOLD
    CHECK -- "Yes" --> OPEN["Open repositories to correct session"]
    OPEN --> UI["Enable local create/edit/save"]
    UI --> SYNC["Schedule safe, idempotent sync later"]
~~~

### 7.1. Startup state machine gợi ý

**NOT_OPENED → CHECKING → MIGRATING → VERIFYING → READY**, hoặc **RECOVERY_REQUIRED/UNSUPPORTED_VERSION/KEY_UNAVAILABLE/LOW_STORAGE**. Tránh giải quyết bằng “bật nút tạo sớm rồi DB tự migrate ở background”: hai luồng có thể ghi vào schema khác nhau.

### 7.2. Không dùng progress 100% dựa trên từng SQL statement

Một migration có thể gồm copy millions rows, rebuild indexes, fsync và verification; phần cuối có thể tốn nhiều thời gian. Progress UI nên có **phases** và thông báo “Đang nâng cấp dữ liệu trên thiết bị, không thoát ứng dụng” khi phù hợp; không hứa 100% khi còn integrity check/commit.

### 7.3. Nếu người dùng chuyển tài khoản trong lúc migration?

Migration **schema-level** của DB có thể thực hiện trên dữ liệu nhiều tài khoản, nhưng mở repository sau đó phải dựa vào **active owner/session generation**. Không để một task của USER-A sau khi unlock cập nhật state UI của USER-B; cần lock/owner checks và cancel/stale-response protection.

## 8. Tính nhất quán: atomic transaction không giải quyết mọi thứ

SQLite hỗ trợ **transaction**: các thay đổi schema/data thuộc transaction có thể được **commit hoặc rollback** như một đơn vị trong giới hạn engine/filesystem đúng cách; framework migrations thường điều phối transaction. Nhưng một giao dịch DB **không tự bao gồm external files, Keychain/Keystore, network sync hoặc ảnh upload lên server**.

### 8.1. Nguyên tắc giao dịch

- **Tất cả SQL đổi notes/content/outbox và version metadata** phải đi trong cơ chế transaction của migration framework.
- **Không gọi network API** hoặc đợi authorization callback bên trong SQLite transaction; sẽ giữ lock lâu và tạo lỗi khi mạng mất.
- **Không tự BEGIN/COMMIT bên trong Room migration callback** nếu framework đang quản lý transaction; điều này có thể làm nesting/lock semantics sai.
- Sau migration, **đọc/kiểm lại dữ liệu** trước khi mở repo. Các điều kiện có thể kiểm trong transaction nên được kiểm trước commit; recovery snapshot vẫn có ích cho lỗi ngoài transaction.

### 8.2. File attachment cần giao thức riêng

Giả sử N02 có ảnh **IMG-02.jpg** bên ngoài SQLite. Thay vị trí ảnh không nằm trong DB transaction; giữa lúc move file và update DB, app có thể bị kill. Cần cơ chế **prepare-copy → verify checksum → atomic rename nếu filesystem hỗ trợ → update DB pointer → deferred cleanup** với journal/checkpoint đủ để restart an toàn. Không xóa nguồn trước khi bản đích được xác minh.

### 8.3. WAL làm “copy một tệp .db” trở nên nguy hiểm

SQLite ở **WAL mode** có thể có dữ liệu committed trong tệp **-wal** chưa checkpoint vào tệp main **.db**. Copy mỗi **.db** khi app vẫn ghi có thể tạo backup **thiếu giao dịch**, không nhất quán với metadata. Ưu tiên **SQLite Online Backup API, VACUUM INTO** theo điều kiện hỗ trợ hoặc **quiesce/close DB và sao chép bộ file đúng cách**. Xem [SQLite Online Backup API](https://www.sqlite.org/backup.html).

## 9. Thiết kế SQL V4→V5: copy có kiểm chứng rồi mới bỏ bảng cũ

Biến đổi V4→V5 **không phải chỉ thêm một cột**, vì nó tách **notes.body** thành **note_content**, đồng thời sinh outbox từ các hàng **PENDING**. Vì vậy đây là **manual data migration** và phải có các bước đủ rõ để kiểm.

### 9.1. Kịch bản SQL đầy đủ trên fixture

~~~sql
-- Chỉ minh họa trên bản sao DB V4 trong lab; không chạy vô điều kiện
-- trên dữ liệu thật. Kiểm schema thực, SQLite version và storage trước.
BEGIN IMMEDIATE TRANSACTION;

-- 1. Giữ bảng cũ bên trong transaction, chưa xóa dữ liệu.
ALTER TABLE notes RENAME TO legacy_notes_v4;

-- 2. Tạo V5 đúng schema đã công bố ở mục 5.
CREATE TABLE notes (
    note_id TEXT NOT NULL PRIMARY KEY,
    owner_id TEXT NOT NULL,
    title TEXT NOT NULL,
    updated_at_ms INTEGER NOT NULL,
    sync_state TEXT NOT NULL
        CHECK (sync_state IN ('SYNCED', 'PENDING'))
);
CREATE TABLE note_content (
    note_id TEXT NOT NULL PRIMARY KEY
        REFERENCES notes(note_id) ON DELETE CASCADE,
    body TEXT NOT NULL
);
CREATE TABLE outbox (
    op_id TEXT NOT NULL PRIMARY KEY,
    owner_id TEXT NOT NULL,
    note_id TEXT NOT NULL
        REFERENCES notes(note_id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind = 'UPSERT_NOTE'),
    status TEXT NOT NULL CHECK (status IN ('PENDING', 'IN_FLIGHT')),
    payload_version INTEGER NOT NULL DEFAULT 5
);

-- 3. Copy nguyên giá trị metadata/owner/time.
INSERT INTO notes
    (note_id, owner_id, title, updated_at_ms, sync_state)
SELECT note_id, owner_id, title, updated_at_ms, sync_state
FROM legacy_notes_v4;

-- 4. Copy nguyên body, không trim/normalize/đổi encoding.
INSERT INTO note_content (note_id, body)
SELECT note_id, body
FROM legacy_notes_v4;

-- 5. Chuyển các pending notes thành pending operations.
-- op_id này chỉ an toàn theo giả định ID toàn cục của fixture.
INSERT INTO outbox
    (op_id, owner_id, note_id, kind, status, payload_version)
SELECT 'migrate-v5:' || note_id,
       owner_id, note_id, 'UPSERT_NOTE', 'PENDING', 5
FROM legacy_notes_v4
WHERE sync_state = 'PENDING';

-- 6. Các bước kiểm đếm/đối soát dữ liệu phải PASS trước bước xóa.
-- Trong triển khai thật, code sẽ ABORT/ROLLBACK nếu invariant sai.
-- Không thể chỉ chạy SELECT rồi mặc định rằng kết quả đạt.

DROP TABLE legacy_notes_v4;
COMMIT;
~~~

**Đây là thuật toán SQL phục vụ học tập**, không phải script đã chạy hoặc đã xác minh trên mọi SQLite/Room version. Trước khi dùng production phải bổ sung **kiểm lỗi từng statement, pre/post validation trước commit, constraints/indexes/triggers thực tế, transaction framework và schema metadata**. Không copy chính xác mẫu nếu DB có tables khác đang **tham chiếu notes qua foreign keys**: đổi tên bảng có thể cập nhật FK references và cần kế hoạch dependency toàn bộ schema.

### 9.2. Tại sao cần giữ legacy_notes_v4 tạm thời?

Để tránh làm **DROP cột body trước khi copy body**, mọi hàng V4 vẫn có thể đọc trong transaction. Nếu copy note metadata thành công nhưng insert outbox lỗi, transaction phải **rollback toàn bộ**, DB không được chuyển thành “notes V5 nhưng không có outbox”.

### 9.3. Kiểm count chưa đủ

~~~sql
-- Những kiểm tra chỉ có nghĩa trên DB V5 đã mở ở state hợp lệ.
SELECT COUNT(*) AS note_count FROM notes;             -- 6
SELECT COUNT(*) AS content_count FROM note_content;   -- 6
SELECT COUNT(*) AS outbox_count FROM outbox;           -- 3

SELECT owner_id, COUNT(*)
FROM notes
GROUP BY owner_id;                                    -- A=3, B=3

SELECT owner_id, COUNT(*)
FROM outbox
GROUP BY owner_id;                                    -- A=2, B=1

SELECT * FROM pragma_foreign_key_check;               -- 0 rows
~~~

Tuy nhiên một note bị đổi title/body vẫn có thể vượt các COUNT check. Kiểm thêm **đối soát ID/owner/title/body/timestamp** với snapshot V4 và **outbox op identity**. Khi có hàng triệu rows, dùng **checksum/hashes theo chunk** với chính sách encoding/canonicalization rõ; checksum không thay các business invariants.

### 9.4. Không DROP legacy trước khi bảo đảm phục hồi

Sau khi **COMMIT** giao dịch migration, bảng legacy biến mất theo thiết kế. Nếu ngoài SQL còn có **ảnh/keys** cần chuyển, chưa thể mặc định “mọi dữ liệu đã an toàn” chỉ vì notes copy xong. Chuẩn bị **consistent backup và recovery procedure** trước khi bắt đầu, đồng thời xác minh toàn bộ dependency rồi mới dọn nguồn.

## 10. Android Room: AutoMigration và manual Migration

Room cung cấp **auto migration** cho một số đổi schema đơn giản và **manual migration** cho biến đổi có logic. Đọc đúng API của **Room version đang khóa**: từ Room 2.8 có SQLiteConnection-based APIs, và Room 3.0 dùng **suspend migration callbacks**; code Room 2.x với **SupportSQLiteDatabase** không được giả là tương đương cú pháp Room 3.0. <https://developer.android.com/training/data-storage/room/migration-2-to-3>

### 10.1. Khi dùng AutoMigration?

Một thay đổi **V5→V6** thêm cột có default rõ có thể đủ đơn giản cho auto migration, **nếu Room exporter/compiler hỗ trợ và các entity/column definitions phù hợp**. Đổi tên/cắt cột cần **AutoMigrationSpec với rename/delete annotations** khi framework yêu cầu. Không dùng AutoMigration cho V4→V5 **tách body/sinh outbox** nếu framework không thể tự suy được semantic mapping.

### 10.2. Room 3.x manual migration skeleton

~~~kotlin
import androidx.room.migration.Migration
import androidx.sqlite.SQLiteConnection
import androidx.sqlite.async.executeSQL

// API shape minh họa cho Room 3.0+.
// SQL V4→V5 phải được ánh xạ với @Entity/@Database schema thực.
val MIGRATION_4_5 = object : Migration(4, 5) {
    override suspend fun migrate(connection: SQLiteConnection) {
        // Ví dụ ở đây gói các SQL đã review thành các bước tuần tự.
        connection.executeSQL(
            "ALTER TABLE notes RENAME TO legacy_notes_v4"
        )
        connection.executeSQL(
            "CREATE TABLE notes (" +
                "note_id TEXT NOT NULL PRIMARY KEY, " +
                "owner_id TEXT NOT NULL, title TEXT NOT NULL, " +
                "updated_at_ms INTEGER NOT NULL, " +
                "sync_state TEXT NOT NULL)"
        )
        connection.executeSQL(
            "CREATE TABLE note_content (" +
                "note_id TEXT NOT NULL PRIMARY KEY " +
                "REFERENCES notes(note_id) ON DELETE CASCADE, " +
                "body TEXT NOT NULL)"
        )
        connection.executeSQL(
            "CREATE TABLE outbox (" +
                "op_id TEXT NOT NULL PRIMARY KEY, " +
                "owner_id TEXT NOT NULL, " +
                "note_id TEXT NOT NULL REFERENCES notes(note_id), " +
                "kind TEXT NOT NULL, status TEXT NOT NULL, " +
                "payload_version INTEGER NOT NULL DEFAULT 5)"
        )
        connection.executeSQL(
            "INSERT INTO notes " +
                "(note_id, owner_id, title, updated_at_ms, sync_state) " +
                "SELECT note_id, owner_id, title, updated_at_ms, " +
                "sync_state FROM legacy_notes_v4"
        )
        connection.executeSQL(
            "INSERT INTO note_content (note_id, body) " +
                "SELECT note_id, body FROM legacy_notes_v4"
        )
        connection.executeSQL(
            "INSERT INTO outbox " +
                "(op_id, owner_id, note_id, kind, status, payload_version) " +
                "SELECT 'migrate-v5:' || note_id, owner_id, note_id, " +
                "'UPSERT_NOTE', 'PENDING', 5 FROM legacy_notes_v4 " +
                "WHERE sync_state = 'PENDING'"
        )
        // Production: cần kiểm invariants trước khi xóa nguồn;
        // callback phải THROW nếu không đạt, không commit phần lỗi.
        connection.executeSQL("DROP TABLE legacy_notes_v4")
    }
}
~~~

**Đoạn code là skeleton kiến trúc, KHÔNG phải migration đã build/test và không có đủ entity/schema constraints/indexes/validation** để paste vào dự án thật. Ví dụ SQL trong mục 9 là **schema đích chi tiết hơn**; với Room, DDL phải **khớp schema exporter và entity annotations hoàn toàn**. **Không tự mở transaction trong callback** nếu Room đã cung cấp migration transaction; errors phải được ném lên để Room rollback theo contract.

### 10.3. Migration V5→V6

~~~kotlin
// Room 3.x API shape; exact DDL phải so với exported JSON schema.
val MIGRATION_5_6 = object : Migration(5, 6) {
    override suspend fun migrate(connection: SQLiteConnection) {
        connection.executeSQL(
            "ALTER TABLE outbox ADD COLUMN " +
            "retry_after_ms INTEGER NOT NULL DEFAULT 0"
        )
        connection.executeSQL(
            "ALTER TABLE notes ADD COLUMN server_revision TEXT"
        )
    }
}
~~~

Với Room 2.x, callback có thể là **override fun migrate(db: SupportSQLiteDatabase)**; với Room 2.8 SQLiteConnection là non-suspend và Room 3.0 là suspend. Khi nâng Room version, migrate **cả DAO/driver/transaction API** theo compatibility guide thay vì trộn callback signatures. <https://developer.android.com/training/data-storage/room/migration-2-to-3>

## 11. Android Room: kết nối migration graph với app

~~~kotlin
import androidx.room.Room

// Pseudocode dùng AppDatabase @Database(version = 6, exportSchema = true)
// đã được khai báo trong app và có các entity V6 tương ứng.
fun openFieldNotesDatabase(context: android.content.Context): AppDatabase {
    return Room.databaseBuilder<AppDatabase>(
        context.applicationContext,
        "fieldnotes.db"
    )
        .addMigrations(MIGRATION_4_5, MIGRATION_5_6)
        // KHÔNG dùng fallbackToDestructiveMigration cho user drafts.
        .build()
}
~~~

**AppDatabase và entity definitions chưa được cung cấp trong code skeleton này**, nên snippet minh họa **cách đăng ký paths**, không phải project compilable hoàn chỉnh. Trên Room version khác, **builder overload/callback API** khác; chọn theo pinned dependency.

### 11.1. Export schema lịch sử vào version control

**exportSchema=true** và cấu hình output directory giúp Room tạo **JSON schema history** để auto migration và MigrationTestHelper kiểm phiên bản cũ. **Không chỉnh sửa file JSON cũ bằng tay** chỉ để tests pass; nếu trước đây không export, cần tái tạo schema version cũ một cách có thể kiểm từ binary/SQL migration đáng tin.

### 11.2. Không dùng fallbackToDestructiveMigration để chữa lỗi thiếu path

Room có phương thức **fallbackToDestructiveMigration**, trong phiên bản mới có overload tùy tham số **dropAllTables**. Nó có thể **xóa/tạo lại các bảng** khi thiếu migration path; thích hợp **chỉ khi dữ liệu chấp nhận mất và có risk approval rõ**, ví dụ một cache không chứa bản nháp. Đối với FieldNotes V4 có 3 PENDING notes, chọn fallback sẽ **làm mất dữ liệu chưa đồng bộ** nên là **release blocker**. <https://developer.android.com/reference/androidx/room/RoomDatabase.Builder>

### 11.3. Đừng lạm dụng onDowngrade destructive fallback

Nếu app R6 tạo DB V6 rồi cài binary R4 chỉ biết V4, **fallbackToDestructiveMigrationOnDowngrade** có thể reset DB, làm mất notes/outbox. Thay vì coi đó là rollback nhanh, thiết kế **forward-fix**, hoặc chỉ thực hiện rollback khi có **đường downgrade được kiểm chứng** và snapshot/consent phù hợp.

### 11.4. Multi-process contention

Android app có **service/process khác** mở cùng DB hoặc background worker đang ghi. Khi migration bắt đầu, cần đảm bảo **đúng một DB owner/writer policy**, các process khác không mở schema V4 trong lúc app đang nâng lên V6. SQLite locks giúp tính nhất quán giao dịch, nhưng không thay protocol **process version compatibility và quiescence**.

## 12. Android MigrationTestHelper: kiểm cả schema và dữ liệu

Android khuyến nghị export schema và dùng **MigrationTestHelper** để tạo DB version cũ, seed dữ liệu, chạy migration và xác nhận schema. Tên package khác nhau giữa **Room 2.x room-testing** và **Room 3.x room3-testing**; ví dụ dưới là **test plan minh họa theo Room 3.x**, cần khớp các API của phiên bản thật.

~~~kotlin
// Pseudocode: hình dạng test theo MigrationTestHelper của Room 3.
// Phải khai báo instrumentation, exported schemas, driver và DB class.
@Test
fun migrateV4ToV6PreservesNotesAndOutbox() = runTest {
    val old = helper.createDatabase(4)
    old.execSQL(seedNotesV4Sql) // Fixture gồm 6 rows từ mục 4.
    old.close()

    val migrated = helper.runMigrationsAndValidate(
        6,
        listOf(MIGRATION_4_5, MIGRATION_5_6)
    )

    assertEquals(6L, count(migrated, "notes"))
    assertEquals(6L, count(migrated, "note_content"))
    assertEquals(3L, count(migrated, "outbox"))
    assertEquals(2L, countByOwner(migrated, "outbox", "USER-A"))
    assertEquals(1L, countByOwner(migrated, "outbox", "USER-B"))
    assertEquals("A-local-2", bodyFor(migrated, "N02"))
    assertEquals(0L, foreignKeyViolationCount(migrated))
}
~~~

**Các helper functions/DB class trong pseudocode chưa được định nghĩa và API test tùy Room version/driver**. Mục đích là xác định **oracle bắt buộc**; người triển khai phải map sang APIs thực và chạy trên Android test environment. Kết quả bên trên là **expected assertions**, không phải evidence test đã PASS.

### 12.1. Test các đường migration không đi theo tuần tự app releases

Một người dùng có thể từ V4 nâng trực tiếp V6. Test **V4→V5, V5→V6, V4→V6** và **first-install V6** để bắt lỗi chỉ gặp ở đường skip-version. Nếu tồn tại người dùng V2/V3 trong install base, phải có **paths và fixtures riêng** hoặc kế hoạch không hỗ trợ được phê duyệt.

### 12.2. Unit test SQL helper và integration test không thay nhau

Pure unit tests tốt cho **mapping rules, owner policy, deterministic operation ID**; **MigrationTestHelper/instrumentation tests** mới kiểm **SQLite schema, constraints, driver behavior và transaction integration**. Một string match trong Kotlin không chứng minh Room sẽ mở DB version cũ.

### 12.3. Test khi migration gặp lỗi có chủ đích

Tạo fixture lỗi, như **duplicate note ID ở đầu vào không hợp lệ**, **thiếu storage**, **corrupt DB** hoặc **SQL step ném exception**; xác minh app **không bật UI READY, không reset DB, không lộ note, không xóa backup**. Không gọi test “PASS” nếu app crash trước khi recovery state được hiển thị như dự kiến.

## 13. iOS Core Data: lightweight migration không phải phép màu

Core Data có **versioned managed object models** và **lightweight migration** cho một số thay đổi như thêm thuộc tính, làm một attribute nonoptional thành optional, hoặc một số rename có **renaming identifier**. Nếu thay đổi cần **tách entity, backfill giá trị phụ thuộc dữ liệu, tạo outbox**, framework **không thể tự hiểu đúng semantic contract**.

### 13.1. Bật migration khi load persistent stores

~~~swift
import CoreData

func makeFieldNotesContainer() -> NSPersistentContainer {
    // FieldNotes là tên .xcdatamodeld minh họa, cần có trong app thật.
    let container = NSPersistentContainer(name: "FieldNotes")
    for description in container.persistentStoreDescriptions {
        description.shouldMigrateStoreAutomatically = true
        description.shouldInferMappingModelAutomatically = true
    }
    // Gọi loadPersistentStores ở startup và xử lý lỗi trước khi READY.
    return container
}

func loadStore(
    _ container: NSPersistentContainer,
    completion: @escaping (Result<Void, Error>) -> Void
) {
    container.loadPersistentStores { _, error in
        if let error {
            completion(.failure(error))
        } else {
            completion(.success(()))
        }
    }
}
~~~

**Code là skeleton có model tên giả định; chưa có concurrency coordinator, persistence stack, retry policy hoặc UI state owner**. **Không dùng fatalError hoặc xóa store** khi load/migrate thất bại trong production. Chỉ báo READY sau khi store load và kiểm invariants. Theo Apple, các cờ trên **mặc định có thể đã bật**; khai báo rõ giúp người học thấy policy, **không có nghĩa mọi migration phức tạp sẽ được hỗ trợ**. <https://developer.apple.com/documentation/coredata/migrating-your-data-model-automatically>

### 13.2. Khi nào cần staged/manual migrations?

V4→V5 FieldNotes chuyển **một entity thành hai entities và thêm outbox dựa vào sync_state**, cần logic để tạo đúng 3 operations. Core Data có **staged migrations** với lightweight/custom stages cho những biến đổi nhiều bước, và **manual migration** với **NSMigrationManager, mapping models và NSEntityMigrationPolicy** cho trường hợp phức tạp. <https://developer.apple.com/documentation/coredata/staged-migrations>

### 13.3. Đừng áp trực tiếp SQL lên SQLite backing store của Core Data

Core Data quản lý **schema vật lý, metadata và identity** của persistent store. Chạy **ALTER TABLE** lên file SQLite do Core Data tạo có thể làm metadata lệch và mất support. Với Core Data, dùng **versioned models/mapping/staged APIs**, hoặc export/import qua domain layer có kiểm soát, **không copy thủ thuật Room** sang iOS store.

### 13.4. Khi migrate lâu hoặc thiếu dung lượng

Core Data staged/manual migration có thể cần **temporary store và thêm disk space**. Đo trên dữ liệu thực tế tổng hợp có kích thước tương đương khách hàng; khi thiếu dung lượng, **giữ store cũ**, hiển thị recovery UI và hướng dẫn giải phóng storage; không tự xóa dữ liệu local hay tắt bảo mật để vượt lỗi.

## 14. iOS SwiftData: VersionedSchema và SchemaMigrationPlan

SwiftData có **VersionedSchema**, **SchemaMigrationPlan** và **MigrationStage** để mô tả schema evolution. Các stage có thể **lightweight** hoặc **custom** với **willMigrate/didMigrate** callbacks theo API version. <https://developer.apple.com/documentation/swiftdata/schemamigrationplan>

### 14.1. Versioned schema như một hợp đồng

~~~swift
import SwiftData

// Pseudocode: V4Model, V5Model, V6Model phải khai báo @Model
// và các relationships/properties đúng schema của từng version.
enum FieldNotesSchemaV4: VersionedSchema {
    static var versionIdentifier = Schema.Version(4, 0, 0)
    static var models: [any PersistentModel.Type] {
        [NoteV4.self]
    }
}

enum FieldNotesSchemaV5: VersionedSchema {
    static var versionIdentifier = Schema.Version(5, 0, 0)
    static var models: [any PersistentModel.Type] {
        [NoteV5.self, NoteContentV5.self, OutboxV5.self]
    }
}

enum FieldNotesSchemaV6: VersionedSchema {
    static var versionIdentifier = Schema.Version(6, 0, 0)
    static var models: [any PersistentModel.Type] {
        [NoteV6.self, NoteContentV6.self, OutboxV6.self]
    }
}
~~~

**Các types NoteV4/... chưa định nghĩa** vì đây là minh họa version graph, không phải bản code có thể compile. Dùng **distinct model names/types per schema version** và matching migrations theo framework, không thay đổi cùng một @Model type rồi gọi nó là cả lịch sử schema.

### 14.2. MigrationPlan với hai bước

~~~swift
import SwiftData

enum FieldNotesMigrationPlan: SchemaMigrationPlan {
    static var schemas: [any VersionedSchema.Type] {
        [
            FieldNotesSchemaV4.self,
            FieldNotesSchemaV5.self,
            FieldNotesSchemaV6.self
        ]
    }

    static var stages: [MigrationStage] {
        [
            .custom(
                fromVersion: FieldNotesSchemaV4.self,
                toVersion: FieldNotesSchemaV5.self,
                willMigrate: { context in
                    // Phải chuyển dữ liệu theo contract thật:
                    // verify V4 notes, create normalized data/outbox,
                    // không xóa source khi chưa hoàn tất.
                    // Không thể coi comment là implementation.
                },
                didMigrate: nil
            ),
            .lightweight(
                fromVersion: FieldNotesSchemaV5.self,
                toVersion: FieldNotesSchemaV6.self
            )
        ]
    }
}
~~~

**Đây là skeleton DIDACTIC, CHƯA PHẢI migration hợp lệ cho dữ liệu FieldNotes**: custom callback đang rỗng, model types chưa có, và một biến đổi V4→V5 có thể cần **thiết kế giai đoạn riêng** vì callback **willMigrate** nhìn thấy source schema, **didMigrate** nhìn thấy target schema; không thể tùy tiện query target entity trong source context. Cần triển khai/test theo Apple SwiftData APIs, version/xcode constraints và rules với unique relationships trước khi dùng thật. <https://developer.apple.com/documentation/swiftdata/migrationstage/custom%28fromversion%3Atoversion%3Awillmigrate%3Adidmigrate%3A%29>

### 14.3. Không coi Core Data và SwiftData có chung migration files

SwiftData có ModelContainer/SchemaMigrationPlan, Core Data có NSManagedObjectModel/NSPersistentStoreCoordinator. Cả hai có thể dùng SQLite dưới lớp lưu trữ, **nhưng schema metadata và migration APIs không thay cho nhau**. Nếu đổi hẳn framework Core Data→SwiftData, coi đó là **data-store migration riêng** với export/import và validation, không chỉ đổi annotations.

## 15. iOS file protection, Keychain và backup

Khi migration cần đọc DB được mã hóa/file-protected, ứng dụng phải có **quyền truy cập khóa và file sau unlock**. iOS có **File Protection** và **Keychain accessibility classes**; Android có **Keystore**, file-based encryption và app sandbox. Không lưu plaintext backup chỉ để tránh vấn đề access trong lúc app background.

### 15.1. Một migration không thể mở DB vì key unavailable

Đây là **KEY_UNAVAILABLE**, không phải **DB_CORRUPTED** và không phải lý do xóa store. Nếu thiết bị chưa unlock sau boot hoặc key đã bị invalidated theo chính sách, cần xử lý an toàn: chờ unlock, hiển thị trạng thái, hoặc chạy **recovery flow được phê duyệt** khi key thật sự không còn.

### 15.2. Keychain/Keystore không được di chuyển như một blob SQLite bình thường

Secrets do OS bảo vệ có vòng đời/access policies riêng. Khi đổi encryption format, cần **key derivation/versioned envelope, tamper detection, rewrapping plan và rollback support**; không nhúng master key vào APK/IPA và không log raw key để debug migration.

### 15.3. Attachment backup cũng phải đồng bộ

Nếu DB nói N02 có ảnh **IMG-02.jpg**, nhưng snapshot chỉ có DB không có tệp ảnh, restore sẽ tạo **dangling reference**. Ngược lại nếu backup ảnh trước nhưng database snapshot khác thời điểm, có thể có **orphan files**. Thiết kế **manifest snapshot** chứa file IDs, sizes, hashes, DB version, owner scope và checkpoint timestamp nhất quán.

## 16. Độ bền của bản sao: tính nhất quán hơn “đã có tệp .bak”

### 16.1. Những loại backup khác nhau

| Loại | Phù hợp | Giới hạn |
|---|---|---|
| **SQLite Online Backup API** | Sao chép DB đang mở với nhất quán snapshot | Chỉ DB trong phạm vi API, không tự backup ảnh/keys. |
| **VACUUM INTO** | Tạo copy compact theo SQLite version hỗ trợ | Cần storage đủ, không thay backup manifest ngoài DB. |
| **Quiesce + copy** | App stop writers/close DB rồi copy đúng bộ files | Cần lifecycle coordination/WAL handling. |
| **Android Auto Backup** | Hỗ trợ restore app data theo policy | Quota/exclusions/encryption/user/cloud vary; không chắc unsynced data được giữ. |
| **iOS backup/iCloud** | Backup app data theo loại file và user config | File excluded-from-backup, key accessibility, policy ảnh hưởng. |
| **Server sync** | Khôi phục dữ liệu đã ACK thành công | **Không chứa bản nháp chưa sync**. |

### 16.2. Recovery snapshot phải kiểm độc lập

Một backup hợp lệ cần **readable DB, schema version, expected rows/invariants, attachment files, encryption key usability, checksum/authenticated metadata và owner binding**. Một checksum trùng chỉ chứng minh bytes không đổi, **không chứng minh** dữ liệu đúng owner hoặc backup có thể phục hồi.

### 16.3. Dung lượng trống là một tham số

Khi split/normalize bảng, app có thể cần đồng thời **old table + new tables + WAL + temporary indexes + backup**. Không tự đặt một hệ số disk cố định cho mọi SQLite page size/file store; đo benchmark trên kích thước thực tế, thêm **safety margin**, và **refuse migration safely** khi không đủ dung lượng.

## 17. Phân loại lỗi migration để không chọn nhầm cách phục hồi

| Loại lỗi | Dấu hiệu | Phản ứng an toàn |
|---|---|---|
| **MISSING_PATH** | App V6 không có đường V4→V5→V6 | Giữ DB nguồn; cập nhật app có migration đủ. |
| **SCHEMA_MISMATCH** | Entity schema hoặc model metadata không khớp DDL/plan | Không mở repository; sửa code/schema version. |
| **DATA_INVARIANT_FAIL** | Body, owner, outbox hoặc foreign key sai | Abort/rollback nếu còn trong transaction; bảo toàn bằng chứng. |
| **LOW_STORAGE** | Thiếu dung lượng cho copy/temp/WAL/snapshot | Dừng an toàn và hướng dẫn giải phóng dung lượng. |
| **KEY_UNAVAILABLE** | Keystore/Keychain/File Protection chưa cho mở khóa | Chờ unlock hoặc recovery được phê duyệt; **không xóa store**. |
| **CORRUPT_STORE** | SQLite integrity check hoặc framework load không thành công | Phân tích, verified restore, support flow; không reset mặc định. |
| **ATTACHMENT_MISSING** | DB trỏ tới file local không có | Giữ metadata, tìm snapshot đúng, đánh dấu tệp unavailable. |
| **UNSUPPORTED_DOWNGRADE** | App chỉ biết V4 gặp DB V6 | Forward-fix hoặc downgrade đã được kiểm chứng; không destructive fallback. |
| **NETWORK_UNAVAILABLE** | Migration local xong nhưng không sync được | READY offline theo policy, outbox vẫn PENDING. |
| **INFRA_TEST_BLOCKED** | Test lab thiếu device/signing/artifact | Báo BLOCKED; không quy thành product failure. |

### 17.1. Sai phiên bản không nhất thiết là corruption

Một app cũ không đọc được DB schema mới là **compatibility failure**, không chứng minh SQLite hỏng. Đừng suy “DB corrupted” rồi xóa tệp. Cũng không cho rằng mọi lỗi đọc dữ liệu là do migration: có thể là **storage full, permission, key unavailable, physical I/O hoặc logic account**.

### 17.2. Recovery UI phải nói đúng điều được bảo đảm

Ví dụ: **“Không thể hoàn tất nâng cấp dữ liệu trên thiết bị. Chúng tôi chưa đặt lại dữ liệu. Vui lòng giải phóng dung lượng và thử lại hoặc liên hệ hỗ trợ.”** Chỉ khẳng định bản nháp **còn nguyên** sau khi đã kiểm nguồn/snapshot. Khi storage corrupt hoặc encryption key mất vĩnh viễn, cần nói rõ **có thể không khôi phục được** thay vì hứa chắc chắn.

### 17.3. Recovery mode không được tự sử dụng repository như READY

Trong trạng thái **RECOVERY_REQUIRED**, các màn có thể hiển thị thông báo/hỗ trợ, nhưng **không gọi DAO theo schema mới** hoặc chạy WorkManager sync trên DB chưa được xác minh. Nếu triển khai chức năng export cứu hộ, nó phải dùng **đường đọc có kiểm version/owner/consent**, bảo vệ file xuất và không âm thầm gửi dữ liệu.

## 18. App bị kill giữa migration: dựa vào transaction và phiên bản trên đĩa

Android/iOS không bảo đảm process sống mãi. User có thể force-close, OS có thể kill do thiếu RAM hoặc máy mất điện khi migration. Một kế hoạch chỉ hoạt động khi callback chạy tới dòng cuối **không đủ**.

### 18.1. Ba điểm gián đoạn khác nhau

| Thời điểm kill | Storage state kỳ vọng nếu framework/SQLite dùng atomic transaction đúng | Sau relaunch |
|---|---|---|
| **F1:** Trước giao dịch 4→5 | **V4** còn nguyên | Tiếp tục kiểm preflight và migration. |
| **F2:** Sau copy notes nhưng trước COMMIT 4→5 | **V4**, các thay đổi chưa commit được rollback theo journal/WAL recovery | Không xuất hiện V5 nửa chừng; có thể retry sau khi chẩn đoán. |
| **F3:** Sau COMMIT 4→5 nhưng trước COMMIT 5→6 | **V5 hợp lệ** | Chạy tiếp 5→6, không backfill 4→5 lần nữa. |
| **F4:** Sau COMMIT 5→6, trước UI READY | **V6 hợp lệ** | Kiểm version/invariants, không chạy lại 4→5. |

**Các kết quả này là expected under atomic SQLite/framework transaction assumptions**, không phải khẳng định mọi file/Keychain/external attachment đã atomic. Một migration custom copy file ngoài DB có thể vẫn cần **journal và reconciliation**.

### 18.2. Chống chạy lại bằng transaction, không bằng Boolean rời

**Schema version** cùng commit của framework là nguồn sự thật cho đường SQL. Một cờ **migrationDone=true** ở UserDefaults/SharedPreferences ghi trước COMMIT có thể khiến lần mở sau **bỏ qua phần còn thiếu**; ghi sau COMMIT thì có thể bị trễ và gây chạy lại. Đừng dùng cờ ngoài DB thay cho version graph.

### 18.3. Nếu người dùng nhấn Cancel?

Hủy có thể được phép **trước khi bắt đầu giao dịch** hoặc giữa các chunk có **checkpoint rollback-safe**. Không thả một cancellation exception sau khi đã move file và xóa nguồn mà không có cleanup/recovery. Với tác vụ migration bắt buộc lúc startup, UX thường là **chờ hoàn tất hoặc vào recovery state**, không cho user thao tác DAO V4/V6 song song.

### 18.4. Các nguy cơ ngoài transaction

DB có thể rollback nhưng **IMG-02.jpg** đã được đổi tên, hoặc remote sync đã nhận request trước khi migration fail. Do đó **không thực hiện network side effect trong migration**, không xóa attachment nguồn trước khi validate bản copy, và không đổi encryption key ngay khi chưa có bản rewrap hoạt động.

## 19. Local outbox sau migration: idempotency và owner isolation

V4 có ba note PENDING. Khi 4→5, tạo chính xác **migrate-v5:N02, migrate-v5:N03, migrate-v5:N05**. Khi 5→6, giữ cả ba **op_id** và owner như cũ. **Outbox row nghĩa là cần xử lý**, không nghĩa là server đã commit.

### 19.1. Tình huống ACK bị mất

Ví dụ độc lập đối với **migrate-v5:N02**:

| Thời điểm giả định | Client | Server | Trạng thái local |
|---|---|---|---|
| **09:00** | Đọc N02 từ V6 | Chưa nhận op | PENDING |
| **09:01** | Gửi request với operation ID migrate-v5:N02 | Commit hiệu ứng **lần 1** | IN_FLIGHT |
| **09:02** | Mất kết nối trước khi nhận ACK | Đã ghi operation ID để deduplicate | Chưa được phép đánh SYNCED |
| **09:05** | Restart/retry cùng ID và payload semantics | Nhận lại request, trả kết quả trước đó | PENDING/IN_FLIGHT tới lúc xác minh ACK |
| **09:06** | Nhận ACK, commit state local | Tổng hiệu ứng vẫn **1** | SYNCED + xóa/đóng operation theo protocol |

**Hai request attempts, một server effect** chỉ có thể bảo đảm khi backend thực sự thực thi **idempotency key + owner scope + payload validation**. Nếu server không hỗ trợ deduplication, không được hứa exactly-once business effect chỉ vì local op_id ổn định.

### 19.2. Không dùng mỗi note_id làm key cho mọi sửa đổi đời sau

**migrate-v5:N02** là ID của **một thao tác backfill trong fixture**, không phải ID cho tất cả edit tương lai. Nếu N02 được chỉnh sửa lần nữa, cần **operation ID mới**, có thứ tự/expected revision tùy server contract. Nếu tái dùng cùng ID cho nội dung mới, server có thể bỏ qua bản update chính đáng vì coi là duplicate.

### 19.3. Worker cũ không được ghi sang tài khoản mới

Nếu USER-A logout và USER-B login lúc request N02 của A đang chờ, callback trả về phải kiểm **owner ID + session generation + local operation identity** trước khi cập nhật repository/UI. Thay đổi schema không giải quyết được race này; cần contract tests với **late callbacks** và transaction cập nhật state đúng owner.

### 19.4. Migrate không tự đặt PENDING thành SYNCED

V4 note N02/N03/N05 ở trạng thái PENDING; V5/V6 giữ PENDING và tạo outbox. Nếu migration chỉ dựa vào việc đã copy record để ghi SYNCED, người dùng mất đường gửi lại mặc dù count vẫn 6/6.

## 20. Dời attachment và khóa mã hóa: thiết kế prepare/commit/reconcile

Giả định **N02** có ảnh local **IMG-02.jpg** trong một đường dẫn cũ. Việc đổi sang directory mới phải bảo vệ cả DB pointer và file bytes. SQLite transaction không bao phủ thao tác rename ở filesystem.

### 20.1. Một protocol minh họa an toàn hơn xóa trước

~~~mermaid
flowchart TD
    A["Read manifest: N02 -> IMG-02.jpg"] --> B["Check source exists, owner, size/hash"]
    B --> C["Copy to temporary destination, never delete source yet"]
    C --> D{"Destination bytes/hash verified?"}
    D -- "No" --> X["Keep source; recovery state"]
    D -- "Yes" --> E["Atomically promote temp file when FS permits"]
    E --> F["DB transaction: update pointer + migration journal"]
    F --> G{"DB commit verified?"}
    G -- "No" --> H["Keep source; reconcile destination later"]
    G -- "Yes" --> I["Reopen and read attachment by new pointer"]
    I --> J["Defer old-file cleanup until safety window"]
~~~

### 20.2. Các điểm kill và cách recovery

| Điểm kill | Những gì có thể tồn tại | Chiến lược |
|---|---|---|
| Sau copy nhưng trước verify | Source + temp incomplete | Giữ source; xóa temp không được tham chiếu nếu đã xác minh ownership. |
| Sau verify/promote nhưng trước DB commit | Source + destination | DB vẫn trỏ source; retry/reconcile, không xóa source. |
| Sau DB commit trước cleanup | Source + destination | DB trỏ destination; kiểm đọc/hash trước cleanup. |
| Khi key không mở được | Encrypted file còn đó | **KEY_UNAVAILABLE**, không thay bằng plaintext file. |

**Atomic rename** chỉ có ý nghĩa trong các điều kiện filesystem/volume hỗ trợ và protocol flush phù hợp. Copy qua hai storage volumes có thể không atomic; không viết “rename luôn an toàn” như một định luật chung.

### 20.3. Snapshot attachment và DB phải cùng logical checkpoint

Nếu backup được chụp lúc DB trỏ đường cũ nhưng snapshot chỉ có file mới, restore sẽ thiếu ảnh. Snapshot manifest cần **DB snapshot ID/version, attachment IDs + content hashes, owner scope, crypto envelope metadata, checkpoint boundary**. Nếu backup không khớp, trạng thái phải là **BACKUP_INCONSISTENT**, không được báo restore PASS.

## 21. Tài khoản, encryption key và quyền dữ liệu sau restore

Khôi phục từ backup không được làm thông tin USER-A xuất hiện trong USER-B. Tài khoản có thể dùng một DB chung lọc owner, hoặc partition store per-user; cả hai phải có **owner binding** ở layer dữ liệu.

### 21.1. Luồng restore theo tài khoản

1. Xác minh user/session được quyền dùng bản snapshot và **không có active writes**.
2. Đọc metadata **store version, owner/account scope, encryption format/key identifier và timestamp** từ nguồn tin cậy.
3. Xác minh key có sẵn, snapshot bytes/integrity và attachment manifest.
4. Restore vào **staging store** có quyền truy cập hạn chế; không ghi đè production store ngay.
5. Mở staging store bằng model phù hợp, migrate nếu cần, validate **I01–I10**.
6. Chỉ sau approval và atomic replacement/controlled cutover mới chuyển app sang store đã phục hồi.
7. Khởi động lại sync workers với **owner/generation checks**, không gửi hàng đợi USER-A dưới token USER-B.

### 21.2. Tránh lấy Keychain/Keystore backup làm mặc định

Một backup app files chuyển sang thiết bị khác có thể **không có encryption key** nếu key là device-bound/ThisDeviceOnly hoặc đã bị invalidated. Khi app không giải mã được snapshot, giữ dữ liệu và báo **KEY_UNAVAILABLE**, không thử giải mã bằng hardcoded fallback key hoặc reset DB.

### 21.3. Quyền riêng tư trong diagnostics

Log migration chỉ nên chứa **schema version, record counts, anonymized owner cohort, error bucket, durations, run/build IDs**; không dump note body, token, location hoặc raw encryption material. Nếu cần hỗ trợ xuất tệp, phải có consent, encryption và retention policy rõ ràng.

## 22. Chọn giữa retry migration, restore snapshot, downgrade và forward-fix

Một lỗi migration là vấn đề **state/version/data**, không chỉ là “app không mở được”. Chọn phương án dựa vào **store hiện tại còn đọc được không, snapshot có hợp lệ không, keys có sẵn không và app version cũ có hiểu schema mới không**.

| Điều kiện thực tế | Ưu tiên xem xét | Không nên làm |
|---|---|---|
| V4 còn nguyên, 4→5 rollback sau SQL error | **Fix code**, retry migration có kiểm chứng | Xóa DB rồi tải từ server. |
| V5 hợp lệ, 5→6 chưa commit | Chạy **5→6** với code đúng | Chạy lại 4→5 sinh outbox lặp. |
| V6 hợp lệ, UI bug trong bản R6 | **Forward-fix R6.1** giữ V6 | Cài R4 chỉ hiểu V4 mà không có downgrade plan. |
| DB thật sự corrupt, snapshot đầy đủ/được xác minh | **Restore vào staging**, validate trước cutover | Chọn file .bak ngẫu nhiên rồi overwrite. |
| Không có key giải mã dù snapshot nguyên bytes | Key recovery theo policy; có thể không phục hồi được | Dùng hardcoded fallback secret. |
| Cache thumbnails tái tạo được, không có user edits | Clear/rebuild **riêng cache** khi được cho phép | Mở rộng reset tới local notes/outbox. |
| Server đã nhận ACK nhưng app mất ACK | Outbox retry idempotent và reconcile | Tạo operation ID mới không cần thiết. |

### 22.1. Định nghĩa RPO/RTO hợp lý

**Recovery Point Objective (RPO)** là khoảng dữ liệu có thể chấp nhận mất theo chính sách; **Recovery Time Objective (RTO)** là thời gian phục hồi mục tiêu. Với **ghi chú offline chưa sync**, nhóm thường phải đặt mục tiêu **không mất nội dung người dùng**, dù điều đó đòi hỏi thời gian recovery dài hơn. **RPO=0 chỉ là mục tiêu**, cần chứng minh bằng cơ chế lưu bền/backup/validation; không mặc định mỗi thiết bị đạt.

### 22.2. Restore snapshot có thể xóa dữ liệu mới

Giả định snapshot chụp lúc 09:00, user đã lưu N07 lúc 09:05; restore đè DB về snapshot 09:00 có thể xóa N07. Trước restore cần **quiesce writers, chụp/giữ tình trạng hiện tại, kiểm operations sau snapshot, reconcile hoặc xin phép khi có risk data loss**. Không ghi “restore thành công” nếu người dùng mất các thao tác sau checkpoint.

### 22.3. Downgrade có thể là một migration mới

Từ **schema V6** về **V4** không nhất thiết đảo được: V6 có **outbox/retry_after_ms/server_revision**, V4 không biết các semantics mới. Một hàm chuyển ngược phải quyết định gì xảy ra với **pending ops, server revisions và file refs** và kiểm nguyên vẹn; nếu không chứng minh được, **không hỗ trợ downgrade** và chọn forward-fix.

## 23. Đo dung lượng trống và thời gian migration trên thiết bị thực

Không có “mức dung lượng trống 100MB đủ cho mọi DB”. Ngân sách phụ thuộc **DB size, page size, journal mode, attachments, index build, temp copies và chính sách backup**. Mô hình minh họa có thể tính giới hạn trước, sau đó phải đo **peak storage** bằng dữ liệu tương đương production.

### 23.1. Một phép tính ngân sách độc lập

Một run trong **fixture ngân sách** giả định các thành phần tồn tại đồng thời:

| Thành phần | Dung lượng đỉnh giả định |
|---|---:|
| Current DB/store | **20 MiB** |
| Consistent backup copy | **20 MiB** |
| Temp tables/indexes/new store | **28 MiB** |
| WAL/journal peak | **6 MiB** |
| Attachment staging copies | **12 MiB** |
| **Tổng tối đa ước lượng** | **86 MiB** |

Với **margin 25% trên tổng 86 MiB**, yêu cầu ước lượng là:

\[
86\times1{,}25=107{,}5\ \text{MiB}.
\]

Nếu thiết bị chỉ còn **100 MiB trống** và mọi thành phần thực sự cần cùng lúc, **thiếu 7,5 MiB**, nên không bắt đầu migration theo budget này. Đây chỉ là **phép tính capacity planning tổng hợp**; không áp mọi DB vì có hệ thống file/backup strategy không tạo đồng thời tất cả thành phần.

### 23.2. Không đo thời gian bằng một máy flagship

Đo **median/tail latency, temp disk peak, startup blocked duration, UI responsiveness, CPU, battery/thermal** trên các thiết bị phù hợp nhất với người dùng. Một DB 6 ghi chú toy fixture gần như không đại diện **50.000 records + 300MB ảnh offline**. Có thể tạo test data tổng hợp theo phân bố kích thước, nhưng giữ **zero PII** và lưu seed/method.

### 23.3. Không làm migration dài trên main thread

Với Android, mở Room/migrate có thể block cần lập lịch ngoài critical UI thread khi kiến trúc cho phép; với iOS Core Data/SwiftData, bảo đảm **đúng concurrency/context ownership**. Không hiển thị UI READY trước khi store thật sự usable hoặc chạy song song các DAO cũ và mới.

### 23.4. Khi migration vượt budget

Các lựa chọn gồm **staged versions, precompute/cache rebuild ngoài đường critical, background prepare an toàn cho files, smaller transactions có journal/checkpoints được thiết kế** hoặc chuyển đổi dữ liệu có kiểm chứng nhiều lần. **Chia migration thành chunk** có thể giảm peak duration nhưng dễ tạo partial states; phải thiết kế **checkpoint/idempotency/atomic ownership** trước khi áp.

## 24. Rollout nhiều phiên bản: app cũ, app mới và server phải đồng thuận

Không phải mọi người dùng cập nhật app cùng lúc. Có máy đang dùng **R4/V4**, máy khác đã lên **R5/V5** hay **R6/V6**. Nếu backend đột ngột từ chối payload V4, người dùng không update có thể không sync được dù local DB vẫn nguyên.

### 24.1. Compatibility contract theo phiên bản

| Phía client | Local DB | Payload gửi | Backend cần xử lý |
|---|---|---|---|
| App **R4** | V4 | Legacy note upsert | Legacy endpoint hoặc adapter còn hỗ trợ trong transition. |
| App **R5** | V5 | Outbox payload_version=5 | Validate owner/op ID, deduplication. |
| App **R6** | V6 | Outbox payload_version=5, thêm retry metadata **chỉ ở local** | Không suy retry_after_ms là server field. |

**Đây là contract giả định**. Một field retry chỉ dành local **không nhất thiết phải gửi tới server**. Nếu server dùng wire schema v6 riêng, hãy version payload độc lập và test với backend version tương ứng.

### 24.2. Không đồng bộ khi migration chưa commit

Sync worker cần **schema version check, active owner ID, operation locks và DB READY state**. Nếu R6 đang di trú 4→5 mà worker R4 vẫn đọc bảng cũ, dữ liệu có thể bị race. Quiesce/cancel workers, chuẩn hóa single store owner rồi mới migrate, và khởi động lại sau validation.

### 24.3. Staged rollout và device-specific regressions

Phát theo nhóm users/OS/device khi có thể, theo dõi **migration_success_rate, failures by source schema, low-storage incidents, recovery-required sessions, outbox pending age, owner-isolation assertions, startup crashes**. Đừng dùng chỉ một số **app open success** vì app có thể mở được nhưng notes bị thiếu.

## 25. Định nghĩa thế nào là migration idempotent và version-safe

Nhiều tài liệu nói “migration phải idempotent” nhưng không phân biệt **giao dịch rollback**, **mỗi version edge chạy một lần** và **external side effects có thể được lặp**.

### 25.1. Idempotent ở cấp version graph

Nếu framework đã commit schema **V5**, nó **không chạy lại 4→5** chỉ vì process vừa restart. Điều này không yêu cầu DDL 4→5 có thể chạy lần hai trực tiếp trên V5 (nó sẽ fail vì legacy_notes_v4 không tồn tại). Đường vận hành dựa trên **version metadata atomic**.

### 25.2. Idempotent ở cấp outbox/network

Worker được retry cùng operationId khi mất ACK. Backend phải lưu **idempotency record** trong scope phù hợp (owner/tenant, operation ID, request semantics), đảm bảo **hai request giống nhau không tạo hai hiệu ứng**. Nếu payload cho cùng ID thay đổi, backend nên reject conflict hoặc xử lý theo contract, không âm thầm tạo hai bản ghi.

### 25.3. Idempotent ở cấp files

Nếu app đã copy IMG-02 sang destination, restart có thể kiểm **destination checksum** và tiếp tục thay pointer, không copy lại dưới filename mới liên tục. Tệp nguồn chỉ xóa khi journal/metadata đã cho thấy đích được xác minh.

### 25.4. Phép kiểm không được làm dữ liệu thay đổi

Verification query nên read-only. Một chức năng “check schema” tự chạy DELETE đối với hàng không hiểu sẽ biến bước kiểm thành destructive migration. Nếu có dữ liệu bất thường, **giữ bằng chứng và báo recovery**, không tự xóa hàng để counts khớp expected.

## 26. Migration testing: kết quả phải dựa vào artifact và snapshot thật

Các phép thử cơ sở gồm **fresh install, oldest-supported migration path, direct skip-version, reopen idempotency, empty/large DB, invalid data, missing key, low disk, process death, attachment move và logout/switch account**.

### 26.1. Với Android Room

- Lưu **exported schema JSON** cho version V4/V5/V6, dùng **MigrationTestHelper** phiên bản đúng để tạo DB V4, seed fixture và mở bằng V6.
- Kiểm **Room schema validation**, foreign keys/indexes, các hàng N01–N06 và ba outbox operations.
- Dùng **instrumentation tests** cho actual on-device SQLite/Room behavior; local pure tests cho mapping/decision logic riêng.
- Test **trên physical device khi cần** đánh giá low storage, kill/relaunch và device encryption behavior.

### 26.2. Với iOS Core Data

- Giữ **versioned .xcdatamodeld models** và mapping/staged migration policy có thể tái lập.
- Tạo fixture store từ **app/model cũ** và load bằng persistence stack mới, không tự tạo bản “V4” bằng DB file ngẫu nhiên.
- Kiểm **object IDs theo semantic mapping, attributes, relationships, store metadata, missing keys và errors**.
- Với custom entity split/outbox, xác minh **actual data transform**, không chỉ verify Core Data mở store không throw.

### 26.3. Với SwiftData

- Giữ **VersionedSchema types/SchemaMigrationPlan** đúng theo Xcode/iOS version.
- Tạo store bằng schema version cũ, seed dữ liệu, mở bằng plan mới.
- Test **custom stage semantics, uniqueness, relationship inverses và owner isolation**; không nghĩ một empty willMigrate closure đã di chuyển dữ liệu.
- Chạy trên iOS deployment versions thực tế mà feature yêu cầu, không suy rằng Simulator newest đủ cho old OS.

### 26.4. Không thử fault injection trên DB khách hàng

Fault injection bằng **test fixture và isolated sandbox**. Việc giả định “mất điện giữa SQLite commit” có thể kiểm bằng process termination/transaction failure; **không cố gây hỏng dữ liệu thật** và không coi test trên một emulator là mô phỏng mọi filesystem/storage-controller crash.

## 27. Phát hành và giám sát một schema mới

Migration hoàn tất khi có **đủ bằng chứng trước phát hành** và **theo dõi sau phát hành**; không đơn thuần khi callback trả về.

### 27.1. Release stages

1. **Baseline:** tạo artifact app cũ, snapshot fixture V4 và expected invariants.
2. **Local upgrade:** chạy 4→5, 5→6, 4→6 và negative paths trong lab.
3. **Closed track/TestFlight:** nhiều device/OS và test data sizes, kiểm các account states.
4. **Canary/staged rollout:** theo dõi migration outcomes **theo source schema và device**.
5. **Decision gate:** security/data owner kiểm failures/recovery và phê duyệt tiếp tục.
6. **General rollout:** vẫn giữ telemetry, support runbook, forward-fix plan và ứng phó sự cố.

### 27.2. Các event nên ghi

~~~text
MIGRATION_STARTED
  build_id, source_schema, target_schema, device_os_cohort
MIGRATION_STAGE_COMMITTED
  stage=4_to_5, elapsed_ms, counts_only
MIGRATION_VALIDATED
  result=PASS|FAIL, invariant_id, no user content
MIGRATION_RECOVERY_REQUIRED
  reason=LOW_STORAGE|KEY_UNAVAILABLE|CORRUPT_STORE|...
MIGRATION_READY
  target_schema=6, owner_scope_checked=true
~~~

Các event này là **schema telemetry minh họa**, không có hành vi log thật. Không gửi **note body, token, attachment bytes, encryption key**. Nếu người dùng chưa consent analytics theo policy, các sự kiện cần tuân thủ cơ chế privacy/consent của sản phẩm.

### 27.3. Rollout gate không tính unknown thành success

Nếu app process chết trước báo kết quả migration, đánh dấu **UNKNOWN/INCOMPLETE** cho run tương ứng; không tự gán **PASS** vì crash log chưa xuất hiện. Dashboard cần mẫu số: attempts, successes, failures, interrupted, incomplete, và app versions/source schema.

### 27.4. Khi nào pause rollout?

Ưu tiên pause ngay khi có **data loss, owner leak, widespread DB-open crash, corrupt stores, unsupported backup recovery hoặc mất pending outbox**. Không đợi “1% crash threshold” nếu đã có một bug bảo mật/data integrity có thể tái hiện. Hành động pause/forward-fix phải có incident owner và communications.

## 28. Ma trận 56 tình huống kiểm thử migration và recovery

Mọi mã **E01–E56** dưới đây là **acceptance test design**. Để chuyển thành **PASS**, phải thực thi trên đúng app build, schema version, thiết bị/OS, test database/snapshot và có actual outcome/evidence. Không được coi việc ghi dòng expected là một lần thực thi.

| Mã | Setup/điều kiện | Kỳ vọng kiểm chứng |
|---|---|---|
| **E01** | Fresh install schema V6, chưa có notes | Tạo DB V6 sạch; notes/content/outbox đều 0. |
| **E02** | Existing V4 có 6 notes như fixture | V4→V5 thành công, notes=6/content=6/outbox=3. |
| **E03** | Existing V5 hợp lệ | V5→V6 giữ 6/6/3, thêm fields đúng default. |
| **E04** | User skip R5, DB V4→app R6 | Chạy 4→5→6, giữ đúng 6/6/3. |
| **E05** | V6 mở lại nhiều lần | Không chạy lại 4→5 hoặc duplicate outbox. |
| **E06** | Empty V4 → V6 | Không sinh phantom note/outbox. |
| **E07** | DB V4 với Unicode trong title/body | Text giữ nguyên Unicode và encoding. |
| **E08** | V4 có timestamp epoch milliseconds | Integer giữ nguyên, không đổi sang seconds. |
| **E09** | V4 có rất nhiều notes, indexes/triggers | Schema/index/constraints theo entity contract, không chỉ 6 rows. |
| **E10** | V4 với foreign keys từ bảng khác | Migration bảo vệ FK references và không để orphan. |
| **E11** | Fixture V4 N01–N06 | Tập note IDs sau migration chính xác như trước. |
| **E12** | N02 body A-local-2 | note_content N02 body vẫn chính xác. |
| **E13** | N05 owner USER-B | Không tự đổi owner thành USER-A. |
| **E14** | V4 3 SYNCED, 3 PENDING | Giữ trạng thái, không tự đánh PENDING thành SYNCED. |
| **E15** | V4 pending N02/N03/N05 | V5/V6 tạo đúng 3 outbox op IDs của fixture. |
| **E16** | Outbox USER-A/USER-B | USER-A=2, USER-B=1, đúng note IDs. |
| **E17** | V6 outbox retry_after_ms | Cả ba giá trị =0 sau V5→V6. |
| **E18** | V6 notes.server_revision | Tất cả NULL, không đổi thành chuỗi "0". |
| **E19** | Duplicate operationId backfill attempt | PK/unique + version protocol ngăn double operations. |
| **E20** | Query pragma_foreign_key_check V6 | Không có FK violations. |
| **E21** | Fail SQL sau copy notes nhưng trước COMMIT 4→5 | Atomic rollback, V4 còn nguyên. |
| **E22** | Kill process trước COMMIT 4→5 | Sau reopen schema V4, không có nửa V5. |
| **E23** | Kill process sau COMMIT 4→5 trước 5→6 | Sau reopen V5, chỉ chạy 5→6. |
| **E24** | Kill sau COMMIT V6, trước UI ready | Reopen xác minh V6, không backfill lặp. |
| **E25** | Migration gặp LOW_STORAGE trước start | Dừng an toàn, không xóa DB nguồn. |
| **E26** | Keychain/Keystore key chưa khả dụng | KEY_UNAVAILABLE, không reset database. |
| **E27** | Corrupt DB thật trong lab | Báo CORRUPT_STORE, kiểm recovery path. |
| **E28** | App V6 thiếu đường 4→5 | Báo MISSING_PATH, không destructive fallback. |
| **E29** | Schema SQL không khớp Room exported entity | Test phát hiện SCHEMA_MISMATCH. |
| **E30** | User cancel/kill khi đang copy file ngoài DB | Giữ source, có thể reconcile staging file. |
| **E31** | N02 có IMG-02.jpg ngoài SQLite | DB migration không giả định file tự đi theo transaction. |
| **E32** | Copy ảnh xong nhưng checksum sai | Không cập nhật pointer, giữ nguồn. |
| **E33** | Promote ảnh nhưng DB chưa COMMIT pointer | Nguồn còn, restart có thể reconcile. |
| **E34** | DB đã commit pointer mới, chưa xóa ảnh nguồn | File đích đọc/hash đúng trước deferred cleanup. |
| **E35** | Backup chỉ file .db khi SQLite đang dùng WAL | Test phát hiện snapshot thiếu/không tin cậy. |
| **E36** | Online backup API chụp DB nhất quán | Restore DB đúng checkpoint theo API contract. |
| **E37** | Backup DB nhưng bỏ sót attachment | Manifest validation fail, không báo RESTORE_PASS. |
| **E38** | Backup attachment khác logical checkpoint | BACKUP_INCONSISTENT, ngăn cutover. |
| **E39** | Snapshot encrypted, key không có ở máy mới | KEY_UNAVAILABLE, không tạo plaintext fallback. |
| **E40** | Restore snapshot USER-A khi USER-B active | Owner mismatch được chặn hoặc phải xác minh quyền. |
| **E41** | App R4/V4 binary mở V6 | UNSUPPORTED_DOWNGRADE, không xóa store. |
| **E42** | App R6.1 forward-fix đọc V6 | Giữ 6/6/3 và owner isolation. |
| **E43** | Restore snapshot 09:00, new note N07 từ 09:05 | Cảnh báo rủi ro overwrite N07; cần reconciliation. |
| **E44** | Server ACK N02 mất, client retry cùng op_id | 2 request attempts, 1 server effect nếu backend idempotent. |
| **E45** | API offline sau migration | Local notes vẫn usable theo session policy, outbox pending. |
| **E46** | USER-A logout khi callback N02 đang bay | Không ghi callback A vào cache/UI USER-B. |
| **E47** | Server chỉ chấp nhận payload_version=5 | R4 legacy wire schema cần compatibility plan, không tự fail silent. |
| **E48** | Pending N02 được chỉnh sửa lần nữa sau migration | Operation mới có ID mới; không tái sử dụng migrate-v5:N02 cho payload khác. |
| **E49** | Core Data lightweight migration gặp entity split | Không tuyên bố tự suy đúng, dùng staged/manual mapping đã test. |
| **E50** | SwiftData empty custom migration callback | Test data 4→5 phải fail, không coi model load là đủ. |
| **E51** | Room destructive fallback với 3 pending notes | Release gate FAIL; không reset local drafts. |
| **E52** | Room migration thiếu historical exported schema | Test path không được coi đã verified; khôi phục verified schema history. |
| **E53** | Device chỉ trống 100 MiB, estimated need 107,5 MiB | LOW_STORAGE theo budget fixture, thiếu 7,5 MiB. |
| **E54** | CI thiếu iOS old-store test device/artifact | INFRA_BLOCKED, không tính product PASS. |
| **E55** | RC-02 fix các tests FAIL của RC-01 | Tạo new run/evidence; không sửa historical RC-01. |
| **E56** | Migration log có note body/token/raw key | Privacy/security test FAIL, redact và restrict artifacts. |

### 28.1. Không nhầm con số test với số lần chạy

**56 rows** chỉ mô tả các hành vi cần kiểm. Một implementation có thể gom vài cases vào một integration test, hoặc chạy cùng case trên nhiều devices/OS/store versions. Báo cáo thực phải có **test ID, run ID, actual outcome, build, environment, snapshot/schema identity, timestamp và evidence**.

### 28.2. Các ca fail cố ý

**E21–E30, E32–E40 và E41/E51** cần negative-path assertions: ứng dụng **không xóa dữ liệu**, không hiển thị READY sai, không báo synced, và phục hồi theo policy. Một test “app crash như dự đoán” không tự là PASS nếu acceptance criterion là **có recovery state và giữ nguyên dữ liệu**.

### 28.3. Phạm vi Android và iOS khác nhau

**E29/E51/E52** là Room-oriented; **E49/E50** là Core Data/SwiftData. Các invariants E11–E20 có thể dùng chung domain fixture nhưng cần **test runner và store schema phù hợp nền tảng**, không giả rằng SQL do Room tạo có thể mở thẳng bằng Core Data.

## 29. Hai mươi kịch bản Gherkin bảo vệ migration và recovery

Các kịch bản dưới đây là **acceptance design**, chưa có step definitions/runners. Mỗi Then là **expected outcome**, không phải một lần test đã PASS. Khi thực thi, dùng **generated V4/V5/V6 fixture riêng** và ghi đúng OS/build/schema/owner.

~~~gherkin
Feature: Local database migration V4 to V6 preserves FieldNotes data

  Scenario: Fresh install V6 creates a valid empty store
    Given app R6 is installed without any prior local database
    When the persistence layer opens for the first time
    Then schema V6 is present
    And notes, note_content and outbox all contain zero rows

  Scenario: V4 to V5 preserves all note contents
    Given V4 has six notes N01 through N06
    When migration 4 to 5 is committed and validated
    Then notes contains six rows
    And note_content contains six matching bodies

  Scenario: V4 pending notes become exactly three outbox operations
    Given V4 notes N02 N03 N05 are PENDING
    When migration 4 to 5 completes
    Then outbox contains exactly migrate-v5:N02 migrate-v5:N03 migrate-v5:N05
    And no pending note is marked SYNCED by migration

  Scenario: Owner isolation remains valid after migration
    Given N02 and N03 belong to USER-A
    And N05 belongs to USER-B
    When V6 repository queries pending operations for USER-B
    Then only migrate-v5:N05 is returned
    And USER-A notes are not exposed

  Scenario: Skipping app R5 still upgrades from V4 to V6
    Given a user has DB V4 and installs R6 directly
    When Room or the chosen persistence engine opens the store
    Then the 4 to 5 and 5 to 6 migration path is available
    And schema V6 contains six notes and three pending operations

  Scenario: V5 to V6 initializes retry fields without losing operations
    Given V5 contains six notes and three outbox operations
    When migration 5 to 6 is committed
    Then retry_after_ms is zero for every operation
    And server_revision is NULL for every note

  Scenario: Reopening V6 does not duplicate migration work
    Given a valid migrated V6 database
    When the app is restarted three times
    Then the stored schema remains V6
    And outbox still has exactly three operation IDs

  Scenario: SQL error before commit rolls migration back
    Given original schema V4 with six notes
    And a controlled SQL error occurs before the 4 to 5 commit
    When the migration transaction aborts
    Then V4 remains readable with the original contents
    And the app does not report migration success

  Scenario: Process kill during the first transaction preserves old state
    Given migration 4 to 5 has copied notes but not committed
    When the test process is killed
    And the app relaunches after SQLite recovery
    Then the last committed schema is V4
    And no half-migrated V5 state becomes visible

  Scenario: Process kill between two committed stages resumes at V5
    Given migration 4 to 5 committed successfully
    And migration 5 to 6 has not committed
    When the app process is killed and relaunched
    Then V5 is recognized as the current schema
    And only the required 5 to 6 stage is applied

  Scenario: Insufficient storage does not destroy user drafts
    Given the estimated peak budget requires 107.5 MiB free
    And the test device has only 100 MiB free
    When preflight evaluates the planned migration
    Then the app chooses LOW_STORAGE recovery state
    And V4 notes and pending markers remain intact

  Scenario: An unavailable encryption key is not treated as an empty DB
    Given an encrypted local store exists
    And the required device key is currently unavailable
    When the app attempts to open the store
    Then the result is KEY_UNAVAILABLE
    And no fresh empty store overwrites the existing one

  Scenario: Attachment copy fails checksum verification
    Given N02 references IMG-02.jpg in the old location
    When copying IMG-02.jpg produces mismatched destination bytes
    Then the database pointer remains on the verified source
    And the incomplete destination is not trusted

  Scenario: Restoring DB without its attachment is incomplete
    Given a snapshot contains a note pointer to IMG-02.jpg
    But the snapshot does not contain the corresponding attachment
    When the restore manifest is verified
    Then the result is BACKUP_INCONSISTENT
    And the app does not report RESTORE_PASS

  Scenario: Restore refuses a mismatched account scope
    Given the snapshot metadata belongs only to USER-A
    And active session belongs to USER-B
    When a restore is requested
    Then owner authorization must be checked
    And USER-A data is not imported into USER-B cache

  Scenario: Retry after lost acknowledgment has one server effect
    Given operation migrate-v5:N02 was committed by the server
    But the client did not receive the acknowledgment
    When the client retries with the same operation ID and payload
    Then the idempotent server returns the prior result
    And the business effect is not duplicated

  Scenario: Offline startup after migration still supports local drafts
    Given the V6 migration and validation have completed
    And no network connection is available
    When USER-A opens the editor and saves a draft
    Then local commit can succeed according to access policy
    And sync remains pending without false server acknowledgment

  Scenario: Downgrade to V4 is blocked for an incompatible V6 store
    Given the app has already committed schema V6
    And an old binary supports only V4 without tested downgrade
    When the release team considers reverting the binary
    Then downgrade is marked UNSUPPORTED
    And forward-fix or verified recovery is selected

  Scenario: Room destructive fallback cannot replace migration of drafts
    Given three pending local notes exist in schema V4
    And the requested migration path is missing
    When the app opens the store
    Then data must not be reset to an empty database
    And the failure requires an explicit migration or recovery fix

  Scenario: A new release result never edits old failure history
    Given RC-01 migration validation has failing test records
    And RC-02 contains fixes and new executed runs
    When RC-02 passes all mandatory migration gates
    Then RC-02 gets new evidence and approval records
    And RC-01 failures remain preserved
~~~

### 29.1. Một test có thể đúng nghiệp vụ nhưng không kiểm được OS crash

Unit tests đủ để kiểm **mapping/owner/outbox ID**; integration tests dùng **Room MigrationTestHelper hoặc Core Data/SwiftData test stores** để kiểm schema; fault-injection tests cần **process death, real filesystem/storage and framework transaction behavior**. Gherkin không phải API tự chạy được.

### 29.2. Trạng thái đầu vào quyết định kỳ vọng

Nếu DB hiện là **V5 hợp lệ**, không thể bắt migration lại **V4→V5** như một test hợp lệ. Nếu mục tiêu test **restore owner mismatch**, cần setup snapshot thuộc A và session thuộc B; đừng gộp với case missing key trong cùng run rồi tự suy lý do reject.

### 29.3. Không gắn tên Gherkin vào báo cáo security PASS nếu chưa chạy

Gherkin mới chỉ là acceptance specification. Khi test chưa được thực thi, report ghi **DESIGNED/NOT_RUN**, chưa có hash/binary/device evidence thì không được đánh **PASS**.

## 30. Bài thực hành độc lập P1–P9

### 30.1. Quy ước chung

Mỗi bài **P1–P9 độc lập**; không cộng dồn lỗi, backup, thời điểm và số lượng ghi chú từ bài này sang bài kia nếu đề không chỉ định. **V4→V5→V6** dùng fixture N01–N06 ở mục 4–6, còn các scenario riêng như **N07, low-storage và RC-01** chỉ tồn tại trong bài tương ứng. Mọi số liệu là **synthetic**, không chứng minh một thiết bị thật đã được chạy.

### 30.2. P1 — Chuyển ghi chú và backfill outbox

**Đầu vào:** V4 có 6 ghi chú N01–N06 như mục 4; PENDING là N02 (USER-A), N03 (USER-A) và N05 (USER-B). Mục tiêu là V5 với ba bảng notes, note_content, outbox.

**Yêu cầu:**

1. Tính counts **notes, note_content, outbox** sau migration.
2. Tính counts theo **owner** ở bảng notes và outbox.
3. Ghi ba **op_id** deterministic của fixture.
4. Nêu **ba bất biến** mà chỉ COUNT không thể chứng minh.
5. Nếu code ghi N05 thành USER-A nhưng counts tổng vẫn 6/6/3, migration đạt không?

### 30.3. P2 — Version graph và skip-version upgrade

**Đầu vào:** App R4 dùng V4; R5 dùng V5; R6 dùng V6. Người dùng bỏ qua R5, cài thẳng R6 từ R4. V6 bổ sung retry_after_ms=0 và server_revision=NULL theo mục 5.

**Yêu cầu:**

1. Ghi đúng đường migration phải chạy khi mở DB.
2. Nêu số bản ghi và giá trị mới sau mở thành công.
3. Nếu 4→5 đã commit nhưng 5→6 chưa, việc khởi động lại phải bắt đầu ở schema nào?
4. Vì sao Boolean migrationDone ở UserDefaults/SharedPreferences không đủ an toàn?
5. Nếu app R6 chỉ đăng ký 5→6, có thể bật destructive fallback cho ba note PENDING không?

### 30.4. P3 — Giao dịch và process death

**Ba tình huống độc lập**, giả định migration được framework/SQLite quản lý **atomic transactions đúng cách**:

- **A:** Trong transaction 4→5, metadata và note_content đã copy nhưng **chưa COMMIT**, process bị kill.
- **B:** Transaction 4→5 **đã COMMIT**, 5→6 **chưa COMMIT**, process bị kill.
- **C:** Cả 4→5 và 5→6 **đã COMMIT**, UI chưa hiển thị READY, process bị kill.

**Yêu cầu:** xác định schema sau SQLite recovery/reopen, phải chạy path nào, outbox có trùng không, và vì sao **attachment copy bên ngoài DB transaction** cần journal riêng.

### 30.5. P4 — Chọn nơi triển khai migration theo nền tảng

**Ba nhánh độc lập:**

- **A:** Android Room DB V4→V5 tách entity và sinh 3 operations từ PENDING.
- **B:** iOS Core Data model bổ sung một optional attribute, không đổi entity relationships (giả định framework có thể infer mapping).
- **C:** iOS SwiftData V4→V5 tách một @Model thành 2 model types và sinh outbox.

**Yêu cầu:** chọn **manual vs auto/lightweight vs custom plan**, nêu lý do, công cụ test tương ứng, và giải thích vì sao **không thể chạy Room SQL ALTER lên Core Data backing SQLite** hoặc cho rằng một **empty willMigrate** callback là đã chuyển dữ liệu.

### 30.6. P5 — Attachment và snapshot WAL

**Nhánh riêng 1:** N02 có ảnh IMG-02.jpg; migration copy từ directory old sang new. Một lỗi kiểm checksum xảy ra **sau copy, trước DB pointer commit**.

**Nhánh riêng 2:** SQLite V4 chạy **WAL mode**, app vẫn có active writers. Một developer chỉ copy **fieldnotes.db** sang file .bak, bỏ qua WAL và attachments.

**Yêu cầu:** xử lý nhánh 1 để không mất file; giải thích tại sao nhánh 2 **không đủ để tuyên bố backup nhất quán**; đề xuất online backup/quiesce/snapshot manifest và trường hợp key không sẵn.

### 30.7. P6 — Offline sync, ACK mất và chuyển tài khoản

**Fixture độc lập:** Sau V6, USER-A có operation **migrate-v5:N02** PENDING. Lúc 09:01 server commit lần đầu; ACK mất. Client thử lại lúc 09:05 **cùng operationId và cùng payload**; backend hỗ trợ deduplication. Giữa hai request, user chuyển từ USER-A sang USER-B.

**Yêu cầu:**

1. Đếm **request attempts** và **server business effects** khi backend idempotent.
2. Khi nào local N02 mới được đánh SYNCED?
3. Điều gì cấm callback USER-A ghi cache hoặc UI USER-B?
4. Vì sao không tái sử dụng migrate-v5:N02 cho **một edit mới với payload khác**?
5. Có được xóa outbox khi migration V6 commit nhưng sync vẫn offline không?

### 30.8. P7 — Capacity planning và recovery state

**Fixture dung lượng độc lập:** Current DB20MiB, backup20MiB, temp tables/indexes28MiB, WAL peak6MiB, attachment staging12MiB; giả định mọi thành phần cùng tồn tại trong worst-case. Team đặt **safety margin 25% tính trên tổng**, device có **100MiB free**.

**Yêu cầu:**

1. Tính tổng và budget có margin.
2. Tính thiếu/thừa so với free disk.
3. Quyết định **bắt đầu hay không** theo policy fixture.
4. Nêu tối thiểu ba biến số phải đo trên thiết bị thật trước khi công bố threshold chung.
5. Vì sao “xóa toàn bộ outbox lấy chỗ trống” là sai?

### 30.9. P8 — Release gate migration trên 14 ca

Một **smoke fixture độc lập** cho **RC-01**, giả định các outcome để học tính, **không phải run thực**:

| ID | Test | Outcome RC-01 |
|---|---|---|
| **M01** | Fresh install V6 | PASS |
| **M02** | V4→V6 skip-version | PASS |
| **M03** | N02 body nguyên vẹn | PASS |
| **M04** | USER-A/USER-B owner isolation | PASS |
| **M05** | Outbox đúng 3 op IDs | PASS |
| **M06** | V6 reopen không duplicate | PASS |
| **M07** | KEY_UNAVAILABLE không reset DB | PASS |
| **M08** | LOW_STORAGE bảo vệ V4 trước migration | **FAIL** |
| **M09** | Attachment backup/restore đủ manifest | **FAIL** |
| **M10** | Account switch không leak callback | PASS |
| **M11** | Crash giữa 4→5 rollback an toàn | PASS |
| **M12** | Unsupported downgrade được chặn | **BLOCKED** (chưa có binary R4 lab) |
| **M13** | Lost ACK retry idempotent | **NOT_RUN** |
| **M14** | iOS old-store SwiftData custom migration | **NOT_RUN** |

**MIGRATION-GATE-V1 đã định trước:** execution coverage **≥95%**, pass rate among executed **≥95%**, mandatory **M02/M04/M05/M07/M08/M09/M10/M11/M13/M14** phải PASS và không có **critical BLOCKED/NOT_RUN** nếu không có waiver được phê duyệt. Evidence đúng build/schema/OS, không có data loss/security regression.

**Yêu cầu:**

1. Tính **planned, executed, PASS, FAIL, BLOCKED, NOT_RUN**.
2. Tính **execution coverage**, **pass rate among executed**, **pass among all planned**.
3. RC-01 có thể **GO** không? Nêu bốn lý do.
4. Nếu ai đó tính BLOCKED vào executed, kết quả coverage sai là bao nhiêu?
5. Với **RC-02 hoàn toàn giả định**: cả M01–M14 đã chạy trên đúng Android/iOS/schema scope và cả **14 PASS**, mọi mandatory data/security/Store/evidence đã verified. Có thể đề xuất GO không? Có được sửa RC-01 failures thành PASS không?

### 30.10. P9 — Phục hồi sau sự cố và giới hạn rollback

**Tình huống độc lập:** App R6 đã commit DB V6. Một UI bug khiến Editor SaveBar không tappable nhưng dữ liệu local đã được migrate và đúng owner. App R4 chỉ biết V4, backend còn hỗ trợ legacy clients trong giai đoạn này. Có một snapshot V4 từ **09:00**; user thêm note **N07** lúc **09:05**, chưa đồng bộ.

**Yêu cầu:**

1. Vì sao rollback nguyên binary R4 không an toàn?
2. Vì sao restore snapshot V4 từ 09:00 có thể làm mất N07?
3. Nêu một **forward-fix R6.1** giữ DB V6 và không xóa pending operations.
4. Liệt kê các bước **pause rollout, preserve state, verify snapshots, migration/attachment tests, user communication**.
5. Tại sao **remote re-download** không bảo đảm khôi phục N07?

### 30.11. Sản phẩm học tập cần nộp

Một bài làm đầy đủ gồm **bảng counts/invariants, version graph, crash outcome table, platform migration decision, attachment recovery protocol, outbox idempotency/owner checks, disk budget phép tính, release gate report và incident forward-fix plan**. Ghi rõ **expected vs executed**; nếu chưa có test runner/thiết bị/snapshot thì chỉ tuyên bố **DESIGNED/NOT_RUN**.

## 31. Đáp án tự đối chiếu P1–P9

### 31.1. P1 — Counts và bất biến

| Đối tượng | Expected |
|---|---:|
| Notes total | **6** |
| Note_content total | **6** |
| Outbox total | **3** |
| Notes USER-A / USER-B | **3 / 3** |
| Outbox USER-A / USER-B | **2 / 1** |

Ba op_id: **migrate-v5:N02, migrate-v5:N03, migrate-v5:N05**. Counts không kiểm được **body integrity** (ví dụ A-local-2 còn nguyên không), **owner correctness** (N05 có còn thuộc B không) và **pending state preservation** (một hàng đã bị chuyển SYNCED giả chưa). N05 đổi sang A dù tổng 6/6/3 vẫn **FAIL** I03, I04, I10; migration chưa đạt.

### 31.2. P2 — Đường đi phiên bản

Khi người dùng cài R6 trực tiếp trên V4, cần **4→5→6** (hoặc một đường 4→6 có cùng invariants, được test). Sau thành công: **notes=6, note_content=6, outbox=3, retry_after_ms=0 cho 3 ops, server_revision=NULL cho 6 notes**. Nếu **4→5 đã COMMIT** rồi app kill, lần sau bắt đầu từ **V5→V6** theo version metadata. Boolean ngoài DB không atomic với transaction, có thể nói **đã xong** khi SQL rollback hoặc nói **chưa** khi SQL commit. **Không** bật destructive fallback vì N02/N03/N05 là 3 ghi chú local chưa sync, có thể bị xóa vĩnh viễn.

### 31.3. P3 — Giao dịch và crash recovery

| Nhánh | Schema hợp lệ sau relaunch | Bước cần làm |
|---|---|---|
| **A**, chưa commit 4→5 | **V4** nếu transaction rollback đúng | Kiểm lỗi, retry 4→5→6 an toàn khi điều kiện đã phục hồi. |
| **B**, commit 4→5 | **V5** | Chạy 5→6; không backfill outbox thêm lần nữa. |
| **C**, commit toàn bộ | **V6** | Verify và mở READY; không chạy migrations lại. |

Số outbox sau mỗi đường thành công là **3**, không gấp đôi. **Filesystem operations** như copy IMG-02 hay Keychain rewrap không được bảo đảm trong SQLite transaction; cần **prepare/verify/journal/cleanup** để recover giữa các điểm kill.

### 31.4. P4 — Cơ chế thích hợp theo nền tảng

| Nhánh | Phương án | Kiểm |
|---|---|---|
| **A: Room split/outbox** | **Manual Migration** (cần code biến đổi semantic), có thể kết hợp AutoMigration cho bước V5→V6 đơn giản khi hỗ trợ | Room schema export + MigrationTestHelper với V4 fixture. |
| **B: Core Data optional field** | **Lightweight migration** nếu inferred mapping support, thuộc tính/model đúng và constraints cho phép | Load old persistent store bằng new model, validate attributes/relationships. |
| **C: SwiftData entity split/outbox** | **Custom SchemaMigrationPlan** hoặc staged/export-import strategy sau review, không phải empty callback | Old-model store → new store, test N01–N06/owner/outbox. |

**Không dùng Room SQL** trên Core Data store vì engine khác quản lý **metadata/object identity/schema vật lý**. Một callback **willMigrate** chỉ có comment không tạo note_content hay outbox, nên không thể tuyên bố migration đã hoàn thành.

### 31.5. P5 — File và WAL

**Nhánh 1:** checksum tệp đích sai, **giữ IMG-02.jpg nguồn và DB pointer hiện tại**, không commit pointer đích; có thể xóa temp **sau khi xác minh chắc chắn nó không được tham chiếu**, rồi retry/recover có kiểm.

**Nhánh 2:** copy mỗi file main DB trong **WAL mode** khi writers còn chạy có thể bỏ sót committed changes đang ở **-wal** hoặc tạo trạng thái không đồng bộ với attachment set. Dùng **SQLite Online Backup API** hoặc cơ chế snapshot nhất quán, hoặc quiesce writers/close store và copy đúng bộ files theo hướng dẫn platform. Kèm **manifest version, owner, attachments hashes, encryption/key access**. Nếu key không có, xử lý **KEY_UNAVAILABLE**, không dùng plain-text copy để vượt.

### 31.6. P6 — Idempotency và chuyển tài khoản

Với server deduplication thực sự, **2 request attempts, 1 business effect**. Local N02 chỉ được đánh SYNCED sau khi client **nhận và xác minh ACK cho đúng operation/owner/payload**, rồi commit local state. Callback USER-A phải kiểm **session generation/owner identity** và không cập nhật cache/UI USER-B. Một edit mới của N02 cần **op ID mới**; cùng migrate-v5:N02 với payload khác có thể bị server reject/dedup sai. **Không xóa outbox chỉ vì V6 migration commit**; outbox tiếp tục PENDING đến khi sync được xác nhận.

### 31.7. P7 — Tính dung lượng

\[
20+20+28+6+12=86\ \mathrm{MiB}
\]

\[
\mathrm{RequiredFree}=86\times1{,}25=107{,}5\ \mathrm{MiB}
\]

\[
\mathrm{Shortfall}=107{,}5-100=7{,}5\ \mathrm{MiB}.
\]

**Không bắt đầu** theo policy fixture vì thiếu 7,5MiB so với budget. Trong production cần đo **DB/page/index sizes, WAL peak, attachment copy strategy, filesystem/temp behavior, concurrent writes, storage quotas, encryption overhead và device class**; không áp 107,5MiB cho mọi thiết bị. **Không xóa outbox** để tạo dung lượng vì đó là dữ liệu user-authored pending không tái tạo được từ server.

### 31.8. P8 — MIGRATION-GATE-V1

| Chỉ số | Tính | Kết quả |
|---|---|---:|
| Planned | M01–M14 | **14** |
| PASS | M01–M07 và M10/M11 | **9** |
| FAIL | M08/M09 | **2** |
| BLOCKED | M12 | **1** |
| NOT_RUN | M13/M14 | **2** |
| Executed | PASS + FAIL = 9 + 2 | **11** |
| Execution coverage | 11 / 14 | **78,57%** |
| Pass rate among executed | 9 / 11 | **81,82%** |
| Pass among all planned | 9 / 14 | **64,29%** |
| **Sai khi tính BLOCKED vào executed** | 12 / 14 | **85,71%** |

**RC-01 NO-GO**: (1) **M08 LOW_STORAGE FAIL** có nguy cơ mất dữ liệu; (2) **M09 attachment restore FAIL**; (3) execution coverage **78,57% <95%**; (4) pass rate **81,82% <95%**; (5) M13/M14 bắt buộc còn **NOT_RUN**, M12 **BLOCKED**; (6) chưa có đủ evidence cho rollout toàn scope. Với **RC-02 độc lập giả định 14/14 PASS**, coverage và pass rate đều **100%**, mandatory cases và evidence đúng build/OS/schema đều đạt, có thể **đề xuất GO** nhưng vẫn cần release/data-security owner approval. **RC-01 history vẫn FAIL/BLOCKED/NOT_RUN**, không ghi đè thành PASS.

### 31.9. P9 — Không rollback bất chấp schema

**R4 binary chỉ hiểu V4** nên mở V6 là **UNSUPPORTED_DOWNGRADE**; nếu để R4 destructive-fallback, notes/outbox có thể mất. Khôi phục snapshot V4 **09:00** có thể xóa **N07 chưa sync tạo 09:05**. **Forward-fix R6.1** nên giữ schema V6, sửa SaveBar bằng layout/insets phù hợp, không reset DB/outbox, test N07 và các hoạt động gần thời điểm sự cố.

Runbook: **pause rollout → preserve current store/backup/incident metadata → verify snapshot/version/key/attachments → xây R6.1 → kiểm schema/owner/content/outbox/Save UI → release owner approval → staged rollout và monitor → thông báo user**. Remote re-download chỉ lấy dữ liệu server đã biết; **N07 chưa gửi** có thể không có trên server, nên không phải recovery bảo đảm.

### 31.10. Rubric tự học

| Trọng số | Tiêu chí |
|---:|---|
| **20%** | Mapping V4→V5→V6, counts và domain invariants chính xác. |
| **15%** | Transaction/crash/version-state reasoning. |
| **15%** | Room/Core Data/SwiftData migration policy đúng phạm vi. |
| **10%** | Outbox idempotency, owner isolation. |
| **10%** | Attachment/backup/WAL/key protection. |
| **10%** | Disk budget và safe recovery. |
| **10%** | Release gate calculations và evidence status. |
| **10%** | Rollback/forward-fix/incident ethics. |

Rubric là hướng dẫn học tập, **không phải kết quả chạy tự động hoặc chứng nhận dữ liệu đã an toàn**.

## 32. Thiết kế CI migration và bằng chứng không làm mất dữ liệu

Một pipeline release có thể chạy **schema/API checks, generated old stores, DB/data migration, fault injection, negative recovery tests và UI readiness**. Tuy nhiên các test tốn disk/process kill/key setup nên chia **PR smoke, nightly integration và pre-release physical-device matrix**.

### 32.1. Bốn tầng test

| Tầng | Ví dụ | Không chứng minh được |
|---|---|---|
| **Pure/domain tests** | Mapping V4 pending→outbox IDs, owner filters | SQLite/SwiftData transaction thật. |
| **Store integration** | Room MigrationTestHelper, Core Data versioned store, SwiftData store | OS file protection/process kill trên mọi device. |
| **Fault injection/device** | Kill/relaunch, low disk, key unavailable, WAL snapshot | Production failure rates ở tất cả cohorts. |
| **End-to-end/recovery** | UI opens after migrate, local save, sync retry, restore | Không chứng minh backup của mọi user đều đầy đủ. |

### 32.2. Nhóm test mỗi pull request

Kiểm **schema export/diff, compile/lint, pure mapping tests, standard V4→V6 and V5→V6 fixtures, owner/content/outbox assertions**. Một PR chỉnh DAO/Entity mà làm mất migration path phải fail sớm. Không tạo hay chỉnh **Room JSON lịch sử bằng tay** để pass test.

### 32.3. Nhóm test trước release candidate

Chạy **cold open old stores từ binary/model cũ, skip-version paths, 30–50k synthetic records, attachment files, WAL backup, disk threshold, kill/relaunch, encryption key states và account switch** trên Android/iOS. Mọi run cần phiên bản **app, OS, Room/Core Data/SwiftData, DB snapshot, payload protocol**, bởi cùng SQL có thể có driver behavior khác.

### 32.4. Ví dụ manifest của một run chưa thực thi

~~~yaml
isSynthetic: true
evidenceId: EVD-MIG-V4-V6-AND-RC02
testCaseId: E04
runId: RUN-MIG-004
appBuild: AND-RC02
sourceSchema: 4
targetSchema: 6
platform: Android
framework: Room
deviceProfile: PHYSICAL_DEVICE_TO_BE_SPECIFIED
expected:
  notes: 6
  noteContent: 6
  outbox: 3
  ownerAOperations: 2
  ownerBOperations: 1
actual: NOT_EXECUTED
result: NOT_RUN
attachmentsVerified: NOT_EXECUTED
artifacts:
  testResultUri: TO_BE_UPLOADED
  sha256FinalBytes: TO_BE_COMPUTED
privacy: SYNTHETIC_FIXTURE_NO_USER_DATA
~~~

**Manifest mẫu không phải evidence thật.** Sau khi chạy, thay **NOT_EXECUTED** bằng results, chỉ gắn **PASS** nếu mở được artifact/kiểm đúng binary/schema và invariants. Không giả mạo checksum hoặc dùng URL không tồn tại để “hoàn tất” checklist.

### 32.5. Khi công cụ test lỗi

Nếu iOS simulator runtime thiếu, DB fixture cũ không được tạo, Android device lab hết disk trước khi setup hay test runner crash vì signing, ghi **INFRA_BLOCKED**. Nếu product thực sự mở store rồi xóa dữ liệu, đó là **PRODUCT_FAIL**, không chuyển thành infra chỉ vì test khó sửa.

## 33. Release gate migration có thể kiểm toán

**MIGRATION-GATE-V1** ở mục P8 là policy ví dụ. Khi áp dụng thật, các điều kiện tối thiểu thường gồm:

1. **Dữ liệu:** không có **I01–I10** regression chưa có phê duyệt; không được miễn trừ lỗi lộ owner/draft loss chỉ vì rollout nhỏ.
2. **Coverage:** đã test **oldest-supported schema, skip-version, fresh install, reopen, low disk, missing key, attachment snapshot, owner switch**.
3. **Cross-platform:** Android Room và iOS Core Data/SwiftData đúng stack đang phát hành, không dùng kết quả của một platform thay cho platform kia.
4. **Recovery:** có **forward-fix/restore runbook**, binary/schema compatibility, monitoring và support escalation.
5. **Evidence:** mỗi gate có **build ID, schema source/target, actual outcome, artifact links, checksums, owners và dates**.
6. **Release:** product/security/data owner xem risk acceptance và staged rollout policy.

### 33.1. Báo cáo planned/executed đúng mẫu số

\[
\mathrm{ExecutionCoverage}=
\frac{\mathrm{PASS}+\mathrm{FAIL}}{\mathrm{Planned}}.
\]

\[
\mathrm{PassRateAmongExecuted}=
\frac{\mathrm{PASS}}{\mathrm{PASS}+\mathrm{FAIL}}.
\]

**BLOCKED** và **NOT_RUN** không được coi executed. Nếu **executed=0**, pass rate là **undefined/NOT_AVAILABLE**, không phải **100%**. Một run **UNKNOWN/INTERRUPTED** cũng phải có loại outcome riêng, không tự loại âm thầm để báo cáo đẹp.

### 33.2. Mandatory data gate không được đánh đổi lấy tỷ lệ

Thậm chí **99/100 tests PASS** nhưng test thứ 100 cho thấy dữ liệu USER-A hiển thị trong USER-B hoặc mất 3 pending notes thì release vẫn **NO-GO** cho đến khi fix/incident decision được duyệt. Tỷ lệ aggregate không thay **critical invariant**.

### 33.3. Phiên bản policy không được sửa sau khi thấy kết quả

Không tự hạ threshold từ 95% xuống 80% sau RC-01 để biến report thành PASS. Nếu business cần thay policy, tạo **MIGRATION-GATE-V2** có justification/risk acceptance/approval và hiệu lực rõ. Giữ policy V1 và raw outcomes của các runs trước.

### 33.4. Cập nhật ứng dụng không tự xóa lịch sử

RC-02 có thể PASS sau khi sửa M08/M09; RC-01 vẫn **FAIL/BLOCKED/NOT_RUN**. Lưu **before/after traces, schema snapshots và bug references**, không ghi đè historical measurement rows.

## 34. Runbook xử lý migration outage trong phát hành thật

Tình huống: sau rollout app R6, một cohort người dùng V4 báo “Ứng dụng không mở được”, telemetry có **SCHEMA_MISMATCH/LOW_STORAGE**, một số còn bản nháp offline. Runbook cần giải quyết **an toàn và đúng ưu tiên**, không sửa theo cách làm mất dữ liệu.

~~~mermaid
flowchart TD
    ALERT["Migration failures increase on R6"] --> PAUSE["Pause rollout; preserve logs/artifacts"]
    PAUSE --> CLASS["Classify source schema, owner, disk, key, error"]
    CLASS --> CASE{"Last valid state?"}
    CASE -- "V4/V5 intact" --> FIX["Fix migration path/validation and forward-fix"]
    CASE -- "V6 valid, UI broken" --> UI["Fix UI in R6.1, keep V6"]
    CASE -- "Corrupt store" --> SNAP["Verified staging restore and consent/risk review"]
    CASE -- "Key unavailable" --> KEY["Wait/unlock or approved key recovery"]
    FIX --> TEST["Test fixture + affected OS + recovery"]
    UI --> TEST
    SNAP --> TEST
    KEY --> TEST
    TEST --> DEC{"Data/security gates PASS?"}
    DEC -- "No" --> PAUSE
    DEC -- "Yes" --> ROLL["Staged forward-fix / approved recovery"]
    ROLL --> MON["Monitor per source schema/build cohort"]
~~~

### 34.1. Pha 1 — Dừng lan rộng và bảo vệ dữ liệu

Pause rollout theo cơ chế kho ứng dụng khi có thể; không xóa local DB để giảm crash rate. Thu thập **anonymized error bucket, app/OS/schema, storage free/required, migration phase, permission/key status**. Hạn chế nhân viên support hướng dẫn uninstall trước khi biết backup tồn tại.

### 34.2. Pha 2 — Tái hiện với dữ liệu tổng hợp tương đương

Tạo DB snapshot lab từ **đúng source schema**, seed notes/pending outbox, tái hiện lỗi trên OS/device tương ứng. Nếu lỗi do disk 100MiB/required107,5MiB, kiểm safe refusal; nếu lỗi do schema SQL mismatch, sửa đúng entity/schema exporter. Không mở file khách hàng ngoài policy/consent.

### 34.3. Pha 3 — Khôi phục theo nhánh đã xác định

- **Atomic rollback về V4:** sửa code và retry an toàn, kiểm N01–N06.
- **V5 đã commit:** chỉ chạy 5→6; không backfill N02/N03/N05 lần hai.
- **V6 hợp lệ nhưng UI lỗi:** roll-forward R6.1 và giữ V6.
- **Backup hợp lệ:** restore trong staging, kiểm key/owner/content/attachments, sau đó controlled cutover.
- **Snapshot không hợp lệ/key unavailable:** không nói “đã khôi phục”; escalate support/security theo plan.

### 34.4. Pha 4 — Trở lại hoạt động và ngăn tái phát

Xác nhận UI **READY**, local save commit, pending ops vẫn có thể sync idempotent, account isolation đúng, logs không lộ nội dung. Cập nhật automated tests, release gate và **postmortem**: root cause, affected cohorts, detection latency, recovery outcome và prevention actions.

### 34.5. Điều không được làm khi đang có sự cố

**Không** bật destructive migration fallback cho store chứa bản nháp. **Không** rollback binary chỉ hiểu V4 xuống một DB V6 mà không kiểm. **Không** copy DB main file mà bỏ WAL/attachments rồi gọi là backup. **Không** gửi cả file notes/key lên kênh chat hoặc bug tracker công khai để “debug nhanh”.

## 35. Những sai lầm phổ biến khi migrate dữ liệu di động

| Sai lầm | Hậu quả | Hướng sửa |
|---|---|---|
| Coi schema migration là đổi mỗi version number | DB không đúng entity/table | Version graph + data mapping thực. |
| Chỉ test fresh install | Bỏ sót V4→V6 qua nhiều bản | Seed old stores và skip-version tests. |
| Chỉ test V5→V6 | Users còn V4 không nâng được | Cover oldest-supported path. |
| Bật fallbackToDestructiveMigration khi thiếu path | Mất bản nháp chưa sync | Manual migration hoặc recovery state. |
| Gọi Core Data lightweight cho entity split/outbox phức tạp | Migration chưa đủ semantics | Staged/manual mapping có test. |
| Dùng SwiftData custom closure rỗng | Không chuyển được dữ liệu thật | Implement và verify custom mapping. |
| Áp SQL Room lên backing SQLite của Core Data | Hỏng framework metadata | Dùng Core Data migration APIs. |
| Room DDL khác exported JSON schema | Room mở DB fail | So DDL với schema exporter/entity. |
| Bỏ qua FK/unique/index/trigger | Orphans, duplicate IDs | Check schema + integrity/foreign keys. |
| Chỉ kiểm COUNT | Body/owner có thể bị đổi | Compare per-record IDs, owner, content. |
| Tạo outbox theo mọi note thay vì PENDING | Gửi lại ghi chú đã sync | Backfill đúng predicate. |
| Đặt tất cả notes thành SYNCED sau copy | Mất pending operations | Commit sync state chỉ sau server ACK. |
| Tạo operationId mới trên mọi retry | Server có thể tạo tác dụng trùng | Stable op ID + server idempotency. |
| Dùng op ID cũ cho edit mới | Server bỏ qua thay đổi mới | Mỗi business operation có ID riêng. |
| Đếm “một outbox row” là “đã sync” | False status | PENDING khác ACK/COMPLETED. |
| Ghi callback USER-A vào cache USER-B | Lộ dữ liệu xuyên tài khoản | Owner/session generation validation. |
| Dùng Boolean migrationDone ngoài DB | Flag/SQL commit lệch | Schema version atomic và graph. |
| Tự BEGIN transaction trong callback đã có transaction | Nested transaction/lock error | Theo contract framework version. |
| Gọi network trong DB transaction | Lock kéo dài, deadlock/outage | Sync sau commit/READY. |
| Mở UI READY khi DB đang migrate | DAO đọc schema nửa chừng | State machine migration trước READY. |
| Chạy migration lâu trên UI thread | ANR/hang | Hợp lệ hóa concurrency/store ownership. |
| Chia copy thành chunks không có checkpoints | Partially migrated state | Journal, atomic boundaries và replay logic. |
| Giả process kill luôn rollback mọi file | External copy không atomic theo DB | File protocol riêng. |
| Xóa ảnh nguồn trước checksum đích | Mất attachment vĩnh viễn | Prepare/copy/verify/update/deferred cleanup. |
| Copy duy nhất .db ở WAL mode đang có writer | Backup thiếu committed pages | Online Backup API/quiesce đúng cách. |
| Backup DB nhưng không backup ảnh | Dangling attachment references | Verified manifest cùng logical checkpoint. |
| Khôi phục snapshot không check owner | Lộ dữ liệu USER-A vào USER-B | Owner binding/authorization. |
| Restore snapshot cũ đè dữ liệu mới | Mất N07 sau checkpoint | Preserve current state/reconcile. |
| Xóa store khi encryption key unavailable | Mất dữ liệu có thể còn khôi phục | KEY_UNAVAILABLE branch. |
| Ghi plaintext backup để xử lý key issue | Lộ dữ liệu | OS encryption/key recovery đúng policy. |
| Coi cloud backup chắc chắn có mọi draft | Unsynced data mất khi reinstall | Kiểm backup scope, restore tests. |
| Nâng schema mà không chuẩn bị downgrade | Rollback binary không mở DB | Forward-fix hoặc downgrade đã test. |
| Hạ app binary version không kiểm Store policy | Không submit/downgrade được | Release-compatible forward fix. |
| Không đo free disk/temp/WAL peak | Migration fail trên máy dung lượng thấp | Preflight/safety margin và large fixtures. |
| Dùng dữ liệu 6 notes để dự báo triệu notes | Latency/storage không đại diện | Synthetic production-scale profiles. |
| Lấy test blocked là product failure | Triage sai | INFRA_BLOCKED riêng. |
| Lấy test not-run là pass | Báo cáo giả | Executed/coverage rõ mẫu số. |
| Không giữ source schema trong telemetry | Không biết cohort bị ảnh hưởng | source/target schema cùng build/OS. |
| Screenshot/log chứa token/note body | Privacy/security incident | Redact, synthetic fixtures và access controls. |
| Ghi đè RC-01 fail khi RC-02 pass | Mất lịch sử audit | Immutable run and artifact history. |

### 35.1. Một tối ưu gây sai semantic dữ liệu

Một developer bỏ việc copy **note_content** để migration chạy nhanh, dự định tải body từ server sau. Nhưng N02/N03/N05 **chưa gửi lên server**, nên cách này **mất bản nháp**. Chỉ cho phép rebuild **cache tái tạo chắc chắn được**; domain data và pending operations phải giữ nguyên.

### 35.2. Một “backup tồn tại” chưa chứng minh restore được

Tệp .bak có thể **thiếu WAL pages, attachments, key accessibility hoặc owner metadata**. Luôn thực hiện **restore rehearsal vào staging**, mở bằng đúng framework, kiểm invariants, rồi mới công bố backup/recovery strategy có hiệu lực.

## 36. Checklist migration, backup và recovery trước phát hành

### 36.1. Trước khi code

- [ ] Có **inventory dữ liệu**: remote-reconstructable cache, user drafts, outbox, attachments, crypto keys, session state.
- [ ] Ghi **app version, DB schema version, sync payload version và encryption version** riêng.
- [ ] Xác định **oldest-supported source schema** và graph V4→V5→V6 hoặc các đường khác.
- [ ] Có **migration plan Android Room** và **Core Data/SwiftData** riêng theo persistence stack thực tế.
- [ ] Có contract **I01–I10**, nhất là owner/body/pending operations.
- [ ] Có **backup/restore & forward-fix** strategy được phê duyệt, không destructive fallback cho drafts.
- [ ] Có dự toán **storage/latency/thermal** trên data sizes đại diện.

### 36.2. Trước khi migration chạy

- [ ] Tắt/điều phối **background writers/sync** để không race với schema change.
- [ ] Store/keys truy cập được và session/owner metadata đúng.
- [ ] Dung lượng dự kiến gồm **DB/temp/WAL/attachments/backup + margin**.
- [ ] Nếu snapshot được yêu cầu, dùng **consistent backup API/protocol** và kiểm manifest.
- [ ] App startup state là **MIGRATING**, chưa báo local READY.
- [ ] Không gọi network hoặc xóa external files trong SQLite transaction.

### 36.3. Trong/sau migration

- [ ] Migration transaction/callback quản lý **atomic schema/version boundaries**.
- [ ] V4→V5 copy đủ notes/content và **chỉ 3 pending outbox** trong fixture.
- [ ] V5→V6 giữ outbox IDs, retry_after_ms=0 và server_revision=NULL.
- [ ] Kiểm **row counts, note IDs, owner IDs, body/timestamps, FK/constraints, op identity**, không chỉ schema version.
- [ ] Kiểm **reopen** không backfill lặp và **skip-version path** đúng.
- [ ] Attachment copy có **checksum, pointer commit, journal/recovery, deferred cleanup**.
- [ ] Encryption key/file protection không bị bypass hoặc ghi plaintext.
- [ ] Sau READY, test **create/edit/save offline, account switch, sync idempotency**.

### 36.4. Negative-path và recovery

- [ ] Test **crash trước COMMIT**, **kill giữa các stages**, **reopen V6**.
- [ ] Test **low storage, key unavailable, corrupt store, schema mismatch, missing path**.
- [ ] Test **WAL backup và missing/mismatched attachment manifest**.
- [ ] Test **snapshot owner mismatch** và **restore có dữ liệu mới sau checkpoint**.
- [ ] Test **unsupported downgrade**, chỉ rollback khi DB/schema/protocol đã tương thích.
- [ ] Test **old app/new backend** trong thời gian staged rollout.
- [ ] Không dùng “Clear app data/uninstall” làm recovery mặc định.

### 36.5. Evidence/rollout

- [ ] Run ID gắn **app build, OS/device, source/target schema, database fixture**.
- [ ] Actual outcomes **PASS/FAIL/BLOCKED/NOT_RUN/UNKNOWN** không bị gộp.
- [ ] Mandatory data/security tests phải PASS, không chỉ đạt aggregate threshold.
- [ ] Snapshots/test outputs có **URI/checksum của bytes lưu thực**, permission/retention thích hợp.
- [ ] Canary monitor **migration failure by source schema, pending backlog, restore requests, startup**.
- [ ] Có **incident owner, pause rollout, forward-fix plan, user communication**.
- [ ] RC-02 không sửa result history của RC-01.

## 37. Tài liệu tham khảo chính thức và câu hỏi tự kiểm

Các nguồn dưới đây là điểm bắt đầu để xác minh **API theo phiên bản thực đang dùng**. Vì Room, AndroidX, Xcode, SwiftData và chính sách backup có thể đổi, hãy kiểm **release notes và method signatures** tương ứng trước khi chép code. Các đoạn ví dụ trong bài là **skeleton có ràng buộc**, không phải lệnh đã được chạy.

### 37.1. SQLite và backup atomicity

- [SQLite — Transactions](https://www.sqlite.org/lang_transaction.html): BEGIN/COMMIT/ROLLBACK và transaction boundaries.
- [SQLite — Write-Ahead Logging](https://www.sqlite.org/wal.html): WAL, checkpoint và các tệp liên quan.
- [SQLite — Online Backup API](https://www.sqlite.org/backup.html): snapshot consistent khi DB đang được dùng.
- [SQLite — VACUUM INTO](https://www.sqlite.org/lang_vacuum.html#vacuuminto): bản sao compact theo phiên bản SQLite hỗ trợ.
- [SQLite — PRAGMA foreign_key_check và integrity_check](https://www.sqlite.org/pragma.html): kiểm constraints và integrity; không thay domain invariants.

### 37.2. Android Room và dữ liệu ứng dụng

- [Android Developers — Migrate Room databases](https://developer.android.com/training/data-storage/room/migrating-db-versions): manual/automated migrations, export schemas và paths.
- [Android Developers — Migrate Room 2 to Room 3](https://developer.android.com/training/data-storage/room/migration-2-to-3): thay đổi driver/migration APIs theo library version.
- [Android — RoomDatabase.Builder](https://developer.android.com/reference/androidx/room/RoomDatabase.Builder): cấu hình migrations và các destructive-fallback APIs cần thận trọng.
- [Android — MigrationTestHelper](https://developer.android.com/reference/androidx/room/testing/MigrationTestHelper): kiểm Room schema migrations; kiểm lại đúng dependency/package Room version.
- [Android — Back up user data](https://developer.android.com/identity/data/autobackup): phạm vi Android Auto Backup, exclusions và thiết bị/OS policies.
- [Android — Data and file storage](https://developer.android.com/training/data-storage): app files, local persistence và sandbox.

### 37.3. Apple Core Data, SwiftData và file protection

- [Apple — Migrating your data model automatically](https://developer.apple.com/documentation/coredata/migrating-your-data-model-automatically): lightweight migration và model inference.
- [Apple — Staged migrations](https://developer.apple.com/documentation/coredata/staged-migrations): stage transitions cho các thay đổi phức tạp.
- [Apple — NSMigrationManager](https://developer.apple.com/documentation/coredata/nsmigrationmanager): manual migrations/mapping models.
- [Apple — SchemaMigrationPlan](https://developer.apple.com/documentation/swiftdata/schemamigrationplan): SwiftData versioned schemas và stages.
- [Apple — MigrationStage custom migration](https://developer.apple.com/documentation/swiftdata/migrationstage/custom%28fromversion%3Atoversion%3Awillmigrate%3Adidmigrate%3A%29): custom callbacks và version semantics.
- [Apple — File Protection](https://developer.apple.com/documentation/foundation/fileprotectiontype): data protection classes và khả năng truy cập file.
- [Apple — Core Data](https://developer.apple.com/documentation/coredata) và [SwiftData](https://developer.apple.com/documentation/swiftdata): framework storage abstractions, không được coi SQLite physical layout là public API chung.

### 37.4. Mười lăm câu hỏi tự kiểm

| Câu hỏi | Đáp án ngắn |
|---|---|
| **1.** Có thể xóa local DB để chữa thiếu migration path không? | **Không** với user drafts/outbox; cần path hoặc recovery an toàn. |
| **2.** V4 fixture có bao nhiêu notes và PENDING? | **6 notes, 3 PENDING**. |
| **3.** V5 phải có bao nhiêu note_content và outbox? | **6 note_content, 3 outbox**. |
| **4.** V6 retry_after_ms mới là gì? | **0** theo default đã định. |
| **5.** V6 server_revision ban đầu là gì? | **NULL**, không phải chuỗi "0". |
| **6.** Từ V4 lên thẳng R6 cần những stage nào? | **4→5→6**, hoặc đường 4→6 tương đương đã test. |
| **7.** Kill trước COMMIT 4→5 thường để lại gì? | **V4** sau SQLite atomic rollback đúng. |
| **8.** Kill sau COMMIT 4→5 nhưng trước 5→6? | **V5**, lần sau chạy 5→6. |
| **9.** Copy duy nhất .db trong WAL mode có chắc nhất quán? | **Không**. |
| **10.** Pinning hay TLS giúp cứu DB khi key mã hóa local unavailable? | **Không**, xử lý KEY_UNAVAILABLE/recovery. |
| **11.** Cùng operationId retry 2 lần và server idempotent tạo mấy effect? | **1 business effect**. |
| **12.** Dự toán lưu trữ fixture với margin? | **107,5 MiB**, thiếu **7,5 MiB** nếu free100. |
| **13.** RC-01 P8 có execution coverage? | **11/14=78,57%**. |
| **14.** RC-01 P8 có pass among executed? | **9/11=81,82%**. |
| **15.** Có được rollback R4/V4 binary vào DB V6 không? | **Không** nếu chưa có downgrade compatibility đã test. |

### 37.5. Bài tập mở

Trong một ứng dụng được phép phát triển, hãy lập **version graph của ít nhất hai store versions**, chọn một dữ liệu **không thể re-download**, mô tả **migration strategy, snapshot/recovery protocol, một fault-injection case, một owner-isolation test và một release gate**. Nếu chưa có thiết bị/Xcode/Android test lab, nộp **test design và expected outcomes**, không gắn nhãn đã chạy.

## 38. Kết luận

**Migration dữ liệu cục bộ phải được xem là một thay đổi hợp đồng bền vững giữa các phiên bản ứng dụng, không phải vài câu ALTER TABLE.** Đường V4→V5→V6 của FieldNotes minh họa vì sao cần bảo vệ **6 ghi chú gốc, 6 nội dung, 3 thao tác PENDING, đúng hai tài khoản và không có foreign-key violations**. Sự kiện migration đã hoàn thành **không đồng nghĩa** các thao tác đã được server ACK.

Android Room cung cấp migration graph, automatic/manual migrations, schema exports và test helpers; iOS Core Data và SwiftData có các mô hình versioned migration riêng. Chỉ chọn lightweight/auto khi framework thực sự hỗ trợ **semantic change**; trường hợp tách bảng, sinh outbox hay chuyển encryption/files cần **custom mapping và verification**, không giả định thư viện tự suy đúng.

**Transaction** bảo vệ SQL trong điều kiện phù hợp, nhưng **external files, WAL backup, encryption keys, user sessions và network ACK** cần protocol bổ sung. Khi xảy ra lỗi, phân biệt **V4 rollback, V5 committed, V6 valid, low storage, key unavailable, corrupt store và unsupported downgrade** rồi mới chọn retry, restore hoặc forward-fix. Không bao giờ dùng **destructive reset** làm cách phục hồi mặc định cho bản nháp offline.

Một đợt phát hành chỉ đáng tin khi có **old-store fixtures, skip-version/device tests, crash/low-disk/key cases, verified backups, idempotent sync, owner checks, audit evidence và staged rollout**. Với bài toán giả định RC-01, **9 PASS/11 executed** vẫn **NO-GO** vì còn lỗi low-storage/attachment recovery; chỉ một RC mới có **actual evidence** và tất cả mandatory invariants đạt mới có cơ sở đề xuất GO. **Lịch sử lỗi cũ phải được giữ nguyên.**

Nguyên tắc xuyên suốt: **bảo toàn dữ liệu người dùng trước, xác minh đúng bản ghi và chủ sở hữu, phục hồi có kiểm soát, rồi mới tối ưu thời gian nâng cấp và trải nghiệm.**


