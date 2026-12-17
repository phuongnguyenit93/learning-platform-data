# SQLite và Room cho dữ liệu có cấu trúc trên Android

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **SQLite** là cơ sở dữ liệu quan hệ nhúng và **Room** là tầng truy cập dữ liệu của Jetpack dựa trên SQLite; phân biệt với DataStore, bộ nhớ tạm và lưu tệp.
- Thiết kế **bảng, khóa chính, khóa ngoại, chỉ mục, ràng buộc và truy vấn SQL** cho dữ liệu ứng dụng di động.
- Xây dựng một lớp lưu trữ Android bằng **Room Entity, DAO, Database, Kotlin coroutines và Flow**; phân biệt các API **Room 2.x** và **Room 3.x**.
- Sử dụng **transaction**, cập nhật có điều kiện theo **revision**, và outbox để lưu bản nháp ngoại tuyến mà không mất dữ liệu khi có nhiều tác vụ đồng thời.
- Thiết kế **migration** không xóa dữ liệu người dùng, kiểm tra lịch sử schema và xử lý lỗi nâng cấp.
- Hiểu các giới hạn về **concurrency, WAL, index, paging, file attachment, bảo mật, sao lưu và xóa dữ liệu theo tài khoản**.
- Viết các bài kiểm thử trên repository/database, bao gồm transaction rollback, process death, schema migration và nhiều worker đồng bộ.

## 1. Tình huống xuyên suốt: phiếu kiểm tra thiết bị hoạt động ngoại tuyến

Trong dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**, kỹ thuật viên dùng ứng dụng **Field Inspection** trên Android để lập phiếu kiểm tra thiết bị. Ứng dụng phải:

1. Hiển thị danh sách phiếu của tổ chức hiện hành, tìm kiếm và lọc theo trạng thái.
2. Lưu ghi chú dù không có Internet.
3. Liên kết mỗi phiếu với nhiều ảnh, nhưng không nhét toàn bộ ảnh lớn vào danh sách tải về.
4. Giữ lịch sử trạng thái **đã lưu trên thiết bị** và **chờ đồng bộ**.
5. Không để hai màn hình hoặc một tác vụ nền ghi đè bản sửa mới bằng bản cũ.
6. Nâng cấp ứng dụng mà không làm mất những phiếu chưa kịp đồng bộ.
7. Khi process bị hệ điều hành kết thúc, mở lại vẫn thấy dữ liệu đã cam kết lưu.
8. Không lộ phiếu của tổ chức A khi người dùng chuyển sang tổ chức B.

Ví dụ dữ liệu:

~~~text
Phiếu:          EQ-204
Tổ chức:        ORG-A
Ghi chú:        "Đã kiểm tra ổ trục"
Local revision: 7
Trạng thái:     LOCAL_SAVED / PENDING_SYNC
Ảnh:           photo-1.jpg, photo-2.jpg
Outbox:         operation X, payloadRevision=7
~~~

**Yêu cầu bất biến:**

> Khi UI đã báo **“Đã lưu trên thiết bị”**, mọi dữ liệu thuộc lần commit đó phải đọc lại được từ kho bền vững ngay cả khi Activity hoặc process không còn. **“Đã đồng bộ”** chỉ được dùng sau khi backend xác nhận theo hợp đồng, không phải khi một Worker vừa được lên lịch.

Để đạt mục tiêu này, ta dùng **SQLite/Room** cho bản ghi có cấu trúc, **file storage** cho ảnh, và một **outbox bền vững** điều phối yêu cầu mạng.

## 2. Chọn đúng phương án lưu trữ

Android cung cấp nhiều tầng lưu trữ, mỗi tầng có bài toán thích hợp.

| Giải pháp | Phù hợp với | Không nên dùng làm |
| --- | --- | --- |
| **Kotlin state/Compose remember** | State UI tồn tại trong phiên hiển thị | Nguồn dữ liệu bền vững qua process death |
| **SavedStateHandle/rememberSaveable** | Dữ liệu khôi phục nhỏ theo hợp đồng vòng đời | CSDL chứa hàng nghìn phiếu hoặc ảnh |
| **DataStore** | Preference và một số trạng thái dữ liệu nhỏ, thường được lưu theo kiểu | Kho truy vấn quan hệ phức tạp nhiều bảng |
| **File storage** | Ảnh, âm thanh, tài liệu lớn | Tìm kiếm/lọc/join mọi metadata bằng cách quét thủ công |
| **SQLite** | Bảng có cấu trúc, truy vấn SQL, index, transaction, khóa ngoại | Tự giải quyết đồng bộ đa thiết bị hay quyền server |
| **Room** | Truy cập SQLite có kiểm tra câu lệnh và mapping theo kiểu, hỗ trợ coroutine/Flow | Thay thế hoàn toàn kiến thức SQL và transaction |
| **Backend API** | Dữ liệu chia sẻ, quyền tập trung, phiên bản phía server | Bảo đảm app luôn dùng được khi thiết bị ngoại tuyến |

**SQLite và Room không phải hai database độc lập:** Room quản lý một database SQLite và tạo lớp truy cập dữ liệu; dữ liệu vẫn tuân theo quy tắc SQL, khóa và transaction của SQLite.

### 2.1. Khi nào dùng Room?

Room đặc biệt phù hợp khi:

- Có quan hệ **một-nhiều**, ví dụ một phiếu chứa nhiều ảnh.
- Cần lọc, sắp xếp, tìm kiếm, tổng hợp và phân trang dữ liệu.
- Có nhiều thao tác ghi cần **atomicity**.
- Cần **schema version/migration** sau mỗi lần phát hành.
- Muốn quan sát dữ liệu bằng **Flow** để cập nhật Compose.
- Muốn giảm số lượng raw SQL/cursor boilerplate và phát hiện lỗi truy vấn từ lúc biên dịch.

Room không tự thiết kế schema tốt. Một bảng lưu mọi phiếu thành một chuỗi JSON lớn vẫn có thể dùng Room, nhưng sẽ đánh mất nhiều lợi thế về index, constraint và cập nhật cục bộ.

### 2.2. Khi nào không nên dùng database?

Một cờ giao diện như **darkModeEnabled** thường phù hợp DataStore hơn một bảng quan hệ phức tạp. Một ảnh 15 MB thường thích hợp lưu thành tệp được quản lý trong sandbox; SQLite chỉ giữ **ID, đường dẫn tương đối, checksum, kích thước và trạng thái**. Không cần SQLite chỉ để chứa một TextField đang gõ nhưng chưa hứa lưu.

## 3. SQLite là gì và lưu dữ liệu theo kiểu nào?

**SQLite** là một thư viện cơ sở dữ liệu quan hệ nhúng, không phải một server riêng cần deploy. Trên Android, app có thể có tệp database trong vùng riêng, và SQLite thực hiện truy vấn trên dữ liệu đó.

### 3.1. Table, row, column, schema

~~~text
inspection_drafts
-------------------------------------------------------------
id      tenant_id  notes             revision  updated_at_ms
EQ-204  ORG-A      Đã kiểm tra...    7         1790000000000
EQ-205  ORG-A      Chưa hoàn tất     2         1790000300000
EQ-401  ORG-B      ...               5         1790000400000
~~~

- **Table** biểu diễn một tập bản ghi cùng schema.
- **Row** là một bản ghi.
- **Column** mang một giá trị có quy ước kiểu và ý nghĩa.
- **Primary key** xác định bản ghi duy nhất.
- **Foreign key** liên kết bảng con với bảng cha.
- **Index** tăng tốc những truy vấn theo cột phù hợp, đổi lại chi phí ghi và dung lượng.
- **Constraint** ngăn một số loại dữ liệu không hợp lệ từ gốc.

### 3.2. Kiểu lưu trữ của SQLite

SQLite có những **storage classes** chính:

| Storage class | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **NULL** | Không có giá trị | Chưa có thời điểm đồng bộ |
| **INTEGER** | Số nguyên | Revision, epoch milliseconds |
| **REAL** | Số thực nhị phân | Đo lường khi sai số được chấp nhận |
| **TEXT** | Chuỗi Unicode | Ghi chú, tenant ID, mã tiền tệ |
| **BLOB** | Byte sequence | Hash/dữ liệu nhị phân nhỏ có mục đích |

SQLite có **type affinity** và hệ thống kiểu linh hoạt; khai báo kiểu của cột không luôn đồng nghĩa DB sẽ từ chối mọi giá trị không đúng kiểu. Với thiết kế cần type constraint chặt hơn, hãy xem xét khả năng **STRICT tables** theo phiên bản SQLite/driver đang chạy, đồng thời bảo vệ quy tắc kiểu ở Room/domain layer.

Không giả định mọi phiên bản SQLite do Android hệ thống cung cấp đều hỗ trợ cùng một tính năng. **Bundled SQLite driver** có thể giúp dùng phiên bản SQLite nhất quán hơn giữa nhiều thiết bị khi lựa chọn này phù hợp dự án.

### 3.3. Date/time và tiền tệ

SQLite không có một storage class riêng luôn hiểu mọi **Instant**, **LocalDate** hoặc **BigDecimal** của Kotlin:

- **Instant đã xảy ra:** thường biểu diễn bằng **epoch milliseconds INTEGER** hoặc dạng text tiêu chuẩn theo schema.
- **Ngày lịch không có giờ:** có thể dùng text **YYYY-MM-DD** theo hợp đồng lịch Gregorian, không tự ép thành 00:00 UTC.
- **Tiền:** thường dùng **INTEGER minor units** nếu có thang đo cố định theo nghiệp vụ, hoặc **TEXT decimal** với converter/domain validation khi cần độ chính xác khác.
- **Số điện thoại/mã bưu chính:** dùng **TEXT**, vì có dấu **+**, số 0 đầu và có thể có chữ.

**Không dùng REAL/Double cho tiền** nếu các phép tính cần độ chính xác thập phân. Lưu decimal dạng TEXT tránh sai số nhị phân, nhưng **sắp xếp theo TEXT mặc định không phải so sánh số học**; nếu cần truy vấn range/sort trên tiền, hãy thiết kế lại kiểu lưu hoặc cột phục vụ tính toán có scale rõ.

### 3.4. NULL và logic ba giá trị

~~~sql
-- Tìm bản ghi chưa có thời điểm đồng bộ.
SELECT id
FROM inspection_drafts
WHERE last_synced_at_ms IS NULL;
~~~

Không viết điều kiện so sánh bằng với NULL: so sánh với NULL trong SQL trả UNKNOWN, không tương đương IS NULL. Khác biệt giữa **NULL**, chuỗi rỗng và 0 phải được quy định theo nghiệp vụ, không gộp tùy tiện. Cột last_synced_at_ms ở ví dụ này là một trường **có thể bổ sung** khi schema mở rộng, chưa xuất hiện trong bảng DDL minh họa ở phần kế tiếp.

## 4. Thiết kế schema quan hệ cho phiếu, ảnh và outbox

Một schema tốt ưu tiên **khóa ổn định, constraint và mối liên hệ rõ**, thay vì để tất cả dữ liệu trong một bảng không có ràng buộc.

### 4.1. Sơ đồ quan hệ

~~~mermaid
erDiagram
    INSPECTION_DRAFTS ||--o{ DRAFT_ATTACHMENTS : "has"
    INSPECTION_DRAFTS {
        TEXT id PK
        TEXT tenant_id
        TEXT notes
        INTEGER revision
        TEXT sync_status
        INTEGER updated_at_epoch_ms
    }
    DRAFT_ATTACHMENTS {
        TEXT attachment_id PK
        TEXT draft_id FK
        TEXT relative_path
        TEXT sha256
        TEXT upload_status
    }
    OUTBOX_OPERATIONS {
        TEXT operation_id PK
        TEXT draft_id
        TEXT tenant_id
        INTEGER payload_revision
        TEXT notes_snapshot
        TEXT status
        INTEGER next_attempt_at_ms
    }
~~~

**OutboxOperations không có foreign key xóa tầng tự động tới phiếu** trong ví dụ để tránh mất yêu cầu gửi khi phiếu bị xóa/tạo tombstone. Nếu hệ thống thật yêu cầu foreign key, cần thiết kế chính sách **xóa, tombstone và retention** nhất quán.

### 4.2. SQL DDL minh họa

~~~sql
CREATE TABLE inspection_drafts (
    id TEXT NOT NULL PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    revision INTEGER NOT NULL DEFAULT 0
        CHECK (revision >= 0),
    sync_status TEXT NOT NULL DEFAULT 'LOCAL'
        CHECK (sync_status IN ('LOCAL', 'PENDING', 'SYNCED', 'CONFLICT')),
    updated_at_epoch_ms INTEGER NOT NULL
);

CREATE INDEX idx_draft_tenant_updated
ON inspection_drafts(tenant_id, updated_at_epoch_ms DESC, id DESC);

CREATE TABLE draft_attachments (
    attachment_id TEXT NOT NULL PRIMARY KEY,
    draft_id TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    upload_status TEXT NOT NULL,
    FOREIGN KEY (draft_id)
        REFERENCES inspection_drafts(id)
        ON DELETE RESTRICT
);

CREATE INDEX idx_attachment_draft
ON draft_attachments(draft_id);

CREATE TABLE outbox_operations (
    operation_id TEXT NOT NULL PRIMARY KEY,
    draft_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    payload_revision INTEGER NOT NULL,
    notes_snapshot TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('PENDING', 'IN_FLIGHT', 'NEEDS_AUTH', 'COMPLETED')),
    next_attempt_at_ms INTEGER NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0
        CHECK (attempt_count >= 0)
);

