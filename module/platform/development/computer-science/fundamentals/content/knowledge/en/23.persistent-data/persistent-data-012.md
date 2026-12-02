# Thay đổi lược đồ, tương thích dữ liệu và di chuyển dữ liệu an toàn

> **Chương:** Dữ liệu bền vững  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối các khái niệm với chương trình, hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Một ứng dụng đã lưu hàng triệu bản ghi khách hàng trong cột `users.display_name`. Nhóm phát triển muốn đổi tên thành `users.public_name` để diễn đạt đúng nghiệp vụ. Một cách làm tưởng đơn giản là:

~~~sql
ALTER TABLE users RENAME COLUMN display_name TO public_name;
~~~

Nhưng trong lúc triển khai, có thể **máy chủ A đã chạy mã mới** trong khi **máy chủ B vẫn chạy mã cũ**. B tiếp tục truy vấn `display_name` sẽ lỗi ngay khi tên cột bị đổi. Một tiến trình xử lý hàng đợi chưa nâng cấp có thể ghi theo tên cũ; một bản sao dự phòng hoặc dữ liệu xuất ra trước đây cũng có thể đang dùng định dạng cũ. **Đổi lược đồ thành công về cú pháp không đồng nghĩa ứng dụng vẫn hoạt động đúng.**

Một giải pháp thận trọng là chuyển qua các giai đoạn: **mở rộng lược đồ → cập nhật ứng dụng để chấp nhận nhiều phiên bản → chuyển dữ liệu và kiểm chứng → chuyển nguồn đọc/ghi → thu hẹp lược đồ khi không còn bên phụ thuộc phiên bản cũ**. Trong lĩnh vực này, thuật ngữ thông dụng là *schema evolution*, *backward/forward compatibility*, *database migration*, *backfill* và *expand–migrate–contract*.

**Mục tiêu bài học**

Sau bài này, người học có thể:

- Phân biệt **lược đồ vật lý, lược đồ logic, hợp đồng ứng dụng** và trạng thái dữ liệu đã được lưu.
- Giải thích **tương thích ngược, tương thích xuôi và tương thích giữa phiên bản đang chạy chồng lấn**.
- Phân loại thay đổi thường an toàn, có điều kiện và có nguy cơ phá vỡ hệ thống.
- Lập kế hoạch **expand–migrate–contract** cho đổi tên, thêm cột, thay kiểu, thêm ràng buộc và tách bảng.
- Thiết kế **backfill theo lô, tiếp tục sau lỗi, kiểm soát concurrent writes và idempotency**.
- Nêu ranh giới của transaction DDL/DML, lock, MVCC, replication lag và backup.
- Hiểu **rollback** không nhất thiết đảo ngược được dữ liệu mới; phân biệt rollback code, rollback schema và roll-forward.
- Áp dụng các nguyên tắc tương tự với **API, file format, event, message queue, cache, search index và hệ phân tán**.
- Xác định kiểm thử, đo lường và điều kiện **go/no-go** trước khi xóa trường cũ.

## 1. Lược đồ là gì và tại sao phải quản lý sự thay đổi?

**Schema/lược đồ** mô tả cấu trúc và những ràng buộc của dữ liệu. Trong cơ sở dữ liệu quan hệ, lược đồ thường bao gồm **bảng, cột, kiểu, khóa, chỉ mục, ràng buộc và quan hệ**. Trong file JSON hoặc một message, schema có thể mô tả **tên trường, kiểu, trường bắt buộc, giá trị mặc định và quy tắc tương thích**.

Ví dụ một lược đồ bảng:

~~~sql
CREATE TABLE users (
    id           BIGINT PRIMARY KEY,
    display_name TEXT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL
);
~~~

Đây là ví dụ **PostgreSQL** vì sử dụng `TIMESTAMPTZ`, không phải câu lệnh SQL chắc chắn hoạt động trên mọi hệ quản trị. Đề bài không yêu cầu chạy mã trên cơ sở dữ liệu thật; hãy xem nó như ví dụ để lập luận.

Một hàng:

~~~text
id = 101
display_name = "Minh"
created_at = 2026-01-15T03:00:00Z
~~~

Lược đồ còn có **nghĩa nghiệp vụ**: `display_name` có cho phép tên trống không, khi người dùng đổi tên thì hệ thống có ghi sự kiện không, tên có phải duy nhất không? Nhiều quy tắc quan trọng **không thể hiện đầy đủ** qua kiểu `TEXT` và `NOT NULL`.

### 1.1. Các lớp hợp đồng dữ liệu

| Lớp | Ví dụ | Bên phụ thuộc |
|---|---|---|
| **Vật lý/lưu trữ** | Kiểu cột, index, partition, encoding trên đĩa | Database engine, backup/replication |
| **Logic** | User có ID và tên hiển thị | Ứng dụng, business rule |
| **API/message** | JSON trường `displayName` | Client, consumer, đối tác |
| **Sự kiện lịch sử** | Event `UserCreated` phiên bản 1 | Processor và replay job |
| **Phái sinh/cache** | Search index, data warehouse, Redis key | Worker, báo cáo, cache service |

Thay một cột có thể tác động tới **nhiều lớp cùng lúc**. Sự khác nhau giữa “đã chạy migration DDL” và “đã chuyển toàn hệ” nằm ở những **hợp đồng còn sống** này.

### 1.2. Dữ liệu bền vững tồn tại lâu hơn một bản triển khai

Một phiên bản ứng dụng thường tồn tại vài ngày hoặc tuần; nhưng database record, backup, event log và file xuất có thể tồn tại nhiều năm. Dữ liệu được ghi bởi **phần mềm cũ** vẫn phải được đọc/diễn giải bởi **phần mềm mới**, hoặc được chuyển đổi an toàn.

~~~text
Ứng dụng v1 ──ghi──> Dữ liệu định dạng v1
Ứng dụng v2 ──đọc──> ? Có hiểu định dạng v1 không?
Ứng dụng v3 ──đọc──> ? Có hiểu dữ liệu lịch sử không?
~~~

Đây là lý do schema evolution không chỉ là chỉnh sửa code: nó là quản lý **tính liên tục của ý nghĩa dữ liệu qua thời gian**.

## 2. “Thay đổi cấu trúc” và “thay đổi ý nghĩa” là hai chuyện khác nhau

Một thay đổi có thể là:

- **Thêm cột:** `users.locale`.
- **Đổi tên cột:** `display_name` → `public_name`.
- **Đổi kiểu:** `price` từ `FLOAT` sang số nguyên đơn vị nhỏ nhất.
- **Đổi ràng buộc:** bắt buộc `email` khác null.
- **Tách bảng:** địa chỉ giao hàng từ bảng user thành `shipping_addresses`.
- **Gộp bảng:** hợp nhất dữ liệu của hai loại account.
- **Đổi ý nghĩa:** `amount` trước đây là tiền USD, nay trở thành tiền theo `currency` của mỗi record.

Đổi tên có vẻ chỉ là cú pháp nhưng **phá truy vấn cũ**. Đổi ý nghĩa mà giữ nguyên tên/kiểu còn nguy hiểm hơn: code cũ có thể **chạy không lỗi nhưng cho kết quả sai**.

### 2.1. Ví dụ nguy hiểm: đơn vị tiền

~~~text
v1: amount = 1000 nghĩa là 1000 đồng.
v2: amount = 1000 nghĩa là 1000 xu của một loại tiền khác.
~~~

Nếu không có **currency/unit/version** rõ, dữ liệu lịch sử có thể bị diễn giải sai mà database không báo lỗi. Đây là lỗi **semantic compatibility**, không giải quyết được chỉ bằng `ALTER COLUMN TYPE`.

### 2.2. Giá trị NULL không phải mọi kiểu “chưa có”

Giả sử thêm `birth_date DATE NULL`. Một hàng có NULL có thể có nhiều ý nghĩa:

- Không biết ngày sinh.
- Người dùng chưa nhập.
- Không được phép lưu vì lý do bảo mật.
- Dữ liệu đang chờ backfill.
- Trường không áp dụng cho đối tượng ấy.

Nếu gom mọi trường hợp vào một `NULL`, logic mới có thể không phân biệt được. Thiết kế cần xác định **ngữ nghĩa của trạng thái thiếu dữ liệu** trước khi bắt `NOT NULL` hoặc điền một giá trị mặc định.

### 2.3. Invariant là bất biến nghiệp vụ

Ví dụ:

\[
remainingStock \ge 0,
\qquad
paidAmount \ge 0,
\qquad
userID \text{ là duy nhất}.
\]

Chuyển dữ liệu phải giữ các bất biến có liên quan. Đếm được **cùng số dòng trước và sau** chưa đủ chứng minh giữ đúng tiền, quyền sở hữu hoặc mối quan hệ khóa ngoại.

## 3. Vì sao thay đổi lược đồ khi đang phục vụ khác với chỉnh file offline?

Giả sử có 100 instance:

~~~text
        Deploy rolling
             |
   +---------+---------+
   |                   |
App v1 (70 instances)  App v2 (30 instances)
   |                   |
   +--------+----------+
            |
      Database chung
~~~

Một khoảng thời gian có **cả v1 và v2 chạy chung**. Ngoài ra còn có:

- Batch job chạy theo lịch cũ.
- Consumer đọc event đã nằm trong queue từ hôm trước.
- Mobile app chưa cập nhật.
- Script báo cáo dùng SQL trực tiếp.
- Cache entry/backup vẫn chứa định dạng cũ.

### 3.1. Version skew

**Version skew** là trạng thái các thành phần đang hoạt động ở **những phiên bản khác nhau**. Muốn triển khai không gián đoạn phải kiểm tra **mọi tổ hợp phiên bản có thể cùng tồn tại** trong thời gian rollout, chứ không chỉ “v1 với DB v1” và “v2 với DB v2”.

### 3.2. Một migration nguyên tử ở DB vẫn có thể phá hệ thống

Database có thể chạy một lệnh DDL thành công và nhất quán về metadata. Nhưng nếu ứng dụng cũ vẫn truy cập cột đã xóa, yêu cầu sẽ lỗi **ngay sau khi DDL commit**. Atomicity **bên trong DB** không tự tạo compatibility **giữa các phiên bản application**.

### 3.3. Cần xác định *scope of safety*

Một migration chỉ được gọi “an toàn” sau khi trả lời:

1. Những ứng dụng/consumer nào cần chạy trong lúc chuyển?
2. Bao lâu được phép gián đoạn? Có maintenance window không?
3. Dữ liệu tối đa bao nhiêu hàng/byte; write rate bao nhiêu?
4. Có replica, read-only query, CDC, warehouse, backup không?
5. Có thể **quay lại ứng dụng cũ** sau khi dữ liệu mới đã được ghi không?
6. Ai xác nhận **đúng nghiệp vụ** thay vì chỉ DDL không báo lỗi?

## 4. Tương thích ngược, tương thích xuôi và tính tương thích đầy đủ

Các từ “backward” và “forward” dễ bị dùng ngược nếu không chỉ rõ **đứng ở góc nhìn reader hay writer**. Trong bài này, dùng quy ước minh bạch:

- **Backward compatibility:** **reader/phần mềm mới** đọc được dữ liệu do **writer/phần mềm cũ** tạo.
- **Forward compatibility:** **reader/phần mềm cũ** đọc được dữ liệu do **writer/phần mềm mới** tạo, trong phạm vi được công bố.
- **Full compatibility:** đáp ứng cả hai chiều trong phạm vi phiên bản liên quan.

~~~text
Backward:
    Writer v1 ──> Data v1 ──> Reader v2 ✓

Forward:
    Writer v2 ──> Data v2 ──> Reader v1 ✓
~~~

**Chú ý:** một số tổ chức và công cụ schema registry mô tả compatibility theo chiều schema *reader/writer* cụ thể và mức transitive khác nhau. Luôn đọc định nghĩa của công cụ thay vì chỉ nhìn nhãn “BACKWARD” rồi suy hướng.

### 4.1. Ma trận tương thích

| Producer | Consumer | Câu hỏi cần kiểm tra |
|---|---|---|
| v1 | v1 | Hợp đồng cũ tự nhất quán? |
| v1 | v2 | **Backward:** consumer mới hiểu dữ liệu cũ? |
| v2 | v1 | **Forward:** consumer cũ hiểu dữ liệu mới? |
| v2 | v2 | Hợp đồng mới tự nhất quán? |

Trong một migration rolling, cả **v1→v2** và **v2→v1** có thể xuất hiện nếu producer và consumer nâng cấp ở thời điểm khác nhau. Cần chứng minh tổ hợp thực tế, không mặc định luôn đủ cả bốn.

### 4.2. Không hiểu trường mới: bỏ qua hay lỗi?

Giả sử payload cũ:

~~~json
{"id": 42, "name": "Lan"}
~~~

Payload mới:

~~~json
{"id": 42, "name": "Lan", "locale": "vi"}
~~~

Consumer cũ **chỉ tương thích xuôi** nếu hợp đồng cho phép **bỏ qua trường không biết** và những trường cũ vẫn còn ý nghĩa. Nếu decoder cũ **từ chối mọi trường lạ**, việc thêm `locale` có thể là breaking change. **JSON tự nó không ép mọi ứng dụng phải bỏ qua unknown fields.**

### 4.3. Trường bắt buộc và giá trị mặc định

Nếu schema mới thêm `country: string` **bắt buộc** mà dữ liệu cũ không có, reader mới cần **quy tắc default/hợp đồng chuyển đổi**. Nhưng đặt `country="VN"` cho mọi bản ghi lịch sử không hợp lý nếu dữ liệu đến từ nhiều nước.

“Có default kỹ thuật” không đồng nghĩa “default đúng nghiệp vụ”.

### 4.4. Type widening có điều kiện

Chuyển từ số nguyên 32-bit sang 64-bit có thể an toàn cho reader mới nếu giá trị cũ nằm trong miền biểu diễn, nhưng reader cũ đọc dữ liệu mới **vượt miền 32-bit** thì không. Tương tự:

- Chuyển số sang chuỗi có thể làm parser cũ hỏng.
- Chuyển timestamp từ giây sang mili giây mà giữ nguyên tên có thể làm sai nghĩa.
- Đổi `FLOAT` sang `DECIMAL` phải xác định cách làm tròn và sự khác nhau của dữ liệu trước đây.

**Compatibility phụ thuộc giá trị thực, giao thức giải mã và ý nghĩa nghiệp vụ**, không chỉ quan hệ “kiểu mới lớn hơn”.

## 5. Phân loại mức rủi ro của các thay đổi

| Thay đổi | Rủi ro thường gặp | Điều kiện giảm rủi ro |
|---|---|---|
| Thêm cột nullable chưa được ứng dụng dùng | Thường thấp về compatibility | Kiểm tra lock/metadata/khả năng DDL của DB |
| Thêm trường optional vào message | Có thể thấp | Consumer cũ bỏ qua field mới và schema cho phép |
| Thêm cột có default | Tùy database/version/dung lượng | Xác minh có rewrite/lock hay không |
| Thêm `NOT NULL` | Có thể fail với dữ liệu cũ | Backfill + kiểm chứng + ràng buộc |
| Đổi tên cột | Breaking với code cũ | Expand–contract hoặc view/alias có hợp đồng |
| Xóa cột | Breaking với reader/writer còn dùng | Chứng minh không còn phụ thuộc |
| Đổi kiểu dữ liệu | Có thể mất thông tin/lock dài | Phân tích conversion, shadow column, backfill |
| Đổi khóa chính | Rủi ro cao với FK/đối tác | Ánh xạ khóa, dual IDs, di chuyển quan hệ |
| Gộp/tách bảng | Rủi ro hiệu năng/nhất quán | Duy trì dữ liệu chồng lấn, kiểm tra quan hệ |
| Đổi nghĩa trường giữ cùng tên | Rủi ro lỗi âm thầm | Version/đổi tên, chuyển đổi và đối chiếu nghiệp vụ |
| Đổi message format | Rủi ro consumer offline | Versioning, compatibility tests, replay |
| Thêm index | Có thể tốn I/O/lock | Kiểm tra phương án online/concurrent của DB |

Không có quy tắc “ALTER ADD COLUMN luôn miễn phí”; một số phiên bản DB xử lý metadata-only cho tình huống nhất định, còn thay đổi khác có thể **scan/rewrite bảng hoặc giữ lock**. Phải xác minh **engine, phiên bản, loại thay đổi, isolation và thời điểm tải**.

## 6. Ví dụ xuyên suốt: đổi `display_name` sang `public_name`

Giả sử PostgreSQL có:

~~~sql
CREATE TABLE users (
    id           BIGINT PRIMARY KEY,
    display_name TEXT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL
);
~~~

Quy tắc:

1. `display_name` là **nguồn dữ liệu chuẩn ban đầu**.
2. Dữ liệu luôn có tên hợp lệ khác `NULL` theo hợp đồng cũ.
3. Hệ thống có nhiều phiên bản app đang chạy.
4. Muốn chuyển thành `public_name` nhưng **không mất một lần đổi tên nào**.

### 6.1. Đừng đổi tên ngay

~~~sql
ALTER TABLE users
    RENAME COLUMN display_name TO public_name;
~~~

Ngay sau lệnh này, app cũ dùng `SELECT display_name FROM users` có thể lỗi. Transaction DDL không giúp app cũ tự hiểu tên mới.

### 6.2. Thiết kế phiên bản chuyển tiếp

~~~text
Giai đoạn A: DB có display_name
            App v1 đọc/ghi display_name

Giai đoạn B: DB có display_name và public_name
            App chuyển tiếp có thể đọc/ghi theo hợp đồng

Giai đoạn C: Dữ liệu hai cột đã được đối chiếu
            App mới đọc/ghi public_name, đường cũ được rút dần

Giai đoạn D: Không còn consumer cũ
            Xóa display_name sau đủ điều kiện
~~~

Điểm khó không phải **cú pháp đổi tên**, mà là **khi nào có thể coi nguồn mới là đúng** trong lúc có ghi đồng thời.

