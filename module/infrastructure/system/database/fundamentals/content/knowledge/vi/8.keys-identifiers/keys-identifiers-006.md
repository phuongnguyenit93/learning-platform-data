# Số tự tăng, bộ sinh dãy số và định danh UUID: tổng quan

> **Chương:** Khóa và định danh  
> **Phạm vi:** `DATABASE_FUNDAMENTALS` — nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn, chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục cùng các nguyên tắc lựa chọn, kết nối và vận hành dữ liệu.

## 1. Một đơn hàng cần một định danh đáng tin cậy

Giả sử hệ thống bán hàng phải lưu ba đơn hàng:

| Khách hàng | Ngày đặt | Tổng tiền |
|---|---|---:|
| An | 2026-12-01 | 350.000 |
| Bình | 2026-12-01 | 350.000 |
| An | 2026-12-02 | 350.000 |

Không thể dùng tên khách hàng, ngày đặt hoặc số tiền để xác định duy nhất một đơn hàng. Ngay cả tổ hợp ba trường cũng có thể trùng nếu An đặt hai đơn giống nhau trong cùng ngày. Hệ thống cần một **định danh ổn định** để phân biệt bản ghi và để những bảng khác tham chiếu tới đúng đơn hàng.

Có ba cách tạo định danh thường gặp:

- **Số tự tăng (auto-increment/identity):** DBMS cấp một số theo cơ chế tăng dần khi thêm hàng, chẳng hạn `1`, `2`, `3`.
- **Bộ sinh dãy số (sequence):** một đối tượng hoặc cơ chế DBMS chuyên phát số, có thể được sử dụng làm giá trị mặc định cho cột hoặc dùng ở nơi khác.
- **UUID (Universally Unique Identifier):** định danh 128 bit được sinh theo một thuật toán/phiên bản UUID, ví dụ `550e8400-e29b-41d4-a716-446655440000`.

Ba khái niệm liên quan nhưng **không đồng nghĩa**: số tự tăng là trải nghiệm sử dụng một cơ chế cấp số; sequence là bộ sinh giá trị có trạng thái; UUID là **định dạng và họ thuật toán sinh định danh**, thường không cần cấp phát tập trung từng giá trị.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **khóa chính**, **giá trị định danh**, **cơ chế tự sinh khóa** và **mã nghiệp vụ**.
2. Đọc, viết DDL và `INSERT` minh họa dùng `IDENTITY`/`AUTO_INCREMENT`, `SEQUENCE` và UUID.
3. Giải thích vì sao dãy số được cấp không bảo đảm liên tục, không bị thiếu hoặc đúng thứ tự thời gian giao dịch.
4. Chọn cách sinh ID theo phạm vi cấp phát (một DBMS hay nhiều nơi), tính đồng thời, yêu cầu hoạt động offline, chỉ mục và bảo mật.
5. Xây dựng phương án lấy ID vừa tạo, liên kết khóa ngoại, xử lý va chạm hiếm gặp và di chuyển dữ liệu giữa hệ thống.

## 2. Trước tiên: khóa và giá trị khóa không phải một khái niệm

Trong mô hình quan hệ, một **khóa ứng viên (candidate key)** là tập thuộc tính có thể xác định duy nhất mỗi bộ và là tối thiểu theo nghĩa bỏ bớt thuộc tính nào thì mất tính duy nhất. Khi thiết kế bảng, ta thường chọn một khóa ứng viên làm **khóa chính (primary key)**. Các khóa ứng viên còn lại có thể được bảo vệ bằng ràng buộc duy nhất phù hợp.

**Giá trị khóa** là nội dung cụ thể của thuộc tính được chọn, ví dụ đơn hàng số `104` hoặc UUID `550e8400-...`. Một khóa chính có thể gồm một cột hoặc nhiều cột; không bắt buộc là số nguyên và cũng không bắt buộc được sinh tự động.

| Khái niệm | Ví dụ trong hệ bán hàng | Chức năng |
|---|---|---|
| Khóa chính (PK) | `order_id` | Xác định một hàng, không được `NULL` và phải duy nhất |
| Khóa ngoại (FK) | `order_items.order_id` | Liên kết dòng hàng với đơn đặt hàng |
| Khóa tự nhiên (*natural key*) | Mã định danh có ý nghĩa và được nghiệp vụ bảo đảm duy nhất | Tận dụng thuộc tính tồn tại trong miền nghiệp vụ |
| Khóa thay thế (*surrogate key*) | `BIGINT IDENTITY` hoặc UUID | Định danh kỹ thuật ít phụ thuộc thuộc tính nghiệp vụ |
| Mã nghiệp vụ | `ORD-2026-000042` | Mã hiển thị, in hóa đơn hoặc hỗ trợ khách hàng |
| Bộ sinh ID | `IDENTITY`, sequence, hàm tạo UUID | Cơ chế sản xuất một giá trị cho cột |

Mã nghiệp vụ **có thể** là khóa tự nhiên nếu thực sự ổn định và duy nhất, nhưng nhiều hệ thống không muốn khóa liên kết phụ thuộc quy tắc hiển thị. Chẳng hạn, quy tắc mã đơn `ORD-2026-...` có thể thay đổi theo năm; nếu mã đó nằm trong hàng chục khóa ngoại thì việc đổi quy tắc dễ làm hệ thống phức tạp.

Một lựa chọn phổ biến là có khóa kỹ thuật `order_id` làm PK, đồng thời bảo vệ `order_code` bằng `UNIQUE`. Cả hai đều có thể định danh đơn hàng, nhưng chúng phục vụ các mục đích khác nhau.

### 2.1. “Sinh giá trị” chưa tự tạo ra tính duy nhất

Giả sử DBMS có sequence phát ra `101`, `102`, `103`. Sequence giúp cấp giá trị, nhưng riêng sequence **không phải ràng buộc khóa chính**. Nếu một ứng dụng cố ý nhập lại `101` vào cột không có `UNIQUE` hoặc `PRIMARY KEY`, DBMS có thể cho phép bản ghi trùng.

Tương tự, xác suất hai UUID ngẫu nhiên trùng nhau có thể cực nhỏ khi sinh đúng cách, nhưng về mặt logic không phải tuyệt đối bằng 0. **Ràng buộc `PRIMARY KEY`/`UNIQUE` tại DBMS** mới là lớp bảo vệ tính duy nhất ở bảng.

### 2.2. “ID tăng dần” không phải thời điểm đặt hàng

Một bản ghi có ID lớn hơn không nhất thiết được giao dịch hoàn tất sau bản ghi có ID nhỏ hơn. Hai giao dịch có thể lấy số theo thứ tự A rồi B, nhưng B `COMMIT` trước A; A thậm chí có thể bị `ROLLBACK`. Nếu cần sắp xếp theo thời điểm, hãy lưu trường thời gian có ngữ nghĩa rõ ràng (ví dụ thời điểm tạo hoặc thời điểm xác nhận) và xây dựng quy tắc sắp xếp thích hợp. Không nên dùng ID làm bằng chứng duy nhất về thứ tự thời gian.

