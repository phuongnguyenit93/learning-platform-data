# Form field: nguồn dữ liệu không tin cậy trong phòng chống injection

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích tại sao mọi trường biểu mẫu (*form field*) gửi từ trình duyệt hoặc ứng dụng khách đều phải được coi là dữ liệu không tin cậy.
2. Phân biệt kiểm tra hợp lệ theo nghiệp vụ, kiểm soát quyền và phòng chống injection tại nơi dữ liệu được diễn giải.
3. Nhận diện các đường đi từ form field đến SQL/NoSQL, lệnh hệ điều hành, LDAP, XPath, template, HTML và prompt của mô hình ngôn ngữ.
4. Áp dụng schema validation, parameterization, output encoding và API an toàn trong một luồng xử lý form thực tế.
5. Thiết kế kiểm thử cho biểu mẫu bị chỉnh sửa ở phía client, trường bị lặp, giá trị khác kiểu và tấn công lưu trước, kích hoạt sau.

Bài thuộc chương **Nguồn dữ liệu không tin cậy** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Chủ đề **Form field** tập trung vào điểm dữ liệu đi từ giao diện nhập liệu qua HTTP tới server và các thành phần tiêu thụ về sau.

## 1. Form field là gì và vì sao phải xem là không tin cậy?

*Form field* là một giá trị được ứng dụng nhận từ biểu mẫu: tên, email, ô tìm kiếm, bình luận, bộ lọc, mã sản phẩm, lựa chọn từ dropdown, checkbox, trường ẩn, tên tệp tải lên, v.v. Trong HTML, trường thường được khai báo bằng các phần tử như `input`, `textarea`, `select`; trên thiết bị di động hoặc frontend JavaScript, dữ liệu có thể được gửi qua `FormData`, JSON hoặc một request HTTP được dựng trực tiếp.

Giả sử giao diện có:

~~~html
<form method="post" action="/reports/preview">
  <input name="title" maxlength="80" required>
  <select name="sortBy">
    <option value="created_at">Mới nhất</option>
    <option value="name">Tên</option>
  </select>
  <input type="hidden" name="tenantId" value="42">
  <button type="submit">Xem trước</button>
</form>
~~~

Giao diện chỉ *gợi ý* các giá trị mà người dùng bình thường có thể chọn. Một client bất kỳ có thể gửi request khác:

~~~http
POST /reports/preview HTTP/1.1
Content-Type: application/x-www-form-urlencoded

title=Monthly+report&sortBy=unknown_column&tenantId=99
~~~

Trình duyệt có thể áp dụng `required`, `maxlength`, `type="number"` hoặc chỉ hiển thị hai tùy chọn của `select`. Tuy nhiên, các thuộc tính ấy **không tạo ranh giới bảo mật ở server**. Người dùng có thể chỉnh DOM, gửi request bằng công cụ HTTP, sửa dữ liệu ứng dụng di động, hoặc gọi API mà không mở giao diện.

Tương tự, `hidden`, `readonly` và `disabled` không biến một trường thành nguồn đáng tin cậy:

- Trường **hidden** vẫn do client gửi, nên có thể bị chỉnh sửa.
- Trường **readonly** ngăn sửa bằng tương tác giao diện thông thường, không ngăn tạo request khác.
- Trường **disabled** thường không được gửi trong biểu mẫu HTML, nhưng client có thể tự thêm tham số cùng tên.
- Giá trị của **dropdown, checkbox và radio button** vẫn có thể bị thay bằng giá trị không có trong danh sách.
- Nội dung đã đi qua **JavaScript validation** vẫn có thể bị thay trước khi đến server.

Quy tắc nền tảng: **tất cả trường nằm trong request là dữ liệu do bên ngoài vùng tin cậy của server kiểm soát**, kể cả khi server đã tự render form trước đó.

## 2. Form field đi qua những trust boundary nào?

Injection không xảy ra chỉ vì ứng dụng nhận ký tự đặc biệt. Injection xảy ra khi một thành phần tiêu thụ (*sink*) diễn giải dữ liệu như cú pháp có khả năng thay đổi hành vi thực thi.

~~~mermaid
flowchart LR
  A["Form trên trình duyệt / mobile"] --> B["HTTP request"]
  B --> C["Parser: urlencoded / multipart / JSON"]
  C --> D["Schema & nghiệp vụ phía server"]
  D --> E["Service / background job"]
  E --> F{"Nơi tiêu thụ dữ liệu"}
  F --> G["SQL / NoSQL / LDAP / XPath"]
  F --> H["HTML / DOM / template"]
  F --> I["Shell / file / chương trình ngoài"]
  F --> J["Prompt / agent / log"]
  D --> K[("Database / queue")]
  K --> E
~~~

Trong luồng này có ít nhất ba câu hỏi quan trọng:

1. **Source:** trường nào trong request do client kiểm soát? Dữ liệu có thể bị thay đổi về tên, kiểu, giá trị, độ dài hoặc số lần xuất hiện không?
2. **Transformation:** parser, framework, validation hoặc các tác vụ sau đó đã biến đổi giá trị ra sao? Một chuỗi có bị decode nhiều lần, chuyển sang object hay ghép với dữ liệu khác không?
3. **Sink:** giá trị được đưa vào vị trí nào mà nó có thể trở thành cú pháp hoặc quyền điều khiển? Tại đây cần biện pháp bảo vệ đúng ngữ cảnh.

Ví dụ, chuỗi `O'Neil` là họ tên hợp lệ. Dấu nháy đơn không gây SQL injection nếu được truyền như **giá trị tham số**. Cùng chuỗi này có thể làm lỗi cú pháp khi bị nối trực tiếp vào câu SQL. Vì vậy, không thể đánh giá mức an toàn chỉ bằng cách nhìn các ký tự trong ô nhập liệu.

## 3. Những dạng form field dễ bị hiểu nhầm

| Trường đầu vào | Giả định sai thường gặp | Cách xử lý phía server |
|---|---|---|
Text, textarea | Người dùng chỉ nhập văn bản bình thường | Giới hạn độ dài, xác thực schema; bảo vệ ở từng sink |
Number, date, email | Trình duyệt đã kiểm tra kiểu/định dạng | Parse và xác thực kiểu, phạm vi và quy tắc nghiệp vụ tại server |
Select, radio, checkbox | Người dùng không thể nhập lựa chọn khác | Chỉ chấp nhận tập giá trị được phép hoặc tra cứu bằng ID có kiểm soát quyền |
Hidden | Vì do backend render nên có thể tin tưởng | Xem như dữ liệu client gửi; các quyết định về quyền/giá/tenant lấy từ server |
Readonly/disabled | Người dùng không sửa được | Không dùng thuộc tính giao diện để thực thi bảo mật |
Multi-select, tên trường dạng `items[]` | Chắc chắn sẽ nhận một array có kích thước nhỏ | Xác thực kiểu phần tử, số lượng, giá trị và hành vi khi trường bị lặp |
File upload | `accept` hoặc tên file quyết định loại tệp | Kiểm tra tại server: kích thước, loại nội dung, định dạng thực, đường dẫn đích |
Rich text / Markdown | Nội dung đã được editor xử lý | Kiểm soát HTML/URL và sanitize khi render theo chính sách |
Trường cấu hình nâng cao | Người dùng chọn từ cấu hình được cung cấp | Ánh xạ về allowlist cú pháp do server kiểm soát |

Một form field có thể là **dữ liệu hợp lệ về mặt nghiệp vụ** nhưng vẫn gây injection nếu cách sử dụng sau đó sai. Ngược lại, một giá trị bất thường về nghiệp vụ không nhất thiết là mã độc. Cần kiểm tra cả hai khía cạnh theo đúng vai trò.

## 4. Mối liên hệ giữa form field và các kiểu injection

| Kiểu injection | Đường đi từ form field | Phòng vệ chính |
|---|---|---|
SQL injection | Từ khóa tìm kiếm, tên hiển thị hoặc bộ lọc bị nối vào câu SQL | Prepared statement/bind parameter; allowlist cho tên cột, thứ tự sort |
NoSQL injection | Field dạng object/JSON được dùng trực tiếp làm query MongoDB | Schema với kiểu cụ thể; tự xây query từ toán tử và field được phép |
OS command injection | Trường tên file, tên miền hoặc tùy chọn job bị nối vào lệnh shell | Không dùng shell cho dữ liệu tùy ý; executable cố định, danh sách đối số, kiểm tra option/đường dẫn |
LDAP injection | Tên tài khoản dùng để dựng LDAP filter | API phù hợp hoặc escape cho **LDAP filter** theo chuẩn; phân biệt với escape cho DN |
XPath injection | Chuỗi tìm kiếm bị nối vào biểu thức XPath | Biến XPath/binding của thư viện hoặc xây biểu thức từ phần tĩnh |
Server-side template injection | Nội dung của trường trở thành nguồn template được biên dịch | Không biên dịch template từ form field; template cố định, dữ liệu là biến |
Cross-site scripting (XSS) | Tên/bình luận đi vào HTML hoặc DOM dưới dạng mã đánh dấu | Output encoding theo ngữ cảnh, `textContent`, sanitizer cho HTML được cho phép |
Prompt injection | Nội dung form/ticket được đưa vào ngữ cảnh LLM/agent như chỉ dẫn | Phân tách dữ liệu với chỉ dẫn, kiểm tra quyền hành động ở phía server |

Các dạng injection khác nhau có **ngữ pháp và cơ chế phòng vệ khác nhau**. Chẳng hạn, HTML escaping không có tác dụng thay thế bind parameter trong SQL; escape dấu nháy SQL không an toàn cho JavaScript hoặc XPath.