## 7. Mẫu expand–migrate–contract

Đây là họ chiến lược triển khai có tính chồng lấn, không phải ba lệnh cố định:

1. **Expand:** mở rộng cấu trúc để **cả code cũ và code mới** có chỗ tương tác.
2. **Migrate:** chuyển dữ liệu/hành vi sang cấu trúc mới, theo dõi sự tương thích.
3. **Contract:** loại bỏ phần cũ **chỉ khi không còn thành phần phụ thuộc**.

~~~text
Thời gian ───────────────────────────────────────────────────>

DB:   [old column] [old + new column] [old + new] [new only]
App:  [v1 only]    [v1 + bridge v2]   [v2 only]   [v3]
Read: [old]        [old during mixed] [new]       [new]
Write:[old]        [old / both]       [both/new]  [new]
                      ↑                 ↑           ↑
                   expand            validate     contract
~~~

**Quan trọng:** sơ đồ là một lịch *có điều kiện*. Nếu app v1 còn viết **chỉ cột cũ**, app v2 đọc **ưu tiên cột mới** trước khi có cơ chế đồng bộ/catch-up, nó có thể thấy **giá trị cũ** của cột mới. Không được áp dụng “dual-read ưu tiên mới” máy móc.

### 7.1. Ba loại chuyển đổi

- **Schema migration:** thay cấu trúc/ràng buộc/index.
- **Data migration/backfill:** biến đổi/copy dữ liệu đã lưu.
- **Application migration:** đổi code và đường đọc/ghi; đôi khi cả API/event/consumer.

Ba loại này cần **thứ tự phối hợp**. Không phải lúc nào một script DDL/DML duy nhất cũng giải quyết đầy đủ.

### 7.2. Rollout độc lập với rollback

Một hệ cho phép **quay lại app v1** trong giai đoạn B nhưng không còn hỗ trợ v1 sau khi contract. Vì vậy **rollback window** là một phần của kế hoạch: ứng dụng cũ cần những trường/giá trị nào để chạy đúng?

### 7.3. Điểm quyết định

Mỗi bước nên có:

- **Tiền điều kiện**: schema/phiên bản ứng dụng/trạng thái dữ liệu đang ở đâu?
- **Thao tác**: DDL, deploy, backfill, switch feature flag hay drop.
- **Hậu điều kiện**: metric, SQL validation, khả năng hoạt động của code cũ/mới.
- **Kế hoạch lỗi**: dừng, retry, rollback code hoặc roll-forward.

Không xóa dữ liệu cũ chỉ vì “bản mới đã deploy thành công”.

## 8. Bước Expand: thêm cấu trúc mới mà không phá code cũ

Với PostgreSQL:

~~~sql
ALTER TABLE users
    ADD COLUMN public_name TEXT;
~~~

Ở thời điểm này:

~~~text
users:
id | display_name | public_name
---+--------------+------------
 1 | Minh         | NULL
 2 | Lan          | NULL
~~~

App v1 vẫn nhìn thấy `display_name`; cột mới còn NULL cho hàng cũ. Việc thêm cột nullable thường là một bước **tương thích ở cấp tên cột**, nhưng DDL vẫn có thể lấy lock metadata; phải kiểm tra phương án và tải thực.

### 8.1. Quy tắc ứng dụng chuyển tiếp

Trong khi **writer v1 còn hoạt động**, phải chọn rõ nguồn dữ liệu nào authoritative. Một phương án đơn giản:

- **Cho tới khi writer v1 đã hết:** `display_name` vẫn là nguồn đọc chuẩn.
- **App v2 khi ghi:** ghi **cả hai cột trong cùng transaction**.
- **Backfill:** điền cột mới bằng cột cũ, không tự phá dữ liệu mới hơn.
- **Sau khi không còn writer cũ:** làm **final reconciliation** và xác minh hai cột nhất quán trước khi chuyển reader sang cột mới.

Lịch này tránh việc reader mới dùng `public_name` đã cũ trong lúc app v1 vẫn sửa `display_name` một mình.

### 8.2. Ghi hai cột trong cùng thao tác SQL

~~~sql
UPDATE users
SET display_name = 'Ngọc',
    public_name  = 'Ngọc'
WHERE id = 101;
~~~

Với một update SQL trong một transaction PostgreSQL, hai cột được thay trong cùng thao tác theo isolation của DB; tốt hơn **hai lời gọi mạng độc lập không có transaction**. Nhưng vẫn phải kiểm tra **điều kiện cạnh tranh** và quy tắc version nếu những writer khác có thể ghi cùng hàng.

### 8.3. Đừng làm thay đổi semantics trong cùng bước nếu không bắt buộc

Nếu `public_name` không chỉ là tên mới mà còn định dạng lại Unicode, xóa dấu hoặc ghép nhiều trường, đây đã là **chuyển đổi nghĩa**. Phải tách việc **đổi tên** với việc **chuẩn hóa/biến đổi** hoặc lập hợp đồng đối chiếu thật rõ để tránh không biết lỗi đến từ rename hay conversion.

### 8.4. App đọc tên cũ trong giai đoạn hỗn hợp

~~~python
def render_profile(row: dict) -> str:
    # Trong giai đoạn app cũ còn writer, display_name vẫn authoritative.
    return row["display_name"]
~~~

Hàm chỉ minh họa chính sách chọn trường. Khi chuẩn bị chuyển reader, có thể thêm **shadow comparison** giữa `display_name` và `public_name` để đo độ lệch, nhưng không tự trả từ cột mới nếu chưa đủ bảo đảm.

## 9. Backfill: chuyển dữ liệu cũ theo lô

**Backfill** là việc điền hoặc biến đổi các record đã lưu từ trước để chúng đáp ứng cấu trúc mới. Với bảng nhỏ có thể dùng một `UPDATE` có điều kiện; với bảng hàng trăm triệu hàng, một giao dịch cập nhật tất cả có thể gây **lock lâu, write amplification, transaction log lớn, replication lag và khó phục hồi khi lỗi**.

### 9.1. Một phép copy đơn giản

~~~sql
UPDATE users
SET public_name = display_name
WHERE public_name IS NULL;
~~~

Mã này **không tự đủ** cho mọi production migration: nếu có nhiều hàng, nó có thể tốn tài nguyên; nếu một bên đã ghi `public_name` khác với `display_name`, việc bỏ qua hàng đó có thể để lại **giá trị không nhất quán**. Cần xác định nguồn sự thật và mức độ ghi cạnh tranh.

### 9.2. Bản ghi nguồn giữ tính authoritative

Trong ví dụ, `display_name` là authoritative đến lúc cutover. Một cách lấy lô trong PostgreSQL:

~~~sql
BEGIN;

WITH batch AS (
    SELECT id
    FROM users
    WHERE public_name IS DISTINCT FROM display_name
    ORDER BY id
    LIMIT 500
    FOR UPDATE SKIP LOCKED
)
UPDATE users AS u
SET public_name = u.display_name
FROM batch
WHERE u.id = batch.id
RETURNING u.id;

COMMIT;
~~~

Các điểm cần hiểu:

- `IS DISTINCT FROM` so sánh theo nghĩa **có xét NULL**, khác toán tử `<>` trả UNKNOWN khi operand NULL.
- `LIMIT 500` hạn chế số row được xử lý trong một transaction.
- `FOR UPDATE SKIP LOCKED` có thể giúp **bỏ qua row đang bị tiến trình khác khóa**, thay vì chờ toàn bộ; phù hợp một số kiểu worker backfill.
- `RETURNING` cho biết các row thực sự được cập nhật.
- Cần **lặp nhiều transaction** tới khi đã quét/đối chiếu xong.

Ví dụ dành cho PostgreSQL trong môi trường có schema/điều kiện tương ứng. Nó **không phải câu lệnh portable giữa mọi DB**. Không khuyến nghị tự chạy ngay trên production: cần xác định chỉ mục, lock, kế hoạch giám sát và mức tải.

### 9.3. Lưu ý về `SKIP LOCKED` và tiêu chí hoàn tất

Nếu một lô trả **0 row**, chưa chắc toàn bộ bảng đã đồng bộ: có thể những row chưa xong **đang bị khóa** nên bị skip. Muốn kết luận xong phải thực hiện **kiểm tra cuối dưới điều kiện phù hợp**, có thể gồm đợi/đọc nhất quán, kiểm tra số row khác nhau và xác minh không còn writer cũ.

### 9.4. Writer cũ có thể làm dữ liệu lệch trở lại

~~~text
T1 Backfill: public_name ← "Minh"
T2 App v1:   display_name ← "Minh Anh" (không cập nhật public_name)

Kết quả:    display_name="Minh Anh", public_name="Minh"
~~~

Cho nên một lần backfill thành công không đủ nếu writer cũ còn hoạt động. Cần:

1. Giữ reader dùng nguồn cũ trong lúc còn writer v1.
2. Đưa tất cả writer sang bản tương thích viết cả hai cột hoặc sang một giao thức chung.
3. Dừng/đợi writer cũ và job cũ đã được drain.
4. **Reconcile** các row khác nhau sau giai đoạn đó.
5. Chỉ đổi reader sang `public_name` khi bất biến được xác minh.

### 9.5. Khi backfill chạy song song với writer mới

Nếu app v2 cập nhật **cả hai cột nguyên tử**, câu `UPDATE ... SET public_name = display_name` trên row được khóa theo semantics DB có thể dựa vào **phiên bản hàng phù hợp** và bảo vệ consistency ở cấp row, với điều kiện mọi writer tuân thủ hợp đồng. Nhưng nếu có một writer ngoài luồng chỉ thay cột mới, hoặc transformation không còn đồng nhất, cần **version/cas/định nghĩa conflict** riêng.

Không suy từ ví dụ đơn giản rằng mọi phép backfill song song với ghi mới đều an toàn; an toàn phụ thuộc **cách lock/transaction, miền cập nhật và hàm chuyển đổi**.

### 9.6. Throttle, pause và resume

Một backfill an toàn cần có khả năng:

- Xử lý batch có kích thước giới hạn.
- Đo thời gian batch, row/s và transaction-log growth.
- Tạm dừng khi DB latency/replica lag tăng.
- Tiếp tục sau khi job crash **mà không trừ/tính trùng dữ liệu**.
- Ghi lại batch đã thành công hoặc kiểm tra lại dữ liệu mục tiêu.

Chạy nhanh nhất có thể không phải mục tiêu nếu nó làm ảnh hưởng request người dùng.

## 10. Backfill phải idempotent, có trạng thái và có phép kiểm chứng

Một thao tác **idempotent** cho cùng hiệu ứng quan sát khi chạy lại nhiều lần so với chạy một lần, trong phạm vi điều kiện được nêu.

### 10.1. Ví dụ idempotent

~~~sql
UPDATE users
SET public_name = display_name
WHERE public_name IS DISTINCT FROM display_name;
~~~

Nếu nguồn `display_name` **không đổi trong lúc chạy**, thực hiện lại sau khi đã đồng bộ không tạo thay đổi giá trị mới. Câu lệnh vẫn có chi phí và hệ thống có thể có **trigger/audit** phát sinh hiệu ứng khi row thực sự được UPDATE; vì thế cần xét **idempotency của toàn bộ hệ** chứ không chỉ kết quả một cột.

### 10.2. Phản ví dụ không idempotent

~~~sql
UPDATE users
SET login_count = login_count + 1;
~~~

Nếu chạy lại, mỗi hàng tăng thêm 1. Dùng phép tính “cộng 1” làm một migration dữ liệu không có key/chỉ dấu đã xử lý là cách gây **double application**. Muốn tăng từ sự kiện lịch sử, cần **danh sách sự kiện được áp dụng, khóa duy nhất hoặc giao thức replay**.

### 10.3. Dừng giữa chừng rồi chạy lại

Giả sử chạy 100 batch, crash sau batch 67. Nếu mỗi batch là transaction độc lập, những batch đã **commit** còn lại trong DB theo bảo đảm durability; job cần xác định **đâu là trạng thái hiện tại**, không tin riêng một biến đếm trong RAM.

Một chiến lược là lưu **checkpoint** bền vững và thiết kế truy vấn theo **keyset pagination**. Tuy nhiên:

- Nếu checkpoint được ghi **trước** khi data batch commit, có thể bỏ sót row.
- Nếu checkpoint được ghi **sau** batch commit ở transaction khác, có thể lặp lại batch khi crash giữa hai bước.
- Vì vậy, hoặc cần checkpoint và data update **cùng transaction**, hoặc migration phải **idempotent khi retry**.

### 10.4. Keyset pagination

Với primary key có thứ tự, có thể lấy:

~~~sql
SELECT id, display_name
FROM users
WHERE id > :last_processed_id
ORDER BY id
LIMIT 500;
~~~

Đây là **truy vấn minh họa với placeholder**, không phải SQL literal để copy nguyên vào PostgreSQL. Khi dùng keyset, phải xác định dữ liệu **được thêm/sửa/xóa đồng thời** ảnh hưởng gì:

- Nếu một row có `id < last_processed_id` được cập nhật bởi writer cũ sau khi job đã đi qua, scan một lần **không phát hiện**.
- Nếu ID mới xuất hiện sau khi bắt đầu, job có thể gặp hoặc bỏ qua tùy cách chốt phạm vi.
- Nếu ID không đơn điệu hoặc bị thay, checkpoint bằng ID có thể không phù hợp.

Cần **final reconciliation theo bất biến**, không chỉ báo “đã đi hết ID”.

### 10.5. Theo dõi tiến độ không chỉ đếm dòng

Ví dụ metric:

~~~text
backfill_rows_processed_total
backfill_rows_mismatched
backfill_batch_duration_ms
backfill_retries_total
database_replica_lag_seconds
database_lock_wait_ms
backfill_error_categories
~~~

Một con số “đã xử lý 10 triệu hàng” không chứng minh **10 triệu hàng đang đúng** nếu có writer khác đang tiếp tục thay nguồn cũ. Metric **đối chiếu sai khác sau cutover chuẩn bị** quan trọng hơn số rows đã chạm.

## 11. Bước chuyển reader và writer sang cột mới

Sau expand và backfill, thay đổi hành vi nên được kiểm soát qua **phiên bản ứng dụng/feature flag** và có tiêu chí rõ.

### 11.1. Giai đoạn bridge

~~~text
App v1:
  READ  display_name
  WRITE display_name

App v2 (bridge):
  READ  display_name
  WRITE display_name + public_name (cùng transaction)
~~~

Trong khi app v1 còn tồn tại, `public_name` không đáng tin 100% là mới nhất, vì v1 có thể thay `display_name` một mình. Vì thế ví dụ chọn **đọc cột cũ** khi còn mixed writers.

### 11.2. Drain writer cũ

Để chuyển an toàn:

- Xác nhận mọi app instance, worker, script cron, consumer và ad-hoc writer được nâng cấp hoặc ngừng ghi cũ.
- Xem **connection/transaction dài** có thể vẫn chạy code cũ.
- Bảo đảm các job queue cũ không bị replay với đường ghi chỉ cột cũ.
- Theo dõi truy vấn/cập nhật cột cũ ở nơi có telemetry thích hợp.

Không suy rằng “deploy dashboard xanh” có nghĩa **mọi tiến trình đã ngừng ghi cột cũ**.

### 11.3. Reconcile theo nguồn authoritative

Khi writer cũ đã hết và mọi writer còn lại ghi đồng bộ cả hai cột:

~~~sql
SELECT count(*) AS mismatched
FROM users
WHERE public_name IS DISTINCT FROM display_name;
~~~

Nếu còn mismatch, tiếp tục backfill/reconcile theo cơ chế đã kiểm chứng, phân tích những ngoại lệ và đo lại. Khi **không còn khác biệt** trong điều kiện writer đang tuân thủ hợp đồng, có thể chuyển read sang `public_name`.

### 11.4. Chuyển reader

~~~text
App v3:
  READ  public_name
  WRITE display_name + public_name (thời gian tương thích)
~~~

Giữ **dual-write** thêm một thời gian giúp rollback code về bridge app (đọc cột cũ) trong phạm vi hợp đồng. Cần xác định **đến bao giờ** hệ thống còn hỗ trợ phiên bản cũ; không nhất thiết phải dual-write vĩnh viễn.

### 11.5. Phân biệt rollback reader với rollback schema

Nếu chuyển reader sang `public_name` nhưng phát hiện lỗi hiển thị, có thể quay về đọc `display_name` **nếu dual-write bảo đảm cả hai luôn đúng**. Nhưng sau khi đã drop `display_name`, rollback ứng dụng cũ phụ thuộc cột ấy **không còn khả thi bằng một feature flag**.

### 11.6. “Dual read” có hai nghĩa

Một số đội nói *dual read* để chỉ:

- **Fallback:** đọc `new` nếu có, không thì đọc `old`.
- **Shadow compare:** đọc **cả old và new**, trả kết quả theo một nguồn authoritative nhưng **ghi metric khác biệt**.

Fallback `new-first` **có thể trả stale** khi old-only writers còn tồn tại. Shadow compare với nguồn authoritative được xác định rõ thường hữu ích hơn trong giai đoạn kiểm chứng.

## 12. Bước Contract: thu hẹp chỉ khi đã hết phụ thuộc

Sau khi xác minh code mới chỉ cần `public_name`, các bên khác không còn đọc/ghi `display_name`, và không còn rollback về phiên bản phụ thuộc cột cũ:

~~~sql
ALTER TABLE users
    DROP COLUMN display_name;
~~~

**Đây là bước phá tương thích**, không nên gộp vào release đầu tiên vừa thêm cột mới.

### 12.1. Điều kiện trước khi xóa

