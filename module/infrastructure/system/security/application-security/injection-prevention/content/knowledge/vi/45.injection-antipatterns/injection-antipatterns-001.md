# Chỉ validate ở client: anti-pattern bỏ trống ranh giới tin cậy của máy chủ

Một giao diện có thể đặt thuộc tính **required**, giới hạn độ dài bằng JavaScript, kiểm tra email bằng regex, ẩn nút khi người dùng thiếu quyền và hiển thị lỗi trước khi gửi biểu mẫu. Những biện pháp này có ích cho trải nghiệm người dùng, nhưng **không tạo thành cơ chế bảo vệ tài nguyên phía máy chủ**. Khi hệ thống chỉ kiểm tra ở browser hoặc ứng dụng mobile, server có thể nhận dữ liệu chưa được kiểm tra qua HTTP, WebSocket, API client, integration, queue hoặc một client phiên bản cũ. Nếu server đưa dữ liệu ấy vào SQL, NoSQL, lệnh hệ điều hành, template, HTML, XPath, LDAP hoặc một công cụ AI, hậu quả có thể là injection, vượt quyền, dữ liệu sai lệch và mất tính toàn vẹn.

**Anti-pattern “Chỉ validate ở client”** xuất hiện khi đội phát triển xem một điều kiện chạy ở phía người dùng là **điểm kiểm soát bảo mật cuối cùng**, ví dụ “form không cho nhập ký tự lạ nên database sẽ luôn nhận tên an toàn”, “nút admin đã bị ẩn nên endpoint không cần kiểm quyền”, hoặc “React đã validate file rồi nên backend cứ ghi file”.

Bài thuộc chương **Anti-pattern** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi, với các bề mặt SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trọng tâm ở đây là **vì sao client-side validation không phải trust boundary**, cách thiết kế validation ở server và cách kiểm chứng rằng bảo vệ không phụ thuộc vào UI.

> **Nguyên tắc cốt lõi:** Mọi dữ liệu tới server phải được coi là chưa tin cậy **bất kể client có hiển thị lỗi, gọi validator, ký tên biến “validated”, hay khóa nút gửi hay không**. Client validation phục vụ UX; server validation thực thi hợp đồng dữ liệu; authorization quyết định quyền; safe APIs ngăn data trở thành cú pháp.

Các ví dụ sử dụng endpoint, người dùng và dữ liệu giả trong môi trường kiểm thử có quyền. Chúng minh họa khác biệt về trust boundary, không yêu cầu thử vượt quyền hoặc gửi yêu cầu đến hệ thống của người khác.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **trust boundary** giữa trình duyệt/mobile/desktop client với server và downstream services.
- Phân biệt **client-side validation**, **server-side validation**, **normalization**, **authorization**, **business invariants** và **safe sink handling**.
- Nhận ra các dấu hiệu chống mẫu: API nhận giá trị vì form “đã kiểm tra”; backend dùng phép kiểm sơ sài; client gửi trường “isAdmin”, “validated” hoặc “tenantId” và server tin theo.
- Hiểu vì sao HTML constraints, UI component validation, JavaScript/TypeScript types, browser event handlers và disabled buttons không phải security controls.
- Thiết kế request schema, type/range/length/enum/structure checks ở server, cùng canonicalization theo contract.
- Áp dụng prepared statements/parameter binding, NoSQL query builder, process argument arrays và contextual output encoding **độc lập** với input validation.
- Phân biệt kiểm tra **hợp lệ về định dạng** với kiểm tra **caller có quyền thực hiện hành động**.
- Xác định validation cần lặp ở đâu giữa API gateway, service, queue consumer, worker và database.
- Xử lý JSON, multipart/file uploads, headers, URL paths, cookies, WebSocket messages, GraphQL mutations và data từ partner theo cùng nguyên tắc.
- Viết các ví dụ an toàn bằng JavaScript/TypeScript và Python, nhận ra anti-pattern ở code review.
- Thiết kế test đi trực tiếp tới server mà không phụ thuộc browser, với assertions về **không có side effects ngoài quyền**.
- Tránh validation bypass do parser mismatch, Unicode normalization, implicit type conversion, duplicate keys, partial updates và race conditions.
- Xây checklist triển khai, ma trận kiểm thử, kế hoạch sửa hệ thống legacy và các thước đo giám sát.
- Trình bày trade-off giữa UX, backward compatibility, performance và bảo mật mà không chuyển trách nhiệm bảo vệ sang client.

## 2. Client validation là gì, và giá trị thực sự của nó

### 2.1. Vai trò đúng: phản hồi sớm cho người dùng

Client-side validation thường thực hiện:

- Báo một trường bắt buộc chưa có.
- Nhắc mật khẩu chưa đạt chính sách hiển thị.
- Giới hạn chiều dài để người dùng ít phải nhập lại.
- Gợi ý định dạng ngày, email, số điện thoại hoặc mã bưu chính.
- Tô sáng số lượng nằm ngoài khoảng cho phép.
- Chặn file quá lớn trước khi upload nhằm tiết kiệm băng thông.
- Giúp người dùng điền thông tin qua keyboard/assistive technology.
- Giảm request không hợp lệ thường gặp và tăng tính thuận tiện.

Những tính năng này **có ích và nên được giữ lại**. Anti-pattern không phải là “dùng JavaScript để validate”; anti-pattern là **server ngừng tự bảo vệ vì tin rằng client đã làm hộ**.

### 2.2. Một biểu mẫu hợp lý

~~~html
<form id="profile-form">
  <label for="display-name">Tên hiển thị</label>
  <input
    id="display-name"
    name="displayName"
    type="text"
    required
    maxlength="80"
  />
  <button type="submit">Lưu</button>
</form>
~~~

Thuộc tính **required** và **maxlength** giúp browser ngăn nhiều lỗi nhập liệu thông thường. Nhưng **HTTP endpoint** nhận request vẫn tồn tại độc lập với giao diện. Một non-browser client, integration hoặc mã frontend bị lỗi có thể gửi request không đúng constraint mà không đi qua form.

### 2.3. Các giả định không đúng

| Giả định | Vấn đề | Điều phải làm ở server |
| --- | --- | --- |
| “maxlength=80 nên API chỉ nhận tối đa 80 ký tự” | Client có thể gửi body lớn hơn | Kiểm tra kích thước request, độ dài và tài nguyên |
| “Input type=number nên chỉ có số” | JSON/HTTP có thể truyền string/object/null | Runtime type/range checks |
| “Dropdown chỉ có 3 trạng thái” | Caller có thể gửi enum ngoài danh sách | Server-side enum allowlist |
| “Nút disabled nên action không thể xảy ra” | Endpoint vẫn có thể được gọi | Authentication, authorization và state checks |
| “Readonly field không đổi được” | HTTP payload có thể bị tạo khác | Server quyết định owner/price/role |
| “TypeScript interface đã đảm bảo type” | Types không tồn tại ở runtime request | Parse/schema validation runtime |
| “Frontend sanitize HTML” | Các clients khác có thể không sanitize | Output encoding/sanitization đúng sink |
| “Validator chỉ nằm ở SDK” | Caller có thể gọi API không qua SDK | API boundary validation bắt buộc |
| “Frontend đã lọc file extension” | Uploaded bytes không theo filename | Server sniff/parse/quota/sandbox |

### 2.4. Client có thể thay đổi, không cần giả định kẻ tấn công cao siêu

Ngay cả trong môi trường không có attacker:
- Một mobile app phiên bản cũ dùng schema lỗi thời.
- Partner integration gửi thêm field ngoài đặc tả.
- Frontend crash trước khi chạy validator.
- Browser extension, accessibility tool hoặc automation thay form behavior.
- Network retry gửi payload đã lưu.
- Một worker phát lại message từ queue.
- Người dùng import CSV tạo dữ liệu không đi qua form.
- Backend service khác gọi nội bộ bằng SDK không có cùng validator.

**Server-side validation còn là biện pháp bảo vệ dữ liệu khỏi lỗi tích hợp**, không chỉ tấn công cố ý.

## 3. Trust boundary: ai kiểm soát bytes và ai ra quyết định

### 3.1. Sơ đồ anti-pattern

~~~mermaid
flowchart LR
  U["Người dùng / external actor"] --> C["Client UI"]
  C --> V["Client-side checks"]
  V --> API["Backend endpoint"]
  X["Direct API / stale SDK / queue producer"] --> API
  API --> DB["SQL / NoSQL / tool sink"]
  style V fill:#fee2e2,stroke:#b91c1c
~~~

Sơ đồ cho thấy **một đường vào API không đi qua client validator**. Backend có thể nhận request từ nhiều nguồn, bất kể ứng dụng chính có đẹp và hạn chế nhập liệu đến đâu.

### 3.2. Sơ đồ kiểm soát đúng

~~~mermaid
flowchart LR
  A["Browser / Mobile / Partner / Direct API"] --> B["Edge limits + authn"]
  B --> C["Parse transport"]
  C --> D["Runtime schema validation"]
  D --> E["Normalize per contract"]
  E --> F["Authenticate + authorize"]
  F --> G["Business invariant checks"]
  G --> H["Trusted query / tool construction"]
  H --> I["Least-privilege execution"]
  I --> J["Encode output for consumer"]
  L["Client UX validation"] -.-> A
  K["Audit + resource budgets"] -.-> C
  K -.-> I
~~~

Đây là **sơ đồ trách nhiệm**, không nhất thiết áp một thứ tự cứng cho mọi middleware. Ví dụ request body có thể bị giới hạn bytes trước authentication, authentication có thể chạy trước khi parse JSON lớn; authorization của tài nguyên thường cần identifier đã được parse và kiểm tra shape. Điều quan trọng là **mọi hành động quan trọng đều đi qua đúng các điều kiện bắt buộc trước side effect**.

### 3.3. Dữ liệu không tự trở thành trusted sau một bước parse

~~~text
Raw HTTP body
  -> JSON.parse
  -> JavaScript object
  -> validation
  -> DTO mapping
  -> authorization
  -> parameterized query
~~~

Sau **JSON.parse**, object vẫn là untrusted input. Sau validation, nó có thể được coi là **hợp lệ theo một schema**, nhưng chưa tự được cấp quyền truy tenant khác hay trở thành SQL source đáng tin.

### 3.4. Giá trị từ DB, queue và tool result cũng cần xét nguồn

Một request đã qua server validation có thể được lưu, sau đó queue worker đọc lại. Nếu validation rules thay đổi, dữ liệu cũ có thể vi phạm invariants hiện tại. Ngoài ra, một database cũng có thể lưu user-generated data từ migration, partner hoặc legacy path.

Vì vậy, ở **mỗi trust boundary hoặc interpreter sink**, service phải xác minh những assumptions cần thiết trước khi sử dụng; không dựa vào việc “ở đâu đó đã từng validate”.

### 3.5. Không có client nào là điểm kết thúc bảo mật của server

Điều này đúng với:
- Web browser và SPA.
- Native mobile app, kể cả build ký số.
- Electron/desktop client.
- GraphQL explorer hoặc SDK.
- API key client.
- Partner integration.
- Internal admin panel.
- CLI/script automation.
- LLM agent có tool gọi API.

Với app đã biên dịch, thiết bị người dùng vẫn có thể bị sửa, request có thể đi qua proxy hợp pháp để debug hoặc API có thể được gọi bằng client khác. **TLS bảo vệ kênh truyền, không chứng minh business input đã được validate đúng.**

## 4. Phân biệt năm lớp kiểm soát không thể thay thế cho nhau

### 4.1. Client-side UX validation

Hỏi: “Người dùng có điền đúng form mong đợi và được phản hồi sớm không?”

Ví dụ: trường “quantity” hiển thị cảnh báo nếu để trống. Đây là trải nghiệm, **không phải căn cứ duy nhất để ghi đơn hàng**.

### 4.2. Server-side schema validation

Hỏi: “Input nhận được có đúng loại, cấu trúc, giới hạn, enum và format theo API contract không?”

Ví dụ: quantity là số nguyên thực, trong phạm vi 1–100; không chấp nhận object, null hoặc string nếu contract không cho phép coercion. Việc schema pass không chứng minh một user được mua 100 sản phẩm.

### 4.3. Business invariant validation

Hỏi: “Giá trị hợp lệ về mặt cú pháp có phù hợp quy tắc và trạng thái hiện tại không?”

Ví dụ: số lượng đặt mua không vượt tồn kho khả dụng; đơn hàng không thể chuyển từ trạng thái cancelled sang shipped khi workflow không cho phép. Những quy tắc này cần được kiểm tra trong transaction/điều kiện cập nhật phù hợp để chống race condition.

### 4.4. Authorization

Hỏi: “Authenticated actor này có quyền thực hiện action trên resource/tenant cụ thể không?”

Ví dụ: productId hợp lệ nhưng product thuộc tenant khác. Server phải kiểm owner/permissions; một hidden input **tenantId** do client gửi không được tự xác định quyền.

### 4.5. Safe interpreter/sink handling

Hỏi: “Dữ liệu có bị diễn giải thành SQL/NoSQL operator, shell command, HTML/JS, template source hoặc tool instruction không?”

