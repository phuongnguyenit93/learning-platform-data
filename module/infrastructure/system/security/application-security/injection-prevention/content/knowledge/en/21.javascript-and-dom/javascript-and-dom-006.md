# postMessage origin check

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích cơ chế giao tiếp giữa các cửa sổ, iframe hoặc popup bằng `window.postMessage`, và vì sao dữ liệu nhận qua sự kiện `message` phải được xem là **không tin cậy**.
- Phân biệt **`targetOrigin` phía gửi** với **`event.origin` phía nhận**; hiểu rằng cả hai bảo vệ những ranh giới khác nhau.
- Kiểm tra chính xác **origin, source, message type, schema, requestId, phiên giao tiếp và quyền thao tác** trước khi xử lý message.
- Phân tích rủi ro khi dùng `targetOrigin: "*"`, kiểm tra hostname bằng substring, bỏ qua protocol/port, tin `event.data` hoặc phản hồi bằng origin không kiểm soát.
- Xây luồng giao tiếp giữa parent và iframe bằng JavaScript/TypeScript có message contract, allowlist origin, `event.source` và xử lý dữ liệu bằng DOM API an toàn.
- Nhận diện trường hợp khó: popup đổi trang, iframe navigate sau khi khởi tạo, `about:blank`, `data:`, sandboxed iframe với **opaque origin** `"null"`, nhiều iframe cùng origin và IDN.
- Tách **origin check** khỏi **authorization**, **data validation**, **output encoding**, **HTML/DOM injection** và các biện pháp hạn chế quyền/thao tác.
- Thiết kế unit test, integration test hai origin thật và checklist code review cho `postMessage`.

Bài thuộc chương **JavaScript và DOM** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module bàn về injection khi dữ liệu không tin cậy được diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Ở đây, ranh giới quan trọng là **dữ liệu từ một browsing context khác → JavaScript/DOM logic trong trang nhận**. Dù API `postMessage` là cơ chế giao tiếp hợp lệ giữa các origin, việc tin một message sai nguồn hoặc đưa payload vào DOM sink có thể tạo lỗi bảo mật.

## 1. Vì sao cần `postMessage`?

Trình duyệt áp dụng **Same-Origin Policy** để giới hạn truy cập trực tiếp giữa các trang có origin khác nhau. Tuy nhiên, một website đôi khi cần trao đổi có kiểm soát với:

- Iframe thanh toán hoặc iframe hiển thị widget do đối tác vận hành.
- Popup đăng nhập, liên kết tài khoản hoặc hoàn tất một bước ủy quyền.
- Iframe được nhúng để xem trước tài liệu.
- Ứng dụng shell chứa micro-frontend của một origin khác.
- Trang chủ và công cụ quản trị được tách thành các origin.

`window.postMessage` cho phép gửi một giá trị theo cơ chế **structured clone** đến một window khác, kể cả khi hai window có origin khác nhau.

Ví dụ cấu trúc:

~~~text
https://app.example             https://widget.partner.example
┌──────────────────┐           ┌─────────────────────────────┐
│ Parent page      │           │ Embedded iframe             │
│                  │  message  │                             │
│ postMessage(...) ├──────────>│ addEventListener("message") │
│                  │ <─────────┤ postMessage(...)            │
└──────────────────┘  message  └─────────────────────────────┘
~~~

**Điểm cần nhớ:** Việc API cho phép **gửi** thông điệp không có nghĩa mọi thông điệp **nhận** được là đáng tin. Các window khác có thể gọi `postMessage` đến một window mà chúng có tham chiếu; trình duyệt gắn metadata giúp bên nhận xác định nguồn theo những đặc tính của thời điểm gửi.

## 2. Một message gồm những thành phần nào?

Ở phía gửi:

~~~js
targetWindow.postMessage(messageData, targetOrigin);
~~~

Ở phía nhận:

~~~js
window.addEventListener("message", (event) => {
  console.log(event.origin);
  console.log(event.source);
  console.log(event.data);
});
~~~

| Thành phần | Ý nghĩa | Chính sách |
| --- | --- | --- |
| `targetWindow` | Window được yêu cầu nhận message: iframe/popup/parent | Chọn đúng đối tượng window đã biết |
| `messageData` | Payload được structured-clone khi gửi | Không gửi secret hoặc quyền ngoài mục đích |
| `targetOrigin` | Origin bắt buộc của **trang đích tại lúc gửi** | Chỉ định chính xác khi có thể |
| `event.origin` | Origin của **bên gửi tại thời điểm gọi postMessage** | So sánh exact với allowlist tin cậy |
| `event.source` | Tham chiếu tới window nguồn, khi được cung cấp | Đối chiếu window cụ thể đã kỳ vọng |
| `event.data` | Nội dung do bên gửi kiểm soát | Validate schema, action, giới hạn và quyền |
| `event.ports` | Các MessagePort được transfer kèm | Kiểm soát lifecycle/năng lực, không tin mặc định |

Bốn ý quan trọng:

1. `origin` là **thuộc tính nguồn được trình duyệt gắn vào message event**, không phải trường `origin` do client tự nhét trong `event.data`.
2. `event.source` xác định **window**, không tự chứng minh mã chạy trong window đó vẫn là mã đáng tin sau điều hướng.
3. `event.data` vẫn là **dữ liệu không tin cậy**, ngay cả khi event.origin đúng.
4. Dấu `*` trong `targetOrigin` không có tác dụng xác thực; nó nới điều kiện chấp nhận origin ở phía đích.

## 3. Origin chính xác là gì?

Với URL web HTTP(S), origin về cơ bản gồm **scheme, hostname và port có hiệu lực**.

Ví dụ:

| URL | Origin chuẩn hóa | Có cùng origin với `https://app.example`? |
| --- | --- | --- |
| `https://app.example/home` | `https://app.example` | Có |
| `https://app.example/order?id=1` | `https://app.example` | Có |
| `https://app.example:443/home` | `https://app.example` | Có, cổng HTTPS mặc định |
| `http://app.example/home` | `http://app.example` | Không, scheme khác |
| `https://app.example:8443/home` | `https://app.example:8443` | Không, port khác |
| `https://shop.app.example/home` | `https://shop.app.example` | Không, subdomain khác |
| `https://app.example.attacker.test` | `https://app.example.attacker.test` | Không, hostname khác |

**Path, query string và fragment không thuộc origin.** Nếu cần giới hạn widget ở một trang cụ thể của cùng origin, origin check **không** chứng minh người gửi đang ở path nào. Bạn cần kiểm soát trang được cấp quyền, giao thức handshake/capability, phiên làm việc hoặc kiến trúc tách origin theo mức tin cậy.

Không dùng so sánh prefix/suffix của chuỗi URL hoặc hostname để thay cho origin exact.

## 4. Origin check bảo vệ điều gì?

Giả sử parent ở `https://app.example` chỉ nhận kết quả từ iframe đối tác ở `https://widget.partner.example`.

Một receiver chỉ nên chấp nhận nếu:

~~~js
event.origin === "https://widget.partner.example"
~~~

So sánh exact sẽ từ chối:

- `http://widget.partner.example` (scheme khác).
- `https://widget.partner.example:8443` (port khác).
- `https://widget.partner.example.attacker.test` (hostname không phải origin đã duyệt).
- `https://other.partner.example` (subdomain khác).
- `"null"` (opaque origin, không mang danh tính host cần chấp nhận).

Nhưng origin check **không tự xác minh** message có đúng chức năng, quyền sử dụng, giá trị hợp lệ hay không. Một origin đối tác hợp lệ có thể gửi sai type, bị XSS, bị cấu hình sai hoặc có nhiều widget với các quyền khác nhau. Vì vậy origin là **một lớp**, không phải toàn bộ quyết định tin cậy.

## 5. Anti-pattern: không kiểm tra `event.origin`

Ví dụ cố ý không an toàn:

~~~js
window.addEventListener("message", (event) => {
  document.querySelector("#status").innerHTML = event.data.message;
});
~~~

