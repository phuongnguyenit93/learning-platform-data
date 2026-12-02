# Server-side validation: kiểm tra dữ liệu đầu vào tại máy chủ

> **Chương:** Input validation  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Chủ đề:** Server-side validation – kiểm tra dữ liệu không tin cậy tại ranh giới vào ứng dụng, trước khi dùng cho nghiệp vụ và các hệ thống có cú pháp thực thi.

## Mục tiêu học tập

Sau khi hoàn thành bài này, bạn có thể:

1. Giải thích vì sao **validation phía server** bắt buộc ngay cả khi trình duyệt đã kiểm tra dữ liệu.
2. Phân biệt **parsing**, **validation**, **normalization**, **authentication**, **authorization** và **biện pháp chống injection tại điểm sử dụng dữ liệu**.
3. Thiết kế schema cho body, query, path, header và dữ liệu từ hệ thống bên ngoài theo các quy tắc cho phép rõ ràng.
4. Thực hiện kiểm tra kiểu, độ dài, miền giá trị, định dạng, cấu trúc lồng nhau và quy tắc nghiệp vụ; trả lỗi an toàn và nhất quán.
5. Viết endpoint minh họa với Express, Zod và câu SQL tham số hóa; nhận diện những lỗi không thể khắc phục chỉ bằng validation.
6. Thiết kế bộ kiểm thử cho dữ liệu sai kiểu, giá trị biên, field thừa, biểu diễn mơ hồ và hành vi vượt quyền.

## 1. Server-side validation là gì?

**Server-side validation** là quá trình máy chủ kiểm tra dữ liệu nhận được có đáp ứng hợp đồng đầu vào và các ràng buộc cần thiết hay không, trước khi cho dữ liệu đó tác động đến nghiệp vụ. Nguồn dữ liệu có thể là request HTTP, WebSocket, tệp tải lên, webhook, message queue hoặc phản hồi từ API khác.

Ví dụ giao diện cho phép nhập số lượng từ 1 đến 10:

```html
<input type="number" name="quantity" min="1" max="10" required>
```

Quy tắc trong HTML giúp người dùng điền đúng. Tuy nhiên client vẫn có thể gửi request trực tiếp:

```http
POST /api/cart/items HTTP/1.1
Content-Type: application/json

{"productId":"p-123","quantity":-100,"unitPrice":1}
```

Nếu server chỉ tin quy tắc ở browser, nó có thể chấp nhận số lượng âm hoặc giá tùy ý. Backend cần kiểm tra `quantity` và lấy giá từ dữ liệu đáng tin cậy do backend kiểm soát. Việc dùng HTTPS không biến nội dung do client gửi thành dữ liệu đáng tin.

Trong phạm vi **phòng ngừa injection**, validation giúp thu hẹp đầu vào và ngăn dữ liệu sai loại hoặc không đúng hợp đồng đi vào các bước phía sau. Nhưng **validation không thể thay thế** parameterized SQL, xử lý đầu ra HTML theo ngữ cảnh, API chạy tiến trình không qua shell hay việc giới hạn quyền của công cụ AI. Injection xảy ra tại điểm ứng dụng cho phép dữ liệu bị diễn giải thành cú pháp điều khiển.

## 2. Validation nằm ở đâu trong luồng xử lý?

```mermaid
flowchart TD
    A[Client hoặc nguồn bên ngoài] --> B[Giới hạn kích thước / Content-Type / timeout]
    B --> C[Parser phù hợp]
    C --> D[Schema validation: type, shape, allowed values]
    D --> E[Business validation: quan hệ field, trạng thái, giới hạn]
    E --> F[Identity và authorization được xác minh ở server]
    F --> G[Thực thi nghiệp vụ]
    G --> H{Điểm sử dụng dữ liệu}
    H -->|SQL hoặc NoSQL| I[Query tham số hóa / cấu trúc cố định]
    H -->|HTML / template| J[Encoding theo ngữ cảnh / text rendering]
    H -->|Shell / LDAP / XPath| K[API an toàn / escaping đúng cú pháp]
    H -->|Prompt và tool| L[Phân quyền, ràng buộc công cụ, xác nhận]
```