1. Các instance đang chạy không còn tham chiếu cột cũ.
2. Các background jobs, reporting, ETL, CDC, views, triggers, stored procedures được kiểm kê và chuyển.
3. Không còn luồng **ghi cột cũ** hoặc rollback code yêu cầu cột ấy.
4. Dữ liệu mới đã được backfill, đối chiếu và có chỉ số ổn định.
5. Nếu cần `NOT NULL`, tất cả row hợp lệ và ràng buộc đã được thiết lập đúng cách.
6. Backup và quy trình khôi phục đã được kiểm chứng.
7. Có thời điểm/khả năng xử lý DDL lock được chấp nhận.

### 12.2. Vì sao drop cần quy trình riêng?

Drop cột có thể:

- Làm hỏng code/report chưa cập nhật.
- Khiến rollback logic trở nên không còn khả thi.
- Ảnh hưởng replication, logical decoding hoặc consumer đọc schema.
- Có đặc tính lock/metadata/space reclamation tùy DB engine.

Một số engine không thu hồi ngay toàn bộ dung lượng vật lý khi drop metadata; việc reclaim có thể cần vacuum/rewrite/maintenance. Không suy “drop cột xong ổ đĩa chắc chắn nhỏ ngay”.

### 12.3. Giai đoạn hậu contract

Sau khi drop:

~~~text
App v4:
  READ  public_name
  WRITE public_name

DB:
  public_name TEXT NOT NULL
  không còn display_name
~~~

Ứng dụng v1 không còn được hỗ trợ. Kế hoạch rollback phải chuyển từ **quay về bản cũ** sang **roll-forward/sửa bản mới** hoặc khôi phục dữ liệu với đánh đổi đã được phê duyệt.

## 13. Thay đổi kiểu dữ liệu: cẩn thận với phép chuyển đổi

Giả sử bảng cũ lưu `price_float DOUBLE PRECISION`, nhóm muốn chuyển sang `price_minor BIGINT` (số đơn vị nhỏ nhất của đồng tiền). Việc ép kiểu đơn giản có thể làm mất tính chính xác hoặc hiểu sai giá trị.

### 13.1. Không dùng tiền dạng số thực nhị phân một cách thiếu kiểm soát

Trong nhiều ngôn ngữ, số thực nhị phân không biểu diễn chính xác mọi giá trị thập phân như `0.1`. Nếu schema cũ đã dùng `FLOAT`, migration cần:

- Xác định **đơn vị tiền và số chữ số thập phân** theo từng currency.
- Xác định luật làm tròn được chấp nhận.
- Kiểm tra phạm vi giá trị/overflow.
- Phân tích dữ liệu bất thường được ghi trong quá khứ.
- Đối chiếu các tổng tiền và chứng từ sau chuyển.

Không được tự giả định mọi currency đều có **hai** chữ số thập phân.

### 13.2. Shadow column

~~~sql
ALTER TABLE prices
    ADD COLUMN amount_minor BIGINT;
~~~

Sau đó backfill qua một phép biến đổi **được quy định rõ**:

~~~text
old price_float + currency
        |
        v
validate → convert with documented rounding
        |
        v
amount_minor
~~~

Nếu currency không được lưu hoặc dữ liệu float sai trước đây, migration có thể cần **nguồn tham chiếu bổ sung hoặc phân loại thủ công**, không thể chỉ nhân 100 rồi tuyên bố chính xác.

### 13.3. Đổi tên đơn giản khác đổi kiểu và đổi nghĩa

Với rename `display_name` → `public_name`, phép copy thường là **đồng nhất giá trị**. Với `price_float` → `amount_minor`, cần chứng minh một **mapping ngữ nghĩa**, đôi khi không thuận nghịch.

Những chuyển đổi không thuận nghịch khiến **rollback** khó hơn rất nhiều so với chuyển tên cột.

### 13.4. Thay JSON string bằng cấu trúc JSON

Giả sử cột `shipping_address TEXT` cũ lưu địa chỉ một dòng, còn schema mới muốn:

~~~json
{
  "street": "12 Duong A",
  "ward": "Phuong B",
  "city": "Thanh pho C",
  "country": "VN"
}
~~~

Không có thuật toán đơn giản nào đảm bảo tách đúng **mọi địa chỉ một dòng** thành street/ward/city, đặc biệt với địa chỉ lịch sử thiếu thông tin. Cần giữ **raw_address**, đặt trạng thái `NEEDS_REVIEW` hoặc cho phép dữ liệu thiếu theo hợp đồng, thay vì bịa giá trị để ép mọi record theo schema mới.

## 14. Ràng buộc dữ liệu: `NOT NULL`, `CHECK`, `UNIQUE`

Thêm ràng buộc làm schema phản ánh bất biến, nhưng cần kiểm tra **dữ liệu cũ** và **writer hiện tại**.

### 14.1. Đưa cột từ nullable sang NOT NULL

Thứ tự logic:

~~~text
1. Thêm cột nullable.
2. Cập nhật writers để luôn ghi giá trị hợp lệ.
3. Backfill và reconcile dữ liệu cũ.
4. Kiểm tra không còn NULL và dữ liệu sai.
5. Thêm/validate ràng buộc theo cơ chế DB.
6. Quan sát lỗi ghi và hiệu năng.
~~~

Ví dụ:

~~~sql
SELECT count(*) AS missing_names
FROM users
WHERE public_name IS NULL;
~~~

Khi bằng 0 và mọi writer đã tuân thủ hợp đồng, có thể cân nhắc:

~~~sql
ALTER TABLE users
    ALTER COLUMN public_name SET NOT NULL;
~~~

Trong PostgreSQL, bước này có **đặc tính lock/scan tùy phiên bản và ràng buộc sẵn có**. Không coi là miễn phí trên bảng lớn; có thể cần thiết kế validation theo phiên bản DB cụ thể.

### 14.2. CHECK constraint

Ví dụ không cho số lượng âm:

~~~sql
ALTER TABLE inventory
    ADD CONSTRAINT remaining_nonnegative
    CHECK (remaining >= 0);
~~~

Nhưng trong SQL, `CHECK (remaining >= 0)` có thể không loại `NULL` vì điều kiện đánh giá **UNKNOWN**, tùy semantics tiêu chuẩn của CHECK. Nếu muốn cột vừa **khác NULL** vừa **không âm**, cần **`NOT NULL`** hoặc một predicate kiểm tra phù hợp.

### 14.3. `NOT VALID` / `VALIDATE CONSTRAINT` theo PostgreSQL

Với một số loại constraint được PostgreSQL hỗ trợ, có thể tách bước **thiết lập ràng buộc cho dữ liệu mới** và **xác minh hàng cũ** bằng `NOT VALID` rồi `VALIDATE CONSTRAINT`:

~~~sql
ALTER TABLE inventory
  ADD CONSTRAINT remaining_nonnegative
  CHECK (remaining >= 0) NOT VALID;

ALTER TABLE inventory
  VALIDATE CONSTRAINT remaining_nonnegative;
~~~

Không áp dụng cú pháp này máy móc cho **mọi loại constraint**, mọi version PostgreSQL hoặc database khác. Cần kiểm tra thời gian quét, lock và tương tác giao dịch.

### 14.4. UNIQUE và dữ liệu trùng

Thêm `UNIQUE(email_normalized)` sẽ fail nếu dữ liệu cũ có **hai row cùng email theo phép chuẩn hóa**. Bước dedup phải có **quy tắc chọn bản chính, chuyển khóa tham chiếu, xử lý user ownership, sự đồng ý và audit**. Xóa bớt row ngẫu nhiên để tạo UNIQUE có thể vi phạm nghiệp vụ.

## 15. Thêm index trên dữ liệu lớn

Index giúp truy vấn nhanh hơn nhưng thêm index cũng tiêu thụ **I/O, CPU, dung lượng và chi phí ghi về sau**.

### 15.1. Chỉ mục thông thường

~~~sql
CREATE INDEX idx_orders_created_at
ON orders (created_at);
~~~

Lệnh này có thể ảnh hưởng hoạt động ghi và lock theo cơ chế DB. Không dùng trực tiếp trên bảng production rất lớn mà không đọc tài liệu engine.

### 15.2. `CREATE INDEX CONCURRENTLY` trên PostgreSQL

PostgreSQL cung cấp cơ chế tạo index đồng thời nhằm **giảm cản trở DML thông thường** trong nhiều tình huống:

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_created_at
ON orders (created_at);
~~~

Cần nhớ:

- Nó không chạy như lệnh DDL index bình thường **bên trong một transaction block explicit** trong PostgreSQL.
- Có thể **mất lâu hơn** và tiêu tốn tài nguyên; không phải “không ảnh hưởng production”.
- Nếu lỗi, có thể để lại **index không hợp lệ** cần kiểm tra/dọn.
- Cần xem các giới hạn của phiên bản PostgreSQL và migration tool.

### 15.3. Index trước hay sau backfill?

Không có một thứ tự tối ưu cho mọi workload. Index có thể tăng tốc các truy vấn backfill/validation nhưng cũng làm mỗi UPDATE **tốn thêm công ghi index**. Đưa index trước hay sau phải dựa trên **độ chọn lọc, số row, giải thuật quét, áp lực I/O và thời gian triển khai**.

### 15.4. Unique index không đồng nghĩa tất cả record hợp lệ

Unique chỉ chứng minh **không có hai giá trị trùng theo semantics index**. Nó không chứng minh email là có thật, user có quyền dùng email, hay mọi row đều có email nếu cột cho `NULL`. Hãy phân biệt **ràng buộc cấu trúc** với **xác thực nghiệp vụ**.

## 16. Khóa ngoại, đổi khóa chính và quan hệ dữ liệu

Khi thay đổi định danh, vấn đề không còn giới hạn trong một bảng.

~~~text
users.id
   ^
   |
orders.user_id  (foreign key)
   ^
   |
payments.order_id → orders.id
~~~

Nếu muốn đổi `users.id` từ số nguyên sang UUID, phải cân nhắc **mọi foreign key, API, event, cache key và dữ liệu external** đang chứa ID cũ.

### 16.1. Mẫu hai định danh trong thời gian chuyển tiếp

~~~text
users:
  id_legacy BIGINT
  id_uuid   UUID

orders:
  user_id_legacy BIGINT
  user_id_uuid   UUID (giai đoạn chuyển)
~~~

Trong migration có thể tạo ánh xạ **một-một**, backfill các reference, thêm index/constraint phù hợp, chuyển reader/writer, rồi mới bỏ ID cũ. Nếu một ID cũ có thể trỏ nhiều entity do dữ liệu lỗi, cần xử lý **mapping ambiguity** trước.

### 16.2. Referential integrity

Khi backfill `orders.user_id_uuid`, không chỉ kiểm tra cột khác NULL mà còn phải xác minh **UUID đích thực sự tồn tại** trong `users` và tương ứng đúng user cũ. Cần dùng FK/validation hoặc phép đối chiếu đủ mạnh, không chỉ so số bản ghi.

### 16.3. Tách bảng theo quan hệ một-nhiều

Đưa địa chỉ từ `users.shipping_address` sang bảng `addresses` một user có nhiều địa chỉ:

~~~text
Trước:
users(id, shipping_address)

Sau:
users(id)
addresses(id, user_id, address_text, is_default)
~~~

Thay đổi này còn thay **cardinality** (một địa chỉ thành nhiều địa chỉ), không chỉ di chuyển cột. Phải định nghĩa **địa chỉ mặc định, thứ tự, xóa user, đồng thời thêm địa chỉ và invariant không có hai địa chỉ mặc định**.

## 17. Biến đổi dữ liệu: mất mát, tính xác định và khả năng đảo ngược

Không phải mọi phép biến đổi đều có nghịch đảo.

### 17.1. Đổi chữ hoa/thường

~~~text
Input:  "ABC", "Abc", "abc"
Output: "abc", "abc", "abc"
~~~

Sau chuẩn hóa chữ thường, không thể khôi phục chính xác chữ gốc nếu không giữ bản cũ. Nếu email hoặc username dùng cho **định danh/unique**, cần xem semantics so sánh, Unicode case folding và chính sách nghiệp vụ, không chỉ `lower()`.

### 17.2. Ghép và tách

Ghép `first_name + " " + last_name` mất khả năng phân biệt một số trường hợp khi dấu cách hoặc thành phần tên không được định nghĩa rõ. Tách `full_name` bằng dấu cách đầu tiên càng không đủ cho mọi tên người. Có thể cần **giữ trường gốc và trạng thái review**, không tự điền thông tin suy đoán.

### 17.3. Timestamp/timezone

Nếu dữ liệu cũ lưu `2026-11-29 09:00` mà không có timezone, chuyển sang UTC cần biết **múi giờ gốc và quy tắc daylight saving**, không thể khẳng định 09:00 là 09:00 UTC. Với lịch làm việc địa phương, còn có khác biệt giữa **instant UTC** và **local wall time + timezone identifier**.

### 17.4. Dữ liệu không hợp lệ phải có luồng xử lý

Trong backfill, phân loại row:

~~~text
VALID             → convert và ghi target
MISSING_CONTEXT   → giữ raw, chờ bổ sung
AMBIGUOUS         → đưa vào review queue
INVALID           → log lỗi và cách phục hồi
REQUIRES_APPROVAL → xin quyết định nghiệp vụ
~~~

Không gán đại một giá trị mặc định cho tất cả row không xử lý được rồi coi migration **100% thành công**.

### 17.5. Chuyển dữ liệu nên là một hàm có hợp đồng

Khái niệm:

\[
f: D_{\text{old}} \rightarrow D_{\text{new}} \cup \{\text{NeedsReview},\text{Error}\}.
\]

Mục tiêu không phải ép mọi đầu vào thành giá trị mới; nó là **bảo toàn ý nghĩa, nhận diện trường hợp không thể chuyển đúng và không làm mất dữ liệu gốc khi chưa có quyết định**.

## 18. Viết một migration runner có thể dừng và tiếp tục

Một script backfill đáng tin phải có đặc tính:

1. **Không chạy một transaction khổng lồ** nếu quy mô dữ liệu khiến điều đó không phù hợp.
2. **Xử lý lỗi rõ ràng**, không nuốt lỗi kết nối hoặc lỗi dữ liệu rồi coi là thành công.
3. **Idempotent khi chạy lại** theo hợp đồng của conversion.
4. **Có kiểm soát tốc độ** và cơ chế dừng nếu ảnh hưởng hệ thống.
5. **Kiểm chứng nguồn và đích** trước khi chuyển luồng đọc.

### 18.1. Ví dụ Python dùng psycopg 3 và PostgreSQL

Đây là **mẫu tham khảo** nếu dự án đã cài `psycopg` phiên bản 3. Nó **không được chạy ở đây**, không tự truy cập production và cần được kiểm thử/mở rộng theo môi trường thật.

~~~python
import time
import psycopg

SQL_BATCH = """
WITH batch AS (
    SELECT id
    FROM users
    WHERE public_name IS DISTINCT FROM display_name
    ORDER BY id
    LIMIT %s
    FOR UPDATE SKIP LOCKED
)
UPDATE users AS u
SET public_name = u.display_name
FROM batch
WHERE u.id = batch.id
RETURNING u.id
"""


def migrate_pass(dsn: str, batch_size: int = 500) -> int:
    if not 1 <= batch_size <= 5000:
        raise ValueError("batch_size is outside approved range")

    total_updated = 0
    with psycopg.connect(dsn, autocommit=True) as conn:
        while True:
            # Mỗi batch có ranh giới transaction riêng.
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.execute(SQL_BATCH, (batch_size,))
                    updated_ids = [row[0] for row in cur.fetchall()]

            total_updated += len(updated_ids)
            if not updated_ids:
                break

            print(f"Updated this batch: {len(updated_ids)}")
            time.sleep(0.05)  # Throttle minh họa.

    return total_updated
~~~

**Giải thích:**

- `autocommit=True` kết hợp `with conn.transaction()` tạo **transaction rõ ràng cho từng batch** trong API psycopg 3; một batch lỗi sẽ không tự bị tính là thành công.
- Truy vấn chọn tối đa `batch_size` row cần reconcile; `RETURNING` ghi nhận số row được cập nhật.
- `time.sleep` minh họa throttle, **không phải thuật toán điều tốc theo tải thực**.
- Việc nhận `0` row chỉ kết thúc **lượt chạy hiện tại**, không chứng minh đã hoàn tất nếu còn row locked/writer cũ.

### 18.2. Vì sao không coi mẫu code là migration production-ready?

Mã còn thiếu:

- Cơ chế **pause/cancel** và giới hạn thời gian tổng.
- Lock timeout/statement timeout/connection retry với chính sách phân loại.
- Metrics, audit và checkpoint riêng nếu cần.
- Bảo vệ bằng read-only dry run/feature flag/approval theo quy trình triển khai.
- Kiểm tra concurrent writers đã chuyển phiên bản trước cutover.
- Kiểm tra trigger, FK, CDC và replication lag.
- Phương án giữ nguyên hoặc ghi rõ cách bảo toàn metadata khác.

Tuy script có thể chạy đúng trên một dataset nhỏ, nó **không nên được coi là một công cụ tự động an toàn cho mọi bảng**.

### 18.3. Giới hạn tải chủ động

Một hệ thống có thể quyết định:

~~~text
Nếu p95 query latency > ngưỡng:
    dừng/sleep backfill

Nếu replica lag > ngưỡng:
    giảm batch size hoặc tạm dừng

Nếu lỗi dữ liệu vượt ngưỡng:
    stop và điều tra; không bỏ qua hàng loạt
~~~

Ngưỡng cụ thể thuộc **SLO và hạ tầng của hệ thống**, không thể mặc định cùng một con số cho mọi database.

## 19. Transaction, lock và MVCC trong migration

Migration tác động vào DB trong lúc ứng dụng đang đọc/ghi, nên cần phân biệt **tính nguyên tử**, **cách ly** và **khả năng phục vụ**.

### 19.1. Transaction cho một batch

~~~sql
BEGIN;

UPDATE users
SET public_name = display_name
WHERE id BETWEEN 1001 AND 1500
  AND public_name IS DISTINCT FROM display_name;

COMMIT;
~~~

