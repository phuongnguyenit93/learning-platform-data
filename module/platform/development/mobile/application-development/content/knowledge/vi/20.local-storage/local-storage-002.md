# Thiết kế mô hình dữ liệu phục vụ truy vấn và cập nhật

## 1. Vì sao mô hình lưu trữ phải bắt đầu từ thao tác của người dùng?

Một ứng dụng di động có thể lưu một đối tượng JSON rất nhanh, nhưng khi số lượng dữ liệu tăng lên, những câu hỏi khó xuất hiện: lấy 20 biên bản mới nhất của đúng tài khoản thế nào, tìm những báo cáo chưa đồng bộ ra sao, cập nhật một trường mà không ghi đè thay đổi của màn hình khác thế nào, xóa một ảnh mà vẫn giữ công việc upload an toàn ra sao? Nếu chỉ xem dữ liệu là “một file” hoặc một danh sách trong bộ nhớ, câu trả lời thường dẫn tới **đọc toàn bộ, lọc trong UI, mất cập nhật, khó nâng cấp schema và mất dữ liệu khi tiến trình bị kết thúc**.

Bài thuộc chương **Lưu trữ cục bộ** của học phần **MOBILE_APPLICATION_DEVELOPMENT**. Học phần tập trung thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, sử dụng SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng. Ở đây ta học cách **thiết kế mô hình dữ liệu từ nhu cầu truy vấn và cập nhật**, sau đó ánh xạ sang **SQLite/Room (Android)** và **SwiftData/Core Data (iOS)**, không mặc định một framework duy nhất giải quyết mọi bài toán.

**Tình huống xuyên suốt:** ứng dụng giả định **FieldNotes** giúp kỹ thuật viên lập biên bản bảo trì khi có hoặc không có Internet. Mỗi biên bản có mã định danh riêng, chủ sở hữu, mã tài sản, tiêu đề, trạng thái, thời điểm, ghi chú, danh sách ảnh và trạng thái đồng bộ. Một kỹ thuật viên có thể xem 20 biên bản gần nhất, lọc theo tình trạng, tìm mã thiết bị, sửa bản nháp, đính kèm ảnh, rồi đồng bộ khi có mạng. Trên tablet, hai màn hình có thể cùng quan tâm đến một bản ghi; trên điện thoại, OS có thể hủy tiến trình sau khi người dùng bấm Lưu.

### Kết quả học tập

Sau bài này, người học có thể:

1. Từ **use case và query pattern** xác định bảng, trường, quan hệ và cấu trúc lưu trữ.
2. Phân biệt **domain model, persistence model, API DTO và UI state**.
3. Thiết kế **primary key, foreign key, unique/check constraint**, chuẩn hóa dữ liệu và ngoại lệ có chủ đích.
4. Chọn index dựa trên **WHERE, ORDER BY, JOIN** và xác minh bằng kế hoạch thực thi.
5. Viết các truy vấn **lọc, sắp xếp, phân trang và projection** không tải dữ liệu thừa.
6. Thiết kế **cập nhật có điều kiện, revision và transaction** để tránh mất dữ liệu.
7. Áp dụng mô hình bằng **Room DAO, Flow, migration** và cách tiếp cận tương ứng với **SwiftData/Core Data**.
8. Tách **bản nháp, tệp đính kèm, outbox, tombstone và trạng thái sync** cho ứng dụng ngoại tuyến.
9. Kiểm thử schema, race, process death, backup/restore, quyền riêng tư và migration.

**Điều kiện ví dụ:** FieldNotes, các ID, thời điểm, chỉ số và quy tắc dữ liệu là **giả định phục vụ học tập**; không phải dữ liệu thực. Các đoạn code yêu cầu dependency và target SDK thích hợp, được trình bày như mẫu kỹ thuật chứ không khẳng định là một dự án độc lập chạy ngay.

## 2. Bốn lớp mô hình không nên trộn lẫn

| Lớp | Trách nhiệm | Ví dụ FieldNotes |
|---|---|---|
| **Domain model** | Khái niệm và bất biến nghiệp vụ | Report, ReportStatus, Attachment, Revision. |
| **Persistence model** | Bảng/cột, khóa, quan hệ, chỉ mục, query | reports, attachments, outbox_operations. |
| **Transport/API DTO** | Hợp đồng trao đổi với server, version/schema bên ngoài | ReportResponse, CreateReportRequest. |
| **UI/editor state** | Text đang nhập, selection, loading, error, focus | Raw note, form dirty, Saving, SavedLocal. |

Một số trường có thể trùng tên giữa các lớp nhưng ngữ nghĩa khác nhau. **Số lượng đang nhập "12,"** là chuỗi UI chưa hoàn chỉnh, trong khi số lượng đã được xác thực ở domain có thể là Decimal. **serverReportID** có thể chưa tồn tại khi lập nháp offline, nhưng **localReportID** phải tồn tại trước khi lưu. Một API có thể trả ngày theo định dạng ISO 8601, còn database lưu thời điểm thành epoch milliseconds hoặc kiểu ngày theo hợp đồng riêng.

### 2.1. Vì sao không lưu trực tiếp toàn bộ object UI?

UI state thường chứa thông tin tạm: focus, cursor, text chưa parse được, trạng thái animation, Snackbar, error message. Nếu serialize tất cả vào một bảng, schema sẽ phụ thuộc cách dựng giao diện và khó migration. Ngược lại, chỉ giữ domain object trong bộ nhớ mà không có transaction lưu thật thì **"Đã lưu"** không có căn cứ khi process death.

### 2.2. Dữ liệu tham chiếu và snapshot

Nếu mã thiết bị có thể đổi tên ở server, biên bản cũ nên hiển thị **tên hiện tại** hay **tên tại thời điểm kiểm tra**? Hai nhu cầu khác nhau:

- **Tham chiếu assetID** phù hợp nếu cần liên kết tới thiết bị hiện tại.
- **Snapshot assetNameAtInspection** phù hợp nếu biên bản là bằng chứng tại thời điểm lập.

Có thể lưu cả hai khi yêu cầu kiểm toán cần. Đây là quyết định miền, không chỉ là tối ưu query.

## 3. Viết danh sách truy vấn và cập nhật trước khi thiết kế bảng

Mỗi quyết định schema nên gắn được với một thao tác có thật. Bảng dưới đây là **workload giả định** của FieldNotes:

| Mã | Người dùng/hệ thống muốn làm gì? | Tính chất |
|---|---|---|
| **Q1** | Lấy **20 biên bản mới cập nhật nhất** của tài khoản hiện tại | Lọc theo owner, sort, phân trang. |
| **Q2** | Lọc biên bản **DRAFT** hoặc **PENDING_SYNC** | WHERE nhiều điều kiện. |
| **Q3** | Tìm những biên bản có **mã tài sản** được nhập | Exact match hoặc search theo policy. |
| **Q4** | Mở chi tiết một biên bản theo **localReportID** | Primary-key lookup. |
| **Q5** | Lấy **danh sách ảnh** của một biên bản theo thứ tự | Quan hệ một-nhiều. |
| **Q6** | Lấy **tối đa 10 outbox operation đủ điều kiện** để sync | Query scheduler/index. |
| **Q7** | Hiển thị số lượng biên bản chưa đồng bộ | Aggregate query. |
| **Q8** | Tìm ghi chú hoặc tiêu đề theo từ khóa | Cân nhắc LIKE, FTS, quyền riêng tư. |
| **U1** | Tạo bản nháp và outbox cùng một lần lưu | Atomic transaction. |
| **U2** | Sửa tiêu đề/ghi chú khi revision còn khớp | Optimistic concurrency. |
| **U3** | Thêm ảnh và ghi tham chiếu tệp | Quan hệ, lifetime file, rollback/recovery. |
| **U4** | Mark synced đúng revision sau phản hồi server | Conditional update; không xác nhận nhầm bản nháp mới. |
| **U5** | Xóa báo cáo offline | Tombstone hoặc soft delete, không xóa trước khi server nhận. |
| **U6** | Đổi tài khoản/đăng xuất | Cô lập dữ liệu, owner/tenant scope. |

**Không thiết kế index chỉ từ tên cột**; phải biết cột nào nằm trong điều kiện lọc, thứ tự sắp xếp, tần suất query, kích thước tập dữ liệu và chi phí update. Workload được cập nhật khi sản phẩm thay đổi, còn schema nên có migration có kiểm soát.

## 4. Bản đồ thực thể: báo cáo, tệp đính kèm và outbox

