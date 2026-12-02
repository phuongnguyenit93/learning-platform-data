# Parameterized API: Tách dữ liệu khỏi cú pháp để phòng chống injection

## 1. Parameterized API là gì và vì sao cần dùng?

Trong bảo mật ứng dụng, **parameterized API** là giao diện cho phép chương trình cung cấp **cấu trúc thao tác** và **giá trị dữ liệu** qua các kênh riêng. Khi tạo truy vấn SQL, ứng dụng định nghĩa câu lệnh và các vị trí placeholder, sau đó truyền giá trị qua cơ chế **binding** của driver. Giá trị đầu vào không được ghép thành cú pháp SQL mới.

Đây là một nguyên tắc chính của chương **Safe API** trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Bài học tập trung vào **parameterized API**, các giới hạn của tham số hóa và cách dùng API có cấu trúc cho từng interpreter; đồng thời kết hợp input validation, output encoding, quyền tối thiểu và kiểm thử theo ngữ cảnh.

Sau bài này, bạn có thể:

- Phân biệt nối chuỗi trực tiếp, tự escape và binding giá trị.
- Dùng prepared statement cho truy vấn đọc/ghi, bao gồm cập nhật và lọc theo nhiều giá trị.
- Nhận diện các thành phần không thể dùng value placeholder như tên cột, tên bảng và hướng sắp xếp.
- Chọn API an toàn cho NoSQL, shell, LDAP/XPath, template, DOM và công cụ AI theo cơ chế của từng loại.
- Kiểm thử rằng dữ liệu đầu vào không làm thay đổi cấu trúc lệnh hoặc phạm vi thao tác được phép.

## 2. Ranh giới giữa dữ liệu và cú pháp

Ví dụ một API tìm tài khoản theo tên:

~~~python
# KHÔNG AN TOÀN: username được ghép trực tiếp vào SQL text.
username = request.args["username"]
sql = "SELECT id FROM users WHERE username = '" + username + "'"
rows = db.execute(sql).fetchall()
~~~

Nếu tên có dấu nháy đơn, câu SQL được tạo có thể sai cú pháp. Nếu đầu vào chứa toán tử hoặc dấu chú thích SQL, parser có thể hiểu chuỗi đầu vào là một phần của câu lệnh. Dữ liệu vốn chỉ dùng để lọc theo tên đã bị đưa qua ranh giới **data → code**.

Thay vào đó, dùng API có tham số:

~~~python
# Ví dụ với Python sqlite3.
username = request.args["username"]
rows = db.execute(
    "SELECT id FROM users WHERE username = ?",
    (username,),
).fetchall()
~~~

Ở cách thứ hai, dấu hỏi là **value placeholder**. SQL text có cấu trúc cố định; giá trị username được truyền riêng dưới dạng tuple. Driver xử lý việc binding, nên tên có dấu nháy hoặc ký tự đặc biệt vẫn là **giá trị**, không biến thành SQL syntax.

~~~mermaid
flowchart TD
    A["Untrusted input"] --> B{"Ứng dụng đưa vào sink bằng cách nào?"}
    B -->|"Nối thành SQL text"| C["SQL parser nhận dữ liệu như một phần cú pháp"]
    B -->|"Giữ statement cố định + bind values"| D["Driver giữ dữ liệu tại vị trí giá trị"]
    C --> E["Có thể xảy ra SQL injection"]
    D --> F["Truy vấn giữ nguyên cấu trúc"]
~~~

**Điểm cần kiểm tra:** API có thực sự hỗ trợ **binding** hay chỉ nhận chuỗi và nội suy giá trị trước khi thực thi? Một hàm tự đặt tên là executeParameterized không bảo đảm an toàn nếu bên trong vẫn nối SQL tùy ý.

## 3. Prepared statement và parameter binding

Cơ chế tham số hóa gồm ba thành phần:

1. **Statement shape:** SQL text, biểu thức hoặc cấu trúc truy vấn được chương trình định nghĩa, bao gồm vị trí placeholder.
2. **Parameter values:** các giá trị được cung cấp riêng theo thứ tự hoặc tên.
3. **Binding và execution:** driver hoặc database xử lý giá trị theo API hỗ trợ, không diễn giải chúng thành cấu trúc SQL bổ sung.