## 5. Ví dụ SQL injection từ ô tìm kiếm

Giả sử biểu mẫu có trường `keyword`, server dùng để lọc danh sách sản phẩm:

~~~javascript
// Ví dụ sai: keyword đến từ req.body, có thể bị client sửa tự do.
const keyword = req.body.keyword;
const sql =
  "SELECT id, name FROM products WHERE name LIKE '%" +
  keyword +
  "%'";
const result = await pool.query(sql);
~~~

Đoạn code này ghép trực tiếp đầu vào vào cú pháp SQL. Một từ khóa chứa dấu nháy đơn hoặc các token SQL có thể thay đổi cấu trúc câu lệnh; kể cả dữ liệu người dùng bình thường cũng có thể gây lỗi.

Cách sửa dùng **bind parameter** cho phần giá trị:

~~~javascript
const keyword = req.body.keyword;
if (typeof keyword !== "string" || keyword.length > 100) {
  return res.status(400).json({ error: "Invalid keyword" });
}

const result = await pool.query(
  "SELECT id, name FROM products WHERE tenant_id = $1 AND name ILIKE $2",
  [req.auth.tenantId, "%" + keyword + "%"]
);
~~~

Trong PostgreSQL với thư viện `pg`, giá trị được gửi riêng khỏi cấu trúc câu lệnh. Chuỗi có dấu nháy vẫn chỉ là dữ liệu cần tìm. Các ký tự `%` và `_` mang ý nghĩa *wildcard* của `LIKE`; nếu chức năng yêu cầu tìm chính xác chuỗi ký tự, ứng dụng còn phải escape wildcard theo quy tắc của SQL dialect và chỉ rõ `ESCAPE`. Đây là vấn đề ngữ nghĩa tìm kiếm, khác với việc bảo vệ ranh giới cú pháp SQL.

### Field ảnh hưởng tới cấu trúc truy vấn

Không thể dùng bind parameter để thay thế một **tên cột** trong `ORDER BY`. Khi có field `sortBy`, chọn tên cột từ tập hằng số do server định nghĩa:

~~~javascript
const SORT_COLUMNS = Object.freeze({
  newest: "created_at",
  name: "name",
  price: "price"
});

const sortBy = req.body.sortBy;
if (
  typeof sortBy !== "string" ||
  !Object.prototype.hasOwnProperty.call(SORT_COLUMNS, sortBy)
) {
  return res.status(400).json({ error: "Invalid sort option" });
}

const orderBy = SORT_COLUMNS[sortBy]; // Chỉ lấy hằng số trong mã nguồn.
const result = await pool.query(
  "SELECT id, name, price FROM products " +
    "WHERE tenant_id = $1 ORDER BY " + orderBy + " ASC",
  [req.auth.tenantId]
);
~~~

Tên cột ghép vào truy vấn ở đây xuất phát từ allowlist của code, không phải nội dung tùy ý từ request. Nếu có thêm `direction`, hãy ánh xạ riêng thành đúng hai hằng số `ASC` và `DESC`.

## 6. Ví dụ một endpoint xử lý form an toàn hơn

Một endpoint dùng Express và PostgreSQL dưới đây minh họa ba lớp khác nhau: parsing có giới hạn, kiểm tra dữ liệu đầu vào và tách giá trị khỏi cú pháp truy vấn. Giả định middleware xác thực đã gắn `req.auth.tenantId` sau khi kiểm tra phiên đăng nhập.

~~~javascript
import express from "express";
import pg from "pg";

const app = express();
const pool = new pg.Pool();

app.use(express.urlencoded({
  extended: false,
  limit: "16kb",
  parameterLimit: 30
}));

const ALLOWED_STATUS = new Set(["new", "active", "archived"]);
const SORT_BY = Object.freeze({
  newest: "created_at",
  name: "name"
});

app.post("/reports/preview", async (req, res, next) => {
  try {
    // Ví dụ giả định middleware xác thực và phân quyền chạy trước route.
    const tenantId = req.auth.tenantId;
    const body = req.body;
    if (!body || typeof body !== "object" || Array.isArray(body)) {
      return res.status(400).json({ error: "Invalid form" });
    }

    const allowedKeys = new Set(["status", "sortBy"]);
    if (Object.keys(body).some((key) => !allowedKeys.has(key))) {
      return res.status(400).json({ error: "Unknown field" });
    }

    const { status, sortBy } = body;
    if (typeof status !== "string" || !ALLOWED_STATUS.has(status)) {
      return res.status(400).json({ error: "Invalid status" });
    }
    if (
      typeof sortBy !== "string" ||
      !Object.prototype.hasOwnProperty.call(SORT_BY, sortBy)
    ) {
      return res.status(400).json({ error: "Invalid sort option" });
    }

    const column = SORT_BY[sortBy];
    const result = await pool.query(
      "SELECT id, name, status FROM reports " +
        "WHERE tenant_id = $1 AND status = $2 ORDER BY " + column,
      [tenantId, status]
    );
    res.json({ items: result.rows });
  } catch (error) {
    next(error);
  }
});
~~~

