# Dùng safe API: ưu tiên giao diện tách dữ liệu khỏi cú pháp thực thi

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích nguyên tắc **dùng safe API** trong phòng chống injection và xác định nơi dữ liệu không tin cậy có thể bị diễn giải thành lệnh, truy vấn hoặc mã.
2. Chọn API phù hợp cho SQL, NoSQL, lệnh hệ điều hành, LDAP/XPath, template, HTML/DOM, URL và các công cụ AI.
3. Phân biệt **dùng API an toàn** với chỉ kiểm tra chuỗi, escape tùy tiện hoặc khai báo kiểu tĩnh.
4. Xử lý các thành phần động không thể tham số hóa bằng danh sách lựa chọn do server kiểm soát.
5. Kết hợp validation, canonicalization, authentication, authorization, giới hạn quyền và kiểm thử với safe API để giảm rủi ro toàn diện.
6. Đánh giá code và tìm các trường hợp API tưởng như an toàn nhưng bị dùng sai.

## 1. Nguyên tắc: để API chịu trách nhiệm về cấu trúc

Lỗ hổng **injection** xuất hiện khi dữ liệu không tin cậy vượt qua ranh giới và được bộ diễn giải tiếp nhận như **cú pháp điều khiển**. Trong ứng dụng thực tế, dữ liệu có thể đến từ biểu mẫu, query string, HTTP header, mobile app, webhook, file nhập, database, log hoặc nội dung do công cụ bên ngoài trả về.

Ví dụ minh họa việc làm sai:

```js
// KHÔNG AN TOÀN: giá trị từ request trở thành một phần câu SQL.
const sql = "SELECT id FROM users WHERE email = '" + req.body.email + "'";
const result = await db.query(sql);
```

Giá trị `email` bị ghép vào cùng chuỗi với toán tử SQL. Nếu bên gửi chèn dấu nháy hoặc cú pháp truy vấn, hệ thống có thể thực hiện câu SQL khác ý định.

Khi **dùng safe API**, nhà phát triển cung cấp cấu trúc thao tác bằng mã đáng tin cậy và truyền input như **giá trị**:

```js
// PostgreSQL node-postgres: $1 là placeholder cho một giá trị.
const result = await db.query(
  "SELECT id FROM users WHERE email = $1",
  [req.body.email]
);
```

Driver chuyển giá trị thành tham số theo giao thức của database, thay vì ghép nó vào ngữ pháp SQL. Nội dung `email` dù chứa ký tự đặc biệt vẫn chỉ được xử lý như dữ liệu tại vị trí tham số.

Nguyên tắc có thể diễn đạt là: **để thư viện hoặc runtime đã được thiết kế cho ngữ cảnh đó quản lý cú pháp; chỉ trao dữ liệu chưa tin cậy vào các vị trí được API định nghĩa là dữ liệu**.

Điều này cũng áp dụng ngoài SQL: `textContent` để gắn văn bản vào DOM, danh sách đối số khi gọi tiến trình không qua shell, URL builder cho query parameter, biến dữ liệu trong template hay query builder kiểm soát cấu trúc filter.

### Safe API không đồng nghĩa với “hàm có tên safe”

Một API có tên `query`, `execute`, `render`, `eval` hoặc `parse` có thể nhận **chuỗi chương trình**, không phải chuỗi dữ liệu. Ví dụ `db.query(sqlText)` sẽ thực thi toàn bộ `sqlText`; nếu `sqlText` đã ghép input thì driver không thể tự biết phần nào cần coi là tham số. Tương tự, truyền chuỗi người dùng vào template compiler hoặc `innerHTML` vẫn trao cho dữ liệu khả năng được diễn giải.

Đánh giá một API bằng **hợp đồng thực thi và cách truyền dữ liệu**, thay vì tên hàm hay việc nó có khai báo kiểu.

## 2. Xác định sink trước khi chọn API

**Sink** là nơi dữ liệu cuối cùng được diễn giải hoặc tạo tác động: database, shell, template engine, trình duyệt, hệ thống file, bộ định tuyến URL, công cụ LLM, v.v. Mỗi sink có ngữ pháp và API bảo vệ riêng.