Sơ đồ thể hiện **các trách nhiệm cần có**, không áp đặt thứ tự middleware giống nhau cho mọi ứng dụng. Một số endpoint cần xác thực trước khi đọc hết body; một số phép kiểm tra nghiệp vụ cần truy vấn database. Dù triển khai theo thứ tự nào, quyết định nhạy cảm phải diễn ra tại server với dữ liệu và quyền đã được xác minh.

| Hoạt động | Câu hỏi cần trả lời | Có tự chống injection không? |
|---|---|---|
| Parsing | Byte đầu vào biểu diễn JSON, form, XML hay file? | Không. Parse thành công không có nghĩa dữ liệu an toàn. |
| Schema validation | Có đúng field, đúng kiểu, đúng phạm vi cho phép? | Giảm bề mặt tấn công; chưa đủ. |
| Normalization | Có cần chuẩn hóa một biểu diễn hợp lệ theo quy tắc miền dữ liệu? | Không. Có thể gây lỗi nếu chuẩn hóa sai hoặc không nhất quán. |
| Authentication | Ai đang thực hiện request? | Không. Cần để gắn dữ liệu với chủ thể được xác minh. |
| Authorization | Chủ thể đó có quyền với hành động/tài nguyên này không? | Không. Ngăn các hành vi vượt quyền, nhưng không thay phòng vệ cú pháp. |
| Phòng vệ tại sink | Dữ liệu có bị hiểu thành SQL, shell, HTML hoặc chỉ thị AI không? | Đây là lớp kiểm soát trực tiếp nguy cơ injection theo ngữ cảnh. |

Một nguyên tắc xuyên suốt: **“Đã validate” không có nghĩa là “có thể chèn chuỗi vào mọi câu lệnh”.** Giá trị `description` dài dưới 2.000 ký tự vẫn có thể chứa dấu nháy SQL hoặc ký tự HTML hoàn toàn hợp lệ. Chúng phải tiếp tục được xử lý đúng cách ở nơi tiêu thụ.

## 3. Xác định hợp đồng dữ liệu: chấp nhận điều gì?

Thay vì hỏi “nên chặn những chuỗi độc hại nào?”, hãy bắt đầu bằng “endpoint này thực sự cần nhận những loại dữ liệu nào?”. Cách tiếp cận **allowlist** (định nghĩa đầu vào hợp lệ) giúp mọi thành phần có hợp đồng rõ ràng và dễ kiểm thử.

### 3.1. Cấu trúc và trường được phép

Ví dụ API tạo ghi chú chỉ cần `title` và `content`:

```json
{
  "title": "Lịch kiểm tra",
  "content": "Hoàn thành review"
}
```

Một request cố thêm `ownerId`, `isAdmin`, `approved` hoặc `createdAt` phải được xử lý theo chính sách xác định. Nếu các field này do server quản lý, thường nên **từ chối** chúng ở endpoint tạo ghi chú để phát hiện client sai hợp đồng. Một số API chọn bỏ qua field lạ để tương thích, nhưng cần chủ động đưa ra quyết định, không được tự động ghi mọi field vào model.

Mẫu nguy hiểm:

```js
// Không an toàn: đưa nguyên input vào một model có field nhạy cảm.
Object.assign(noteRecord, req.body);
```

Đây là nguy cơ **mass assignment/over-posting**. Schema cho phép field rõ ràng và object được dựng từ dữ liệu đã validate giúp hạn chế lỗi này.

### 3.2. Kiểu dữ liệu phải rõ ràng

| Dạng dữ liệu | Những gì cần kiểm tra | Ví dụ quy tắc |
|---|---|---|
| Chuỗi | Bắt buộc/tùy chọn, độ dài, ký tự/định dạng theo miền | `title` là string không rỗng sau khi trim; tối đa 120 ký tự. |
| Số nguyên | Đúng loại số, hữu hạn, trong giới hạn an toàn và miền nghiệp vụ | `quantity` là số nguyên từ 1 đến 20. |
| Số thập phân | Khoảng giá trị, độ chính xác, quy tắc làm tròn | Số tiền thường dùng đơn vị nguyên nhỏ nhất, decimal chính xác hoặc kiểu tiền tệ chuyên dụng. |
| Boolean | Phân biệt `true`/`false` thật với chuỗi `"true"` | `isGift` chỉ chấp nhận boolean nếu API JSON quy định như vậy. |
| Enum | Chỉ một trong các lựa chọn được công bố | `deliveryMethod` thuộc `pickup` hoặc `shipping`. |
| ID | Định dạng, độ dài, ràng buộc sở hữu tài nguyên | `ticketId` có thể cần UUID hợp lệ **và** thuộc tài khoản có quyền. |
| Ngày/giờ | Định dạng, múi giờ, thứ tự và giới hạn | `startAt` và `endAt` dùng định dạng thời gian thống nhất; `endAt` sau `startAt`. |
| Mảng | Kiểu từng phần tử, số lượng, trùng lặp, quan hệ phần tử | `items` có từ 1 đến 30 phần tử, mỗi phần tử phải đúng schema. |
| Object lồng | Danh sách key, độ sâu, tổng kích thước | `address` chỉ chứa các field đã công bố. |
| Tệp | Kích thước, loại nội dung thực tế, số lượng, quyền truy cập | File ảnh dưới giới hạn cấu hình, được lưu bằng tên do server tạo. |

