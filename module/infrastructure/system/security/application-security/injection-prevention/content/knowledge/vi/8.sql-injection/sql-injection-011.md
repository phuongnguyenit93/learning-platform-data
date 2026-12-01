# SQL injection qua header: Khi metadata HTTP trở thành cú pháp SQL

## 1. Tổng quan và mục tiêu bài học

**SQL injection qua HTTP header** xảy ra khi giá trị lấy từ header của một yêu cầu HTTP được ứng dụng, middleware hoặc tác vụ phía sau đưa vào câu SQL theo cách khiến database có thể **diễn giải dữ liệu thành cú pháp truy vấn**. Điểm nhập liệu không nhất thiết là form, query parameter hay request body: tên trình duyệt, trang giới thiệu, địa chỉ IP được khai báo, mã tương quan yêu cầu hoặc các header tùy biến đều có thể mang dữ liệu không đáng tin cậy.

Bài này thuộc chương **SQL injection** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**, nơi tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Các nguyên tắc chung của module bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng parameterization, output encoding và phòng vệ theo ngữ cảnh. Riêng bài này phân tích **HTTP header là một source cho SQL injection**, bao gồm rủi ro trực tiếp, rủi ro khi dữ liệu được lưu rồi tái sử dụng (*second-order SQL injection*), kiểm tra trust boundary và các biện pháp phòng vệ tại SQL sink.

Sau khi học, bạn có thể:

- Giải thích vì sao HTTP header **không mặc nhiên đáng tin** dù trình duyệt, reverse proxy, CDN hoặc service nội bộ thường gửi nó.
- Lần theo đường đi **header → framework/proxy → database hoặc log/queue → SQL sink**.
- Phân biệt SQL injection qua header với header injection/CRLF và lỗi phân quyền do tin nhầm header.
- Chuyển những đoạn mã ghép header vào SQL sang **prepared statement** hoặc API binding phù hợp.
- Thiết kế kiểm thử để xác nhận ký tự trong header được lưu/tìm như dữ liệu, không làm thay đổi truy vấn hay phạm vi quyền.

## 2. Header HTTP có thật sự do máy chủ kiểm soát?

Một HTTP request có thể gồm các header như:

~~~http
GET /products HTTP/1.1
Host: shop.example
User-Agent: ExampleClient/1.0
Referer: https://portal.example/catalog
X-Request-ID: trace-123
X-Tenant-ID: tenant-a
~~~

Header mang metadata cho kết nối, nội dung và ứng dụng. Nhưng **hầu hết header trong request có thể được client tùy chỉnh**, kể cả khi trình duyệt thông thường tự tạo chúng. Một script hoặc HTTP client có thể gửi các giá trị khác hẳn trình duyệt. Header do proxy **bổ sung hoặc ghi đè** chỉ đáng tin trong những điều kiện cụ thể về mạng, danh tính và cấu hình; không được dựa vào tên header để suy luận nguồn gốc.

Ví dụ:

| Header | Cách dùng phổ biến | Rủi ro khi đưa vào SQL |
| --- | --- | --- |
| `User-Agent` | Thống kê client, chẩn đoán lỗi, phân tích bot | Log và analytics có thể ghép giá trị vào INSERT hoặc SELECT động. |
| `Referer` | Phân tích nguồn truy cập, chiến dịch | Trường chứa URL tự khai có thể được lưu rồi dùng trong báo cáo. |
| `X-Forwarded-For` | Chuỗi IP qua proxy | Chuỗi do client có thể giả mạo nếu ranh giới proxy không được thiết lập đúng. |
| `X-Real-IP` | Địa chỉ IP do một số proxy chuyển tiếp | Không có bảo đảm nếu được tin trực tiếp từ client. |
| `X-Request-ID` / `X-Correlation-ID` | Kết nối log và sự kiện | ID được đưa vào truy vấn tra cứu hoặc liên kết bảng. |
| `X-Tenant-ID` / `X-Account-ID` | Gợi ý hoặc ngữ cảnh tenant tùy kiến trúc | Có thể gây cả SQL injection lẫn lỗi phân quyền nếu tin giá trị tự khai. |
| `Authorization` | Chứng thực yêu cầu | Token phải được xác minh; tuyệt đối không đưa token vào SQL bằng nối chuỗi hoặc log thô. |
| `Cookie` | Phiên, tuỳ chọn ứng dụng | Giá trị cookie vẫn là dữ liệu từ phía client, không phải nguồn cú pháp SQL tin cậy. |

