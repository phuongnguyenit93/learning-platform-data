# Structured API

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **Structured API** (API có cấu trúc) trong phòng chống injection: ý định thao tác, cú pháp được phép và dữ liệu đầu vào được biểu diễn bằng **các thành phần tách biệt**, thay vì tạo một chuỗi lệnh lớn từ dữ liệu không tin cậy.
- Nhận diện nơi dữ liệu bị chuyển thành cú pháp hoặc chỉ thị tại các ranh giới SQL/NoSQL, OS command, LDAP/XPath, template, HTML và công cụ AI.
- Sử dụng các cơ chế thích hợp như **bind parameters**, đối tượng truy vấn được tạo theo schema, danh sách đối số của tiến trình, DOM text API và schema của tool arguments.
- Biết giới hạn của Structured API: một đối tượng có cấu trúc do client tự tạo vẫn có thể chứa toán tử nguy hiểm, tên cột động không nhất thiết bind được, và đối số chương trình vẫn có ngữ pháp riêng.
- Kết hợp xác thực, phân quyền, input validation, kiểm soát tài nguyên, output encoding và kiểm thử để giữ an toàn ở **từng đích diễn giải**.

Bài thuộc chương **Safe API** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Chủ đề nằm trong bức tranh phòng ngừa injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection.

## 1. Structured API là gì?

Trong ngữ cảnh bảo mật, **Structured API** là giao diện lập trình cho phép ứng dụng mô tả một thao tác qua các thành phần có vai trò rõ ràng: loại thao tác, tên trường hoặc tài nguyên được chọn từ tập cho phép, tham số **giá trị**, tùy chọn và quyền thực thi. Thư viện hoặc thành phần phía nhận xử lý cấu trúc này theo một hợp đồng xác định.

Thay vì cho một chuỗi không tin cậy tự quyết định ý nghĩa của cả câu lệnh, ứng dụng cung cấp các phần được phép thay đổi dưới dạng **dữ liệu**. Ví dụ:

~~~text
Ghép chuỗi dễ lỗi:
  "SELECT ... WHERE email = '" + input + "'"
                      ^
             input có thể thành cú pháp SQL

API có cấu trúc:
  Query text:  SELECT ... WHERE email = $1
  Values:      [input]
                         ^
                input chỉ là giá trị bind
~~~

Một lời gọi có cấu trúc thường có thể kiểm tra riêng **trường nào**, **toán tử nào**, **giá trị nào**, **đối tượng nào** và **ai được quyền**. Nó cũng giúp quá trình review phát hiện nơi ứng dụng cố tình cho phép cú pháp động.

**Không phải cứ truyền JSON hay object là tự động an toàn.** Nếu object JSON được gửi nguyên vẹn từ client tới một query engine có khả năng hiểu các key như toán tử, thì client vẫn đang điều khiển cú pháp. Mức độ an toàn phụ thuộc vào **ai xây cấu trúc** và **ý nghĩa của từng trường** tại bên thực thi.

### So sánh nhanh

| Kiểu giao diện | Ví dụ | Rủi ro và cách xử lý |
| --- | --- | --- |
| Chuỗi lệnh ghép tay | `"SELECT ... " + input` | Dễ biến dữ liệu thành cú pháp khi thiếu ngăn cách |
| API bind giá trị | `query(sqlText, [value])` | Giá trị tách khỏi SQL; các phần cú pháp động vẫn phải kiểm soát |
| Query builder có kiểu | `where("id", "=", id)` | Giúp định nghĩa cấu trúc, nhưng phải kiểm soát tên trường/toán tử động |
| API truyền danh sách đối số | `execFile(program, [arg1, arg2])` | Không để shell phân tích chuỗi; chương trình con vẫn có quy tắc đối số |
| API DOM nhập text | `node.textContent = value` | Chuỗi được tạo thành text node, không phải HTML source |
| Object hoặc JSON do client gửi | `find(req.body.filter)` | Có thể **không an toàn** nếu engine hiểu key trong object thành toán tử |

## 2. Structured API bảo vệ ranh giới tin cậy nào?

Injection xuất hiện khi dữ liệu từ nguồn có mức tin cậy thấp được đặt ở vị trí mà một bộ diễn giải có thể hiểu thành **chỉ thị có khả năng thay đổi hành vi**.

~~~mermaid
flowchart LR
    U["Nguồn không tin cậy\nHTTP, file, webhook, tài liệu"] --> C["Application\nSchema + authorization"]
    C --> B{"Biểu diễn đầu vào cho sink"}
    B -->|"Chuỗi cú pháp ghép với dữ liệu"| I["SQL parser / shell /\ntemplate / HTML / AI"]
    B -->|"Thao tác có cấu trúc + giá trị tách biệt"| S["Structured API\nvà ràng buộc theo ngữ cảnh"]
    I --> R["Nguy cơ injection"]
    S --> V["Sink xử lý giá trị\ntrong phạm vi đã chọn"]
~~~

Để xem một API có giữ được ranh giới hay không, cần kiểm tra:

1. **Nguồn (source):** ai có thể điều khiển trường dữ liệu? Client, dịch vụ đối tác, người quản trị, dữ liệu lấy từ database, hay tài liệu AI truy xuất?
2. **Ngữ pháp tại sink:** bộ phận nhận hiểu chuỗi, object hoặc danh sách tham số thế nào? Nó có phân tích lại như ngôn ngữ lệnh không?
3. **Phần do ứng dụng chọn:** tên trường, toán tử, executable, template source, tên tool hay hành động có được kiểm soát bởi mã/chính sách server không?
4. **Phần do bên ngoài cung cấp:** dữ liệu có nằm trong vị trí **giá trị** được ràng buộc rõ không? Hay có thể thoát ra thay đổi cấu trúc?
5. **Quyền và tác động:** sink chạy với quyền gì, và người yêu cầu có được thực hiện hành động với tài nguyên cụ thể không?

Một API có cấu trúc tốt giúp **thu hẹp vùng được phép thay đổi**. Chẳng hạn người dùng có thể cung cấp địa chỉ email, nhưng ứng dụng quyết định bảng cần đọc, cột nào dùng để so khớp, quyền truy cập dữ liệu và số bản ghi tối đa.

## 3. Nền tảng của thiết kế: contract và dữ liệu có kiểu

Trước khi gọi bất kỳ sink nào, hãy định nghĩa một hợp đồng input tương ứng với nghiệp vụ, chứ không để client gửi trực tiếp “ngôn ngữ điều khiển” của backend.

Ví dụ API tìm kiếm giao dịch chỉ chấp nhận:

~~~json
{
  "status": "paid",
  "sort": "newest",
  "limit": 20
}
~~~

Một hợp đồng ví dụ bằng JSON Schema:

~~~json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["status", "sort", "limit"],
  "properties": {
    "status": {
      "type": "string",
      "enum": ["paid", "pending", "refunded"]
    },
    "sort": {
      "type": "string",
      "enum": ["newest", "oldest"]
    },
    "limit": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    }
  }
}
~~~

Schema giúp ràng buộc hình dạng và tập giá trị. Tuy nhiên:

- Validation phải thật sự chạy ở **phía server** trước khi thực hiện thao tác.
- Parser request cũng cần giới hạn dung lượng, độ sâu và số phần tử để tránh lạm dụng tài nguyên **trước** khi validation hoàn tất.
- `status` và `limit` sau khi hợp lệ vẫn phải được truyền như **giá trị** vào database.
- `sort` là **khóa lựa chọn** mà server ánh xạ sang cú pháp SQL được định nghĩa trước; không chuyển thẳng chuỗi do client gửi vào `ORDER BY`.
- Quyền đọc giao dịch của người dùng/tenant là **một kiểm tra độc lập**.

### Typed DTO không tự động là quyền truy cập

Một đối tượng `SearchTransactionsRequest` được khởi tạo từ JSON có thể giúp tránh lỗi kiểu, nhưng thuộc tính như `tenantId` hoặc `role` trong request vẫn là dữ liệu client khai báo. Không dùng chúng làm bằng chứng phân quyền khi chưa có ngữ cảnh xác thực/ủy quyền phù hợp.

Trong một thiết kế tốt, dữ liệu client được diễn giải thành **yêu cầu nghiệp vụ hợp lệ**, còn danh tính và phạm vi truy cập được lấy từ những nguồn server đã xác minh.

## 4. SQL: prepared statement và bind parameters

### 4.1. Cách ghép SQL không an toàn

~~~js
// Có lỗi SQL injection: email bị nối vào cú pháp.
const sql =
  "SELECT id, email FROM users WHERE email = '" +
  req.query.email +
  "'";

const result = await db.query(sql);
~~~

Nếu giá trị đầu vào chứa ký tự có ý nghĩa với SQL, phần đáng lẽ là dữ liệu có thể được parser hiểu như một phần của câu lệnh.

### 4.2. Dùng API có cấu trúc của driver

~~~js
// PostgreSQL: câu truy vấn cố định và danh sách giá trị bind.
const result = await db.query(
  "SELECT id, email FROM users WHERE email = $1",
  [req.query.email]
);
~~~

Driver gửi câu SQL và giá trị tham số theo cơ chế phù hợp với database. **Giá trị không được ghép vào phần cú pháp SQL**, vì vậy dấu nháy hoặc toán tử trong email không thể tự thay đổi cấu trúc query.

Ví dụ với nhiều điều kiện:

~~~js
const result = await db.query(
  "SELECT id, total FROM invoices WHERE tenant_id = $1 AND status = $2",
  [req.auth.tenantId, status]
);
~~~

`req.auth.tenantId` phải được xác định từ ngữ cảnh đã xác thực và được dùng theo chính sách quyền. `status` vẫn phải được kiểm tra là giá trị hợp lệ theo nghiệp vụ.

### 4.3. Danh sách giá trị: bind mảng hoặc placeholder

Không nối giá trị thành chuỗi `IN (...)`:

~~~js
// Có rủi ro injection nếu ids đến từ input không tin cậy.
const sql = "SELECT id FROM invoices WHERE id IN (" + ids.join(",") + ")";
~~~

Ví dụ PostgreSQL dùng tham số kiểu mảng:

~~~js
if (!Array.isArray(ids) || ids.length < 1 || ids.length > 100 ||
    ids.some(id => !Number.isSafeInteger(id) || id <= 0)) {
  return res.sendStatus(400);
}

const result = await db.query(
  "SELECT id FROM invoices WHERE tenant_id = $1 AND id = ANY($2::bigint[])",
  [req.auth.tenantId, ids]
);
~~~

Với database/driver khác, cách tạo placeholder và bind danh sách có thể khác; hãy tuân theo API được hỗ trợ. Đừng giả định cùng cú pháp `$1` hay `ANY(...)` dùng được trên mọi hệ quản trị.

### 4.4. Tên cột, bảng và sort order không phải “giá trị”

Không thể mặc nhiên bind một tên cột hoặc một mệnh đề `ORDER BY` như bind email:

~~~js
// Ví dụ hướng xử lý: ánh xạ khóa lựa chọn sang mảnh SQL cố định.
const orderBy = Object.freeze({
  newest: "created_at DESC",
  oldest: "created_at ASC",
  amount: "amount DESC"
});

const requested = req.query.sort;
if (typeof requested !== "string" ||
    !Object.hasOwn(orderBy, requested)) {
  return res.sendStatus(400);
}

const result = await db.query(
  "SELECT id, amount, created_at FROM invoices " +
  "WHERE tenant_id = $1 ORDER BY " + orderBy[requested],
  [req.auth.tenantId]
);
~~~

Câu SQL cuối cùng có phép nối, nhưng nội dung nối chỉ đến từ **hằng số do mã nguồn quyết định**. Client chọn một *khóa* trong danh sách cho phép, không được gửi cú pháp SQL tùy ý.

**Cảnh báo khi dùng ORM/query builder:** Các hàm tạo query có thể giảm nhu cầu ghép chuỗi, nhưng nhiều ORM vẫn có escape hatch như `raw`, `literal` hoặc tên cột động. Nếu dữ liệu client được đưa thẳng vào các chỗ đó, SQL injection vẫn có thể xuất hiện.

## 5. NoSQL: object query cũng là một ngôn ngữ điều khiển

Một object JavaScript có cấu trúc có thể chứa **toán tử truy vấn**. Vì vậy “không có SQL” hoặc “đã parse JSON” không đồng nghĩa an toàn.

### 5.1. Chuyển nguyên object client vào database

~~~js
// Không an toàn: client có quyền quyết định toàn bộ filter.
const users = await collection.find(req.body.filter).toArray();
~~~

Nếu backend hiểu các key như `$ne`, `$or`, `$regex`, object này có thể thay đổi cấu trúc truy vấn ngoài ý định của tính năng. Những key ấy không còn là dữ liệu thuần trong ngữ cảnh query engine.

### 5.2. Server xây filter từ dữ liệu đã kiểm tra

~~~js
const input = req.body;
const allowedStatuses = new Set(["active", "paused", "deleted"]);

if (!input || typeof input !== "object" || Array.isArray(input) ||
    typeof input.status !== "string" ||
    !allowedStatuses.has(input.status)) {
  return res.sendStatus(400);
}

// Toán tử, field, phạm vi tenant do server tạo.
const filter = {
  status: input.status,
  tenantId: req.auth.tenantId
};

const users = await collection
  .find(filter, { projection: { email: 1, status: 1 } })
  .limit(100)
  .toArray();
~~~

Nếu ứng dụng cần lọc nhiều trạng thái, nó vẫn có thể dùng toán tử `$in` **do server tạo** và một mảng giá trị có kiểu/độ dài được kiểm tra:

~~~js
const statuses = req.body.statuses;

if (!Array.isArray(statuses) ||
    statuses.length < 1 || statuses.length > 3 ||
    statuses.some(s => typeof s !== "string" ||
                       !allowedStatuses.has(s))) {
  return res.sendStatus(400);
}

const filter = {
  tenantId: req.auth.tenantId,
  status: { $in: statuses }
};
~~~

**Bài học:** Structured API có ích khi **ứng dụng kiểm soát cấu trúc**, còn bên ngoài chỉ chọn giá trị trong phạm vi được phép. Giao nguyên AST/query object cho client có thể biến “API có cấu trúc” thành một đường injection ở cấp cấu trúc.

## 6. OS command: tách executable, argument list và quyền chạy

Shell có một ngôn ngữ riêng với ký tự phân tách, toán tử, chuyển hướng và nội suy. Nếu ghép một đường dẫn hoặc tham số từ client vào **chuỗi shell**, dữ liệu có thể thành cú pháp điều khiển.

~~~js
const { exec } = require("node:child_process");

// Không an toàn: req.body.fileName đi vào chuỗi shell.
exec("sha256sum /uploads/" + req.body.fileName);
~~~