Với cơ chế transaction của PostgreSQL, nếu lỗi trước commit và transaction rollback, những thay đổi DML thuộc transaction đó không được commit. Điều này không đồng nghĩa toàn bộ migration nhiều batch là **một giao dịch duy nhất**.

### 19.2. Atomicity và tiến độ theo lô

Giả sử batch 1–10 đã commit, batch 11 lỗi:

~~~text
Batch  1 ✓
Batch  2 ✓
...
Batch 10 ✓
Batch 11 ✗
~~~

DB vẫn có thể đang ở trạng thái **đã chuyển một phần**. Ứng dụng cần chịu được **cả hai dạng dữ liệu trong khoảng chuyển tiếp**, hoặc migration phải được thực hiện trong maintenance window có hạn chế truy cập rõ ràng.

### 19.3. Long transactions

Một transaction dài có thể:

- Giữ locks lâu.
- Tăng số row versions chưa thu hồi trong MVCC.
- Tạo áp lực WAL/redo/undo.
- Gây replication lag.
- Khi rollback, có chi phí lớn theo engine.

Đó là lý do batch nhỏ thường dễ điều tiết hơn; nhưng quá nhỏ cũng tăng overhead commit/network. **Batch size là một tham số cần đo, không phải con số thần kỳ.**

### 19.4. Isolation level

Các mức isolation như `READ COMMITTED`, `REPEATABLE READ` và `SERIALIZABLE` có semantics và anomaly khác nhau theo DB. Với backfill chạy song song:

- Trong `READ COMMITTED`, nhiều câu SQL có thể quan sát các snapshot khác nhau.
- Các bản ghi bị writer khác sửa có thể tạo **wait, conflict hoặc được đánh giá lại điều kiện** theo cơ chế engine.
- `SERIALIZABLE` có thể phát hiện/abort giao dịch với lỗi serialization khi xung đột.

Chọn isolation không đủ nếu **thuật toán chuyển đổi** chưa đúng. Một bước scan đọc snapshot nhất quán vẫn có thể bỏ lỡ **những cập nhật phát sinh sau snapshot**, trừ khi có delta capture hoặc cơ chế cutover phù hợp.

### 19.5. DDL transaction

Một số DDL của PostgreSQL được thực thi **có transaction**; nhiều hệ quản trị khác có **implicit commit** hoặc giới hạn DDL transaction. Ngay trong PostgreSQL, `CREATE INDEX CONCURRENTLY` không chạy trong **transaction block explicit** như lệnh thường.

Do đó, khi thiết kế rollback, phải hỏi **DDL nào transactional trên engine/version này**; không suy tất cả thay đổi schema cùng rollback được như `UPDATE`.

### 19.6. Lock contention và deadlock

Nếu migration và ứng dụng khóa các bảng/hàng theo **thứ tự khác nhau**, có thể tạo deadlock:

~~~text
Migration giữ lock trên A, chờ B.
Application giữ lock trên B, chờ A.
~~~

Engine có thể chọn abort một transaction; script phải xử lý retry **có giới hạn và idempotent**, không tự giả định mọi lỗi khóa đều là lỗi vô hại. Thứ tự lock nhất quán, giao dịch ngắn và phân chia scope giúp giảm rủi ro.

### 19.7. MVCC không xóa chi phí lưu trữ

MVCC giúp các reader/transaction quan sát những phiên bản phù hợp, nhưng UPDATE có thể tạo **phiên bản row mới và áp lực vacuum/WAL**. Không suy “MVCC nên backfill 1 tỷ row miễn phí và không ảnh hưởng reader”.

## 20. Kiểm chứng sau migration: đúng số hàng chưa đủ

Một migration có thể báo “100% rows updated” mà vẫn sai:

~~~text
Row A: amount 10.50 → 1050  (đúng nếu đơn vị là cent)
Row B: amount 10.50 → 10    (sai)
Row C: amount missing → 0   (bịa dữ liệu)
~~~

### 20.1. Các lớp kiểm chứng

| Lớp | Câu hỏi | Kỹ thuật |
|---|---|---|
| **Completeness** | Có row nào chưa chuyển? | COUNT theo trạng thái, NULL/mismatch |
| **Type/range** | Giá trị mới có hợp lệ? | Check constraint, miền giá trị |
| **Semantic correctness** | Giá trị có giữ đúng ý nghĩa? | So sánh theo hàm chuyển đổi |
| **Referential integrity** | Khóa ngoại còn đúng? | FK/anti-join |
| **Uniqueness** | Có tạo ID/email trùng? | Unique constraint/dedup |
| **Performance** | Kết quả không phá query? | Query plan, latency, index |
| **Compatibility** | App cũ/mới còn đọc/ghi đúng? | Contract/integration tests |
| **Recovery** | Có thể phục hồi khi lỗi? | Restore rehearsal |

### 20.2. Đối chiếu dữ liệu nguồn–đích

Với rename giữ cùng nghĩa:

~~~sql
SELECT count(*) AS mismatched
FROM users
WHERE public_name IS DISTINCT FROM display_name;
~~~

Nếu `mismatched=0` tại một snapshot phù hợp, hai cột trùng nhau **tại thời điểm quan sát**. Để kết luận duy trì đúng sau đó, còn phải biết **mọi writer đang tiếp tục giữ bất biến**.

### 20.3. Đối chiếu phép biến đổi

Với một hàm chuyển đổi xác định `f`:

\[
\forall r \in D_{\text{valid}}:\quad
new(r)=f(old(r)).
\]

Những row `old` không hợp lệ theo đầu vào phải được **đếm riêng và xử lý có chủ đích**; không ẩn lỗi bằng `COALESCE(...,0)` khi 0 không có nghĩa chính xác.

### 20.4. Phát hiện mất quan hệ

Giả sử chuyển `orders.user_id` sang UUID. Một kiểm tra anti-join minh họa:

~~~sql
SELECT count(*) AS orphan_count
FROM orders AS o
LEFT JOIN users AS u
  ON o.user_id_uuid = u.id_uuid
WHERE u.id_uuid IS NULL;
~~~

Nếu `orders.user_id_uuid` chưa được backfill, truy vấn cũng đếm nó như orphan. Đây là điều mong muốn khi **không cho thiếu mapping**, nhưng nếu nghiệp vụ cho phép user bị xóa/guest order, cần phân loại ngoại lệ thay vì yêu cầu tất cả phải có FK.

### 20.5. Sampling và checksum

Sampling giúp phát hiện nhanh lỗi định dạng, nhưng **mẫu đúng không chứng minh mọi row đúng**. Checksum/hash của toàn bộ dữ liệu sau chuyển hữu ích với **phép chuyển đổi byte-for-byte**, nhưng với transformation thay biểu diễn cần so theo **canonical semantic form** trước khi hash.

### 20.6. Đếm dòng và so tổng

Với dữ liệu tài chính, có thể so:

~~~text
count(valid orders)
sum(amount) theo currency
sum(refund) theo currency
count(duplicate IDs)
count(missing references)
~~~

Không cộng trực tiếp các số tiền **khác currency** thành một tổng duy nhất rồi coi là đối chiếu đúng. Nếu có làm tròn, cần kiểm tra sai lệch từng row hoặc theo các đơn vị nghiệp vụ chấp nhận, không chỉ tổng chung có thể triệt tiêu lỗi.

### 20.7. Dual-read / shadow comparison

Trong thời gian chuyển, app có thể:

1. Trả kết quả cho người dùng từ **nguồn authoritative**.
2. Đọc kết quả từ cấu trúc mới ở chế độ shadow.
3. Ghi metric khác biệt theo loại dữ liệu.
4. Không để đường shadow gây side effect nghiệp vụ.

Lưu ý: truy vấn shadow có thể **tăng tải DB**, và nội dung khác biệt có thể chứa PII. Telemetry phải kiểm soát tài nguyên và bảo mật.

## 21. Backup, snapshot và khả năng phục hồi

Một migration có tác dụng phá hủy cần có kế hoạch bảo vệ dữ liệu. Nhưng câu “đã backup” chưa đủ nếu **chưa chứng minh restore được và restore tới thời điểm nào**.

### 21.1. Ba ý nghĩa thường bị trộn

- **Backup:** bản sao dữ liệu để phục hồi theo cơ chế và chính sách.
- **Snapshot:** điểm chụp trạng thái theo một phạm vi consistency của hệ thống lưu trữ/DB.
- **Point-in-time recovery (PITR):** khôi phục tới một thời điểm hoặc vị trí log hợp lệ bằng base backup và log cần thiết.

Một snapshot ổ đĩa **không mặc nhiên bảo đảm DB logic nhất quán** nếu chưa có cơ chế application-consistent/database-consistent tương ứng.

### 21.2. Phải kiểm thử restore

Kế hoạch:

1. Xác định RPO (**mức mất dữ liệu tối đa chấp nhận**) và RTO (**thời gian khôi phục mục tiêu**).
2. Chụp/ghi backup theo hợp đồng DB.
3. Khôi phục **trên môi trường cách ly**.
4. Kiểm tra schema, dữ liệu, khóa mã hóa, tài khoản và khả năng truy vấn.
5. Đo thời gian restore và đối chiếu với RTO.

Backup không thể sử dụng nếu thiếu khóa mã hóa, phần log WAL/redo bắt buộc hoặc quyền truy cập cần thiết.

### 21.3. Restore có thể làm mất các ghi hợp lệ sau thời điểm chụp

Giả sử snapshot được tạo lúc 10:00 và migration lỗi lúc 11:00. Quay toàn bộ DB về snapshot 10:00 có thể **xóa mất các đơn hàng hợp lệ từ 10:00 đến 11:00**. Đây là một hành động có hậu quả nghiệp vụ nghiêm trọng.

Do đó **rollback schema** và **restore dữ liệu toàn hệ** không tương đương. Phải đánh giá khả năng **roll-forward**, PITR/replay, giữ bảng shadow và kế hoạch hòa giải dữ liệu.

### 21.4. Backup không thay thế thiết kế migration

Ngay cả có backup, app v1 và v2 vẫn có thể tranh chấp khi schema không tương thích, và restore không giải quyết triệt để vấn đề logic. **Backup là lớp phòng vệ cuối**, không phải lý do bỏ qua expand/contract và kiểm chứng.

## 22. Rollback, roll-forward và trạng thái sau lỗi

**Rollback** thường có nhiều ý:

1. **Rollback một transaction:** engine hủy thao tác chưa commit.
2. **Rollback phiên bản ứng dụng:** deploy lại code cũ.
3. **Rollback schema:** phục hồi cấu trúc cũ.
4. **Khôi phục dữ liệu:** dùng backup/log để quay lại trạng thái trước đó.

Các phương án có **điều kiện và tác động khác nhau**.

### 22.1. Một migration không đảo ngược được

Ví dụ v2 bỏ `raw_address` sau khi chỉ giữ cấu trúc địa chỉ tách trường. Nếu phép tách **mất thông tin**, rồi muốn quay về dữ liệu nguyên văn cũ, việc tạo lại cột `raw_address TEXT` không khôi phục được nội dung đã mất.

~~~text
old raw string → parsed fields
              (một số thông tin bị bỏ)

Thêm lại cột raw_string ≠ khôi phục raw values.
~~~

**Down migration** tạo lại schema có thể thành công nhưng dữ liệu vẫn không đúng bản gốc.

### 22.2. Reversible và irreversible change

| Loại | Ví dụ | Rollback khả thi đến đâu? |
|---|---|---|
| Thêm cột mới chưa ai dùng | `ADD COLUMN debug_note` | Có thể bỏ cột nếu thật sự không có dữ liệu cần giữ |
| Đổi tên qua bridge | `display_name` → `public_name` | Có thể quay code nếu còn dual-write và cột cũ |
| Ép kiểu mất phần lẻ | Decimal → integer | Không phục hồi phần lẻ từ số mới |
| Chuẩn hóa nhiều giá trị thành một | Lowercase/canonicalization | Có thể không đảo ngược |
| Xóa hàng trùng | Dedup | Cần bản sao/ánh xạ để phục hồi |
| Đổi ID dùng trong hệ ngoài | Integer → UUID | Cần mapping bền và phối hợp |

### 22.3. Roll-forward

**Roll-forward** nghĩa là tiếp tục đưa hệ về một trạng thái mới **đúng**, có thể sửa lỗi conversion, bù dữ liệu, chạy lại batch hoặc triển khai code tương thích, thay vì cố quay toàn bộ hệ về trạng thái đã mất.

Đây thường là chiến lược thực tế khi dữ liệu mới đã được ghi hợp lệ dưới schema mới và không thể đưa app cũ chạy trở lại.

### 22.4. Stop-the-world có thể là quyết định đúng

Không phải mọi thay đổi đều phải online hoàn toàn. Nếu hệ nhỏ, tính đúng rất quan trọng và maintenance window được chấp nhận, có thể:

~~~text
Thông báo bảo trì
  → Dừng writers
  → Backup/restore point
  → Chạy migration và verify
  → Nâng cấp tất cả thành phần
  → Mở lại
~~~

Lựa chọn này có **downtime có kế hoạch**, đổi lại giảm version skew và concurrent writes. “Zero downtime” không phải tiêu chuẩn duy nhất; phải xét **rủi ro, chi phí và yêu cầu sản phẩm**.

## 23. Migration files, version history và CI/CD

Trong dự án có nhiều người phát triển, schema changes thường được lưu thành các **migration file có thứ tự**:

~~~text
001_create_users
002_add_public_name
003_add_public_name_constraint
004_drop_display_name
~~~

Số hoặc timestamp trong tên chỉ là **cách sắp xếp**, không tự bảo đảm migration đúng hoặc chạy theo dependency graph phù hợp.

### 23.1. Lịch sử migration

Một migration runner thường lưu **bảng lịch sử** cho biết migration nào đã chạy thành công, phiên bản/checksum và thời điểm, tùy công cụ. Khi deploy:

- Nếu migration chưa áp dụng, tool có thể chạy theo thứ tự.
- Nếu migration đã áp dụng, tool có thể bỏ qua hoặc kiểm tra checksum.
- Nếu file migration đã chạy bị sửa sau đó, các môi trường có thể **lệch lịch sử**, gây lỗi checksum hoặc schema drift.

Quy tắc thực hành thường là **không tự ý sửa nội dung migration đã áp dụng ở môi trường chung**; tạo migration tiếp theo để sửa.

### 23.2. Một migration script có nhiều trách nhiệm

Tránh trộn một thay đổi phá tương thích như **drop cột** với một **deploy app mới** mà chưa chứng minh rollout không có version skew. Tách các mốc:

~~~text
Release 1: Add nullable column.
Release 2: Bridge code writes both.
Job:       Backfill & reconcile.
Release 3: Read new; retain old write for rollback window.
Release 4: Stop old write, tighten constraint.
Release 5: Drop old column when all dependencies retired.
~~~

Những release có thể cách nhau giờ/ngày/tuần theo rủi ro và tần suất deploy. Đây không phải thời lượng bắt buộc.

### 23.3. Code review migration

Một review tốt không chỉ xem SQL đúng cú pháp mà còn hỏi:

- Query có phải scan/rewrite toàn bảng?
- DDL lấy lock nào và có thể đợi bao lâu?
- Có mặc định/nullable/compatibility với code cũ không?
- Data backfill có thể chạy lại và bị dừng không?
- Có kiểm chứng chính xác dữ liệu không?
- Có plan khi partial failure, replica lag, rollback không?

### 23.4. CI test với schema lịch sử

Một pipeline có thể kiểm tra:

~~~text
Create DB at schema v1
    |
    v
Insert fixtures from v1
    |
    v
Apply migrations v2→v3
    |
    v
Run v2/v3 compatibility tests
    |
    v
Check invariants & query behavior
~~~

Chỉ khởi tạo database từ **schema mới nhất** sẽ bỏ qua rất nhiều lỗi chỉ xuất hiện khi nâng cấp dữ liệu cũ qua từng bước.

## 24. Replication, CDC và dữ liệu phái sinh

Một database production có thể có **replica**, **change data capture (CDC)**, search index và data warehouse. Khi schema đổi, những hệ ấy có thể **chậm hơn database chính**.

### 24.1. Replica lag

Backfill hàng triệu rows có thể sinh nhiều WAL/binlog, khiến replica không theo kịp. Nếu read traffic lấy từ replica, sau khi ghi cột mới ở primary, client có thể vẫn đọc **giá trị cũ** trên replica trong một khoảng.

Không suy rằng query validation trên một replica đang lag chứng minh trạng thái primary hiện tại; kiểm tra **replication offset/lag và nguồn đọc**.

### 24.2. Change Data Capture

CDC stream ghi lại thay đổi từ DB để đưa tới nơi khác:

~~~text
Primary DB → WAL/binlog → CDC connector → Event stream → Search index
~~~

Nếu connector hoặc consumer giả định bảng chỉ có `display_name`, khi schema thêm/xóa cột, nó có thể lỗi giải mã hoặc thay đổi nghĩa dữ liệu downstream. Cần:

- Kiểm tra compatibility của event/schema.
- Đổi consumer trước khi drop field cũ.
- Theo dõi lag và lỗi connector.
- Xử lý event cũ còn tồn tại trong stream hoặc lưu trữ lâu dài.

### 24.3. Double-write problem

Giả sử ứng dụng thực hiện:

~~~text
1. UPDATE database.
2. Publish event to message broker.
~~~

Nếu DB commit thành công nhưng process crash trước bước 2, event bị thiếu. Nếu publish event trước và DB commit lỗi, event có thể mô tả một thay đổi chưa xảy ra. Đây là vấn đề **hai hệ ghi độc lập không có transaction chung**.

### 24.4. Transactional outbox

Một kỹ thuật là ghi **business row và outbox event cùng một DB transaction**, sau đó worker đọc outbox và gửi broker:

~~~text
DB transaction:
  UPDATE orders
  INSERT outbox_event
  COMMIT
          |
          v
Outbox publisher → Broker → Consumers
~~~

