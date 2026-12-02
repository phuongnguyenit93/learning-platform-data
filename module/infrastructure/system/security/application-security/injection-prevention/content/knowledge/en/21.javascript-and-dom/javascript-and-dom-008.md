# Event handler injection: ngăn dữ liệu trở thành mã xử lý sự kiện trong JavaScript và DOM

> **Chương:** JavaScript và DOM  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Trọng tâm:** Event handler injection — khi dữ liệu không tin cậy bị đưa vào cú pháp xử lý sự kiện HTML/JavaScript, dẫn đến XSS hoặc hành vi DOM ngoài ý muốn. Bài học tập trung tách code khỏi dữ liệu, sử dụng event listeners, DOM APIs an toàn, contextual output encoding, kiểm thử và phòng vệ nhiều lớp.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích event handler của trình duyệt và phân biệt **inline `on*` attributes**, DOM property handler và `addEventListener`.
2. Xác định **source** chưa tin cậy và **sink** khiến chuỗi bị diễn giải như JavaScript: HTML parsing, `setAttribute("onclick", ...)`, `innerHTML` hoặc template source.
3. Mô tả vì sao HTML attribute escaping **không phải JavaScript-source escaping** khi một thuộc tính chứa mã, và vì sao cần tránh thiết kế hai tầng parser đó.
4. Xây component an toàn bằng **`createElement`, `textContent`, `value`, `dataset` và `addEventListener`** với callback cố định do ứng dụng viết.
5. Áp dụng event delegation với **action allowlist**, xử lý `event.target` đúng kiểu, và kiểm tra ranh giới container.
6. Nhận diện stored/DOM-based XSS, framework escape hatches, rich text/SVG và các điểm dữ liệu bị parse lại thành markup.
7. Hiểu vai trò và giới hạn của **CSP, `script-src-attr`, Trusted Types, HTML sanitizer, validation và authorization**.
8. Viết unit/integration tests đảm bảo input không tạo thuộc tính `on*`, listener không bị thay thành code, và không có hành động vượt quyền.

## 1. Event handler trong trình duyệt là gì?

**Event** là sự kiện mà trình duyệt hoặc code ứng dụng phát ra, như người dùng nhấp nút (`click`), nhập liệu (`input`), gửi form (`submit`), tải tài nguyên (`load`), hoặc xảy ra lỗi khi tải (`error`).

**Event handler** là đoạn code phản ứng với event đó. Trình duyệt cho phép gắn handler bằng nhiều cơ chế. Các cơ chế nhìn giống nhau về tác dụng cuối cùng nhưng **khác nhau rất lớn về an toàn khi có dữ liệu không tin cậy**.

### 1.1. Inline HTML event-handler attribute

```html
<button onclick="showDetails()">Xem chi tiết</button>
```

Ở đây `onclick` là **thuộc tính HTML chứa JavaScript source**, không phải một string data thông thường. Khi phù hợp với event và chính sách bảo mật trình duyệt, nội dung attribute được xử lý như code.

Ví dụ các thuộc tính liên quan:

- `onclick` — khi nhấp vào một phần tử.
- `oninput` — khi trường nhập thay đổi giá trị.
- `onsubmit` — khi gửi form.
- `onfocus` hoặc `onblur` — khi trạng thái focus thay đổi.
- `onload` hoặc `onerror` — khi tài nguyên tải thành công/thất bại ở những phần tử hỗ trợ.

Danh sách trên **không phải một blacklist đầy đủ**. Trình duyệt, namespace HTML/SVG và loại element có nhiều event handler attributes khác nhau. Vì vậy, không thể bảo vệ bằng cách chỉ lọc vài chuỗi `onclick`/`onload`.

### 1.2. DOM event handler property

```js
const button = document.getElementById("details-button");

button.onclick = () => {
  showDetails();
};
```

Ở đây ứng dụng **gán một function do code tin cậy định nghĩa** cho thuộc tính `onclick` của DOM object. Không có chuỗi input nào được đưa vào parser JavaScript như source.

Đừng nhầm điều này với:

```js
// KHÔNG AN TOÀN: đặt source code do user kiểm soát vào HTML attribute.
button.setAttribute("onclick", rawHandlerCode);
```

`setAttribute("onclick", ...)` thao tác với **event-handler content attribute**, có thể khiến chuỗi trở thành mã xử lý sự kiện. Ngược lại, phép gán `button.onclick = callbackFunction` cung cấp một function object, không tự parse string nguồn code. **Không nên dựa vào `button.onclick = rawString` để thêm handler**: DOM property handler được thiết kế cho callback, và gán string không phải cách đăng ký handler an toàn hay đáng tin cậy.

### 1.3. `addEventListener` — lựa chọn nên dùng

```html
<button id="details-button" type="button">
  Xem chi tiết
</button>
```

```js
const button = document.getElementById("details-button");

button.addEventListener("click", () => {
  showDetails();
});
```

`addEventListener` gắn **callback function** cho một loại event đã chọn; không yêu cầu gửi một đoạn JavaScript string cho trình duyệt biên dịch.

Ưu điểm:

- Dễ tách JavaScript thành file được phát hành/kiểm tra.
- Dễ quản lý nhiều listener, hủy listener, capture/once/passive theo nhu cầu.
- Phù hợp với CSP nghiêm ngặt không cho phép inline event-handler attributes.
- Không cần phép nối source code với dữ liệu từ request.
- Dễ viết unit test rằng người dùng không thể thay đổi function nào được đăng ký.

**Lưu ý:** sử dụng `addEventListener` là biện pháp ngăn **event handler source injection**, không tự ngăn logic sai quyền. Callback vẫn có thể bị lỗi nếu bên trong đưa dữ liệu vào `innerHTML`, `eval`, URL nguy hiểm hoặc một API backend thiếu authorization.

## 2. Event handler injection xảy ra tại ranh giới nào?

Event handler injection là tình huống dữ liệu chưa tin cậy bị chuyển thành **phần code của một event handler** hoặc điều khiển cách tạo/đăng ký một handler ngoài chính sách. Trong ứng dụng web, nó thường là một nhánh của **cross-site scripting (XSS)**.

### Ví dụ 1: Server ghép tên người dùng vào source `onclick`

```js
// KHÔNG AN TOÀN: rawName lấy từ request hoặc database.
const html =
  '<button onclick="greet(\'' + rawName + '\')">' +
  'Chào người dùng</button>';
```

Người lập trình có ý định gọi `greet(name)`, nhưng `rawName` được đưa thẳng vào **JavaScript string literal nằm bên trong HTML attribute**. Dấu nháy và ký tự điều khiển có thể ảnh hưởng cả:

1. **HTML attribute parsing** — nơi xác định giá trị `onclick` bắt đầu/kết thúc.
2. **JavaScript parsing** — nơi xử lý nội dung attribute như nguồn mã.

Nếu không kiểm soát chính xác từng ngữ cảnh, dữ liệu có thể làm thay đổi handler thực sự được đánh giá. Cơ chế này khác với việc hiển thị tên trong một text node.

### Ví dụ 2: HTML động chứa sự kiện ngoài ý định

```js
// KHÔNG AN TOÀN: text từ một bình luận được parse như HTML.
commentsContainer.innerHTML = comment.body;
```

Nếu `comment.body` chứa markup có event-handler attributes, trình duyệt có thể tạo DOM element với handler ngoài ý định. Không cần ứng dụng chủ động viết dòng `setAttribute("onclick", ...)`: chính việc parse HTML không tin cậy là một đường tạo event handlers.

**Không nên giả định** script tag được chèn qua `innerHTML` luôn tự chạy. Dù có cơ chế hạn chế thực thi một số script element khi chèn bằng `innerHTML`, rủi ro XSS vẫn hiện diện qua event-handler attributes, URL và các DOM behaviors khác. Kiểm thử cần xem **DOM và side effects**, không chỉ kiểm tra có xuất hiện thẻ `<script>`.

### Ví dụ 3: API trực tiếp thiết lập thuộc tính

```js
// KHÔNG AN TOÀN nếu value do client có thể điều khiển.
element.setAttribute("onmouseover", userDefinedAction);
```