CREATE INDEX idx_outbox_due
ON outbox_operations(status, next_attempt_at_ms);
~~~

Đây là **DDL thiết kế minh họa**, không phải tệp migration cần chạy trực tiếp nếu Room đang tự tạo schema từ annotation. **Schema do Room generate phải khớp annotation**, kể cả index, foreign key, nullability và default; thêm constraint thủ công ngoài mô hình Room cần cân nhắc cách Room kiểm tra schema khi mở DB.

### 4.3. Khóa và tenant isolation

Sử dụng ID ổn định, ví dụ UUID được sinh hợp lệ, giúp tạo dữ liệu offline trước khi server có thể cấp ID. Nhưng **một UUID không thay thế quyền truy cập**. Mọi truy vấn dữ liệu tổ chức cần có **tenantId/account scope**:

~~~sql
SELECT id, notes, revision
FROM inspection_drafts
WHERE tenant_id = :tenantId
ORDER BY updated_at_epoch_ms DESC, id DESC;
~~~

Không chỉ kiểm tra tenant ở màn hình trước, rồi DAO truy vấn bản ghi theo ID mà bỏ qua owner. Backend vẫn phải xác minh quyền trên tài khoản thật; tenant_id trong DB local chỉ là một lớp cách ly và tránh trộn dữ liệu.

### 4.4. Khóa ngoại và lựa chọn ON DELETE

| Chính sách | Khi nào cân nhắc | Nguy cơ |
| --- | --- | --- |
| **RESTRICT/NO ACTION** | Không cho xóa phiếu khi metadata ảnh còn tham chiếu | Cần quy trình cleanup rõ |
| **CASCADE** | Bản ghi con thật sự phải bị xóa cùng cha | Có thể làm mất metadata ảnh/outbox quan trọng |
| **SET NULL** | Bản ghi con được phép tồn tại mà không có cha | Phải cho cột nullable và có semantics rõ |
| **Tombstone/soft delete** | Cần đồng bộ thao tác xóa với backend | Phải có cleanup/retention, không tăng bảng vô hạn |

SQLite yêu cầu **PRAGMA foreign_keys=ON** trên các connection khi dùng raw SQLite; Room khai báo ForeignKey và quản lý connection theo contract của nó. Không viết direct SQLite mở connection khác rồi mặc định cấu hình PRAGMA sẽ được giữ giữa mọi connection.

### 4.5. UNIQUE constraints và index

Nếu operation ID đã là **PRIMARY KEY** thì tự nó phải duy nhất; một lần enqueue trùng ID sẽ bị chặn theo conflict policy. Không dùng **OnConflictStrategy.REPLACE** cho outbox nếu như vậy có thể ghi đè trạng thái **COMPLETED** hoặc thay payload của một operation đã được gửi.

Một **UNIQUE index** có thể dùng cho business key nội bộ khi hợp đồng yêu cầu, nhưng phải cân nhắc tenant:

~~~sql
CREATE UNIQUE INDEX idx_external_code_per_tenant
ON inspection_drafts(tenant_id, id);
~~~

Index trên chỉ **minh họa cấu trúc unique composite**; nếu id đã là primary key toàn cục thì unique composite này có thể dư thừa. Trong production, chỉ tạo index khi nó phục vụ ràng buộc/truy vấn thực sự.

## 5. Đọc dữ liệu bằng SQL

### 5.1. SELECT, WHERE, ORDER BY, LIMIT

~~~sql
SELECT id, notes, revision
FROM inspection_drafts
WHERE tenant_id = :tenantId
  AND sync_status = 'PENDING'
ORDER BY updated_at_epoch_ms DESC, id DESC
LIMIT :pageSize;
~~~

Trong SQL thuần, các dấu **:tenantId** là named bind parameters do driver/library truyền giá trị. Dùng **parameterized query**, không nối chuỗi user input trực tiếp vào SQL để tránh SQL injection và các lỗi escape.

### 5.2. Đếm và tổng hợp

~~~sql
SELECT sync_status, COUNT(*) AS count
FROM inspection_drafts
WHERE tenant_id = :tenantId
GROUP BY sync_status;
~~~

**COUNT(*)** đếm các hàng, còn **COUNT(column)** không đếm NULL trong column. Khi tính tổng tiền/đơn vị, cần xem chính sách decimal và không nhầm phép tổng kiểu REAL với tính tiền chính xác.

### 5.3. JOIN để đọc metadata ảnh

~~~sql
SELECT d.id, d.notes, a.attachment_id, a.relative_path
FROM inspection_drafts AS d
LEFT JOIN draft_attachments AS a
    ON a.draft_id = d.id
WHERE d.id = :draftId
  AND d.tenant_id = :tenantId;
~~~

LEFT JOIN trả một dòng cho mỗi ảnh, có thể lặp thông tin phiếu. Với màn hình danh sách chỉ cần **số ảnh**, truy vấn một **COUNT** hoặc projection phù hợp sẽ hiệu quả hơn việc tải toàn bộ ảnh/quan hệ cho mọi hàng.

### 5.4. Tránh SELECT * trên mọi màn hình

Nếu một list item chỉ dùng ID, title, revision và updatedAt, đừng buộc Room giải mã toàn bộ notes dài, JSON và metadata ảnh của mỗi phiếu. Có thể tạo một **projection DTO** riêng và DAO query chọn đúng cột.

### 5.5. Pagination với sort key ổn định

Phân trang bằng LIMIT/OFFSET dễ dùng, nhưng OFFSET lớn phải bỏ qua nhiều hàng và dữ liệu mới chèn có thể làm item bị lặp/thiếu khi phân trang.

Với thứ tự **updated_at_epoch_ms DESC, id DESC**, keyset pagination có thể:

~~~sql
SELECT id, notes, revision, updated_at_epoch_ms
FROM inspection_drafts
WHERE tenant_id = :tenantId
  AND (
    updated_at_epoch_ms < :lastUpdated
    OR (
      updated_at_epoch_ms = :lastUpdated
      AND id < :lastId
    )
  )
ORDER BY updated_at_epoch_ms DESC, id DESC
LIMIT :pageSize;
~~~

**lastUpdated/lastId** là khóa cuối trang trước. Đảm bảo order deterministic; nếu updatedAt có nhiều giá trị trùng, **id** đóng vai trò tie-breaker. Không dùng offset từ server làm khóa trang local nếu hai nguồn dữ liệu có tiêu chí sắp xếp khác.

### 5.6. Tìm kiếm ghi chú

Phép LIKE với mẫu ký tự đại diện ở đầu có thể gây full scan; với dữ liệu lớn và tìm kiếm theo token, cân nhắc **Full Text Search (FTS)** nếu phiên bản SQLite/driver và yêu cầu ngôn ngữ phù hợp. Room 3.x có khả năng khai báo FTS theo API tương ứng, nhưng **FTS tokenizer/Unicode, tiếng Việt có dấu và quy tắc xóa chỉ mục** cần kiểm thử. Không áp dụng FTS chỉ vì thấy cú pháp ngắn nếu dữ liệu chỉ vài chục phiếu.

## 6. Transaction, ACID và truy cập đồng thời

Một transaction nhóm nhiều lệnh SQL thành **một đơn vị công việc**. Các tính chất ACID:

- **Atomicity:** các thay đổi thuộc transaction được commit cùng nhau hoặc rollback.
- **Consistency:** những constraint đã khai báo của DB vẫn được duy trì; logic domain ngoài DB vẫn do ứng dụng kiểm tra.
- **Isolation:** mức độ nhìn thấy thay đổi giữa các transaction theo cơ chế SQLite.
- **Durability:** khi commit thành công theo cấu hình/journal/filesystem, dữ liệu bền vững theo những bảo đảm của SQLite và nền tảng.

### 6.1. Ghi notes và outbox trong cùng transaction

Anti-pattern:

~~~text
1. UPDATE draft notes/revision -> commit
2. Process bị kill
3. INSERT outbox operation -> chưa chạy

Kết quả: dữ liệu local có revision mới,
nhưng không có record cần đồng bộ.
~~~

Thiết kế đúng:

~~~sql
BEGIN IMMEDIATE;

UPDATE inspection_drafts
SET notes = :notes,
    revision = revision + 1,
    sync_status = 'PENDING',
    updated_at_epoch_ms = :nowMs
WHERE id = :draftId
  AND tenant_id = :tenantId
  AND revision = :expectedRevision;

-- Chỉ INSERT outbox nếu lệnh UPDATE đã thay đổi đúng 1 hàng.
-- Kiểm tra affected row count ở code repository.
INSERT INTO outbox_operations (
    operation_id, draft_id, tenant_id, payload_revision,
    notes_snapshot, status, next_attempt_at_ms, attempt_count
) VALUES (
    :operationId, :draftId, :tenantId, :newRevision,
    :notes, 'PENDING', :nowMs, 0
);

COMMIT;
~~~

**Đây là sơ đồ SQL có chỗ kiểm tra trong ứng dụng**, không phải một script độc lập tự động bỏ qua INSERT khi UPDATE tác động 0 hàng. Repo phải đọc **affected row count** và rollback/không INSERT nếu version đã thay đổi. Khi outbox insert thất bại, transaction phải rollback cả ghi phiếu.

### 6.2. Lost update và optimistic concurrency

~~~text
Scene A đọc notes="X", revision=7
Scene B đọc notes="X", revision=7
A ghi notes="XA" WHERE revision=7 -> 1 row, revision=8
B ghi notes="XB" WHERE revision=7 -> 0 row
~~~

B nhận **Conflict**; không được tự overwrite XA. Việc kiểm tra revision và cập nhật trong **một câu UPDATE có điều kiện** loại bỏ khoảng hở giữa **SELECT kiểm tra** và **UPDATE không điều kiện**.

**Mutex/actor trong RAM không bảo vệ trực tiếp những process hoặc thiết bị khác**. Khi có nhiều scene, process và worker, transaction/version ở DB và hợp đồng backend quan trọng hơn khóa cục bộ trong ViewModel.

### 6.3. WAL và người đọc/người ghi

**Write-Ahead Logging (WAL)** ghi thay đổi vào journal dạng WAL, thường cho phép **người đọc và người ghi hoạt động đồng thời tốt hơn** một số chế độ rollback journal. Điều đó không có nghĩa có thể ghi song song không giới hạn:

- SQLite vẫn cần điều phối **các writer**; một transaction ghi dài có thể chặn writer khác.
- Read transaction dài có thể ảnh hưởng checkpoint và kích thước WAL.
- Những file liên quan như **.db-wal** và **.db-shm** có thể tồn tại trong quá trình chạy.
- Không tự copy riêng file .db khi DB còn đang mở rồi gọi đó là một backup nhất quán.
- Với database backup, dùng cơ chế SQLite/Android được hỗ trợ hoặc đóng/checkpoint theo quy trình được kiểm thử.

Không tự mở nhiều connection với cấu hình WAL, foreign key và locking khác nhau rồi giả định mọi thư viện đều tuân thủ cùng một contract.

### 6.4. Không thực hiện network trong DB transaction

Sai về kiến trúc:

~~~text
BEGIN TRANSACTION
  UPDATE draft
  await API upload 20 MB
  UPDATE outbox
COMMIT
~~~

Nếu mạng chậm, transaction giữ tài nguyên database lâu và có thể khiến UI ghi bản nháp bị chặn. Tốt hơn:

1. Transaction ghi **draft + outbox** thật nhanh.
2. Commit.
3. Worker đọc outbox rồi gửi mạng **bên ngoài transaction**.
4. Transaction ngắn khác cập nhật ack/status/attempt.

### 6.5. Cancellation không thay thế transaction và recovery

Coroutine bị cancel giữa lúc ghi transaction có thể dẫn đến rollback theo contract của Room, nhưng không giả định mọi side effect ngoài DB cũng rollback. Nếu tệp ảnh đã được ghi thành công hoặc server đã nhận request trước đó, cần cleanup/đối soát riêng.

Khi UI hiển thị **Saved**, ứng dụng cần dựa trên **repository receipt** sau commit, không dựa vào việc đã bắt đầu một coroutine hoặc đã update state trong Compose.

## 7. Room năm 2026: phân biệt Room 2.x với Room 3.x

Room là một thư viện Jetpack mà API thay đổi theo major version. Tại thời điểm viết bài (**tháng 12/2026**), Room 3.0 đã có bản ổn định, song nhiều dự án Android đang dùng Room 2.x. **Không copy lẫn API của hai major version**.

| Chủ đề | Room 2.x | Room 3.x |
| --- | --- | --- |
| Maven/artifact | androidx.room:room-runtime | androidx.room3:room3-runtime |
| Package của annotation | androidx.room | androidx.room3 |
| Compiler | KSP hoặc cách cũ tùy phiên bản | **KSP bắt buộc**, Kotlin code generation |
| API DAO | Có thể chứa code đồng bộ trên Android cũ; coroutine/Flow cũng được hỗ trợ | DAO hoạt động theo coroutine, các hàm đơn lẻ thường suspend trừ observable return types |
| Driver | Có SupportSQLite compatibility API | **SQLiteDriver**; API core không dùng SupportSQLite trực tiếp |
| Transaction mức database | withTransaction (thường gặp) | **withWriteTransaction/withReadTransaction** |
| Migration callback | Tùy chế độ driver/version, có bản nhận SupportSQLiteDatabase | **suspend migrate(SQLiteConnection)** |
| Converter cột | TypeConverter / TypeConverters | **ColumnTypeConverter / ColumnTypeConverters** |
| Truy vấn quan sát | Flow được hỗ trợ | Flow là lựa chọn cơ bản; integrations khác có DAO return type converter |

