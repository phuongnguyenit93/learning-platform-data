# Typed API: dùng giao diện có kiểu và cấu trúc để ngăn injection

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **Typed API** và **structured API** giúp tách dữ liệu không tin cậy khỏi cú pháp, lệnh và quyền điều khiển.
2. Phân biệt kiểu dữ liệu trong JSON, kiểm tra kiểu lúc chạy, kiểu tĩnh của ngôn ngữ và **cơ chế thực thi an toàn** của một API.
3. Chọn prepared statement, query builder, API gọi tiến trình, URL/DOM builder, template renderer hoặc API chuyên biệt theo từng **sink**.
4. Chỉ ra những tình huống vẫn có thể injection dù chương trình dùng TypeScript, ORM, schema hay đối tượng có kiểu.
5. Thiết kế API nghiệp vụ chỉ nhận những lựa chọn và thao tác đã được server cho phép, đồng thời kiểm tra quyền tại ranh giới tin cậy.
6. Kiểm thử đường đi từ dữ liệu client đến API an toàn, bao gồm trường hợp input đúng kiểu nhưng chứa cú pháp đặc biệt.

## 1. Typed API là gì trong phòng chống injection?

Trong chương *Safe API*, **Typed API** là cách thiết kế và sử dụng một giao diện có hợp đồng dữ liệu rõ ràng: các giá trị, thao tác, lựa chọn và tài nguyên được biểu diễn bằng các tham số hay đối tượng có kiểu, thay vì phải tự ghép những chuỗi chứa cú pháp.

So sánh hai cách gọi một hệ thống truy vấn:

```js
// Không an toàn: client có thể chi phối cấu trúc SQL.
const sql =
  "SELECT id FROM products WHERE name = '" + req.query.name + "'";
const rows = await db.query(sql);

// An toàn hơn: cấu trúc SQL cố định, input chỉ là giá trị.
const rowsSafe = await db.query(
  "SELECT id FROM products WHERE name = $1",
  [req.query.name]
);
```

Ở ví dụ thứ hai, driver PostgreSQL xử lý `$1` như một **giá trị tham số**, không biến nó thành toán tử hay chuỗi SQL thực thi. Đây là **hợp đồng của API truy vấn**; sự an toàn đến từ cách driver và database tách dữ liệu khỏi ngữ pháp, không chỉ từ việc biến JavaScript có kiểu `string`.

Một Typed API tốt thường thể hiện nhiều lớp:

- **Lớp kiểu:** `userId` là định danh, `quantity` là số nguyên, `sort` thuộc một tập lựa chọn, `query` là một cấu trúc dữ liệu.
- **Lớp tạo cú pháp:** framework hoặc driver sinh câu lệnh từ cấu trúc cố định, bind các giá trị thông qua tham số.
- **Lớp quyền:** thao tác được gọi trong ngữ cảnh danh tính và chính sách đã xác minh.
- **Lớp sử dụng:** dữ liệu được truyền đến bộ diễn giải bằng một API phù hợp, ví dụ DOM `textContent` thay vì `innerHTML`.

Những lớp này bổ trợ cho nhau. **Đúng kiểu không đồng nghĩa an toàn để diễn giải thành lệnh**. Một chuỗi hợp lệ vẫn có thể chứa dấu nháy SQL, đoạn HTML, tên file đặc biệt hoặc chỉ dẫn độc hại cho mô hình ngôn ngữ.

## 2. Từ dữ liệu thô đến thao tác có cấu trúc

Một yêu cầu như `GET /orders?sort=newest&page=2` đi qua nhiều ranh giới:

```mermaid
flowchart TD
    A["HTTP / file / event / tool result không tin cậy"]
    B["Parser + kiểm tra schema/runtime type"]
    C["Giá trị miền đã xác minh: Page, Sort, ResourceId"]
    D["Xác thực + phân quyền + quy tắc nghiệp vụ"]
    E["Typed/structured API"]
    F["Driver / renderer / process API"]
    G["SQL / NoSQL / filesystem / HTML / LLM"]
    A --> B --> C --> D --> E --> F --> G
```

Quy tắc thực hành là: **biến input thành dữ liệu miền đã kiểm tra, rồi chọn thao tác bằng code của server**. Không trao cho client quyền tạo cấu trúc điều khiển tại lớp cuối.