## 3. Bản đồ ba cách sinh định danh

| Tiêu chí | Số tự tăng/identity | Sequence tường minh | UUID |
|---|---|---|---|
| Giá trị thường thấy | `1`, `2`, `3` | `1000`, `1010` hoặc dãy khác theo cấu hình | `550e8400-e29b-41d4-a716-446655440000` |
| Đơn vị cấp phát | DBMS cấp cho một cột theo cơ chế riêng | Đối tượng sinh số độc lập trong DBMS | Thuật toán sinh trên server hoặc trong ứng dụng |
| Phụ thuộc vào kết nối DB để lấy số? | Thường có, khi `INSERT` | Có, nếu dùng sequence đặt ở DBMS | Không bắt buộc; có thể sinh trước khi kết nối |
| Dữ liệu thường dùng | Số nguyên, thường `BIGINT` | Số nguyên, thường `BIGINT` | 128 bit; kiểu UUID hoặc dạng lưu phù hợp |
| Tính liên tục | **Không bảo đảm** | **Không bảo đảm** | Không phải dãy số liên tục |
| Phạm vi duy nhất | Theo cách cấp phát, cấu hình và ràng buộc của bảng | Theo bộ sinh và thiết kế dùng nó | Xác suất trùng cực nhỏ với thuật toán đúng; vẫn cần ràng buộc |
| Phù hợp | Một DBMS trung tâm và khóa nội bộ gọn | Dùng chung hoặc điều khiển dãy cấp số ở DBMS | Nhiều nơi cùng tạo ID, offline, đồng bộ/phân tán |
| Tác động tới chỉ mục | Giá trị tăng dần thường có tính cục bộ tốt | Tùy dãy cấp phát | UUIDv4 thường phân tán; UUIDv7 có thành phần thời gian hỗ trợ thứ tự tương đối |

Không nên đánh giá “cái nào tốt hơn” chỉ từ độ dài của khóa. Cần xem **ai có quyền sinh ID, sinh trước hay sau khi ghi, có nhiều nguồn dữ liệu hay không, phải đồng bộ thế nào và vận hành ra sao**.

## 4. Số tự tăng: tự cấp số khi thêm bản ghi

**Auto-increment** và **identity** là các cơ chế phổ biến để DBMS tự cấp giá trị số cho một cột khi thêm hàng. Tên cú pháp khác nhau theo hệ quản trị:

- PostgreSQL: `GENERATED ... AS IDENTITY`, thường được hỗ trợ bởi sequence nội bộ. Kiểu `SERIAL` là cách viết cũ, dựa trên sequence và giá trị mặc định.
- MySQL: `AUTO_INCREMENT`.
- Microsoft SQL Server: `IDENTITY(seed, increment)`.
- SQLite: cột `INTEGER PRIMARY KEY` trong bảng rowid thông thường nhận cơ chế cấp rowid tự động; từ khóa `AUTOINCREMENT` bổ sung quy tắc không tái sử dụng một số rowid đã từng cấp thành công, với chi phí quản lý thêm.

Cách cấp phát chính xác, quy tắc tràn số, khóa và việc tái sử dụng giá trị thay đổi theo sản phẩm.

### 4.1. PostgreSQL: `GENERATED AS IDENTITY`

Ví dụ với PostgreSQL:

```sql
CREATE TABLE sales_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
        CHECK (total_amount >= 0)
);

INSERT INTO sales_orders (customer_name, total_amount)
VALUES ('An', 350000.00)
RETURNING order_id;
```

DBMS cấp `order_id`. Với bảng mới được tạo theo cấu hình mặc định, ID đầu tiên thường là `1`; kết quả thực tế tùy trạng thái sequence và cấu hình hiện tại.

- `BIGINT` là kiểu số nguyên 64 bit có dấu trong PostgreSQL, thích hợp cho không gian ID lớn hơn `INTEGER`.
- `GENERATED ALWAYS AS IDENTITY` yêu cầu giá trị mặc định được sinh bởi DBMS; nhập ID thủ công có các quy tắc và cơ chế override riêng.
- `PRIMARY KEY` đặt ràng buộc duy nhất, không `NULL` và tạo cấu trúc hỗ trợ tra cứu theo cách DBMS triển khai.
- `RETURNING order_id` trả lại ID **của đúng hàng vừa được câu lệnh thêm**, không cần đi tìm hàng “mới nhất” sau đó.

Nếu muốn cho phép ứng dụng **đôi khi** cung cấp ID tường minh trong quá trình import, PostgreSQL có biến thể `GENERATED BY DEFAULT AS IDENTITY`; cần thiết kế quyền và quy trình import cẩn thận để tránh xung đột hoặc lệch trạng thái sinh ID.

### 4.2. MySQL: `AUTO_INCREMENT`

Một ví dụ tương đương theo cú pháp MySQL:

```sql
CREATE TABLE sales_orders (
    order_id BIGINT NOT NULL AUTO_INCREMENT,
    customer_name VARCHAR(100) NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (order_id),
    CHECK (total_amount >= 0)
) ENGINE=InnoDB;

INSERT INTO sales_orders (customer_name, total_amount)
VALUES ('An', 350000.00);

SELECT LAST_INSERT_ID() AS new_order_id;
```

`LAST_INSERT_ID()` phản ánh giá trị tự tăng phát sinh trong **ngữ cảnh kết nối MySQL hiện tại** theo quy tắc của MySQL. Vì vậy, khi dùng connection pool, không thể thực hiện `INSERT` ở một kết nối rồi tùy tiện gọi `LAST_INSERT_ID()` từ kết nối khác và mong nhận đúng ID.

Với câu lệnh thêm nhiều hàng hoặc các trường hợp cập nhật đặc biệt, hãy xem quy tắc của MySQL thay vì tự suy rằng hàm trả toàn bộ danh sách ID vừa sinh.

### 4.3. Microsoft SQL Server: `IDENTITY`

Ví dụ T-SQL:

```sql
CREATE TABLE dbo.sales_orders (
    order_id BIGINT IDENTITY(1, 1) PRIMARY KEY,
    customer_name NVARCHAR(100) NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL
        CHECK (total_amount >= 0)
);

INSERT INTO dbo.sales_orders (customer_name, total_amount)
OUTPUT INSERTED.order_id
VALUES (N'An', 350000.00);
```

`IDENTITY(1, 1)` biểu thị giá trị bắt đầu và bước tăng. Mệnh đề `OUTPUT INSERTED.order_id` cho phép nhận ID sinh bởi câu lệnh. Trong SQL Server, không nên dùng `SELECT MAX(order_id)` để lấy ID vừa thêm; `@@IDENTITY` cũng có thể gây nhầm khi trigger sinh identity ở phạm vi khác. `OUTPUT` hoặc cơ chế trả khóa an toàn của driver thường rõ ràng hơn.

