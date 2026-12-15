# Connection pool: tái sử dụng kết nối và giới hạn số lượng

> **Chương:** Kết nối ứng dụng  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Một API nhận yêu cầu xem hồ sơ học viên cần truy vấn cơ sở dữ liệu. Mỗi lần tạo kết nối mới, ứng dụng có thể phải phân giải tên máy chủ, mở TCP, thương lượng TLS, xác thực và khởi tạo phiên DBMS. Nếu hàng trăm yêu cầu đến liên tiếp, việc mở rồi đóng một kết nối vật lý cho từng yêu cầu tạo thêm độ trễ và tải cho cả ứng dụng lẫn máy chủ cơ sở dữ liệu.

**Connection pool (bể kết nối)** giải quyết vấn đề bằng cách giữ một tập kết nối đã được tạo, cho phép các phần xử lý mượn kết nối khi cần và trả lại sau khi hoàn tất. Pool tái sử dụng kết nối, đồng thời giới hạn số kết nối mà một ứng dụng có thể mở tới DBMS. Khi tất cả kết nối đang được sử dụng, yêu cầu mới phải chờ hoặc nhận lỗi timeout theo chính sách của pool.

Pool giúp quản lý tài nguyên, nhưng bản thân nó không làm một truy vấn chậm trở nên nhanh, không thay thế giao dịch và cũng không cho phép nhiều yêu cầu dùng chung một kết nối đồng thời một cách tùy ý. Hiệu quả phụ thuộc vào kích thước pool, thời gian giữ kết nối, số instance ứng dụng, giới hạn DBMS và cách trả kết nối đúng vòng đời.

Bài học thuộc mô-đun **DATABASE_FUNDAMENTALS**, liên hệ với giao dịch, truy cập đồng thời, timeout, quản lý phiên, quyền truy cập và vận hành DBMS.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích connection pool và mô tả vòng đời mượn, sử dụng, trả kết nối.
2. Phân biệt kết nối vật lý, kết nối logic mà ứng dụng mượn và phiên làm việc DBMS.
3. Giải thích vì sao tái sử dụng kết nối giảm chi phí tạo phiên và vì sao pool phải giới hạn số lượng.
4. Ước lượng số kết nối tối đa từ số instance, số pool trên mỗi instance và giới hạn DBMS.
5. Chọn kích thước pool dựa trên thời gian giữ kết nối, lưu lượng, độ đồng thời và năng lực máy chủ.
6. Phân biệt acquisition timeout, connect timeout, query timeout, idle timeout và max lifetime.
7. Trả kết nối an toàn bằng cơ chế cleanup, rollback và đóng cursor/reader.
8. Nhận diện connection leak, pool exhaustion, stale connection và transaction giữ kết nối quá lâu.
9. Theo dõi pool qua active, idle, pending, wait time, timeout và các chỉ số DBMS.
10. Biết khi nào cần pool ở ứng dụng, proxy như PgBouncer hoặc cơ chế quản lý kết nối của framework.

## 1. Kết nối cơ sở dữ liệu và chi phí tạo kết nối

### 1.1. Kết nối là gì?

Khi ứng dụng kết nối tới DBMS qua mạng, thông thường hai bên thiết lập một kết nối truyền tải và một phiên làm việc. DBMS gắn phiên với người dùng, quyền, trạng thái session, transaction hiện tại và các tài nguyên cần thiết để xử lý câu lệnh.

Một kết nối có thể cần:

- Phân giải hostname và chọn địa chỉ mạng.
- Thiết lập TCP hoặc kênh truyền tải tương ứng.
- Thương lượng TLS nếu bật mã hóa.
- Xác thực tài khoản và kiểm tra quyền.
- Khởi tạo trạng thái session.
- Cấp phát tài nguyên phía máy chủ để xử lý phiên.
- Thiết lập các thông số như schema mặc định, timezone hoặc isolation mặc định.

Các bước và chi phí thực tế phụ thuộc driver, DBMS, mạng, TLS, cơ chế xác thực và hạ tầng. Với kết nối cục bộ hoặc embedded database, vòng đời có thể khác kết nối tới DBMS máy chủ.

### 1.2. Vì sao tạo kết nối cho từng yêu cầu thường không hiệu quả?

Giả sử một API xử lý 100 yêu cầu mỗi giây và mỗi yêu cầu chỉ cần truy vấn DB trong vài chục mili giây. Nếu mỗi yêu cầu tự tạo rồi hủy kết nối, hệ thống liên tục trả chi phí handshake và xác thực, dù thời gian dùng kết nối thực tế rất ngắn.

Tạo quá nhiều kết nối đồng thời cũng có thể:

- Tăng bộ nhớ và tài nguyên quản lý phiên ở DBMS.
- Tăng chi phí lập lịch và chuyển ngữ cảnh.
- Làm tăng số tiến trình/worker hoặc session cạnh tranh CPU và I/O.
- Làm cạn giới hạn kết nối của DBMS.
- Gây quá tải khi ứng dụng mở rộng số instance.

Tái sử dụng kết nối giúp giảm số lần tạo phiên và kiểm soát số phiên mà ứng dụng tiêu thụ.

### 1.3. Kết nối vật lý và kết nối được mượn

Trong cách triển khai phổ biến, pool giữ các kết nối tới DBMS. Khi code yêu cầu kết nối, pool cấp một handle/đối tượng kết nối cho phần xử lý. Khi phần xử lý đóng hoặc trả handle, pool đưa kết nối về trạng thái sẵn sàng để lần gọi sau sử dụng.

Vì vậy, thao tác close trong ứng dụng thường có nghĩa **trả kết nối về pool**, không nhất thiết đóng socket hoặc kết thúc phiên DBMS. Ý nghĩa chính xác phụ thuộc thư viện và cấu hình.

## 2. Connection pool hoạt động như thế nào?

### 2.1. Vòng đời mượn và trả kết nối

Một vòng đời điển hình:

1. Ứng dụng cần thực hiện thao tác DB.
2. Code yêu cầu một kết nối từ pool.
3. Nếu có kết nối rảnh, pool cấp ngay.
4. Nếu chưa có kết nối rảnh và chưa đạt giới hạn, pool có thể tạo kết nối mới.
5. Nếu đã đạt giới hạn, yêu cầu chờ trong hàng đợi hoặc nhận lỗi khi hết thời gian chờ.
6. Code thực hiện câu SQL và hoàn tất transaction.
7. Cursor, reader và tài nguyên liên quan được đóng.
8. Kết nối được trả về pool.
9. Pool có thể kiểm tra, reset trạng thái hoặc giữ kết nối cho lần sử dụng tiếp theo.

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant Pool as Connection pool
    participant DB as DBMS
    App->>Pool: Yêu cầu kết nối
    alt Có kết nối rảnh
        Pool-->>App: Cấp kết nối đã có
    else Chưa đạt giới hạn
        Pool->>DB: Tạo kết nối mới
        DB-->>Pool: Xác thực và mở phiên
        Pool-->>App: Cấp kết nối
    else Pool đã đầy
        Pool-->>App: Chờ trong hàng đợi
        App->>Pool: Request trước trả kết nối
        Pool-->>App: Cấp kết nối cho request đang chờ
    end
    App->>DB: Thực hiện SQL
    DB-->>App: Kết quả
    App->>Pool: Trả kết nối