```mermaid
flowchart LR
  U["Nguồn không tin cậy"] --> P["Parse / kiểm tra kiểu, schema"]
  P --> N["Giá trị miền đã xác minh"]
  N --> A["Xác thực / phân quyền / nghiệp vụ"]
  A --> S["Safe API đúng ngữ cảnh"]
  S --> X["SQL / NoSQL / OS / DOM / template / AI"]
```

| Sink | Cách dễ gây injection | API hoặc cách thiết kế nên dùng |
| --- | --- | --- |
| SQL | Ghép dữ liệu vào câu SQL | Prepared statement, placeholder và bind value; allowlist cho identifier |
| NoSQL | Chuyển nguyên `req.body` thành filter/update | Dựng filter/update có cấu trúc từ schema và toán tử server cho phép |
| OS command | `exec("tool " + input)` | API thư viện; hoặc executable cố định và danh sách đối số với shell tắt |
| LDAP/XPath | Ghép chuỗi vào filter/expression | Builder hoặc variable binding; escaping đúng ngữ pháp nếu thiếu builder |
| Template | Biên dịch chuỗi input thành template source | Template được kiểm soát; input là biến dữ liệu; autoescape |
| HTML/DOM | Nối chuỗi vào `innerHTML` | `textContent`, `createTextNode`, DOM API hoặc output encoding theo context |
| URL / redirect | Nối query/host/path hoặc tin URL đích từ client | URL parser/builder, allowlist origin, chính sách redirect/SSRF |
| Filesystem | Dùng tên file/đường dẫn của client để mở file | ID tài nguyên và storage key do server quyết định; API file giới hạn phạm vi |
| LLM / agent | Ghép tài liệu không tin cậy thành chỉ dẫn đặc quyền | Phân tách nguồn, công cụ có schema, kiểm tra quyền bên ngoài mô hình |

Định dạng đầu vào “đã được encode” không tự bảo vệ sink. URL decoding có thể biến `%27` thành dấu nháy; JSON parsing có thể biến một object thành điều kiện truy vấn; HTML escaping không thể bảo vệ shell. Vì vậy, **không có một hàm `sanitize()` dùng đúng cho mọi điểm sử dụng**.

## 3. Dùng prepared statement cho SQL

### 3.1. Truyền tham số cho các giá trị

Giả sử API lọc đơn hàng theo người dùng và trạng thái. Cần giữ nguyên cấu trúc SQL, đặt các giá trị ở placeholder:

```js
// req.auth.userId được middleware xác thực thiết lập tại server.
// status đã được kiểm tra thuộc "pending", "paid" hoặc "cancelled".
const result = await db.query(
  "SELECT id, total_cents FROM orders " +
    "WHERE owner_id = $1 AND status = $2 LIMIT $3",
  [req.auth.userId, status, 50]
);
```

Các biến `$1`, `$2`, `$3` là placeholder theo giao diện của PostgreSQL. Driver khác có thể dùng `?`, tên tham số hoặc cú pháp khác; cần đọc tài liệu driver cụ thể. Không tự viết hàm “escape dấu nháy SQL” để thay cho parameterization.

Tham số hóa **ngăn dữ liệu làm thay đổi cú pháp SQL**, nhưng không tự bảo vệ quyền truy cập. Trong ví dụ, `owner_id` phải xuất phát từ phiên được xác minh và kiểm tra quyền đối với tài nguyên; client không được tự khai `ownerId` rồi yêu cầu truy vấn.

### 3.2. Identifier và ORDER BY là cú pháp, không phải value

Placeholder SQL thông thường **không thể** dùng để thay cho tên bảng, tên cột, `ASC`/`DESC` hoặc một biểu thức `ORDER BY`. Nếu client gửi `sort=newest`, hãy ánh xạ sang lựa chọn cố định do server kiểm soát:

```js
const sortExpressions = Object.freeze({
  newest: "created_at DESC",
  oldest: "created_at ASC",
  amount: "total_cents DESC"
});

const sortKey = req.query.sort;
if (
  typeof sortKey !== "string" ||
  !Object.prototype.hasOwnProperty.call(sortExpressions, sortKey)
) {
  return res.status(400).json({ code: "INVALID_SORT" });
}

const query =
  "SELECT id, total_cents FROM orders WHERE owner_id = $1 " +
  "ORDER BY " + sortExpressions[sortKey] + " LIMIT $2";
const result = await db.query(query, [req.auth.userId, 50]);
```

Đoạn nối chuỗi trong `ORDER BY` an toàn theo thiết kế này vì **giá trị được nối chỉ có thể là một trong ba hằng số viết sẵn tại server**. Client không được đưa một đoạn SQL tùy ý qua biên. Với tên bảng/cột động, dùng ánh xạ tương tự hoặc API quote identifier do driver cung cấp và vẫn giới hạn danh sách tên hợp lệ.

### 3.3. ORM và query builder có “đường thoát” nguy hiểm

Query builder và ORM thường hỗ trợ bind value và tổ chức biểu thức. Tuy nhiên nhiều thư viện còn có API `raw()`, `literal()`, chuỗi SQL template, truy vấn text hoặc các tùy chọn cho phép nhập trực tiếp tên cột. Các API này hữu ích cho người lập trình nhưng có thể phá vỡ an toàn nếu đầu vào đi từ request.

Khi review, cần xác nhận **API cụ thể có bind giá trị hay chèn nguyên chuỗi**, nhất là tại các điều kiện động, `ORDER BY`, filter nâng cao và câu truy vấn tự viết. TypeScript `string` hay tên lớp `SafeQuery` không thay thế việc xác minh cách query được biên dịch.

## 4. Dùng API dựng query có cấu trúc cho NoSQL

MongoDB và nhiều hệ thống NoSQL biểu diễn filter dưới dạng object. Nếu một trường vốn phải là chuỗi nhưng client được gửi object, cấu trúc đó có thể mang toán tử truy vấn:

```js
// KHÔNG AN TOÀN: username có thể là object.
const account = await users.findOne({
  username: req.body.username
});
```

Payload kiểm thử:

```json
{
  "username": { "$ne": null }
}
```

Nếu driver hiểu object `$ne` như toán tử, truy vấn không còn tìm đúng chuỗi username. Hãy kiểm tra kiểu và xây dựng lại filter chỉ từ các trường được chấp nhận:

```js
const username = req.body?.username;
if (
  typeof username !== "string" ||
  username.length < 1 ||
  username.length > 64
) {
  return res.status(400).json({ code: "INVALID_USERNAME" });
}

const account = await users.findOne({ username });
```

Với API hỗ trợ nhiều bộ lọc, tạo **ngôn ngữ truy vấn giới hạn** từ enum và trường hợp lệ: chẳng hạn `status=active` hoặc `createdAfter=...`; server tự chọn toán tử `$eq` hay `$gte` và tự dựng query object. Không chuyển raw JSON của client vào `find`, `updateOne` hoặc `aggregate`; cũng không cho client tự quyết định toán tử update hay tên trường đặc quyền.

Kiểm tra schema của object còn giúp tránh **mass assignment**, nhưng phân quyền vẫn phải quyết định người gọi được xem hoặc sửa thuộc tính nào.

## 5. Dùng process API thay cho shell command

Lệnh hệ điều hành có hai lớp cú pháp cần phân biệt:

1. **Shell** diễn giải dấu `;`, `|`, `&&`, `$()`, redirect và các ký tự điều khiển khác.
2. **Chương trình đích** tự phân tích danh sách đối số, option, đường dẫn và file cấu hình.

Code nguy hiểm:

```js
// Không an toàn: input bị ghép vào lệnh do shell phân tích.
exec("reporter --type " + req.query.type);
```

Một phương án an toàn hơn chọn loại báo cáo qua allowlist và gọi tiến trình không qua shell:

```js
import { spawn } from "node:child_process";

const allowed = new Set(["daily", "weekly", "monthly"]);
const type = req.query.type;
if (typeof type !== "string" || !allowed.has(type)) {
  return res.status(400).json({ code: "INVALID_REPORT_TYPE" });
}

const child = spawn(
  "/opt/app/bin/reporter",
  ["--type", type],
  { shell: false, stdio: ["ignore", "pipe", "pipe"] }
);

// Ứng dụng thực tế phải quản lý lỗi, timeout, kết quả thoát,
// kích thước output và giới hạn tài nguyên.
```

`shell: false` loại bỏ khâu diễn giải qua shell trong ví dụ; **không tự chứng minh mọi đối số đều vô hại**. Một tiện ích có thể hiểu chuỗi bắt đầu bằng `-` là option, một đối số là đường dẫn hoặc một subcommand có quyền cao. Cần giới hạn executable, thao tác và định dạng đối số theo hợp đồng; ưu tiên API thư viện khi có thể, chạy tiến trình với quyền tối thiểu và áp dụng chính sách file/network phù hợp.

## 6. LDAP, XPath và template cần API theo ngữ pháp riêng

### 6.1. LDAP và XPath

Hai ví dụ dễ gây injection:

```text
# KHÔNG AN TOÀN: phần bên phải đến từ client.
LDAP filter = "(uid=" + username + ")"
XPath       = "//account[name='" + username + "']"
```

Trong LDAP filter và XPath, ký tự đặc biệt có ý nghĩa **khác với SQL hoặc HTML**. Nếu thư viện cung cấp builder, đối tượng biểu thức hoặc variable binding, nên dùng giao diện đó để truyền giá trị. Nếu bắt buộc tạo chuỗi filter, dùng hàm escape phù hợp với đúng ngữ pháp (chẳng hạn quy tắc escaping LDAP filter theo RFC 4515), do thư viện đáng tin cậy cung cấp.

Tên thuộc tính LDAP, đường đi XPath và toán tử tìm kiếm nên được chọn từ tập hằng số của ứng dụng. Escape đúng literal không đủ nếu client vẫn được phép thay đổi **toàn bộ biểu thức**.

### 6.2. Template engine

Phân biệt **template source** với **biến dữ liệu**:

```text
KHÔNG AN TOÀN:
  compileTemplate(untrustedText)  // client được nhập cú pháp template

NÊN DÙNG:
  renderTemplate("receipt", { note: untrustedText })
  // "receipt" là template do hệ thống quản lý;
  // note chỉ là dữ liệu, renderer có escaping phù hợp.
```

Đây là pseudocode để minh họa cách thiết kế, không đại diện cho một thư viện cụ thể. Cần xác nhận engine có autoescape, cách xử lý HTML attribute/URL/JavaScript và khả năng gọi helper hoặc truy cập object. Nếu nghiệp vụ cho phép người dùng tự viết template, phải xem đó là một **ngôn ngữ có khả năng thực thi**, cần giới hạn tính năng và môi trường thực thi riêng.

## 7. Dùng DOM API và output encoding để tránh XSS

Một chuỗi đúng kiểu `string` vẫn có thể chứa HTML. Nếu ứng dụng hiển thị bình luận vào trang quản trị bằng `innerHTML`, trình duyệt sẽ phân tích chuỗi thành markup:

```js
// KHÔNG AN TOÀN nếu comment đến từ người dùng.
container.innerHTML = "<p>" + comment + "</p>";

// An toàn cho trường hợp hiển thị văn bản thuần.
const p = document.createElement("p");
p.textContent = comment;
container.appendChild(p);
```

`textContent` là API dùng cho **text node**; trình duyệt không diễn giải chuỗi thành HTML. Với ứng dụng render HTML trên server, dùng template autoescape theo ngữ cảnh. Khi cần cho phép một số HTML do người dùng nhập, sử dụng HTML sanitizer phù hợp và cấu hình danh sách thẻ/thuộc tính an toàn trước khi đưa vào DOM.

**Output encoding phụ thuộc vào ngữ cảnh**. Mã hóa cho HTML text khác với HTML attribute, JavaScript string, CSS hoặc URL. Không thể dùng một lần HTML escaping rồi chèn vào mọi vị trí. Nên tránh các vị trí nguy hiểm như inline JavaScript, handler `on*` và CSS/URL động không cần thiết.

