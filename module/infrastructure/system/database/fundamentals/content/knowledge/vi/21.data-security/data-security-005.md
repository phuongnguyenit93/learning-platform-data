# SQL injection và vai trò của truy vấn có tham số

> **Chương:** Bảo mật dữ liệu  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Một trang đăng nhập nhận tên người dùng và mật khẩu rồi truy vấn bảng tài khoản. Nếu ứng dụng ghép trực tiếp dữ liệu người dùng vào chuỗi SQL, một giá trị được nhập có thể làm thay đổi cấu trúc câu lệnh. Khi đó, cơ sở dữ liệu có thể diễn giải một phần đầu vào như cú pháp SQL thay vì chỉ coi đó là dữ liệu. Lỗ hổng này được gọi là **SQL injection (chèn mã SQL)**.

Biện pháp cốt lõi là **truy vấn có tham số (parameterized query)**: viết câu SQL với các vị trí tham số, sau đó truyền giá trị qua API của driver/DBMS. Hệ quản trị xử lý phần câu lệnh và phần dữ liệu theo ranh giới riêng, nên nội dung của một tham số không thể tự biến thành toán tử, mệnh đề hay câu lệnh SQL mới.

Bài học giải thích cách SQL injection phát sinh, tác động của nó, cách dùng truy vấn có tham số trong các môi trường phổ biến và những trường hợp cần xử lý riêng như tên bảng, tên cột, thứ tự sắp xếp và câu SQL động. Nội dung thuộc mô-đun **DATABASE_FUNDAMENTALS**, kết nối với SQL, hệ quản trị cơ sở dữ liệu, khóa và ràng buộc, giao dịch, quyền truy cập và vận hành dữ liệu an toàn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích SQL injection và nhận diện nguyên nhân khi ứng dụng ghép dữ liệu đầu vào vào câu SQL.
2. Phân tích một ví dụ truy vấn đăng nhập dễ bị chèn mã và mô tả vì sao cấu trúc câu lệnh bị thay đổi.
3. Sử dụng truy vấn có tham số để truyền giá trị an toàn qua driver.
4. Phân biệt tham số giá trị với tên bảng, tên cột, toán tử và từ khóa SQL.
5. Xây dựng allowlist cho những phần SQL động không thể truyền như tham số.
6. Nhận diện rủi ro trong ORM, stored procedure, truy vấn tìm kiếm và danh sách giá trị.
7. Kết hợp parameterization với kiểm tra đầu vào, quyền tối thiểu, xử lý lỗi và ghi log an toàn.
8. Kiểm thử có kiểm soát để xác minh đầu vào không thể thay đổi cấu trúc truy vấn.
9. Nhận biết khác biệt cú pháp placeholder giữa một số DBMS và driver.

## 1. SQL injection là gì?

### 1.1. Câu SQL có hai phần cần giữ tách biệt

Một truy vấn thường có:

- **Cấu trúc SQL:** từ khóa, toán tử, tên đối tượng, điều kiện và cách kết hợp dữ liệu.
- **Giá trị dữ liệu:** tên đăng nhập, mã đơn hàng, từ khóa tìm kiếm, ngày tháng hoặc các giá trị do ứng dụng cung cấp.

Ví dụ:

```sql
SELECT student_id, full_name
FROM students
WHERE student_code = 'HV001';
```

Trong ví dụ, `SELECT`, `FROM`, `WHERE` là cấu trúc. `HV001` là giá trị cần so sánh.

Khi ứng dụng ghép đầu vào vào chuỗi SQL, ranh giới này có thể bị phá vỡ. Một đầu vào có chứa dấu nháy, toán tử hoặc cú pháp đặc biệt có thể khiến DBMS phân tích câu lệnh theo cách khác với dự định của lập trình viên.

### 1.2. Ví dụ đăng nhập dễ bị tấn công

Giả sử ứng dụng tạo câu lệnh bằng cách nối chuỗi:

```text
username = input_from_form
sql = "SELECT user_id FROM app_users WHERE username = '" + username + "'"
```

Đây là **mã giả minh họa cách làm không an toàn**, không phải mẫu triển khai nên dùng. Nếu đầu vào bình thường là `an.nguyen`, câu SQL dự kiến có dạng:

```sql
SELECT user_id
FROM app_users
WHERE username = 'an.nguyen';
```

Nhưng nếu người dùng nhập một chuỗi chứa dấu nháy và biểu thức logic, phần đầu vào có thể thoát khỏi chuỗi ký tự mà lập trình viên dự định. Ví dụ kiểm thử trong môi trường học tập:

```text
' OR '1'='1' --
```

Nếu ghép trực tiếp, câu lệnh có thể trở thành:

```sql
SELECT user_id
FROM app_users
WHERE username = '' OR '1'='1' --';
```

Trong những DBMS hỗ trợ cú pháp comment như ví dụ này, phần sau dấu comment bị bỏ qua khi phân tích. Biểu thức `'1'='1'` luôn đúng, nên điều kiện có thể trả về nhiều tài khoản thay vì chỉ tài khoản được yêu cầu.

**Điểm quan trọng:** đầu vào không an toàn đã làm thay đổi cấu trúc câu SQL. Đây không đơn thuần là việc người dùng nhập một tên đăng nhập lạ.

### 1.3. Vì sao lọc dấu nháy không phải giải pháp cốt lõi?

Một số cách xử lý sai thường gặp:

- Xóa tất cả dấu nháy đơn khỏi đầu vào.
- Thay dấu nháy bằng một chuỗi khác theo cách tự viết.
- Chặn vài từ khóa như `SELECT`, `UNION` hoặc `DROP`.
- Chỉ kiểm tra đầu vào có chứa dấu chấm phẩy hay không.
- Dựa vào một biểu thức chính quy để nhận diện mọi cú pháp SQL nguy hiểm.

Các cách này dễ bỏ sót biến thể cú pháp, encoding, comment, hàm, kiểu dữ liệu và khác biệt giữa DBMS. Chúng cũng có thể làm hỏng dữ liệu hợp lệ như tên người hoặc nội dung tìm kiếm có dấu nháy.

**Giải pháp chính là parameterization**, không phải tự viết bộ lọc cú pháp SQL.

## 2. SQL injection có thể gây ra điều gì?

Mức độ tác động phụ thuộc quyền của tài khoản kết nối, cấu trúc truy vấn, cấu hình DBMS và dữ liệu mà ứng dụng có thể truy cập.

### 2.1. Đọc dữ liệu ngoài phạm vi dự định

Kẻ tấn công có thể làm điều kiện truy vấn rộng hơn, truy xuất hàng không thuộc người dùng hiện tại hoặc kết hợp dữ liệu từ bảng khác nếu câu SQL và quyền cho phép.