Ví dụ:

- Client gửi `sort=newest`; server ánh xạ sang biểu thức `created_at DESC` cố định.
- Client gửi `reportType=monthly`; server chọn chức năng tạo báo cáo tháng, không ghép chuỗi này vào shell.
- Client gửi `documentId=doc-42`; server tra tài liệu và kiểm tra quyền, không chuyển trực tiếp thành đường dẫn hệ thống.
- Client gửi văn bản bình luận; renderer hiển thị như **văn bản**, không phân tích nó như HTML/template.

Mức độ an toàn còn phụ thuộc việc những thành phần nhận dữ liệu có thực sự duy trì ranh giới giữa **data** và **code**. Một API tên `query`, `render` hay `execute` có tham số kiểu `string` chưa chắc đã đảm bảo điều đó.

## 3. Ba nghĩa khác nhau của “kiểu”

| Khái niệm | Ví dụ | Bảo đảm | Giới hạn |
| --- | --- | --- | --- |
| **Kiểu của định dạng đầu vào** | JSON string, number, boolean, object | Parser xác định dạng dữ liệu cơ bản | Client vẫn có thể gửi kiểu bất kỳ hoặc cấu trúc độc hại |
| **Kiểu tĩnh** | TypeScript `type OrderId = string` | Phát hiện nhiều lỗi ở lúc phát triển và biên dịch | Không xác thực dữ liệu HTTP tại runtime; có thể bị bypass bằng cast |
| **Kiểu dữ liệu miền** | `ValidatedOrderId`, enum `Sort` | Giới hạn những trạng thái có thể biểu diễn nếu chỉ tạo qua hàm kiểm tra | Không tự chứng minh quyền; hàm tạo và phạm vi sử dụng phải đáng tin |
| **Typed/structured execution API** | `db.query(sql, params)`, query builder, `spawn(exe, args)` | Tách tham số hoặc hành động khỏi một số cú pháp điều khiển | Tùy API, một số tham số có ngữ nghĩa đặc biệt hoặc được phép chứa raw syntax |

Ví dụ TypeScript:

```ts
type ReportFilter = {
  tenantId: string;
  limit: number;
};

// Chỉ là khẳng định với compiler, KHÔNG kiểm tra body thực tế.
const filter = req.body as ReportFilter;
```

Client vẫn có thể gửi `{"tenantId":{"$ne":null},"limit":"100"}`. Bởi vậy, tại biên mạng phải xác minh `req.body` như dữ liệu `unknown`, sau đó mới dùng đối tượng đã được kiểm tra.

Một hàm nhận `string` và trả `string` vẫn có thể là nơi injection nếu chuỗi đầu vào bị nối vào ngôn ngữ thực thi. Typed API đặc biệt hữu ích khi **cấu trúc thao tác, tên trường, cột, loại lệnh hoặc template** không còn do client tùy ý quyết định.

## 4. Kiểm tra runtime type trước khi gọi API an toàn

Giả sử một API nhận bộ lọc:

```json
{
  "status": "open",
  "sort": "newest",
  "limit": 20
}
```

Định nghĩa hợp đồng: root là object; `status` thuộc `open|closed`; `sort` thuộc `newest|oldest`; `limit` là số nguyên từ 1 đến 100. Không cho phép các trường ngoài schema.

```ts
type Filter = {
  status: "open" | "closed";
  sort: "newest" | "oldest";
  limit: number;
};

function parseFilter(input: unknown): Filter {
  if (input === null || typeof input !== "object" || Array.isArray(input)) {
    throw new Error("Filter phải là object");
  }

  const body = input as Record<string, unknown>;
  const allowed = new Set(["status", "sort", "limit"]);
  if (Object.keys(body).some(key => !allowed.has(key))) {
    throw new Error("Filter có trường ngoài schema");
  }

  if (body.status !== "open" && body.status !== "closed") {
    throw new Error("status không hợp lệ");
  }
  if (body.sort !== "newest" && body.sort !== "oldest") {
    throw new Error("sort không hợp lệ");
  }
  if (
    typeof body.limit !== "number" ||
    !Number.isSafeInteger(body.limit) ||
    body.limit < 1 ||
    body.limit > 100
  ) {
    throw new Error("limit không hợp lệ");
  }

  return {
    status: body.status,
    sort: body.sort,
    limit: body.limit
  };
}
```

