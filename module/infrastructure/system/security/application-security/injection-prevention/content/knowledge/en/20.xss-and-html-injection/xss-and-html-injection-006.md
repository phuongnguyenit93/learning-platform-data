# JavaScript context encoding: ngăn XSS khi dữ liệu được đưa vào mã JavaScript

> **Chương:** XSS và HTML injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Bài học:** JavaScript context encoding — phân biệt mã JavaScript với dữ liệu không tin cậy, hiểu tương tác giữa HTML parser và JavaScript parser, áp dụng serialization/encoding đúng ngữ cảnh, và ưu tiên thiết kế không chèn dữ liệu vào mã thực thi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **JavaScript context** là gì, tại sao HTML escaping hoặc URL encoding không tự bảo vệ được một JavaScript string literal.
2. Phân biệt **inline `<script>`**, JavaScript file, HTML event-handler attribute, `javascript:` URL, template literal, JSON data island và các DOM API.
3. Mô tả hai lớp phân tích cú pháp — **HTML parser** và **JavaScript parser** — cùng rủi ro từ chuỗi `</script>` dù nó nằm trong một JavaScript string.
4. Ưu tiên **tách dữ liệu khỏi mã**: external JavaScript + JSON API, hoặc JSON data được nhúng với HTML-safe JSON serialization, rồi dùng `JSON.parse`.
5. Áp dụng cơ chế phù hợp trong **Jinja2 `tojson`**, server Node.js/TypeScript và các template engine có chức năng JSON serialization tương đương.
6. Sử dụng **`textContent`, `value`, `createTextNode`** thay cho HTML/JS execution sinks như `innerHTML` hoặc `eval` khi chỉ cần hiển thị dữ liệu.
7. Kiểm tra chính sách URL, DOM sink, CSP/nonce, Trusted Types và những điều kiện khiến output encoding vẫn chưa đủ.
8. Tạo unit/integration tests để kiểm chứng không xuất hiện script element mới, không có event handler bị chèn và dữ liệu được đọc lại đúng giá trị gốc.

## 1. JavaScript context là gì?

Trong ứng dụng web, dữ liệu có thể xuất hiện ở nhiều vị trí:

- Văn bản giữa thẻ HTML, ví dụ `<p>Mai</p>`.
- Giá trị thuộc tính HTML, ví dụ `<input value="Mai">`.
- Chuỗi JSON trong HTTP response loại `application/json`.
- **Mã JavaScript** chạy bởi trình duyệt, ví dụ `<script>const name = "Mai";</script>`.
- Một thuộc tính HTML chứa JavaScript, ví dụ `onclick="..."`.
- Một template literal JavaScript hoặc một chuỗi đưa vào hàm có khả năng đánh giá mã.
- Một thuộc tính URL có thể được trình duyệt dùng cho điều hướng hoặc tải tài nguyên.

Mỗi vị trí có **ngữ pháp** và **bộ phân tích cú pháp** khác nhau. Nếu đưa dữ liệu không tin cậy vào một vị trí mã JavaScript mà không bảo vệ ranh giới, dữ liệu có thể bị hiểu như token, toán tử hoặc câu lệnh thực thi.

Ví dụ không an toàn:

```html
<script>
  const displayName = "USER_INPUT";
</script>
```

Nếu `USER_INPUT` là text do server thay thẳng từ request và chứa dấu nháy/chuỗi có ý nghĩa với JavaScript, nó có thể **thoát khỏi ranh giới của string literal**. Mục tiêu không phải tìm một danh sách ký tự “xấu” rồi xóa; mục tiêu là **không để input tham gia cấu trúc chương trình**.

### JavaScript context encoding không phải một hàm dùng mọi nơi

Cách bảo vệ dành cho JavaScript string trong `<script>` **không tự áp dụng** cho URL trong `href`, giá trị trong CSS, HTML text node hay event-handler attribute. Một giá trị có thể đi qua nhiều parser; ở mỗi ranh giới phải biết nó là **mã, dữ liệu, thuộc tính, đường dẫn hay URL**.

**Thiết kế nên ưu tiên:** mã JavaScript cố định trong file `.js`, dữ liệu qua API JSON; nếu phải nhúng dữ liệu vào HTML ban đầu, dùng cơ chế **HTML-safe JSON serialization** để giữ dữ liệu nguyên vẹn mà không tạo script source từ string tùy ý.

## 2. Cơ chế XSS khi ghép dữ liệu thành JavaScript source

Giả sử server sinh HTML:

```js
// KHÔNG AN TOÀN: value đến từ input không tin cậy.
const html =
  '<script>const name = "' + rawName + '";</script>';
```

Câu trả lời HTML không phân biệt chuỗi nào “đáng lẽ là data” và chuỗi nào là mã khi đã ghép thành một chuỗi. Trình duyệt xử lý HTML trước, sau đó đưa nội dung script cho JavaScript engine.

### Hai parser độc lập

```mermaid
flowchart TD
  A["Dữ liệu HTTP / DB / API chưa tin cậy"] --> B["Server dựng HTML response"]
  B --> H["HTML parser: phân tích tag, attribute, script element"]
  H --> J["JavaScript parser: token, literal, expression, statement"]
  J --> E["JavaScript chạy với quyền origin"]
  E --> F["Có thể thao tác DOM, dữ liệu hoặc gọi API"]
  B --> S["Thiết kế ưu tiên: JSON data được encode an toàn"]
  S --> T["HTML parser giữ JSON ở data island"]
  T --> P["Static JavaScript dùng JSON.parse"]
  P --> U["DOM textContent / API được phân quyền"]
```

Nếu input được đặt thẳng vào mã, attacker có thể tìm cách làm thay đổi **source JavaScript**. Nhưng kể cả khi input được đặt trong một JavaScript string literal đã quote đúng, ta vẫn cần xem **HTML parser** sẽ xử lý chuỗi chứa ký tự `<` như thế nào.

### Đừng mặc định HTML escaping giải quyết vấn đề

Giả sử backend dùng HTML escaping để xuất giá trị vào JavaScript source:

```html
<script>
  // KHÔNG NÊN: HTML escaping không phải JavaScript serialization.
  const name = "{{ htmlEscapedName }}";
</script>
```

Trong phần text của một `<script>` HTML, các character references như `&quot;` không được xử lý theo cùng cách như trong HTML attribute hoặc text node thông thường. Do đó, có thể làm sai dữ liệu mà vẫn **không kiểm soát được cú pháp JavaScript**.

Cũng không dùng `encodeURIComponent` cho JavaScript string: đó là **URL-component encoding**, không phải bộ mã hóa string literal JS.

## 3. Bẫy lớn: `</script>` kết thúc thẻ dù nằm trong JavaScript string

Đây là một điểm dễ bị bỏ sót vì người viết code chỉ nghĩ đến JavaScript parser.

Giả sử HTML được tạo như sau:

```html
<script>
  const name = "some data";
</script>
```