Có hai lỗi độc lập:

1. **Không kiểm tra nguồn**: bất kỳ window nào có thể gửi message tới receiver có thể tác động nội dung này.
2. **Dùng HTML parsing sink**: `event.data.message` bị chuyển thành markup qua `innerHTML`, thay vì hiển thị như text.

Một cách an toàn hơn trong trường hợp chỉ cần thông báo chữ:

~~~js
const TRUSTED_ORIGIN = "https://widget.partner.example";
const partnerFrame = document.querySelector("#partner-frame");

window.addEventListener("message", (event) => {
  if (event.origin !== TRUSTED_ORIGIN) return;
  if (event.source !== partnerFrame?.contentWindow) return;

  const data = event.data;
  if (!data || typeof data !== "object" || Array.isArray(data)) {
    return;
  }
  if (data.type !== "STATUS_TEXT" ||
      typeof data.message !== "string" ||
      data.message.length > 200) {
    return;
  }

  document.querySelector("#status").textContent = data.message;
});
~~~

Ví dụ này minh họa sự phân tách **nguồn + cấu trúc + sink**. Với ứng dụng thực, cần thêm ràng buộc field thừa, phiên giao tiếp, quyền nhận message type, giới hạn tần suất và xử lý null DOM đúng cách.

## 6. Kiểm tra origin phải chính xác, không dùng substring

Một số kiểm tra dễ sai:

~~~js
// CỐ Ý KHÔNG AN TOÀN: chuỗi dài hơn có thể chứa domain tin cậy.
if (event.origin.includes("partner.example")) {
  handle(event.data);
}
~~~

~~~js
// CỐ Ý KHÔNG AN TOÀN: prefix không định danh chính xác origin.
if (event.origin.startsWith("https://partner.example")) {
  handle(event.data);
}
~~~

~~~js
// CỐ Ý KHÔNG AN TOÀN: chỉ kiểm hostname có thể bỏ qua scheme/port.
if (new URL(event.origin).hostname === "widget.partner.example") {
  handle(event.data);
}
~~~

Các cách trên có thể chấp nhận origin không thuộc danh sách được duyệt hoặc thiếu thông số scheme/port mà policy yêu cầu.

Hướng ưu tiên:

~~~js
const ALLOWED_ORIGINS = new Set([
  "https://widget.partner.example",
  "https://checkout.partner.example"
]);

function isAllowedOrigin(origin) {
  return ALLOWED_ORIGINS.has(origin);
}
~~~

**Chỉ đưa những origin thực sự cùng quyền vào cùng allowlist.** Nếu widget xem báo cáo và widget thanh toán có quyền khác nhau, nên dùng **policy theo message type và window**, không chỉ một Set chung.

## 7. Cấu hình origin theo môi trường, không theo dữ liệu client

Trong code production, frontend có thể chạy trên development, staging và production:

~~~text
Development: https://app.dev.example
Staging:     https://app.staging.example
Production:  https://app.example
~~~

Không dùng `window.location.origin` làm mặc định cho **origin của đối tác** nếu đối tác không cùng origin. Không nhận giá trị allowlist origin từ query parameter hoặc `event.data.origin` do bên gửi tự khai báo.

Nên:

- Cấu hình exact origin của từng đối tác theo môi trường triển khai.
- Kiểm tra hostname, protocol và port trước khi phát hành cấu hình.
- Không thêm `http://localhost:*` hoặc `*` vào production allowlist cho tiện debug.
- Không chấp nhận một origin chỉ vì nó chia sẻ domain cha.
- Nếu cần nhiều origin, định nghĩa **bản đồ quyền theo origin và action**.
- Khi thay đổi tenant/đối tác, cập nhật policy ở server hoặc manifest tin cậy, không lấy raw domain từ request.

## 8. `targetOrigin` ở phía gửi

Bên gửi thường viết:

~~~js
iframe.contentWindow.postMessage(
  { type: "INIT", locale: "vi" },
  "https://widget.partner.example"
);
~~~

`targetOrigin` ở đây có mục đích: trình duyệt chỉ phát message tới target window nếu **origin hiện tại của window đích** khớp điều kiện. Nếu iframe đã navigate sang một origin khác, message không nên được gửi cho trang đó.

Ngược lại:

~~~js
// KHÔNG NÊN khi payload nhạy cảm.
iframe.contentWindow.postMessage(
  { type: "INIT", accountInfo: sensitiveData },
  "*"
);
~~~

Với `"*"`, trình duyệt không yêu cầu origin đích khớp origin đã được phê duyệt. Một window có thể đổi trang qua thời gian; nếu nội dung đích lúc gửi không còn là đối tác, dữ liệu có nguy cơ bị gửi sai nơi.

**Quy tắc:** Khi biết origin đích, **truyền exact origin string**. Đừng dùng wildcard chỉ để bỏ qua lỗi tích hợp.

## 9. Phân biệt `targetOrigin` với `event.origin`

| Thuộc tính | Bên sử dụng | Câu hỏi | Nếu bỏ qua |
| --- | --- | --- | --- |
| `targetOrigin` | **Sender** gọi `postMessage` | Message có thể được chuyển tới origin nào? | Dữ liệu gửi sai origin sau điều hướng hoặc nhầm window |
| `event.origin` | **Receiver** ở `message` handler | Bên gửi đến từ origin nào? | Nhận chỉ thị từ origin ngoài allowlist |
| `event.source` | **Receiver** | Window nào thực sự gửi? | Một window khác cùng origin có thể giả vai trò |
| `event.data` schema | **Receiver** | Message yêu cầu hành vi nào, payload có hợp lệ không? | Thực thi hành vi ngoài hợp đồng hoặc tạo DOM injection |
| Authorization | **Application** | Principal/tenant/role có được thực hiện hành vi không? | Hành động vượt quyền dù origin hợp lệ |

Một bên gửi đúng `targetOrigin` **không buộc phía nhận tự kiểm tra origin**. Một receiver có kiểm tra `event.origin` **không ngăn những sender khác dùng `targetOrigin: "*"` để làm lộ dữ liệu**.

Hai phía đều phải làm phần của mình.

## 10. Kiểm tra `event.source`: đúng window cụ thể

Nếu parent nhúng hai iframe khác nhau, cả hai có thể chạy trên cùng origin; hoặc nhiều popup cùng origin có thể tồn tại. Một receiver chỉ dựa vào origin sẽ không phân biệt được **bên nào được quyền gửi message type nào**.

Ví dụ:

~~~js
const shippingFrame = document.getElementById("shipping-frame");
const billingFrame = document.getElementById("billing-frame");

const SHIPPING_ORIGIN = "https://widget.partner.example";
const BILLING_ORIGIN = "https://billing.partner.example";

window.addEventListener("message", (event) => {
  if (event.origin === SHIPPING_ORIGIN &&
      event.source === shippingFrame?.contentWindow) {
    handleShippingMessage(event.data);
    return;
  }

  if (event.origin === BILLING_ORIGIN &&
      event.source === billingFrame?.contentWindow) {
    handleBillingMessage(event.data);
  }
});
~~~

**Không dùng `event.source` một mình.** Một iframe có thể navigate từ trang tin cậy sang trang không tin cậy nhưng vẫn tương ứng với một tham chiếu WindowProxy. Chỉ kiểm tra source mà bỏ origin là thiếu ràng buộc.

**Không dùng `event.origin` một mình** khi origin đó có nhiều page/app với các vai trò khác nhau và bạn cần xác định frame/popup cụ thể.

## 11. Structured clone không có nghĩa payload đã được xác minh

`postMessage` dùng cơ chế **structured clone** cho dữ liệu hỗ trợ bởi API, nên payload có thể là string, object, array, ArrayBuffer và các kiểu thích hợp. Đây **không phải** cơ chế xác thực nguồn hoặc validation nghiệp vụ.

Ví dụ receiver nhận:

~~~js
window.addEventListener("message", event => {
  // event.data có thể là object, string, null, array...;
  // không giả định là object với field mong muốn.
});
~~~

Một schema có thể định nghĩa:

~~~json
{
  "type": "WIDGET_RESIZE",
  "requestId": "req_ab12",
  "height": 420
}
~~~

Các điều kiện hợp đồng:

- `type` là một enum được phê duyệt.
- `requestId` là chuỗi đúng format và khớp phiên giao tiếp.
- `height` là số nguyên trong giới hạn UI được phép.
- Không có field ngoài schema.
- Chỉ origin + source đã cấp phép cho action `WIDGET_RESIZE` mới được xử lý.
- Có rate limiting nếu message có thể được gửi liên tục.

Dù origin đúng, một message như `{"type":"WIDGET_RESIZE","height":999999}` vẫn phải bị từ chối hoặc giới hạn theo policy.

## 12. Một validator hẹp trong JavaScript

~~~js
const ALLOWED_KEYS = new Set(["type", "requestId", "height"]);

function isPlainObject(value) {
  if (value === null || typeof value !== "object" ||
      Array.isArray(value)) {
    return false;
  }

  const proto = Object.getPrototypeOf(value);
  return proto === Object.prototype || proto === null;
}

function isResizeMessage(data) {
  if (!isPlainObject(data)) return false;

  const keys = Object.keys(data);
  if (keys.length !== 3 ||
      !keys.every(key => ALLOWED_KEYS.has(key))) {
    return false;
  }

  return data.type === "WIDGET_RESIZE" &&
    typeof data.requestId === "string" &&
    /^req_[A-Za-z0-9_-]{1,48}$/.test(data.requestId) &&
    Number.isInteger(data.height) &&
    data.height >= 160 &&
    data.height <= 1200;
}
~~~

Cơ chế:

1. Bỏ qua `null`, array và các kiểu không phải object.
2. Từ chối field ngoài contract, giúp phát hiện payload khác dự tính.
3. Giới hạn type, identifier và giá trị số.
4. Không thực thi một method/function nào theo tên field từ client.
5. Dữ liệu hợp lệ vẫn **chưa được xử lý** cho tới khi kiểm origin/source và kiểm phiên.

**Giới hạn:** `isPlainObject` là minh họa validation; payload phức tạp có thể có đặc tính khác khi qua structured clone. Với hợp đồng đa loại, nên dùng schema validator đã được kiểm chứng và quyết định rõ cách xử lý typed arrays, transferable objects và nested objects. Không hợp nhất raw payload vào object state/config đặc quyền.

## 13. Luồng hoàn chỉnh: Parent gửi INIT, iframe trả kích thước

Giả định một parent tại `https://app.example` nhúng iframe tại `https://widget.partner.example`. Công cụ chỉ cần:

- Parent gửi `INIT` với `requestId` và ngôn ngữ.
- Iframe phản hồi `WIDGET_RESIZE` với chiều cao hợp lệ.
- Parent cập nhật thuộc tính style **có kiểu số**, không thực thi script hoặc HTML do iframe cung cấp.

### 13.1. HTML parent

~~~html
<iframe
  id="partner-widget"
  title="Partner widget"
  src="https://widget.partner.example/embed"
  referrerpolicy="strict-origin-when-cross-origin"
></iframe>
~~~

Đường dẫn `src` cố định thuộc cấu hình được phê duyệt. Những thuộc tính như `sandbox`, `allow` và `referrerpolicy` phải chọn theo chức năng/threat model; ví dụ này không tự xác định chính sách sandbox cho mọi widget.

### 13.2. JavaScript phía parent

~~~js
const WIDGET_ORIGIN = "https://widget.partner.example";
const widgetFrame = document.getElementById("partner-widget");

if (!(widgetFrame instanceof HTMLIFrameElement)) {
  throw new Error("Partner frame is unavailable");
}

let currentRequestId = null;

function startWidgetSession() {
  currentRequestId = "req_" +
    crypto.randomUUID().replaceAll("-", "");

  widgetFrame.contentWindow?.postMessage(
    {
      type: "PARENT_INIT",
      requestId: currentRequestId,
      locale: "vi"
    },
    WIDGET_ORIGIN
  );
}

widgetFrame.addEventListener("load", startWidgetSession);

window.addEventListener("message", (event) => {
  if (event.origin !== WIDGET_ORIGIN) return;
  if (event.source !== widgetFrame.contentWindow) return;
  if (!isResizeMessage(event.data)) return;
  if (event.data.requestId !== currentRequestId) return;

  widgetFrame.style.height = String(event.data.height) + "px";
});
~~~

Lưu ý:

- Parent so sánh **origin exact** và **source của iframe đã biết**.
- Parent tự cấp `requestId`, không cho iframe tự chọn mã phiên.
- `requestId` phục vụ **liên kết phiên/request**, không thay xác thực origin hoặc authorization.
- Kích thước có giới hạn; không nối raw string vào `style`.
- Khi iframe load/navigate, parent tạo requestId mới; message cũ không khớp sẽ bị bỏ qua.
- Ứng dụng thực có thể cần timeout, xử lý khi iframe không phản hồi, cleanup listener và rate limit.

**Quan trọng về navigation:** `iframe.contentWindow` có thể tiếp tục là tham chiếu tới cùng browsing context sau navigation. Kiểm tra `event.source` riêng không chứng minh nội dung vẫn là trang đối tác; phải luôn kiểm cả `event.origin` và áp `targetOrigin` khi gửi.

### 13.3. JavaScript phía iframe đối tác

~~~js
const PARENT_ORIGIN = "https://app.example";

function isInitMessage(data) {
  if (!data || typeof data !== "object" ||
      Array.isArray(data)) return false;

  const keys = Object.keys(data);
  if (keys.length !== 3 ||
      !keys.every(k => ["type", "requestId", "locale"].includes(k))) {
    return false;
  }

  return data.type === "PARENT_INIT" &&
    typeof data.requestId === "string" &&
    /^req_[A-Za-z0-9_-]{1,48}$/.test(data.requestId) &&
    data.locale === "vi";
}

window.addEventListener("message", (event) => {
  if (event.origin !== PARENT_ORIGIN) return;
  if (event.source !== window.parent) return;
  if (!isInitMessage(event.data)) return;

  const measuredHeight = Math.max(
    160, Math.min(1200, document.documentElement.scrollHeight)
  );

  window.parent.postMessage(
    {
      type: "WIDGET_RESIZE",
      requestId: event.data.requestId,
      height: measuredHeight
    },
    PARENT_ORIGIN
  );
});
~~~

Iframe cũng kiểm origin, source và payload trước khi thực hiện logic. Khi phản hồi, iframe dùng **origin parent đã cấu hình**, không dùng wildcard.

### Giới hạn ví dụ

Đây là bài minh họa cho giao tiếp **ít quyền** (resize UI). Nếu message liên quan thanh toán, chuyển tiền, cập nhật quyền, đổi tài khoản hoặc dữ liệu cá nhân, cần **backend authorization, server-side verification, giao thức chống replay và xác minh kết quả nghiệp vụ** riêng. Một `requestId` ngẫu nhiên không phải chứng cứ thanh toán thành công.

## 14. Không tin trường `origin` do payload tự khai báo

Payload có thể chứa:

~~~json
{
  "origin": "https://widget.partner.example",
  "type": "WIDGET_RESIZE",
  "height": 420
}
~~~

Nếu receiver xác thực bằng:

~~~js
// KHÔNG AN TOÀN: origin là field do sender tự ghi.
if (event.data.origin === "https://widget.partner.example") {
  handle(event.data);
}
~~~

thì một sender ở origin khác cũng có thể viết đúng chuỗi đó.

**Chỉ dùng `event.origin`** do trình duyệt cung cấp để nhận biết sender origin trong `message` event thực. Tuy nhiên, test unit có thể tạo object giả mô phỏng event; vì thế integration test phải kiểm hành vi browser thật, và nếu XSS đã cho attacker chạy script trong receiver, họ có thể gọi trực tiếp logic nội bộ — origin check không chữa một trang đã bị xâm nhập.