Các ví dụ Kotlin dưới đây chọn **Room 3.x** làm chuẩn nhất quán. Nếu dự án thực đang ở Room 2.8, **không thay import và dependency rồi giữ nguyên mọi đoạn transaction/migration**; hãy đọc tài liệu migration chính thức và nâng cấp theo từng bước.

### 7.1. Vì sao phiên bản quan trọng?

Một snippet có import từ androidx.room nhưng gọi vớiWriteTransaction của androidx.room3 có thể không compile. Một migration khai báo override fun thay vì override suspend fun có thể sai chữ ký Room 3. Một converter cũ dùng @TypeConverter không tự được giải quyết bằng việc chỉ đổi Maven artifact.

Với codebase production cần ghi rõ:

- **Room major/minor**.
- **Kotlin/KSP compatibility** và Android Gradle Plugin.
- Driver SQLite được chọn.
- Những dependency như Paging/LiveData/RxJava có cần converter registration theo Room 3 không.
- Database schema version hiện hành và những bản đã phát hành.

### 7.2. Room không thay SQL

Room cung cấp:

1. **Compile-time query verification** theo schema.
2. Mapping giữa Kotlin class và row.
3. API DAO/transaction và kết hợp coroutine.
4. Theo dõi invalidation để tạo **Flow**.
5. Version, migration và schema validation.

Room không tự phát minh tenant security, phép đồng bộ xung đột hay quy tắc lưu ảnh. SQL và thiết kế nghiệp vụ vẫn là nguồn kiến thức cần hiểu.

## 8. Thiết lập Room 3 cho dự án Android

### 8.1. Dependencies và KSP

Ví dụ dạng Gradle Kotlin DSL (phiên bản minh họa theo Room 3 ổn định 3.0.3; chọn bộ version tương thích với dự án):

~~~kotlin
plugins {
    // Android/Kotlin plugins của dự án được cấu hình ở nơi khác.
    id("com.google.devtools.ksp")
    id("androidx.room3")
}

dependencies {
    val roomVersion = "3.0.3"
    implementation("androidx.room3:room3-runtime:$roomVersion")
    ksp("androidx.room3:room3-compiler:$roomVersion")

    // Khai báo đúng version tương thích qua version catalog.
    implementation(libs.androidx.sqlite.bundled)
}

room3 {
    schemaDirectory("$projectDir/schemas")
}
~~~

Ví dụ giả định plugin KSP và Room được **khai báo phiên bản ở root/settings hoặc version catalog**, và alias **libs.androidx.sqlite.bundled** đã được tạo. Không thể paste trực tiếp vào một project không có các cấu hình đó rồi yêu cầu Gradle chạy. Với Room 3, nên commit **exported schema JSON** vào version control để migration và QA có lịch sử schema.

**Không nhầm RoomDatabase version=1 trong annotation với phiên bản thư viện Room 3.0.3:** một số là **schema version**, một số là **dependency version**, chúng độc lập.

### 8.2. Chọn SQLiteDriver

~~~kotlin
import android.content.Context
import androidx.room3.Room
import androidx.sqlite.driver.bundled.BundledSQLiteDriver

fun createInspectionDatabase(context: Context): InspectionDatabase =
    Room.databaseBuilder<InspectionDatabase>(
        context.applicationContext,
        "inspection.db"
    )
        .setDriver(BundledSQLiteDriver())
        .build()
~~~

Đây là ví dụ dùng **BundledSQLiteDriver**, cho phép sử dụng SQLite được đóng gói thay vì phụ thuộc hoàn toàn phiên bản SQLite do OS cung cấp. Có thể lựa chọn driver khác theo nền tảng, chi phí binary và policy dự án; **không thay driver ở một database production đã phát hành mà bỏ qua migration/kiểm thử tương thích**.

**Tạo database theo phạm vi application/repository**, thường một instance được chia sẻ qua dependency injection. Tránh mỗi lần Composable recompose lại tạo một database/connection pool mới.

### 8.3. Không mở database trong Composable body

Sai:

~~~kotlin
@Composable
fun BadScreen(context: Context) {
    val db = createInspectionDatabase(context)
    // Mỗi lần UI dựng lại có thể tạo một instance mới.
}
~~~

Thay bằng một owner thuộc application/DI và inject DAO/repository vào ViewModel. Khi có account/tenant switch, quyết định database chung có phân vùng hay nhiều database riêng theo kiến trúc; tránh một singleton global tự đọc sai tài khoản.

## 9. Khai báo Entity cho Room

Room ánh xạ Kotlin data class sang bảng. Ví dụ dùng tên cột snake_case **được chỉ định rõ** để khớp các câu SQL ở phần trước.

### 9.1. Phiếu kiểm tra

~~~kotlin
import androidx.room3.ColumnInfo
import androidx.room3.Entity
import androidx.room3.Index
import androidx.room3.PrimaryKey

@Entity(
    tableName = "inspection_drafts",
    indices = [
        Index(value = ["tenant_id", "updated_at_epoch_ms", "id"])
    ]
)
data class InspectionDraftEntity(
    @PrimaryKey
    val id: String,

    @ColumnInfo(name = "tenant_id")
    val tenantId: String,

    val notes: String,
    val revision: Long,

    @ColumnInfo(name = "sync_status")
    val syncStatus: String,

    @ColumnInfo(name = "updated_at_epoch_ms")
    val updatedAtEpochMs: Long
)
~~~

**id** được sinh và quản lý theo quy tắc app, không mặc định server sẽ cấp số nguyên tự tăng. **revision** là bản ghi version của repository, không phải độ dài chuỗi notes.

### 9.2. Metadata ảnh và foreign key

~~~kotlin
import androidx.room3.ColumnInfo
import androidx.room3.Entity
import androidx.room3.ForeignKey
import androidx.room3.Index
import androidx.room3.PrimaryKey

@Entity(
    tableName = "draft_attachments",
    foreignKeys = [
        ForeignKey(
            entity = InspectionDraftEntity::class,
            parentColumns = ["id"],
            childColumns = ["draft_id"],
            onDelete = ForeignKey.RESTRICT
        )
    ],
    indices = [Index(value = ["draft_id"])]
)
data class DraftAttachmentEntity(
    @PrimaryKey
    @ColumnInfo(name = "attachment_id")
    val attachmentId: String,

    @ColumnInfo(name = "draft_id")
    val draftId: String,

    @ColumnInfo(name = "relative_path")
    val relativePath: String,

    val sha256: String,

    @ColumnInfo(name = "upload_status")
    val uploadStatus: String
)
~~~

**ForeignKey.RESTRICT** trong ví dụ bắt app xử lý ảnh trước khi xóa phiếu. Chọn **CASCADE** nếu hành vi xóa con là đúng quy tắc sản phẩm, không chỉ vì dễ viết. SQLite foreign key bảo vệ quan hệ **trong DB**, không xóa tệp ảnh nằm trong filesystem.

### 9.3. Outbox chứa snapshot của thao tác

~~~kotlin
import androidx.room3.ColumnInfo
import androidx.room3.Entity
import androidx.room3.Index
import androidx.room3.PrimaryKey

@Entity(
    tableName = "outbox_operations",
    indices = [
        Index(value = ["status", "next_attempt_at_ms"]),
        Index(value = ["draft_id"])
    ]
)
data class OutboxOperationEntity(
    @PrimaryKey
    @ColumnInfo(name = "operation_id")
    val operationId: String,

    @ColumnInfo(name = "draft_id")
    val draftId: String,

    @ColumnInfo(name = "tenant_id")
    val tenantId: String,

    @ColumnInfo(name = "payload_revision")
    val payloadRevision: Long,

    @ColumnInfo(name = "notes_snapshot")
    val notesSnapshot: String,

    val status: String,

    @ColumnInfo(name = "next_attempt_at_ms")
    val nextAttemptAtMs: Long,

    @ColumnInfo(name = "attempt_count")
    val attemptCount: Int
)
~~~

Một outbox entry có **operationId ổn định**, **payloadRevision** và **notesSnapshot**; worker không tùy tiện đọc notes mới nhất rồi gửi bằng key cũ. Đây là mẫu đơn giản cho thao tác notes; production có thể cần payload snapshot có phiên bản schema, file/attachment IDs, checksum và tokenization của trạng thái sync. **Không lưu access token trong payload outbox.**

### 9.4. Entity không phải domain model hay UI state

Không nên truyền entity database trực tiếp qua mọi tầng rồi để UI mutate và lưu bằng REPLACE:

~~~text
Room Entity <-> Repository mapper <-> Domain Draft
              |
              v
        ViewModel UI State
~~~

Domain model có thể dùng kiểu mạnh như DraftId, AccountId, Revision, DateOnly, Money; Room entity dùng kiểu phù hợp column mapping. UI state có thể có **Dirty/Saving/Saved** và raw editing text, khác sync_status lưu trong DB.

## 10. Data Access Object (DAO) và truy vấn có kiểm tra

### 10.1. DAO của phiếu

~~~kotlin
import androidx.room3.Dao
import androidx.room3.Insert
import androidx.room3.OnConflictStrategy
import androidx.room3.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface InspectionDraftDao {
    @Query(
        "SELECT * FROM inspection_drafts " +
        "WHERE tenant_id = :tenantId " +
        "ORDER BY updated_at_epoch_ms DESC, id DESC"
    )
    fun observeByTenant(
        tenantId: String
    ): Flow<List<InspectionDraftEntity>>

    @Query(
        "SELECT * FROM inspection_drafts " +
        "WHERE id = :id AND tenant_id = :tenantId LIMIT 1"
    )
    suspend fun read(
        id: String,
        tenantId: String
    ): InspectionDraftEntity?

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(draft: InspectionDraftEntity)

    @Query(
        "UPDATE inspection_drafts " +
        "SET notes = :notes, " +
        "revision = revision + 1, " +
        "sync_status = 'PENDING', " +
        "updated_at_epoch_ms = :nowMs " +
        "WHERE id = :id " +
        "AND tenant_id = :tenantId " +
        "AND revision = :expectedRevision"
    )
    suspend fun updateNotesIfCurrent(
        id: String,
        tenantId: String,
        expectedRevision: Long,
        notes: String,
        nowMs: Long
    ): Int
}
~~~

Điểm đáng chú ý:

- **Flow** thể hiện stream dữ liệu quan sát; không dùng suspend cho một hàm trả Flow theo mẫu này.
- **suspend** cho thao tác đọc/ghi đơn lẻ cho phép caller sử dụng coroutine.
- **@Query** được Room compiler kiểm tra với schema/mapping ở thời gian build.
- **updateNotesIfCurrent trả Int** là số hàng được cập nhật: **1 thành công**, **0 không tìm thấy hoặc conflict**. Nếu sản phẩm cần phân biệt Missing/Conflict, đọc trạng thái theo chính sách sau khi kết quả 0; không ghi đè vội.
- Tham số :notes được bind, không nối raw input để tạo chuỗi SQL.

### 10.2. DAO cho outbox

~~~kotlin
import androidx.room3.Dao
import androidx.room3.Insert
import androidx.room3.OnConflictStrategy
import androidx.room3.Query

@Dao
interface OutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(operation: OutboxOperationEntity)

    @Query(
        "SELECT * FROM outbox_operations " +
        "WHERE status = 'PENDING' AND next_attempt_at_ms <= :nowMs " +
        "ORDER BY next_attempt_at_ms ASC, operation_id ASC LIMIT :limit"
    )
    suspend fun dueOperations(
        nowMs: Long,
        limit: Int
    ): List<OutboxOperationEntity>

    @Query(
        "UPDATE outbox_operations " +
        "SET status = 'IN_FLIGHT', attempt_count = attempt_count + 1 " +
        "WHERE operation_id = :operationId AND status = 'PENDING'"
    )
    suspend fun claimIfPending(operationId: String): Int
}
~~~

**dueOperations() đọc danh sách nhưng không tự claim.** Nếu hai worker cùng đọc, cả hai có thể thấy cùng row; lệnh **claimIfPending** với điều kiện status và transaction/lease policy mới giúp chỉ một bên sở hữu. Trong production cần xử lý **IN_FLIGHT bị kẹt do process death**, lease timeout và retry; code này mới là một phần cơ chế.

### 10.3. Tránh REPLACE khi còn version hoặc foreign key

**OnConflictStrategy.REPLACE** có thể gây hiệu ứng khác update-in-place (với SQLite, conflict REPLACE có thể xóa row cũ rồi insert row mới và kéo theo foreign-key behavior). Đối với draft đã có revision, dùng **conditional UPDATE**, còn đối với operation ID, dùng **ABORT hoặc explicit idempotency logic**.

### 10.4. DTO projection cho màn hình danh sách

~~~kotlin
data class DraftListItem(
    val id: String,
    val notes: String,
    val revision: Long
)

@Dao
interface DraftListDao {
    @Query(
        "SELECT id, notes, revision " +
        "FROM inspection_drafts WHERE tenant_id = :tenantId " +
        "ORDER BY updated_at_epoch_ms DESC, id DESC"
    )
    fun observeItems(tenantId: String): Flow<List<DraftListItem>>
}
~~~

Ở đoạn riêng này, Flow cần import **kotlinx.coroutines.flow.Flow** và @Dao/@Query cần import **androidx.room3** tương ứng. Đây là mẫu projection, không cần thêm một bảng DraftListItem; Room ánh xạ những cột được chọn vào DTO nếu tên/kiểu phù hợp.