Một giá trị dữ liệu có chuỗi `</script>` có thể khiến **HTML parser kết thúc script element**, bởi HTML parser xác định ranh giới thẻ script **trước** khi JavaScript engine hiểu đâu là string literal.

Ví dụ minh họa ranh giới parser:

```text
Dữ liệu chứa:       </script><p>nội dung ngoài ý định</p>
Điểm phá vỡ:        HTML parser gặp end tag của script
Hậu quả:            Phần sau có thể trở thành HTML mới thay vì JS data
```

Đây là vấn đề thực tế **ngay cả khi JSON.stringify đã tạo JavaScript string literal hợp lệ**: JSON serialization thường không tự escape `<` hoặc chuỗi `</script>` theo chính sách HTML embedding.

### 3.1. Vì sao chỉ dùng `JSON.stringify` chưa đủ?

```js
const name = "</script><p>ngoài script</p>";
const json = JSON.stringify({ name });

// json vẫn có thể chứa ký tự '<' thực.
// Ghi json trực tiếp vào HTML <script> có thể làm HTML parser
// nhận diện end tag trước khi chạy JSON.parse.
```

JSON được định nghĩa để trao đổi **dữ liệu**, không mặc định bảo đảm an toàn ở mọi vị trí của một tài liệu HTML.

### 3.2. Escape `<` thành `\u003c` khi nhúng JSON vào HTML

Một hướng phổ biến là JSON-serialize dữ liệu, sau đó mã hóa các ký tự nhạy cảm với **HTML script context** bằng escape sequence mà JSON/JavaScript parser sẽ đọc thành ký tự ban đầu.

```text
Giá trị dữ liệu:     </script>
JSON-safe-for-HTML: \u003c/script\u003e
Giá trị sau parse:   </script>
```

Điều quan trọng: chuỗi `\u003c` phải xuất hiện trong **HTML response source** như ký tự backslash, `u` và bốn chữ số hex. HTML parser không thấy dấu `<` thực tại vị trí đó, nên không coi nó là phần bắt đầu end tag. Sau đó, `JSON.parse` tái dựng giá trị `<` ban đầu.

Bảo vệ này giải quyết **ngữ cảnh nhúng JSON vào HTML**, không phải cơ chế thay thế authorization hoặc ngăn mọi JS sink sau khi dữ liệu đã được đọc.

### 3.3. Script data có quy tắc riêng

Nội dung bên trong `<script>` được HTML parser xử lý theo các trạng thái đặc biệt, không giống một text node thông thường. Các chuỗi như `<!--` và `<script` cũng liên quan tới các trạng thái phân tích của script content trong HTML. Một cách tiếp cận đơn giản, mạnh và dễ kiểm thử là **không để ký tự `<` thô từ dữ liệu xuất hiện trong script raw text**.

Có thể escape thêm `>` và `&`, cũng như hai ký tự dòng Unicode `U+2028`/`U+2029` theo yêu cầu tương thích runtime. Đừng đưa vào phần HTML thô một JSON chứa tag-like text mà chỉ hy vọng JavaScript parser hiểu đó là string.

## 4. Mẫu an toàn hơn: external JavaScript và JSON API

Cách rõ ràng nhất để tránh “dữ liệu nằm trong source code” là **tách đường truyền dữ liệu khỏi file JavaScript**.

HTML cố định:

```html
<main>
  <h1 id="customer-name"></h1>
</main>
<script src="/static/app.js" defer></script>
```

JavaScript do developer viết trong `/static/app.js`:

```js
async function loadCustomer() {
  const response = await fetch("/api/current-customer", {
    credentials: "same-origin"
  });
  if (!response.ok) {
    throw new Error("Unable to load customer");
  }

  const customer = await response.json();

  // Không diễn giải dữ liệu như markup hay JS.
  const element = document.getElementById("customer-name");
  if (!element || typeof customer.displayName !== "string") {
    throw new Error("Invalid customer response");
  }
  element.textContent = customer.displayName;
}

loadCustomer().catch(() => {
  // Ghi log có kiểm soát; không đưa raw lỗi lên trang.
});
```

Server trả dữ liệu với content type `application/json` và schema đã validate, **không trả chuỗi lệnh JavaScript**. Client cập nhật trang bằng `textContent`.

Ưu điểm:

- Không cần chèn dữ liệu vào mã JavaScript inline.
- Dữ liệu đi qua JSON parser chuyên dụng, không phải `eval`.
- `textContent` tạo text trong DOM, không parse HTML.
- CSP dễ cấu hình hơn vì mã được tải từ file cố định.
- Authorization nằm ở endpoint API, không phụ thuộc vào việc một phần tử HTML có được render hay không.

**Không nên hiểu `fetch` + `JSON.parse` là tự bảo vệ mọi thứ.** Nếu sau đó code gọi `element.innerHTML = customer.displayName`, dữ liệu có thể bị diễn giải thành markup. Cần chọn **sink đúng ngữ cảnh**, không chỉ chọn nguồn data đúng.

## 5. Nhúng JSON ban đầu vào HTML khi không muốn gọi thêm API

Có những trang cần truyền state từ server sang JavaScript ngay khi render, ví dụ locale, thông tin người dùng được phép công khai hoặc cấu hình giao diện.

Một cách giảm rủi ro là dùng **JSON data island**:

```html
<script id="initial-data" type="application/json">
{"displayName":"Mai","theme":"light"}
</script>
<script src="/static/app.js" defer></script>
```

Ở đây `type="application/json"` khiến nội dung script element **không được chạy như JavaScript**, và client có thể đọc nội dung bằng `textContent` rồi gọi `JSON.parse`. Tuy nhiên, **HTML parser vẫn nhận diện `</script>`** trong nội dung script element, kể cả khi type không phải JavaScript. Vì vậy server vẫn phải dùng **HTML-safe JSON serialization** trước khi nhúng.

### 5.1. TypeScript: tạo HTML-safe JSON text

Hàm dưới đây dành cho việc đặt một **giá trị JSON đã được xác định rõ** vào nội dung của `<script type="application/json">` hoặc một JSON/JS literal trong `<script>`.

```ts
function jsonForHtmlScript(value: unknown): string {
  const json = JSON.stringify(value);
  if (typeof json !== "string") {
    throw new TypeError("Expected JSON-serializable data");
  }

  // Các escape này tạo ký tự backslash-u trong HTML source;
  // JSON.parse sẽ trả lại ký tự dữ liệu ban đầu.
  return json.replace(/[<>&\u2028\u2029]/g, (char) => {
    switch (char) {
      case "<": return "\\u003c";
      case ">": return "\\u003e";
      case "&": return "\\u0026";
      case "\u2028": return "\\u2028";
      case "\u2029": return "\\u2029";
      default: throw new Error("Unexpected character");
    }
  });
}

const data = {
  displayName: "</script><b>Mai</b>",
  theme: "light"
};

const encoded = jsonForHtmlScript(data);
// encoded chứa '\\u003c' (backslash-u) thay vì '<' thô.
// JSON.parse(encoded) giữ lại giá trị displayName gốc.
```