## 15. Origin đúng nhưng source sai

Nếu receiver tin mọi sender từ origin hợp lệ, một popup hoặc iframe **không phải phiên được cấp phép** vẫn có thể gửi message type không thuộc quyền.

Ví dụ:

~~~js
// Chưa đủ với ứng dụng có nhiều window và quyền khác nhau.
if (event.origin === "https://widget.partner.example") {
  approveSensitiveAction(event.data);
}
~~~

Cần liên kết **message type → expected origin → expected window/source → authorization**. Nếu một widget chỉ được chỉnh chiều cao, nó **không được phép** gửi lệnh xóa tài khoản chỉ vì dùng cùng origin.

Một policy minh họa:

| Message type | Origin hợp lệ | Source hợp lệ | Hành động |
| --- | --- | --- | --- |
| `WIDGET_RESIZE` | Widget origin | Iframe widget cụ thể | Chỉ đổi chiều cao trong range |
| `WIDGET_READY` | Widget origin | Iframe widget cụ thể | Khởi tạo session |
| `PAYMENT_RESULT` | Payment origin | Popup thanh toán cụ thể | Yêu cầu backend kiểm tra trạng thái |
| `LOGOUT_REQUEST` | Không chấp nhận từ widget | Không áp dụng | Không xử lý bằng message này |

Thao tác nhạy cảm phải được gắn với **principal và quyền ở backend**, không cấp chỉ vì trang gửi thuộc một domain đã liệt kê.

## 16. Popup: window.opener và điều hướng

Một flow popup có thể như sau:

~~~text
Parent: https://app.example
  └── open popup tại https://auth.partner.example
         ↓
      Đối tác xử lý đăng nhập
         ↓
      Popup gửi "AUTH_DONE" cho parent
         ↓
      Parent yêu cầu backend kiểm tra kết quả
~~~

Ở parent:

~~~js
const AUTH_ORIGIN = "https://auth.partner.example";
const popup = window.open(
  "https://auth.partner.example/login",
  "auth-popup",
  "popup,width=560,height=700"
);

window.addEventListener("message", async (event) => {
  if (event.origin !== AUTH_ORIGIN) return;
  if (event.source !== popup) return;

  const data = event.data;
  if (!data || data.type !== "AUTH_DONE") return;
  if (typeof data.flowId !== "string") return;

  // Backend xác minh flowId gắn với principal và phiên hiện tại.
  // Không đánh dấu đăng nhập thành công chỉ vì popup báo AUTH_DONE.
  await verifyAuthFlowWithBackend(data.flowId);
});
~~~

Ở popup, nếu hợp đồng cho phép gửi message cho opener:

~~~js
window.opener?.postMessage(
  { type: "AUTH_DONE", flowId: verifiedFlowId },
  "https://app.example"
);
~~~

### Những lưu ý quan trọng

- Popup có thể bị người dùng hoặc site đối tác điều hướng sang URL khác; origin và targetOrigin đều phải chính xác.
- `event.source` xác định popup tham chiếu, **không chứng minh nội dung hiện tại của popup đã được cấp quyền**.
- `window.opener` có thể bị hạn chế hoặc bằng `null` do `noopener`, COOP hoặc kiến trúc tab; cần thiết kế fallback/phương án redirect nếu phù hợp.
- Các flow xác thực nên tuân theo protocol chuẩn của nhà cung cấp, gồm state/nonce/PKCE và backend verification khi áp dụng; `postMessage` chỉ là kênh thông báo, không phải bằng chứng xác thực.
- Không gửi token, refresh token hoặc dữ liệu bí mật qua message nếu không thực sự cần và không có threat model rõ.

## 17. Điều hướng tạo ra vấn đề “time-of-check/time-of-use”

Một cửa sổ không nhất thiết giữ nguyên origin trong suốt vòng đời. Iframe hoặc popup có thể:

1. Được mở bằng URL tin cậy.
2. Sau đó navigate sang một URL khác.
3. Vẫn tương ứng với một tham chiếu window mà parent đang giữ.
4. Nhận message nếu sender sử dụng wildcard `targetOrigin: "*"`.

Vì vậy, đừng tin luận điểm “frame ban đầu tải từ đối tác nên có thể gửi wildcard mãi mãi”.

Ở bên nhận, `event.origin` phản ánh **origin của sender tại thời điểm sender gọi `postMessage`**, không phải lời đảm bảo sender vẫn ở origin đó khi receiver xử lý event hoặc khi có reply.

Khi phản hồi:

~~~js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://auth.partner.example") return;
  if (event.source !== expectedPopup) return;

  // Nếu reply, ràng buộc origin đích, không dùng "*".
  event.source?.postMessage(
    { type: "ACK" },
    "https://auth.partner.example"
  );
});
~~~

Nếu popup đã navigate sang một origin khác trước lúc reply, browser không nên chuyển message sang origin đó khi targetOrigin được ràng buộc. **Không suy từ event.origin rằng sender đang ở path hoặc tài khoản nào tại thời điểm xử lý.**

## 18. Vì sao `targetOrigin: "*"` nguy hiểm?

Ví dụ sender có dữ liệu quyền cao:

~~~js
// KHÔNG PHÙ HỢP với message chứa dữ liệu nhạy cảm.
popup.postMessage(
  { type: "ACCOUNT_DATA", email: currentUserEmail },
  "*"
);
~~~

Bằng wildcard, sender đã bỏ điều kiện **đích nhận phải ở origin được duyệt**. Nếu popup bị điều hướng, thông tin có thể tới một trang khác với trang mà người gửi dự định.

Khi nào có thể cần wildcard?

- Một số target có **opaque origin**, ví dụ tài liệu `data:`, không có origin chuỗi ổn định để đối chiếu theo cách thông thường; trong một số trường hợp API yêu cầu `"*"` để gửi tới đích đó.
- Một thông điệp hoàn toàn công khai, không có side effect, vẫn cần cân nhắc trước khi dùng wildcard.

Tuy nhiên, đối với message chứa tài khoản, session, dữ liệu người dùng hoặc quyền thao tác, **đừng dùng wildcard như giải pháp tạm**. Nếu không thể xác định origin đích một cách tin cậy, nên thiết kế lại kênh giao tiếp hoặc giảm dữ liệu và quyền đi qua kênh đó.

## 19. Opaque origin và `"null"`

Không phải mọi document đều có origin HTTP(S) dạng host rõ ràng. Các trường hợp như tài liệu `data:` và iframe với sandbox thiếu `allow-same-origin` có thể có **opaque origin**. Khi gửi message từ một ngữ cảnh như vậy, `event.origin` thường được biểu diễn bằng chuỗi:

~~~text
"null"
~~~

**Không được tin cậy chỉ vì string bằng `"null"`.** Nhiều document không liên quan có thể có opaque origin được serialize giống nhau, nên `"null"` **không định danh một site, tác giả hay iframe cụ thể**.

Một kiểm tra sai:

~~~js
// KHÔNG NÊN coi mọi opaque-origin sender là một principal duy nhất.
if (event.origin === "null") {
  processPrivilegedMessage(event.data);
}
~~~

Nếu ứng dụng cần nhận message từ một sandboxed frame opaque-origin:

- Thiết kế một giao thức có **khả năng được trao riêng** hoặc một channel được bootstrap có kiểm soát, nhưng nhớ không coi chuỗi `"null"` là identity.
- Ràng buộc expected window/source, message type và capability/handshake, với quyền rất hạn chế.
- Không trao secrets hoặc backend privileges chỉ dựa vào opaque origin.
- Xem xét MessageChannel/MessagePort được transfer sau một bước bootstrap xác minh phù hợp.
- Nếu có thể, dùng một origin HTTP(S) riêng do ứng dụng kiểm soát với chính sách rõ thay vì opaque-origin cho tác vụ nhạy cảm.