Ở đây tên thuộc tính là một event handler attribute và giá trị có thể được trình duyệt xem là JavaScript source. Một API có tên `setAttribute` nghe giống thao tác dữ liệu, nhưng **ngữ nghĩa tên thuộc tính quyết định sink có an toàn hay không**.

### Sơ đồ ranh giới

```mermaid
flowchart TD
  A["Request, comment, URL, DB, webhook"] --> B["Dữ liệu chưa tin cậy"]
  B --> C{"Cách tạo giao diện"}
  C -->|Ghép HTML/source| D["innerHTML / template / setAttribute on*"]
  D --> E["HTML parser tạo event handler attribute"]
  E --> F["JavaScript event handler chạy khi event xảy ra"]
  F --> G["DOM, API, state, thông tin phiên"]
  C -->|DOM text + listener tĩnh| H["createElement + textContent"]
  H --> I["addEventListener(callback do app định nghĩa)"]
  I --> J["Kiểm tra quyền và xử lý dữ liệu như data"]
```

**Điểm cần kiểm soát:** input từ người dùng hoặc nguồn ngoài **không được trở thành một đoạn handler code**.

## 3. Tại sao escaping chỉ cho HTML chưa đủ nếu vẫn nhúng JavaScript trong attribute?

Xét thuộc tính:

```html
<button onclick="greet('VALUE')">Chào</button>
```

Ở đây có **hai ngôn ngữ lồng nhau**:

- Phía ngoài là **HTML attribute** được quote bằng dấu nháy kép.
- Phía trong là **JavaScript source** với string literal quote bằng dấu nháy đơn.

Một bộ encoder HTML cho attribute có thể biến dấu nháy thành character reference. Nhưng khi HTML parser đọc attribute, character references có thể được **giải mã** thành ký tự có ý nghĩa với JavaScript trước khi handler source được phân tích.

Vì thế, **HTML escaping không tự tạo một JavaScript string literal an toàn**. Ngược lại, nếu chỉ escape theo JavaScript mà không xử lý quote và các ranh giới của HTML attribute, HTML parser vẫn có thể kết thúc attribute trước khi code được phân tích.

### Kết luận thiết kế

Để tránh hai tầng encoding khó kiểm chứng, **đừng tạo dynamic inline handler**. Đặt callback trong JavaScript cố định và cung cấp value qua biến hoặc DOM data attribute được render như **dữ liệu**.

```html
<button id="greet-button" type="button">
  Chào
</button>
<p id="greeting-output"></p>
```

```js
// name đến từ JSON API hoặc data được render an toàn.
const name = state.displayName;

document.getElementById("greet-button")
  .addEventListener("click", () => {
    document.getElementById("greeting-output")
      .textContent = "Xin chào " + name;
  });
```

Không có input nào nằm trong `onclick` hoặc JavaScript source string được tạo động.

**Nguyên tắc chung của module Injection Prevention:** hãy tránh cho dữ liệu bị diễn giải lại như cú pháp của sink — tương tự SQL dùng bind parameters, LDAP dùng escaping đúng filter, XPath dùng variable binding, shell dùng executable/argv tách biệt và template dùng named render context.

## 4. Phân biệt source, sink và điều kiện kích hoạt

Một lỗi có thể tồn tại dù event chưa được kích hoạt trong unit test. Cần xác định cả **nguồn dữ liệu** và **điểm diễn giải**.

| Vai trò | Ví dụ | Câu hỏi kiểm tra |
|---|---|---|
| Source từ mạng | `location.search`, `location.hash`, request body | Người ngoài có thể thay đổi giá trị không? |
| Source đã lưu | Comment, profile, CMS, bản ghi DB | Dữ liệu có nguồn gốc từ người dùng cũ không? |
| Source bên thứ ba | Webhook, partner API, import CSV | Có đang tin nhầm dữ liệu từ service khác không? |
| HTML parsing sink | `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` | Input có thể tạo attribute `on*` không? |
| Attribute sink | `setAttribute("onclick", value)` | Tên attribute có làm value trở thành code không? |
| Template sink | Ghép raw input vào HTML/template source | Browser/template engine sẽ parse cú pháp nào? |
| JavaScript execution sink | `eval`, `new Function`, string `setTimeout` | Có đang biên dịch text thành code khác không? |
| Safe text sink | `textContent`, `createTextNode`, `value` | Dữ liệu có được giữ là text/data không? |
| Event registration | `addEventListener("click", callback)` | Callback do ứng dụng định nghĩa hay do input điều khiển? |

### 4.1. DOM-based, reflected và stored XSS

- **Reflected XSS:** dữ liệu từ request được phản chiếu vào HTML response theo cách có thể tạo event handler code.
- **Stored XSS:** comment/profile/tài liệu được lưu, sau đó hiển thị cho người khác qua HTML parsing sink.
- **DOM-based XSS:** JavaScript phía client đọc một source như URL fragment hoặc JSON response rồi ghi vào DOM sink nguy hiểm.

Cả ba có thể liên quan event handler attributes; phân loại theo **đường đi của input** chứ không phải riêng tên attribute.

### 4.2. Event chỉ là “điều kiện chạy”, không phải hàng rào

Một handler có thể được kích hoạt bởi click, focus, load/error hoặc các event do code phát ra. Trình duyệt có thể tạo một số event tự động theo trạng thái tài nguyên hay DOM. Vì thế, việc nói “user phải tự click thì mới sao” không phải biện pháp an toàn.

Cũng không nên cố lập một blacklist những event có thể “tự động chạy”. Bề mặt event thay đổi theo loại element, SVG và API trình duyệt. Thay vì chặn theo một số event name, **không cho HTML chưa tin cậy tạo event-handler code**.

## 5. Cách làm ưu tiên: dựng DOM có cấu trúc và xử lý data như text

Giả sử ứng dụng hiển thị một danh sách comment với tên người viết và nội dung.

### 5.1. Mẫu có nguy cơ

```js
function appendCommentUnsafe(container, comment) {
  // KHÔNG AN TOÀN: cả tác giả và nội dung bị parse thành HTML.
  container.innerHTML +=
    '<article onclick="openProfile(\'' + comment.userId + '\')">' +
    '<h3>' + comment.authorName + '</h3>' +
    '<p>' + comment.body + '</p>' +
    '</article>';
}
```

Mẫu này có nhiều vấn đề độc lập:

- `comment.userId` được đưa vào source handler `onclick`.
- `authorName` và `body` được parse như HTML.
- `innerHTML +=` có thể parse lại cả subtree cũ, làm mất listener/state hoặc gây side effect không mong muốn.
- Không có kiểm soát quyền xem profile nếu `openProfile` dựa vào ID tự khai.

### 5.2. Mẫu an toàn hơn với DOM APIs

```js
function appendComment(container, comment) {
  if (!comment ||
      typeof comment.userId !== "string" ||
      typeof comment.authorName !== "string" ||
      typeof comment.body !== "string") {
    throw new TypeError("Invalid comment data");
  }

  const article = document.createElement("article");
  article.className = "comment";

  const title = document.createElement("h3");
  title.textContent = comment.authorName;

  const body = document.createElement("p");
  body.textContent = comment.body;

  const button = document.createElement("button");
  button.type = "button";
  button.textContent = "Xem hồ sơ";

  // Callback source do ứng dụng định nghĩa; userId chỉ là dữ liệu.
  const userId = comment.userId;
  button.addEventListener("click", () => {
    openProfileById(userId);
  });

  article.append(title, body, button);
  container.append(article);
}
```

Tính chất bảo vệ:

1. `createElement` tạo **element theo tên cố định** từ code, không parse một chuỗi HTML ngoài.
2. `textContent` biến text thành text node, không tạo tag/attribute.
3. `addEventListener` nhận function đã viết sẵn, không biến `userId` thành JavaScript source.
4. `button.type = "button"` tránh một số tình huống nhầm nút với form submit.
5. `userId` vẫn phải được validate đúng ID và endpoint profile phải **kiểm tra authorization** khi nhận yêu cầu.

**Không nên viết** `document.createElement(req.body.tagName)` hoặc `element.setAttribute(req.body.attributeName, req.body.value)` khi tên tag/attribute không qua allowlist. Khi client kiểm soát **cấu trúc DOM**, ranh giới dữ liệu–cú pháp vẫn có thể bị vượt qua ở nơi khác.

