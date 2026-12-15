# Driver, giao thức và chuỗi kết nối cơ sở dữ liệu

Một ứng dụng quản lý khóa học cần đọc danh sách lớp, ghi nhận đăng ký và cập nhật trạng thái học viên. Để làm việc đó, ứng dụng phải kết nối tới hệ quản trị cơ sở dữ liệu (DBMS). Kết nối này không chỉ là địa chỉ máy chủ và mật khẩu: ứng dụng còn cần **driver phù hợp**, **giao thức giao tiếp**, **cấu hình bảo mật**, **thông tin định tuyến** và **cách quản lý vòng đời kết nối**.

Driver cung cấp giao diện để chương trình gửi lệnh SQL và nhận kết quả. Giao thức quy định cách client và server trao đổi thông điệp. Chuỗi kết nối (connection string) mô tả các tham số như máy chủ, cổng, database, tài khoản, TLS và timeout. Nếu chọn sai driver, sai giao thức hoặc cấu hình chuỗi kết nối thiếu an toàn, ứng dụng có thể không kết nối được, hoạt động chậm hoặc vô tình làm lộ thông tin truy cập.

Bài học thuộc chương **Kết nối ứng dụng** của module **DATABASE_FUNDAMENTALS**. Nội dung dùng PostgreSQL làm ví dụ chính và so sánh JDBC, ODBC, driver native cùng một số hệ quản trị phổ biến. Mục tiêu là giúp bạn hiểu các thành phần của một kết nối và biết cách cấu hình, bảo vệ, kiểm tra chúng trong ứng dụng thực tế.

Sau bài học, bạn có thể:

- Giải thích vai trò của driver, client library, wire protocol và connection string.
- Phân biệt JDBC, ODBC và driver native theo môi trường ứng dụng.
- Mô tả các bước từ DNS, TCP, TLS, xác thực đến trao đổi lệnh SQL.
- Đọc và xây dựng chuỗi kết nối theo cú pháp của từng driver.
- Xử lý ký tự đặc biệt, DSN, tham số môi trường và thông tin bí mật.
- Cấu hình TLS để mã hóa và xác minh danh tính máy chủ.
- Hiểu connection pool, autocommit, transaction, timeout và giới hạn kết nối.
- Dùng truy vấn tham số hóa và tránh ghép SQL từ dữ liệu đầu vào.
- Nhận diện lỗi kết nối, lỗi xác thực, lỗi chứng chỉ, lỗi giao thức và lỗi pool.
- Thiết kế cấu hình kết nối phù hợp cho phát triển, kiểm thử và production.

## 1. Các thành phần của một kết nối cơ sở dữ liệu

Một ứng dụng thường không gửi trực tiếp chuỗi SQL qua mạng theo cách tùy ý. Nó dùng một thư viện client để đóng gói câu lệnh, gửi thông điệp theo giao thức của DBMS và chuyển kết quả thành kiểu dữ liệu mà ngôn ngữ lập trình sử dụng.

Các thành phần chính:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Ứng dụng (application)** | Chứa logic nghiệp vụ và gọi API truy cập dữ liệu. | API đăng ký lớp viết bằng Java hoặc Python. |
| **API truy cập dữ liệu** | Giao diện chung mà mã ứng dụng gọi. | JDBC, ODBC, DB-API. |
| **Driver / client library** | Chuyển lời gọi API thành thông điệp mà DBMS hiểu và chuyển kết quả về ứng dụng. | PostgreSQL JDBC Driver, psycopg, MySQL Connector/J. |
| **Wire protocol** | Quy định cấu trúc thông điệp client-server trên kết nối. | PostgreSQL protocol, MySQL protocol, TDS. |
| **Network transport** | Chuyển dữ liệu giữa client và server. | TCP/IP; một số hệ có Unix-domain socket hoặc named pipe. |
| **DBMS server** | Xác thực, kiểm tra quyền, xử lý SQL và trả kết quả. | PostgreSQL, MySQL, SQL Server, Oracle Database. |
| **Connection pool** | Tái sử dụng các kết nối đã mở để giảm chi phí tạo kết nối. | HikariCP, PgBouncer, pool của driver hoặc framework. |

### Driver không phải là giao thức

Driver là phần mềm client thực thi giao tiếp. Giao thức là quy tắc trao đổi dữ liệu mà driver sử dụng.

Hai driver khác nhau có thể cùng nói một giao thức, nhưng cung cấp API, cách cấu hình và cách chuyển kiểu dữ liệu khác nhau. Ngược lại, một API như ODBC có thể có driver cho nhiều DBMS và mỗi driver dùng giao thức riêng.

### Chuỗi kết nối không phải là driver

Chuỗi kết nối chỉ cung cấp tham số cấu hình. Nó không tự cài đặt thư viện, không tạo giao thức mới và không bảo đảm ứng dụng có thể kết nối nếu thiếu driver tương thích.

## 2. Driver cơ sở dữ liệu là gì?

**Database driver** là thư viện giúp ứng dụng giao tiếp với một DBMS hoặc một họ nguồn dữ liệu thông qua một API nhất định.

Driver thường đảm nhiệm:

- Mở và đóng kết nối.
- Thực hiện xác thực theo cấu hình client.
- Gửi SQL và tham số.
- Nhận kết quả, lỗi và metadata.
- Chuyển kiểu dữ liệu giữa DBMS và ngôn ngữ lập trình.
- Quản lý prepared statement, transaction và một số tính năng kết nối.
- Cung cấp thông tin lỗi để ứng dụng xử lý.

Driver có thể là thư viện native, thư viện thuần Java, thư viện .NET hoặc module của runtime. Một số driver phụ thuộc thêm thư viện hệ thống; một số được đóng gói trong ứng dụng.

### Driver và DBMS phải tương thích

Khi chọn driver, kiểm tra:

1. DBMS và phiên bản server.
2. Ngôn ngữ/runtime và phiên bản runtime.
3. Phiên bản driver.
4. Hệ điều hành và kiến trúc CPU nếu driver có thành phần native.
5. TLS và phương thức xác thực được hỗ trợ.
6. Kiểu dữ liệu đặc thù, prepared statements, batch và transaction.
7. Connection pooling và khả năng failover nếu ứng dụng cần.

Không nên chọn một driver chỉ vì tên thư viện có chữ database. Driver phải hỗ trợ đúng DBMS, đúng runtime và đúng môi trường triển khai.

## 3. JDBC: giao diện truy cập cơ sở dữ liệu trong Java

**JDBC (Java Database Connectivity)** là API chuẩn của Java để ứng dụng làm việc với cơ sở dữ liệu quan hệ.

Ứng dụng gọi các lớp và interface JDBC như:

- **DriverManager** hoặc **DataSource** để lấy kết nối.
- **Connection** để quản lý phiên và transaction.
- **PreparedStatement** để gửi câu lệnh có tham số.
- **ResultSet** để đọc kết quả.
- **SQLException** để xử lý lỗi.

JDBC không phải một wire protocol chung. Mỗi nhà cung cấp cung cấp driver JDBC để giao tiếp với DBMS tương ứng.

