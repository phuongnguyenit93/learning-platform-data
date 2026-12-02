# SQL injection là gì?

> **Chương:** SQL injection  
> **Bài học:** SQL injection là gì  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Nội dung module bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng các kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau khi hoàn thành bài này, người học có thể:

1. Giải thích **SQL injection (SQLi)** bằng khái niệm ranh giới giữa dữ liệu đầu vào và cú pháp truy vấn.
2. Nhận diện nguồn dữ liệu không tin cậy, đường đi đến câu SQL và *sink* dễ bị tấn công.
3. Phân biệt các dạng SQLi thông dụng và biết giới hạn của từng cách phân loại.
4. Minh họa sự khác biệt giữa **ghép chuỗi SQL** và **truy vấn tham số hóa** trên một tình huống đơn giản.
5. Áp dụng các biện pháp phòng vệ chính: bind parameter, allowlist cho cấu trúc động, phân quyền DB tối thiểu, validation và kiểm thử hồi quy.
6. Phân biệt SQLi với lỗi validation, lỗi phân quyền đối tượng, NoSQL injection và các ngữ cảnh diễn giải khác.

## 1. Định nghĩa SQL injection

**SQL injection** là lỗ hổng xảy ra khi một ứng dụng đưa dữ liệu không đáng tin cậy vào câu lệnh SQL theo cách khiến cơ sở dữ liệu **diễn giải một phần dữ liệu thành cú pháp hoặc logic truy vấn** thay vì coi toàn bộ nó là một giá trị.

Ví dụ ứng dụng muốn tìm khách hàng theo email:

```sql
SELECT id, email
FROM customers
WHERE email = 'alice@example.test';
```

Trong chức năng này, cấu trúc `SELECT ... FROM ... WHERE email = ...` do ứng dụng quyết định; email người dùng nhập chỉ nên là **giá trị cần so sánh**.

Một cách tạo câu SQL có nguy cơ là nối trực tiếp text người dùng vào SQL:

```python
sql = "SELECT id, email FROM customers WHERE email = '" + email + "'"
```

Nếu `email` chứa dấu nháy hoặc cấu trúc mang ý nghĩa SQL, câu truy vấn sau khi nối có thể mang logic khác thiết kế ban đầu. Khi đó, ứng dụng đã để **ranh giới dữ liệu → mã truy vấn** bị phá vỡ.

Điểm mấu chốt: **một chuỗi có ký tự đặc biệt tự nó không phải SQL injection**. SQLi đòi hỏi đường đi đưa dữ liệu ấy vào nơi SQL parser có thể hiểu nó như cú pháp truy vấn. Dữ liệu có cùng nội dung, nếu được bind làm tham số đúng cách, vẫn là giá trị bình thường.

## 2. Hình dung ranh giới giữa dữ liệu và cú pháp

```text
[HTTP / API / form / file / database / message queue]
                      |
                      v
              Input không tin cậy
                      |
                      v
              Controller / service
                      |
            +---------+----------+
            |                    |
            v                    v
   Nối text vào SQL        Truy vấn tham số hóa
            |                    |
            v                    v
   SQL parser có thể       SQL parser nhận cấu trúc
   hiểu input như cú pháp  truy vấn do code quyết định
            |                    |
            v                    v
   Nguy cơ SQL injection   Giá trị được bind tách biệt
                                 |
                                 v
                          Truy vấn đúng ý định
```

Các khái niệm liên quan:

- **Source:** nơi dữ liệu bị người dùng hoặc hệ thống ngoài kiểm soát, chẳng hạn tham số URL, JSON body, cookie, header, CSV import, tên tệp, phản hồi bên thứ ba hoặc dữ liệu lưu từ trước.
- **Dataflow:** các bước xử lý, chuyển kiểu, chuẩn hóa, lưu DB, đưa vào queue, truyền qua helper trước khi câu SQL được hình thành.
- **Sink:** lời gọi tạo/thực thi SQL, như `execute(sql)`, `query(sql)`, raw SQL của ORM hoặc dynamic SQL trong stored procedure.
- **Interpreter:** bộ phân tích cú pháp và thực thi SQL của DBMS. Truy vấn có thể khác nhau về cú pháp và khả năng theo PostgreSQL, MySQL, SQL Server, SQLite, Oracle...
- **Trust boundary:** ranh giới nơi một giá trị do phía không tin cậy quyết định được trao ý nghĩa điều khiển mà nó không được phép có.

Một giá trị đã đi qua validation ở giao diện hoặc đã được lưu vào database **không mặc nhiên đáng tin**. Nguồn có thể nằm rất xa sink, đặc biệt trong hệ thống legacy nhiều lớp và tác vụ batch.

## 3. Ví dụ đơn giản: truy vấn thay đổi ý nghĩa thế nào?

Giả sử ứng dụng có bảng `customers` với ba dòng:

| id | email |
|---|---|
| 1 | `alice@example.test` |
| 2 | `bob@example.test` |
| 3 | `carol@example.test` |

Mục tiêu chức năng là trả về bản ghi đúng email được yêu cầu.

### 3.1. Cách không an toàn: nối chuỗi SQL