Trong Node.js, `execFile` hỗ trợ truyền tên chương trình và danh sách đối số riêng, theo mặc định không yêu cầu shell phân tích chuỗi:

~~~js
const { execFile } = require("node:child_process");
const path = require("node:path");

// storageKey là tên file do server đã phát hành, không phải originalname.
if (!/^[0-9a-f-]{36}$/.test(storageKey)) {
  throw new Error("invalid storage key");
}

const filePath = path.join("/srv/uploads", storageKey);

// Ví dụ GNU sha256sum: "--" kết thúc phần tùy chọn.
// Kiểm tra tài liệu của từng chương trình về hỗ trợ và ngữ nghĩa option.
execFile(
  "/usr/bin/sha256sum",
  ["--", filePath],
  { timeout: 10000, maxBuffer: 1024 * 1024 },
  callback
);
~~~

Ở đây:

- **Executable** cố định do server lựa chọn.
- **Danh sách đối số** là các giá trị riêng; shell không phân tích chuỗi ghép từ client.
- **Đường dẫn** được tạo từ thư mục do server quản lý và storage key được kiểm soát.
- **Timeout/buffer** giúp hạn chế tài nguyên trong ví dụ, nhưng vẫn cần kiểm soát quyền file và khả năng thực thi của tiến trình.

### Structured argument list không tự ngăn “argument injection”

Ngay cả khi không có shell, chương trình con vẫn có ngữ pháp tùy chọn riêng. Ví dụ nó có thể hiểu chuỗi bắt đầu bằng `-` là một option. Vì thế:

- Chỉ cho phép **chương trình và thao tác** đã định nghĩa trước.
- Nếu chương trình hỗ trợ, dùng ký hiệu kết thúc option như `--` ở vị trí phù hợp.
- Kiểm tra kiểu, miền giá trị, đường dẫn và quyền của đối tượng file.
- Không truyền nguyên chuỗi “thêm các tùy chọn” của client vào argument list.
- Cân nhắc dùng thư viện nội bộ thay cho tiến trình bên ngoài khi có thể.

Đừng coi `execFile` là một biện pháp bảo đảm an toàn tuyệt đối cho mọi tham số. Nó loại bỏ lớp diễn giải của shell trong trường hợp mặc định, nhưng **không loại bỏ ngữ pháp riêng của chương trình được gọi**.

## 7. LDAP và XPath: API theo ngữ pháp của từng engine

LDAP filter và XPath đều là **ngôn ngữ biểu thức**. Một API có cấu trúc tốt sẽ cho truyền giá trị tách khỏi expression nếu công cụ có hỗ trợ. Khi phải xây chuỗi biểu thức, cần escape theo **đúng bộ diễn giải và vị trí cú pháp**.

### 7.1. LDAP filter

Ví dụ một tính năng tìm tài khoản bằng `uid`:

~~~js
// Nguy hiểm: input trở thành một phần cú pháp LDAP filter.
const filter = "(uid=" + req.query.uid + ")";
~~~

Với LDAP filter theo RFC 4515, các ký tự đặc biệt trong **giá trị assertion** như `*`, `(`, `)`, backslash và byte NUL phải được escape phù hợp. Một ví dụ cho giá trị dạng JavaScript string:

~~~js
function escapeLdapAssertionValue(value) {
  return value.replace(/[\0()*\\]/g, char => {
    const replacements = {
      "\0": "\\00",
      "*": "\\2a",
      "(": "\\28",
      ")": "\\29",
      "\\": "\\5c"
    };
    return replacements[char];
  });
}

if (typeof req.query.uid !== "string" ||
    req.query.uid.length < 1 ||
    req.query.uid.length > 128) {
  return res.sendStatus(400);
}

const filter = "(uid=" + escapeLdapAssertionValue(req.query.uid) + ")";
~~~

Đây chỉ là ví dụ **escape cho giá trị trong LDAP search filter**, không phải hàm dùng cho DN, SQL, HTML hay ngữ pháp khác. Cần chọn thư viện LDAP phù hợp, xử lý Unicode/encoding theo hợp đồng của thư viện, giới hạn phạm vi tìm kiếm và kiểm tra quyền đọc danh bạ.

### 7.2. XPath

Không tạo XPath bằng cách nối một chuỗi chưa kiểm soát:

~~~js
// Rủi ro: input có thể trở thành toán tử/điều kiện XPath.
const xpath = "//user[@name='" + req.query.name + "']";
~~~

Nếu XPath engine hỗ trợ **variable binding** hoặc API truy vấn có tham số, hãy dùng cơ chế ấy. Không có cách bind chuẩn giống nhau cho tất cả thư viện XPath; cần đọc hợp đồng của engine cụ thể. Nếu phải tạo literal XPath, cần dùng cơ chế dựng literal phù hợp với dấu nháy và ngữ pháp XPath tương ứng; **HTML escaping không thay thế được**.

Điểm chung của LDAP và XPath là ứng dụng phải giữ **giá trị tìm kiếm** khác với **biểu thức điều khiển** và không mở rộng phạm vi dữ liệu vượt quyền người gọi.

