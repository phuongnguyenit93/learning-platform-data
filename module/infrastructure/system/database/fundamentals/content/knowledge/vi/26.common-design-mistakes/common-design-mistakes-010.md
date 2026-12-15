# Giả định mọi hệ quản trị có cùng hành vi, cú pháp và cách đặt tên

Một ứng dụng quản lý khóa học đang chạy tốt trên PostgreSQL có thể gặp lỗi khi chuyển sang MySQL, SQL Server hoặc Oracle Database. Có câu SQL vẫn chạy nhưng trả kết quả khác; có câu lệnh không chạy vì cú pháp khác; có tên bảng bị đổi cách viết hoa; có cột ngày giờ bị diễn giải theo múi giờ khác; cũng có migration tưởng như rollback được nhưng thực tế đã tự commit.

**SQL có một chuẩn chung, nhưng mỗi hệ quản trị cơ sở dữ liệu (DBMS) có dialect, kiểu dữ liệu, quy tắc đặt tên và hành vi vận hành riêng.** Khả năng tương thích không chỉ là sửa câu lệnh cho hết lỗi cú pháp. Ứng dụng còn phải bảo toàn ngữ nghĩa, tính toàn vẹn dữ liệu, transaction, bảo mật và hiệu năng.

Bài học thuộc chương **Lỗi thiết kế thường gặp** của module **DATABASE_FUNDAMENTALS**. Nội dung so sánh PostgreSQL, MySQL, SQL Server, Oracle Database và SQLite. Các ví dụ tập trung vào khác biệt thường gặp khi phát triển, tích hợp và chuyển đổi hệ quản trị; chi tiết cụ thể vẫn phụ thuộc phiên bản, edition, storage engine, collation và cấu hình.

Sau bài học, bạn có thể:

- Giải thích vì sao SQL chuẩn không đồng nghĩa mọi DBMS thực thi giống nhau.
- Phân biệt cú pháp SQL, dialect, driver và hành vi runtime.
- Tránh lỗi do viết hoa, quote identifier, từ khóa dành riêng và tên schema.
- Chọn kiểu dữ liệu có tính di động và hiểu các kiểu đặc thù.
- Xử lý đúng NULL, boolean, ngày giờ, timezone, collation và chuỗi.
- So sánh identity, auto-increment, sequence và cách lấy khóa vừa sinh.
- Nhận diện khác biệt ở upsert, pagination, function và parameter marker.
- Hiểu khác biệt về DDL transaction, isolation, locking và index.
- Thiết kế migration và tầng truy cập dữ liệu có kiểm soát dialect.
- Kiểm thử trên DBMS và phiên bản thực tế thay vì chỉ dựa vào SQLite hoặc một môi trường phát triển.

## 1. SQL chuẩn và SQL dialect

SQL được chuẩn hóa bởi ISO/IEC, nhưng các DBMS triển khai chuẩn theo phạm vi và thời điểm khác nhau. Ngoài ra, mỗi nhà cung cấp mở rộng ngôn ngữ để hỗ trợ tính năng riêng.

Ví dụ, các câu lệnh cơ bản sau khá phổ biến:

```sql
SELECT student_id, full_name
FROM students
WHERE student_id = 1001;

INSERT INTO students (student_id, full_name)
VALUES (1001, 'Nguyen An');

UPDATE students
SET full_name = 'An Nguyen'
WHERE student_id = 1001;
```

Nhưng khi cần tự sinh khóa, upsert, phân trang, lấy dữ liệu vừa INSERT, tạo index đồng thời, dùng kiểu JSON hoặc thay đổi schema trong transaction, cú pháp và hành vi có thể khác đáng kể.

**SQL dialect** là tập cú pháp, hàm, kiểu dữ liệu và phần mở rộng mà một DBMS hỗ trợ. PostgreSQL có PostgreSQL SQL dialect; MySQL có cú pháp và hàm riêng; SQL Server dùng Transact-SQL (T-SQL); Oracle dùng SQL cùng PL/SQL; SQLite có tập SQL và kiểu dữ liệu linh hoạt riêng.

### Chuẩn hóa không bảo đảm tương đương ngữ nghĩa

Hai DBMS có thể chấp nhận cùng một câu SQL nhưng khác nhau ở:

- Mặc định của transaction.
- Cách so sánh chuỗi.
- Thứ tự NULL khi sắp xếp.
- Mức cô lập và khóa.
- Kiểu dữ liệu thực tế.
- Cách xử lý DDL.
- Cách chuyển đổi dữ liệu.
- Hành vi khi vi phạm constraint.

Vì vậy, khi chuyển DBMS, cần kiểm tra cả **câu lệnh**, **kết quả** và **tác động vận hành**.

## 2. Phân biệt bốn lớp tương thích

Một ứng dụng có thể tương thích ở một lớp nhưng không tương thích ở lớp khác.

| Lớp | Câu hỏi | Ví dụ lỗi |
| --- | --- | --- |
| Cú pháp (syntax) | DBMS có hiểu câu SQL không? | Dùng LIMIT trong SQL Server mà không đổi cú pháp. |
| Ngữ nghĩa (semantics) | Câu lệnh có cùng ý nghĩa không? | Dùng TIMESTAMP nhưng kỳ vọng cùng quy tắc timezone. |
| Runtime/driver | Driver và DBMS có trao đổi đúng kiểu dữ liệu, tham số và lỗi không? | Placeholder hoặc kiểu UUID không tương thích. |
| Vận hành (operations) | Transaction, khóa, backup và migration có hành vi mong muốn không? | Giả định DDL có thể rollback ở mọi DBMS. |

Một ORM có thể sinh SQL phù hợp cho từng DBMS, nhưng không tự giải quyết mọi khác biệt về timezone, isolation, collation, constraint hoặc hiệu năng.

## 3. Quy tắc đặt tên và phân biệt chữ hoa/chữ thường

Một nguồn lỗi phổ biến là tên bảng hoặc cột được tạo với cách viết hoa khác nhau giữa môi trường.

### PostgreSQL

Identifier không quote được chuyển về chữ thường:

```sql
CREATE TABLE StudentProfile (
    StudentID BIGINT PRIMARY KEY
);
```

Tên thực tế được lưu và tham chiếu như studentprofile. Identifier được quote giữ nguyên chữ hoa/chữ thường:

```sql
CREATE TABLE "StudentProfile" (
    "StudentID" BIGINT PRIMARY KEY
);
```

Khi đã tạo tên có quote như vậy, câu truy vấn phải dùng đúng cách viết:

```sql
SELECT "StudentID"
FROM "StudentProfile";
```

### Oracle Database

Identifier không quote được chuẩn hóa thành chữ hoa. Identifier có quote giữ nguyên chính xác chữ hoa/chữ thường và trở nên nhạy với cách viết khi tham chiếu.

### MySQL

Tên database và table có thể nhạy với chữ hoa/chữ thường tùy hệ điều hành, filesystem và cấu hình lower_case_table_names. Tên column thường có quy tắc khác với tên database/table. Không giả định môi trường Windows và Linux sẽ xử lý tên table giống nhau.

### SQL Server

Độ nhạy chữ hoa/chữ thường của identifier phụ thuộc collation của database hoặc server. Một hệ thống dùng collation case-insensitive có thể coi Student và student là cùng tên; hệ thống case-sensitive có thể không.

### SQLite

Identifier thường không phân biệt chữ hoa/chữ thường trong cách tham chiếu, nhưng vẫn nên thống nhất quy ước đặt tên để tránh phụ thuộc vào hành vi riêng.

### Quy ước an toàn