```python
def find_customer_unsafe(conn, email):
    sql = "SELECT id, email FROM customers WHERE email = '" + email + "'"
    return conn.execute(sql).fetchall()
```

Với input `alice@example.test`, câu truy vấn sau khi ghép là:

```sql
SELECT id, email
FROM customers
WHERE email = 'alice@example.test';
```

Đến đây mọi thứ có vẻ hoạt động bình thường. Nhưng trong dữ liệu mẫu có chủ đích để minh họa, giả sử giá trị email do người gửi kiểm soát là:

```text
' OR '1'='1
```

Câu SQL được tạo ra sẽ giống:

```sql
SELECT id, email
FROM customers
WHERE email = '' OR '1'='1';
```

Vế `'1'='1'` là điều kiện đúng; do đó điều kiện `WHERE` có thể đúng với mọi dòng, khiến truy vấn trả nhiều bản ghi hơn ý định. Đây là **ví dụ khái niệm trong môi trường học tập** cho thấy dữ liệu đã trở thành *cấu trúc điều kiện SQL*. Khả năng khai thác cụ thể phụ thuộc câu truy vấn, DBMS, API thực thi và quyền DB.

Lưu ý: ví dụ không yêu cầu phải chạy lệnh SQL thứ hai hoặc truy cập mạng. Một SQLi có thể chỉ là **thay đổi ý nghĩa của chính truy vấn đang chạy**.

### 3.2. Cách an toàn: bind parameter

Với `sqlite3` của Python:

```python
def find_customer(conn, email):
    return conn.execute(
        "SELECT id, email FROM customers WHERE email = ?",
        (email,),
    ).fetchall()
```

Ở đây `?` là **placeholder** đại diện cho một giá trị. Driver truyền câu SQL và tập tham số bằng cơ chế bind của nó. Nội dung `email`, bao gồm dấu nháy, toán tử trông giống SQL hoặc ký tự đặc biệt khác, được dùng làm **một giá trị** để so sánh với cột `email`.

Nếu truyền chuỗi minh họa ở trên qua `email`, câu truy vấn vẫn chỉ tìm khách hàng có email **trùng đúng toàn bộ chuỗi đó**. Giá trị không thể tự tạo thêm vế `OR` trong cấu trúc SQL.

### 3.3. Minh họa theo thời điểm phân tích cú pháp

```text
Nối chuỗi (rủi ro)
-----------------
Query text = phần SQL cố định + INPUT + phần SQL cố định
                                      |
                                      v
                          DB phân tích toàn bộ chuỗi
                          như một câu SQL

Bind parameter (phòng vệ)
-------------------------
Query text = SELECT ... WHERE email = ?
Parameter  = INPUT
              |
              v
         Driver/DB coi INPUT là giá trị
         ở vị trí placeholder, không phải
         phần cú pháp SELECT/WHERE/OR
```

**Kết luận từ ví dụ:** nguyên nhân SQLi không phải dấu nháy trong email, mà là **việc ghép input vào văn bản câu lệnh**. Cách khắc phục chính là API tham số hóa thích hợp với driver/DBMS đang sử dụng.

## 4. SQLi có thể gây hậu quả gì?

Hậu quả phụ thuộc quyền của tài khoản DB, cấu trúc truy vấn, dữ liệu trong DB, việc ứng dụng hiển thị lỗi/kết quả và các cơ chế bảo vệ ở những tầng khác.

| Nhóm tác động | Ví dụ hậu quả | Điều kiện ảnh hưởng |
|---|---|---|
| **Rò rỉ thông tin** | Đọc bản ghi ngoài phạm vi người dùng được phép; lấy thông tin nhạy cảm | Truy vấn có thể bị thay logic và tài khoản DB đọc được dữ liệu |
| **Sai lệch kết quả truy vấn** | Bỏ qua bộ lọc, tìm kiếm trả thêm dòng, báo cáo sai | Dữ liệu điều khiển mệnh đề điều kiện hoặc cấu trúc truy vấn |
| **Vượt kiểm tra đăng nhập** | Logic xác thực tự viết trả sai bản ghi | Ứng dụng dùng truy vấn SQL thiếu an toàn và tin kết quả không đúng cách |
| **Thay đổi/xóa dữ liệu** | Cập nhật hoặc xóa bản ghi ngoài ý muốn | Điểm injection và quyền DB cho phép thao tác ghi |
| **Gián đoạn dịch vụ** | Truy vấn quá nặng, khóa tài nguyên hoặc làm lỗi ứng dụng | DB phải xử lý truy vấn bị thay đổi hoặc tốn chi phí |
| **Tác động mở rộng** | Dùng quyền đặc biệt hoặc chức năng DB vượt nhu cầu ứng dụng | DBMS/cấu hình có khả năng tương ứng và tài khoản DB có quyền cao |

Không phải mọi SQLi đều cho phép đọc toàn bộ database, chạy nhiều câu SQL hay thực thi lệnh hệ điều hành. Những khả năng này thay đổi theo DBMS, connector, quyền và tính năng đã bật. Khi đánh giá một lỗi, cần chứng minh **đường đi dữ liệu, khả năng thay đổi truy vấn và mức tác động thực tế**.

## 5. Các dạng SQL injection thường gặp