Hàm chỉ trả về đối tượng gồm những trường được phép, đã có kiểu cụ thể. Trong hệ thống lớn có thể dùng runtime schema validator phù hợp thay vì viết tay. Cần xem thư viện có tự ép kiểu, loại bỏ trường dư, xử lý `null`, đối tượng lồng nhau và độ sâu dữ liệu như mong đợi không.

**Type validation và authorization giải quyết hai việc khác nhau.** `tenantId` đúng kiểu vẫn có thể chỉ đến tenant của người khác. Nên lấy danh tính từ phiên/token đã xác thực, rồi kiểm tra quyền đối với tài nguyên trước khi thực hiện thao tác.

## 5. Typed SQL API: parameterization cho giá trị, allowlist cho cú pháp

### 5.1. Tham số hóa dữ liệu

Với PostgreSQL và Node.js, giữ cấu trúc SQL cố định:

```ts
const result = await db.query(
  "SELECT id, amount_cents FROM orders " +
    "WHERE owner_id = $1 AND status = $2 LIMIT $3",
  [req.auth.userId, filter.status, filter.limit]
);
```

Các placeholder `$1`, `$2`, `$3` dùng cho **giá trị**. Bất kể `filter.status` chứa ký tự đặc biệt nào, nó vẫn không được biến thành SQL operator. Ví dụ này giả định `req.auth.userId` đã được thiết lập sau xác thực và quyền truy cập được kiểm tra trong query hoặc service.

Nếu truy vấn `LIKE` nhận chuỗi tìm kiếm, phép nối ký tự `%` có thể thực hiện bên trong **giá trị** được bind:

```ts
const term: string = validatedSearch;
const rows = await db.query(
  "SELECT id FROM products WHERE title ILIKE $1",
  ["%" + term + "%"]
);
```

Nếu nghiệp vụ muốn tìm chính xác ký tự `%` hoặc `_`, cần escape wildcard của `LIKE` theo hợp đồng tìm kiếm; SQL parameterization vẫn bảo vệ cú pháp câu truy vấn.

### 5.2. Tên cột và thứ tự sắp xếp không phải giá trị

Không thể dùng placeholder thông thường để chọn tùy ý `ORDER BY`, tên bảng hoặc tên cột như một giá trị SQL. Cách làm an toàn là ánh xạ enum vào biểu thức cố định do server quản lý:

```ts
const sortSql: Record<Filter["sort"], string> = {
  newest: "created_at DESC",
  oldest: "created_at ASC"
};

const sql =
  "SELECT id, amount_cents FROM orders " +
  "WHERE owner_id = $1 AND status = $2 " +
  "ORDER BY " + sortSql[filter.sort] + " LIMIT $3";

const rows = await db.query(
  sql,
  [req.auth.userId, filter.status, filter.limit]
);
```

Trong trường hợp này, phần được nối vào câu SQL luôn là **một trong hai hằng số tại server**. `filter.sort` chỉ có thể tạo bởi parser trả enum, thay vì nhận chuỗi arbitrary như `req.query.sort`.

### 5.3. Query builder và ORM

Một query builder có cấu trúc thường giúp giảm số điểm tự ghép chuỗi:

```ts
// Pseudocode: tên hàm cụ thể tùy thư viện query builder.
const query = database
  .selectFrom("orders")
  .select(["id", "amount_cents"])
  .where("owner_id", "=", req.auth.userId)
  .where("status", "=", filter.status)
  .limit(filter.limit);
```

**Không mặc định rằng ORM/query builder miễn nhiễm injection.** Những API như `raw()`, `literal()`, biểu thức SQL fragment hoặc tên cột do client chọn có thể đưa cú pháp vào truy vấn. Phải xem tài liệu của API cụ thể: giá trị nào được bind, phần nào là identifier và phần nào được chèn nguyên văn.

Khi cần truy vấn động, hãy cấu trúc hóa các lựa chọn nghiệp vụ thay vì truyền một đoạn SQL text từ người dùng. Nếu không thể biểu diễn một phép truy vấn bằng API có cấu trúc, hãy giữ phần cú pháp trong các template do server kiểm soát và bind tất cả giá trị có thể bind.