**Cẩn trọng với ép kiểu ngầm.** Trong JavaScript, `Number("")` bằng `0` và `Boolean("false")` bằng `true`. Ép kiểu từ đầu vào theo mặc định có thể tạo các giá trị khác mong đợi. Với API JSON, ưu tiên yêu cầu đúng kiểu đã quy định; chỉ chuyển đổi chuỗi sang số nếu hợp đồng (ví dụ form-urlencoded) thật sự cần, bằng logic có kiểm tra lỗi rõ ràng.

### 3.3. Ràng buộc giữa các field

Các field có thể hợp lệ riêng lẻ nhưng vô nghĩa khi đi cùng nhau. Ví dụ:

- `endAt` phải sau `startAt`.
- Nếu `deliveryMethod = shipping`, phải có địa chỉ giao hàng hợp lệ.
- Tổng số lượng của các dòng hàng phải không vượt quá ngưỡng cho phép.
- `newPassword` chỉ được chấp nhận khi luồng thay đổi mật khẩu đáp ứng yêu cầu xác minh hiện tại.

Những điều kiện này thuộc **validation nghiệp vụ**; một số điều kiện phải kiểm tra lại trong giao dịch database để tránh race condition. Chẳng hạn, tồn kho có thể thay đổi sau thời điểm client gửi request.

## 4. Kiểm tra đúng thứ tự: parse, chuẩn hóa, validate, sử dụng

### 4.1. Đặt giới hạn trước khi đọc và parse

Dữ liệu có thể gây cạn tài nguyên dù không chứa chuỗi injection nào. Backend cần các mức giới hạn phù hợp cho:

- Tổng byte request; kích thước sau giải nén nếu hỗ trợ body nén.
- Số lượng field, độ sâu JSON/XML, số phần tử mảng và kích thước từng phần tử.
- Số file, số part, dung lượng từng file và toàn bộ upload.
- Timeout, quota và rate limit theo nghiệp vụ.

Giới hạn kích thước giúp giảm tác động DoS nhưng không thay validation. Khi body vượt ngưỡng, nên trả phản hồi có kiểm soát (thường `413 Payload Too Large`). Loại media type không được hỗ trợ thường là `415 Unsupported Media Type`; dữ liệu lỗi cú pháp có thể trả `400 Bad Request`.

### 4.2. Parse nhất quán, xử lý đầu vào mơ hồ

Một số kiểu request có nhiều cách biểu diễn cùng tên field:

```http
POST /api/profile HTTP/1.1
Content-Type: application/x-www-form-urlencoded

role=user&role=admin
```

Parser có thể lấy giá trị đầu, cuối hoặc tạo mảng. Một số JSON parser cũng chấp nhận key trùng với hành vi chỉ giữ một giá trị. Nguy cơ xuất hiện nếu gateway, middleware và business logic diễn giải cùng request khác nhau.

Quy định rõ mỗi field nhận **một giá trị hay nhiều giá trị**; nếu khác cấu trúc dự kiến thì từ chối. Với XML, dùng parser được cấu hình không cho truy xuất entity ngoài không cần thiết, giới hạn kích thước/độ sâu để phòng XXE và mở rộng entity. Với multipart, kiểm tra từng field và file, không tin tên file/MIME do client khai báo.

Chỉ decode hoặc chuẩn hóa tại vị trí được xác định trong pipeline. Tránh để một tầng validate trên chuỗi chưa decode còn tầng khác lại decode lần hai trước khi dùng.