Một header có thể hợp lệ theo cú pháp HTTP nhưng vẫn chứa dấu nháy, dấu phần trăm, Unicode hoặc ký tự có ý nghĩa với một parser khác. **HTTP parser chỉ xác định ranh giới của header**; nó không bảo đảm giá trị an toàn khi đưa vào SQL.

## 3. Cơ chế: Source, transformation, sink và quyền thực thi

SQL injection chỉ trở thành vấn đề khi có một đường đi từ **dữ liệu do nguồn không tin cậy kiểm soát** đến **một SQL sink không tách dữ liệu và cú pháp**.

~~~mermaid
flowchart TD
    C["Client gửi HTTP header"] --> P["Proxy / gateway / framework"]
    P --> A{"Ứng dụng xử lý header"}
    A -->|"Dùng ngay"| Q["Ghép header thành SQL string"]
    A -->|"Lưu / phát sự kiện"| L["Log / DB / queue"]
    L --> W["Worker / analytics / audit dashboard"]
    W --> Q
    Q --> DB["SQL parser thực thi cú pháp đã bị thay đổi"]
    A -->|"Giá trị được bind"| S["Prepared statement / parameterized API"]
    W -->|"Giá trị được bind"| S
    S --> D["SQL shape do ứng dụng kiểm soát"]
~~~

Để phân tích rủi ro thực tế, cần xác định:

1. **Source:** header được lấy từ API nào? Được proxy tạo, sửa hay chuyển tiếp nguyên dạng? Ai có thể gửi hoặc thay đổi nó?
2. **Transformation:** giá trị có bị trim, decode, chuẩn hóa, parse lại, nối chuỗi, ghi log hoặc truyền qua event không?
3. **Sink:** SQL có được tạo bằng string concatenation, interpolation, raw query API, stored procedure dựng SQL động, hay dùng binding đúng cách?
4. **Quyền:** tài khoản database có thể đọc hoặc cập nhật bảng nào? Có phân vùng tenant hoặc chính sách truy cập nào?
5. **Hậu quả:** tập bản ghi trả về, lịch sử kiểm toán, trạng thái giao dịch hay dữ liệu người dùng có thể bị thay đổi thế nào?

Chỉ vì header được ghi vào database **chưa đủ để kết luận có SQL injection**. Ghi bằng prepared statement là an toàn tại lần ghi đó; lỗ hổng có thể xuất hiện sau này khi một worker đọc lại và ghép giá trị vào SQL khác.

## 4. SQL injection trực tiếp qua header

Giả sử một dịch vụ ghi thống kê truy cập và muốn lưu tên client trong `User-Agent`. Dưới đây là đoạn mã minh họa **không an toàn**:

~~~python
from flask import request

user_agent = request.headers.get("User-Agent", "")

# KHÔNG AN TOÀN: header nằm trong SQL text.
sql = (
    "INSERT INTO request_logs (user_agent) "
    "VALUES ('" + user_agent + "')"
)
db.execute(sql)
~~~

Một `User-Agent` bình thường như `ExampleClient/1.0` sẽ tạo câu lệnh có vẻ đúng. Nhưng nếu giá trị chứa dấu nháy đơn, SQL có thể sai cú pháp; nếu nó chứa đoạn có ý nghĩa với SQL parser, cấu trúc câu lệnh có thể bị ảnh hưởng. Điều này không phụ thuộc việc đầu vào nằm trong body hay header: **vấn đề nằm ở cách ứng dụng tạo SQL**.

### 4.1. Sửa bằng parameter binding

Ví dụ với Python `sqlite3`:

~~~python
from flask import request

user_agent = request.headers.get("User-Agent", "")

if not isinstance(user_agent, str):
    raise ValueError("Invalid User-Agent")
if len(user_agent) > 512:
    raise ValueError("User-Agent too long")

db.execute(
    "INSERT INTO request_logs (user_agent) VALUES (?)",
    (user_agent,),
)
db.commit()
~~~

Trong đoạn mã này:

- SQL text **không thay đổi** theo nội dung header.
- `?` là placeholder của driver; giá trị được truyền riêng qua tuple.
- Kiểm tra độ dài có ích để giới hạn dữ liệu lưu trữ và tài nguyên, nhưng **không phải lớp bảo vệ chính chống SQL injection**.
- Nên kết hợp giới hạn kích thước request/header ở web server/proxy và không log thông tin nhạy cảm không cần thiết.

**Đừng giải quyết bằng cách xóa mọi dấu nháy khỏi User-Agent.** Giá trị hợp lệ vẫn có thể chứa dấu nháy hoặc ký tự đặc biệt; nếu hệ thống cần lưu nguyên văn phục vụ phân tích, hãy dùng binding và chính sách kích thước hợp lý.