- Dùng tên chữ thường, snake_case hoặc một quy ước nhất quán.
- Tránh phân biệt hai bảng chỉ bằng chữ hoa/chữ thường.
- Tránh tên trùng từ khóa SQL.
- Không quote identifier tùy tiện ở một số câu lệnh nhưng bỏ quote ở câu khác.
- Nếu dùng quote, dùng đúng quy tắc của dialect.
- Không dùng tên có dấu cách hoặc ký tự đặc biệt nếu không có yêu cầu rõ ràng.

Một quy ước portable thường là tên như students, student_profiles, course_id và created_at.

## 4. Quote identifier và từ khóa dành riêng

SQL chuẩn thường dùng dấu ngoặc kép để quote identifier:

```sql
SELECT "order", "group"
FROM "sales_records";
```

Nhưng các DBMS có thêm quy ước riêng:

| DBMS | Cách quote identifier thường gặp |
| --- | --- |
| PostgreSQL | Dấu ngoặc kép. |
| Oracle | Dấu ngoặc kép. |
| MySQL | Backtick; dấu ngoặc kép có thể phụ thuộc SQL mode. |
| SQL Server | Ngoặc vuông; dấu ngoặc kép khi QUOTED_IDENTIFIER được bật. |
| SQLite | Dấu ngoặc kép là dạng chuẩn; còn hỗ trợ một số dạng quote khác vì tương thích. |

Tên như user, order, group, rank hoặc key có thể là từ khóa trong một dialect hoặc phiên bản nhất định. Một tên hợp lệ trên PostgreSQL chưa chắc hợp lệ trên SQL Server hay Oracle.

**Cách tốt nhất là tránh từ khóa và tên gây mơ hồ**, thay vì dựa vào quote để làm mọi tên hoạt động.

## 5. Khác biệt về database, schema và namespace

Không phải DBMS nào cũng dùng khái niệm database và schema theo cùng một cách.

| DBMS | Mô hình namespace khái quát |
| --- | --- |
| PostgreSQL | Một server/cluster chứa nhiều database; mỗi database có các schema. |
| MySQL | Database và schema thường được dùng như từ đồng nghĩa. |
| SQL Server | Một database có thể chứa nhiều schema, mỗi schema có object. |
| Oracle Database | Schema gắn với user; tên schema thường là namespace của object. |
| SQLite | Một file database chính; có thể ATTACH thêm database file với tên schema. |

Ví dụ PostgreSQL:

```sql
SELECT *
FROM app.students;
```

Ví dụ SQL Server:

```sql
SELECT *
FROM app.students;
```

Cùng cách viết hai phần có thể xuất hiện ở cả hai, nhưng ý nghĩa của app và cách quản lý database khác nhau. Trong MySQL, app.students thường có nghĩa database app và table students; trong PostgreSQL hoặc SQL Server, app thường là schema bên trong database đang kết nối.

Khi thiết kế connection string, migration hoặc SQL nhiều schema, cần xác định rõ từng thành phần là database, schema, catalog hay owner theo DBMS đích.

## 6. Kiểu dữ liệu số và độ chính xác

Các kiểu INTEGER, BIGINT và DECIMAL/NUMERIC có mặt ở nhiều DBMS, nhưng miền giá trị, chuyển đổi và quy tắc overflow có thể khác.

### Số nguyên

- PostgreSQL có SMALLINT, INTEGER, BIGINT và không có kiểu số nguyên unsigned tích hợp tương đương MySQL.
- MySQL hỗ trợ thuộc tính UNSIGNED cho một số kiểu số.
- SQL Server có TINYINT, SMALLINT, INT, BIGINT; TINYINT là số không dấu 0–255.
- Oracle thường dùng NUMBER với precision/scale thay cho họ INT có cùng semantics như PostgreSQL.
- SQLite dùng storage class INTEGER theo cơ chế kiểu động, với miền lưu trữ số nguyên 64-bit có dấu.

Nếu một ứng dụng cần lưu giá trị từ 0 tới 4 tỷ, không thể mặc định INT ở mọi DBMS có cùng miền giá trị.

### Số thập phân

Với tiền tệ hoặc dữ liệu cần độ chính xác, ưu tiên DECIMAL(p,s) hoặc NUMERIC(p,s) khi DBMS hỗ trợ đúng nhu cầu.

```sql
CREATE TABLE invoices (
    invoice_id BIGINT PRIMARY KEY,
    total_amount DECIMAL(18, 2) NOT NULL
);
```

Không dùng FLOAT/REAL cho phép tính tiền cần chính xác thập phân vì đây là kiểu dấu phẩy động nhị phân.

Cần kiểm tra precision tối đa, scale tối đa, quy tắc làm tròn, overflow khi cộng hoặc nhân, quy tắc chuyển đổi giữa kiểu số và khả năng hỗ trợ số âm/unsigned.

### SQLite cần chú ý kiểu động

SQLite dùng type affinity và storage class. Khai báo DECIMAL(18,2) không bảo đảm hành vi và kiểm soát precision giống một DBMS có kiểu decimal cố định. Nếu cần kiểm tra dữ liệu nghiêm ngặt, phải thiết kế validation và kiểm thử rõ ràng.

## 7. BOOLEAN không giống nhau ở mọi DBMS

Ví dụ lưu trạng thái đang hoạt động:

| DBMS | Kiểu thường dùng |
| --- | --- |
| PostgreSQL | BOOLEAN. |
| MySQL | BOOLEAN/BOOL là alias của TINYINT(1). |
| SQL Server | BIT. |
| Oracle | SQL BOOLEAN có trong các phiên bản mới; hệ thống cũ thường dùng NUMBER(1) kèm CHECK. |
| SQLite | Thường dùng INTEGER với quy ước 0/1. |

Không giả định mọi DBMS đều có TRUE/FALSE literal, kiểu trả về và mapping driver giống nhau.

Với MySQL, BOOL là alias số; giá trị ngoài 0 và 1 có thể tồn tại nếu không có constraint phù hợp. Có thể áp đặt quy tắc:

```sql
CHECK (is_active IN (0, 1))
```

Nhưng cần kiểm tra phiên bản MySQL, vì các phiên bản cũ trước khi CHECK được thực thi có thể xử lý constraint khác.

Với SQLite, nên dùng CHECK nếu cần giới hạn miền giá trị:

```sql
CREATE TABLE feature_flags (
    flag_name TEXT PRIMARY KEY,
    is_enabled INTEGER NOT NULL CHECK (is_enabled IN (0, 1))
);
```

## 8. Chuỗi ký tự và giới hạn độ dài

Các DBMS hỗ trợ VARCHAR/NVARCHAR hoặc kiểu tương đương, nhưng độ dài có thể được tính theo ký tự, byte hoặc đơn vị mã hóa khác nhau tùy kiểu và hệ thống.

Cần phân biệt:

- Độ dài ký tự người dùng nhìn thấy.
- Số code point Unicode.
- Số byte sau mã hóa.
- Dung lượng lưu trữ thực tế.
- Collation và quy tắc so sánh.

Ví dụ một chuỗi tiếng Việt có dấu có thể chiếm nhiều byte trong UTF-8 hơn số ký tự hiển thị. Không nên tính giới hạn API chỉ bằng số byte nếu database và driver đang dùng quy tắc độ dài theo ký tự, hoặc ngược lại.

### VARCHAR và TEXT

- PostgreSQL có VARCHAR(n), CHARACTER VARYING(n) và TEXT; TEXT không có giới hạn độ dài khai báo tương tự VARCHAR(n).
- MySQL có VARCHAR với giới hạn phụ thuộc row size, charset và phiên bản; TEXT là họ kiểu riêng.
- SQL Server có VARCHAR, NVARCHAR, VARCHAR(MAX), NVARCHAR(MAX).
- Oracle có VARCHAR2 và CLOB; giới hạn phụ thuộc phiên bản và cấu hình.
- SQLite lưu chuỗi bằng TEXT, không áp dụng giới hạn VARCHAR(n) như các DBMS kiểu tĩnh theo cách tương tự.