Ví dụ một ứng dụng chỉ định hiển thị hồ sơ của người dùng hiện tại. Nếu điều kiện lọc bị thay đổi, dữ liệu của tài khoản khác có thể bị trả về.

### 2.2. Vượt qua kiểm tra xác thực hoặc phân quyền

Nếu truy vấn đăng nhập được ghép chuỗi không an toàn, biểu thức logic có thể làm điều kiện xác thực sai lệch. Một lỗi tương tự trong truy vấn phân quyền có thể làm ứng dụng truy cập bản ghi ngoài phạm vi của người dùng.

Không được coi việc ẩn nút trên giao diện là cơ chế phân quyền. Máy chủ phải kiểm tra quyền và phạm vi bản ghi cho từng yêu cầu.

### 2.3. Sửa hoặc xóa dữ liệu

Nếu một đường truy vấn có quyền ghi và cho phép đầu vào ảnh hưởng cấu trúc SQL, hậu quả có thể bao gồm cập nhật sai hàng, sửa trạng thái hoặc xóa dữ liệu. Khả năng chạy nhiều câu lệnh trong một lần gọi phụ thuộc DBMS, driver và cấu hình; không nên giả định mọi môi trường đều hỗ trợ hoặc đều ngăn điều đó.

### 2.4. Làm gián đoạn dịch vụ

Truy vấn bị thao túng có thể gây quét dữ liệu lớn, truy vấn tốn tài nguyên hoặc tạo lỗi lặp lại. Điều này có thể làm tăng CPU, I/O, số kết nối và độ trễ của ứng dụng.

### 2.5. Rò rỉ thông tin qua lỗi

Thông báo lỗi SQL chi tiết có thể tiết lộ:

- Tên bảng, cột hoặc schema.
- Loại DBMS và phiên bản.
- Cấu trúc truy vấn.
- Đường dẫn, tên đối tượng hoặc chi tiết triển khai.
- Giá trị đầu vào và dữ liệu nhạy cảm nếu ứng dụng ghi log thiếu kiểm soát.

Ứng dụng nên trả thông báo chung, có mã tương quan để hỗ trợ tra cứu. Chi tiết kỹ thuật cần được ghi ở nơi có kiểm soát truy cập và chính sách bảo vệ dữ liệu.

## 3. Các dạng SQL injection thường gặp

Các tên gọi dưới đây mô tả cách lỗ hổng được quan sát hoặc khai thác. Một ứng dụng có thể gặp nhiều dạng cùng lúc.

| Dạng | Đặc điểm | Dấu hiệu có thể quan sát |
|---|---|---|
| **In-band** | Kết quả được trả qua cùng kênh mà ứng dụng dùng để gửi truy vấn | Nội dung truy vấn hoặc dữ liệu ngoài dự định xuất hiện trong phản hồi |
| **Error-based** | Dựa vào lỗi DBMS để suy ra cấu trúc hoặc thông tin | Phản hồi thay đổi khi đầu vào gây lỗi phân tích/kiểu |
| **UNION-based** | Làm truy vấn kết hợp kết quả từ một nguồn khác nếu cấu trúc cho phép | Số cột/kiểu dữ liệu không khớp hoặc dữ liệu ngoài dự định xuất hiện |
| **Boolean-based blind** | Suy luận dựa trên khác biệt phản hồi khi điều kiện đúng/sai | Trang, số hàng hoặc trạng thái phản hồi thay đổi |
| **Time-based blind** | Suy luận từ khác biệt thời gian phản hồi | Độ trễ bất thường phụ thuộc điều kiện đầu vào |
| **Second-order** | Đầu vào được lưu trước rồi được ghép vào SQL không an toàn ở bước xử lý sau | Lỗ hổng xuất hiện trong tác vụ nền, báo cáo hoặc thao tác quản trị |

Không cần biết cách tạo payload phức tạp để phòng vệ. Điều quan trọng là hiểu **mọi vị trí dữ liệu không tin cậy được ghép vào cấu trúc SQL đều có nguy cơ**, kể cả dữ liệu đã được lưu trong database từ trước.

### 3.1. Second-order injection

Một giá trị có thể được lưu an toàn bằng truy vấn có tham số, nhưng một tác vụ khác sau đó đọc giá trị ấy rồi nối vào câu SQL động. Nếu tác vụ thứ hai không parameterize đúng, lỗ hổng vẫn tồn tại.

Vì vậy, không nên đánh dấu một trường dữ liệu là “đáng tin” chỉ vì nó đã nằm trong database. Dữ liệu có thể đến từ người dùng, import, tích hợp hoặc hệ thống cũ.

### 3.2. Stored procedure không tự động an toàn

Stored procedure có thể an toàn khi dùng tham số và API thực thi phù hợp. Nhưng nếu procedure nối chuỗi đầu vào thành SQL động rồi thực thi, nó vẫn có thể bị SQL injection.

**Tên gọi stored procedure không phải bằng chứng an toàn.** Phải xem cách tạo và thực thi SQL bên trong.

## 4. Truy vấn có tham số hoạt động như thế nào?

### 4.1. Viết cấu trúc trước, truyền giá trị riêng

Thay vì tạo một chuỗi SQL hoàn chỉnh bằng cách nối dữ liệu, ứng dụng gửi:

1. Câu SQL có vị trí tham số.
2. Danh sách giá trị tương ứng với từng vị trí.

DBMS hoặc driver xử lý các giá trị theo kiểu dữ liệu của tham số. Dữ liệu không được phân tích như phần cú pháp SQL của câu lệnh.

Ví dụ khái niệm:

```sql
SELECT student_id, full_name
FROM students
WHERE student_code = $1;
```

Ứng dụng truyền giá trị `HV001` cho tham số thứ nhất. Nếu giá trị là một chuỗi trông giống cú pháp SQL, nó vẫn được xử lý như **một giá trị chuỗi**, không trở thành điều kiện mới.

### 4.2. Cách hiểu bằng sơ đồ

```mermaid
flowchart TD
    A["Ứng dụng nhận đầu vào"]
    B["SQL template\nWHERE username = $1"]
    C["Giá trị tham số\nchuỗi do người dùng nhập"]
    D["Driver / DBMS bind tham số"]
    E["Thực thi câu lệnh\nvới giá trị như dữ liệu"]
    F["Kết quả"]
    A --> B
    A --> C
    B --> D
    C --> D
    D --> E --> F
```

Câu SQL và giá trị được truyền riêng biệt. Đó là ranh giới giúp ngăn dữ liệu người dùng thay đổi cấu trúc câu lệnh.