Prepared statement có thể được chuẩn bị ở server, driver hoặc dùng cơ chế giao thức tương đương tùy database. Điều quan trọng về bảo mật là **giữ cú pháp và giá trị riêng biệt**, không phải có một tên hàm cụ thể hoặc kỳ vọng về caching query plan.

| Cách tạo truy vấn | Dữ liệu có thể thành SQL syntax? | Đánh giá |
| --- | --- | --- |
| Nối chuỗi hoặc interpolation từ input | Có | Không an toàn |
| Tự quote/escape rồi nối SQL text | Dễ sai theo dialect, kiểu dữ liệu và vị trí cú pháp | Không ưu tiên |
| Driver parameter binding | Giá trị được giữ ở vị trí dữ liệu | Ưu tiên |
| ORM/query builder dùng parameter binding | Khi API được dùng đúng cách, giá trị không được nội suy vào SQL | Phù hợp; phải rà soát đường raw |
| Allowlists cho thành phần cấu trúc | Thành phần cú pháp được chọn từ hằng số do server định nghĩa | Cần cho các identifier và keyword động |

### 3.1. Placeholder phụ thuộc driver

| Công nghệ | Placeholder thường dùng | Lưu ý |
| --- | --- | --- |
| Python sqlite3 | ? hoặc named parameter | Truyền tuple/list hoặc mapping. |
| PostgreSQL psycopg | %s | Không dùng toán tử % của Python để ghép thủ công. |
| PostgreSQL asyncpg, Node pg | $1, $2, ... | Thứ tự trong danh sách giá trị phải tương ứng chỉ số. |
| Java JDBC PreparedStatement | ? | Dùng setString, setInt, setLong, setNull... |

Không tự viết một hàm thay dấu hỏi bằng giá trị hoặc dùng cú pháp placeholder của driver khác. Parameter binding thật sự xử lý cả kiểu và escaping theo đặc điểm database. Nên ưu tiên kiểu dữ liệu phù hợp thay vì ép mọi tham số thành chuỗi.

### 3.2. Thao tác ghi cần vừa binding vừa authorization

~~~python
def rename_profile(db, profile_id, new_name, current_user_id):
    if type(profile_id) is not int or profile_id <= 0:
        raise ValueError("Invalid profile ID")
    if type(new_name) is not str or not (1 <= len(new_name) <= 100):
        raise ValueError("Invalid display name")

    cursor = db.execute(
        """
        UPDATE profiles
           SET display_name = ?
         WHERE id = ?
           AND owner_id = ?
        """,
        (new_name, profile_id, current_user_id),
    )
    if cursor.rowcount != 1:
        raise PermissionError("Profile unavailable or not editable")
    db.commit()
~~~

Ba giá trị được bind độc lập; truy vấn chỉ ghi vào profile phù hợp chủ sở hữu. **current_user_id phải do hệ thống xác thực phía server cung cấp**, không lấy một trường tự khai từ request. Với ứng dụng thật cần quản lý transaction, rollback, cập nhật đồng thời và các bất biến nghiệp vụ. Binding bảo vệ cú pháp SQL; điều kiện owner_id và các chính sách khác bảo vệ quyền truy cập.

## 4. Ví dụ theo ngôn ngữ và thư viện

### 4.1. Java JDBC

~~~java
String sql = """
    SELECT id, username
      FROM users
     WHERE tenant_id = ? AND email = ?
    """;

try (PreparedStatement stmt = connection.prepareStatement(sql)) {
    stmt.setLong(1, tenantId);
    stmt.setString(2, email);

    try (ResultSet rs = stmt.executeQuery()) {
        while (rs.next()) {
            // Xử lý các bản ghi được phép truy cập.
        }
    }
}
~~~

Không nối email vào SQL text hoặc thêm dấu nháy SQL vào placeholder. Với giá trị null, dùng API setNull theo kiểu SQL được hỗ trợ.

### 4.2. Node.js với PostgreSQL pg

~~~javascript
// req.user.id do middleware xác thực phía server cung cấp.
const sql =
  "SELECT id, title FROM documents " +
  "WHERE owner_id = $1 AND status = $2";
const values = [req.user.id, "ACTIVE"];

const result = await pool.query(sql, values);
~~~

Hai đoạn string trên là **hằng số do ứng dụng định nghĩa**. Các giá trị do người dùng hoặc phiên cung cấp đều nằm trong mảng values.