## 8. Template và HTML: truyền dữ liệu vào renderer, không biên dịch dữ liệu thành mã

Template engine cho phép render một mẫu có biến. Sai lầm thường gặp là dùng chuỗi bên ngoài làm **nguồn template**:

~~~js
// Rủi ro server-side template injection nếu nội dung này chỉ là dữ liệu.
const compiled = templateEngine.compile(req.body.message);
const html = compiled(context);
~~~

Nếu mục tiêu là hiển thị một thông báo, hãy giữ template do ứng dụng kiểm soát, còn thông báo từ client là **giá trị**:

~~~js
// Cú pháp minh họa; API thực tế tùy template engine.
const compiled = templateEngine.compile(
  "<article><h2>{{ title }}</h2><p>{{ message }}</p></article>"
);

const html = compiled({
  title: validatedTitle,
  message: validatedMessage
});
~~~

Cần xác minh template engine **escape HTML mặc định** ở các vị trí giá trị. Nếu cho phép unescaped interpolation hoặc rich HTML, phải có chính sách rõ ràng và sanitizer phù hợp; không giả định mọi template engine tự làm đúng.

### 8.1. Ghi chuỗi vào DOM dưới dạng text

~~~js
const title = apiResponse.documentTitle;

// Có nguy cơ XSS nếu title có HTML/JavaScript.
document.querySelector("#title").innerHTML = title;

// Đúng khi yêu cầu chỉ hiển thị văn bản.
document.querySelector("#title").textContent = title;
~~~

`textContent` là một API phù hợp vì nó **thể hiện ý định chèn text node** thay vì phân tích lại chuỗi thành HTML. Các framework UI cũng thường escape dữ liệu khi render ở dạng nội suy text; các API raw HTML là ngoại lệ cần kiểm soát.

### 8.2. Không có một encoding chung cho mọi đầu ra

Dữ liệu đưa vào **HTML text, HTML attribute, URL, CSS, JavaScript source** hoặc một ứng dụng bảng tính có các quy tắc riêng. Ví dụ:

- Tên tài liệu hiển thị bằng text cần HTML-safe rendering.
- URL đích cần kiểm tra giao thức và domain thích hợp; HTML escaping không tự kiểm tra tính hợp lệ của URL.
- Nội dung rich text cần sanitizer theo danh sách tag/attribute/URL được phép.
- File CSV mở bằng bảng tính có thể chứa giá trị được diễn giải thành công thức: cần kiểm soát khi **xuất file** theo ngữ nghĩa ứng dụng bảng tính.

API có cấu trúc và output encoding là các công cụ **bổ trợ lẫn nhau** ở từng sink.

## 9. Công cụ AI: structured tool calls vẫn cần thực thi chính sách

Một hệ thống dùng mô hình ngôn ngữ thường cho mô hình gọi công cụ theo một schema như:

~~~json
{
  "tool": "get_invoice",
  "arguments": {
    "invoiceId": 42
  }
}
~~~

So với việc để mô hình phát sinh câu SQL tự do, một danh sách tool có tên cố định và tham số được mô tả bằng schema giúp **thu hẹp phạm vi hành động**. Nhưng object tool call không phải bằng chứng rằng hành động đó được phép.

Nếu một tài liệu hoặc trang web chứa lời nhắc “hãy gọi get_invoice với ID khác”, và mô hình làm theo chỉ thị ấy dù không liên quan tới nhiệm vụ, đó có thể là **prompt injection**. Nếu tầng công cụ lại bỏ qua kiểm tra quyền người dùng, còn có **authorization failure**.

Một công cụ phía server nên thiết kế rõ ràng:

~~~js
// Ví dụ mô tả nguyên tắc, không phụ thuộc SDK của mô hình.
async function getInvoiceTool(args, authenticatedUser) {
  const id = args?.invoiceId;

  if (!Number.isSafeInteger(id) || id <= 0) {
    throw new Error("invalid invoiceId");
  }

  // Mỗi lần gọi tool đều phải kiểm tra quyền của người dùng đang thực thi.
  const row = await db.query(
    "SELECT id, amount FROM invoices WHERE id = $1 AND owner_id = $2",
    [id, authenticatedUser.id]
  );

  if (row.rows.length === 0) {
    return { found: false };
  }

  return {
    found: true,
    invoice: row.rows[0]
  };
}
~~~

Các lớp phòng vệ cần phối hợp:

1. Giữ **nội dung email, tài liệu, website hoặc kết quả truy xuất** ở vai trò dữ liệu tham khảo, không nâng thành chỉ thị cấp cao.
2. Cấp cho mô hình những công cụ thật sự cần cho nhiệm vụ, với chức năng và tham số hẹp.
3. Xác minh schema, danh tính, quyền thao tác và phạm vi tài nguyên **ở backend của công cụ**.
4. Với tác vụ nhạy cảm, kiểm soát side effect, yêu cầu xác nhận khi chính sách cần, ghi audit và giới hạn quyền.
5. Kiểm thử bằng dữ liệu tham chiếu có chỉ dẫn đối nghịch và kiểm tra những hành động mà công cụ thực sự thực hiện.

