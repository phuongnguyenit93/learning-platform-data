# Trusted Types: bảo vệ DOM XSS sinks bằng ranh giới dữ liệu có kiểu

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích **Trusted Types (TT)** giải quyết vấn đề gì trong phòng chống **DOM-based XSS** và tại sao việc bật Trusted Types không đồng nghĩa với dữ liệu đã được làm sạch.
2. Phân biệt **nguồn dữ liệu không tin cậy**, **HTML/JavaScript injection sinks**, **TrustedHTML**, **TrustedScript**, **TrustedScriptURL** và **TrustedTypePolicy**.
3. Lựa chọn **DOM APIs an toàn** như `textContent`, `createTextNode`, `createElement` và `append` thay vì tự ghép chuỗi vào `innerHTML` khi không cần HTML tùy biến.
4. Tạo **policy có phạm vi hẹp**, kết hợp HTML sanitizer được duy trì phù hợp (ví dụ DOMPurify) và hiểu khi nào `RETURN_TRUSTED_TYPE` phải bật hoặc tắt.
5. Cấu hình **CSP** với `require-trusted-types-for 'script'` và `trusted-types`; lập kế hoạch triển khai theo quan sát → sửa sink → enforcement.
6. Hiểu các giới hạn: browser support, chính sách mặc định (default policy), thư viện bên thứ ba, sink chưa được bao phủ, URL, JavaScript execution và việc chỉnh sửa DOM sau sanitization.
7. Viết kiểm thử để xác minh gán raw string vào sink bị chặn khi có enforcement, chỉ chính sách được phê duyệt mới sinh Trusted Types, và đầu ra không gây tác dụng ngoài quyền.
8. Kết hợp Trusted Types với **output encoding, sanitization, CSP, authorization và kiểm soát dữ liệu nhiều tenant**.

## 1. Vấn đề cần giải quyết: dữ liệu vô tình đi vào HTML parser

Trong ứng dụng web, dữ liệu có thể đến từ query string, fragment, form, API, WebSocket, localStorage hoặc nội dung đã lưu trong database. Nếu chương trình coi chuỗi đó là **HTML source** và yêu cầu browser phân tích, nội dung không tin cậy có thể trở thành DOM với các attribute, URL hoặc thành phần mang hành vi ngoài ý định.

Ví dụ:

```javascript
// KHÔNG AN TOÀN: nội dung nhận từ API bị browser phân tích thành HTML.
const notice = responseFromServer.message;
document.querySelector("#notice").innerHTML = notice;
```

Nếu `notice` chỉ cần hiển thị như text, hãy làm:

```javascript
const notice = responseFromServer.message;
document.querySelector("#notice").textContent = notice;
```

`textContent` dùng dữ liệu làm **text node**, không tạo HTML markup. Nó phù hợp khi yêu cầu là hiển thị text. Trong khi đó, `innerHTML` yêu cầu browser **parse một chuỗi HTML** và tạo node. Đây là một **injection sink**.

**Trusted Types** là một cơ chế của nền tảng web nhằm buộc một số API nguy hiểm phải nhận **đối tượng có kiểu đáng tin** thay cho string tùy ý khi chính sách CSP tương ứng được bật. Cơ chế này giúp developer nhận diện và quản lý **điểm chuyển từ chuỗi dữ liệu sang HTML/script source**.

Trusted Types đặc biệt liên quan đến **DOM XSS**: injection diễn ra trong mã JavaScript phía client, có thể không đi qua HTML template render ở server. Tuy nhiên, cùng phương pháp truy vết nguồn → sink còn hữu ích với stored/reflected XSS và các tình huống dữ liệu qua nhiều lớp.

## 2. Ba thành phần: source, sink và chính sách chuyển kiểu

Một luồng dữ liệu đơn giản:

```mermaid
flowchart TD
    A["URL / API / localStorage / WebSocket / DB"] --> B["Application code"]
    B --> C{"Dữ liệu được dùng thế nào?"}
    C --> D["textContent / DOM text APIs"]
    D --> E["Text node, không parse HTML"]
    C --> F["HTML / script / script URL sink"]
    F --> G{"Trusted Types CSP enforcement"}
    G -- "Raw string không được phép" --> H["TypeError / report"]
    G -- "Trusted value phù hợp" --> I["DOM parser / script-related API"]
    I --> J["Browser behavior"]
    K["TrustedTypePolicy: validation / sanitizer / allowlist"] --> L["TrustedHTML / TrustedScript / TrustedScriptURL"]
    L --> G
```

| Thuật ngữ | Vai trò | Ví dụ |
| --- | --- | --- |
| **Source** | Nơi dữ liệu đến | `location.search`, JSON API, text từ người dùng |
| **Sink** | API diễn giải string thành HTML, script hoặc script URL | `innerHTML`, `document.write` và những sink được bảo vệ khác |
| **Trusted value** | Đối tượng đã được tạo bằng cơ chế Trusted Types | `TrustedHTML` |
| **Policy** | Quy tắc chuyển string thành một loại Trusted Type | `trustedTypes.createPolicy("app-html", {...})` |
| **CSP enforcement** | Yêu cầu dùng đúng Trusted Type ở các sink được áp dụng | `require-trusted-types-for 'script'` |
| **CSP policy allowlist** | Hạn chế tên policy nào được tạo | `trusted-types app-html` |

Điểm mấu chốt: **việc gán một nhãn “TrustedHTML” không chứng minh chuỗi thật sự vô hại**. Nếu policy chỉ trả nguyên string mà không kiểm tra, nó tạo ra một cách vượt qua ranh giới enforcement do chính ứng dụng mở ra.

Trusted Types nên được thiết kế để **giảm số điểm được phép chuyển dữ liệu thành source** và đặt kiểm tra nghiêm ngặt tại ít vị trí có chủ đích.

## 3. Các loại Trusted Types và ý nghĩa của chúng

Nền tảng Trusted Types định nghĩa ba loại giá trị chính:

| Loại | Ý nghĩa | Trường hợp tiêu biểu |
| --- | --- | --- |
| **TrustedHTML** | Giá trị dự định sử dụng ở HTML-parsing sinks | Render HTML fragment đã được sanitizer xử lý |
| **TrustedScript** | Giá trị dự định sử dụng ở các script-evaluation sinks tương ứng | Nhu cầu rất đặc biệt; tránh sinh script động |
| **TrustedScriptURL** | Giá trị dự định dùng làm URL nạp script ở những sink được bao phủ | URL module/script từ danh sách được phê duyệt |

Các đối tượng này thường được tạo bằng một **TrustedTypePolicy** có các callback phù hợp:

```javascript
const policy = trustedTypes.createPolicy("app-policy", {
  createHTML: (input) => sanitizeHtml(input),
  createScript: (input) => validateStaticScript(input),
  createScriptURL: (input) => validateScriptUrl(input),
});
```

Đoạn trên là **pseudocode minh họa API**: `sanitizeHtml`, `validateStaticScript` và `validateScriptUrl` cần được triển khai thật sự; tuyệt đối không mặc định một hàm có tên “validate” là đủ an toàn. Trong phần lớn ứng dụng thông thường, **không cần tạo cả ba capability**. Nếu chỉ cần HTML fragment, policy chỉ nên có `createHTML`. Nếu không dùng script động, không cấp `createScript`.