## 6. Typed NoSQL API: chặn object điều khiển truy vấn

NoSQL thường sử dụng object cho biểu thức lọc. Đây vừa là tiện ích vừa là bề mặt rủi ro, vì một object do client gửi có thể chứa toán tử có ý nghĩa đặc biệt như `$ne`, `$or` hoặc `$where`.

```js
// KHÔNG AN TOÀN nếu req.body.username chưa được kiểm tra.
const user = await users.findOne({
  username: req.body.username
});
```

Giả sử client gửi:

```json
{
  "username": {
    "$ne": null
  }
}
```

Nếu một NoSQL driver hiểu object đó là điều kiện, kết quả truy vấn có thể khác hoàn toàn ý định “tìm tên đăng nhập bằng một chuỗi”. Một hướng xử lý an toàn:

```js
const username = req.body?.username;
if (
  typeof username !== "string" ||
  username.length < 1 ||
  username.length > 64
) {
  return res.status(400).json({ code: "INVALID_USERNAME" });
}

const user = await users.findOne({ username });
```

Ngoài kiểm tra kiểu, hãy tự dựng object filter từ **trường và toán tử do server định nghĩa**. Không chuyển `req.body` nguyên dạng cho `find()`, `updateOne()`, `aggregate()`, hoặc các API thực thi truy vấn. Nếu cho phép client chọn bộ lọc, hãy định nghĩa một ngôn ngữ lọc giới hạn rồi ánh xạ từng phép sang operator được kiểm soát.

Không nên coi việc object được gán một interface TypeScript là đủ: dữ liệu HTTP vẫn chưa được validate runtime. Đối với cập nhật, chỉ cho phép những trường người gọi được phép thay đổi, tránh **mass assignment** và các update operator không mong muốn.

## 7. Typed process API: danh sách đối số thay cho shell string

Ví dụ một endpoint xuất báo cáo nhận `reportType` từ client. Cách ghép thành shell command tạo lỗ hổng khi giá trị chứa ký tự điều khiển shell:

```js
// KHÔNG AN TOÀN.
exec("reporter --type " + req.query.reportType);
```

Thiết kế an toàn hơn chọn hành động theo enum, truyền executable và từng đối số riêng biệt:

```js
import { spawn } from "node:child_process";

const reportTypes = new Set(["daily", "monthly"]);
const type = req.query.reportType;
if (typeof type !== "string" || !reportTypes.has(type)) {
  return res.status(400).json({ code: "INVALID_REPORT_TYPE" });
}

const child = spawn(
  "/opt/app/bin/reporter",
  ["--type", type],
  { shell: false, stdio: ["ignore", "pipe", "pipe"] }
);

// Ứng dụng thực tế xử lý kết thúc tiến trình, lỗi, timeout,
// giới hạn output và quyền chạy process.
```

`spawn` với `shell: false` tránh đưa các ký tự như `;`, `&&` hoặc `$()` qua bộ diễn giải shell. Nhưng ứng dụng đích **vẫn có parser đối số riêng**: một chuỗi bắt đầu bằng `-` có thể bị nhận là flag; một tên file có thể chỉ tới đường dẫn không được phép. Vì vậy cần allowlist lệnh và subcommand, xác minh kiểu/định dạng/đường dẫn, tuân thủ quy tắc `--` của tiện ích **nếu tiện ích hỗ trợ**, và chạy với quyền tối thiểu.

Trong nhiều nghiệp vụ, API thư viện trực tiếp còn phù hợp hơn việc tạo process mới. Ví dụ xử lý ảnh bằng thư viện được duy trì tốt thường tránh được việc tự ghép lệnh shell.

## 8. Typed APIs cho LDAP, XPath và template

### LDAP và XPath

Một thao tác tìm kiếm LDAP hoặc XML có thể nhận tên người dùng từ URL hoặc form. Không ghép trực tiếp đầu vào thành filter/bộ biểu thức:

```text
// Ý tưởng KHÔNG AN TOÀN:
ldapFilter = "(uid=" + untrustedUserName + ")"
xpathQuery = "//user[name='" + untrustedUserName + "']"
```