~~~mermaid
erDiagram
    REPORTS ||--o{ ATTACHMENTS : "có"
    REPORTS ||--o{ OUTBOX_OPERATIONS : "chờ gửi"
    REPORTS {
        TEXT id PK
        TEXT owner_id
        TEXT asset_code
        TEXT title
        TEXT status
        INTEGER revision
        INTEGER updated_at_ms
        INTEGER is_deleted
        TEXT server_id
    }
    ATTACHMENTS {
        TEXT id PK
        TEXT report_id FK
        TEXT relative_path
        TEXT mime_type
        INTEGER byte_size
        INTEGER sort_order
    }
    OUTBOX_OPERATIONS {
        TEXT id PK
        TEXT report_id FK
        TEXT owner_id
        TEXT operation_id
        INTEGER payload_revision
        TEXT operation_type
        TEXT state
        INTEGER attempt_count
    }
~~~

Các tên trường ở sơ đồ rút gọn cho dễ nhìn; schema thực tế có thể thêm **createdAt, occurredAt, retryAt, file checksum, conflict metadata**. Quan hệ **Report 1:N Attachment** không có nghĩa mọi báo cáo phải có ảnh. Outbox là một **dòng công việc bền vững**, không phải chỉ một boolean **isSynced** trong Report.

### 4.1. Chọn primary key ổn định

**id** của báo cáo nên được tạo từ client trước khi có mạng, ví dụ một UUID ngẫu nhiên hoặc scheme unique phù hợp. Không phụ thuộc **server_id** để xác định biên bản offline. Khi backend trả ID mới, lưu mapping **local id ↔ server id**, không thay primary key của toàn bộ quan hệ tệp chỉ để dùng ID server.

**Mã tài sản không phải primary key báo cáo**: một thiết bị có thể có nhiều lần kiểm tra. Một số mã cũng có số 0 ở đầu hoặc chữ cái; cần lưu dưới dạng String, không ép Int.

### 4.2. Quan hệ một-nhiều thay vì cột ảnh1, ảnh2, ảnh3

Một báo cáo có thể có 0, 2 hoặc 15 ảnh. Dùng bảng **attachments** với **report_id**, thay vì những cột ảnh cố định hoặc danh sách đường dẫn nối bằng dấu phẩy. Điều này hỗ trợ query, sort order, thêm/xóa từng ảnh, metadata và migration.

### 4.3. Vì sao outbox là bảng riêng?

Một báo cáo có thể trải qua nhiều operation: **CreateReport**, **UpdateReport**, **UploadAttachment**, **DeleteReport**. Mỗi operation cần identity, retry, thứ tự phụ thuộc và trạng thái riêng. Một cột **syncStatus** ở reports có thể tóm tắt UX, nhưng không đủ thay thế toàn bộ outbox nếu yêu cầu đồng bộ phức tạp.

## 5. Chuẩn hóa dữ liệu nhưng không máy móc

**Chuẩn hóa quan hệ** giúp giảm trùng lặp và tránh những bản ghi mâu thuẫn: một report có một hàng ở reports; mỗi attachment có một hàng ở attachments; outbox lưu operation riêng. Nếu dùng một cột JSON chứa mọi ảnh và lịch sử đồng bộ, mỗi lần thay ảnh có thể phải đọc/ghi lại cả blob và khó index/filter.

| Cách lưu | Ưu điểm | Điểm hạn chế |
|---|---|---|
| **Một JSON blob / báo cáo** | Đơn giản khi chỉ đọc/ghi toàn bộ và cấu trúc nhỏ | Khó query theo từng trường, update riêng, index và kiểm soát quan hệ. |
| **Các bảng chuẩn hóa** | Query/constraint/index/transaction tốt với dữ liệu quan hệ | Phải thiết kế JOIN, migration và mapping. |
| **Dữ liệu tổng hợp (denormalized) có chủ đích** | Đọc nhanh danh sách hoặc thống kê nếu được duy trì đúng | Tốn storage, cần đồng bộ các bản sao bằng transaction/trigger/policy. |
| **File cho ảnh, DB cho metadata** | Hợp lý với ảnh lớn, quản lý danh sách ảnh bằng SQL | Phải phối hợp file + database và dọn file mồ côi. |
| **FTS/search index** | Hữu ích cho tìm từ khóa trên tập dữ liệu đủ lớn | Cần cập nhật index, privacy và migration. |

### 5.1. Khi nào nên phi chuẩn hóa?

Nếu Q1 hiển thị số lượng ảnh trên mỗi báo cáo và việc COUNT JOIN đắt ở dữ liệu thực tế, có thể cache **attachmentCount** trong reports. Nhưng khi thêm/xóa attachment, phải cập nhật cả metadata và counter **nhất quán trong một transaction**, hoặc chấp nhận cập nhật eventual và ghi rõ UX. Không tạo counter dư chỉ vì “có thể sẽ nhanh”.

### 5.2. Khả năng thay đổi schema

Giữ trường có nghĩa rõ: **updatedAtEpochMs** là thời điểm nào (thiết bị ghi, máy chủ, lần user edit?), **status** là trạng thái nghiệp vụ hay trạng thái đồng bộ? Nếu dùng cùng một status cho cả **DRAFT** và **SYNCED**, enum sẽ khó mở rộng khi tài liệu được gửi nhưng chưa xác nhận hoặc cần người dùng sửa lỗi.

## 6. Định nghĩa field, ràng buộc và ý nghĩa giá trị

| Field | Kiểu gợi ý | Ràng buộc | Ghi chú |
|---|---|---|---|
| **id** | TEXT/UUID string | Primary key, không rỗng | Client-generated, ổn định. |
| **owner_id** | TEXT | NOT NULL | Cô lập theo account/tenant. |
| **asset_code** | TEXT | Có thể NOT NULL theo domain | Giữ chữ và số 0 đầu. |
| **title** | TEXT | NOT NULL, validation độ dài | Unicode tiếng Việt. |
| **note** | TEXT | Có thể rỗng | Không dùng để lưu token. |
| **status** | TEXT enum code | Một trong trạng thái nghiệp vụ hợp lệ | DRAFT/SUBMITTED/ARCHIVED theo policy. |
| **sync_state** | TEXT enum code | Trạng thái đồng bộ được định nghĩa | PENDING/SYNCED/NEEDS_ACTION; khác status. |
| **revision** | INTEGER | >= 0, tăng theo mỗi edit đã cam kết | Phục vụ optimistic concurrency. |
| **created_at_ms** | INTEGER | NOT NULL | Chọn một clock convention. |
| **updated_at_ms** | INTEGER | NOT NULL | Dùng sort/index; thiết bị clock có thể sai. |
| **occurred_at_ms** | INTEGER hoặc date-only contract | Tùy nghiệp vụ | Thời điểm kiểm tra khác ngày lịch. |
| **is_deleted** | INTEGER/Boolean | 0/1 | Tombstone nếu cần sync deletion. |
| **server_id** | TEXT nullable | Unique theo phạm vi server nếu cần | Có thể chưa tồn tại offline. |

### 6.1. NULL, rỗng và số 0

**NULL** có thể nghĩa “chưa có giá trị”; **chuỗi rỗng** có thể là người dùng xóa ghi chú; **0** là một con số. Không tự biến **số lượng chưa nhập** thành 0 khi ghi database, nếu domain cần phân biệt. Tương tự, **server_id = NULL** có thể là báo cáo chưa được server cấp ID, không đồng nghĩa bản nháp không được lưu.

### 6.2. Ngày giờ và locale

Đối với một **instant**, có thể lưu UTC epoch milliseconds và format theo locale/múi giờ ở UI. Đối với **ngày chỉ có lịch** (ví dụ ngày kiểm tra không có giờ), cần date-only representation/contract, tránh chuyển một LocalDate thành midnight UTC rồi hiển thị lệch ngày. Không lưu chuỗi địa phương kiểu **01/02/2027** mà không xác định ngày/tháng.

### 6.3. Kiểu số tiền và precision

Nếu báo cáo có chi phí, không dùng Float để cộng tiền chính xác; dùng Decimal/BigDecimal hoặc minor units theo currency và quy tắc scale. SQLite không tự có kiểu Decimal chuẩn đầy đủ; có thể lưu **minor units INTEGER + currency**, hoặc decimal string có parser được kiểm tra. **Kiểu cột là một phần của hợp đồng domain**, không chỉ là chọn bàn phím.

## 7. SQLite: schema mẫu và các ràng buộc quan hệ

SQLite là nền tảng lưu trữ cục bộ phổ biến trên Android và được nhiều framework iOS sử dụng ở một số cấu hình. Mẫu SQL sau minh họa một phần mô hình FieldNotes theo quan hệ:

~~~sql
PRAGMA foreign_keys = ON;

CREATE TABLE reports (
    id TEXT PRIMARY KEY NOT NULL,
    owner_id TEXT NOT NULL,
    asset_code TEXT NOT NULL,
    title TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'DRAFT',
    sync_state TEXT NOT NULL DEFAULT 'PENDING',
    revision INTEGER NOT NULL DEFAULT 0 CHECK (revision >= 0),
    created_at_ms INTEGER NOT NULL,
    updated_at_ms INTEGER NOT NULL,
    is_deleted INTEGER NOT NULL DEFAULT 0
        CHECK (is_deleted IN (0, 1)),
    server_id TEXT,
    CHECK (status IN ('DRAFT', 'SUBMITTED', 'ARCHIVED')),
    CHECK (sync_state IN ('PENDING', 'SYNCED', 'NEEDS_ACTION'))
);

CREATE TABLE attachments (
    id TEXT PRIMARY KEY NOT NULL,
    report_id TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    byte_size INTEGER NOT NULL CHECK (byte_size >= 0),
    sort_order INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (report_id)
        REFERENCES reports(id) ON DELETE CASCADE
);

CREATE TABLE outbox_operations (
    id TEXT PRIMARY KEY NOT NULL,
    owner_id TEXT NOT NULL,
    report_id TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    operation_type TEXT NOT NULL,
    payload_revision INTEGER NOT NULL,
    state TEXT NOT NULL DEFAULT 'PENDING',
    attempt_count INTEGER NOT NULL DEFAULT 0,
    retry_after_ms INTEGER,
    created_at_ms INTEGER NOT NULL,
    UNIQUE (owner_id, operation_id),
    FOREIGN KEY (report_id)
        REFERENCES reports(id) ON DELETE RESTRICT
);
~~~

**Điều kiện SQL:** để foreign keys có tác dụng trong SQLite, cấu hình **PRAGMA foreign_keys=ON** cho kết nối theo cách framework hỗ trợ; Room có cơ chế định nghĩa foreign keys trong Entity và đảm bảo schema theo cấu hình Room, không cần copy SQL thủ công. Những CHECK constraints là **mẫu diễn đạt SQL**: khi dùng ORM cần xác nhận framework tạo ràng buộc tương đương, hoặc dùng migration/validation phù hợp. **ON DELETE CASCADE** của attachments và **RESTRICT** của outbox là một lựa chọn có chủ đích; với báo cáo đang chờ sync, dùng soft delete thay vì xóa vật lý ngay.

### 7.1. Foreign key bảo vệ điều gì?

Không cho phép ảnh metadata trỏ tới một report hoàn toàn không tồn tại; không cho phép xóa vật lý report khi còn outbox operation cần nó. Tuy nhiên **foreign key không kiểm quyền theo owner** trong mô hình này: logic truy cập/report owner phải được kiểm ở repository và server; có thể tăng ràng buộc bằng composite key nếu miền cần cô lập dữ liệu nghiêm ngặt hơn.

### 7.2. UNIQUE không đồng nghĩa không bao giờ có trùng nghiệp vụ

UNIQUE(owner_id, operation_id) chống tạo hai hàng outbox với cùng key trong cùng DB. Nó **không tự khiến backend thực thi đúng một lần**. Backend phải có hợp đồng idempotency/reconciliation để nhận cùng operationID qua nhiều HTTP attempt.

### 7.3. Deletion policy thay đổi theo nghiệp vụ

Khi xóa báo cáo offline, nếu lập tức **DELETE FROM reports**, các attachment có thể bị xóa metadata còn outbox DELETE operation không có báo cáo tham chiếu. Dùng **tombstone** và operation xóa có thứ tự thích hợp, chỉ cleanup vật lý sau khi an toàn. Nếu dữ liệu nhạy cảm phải xóa ngay theo policy, cần giải quyết xung đột giữa privacy retention và sync bằng thiết kế riêng, không mặc định giữ vô hạn.

## 8. Chọn index từ WHERE, ORDER BY và JOIN

Nếu chỉ có vài biên bản, quét toàn bộ bảng có thể đủ nhanh. Nhưng với hàng chục nghìn báo cáo và nhiều ảnh, việc truy vấn **20 bản ghi mới nhất** có thể khiến SQLite phải lọc/sắp xếp một lượng dữ liệu lớn. **Index** là cấu trúc bổ sung hỗ trợ tìm/đọc theo điều kiện; nó tốn dung lượng và chi phí khi INSERT/UPDATE/DELETE.

### 8.1. Index cho Q1: danh sách theo tài khoản và thời điểm

~~~sql
CREATE INDEX idx_reports_owner_visible_recent
ON reports (
    owner_id,
    is_deleted,
    updated_at_ms DESC,
    id DESC
);

SELECT id, title, status, sync_state, updated_at_ms
FROM reports
WHERE owner_id = :owner_id
  AND is_deleted = 0
ORDER BY updated_at_ms DESC, id DESC
LIMIT 20;
~~~

**Lý do:** các cột lọc bằng bằng nhau (**owner_id**, **is_deleted**) đặt trước, theo sau là các cột phục vụ thứ tự sắp xếp (**updated_at_ms DESC, id DESC**). Không cần đưa cả note dài hoặc ciphertext vào index. Dùng **id** làm tie-breaker vì nhiều báo cáo có thể có cùng millisecond.

### 8.2. Index cho lọc trạng thái và mã tài sản

~~~sql
CREATE INDEX idx_reports_owner_status_recent
ON reports (
    owner_id,
    status,
    is_deleted,
    updated_at_ms DESC,
    id DESC
);

CREATE INDEX idx_reports_owner_asset
ON reports (owner_id, asset_code);

CREATE INDEX idx_attachments_report_order
ON attachments (report_id, sort_order, id);

CREATE INDEX idx_outbox_due
ON outbox_operations (state, retry_after_ms, created_at_ms);
~~~

**Không tạo cả chục index khi chưa có workload.** Mỗi index sẽ được duy trì khi cột tương ứng thay đổi, ảnh hưởng tốc độ ghi và kích thước DB. Nếu một query hiếm chỉ có 5 dòng, index mới có thể vô ích. Với outbox nhiều owner, còn cần điều chỉnh index theo predicate owner/tenant. Với dạng **retry_after_ms IS NULL OR retry_after_ms <= now**, optimizer có thể cần kế hoạch khác so với một phép so sánh đơn giản; hãy kiểm tra thực tế.

### 8.3. Cột tiền tố và thứ tự index

Index phức hợp **(owner_id, status, updated_at_ms)** thường hữu ích nếu query lọc cả owner_id và status. Nhưng query chỉ lọc theo **status** không mặc nhiên dùng hiệu quả cùng index vì thứ tự tiền tố. Một index **(owner_id, updated_at_ms)** có thể phù hợp Q1 hơn nếu status không được lọc. **Không có index tổng quát tối ưu mọi truy vấn**.

### 8.4. Covering index và đánh đổi

Một index có đủ các cột SELECT có thể giúp SQLite tránh đọc bảng gốc trong một số trường hợp, nhưng mở rộng index bằng **title, status, note** không phải lúc nào cũng tốt. Note dài có thể làm index cồng kềnh và làm ghi chậm. Ưu tiên projection nhỏ, đo plan và latency trên dữ liệu gần thực tế.

## 9. Kiểm chứng chỉ mục bằng EXPLAIN QUERY PLAN

Không nên tuyên bố một index “nhanh hơn 10 lần” chỉ từ suy luận. SQLite có công cụ **EXPLAIN QUERY PLAN** để xem liệu query đang scan/search và dùng temporary B-tree cho sort hay không.

~~~sql
EXPLAIN QUERY PLAN
SELECT id, title, status, sync_state, updated_at_ms
FROM reports
WHERE owner_id = 'test-owner'
  AND is_deleted = 0
ORDER BY updated_at_ms DESC, id DESC
LIMIT 20;
~~~

Đọc kết quả theo hướng:

- **SCAN reports** có thể biểu thị quét bảng/index, nhưng quét không luôn sai khi bảng nhỏ.
- **SEARCH ... USING INDEX** cho thấy SQLite có chiến lược dùng index theo điều kiện.
- **USE TEMP B-TREE FOR ORDER BY** có thể cho biết sort chưa được index đáp ứng.
- Kết quả phụ thuộc phiên bản SQLite, thống kê dữ liệu, distribution, selectivity và predicate thực.

**Kế hoạch truy vấn không thay benchmark**: đo thời gian p50/p95, số hàng trả, kích thước DB, tần suất update, thiết bị yếu và mức pin/I/O. Một index giúp SELECT nhanh hơn nhưng làm autosave mỗi giây chậm đi có thể không đáng.

### 9.1. Một chỉ mục không giải quyết được mọi bottleneck

Query có thể chậm vì **N+1 queries, JOIN nhân bản quá nhiều hàng, decode JSON lớn, ảnh bị đọc trực tiếp vào RAM, Flow collect lại liên tục** hoặc chuyển đổi DTO/domain tốn CPU. Khi tối ưu, xác định bottleneck ở SQL, mapping, file I/O hay UI rendering.

## 10. Projection: chỉ đọc những trường màn hình thật sự cần

Danh sách biên bản thường hiển thị tiêu đề, mã thiết bị, trạng thái và thời điểm. Nó không cần tải toàn bộ note dài, tọa độ, metadata ảnh hay nội dung file. **Projection** giảm I/O, allocation, số byte sao chép qua lớp ORM.

~~~sql
SELECT id, asset_code, title, status, sync_state, updated_at_ms
FROM reports
WHERE owner_id = :owner_id AND is_deleted = 0
ORDER BY updated_at_ms DESC, id DESC
LIMIT :limit;
~~~

Khi mở chi tiết, truy vấn theo **id + owner_id** để đảm bảo đúng owner; đọc attachments theo report_id riêng hoặc dùng quan hệ được quản lý có chủ đích.

~~~sql
SELECT *
FROM reports
WHERE id = :report_id
  AND owner_id = :owner_id
  AND is_deleted = 0;

SELECT id, report_id, relative_path, mime_type, byte_size, sort_order
FROM attachments
WHERE report_id = :report_id
ORDER BY sort_order ASC, id ASC;
~~~

**Cảnh báo:** WHERE owner_id trong client **không thay server-side authorization**; dữ liệu offline cần được cô lập theo phiên và lưu trữ bảo vệ. Khi đổi tài khoản, repository và UI phải vô hiệu query cũ, tránh hiển thị dữ liệu A trong phiên B.

## 11. Phân trang: OFFSET và keyset

### 11.1. LIMIT/OFFSET đơn giản nhưng có thể không ổn định

~~~sql
SELECT id, title, updated_at_ms
FROM reports
WHERE owner_id = :owner_id AND is_deleted = 0
ORDER BY updated_at_ms DESC, id DESC
LIMIT 20 OFFSET 40;
~~~

**OFFSET 40** nghĩa là bỏ qua 40 hàng đầu ở snapshot query hiện tại. Nếu một báo cáo được thêm/sửa trong lúc người dùng xem trang 2 rồi tải trang 3, vị trí các hàng có thể đổi, dẫn đến **trùng hoặc bỏ sót** giữa các trang. OFFSET lớn cũng có chi phí bỏ qua nhiều hàng. Nó vẫn phù hợp với tập dữ liệu nhỏ/ít thay đổi hoặc hệ thống Paging xử lý source invalidation đúng.

### 11.2. Keyset pagination dùng cặp khóa sắp xếp

Giả sử hàng cuối trang trước có **updated_at_ms = 1.800.000.000.500** và **id = report-K**. Với sort DESC theo cả hai cột, trang tiếp theo gồm hàng “nhỏ hơn” cặp khóa đó:

~~~sql
SELECT id, title, status, sync_state, updated_at_ms
FROM reports
WHERE owner_id = :owner_id
  AND is_deleted = 0
  AND (
      updated_at_ms < :cursor_time
      OR (
          updated_at_ms = :cursor_time
          AND id < :cursor_id
      )
  )
ORDER BY updated_at_ms DESC, id DESC
LIMIT :page_size;
~~~

Khi dùng cùng phép sort và cursor, keyset tránh chi phí OFFSET lớn và giảm một số loại trùng hàng. Nhưng **không tự cung cấp snapshot nhất quán** nếu updated_at của một bản ghi thay đổi trong lúc phân trang; nó có thể chuyển vị trí. Với yêu cầu snapshot tuyệt đối cần một cơ chế version/snapshot/cursor policy khác.

### 11.3. Paging và trạng thái cập nhật

Trên Android, **Paging 3 + Room** có thể cung cấp PagingSource và tự làm mới khi bảng thay đổi theo cơ chế invalidation. Trên iOS, SwiftData/Core Data có các cách fetch/giới hạn dữ liệu tương ứng, nhưng không mặc định mọi API có keyset pagination trực tiếp. Không giữ một danh sách 10.000 report trong ViewModel chỉ để lấy 20 report đang nhìn thấy.

## 12. Tìm kiếm: exact match, prefix, LIKE và FTS

Mỗi kiểu tìm kiếm có đặc tính khác nhau:

| Nhu cầu | Hướng truy vấn | Điểm phải lưu ý |
|---|---|---|
| Mã tài sản **AB-001** chính xác | **WHERE asset_code = ?** | Index (owner_id, asset_code), giữ số 0 đầu. |
| Mã tài sản bắt đầu bằng **AB-** | LIKE prefix theo policy / range scan | Escape wildcard, collation và index phù hợp. |
| Tên thiết bị có từ khóa | LIKE hoặc FTS | Với tập lớn, FTS có thể tốt hơn; Unicode/tiếng Việt cần kiểm thử. |
| Ghi chú nhiều từ | FTS nếu tính năng cần | Search index chứa nội dung có thể nhạy cảm; xét privacy/retention. |
| Tìm server ID | Exact lookup, có index/unique phù hợp | NULL khi báo cáo chưa sync. |
| Tìm ngày kiểm tra | Range theo date/instant đúng semantics | Tránh so chuỗi ngày theo locale. |

### 12.1. Không ghép SQL trực tiếp từ input người dùng

~~~sql
-- Dùng bind parameter; đừng nối raw text vào SQL.
SELECT id, title
FROM reports
WHERE owner_id = :owner_id
  AND asset_code = :asset_code;
~~~

Với LIKE, nếu dữ liệu người dùng chứa ký tự **%** hoặc **_**, phải quyết định đó là wildcard hay literal và escape theo cơ chế query phù hợp. Room **@Query** có bind params, nhưng việc tự dựng raw SQL không an toàn vẫn có nguy cơ injection nếu nối input tùy ý.

### 12.2. FTS và tiếng Việt có dấu

SQLite Full-Text Search hỗ trợ tìm nội dung toàn văn theo tokenizer, nhưng không mặc định xử lý tìm kiếm tiếng Việt, dấu, viết hoa và ký tự ghép giống kỳ vọng sản phẩm. Cần test các từ như **“bảo trì”, “bao tri”, “điện”** và quyền riêng tư của dữ liệu index. Nếu không có nhu cầu full-text rõ, **exact match/prefix** có thể đơn giản và ít chi phí bảo trì hơn.

## 13. Cập nhật: tránh ghi đè toàn bộ khi chỉ sửa một trường

Hai màn hình có thể cùng mở báo cáo A. Một màn hình đổi tiêu đề, màn hình kia đổi ghi chú. Nếu cả hai giữ bản sao cũ rồi **UPDATE toàn bộ hàng không kiểm version**, lượt ghi sau có thể ghi đè thay đổi đầu tiên mà không ai biết.

### 13.1. Lost update: ví dụ thời gian

~~~text
T0  Database: report A, title="Kiểm tra ống", note="Cũ", revision=5.
T1  Editor 1 đọc revision=5, sửa title="Kiểm tra đường ống".
T2  Editor 2 đọc revision=5, sửa note="Đã chụp ảnh".
T3  Editor 1 ghi title và revision=6.
T4  Editor 2 ghi cả object cũ với note mới, không kiểm revision.
T5  Title có thể bị trả về "Kiểm tra ống" dù Editor 1 đã lưu.
~~~

Một chiến lược là **optimistic concurrency control**: khi UPDATE, điều kiện **WHERE revision = expectedRevision**. Nếu có 0 hàng bị cập nhật, client biết dữ liệu đã thay đổi hoặc bản ghi không còn ở trạng thái cho phép.

### 13.2. SQL update có điều kiện

~~~sql
UPDATE reports
SET title = :new_title,
    note = :new_note,
    revision = revision + 1,
    updated_at_ms = :now_ms,
    sync_state = 'PENDING'
WHERE id = :report_id
  AND owner_id = :owner_id
  AND revision = :expected_revision
  AND is_deleted = 0;
~~~

**Kết quả:**

- **1 hàng**: update thành công tại revision dự kiến.
- **0 hàng**: không tự xem là “thành công”; cần phân biệt **record không tồn tại, owner sai, bị xóa hoặc revision không khớp**.
- **Nhiều hơn 1 hàng**: không hợp lý nếu id là primary key; phải xem lại schema/query.

Sau khi phát hiện conflict, UI có thể cho người dùng **xem phiên bản mới và hợp nhất**, hoặc thông báo “Dữ liệu đã đổi, tải lại để tránh ghi đè”. Không tự động **last-write-wins** cho nội dung quan trọng mà chưa có chính sách sản phẩm.

### 13.3. Partial update và patch

Nếu người dùng chỉ sửa **title**, có thể dùng update chỉ trường title để giảm khả năng ghi đè note. Tuy nhiên, revision vẫn hữu ích khi việc thay đổi title phụ thuộc một bản ghi có trạng thái khác. **UPDATE một trường** không giải quyết mọi conflict nếu quy tắc nghiệp vụ yêu cầu kiểm trạng thái/revision.

### 13.4. Revision là của domain hay của sync?

**localRevision** nên tăng khi có thay đổi cục bộ đã cam kết. **serverVersion/ETag** phản ánh phiên bản do backend quản lý. Hai số này không nhất thiết bằng nhau; nếu báo cáo chỉnh offline nhiều lần trước khi sync, localRevision có thể tăng mà serverVersion chưa đổi. Thiết kế riêng giúp xử lý conflict và ACK đúng.

## 14. Transaction: lưu báo cáo và outbox phải cùng thành công hoặc cùng thất bại

Người dùng bấm Lưu. Ứng dụng muốn ghi bản nháp mới **và** một operation chờ đồng bộ. Nếu tạo report thành công nhưng insert outbox thất bại, UI có thể báo “đã lưu” nhưng không có việc gì gửi lên server. Nếu ghi outbox trước rồi không lưu report, worker có lệnh trỏ tới dữ liệu không tồn tại.

~~~mermaid
flowchart TD
    SAVE["Người dùng bấm Lưu"] --> VALID["Validate domain và owner"]
    VALID --> TX["Bắt đầu database transaction"]
    TX --> REPORT["INSERT/UPDATE reports với revision"]
    REPORT --> OUTBOX["INSERT outbox operation, same reportID"]
    OUTBOX --> COMMIT{"Commit được không?"}
    COMMIT -- "Có" --> LOCAL["Đã lưu trên thiết bị + có operation"]
    COMMIT -- "Không" --> ROLLBACK["Rollback cả report và outbox"]
    LOCAL --> WORK["Scheduler xử lý outbox sau commit"]
    WORK --> SERVER["Backend xác nhận / đối soát"]
    SERVER --> SYNCED["Đã đồng bộ theo revision"]
~~~

**Transaction** giúp đảm bảo nhiều thay đổi SQL trong cùng database thành một đơn vị nguyên tử theo hợp đồng database. Nó **không** tự tạo transaction xuyên **SQLite + filesystem + HTTP server**. Việc copy ảnh và gửi mạng cần giao thức khác: file staging/reconciliation và outbox.

### 14.1. Cập nhật phản hồi sync đúng revision

Giả sử worker gửi revision **5** nhưng người dùng đã sửa thành **6** trước khi ACK tới. Không thể đặt **sync_state = SYNCED** cho toàn bộ báo cáo theo ACK của revision 5.

~~~sql
UPDATE reports
SET sync_state = 'SYNCED',
    server_id = :server_id
WHERE id = :report_id
  AND owner_id = :owner_id
  AND revision = :acknowledged_revision
  AND is_deleted = 0;
~~~

Nếu row count = **0**, giữ trạng thái pending cho phiên bản mới và vẫn có thể lưu mapping serverID theo giao thức riêng nếu cần. Với nhiều operation liên tiếp, còn phải điều phối **thứ tự update/create/attachment** và ACK theo operationID.

### 14.2. Đừng sửa database từ nhiều nơi không có owner

View, ViewModel, Worker và push callback không nên tự viết SQL theo mỗi cách khác nhau. Dùng một **repository/use case contract** cho lệnh lưu, cập nhật revision, enqueue và xử lý ACK. Điều này làm dễ kiểm thử transaction và giữ cùng chính sách ownership.

## 15. File đính kèm: phối hợp database với filesystem

Ảnh 15 MB không nên tự động lưu như một trường String/BLOB trong mọi hàng báo cáo. Có thể đặt nội dung trong **app-private files** và lưu metadata/tham chiếu trong DB. Nhưng filesystem và SQLite không chia sẻ một transaction đơn giản:

~~~text
1. Người dùng chọn/chụp ảnh.
2. Copy/ghi ảnh vào file tạm app-private.
3. Verify kích thước/checksum/định dạng theo policy.
4. Đưa file tới đường dẫn bền vững bằng thao tác an toàn phù hợp OS.
5. Trong DB transaction, tạo Attachment metadata và outbox upload.
6. Nếu DB thất bại, dọn file mới theo policy.
7. Khi app khởi động, quét/reconcile file mồ côi và metadata thiếu file.
~~~

**Không hứa rename file luôn atomic trên mọi filesystem và giữa mọi thư mục**. Đặt file tạm/canonical trên cùng volume khi cần atomic move, xử lý interruption và xác thực kết quả theo contract OS. Với URI từ Android Photo Picker/iOS PhotosPicker, cần lưu **bản sao có lifetime bền vững** hoặc giữ quyền truy cập theo cách được hệ điều hành hỗ trợ; một URI tạm không phải file offline đã lưu.

### 15.1. Đường dẫn tương đối và an toàn

Lưu **relative_path** dưới thư mục riêng được app quản lý, không tin raw path do người dùng/server gửi. Khi tạo đường dẫn, chống traversal (**../**) và xác thực nó nằm trong root đã cấp quyền. Với file nhạy cảm, xem xét **encryption, file protection, backup policy, access owner** và cleanup theo retention.

### 15.2. Metadata hữu ích

| Trường | Công dụng |
|---|---|
| **id/report_id** | Định danh ảnh và quan hệ. |
| **relative_path** | Tìm file trong vùng riêng app. |
| **mime_type** | Giải mã/kiểm tra loại file, không tin extension đơn thuần. |
| **byte_size** | Giới hạn tải/xuất, theo dõi storage. |
| **content_hash** | Phát hiện file thay đổi/dedupe theo policy. |
| **sort_order** | Người dùng sắp xếp ảnh trong báo cáo. |
| **upload_state** | Chưa gửi/đang gửi/đã gửi/lỗi. |
| **owner_id** hoặc owner qua report | Cô lập theo tài khoản. |

**Hash không thay authorization**; hai ảnh có cùng hash không được tự chia sẻ giữa các tài khoản nếu người dùng không có quyền.

## 16. Android Room: ánh xạ domain sang bảng

**Room** là một lớp truy cập database trên SQLite, hỗ trợ Entity, DAO, query kiểm tra ở thời điểm build, migration và Flow/Paging. Trong app Android, thay vì gọi raw SQL ở mỗi Activity/Composable, nên định nghĩa Entity/DAO trong data layer và cho ViewModel dùng repository.

### 16.1. Entity cho báo cáo

~~~kotlin
import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "reports",
    indices = [
        Index(
            value = [
                "owner_id", "is_deleted", "updated_at_ms", "id"
            ]
        ),
        Index(
            value = [
                "owner_id", "status", "is_deleted", "updated_at_ms"
            ]
        ),
        Index(value = ["owner_id", "asset_code"])
    ]
)
data class ReportEntity(
    @PrimaryKey val id: String,
    @ColumnInfo(name = "owner_id") val ownerID: String,
    @ColumnInfo(name = "asset_code") val assetCode: String,
    val title: String,
    val note: String,
    val status: String,
    @ColumnInfo(name = "sync_state") val syncState: String,
    val revision: Long,
    @ColumnInfo(name = "created_at_ms") val createdAtMs: Long,
    @ColumnInfo(name = "updated_at_ms") val updatedAtMs: Long,
    @ColumnInfo(name = "is_deleted") val isDeleted: Boolean,
    @ColumnInfo(name = "server_id") val serverID: String?
)
~~~

**Đây là persistence model**, không nhất thiết có cùng tên/kiểu với domain. Room sẽ ánh xạ Boolean vào dạng được hỗ trợ trong SQLite. Các giá trị **status/syncState String** giúp ví dụ dễ đọc nhưng dự án thật cần enum converter/validation rõ; **Room annotation không tự tạo mọi CHECK constraint** tương ứng với schema SQL ở mục 7. Nếu muốn các ràng buộc SQLite cụ thể, phải xác minh schema thực tế và migration/DDL của dự án.

### 16.2. Entity ảnh và outbox

~~~kotlin
import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.ForeignKey
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "attachments",
    foreignKeys = [
        ForeignKey(
            entity = ReportEntity::class,
            parentColumns = ["id"],
            childColumns = ["report_id"],
            onDelete = ForeignKey.CASCADE
        )
    ],
    indices = [
        Index(value = ["report_id", "sort_order", "id"])
    ]
)
data class AttachmentEntity(
    @PrimaryKey val id: String,
    @ColumnInfo(name = "report_id") val reportID: String,
    @ColumnInfo(name = "relative_path") val relativePath: String,
    @ColumnInfo(name = "mime_type") val mimeType: String,
    @ColumnInfo(name = "byte_size") val byteSize: Long,
    @ColumnInfo(name = "sort_order") val sortOrder: Int
)

@Entity(
    tableName = "outbox_operations",
    foreignKeys = [
        ForeignKey(
            entity = ReportEntity::class,
            parentColumns = ["id"],
            childColumns = ["report_id"],
            onDelete = ForeignKey.RESTRICT
        )
    ],
    indices = [
        Index(
            value = ["owner_id", "operation_id"],
            unique = true
        ),
        Index(value = ["state", "retry_after_ms", "created_at_ms"]),
        Index(value = ["report_id"])
    ]
)
data class OutboxEntity(
    @PrimaryKey val id: String,
    @ColumnInfo(name = "owner_id") val ownerID: String,
    @ColumnInfo(name = "report_id") val reportID: String,
    @ColumnInfo(name = "operation_id") val operationID: String,
    @ColumnInfo(name = "operation_type") val operationType: String,
    @ColumnInfo(name = "payload_revision") val payloadRevision: Long,
    val state: String,
    @ColumnInfo(name = "attempt_count") val attemptCount: Int,
    @ColumnInfo(name = "retry_after_ms") val retryAfterMs: Long?,
    @ColumnInfo(name = "created_at_ms") val createdAtMs: Long
)
~~~

**Room kiểm tra quan hệ qua @ForeignKey**, đồng thời nên có index phía child cho những cột dùng JOIN/DELETE. Schema ở mục 7 và các Entity này tương đương **về ý tưởng** chứ không phải bản generate SQL byte-for-byte giống nhau. Chỉ chọn một source of truth theo dự án và kiểm tra schema export trước khi viết migration.

### 16.3. Không serialize List<Attachment> vào một cột nếu cần query riêng

Nếu ảnh là bảng con, có thể dùng Room **@Relation** với **@Transaction** để đọc report cùng attachments. Nhưng với Q1 chỉ cần danh sách report, không nên eager-load mọi ảnh. Dùng relationship đúng lúc cho màn chi tiết, tránh N+1 queries trong một danh sách dài.

## 17. Android Room DAO: query dạng projection và Flow

DAO định nghĩa thao tác quan sát, đọc từng bản ghi, cập nhật và insert. **Không trả MutableList rồi cho UI tùy ý mutate**: database mới là nguồn dữ liệu bền vững, còn lệnh update đi qua repository.

~~~kotlin
import androidx.room.ColumnInfo
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

data class ReportSummary(
    val id: String,
    val title: String,
    val status: String,
    val syncState: String,
    val updatedAtMs: Long
)

@Dao
interface ReportDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(report: ReportEntity)

    @Query(
        """
        SELECT id, title, status,
               sync_state AS syncState,
               updated_at_ms AS updatedAtMs
        FROM reports
        WHERE owner_id = :ownerID AND is_deleted = 0
        ORDER BY updated_at_ms DESC, id DESC
        LIMIT :limit
        """
    )
    fun observeRecent(
        ownerID: String,
        limit: Int
    ): Flow<List<ReportSummary>>

    @Query(
        """
        SELECT *
        FROM reports
        WHERE id = :reportID
          AND owner_id = :ownerID
          AND is_deleted = 0
        """
    )
    suspend fun getByID(
        ownerID: String,
        reportID: String
    ): ReportEntity?

    @Query(
        """
        UPDATE reports
        SET title = :newTitle,
            note = :newNote,
            revision = revision + 1,
            updated_at_ms = :nowMs,
            sync_state = 'PENDING'
        WHERE id = :reportID
          AND owner_id = :ownerID
          AND revision = :expectedRevision
          AND is_deleted = 0
        """
    )
    suspend fun updateIfRevisionMatches(
        ownerID: String,
        reportID: String,
        expectedRevision: Long,
        newTitle: String,
        newNote: String,
        nowMs: Long
    ): Int

    @Query(
        """
        SELECT COUNT(*)
        FROM reports
        WHERE owner_id = :ownerID
          AND sync_state != 'SYNCED'
          AND is_deleted = 0
        """
    )
    fun observePendingCount(ownerID: String): Flow<Int>
}
~~~

**Điểm quan trọng:** Room có thể biến truy vấn quan sát thành **Flow** cập nhật khi bảng thay đổi theo invalidation tracking. Điều đó **không** đồng nghĩa Flow tự đồng bộ server hoặc chỉ phát khi đúng một dòng trả về thực sự thay đổi. Với tập dữ liệu lớn, tránh map/collect quá nhiều trong UI; dùng Paging và chia sẻ/lifecycle-aware collection.

### 17.1. Query projection không phải domain mapping

**ReportSummary** là kiểu đọc tối ưu cho danh sách; **ReportEntity** là hàng lưu trữ; **Report domain** có thể có validation và cấu trúc khác. Repository quyết định mapping nào phù hợp, không lấy Room Entity làm state UI một cách máy móc.

### 17.2. Dùng @Transaction cho quan hệ nếu cần nhất quán

Khi đọc report và attachments bằng nhiều query, **@Transaction** ở DAO có thể giúp thao tác đọc nhóm dữ liệu theo chính sách DB. Nhưng **@Transaction** không làm dữ liệu server nhất quán tại một thời điểm, cũng không tự khóa file ảnh trên filesystem.

## 18. Android Room: database và giao dịch lưu nháp

~~~kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        ReportEntity::class,
        AttachmentEntity::class,
        OutboxEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class FieldNotesDatabase : RoomDatabase() {
    abstract fun reportDao(): ReportDao
    abstract fun outboxDao(): OutboxDao
}
~~~

Trong bài, **version 1** biểu thị schema khởi tạo mới minh họa. Khi ứng dụng đã phát hành, **không tự hạ/nâng số version** mà thiếu migration. Cần cấu hình Room database builder, dependency, database name và schema export theo project.

### 18.1. DAO cho outbox

~~~kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query

@Dao
interface OutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(operation: OutboxEntity)

    @Query(
        """
        SELECT *
        FROM outbox_operations
        WHERE state = 'PENDING'
          AND (retry_after_ms IS NULL OR retry_after_ms <= :nowMs)
        ORDER BY created_at_ms ASC, id ASC
        LIMIT :limit
        """
    )
    suspend fun dueOperations(
        nowMs: Long,
        limit: Int
    ): List<OutboxEntity>
}
~~~

**Chú ý bảo mật:** trong ứng dụng đa tài khoản, dueOperations còn cần cách lọc/kiểm tra owner và session khi worker quyết định gửi. Không tự gửi outbox của A bằng token B. Đọc 10 hàng đến hạn không tự đồng nghĩa đã **claim atomically** cho một worker; nếu có nhiều worker, cần **lease/claim transaction** và kiểm trạng thái trước khi gửi.

### 18.2. Transaction tạo báo cáo và outbox

~~~kotlin
import androidx.room.withTransaction
import java.util.UUID

data class NewDraft(
    val ownerID: String,
    val assetCode: String,
    val title: String,
    val note: String
)

class DraftWriter(
    private val database: FieldNotesDatabase
) {
    suspend fun createDraft(input: NewDraft, nowMs: Long): String {
        require(input.ownerID.isNotBlank())
        require(input.assetCode.isNotBlank())
        require(input.title.isNotBlank())

        val reportID = UUID.randomUUID().toString()
        val operationID = UUID.randomUUID().toString()

        val report = ReportEntity(
            id = reportID,
            ownerID = input.ownerID,
            assetCode = input.assetCode,
            title = input.title,
            note = input.note,
            status = "DRAFT",
            syncState = "PENDING",
            revision = 0,
            createdAtMs = nowMs,
            updatedAtMs = nowMs,
            isDeleted = false,
            serverID = null
        )
        val operation = OutboxEntity(
            id = UUID.randomUUID().toString(),
            ownerID = input.ownerID,
            reportID = reportID,
            operationID = operationID,
            operationType = "CREATE_REPORT",
            payloadRevision = 0,
            state = "PENDING",
            attemptCount = 0,
            retryAfterMs = null,
            createdAtMs = nowMs
        )

        database.withTransaction {
            database.reportDao().insert(report)
            database.outboxDao().insert(operation)
        }
        return reportID
    }
}
~~~

**Ý nghĩa:** nếu insert report hoặc outbox ném lỗi, database transaction rollback và **không trả reportID như một kết quả lưu thành công**. Sau commit, một coordinator có thể enqueue WorkManager; nếu enqueue thất bại, operation **đã nằm trong DB** và có thể được quét lại khi app mở hoặc scheduler được phục hồi. Không thực hiện HTTP request **bên trong database.withTransaction**.

### 18.3. Cập nhật có điều kiện và operation mới

~~~kotlin
class StaleReportException : Exception()

suspend fun updateDraftAndEnqueue(
    database: FieldNotesDatabase,
    ownerID: String,
    reportID: String,
    expectedRevision: Long,
    title: String,
    note: String,
    nowMs: Long
) {
    val operation = OutboxEntity(
        id = UUID.randomUUID().toString(),
        ownerID = ownerID,
        reportID = reportID,
        operationID = UUID.randomUUID().toString(),
        operationType = "UPDATE_REPORT",
        payloadRevision = expectedRevision + 1,
        state = "PENDING",
        attemptCount = 0,
        retryAfterMs = null,
        createdAtMs = nowMs
    )

    database.withTransaction {
        val count = database.reportDao().updateIfRevisionMatches(
            ownerID, reportID, expectedRevision, title, note, nowMs
        )
        if (count != 1) throw StaleReportException()
        database.outboxDao().insert(operation)
    }
}
~~~

Đây là ví dụ **một command cập nhật có điều kiện** và tạo một operation. Khi người dùng sửa quá nhanh, sản phẩm có thể **gộp nhiều thay đổi chưa gửi** nếu hợp đồng backend/outbox cho phép; không luôn tạo một HTTP request cho từng ký tự autosave. Mỗi operation phải có **snapshot payload hoặc reference tới revision hợp lệ**, tránh worker đọc revision mới rồi gửi dưới operationID cũ.

### 18.4. Room không thay backend authorization và transaction

Room bảo đảm thao tác cục bộ theo SQLite và ràng buộc Entity/schema; backend vẫn phải kiểm quyền account, conflict/version và idempotency. Database trong sandbox Android **không tự là vùng lưu trữ token bí mật an toàn**; không bỏ access/refresh token vào cùng bảng biên bản.

## 19. Android: Flow, Paging và vòng đời UI

Với một danh sách hiển thị trên Compose, repository có thể phát **Flow<List<ReportSummary>>** hoặc **PagingData<ReportSummary>**. Trong ViewModel, có thể chuyển sang StateFlow bằng **stateIn** theo sharing policy; UI collect theo lifecycle.

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import kotlinx.coroutines.flow.StateFlow

@Composable
fun ReportCountLabel(pending: StateFlow<Int>) {
    val count by pending.collectAsStateWithLifecycle()
    Text("Báo cáo chưa đồng bộ: " + count)
}
~~~

**collectAsStateWithLifecycle** ngừng và bắt đầu quan sát theo lifecycle của owner thích hợp. Khi màn hình được dựng lại, query có thể đăng ký collector mới nhưng không vì thế phải **tạo report hoặc enqueue sync lần nữa**. UI render nên thuần; lệnh ghi bắt đầu từ hành động có chủ đích qua ViewModel/repository.

### 19.1. Tránh N+1 query trên danh sách ảnh

Nếu Q1 trả 20 report, đừng gọi một query attachments riêng cho từng report ngay trong mỗi row Composable mà không có caching/batching. Chỉ tải ảnh khi mở chi tiết, dùng JOIN/projection/batch query phù hợp hoặc danh sách ID trong một query có kiểm soát. Nếu chỉ cần thumbnail, dùng file thumbnail/cache riêng thay vì decode toàn bộ ảnh gốc.

### 19.2. Room invalidation có tính theo bảng

Một Flow dựa trên bảng reports có thể phát lại query khi bảng liên quan bị thay đổi, ngay cả khi thay đổi ở report khác. Có thể dùng **distinctUntilChanged** trên projection, giới hạn số hàng và điều phối phép biến đổi tốn CPU; không giả định Flow là một database change-stream chính xác một event cho mỗi row.

## 20. iOS SwiftData: mô hình khai báo cho dữ liệu cục bộ

Trên iOS, **SwiftData** cung cấp mô hình khai báo với **@Model**, **ModelContainer**, **ModelContext**, **@Query** và **FetchDescriptor**. SwiftData yêu cầu target iOS/macOS tương thích, thường là **iOS 17+** cho các API nền tảng của SwiftData; nếu ứng dụng cần hỗ trợ iOS cũ hơn, **Core Data** hoặc một giải pháp khác có thể phù hợp hơn.

### 20.1. @Model cho một báo cáo

~~~swift
import Foundation
import SwiftData

@Model
final class ReportRecord {
    @Attribute(.unique) var id: String
    var ownerID: String
    var assetCode: String
    var title: String
    var note: String
    var statusCode: String
    var syncStateCode: String
    var revision: Int
    var createdAt: Date
    var updatedAt: Date
    var isDeleted: Bool
    var serverID: String?

    init(
        id: String,
        ownerID: String,
        assetCode: String,
        title: String,
        note: String,
        createdAt: Date
    ) {
        self.id = id
        self.ownerID = ownerID
        self.assetCode = assetCode
        self.title = title
        self.note = note
        self.statusCode = "DRAFT"
        self.syncStateCode = "PENDING"
        self.revision = 0
        self.createdAt = createdAt
        self.updatedAt = createdAt
        self.isDeleted = false
        self.serverID = nil
    }
}
~~~

**Cần phân biệt @Attribute(.unique) với update có điều kiện.** Unique constraint giúp xác định danh tính theo API SwiftData hỗ trợ nhưng **không thay optimistic concurrency check theo revision** hoặc backend idempotency. Trong một số đường ghi, SwiftData có semantics xử lý trùng unique khác kiểu **ABORT** của Room; phải test hành vi target thay vì giả định mọi framework sẽ ném cùng một exception.

### 20.2. Quan hệ báo cáo–ảnh

SwiftData hỗ trợ **@Relationship** và deletion rule theo model, giúp biểu diễn quan hệ giữa ReportRecord và AttachmentRecord. Ví dụ về định hướng mô hình:

~~~swift
import Foundation
import SwiftData

@Model
final class AttachmentRecord {
    @Attribute(.unique) var id: String
    var reportID: String
    var relativePath: String
    var mimeType: String
    var sortOrder: Int

    init(
        id: String,
        reportID: String,
        relativePath: String,
        mimeType: String,
        sortOrder: Int
    ) {
        self.id = id
        self.reportID = reportID
        self.relativePath = relativePath
        self.mimeType = mimeType
        self.sortOrder = sortOrder
    }
}
~~~

**Đây là ví dụ liên kết bằng reportID**, chưa dùng @Relationship. Cần hiểu khác biệt: chỉ có **String reportID** chưa tạo foreign key hoặc cascade delete do SwiftData tự quản lý. Nếu app cần ràng buộc quan hệ trực tiếp, mô hình hóa **@Relationship** và inverse/delete rule theo khả năng SDK; nếu chọn ID tách rời để dễ đồng bộ, repository phải tự đảm bảo referential integrity và cleanup.

### 20.3. Vì sao không nhét ảnh vào @Model dưới dạng Data quá lớn?

Một ảnh gốc hàng chục MB làm tăng chi phí fetch/lưu nếu mô hình tùy tiện đặt toàn bộ bytes trong đối tượng dùng cho danh sách. Có thể chọn **file app-private + metadata model**, hoặc dùng khả năng external storage được framework hỗ trợ khi phù hợp. Dù chọn cách nào, phải có chính sách **file lifetime, backup, quyền riêng tư và cleanup**.

## 21. SwiftData FetchDescriptor: lọc và giới hạn kết quả

Giả sử FieldNotes cần lấy 20 báo cáo gần nhất của tài khoản A. SwiftData có **FetchDescriptor** để mô tả predicate/sort/limit trước khi fetch, thay vì lấy mọi đối tượng rồi lọc trong SwiftUI.

~~~swift
import Foundation
import SwiftData

@MainActor
func loadRecentReports(
    ownerID: String,
    context: ModelContext
) throws -> [ReportRecord] {
    let predicate = #Predicate<ReportRecord> { report in
        report.ownerID == ownerID && report.isDeleted == false
    }
    var descriptor = FetchDescriptor<ReportRecord>(
        predicate: predicate,
        sortBy: [
            SortDescriptor(\ReportRecord.updatedAt, order: .reverse),
            SortDescriptor(\ReportRecord.id, order: .reverse)
        ]
    )
    descriptor.fetchLimit = 20
    return try context.fetch(descriptor)
}
~~~

**Điểm cần nhớ:** ModelContext có actor/thread ownership. Ở đây hàm **@MainActor** dùng một context được quản lý phù hợp trên Main; không gọi vào cùng context từ background thread. Nếu query/map khối lượng lớn, sử dụng actor/context nền theo SwiftData API, chuyển **ID/value DTO** qua actor boundary thay vì chuyển model object không an toàn.

### 21.1. Filter trong SwiftData không thay quyền truy cập server

Predicate **ownerID == owner hiện tại** giúp cô lập truy vấn UI ở thiết bị nhưng không cấp quyền. Server vẫn phải kiểm token/authorization và dữ liệu local phải được cô lập theo account khi logout/đổi tenant.

### 21.2. @Query trong SwiftUI

**@Query** có thể cập nhật view khi dữ liệu trong ModelContainer/ModelContext thay đổi theo cơ chế framework. Tuy nhiên, với **tập lớn**, cần chú ý số lượng object được fetch, predicate, sort và khả năng giới hạn dữ liệu trong phiên bản SDK. Đừng tạo một @Query không lọc rồi render 20.000 báo cáo để mô phỏng phân trang.

~~~swift
import SwiftData
import SwiftUI

struct RecentReportsView: View {
    let ownerID: String
    @Query private var reports: [ReportRecord]

    init(ownerID: String) {
        self.ownerID = ownerID
        let scopedOwner = ownerID
        let predicate = #Predicate<ReportRecord> { report in
            report.ownerID == scopedOwner && report.isDeleted == false
        }
        _reports = Query(
            filter: predicate,
            sort: [
                SortDescriptor(
                    \ReportRecord.updatedAt, order: .reverse
                ),
                SortDescriptor(
                    \ReportRecord.id, order: .reverse
                )
            ]
        )
    }

    var body: some View {
        List {
            ForEach(reports) { report in
                Text(report.title)
            }
        }
    }
}
~~~

**Giới hạn:** ví dụ này gắn **predicate theo owner ngay tại nguồn truy vấn**, thay vì fetch mọi report rồi lọc trong View. Nhưng một @Query như trên vẫn có thể trả **tất cả báo cáo phù hợp** và không thay phân trang có giới hạn cho dữ liệu lớn; với khối lượng lớn dùng FetchDescriptor/repository có paging. Khi owner thay đổi, cần tái tạo query với owner mới theo vòng đời/identity phù hợp; không giữ dữ liệu A trong một view của B.

### 21.3. Index trong SwiftData

Khả năng biểu diễn index/unique constraint của SwiftData thay đổi theo SDK và phiên bản OS. Không mặc định Entity/SortDescriptor tự tạo đúng compound index như SQL mục 8. Với truy vấn phức tạp, search index hoặc migration có ràng buộc rất cụ thể, cân nhắc **Core Data hoặc SQLite layer** phù hợp và đối chiếu các API indexing hiện có của target.

## 22. SwiftData: cập nhật ModelContext và giới hạn của revision check

Mô hình ORM thường cho phép sửa property rồi gọi **save()**:

~~~swift
import Foundation
import SwiftData

enum EditorError: Error {
    case staleRevision
}

@MainActor
func editTitleInCurrentContext(
    report: ReportRecord,
    newTitle: String,
    expectedRevision: Int,
    context: ModelContext
) throws {
    guard report.revision == expectedRevision else {
        throw EditorError.staleRevision
    }
    report.title = newTitle
    report.revision += 1
    report.updatedAt = Date()
    report.syncStateCode = "PENDING"
    try context.save()
}
~~~

**Đây mới chỉ là kiểm tra revision trong context hiện tại**. Nếu một ModelContext/actor khác đã ghi revision mới nhưng context này đang giữ object cũ, kiểm tra property **không tương đương câu SQL có WHERE revision = expectedRevision**. Trong ứng dụng nhiều editor/process, cần chiến lược merge/conflict tương ứng với SwiftData/Core Data, kiểm tra sau fetch/reload, transaction hoặc tầng truy cập có khả năng conditional update thực sự. Không gọi mã trên là bảo đảm compare-and-swap toàn cục.

### 22.1. Một context có thể chứa nhiều thay đổi đang chờ

**context.save()** xử lý các thay đổi trong context theo framework; nếu không thiết kế boundary rõ, nút lưu một báo cáo có thể vô tình commit các object khác đã được chỉnh trong cùng context. Trong application/service layer, định nghĩa phạm vi edit/session, kiểm tra validation và xử lý save error, đừng đặt mọi logic vào body của SwiftUI View.

### 22.2. Domain snapshot và giao diện editor

Đừng đưa trực tiếp một @Model mutable cho nhiều màn hình sửa đồng thời nếu không có policy ownership. Có thể tạo một **EditorDraft** (value type) với id, baseRevision, các field đang chỉnh; khi người dùng bấm Lưu, use case load bản hiện tại, kiểm version/merge và commit. Mô hình này giúp giữ raw text/selection riêng với bản ghi persistent.

## 23. Core Data cho iOS cũ hơn hoặc bài toán quản lý mô hình phức tạp

**Core Data** cung cấp **NSManagedObjectModel, NSPersistentContainer, NSManagedObjectContext, NSFetchRequest, quan hệ, validation và migration**. Nó không đơn giản là một wrapper SQLite: Core Data có object graph, context và persistent store coordinator, có thể dùng loại persistent store phù hợp.

### 23.1. FetchRequest theo owner với sort và limit

~~~swift
import CoreData
import Foundation

func fetchRecentCoreDataReports(
    context: NSManagedObjectContext,
    ownerID: String
) throws -> [NSManagedObject] {
    let request = NSFetchRequest<NSManagedObject>(
        entityName: "Report"
    )
    request.predicate = NSPredicate(
        format: "ownerID == %@ AND isDeleted == NO",
        ownerID
    )
    request.sortDescriptors = [
        NSSortDescriptor(key: "updatedAt", ascending: false),
        NSSortDescriptor(key: "id", ascending: false)
    ]
    request.fetchLimit = 20

    // Gọi trên queue phù hợp với context; xem mục bên dưới.
    return try context.fetch(request)
}
~~~

**Giả định:** entity **Report**, attributes ownerID/isDeleted/updatedAt/id phải tồn tại trong **.xcdatamodeld**. Ví dụ này chỉ tách logic fetch; caller phải chạy nó qua **context.perform** hoặc trên đúng queue confinement của context. Không tự ý dùng cùng một NSManagedObjectContext trên thread khác chỉ vì hàm trả về được gọi từ coroutine/Task.

### 23.2. Context và concurrency

Với Core Data, dùng **viewContext** cho UI theo chính sách và **newBackgroundContext/performBackgroundTask** khi xử lý lượng dữ liệu lớn. Không truyền NSManagedObject tự do giữa các context/thread; chuyển **NSManagedObjectID hoặc value DTO** rồi fetch object tương ứng trong context đích.

### 23.3. Conflict và merge policy

Core Data có các **merge policy** khác nhau để xử lý thay đổi từ nhiều context. Chọn **object trump/store trump/error merge** không phải quyết định chỉ dựa vào “cái nào ít code”: phải gắn với nghiệp vụ FieldNotes. Nếu ảnh hoặc biên bản là dữ liệu kiểm toán, không mặc định “lượt ghi cuối thắng” để bỏ thay đổi khác. Với sửa offline và server sync, vẫn cần **server revision/ETag** và merge policy ở tầng nghiệp vụ.

## 24. Room, SwiftData, Core Data và SQLite trực tiếp: chọn theo yêu cầu

| Nhu cầu | Room (Android) | SwiftData (iOS mới) | Core Data (iOS) | SQLite trực tiếp |
|---|---|---|---|---|
| Model/table khai báo | Entity/DAO | @Model | Model/NSManagedObject | SQL/mapper tự thiết kế |
| Reactive UI | Flow/Paging | @Query, model observation | FetchedResults/notifications | Tự quản observer |
| Quan hệ | ForeignKey/@Relation | @Relationship | Relationships/inverse | Foreign key/JOIN |
| Transaction | RoomDatabase.withTransaction | ModelContext save/transaction theo SDK | Context save, persistent store transactions | BEGIN/COMMIT/ROLLBACK |
| Index/query tuning | Annotation/SQLite plan | Phụ thuộc SDK/index support | Fetch/model/index options | Toàn quyền SQL/index |
| Migration | Manual/auto migration + schema export | Versioned schemas/migration plan | Model versioning/lightweight/custom migration | Tự viết migration |
| Constraint mạnh | Theo schema Room/SQLite và validation | Theo khả năng framework | Model validation/uniqueness/merge | SQL CHECK/UNIQUE/FK |
| Cần hỗ trợ OS cũ | Theo Room/minSdk tương thích | iOS 17+ cho SwiftData | Hỗ trợ nhiều iOS trước đó | Theo thư viện/platform |

**Không có lựa chọn luôn tốt nhất.** Nếu app Android chủ yếu cần query offline quan hệ, Room thường phù hợp. Nếu app iOS target mới và mô hình đủ đơn giản, SwiftData có thể giảm mã. Với Core Data hiện hữu, không nhất thiết chuyển sang SwiftData chỉ vì API mới. Nếu cần SQL cực cụ thể/đồng bộ đa nền tảng phức tạp, một SQLite layer được quản lý nghiêm túc có thể có lý do, nhưng chi phí migration và thread safety tăng.

### 24.1. Tránh suy luận khả năng framework từ một snippet

Ví dụ SwiftData trong bài minh họa entity/fetch/observation, không đưa ra một API SQL compare-and-swap tương đương Room. Ví dụ Room minh họa transaction/DAO, không giải quyết file transaction. Mỗi framework cần được đối chiếu với **version, iOS deployment target, Android minSdk và thư viện thực tế** của dự án.

## 25. Migration: mô hình dữ liệu phải thay đổi mà không làm mất bản nháp

Ứng dụng đã được phát hành có database thật của người dùng. Khi thêm **priority**, đổi kiểu trạng thái, chuẩn hóa attachments hoặc đưa outbox vào bảng riêng, **không được xóa database và tạo lại chỉ để hết lỗi schema**. Migration là một phần của hợp đồng dữ liệu.

### 25.1. Những thay đổi schema thường gặp

| Thay đổi | Rủi ro | Chiến lược |
|---|---|---|
| Thêm cột nullable | Tương đối ít rủi ro | ALTER TABLE phù hợp, kiểm mặc định/đọc object cũ. |
| Thêm cột NOT NULL | Dữ liệu cũ chưa có giá trị | Có DEFAULT/backfill rồi áp ràng buộc. |
| Đổi tên cột/bảng | Query cũ và mapping không khớp | Migration theo API/SQLite version, test dữ liệu thực. |
| Tách một JSON blob ra nhiều bảng | Mất dữ liệu/quan hệ nếu parse sai | Data migration có mapping, kiểm record count/foreign keys. |
| Thay enum/status | Giá trị cũ không còn hợp lệ | Map trạng thái cũ, giữ nghĩa nghiệp vụ; xử lý unknown. |
| Thêm UNIQUE | Dữ liệu lịch sử có thể trùng | Phát hiện/gỡ conflict trước khi tạo index. |
| Thay kiểu thời điểm | Lệch timezone/precision | Quy định conversion và test nhiều vùng giờ. |
| Thay khóa primary key | Mất quan hệ attachments/outbox | Kế hoạch chuyển FK/mapping; ưu tiên giữ localID ổn định. |
| Mã hóa database/tệp | Khóa/backup/restore có thể không tương thích | Migration an toàn, thử đủ lỗi và rollback/recovery. |

### 25.2. Room: ví dụ migration có kiểm soát

Giả sử ứng dụng đang ở **schema version 1**; version 2 thêm cột **priority** nguyên không âm, mặc định 0. Với cách dùng Room/SupportSQLiteDatabase tương ứng:

~~~kotlin
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_1_2 = object : Migration(1, 2) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            """
            ALTER TABLE reports
            ADD COLUMN priority INTEGER NOT NULL DEFAULT 0
            """
        )
    }
}
~~~

**Giới hạn đoạn mã:** phải cập nhật **ReportEntity** có trường **priority**, đổi **@Database(version = 2)** và đăng ký **addMigrations(MIGRATION_1_2)** trong database builder; nếu không, schema mong đợi và schema thực không khớp. Signature của Migration có thể khác trong các cấu hình Room/SQLite driver đời mới; cần đối chiếu phiên bản dự án. Không dùng fallbackToDestructiveMigration cho dữ liệu người dùng quan trọng chỉ để vượt lỗi.

### 25.3. Export schema và migration test

Room có thể **export schema JSON** để lưu lịch sử phiên bản và hỗ trợ kiểm thử migration. Khi một ứng dụng đi từ version 1 lên version 4, cần bảo đảm có đường migration hợp lệ cho người dùng thực đang ở version 1, 2 và 3; không chỉ test cài mới version 4.

Một migration test quan trọng:

~~~text
Schema v1:
  reports có id r-001, title có dấu tiếng Việt, revision=3
  attachments có 2 hàng trỏ r-001
  outbox có operation đang chờ r-001

Sau mở app với schema v2:
  report r-001 vẫn tồn tại, priority=0
  revision=3 không bị reset
  2 attachments và outbox còn đúng quan hệ
  truy vấn Q1/Q4 vẫn trả đúng
  PRAGMA foreign_key_check không báo lỗi
~~~

Nếu migration được làm bằng cách dựng bảng mới rồi copy data, phải kiểm cả **index, constraints, triggers, foreign keys, outbox identity, timestamp**. Tăng schema version mà không test khối dữ liệu có dấu/nullable/đã xóa có thể gây lỗi chỉ xuất hiện trên thiết bị đã dùng lâu.

### 25.4. SwiftData và Core Data migration

SwiftData có các cơ chế **VersionedSchema/SchemaMigrationPlan** trong những phiên bản hỗ trợ; Core Data có **model versioning, lightweight migration** và custom migration khi cần. Những thay đổi đơn giản có thể nhẹ nhàng hơn so với biến đổi quan hệ lớn, nhưng **không tự bảo đảm mọi migration đều tự động và không mất dữ liệu**.

Với dữ liệu ngoài ORM như ảnh/file path, migration database phải đi kèm kế hoạch **đổi đường dẫn, kiểm file tồn tại và rollback/recovery**. Khi chuyển từ Core Data sang SwiftData, coi đây là một dự án chuyển đổi dữ liệu có kiểm thử, không phải chỉ đổi import.

## 26. Đồng bộ ngoại tuyến: local revision, server version và conflict

FieldNotes cần thao tác khi mạng yếu: user có thể chỉnh báo cáo nhiều lần trước khi server nhận. Một mô hình dữ liệu tốt phải đủ thông tin cho **outbox, xác nhận đồng bộ, phát hiện conflict và hợp nhất**.

| Trường hoặc khái niệm | Ý nghĩa |
|---|---|
| **localRevision** | Tăng mỗi khi bản ghi cục bộ được commit. |
| **baseServerVersion** | Version server mà lần edit cục bộ dựa trên. |
| **serverVersion/ETag** | Giá trị do backend cấp để kiểm optimistic concurrency. |
| **operationID** | Identity bền vững cho một lệnh gửi/retry. |
| **payloadRevision** | Revision cục bộ mà operation định gửi. |
| **syncState** | Pending, Sending, AwaitingConfirmation, Synced, Conflict/NeedsAction. |
| **lastErrorCode** | Mã lỗi an toàn cho retry/UX, không chứa payload/token. |
| **retryAfter** | Thời điểm được phép thử tiếp theo theo policy. |

### 26.1. ACK của revision cũ không được xác nhận revision mới

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant D as Local database
    participant W as Sync worker
    participant S as Server
    U->>D: Lưu revision 5
    D-->>W: Outbox op-R5
    W->>S: Gửi payload revision 5
    U->>D: Sửa tiếp, commit revision 6
    S-->>W: ACK operation revision 5
    W->>D: Update có điều kiện revision=5
    Note over D: Dữ liệu hiện tại là revision 6, không mark Synced
    D-->>W: ACK được lưu cho op-R5, revision 6 vẫn Pending
~~~

Worker có thể **đánh dấu operation R5 đã hoàn thành** mà không đánh dấu **Report R6 đã đồng bộ**. Hai trạng thái đó khác nhau. Nếu server trả serverReportID cho lần Create R5, repo cần lưu mapping ID theo contract, nhưng không được lấy một ACK cũ ghi đè nội dung R6.

### 26.2. Conflict từ server

Giả sử report trên máy có **baseServerVersion = 12**, còn server đã lên **version 13** do người dùng khác sửa. Một PUT với điều kiện **If-Match: 12** có thể nhận HTTP **412 Precondition Failed** hoặc trạng thái conflict tương ứng hợp đồng. Lựa chọn:

- **Cho người dùng xem khác biệt** và chọn/merge.
- **Field-level merge** nếu những trường độc lập có quy tắc an toàn.
- **Giữ cả hai phiên bản** nếu dữ liệu kiểm toán quan trọng.
- **Server wins/client wins** chỉ nếu được policy chấp nhận và không mất thông tin cần lưu.

Không tự xóa bản nháp cục bộ ngay khi backend trả conflict. Giữ đủ dữ liệu để người dùng giải quyết, tuân theo retention và quyền tài khoản.

### 26.3. Tombstone và xóa đồng bộ

Một bản ghi bị user xóa khi offline cần **tombstone** hoặc lệnh delete có danh tính. Nếu xóa vật lý ngay, server có thể không biết phải xóa bản ghi nào; trong khi outbox còn trỏ đến report sẽ bị vi phạm FK. Sau server xác nhận và hết yêu cầu retention/retry, có thể cleanup vật lý theo policy. Nếu sản phẩm có yêu cầu xóa dữ liệu nhạy cảm ngay, thiết kế bảo mật và đồng bộ phải giải quyết riêng thay vì giữ plaintext vô hạn.

### 26.4. Không phụ thuộc duy nhất đồng hồ thiết bị

Điện thoại có thể chạy sai giờ hoặc đổi múi giờ. **updatedAtEpochMs** hữu ích cho sort UI, nhưng không nên là bằng chứng duy nhất quyết định “bản nào mới nhất” giữa client và server. Dùng **revision, ETag, server-assigned sequence** hoặc protocol tương ứng; timestamp chỉ là metadata hỗ trợ.

## 27. Ownership và phiên: không đọc dữ liệu của A trong tài khoản B

Việc lưu trữ cục bộ thường nằm trong sandbox của **một ứng dụng**, không mặc định phân tách theo người dùng server. Khi nhân viên A đăng xuất và B đăng nhập trên cùng máy, dữ liệu của A vẫn có thể tồn tại trong database nếu không có policy xử lý.

### 27.1. Một DB nhiều owner hay một DB mỗi account?

| Chiến lược | Lợi ích | Rủi ro/chi phí |
|---|---|---|
| **Một database, bảng có ownerID** | Chia sẻ schema, dễ quản lý migration và tổng dung lượng | Mọi query phải lọc owner; rủi ro vô tình hiển thị A cho B. |
| **Database riêng theo account** | Cô lập ở mức tệp/cấu hình dễ hình dung hơn | Quản lý nhiều DB, lifecycle, backup, key và migration phức tạp. |
| **Mô hình lai** | Có thể tách cache nhạy cảm và metadata dùng chung | Dễ tạo trạng thái không nhất quán nếu không có quy ước. |

**Không có chiến lược luôn đúng.** Chọn dựa trên số tài khoản một thiết bị, yêu cầu bảo mật, dung lượng, khả năng mã hóa và UX offline. Dù một DB theo owner, **server vẫn phải kiểm quyền truy cập thực tế**.

### 27.2. Query và command phải có owner

Thay vì **getReport(id)** chung chung, dùng **getReport(ownerID, id)** hoặc context session đã xác thực/được xác minh. Với worker, không tự đọc outbox của A rồi lấy access token B chỉ vì B là người đăng nhập hiện tại. Pending outbox và ảnh nhạy cảm cần được cô lập theo account hoặc đưa vào trạng thái đợi đúng owner.

### 27.3. Đăng xuất, xóa cache và giữ nháp

**Logout** không tự đồng nghĩa mọi bản nháp chưa gửi phải bị xóa; đây là chính sách sản phẩm và riêng tư. Tối thiểu:

1. Vô hiệu collector/request cũ theo owner và session generation.
2. Không hiển thị hoặc sync dữ liệu A trong phiên B.
3. Xác định rõ giữ, mã hóa, xuất hoặc xóa bản nháp chưa đồng bộ của A.
4. Dọn cache/files theo retention và privacy policy.
5. Không để key/secret của A nằm chung plaintext trong bảng báo cáo.

## 28. Bảo mật, sao lưu và quyền truy cập đối với local database

### 28.1. Sandbox không đồng nghĩa database được mã hóa sẵn

Ứng dụng Android/iOS có sandbox và các cơ chế bảo vệ dữ liệu theo OS, nhưng **Room/SQLite không tự mã hóa nội dung database chỉ vì bạn tạo Entity**. Nếu dữ liệu biên bản nhạy cảm, đánh giá **mã hóa cấp tệp/database, khóa từ Keystore/Keychain, backup exclusion, file protection, quyền truy cập và chính sách chia sẻ**. Không tự triển khai thuật toán mã hóa tùy tiện hoặc gắn access token vào DB để “giúp đồng bộ nhanh”.

### 28.2. Keychain/Keystore dành cho khóa hoặc credential

Refresh token và khóa bảo vệ database thường thuộc hệ thống lưu trữ secret an toàn phù hợp với OS, không phải một cột plaintext trong reports. Nếu mã hóa DB bằng key trong Keystore/Keychain, phải thiết kế **khóa không khả dụng khi máy khóa, key rotation, backup/restore và reauthentication**; một bản backup ciphertext không tự mang theo khả năng giải mã trên thiết bị khác.

### 28.3. Ảnh và file protection

Ảnh chứng minh có thể chứa biển số, vị trí công trình hoặc thông tin cá nhân. Lưu file trong vùng riêng app, xác định file protection/accessibility theo iOS và giải pháp Android phù hợp, kiểm tra ảnh thu được từ picker có thực sự được copy bền vững. **Không log đường dẫn đầy đủ/tọa độ/file bytes** khi một thao tác thất bại.

### 28.4. Backup/restore và dữ liệu chưa đồng bộ

Backup có thể giúp khôi phục nháp nhưng cũng có rủi ro lộ dữ liệu hoặc **khôi phục DB có operationID cũ mà token/khóa không còn dùng được**. Cần định nghĩa:

- Dữ liệu nào được phép backup (bản nháp, ảnh, outbox, cache?).
- Dữ liệu nào phải exclude (token/secret, cache nhạy cảm theo policy).
- Khi restore sang thiết bị mới có cần reauth/đối soát operation không.
- Nếu hai thiết bị cùng phục hồi một outbox, backend chống trùng/đối soát thế nào.
- Người dùng được thông báo ra sao khi dữ liệu khôi phục chưa thể sync.

**Không tự báo “Đã đồng bộ” sau restore** chỉ vì DB cũ có một cột sync_state; cần kiểm tra account/server theo hợp đồng hiện hành khi cần.

### 28.5. Xóa dữ liệu và retention

Phân biệt **soft delete**, **hard delete**, xóa cache, xóa local file và yêu cầu server delete. Xóa metadata không tự xóa mọi bản sao ảnh, backup hoặc bản ghi server; không hứa xóa vật lý tuyệt đối chỉ với một SQL DELETE. Thiết kế cleanup có kiểm tra ràng buộc và chính sách giữ hồ sơ.

## 29. Performance và quản lý kết nối SQLite

### 29.1. Không chạy truy vấn/giải mã ảnh nặng trên UI thread

Trên Android, Room suspend DAO giúp thực hiện truy cập database theo cơ chế phù hợp; các đoạn I/O blocking tự viết nên chạy ngoài main thread. Trên iOS, ModelContext/NSManagedObjectContext có actor/queue ownership; tránh fetch/mapping lớn trực tiếp trong body view hoặc chặn main thread. Tối ưu quan sát dựa trên **khối lượng công việc thật**.

### 29.2. Transaction ngắn, không giữ lock qua network

SQLite với Write-Ahead Logging (**WAL**) có thể cải thiện đồng thời đọc/ghi trong các điều kiện phù hợp, nhưng **không cho phép tùy ý nhiều writer đồng thời trên cùng một database**. Transaction nên chứa **đọc/ghi SQL và kiểm invariant cần thiết**, không chứa một upload mạng mất 30 giây.

### 29.3. Batch write và debounce autosave

Nếu editor tự ghi database mỗi lần người dùng gõ ký tự, có thể tạo nhiều revision/outbox operation và làm hao pin. Cân nhắc **debounce, explicit save, batching và revision policy**. Nhưng debounce không bảo đảm dữ liệu đã được lưu bền vững trước khi app bị kill. UI chỉ nên báo “Đã lưu” sau transaction thành công, không phải sau một timer được đặt lịch.

### 29.4. Hạn chế dữ liệu trả về

- Dùng projection và LIMIT/Paging thay vì SELECT * cho danh sách.
- Chọn index theo query plan và workload.
- Không decode ảnh gốc vào RAM cho mỗi row danh sách; dùng thumbnails/caching.
- Chỉ load attachment khi cần chi tiết hoặc preview được hiển thị.
- Tránh làm nhiều query giống nhau từ các Composable/SwiftUI subview.
- Nếu cần thống kê lớn, cân nhắc aggregate query/cache có policy cập nhật rõ.

### 29.5. Dung lượng lưu trữ và dọn rác

Ứng dụng cần quan tâm **storage full**, ảnh orphan, outbox hoàn thành, báo cáo đã hết retention và database WAL/cache. SQLite vacuum/checkpoint hoặc cơ chế bảo trì phù hợp không nên chạy tùy tiện mỗi lần mở màn hình; chúng có thể tốn I/O và pin. Đo kích thước DB, file ảnh và thời gian truy vấn trước khi đặt job dọn dẹp.

## 30. Không nhầm tính nhất quán cục bộ với tính nhất quán phân tán

| Điều muốn bảo đảm | Cơ chế phù hợp | Điều vẫn chưa được bảo đảm |
|---|---|---|
| Báo cáo và outbox cùng được ghi | SQLite/Room transaction hoặc tương đương | Ảnh file và backend đã được cập nhật. |
| Hai editor không ghi đè không biết | Revision CAS/conflict handling | Server chắc chắn không đổi giữa lúc gửi. |
| Không có attachment metadata mồ côi | Foreign key/relationship và validation | File trên filesystem luôn tồn tại. |
| Worker không lấy một op hai lần cùng lúc | Claim/lease transaction có kiểm soát | HTTP request chỉ được server xử lý đúng một lần. |
| Retry cùng operationID không tạo bản ghi trùng | Server idempotency/reconciliation | Mạng luôn trả response đúng lúc. |
| Query danh sách theo đúng tài khoản | Owner scope trong repository + data policy | Backend không bị gọi trái quyền nếu token không hợp lệ. |
| Data tồn tại sau process death | Commit DB/file bền vững và restore path | Backup/new-device migration luôn giải mã được. |

Khi code review, đặt câu hỏi **bằng chứng xác nhận trạng thái đến từ đâu?** Một Spinner dừng không có nghĩa DB đã commit; một Worker được enqueue không có nghĩa server đã nhận; một access token hợp lệ không có nghĩa người dùng được quyền xem mọi report lưu trên máy.

## 31. Ma trận kiểm thử mô hình dữ liệu và hành vi cập nhật

Kiểm thử cần chứng minh **đúng dữ liệu, đúng account, đúng thời điểm và không mất cập nhật**. Chỉ test INSERT rồi SELECT một hàng là chưa đủ.

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| **D01 — Primary key** | Thêm hai report cùng localID | Database không tạo hai hàng khác nhau với cùng primary key. |
| **D02 — Owner scope** | Owner A và B đều có report | Query A không trả dữ liệu của B. |
| **D03 — Mã số 0 đầu** | Lưu assetCode **00017A** | Giữ đúng chuỗi, không parse thành số nguyên. |
| **D04 — Unicode** | Lưu tiêu đề **Kiểm tra đường ống** | Đọc lại đúng dấu tiếng Việt. |
| **D05 — Null server ID** | Tạo report offline chưa có serverReportID | LocalID hợp lệ, serverID được để NULL. |
| **D06 — Constraint** | Revision âm hoặc trạng thái lạ | Domain/database áp ràng buộc đúng theo schema được chọn. |
| **D07 — Foreign key** | Thêm attachment trỏ report không tồn tại | Bị từ chối hoặc được xử lý theo mô hình không có FK đã định nghĩa. |
| **D08 — Attachment order** | Một report có 3 ảnh với sortOrder khác nhau | Query Q5 trả thứ tự rõ ràng, có ID tie-breaker. |
| **D09 — Unique operation** | Hai insert cùng ownerID/operationID | Không tạo hai outbox entry độc lập. |
| **D10 — Q1 sort** | Hai report có cùng updatedAt | Thứ tự ổn định theo updatedAt và ID. |
| **D11 — Q1 limit** | 100 report, page size 20 | Trả tối đa 20 hàng phù hợp, không load toàn bộ ảnh/notes. |
| **D12 — Q2 filter** | DRAFT/SUBMITTED/ARCHIVED xen kẽ | Predicate phân biệt đúng status nghiệp vụ. |
| **D13 — Q3 exact** | Tìm assetCode có 0 đầu | Match chính xác theo owner/policy. |
| **D14 — Q4 detail** | Mở đúng localReportID | Không lẫn serverID và không lộ report owner khác. |
| **D15 — Projection** | Danh sách report có note rất dài | Query summary không đọc/copy field không cần thiết. |
| **D16 — Index plan** | Chạy EXPLAIN cho Q1 trên dữ liệu phù hợp | Kiểm được plan/sort, không khẳng định hiệu năng chỉ từ index tồn tại. |
| **D17 — Keyset** | Tải page 2 theo cặp cursor | Không nhầm thời điểm bằng nhau; thứ tự theo sort contract. |
| **D18 — Paging mutation** | Một report được cập nhật giữa các trang | UI/invalidation/snapshot policy xử lý thay đổi có thể xảy ra. |
| **D19 — Search wildcard** | Người dùng tìm chuỗi chứa % hoặc _ | Escape/bind đúng theo nghĩa literal hoặc wildcard đã công bố. |
| **D20 — FTS tiếng Việt** | Tìm từ có/không dấu | Hành vi tokenizer được kiểm chứng, không giả định tự hỗ trợ hoàn hảo. |
| **D21 — CAS thành công** | Update r-001 từ revision 3 | Row count = 1, revision thành 4. |
| **D22 — CAS conflict** | Hai editor đều đọc revision 3 | Chỉ lượt đầu thành công, lượt sau nhận stale/conflict. |
| **D23 — Atomic save** | Insert outbox thất bại sau insert report | Transaction rollback cả hai thay đổi. |
| **D24 — Outbox due** | Có retryAfter trong tương lai | Worker chỉ lấy operation đến hạn theo policy. |
| **D25 — Worker claim** | Hai worker cùng lấy hàng chờ | Có claim/lease để không xử lý vô kiểm soát; backend vẫn cần idempotency. |
| **D26 — Late ACK** | Worker ACK revision 4 khi local đã là 5 | Không mark revision 5 SYNCED. |
| **D27 — Server conflict** | baseServerVersion cũ | Giữ dữ liệu local và đưa vào conflict flow thay vì ghi đè âm thầm. |
| **D28 — Soft delete** | Xóa report offline | Có tombstone/outbox đúng, không mất operation cần gửi. |
| **D29 — Hard delete** | Xóa vật lý sau khi đủ điều kiện | Foreign key, attachments và outbox được cleanup theo policy. |
| **D30 — Image staging** | Copy file thành công nhưng DB insert lỗi | Có cleanup/reconciliation file mồ côi. |
| **D31 — Missing file** | DB có attachment nhưng file bị mất | UI báo lỗi có kiểm soát và tránh crash/decode vô hạn. |
| **D32 — Room Flow** | Thay đổi bảng reports | Observer nhận dữ liệu mới, không gửi HTTP tự động từ render. |
| **D33 — Room transaction** | Hủy coroutine khi đang lưu | Không báo thành công nếu transaction chưa commit; DB giữ tính nhất quán. |
| **D34 — SwiftData context** | Dùng context sai actor/queue | App thiết kế đúng confinement, không chia sẻ mutable model bừa bãi. |
| **D35 — Core Data merge** | Hai context cùng sửa một report | Merge/conflict policy được kiểm tra, không mặc định last-write-wins. |
| **D36 — Migration v1→v2** | DB cũ có report, ảnh, outbox | Cột mới đúng default, dữ liệu/quan hệ còn nguyên. |
| **D37 — Skip-version migration** | App nâng từ v1 lên v3/v4 | Có migration path đầy đủ, không destructive fallback. |
| **D38 — Process death** | Đã commit bản nháp, app bị kill | Đọc lại report/outbox sau restart. |
| **D39 — Account switch** | A logout, B login khi collector A còn sống | Không render/sync dữ liệu A trong phiên B. |
| **D40 — Storage/privacy** | DB/ảnh/token trên thiết bị backup/restore | Token không nằm trong reports, encryption/backup policy hoạt động như thiết kế. |
| **D41 — Storage full** | DB/file không ghi được do hết dung lượng | Lỗi rõ, không nói Đã lưu, dữ liệu đang nhập được xử lý theo policy. |
| **D42 — Multiwindow** | Hai editor trên tablet cùng sửa report | CAS/merge ngăn mất cập nhật, UI báo conflict hữu ích. |

### 31.1. Các tầng test tương ứng

| Tầng | Công cụ/cách thực hiện | Kiểm tra chủ yếu |
|---|---|---|
| **Unit/domain** | Fake repository, validator, deterministic data | Invariant, owner, revision, conflict logic. |
| **Room integration** | DB thử nghiệm, DAO tests, MigrationTestHelper | SQL query, transaction, schema/constraints, migration. |
| **SQLite plan/performance** | EXPLAIN QUERY PLAN, dữ liệu giả lớn trên thiết bị | Index scan/sort, p95 latency, footprint. |
| **SwiftData/Core Data integration** | XCTest, ModelContainer/test persistent store | Predicate, relationships, context/save/migration. |
| **UI instrumentation** | Compose UI Test/XCUITest | State, paging, error, focus, không lặp command. |
| **File/lifecycle test** | Thiết bị/emulator, file storage và process death | Ảnh tồn tại, orphan cleanup, dữ liệu bền vững. |
| **Sync/backend contract** | Fake server có idempotency và version | ACK, retry, conflict, account authorization. |

### 31.2. Dữ liệu thử có dấu và trạng thái biên

Thêm các giá trị: mã **00017A**, tiêu đề **“Kiểm tra đường ống”**, note trống, note dài, cùng timestamp, isDeleted=true, serverID=null, outbox retryAfter null, attachment có tệp lớn, owner A/B, revision cũ. Nếu chỉ test dữ liệu ASCII ngắn, nhiều lỗi localization/paging/storage chưa xuất hiện.

### 31.3. Không dùng kiểm thử migration như một lệnh xóa và tạo database mới

Một migration test đúng bắt đầu từ **schema cũ với dữ liệu thật giả lập** rồi nâng version và đọc lại. Test cài mới ở schema mới chỉ xác minh quá trình tạo bảng, **không** kiểm việc bảo toàn dữ liệu người dùng khi update ứng dụng.

## 32. Kịch bản Gherkin nghiệm thu

~~~gherkin
Feature: Mô hình cục bộ hỗ trợ truy vấn và cập nhật an toàn

  Scenario: Liệt kê báo cáo của đúng tài khoản
    Given cơ sở dữ liệu có báo cáo thuộc tài khoản A và B
    And cả hai tài khoản đều có bản ghi mới cập nhật
    When kỹ thuật viên A mở danh sách báo cáo
    Then ứng dụng chỉ trả các báo cáo của A chưa bị xóa
    And sắp xếp theo updatedAt giảm dần và ID để phá hòa
    And chỉ tải số hàng cần cho trang hiện tại

  Scenario: Mã tài sản có số 0 đầu
    Given một biên bản có mã tài sản "00017A"
    When ứng dụng lưu rồi đọc lại mã
    Then mã vẫn là chuỗi "00017A"
    And không tự chuyển thành số làm mất ký tự đầu

  Scenario: Hai editor sửa cùng revision
    Given báo cáo A có revision 3
    And editor thứ nhất và thứ hai cùng đọc revision 3
    When editor thứ nhất lưu thay đổi thành revision 4
    And editor thứ hai cũng cố ghi với expectedRevision 3
    Then lần ghi thứ hai không âm thầm ghi đè lần đầu
    And ứng dụng báo conflict hoặc cho người dùng merge theo policy

  Scenario: Lưu báo cáo và outbox trong cùng transaction
    Given kỹ thuật viên lập một báo cáo offline mới
    When người dùng nhấn Lưu
    And thao tác insert outbox gặp lỗi
    Then transaction tạo report bị rollback
    And ứng dụng không hiển thị Đã lưu trên thiết bị
    And dữ liệu editor được giữ để xử lý tiếp theo chính sách

  Scenario: Bản nháp sống qua process death
    Given repository đã xác nhận commit báo cáo và outbox thành công
    When hệ điều hành kết thúc tiến trình lúc app ở nền
    And người dùng mở lại ứng dụng
    Then dữ liệu được đọc lại từ kho persistent
    And outbox vẫn nhận diện đúng operationID
    And không cần ViewModel hoặc coroutine cũ còn sống

  Scenario: ACK cũ không xác nhận revision mới
    Given worker đang gửi revision 4 của báo cáo A
    When người dùng sửa và commit revision 5
    And server trả ACK của operation revision 4
    Then operation revision 4 có thể được đánh dấu hoàn tất
    But revision 5 vẫn chờ đồng bộ
    And UI không báo toàn bộ báo cáo đã đồng bộ sai

  Scenario: Ảnh có quan hệ và file tồn tại
    Given một báo cáo có hai attachment metadata
    When người dùng mở màn hình chi tiết
    Then các ảnh được tải theo reportID và sortOrder
    And đường dẫn được kiểm tra trong app-private storage
    And khi thiếu file ứng dụng báo lỗi có kiểm soát

  Scenario: Xóa offline không làm mất lệnh gửi
    Given báo cáo A đã có serverID và người dùng đang ngoại tuyến
    When người dùng chọn Xóa
    Then repository lưu tombstone hoặc operation xóa theo policy
    And không xóa outbox cần để server biết yêu cầu
    And dữ liệu được cleanup vật lý chỉ khi thỏa điều kiện

  Scenario: Nâng schema bảo toàn bản nháp
    Given người dùng có database version 1 chứa báo cáo và ảnh
    When ứng dụng nâng lên schema version 2
    Then cột mới nhận default hợp lệ
    And localReportID, revision, attachments và outbox còn đúng
    And ứng dụng không dùng destructive migration

  Scenario: Chuyển tài khoản không lộ dữ liệu cũ
    Given tài khoản A có báo cáo offline riêng
    And một collector danh sách A chưa kết thúc
    When người dùng đăng xuất A rồi đăng nhập B
    Then màn hình B chỉ truy vấn theo owner B
    And collector/callback của A không ghi dữ liệu vào B
    And worker không gửi bản nháp A bằng token B
~~~

## 33. Bài thực hành: thiết kế kho dữ liệu FieldNotes

### 33.1. Giả định của bài tập

Đây là **dữ liệu giả định riêng cho bài học**, không phải log của ứng dụng thật. Nhóm phát triển phải hỗ trợ **Android (Room/SQLite)** và **iOS (SwiftData hoặc Core Data)**. Người dùng có thể thao tác offline, thêm ảnh và đổi tài khoản. Hợp đồng server có operationID/idempotency; UI chỉ nói **Đã lưu trên thiết bị** sau database commit và chỉ nói **Đã đồng bộ** sau xác nhận backend cho đúng revision.

Các báo cáo đang có trong kho được lập vào **ngày 01/03/2027 theo UTC**. Trường **updatedAtUTC** trong bảng là cách hiển thị của giá trị thời điểm đã được lưu nhất quán; khi thiết kế SQL có thể dùng epoch milliseconds. **Mỗi ca tính toán bên dưới độc lập** trừ khi có ghi rõ là nối tiếp. Không cộng dữ liệu của ca update hay ca delete vào kết quả query ban đầu.

| localReportID | ownerID | assetCode | title | status | syncState | revision | updatedAtUTC | isDeleted |
|---|---|---|---|---|---|---|---|---|
| **r-001** | A | 00017A | Kiểm tra đường ống | DRAFT | PENDING | 3 | 10:05:00 | false |
| **r-002** | A | B-021 | Kiểm tra máy bơm | SUBMITTED | SYNCED | 1 | 10:05:00 | false |
| **r-003** | A | 00017A | Kiểm tra van | DRAFT | PENDING | 0 | 10:02:00 | false |
| **r-004** | A | B-021 | Kiểm tra quạt | DRAFT | NEEDS_ACTION | 7 | 09:58:00 | false |
| **r-005** | A | C-009 | Báo cáo đã xóa | SUBMITTED | PENDING | 2 | 09:57:00 | true |
| **r-006** | B | Z-777 | Dữ liệu riêng B | DRAFT | PENDING | 1 | 10:06:00 | false |

**Quy ước truy vấn:** trong bài, sắp xếp **updatedAtUTC DESC, localReportID DESC**; string ID được so sánh theo thứ tự codepoint/lexicographic thích hợp với chuỗi r-001, r-002... Hạn trang đầu là **3 báo cáo**. **isDeleted=false** là điều kiện để hiển thị danh sách bình thường. Cột status là nghiệp vụ, syncState là đồng bộ.

Dữ liệu ảnh:

| attachmentID | reportID | relativePath | sortOrder |
|---|---|---|---|
| **a-001** | r-001 | reports/r-001/photo-1.jpg | 0 |
| **a-002** | r-001 | reports/r-001/photo-2.jpg | 1 |
| **a-003** | r-004 | reports/r-004/photo-1.jpg | 0 |

File ảnh nằm trong vùng riêng của ứng dụng và có thể bị mất nếu người dùng xóa dữ liệu hoặc storage gặp lỗi; metadata không phải bằng chứng duy nhất file vẫn tồn tại.

### 33.2. Bài A — Thiết kế schema từ workload

Yêu cầu:

1. Vẽ **ERD** giữa reports, attachments và outbox_operations.
2. Xác định primary key, foreign key, unique constraint và chính sách **ON DELETE**.
3. Chọn kiểu cho **assetCode**, **updatedAt**, **revision** và **serverID**, giải thích quyết định.
4. Viết SQL hoặc Room Entity/SwiftData model tương ứng; giữ ownerID.
5. Chỉ ra vì sao **assetCode = 00017A** không được làm integer hoặc primary key báo cáo.
6. Thiết kế cách lưu ảnh: relative path, metadata, file ownership và cleanup.

**Tự đối chiếu:** assetCode là chuỗi; localReportID là định danh ổn định; báo cáo có nhiều ảnh; outbox có operationID riêng với unique theo owner; xóa offline không làm mất lệnh sync cần giữ.

### 33.3. Bài B — Tính tay kết quả truy vấn Q1/Q3/Q7

Dựa vào **bảng dữ liệu ban đầu**, không áp bất kỳ update nào của phần sau:

1. Lấy **3 report mới nhất của owner A**, không bị xóa, theo thứ tự đã cho.
2. Xác định **cursor của hàng cuối trang đầu** và trang tiếp theo nếu page size vẫn là 3.
3. Truy vấn **assetCode = 00017A** với owner A.
4. Đếm những report **chưa SYNCED** của A và chưa bị xóa (bao gồm PENDING/NEEDS_ACTION).
5. Xác định tại sao r-006 dù cập nhật lúc 10:06:00 vẫn không xuất hiện trong danh sách A.

**Đáp án tự kiểm tra:**

- Q1 page 1 theo thứ tự: **r-002 → r-001 → r-003**. Hai bản ghi 10:05 có cùng timestamp, nên dùng ID DESC: r-002 trước r-001.
- Cursor cuối trang 1: **(10:02:00 UTC, r-003)** trong định dạng bài tập. Trang tiếp theo còn **r-004**.
- Q3 theo assetCode 00017A và owner A: **r-001, r-003**.
- Q7 với điều kiện syncState != SYNCED, owner A, isDeleted=false: **3 báo cáo** (**r-001, r-003, r-004**).
- r-006 thuộc owner B nên **không** được đưa vào query A, dù timestamp mới nhất.

### 33.4. Bài C — Optimistic concurrency và transaction

Hai editor cùng đọc **r-001 revision 3**. Editor 1 sửa tiêu đề và commit với expectedRevision=3, thành revision **4**. Editor 2 sau đó dùng bản chụp cũ revision 3 để ghi ghi chú.

Nhiệm vụ:

1. Viết câu UPDATE chỉ thay nội dung phù hợp và có **WHERE revision = :expectedRevision**.
2. Nêu row count cho editor 1 và editor 2.
3. Thiết kế UI khi editor 2 gặp conflict: reload/merge hoặc hỏi người dùng.
4. Bọc cập nhật revision mới và ghi operation **op-r001-r4** vào **cùng DB transaction**.
5. Mô tả kết quả nếu insert outbox thất bại: report có còn revision 4 không trong cùng transaction?

**Đáp án tự đối chiếu:** editor 1 có **1 hàng được cập nhật**; editor 2 có **0 hàng được cập nhật** nếu không ai đổi dữ liệu sau đó. Khi insert outbox thất bại trong cùng transaction, **cả cập nhật report lẫn outbox đều rollback**, không được công nhận revision 4 như đã lưu bền vững.

### 33.5. Bài D — Server ACK đến muộn

Đây là một **ca riêng nối tiếp sau khi một lần commit revision 4 thành công**. Worker gửi operation **op-r001-r4** của revision 4. Trong lúc worker chờ, người dùng sửa r-001 và commit revision **5**. Sau đó server trả ACK cho revision 4.

Nhiệm vụ:

1. Viết điều kiện SQL cập nhật syncState **chỉ khi revision hiện tại bằng revision được ACK**.
2. Xác định trạng thái báo cáo khi ACK r4 đến.
3. Ghi nhận operation r4 đã hoàn thành nhưng operation r5 còn cần sync thế nào?
4. Xác định có được tự hiển thị **Đã đồng bộ** cho report r5 hay không.

**Đáp án:** câu UPDATE syncState của report với **WHERE revision=4** ảnh hưởng **0 hàng** vì hiện tại là 5. Operation r4 được ghi nhận hoàn thành theo hợp đồng; report revision 5 vẫn Pending. Không báo report r5 đã sync.

### 33.6. Bài E — Ảnh và thất bại giữa filesystem với database

Người dùng chọn một ảnh mới cho r-001. App đã copy thành công file **photo-3.jpg** vào vùng riêng, nhưng thao tác INSERT Attachment metadata bị lỗi do storage full hoặc constraint.

Nhiệm vụ:

1. Xác định file **photo-3.jpg** đang ở trạng thái nào.
2. Thiết kế rollback/cleanup hoặc startup reconciliation để không giữ file mồ côi vô hạn.
3. Nêu vì sao không nên xóa một file người dùng chọn ở nguồn gốc bên ngoài app.
4. Nếu metadata có mặt nhưng file thực tế bị thiếu, UI nên phản hồi ra sao?
5. Thiết kế outbox upload attachment chỉ sau khi file có khả năng tồn tại bền vững.

**Đáp án tự đối chiếu:** transaction DB không thể tự rollback file hệ điều hành. App cần cleanup file mới mà nó sở hữu hoặc ghi nhận để reconcile sau crash; không xóa file gốc do người dùng quản lý ngoài app, không crash khi preview thiếu file.

### 33.7. Bài F — Migration v1 sang v2

Phiên bản 1 đã có bảng reports, attachments và outbox. Phiên bản 2 thêm **priority INTEGER NOT NULL DEFAULT 0** vào reports.

Nhiệm vụ:

1. Viết migration tương ứng theo API Room/SQLite đang dùng.
2. Cập nhật Room Entity/Database version theo đúng schema.
3. Chuẩn bị test có các bản ghi r-001, a-001, a-002 và một outbox pending.
4. Xác minh priority của report cũ bằng 0, revision/relationship/operation vẫn giữ.
5. Giải thích vì sao **fallbackToDestructiveMigration** không phù hợp với nháp ngoại tuyến.

### 33.8. Bài G — Nền tảng iOS

Trên iOS 17+:

1. Định nghĩa **ReportRecord @Model** có id/ownerID/assetCode/title/revision/updatedAt/isDeleted.
2. Dùng **FetchDescriptor** lọc theo owner A, sort giảm theo updatedAt và ID, giới hạn 3.
3. Nêu giới hạn của **@Query** nếu fetch toàn bộ rồi filter ở SwiftUI view.
4. Thiết kế editor với **baseRevision**, khác với @Model object có thể bị nhiều nơi sửa.
5. Giải thích vì sao chỉ kiểm **report.revision == expected** trong context hiện tại chưa là CAS đa context.
6. Nếu phải hỗ trợ iOS cũ hơn, mô tả **Core Data fetch/context** và test merge.

### 33.9. Sản phẩm cần nộp

Người học nộp một bộ gồm:

- ERD và **bảng workload Q1–Q8/U1–U6** được rà với schema.
- SQL DDL hoặc Entity mapping có ràng buộc tương ứng.
- Ít nhất **hai index** gắn trực tiếp Q1/Q3 và một kế hoạch EXPLAIN để kiểm chứng.
- Query danh sách projection + sort + phân trang, kèm kết quả tính tay từ bảng.
- Cập nhật CAS và transaction báo cáo + outbox.
- Một mô hình tương ứng cho Android Room và iOS SwiftData/Core Data.
- Chính sách migration, offline sync, ảnh, backup/restore và account isolation.
- Ít nhất **10 test case** liên quan query, transaction, migration, lifecycle và file.

### 33.10. Rubric tự đánh giá

| Tiêu chí | Dấu hiệu đạt |
|---|---|
| **Mô hình đúng miền** | LocalID ổn định, assetCode String, status/syncState tách biệt. |
| **Truy vấn đúng** | Lọc owner/isDeleted, sort đủ tie-breaker, limit/projection và index hợp lý. |
| **Cập nhật an toàn** | CAS trả row count, conflict có UX; không blind overwrite. |
| **Transaction** | Báo cáo và outbox cùng commit/rollback. |
| **Ngoại tuyến** | Outbox bền vững, ACK chỉ đánh dấu đúng revision, không dùng UI state làm persistence. |
| **Tệp đính kèm** | DB metadata liên kết file app-private; có recovery khi một phía thất bại. |
| **iOS/Android** | Hiểu khác biệt Room/SwiftData/Core Data, tôn trọng context/queue. |
| **Migration/bảo mật** | Không xóa dữ liệu thật để nâng schema, có owner/backup/encryption policy. |
| **Kiểm thử** | Có test dữ liệu cũ, nhiều editor, process death và callback đến muộn. |

## 34. Sai lầm thường gặp khi thiết kế mô hình cục bộ

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Thiết kế bảng trước khi biết query | Thiếu index hoặc phải scan/filter UI | Liệt kê use case Q/U trước, thiết kế schema theo workload. |
| Lưu toàn bộ dữ liệu trong một JSON blob | Khó cập nhật field, JOIN và index | Chuẩn hóa các thực thể cần query/cập nhật riêng. |
| Dùng mã thiết bị làm primary key report | Một thiết bị có nhiều báo cáo, mã có thể đổi | Dùng localReportID ổn định. |
| Dùng serverID làm khóa duy nhất khi offline | Chưa có serverID thì không thể tạo quan hệ | Client-generated localID + mapping serverID. |
| Lưu mã có số 0 đầu như Int | Mất tính toàn vẹn định danh | String theo domain. |
| Lưu timestamp dạng chuỗi locale | Sort/range query sai khi đổi locale | Instant UTC/canonical date contract rõ. |
| Dùng Float/Double cho tiền không kiểm soát | Sai số tính toán | Decimal/BigDecimal hoặc minor units theo policy. |
| Trộn business status với sync state | SUBMITTED bị hiểu là SYNCED dù backend chưa ACK | Tách hai khái niệm. |
| Dùng NULL/chuỗi rỗng/0 thay nhau | Mất thông tin chưa nhập/không áp dụng | Quy tắc nullable/default rõ. |
| Tạo index cho mọi cột | Database nặng và ghi chậm | Index theo WHERE/JOIN/ORDER BY và benchmark. |
| Không tạo index cho foreign key child | JOIN/DELETE quan hệ có thể chậm | Index child key khi query workload cần. |
| Tin index tồn tại thì query chắc chắn nhanh | Optimizer có thể không chọn, N+1 vẫn chậm | EXPLAIN QUERY PLAN và đo thiết bị thật. |
| SELECT * cho danh sách | Tải note/metadata thừa | Projection nhỏ, lazy detail. |
| OFFSET lớn trên danh sách cập nhật thường xuyên | Chậm, trùng/bỏ sót hàng giữa trang | Paging/keyset và snapshot/invalidation policy. |
| Chỉ ORDER BY updatedAt không có tie-breaker | Thứ tự hàng cùng timestamp không ổn định | ORDER BY updatedAt, id. |
| Ghép raw search string vào SQL | SQL injection/đọc sai wildcard | Bind parameter và escape LIKE đúng. |
| FTS không tính dấu tiếng Việt | Người dùng tìm không ra dữ liệu | Test tokenizer/unaccent/search policy. |
| Mỗi editor blind update toàn bộ entity | Lost update | Partial update + revision CAS/merge. |
| Kiểm revision chỉ ở UI | Hai editor vẫn có race khi lưu | Check ở database transaction/conditional update. |
| Lưu report trước rồi quên outbox | Bản nháp được báo lưu nhưng không có job sync | Cùng DB transaction report + outbox. |
| Giữ DB transaction trong lúc HTTP request | Khóa DB lâu, tốn pin/race | Commit local trước, sync sau bằng worker. |
| WorkManager enqueue là Synced | Backend có thể chưa xử lý | Chỉ Synced sau ACK đúng operation/revision. |
| ACK revision cũ ghi Synced cho bản mới | Che mất thay đổi chưa gửi | Conditional ACK theo revision. |
| Worker cùng lấy một pending op không claim | Request lặp, state khó đối soát | Claim/lease transaction + backend idempotency. |
| Xóa report offline vật lý ngay | Không còn thông tin để gửi delete | Tombstone/outbox/cleanup theo policy. |
| Lưu đường dẫn ảnh từ picker rồi coi đã offline | URI hết quyền/trỏ file tạm | Copy vào app-private storage hoặc quản lý quyền bền vững đúng. |
| Tin transaction SQLite bao trùm file | File mồ côi hoặc metadata trỏ file thiếu | Staging/compensation/reconciliation. |
| Không kiểm traversal cho relative path | Truy cập file ngoài root app | Chuẩn hóa/canonicalize và kiểm root. |
| SwiftData @Query tải toàn bộ rồi filter View | Tốn RAM/CPU và lộ sai account trong UI code | Predicate ở fetch source theo owner. |
| SwiftData kiểm revision trên object cũ rồi coi là CAS | Có thể thua race đa context | Serial writer/merge/conditional update thực và test. |
| Dùng Core Data context từ thread khác | Crash hoặc data race | context.perform, chuyển object ID/value DTO. |
| Room Entity có String status nhưng không validation | Giá trị enum lạ vào DB | Domain validation/converter/constraint theo schema. |
| Dùng destructive migration trên DB người dùng | Mất nháp ngoại tuyến | Viết và test migration bảo toàn dữ liệu. |
| Chỉ test install mới, không test nâng version | Bug chỉ xuất hiện trên máy đã dùng lâu | Migration test từ schema/dữ liệu cũ. |
| Tin app sandbox luôn mã hóa mọi DB | Lộ dữ liệu nếu trích xuất/backup theo threat model | Chính sách mã hóa/file protection/backup rõ. |
| Lưu refresh token trong bảng báo cáo | Rò secret, vi phạm ranh giới bảo mật | Keychain/Keystore-protected vault. |
| Đổi A → B nhưng collector/worker còn lấy A | Lộ dữ liệu A cho B | Owner scope/session generation và cleanup. |
| Autosave mỗi ký tự rồi báo đã lưu ngay | Nhiều revision, chưa commit, UX sai | Debounce/transaction/ack cục bộ rõ. |

## 35. Checklist trước khi phát hành ứng dụng

### 35.1. Thiết kế schema và truy vấn

- **Mỗi bảng có mục đích rõ** từ workload và domain.
- Primary key bền vững, quan hệ một-nhiều và foreign key hợp lý.
- Owner/tenant scope được áp dụng ở query và command.
- Status nghiệp vụ khác sync state, localRevision khác serverVersion.
- NULL, default, enum, timestamp, precision và isDeleted có semantics được ghi lại.
- Index có lý do theo WHERE/JOIN/ORDER BY, đo bằng query plan.
- Danh sách có projection, pagination và tie-breaker ổn định.
- Search an toàn với parameter binding, kiểm thử Unicode và locale.

### 35.2. Cập nhật và đồng bộ

- Editor giữ baseRevision và có conflict/merge policy.
- UPDATE có điều kiện hoặc concurrency control tương đương đúng nền tảng.
- Report + outbox ghi trong một DB transaction.
- ACK cập nhật đúng operationID/payloadRevision, không báo sync cho revision mới.
- Idempotency/reconciliation tồn tại ở backend; Worker có policy claim/lease.
- Xóa offline dùng tombstone/operation theo yêu cầu.
- Tệp đính kèm được lưu bền vững ngoài DB khi phù hợp, có cleanup/recovery.

### 35.3. Nền tảng và migration

- Room Entity/DAO/schema exported đúng version và migration path.
- SwiftData target/ModelContext actor isolation được kiểm tra; Core Data context/thread đúng.
- Không dựa vào một API ORM để tự có transaction xuyên DB và filesystem.
- Migration bảo toàn nháp, ảnh, outbox, revision và server mapping.
- Test nâng version từ dữ liệu có sẵn, không chỉ DB mới.
- Database/file backup, restore, encryption/key và privacy retention có policy.

### 35.4. UX, lifecycle và chất lượng

- UI chỉ báo **Đã lưu** sau khi repository commit.
- UI chỉ báo **Đã đồng bộ** sau backend ACK đúng revision.
- Không lưu state UI tạm (focus/cursor/snackbar) thành domain record tùy tiện.
- App hoạt động khi offline và sau process death trong phạm vi policy.
- Đổi account không lộ report/cache/attachment và không gửi outbox bằng token sai.
- Test storage full, conflict, nhiều editor, mất file, worker stop, migration và locale.
- Log/analytics không chứa token, file bytes hoặc nội dung riêng tư.
- Có kế hoạch theo dõi kích thước DB, query latency, WAL/files và lỗi storage.

## 36. Tài liệu chính thức và hướng nghiên cứu

### 36.1. SQLite và mô hình quan hệ

- [SQLite — Query Planning](https://www.sqlite.org/queryplanner.html): chọn index, scan và truy vấn theo điều kiện.
- [SQLite — EXPLAIN QUERY PLAN](https://www.sqlite.org/eqp.html): xem kế hoạch thực thi.
- [SQLite — Transactions](https://www.sqlite.org/lang_transaction.html): transaction và cách SQLite quản lý thay đổi.
- [SQLite — Foreign Key Support](https://www.sqlite.org/foreignkeys.html): foreign keys, action và điều kiện kích hoạt.
- [SQLite — Write-Ahead Logging](https://www.sqlite.org/wal.html): WAL, concurrency và checkpoint.
- [SQLite — FTS5](https://www.sqlite.org/fts5.html): full-text search và tokenizer.

### 36.2. Android

- [Android Developers — Save data in a local database using Room](https://developer.android.com/training/data-storage/room): giới thiệu Room và các thành phần.
- [Android Developers — Accessing data using Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data): DAO, @Query, insert và update.
- [Android Developers — Defining data relationships with Room](https://developer.android.com/training/data-storage/room/relationships): quan hệ và @Relation.
- [Android Developers — Migrate Room databases](https://developer.android.com/training/data-storage/room/migrating-db-versions): versioning/migrations.
- [Android Developers — Paging library](https://developer.android.com/topic/libraries/architecture/paging/v3-overview): phân trang dữ liệu.
- [Android Developers — Storage overview](https://developer.android.com/training/data-storage): loại lưu trữ/tệp và quyền.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): đồng bộ bền vững và scheduler.
- [Android Developers — Back up user data](https://developer.android.com/identity/data/autobackup): Auto Backup và quy tắc backup/restore.

### 36.3. iOS

- [Apple — SwiftData](https://developer.apple.com/documentation/swiftdata): mô hình và persistence.
- [Apple — ModelContext](https://developer.apple.com/documentation/swiftdata/modelcontext): model ownership, fetch/save.
- [Apple — FetchDescriptor](https://developer.apple.com/documentation/swiftdata/fetchdescriptor): predicate, sort và fetch limit.
- [Apple — SwiftData Query](https://developer.apple.com/documentation/swiftdata/query): quan sát dữ liệu trong SwiftUI.
- [Apple — Core Data](https://developer.apple.com/documentation/coredata): object graph và persistent store.
- [Apple — NSManagedObjectContext](https://developer.apple.com/documentation/coredata/nsmanagedobjectcontext): context, save và concurrency.
- [Apple — FileManager](https://developer.apple.com/documentation/foundation/filemanager): thao tác với tệp.
- [Apple — Data Protection](https://developer.apple.com/documentation/security/protecting-your-app-s-files): bảo vệ dữ liệu tệp theo chính sách thiết bị.

**Lưu ý về phiên bản:** API của Room, SwiftData, Core Data, SQLite driver, Paging và các công cụ migration thay đổi theo release. Luôn đối chiếu target thực tế, định nghĩa schema được export, cách thread/actor vận hành và hành vi OS trước khi áp dụng ví dụ. Các câu SQL và schema trong bài là mẫu hướng dẫn; không khẳng định chúng được Room/SwiftData generate giống hệt nếu không có test.

## 37. Kết luận

**Thiết kế mô hình dữ liệu phục vụ truy vấn và cập nhật phải bắt đầu từ thao tác người dùng và những bất biến nghiệp vụ.** Với FieldNotes, câu hỏi “lấy 20 báo cáo mới nhất của đúng tài khoản” dẫn tới khóa owner, sort ổn định, projection, index và phân trang; câu hỏi “hai editor cùng sửa thì sao” dẫn tới revision và cập nhật có điều kiện; câu hỏi “lưu offline rồi gửi khi có mạng” dẫn tới transaction báo cáo + outbox, idempotency và ACK đúng revision. Android Room và iOS SwiftData/Core Data cung cấp những abstraction khác nhau, nhưng không framework nào tự giải quyết việc phối hợp SQLite với file ảnh, backend hay lifecycle nếu kiến trúc không rõ. Khi có chiến lược quan hệ, migration, bảo mật, backup và kiểm thử process death/conflict phù hợp, ứng dụng di động mới có thể vừa truy vấn nhanh, vừa cập nhật chính xác và không đánh mất dữ liệu trong điều kiện thực tế.