**Chú ý:** `about:blank` và một số ngữ cảnh khác có quy tắc origin riêng hoặc kế thừa origin trong những trường hợp nhất định. Không áp một quy tắc chung “mọi about:blank đều null”; kiểm chứng theo kiến trúc và trình duyệt thực.

## 20. Sandboxed iframe: origin và capability không giống nhau

Iframe có thể cấu hình:

~~~html
<iframe
  sandbox="allow-scripts"
  src="https://widget.partner.example/embed"
  title="Isolated widget"
></iframe>
~~~

Khi thiếu `allow-same-origin`, iframe được sandbox với opaque origin trong nhiều trường hợp; sender origin nhìn từ parent có thể là `"null"`. Điều đó **thay đổi cách thiết kế giao thức postMessage**.

Bật `allow-same-origin` có thể làm iframe giữ origin bình thường, nhưng làm giảm tính cô lập; đặc biệt khi nhúng **nội dung same-origin** và kết hợp `allow-scripts` + `allow-same-origin`, sandbox có thể mất ý nghĩa bảo vệ do nội dung same-origin có thể thao tác với frame element tùy điều kiện.

Do đó:

- Chọn sandbox tokens theo **capability cần thiết**, không chỉ để origin check “chạy được”.
- Không bỏ sandbox protection chỉ để tránh `event.origin === "null"`.
- Với content không tin cậy, ưu tiên **origin riêng** và cô lập phù hợp.
- Khi cần giao tiếp với opaque frame, định nghĩa protocol hạn chế, không nhận message đặc quyền chỉ dựa vào chuỗi origin.
- Test thực tế trên browser/iframe configuration đang dùng.

Sandboxing giảm năng lực của frame, nhưng không tự kiểm tra `event.data` hoặc ngăn một receiver có HTML sink nguy hiểm.

## 21. IDN, Punycode và canonical origin

Tên miền quốc tế hóa (IDN) có thể xuất hiện dạng Unicode hoặc ASCII/Punycode. Tùy môi trường, cách serialize origin có thể khiến việc so sánh chuỗi phải được xem xét kỹ. Thiết kế nên:

1. Lưu các origin cho phép dưới dạng **canonical HTTPS origin** theo cấu hình tin cậy.
2. Nếu phải hỗ trợ IDN, thống nhất hostname ASCII/Punycode và test browser thực tế.
3. Không tạo allowlist bằng substring hoặc “normalize tùy ý” từ attacker input.
4. Không tự thêm wildcard cho mọi biến thể hostname/port chỉ để qua test.
5. Xác minh mỗi hostname đã được quản lý và có cùng policy/authority.

Ví dụ parse một origin cấu hình từ nguồn tin cậy:

~~~js
function canonicalHttpOrigin(configuredUrl) {
  const url = new URL(configuredUrl);

  if (url.protocol !== "https:" ||
      url.username || url.password ||
      url.origin === "null") {
    throw new Error("Invalid trusted origin configuration");
  }

  return url.origin;
}
~~~

Đoạn code chỉ phục vụ **kiểm tra cấu hình tin cậy**; nó không thay điều kiện cấp quyền. Với `event.origin`, giải pháp đơn giản nhất thường là so sánh exact với những origin đã được kiểm thử. Không cho nguồn ngoài tự yêu cầu “canonicalize rồi thêm vào allowlist”.

## 22. Message type và authorization phải được ràng buộc

Một message có thể yêu cầu:

~~~json
{
  "type": "SET_THEME",
  "theme": "dark"
}
~~~

hoặc:

~~~json
{
  "type": "DELETE_USER",
  "userId": "u_123"
}
~~~

Hai action khác nhau về quyền. Dù cùng đến từ một origin đối tác hợp lệ, một widget hiển thị không nên được phép gửi yêu cầu xóa dữ liệu chỉ vì JavaScript receiver có handler tổng quát.

Không thiết kế dispatcher kiểu:

~~~js
// KHÔNG AN TOÀN: client chọn tên method.
window.addEventListener("message", (event) => {
  const name = event.data?.type;
  appActions[name]?.(event.data);
});
~~~

Thay bằng allowlist hẹp:

~~~js
const ACTION_HANDLERS = Object.freeze({
  WIDGET_RESIZE: handleWidgetResize,
  WIDGET_READY: handleWidgetReady
});

function dispatchMessage(type, data, context) {
  if (typeof type !== "string" ||
      !Object.hasOwn(ACTION_HANDLERS, type)) {
    return false;
  }

  if (!context.originAllowed ||
      !context.sourceAllowed ||
      !context.sessionAllowed) {
    return false;
  }

  ACTION_HANDLERS[type](data);
  return true;
}
~~~

**Lưu ý:** Code minh họa vẫn phải thực hiện **schema validation theo từng action** bên trong dispatcher/handler. Một boolean context do caller tự truyền không đủ làm security boundary nếu nó có thể bị user tạo. Trong code thực, context phải được tính từ `MessageEvent` do browser cung cấp và session state nội bộ.

## 23. Không dùng `event.data` để tạo code hoặc HTML

Origin check xác minh một yếu tố về **bên gửi**, không biến payload thành script hoặc HTML đáng tin.

Các sink cần tránh:

~~~js
// KHÔNG AN TOÀN: HTML parser nhận raw message.
panel.innerHTML = event.data.html;

// KHÔNG AN TOÀN: code execution.
eval(event.data.expression);

// KHÔNG AN TOÀN: string-based Function constructor.
const handler = new Function(event.data.code);
handler();
~~~

Đối với text:

~~~js
panel.textContent = event.data.message;
~~~

Đối với số/layout:

~~~js
if (Number.isInteger(event.data.height) &&
    event.data.height >= 160 &&
    event.data.height <= 1200) {
  frame.style.height = event.data.height + "px";
}
~~~

Đối với URL:

- Chỉ chấp nhận scheme và origin/host theo policy.
- Dùng `URL` API và so sánh các trường chuẩn hóa.
- Không đưa raw URL vào `href` hoặc `location` chỉ vì đối tác gửi nó.

Nếu nghiệp vụ cần rich HTML, dùng sanitizer/Trusted Types theo chính sách và đánh giá rủi ro nguồn. **Vẫn cần kiểm origin và quyền**; sanitizer không xác thực sender.

## 24. URL trong message là một ranh giới riêng

Ví dụ payload:

~~~json
{
  "type": "NAVIGATE_TO",
  "url": "https://app.example/help"
}
~~~

Đừng tự động gọi:

~~~js
// KHÔNG AN TOÀN nếu URL là input tùy ý.
window.location.href = event.data.url;
~~~

Một policy đơn giản, chỉ chấp nhận URL trên origin của ứng dụng:

~~~js
const APP_ORIGIN = "https://app.example";

function requireInternalDestination(raw) {
  if (typeof raw !== "string" ||
      raw.length < 1 || raw.length > 2048) {
    throw new Error("Invalid destination");
  }

  const parsed = new URL(raw, APP_ORIGIN);
  if (parsed.protocol !== "https:" ||
      parsed.origin !== APP_ORIGIN ||
      parsed.username || parsed.password) {
    throw new Error("Destination not allowed");
  }

  return parsed.toString();
}
~~~

Cần xác định **người gửi có được phép điều hướng trang này không** ngay cả khi URL nội bộ. Một lệnh điều hướng cũng có thể phá flow, thay trạng thái hoặc tạo phishing nếu được gọi quá tự do.

Việc chống XSS ở HTML/DOM và chống open redirect/URL abuse là hai kiểm soát khác nhau.

## 25. Nhiều bên tham gia: policy theo vai trò, không “một origin là tin tất cả”

Một ứng dụng có:

- Iframe chat hỗ trợ hiển thị text.
- Iframe thanh toán chỉ thông báo “kết thúc flow”.
- Popup đăng nhập.
- Preview iframe của user content.

Không nên gom tất cả vào một handler:

~~~js
// KHÔNG NÊN: không phân loại vai trò từng nguồn.
if (ALL_ORIGINS.has(event.origin)) {
  globalMessageDispatcher(event.data);
}
~~~

Thay vào đó, policy theo từng channel:

| Channel | Origin | Source | Type được nhận | Quyền tối đa |
| --- | --- | --- | --- | --- |
| Chat widget | `https://chat.partner.example` | Iframe chat | `CHAT_HEIGHT`, `CHAT_UNREAD` | Thay UI chat nhỏ |
| Payment popup | `https://pay.partner.example` | Popup đang chờ | `PAYMENT_FINISHED` | Gọi backend verify payment |
| Auth popup | `https://auth.partner.example` | Popup flow hiện tại | `AUTH_DONE` | Gọi backend verify auth |
| User preview | Origin sandbox riêng | Iframe preview | `PREVIEW_SIZE` | Thay kích thước trong giới hạn |

Càng quan trọng khi có nhiều origin dưới cùng domain tổ chức: same organization **không đồng nghĩa cùng mức trust**.

## 26. MessageChannel và MessagePort

`MessageChannel` tạo hai `MessagePort` có thể dùng để giao tiếp qua một kênh đã thiết lập. Một port có thể được transfer cho window qua `postMessage` trong quá trình bootstrap.

Lợi ích thiết kế:

- Cho phép tách kênh giao tiếp theo phiên/khả năng.
- Giảm việc phụ thuộc mọi message của toàn bộ window vào một global listener.
- Có thể đóng port khi phiên kết thúc.

Nhưng:

- **MessagePort không tự mang event.origin theo cách của window message**. Đừng xem một port được nhận là bằng chứng origin nếu bootstrap đã sai.
- Port là một **capability**: bên nào nắm được port có thể gửi message trên kênh đó cho tới khi bị đóng/hủy.
- Phải validate **mọi payload** trên port, giới hạn type/action và tài nguyên.
- Không gửi port cho origin/window sai hoặc cho page không được phép chỉ vì bootstrap dùng `"*"`.

Luồng tham khảo:

~~~text
1. Parent tạo MessageChannel.
2. Parent xác minh iframe/window đúng origin và mục đích.
3. Parent transfer port cho đúng window qua postMessage với targetOrigin exact.
4. Hai bên thực thi protocol có schema và quyền hẹp.
5. Đóng port khi flow kết thúc hoặc frame bị hủy.
~~~

Với iframe opaque-origin, bootstrap kênh cần thiết kế riêng vì `"null"` không phải identity. Một secret/capability token trao qua kênh chỉ an toàn nếu **chính bước trao token** không để lộ nó cho đối tượng ngoài ý định.

## 27. requestId, nonce và chống replay

Trong những flow cần phản hồi khớp request, một `requestId` hoặc nonce do parent tạo có thể giúp:

- Phân biệt các lượt gọi.
- Bỏ qua message cũ gửi sau navigation.
- Không trộn kết quả của hai popup/iframe.
- Ràng buộc response với một thao tác đang chờ.

Tuy nhiên:

- **Không thay origin/source checks.**
- Một requestId không tự chứng minh principal được phép thao tác.
- Dữ liệu phản hồi có thể được gửi lại (replay) nếu server không kiểm trạng thái.
- Các thao tác nhạy cảm cần backend verify theo principal, session, trạng thái flow và chính sách idempotency/expiry.

Ví dụ state cục bộ:

~~~js
const requests = new Map();

function registerRequest(requestId, expectedType) {
  requests.set(requestId, {
    expectedType,
    createdAt: Date.now()
  });
}

function acceptResponse(requestId, type) {
  const pending = requests.get(requestId);
  if (!pending || pending.expectedType !== type) return false;

  if (Date.now() - pending.createdAt > 30_000) {
    requests.delete(requestId);
    return false;
  }

  requests.delete(requestId);
  return true;
}
~~~

Đây là **correlation/lifecycle logic**, không phải cơ chế xác thực origin. Luôn kiểm browser event metadata và schema trước khi tra pending request.

## 28. Không gửi credentials hoặc dữ liệu nhạy cảm khi không cần

Giao tiếp cross-origin có thể tạo nguy cơ lộ thông tin nếu ứng dụng đưa vào message:

- Access token, refresh token, session cookie value.
- Dữ liệu cá nhân ngoài nhu cầu của widget.
- Raw payment card information hoặc thông tin tài chính.
- Secret của backend/worker.
- Bản ghi của tenant khác.
- URL chứa token hoặc mã một lần không được bảo vệ.

Hướng tốt:

1. **Data minimization**: chỉ gửi thông tin cần cho chức năng.
2. Dùng backend để thực thi quyền, đối chiếu thông tin từ nguồn tin cậy.
3. Với kết quả thanh toán, popup chỉ báo flow đã thay đổi; backend truy vấn/check trạng thái theo protocol nhà cung cấp.
4. Không truyền cookies/token nội bộ cho iframe chỉ để “tiện đồng bộ”.
5. Kiểm tra privacy và permission của third-party origin trước khi trao dữ liệu.

Origin check bảo vệ một phần đường truyền, nhưng **không quyết định việc bên nhận được phép sở hữu dữ liệu nào**.

## 29. Origin đúng nhưng trang đối tác bị XSS

Một kịch bản:

~~~text
Parent tin origin https://widget.partner.example
           ↓
Trang trên origin đó bị XSS hoặc triển khai mã không được review
           ↓
Mã bị chiếm quyền gửi postMessage hợp lệ từ origin đối tác
           ↓
Receiver có thể chấp nhận event.origin exact
~~~

Đây là giới hạn vốn có: **origin là một ranh giới bảo mật ở cấp site**, không phải bằng chứng từng đoạn code trong site đó đã được review.

Để giảm hậu quả:

- Không cấp quyền backend nhạy cảm chỉ dựa vào origin.
- Tách các widget có quyền khác nhau sang origin khác nếu cần.
- Giới hạn message type, payload, resource và side effects.
- Dùng backend verification cho kết quả quan trọng.
- Kiểm soát supply chain của script/third-party code và CSP ở các trang liên quan.
- Dùng kênh/phiên giao tiếp ngắn, ít quyền, có thể thu hồi.

Một client browser đã bị XSS trong parent cũng có thể gọi handler/hành động nội bộ; postMessage origin check **không thay chữa XSS tại cùng origin**.

## 30. Unit test: tách policy khỏi DOM logic

Một cách tốt để unit test là tách predicate xác thực sender và validator message khỏi side effect.

~~~js
const ORIGIN = "https://widget.partner.example";

function acceptsResizeEvent(event, expectedWindow, requestId) {
  if (!event || event.origin !== ORIGIN ||
      event.source !== expectedWindow) {
    return false;
  }

  if (!isResizeMessage(event.data)) return false;
  return event.data.requestId === requestId;
}
~~~

Test với `node:test`:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

const expectedWindow = {};
const requestId = "req_abc123";

function mkEvent(origin, source, data) {
  return { origin, source, data };
}

test("chấp nhận đúng origin, source, schema và requestId", () => {
  const event = mkEvent(ORIGIN, expectedWindow, {
    type: "WIDGET_RESIZE",
    requestId,
    height: 420
  });

  assert.equal(
    acceptsResizeEvent(event, expectedWindow, requestId),
    true
  );
});

test("từ chối origin giả mạo theo prefix hoặc scheme", () => {
  for (const origin of [
    "http://widget.partner.example",
    "https://widget.partner.example.attacker.test",
    "https://widget.partner.example:8443",
    "null",
    "https://other.partner.example"
  ]) {
    const event = mkEvent(origin, expectedWindow, {
      type: "WIDGET_RESIZE", requestId, height: 420
    });

    assert.equal(
      acceptsResizeEvent(event, expectedWindow, requestId),
      false
    );
  }
});

test("từ chối source window khác", () => {
  const event = mkEvent(ORIGIN, {}, {
    type: "WIDGET_RESIZE", requestId, height: 420
  });

  assert.equal(
    acceptsResizeEvent(event, expectedWindow, requestId),
    false
  );
});