## 6. Đăng ký listener đúng cách với state động

Một trường hợp phổ biến: ứng dụng cần cho user thay đổi thông điệp trong lúc trang đang chạy. Không cần dựng lại handler source mỗi lần giá trị đổi.

```html
<input id="message-input" type="text">
<button id="preview-button" type="button">Xem trước</button>
<output id="preview-output"></output>
```

```js
const input = document.getElementById("message-input");
const button = document.getElementById("preview-button");
const output = document.getElementById("preview-output");

button.addEventListener("click", () => {
  const message = input.value;

  // Không có JavaScript source nào được tạo từ message.
  output.textContent = message;
});
```

### 6.1. `onclick = function` cũng có thể an toàn

```js
button.onclick = function handlePreview() {
  output.textContent = input.value;
};
```

Phép gán function object như trên không phải injection. Dù vậy, `addEventListener` thường được ưu tiên vì không ghi đè property handler đã có và cho phép quản lý nhiều listener.

### 6.2. Không chuyển data thành code bằng `Function`/`eval`

```js
// KHÔNG AN TOÀN: biến nội dung người dùng thành JavaScript.
button.addEventListener(
  "click",
  new Function(userSubmittedHandler)
);
```

Dòng trên vẫn dễ bị code injection dù sử dụng `addEventListener` ở bước cuối. Phần nguy hiểm là `new Function(userSubmittedHandler)` đã **biên dịch source không tin cậy** trước khi đăng ký.

Nếu sản phẩm thực sự cần một “action builder”, hãy mô hình hóa các action thành **enum + tham số** và dispatch qua registry được kiểm soát, không cho phép user viết JavaScript source tùy ý.

### 6.3. Xử lý listener lifecycle

Khi component bị hủy hoặc cập nhật nhiều lần, listener có thể bị gắn trùng. Đây chủ yếu là vấn đề logic/tài nguyên, nhưng cũng có thể khiến hành động nhạy cảm bị gọi nhiều lần.

```js
function bindPreview(button, input, output, signal) {
  button.addEventListener("click", () => {
    output.textContent = input.value;
  }, { signal });
}

const controller = new AbortController();
bindPreview(button, input, output, controller.signal);

// Khi component bị hủy:
controller.abort();
```

Một pattern khác là gắn listener một lần cho component có lifecycle rõ ràng. Đừng dùng việc “rebuild HTML bằng innerHTML” như cách đăng ký listener mới; nó làm tăng bề mặt HTML parsing và có thể mất event state.


## 7. Event delegation: một listener cho nhiều phần tử mà không cần inline `onclick`

Với bảng có hàng trăm nút hành động, ứng dụng có thể đặt **một listener trên container** và dựa vào event bubbling để xác định nút nào được nhấn. Đây là *event delegation*.

### 7.1. Anti-pattern: sinh handler cho từng hàng bằng HTML string

```js
// KHÔNG AN TOÀN: orderId được nối vào source onclick.
row.innerHTML =
  '<button onclick="approveOrder(\'' + orderId + '\')">' +
  'Duyệt</button>';
```

Nếu `orderId` bị client điều khiển hoặc lấy từ một source bên ngoài, nó trở thành một phần của JavaScript trong attribute.

### 7.2. Dùng dữ liệu trong `dataset` và một callback cố định

HTML có thể do server render an toàn:

```html
<div id="orders">
  <button
    type="button"
    data-action="view"
    data-order-id="a73f4f85-7e5d-44c9-b2ab-7d38151ab486">
    Xem đơn
  </button>
  <button
    type="button"
    data-action="approve"
    data-order-id="a73f4f85-7e5d-44c9-b2ab-7d38151ab486">
    Duyệt đơn
  </button>
</div>
```

Trong code tạo động, ưu tiên DOM APIs:

```js
function makeOrderButton(action, orderId, label) {
  if (action !== "view" && action !== "approve") {
    throw new Error("Unsupported action");
  }

  const button = document.createElement("button");
  button.type = "button";
  button.dataset.action = action;
  button.dataset.orderId = orderId;
  button.textContent = label;
  return button;
}

const container = document.getElementById("orders");

container.addEventListener("click", (event) => {
  if (!(event.target instanceof Element)) return;

  const button = event.target.closest("button[data-action]");
  if (!(button instanceof HTMLButtonElement)) return;

  // Chỉ nhận button thuộc vùng component mong muốn.
  if (!container.contains(button)) return;

  const action = button.dataset.action;
  const orderId = button.dataset.orderId;
  if (typeof orderId !== "string" || !isValidUuid(orderId)) {
    return;
  }

  switch (action) {
    case "view":
      viewOrder(orderId);
      break;
    case "approve":
      requestApproval(orderId);
      break;
    default:
      // Không dispatch tên hàm bất kỳ từ dataset.
      break;
  }
});
```

`isValidUuid` là hàm validation do ứng dụng cung cấp; code minh họa tập trung vào cấu trúc event delegation. Với thao tác nhạy cảm, `requestApproval` phải gọi endpoint có **kiểm tra identity, role, tenant và quyền trên đơn hàng**.

**Bất biến bảo mật:** `data-action` là **dữ liệu chọn giữa hai nhánh** do code định nghĩa, không phải source code. `data-order-id` là một định danh được validate, không phải quyền hạn; biết ID không chứng minh được phép duyệt.

### 7.3. Các điểm dễ sai của event delegation

- `event.target` có thể là một phần tử con của nút; dùng `closest` khi phù hợp thay vì giả định target là button.
- Listener phải kiểm tra nút tìm được có **nằm trong container** mong muốn. Nếu không, có thể thao tác với một nút thuộc phần khác của trang.
- Dữ liệu trong `dataset` là string và **có thể bị người dùng sửa trong DevTools**. Không dùng `data-role="admin"` để cấp quyền server.
- Không viết `window[button.dataset.action](...)`, `eval(button.dataset.action)` hay `new Function(...)`; đây là cách biến action string thành dynamic capability.
- Nếu phần tử chứa nút được lồng trong component khác, cần cân nhắc bubbling/capture và việc một click có thể kích hoạt nhiều listener; hành động nhạy cảm nên có kiểm soát idempotency và xác thực phía server.
- `event.isTrusted` không phải cơ chế authorization; event do người dùng tạo thật vẫn có thể mang dữ liệu đã bị thay đổi.

### 7.4. Registry rõ hơn khi số action tăng

```ts
type Action = "view" | "approve" | "archive";

const handlers: Record<Action, (id: string) => void> = {
  view: (id) => viewOrder(id),
  approve: (id) => requestApproval(id),
  archive: (id) => requestArchive(id),
};

function dispatch(action: unknown, id: unknown) {
  if (typeof id !== "string" || !isValidUuid(id)) {
    return;
  }
  if (action !== "view" &&
      action !== "approve" &&
      action !== "archive") {
    return;
  }
  handlers[action](id);
}
```

Việc chọn từ registry cố định dễ review hơn tra hàm động trên `window`, object service hoặc prototype. Tuy nhiên, registry chỉ kiểm soát **loại hành động được gọi ở frontend**; backend vẫn phải kiểm tra quyền hành động thật.

## 8. Truyền dữ liệu vào HTML và thuộc tính `data-*` đúng cách

`dataset` là cơ chế lưu **dữ liệu** trong DOM, nhưng nếu server tạo HTML string chứa thuộc tính `data-*`, HTML parser vẫn cần escaping đúng ngữ cảnh.

Ví dụ template do developer viết:

```html
<button
  type="button"
  data-user-id="{{ user_id }}"
  id="profile-button">
  Xem hồ sơ
</button>
```

Ở đây, `user_id` phải được **encode cho HTML attribute value được quote**, theo chính sách template engine. Không viết:

```html
<!-- KHÔNG NÊN: giá trị attribute không có quote -->
<button data-user-id={{ user_id }}>Xem hồ sơ</button>
```

Nếu code tạo element phía client, dùng DOM property/`dataset` trực tiếp:

```js
const button = document.createElement("button");
button.type = "button";
button.dataset.userId = userId;
button.textContent = "Xem hồ sơ";
```