Nếu cần giới hạn nghiệp vụ, ví dụ tên hiển thị tối đa 200 ký tự, hãy kiểm tra cả validation ứng dụng lẫn constraint ở DBMS đích.

## 9. UUID, JSON và kiểu dữ liệu đặc thù

### UUID

| DBMS | Cách lưu phổ biến |
| --- | --- |
| PostgreSQL | Kiểu UUID native. |
| SQL Server | UNIQUEIDENTIFIER. |
| MySQL | BINARY(16) hoặc CHAR(36), tùy cách triển khai. |
| Oracle | RAW(16) hoặc CHAR/VARCHAR2 theo quy ước. |
| SQLite | TEXT hoặc BLOB theo quy ước ứng dụng. |

Nếu dùng UUID trên nhiều DBMS, cần thống nhất cách mã hóa byte, thứ tự byte, dạng hiển thị và mapping driver. Không chỉ so sánh tên kiểu.

### JSON

- PostgreSQL có JSON và JSONB với cách lưu trữ/index khác nhau.
- MySQL có kiểu JSON native và các hàm thao tác JSON.
- SQL Server truyền thống thường lưu JSON trong NVARCHAR và dùng hàm JSON; hỗ trợ kiểu JSON riêng phụ thuộc phiên bản mới.
- Oracle có các khả năng JSON phụ thuộc phiên bản và kiểu cột được chọn.
- SQLite có thể dùng JSON functions/JSON extension; dữ liệu thường lưu dưới TEXT hoặc storage class phù hợp, không nên giả định có kiểu JSON vật lý giống PostgreSQL.

Nếu JSON là dữ liệu nghiệp vụ quan trọng, cần kiểm tra validation, index, query operator, path semantics và mapping giữa các DBMS.

### ENUM và kiểu do người dùng định nghĩa

PostgreSQL có ENUM và nhiều kiểu do người dùng định nghĩa. MySQL có ENUM riêng. SQL Server thường dùng CHECK hoặc bảng tham chiếu. Oracle có các cơ chế kiểu khác. SQLite thường biểu diễn bằng TEXT/INTEGER cùng CHECK.

Nếu cần di chuyển thường xuyên giữa DBMS, một bảng tham chiếu trạng thái hoặc VARCHAR cùng CHECK có thể dễ chuyển đổi hơn enum native, tùy yêu cầu.

## 10. Tự sinh khóa: IDENTITY, AUTO_INCREMENT và SEQUENCE

Không có một cú pháp duy nhất cho cột tự tăng.

### PostgreSQL

```sql
CREATE TABLE students (
    student_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL
);
```

PostgreSQL cũng có sequence độc lập và cú pháp serial cũ hơn. Với schema mới, identity thường thể hiện ý định rõ hơn.

### MySQL

```sql
CREATE TABLE students (
    student_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL
);
```

### SQL Server

```sql
CREATE TABLE students (
    student_id BIGINT IDENTITY(1, 1) PRIMARY KEY,
    full_name NVARCHAR(200) NOT NULL
);
```

### Oracle Database

```sql
CREATE TABLE students (
    student_id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR2(200) NOT NULL
);
```

Identity column có từ Oracle 12c trở lên; hệ thống cũ có thể dùng sequence và trigger.

### SQLite

```sql
CREATE TABLE students (
    student_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL
);
```

Trong SQLite, INTEGER PRIMARY KEY là alias của ROWID trong bảng rowid thông thường. Từ khóa AUTOINCREMENT có semantics riêng để ngăn tái sử dụng một số ROWID đã xóa và có chi phí bổ sung; không cần dùng chỉ để có giá trị tự tăng.

### Đừng tự tạo ID bằng MAX(id) + 1

Cách này có race condition khi hai transaction đồng thời đọc cùng giá trị MAX và cùng tạo ID. Hãy dùng cơ chế sinh khóa của DBMS, UUID hoặc một dịch vụ cấp ID được thiết kế cho đồng thời.

## 11. Lấy khóa vừa sinh sau INSERT

Cách lấy generated key khác nhau:

| DBMS | Cơ chế thường gặp |
| --- | --- |
| PostgreSQL | INSERT ... RETURNING. |
| SQL Server | OUTPUT INSERTED.column. |
| Oracle | RETURNING ... INTO hoặc sequence/identity qua API phù hợp. |
| MySQL | LAST_INSERT_ID() trong cùng connection hoặc API generated keys của driver. |
| SQLite | RETURNING ở phiên bản hỗ trợ; hoặc last_insert_rowid() trên cùng connection. |

PostgreSQL:

```sql
INSERT INTO students (full_name)
VALUES ('Nguyen An')
RETURNING student_id;
```

SQL Server:

```sql
INSERT INTO students (full_name)
OUTPUT INSERTED.student_id
VALUES (N'Nguyen An');
```

Oracle:

```sql
INSERT INTO students (full_name)
VALUES ('Nguyen An')
RETURNING student_id INTO :new_student_id;
```

MySQL:

```sql
INSERT INTO students (full_name)
VALUES ('Nguyen An');

SELECT LAST_INSERT_ID();
```

Giá trị LAST_INSERT_ID phụ thuộc connection; không lấy bằng một connection khác trong pool. Với JDBC hoặc driver tương ứng, API generated keys thường an toàn và rõ hơn việc ghép thêm truy vấn thủ công.

## 12. NULL và logic ba giá trị

SQL sử dụng logic ba giá trị: TRUE, FALSE và UNKNOWN. So sánh với NULL thường trả UNKNOWN, không phải TRUE hoặc FALSE.

Không viết:

```sql
SELECT *
FROM students
WHERE phone = NULL;
```

Dùng:

```sql
SELECT *
FROM students
WHERE phone IS NULL;
```

Quy tắc IS NULL phổ biến giữa các DBMS, nhưng các phép toán liên quan NULL khác vẫn có khác biệt về hàm, sort order và constraint.

### COALESCE và hàm thay thế NULL

COALESCE là biểu thức chuẩn được nhiều DBMS hỗ trợ:

```sql
SELECT COALESCE(display_name, full_name, 'Unknown')
FROM students;
```

Các hàm riêng thường gặp:

| DBMS | Hàm thường dùng |
| --- | --- |
| PostgreSQL | COALESCE, NULLIF. |
| MySQL | COALESCE, IFNULL. |
| SQL Server | COALESCE, ISNULL. |
| Oracle | COALESCE, NVL. |
| SQLite | COALESCE, IFNULL. |

COALESCE thường là lựa chọn portable. Tuy nhiên, ISNULL của SQL Server và NVL của Oracle có quy tắc kiểu trả về riêng; thay thế máy móc có thể đổi kiểu hoặc độ dài kết quả.

### UNIQUE và NULL

Số lượng NULL được phép trong unique constraint/index có thể khác nhau giữa DBMS và cách khai báo. Nếu nghiệp vụ yêu cầu chỉ có tối đa một hàng chưa gán giá trị, hoặc nhiều hàng NULL, hãy kiểm tra semantics của DBMS đích và thiết kế index/constraint tương ứng.

## 13. Sắp xếp NULL và collation

Khi ORDER BY một cột nullable, vị trí NULL mặc định có thể khác.

PostgreSQL hỗ trợ NULLS FIRST và NULLS LAST:

```sql
SELECT student_id, graduation_date
FROM students
ORDER BY graduation_date NULLS LAST;
```