Ví dụ driver phổ biến:

- PostgreSQL JDBC Driver.
- MySQL Connector/J.
- Microsoft JDBC Driver for SQL Server.
- Oracle JDBC Driver.

### Ví dụ kết nối PostgreSQL bằng JDBC

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

String url =
    "jdbc:postgresql://db.example.internal:5432/training_db"
    + "?sslmode=verify-full&connectTimeout=5";

try (Connection connection =
         DriverManager.getConnection(url, dbUser, dbPassword);
     PreparedStatement statement =
         connection.prepareStatement(
             "SELECT course_code, title FROM app.courses WHERE is_open = ?"
         )) {

    statement.setBoolean(1, true);

    try (ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            String code = result.getString("course_code");
            String title = result.getString("title");
            System.out.println(code + " - " + title);
        }
    }
}
```

Ví dụ minh họa API JDBC và truy vấn tham số hóa. Trong ứng dụng thực tế, nên dùng **DataSource** cùng connection pool do framework hoặc thư viện quản lý thay vì tạo một kết nối vật lý cho mỗi thao tác.

## 4. ODBC: giao diện kết nối đa nguồn dữ liệu

**ODBC (Open Database Connectivity)** là API chuẩn cho phép ứng dụng truy cập nhiều DBMS thông qua driver ODBC tương ứng.

Các thành phần thường gặp:

- Ứng dụng gọi ODBC API.
- Driver Manager định tuyến lời gọi tới driver đã cấu hình.
- ODBC driver chuyển lời gọi thành giao tiếp riêng của DBMS.
- DBMS xử lý yêu cầu và trả kết quả.

ODBC thường xuất hiện trong:

- Ứng dụng Windows.
- Công cụ báo cáo và phân tích dữ liệu.
- Phần mềm tích hợp nhiều nguồn dữ liệu.
- Ứng dụng C/C++ hoặc hệ thống cần API trung lập với DBMS.

### DSN là gì?

**DSN (Data Source Name)** là tên cấu hình một nguồn dữ liệu ODBC. DSN có thể lưu thông tin như driver, server, database và các tùy chọn kết nối.

Có thể gặp:

- **User DSN:** cấu hình cho người dùng hệ điều hành hiện tại.
- **System DSN:** cấu hình dùng chung ở cấp máy.
- **File DSN:** cấu hình lưu trong tệp.

DSN giúp ứng dụng tham chiếu một cấu hình đã được quản trị, nhưng không tự thay thế driver. Máy chạy ứng dụng vẫn cần driver ODBC phù hợp và DSN phải trỏ đúng tới driver đó.

### Connection string ODBC

Một chuỗi minh họa theo kiểu ODBC:

```text
Driver={PostgreSQL Unicode};
Server=db.example.internal;
Port=5432;
Database=training_db;
Uid=app_runtime;
SSLmode=verify-full;
```

Tên driver và tên thuộc tính phụ thuộc driver ODBC cụ thể. Không sao chép nguyên chuỗi này cho mọi driver PostgreSQL ODBC hoặc DBMS khác mà không kiểm tra tài liệu tương ứng.

## 5. Driver native và client library

Nhiều ngôn ngữ cung cấp thư viện chuyên biệt cho từng DBMS:

| Ngôn ngữ | Driver / client library ví dụ | DBMS |
| --- | --- | --- |
| Python | psycopg | PostgreSQL |
| Python | mysql-connector-python, PyMySQL | MySQL |
| JavaScript / Node.js | pg | PostgreSQL |
| JavaScript / Node.js | mysql2 | MySQL |
| Go | pgx | PostgreSQL |
| .NET | Microsoft.Data.SqlClient | SQL Server |
| C | libpq | PostgreSQL |
| Rust | tokio-postgres, sqlx | PostgreSQL và một số DBMS khác tùy crate |

Ưu điểm của driver native:

- Có thể khai thác tính năng riêng của DBMS.
- API phù hợp với hệ sinh thái ngôn ngữ.
- Có thể hỗ trợ kiểu dữ liệu và giao thức chuyên biệt.
- Có thể tích hợp tốt với async runtime hoặc framework của ngôn ngữ.

Đánh đổi:

- Mã ứng dụng có thể phụ thuộc DBMS cụ thể.
- Cú pháp tham số, cấu hình TLS và kiểu dữ liệu khác nhau.
- Khi chuyển DBMS, có thể cần thay driver và sửa tầng truy cập dữ liệu.

## 6. Wire protocol và cách client-server trao đổi

**Wire protocol** là tập quy tắc quy định cách client và server trao đổi thông điệp qua kết nối.

Một giao thức thường xác định:

- Cách bắt đầu phiên.
- Thông điệp xác thực.
- Cách gửi câu lệnh hoặc prepared statement.
- Cách gửi tham số và kiểu dữ liệu.
- Cách trả hàng kết quả, metadata và trạng thái lệnh.
- Cách báo lỗi và kết thúc phiên.

Một số giao thức phổ biến:

| DBMS | Giao thức/client connectivity thường gặp |
| --- | --- |
| PostgreSQL | PostgreSQL frontend/backend protocol. |
| MySQL | MySQL client/server protocol. |
| SQL Server | Tabular Data Stream (TDS). |
| Oracle Database | Oracle Net Services; thường chạy qua Oracle Net protocol. |
| SQLite | Thư viện nhúng gọi trực tiếp API; không có client-server wire protocol tích hợp theo mô hình thông thường. |

### SQLite là trường hợp khác

Với PostgreSQL hoặc MySQL, ứng dụng thường kết nối tới một tiến trình server qua mạng hoặc socket. Với SQLite, thư viện mở tệp database và thực hiện thao tác trong tiến trình ứng dụng.

Vì vậy, SQLite thường không cần host, port, tài khoản server hoặc wire protocol như DBMS client-server. Kiểm soát truy cập thường dựa vào quyền file, quyền tiến trình và cấu hình ứng dụng.

Không nên áp dụng hướng dẫn mở cổng TCP hoặc thiết lập connection pool server-side của PostgreSQL nguyên xi cho SQLite.

## 7. Một kết nối đi qua những bước nào?

Với DBMS client-server dùng TCP, quá trình kết nối thường gồm các bước khái quát:

1. **Đọc cấu hình:** driver phân tích host, port, database, username, TLS và timeout.
2. **Phân giải DNS:** chuyển hostname thành địa chỉ IP nếu dùng tên miền.
3. **Thiết lập transport:** mở TCP connection tới server hoặc proxy.
4. **Thiết lập TLS nếu được cấu hình:** thương lượng mã hóa và xác minh chứng chỉ máy chủ.
5. **Khởi tạo giao thức DBMS:** client gửi thông điệp bắt đầu phiên.
6. **Xác thực:** server xác minh danh tính bằng phương thức được cấu hình.
7. **Thiết lập session:** database, role, encoding, timezone và các tham số phiên được áp dụng.
8. **Gửi câu lệnh:** driver gửi SQL và tham số.
9. **Nhận kết quả:** server trả hàng, metadata, trạng thái hoặc lỗi.
10. **Đóng hoặc tái sử dụng:** kết nối được đóng hoặc trả về pool.

Sơ đồ:

```mermaid
flowchart TD
    A["Ứng dụng đọc cấu hình"]
    B["Driver phân tích connection string"]
    C["DNS phân giải hostname"]
    D["TCP hoặc transport khác"]
    E["TLS và xác minh chứng chỉ"]
    F["DBMS protocol handshake"]
    G["Authentication"]
    H["Thiết lập session và quyền"]
    I["Gửi SQL và tham số"]
    J["Nhận kết quả hoặc lỗi"]
    K["Đóng kết nối hoặc trả về pool"]
    A --> B --> C --> D --> E --> F --> G --> H --> I --> J --> K