### 4.2. Ví dụ trong Node.js và PostgreSQL

~~~javascript
const userAgent = req.get("User-Agent") ?? "";

if (typeof userAgent !== "string" || userAgent.length > 512) {
  throw new Error("Invalid User-Agent");
}

await pool.query(
  "INSERT INTO request_logs (user_agent) VALUES ($1)",
  [userAgent],
);
~~~

Trong API `pg`, `$1` là placeholder và mảng chứa giá trị. Không dùng template literal hoặc phép cộng chuỗi để đưa `userAgent` trực tiếp vào SQL text. Nếu dùng MySQL, JDBC hoặc ORM, hãy chọn đúng API tham số hóa mà driver tương ứng hỗ trợ.

### 4.3. Khi header dùng để tìm kiếm, không chỉ để ghi

Một dashboard có thể tìm các request chứa một `User-Agent` nhất định. Đây cũng là SQL sink:

~~~python
def find_log_entries(db, selected_agent):
    return db.execute(
        """
        SELECT id, created_at, user_agent
          FROM request_logs
         WHERE user_agent = ?
         ORDER BY created_at DESC
         LIMIT 100
        """,
        (selected_agent,),
    ).fetchall()
~~~

Giá trị `selected_agent` có thể đến từ giao diện nội bộ hoặc đọc lại từ database. **Nguồn nội bộ không làm mất yêu cầu binding**; một giá trị đã được lưu bằng query an toàn có thể được lấy lại và sử dụng tại một sink khác.

## 5. Second-order SQL injection qua log và analytics

Một đường đi đặc biệt dễ bị bỏ sót là **log pipeline**:

1. API nhận `User-Agent`, `Referer` hoặc `X-Request-ID` do client kiểm soát.
2. Ứng dụng lưu header vào database hoặc đưa vào queue bằng một API an toàn.
3. Worker, tác vụ đối soát hoặc trang analytics đọc giá trị này.
4. Tại bước sau, chương trình ghép giá trị thành SQL mới để lọc, thống kê hoặc liên kết dữ liệu.
5. SQL parser xử lý câu lệnh bị ảnh hưởng bởi nội dung ban đầu trong header.

~~~python
# Bước 1: Ghi an toàn.
db.execute(
    "INSERT INTO request_logs (referer) VALUES (?)",
    (request.headers.get("Referer", ""),),
)
db.commit()

# Bước 2: Một worker đọc lại dữ liệu đã lưu.
stored_referer = db.execute(
    "SELECT referer FROM request_logs WHERE id = ?",
    (log_id,),
).fetchone()[0]

# KHÔNG AN TOÀN: dữ liệu trong DB bị tin là SQL-safe.
report_sql = (
    "SELECT COUNT(*) FROM request_logs "
    "WHERE referer = '" + stored_referer + "'"
)
count = db.execute(report_sql).fetchone()[0]
~~~

Cách sửa tại worker vẫn là **binding**:

~~~python
count = db.execute(
    "SELECT COUNT(*) FROM request_logs WHERE referer = ?",
    (stored_referer,),
).fetchone()[0]
~~~

Điểm quan trọng: **lần INSERT an toàn không bảo đảm lần SELECT về sau an toàn**. Header vẫn mang nguồn gốc dữ liệu không tin cậy dù đã đi qua database, queue, cache hay log tập trung.

### Những đường xử lý trễ khác

| Đường đi | Khi nào phát sinh SQL sink mới? | Kiểm soát |
| --- | --- | --- |
| `User-Agent` → bảng thống kê → báo cáo tuần | Worker lọc theo tên client hoặc nhóm trình duyệt. | Bind khi truy vấn báo cáo; allowlist trường group/sort. |
| `Referer` → event → data warehouse | ETL tạo SQL hoặc merge statement động. | Dùng API loading/binding và template truy vấn cố định; kiểm tra schema. |
| `X-Request-ID` → audit store → màn hình tra cứu | Operator mở một request ID qua chức năng tra cứu. | Bind ID; giới hạn quyền xem log. |
| `X-Tenant-ID` → queue → xử lý billing | Consumer quyết định bảng hoặc tenant cần truy cập. | Xác thực ngữ cảnh tenant độc lập; không ghép tên bảng từ header. |
| Header → CSV export → import/batch SQL | Job biến trường CSV thành SQL text. | Dùng bulk import/copy có cấu trúc; không tạo SQL bằng nối chuỗi. |