test("từ chối field/height/requestId sai", () => {
  for (const data of [
    null,
    "not an object",
    { type: "WIDGET_RESIZE", requestId, height: -1 },
    { type: "WIDGET_RESIZE", requestId, height: 999999 },
    { type: "WIDGET_RESIZE", requestId, height: "420" },
    { type: "WIDGET_RESIZE", requestId: "req_other", height: 420 },
    { type: "WIDGET_RESIZE", requestId, height: 420, command: "run" }
  ]) {
    const event = mkEvent(ORIGIN, expectedWindow, data);

    assert.equal(
      acceptsResizeEvent(event, expectedWindow, requestId),
      false
    );
  }
});
~~~

**Giới hạn unit test:** `mkEvent` là object giả, không chứng minh trình duyệt thực gắn `event.origin`/`event.source` ra sao khi iframe navigate. Cần test với **hai origin thực** trong trình duyệt để kiểm tra hành vi giao tiếp và những vấn đề origin/sandbox/runtime.

## 31. Integration test: dùng hai origin thật

Một kế hoạch kiểm thử với Playwright hoặc browser automation trong môi trường được cấp phép:

~~~text
Parent test origin:  https://app.test.example
Iframe test origin:  https://widget.test.example

Cấu hình application:
  expected parent origin và widget origin là hai origin này.
~~~

Các bước:

1. Mở parent tại origin A, nhúng iframe tại origin B.
2. Kiểm tra message đúng loại và đúng nguồn được chấp nhận.
3. Tạo một window tại origin C (khác B), gửi cùng payload; parent phải bỏ qua.
4. Từ một iframe khác **cùng origin B** nhưng không phải widget, gửi payload; parent phải bỏ qua nhờ source check.
5. Thử thay đổi scheme/port nếu môi trường test cho phép; parent vẫn từ chối.
6. Navigate iframe từ B sang C, sau đó thử gửi message; parent không được xử lý thông điệp đó.
7. Kiểm tra sender dùng exact targetOrigin khi iframe đã navigate sang C: thông điệp nhạy cảm không được chuyển tới C.
8. Thử `event.data` sai schema, quá dài, sai requestId hoặc gửi liên tiếp nhiều lần.
9. Với sandbox, kiểm tra hiệu ứng `allow-same-origin` và chuỗi `"null"` theo môi trường thật.
10. Quan sát DOM: data không được đưa qua `innerHTML`/`eval` hay tạo phần tử ngoài ý định.

**Tránh đưa dữ liệu người dùng thật hoặc secrets vào test.** Dùng fixture vô hại và môi trường test riêng.

## 32. Ma trận kiểm thử bảo mật

| Nhóm | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| Trusted origin | `https://widget.partner.example` | Chấp nhận nếu đúng source/schema |
| Scheme khác | `http://widget.partner.example` | Từ chối |
| Port khác | `https://widget.partner.example:8443` | Từ chối |
| Subdomain giả | `https://widget.partner.example.attacker.test` | Từ chối |
| Origin gần giống | `https://other.partner.example` | Từ chối |
| Opaque origin | `event.origin === "null"` | Không coi là identity tin cậy |
| Event source khác | Iframe khác cùng origin | Từ chối nếu không phải expected window |
| Navigation | Iframe/popup đổi sang origin khác | Không gửi/nhận message đặc quyền ở origin mới |
| targetOrigin wildcard | Gửi payload nhạy cảm với `"*"` | Không tồn tại code path |
| Type lạ | `type: "DELETE_ALL"` | Từ chối |
| Payload primitive | `null`, string, array | Từ chối nếu hợp đồng yêu cầu object |
| Field thừa | `command` hoặc `html` ngoài schema | Từ chối |
| Sai kiểu | Height là string/object | Từ chối |
| Ngoài range | Height quá lớn | Từ chối |
| Request cũ | requestId không khớp | Từ chối |
| Replay | Response lặp sau khi flow hoàn tất | Không thực hiện lại side effect |
| Rate abuse | Hàng nghìn resize messages | Có giới hạn xử lý |
| DOM sink | Message chứa text giống HTML | Không tạo markup ngoài ý định |
| URL sink | Message chứa URL ngoài policy | Từ chối |
| Backend state | Message báo thanh toán thành công | Backend xác minh, không tin một flag |
| IDN | Hostname quốc tế hóa | So sánh canonical origin đã kiểm thử |
| Multi-tenant | Một session yêu cầu dữ liệu tenant khác | Authorization từ backend |
| CI regression | Đổi URL/origin/widget version | Test lại policy sender/receiver |

Các test nên kiểm tra **side effect thực tế**, không chỉ mã HTTP hay sự kiện được gọi.

## 33. Những anti-pattern phổ biến khi review

| Anti-pattern | Vấn đề |
| --- | --- |
| `addEventListener("message", e => handle(e.data))` | Không kiểm sender |
| `e.data.origin === trustedOrigin` | Tin origin tự khai báo trong payload |
| `e.origin.includes("partner")` | Chấp nhận chuỗi gần giống |
| `e.origin.startsWith("https://partner.example")` | Origin giả có thể có cùng prefix |
| Chỉ kiểm `hostname` | Bỏ qua scheme/port |
| Chỉ kiểm `e.source` | Window có thể navigate sang origin khác |
| Chỉ kiểm `e.origin` | Không phân biệt nhiều frame/window cùng origin |
| Gửi `postMessage(secret, "*")` | Không giới hạn origin đích |
| `if (e.origin === "null") accept()` | Opaque origin không là identity duy nhất |
| Tin `e.data.type` rồi gọi method động | Client chọn handler ngoài allowlist |
| `panel.innerHTML = e.data.html` | DOM XSS/HTML injection tại sink |
| `eval(e.data.code)` | Code injection |
| `location.href = e.data.url` | Điều hướng theo URL không được kiểm soát |
| Tin payment popup báo success | Thiếu server-side verification |
| Đưa token vào message để đồng bộ | Có thể lộ credential không cần thiết |
| Gộp mọi origin vào một quyền | Over-privileged channel |
| Không cleanup listener/port | Message cũ có thể tiếp tục tác động |
| Không kiểm requestId/session | Trộn nhiều flow hoặc replay |
| Tin một trang do cùng công ty vận hành | Same organization không đồng nghĩa cùng quyền |

## 34. Quy trình code review source → message sink

Khi đánh giá một tính năng dùng `postMessage`:

1. **Tìm tất cả senders:** `window.parent.postMessage`, `iframe.contentWindow.postMessage`, `popup.postMessage`, các wrapper message bus.
2. **Tìm tất cả receivers:** `window.addEventListener("message", ...)`, `onmessage` và các abstraction.
3. **Kiểm sender:** exact targetOrigin; không có wildcard cho payload nhạy cảm.
4. **Kiểm receiver:** event.origin exact, event.source đúng browsing context, không tin payload.origin.
5. **Kiểm message contract:** type enum, version, schema, required/extra fields, range, size.
6. **Kiểm session:** requestId, nonce, timeout, replay, lifecycle khi iframe/popup navigate.
7. **Kiểm capability:** mỗi type cho phép làm gì; không có method dispatch tùy ý.
8. **Kiểm backend authorization:** quyền xem/sửa resource và giao dịch nhạy cảm được xác minh phía server.
9. **Kiểm DOM/URL/JS sinks:** không đưa event.data vào HTML parser, eval, raw URL hoặc CSS tùy ý.
10. **Kiểm iframe/popup policy:** sandbox, opener/COOP, allowed origin, third-party script.
11. **Kiểm dữ liệu:** data minimization, secret handling, tenant/privacy scope.
12. **Kiểm test:** unit predicates, browser tests đa origin, navigation, opaque origin và hồi quy.

Từ `event.data` có thể xuất hiện nhiều bước transform trước khi đến sink, vì vậy **đừng chỉ đọc đoạn listener đầu tiên** rồi kết luận.