**Trusted type là một cơ chế áp dụng tại API boundary**, không phải hệ thống phân quyền người dùng. Một `TrustedHTML` có thể chứa nội dung của tenant B mà user A không được xem nếu backend hoặc frontend cấp nhầm dữ liệu.

## 4. Những DOM XSS sinks thường gặp

Một số API có thể khiến browser diễn giải chuỗi thành HTML hoặc code, và thuộc phạm vi bảo vệ của Trusted Types trong những môi trường hỗ trợ/enforce tương ứng:

| Nhóm | Ví dụ sink | Vì sao cần kiểm soát |
| --- | --- | --- |
| HTML fragment | `element.innerHTML` | Phân tích string thành DOM subtree |
| HTML replacement | `element.outerHTML` | Thay phần tử bằng HTML được parse |
| HTML insertion | `element.insertAdjacentHTML(...)` | Phân tích và chèn một đoạn HTML |
| HTML document writer | `document.write(...)`, `document.writeln(...)` | Tạo HTML source trong luồng tài liệu |
| HTML parsing | `DOMParser.parseFromString(html, "text/html")` | Tạo document từ HTML string |
| HTML iframe source | `iframe.srcdoc` ở môi trường áp dụng | Tạo document HTML nhúng |
| Script evaluation | `eval(...)` và các sink tương ứng | Diễn giải chuỗi thành mã |
| Script URL | `script.src` và những URL sinks được đánh dấu | Quyết định mã script được nạp |
| Một số script/handler APIs | Những API được engine trình duyệt đánh dấu | Chuyển dữ liệu thành script hoặc nguồn script |

**Lưu ý tính chính xác:** tập sink được enforce phụ thuộc **trình duyệt, phiên bản và đặc tả triển khai**. Không nên dựa trên một danh sách nhớ được rồi tuyên bố mọi API nguy hiểm đều được Trusted Types bao phủ. Mỗi ứng dụng cần chạy **integration test trên các browser hỗ trợ** và liệt kê sink thật trong codebase.

Ví dụ một đoạn dữ liệu đi vào HTML:

```javascript
const content = apiResponse.htmlFragment;

// Rủi ro nếu nhận raw string từ bên ngoài:
target.innerHTML = content;

// Cũng là HTML parsing:
target.insertAdjacentHTML("beforeend", content);
```

Thay đổi từ `innerHTML` sang `insertAdjacentHTML` **không giải quyết** vấn đề nếu string vẫn được parse thành HTML.

### Trusted Types không thay thế mọi loại kiểm soát URL và DOM

Ví dụ:

```javascript
const link = document.createElement("a");
link.href = untrustedUrl;
link.textContent = "Mở tài liệu";
```

Ngay cả khi ứng dụng đã bật Trusted Types cho script sinks, **URL của hyperlink vẫn cần URL policy riêng** (scheme, origin, redirect, ownership). Đừng suy luận từ việc `innerHTML` bị khóa rằng mọi thao tác `href` hoặc CSS `url()` đều được bảo vệ tương đương.

## 5. Biện pháp đầu tiên: không dùng HTML parsing nếu chỉ cần text

Trước khi thiết kế policy, hãy kiểm tra xem có thể **loại bỏ sink** hay không.

Sai:

```javascript
function showUsername(username) {
  document.querySelector("#name").innerHTML = username;
}
```

Đúng:

```javascript
function showUsername(username) {
  document.querySelector("#name").textContent = username;
}
```

Đối với UI nhiều phần tử, xây DOM:

```javascript
function renderNotice(target, title, description) {
  const heading = document.createElement("h3");
  heading.textContent = title;

  const body = document.createElement("p");
  body.textContent = description;

  target.replaceChildren(heading, body);
}
```

Trong ví dụ này, `title` và `description` **không được parse lại thành HTML**; browser tạo các node do code quyết định. Đây là biện pháp mạnh hơn việc phải đưa mọi chuỗi qua sanitizer.

Một số API hữu ích:

- `textContent`, `createTextNode`: chèn text.
- `document.createElement`: tạo element với tag name do code quyết định.
- `append`, `appendChild`, `replaceChildren`: ghép node, không tự parse HTML string.
- `classList.add`: thêm class đã được kiểm soát; kiểm tra tên/style theo hợp đồng nếu client được chọn.
- `dataset` và `setAttribute`: lưu hoặc gán attribute **đúng loại**, nhưng vẫn phải có chính sách riêng cho URL, event handler, style hoặc các attribute có ngữ nghĩa nhạy cảm.
- `element.style.setProperty`: phù hợp khi property name do ứng dụng quyết định và value đã được validate theo CSS context.

**Không dùng `textContent` như giải pháp cho bài toán cần thật sự render rich HTML**. Trong trường hợp đó, phải dùng HTML sanitizer và một policy được bảo vệ, hoặc thiết kế nội dung có cấu trúc (ví dụ editor JSON AST → DOM nodes đáng tin).

## 6. TrustedHTML policy: tập trung việc làm sạch ở một điểm

Giả sử hệ thống cần hiển thị một HTML fragment có định dạng như đoạn văn, chữ đậm và danh sách. Đây là use case hợp lý để dùng **sanitizer HTML** và sau đó tạo `TrustedHTML`.

Một policy tối thiểu mang tính kiến trúc:

```javascript
const htmlPolicy = trustedTypes.createPolicy("app-html", {
  createHTML: (untrustedHtml) => {
    return sanitizeWithApprovedLibrary(untrustedHtml);
  },
});
```

Ở đây `sanitizeWithApprovedLibrary` không phải hàm có sẵn; phải dùng một thư viện HTML sanitizer đáng tin, được cập nhật và cấu hình theo yêu cầu. Policy callback **nhận string và phải trả HTML đã được xử lý đúng**, sau đó API Trusted Types tạo đối tượng `TrustedHTML` cho caller.

Một **anti-pattern** nguy hiểm:

```javascript
// KHÔNG AN TOÀN: policy chỉ đổi nhãn, không bảo vệ HTML.
const unsafePolicy = trustedTypes.createPolicy("allow-any-html", {
  createHTML: (input) => input,
});

const value = unsafePolicy.createHTML(userHtml);
element.innerHTML = value;
```

Khi CSP cho phép tên policy này, trình duyệt có thể chấp nhận `TrustedHTML`, nhưng **nội dung chưa được sanitization**. Nếu ứng dụng có nguồn dữ liệu không tin cậy, việc này có thể làm mất ý nghĩa phòng chống XSS.

Policy cần được xây dựng bởi code được review; hạn chế ai có thể gọi nó và dữ liệu nào được phép đi qua. Một trang có script không tin cậy chạy cùng origin có thể thử gọi policy được expose; do đó **policy phải an toàn ngay cả khi nhận input tùy ý**, không dựa vào tên biến hoặc giả định mọi caller đều đáng tin.

## 7. Ví dụ Jinja? Không: Trusted Types chạy ở browser, không phải template server

Dù Trusted Types thường được triển khai cùng React, Vue, Angular hoặc server-side templates, cơ chế chính nằm ở **DOM APIs của browser**.

Ví dụ một server có thể HTML-escape dữ liệu đúng cách trước khi gửi trang:

```html
<p id="message">Nội dung server đã encode</p>
```

Nhưng một script phía client sau đó làm:

```javascript
const fragment = new URLSearchParams(location.search).get("preview");
document.querySelector("#message").innerHTML = fragment;
```

thì ranh giới injection mới xuất hiện tại **DOM sink**. Trusted Types giúp kiểm soát điểm đánh giá này, nhưng không thay thế việc server output-encode dữ liệu ở HTML/attribute/JavaScript/URL contexts.