Phương pháp này giúp tránh mất event do crash giữa **DB commit và thông báo ý định publish**, nhưng vẫn cần xử lý **gửi trùng, ack mất, thứ tự theo key, dedup, replay và dọn outbox**. Không đồng nghĩa **exactly-once effect end-to-end** nếu consumer không idempotent.

### 24.5. Search index là dữ liệu phái sinh

Khi đổi trường sản phẩm từ `category_name` sang `category_id`, search index có thể cần **reindex**. Các record cũ trong index không tự chuyển chỉ vì DB đã đổi schema.

Một chiến lược là tạo **index phiên bản mới**, backfill/reindex, so sánh kết quả, đổi alias/route sang index mới khi hoàn tất; sau đó mới dọn index cũ. Tính atomicity của đổi alias và khả năng rollback phụ thuộc search engine.

## 25. Tiến hóa schema của sự kiện và thông điệp

Trong hệ thống dùng hàng đợi/message broker, một producer có thể đã gửi sự kiện **phiên bản cũ**, còn consumer mới được triển khai sau. Nếu broker giữ event trong vài ngày hoặc event log cho phép replay nhiều năm, consumer mới vẫn có thể gặp **dữ liệu rất cũ**.

~~~text
Producer v1 ─── UserCreated V1 ──┐
                                 ├── Broker / Event log ──> Consumer v3
Producer v2 ─── UserCreated V2 ──┘
~~~

Đây là một dạng schema evolution **ngoài database**, thường không thể giải quyết bằng một lần `ALTER TABLE`.

### 25.1. Một event có version rõ ràng

~~~json
{
  "event_id": "evt-1001",
  "event_type": "UserCreated",
  "schema_version": 1,
  "payload": {
    "user_id": "u-42",
    "display_name": "Lan"
  }
}
~~~

Phiên bản mới có thể là:

~~~json
{
  "event_id": "evt-1002",
  "event_type": "UserCreated",
  "schema_version": 2,
  "payload": {
    "user_id": "u-43",
    "display_name": "Minh",
    "locale": "vi"
  }
}
~~~

Nếu `locale` là optional và consumer v1 **bỏ qua unknown fields** theo hợp đồng, nó có thể vẫn đọc v2. Nếu consumer v1 cấu hình decoder strict để từ chối mọi trường không biết, **không có bảo đảm forward compatibility**.

### 25.2. Thêm trường required

Giả sử v3 thêm `tenant_id` bắt buộc. Consumer v3 replay v1/v2 không có trường này thì phải:

- Có **default đúng nghiệp vụ** và được quy định.
- Tra cứu metadata lịch sử nếu đáng tin.
- Hỗ trợ adapter theo version cũ.
- Hoặc đánh dấu record **không thể chuyển tự động**.

Không nên mặc định mọi event cũ thuộc tenant hiện tại chỉ để decoder chạy qua.

### 25.3. Schema registry

Một **schema registry** có thể quản lý các phiên bản schema và kiểm tra quy tắc tương thích theo nhóm/subject và cấu hình. Nhưng:

- Quy tắc **BACKWARD/FORWARD/FULL** cần đọc theo định nghĩa cụ thể của registry.
- Chế độ **transitive** khác kiểm tra chỉ với phiên bản gần nhất.
- Kiểm tra kiểu trường không nhất thiết hiểu toàn bộ **ngữ nghĩa nghiệp vụ**.
- Consumer có thể còn bug trong việc xử lý trường optional/null.

Registry là **bộ phận của hệ thống kiểm soát thay đổi**, không phải phép chứng minh mọi consumer thực tế đều tương thích.

### 25.4. Avro, Protobuf, JSON Schema và kiểu dữ liệu

| Cơ chế | Điểm đáng chú ý | Rủi ro khi tiến hóa |
|---|---|---|
| **JSON + JSON Schema** | Cấu trúc tự mô tả theo tên trường; schema có thể ràng buộc | Strict validators, required/new properties, kiểu thay đổi |
| **Apache Avro** | Reader/writer schema resolution theo quy tắc | Field default, union, rename/alias và evolution rules |
| **Protocol Buffers** | Field number/tag là danh tính quan trọng trên wire | Tái dùng tag cũ, đổi wire type, enum unknown, presence |
| **Custom binary format** | Có thể rất tối ưu, tùy giao thức | Khó bỏ qua field mới nếu không thiết kế framing/versioning |

**Không chuyển máy móc quy tắc JSON sang Protobuf/Avro.** Ví dụ, khi phát triển Protobuf, giữ ổn định **field number** quan trọng; việc đổi tên field trong source có ngữ nghĩa khác với việc đổi tag/wire type. Khi xóa trường, thường cần **reserve field number/name** theo quy tắc tương ứng để tránh sử dụng lại gây diễn giải sai dữ liệu lịch sử.

### 25.5. Enum và trường hợp không biết

Ban đầu:

~~~text
OrderStatus = PENDING | PAID
~~~

Sau này thêm `PARTIALLY_REFUNDED`. Consumer cũ có thể:

- Fail khi gặp giá trị mới.
- Mapping sai thành trạng thái mặc định `PAID`.
- Hoặc đưa vào trạng thái **UNKNOWN** có xử lý an toàn.

Chọn hành vi phụ thuộc nghiệp vụ. Với giao dịch tiền, tự coi trạng thái không biết là `PAID` có thể gây quyết định sai; tốt hơn là **không phê duyệt hành động khi không hiểu trạng thái**.

### 25.6. Adapter đọc dữ liệu lịch sử

~~~python
def normalize_user_created(event: dict) -> dict:
    version = event["schema_version"]
    payload = event["payload"]

    if version == 1:
        return {
            "user_id": payload["user_id"],
            "display_name": payload["display_name"],
            "locale": None,  # Không tự bịa locale.
        }
    if version == 2:
        return {
            "user_id": payload["user_id"],
            "display_name": payload["display_name"],
            "locale": payload.get("locale"),
        }
    raise ValueError(f"Unsupported schema version: {version}")
~~~

Đây là **minh họa**; input production còn phải được xác thực kiểu/trường và bảo vệ trước payload độc hại hoặc thiếu trường. Việc **từ chối version không hỗ trợ** rõ ràng thường an toàn hơn âm thầm diễn giải sai.

### 25.7. Event schema và business-event identity

Không đánh đồng `schema_version=2` với `event_id` hoặc `aggregate_version`. Chúng có mục đích khác:

- `schema_version`: cách **đọc/diễn giải payload**.
- `event_id`: nhận diện một **sự kiện duy nhất**, hỗ trợ dedup.
- `aggregate_version`: vị trí/thứ tự cập nhật của một entity theo giao thức.

Một sự kiện có thể dùng schema v2 trong khi aggregate đã ở version 300. Dùng lẫn ba loại version dễ gây lỗi replay và concurrency.

### 25.8. Event replay cần giữ công cụ đọc cũ

Nếu event log được giữ 5 năm, consumer v5 muốn dựng lại trạng thái từ đầu phải hiểu **mọi dạng sự kiện còn nằm trong log**, hoặc có một quy trình upgrade event/snapshot đã được kiểm chứng. Xóa adapter v1 ngay khi producer v1 dừng có thể phá **recovery và audit**, dù lưu lượng trực tiếp đã dùng schema mới.

## 26. API compatibility và các client nâng cấp chậm

Ứng dụng di động có thể chưa cập nhật trong nhiều tháng; đối tác dùng API cũ có thể phụ thuộc hợp đồng đã công bố. Đây là một dạng **version skew kéo dài**.

### 26.1. Thêm field trong response

Response v1:

~~~json
{"id": 42, "name": "Lan"}
~~~

Response v2:

~~~json
{"id": 42, "name": "Lan", "avatar_url": null}
~~~

Client cũ chỉ tương thích nếu **cho phép field mới** và không diễn giải `avatar_url=null` sai theo một kỳ vọng khác. Một client được generate từ strict schema có thể cần thay đổi trước khi server bắt đầu gửi v2.

### 26.2. Đổi field là breaking nếu client còn dùng

Không thay đột ngột:

~~~text
GET /users/42 response:
  {"name":"Lan"}  →  {"public_name":"Lan"}
~~~

nếu client cũ còn đọc `name`. Có thể:

1. Giữ field cũ trong một giai đoạn.
2. Thêm field mới và tài liệu hóa.
3. Đo/kiểm kê client còn dùng field cũ nếu quan sát được.
4. Tạo version API mới hoặc kế hoạch deprecation.
5. Loại field cũ sau mốc được thỏa thuận.

### 26.3. URL version không tự bảo đảm compatibility

`/v1/users` và `/v2/users` tạo không gian tên dễ phân biệt, nhưng **bạn vẫn phải duy trì code và dữ liệu cho hai phiên bản** theo hợp đồng. Đặt một số `v2` trong URL không giải quyết các consumer cũ, dữ liệu lịch sử hay yêu cầu bảo mật.

### 26.4. Deprecation

Một thay đổi có quy trình rõ thường có:

- Ngày công bố field/API mới.
- Thời gian hai phiên bản cùng được hỗ trợ.
- Tài liệu chuyển đổi và mẫu response.
- Kênh trao đổi với consumer/đối tác.
- Mốc ngừng hỗ trợ và điều kiện cắt luồng cũ.

Không xóa endpoint hay trường chỉ vì **team nội bộ đã cập nhật**, khi còn hợp đồng với client ngoài tổ chức.

### 26.5. Semantic compatibility của enum

API thêm trạng thái `REVERSED` vào đơn hàng. Client cũ có thể vẫn parse JSON nhưng code có một switch chỉ nhận `PAID` và `FAILED`. Nó có thể crash hoặc xử lý nhầm. **Decoder không lỗi không đồng nghĩa hành vi nghiệp vụ vẫn đúng.**

## 27. File format và dữ liệu lưu trữ ngoài database

Schema evolution còn xảy ra với CSV, JSON, Parquet, Avro, file backup, cấu hình và hồ sơ xuất sang đối tác.

### 27.1. CSV và tiêu đề cột

Ví dụ v1:

~~~csv
id,name,email
101,Lan,lan@example.test
~~~

V2:

~~~csv
id,public_name,email
101,Lan,lan@example.test
~~~

Nếu consumer truy cập cột theo **tên header**, việc đổi `name` thành `public_name` là breaking. Nếu consumer dùng **vị trí cột thứ hai**, thêm một cột ở đầu còn có thể nghiêm trọng hơn. CSV không tự ghi kèm một hệ kiểu và evolution protocol mạnh; cần **data contract** giữa producer và consumer.

### 27.2. JSON file cũ được lưu nhiều năm

Một ứng dụng phiên bản mới đọc cấu hình cũ:

~~~json
{"retry_count": 3}
~~~

Schema mới có thêm `timeout_ms`. Nếu không có trường đó, loader cần **default hợp lý và xác định**, hoặc báo cần người dùng nhập. Không được tự gán `timeout_ms=0` nếu 0 nghĩa là vô hạn và làm thay đổi ngữ nghĩa an toàn.

### 27.3. Columnar formats và partitions

Với data lake/warehouse, một tập dữ liệu có thể chứa nhiều partition được ghi bởi nhiều phiên bản schema:

~~~text
data/year=2024/part-001.parquet  (schema v1)
data/year=2025/part-010.parquet  (schema v2)
data/year=2026/part-020.parquet  (schema v3)
~~~

Một engine có thể có cơ chế **schema evolution/merging** trong phạm vi cụ thể, nhưng không nên suy mọi phép đổi tên/kiểu đều tự được đọc đúng. Cần kiểm tra **column IDs, field names, partition schema và catalog metadata** theo định dạng/table format đang dùng.

### 27.4. Format version trong header

Một file nhị phân có thể mang:

~~~text
MAGIC | FORMAT_VERSION | LENGTH | PAYLOAD | CHECKSUM
~~~

Reader dùng version để chọn decoder; length để biết ranh giới và checksum để phát hiện một số lỗi thay đổi byte. **Checksum không phải chữ ký xác thực**, không chứng minh người gửi đáng tin hoặc dữ liệu không bị cố ý thay đổi. Nếu cần chống giả mạo, cần **cơ chế xác thực mật mã** phù hợp.

### 27.5. Quá trình xuất và nhập dữ liệu

Một export job viết file v2 thành công không đồng nghĩa import tool v1 của đối tác đọc được. Nên có **compatibility fixtures và round-trip tests**, bao gồm Unicode, NULL, delimiter, kiểu số, encoding, timezone, thứ tự cột và phiên bản format.

## 28. Cache, tìm kiếm và báo cáo khi schema đổi

Các bản sao dữ liệu có vòng đời riêng:

~~~text
Database v2
   ├── App cache (có thể giữ object v1)
   ├── Search index (có thể còn field v1)
   ├── Warehouse table (ETL chậm hơn)
   ├── CDN/API cache (response theo schema v1)
   └── Mobile offline data (v1 trong nhiều tháng)
~~~

### 28.1. Cache key/version

Nếu cache cũ lưu:

~~~json
{"id": 101, "display_name": "Lan"}
~~~

nhưng code mới kỳ vọng `public_name`, việc đọc từ cache có thể lỗi dù database đã chuyển. Có thể:

- Đặt **version trong cache key**, ví dụ `user:101:v2`.
- Viết adapter đọc cả v1/v2.
- Invalidate có kiểm soát khi chuyển.
- Chọn TTL sao cho cửa sổ tồn tại hai dạng được quản lý.

Không làm invalidation tràn lan nếu backend không chịu được **cache stampede** sau purge.

### 28.2. Search index migration

Một chiến lược thường dùng:

~~~text
Build search-index-v2
    |
    v
Backfill / replay updates
    |
    v
Compare result count & selected queries
    |
    v
Switch read alias to v2
    |
    v
Retire search-index-v1 later
~~~

Trong lúc reindex, các thay đổi mới vào database vẫn phải **được phản ánh** ở index mới qua CDC/delta replay hoặc một cơ chế đồng bộ tương đương, nếu không cutover sẽ làm mất các cập nhật gần nhất.

### 28.3. Analytics và định nghĩa metric

Đổi cột `status` từ `PENDING/PAID` thành `NEW/APPROVED/SETTLED` có thể thay nghĩa của **“doanh thu đã thanh toán”** trong dashboard. Không đủ để đổi tên trường trong ETL; phải thống nhất **công thức metric**, mapping lịch sử và mốc thay đổi.

### 28.4. Schema drift

**Schema drift** là sự khác biệt giữa cấu trúc được kỳ vọng và cấu trúc thật ở môi trường/dataset. Nguyên nhân có thể là sửa tay production, migration thất bại một phần, consumer tạo cột riêng hoặc dữ liệu lịch sử nhiều version.

Theo dõi drift bằng **schema metadata, migration history, contract tests và kiểm kê dữ liệu**, không dựa vào giả định môi trường staging và production luôn giống nhau.

## 29. Bảo mật, riêng tư và dữ liệu nhạy cảm trong migration

Migration thường cần đọc nhiều dữ liệu, bao gồm thông tin cá nhân, lịch sử tài chính hoặc token. Đây là một tác vụ **quyền cao**, không nên chạy như một script thử nghiệm thiếu kiểm soát.

### 29.1. Principle of least privilege

Tài khoản migration chỉ nên có **quyền cần thiết cho tác vụ** trong phạm vi/thời gian thích hợp. Không đặt mật khẩu production vào source code, SQL file hoặc log. Cần quản lý secret bằng cơ chế cấu hình/an toàn được tổ chức chấp nhận.

### 29.2. Log không chứa dữ liệu nhạy cảm

Không ghi hàng triệu dòng:

~~~text
user_id=101 email=... phone=... raw_address=...
~~~

chỉ để theo dõi tiến độ. Ưu tiên **counts, lỗi phân loại, ID đã băm/ẩn khi phù hợp và correlation IDs**; nếu cần log mẫu lỗi dữ liệu, dùng cơ chế hạn chế truy cập và retention rõ.

### 29.3. Pseudonymization và encryption changes

Chuyển dữ liệu sang mã hóa mới có thể cần:

- Khóa cũ và khóa mới được quản lý riêng.
- Version của thuật toán/format mã hóa.
- Thử giải mã đúng dữ liệu lịch sử.
- Quy trình rotate/rollback không làm mất khả năng đọc.
- Kiểm tra key availability khi restore backup cũ.

**Không xóa khóa cũ chỉ vì writer mới đã dùng khóa mới** nếu record, backup hoặc event cũ còn cần giải mã.

### 29.4. Xóa dữ liệu đúng quy định

Backfill sang bảng hoặc index mới có thể tạo **bản sao PII bổ sung**. Khi có yêu cầu xóa theo chính sách, cần kiểm kê **đích mới, bảng tạm, cache, data lake và log**, không chỉ xóa record ở bảng cũ.

Với backup bất biến hoặc retention bắt buộc, quy trình xóa có thể có ngoại lệ/chính sách pháp lý riêng; không tự hứa “xóa khỏi mọi backup ngay lập tức” nếu hệ thống không có khả năng ấy.

### 29.5. Audit sự kiện thay đổi

Một bản ghi migration audit nên nói được:

- Ai đã phê duyệt thay đổi?
- Version nào của script được áp dụng?
- Dataset, phạm vi, thời điểm và số row đã chuyển?
- Có lỗi/ngoại lệ nào chưa xử lý?
- Kết quả validation trước/sau thế nào?

Audit giúp **truy vết và kiểm toán**, nhưng cần bảo vệ khỏi sửa trái phép và không lưu secret ngoài nhu cầu.

## 30. Quan sát, SLO và ngưỡng dừng khi migration chạy thật

Một migration “an toàn” phải có tín hiệu phát hiện khi gây ảnh hưởng user hoặc tính đúng dữ liệu.