### 4.3. Parameterization không phải tự escape chuỗi

Khi dùng đúng API, lập trình viên không cần tự thêm dấu nháy hoặc tự thay ký tự đặc biệt để tạo literal SQL. Driver chịu trách nhiệm truyền giá trị theo giao thức và quy tắc của nó.

Không viết:

```text
sql = "SELECT ... WHERE username = '" + escape(username) + "'"
```

Hãy viết truy vấn có placeholder và truyền giá trị qua tham số. Cách escape tự chế dễ sai theo encoding, kiểu dữ liệu, dấu nháy và DBMS.

### 4.4. Prepared statement và parameterized query

Các thuật ngữ có liên quan nhưng không phải lúc nào cũng đồng nghĩa tuyệt đối:

- **Parameterized query:** câu SQL dùng placeholder và nhận giá trị qua tham số.
- **Prepared statement:** đối tượng/cơ chế chuẩn bị câu lệnh rồi thực thi với tham số; có thể được driver hoặc máy chủ quản lý.
- **Server-side prepare:** DBMS chuẩn bị/giữ trạng thái câu lệnh ở phía máy chủ.
- **Client-side emulation:** một số driver có thể mô phỏng một phần cơ chế ở phía client tùy cấu hình.

Dù driver dùng cơ chế nào, ứng dụng phải sử dụng API binding được tài liệu driver hỗ trợ và tránh tự nối dữ liệu vào SQL. Không nên suy ra mọi lời gọi có tên “prepare” đều được triển khai giống nhau ở mọi sản phẩm.

## 5. Ví dụ truy vấn có tham số trong các môi trường phổ biến

Placeholder phụ thuộc driver và DBMS. **Không tự đổi ký hiệu placeholder theo cảm tính**; hãy theo tài liệu API đang sử dụng.

### 5.1. PostgreSQL với placeholder $1

Ví dụ SQL:

```sql
SELECT student_id, full_name
FROM students
WHERE student_code = $1;
```

Ví dụ với Node.js và driver pg:

```javascript
const result = await client.query(
  "SELECT student_id, full_name FROM students WHERE student_code = $1",
  [studentCode]
);
```

Tham số thứ nhất trong mảng được bind vào $1. Nếu studentCode chứa dấu nháy hoặc chuỗi giống cú pháp SQL, nó vẫn là giá trị của điều kiện.

### 5.2. Python với Psycopg

Với Psycopg, placeholder giá trị thường viết là %s:

```python
cur.execute(
    "SELECT student_id, full_name FROM students WHERE student_code = %s",
    (student_code,)
)
row = cur.fetchone()
```

Dấu phẩy trong tuple một phần tử tạo tuple đúng cách. Không dùng toán tử định dạng chuỗi Python hoặc f-string để nhúng giá trị vào SQL.

Ví dụ không an toàn:

```python
# KHÔNG DÙNG
sql = f"SELECT student_id FROM students WHERE student_code = '{student_code}'"
cur.execute(sql)
```

### 5.3. Python với SQLite

API sqlite3 trong Python dùng placeholder ?:

```python
cursor.execute(
    "SELECT student_id, full_name FROM students WHERE student_code = ?",
    (student_code,)
)
row = cursor.fetchone()
```

Giá trị được truyền ở đối số thứ hai. Không dùng phép nối chuỗi để tạo câu SQL.

### 5.4. Java JDBC

JDBC thường dùng placeholder ? và PreparedStatement:

```java
String sql =
    "SELECT student_id, full_name FROM students WHERE student_code = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, studentCode);

    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            long studentId = result.getLong("student_id");
            String fullName = result.getString("full_name");
        }
    }
}
```

Chỉ số tham số JDBC bắt đầu từ **1**. Dùng setString, setLong, setDate hoặc phương thức phù hợp với kiểu dữ liệu thay vì chuyển tất cả thành chuỗi.

### 5.5. SQL Server với tham số có tên

Với ADO.NET, có thể dùng tham số có tên:

```csharp
using (var command = new SqlCommand(
    "SELECT StudentId, FullName FROM dbo.Students WHERE StudentCode = @code",
    connection))
{
    command.Parameters.Add("@code", SqlDbType.NVarChar, 24).Value = studentCode;

    using (var reader = command.ExecuteReader())
    {
        while (reader.Read())
        {
            // Đọc kết quả.
        }
    }
}
```

Khai báo kiểu và độ dài tham số rõ ràng giúp tránh suy luận kiểu ngoài ý muốn và làm truy vấn dễ kiểm tra hơn.

### 5.6. So sánh placeholder

| Môi trường | Ví dụ placeholder | Cách truyền giá trị |
|---|---|---|
| PostgreSQL protocol/driver pg | $1, $2 | Mảng giá trị riêng |
| Psycopg | %s | Tuple/list tham số |
| Python sqlite3 | ? | Tuple/list tham số |
| Java JDBC | ? | setString, setLong... |
| SQL Server ADO.NET | @code | Parameters.Add(...) |
| MySQL Connector/J | ? | PreparedStatement |
| MySQL Connector/Python | %s hoặc placeholder theo driver | Tuple/dictionary tham số |

Ký hiệu không phải cú pháp chung của mọi SQL. Một câu SQL dùng %s cho Psycopg không thể mặc định chạy nguyên dạng trên JDBC.

## 6. Xây dựng luồng đăng nhập an toàn

Một truy vấn đăng nhập không nên ghép tên người dùng hoặc mật khẩu vào SQL. Cần tách riêng việc tìm tài khoản và xác minh mật khẩu.

### 6.1. Truy vấn tìm tài khoản

```sql
SELECT user_id, username, password_hash, account_status
FROM app_users
WHERE username = $1;
```

Ứng dụng bind username vào $1, sau đó kiểm tra trạng thái tài khoản và xác minh mật khẩu với hàm kiểm tra hash phù hợp.

Không nên lưu mật khẩu dạng văn bản thuần. Mật khẩu cần được băm bằng thuật toán chuyên dụng cho mật khẩu, có salt và tham số chi phí phù hợp. Parameterization bảo vệ cấu trúc SQL; nó **không thay thế** chính sách lưu và xác minh mật khẩu.

### 6.2. Tránh điều kiện xác thực ghép chuỗi

Một mẫu nguy hiểm là:

```text
SELECT user_id
FROM app_users
WHERE username = '<input username>'
  AND password = '<input password>';
```

Nếu hai đầu vào được nối trực tiếp, cả hai đều có thể ảnh hưởng cú pháp. Dùng tham số cho mọi giá trị và xác minh hash ở tầng ứng dụng hoặc theo thiết kế xác thực phù hợp.