```

Không phải mọi kết nối đều dùng DNS, TCP hoặc TLS. Ví dụ Unix-domain socket bỏ qua TCP; SQLite embedded bỏ qua toàn bộ quy trình client-server. Sơ đồ mô tả một đường kết nối TCP/TLS phổ biến.

## 8. Thành phần cơ bản của connection string

Một chuỗi kết nối thường mô tả một số trường:

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| host / server | Máy chủ hoặc endpoint. | db.example.internal |
| port | Cổng dịch vụ. | 5432 |
| database / dbname | Database cần kết nối. | training_db |
| user / username | Danh tính kết nối. | app_runtime |
| password | Bí mật xác thực nếu dùng password. | Lấy từ secret manager |
| sslmode / TLS options | Chính sách mã hóa và xác minh server. | verify-full |
| connect_timeout | Giới hạn thời gian mở kết nối. | 5 giây |
| application_name | Tên ứng dụng để giám sát. | course-api |
| options / session parameters | Tham số phiên nếu driver hỗ trợ. | TimeZone=UTC theo cách cấu hình của DBMS |

Không có một chuẩn connection string duy nhất cho mọi driver. PostgreSQL URI, PostgreSQL libpq keyword/value, JDBC URL, ODBC string và ADO.NET string có cú pháp khác nhau.

### Địa chỉ máy chủ và tên database

Không nhầm:

- **host:** máy hoặc dịch vụ chạy DBMS/proxy.
- **port:** cổng dịch vụ.
- **database:** database logic bên trong DBMS.
- **schema:** không gian tên bên trong database.

Trong PostgreSQL, schema thường không phải một trường kết nối bắt buộc. Ứng dụng có thể ghi rõ tên schema trong SQL hoặc cấu hình search_path theo chính sách.

## 9. PostgreSQL connection URI

PostgreSQL hỗ trợ URI dạng:

```text
postgresql://user:password@host:port/database?param1=value1&param2=value2
```

Ví dụ không chứa mật khẩu:

```text
postgresql://app_runtime@db.example.internal:5432/training_db?sslmode=verify-full&connect_timeout=5&application_name=course-api
```

Một số tham số thường dùng:

- host: hostname hoặc địa chỉ server.
- port: cổng PostgreSQL, thường là 5432 nếu dùng mặc định.
- dbname: tên database trong dạng keyword/value; phần path của URI thể hiện database.
- user: role đăng nhập.
- sslmode: chính sách TLS.
- connect_timeout: timeout kết nối.
- application_name: nhãn ứng dụng trong thống kê và log.
- options: tham số server/session theo cú pháp PostgreSQL.

Tên tham số và giá trị hỗ trợ phụ thuộc libpq, driver và phiên bản. Driver PostgreSQL JDBC có một số tham số và cách đặt tên riêng; không mặc định mọi tham số libpq đều được chấp nhận nguyên dạng trong JDBC URL.

### Ký tự đặc biệt trong URI

Nếu username hoặc password có ký tự dành riêng trong URL như @, :, /, ?, #, % hoặc khoảng trắng, phải mã hóa URL (percent-encoding) đúng thành phần.

Ví dụ một dấu @ bên trong mật khẩu không được để nguyên như thể đó là dấu phân cách giữa thông tin xác thực và host. Nếu không mã hóa, driver có thể phân tích sai URI hoặc kết nối tới endpoint ngoài dự kiến.

Không tự viết hàm mã hóa URL bằng cách thay một vài ký tự. Dùng thư viện URL encoder phù hợp và kiểm thử bằng đúng driver.

## 10. PostgreSQL keyword/value connection string

libpq và các client dựa trên libpq hỗ trợ dạng keyword/value:

```text
host=db.example.internal
port=5432
dbname=training_db
user=app_runtime
sslmode=verify-full
connect_timeout=5
application_name=course-api
```

Có thể viết trên một dòng với khoảng trắng phân cách. Giá trị có khoảng trắng hoặc ký tự đặc biệt cần được quote/escape theo quy tắc conninfo của libpq.

Ví dụ:

```text
host='db.example.internal'
dbname='training_db'
user='app_runtime'
application_name='course api'
sslmode='verify-full'
```

Không áp dụng quy tắc quote của libpq cho JDBC URL, ODBC hoặc chuỗi kết nối của DBMS khác. Mỗi định dạng có parser riêng.

## 11. JDBC URL và các định dạng phổ biến khác

Ví dụ PostgreSQL JDBC URL:

```text
jdbc:postgresql://db.example.internal:5432/training_db?sslmode=verify-full&connectTimeout=5
```

Ví dụ MySQL Connector/J:

```text
jdbc:mysql://db.example.internal:3306/training_db?sslMode=VERIFY_IDENTITY&connectTimeout=5000
```

Ví dụ Microsoft JDBC Driver for SQL Server:

```text
jdbc:sqlserver://db.example.internal:1433;databaseName=training_db;encrypt=true;trustServerCertificate=false;loginTimeout=5
```

Các URL này chỉ minh họa cấu trúc và một số tham số. Tên tham số, đơn vị timeout, cách đặt TLS và tùy chọn xác thực phải tra cứu theo đúng driver/version. Ví dụ connectTimeout của một driver có thể tính bằng mili giây, trong khi connect_timeout của driver khác có thể tính bằng giây.

### ADO.NET connection string

Ví dụ cho Microsoft.Data.SqlClient:

```text
Server=tcp:db.example.internal,1433;
Database=training_db;
User ID=app_runtime;
Encrypt=True;
TrustServerCertificate=False;
Connect Timeout=5;
Application Name=course-api;
```

Định dạng này dùng dấu chấm phẩy và tên thuộc tính theo SqlClient. Không thay bằng cú pháp PostgreSQL hoặc JDBC.

## 12. DSN và cấu hình ngoài mã nguồn

Thay vì nhúng toàn bộ thông tin kết nối vào mã, ứng dụng có thể đọc cấu hình từ:

- DSN được quản trị ở hệ điều hành.
- Biến môi trường.
- Tệp cấu hình được bảo vệ.
- Secret manager hoặc vault.
- Cấu hình của nền tảng triển khai.
- Dịch vụ quản lý kết nối của cloud provider.

Ví dụ cấu hình tách biệt:

```text
DB_HOST=db.example.internal
DB_PORT=5432
DB_NAME=training_db
DB_USER=app_runtime
DB_SSLMODE=verify-full
DB_CONNECT_TIMEOUT=5
```

Mật khẩu nên được lấy riêng từ kho bí mật hoặc cơ chế secret injection, không đưa vào file cấu hình có thể commit.

### Vì sao tách cấu hình khỏi mã nguồn?

- Cùng một bản build có thể chạy ở dev, test và production.
- Có thể thay host hoặc credential mà không sửa source code.
- Secret được quản lý theo quyền và lịch sử truy cập riêng.
- Giảm nguy cơ đưa mật khẩu vào Git, log hoặc artifact build.
- Dễ xoay vòng credential khi có sự cố.

Tách cấu hình không có nghĩa biến môi trường luôn là nơi lưu secret an toàn nhất. Quyền đọc environment, process dump, log và hệ thống triển khai vẫn cần được kiểm soát.

## 13. Bảo vệ thông tin xác thực

Connection string có thể chứa username và password. Nếu log nguyên chuỗi, gửi qua ticket hoặc commit vào repository, thông tin truy cập có thể bị lộ.

Nguyên tắc:

- Không hardcode password trong source code.
- Không commit file .env chứa secret thật.
- Dùng secret manager hoặc cơ chế cấp secret của nền tảng.
- Giới hạn người và tiến trình có thể đọc secret.
- Dùng role database có đặc quyền tối thiểu.
- Xoay vòng credential theo chính sách.
- Không ghi password, token hoặc connection string đầy đủ vào log.
- Redact thông tin xác thực trong exception và telemetry.
- Dùng credential riêng cho dev, test và production.
- Có quy trình thu hồi khi nghi ngờ lộ secret.

Ví dụ một chuỗi kết nối đã được che thông tin nhạy cảm:

```text
postgresql://app_runtime:***@db.example.internal:5432/training_db?sslmode=verify-full
```

Dấu *** chỉ là phần che khi hiển thị. Không dùng nó như password thực tế.

### Không dùng tài khoản quản trị cho ứng dụng

Nếu ứng dụng chỉ đọc và ghi một số bảng, hãy dùng role runtime được cấp quyền cần thiết. Nếu credential bị lộ, phạm vi thiệt hại sẽ bị giới hạn hơn so với tài khoản superuser hoặc database owner.

## 14. TLS: mã hóa và xác minh máy chủ

Kết nối database qua mạng có thể đi qua mạng nội bộ, VPN, cloud network hoặc hạ tầng dùng chung. TLS giúp mã hóa dữ liệu trên đường truyền và xác minh máy chủ khi được cấu hình đúng.

Có hai mục tiêu riêng:

1. **Mã hóa:** người nghe lén trên đường truyền không dễ đọc nội dung.
2. **Xác minh danh tính server:** client xác nhận đang kết nối đúng máy chủ, tránh bị chuyển hướng tới endpoint giả.

Chỉ bật mã hóa nhưng không xác minh chứng chỉ có thể để lại nguy cơ kết nối tới máy chủ giả trong một số tình huống.

### PostgreSQL sslmode

Một số giá trị thường gặp của libpq:

| sslmode | Ý nghĩa khái quát |
| --- | --- |
| disable | Không dùng TLS. |
| allow | Thử không TLS trước, sau đó có thể thử TLS. |
| prefer | Ưu tiên TLS nhưng có thể fallback không TLS. |
| require | Yêu cầu TLS, nhưng không nhất thiết xác minh danh tính server như verify-full. |
| verify-ca | Xác minh chuỗi chứng chỉ theo CA tin cậy. |
| verify-full | Xác minh CA và hostname của server. |

Với kết nối production qua mạng, thường cần chính sách mã hóa và xác minh danh tính phù hợp, ví dụ verify-full cùng CA tin cậy. Cấu hình cụ thể còn phụ thuộc libpq, driver, certificate và hạ tầng.

Ví dụ:

```text
host=db.example.internal
port=5432
dbname=training_db
user=app_runtime
sslmode=verify-full
sslrootcert=/etc/ssl/certs/company-db-ca.pem
```

Đường dẫn CA phải tồn tại trong môi trường chạy ứng dụng và phải chứa CA được tin cậy. Không tắt xác minh chứng chỉ chỉ để làm cho kết nối “chạy được” khi có lỗi hostname hoặc CA.

### TLS của các driver khác

- MySQL Connector/J có các chế độ SSL riêng, ví dụ VERIFY_IDENTITY để mã hóa và xác minh danh tính server theo cấu hình driver.
- Microsoft.Data.SqlClient hỗ trợ Encrypt và TrustServerCertificate; khi cần xác minh chứng chỉ, không bật bỏ qua kiểm tra chứng chỉ một cách tùy tiện.
- JDBC/ODBC driver khác có thể đặt tên thuộc tính và mặc định khác.

Luôn đọc tài liệu driver cụ thể. Không suy luận rằng cùng một tham số sslmode dùng được trên mọi hệ quản trị.

## 15. Timeout: kết nối, truy vấn và chờ khóa là các giới hạn khác nhau

Một ứng dụng cần nhiều loại timeout:

| Timeout | Giới hạn điều gì? | Ví dụ |
| --- | --- | --- |
| **Connect timeout** | Thời gian chờ mở kết nối mới. | Server không phản hồi khi TCP/TLS/handshake. |
| **Pool acquisition timeout** | Thời gian chờ lấy connection từ pool. | Pool đã dùng hết kết nối. |
| **Statement/query timeout** | Thời gian thực thi câu lệnh. | Truy vấn báo cáo quá lâu. |
| **Lock timeout** | Thời gian chờ khóa xung đột. | Giao dịch khác đang giữ khóa. |
| **Socket/read timeout** | Thời gian chờ dữ liệu từ socket. | Kết nối bị treo hoặc mạng không phản hồi. |
| **Idle timeout / max lifetime** | Tuổi hoặc thời gian không hoạt động của connection trong pool. | Kết nối cũ cần được thay mới. |

Không nhầm connect timeout với query timeout. Một kết nối có thể mở thành công trong 100 ms nhưng câu SQL sau đó chạy 10 phút.

### Ví dụ PostgreSQL

Tham số kết nối:

```text
connect_timeout=5
```

Tham số phía server:

```sql
SET statement_timeout = '15s';
SET lock_timeout = '3s';
```

statement_timeout giới hạn thời gian câu lệnh; lock_timeout giới hạn thời gian chờ khóa. Đây là hai cơ chế server-side trong PostgreSQL, khác timeout ở driver và pool.

Đặt timeout quá thấp có thể làm hỏng thao tác hợp lệ như báo cáo lớn hoặc migration. Đặt quá cao có thể giữ tài nguyên và kết nối lâu. Hãy căn cứ SLA, loại truy vấn và khả năng retry.

## 16. Connection pool: tái sử dụng kết nối

Mở kết nối database thường có chi phí:

- Phân giải DNS.
- Thiết lập TCP.
- TLS handshake.
- Xác thực.
- Khởi tạo session và tham số.
- Cấp tài nguyên phía server.

Nếu mỗi request web tạo một kết nối mới rồi đóng ngay, hệ thống có thể tốn thời gian và tạo áp lực lên DBMS.

**Connection pool** giữ một số kết nối sẵn sàng để các request mượn và trả lại.

Luồng cơ bản:

```mermaid
flowchart TD
    A["Request ứng dụng"]
    B["Lấy connection từ pool"]
    C{"Có connection rảnh?"}
    D["Chờ trong giới hạn"]
    E["Thực thi SQL / transaction"]
    F["Reset trạng thái cần thiết"]
    G["Trả connection về pool"]
    H["Timeout hoặc lỗi lấy connection"]
    A --> B --> C
    C -->|Có| E
    C -->|Không| D --> C
    D -->|Quá hạn| H
    E --> F --> G
