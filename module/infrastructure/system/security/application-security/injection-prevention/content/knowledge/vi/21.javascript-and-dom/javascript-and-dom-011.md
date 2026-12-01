# Client-side validation không đủ: bảo vệ JavaScript, DOM và API tại đúng trust boundary

## 1. Thông điệp quan trọng nhất

**Client-side validation** là kiểm tra dữ liệu trong trình duyệt trước khi gửi tới server: HTML `required`, `minlength`, `pattern`, kiểm tra JavaScript/TypeScript, thông báo lỗi tức thời hoặc vô hiệu hóa một nút bấm. Đây là công cụ **cải thiện trải nghiệm**, giúp người dùng sửa lỗi nhanh và giảm số request sai thông thường.

Tuy nhiên, **trình duyệt thuộc môi trường do người gọi kiểm soát**. API không thể lấy việc form đã kiểm tra thành bằng chứng rằng dữ liệu thực sự hợp lệ, người gọi có quyền hoặc một chuỗi không thể gây injection. Người gọi có thể gửi HTTP request bằng ứng dụng khác, thay đổi payload, bỏ qua giao diện, dùng client đã sửa hoặc gửi dữ liệu vào một endpoint/job không đi qua form ban đầu.

Vì vậy:

> **Mọi dữ liệu nhận từ client vẫn là untrusted input tại server.** Validation phía client hỗ trợ người dùng; validation, authentication, authorization và bảo vệ interpreter phía server quyết định độ an toàn.

Trong module **Injection Prevention**, điều này đặc biệt quan trọng khi dữ liệu đi tới những điểm có cú pháp riêng: SQL, NoSQL filter, shell command, LDAP/XPath, template engine và HTML/DOM. Một trường đã được JavaScript kiểm tra bằng regex không tự trở thành **SQL parameter**, **HTML-safe content** hay **lệnh hệ điều hành an toàn**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao `required`, `pattern`, JavaScript validation và disabled controls không phải security boundary.
2. Phân biệt **client-side UX validation**, **server-side input contract**, **authentication**, **object authorization** và **output protection**.
3. Thiết kế API chỉ tin dữ liệu sau khi parse và validate bằng schema ở **mỗi điểm vào**.
4. Nhận diện DOM-based XSS từ `location`, fragment, message hoặc API result tới `innerHTML` và các DOM sinks.
5. Phòng ngừa injection bằng parameterization, output encoding, allowlist và API có cấu trúc theo từng interpreter.
6. Viết negative tests cho request bypass UI, mass assignment, cross-tenant access, URL/DOM và luồng dữ liệu không đồng bộ.

## 2. Trust boundary: Browser kiểm tra không có nghĩa server được phép tin

Một luồng xử lý form:

```mermaid
flowchart TD
    U["Người dùng / thiết bị / browser"] --> C["HTML + JavaScript validation"]
    C --> R["HTTP request"]
    X["Client khác / script / API caller"] --> R
    R --> S["Server: parse và validate schema"]
    S --> A["Authentication + authorization"]
    A --> B["Business rules và canonicalization đúng context"]
    B --> Q["DB / search / shell / template / service"]
    Q --> O["Response có output encoding"]
    O --> D["Browser: render bằng DOM API an toàn"]
```

Điểm đáng chú ý là đường **client khác → HTTP request** không cần chạy JavaScript của trang web. Ngay cả một browser hợp lệ cũng có thể chạy extension, devtools, script automation hoặc phiên bản frontend cũ chưa cập nhật. Server chỉ có thể kiểm soát những gì nó **tự xác minh**.

| Lớp | Trách nhiệm chính | Không thể làm thay |
| --- | --- | --- |
| HTML input constraints | Hỗ trợ người dùng nhập đúng kiểu/độ dài | Xác thực quyền, ngăn request được tạo ngoài form |
| JavaScript/TypeScript validation | Phản hồi sớm, đồng bộ UX và schema dự kiến | Chứng minh client gửi đúng giá trị hoặc không bị thay đổi |
| API schema validation | Parse kiểu, cấu trúc, giới hạn, format và loại trường | Chứng minh người gọi có quyền trên đối tượng |
| Authentication | Xác định principal theo session/token hợp lệ | Cho phép mọi action hoặc tài nguyên mà principal yêu cầu |
| Authorization | Kiểm tra principal + action + resource + tenant | Loại bỏ injection ở SQL/shell/HTML |
| Parameterization / encoding / safe API | Giữ dữ liệu khỏi cú pháp của interpreter | Thay thế toàn bộ business validation hoặc quyền nghiệp vụ |
| Monitoring / rate limit | Phát hiện abuse, giới hạn tải | Chứng minh một request đã được phép |

**Bảo vệ nhiều lớp** không có nghĩa kiểm tra giống hệt nhau ở mọi nơi mà không rõ mục tiêu. Mỗi tầng cần kiểm tra **điều mà nó có thẩm quyền xác minh**.

## 3. Vì sao các ràng buộc HTML không đủ?

Ví dụ một form tạo tài khoản:

```html
<form id="register">
  <label for="username">Tên đăng nhập</label>
  <input
    id="username"
    name="username"
    type="text"
    required
    minlength="3"
    maxlength="24"
    pattern="[A-Za-z0-9_-]{3,24}"
  />
  <button type="submit">Đăng ký</button>
</form>
```

Các thuộc tính trên có giá trị cho **constraint validation trong browser**, nhưng:

- Browser không chứng minh rằng request cuối cùng có trường `username` theo pattern.
- Một client API có thể gửi body hoàn toàn không giống form, gồm object, array, null hoặc giá trị rất dài.
- Một frontend cũ hoặc luồng nhập khác có thể không dùng thuộc tính HTML này.
- Attribute `maxlength` không phải giới hạn HTTP body size hoặc database value size tại server.
- Pattern chỉ kiểm soát **hình thức**, không kiểm tra username đã tồn tại, đang bị cấm, có thuộc tenant hoặc có quyền đăng ký.
- Client có thể gửi các field khác ngoài UI như `role`, `isAdmin`, `tenantId` hoặc `price`.

Chẳng hạn body sau không được tự động tin chỉ vì form **không có** trường `role`:

```json
{
  "username": "guest123",
  "role": "admin",
  "isAdmin": true
}
```

Nếu backend chép toàn bộ object từ request vào entity, nó có thể mắc **mass assignment/overposting**. Đây không nhất thiết là lỗi injection vào parser, nhưng là ví dụ cùng gốc: **cho dữ liệu client kiểm soát thuộc tính đáng lẽ do server quyết định**.

### Disabled và hidden fields chỉ là UI

Một ô input có `disabled` có thể không được submit trong quá trình submit form thông thường; một `hidden` input không được nhìn thấy trực tiếp; một button bị disable bằng JS có thể ngăn thao tác qua UI. **Không cơ chế nào chứng minh quyền.** Backend không được dựa vào việc “nút xóa đã bị ẩn cho user thường” để bỏ kiểm tra quyền xóa.

Tương tự, `readonly` chỉ ảnh hưởng cách browser hỗ trợ sửa giá trị. Một trường `orderTotal` không được phép thay từ UI vẫn có thể được gửi với giá trị khác; server phải **tự tính tổng tiền từ bảng giá/cấu hình có thẩm quyền**.

## 4. Minh họa sự khác biệt: frontend đúng nhưng API vẫn sai

Giả sử một frontend React kiểm tra số lượng hàng hóa chỉ trong khoảng 1–10:

```tsx
import { useState } from "react";

function QuantityForm() {
  const [quantity, setQuantity] = useState(1);

  async function submit() {
    if (!Number.isInteger(quantity) || quantity < 1 || quantity > 10) {
      alert("Số lượng phải từ 1 đến 10");
      return;
    }
    await fetch("/api/orders", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ productId: "product-id-from-route", quantity }),
    });
  }

  return (
    <button onClick={submit}>Tạo đơn với số lượng {quantity}</button>
  );
}
```

Frontend làm đúng một phần nhiệm vụ UX: nó không gửi những giá trị sai phạm vi **qua handler của chính nó**. Nhưng API `POST /api/orders` vẫn phải tự xử lý request trực tiếp từ một client khác, giá trị dạng string thay number, số âm, số quá lớn hoặc body với những field không được chấp nhận.

### Anti-pattern phía server

```js
// KHÔNG AN TOÀN: giả định frontend đã validate.
app.post("/api/orders", async (req, res) => {
  const order = await db.orders.create(req.body);
  res.json(order);
});
```

Đoạn này có nguy cơ nhận những field mà người dùng không được phép điều khiển, ví dụ `ownerId`, `unitPrice`, `discount` hoặc `status`, tùy ORM/model. **Schema validation** và chỉ định rõ từng field được phép ghi là cần thiết; giá và chủ sở hữu phải lấy từ server.

### Bản sửa theo hướng dữ liệu có kiểu và quyền nghiệp vụ

```ts
import { z } from "zod";

const CreateOrder = z.object({
  productId: z.string().uuid(),
  quantity: z.number().int().min(1).max(10),
}).strict();

// Pseudocode controller: req.user do middleware xác thực tạo,
// db là service repository có kiểm tra quyền và transaction phù hợp.
app.post("/api/orders", requireAuth, async (req, res, next) => {
  const result = CreateOrder.safeParse(req.body);
  if (!result.success) {
    return res.status(400).json({ error: "INVALID_ORDER_INPUT" });
  }

  try {
    const product = await db.products.findById(result.data.productId);
    if (!product || !product.active) {
      return res.status(404).json({ error: "PRODUCT_NOT_FOUND" });
    }

    // Giá và chủ đơn hàng là nguồn do server quyết định.
    const order = await db.orders.create({
      ownerId: req.user.id,
      productId: product.id,
      quantity: result.data.quantity,
      unitPrice: product.currentPrice,
    });
    return res.status(201).json({ id: order.id });
  } catch (error) {
    return next(error);
  }
});
```

Ví dụ giả định các service, kiểu request và authentication middleware đã được ứng dụng định nghĩa; chưa phải một chương trình chạy độc lập. Trong production còn cần kiểm tra tồn kho, các hạn mức khác, pricing consistency, CSRF nếu dùng cookie auth và idempotency/transaction nếu tạo đơn thanh toán. Mục tiêu chính: **server chọn tập field, giá và principal, không lấy mọi thứ từ body**.

## 5. Validate kiểu dữ liệu, định dạng và ý nghĩa nghiệp vụ khác nhau

Một trường hợp lệ về JavaScript type chưa chắc hợp lệ về business contract, càng không chứng minh quyền:

| Trường | Kiểm tra cú pháp/kiểu | Kiểm tra nghiệp vụ/nguồn thẩm quyền |
| --- | --- | --- |
| `quantity` | Integer, 1–10 | Còn hàng, quota người dùng, chính sách bán |
| `username` | Đúng format, độ dài, encoding | Tính duy nhất, reserved names, trạng thái account |
| `documentId` | UUID/string theo contract | Document có tồn tại và caller có quyền đọc/sửa |
| `redirectUrl` | URL parse được | Host/scheme được phép, tránh open redirect |
| `sortBy` | Enum một số cột | Cột đó có được expose cho vai trò hiện tại không |
| `price` | Numeric đúng định dạng | **Không tin giá từ client**; tra từ nguồn giá server |
| `role` | Có thể là string thuộc enum | **Không cho user thường quyết định role của chính mình** |
| `htmlBody` | String, giới hạn bytes | Rich HTML có được phép, sanitizer và sink phù hợp |
| `searchTerm` | String, độ dài giới hạn | Query phải được tham số hóa và chi phí bị giới hạn |

Không nên viết “validate input là loại hết các ký tự nguy hiểm”. Một bình luận có dấu `<`, một bài học về SQL chứa dấu nháy hoặc một tên file chứa dấu cách **có thể hoàn toàn hợp lệ**. Cách bảo vệ injection chủ yếu là **không cho dữ liệu trở thành cú pháp thực thi**, còn input validation xác định **những giá trị nào thuộc contract**.

## 6. JavaScript và TypeScript validation có những giới hạn riêng

JavaScript là ngôn ngữ động. Frontend có thể kiểm tra `typeof`, dùng thư viện như Zod hoặc kiểm tra form. Tuy vậy, **kiểm tra kiểu trên client không có tính ràng buộc đối với HTTP server**.

### TypeScript không validate JSON lúc chạy

```ts
type Profile = {
  displayName: string;
  age: number;
};

// KHÔNG AN TOÀN như một biện pháp runtime validation:
const profile = (await response.json()) as Profile;
```

Toán tử `as Profile` chỉ là một **type assertion đối với TypeScript compiler**; nó không kiểm tra JSON thực tế. Bất kỳ JSON parser nào cũng có thể trả object thiếu field, sai type hoặc chứa field lạ. Khi dữ liệu đi qua network, storage, DOM hoặc message channel, hãy **parse và validate tại runtime** ở đúng ranh giới sử dụng.

```ts
import { z } from "zod";

const ProfileSchema = z.object({
  displayName: z.string().min(1).max(80),
  age: z.number().int().min(0).max(120),
}).strict();

const raw: unknown = await response.json();
const profile = ProfileSchema.parse(raw);
```

Ở đây schema giúp frontend kiểm tra dữ liệu API để hiển thị có kiểm soát; **backend vẫn phải validate request của nó**. Validation response từ server ở client có giá trị chống lỗi dữ liệu/contract, nhưng không ngăn kẻ tấn công gửi request trực tiếp tới server.

### `Number()`, `parseInt()` và ép kiểu không thay contract

Một số phép ép kiểu có thể dẫn tới hành vi không như mong đợi:

| Input | Điều cần lưu ý |
| --- | --- |
| `"10"` | String không phải JSON number; backend phải quy định có cho chuyển kiểu không |
| `"10abc"` | Một số hàm parse chấp nhận tiền tố số rồi bỏ phần đuôi |
| `""` / chuỗi toàn khoảng trắng | Một số phép chuyển kiểu có thể trả kết quả bất ngờ |
| `null` / `undefined` | Ý nghĩa khác nhau, đặc biệt với JSON và optional fields |
| `NaN` / `Infinity` | Không phải JSON number hợp lệ; cần chặn trong các luồng JS nội bộ nếu dùng số |
| Số rất lớn | Vượt giới hạn kiểu/độ chính xác, nhất là với integer trong JavaScript |

Chẳng hạn, khi nhận số tiền, dùng đơn vị integer nhỏ nhất hoặc decimal type phù hợp thay vì float không kiểm soát, và **giá/thuế/khuyến mãi có thẩm quyền không được lấy từ client**.

### Regex ở frontend không bảo đảm backend diễn giải giống hệt

Biểu thức chính quy trong HTML `pattern`, JavaScript và một ngôn ngữ backend khác có thể khác nhau về anchor, Unicode, case folding hoặc flag. Không nên xây một “validation security contract” chỉ dựa vào một regex được duy trì riêng trên frontend. Có thể dùng **schema chung để cải thiện đồng nhất UX**, nhưng server phải độc lập xác minh và có tests cho encoding, độ dài, normalization và các giá trị biên.