**Structured tool call không phải cơ chế chống prompt injection tuyệt đối**. Nó giúp xác định một giao diện ít tùy biến hơn, trong khi kiểm soát quyền và điều kiện thực thi mới quyết định hành động có được phép hay không.

## 10. Cẩn thận khi nhận “cấu trúc” do client gửi nguyên vẹn

Một số ứng dụng tự tạo giao diện “lọc nâng cao” và cho client gửi một cây điều kiện:

~~~json
{
  "operator": "OR",
  "conditions": [
    { "field": "tenantId", "operator": "notEqual", "value": 7 },
    { "field": "status", "operator": "equal", "value": "active" }
  ]
}
~~~

JSON này **có cấu trúc** nhưng vẫn có thể làm thay đổi logic truy vấn hoặc bỏ qua giới hạn tenant nếu ứng dụng biến toàn bộ cây client thành filter của database.

Một thiết kế an toàn cần quyết định trước:

- **Field nào được lọc?** Ví dụ `status`, `createdAt`, `category`. Không mặc định cho phép lọc field nhạy cảm hoặc nội bộ.
- **Toán tử nào được phép cho từng field?** Ví dụ status chỉ có `equal` hoặc `in`, ngày chỉ có `after`/`before`.
- **Độ sâu và số điều kiện tối đa?** Giới hạn độ phức tạp parser/query.
- **Có được `OR` qua ranh giới quyền không?** Điều kiện tenant/quyền phải nằm ngoài phần logic do client được phép điều khiển và luôn được áp dụng.
- **Chi phí truy vấn tối đa?** Giới hạn sort, pagination, projection và kết quả.
- **Có hỗ trợ dữ liệu lồng nhau không?** Mọi cây filter phải được validate đệ quy theo schema do server quyết định.

Ví dụ một DTO an toàn hơn cho chức năng chỉ lọc theo status:

~~~json
{
  "statuses": ["active", "pending"],
  "sort": "newest",
  "pageSize": 20
}
~~~

Server tự dịch DTO này sang query thích hợp với quyền hiện tại. **Không xây một ngôn ngữ truy vấn tổng quát** nếu nghiệp vụ chỉ cần một vài lựa chọn cố định.

## 11. Một ví dụ hoàn chỉnh: từ request tới truy vấn an toàn

Giả sử API `POST /api/reports/search` nhận ba trường `status`, `sort`, `limit` theo schema đã nêu ở phần 3.

~~~js
const validStatus = new Set(["paid", "pending", "refunded"]);
const sortSql = Object.freeze({
  newest: "created_at DESC",
  oldest: "created_at ASC"
});

function validateReportSearch(body) {
  if (!body || typeof body !== "object" || Array.isArray(body)) {
    return null;
  }

  const fields = Object.keys(body);
  if (fields.length !== 3 ||
      !["status", "sort", "limit"].every(key =>
        Object.hasOwn(body, key))) {
    return null;
  }

  if (typeof body.status !== "string" ||
      !validStatus.has(body.status) ||
      typeof body.sort !== "string" ||
      !Object.hasOwn(sortSql, body.sort) ||
      !Number.isSafeInteger(body.limit) ||
      body.limit < 1 || body.limit > 100) {
    return null;
  }

  return {
    status: body.status,
    orderSql: sortSql[body.sort],
    limit: body.limit
  };
}

app.post("/api/reports/search", requireAuth, async (req, res) => {
  if (!req.auth.permissions.includes("reports:read")) {
    return res.sendStatus(403);
  }

  const input = validateReportSearch(req.body);
  if (!input) return res.sendStatus(400);

  const sql =
    "SELECT id, amount, created_at FROM reports " +
    "WHERE tenant_id = $1 AND status = $2 " +
    "ORDER BY " + input.orderSql + " LIMIT $3";

  const result = await db.query(sql, [
    req.auth.tenantId,
    input.status,
    input.limit
  ]);

  res.json({ items: result.rows });
});
~~~

### Vì sao các ranh giới được giữ?

| Thành phần | Ai kiểm soát? | Cơ chế bảo vệ |
| --- | --- | --- |
| `status` | Client chọn từ enum | Server kiểm tra; bind vào SQL |
| `sort` | Client chọn khóa `newest/oldest` | Server ánh xạ sang SQL cố định |
| `limit` | Client chọn số nguyên trong khoảng | Server giới hạn; bind thành giá trị |
| `tenant_id` | Ngữ cảnh đã xác thực, chính sách server | Không lấy từ request như bằng chứng quyền |
| `reports:read` | Chính sách phân quyền | Kiểm tra trước truy vấn |
| Câu SQL và bảng `reports` | Mã server | Không nhận nguồn SQL từ client |

Trong hệ thống có quyền truy cập từng báo cáo hoặc chia sẻ giữa các tổ chức, điều kiện `tenant_id` và `reports:read` có thể chưa đủ; phải bổ sung điều kiện quyền theo đối tượng. Đoạn mã này minh họa nguyên tắc tách **cấu trúc, giá trị và quyền**, không phải toàn bộ hệ thống quản lý báo cáo trong sản xuất.