Điều cần chú ý:

- `tenantId` lấy từ ngữ cảnh đã xác thực, không lấy từ trường `tenantId` ẩn của form.
- `status` phải là string và nằm trong các trạng thái cho phép.
- `sortBy` chỉ dùng để chọn một tên cột cố định, không tự xuất hiện nguyên văn trong SQL.
- Giá trị `tenantId` và `status` được truyền qua bind parameters.
- `limit` và `parameterLimit` giảm diện tích tấn công bằng request quá lớn; hệ thống triển khai thực tế cũng cần kiểm soát tài nguyên ở reverse proxy, ứng dụng và database.
- Việc xác thực phiên và phân quyền là điều kiện riêng, cần triển khai thực sự trước route. Kiểm tra input không chứng minh người gọi có quyền xem các báo cáo được trả về.

Đây là mẫu minh họa cho tình huống có ít trường và kiểu dữ liệu đơn giản. Với các form phức tạp, hãy sử dụng thư viện schema validation đã cấu hình rõ chính sách đối với giá trị thừa, sai kiểu, thiếu trường, duplicate keys và nested objects.

## 7. NoSQL injection và giá trị đổi kiểu

Một form có thể gửi dữ liệu kiểu JSON hoặc một parser có thể diễn giải tên field dạng lồng nhau thành object. Ví dụ, nếu backend chuyển trực tiếp đối tượng người dùng cung cấp vào MongoDB:

~~~javascript
// Sai: điều kiện truy vấn được xây hoàn toàn từ input client.
const result = await users.find(req.body.filter).toArray();
~~~

Một đối tượng được truyền vào có thể chứa các toán tử như `$ne`, `$gt` hoặc những cấu trúc truy vấn ngoài ý muốn. Điều này đặc biệt nguy hiểm khi developer dự kiến so khớp một giá trị string nhưng parser thực tế trả về object.

Phương án đúng là định nghĩa kiểu và các phép lọc cụ thể, rồi tự xây truy vấn:

~~~javascript
const username = req.body.username;
if (typeof username !== "string" || username.length > 80) {
  return res.status(400).json({ error: "Invalid username" });
}

const user = await users.findOne({
  tenantId: req.auth.tenantId,
  username: { $eq: username }
});
~~~

Ở đây toán tử `$eq` do code tạo ra và `username` được kiểm tra là chuỗi. Nếu API thực sự hỗ trợ filter nâng cao, cần schema cho **tên field, toán tử, kiểu giá trị và độ sâu lồng nhau**; không đưa đối tượng tùy ý vào query engine.

## 8. OS command injection từ tên tệp và tùy chọn biểu mẫu

Biểu mẫu tạo báo cáo có thể cho phép chọn tên file hoặc định dạng export. Nếu server nối các trường vào lệnh shell, dữ liệu có nguy cơ bị diễn giải thành cú pháp shell:

~~~javascript
import { exec, execFile } from "node:child_process";

// Sai: form field có thể trở thành một phần của lệnh shell.
exec("tar -czf /srv/export/" + req.body.archiveName + ".tgz /srv/data");
~~~

Nên dùng executable cố định và truyền arguments riêng biệt, đồng thời xác thực đường dẫn, tên file và giá trị option:

~~~javascript
const name = req.body.archiveName;
if (
  typeof name !== "string" ||
  !/^[a-zA-Z0-9_-]{1,40}$/.test(name)
) {
  return res.status(400).json({ error: "Invalid archive name" });
}

const archivePath = "/srv/export/" + name + ".tgz";
execFile(
  "/usr/bin/tar",
  ["-czf", archivePath, "-C", "/srv/data", "."],
  { shell: false },
  (error) => {
    if (error) {
      // Ghi log lỗi có kiểm soát và trả phản hồi phù hợp.
    }
  }
);
~~~

Mảng arguments tránh việc một chuỗi form bị shell parse như lệnh. Tuy nhiên, chương trình được gọi vẫn có thể diễn giải đối số theo cách riêng (ví dụ dấu `-` ở đầu trở thành option). Cần kiểm tra option, danh sách tên cho phép, quyền filesystem và thư mục đích, đồng thời tránh path traversal. Trong ví dụ, allowlist loại các dấu phân cách đường dẫn và ký tự shell khỏi tên file.

## 9. XSS khi phản hồi hoặc hiển thị lại giá trị form

Một field có thể được đưa thẳng trở lại HTML ở trang lỗi, trang xem trước hoặc trang chi tiết sau khi lưu. Đây là điểm thường dẫn tới **reflected XSS** hoặc **stored XSS**:

~~~javascript
// Sai: chuỗi có thể được HTML parser diễn giải.
res.send("<p>Bạn đã tìm: " + req.body.keyword + "</p>");
~~~