```

Pool giúp giảm chi phí mở kết nối và kiểm soát số session đồng thời. Nó không tự làm truy vấn nhanh hơn nếu bottleneck nằm ở SQL, chỉ mục, khóa hoặc I/O.

### Một số pool phổ biến

| Hệ sinh thái | Ví dụ |
| --- | --- |
| Java | HikariCP, pool trong application server. |
| Node.js | Pool trong package pg, mysql2 hoặc framework. |
| Python | Pool của driver, SQLAlchemy hoặc framework. |
| .NET | Connection pooling tích hợp trong SqlClient. |
| PostgreSQL trung gian | PgBouncer. |

Cách cấu hình, reset session và pooling mode khác nhau giữa các pool.

## 17. Chọn kích thước pool

Một pool quá nhỏ có thể khiến request phải chờ lấy connection. Một pool quá lớn có thể tạo quá nhiều session đồng thời, gây tranh chấp CPU, bộ nhớ, I/O và khóa ở DBMS.

Giả sử có 8 instance ứng dụng, mỗi instance cấu hình pool tối đa 20 kết nối. Tổng số kết nối tiềm năng từ ứng dụng là:

```text
8 instance × 20 connections = 160 connections
```

Con số này chưa tính worker nền, công cụ quản trị, báo cáo, migration, replica và các dịch vụ khác.

Khi thiết kế pool, cần xem:

- Giới hạn kết nối của DBMS.
- Số instance và số worker của ứng dụng.
- Số kết nối cần cho tác vụ nền.
- Thời gian trung bình giữ connection.
- Mức độ song song mà DBMS thực sự xử lý hiệu quả.
- Tải đỉnh, số request đồng thời và thời gian chờ.
- Kết nối dự phòng cho quản trị và xử lý sự cố.

Không có công thức pool size đúng cho mọi hệ thống. Bắt đầu với giới hạn bảo thủ, đo pool wait, throughput, query latency và tải server rồi điều chỉnh.

## 18. Vòng đời connection trong ứng dụng

Với pool, ứng dụng không nhất thiết đóng socket vật lý sau mỗi request. Nó **mượn connection**, dùng trong một phạm vi công việc rồi trả lại pool.

Quy tắc:

1. Lấy connection càng gần lúc cần dùng càng tốt.
2. Bắt đầu transaction khi cần một nhóm thao tác nguyên tử.
3. Commit hoặc rollback rõ ràng.
4. Đóng statement/result set/cursor.
5. Trả connection về pool trong mọi nhánh thành công hoặc lỗi.
6. Không giữ connection trong lúc chờ người dùng hoặc gọi dịch vụ mạng.
7. Không giữ transaction mở lâu hơn cần thiết.
8. Không chia sẻ một connection giữa nhiều luồng đồng thời nếu driver/pool không hỗ trợ cách dùng đó.

Trong nhiều API, gọi close() trên connection lấy từ pool có nghĩa là **trả về pool**, không nhất thiết đóng socket vật lý. Hãy hiểu hợp đồng của pool/driver cụ thể.

### Trạng thái session cần được làm sạch

Một connection có thể giữ trạng thái session như:

- search_path.
- Time zone.
- Role hiện hành.
- Temporary table.
- Prepared statement.
- Session variables.
- Transaction isolation hoặc các tham số SET.
- Advisory lock cấp session.

Nếu request thay đổi session state rồi trả connection về pool mà không reset đúng cách, request tiếp theo có thể nhận một session mang trạng thái cũ. Pool phải có chính sách reset phù hợp; ứng dụng cũng nên hạn chế thay đổi trạng thái session không cần thiết.

## 19. Session pooling và transaction pooling

Một proxy như PgBouncer có thể cung cấp các chế độ pool khác nhau.

### Session pooling

Một client được gắn với một server connection trong toàn bộ session. Hành vi gần với kết nối trực tiếp hơn, hỗ trợ nhiều tính năng gắn với session nhưng khả năng chia sẻ connection thấp hơn.

### Transaction pooling

Client chỉ được gắn với server connection trong thời gian transaction. Sau khi transaction kết thúc, server connection có thể được dùng cho client khác.

Transaction pooling có thể tăng hiệu quả sử dụng connection, nhưng ứng dụng không nên giả định cùng một client luôn quay lại cùng server session giữa các transaction.

Một số tính năng session-level có thể không tương thích hoặc cần cấu hình riêng, chẳng hạn:

- Temporary table tồn tại qua nhiều transaction.
- Session-level advisory lock.
- SET session state cần giữ lâu.
- Prepared statement phụ thuộc session.
- Cursor hoặc trạng thái giao thức kéo dài qua transaction.
- Tính năng xác thực hoặc state đặc thù của driver.

Trước khi dùng transaction pooling, hãy đối chiếu tài liệu proxy và kiểm thử các tính năng ứng dụng thực sự sử dụng.

## 20. Autocommit và transaction qua driver

Nhiều driver mặc định bật **autocommit**: mỗi câu lệnh được thực hiện như một transaction riêng nếu ứng dụng không mở transaction tường minh.

Ví dụ hai câu lệnh:

```sql
UPDATE class_offerings
SET remaining_seats = remaining_seats - 1
WHERE offering_id = 100;