Có nhiều cách phân loại SQLi. Một cách phổ biến là xét **kênh quan sát kết quả**:

### 5.1. In-band SQL injection

Kẻ tấn công tác động truy vấn và nhận thông tin qua **cùng kênh phản hồi** của ứng dụng, ví dụ response hiển thị danh sách bản ghi bất thường hoặc lỗi SQL chi tiết. Thuộc nhóm này thường nhắc đến:

- **Error-based:** thông báo lỗi DB tiết lộ cấu trúc hoặc dữ liệu hỗ trợ suy luận.
- **Union-based:** cấu trúc truy vấn cho phép ghép kết quả của truy vấn khác theo quy tắc SQL tương ứng.

Không nên xem việc **không hiển thị lỗi SQL** là đã hết SQLi. Tắt chi tiết lỗi chỉ giảm thông tin lộ ra, không sửa đường dữ liệu tới sink.

### 5.2. Blind SQL injection

Ứng dụng không phản hồi trực tiếp kết quả truy vấn bị thay đổi, nhưng vẫn có thể để lộ sự khác biệt qua **hành vi quan sát được**. Hai dạng thường được nói đến là:

- **Boolean-based:** phản hồi khác nhau khi một điều kiện được đánh giá là đúng hoặc sai.
- **Time-based:** thời gian xử lý phản hồi khác nhau do truy vấn làm phát sinh hành vi tốn thời gian.

Việc phân loại giúp hiểu cách phát hiện, nhưng nguyên nhân vẫn là dữ liệu bị diễn giải thành cú pháp SQL. Một endpoint không trả dữ liệu DB thô vẫn có thể mắc SQLi.

### 5.3. Out-of-band SQL injection

Một số tình huống và DBMS có chức năng tạo tương tác ngoài kênh HTTP thông thường. Nếu SQL bị điều khiển có thể kích hoạt một tương tác như vậy, thông tin có thể bị quan sát qua **kênh khác**. Điều này phụ thuộc tính năng DBMS, quyền và mạng; không phải đặc tính mặc định của mọi SQLi.

### 5.4. First-order và second-order

Đây là một trục phân loại **khác** với in-band/blind/out-of-band:

- **First-order:** input không tin cậy đi đến sink dễ bị injection trong cùng luồng xử lý hoặc thời điểm gần.
- **Second-order (stored SQLi):** input được lưu an toàn trước đó, nhưng **khi đọc lại**, code ghép nội dung đã lưu vào SQL khác một cách không an toàn.

Ví dụ:

```text
Request → lưu displayName bằng prepared statement
                       |
                       v
                Database record
                       |
                Job báo cáo ngày sau
                       |
                       v
             Đọc displayName rồi ghép
             vào câu SQL động (rủi ro)
```

Một dữ liệu đã nằm trong DB không tự động trở thành dữ liệu đáng tin. Mỗi nơi **sử dụng** cần bảo vệ đúng theo sink.

## 6. Những nguồn dữ liệu không tin cậy dễ bị bỏ sót

Ứng dụng dễ tập trung vào form và body, nhưng SQLi có thể bắt nguồn từ nhiều nơi:

| Nguồn | Ví dụ | Rủi ro thường gặp |
|---|---|---|
| Path parameter | `/orders/{orderId}` | Ghép `orderId` vào `WHERE` hoặc `ORDER BY` |
| Query parameter | `?sort=created&filter=active` | Đưa tên cột/toán tử do client chọn trực tiếp vào SQL |
| Request body | JSON trường `email`, `search` | Nối chuỗi vào câu tìm kiếm hoặc cập nhật |
| HTTP header/cookie | Host, User-Agent, session value | Ghi log rồi đưa lại vào truy vấn báo cáo; ghép vào SQL ngay lúc xử lý |
| Tệp import | CSV, JSON, XLSX | Tên người/cột từ file được dùng trực tiếp trong bulk query |
| Database đã lưu | profile, ghi chú, tên báo cáo | Second-order SQLi khi job đọc lại và tạo SQL động |
| Message queue/webhook | Payload do đối tác gửi | Consumer bỏ qua validation của API public và ghép query |
| Nội dung do LLM/agent tạo | Tên cột/truy vấn được gợi ý | Ứng dụng tin nội dung sinh ra và thực thi raw SQL có quyền |

Tất cả những nơi đó có thể chứa dữ liệu hợp lệ; vấn đề là **cách dữ liệu được chuyển tới SQL**. Đầu vào đi từ dịch vụ nội bộ hoặc cache cũng cần xét nguồn gốc và quyền kiểm soát thực tế.

## 7. Vì sao validation đơn thuần không đủ?

Giả sử tên người dùng `O'Reilly` là dữ liệu hợp lệ. Nếu ứng dụng ghép trực tiếp vào SQL text, dấu nháy có thể làm sai cấu trúc truy vấn dù người dùng không có ý đồ xấu.

Ngược lại, một chuỗi có các ký tự mang nghĩa SQL vẫn chỉ là một giá trị khi được bind đúng. Do vậy:

- **Validation** trả lời “giá trị này có hợp lệ với nghiệp vụ không?”.
- **Parameterization** trả lời “DB có luôn coi giá trị này là dữ liệu không?”.
- **Authorization** trả lời “người gọi có quyền với đối tượng được truy vấn không?”.
- **Least privilege** trả lời “tài khoản DB có thể gây tác động tới đâu nếu một lỗi còn tồn tại?”.