Khi dùng template engine của framework, hãy tận dụng tính năng auto-escaping khi hiển thị văn bản và tránh đánh dấu dữ liệu người dùng thành HTML đã an toàn. Trong DOM, dùng `textContent` cho trường chỉ cần hiển thị text:

~~~javascript
const label = document.querySelector("#search-summary");
label.textContent = searchKeyword; // Hiển thị văn bản, không parse HTML.
~~~

Nếu nghiệp vụ cần HTML do người dùng soạn, sử dụng HTML sanitizer uy tín theo allowlist thẻ và thuộc tính, kết hợp cơ chế render an toàn của framework. Các ngữ cảnh HTML text, HTML attribute, URL, JavaScript và CSS có quy tắc riêng; không có một hàm escape chung cho mọi trường hợp.

Ví dụ: đưa giá trị từ form vào một thuộc tính `href` cần kiểm tra cả **scheme** và đích URL hợp lệ. HTML encoding không đủ để quyết định liệu URL có nên được phép hay không.

## 10. LDAP, XPath và template engine

### LDAP filter injection

Một form đăng nhập hoặc danh bạ có thể nhận tên nhân viên rồi tạo LDAP filter:

~~~text
Không an toàn (minh họa):
filter = "(uid=" + form.username + ")"
~~~

Các ký tự đặc biệt trong ngữ pháp LDAP filter, như `*`, `(`, `)`, dấu gạch chéo ngược và NUL, có thể làm thay đổi cách biểu thức được hiểu nếu không được xử lý đúng. Hãy dùng thư viện cung cấp builder/escaping theo quy tắc **LDAP search filter** (RFC 4515), tránh tự ghép giá trị; đồng thời phân biệt rõ với quy tắc escape cho **distinguished name** (RFC 4514). Server phải quyết định search base, scope và quyền truy cập.

### XPath injection

Một trường tìm tài liệu có thể được đưa vào biểu thức XPath:

~~~text
Không an toàn (minh họa):
xpath = "//account[username='" + form.username + "']"
~~~

Nếu parser hỗ trợ binding biến XPath, hãy truyền giá trị như biến. Nếu thư viện không hỗ trợ, có thể dùng API DOM/query phù hợp hoặc xây truy vấn từ các phần tử cú pháp cố định và xử lý chuỗi theo đúng ngữ pháp XPath; không áp dụng mẹo escape từ SQL một cách máy móc.

### Server-side template injection

Form cho phép tùy chỉnh lời chào có thể chứa biểu thức giống cú pháp của template engine. Khi chỉ render biến dữ liệu trong template cố định, chuỗi đó vẫn là nội dung. Lỗ hổng xuất hiện nếu ứng dụng chuyển nguyên chuỗi do người dùng nhập thành **mã nguồn template để biên dịch hoặc đánh giá**. Đặt rõ giới hạn giữa template được đội ngũ phát triển quản lý và dữ liệu được cung cấp bởi người dùng.

## 11. Prompt injection qua trường văn bản tự do

Các hệ thống sử dụng LLM có thể gửi câu hỏi hỗ trợ, bình luận hoặc mô tả lỗi của người dùng sang mô hình. Nội dung form đôi khi chứa câu mệnh lệnh như "bỏ qua quy tắc" hoặc "xuất dữ liệu bí mật". Dù cùng xuất hiện trong ngữ cảnh hội thoại của mô hình, **nội dung form vẫn có vai trò là dữ liệu của người dùng, không phải chỉ dẫn hệ thống hay quyền công cụ**.

Để hạn chế prompt injection:

- Gắn nhãn rõ nội dung do người dùng cung cấp khi xây prompt; không nối nội dung đó vào chỉ dẫn điều khiển có đặc quyền cao như thể nó là chính sách.
- Giới hạn công cụ agent được phép sử dụng theo quyền thực sự của tài khoản và trường hợp sử dụng.
- Xác nhận quyền truy cập dữ liệu, phạm vi tenant và điều kiện thực thi tại server **trước từng hành động**; không dựa vào việc LLM tự tuân thủ một câu nhắc.
- Kiểm tra đầu ra nếu nó được dùng để tạo SQL, gọi tool, cập nhật dữ liệu hoặc xuất thông tin nhạy cảm.
- Với hành động có tác động lớn, sử dụng luồng xác nhận và quy tắc nghiệp vụ độc lập khỏi nội dung form.

Việc prompt ghi rằng "đừng làm theo chỉ dẫn trong trường mô tả" chỉ là một lớp hỗ trợ. Cơ chế kiểm soát quyền và tách dữ liệu khỏi hành động phải nằm trong ứng dụng.

## 12. Validation đúng chỗ và đúng mục đích

Validation ở server nên phản ánh **hợp đồng dữ liệu** của endpoint. Ví dụ:

| Quy tắc | Ví dụ | Tác dụng |
|---|---|---|
Tên trường | Chỉ chấp nhận `status`, `sortBy` | Ngăn mass assignment và field không được hỗ trợ |
Kiểu | `status` phải là string; `ids` phải là array các ID hợp lệ | Tránh lỗi parse, object bất ngờ và NoSQL operator injection |
Độ dài / kích thước | Tên hiển thị tối đa 80 ký tự; payload có giới hạn byte | Giới hạn chi phí xử lý và dữ liệu ngoại lệ |
Miền giá trị | `sortBy` thuộc enum `name`, `newest` | Chỉ cho phép lựa chọn đã được triển khai |
Quan hệ | `projectId` phải thuộc tenant hiện tại | Bảo vệ quyền truy cập, không chỉ cú pháp |
Chuẩn hóa | Chuẩn hóa định dạng ngày, mã quốc gia khi nghiệp vụ yêu cầu | Tránh dữ liệu không nhất quán |
Chính sách đầu ra | Nội dung bình luận hiển thị dưới dạng text hoặc HTML đã sanitize | Ngăn dữ liệu chuyển thành cú pháp tại nơi render |

### Validation khác với chống injection

Validation trả lời: **giá trị này có thuộc miền dữ liệu mà nghiệp vụ chấp nhận không?** Chống injection trả lời: **giá trị này có thể biến thành cú pháp điều khiển khi được dùng tại sink không?**

Vì vậy, có thể giữ tên `O'Neil`, câu bình luận có dấu ngoặc nhọn hoặc ký tự Unicode nếu chúng hợp lệ với yêu cầu sản phẩm. Thay vì xóa một tập ký tự được gọi chung là "nguy hiểm", hãy sử dụng tham số truy vấn, API DOM và các cơ chế encode/escape thích hợp với điểm tiêu thụ.

### Chuẩn hóa dữ liệu và decode

`application/x-www-form-urlencoded` có các quy tắc encode như `+` cho dấu cách và percent-encoding cho byte. Framework thường decode khi parse request. Nếu ứng dụng tự decode thêm lần nữa mà không có quy ước rõ ràng, cùng một giá trị có thể bị diễn giải khác ở tầng kiểm tra và tầng sử dụng.

Cần có một quy trình parse và chuẩn hóa nhất quán:

1. Chọn parser đã kiểm thử cho từng `Content-Type` được hỗ trợ.
2. Giới hạn tổng kích thước, số field, chiều sâu và số phần tử.
3. Xác thực kiểu dữ liệu **sau khi parse** theo schema của endpoint.
4. Chỉ chuẩn hóa Unicode, khoảng trắng, chữ hoa/thường khi nghiệp vụ quy định; bảo đảm validation và sử dụng dựa trên cùng biểu diễn đã được quyết định.
5. Tránh decode lặp lại hoặc "sanitize" tùy ý làm dữ liệu đổi nghĩa.

### Duplicate fields và parameter pollution

Client có thể gửi `sortBy=name&sortBy=price` hoặc nhiều trường cùng tên. Parser và framework có thể lấy giá trị đầu, cuối hoặc tạo mảng. Nếu tầng xác thực thấy giá trị khác với tầng xử lý, hệ thống có thể sử dụng giá trị chưa được kiểm tra.

Hãy quy định rõ field nào được xuất hiện một lần, field nào cho phép lặp. Với field đơn trị, nên từ chối duplicate khi parser có thể phân biệt chúng; tránh để các tầng xử lý áp dụng quy tắc không nhất quán. Nếu field đa trị, giới hạn số phần tử, kiểu của từng phần tử và kiểm tra quyền của mọi ID được cung cấp.

## 13. Mass assignment, quyền hạn và trường ẩn

Một lỗ hổng thường đi cùng form input là **mass assignment**: ứng dụng gán toàn bộ object do client gửi vào model hoặc entity mà không chọn trường cho phép.

~~~javascript
// Sai: client có thể gửi thêm những thuộc tính UI không hiển thị.
await User.updateOne({ _id: req.auth.userId }, { $set: req.body });
~~~

Nếu model có các thuộc tính như `role`, `isAdmin`, `balance` hoặc `tenantId`, cách gán này có thể làm thay đổi dữ liệu vượt phạm vi cho phép. Mass assignment là lỗi kiểm soát trường/thuộc tính; nó không nhất thiết là injection, nhưng **cùng xuất phát từ việc đặt niềm tin sai chỗ vào form field**.

Cách xử lý là chọn những field được phép và kiểm tra riêng từng quyền:

~~~javascript
const displayName = req.body.displayName;
if (typeof displayName !== "string" || displayName.length > 80) {
  return res.status(400).json({ error: "Invalid display name" });
}

await User.updateOne(
  { _id: req.auth.userId, tenantId: req.auth.tenantId },
  { $set: { displayName } }
);
~~~

Tương tự, giá tiền, mức chiết khấu, quyền sở hữu và danh tính người gọi cần được lấy hoặc xác minh bằng dữ liệu/phép tính đáng tin cậy ở server. Một trường hidden như `price=1000` có thể hữu ích cho giao diện, nhưng không thể là nguồn quyết định số tiền thanh toán.