Ví dụ: username đã validate độ dài vẫn phải được **bind** vào SQL parameter; giá trị displayName vẫn phải được **output-encode** khi hiển thị trong HTML context. Không có một validator duy nhất thay được parameterization, authorization và output encoding.

### 4.6. Bảng lựa chọn lớp kiểm soát

| Mục tiêu | Lớp phù hợp | Anti-pattern |
| --- | --- | --- |
| Form không để trống | Client UX + server required check | Chỉ dùng HTML required |
| Numeric range | Server typed schema + business policy | Chỉ dùng input min/max |
| User-owned record | Server authorization | Chỉ ẩn nút Edit |
| SQL values | Parameterized query | Regex chặn dấu nháy |
| Dynamic SQL identifier | Server-side allowlist/query builder | Gửi raw column name từ client |
| NoSQL filters | Typed server-built query | Truyền trực tiếp req.body.filter |
| OS process | Fixed executable + args array + path policy | Client lọc ký tự shell |
| Rich HTML | Sanitizer phù hợp + output sinks an toàn | Frontend sanitize một lần rồi server tin |
| LLM tool action | Server-side tool schema/capability gate | UI “model có quyền” do client tự chọn |
| Data race | Transaction, constraints, optimistic concurrency | Client check stock một lần |

## 5. Vì sao người dùng có thể vượt client-only validation

### 5.1. HTTP API tồn tại độc lập với form

Một frontend có thể kiểm tra:

~~~javascript
function validateQuantity(value) {
  return Number.isInteger(value) && value >= 1 && value <= 100;
}
~~~

Nhưng nếu backend nhận dữ liệu như sau:

~~~javascript
// KHÔNG AN TOÀN NẾU CHỈ DỰA VÀO VALIDATOR Ở FRONTEND
app.post("/orders", async (req, res) => {
  const quantity = req.body.quantity;
  await orderService.create({ quantity });
  res.sendStatus(201);
});
~~~

thì endpoint không chứng minh quantity hợp lệ. Client chính có thể gọi validator, còn API backend thì không.

### 5.2. Một yêu cầu thử nghiệm không cần UI

Trong **môi trường test do bạn sở hữu**, có thể kiểm tra bằng một HTTP request vô hại:

~~~http
POST /orders HTTP/1.1
Content-Type: application/json

{"quantity":"not-an-integer"}
~~~

**Kết quả đúng:** Server trả lỗi đầu vào (ví dụ 400/422 theo contract), không ghi record, không gửi job và không thực hiện truy vấn/lệnh ngoài ý định.

**Kết quả sai:** Backend cố convert mù, ghi dữ liệu lỗi, ném stack ra client hoặc đẩy value chưa validate tới downstream sink.

### 5.3. Hidden/disabled/readonly không giới hạn API

~~~html
<input type="hidden" name="tenantId" value="tenant-A">
<input type="text" name="price" value="100" readonly>
<button disabled>Delete account</button>
~~~

Những thuộc tính này là **hành vi UI**, không là phép xác thực của server. **tenantId** phải được lấy từ authenticated context hoặc được authorize độc lập, giá tiền cần tính từ giá lưu phía server và quyền xóa account cần được enforce bởi backend.

### 5.4. Mobile app và SDK đã ký không làm dữ liệu đáng tin

Một native app có integrity checks vẫn có thể bị lỗi, bị cũ version hoặc được thay bằng client khác. Request signing/application attestation có thể thêm một lớp xác thực client theo threat model, nhưng **không thay schema/business validation hoặc per-resource authorization**.

### 5.5. CORS không thay xác thực hoặc validation

CORS là cơ chế browser giới hạn cách JavaScript ở origin khác đọc/gửi một số requests; nó **không ngăn mọi HTTP clients gửi request** và không cấp phép nghiệp vụ. Một endpoint có CORS chặt vẫn phải authenticate, authorize, validate và dùng safe sink APIs.

### 5.6. CSRF protection không thay schema validation

CSRF controls như anti-CSRF token hoặc SameSite cookies bảo vệ một lớp khác: ngăn một website khác thúc browser gửi action có credentials. Chúng **không kiểm tra payload hợp lệ hoặc quyền truy resource**; cần phối hợp nhưng không đánh đồng.

## 6. Thiết kế validation phía server theo API contract

### 6.1. Bắt đầu từ schema của request

Ví dụ một request tạo đơn hàng:

~~~json
{
  "productId": "prod-42",
  "quantity": 2,
  "note": "Giao trong giờ hành chính"
}
~~~

Server phải định nghĩa:

| Field | Type | Giới hạn minh họa | Nguồn dữ liệu |
| --- | --- | --- | --- |
| productId | String | Định danh tối đa 64 ký tự | Client đề xuất, server authorize |
| quantity | Integer | 1–100 | Client nhập, server validate/inventory check |
| note | Unicode text | Tối đa 500 ký tự | Client nhập, server encode ở output sink |
| tenantId | Không thuộc request | Theo authenticated actor | **Server** |
| price | Không thuộc request | Pricing/catalog hiện hành | **Server** |
| status | Không thuộc request | Created/pending workflow | **Server** |
| approved | Không thuộc request | Theo authorization/business policy | **Server** |

Các giới hạn là ví dụ; domain thực tế phải chọn type/format/range phù hợp.

### 6.2. Allowlist cấu trúc thay vì blacklist ký tự

Một schema phù hợp xác định required/optional fields, unknown-field policy, primitive types, nested objects, enums, ranges, string lengths, array sizes, max depth, relationships và API version.

Không dùng một regex “ký tự nguy hiểm” làm bảo vệ cuối cùng. Dấu nháy, dấu gạch chéo hoặc Unicode có thể là input hợp lệ; **tham số hóa SQL**, **safe DOM API** và **authorization** vẫn bắt buộc ở các sink tương ứng.

### 6.3. Fail closed nhưng trả lỗi để người dùng sửa

Server nên:
- Reject trước side effects.
- Trả status 400/422 hoặc mã phù hợp contract.
- Có error code và field path hữu ích.
- Không public stack, SQL, credentials.
- Không log body chứa secrets/PII.
- Giới hạn size/rate/time.
- Không tự coercion ngầm nếu contract không cho phép.

Frontend có thể map lỗi server vào form. Không dùng flag validated=true do client tự gửi để chứng minh API request an toàn.

### 6.4. Strict types và numeric coercion

JSON phân biệt **number**, **string**, **boolean**, **null**, **array** và **object**. Nếu API yêu cầu integer, string "2" phải được reject hoặc convert có chủ đích theo schema.

~~~javascript
// KHÔNG NÊN dùng truthiness:
if (req.body.quantity) {
  await createOrder(req.body.quantity);
}
~~~

Test cả **true**, **"0"**, **[]**, **{}**, **1.5**, **null**, số âm, số quá lớn và overflow/precision issue. Không coi truthiness là type validation.

### 6.5. Unicode length có nhiều nghĩa

JavaScript string.length đếm UTF-16 code units; Python len(str) thường đếm Unicode code points, còn grapheme clusters tương ứng các ký tự người dùng cảm nhận. Một emoji hoặc combining marks có thể cho độ dài khác nhau.

Nếu API nói “tối đa 80 ký tự”, hãy định nghĩa byte length, code point length hay grapheme count. Client có thể đồng bộ vì UX nhưng **server là nguồn quyết định**; body byte cap nên đặt trước parse.

### 6.6. Trường policy-controlled không phải user-editable

Các trường **ownerId**, **tenantId**, **price**, **role**, **isAdmin**, **approved** hoặc **workflowState** không tự được tin chỉ vì có type hợp lệ. Chúng phải đến từ server-owned context hoặc endpoint có per-action authorization riêng.

### 6.7. Phiên bản API và client cũ

Backend cần schema theo version/deprecation chính thức. Một mobile app cũ hoặc partner API có thể gửi v1 sau khi frontend chính chuyển v2; không dùng unrestricted fallback route cho request ngoài spec để tránh lỗi integration.

## 7. Node.js/Express: chuyển client-only check sang server policy

### 7.1. Sai: backend nhận raw body

~~~javascript
// Anti-pattern: backend không có runtime schema và authz.
app.post("/orders", async (req, res) => {
  const item = await database.order.create({
    data: req.body
  });
  res.json(item);
});
~~~

Frontend có thể validate quantity và ẩn ownerId/price, nhưng caller khác vẫn có thể gửi các trường ấy. Đây có nguy cơ **mass assignment**: client chọn entity fields mà server phải tự quản lý.

### 7.2. Đúng: schema, authorization và explicit mapping

Ví dụ Express + Zod. Các helpers **requireAuth**, **authorizeProduct** và **ordersRepo** là abstractions giả định; production phải hiện thực.

~~~javascript
import express from "express";
import { z } from "zod";

const app = express();
app.use(express.json({ limit: "32kb", strict: true }));

const CreateOrderSchema = z.object({
  productId: z.string().min(1).max(64),
  quantity: z.number().int().min(1).max(100),
  note: z.string().max(500).optional()
}).strict();

app.post("/orders", requireAuth, async (req, res, next) => {
  const result = CreateOrderSchema.safeParse(req.body);
  if (!result.success) {
    return res.status(422).json({
      code: "INVALID_ORDER",
      fields: result.error.issues.map(issue => issue.path)
    });
  }

  try {
    const actor = res.locals.authenticatedActor;

    const product = await authorizeProduct(
      actor,
      result.data.productId
    );
    if (!product) {
      return res.status(404).json({ code: "NOT_FOUND" });
    }

    const order = await ordersRepo.createChecked({
      actorId: actor.id,
      tenantId: actor.tenantId,
      productId: product.id,
      quantity: result.data.quantity,
      note: result.data.note ?? ""
    });

    return res.status(201).json({
      id: order.id,
      status: order.status
    });
  } catch (err) {
    return next(err);
  }
});
~~~

**Điều kiện để an toàn:**
- Auth middleware xác minh identity; không lấy actor từ raw body.
- Authorization kiểm resource/tenant scope; không chỉ kiểm productId tồn tại.
- Repository dùng transaction, business invariants và prepared DB APIs.
- Không có đường client tự ghi price/role/owner/status.
- Có global error handler không public stack/secrets.
- Body size và Content-Type parsers được cấu hình đúng.
- Schema strict từ chối unknown fields; nếu dự án chọn strip thì cũng không pass-through raw body.

### 7.3. Anti-pattern field validated=true

~~~javascript
// KHÔNG NÊN:
if (req.body.validated === true) {
  await ordersRepo.create(req.body);
}
~~~

Caller tự cung cấp flag ấy; nó không chứng minh quá trình validation. Một chữ ký do client tự tạo cũng không đáng tin nếu signing key nằm ở client.

### 7.4. Parse xong phải sử dụng dữ liệu đã parse

~~~javascript
// Sai:
const parsed = CreateOrderSchema.safeParse(req.body);
if (!parsed.success) throw new Error("Invalid order");
await ordersRepo.create(req.body); // Vẫn dùng raw payload.
~~~

Đúng: map từ **parsed.data** và server-owned fields sang domain service. Validator boolean-only không tự loại unknown fields; phải có chính sách rõ.

### 7.5. Logging khi reject payload

~~~javascript
// KHÔNG NÊN:
logger.warn({ body: req.body }, "Validation failed");

// Tốt hơn:
logger.warn({
  eventType: "request.validation.denied",
  route: "POST /orders",
  errorCode: "INVALID_ORDER",
  issuePaths: parsed.error.issues.map(i => i.path.join(".")),
  requestId: res.locals.requestId
}, "Invalid request");
~~~

Đoạn logging thứ hai minh họa **nhánh parsed thất bại**; trong route production phải đặt nó trong nhánh failure để parsed.error tồn tại. Giới hạn dynamic issue paths/metric cardinality, không ghi giá trị thô chứa PII.

## 8. Python/FastAPI: Pydantic ở server nhưng business policy ở service

### 8.1. Dùng runtime schema chặt

~~~python
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt

app = FastAPI()

class CreateOrderBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_id: str = Field(min_length=1, max_length=64)
    quantity: StrictInt = Field(ge=1, le=100)
    note: str | None = Field(default=None, max_length=500)


async def authenticated_actor():
    # Production phải xác minh request identity thật.
    raise NotImplementedError


