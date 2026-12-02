# Input từ browser: ranh giới tin cậy đầu tiên của ứng dụng web

> **Chương:** Trust boundary  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Trọng tâm:** Hiểu vì sao mọi dữ liệu đi từ browser vào ứng dụng đều cần được xem là không đáng tin cậy, và cách giữ dữ liệu đó không bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định những đầu vào mà browser có thể gửi tới server, kể cả những giá trị tưởng như do ứng dụng kiểm soát.
2. Chỉ ra điểm dữ liệu vượt qua **trust boundary** từ thiết bị người dùng vào hệ thống backend.
3. Phân biệt kiểm tra đầu vào, xác thực danh tính, phân quyền, tham số hóa truy vấn và mã hóa đầu ra theo ngữ cảnh.
4. Thiết kế luồng nhận dữ liệu để ngăn SQL/NoSQL injection, OS command injection, template injection và XSS phát sinh từ dữ liệu browser.
5. Viết các ca kiểm thử để xác nhận server vẫn an toàn khi bỏ qua hoặc sửa đổi giao diện browser.

## 1. Trust boundary nằm ở đâu?

**Trust boundary (ranh giới tin cậy)** là điểm dữ liệu chuyển từ một miền có mức kiểm soát này sang miền có mức kiểm soát khác. Với ứng dụng web, browser là một môi trường do người dùng điều khiển: họ có thể thay đổi mã JavaScript chạy trên máy mình, sửa request, gửi request trực tiếp hoặc dùng một chương trình khác thay browser.

Vì vậy, **server phải coi dữ liệu nhận từ browser là dữ liệu không tin cậy**, kể cả khi dữ liệu đi qua HTTPS, xuất phát từ trang web chính thức hoặc đã được kiểm tra bằng JavaScript phía client. HTTPS bảo vệ đường truyền; nó không đảm bảo nội dung do người gửi cung cấp là đúng hoặc được phép sử dụng.

```mermaid
flowchart LR
    U[Người dùng / browser] -->|form, URL, cookie, header, JSON, file| E[HTTP / WebSocket endpoint]
    E --> B{Ranh giới tin cậy}
    B --> P[Giới hạn kích thước, parse, validate]
    P --> A[Xác thực và phân quyền]
    A --> S[Logic ứng dụng]
    S --> D[(Database)]
    S --> T[Template / HTML]
    S --> C[Hệ điều hành / dịch vụ khác]
    classDef boundary fill:#fff1db,stroke:#b76a00,color:#3c2b00;
    class B boundary;
```

Đường ranh giới không tự làm dữ liệu an toàn. Sau khi vượt qua nó, dữ liệu phải được kiểm soát phù hợp với nơi sẽ sử dụng. Ví dụ, một chuỗi hợp lệ về độ dài vẫn có thể gây SQL injection nếu bị nối trực tiếp vào câu SQL; một chuỗi an toàn khi lưu vào database vẫn có thể gây XSS nếu sau đó được chèn vào HTML không đúng cách.

### Browser kiểm soát được những gì?

| Bề mặt đầu vào | Ví dụ | Điều server cần nhớ |
|---|---|---|
| URL path và query | `/orders/123?sort=created_at` | ID, filter, sort, phân trang đều có thể bị thay đổi. |
| Form và request body | `email`, `quantity`, `price`, JSON lồng nhau | `readonly`, `disabled`, `min`, `max` và `required` trên UI không bảo đảm dữ liệu gửi lên tuân thủ. |
| HTTP header | `User-Agent`, `Referer`, `Origin`, header tự tạo | Không dùng header do client cung cấp làm bằng chứng phân quyền. Một số header được browser quản lý nhưng client HTTP khác vẫn có thể tự gửi. |
| Cookie và token | Session cookie, JWT, tuỳ chọn giao diện | Chỉ tin danh tính sau khi server **xác minh** session/chữ ký token, thời hạn và các ràng buộc liên quan. Nội dung cookie tự đặt không có giá trị chứng minh. |
| Upload | Tên file, `Content-Type`, file ảnh/tài liệu | Tên và MIME do client khai báo có thể sai; phải kiểm tra kích thước, định dạng thực tế và cách lưu/phục vụ. |
| WebSocket / realtime message | `{ "type": "send_message", "roomId": "..." }` | Mỗi message là một đầu vào mới, cần validate và kiểm tra quyền đối với room/tài nguyên. |
| Dữ liệu browser đọc rồi gửi lại | `localStorage`, hidden field, dữ liệu trong DOM | Lưu trong browser không tạo ra tính toàn vẹn hay quyền truy cập. |