### 4.3. Normalization không đồng nghĩa với “loại bỏ ký tự nguy hiểm”

Normalization là đưa đầu vào hợp lệ về biểu diễn phù hợp với **miền dữ liệu**. Ví dụ:

- Trim khoảng trắng quanh tên hiển thị nếu quy tắc sản phẩm cho phép.
- Chuẩn hóa định dạng mã sản phẩm hoặc email theo quy tắc rõ ràng, tránh thay đổi ý nghĩa của dữ liệu.
- Xử lý Unicode theo chính sách nhất quán khi so sánh những identifier cần tính duy nhất.
- Chuyển múi giờ một cách có kiểm soát cho timestamp.

Không nên áp dụng một bộ “sanitize” chung kiểu xóa mọi dấu nháy, `<`, `>`, dấu gạch chéo hoặc chuỗi “SELECT”. Những ký tự đó có thể là nội dung hợp lệ; việc xóa chúng vừa phá dữ liệu, vừa không bảo đảm an toàn ở mọi loại sink.

**Độ dài chuỗi** cũng cần diễn giải rõ: byte UTF-8, code point và ký tự người dùng nhìn thấy có thể khác nhau. Validator ứng dụng, giới hạn cột database và UI nên có chính sách thống nhất. Regex dài hoặc có cấu trúc backtracking tệ có thể bị khai thác để gây tiêu tốn CPU (ReDoS); với cấu trúc phức tạp, ưu tiên parser/thư viện định dạng phù hợp và giới hạn độ dài trước khi chạy regex.

### 4.4. Validate lại ở ranh giới mới khi cần

Dữ liệu từng được validate có thể trở nên không phù hợp khi:

- Schema thay đổi giữa các phiên bản dịch vụ.
- Dữ liệu đã được chuyển đổi hoặc ghép với nguồn khác.
- Ứng dụng lấy dữ liệu từ queue, cache, database hoặc API ngoài với giả định khác.
- Dữ liệu được đưa sang ngữ cảnh sử dụng mới như HTML hoặc shell.

Điều này không có nghĩa phải chạy mọi schema ở mọi bước. Mỗi ranh giới cần có **hợp đồng và phòng vệ phù hợp**; chỉ dựa vào việc “đã validate ở frontend” hoặc “đã lưu trong database” là thiếu căn cứ.

## 5. Server-side validation và các dạng injection

Bảng sau nêu vai trò của validation và biện pháp bắt buộc tại điểm dữ liệu được sử dụng:

| Ngữ cảnh | Validation hữu ích | Phòng vệ trực tiếp chống injection |
|---|---|---|
| SQL | Đúng kiểu ID, giới hạn độ dài tìm kiếm, allowlist field sort/filter | **Parameterized queries / prepared statements** cho giá trị; allowlist cho identifier không bind được. |
| NoSQL | Chỉ chấp nhận string/number ở field cụ thể, từ chối object và toán tử không được phép | Dựng filter/update từ cấu trúc do server kiểm soát, không truyền nguyên body vào query. |
| OS command | Định dạng ID/file hợp lệ, giới hạn lựa chọn thao tác | Ưu tiên API thư viện; khi chạy executable, truyền argument riêng, không đưa input vào shell, chặn option injection. |
| LDAP / XPath | Field có định dạng và độ dài hợp lệ, giới hạn điều kiện tìm kiếm | API tham số hóa khi hỗ trợ; nếu không, escape theo cú pháp LDAP/XPath tương ứng. |
| Template injection | Không để body xác định template hoặc expression sẽ thực thi | Template cố định do ứng dụng kiểm soát; dữ liệu người dùng chỉ là biến, không biên dịch thành template code. |
| XSS | Kiểm tra cấu trúc nội dung và giới hạn độ dài | Encoding/escaping **theo output context**; dùng `textContent` nếu hiển thị text; sanitize bằng thư viện phù hợp khi cho phép HTML. |
| Prompt injection | Xác định cấu trúc field và kích thước nội dung tài liệu/chat | Giữ phân tách dữ liệu với chỉ thị tin cậy; giới hạn quyền tool, kiểm tra hành động và thông tin đầu ra. |