Trong code thật:

- Trước khi serialize, **validate data và cấu trúc** để không đưa secret hoặc object ngoài quyền vào HTML.
- `JSON.stringify` có thể gọi phương thức `toJSON` của object và có thể thất bại với một số kiểu như `BigInt` hoặc cấu trúc vòng. Chỉ nhận **plain data DTO** đã được chuẩn hóa, không serialize các object có capability.
- Output phải nằm trong script element **đúng HTML context**. Không dùng hàm này như một “escape all” cho HTML attribute, CSS, URL, JS template literal hay shell.
- Không thay từ `</script>` riêng lẻ bằng regex làm biện pháp duy nhất; escape ký tự `<` tránh cả những tình huống liên quan HTML parser script states.

### 5.2. Ví dụ server gửi data island

```ts
const state = {
  displayName: authorizedProfile.displayName,
  locale: "vi",
};

const serialized = jsonForHtmlScript(state);
const html = `
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"></head>
<body>
  <h1 id="customer-name"></h1>
  <script id="initial-data" type="application/json">${serialized}</script>
  <script src="/static/app.js" defer></script>
</body>
</html>
`;
```

Trong đoạn TypeScript trên, dấu backtick mở/đóng template string thuộc **code do developer viết**; `serialized` được tạo qua JSON serializer dành cho script context. Không được thay bằng chuỗi `rawName` hay JSON chưa HTML-encode.

JavaScript cố định ở `/static/app.js`:

```js
const source = document.getElementById("initial-data");
if (!source) throw new Error("Missing state element");

const state = JSON.parse(source.textContent || "null");
if (!state || typeof state.displayName !== "string") {
  throw new Error("Unexpected initial state");
}

document.getElementById("customer-name").textContent =
  state.displayName;
```

**Quan trọng:** dữ liệu không được “thực thi” chỉ vì nằm trong `type="application/json"`, nhưng JSON phải được nhúng an toàn để không làm vỡ HTML parser. Dữ liệu đã parse vẫn phải được sử dụng qua DOM API an toàn và tuân thủ quyền.

## 6. Khi buộc phải dùng JavaScript inline: serialize giá trị, không nối source

Một số trang server-rendered vẫn tạo một script inline để khởi tạo state:

```html
<script>
  const initialState = SAFE_JSON_EXPRESSION;
  startApp(initialState);
</script>
```

Cách đúng về ý tưởng:

- `SAFE_JSON_EXPRESSION` là **JSON literal** sinh từ bộ serializer đáng tin và an toàn khi đặt trong HTML script.
- Toàn bộ phần `const ...; startApp(...)` là mã cố định do ứng dụng sở hữu.
- Không ghép raw value thành `"..."` bằng string concatenation.
- Không đánh dấu JSON text là HTML-safe rồi bỏ bước escape `<`.
- Nếu CSP không cho phép inline script, dùng external JS + JSON data hoặc nonce/hash được quản lý đúng.

Ví dụ Node.js:

```ts
const safeLiteral = jsonForHtmlScript({
  name: verifiedName,
  canViewReport: authorizedCanViewReport,
});

// Code của ứng dụng cố định, chỉ literal JSON là dữ liệu.
const scriptBody = `
  const state = ${safeLiteral};
  initializePage(state);
`;
```

Hàm `jsonForHtmlScript` không xác minh quyền truy cập report. `authorizedCanViewReport` phải được backend tính từ quyền thực, và endpoint report phải kiểm tra quyền độc lập khi được gọi.

### JavaScript value type cũng cần đúng

Nếu template mong một boolean hoặc number, đừng ghép raw text:

```js
// KHÔNG AN TOÀN: rawInput có thể không còn là số.
const source = "const pageSize = " + rawInput + ";";
```

Hãy parse/validate số nguyên ở backend và **serialize kiểu dữ liệu đã được chứng minh**:

```ts
function parsePageSize(raw: unknown): number {
  if (typeof raw !== "number" ||
      !Number.isInteger(raw) ||
      raw < 1 || raw > 100) {
    throw new Error("Invalid page size");
  }
  return raw;
}

const literal = jsonForHtmlScript({
  pageSize: parsePageSize(request.pageSize)
});
```

JSON serialization xử lý string, number, boolean, null, array và object theo grammar JSON. Tránh giả định input string `"false"`, `"0"` hoặc `"null"` có thể được đưa vào JS source mà không qua schema.

## 7. Python Jinja2: `tojson` thay cho nội suy vào dấu nháy

Trong Jinja2, bộ lọc `tojson` được thiết kế để serialize dữ liệu thành JSON phù hợp với những ngữ cảnh HTML liên quan.

### Mẫu nguy hiểm

```html
<!-- KHÔNG NÊN: chuỗi ngoài được đặt vào JS literal thủ công. -->
<script>
  const userName = "{{ user_name }}";
</script>
```

HTML autoescape thông thường không tự bảo đảm ngữ cảnh này là một JavaScript string literal hợp lệ và an toàn.

### Mẫu ưu tiên trong script body

```html
<script>
  const initialState = {{ initial_state | tojson }};
</script>
```

Code Python:

```python
template = env.get_template("page.html")
html = template.render(
    initial_state={
        "user_name": authorized_user.display_name,
        "can_export": authorized_can_export,
    }
)
```

**Lý do:** `tojson` xuất JSON data với các ký tự nhạy cảm cho việc nhúng vào HTML được xử lý bởi cơ chế của Jinja2. Giá trị `user_name` không cần được bao thêm trong cặp dấu nháy do developer tự đặt.

### Data island với Jinja2

```html
<script id="initial-data" type="application/json">
  {{ initial_state | tojson }}
</script>
<script src="/static/app.js" defer></script>
```

Script cố định từ external JS có thể đọc `textContent` rồi `JSON.parse` như ví dụ trên.

**Cảnh báo về attribute:** `tojson` có hành vi an toàn cho HTML document/script và một số vị trí template theo hợp đồng, nhưng nếu đặt vào **thuộc tính HTML dùng dấu nháy kép**, dấu nháy kép JSON không được xử lý như mong muốn cho HTML attribute. Không làm:

```html
<!-- KHÔNG NÊN: JSON chứa dấu nháy kép bên trong attribute. -->
<div data-json="{{ initial_state | tojson }}"></div>
```

Nếu phải dùng attribute, cần thiết kế ngữ cảnh riêng (ví dụ Jinja2 khuyến nghị attribute dùng dấu nháy đơn thích hợp hoặc bổ sung `forceescape` cho trường hợp quote kép), nhưng đơn giản hơn là dùng JSON data island hoặc API JSON. Quy tắc chuẩn phụ thuộc template engine và môi trường render.

## 8. JavaScript string, template literal và các context khác nhau

Một sai lầm phổ biến là tạo một hàm “escape JavaScript” rồi dùng nó ở **mọi vị trí**. JavaScript có nhiều cú pháp mà string escaping cho dấu nháy kép không áp dụng được.