Ngay cả giá trị do server từng tạo ra nhưng gửi về browser rồi nhận lại, chẳng hạn `orderId`, `accountId`, giá tiền hoặc trạng thái đơn, cũng phải được kiểm tra theo yêu cầu nghiệp vụ ở lần nhận tiếp theo.

## 2. Vì sao validate phía browser là chưa đủ?

Giả sử giao diện đặt hàng có ô số lượng với `min="1"`, `max="10"` và một hidden field `unitPrice=100000`. Người dùng bình thường thấy số lượng được giới hạn ở 1–10. Tuy nhiên, request mà server thực sự nhận có thể là:

```http
POST /api/orders HTTP/1.1
Content-Type: application/json

{
  "productId": "p-123",
  "quantity": 99999,
  "unitPrice": 1,
  "accountId": "another-account"
}
```

Nếu backend dùng `unitPrice` hoặc `accountId` từ body làm nguồn sự thật, kẻ gửi request có thể thay đổi số tiền hoặc tác động tới tài khoản khác. Lỗi này là **vi phạm ranh giới tin cậy/kiểm soát nghiệp vụ**, chưa nhất thiết là injection; nhưng cũng bắt đầu từ cùng một giả định sai rằng dữ liệu browser đáng tin.

Thiết kế đúng là:

- `productId` và `quantity` là **đề nghị** từ client; server kiểm tra kiểu, giới hạn, tình trạng sản phẩm và số lượng cho phép.
- Giá sản phẩm được tra từ dữ liệu do server quản lý, không lấy từ `unitPrice` do client gửi.
- Tài khoản được xác định bằng session/token **đã xác minh**, sau đó kiểm tra quyền trên tài nguyên cụ thể; không lấy trực tiếp `accountId` trong body để quyết định chủ sở hữu.
- JavaScript phía browser vẫn có thể validate để người dùng nhận lỗi nhanh, nhưng server phải thực hiện lại các kiểm tra quan trọng.

**Phân biệt ba câu hỏi:** “Giá trị có đúng định dạng không?” là *validation*; “Người gửi là ai?” là *authentication*; “Người này được phép làm gì với tài nguyên này?” là *authorization*. Cả ba đều cần thiết ở các tình huống phù hợp và không thay thế cho nhau.

## 3. Từ dữ liệu browser đến injection

**Injection** xảy ra khi dữ liệu không tin cậy vượt qua thêm một ranh giới: từ **dữ liệu** sang **cú pháp điều khiển** của SQL, shell, template, HTML/JavaScript hoặc một bộ thông dịch khác.

Ví dụ truy vấn tìm kiếm thiếu an toàn:

```js
// KHÔNG AN TOÀN: dữ liệu từ req.query được nối vào câu SQL.
const sql = "SELECT id, name FROM products WHERE name = '" + req.query.name + "'";
await db.query(sql);
```

Lỗi không nằm ở việc người dùng nhập dấu nháy đơn. Lỗi nằm ở chỗ ứng dụng **ghép dữ liệu vào chuỗi có cú pháp SQL** khiến database không còn biết phần nào là giá trị, phần nào là lệnh.

```js
// AN TOÀN HƠN: tham số hóa giữ tên sản phẩm ở vị trí dữ liệu.
const sql = "SELECT id, name FROM products WHERE name = $1";
await db.query(sql, [req.query.name]);
```

Trong ví dụ dùng PostgreSQL ở trên, `$1` là placeholder cho giá trị. Database xử lý tham số như dữ liệu, ngay cả khi giá trị chứa dấu nháy, từ khóa SQL hoặc ký tự đặc biệt. **Không tự escape bằng cách thay thế vài ký tự** để thay cho parameterized query.