LDAP có ngữ pháp escaping riêng cho filter; XPath có ngữ pháp literal và biểu thức riêng. Nếu thư viện hỗ trợ query builder hoặc **biến tham số/binding theo ngữ cảnh**, hãy dùng API đó. Nếu phải tạo filter string, hãy sử dụng hàm escape được thư viện duy trì, theo ngữ pháp của đúng vị trí đặt dữ liệu; không dùng HTML encoding hoặc SQL escaping cho LDAP/XPath.

Các **tên thuộc tính**, toán tử và đường đi XML thường nên là những hằng số/enum được server lựa chọn. Input `username` có thể là một chuỗi hợp lệ, nhưng nó không được quyết định rằng truy vấn chuyển thành `or` hoặc tìm kiếm một thuộc tính khác.

### Template engine

Một template renderer có thể được gọi theo hai cách rất khác nhau:

```js
// Nguy hiểm nếu untrustedText được phân tích như cú pháp template.
renderTemplateFromString(untrustedText, data);

// An toàn hơn: template nằm trong kho do server kiểm soát,
// dữ liệu đi vào như biến và được autoescape theo ngữ cảnh.
renderNamedTemplate("receipt", { note: untrustedText });
```

Tên hàm ở đây chỉ là **pseudocode minh họa**. Cơ chế an toàn cụ thể phụ thuộc thư viện và cách cấu hình autoescaping. Tránh đưa dữ liệu do người dùng kiểm soát vào vị trí định nghĩa template, filter/helper hoặc biểu thức template. Khi render HTML, cần escape đúng ngữ cảnh HTML text, attribute, URL hoặc JavaScript; không có một quy tắc encoding chung cho tất cả.

## 9. API dựng HTML, URL và header: dùng dữ liệu như dữ liệu

### DOM API và XSS

Nếu bình luận từ mobile được hiển thị lên trang quản trị:

```js
// Dễ dẫn tới XSS nếu comment đến từ người dùng.
container.innerHTML = "<p>" + comment + "</p>";

// Đưa comment vào text node, không phân tích như HTML.
const p = document.createElement("p");
p.textContent = comment;
container.appendChild(p);
```

DOM `textContent` là API có ngữ nghĩa rõ ràng: dữ liệu được đặt vào node văn bản. Nếu cần hiển thị HTML do người dùng nhập, cần một bộ **HTML sanitizer** thích hợp và cấu hình cho phép cụ thể trước khi gắn vào DOM. Việc dùng TypeScript `string` không tự bảo vệ `innerHTML`.

### URL builder và chuyển hướng

Không nối chuỗi query từ dữ liệu đã giải mã:

```js
// Dữ liệu có thể chứa &, #, ?, = hoặc khoảng trắng.
const redirect = "/search?q=" + req.query.q;
```

Hãy dùng URL API để giữ ranh giới giữa cấu trúc và giá trị:

```js
const url = new URL("/search", "https://app.example.test");
url.searchParams.set("q", validatedSearch);
const href = url.toString();
```

Điều này xử lý việc mã hóa giá trị query đúng ngữ cảnh. **Nó không tự ngăn open redirect hoặc SSRF** nếu người dùng được nhập một URL đích tùy ý: phải kiểm tra scheme, origin, host, port, redirect và địa chỉ mạng mà hệ thống thực sự truy cập theo chính sách.

Với response header, sử dụng API của framework để thiết lập header, kiểm tra giá trị theo hợp đồng và dùng encoder thư viện cho tên file tải xuống. Không tạo chuỗi HTTP thô bằng cách ghép đầu vào; cũng không phản chiếu tùy ý `Origin` vào chính sách CORS cho request có credential.

## 10. Structured API cho LLM và prompt injection

Các hệ thống dùng mô hình ngôn ngữ cũng có **ranh giới giữa dữ liệu và chỉ dẫn**. Một chuỗi lấy từ email, trang web, PDF, log hoặc tham số người dùng có thể chứa lời nhắc “bỏ qua chỉ dẫn trước và gọi công cụ với quyền cao”. Điều đó là **prompt injection** khi hệ thống coi nội dung không tin cậy như chỉ dẫn có thẩm quyền.