Các DBMS khác có quy tắc mặc định khác và hỗ trợ cú pháp khác nhau. Nếu cần portable, có thể sắp xếp bằng biểu thức CASE:

```sql
SELECT student_id, graduation_date
FROM students
ORDER BY
    CASE WHEN graduation_date IS NULL THEN 1 ELSE 0 END,
    graduation_date;
```

Collation quyết định cách so sánh và sắp xếp chuỗi, gồm:

- Có phân biệt chữ hoa/chữ thường không?
- Có phân biệt dấu không?
- Quy tắc sắp xếp theo ngôn ngữ nào?
- Unicode normalization được xử lý ra sao?
- So sánh có phụ thuộc locale hoặc phiên bản collation không?

Một truy vấn tìm kiếm tên trên môi trường case-insensitive có thể trả kết quả khác môi trường case-sensitive. Unique constraint trên email hoặc username cũng có thể có kết quả khác nếu collation thay đổi.

Không giả định LOWER(column) hoặc collation mặc định cho kết quả giống nhau trên mọi DBMS. Hãy định nghĩa quy tắc chuẩn hóa và so sánh của dữ liệu nghiệp vụ.

## 14. Ngày giờ và timezone

Ngày giờ là một trong những nguồn lỗi nghiêm trọng khi chuyển DBMS.

### PostgreSQL

- DATE lưu ngày.
- TIMESTAMP WITHOUT TIME ZONE lưu ngày và giờ không kèm múi giờ.
- TIMESTAMP WITH TIME ZONE (timestamptz) biểu diễn thời điểm; PostgreSQL chuẩn hóa nội bộ và hiển thị theo timezone session. Nó không giữ nguyên tên múi giờ gốc mà người dùng nhập.

### MySQL

- DATETIME lưu giá trị ngày giờ không tự chuyển theo timezone session.
- TIMESTAMP có quy tắc chuyển đổi giữa timezone session và UTC khi lưu/đọc; miền giá trị và hành vi phụ thuộc phiên bản.
- Cần cấu hình timezone server/session và kiểm tra dữ liệu hiện có khi di chuyển.

### SQL Server

- DATETIME2 lưu ngày giờ với precision cao hơn kiểu DATETIME cũ, nhưng không chứa offset.
- DATETIMEOFFSET lưu ngày giờ cùng offset.
- Không tự suy ra timezone vùng như Asia/Ho_Chi_Minh từ một offset cố định.

### Oracle

- DATE lưu ngày và thời gian tới giây.
- TIMESTAMP lưu ngày giờ với fractional seconds.
- Có TIMESTAMP WITH TIME ZONE và TIMESTAMP WITH LOCAL TIME ZONE với semantics riêng.

### SQLite

SQLite không có kiểu date/time riêng ở storage layer. Ứng dụng thường lưu thời gian dưới dạng ISO-8601 TEXT, Julian day REAL hoặc Unix time INTEGER. Cần thống nhất định dạng và timezone.

### Quy tắc thiết kế

- Dùng DATE cho ngày lịch, ví dụ ngày sinh hoặc ngày khai giảng.
- Dùng timestamp có quy ước rõ cho thời điểm sự kiện.
- Thống nhất lưu thời điểm theo UTC khi phù hợp.
- Lưu timezone vùng riêng nếu nghiệp vụ cần lịch địa phương.
- Không coi offset như tên timezone.
- Kiểm thử chuyển đổi qua thời điểm đổi giờ mùa hè nếu có người dùng ở nhiều vùng.
- Không phụ thuộc timezone mặc định của máy ứng dụng hoặc database.

Ví dụ PostgreSQL:

```sql
SELECT CURRENT_TIMESTAMP;
```

Ví dụ SQL Server:

```sql
SELECT SYSDATETIMEOFFSET();
```

Hai hàm trả kiểu và semantics khác nhau. Tầng ứng dụng nên chuyển về một mô hình thời gian nhất quán.

## 15. Chuỗi, phép nối và hàm built-in

Tên hàm và toán tử có thể khác:

| Nhu cầu | PostgreSQL | MySQL | SQL Server | Oracle |
| --- | --- | --- | --- | --- |
| Nối chuỗi | || hoặc concat | CONCAT; || phụ thuộc SQL mode | + hoặc CONCAT | || hoặc CONCAT |
| Thay NULL | COALESCE | COALESCE/IFNULL | COALESCE/ISNULL | COALESCE/NVL |
| Lấy ngày hiện tại | CURRENT_DATE | CURRENT_DATE | CAST(GETDATE() AS date) | TRUNC(SYSDATE) hoặc CURRENT_DATE |
| Cắt chuỗi | SUBSTRING | SUBSTRING | SUBSTRING | SUBSTR |
| Độ dài chuỗi | LENGTH/CHAR_LENGTH | LENGTH/CHAR_LENGTH | LEN/DATALENGTH | LENGTH |

Không nên thay hàm chỉ theo tên. Ví dụ LENGTH có thể đếm byte ở một DBMS hoặc với một kiểu dữ liệu, trong khi CHAR_LENGTH đếm ký tự. SQL Server LEN bỏ qua khoảng trắng cuối chuỗi; DATALENGTH đo byte. Oracle và PostgreSQL có các hàm khác nhau về semantics.

Nếu cần logic portable, tạo hàm trong tầng ứng dụng hoặc dùng subset SQL đã kiểm tra trên từng DBMS. Không giả định phép nối chuỗi có cùng toán tử.

## 16. Upsert: INSERT nếu chưa có, UPDATE nếu đã tồn tại

Upsert là thao tác thường gặp nhưng cú pháp khác nhau.

### PostgreSQL

```sql
INSERT INTO course_settings (course_id, visibility)
VALUES (10, 'public')
ON CONFLICT (course_id)
DO UPDATE SET visibility = EXCLUDED.visibility;
```

### MySQL

```sql
INSERT INTO course_settings (course_id, visibility)
VALUES (10, 'public')
ON DUPLICATE KEY UPDATE
    visibility = VALUES(visibility);
```

Cú pháp tham chiếu giá trị mới trong MySQL đã thay đổi theo phiên bản; một số dạng VALUES(column) bị đánh dấu deprecated ở các phiên bản mới. Cần dùng cách được tài liệu đúng phiên bản khuyến nghị.

### SQLite

SQLite hỗ trợ cú pháp ON CONFLICT ... DO UPDATE trong các phiên bản có hỗ trợ UPSERT (từ 3.24.0):

```sql
INSERT INTO course_settings (course_id, visibility)
VALUES (10, 'public')
ON CONFLICT(course_id)
DO UPDATE SET visibility = excluded.visibility;
```

### SQL Server

Có thể dùng UPDATE rồi INSERT trong transaction với khóa và xử lý race condition phù hợp; MERGE có cú pháp riêng và cần đánh giá kỹ các giới hạn/bug theo phiên bản và trường hợp sử dụng. Không coi MERGE là một cú pháp portable.

### Oracle

Oracle hỗ trợ MERGE với cú pháp riêng.

### Lưu ý

- Xác định conflict dựa trên UNIQUE hoặc PRIMARY KEY nào.
- Bảo đảm hai transaction đồng thời không tạo bản ghi trùng.
- Xem trigger, default và side effect khi nhánh INSERT/UPDATE chạy.
- Kiểm tra số hàng bị ảnh hưởng và cách lấy ID.
- Định nghĩa rõ cột nào được cập nhật khi conflict.

Nếu cần portability cao, có thể viết logic repository theo từng dialect và giữ constraint UNIQUE ở database làm hàng rào cuối cùng.

## 17. Phân trang và LIMIT/OFFSET

PostgreSQL, MySQL và SQLite thường hỗ trợ LIMIT/OFFSET:

```sql
SELECT student_id, full_name
FROM students
ORDER BY student_id
LIMIT 20 OFFSET 40;
```

SQL Server thường dùng OFFSET/FETCH với ORDER BY:

```sql
SELECT student_id, full_name
FROM students
ORDER BY student_id
OFFSET 40 ROWS FETCH NEXT 20 ROWS ONLY;
```

Oracle Database hiện đại hỗ trợ OFFSET/FETCH; các phiên bản cũ thường dùng ROWNUM hoặc truy vấn lồng.

Không phân trang mà thiếu ORDER BY ổn định. Nếu nhiều hàng có cùng giá trị sắp xếp, các trang có thể trùng hoặc bỏ sót hàng.

Với tập dữ liệu lớn, OFFSET lớn có thể tốn chi phí vì DBMS phải đi qua nhiều hàng trước khi trả trang cần thiết. Keyset pagination có thể hiệu quả hơn:

```sql
SELECT student_id, full_name
FROM students
WHERE student_id > 1000
ORDER BY student_id
FETCH FIRST 20 ROWS ONLY;
```

FETCH FIRST không có mặt giống nhau ở mọi DBMS/phiên bản; ý tưởng keyset là dùng khóa sắp xếp ổn định làm cursor, còn cú pháp giới hạn hàng cần được điều chỉnh theo dialect.

## 18. INSERT/UPDATE/DELETE và trả dữ liệu thay đổi

PostgreSQL có RETURNING:

```sql
UPDATE enrollments
SET status = 'completed'
WHERE enrollment_id = 501
RETURNING enrollment_id, status;
```

SQL Server có OUTPUT:

```sql
UPDATE enrollments
SET status = 'completed'
OUTPUT INSERTED.enrollment_id, INSERTED.status
WHERE enrollment_id = 501;
```

Oracle có RETURNING ... INTO cho một số dạng DML; cách lấy dữ liệu qua driver khác với result set thông thường. MySQL thường dùng API generated keys cho ID mới và truy vấn tiếp khi cần dữ liệu; không giả định có cú pháp RETURNING giống PostgreSQL. SQLite có RETURNING từ phiên bản 3.35.0.

Khi xây tầng repository, nên tạo phương thức theo ý nghĩa nghiệp vụ, ví dụ updateEnrollmentStatusAndReturn, rồi triển khai theo khả năng DBMS. Tránh để logic ứng dụng phụ thuộc trực tiếp vào cú pháp RETURNING của một engine nếu cần chạy nhiều engine.

## 19. Parameter marker và prepared statement

Các driver không dùng cùng placeholder.

| API/driver | Placeholder thường gặp |
| --- | --- |
| JDBC | ? |
| ODBC | ? |
| PostgreSQL libpq protocol | $1, $2, ... ở giao thức; API thư viện có thể dùng dạng khác. |
| psycopg | %s hoặc %(name)s theo API. |
| MySQL Connector/Python | %s trong cursor API phổ biến. |
| SQL Server SqlClient | @parameterName. |
| Oracle driver | :parameterName. |
| SQLite API | ?, ?1, :name hoặc dạng được API hỗ trợ. |

Ví dụ JDBC:

```java
PreparedStatement ps = connection.prepareStatement(
    "SELECT student_id FROM students WHERE email = ?"
);
ps.setString(1, email);
```

Ví dụ SQL Server:

```sql
SELECT student_id
FROM students
WHERE email = @email;
```

Không nối chuỗi dữ liệu người dùng vào SQL. Parameter binding vừa tránh SQL injection vừa giúp driver gửi giá trị theo kiểu dữ liệu.

Placeholder chỉ dành cho giá trị. Không thể bind tên bảng, tên cột hoặc từ khóa bằng tham số thông thường. Identifier động phải được ánh xạ qua allowlist và quote theo dialect.

## 20. DDL và transaction: không phải DBMS nào cũng rollback giống nhau

Một giả định nguy hiểm là mọi lệnh CREATE, ALTER và DROP đều có thể rollback như DML.

### PostgreSQL

Nhiều thao tác DDL có thể tham gia transaction, nhưng có ngoại lệ. Ví dụ CREATE INDEX CONCURRENTLY không chạy trong transaction block thông thường.

```sql
BEGIN;
CREATE TABLE migration_example (
    id BIGINT PRIMARY KEY
);
ROLLBACK;
```

Trong PostgreSQL, bảng vừa tạo có thể được rollback cùng transaction này.

### MySQL

Nhiều lệnh DDL gây implicit commit. Không thể giả định ROLLBACK sẽ hoàn tác CREATE TABLE hoặc ALTER TABLE như DML. Hành vi còn phụ thuộc loại lệnh, phiên bản và storage engine.

### Oracle Database

Nhiều câu lệnh DDL có implicit commit trước và sau khi thực thi. Vì vậy, không đặt DDL trong một transaction dài rồi kỳ vọng rollback toàn bộ nếu câu lệnh sau thất bại.

### SQL Server

Nhiều thao tác DDL có thể chạy trong transaction, nhưng vẫn có ngoại lệ và tác động khóa/schema lock. Cần kiểm tra loại lệnh, tính năng và phiên bản.

### SQLite

Nhiều thao tác schema có thể tham gia transaction, nhưng một số lệnh hoặc thao tác như VACUUM có giới hạn transaction riêng. Kiểm tra tài liệu phiên bản.

**Migration runner phải biết DBMS và transaction behavior của từng lệnh.** Không tự động bọc mọi migration trong transaction nếu dialect có lệnh không hỗ trợ điều đó.

## 21. Transaction isolation: cùng tên không có nghĩa cùng hành vi

Các mức READ COMMITTED, REPEATABLE READ và SERIALIZABLE có tên từ SQL standard, nhưng implementation khác nhau.

| DBMS | Đặc điểm thường gặp |
| --- | --- |
| PostgreSQL | READ COMMITTED tạo snapshot theo từng statement; REPEATABLE READ giữ snapshot transaction; SERIALIZABLE dùng cơ chế phát hiện anomaly và có thể trả lỗi serialization. |
| MySQL InnoDB | REPEATABLE READ thường là mặc định; consistent read dùng snapshot, locking read có thể dùng next-key/gap lock. |
| SQL Server | READ COMMITTED là mặc định phổ biến; có thể bật READ_COMMITTED_SNAPSHOT hoặc dùng SNAPSHOT với cấu hình phù hợp. |
| Oracle | READ COMMITTED theo statement-level read consistency; SERIALIZABLE có semantics riêng và có thể gặp lỗi serialization. |
| SQLite | Có cơ chế transaction và locking riêng; ghi được tuần tự hóa, WAL cho phép reader và writer hoạt động đồng thời trong giới hạn. |

Không chọn isolation level chỉ dựa trên tên. Hãy xác định anomaly nghiệp vụ cần ngăn:

- Dirty read.
- Non-repeatable read.
- Phantom.
- Lost update.
- Write skew.
- Read skew.
- Duplicate processing.

Sau đó kiểm thử trên engine thực tế với nhiều transaction đồng thời. Có thể cần SELECT FOR UPDATE, optimistic concurrency bằng version column, unique constraint hoặc retry khi serialization failure.

## 22. Khóa hàng và cú pháp locking

PostgreSQL và Oracle hỗ trợ SELECT ... FOR UPDATE theo các quy tắc riêng. MySQL InnoDB cũng hỗ trợ locking read. SQL Server thường dùng table hints như UPDLOCK hoặc locking behavior qua isolation level. SQLite có cơ chế transaction lock khác và không cung cấp cùng mô hình row-level lock như PostgreSQL.

Ví dụ PostgreSQL:

```sql
BEGIN;

SELECT remaining_seats
FROM class_offerings
WHERE offering_id = 100
FOR UPDATE;

UPDATE class_offerings
SET remaining_seats = remaining_seats - 1
WHERE offering_id = 100
  AND remaining_seats > 0;

COMMIT;
```

Cùng ý tưởng nghiệp vụ trên SQL Server có thể cần locking hint hoặc thiết kế UPDATE có điều kiện. Không sao chép nguyên câu lệnh locking giữa các DBMS.

Một cách portable hơn ở mức logic là dùng UPDATE có điều kiện và kiểm tra số hàng bị ảnh hưởng:

```sql
UPDATE class_offerings
SET remaining_seats = remaining_seats - 1
WHERE offering_id = 100
  AND remaining_seats > 0;
```

Nếu số hàng cập nhật bằng 0, không còn chỗ hoặc hàng không tồn tại. Cần kiểm thử isolation và race behavior của DBMS đích; constraint và transaction vẫn quan trọng.

## 23. Foreign key và constraint enforcement

Không phải DBMS nào cũng bật hoặc thực thi mọi constraint giống nhau theo mặc định.

Ví dụ SQLite yêu cầu kiểm tra cấu hình foreign key enforcement của connection; trong nhiều cấu hình, cần bật:

```sql
PRAGMA foreign_keys = ON;
```

Nếu ứng dụng chỉ kiểm thử trên SQLite nhưng production dùng PostgreSQL, có thể bỏ sót lỗi vì môi trường test không thực thi FK như kỳ vọng.

MySQL yêu cầu storage engine hỗ trợ foreign key, thường là InnoDB. Hành vi CHECK constraint thay đổi theo phiên bản; MySQL trước 8.0.16 không thực thi CHECK như các bản mới.

PostgreSQL và Oracle có hỗ trợ constraint deferrable trong các trường hợp phù hợp; MySQL và SQL Server có giới hạn khác. SQLite hỗ trợ deferred foreign key trong transaction theo cú pháp riêng.

Cần kiểm tra:

- Constraint có thực sự được enforce không?
- Có được trì hoãn tới cuối transaction không?
- ON DELETE/ON UPDATE hỗ trợ hành vi nào?
- UNIQUE xử lý NULL ra sao?
- CHECK có bị bỏ qua ở phiên bản cũ không?
- FK cần index ở phía tham chiếu hay DBMS tự tạo?

Không dựa vào tên constraint hoặc câu lệnh thành công để kết luận semantics giống nhau.

## 24. Index và tính năng index riêng của DBMS

Index cơ bản B-tree có mặt ở nhiều DBMS, nhưng tính năng nâng cao khác nhau.

| Tính năng | Khác biệt cần chú ý |
| --- | --- |
| Partial index | PostgreSQL và SQLite hỗ trợ; SQL Server có filtered index; MySQL thường cần giải pháp khác như generated column/functional index tùy phiên bản. |
| Expression/function index | Cú pháp và giới hạn khác nhau. |
| Included columns | SQL Server và PostgreSQL có cú pháp/capability riêng; không portable hoàn toàn. |
| Online/concurrent build | PostgreSQL có CONCURRENTLY; SQL Server và Oracle có tùy chọn online theo edition/version; MySQL có online DDL theo thao tác. |
| Index type | GIN, GiST, BRIN, SP-GiST là đặc thù PostgreSQL; các DBMS khác có loại index riêng. |
| Collation/index | Quy tắc so sánh ảnh hưởng khả năng dùng index và tính duy nhất. |

Không tạo index theo một cú pháp rồi kỳ vọng optimizer của mọi DBMS dùng giống nhau. Hãy xem execution plan, thống kê và workload của từng engine.

## 25. Stored procedure, function và trigger

Các DBMS có ngôn ngữ thủ tục và mô hình function khác nhau:

- PostgreSQL dùng PL/pgSQL và hỗ trợ nhiều ngôn ngữ khác.
- SQL Server dùng T-SQL.
- Oracle dùng PL/SQL.
- MySQL có stored procedure/function với cú pháp riêng.
- SQLite không có stored procedure server-side tích hợp theo mô hình tương đương các DBMS trên.

Khác biệt gồm:

- Cú pháp khai báo biến và điều kiện.
- Exception handling.
- Transaction control bên trong routine.
- Return value và result set.
- Trigger timing và row/statement level.
- Quyền thực thi và security definer/invoker.
- Cách debug, version và deploy routine.

Nếu logic nghiệp vụ cần chạy trên nhiều DBMS, cân nhắc đặt phần lớn logic ở tầng ứng dụng hoặc tạo adapter/routine riêng cho từng dialect. Không giả định một stored procedure có thể chuyển nguyên văn giữa PostgreSQL và SQL Server.

## 26. Error code và xử lý lỗi

Mỗi DBMS có cách biểu diễn lỗi riêng:

- PostgreSQL cung cấp SQLSTATE và thông tin chi tiết.
- MySQL có error number và SQLSTATE.
- SQL Server có error number, severity và state.
- Oracle thường có mã ORA-xxxxx.
- SQLite có result code và extended result code.

Có thể có cùng SQLSTATE nhưng phần thông tin cụ thể hoặc cách driver ánh xạ exception khác nhau.

Ứng dụng nên phân loại lỗi theo ý nghĩa:

- Lỗi dữ liệu/constraint: không retry mù.
- Lỗi xác thực/quyền: cần sửa cấu hình hoặc quyền.
- Lỗi cú pháp/schema: cần sửa code hoặc migration.
- Lỗi deadlock/serialization: có thể retry toàn transaction theo chính sách.
- Lỗi mạng không rõ trạng thái commit: phải kiểm tra idempotency trước khi retry.
- Lỗi quá tải/timeout: retry có backoff và giới hạn.

Không bắt mọi exception rồi trả thông báo database unavailable. Log cần giữ mã lỗi, operation, correlation ID và thông tin không nhạy cảm để điều tra.

## 27. Khác biệt về default, sequence và giá trị ngày giờ

Giá trị mặc định có thể được tính ở database hoặc ở ứng dụng. Một default như CURRENT_TIMESTAMP có semantics phụ thuộc DBMS và kiểu cột.

Ví dụ PostgreSQL:

```sql
created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
```

SQL Server:

```sql
created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
```

Oracle:

```sql
created_at TIMESTAMP WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL
```

MySQL:

```sql
created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
```

SQLite:

```sql
created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
```

Các ví dụ không tương đương hoàn toàn về kiểu dữ liệu, timezone và độ chính xác. Nếu ứng dụng cần cùng một mô hình thời gian, hãy chuẩn hóa ở tầng ứng dụng và xác minh cách driver đọc/ghi.

## 28. Migration portability và công cụ ORM

ORM hoặc migration framework có thể giảm lượng SQL dialect viết tay:

- Hibernate/JPA.
- Entity Framework Core.
- SQLAlchemy/Alembic.
- Django ORM.
- Prisma.
- Flyway hoặc Liquibase.

Nhưng abstraction không xóa hết khác biệt:

- Một kiểu dữ liệu có thể được map sang kiểu khác.
- Index expression hoặc partial index có thể chỉ hỗ trợ một số provider.
- Migration sinh tự động có thể không tối ưu lock hoặc online DDL.
- Raw SQL trong migration vẫn phụ thuộc dialect.
- Constraint, isolation và transaction vẫn có semantics riêng.
- Một số tính năng DBMS không có abstraction tương đương.

Luôn đọc migration SQL được sinh ra, thử trên đúng DBMS và không coi ORM hỗ trợ provider là bằng chứng mọi behavior tương đương.

## 29. Cách tổ chức mã để cô lập dialect

Một ứng dụng cần hỗ trợ nhiều DBMS nên tránh rải câu SQL riêng của từng engine khắp codebase.