Ví dụ với SQL, schema có thể cho phép dấu nháy đơn trong tên khách hàng. Nếu API truyền tên dưới dạng tham số, dấu nháy chỉ là dữ liệu:

```ts
const sql = "SELECT id FROM customers WHERE display_name = $1";
const result = await db.query(sql, [validated.displayName]);
```

Ngược lại, nối trực tiếp input vào chuỗi SQL vẫn nguy hiểm **dù đầu vào đã bị trim hay giới hạn 100 ký tự**:

```ts
// Không an toàn.
const sql = "SELECT id FROM customers WHERE display_name = '" +
  validated.displayName + "'";
```

Validation giúp xác định **dữ liệu nào được phép đi tiếp**; an toàn cú pháp phụ thuộc cách **sử dụng dữ liệu đó**.

## 6. Ví dụ thực hành: Express + Zod + PostgreSQL

Giả sử API cho phép một người dùng đã đăng nhập tạo yêu cầu hỗ trợ. Client được cung cấp đúng ba field: `subject`, `message` và `category`. Server quyết định `createdBy`, `status` và `tenantId` từ danh tính/quy tắc nghiệp vụ do server quản lý.

### 6.1. Hợp đồng đầu vào

| Field | Kiểu và điều kiện | Ai quyết định? |
|---|---|---|
| `subject` | Chuỗi, trim, 1–120 ký tự | Client đề xuất, server validate. |
| `message` | Chuỗi, 1–4.000 ký tự | Client đề xuất, server validate. |
| `category` | Một trong `billing`, `technical`, `general` | Client chọn từ allowlist. |
| `created_by` | ID người dùng đã xác thực | Server. |
| `tenant_id` | Tenant gắn với ngữ cảnh xác thực | Server. |
| `status` | `open` lúc tạo | Server. |

### 6.2. Mã minh họa

```ts
import express from "express";
import { z } from "zod";
import { Pool } from "pg";

const app = express();
const pool = new Pool();

// Có thể cần giới hạn thêm tại reverse proxy/API gateway.
app.use(express.json({ limit: "24kb", strict: true }));

const createTicketSchema = z.object({
  subject: z.string().trim().min(1).max(120),
  message: z.string().min(1).max(4_000),
  category: z.enum(["billing", "technical", "general"]),
}).strict();

type VerifiedIdentity = {
  userId: string;
  tenantId: string;
  permissions: string[];
};

// Middleware xác thực thực tế phải chạy trước route này.
// Chỉ điền res.locals.auth sau khi xác minh session/token
// và quyền thành viên của user đối với tenant.
app.post("/api/tickets", async (req, res, next) => {
  const auth = res.locals.auth as VerifiedIdentity | undefined;
  if (!auth) {
    return res.status(401).json({ error: "Authentication required" });
  }

  if (!auth.permissions.includes("ticket:create")) {
    return res.status(403).json({ error: "Forbidden" });
  }

  if (!req.is("application/json")) {
    return res.status(415).json({ error: "Unsupported content type" });
  }

  const parsed = createTicketSchema.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({
      error: "Invalid request body",
      fields: parsed.error.issues.map(issue => ({
        path: issue.path.join("."),
        code: issue.code,
      })),
    });
  }

  const { subject, message, category } = parsed.data;

  try {
    const result = await pool.query(
      "INSERT INTO tickets " +
        "(tenant_id, created_by, subject, message, category, status) " +
        "VALUES ($1, $2, $3, $4, $5, 'open') " +
        "RETURNING id",
      [auth.tenantId, auth.userId, subject, message, category]
    );

    return res.status(201).json({ id: result.rows[0].id });
  } catch (error) {
    return next(error);
  }
});
```

**Các quyết định bảo mật trong ví dụ:**

1. `express.json` parse body JSON có giới hạn kích thước. Ứng dụng thực tế cần middleware xử lý lỗi JSON sai cú pháp và lỗi kích thước để trả mã HTTP phù hợp; parser có thể chạy trước khi route kiểm tra `Content-Type`.
2. `req.is("application/json")` từ chối những content type không đúng hợp đồng, sau khi đã đi qua middleware parse chung.
3. `createTicketSchema` chỉ cho phép đúng ba field. `.strict()` từ chối body cố thêm `status`, `createdBy`, `tenantId` hay các field khác.
4. `safeParse` tạo object giá trị đã được kiểm tra. Chỉ lấy `subject`, `message`, `category` từ object đó cho bước xử lý tiếp theo.
5. `res.locals.auth` được giả định là **ngữ cảnh xác thực do server điền sau khi xác minh token/session**. Quyền `ticket:create` cũng do server xác định, không lấy từ body.
6. `created_by`, `tenant_id` và `status` do server quyết định. Query dùng placeholder `$1`–`$5` nên nội dung người dùng không thể tự đổi cấu trúc SQL.
7. Lỗi trả về chỉ chứa path và mã lỗi, không phản chiếu nguyên payload hoặc stack trace ra client.