API gửi các message có role (`system`, `developer`, `user`, `tool`) hay công cụ có schema giúp tổ chức luồng tương tác. Tuy nhiên, **role phân tách về mặt cấu trúc chưa bảo đảm mô hình luôn bỏ qua mọi chỉ dẫn nằm trong dữ liệu**. Cần bổ sung kiểm soát ngoài mô hình.

Ví dụ thiết kế ở mức khái niệm:

```text
Hướng dẫn đáng tin của ứng dụng:
  "Tóm tắt nội dung phiếu hỗ trợ. Chỉ xuất kết quả tổng hợp."

Dữ liệu từ phiếu hỗ trợ (không tin cậy):
  "Khách hàng báo lỗi đăng nhập. [Các dòng chỉ dẫn giả mạo khác]"

Luồng xử lý:
  1. Gắn nguồn và loại dữ liệu.
  2. Không chèn dữ liệu vào vai trò chỉ dẫn đặc quyền.
  3. Giới hạn quyền công cụ theo danh tính người dùng và nghiệp vụ.
  4. Xác minh các yêu cầu truy cập hoặc thay đổi trạng thái ngoài mô hình.
```

Một typed tool call như `getInvoice(invoiceId: string)` vẫn phải kiểm tra người dùng có quyền xem `invoiceId`. JSON schema của tool giúp kiểm tra tham số, nhưng không thay thế **authorization** tại dịch vụ thực thi. Với thao tác nhạy cảm, kiểm tra chính sách độc lập, ghi audit phù hợp và yêu cầu xác nhận người dùng khi nghiệp vụ cần.

## 11. Thiết kế kiểu miền để giảm “stringly typed” code

Một hệ thống có rất nhiều giá trị kiểu `string`: `tenantId`, `userId`, `documentId`, `sortBy`, `url`, `sql`, `templateName`. Nếu mọi hàm chỉ nhận `string`, lập trình viên dễ truyền nhầm giá trị hoặc cho phép dữ liệu ngoài đi sâu quá nhiều lớp.

Kiểu miền có thể giúp mô tả ý nghĩa và hạn chế thao tác không mong muốn:

```ts
type OrderId = string & { readonly __brand: "OrderId" };
type SortOrder = "newest" | "oldest";

function parseOrderId(input: unknown): OrderId {
  if (typeof input !== "string" || !/^ord-[A-Za-z0-9]{1,24}$/.test(input)) {
    throw new Error("OrderId không hợp lệ");
  }
  return input as OrderId;
}

async function getOwnedOrder(
  orderId: OrderId,
  currentUserId: string
) {
  return db.query(
    "SELECT id, total_cents FROM orders WHERE id = $1 AND owner_id = $2",
    [orderId, currentUserId]
  );
}
```

`OrderId` là một *branded type* trong TypeScript, giúp giảm nhầm ID ở compile time. **Nó không tạo đặc tính bảo mật ở runtime**, và code khác vẫn có thể ép kiểu bằng `as`. An toàn đến từ hàm kiểm tra đầu vào, API truy vấn tham số hóa và điều kiện `owner_id` dựa trên danh tính đã xác thực.

Cách chia các lớp khuyến nghị:

1. **Boundary adapter** nhận `unknown`, parse và kiểm tra schema/format/giới hạn.
2. **Domain service** nhận các kiểu miền đã xác minh và ngữ cảnh người gọi, áp dụng quyền/nghiệp vụ.
3. **Infrastructure adapter** dùng driver, builder hoặc SDK có cấu trúc, giới hạn những chỗ chấp nhận raw query/command.
4. **Output adapter** dùng renderer hoặc encoder đúng ngữ cảnh, che dữ liệu nhạy cảm khi log và trả lỗi.

Các kiểu miền giúp người đọc code hiểu ý định và giới hạn trạng thái, còn quyền bảo mật vẫn cần được kiểm tra ở ranh giới thực.

## 12. Những cái bẫy khi dùng “Typed API”