Không nên chỉ cấm dấu nháy, dấu chấm phẩy, từ khóa `SELECT`/`UNION` hay mã hóa ký tự đầu vào bằng một hàm tự viết. Cách làm đó khó bao phủ grammar SQL và các biến thể encoding/DBMS, đồng thời phá vỡ dữ liệu hợp lệ.

Cũng không được nhầm SQLi với **lỗi validation**: nhận số lượng `-5` là lỗi nghiệp vụ/validation nếu giá trị chỉ được bind vào DB; không đủ để gọi là SQLi. Trái lại, đầu vào “đúng định dạng” vẫn có thể gây SQLi khi được ghép vào cú pháp.

## 8. Biện pháp chủ đạo: truy vấn tham số hóa

**Prepared statement với bind parameter** là biện pháp cốt lõi để bảo vệ những vị trí SQL cần nhận **giá trị dữ liệu**. Câu SQL có các placeholder; giá trị được cung cấp qua API riêng của driver.

### 8.1. Python sqlite3

```python
def get_order(conn, order_id: int):
    return conn.execute(
        "SELECT id, customer_id, total FROM orders WHERE id = ?",
        (order_id,),
    ).fetchone()
```

Không viết:

```python
# Dễ lỗi và có nguy cơ nếu order_id là dữ liệu ngoài.
sql = "SELECT id FROM orders WHERE id = " + str(order_id)
conn.execute(sql)
```

Ngay cả khi tầng controller đã kiểm tra số nguyên, tiếp tục bind tại sink giúp hợp đồng bảo mật rõ ràng và giảm phụ thuộc vào các giả định ở caller.

### 8.2. Node.js với PostgreSQL (`pg`)

```javascript
async function getCustomer(db, email) {
  const result = await db.query(
    "SELECT id, email FROM customers WHERE email = $1",
    [email]
  );
  return result.rows;
}
```

PostgreSQL driver `pg` dùng placeholder `$1`, `$2`... cho vị trí giá trị. Các thư viện DB khác có cú pháp placeholder khác. Hãy sử dụng **cơ chế của chính driver/ORM**, không nối chuỗi để giả lập “placeholder”.

### 8.3. Java JDBC

```java
String sql = "SELECT id, email FROM customers WHERE email = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, emailFromRequest);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Xử lý dữ liệu trong ResultSet.
        }
    }
}
```

`PreparedStatement` định nghĩa cấu trúc truy vấn cố định; dữ liệu được set bằng phương thức có kiểu.

### 8.4. Ý nghĩa và giới hạn của parameterization

| Vị trí trong SQL | Có thể bind như giá trị? | Cách làm |
|---|---|---|
| `WHERE email = ?` | Có | Bind email |
| `WHERE id = ?` | Có | Bind ID |
| `INSERT ... VALUES (?, ?)` | Có | Bind từng giá trị |
| `UPDATE ... SET name = ?` | Có | Bind giá trị cập nhật |
| Tên bảng hoặc tên cột | Thường **không** | Chọn tên được định nghĩa trong allowlist của server |
| Hướng `ASC` / `DESC` | Thường **không** | Map enum sang keyword hằng |
| Phần biểu thức SQL bất kỳ | Không dùng placeholder như mã | Giữ cấu trúc SQL do code/query builder quyết định |

Prepared statement tách cú pháp khỏi **giá trị được bind**. Nó không biến một đoạn SQL bất kỳ mà ứng dụng tự ghép trước khi prepare thành an toàn. Nếu câu SQL đã chứa cấu trúc lấy từ input, parameterization của phần giá trị khác không sửa được phần cấu trúc động đó.

## 9. Cấu trúc SQL động: dùng allowlist và mapping

Một API cần sắp xếp khách hàng theo tên hoặc ngày tạo:

```http
GET /customers?sort=created&direction=desc HTTP/1.1
Host: example.test
```

Nối `sort` trực tiếp vào `ORDER BY` có thể biến giá trị client thành một phần câu SQL:

```javascript
// Không nên:
const sql = "SELECT id, display_name FROM customers ORDER BY " +
            req.query.sort;
```

Dùng danh sách khóa hợp lệ và ánh xạ sang tên cột/keyword do ứng dụng định nghĩa:

```javascript
const SORT_COLUMNS = Object.freeze({
  name: "display_name",
  created: "created_at"
});

const SORT_DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC"
});

function sqlOrdering(sortKey, directionKey) {
  const own = Object.prototype.hasOwnProperty;
  const column = own.call(SORT_COLUMNS, sortKey)
    ? SORT_COLUMNS[sortKey]
    : undefined;
  const direction = own.call(SORT_DIRECTIONS, directionKey)
    ? SORT_DIRECTIONS[directionKey]
    : undefined;

  if (!column || !direction) {
    throw new Error("Unsupported sort request");
  }

  return column + " " + direction;
}

const ordering = sqlOrdering(req.query.sort, req.query.direction);
const result = await db.query(
  "SELECT id, display_name FROM customers " +
  "WHERE tenant_id = $1 ORDER BY " + ordering,
  [req.user.tenantId]
);
```