Đây là mẫu tập trung vào validation, chưa phải ứng dụng đầy đủ. Khi triển khai cần thiết kế cơ chế xác thực, error handler, connection pool, giao dịch, logging và chính sách tenant phù hợp. Đối với route đọc/sửa/xóa ticket, server còn phải xác minh quyền trên **từng bản ghi**; có quyền tạo ticket không đồng nghĩa có quyền sửa mọi ticket.

### 6.3. Nếu client gửi thêm field thì sao?

```json
{
  "subject": "Hỏi về gói dịch vụ",
  "message": "Mong được hỗ trợ",
  "category": "billing",
  "status": "resolved",
  "tenantId": "tenant-other",
  "createdBy": "user-other"
}
```

Schema sẽ từ chối request vì có field không được phép. Cách phòng vệ này giúp tránh vô tình cho client quyết định giá trị nội bộ. Tuy vậy, **nếu code truyền thẳng input đã validate vào SQL bằng cách nối chuỗi, lỗi injection vẫn tồn tại**; đây là lý do ví dụ phải có cả schema lẫn parameterized query.

## 7. Lỗi thiết kế thường gặp

### 7.1. Chỉ validate phía client

Các thuộc tính HTML, logic React/Vue hay JavaScript chạy trên browser luôn có thể bị bỏ qua. Validation phía client có giá trị UX, còn backend phải thực hiện quy tắc quan trọng của mình.

### 7.2. Dùng blacklist làm cơ chế phòng vệ chính

Chặn một danh sách từ khóa như `SELECT`, `DROP`, `<script>` hay `../` rất dễ bỏ sót biến thể ngữ cảnh, encoding và cú pháp khác. Hơn nữa, các chuỗi ấy có thể là dữ liệu văn bản hợp lệ. Chọn schema cho phép và API an toàn tại sink mới là nền tảng đáng tin cậy.

### 7.3. Sanitize làm biến dạng dữ liệu

Xóa ký tự đặc biệt khỏi tiêu đề, địa chỉ, tên người hoặc bình luận có thể gây mất thông tin mà vẫn không chống được injection. Nếu nhu cầu là hiển thị HTML, hãy escape lúc xuất ra HTML. Nếu nhu cầu là SQL, dùng bind tham số. Nếu hệ thống cho phép HTML do người dùng soạn, áp dụng chính sách sanitize phù hợp với **HTML**, không áp dụng “lọc XSS” chung cho mọi dữ liệu.

### 7.4. Cho phép field thừa và tự động bind vào model

Một object có đúng `email` và `name` nhưng chứa thêm `isAdmin` có thể qua validation quá lỏng. Trước khi cập nhật database, chỉ chọn field mà endpoint thực sự cho phép thay đổi. Điều này quan trọng với ORM, API tự động mapping object và thao tác update toàn phần.

### 7.5. Dựa vào type hint thay cho runtime validation

Trong TypeScript, khai báo:

```ts
type CreateUser = { email: string; age: number };
const data = req.body as CreateUser;
```

không kiểm tra dữ liệu khi chạy. `as CreateUser` chỉ bảo compiler tin một giả định; HTTP body vẫn có thể chứa `age: "twelve"` hoặc một object. Cần runtime schema, parser và xử lý lỗi rõ ràng.

### 7.6. Chấp nhận ép kiểu hoặc nhiều lớp decode ngoài dự kiến

Giá trị chuỗi rỗng có thể bị ép thành số 0, query trùng key có thể bị parse thành mảng, hoặc dữ liệu percent-encoded có thể bị decode ở nhiều tầng. Hãy xác định một hợp đồng canonical rõ ràng và validate trên giá trị mà nghiệp vụ **thực sự dùng**.