```

### 2.2. Pool thường quản lý những trạng thái nào?

Tên gọi thay đổi theo thư viện, nhưng thường có các trạng thái:

- **Idle:** kết nối đang rảnh, có thể cấp cho người gọi.
- **Active / in use:** kết nối đã được mượn.
- **Creating:** pool đang mở kết nối mới.
- **Pending / waiting:** yêu cầu đang chờ kết nối.
- **Closed / broken:** kết nối đã đóng hoặc không còn sử dụng được.

Không phải mọi thư viện đều hiển thị tất cả trạng thái. Một số pool còn theo dõi thời điểm tạo, thời điểm dùng gần nhất, số lần sử dụng, lỗi kiểm tra sức khỏe và thời gian checkout.

### 2.3. Một kết nối không phải tài nguyên dùng chung tùy ý

Trong mô hình pool thông thường, một kết nối đang được mượn thuộc về một đơn vị xử lý tại một thời điểm. Hai request không nên cùng dùng một connection object để gửi câu lệnh xen kẽ, vì transaction và session state có thể bị trộn lẫn.

Pool cho phép **nhiều request khác nhau dùng lại cùng một kết nối theo thời gian**, sau khi request trước đã trả nó về. Nó không mặc nhiên cho phép nhiều luồng thực thi SQL đồng thời trên cùng một session.

## 3. Pool giải quyết vấn đề gì và không giải quyết vấn đề gì?

| Pool giúp | Pool không tự làm |
|---|---|
| Tái sử dụng kết nối đã xác thực | Tối ưu execution plan của truy vấn |
| Giảm số lần mở/đóng phiên | Sửa SQL thiếu index |
| Giới hạn số kết nối từ một ứng dụng | Giới hạn tổng kết nối của mọi ứng dụng nếu có nhiều pool |
| Điều phối request khi hết kết nối | Tăng năng lực CPU, I/O hoặc bộ nhớ DBMS |
| Phát hiện hoặc loại bỏ một số kết nối lỗi | Đảm bảo mọi lỗi mạng đều có thể retry an toàn |
| Đo thời gian chờ và mức sử dụng kết nối | Thay thế transaction, khóa hoặc isolation level |

Pool là lớp quản lý tài nguyên kết nối. Nếu câu truy vấn chạy 20 giây và giữ connection trong suốt thời gian đó, pool vẫn bị chiếm trong 20 giây. Cần tối ưu truy vấn và rút ngắn thời gian giữ kết nối, không chỉ tăng số lượng connection.

## 4. Pool ở ứng dụng và proxy kết nối

### 4.1. Application-side pool

Nhiều thư viện tạo pool ngay trong tiến trình ứng dụng:

- Node.js dùng pg.Pool hoặc pool của driver tương ứng.
- Java dùng HikariCP, Apache DBCP hoặc pool của framework.
- Python có thể dùng Psycopg pool, SQLAlchemy pool hoặc pool của driver.
- .NET thường có connection pooling tích hợp trong provider như ADO.NET cho SQL Server.

Mỗi tiến trình/instance thường có pool riêng. Nếu một dịch vụ chạy 8 container, không nên chỉ nhìn cấu hình pool của một container để tính tổng kết nối.

### 4.2. Connection proxy / pooler

Một proxy như PgBouncer có thể nhận nhiều kết nối client từ ứng dụng rồi quản lý một tập kết nối backend tới PostgreSQL. Proxy giúp tập trung giới hạn và tái sử dụng kết nối ở tầng giữa.

```mermaid
flowchart TB
    A1["Instance ứng dụng 1"]
    A2["Instance ứng dụng 2"]
    A3["Worker nền"]
    P1["Pool trong từng ứng dụng"]
    PX["Connection proxy / pooler"]
    DB["DBMS"]
    A1 --> P1
    A2 --> P1
    A3 --> P1
    P1 --> PX --> DB
```

Sơ đồ chỉ minh họa một topology có proxy; một hệ thống có thể không cần proxy hoặc có nhiều tầng pool. Nếu dùng proxy, cần phân biệt số kết nối client tới proxy với số kết nối backend proxy mở tới DBMS.

### 4.3. Session pooling và transaction pooling

Một số pooler có nhiều chế độ:

- **Session pooling:** một client được gắn với một backend trong toàn phiên; trạng thái session có thể tồn tại theo phiên đó.
- **Transaction pooling:** backend chỉ được gắn trong thời gian transaction; sau commit/rollback, backend có thể được cấp cho client khác.
- **Statement pooling:** backend được cấp theo từng câu lệnh trong những hệ thống hỗ trợ; không phù hợp với nhiều luồng SQL cần transaction nhiều câu lệnh.

Transaction pooling có thể làm thay đổi kỳ vọng về trạng thái session. Những tính năng như temporary table, session-level SET, advisory lock theo session, LISTEN/NOTIFY, cursor giữ qua nhiều câu lệnh hoặc prepared statement có thể cần cấu hình hỗ trợ cụ thể hoặc không phù hợp. Phải kiểm tra tài liệu và phiên bản pooler trước khi chọn chế độ.

## 5. Vì sao phải giới hạn số kết nối?

### 5.1. DBMS có giới hạn tài nguyên

Mỗi session có thể tiêu thụ bộ nhớ, cấu trúc quản lý, worker hoặc tài nguyên khác. Khi quá nhiều kết nối cùng hoạt động, DBMS có thể dành nhiều tài nguyên cho việc quản lý phiên thay vì thực thi công việc hữu ích.

Ví dụ PostgreSQL có giới hạn cấu hình max_connections; MySQL có max_connections; SQL Server và Oracle cũng có cơ chế quản lý số phiên/kết nối. Tên tham số và cách tính tài nguyên khác nhau theo sản phẩm.

### 5.2. Pool giới hạn số kết nối của một phạm vi

Nếu một tiến trình có pool tối đa 12 kết nối, pool đó không tự mở vô hạn kết nối khi có 500 request. Tối đa 12 request có thể đồng thời mượn kết nối từ pool đó; những request khác chờ hoặc timeout, trừ khi ứng dụng tạo thêm pool hoặc kết nối ngoài pool.

Giới hạn chỉ có ý nghĩa khi mọi đường truy cập DB dùng đúng pool. Nếu một phần code tự tạo kết nối riêng, số kết nối thật có thể vượt cấu hình dự kiến.

### 5.3. Nhiều instance làm tổng số kết nối tăng

Giả sử:

- 6 instance ứng dụng.
- Mỗi instance có một pool tối đa 12 kết nối.
- Có 2 worker nền, mỗi worker cũng có pool tối đa 4 kết nối.

Số kết nối ứng dụng có thể mở tối đa là:

```text
6 × 12 + 2 × 4 = 80 kết nối
```

Đây chưa tính dịch vụ khác, migration, giám sát, DBA, replication hoặc kết nối trực tiếp ngoài pool.

Cần tính **tổng trên toàn hệ thống**, không chỉ cấu hình một container.

## 6. Ước lượng kích thước pool

Không có một con số tối ưu áp dụng cho mọi ứng dụng. Pool size phải dựa trên thời gian giữ kết nối, lưu lượng, mức đồng thời, năng lực DBMS và giới hạn tổng kết nối.

### 6.1. Tính ngân sách kết nối

Một công thức lập kế hoạch đơn giản:

```text
C_total_app =
    N_instances × N_pools_per_instance × Pool_max
    + C_background
    + C_other_clients