| Nhóm | Metric/kiểm tra | Khi xấu đi thì làm gì? |
|---|---|---|
| Database | CPU, IOPS, WAL/binlog, lock wait, replication lag | Throttle/pause, kiểm tra engine |
| Ứng dụng | P95/P99 latency, error rate, timeout | Dừng batch, kiểm tra dependency |
| Dữ liệu | Row mismatch, NULL bất hợp lệ, orphan FK | Dừng cutover, đối chiếu |
| Backfill | Batch duration, retries, rows/s, error types | Điều chỉnh kích thước/điều tra |
| Consumer | Decode failures, DLQ, event lag | Dừng thay schema phá tương thích |
| Cache/search | Rebuild lag, cache miss storm, query divergence | Kiểm soát chuyển route, backfill tiếp |
| Recovery | Backup status, restore drill, RPO/RTO | Không contract khi chưa sẵn sàng |

### 30.1. Cửa sổ quan sát

Một metric `mismatch=0` tại một thời điểm không chứng minh đúng vĩnh viễn nếu writer cũ có thể chạy lại. Có thể đợi **cửa sổ ổn định** với telemetry xác nhận không còn request theo đường cũ và không còn dữ liệu lệch, sau đó mới contract.

### 30.2. Go/no-go gate

Ví dụ điều kiện cutover:

~~~text
Go nếu:
  - toàn bộ writer thuộc release tương thích;
  - mismatched_rows = 0 theo kiểm tra đủ tin cậy;
  - dữ liệu ngoại lệ đã xử lý hoặc phê duyệt rõ;
  - p95 latency và error rate trong SLO;
  - replica/CDC lag dưới ngưỡng;
  - backup/restore readiness đạt;
  - owner vận hành xác nhận có thể dừng/revert flag.

Nếu thiếu điều kiện quan trọng → NO-GO.
~~~

Các ngưỡng số cụ thể phải lấy từ **SLO/đặc tính hệ thống**, không bịa một giá trị mặc định áp dụng toàn tổ chức.

### 30.3. Canary migration

Có thể thử trên **tập nhỏ đại diện** trước, ví dụ một shard hoặc phần trăm record:

1. Kiểm tra dữ liệu thực có bất thường không.
2. Đo lock và write amplification.
3. Đối chiếu kết quả và lỗi conversion.
4. Thử dừng/chạy lại.
5. Tăng dần phạm vi sau khi đạt.

Canary không thay thế validation toàn bộ: dataset nhỏ có thể không chứa các edge case hiếm.

## 31. Kiểm thử migration: không chỉ chạy SQL rồi thấy không báo lỗi

Kiểm thử cần bám **đầu vào thực tế**, **dữ liệu lịch sử** và **điều kiện phiên bản chồng lấn**.

### 31.1. Phân nhóm test

| Nhóm test | Cần xác nhận | Ví dụ |
|---|---|---|
| **Unit test conversion** | Hàm chuyển giá trị đúng | Đổi đơn vị tiền, timezone |
| **Schema test** | DDL từ v1 lên v2 đúng | Cột, constraint, index có mặt |
| **Compatibility test** | Producer/consumer cũ–mới giao tiếp được | V1 event → V2 decoder |
| **Backfill integration** | Dữ liệu thật cũ được chuyển đúng | Seed v1, chạy batch, so |
| **Concurrency test** | Writer chạy song song không mất cập nhật | Ghi đổi tên khi backfill |
| **Resume/idempotency test** | Job crash rồi chạy lại an toàn | Stop sau batch 5 |
| **Performance test** | Lock/latency/lag trong giới hạn | Dataset lớn, tải read/write |
| **Recovery rehearsal** | Restore/roll-forward được | Khôi phục trên môi trường cô lập |
| **Security test** | Không lộ PII, quyền đúng | Log và backup access |

### 31.2. Kiểm thử trên dữ liệu cũ

Không chỉ tạo database mới nhất và test ứng dụng v3. Một bài test migration nên:

~~~text
Tạo schema v1
  → Nạp fixture v1 với edge cases
  → Chạy migration expand
  → Khởi chạy code bridge tương thích
  → Backfill
  → Kiểm chứng dữ liệu
  → Chuyển reader sang new schema
  → Kiểm thử contract (trong môi trường test)
~~~

### 31.3. Fixture bao gồm ca biên

Ví dụ cho tên người dùng:

- Chuỗi Unicode tiếng Việt có dấu.
- Chuỗi rỗng (nếu schema cũ cho phép).
- Tên dài tới giới hạn.
- Tên có dấu cách/emoji.
- Tên được cập nhật khi backfill đang chạy.
- Row bị xóa hoặc được tạo trong lúc quét.
- Tên trùng nhiều người nhưng ID khác.

Nếu migration có địa chỉ/tiền/ngày giờ, cần thêm **NULL, rounding, overflow, timezone/DST, missing currency, dữ liệu ngoại lệ** theo domain.

### 31.4. Property-based test của conversion

Thay vì chỉ kiểm tra ba dữ liệu mẫu, có thể mô tả bất biến:

\[
\forall x \in D_{\text{valid}}:\quad
validate(f(x))=\mathrm{true}.
\]

Với phép chuyển đổi thuận nghịch được thiết kế:

\[
decode(encode(x))=x
\]

trong phạm vi dữ liệu hợp lệ và chuẩn hóa đã công bố. Nhưng không áp dụng điều kiện round-trip bằng nhau tuyệt đối cho **phép chuẩn hóa mất thông tin** hoặc **encoding có dạng tương đương về ngữ nghĩa nhưng khác byte**; cần chọn phép so thích hợp.

### 31.5. Kiểm thử interleaving

Một test đồng thời có thể ép:

~~~text
T1: backfill đọc old value = "Lan"
T2: app update value = "Lan Anh"
T1: cố ghi new column
~~~

Nếu code migration ghi một giá trị đã đọc **trước đó** mà không có lock/version guard, nó có thể ghi **đè giá trị mới hơn**. Test phải bảo vệ invariant qua nhiều lịch khác nhau, không chỉ chạy hai task một lần rồi thấy “có vẻ đúng”.

### 31.6. Dừng ở batch bất kỳ

Một test phục hồi:

1. Chạy 5 batch đầu.
2. Giả lập crash/exception trước batch 6 commit.
3. Khởi chạy lại job.
4. Xác nhận không bỏ sót hoặc áp dụng hai lần hiệu ứng không idempotent.
5. Kiểm tra trạng thái checkpoint và dữ liệu đích sau mọi bước.

### 31.7. Contract test với consumer chưa upgrade

Với message format, có thể lưu những mẫu thực tế:

~~~text
Event v1 → Decoder v1
Event v1 → Decoder v2
Event v2 → Decoder v1 (nếu cần forward compatibility)
Event v2 → Decoder v2
~~~

Chỉ test v2→v2 không bảo vệ khả năng đọc lịch sử hoặc rolling deploy.

### 31.8. Không làm thử nghiệm phá hủy trên production

Khi cần thử lock/replica/restore, ưu tiên môi trường **được cho phép, cách ly và có dữ liệu giả danh**, quy mô đủ đại diện. Một dry run đọc dữ liệu production cũng phải tuân thủ **quyền truy cập và chính sách bảo mật**; không tự tạo bản sao chứa PII trên máy cá nhân.

## 32. Case study: di chuyển 50 triệu tài khoản đang hoạt động

**Tình huống giả định:** một dịch vụ có 50 triệu hàng `users`, 30 instance API, 5 worker xử lý sự kiện và một read replica. Dữ liệu được đọc/ghi liên tục. Mục tiêu đổi `display_name` thành `public_name`, **giữ nguyên ý nghĩa và giá trị**.

### 32.1. Kiểm kê phụ thuộc

Trước bất kỳ DDL nào, nhóm cần thống kê:

~~~text
users.display_name
   ├─ API GET /users/:id
   ├─ API PUT /users/:id
   ├─ Notification worker
   ├─ UserCreated event
   ├─ Search index
   ├─ Data warehouse
   └─ Redis user-profile cache
~~~

Mỗi nhánh có lifecycle/version khác nhau. Không được drop cột chỉ vì endpoint HTTP chính đã chuyển sang `public_name`.

### 32.2. Release A — Expand

Trên môi trường đã kiểm tra DDL:

~~~sql
ALTER TABLE users ADD COLUMN public_name TEXT;
~~~

App cũ tiếp tục đọc/ghi `display_name`. Giám sát lock và latency quanh thời điểm chạy. Chưa bật code đọc cột mới.

### 32.3. Release B — Bridge writes

Mọi đường ghi trong app mới viết **cả `display_name` và `public_name` trong một transaction**. Hệ thống vẫn **đọc cột cũ** trong thời gian còn app/worker v1.

Trong lúc rolling deploy, không ép client v1 dùng `public_name` hoặc gửi event không tương thích. Bảng vẫn chứa cả hai cột.

### 32.4. Job — Backfill từ nguồn authoritative

Sau khi đo thử trên tập nhỏ, job chạy nhiều batch:

~~~text
Batch N:
  SELECT rows có mismatch (giới hạn)
  UPDATE new column từ old column
  COMMIT
  đo error, lag, p95, row/s
  pause/throttle khi vượt ngưỡng
~~~

Khi còn writer v1, mismatch có thể **tăng trở lại**. Đó là điều được dự kiến; chưa dùng số mismatch giảm về 0 tạm thời làm tín hiệu cutover.

### 32.5. Release C — Ngừng writer cũ và reconcile cuối

Xác nhận toàn bộ:

- API v1 không còn chạy.
- Worker v1 không còn xử lý/gửi lại message kiểu ghi cũ.
- Cron, manual script và ETL ghi trực tiếp đã chuyển.
- Các transaction dài từ phiên bản trước đã hết.

Sau đó chạy reconcile và query mismatch. Nếu có sai khác, điều tra nguồn thay vì tự coi là trường hợp ngẫu nhiên.

### 32.6. Release D — Read switch

App đọc `public_name`, tiếp tục **dual-write** trong rollback window. Chạy **shadow comparison** với cột cũ trên một tỷ lệ traffic đã được phê duyệt, đo latency và consistency.

Nếu thấy dữ liệu mới có bug nhưng cột cũ vẫn được giữ đúng, có thể **quay về read-old** theo feature flag. Nếu dữ liệu đã bị biến đổi sai, chỉ đảo feature flag chưa đủ; cần sửa dữ liệu.

### 32.7. Search, cache và consumers

- Reindex search theo field mới; so kết quả truy vấn và các cập nhật xảy ra trong lúc reindex.
- Version cache key hoặc invalidate có kiểm soát để không đọc object v1 như object v2.
- Đổi event schema theo compatibility matrix; consumer cần đọc cả sự kiện lịch sử.
- Data warehouse có thể còn field cũ, cần kế hoạch riêng và kiểm tra metric.
- Đảm bảo read replica bắt kịp trước khi dựa vào kết quả kiểm tra ở replica.

### 32.8. Release E — Contract

Chỉ sau khi chứng minh **không còn dependency và rollback về code cũ không cần thiết**, nhóm mới thêm ràng buộc cuối và drop cột cũ. Kế hoạch phải chấp nhận một **điểm không thể quay về bản cũ đơn giản**.

### 32.9. Bảng trạng thái theo giai đoạn

| Giai đoạn | Cột DB | Reader authoritative | Writer | Có thể rollback code cũ? |
|---|---|---|---|---|
| Ban đầu | Old | Old | Old | Có |
| Expand | Old + New nullable | Old | Old | Có |
| Bridge/mixed | Old + New | Old | Old hoặc Both | Có, nếu contract hỗ trợ |
| Sau drain + reconcile | Old + New trùng nghĩa | Old → New | Both | Thường còn, nếu dual-write đúng |
| New stable | Old + New | New | Both → New theo kế hoạch | Giới hạn dần |
| Contract | New only | New | New | Không cho phiên bản phụ thuộc Old |

### 32.10. Nếu một bước lỗi?

| Tình huống | Xử lý ưu tiên |
|---|---|
| DDL expand bị lock quá lâu | Hủy theo chính sách, xem lock/timeout, không ép chạy mù |
| Backfill tạo replication lag | Throttle/pause, không ép tăng batch |
| Có row không chuyển đúng | Cô lập và sửa conversion, không công bố new authoritative |
| Old writer vẫn chạy | Hoãn reader cutover, tiếp tục giữ old authoritative |
| Read-new sai sau cutover | Revert read flag nếu old còn đúng; điều tra |
| Search index chưa bắt kịp | Chưa chuyển alias tìm kiếm, tiếp tục delta replay |
| Drop cột mới hoàn tất nhưng app cũ deploy lại | Ngăn deploy không tương thích; roll-forward hoặc khôi phục có kế hoạch |

### 32.11. Vì sao kế hoạch này an toàn hơn lệnh rename duy nhất?

Nó tách **sự thay đổi vật lý** và **thay đổi hành vi ứng dụng**, cho phép các phiên bản cùng tồn tại có kiểm soát, bảo vệ writer/reader qua quá trình backfill, tạo cơ hội đo lỗi trước contract, và tránh coi backup là cách sửa mọi vấn đề của chuyển đổi dữ liệu.

## 33. Runbook trước, trong và sau một migration

Một runbook là tài liệu vận hành **có thể thực thi, quan sát và ra quyết định**, không chỉ danh sách lệnh SQL.

### 33.1. Trước migration

- [ ] Xác định **owner kỹ thuật và owner nghiệp vụ** của dữ liệu.
- [ ] Ghi rõ mục tiêu, trường cũ/mới, ý nghĩa, nguồn authoritative.
- [ ] Kiểm kê app, worker, replica, CDC, cache, search, API và đối tác.
- [ ] Có compatibility matrix cho mọi phiên bản cùng tồn tại.
- [ ] Biết DB engine/version và tính chất lock/rewrite của DDL.
- [ ] Có migration script và data conversion được review.
- [ ] Có batch size, retry budget, throttle và stop condition.
- [ ] Có fixture dữ liệu lịch sử/ngoại lệ và test resume.
- [ ] Có backup/restore rehearsal và hiểu RPO/RTO.
- [ ] Có cảnh báo người trực hệ thống và mốc go/no-go.

### 33.2. Trong migration

- [ ] Triển khai expand trước các writer/reader mới cần cột mới.
- [ ] Quan sát latency, locks, WAL/redo/undo và replica lag.
- [ ] Chỉ chạy backfill trong tài nguyên đã được cho phép.
- [ ] Đếm/ghi trạng thái row lỗi, không giấu số liệu.
- [ ] Có thể dừng job, không kéo dài transaction vô hạn.
- [ ] Không làm contract khi còn consumer/writer cũ.
- [ ] Tách việc gửi event/broker khỏi transaction DB bằng giao thức thích hợp.
- [ ] Ghi nhật ký migration không chứa secret/PII ngoài phạm vi được phép.

### 33.3. Sau migration

- [ ] Đối chiếu dữ liệu theo bất biến và phép chuyển đổi.
- [ ] Kiểm tra error rate, latency, replication/CDC/index lag.
- [ ] Test API/event/consumer cũ và mới theo phạm vi còn hỗ trợ.
- [ ] Kiểm chứng rollback window và mốc dừng hỗ trợ phiên bản cũ.
- [ ] Đánh dấu tài sản/phụ thuộc cần dọn sau contract.
- [ ] Chỉ dọn bảng/cột/index cũ khi được phê duyệt và có backup/recovery plan.
- [ ] Cập nhật tài liệu schema/data contract/runbook và dữ liệu sở hữu.

### 33.4. Ai có quyền ra quyết định?

Một migration có thể ảnh hưởng nghiệp vụ tài chính hoặc dữ liệu cá nhân. Hệ thống nên có **người phụ trách kỹ thuật**, **người phụ trách sản phẩm/dữ liệu**, và vai trò phù hợp với bảo mật/vận hành. Script tự động không nên thay thế quyết định **có chấp nhận mất dữ liệu, downtime hoặc giá trị chuyển đổi không thể phục hồi**.

## 34. Những ngộ nhận nguy hiểm