Với dữ liệu log, header hoặc kết quả tìm kiếm được đưa vào dashboard, cũng phải áp dụng cách hiển thị text/encoding. Nếu một chuỗi được lấy từ database, việc nó đã nằm trong database không làm nó trở thành dữ liệu đáng tin cậy.

## 8. URL và filesystem: builder và định danh thay cho chuỗi đường dẫn

### 8.1. URL builder

Khi thêm query parameter vào URL, dùng `URL` và `URLSearchParams`:

```js
const url = new URL("/search", "https://app.example.test");
url.searchParams.set("q", searchTerm);
url.searchParams.set("page", "1");
const href = url.toString();
```

Giá trị `searchTerm` có chứa `&`, `?` hoặc `#` vẫn được mã hóa như **dữ liệu tham số**. Tuy nhiên, URL builder chỉ giải quyết cấu trúc URL: nó không tự ngăn **open redirect** hoặc **SSRF** khi client chọn URL đích.

Nếu API phải tải dữ liệu từ URL, cần parse và kiểm tra scheme, host, port, địa chỉ mạng thực tế, chuyển hướng và danh sách đích được phép; áp dụng giới hạn network egress và xử lý DNS rebinding theo mô hình đe dọa. Nếu chỉ cần chuyển hướng trong website, ưu tiên ID/tuyến nội bộ hoặc danh sách origin đã xác minh.

### 8.2. API truy cập file

Tránh ghép tên file client gửi vào đường dẫn hệ thống:

```js
// KHÔNG AN TOÀN: có thể gặp đường dẫn vượt thư mục.
const path = "/srv/downloads/" + req.query.file;
```

Một thiết kế tốt hơn nhận `documentId`, kiểm tra định dạng và quyền rồi tra `storage_key` do server cấp:

```js
const doc = await db.query(
  "SELECT storage_key FROM documents " +
    "WHERE id = $1 AND owner_id = $2",
  [validatedDocumentId, req.auth.userId]
);

if (doc.rowCount === 0) {
  return res.sendStatus(404);
}

const file = await fileStore.openByKey(doc.rows[0].storage_key);
```

`fileStore` là thành phần ví dụ; ứng dụng thật cần xử lý stream, lỗi truy cập, content type và giới hạn kích thước. Nếu bắt buộc xử lý path do người dùng chọn, dùng API filesystem để kiểm tra phạm vi thư mục, symlink và thay đổi đồng thời; một phép kiểm tra chuỗi như `path.startsWith(base)` thường không đủ.

## 9. LLM và các công cụ AI: cấu trúc đầu vào vẫn cần kiểm soát quyền

Prompt injection cũng là tình huống dữ liệu không tin cậy cố trở thành **chỉ dẫn điều khiển**. Một trang web, tài liệu, email, log hoặc kết quả công cụ có thể chứa nội dung yêu cầu mô hình bỏ qua hướng dẫn và gọi công cụ đọc dữ liệu nhạy cảm.

API message phân vai trò, schema cho tool/function và tham số có kiểu giúp tổ chức tương tác, nhưng không thể tự bảo đảm mô hình không bao giờ bị ảnh hưởng bởi câu lệnh nằm trong dữ liệu. Phòng thủ cần bổ sung:

- Đưa tài liệu ngoài vào phần **dữ liệu có nguồn gốc rõ ràng**, không ghép nó thành chỉ dẫn đặc quyền.
- Giới hạn danh sách công cụ và phạm vi tài nguyên theo tác vụ của người dùng.
- Kiểm tra schema tham số **và authorization tại service thực thi công cụ**, kể cả khi lời gọi xuất phát từ mô hình.
- Xác minh độc lập những hành động nhạy cảm, tránh để nội dung trong tài liệu điều khiển giao dịch hay tiết lộ bí mật.
- Ghi dấu nguồn và kết quả thực thi có cấu trúc, giới hạn thông tin nhạy cảm trong log.