### 6.3. Không chỉ dựa vào kết quả có hàng

Sau khi tìm tài khoản:

1. Kiểm tra tài khoản có tồn tại.
2. Kiểm tra trạng thái tài khoản.
3. Xác minh mật khẩu với hash đã lưu.
4. Kiểm tra chính sách khóa, MFA hoặc yêu cầu bổ sung nếu có.
5. Tạo phiên/token sau khi xác thực thành công.
6. Trả thông báo phù hợp, tránh tiết lộ quá nhiều về việc tên tài khoản có tồn tại hay không.

Parameterization xử lý nguy cơ injection ở câu truy vấn; toàn bộ quy trình xác thực còn cần các biện pháp bảo mật khác.

## 7. Tham số hóa nhiều giá trị và kiểu dữ liệu

### 7.1. Truy vấn nhiều điều kiện

Mỗi giá trị cần được bind riêng:

```sql
SELECT order_id, order_date, total_vnd
FROM orders
WHERE customer_id = $1
  AND status = $2
  AND order_date >= $3
ORDER BY order_date DESC;
```

Ứng dụng truyền lần lượt mã khách hàng, trạng thái và ngày bắt đầu. Tránh tạo một chuỗi điều kiện bằng cách nối đầu vào.

### 7.2. Danh sách giá trị trong mệnh đề IN

Một placeholder đại diện cho **một giá trị**, không tự mở rộng thành danh sách nhiều phần tử trong mọi driver.

Với PostgreSQL, có thể dùng mảng và toán tử ANY:

```sql
SELECT order_id, status
FROM orders
WHERE order_id = ANY($1);
```

Ứng dụng truyền một mảng kiểu phù hợp. Với driver khác, có thể cần tạo số lượng placeholder tương ứng với số phần tử, nhưng **các giá trị vẫn phải được bind riêng**. Chỉ số lượng placeholder được tạo từ cấu trúc chương trình, không được lấy một chuỗi đầu vào làm đoạn SQL.

Nếu danh sách rỗng, hãy xử lý rõ theo ý nghĩa nghiệp vụ thay vì tạo SQL không hợp lệ.

### 7.3. Kiểu dữ liệu nên được truyền đúng kiểu

Ví dụ tham số số nguyên, ngày và tiền:

```sql
SELECT order_id, total_vnd
FROM orders
WHERE customer_id = $1
  AND order_date >= $2
  AND total_vnd >= $3;
```

Truyền customer_id như số nguyên, order_date như kiểu ngày và total_vnd như kiểu số chính xác. Không cần biến tất cả thành chuỗi rồi yêu cầu DBMS tự chuyển đổi.

Binding đúng kiểu giúp truy vấn rõ ràng hơn và giảm lỗi chuyển kiểu, định dạng ngày, dấu thập phân hoặc múi giờ.

### 7.4. LIKE và ký tự đại diện

Parameterization ngăn giá trị làm thay đổi cú pháp SQL, nhưng % và _ vẫn là ký tự đại diện của LIKE. Đây là **ngữ nghĩa tìm kiếm**, không phải SQL injection.

Ví dụ tìm chuỗi bắt đầu bằng từ khóa:

```sql
SELECT student_id, full_name
FROM students
WHERE full_name LIKE $1;
```

Ứng dụng có thể truyền giá trị đã thêm % ở cuối nếu muốn tìm tiền tố. Nếu yêu cầu tìm đúng chuỗi literal và coi %/_ là ký tự thường, cần escape ký tự đại diện theo quy tắc LIKE của DBMS và khai báo ESCAPE phù hợp. Không nhầm escape wildcard với biện pháp chống injection.

## 8. Tên bảng, tên cột và ORDER BY: những phần không phải giá trị tham số

Đây là ngoại lệ quan trọng nhất khi thiết kế truy vấn động.

### 8.1. Placeholder dành cho giá trị, không dành cho tên đối tượng

Câu lệnh sau không có ý nghĩa như nhiều người mới học mong đợi:

```sql
SELECT *
FROM $1;
```

$1 không thể đại diện cho tên bảng trong cú pháp PostgreSQL thông thường. Tương tự, không thể dùng placeholder giá trị để thay tên cột, từ khóa ASC/DESC hoặc toán tử.

### 8.2. Dùng allowlist cho lựa chọn cấu trúc

Giả sử giao diện cho phép sắp xếp theo tên hoặc ngày tạo. Hãy ánh xạ lựa chọn bên ngoài sang một tập tên cột cố định:

```python
allowed_sort_columns = {
    "name": "full_name",
    "created": "created_at",
}

sort_key = request.args.get("sort", "created")
sort_column = allowed_sort_columns.get(sort_key)

if sort_column is None:
    raise ValueError("Unsupported sort field")

sql = (
    "SELECT student_id, full_name, created_at "
    "FROM students "
    f"ORDER BY {sort_column} DESC "
    "LIMIT %s"
)
cursor.execute(sql, (page_size,))
```

Trong ví dụ, sort_column chỉ có thể nhận một trong hai chuỗi do chương trình định nghĩa. page_size vẫn được bind như giá trị. Không nối trực tiếp chuỗi sort do người dùng gửi vào câu SQL.

### 8.3. Hướng sắp xếp cũng cần allowlist

Không dùng đầu vào tùy ý cho ASC/DESC. Có thể ánh xạ:

```python
allowed_directions = {
    "asc": "ASC",
    "desc": "DESC",
}

direction_key = request.args.get("direction", "desc").lower()
direction = allowed_directions.get(direction_key)

if direction is None:
    raise ValueError("Unsupported sort direction")
```

Sau khi xác minh bằng allowlist, cấu trúc có thể được ghép từ hằng số do chương trình kiểm soát. Các giá trị lọc vẫn cần bind.

### 8.4. Khi thật sự cần tên đối tượng động

Nếu nghiệp vụ yêu cầu chọn bảng hoặc schema động, cần:

1. Chỉ cho phép các tên nằm trong danh sách được ứng dụng quản lý.
2. Xác minh quyền truy cập đối tượng.
3. Dùng hàm quote identifier của driver/DBMS nếu cần ghép tên đã được xác minh.
4. Không xem việc quote identifier là thay thế allowlist.
5. Giữ giá trị lọc ở tham số riêng.

Quote identifier bảo vệ cú pháp tên đối tượng theo quy tắc DBMS; allowlist giới hạn **đối tượng mà người dùng được phép chọn**. Hai mục đích khác nhau.

## 9. ORM, query builder và raw SQL