### 8.1. String literal đơn/kép

```js
const a = "fixed text";
const b = 'fixed text';
```

Nếu code cố tình đưa dữ liệu thẳng vào phần nằm giữa dấu nháy, cần một bộ encoder đúng **loại quote, dấu backslash, line terminators và HTML embedding**. Cách dễ kiểm chứng hơn là **JSON.stringify một giá trị string đã validate**, sau đó encode HTML-script-sensitive characters nếu source nằm trong HTML.

### 8.2. Template literal: backtick và nội suy biểu thức

```js
// KHÔNG AN TOÀN nếu rawMessage bị nối vào source template literal.
const templateSource = "const message = `" + rawMessage + "`;";
```

Trong JavaScript, template literal dùng backtick và có cú pháp nội suy `${expression}`. Nếu dữ liệu được ghép vào source, một chuỗi trông giống interpolation có thể đổi cách mã được đánh giá.

**Không thử “escape vài dấu backtick” như một giải pháp toàn diện** khi không cần ghép source. Đưa dữ liệu qua JSON hoặc dùng biến JavaScript đã được cấp qua data transport an toàn, rồi tạo template literal tĩnh:

```js
const name = state.displayName;  // state đến từ JSON.parse
const message = `Xin chào ${name}`; // biểu thức do developer viết
```

Lúc này `name` là value của biến, không phải một phần của **template literal source** được tạo từ input.

### 8.3. Regex literal, identifier, function body

Một encoder dành cho string literal không thể dùng nguyên cho:

- Tên biến/function/identifier.
- Regular expression source `/.../` với dấu phân cách và escape khác.
- Nội dung function body hoặc code module.
- CSS selector/stylesheet expression.
- Một URL hoặc một thuộc tính HTML chứa JavaScript.

Nếu đầu vào quyết định cú pháp của một trong các thứ đó, hãy thay bằng **allowlist, parser/AST chuyên biệt hoặc API xử lý dữ liệu**, không nối text thành mã.

### 8.4. JSON không nên bị biến thành JavaScript source tùy ý

`JSON.stringify` xuất JSON data. Đừng lấy text đó rồi đưa vào `eval`, `new Function` hoặc một template/script compiler động để xử lý, đặc biệt nếu bước sau thêm mã/hàm do input điều khiển.

**Ranh giới an toàn:** lấy data bằng `JSON.parse`, sau đó dùng các function cố định. Khi chuyển dữ liệu sang SQL, LDAP, shell hoặc prompt AI, phải áp dụng chính sách của **sink mới**, không coi “đã được encode cho JS” là trusted toàn cục.


## 9. Event-handler attribute: hai lớp ngôn ngữ trong một thuộc tính HTML

Những thuộc tính như `onclick`, `onload`, `onerror` hoặc các tên `on*` khác có thể chứa mã JavaScript được trình duyệt chạy khi sự kiện tương ứng xảy ra. Đây là một **ngữ cảnh thực thi**, không phải vị trí thích hợp để đặt input.

### 9.1. Mẫu không nên dùng

```html
<!-- KHÔNG AN TOÀN nếu label hoặc action chứa raw input. -->
<button onclick="showMessage('USER_INPUT')">Xem</button>
```

Đầu tiên **HTML parser** phân tích giá trị thuộc tính; sau đó **JavaScript parser** phân tích nội dung handler như source code. Ở đây cần xét cả **HTML attribute escaping** lẫn **JavaScript string escaping** theo đúng thứ tự và cấu trúc ngữ cảnh.

Ngay cả khi một giá trị được HTML-escape, ký tự `&quot;` có thể được HTML parser chuyển thành dấu nháy thực trong thuộc tính trước khi JavaScript engine phân tích handler. Vì vậy **chỉ HTML-escape** không phải hàng rào bảo vệ đầy đủ cho code bên trong event handler attribute.

Không đặt dynamic action trong `javascript:` URL hoặc các ngữ cảnh scriptable khác. Nếu việc tạo handler source thực sự không cần thiết thì không nên duy trì một chuỗi encode lồng nhiều ngôn ngữ rất dễ sai.

### 9.2. Thiết kế ưu tiên: `addEventListener`

HTML tĩnh:

```html
<button id="show-message" type="button">Xem lời chào</button>
<p id="message-result"></p>
<script src="/static/messages.js" defer></script>
```

JavaScript tĩnh:

```js
// message lấy từ JSON API hoặc data island đã parse an toàn.
const message = state.welcomeMessage;

document.getElementById("show-message")
  .addEventListener("click", () => {
    document.getElementById("message-result")
      .textContent = message;
  });
```

`message` luôn là data được hiển thị bằng `textContent`; phần code của event handler thuộc về file JS do ứng dụng phát hành. Không cần nhúng dữ liệu vào biểu thức `onclick="..."`.

### 9.3. Nếu cần đánh dấu dữ liệu trên element

Có thể truyền một ID hoặc chuỗi dữ liệu qua `data-*` attribute khi được render bằng **HTML attribute escaping và quote đúng**:

```html
<button data-asset-id="{{ asset_id }}">Mở tài sản</button>
```

JavaScript dùng `button.dataset.assetId` như **string**, validate UUID và gọi API có authorization. Không lấy `dataset.command` rồi đưa vào `eval`, `Function` hay gán cho `onclick` dưới dạng source.

**Chú ý:** `dataset` tự nó là cách truy cập dữ liệu, không phải bằng chứng rằng một URL, ID hoặc operation được phép. Đầu vào vẫn cần schema và quyền ở server.

## 10. DOM sinks: dữ liệu đã an toàn trong JSON vẫn có thể gây DOM XSS

Việc truyền JSON đúng cách từ server chỉ xử lý **một ranh giới**. Khi JavaScript sử dụng kết quả để cập nhật DOM, lựa chọn API có thể khiến dữ liệu bị diễn giải lại.

### 10.1. Text sinks ưu tiên

```js
const name = state.displayName;

// Đúng cho dữ liệu văn bản: không parse HTML.
document.getElementById("name").textContent = name;

// Đúng cho input form.
document.getElementById("name-input").value = name;

// Tạo node text tường minh.
const label = document.createTextNode(name);
document.getElementById("label-container").append(label);
```

Ba cách trên không lấy chuỗi `name` làm HTML markup hoặc mã JavaScript. Chúng phù hợp khi nghiệp vụ chỉ cần hiển thị **text**.

### 10.2. HTML parsing sinks cần tránh với raw input

```js
// KHÔNG AN TOÀN nếu name có nguồn không tin cậy.
element.innerHTML = name;
element.outerHTML = name;
element.insertAdjacentHTML("beforeend", name);
document.write(name);
```

Các API này có thể khiến chuỗi được **parse như HTML** thay vì text. Một số thẻ/thuộc tính hoặc hành vi DOM có thể có tác động bảo mật. Không suy luận rằng mọi trình duyệt thực thi script chèn bằng `innerHTML` theo cùng cách; XSS còn có nhiều đường qua event handlers, URL, SVG và các tính năng trình duyệt khác.