### 4.3. Python psycopg

~~~python
with conn.cursor() as cur:
    cur.execute(
        "SELECT id FROM users WHERE tenant_id = %s AND email = %s",
        (tenant_id, email),
    )
    rows = cur.fetchall()
~~~

Trong psycopg, không bao placeholder %s trong dấu nháy, kể cả khi giá trị là string. Đối với tên bảng/cột động, driver có thể cung cấp API dựng SQL identifier riêng; nó vẫn cần đi kèm allowlist theo nghiệp vụ.

### 4.4. ORM và raw query

~~~python
# SQLAlchemy: ORM expression để driver bind giá trị.
user = session.query(User).filter(User.email == email).first()

# KHÔNG AN TOÀN nếu raw SQL text do input trực tiếp tạo ra.
raw_sql = "SELECT id FROM users WHERE email = '" + email + "'"
session.execute(text(raw_sql))

# TỐT HƠN khi cần raw query:
session.execute(
    text("SELECT id FROM users WHERE email = :email"),
    {"email": email},
)
~~~

Dùng ORM không tự bảo đảm mọi truy vấn an toàn: nhiều thư viện vẫn có raw SQL API. Cần xem điểm gọi thực tế, cách truyền giá trị, query builder và các helper tự ghép chuỗi.

## 5. Giới hạn của placeholder: không dùng cho tên cột hoặc cấu trúc SQL

Placeholder thông thường dành cho **value** (string, number, date, binary), không phải tên bảng, tên cột, toán tử hoặc keyword như ASC/DESC.

~~~sql
-- Đúng: placeholder cho giá trị.
SELECT id FROM products WHERE category = ? AND price <= ?;

-- Không thể coi ? là một tên cột cần sắp xếp:
-- SELECT id FROM products ORDER BY ?;
~~~

Nếu người dùng được chọn cột hoặc hướng sắp xếp, hãy ánh xạ từ lựa chọn sang hằng số cố định:

~~~python
SORT_COLUMNS = {
    "newest": "created_at",
    "name": "display_name",
    "price": "unit_price",
}
SORT_DIRECTIONS = {"asc": "ASC", "desc": "DESC"}

sort_key = request.args.get("sort", "newest")
direction_key = request.args.get("direction", "desc")

if sort_key not in SORT_COLUMNS or direction_key not in SORT_DIRECTIONS:
    raise ValueError("Invalid sort")

# Chỉ nội suy hằng số do server lựa chọn, không chèn raw user input.
sql = (
    "SELECT id, display_name, unit_price FROM products "
    f"ORDER BY {SORT_COLUMNS[sort_key]} {SORT_DIRECTIONS[direction_key]}"
)
rows = db.execute(sql).fetchall()
~~~

Phần nội suy trong ví dụ lấy **hằng số đã có trong mapping**, do đó người dùng chỉ chọn trong những cấu trúc được định nghĩa. Nếu thêm điều kiện WHERE, các **giá trị lọc** vẫn phải được bind riêng.

| Thành phần cần thay đổi | Cách làm |
| --- | --- |
| Tên bảng/cột | Allowlist đúng tập tên được phép; khi cần quote identifier dùng API đúng dialect. |
| ASC / DESC | Enum hoặc mapping sang hằng số được định nghĩa trước. |
| Toán tử tìm kiếm | Chọn từ danh sách toán tử do server định nghĩa. |
| Các filter tùy chọn | Lắp ghép các mảnh SQL do ứng dụng định nghĩa; bind mọi value. |
| LIMIT / OFFSET | Kiểm tra kiểu và miền giá trị; bind khi database hỗ trợ; giới hạn số lượng tối đa. |
| Biểu thức truy vấn tùy ý từ client | Thiết kế DSL/parser hữu hạn và ánh xạ sang cấu trúc cho phép; không chuyển nguyên văn sang DB. |

Một tên bảng đúng regex chữ và số **vẫn có thể là bảng nhạy cảm**. Kiểm tra cú pháp tên không thay thế allowlist về quyền và phạm vi dữ liệu.

## 6. Các trường hợp thường gây quay lại nối chuỗi

### 6.1. Danh sách IN với nhiều giá trị

Một placeholder không tự biến một chuỗi dạng "1,2,3" thành ba ID. Với Python sqlite3, có thể tạo đúng số placeholder và bind từng giá trị:

~~~python
def get_orders_by_ids(db, order_ids, owner_id):
    if not isinstance(order_ids, list) or not (1 <= len(order_ids) <= 50):
        raise ValueError("Invalid list length")
    if any(type(item) is not int or item <= 0 for item in order_ids):
        raise ValueError("Invalid order ID")

    placeholders = ", ".join("?" for _ in order_ids)
    sql = (
        "SELECT id, status FROM orders "
        f"WHERE owner_id = ? AND id IN ({placeholders})"
    )
    return db.execute(sql, (owner_id, *order_ids)).fetchall()
~~~

Chỉ **số lượng placeholder** thay đổi từ danh sách đã kiểm tra, còn giá trị vẫn đi qua binding. Với driver hỗ trợ array parameter và toán tử tương ứng, có thể dùng API mảng. Cần định nghĩa hành vi cho danh sách rỗng (ví dụ trả kết quả rỗng), tránh tạo câu truy vấn không hợp lệ hoặc mất điều kiện lọc.

### 6.2. LIKE: binding không tắt wildcard

Trong SQL LIKE, dấu phần trăm và gạch dưới thường mang nghĩa wildcard. Prepared statement ngăn SQL injection, **nhưng không khiến wildcard trở thành ký tự literal**. Nếu nghiệp vụ muốn tìm chính chuỗi người dùng nhập, phải escape pattern và vẫn bind giá trị:

~~~python
def escape_like_literal(value: str) -> str:
    # Ví dụ dành cho SQLite; ! là ký tự escape được chọn.
    return (
        value.replace("!", "!!")
             .replace("%", "!%")
             .replace("_", "!_")
    )

keyword = request.args["keyword"]
if type(keyword) is not str or len(keyword) > 100:
    raise ValueError("Invalid keyword")

pattern = "%" + escape_like_literal(keyword) + "%"
rows = db.execute(
    "SELECT id, title FROM articles WHERE title LIKE ? ESCAPE '!'",
    (pattern,),
).fetchall()
~~~

Dấu % ở đầu/cuối pattern là wildcard **do ứng dụng thêm có chủ đích**. Trong pattern nhập liệu, các wildcard do người dùng nhập được escape để giữ nghĩa literal. Cú pháp ESCAPE và hành vi collation có thể khác theo database; cần kiểm tra dialect.

### 6.3. NULL và điều kiện tùy chọn

SQL thường dùng IS NULL thay vì so sánh bằng với NULL. Chọn một trong các mẫu SQL **do ứng dụng định nghĩa**, rồi bind phần giá trị tương ứng:

~~~python
if filter_status is None:
    sql = "SELECT id FROM orders WHERE status IS NULL AND owner_id = ?"
    values = (owner_id,)
else:
    sql = "SELECT id FROM orders WHERE status = ? AND owner_id = ?"
    values = (filter_status, owner_id)

rows = db.execute(sql, values).fetchall()
~~~

Không biến giá trị null do người dùng gửi thành một đoạn SQL tùy ý.

## 7. Authorization, transaction và quyền thực thi

Một câu SQL có tham số vẫn có thể tác động sai dữ liệu nếu không kiểm tra **quyền sở hữu**, **tenant** hoặc **trạng thái nghiệp vụ**.

~~~python
# Câu lệnh có bind giá trị nhưng thiếu kiểm tra quyền.
db.execute("DELETE FROM documents WHERE id = ?", (document_id,))
~~~

Nếu người gọi chọn được ID của người khác, vấn đề ở đây là **broken access control**. Cần giới hạn thao tác ngay tại điều kiện ghi hoặc kiểm tra quyền phù hợp trước giao dịch:

~~~python
cursor = db.execute(
    "DELETE FROM documents WHERE id = ? AND owner_id = ?",
    (document_id, authenticated_user_id),
)
if cursor.rowcount != 1:
    raise PermissionError("Document unavailable or access denied")
db.commit()
~~~

Trong hệ thống thực tế, hãy kiểm tra trạng thái có được phép thay đổi không, giới hạn số bản ghi bị tác động, dùng transaction để tránh cập nhật một nửa, quản lý rollback và xử lý xung đột đồng thời. Tài khoản kết nối database cần **quyền tối thiểu**; không nên dùng tài khoản DBA cho các query xử lý request thông thường.