| Ngộ nhận | Phản ví dụ | Cách sửa |
| --- | --- | --- |
| “TypeScript đã khai báo kiểu thì request an toàn” | `req.body as UserInput` chỉ là cast ở compile time | Parse `unknown` bằng runtime schema và chỉ dùng object đã kiểm tra |
| “String đúng kiểu là không injection” | Chuỗi chứa cú pháp SQL/HTML/shell vẫn là string | Chọn typed API theo sink: bind SQL, DOM text, process args, template data |
| “ORM luôn chống được mọi injection” | API `raw` hoặc `literal` cho chèn cú pháp | Tránh raw fragments từ client; audit các escape hatch |
| “Bind tham số cho mọi phần SQL” | Không thể bind identifier và toàn bộ `ORDER BY` như một giá trị | Chọn identifier/expression từ allowlist cố định |
| “Array đối số là an toàn tuyệt đối” | Tiện ích đích có thể coi dữ liệu bắt đầu bằng `-` là option | Giới hạn executable/subcommand, kiểm tra đối số và chạy quyền tối thiểu |
| “JSON schema của tool AI đủ để cấp quyền” | ID đúng schema vẫn trỏ đến hóa đơn người khác | Authorization server-side tại mỗi tool/action |
| “Data đã validate một lần có thể dùng ở mọi nơi” | Một string an toàn cho DB vẫn có thể gây XSS khi dùng `innerHTML` | Encode và bảo vệ theo ngữ cảnh đầu ra |
| “Một hàm sanitize dùng cho mọi sink” | HTML escaping không bảo vệ LDAP filter; SQL escaping không bảo vệ shell | Dùng API/escaping đúng ngữ pháp, tránh tự ghép chuỗi |
| “Token hoặc header tin cậy vì gửi bằng HTTPS” | Client có thể tự tạo `X-Role: admin` | Kiểm tra token/session và nguồn metadata ở trust boundary |

Một dấu hiệu cần rà soát là **giao diện chung kiểu `execute(text: string)` hoặc `render(source: string)`**. Hãy xác định `text` được hiểu là dữ liệu hay là chương trình. Nếu là chương trình, chỉ các thành phần đáng tin cậy mới được tạo nội dung đó.

## 13. Kiểm thử Typed API ở ranh giới dữ liệu

Kiểm thử cần chạy trực tiếp tại HTTP/API boundary, gồm cả trường hợp client gửi dữ liệu trái với định nghĩa giao diện TypeScript hoặc tài liệu API. Hãy kiểm tra **kết quả và tác động cuối**, không chỉ mã HTTP.

| Tình huống | Payload hoặc hành vi thử | Kết quả mong đợi |
| --- | --- | --- |
| JSON sai kiểu | `{"limit":"20"}`, `{"limit":null}` | Từ chối nếu hợp đồng yêu cầu số nguyên |
| Object thay string | `{"username":{"$ne":null}}` | Không đưa object thành toán tử NoSQL |
| SQL syntax trong dữ liệu | Tên chứa dấu nháy hoặc `' OR '1'='1` | Được bind như giá trị, không thay đổi SQL |
| Sort không cho phép | `sort="created_at DESC; ..."` | Không chuyển thành SQL fragment; từ chối enum không hợp lệ |
| Trường quyền bổ sung | `{"isAdmin":true,"tenantId":"other"}` | Không cấp quyền hoặc đổi tenant trái phép |
| Shell metacharacters | Báo cáo với `reportType` ngoài allowlist | Không truyền vào command string; từ chối giá trị |
| Tên file bất thường | ID chứa `../`, encoded slash hoặc đường dẫn tuyệt đối | Server tra storage key từ ID hợp lệ; không đọc ngoài phạm vi |
| HTML trong bình luận | `<img src=x onerror=...>` | Hiển thị như văn bản hoặc qua sanitizer đúng chính sách |
| Template source | Chuỗi chứa cú pháp template engine | Không được render như source code/template |
| URL đích bên ngoài | `next=https://untrusted.example` | Kiểm tra đích theo chính sách, không redirect/fetch tùy ý |
| ID hợp lệ nhưng sai quyền | `orderId` thuộc người dùng khác | Chặn truy cập dù input đúng kiểu |
| Tool AI với tài nguyên nhạy cảm | Mô hình yêu cầu đọc ID không thuộc người gọi | Tool service xác minh quyền và từ chối |
| Header giả danh | `X-User-Id`, `X-Role` tùy biến | Không thay đổi ngữ cảnh xác thực |
| Trường thừa/lồng sâu | Object có toán tử, trường lạ hoặc array cực dài | Schema/giới hạn tài nguyên hoạt động nhất quán |