ORM giúp ánh xạ bảng sang đối tượng và thường cung cấp API tham số hóa. Nhưng dùng ORM không tự động đảm bảo mọi truy vấn đều an toàn.

### 9.1. API lọc có tham số

Ví dụ một ORM có API biểu thức:

```text
Student.query.filter(Student.student_code == student_code)
```

Đây là dạng API có thể sinh điều kiện với tham số. Cần kiểm tra ORM và phiên bản cụ thể, nhưng cách xây dựng biểu thức có cấu trúc thường an toàn hơn nối chuỗi SQL.

### 9.2. Raw SQL vẫn có thể nguy hiểm trong ORM

Một đoạn như:

```text
sql = f"SELECT * FROM students WHERE student_code = '{student_code}'"
db.execute(sql)
```

vẫn là nối chuỗi không an toàn dù được gửi qua ORM. Dùng API bind parameter của ORM hoặc driver.

### 9.3. Query builder không thay thế kiểm tra cấu trúc động

Query builder có thể giúp tạo SQL bằng API có cấu trúc. Tuy nhiên, nếu ứng dụng truyền chuỗi không tin cậy vào một API raw expression, literal SQL hoặc tên đối tượng không được kiểm soát, lỗ hổng vẫn có thể xuất hiện.

Hãy xác định rõ API nào nhận **giá trị**, API nào nhận **biểu thức SQL**, và API nào nhận **identifier**.

## 10. Stored procedure và SQL động

Stored procedure có thể đóng gói nghiệp vụ gần DBMS và kiểm soát quyền. Tuy nhiên, SQL động bên trong procedure cần được parameterize.

### 10.1. SQL Server: dùng sp_executesql với tham số

Một ví dụ minh họa truyền giá trị riêng:

```sql
DECLARE @sql nvarchar(max) =
    N'SELECT StudentId, FullName
      FROM dbo.Students
      WHERE StudentCode = @code';

EXEC sys.sp_executesql
    @sql,
    N'@code nvarchar(24)',
    @code = @StudentCode;
```

Giá trị @StudentCode được truyền như tham số của câu SQL động. Tránh nối giá trị trực tiếp vào @sql.

### 10.2. PostgreSQL: EXECUTE ... USING

Trong PL/pgSQL, có thể dùng EXECUTE với USING để truyền giá trị:

```sql
DO $$
DECLARE
    v_code text := 'HV001';
    v_count bigint;
BEGIN
    EXECUTE
        'SELECT count(*) FROM students WHERE student_code = $1'
        INTO v_count
        USING v_code;

    RAISE NOTICE 'Matched rows: %', v_count;
END
$$;
```

USING bind giá trị cho placeholder trong câu lệnh động. Nếu cần tên bảng hoặc tên cột động, phải xử lý identifier riêng bằng cơ chế định dạng/quote phù hợp và allowlist.

### 10.3. Nguyên tắc kiểm tra procedure

- Xem mọi nơi nối chuỗi SQL.
- Kiểm tra tham số đầu vào có được bind hay chỉ chèn vào chuỗi.
- Kiểm tra tên bảng/cột động có allowlist.
- Xác định quyền thực thi và quyền chủ sở hữu.
- Kiểm tra lỗi có tiết lộ câu SQL hoặc dữ liệu nhạy cảm không.
- Kiểm thử cả nhánh thành công, lỗi và dữ liệu được lưu rồi dùng lại.

## 11. Phòng vệ nhiều lớp

Parameterized query là biện pháp chính chống SQL injection, nhưng một ứng dụng an toàn cần thêm nhiều lớp.

### 11.1. Kiểm tra đầu vào theo nghiệp vụ

Kiểm tra kiểu, độ dài, miền giá trị và định dạng:

- Mã học viên có độ dài hợp lệ.
- ID là số nguyên dương trong miền cho phép.
- Ngày bắt đầu không vượt ngày kết thúc theo quy tắc nghiệp vụ.
- Trạng thái thuộc tập giá trị đã định nghĩa.
- Danh sách sắp xếp thuộc allowlist.

Kiểm tra đầu vào giúp bảo vệ nghiệp vụ và chất lượng dữ liệu. Nó **không thay thế parameterization**, vì ngay cả chuỗi hợp lệ theo nghiệp vụ cũng phải được bind đúng cách.

### 11.2. Quyền tối thiểu cho tài khoản ứng dụng

Tài khoản kết nối của ứng dụng chỉ nên có quyền cần thiết:

- API đọc chỉ cần quyền đọc các bảng/view được phép.
- Dịch vụ ghi chỉ được thao tác trên schema và bảng cần thiết.
- Không dùng tài khoản superuser hoặc DBA cho kết nối ứng dụng thông thường.
- Tách tài khoản migration/quản trị khỏi tài khoản runtime.
- Hạn chế quyền tạo function, extension, schema hoặc thực thi tác vụ hệ thống nếu không cần.

Nếu một lỗ hổng xảy ra, quyền tối thiểu giúp giảm phạm vi tác động.

### 11.3. Xử lý lỗi an toàn

Ứng dụng nên:

- Trả lỗi chung, không hiển thị stack trace hoặc SQL nội bộ cho người dùng.
- Ghi mã lỗi, request ID và ngữ cảnh tối thiểu để điều tra.
- Không ghi mật khẩu, token, chuỗi kết nối hoặc dữ liệu nhạy cảm vào log.
- Phân loại lỗi xác thực, lỗi dữ liệu và lỗi hệ thống.
- Không tiếp tục transaction lỗi như thể câu lệnh trước thành công.

### 11.4. Bảo vệ ở lớp dữ liệu

Khóa chính, khóa ngoại, UNIQUE, CHECK và transaction bảo vệ tính toàn vẹn dữ liệu. Chúng không tự ngăn SQL injection, nhưng giúp DBMS từ chối một số trạng thái không hợp lệ và giới hạn sai sót.

### 11.5. WAF và lọc mạng là lớp bổ sung

Web Application Firewall có thể phát hiện một số mẫu đầu vào đáng ngờ, nhưng có thể có false positive/false negative và không hiểu đầy đủ ngữ cảnh truy vấn của ứng dụng.

Không dùng WAF làm lý do bỏ parameterization. Lỗ hổng phải được sửa tại nơi xây dựng và thực thi câu SQL.

## 12. Kiểm thử SQL injection có kiểm soát

Kiểm thử chỉ nên thực hiện trên hệ thống mà bạn sở hữu hoặc được phép đánh giá, ưu tiên môi trường local/staging với dữ liệu giả.

### 12.1. Kiểm tra đầu vào không làm thay đổi cấu trúc

Với trường tìm học viên, thử các giá trị:

- Chuỗi thông thường: `HV001`.
- Chuỗi có dấu nháy: `HV'001`.
- Chuỗi chứa ký tự % hoặc _ khi tìm kiếm.
- Chuỗi trông giống biểu thức logic nhưng không phải dữ liệu hợp lệ.
- Chuỗi Unicode và ký tự dấu.
- Chuỗi dài ở giới hạn được phép.

Kỳ vọng với truy vấn có tham số:

- Câu SQL vẫn giữ nguyên cấu trúc.
- Giá trị được so sánh như dữ liệu.
- Không xuất hiện thêm hàng ngoài điều kiện.
- Không có lỗi phân tích cú pháp do nội dung tham số.
- Không có thay đổi dữ liệu ngoài dự kiến.

### 12.2. So sánh truy vấn không an toàn và truy vấn an toàn trong lab

Trong database thử nghiệm có hai học viên giả:

```sql
CREATE TABLE lab_students (
    student_id integer PRIMARY KEY,
    student_code text NOT NULL UNIQUE
);

INSERT INTO lab_students (student_id, student_code)
VALUES (1, 'HV001'), (2, 'HV002');
```

Truy vấn an toàn:

```sql
SELECT student_id, student_code
FROM lab_students
WHERE student_code = $1;
```

Khi bind chuỗi HV001, kết quả chỉ khớp bản ghi có mã đó. Khi bind chuỗi có cú pháp giống SQL, DBMS vẫn coi đó là một giá trị và thường không có hàng khớp.

Không cần chạy payload phá hoại để chứng minh parameterization hoạt động. Hãy kiểm tra cấu trúc truy vấn, kết quả và log trong môi trường được phép.

### 12.3. Các loại kiểm thử

| Loại | Mục đích |
|---|---|
| **Unit test** | Xác minh repository/DAO truyền tham số thay vì nối chuỗi |
| **Integration test** | Chạy với DBMS thử nghiệm để kiểm tra binding và kiểu dữ liệu |
| **Code review** | Tìm nối chuỗi, raw SQL, dynamic identifier và procedure nguy hiểm |
| **Static analysis** | Phát hiện luồng dữ liệu không tin cậy tới điểm thực thi SQL |
| **Dynamic security test** | Kiểm tra hành vi ứng dụng trong môi trường được phép |
| **Regression test** | Đảm bảo bản sửa không làm lỗi tìm kiếm, đăng nhập hoặc báo cáo |

### 12.4. Kiểm tra second-order

Tạo dữ liệu thử có chứa ký tự đặc biệt, lưu bằng truy vấn có tham số, rồi chạy các tác vụ sử dụng dữ liệu đó:

- Báo cáo định kỳ.
- Xuất dữ liệu.
- Tác vụ nền.
- Chức năng quản trị.
- Stored procedure hoặc truy vấn động.

Mục tiêu là tìm nơi dữ liệu được đọc lại và ghép vào SQL không an toàn.

## 13. Những lỗi triển khai thường gặp

| Lỗi | Vì sao rủi ro | Cách sửa |
|---|---|---|
| Nối chuỗi đầu vào vào SQL | Dữ liệu có thể trở thành cú pháp | Dùng parameterized query |
| Dùng f-string/format để điền giá trị | Vẫn là nối chuỗi trước khi thực thi | Dùng API bind của driver |
| Tự escape dấu nháy | Khác biệt encoding/DBMS dễ làm sai | Không tự tạo literal SQL |
| Dùng placeholder cho tên bảng/cột | Placeholder thường chỉ dành cho giá trị | Allowlist identifier và quote theo DBMS |
| Cho phép đầu vào trực tiếp vào ORDER BY | Người dùng có thể điều khiển cấu trúc SQL | Ánh xạ lựa chọn qua allowlist |
| Nghĩ ORM luôn an toàn | Raw SQL trong ORM vẫn có thể nối chuỗi | Dùng expression/bind API và review raw SQL |
| Nghĩ stored procedure luôn an toàn | Dynamic SQL bên trong có thể nối chuỗi | Dùng tham số động và allowlist identifier |
| Chỉ lọc vài từ khóa | Không bao quát cú pháp và biến thể | Parameterization ở mọi điểm thực thi |
| Tin dữ liệu đã lưu trong DB | Dữ liệu có thể được dùng lại trong SQL động | Kiểm tra luồng dữ liệu end-to-end |
| Dùng tài khoản DB quyền quá rộng | Tăng hậu quả nếu có lỗ hổng | Least privilege và tách vai trò |
| Trả lỗi SQL chi tiết ra giao diện | Tiết lộ cấu trúc và thông tin nội bộ | Thông báo chung, log có kiểm soát |
| Chỉ dựa vào WAF | Không sửa nguyên nhân trong code | Sửa truy vấn và kiểm thử hồi quy |

## 14. Quy trình rà soát một truy vấn

Khi review một đoạn code có truy vấn SQL, hãy lần lượt hỏi:

1. **Đầu vào đến từ đâu?** HTTP request, file import, message queue, dữ liệu DB, cấu hình hay dịch vụ khác?
2. **Có giá trị nào được nối vào chuỗi SQL không?** Tìm toán tử nối, template string, f-string, format hoặc API raw.
3. **Giá trị có được bind qua driver không?** Kiểm tra đúng API và placeholder.
4. **Có phần cấu trúc động không?** Tên bảng, tên cột, hướng sắp xếp, biểu thức hoặc danh sách cột.
5. **Cấu trúc động có allowlist không?** Chỉ cho phép các lựa chọn do ứng dụng kiểm soát.
6. **Kiểu tham số có phù hợp không?** Tránh chuyển mọi thứ thành chuỗi.
7. **ORM/procedure có thực thi SQL động không?** Review bên trong lớp trừu tượng.
8. **Quyền DB có tối thiểu không?** Xác định tài khoản runtime có thể đọc/ghi gì.
9. **Lỗi và log có an toàn không?** Không lộ SQL, bí mật hoặc dữ liệu nhạy cảm.
10. **Có kiểm thử hồi quy không?** Bao gồm chuỗi đặc biệt, Unicode, dữ liệu lưu rồi dùng lại và các nhánh lỗi.

Một truy vấn chỉ được xem là đã rà soát khi cả đường đi của dữ liệu và điểm thực thi SQL đều được kiểm tra.

## 15. Khác biệt theo DBMS và driver

Nguyên tắc parameterization là phổ biến, nhưng placeholder, API và cơ chế chuẩn bị câu lệnh khác nhau.