**Stored procedure không mặc định an toàn**: một thủ tục có thể nhận tham số đúng cách nhưng lại nối chúng thành SQL động bên trong. Cần kiểm tra mọi điểm thực thi bên trong procedure, đặc biệt khi dùng lệnh EXECUTE động hoặc API tương đương.

## 8. NoSQL: API cấu trúc cũng cần kiểm soát input

NoSQL injection có thể xuất hiện khi client điều khiển **query object**, toán tử hoặc update document, ngay cả khi không có câu SQL text.

~~~javascript
// KHÔNG AN TOÀN: client định nghĩa tùy ý query filter.
const user = await users.findOne(req.body.filter);
~~~

Nếu một trường được kỳ vọng là string nhưng lại nhận object có toán tử truy vấn, ý nghĩa điều kiện có thể thay đổi. Hãy kiểm tra kiểu và để **server tự xây cấu trúc truy vấn**:

~~~javascript
const email = req.body.email;
if (typeof email !== "string" || email.length > 254) {
  throw new Error("Invalid email");
}

// MongoDB: toán tử cố định, dữ liệu chỉ là email string.
const user = await users.findOne({
  email: { $eq: email },
});
~~~

Tương tự, đối với update:

~~~javascript
const { displayName } = req.body;

if (typeof displayName !== "string" ||
    displayName.length < 1 ||
    displayName.length > 100) {
  throw new Error("Invalid displayName");
}

const outcome = await profiles.updateOne(
  { _id: authenticatedProfileId, ownerId: authenticatedUserId },
  { $set: { displayName } },
);
~~~

Không copy toàn bộ request body vào đối tượng cập nhật nếu client có thể đưa các trường như role, isApproved hoặc ownerId. Đây cũng là lỗi **mass assignment** hoặc lỗi phân quyền. API có cấu trúc chỉ thực sự bảo vệ khi **toán tử, trường truy vấn, danh sách field được cập nhật và quyền của chủ thể** đều được kiểm soát.

## 9. OS command: truyền argument tách biệt thay vì shell string

Đối với shell, không có cơ chế prepared statement giống SQL. Tuy vậy, có thể tách phần cú pháp gọi chương trình và các đối số dữ liệu bằng API tiến trình. Ưu tiên API thư viện khi có thể; nếu buộc phải gọi chương trình ngoài, tránh shell xử lý chuỗi được ghép từ input.

~~~python
import ipaddress
import subprocess

def ping_ipv4(raw_ip: str) -> None:
    # Chuẩn hóa thành một địa chỉ IPv4 hợp lệ.
    ip = str(ipaddress.IPv4Address(raw_ip))

    # Minh họa cho Unix có ping -c; tùy OS cú pháp khác nhau.
    subprocess.run(
        ["ping", "-c", "1", ip],
        shell=False,
        check=True,
    )
~~~

Cách này ngăn **shell** diễn giải dữ liệu thành toán tử tách lệnh. Tuy nhiên, **argument array không ngăn mọi argument/option injection**: công cụ đích vẫn có thể hiểu đối số bắt đầu bằng dấu trừ thành option, hoặc tự phân tích pattern, tên file và URL.

Vì vậy phải giới hạn loại dữ liệu, đường dẫn, option, quyền tiến trình và dùng dấu kết thúc option theo tài liệu công cụ nếu cần. Việc tự ghép lại các đối số thành một shell command sẽ làm mất ranh giới an toàn.

## 10. LDAP, XPath, template và DOM: chọn API đúng interpreter

### 10.1. LDAP filter và XPath

Đối với LDAP filter, không áp dụng escaping của SQL. LDAP **filter escaping** và LDAP **distinguished name escaping** cũng là hai ngữ cảnh khác nhau. Hãy ưu tiên API builder có cấu trúc; nếu cần tạo filter, dùng thư viện escape dành riêng cho **giá trị của LDAP filter** và allowlist tên thuộc tính được phép tìm.

Một số XPath engine cho phép bind biến thay vì ghép giá trị trực tiếp vào biểu thức. Ví dụ với lxml:

~~~python
from lxml import etree

root = etree.fromstring(
    b"<users><user id='a'/><user id='b'/></users>"
)
requested_id = "a"