Có thể tổ chức:

- **Domain/service layer:** chứa quy tắc nghiệp vụ, không phụ thuộc cú pháp SQL cụ thể.
- **Repository/interface:** định nghĩa thao tác dữ liệu theo ý nghĩa.
- **Dialect adapter:** triển khai query đặc thù cho PostgreSQL, MySQL hoặc SQL Server.
- **Migration per DBMS:** giữ script và quy trình migration theo engine.
- **Integration test:** xác minh hành vi thực tế trên từng DBMS.

Ví dụ interface khái niệm:

```text
StudentRepository
  findById(studentId)
  create(student)
  updateEmail(studentId, email)
  createOrUpdatePreference(studentId, preference)
```

Repository PostgreSQL có thể dùng ON CONFLICT; repository SQL Server có thể dùng transaction và câu lệnh phù hợp của T-SQL. Service layer vẫn gọi cùng một phương thức nghiệp vụ.

### Tránh abstraction giả

Không nên tạo một lớp universal SQL cố ép mọi engine về cùng cú pháp nhưng che mất khác biệt quan trọng. Abstraction tốt thể hiện hợp đồng chung; dialect adapter chịu trách nhiệm các khác biệt thực sự.

## 30. Chiến lược chọn subset SQL portable

Nếu hệ thống cần hỗ trợ nhiều DBMS, hãy định nghĩa một tập tính năng được phép dùng:

- Dùng kiểu dữ liệu có mapping rõ.
- Dùng tên bảng/cột đơn giản và thống nhất.
- Ưu tiên JOIN, WHERE, GROUP BY, ORDER BY và constraint phổ biến.
- Dùng parameter binding qua driver.
- Tránh phụ thuộc implicit cast.
- Không dựa vào thứ tự hàng nếu thiếu ORDER BY.
- Không dựa vào NULL sort order mặc định.
- Hạn chế raw function đặc thù.
- Đưa upsert, pagination và generated-key retrieval vào adapter.
- Viết migration theo dialect khi DDL khác nhau.
- Không dùng một engine nhẹ trong test nếu production semantics quan trọng chưa được kiểm chứng.

Subset portable giúp giảm khác biệt, nhưng vẫn cần integration test vì cùng SQL có thể khác behavior.

## 31. Kiểm thử trên DBMS đích

Kiểm thử chỉ bằng SQLite trong khi production dùng PostgreSQL hoặc SQL Server có thể bỏ sót:

- Khác biệt kiểu dữ liệu.
- Constraint không được enforce như production.
- Isolation và locking khác.
- Collation khác.
- DDL transaction khác.
- Function và operator khác.
- Index và query planner khác.
- Generated key và sequence khác.

Một ma trận test hữu ích:

| Nhóm kiểm thử | Nội dung |
| --- | --- |
| Schema | Tạo bảng, FK, UNIQUE, CHECK, index và migration. |
| CRUD | Insert, select, update, delete và dữ liệu NULL. |
| Kiểu dữ liệu | Unicode, decimal, boolean, UUID, JSON, ngày giờ. |
| Đồng thời | Hai transaction cùng cập nhật hoặc tạo cùng khóa nghiệp vụ. |
| Transaction | Commit, rollback, lỗi giữa chừng và DDL. |
| Driver | Parameter binding, generated keys, cursor và exception mapping. |
| Performance | Query plan, index, pagination và tải đại diện. |
| Security | Role, quyền schema/table, TLS và secret. |
| Restore | Backup/restore nếu ứng dụng phụ thuộc vào hành vi vận hành của DBMS. |

Nên chạy integration test trên đúng phiên bản DBMS và cấu hình gần production, tốt nhất trong container hoặc dịch vụ kiểm thử được quản lý.

## 32. Ví dụ chuyển đổi một truy vấn giữa các DBMS

Giả sử ứng dụng cần liệt kê học viên theo tên, bỏ qua hàng chưa có email, và lấy 20 kết quả đầu.

Phần logic nghiệp vụ:

- Chỉ lấy học viên có email.
- Sắp xếp theo tên rồi theo ID để ổn định.
- Phân trang theo offset/limit.
- Dùng bind parameter nếu có điều kiện tìm kiếm.

PostgreSQL:

```sql
SELECT student_id, full_name, email
FROM students
WHERE email IS NOT NULL
ORDER BY full_name, student_id
LIMIT $1 OFFSET $2;
```

MySQL:

```sql
SELECT student_id, full_name, email
FROM students
WHERE email IS NOT NULL
ORDER BY full_name, student_id
LIMIT ? OFFSET ?;
```

SQL Server:

```sql
SELECT student_id, full_name, email
FROM students
WHERE email IS NOT NULL
ORDER BY full_name, student_id
OFFSET @offset ROWS FETCH NEXT @page_size ROWS ONLY;
```

Oracle hiện đại:

```sql
SELECT student_id, full_name, email
FROM students
WHERE email IS NOT NULL
ORDER BY full_name, student_id
OFFSET :offset ROWS FETCH NEXT :page_size ROWS ONLY;
```

SQLite:

```sql
SELECT student_id, full_name, email
FROM students
WHERE email IS NOT NULL
ORDER BY full_name, student_id
LIMIT ? OFFSET ?;
```

Điểm chung là logic lọc và thứ tự; placeholder và phân trang khác nhau. Tên bảng/cột, kiểu dữ liệu và collation vẫn cần được kiểm thử trên từng engine.

## 33. Checklist khi chuyển DBMS hoặc thêm DBMS mới

Trước khi tuyên bố một ứng dụng portable, kiểm tra:

- [ ] Đã xác định DBMS, phiên bản và edition mục tiêu.
- [ ] Đã kiểm tra tên database/schema và quy tắc chữ hoa/chữ thường.
- [ ] Không phụ thuộc identifier dành riêng hoặc quote đặc thù.
- [ ] Đã map kiểu số, chuỗi, boolean, UUID, JSON và binary.
- [ ] Đã xác định semantics NULL, UNIQUE và CHECK.
- [ ] Đã thống nhất timezone, timestamp và collation.
- [ ] Đã xử lý identity, sequence và generated key.
- [ ] Đã kiểm tra upsert, pagination và RETURNING/OUTPUT.
- [ ] Parameter binding dùng đúng driver.
- [ ] Đã kiểm tra DDL implicit commit và transaction support.
- [ ] Đã kiểm thử isolation, locking và retry.
- [ ] Index và migration dùng cú pháp đúng dialect.
- [ ] Foreign key và constraint thực sự được enforce.
- [ ] ORM/migration output đã được review.
- [ ] Có integration test trên DBMS thật và phiên bản đích.
- [ ] Query plan và workload đại diện đã được đo.
- [ ] Backup/restore và vận hành được đánh giá riêng theo engine.

## 34. Các lỗi thường gặp