Trong thực tế, cùng một chuỗi còn có thể gây **XSS khi hiển thị log** hoặc **CSV formula injection khi xuất spreadsheet**. Đó là sink khác, đòi hỏi output encoding hoặc bảo vệ theo định dạng tương ứng; không được trộn lẫn chúng với SQL injection.

## 6. Những header chuyển tiếp qua proxy cần lưu ý

### 6.1. `X-Forwarded-For` không phải bằng chứng danh tính

Một reverse proxy thường bổ sung hoặc điều chỉnh `X-Forwarded-For` để mô tả chuỗi địa chỉ qua các proxy. Nhưng header này **có thể đã tồn tại trong request do client gửi**. Cách lấy IP client đáng tin phải dựa vào topology mạng, danh sách proxy được tin cậy và chính sách xử lý chuỗi địa chỉ; không thể chỉ đọc phần tử đầu tiên của chuỗi rồi xem đó là sự thật.

Ví dụ sai cả về trust và SQL:

~~~python
# KHÔNG AN TOÀN: tự tin header là IP thật và nối vào SQL.
claimed_ip = request.headers.get("X-Forwarded-For", "")
sql = "SELECT id FROM blocked_ips WHERE ip = '" + claimed_ip + "'"
rows = db.execute(sql).fetchall()
~~~

Ở đây có **hai vấn đề độc lập**:

- **SQL injection:** `claimed_ip` ảnh hưởng đến SQL text; sửa bằng parameter binding.
- **Trust boundary:** giá trị `claimed_ip` không tự động là IP thật; cần lấy địa chỉ từ cơ chế trusted proxy được cấu hình đúng, xác định chính sách IP và kiểm tra kiểu/định dạng.

~~~python
# Ví dụ: client_ip do middleware trusted-proxy cung cấp,
# không lấy tùy ý từ raw header bên ngoài.
client_ip = authenticated_request_context.client_ip

rows = db.execute(
    "SELECT id FROM blocked_ips WHERE ip = ?",
    (client_ip,),
).fetchall()
~~~

`authenticated_request_context` là đối tượng minh họa cho kiến trúc đã cấu hình trusted proxy; nó không phải API chuẩn của Flask. Cơ chế xác định IP đáng tin phụ thuộc framework và môi trường triển khai.

### 6.2. Header do gateway ghi đè có trở thành dữ liệu an toàn cho SQL không?

**Không.** Gateway có thể loại bỏ header client tự gửi và thay bằng giá trị đã được xác thực, nhưng giá trị đó vẫn cần binding khi trở thành SQL value. Xác thực nguồn gửi, kiểm tra quyền và an toàn cú pháp là ba việc khác nhau:

| Kiểm soát | Trả lời câu hỏi |
| --- | --- |
| Xác thực proxy/service | Header hoặc metadata này do thành phần nào cung cấp? |
| Validation + authorization | Dữ liệu đúng hợp đồng và chủ thể được quyền thực hiện tác vụ không? |
| SQL parameter binding | Giá trị có giữ vai trò dữ liệu khi SQL được thực thi không? |

Ví dụ, một service nội bộ nhận `X-Tenant-ID` từ gateway đã xác thực vẫn phải kiểm tra tenant thuộc phạm vi phiên/người dùng, đồng thời bind tenant ID vào SQL.

## 7. Cú pháp HTTP header, chuẩn hóa và parser differential

Header **tên** thường được so sánh không phân biệt chữ hoa/chữ thường, nhưng **giá trị** có thể chịu các quy tắc khác nhau giữa proxy, framework và ứng dụng. Một số điểm dễ gặp:

- Nhiều header có cùng tên: các thành phần có thể nối giá trị, chọn giá trị đầu/cuối hoặc từ chối, tùy loại header và chuẩn giao thức.
- Header bị giới hạn kích thước: proxy có thể chặn request lớn trước khi logic ứng dụng chạy.
- Khoảng trắng và ký tự điều khiển: HTTP parser có quy tắc riêng, nhưng điều đó không đồng nghĩa giá trị an toàn cho SQL hoặc log output.
- Giá trị header trông giống URL/JSON: **không tự động decode hoặc parse tiếp** nếu hợp đồng của field không yêu cầu.
- Khác biệt giữa gateway và backend: hai tầng có thể diễn giải duplicate header, underscore/dash hoặc metadata chuyển tiếp khác nhau.