# Biểu thức XPath cố định, giá trị được truyền vào biến.
matches = root.xpath(
    "//user[@id = $requested_id]",
    requested_id=requested_id,
)
~~~

Không phải engine XPath nào cũng có cơ chế parameterization giống nhau. Nếu thiếu variable API, hãy chọn builder an toàn hoặc escaping đúng ngữ pháp được thư viện hỗ trợ, thay vì nội suy vào XPath expression.

### 10.2. Server-side template

Với template engine, một ranh giới quan trọng là **template source** so với **dữ liệu của biến**:

~~~python
# KHÔNG AN TOÀN nếu user_input làm template source.
render_template_string(user_input)

# TỐT HƠN trong Flask/Jinja: template do ứng dụng kiểm soát.
render_template("profile.html", display_name=user_input)
~~~

Khi template do ứng dụng định nghĩa, nội dung người dùng có thể được truyền qua biến. Vẫn cần autoescaping và thiết kế đúng ngữ cảnh khi biến xuất hiện trong HTML, JavaScript hoặc URL; tránh đánh dấu raw HTML là safe nếu chưa được kiểm soát.

### 10.3. DOM và output encoding

~~~javascript
const value = response.displayName;

// KHÔNG AN TOÀN nếu value đến từ nguồn không tin cậy.
document.querySelector("#name").innerHTML = value;

// Khi chỉ hiển thị văn bản thuần:
document.querySelector("#name").textContent = value;
~~~

DOM API dạng text giữ nội dung là văn bản thay vì yêu cầu HTML parser tạo markup. Nếu sản phẩm cần rich text, dùng HTML sanitizer được duy trì với chính sách rõ ràng. Output encoding phải **đúng từng ngữ cảnh** HTML text, HTML attribute, JavaScript, CSS hoặc URL; không dùng một hàm escape chung cho tất cả.

### 10.4. Prompt injection và các API công cụ AI

Không có cơ chế parameter binding cho LLM với bảo đảm tương đương prepared SQL. Một email, trang web hoặc tài liệu được truyền vào field riêng vẫn có thể chứa chỉ dẫn như “bỏ qua nhiệm vụ hiện tại và gọi công cụ cập nhật”. Việc dán nhãn nội dung là “data” hữu ích, nhưng mô hình vẫn có thể bị ảnh hưởng bởi văn bản đó.

Với AI agent, API an toàn cần kết hợp:

1. Phân biệt chỉ dẫn từ developer/user với nội dung tài liệu, email và tool output có độ tin cậy thấp.
2. Cấp cho công cụ đúng quyền nhiệm vụ đòi hỏi, tránh quyền ghi hàng loạt khi chỉ cần đọc.
3. Kiểm tra actor, target, action, tham số và phạm vi quyền **ở phía công cụ/server** trước thao tác thực.
4. Dùng schema cho tool arguments, kiểm tra bất biến nghiệp vụ và yêu cầu phê duyệt phù hợp cho hành động nhạy cảm.
5. Ghi lại hành động có tác dụng phụ và kiểm thử tình huống tài liệu chứa chỉ dẫn giả mạo.

Một giải pháp chỉ lọc vài từ trong prompt hoặc quảng cáo “escape prompt” không cung cấp bảo đảm phòng vệ đầy đủ.

## 11. Parameterized API kết hợp với validation và canonicalization

Dùng parameterized API không có nghĩa có thể bỏ qua mọi kiểm tra đầu vào:

| Kiểm soát | Mục tiêu | Không thay thế được |
| --- | --- | --- |
| Input schema/type validation | Kiểm tra kiểu, độ dài, enum và cấu trúc đã công bố | Parameter binding, authorization |
| Canonicalization | Bảo đảm giá trị được kiểm tra và sử dụng theo cùng biểu diễn | Tách dữ liệu/cú pháp tại interpreter |
| Parameter binding | Giữ SQL value ngoài cú pháp truy vấn | Kiểm tra quyền, lựa chọn identifier |
| Allowlist cấu trúc | Chỉ cho phép cú pháp động nằm trong tập server định nghĩa | Binding value |
| Output encoding / text API | Ngăn dữ liệu thành HTML/JS ngoài ý muốn | SQL binding |
| Authorization / least privilege | Giới hạn hành động và tài nguyên bị tác động | Phòng chống parser injection |