Nếu sản phẩm thực sự hỗ trợ **rich text HTML**, dùng HTML sanitizer được duy trì, cấu hình allowlist tag/attribute/URL phù hợp, kiểm thử output trong browser và cân nhắc **Trusted Types**. Đừng gán raw HTML dựa vào việc nó từng được JSON.parse hoặc HTML-escape ở một bước trước.

### 10.3. API thuộc tính có ngữ nghĩa khác nhau

```js
element.setAttribute("title", name); // Thuộc tính text (đúng loại dùng)
link.setAttribute("href", userUrl);   // URL: cần URL policy
element.setAttribute("onclick", src); // KHÔNG: có thể là event-handler code
```

`setAttribute` không phải lúc nào cũng là “safe sink”. Tên attribute và ý nghĩa của nó quyết định rủi ro. Với `href`, `src`, `action` hoặc URL khác, cần kiểm tra scheme, host và chính sách mục đích; với `on*`, không truyền source code từ input.

**Phân biệt quan trọng:** String có thể không nguy hiểm khi đặt vào `textContent` nhưng nguy hiểm khi đặt vào `innerHTML` hoặc `onclick`. Do đó không có một nhãn “đã sanitize rồi” đủ cho mọi sink.

### 10.4. JavaScript evaluation sinks khác DOM

```js
// KHÔNG AN TOÀN: dữ liệu bị chuyển lại thành JavaScript source.
eval(userText);
new Function(userText);
setTimeout(userText, 1000); // Tránh dạng string argument.
```

Nếu chỉ cần lên lịch thực thi một hành động do server định nghĩa, dùng callback function:

```js
setTimeout(() => {
  renderMessage(state.displayName);
}, 1000);
```

Đừng coi JS string encoding là cách để tạo một “safe eval”. Nếu source code thật sự do user viết, đó là một chức năng **dynamic code execution**, cần mô hình quyền/sandbox riêng.

## 11. Bảng chọn biện pháp theo ngữ cảnh đầu ra

| Ngữ cảnh dữ liệu được đặt vào | Ví dụ | Biện pháp nên dùng |
|---|---|---|
| HTML text | `<p>{{ name }}</p>` | HTML text encoding/autoescape hoặc DOM `textContent`. |
| HTML attribute có quote | `value="{{ name }}"` | HTML attribute encoding, quote đúng, tên attribute cố định. |
| JavaScript literal trong `<script>` | `const state = ...;` | HTML-safe JSON serialization; ưu tiên external JS + JSON data. |
| `<script type="application/json">` | JSON data island | HTML-safe JSON, đặc biệt escape `<` để tránh đóng `</script>`. |
| HTTP JSON response | `Content-Type: application/json` | JSON serializer + MIME/headers phù hợp; không cần HTML-safe embedding nếu không đặt vào HTML. |
| JavaScript template literal source | ``...${...}...`` | Không ghép raw input thành source; dùng biến nhận data sau parse. |
| JavaScript event-handler attribute | `onclick="..."` | Tránh dynamic inline handler; `addEventListener` với code tĩnh. |
| DOM text | `node.textContent = value` | Gán trực tiếp text đã validate. |
| DOM HTML | `node.innerHTML = value` | Tránh với raw input; sanitize rich HTML bằng thư viện phù hợp nếu bắt buộc. |
| URL attribute | `href="{{ url }}"` | URL policy + encoding thành phần + HTML attribute escaping. |
| JS interpreter/compiler | `eval(value)` | Không dùng với dữ liệu; registry/DSL hoặc sandbox nếu là tính năng. |
| CSS context | `style="..."` | Tránh ghép cú pháp CSS; style API với giá trị giới hạn, policy CSS riêng. |

**Không có “encode mọi thứ” chung.** Hãy xác định **sink cuối cùng** mà dữ liệu đang được đưa vào, kể cả khi nó đã qua template engine, JSON serializer, database hay HTML parser ở bước trước.

### 11.1. Tại sao escaping của SQL/LDAP không dùng cho JavaScript?

Một giá trị đã được chuẩn bị cho SQL parameter hoặc LDAP filter có thể vẫn chứa `<`, `'`, `"` hoặc các chuỗi mang ý nghĩa trong HTML/JS. Mỗi hệ thống có ngôn ngữ riêng:

- SQL: bind parameter.
- LDAP: assertion-value escape theo RFC 4515.
- XPath: bind variable.
- Shell: executable và argv tách biệt.
- HTML text/attribute: output encoding đúng HTML context.
- JavaScript in HTML: không nhúng source từ input; khi cần JSON inline, **HTML-safe JSON**.

Tất cả đều cùng nguyên tắc **dữ liệu không được nâng thành cú pháp thực thi**, nhưng cơ chế kỹ thuật theo từng sink là khác nhau.

## 12. Framework và thư viện: ưu tiên helper có hợp đồng rõ

### 12.1. Jinja2

Với HTML script body và JSON data island, `tojson` thường là lựa chọn phù hợp hơn tự dựng dấu nháy. Không dùng `|safe` trên input đã lưu chỉ vì muốn giữ nguyên markup.

```html
<script id="page-state" type="application/json">
  {{ page_state | tojson }}
</script>
```

Cần thử trên phiên bản Jinja2 đang triển khai và kiểm tra template thực sự không đặt data vào một context khác như attribute quote kép.

### 12.2. Django: `json_script`

Django có helper `json_script` dành cho nhúng JSON vào HTML script element phi thực thi. Ví dụ trong template Django:

```html
{{ page_state|json_script:"page-state" }}
<script src="/static/app.js" defer></script>
```

Ở phía JS cố định:

```js
const el = document.getElementById("page-state");
const state = JSON.parse(el.textContent);
```

Helper được thiết kế để bảo vệ nội dung JSON ở HTML embedding context, bao gồm những ký tự có thể làm vỡ script element. Người dùng không cần tự ghép JSON vào một `<script>` bằng raw string. Vẫn phải giới hạn nội dung `page_state` đúng quyền và không đưa secret vào DOM.

### 12.3. PHP: JSON flags cho script context

Với PHP, một hướng thường được dùng khi bắt buộc in JSON inline là `json_encode` với những cờ dành cho ký tự nhạy cảm trong HTML/script:

```php
<?php
$state = [
    "displayName" => $authorizedDisplayName,
    "canExport" => $authorizedCanExport,
];

$json = json_encode(
    $state,
    JSON_HEX_TAG
      | JSON_HEX_AMP
      | JSON_HEX_APOS
      | JSON_HEX_QUOT
      | JSON_THROW_ON_ERROR
);
?>
<script>
  const state = <?= $json ?>;
</script>
```