Các sai lệch này có thể làm bypass chính sách hoặc ảnh hưởng nguồn dữ liệu ứng dụng nhìn thấy. Tuy nhiên, **việc gửi header sai cú pháp tự nó không tạo SQL injection**. SQL injection cần một đường đi từ giá trị cuối cùng mà ứng dụng dùng tới **SQL sink không an toàn**.

### 7.1. Phân biệt ba loại lỗi hay bị nhầm

| Tên vấn đề | Ranh giới bị phá vỡ | Ví dụ |
| --- | --- | --- |
| **SQL injection qua header** | Header value → SQL syntax | `User-Agent` được ghép vào câu INSERT hoặc SELECT. |
| **HTTP header injection / CRLF** | Dữ liệu → cú pháp header của HTTP response hoặc proxy | Chuỗi chứa ký tự điều khiển làm thay đổi cách tạo response header nếu API cho phép. |
| **Header spoofing / broken trust** | Giá trị do client tự khai → danh tính/quyền | Ứng dụng tin `X-Tenant-ID` hoặc `X-Forwarded-For` từ phía client. |

Một request có thể gây ra nhiều lỗi cùng lúc, nhưng từng lỗi cần **cơ chế khắc phục phù hợp**. Chẳng hạn HTTP header API an toàn không thay cho prepared statement, còn prepared statement không khiến `X-Tenant-ID` trở thành bằng chứng authorization.

## 8. Header động không được dùng như SQL identifier

Binding phù hợp với **SQL value**; nó không tự cho phép client chọn tên bảng, tên cột hoặc toán tử. Một lỗi thiết kế có thể là dùng header tùy biến để quyết định cột báo cáo:

~~~python
# KHÔNG AN TOÀN: user tự chọn cột bằng header.
column = request.headers.get("X-Report-Column", "")
sql = "SELECT " + column + " FROM request_logs"
rows = db.execute(sql).fetchall()
~~~

Dùng mapping từ lựa chọn đã được xác định trước tới hằng số SQL:

~~~python
REPORT_COLUMNS = {
    "agent": "user_agent",
    "referer": "referer",
    "time": "created_at",
}

requested = request.headers.get("X-Report-Column", "time")
if requested not in REPORT_COLUMNS:
    raise ValueError("Unsupported report column")

# Chỉ nội suy tên cột do server định nghĩa.
sql = f"SELECT {REPORT_COLUMNS[requested]} FROM request_logs LIMIT ?"
rows = db.execute(sql, (100,)).fetchall()
~~~

Đây là **cho phép lựa chọn có giới hạn**, không phải cấp quyền tùy ý đọc mọi cột. Kiểm tra phân quyền theo role/tenant và giới hạn số bản ghi vẫn phải thực hiện. Một tên cột đúng regex chưa chắc là cột mà người gọi được phép đọc.

Tương tự, nếu header chứa hướng sort, chỉ chọn `ASC` hoặc `DESC` từ enum; nếu header chứa tiêu chí tìm kiếm, phải bind từng giá trị trong `WHERE`. Không đưa raw header vào một đoạn SQL bất kỳ chỉ vì nó “đến từ nội bộ”.

## 9. Các kiểm soát phòng vệ theo lớp

| Lớp | Biện pháp cụ thể | Phạm vi bảo vệ |
| --- | --- | --- |
| **Thiết kế API** | Tránh dùng header như ngôn ngữ lệnh hoặc fragment truy vấn; định nghĩa field có kiểu rõ ràng. | Giảm bề mặt tấn công. |
| **HTTP ingress** | Giới hạn header size, số lượng header và parser theo chuẩn; loại bỏ metadata chuyển tiếp không đáng tin. | Giảm input bất thường và sai lệch giữa proxy. |
| **Input validation** | Kiểm tra kiểu, độ dài, định dạng IP/ID và enum theo mục đích sử dụng. | Giữ hợp đồng dữ liệu, không thay thế binding. |
| **SQL sink** | Prepared statements, parameter binding và query builder an toàn; allowlist identifier động. | Ngăn dữ liệu header biến thành SQL syntax. |
| **Authorization** | Xác thực actor, tenant, target và hành động tại server. | Ngăn truy cập/sửa dữ liệu trái quyền dù query được bind. |
| **Least privilege** | DB user chỉ có quyền cần thiết; hạn chế stored procedure quyền rộng. | Giảm hậu quả nếu còn lỗ hổng. |
| **Logging/analytics** | Bind lại khi dữ liệu được đọc ở query mới; giới hạn truy cập log và encode khi hiển thị. | Ngăn second-order injection và lỗi tại sink khác. |
| **Monitoring/recovery** | Theo dõi lỗi SQL, bất thường tập kết quả, cập nhật ngoài dự kiến, audit và đối soát. | Phát hiện, điều tra và phục hồi. |