INSERT INTO enrollments (student_id, course_code, status)
VALUES (101, 'SQL101', 'active');
```

Nếu autocommit bật và mỗi câu lệnh commit riêng, có thể xảy ra tình huống giảm số chỗ thành công nhưng chèn đăng ký thất bại. Khi cần hai thao tác thành công hoặc thất bại cùng nhau, dùng một transaction:

```sql
BEGIN;

UPDATE class_offerings
SET remaining_seats = remaining_seats - 1
WHERE offering_id = 100
  AND remaining_seats > 0;

INSERT INTO enrollments (student_id, course_code, status)
VALUES (101, 'SQL101', 'active');

COMMIT;
```

Ví dụ rút gọn này còn cần ứng dụng kiểm tra số hàng được cập nhật trước khi chèn. Nếu không còn chỗ, phải rollback hoặc không thực hiện insert. Điểm chính là hai thao tác phụ thuộc phải cùng một ranh giới transaction.

Trong JDBC có Connection.setAutoCommit(false); trong các driver khác API quản lý transaction có thể khác.

## 21. Prepared statement và tham số hóa truy vấn

Driver thường cung cấp cơ chế gửi SQL với tham số tách biệt. Cách này giúp DBMS nhận biết phần nào là câu lệnh, phần nào là dữ liệu.

Không ghép trực tiếp dữ liệu người dùng vào SQL:

```text
sql = "SELECT * FROM students WHERE email = '" + input + "'"
```

Nếu input chứa dấu nháy hoặc cú pháp SQL, câu lệnh có thể bị thay đổi ngoài ý muốn, tạo nguy cơ SQL injection.

Dùng truy vấn tham số hóa:

```sql
SELECT student_id, full_name
FROM app.students
WHERE email = $1;
```

Placeholder phụ thuộc driver:

| Driver / API | Ví dụ placeholder |
| --- | --- |
| PostgreSQL protocol/client như libpq, psycopg | $1 ở dạng giao thức SQL hoặc placeholder API riêng của thư viện. |
| JDBC | ? |
| ODBC | ? |
| MySQL Connector/Python | %s trong API cursor phổ biến. |
| Microsoft.Data.SqlClient | @email |
| Một số SQLite API | ?, ?1 hoặc tên tham số như :email. |

Không sao chép placeholder của một driver sang driver khác mà không kiểm tra tài liệu.

### Tham số hóa không thay thế tên bảng/cột động

Tham số thường dùng cho **giá trị dữ liệu**, không phải tên bảng, tên cột hoặc từ khóa SQL. Nếu ứng dụng cần chọn cột sắp xếp động, hãy dùng danh sách cho phép (allowlist) và ánh xạ sang identifier đã kiểm tra. Không nối chuỗi tùy ý từ client.

## 22. Encoding, timezone và kiểu dữ liệu

Một kết nối có thể mở thành công nhưng dữ liệu vẫn bị sai nếu client/server không thống nhất cách diễn giải.

Cần kiểm tra:

- Character encoding, thường dùng UTF-8 trong ứng dụng hiện đại.
- Time zone của session và cách lưu timestamp.
- Locale và collation.
- Kiểu số, precision và cách làm tròn.
- Binary/text mode của driver.
- Cách biểu diễn boolean, UUID, JSON và mảng.
- Quy tắc null và chuyển đổi kiểu.

Ví dụ PostgreSQL:

```sql
SHOW client_encoding;
SHOW TimeZone;
```

Có thể cấu hình timezone cho session hoặc transaction theo nhu cầu. Với dữ liệu thời điểm, cần phân biệt timestamp without time zone và timestamp with time zone (timestamptz trong PostgreSQL). Driver có thể chuyển đổi thành kiểu thời gian của ngôn ngữ theo timezone mặc định của runtime.

Không dựa vào timezone máy chủ ứng dụng hoặc database để suy đoán ý nghĩa thời điểm. Quy ước lưu trữ và hiển thị cần được xác định rõ trong toàn hệ thống.

## 23. Kết nối tới replica và failover

Một ứng dụng có thể kết nối tới primary để ghi và replica để đọc báo cáo. Khi đó, endpoint kết nối có thể là:

- Hostname của primary.
- Hostname của read replica.
- Endpoint cân bằng tải.
- Proxy quản lý failover.
- Service name của nền tảng database.

Không phải mọi replica đều có thể ghi. Cần biết endpoint nào cho phép read/write và cách hệ thống chuyển primary khi failover.

### Những vấn đề cần tính đến

- DNS có thể cache địa chỉ cũ.
- Pool có thể giữ connection đã mở tới primary cũ.
- Kết nối đang chạy có thể bị ngắt trong failover.
- Replica có thể có replication lag.
- Một transaction đã commit trên primary chưa chắc lập tức nhìn thấy ở replica.
- TLS certificate và hostname phải khớp endpoint đang sử dụng.
- Retry cần tránh thực hiện lặp thao tác ghi không idempotent.

### Retry an toàn

Nếu kết nối bị đứt ngay sau khi ứng dụng gửi một lệnh ghi, ứng dụng có thể không biết server đã commit hay chưa. Retry mù có thể tạo dữ liệu trùng hoặc thực hiện thao tác hai lần.

Thiết kế tốt hơn:

- Dùng khóa idempotency hoặc unique constraint cho thao tác cần chống lặp.
- Phân biệt lỗi trước khi gửi lệnh với lỗi không rõ trạng thái sau khi gửi.
- Retry có giới hạn và backoff.
- Với thao tác nhiều bước, xác định cách kiểm tra trạng thái đã commit.
- Dùng transaction và cơ chế nghiệp vụ phù hợp.

Không phải mọi lỗi kết nối đều nên tự động retry.

## 24. Cấu hình theo môi trường

Một ứng dụng thường có các môi trường:

| Môi trường | Đặc điểm cấu hình |
| --- | --- |
| Development | Có thể dùng database local hoặc container; dữ liệu giả; credential riêng. |
| Test / CI | Database dùng cho kiểm thử; tạo và hủy dữ liệu có kiểm soát. |
| Staging | Cấu hình gần production; endpoint và TLS tương tự; secret tách biệt. |
| Production | TLS xác minh server, secret manager, role tối thiểu, pool và timeout được giám sát. |

Cùng một code path nên đọc cấu hình từ nguồn phù hợp với môi trường. Tránh nhúng địa chỉ database production hoặc credential vào mã nguồn.

Ví dụ cấu hình không chứa secret:

```text
DB_HOST=db-staging.example.internal
DB_PORT=5432
DB_NAME=training_db
DB_USER=app_runtime
DB_SSLMODE=verify-full
DB_CONNECT_TIMEOUT=5
DB_POOL_MIN=2
DB_POOL_MAX=12
```

Production sẽ dùng cấu hình và secret khác. Không đưa password vào tệp .env đã commit hoặc ví dụ tài liệu.

## 25. Ví dụ Python với psycopg

Ví dụ dùng psycopg 3 cho PostgreSQL:

```python
import os
import psycopg