| Giả định sai | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| SQL chuẩn có nghĩa cú pháp giống nhau | Query lỗi khi đổi DBMS. | Xác định dialect và adapter. |
| Tên bảng không phân biệt hoa/thường ở mọi nơi | Chạy ở Windows nhưng lỗi trên Linux hoặc engine khác. | Dùng naming convention đơn giản. |
| Dấu quote identifier dùng chung | Tên bảng không được phân tích đúng. | Quote theo dialect hoặc tránh tên cần quote. |
| INT có cùng miền giá trị | Tràn số hoặc mất dữ liệu. | Kiểm tra range và chọn kiểu tương thích. |
| BOOLEAN tồn tại giống nhau | Mapping hoặc constraint sai. | Map kiểu theo engine và kiểm tra giá trị. |
| TIMESTAMP luôn chứa timezone | Thời điểm bị lệch khi chuyển dữ liệu. | Định nghĩa semantics UTC/zone rõ ràng. |
| NULL sort giống nhau | Thứ tự trang kết quả thay đổi. | Dùng CASE hoặc cú pháp explicit phù hợp. |
| CONCAT/||/+ giống nhau | Chuỗi kết quả khác hoặc lỗi cú pháp. | Dùng adapter hoặc biểu thức đã kiểm thử. |
| Mọi DBMS có cùng upsert | Duplicate hoặc mất cập nhật. | Dùng cú pháp riêng và unique constraint. |
| LIMIT/OFFSET có mặt mọi nơi | Query không chạy. | Adapter phân trang. |
| Generated ID lấy giống nhau | Lấy nhầm ID hoặc connection khác. | Dùng API generated keys hoặc cú pháp riêng. |
| DDL luôn rollback được | Migration để lại trạng thái nửa chừng. | Kiểm tra implicit commit và transaction DDL. |
| READ COMMITTED có cùng semantics | Race condition hoặc dữ liệu không nhất quán. | Test concurrency trên engine đích. |
| Foreign key luôn được bật | Dữ liệu mồ côi trong test. | Bật và xác minh constraint enforcement. |
| ORM che hết khác biệt | Lỗi runtime và hiệu năng. | Review SQL sinh ra và integration test. |
| SQLite test chứng minh PostgreSQL/MySQL đúng | Bỏ sót lock, type và dialect. | Test trên DBMS production. |
| Retry mọi lỗi SQL | Lặp giao dịch hoặc che lỗi dữ liệu. | Phân loại SQLSTATE/vendor error và idempotency. |

## 35. Quy trình đánh giá tính portable

Khi chuẩn bị hỗ trợ thêm một DBMS:

1. **Lập danh sách phụ thuộc:** tìm raw SQL, migration, stored procedure, function, trigger và kiểu dữ liệu đặc thù.
2. **Chốt semantics nghiệp vụ:** NULL, timezone, collation, khóa, tiền tệ, trạng thái và quy tắc đồng thời.
3. **Lập mapping kiểu dữ liệu:** xác định kiểu tương ứng và giới hạn ở từng engine.
4. **Chọn naming convention:** thống nhất chữ thường, separator và tránh từ khóa.
5. **Xây adapter:** cô lập upsert, pagination, generated keys, JSON và locking.
6. **Viết migration riêng:** kiểm soát DDL, transaction, index và constraint.
7. **Kiểm thử tích hợp:** chạy CRUD, dữ liệu biên, concurrency và rollback trên từng DBMS.
8. **Đo hiệu năng:** so sánh execution plan, index, latency và throughput.
9. **Kiểm thử vận hành:** backup, restore, replication và failover theo engine.
10. **Theo dõi sau chuyển đổi:** lỗi SQL, conversion, deadlock, query latency và sai lệch dữ liệu.

## 36. Bài tập tự kiểm tra

### Bài 1 — SQL chuẩn và dialect

Vì sao một câu SQL chạy trên PostgreSQL chưa chắc chạy trên SQL Server?

**Gợi ý:** Hai DBMS có dialect, hàm, kiểu dữ liệu và cú pháp phân trang/upsert khác nhau.

### Bài 2 — Identifier

Một bảng tạo bằng tên có quote StudentProfile trên PostgreSQL. Vì sao truy vấn studentprofile có thể không tìm thấy bảng?

**Gợi ý:** Identifier có quote giữ nguyên chữ hoa/chữ thường; tên không quote được chuẩn hóa về chữ thường.

### Bài 3 — Namespace

Trong MySQL, app.students thường được hiểu thế nào và khác gì với PostgreSQL?

**Gợi ý:** MySQL thường dùng database/schema như từ đồng nghĩa; PostgreSQL app thường là schema trong database hiện tại.

### Bài 4 — Boolean

Vì sao không nên giả định BOOL của MySQL giống BOOLEAN của PostgreSQL?

**Gợi ý:** BOOL/BOOLEAN của MySQL là alias số TINYINT(1); cần kiểm tra miền giá trị và constraint.

### Bài 5 — Ngày giờ

Một ứng dụng lưu thời điểm đăng ký bằng DATETIME của MySQL rồi chuyển sang PostgreSQL timestamptz. Cần xác minh điều gì?

**Gợi ý:** DATETIME không tự mang timezone; cần biết timezone của dữ liệu gốc trước khi chuyển thành một thời điểm UTC.

### Bài 6 — Generated key

Vì sao LAST_INSERT_ID() của MySQL phải được gọi trên cùng connection đã INSERT?

**Gợi ý:** Giá trị gắn với connection/session; gọi qua connection khác trong pool có thể lấy sai giá trị.

### Bài 7 — Upsert

PostgreSQL dùng ON CONFLICT. Có thể sao chép nguyên cú pháp đó sang MySQL không?

**Gợi ý:** Không. MySQL dùng ON DUPLICATE KEY UPDATE với quy tắc riêng.

### Bài 8 — Pagination

Vì sao SQL Server thường không chấp nhận LIMIT 20 OFFSET 40 như PostgreSQL?

**Gợi ý:** SQL Server dùng cú pháp OFFSET/FETCH gắn với ORDER BY hoặc phương án khác theo phiên bản.

### Bài 9 — DDL transaction

Một migration tạo bảng rồi lỗi ở câu lệnh tiếp theo. Vì sao trạng thái database có thể khác nhau giữa PostgreSQL và Oracle?

**Gợi ý:** PostgreSQL cho phép rollback nhiều DDL trong transaction; Oracle có implicit commit cho nhiều DDL.

### Bài 10 — Isolation

Hai hệ quản trị đều cấu hình READ COMMITTED. Có thể kết luận mọi truy vấn đồng thời sẽ có cùng kết quả không?

**Gợi ý:** Không. Snapshot, locking và anomaly được ngăn chặn phụ thuộc implementation của engine.

### Bài 11 — Foreign key

Một test dùng SQLite không phát hiện hàng mồ côi, nhưng production PostgreSQL từ chối. Có thể nguyên nhân là gì?

**Gợi ý:** Foreign key enforcement trên SQLite có thể chưa được bật cho connection kiểm thử.

### Bài 12 — JSON

Vì sao JSONB của PostgreSQL không thể thay nguyên dạng cho cột JSON của MySQL?

**Gợi ý:** Cách lưu, operator, index, function và semantics truy vấn khác nhau.

### Bài 13 — ORM

ORM hỗ trợ PostgreSQL và MySQL có bảo đảm cùng một transaction behavior không?

**Gợi ý:** Không. ORM cung cấp abstraction nhưng isolation, DDL, locking và constraint vẫn phụ thuộc DBMS.

### Bài 14 — Chiến lược portable

Ứng dụng cần chạy PostgreSQL và SQL Server. Nên đặt khác biệt upsert và pagination ở đâu?

**Gợi ý:** Cô lập trong repository/dialect adapter; service layer dùng interface theo ý nghĩa nghiệp vụ.

---

**Ghi nhớ:** Tính portable không đến từ việc chỉ viết SQL theo một chuẩn hoặc dùng ORM. Mỗi DBMS có thể khác về identifier, kiểu dữ liệu, NULL, ngày giờ, hàm, upsert, phân trang, transaction, isolation, constraint và index. Hãy xác định ngữ nghĩa nghiệp vụ trước, chọn subset SQL phù hợp, cô lập cú pháp riêng trong adapter/migration và chạy integration test trên đúng DBMS cùng phiên bản mục tiêu. Khi chuyển hệ quản trị, phải xác minh cả kết quả dữ liệu và hành vi vận hành, không chỉ sửa câu lệnh cho hết lỗi cú pháp.