**Không dựa duy nhất vào WAF hoặc blacklist.** Header có thể đi qua nhiều tầng, có nhiều biểu diễn, hoặc được dùng ở một worker nội bộ không đi qua WAF. Biện pháp phòng vệ trực tiếp nhất trước SQL injection vẫn là tách giá trị khỏi cú pháp tại **mọi SQL sink**.

### 9.1. Quyền tối thiểu và phân tách tác vụ

Nếu một endpoint chỉ cần ghi log, kết nối database dành cho tác vụ đó không nên có quyền sửa dữ liệu thanh toán hoặc phân quyền tài khoản. Worker phân tích chỉ cần SELECT trên tập view/bảng phù hợp; hạn chế DDL, quyền quản trị và quyền truy cập hệ thống ngoài nhu cầu.

Quyền tối thiểu **không tự xóa SQL injection**: ngay cả một query chỉ đọc vẫn có thể trả về dữ liệu ngoài phạm vi nếu bị thao túng. Cần kết hợp binding, authorization và giới hạn kết quả.

### 9.2. Prepared statement trong stored procedure và ORM

- Stored procedure nhận tham số không mặc nhiên an toàn nếu bên trong nó ghép tham số thành câu SQL động.
- ORM thường có cơ chế binding cho truy vấn tiêu chuẩn, nhưng API raw/unsafe SQL hoặc string interpolation vẫn có thể gây injection.
- SQL fragment do người dùng cung cấp không trở thành an toàn chỉ vì được gói trong một hàm gọi khác.

Review cần nhìn đến **đoạn code cuối cùng dựng SQL**, không chỉ API nhận request ban đầu.

## 10. Kiểm thử SQL injection qua header an toàn và có bằng chứng

Kiểm thử trong môi trường được phép, với database thử nghiệm và dữ liệu giả lập. Bắt đầu bằng **input hợp lệ chứa ký tự đặc biệt** và xác minh SQL vẫn có cấu trúc cố định. Không cần tạo truy vấn phá hủy dữ liệu thực để chứng minh sự tồn tại của lỗi.

| Ca thử | Thiết lập | Điều cần quan sát |
| --- | --- | --- |
| User-Agent có dấu nháy | Gửi tên client như `O'ReillyBrowser` | Dữ liệu được lưu nguyên vẹn, không tạo lỗi cú pháp SQL. |
| Referer có ký tự đặc biệt | URL chứa ký tự phần trăm/dấu nháy theo hợp đồng | Truy vấn thống kê xử lý như giá trị, không thay đổi điều kiện. |
| Header thiếu | Không gửi header tùy chọn | Code chọn giá trị mặc định hợp lệ, không phát sinh SQL động không kiểm soát. |
| Header rất dài | Giá trị vượt giới hạn đã quy định | Bị từ chối/giới hạn trước khi tốn quá nhiều tài nguyên. |
| Duplicate header | Gửi nhiều giá trị cho cùng header trong test harness | Proxy và app xử lý nhất quán theo chính sách; không âm thầm đổi nguồn tin. |
| Header chuyển tiếp không đáng tin | Client tự khai `X-Forwarded-For` hoặc `X-Tenant-ID` | Không thay thế ngữ cảnh xác thực/trusted proxy; SQL vẫn bind. |
| Second-order SQL injection | Lưu giá trị có ký tự đặc biệt, sau đó chạy worker báo cáo | Worker dùng binding, không tạo SQL text từ nội dung đã lưu. |
| Identifier động | `X-Report-Column` không thuộc mapping | API từ chối; không tạo câu SELECT từ tên do client khai. |
| Khác tenant | User A gửi header gợi ý tenant B | Không đọc/ghi dữ liệu B nếu A không có quyền. |
| Nhật ký hiển thị | Giá trị header chứa markup | Dashboard log render an toàn như text, không gây XSS. |

### 10.1. Ví dụ test tích hợp với dữ liệu giả lập

~~~text
Arrange:
  - Tạo 2 tenant A và B, mỗi tenant có request_log riêng.
  - Chọn giá trị User-Agent hợp lệ có dấu nháy đơn.
Act:
  - Gửi request của tenant A với User-Agent đó.
  - Chạy worker tổng hợp User-Agent từ request_logs.
  - Thử truy vấn dữ liệu B bằng ID/tenant tự khai trong header.