## 7. Server-side validation cần thiết, nhưng riêng nó vẫn chưa đủ để ngăn injection

Giả sử API xác nhận một chuỗi `searchTerm` đúng kiểu và không quá 100 ký tự. Nếu sau đó backend vẫn nối chuỗi đó vào SQL hoặc shell source, lỗ hổng injection **có thể vẫn tồn tại**.

```js
// KHÔNG AN TOÀN, kể cả khi searchTerm là string <= 100 ký tự.
const sql = "SELECT * FROM products WHERE name = '" + searchTerm + "'";
await db.query(sql);
```

Thay bằng parameterization của database driver:

```js
// Cú pháp placeholder minh họa theo PostgreSQL.
const result = await db.query(
  "SELECT id, name FROM products WHERE name = $1",
  [searchTerm]
);
```

Một giá trị chứa dấu nháy vẫn là **dữ liệu của parameter**, không trở thành một phần SQL syntax. Tương tự:

- **SQL/NoSQL:** dùng binding/query builder đúng dialect; kiểm soát operator, identifier và field động theo allowlist.
- **OS command:** tránh shell string, dùng executable cố định + argument list; vẫn kiểm tra command option injection.
- **LDAP/XPath:** dùng escaping/parameterization đúng ngôn ngữ và vị trí, không ghép raw expression.
- **Template:** template source phải đáng tin; input là context value, không compile string từ user.
- **HTML/DOM:** dùng text node/HTML escaping cho text; sanitizer chuyên dụng khi cho phép rich HTML.
- **LLM/tool:** coi nội dung bên ngoài là dữ liệu, không để nó quyết định tool action/permission không được backend xác minh.

**Validation xác định dữ liệu hợp lệ; parameterization và contextual encoding xác định dữ liệu không được trở thành lệnh.** Cả hai cần tồn tại ở những nơi thích hợp.

## 8. DOM-based XSS: dữ liệu có thể bị biến thành HTML ngay trong browser

Một số ứng dụng ít render HTML phía server mà sử dụng JavaScript để đọc URL fragment, query string, `localStorage`, API response hoặc `postMessage` rồi cập nhật DOM. Đây là điểm cần chú ý: **server có thể trả một trang HTML cố định nhưng DOM-based XSS vẫn xảy ra ở phía client** nếu JavaScript đưa dữ liệu vào HTML parser.

Ví dụ một trang hiển thị tiêu đề từ URL:

```js
// KHÔNG AN TOÀN nếu dữ liệu trong URL không đáng tin.
const titleFromUrl = new URLSearchParams(location.search).get("title") || "";
document.querySelector("#page-title").innerHTML = titleFromUrl;
```

`innerHTML` biến chuỗi thành **HTML fragment** để browser parse. Nếu mục đích chỉ là hiển thị tiêu đề, không có lý do cho input được quyết định DOM structure.

Sửa bằng text sink:

```js
const titleFromUrl = new URLSearchParams(location.search).get("title") || "";
const title = document.querySelector("#page-title");

if (title instanceof HTMLElement) {
  title.textContent = titleFromUrl; // Dữ liệu không được parse thành HTML.
}
```

Trong ví dụ, `titleFromUrl` là dữ liệu do URL quyết định; sử dụng `textContent` tạo text node phù hợp. Người dùng có thể nhập các ký tự như `<`, `>`, dấu nháy và chúng vẫn được hiển thị như text, không cần blacklist.

### Những source thường bị bỏ qua

| Source JavaScript | Vì sao vẫn là untrusted? |
| --- | --- |
| `location.search`, `location.hash`, `location.pathname` | URL có thể do người khác tạo hoặc người dùng sửa |
| `document.referrer` | Thông tin nguồn điều hướng không phải quyền cấp dữ liệu |
| `localStorage` / `sessionStorage` | Dữ liệu có thể bị thay đổi bởi script/chương trình trong ngữ cảnh liên quan |
| API response | Backend có thể trả dữ liệu do user khác, CMS hoặc đối tác tạo |
| `postMessage` | Message phải kiểm tra `origin`, `source` và schema phù hợp |
| DOM attributes / dataset | Có thể được tạo từ dữ liệu chưa tin cậy hoặc component khác |
| WebSocket / SSE | Channel không tự biến payload thành HTML an toàn |
| Markdown/editor output | Nội dung đã format có thể mang raw HTML hoặc URL ngoài policy |

### Những sink cần review

| DOM/JS sink | Rủi ro nếu giá trị chưa tin cậy |
| --- | --- |
| `innerHTML`, `outerHTML`, `insertAdjacentHTML` | Chèn chuỗi như HTML fragment |
| `document.write` | Đưa chuỗi vào HTML parser trong những bối cảnh phù hợp |
| `eval`, `Function`, timers nhận string code | Đưa chuỗi vào JavaScript interpreter |
| `setAttribute("on...", value)` | Event handler attribute mang ngữ nghĩa code |
| URL-bearing attributes như `href`, `src` | Scheme, destination, redirect và tài nguyên cần kiểm soát |
| Framework raw HTML directives | Bỏ mặc định render text/escape của framework |
| Template source compiler | Có thể tạo template/expression injection ở tầng client/server |

Không phải mọi lần dùng một API trong bảng đều tự động là lỗ hổng; nguy cơ phụ thuộc **nguồn dữ liệu, cách xử lý, ngữ cảnh và quyền**. Cần truy vết từ source tới sink.

## 9. HTML, URL và JavaScript contexts cần kiểm soát khác nhau

### Plain text: ưu tiên text node và framework interpolation

```tsx
function Comment({ content }: { content: string }) {
  return <p>{content}</p>;
}
```

React mặc định render chuỗi trong JSX interpolation theo cơ chế text, không parse chuỗi đó thành markup. Tương tự, Vue `{{ text }}` và những binding text phù hợp giúp giảm nhu cầu gọi raw HTML APIs. Đừng thay bằng `dangerouslySetInnerHTML`, `v-html`, Svelte `{@html}` hoặc `|safe` khi chỉ cần hiển thị chữ.

### HTML rich text: sanitizer, không phải “frontend đã validate”

Nếu nội dung có định dạng HTML, cần sanitizer được duy trì, cấu hình **tag/attribute/URL allowlist** và kiểm thử theo DOM/browser thật. Ví dụ dùng DOMPurify trong ứng dụng frontend có môi trường DOM phù hợp:

```js
import DOMPurify from "dompurify";

function renderRichText(container, untrustedHtml) {
  const cleaned = DOMPurify.sanitize(untrustedHtml, {
    ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "br", "a"],
    ALLOWED_ATTR: ["href", "title"],
  });

  container.innerHTML = cleaned;
}
```

Đây là ví dụ minh họa chính sách comment đơn giản, **không phải cấu hình bảo đảm mọi trường hợp**. Cần kiểm tra URL schemes, browser environment, sanitizer version, Markdown/editor plugins và không nối raw HTML vào fragment đã được làm sạch sau đó. Nếu dùng CSP Trusted Types, DOM sink có thể cần loại `TrustedHTML` được tạo theo policy riêng; không bypass enforcement bằng một policy chỉ trả nguyên input.

### URL không được xác minh chỉ bằng HTML escaping

Một URL có thể hợp lệ về cú pháp nhưng chứa scheme/destination không được phép. Với một liên kết tài liệu cố định theo host:

```js
const ALLOWED_HOSTS = new Set(["docs.example.org"]);

function safeDocsUrl(raw) {
  const url = new URL(raw);
  if (url.protocol !== "https:" ||
      !ALLOWED_HOSTS.has(url.hostname) ||
      url.username !== "" || url.password !== "") {
    throw new Error("URL_NOT_ALLOWED");
  }
  return url.href;
}

function showDocsLink(parent, rawUrl, label) {
  const link = document.createElement("a");
  link.href = safeDocsUrl(rawUrl);
  link.textContent = label;
  link.rel = "noopener noreferrer";
  parent.replaceChildren(link);
}
```

Đây là **policy minh họa** cho một host tài liệu, không phải allowlist phổ quát. Nếu backend tự tải URL, còn phải kiểm soát IP/DNS, redirects, port và network egress theo nguy cơ SSRF. Không dùng HTML escaping làm bằng chứng rằng URL `javascript:`, đường dẫn tới tenant khác hoặc link ngoài chính sách đã được ngăn.

### JavaScript/attribute/CSS không phải HTML text

Không ghép input vào JavaScript source, event handler attributes hoặc chuỗi CSS rồi nghĩ rằng HTML escaping sẽ giải quyết mọi vấn đề. Khi đưa dữ liệu vào script block, dùng serializer/helper phù hợp **đúng ngữ cảnh nhúng** (bao gồm xử lý chuỗi đóng thẻ script khi cần), hoặc tránh nhúng source bằng cách dùng data binding. Với màu/font-size, nhận enum/range và để code xây DOM style phù hợp thay vì cho user viết CSS/JS tự do.

## 10. `postMessage`: nguồn nhận hợp lệ không chứng minh payload hợp lệ

Các trang web có thể giao tiếp giữa iframe, popup hoặc cửa sổ qua `window.postMessage`. Một listener lỏng lẻo có thể nhận message từ nguồn ngoài dự định, rồi dùng nội dung để cập nhật DOM, điều hướng hoặc thực hiện hành động.

Anti-pattern:

```js
// KHÔNG AN TOÀN: không xác minh người gửi, cũng dùng HTML sink.
window.addEventListener("message", event => {
  document.querySelector("#notice").innerHTML = event.data.html;
});
```

Ở đây có **hai vấn đề khác nhau**: xác minh nguồn/loại message và bảo vệ DOM sink. Sửa chỉ một trong hai là chưa đủ. Ví dụ cho một kênh message chỉ dùng để gửi thông báo văn bản:

```js
const TRUSTED_ORIGIN = "https://widgets.example.org";
const trustedFrame = document.querySelector("#trusted-widget");

window.addEventListener("message", event => {
  if (event.origin !== TRUSTED_ORIGIN) return;
  if (!(trustedFrame instanceof HTMLIFrameElement)) return;
  if (event.source !== trustedFrame.contentWindow) return;

  const data = event.data;
  if (!data || typeof data !== "object" ||
      data.type !== "notice" ||
      typeof data.text !== "string" ||
      data.text.length > 200) {
    return;
  }

  const notice = document.querySelector("#notice");
  if (notice instanceof HTMLElement) {
    notice.textContent = data.text;
  }
});
```

Giả định URL của iframe được ứng dụng cấu hình đáng tin, không lấy tùy ý từ người dùng. `event.origin` cần so sánh origin chính xác theo policy, `event.source` xác nhận đúng cửa sổ kỳ vọng, còn schema bảo đảm loại/độ dài. Với message gửi đi, đặt `targetOrigin` cụ thể thay vì `"*"` khi dữ liệu cần được giới hạn người nhận.

Ngay cả khi message đến từ một origin tin cậy, payload vẫn có thể chứa dữ liệu chưa tin cậy do **widget nhận từ người dùng khác hoặc API đối tác**. Do đó giá trị `data.text` tiếp tục được render bằng `textContent`, và **hành động backend không được cấp quyền chỉ dựa vào event message**.

## 11. Không dùng trạng thái giao diện làm chứng cứ authorization

Frontend có thể ẩn một nút nếu `role !== "admin"`, dùng route guards, hoặc đặt `isAdmin` trong state. Các kiểm tra này giúp UX, nhưng không thay thế **server authorization**.

```tsx
function AdminPanel({ canDelete }: { canDelete: boolean }) {
  return (
    <div>
      {canDelete && <button>Xóa tài nguyên</button>}
    </div>
  );
}
```

Điều kiện ở trên chỉ quyết định **nút có được hiển thị không**. Backend `DELETE /api/documents/:id` vẫn cần xác định principal từ thông tin đăng nhập đáng tin và kiểm tra tài liệu thuộc phạm vi được phép:

```ts
// Pseudocode minh họa: auth middleware và repository do app cung cấp.
app.delete("/api/documents/:id", requireAuth, async (req, res) => {
  const id = req.params.id;
  if (!isValidDocumentId(id)) {
    return res.status(400).json({ error: "INVALID_ID" });
  }

  const document = await db.documents.findById(id);
  if (!document) {
    return res.status(404).json({ error: "NOT_FOUND" });
  }

  const allowed = await accessPolicy.canDelete(req.user, document);
  if (!allowed) {
    return res.status(403).json({ error: "FORBIDDEN" });
  }

  await db.documents.deleteByIdWithPolicy(document.id, req.user);
  return res.status(204).end();
});
```

Phương thức `deleteByIdWithPolicy` đại diện cho thao tác persistence có kiểm tra quyền/ràng buộc tại thời điểm ghi, tránh chỉ dựa vào kết quả đọc trước đó khi tài nguyên có thể thay đổi đồng thời. Với hệ đa tenant, chính sách cần kiểm tra **principal + action + tài nguyên + tenant + trạng thái**, không tin `tenantId` do client tự gửi. Khi cần, dùng transaction, atomic predicate hoặc row-level security để tránh race condition giữa kiểm tra quyền và cập nhật.

### ID hợp lệ vẫn có thể không được phép

Một UUID có cú pháp hoàn hảo không mang thông tin rằng người gọi được phép xem hoặc xóa object đó. Đây là nguyên nhân thường gặp của **broken object-level authorization (BOLA/IDOR)**. Đừng coi lỗi này là “thiếu validation regex”; phải sửa **authorization dựa trên dữ liệu và principal có thẩm quyền**.

### CORS không phải access control của API

**CORS** điều khiển khả năng browser đọc response cross-origin trong những trường hợp phù hợp và hành vi preflight; nó **không xác thực người dùng** và không ngăn mọi request được gửi từ client khác. Không dùng “chỉ cho phép origin của frontend” như căn cứ bỏ xác thực/phân quyền API.

Với endpoint thay đổi trạng thái dùng cookie authentication, cần xem xét **CSRF**: SameSite cookies, anti-CSRF token hoặc kiểm tra Origin/Referer theo kiến trúc và chính sách, cùng xác thực/ủy quyền trên server. Bảo vệ CSRF **không** làm thay parameter binding, output encoding hoặc kiểm tra quyền trên tài nguyên.

## 12. Hidden input, localStorage, JWT payload và dữ liệu do client tự tuyên bố

Những nguồn sau thường gây nhầm lẫn:

| Dữ liệu | Điều server có thể tin? | Thiết kế đúng |
| --- | --- | --- |
| Hidden field `ownerId` | **Không**; giá trị do client gửi | Lấy owner từ session/principal |
| Disabled `price` | **Không**; client có thể gửi giá khác | Lấy từ catalogue/pricing service |
| `localStorage.role` | **Không**; storage do môi trường client kiểm soát | Server xác định quyền từ principal/policy |
| JWT claims ở frontend | Chỉ là dữ liệu đọc được ở client | Server **xác minh chữ ký, issuer, audience, hạn dùng, policy** trước khi tin token |
| `tenantId` trong request | Không tự có thẩm quyền | Check quyền tenant và liên hệ với tài nguyên |
| `approved=true` trong body | Không có giá trị phê duyệt | Approval do actor/cơ chế có thẩm quyền quyết định |
| `clientValidated=true` | Không chứng minh đã validate | Server tự validate |
| Field `htmlSafe=true` | Không chứng minh đã sanitize | Sanitizer và HTML sink policy do ứng dụng quyết định |