Ngược lại, nếu server đã gửi HTML không an toàn trong response ban đầu, browser có thể parse nó **trước khi mã JavaScript thiết lập bất kỳ Trusted Types policy nào**. Trusted Types không phải bộ lọc HTML response phía server và **không sửa được** reflected/stored XSS đã nằm trong HTML source được server trả về.

Đây là lý do phải dùng **context-sensitive output encoding** và template an toàn ở server **cùng với** bảo vệ DOM sinks ở client.

## 8. Tích hợp DOMPurify và Trusted Types: hai chế độ cần phân biệt

DOMPurify là một thư viện HTML sanitizer thường được sử dụng để xử lý HTML/SVG/MathML tùy cấu hình. Trong bài này, để giảm bề mặt, giả sử ứng dụng chỉ cần **HTML fragment** và chọn profile HTML phù hợp.

Khi viết callback cho `TrustedTypePolicy.createHTML`, callback thường cần **trả string đã được làm sạch**, vì cơ chế policy sẽ bọc giá trị thành `TrustedHTML`.

Ví dụ ở môi trường có browser hỗ trợ Trusted Types:

```javascript
// Giả sử DOMPurify đã được import bằng dependency được pin/cập nhật.
import DOMPurify from "dompurify";

const htmlPolicy = window.trustedTypes.createPolicy("app-html", {
  createHTML: (input) => {
    return DOMPurify.sanitize(input, {
      USE_PROFILES: { html: true },
      RETURN_TRUSTED_TYPE: false,
    });
  },
});

function setSanitizedHtml(target, untrustedHtml) {
  const trusted = htmlPolicy.createHTML(untrustedHtml);
  target.innerHTML = trusted;
}
```

Điểm quan trọng:

1. `createHTML` nhận HTML chưa đáng tin và gọi sanitizer trước khi trả.
2. `USE_PROFILES: { html: true }` minh họa chính sách chỉ cần HTML, không cần mở rộng SVG/MathML tùy ý.
3. `RETURN_TRUSTED_TYPE: false` **là chủ đích** khi DOMPurify nằm **bên trong** callback `createHTML`; callback trả string, policy tạo đối tượng trusted.
4. `target.innerHTML = trusted` sử dụng đối tượng `TrustedHTML` được tạo qua policy.
5. Cần kiểm tra phiên bản DOMPurify/browser, cấu hình allowed tags/attributes/URL và nơi dữ liệu được sử dụng.
6. Policy chỉ có capability `createHTML`, không cấp khả năng tạo script code hoặc script URL.

### Chế độ DOMPurify trả TrustedHTML trực tiếp

Trong những phiên bản và môi trường hỗ trợ, DOMPurify có thể được gọi để **trực tiếp trả TrustedHTML**:

```javascript
const trustedHtml = DOMPurify.sanitize(untrustedHtml, {
  USE_PROFILES: { html: true },
  RETURN_TRUSTED_TYPE: true,
});
target.innerHTML = trustedHtml;
```

Ở chế độ này, ứng dụng không nhất thiết tự định nghĩa callback policy riêng, nhưng cần kiểm tra **tên policy mà thư viện tạo hoặc sử dụng**, mức độ hỗ trợ và CSP `trusted-types` đang cấu hình. Tên policy nội bộ, cách hoạt động và yêu cầu tích hợp phụ thuộc phiên bản thư viện; không tự suy đoán mà phải kiểm tra trong build thực tế.

**Không dùng `RETURN_TRUSTED_TYPE: true` bên trong callback `createHTML` chỉ vì nghe có vẻ an toàn hơn**. Hai API có trách nhiệm khác nhau. Nếu viết policy tự quản lý thì hãy kiểm thử rằng callback trả đúng kiểu theo hợp đồng của browser.

### Sanitizer không có cấu hình phù hợp cũng chưa đủ

Một sanitizer có thể cho phép một số tag/attribute/URL mà nghiệp vụ không cần. Hãy xác định rõ:

- Có cần HTML thật hay chỉ text + danh sách?
- Có cho phép link không? Scheme nào? Có cần `rel="noopener noreferrer"` cho link mở cửa sổ mới không?
- Có cho phép image, video, SVG, iframe hoặc embedded content không? Nếu không thì loại bỏ.
- Có cho phép `style` attribute, CSS, form, event handler, custom elements không? Nếu không thì cấm theo policy.
- Có cần sanitize lại khi HTML từ editor/plugin đã bị sửa sau lượt đầu không?
- Có giới hạn kích thước HTML, số node hoặc độ sâu DOM không?

**Trusted Types không tự cấp một policy sanitization tốt**. Ứng dụng chịu trách nhiệm chọn và kiểm chứng sanitizer, cấu hình và sink downstream.

## 9. CSP require-trusted-types-for: bật enforcement ở DOM sinks được hỗ trợ

Một trang có thể khai báo chính sách CSP như sau:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html; script-src 'self'; object-src 'none'; base-uri 'none'
```

Hai chỉ thị liên quan trực tiếp đến Trusted Types:

1. **`require-trusted-types-for 'script'`**: yêu cầu các sink nằm trong nhóm enforcement được quy định phải nhận loại trusted value phù hợp, thay vì raw string, trên browser hỗ trợ.
2. **`trusted-types app-html`**: chỉ cho phép tạo Trusted Types policy với tên được liệt kê (ở đây `app-html`), trừ các ngoại lệ/tuỳ chọn được cấu hình theo đặc tả.

Đây là **ví dụ khởi đầu**, không phải CSP hoàn chỉnh phù hợp mọi ứng dụng. Hệ thống còn cần cấu hình nguồn JS/CSS/ảnh/font, frame, network và những chỉ thị khác theo nhu cầu. Việc chỉ cho phép policy tên `app-html` cũng phải được đồng bộ với thư viện sử dụng Trusted Types: một thư viện tự tạo policy khác tên có thể bị chặn.

### Vì sao literal là 'script' dù đang chặn innerHTML?

Cú pháp `require-trusted-types-for 'script'` dùng keyword `'script'` để chỉ **nhóm sinks được định nghĩa trong cơ chế Trusted Types**, bao gồm nhiều HTML-injection sinks, không chỉ một lời gọi thực thi JavaScript trực tiếp. Tên keyword này không có nghĩa chỉ `eval` mới bị chặn.

### Ví dụ hiệu quả enforcement

Trong một browser hỗ trợ, khi policy enforce:

```javascript
const node = document.createElement("div");

// Thường bị từ chối bằng TypeError khi sink yêu cầu TrustedHTML
// và không có default policy chuyển đổi raw string.
node.innerHTML = "<strong>Text</strong>";
```

Trong khi:

```javascript
node.textContent = "<strong>Text</strong>";
```

vẫn được phép vì nó chỉ đặt text.

**Có hai điều kiện quan trọng:** browser phải thực sự hỗ trợ/enforce CSP Trusted Types; và không có **default policy** tự chuyển raw string thành TrustedHTML ở sink. Nếu một default policy được cấu hình, hành vi có thể khác — raw string được đưa qua policy đó thay vì bị từ chối ngay.

Không được khẳng định mọi browser hoặc WebView đều tạo `TypeError` cho ví dụ trên; những môi trường chưa hỗ trợ có thể bỏ qua chỉ thị.

## 10. Chỉ thị trusted-types: kiểm soát nơi tạo policy

Ngay cả khi `require-trusted-types-for` buộc truyền typed value, ứng dụng vẫn cần hạn chế **ai có thể tạo policy và với tên gì**.

Ví dụ:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html app-script-url
```