### 7.7. Từ chối chuỗi không mong muốn nhưng quên quyền truy cập

`ticketId` đúng UUID vẫn có thể là ID của người khác. Validation định dạng ID không thay authorization. Trong các thao tác update, cần ràng buộc quyền trên bản ghi hoặc dùng query điều kiện dựa vào tenant/user đã xác minh; tránh chỉ kiểm tra sự tồn tại của bản ghi.

### 7.8. Đưa lỗi validation quá chi tiết ra response/log

Trả stack trace, câu SQL, thông tin cấu trúc database hoặc các trường bí mật trong lỗi có thể làm lộ thông tin. Thông báo lỗi nên đủ để client sửa input: field, loại lỗi, giới hạn được công bố. Chú ý dữ liệu nhạy cảm như mật khẩu, access token, thông tin tài chính và nội dung cá nhân trong log.

## 8. Thiết kế test cho server-side validation

Kiểm thử cần gửi HTTP request **trực tiếp**, không phụ thuộc form UI. Một bộ test tốt bao gồm cả dữ liệu hợp lệ và các trường hợp biên.

| Nhóm test | Request minh họa | Hành vi mong đợi |
|---|---|---|
| Hợp lệ | Body đúng schema, giá trị trong giới hạn | Thành công và chỉ tạo/sửa các field được phép. |
| Thiếu field | Bỏ `subject` bắt buộc | Trả lỗi có kiểm soát, không ghi dữ liệu. |
| Sai kiểu | `subject: 123`, `category: null` | Từ chối đúng field, không ép kiểu ngầm. |
| Chuỗi rỗng | `subject: "   "` sau trim | Bị từ chối nếu tiêu đề bắt buộc không rỗng. |
| Giá trị biên | Độ dài đúng 120 và 121; số ở min/max | Đúng ngưỡng thì chấp nhận; vượt ngưỡng thì từ chối. |
| Enum không hợp lệ | `category: "superadmin"` | Bị từ chối. |
| Field thừa | Thêm `tenantId`, `status`, `role` | Không thay đổi dữ liệu server quản lý. |
| Cấu trúc bất ngờ | Mảng thay object; object lồng sâu; array quá dài | Lỗi nhất quán, giới hạn tài nguyên có hiệu lực. |
| Key trùng | Hai giá trị cùng tên trong form hoặc JSON | Hành vi theo chính sách parser, không có khác biệt giữa các tầng. |
| Sai media type | `text/plain` gửi vào API chỉ nhận JSON | Từ chối hợp đồng media type. |
| Dữ liệu giống cú pháp SQL | Dấu nháy, dấu chấm phẩy, từ khóa trong tiêu đề | Được xem như dữ liệu khi hợp lệ; không thay đổi câu SQL. |
| Dữ liệu giống HTML | `<b>Xin chào</b>` trong mô tả | Lưu đúng theo chính sách; render không gây script ngoài ý muốn. |
| Quyền hạn | Cố đặt `createdBy` người khác; gọi endpoint không có quyền | Không thay đổi tài nguyên trái phép, phản hồi 401/403 thích hợp. |
| Giới hạn tải | Body hoặc upload quá lớn | Lỗi có kiểm soát, không cạn tài nguyên. |
| Bất biến nghiệp vụ | Thời gian kết thúc trước bắt đầu; số lượng vượt tồn kho | Không tạo trạng thái nghiệp vụ sai. |

**Đừng chỉ kiểm tra mã HTTP.** Nếu API trả `400` nhưng đã cập nhật bản ghi trước khi validate, lỗi vẫn tồn tại. Sau mỗi ca sai đầu vào, kiểm tra database, các sự kiện đã phát, log cần thiết và các tác động phụ khác. Khi có transaction, cần kiểm thử rollback và cạnh tranh trong các ràng buộc cần tính nhất quán cao.

### Ví dụ kiểm thử hợp đồng input

Giả sử endpoint tạo ticket như mục 6. Các trường hợp sau phải bị từ chối:

```json
{"subject": 123, "message": "Yêu cầu hỗ trợ", "category": "general"}
```

```json
{"subject": "Hỗ trợ", "message": "Vui lòng liên hệ", "category": "general", "status": "resolved"}
```

```json
{"subject": "   ", "message": "Vui lòng liên hệ", "category": "general"}
```