### 4.4. SQLite: rowid và `AUTOINCREMENT` không giống nhau

Trong bảng SQLite rowid thông thường:

```sql
CREATE TABLE notes (
    note_id INTEGER PRIMARY KEY,
    note_text TEXT NOT NULL
);

INSERT INTO notes (note_text)
VALUES ('Ghi chú đầu tiên');

SELECT last_insert_rowid();
```

`INTEGER PRIMARY KEY` là bí danh của rowid trong cấu trúc bảng tương ứng (không áp dụng nguyên xi cho bảng `WITHOUT ROWID`). SQLite có thể tự chọn rowid khi ứng dụng không cung cấp. Từ khóa `AUTOINCREMENT` làm thay đổi thuật toán chọn rowid, ngăn tái sử dụng những rowid từng được cấp cho giao dịch đã commit theo cơ chế SQLite; nó làm tăng chi phí và **không làm dãy liên tục**. Nhiều trường hợp SQLite không cần dùng `AUTOINCREMENT`.

**Kết luận:** các sản phẩm đều có cách sinh số, nhưng không thể copy một lệnh DDL từ PostgreSQL sang SQLite hoặc MySQL và kỳ vọng cùng một ý nghĩa chi tiết.

## 5. Sequence: bộ sinh số có trạng thái

**Sequence** là đối tượng hoặc cơ chế giữ trạng thái cấp phát số trong DBMS. Nó thường có các thuộc tính:

- Giá trị bắt đầu (*start*).
- Bước tăng hoặc giảm (*increment*).
- Giới hạn trên, giới hạn dưới theo kiểu/cấu hình.
- Cơ chế cache các giá trị để giảm chi phí cấp phát.
- Tùy chọn chạy vòng (*cycle*) ở các hệ có hỗ trợ.

Một sequence có thể dùng làm mặc định của một cột, hoặc được nhiều câu lệnh sử dụng. Trong PostgreSQL, cột identity được hỗ trợ bởi một sequence gắn với cột; còn sequence tạo riêng là một đối tượng mà lập trình viên/DBA có thể quản lý trực tiếp.

### 5.1. Ví dụ PostgreSQL tạo sequence tường minh

```sql
-- Ví dụ độc lập với các bảng ở phần trước.
CREATE SEQUENCE ticket_number_seq
    AS BIGINT
    START WITH 1000
    INCREMENT BY 1
    CACHE 20;

CREATE TABLE support_tickets (
    ticket_id BIGINT PRIMARY KEY
        DEFAULT nextval('ticket_number_seq'),
    subject VARCHAR(200) NOT NULL
);

-- Thiết lập quan hệ sở hữu để quản lý vòng đời đối tượng thuận tiện hơn.
ALTER SEQUENCE ticket_number_seq
    OWNED BY support_tickets.ticket_id;

INSERT INTO support_tickets (subject)
VALUES ('Không nhận được email')
RETURNING ticket_id;
```

`nextval('ticket_number_seq')` xin **một số mới** từ sequence. Bắt đầu từ 1000 không có nghĩa mọi hàng trong bảng sẽ có ID 1000, 1001, 1002 mãi mãi không thiếu; sequence vẫn có quy tắc về giao dịch, cache, lỗi và giới hạn.

Hình dung đường đi:

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant DB as DBMS
    participant Seq as Sequence
    participant T as Bảng support_tickets
    App->>DB: INSERT ticket, không cung cấp ticket_id
    DB->>Seq: nextval()
    Seq-->>DB: Giá trị mới, ví dụ 1000
    DB->>T: Kiểm tra ràng buộc, ghi hàng
    T-->>DB: Kết quả câu lệnh
    DB-->>App: RETURNING ticket_id
```

Lệnh `nextval()` **cấp số**; còn `PRIMARY KEY` ở bảng **bảo vệ tính duy nhất khi ghi**. Đó là hai trách nhiệm khác nhau.

### 5.2. Sequence có thể dùng ngoài khóa chính

Một hệ thống có thể cần số thứ tự **nội bộ** cho phiếu xử lý, mã lô hoặc công việc. Sequence có thể được dùng cho cột không phải khóa chính, nhưng phải cân nhắc:

1. Số đó có thực sự là mã nghiệp vụ không?
2. Có được phép nhảy số không?
3. Nếu bộ sinh được nhiều bảng dùng chung, cần bảo đảm phạm vi quản trị và vòng đời của nó ra sao?
4. Nếu người dùng cần một dãy số pháp lý không thiếu, sequence thông thường có đáp ứng không?

Thông thường sequence **không phù hợp làm cam kết “không được thiếu bất kỳ số nào”**. Những yêu cầu nghiêm ngặt về số chứng từ phải được mô hình hóa theo quy tắc nghiệp vụ và pháp lý, thường chỉ đánh số ở thời điểm xác nhận bằng một quy trình giao dịch riêng, có kiểm soát hủy/sai và khả năng kiểm toán. Không nên ngầm coi số đã lấy nhưng chưa có chứng từ là một chứng từ hợp lệ.

## 6. Vì sao số tự tăng và sequence có thể bị nhảy?

Trong thực tế, bạn có thể thấy `1001, 1002, 1005, 1008` mà không có các ID xen giữa. Điều đó **không tự chứng minh dữ liệu đã bị xóa hoặc thất lạc**.

### 6.1. Giao dịch rollback không trả lại số đã cấp

Ví dụ PostgreSQL:

```sql
BEGIN;
SELECT nextval('ticket_number_seq'); -- Ví dụ cấp 1001
ROLLBACK;