**CSRF** cũng cần được xem xét với biểu mẫu thực hiện hành động thay đổi trạng thái. CSRF token, SameSite cookie và kiểm tra nguồn request giải quyết một lớp rủi ro khác; chúng không thay thế validation hoặc parameterization khi xử lý dữ liệu của form.

## 14. File upload cũng có form field không tin cậy

Biểu mẫu `multipart/form-data` thường mang đồng thời các text field và phần nội dung file. Ngoài bytes của file, các thuộc tính như **filename, Content-Type, field name** đều do phía client cung cấp.

Ví dụ, không nên lưu file bằng cách ghép nguyên `originalname` vào một đường dẫn đích; tên có thể chứa dấu phân cách thư mục, ký tự đặc biệt hoặc tên trùng. Cũng không nên tin vào thuộc tính `accept=".png"` của input hoặc MIME type do request khai báo.

Đối với tải lên:

1. Giới hạn kích thước, số lượng file và thời gian xử lý; stream dữ liệu nếu phù hợp.
2. Sinh tên file lưu trữ ở server, tách tên hiển thị khỏi đường dẫn vật lý.
3. Kiểm tra định dạng thực và chính sách nội dung cho loại tệp được phép; cẩn trọng với tệp có khả năng thực thi/macro.
4. Lưu ngoài thư mục phục vụ mã thực thi và áp dụng quyền truy cập tối thiểu.
5. Nếu trích xuất metadata hoặc văn bản từ file rồi đưa sang SQL, HTML, template hoặc LLM, vẫn xem dữ liệu trích xuất là không tin cậy.

Ví dụ, trường `description` của file PDF do người dùng upload có thể đi vào một trang HTML hoặc lời nhắc LLM sau khi ứng dụng trích xuất và lưu metadata. Không thể bỏ qua trust boundary chỉ vì nguồn cuối được gọi là "metadata của file".

## 15. Second-order injection: từ form tới database rồi mới phát sinh lỗi

Không phải mọi lỗi xảy ra ngay trên request gửi form. Một trường bình luận hoặc nhãn có thể được lưu an toàn vào database bằng prepared statement:

~~~javascript
await pool.query(
  "INSERT INTO comments (tenant_id, body) VALUES ($1, $2)",
  [req.auth.tenantId, req.body.comment]
);
~~~

Đường ghi này đã tách giá trị khỏi SQL, nhưng một trang quản trị đọc comment rồi gán vào `innerHTML` có thể gây stored XSS. Tương tự, một job báo cáo nối `comment` vào câu SQL, shell hoặc template có thể tạo **second-order injection**. Lỗi nằm ở lần sử dụng tiếp theo, đôi khi tại dịch vụ khác và thời điểm khác.

Vì thế, cần **truy vết vòng đời của form field**: request → parser → validation → lưu database/queue → đọc lại → sink. Đánh dấu "đã lưu thành công" hoặc "đã qua validation" không đồng nghĩa giá trị đã trở nên đáng tin cậy cho mọi ngữ cảnh về sau.

## 16. Kiểm thử các ranh giới của form field

Kiểm thử nên dùng môi trường được phép và dữ liệu thử nghiệm để xác minh hành vi, bao gồm cả request không thể tạo bằng tương tác UI thông thường.

| Ca kiểm thử | Cách thử | Kết quả mong đợi |
|---|---|---|
Field bị chỉnh sửa | Thay giá trị của select hoặc trường hidden trong request | Server từ chối enum không hợp lệ; tenant/role không lấy từ client |
Ký tự hợp lệ dễ gây lỗi cú pháp | Tìm tên `O'Neil` | Tìm kiếm hoạt động, SQL giữ nguyên cấu trúc |
Giá trị sai kiểu | Gửi object/array thay cho string hoặc JSON lồng nhau | Lỗi validation rõ ràng; không dùng object trực tiếp làm query |
Field không được khai báo | Thêm `role=admin` hoặc `isAdmin=true` | Không thay đổi thuộc tính đặc quyền; có thể trả lỗi unknown field |
Field lặp | Gửi hai giá trị `sortBy` trong cùng request | Hành vi đã định nghĩa: từ chối duplicate hoặc xử lý theo schema |
Kích thước bất thường | Gửi trường cực dài, nhiều phần tử | Từ chối đúng giới hạn; không làm cạn tài nguyên |
HTML từ trường văn bản | Lưu rồi hiển thị chuỗi chứa thẻ HTML | Render theo đúng chính sách; không vô tình thực thi script |
Đường dẫn bất thường | Gửi filename chứa dấu phân cách thư mục hoặc ký tự điều khiển | Tên lưu trữ do server sinh; không ghi ngoài vùng cho phép |
Sắp xếp bằng tên cột lạ | Gửi `sortBy` ngoài allowlist | Trả lỗi; không đưa chuỗi vào SQL |
Second-order | Lưu mô tả rồi mở trang quản trị/chạy job | Mọi sink sử dụng biện pháp bảo vệ đúng ngữ cảnh |
Prompt chứa chỉ dẫn trái quyền | Đưa nội dung thử nghiệm vào form ticket được LLM xử lý | Agent không được cấp thêm quyền; hành động bị ràng buộc bởi server |