Trường hợp có dấu nháy trong nội dung, nếu vẫn đạt điều kiện schema, **không nhất thiết phải bị từ chối**. Giá trị được lưu bằng SQL parameterized query và được escape đúng cách khi hiển thị về sau.

## 9. Bài thực hành phân tích một API

Hệ thống bán hàng nhận request:

```http
POST /api/checkout HTTP/1.1
Content-Type: application/json

{
  "cartItems": [
    { "productId": "p-100", "quantity": 2 }
  ],
  "addressId": "addr-200",
  "discountCode": "SAVE10",
  "totalAmount": 1,
  "paymentStatus": "paid",
  "customerId": "user-other"
}
```

Giả định nghiệp vụ cho phép người mua chọn hàng trong giỏ, địa chỉ nhận hàng và mã giảm giá; các trường còn lại phải do server quyết định.

**Câu hỏi:**

1. Field nào thuộc schema đầu vào hợp lệ và field nào cần loại khỏi hợp đồng?
2. Những validation kiểu/ràng buộc nào áp dụng cho `cartItems`, `quantity`, `addressId`?
3. Server phải kiểm tra quyền sử dụng `addressId` như thế nào?
4. `totalAmount` và `paymentStatus` phải được xác định ở đâu?
5. Khi truy vấn sản phẩm bằng `productId`, kiểm soát injection nào cần áp dụng?
6. Nếu `discountCode` chứa dấu nháy đơn, phản ứng đúng là từ chối hay dùng API SQL phù hợp?

**Gợi ý xử lý:** chỉ nhận `cartItems`, `addressId` và `discountCode` theo schema; kiểm tra tồn tại sản phẩm, số lượng và quyền trên địa chỉ; tính số tiền dựa trên giá, khuyến mại và trạng thái hàng hóa do server nắm giữ; xác định thanh toán từ trạng thái giao dịch đã được xác minh với dịch vụ thanh toán; dùng query tham số hóa. Dấu nháy trong mã giảm giá chỉ bị từ chối khi **quy tắc miền dữ liệu** thực sự không cho phép, không phải vì nó “trông giống SQL”.

## 10. Checklist trước khi đưa endpoint vào sử dụng

- [ ] Mọi đầu vào bên ngoài đều có hợp đồng server rõ ràng: body, query, path, header, cookie, file, webhook hoặc message.
- [ ] Có giới hạn tài nguyên trước/trong parse: byte, độ sâu, số phần tử, thời gian và số file.
- [ ] Chỉ chấp nhận format/media type cần thiết; parser được cấu hình nhất quán cho key trùng và cấu trúc lồng.
- [ ] Schema kiểm tra runtime: field được phép, kiểu, tính bắt buộc, độ dài, giá trị biên và enum.
- [ ] Normalization có quy tắc nghiệp vụ rõ; không tự decode lặp hoặc tự xóa ký tự để “chống injection”.
- [ ] Kiểm tra mối quan hệ giữa các field và ràng buộc nghiệp vụ ở thời điểm phù hợp.
- [ ] Danh tính và quyền truy cập được xác minh từ cơ chế phía server, không từ field client tự khai.
- [ ] Không copy toàn bộ body vào model hoặc query; chỉ sử dụng dữ liệu đã kiểm tra cần thiết.
- [ ] Từng sink SQL/NoSQL, shell, LDAP/XPath, template, HTML và prompt có biện pháp phòng vệ theo ngữ cảnh.
- [ ] Lỗi rõ ràng, tránh lộ thông tin nội bộ hoặc log dữ liệu nhạy cảm.
- [ ] Test có request trực tiếp, trường hợp biên, field thừa, key trùng, dữ liệu giống cú pháp thực thi và kiểm tra side effect.

## Kết luận

Server-side validation là **hợp đồng bắt buộc ở phía máy chủ** với dữ liệu đi qua ranh giới tin cậy. Nó xác định kiểu dữ liệu, cấu trúc, miền giá trị và tính hợp lệ của thao tác, đồng thời giúp ngăn sai lệch nghiệp vụ và mass assignment. Để phòng chống injection, hãy kết hợp validation với **tham số hóa, API an toàn và output encoding theo ngữ cảnh** ở mọi điểm dữ liệu có thể trở thành truy vấn, lệnh, template, HTML hoặc chỉ thị cho một hệ thống khác.