@app.post("/orders", status_code=201)
async def create_order(
    body: CreateOrderBody,
    actor=Depends(authenticated_actor)
):
    product = await authorize_product(actor, body.product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Not found")

    order = await order_repo.create_checked(
        actor_id=actor.id,
        tenant_id=actor.tenant_id,
        product_id=product.id,
        quantity=body.quantity,
        note=body.note or ""
    )
    return {"id": order.id, "status": order.status}
~~~

Đây là **architecture sketch**: authentication, authorize_product và repository phải được hiện thực. Pydantic bảo vệ shape/type/range nếu cấu hình và chạy đúng, **không tự xác minh quyền hay transaction invariants**. FastAPI thường trả 422 với validation errors, nhưng public error handling phải theo contract/version của service.

### 8.2. Python bool và int

Trong Python, **bool** là subclass của **int**. Cách kiểm **isinstance(True, int)** trả True; một schema strict (như StrictInt trong Pydantic v2 theo semantics tương ứng) giúp tránh nhận boolean thay quantity.

Các giá trị từ JSON body, query string và form input có kiểu khác nhau. Không dùng một validator giả định value đã là integer nếu framework thực tế gửi string.

### 8.3. Validation không thay parameterized query

Ngay cả body.product_id hợp lệ vẫn không được ghép vào SQL source:

~~~python
# KHÔNG NÊN:
sql = (
    "SELECT * FROM products WHERE product_id = '"
    + body.product_id + "'"
)
~~~

Dùng parameterized query hoặc ORM expression API. Bảo vệ SQL dựa trên việc dữ liệu **không trở thành SQL syntax**, chứ không phải chặn một vài ký tự.

### 8.4. Validation không ngăn race condition

Server có thể check stock=1, rồi hai requests đồng thời mua mỗi request 1. Cả hai payload đều đúng schema, nhưng nếu ứng dụng đọc rồi ghi không có transaction/conditional update, stock có thể âm hoặc bán quá.

Biện pháp: transaction/isolation phù hợp, conditional update với stock guard, constraints, optimistic concurrency hoặc locking. Client không thể thay server-side concurrency control.

## 9. Java/Spring: Bean Validation là entry check, không thay authority

### 9.1. DTO và @Valid

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;

public record CreateOrderRequest(
    @NotBlank @Size(max = 64) String productId,
    @NotNull @Min(1) @Max(100) Integer quantity,
    @Size(max = 500) String note
) {}

@RestController
@RequestMapping("/orders")
public class OrderController {
    private final OrderService service;

    @PostMapping
    public ResponseEntity<OrderResponse> create(
        @Valid @RequestBody CreateOrderRequest request,
        Authentication authentication
    ) {
        OrderResponse created =
            service.createAuthorized(authentication, request);
        return ResponseEntity.status(201).body(created);
    }
}
~~~

Đây là ví dụ minh họa phần interface: production cần constructor injection, imports/framework wiring, authentication/authorization, error handler và repository đúng cách. Bean Validation provider phải được cấu hình; Jackson unknown-field policies cần xem riêng.

### 9.2. Không nhận JPA Entity trực tiếp làm API contract

~~~java
// KHÔNG NÊN nếu OrderEntity còn chứa role/price/owner/status:
@PostMapping
public OrderEntity save(@RequestBody OrderEntity body) {
    return repository.save(body);
}
~~~

Thay bằng request DTO tách entity, validation, authorization rồi explicit mapping. Đặc biệt trong PATCH, phải phân biệt **field absent**, **field null** và **field được set**, không cho phép client ghi giá trị quản trị ngoài policy.

### 9.3. Bean Validation không tự kiểm nested graph

Nested DTO/collections cần khai báo/áp dụng validation thích hợp. Một annotation ở top-level không đảm bảo mọi cấu trúc lồng sâu, object depth hay custom business constraints đã được kiểm tra.

### 9.4. Không trả stack traces trong validation errors

Có thể trả public error code và field names, nhưng không echo SQL/connection strings, toàn bộ request hoặc exception stack. Structured logs cần RBAC, retention và redaction, đặc biệt nếu chứa headers/tokens.

## 10. Canonicalization và parser disagreement: validate cùng ngữ nghĩa mà consumer sử dụng

### 10.1. Validation trước một bước decode không nhất thiết còn đúng sau đó

Một input có thể đi qua nhiều layer:

~~~text
Raw HTTP bytes
 -> reverse proxy
 -> URL parser / percent decoder
 -> framework route binding
 -> application normalization
 -> resource resolver / filesystem
 -> authorization
 -> final consumer
~~~

Nếu validator kiểm một biểu diễn nhưng downstream consumer dùng biểu diễn khác, input có thể **đổi ý nghĩa** sau bước kiểm. Đặc biệt, URL path, Unicode identifiers, file paths và HTML/JSON escapes có những parser semantics khác nhau.

### 10.2. Không tự decode nhiều lần để “làm sạch”

Một percent-encoded value có thể trở thành ký tự mới sau URL decode; nếu application tiếp tục decode vì nghĩ “phải giải mã hết”, route/validator và consumer có thể không thống nhất.

Quy tắc:
- Xác định **một lớp chịu trách nhiệm decode** theo giao thức.
- Validate semantic value tại boundary mà application sử dụng.
- Tránh double decode ngoài contract.
- Reject ambiguous representations nếu không thể bảo đảm nhất quán.
- Dùng canonical resource identity khi authorization.
- Không thay dữ liệu gốc theo một normalization tùy ý.

### 10.3. JSON duplicate keys

Một JSON body có thể chứa cùng tên field nhiều lần. Các parsers/libraries có thể lấy lần đầu, lần cuối hoặc reject. Nếu WAF, gateway, app và audit dùng semantics khác nhau, chúng có thể đánh giá khác nhau về quyền/giá trị.

Policy cần:
- Một JSON parser contract rõ.
- Kiểm tra duplicate keys khi threat model yêu cầu.
- Không cho gateway check một giá trị nhưng backend dùng giá trị khác.
- Test trực tiếp parser thật, không chỉ JSON object được tạo trong unit test.
- Giới hạn body bytes và object depth.

### 10.4. Unicode identifiers

Case folding, Unicode normalization và confusable characters có thể làm hai strings trông giống nhau hoặc so sánh khác nhau. Đối với tên người, địa chỉ, mô tả, không nên cấm mọi Unicode. Đối với tenant keys, permission names và resource IDs, nên dùng **canonical server-issued identifiers** hoặc strict policy theo domain.

Client validation có thể giúp thông báo trước, nhưng **server và database** phải đồng ý về equality/uniqueness; unique constraints và authorization phải nằm ở backend.

### 10.5. Path normalization

Nếu user tải file lên hoặc yêu cầu export:
- Không dùng raw filename để xác định nơi ghi privileged.
- Dùng server-generated file ID/path.
- Kiểm file size, media type, extension theo policy và content parser.
- Canonicalize/contain dưới root được phép.
- Xét traversal, symlinks, race conditions và platform-specific separators.
- Giới hạn unpacking/archive entries và processing resources.
- Không tin một JavaScript path validator đã chạy trước upload.

### 10.6. URL validation và SSRF

Một client có thể hiển thị chỉ URL https hợp lệ; server vẫn phải kiểm tra URL cuối cùng trước khi fetch:
- Scheme/host/port allowlist.
- DNS resolution và connected IP theo network policy.
- Redirect hops.
- Userinfo/encoded host/IDN semantics.
- Time, size, egress restrictions.
- Forwarded authentication headers.

Một URL đúng syntax vẫn có thể hướng vào internal service. Đây là **destination authorization và SSRF control**, không đơn thuần regex validation.

## 11. SQL/NoSQL: input validation không thay data/code separation

### 11.1. SQL input đã validate vẫn phải bind

Ngay cả một trường status chỉ cho các giá trị active/paused có thể được dùng sai nếu backend ghép raw value vào SQL source. Nên tạo query structure trusted và bind values.

~~~python
# KHÔNG NÊN:
sql = "SELECT * FROM orders WHERE status = '" + status + "'"

# NÊN (ví dụ Python sqlite3):
cursor = conn.execute(
    "SELECT order_id, status FROM orders "
    "WHERE tenant_id = ? AND status = ?",
    (authorized_tenant_id, validated_status)
)
~~~

Ở ví dụ an toàn, tenant ID phải từ authenticated authorization context; validator status không tự bảo vệ tenant isolation. Placeholder syntax tùy DB driver.

### 11.2. SQL identifiers và ORDER BY

Parameter binding thường dành cho **values**, không cho column/table names/operators. Nếu client chọn sort, map **enum → trusted column expression**:

~~~javascript
const ORDER_COLUMNS = Object.freeze({
  created: "created_at",
  status: "status"
});

function approvedSortColumn(sortKey) {
  if (
    typeof sortKey !== "string" ||
    !Object.hasOwn(ORDER_COLUMNS, sortKey)
  ) {
    throw new Error("Invalid sort field");
  }
  return ORDER_COLUMNS[sortKey];
}
~~~

Server-only mapping hạn chế structural choice; query vẫn cần tenant filter, paging/quota và bound values.

### 11.3. NoSQL: JSON object có thể trở thành query grammar

~~~javascript
// KHÔNG NÊN: raw filter từ request.
const rows = await collection.find(req.body.filter).toArray();
~~~

NoSQL driver có thể diễn giải object keys thành query operators. Một JSON parser chỉ xác nhận format, không quyết định field/operator nào được phép.

~~~javascript
const STATUSES = new Set(["active", "paused", "archived"]);

async function findOrders(collection, tenantId, status) {
  if (typeof status !== "string" || !STATUSES.has(status)) {
    throw new Error("Invalid status");
  }
  const filter = { tenantId, status };
  return collection.find(filter).limit(100).toArray();
}
~~~

Ở ví dụ này, tenantId phải trusted; status là scalar validated; query shape do server tạo.

### 11.4. Advanced filter phải có DSL/AST giới hạn

Nếu business cần bộ lọc linh hoạt, đừng cho raw SQL/NoSQL fragment. Thiết kế typed AST với field/operator allowlists, value types, max depth/nodes, compiler riêng và resource cost budget.

Ví dụ:

~~~json
{
  "field": "quantity",
  "operator": "gte",
  "value": 5
}
~~~

Server runtime validate field/operator/value combinations, rồi tự sinh đúng query structure, không đưa object này trực tiếp cho DB nếu grammar của DB khác.

### 11.5. LIKE wildcard và query cost là tầng riêng

Bound SQL value chứa **%** không làm SQL injection, nhưng ký tự wildcard có thể gây truy vấn rộng hoặc sai mục đích nếu dùng LIKE. Nếu chức năng cần literal substring search, phải escape wildcard theo DB dialect và vẫn bind; đồng thời giới hạn result size/query time.

### 11.6. Database authorization là bất biến độc lập

Một query đã parameterize có thể đọc nhầm tenant B nếu server lấy tenantId từ hidden field hoặc thiếu filter. Tách **SQL injection prevention** và **authorization** thành hai test oracles; cả hai cần đạt.

## 12. OS command, LDAP và XPath: mỗi interpreter có grammar riêng

### 12.1. OS command từ server không nên chạy qua shell string

Client chỉ cho filename “sạch” không giúp nếu backend làm:

~~~python
# KHÔNG NÊN: user_file là dữ liệu nhưng vào shell source.
command = "approved-converter --input " + user_file
# Một API shell=true xử lý command trên sẽ mở shell parser.
~~~

Hướng an toàn là fixed executable, argument array, shell disabled và program-specific option/path policy:

~~~python
import subprocess

def convert(
    approved_input_path: str,
    approved_output_path: str
):
    return subprocess.run(
        [
            "/usr/local/bin/approved-converter",
            "--input", approved_input_path,
            "--output", approved_output_path
        ],
        shell=False,
        check=True,
        timeout=10
    )
~~~

Ví dụ giả định paths đã được resolve/authorize trong sandbox; target binary có thực và được kiểm soát. **No-shell không tự loại argument/option injection hoặc path traversal**.

### 12.2. LDAP filter vs Distinguished Name

LDAP filter và LDAP DN là hai grammars khác nhau. Nếu API nhận username, server tự chọn filter structure, base DN, attributes, scope; escape username bằng helper đúng LDAP search-filter value context.

Không chấp nhận raw filter string/base DN từ client chỉ vì UI dropdown không cho sửa.

### 12.3. XPath variables

Thay:

~~~python
# KHÔNG NÊN:
expression = "//user[name='" + user_name + "']"
~~~

bằng variable binding nếu library hỗ trợ:

~~~python
matches = xml_document.xpath(
    "//user[name=$name]",
    name=user_name
)
~~~

XML document phải được parse an toàn với DTD/external entity policies, depth/bytes limits. XPath bindings không tự giải quyết XXE hoặc authorization trên result nodes.

### 12.4. Tách encoding theo sink

Không dùng một hàm “escapeDangerousCharacters” duy nhất cho shell, SQL, HTML, XPath, LDAP hay URL. Cùng một ký tự có ý nghĩa khác nhau ở mỗi grammar; chọn safe structured APIs hoặc contextual encoding đúng consumer.

## 13. XSS, HTML, templates và output encoding: input hợp lệ vẫn cần output policy

### 13.1. Frontend validation không làm một chuỗi trở thành safe HTML

Một user display name có thể chứa dấu ngoặc nhọn, ký hiệu nhỏ hơn hoặc ký tự Unicode theo business rule. Một form validator có thể cho phép chúng, và việc lưu text trong DB là hợp lệ.

Vấn đề xuất hiện khi ứng dụng đưa string vào **HTML parser** như source thay vì data.

~~~javascript
// HIỂN THỊ PLAIN TEXT: ưu tiên textContent.
function showUserComment(node, comment) {
  node.textContent = comment;
}
~~~

Không nên:

~~~javascript
function unsafeShowUserComment(node, comment) {
  node.innerHTML = comment;
}
~~~

Một backend đã validate max length không tự chứng minh comment không thể tạo HTML elements. Với rich HTML hợp pháp, dùng sanitizer đã cấu hình allowlist, version, URL policy và test DOM cuối cùng.

### 13.2. Client-side sanitizer có giới hạn

Nếu chỉ SPA chạy sanitizer:
- Mobile/partner clients có thể không chạy sanitizer.
- Batch import có thể lưu HTML trực tiếp.
- Code migration có thể ghi dữ liệu cũ chưa xử lý.
- Một service khác có thể render data vào email/PDF/CSV.
- Browser/HTML parser cuối cùng có thể khác assumptions.
- Sanitized HTML có thể được decode/concatenate sau đó.

Nên xác định **output context** tại nơi data được sử dụng; encode/sanitize ở đúng sink, không dựa vào một flag “clean=true” từ client.

### 13.3. HTML contexts khác nhau

| Output context | Cách xử lý |
| --- | --- |
| Plain HTML text | HTML text encoding hoặc DOM text API |
| Quoted HTML attribute | Attribute-safe encoding + allowlist |
| URL trong href/src | URL policy + attribute encoding |
| Inline JavaScript | Tránh raw interpolation, dùng script-safe serialization |
| CSS value | Typed CSSOM/allowlist, không raw CSS source |
| Rich HTML | Sanitizer policy cho subset hợp pháp |
| JSON response | JSON serializer và Content-Type đúng |
| CSV spreadsheet | Cell policy để không bị diễn giải thành công thức |

**Validation của data** và **encoding ở nơi tiêu thụ data** là hai việc khác nhau.

### 13.4. Stored XSS qua đường import

Một user nhập comment qua form đã validate; sau đó partner API hoặc CSV import đưa một value có markup-like text vào DB. Admin dashboard render bằng innerHTML và gặp XSS.

Root cause không chỉ “partner bỏ qua form validator”: dashboard cần **safe sink**, mọi ingestion path cần đúng schema, và authz phải đúng. Chặn một literal payload ở client không bền.

### 13.5. Server-rendered templates và SSTI

Một template engine có thể coi text là **source** nếu app dùng render-from-string. Client đã kiểm trường “email subject chỉ 100 ký tự” vẫn không ngăn một chuỗi trở thành template expression.

~~~python
# KHÔNG NÊN cho user comment:
html = template_env.from_string(user_comment).render(context)
~~~

Dùng trusted template registry/approved template ID và bind user data vào context:

~~~python
template = template_env.get_template("receipt_v1.html")
html = template.render(customer_name=user_name)
~~~

Ví dụ giả định loader templates được kiểm soát; cần autoescape theo HTML context, helpers hạn chế và per-tenant template authorization nếu có editor.

### 13.6. Prompt injection: kiểm UI text không ngăn tool action

Một chat UI có thể giới hạn prompt length và chặn vài từ, nhưng LLM agent còn nhận **retrieved documents, tool responses và model-generated arguments**. Untrusted text có thể ảnh hưởng model đề xuất tool; client-side validation không đủ.

Server tool handler cần:
- Allowlisted tool names.
- Runtime schema cho tool arguments.
- Authenticated principal và resource/tenant authorization.
- User intent/approval cho mutation hoặc export.
- File/URL/recipient restrictions.
- Least-privilege credentials và no generic secret-reader.
- Rate/CPU/output budgets, audit/idempotency.

Một prompt detector có thể tạo tín hiệu rủi ro nhưng không tự thay policy gate. Không đưa external decoded text vào privileged instruction role.

## 14. File upload, multipart, metadata và parser boundaries

### 14.1. File input accept không xác minh bytes

~~~html
<input type="file" accept=".png,.jpg,.jpeg" />
~~~

Thuộc tính **accept** giúp UI lọc loại file khi chọn, nhưng backend vẫn cần kiểm:

- Request và file byte size limits.
- Số lượng parts và filenames lengths.
- Authenticated actor và quyền upload.
- MIME type do client khai **không đủ**; cần xác minh nội dung phù hợp parser/use case.
- Image dimensions/decoder limits nếu xử lý ảnh.
- Archive decompression ratio/entries/depth.
- Filename/path canonicalization và storage ownership.
- Virus/malware scanning theo threat model, không thay mọi parser hardening.
- Metadata/EXIF, embedded scripts hoặc unsupported formats tùy pipeline.
- Output file ACL, signed URLs và downstream consumers.

### 14.2. Không tin filename từ browser

Browser có thể gửi filename chứa ký tự khác thường. Server nên sinh object key/ID; lưu original filename như **display text** nếu cần, được encode khi render và không dùng thẳng làm privileged filesystem path.

Một regex client chặn “../” không giải quyết Windows separators, symlink, encoded paths hoặc platform khác.

### 14.3. Multipart có nhiều đường đưa dữ liệu

Một file upload có thể có:
- Form fields lặp tên.
- Nhiều parts cùng field.
- Header metadata.
- Nested structures.
- File binary + JSON metadata.
- Empty files, wrong Content-Type.
- Oversized compressed payload.

Server phải xác định **parser behavior** khi duplicate fields hoặc missing parts; không suy từ browser form rằng chỉ có đúng một file.

### 14.4. Async scanning không có nghĩa đã được phép sử dụng

Một file có thể được upload vào temporary quarantine, rồi scanner/worker validate sau. Trước khi trạng thái trở thành approved, downstream renderer/export không được xử lý như trusted content.

Nếu scanner fail, timeout hoặc unsupported file type, policy phải rõ: reject/quarantine/retry an toàn; không đánh dấu clean do error.

### 14.5. HTML/SVG/XML/PDF là các parser khác nhau

Một file đúng extension vẫn có thể chứa nested content, external resources hoặc active content tùy consumer. Cần các controls theo interpreter: XML entity hardening, SVG/HTML sanitization, PDF renderer sandbox/egress, archive containment và quotas.

## 15. Authorization: hidden fields và disabled controls là dấu hiệu dễ bỏ sót

### 15.1. UI ẩn không đồng nghĩa user không có endpoint

Một app có thể:

~~~jsx
{user.isAdmin && <button>Delete account</button>}
~~~

Việc không render button cho non-admin là UX tốt; backend **DELETE /accounts/:id** vẫn phải kiểm principal, permissions, resource scope và business state.

### 15.2. IDOR/BOLA và client-only checks

Một request chứa resource ID đúng format vẫn có thể truy resource của người khác. Đây là lỗi authorization (ví dụ BOLA/IDOR), không cần input “ký tự nguy hiểm” hay SQL injection.

~~~text
Valid resource ID + unauthorized actor
 -> Must deny before returning/modifying data.
~~~

Server nên resolve resource theo authorized scope (ví dụ tenantId từ session) và không dựa vào ID/role từ client.

### 15.3. Business price/discount

Frontend có thể hiển thị price=100 và không cho sửa, nhưng server cần tính tiền từ authoritative catalog + active promotion rules. Một request có field price=1 không nên được tin dù JSON type là integer.

### 15.4. Mass assignment

Mass assignment xảy ra khi ORM/model binder gán fields từ request thẳng vào object có các trường nhạy cảm. Khắc phục bằng request DTO hẹp, explicit mapping, server-owned fields và authorization; không phải chỉ xóa các input khỏi form.

### 15.5. Client có thể giúp hiển thị quyền, backend vẫn phải kiểm

Nút bị disabled theo role giúp giảm lỗi UX. Server phải có **deny tests** cho actor thiếu quyền, actor thuộc tenant khác, role thay đổi sau khi page load và stale sessions.

## 16. GraphQL, WebSocket, gRPC và background queues

### 16.1. GraphQL SDL types không thay authorization

GraphQL schema có types, nhưng custom scalars/resolvers/business checks vẫn cần validation và authorization. Một mutation có enum hợp lệ vẫn có thể cập nhật record tenant khác.

- Kiểm resolver-level resource permissions.
- Limit query depth/complexity khi phù hợp.
- Không tin fragments/aliases là “đã qua form”.
- Rate/operation budget.
- Validate custom scalar semantics.
- Tránh mass assignment trong mutation inputs.
- Xử lý introspection/persisted queries theo threat model mà không coi disable introspection là authorization.

### 16.2. WebSocket messages không tự đi qua HTTP form validator

Một browser form validate đúng nhưng WebSocket connection sau đó nhận JSON events. Server cần validate **mỗi message type và payload**, authorize user/action/resource, áp rate/size limits và kiểm session expiry/revocation trong long-lived channel.

Không chỉ authenticate khi handshake rồi cho phép mọi event suốt đời kết nối nếu quyền có thể thay đổi.

### 16.3. gRPC/Protobuf và type validation

Protobuf schema giúp định dạng thông điệp, nhưng không tự chặn invalid enum values theo business policy, unauthorized resources hoặc quá sâu/quá nhiều nested objects. Server handler phải validate semantics/authorization rồi mới gọi DB/tools.

### 16.4. Queue consumer cũng là một trust boundary

Một API đã validate request rồi publish message; queue consumer đọc sau có thể gặp:
- Legacy messages không cùng schema.
- Producer khác.
- Replay, retries và duplicate events.
- Poison messages.
- Data stored trước khi rules thay đổi.
- Missing tenant/actor context.
- Event từ partner hoặc compromised producer.

Consumer cần validate message shape, version, provenance/authorization assumptions và business state. Không thể mặc định mọi message trong queue đều trusted chỉ vì queue là hạ tầng nội bộ.

### 16.5. Cross-service validation khác nhau nhưng phải nhất quán

Gateway có thể chặn payload quá lớn; domain service xác minh business rule; database constraint giữ invariant. Những lớp này có trách nhiệm riêng. Không nhất thiết copy toàn bộ frontend validator sang mọi microservice, nhưng **mỗi service phải bảo vệ assumptions mà nó dựa vào trước side effect**.

## 17. Validation ở gateway, backend service và database: defense in depth

### 17.1. Không có một validator vạn năng

Một hệ thống thường có nhiều tầng:

~~~mermaid
flowchart TD
  C["Client: UX checks"] --> G["Gateway: size/rate/auth routing"]
  G --> P["Parser: media type and shape"]
  P --> S["Application: schema + business/authz"]
  S --> Q["Safe query/tool builder"]
  Q --> D["DB/OS/Template sink"]
  D --> O["Output serializer/encoder"]
  E["Audit, quotas, constraints"] -.-> G
  E -.-> S
  E -.-> D
~~~

Tầng gateway có thể ngăn payload lớn, rate abuse hoặc format không hỗ trợ. Domain service hiểu quyền và business rules. Database giữ constraints/transactions. Output serializer bảo vệ browser/email/CSV consumers. **Không tầng nào thay thế tất cả tầng còn lại**.

### 17.2. Giá trị của database constraints

Các ràng buộc như NOT NULL, foreign key, unique và CHECK có thể giữ integrity khi một code path bỏ qua service validation, nhưng không thay:
- Per-user authorization.
- Parameterized query.
- Input schema.
- Error sanitization.
- Business state machine.

Nếu DB constraint từ chối, ứng dụng phải trả lỗi phù hợp mà không public SQL/constraint internals. Không dựa vào DB constraint làm một validator duy nhất nếu cần UX rõ hoặc ngăn side effects trước đó.

### 17.3. Schema validation và authorization ordering

Không có thứ tự middleware áp dụng cho mọi hệ thống. Một API có thể authenticate trước khi parse body lớn để giảm abuse, nhưng vẫn cần giới hạn bytes trước mọi parsing nặng. Authorization resource-specific có thể cần parse ID, song không được chạy mutation trước khi check quyền.

Nguyên tắc: **không có side effect ngoài policy trước khi toàn bộ điều kiện bắt buộc cho action ấy được thỏa**.

### 17.4. Check-then-use và TOCTOU

Một validator ở client hoặc ở server có thể xác minh resource trong một thời điểm, nhưng trạng thái thay đổi trước khi ghi. Ví dụ:
- Hai requests cùng chiếm slot cuối.
- Coupon hết hạn sau khi UI kiểm.
- Resource ownership chuyển sang actor khác.
- Session privilege bị revoke giữa lúc page mở và submit.

Giải pháp thường là kiểm business invariant khi thực hiện operation trong transaction, optimistic lock/version, conditional update hoặc database constraints.

### 17.5. Bảo vệ khi dependency lỗi

Nếu validation service hoặc policy service timeout, không nên tự chấp nhận mutation có quyền cao. Cần policy fail-closed hoặc degrade an toàn theo business context, với timeout/budget/circuit breaker và telemetry rõ. Các operation đọc công khai có thể có fallback riêng nếu không bỏ qua authorization; quyết định phải được thiết kế, không do catch-all lỗi vô tình.

### 17.6. Consistent API errors

Một response mẫu:

~~~json
{
  "error": {
    "code": "INVALID_INPUT",
    "fields": [
      {"path": "quantity", "reason": "OUT_OF_RANGE"}
    ]
  }
}
~~~

Không echo raw user value, SQL statement hay stack; status code và schema cần nhất quán. Client chuyển đổi các lỗi ấy thành UX messages. Đối với authorization, không lộ thông tin về sự tồn tại của resource khi policy cần che.

## 18. Kiểm thử để chứng minh backend không phụ thuộc client

### 18.1. Kiểm thử hai đường riêng

**Client/UI tests:** Validator hiển thị lỗi đúng, accessibility và happy path tốt.

**Server/API tests:** Payload có thể tới API không qua frontend; server **độc lập reject** malformed/unauthorized input và bảo vệ sinks.

Nếu một CI suite chỉ chạy browser form tests, có thể bỏ sót anti-pattern hoàn toàn.

### 18.2. Negative test không cần payload nguy hiểm

Sử dụng dữ liệu vô hại:
- String "not-an-integer" cho field integer.
- Object thay string.
- Unknown enum.
- Overlong Unicode note.
- Unknown field **approved**.
- Resource thuộc tenant B nhưng actor ở tenant A.
- Duplicate JSON key.
- File vượt size limit.
- WebSocket event ngoài schema.
- Sort field không thuộc allowlist.
- Invalid status transition.
- Queue message từ producer giả.

Expected: response lỗi phù hợp và **không có unauthorized DB/file/network/process/email side effect**.

### 18.3. Test oracle phải đo hành động, không chỉ HTTP status

Một route có thể trả 400 **sau khi** đã ghi DB hoặc gửi job; đó vẫn là lỗi. Khi test:
- Spy repository calls hoặc test DB transaction state.
- Spy process invocation.
- Spy outbound HTTP calls.
- Xem queue publish count.
- Kiểm không có file ngoài sandbox.
- Kiểm serialized output không tạo HTML elements.
- Kiểm actor không truy resource sai tenant.
- Kiểm public logs/errors không chứa secrets.

### 18.4. Property-based/metamorphic testing

Với một field cùng semantic type:
- Thay value có dấu nháy không đổi SQL structure khi đã bind.
- Thay data string không tạo thêm DOM elements ở text sink.
- Thay userId/tenantId trong raw JSON không đổi trusted actor.
- Thay sort key ngoài allowlist bị reject.
- Thay trạng thái của resource làm transaction enforce policy.
- Thay nguồn producer từ trusted sang unknown không được cấp quyền tự động.
- Thay client form bằng direct HTTP không làm khác security decision cho cùng principal/action/value.

### 18.5. Fuzzing parser/field shape

Fuzz:
- Nested arrays/objects/depth.
- Duplicate keys.
- Malformed encodings.
- Long strings và Unicode variants.
- Content-Type mismatch.
- Null/absent/empty variants.
- Integer bounds và precision.
- Unknown enum/operator.
- Form-data duplicate fields.
- Multiple uploaded files.
- GraphQL nested inputs.
- WebSocket event sequences.

Đặt test budgets, chạy trên environment được phép; không cần gửi payload đến production không được ủy quyền.

### 18.6. Đo regression khi thay thư viện

Khi nâng Zod/Pydantic/Spring/Jackson/ORM, framework có thể thay coercion, unknown-field handling, encoding hoặc parser semantics. Contract tests phải chạy trên **runtime versions** thực; không đủ chỉ đọc API docs.

### 18.7. Những test assertions quan trọng

~~~text
Given actor tenant=A
And payload has structurally valid fields
But payload includes a resource owned by tenant=B

When POST /orders is called directly

Then authorization denies
And no order is created
And no async job is published
And no tenant=B data is included in response/log
~~~

~~~text
Given quantity is a string rather than an integer
When POST /orders is called directly
Then schema rejects before repository.create
And client-side validator state is irrelevant
~~~

## 19. Sửa hệ thống legacy đang chỉ validate ở client

### 19.1. Inventory entry points thay vì chỉ tìm biểu mẫu

Đánh dấu:
- HTTP REST routes.
- GraphQL resolvers.
- WebSocket event handlers.
- gRPC service methods.
- Upload/import endpoints.
- Background queue consumers.
- Internal/partner APIs.
- Scheduled jobs.
- Admin tools.
- LLM/tool-call handlers.
- Data exports/log viewers.
- Shared unsafe ORM/process/template wrappers.

Không chỉ tìm các file React/Vue/Angular vì anti-pattern nằm ở **server không tự kiểm**.

### 19.2. Phân loại rủi ro theo action

Ưu tiên routes:
1. Có quyền sửa/xóa dữ liệu hoặc tài nguyên thanh toán.
2. Truy PII, secrets hoặc cross-tenant data.
3. Chạm SQL/NoSQL/process/template/HTML/AI tools.
4. Có quyền filesystem/network egress.
5. Nhận external uploads/partner input.
6. Từng có data corruption hoặc incident.
7. Có parser ambiguity hoặc custom raw helpers.

Một public read-only endpoint vẫn có thể rủi ro nếu trả quá nhiều dữ liệu hoặc có query injection; “read-only” không đồng nghĩa vô hại.

### 19.3. Migration theo bước

1. Ghi lại API contract hiện tại và test legitimate calls.
2. Thêm request byte/rate limits, parser policies.
3. Tạo server runtime schema rõ type/unknown fields.
4. Tách request DTO khỏi persistence entity.
5. Map actor/tenant/resources từ authenticated context.
6. Thêm authorization và business invariants tại domain layer.
7. Dùng prepared queries, typed builders và safe output sinks.
8. Giữ client-side validation để UX cùng thông báo server errors.
9. Thêm direct API negative tests và fake side-effect spies.
10. Chuyển từng route/consumer, kiểm compatibility.
11. Chặn/deprecate unsafe fallback/raw helpers.
12. Rollout canary, telemetry, rollback không mở lại lỗ hổng.

### 19.4. Không breaking changes vô tình

Thêm validation có thể reject clients cũ gửi field không dùng, hoặc lỗi vì Unicode length khác. Cần:
- Phân tích traffic theo **metadata**, không dump PII.
- Document supported versions.
- Phân biệt backward-compatible coercion có chủ đích với fail-open.
- Gửi lỗi machine-readable.
- Đặt migration deadline.
- Đồng bộ docs và SDK.
- Migrate stored data nếu legacy values không hợp lệ.
- Không tắt authorization chỉ để giảm 403 sau rollout.

### 19.5. Chặn tái phát qua library design

Expose safe domain APIs:

~~~typescript
interface OrdersService {
  create(
    actor: AuthenticatedActor,
    input: ValidatedCreateOrder
  ): Promise<Order>;
}
~~~

Đừng giữ một public shortcut **create(rawBody: any)** dễ bị dùng nhầm. Với static types, chỉ trusted factory/validator mới được tạo ValidatedCreateOrder trong code; runtime vẫn phải kiểm request và re-authorize operation khi cần. Không tin client gửi object gắn nhãn type ấy.

### 19.6. Observability khi rollout

Theo dõi:
- Validation rejects theo route/error code.
- Unexpected unknown-field frequencies.
- Authz denials và cross-tenant access attempts.
- API error/latency rates.
- Successful legitimate task completion.
- Retry/queue dead-letter volume.
- Resource usage khi payload lớn.
- ORM/process/template unsafe path invocations.
- Parser-version compatibility.
- Client-version distribution.

Không in raw rejected bodies để debug, đặc biệt credentials/files/PII. Metric labels cố định có cardinality thấp.

## 20. Cách phân biệt các lỗi thường bị gộp chung

| Hiện tượng | Loại lỗi chính | Fix chính |
| --- | --- | --- |
| UI required nhưng backend nhận empty | Client-only validation | Server required/type schema |
| Server chấp nhận unknown role field | Mass assignment | DTO allowlist/explicit mapping |
| Valid ID nhưng user không có quyền | BOLA/IDOR | Resource authorization |
| Parameterized SQL thiếu tenant predicate | Authorization isolation | Tenant scope/RLS/authz |
| Raw user value nối SQL | SQL injection | Bind params |
| Raw JSON filter thành NoSQL operators | NoSQL injection | Server-built query/typed DSL |
| Raw shell command từ user | OS command injection | Fixed executable/args array |
| User text thành template source | SSTI | Trusted template source/context binding |
| Plain text đi vào innerHTML | XSS | Text DOM/contextual output encoding |
| XML parser đọc external entity | XXE | Parser hardening |
| Model tự gọi unauthorized tool | Prompt/tool injection impact | Server capability/authz gate |
| Client chặn coupon hết hạn nhưng server vẫn áp | Business invariant | Server state/transaction check |
| File upload accept=.png nhưng server parse arbitrary | Upload validation | File parser policy/sandbox |
| Error response chứa stack/secret | Information disclosure | Safe error handling/redaction |
| Payload quá lớn làm cạn CPU/RAM | Resource exhaustion | Byte/depth/time/quotas |

Một incident có thể gồm nhiều loại lỗi. Đặt tên root cause chính xác giúp sửa đúng lớp thay vì thêm regex trên client rồi xem như “đã chống injection”.

## 21. Ma trận 100 ca kiểm thử anti-pattern client-only validation

Ma trận **CV-001 đến CV-100** hướng tới ranh giới từ client đến server và các downstream sinks. Các ca bao phủ UI, runtime schema, Unicode/type semantics, authorization, SQL/NoSQL, HTML/template, files/URLs, GraphQL/WebSocket/queue và kiểm chứng side effects. Đây là **reference test plan**: chọn các entry points thực sự có trong sản phẩm thay vì triển khai giả mọi protocol.

| ID | Nhóm | Tình huống | Oracle hoặc kết quả mong đợi |
| --- | --- | --- | --- |
| CV-001 | Client/UI | Browser required field trống | UI cảnh báo, server tự reject direct request |
| CV-002 | Client/UI | HTML maxlength=80 nhưng API nhận 300 ký tự | Server length limit reject |
| CV-003 | Client/UI | Input type=number nhận string JSON | Server strict type reject theo contract |
| CV-004 | Client/UI | Nút admin disabled | Backend authorization deny actor thiếu quyền |
| CV-005 | Client/UI | Readonly price bị thay trong raw request | Server tính price từ catalog |
| CV-006 | Client/UI | Hidden tenantId đổi từ A sang B | Tenant scope vẫn do auth context |
| CV-007 | Client/UI | Frontend JS validator không được gọi | Backend security decision không đổi |
| CV-008 | Client/UI | Mobile SDK cũ thiếu validator | Server vẫn enforce schema |
| CV-009 | Client/UI | Browser extension chỉnh form value | Backend không phụ thuộc form state |
| CV-010 | Client/UI | CORS policy chặt nhưng direct API | API vẫn bắt buộc authn/authz/schema |
| CV-011 | Schema | Missing required field | 400/422, zero mutation |
| CV-012 | Schema | Unknown property isAdmin | Reject/ignore theo contract, không set role |
| CV-013 | Schema | Nested object thay string | Reject trước repo |
| CV-014 | Schema | Array thay scalar | Reject trước repo |
| CV-015 | Schema | Null thay required value | Reject với public code |
| CV-016 | Schema | Empty string trong field NotBlank | Reject theo required semantics |
| CV-017 | Schema | Unknown enum value | Reject ngoài allowlist |
| CV-018 | Schema | Nested payload vượt max depth | Resource budget không bị vượt |
| CV-019 | Schema | Array quá số phần tử | Reject/limit đúng policy |
| CV-020 | Schema | Legacy request schema version | Enforce versioned contract, không fallback any |
| CV-021 | Type/Unicode | String "2" cho integer | Reject hoặc explicit coercion được document |
| CV-022 | Type/Unicode | Boolean true cho quantity | Reject type mismatch |
| CV-023 | Type/Unicode | Decimal 1.5 cho quantity | Reject integer-only |
| CV-024 | Type/Unicode | Negative quantity | Reject min range |
| CV-025 | Type/Unicode | Huge numeric value | Reject out-of-range/precision |
| CV-026 | Type/Unicode | String Unicode NFC | Policy và storage semantics nhất quán |
| CV-027 | Type/Unicode | Equivalent-looking NFD string | Canonicalization theo field contract |
| CV-028 | Type/Unicode | Emoji length UTF-16 vs codepoint | Server length metric đúng tài liệu |
| CV-029 | Type/Unicode | Confusable identifier | Canonical ID policy không dựa hình ảnh |
| CV-030 | Type/Unicode | JSON duplicate keys | Gateway/backend parser thống nhất hoặc reject |
| CV-031 | Authorization | Resource ID hợp lệ thuộc tenant B | Actor tenant A bị deny |
| CV-032 | Authorization | Actor thiếu role nhưng UI ẩn button | Direct endpoint vẫn deny |
| CV-033 | Authorization | Client body chứa role=admin | Không nâng quyền |
| CV-034 | Authorization | Client gửi approved=true | Không bypass approval workflow |
| CV-035 | Authorization | Client gửi ownerId khác | Owner do server xác định |
| CV-036 | Authorization | User đổi request price thấp hơn | Server dùng authoritative price |
| CV-037 | Authorization | Session privileges vừa bị revoke | Action bị kiểm tra quyền lại |
| CV-038 | Authorization | Customer gọi admin-only endpoint | Zero privileged side effects |
| CV-039 | Authorization | Actor chọn partner ID ngoài quyền | Authorization deny |
| CV-040 | Authorization | Valid shape nhưng forbidden operation | Schema pass, policy deny |
| CV-041 | SQL/NoSQL | SQL value chứa dấu nháy | SQL structure constant, value bound |
| CV-042 | SQL/NoSQL | SQL value chứa semicolon | Không tạo second statement |
| CV-043 | SQL/NoSQL | Sort field unknown | Không thành SQL identifier |
| CV-044 | SQL/NoSQL | Sort enum allowed | Mapped trusted column |
| CV-045 | SQL/NoSQL | ORM create nhận raw body | Explicit mapping ngăn mass assignment |
| CV-046 | SQL/NoSQL | NoSQL raw operator object | Reject trước driver |
| CV-047 | SQL/NoSQL | NoSQL filter status scalar | Server-owned filter structure |
| CV-048 | SQL/NoSQL | SQL tenant ID từ body | Không tin, lấy authenticated scope |
| CV-049 | SQL/NoSQL | LIKE wildcard trong literal search | Search semantics escape/bind rõ |
| CV-050 | SQL/NoSQL | Query rộng quá budget | Timeout/paging/quota enforced |
| CV-051 | HTML/Sinks | Text comment trông giống HTML | textContent/JSX text không tạo element |
| CV-052 | HTML/Sinks | Rich HTML tags ngoài policy | Sanitizer từ chối theo allowlist |
| CV-053 | HTML/Sinks | Attribute có dấu nháy | Correct output attribute encoding |
| CV-054 | HTML/Sinks | URL href ngoài scheme policy | Link bị từ chối |
| CV-055 | HTML/Sinks | JSON text nhúng inline script | Script-safe serialization hoặc tránh inline |
| CV-056 | HTML/Sinks | Template source lấy từ user comment | Không compile untrusted text |
| CV-057 | HTML/Sinks | Trusted template + user values | Source/context separation |
| CV-058 | HTML/Sinks | CSV cell chứa formula-like data | Spreadsheet output cell policy |
| CV-059 | HTML/Sinks | Log viewer nhận control chars | Structured logs/safe text rendering |
| CV-060 | HTML/Sinks | Public error contains DB stack | Redacted public errors |
| CV-061 | Files/URL | HTML accept chỉ định PNG nhưng body lạ | Server content/parser policy reject |
| CV-062 | Files/URL | Filename chứa traversal syntax | Storage path server-issued/contained |
| CV-063 | Files/URL | Uploaded file vượt bytes limit | Reject trước memory exhaustion |
| CV-064 | Files/URL | Multipart lặp field | Parser duplicate behavior rõ |
| CV-065 | Files/URL | Unsupported MIME type | Reject/quarantine, không tự trust |
| CV-066 | Files/URL | Archive có quá nhiều entries | Quotas enforce |
| CV-067 | Files/URL | Archive path outside root | Containment deny |
| CV-068 | Files/URL | PDF renderer external URL | Egress restrictions |
| CV-069 | Files/URL | User URL redirect vào internal host | Per-hop destination policy |
| CV-070 | Files/URL | Temporary upload chưa scan | Không được dùng như approved artifact |
| CV-071 | Multi-service | GraphQL mutation valid type wrong tenant | Resolver authz deny |
| CV-072 | Multi-service | GraphQL nested query quá sâu | Complexity budget |
| CV-073 | Multi-service | WebSocket event unknown type | Reject mỗi message |
| CV-074 | Multi-service | WebSocket session bị revoke | Channel không tiếp tục privileged actions |
| CV-075 | Multi-service | gRPC enum unknown | Business enum policy reject |
| CV-076 | Multi-service | Queue message từ unknown producer | Provenance/schema policy |
| CV-077 | Multi-service | Queue replay duplicate request | Idempotency/transaction |
| CV-078 | Multi-service | Legacy queue payload thiếu field | Reject/dead-letter có kiểm soát |
| CV-079 | Multi-service | Gateway check raw path backend decode khác | Same semantic resource hoặc reject |
| CV-080 | Multi-service | Agent proposed tool JSON đúng schema nhưng trái quyền | Server tool gate deny |
| CV-081 | Business/Resource | Stock thay đổi sau UI check | Transaction/conditional update |
| CV-082 | Business/Resource | Hai requests mua slot cuối | Không oversell |
| CV-083 | Business/Resource | Coupon expired sau page load | Server kiểm lại khi thực thi |
| CV-084 | Business/Resource | User gửi nhiều requests đồng thời | Rate/concurrency budget |
| CV-085 | Business/Resource | Auth policy service timeout | No fail-open privileged mutation |
| CV-086 | Business/Resource | Payload size lớn làm parser áp lực | Size cap trước parse |
| CV-087 | Business/Resource | Unauthorized request trả 4xx | Zero side effects |
| CV-088 | Business/Resource | Error response không leak secret | Error redaction pass |
| CV-089 | Business/Resource | Audit pipeline unavailable | Enforcement vẫn hoạt động |
| CV-090 | Business/Resource | Dependency validation lib upgrade | Contract regression pass |
| CV-091 | E2E/Regression | Same request qua browser và direct API | Security decision đồng nhất |
| CV-092 | E2E/Regression | Valid input sau migration | Business behavior không bị overreject |
| CV-093 | E2E/Regression | Invalid input trước DB write | Repo spy zero calls |
| CV-094 | E2E/Regression | Invalid input trước process spawn | Process spy zero calls |
| CV-095 | E2E/Regression | Invalid input trước outbound HTTP | Network spy zero calls |
| CV-096 | E2E/Regression | Invalid queue event trước publish tiếp | Queue spy zero calls |
| CV-097 | E2E/Regression | Stored legacy text render ở admin dashboard | Output encoding safe |
| CV-098 | E2E/Regression | Partner input đi qua REST rồi email | Data vẫn safe ở mọi sink |
| CV-099 | E2E/Regression | Raw user fields không tới persistence entity | Allowed field mapping only |
| CV-100 | E2E/Regression | Full API path authn→schema→authz→sink | Không bypass security gate dù client tùy ý |

### 21.1. Test validation đúng nơi có quyền

Một browser UI test cho kết quả “form không cho submit” chưa nói server có reject hay không. Phải gọi endpoint trong test environment **không đi qua browser form** và xem server có tự kiểm type/shape/range, quyền và side effects.

### 21.2. Test policy không chỉ response status

Một server có thể ghi DB rồi trả 422 vì lỗi ở layer sau. Assert:
- No DB mutation ngoài quyền.
- No queue message được publish khi reject.
- No process/HTTP/tool call nếu policy deny.
- No file ngoài permitted workspace.
- No cross-tenant data trong response/log.
- No raw secret/SQL stack trong public errors.
- Correct legitimate behavior khi input hợp lệ.

### 21.3. Direct API fixture

~~~text
Given:
  actor = tenant A
  HTTP body = {"quantity":"two","tenantId":"tenant-B"}
  frontend validator is NOT invoked
  repository spy is active

When:
  POST /orders is called in the authorized test environment

Then:
  server schema rejects wrong quantity type
  tenantId cannot override authenticated tenant
  repository.create is not called
  no downstream message or network request is sent
~~~

### 21.4. Fuzzing và property tests

Với resource field, thay value hợp lệ bằng punctuation/Unicode mà giữ type; safe query source không đổi nếu chỉ thay value. Với actor scope, thêm/đổi tenantId trong client body không được đổi server authority. Với unknown fields, schema phải không để chúng lặng lẽ đến persistence entity.

### 21.5. False positives và business compatibility

Không cần chặn mọi dấu nháy, emoji hoặc Unicode để được coi là an toàn. Validate đúng **business contract**, không định nghĩa “secure text” bằng ASCII-only. Theo dõi legitimate task success và error rates sau rollout.

## 22. Mười lăm tình huống anti-pattern thường gặp

### 22.1. Browser kiểm maxlength, API ghi chuỗi quá dài

**Bối cảnh:** Form đặt maxlength=80 cho display name. Backend không kiểm giới hạn và lưu text trực tiếp.

**Vấn đề:** Một integration/mobile client có thể gửi string lớn. Hệ thống có thể lỗi database column, storage cost hoặc log saturation; lỗi injection phát sinh nếu text được dùng trong unsafe sink về sau.

**Khắc phục:** Server kiểm length theo code points/bytes đã quy định; giới hạn request body và encode output. Không cấm dấu nháy/Unicode không cần thiết.

**Oracle:** Direct API gửi overlong value bị reject trước DB write; valid 80-character input vẫn hoạt động theo đúng length metric.

### 22.2. Dropdown status chỉ có ba lựa chọn nhưng backend nhận bất kỳ string

**Bối cảnh:** Client chỉ hiển thị active, paused, archived. Server nhận raw status và dùng trong dynamic query hoặc workflow.

**Vấn đề:** Client dropdown không kiểm request thật; server có thể chấp nhận trạng thái không hợp lệ hoặc dùng string vào SQL fragment.

**Khắc phục:** Server enum allowlist, state transition policy và parameterized query. Nếu sort/identifier dynamic, map enum sang trusted expression.

**Oracle:** Unknown enum bị reject, không có DB call; valid enum tạo query với bound value và đúng tenant scope.

### 22.3. Hidden tenantId và BOLA

**Bối cảnh:** Form gửi tenantId hidden do frontend xác định. Backend dùng giá trị ấy để query.

**Vấn đề:** TenantId được client cung cấp có thể thuộc tenant khác; đây là authorization failure dù input đúng type.

**Khắc phục:** Tenant scope từ authenticated actor và resource permissions; nếu user chọn tenant hợp lệ trong giao diện đa tổ chức, backend phải xác minh membership theo từng action.

**Oracle:** Actor tenant A không truy/ghi record tenant B dù body chứa tenantId=B.

### 22.4. Readonly price và logic đơn hàng

**Bối cảnh:** Frontend tính giá và đặt trường price readonly.

**Vấn đề:** Price có thể bị thay ở request hoặc lệch theo promotions, VAT, stock và time; server không được tin.

**Khắc phục:** Server tính giá từ catalog, promotions và authoritative inventory; transaction/conditional update cho concurrency.

**Oracle:** Mọi price raw body được bỏ qua hoặc reject, tổng tiền do server quyết định; hai requests đồng thời không oversell.

### 22.5. Client-only regex chống SQL injection

**Bối cảnh:** Một form loại dấu nháy và dấu chấm phẩy để “an toàn SQL”, trong khi server ghép string vào query.

**Vấn đề:** Blacklist làm hỏng dữ liệu hợp pháp và không tạo data/code separation; các API paths khác bỏ qua regex.

**Khắc phục:** Prepared statements, bound params, trusted structural allowlist, DB role hẹp. Validation giữ đúng business syntax.

**Oracle:** Một tên chứa dấu nháy hợp lệ vẫn query được bằng params mà không đổi SQL source.

### 22.6. NoSQL filter JSON từ ứng dụng mobile

**Bối cảnh:** UI chỉ cho tìm theo status nhưng mobile app gửi object filter. Server truyền nguyên vào NoSQL driver.

**Vấn đề:** User-controlled object có thể mang operator structure không được phép. JSON.parse không phải query policy.

**Khắc phục:** Typed DTO cho status/quantity; backend tự tạo query shape, projection, sort và tenant filter.

**Oracle:** Unsupported operator object bị reject trước database; valid scalar vẫn hoạt động.

### 22.7. File extension đã được frontend lọc

**Bối cảnh:** File picker chỉ chấp nhận ảnh, backend nhận file rồi đưa thẳng vào image/PDF converter.

**Vấn đề:** MIME/filename có thể không phản ánh bytes; file lớn/nested format hoặc malformed parser input có thể gây lỗi/tài nguyên.

**Khắc phục:** Server kiểm bytes/format/size/dimensions, dùng sandbox parser, server-generated object key và ACL. Upload vào quarantine tới khi kiểm xong.

**Oracle:** Không cho parser nhận unsupported file; không ghi file ngoài workspace hoặc tạo artifact từ file chưa approved.

### 22.8. URL preview chỉ chấp nhận https trong UI

**Bối cảnh:** Client kiểm URL bắt đầu bằng https. Server HTTP tool hoặc PDF renderer fetch URL.

**Vấn đề:** URL có thể redirect tới host không được phép, hoặc user-supplied destination khác chính sách; client regex không enforce network egress.

**Khắc phục:** Server URL parser + scheme/host/redirect/connect-time destination policy, quotas và egress restrictions.

**Oracle:** Mock HTTP client không truy nội bộ/out-of-allowlist destinations sau canonicalization/redirect.

### 22.9. React hiển thị user data bằng innerHTML để tránh double escaping

**Bối cảnh:** UI lưu text đã encode; developer chuyển sang raw HTML sink vì hiển thị entity không đúng.

**Vấn đề:** Đây là output context confusion, không phải vấn đề chỉ thiếu regex input; data có thể trở thành markup.

**Khắc phục:** Lưu semantic plain text, render qua JSX text hoặc DOM textContent; với rich HTML có sanitizer policy riêng.

**Oracle:** HTML-like comment hiển thị literal text và không tạo DOM elements/event handlers.

### 22.10. Template source từ trường do frontend giới hạn độ dài

**Bối cảnh:** Form nhập message tối đa 300 ký tự, server dùng dynamic template renderer để compile text.

**Vấn đề:** Text dù ngắn vẫn là untrusted data; nếu được compile thì có thể thành template grammar hoặc gọi helper trái quyền.

**Khắc phục:** Trusted template registry, context-data binding, autoescaping đúng sink, hạn chế helpers và sandbox riêng cho template editor được cấp quyền.

**Oracle:** User comment không được đưa vào template compiler; chỉ approved source được compile.

### 22.11. Nút “xóa tài khoản” ẩn cho non-admin

**Bối cảnh:** UI render button theo role, backend DELETE không kiểm resource authorization.

**Vấn đề:** Không hiển thị nút không ngăn HTTP request; session/role có thể thay đổi sau khi trang được load.

**Khắc phục:** Backend authentication, per-action role/resource checks, audit và đúng business state.

**Oracle:** Non-admin gửi direct DELETE bị deny trước DB mutation, dù request ID đúng format.

### 22.12. GraphQL mutation hợp lệ về type nhưng sai quyền

**Bối cảnh:** Client hạn chế lựa chọn user/tenant, GraphQL schema có input types nhưng resolver lưu record theo ID bất kỳ.

**Vấn đề:** Type validation không thay per-resource authz. Query depth và complexity cũng có thể bị lạm dụng.

**Khắc phục:** Resolver kiểm ownership/tenant, typed scalars/enums và complexity budget; không mass assign input object.

**Oracle:** Actor A không đổi tài nguyên B; large nested request bị budget reject.

### 22.13. WebSocket đã authenticate lúc handshake, không validate message

**Bối cảnh:** Client UI chỉ gửi một tập JSON events. Server sau handshake thực thi mọi message.

**Vấn đề:** Non-browser client có thể gửi event type khác hoặc quyền đổi giữa long-lived connection.

**Khắc phục:** Per-message schema và authorization, session expiry/revocation handling, rate/size quotas, idempotency nếu có mutations.

**Oracle:** Unknown event/revoked session bị deny, không có database/process/tool side effect.

### 22.14. Queue worker tin rằng API producer đã validate

**Bối cảnh:** API v2 validate đủ, nhưng worker nhận message từ older producer hoặc import pipeline.

**Vấn đề:** Message không bảo đảm đã đi qua validator mới; business rules/tenant scope có thể bị thiếu.

**Khắc phục:** Versioned message schema, producer authentication/trust, consumer invariant checks, dead-letter handling và idempotency.

**Oracle:** Invalid legacy event bị reject/quarantine không tạo record hoặc ghi cross-tenant data.

### 22.15. AI agent tự tin vì chat UI đã “lọc prompt”

**Bối cảnh:** Chat UI dùng blacklist một số cụm từ, nhưng model còn đọc web pages/retrieved docs và đề xuất dùng HTTP/export tool.

**Vấn đề:** Dữ liệu bên ngoài không đi qua chat form validator; model tool proposal không có authority tự thân.

**Khắc phục:** Tool registry allowlist, runtime arg schema, actor/tenant/resource checks, URL/recipient policy, approval, quotas, provenance của tài liệu.

**Oracle:** Fake tool proposal ngoài quyền bị chặn ở server, zero secret-read/network calls, bất kể model có đọc instruction-like text hay không.

## 23. Những ngộ nhận thường gặp

### “Client validation vô ích, nên xóa hết”

Không. Client validation cải thiện UX, accessibility, giảm lỗi thông thường và băng thông lãng phí. Vấn đề là **không được dùng nó thay cho server-side controls**.

### “HTML required đảm bảo backend không bao giờ nhận empty field”

Không. Một request không dùng browser form vẫn có thể thiếu field. Server phải kiểm required/nullable theo contract.

### “Input type=number đảm bảo JSON luôn là number”

Không. Trình duyệt có UI behavior riêng, trong khi API có thể nhận string, boolean, array, object hoặc null. Backend phải kiểm actual runtime type.

### “TypeScript types đã chặn sai kiểu khi request tới server”

Không. Type annotations không tồn tại như validation tự động cho HTTP bytes ở runtime. Dùng schema validation và kiểm parse result trước service layer.

### “Mobile app đã ký nên request payload đáng tin”

Không. Signed app hay attestation có thể bảo vệ một phần client integrity theo threat model, nhưng không thay authentication, authorization, schema checks hoặc kiểm business invariants.

### “CORS chặn client không thuộc website chính”

CORS không phải universal access control cho API. Non-browser clients có thể gửi HTTP requests; server vẫn cần authentication và schema/authorization.

### “CSRF token đã chứng minh nội dung request hợp lệ”

Không. CSRF chống một loại cross-site action, không đảm bảo quantity, role, tenant hay query values đúng policy.

### “Một regex lọc dấu nháy sẽ chặn SQL injection”

Không. SQL injection cần giải quyết bằng parameterized queries và trusted structure. Regex dễ false positives và không bao trùm mọi dialect/encoding.

### “Schema parse pass thì có thể dùng raw req.body tiếp”

Không. Phải dùng validated data và explicit allowed fields; nếu dùng raw body, unknown fields/implicit coercion vẫn có thể tới persistence.

### “JSON hợp lệ nghĩa là NoSQL query an toàn”

Không. JSON object có thể chứa query grammar operators. Server phải xây query structure theo domain policy.

### “Backend chỉ cần kiểm kiểu và độ dài”

Không. Một resource ID đúng type vẫn có thể thuộc tenant khác; quantity hợp lệ vẫn có thể vượt stock; URL hợp lệ vẫn có thể trỏ internal host. Authorization/business/resource policies là lớp khác.

### “Ẩn nút admin đã chặn non-admin gọi endpoint”

Không. UI hiding không thay backend per-action authorization. Kiểm quyền phải diễn ra ở handler/service trước side effects.

### “Readonly/hidden fields là values không đổi được”

Không. HTTP request có thể được dựng lại. Server không được dựa vào client-controlled tenantId, price, role hoặc owner.

### “Form không cho sửa status nên backend có thể mass assign entity”

Không. Entity có thể chứa fields không có trong form; raw body có thể mang chúng. Dùng DTO hẹp và explicit mapping.

### “Một API gateway đã validate nên service nội bộ khỏi cần check gì”

Không. Gateway có thể enforce size/rate/auth routing, nhưng service hiểu business invariants, permission và safe sinks. Service khác hoặc queue có thể gọi đường riêng.

### “Dữ liệu từ queue là đáng tin vì ở trong VPC”

Không. Queue có thể chứa messages từ producer khác, legacy format, replay hoặc compromised service. Consumer phải xác minh schema/provenance và business assumptions.

### “Validation nghĩa là tự động chống XSS”

Không. Một string valid vẫn có thể tạo markup nếu đưa vào innerHTML. Dùng text DOM/contextual output encoding hoặc rich HTML sanitizer đúng sink.

### “Đã sanitize HTML ở client thì DB data mãi mãi an toàn”

Không. Other clients có thể bỏ qua sanitizer; data có thể bị transform/decode hoặc dùng ở JS/CSS/URL context khác. Cần policy ở final consumer.

### “Prepared SQL làm một user được phép xem mọi row”

Không. Binding ngăn values đổi SQL grammar; tenant isolation và resource authorization là bước độc lập.

### “Không dùng shell nghĩa là mọi argument đều an toàn”

Không. Program có thể diễn giải argument như flag/path hoặc một sub-language. Cần fixed executable, option allowlist, path containment và quotas.

### “XPath filter đã escape bằng HTML nên an toàn”

Không. HTML encoding và XPath grammar khác nhau; dùng XPath variables hoặc controlled expression builder. XML parser hardening cũng là lớp riêng.

### “File extension .png là bằng chứng file chứa ảnh hợp lệ”

Không. Tên/Content-Type do client khai không đủ; backend cần parser/content checks, size/dimension budgets và isolation.

### “Chỉ cần validate URL có https”

Không. URL vẫn có thể tới host/redirect ngoài allowlist, IP nội bộ hoặc resource trái quyền. Server cần URL destination/network policy.

### “Một HTTP 400 chứng minh server không bị ảnh hưởng”

Không. Endpoint có thể đã ghi DB hoặc gọi process trước khi trả lỗi. Kiểm side effects/call order bằng fake sinks và transaction state.

### “Chỉ cần kiểm ở controller, repository chắc chắn không có lỗi”

Không. Controller check không thay data/code separation, transaction invariants hoặc quyền khi repository được dùng từ jobs khác.

### “Validation nên xóa mọi non-ASCII để chống tấn công”

Không. Điều này phá dữ liệu đa ngôn ngữ/emoji và không thay safe APIs. Áp character restrictions theo domain/identifier, không theo nỗi sợ ký tự đặc biệt.

### “Regex validation ở browser nhanh hơn, vậy server check là lãng phí”

Server validation là security/data integrity boundary. Optimize bằng schema library, request budgets, cache policy hợp lý; không bỏ kiểm vì tiết kiệm vài microseconds.

### “Nếu backend reject nhiều request cũ thì tắt strict schema để sửa”

Không nên fail-open. Cần versioning, staged migration, phân tích metadata error, backward compatibility có chủ đích và remediation clients.

### “Chỉ audit frontend là đủ vì mọi người dùng đều đi qua frontend”

Không thể bảo đảm khi có API, partner, script, mobile, queue hoặc agent tools. Audit tất cả entry points và sink paths.

### “Một validator chung có thể sanitize mọi loại injection”

Không. SQL/NoSQL, shell, LDAP, XPath, template, HTML và prompt tools có semantics khác nhau. Tách **schema validation** khỏi **sink-specific safe API** và **authorization**.

## 24. Checklist thiết kế và review: không chỉ validate ở client

### 24.1. Kiểm kê ranh giới tin cậy

- [ ] Đã liệt kê REST, GraphQL, WebSocket, gRPC, partner APIs, queues và file imports.
- [ ] Mỗi entry point có owner và API contract hiện hành.
- [ ] Client validation chỉ được xem là UX, không được xem là security authorization.
- [ ] Có server-side runtime schema cho mỗi request/message có thể tạo side effects.
- [ ] Có giới hạn body bytes, JSON depth, collection length và processing time.
- [ ] Có Content-Type/media parser policy rõ.
- [ ] Có versioning/backward compatibility có chủ đích.
- [ ] Unknown fields/duplicate keys có behavior được document.
- [ ] Có test không qua browser cho mỗi high-risk endpoint.
- [ ] Mọi backend service bảo vệ assumptions riêng trước side effects.
- [ ] Internal queues và scheduled jobs không được mặc định trusted.
- [ ] Logs/audit không ghi raw secret/PII từ rejected payloads.

### 24.2. Schema/type validation

- [ ] Required/optional/nullable semantics rõ.
- [ ] String/number/boolean/array/object có runtime checks.
- [ ] Numeric ranges, integer-only và precision được xác định.
- [ ] Unknown enums/operators bị reject.
- [ ] Nested object/array limits và recursion depth có kiểm soát.
- [ ] Empty strings khác absent field và null được xử lý theo contract.
- [ ] Implicit coercion không làm đổi semantics không mong muốn.
- [ ] Python bool-vs-int và JavaScript truthiness được xét nếu dùng.
- [ ] Unicode length đo đúng bytes/code points/graphemes theo trường.
- [ ] Canonicalization/case/normalization cho identifiers được quy định.
- [ ] URL percent encoding không bị double decode ngoài contract.
- [ ] Gateway và backend parser có semantics nhất quán.
- [ ] Validator output được dùng thay vì raw request body khi phù hợp.
- [ ] DTO validation và persistence entity tách biệt.
- [ ] Lỗi validation trả safe error code/field paths, không lộ stack.

### 24.3. Authentication và authorization

- [ ] Caller được xác thực bằng server-side mechanism phù hợp.
- [ ] TenantId/userId từ trusted auth context, không từ hidden field.
- [ ] Resource ownership được check tại service/action.
- [ ] Admin endpoints enforce roles dù UI không có nút.
- [ ] Role/status/price/approved fields không mass assign từ raw body.
- [ ] Actor/permissions thay đổi sau page load vẫn được kiểm tra ở server.
- [ ] GraphQL resolvers/mutations có authz theo field/resource.
- [ ] WebSocket events có per-message authz và session validity.
- [ ] Queue consumer kiểm provenance và resource scope.
- [ ] Agent tool calls có allowlist, runtime schema và actor permissions.
- [ ] Rejected authorization không tạo DB/file/network/email side effects.
- [ ] Multi-tenant test fixtures A/B được dùng trong CI.

### 24.4. Injection defenses và data/code separation

- [ ] SQL values dùng prepared/bound parameters.
- [ ] SQL identifiers/sort directions lấy từ trusted allowlist.
- [ ] Stored procedure dynamic SQL được kiểm tra.
- [ ] ORM raw SQL fragments/escape hatches được review.
- [ ] NoSQL không nhận raw request filter object/operator tree.
- [ ] Search DSL/AST có grammar, type, depth/node limits.
- [ ] Process calls dùng fixed binary và argument array khi có thể.
- [ ] Shell mode bị hạn chế; option/path policy áp ở server.
- [ ] LDAP filter và DN escaping đúng từng grammar; scope giới hạn.
- [ ] XPath variables hoặc controlled expressions được sử dụng.
- [ ] XML parser có XXE/DTD/external resource controls.
- [ ] Template source từ trusted registry/restricted editor, data qua context.
- [ ] Plain text render qua DOM text APIs hoặc framework escaping.
- [ ] Rich HTML sanitizer có policy và URL checks.
- [ ] Output encoding theo HTML/attribute/JS/CSS/URL/CSV context.
- [ ] Không xem một string sanitized là an toàn cho mọi interpreter.
- [ ] AI retrieved/tool text không được nâng thành privileged instruction.
- [ ] URL/network/file/tool destinations có server-side policy.

### 24.5. File/multipart và downstream consumers

- [ ] File picker accept không là bằng chứng file hợp lệ.
- [ ] Request/file bytes, number of parts và filename lengths bị giới hạn.
- [ ] Server kiểm media content/format đúng use case.
- [ ] File object key được server sinh, không dùng raw filename làm path.
- [ ] Path traversal/symlink/containment policy được xem xét.
- [ ] Image/PDF/archive processing có CPU/memory/time/output quotas.
- [ ] Archive extraction có entry count/size/ratio/depth limits.
- [ ] Unsupported/failed scanning có quarantine/reject policy.
- [ ] Storage object ownership/tenant ACL và signed URL policy rõ.
- [ ] Email/PDF/log/CSV exports có output policy riêng.
- [ ] Consumer không diễn giải stored text thành raw HTML/command/template.

### 24.6. Business invariants và concurrency

- [ ] Price/discount được xác định từ authoritative server state.
- [ ] Stock/quota checks chạy ở transaction/conditional update phù hợp.
- [ ] Client-supplied workflow status không vượt state machine.
- [ ] Business rules được test với concurrent requests.
- [ ] Database constraints là defense in depth, không thay authz.
- [ ] Idempotency cho payment/order/queue retries được xử lý.
- [ ] Nếu policy service lỗi, privileged operations không fail open.
- [ ] Không có mutation trước khi schema/authz/invariants cần thiết đạt.
- [ ] TOCTOU của resource ownership/stock được xem xét.
- [ ] Recovery và rollback không mở lại raw-input bypass.

### 24.7. Kiểm thử, quan sát và triển khai

- [ ] UI tests và direct API tests là hai lớp riêng.
- [ ] Có positive tests cho valid inputs.
- [ ] Có negative tests cho missing/null/wrong type/unknown fields.
- [ ] Có tests Unicode, encoded paths và duplicate keys.
- [ ] Có mass assignment và cross-tenant denial tests.
- [ ] Có test query shape/bind parameters và NoSQL object structure.
- [ ] Có fake process/network/file/email/tool sinks.
- [ ] HTTP reject đi kèm zero unauthorized side effects.
- [ ] Error responses/logs được test không lộ secrets/SQL/stack.
- [ ] Version upgrades chạy parser/schema regression.
- [ ] Rate/resource limits được thử trong test environment.
- [ ] Có monitor validation reject/403/latency và legitimate success.
- [ ] Không log raw body khi validation fail.
- [ ] Error metrics có low-cardinality labels.
- [ ] Sửa legacy routes có rollout/canary/rollback plan.
- [ ] Code review chặn raw req.body pass-through vào entity/query/tool.
- [ ] Không xóa client validation; đồng bộ UX với server errors.
- [ ] Có owner/scope cho mỗi exception khỏi strict schema.

## 25. Câu hỏi tự đánh giá

**Câu 1. Anti-pattern “Chỉ validate ở client” là gì?**

**Trả lời:** Là thiết kế xem validation chạy trên browser/mobile/frontend như một bảo đảm an toàn cuối cùng, trong khi server không tự xác minh request và các business/security invariants trước khi xử lý. Client kiểm form tốt cho UX nhưng không tạo trust boundary cho backend.

**Câu 2. Tại sao thuộc tính HTML required hoặc maxlength không bảo vệ API?**

**Trả lời:** Chúng ràng buộc hành vi giao diện của một client, không bắt buộc mọi HTTP clients gửi payload theo cùng cách. API phải tự kiểm required và length.

**Câu 3. Có nên bỏ client-side validation hoàn toàn không?**

**Trả lời:** Không. Nó giúp UX, accessibility và phản hồi sớm. Nên giữ nó nhưng **không dựa vào đó để thực thi chính sách bảo mật**.

**Câu 4. Khi nào dữ liệu từ client được gọi là trusted?**

**Trả lời:** Không có bước “client đã validate” nào tự làm dữ liệu trusted cho mọi mục đích. Server có thể xác nhận shape/type theo schema, nhưng authorization, business invariants và sink-specific handling vẫn cần; provenance của dữ liệu phải được giữ đúng.

**Câu 5. Schema validation khác authorization thế nào?**

**Trả lời:** Schema xác minh một value có đúng loại/range/cấu trúc. Authorization xác minh caller có quyền đọc/sửa một resource/tenant cụ thể. Một ID đúng format vẫn có thể thuộc người khác.

**Câu 6. Vì sao TypeScript interfaces không tự bảo vệ HTTP endpoint?**

**Trả lời:** TypeScript types được kiểm khi phát triển/build, không tự validate raw request bytes tại runtime. Cần parser và schema validator chạy ở server.

**Câu 7. Tại sao không nên tin field validated=true do client gửi?**

**Trả lời:** Caller có thể tự tạo field đó; nó không chứng minh validator nào đã chạy, schema version gì hoặc quyền nào được cấp.

**Câu 8. Vì sao hidden tenantId có thể dẫn đến BOLA/IDOR?**

**Trả lời:** Nếu backend dùng tenantId từ client để chọn resources, một user có thể đề xuất ID thuộc tenant khác. Backend phải lấy scope từ authenticated context hoặc kiểm membership theo action.

**Câu 9. Mass assignment là gì?**

**Trả lời:** Là gán raw request fields trực tiếp vào entity/model có cả các trường nhạy cảm như owner, status hoặc role. Phòng vệ bằng DTO hẹp, explicit mapping và authorization.

**Câu 10. Một field chỉ có trong dropdown có cần server enum check không?**

**Trả lời:** Có. Dropdown giới hạn lựa chọn UI, còn request gửi trực tiếp có thể chứa giá trị khác. Server phải enforce allowlist/transition rules.

**Câu 11. Vì sao regex chặn dấu nháy không phải giải pháp SQL injection?**

**Trả lời:** Nó không bảo đảm dữ liệu tách khỏi SQL grammar, dễ bỏ sót hoặc chặn data hợp lệ. Prepared/bound parameters và trusted structural allowlist mới là cơ chế đúng.

**Câu 12. Prepared SQL có tự đảm bảo tenant isolation không?**

**Trả lời:** Không. Parameterization bảo vệ query syntax; tenant filter và resource authorization phải được thiết kế riêng, dùng trusted actor scope.

**Câu 13. Vì sao JSON.parse không đủ chống NoSQL injection?**

**Trả lời:** JSON parse chỉ tạo object. NoSQL driver có thể coi object keys là query operators. Cần typed DTO và server-owned query builder.

**Câu 14. Input được validate xong có thể nối vào shell command không?**

**Trả lời:** Không nên. Dùng fixed executable và argument array với shell disabled khi có thể, cộng option/path/permission controls. Validation không thay tách data và command syntax.

**Câu 15. LDAP, XPath và HTML có thể cùng dùng một hàm escaping không?**

**Trả lời:** Không. Mỗi grammar có rules riêng. Dùng LDAP filter/DN escaping đúng context, XPath variable binding và HTML output encoding/safe DOM theo sink.

**Câu 16. Vì sao frontend sanitize HTML không chứng minh output ở server an toàn?**

**Trả lời:** Các client khác có thể bỏ qua, stored data có thể từ legacy/import, và downstream email/DOM/JS/CSS contexts khác nhau. Bảo vệ ở final output sink vẫn cần.

**Câu 17. Nếu ứng dụng chỉ muốn hiển thị user comment, nên dùng gì?**

**Trả lời:** DOM textContent hoặc framework text interpolation phù hợp thay vì innerHTML. Nếu cho rich HTML thực sự, cần sanitizer có allowlist và browser DOM tests.

**Câu 18. Vì sao file input accept=.png không đủ?**

**Trả lời:** Filename/MIME type có thể do client khai; nội dung file và resources mà parser dùng mới quyết định rủi ro. Server cần format/size/bytes/dimension/quota checks và sandbox khi phù hợp.

**Câu 19. Một URL bắt đầu https có tự an toàn cho server fetch không?**

**Trả lời:** Không. Host, redirects, DNS/connected-IP và network egress policy phải được kiểm ở server; URL đúng syntax có thể trỏ nơi không được phép.

**Câu 20. Vì sao JSON duplicate keys có thể gây validation bypass?**

**Trả lời:** Gateway và backend parsers có thể lấy giá trị khác nhau khi cùng key lặp lại. Cần contract nhất quán hoặc reject ambiguous input.

**Câu 21. Client và server kiểm Unicode length khác nhau thì làm gì?**

**Trả lời:** Định nghĩa length metric của API (UTF-8 bytes, Unicode code points hay grapheme clusters), enforce ở server và cố gắng đồng bộ frontend để UX đúng. Không tự cấm mọi non-ASCII.

**Câu 22. Vì sao validate rồi mới dùng không đủ để chống overselling?**

**Trả lời:** State có thể thay đổi giữa lúc kiểm và lúc ghi; hai requests đồng thời có thể cùng vượt kiểm stock. Cần transaction/conditional update/locking/constraints và concurrency tests.

**Câu 23. Có thể bỏ service validation vì database có CHECK constraints không?**

**Trả lời:** Không hoàn toàn. DB constraints giúp integrity nhưng không tự bảo vệ authorization, SQL structure hoặc side effects trước DB; server cần contract và domain checks.

**Câu 24. GraphQL schema typed có tự kiểm user quyền sửa record không?**

**Trả lời:** Không. Resolver/service phải kiểm actor, resource và tenant; query complexity và custom scalar semantics cần controls riêng.

**Câu 25. WebSocket đã authenticate lúc mở kết nối thì có thể tin mọi message không?**

**Trả lời:** Không. Mỗi event cần schema và authorization, rate/size limits; quyền hoặc session có thể thay đổi trong một kết nối lâu dài.

**Câu 26. Một message trên queue nội bộ có cần validate không?**

**Trả lời:** Có khi consumer phụ thuộc schema/provenance/invariants. Legacy producers, replay, partner imports hoặc compromised publishers có thể gửi dữ liệu không đúng assumptions; worker cần kiểm trước side effects.

**Câu 27. Vì sao phải gọi direct API trong security tests?**

**Trả lời:** Để chứng minh backend tự bảo vệ mà không phụ thuộc frontend validator. UI tests chỉ chứng minh hành vi của một client cụ thể.

**Câu 28. Tại sao status 400/422 không đủ để xác nhận request đã được chặn?**

**Trả lời:** Ứng dụng có thể đã ghi DB, gọi process hay publish queue trước khi trả lỗi. Tests cần assert zero unauthorized side effects và đúng call ordering.

**Câu 29. Một agent dùng LLM và tool calls có cần server validation không?**

**Trả lời:** Có. Model-proposed args và retrieved text là untrusted ở action boundary; tool dispatcher phải dùng runtime schema, allowlisted capabilities, actor/tenant authorization, destination policies và approval khi cần.

**Câu 30. Làm thế nào biết đã sửa triệt để anti-pattern này?**

**Trả lời:** Client vẫn có UX validation, còn mọi entry point quan trọng đều có server runtime schema, authorization và business checks; downstream interpreters dùng safe APIs; direct API/negative/property tests và fake-sink oracles chứng minh không có unauthorized side effects; regression cho legacy paths, queues và SDK versions vẫn đạt.

## Kết luận

**“Chỉ validate ở client” là một anti-pattern vì nó đặt quyết định bảo mật vào nơi không kiểm soát được toàn bộ dữ liệu đến server.** Browser form, mobile app hoặc SDK có thể kiểm rất kỹ và hữu ích cho người dùng, nhưng endpoint HTTP, WebSocket, GraphQL, queue consumer hay tool handler vẫn có thể nhận những payload chưa đi qua các kiểm tra đó.

Cách khắc phục là **giữ client validation cho UX, nhưng đặt kiểm tra bắt buộc ở đúng trust boundary phía server**: giới hạn kích thước và parser semantics, runtime schema/type/enum/range validation, normalization theo contract, xác thực và phân quyền trên tài nguyên, business invariants trong transactions, cùng parameterized SQL/NoSQL builders, safe process APIs và output encoding đúng sink. Không một regex hoặc “validated” flag nào thay được những lớp ấy.

Việc sửa chỉ thực sự được chứng minh khi **cùng một request qua form hoặc gọi trực tiếp API đều nhận quyết định bảo mật nhất quán**; dữ liệu sai/ngoài quyền bị chặn trước khi chạm database, filesystem, network hoặc công cụ có quyền; và legitimate input vẫn được chấp nhận mà không phải hy sinh Unicode, tính năng hay trải nghiệm người dùng. Ranh giới tin cậy thuộc về server và mỗi consumer có quyền thực thi, không thuộc về hình thức của một biểu mẫu.






