SELECT nextval('ticket_number_seq'); -- Có thể nhận 1002 hoặc số khác
```

Trong PostgreSQL, việc cấp giá trị bằng `nextval()` không bị hoàn tác khi giao dịch `ROLLBACK`. Sequence được thiết kế để cấp số hiệu quả khi có nhiều kết nối tranh chấp, không để cam kết dãy số gapless.

Không nên học thuộc số `1001` hoặc `1002` của ví dụ như kết quả bắt buộc: sequence có thể đã được sử dụng, có cache hoặc cấu hình khác.

### 6.2. Những nguyên nhân khác gây khoảng trống

- `INSERT` thất bại sau khi DBMS đã xin số, ví dụ vi phạm khóa duy nhất hoặc `CHECK`.
- Giao dịch bị rollback hoặc ứng dụng hủy yêu cầu.
- Cache giá trị của sequence/identity và khởi động lại hoặc chuyển đổi dự phòng.
- Một số ID được cấp nhưng không dùng hoặc được dành trước theo thuật toán.
- Hàng đã ghi có thể bị xóa sau đó.
- Cấu hình bước nhảy khác 1 hoặc nhiều nơi cùng cấp số theo vùng giá trị.
- Thao tác quản trị thay đổi bộ sinh số.

**Đừng viết luật nghiệp vụ “bản ghi kế tiếp phải có ID bằng ID trước + 1”.** ID là định danh, không phải bộ đếm chứng minh đủ số sự kiện.

### 6.3. Thứ tự nhận số không phải thứ tự COMMIT

Giả sử có hai giao dịch:

| Thời điểm | Giao dịch A | Giao dịch B |
|---|---|---|
| T1 | Lấy ID 201 | — |
| T2 | Chưa commit | Lấy ID 202 |
| T3 | Chưa commit | COMMIT đơn hàng 202 |
| T4 | COMMIT đơn hàng 201 | — |

Số 201 nhỏ hơn 202, nhưng đơn 202 có thể hiển thị cho người khác trước đơn 201. Nếu A rollback, số 201 có thể không có hàng tương ứng nào. Vì thế, ID tăng dần không phải dấu thời gian đáng tin cậy cho thứ tự hoàn thành giao dịch.

### 6.4. Không sinh ID bằng `MAX(id) + 1`

Cách sau nguy hiểm khi nhiều kết nối ghi đồng thời:

```sql
-- Minh họa một cách làm KHÔNG AN TOÀN trong tình huống đồng thời.
SELECT COALESCE(MAX(order_id), 0) + 1
FROM sales_orders;

-- Nếu nhiều ứng dụng cùng đọc MAX, chúng có thể chọn cùng một ID.
```

Hai giao dịch có thể cùng đọc MAX bằng 200, cùng quyết định thêm ID 201. Một bên sẽ lỗi ràng buộc; nếu bảng thiếu ràng buộc thì còn có nguy cơ tạo dữ liệu trùng. Cách chuẩn là để DBMS cấp ID hoặc dùng thuật toán sinh ID thích hợp và bảo vệ bằng khóa duy nhất.

## 7. UUID là gì?

**UUID** (*Universally Unique Identifier*) là định danh rộng **128 bit**, thường được hiển thị dưới dạng 32 chữ số hệ thập lục phân kèm bốn dấu gạch nối, ví dụ:

```text
550e8400-e29b-41d4-a716-446655440000
xxxxxxxx-xxxx-Mxxx-Nxxx-xxxxxxxxxxxx
               ^    ^
               |    nhóm bit phiên bản và biến thể được mã hóa