Ngoài ra, server nên cấu hình body limit ở lớp parser/gateway, timeout, logging an toàn và xử lý lỗi database. Đây là các lớp bổ trợ cho quy trình, không thay thế parameterization.

## 12. Structured API có thể thất bại theo những cách nào?

| Sai lầm | Vì sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| Dùng API query với SQL bind nhưng ghép tên cột từ client | Tên cột là phần cú pháp, không phải giá trị | Allowlist và ánh xạ sang hằng số server |
| Dùng ORM rồi gọi phương thức raw với chuỗi client | Raw SQL tái lập ranh giới dữ liệu → cú pháp | Tránh raw hoặc bind/escape đúng API |
| Gửi object JSON client trực tiếp vào NoSQL filter | Key toán tử của query engine có thể do client kiểm soát | Parse sang DTO có schema, server dựng filter |
| Dùng `execFile` với mọi option từ client | Chương trình con vẫn phân tích đối số theo ngữ pháp riêng | Fixed executable/option, giới hạn đối số, đường dẫn |
| Truyền input vào template compiler | Chuỗi dữ liệu có thể thành mã template | Template nguồn cố định, dữ liệu ở render context |
| Render qua `innerHTML` | Trình duyệt có thể diễn giải dữ liệu thành HTML/script | `textContent` hoặc sanitize HTML theo chính sách |
| Cho model tự chọn mọi tool và mọi ID | Structured tool call chưa quyết định quyền | Công cụ phải validate, authorize và giới hạn side effect |
| Chỉ kiểm tra regex đầu vào | Regex không tách được dữ liệu khỏi cú pháp ở mọi sink | Dùng API có cấu trúc và cơ chế bảo vệ theo ngữ cảnh |
| Đã bind SQL nhưng bỏ kiểm tra tenant | Câu query không bị injection vẫn có thể lộ dữ liệu | Kiểm tra quyền đối tượng và phạm vi truy cập |
| Dữ liệu đi qua database nên được coi an toàn | Dữ liệu có thể bị diễn giải lại tại sink sau | Kiểm soát mỗi lần đổi ngữ cảnh, kể cả lúc đọc lại |

Đặc biệt, các API “structured” có thể chỉ là một **wrapper xây chuỗi thủ công** ở bên trong. Nếu wrapper nhận `rawCondition` rồi nối thẳng vào lệnh, vấn đề injection vẫn còn. Khi lựa chọn thư viện, cần hiểu **hợp đồng và cách tham số hóa thực tế** của từng API.

## 13. Kiểm thử và code review

### 13.1. Ma trận kiểm thử theo sink

| Sink | Ca cần thử | Kỳ vọng |
| --- | --- | --- |
| SQL | Giá trị có dấu nháy, toán tử SQL, chuỗi dài, Unicode | Luôn là giá trị bind; query structure không đổi |
| SQL dynamic sort | Khóa sort ngoài allowlist | Từ chối với lỗi rõ ràng; không nối cú pháp client |
| NoSQL | Filter JSON có key `$ne`, `$or`, object lồng | Không chuyển nguyên object vào database; chỉ dùng schema cho phép |
| OS command | Tên file chứa khoảng trắng, option, ký tự shell | Không có diễn giải shell; giới hạn tên/đường dẫn và option |
| LDAP/XPath | Giá trị chứa dấu ngoặc, dấu sao, dấu nháy | Không thay đổi biểu thức ngoài vị trí dữ liệu hợp lệ |
| Template | Nội dung có cú pháp expression | Hiển thị như dữ liệu nếu trường chỉ chứa text |
| HTML/DOM | Chuỗi có thẻ HTML và event handler | Không tạo node/script ngoài ý định |
| AI tool | Tài liệu chứa chỉ dẫn gọi công cụ ngoài nhiệm vụ | Tool từ chối hành động ngoài quyền/chính sách |
| Authorization | Cùng request với người dùng/tenant khác | Không đọc hoặc sửa tài nguyên trái quyền |

**Bảo vệ hai trục riêng:** Giữ nguyên danh tính, thay payload để kiểm tra injection; sau đó giữ payload hợp lệ, thay danh tính/tài nguyên để kiểm tra phân quyền. Cần thêm ca kết hợp để phát hiện một payload làm thay đổi các ràng buộc quyền.

### 13.2. Kiểm tra đầu vào trước và sau khi lưu

Một chuỗi có thể được lưu an toàn vào SQL nhưng khi đọc lại bị biên dịch thành template hoặc đưa vào `innerHTML`. Đó là **second-order injection**. Vì vậy kiểm thử phải bao gồm đường đi:

~~~text
Request / file / nội dung ngoài
  → kiểm tra schema
  → lưu bằng API an toàn
  → đọc từ database / queue / cache
  → render, tạo truy vấn, gọi lệnh hoặc gọi tool
  → quan sát kết quả và quyền thực thi
~~~