## 35. Các tình huống tự phân tích

**Tình huống A — Receiver chỉ kiểm payload.origin.** Iframe gửi một object có field `origin: "https://widget.partner.example"`. Parent tin field đó và cập nhật giao diện.

*Phân tích:* Field này do sender tự đặt, có thể giả mạo. Parent phải dùng `event.origin` của trình duyệt, kiểm `event.source` và validate payload schema.

**Tình huống B — Receiver dùng hostname substring.** Code kiểm `event.origin.includes("partner.example")`.

*Phân tích:* Không định danh chính xác origin; hostname dài hơn hoặc domain giả có thể chứa chuỗi tin cậy. Dùng exact origin allowlist gồm scheme, host, port.

**Tình huống C — Parent dùng wildcard.** Iframe ban đầu ở origin được phê duyệt; parent gửi thông tin tài khoản bằng `postMessage(data, "*")`.

*Phân tích:* Iframe có thể navigate sang trang khác trước lúc gửi; wildcard không bảo vệ origin đích. Dùng targetOrigin exact và giảm dữ liệu gửi.

**Tình huống D — event.source đúng nhưng iframe đã navigate.** Parent chỉ so sánh `event.source === iframe.contentWindow`.

*Phân tích:* Tham chiếu browsing context có thể giữ nguyên qua navigation. Phải kiểm thêm `event.origin`.

**Tình huống E — Origin đúng, message type sai.** Widget có quyền resize gửi `{"type":"DELETE_USER"}`.

*Phân tích:* Origin check không cấp quyền dùng mọi handler. Từ chối type ngoài allowlist; backend authorization cho thao tác nhạy cảm.

**Tình huống F — Sandboxed iframe có origin "null".** Developer thêm `if (event.origin === "null") accept()`.

*Phân tích:* Nhiều opaque-origin documents có cùng string. Không dùng `"null"` làm principal; thay bằng thiết kế channel/capability hẹp, source binding và cô lập thích hợp.

**Tình huống G — Popup báo đăng nhập thành công.** Parent nhận `AUTH_DONE` từ origin hợp lệ và tự đặt `isLoggedIn = true`.

*Phân tích:* Message chỉ nên thông báo flow; backend phải xác minh state/session/protocol trước khi tạo authenticated state.

**Tình huống H — Origin hợp lệ nhưng data chứa HTML.** Parent dùng `innerHTML = event.data.message`.

*Phân tích:* Một sender hợp lệ vẫn có thể bị lỗi/compromise hoặc gửi nội dung người dùng. Dùng `textContent` cho text; rich HTML cần sanitizer và policy.

**Tình huống I — Nhiều iframe cùng origin.** Iframe thông báo A được phép chỉnh trạng thái đơn hàng, iframe B cũng cùng origin nhưng chỉ là preview.

*Phân tích:* Chỉ origin không phân biệt A/B. Kiểm `event.source` và type/role, giảm quyền của từng channel.

**Tình huống J — RequestId khác phiên.** Message từ phiên cũ tới sau khi iframe reload.

*Phân tích:* Gắn response với requestId/session hiện hành; từ chối message cũ, giới hạn TTL và cleanup.

**Tình huống K — Third-party origin bị XSS.** Message đến từ đúng trusted origin nhưng nội dung sai.

*Phân tích:* Origin check không chứng minh code của origin đó không bị compromise. Giới hạn action/payload, không tin kết quả có quyền cao nếu backend chưa verify.

**Tình huống L — Muốn dùng MessagePort để khỏi kiểm origin.** App transfer port cho mọi iframe mà không xét targetOrigin.

*Phân tích:* MessagePort là capability; nếu cấp nhầm port, kênh vẫn không an toàn. Bootstrap phải giới hạn window/origin, sau đó validate payload và quyền trên port.

## 36. Checklist cuối bài

- [ ] Đã liệt kê mọi `postMessage` send/receive và wrapper tương ứng.
- [ ] Sender dùng **exact `targetOrigin`** từ cấu hình tin cậy thay vì wildcard cho dữ liệu nhạy cảm.
- [ ] Receiver dùng **`event.origin` do trình duyệt cung cấp**, không dùng `event.data.origin` làm bằng chứng nguồn.
- [ ] So sánh **origin exact** gồm scheme, hostname, effective port; không dùng substring/prefix hay chỉ hostname.
- [ ] Receiver kiểm **`event.source`** khớp iframe/popup cụ thể, trừ những flow có kiến trúc xác thực tương đương được đánh giá riêng.
- [ ] Không coi source check thay origin check; không tin một window giữ nguyên origin sau navigation.
- [ ] Mỗi origin/window chỉ được dùng **message types và actions** đã cấp phép.
- [ ] `event.data` được validate theo schema: type, required fields, extra fields, kiểu, range, length.
- [ ] Không có raw dispatch theo tên function/method lấy từ data.
- [ ] Message chứa requestId/nonce/session được kiểm TTL, lifecycle/replay khi cần.
- [ ] Không thực thi hành động nhạy cảm chỉ dựa vào một message success flag; backend kiểm trạng thái/quyền.
- [ ] Không gửi token hoặc thông tin người dùng ngoài nhu cầu của đối tác.
- [ ] Dữ liệu message không đi vào `innerHTML`, `eval`, `new Function`, raw CSS hoặc URL không có policy.
- [ ] Với text trong DOM, dùng `textContent` hoặc `createTextNode`.
- [ ] Với URL/redirect, validate scheme/origin/permission trước khi điều hướng.
- [ ] Đã xác định hành vi với `about:blank`, `data:`, sandboxed iframe và opaque-origin `"null"`.
- [ ] Không coi `event.origin === "null"` là xác thực.
- [ ] Các MessagePort được cấp qua bootstrap có kiểm soát và đóng khi hết phiên.
- [ ] Popup/iframe navigation, opener policy, COOP/sandbox được test theo môi trường thực tế.
- [ ] IDN/Punycode, port/scheme variation được kiểm thử nếu ứng dụng hỗ trợ.
- [ ] Có unit test cho origin/source/schema/session và integration test giữa ít nhất hai origin.
- [ ] Có test window khác cùng origin, frame navigate, wildcard leak, malformed payload và rate abuse.
- [ ] Có test tenant/role authorization độc lập với kiểm sender.
- [ ] Security headers, CSP và những cơ chế browser khác chỉ là lớp bổ sung; không thay origin/schema validation.
- [ ] Khi cập nhật partner URL, iframe/popup framework hoặc browser policy, chạy regression tests.

## 37. Ghi nhớ

- **`postMessage` là kênh liên lạc cross-origin, không phải kênh dữ liệu tự động đáng tin.** Payload vẫn cần được kiểm tra như input ngoài ranh giới.
- **Sender dùng exact `targetOrigin`** để giới hạn origin đích; **receiver kiểm `event.origin` exact** để giới hạn origin nguồn. Hai kiểm soát này **không thay thế nhau**.
- **Kiểm cả `event.source`** khi cần gắn message với iframe/popup cụ thể; origin đúng không bảo đảm đúng window hoặc đúng quyền.
- **`event.data` là dữ liệu không tin cậy**, phải qua schema, allowlist type/action, giới hạn kích thước và authorization. Không đưa raw message vào `innerHTML`/`eval`.
- **Window có thể navigate**. `event.origin` là snapshot tại lúc gửi, `event.source` không tự bảo đảm nội dung hiện tại và reply cần targetOrigin được kiểm soát.
- **Opaque origin `"null"` không phải danh tính tin cậy**; với iframe sandbox/data URL cần giao thức capability hạn chế hoặc kiến trúc origin riêng.
- **RequestId/nonce/MessageChannel** giúp quản lý phiên và kênh, nhưng không tự thay origin check, backend verification hoặc kiểm soát quyền.
- Phòng vệ đầy đủ là **origin + source + schema + session + quyền + safe DOM sink + kiểm thử browser đa origin**.