Trong ví dụ, `ordering` chỉ được tạo từ các **hằng số cố định**. Giá trị `tenant_id` tiếp tục được bind. Đó là hai biện pháp khác nhau cần phối hợp.

**Không dùng dynamic identifier nếu không cần.** Nhiều thiết kế có thể thay bằng các câu SQL riêng hoặc query builder đã định nghĩa sẵn. Nếu thật sự cần tên bảng/cột động, phải ràng buộc nó với chức năng nghiệp vụ và dùng API quote identifier an toàn của driver/DBMS khi phù hợp, cùng allowlist do server kiểm soát.

## 10. Tìm kiếm bằng LIKE: phân biệt injection với wildcard

Một API tìm tên theo tiền tố có thể dùng:

```python
rows = conn.execute(
    "SELECT id, display_name FROM customers " +
    "WHERE display_name LIKE ?",
    (prefix + "%",)
).fetchall()
```

Đây là truy vấn tham số hóa: input không thể tạo thêm từ khóa SQL. Tuy nhiên, trong cú pháp `LIKE`, các ký tự `%` và `_` có ý nghĩa **wildcard**. Nếu `prefix` chứa những ký tự đó, ý nghĩa phép tìm kiếm có thể rộng hơn “tìm đúng chuỗi”.

Đây là **vấn đề ngữ nghĩa mẫu tìm kiếm**, không phải bằng chứng SQL injection khi query đã bind đúng.

Nếu tính năng cần tìm chuỗi literal, phải xử lý wildcard theo quy tắc DB và khai báo ký tự escape nhất quán. Ví dụ với SQLite/PostgreSQL trong một trường hợp dùng `!` làm ký tự escape:

```python
def escape_like_literal(value: str) -> str:
    return (value
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_"))

pattern = escape_like_literal(prefix) + "%"
rows = conn.execute(
    "SELECT id, display_name FROM customers " +
    "WHERE display_name LIKE ? ESCAPE '!'",
    (pattern,)
).fetchall()
```

Ví dụ này yêu cầu DB/driver hỗ trợ cú pháp `ESCAPE` tương ứng; cần kiểm thử thực tế với DBMS được dùng. Điều quan trọng là **bind giá trị** chống SQLi, trong khi **escape wildcard của LIKE** giải quyết yêu cầu tìm literal.

## 11. Các tình huống thực tế khác

### 11.1. Mệnh đề IN có số phần tử thay đổi

Không nối một danh sách ID do client gửi thành SQL text:

```python
# Không nên: cấu trúc SQL nhận nguyên chuỗi từ client.
sql = "SELECT id FROM products WHERE id IN (" + ids_from_request + ")"
```

Với `sqlite3`, nếu server đã kiểm tra danh sách số nguyên, tạo số placeholder theo số phần tử và bind riêng:

```python
def find_products_by_ids(conn, ids):
    if not isinstance(ids, list) or not (1 <= len(ids) <= 100):
        raise ValueError("Expected 1..100 product IDs")
    if any(type(x) is not int or x <= 0 for x in ids):
        raise ValueError("Invalid product ID")

    placeholders = ",".join("?" for _ in ids)
    sql = "SELECT id, name FROM products WHERE id IN (" + placeholders + ")"
    return conn.execute(sql, ids).fetchall()
```

Ở đây số lượng `?` do server tạo; các **giá trị ID không được đưa vào cú pháp SQL**. Đồng thời cần giới hạn tổng số phần tử để giảm chi phí truy vấn và tuân giới hạn driver/DBMS.

### 11.2. Truy vấn báo cáo hoặc xuất dữ liệu

Tính năng `filter`, `groupBy`, `sort`, `columns` có thể cho client kiểm soát nhiều phần cấu trúc. Dùng schema và một DSL có **field/operator/aggregate được phép**, rồi biên dịch sang query builder. Giá trị trong điều kiện vẫn được bind; loại báo cáo, bảng hoặc aggregate được chọn từ danh sách do server kiểm soát.

Một JSON object “đã parse thành công” không có nghĩa an toàn nếu được đưa trực tiếp vào hàm tạo raw SQL. Nguy cơ nằm ở bước **chuyển dữ liệu thành một ngôn ngữ truy vấn có quyền mạnh hơn hợp đồng**.

### 11.3. Stored procedure

Stored procedure có thể được gọi qua bind parameter, nhưng bản thân procedure có thể xây dynamic SQL bằng ghép chuỗi rồi thực thi. Ví dụ trong code SQL động, **giá trị** cần dùng cơ chế bind của DBMS, không nối vào query string. Phải review cả đoạn SQL bên trong procedure.

### 11.4. ORM

ORM thường hỗ trợ query builder an toàn khi dùng API có cấu trúc. Nhưng một ORM có thể cung cấp các lối thoát như `raw`, `literal` hoặc ghép mảnh SQL tùy ý. Những chỗ này cần được kiểm tra như **sink SQL** bình thường.

Không đánh giá bảo mật chỉ bằng việc dự án “có ORM”. Hãy xét câu truy vấn cuối cùng được xây dựng thế nào, input có được bind không, và phần cấu trúc do ai kiểm soát.