```

Trong đó:

- N_instances: số instance ứng dụng đồng thời.
- N_pools_per_instance: số pool độc lập trên mỗi instance, ví dụ mỗi DB hoặc mỗi credential có pool riêng.
- Pool_max: giới hạn mỗi pool.
- C_background: kết nối từ worker, scheduler hoặc job nền.
- C_other_clients: kết nối từ dịch vụ khác, migration, monitoring và công cụ vận hành.

Ngân sách phải thấp hơn giới hạn DBMS, đồng thời chừa chỗ cho quản trị, phục hồi và các thành phần không thuộc ứng dụng đang xét.

### 6.2. Ví dụ ngân sách

Giả sử DBMS cho phép tối đa 120 kết nối. Nhóm vận hành dự kiến dành:

| Nhóm | Kết nối dự kiến |
|---|---:|
| Quản trị, giám sát và dự phòng | 15 |
| Dịch vụ khác | 20 |
| Worker nền | 10 |
| **Ngân sách còn lại cho API** | **75** |

Nếu API có 5 instance và mỗi instance chỉ có một pool, mức tối đa trung bình mỗi pool cần không vượt:

```text
75 / 5 = 15 kết nối mỗi instance
```

Đây chỉ là ngân sách trần theo phép chia. Nó chưa chứng minh 15 là kích thước tối ưu. Nếu DBMS chỉ xử lý hiệu quả 40 truy vấn hoạt động đồng thời, cấu hình pool 75 có thể làm tăng tranh chấp và độ trễ.

### 6.3. Dùng thời gian giữ kết nối để ước lượng độ đồng thời

Định luật Little có thể dùng để ước lượng số kết nối đang được mượn trung bình trong hệ thống ổn định:

```text
L = λ × W
```

Trong đó:

- L: số kết nối đang được mượn trung bình.
- λ: số lượt mượn connection (checkout) hoàn tất mỗi giây.
- W: thời gian trung bình từ lúc mượn đến lúc trả connection, tính bằng giây.

Ví dụ ứng dụng hoàn tất 60 lượt mượn/trả connection mỗi giây; mỗi lượt giữ kết nối trung bình 0,08 giây:

```text
L = 60 × 0.08 = 4.8 kết nối
```

Con số 4,8 là mức trung bình lý thuyết theo các giả định đó. Thực tế cần xem peak traffic, phân bố thời gian, transaction dài, truy vấn chậm và mức dự phòng. Nếu connection bị giữ 0,5 giây do code gọi dịch vụ ngoài khi transaction đang mở, số kết nối cần sẽ tăng đáng kể.

### 6.4. Không lấy số worker web làm pool size một cách máy móc

Một ứng dụng có 100 worker không nhất thiết cần pool 100 kết nối. Nhiều worker có thể đang xử lý cache, gọi API hoặc thực hiện tác vụ không cần DB. Ngược lại, một số workload có truy vấn dài hoặc transaction nhiều bước có thể cần cách phân bổ khác.

Hãy đo:

- Tần suất thao tác DB.
- Thời gian checkout đến release.
- Số kết nối active theo thời gian.
- Số request chờ pool.
- Độ trễ truy vấn và mức tải DBMS.
- Số instance tăng/giảm theo autoscaling.

### 6.5. Pool quá lớn và quá nhỏ

| Pool quá nhỏ | Pool quá lớn |
|---|---|
| Request phải xếp hàng dù DBMS còn năng lực | DBMS có thể bị quá nhiều phiên đồng thời |
| Acquisition timeout tăng | Tăng bộ nhớ và chi phí quản lý session |
| Throughput bị giới hạn bởi số slot pool | Tăng cạnh tranh CPU, I/O, lock và context switching |
| Có thể không tận dụng đủ DBMS | Có thể làm p95/p99 xấu hơn và gây quá tải dây chuyền |

Tăng pool size chỉ có ích khi pool đang là nút thắt và DBMS còn đủ năng lực xử lý thêm công việc. Nếu DBMS đã bão hòa, tăng kết nối thường làm tình hình xấu hơn.

## 7. Các tham số cấu hình thường gặp

Tên tham số khác nhau giữa thư viện. Hãy đọc tài liệu của đúng driver/framework và phiên bản đang chạy.

| Tham số | Ý nghĩa | Khi cần chú ý |
|---|---|---|
| **Minimum idle / min size** | Số kết nối rảnh tối thiểu pool cố gắng duy trì | Khởi động nhanh hơn nhưng có thể giữ kết nối không cần thiết |
| **Maximum pool size / max size** | Số kết nối tối đa pool quản lý | Phải tính tổng qua mọi instance và pool |
| **Acquisition / connection timeout** | Thời gian chờ mượn kết nối | Hết hạn khi pool không cấp được slot |
| **Connect timeout** | Thời gian mở kết nối mới tới DBMS | Không giống thời gian chờ trong hàng đợi pool |
| **Idle timeout** | Thời gian kết nối rảnh trước khi pool có thể loại bỏ | Giảm kết nối rảnh nhưng không nên tạo churn liên tục |
| **Max lifetime** | Tuổi thọ tối đa của một kết nối trước khi pool thay thế | Nên xét giới hạn của DB/proxy và chu kỳ vận hành |
| **Validation / keepalive** | Cách kiểm tra hoặc giữ kết nối còn sống | Hữu ích khi mạng/proxy đóng kết nối nhàn rỗi |
| **Leak detection** | Cảnh báo kết nối được mượn quá lâu | Công cụ chẩn đoán; không tự thu hồi mọi leak |
| **Initialization / reset** | Thiết lập hoặc khôi phục trạng thái session | Tránh để request sau nhận trạng thái của request trước |

### 7.1. Acquisition timeout không phải query timeout

Nếu pool đầy, request chờ kết nối và hết thời gian acquisition timeout thì câu SQL có thể **chưa được gửi tới DBMS**.

Nếu đã có kết nối nhưng câu SQL chạy lâu, đó là vấn đề query/statement timeout hoặc hiệu năng truy vấn. Hai tình huống cần chẩn đoán khác nhau.

### 7.2. Idle timeout và max lifetime khác nhau

- Idle timeout xét thời gian kết nối không được dùng.
- Max lifetime xét tổng tuổi thọ kết nối kể từ lúc được tạo, bất kể có được sử dụng thường xuyên hay không.

Một kết nối có thể chưa đạt idle timeout nhưng vẫn được thay khi chạm max lifetime. Ngược lại, kết nối mới tạo nhưng không được dùng có thể bị loại vì idle timeout.

### 7.3. Chọn max lifetime theo hạ tầng

Một DB proxy, load balancer hoặc firewall có thể đóng kết nối sau một khoảng thời gian. Pool nên xoay vòng kết nối trước ngưỡng hạ tầng đó với khoảng đệm phù hợp, nếu thư viện hỗ trợ. Không đặt max lifetime quá ngắn khiến pool liên tục tạo kết nối mới.

Nếu nhiều instance cùng khởi động hoặc xoay vòng kết nối tại đúng một thời điểm, DBMS có thể nhận một đợt kết nối mới đột biến. Một số pool có jitter hoặc chiến lược tạo kết nối dần để giảm hiện tượng này.

## 8. Ví dụ cấu hình và sử dụng pool

Các con số dưới đây chỉ minh họa cách cấu hình. Giá trị triển khai phải dựa trên ngân sách kết nối và tải đo được.

### 8.1. Node.js với node-postgres

Tạo một pool dùng chung trong vòng đời tiến trình:

```javascript
const { Pool } = require("pg");