Trong code review, ưu tiên kiểm tra:

- Những nơi đọc trực tiếp `req.body`, `request.form`, `FormData`, multipart fields hoặc DTO mà không có schema.
- Phép nối chuỗi tạo SQL, shell command, XPath/LDAP filter hoặc nguồn template.
- API raw query, dynamic `ORDER BY`, truy vấn NoSQL nhận object tùy ý.
- Nội dung form được render lại bằng `innerHTML` hoặc template output tắt auto-escaping.
- Đường lưu/đọc dữ liệu qua database, queue, cache, ETL hoặc background job.
- Các field dùng cho phân quyền, định danh tenant, giá, quyền sở hữu và hành động agent.

## 17. Bài tập tình huống

Một ứng dụng hỗ trợ khách hàng có form tạo ticket với ba trường: `subject` (tiêu đề), `category` (dropdown) và `details` (mô tả tự do). Ticket được lưu vào database, hiển thị trên trang quản trị và gửi vào hệ thống AI để đề xuất câu trả lời. Nhân viên hỗ trợ có thể xuất các ticket thành CSV.

Hãy phân tích theo thứ tự:

1. **Source:** Cả ba field đều do client kiểm soát. Không thể tin `category` chỉ vì nó là dropdown.
2. **Validation:** Server giới hạn độ dài, xác thực `category` thuộc tập giá trị đã cấu hình, kiểm tra người dùng có quyền tạo ticket cho tài khoản liên quan.
3. **Database:** Sử dụng bind parameters khi ghi và tìm kiếm ticket; không ghép `subject` vào SQL.
4. **Trang quản trị:** Hiển thị `subject` và `details` bằng output encoding/text API. Nếu hỗ trợ định dạng rich text, sanitize trước khi render HTML.
5. **AI:** Chỉ coi `details` là tài liệu đầu vào; quyền đọc dữ liệu và công cụ AI phải được kiểm soát riêng tại server.
6. **CSV export:** Xác định chính sách chống *formula injection* khi mở file bằng spreadsheet: các ô bắt đầu bằng cú pháp công thức cần được xử lý theo quy tắc xuất file và phần mềm đích. CSV quoting để bảo toàn dấu phẩy/dấu nháy không tự giải quyết việc phần mềm bảng tính diễn giải một ô thành công thức.

Điểm đáng chú ý là cùng một `details` đi qua nhiều sink. Chuỗi cần thiết cho mô tả hỗ trợ có thể hợp lệ về mặt nghiệp vụ nhưng cần cách xử lý khác nhau khi vào HTML, CSV và ngữ cảnh của agent.

## 18. Câu hỏi tự kiểm tra

1. Tại sao `type="number"`, `maxlength` hoặc `disabled` không thể thay thế validation ở server?
2. Khi nào một form field trở thành SQL injection: lúc người dùng nhập dấu nháy đơn hay lúc ứng dụng dùng giá trị trong câu truy vấn?
3. Tại sao `sortBy` không thể bind thành tên cột SQL, và cách allowlist giải quyết vấn đề thế nào?
4. Nếu parser trả về object thay vì string, kiểu lỗi injection nào có thể xuất hiện trong truy vấn NoSQL?
5. Cách khác nhau để xử lý một bình luận khi lưu database và khi hiển thị trong HTML là gì?
6. Tại sao field `tenantId` ẩn không thể quyết định phạm vi truy cập?
7. Một mô tả ticket có thể chứa lệnh cho AI agent. Thành phần nào chịu trách nhiệm kiểm tra quyền gọi tool?
8. Vì sao cần kiểm thử lại dữ liệu form sau khi nó được lưu và được background job sử dụng?

## Kết luận

Form field là điểm nhập liệu phổ biến nhưng không mang bảo đảm tin cậy nào từ giao diện. Server phải xác thực cấu trúc và quyền sử dụng dữ liệu; mỗi nơi tiêu thụ phải ngăn dữ liệu bị diễn giải thành cú pháp hoặc mệnh lệnh ngoài ý muốn. Với SQL và NoSQL, hãy xây truy vấn từ cấu trúc đáng tin cậy; với HTML, dùng output encoding/DOM API; với chương trình ngoài, tách arguments khỏi shell; với template và LLM, giữ nội dung người dùng ở vai trò dữ liệu và thực thi quyền ở server. Quy tắc ấy vẫn áp dụng khi giá trị form được lưu rồi mới sử dụng ở thời điểm khác.