### 11.5. Tác vụ batch và dữ liệu lưu từ trước

Một trường `reportName` được lưu an toàn hôm nay có thể được cron đọc lại ngày mai để tạo tên cột, tên bảng hoặc câu lệnh lọc. Nếu cron nối giá trị vào SQL, đây vẫn là SQLi dù không có request HTTP tại thời điểm thực thi.

Sửa ở **sink của tác vụ batch**, đồng thời có thể siết hợp đồng dữ liệu và làm sạch những bản ghi lịch sử sai định dạng theo kế hoạch chuyển đổi có kiểm soát.

## 12. Vai trò của phân quyền DB và phòng vệ nhiều lớp

Parameterization bảo vệ ranh giới dữ liệu/cú pháp nhưng hệ thống vẫn cần thiết kế quyền và vận hành an toàn.

### Tài khoản DB có quyền tối thiểu

Một ứng dụng chỉ cần đọc báo cáo không nên dùng tài khoản DB có quyền sửa schema hoặc quản trị. Phân tách quyền đọc/ghi, giới hạn bảng/schema, tránh cho tài khoản ứng dụng đặc quyền hệ thống hoặc quyền thực thi tính năng ngoài nhu cầu.

Quyền DB tối thiểu **không sửa SQLi**; nó giảm mức độ thiệt hại nếu còn lỗi hoặc nếu một lớp khác bị vượt qua.

### Kiểm tra quyền trên tài nguyên

Truy vấn có thể được tham số hóa hoàn toàn nhưng vẫn trả dữ liệu không thuộc quyền người gọi:

```python
# Query có bind, nhưng nếu endpoint không kiểm soát chủ sở hữu
# thì user có thể xem tài liệu của người khác khi biết ID.
row = conn.execute(
    "SELECT id, title FROM documents WHERE id = ?",
    (document_id,)
).fetchone()
```

Phòng vệ cần kiểm tra quyền theo danh tính hoặc ràng buộc điều kiện chủ sở hữu/tenant:

```python
row = conn.execute(
    "SELECT id, title FROM documents " +
    "WHERE id = ? AND owner_id = ?",
    (document_id, current_user_id)
).fetchone()
```

Đây là vấn đề **authorization/IDOR/BOLA**, khác với SQLi. Tránh bỏ qua lỗi phân quyền chỉ vì query đã bind đúng.

### Xử lý lỗi và quan sát

Lỗi SQL nên được log đủ cho người vận hành, đồng thời response public không lộ chi tiết DB, stack trace hoặc dữ liệu nhạy cảm. Log phải có giới hạn độ dài, cơ chế loại bỏ bí mật và format có cấu trúc; ứng dụng hiển thị log cần output encoding để tránh thêm XSS.

Thông báo lỗi gọn **không chứng minh** SQLi đã được sửa; cần đổi cơ chế tạo truy vấn tại sink.

### Cơ chế hỗ trợ

- Validation ở server: kiểu, độ dài, enum, phạm vi, giới hạn danh sách và quy tắc nghiệp vụ.
- Giới hạn tài nguyên: timeout query, phân trang, hạn mức kết nối, giới hạn dữ liệu trả về.
- Security review cho thay đổi dùng raw SQL hoặc query động.
- SAST/DAST và kiểm thử tích hợp cho đường đi đến sink.
- WAF/rate limit có thể giảm một số lưu lượng bất thường, nhưng không thay parameterization.

## 13. SQLi khác các dạng injection khác như thế nào?

Module injection prevention gồm nhiều interpreter. Mẫu tư duy “dữ liệu bị diễn giải thành cú pháp” là chung, nhưng **ngôn ngữ và cách phòng vệ phải tương ứng với sink**.

| Nhóm | Interpreter/sink | Cơ chế phòng vệ chính |
|---|---|---|
| **SQL injection** | SQL parser của relational DB | Prepared statements/bind values; allowlist cấu trúc động |
| **NoSQL injection** | Filter/operator/pipeline của NoSQL DB | Server tự dựng filter, schema nghiêm ngặt, giới hạn toán tử |
| **OS command injection** | Shell hoặc chương trình đích | Không ghép chuỗi shell; executable + argv; kiểm soát option |
| **LDAP injection** | LDAP filter/DN parser | API xây dựng filter và escaping theo filter hoặc DN |
| **XPath injection** | XPath expression parser | Bind XPath variable, cấu trúc expression do ứng dụng quản lý |
| **Template injection** | Template engine | Template nguồn đáng tin; dữ liệu qua biến; hạn chế capability |
| **XSS** | HTML/DOM/JavaScript interpreter trong trình duyệt | Output encoding theo ngữ cảnh, text API, sanitizer khi cho HTML |
| **Prompt injection** | LLM/agent có thể hiểu nội dung ngoài thành chỉ thị | Tách nguồn dữ liệu/chỉ thị, giới hạn quyền công cụ, kiểm tra hành động |

Không dùng HTML encoding để chữa SQLi, SQL quoting để chữa XSS hoặc regex lọc từ khóa để chữa prompt injection. Từng sink cần **API an toàn đúng với ngữ cảnh diễn giải**.

## 14. Quy trình tìm và xác minh SQLi trong codebase