Với trình duyệt hỗ trợ đầy đủ, chính sách này dự kiến giới hạn các tên policy được tạo vào `app-html` và `app-script-url`; code muốn tạo policy ngoài danh sách có thể bị chặn theo CSP.

Những quy tắc quản trị nên áp dụng:

- Tạo ít policy nhất có thể, phù hợp capability thật sự cần.
- Chỉ đưa policy vào **một module trung tâm được review**, không để mỗi component tự tạo policy “cho tiện”.
- Mỗi policy có **tên, owner, mục đích, tập sink và test**.
- Cấu hình CSP `trusted-types` dựa trên tên policy của ứng dụng **và** các dependency được kiểm tra thực tế.
- Tránh `'allow-duplicates'` trừ khi có nhu cầu tương thích rõ ràng và đã hiểu tác động; không tạo nhiều policy cùng tên theo cách thiếu kiểm soát.
- Nếu không có nhu cầu tạo Trusted Types policy nào, có thể xem xét `trusted-types 'none'` cùng việc **loại bỏ hoàn toàn các sink cần trusted value**; kiểm thử compatibility trước khi áp dụng.
- Không mặc định `trusted-types *` là lựa chọn production phù hợp: nó nới phạm vi tên policy, làm yếu mục tiêu kiểm soát các điểm cấp quyền tạo typed values.

**Trusted Types policy name không phải authentication.** Một script độc hại đã thực thi trong cùng trang có thể thử truy cập các policy hoặc capability còn lại; cơ chế này giúp thu hẹp bề mặt và thúc đẩy code review, chứ không thể “thu hồi toàn bộ quyền” của JavaScript đang chạy.

## 11. Default policy: hữu ích khi migration nhưng dễ làm mất ranh giới

Trusted Types hỗ trợ khái niệm **default policy**. Khi được cấu hình, nó có thể được áp dụng để chuyển đổi raw string tại một số sink đang chịu enforcement.

Trong giai đoạn migration, default policy có thể giúp ghi nhận và xử lý các vị trí cũ chưa được sửa. Nhưng hãy phân biệt:

- **Policy mặc định chỉ trả lại nguyên string:** làm giảm đáng kể hiệu quả enforcement, có nguy cơ biến cơ chế bảo vệ thành “bộ đổi nhãn”.
- **Policy mặc định dùng sanitizer:** có thể giảm rủi ro một số HTML sinks, nhưng cách chuyển đổi chung cho nhiều loại sink/ý nghĩa nghiệp vụ có thể sai; không đủ để thay review riêng từng vị trí.
- **Không có default policy:** việc đưa raw string vào sink được bảo vệ sẽ **fail closed** trên browser có enforcement, giúp phát hiện vi phạm rõ ràng hơn.

Một pattern cần tránh:

```javascript
// KHÔNG AN TOÀN: biến mọi string thành TrustedHTML mà không kiểm tra.
trustedTypes.createPolicy("default", {
  createHTML: (input) => input,
});
```

Một ứng dụng có thể tạm thời sử dụng default policy để đo đạc, nhưng phải có **kế hoạch loại bỏ** sau khi migrate. Đối với đường chạy production quan trọng, ưu tiên từng policy có phạm vi và caller rõ, đồng thời để string sai loại bị từ chối.

Nếu CSP có `trusted-types`, tạo default policy cũng phải được chính sách hiện hành cho phép. Cần kiểm tra cách config cụ thể của browser, tránh suy luận rằng default policy luôn có thể tạo.

## 12. Không dùng TrustedScript làm đường vòng để eval user input

Khi nhìn thấy `TrustedScript`, lập trình viên có thể hiểu sai: “chỉ cần tạo policy trả lại string rồi chạy `eval`”. Điều đó trái mục tiêu phòng chống injection.

Sai về thiết kế:

```javascript
// KHÔNG AN TOÀN nếu untrustedCode là chuỗi từ request.
const scriptPolicy = trustedTypes.createPolicy("run-whatever", {
  createScript: (input) => input,
});
const code = scriptPolicy.createScript(untrustedCode);
eval(code);
```

Trusted Types chỉ đưa một lớp kiểm soát quanh hành động tạo script code; **nó không xác minh code đúng quyền hoặc vô hại** khi callback chấp nhận mọi input.

Đối với chức năng nghiệp vụ thông thường, hãy:

- Dùng hàm JavaScript bình thường với các argument có kiểu.
- Dùng enum/dispatch table để chọn các hành động đã được code định nghĩa.
- Tránh `eval`/`new Function` trên input.
- Nếu ứng dụng thật sự chạy mã do người dùng viết, cần một kiến trúc **untrusted-code execution** riêng với quyền/worker isolation, thay vì cố dùng TrustedScript làm sandbox.

**TrustedScript không phải sandbox JavaScript** và không tạo quyền cách ly OS/network/file.

## 13. TrustedScriptURL: kiểm soát URL nạp mã script

Một số ứng dụng phải tạo `<script>` và chỉ định `src` động, ví dụ chọn module đã đóng gói. URL nạp script là capability nhạy cảm vì nó quyết định **mã được tải và chạy trong origin**.

Không làm:

```javascript
// RỦI RO: ứng dụng giao trực tiếp quyền chọn script URL cho client.
const script = document.createElement("script");
script.src = requestJson.scriptUrl;
document.head.appendChild(script);
```

Nếu thật sự phải dùng script loader, chỉ chọn từ **bản đồ URL hằng do ứng dụng quản lý**:

```javascript
const APPROVED_SCRIPTS = Object.freeze({
  charts: "/static/js/charts-v4.js",
  export: "/static/js/export-v2.js",
});

const approvedUrls = new Set(Object.values(APPROVED_SCRIPTS));

const scriptUrlPolicy = trustedTypes.createPolicy("app-script-url", {
  createScriptURL: (candidate) => {
    if (!approvedUrls.has(candidate)) {
      throw new TypeError("Script URL không được phê duyệt");
    }
    return candidate;
  },
});

function loadApprovedScript(kind) {
  if (!Object.hasOwn(APPROVED_SCRIPTS, kind)) {
    throw new TypeError("Module không hợp lệ");
  }
  const url = APPROVED_SCRIPTS[kind];
  const script = document.createElement("script");
  script.src = scriptUrlPolicy.createScriptURL(url);
  document.head.appendChild(script);
}
```

Đây là ví dụ về **policy allowlist hẹp**. Những URL đều là static paths đã được build/deploy và bảo vệ quyền ghi. Trong hệ thống thật, còn cần:

- `script-src` CSP phù hợp, có thể nonce/hash hoặc module loading theo thiết kế.
- Bảo vệ integrity của asset/CDN và pipeline triển khai; nếu URL cố định nhưng file bị thay ngoài ý muốn thì allowlist URL không đủ.
- Không cho client tự tạo loại module tùy ý, chỉ được chọn `kind` trong allowlist và có quyền sử dụng tính năng.
- Không ghép query/path động từ input thành một script URL mới mà không qua policy, URL validation và authorization.
- Kiểm tra hỗ trợ TrustedScriptURL và sink phù hợp trên browser thực tế.
- Cân nhắc **static imports** hoặc build-time module composition khi có thể để tránh dynamic script loading.