**Lưu ý JWT:** việc giải mã payload JWT ở client hoặc ở server **không phải xác minh chữ ký**. Server chỉ được dựa vào claim sau khi xác thực token theo cơ chế được triển khai và kiểm tra các điều kiện cần thiết; ngoài ra quyền còn có thể thay đổi sau lúc token được phát. Không dùng một claim chỉ do JSON body khai báo để thay thế token đã được kiểm chứng.

### Không tin browser state ngay cả khi state ban đầu do server gửi

Một SPA có thể khởi tạo state từ server, nhưng state sống trong môi trường client có thể bị sửa. Nó phù hợp để hiển thị nút/chế độ làm việc, **không phải nguồn phê duyệt cuối** cho thanh toán, xóa dữ liệu hay cấp quyền.

## 13. Canonicalization và parser mismatch: validate sai biểu diễn vẫn nguy hiểm

Một request có thể được parse qua nhiều lớp: URL decoding, JSON parsing, Unicode normalization, business validation, database driver, HTML encoder và browser parser. Một hệ thống có thể mắc lỗi khi **validate một biểu diễn nhưng sử dụng biểu diễn khác**:

```text
Client input
  → URL decode
  → API parser
  → Normalize/canonicalize theo contract
  → Validate kiểu và semantic constraints
  → Sử dụng qua API phù hợp với interpreter
  → Output encode đúng browser context
```

Không nên coi sơ đồ là lý do “decode càng nhiều lần càng tốt”. **Double decoding** hoặc canonicalization sai thứ tự có thể tạo biến thể input mới sau khi validation. Cần xác định rõ ở ranh giới nào chuỗi được giải mã và đảm bảo các bước sau **không tự thay đổi ý nghĩa mà bỏ qua kiểm tra trước đó**.

### Ví dụ path và Unicode

Nếu API nhận tên file, frontend có thể chặn ký tự `/` hoặc `..`, nhưng server vẫn phải:

- Không nhận raw filesystem path từ client khi có thể; dùng ID nội bộ.
- Xác định root/workspace và kiểm tra quyền trên file thực tế.
- Xem xét URL decoding, separator theo hệ điều hành, Unicode normalization, symlink và race condition.
- Không chỉ dựa vào regex dành cho browser để ngăn path traversal ở backend.

Với username, một hệ thống có thể cần chuẩn hóa case/Unicode để tránh tài khoản trùng; chính sách canonicalization phải **nhất quán giữa tạo, đăng nhập, tra cứu và phân quyền**, đồng thời tránh làm mất những khác biệt cần thiết trong dữ liệu.

### Parser mismatch và injection

Ví dụ một frontend chỉ cho phép ký tự alphanumeric trong `sortBy`, nhưng backend dùng `sortBy` để tạo SQL identifier. Regex alphanumeric vẫn có thể cho một cột không được phép, ví dụ cột nội bộ. Cần **mapping allowlist từ enum nghiệp vụ sang identifier literal của code**, không đưa một string “trông sạch” vào query structure.

```ts
const SORT_COLUMNS = {
  newest: "created_at",
  price: "unit_price",
  name: "display_name",
} as const;

type SortKey = keyof typeof SORT_COLUMNS;

function resolveSortColumn(untrustedKey: unknown) {
  if (typeof untrustedKey !== "string" ||
      !Object.prototype.hasOwnProperty.call(SORT_COLUMNS, untrustedKey)) {
    throw new Error("INVALID_SORT");
  }
  return SORT_COLUMNS[untrustedKey as SortKey];
}
```

Ở đây ứng dụng chỉ có thể chọn **ba identifier do code kiểm soát**; query builder/driver vẫn phải được dùng đúng cách. Nếu cột cần thay đổi theo vai trò hoặc dữ liệu tenant, phải áp thêm authorization policy. Không cho rằng kiểm tra chuỗi ở frontend có thể thay thế mapping ở backend.

## 14. File upload và dữ liệu lớn: frontend chọn file không bảo vệ backend

Một form upload có thể có `accept="image/png,image/jpeg"`, giới hạn file size bằng JavaScript hoặc chỉ hiển thị nút upload khi user có quyền. **Đây đều không phải bằng chứng đủ về nội dung file hoặc quyền thao tác.**

```html
<input type="file" accept="image/png,image/jpeg" />
```

Thuộc tính `accept` hỗ trợ lựa chọn tệp trong UI, nhưng một client khác vẫn có thể gửi bytes bất kỳ với tên file hoặc `Content-Type` tùy chọn. Server cần xem **metadata và dữ liệu thực tế** theo contract.

### Luồng xử lý upload an toàn hơn

1. Xác thực người gọi, kiểm tra action upload và quota/tài nguyên đích.
2. Giới hạn **request bytes, số lượng file, thời gian đọc và concurrency** ở gateway/server, không chờ đọc toàn bộ file vào RAM mới kiểm tra.
3. Kiểm tra content-type theo policy nhưng **không tin chỉ MIME do client cung cấp**; kiểm tra file signature/parse bằng thư viện phù hợp với định dạng được phép.
4. Lưu bằng **tên/ID do server sinh**, trong vùng không tự thực thi mã và quyền filesystem phù hợp; tên file gốc chỉ là metadata.
5. Nếu tạo thumbnail, giải nén, chuyển định dạng hoặc đọc metadata bằng tool ngoài, giới hạn process, filesystem/network và bảo vệ command/argument injection.
6. Nếu file trở thành HTML, Markdown, SVG, PDF hoặc template được browser xem, xác định cách **serve và sanitize/encode** phù hợp; tránh để nội dung upload trở thành script của cùng origin ứng dụng.
7. Khi file độc hại hay sai policy, không trả raw parser exception hoặc chuyển sang parser quyền cao như fallback.

**Đừng đồng nhất file extension với file type.** Một đường dẫn `photo.png` và HTTP header `image/png` vẫn có thể mang nội dung sai, quá lớn hoặc cấu trúc khiến parser có lỗi. Với loại định dạng phức tạp (archive, SVG, office), cần chính sách riêng về parser, macro/script, embedded content, decomposition bomb và egress. Frontend validation chỉ giúp tránh các file sai thông thường trước khi upload.

### Tên file cũng là untrusted text

Tên file từ upload có thể được hiển thị trong dashboard, lưu DB, gửi email hoặc đưa vào dòng lệnh xử lý. Không dùng tên này làm HTML raw, shell argument với option parsing không kiểm soát hoặc filesystem path tùy ý. Một giá trị có thể được lưu bằng prepared SQL nhưng tạo **second-order injection** khi worker dùng nó về sau.

## 15. Worker, queue và third-party API: validation phải đặt tại mọi điểm vào có thẩm quyền

Nhiều hệ thống có frontend, backend và worker:

```mermaid
flowchart LR
    A["Frontend form validation"] --> B["HTTP API"]
    X["Automation / webhook / API client"] --> B
    B --> C["Schema + principal + business policy"]
    C --> D[("Queue / Database")]
    D --> E["Worker"]
    E --> F["Parser / renderer / command"]
    F --> G["HTML / email / PDF / storage"]
```

Backend phải validate request trước khi chấp nhận nó. Nhưng worker cũng không được cho rằng mọi message trong queue đều có provenance đáng tin, nhất là khi:

- Queue nhận dữ liệu từ webhook/đối tác hoặc nhiều service có quyền khác nhau.
- Một bản ghi đã được lưu từ nhiều phiên bản frontend/backend.
- Database có thể chứa nội dung do người dùng khác hoặc admin nhập.
- Worker tái sử dụng một trường trong context mới, chẳng hạn tên file được đưa vào shell hoặc text đưa vào template source.
- Authorization có thể thay đổi kể từ lúc message được tạo.

Worker cần **hợp đồng message**, xác thực provenance nếu kiến trúc yêu cầu, version/schema, quyền tác vụ và giới hạn tài nguyên. Khi gọi một interpreter mới, phải kiểm soát ranh giới của interpreter đó. Việc API đã validate chuỗi `description` là text không giúp gì nếu worker lại coi `description` là code template.

### Tránh xem dữ liệu lấy từ chính server là trusted HTML

Một API nội bộ có thể trả comment lưu trong DB. Frontend nhận qua `fetch` rồi dùng `innerHTML`: lỗ hổng DOM XSS xảy ra khi client render, dù server đã kiểm tra rằng `comment` là string dài tối đa 1.000 ký tự. Cần **text rendering hoặc HTML sanitizer**, không chỉ backend string schema.

Vì vậy câu đầy đủ là:

> **Client-side validation không thay server validation, và server validation cũng không thay output encoding/authorization tại nơi sử dụng.**

## 16. Xử lý lỗi, quota và retry: không “nới” quy tắc để request chạy được

Khi input không hợp lệ hoặc backend không thể xác minh quyền, hệ thống nên trả lỗi rõ ràng, không đổi sang một chế độ bỏ qua kiểm tra.

| Sự cố | Hành vi phù hợp | Anti-pattern |
| --- | --- | --- |
| JSON body sai kiểu hoặc field lạ | `400`/`422` theo API contract, không xử lý tiếp | Tự ép object thành string và chấp nhận |
| Chưa xác thực | `401` theo cơ chế auth | Dựa vào `isLoggedIn=true` ở client |
| Không có quyền tài nguyên | `403` hoặc không tiết lộ tài nguyên theo policy | “Frontend đã ẩn nút nên server không check” |
| Object không tồn tại | `404` khi phù hợp | Dùng ID từ user để truy vấn không giới hạn |
| File quá lớn | `413` hoặc lỗi quota phù hợp | Đọc toàn file vào memory rồi mới giới hạn |
| Backend phụ thuộc lỗi/timeout | Báo lỗi dịch vụ có kiểm soát | Cho phép thao tác mà không cần authz |
| HTML sanitizer bị lỗi | Render plain text hoặc reject theo contract | Render raw HTML để tránh mất nội dung |
| Query chạy quá tốn tài nguyên | Limit, timeout, rate limit | Bỏ mọi giới hạn khi client retry |

**Rate limiting** nên áp dụng tại server/gateway theo danh tính, IP hoặc chính sách phù hợp để giảm abuse; bộ đếm chỉ đặt trong JavaScript có thể bị bỏ qua. Với thao tác ghi nhạy cảm, cân nhắc idempotency key và transaction để retry không tạo side effect trùng. Tuy nhiên idempotency key do client gửi **không tự cấp quyền** và phải được scope theo principal/resource.

### Tránh gửi diagnostic nhạy cảm tới frontend

Response lỗi nên dùng mã ổn định và có thể có correlation ID, thay vì trả raw SQL, LDAP, shell stderr, stack trace, đường dẫn nội bộ hoặc dữ liệu người dùng khác. Client có thể hiển thị thông báo hữu ích theo mã lỗi. Các log server cũng cần hạn chế PII, token, raw HTML/script và những chuỗi có thể gây log forging.

### Client UX vẫn nên tốt

Không cần loại bỏ frontend validation. Nó có lợi cho trải nghiệm, giảm request lỗi và hỗ trợ accessibility khi triển khai đúng. Hãy dùng cùng định nghĩa contract được chia sẻ nếu phù hợp, nhưng **đừng đặt bất kỳ quyết định quyền cuối cùng nào trong browser**. Server luôn có cơ chế xác minh độc lập.

## 17. Ma trận kiểm thử: bypass UI và kiểm tra bảo vệ tại sink

Một bộ kiểm thử hiệu quả cần **gửi request trực tiếp tới API** và kiểm tra side effects, không chỉ thử thao tác với form. Phân biệt ba nhóm: **input contract**, **authorization/business invariant** và **interpreter/output safety**.

| Kịch bản | Đầu vào/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Form gửi dữ liệu hợp lệ | Username hoặc số lượng đúng contract | Thành công nếu đủ quyền |
| Request trực tiếp bỏ qua JS | Body không qua form | Backend vẫn validate đầy đủ |
| Field bắt buộc bị thiếu | Không có `productId` | Reject trước DB write |
| Sai JSON type | `quantity = "3"` khi schema đòi number | Reject hoặc parse theo contract rõ, không tin TS type |
| Số ngoài miền | `quantity = -1` hoặc rất lớn | Reject tại backend |
| Field lạ | `isAdmin = true`, `unitPrice = 0` | Strict schema/explicit assignment; không lưu field lạ |
| Hidden field bị thay | `ownerId` khác principal | Server sử dụng identity đáng tin |
| Disabled action được gọi trực tiếp | User thường gửi request xóa | Authorization deny, không xóa |
| UUID tài nguyên khác tenant | ID hợp lệ nhưng sai owner | Deny/no data leakage |
| Sort field không được phép | `sortBy = internalSecret` | Mapping allowlist từ backend |
| Text chứa ký tự SQL | Dấu nháy, dấu chấm phẩy | Được xử lý như data; query parameterization |
| Text chứa HTML | `<b>Sample</b>` | Render như text nếu không có rich HTML feature |
| DOM source từ URL | `title` chứa HTML-like text | `textContent` không tạo element ngoài ý định |
| Message sai origin | `postMessage` từ origin lạ | Handler bỏ qua |
| Message đúng origin, sai schema | `text` là object hoặc quá dài | Reject trước DOM update |
| URL không được phép | Scheme/host ngoài policy | Không gắn vào navigation/link sink |
| Uploaded file type sai | Header nói image nhưng bytes không phù hợp | Server không tin MIME/extension |
| File vượt giới hạn | Body rất lớn | Quota áp dụng ngay ở streaming/gateway |
| Content từ DB/queue | Raw user text được đọc lại sau đó | Không nâng thành template/shell/HTML source |
| Backend lỗi sanitizer | Rich HTML không được làm sạch | Không fallback raw HTML |
| Server lỗi xác thực/phân quyền | Dependency timeout | Không chuyển thành ALLOW |
| JSON có Unicode/encoding lạ | Chuỗi đã qua các bước normalize | Không validate trước rồi decode thành giá trị khác |
| API thành công nhưng side effect sai | DB ghi owner/price ngoài policy | Test fail khi có ghi trái quyền |
| Frontend thiếu validation | Browser cũ hoặc disabled JS | Backend vẫn bảo vệ được tất cả đường quan trọng |

### Test các response theo ngữ cảnh

Một API có thể trả data đúng schema, nhưng frontend dùng `innerHTML` thì vẫn nguy hiểm. Hãy có **browser integration tests** xác nhận DOM cuối cùng không chứa element hoặc event handler ngoài ý định. Đồng thời test từ server rằng request không hợp lệ không khiến database ghi, queue publish, gửi email hoặc gọi shell/DB query nguy hiểm.

## 18. Viết regression tests thực tế

### 18.1. Unit test contract của server, không chỉ validation UI