Việc điều tra nên tập trung vào **dataflow và sink**, thay vì đánh giá một chuỗi có “trông đáng ngờ” hay không.

1. **Liệt kê sink SQL:** gọi query/execute, raw query của ORM, stored procedure, report builder, dynamic SQL và code trong các tác vụ nền.
2. **Truy ngược nguồn:** tham số HTTP, dữ liệu file, queue, DB, cấu hình người dùng, kết quả tìm kiếm và giá trị được LLM/tool tạo ra.
3. **Đánh dấu nơi tạo SQL text:** chuỗi được nối/interpolate thế nào; phần nào là giá trị cần bind, phần nào là identifier/keyword cần allowlist?
4. **Kiểm tra đường bảo vệ:** có prepared statement thực sự cho giá trị không; validation có được áp ở đúng boundary không; DB account có quyền gì?
5. **Đánh giá tác động:** cấu trúc truy vấn có thể bị đổi không; truy vấn đọc/ghi bảng nào; người dùng có quyền gì và có lớp authorization riêng không?
6. **Tái hiện trong môi trường kiểm thử được phép:** dùng dữ liệu mẫu, so sánh bản ghi trả về và hành vi quan sát được; tránh kiểm thử gây phá hoại dữ liệu thật.
7. **Khắc phục tại sink rồi kiểm thử hồi quy:** bind parameter, mapping cấu trúc động, giới hạn quyền và xác minh behavior.

Mẫu code nên xem kỹ:

```python
# Candidate sink: giá trị được nối vào câu SQL.
sql = "SELECT * FROM users WHERE name = '" + name + "'"
rows = conn.execute(sql).fetchall()

# Candidate sink: cột động nhận thẳng text client.
sql = "SELECT * FROM users ORDER BY " + request_sort
```

Nhưng **không phải mọi lời gọi `execute()` đều dễ bị SQLi**. Một truy vấn hằng với placeholder và bind đúng là an toàn đối với loại injection của giá trị tại vị trí đó. Ngược lại, helper có tên `safeQuery()` vẫn có thể nguy hiểm nếu bên trong tự nối input vào SQL.

## 15. Kiểm thử SQL injection có ý nghĩa

Một bộ test tốt cần kiểm tra **dữ liệu hợp lệ**, **giá trị có ký tự đặc biệt**, **cấu trúc động** và **hành vi tại database thực tế**.

| Trường hợp | Kỳ vọng |
|---|---|
| Email thông thường `alice@example.test` | Tìm đúng bản ghi |
| Email/tên chứa dấu nháy như `O'Reilly` | Được xem là dữ liệu; không lỗi parser và không đổi WHERE |
| Một chuỗi chứa ký tự/trình tự trông giống SQL | Chỉ so sánh nguyên chuỗi, không tạo điều kiện mới |
| `sort=name` | Map tới cột hằng đúng |
| `sort` ngoài allowlist | Từ chối hoặc áp mặc định đã định nghĩa; không ghép raw input |
| Danh sách ID gồm 1–100 phần tử hợp lệ | Sinh đúng số placeholder và bind từng giá trị |
| Danh sách quá dài hoặc sai kiểu | Bị từ chối với lỗi hợp đồng |
| `LIKE` với `%` và `_` | Hành vi đúng đặc tả: wildcard có chủ đích hoặc tìm literal |
| Stored procedure với input đặc biệt | Dynamic SQL bên trong vẫn bind/escape cấu trúc phù hợp |
| Dữ liệu từ DB được job đọc lại | Không tạo second-order SQLi |
| ID hợp lệ nhưng người gọi sai quyền | Không trả dữ liệu ngoài quyền |
| Lỗi DB xảy ra | Response công khai không tiết lộ stack trace/secret |

### Ví dụ kiểm thử hành vi bằng SQLite

Đoạn Python minh họa một test nhỏ với dữ liệu mẫu. Nó sử dụng **truy vấn tham số hóa**; không cần tạo câu truy vấn không an toàn để xác minh phòng vệ:

```python
import sqlite3

def test_email_is_always_a_value():
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute(
            "CREATE TABLE customers (id INTEGER, email TEXT)"
        )
        conn.executemany(
            "INSERT INTO customers (id, email) VALUES (?, ?)",
            [(1, "alice@example.test"), (2, "bob@example.test")]
        )

        def find_customer(email):
            return conn.execute(
                "SELECT id FROM customers WHERE email = ?",
                (email,)
            ).fetchall()

        assert find_customer("alice@example.test") == [(1,)]
        assert find_customer("O'Reilly") == []
        assert find_customer("' OR '1'='1") == []
    finally:
        conn.close()
```

Test minh họa sự bất biến: **nội dung đầu vào có hình dạng giống điều kiện SQL vẫn không thể thay đổi cấu trúc truy vấn**. Đối với dự án thực tế, nên kiểm thử qua cùng repository/driver và đường gọi mà ứng dụng production sử dụng, chứ không chỉ test một helper riêng rẽ.

### Tại sao chỉ test regex/blacklist là chưa đủ?