| Đích sử dụng dữ liệu | Ranh giới nguy hiểm | Biện pháp chính |
|---|---|---|
| SQL | Ghép `search`, `id`, `sort` vào câu truy vấn | Bind tham số cho **giá trị**; allowlist cho tên bảng/cột/hướng sắp xếp không bind được. |
| NoSQL | Nhận nguyên object/filter từ JSON, cho phép toán tử truy vấn của client đi vào database | Chỉ chấp nhận schema và các field đã định nghĩa; dựng query phía server bằng toán tử cố định, không truyền thẳng filter của client. |
| OS command | Đưa chuỗi tìm kiếm/tên file vào lệnh shell | Tránh shell nếu có API thư viện; nếu cần gọi tiến trình, truyền executable và danh sách đối số tách biệt, giới hạn đầu vào. |
| Template engine | Diễn giải chuỗi do client gửi làm **mã template** | Chỉ dùng template cố định do ứng dụng kiểm soát; truyền nội dung người dùng làm dữ liệu, bật cơ chế escape phù hợp. |
| HTML / DOM | Đưa giá trị query, bình luận hoặc tên tài khoản vào HTML/`innerHTML` | Dùng `textContent` hoặc cơ chế output encoding theo đúng ngữ cảnh; sanitize bằng thư viện phù hợp khi thực sự phải cho phép HTML. |
| LDAP / XPath | Ghép input vào biểu thức lọc hoặc truy vấn | Dùng API tham số hóa nếu có; nếu không, dùng phép escape **đúng loại cú pháp**, giới hạn trường truy vấn và kiểm thử. |
| Prompt tới mô hình AI | Đưa văn bản browser vào lời nhắc rồi coi như chỉ thị có quyền cao | Phân tách dữ liệu và chỉ thị, giới hạn công cụ/quyền, kiểm tra đầu ra và yêu cầu xác nhận với hành động nhạy cảm. |

Việc `input` chỉ chứa chữ và số, hoặc đã `trim()`, không đủ để kết luận an toàn. Phòng vệ phải dựa trên **ngữ cảnh tiêu thụ**: SQL khác HTML, HTML text khác HTML attribute, URL khác JavaScript string.

### Ví dụ XSS từ query string

Giả sử client lấy tham số `message` trên URL và hiển thị bằng:

```js
// KHÔNG AN TOÀN nếu giá trị có thể chứa HTML.
document.querySelector("#notice").innerHTML =
  new URLSearchParams(location.search).get("message") ?? "";
```

Browser có thể diễn giải giá trị được gán cho `innerHTML` là HTML thay vì văn bản. Nếu mục đích chỉ là hiển thị thông báo, sử dụng:

```js
const notice = document.querySelector("#notice");
const message = new URLSearchParams(location.search).get("message") ?? "";
if (notice) notice.textContent = message;
```

XSS có thể là **reflected**, **stored** hoặc **DOM-based**: cùng một dữ liệu từ browser có thể đi qua server, được lưu lại và chỉ gây vấn đề khi một người khác xem nội dung sau đó. Vì vậy, “đã kiểm tra lúc ghi vào database” không thay thế cho escape khi xuất dữ liệu ra trang.

## 4. Thiết kế một luồng xử lý an toàn phía server

Với mỗi endpoint nhận dữ liệu từ browser, có thể tách trách nhiệm thành các bước sau:

1. **Giới hạn và parse request:** Giới hạn kích thước body, số lượng phần tử, thời gian xử lý; dùng parser phù hợp với `Content-Type`; từ chối JSON hoặc multipart không hợp lệ.
2. **Validate cấu trúc và ý nghĩa:** Kiểm tra kiểu, tập field cho phép, độ dài, miền giá trị, format ID, quan hệ giữa các trường. Xác định cách xử lý field thiếu, thừa, trùng hoặc nhiều giá trị.
3. **Xác thực và phân quyền:** Lấy danh tính từ cơ chế server xác minh; kiểm tra quyền trên chính tài nguyên mà request nhắm tới. Không dựa vào field `role`, `userId`, `tenantId` do client gửi.
4. **Thực hiện nghiệp vụ:** Tính giá, trạng thái, quota và các bất biến ở server; chỉ chuyển vào downstream những field cần thiết.
5. **Dùng sink an toàn:** Parameterized query, API không qua shell, template cố định, output encoding theo ngữ cảnh; chỉ ghi log thông tin cần thiết, tránh lộ token và dữ liệu nhạy cảm.