| Ngộ nhận | Vì sao sai | Cách hiểu đúng |
|---|---|---|
| “Migration chạy không lỗi tức dữ liệu đúng.” | Có thể chuyển sai nghĩa âm thầm | Kiểm tra bất biến, đối chiếu |
| “Đổi tên cột chỉ là đổi nhãn.” | App/consumer cũ vẫn tham chiếu tên cũ | Quản lý version skew |
| “DDL atomic nghĩa rolling deploy an toàn.” | DB và ứng dụng có ranh giới khác | Expand–contract |
| “Thêm nullable column luôn miễn phí.” | DB có thể lấy lock/scan/rewrite | Xem engine/version/tải |
| “Thêm NOT NULL trước rồi backfill sau.” | Hàng cũ còn NULL | Backfill và verify trước |
| “CHECK x >= 0 tự cấm NULL.” | SQL CHECK có thể chấp nhận UNKNOWN | Kết hợp NOT NULL |
| “Tất cả SQL DDL rollback được.” | Tùy engine, loại DDL, transaction | Kiểm tra hỗ trợ cụ thể |
| “Backfill một lần là đủ.” | Writer cũ có thể tạo mismatch mới | Drain + final reconciliation |
| “Batch trả 0 row chắc chắn xong.” | SKIP LOCKED có thể bỏ row đang khóa | Kiểm tra toàn cục sau quiescence |
| “Checkpoint chỉ cần lưu trong RAM.” | Crash làm mất thông tin | Checkpoint bền + idempotency |
| “Scan hết primary key là dữ liệu đã đúng.” | Writer sửa ID đã đi qua | Validation cuối |
| “Copy cột mới luôn là phép biến đổi thuận nghịch.” | Normalize/rounding có thể mất thông tin | Giữ raw/định nghĩa conversion |
| “NULL nghĩa cùng một trạng thái ở mọi domain.” | Có thể unknown/not applicable/not migrated | Xác định semantics |
| “Có default là dữ liệu lịch sử đúng.” | Default có thể bịa thông tin | Xác minh nghiệp vụ |
| “Cùng số row nghĩa quan hệ không mất.” | FK, amount, mapping có thể sai | So integrity và semantics |
| “Checksum trùng là đủ trong mọi phép biến đổi.” | Dữ liệu đổi biểu diễn/canonicalization | Chọn so sánh phù hợp |
| “MVCC nghĩa UPDATE không tốn I/O.” | Row versions/log có chi phí | Đo và throttle |
| “Index concurrently không ảnh hưởng production.” | Tốn tài nguyên và có failure mode | Theo dõi, kiểm tra index valid |
| “Rollback code luôn rollback dữ liệu.” | New schema có thể không tương thích | Kế hoạch rollback theo từng lớp |
| “Thêm lại cột đã drop phục hồi giá trị.” | Metadata mới không khôi phục nội dung cũ | Backup/giữ bản gốc |
| “Có backup là restore không mất giao dịch.” | Restore về quá khứ có thể mất ghi hợp lệ | RPO/PITR/reconcile |
| “Đã deploy v2 là không còn writer v1.” | Worker/job/transaction cũ còn chạy | Kiểm kê và drain |
| “Cache tự nhận schema mới từ DB.” | Cache còn object v1 | Version/invalidate/adapter |
| “Search index tự theo DDL.” | Reindex/CDC có vòng đời riêng | Migration cho projection |
| “Broker có exactly-once thì mọi side effect đúng một lần.” | Phạm vi cam kết có giới hạn | Idempotency/transaction end-to-end |
| “Protobuf field name là toàn bộ hợp đồng wire.” | Field number/wire type quan trọng | Version và reserve tag |
| “JSON thêm field luôn tương thích.” | Strict decoder có thể từ chối unknown | Contract tests |
| “V1 producer dừng thì bỏ V1 decoder.” | Replay event cũ vẫn cần decoder | Retention và adapter |
| “API /v2 xử lý mọi vấn đề tương thích.” | Client/consumer và dữ liệu cũ vẫn còn | Quản lý lifecycle |
| “Lưu một timestamp không timezone là UTC.” | Không có chứng cứ về miền thời gian | Xác định zone/ý nghĩa |
| “Migration thành công không tạo bản sao nhạy cảm.” | Cache/index/temp/log chứa PII | Privacy inventory và retention |
| “Metric processed_rows = total_rows nghĩa xong.” | Có thể mismatch, lỗi hoặc writer cập nhật tiếp | Quan sát correctness |
| “Mọi migration phải zero downtime.” | Có trường hợp maintenance ít rủi ro hơn | Chọn theo SLO và tính đúng |

## 35. Bài tập vận dụng

Các bài dưới đây sử dụng mô hình chung đã nêu. Nếu có mã SQL, **giả định PostgreSQL** trừ khi đề yêu cầu ngôn ngữ khác. Không chạy ví dụ trên cơ sở dữ liệu thật mà thiếu môi trường test, backup và quyền vận hành.

**Bài 1 — Schema và dữ liệu.** Phân biệt lược đồ bảng `users(id,display_name)` với một hàng dữ liệu cụ thể. Vì sao đổi lược đồ có thể phá ứng dụng dù chưa xóa một hàng nào?

**Bài 2 — Thay đổi cấu trúc hay ý nghĩa?** Đổi `price_cents` thành `amount_minor` nhưng giữ nguyên unit có khác với đổi `amount` từ VND sang USD mà vẫn giữ tên cột không? Loại nào dễ gây lỗi âm thầm hơn?

**Bài 3 — Backward compatibility.** Theo định nghĩa trong bài, một consumer v2 đọc được event do producer v1 tạo chứng minh loại tương thích nào?

**Bài 4 — Forward compatibility.** Một consumer v1 đọc được event do producer v2 tạo theo đúng hợp đồng chứng minh loại tương thích nào?

**Bài 5 — Ma trận phiên bản.** Vì sao trong rolling deploy không đủ nếu chỉ test producer v2 với consumer v2? Nêu hai cặp cần xét.

**Bài 6 — JSON và unknown fields.** V2 thêm trường `locale` optional, nhưng decoder v1 từ chối mọi trường không biết. Thay đổi này có forward compatible trong cặp v2→v1 không?

**Bài 7 — Required field và default.** Event mới yêu cầu `country` nhưng event cũ không có. Vì sao default `"VN"` cho tất cả event cũ có thể sai?

**Bài 8 — Đổi kiểu số.** Reader v1 chỉ hiểu integer 32-bit, writer v2 cho phép integer 64-bit. Nếu writer v2 ghi giá trị lớn hơn miền 32-bit, có thể còn forward compatible không?

**Bài 9 — Version skew.** Khi 30 API instance rolling từ v1 sang v2, vì sao chạy `ALTER TABLE ... RENAME COLUMN` ngay khi chỉ 1 instance đã lên v2 có thể gây lỗi?

**Bài 10 — Expand–migrate–contract.** Nêu đúng thứ tự khái niệm của ba giai đoạn và mục tiêu mỗi giai đoạn.

**Bài 11 — Expand.** `users.display_name TEXT NOT NULL` đổi sang `public_name`. Tại sao thêm `public_name TEXT NULL` thường là bước đầu hợp lý hơn rename trực tiếp?

**Bài 12 — Writer cũ.** App v1 chỉ sửa `display_name`; app v2 đã từng backfill `public_name`. Nếu v1 đổi tên sau backfill, tại sao reader v2 ưu tiên `public_name` ngay có thể trả dữ liệu cũ?

**Bài 13 — Dual-write.** Với `display_name` và `public_name` cùng ý nghĩa, vì sao app bridge nên cập nhật cả hai cột **trong cùng transaction** thay vì hai lời gọi độc lập?

**Bài 14 — Reconciliation.** Viết truy vấn PostgreSQL để đếm những hàng có `public_name` khác `display_name`, kể cả khi có NULL ở một phía.

**Bài 15 — `IS DISTINCT FROM`.** Phân biệt `a <> b` và `a IS DISTINCT FROM b` khi a=NULL và b='Lan'.

**Bài 16 — Thời điểm cutover.** Nêu ít nhất bốn điều kiện cần kiểm tra trước khi chuyển reader sang cột mới.

**Bài 17 — Contract.** Vì sao không drop `display_name` ngay sau khi phiên bản app mới đã deploy mà chưa kiểm kê worker, report và CDC consumer?

**Bài 18 — DDL lock.** “Thêm cột nullable luôn miễn phí và không khóa gì” có đúng cho mọi DB engine/version không? Cần xác minh những đặc điểm nào?

**Bài 19 — Backfill hàng loạt.** Vì sao một `UPDATE` cho 100 triệu hàng có thể nguy hiểm hơn 1.000 transaction nhỏ được điều tiết? Nêu ít nhất ba nguyên nhân.

**Bài 20 — SKIP LOCKED.** Một batch dùng `FOR UPDATE SKIP LOCKED` và trả 0 row. Có thể kết luận không còn row cần backfill không? Vì sao?

**Bài 21 — Checkpoint.** Job đã commit batch 50, nhưng crash trước khi ghi checkpoint batch 50. Nếu chạy lại từ batch 50, cần đặc tính gì để không gây sai dữ liệu?

**Bài 22 — Non-idempotent transformation.** Vì sao `UPDATE users SET login_count=login_count+1` không thể chạy lại vô điều kiện như phép copy một cột?

**Bài 23 — Keyset pagination.** Nếu job đã đi qua ID 1000 rồi app v1 sửa row ID 800, tại sao chỉ quét ID lớn hơn 1000 không đảm bảo đã đối chiếu xong?

**Bài 24 — NULL vs giá trị giả.** Khi địa chỉ cũ không đủ thông tin để biết phường/xã, tại sao điền `ward="Unknown Ward"` như địa chỉ thật có thể sai? Nêu cách biểu diễn tốt hơn.

**Bài 25 — CHECK và NULL.** Với PostgreSQL, `CHECK (remaining >= 0)` một mình có cấm remaining=NULL không? Nếu yêu cầu không âm và khác NULL, cần gì?

**Bài 26 — UNIQUE.** Muốn tạo `UNIQUE(email_normalized)` nhưng có hai user mang email trùng theo quy tắc normalization. Vì sao không nên tự xóa ngẫu nhiên một user?

**Bài 27 — Concurrent index.** Tại sao `CREATE INDEX CONCURRENTLY` không nên được coi là thao tác không tốn tài nguyên? Trên PostgreSQL, nó có chạy trong transaction block explicit như DDL thông thường không?

**Bài 28 — Đổi ID.** Khi chuyển `users.id` từ integer sang UUID, những thành phần nào ngoài bảng `users` có thể cần migrate?

**Bài 29 — Referential integrity.** Hai cột `orders.user_id_legacy` và `orders.user_id_uuid` đã đủ dữ liệu non-NULL. Vì sao vẫn cần kiểm tra ánh xạ thật sự trỏ đúng user?

**Bài 30 — Currency conversion.** Dữ liệu cũ lưu `amount=10.5` nhưng không lưu currency. Có thể nhân 100 rồi tự khẳng định đơn vị mới là cent đúng cho mọi hàng không?

**Bài 31 — Timestamp.** Dữ liệu cũ là `2026-11-29 09:00` không có timezone. Có thể tự coi đây là thời điểm 09:00 UTC không? Cần điều kiện gì?

**Bài 32 — MVCC.** MVCC có làm backfill 100 triệu row không tiêu tốn WAL/undo, CPU và vacuum không? Vì sao?

**Bài 33 — DDL transaction.** Vì sao không nên viết rollback plan với giả định mọi cơ sở dữ liệu đều có thể rollback `ALTER TABLE` và `CREATE INDEX` theo cùng semantics?

**Bài 34 — Kiểm chứng.** Nếu số hàng trước/sau migration bằng nhau, điều đó có chứng minh giá trị tiền, FK và mapping đúng không? Nêu ba kiểm tra bổ sung.

**Bài 35 — Snapshot consistency.** Query mismatch bằng 0 ở một thời điểm nhưng writer v1 còn ghi cột cũ. Có thể contract chưa? Giải thích.

**Bài 36 — Restore.** Backup lúc 10:00, migration lỗi lúc 11:00, trong giờ có 10.000 đơn hàng hợp lệ mới. Nếu restore toàn DB về 10:00, nguy cơ gì?

**Bài 37 — Rollback code.** Sau khi drop cột cũ, có thể rollback về app v1 vẫn `SELECT display_name` mà không thay schema không? Vì sao?

**Bài 38 — Roll-forward.** Cho một ví dụ tại sao sửa phép chuyển đổi và tiếp tục từ trạng thái đã commit có thể tốt hơn restore toàn database về bản chụp cũ.

**Bài 39 — Migration history.** Vì sao không nên tự ý sửa một migration SQL đã áp dụng trên môi trường chung, thay vì tạo migration mới?

**Bài 40 — Consumer replay.** Producer v1 đã ngừng chạy nhưng event log còn chứa event v1. Có được xóa ngay decoder v1 trong consumer v3 không?

**Bài 41 — Schema registry.** Vì sao chỉ nhìn nhãn “BACKWARD” của một công cụ không đủ để kết luận mọi reader/writer phiên bản đều tương thích? Cần xem thêm gì?

**Bài 42 — Protobuf.** Vì sao nguy hiểm khi tái sử dụng field number đã xóa cho một field hoàn toàn khác?

**Bài 43 — Event identity.** Phân biệt `schema_version`, `event_id` và `aggregate_version` trong một message.

**Bài 44 — API compatibility.** `GET /users` v2 đổi `name` thành `public_name`, mobile client v1 còn đọc `name`. Nêu cách rollout tránh phá client cũ.

**Bài 45 — CSV và dữ liệu lịch sử.** Consumer đọc CSV theo vị trí cột. Producer thêm một cột mới ở đầu file mà không đổi contract. Điều gì có thể xảy ra?

**Bài 46 — Cache.** Database đã chuyển sang `public_name`, nhưng Redis còn chứa JSON có `display_name`. Nêu hai cách quản lý cache để app mới không đọc sai schema.

**Bài 47 — CDC/outbox.** Nếu app commit DB rồi crash trước khi gửi event, vấn đề gì xảy ra? Transactional outbox giúp phần nào và còn giới hạn gì?

**Bài 48 — Privacy.** Migration chuyển dữ liệu PII từ bảng cũ sang bảng mới và search index. Vì sao chỉ xóa PII ở bảng cũ không đủ để chứng minh dữ liệu đã bị xóa ở mọi nơi?

**Bài 49 — Throughput và thời gian.** Một backfill cần xử lý 2.400.000 row, tốc độ trung bình thực tế 800 row/giây không kể pause. Tính thời gian lý tưởng; giải thích vì sao không nên dùng con số đó làm thời gian chắc chắn.

**Bài 50 — Thiết kế tổng hợp.** Một dịch vụ có 50 triệu user và rolling deploy, cần thay `display_name` bằng `public_name` mà không ngừng lưu lượng. Hãy lập kế hoạch gồm **expand, bridge, batch backfill, kiểm tra concurrent writers, final reconciliation, reader cutover, rollback window, contract, cache/CDC, backup và observability**. Nêu ba điều kiện **no-go**.

## 36. Đáp án có giải thích

Các lời giải sau nhấn mạnh **điều kiện và phạm vi bảo đảm**. Một câu trả lời đúng cho PostgreSQL hoặc một decoder có cấu hình nhất định **không tự áp dụng** cho mọi engine/runtime.

### 36.1. Lược đồ và tương thích (Bài 1–10)

1. **Schema** mô tả cấu trúc và ràng buộc; **row** là một tập giá trị cụ thể được lưu theo cấu trúc ấy. Thay tên/kiểu cột có thể làm những truy vấn, ORM, báo cáo và consumer đang dùng **hợp đồng cũ** thất bại, dù row chưa bị xóa.
2. Rename giữ cùng nghĩa chủ yếu làm thay đổi **giao diện/định danh trường**, còn đổi VND sang USD cùng tên có thể làm dữ liệu bị **diễn giải sai âm thầm**; nó đòi tỷ giá, thời điểm áp dụng và currency rõ. Loại **đổi nghĩa mà không đổi hợp đồng** thường khó phát hiện hơn lỗi “column not found”.
3. **Backward compatibility** theo quy ước của bài: **reader v2** đọc được dữ liệu **writer v1** tạo.
4. **Forward compatibility**: **reader v1** đọc được dữ liệu **writer v2** tạo trong phạm vi hợp đồng.
5. Vì rolling deploy có **phiên bản chồng lấn**, cần ít nhất kiểm tra **writer v1→reader v2** và **writer v2→reader v1** nếu hai chiều có thể xảy ra. Chỉ v2→v2 không cho biết consumer cũ còn sống hay event cũ còn được replay.
6. **Không.** Decoder v1 strict từ chối `locale` lạ, vì vậy dù trường optional với schema mới, **reader v1 không đọc được writer v2**. Cần làm consumer chấp nhận field lạ trước hoặc chọn chiến lược version riêng.
7. Vì một event lịch sử có thể thuộc user ngoài Việt Nam; gán `country="VN"` không có chứng cứ sẽ **bịa dữ liệu nghiệp vụ**. Cần default có cơ sở, tra cứu nguồn đáng tin, adapter hỗ trợ thiếu trường hoặc trạng thái cần review.
8. **Không chắc.** Giá trị vượt miền signed/unsigned 32-bit tương ứng có thể gây overflow, lỗi parse hoặc diễn giải sai trong reader v1. Type widening có thể hỗ trợ chiều reader mới đọc dữ liệu cũ, nhưng **không tự bảo đảm chiều ngược lại**.
9. Các instance v1 vẫn truy vấn `display_name`. Khi DB rename và không còn tên cũ, v1 có thể nhận lỗi SQL **ngay lập tức**, dù lệnh DDL thành công. Cần **expand trước** rồi nâng app theo quy trình tương thích.
10. **Expand:** thêm cấu trúc mới không làm code cũ hỏng. **Migrate:** chuyển dữ liệu/đường đọc–ghi, kiểm chứng và quản lý mixed versions. **Contract:** xóa phần cũ sau khi không còn phụ thuộc và không cần rollback về nó.

### 36.2. Backfill, giao dịch và ràng buộc (Bài 11–27)

11. Thêm `public_name TEXT NULL` giữ `display_name` cho code cũ, có nơi ghi dữ liệu mới và backfill dần. Rename trực tiếp làm mất tên cũ mà code/worker vẫn truy cập. Tuy vậy DDL thêm cột **vẫn cần đánh giá lock và database version**.
12. Writer v1 có thể đổi `display_name` từ “Minh” sang “Minh Anh” **sau khi** `public_name` đã được copy “Minh”. Reader ưu tiên new sẽ hiển thị giá trị **stale**, nên trong mixed-writer phase cần giữ nguồn cũ authoritative hoặc có giao thức đồng bộ khác.
13. Hai lời gọi độc lập có thể thành công một bên và lỗi một bên, tạo trạng thái lệch. Cập nhật hai cột trong **cùng transaction** giúp chúng có chung commit boundary; vẫn phải xử lý các concurrent writers theo isolation/version khi cần.
14. Truy vấn:

    ~~~sql
    SELECT count(*) AS mismatched
    FROM users
    WHERE public_name IS DISTINCT FROM display_name;
    ~~~

    `IS DISTINCT FROM` có semantics so sánh có xét NULL; nên dùng cho việc nhận diện khác biệt giữa hai cột trong ví dụ.