const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
  max: 10,
  idleTimeoutMillis: 30000,
  connectionTimeoutMillis: 2000
});

async function findStudent(studentCode) {
  const result = await pool.query(
    "SELECT student_id, full_name FROM students WHERE student_code = $1",
    [studentCode]
  );

  return result.rows[0] ?? null;
}

async function shutdown() {
  await pool.end();
}
```

pool.query() tự mượn và trả client sau khi truy vấn hoàn tất. Đây là cách thuận tiện cho một câu lệnh độc lập.

Nếu cần nhiều câu lệnh trong cùng transaction, phải mượn một client và dùng client đó cho toàn bộ transaction:

```javascript
async function createEnrollment(studentId, courseId) {
  const client = await pool.connect();
  let releaseError;

  try {
    await client.query("BEGIN");

    const result = await client.query(
      "INSERT INTO enrollments (student_id, course_id) VALUES ($1, $2) RETURNING enrollment_id",
      [studentId, courseId]
    );

    await client.query("COMMIT");
    return result.rows[0].enrollment_id;
  } catch (error) {
    try {
      await client.query("ROLLBACK");
    } catch (rollbackError) {
      // Đánh dấu kết nối lỗi để pool loại bỏ khi release.
      releaseError = rollbackError;
    }
    throw error;
  } finally {
    client.release(releaseError);
  }
}
```

Không dùng pool.query() riêng lẻ cho từng câu trong cùng transaction, vì các câu lệnh có thể được thực hiện trên các client khác nhau. Với client đã mượn, luôn release trong finally. Khi ứng dụng dừng, gọi pool.end() một lần trong quy trình shutdown, không gọi sau mỗi request.

### 8.2. Python với Psycopg 3 và psycopg_pool

```python
from psycopg_pool import ConnectionPool

pool = ConnectionPool(
    conninfo=DATABASE_URL,
    min_size=2,
    max_size=10,
    timeout=2
)

def find_student(student_code):
    with pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT student_id, full_name "
                "FROM students WHERE student_code = %s",
                (student_code,)
            )
            return cur.fetchone()

def shutdown():
    pool.close()
```

Context manager của pool mượn kết nối và trả lại khi khối with kết thúc. Với cách quản lý transaction mặc định của Psycopg, khối kết nối sẽ commit khi hoàn tất thành công và rollback khi có exception; hãy kiểm tra cấu hình autocommit và transaction mode của ứng dụng. Không giữ connection trong lúc chờ người dùng hoặc gọi dịch vụ mạng.

### 8.3. Java với HikariCP

```java
HikariConfig config = new HikariConfig();

config.setJdbcUrl(System.getenv("JDBC_URL"));
config.setUsername(System.getenv("DB_USER"));
config.setPassword(System.getenv("DB_PASSWORD"));

config.setMaximumPoolSize(10);
config.setMinimumIdle(2);
config.setConnectionTimeout(2000);
config.setIdleTimeout(600000);
config.setMaxLifetime(1800000);

HikariDataSource dataSource = new HikariDataSource(config);

try (Connection connection = dataSource.getConnection()) {
    try (PreparedStatement statement =
             connection.prepareStatement(
                 "SELECT student_id FROM students WHERE student_code = ?")) {
        statement.setString(1, studentCode);

        try (ResultSet result = statement.executeQuery()) {
            if (result.next()) {
                long studentId = result.getLong("student_id");
            }
        }
    }
}

// Khi ứng dụng dừng:
dataSource.close();
```

Đóng Connection trong try-with-resources trả connection về HikariCP. maximumPoolSize là giới hạn của pool trong instance này; nếu có nhiều instance, tổng số kết nối tiềm năng là tổng tất cả pool. maxLifetime và idleTimeout cần phù hợp với DBMS/proxy và workload.

### 8.4. .NET với ADO.NET

Với provider SQL Server, ADO.NET thường có connection pooling tích hợp. Mẫu sử dụng:

```csharp
const string connectionString =
    "Server=db.example;Database=Learning;Integrated Security=true;" +
    "Pooling=true;Min Pool Size=2;Max Pool Size=20;";