Không cần tự viết một chuỗi HTML; browser giữ `userId` như **giá trị thuộc tính**, không như JavaScript source.

### 8.1. Cấm tên thuộc tính động không kiểm soát

Mẫu có nguy cơ:

```js
// KHÔNG AN TOÀN: caller quyết định cả tên attribute.
element.setAttribute(request.attrName, request.attrValue);
```

Nếu `request.attrName` có thể trở thành một `on*` attribute hoặc một thuộc tính URL/HTML đặc biệt, ứng dụng đã giao **cấu trúc DOM** cho nguồn ngoài.

Thay bằng registry:

```js
function updateProfileDisplay(element, raw) {
  if (!raw || typeof raw !== "object") {
    throw new TypeError("Expected profile data");
  }

  if (typeof raw.userId === "string") {
    element.dataset.userId = raw.userId;
  }
  if (typeof raw.title === "string") {
    element.title = raw.title;
  }
}
```

Hai thuộc tính được chọn bởi code; `userId`/`title` chỉ đóng vai trò data. Với ID, vẫn cần validation theo schema miền giá trị, và với title nên giới hạn độ dài để tránh UI abuse.

### 8.2. Không đưa dữ liệu vào thuộc tính có ý nghĩa mã

Đừng dùng:

```html
<button onclick="{{ user_value }}">...</button>
<a href="javascript:{{ user_value }}">...</a>
```

Giải pháp không phải tìm cách nối chuỗi “an toàn hơn” bên trong `onclick` hay `javascript:`. Hãy dùng callback cố định và event listener. Nếu phải điều hướng tới URL, dùng URL parser, allowlist scheme/host hoặc route nội bộ được server xây từ ID.

### 8.3. URL attribute là sink khác event attribute

```js
link.setAttribute("href", urlFromApi);
```

Dòng này không tự tạo event handler, nhưng URL có thể ảnh hưởng điều hướng hoặc thực thi theo scheme/behavior trình duyệt. Nên dùng `new URL(value, location.origin)` để phân tích theo mục đích, yêu cầu `http:`/`https:` hoặc route nội bộ hợp lệ theo chính sách, sau đó gán URL đã được kiểm tra.

**Không dùng** URL allowlist thay cho kiểm tra quyền: một đường dẫn nội bộ hợp lệ vẫn có thể trỏ tới tài nguyên thuộc tenant khác.

## 9. Template server-side: binding dữ liệu không có nghĩa được phép sinh inline handler

Trong ứng dụng render HTML ở backend, đường đi phổ biến gây XSS là **nối chuỗi** hoặc **đặt dữ liệu vào ngữ cảnh có chứa JavaScript**.

### 9.1. Mẫu nguy hiểm trong server-rendered template

```html
<!-- KHÔNG NÊN: biến chưa tin cậy đi vào JavaScript source. -->
<button onclick="showUser('{{ user_name }}')">
  Hiển thị
</button>
```

Ngay cả nếu template engine tự động HTML-escape `user_name`, **JavaScript handler context** cần quy tắc khác. HTML attribute entity decoding có thể khôi phục ký tự trước khi JavaScript parser xử lý source.

Mẫu ưu tiên:

```html
<button
  id="show-user"
  data-user-name="{{ user_name }}"
  type="button">
  Hiển thị
</button>
<p id="user-output"></p>
```

Đoạn JS tĩnh:

```js
const button = document.getElementById("show-user");
const output = document.getElementById("user-output");

button.addEventListener("click", () => {
  output.textContent = button.dataset.userName ?? "";
});
```

Trong template, `user_name` cần được HTML-attribute-escape. Trong JS, `dataset.userName` được dùng như **string**, không bị đưa lại qua code compiler.

### 9.2. Event handler source trong `<script>` cũng cần tránh

Một số mã cố nhúng data vào JavaScript để đăng ký listener:

```html
<script>
  button.addEventListener("click", () => {
    showUser("{{ user_name }}");
  });
</script>
```

Dù dùng `addEventListener`, `user_name` vẫn được server đưa thẳng vào **JavaScript source string**. Đó là **rủi ro context encoding khác**. `addEventListener` không tự cứu được nếu một phần **callback source** bị tạo bằng phép nối từ dữ liệu.

Hướng tốt hơn là external JS + JSON API hoặc HTML-safe JSON data island, rồi callback cố định sử dụng giá trị sau parse.

### 9.3. Chú ý `</script>` và HTML parser

Nếu server đặt JSON vào `<script>`, dữ liệu có chứa `</script>` có thể khiến **HTML parser** kết thúc thẻ trước khi JavaScript parser xét nội dung là string. Vì thế **`JSON.stringify` đơn lẻ chưa đủ** cho HTML script embedding: cần serializer HTML-safe (chẳng hạn mã hóa `<` thành chuỗi `\u003c` trong source JSON) hoặc helper đáng tin của framework.

```html
<script id="initial-state" type="application/json">
  {{ initial_state | tojson }}
</script>
<script src="/static/page.js" defer></script>
```

Ví dụ trên dùng **Jinja2 `tojson`** trong template đúng context. `type="application/json"` không chạy như JavaScript, nhưng HTML parser vẫn phải được bảo vệ khỏi `</script>`; vì thế cần serializer đúng. JS tĩnh đọc `textContent` và `JSON.parse`, không dùng `eval`.

**Chú ý:** `tojson` cho script HTML không đồng nghĩa an toàn nếu đặt trong một HTML attribute dùng dấu quote kép; mỗi sink phải được xem riêng.

## 10. DOM-based XSS qua HTML parser và rich text

Một ứng dụng có thể cho phép khách hàng viết mô tả dạng HTML, Markdown hoặc nội dung từ một trình soạn thảo rich text. Khác với tên hiển thị, nhu cầu này có thể cần cho phép **một tập thẻ HTML**.

### 10.1. Không chuyển mọi rich text thành HTML thô

```js
// KHÔNG AN TOÀN nếu content chứa markup chưa được xử lý.
preview.innerHTML = content;
```

Nếu nguồn HTML chứa `on*` attributes, một số URL có scheme nguy hiểm hoặc SVG/MathML với semantics riêng, DOM có thể xuất hiện behavior không mong muốn.

Điều quan trọng: **đừng tự tạo sanitizer bằng regex xóa một vài `on...=`**. HTML parsing có nhiều biến thể về quote, entity, case, namespace và cú pháp; blacklist regex rất dễ thiếu.

### 10.2. Nếu chỉ cần text, dùng `textContent`

```js
preview.textContent = content;
```

Đây là cách đơn giản nhất, vì text không được parse thành element/attribute.

### 10.3. Nếu cần rich HTML, dùng sanitizer được duy trì

Một thư viện sanitizer chuyên dụng như DOMPurify có thể giúp loại bỏ những tag, attribute, URL pattern không được phép khi được **cấu hình, cập nhật và dùng đúng**.

Ví dụ minh họa trong browser nơi thư viện đã được ứng dụng cài đặt:

```js
// Chỉ minh họa hướng sử dụng: phải kiểm tra policy thực tế.
const safeHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});

preview.innerHTML = safeHtml;
```

Điều cần review:

- Chính sách tag/attribute/URL scheme của thư viện có phù hợp chức năng không?
- Có chặn các `on*` attributes và những behavior scripting không?
- Có cho phép SVG/MathML/iframe/style hay custom tags không? Nếu không cần, đừng bật.
- Có thao tác hậu xử lý nào **sửa/ghép HTML sau sanitize**, làm mất bảo đảm không?
- Có khác biệt parsing giữa môi trường SSR, browser, iframe hoặc thư viện DOM server-side không?
- Đã test với phiên bản sanitizer, browser và HTML fragment thực tế chưa?

**Không có sanitizer HTML dùng cho mọi sink.** Nếu content sau đó được đưa vào JavaScript source, URL hoặc template engine, cần cơ chế bảo vệ riêng của sink mới. Tốt hơn là không recompile rich text vào code.

### 10.4. SVG và MathML không phải “HTML vô hại”

SVG/MathML có ngữ nghĩa parser/namespace và các tính năng tương tác khác HTML text thông thường. Nếu sản phẩm không cần nhúng markup đó, không cấp quyền. Nếu cần, phải dùng thư viện/policy sanitizer chuyên nghiệp và kiểm thử trên browser được hỗ trợ.