```

Có nhiều **phiên bản UUID**, không phải mọi UUID đều được sinh bằng cách lấy ngẫu nhiên 128 bit. Các phiên bản xác định cách bố trí bit và chiến lược tạo giá trị.

### 7.1. UUID phiên bản 4 (UUIDv4)

UUIDv4 dùng các bit ngẫu nhiên cho phần có thể thay đổi, ngoài những bit quy định cho phiên bản và biến thể. Khi dùng nguồn ngẫu nhiên phù hợp, xác suất va chạm cực nhỏ trong các hệ thống thực tế có quy mô hợp lý.

Ưu điểm:

- Có thể sinh trên client hoặc server mà không xin số từ một sequence trung tâm.
- Nhiều thiết bị offline có thể tạo bản ghi trước khi đồng bộ.
- Định danh thường không tiết lộ số lượng bản ghi hay dãy tăng trực tiếp.

Điểm cần cân nhắc:

- Không nên hiểu xác suất va chạm cực nhỏ là **bảo đảm toán học tuyệt đối không trùng**.
- Khi thêm vào chỉ mục B-tree, UUIDv4 ngẫu nhiên thường làm giá trị chèn trải rộng, khác với khóa tăng dần; tác động thực tế phụ thuộc workload và cách DBMS lưu chỉ mục.
- UUID không phải cơ chế phân quyền hay bí mật. Người biết UUID vẫn phải được kiểm tra quyền truy cập tài nguyên.

### 7.2. UUID phiên bản 7 (UUIDv7)

UUIDv7 kết hợp **thành phần thời gian Unix ở mức mili giây** với phần bit còn lại phục vụ đặc tính duy nhất/thuật toán sinh. Các UUIDv7 được sinh ở những thời điểm khác nhau thường có tính sắp xếp theo thời gian hữu ích, có thể tạo mức cục bộ cho chỉ mục tốt hơn UUIDv4 trong nhiều kiểu tải ghi.

Nhưng cần thận trọng:

- Không bảo đảm mọi UUIDv7 trên mọi máy sẽ có thứ tự tuyệt đối trùng với thời điểm sự kiện, vì đồng hồ có thể lệch, nhiều UUID được sinh trong cùng mili giây và cách sinh phần còn lại khác nhau.
- Thành phần thời gian có thể tiết lộ thời điểm tạo gần đúng; cân nhắc nếu tính riêng tư của thời gian phát sinh quan trọng.
- Hỗ trợ sinh UUIDv7 trong DBMS, extension, driver và ngôn ngữ lập trình phụ thuộc phiên bản. Không thể tự cho rằng một hàm UUID bất kỳ trả UUIDv7.

### 7.3. UUID phiên bản 1 (UUIDv1) và tính riêng tư

UUIDv1 được tạo theo cơ chế dựa trên thời gian và thông tin định danh nút theo thiết kế của phiên bản đó. Những cách triển khai có thể bộc lộ thông tin về thời gian hoặc nguồn sinh. Nếu định danh được đưa ra bên ngoài, nên đánh giá lựa chọn phiên bản và cách triển khai thay vì chỉ gọi chung mọi thứ là “UUID ngẫu nhiên”.

Ở mức nhập môn, ba phân biệt quan trọng là: **v4 thiên về ngẫu nhiên, v7 thiên về thứ tự thời gian, v1 là thiết kế cũ thiên về thời gian/nút**. Phiên bản nào cũng cần sử dụng thư viện đáng tin cậy và kiểm tra phạm vi duy nhất ở nơi lưu dữ liệu.

## 8. Sinh và lưu UUID trong cơ sở dữ liệu

### 8.1. PostgreSQL: dùng kiểu `UUID`

PostgreSQL có kiểu dữ liệu `UUID` chuyên biệt, không cần lưu UUID dưới dạng chuỗi 36 ký tự để biểu diễn dấu gạch nối.

```sql
-- Dùng một PostgreSQL có sẵn hàm gen_random_uuid().
CREATE TABLE user_sessions (
    session_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO user_sessions (user_id)
VALUES (42)
RETURNING session_id;
```

`gen_random_uuid()` tạo UUIDv4 trong những phiên bản PostgreSQL có hỗ trợ. Khả năng dùng hàm và yêu cầu extension ở các bản cũ phải được kiểm tra theo môi trường triển khai. Nếu muốn UUIDv7, cần hàm hoặc thư viện sinh UUIDv7 được hỗ trợ bởi đúng phiên bản, không nên tự đổi tên hàm mà không kiểm tra.

`DEFAULT` chỉ cung cấp giá trị khi ứng dụng không gửi ID. `PRIMARY KEY` vẫn là ràng buộc bảo vệ duy nhất và không `NULL`. Nếu ứng dụng sinh UUID, có thể truyền UUID đó ngay trong lệnh `INSERT` thay vì dùng mặc định.

### 8.2. Tạo UUID trước khi chạm tới DBMS

Một ứng dụng di động làm việc offline có thể tạo UUID bằng thư viện của nền tảng, lưu bản ghi trong cơ sở dữ liệu nhúng rồi gửi bản ghi lên API khi có mạng:

```text
Thiết bị A (offline)                          Server trung tâm
1. Sinh UUID cho đơn hàng                      4. Nhận UUID và payload
2. Lưu đơn vào SQLite cục bộ           --->     5. Kiểm tra quyền, dữ liệu và tính duy nhất
3. Khi có mạng, gửi qua API                    6. Ghi vào DBMS, trả trạng thái đồng bộ
```

Điều này giúp ID được quyết định trước khi server xác nhận ghi. Tuy nhiên, để xử lý retry an toàn, hệ thống còn cần **idempotency**: cùng một yêu cầu gửi lại không được vô ý tạo hai đơn hàng. UUID có thể tham gia thiết kế idempotency, nhưng bản thân việc có UUID **không tự ngăn ghi trùng nghiệp vụ** nếu API mỗi lần thử lại đều tạo một hàng mới.

Một trường hợp có hai thiết bị chỉnh sửa cùng một bản ghi vẫn cần quy tắc đồng bộ và giải quyết xung đột độc lập với lựa chọn ID.

### 8.3. Các sản phẩm khác lưu UUID như thế nào?

| Hệ | Ví dụ biểu diễn/lưu trữ | Lưu ý |
|---|---|---|
| PostgreSQL | Kiểu `UUID` | Có kiểu chuyên biệt và các hàm sinh tùy phiên bản |
| SQL Server | `uniqueidentifier` | Hàm `NEWID()` tạo GUID; cách sinh tuần tự/thuật toán khác cần xem chi tiết |
| MySQL | `BINARY(16)` hoặc `CHAR(36)` | MySQL có hàm `UUID()` và các hàm chuyển đổi biểu diễn nhị phân ở những phiên bản tương ứng; không mặc định hàm `UUID()` sinh v4 |
| SQLite | `TEXT` hoặc `BLOB` | Không có kiểu UUID cứng theo cơ chế lưu trữ truyền thống; ứng dụng phải thống nhất định dạng và xác thực |

**UUID có độ dài logic 128 bit = 16 byte**, nhưng chuỗi hiển thị thường dài 36 ký tự bao gồm dấu gạch nối. Khi lưu bằng `CHAR(36)`/`VARCHAR(36)`, chi phí lưu trữ và chỉ mục khác với kiểu UUID nhị phân hoặc native; điều đó không có nghĩa mọi DBMS dùng đúng 16 byte tổng chi phí vật lý cho một giá trị UUID. Còn có metadata và cấu trúc index.

Nếu lưu UUID thành `BINARY(16)`, phải thống nhất quy ước thứ tự byte/biểu diễn khi chuyển qua API, ứng dụng, ETL và các hệ quản trị. Không được tùy tiện so sánh chuỗi UUID với byte UUID mà không có phép chuyển đổi đúng.

## 9. So sánh tác động tới chỉ mục và giao dịch

Khóa chính thường được sử dụng để tra cứu, nối bảng và được đánh chỉ mục. Đặc điểm **cách phân bố giá trị chèn** ảnh hưởng tới hiệu năng tùy cấu trúc chỉ mục và cách lưu dữ liệu.

### 9.1. Số tăng dần thường có tính cục bộ khi chèn

Với một chỉ mục B-tree điển hình, khóa tăng dần thường được thêm về phía cuối dải khóa, giúp việc ghi và cache có tính cục bộ tốt trong nhiều tình huống. Nhưng đây không phải quy tắc tuyệt đối “số tăng dần luôn nhanh”: có thể phát sinh tranh chấp điểm ghi nóng, đặc biệt trong tải đồng thời cao hoặc thiết kế phân vùng cụ thể.

### 9.2. UUIDv4 ngẫu nhiên dễ phân tán vị trí chèn

UUIDv4 thường không có thứ tự tự nhiên tương ứng với lúc sinh, nên các khóa mới có thể rải trên nhiều vùng của chỉ mục. Tùy DBMS, điều này có thể gây thêm page split, tải ghi hoặc mức sử dụng cache. UUIDv7 có xu hướng cải thiện tính cục bộ theo thời gian, nhưng vẫn phải đo với dữ liệu và cơ sở hạ tầng thực tế.

### 9.3. Khóa ngoại cũng chịu ảnh hưởng độ rộng

Giả sử đơn hàng có 10 dòng hàng. Nếu `order_id` là `BIGINT`, mỗi dòng hàng tham chiếu bằng một giá trị số nguyên; nếu `order_id` là UUID, mỗi tham chiếu chứa một định danh rộng 128 bit theo kiểu lưu trữ. Với số lượng khóa ngoại lớn, kích thước cột và chỉ mục liên quan có thể quan trọng.

Tuy vậy, việc chọn kiểu không chỉ dựa vào kích thước: UUID có thể giảm phức tạp cấp phát trong một hệ offline nhiều thiết bị, có giá trị vận hành vượt chi phí tăng thêm của chỉ mục.

### 9.4. Độ rộng không thay thế thiết kế dữ liệu

Những yếu tố thường ảnh hưởng hiệu năng mạnh hơn việc chỉ đổi cách tạo ID gồm:

- Có chỉ mục phù hợp trên các cột tìm kiếm và khóa ngoại hay không.
- Truy vấn có sử dụng điều kiện lọc và phép nối hợp lý không.
- Bảng có nhiều thao tác cập nhật/ghi cạnh tranh không.
- Database có đủ tài nguyên I/O, RAM và khả năng giám sát không.
- Dữ liệu được phân vùng hoặc sao chép thế nào khi tăng tải.
- Tính toàn vẹn và độ dài giao dịch có được kiểm soát hay không.

Đừng chuyển mọi khóa từ UUID sang số tự tăng chỉ dựa trên một kết luận định tính về hiệu năng. Hãy đo theo truy vấn và môi trường dự kiến.

## 10. Một thiết kế kết hợp: khóa nội bộ và UUID công khai

Có những hệ thống muốn **khóa nội bộ gọn** để nối nhiều bảng, đồng thời muốn **mã công khai không cần số tăng** cho đường dẫn API hoặc đồng bộ dịch vụ. Ta có thể lưu cả hai:

```sql
-- PostgreSQL: ví dụ minh họa, không phụ thuộc những bảng ở trên.
CREATE TABLE customer_orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id UUID NOT NULL DEFAULT gen_random_uuid() UNIQUE,
    customer_id BIGINT NOT NULL,
    order_code VARCHAR(30) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE customer_order_items (
    order_id BIGINT NOT NULL REFERENCES customer_orders(id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_code VARCHAR(30) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no)
);

INSERT INTO customer_orders (customer_id, order_code)
VALUES (42, 'ORD-2026-000042')
RETURNING id, public_id, order_code;
```

Ở đây:
- `id` là PK dạng số, DBMS cấp trong phạm vi bảng.
- `public_id` là định danh UUID với ràng buộc `UNIQUE`, có thể đưa vào API.
- `order_code` là mã nghiệp vụ riêng, cần kiểm soát quy tắc và phạm vi duy nhất.
- `customer_order_items.order_id` là FK tới PK nội bộ. Khóa chính của dòng hàng là cặp `(order_id, line_no)`: ví dụ một đơn có các dòng 1, 2, 3.

Sơ đồ liên kết:

```mermaid
erDiagram
    CUSTOMER_ORDERS ||--o{ CUSTOMER_ORDER_ITEMS : contains
    CUSTOMER_ORDERS {
        bigint id PK
        uuid public_id UK
        string order_code UK
        bigint customer_id
        timestamp created_at
    }
    CUSTOMER_ORDER_ITEMS {
        bigint order_id PK,FK
        int line_no PK
        string product_code
        int quantity
    }
```

**Ưu điểm:** có thể dùng số nguyên để nối bảng nội bộ và UUID để chia sẻ định danh mà không lộ trực tiếp dãy số tăng.

**Đổi lại:** phải duy trì thêm cột, chỉ mục duy nhất, ánh xạ ID và quy trình xử lý khi có nhiều nguồn dữ liệu. Đây không phải kiến trúc bắt buộc; với nhiều hệ chỉ cần một loại khóa nhất quán.

Và rất quan trọng: **UUID công khai không phải quyền truy cập**. Khi người dùng gọi `GET /orders/{public_id}`, backend vẫn phải xác thực danh tính và kiểm tra người dùng có quyền xem đơn đó.

## 11. Sinh ID trước hay sau khi ghi?

Câu hỏi quyết định kiến trúc là **thời điểm biết ID**.

### 11.1. Với identity/auto-increment

Ứng dụng thường chưa biết ID trước khi ghi. Một luồng tạo đơn và dòng hàng:

1. Gửi `INSERT` đơn hàng.
2. Nhận ID vừa sinh bằng `RETURNING`, `OUTPUT`, generated keys của driver hoặc cơ chế đúng DBMS/kết nối.
3. Dùng ID đó làm khóa ngoại khi thêm các dòng hàng.
4. `COMMIT` giao dịch sau khi mọi thao tác cần thiết đã thành công; nếu lỗi, `ROLLBACK`.
5. Chấp nhận rằng ID đã cấp trong giao dịch lỗi có thể không được dùng lại.

Ví dụ PostgreSQL trong cùng giao dịch:

```sql
BEGIN;

INSERT INTO sales_orders (customer_name, total_amount)
VALUES ('Bình', 120000.00)
RETURNING order_id;

-- Ứng dụng lấy đúng order_id vừa trả về rồi truyền làm FK
-- trong các lệnh INSERT chi tiết tương ứng.

COMMIT;
```

Trong ứng dụng, các bước `INSERT` và truyền khóa ngoại cần triển khai có kiểm soát. Không nên truy vấn `MAX(order_id)` để tìm dòng vừa tạo vì các giao dịch khác có thể đang ghi đồng thời.

### 11.2. Với UUID tạo ở ứng dụng

Ứng dụng có thể sinh ID trước, xây dựng cấu trúc đơn hàng/chi tiết trên thiết bị rồi gửi lên server:

1. Sinh UUID cho đơn hàng bằng thư viện đáng tin cậy.
2. Gắn UUID đó vào các bản ghi cần tham chiếu ở lớp nghiệp vụ.
3. Khi online, gửi yêu cầu có ID đã biết.
4. Server kiểm tra dữ liệu, tính duy nhất, idempotency và quyền, sau đó ghi giao dịch.

Tuy nhiên, nếu DBMS có khóa `BIGINT` nội bộ và UUID chỉ là mã công khai, ứng dụng vẫn cần ánh xạ UUID sang PK số trong lúc ghi chi tiết. Quyết định dùng một hoặc hai định danh phải thống nhất xuyên suốt mô hình dữ liệu.

### 11.3. Tạo ID duy nhất không đồng nghĩa giao dịch đã thành công

Dù nhận ID do DB cấp hoặc tự sinh UUID, ID có thể tồn tại trong log hoặc bộ nhớ ứng dụng khi giao dịch cuối cùng chưa commit. Vì thế, không nên coi “đã có ID” là bằng chứng đơn hàng đã được lưu thành công.

Một API trả kết quả phải phân biệt:

- **ID đã được đề xuất/sinh:** có thể chưa tồn tại trong bảng.
- **Bản ghi đã được ghi và commit:** dữ liệu đã được DBMS chấp nhận theo giao dịch.
- **Sự kiện nghiệp vụ hoàn tất:** có thể còn cần thanh toán, kho hoặc các dịch vụ khác xác nhận.

## 12. Duy nhất trong một bảng, một database hay toàn hệ thống?

**Phạm vi duy nhất** phải được định nghĩa rõ.

### 12.1. Auto-increment thường chỉ có phạm vi bộ sinh/bảng

Hai bảng `customers` và `orders` đều có thể có bản ghi ID `1` mà không có xung đột vì chúng là các quan hệ khác nhau. Hai database hoặc hai môi trường staging/production cũng có thể cùng một ID. Đừng dùng số `42` đơn lẻ để nhận diện một bản ghi toàn công ty nếu không kèm theo loại đối tượng và nguồn dữ liệu.

### 12.2. Sequence có thể được chia sẻ, nhưng phải quản trị nhất quán

Một sequence có thể phát số cho nhiều cột/bảng nếu cùng sử dụng một bộ sinh. Tuy nhiên, điều này không bảo đảm mọi nơi khác cũng dùng sequence đó hoặc không có thao tác nhập tay. Nếu tạo nhiều sequence độc lập trong các vùng dịch vụ khác nhau, số của chúng có thể trùng dù từng sequence riêng vẫn hoạt động đúng.

### 12.3. UUID giúp giảm phụ thuộc vào cấp phát tập trung

Các tiến trình độc lập có thể sinh UUID mà không phối hợp với DBMS tại thời điểm sinh. Với thuật toán UUID phù hợp, xác suất trùng trên toàn hệ thống cực nhỏ, nhưng vẫn cần ràng buộc `UNIQUE`/`PRIMARY KEY` khi ghi vào nguồn dữ liệu chung.

Trong các hệ có yêu cầu pháp lý hoặc nghiệp vụ về duy nhất tuyệt đối, cần xác định quy trình chấp nhận giá trị, xử lý ngoại lệ và cách phát hiện va chạm, không chỉ dựa vào tên “Universally Unique”.

## 13. Các lỗi thiết kế và vận hành thường gặp

### 13.1. Hiểu nhầm số tự tăng là dãy không thiếu

Nếu ứng dụng thấy `order_id` nhảy từ 100 sang 103, **không thể** kết luận đơn 101 và 102 bị xóa. Có thể sequence đã cấp số cho giao dịch thất bại hoặc giữ cache. Muốn kiểm toán việc tạo/hủy đơn, cần bảng trạng thái và nhật ký nghiệp vụ thích hợp.

### 13.2. Sinh số bằng `MAX(id) + 1`

Cách này dễ xung đột khi nhiều client chèn đồng thời. Dùng cơ chế cấp phát của DBMS hoặc thuật toán sinh định danh đã được kiểm chứng, và đặt ràng buộc duy nhất.

### 13.3. Dùng ID làm bảo mật

URL chứa UUID khó đoán hơn dãy số tăng trong nhiều trường hợp, nhưng **không thay được xác thực và phân quyền**. Nếu API cho phép đọc mọi tài nguyên khi biết ID, đó là lỗi kiểm soát truy cập, bất kể ID có định dạng nào.

### 13.4. Cho rằng UUIDv4 có thứ tự thời gian

UUIDv4 ngẫu nhiên không phản ánh thứ tự tạo. UUIDv7 có thành phần thời gian giúp thứ tự tương đối, nhưng vẫn không thay thế trường thời gian hoặc trình tự sự kiện có ý nghĩa nghiệp vụ.

### 13.5. Nghĩ `AUTO_INCREMENT`/`IDENTITY` tự thêm khóa chính

Một số cơ chế sinh giá trị **không tự tạo ràng buộc PK/UNIQUE**. Hãy khai báo khóa rõ ràng trong DDL thay vì chỉ dựa vào bộ sinh.

### 13.6. Dùng kiểu quá nhỏ

Nếu cột `INTEGER` hoặc sequence gần giới hạn kiểu, việc cấp giá trị mới có thể thất bại. Cần đánh giá sản lượng tăng trưởng, dung lượng và chiến lược migration trước khi cạn miền giá trị. `BIGINT` là lựa chọn phổ biến cho nhiều khóa kỹ thuật, nhưng cũng có giới hạn và chi phí.

### 13.7. Khôi phục/migration làm lệch sequence

Khi import dữ liệu có ID tường minh vào bảng dùng sequence, bộ sinh có thể tiếp tục phát số cũ và gặp xung đột với các giá trị đã có. Quy trình migration cần đối chiếu dữ liệu và đồng bộ trạng thái bộ sinh theo công cụ/cú pháp của DBMS.

Không nên tùy tiện chạy lệnh chỉnh sequence trên production mà không có khóa/quy trình kiểm soát tranh chấp: ứng dụng có thể vẫn đang ghi đồng thời.

### 13.8. Không thống nhất định dạng UUID

Nếu một dịch vụ lưu UUID dưới `CHAR(36)` còn dịch vụ khác dưới `BINARY(16)`, cần chuẩn hóa cách chuyển đổi, thứ tự byte, chữ hoa/thường, dấu gạch nối và serialization. Hai biểu diễn của cùng UUID không được tạo thành hai thực thể khác nhau vì lỗi mapping.

### 13.9. Dùng UUID làm thông tin phiên đăng nhập bí mật

UUID là định danh. Không nên tự mặc định UUID bất kỳ là **session secret** hoặc token bảo mật. Token xác thực có yêu cầu riêng về tính khó đoán, vòng đời, thu hồi và bảo vệ khỏi lộ lọt. Một cột tên `session_id` lưu UUID trong ví dụ mô hình dữ liệu không có nghĩa nó đủ an toàn để dùng làm bearer token.

### 13.10. Không xử lý lỗi trùng tại ranh giới ghi dữ liệu

Dù chọn UUID hay số tự tăng, ứng dụng phải xử lý lỗi `UNIQUE`/`PRIMARY KEY`: báo lỗi phù hợp, thử lại có kiểm soát nếu đúng ngữ nghĩa, hoặc khôi phục giao dịch. Không nên tự bỏ qua lỗi trùng rồi khẳng định thao tác đã thành công.

## 14. Quy trình lựa chọn theo tình huống

### 14.1. Câu hỏi ra quyết định

1. **ID có cần được sinh khi thiết bị offline không?** Nếu có, UUID sinh trên client là ứng viên phù hợp.
2. **Dữ liệu có chủ yếu được ghi vào một DBMS trung tâm không?** Nếu có, identity hoặc sequence thường đơn giản, hiệu quả và dễ quản trị.
3. **Nhiều dịch vụ độc lập có cùng tạo thực thể trước khi gửi vào một kho chung không?** UUID giúp giảm nhu cầu điều phối cấp ID tập trung.
4. **Có cần một mã chứng từ theo quy tắc pháp lý không?** Không lấy sequence gapful làm cam kết về dãy số không thiếu; cần thiết kế quy trình chứng từ riêng.
5. **Khóa có được sao chép vào rất nhiều bảng con/index không?** Độ rộng và tính cục bộ của khóa cần được đo.
6. **ID có bị công khai qua API không?** Quyền truy cập và mức lộ thông tin quan trọng hơn định dạng ID.
7. **Hệ thống có cần hợp nhất nhiều database từng cấp số độc lập không?** Cần kế hoạch ánh xạ khóa hoặc chiến lược ID phù hợp.

### 14.2. Một số quyết định tham khảo

| Bài toán | Gợi ý lựa chọn | Lý do |
|---|---|---|
| Ứng dụng CRUD nội bộ với một PostgreSQL trung tâm | `BIGINT GENERATED ... AS IDENTITY` | Triển khai gọn, tích hợp thuận tiện với FK |
| Phiếu xử lý cần số cấp từ một bộ sinh dùng riêng | `SEQUENCE` | Kiểm soát điểm bắt đầu, bước cấp và cách sử dụng |
| Ứng dụng offline trên nhiều điện thoại | UUID sinh ở client | Không cần gọi server để xin định danh ban đầu |
| Hệ thống hợp nhất dữ liệu từ nhiều nguồn | UUID hoặc kế hoạch namespace/mapping khóa | Tránh xung đột khi nhập dữ liệu từ các nguồn độc lập |
| API bên ngoài nhưng quan hệ nội bộ rất lớn | `BIGINT` nội bộ + `UUID` công khai, nếu lợi ích đáng chi phí | Cân bằng khóa nhỏ cho FK và định danh API |
| Số hóa đơn phải tuân thủ quy trình nghiêm ngặt | Quy trình đánh số nghiệp vụ/ghi nhận hủy có kiểm toán | ID kỹ thuật không bảo đảm không có khoảng trống |
| Dữ liệu sự kiện lớn cần khóa có đặc điểm thời gian | Cân nhắc UUIDv7 hoặc khóa thời gian–namespace có thiết kế | Tính cục bộ tốt hơn v4 trong một số workload; cần kiểm thử |

Đây là gợi ý kiến trúc, **không phải quy tắc bắt buộc**. Yêu cầu đặc thù, giới hạn sản phẩm, tính sẵn sàng và năng lực vận hành có thể dẫn đến lựa chọn khác.

## 15. Bài thực hành ngắn

### Bài 1: Phân biệt khóa và bộ sinh

Xét DDL PostgreSQL:

```sql
CREATE TABLE categories (
    category_id BIGINT GENERATED ALWAYS AS IDENTITY,
    category_name TEXT NOT NULL
);
```

**Hỏi:** `category_id` đã chắc chắn được bảo vệ khỏi hai giá trị trùng nhau hay chưa? Nếu chưa, nên thêm gì?

*Đáp án:* Identity cấp giá trị mặc định, không thay thế một ràng buộc duy nhất. Nên chọn `category_id` làm `PRIMARY KEY` nếu đây là định danh bản ghi, hoặc đặt `UNIQUE` thích hợp theo yêu cầu.

### Bài 2: Vì sao dãy số có lỗ hổng?

Hai giao dịch lần lượt lấy 501 và 502. Giao dịch thứ nhất rollback, giao dịch thứ hai commit. **Có nhất thiết phải tồn tại đơn có ID 501 không?**

*Đáp án:* Không. Trong các bộ sinh kiểu sequence thông dụng như PostgreSQL, giá trị đã lấy có thể không được sử dụng sau rollback. Dãy số không bảo đảm không thiếu.

### Bài 3: Lấy ID của hàng vừa thêm

Hai phiên làm việc đồng thời ghi vào `sales_orders`. Một lập trình viên đề nghị:

```sql
SELECT MAX(order_id) FROM sales_orders;
```

để lấy ID của đơn vừa ghi. **Có an toàn không?**

*Đáp án:* Không. ID lớn nhất có thể do phiên khác tạo; thứ tự cấp và commit còn có thể khác nhau. Trong PostgreSQL dùng `INSERT ... RETURNING order_id`; trong SQL Server có `OUTPUT INSERTED.order_id`; trong MySQL dùng cơ chế lấy ID đúng phạm vi kết nối hoặc API trả generated key của driver.

### Bài 4: Chọn ID khi offline

Ba kho vận độc lập lưu các chuyến giao hàng trên thiết bị không có mạng, sau đó đồng bộ về trung tâm. **Nên cân nhắc cơ chế nào?**

*Đáp án:* UUID sinh tại thiết bị có thể phù hợp vì không cần xin số từ server. Nhưng vẫn phải thiết kế xử lý retry, idempotency, xung đột cập nhật và ràng buộc duy nhất tại trung tâm.

### Bài 5: UUID có phải quyền truy cập?

Ứng dụng có URL dạng `/orders/550e8400-e29b-41d4-a716-446655440000`. **Có được bỏ kiểm tra xem người truy cập có quyền xem đơn hàng không?**

*Đáp án:* Không. UUID là định danh; backend vẫn phải xác thực người gọi và kiểm tra quyền trên đơn hàng.

### Bài 6: Số thứ tự chứng từ

Bộ phận kế toán muốn mọi số hóa đơn phát hành liên tục và quản lý cả hóa đơn hủy. **Có nên dùng `AUTO_INCREMENT` làm bằng chứng rằng không có số bị thiếu?**

*Đáp án:* Không. Sequence/identity có thể nhảy số khi giao dịch lỗi, rollback hoặc cache. Cần quy trình phát hành và ghi nhận trạng thái chứng từ phù hợp quy định áp dụng, có kiểm toán độc lập với ID kỹ thuật.

### Bài 7: Chọn một hay hai ID

Một hệ API có hàng trăm triệu dòng chi tiết đơn hàng và muốn khách hàng dùng mã khó đoán để tra cứu. **Có nhất thiết mọi bảng phải dùng UUID làm PK?**

*Gợi ý đáp án:* Không. Có thể dùng `BIGINT` cho liên kết nội bộ và `UUID` riêng để nhận diện bên ngoài, hoặc chọn một UUID thống nhất nếu đơn giản hóa đồng bộ là ưu tiên. Cần so sánh chi phí chỉ mục, FK, ánh xạ và vận hành; dù dùng UUID vẫn cần kiểm soát quyền.

### Bài 8: Tràn số và nhập dữ liệu

Sau đợt import có sẵn ID `1` đến `10000`, sequence vẫn ở trạng thái sinh `1`. **Có thể xảy ra lỗi gì?**

*Đáp án:* Lần thêm mới có thể xin ID đã tồn tại rồi vi phạm `PRIMARY KEY`. Cần đối chiếu và đồng bộ bộ sinh số theo hướng dẫn DBMS, trong quy trình migration có kiểm soát truy cập ghi đồng thời.

## 16. Ghi nhớ

- **Khóa chính** bảo vệ tính duy nhất và không `NULL` trong bảng; **cơ chế sinh ID** chỉ giúp cấp giá trị. Hai vai trò cần được thiết kế cùng nhau.
- **Auto-increment/identity** giúp DBMS phát số cho cột khi thêm hàng; cú pháp và quy tắc cụ thể khác nhau giữa PostgreSQL, MySQL, SQL Server và SQLite.
- **Sequence** là bộ sinh số có trạng thái; có thể dùng riêng nhưng không bảo đảm số liên tục, không có lỗ hổng hay đúng thứ tự commit.
- **UUID** là định danh 128 bit. UUIDv4 thiên về ngẫu nhiên; UUIDv7 có thành phần thời gian thuận tiện cho một số cách sắp xếp và tải ghi; vẫn phải bảo vệ bằng ràng buộc duy nhất.
- **Không dùng `MAX(id) + 1`** để cấp khóa trong hệ nhiều giao dịch đồng thời; hãy dùng cơ chế cấp phát của DBMS hoặc thuật toán định danh phù hợp.
- **ID không phải mã nghiệp vụ, mốc thời gian đáng tin cậy hay quyền truy cập.** Mã hóa đơn, thời gian tạo và phân quyền có những yêu cầu riêng.
- **Chọn cách sinh ID dựa trên nơi phát sinh dữ liệu, mức độ đồng thời, khả năng offline, cách đồng bộ, độ rộng khóa, chỉ mục và nhu cầu vận hành.**

Nắm vững số tự tăng, sequence và UUID giúp bạn thiết kế khóa chính và khóa ngoại đúng cách, tránh lỗi khi nhiều tiến trình cùng ghi, hỗ trợ di chuyển hoặc đồng bộ dữ liệu và lựa chọn chiến lược định danh có thể phát triển cùng hệ thống cơ sở dữ liệu.