Quá trình **validate không biến chuỗi thành “an toàn cho mọi nơi”**. Ví dụ mô tả sản phẩm cho phép ký tự `<` và `>` vẫn có thể lưu hợp lệ trong database; khi hiển thị trên website, view phải render thành text hoặc escape HTML tương ứng.

### Ví dụ Node.js/Express + TypeScript + PostgreSQL

Endpoint dưới đây minh họa cách nhận dữ liệu browser để tạo ticket hỗ trợ. Giả định middleware xác thực chạy trước route và chỉ ghi `res.locals.auth` sau khi đã xác minh session/token; middleware đó cần được triển khai trong hệ thống thực tế.

```ts
import express from "express";
import { z } from "zod";
import { Pool } from "pg";

const app = express();
const db = new Pool();
app.use(express.json({ limit: "16kb", strict: true }));

const createTicketSchema = z.object({
  title: z.string().trim().min(1).max(120),
  description: z.string().max(2_000),
}).strict(); // Từ chối field bất ngờ như role, accountId, status.

// Đặt middleware xác thực của ứng dụng trước route này.
app.post("/api/tickets", async (req, res, next) => {
  const auth = res.locals.auth as { accountId: string } | undefined;
  if (!auth) return res.status(401).json({ error: "Unauthenticated" });

  const parsed = createTicketSchema.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({ error: "Invalid ticket data" });
  }

  try {
    const { title, description } = parsed.data;
    const result = await db.query(
      `INSERT INTO tickets (account_id, title, description)
       VALUES ($1, $2, $3)
       RETURNING id`,
      [auth.accountId, title, description]
    );

    return res.status(201).json({ id: result.rows[0].id });
  } catch (error) {
    return next(error); // Middleware lỗi xử lý/log an toàn ở tầng chung.
  }
});
```

Những quyết định quan trọng trong ví dụ:

- `title` và `description` có schema rõ ràng. Các field không được công bố bị từ chối, giúp giảm nguy cơ **mass assignment** khi client tự thêm `isAdmin`, `status` hoặc `accountId`.
- `accountId` lấy từ ngữ cảnh xác thực **đã được server xác minh**, không lấy từ JSON body. Điều này còn phải kết hợp với kiểm tra quyền ở các route đọc/sửa/xóa ticket.
- Câu `INSERT` sử dụng tham số `$1`, `$2`, `$3`. Nội dung title hay description không thể tự đổi cấu trúc SQL thông qua cơ chế bind giá trị.
- `limit: "16kb"` hạn chế body JSON; hệ thống thật còn cần giới hạn tại proxy/gateway, xử lý rate limit, timeout và error handler thích hợp.

Code minh họa chỉ tập trung vào đường đi của dữ liệu đầu vào. Để chạy trong ứng dụng thực, cần cấu hình database, middleware xác thực/phân quyền, quản lý lỗi và quy tắc vận hành phù hợp.

### Trường hợp không thể bind bằng placeholder: `sort`

Phần lớn driver SQL cho phép bind **giá trị**, nhưng không cho bind tên cột trong `ORDER BY`. Vì vậy, không nối trực tiếp `req.query.sort` vào câu SQL; hãy ánh xạ lựa chọn của người dùng sang một tập cột **cố định trong mã ứng dụng**:

```ts
const sortSchema = z.enum(["newest", "title"]);
const parsedSort = sortSchema.safeParse(req.query.sort ?? "newest");
if (!parsedSort.success) {
  return res.status(400).json({ error: "Invalid sort" });
}

const orderBy = {
  newest: "created_at DESC",
  title: "title ASC",
} as const;

const sql = `SELECT id, title FROM tickets
             WHERE account_id = $1
             ORDER BY ${orderBy[parsedSort.data]}
             LIMIT $2`;
const rows = await db.query(sql, [auth.accountId, 20]);
```

Phần được nội suy trong mẫu này chỉ có thể là một trong hai chuỗi SQL hard-code do developer định nghĩa. Người dùng không thể đưa tùy ý câu SQL qua `sort`. Với danh sách cột, filter và hướng sắp xếp phức tạp, nguyên tắc allowlist vẫn giữ nguyên.

## 5. Các lỗi dễ bị bỏ sót tại ranh giới browser → server

### 5.1. Nhầm kiểm tra định dạng với kiểm tra quyền