Assert:
  - Giá trị header được lưu và tìm lại đúng nguyên văn.
  - Cấu trúc SQL của INSERT/SELECT/UPDATE không phụ thuộc giá trị header.
  - Không có lỗi cú pháp SQL khi xử lý input hợp lệ.
  - Không truy cập hoặc cập nhật dữ liệu tenant B trái quyền.
  - Audit ghi đúng actor, thời điểm, mục tiêu và kết quả.
~~~

Nếu có khả năng instrument driver, hãy kiểm tra **statement shape và tham số binding** thay vì chỉ nhìn HTTP status code. Một số logger có thể in SQL đã được format cho mục đích debug; việc nhìn thấy giá trị nằm trong chuỗi log **không đủ** kết luận driver đã nối chuỗi khi thực thi.

### 10.2. Cách viết regression test hữu ích

Tập trung vào các bất biến:

1. Mọi giá trị đến từ header đi tới SQL value đều được bind.
2. Tên bảng/cột/toán tử hoặc hướng sort được chọn từ allowlist do server định nghĩa.
3. Các thao tác ghi kiểm tra quyền trên bản ghi thực tế, không tin header tự khai.
4. Dữ liệu log/queue khi dùng lại được coi là **untrusted** ở sink mới.
5. Request bị từ chối không tạo side effect như cập nhật bản ghi hoặc phát sự kiện ghi.

Có thể bổ sung static analysis tìm nơi `request.headers` hoặc API tương đương đi qua phép nối chuỗi tới `execute`, `rawQuery` hay stored procedure SQL động. DAST/fuzzing có thể hỗ trợ nhưng phải phối hợp kiểm tra code path và kết quả trạng thái dữ liệu.

## 11. Phản ứng khi phát hiện rủi ro hoặc sự cố

Nếu phát hiện giá trị header được ghép vào SQL:

1. **Xác định sink và quyền:** truy vấn nào chịu ảnh hưởng, DB account có quyền gì, có đọc/ghi ngoài phạm vi không?
2. **Khoanh vùng nguồn:** giá trị đi trực tiếp từ request hay được lưu qua log, queue, data warehouse trước khi dùng?
3. **Sửa nguyên nhân:** thay chuỗi SQL động bằng binding hoặc allowlist cấu trúc; không chỉ thêm regex/blacklist.
4. **Kiểm tra authorization:** header gợi ý tenant/IP/actor có bị dùng làm nguồn quyền không?
5. **Đánh giá phạm vi dữ liệu:** tìm các bản ghi bị thay đổi, dữ liệu đọc trái phép hoặc báo cáo bị sai từ nguồn bằng chứng độc lập.
6. **Bảo toàn bằng chứng và khôi phục:** giữ audit/log cần thiết, giới hạn quyền và đối soát khôi phục có kiểm chứng.
7. **Thêm test regression:** bao gồm luồng trực tiếp và second-order, kể cả worker và dashboard nội bộ.

Không xóa log hoặc reset hàng loạt database trước khi đánh giá phạm vi sự cố; việc đó có thể làm mất bằng chứng và xóa những cập nhật hợp lệ.

## 12. Những hiểu nhầm thường gặp

**“Header do trình duyệt tự tạo nên không thể bị sửa.”** Nhiều HTTP client cho phép gửi header tùy ý, và không thể coi header là nguồn tin cậy chỉ từ tên của nó.

**“Không có form input nên không có SQL injection.”** Bất kỳ giá trị nào được đưa vào SQL sai cách, bao gồm header, cookie, log và dữ liệu đã lưu, đều có thể là source.

**“Proxy đã xác thực nên có thể nối header vào SQL.”** Xác thực nguồn header khác hoàn toàn với việc tách cú pháp SQL và dữ liệu.

**“Chỉ cần xóa dấu nháy đơn khỏi User-Agent.”** Blacklist phá dữ liệu hợp lệ và không thay thế cơ chế binding. Phải dùng parameterized API tại SQL sink.

**“Một lần INSERT an toàn sẽ làm dữ liệu trong log an toàn mãi mãi.”** Worker đọc lại header và ghép vào SQL mới vẫn có thể gây second-order injection.

**“CORS chặn được SQL injection qua header.”** CORS chủ yếu kiểm soát quyền đọc/khởi tạo một số yêu cầu từ script trong trình duyệt theo origin; nó không bảo đảm mọi HTTP client bị chặn và không thay thế bảo vệ backend.

**“WAF kiểm tra header nên không cần sửa query.”** WAF là lớp hỗ trợ; nó có thể bỏ sót luồng nội bộ hoặc dạng input khác. Query vẫn cần binding.