### 10.5. DOM clobbering và logic sai khi có markup động

Khi HTML do user kiểm soát được đưa vào DOM, họ có thể tạo các phần tử mang `id`/`name` trùng với tên mà code sử dụng. Tùy cách ứng dụng truy cập global hoặc tìm element, điều này có thể gây **DOM clobbering** hoặc thay đổi logic ngoài ý muốn.

Khắc phục bằng cách không nhận raw HTML khi không cần; khi cho rich content, giới hạn các tag/attribute như `id`/`name` theo policy; truy cập DOM qua reference/selector rõ ràng, kiểm tra kiểu element và phạm vi container.

Đừng dùng **`window.someName`** suy ra từ DOM element hoặc thuộc tính do user cung cấp làm một đối tượng có quyền trong chương trình.

## 11. Frameworks: data binding khác “raw HTML” hoặc inline event attribute

Các framework hiện đại hỗ trợ viết callback ở mã ứng dụng và render dữ liệu như text. Điều này giảm nhu cầu tạo `on*` attributes từ string, nhưng vẫn có các **escape hatches** cần review.

| Framework / mô hình | Hướng thông thường | Cần chú ý |
|---|---|---|
| React JSX | `onClick={handleClick}` với function | `dangerouslySetInnerHTML`, URL và dynamic code; không tự xây source. |
| Vue | `@click="handleClick"` ở template **được developer biên dịch** | `v-html`, dynamic component/template compiler, data đi vào attribute URL. |
| Angular | `(click)="handleClick()"` ở template đáng tin | `[innerHTML]`, `DomSanitizer.bypassSecurityTrustHtml`, DOM APIs trực tiếp. |
| Svelte | Callback event trong component source do developer viết | `{@html ...}`, DOM sinks và URL do user điều khiển. |
| Vanilla JS | `addEventListener`, `textContent` | `innerHTML`, `setAttribute("on*", ...)`, `eval` và string `setTimeout`. |

**Phân biệt:** cú pháp `@click="handleClick"` của một **Vue SFC do developer viết** là một phần template được build/compile đáng tin; nó **không đồng nghĩa** backend được phép lấy một chuỗi template Vue từ request rồi biên dịch nó trong runtime với quyền ứng dụng.

### React: chuyển dữ liệu qua props, không tự tạo HTML string

```jsx
function ProfileButton({ userId, onView }) {
  return (
    <button type="button" onClick={() => onView(userId)}>
      Xem hồ sơ
    </button>
  );
}
```

`userId` được truyền như data qua props; callback code cố định. Nếu `onView` gọi API đọc profile, backend phải kiểm tra quyền trên `userId`.

Không dùng `dangerouslySetInnerHTML` với nội dung chưa sanitize. Tên API có thể cảnh báo, nhưng cần review cả **những thư viện wrapper** hoặc trình soạn thảo WYSIWYG tự gán HTML.

### Vue: template compilation chỉ dành cho source đáng tin

```vue
<template>
  <button @click="showProfile">Xem</button>
  <p>{{ displayName }}</p>
</template>
```

Template này thuộc mã phát hành; `displayName` là data được render qua interpolation thông thường. Nếu app dùng `v-html="userHtml"`, đó là một HTML parsing sink và cần sanitize/allowlist phù hợp.

Trong các hệ thống cung cấp “live template editor”, không biên dịch một template string do người dùng viết bằng quyền ứng dụng thông thường mà thiếu threat model/capability isolation.

### Angular: hạn chế escape hatch

Cú pháp `(click)="..."` trong component template được developer sở hữu khác với một raw HTML `onclick` attribute do user tạo. Tuy nhiên, nếu code dùng DOM API trực tiếp hoặc `DomSanitizer.bypassSecurityTrustHtml` tùy tiện, vẫn có thể bỏ những hàng rào của framework.

**Không gọi “bypass security” trên user HTML như một cách làm cho UI hiển thị được.** Chỉ sử dụng khi nguồn/trường hợp thực sự được kiểm soát, có chính sách và kiểm thử bảo mật riêng.


## 12. CSP: giảm khả năng chạy inline event handlers

**Content Security Policy (CSP)** giúp trình duyệt giới hạn nguồn được phép thực thi script. Trong một thiết kế ưu tiên JS external và `addEventListener`, CSP có thể giúp ngăn nhiều đường chạy source ngoài ý định nếu HTML injection vẫn xảy ra.

### 12.1. Ví dụ chính sách định hướng

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; script-src-attr 'none'; object-src 'none'; base-uri 'self'
```

Ý nghĩa các phần liên quan:

- `script-src 'self'`: chỉ cho script từ nguồn phù hợp chính sách, đồng thời hạn chế inline script trong nhiều trường hợp khi không có cơ chế cho phép riêng.
- `script-src-attr 'none'`: trong trình duyệt hỗ trợ directive này, đặt chính sách **không cho phép inline event-handler attributes**, ví dụ `onclick="..."`.
- `object-src 'none'`: hạn chế những cơ chế nhúng object có rủi ro.
- `base-uri 'self'`: giới hạn khả năng ảnh hưởng đến URL base của tài liệu.

Đây là **ví dụ để hiểu chính sách**, không phải một cấu hình mặc định cho mọi sản phẩm. Phải test với các script/worker/CDN/cơ chế hydration đang dùng và trình duyệt được hỗ trợ. Khi browser không hỗ trợ một directive, cần xem hành vi fallback và hiệu lực của các directive còn lại.

### 12.2. Nonce không “cấp quyền” cho inline `onclick`

Một inline script có nonce hợp lệ là trường hợp khác với HTML event-handler attribute. **Nonce dùng cho `<script>` không tự hợp thức hóa tất cả inline event attributes**.

```html
<!-- Với CSP nghiêm ngặt, inline onclick này nên bị chặn. -->
<button onclick="showDetails()">Chi tiết</button>
```

Chuyển sang:

```html
<button id="details-button" type="button">Chi tiết</button>
<script src="/static/details.js" defer></script>
```

```js
document.getElementById("details-button")
  .addEventListener("click", showDetails);
```

Nếu sản phẩm cần inline script, nonce phải **mạnh, khó đoán, thay đổi mỗi response** và chỉ cấp cho script đáng tin; không để input kiểm soát nội dung được cấp nonce. Với inline event handlers, giải pháp nên là **loại bỏ chúng**, không mở `'unsafe-inline'` như một cách sửa nhanh.

Một số CSP cơ chế như `'unsafe-hashes'` có thể cho phép những inline handlers được hash, nhưng làm tăng độ phức tạp chính sách và **không phải hướng ưu tiên** cho mã mới. Chỉ dùng khi phải hỗ trợ legacy với review chặt và có kế hoạch loại bỏ.

### 12.3. CSP là phòng vệ bổ sung, không là input sanitizer

CSP không đảm bảo:

- Không có HTML injection ảnh hưởng UI hoặc DOM clobbering.
- Không thể gọi endpoint bị thiếu authorization.
- Một script được CSP cho phép chạy sẽ không sử dụng dữ liệu sai quyền.
- Mọi browser đều hỗ trợ giống nhau.

Vì vậy, dù có CSP, ứng dụng vẫn phải giữ nguồn HTML/JS đáng tin và xử lý data đúng context.

## 13. Trusted Types: kiểm soát một số DOM injection sinks

**Trusted Types** là cơ chế trình duyệt hỗ trợ ràng buộc các API có nguy cơ nhận markup hoặc script source, giúp hạn chế việc đưa một raw string vào những sink được bảo vệ.

Một định hướng chính sách:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html-policy
```

Trong browser hỗ trợ và khi chính sách được áp dụng, một số sink như `innerHTML` có thể yêu cầu giá trị thuộc loại trusted thích hợp thay vì string tùy ý.

### 13.1. Không tạo policy chỉ trả nguyên raw input

Ý tưởng không an toàn:

```js
// KHÔNG NÊN: policy trả lại raw HTML không qua kiểm soát.
const policy = trustedTypes.createPolicy("app-html-policy", {
  createHTML: (value) => value,
});
```