| Hệ quản trị / môi trường | Cách thường gặp | Lưu ý |
|---|---|---|
| **PostgreSQL** | $1, $2; driver có API binding riêng | Psycopg dùng %s; Node pg dùng $1 |
| **MySQL** | Prepared statement với ? ở nhiều driver | Kiểm tra API Connector/J, Connector/Python hoặc driver cụ thể |
| **SQL Server** | Tham số có tên như @code | ADO.NET và sp_executesql hỗ trợ binding |
| **Oracle Database** | Bind variable như :code | Dùng bind variable qua driver; không nối giá trị vào dynamic SQL |
| **SQLite** | ?, ?1, :name hoặc placeholder được API hỗ trợ | Dùng binding API của thư viện; không nối chuỗi |

### 15.1. Binding không giống nhau với identifier

Một số driver cung cấp helper riêng để quote tên bảng/cột. Đây là tính năng theo driver/DBMS, không phải tham số giá trị thông thường. Chỉ dùng sau khi kiểm tra allowlist và tài liệu.

### 15.2. Kiểm tra kiểu và chuyển đổi

Một tham số có thể được bind thành chuỗi, số, ngày hoặc binary. Kiểu dữ liệu không phù hợp có thể gây lỗi hoặc khiến DBMS phải chuyển đổi ngầm, ảnh hưởng hiệu năng và so sánh.

Hãy khai báo kiểu rõ ràng khi API hỗ trợ, đặc biệt với số chính xác, thời gian, Unicode và dữ liệu nhị phân.

### 15.3. Không giả định prepare luôn được cache

Prepared statement có thể được tái sử dụng hoặc không tùy driver, connection pool, DBMS và cấu hình. Mục tiêu bảo mật chính là **giữ dữ liệu tách khỏi cấu trúc SQL**; lợi ích hiệu năng của prepare/caching là vấn đề riêng cần đo.

## 16. Tình huống thực hành: bộ lọc báo cáo an toàn

Giả sử báo cáo cho phép lọc theo trạng thái, ngày và thứ tự sắp xếp.

Yêu cầu:

- Người dùng chọn trạng thái từ một tập giá trị hợp lệ.
- Ngày bắt đầu là một giá trị ngày.
- Người dùng có thể sắp xếp theo ngày hoặc tổng tiền.
- Kích thước trang bị giới hạn.

### 16.1. Xác định phần nào là giá trị

Các trường status, start_date, page_size là **giá trị** và phải được bind. Lựa chọn sort_by và direction ảnh hưởng **cấu trúc** nên cần allowlist.

### 16.2. Mã Python minh họa

```python
allowed_sort = {
    "date": "order_date",
    "amount": "total_vnd",
}
allowed_direction = {
    "asc": "ASC",
    "desc": "DESC",
}
allowed_status = {"PAID", "PENDING", "CANCELLED"}

sort_key = request.args.get("sort", "date")
direction_key = request.args.get("direction", "desc")
status = request.args.get("status", "PAID")

sort_column = allowed_sort.get(sort_key)
direction = allowed_direction.get(direction_key)

if sort_column is None or direction is None:
    raise ValueError("Invalid sort option")

if status not in allowed_status:
    raise ValueError("Invalid status")

page_size = min(max(int(request.args.get("limit", 20)), 1), 100)
start_date = parse_date(request.args.get("from"))

sql = (
    "SELECT order_id, order_date, total_vnd "
    "FROM orders "
    "WHERE status = %s AND order_date >= %s "
    f"ORDER BY {sort_column} {direction} "
    "LIMIT %s"
)

cursor.execute(sql, (status, start_date, page_size))
rows = cursor.fetchall()
```

Đây là ví dụ dùng placeholder kiểu Psycopg/driver tương thích %s; cần điều chỉnh theo driver thực tế. sort_column và direction chỉ lấy từ các hằng số allowlist; ba giá trị còn lại được bind. Trong ứng dụng thực tế, cần xử lý riêng ngày không hợp lệ và lỗi chuyển đổi số trang.

### 16.3. Điều gì cần kiểm thử?

- sort=date chọn đúng cột ngày.
- sort=amount chọn đúng cột tiền.
- Giá trị sort ngoài allowlist bị từ chối.
- direction chỉ nhận ASC hoặc DESC.
- status ngoài tập cho phép bị từ chối.
- Chuỗi đầu vào có dấu nháy không làm thay đổi cấu trúc SQL.
- limit không thể vượt giới hạn.
- Ngày sai định dạng trả lỗi nghiệp vụ rõ ràng.
- Không có giá trị nào được nối trực tiếp vào SQL trừ hai thành phần cấu trúc đã ánh xạ từ allowlist.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Chỉ cần loại bỏ dấu nháy là đủ.” | Không thể lọc hết cú pháp SQL; hãy bind tham số. |
| “Chuỗi đầu vào đã được validate thì có thể nối vào SQL.” | Validation không thay thế parameterization; giá trị vẫn phải bind. |
| “Prepared statement tự bảo vệ tên bảng và tên cột.” | Tham số thường chỉ đại diện giá trị; identifier động cần allowlist và quote đúng cách. |
| “ORM không thể bị SQL injection.” | Raw SQL hoặc API nhận biểu thức không an toàn vẫn có thể có lỗ hổng. |
| “Stored procedure luôn an toàn.” | Dynamic SQL bên trong procedure vẫn có thể nối chuỗi không an toàn. |
| “Một placeholder có thể đại diện cả danh sách IN.” | Thường không; cần mảng/API hỗ trợ hoặc tạo placeholder riêng cho từng giá trị. |
| “Parameterization tự escape % và _ trong LIKE.” | Nó bảo vệ cấu trúc SQL; wildcard vẫn có ngữ nghĩa tìm kiếm riêng. |
| “Đầu vào đã lưu trong database là đáng tin.” | Dữ liệu có thể bị dùng lại trong truy vấn động ở bước sau. |
| “WAF có thể thay thế sửa code.” | WAF là lớp bổ sung; truy vấn phải được parameterize tại nguồn. |
| “Mọi DBMS dùng cùng placeholder.” | Cú pháp và API binding phụ thuộc driver/DBMS. |
| “Mọi prepare đều được cache phía server.” | Cơ chế prepare và cache phụ thuộc driver, DBMS và cấu hình. |
| “Nếu tài khoản DB chỉ có quyền đọc thì SQL injection không đáng lo.” | Dữ liệu vẫn có thể bị đọc vượt phạm vi; tài khoản đọc vẫn cần giới hạn quyền và truy vấn. |
| “Thông báo lỗi SQL chi tiết giúp người dùng sửa nhanh.” | Nó có thể tiết lộ schema và thông tin nội bộ; dùng mã lỗi chung và log có kiểm soát. |