15. Với `a=NULL` và `b='Lan'`, `a <> b` cho **UNKNOWN/NULL** theo logic ba giá trị SQL, trong khi `a IS DISTINCT FROM b` cho **TRUE**, nên row được tính là khác nhau.
16. Các điều kiện: **writer v1 đã ngừng**, queue/job cũ không còn được replay theo đường ghi cũ, transaction cũ đã drain, **final reconciliation không còn mismatch**, mọi writer còn lại duy trì hai cột đồng nhất, kiểm tra schema/API/consumer và SLO/replica lag đạt. Không chỉ xem tổng số rows đã xử lý.
17. Worker, báo cáo và CDC có thể vẫn dùng `display_name`; drop sẽ làm lỗi decode/query hoặc phá replay. Cần **kiểm kê dependency, chuyển consumer, quan sát cửa sổ ổn định và kết thúc rollback window** trước contract.
18. **Không.** DDL có thể lấy metadata/table lock, scan/rewrite bảng hoặc ảnh hưởng replication tùy engine/version/loại default. Phải xem **lock mode, thời gian chờ, rewrite, khối lượng bảng, transaction semantics, ảnh hưởng writer**.
19. Một UPDATE quá lớn có thể giữ **lock lâu**, tăng **WAL/undo/redo và phiên bản MVCC**, gây **replica lag**, tăng rollback cost và làm ứng dụng chậm. Batch nhỏ có commit độc lập, throttle và khả năng resume, nhưng phải chọn batch theo tải thật.
20. **Không thể kết luận.** `SKIP LOCKED` bỏ qua những row đang bị khóa, nên batch trả 0 có thể vì **toàn bộ row còn cần xử lý đang bị khóa**. Cần đối chiếu toàn cục khi writer cũ đã drain và điều kiện đọc đủ tin cậy.
21. Job phải **idempotent** khi retry hoặc có checkpoint và data update cùng transaction. Nếu batch 50 đã commit nhưng checkpoint chưa ghi, chạy lại mà chỉ copy/đối chiếu giá trị có thể không làm sai; phép cộng/tăng có thể tạo hiệu ứng trùng.
22. Mỗi lần chạy `login_count=login_count+1` tăng thêm 1, nên chạy lần thứ hai **khác hiệu ứng của lần đầu**. Không idempotent trừ khi có **dedup/event ID/điều kiện đã xử lý** hoặc một giao thức bù phù hợp.
23. Job chỉ quét `id>1000`, nên **row 800 được cập nhật sau lần quét** sẽ không được xem lại. Cần drain writer cũ và **final mismatch scan/reconciliation** hoặc CDC/delta capture/version protocol để bắt thay đổi muộn.
24. Giá trị “Unknown Ward” có thể bị hiểu là **một tên phường/xã thật**, tạo dữ liệu giả. Tốt hơn biểu diễn **NULL/unknown có ngữ nghĩa**, giữ `raw_address` và đánh dấu `NEEDS_REVIEW` khi không có căn cứ để chuyển đúng.
25. **Không.** `CHECK (remaining >= 0)` trong PostgreSQL không loại NULL chỉ vì biểu thức cho UNKNOWN. Muốn vừa không âm vừa khác NULL cần `NOT NULL` cộng `CHECK (remaining>=0)` hoặc predicate tương đương được thiết kế rõ.
26. Hai user có thể có **đơn hàng, quyền sở hữu, lịch sử hoặc quan hệ khác nhau**. Xóa ngẫu nhiên gây mất dữ liệu và phá FK/định danh. Cần quy tắc dedup được owner nghiệp vụ phê duyệt, migration references, giữ audit và kiểm tra kết quả trước UNIQUE.
27. **Không miễn phí.** Tạo index có thể tốn CPU, I/O, dung lượng, chờ transaction cũ và có thể để lại index invalid nếu lỗi. Trên PostgreSQL, `CREATE INDEX CONCURRENTLY` **không được chạy bên trong explicit transaction block** theo hợp đồng của lệnh.

### 36.3. Quan hệ dữ liệu và khôi phục (Bài 28–39)

28. Cần xem **foreign keys từ orders/payments**, event chứa user ID, API/mobile clients, cache keys, index, warehouse, backup, authorization rules và đối tác ngoài. Cần mapping `legacy_id→uuid`, backfill FK, kiểm tra integrity, có thể giữ hai ID trong giai đoạn chuyển.
29. Hai trường khác NULL chưa bảo đảm chúng **trỏ cùng người dùng**: một lỗi mapping có thể làm order của A trỏ sang UUID của B. Cần join qua mapping/khóa ngoại, đếm orphan, so cặp ID và kiểm tra ownership theo nghiệp vụ.
30. **Không.** `amount=10.5` có thể là VND, USD hoặc đơn vị khác; một số currency không có hai chữ số thập phân. Cần **currency, unit và rounding rule** từ nguồn đáng tin. Nếu thiếu, phân loại row không chuyển được thay vì bịa.
31. **Không.** Chuỗi local time không mang timezone có thể thuộc nhiều timezone, và một số vùng có DST gây thời điểm lặp/không tồn tại. Cần **timezone nguồn hoặc quy tắc nghiệp vụ** để ánh xạ sang instant UTC đáng tin.
32. **Không.** MVCC quản lý phiên bản row giúp isolation, nhưng UPDATE vẫn tiêu thụ CPU/I/O, tạo WAL/redo/undo hoặc row versions và áp lực cleanup. Phải đo tài nguyên, batch, throttle và replica lag.
33. Mỗi DB engine/version có chính sách **DDL transaction/implicit commit/khóa/ngoại lệ** khác nhau. Ngay trong PostgreSQL, `CREATE INDEX CONCURRENTLY` không chạy như DDL thông thường trong explicit transaction block. Rollback plan phải kiểm chứng **đúng loại DDL trên đúng engine**.
34. **Không.** Cần kiểm tra **giá trị chuyển đổi theo hàm f/đơn vị**, **FK và orphan count**, **unique/duplicate keys**, cùng dữ liệu NULL hoặc ngoại lệ. Với tiền có thể đối chiếu tổng theo currency và từng row; với user IDs cần xác minh mapping một-một.
35. **Chưa.** Writer v1 có thể cập nhật `display_name` ngay sau query mismatch, làm `public_name` lệch. Phải **drain toàn bộ writer cũ**, bảo đảm writer còn lại giữ hợp đồng, reconcile và theo dõi trong cửa sổ phù hợp trước khi drop.
36. Restore về 10:00 có thể **mất 10.000 đơn hợp lệ từ 10:00 đến 11:00** hoặc yêu cầu hòa giải với external payments/events đã xảy ra. Cần hiểu RPO/PITR/replay và cân nhắc roll-forward thay vì restore toàn hệ theo cảm tính.
37. **Không.** App v1 vẫn truy cập `display_name`, nên khi cột không tồn tại nó sẽ lỗi. Muốn quay app cũ phải có lớp schema compatibility còn được hỗ trợ hoặc **khôi phục cấu trúc và dữ liệu thật** theo kế hoạch, không chỉ deploy binary cũ.
38. Ví dụ 9 triệu row đã chuyển đúng và 10.000 row chuyển sai do lỗi rounding; nếu có dữ liệu nguồn chuẩn và version/checkpoint, có thể **sửa hàm, chỉ reconcile các row sai và kiểm chứng** mà không bỏ những giao dịch hợp lệ mới xảy ra. Đây là roll-forward có kiểm soát, không có nghĩa mọi lỗi đều sửa được như vậy.
39. Một migration đã áp dụng được lưu dấu/checksum trong lịch sử. Sửa file cũ làm **staging và production nhìn cùng migration ID nhưng nội dung khác**, gây drift hoặc lỗi validation của runner. Tạo migration mới để sửa với lịch sử có thể audit.

### 36.4. API, sự kiện, cache và vận hành (Bài 40–49)

40. **Không nên.** Nếu log còn event v1 và consumer phải replay từ đầu, v3 vẫn cần **adapter/decoder v1**, hoặc một quá trình nâng cấp dữ liệu lịch sử có bảo đảm. Producer v1 dừng **không làm event v1 biến mất**.
41. Cần xem **định nghĩa hướng reader/writer**, liệu kiểm tra **chỉ phiên bản gần nhất hay transitive**, phạm vi subject/field/default, và thực tế consumer strict/unknown-field behavior. Registry kiểm tra schema theo quy tắc, không chứng minh toàn bộ logic nghiệp vụ.
42. Field number là một phần quan trọng của định danh trên **Protobuf wire format**. Tái dùng tag cũ cho nghĩa khác có thể khiến dữ liệu lịch sử **được giải mã thành trường mới với ý nghĩa sai** hoặc gây lỗi giải mã. Cần tuân quy tắc reserve tag/name khi loại field.
43. `schema_version` quy định **cách decode payload**; `event_id` định danh **sự kiện duy nhất** để truy vết/dedup; `aggregate_version` mô tả **thứ tự cập nhật của một entity**. Chúng không thay thế nhau.
44. Giữ `name` một thời gian và **thêm `public_name`** hoặc cung cấp `/v2` có contract riêng, đồng thời deprecate v1 có thời hạn. Theo dõi client cũ, hỗ trợ cả hai dạng trong giai đoạn chồng lấn, kiểm tra strict parsers và chỉ bỏ field cũ khi hết hợp đồng.
45. Consumer đọc **theo vị trí cột** có thể xem cột mới thành `id`, cột `id` thành `name`, làm dữ liệu bị **dịch vị trí mà không nhất thiết báo lỗi**. Cần version file contract hoặc parser theo header được kiểm chứng, kèm contract test.
46. Có thể dùng **cache key có phiên bản** (ví dụ `user:101:v2`) để tránh reader v2 dùng entry v1; hoặc làm **adapter đọc cả hai schema** và invalidation/TTL có kiểm soát. Không purge toàn bộ thiếu kế hoạch nếu có thể gây cache stampede.
47. **Database được cập nhật nhưng event không gửi**, nên search index/consumer có thể thiếu thay đổi. Transactional outbox ghi **business row và outbox record trong một DB transaction**, tránh khoảng mất ý định publish này; publisher vẫn có thể gửi trùng nên consumer cần dedup/idempotency, xử lý order và retry.
48. PII có thể còn trong **bảng mới, search index, cache, log, export, temp files, backup**. Yêu cầu xóa cần có data inventory và retention/cleanup policies theo từng nơi. Xóa từ bảng cũ không chứng minh các bản sao khác đã biến mất.
49. Thời gian lý tưởng là \(2\,400\,000 / 800 = 3\,000\) giây = **50 phút**, bỏ qua pause. Thực tế còn phụ thuộc **lock, retry, throttle, replication lag, variation in row cost, validation, network và các writer đồng thời**, nên chỉ là phép ước tính theo giả định.

### 36.5. Thiết kế tổng hợp (Bài 50)

50. Một kế hoạch đầy đủ có thể gồm:

    **Bước 1 — Kiểm kê:** xác nhận DB version/locks, nguồn authoritative, app/worker/cron/CDC, cache/search, dữ liệu lịch sử và nhu cầu rollback.

    **Bước 2 — Expand:** thêm `public_name TEXT NULL`; đo lock/latency, chưa đổi reader.

    **Bước 3 — Bridge:** triển khai app mới đọc cột cũ và ghi **cả `display_name` lẫn `public_name` trong transaction**; cho phép app v1 tồn tại trong thời gian rolling.

    **Bước 4 — Batch backfill:** copy/reconcile trong các transaction nhỏ, idempotent, throttle theo p95/replica lag; kiểm tra row lỗi và cách resume.

    **Bước 5 — Chấm dứt writer cũ:** drain API v1, worker/job cũ, các transaction và đường ghi ngoài luồng; không lấy một lần scan thiếu mismatch làm chứng cứ khi writer cũ còn sống.

    **Bước 6 — Final reconciliation:** đếm `public_name IS DISTINCT FROM display_name`, xử lý hết các row lỗi và xác minh writer còn lại giữ hai cột nhất quán.

    **Bước 7 — Reader cutover:** bật đọc `public_name` bằng release/feature flag, giữ dual-write trong rollback window; shadow compare, kiểm tra query performance.

    **Bước 8 — Hệ phái sinh:** chuyển event consumer theo compatibility matrix, xử lý event v1 lịch sử, version/invalidate cache, reindex search và theo dõi CDC lag.

    **Bước 9 — Bảo vệ:** backup/restore rehearsal; quy định RPO/RTO và khả năng roll-forward nếu conversion lỗi.

    **Bước 10 — Contract:** sau khi mọi dependency cũ đã rút và rollback window kết thúc, thêm ràng buộc cần thiết và drop `display_name` theo một release có giám sát riêng.

    **Quan sát:** row mismatches, error rate, p95/p99 latency, lock waits, WAL/replication lag, backfill progress, cache/consumer errors và đối chiếu kết quả API.

    **Ba điều kiện NO-GO:** (a) còn writer v1 hoặc consumer bắt buộc schema cũ; (b) còn mismatch/ngoại lệ dữ liệu chưa được chấp nhận; (c) latency/replica lag vượt giới hạn hoặc backup/restore chưa sẵn sàng. Ngoài ra, không contract nếu rollback plan đòi cột cũ vẫn tồn tại.

## 37. Checklist tự đánh giá và kết luận

- [ ] Tôi phân biệt được **schema, record, contract và bất biến nghiệp vụ**.
- [ ] Tôi hiểu vì sao dữ liệu lịch sử **tồn tại lâu hơn một phiên bản ứng dụng**.
- [ ] Tôi phân biệt **thay đổi cấu trúc** và **thay đổi ý nghĩa**.
- [ ] Tôi giải thích được **backward** (reader mới đọc data cũ) và **forward** (reader cũ đọc data mới) theo quy ước minh bạch.
- [ ] Tôi biết kiểm tra **version skew** trong rolling deploy.
- [ ] Tôi biết JSON thêm trường không tự tương thích nếu **strict decoder** từ chối.
- [ ] Tôi nhận ra **type widening, required field, default và enum mới** có thể phá một chiều tương thích.
- [ ] Tôi biết phân loại thay đổi **nullable, rename, drop, type change, constraint, index, FK**.
- [ ] Tôi lập được kế hoạch **expand–migrate–contract** qua nhiều release.
- [ ] Tôi hiểu vì sao **không ưu tiên đọc cột mới khi writer cũ vẫn chỉ ghi cột cũ** nếu chưa có giao thức đồng bộ.
- [ ] Tôi biết dual-write **cùng transaction** hữu ích nhưng không tự thay thế concurrency control.
- [ ] Tôi thiết kế được backfill theo batch, có **throttle, idempotency và resume**.
- [ ] Tôi không kết luận batch **SKIP LOCKED trả 0** nghĩa là mọi row đã xong.
- [ ] Tôi phân biệt **row count, mismatch count và semantic validation**.
- [ ] Tôi biết `IS DISTINCT FROM` so sánh được cả NULL.
- [ ] Tôi biết **NOT NULL và CHECK** là hai ràng buộc có vai trò khác nhau.
- [ ] Tôi biết unique constraint có thể vướng dữ liệu trùng và cần dedup đúng nghiệp vụ.
- [ ] Tôi biết index/DDL trên bảng lớn có **lock, I/O và giới hạn transaction** riêng.
- [ ] Tôi hiểu FK, mapping IDs và quan hệ 1–nhiều khi tách/gộp bảng.
- [ ] Tôi biết conversion tiền/timestamp/địa chỉ có thể **mất nghĩa hoặc không đảo ngược**.
- [ ] Tôi không coi **MVCC** là lý do backfill miễn phí.
- [ ] Tôi biết một migration nhiều batch có thể ở trạng thái **đã chuyển một phần** khi lỗi.
- [ ] Tôi biết xây dựng kiểm chứng **completeness, range, meaning, FK, uniqueness và performance**.
- [ ] Tôi phân biệt **transaction rollback, code rollback, schema rollback và data restore**.
- [ ] Tôi hiểu backup có thể làm **mất các giao dịch hợp lệ phát sinh sau snapshot** nếu restore về quá khứ.
- [ ] Tôi biết vì sao cần **restore rehearsal, PITR và RPO/RTO**.
- [ ] Tôi hiểu khi nào **roll-forward** thực tế hơn “down migration”.
- [ ] Tôi biết giữ lịch sử migration có thể kiểm chứng/checksum và không sửa migration đã chạy tùy tiện.
- [ ] Tôi biết test nâng cấp từ **schema v1 có data v1**, không chỉ tạo schema mới nhất.
- [ ] Tôi có thể kiểm thử **concurrent writes, crash/resume và rollback window**.
- [ ] Tôi hiểu **replica lag, CDC, outbox, search index** tạo những dependency độc lập.
- [ ] Tôi biết event lịch sử có thể cần **decoder/schema adapter cũ** trong nhiều năm.
- [ ] Tôi phân biệt `schema_version`, `event_id` và `aggregate_version`.
- [ ] Tôi biết Protobuf field number, Avro reader/writer schema và JSON strictness cần cách xử lý khác nhau.
- [ ] Tôi biết API/mobile clients có chu kỳ nâng cấp riêng.
- [ ] Tôi biết CSV/Parquet/JSON files cũng là **hợp đồng dữ liệu**, không chỉ database tables.
- [ ] Tôi biết version cache keys và quản lý cache/index khi schema đổi.
- [ ] Tôi có thể xác định bản sao PII ở bảng mới, cache, search, log và backup.
- [ ] Tôi không coi log tiến độ là nơi được phép lưu dữ liệu nhạy cảm tùy ý.
- [ ] Tôi có thể thiết kế **go/no-go gate**, metric và stop condition cho migration production.
- [ ] Tôi biết bảo toàn tính đúng và kiểm soát rủi ro quan trọng hơn **chạy migration nhanh nhất**.

**Điểm cốt lõi:** thay đổi lược đồ an toàn không chỉ là chạy một câu `ALTER TABLE`, mà là **duy trì khả năng đọc–ghi đúng khi dữ liệu, phần mềm và các hệ phái sinh cùng tồn tại ở nhiều phiên bản**. Chiến lược **expand–migrate–contract** giảm rủi ro bằng cách tạo cấu trúc mới trước, chuyển dữ liệu có kiểm chứng, quản lý writer/reader trong thời gian chồng lấn và chỉ xóa phần cũ sau khi không còn phụ thuộc. Backfill phải có **tính idempotent, transaction phù hợp, khả năng tạm dừng/phục hồi và phép đối chiếu ngữ nghĩa**. Backup, rollback, CDC, API, event, cache và bảo mật là các phần của cùng một kế hoạch; không phần nào tự thay thế trách nhiệm bảo vệ **đúng dữ liệu, đúng người và đúng thời điểm**.