**“SQL parameterization xử lý luôn quyền tenant.”** Binding bảo vệ cú pháp; authorization bảo vệ đối tượng và hành động. Cả hai đều cần thiết.

## 13. Checklist review endpoint có xử lý header

1. **Header source:** field lấy từ HTTP request, proxy, middleware hay event nào? Có bị client tự khai không?
2. **Trusted proxy:** các header forward được xóa/ghi đè/xác thực theo topology nào?
3. **Parser:** giới hạn độ dài, duplicate header và canonicalization có nhất quán giữa gateway và app không?
4. **SQL value:** mọi giá trị header khi đến SQL có được truyền qua driver binding không?
5. **SQL structure:** có dùng raw header chọn tên cột/bảng, hướng sort hoặc SQL fragment không?
6. **Stored procedure/ORM:** có đường SQL động trong procedure, query builder hay raw API không?
7. **Second-order:** giá trị được lưu qua log/DB/queue rồi có worker nào tái dùng để dựng query không?
8. **Authorization:** IP, tenant và user identity có lấy từ nguồn xác thực thay vì header tự khai không?
9. **Least privilege:** tài khoản DB phục vụ log/báo cáo có quyền giới hạn không?
10. **Output:** log và dashboard có encode nội dung header đúng ngữ cảnh khi hiển thị không?
11. **Kiểm thử:** test ký tự đặc biệt, header dài, duplicate, thiếu header, tenant chéo và luồng worker chưa?
12. **Quan sát:** audit, cảnh báo và đối soát có đủ giúp phát hiện và xác minh tác động không?

## 14. Câu hỏi tự đánh giá

**Câu 1.** Tại sao `User-Agent` có thể là nguồn SQL injection dù nó không xuất hiện trong query string hoặc body?

**Trả lời:** Vì giá trị header vẫn do client có thể kiểm soát. Nếu ứng dụng lấy nó làm SQL text qua phép nối chuỗi, SQL parser có thể hiểu nó thành cú pháp truy vấn.

**Câu 2.** Dùng prepared statement để ghi `Referer` vào bảng log đã đủ bảo đảm job báo cáo sau này an toàn chưa?

**Trả lời:** Chưa. Khi job đọc lại và dùng giá trị ở một SQL sink mới, nó phải tiếp tục binding hoặc dùng API truy vấn an toàn. Đây là trường hợp second-order SQL injection.

**Câu 3.** Vì sao không được tin `X-Forwarded-For` là IP thật của client chỉ vì request đi qua reverse proxy?

**Trả lời:** Client có thể gửi sẵn header này; độ tin cậy phụ thuộc cấu hình trusted proxy và cách các tầng xử lý chuỗi địa chỉ. Dù IP được xác định đúng, nó vẫn phải được bind khi truy vấn SQL.

**Câu 4.** Có thể truyền header `X-Report-Column` vào placeholder để chọn tên cột không?

**Trả lời:** Placeholder thông thường dành cho value, không dành cho SQL identifier. Phải chọn tên cột từ allowlist hằng số do ứng dụng định nghĩa; kiểm tra quyền xem cột đó.

**Câu 5.** Một request có HTTP status 500 sau khi gửi header chứa dấu nháy. Điều này chứng minh SQL injection đã xảy ra chưa?

**Trả lời:** Chưa. Lỗi có thể đến từ nhiều nguyên nhân. Cần xem code path, cơ chế query execution, log và trạng thái trong môi trường kiểm thử được phép. Đồng thời không được cho rằng status 200 hoặc 403 chứng minh tuyệt đối không có side effect.

## 15. Ghi nhớ

**HTTP header là một nguồn dữ liệu, không phải một quyền điều khiển SQL.** `User-Agent`, `Referer`, `X-Forwarded-For`, `X-Request-ID` và các header tùy biến có thể đi vào query trực tiếp hoặc qua hệ thống log, queue và analytics. Dù header do client gửi hay được proxy chuyển tiếp, **giá trị dùng trong SQL phải tách khỏi cú pháp bằng parameter binding**.

Phòng vệ hiệu quả cần đi cùng kiểm tra schema và trust boundary, allowlist cho SQL identifier, authorization theo actor/tenant/target, quyền database tối thiểu, bảo vệ lại dữ liệu khi tái sử dụng ở sink mới và kiểm thử cả kết quả lẫn tác động trạng thái. Đừng nhầm SQL injection qua header với HTTP header injection hoặc header spoofing: các lỗi có thể phối hợp, nhưng **mỗi ranh giới cần cơ chế bảo vệ riêng**.