**Lưu ý:** `Object.hasOwn` được dùng để tránh nhận nhầm inherited property như `constructor` khi tra cứu một object JS bằng key do user cung cấp.

## 14. Sanitization rồi chỉnh DOM: nguy cơ làm mất bảo đảm

Giả sử ứng dụng sanitize một HTML fragment đúng cách:

```javascript
const trusted = htmlPolicy.createHTML(userHtml);
preview.innerHTML = trusted;
```

Nếu ngay sau đó code của một plugin làm:

```javascript
// RỦI RO: ghép dữ liệu mới trực tiếp vào HTML source ở bước sau.
preview.innerHTML = preview.innerHTML + moreUserText;
```

thì một **lần chuyển HTML thành string và parse lại** đã xảy ra. Ở môi trường enforcing, lệnh gán raw string có thể bị chặn; ở nơi không enforcing, lỗi DOM XSS có thể quay lại.

Các trường hợp tương tự:

- Sanitizer tạo DOM an toàn nhưng plugin sau đó thêm event handler hoặc URL không được kiểm tra.
- HTML đã sanitize được đưa vào một engine template và bị parse lại.
- Library lấy `outerHTML` của node rồi nối thêm user content trước khi ghi lại.
- Một DOM mutation dùng string/attribute không được kiểm soát.
- HTML ban đầu có policy A, nhưng được đưa sang sink khác có quyền/semantics khác.

Nguyên tắc phòng vệ:

1. Sanitization và tạo TrustedHTML nên diễn ra **gần sink**, theo hợp đồng có kiểm tra.
2. Nếu cần thêm text, dùng `append(document.createTextNode(...))` hoặc `textContent` cho node mới, không đọc/sửa `innerHTML` bằng nối chuỗi.
3. Không tự đánh dấu nội dung “đã safe từ lần trước” rồi bỏ kiểm tra ở bước dùng mới.
4. Audit các plugin, event handlers, custom rendering hooks và utility tạo DOM.
5. Khi nâng version sanitizer hoặc browser, chạy regression tests về DOM thực tế và policy behavior.

Trusted Types giúp ngăn một lớp raw-string assignment nhưng **không bảo đảm DOM sau mọi lần mutation đều vô hại**.

## 15. Framework và thư viện bên thứ ba: kiểm tra sink thật

Nhiều ứng dụng không viết trực tiếp `innerHTML` nhưng vẫn có đường dữ liệu tới sink qua framework hoặc plugin.

### React

React thường render text như text node:

```jsx
function Comment({ body }) {
  return <p>{body}</p>;
}
```

Đây là lựa chọn tốt cho content chỉ là text. Với HTML fragment:

```jsx
function RichComment({ html }) {
  return <div dangerouslySetInnerHTML={{ __html: html }} />;
}
```

`dangerouslySetInnerHTML` thể hiện rõ việc nội dung trở thành HTML. Nó **không tự sanitize** đầu vào. Nếu ứng dụng thật sự cần rich HTML, phải dùng sanitizer có chính sách phù hợp và kiểm tra tương thích Trusted Types với **React version và renderer** đang dùng. Đừng giả định framework xử lý hoàn toàn TrustedHTML ở mọi phiên bản/SSR/hydration path.

### Angular

Angular có hệ thống sanitization và kiểu `SafeHtml` trong một số binding. Tuy nhiên:

- `SafeHtml` của framework và **browser TrustedHTML** là hai cơ chế khác nhau; cần kiểm tra integration.
- Các API đánh dấu giá trị tin cậy/bypass security chỉ nên dùng với nguồn thực sự được kiểm soát, không để “hết cảnh báo” khi data đến từ client.
- Kiểm tra trực tiếp các plugin/DOM APIs được gọi ngoài template binding.

### Vue

Vue text interpolation là lựa chọn tốt khi chỉ cần text. `v-html` là đường đưa HTML vào DOM, nên phải kiểm tra sanitizer, source và Trusted Types support của renderer/version. Một thư viện chỉnh sửa DOM trực tiếp có thể bỏ qua những bảo vệ của template.

### Editor, chart, markdown renderer và legacy plugin

Các thư viện WYSIWYG, markdown-to-HTML, syntax highlighting, analytics, widgets hoặc ứng dụng legacy có thể tự gọi các sink. Khi bật CSP enforcement, chúng có thể phát sinh **Trusted Types violations** dù code app không có lời gọi `innerHTML` rõ ràng.

Không nên sửa bằng cách vô hiệu hóa enforcement hoặc cấp policy “allow any HTML” cho toàn ứng dụng. Hãy inventory các dependency và chọn một trong các hướng:

1. Nâng lên bản library hỗ trợ Trusted Types.
2. Dùng API của library cho **DOM nodes** hoặc text thay vì HTML string.
3. Cho library sử dụng policy sanitizer có tên/giới hạn rõ.
4. Nếu không thể sửa ngay, phân loại luồng cần migration và theo dõi bằng Report-Only; không gọi đó là đã được bảo vệ đầy đủ.

## 16. CSP Report-Only: quan sát trước khi chặn

Bật enforcement ngay trên một SPA lớn có thể làm hỏng chức năng sử dụng HTML sinks cũ. Cách triển khai có kiểm soát:

**Giai đoạn 1 — Kiểm kê sink và luồng dữ liệu.** Tìm `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `DOMParser`, `srcdoc`, script loader, `eval` và các thư viện bao chúng. Phân biệt code hằng, data string, output sanitizer và HTML fragment trusted.

**Giai đoạn 2 — Triển khai CSP Report-Only.** Ví dụ:

```http
Content-Security-Policy-Report-Only: require-trusted-types-for 'script'; trusted-types app-html app-script-url; report-to csp-endpoint
Reporting-Endpoints: csp-endpoint="https://reports.example.test/csp"
```

Ví dụ minh họa dùng reporting endpoint do ứng dụng vận hành, phải có HTTPS/retention/quyền phù hợp. Cơ chế báo cáo và browser support có thể khác nhau; có thể cân nhắc reporting directives tương thích theo trình duyệt được hỗ trợ. **Report-Only ghi nhận vi phạm chứ không chặn như enforcing CSP**, nên phải tiếp tục xử lý raw sinks.

**Giai đoạn 3 — Chuyển sink sang API an toàn.** Với text dùng `textContent`; với rich HTML có sanitizer/policy; với script URL dùng allowlist hẹp hoặc loại dynamic scripts.

**Giai đoạn 4 — Tích hợp và kiểm tra dependency.** Test các trang, modal, editor, markdown, export/print, locale và feature flag; quan sát violation reports và lỗi browser console.

**Giai đoạn 5 — Bật enforcement.** Khi violations hợp lệ đã được xử lý, chuyển sang:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html app-script-url; report-to csp-endpoint
```

**Giai đoạn 6 — Duy trì kiểm soát.** Lint/review code, test trên browser hỗ trợ, ghi nhận policy owner, cập nhật thư viện/sanitizer và chặn regression.

Lưu ý triển khai:

- Báo cáo CSP có thể chứa URL và những đoạn metadata nhạy cảm; cấu hình thu thập/lưu trữ theo chính sách bảo mật.
- Có thể phát sinh nhiều report do cùng một dependency hoặc nguồn false positive; cần phân nhóm bằng route/build/version/sink.
- Report-Only là **telemetry**, không phải bằng chứng rằng trang không bị XSS.
- Browser không hỗ trợ Trusted Types có thể không tạo report/enforcement tương ứng. Không dựa duy nhất vào absence of reports để kết luận an toàn.