Một `orderId` đúng UUID vẫn có thể trỏ tới đơn hàng của người khác. Endpoint `GET /api/orders/:id` phải kiểm tra đơn hàng thuộc phạm vi tài khoản hoặc quyền của người đang gọi. Validation định dạng chỉ giúp dữ liệu được xử lý nhất quán; **authorization** mới quyết định được truy cập.

### 5.2. Tin dữ liệu do client lặp lại từ server

Ẩn nút “Xóa” trên UI, dùng `readonly`, lưu `isPremium` trong localStorage hoặc gửi tổng tiền vào hidden input đều không bảo vệ endpoint. Server cần kiểm tra khả năng xóa, quyền lợi gói dịch vụ và cách tính tiền từ nguồn đáng tin của chính mình.

### 5.3. Chấp nhận toàn bộ JSON thành query hoặc model

Mã kiểu `db.collection.find(req.body.filter)` có thể cho phép client tự quyết định toán tử hoặc trường tìm kiếm. Tương tự, cập nhật model bằng `Object.assign(user, req.body)` có thể ghi đè các field server quản lý. Thay bằng schema field cho phép và dựng bộ lọc/bản cập nhật từ các trường đã validate.

### 5.4. Sự khác biệt giữa các tầng parse

Một request có thể có query trùng tên (`?role=user&role=admin`), JSON có khóa trùng, URL được percent-encode nhiều lớp, kiểu số được biểu diễn bằng chuỗi, hoặc Unicode có nhiều biểu diễn. Nếu gateway, framework và ứng dụng hiểu các giá trị khác nhau, kiểm tra ở một tầng có thể bị bỏ qua ở tầng khác.

Quy định rõ: tham số nào chỉ nhận một giá trị, danh sách nào được chấp nhận, có cho phép field lạ không, và chuẩn hóa ở đâu. **Parse một cách nhất quán, rồi validate trên giá trị chuẩn hóa mà nghiệp vụ thực sự sử dụng**; tránh tự decode lặp hoặc tự viết parser khi đã có thư viện/framework phù hợp.

### 5.5. Upload và dữ liệu nhị phân

Đừng dùng nguyên tên file do browser gửi làm đường dẫn ghi trên server. Hãy dùng tên sinh bởi server, giới hạn kích thước, kiểm tra định dạng thực tế khi cần, lưu ngoài thư mục thực thi và phục vụ qua cơ chế kiểm soát quyền. `Content-Type: image/png` do client gửi không chứng minh file thực sự là ảnh PNG.

### 5.6. Cookie, CORS và CSRF

Cookie có thể được browser tự gửi theo chính sách của browser, nên endpoint thay đổi trạng thái dùng cookie xác thực cần xem xét **CSRF token**, `SameSite` và kiểm tra nguồn request theo thiết kế ứng dụng. **CORS không phải cơ chế xác thực hoặc phân quyền**: nó chủ yếu chi phối khả năng trang web ở origin khác đọc response trong browser, không ngăn các client HTTP gửi request tới API.

### 5.7. Dữ liệu đi qua nhiều bước xử lý

Nội dung bình luận được lưu bằng parameterized query vẫn là nội dung không tin cậy lúc hiển thị cho người khác. Tên file đã validate vẫn cần được xử lý an toàn nếu đi vào lệnh hệ thống. Hãy nhận diện **mỗi lần dữ liệu đi vào một bộ thông dịch mới** là một điểm phải áp dụng bảo vệ theo ngữ cảnh.

## 6. Bài thực hành phân tích trust boundary

Xét API nhận dữ liệu sản phẩm:

```http
PATCH /api/products/p-123 HTTP/1.1
Content-Type: application/json

{
  "name": "Bàn làm việc",
  "description": "Hàng mới về",
  "ownerId": "user-999",
  "isFeatured": true
}
```

Đội phát triển chỉ muốn người bán sửa `name` và `description`. Hãy xác định:

1. **Nguồn không tin cậy:** toàn bộ path, body, header và session token gửi tới endpoint cần được tiếp nhận và kiểm tra đúng vai trò.
2. **Schema:** cho phép `name`, `description`; từ chối `ownerId`, `isFeatured` nếu client không được chỉnh chúng.
3. **Quyền:** server phải xác định tài khoản từ session hợp lệ và kiểm tra người gọi có quyền sửa `p-123`.
4. **Lưu trữ:** tham số hóa câu `UPDATE`, không ghép `name`/`description` vào SQL.
5. **Hiển thị:** khi người mua xem sản phẩm, render mô tả thành text hoặc HTML đã xử lý an toàn theo chính sách của sản phẩm.