Một test unit nhỏ với Node.js + Zod cho thấy **request body do client tạo không được tin**:

```ts
import assert from "node:assert/strict";
import test from "node:test";
import { z } from "zod";

const CreateOrder = z.object({
  productId: z.string().uuid(),
  quantity: z.number().int().min(1).max(10),
}).strict();

const id = "912c18e3-89a3-437c-9f0f-a7b74aa0d3c1";

test("chấp nhận body đúng contract", () => {
  assert.equal(CreateOrder.safeParse({
    productId: id, quantity: 2,
  }).success, true);
});

test("không tin field khác dù frontend không gửi", () => {
  assert.equal(CreateOrder.safeParse({
    productId: id,
    quantity: 2,
    isAdmin: true,
  }).success, false);
});

test("không chấp nhận giá trị sai type/range", () => {
  assert.equal(CreateOrder.safeParse({
    productId: id, quantity: "2",
  }).success, false);
  assert.equal(CreateOrder.safeParse({
    productId: id, quantity: -5,
  }).success, false);
});
```

Test này xác minh **schema**, chưa chứng minh kiểm tra quyền trên product/owner, giá từ server hoặc DB transaction. Để kiểm chứng những điều đó, cần test controller/service với principal và repository tương ứng.

### 18.2. API integration test: gọi trực tiếp và không có side effect

Ví dụ cấu trúc bài test với một HTTP test client như Supertest (pseudocode phụ thuộc app):

```ts
// Pseudocode: app và testDb/testAuth được khởi tạo ở test harness.
const response = await request(app)
  .post("/api/orders")
  .set("Authorization", "Bearer " + testUserToken)
  .send({
    productId: validProductId,
    quantity: 3,
    unitPrice: 0,
    ownerId: anotherUserId,
  });

assert.equal(response.status, 400);
assert.equal(await testDb.orders.count(), 0);
```

Điểm chính là test gửi **payload mà form không bao giờ tạo**, yêu cầu backend từ chối field lạ và xác minh **không có đơn hàng bị ghi**. Nếu policy của API chọn “bỏ qua field lạ” thay vì reject, test phải xác nhận `unitPrice` và `ownerId` **không bao giờ được lưu theo giá trị do client gửi**; lựa chọn strict/reject hay strip phụ thuộc contract, nhưng không được vô tình ghi giá/owner ngoài chính sách.

Với authorization, tạo hai tài khoản test: user A sở hữu document A, user B sở hữu document B; gọi endpoint sửa/xóa B bằng credential của A, sau đó kiểm tra database không đổi. Một lỗi API trả `403` nhưng đã sửa DB trước đó vẫn là test thất bại.

### 18.3. DOM test với dữ liệu giống HTML

Ví dụ JavaScript chạy trong browser test:

```js
const target = document.createElement("div");
const untrusted = "<strong>Xin chào</strong>";

target.textContent = untrusted;

if (target.textContent !== untrusted) {
  throw new Error("TEXT_CHANGED");
}
if (target.querySelector("strong") !== null) {
  throw new Error("UNTRUSTED_INPUT_BECAME_MARKUP");
}
```

Một test tương tự có thể chạy trên component React/Vue/Svelte bằng DOM assertions, bảo đảm nội dung của user hiển thị như text. Với rich HTML, cần test sanitizer theo policy và **DOM sau khi browser parse**; không chỉ so sánh một chuỗi đã sanitize.

### 18.4. Kiểm tra luồng dữ liệu bằng spy

Khi handler server sử dụng một repository, query builder, command runner hoặc template renderer, dùng spy/fake để xác minh:

- Request thiếu quyền **không gọi** thao tác ghi.
- Text từ client chỉ được chuyển thành **parameter/value** cho SQL, không nội suy vào query structure.
- Một tên file từ upload không điều khiển executable/flags/working directory.
- User comment không đi vào **template source** hoặc HTML raw sink chưa sanitize.
- Message sai origin/schema không kích hoạt DOM update hoặc network request.
- Khi dependency lỗi, kết quả authorization là ERROR/deny theo policy, **không mặc định ALLOW**.

Test không nên thực hiện lệnh phá hoại hoặc đọc secret thật để “chứng minh” injection. Với parser và sandbox cần kiểm tra đặc tính sâu, dùng test fixture cô lập và payload vô hại; ưu tiên bằng chứng **data flow + side effects** thay vì một chuỗi tấn công cụ thể.

## 19. Những quan niệm sai thường gặp

| Quan niệm | Giải thích đúng |
| --- | --- |
| “Form có `required` và `pattern` nên request đáng tin.” | Những thuộc tính này chỉ điều khiển UX trong browser |
| “Đã tắt nút Delete thì user không xóa được.” | Server phải kiểm tra quyền tại API; UI không phải authorization |
| “Role lưu trong localStorage do app tạo nên đáng tin.” | Client state có thể bị sửa; server xác minh principal/policy |
| “TypeScript đã khai báo type nên JSON luôn đúng.” | TypeScript compile-time không validate runtime input |
| “CORS chặn API caller không hợp lệ.” | CORS không thay xác thực/phân quyền và không ngăn mọi HTTP client |
| “Backend đã check string nên không thể SQL/XSS injection.” | Kiểu string không tách dữ liệu khỏi cú pháp interpreter |
| “Có parameterized SQL rồi thì comment an toàn để dùng `innerHTML`.” | SQL safety không bảo vệ browser DOM sink |
| “Dữ liệu từ API nội bộ luôn là HTML trusted.” | API có thể trả dữ liệu do user/đối tác khác tạo |
| “MIME/extension đã đúng ở frontend thì file an toàn.” | Server phải kiểm soát bytes/format/quota và tác vụ xử lý |
| “UUID hợp lệ nghĩa là user được phép truy cập.” | Cần object-level authorization |
| “Server validation đủ cho DOM XSS.” | Browser vẫn phải dùng safe DOM APIs và output handling |
| “Chặn vài ký tự đặc biệt là xong injection.” | Phòng vệ phải theo parser/context, không chỉ blacklist |
| “Sanitize HTML một lần rồi dùng ở mọi nơi.” | HTML fragment không tự an toàn cho JavaScript/CSS/URL contexts |
| “WAF/rate limit sửa lỗi validation.” | Đó là những lớp hỗ trợ, không thay server contract và safe sink |
| “Request đi qua queue nên worker không cần kiểm tra.” | Nội dung vẫn có thể không tin cậy và được dùng trong context mới |

### Sai lầm “chỉ cần dùng cùng schema ở frontend/backend”

Chia sẻ schema là cách tốt để giảm khác biệt UX và tiết kiệm bảo trì. Nhưng ngay cả khi frontend và backend cùng dùng Zod/JSON Schema:

- Backend vẫn phải **thực sự chạy validation** trước khi sử dụng dữ liệu.
- Authentication và authorization không được thay bằng schema.
- Giá, role, owner, trạng thái nghiệp vụ vẫn phải lấy từ nguồn có thẩm quyền.
- SQL/HTML/shell/template sinks vẫn phải áp dụng API an toàn theo ngữ cảnh.
- Các luồng khác như webhook/queue/file vẫn cần bảo đảm input contract.

Schema là một công cụ quan trọng, không phải **giấy chứng nhận toàn bộ request có quyền và không thể gây injection**.

## 20. Tình huống tự đánh giá

### Tình huống A — Ẩn nút xóa là đủ?

Frontend chỉ hiển thị nút xóa khi `user.role === "admin"`. Backend nhận `DELETE /api/items/:id` mà không kiểm tra role hoặc quyền sở hữu.