Nếu code tạo `TrustedHTML` cho mọi raw input, mục tiêu của cơ chế đã bị vô hiệu hóa ở tầng logic. Một policy có thể kết hợp sanitizer đáng tin với rules cụ thể:

```js
// Minh họa hướng triển khai; cần review cấu hình DOMPurify và policy.
const policy = trustedTypes.createPolicy("app-html-policy", {
  createHTML: (value) => DOMPurify.sanitize(value, {
    ALLOWED_TAGS: ["p", "strong", "em", "ul", "li", "a"],
    ALLOWED_ATTR: ["href", "title"]
  }),
});

// Chỉ dùng cho vùng thực sự cần rich HTML.
richContentContainer.innerHTML =
  policy.createHTML(untrustedRichHtml);
```

Lưu ý các thư viện sanitizer có thể có chế độ trả trực tiếp `TrustedHTML` tùy cấu hình và phiên bản. Khi kết hợp với policy như trên, phải **kiểm tra contract của giá trị trả về**, tránh lồng/ép kiểu sai hoặc làm mất hiệu lực chính sách.

### 13.2. Trusted Types có giới hạn

- Không phải mọi browser/sink đều có mức hỗ trợ như nhau.
- Không làm cho `onclick` hoặc một URL do client chọn trở nên hợp lệ về nghiệp vụ.
- Không thay validation, authorization hoặc sanitize nếu thật sự cần rich HTML.
- Không tự dọn mọi phần tử nguy hiểm đã tồn tại trong DOM.
- Không sửa code nơi developer chủ động viết callback sai quyền.

Nếu hệ thống không cần raw HTML, **`textContent` luôn đơn giản hơn TrustedHTML**. Dùng Trusted Types để tăng khả năng kiểm soát những điểm buộc phải parse HTML, không phải lý do thêm các điểm parse mới.

## 14. Dữ liệu không tin cậy có thể ở trong DOM từ rất lâu trước khi bị dùng

Một trong những nguyên nhân **stored DOM XSS** là dữ liệu được xử lý qua nhiều bước:

```mermaid
flowchart LR
    A["User lưu comment/profile"] --> B["Database"]
    B --> C["API JSON hoặc HTML SSR"]
    C --> D["Frontend lưu state"]
    D --> E{"DOM sink"}
    E -->|innerHTML| F["HTML parser tạo element + on* attribute"]
    E -->|textContent| G["Text node không có handler code"]
```

Giả sử bình luận được lưu hôm trước chỉ chứa văn bản. Hôm nay một phiên bản frontend mới quyết định hiển thị bằng `innerHTML`. Một string trước đây vô hại đối với JSON response bỗng có thể trở thành **HTML source**.

Điều này minh họa **second-order injection**: dữ liệu đi qua database, queue, cache hoặc file trước khi bị diễn giải sai tại sink sau.

### 14.1. Encode/sanitize tại nơi dùng

- Với text: giữ dữ liệu dạng text, đưa vào `textContent` hoặc template autoescape.
- Với attribute: quote và encode theo HTML attribute context.
- Với URL: kiểm tra scheme, host và mục đích; encode thành phần URL.
- Với HTML rich text: sanitize theo policy tại boundary phù hợp và đảm bảo không có bước sau tạo markup nguy hiểm.
- Với JavaScript: tránh ghép dữ liệu thành source; dùng JSON và callback cố định.

Không lưu một “HTML-escaped value” rồi hy vọng dùng nguyên cho `onclick`, SQL hoặc JavaScript. Mỗi sink có cú pháp riêng; có thể gây **double encoding** hoặc **decode lại thành source** nếu luồng xử lý nhiều lớp.

### 14.2. Hydration và component rendering

Trong ứng dụng SSR + hydration, một phần dữ liệu có thể xuất hiện trong:

- HTML response ban đầu.
- JSON state nhúng vào HTML.
- DOM sau khi framework hydrate.
- Client-side re-render sau khi nhận API response.

Mỗi bước có thể thay đổi sink thực tế. Một giá trị được escape đúng ở SSR nhưng sau đó bị component mới gán vào `innerHTML` vẫn tạo rủi ro. Không chỉ audit template server mà bỏ qua code client sử dụng data sau hydration.

### 14.3. Dữ liệu do AI hoặc công cụ khác tạo vẫn phải được coi như data

Một hệ thống có thể đưa kết quả do AI, crawler hoặc plugin sinh vào UI. Dù nội dung có vẻ là “đề xuất hành động” hoặc markup hợp lệ, nó không được phép tự định nghĩa event handler source, JavaScript callback hoặc quyền truy cập API.

Nếu mô hình sản phẩm cần nút gợi ý hành động, backend/frontend nên biến **action ID có schema** thành UI qua registry, không render raw HTML/JavaScript do mô hình hoặc dịch vụ ngoài trả về.

## 15. Event handler injection và authorization là hai bài toán riêng

Một handler an toàn về mặt cú pháp có thể vẫn gọi một API thiếu kiểm soát quyền.

```js
approveButton.addEventListener("click", async () => {
  // ID lấy từ DOM vẫn có thể bị user sửa hoặc chỉ tới object khác.
  const orderId = approveButton.dataset.orderId;
  await fetch("/api/orders/" + encodeURIComponent(orderId) + "/approve", {
    method: "POST",
    credentials: "same-origin"
  });
});
```

Đoạn code trên **không có injection vào JavaScript source** nhờ callback cố định, nhưng nếu endpoint duyệt đơn chỉ dựa vào ID thì có thể xuất hiện **IDOR/BOLA hoặc sai quyền thao tác**.

Phía server phải kiểm tra:

1. Người gửi đã được **authentication** chưa?
2. Có được duyệt đơn ở tenant đó không?
3. Có quyền với **đúng order ID** đang yêu cầu không?
4. Trạng thái đơn có cho phép duyệt ở thời điểm hiện tại không?
5. Có chống CSRF phù hợp với mô hình session/cookie không?
6. Có cần audit, idempotency hoặc chống gửi hai lần không?

Ẩn nút với `display: none` hoặc chặn `click` trong frontend **không cấp hay thu hồi quyền backend**. Người dùng vẫn có thể gửi request bằng công cụ khác.

### 15.1. Không dùng `event.isTrusted` làm kiểm tra quyền

`event.isTrusted` giúp phân biệt một số event do user agent tạo với event do script phát ra. Nhưng nó không chứng minh quyền truy cập tài nguyên hoặc danh tính người gửi. Không dùng làm căn cứ cấp quyền, bỏ qua xác minh server hoặc quyết định thao tác tài chính/nhạy cảm.

### 15.2. Tránh thay đổi dữ liệu ngoài phạm vi qua action ID

Nếu frontend cho phép `data-action="delete"`, action đó vẫn phải thuộc registry, người dùng phải có quyền tương ứng và server phải xác minh chính tài nguyên được yêu cầu. Action allowlist giúp giới hạn **cấu trúc điều khiển ở UI**, không thay quyền object-level.

## 16. Tình huống thực hành: danh sách đánh giá sản phẩm

Một trang xem đánh giá hiện đang dùng:

```js
function renderReview(review) {
  return `
    <article class="review">
      <h3>${review.author}</h3>
      <p>${review.text}</p>
      <button onclick="openProfile('${review.authorId}')">
        Xem người viết
      </button>
    </article>
  `;
}

reviewsContainer.innerHTML =
  reviews.map(renderReview).join("");
```

Dấu backtick trong ví dụ là syntax JavaScript do developer viết, nhưng **dữ liệu chưa tin cậy** nằm bên trong chuỗi HTML được ghép từ những `review` đến từ API/database.

### 16.1. Đánh giá các rủi ro

- `review.author`/`review.text` được parse thành HTML, có thể sinh tag/attribute ngoài dự kiến.
- `review.authorId` bị đưa vào JavaScript source của inline `onclick`.
- `innerHTML` khiến cả kết quả render trở thành HTML parsing sink.
- `authorId` có thể bị sửa trong client hoặc thuộc tài khoản khác; quyền xem profile không được đảm bảo bởi việc nút có tồn tại.

### 16.2. Thiết kế lại theo DOM APIs