### 10.5. DAO @Transaction và quan hệ

Khi cần đọc một phiếu và toàn bộ ảnh thành một snapshot nhất quán, có thể dùng một data class với **@Embedded/@Relation**, một DAO method được đánh dấu **@Transaction** theo Room API hỗ trợ; hoặc tự query trong **withReadTransaction**.

Không trộn tùy ý ba truy vấn ở những thời điểm khác nhau rồi coi một result là snapshot nguyên tử. Ngoài ra, **@Relation có thể tải nhiều row**, nên cân nhắc projection/count/paging khi dùng cho danh sách dài.

## 11. Database class và ownership

~~~kotlin
import androidx.room3.Database
import androidx.room3.RoomDatabase

@Database(
    entities = [
        InspectionDraftEntity::class,
        DraftAttachmentEntity::class,
        OutboxOperationEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class InspectionDatabase : RoomDatabase() {
    abstract fun draftDao(): InspectionDraftDao
    abstract fun outboxDao(): OutboxDao
}
~~~

**version=1** là schema của phần ví dụ hiện tại. Khi thay đổi shape của Entity, phải tăng schema version và cung cấp migration phù hợp cho những bản đã phát hành. Những @Dao khác như DraftListDao hoặc AttachmentDao có thể được khai báo thêm theo nhu cầu; code ví dụ giữ bộ tối thiểu cho bài.

### 11.1. Khi nào tạo database?

Nên tạo qua dependency injection hoặc một provider scope phù hợp:

~~~text
Application lifetime
  -> Database instance
      -> DAO
          -> Repository
              -> ViewModel
                  -> Compose UI
~~~

Không dùng **một database instance per screen/recomposition**. Nếu cần dùng nhiều database độc lập cho nhiều user/tenant, phải thiết kế cách cấp đúng instance, chuyển account và cleanup.

### 11.2. Database không thuộc vòng đời Activity

Activity/Fragment/Composable có thể bị hủy và tạo lại. Repository và database không nên phụ thuộc trực tiếp một View cụ thể. Thao tác **đã commit** vẫn phải đọc lại được sau khi ViewModel biến mất.

Khi người dùng logout, database có thể còn dữ liệu cần giữ theo policy; không gọi close/delete toàn DB tùy tiện khi còn worker/outbox hoặc dữ liệu của tenant khác.

## 12. Repository: ghi phiếu và outbox cùng một transaction

Đây là ví dụ quan trọng nhất của bài: **khi người dùng lưu notes, hệ thống vừa cập nhật revision của phiếu, vừa tạo một outbox operation có định danh ổn định**. Hai thay đổi này phải thuộc một commit.

### 12.1. Kết quả repository có kiểu rõ

~~~kotlin
sealed interface SaveNotesResult {
    data class Saved(
        val newRevision: Long,
        val operationId: String
    ) : SaveNotesResult

    data object Conflict : SaveNotesResult
}
~~~

Mẫu dùng **data object** (cần Kotlin language version hỗ trợ); dự án cũ có thể thay bằng **object**. Đây là kết quả **local database**, không có nghĩa backend đã nhận yêu cầu.

### 12.2. Ghi trong Room 3 với withWriteTransaction

~~~kotlin
import androidx.room3.withWriteTransaction

class InspectionRepository(
    private val database: InspectionDatabase
) {
    fun observeDrafts(
        tenantId: String
    ) = database.draftDao().observeByTenant(tenantId)

    suspend fun saveNotes(
        draftId: String,
        tenantId: String,
        expectedRevision: Long,
        newNotes: String,
        operationId: String,
        nowMs: Long
    ): SaveNotesResult {
        require(draftId.isNotBlank())
        require(tenantId.isNotBlank())
        require(operationId.isNotBlank())
        require(expectedRevision >= 0L)

        return database.withWriteTransaction {
            val updated = database.draftDao()
                .updateNotesIfCurrent(
                    id = draftId,
                    tenantId = tenantId,
                    expectedRevision = expectedRevision,
                    notes = newNotes,
                    nowMs = nowMs
                )

            if (updated != 1) {
                return@withWriteTransaction SaveNotesResult.Conflict
            }

            val newRow = checkNotNull(
                database.draftDao().read(draftId, tenantId)
            )

            database.outboxDao().insert(
                OutboxOperationEntity(
                    operationId = operationId,
                    draftId = draftId,
                    tenantId = tenantId,
                    payloadRevision = newRow.revision,
                    notesSnapshot = newRow.notes,
                    status = "PENDING",
                    nextAttemptAtMs = nowMs,
                    attemptCount = 0
                )
            )

            SaveNotesResult.Saved(
                newRevision = newRow.revision,
                operationId = operationId
            )
        }
    }
}
~~~

Giải thích:

1. **expectedRevision** đến từ snapshot đã đọc; đây là **optimistic concurrency control**, không phải số lần người dùng gõ.
2. UPDATE có điều kiện theo ID, tenant và version. **0 row** trả Conflict; transaction không tạo outbox giả.
3. Sau UPDATE, đọc **row mới bên trong transaction** để gắn đúng revision và notes snapshot với operation ID.
4. INSERT outbox dùng **ABORT**: nếu operation ID bị trùng hoặc DB lỗi, ngoại lệ khiến transaction không được commit theo contract và **UPDATE notes cũng bị rollback**. Không bắt ngoại lệ rồi trả Saved bên trong transaction.
5. **Saved** chỉ nói repository đã trả receipt sau bước DB; worker đồng bộ mạng riêng.
6. Thời điểm **nowMs** được truyền từ owner có nghĩa rõ và dùng thống nhất cho bản ghi; phải kiểm tra nguồn thời gian/timezone theo nghiệp vụ.

**Giới hạn ví dụ:** Chưa có schema validation nâng cao, lệnh tạo phiếu, xóa, ảnh, lỗi đầy ổ đĩa, retry policy, lease hay server sync. Production cần thiết kế thêm các dòng outbox theo loại operation, xử lý xung đột và error classification. Không đưa network call vào withWriteTransaction.

### 12.3. Tại sao không chỉ gọi hai DAO liên tiếp?

Không an toàn:

~~~kotlin
// Thiếu transaction toàn cục.
draftDao.updateNotesIfCurrent(...)
outboxDao.insert(operation)
~~~

Nếu process dừng hoặc INSERT ném lỗi giữa chừng, thao tác ghi phiếu có thể đã commit riêng. **@Transaction/withWriteTransaction** tạo ranh giới nghiệp vụ cần thiết; không phải việc mỗi DAO method tự được Room thực thi an toàn là đủ cho **hai DAO calls có quan hệ**.

### 12.4. Xử lý xung đột có trách nhiệm

Khi repository trả **Conflict**:

- Đọc lại bản ghi theo **tenantId**.
- Xem bản sửa nào đã xảy ra.
- Giữ raw input chưa lưu của người dùng, không tự ghi đè.
- Tùy loại trường, cho so sánh/merge có kiểm soát hoặc yêu cầu người dùng quyết định.
- Không tạo operation ID mới rồi ghi đè vô điều kiện để làm lỗi biến mất.

### 12.5. Không đánh dấu revision mới là Synced theo ack cũ

Một worker gửi **revision 7**, trong lúc đó UI đã lưu **revision 8**:

~~~text
T0: worker gửi operation X (revision 7)
T1: user sửa notes, local revision thành 8
T2: backend ack operation X (revision 7)
~~~

Worker có thể đánh dấu **X completed**, nhưng không được đặt cả phiếu đang ở revision 8 thành Synced. DAO cập nhật có điều kiện:

~~~sql
UPDATE inspection_drafts
SET sync_status = 'SYNCED'
WHERE id = :draftId
  AND tenant_id = :tenantId
  AND revision = :ackedRevision;
~~~

**Ack chỉ áp vào version được backend xác nhận.** Cần transaction gắn ack/outbox status và logic server version theo hợp đồng.

## 13. Flow, ViewModel và Jetpack Compose

### 13.1. Room Flow hoạt động như thế nào?

Một DAO method trả **Flow<List<InspectionDraftEntity>>** cho phép tầng repository/ViewModel quan sát truy vấn. Khi những bảng liên quan bị invalidate, Room có thể **chạy lại truy vấn** rồi phát giá trị theo cơ chế Flow.

Không hiểu Flow là:

- Một bản sao toàn bộ DB luôn ở trong RAM.
- Một hàng đợi event sẽ phát mọi thay đổi nội bộ từng dòng chính xác một lần.
- Cơ chế sync server hoặc transaction bền vững.
- Phương tiện giữ dữ liệu khi app process bị kill.

Flow là **quan sát dữ liệu cục bộ**, còn database là nguồn sự thật lâu dài.

### 13.2. ViewModel chuyển Flow thành StateFlow

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

class DraftListViewModel(
    repository: InspectionRepository,
    tenantId: String
) : ViewModel() {
    val drafts: StateFlow<List<InspectionDraftEntity>> =
        repository.observeDrafts(tenantId)
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = emptyList()
            )
}
~~~

**initialValue=emptyList()** ở đây chỉ là giá trị khởi đầu của StateFlow, **không tự chứng minh database không có phiếu**. Với UI quan trọng, nên có loading/error/data state riêng, thay vì coi danh sách rỗng là “tải xong không có dữ liệu”.

### 13.3. Compose collect theo lifecycle

~~~kotlin
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun DraftListScreen(viewModel: DraftListViewModel) {
    val drafts by viewModel.drafts.collectAsStateWithLifecycle()

    LazyColumn {
        items(drafts, key = { it.id }) { draft ->
            Text(text = draft.notes)
        }
    }
}
~~~

**collectAsStateWithLifecycle** cần Android lifecycle-compose dependency tương ứng và được sử dụng theo lifecycle của UI; tên API khác với collectAsState thuần. Đoạn code minh họa kết nối data layer → ViewModel → UI, chưa chứa empty/error/loading state hay event mở phiếu.

### 13.4. Không ghi DB từ body Compose

Sai:

~~~kotlin
@Composable
fun BadEditor(notes: String, repo: InspectionRepository) {
    // Không làm network/DB write ở top-level composable body.
    // Recomposition có thể lặp lại code này.
}
~~~

Viết dữ liệu qua **event** có nguồn gốc rõ như onSaveClicked, ViewModel use case hoặc autosave có debounce và revision check. Recomposition là cơ chế vẽ lại UI, không phải một transaction event.

### 13.5. Autosave khi người dùng còn gõ

~~~text
Raw text (UI)
   -> editGeneration tăng khi gõ
   -> debounce/explicit Save event
   -> snapshot notes + expected DB revision
   -> repository transaction
   -> SavedReceipt(newRevision, savedGeneration)
   -> nếu có editGeneration mới hơn, UI vẫn Dirty
~~~

Không mark Saved cho generation 9 chỉ vì repository trả receipt của generation 8. Nếu app vào background lúc autosave chưa commit, cần chính sách lưu nháp rõ; **SavedStateHandle** có thể giúp khôi phục raw input nhỏ theo vòng đời nhưng không thay SQLite cho dữ liệu đã hứa lưu.

### 13.6. Invalidation và nhiều process

Một Flow được tạo trong process không tự được bảo đảm biết mọi thay đổi do **process khác/extension** ghi nếu không có cơ chế invalidation và coordination phù hợp. Kiểm tra rõ khả năng hỗ trợ **multi-instance invalidation** theo Room major version và kiến trúc cụ thể, thay vì mặc định một SQLite file chung là mọi UI tự cập nhật ngay.

## 14. Quan hệ một-nhiều và @Transaction

### 14.1. Embedded, Relation và composite snapshot

Room hỗ trợ đọc quan hệ bằng **@Embedded** và **@Relation** trong những model projection. Ví dụ ý tưởng:

~~~kotlin
import androidx.room3.Embedded
import androidx.room3.Relation

data class DraftWithAttachments(
    @Embedded
    val draft: InspectionDraftEntity,

    @Relation(
        parentColumn = "id",
        entityColumn = "draft_id"
    )
    val attachments: List<DraftAttachmentEntity>
)
~~~

Dao query trả loại này thường cần **@Transaction** cho những lời gọi đọc nhiều bảng nhằm tránh thấy dữ liệu ở các thời điểm khác nhau. Tham khảo cách kết hợp:

~~~kotlin
import androidx.room3.Dao
import androidx.room3.Query
import androidx.room3.Transaction

@Dao
interface DraftWithAttachmentsDao {
    @Transaction
    @Query(
        "SELECT * FROM inspection_drafts " +
        "WHERE id = :id AND tenant_id = :tenantId LIMIT 1"
    )
    suspend fun readWithAttachments(
        id: String,
        tenantId: String
    ): DraftWithAttachments?
}
~~~

Đây là **DAO riêng** để minh họa, chưa cần khai báo trong InspectionDatabase tối giản nếu chưa sử dụng. Để thực thi, cần thêm abstract fun tương ứng trong database class. Không áp @Relation cho mọi danh sách hàng nghìn phiếu, vì có thể kéo theo quá nhiều metadata ảnh không cần render.

### 14.2. Database foreign key không thay file checks

Foreign key có thể bảo đảm metadata ảnh trỏ tới một draft tồn tại, nhưng không xác minh **relativePath** còn trỏ tới một tệp ảnh hợp lệ hoặc checksum đúng. Đó là công việc của repository/file coordinator.

### 14.3. JOIN vs relation query

| Tiêu chí | SQL JOIN | @Relation + @Transaction |
| --- | --- | --- |
| Đọc vài cột cho list | Thường hiệu quả với projection | Có thể nặng nếu kéo cả quan hệ |
| Đọc một draft cùng mọi ảnh | Cần nhóm các row hoặc mapping | Dễ diễn đạt snapshot typed |
| Tổng hợp số ảnh | COUNT/GROUP BY | Không nhất thiết cần tải mọi ảnh |
| Ngữ nghĩa transaction | Có thể nằm trong một statement hoặc transaction | @Transaction cho nhiều statement |

Đừng tối ưu theo hình thức “càng ít DAO methods càng tốt”; hãy đo theo truy vấn, số dòng, dung lượng và tần suất.

## 15. Type converters và các kiểu không có cột SQLite trực tiếp

### 15.1. Room 3 dùng ColumnTypeConverter

Room 3 đổi tên converter so với Room 2.x. Ví dụ biểu diễn **BigDecimal** thành TEXT chuẩn:

~~~kotlin
import androidx.room3.ColumnTypeConverter
import androidx.room3.ColumnTypeConverters
import androidx.room3.Entity
import androidx.room3.PrimaryKey
import java.math.BigDecimal

class DecimalColumnConverters {
    @ColumnTypeConverter
    fun decimalToText(value: BigDecimal?): String? =
        value?.toPlainString()

    @ColumnTypeConverter
    fun textToDecimal(value: String?): BigDecimal? =
        value?.let { BigDecimal(it) }
}

@ColumnTypeConverters(DecimalColumnConverters::class)
@Entity(tableName = "invoice_prices")
data class InvoicePriceEntity(
    @PrimaryKey
    val id: String,
    val amount: BigDecimal,
    val currencyCode: String
)
~~~

**Đây là ví dụ một Entity mở rộng riêng**, chưa có trong danh sách entities của InspectionDatabase tối giản. Khi thực sự dùng, phải khai báo InvoicePriceEntity trong @Database và nâng schema version/migration theo vòng đời dự án. Trong production, đăng ký converter ở **@Database, @Entity, @Dao hoặc field** theo khả năng của Room 3 và kiểu cần ánh xạ, sau đó xác minh generated schema.

Khi mapping BigDecimal thành TEXT, mọi so sánh/sắp xếp SQL trên cột đó vẫn theo **ngữ nghĩa TEXT**, không tự chuyển thành số thập phân. Có thể cần lưu **minor units INTEGER** hoặc một cấu trúc decimal có scale chuẩn nếu nghiệp vụ cần ORDER BY/range.

### 15.2. Date/time conversion

Nếu một instant được lưu thành **Long epoch milliseconds**:

~~~kotlin
import java.time.Instant

fun encodeInstant(value: Instant): Long =
    value.toEpochMilli()

fun decodeInstant(value: Long): Instant =
    Instant.ofEpochMilli(value)
~~~

Trong domain, giữ **Instant**; trong Entity ví dụ, giữ **updatedAtEpochMs: Long**. Không biến **LocalDate** thành Instant ở UTC midnight nếu dữ liệu chỉ có ý nghĩa ngày lịch. Khi dùng java.time trên những thiết bị Android cũ, xác minh cấu hình desugaring/SDK theo dự án.

### 15.3. Không serialize toàn bộ domain model thành một TEXT nếu cần SQL

Type converter có thể biến một object thành JSON TEXT, nhưng nếu app cần tìm kiếm theo thành phần của object, tạo index hoặc bảo đảm foreign key, việc đóng gói tất cả vào JSON làm bài toán khó hơn. Cân nhắc các cột/bảng quan hệ riêng cho những trường cần truy vấn.

### 15.4. Enum và trạng thái không hợp lệ

Lưu sync status dưới dạng TEXT như **PENDING, SYNCED, CONFLICT** có thể dễ đọc, nhưng domain/DAO cần quy tắc cho giá trị unknown sau migration hoặc từ một phiên bản app mới. Đừng crash toàn bộ danh sách chỉ vì một enum chưa được phiên bản cũ nhận biết; thiết kế converter với error/fallback an toàn theo nghiệp vụ.

## 16. Migration khi nâng cấp ứng dụng

Ứng dụng được phát hành lâu dài; database đã có dữ liệu thật, bao gồm phiếu chưa gửi, ảnh và outbox. Khi thêm cột, đổi bảng hoặc sửa index, **không thể xóa toàn bộ DB rồi tạo lại** chỉ vì thay một Entity.

### 16.1. Schema version và library version là hai số khác

~~~text
Room library:    3.0.3
Schema version:  1 -> 2 -> 3 ...
App version:     1.15.0 -> 1.16.0 ...
~~~

Một ứng dụng có thể nâng Room library mà không đổi schema; ngược lại, thêm cột có thể yêu cầu schema migration dù vẫn giữ nguyên Room dependency version.

### 16.2. Ví dụ: thêm mức độ ưu tiên cho phiếu

Giả sử schema version 1 chưa có cột **priority**. Phiên bản mới cần priority số nguyên, với mặc định **0** cho bản ghi cũ.

Ở Room Entity phiên bản 2, bổ sung:

~~~kotlin
@ColumnInfo(name = "priority", defaultValue = "0")
val priority: Int = 0
~~~

Đoạn này là **field bổ sung vào InspectionDraftEntity** ở phần 9, không phải file Kotlin độc lập. Database sau khi sửa Entity cần tăng **version = 2**.

### 16.3. Manual migration trong Room 3

~~~kotlin
import androidx.room3.migration.Migration
import androidx.sqlite.SQLiteConnection
import androidx.sqlite.async.executeSQL

val MIGRATION_1_2 = object : Migration(1, 2) {
    override suspend fun migrate(connection: SQLiteConnection) {
        connection.executeSQL(
            "ALTER TABLE inspection_drafts " +
            "ADD COLUMN priority INTEGER NOT NULL DEFAULT 0"
        )
    }
}
~~~

Đăng ký lúc xây database:

~~~kotlin
Room.databaseBuilder<InspectionDatabase>(
    context.applicationContext,
    "inspection.db"
)
    .setDriver(BundledSQLiteDriver())
    .addMigrations(MIGRATION_1_2)
    .build()
~~~

**Các snippet phải được ghép vào project có đúng imports/DI và Entity mới**. Nếu Room 3 build yêu cầu cấu trúc migration/callback theo phiên bản cụ thể, hãy kiểm tra dependency đúng; đừng lấy code migrate của Room 2.x có tham số SupportSQLiteDatabase để dùng nguyên trong Room 3.

### 16.4. Vì sao default quan trọng?

SQLite đã có row cũ mà cột mới **NOT NULL**. Nếu thêm cột mà không có giá trị mặc định hợp lệ, migration có thể thất bại. Trong ví dụ:

~~~text
Trước migration:  EQ-204, revision=7
Sau migration:    EQ-204, revision=7, priority=0
~~~

**Không được reset revision hoặc xóa outbox** khi thêm priority. Migration chỉ mở rộng schema và phải giữ tất cả giá trị cũ đã cam kết.

### 16.5. AutoMigration

Room có khả năng tạo một số migration tự động khi thay đổi schema đủ rõ, ví dụ bổ sung cột có default. Dạng khai báo (lựa chọn **thay thế** manual migration cho cùng bước):

~~~kotlin
@Database(
    entities = [
        InspectionDraftEntity::class,
        DraftAttachmentEntity::class,
        OutboxOperationEntity::class
    ],
    version = 2,
    exportSchema = true,
    autoMigrations = [
        AutoMigration(from = 1, to = 2)
    ]
)
abstract class InspectionDatabase : RoomDatabase() {
    abstract fun draftDao(): InspectionDraftDao
    abstract fun outboxDao(): OutboxDao
}
~~~

**AutoMigration chỉ hoạt động khi compiler có đủ exported schemas** và có thể cần AutoMigrationSpec nếu đổi tên/xóa bảng/cột không thể suy diễn an toàn. Với một migration 1 → 2, **chọn và kiểm thử một chiến lược cụ thể**, đừng vô tình chạy cả manual và auto bằng cách ghép các ví dụ mà không hiểu ưu tiên.

### 16.6. Export schema là một phần kiểm soát phiên bản

Room Gradle Plugin có thể export schema vào thư mục được cấu hình. Nên:

- Commit file schema JSON của các version phát hành.
- Kiểm tra migration path từ **mọi version đang có người dùng** tới version hiện tại.
- Không chỉnh sửa schema JSON lịch sử chỉ để test pass.
- Phân biệt schema của debug/release/flavor nếu có khác biệt có chủ đích.
- Review migration cùng thay đổi Entity/DAO.

### 16.7. Tránh destructive migration cho dữ liệu quan trọng

Phương thức **fallbackToDestructiveMigration** có thể tái tạo database khi thiếu migration path và **xóa dữ liệu cục bộ trong các bảng liên quan**. Với app có bản nháp, outbox hay dữ liệu nghiệp vụ chưa đồng bộ, đây có thể là **mất dữ liệu không phục hồi được**.

Chỉ cân nhắc destructive migration với dữ liệu **cache hoàn toàn có thể tải lại**, trong kiến trúc có phân vùng rõ và chủ sở hữu dữ liệu xác nhận rủi ro. Không thêm tùy tiện phương thức này để “fix crash” khi nâng version.

### 16.8. Migration phức tạp: chia hoặc đổi khóa

Ví dụ muốn tách một bảng lớn thành Draft và Attachment:

1. Tạo bảng đích với đúng constraints/index.
2. Copy/transform dữ liệu bằng SQL có kiểm tra.
3. Kiểm tra foreign keys và lượng row.
4. Chỉ xóa/đổi bảng cũ khi dữ liệu mới đã hợp lệ.
5. Tạo index/trigger/constraint cần thiết.
6. Chạy migration test từ schema lịch sử và dữ liệu thật đã được ẩn danh.

Không chỉ rename một Kotlin class rồi giả định Room biết nên đổi tên table SQLite thế nào. Những biến đổi bất định cần **migration spec/manual migration** có kiểm thử.

## 17. Bảo vệ tệp ảnh và tính nhất quán giữa DB và filesystem

Database có transaction; filesystem lại có các thao tác và độ bền khác. **Một transaction Room không làm việc ghi ảnh + ghi metadata thành một giao dịch nguyên tử xuyên hai hệ thống**.

### 17.1. Không đặt ảnh lớn trực tiếp trong bảng danh sách

Trong nhiều trường hợp, giữ:

~~~text
Attachment ID:   IMG-91
Draft ID:        EQ-204
Relative path:   attachments/IMG-91.jpg
Checksum SHA256: ...
Status:          LOCAL_SAVED / PENDING_UPLOAD
~~~

Tệp nằm trong vùng do app sở hữu hoặc URI có quyền truy cập thích hợp, còn database chỉ chứa metadata để tìm kiếm/truy cập.

**Không tự nối arbitrary user input thành đường dẫn filesystem** mà không normalize/validate. Đường dẫn tương đối cần nằm dưới thư mục ứng dụng cho phép, tránh path traversal hay trỏ sang vùng dữ liệu của tài khoản khác.

### 17.2. Quy trình lưu ảnh có thể phục hồi

~~~mermaid
flowchart TD
    PICK["Người dùng chọn/chụp ảnh"] --> TMP["Ghi tệp tạm dưới vùng có quyền"]
    TMP --> VERIFY{"Ghi thành công, checksum hợp lệ?"}
    VERIFY -->|Không| ERROR["Báo lỗi; không commit metadata hỏng"]
    VERIFY -->|Có| FINAL["Chuyển tệp sang vị trí đã quản lý"]
    FINAL --> TX["Room transaction: metadata + revision + outbox"]
    TX --> COMMIT{"DB commit?"}
    COMMIT -->|Có| SAVED["LocalSaved + PendingUpload"]
    COMMIT -->|Không| CLEAN["Rollback DB, cleanup hoặc đánh dấu tệp mồ côi"]
    SAVED --> REC["Khi mở lại: đối soát metadata với file"]
    CLEAN --> REC
~~~

Đây là **chiến lược minh họa**, không phải cam kết rename file luôn atomic trên mọi storage provider. Nếu ảnh đến từ **Storage Access Framework/Photo Picker**, lifetime quyền truy cập URI có quy tắc riêng; có thể cần **copy vào vùng app được quản lý** thay vì lưu một URI tạm rồi cho rằng nó luôn mở được.

### 17.3. Crash giữa các bước

| Điểm process bị kill | Khả năng còn lại | Recovery |
| --- | --- | --- |
| Chưa ghi xong tệp tạm | File tạm dở | Cleanup các tệp tạm quá hạn |
| File đã được chuyển vị trí, DB chưa commit | Tệp mồ côi | Đối soát và xóa khi chắc không còn tham chiếu |
| DB đã commit, server chưa nhận ảnh | LocalSaved/PendingUpload | Outbox lưu ID, tiếp tục khi có cơ hội |
| Server nhận file nhưng mất response | Unknown remote outcome | Đối soát bằng upload ID/idempotency |
| Người dùng xóa draft khi ảnh đang upload | File/row liên quan còn hoạt động | Tombstone/cancel/retention policy, không xóa bừa |

Không báo **LocalSaved** trước mốc file và metadata đã đạt hợp đồng lưu. Không xóa file chỉ vì một worker gặp timeout; server có thể đã nhận hoặc một UI khác còn dùng.

## 18. SQLite/Room, backup và bảo mật dữ liệu

### 18.1. Sandbox là một lớp bảo vệ, không phải mã hóa toàn diện

Database thuộc app-private storage thường không bị app khác đọc trực tiếp theo sandbox, nhưng **không đồng nghĩa nội dung đã được mã hóa bằng khóa riêng của ứng dụng** trong mọi thiết bị và mô hình rủi ro.

Nếu DB chứa thông tin khách hàng nhạy cảm, xem xét:

- Android file-based encryption và trạng thái thiết bị khóa/mở theo yêu cầu.
- **Mã hóa dữ liệu at rest** ở mức ứng dụng/driver nếu threat model cần.
- Quản lý key bằng **Android Keystore** hoặc thành phần được phép, quản lý key rotation và failure recovery.
- Giảm log/analytics, không ghi raw notes/token vào crash report.
- Kiểm soát quyền với content provider/backup/export.
- Quy trình xóa/retention sau logout hoặc thay account.

Không suy ra **Room mặc định mã hóa SQLite bằng khóa riêng**. Nếu tích hợp một encrypted driver, phải xác nhận tương thích với major Room/SQLiteDriver version, chi phí hiệu năng và quy trình di chuyển DB hiện có.

### 18.2. Credential không đặt trong bảng bản nháp

Không để access/refresh token, API key lâu dài hay code_verifier OAuth trong trường ghi chú/Outbox JSON. Credential cần lifecycle và secure store riêng; outbox có thể giữ **operation ID và tenant/account context**, sau đó Worker lấy credential hợp lệ từ session manager khi gửi.

Nếu account A đã đăng xuất nhưng outbox A còn, không dùng token account B để gửi thay. Cần **NeedsAuth/Paused**, và quyết định retention theo chính sách dữ liệu.

### 18.3. Android Auto Backup và chuyển thiết bị

Tùy manifest, backup rules, phiên bản Android, target SDK và chính sách của ứng dụng, dữ liệu trong vùng riêng có thể được sao lưu/khôi phục. Với DB có:

- Phiếu chưa đồng bộ và thông tin cá nhân.
- Tệp ảnh phụ thuộc đường dẫn riêng.
- Khóa mã hóa Keystore không nhất thiết khôi phục cùng cách trên thiết bị khác.
- Outbox có operation ID chưa ack.

phải quyết định **cho backup phần nào, loại trừ phần nào, xác thực lại ra sao và đối soát thế nào khi restore**.

Không coi việc database vẫn tồn tại sau reinstall/restore là bằng chứng session đã hợp lệ. Không tự upload toàn bộ restored outbox trước khi kiểm tra account và tenant hiện hành.

### 18.4. WAL và sao lưu DB đang mở

Nếu sử dụng WAL, database có thể liên quan các file **-wal** và **-shm**. Copy đúng một file .db khi đang ghi có thể tạo bản sao thiếu transaction mới. Dùng API sao lưu phù hợp hoặc quiesce/checkpoint/close theo quy trình đã kiểm thử. Thử cả trường hợp app bị kill khi backup/restore đang diễn ra.

### 18.5. Xóa dữ liệu là nghiệp vụ

Xóa draft có thể liên quan:

1. Xóa/ẩn row trong DB.
2. Xử lý attachment metadata và file.
3. Hủy/đối soát outbox đang chờ.
4. Gửi **delete/tombstone** tới backend.
5. Thực hiện retention hoặc xóa an toàn theo chính sách.

**DELETE FROM inspection_drafts** không tự hoàn thành tất cả các bước đó. Nếu backend cần biết phiếu đã xóa, xóa row cục bộ ngay có thể làm mất thông tin dùng để đồng bộ.

## 19. Hiệu năng SQLite và Room trên thiết bị di động

### 19.1. Dùng EXPLAIN QUERY PLAN

~~~sql
EXPLAIN QUERY PLAN
SELECT id, notes, revision
FROM inspection_drafts
WHERE tenant_id = :tenantId
ORDER BY updated_at_epoch_ms DESC, id DESC
LIMIT 20;
~~~

Kế hoạch truy vấn giúp nhận biết có dùng index phù hợp hay không; để đo đầy đủ, cần xem **dữ liệu thực, lượng hàng, thiết bị, cold/warm cache và journal mode**. Không khẳng định một index làm mọi query nhanh hơn.

### 19.2. Chọn index theo WHERE + ORDER BY

Ví dụ danh sách phiếu theo tenant, mới nhất trước, có thể hưởng lợi từ index bắt đầu bằng **tenant_id**, tiếp theo là các cột phục vụ sort. Nhưng:

- Index càng nhiều, **INSERT/UPDATE/DELETE** càng tốn chi phí.
- Index trên cột có ít giá trị phân biệt có thể ít lợi ích hơn tưởng tượng.
- Truy vấn chứa OR, LIKE với wildcard đầu, hàm trên cột hoặc nhiều kiểu sort có thể làm thay đổi plan.
- Index phải được duy trì trong migration.

### 19.3. Không tải mọi phiếu cùng ảnh để render LazyColumn

Nếu 50.000 phiếu và hàng trăm nghìn ảnh:

- Dùng projection chỉ chọn cột cần cho list item.
- Phân trang có sort key ổn định, hoặc tích hợp Paging đúng API của Room version.
- Decode ảnh thumbnail có kiểm soát ở layer ảnh, không đọc blob ảnh lớn mỗi lần Flow phát.
- Hạn chế số truy vấn phát sinh khi user cuộn.
- Dùng cache ở mức phù hợp, nhưng DB vẫn giữ nguồn sự thật.

**Room 3 khác Room 2 ở tích hợp PagingSource**: Room 3 có **DAO return type converter** cho Paging. Không copy @Dao trả PagingSource của Room 2 rồi cho rằng tự hoạt động trong Room 3 nếu chưa đăng ký converter và dependency theo tài liệu.

### 19.4. Batch write và transaction ngắn

Nếu import hàng nghìn phiếu, có thể batch insert/update trong các transaction hợp lý. Nhưng không giữ một transaction cực dài và xử lý parse/network/UI trong đó. Đo **latency, memory, WAL growth, contention**, không chỉ số dòng/giây.

### 19.5. Main thread không phải nơi thực hiện blocking DB

Room 3 ưu tiên coroutine/suspending APIs để truy cập DB. ViewModel có thể gọi suspend repository, không làm blocking I/O trong Composable. **allowMainThreadQueries** là lựa chọn có nguy cơ gây lag/ANR trên ứng dụng thật; đừng bật chỉ để cho demo hoạt động.

### 19.6. Flow phát lại không phải lỗi để “fix” bằng database writes

Một thay đổi trên bảng có thể làm invalidation khiến Flow query được thực thi lại. Không chạy side effect ghi dữ liệu mỗi lần Flow phát hoặc Composable recompose. Event như **SaveClicked** phải có owner riêng, tránh vòng lặp:

~~~text
DB write -> Flow emission -> UI render -> DB write -> ...
~~~

Khi cần giảm số lần render, cân nhắc projection nhỏ, distinctUntilChanged theo dữ liệu ổn định, state holder thích hợp và tối ưu query dựa trên profile thật.

## 20. Kiểm thử Room/SQLite và dữ liệu cục bộ

### 20.1. Các tầng kiểm thử

| Tầng | Mục tiêu | Công cụ có thể dùng |
| --- | --- | --- |
| **SQL/schema test** | Constraint, index, query, version | SQLite test DB, PRAGMA integrity/foreign key checks |
| **DAO integration test** | Query mapping, suspend/Flow, insert/update | Room trên DB test, coroutine test |
| **Repository transaction test** | Atomicity, conflict, outbox | Real DB test và fake clock/operation ID |
| **Migration test** | Giữ dữ liệu khi nâng cấp schema | Exported Room schemas + Room migration testing |
| **UI test** | Saved/Dirty/Synced, lifecycle | Compose UI test + ViewModel test |
| **Device/lifecycle test** | Process death, backup, khóa máy, quyền storage | Emulator và thiết bị thật |
| **End-to-end sync test** | Ack, retry, idempotency, hai thiết bị | Fake backend/staging có contract |

**Unit test mapper không đủ để chứng minh transaction đúng**. Với transaction, foreign key và migration, nên dùng một **SQLite database thật trong môi trường test** được cấu hình tương ứng phiên bản driver. Không dùng fake repository để tuyên bố đã kiểm chứng rollback của Room.

### 20.2. MigrationTestHelper và exported schema

Room cung cấp thư viện kiểm thử migration. Với **Room 3**, xem artifact **androidx.room3:room3-testing** và cách đăng ký schema export theo plugin. Quy trình cần kiểm chứng:

1. Tạo database tại schema **version 1** với data giả như EQ-204, outbox operation X.
2. Đóng kết nối theo test helper.
3. Mở database bằng code/schema **version 2** và migration 1 → 2.
4. Đọc lại EQ-204, revision, notes và X.
5. Xác nhận cột priority mới bằng 0.
6. Kiểm tra schema validation, constraints/index và query thực thi thành công.
7. Thử cả trường hợp dữ liệu Unicode, NULL hợp lệ, nhiều attachments và outbox IN_FLIGHT.

Test cần chạy trên đường nâng cấp **mà người dùng thực có thể đi qua**, ví dụ 1 → 4, 2 → 4, 3 → 4, không chỉ 3 → 4. Không xóa schema JSON cũ để làm test bỏ qua đường migration lỗi.

### 20.3. Kiểm thử transaction rollback

Một bài test quan trọng:

~~~text
Given:
  Draft EQ-204 ở revision 7, notes="A"
  Outbox đã có operationId X

When:
  saveNotes(expectedRevision=7, notes="AB", operationId=X)
  INSERT outbox trùng khóa chính -> thất bại

Expect:
  Transaction rollback
  Draft EQ-204 vẫn revision 7, notes="A"
  Outbox X cũ không bị ghi đè
  UI không nhận Saved receipt cho AB
~~~

Nếu code bắt ngoại lệ INSERT ngay trong transaction rồi vẫn trả Saved, test này phải phát hiện. Không test chỉ bằng việc xác minh exception được ném mà bỏ qua **dữ liệu DB sau lỗi**.

### 20.4. Kiểm thử concurrent revision

~~~text
Given:
  Revision 7 trong DB
  Screen A và B cùng có snapshot revision 7

When:
  A persist(notes="A1", expected=7) -> success, revision 8
  B persist(notes="B1", expected=7) -> conflict

Expect:
  DB chỉ có một cập nhật từ revision 7
  Notes không bị ghi đè âm thầm
  Không có operation outbox giả của B
~~~

Không cố dùng sleep ngẫu nhiên để tạo race. Khi cần tái hiện thứ tự, dùng coroutine barrier/test coordinator và **real DB transaction**.

### 20.5. Kiểm thử Flow và lifecycle

~~~text
Given:
  Flow quan sát phiếu ORG-A

When:
  Insert EQ-204 thuộc ORG-A -> UI nhận danh sách mới
  Insert EQ-401 thuộc ORG-B -> ORG-A không hiện phiếu B
  Update EQ-204 notes -> UI nhận snapshot mới

Expect:
  Đúng dữ liệu với tenant scope
  Không có DB write từ recomposition
~~~

Để test chính xác, biết rằng Flow có thể **conflate** hoặc emit snapshots theo invalidation. Không viết assertion giả định mỗi thay đổi nội bộ sẽ tạo **đúng một emission** trong mọi scheduling, trừ khi API contract bảo đảm.

### 20.6. Kiểm thử crash/recovery có chủ đích

Một test device đáng giá:

1. Người dùng lưu revision 8 và UI báo **LocalSaved**.
2. Giả lập process bị kill sau commit, không dùng “Đóng Activity sạch sẽ” thay thế.
3. Khởi động lại app ở trạng thái offline.
4. Mở phiếu EQ-204, kiểm tra revision 8 và notes.
5. Outbox vẫn còn operation cần gửi.
6. Khi mạng trở lại, worker xử lý có operation ID cũ, không tạo mới.

Nếu app chỉ dựa vào SavedStateHandle hoặc singleton RAM, bước khôi phục sau kill có thể làm lộ lỗi.

### 20.7. Ma trận 42 ca kiểm thử

| Mã | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| DB-01 | Tạo DB mới với schema version 1 | Bảng/index/foreign key được khai báo đúng |
| DB-02 | Insert draft hợp lệ | Đọc lại đầy đủ ID, tenant, revision và notes |
| DB-03 | Insert trùng primary key | ABORT hoặc conflict đúng hợp đồng, không xóa row cũ |
| DB-04 | Query tenant ORG-A | Không lẫn dữ liệu ORG-B |
| DB-05 | Query theo ID nhưng sai tenant | Không trả row |
| DB-06 | Insert attachment trỏ ID không tồn tại | Bị foreign key từ chối |
| DB-07 | Xóa draft khi attachment còn và RESTRICT | Không xóa thành công ngoài policy |
| DB-08 | Insert metadata ảnh với path không hợp lệ | Repository từ chối trước khi ghi |
| DB-09 | Lưu tiền bằng kiểu decimal/minor units | Không sai precision vì Double |
| DB-10 | Postal code có số 0 đầu | Lưu/đọc string giữ nguyên |
| DB-11 | Instant epoch milliseconds | Round-trip đúng timestamp |
| DB-12 | Date-only từ timezone khác | Không thay đổi ngày nghiệp vụ |
| DB-13 | UPDATE revision 7 còn hợp lệ | 1 row, revision tăng một |
| DB-14 | UPDATE expectedRevision cũ | 0 row, Conflict, không overwrite |
| DB-15 | Save draft + insert outbox thành công | Cả hai cùng tồn tại sau commit |
| DB-16 | Outbox insert trùng operation ID | Toàn transaction rollback |
| DB-17 | DB thiếu dung lượng/insert lỗi | UI không báo LocalSaved sai |
| DB-18 | Cancel coroutine đang ghi | Dữ liệu theo hợp đồng transaction, không partial commit |
| DB-19 | Two workers claim cùng operation X | Chỉ một claim được chấp nhận |
| DB-20 | Worker chết ở IN_FLIGHT | Lease/recovery đưa operation về trạng thái phù hợp |
| DB-21 | Retry operation X | Không tạo bản ghi nghiệp vụ trùng trên backend |
| DB-22 | Ack revision 7 khi local đã revision 8 | Không đánh dấu revision 8 là Synced |
| DB-23 | App bị kill sau local commit | Draft/outbox còn khi mở lại |
| DB-24 | App bị kill trước transaction commit | Không có nửa cập nhật phiếu/outbox |
| DB-25 | Flow thay đổi theo insert/update | UI nhận snapshot đúng, không viết DB từ render |
| DB-26 | UI list 10.000 phiếu | Projection/paging không tải ảnh lớn vô ích |
| DB-27 | Query pagination có updatedAt trùng | Không mất/lặp do thiếu tie-breaker trong snapshot ổn định |
| DB-28 | Query với input có dấu nháy | Bind parameters, không SQL injection |
| DB-29 | Migration 1 → 2 thêm priority | Dữ liệu cũ giữ nguyên, priority=0 |
| DB-30 | Migration nhiều version lịch sử | Không thiếu path và không destructive |
| DB-31 | Rename column/table | Migration spec/manual đúng, schema validation PASS |
| DB-32 | Missing migration path ở production | Không tự xóa dữ liệu quý giá |
| DB-33 | File ảnh tồn tại nhưng DB insert thất bại | Cleanup/đối soát file mồ côi |
| DB-34 | DB metadata trỏ file bị thiếu | UI báo/khôi phục phù hợp, không crash |
| DB-35 | Backup khi WAL đang hoạt động | Bản backup nhất quán theo cơ chế hỗ trợ |
| DB-36 | Restore sang thiết bị có Keystore khác | Không crash/vô tình giải mã sai; policy reauth |
| DB-37 | Logout ORG-A, login ORG-B | Không đọc hoặc upload dữ liệu A bằng token B |
| DB-38 | App offline trong 3 ngày | Draft vẫn LocalSaved, outbox Pending/NeedsAuth đúng |
| DB-39 | Search Unicode tiếng Việt có dấu | Trả kết quả đúng theo search/collation policy |
| DB-40 | Database lớn với nhiều index | Query plan/performance được đo, write latency chấp nhận |
| DB-41 | Flow dùng trong hai màn hình | Không tạo DB mới mỗi lần màn hình recompose |
| DB-42 | DB được đóng/kết nối lỗi | DAO/repository báo lỗi có kiểm soát, không giả thành danh sách rỗng |

### 20.8. Phân biệt lỗi test với lỗi sản phẩm

**Không có màn hình crash** là điều kiện cần, nhưng không đủ. Với SQLite/Room, PASS phải kiểm tra **dữ liệu đã lưu đúng**, **version đúng**, **constraint đúng**, **có hoặc không có outbox đúng theo transaction**, **không rò tenant** và **không mất dữ liệu sau migration**.

Nếu test DB in-memory pass nhưng DB file trên thiết bị thật vẫn lỗi do WAL/backup/permission, cần **device/storage integration tests**, không sửa repository chỉ bằng mock.

## 21. Những sai lầm phổ biến

**“Room là một database khác SQLite.”** Sai. Room là tầng truy cập dựa trên SQLite.

**“Lưu bằng rememberSaveable là bền vững như Room.”** Sai. Saved state có phạm vi/lifetime và dung lượng khác.

**“DataStore phù hợp mọi truy vấn một-nhiều.”** Không phải mục đích chính; dữ liệu quan hệ có thể cần SQLite.

**“Mọi dữ liệu đều nên lưu BLOB trong DB.”** Sai trong nhiều trường hợp ảnh/tệp lớn; cần đánh giá file storage.

**“SQLite tự có kiểu LocalDate và BigDecimal chính xác.”** Không theo nghĩa storage classes; phải định nghĩa encoding.

**“Room 2 và Room 3 chỉ khác số version.”** Sai. Có thay đổi namespace, KSP, transactions, converters, migration APIs.

**“Đã dùng Room thì không cần hiểu SQL.”** Sai. Index, query, schema và constraint vẫn quyết định tính đúng/hiệu năng.

**“Entity có default value trong Kotlin thì SQLite column chắc chắn có DEFAULT.”** Không được giả định. Cần kiểm tra schema/default annotation và migration thật.

**“Có foreign key thì tệp ảnh tự bị xóa.”** Sai. Foreign key chỉ tác động tới các row trong database.

**“OnConflictStrategy.REPLACE luôn giống UPDATE.”** Sai. SQLite REPLACE có thể có semantics xóa/insert và ảnh hưởng foreign key.

**“Một UUID đủ để cách ly tenant.”** Sai. Query và backend authorization phải ràng buộc account/tenant.

**“Chỉ cần lock trong ViewModel thì hai process không ghi cạnh tranh.”** Sai. Cần transaction/version ở phạm vi DB.

**“UPDATE rồi INSERT outbox tuần tự là nguyên tử.”** Sai khi thiếu transaction bao cả hai.

**“SQLite transaction có thể bao luôn network request mà không sao.”** Sai về thiết kế: transaction dài gây contention và không rollback server.

**“WAL cho phép nhiều writer ghi vô hạn cùng lúc.”** Sai. SQLite vẫn tuần tự hóa các write transaction theo cơ chế locking.

**“Copy file .db khi WAL đang chạy là đủ để backup.”** Không bảo đảm một snapshot nhất quán.

**“Flow là hàng đợi phát mọi row event chính xác một lần.”** Sai. Flow quan sát kết quả truy vấn theo invalidation/scheduling.

**“Một Flow emission tự có nghĩa phải gửi API.”** Sai. UI/Flow không phải nơi enqueue side effect theo mỗi lần render.

**“Callback nhận ACK revision 7 có thể đánh dấu revision 8 là Synced.”** Sai. Cần conditional update theo version.

**“Mỗi retry phải tạo operation ID mới.”** Sai khi retry cùng một logical operation; idempotency key phải giữ ổn định.

**“Worker xong là dữ liệu đã đồng bộ.”** Sai. Cần ack/đối soát server.

**“Migration fail thì fallbackToDestructiveMigration là cách sửa chung.”** Sai. Có thể xóa bản nháp chưa đồng bộ.

**“AutoMigration hiểu mọi lần rename/delete.”** Sai. Có thay đổi mơ hồ cần migration spec/manual.

**“Không cần commit exported schema JSON vì code có Entity.”** Sai đối với lịch sử schema, migration generation/test.

**“Đã có SQLite sandbox là đã mã hóa dữ liệu theo threat model.”** Không được mặc định.

**“Xóa app/cài lại là dữ liệu backup/key tự hoạt động như cũ.”** Không bảo đảm; cần restore/re-auth policy.

**“Dùng SELECT * cho mọi màn hình là đơn giản và miễn phí.”** Không miễn phí, đặc biệt khi list/paging/ảnh nhiều.

**“Càng nhiều index càng tốt.”** Sai. Index tốn dung lượng và chi phí cập nhật; phải đo.

**“Không có lỗi ANR nghĩa là truy vấn đủ nhanh.”** Chưa đủ. Cần đo latency, memory, battery và contention.

**“Có thể xóa bản nháp khi logout mà không hỏi retention/outbox.”** Sai nếu dữ liệu còn quan trọng hoặc có nghĩa vụ đồng bộ.

## 22. Quy trình thiết kế và checklist trước khi phát hành

### 22.1. Quy trình 14 bước

1. **Phân loại dữ liệu:** preferences, entity, tài liệu, ảnh, token; chọn DataStore/SQLite/file/secure store đúng mục đích.
2. **Xác định chủ sở hữu dữ liệu:** local draft, server record, tenant/account và trạng thái sync.
3. **Thiết kế schema quan hệ:** bảng, khóa chính/ngoại, nullability, default, unique/constraint và danh tính version.
4. **Thiết kế truy vấn quan trọng:** list/filter/detail/search/paging, chọn index dựa trên WHERE/ORDER BY.
5. **Chọn Room major và driver:** 2.x hay 3.x, Kotlin/KSP, driver, dependency support.
6. **Khai báo Entity/DAO/Database** cùng schema version và exportSchema.
7. **Đặt repository boundary:** mapping, domain validation, transaction, error taxonomy.
8. **Xác định transaction bất biến:** draft + outbox, metadata và revision, ack và sync state.
9. **Thiết kế UI Flow:** observe dữ liệu, event ghi riêng; không làm side effect trong Composable body.
10. **Xử lý file attachments:** temp/finalize, metadata, checksum, cleanup sau crash.
11. **Thiết kế migration trước khi phát hành:** commit JSON schema, test các version lịch sử.
12. **Định nghĩa privacy/backup:** tenant/account isolation, encryption, KeyStore, retention, restore.
13. **Tối ưu dựa trên số liệu:** EXPLAIN QUERY PLAN, paging, index, SQL timing/WAL.
14. **Kiểm thử Android thực:** process death, low disk, nhiều worker, account switch, background sync và migration.

### 22.2. Checklist dữ liệu

- [ ] Chọn SQLite/Room vì có nhu cầu quan hệ/truy vấn/transaction thực sự.
- [ ] Mỗi Entity có khóa chính ổn định; quan hệ có FK/constraint phù hợp.
- [ ] Mọi query theo tài khoản có tenant/account scope.
- [ ] Kiểu ngày giờ, tiền, mã bưu chính có representation rõ.
- [ ] Không lưu dữ liệu binary lớn tùy tiện trong entity list.
- [ ] Đã xác định transaction ghi notes + outbox + revision.
- [ ] UPDATE sử dụng optimistic version khi có nhiều nguồn sửa.
- [ ] Không dùng REPLACE để bỏ qua conflict.
- [ ] Worker claim/ack outbox có điều kiện và idempotency.
- [ ] Không đồng nhất LocalSaved với Synced.
- [ ] Khi process death, dữ liệu đã commit và outbox vẫn khôi phục được.

### 22.3. Checklist Room 3 và migration

- [ ] Dependencies đều đúng một major Room, không trộn imports 2.x/3.x.
- [ ] KSP, SQLiteDriver và plugin schema được cấu hình tương thích.
- [ ] Room 3 DAO dùng coroutine/Flow đúng API.
- [ ] withWriteTransaction được dùng cho nhiều DAO changes có cùng invariant.
- [ ] Converters đã đăng ký đúng annotation Room major và được test round-trip.
- [ ] Tăng schema version khi thêm/xóa/đổi cột hoặc index theo chính sách.
- [ ] Có migration path không destructive từ các version đã phát hành.
- [ ] Exported schema JSON được giữ trong source control.
- [ ] Migration tests kiểm tra cả dữ liệu cũ và schema mới.
- [ ] Paging integration/return type converter đúng Room major nếu sử dụng.

### 22.4. Checklist vận hành và an toàn

- [ ] Database không được tạo mới mỗi lần UI recomposition.
- [ ] Không thực hiện blocking DB/network ở main thread/Compose body.
- [ ] Có query plan và phép đo đối với list/search lớn.
- [ ] Backup/restore đã được kiểm tra khi WAL/keys liên quan.
- [ ] Token không nằm trong bảng outbox hoặc log.
- [ ] File paths, URI permissions và cleanup khi crash có policy.
- [ ] Có thử thiếu dung lượng, permission lỗi, DB closed/corruption.
- [ ] Khi logout/chuyển tenant không rò nội dung của account cũ.
- [ ] Chính sách xóa/bảo toàn bản nháp ngoại tuyến được giải thích rõ.
- [ ] Không có fallback destructive migration mặc định cho dữ liệu quý giá.

## 23. Bài tập thực hành

### Bài tập 1 — Chọn kho lưu trữ

Một ứng dụng Android có những dữ liệu:

~~~text
A. Theme tối/sáng theo preference người dùng
B. 20.000 phiếu kiểm tra, cần lọc theo tenant và ngày
C. Ảnh chụp hiện trường, 10 MB mỗi tệp
D. Refresh token của phiên đăng nhập
E. Chuỗi đang nhập dở trong TextField
F. Outbox gửi phiếu khi có mạng
~~~

Hãy chọn **DataStore, Room/SQLite, file storage, secure store, UI state/saved state** cho từng nhóm, đồng thời giải thích vì sao không thể dùng một loại kho cho tất cả.

### Bài tập 2 — Thiết kế schema và foreign key

Thiết kế ba bảng **inspection_drafts, draft_attachments, outbox_operations** với khóa chính/ngoại. Giải thích:

1. Vì sao attachment cần chỉ mục theo draft_id.
2. Khi nào dùng ON DELETE CASCADE hoặc RESTRICT.
3. Vì sao không nên tự động xóa outbox khi xóa row cha nếu server cần tombstone.
4. Những trường nào phải thuộc tenant/account scope.

### Bài tập 3 — Query SQL có điều kiện

Viết câu query lấy tối đa 30 phiếu **ORG-A**, chỉ trạng thái **PENDING**, sort theo **updated_at_epoch_ms DESC, id DESC**. Giải thích cách bind tenantId và page size, tránh nối chuỗi input vào SQL.

### Bài tập 4 — Date và tiền

Một row có:

~~~text
dateOnly = "2026-09-08"
createdAt = "2026-09-08T02:15:30Z"
price = "49.99"
currency = "USD"
postalCode = "02108"
~~~

Hãy chọn cách lưu tương ứng trong SQLite và giải thích:

- Date-only khác Instant thế nào khi đổi múi giờ?
- Vì sao không dùng REAL/Double mặc định cho tiền?
- Vì sao postalCode không được parse thành Int?
- Nếu price là TEXT, ORDER BY price có vấn đề gì?

### Bài tập 5 — Optimistic concurrency

Hai màn hình cùng đọc bản nháp:

~~~text
id=EQ-204
revision=7
notes="A"
~~~

Màn hình 1 lưu **“AB”**, màn hình 2 lưu **“AC”** với expectedRevision=7. Hãy mô tả:

1. SQL UPDATE phù hợp.
2. Kết quả affected rows của mỗi request.
3. Tình huống nào là Conflict.
4. Vì sao không tự REPLACE toàn bộ Entity khi một lần ghi thất bại.

### Bài tập 6 — Transaction draft + outbox

Ban đầu:

~~~text
Draft EQ-204: notes="A", revision=7
Outbox: không có operation X
~~~

Repository ghi **notes=“AB”**, tăng revision rồi INSERT outbox **X**, nhưng INSERT thất bại do giả lập lỗi disk.

Hãy xác định trạng thái database đúng **sau rollback**, thông báo UI hợp lý và vì sao dùng hai DAO call riêng không đáp ứng bất biến.

### Bài tập 7 — Ack cũ và revision mới

Worker đang gửi operation X đại diện **revision 7**. Trong lúc chờ phản hồi, người dùng lưu revision 8. Backend trả ACK thành công cho X.

Hãy viết câu UPDATE có điều kiện để chỉ đánh dấu Synced khi bản nháp vẫn là revision đã ACK. Nếu draft đã revision 8, UI nên thể hiện trạng thái gì?

### Bài tập 8 — Room 2.x và Room 3.x

Một dự án có:

~~~text
Room dependency: androidx.room:room-runtime
Imports: androidx.room.*
Transaction: db.withTransaction { ... }
Migration: nhận SupportSQLiteDatabase
~~~

Nhóm muốn chuyển sang Room 3.0. Hãy lập checklist những thay đổi ở package, KSP, driver, transaction, migration, converter và test; giải thích vì sao chỉ sửa số version không đủ.

### Bài tập 9 — Migration thêm cột

Schema version 1 có phiếu EQ-204, revision 7, outbox X. Version 2 cần thêm **priority INTEGER NOT NULL DEFAULT 0**.

Hãy viết manual migration 1 → 2 tương thích Room 3 ở mức ý tưởng và chỉ ra test:

- Dữ liệu cũ có còn không?
- Giá trị priority của record cũ là bao nhiêu?
- Outbox X có mất không?
- Nếu thiếu migration path thì có nên bật destructive fallback không?

### Bài tập 10 — Converter BigDecimal

Một field price dùng BigDecimal trong Kotlin, được converter thành TEXT trong SQLite. Hãy mô tả:

1. Phép round-trip từ BigDecimal("49.99") sang TEXT và trở lại.
2. Vấn đề nếu query so sánh price > "100" theo TEXT.
3. Giải pháp nếu cần ORDER BY/range đúng số học.
4. Khác biệt @TypeConverter của Room 2 và @ColumnTypeConverter của Room 3.

### Bài tập 11 — Chỉ mục và pagination

Database chứa 100.000 phiếu, mọi query list theo tenantId và updatedAt. API hiện dùng OFFSET rất lớn. Hãy đề xuất:

- Index phù hợp với WHERE/ORDER BY.
- Keyset pagination với updatedAt và id.
- EXPLAIN QUERY PLAN để đánh giá hiệu quả.
- Cách tránh tải ảnh full-resolution vào list item.

### Bài tập 12 — Ảnh và metadata bị lệch

App ghi tệp **IMG-91.jpg** thành công rồi crash trước khi insert metadata. Sau khi mở lại, file vẫn nằm trong thư mục của app.

Hãy thiết kế:

1. Phát hiện file mồ côi.
2. Xác định file có thể xóa an toàn hay vẫn thuộc một operation pending.
3. Ghi metadata trong transaction nào.
4. Khi nào UI mới báo LocalSaved?
5. Vì sao SQLite transaction không tự xóa tệp?

### Bài tập 13 — Backup, khôi phục và chuyển tài khoản

Thiết bị A có phiếu ORG-A đang PendingSync. Người dùng restore backup sang thiết bị B nhưng khóa mã hóa local không còn tương ứng; sau đó đăng nhập tài khoản ORG-B.

Hãy nêu những trạng thái và quyết định cần có về secure store, restore, tenant isolation, outbox retention và việc thử gửi mạng.

### Bài tập 14 — Viết bộ kiểm thử repository

Thiết kế ít nhất mười kiểm thử bao phủ:

- Insert và constraint.
- Conditional update/revision conflict.
- Transaction rollback khi outbox thất bại.
- Flow quan sát theo tenant.
- Migration 1 → 2.
- Process death.
- Worker claim/lease và ACK cũ.
- File attachment crash.
- Query hiệu năng trên dữ liệu lớn.

Với mỗi ca, ghi **Given / When / Expect**. Phân biệt test cần database SQLite thật và test có thể chạy bằng fake ViewModel.

### Bài tập 15 — Thiết kế đồng bộ ngoại tuyến toàn diện

Vẽ sơ đồ cho luồng:

~~~text
User sửa EQ-204 tại revision 7
   -> LocalSaved revision 8
   -> Outbox operation X chứa snapshot revision 8
   -> WorkManager thử gửi sau khi có mạng
   -> Server có thể timeout sau commit
   -> App retry/đối soát với cùng X
   -> Backend ACK revision 8
   -> App hiển thị Synced nếu chưa có local revision mới hơn
~~~

Giải thích những lớp nào chịu trách nhiệm: ViewModel, repository, Room transaction, Worker và backend. Trong tình huống nào **Synced** không được hiển thị dù operation X đã hoàn tất?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Theme phù hợp DataStore; danh sách phiếu quan hệ cần Room; ảnh lớn nên ở file storage với metadata trong DB; token cần secure credential store; raw TextField thuộc UI state và tùy policy có saved state nhỏ; outbox bền vững thường nằm trong Room. Không dùng một bảng TEXT cho mọi dữ liệu vì mất constraint/query; không dùng preferences cho 20.000 phiếu.

**Bài 2:** Draft có khóa chính ID và tenant_id; attachment có attachment_id, draft_id FK và index draft_id; outbox có operation_id unique, draft_id, tenant_id, payload_revision/status. RESTRICT ngăn xóa row cha còn tham chiếu; CASCADE chỉ khi xóa con thật sự là đúng. Với outbox/tombstone, xóa cascade có thể làm mất ý định cần gửi server.

**Bài 3:** Query dùng điều kiện tenant_id=:tenantId AND sync_status='PENDING', ORDER BY updated_at_epoch_ms DESC, id DESC LIMIT :pageSize. Giá trị được bind bởi DAO/driver; không nối input trực tiếp thành SQL string.

**Bài 4:** Date-only lưu text YYYY-MM-DD theo calendar contract; Instant có thể lưu epoch ms INTEGER hoặc ISO instant theo schema. Money dùng DECIMAL encoding/minor units, không dùng Double cho tính tiền; postalCode là TEXT giữ 0 đầu. Sắp xếp price TEXT mặc định theo chuỗi, không theo giá trị số học.

**Bài 5:** UPDATE ... SET notes=:notes, revision=revision+1 WHERE id=:id AND tenant_id=:tenantId AND revision=:expectedRevision. Request đầu tiên thành công trả 1, request còn lại với revision 7 trả 0; Conflict cần đọc lại/merge theo nghiệp vụ. REPLACE bỏ qua version có thể làm mất bản sửa mới và ảnh hưởng quan hệ.

**Bài 6:** Nếu INSERT outbox lỗi trong cùng transaction, draft vẫn **notes=A, revision=7** và không tạo X. UI hiển thị lỗi lưu hoặc trạng thái chưa rõ theo contract, không báo LocalSaved cho AB. Hai DAO calls không trong transaction có thể commit draft trước rồi outbox thất bại.

**Bài 7:** UPDATE draft SET sync_status='SYNCED' WHERE id=:id AND tenant_id=:tenantId AND revision=:ackedRevision. Với revision 8 và ACK 7, affected rows=0, phiếu mới vẫn PendingSync; outbox X được đánh dấu theo ack riêng.

**Bài 8:** Chuyển group/import từ androidx.room sang androidx.room3, dùng KSP, SQLiteDriver, coroutine DAO, withWriteTransaction/withReadTransaction, migration suspend(SQLiteConnection), @ColumnTypeConverter và exported schema/test. Không trộn SupportSQLite API legacy với Room 3 core.

**Bài 9:** Migration chạy ALTER TABLE inspection_drafts ADD COLUMN priority INTEGER NOT NULL DEFAULT 0, tăng @Database.version lên 2 và Entity có defaultValue=0. Test EQ-204 revision 7 và outbox X vẫn còn, priority=0. Không dùng destructive fallback cho dữ liệu chưa đồng bộ.

**Bài 10:** toPlainString/BigDecimal constructor có thể giữ giá trị 49.99 nếu text hợp lệ. Với TEXT, '9' và '100' có thứ tự từ điển khác thứ tự số; cần representation số như minor units INTEGER hoặc mô hình decimal/range khác được thiết kế. Room 2 dùng TypeConverter; Room 3 dùng ColumnTypeConverter.

**Bài 11:** Index bắt đầu tenant_id rồi updated_at_epoch_ms/id theo sort. Keyset query có điều kiện updatedAt nhỏ hơn cursor, hoặc bằng thì id nhỏ hơn. EXPLAIN QUERY PLAN và đo thực; list chỉ lấy projection/thumbnail, không tải tất cả ảnh.

**Bài 12:** Quét vùng file được quản lý, đối chiếu database và pending operations, cleanup theo retention an toàn; ghi metadata/phiếu/outbox trong transaction. Chỉ LocalSaved sau khi file và metadata đạt mốc commit; DB transaction không làm filesystem atomic.

**Bài 13:** Restore phải nhận biết khóa không dùng được và xử lý lỗi giải mã, không tự giả dữ liệu hợp lệ; cần chính sách backup/secure storage. Outbox ORG-A bị khóa/NeedsAuth, không gửi bằng token ORG-B; dữ liệu cũ được giữ/xóa theo retention và quyền đã xác định.

**Bài 14:** Test constraint, transaction rollback, migration và DAO query cần SQLite/Room thật trong môi trường test. ViewModel state có thể dùng fake repository. PASS phải đọc lại bản ghi sau lỗi, kiểm tra version, outbox, tenant và không mất dữ liệu khi process death.

**Bài 15:** UI chỉ gửi event và render state; repository dùng Room transaction để commit revision 8 + outbox X; WorkManager điều phối khi điều kiện mạng phù hợp; backend idempotency/ack; repository cập nhật Completed/Synced theo version. Nếu user đã tạo revision 9 trước ACK 8, không đánh dấu revision 9 là Synced.

</details>

## 24. Tài liệu tham khảo và hướng tự học

Các tài liệu chính thức nên dùng để đối chiếu API với **Room major version và Kotlin/Android build cụ thể**:

1. **Android Developers — Room 3 releases:** https://developer.android.com/jetpack/androidx/releases/room3
2. **Android Developers — Access data using Room DAOs:** https://developer.android.com/training/data-storage/room/accessing-data
3. **Android Developers — Migrate from Room 2.x to Room 3.0:** https://developer.android.com/training/data-storage/room/migration-2-to-3
4. **Android Developers — Migrate Room database versions:** https://developer.android.com/training/data-storage/room/migrating-db-versions
5. **Android Developers — Set up Room for KMP:** https://developer.android.com/kotlin/multiplatform/room

Khi đọc tài liệu, kiểm tra **namespace androidx.room hay androidx.room3**, schema version, SQLiteDriver và chữ ký migration/transaction, bởi những thay đổi giữa major versions ảnh hưởng trực tiếp tới ví dụ có compile được hay không.

## Tổng kết

**SQLite là nền tảng lưu dữ liệu quan hệ trên thiết bị; Room giúp ứng dụng Android truy cập SQLite bằng Entity, DAO, transaction, migration và Flow có kiểm tra theo schema.** Một thiết kế tốt không chỉ biết ghi một row: nó chọn **khóa, quan hệ, index và biểu diễn kiểu dữ liệu** phù hợp, dùng **conditional revision update** để tránh lost update, và gói **bản nháp + outbox** trong cùng transaction để giữ ý định đồng bộ qua process death. Với Android hiện đại, cần phân biệt **Room 3.x** và **Room 2.x** vì khác namespace, KSP, SQLiteDriver, converter và transaction APIs; mỗi thay đổi schema phải có **migration được kiểm thử** thay vì xóa dữ liệu người dùng. Ảnh/file, credential, backup, tenant isolation và server ACK có trách nhiệm riêng mà database local không tự giải quyết. Khi kết hợp Room với repository, Compose/StateFlow, WorkManager và hợp đồng idempotency trên backend, ứng dụng có thể **lưu ngoại tuyến đáng tin, khôi phục sau sự cố và đồng bộ có kiểm soát** mà không đánh đổi dữ liệu hoặc trải nghiệm người dùng.