## 17. Browser support và progressive enhancement

Trusted Types không được hỗ trợ đồng nhất trên mọi browser, WebView và phiên bản. Ngoài khả năng API, khả năng thực thi chỉ thị CSP liên quan cũng cần được kiểm tra.

Trong code, có thể kiểm tra:

```javascript
if (typeof window.trustedTypes !== "undefined") {
  // Có Trusted Types API trong môi trường hiện tại.
  // Chưa chứng minh CSP enforcing hoặc policy đã cấu hình đúng.
}
```

Đừng hiểu `window.trustedTypes` tồn tại nghĩa là trang đã có CSP enforcing. Hai điều kiện độc lập:

- **API availability:** browser expose cơ chế tạo Trusted Types.
- **CSP enforcement:** document có chính sách yêu cầu trusted type ở những sink tương ứng.

Một codebase có thể hỗ trợ trình duyệt cũ bằng cách:

1. **Ưu tiên không dùng injection sinks** cho nội dung text — `textContent` hoạt động rộng.
2. Với rich HTML, áp dụng **sanitization dù có Trusted Types hay không**.
3. Trên browser hỗ trợ, dùng typed values và CSP enforcement.
4. Không fallback sang raw, unsanitized HTML vì API Trusted Types không có.
5. Kiểm thử trong cả môi trường hỗ trợ và không hỗ trợ, nhưng đặt kỳ vọng chính xác: ở môi trường không hỗ trợ, raw string assignment có thể không bị chặn, nên code an toàn phải đến từ sanitizer/DOM API.

Một ứng dụng có thể dùng một adapter nhỏ trả `TrustedHTML` khi supported và string đã sanitize ở nơi chưa supported. Tuy nhiên, adapter phải có **cùng chính sách sanitize**, có kiểm thử và được kiểm soát sink; không dùng một nhánh fallback bỏ qua security checks.

## 18. Trusted Types không thay CSS, URL, authorization và XSS phòng vệ khác

Trusted Types có phạm vi cụ thể, không phải “máy quét mọi chuỗi nguy hiểm”.

| Rủi ro | Trusted Types hỗ trợ điều gì? | Cần thêm gì? |
| --- | --- | --- |
| DOM XSS từ raw HTML sink | Yêu cầu TrustedHTML khi có enforcement | Sanitizer/DOM text APIs, CSP, kiểm thử |
| HTML response ban đầu từ server | Không tự lọc response HTML | Template autoescaping theo context |
| Event handler/script từ HTML được tin | Policy có thể sinh giá trị typed nhưng không sanitize tự động | Sanitizer loại bỏ event handlers, script-src CSP |
| Dynamic script code | Có TrustedScript ở sink tương ứng | Không eval input, code cố định/isolated execution |
| Script URL | Có TrustedScriptURL ở sink tương ứng | Static asset allowlist, script-src, integrity/deploy controls |
| Link `href` | Không bảo vệ mọi URL theo cùng cách | Validate protocol/origin và quyền |
| CSS `style`/`url()` | Không thay CSS context encoding/validation | CSSOM, typed values, resource policies |
| Template injection trên server | Không phải cơ chế bảo vệ server-side engine | Template source/data separation và sandbox phù hợp |
| SQL/LDAP/XPath/OS injection | Không bao phủ parser ngoài DOM | Parameterization, builders, argv/allowlist |
| Tenant/object IDOR | Không quyết định quyền tài nguyên | Authentication, authorization, scoped data access |
| DoS do HTML cực lớn | Không tự giới hạn dung lượng/độ sâu | Input/output/resource limits |

Ví dụ người dùng A truy cập một rich-text document của tenant B: nếu backend trả HTML đó và frontend chuyển thành TrustedHTML bằng một policy sanitizer đúng, nội dung có thể an toàn trước XSS nhưng vẫn **lộ dữ liệu ngoài quyền**. Kiểm tra quyền phải thực hiện trước khi trả dữ liệu hoặc render.

## 19. Thiết kế policy hẹp, có trách nhiệm và kiểm soát phiên bản

Một tổ chức có thể đưa policy vào một module chuyên dụng:

```text
security/trusted-html:
  - owner: frontend platform
  - purpose: rich-text preview có tags/attributes allowlisted
  - sanitizer: dependency đã pin/cập nhật
  - CSP policy name: app-html
  - allowed callers: các component dùng rich HTML theo thiết kế
  - tests: sanitizer/DOM/CSP/browser compatibility
```

Đây là một **mẫu tài liệu kiến trúc**, không phải file cần tạo trong Step 4.

Nguyên tắc:

- **Policy theo capability:** rich HTML khác script loading; không tạo policy đa năng cho mọi loại source.
- **Không expose một `unsafeTrustedHTML` factory** cho toàn codebase hoặc dưới global scope chỉ để cast kiểu.
- **Tên policy và CSP allowlist đồng bộ** giữa build, framework và dependency.
- **Không cấp khả năng gọi methods/host APIs** qua callbacks phụ trợ không cần.
- **Sanitizer được cấu hình thống nhất**, có review khi thay allowed tags/attrs/protocols.
- **Cache output theo đúng scope**, không dùng TrustedHTML đã sanitize của tenant B như “bằng chứng có quyền” cho tenant A.
- **TrustedHTML không mã hóa tính sở hữu/nguồn gốc:** typed value có thể được reuse trong component khác; quyền và ngữ nghĩa business phải kiểm tra riêng.
- **Không tận dụng bypass policy làm giải pháp tương thích vĩnh viễn.** Mỗi ngoại lệ cần issue, owner và kế hoạch loại bỏ.

Nếu codebase dùng TypeScript, có thể khai báo kiểu cho policy wrapper và ngăn gọi API nhận raw string ở compile time. TypeScript giúp phát hiện sai sót trong code, nhưng **type checking lúc build không thay runtime CSP enforcement** đối với dữ liệu hoặc script thực thi trong browser.

## 20. Second-order DOM XSS: lưu an toàn không có nghĩa render an toàn

Giả sử một hệ thống lưu bình luận bằng SQL prepared statement:

```text
POST /comments
  -> database INSERT comment_text = ?
  -> dữ liệu lưu như text, không có SQL injection.

GET /comments
  -> JSON trả về comment_text

Frontend
  -> commentElement.innerHTML = comment_text
  -> browser parse comment_text như HTML.
```

Đây là kiểu **stored/second-order DOM XSS**: input được lưu hợp lệ, nhưng điểm sử dụng sau đặt nó vào HTML sink không đúng.

Cách sửa:

```javascript
// Nếu bình luận chỉ là text:
commentElement.textContent = commentText;

// Nếu thật sự là rich HTML fragment theo policy:
commentElement.innerHTML = htmlPolicy.createHTML(commentHtml);
```

Nguồn cần audit không chỉ là trực tiếp từ API:

- `location.search`, `location.hash` và link deep-link;
- `postMessage` từ iframe/window, kể cả khi source origin được kiểm tra;
- `localStorage` và `sessionStorage`;
- WebSocket hoặc SSE payload;
- Kết quả markdown parser/editor/translation system;
- Dữ liệu CSV/import, DB, cache, object storage;
- Response từ search/highlight/autocomplete;
- Nội dung do automation/AI sinh ra;
- Plugin hoặc widget bên thứ ba;
- HTML đã sanitizer rồi được ghép thêm text và parse lại.