Một test xác nhận dấu `'` bị chặn không chứng minh hệ thống an toàn trước các đầu vào khác, và có thể làm hỏng tên hợp lệ. Các test nên xác minh **hành vi truy vấn và quyền thực tế**: số bản ghi trả về, phạm vi tenant, lệnh UPDATE/DELETE không bị mở rộng, và thông tin không bị lộ qua response.

## 16. Những hiểu nhầm phổ biến

### “SQL injection chỉ xảy ra trong màn hình đăng nhập”

Không đúng. Bất kỳ chức năng nào tạo SQL từ nguồn không tin cậy đều có thể rủi ro: tìm kiếm, lọc, báo cáo, export, quản trị, API nội bộ hoặc job nền.

### “Nếu đầu vào được xác nhận là số thì SQLi không còn là vấn đề”

Kiểm tra kiểu giúp đáp ứng hợp đồng dữ liệu, nhưng bind parameter vẫn là thiết kế an toàn tại sink. Ngoài ra, dữ liệu khác như tên cột, hướng sắp xếp hay từ khóa có thể chưa được kiểm soát.

### “Chỉ cần escape dấu nháy đơn”

Escape thủ công phụ thuộc DBMS, encoding, ngữ cảnh chuỗi/identifier và cấu hình. Prepared statement/bind values là cơ chế chính cho giá trị. Đối với cấu trúc không thể bind, dùng mapping allowlist.

### “Stored procedure hoặc ORM mặc định chặn mọi SQLi”

Stored procedure có thể chứa dynamic SQL ghép chuỗi; ORM có raw SQL và literal API. Phải xem đúng câu SQL cuối cùng và cách dữ liệu đi vào đó.

### “Ẩn lỗi DB thì không thể khai thác”

Blind SQLi có thể được quan sát qua sự thay đổi hành vi hoặc thời gian; tắt thông báo chi tiết chỉ giảm bớt rò rỉ thông tin. Cần sửa query construction.

### “Dữ liệu đã lưu trong DB là đáng tin”

Second-order SQLi xuất hiện khi dữ liệu được ghi an toàn nhưng tái sử dụng không an toàn ở một sink khác.

### “WAF chặn các chuỗi nguy hiểm là đủ”

WAF có thể giảm một số mẫu tấn công nhưng không hiểu toàn bộ ngữ nghĩa ứng dụng, biến thể encoding và nguồn dữ liệu nội bộ. Code cần bind parameter và kiểm soát cấu trúc.

### “Một input gây lỗi SQL chắc chắn là SQL injection”

Lỗi cú pháp có thể là dấu hiệu query construction không an toàn, nhưng cần xác minh **đường đi dữ liệu và khả năng thay đổi ý nghĩa SQL**. Không nên suy kết luận chỉ từ một lỗi hoặc một dấu nháy trong log.

## 17. Checklist triển khai và review

- [ ] Đã xác định các source không tin cậy và mọi sink SQL, kể cả raw query trong ORM, stored procedure và batch job.
- [ ] Mọi giá trị trong `WHERE`, `INSERT`, `UPDATE` hoặc điều kiện khác được bind qua API của driver/query builder.
- [ ] Identifier và keyword động (tên cột, bảng, `ORDER BY`, hướng sort) được lấy từ hằng số/allowlist phía server.
- [ ] Không dùng blacklist từ khóa hay quote escaping tự viết thay prepared statement.
- [ ] Validation phía server xác định kiểu, độ dài, enum, khoảng giá trị, số phần tử và ràng buộc nghiệp vụ.
- [ ] Authorization trên đối tượng, owner và tenant được kiểm tra độc lập với SQLi.
- [ ] DB account có quyền tối thiểu và giới hạn tài nguyên phù hợp.
- [ ] Error handling không lộ chi tiết DB/secret; log an toàn và đủ quan sát.
- [ ] Test cả dữ liệu hợp lệ chứa ký tự đặc biệt, cấu trúc động, wildcard `LIKE` và input ngoài hợp đồng.
- [ ] Test second-order injection khi dữ liệu được lưu rồi được job/consumer khác dùng lại.
- [ ] Integration test xác minh bản ghi và side effect trên DBMS/driver thực tế.
- [ ] Các biện pháp hỗ trợ như WAF, rate limit và SAST không thay trách nhiệm bảo vệ tại sink.

## 18. Tổng kết

**SQL injection xảy ra khi ứng dụng để dữ liệu không tin cậy tham gia định nghĩa cấu trúc hoặc logic SQL**. Một câu truy vấn hoạt động đúng với đầu vào thông thường vẫn có thể dễ bị injection nếu được tạo bằng cách ghép chuỗi rồi gửi cho SQL parser.

Biện pháp phòng vệ quan trọng nhất là **tham số hóa truy vấn và bind dữ liệu đúng cơ chế driver**, kết hợp **allowlist cho cấu trúc SQL động**, validation theo nghiệp vụ, phân quyền và nguyên tắc tài khoản DB ít quyền. Cần lần theo dữ liệu qua tất cả các nguồn, kể cả giá trị được lưu trước đó, và kiểm thử **hành vi truy vấn thực sự**. Kỹ thuật này phản ánh nguyên lý chung của module injection prevention: **dữ liệu phải giữ vai trò dữ liệu, không được tự biến thành câu lệnh hay chỉ thị thực thi**.