conninfo = {
    "host": os.environ["DB_HOST"],
    "port": os.environ.get("DB_PORT", "5432"),
    "dbname": os.environ["DB_NAME"],
    "user": os.environ["DB_USER"],
    "password": os.environ["DB_PASSWORD"],
    "sslmode": "verify-full",
    "connect_timeout": 5,
    "application_name": "course-api",
}

with psycopg.connect(**conninfo) as conn:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT course_code, title
            FROM app.courses
            WHERE is_open = %s
            """,
            (True,),
        )
        rows = cur.fetchall()
        for row in rows:
            print(row)
```

Đây là ví dụ API kết nối và truy vấn tham số hóa. Tùy phiên bản psycopg, cách dùng pool có thể thông qua module pool riêng. Ứng dụng web tải cao nên đánh giá pool và vòng đời connection thay vì mở một kết nối vật lý cho mỗi request.

### Vì sao lấy secret từ environment?

Ví dụ chỉ minh họa cách đọc cấu hình. Production nên dùng cơ chế secret của nền tảng triển khai hoặc secret manager, giới hạn quyền đọc và tránh in dictionary conninfo ra log vì trong đó có password.

## 26. Ví dụ Java với DataSource và pool

Trong ứng dụng Java, **DataSource** là abstraction thường được dùng để lấy connection. Một pool như HikariCP quản lý kết nối vật lý và trả connection cho request.

Cấu hình khái niệm:

```java
HikariConfig config = new HikariConfig();

config.setJdbcUrl(
    "jdbc:postgresql://db.example.internal:5432/training_db"
    + "?sslmode=verify-full&connectTimeout=5"
);
config.setUsername(dbUser);
config.setPassword(dbPassword);

config.setMaximumPoolSize(12);
config.setMinimumIdle(2);
config.setConnectionTimeout(3000);
config.setPoolName("course-api-pool");

HikariDataSource dataSource = new HikariDataSource(config);
```

Các giá trị pool và timeout chỉ là ví dụ. connectionTimeout của HikariCP là thời gian chờ lấy connection từ pool, không phải cùng một khái niệm với connectTimeout trong JDBC URL.

Trong ứng dụng được quản lý bởi framework, hãy dùng lifecycle của framework để đóng DataSource khi ứng dụng dừng. Không tạo một pool mới cho mỗi request.

## 27. Chẩn đoán lỗi kết nối

Một lỗi “không kết nối được database” có thể đến từ nhiều tầng.

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Hostname không phân giải | DNS, sai hostname, DNS search domain. | Kiểm tra DNS từ đúng container/host chạy app. |
| Connection refused | Server chưa lắng nghe, sai port, firewall hoặc service chưa chạy. | Kiểm tra endpoint, port và trạng thái server. |
| Connection timeout | Routing, firewall, server quá tải hoặc endpoint không phản hồi. | Kiểm tra network path và connect timeout. |
| TLS handshake failed | CA, hostname, protocol hoặc certificate hết hạn. | Kiểm tra CA trust, SAN/hostname, thời hạn cert và TLS policy. |
| Authentication failed | Username/password, auth method hoặc secret cũ. | Kiểm tra secret source và phương thức xác thực. |
| Database does not exist | Sai database name hoặc chưa tạo database. | Kiểm tra tên và endpoint. |
| Permission denied | Thiếu quyền database/schema/object. | Kiểm tra CONNECT, USAGE, privilege và role membership. |
| Too many connections | Pool quá lớn hoặc connection leak. | Xem số session, pool metrics và giới hạn DBMS. |
| Pool acquisition timeout | Tất cả connection đang bận hoặc bị giữ lâu. | Kiểm tra query latency, transaction và pool sizing. |
| Query timeout | SQL chậm, lock wait hoặc timeout cấu hình. | Kiểm tra execution plan, locks và timeout từng tầng. |
| Connection reset / broken pipe | Network reset, failover hoặc idle connection bị đóng. | Kiểm tra proxy, keepalive, server log và retry policy. |
| Kiểu dữ liệu sai | Encoding, timezone hoặc mapping driver. | Kiểm tra session settings và mapping type. |

### Kiểm tra từ đúng môi trường

Một lệnh kết nối thành công từ laptop quản trị không chứng minh container production có thể kết nối. Hai môi trường có thể khác:

- DNS.
- Firewall/security group.
- Route/VPN.
- CA certificate.
- Secret.
- Driver version.
- Proxy.
- Network policy.

Hãy kiểm tra từ đúng host, container, pod hoặc runtime nơi ứng dụng chạy.

## 28. Giám sát chất lượng kết nối

Nên quan sát cả phía ứng dụng và phía DBMS.

### Chỉ số phía ứng dụng

- Số connection đang hoạt động và đang rảnh.
- Pool wait time và số lần timeout lấy connection.
- Tốc độ mở connection mới.
- Connection lifetime và số lần bị evict.
- Query latency theo percentile.
- Số lỗi xác thực, TLS và network.
- Số lần retry và số request thất bại.
- Số transaction kéo dài.

### Chỉ số phía database

- Số session theo database, role và trạng thái.
- Số connection đang chạy, idle và idle in transaction.
- Query chậm và wait events.
- Lock wait và deadlock.
- Giới hạn connection và tài nguyên server.
- Replication lag nếu có replica.
- Log lỗi kết nối và xác thực.

PostgreSQL có thể theo dõi session bằng:

```sql
SELECT
    datname,
    usename,
    application_name,
    state,
    count(*) AS sessions
FROM pg_stat_activity
GROUP BY datname, usename, application_name, state
ORDER BY sessions DESC;
```

application_name giúp phân biệt dịch vụ, worker hoặc công cụ đang kết nối. Không đưa thông tin nhạy cảm vào trường này.

## 29. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Dùng sai driver hoặc phiên bản | Không kết nối, lỗi kiểu dữ liệu hoặc TLS. | Kiểm tra ma trận tương thích. |
| Dùng connection string của driver khác | Parser hiểu sai tham số. | Dùng đúng định dạng và tài liệu driver. |
| Để password trong source | Lộ secret qua Git/artifact. | Dùng secret manager hoặc secret injection. |
| Tắt xác minh TLS để bỏ lỗi | Có nguy cơ tin nhầm server. | Sửa CA, hostname hoặc certificate. |
| Dùng superuser cho runtime | Tăng phạm vi thiệt hại. | Dùng role tối thiểu. |
| Mỗi request mở connection mới | Tốn handshake, tăng session churn. | Dùng pool phù hợp. |
| Pool quá lớn | DBMS quá tải và tranh chấp. | Tính tổng pool trên mọi instance. |
| Pool quá nhỏ | Request chờ lấy connection. | Đo pool wait và điều chỉnh. |
| Không trả connection về pool | Connection leak, pool cạn. | Dùng context manager/try-finally. |
| Giữ transaction trong lúc gọi API ngoài | Khóa và connection bị giữ lâu. | Kết thúc transaction trước tác vụ mạng khi có thể. |
| Không reset session state | Request sau nhận cấu hình cũ. | Dùng pool reset và hạn chế session mutation. |
| Dùng placeholder sai driver | Query lỗi hoặc tham số bị xử lý sai. | Theo đúng API parameter binding. |
| Ghép dữ liệu vào SQL | SQL injection. | Prepared statement và allowlist identifier. |
| Retry mọi lỗi kết nối | Có thể lặp thao tác đã commit. | Thiết kế idempotency và phân loại lỗi. |
| Không đặt timeout | Request treo và tài nguyên bị giữ. | Đặt timeout theo từng tầng. |
| Dùng transaction pooling nhưng phụ thuộc session | Lỗi trạng thái, temp table hoặc prepared statement. | Kiểm tra tương thích pooling mode. |
| Chỉ thử từ máy phát triển | Production có thể không có route/CA/secret. | Kiểm thử trong runtime thực tế. |

## 30. Quy trình cấu hình kết nối an toàn

Khi tích hợp ứng dụng với một DBMS, hãy thực hiện theo trình tự:

1. **Xác định DBMS và phiên bản:** biết endpoint là PostgreSQL, MySQL, SQL Server, Oracle hay SQLite.
2. **Chọn API và driver:** kiểm tra ngôn ngữ, runtime, phiên bản, TLS và tính năng cần dùng.
3. **Xác định đường mạng:** hostname, port, DNS, firewall, proxy, VPN hoặc socket.
4. **Chọn giao thức và transport:** wire protocol của DBMS, TCP/socket và TLS theo môi trường.
5. **Tạo role runtime:** cấp quyền tối thiểu cho database/schema/object cần truy cập.
6. **Xây dựng connection string:** dùng cú pháp đúng của driver; không nhúng secret thật vào mã.
7. **Cấu hình TLS:** mã hóa và xác minh danh tính server theo chính sách.
8. **Thiết lập timeout:** connect, pool acquisition, query, lock và socket nếu driver hỗ trợ.
9. **Cấu hình pool:** tính tổng số connection từ tất cả instance và worker.
10. **Quản lý transaction:** xác định autocommit, ranh giới commit/rollback và cách trả connection.
11. **Dùng tham số hóa:** không nối dữ liệu người dùng vào SQL.
12. **Kiểm thử trong môi trường đích:** DNS, firewall, certificate, secret, quyền và query.
13. **Giám sát:** pool, session, latency, lỗi, lock wait và replication lag.
14. **Chuẩn bị failover/rotation:** xử lý connection cũ, secret mới và retry có kiểm soát.

### Checklist trước production

- [ ] Driver đúng DBMS, runtime và phiên bản.
- [ ] Connection string đúng cú pháp của driver.
- [ ] Host, port và database đã được xác minh.
- [ ] Secret lấy từ nguồn được bảo vệ.
- [ ] Không log password hoặc connection string đầy đủ.
- [ ] TLS mã hóa và xác minh server theo yêu cầu.
- [ ] Role runtime có quyền tối thiểu.
- [ ] Connect, pool, query và lock timeout được cấu hình riêng.
- [ ] Pool size tính trên toàn bộ instance và worker.
- [ ] Connection luôn được trả về pool.
- [ ] Transaction được commit/rollback rõ ràng.
- [ ] Session state được reset đúng.
- [ ] Query dùng parameter binding.
- [ ] Retry có giới hạn và thao tác ghi có cơ chế chống lặp phù hợp.
- [ ] Đã kiểm thử từ đúng container/host production.
- [ ] Có metrics và log để điều tra kết nối.

## 31. Bài tập tự kiểm tra

### Bài 1 — Driver và protocol

Driver PostgreSQL JDBC có phải là wire protocol PostgreSQL không?

**Gợi ý:** Không. JDBC driver là thư viện triển khai API JDBC và dùng PostgreSQL wire protocol để trao đổi với server.

### Bài 2 — JDBC và ODBC

Một công cụ báo cáo dùng ODBC để kết nối PostgreSQL. Có cần driver ODBC trên máy chạy công cụ không?

**Gợi ý:** Có. ODBC API cần driver ODBC tương ứng; DSN chỉ trỏ tới cấu hình nguồn dữ liệu, không thay thế driver.

### Bài 3 — SQLite

Vì sao chuỗi kết nối SQLite thường không có host và port?

**Gợi ý:** SQLite thường là thư viện nhúng mở tệp database trong tiến trình ứng dụng, không kết nối tới DBMS server qua wire protocol.

### Bài 4 — Connection string

Một password có ký tự @ trong PostgreSQL URI. Vì sao cần percent-encode?

**Gợi ý:** @ là ký tự phân cách trong URI. Nếu để nguyên trong thành phần password, parser có thể xác định sai ranh giới user/password và host.

### Bài 5 — TLS

sslmode=require và sslmode=verify-full trong libpq có khác nhau không?

**Gợi ý:** Có. require yêu cầu TLS nhưng không cung cấp mức xác minh hostname như verify-full; verify-full xác minh CA và hostname.

### Bài 6 — Timeout

Ứng dụng mở connection trong 200 ms nhưng query chạy 30 giây. connect_timeout có giải quyết query chậm không?

**Gợi ý:** Không. Cần query/statement timeout, phân tích execution plan, lock wait và tải server.

### Bài 7 — Pool sizing

Có 6 instance ứng dụng, mỗi instance pool tối đa 15 connection. Tổng số connection tiềm năng từ các pool này là bao nhiêu?

**Gợi ý:** 6 × 15 = 90, chưa tính worker, công cụ quản trị và dịch vụ khác.

### Bài 8 — Connection lifecycle

Ứng dụng mượn connection từ pool, chạy transaction rồi gặp exception. Cần làm gì trước khi trả connection?

**Gợi ý:** Rollback transaction nếu chưa kết thúc, đóng statement/cursor và trả connection về pool trong nhánh finally/context manager.

### Bài 9 — Session state

Một request chạy SET search_path rồi trả connection về pool. Rủi ro gì có thể xảy ra?

**Gợi ý:** Request tiếp theo có thể nhận session với search_path cũ nếu pool không reset. Cần reset session hoặc tránh thay đổi state kéo dài.

### Bài 10 — Prepared statement

Vì sao nên dùng tham số hóa thay vì nối email người dùng vào câu SQL?

**Gợi ý:** Tham số hóa tách dữ liệu khỏi cú pháp SQL, giúp tránh SQL injection và xử lý giá trị đúng theo kiểu dữ liệu.

### Bài 11 — Transaction pooling

Một ứng dụng dựa vào temporary table tồn tại giữa hai transaction. Điều gì cần kiểm tra khi chuyển sang transaction pooling?

**Gợi ý:** Client có thể nhận server connection khác ở transaction tiếp theo; trạng thái session như temporary table có thể không còn. Cần kiểm tra giới hạn pooling mode hoặc thay đổi thiết kế.

### Bài 12 — Failover

Ứng dụng mất kết nối ngay sau khi gửi một lệnh INSERT. Có nên retry ngay mà không kiểm tra trạng thái không?

**Gợi ý:** Không nên retry mù vì server có thể đã commit. Dùng idempotency key, unique constraint hoặc cơ chế kiểm tra trạng thái trước khi thử lại.

### Bài 13 — DNS và môi trường

Kết nối thành công từ laptop nhưng thất bại trong container production. Có thể kiểm tra những khác biệt nào?

**Gợi ý:** DNS, route, firewall/security group, proxy, CA certificate, secret, port, driver version và network policy của container.

### Bài 14 — Connection string và secret

Một ứng dụng ghi toàn bộ connection string vào log khi có lỗi. Rủi ro là gì và nên sửa ra sao?

**Gợi ý:** Log có thể làm lộ username/password hoặc token. Redact trường nhạy cảm và chỉ ghi endpoint, database, application name cùng mã lỗi cần thiết.

---

**Ghi nhớ:** Driver là thư viện thực thi API truy cập dữ liệu; wire protocol là quy tắc trao đổi client-server; connection string là cấu hình endpoint và tùy chọn kết nối. Ba khái niệm liên quan nhưng không thay thế nhau. Hãy chọn đúng driver và cú pháp chuỗi kết nối, dùng TLS có xác minh server, lấy secret từ nguồn được bảo vệ, cấp quyền tối thiểu và quản lý connection bằng pool có giới hạn. Transaction, timeout, parameter binding, session reset và retry phải được thiết kế cùng nhau để kết nối ứng dụng vừa an toàn vừa ổn định.