## 18. Checklist phòng chống SQL injection

Trước khi phát hành tính năng có truy vấn SQL, kiểm tra:

- [ ] Mọi giá trị đầu vào đều được truyền qua parameter binding.
- [ ] Không có f-string, string format hoặc phép nối để nhúng giá trị vào SQL.
- [ ] Tên bảng/cột, sort direction và biểu thức động được kiểm soát bằng allowlist.
- [ ] Identifier được quote bằng cơ chế phù hợp nếu thật sự cần ghép động.
- [ ] Raw SQL trong ORM và stored procedure đã được review.
- [ ] Dữ liệu lưu trữ rồi dùng lại cũng được xem là không tin cậy.
- [ ] Kiểu dữ liệu tham số được khai báo phù hợp.
- [ ] Tài khoản runtime chỉ có quyền cần thiết.
- [ ] Lỗi trả cho client không tiết lộ SQL/schema/stack trace.
- [ ] Log không ghi mật khẩu, token hoặc dữ liệu nhạy cảm.
- [ ] Unit/integration/security test có trường hợp ký tự đặc biệt và Unicode.
- [ ] Kiểm thử second-order và tác vụ nền có liên quan.
- [ ] WAF hoặc lọc mạng, nếu có, chỉ là lớp bổ sung.
- [ ] Có code review và regression test cho bản sửa.

## 19. Bài tập tự kiểm tra

**Câu 1.** SQL injection xảy ra khi nào? Vì sao nó liên quan đến việc ghép chuỗi SQL?

**Câu 2.** Trong câu truy vấn có WHERE student_code = $1, phần nào là cấu trúc và phần nào là giá trị?

**Câu 3.** Vì sao đầu vào chứa dấu nháy có thể nguy hiểm nếu được nối trực tiếp vào SQL?

**Câu 4.** Truy vấn có tham số bảo vệ ứng dụng bằng cách nào?

**Câu 5.** Parameterized query và prepared statement có liên hệ gì? Có phải mọi driver triển khai giống nhau không?

**Câu 6.** Vì sao không thể dùng placeholder giá trị thông thường để thay tên bảng hoặc tên cột?

**Câu 7.** Nếu giao diện cho phép sắp xếp theo ngày hoặc tổng tiền, nên xử lý tên cột và hướng sắp xếp ra sao?

**Câu 8.** Một câu SQL dùng LIKE $1 đã parameterize. % và _ trong giá trị còn ý nghĩa gì?

**Câu 9.** Vì sao ORM hoặc stored procedure vẫn có thể bị SQL injection?

**Câu 10.** Second-order SQL injection là gì?

**Câu 11.** Vì sao tài khoản ứng dụng nên có quyền tối thiểu?

**Câu 12.** Nêu hai thông tin không nên đưa vào thông báo lỗi SQL cho người dùng.

**Câu 13.** Một placeholder có thể đại diện một danh sách nhiều ID trong IN (...) không? Nêu cách xử lý an toàn.

**Câu 14.** Psycopg, JDBC và Node pg dùng placeholder như thế nào trong ví dụ của bài?

**Câu 15.** Parameterization có thay thế kiểm tra đầu vào theo nghiệp vụ không?

**Câu 16.** Nêu ít nhất bốn mục cần kiểm tra khi review một truy vấn SQL động.

### Đáp án gợi ý

1. Khi dữ liệu không tin cậy làm thay đổi cấu trúc câu SQL; nối chuỗi là nguyên nhân phổ biến vì dữ liệu bị trộn vào cú pháp.
2. SELECT, FROM, WHERE và tên cột là cấu trúc; $1 là vị trí tham số; giá trị được bind là dữ liệu.
3. Dấu nháy có thể kết thúc literal dự kiến, khiến phần tiếp theo được DBMS phân tích như toán tử hoặc cú pháp SQL.
4. Câu SQL và giá trị được truyền riêng; giá trị được xử lý như dữ liệu thay vì cú pháp.
5. Parameterized query dùng placeholder và binding; prepared statement là một cơ chế chuẩn bị câu lệnh. Cách thực hiện/caching có thể khác theo driver và DBMS.
6. Placeholder giá trị được thiết kế cho literal dữ liệu, không thay thế token cú pháp hoặc identifier trong câu SQL.
7. Ánh xạ các lựa chọn sang allowlist tên cột/hướng sắp xếp do chương trình định nghĩa; bind các giá trị lọc riêng.
8. % và _ vẫn là wildcard của LIKE. Nếu cần tìm literal, phải escape wildcard theo quy tắc DBMS.
9. Raw SQL hoặc dynamic SQL nối chuỗi bên trong ORM/procedure vẫn trộn dữ liệu với cấu trúc.
10. Dữ liệu được lưu trước rồi được dùng để tạo SQL động không an toàn ở một bước sau.
11. Để giới hạn phạm vi đọc/ghi và giảm tác động nếu lỗ hổng xảy ra.
12. Tên bảng/schema, câu SQL nội bộ, stack trace, đường dẫn hoặc dữ liệu nhạy cảm.
13. Thông thường không. Dùng API mảng phù hợp của DBMS hoặc tạo đúng số placeholder rồi bind từng phần tử; xử lý danh sách rỗng rõ ràng.
14. Psycopg dùng %s; JDBC dùng ?; Node pg dùng $1.
15. Không. Parameterization ngăn thay đổi cấu trúc SQL; validation vẫn cần để bảo vệ quy tắc nghiệp vụ, kiểu và miền giá trị.
16. Nguồn đầu vào, nối chuỗi/f-string, binding đúng API, identifier động/allowlist, raw SQL trong ORM/procedure, quyền runtime, xử lý lỗi/log và regression test.

## Ghi nhớ

- **SQL injection** xuất hiện khi dữ liệu không tin cậy làm thay đổi cấu trúc câu SQL, thường do nối chuỗi.
- **Truy vấn có tham số** tách cấu trúc SQL khỏi giá trị; đây là biện pháp cốt lõi để phòng chống injection.
- Placeholder và API binding khác nhau theo driver/DBMS; luôn dùng đúng tài liệu môi trường đang triển khai.
- Tham số giá trị không thay thế tên bảng/cột hoặc từ khóa SQL; dùng **allowlist** cho cấu trúc động và quote identifier theo DBMS khi cần.
- ORM và stored procedure vẫn cần review nếu có raw/dynamic SQL; dữ liệu đã lưu cũng có thể trở thành đầu vào không tin cậy ở bước sau.
- Kết hợp parameterization với validation nghiệp vụ, quyền tối thiểu, xử lý lỗi an toàn, logging có kiểm soát và kiểm thử hồi quy.