Cờ `JSON_HEX_TAG` mã hóa các ký tự `<`/`>` giúp tránh việc dữ liệu tạo end tag HTML; các cờ khác tăng độ an toàn khi xử lý ký tự nhạy cảm. Phải bảo đảm `$state` là dữ liệu đã validate và cho phép công khai; template HTML xung quanh vẫn là mã cố định.

Đoạn PHP minh họa một **literal JSON inline**, không áp dụng y nguyên cho HTML attribute hay URL.

### 12.4. Hệ thống frontend framework

React, Vue, Angular, Svelte và các framework khác có mô hình escape/interpolation riêng. Thường nên dùng **data binding/text interpolation** do framework hỗ trợ, thay vì tự ghép raw HTML/JS.

Nhưng các API hoặc chỉ thị cho phép raw HTML (ví dụ một số cơ chế “dangerously set inner HTML” hoặc tương đương), template compiler động và URL binding vẫn cần chính sách rõ. Không suy luận “dùng framework hiện đại là không thể XSS”.

Nếu server-rendered/hydrated app nhúng state vào HTML, hãy đánh giá **cơ chế serialization ban đầu** của framework, nhất là vị trí `<script>`/data island và các ký tự `<`, `</script>`. Không tự thay thế helper của framework bằng `JSON.stringify` đưa thẳng vào HTML khi chưa kiểm chứng HTML-safe embedding.

## 13. CSP, Trusted Types và các lớp phòng vệ bổ sung

### 13.1. Content Security Policy (CSP)

CSP có thể hạn chế nguồn script và khả năng chạy inline JavaScript. Ví dụ về một định hướng chính sách:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
```

Đây là **ví dụ chính sách tối giản**, không phải cấu hình phù hợp mọi ứng dụng. Một số hệ thống cần nonce/hash, nguồn CDN được phê duyệt, worker scripts hoặc chính sách khác. Không bật `'unsafe-inline'` như cách sửa nhanh cho một template đang tạo inline handlers từ input.

CSP hữu ích để **giảm tác động nếu một đường injection bị bỏ sót**, nhưng không biến việc nối raw input vào `<script>` thành an toàn. Tốt nhất không cần inline code khi có thể; sử dụng file JS được phát hành và JSON data island đã encode.

Với ứng dụng có inline script thực sự cần thiết:

- Sử dụng **nonce ngẫu nhiên mạnh, duy nhất cho mỗi response** hoặc hash cho đoạn script tĩnh, đúng với chính sách CSP.
- Không để attacker kiểm soát nonce hoặc nội dung script đã được cấp nonce.
- Không cho event-handler inline tùy ý trở lại chỉ vì có nonce cho một script khác.
- Kiểm thử CSP trên browser thật; cân nhắc chế độ `Content-Security-Policy-Report-Only` khi triển khai ban đầu.

**Nonce/CSP không thay JSON encoding**: script đã được browser cho phép thực thi vẫn có thể đọc một giá trị bị chèn sai ngữ cảnh.

### 13.2. Trusted Types

**Trusted Types** (ở những trình duyệt hỗ trợ và khi được bật bằng CSP phù hợp) có thể yêu cầu các **DOM injection sinks** nhận giá trị đã qua chính sách tạo trusted values, ví dụ hạn chế việc gán string tùy ý cho `innerHTML`.

Một định hướng CSP cho browser hỗ trợ:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-policy
```

Điều này **không tự làm sạch dữ liệu**. Chính sách tạo TrustedHTML hoặc trusted script phải được viết/cấu hình an toàn và giới hạn nơi sử dụng. Không tạo một policy chỉ trả lại mọi raw input rồi coi là đã đạt bảo mật.

Trusted Types có thể hỗ trợ kiểm soát DOM sinks bên cạnh code review, nhưng không phải hàng rào phổ quát cho mọi browser, mọi URL, mọi SQL query hay mọi lỗ hổng authorization.

### 13.3. Các cookie flag không chữa XSS

`HttpOnly` có thể giảm khả năng JavaScript đọc giá trị session cookie trực tiếp; `Secure` và `SameSite` giúp bảo vệ các vấn đề vận chuyển và cross-site requests tương ứng. Nhưng một script chạy trong origin vẫn có thể thực hiện **những hành động mà browser/session được phép**. Do đó cookie flags không thay output encoding, CSP và kiểm tra quyền của API.

## 14. Quyền dữ liệu và secret khi nhúng state vào HTML

Ngay cả khi HTML-safe JSON serializer được triển khai chính xác, **bất kỳ dữ liệu nào trong HTML response hoặc DOM đều có thể được người nhận trang xem** (và thường được JavaScript cùng origin đọc).

Không nhúng:

- API token nội bộ, database password, khóa ký, access token cấp quyền cao.
- Thông tin của tenant khác, private field của entity hoặc cấu hình admin chưa được phép xem.
- Toàn bộ `req.user`, session, application config hay environment chỉ để tiện lấy một trường.

Thay vào đó, tạo một **view model tối thiểu**:

```ts
type PageState = {
  displayName: string;
  locale: "vi" | "en";
  canExport: boolean;
};

function createPageState(
  authorizedUser: { displayName: string },
  role: { canExport: boolean },
  locale: "vi" | "en"
): PageState {
  return {
    displayName: authorizedUser.displayName,
    locale,
    canExport: role.canExport,
  };
}
```

`canExport` giúp UI quyết định hiển thị nút, **không tự cấp quyền export**; endpoint export vẫn phải xác minh identity/tenant/permission khi được gọi.

Nếu ban đầu server gửi cả entity gồm `privateNotes` rồi chỉ không hiển thị field đó trên UI, dữ liệu đã bị lộ dù không có XSS. **Data minimization** là biện pháp bổ sung độc lập.

### Các nguồn dữ liệu đều phải được coi là chưa tin cậy tại sink

Input cần encode không chỉ là `req.query.name` mà còn có thể đến từ database, webhook, response của dịch vụ bên ngoài, CSV import, email hoặc message queue. Nếu tên khách hàng được lưu hôm qua chứa `</script>` và hôm nay xuất vào inline state, đó là tình huống **stored XSS/second-order injection**.

**Không lưu sẵn một dạng JavaScript-escaped string làm dữ liệu gốc** rồi hy vọng dùng đúng ở mọi nơi. Nên lưu dữ liệu theo schema/canonical policy và encode **tại lúc xuất** cho từng context. Tránh double encoding hoặc decode lại sau khi đã mã hóa cho sink.


## 15. Ma trận kiểm thử JavaScript context encoding

Một bộ test tốt cần kiểm chứng **cả tính toàn vẹn dữ liệu lẫn cấu trúc DOM/JavaScript**. Việc HTTP trả 200 và màn hình vẫn hiển thị là chưa đủ: dữ liệu có thể đã làm HTML parser tạo node ngoài dự kiến, hoặc một script chạy trước khi lỗi xảy ra.