**Phân tích:** User có thể gọi trực tiếp API mà không cần nút. Cần server authentication và authorization cho action/tài nguyên, kiểm tra hiệu lực tại thời điểm ghi. Frontend role guard chỉ là UX.

### Tình huống B — Regex frontend đã loại dấu nháy

Form tìm kiếm không cho nhập dấu nháy, backend vẫn ghép tên sản phẩm vào SQL source rồi query.

**Phân tích:** Client khác có thể gửi dấu nháy hoặc một chuỗi làm thay đổi query. Ngay cả nếu server giữ regex, nối chuỗi vào SQL vẫn là anti-pattern. Dùng **parameterized query** và validate kích thước/contract riêng.

### Tình huống C — API validate body nhưng lưu mọi field

Server kiểm tra `username` có 3–24 ký tự, sau đó gọi repository với `req.body` nguyên vẹn. Request có `role="admin"`.

**Phân tích:** Validation chỉ kiểm tra một field nhưng chưa giới hạn **những field nào có quyền ghi**. Dùng strict schema hoặc mapping rõ ràng, và chỉ service có thẩm quyền mới được thay role.

### Tình huống D — Trang nhận API data rồi dùng `innerHTML`

Backend trả JSON `{"message":"<strong>Hello</strong>"}`; frontend chèn `message` vào `innerHTML` để hiển thị tiêu đề.

**Phân tích:** Dữ liệu API có thể bị người khác kiểm soát. Nếu chỉ là tiêu đề, dùng `textContent` hoặc framework interpolation. Không cần xóa dấu ngoặc nhọn hay cấm toàn bộ HTML input tại API để sửa vấn đề hiển thị này.

### Tình huống E — Validation đặt trong React Hook

React kiểm tra upload chỉ cho ảnh nhỏ hơn 2 MB, nhưng endpoint nhận multipart không giới hạn size hoặc type và gửi file cho một image converter.

**Phân tích:** Một client khác có thể tải bytes bất kỳ. Cần server quota/streaming limit, kiểm tra định dạng, lưu an toàn và cô lập converter. HTML `accept` và frontend file size check chỉ là lớp UX.

### Tình huống F — Token được decode ở browser

Frontend decode JWT rồi lưu `isAdmin` trong state, gửi `{"approved":true}` cho server để thực hiện thao tác đặc quyền.

**Phân tích:** Backend không được tin state/field do browser đưa ra. Nó phải xác minh token và kiểm tra quyền thực tế trên action/resource; không dựa vào việc frontend đã decode một claim.

### Tình huống G — Message từ iframe tin cậy

Một iframe đúng origin gửi `{"type":"notice","text":"<b>Xin chào</b>"}`. Parent page đã xác minh origin, nhưng dùng `innerHTML` với `text`.

**Phân tích:** Kiểm tra origin chưa biến payload thành HTML đáng tin; widget có thể chuyển tiếp dữ liệu từ user. Parent nên kiểm tra schema và dùng `textContent` vì contract là text. Nếu chủ động cho rich HTML, cần sanitizer và policy riêng.

### Tình huống H — Worker đọc dữ liệu đã “được validate”

API validate tên tệp là string dài tối đa 100, lưu vào DB. Worker lấy tên đó rồi nối vào shell command xử lý file.

**Phân tích:** Server schema validation không bảo vệ shell parser. Worker cần dùng file ID/path đã cấp quyền, executable/argv cố định và kiểm soát option/path. Đây là trường hợp **dữ liệu đổi ngữ cảnh** sau khi lưu.

## 21. Checklist triển khai và review

1. Mọi endpoint HTTP, WebSocket, webhook, message queue, file import và worker đều có **input contract server-side** phù hợp chưa?
2. Frontend validation có được xem là **UX**, không phải bằng chứng quyền hay điều kiện bypass backend không?
3. Backend có parse JSON/multipart/query/path theo schema, type, format, length/bytes và quota trước khi dùng không?
4. Field lạ hoặc field do server quản lý (`role`, `ownerId`, `price`, `status`) có bị từ chối/bỏ qua có chủ đích thay vì mass assignment không?
5. Principal có đến từ session/token được server xác minh, không lấy từ form/localStorage/body không?
6. Có kiểm tra **action + resource + tenant + trạng thái**, và có giải quyết race giữa check và write không?
7. Dynamic SQL/NoSQL operator/identifier, shell options, template source và expression/LDAP/XPath đều được kiểm soát theo parser cụ thể không?
8. Plain text có dùng escaping/framework interpolation/`textContent` thay vì raw HTML sink không?
9. HTML rich text có sanitizer, tag/attribute/URL allowlist, browser test và không bị nối raw input sau sanitize không?
10. URL trong `href`, navigation, fetch hoặc redirect có schema/host/scheme policy và egress nếu backend truy cập không?
11. `postMessage` listener có kiểm tra `origin`, `source`, type/schema, và đưa text vào DOM an toàn không?
12. CORS, CSRF, CSP và Trusted Types có được hiểu là **lớp hỗ trợ có mục đích riêng**, không thay authentication/authorization/sanitizer không?
13. File upload có kiểm tra byte size, format thực tế, filename/path, quyền và xử lý converter/archive an toàn không?
14. Unicode/URL decoding/normalization có nhất quán giữa validation và sử dụng, tránh double decoding không?
15. API lỗi, dependency timeout hoặc sanitizer failure có **fail closed**, không fallback tới quyền rộng hơn hoặc raw rendering không?
16. Rate limit/resource quotas và giới hạn request/output có thực thi phía server/gateway không?
17. Integration tests có **gọi API không qua UI** với field lạ, sai kiểu, sai quyền, cross-tenant, file lớn và HTML-like text không?
18. Browser tests có kiểm tra **DOM sau render**, không chỉ response body hoặc HTML source không?
19. Negative tests có xác minh **không có DB write, job publish, email, shell call hoặc mutation trái phép** khi request bị từ chối không?
20. Dữ liệu đọc lại từ DB, queue, external API hoặc AI có được coi là untrusted tại mỗi interpreter/sink không?
21. Logs và lỗi công khai có tránh raw secret, stack trace, query internals, token và dữ liệu cá nhân không?

## 22. Tổng kết

**Client-side validation không đủ vì browser không phải security boundary của backend.** HTML constraints, React/Vue/Angular validation, TypeScript type hay một nút bị ẩn chỉ tác động tới trải nghiệm và luồng giao diện bình thường. Mọi HTTP client khác vẫn có thể gửi payload tùy ý tới API.

Một thiết kế vững chắc yêu cầu:

- **Client:** validation để hỗ trợ người dùng; render text bằng safe DOM APIs, tránh JavaScript/HTML injection sinks không kiểm soát.
- **Server:** schema validation và giới hạn tài nguyên; principal được xác thực; authorization trên từng action và object; không tin field do client tự khẳng định.
- **Interpreter:** SQL parameterization, command argv, query/filter builder, trusted template source và contextual output encoding theo nơi sử dụng.
- **Downstream:** queue, database, worker, external services, email và PDF tiếp tục giữ trust boundary khi dữ liệu đổi ngữ cảnh.
- **Tests:** request trực tiếp bỏ qua UI, negative tests cho quyền và dữ liệu, kiểm tra side effects và DOM sau render.

**Ghi nhớ:** *Frontend validation giúp người dùng gửi dữ liệu đúng; backend và từng sink mới quyết định dữ liệu có được phép và có thể được diễn giải thế nào.* Khi kết hợp server-side validation, authorization và phòng vệ injection theo ngữ cảnh, hệ thống không còn phụ thuộc vào việc một trình duyệt cụ thể đã chạy JavaScript validation hay chưa.