Điểm cốt lõi: không phải mọi request đáng ngờ đều là injection, nhưng cùng một trust boundary yếu có thể dẫn tới sửa dữ liệu trái phép, lộ dữ liệu hoặc injection ở bước xử lý tiếp theo.

## 7. Kiểm thử server khi không dựa vào UI

| Ca kiểm thử | Điều cần quan sát |
|---|---|
| Gửi request trực tiếp, bỏ qua validation JavaScript | Server vẫn từ chối dữ liệu sai kiểu, thiếu field, vượt giới hạn. |
| Gửi thêm field `accountId`, `role`, `isAdmin`, `status` | Field bị từ chối hoặc bỏ qua có chủ đích; không thay đổi quyền/trạng thái server quản lý. |
| Gửi ID đúng định dạng nhưng thuộc tài khoản khác | Trả kết quả từ chối phù hợp; không để lộ hoặc thay đổi tài nguyên ngoài quyền. |
| Gửi văn bản chứa dấu nháy, dấu ngoặc, từ khóa truy vấn | Văn bản vẫn được xử lý như giá trị; không làm thay đổi cấu trúc câu query. |
| Gửi HTML như `<b>hello</b>` trong nội dung hiển thị | UI hiển thị theo chính sách: text được escape hoặc HTML được sanitize đúng cách. |
| Gửi query trùng khóa, JSON nested sai schema hoặc body quá lớn | Hành vi nhất quán, có giới hạn và có lỗi rõ ràng; không phụ thuộc cách parse ngẫu nhiên. |
| Đưa tên file có đường dẫn hoặc khai báo MIME sai | Server không ghi/đọc ngoài vùng lưu trữ cho phép và không tin MIME tự khai báo. |
| Gửi WebSocket message tác động đến room của người khác | Message bị từ chối sau khi kiểm tra định danh và quyền trên room. |

Khi kiểm thử, ưu tiên môi trường đã được phép sử dụng và dữ liệu thử nghiệm. Kiểm tra cả phản hồi HTTP lẫn trạng thái dữ liệu thực tế ở backend: API trả `400` không có nghĩa là hệ thống an toàn nếu một side effect đã xảy ra trước khi validate.

## 8. Checklist dùng khi review endpoint

- [ ] Đã liệt kê tất cả nguồn dữ liệu từ browser: path, query, body, header, cookie, file, realtime message.
- [ ] Có giới hạn kích thước/độ sâu/số phần tử và parser thống nhất.
- [ ] Có schema allowlist cho kiểu, field và quy tắc nghiệp vụ; xử lý rõ giá trị thừa hoặc trùng.
- [ ] Danh tính đến từ session/token được xác minh; mọi thao tác trên tài nguyên đều có kiểm tra quyền.
- [ ] Giá, trạng thái, quyền hạn và các bất biến quan trọng được xác định ở server.
- [ ] SQL/NoSQL, shell, template, HTML/DOM, LDAP/XPath và prompt AI được bảo vệ đúng ngữ cảnh khi nhận dữ liệu.
- [ ] Dữ liệu lưu trữ vẫn được xem là không tin cậy khi xuất ra một sink khác.
- [ ] Có kiểm thử request được chỉnh sửa hoặc gửi trực tiếp mà không đi qua browser UI.

## Ghi nhớ

**Browser là nơi phát sinh dữ liệu, không phải nơi ra quyết định tin cậy cho backend.** Dữ liệu browser có thể hoàn toàn hợp lệ để lưu giữ và xử lý, nhưng chỉ khi server đã xác minh những gì cần xác minh và giữ dữ liệu khỏi bị diễn giải thành cú pháp thực thi. Hãy xác định ranh giới ở từng bước: **nhận → parse/validate → xác thực/phân quyền → xử lý nghiệp vụ → đưa vào sink an toàn**. Cách tiếp cận này áp dụng xuyên suốt các nhóm SQL/NoSQL injection, OS command injection, LDAP/XPath, template injection, XSS và prompt injection của module.