```js
function createReviewNode(review) {
  if (!review ||
      typeof review.author !== "string" ||
      typeof review.text !== "string" ||
      typeof review.authorId !== "string") {
    throw new TypeError("Invalid review");
  }

  const article = document.createElement("article");
  article.className = "review";

  const heading = document.createElement("h3");
  heading.textContent = review.author;

  const paragraph = document.createElement("p");
  paragraph.textContent = review.text;

  const button = document.createElement("button");
  button.type = "button";
  button.textContent = "Xem người viết";

  button.addEventListener("click", () => {
    // openProfileById phải gọi API có kiểm tra quyền.
    openProfileById(review.authorId);
  });

  article.append(heading, paragraph, button);
  return article;
}

function renderReviews(reviews) {
  if (!Array.isArray(reviews)) {
    throw new TypeError("Expected list of reviews");
  }

  const fragment = document.createDocumentFragment();

  for (const review of reviews) {
    fragment.append(createReviewNode(review));
  }

  reviewsContainer.replaceChildren(fragment);
}
```

**Điểm khác biệt:** mã HTML/JS không được dựng từ raw text; tất cả element và listener được xác định bằng API cấu trúc. `replaceChildren` thay các node con bằng fragment do code tạo, không parse một chuỗi HTML từ dữ liệu.

### 16.3. Vì sao chỉ gọi `escapeHtml(review.authorId)` là chưa đủ?

Nếu vẫn để `authorId` nằm trong `onclick="openProfile('...')"`, một encoder HTML text/attribute không tự đảm bảo an toàn cho **JavaScript source nằm trong attribute**. Cách sửa thực chất là **loại bỏ inline event handler**, không chỉ thay một phép quote.

### 16.4. Khi bắt buộc hỗ trợ Markdown đánh giá

Nếu đánh giá có hỗ trợ Markdown, pipeline thích hợp là:

1. Parse Markdown với thư viện được duy trì.
2. Sanitize HTML được sinh ra với policy chỉ cho những tag/attribute/URL cần thiết.
3. Không cho phép event handler attributes và các khả năng scripting.
4. Gắn kết quả vào vùng được kiểm soát, cân nhắc Trusted Types.
5. Không recompile thành JavaScript/template source ở bước sau.

Nếu nhu cầu chỉ là văn bản nhiều dòng, có thể hiển thị qua `textContent` với CSS `white-space: pre-wrap` — đơn giản hơn cho cả an toàn và trải nghiệm.


## 17. Ma trận kiểm thử Event handler injection

Mục tiêu của kiểm thử không chỉ là “chuỗi có được escape không”, mà là **dữ liệu không thay đổi chương trình và cấu trúc DOM theo cách trái phép**.

| Nhóm | Giá trị/điều kiện thử | Kỳ vọng bảo mật |
|---|---|---|
| Text bình thường | Tên người dùng `Mai` | Hiển thị đúng; callback cố định hoạt động. |
| Dấu nháy kép | Tên có `"` | Không đóng HTML attribute ngoài ý muốn. |
| Dấu nháy đơn | `O'Neil` | Không làm thay JavaScript source handler. |
| Dấu backtick | Chuỗi chứa ký tự backtick | Không trở thành JavaScript template literal source. |
| Dấu phân cách HTML | Dữ liệu chứa `<`, `>`, `&` | Text sink không tạo element/attribute mới. |
| Markup chứa `on*` | Dữ liệu trông như HTML có `onerror`/`onclick` | Chỉ là text hoặc bị sanitizer loại bỏ theo policy. |
| Event-like text | Chuỗi `onload=...` | Không trở thành event attribute. |
| SVG/MathML | Chuỗi chứa markup namespace khác | Không được parse như active content nếu không cần. |
| URL lạ | Scheme/host ngoài allowlist | Không được gán vào link hành động. |
| DOM attribute name | Client gửi tên `onmouseover` | Không được dùng làm attribute động. |
| DOM event code | Client gửi string `handler` | Không đi vào `setAttribute("on*", ...)`/`Function`/`eval`. |
| Event delegation | `data-action` khác enum | Không dispatch hàm nào ngoài registry. |
| Event target lồng nhau | Click vào `span` trong button | Xác định đúng button qua `closest`, kiểm tra container. |
| Event ngoài container | Event target thuộc vùng khác | Không xử lý như click của component. |
| DOM thay đổi | Render lại danh sách | Không tạo listener trùng hoặc parse lại HTML ngoài. |
| Stored comment | Bình luận cũ có HTML-looking text | Không có stored XSS khi hiển thị hôm nay. |
| SSR/hydration | State chứa ký tự đặc biệt | Không có bước client re-render vào HTML sink không an toàn. |
| Rich HTML | Nội dung chứa tag/attribute ngoài allowlist | Sanitizer từ chối, không tạo handler code. |
| Trusted Types | Raw string tới `innerHTML` trên browser hỗ trợ | Bị chặn hoặc chỉ đi qua policy an toàn đã review. |
| CSP | Inline handler không được phép | Bị CSP chặn; JS external/listener tĩnh vẫn chạy. |
| Cross-tenant | Người A biết ID của B | Không truy cập hoặc sửa dữ liệu của B. |
| Button disabled/hidden | Dùng DevTools thay DOM | Server vẫn từ chối hành động ngoài quyền. |
| Side effect | Gửi event nhiều lần/race | Quota, idempotency, kiểm tra trạng thái có hiệu lực. |
| Output downstream | Comment được dùng ở email/PDF/SQL | Áp dụng bảo vệ của sink mới. |

### 17.1. Unit test: callback cố định, text được giữ nguyên

Với môi trường test DOM như jsdom (nếu dự án có dependency phù hợp), có thể kiểm thử một component thuần:

```js
function renderMessage(container, message, onClick) {
  if (typeof message !== "string") {
    throw new TypeError("Expected text");
  }

  const label = document.createElement("span");
  label.textContent = message;

  const button = document.createElement("button");
  button.type = "button";
  button.textContent = "Xem";
  button.addEventListener("click", onClick);

  container.replaceChildren(label, button);
}

const container = document.createElement("section");
let called = 0;

renderMessage(
  container,
  '<img src="missing.png" onerror="doSomething()">',
  () => { called += 1; }
);

// Không có phần tử img được tạo từ dữ liệu.
console.assert(container.querySelector("img") === null);

// Text không bị mất hoặc bị thực thi như markup.
console.assert(
  container.querySelector("span").textContent.includes("onerror")
);

container.querySelector("button").click();
console.assert(called === 1);
```

Trong test, `doSomething()` chỉ là tên callback giả minh họa **chuỗi có dạng handler**, không được cung cấp một hàm thực để thực thi nó. Mục tiêu là quan sát không có element `img` hoặc event attribute từ dữ liệu.

Test đơn vị trên **không thay** test với HTML parser/browser thật, chính sách CSP, Trusted Types, quyền backend và cách render từ server.

### 17.2. Test event attributes tại ranh giới DOM

Trong UI test, có thể kiểm tra tất cả element thuộc component sau khi render:

```js
function assertNoInlineHandlers(root) {
  for (const element of [root, ...root.querySelectorAll("*")]) {
    for (const attr of element.attributes) {
      if (/^on[a-z]+$/i.test(attr.name)) {
        throw new Error("Unexpected inline event handler");
      }
    }
  }
}
```

Đây là **kiểm tra bổ sung**, không phải bộ phát hiện mọi XSS:

- Nó chỉ nhìn DOM **sau khi render**; mã có thể đã chạy hoặc side effect đã xảy ra trước đó.
- Một số hành vi scripting không nằm ở thuộc tính `on*`.
- Có thể có handler do JS đăng ký bằng `addEventListener` (đúng), mà test này không kiểm tra.
- Browser, namespace và case rules cần được kiểm tra trên môi trường thực.
- Nếu UI có legacy inline handlers được phép, nên có kế hoạch loại bỏ và test theo vùng chính sách, không cho phép mọi attribute tùy ý.

### 17.3. Integration test trong browser