using (var connection = new SqlConnection(connectionString))
{
    connection.Open();

    using (var command = new SqlCommand(
        "SELECT StudentId FROM dbo.Students WHERE StudentCode = @code",
        connection))
    {
        command.Parameters.Add("@code", SqlDbType.NVarChar, 24).Value =
            studentCode;

        var studentId = command.ExecuteScalar();
    }
}
```

Khi SqlConnection được dispose, kết nối thường được trả về pool của provider. Pooling được quản lý theo connection string và một số thông tin nhận dạng; nhiều connection string khác nhau có thể tạo nhiều pool riêng. Không mở connection mới cho mọi thao tác nếu có thể dùng lại cơ chế pool của provider.

## 9. Quản lý transaction và trạng thái session trước khi trả kết nối

Đây là phần rất quan trọng: connection pool tái sử dụng **session**, nên trạng thái còn sót lại từ người dùng trước có thể ảnh hưởng người dùng sau nếu không được reset đúng cách.

### 9.1. Luôn kết thúc transaction

Trước khi trả kết nối:

- Commit nếu toàn bộ nghiệp vụ thành công.
- Rollback nếu có lỗi hoặc thao tác chưa hoàn tất.
- Không trả kết nối trong trạng thái transaction còn mở.
- Nếu connection bị hỏng hoặc không thể rollback, để pool/driver loại bỏ thay vì tái sử dụng như kết nối sạch.

Transaction mở lâu có thể giữ khóa, snapshot, bộ nhớ hoặc tài nguyên khác và làm các request khác phải chờ.

### 9.2. Đóng cursor, reader và result set

Một số driver giữ connection cho tới khi cursor/reader/result set được đóng hoặc dữ liệu được đọc hết. Không chỉ trả connection mà bỏ quên các đối tượng con.

Dùng with, try-with-resources, using, finally hoặc cơ chế tương đương của ngôn ngữ để cleanup ngay cả khi có exception.

### 9.3. Trạng thái session có thể rò rỉ qua lần mượn tiếp theo

Các ví dụ trạng thái có thể ảnh hưởng request khác:

- SET search_path hoặc schema mặc định.
- Thay đổi role hoặc quyền session.
- Thay đổi timezone, isolation level hoặc các tham số session.
- Temporary table.
- Session-level advisory lock.
- Biến session hoặc cấu hình riêng của DBMS.
- Prepared statement hoặc cursor có vòng đời theo session.

Một số pool reset session tự động khi trả kết nối; một số driver chỉ reset một phần; một số chế độ proxy có hành vi khác. **Không giả định mọi trạng thái đều được reset giống nhau.** Hãy đọc tài liệu và chủ động reset những trạng thái ứng dụng thay đổi.

Nếu có thể, ưu tiên thiết lập theo transaction như SET LOCAL trong PostgreSQL thay vì thay đổi session kéo dài.

### 9.4. Không giữ connection trong lúc làm việc ngoài DB

Ví dụ không nên:

1. Mượn connection.
2. Bắt đầu transaction.
3. Cập nhật một hàng.
4. Gọi API thanh toán bên ngoài và chờ vài giây.
5. Sau đó mới commit.

Trong thời gian chờ API, connection và transaction vẫn bị giữ. Nếu dịch vụ ngoài chậm, pool có thể cạn và khóa DB bị giữ lâu.

Thiết kế lại ranh giới transaction, dùng outbox/saga hoặc quy trình phối hợp phù hợp với nghiệp vụ khi cần gọi dịch vụ ngoài.

## 10. Connection leak và pool exhaustion

### 10.1. Connection leak

**Connection leak** xảy ra khi code mượn connection nhưng không trả lại. Các nguyên nhân phổ biến:

- Không gọi release(), close() hoặc dispose ở nhánh lỗi.
- Quên đóng reader, cursor hoặc result set.
- Trả connection chỉ khi code chạy thành công.
- Một đường xử lý exception thoát khỏi hàm trước khi cleanup.
- Streaming response giữ connection lâu hơn dự kiến.
- Transaction mở rồi chờ tác vụ bên ngoài.

Leak thường tích lũy theo thời gian: ban đầu hệ thống bình thường, sau đó số connection active tăng dần dù lưu lượng không đổi.

### 10.2. Pool exhaustion

Pool exhaustion xảy ra khi tất cả slot kết nối đang được mượn hoặc đang tạo, khiến yêu cầu mới không thể nhận connection ngay.

Dấu hiệu:

- Số active đạt maximum liên tục.
- Số pending/waiting tăng.
- Acquisition timeout xuất hiện.
- Request API chậm trước khi câu SQL bắt đầu.
- DBMS không nhất thiết có CPU cao; vấn đề có thể nằm ở connection bị giữ lâu trong ứng dụng.

### 10.3. Phân biệt pool exhaustion với DBMS quá tải

| Quan sát | Có thể chỉ ra |
|---|---|
| Pool active đạt max, pending cao, DBMS còn nhàn | Kết nối bị giữ lâu, pool quá nhỏ hoặc code leak |
| Pool active cao, DBMS CPU/I/O cũng cao | DBMS có thể đang bão hòa bởi truy vấn |
| Acquisition timeout nhưng không có query tương ứng ở DBMS | Request có thể chưa lấy được connection |
| Query latency cao, active không nhất thiết đạt max | SQL chậm, I/O hoặc lock wait |
| Active tăng nhưng số request giảm | Leak, transaction idle hoặc thao tác bị treo |

Cần kết hợp metric của pool với pg_stat_activity, công cụ monitor của DBMS và trace ở ứng dụng.

## 11. Timeout và xử lý kết nối lỗi

Không gộp mọi timeout thành một loại. Mỗi timeout bảo vệ một giai đoạn khác nhau.

| Timeout | Giai đoạn | Câu hỏi chẩn đoán |
|---|---|---|
| **Pool acquisition timeout** | Chờ mượn connection | Có kết nối rảnh không? Active có chạm max? |
| **Connect timeout** | Tạo kết nối mới | DBMS/network/TLS/auth có phản hồi không? |
| **Socket/network timeout** | Giao tiếp sau khi kết nối | Mạng hoặc máy chủ có bị gián đoạn không? |
| **Query/statement timeout** | DBMS thực thi câu lệnh | SQL chậm, lock wait hay tài nguyên DBMS? |
| **Transaction timeout** | Giao dịch đang mở | Transaction có giữ tài nguyên quá lâu không? |
| **Idle timeout** | Kết nối rảnh | Pool có nên loại kết nối không dùng? |

### 11.1. Khi kết nối bị stale

Một connection đang idle có thể bị đóng bởi DBMS, proxy, firewall hoặc mạng. Lần mượn tiếp theo có thể gặp lỗi socket.

Pool có thể hỗ trợ validation, keepalive, max lifetime hoặc loại bỏ kết nối khi phát hiện lỗi. Cách kiểm tra phụ thuộc driver; không nhất thiết phải gửi SELECT 1 trước mọi truy vấn vì thao tác đó cũng tạo thêm round trip.

### 11.2. Không tự động retry mọi lỗi

Có thể cần retry khi gặp một số lỗi tạm thời, nhưng phải phân loại:

- Kết nối hỏng trước khi câu lệnh được gửi: có thể lấy connection mới và thử lại theo chính sách.
- Deadlock hoặc serialization failure: thường rollback và thử lại toàn bộ transaction nếu nghiệp vụ cho phép.
- Lỗi cú pháp, quyền hoặc vi phạm ràng buộc: không retry vô điều kiện.
- Mất kết nối trong lúc commit: kết quả commit có thể không rõ; cần idempotency key hoặc tra cứu trạng thái trước khi lặp nghiệp vụ.

Không retry vô hạn. Retry dồn dập khi DBMS đang quá tải có thể làm hệ thống quá tải nặng hơn.

### 11.3. Kết nối bị lỗi phải được loại bỏ đúng cách

Nếu driver đánh dấu connection hỏng, hãy để pool xử lý theo API. Không cố trả một connection không còn dùng được vào trạng thái idle sạch. Cũng không tự đóng socket bên dưới khi pool vẫn nghĩ connection còn hợp lệ, trừ khi thư viện yêu cầu thao tác đó.

## 12. Tính toán tổng kết nối trong hệ thống mở rộng

### 12.1. Ví dụ nhiều dịch vụ

Giả sử hệ thống có:

| Thành phần | Số instance | Max pool mỗi instance | Tổng tối đa |
|---|---:|---:|---:|
| API học viên | 5 | 8 | 40 |
| API đăng ký | 4 | 10 | 40 |
| Worker nền | 3 | 3 | 9 |
| Dịch vụ báo cáo | 2 | 5 | 10 |
| **Tổng** | | | **99** |

Nếu DBMS có giới hạn 120 kết nối, 99 slot pool đã chiếm phần lớn ngân sách. Còn phải chừa cho monitoring, migration, DBA, failover, tác vụ vận hành và những dịch vụ khác.

### 12.2. Autoscaling làm ngân sách thay đổi

Nếu autoscaler tăng API học viên từ 5 lên 12 instance, tổng pool tối đa tăng thêm:

```text
(12 - 5) × 8 = 56 kết nối
```

Một DBMS có thể bị cạn kết nối ngay khi ứng dụng tự mở rộng để xử lý lưu lượng. Cần đặt giới hạn replica, điều chỉnh pool max theo số instance tối đa hoặc dùng proxy/pooler phù hợp.

### 12.3. Pool per tenant hoặc per credential

Nếu mỗi tenant tạo một pool hoặc mỗi connection string khác nhau tạo một pool riêng, số pool có thể tăng nhanh. Nhiều thư viện nhận diện pool dựa trên connection string, credential hoặc cấu hình; chi tiết phụ thuộc provider.

Trước khi thiết kế multi-tenant, cần xác định:

- Có bao nhiêu DB/credential khác nhau?
- Có tạo pool theo tenant không?
- Pool có được đóng khi tenant ngừng hoạt động không?
- Có giới hạn tổng số pool và kết nối không?
- Có cách chia sẻ an toàn theo cùng quyền truy cập không?

Không chia sẻ cùng connection/session giữa các tenant nếu điều đó có thể làm rò rỉ trạng thái hoặc dữ liệu.

## 13. Pooling với PostgreSQL và PgBouncer

### 13.1. Khi nào cần pooler bên ngoài?

PostgreSQL thường tạo backend process cho mỗi kết nối client. Với số lượng ứng dụng instance lớn hoặc workload có nhiều kết nối ngắn, PgBouncer có thể gom nhiều client vào một tập backend nhỏ hơn.

Ứng dụng có thể có pool client cục bộ, sau đó kết nối tới PgBouncer. PgBouncer quản lý pool backend tới PostgreSQL. Cần tính cả hai tầng và tránh cấu hình mỗi tầng quá lớn.

### 13.2. Chọn pool mode

| Mode | Đặc điểm | Lưu ý |
|---|---|---|
| Session | Backend gắn với client trong toàn session | Tương thích hơn với trạng thái session |
| Transaction | Backend gắn trong transaction | Có thể hạn chế session state giữa các transaction |
| Statement | Backend cấp theo câu lệnh | Không phù hợp với transaction nhiều câu lệnh |

Trong transaction pooling, không giả định SET ở ngoài transaction sẽ tồn tại ở lần mượn backend kế tiếp. Temporary table, session advisory lock, cursor, LISTEN và một số prepared statement có thể không hoạt động theo kỳ vọng nếu không có hỗ trợ/configuration tương ứng.

### 13.3. Pooler không thay thế pool trong ứng dụng trong mọi trường hợp

Pool ứng dụng vẫn có thể giúp giới hạn số request đồng thời được phép dùng DB và giảm overhead tạo kết nối client tới proxy. Pooler giúp tập trung backend. Cấu hình cần tránh tạo nhiều tầng hàng đợi không quan sát được; đo wait time ở cả ứng dụng lẫn proxy.

## 14. Giám sát connection pool

Chỉ nhìn số kết nối DBMS chưa đủ. Cần theo dõi cả trạng thái pool trong ứng dụng.

### 14.1. Metric quan trọng

| Metric | Ý nghĩa | Dấu hiệu cần điều tra |
|---|---|---|
| **Active / in-use** | Số connection đang được mượn | Luôn ở mức max |
| **Idle** | Số connection sẵn sàng | Bằng 0 trong thời gian dài |
| **Total** | Tổng connection hiện có | Tăng bất thường |
| **Max** | Giới hạn pool | Quá thấp hoặc quá cao so với ngân sách |
| **Pending / waiters** | Số request đang chờ connection | Tăng liên tục |
| **Acquisition wait time** | Thời gian chờ lấy connection | p95/p99 tăng |
| **Acquisition timeout count** | Số lần hết hạn chờ pool | Tăng theo đợt tải |
| **Connection creation rate** | Tần suất mở connection mới | Tạo/đóng liên tục |
| **Validation failure** | Kết nối không qua kiểm tra | Có thể có stale connection |
| **Checkout duration** | Thời gian từ lúc mượn tới lúc trả | Cao bất thường hoặc có đuôi dài |
| **Leak warning** | Kết nối bị giữ lâu hơn ngưỡng chẩn đoán | Có thể thiếu cleanup hoặc transaction dài |

### 14.2. Kết hợp với metric DBMS

Theo dõi thêm:

- Số session/connection hiện tại và giới hạn.
- Số transaction đang chạy và transaction idle.
- Query latency p50/p95/p99.
- Lock wait và deadlock.
- CPU, memory, I/O, cache hit và throughput.
- Số truy vấn đang hoạt động và truy vấn chờ.
- Số kết nối bị từ chối hoặc xác thực thất bại.

### 14.3. Dashboard và cảnh báo

Một dashboard hữu ích có thể đặt cạnh nhau:

- Pool active/max.
- Pending requests.
- Acquisition wait p95.
- Acquisition timeout rate.
- DBMS active sessions.
- Query latency p95.
- CPU/I/O và lock wait.

Nếu active đạt max, pending tăng và acquisition wait tăng trong khi DBMS CPU thấp, hãy điều tra connection leak hoặc thời gian giữ connection trong ứng dụng. Nếu DBMS CPU/I/O và query latency cùng tăng, cần xem workload và truy vấn trước khi tăng pool.

Không đặt cảnh báo chỉ theo phần trăm pool sử dụng trong một khoảnh khắc; hãy xem xu hướng, thời gian kéo dài và ảnh hưởng request.

## 15. Kiểm thử pool trước khi phát hành

Một pool cấu hình đúng phải được kiểm thử trong điều kiện bình thường, tải cao và lỗi.

| Kiểm thử | Cách thực hiện | Kết quả mong đợi |
|---|---|---|
| Tải bình thường | Gửi request có truy vấn ngắn | Connection được mượn/trả ổn định |
| Pool đầy | Tăng số request đồng thời vượt max | Số connection không vượt giới hạn pool; request chờ hoặc timeout đúng chính sách |
| Connection leak | Mô phỏng nhánh code không cleanup trong test | Metric active tăng, leak detector hoặc test phát hiện |
| Lỗi giữa transaction | Gây exception sau một câu lệnh | Transaction rollback và connection được trả sạch |
| DBMS restart/failover | Ngắt kết nối thử nghiệm | Connection hỏng bị loại; pool tạo kết nối mới theo chính sách |
| Idle connection bị đóng | Để kết nối idle lâu hơn giới hạn môi trường | Pool phát hiện/loại stale connection |
| Autoscaling | Tăng số instance mô phỏng | Tổng pool không vượt ngân sách DBMS |
| Shutdown | Dừng ứng dụng có kết nối đang dùng | Pool đóng có kiểm soát, tác vụ hoàn tất hoặc bị hủy theo timeout |
| Multi-tenant | Thực hiện request với nhiều tenant | Không rò rỉ session state hoặc dữ liệu giữa tenant |

### 15.1. Kiểm tra transaction state sau lỗi

Sau một request cố ý gây exception:

1. Xác minh rollback đã xảy ra.
2. Trả connection về pool.
3. Mượn lại connection.
4. Thực hiện truy vấn đơn giản và xác minh không còn transaction lỗi.
5. Kiểm tra session state đã được reset theo thiết kế.

### 15.2. Kiểm tra dưới tải

Tải kiểm thử cần phản ánh:

- Lưu lượng trung bình và peak.
- Thời gian truy vấn thực tế.
- Tỷ lệ đọc/ghi.
- Transaction ngắn và dài.
- Số instance tối đa.
- Tác vụ nền chạy đồng thời.
- Độ trễ mạng và hành vi autoscaling.

Đo throughput, latency, acquisition wait, timeout và DBMS utilization. Không chỉ đo số request hoàn thành.

## 16. Bảo mật và vận hành an toàn

### 16.1. Bảo vệ thông tin xác thực

- Lấy credential từ secret manager hoặc cơ chế cấu hình bảo mật.
- Không commit password/connection string chứa bí mật vào source control.
- Không ghi toàn bộ connection string vào log.
- Dùng TLS khi yêu cầu bảo mật đường truyền.
- Xoay vòng credential theo quy trình mà không tạo đợt kết nối mới quá lớn.

### 16.2. Tách pool theo quyền

Pool thường gắn với một nhóm credential và quyền session. Nếu API đọc và worker ghi dùng quyền khác nhau, nên giữ cấu hình/pool phù hợp với ranh giới quyền. Không dùng một tài khoản DB quyền rộng cho mọi thành phần chỉ để tiện chia sẻ pool.

### 16.3. Không để session state làm rò rỉ tenant

Nếu ứng dụng đặt tenant/schema/role ở session, phải reset trước khi trả connection hoặc dùng cơ chế transaction-local phù hợp. Nếu không, request sau có thể kế thừa context của request trước.

### 16.4. Shutdown có kiểm soát

Khi tiến trình dừng:

1. Ngừng nhận request mới.
2. Chờ request đang xử lý trong giới hạn shutdown.
3. Hoàn tất hoặc rollback transaction còn mở.
4. Đóng pool theo API của thư viện.
5. Ghi nhận các thao tác chưa hoàn tất để xử lý lại an toàn nếu cần.

Không đóng pool sau mỗi request; pool thường sống cùng tiến trình ứng dụng.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Đóng connection trong code luôn đóng socket DBMS.” | Với pool, close/dispose thường trả kết nối về pool để tái sử dụng. |
| “Một pool là dùng chung toàn hệ thống.” | Pool thường thuộc một tiến trình/instance hoặc một cấu hình kết nối; nhiều instance có nhiều pool. |
| “Pool càng lớn thì ứng dụng càng nhanh.” | Pool quá lớn có thể làm DBMS quá tải và tăng độ trễ. |
| “Số worker bằng số connection cần thiết.” | Cần đo thời gian giữ kết nối, lưu lượng và mức đồng thời. |
| “Pool đầy nghĩa DBMS đã hết kết nối.” | Có thể pool cục bộ đầy dù DBMS còn năng lực hoặc còn slot. |
| “Acquisition timeout là query timeout.” | Acquisition timeout xảy ra khi chờ pool cấp connection; câu SQL có thể chưa chạy. |
| “Có thể dùng chung một connection cho nhiều request đồng thời.” | Session/transaction state có thể bị trộn; mỗi đơn vị xử lý cần mượn connection phù hợp. |
| “Connection trả về pool luôn sạch.” | Phải kết thúc transaction và xử lý session state; hành vi reset tùy thư viện. |
| “Mọi connection idle đều còn sống.” | Proxy, firewall hoặc DBMS có thể đóng kết nối; cần validation/keepalive/lifetime phù hợp. |
| “Retry mọi lỗi kết nối đều an toàn.” | Mất kết nối lúc commit có thể có kết quả không rõ; cần idempotency và phân loại lỗi. |
| “Tăng max pool giải quyết connection leak.” | Leak vẫn chiếm slot; tăng max chỉ trì hoãn cạn pool và có thể làm DBMS quá tải. |
| “Dùng PgBouncer thì không cần quan tâm pool ứng dụng.” | Cả pool client và pool backend đều cần giới hạn và giám sát. |
| “Transaction pooling tương đương session pooling.” | Trạng thái session có thể không tồn tại qua các transaction trong transaction pooling. |
| “Pool là cache kết quả truy vấn.” | Pool tái sử dụng kết nối/session, không lưu kết quả truy vấn thay cho cache dữ liệu. |
| “SQLite cần pool giống DBMS máy chủ.” | SQLite có mô hình embedded và giới hạn writer riêng; cách quản lý kết nối tùy provider và workload. |

## 18. Tình huống thực hành: chọn pool cho API đăng ký học

Một dịch vụ đăng ký học có 4 instance API. Mỗi instance xử lý nhiều request, nhưng mỗi thao tác DB giữ connection trung bình 100 ms. Lưu lượng DB ở giờ cao điểm là 80 thao tác/giây trên toàn dịch vụ.

### 18.1. Ước lượng mức sử dụng trung bình

Dùng định luật Little:

```text
L = 80 thao tác/giây × 0.1 giây
  = 8 kết nối đang được mượn trung bình