| Nhóm kiểm thử | Giá trị/điều kiện | Kết quả mong đợi |
|---|---|---|
| Chuỗi bình thường | `Mai` | Render đúng một giá trị text. |
| Dấu nháy kép | `"quoted"` | Không đóng/mở sai JS literal hoặc HTML attribute. |
| Dấu nháy đơn | `O'Neil` | Không trở thành JS source. |
| Dấu backslash | Chuỗi chứa `\` | Sau JSON.parse được giữ nguyên, không làm sai escape. |
| Dấu xuống dòng | Newline, CR, tab | Giá trị round-trip đúng; source JS hợp lệ. |
| Dấu kết thúc script | `</script>` | HTML parser **không** đóng script data ngoài ý định. |
| Tag-like input | `<script>`, `<!--` | Không sinh tag HTML, không ảnh hưởng script parsing. |
| Markup | `<b>Mai</b>` | Với text sink, hiển thị như text; không thành phần tử `b` mới. |
| JS-looking string | `'; ...` hoặc chuỗi giống expression | Không trở thành câu lệnh/callback được thực thi. |
| Template-literal looking | `${value}` và dấu backtick | Không trở thành interpolation trong source. |
| HTML entities | `&lt;`, `&quot;` | Không bị decode/encode sai khiến đổi giá trị hoặc ngữ cảnh. |
| Unicode | `Đặng`, emoji, ký tự ngoài BMP | Dữ liệu bảo toàn qua UTF-8/JSON/DOM. |
| Unicode line separator | `U+2028`, `U+2029` | Serialization tương thích và round-trip đúng. |
| JSON array/object | Dữ liệu lồng nhau hợp lệ | Parse đúng; giới hạn depth/size theo schema. |
| Kiểu sai | Array/object khi chỉ chờ string | Schema từ chối; không stringify tùy tiện thành JS code. |
| HTML attribute | Tên chứa quote/khoảng trắng | Không tạo attribute ngoài ý định. |
| URL attribute | URL có scheme/host ngoài policy | Bị từ chối hoặc không được gán vào `href`. |
| Event handler | Data đặt nhầm vào `onclick` | Kiến trúc không dùng inline handler; test phát hiện. |
| Unsafe DOM sink | `innerHTML`/`document.write` với raw input | Không xuất hiện trong code path hoặc có sanitizer được review. |
| Stored data | Tên khách hàng lấy từ DB chứa `</script>` | Được encode ở **lần render hiện tại**, không dựa vào lúc lưu. |
| Cross-tenant | Người A biết ID của B | State/JSON API không chứa dữ liệu B. |
| Trường nhạy cảm | User model có token, private note | Không có trong HTML state hoặc JSON response. |
| CSP | Inline script ngoài chính sách | Bị browser chặn; không bật `unsafe-inline` để né lỗi. |
| Trusted Types | Gán raw string vào sink bị kiểm soát | Bị chặn/đi qua policy được review ở trình duyệt hỗ trợ. |
| Downstream | Value sau JSON.parse đưa vào SQL/HTML | Bảo vệ tiếp theo sink, không dùng raw source. |

### 15.1. Unit test cho HTML-safe JSON serializer

Với hàm `jsonForHtmlScript` ở mục 5, có thể kiểm tra những tính chất sau:

```ts
import { strict as assert } from "node:assert";

const cases = [
  "Mai",
  "O'Neil",
  '"quoted"',
  "</script><p>outside</p>",
  "<!-- marker -->",
  "A & B < C",
  "Đặng 😀",
  "first\nsecond",
  "\u2028\u2029",
];

for (const value of cases) {
  const serialized = jsonForHtmlScript({ value });

  // Không còn ký tự mở tag từ dữ liệu trong script raw text.
  assert.equal(serialized.includes("<"), false);

  // Nội dung JSON round-trip giữ nguyên.
  const restored = JSON.parse(serialized);
  assert.equal(restored.value, value);
}

const special = jsonForHtmlScript({
  value: "</script>"
});

assert.equal(special.includes("</script>"), false);
assert.equal(JSON.parse(special).value, "</script>");
assert.match(special, /\\u003c/i);
```

Những test trên **chỉ xác minh serializer**. Chúng chưa chứng minh trang HTML cuối cùng không có string raw được ghép ở một template khác hoặc DOM không gán data vào một sink nguy hiểm.

### 15.2. Integration test với HTML parser/browser

Trong môi trường test có dữ liệu giả:

1. Render toàn bộ response HTML qua endpoint, không chỉ gọi hàm serializer cô lập.
2. Đặt tên hiển thị chứa `</script>` và những chuỗi tag-like khác.
3. Kiểm tra DOM có **đúng số script element dự kiến**, không xuất hiện node markup từ input.
4. Đọc `textContent` của JSON data island, gọi `JSON.parse` và so sánh chính xác với input ban đầu.
5. Kiểm tra kết quả hiển thị bằng `textContent`: có text literal, không có HTML element/event handler ngoài ý định.
6. Theo dõi browser console/CSP violation reports, request network và những side effects quan trọng trong lúc render.
7. Test với các template/layout khác nhau (desktop/mobile/email preview) để chắc không có một đường render riêng sử dụng raw input.
8. Chạy với CSP/Trusted Types và browser engines hỗ trợ trong môi trường sản phẩm, không chỉ snapshot string.
9. Test quyền/tenant và data minimization: chỉ những trường được phép mới có trong HTML source/DOM.
10. Không chạy test tấn công trên production; sử dụng môi trường riêng và test account.

### 15.3. Lỗi test hay gặp

- **Chỉ so sánh HTML string:** không chứng minh cách HTML parser thật xử lý `</script>`.
- **Chỉ dùng `JSON.parse`:** chuỗi JSON có thể parse đúng nhưng không an toàn khi nhúng vào HTML.
- **Chỉ nhìn màn hình:** browser có thể đã chạy handler hoặc gửi request không mong muốn mà không làm UI khác biệt rõ.
- **Chỉ test giá trị từ request mới:** stored XSS xuất hiện từ dữ liệu nhập nhiều ngày trước.
- **Chỉ chạy một browser:** behavior và hỗ trợ CSP/Trusted Types có thể khác giữa browser/version.

Mục tiêu kiểm thử là một **bất biến cấu trúc**: thay giá trị user input không được tạo thêm JavaScript source, HTML element, event handler, URL ngoài policy hoặc quyền truy cập mới.

## 16. Tình huống thực hành: trang quản trị đơn hàng

Một backend tạo HTML như sau:

```js
function renderOrderPage(order) {
  return `
    <h1>Đơn hàng</h1>
    <p id="customer"></p>
    <script>
      const name = "${order.customerName}";
      document.getElementById("customer").innerHTML = name;
    </script>
  `;
}
```

`order.customerName` lấy từ database. Hãy trả lời:

1. Vì sao một giá trị đã nằm trong DB vẫn là dữ liệu không tin cậy đối với JavaScript/HTML sink?
2. Những **parser** nào có thể xử lý nội dung của `order.customerName` trong ví dụ?
3. Việc đổi `innerHTML` thành `textContent` đã xử lý được toàn bộ rủi ro từ phép nối tên khách vào JavaScript source chưa?
4. Tại sao `JSON.stringify(order.customerName)` đơn lẻ chưa đủ để bảo vệ việc nhúng vào `<script>` HTML?
5. Thiết kế lại bằng external JS + endpoint JSON cần những thành phần nào?
6. Nếu muốn server-render state để giảm request, có thể dùng data island `<script type="application/json">` như thế nào?
7. Sau khi `JSON.parse`, nên dùng DOM API nào để hiển thị tên khách như text?
8. Nếu cần tạo URL tới hóa đơn từ ID, cần những kiểm tra/encoding nào?
9. Nếu trang hiển thị nút “xuất hóa đơn”, quyền xuất được kiểm tra ở đâu?
10. Test nào chứng minh một giá trị chứa `</script>` không phá cấu trúc HTML và không tạo thêm script?

### 16.1. Gợi ý cải tiến với server-rendered data island

Server:

```ts
function renderOrderPage(order: {
  customerName: string;
  code: string;
}) {
  // order phải được load sau khi kiểm tra quyền.
  const state = jsonForHtmlScript({
    customerName: order.customerName,
    code: order.code,
  });

  return `
    <!doctype html>
    <html lang="vi">
      <head><meta charset="utf-8"></head>
      <body>
        <h1>Đơn hàng</h1>
        <p id="customer"></p>
        <script id="order-state" type="application/json">${state}</script>
        <script src="/static/order.js" defer></script>
      </body>
    </html>
  `;
}
```

File `/static/order.js`:

```js
const stateNode = document.getElementById("order-state");
const state = JSON.parse(stateNode.textContent);

if (!state || typeof state.customerName !== "string") {
  throw new Error("Invalid state");
}

document.getElementById("customer").textContent =
  state.customerName;
```

**Phân tích:** source JavaScript ở file `order.js` là tĩnh; state là JSON được HTML-safe-serialize; HTML parser không thể đóng sớm data island bằng dấu `<` từ dữ liệu; DOM cập nhật bằng text sink. Cần bổ sung validation, authorization trên order, giới hạn độ dài, CSP và xử lý lỗi phù hợp với ứng dụng thực.

### 16.2. Tại sao không chỉ đổi `innerHTML`?

Giả sử vẫn còn dòng:

```js
const name = "${order.customerName}";
```

…được server ghép raw vào mã inline. Khi đó một giá trị chứa cú pháp JavaScript hoặc end tag HTML vẫn có thể làm sai ranh giới **trước khi** code gán vào `textContent`. Chọn DOM sink an toàn là cần thiết, **nhưng đồng thời phải bảo vệ ranh giới dữ liệu → JavaScript source**.

### 16.3. Phương án không có inline data

Backend cung cấp `GET /api/orders/:id` và gửi JSON với `Content-Type: application/json`. JavaScript external dùng `fetch`, xác minh response rồi gán `textContent`. Đây thường là kiến trúc đơn giản hơn nếu ứng dụng không yêu cầu initial state nhúng trực tiếp vào HTML.

## 17. Checklist code review

- [ ] Đã kiểm kê mọi nơi dữ liệu không tin cậy được đưa vào HTML, script, event handlers, URL hoặc DOM.
- [ ] Ưu tiên **external JavaScript + JSON API** hoặc JSON data island đã HTML-safe-serialize, không nối raw input vào inline JavaScript.
- [ ] Nếu nhúng JSON trong `<script>`, đã xử lý ký tự `<` (và ký tự nhạy cảm khác theo helper) để tránh `</script>` làm HTML parser đóng sớm.
- [ ] Không xem `JSON.stringify` đơn lẻ là HTML-safe serializer trong mọi trường hợp.
- [ ] Không đặt raw string vào JavaScript source với dấu nháy tự ghép, template literal hoặc expression động.
- [ ] Nếu dùng Jinja2, ưu tiên `tojson` ở đúng context; với Django dùng `json_script` khi thích hợp.
- [ ] Không nhầm HTML text/attribute encoding, URL encoding và JavaScript/JSON serialization.
- [ ] Không tạo event-handler attribute như `onclick` từ input; dùng `addEventListener` và code cố định.
- [ ] DOM text sử dụng `textContent`/`value`/`createTextNode`; tránh `innerHTML`/`outerHTML`/`insertAdjacentHTML` với raw input.
- [ ] Nếu cần rich HTML, đã có sanitizer/allowlist phù hợp và test trên browser thực.
- [ ] Không đưa input vào `eval`, `new Function`, string `setTimeout` hoặc các code-execution sinks.
- [ ] URL `href`/`src`/`action` được kiểm tra scheme, host và mục đích, không chỉ HTML-escape.
- [ ] Context HTML attribute dùng quote và encoding đúng; data island không bị đưa nguyên vào attribute quote kép.
- [ ] Data nhúng vào DOM chỉ có trường được phép, không chứa access token, secret, private field hoặc object ngoài scope.
- [ ] API đọc/ghi/xuất dữ liệu vẫn kiểm tra authentication và object-level authorization độc lập với UI.
- [ ] CSP được thiết kế theo threat model, hạn chế script ngoài chính sách, không dùng `unsafe-inline` làm giải pháp chính.
- [ ] Trusted Types được xem là lớp bổ sung có kiểm soát, không là bộ sanitizer tự động.
- [ ] Đã test `</script>`, dấu nháy, backslash, HTML tag-like text, Unicode, `U+2028`/`U+2029` và template literal syntax.
- [ ] Có integration test HTML parser/DOM, số script element, event handlers, network side effects và CSP violations.
- [ ] Dữ liệu lưu trong DB/webhook/queue được encode tại **lần xuất hiện tại**, không tin vào escaping lịch sử.
- [ ] Khi dữ liệu chuyển sang SQL, LDAP, shell, template hoặc prompt AI, đã áp dụng bảo vệ theo **sink mới**.

## Ghi nhớ

**JavaScript context encoding không chỉ là escape dấu nháy.** Khi HTML chứa JavaScript, dữ liệu có thể đi qua **HTML parser trước JavaScript parser**. Bởi vậy `</script>` trong một giá trị JSON có thể đóng script element nếu server chỉ dùng `JSON.stringify` mà không encode cho HTML embedding.

Cách thiết kế dễ kiểm chứng nhất là **giữ JavaScript source cố định** và truyền dữ liệu qua JSON API, hoặc HTML-safe JSON data island được đọc bằng `JSON.parse`. Khi buộc phải đặt JSON literal trong `<script>`, dùng serializer phù hợp bảo vệ dấu `<`, line separators và những ký tự liên quan thay vì ghép raw string. Sau khi parse, sử dụng **DOM text sinks**, URL policy, contextual output encoding và tránh mọi bước đánh giá lại dữ liệu như code. CSP/Trusted Types, validation, phân quyền, data minimization và kiểm thử trình duyệt là các lớp phòng vệ bổ sung — không thay thế cho việc tách **dữ liệu khỏi cú pháp thực thi**.