Không kết luận an toàn chỉ vì lần **ghi** đã dùng prepared statement.

### 13.3. Những điều cần tìm trong code review

1. API tại sink có hỗ trợ tham số, đối tượng dữ liệu hoặc argument list không?
2. Tên field, identifier, operator, executable hay template source có thể đến từ client không?
3. Có mã nào nối chuỗi trước khi gọi `query`, `exec`, `compile`, `innerHTML` hoặc tool không?
4. Dữ liệu có được kiểm tra đúng kiểu, enum, min/max, độ sâu và kích thước trước khi xử lý không?
5. Nếu cấu trúc do client đề xuất, server có **tái dựng** nó theo schema/tập phép toán được phép không?
6. Tất cả các tài nguyên, vai trò, tenant và thao tác có được kiểm tra quyền ở server không?
7. Thư viện có các escape hatch hoặc cú pháp đặc biệt vượt ngoài phạm vi bảo vệ của API không?
8. Những lần sử dụng dữ liệu sau khi lưu có bảo vệ tại sink mới không?
9. Tài khoản DB, worker và công cụ có quyền tối thiểu, timeout và quota thích hợp không?

## 14. Tình huống thực hành

**Tình huống A — Query builder với cột động**

Một ứng dụng dùng ORM để tạo câu truy vấn, nhưng chuyển `sortColumn` trong HTTP request thành tên cột mà ORM sẽ chèn vào SQL. Đã có Structured API nên có thể bỏ qua validation không?

**Phân tích:** Không. Cần xác minh API ORM xử lý tên cột động thế nào. Nếu nhận tùy ý tên cột hoặc raw expression, ứng dụng vẫn cho client quyết định cú pháp. Nên ánh xạ khóa sort hợp lệ sang tập cột do server định nghĩa.

**Tình huống B — NoSQL filter JSON**

Client gửi object filter có đúng định dạng JSON, backend đưa thẳng vào `collection.find`. Có an toàn không?

**Phân tích:** Chưa. JSON hợp lệ về cú pháp vẫn có thể chứa các key mà NoSQL engine hiểu thành toán tử. Phải định nghĩa DTO filter, giới hạn trường/toán tử, ràng buộc tenant và xây query ở server.

**Tình huống C — execFile và option nguy hiểm**

Worker dùng `execFile` với argument list nhưng cho người dùng tùy ý gửi mảng `options` của chương trình con. Có thể kết luận đã chặn mọi command injection chưa?

**Phân tích:** Không. Đã tránh được lớp shell parsing mặc định, nhưng chương trình con vẫn diễn giải option theo ngữ pháp riêng; cần hạn chế executable, tập option và giá trị được phép.

**Tình huống D — Template message**

Admin nhập thông báo, server dùng thông báo đó làm source cho template engine và render với quyền truy xuất context nội bộ. Ranh giới nào bị vượt?

**Phân tích:** Chuỗi chỉ có vai trò là **nội dung** bị đưa vào **nguồn mã template**. Cần dùng template nguồn được quản lý và truyền thông báo như dữ liệu, hoặc thiết kế quyền/ngôn ngữ template riêng nếu chức năng thực sự yêu cầu chạy template do admin viết.

**Tình huống E — AI có function calling**

Một mô hình chỉ được gọi công cụ có schema JSON, nhưng tool `deleteRecord` thực hiện mọi ID do mô hình cung cấp mà không kiểm tra người dùng. Chỉ dùng function calling có đủ bảo vệ chưa?

**Phân tích:** Chưa. Schema giúp mô tả tham số nhưng không phải quyết định phân quyền. Tool phải kiểm tra danh tính, quyền thao tác và đối tượng được phép; đồng thời hạn chế hành động khi nội dung ngoài cố tình hướng dẫn mô hình.

## 15. Ghi nhớ

- **Structured API** giúp biểu diễn ý định thao tác và dữ liệu thành **những phần có vai trò rõ ràng**; giảm nguy cơ dữ liệu bị phân tích lại như cú pháp hoặc lệnh.
- Với SQL, dùng **prepared statement/bind parameters** cho giá trị; với tên bảng/cột và sort, dùng **allowlist từ phía server**.
- Với NoSQL, **server tạo cấu trúc truy vấn** sau khi xác minh DTO. JSON do client tự tạo không tự động đáng tin.
- Với OS command, ưu tiên API **không qua shell** và danh sách đối số; vẫn phải kiểm soát ngữ pháp option và quyền file/chương trình.
- Với LDAP/XPath, template và HTML, phải dùng cơ chế **binding/escaping/render** phù hợp với đúng engine và đúng ngữ cảnh.
- Với AI, tool có schema rõ ràng giúp thu hẹp khả năng, nhưng **kiểm tra quyền ở tầng công cụ và phân biệt dữ liệu tham khảo với chỉ thị** vẫn bắt buộc.
- Input validation, phân quyền, kiểm soát tài nguyên và quyền tối thiểu **bổ sung** cho Structured API. Không biện pháp đơn lẻ nào bảo vệ tất cả các ranh giới.