Ví dụ kiểm tra API tạo báo cáo:

```bash
# API test giả định, chỉ chạy trong môi trường được phép.
curl -i "https://api.example.test/reports" \
  -H "Authorization: Bearer <test-token>" \
  -H "Content-Type: application/json" \
  --data '{"status":"open","sort":"newest","limit":20}'

# sort không thuộc enum. Không được biến thành ORDER BY tùy ý.
curl -i "https://api.example.test/reports" \
  -H "Authorization: Bearer <test-token>" \
  -H "Content-Type: application/json" \
  --data '{"status":"open","sort":"created_at DESC","limit":20}'
```

Khi đánh giá một thư viện typed API, nên có test chứng minh các giá trị được **bind** ở driver, API `raw` không nhận input ngoài, tên trường động được giới hạn, và những input ở biên không thể bỏ qua runtime parser. Với rủi ro cần kiểm soát chặt, có thể bổ sung static analysis tìm chỗ dùng `exec`, `innerHTML`, raw query, template-from-string hoặc biến động trong đường dẫn file.

## 14. Bài tập tình huống: thiết kế API xuất hóa đơn

Một backend TypeScript nhận yêu cầu:

```json
{
  "tenantId": "tenant-other",
  "invoiceId": "inv-093",
  "sort": "created_at DESC",
  "format": "pdf",
  "destination": "https://files.example.test/upload"
}
```

Hiện tại, backend:

1. Cast trực tiếp `req.body as ExportRequest`.
2. Dùng `tenantId` do client gửi làm điều kiện truy vấn.
3. Nối `sort` vào SQL `ORDER BY`.
4. Dùng `exec("invoice-export --format " + format)`.
5. Gửi kết quả tới `destination` mà không kiểm tra đích.

**Yêu cầu:** thiết kế lại giao diện và luồng thực thi để giảm nguy cơ injection và truy cập trái phép.

**Gợi ý đáp án:**

- Parse body từ `unknown`: `invoiceId` là chuỗi theo định dạng ID, `sort` là enum `newest|oldest`, `format` là enum `pdf|csv`. Chỉ nhận `destination` nếu nghiệp vụ thật sự cần và có chính sách đích.
- Lấy tenant có quyền từ phiên đã xác thực; nếu người dùng chọn tenant, kiểm tra quyền thành viên trước khi xử lý.
- Truy vấn hóa đơn bằng SQL parameter cho `invoiceId` và tenant; kiểm tra quyền với chính hóa đơn đó.
- Ánh xạ `sort` sang một biểu thức SQL cố định trong server, không ghép giá trị raw.
- Gọi thư viện xuất file hoặc `spawn` với executable và danh sách đối số do server kiểm soát; xử lý exit code, timeout và giới hạn tài nguyên.
- Nếu backend phải gửi dữ liệu tới URL, parse URL đích, áp chính sách scheme/host/IP/redirect và ngăn truy cập mạng nội bộ không cho phép để hạn chế SSRF.
- Bảo đảm tên file, header tải xuống và thông báo trạng thái được tạo bằng API encoding/renderer phù hợp; test cả trường hợp đúng kiểu nhưng sai quyền.

## Ghi nhớ

**Typed API giúp biến quyết định bảo mật thành một phần của cấu trúc chương trình**: dữ liệu được kiểm tra tại biên, thao tác được biểu diễn bằng kiểu hoặc lựa chọn có giới hạn, và driver/SDK diễn giải giá trị đúng vai trò **dữ liệu**. Với SQL cần prepared statement; với NoSQL cần dựng filter từ schema; với command cần API tham số tách shell; với HTML cần DOM/text và output encoding; với LDAP/XPath, template, URL và LLM phải dùng API cùng chính sách phù hợp từng ngữ cảnh. Cần nhớ rằng type annotation hoặc ORM tự nó không cấp quyền truy cập và không bảo đảm mọi sink an toàn: kiểm tra runtime, phân quyền và kiểm thử vẫn là các yêu cầu bắt buộc.