```

Nếu tải phân bố tương đối đều, trung bình khoảng 2 connection mỗi instance. Nhưng giờ cao điểm có burst, truy vấn có thời gian khác nhau và transaction có thể dài hơn. Vì vậy, không nên cấu hình max pool đúng bằng 2.

### 18.2. Xác định ngân sách

Giả sử DBMS có ngân sách dành cho dịch vụ này là 32 connection sau khi đã trừ các dịch vụ khác và phần dự phòng. Có 4 instance:

```text
32 / 4 = 8 kết nối tối đa mỗi instance
```

Nhóm có thể bắt đầu thử nghiệm với max pool 8 mỗi instance, đo pending, acquisition wait và DBMS utilization trong tải đại diện. Nếu pool luôn đầy trong khi DBMS còn nhiều năng lực, có thể xem xét tăng trong ngân sách. Nếu DBMS bão hòa, cần tối ưu truy vấn hoặc giới hạn concurrency thay vì tăng pool.

### 18.3. Kịch bản sự cố

Sau khi phát hành, dashboard cho thấy:

- Active connection của cả bốn instance thường đạt 8.
- Pending request tăng.
- Acquisition timeout xuất hiện.
- CPU DBMS chỉ ở mức trung bình.
- Một số endpoint có checkout duration vài giây.

Những dữ kiện này gợi ý một số request giữ connection quá lâu. Nhóm kiểm tra trace và phát hiện endpoint đăng ký giữ transaction trong khi gọi dịch vụ email.

Cách sửa:

1. Rút ngắn transaction DB.
2. Ghi sự kiện gửi email vào outbox trong cùng transaction.
3. Commit và trả connection về pool.
4. Worker nền đọc outbox rồi gửi email sau.
5. Đo lại checkout duration và pending request.

Sau thay đổi, connection được trả sớm hơn; pool có thể phục vụ nhiều request hơn mà không cần tăng max pool. Đây là ví dụ về việc sửa thời gian giữ tài nguyên thay vì chỉ tăng giới hạn.

## 19. Quy trình triển khai connection pool

Khi tích hợp pool vào một ứng dụng mới hoặc rà soát hệ thống đang chạy:

1. **Liệt kê mọi đường kết nối:** API, worker, scheduler, migration, báo cáo và công cụ vận hành.
2. **Chọn thư viện pool:** dùng cơ chế được hỗ trợ bởi driver/framework và DBMS mục tiêu.
3. **Xác định số pool:** tính theo DB, credential, tenant và connection string; tránh tạo pool ngoài ý muốn.
4. **Tính ngân sách toàn hệ thống:** nhân số instance tối đa với pool max và cộng các client khác.
5. **Ước lượng theo workload:** dùng throughput và thời gian giữ connection, sau đó kiểm chứng bằng tải thực.
6. **Cấu hình timeout/lifetime:** acquisition, connect, idle, max lifetime và validation theo hạ tầng.
7. **Viết cleanup rõ ràng:** luôn trả connection, đóng cursor/reader và commit/rollback.
8. **Quản lý session state:** reset schema, role, timezone, biến session và các trạng thái ứng dụng thay đổi.
9. **Thiết lập metric:** active, idle, pending, wait time, timeout, checkout duration và lỗi tạo kết nối.
10. **Kiểm thử lỗi và autoscaling:** xác minh không leak, không vượt ngân sách và không retry sai khi commit chưa rõ.
11. **Thiết kế shutdown:** ngừng nhận việc mới, chờ request đang chạy và đóng pool đúng vòng đời.
12. **Điều chỉnh bằng số liệu:** thay đổi pool size khi có bằng chứng pool là nút thắt và DBMS còn năng lực.

## 20. Bài tập tự kiểm tra

**Câu 1.** Connection pool là gì? Nó giữ và tái sử dụng tài nguyên nào?

**Câu 2.** Vì sao mở một kết nối mới cho mỗi request có thể gây tốn kém?

**Câu 3.** Khi code gọi close() trên một connection lấy từ pool, điều gì thường xảy ra?

**Câu 4.** Pool có cho phép nhiều request gửi SQL đồng thời trên cùng một connection object không? Vì sao?

**Câu 5.** Phân biệt active, idle và pending connection trong một pool.

**Câu 6.** Một dịch vụ có 6 instance, mỗi instance có pool max 12. Số kết nối tối đa lý thuyết từ dịch vụ này là bao nhiêu nếu mỗi instance chỉ có một pool?

**Câu 7.** Vì sao phải tính cả worker nền, migration và các ứng dụng khác khi đặt pool size?

**Câu 8.** Định luật Little có thể giúp ước lượng số connection đang được mượn trung bình như thế nào?

**Câu 9.** Phân biệt acquisition timeout với query timeout.

**Câu 10.** Idle timeout và max lifetime khác nhau ở điểm nào?

**Câu 11.** Connection leak là gì? Nêu hai nguyên nhân thường gặp.

**Câu 12.** Vì sao transaction dài hoặc gọi API ngoài khi đang giữ connection có thể làm pool cạn?

**Câu 13.** Trước khi trả connection về pool, ứng dụng cần làm gì với transaction và cursor/reader?

**Câu 14.** Vì sao không nên giả định session state tự động được reset giống nhau ở mọi pool?

**Câu 15.** Transaction pooling của PgBouncer có thể ảnh hưởng những tính năng session nào?

**Câu 16.** Nếu pool active đạt max, pending tăng nhưng DBMS CPU thấp, nên điều tra điều gì trước khi tăng pool?

**Câu 17.** Vì sao không nên retry vô hạn khi connection bị lỗi?

**Câu 18.** Khi ứng dụng autoscale từ 5 lên 12 instance và mỗi instance có pool max 8, số slot kết nối tối đa tăng thêm bao nhiêu?

**Câu 19.** Nêu ít nhất bốn metric cần theo dõi để vận hành connection pool.

**Câu 20.** Trong tình huống API đăng ký giữ connection khi gọi dịch vụ email, vì sao outbox có thể giúp giảm thời gian giữ connection?

### Đáp án gợi ý

1. Pool là bộ quản lý tập kết nối DB; nó cấp kết nối đã tạo cho code dùng rồi nhận lại để tái sử dụng.
2. Mỗi kết nối mới có thể cần network handshake, TLS, xác thực và khởi tạo session; lặp lại cho mọi request làm tăng độ trễ và tải.
3. Thông thường connection được trả về pool để dùng lại, không nhất thiết đóng socket/phiên vật lý ngay.
4. Không theo mô hình pool thông thường. Một connection đang được mượn thuộc về một đơn vị xử lý; dùng đồng thời có thể trộn transaction và session state.
5. Active là đang được mượn; idle là rảnh; pending là request đang chờ được cấp kết nối.
6. 6 × 12 = 72 kết nối tối đa lý thuyết.
7. Vì tất cả cùng tiêu thụ giới hạn kết nối DBMS; pool max của một dịch vụ không phản ánh tổng toàn hệ thống.
8. Dùng L = λ × W, với λ là số thao tác DB mỗi giây và W là thời gian trung bình giữ connection.
9. Acquisition timeout hết hạn khi chờ pool cấp kết nối; query timeout giới hạn thời gian câu SQL thực thi sau khi đã có kết nối.
10. Idle timeout xét thời gian kết nối không được dùng; max lifetime xét tuổi thọ từ lúc tạo kết nối.
11. Leak là mượn connection nhưng không trả; ví dụ thiếu cleanup trong nhánh exception hoặc reader/cursor chưa đóng.
12. Connection bị giữ trong suốt transaction và thời gian chờ dịch vụ ngoài; nhiều request như vậy có thể chiếm hết slot pool.
13. Commit hoặc rollback transaction; đóng cursor/reader/result set và trả connection bằng cleanup đảm bảo chạy cả khi có lỗi.
14. Hành vi reset phụ thuộc thư viện, driver, DBMS và proxy; nếu không reset, request sau có thể nhận trạng thái của request trước.
15. Temporary table, session-level SET, advisory lock, LISTEN, cursor và một số prepared statement có thể bị ảnh hưởng tùy cấu hình/hỗ trợ.
16. Điều tra checkout duration, connection leak, transaction idle/dài, request giữ connection khi gọi dịch vụ ngoài và các pool khác; đối chiếu metric DBMS.
17. Retry có thể lặp tác động nghiệp vụ hoặc làm tăng tải; lỗi lúc commit có thể có kết quả không rõ, cần phân loại lỗi, giới hạn retry và idempotency.
18. (12 - 5) × 8 = 56 slot kết nối tối đa tăng thêm.
19. Active, idle, pending, acquisition wait time, timeout count, checkout duration, creation failure và validation failure.
20. Outbox ghi sự kiện trong transaction DB rồi commit; worker gửi email sau khi connection đã được trả, nhờ đó không giữ DB transaction trong lúc chờ mạng.

## Ghi nhớ

- **Connection pool tái sử dụng kết nối và giới hạn số kết nối** mà một phạm vi ứng dụng có thể mở.
- Mỗi instance thường có pool riêng; phải tính tổng pool của API, worker, tenant và dịch vụ khác trước khi so với giới hạn DBMS.
- Chọn pool size dựa trên thời gian giữ kết nối, lưu lượng, mức đồng thời và năng lực DBMS; pool lớn hơn không đồng nghĩa throughput cao hơn.
- Phân biệt acquisition timeout, connect timeout, query timeout, idle timeout và max lifetime.
- Trước khi trả connection, hãy kết thúc transaction, đóng cursor/reader và reset session state theo đúng driver/pool.
- Theo dõi active, idle, pending, wait time, checkout duration, timeout và DBMS utilization để tìm đúng nút thắt.
- Retry phải có phân loại lỗi, giới hạn và idempotency; đặc biệt cẩn thận khi mất kết nối trong lúc commit.