1. Dựng các fixture với comment/user name chứa dấu nháy, tag-like text, Unicode và những chuỗi giống `on*` attributes.
2. Render qua **HTTP API, SSR template và client hydration thực tế**.
3. Xác nhận DOM không có element/attribute được sinh ra từ text ngoài ý định.
4. Thử click/focus/input/load và những event liên quan trong vùng component, theo dõi console, network và side effects.
5. Kiểm tra CSP violation reports và trạng thái chặn inline handlers trên browser thực.
6. Nếu dùng Trusted Types, test không có raw string đưa vào những sink bị bảo vệ.
7. Dùng hai tài khoản/tenant, thử thay `data-order-id` trong DevTools và gửi request trực tiếp để chứng minh backend kiểm tra quyền.
8. Đảm bảo không lưu/thả lộ secret hoặc dữ liệu cá nhân trong test logs; dùng data giả, chạy trong môi trường được cấp phép.

**Cần quan sát điều gì?** Không có callback ngoài dự kiến, không có network request trái phép, không có phần tử HTML từ untrusted text, không có dữ liệu ngoài scope và mọi hành động backend đều được xác thực/ủy quyền.

## 18. Bài thực hành và câu hỏi tự đánh giá

### Bài A — Phân biệt các API

Cho các đoạn code sau:

```js
// A
button.addEventListener("click", () => viewUser(userId));

// B
button.setAttribute("onclick", userAction);

// C
title.textContent = userName;

// D
title.innerHTML = userName;

// E
button.onclick = function () { viewUser(userId); };
```

**Hãy xác định** đoạn nào đưa một string chưa tin cậy vào **code/HTML parsing sink**. Giải thích tại sao.

**Gợi ý:** B là event-handler attribute được tạo từ input; D parse raw input thành HTML. A và E đăng ký **function object do ứng dụng viết**, không parse raw string thành handler source. C là text sink. Dù A/E an toàn về điểm này, `viewUser` vẫn phải kiểm tra ID/quyền ở API, và `userId` phải được validate.

### Bài B — Sửa danh sách sản phẩm

Ứng dụng có:

```js
productsList.innerHTML = products.map((p) => `
  <li>
    <span>${p.name}</span>
    <button onclick="addToCart('${p.id}')">Thêm</button>
  </li>
`).join("");
```

Yêu cầu:

1. Không dùng inline `onclick`.
2. Không parse `p.name` thành HTML.
3. Không cho client quyết định tên function sẽ được chạy.
4. Nút “Thêm” chỉ gọi code server/app định nghĩa.
5. Backend phải xác minh quyền/giá/stock khi thêm vào giỏ, không tin `p.id` hoặc số lượng từ frontend.

**Hướng giải:** tạo `li`, `span`, `button` bằng DOM APIs, `span.textContent = p.name`, `button.addEventListener("click", () => addToCart(p.id))`, đồng thời kiểm tra schema và business logic ở endpoint giỏ hàng.

### Bài C — Event delegation với `data-action`

Một đội muốn hỗ trợ `view`, `approve` và `delete` bằng `data-action`. Họ đề xuất:

```js
window[event.target.dataset.action](
  event.target.dataset.itemId
);
```

**Câu hỏi:** có vấn đề gì khi tìm hàm theo tên từ `window`? Nên thiết kế lại thế nào?

**Hướng giải:** `data-action` do client/DOM có thể sửa. Không tra hàm tùy ý từ global object; dùng enum/switch hoặc registry handler cố định, kiểm tra item ID/role/tenant và xác minh mọi action nhạy cảm ở backend.

### Bài D — CSP chặn inline event handler

Một trang legacy có `onclick="submitForm()"` và CSP mới chặn inline handlers. Developer đề xuất thêm `'unsafe-inline'` để sửa nhanh.

**Câu hỏi:** phương án tốt hơn là gì? Có phải chỉ thêm nonce cho `<script>` là hợp thức hóa `onclick` không?

**Hướng giải:** chuyển logic sang file JS/static callback qua `addEventListener`, giữ CSP nghiêm ngặt và test chức năng. Script nonce không tự cấp quyền cho event-handler attributes. Có thể cần kế hoạch migration với các thư viện legacy, nhưng không nên mở rộng chạy inline code từ dữ liệu ngoài.

## 19. Checklist code review

- [ ] Đã tìm tất cả chỗ tạo **inline `on*` attributes** trong HTML, server template, DOM API và framework escape hatches.
- [ ] Không nối dữ liệu client/DB/webhook/AI thành `onclick`, `onerror`, `onload` hoặc các handler source khác.
- [ ] Không dùng `setAttribute("on*", rawValue)` với nguồn ngoài; tên thuộc tính động chỉ được chọn từ allowlist an toàn.
- [ ] Chuyển handlers sang `addEventListener` hoặc callback property nhận **function object do app định nghĩa**.
- [ ] Không gọi `eval`/`Function`/string `setTimeout` để biến input thành listener.
- [ ] Khi dựng UI từ text, dùng `createElement`, `textContent`, `createTextNode` hoặc `value` thay vì raw `innerHTML`.
- [ ] Không sử dụng `innerHTML +=` với comment/profile/text chưa tin cậy.
- [ ] Nếu dùng event delegation, có kiểm tra target type, container boundary, action allowlist và ID validation.
- [ ] Không dispatch tên function qua `window[action]` hoặc truy cập method/reflective API từ client.
- [ ] `data-*` attribute là **string data**, được quote/escape đúng HTML context; không biến `dataset` thành quyền server.
- [ ] Server-rendered template không chèn raw input vào JS source bên trong attribute hoặc inline `<script>`.
- [ ] Nếu nhúng JSON state trong HTML, dùng **HTML-safe JSON serializer**; `JSON.stringify` đơn lẻ chưa đủ cho `</script>`.
- [ ] URL trong `href`/`src`/`action` có scheme/host/route policy và không được chuyển thành script scheme ngoài ý định.
- [ ] Với rich HTML, có sanitizer được duy trì, allowlist tag/attribute/URL, và kiểm soát SVG/MathML khi không cần.
- [ ] Không gọi API bypass HTML sanitization của framework cho raw user content.
- [ ] CSP được test với `script-src` và `script-src-attr` khi browser hỗ trợ; không bật `'unsafe-inline'` làm biện pháp chính.
- [ ] Trusted Types (nếu được hỗ trợ) đi cùng policy sanitizer thực, không trả nguyên raw input.
- [ ] Không có DB/session/secret hoặc object có capability nhạy cảm bị đưa trực tiếp vào view/template state ngoài quyền.
- [ ] Các action backend kiểm tra authentication, tenant/object authorization, CSRF phù hợp và trạng thái nghiệp vụ.
- [ ] Stored data được xem là chưa tin cậy **ở lần render hiện tại**; không dùng escaping cũ cho sink mới.
- [ ] Có test DOM structure, event attributes, URL, script execution, CSP, network side effects và quyền chéo tenant.
- [ ] Dữ liệu được dùng sau đó trong SQL, LDAP, shell, template hoặc prompt AI tiếp tục được bảo vệ **theo ngữ cảnh của sink đó**.

## Ghi nhớ

**Event handler injection xảy ra khi dữ liệu không tin cậy trở thành mã xử lý sự kiện trong HTML/JavaScript hoặc điều khiển một handler ngoài chính sách.** Inline `on*` attributes là JavaScript source được nhúng trong cú pháp HTML, nên một phép HTML escape chung không đủ để biến cách ghép chuỗi này thành thiết kế đáng tin.

Hướng ưu tiên là **không tạo inline event-handler code từ dữ liệu**: dùng `addEventListener` với callback cố định, dựng element bằng DOM APIs và hiển thị string qua `textContent`. Với danh sách nhiều action, dùng `data-action` làm **giá trị** được kiểm tra trong registry/switch, không làm tên hàm được gọi tùy ý. Nếu thật sự cần rich HTML, phải sanitize theo policy; thêm CSP và Trusted Types như các lớp giảm rủi ro.

Cuối cùng, **event handler an toàn về cú pháp không đồng nghĩa hành động được cấp quyền**. Backend luôn phải kiểm tra identity, tenant, object permission và trạng thái nghiệp vụ. Kiểm thử cần xác minh cả cấu trúc DOM, listener, side effects và ranh giới dữ liệu–mã thay vì chỉ nhìn UI có hiển thị đúng hay không.