Dữ liệu **không trở thành HTML đáng tin chỉ vì nó đến từ server nội bộ**, được lưu an toàn vào database hoặc đã từng hiển thị thành công ở một view khác.

## 21. Kiểm thử Trusted Types: đúng sink, đúng browser và đúng policy

Kiểm thử nên có ba tầng: **unit test utility/policy**, **integration test DOM**, và **end-to-end test với CSP enforcing trong browser được hỗ trợ**.

| Tình huống | Test cần làm | Kỳ vọng |
| --- | --- | --- |
| Text thông thường | Dùng `textContent` với ký tự HTML | Render thành text, không tạo tag |
| Raw HTML string | Gán string vào `innerHTML` trên browser enforcing | Bị từ chối nếu không có default policy |
| TrustedHTML đúng policy | Tạo qua sanitizer + `createHTML` | Có thể gán vào sink và hiển thị nội dung cho phép |
| HTML event handler | Sanitizer nhận markup có handler thử nghiệm | Handler không tồn tại trong DOM kết quả |
| Script-like tag | Sanitizer nhận markup ngoài allowlist | Bị loại bỏ theo policy |
| URL protocol lạ | Rich HTML chứa link không hợp lệ | Sanitizer/URL policy từ chối hoặc xử lý đúng |
| DOM post-mutation | Plugin thêm HTML text sau sanitize | Test phát hiện ranh giới bị phá |
| Dynamic policy name | Code thử tạo policy không có trong CSP allowlist | Bị từ chối trên browser enforcing |
| Default policy | Test kiểm tra default policy không mở bypass | Không có implicit passthrough nguy hiểm |
| TrustedScriptURL | Chọn script ngoài URL allowlist | Policy từ chối |
| Browser không hỗ trợ | Cùng luồng render ở browser legacy | Vẫn sanitize, không fallback raw HTML |
| React/Vue/editor | Luồng render từ library | Không có raw-string sink vi phạm |
| CSP Report-Only | Render legacy path | Có report phù hợp; chức năng chưa bị chặn |
| CSP Enforce | Chuyển sang production policy | Những sink đã migrate chạy, raw sink bị chặn |
| Tài liệu cực lớn | Fragment vượt kích thước/độ sâu policy | Bị giới hạn tài nguyên |
| Tenant B | User A mở rich text của B | Backend từ chối trước khi render |
| Cache scope | A/B dùng cùng component | Không lẫn nội dung hay artifact |
| Output sang PDF/email | HTML được nạp bởi renderer khác | Có riêng HTML/URL/network policy |
| Logging | Violation report có dữ liệu nhạy cảm giả | Logging/redaction theo chính sách |

### Ví dụ test trực tiếp ở browser enforcing

```javascript
// Chạy test này trong browser có Trusted Types enforcement
// và KHÔNG tạo default policy tự chuyển raw string.
const el = document.createElement("div");

let wasBlocked = false;
try {
  el.innerHTML = "<em>safe-looking markup</em>";
} catch (error) {
  wasBlocked = error instanceof TypeError;
}

console.assert(wasBlocked, "Raw HTML string phải bị chặn");
```

Test này **không nên** được dùng như một phép kiểm tra trên mọi browser; trước hết phải xác nhận trang test **đã nhận đúng CSP header, browser thực thi Trusted Types và không có default policy**. Nếu không đáp ứng các điều kiện đó, kết quả không chứng minh cơ chế đúng hay sai.

### Test policy và sanitization

```javascript
// Minh họa sau khi đã cấu hình htmlPolicy hợp lệ.
const container = document.createElement("div");
const untrusted = '<p>Xin chào</p><img src="x" onerror="exampleHandler()">';

container.innerHTML = htmlPolicy.createHTML(untrusted);

console.assert(container.querySelector("p") !== null);
console.assert(
  container.querySelector("[onerror]") === null,
  "Sanitizer không được giữ lại event handler"
);
```

Test nên dùng **fixture cô lập**, tránh tải tài nguyên ngoài ý muốn và kiểm tra cả attribute, URL, tag và policy config. Một assertion `[onerror]` không tồn tại là bước đầu, chưa chứng minh toàn bộ payload XSS bị chặn. Cần bộ regression fixtures, CSP/DOM tests và theo dõi nâng cấp sanitizer.

## 22. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| “TrustedHTML nghĩa là nội dung đã sạch” | Policy callback có thể trả nguyên string | Sanitizer được kiểm chứng và policy hẹp |
| “Bật CSP Trusted Types chặn mọi XSS” | Chỉ áp dụng sinks/engine/browser phù hợp | Output encoding server, CSP, sanitizer và kiểm thử |
| “Trusted Types tự sanitize HTML” | Nó quản lý loại giá trị và sink assignment | Dùng DOMPurify/sanitizer theo context |
| “Có API trustedTypes là CSP đã enforce” | API availability khác enforcement | Kiểm tra CSP header và sink behavior |
| “Đổi innerHTML sang insertAdjacentHTML là an toàn” | Cả hai có thể parse HTML source | Text/DOM APIs hoặc TrustedHTML |
| “RETURN_TRUSTED_TYPE:true luôn phải bật” | Callback `createHTML` cần trả string; direct mode khác | Phân biệt hai đường tích hợp DOMPurify |
| “default policy passthrough không gây vấn đề” | Cho raw string tự được nâng thành trusted | Tránh fallback/bypass; migration có kế hoạch bỏ |
| “trusted-types * là production chuẩn” | Mở rộng quyền tạo tên policy | Allowlist ít policy cần thiết |
| “TrustedScript giúp eval source từ user an toàn” | Type không sandbox code | Không eval input; isolated code runner nếu cần |
| “TrustedScriptURL bảo đảm script sạch” | URL có thể trỏ tới asset bị thay | URL allowlist + deploy integrity + CSP |
| “Framework autoescape thì không cần test DOM sinks” | Plugin, rich HTML API và legacy code vẫn dùng sink | Kiểm tra theo phiên bản và runtime behavior |
| “Dữ liệu đã trong DB là trusted” | Có thể là text của user lưu trước | Giữ data/code boundary mọi lần sử dụng |
| “HTML an toàn là có quyền hiển thị” | Sanitization không quyết định tenant/owner | Authentication và object authorization |
| “Không có violation report nghĩa là an toàn” | Browser coverage, CSP rollout, report sampling | Test thực tế + static review + telemetry |

## 23. Checklist code review và rollout

Trước khi đánh dấu một ứng dụng đã áp dụng Trusted Types, hãy trả lời:

1. Những **untrusted sources** nào đi vào DOM: URL, API, storage, markdown, editor, iframe message, third-party widget?
2. Có bao nhiêu điểm dùng `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `DOMParser`, `srcdoc`, script evaluation và script URL?
3. Mỗi điểm có thể thay bằng `textContent` hoặc DOM node API không?
4. Chỗ nào thật sự cần rich HTML? HTML sanitizer có profile/URL policy và resource limits thích hợp không?
5. Các policy `createHTML`, `createScript`, `createScriptURL` có **capability tối thiểu** và được review không?
6. Có policy nào chỉ làm `input => input`, hoặc có tên cho phép client code gọi thoải mái không?
7. Có default policy nào đang làm mất khả năng phát hiện raw-string sink không?
8. CSP có **cả** `require-trusted-types-for 'script'` và `trusted-types` phù hợp không?
9. Report-Only đã giúp tìm legacy sinks chưa, và có ngày/tiêu chí chuyển sang enforcement không?
10. Dependency như DOMPurify, editor, markdown parser, React/Vue/Angular đã được kiểm tra phiên bản/compatibility chưa?
11. CSP `trusted-types` có liệt kê đúng policy names do app và thư viện tạo không?
12. Có bao nhiêu sink/URL/attribute **ngoài phạm vi Trusted Types** vẫn cần validator riêng?
13. Có chương trình nào sanitize rồi ghép chuỗi, parse/render lại, hoặc cho plugin sửa DOM không?
14. Có quy tắc **authorization** riêng cho tài liệu, rich text, tenant và người nhận output không?
15. Có resource quota và policy tải tài nguyên cho HTML/PDF/email renderer downstream không?
16. Có test trên browser hỗ trợ **và** không hỗ trợ Trusted Types không?
17. Có test enforcement thật, không chỉ nhìn một cờ setting hoặc một lint rule không?
18. Có logging/monitoring violation report, redaction và quy trình xử lý regression không?
19. Tất cả bypass/exception có owner, lý do, phạm vi và kế hoạch loại bỏ không?
20. Các route và feature flag mới có được kiểm tra Trusted Types trước khi release không?

Một code review hiệu quả không chỉ tìm string `innerHTML`. Nó còn kiểm tra utility tên `renderHtml`, thư viện editor, plugin và hệ thống tạo DOM gián tiếp. **Tên hàm không chứng minh sink an toàn**; phải theo luồng dữ liệu đến API cuối cùng.

## 24. Tình huống thực hành: widget nội dung đa tenant

Một nền tảng SaaS cho tenant tạo thông báo có định dạng. API có dạng:

```json
{
  "tenantId": "tenant-b",
  "documentId": "doc-202",
  "previewHtml": "<p>Thông báo <strong>mới</strong></p>",
  "scriptUrl": "https://external.example.test/widget.js"
}
```

Người gọi chỉ thuộc tenant A. Frontend cũ:

```javascript
// KHÔNG AN TOÀN: không có quyền và sink boundary.
const payload = await fetchDocumentConfig(requestedDocumentId);
const host = document.querySelector("#preview");

host.innerHTML = payload.previewHtml;

const script = document.createElement("script");
script.src = payload.scriptUrl;
document.head.appendChild(script);
```

Backend chỉ kiểm tra `documentId` tồn tại, không kiểm tra principal có quyền với tenant/document hay không. Developer đề xuất thay bằng:

```javascript
const policy = trustedTypes.createPolicy("quick-fix", {
  createHTML: (html) => html,
  createScriptURL: (url) => url,
});

host.innerHTML = policy.createHTML(payload.previewHtml);
script.src = policy.createScriptURL(payload.scriptUrl);
```

**Câu hỏi:** Đề xuất này có ngăn được DOM XSS và lộ dữ liệu chéo tenant không? Thiết kế mới nên như thế nào?

### Phân tích

1. **Không.** `quick-fix` chỉ đổi nhãn string thành TrustedHTML/TrustedScriptURL mà **không sanitize hay hạn chế URL**; nếu CSP cho phép policy, tác dụng bảo vệ có thể rất thấp.
2. **Authorization vẫn thiếu.** Trusted Types không xác minh người gọi có quyền xem `documentId` thuộc tenant B.
3. **Raw rich HTML** cần sanitizer với tags/attributes/URL policy đúng nhu cầu, hoặc mô hình nội dung có cấu trúc thay cho HTML tùy ý.
4. **Script URL từ client** là capability tải và chạy code trong origin. Không chấp nhận URL bên ngoài tùy ý; chỉ cho script/module được ứng dụng đóng gói và phê duyệt nếu tính năng thật sự cần.
5. **CSP** phải cho phép tên policy hẹp và yêu cầu typed values tại sinks được hỗ trợ; bật Report-Only khi migration và enforce sau khi sửa.
6. **Người nhận output** phải được xác minh; preview và dữ liệu render không được cache lẫn tenant.
7. **Các sink khác** như link `href`, HTML từ editor, CSS `url()`, file export hoặc PDF renderer vẫn cần policy riêng.
8. **Không cho plugin bên thứ ba tự do nhận capability** hay tự tạo bypass policy; inventory/kiểm tra compatibility trước deploy.

### Thiết kế lại ở backend và frontend

Backend:

```text
GET /documents/{id}/preview
  -> authenticate principal
  -> authorize documents.read với owner/tenant thực
  -> load document version được phép
  -> trả dữ liệu có cấu trúc hoặc rich HTML theo contract
  -> không đưa scriptUrl tùy ý từ tenant vào response
  -> cache theo document/tenant/version và quyền
```

Frontend:

```text
Nếu chỉ cần text:
  DOM textContent.

Nếu cần rich HTML:
  approved HTML sanitizer -> TrustedHTML policy -> sink
  + CSP Trusted Types enforcing khi browser hỗ trợ.

Nếu cần tiện ích JavaScript:
  feature enum -> approved static module
  + TrustedScriptURL policy hẹp (nếu sink/architecture cần).

Mọi trường hợp:
  kiểm tra CSP/reporting/browser compatibility
  kiểm tra output encoding, URL, owner/tenant và resource limits.
```

Có thể dùng code như sau cho phần HTML:

```javascript
// htmlPolicy ở đây đã triển khai với sanitizer nghiêm ngặt.
const preview = document.querySelector("#preview");
preview.innerHTML = htmlPolicy.createHTML(payload.previewHtml);

// Không nạp script theo payload.scriptUrl.
// Nếu cần module tương tác, chọn từ registry module của app.
```

### Ca kiểm thử tối thiểu

- User A không xem được document thật của B dù biết ID.
- HTML chỉ chứa text được render bằng `textContent`; rich HTML đi qua sanitizer.
- String HTML raw bị từ chối ở enforcing sink khi không có default policy.
- Sanitizer loại bỏ attribute/event handler và URL ngoài policy.
- Policy `quick-fix` không tồn tại hoặc không được CSP allowlist.
- Script URL ngoài danh sách không tạo được TrustedScriptURL.
- Không có raw-string fallback trên browser không hỗ trợ API.
- Editor/plugin và double-render không chèn HTML chưa sanitize.
- Cache/preview/output không lẫn tenant.
- Browser CSP violation telemetry và integration tests hoạt động đúng.

## 25. Ghi nhớ

**Trusted Types là rào chắn runtime tại những DOM injection sinks được trình duyệt hỗ trợ**, giúp buộc code có chủ đích chuyển string thành `TrustedHTML`, `TrustedScript` hoặc `TrustedScriptURL` thông qua policy. Nó **không tự sanitize** và **không tự quyết định quyền**.

Thứ tự ưu tiên là: **loại bỏ sink bằng text/DOM APIs** → nếu thật sự cần rich HTML, **sanitizer + policy hẹp** → **CSP `require-trusted-types-for 'script'` và `trusted-types`** để enforce trên browser hỗ trợ → kiểm thử/reporting/bảo trì. Không dùng policy passthrough, default policy “cho qua tất cả”, TrustedScript để eval input hay TrustedScriptURL từ URL tùy ý. Kết hợp output encoding phía server, URL/CSS validation, object/tenant authorization và test cả nguồn dữ liệu đã lưu từ trước để phòng chống DOM XSS một cách có hệ thống.