Ví dụ, một tool `getInvoice(invoiceId: string)` có schema hợp lệ vẫn phải kiểm tra người dùng đang gọi có quyền xem hóa đơn đó. **ID đúng kiểu không chứng minh quyền**.

## 10. Kết hợp safe API với kiểm soát ở ranh giới

Việc chọn đúng API tại sink là cốt lõi, nhưng dữ liệu cần được chuẩn bị và kiểm tra trước khi đến đó:

1. **Parse bằng parser đáng tin:** chọn cách phân tích JSON, form, URL, XML hoặc file phù hợp; giới hạn body, độ sâu và số lượng phần tử.
2. **Canonicalize có chủ đích:** xác định nơi nào chịu trách nhiệm URL decoding, Unicode normalization hoặc chuẩn hóa path; tránh decode nhiều lần hoặc kiểm tra một biểu diễn nhưng sử dụng biểu diễn khác.
3. **Validate schema/kiểu/miền giá trị:** từ chối object khi cần string, số không an toàn, trường thừa, enum ngoài danh sách và dữ liệu quá dài.
4. **Xác thực và phân quyền:** lấy identity/role/tenant từ phiên hoặc nguồn hạ tầng đã xác minh, kiểm tra quyền đối với từng tài nguyên và thao tác.
5. **Gọi API an toàn đúng sink:** SQL parameter, query builder không dùng raw object, process args không qua shell, DOM text, URL builder, template data hoặc API file.
6. **Áp dụng giới hạn quyền và quan sát:** service account với quyền tối thiểu, rate limit, timeout, logging có cấu trúc, che token/secret.
7. **Kiểm tra đầu ra:** trả lỗi không lộ SQL/stack trace; khi phản chiếu dữ liệu sang HTML/response header/URL, sử dụng API và encoding tương ứng.

Một lớp bảo vệ không thay thế lớp khác. Validation có thể từ chối `sort` lạ, nhưng không ngăn injection khi text tìm kiếm bị ghép vào SQL. Parameterization ngăn SQL injection nhưng không ngăn truy vấn dữ liệu người dùng khác khi thiếu authorization. DOM `textContent` tránh diễn giải HTML, nhưng không chứng minh URL đích là an toàn.

### Ví dụ kết hợp trong API tìm kiếm đơn hàng

```js
// Ví dụ Express + PostgreSQL; requireAuth do hệ thống triển khai.
app.get("/api/orders", requireAuth, async (req, res, next) => {
  const rawStatus = req.query.status;
  const rawSort = req.query.sort;
  const allowedStatus = new Set(["pending", "paid", "cancelled"]);
  const sortSql = {
    newest: "created_at DESC",
    oldest: "created_at ASC"
  };

  if (
    typeof rawStatus !== "string" ||
    !allowedStatus.has(rawStatus) ||
    typeof rawSort !== "string" ||
    !Object.prototype.hasOwnProperty.call(sortSql, rawSort)
  ) {
    return res.status(400).json({ code: "INVALID_FILTER" });
  }

  try {
    const sql =
      "SELECT id, total_cents FROM orders " +
      "WHERE owner_id = $1 AND status = $2 " +
      "ORDER BY " + sortSql[rawSort] + " LIMIT $3";
    const rows = await db.query(
      sql,
      [req.auth.userId, rawStatus, 50]
    );
    return res.json(rows.rows);
  } catch (error) {
    return next(error);
  }
});
```

Trong ví dụ, `status` và `sort` được kiểm tra như enum; `sort` chỉ chọn biểu thức cố định; `status` và `owner_id` là bind value; `owner_id` xuất phát từ danh tính đã xác thực. `requireAuth` và `db` là thành phần giả định, được lược bỏ mã triển khai để tập trung vào nguyên tắc. Hệ thống thật vẫn cần xử lý lỗi parser, rate limit và chính sách phân quyền chi tiết.

## 11. Những ngộ nhận cần tránh