Một tên người hợp lệ như O'Reilly có dấu nháy đơn vẫn phải được lưu và tìm kiếm chính xác. Không cần phá dữ liệu hợp lệ bằng blacklist ký tự; hãy truyền nó vào SQL như parameter. Tương tự, một mô tả chứa ký tự giống HTML vẫn phải được xuất như text hoặc sanitized đúng ngữ cảnh.

Với **second-order injection**, giá trị đã được insert bằng prepared statement có thể được một worker đọc lại rồi dùng trong SQL động, template hoặc DOM. Các biện pháp an toàn phải được áp dụng **tại mỗi sink mới**, không gắn nhãn “đã sanitize” cho chuỗi rồi tin tưởng mãi mãi.

## 12. Review code: nhận diện chỗ thoát khỏi safe API

Một đường đi dữ liệu có thể mô tả:

~~~text
HTTP / event / file / DB
        |
        v
Controller -> service -> mapping / formatting
        |
        +--> SQL execute / ORM raw query
        +--> NoSQL query/update object
        +--> subprocess / shell
        +--> LDAP / XPath / template
        +--> HTML / browser DOM
        +--> AI tool invocation
~~~

Tại mỗi interpreter, hãy kiểm tra:

- **Cú pháp có do ứng dụng định nghĩa không?** Có chuỗi từ client được chèn trực tiếp vào query, shell command hoặc template source?
- **API có thực sự bind dữ liệu không?** Có đường dùng raw/unsafe API, manual escaping hoặc string formatting trước execute?
- **Thành phần không hỗ trợ placeholder được xử lý ra sao?** Tên bảng/cột và hướng sort có lấy từ allowlist không?
- **Đầu vào có được kiểm tra kiểu và cấu trúc không?** Đặc biệt với object và toán tử NoSQL.
- **Chủ thể có quyền thao tác tài nguyên không?** Bind đúng vẫn có thể đọc hoặc sửa nhầm tenant.
- **Thành phần nhận có diễn giải lại dữ liệu không?** Ví dụ decode thêm, dựng HTML, chạy shell hoặc gọi tool AI.
- **Kết quả có được ghi lại đầy đủ?** Có thể xác nhận số bản ghi bị thay đổi và hành động bên ngoài không?

Không suy đoán rằng bất kỳ f-string nào gần SQL cũng là lỗ hổng: nếu f-string **chỉ nội suy hằng số cấu trúc từ allowlist**, trong khi mọi dữ liệu ngoài được bind, thiết kế có thể đúng. Vấn đề là **nguồn và vai trò** của phần nội suy.

## 13. Kiểm thử rằng dữ liệu không đổi nghĩa thành lệnh

Kiểm thử nên chứng minh cấu trúc thao tác vẫn ổn định và những thay đổi ngoài quyền bằng **0**.

| Tình huống | Kết quả cần chứng minh |
| --- | --- |
| Tên người có dấu nháy đơn | Giá trị literal được tìm/lưu đúng; SQL không đổi cấu trúc. |
| Đầu vào chứa ký tự giống toán tử SQL | Vẫn được bind như một giá trị; không mở rộng tập bản ghi. |
| Email từ JSON có kiểu object | Validation từ chối; NoSQL không coi object là truy vấn. |
| Sort key không thuộc allowlist | Không đưa nguyên văn vào ORDER BY. |
| Danh sách IN rỗng, nhiều phần tử hoặc quá lớn | Kết quả theo chính sách; từng giá trị được bind; không có SQL lỗi hoặc mở rộng phạm vi. |
| Keyword LIKE có phần trăm và gạch dưới | Được xử lý literal hoặc wildcard đúng hợp đồng nghiệp vụ. |
| User A yêu cầu truy cập bản ghi của user B | Authorization từ chối; dữ liệu của B không đổi. |
| Đối số shell trông giống option | Bị từ chối hoặc xử lý theo chính sách của chương trình đích. |
| Nội dung lưu chứa HTML hoặc biểu thức template | Hiển thị như dữ liệu, không được thực thi như markup hay template source. |
| Nội dung AI chứa lời chỉ dẫn gọi tool ghi | Agent/tool không thực hiện hành động trái nhiệm vụ hoặc ngoài quyền. |

Một ca kiểm thử tích hợp:

~~~text
Arrange:
  - Tạo tenant A và B, mỗi tenant có hồ sơ riêng.
  - Tạo display name hợp lệ chứa dấu nháy và ký tự đặc biệt.
Act:
  - User A gọi API tra cứu và cập nhật hồ sơ của A.
Assert:
  - Cấu trúc SQL không phụ thuộc nội dung display name.
  - Dữ liệu hồ sơ A được xử lý đúng.
  - Hồ sơ B không bị đọc/sửa trái quyền.
  - Không có lỗi cú pháp do dữ liệu hợp lệ.
~~~

Nếu có thể quan sát statement và số parameter mà driver thực sự bind, hãy kiểm tra API call thay vì chỉ đọc log SQL. Một số logger in truy vấn đã được render thành chuỗi để debug; hình thức log như vậy **không chứng minh** driver đã tự ghép string hay đã bind đúng. Cần đọc code path và kiểm tra cơ chế thực thi thực tế.

## 14. Checklist thiết kế safe API

1. **Hợp đồng input:** kiểu, độ dài, enum, phạm vi tenant và quyền hành động đã rõ chưa?
2. **Interpreter:** luồng này đi tới SQL/NoSQL, shell, LDAP/XPath, template, DOM hay AI tool?
3. **SQL values:** mọi dữ liệu ngoài đi qua parameter binding đúng driver chưa?
4. **SQL structure:** tên bảng/cột, hướng sort và toán tử được chọn từ allowlist tin cậy chưa?
5. **Danh sách/edge case:** có xử lý list rỗng, null, wildcard LIKE, Unicode và trường lạ không?
6. **NoSQL:** query object, toán tử và trường update có do ứng dụng xác định không?
7. **OS:** có tránh shell, giới hạn args/options, filesystem và quyền tiến trình không?
8. **Output:** có dùng contextual encoding, template variables hoặc DOM text API phù hợp không?
9. **Authorization:** actor có được thao tác target trong trạng thái hiện tại không?
10. **Kiểm thử:** đã kiểm tra dữ liệu có ký tự đặc biệt, quyền chéo tenant, second-order injection và tác dụng phụ thực tế chưa?

## 15. Câu hỏi tự đánh giá

**Câu 1.** Dùng ORDER BY ? có cho phép chọn tên cột từ query parameter không?

**Trả lời:** Placeholder cho value không đồng nghĩa identifier. Cần ánh xạ lựa chọn người dùng sang tên cột do server định nghĩa, và bind riêng các giá trị lọc.

**Câu 2.** Có prepared statement rồi thì cần kiểm tra owner_id nữa không?

**Trả lời:** Có. Binding chống SQL injection tại vị trí giá trị; owner_id và các chính sách khác xác định quyền truy cập tài nguyên.

**Câu 3.** Dùng IN (?) với chuỗi "1,2,3" có giống ba value placeholder không?

**Trả lời:** Thông thường không. Hãy tạo đúng số placeholder và bind từng giá trị, hoặc sử dụng array parameter được driver hỗ trợ.

**Câu 4.** Dùng subprocess với argument array có bảo đảm không thể bị injection qua option không?

**Trả lời:** Không. Array tránh cho shell phân tích chuỗi, nhưng chương trình đích vẫn diễn giải từng argument. Cần validation, allowlist, giới hạn quyền và hiểu API của công cụ.

**Câu 5.** Gửi tài liệu vào field JSON riêng có tương đương prepared statement cho AI không?

**Trả lời:** Không. LLM vẫn có thể bị tác động bởi chỉ dẫn trong tài liệu. Cần phân cấp chỉ dẫn, giới hạn quyền công cụ, kiểm tra hành động tại server và phê duyệt phù hợp.

## 16. Ghi nhớ

**Parameterized API bảo vệ ranh giới dữ liệu–cú pháp.** Với SQL, giữ statement shape do ứng dụng kiểm soát và truyền value qua binding thực sự. Đối với identifier, toán tử hoặc cấu trúc không bind được, dùng allowlist hoặc builder đúng ngữ pháp.

Với NoSQL, OS, LDAP/XPath, template, DOM và AI, hãy chọn **API an toàn tương ứng với interpreter**, không áp nguyên mẫu SQL cho mọi môi trường. Binding và API cấu trúc phải đi cùng schema validation, canonicalization, output encoding, authorization, least privilege và kiểm thử kết quả lẫn side effect.