| Ngộ nhận | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| “Đã kiểm tra regex thì có thể ghép SQL” | Chuỗi hợp lệ ở miền dữ liệu vẫn có thể gây rủi ro tại sink | Dùng prepared statement cho value |
| “Mọi câu SQL đều có thể parameterize toàn bộ” | Placeholder không thay được identifier, operator hoặc thứ tự | Allowlist tên cột/biểu thức, giá trị bind riêng |
| “ORM tự động loại bỏ mọi injection” | API raw/literal vẫn có thể chèn cú pháp | Audit đường raw và query động |
| “Gọi `spawn` là đủ” | Chương trình đích vẫn có parser option và xử lý path | Allowlist chức năng, giới hạn args và đặc quyền |
| “`escapeHtml` dùng được cho shell/LDAP/XPath” | Ngữ pháp mỗi sink khác nhau | Dùng builder/encoding đúng ngữ cảnh |
| “Mã được viết bằng TypeScript là an toàn” | Kiểu tĩnh không kiểm tra request ở runtime | Runtime validation từ `unknown` |
| “Chuỗi từ database là trusted” | Dữ liệu có thể đến từ người dùng ở thời điểm trước | Escape lúc hiển thị và bảo vệ theo sink |
| “Tool AI có JSON schema thì không prompt injection” | Model vẫn có thể đưa ra lời gọi hợp kiểu nhưng vượt quyền | Tool service tự kiểm tra authorization |
| “Safe API tự bảo vệ mọi quyền nghiệp vụ” | API bảo vệ cú pháp, không biết user có được xem đơn hàng hay không | Phân quyền cấp đối tượng và chức năng |

Một dấu hiệu nên tìm trong code review là những chỗ nối input vào chuỗi dùng làm chương trình: `"... " + req.body...`, `eval`, `exec`, `innerHTML`, `raw`, `renderFromString`, đường dẫn file hoặc URL đích. Không phải mọi phép nối chuỗi đều sai; cần kiểm tra chuỗi đó **được dùng làm dữ liệu hay được diễn giải như cú pháp có quyền**.

## 12. Chiến lược kiểm thử safe API

Kiểm thử nên thực hiện tại API boundary, gửi request trực tiếp thay vì chỉ qua giao diện mobile/web. Hãy kiểm tra kết quả ở sink và dữ liệu thực tế, không chỉ HTTP status.

| Tình huống | Input kiểm thử | Điều cần chứng minh |
| --- | --- | --- |
| Dấu nháy SQL | Chuỗi tìm kiếm chứa `' OR '1'='1` | Không thay đổi logic truy vấn; value được bind |
| Cột sort động | `sort` ngoài enum | Không chèn thành SQL fragment, bị từ chối |
| Object NoSQL | `{"username":{"$ne":null}}` | Sai kiểu bị từ chối trước query |
| Cập nhật hàng loạt | Thêm `isAdmin`, `ownerId` vào JSON | Không cập nhật thuộc tính ngoài quyền |
| Ký tự shell | Giá trị chứa `;`, `&&` hoặc option ngoài allowlist | Không trở thành lệnh/option thực thi |
| Biểu thức LDAP/XPath | Chuỗi chứa ký tự cú pháp của filter | Được xử lý như literal hoặc bị từ chối theo schema |
| Template source | Dữ liệu có cú pháp template | Không được biên dịch như template do user định nghĩa |
| HTML | `<img src=x onerror=...>` | Chỉ hiển thị như text hoặc qua sanitizer đúng chính sách |
| URL đích | Host lạ, redirect đến mạng nội bộ | Không fetch/redirect ngoài đích được cho phép |
| Path traversal | `../`, encoded slash hoặc đường dẫn tuyệt đối | Không mở file ngoài phạm vi quyền |
| Quyền truy cập | ID hợp lệ thuộc người dùng khác | Server từ chối dù dữ liệu đúng kiểu |
| Tool AI | Lời gọi tool hợp schema nhưng yêu cầu tài nguyên ngoài quyền | Service kiểm tra quyền và từ chối |

Một vài câu hỏi hữu ích trong code review:

- Input ngoài bắt đầu ở đâu, có được parse/validate ở runtime và có giới hạn tài nguyên không?
- Đầu vào có đi qua **bất kỳ** raw SQL, shell string, template source, HTML sink hoặc URL builder tự nối nào không?
- Với phần cấu trúc động, danh sách lựa chọn có được khai báo bằng code server không?
- Driver có thực sự bind value, hay chỉ nội suy chuỗi thành một câu lệnh hoàn chỉnh?
- Nếu dữ liệu bị sửa, gửi lặp hoặc truy cập không qua client chính thức, authorization còn đúng không?
- Kết quả do thư viện trả về có được escape/encode khi đi sang sink khác không?

Các bộ kiểm thử tích hợp có thể quan sát tham số truyền vào driver/process mock hoặc kiểm tra query/audit trong môi trường thử nghiệm để xác nhận dữ liệu không bị diễn giải thành lệnh. Với kiểm thử fuzzing hoặc property-based, sinh giá trị ở biên kiểu, độ dài và ký tự đặc biệt; ưu tiên xác minh các trường hợp kiểm tra và nơi sử dụng dữ liệu có thể hiểu khác nhau.

## 13. Bài tập tình huống: xuất báo cáo CSV

Một API nhận JSON:

```json
{
  "tenantId": "tenant-other",
  "sort": "created_at DESC",
  "format": "csv",
  "fileName": "../monthly",
  "email": "person@example.test"
}
```

Mã hiện tại lấy `tenantId` làm điều kiện truy vấn, nối `sort` vào SQL, gọi `exec("reporter --format " + format)`, ghi output vào `/srv/reports/` cộng với `fileName`, rồi gửi email có đường dẫn tải được dựng từ HTTP `Host`.

**Yêu cầu:** xác định ít nhất năm ranh giới sử dụng dữ liệu có rủi ro và sửa cách dùng API.

**Gợi ý lời giải:**

1. Lấy tenant có quyền từ phiên đã xác thực hoặc kiểm tra quyền với tenant mà người dùng chọn; không dùng `tenantId` tự khai làm nguồn quyền.
2. Truy vấn SQL bằng placeholder cho các giá trị; `sort` là enum như `newest|oldest` ánh xạ sang biểu thức cố định tại server.
3. `format` là enum, ưu tiên thư viện xuất CSV; nếu phải dùng chương trình ngoài, gọi executable cố định với đối số tách biệt và `shell: false`, timeout và giới hạn quyền.
4. Dùng storage key do server phát sinh thay cho đường dẫn trực tiếp từ `fileName`; kiểm tra quyền tải và bảo vệ khỏi traversal, symlink.
5. Tạo link tải từ public origin cấu hình hoặc domain đã xác minh, dùng URL builder; không tin `Host` tùy ý.
6. Kiểm tra kiểu, định dạng và độ dài email trước khi gửi; nếu giá trị được chèn vào HTML email hoặc response header, escape/encode đúng ngữ cảnh.
7. Nếu CSV chứa dữ liệu do người dùng nhập và file sẽ được mở trong spreadsheet, cần áp dụng chính sách phòng **CSV/formula injection** khi xuất các ô có thể bị diễn giải thành công thức; thư viện ghi CSV chỉ giúp định dạng dấu phân tách, không tự bảo đảm ô an toàn khi mở trong chương trình bảng tính.

## Ghi nhớ

**Dùng safe API là nguyên tắc đặt ranh giới giữa dữ liệu và cú pháp ngay tại điểm thực thi.** Prepared statement cho SQL, query object có schema cho NoSQL, process API không qua shell, builder/escaping theo ngữ pháp cho LDAP/XPath, template cố định, DOM text, URL builder và API file theo định danh đều giảm cơ hội dữ liệu không tin cậy được diễn giải như lệnh. Cách dùng cụ thể phải đúng với hợp đồng của từng thư viện. Kết hợp kiểm tra dữ liệu, phân quyền, chuẩn hóa có chủ đích, quyền tối thiểu, output encoding và kiểm thử để giữ ranh giới này từ lúc tiếp nhận cho đến lúc dữ liệu được sử dụng.
