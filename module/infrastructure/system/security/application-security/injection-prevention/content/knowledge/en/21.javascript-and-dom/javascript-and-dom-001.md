# innerHTML risk: rủi ro khi biến chuỗi không tin cậy thành cấu trúc DOM

> **Chương:** JavaScript và DOM  
> **Bài học:** innerHTML risk  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi. Nội dung bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; trọng tâm phòng vệ là tham số hóa, output encoding, kiểm thử và kiểm soát đúng ngữ cảnh.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao `Element.innerHTML` là một **HTML parsing sink** và có thể dẫn tới HTML injection hoặc DOM-based XSS.
2. Theo dõi nguồn dữ liệu từ URL, form, API, local storage, thông báo và công cụ khác tới DOM sink, kể cả trường hợp dữ liệu đã lưu từ trước.
3. Phân biệt `innerHTML`, `textContent`, `innerText`, `createElement`, `insertAdjacentHTML`, `outerHTML` và các APIs tiếp nhận HTML.
4. Chọn **text API** khi chỉ cần văn bản; khi bắt buộc có rich HTML, áp dụng sanitizer được duy trì với policy cụ thể.
5. Hiểu các giới hạn của HTML escaping, CSP, Trusted Types, URL validation, framework defaults và nguyên tắc least privilege.
6. Viết unit, integration và Playwright tests có oracle rõ: dữ liệu không biến thành element/attribute/side effect ngoài ý định.
7. Phòng ngừa những lỗi tái phát trong React/Vue/Angular, SSR + hydration, error panels, chat messages, markdown preview và các tác vụ nền.

## 1. Vì sao innerHTML là một ranh giới bảo mật?

JavaScript trong trình duyệt có thể sửa nội dung trang. Khi một chương trình gán:

```javascript
element.textContent = userValue;
```

trình duyệt đặt `userValue` thành **văn bản**. Ngược lại:

```javascript
element.innerHTML = userValue;
```

trình duyệt phân tích `userValue` như **một HTML fragment**, tạo hoặc thay thế các node con của `element`.

Đây là điểm khác biệt cốt lõi:

- `textContent`: dữ liệu là text, không được phân tích như HTML markup.
- `innerHTML`: dữ liệu là HTML source, có thể tạo elements và attributes.
- `innerHTML` không phải hàm "escape HTML để hiển thị đẹp"; nó là một API yêu cầu **parse và cập nhật cấu trúc DOM**.

Nếu dữ liệu đến từ request, URL, database, queue, phản hồi API, nội dung người dùng hoặc nguồn không được tin cậy, việc dùng `innerHTML` có thể chuyển một **giá trị dữ liệu** thành **chỉ thị cấu trúc giao diện**. Trong một số ngữ cảnh, nó có thể dẫn đến **DOM-based Cross-Site Scripting (DOM XSS)**.

**Điểm cần nhớ:** `innerHTML` tự nó không phải lỗ hổng. Lỗ hổng xuất hiện khi **HTML source không đáng tin** được parse mà không có chính sách bảo vệ phù hợp với chức năng.

## 2. Trust boundary: source → transformation → innerHTML sink

```text
Nguồn không tin cậy
  URL / location.hash / postMessage
  API JSON / DB / queue / import
  search keyword / chat message / Markdown
                  |
                  v
         Frontend component/state
                  |
         decode / concatenate /
         format / template literal
                  |
                  v
       +----------+-----------+
       |                      |
       v                      v
  textContent           innerHTML
  createTextNode        insertAdjacentHTML
  safe interpolation    outerHTML / srcdoc
       |                      |
       v                      v
  Văn bản DOM            HTML fragment parser
       |                      |
       |             +--------+---------+
       |             |                  |
       |             v                  v
       |        Markup nodes      Event/URL-related
       |        xuất hiện         behaviors có thể chạy
       |             |                  |
       +-------------+------------------+
                     |
                     v
              Browser UI / quyền phiên
```

Có ít nhất bốn điểm cần kiểm tra:

1. **Source:** ai có thể ảnh hưởng giá trị?
2. **Transformation:** giá trị bị decode, nối string, parse Markdown hoặc nhận qua API thế nào?
3. **Sink:** chính xác API nào khiến browser parse HTML? Trong element/attribute/URL/JS context nào?
4. **Authority:** nếu markup không mong muốn xuất hiện, trang có quyền đọc dữ liệu nào, gửi request nào và thao tác với người dùng nào?

Một giá trị có tên `safeHtml` không có nghĩa nó đáng tin. Mức tin cậy đến từ **đường tạo dữ liệu, policy và enforcement**, không đến từ tên biến.

## 3. Ví dụ tối giản: dữ liệu tìm kiếm trở thành HTML

Một trang có vùng kết quả:

```html
<div id="search-heading"></div>
```

Mã JavaScript không an toàn:

```javascript
const q = new URLSearchParams(location.search).get("q") ?? "";
const heading = document.getElementById("search-heading");

heading.innerHTML = "Bạn đang tìm: " + q;
```

Ở đây, input từ `location.search` được đưa vào `innerHTML`. Nếu người dùng nhập:

```text
<b>laptop</b>
```

thì browser có thể tạo một element `<b>` trong vùng heading. Đó là **HTML injection signal**: text đã được nâng thành markup.

Tạo được thẻ `b` **chưa đủ chứng minh JavaScript đã chạy**. Tuy vậy, việc browser tạo node/attribute ngoài ý định cho thấy **ranh giới parser đã bị vượt**; với HTML có nội dung hoạt động, một số tổ hợp phần tử, sự kiện và URL có thể gây hậu quả nghiêm trọng hơn.

Cách sửa khi chỉ cần hiện từ khóa:

```javascript
const q = new URLSearchParams(location.search).get("q") ?? "";
const heading = document.getElementById("search-heading");

heading.textContent = "Bạn đang tìm: " + q;
```

Đây là thay đổi **loại sink**, không phải blacklist chuỗi `<b>`. Dữ liệu chứa dấu nháy, dấu `<`, `&` hoặc tiếng Việt vẫn hiển thị như text mà không tạo node HTML.

## 4. innerHTML làm gì khi được gán một chuỗi?

Xét:

```javascript
const box = document.createElement("div");
box.innerHTML = "<strong>Hello</strong>";
```

Browser sẽ phân tích fragment rồi tạo một phần tử `strong` có text con `Hello`. Khi gán giá trị mới, các descendants cũ của `box` được thay thế theo ngữ nghĩa của setter.

Một số hệ quả:

- Chuỗi được parse theo **HTML fragment parsing algorithm** với context của element đích.
- Tags và attributes được nhận diện là cú pháp, không chỉ ký tự trang trí.
- Browser có thể sửa cấu trúc markup không hợp lệ thành DOM khác với text đầu vào.
- Những event listeners/state gắn trực tiếp với descendants cũ có thể mất khi thay nội dung.
- Việc dựng lại một subtree lớn có chi phí hiệu năng, có thể ảnh hưởng focus, selection và accessibility.
- Một số phần tử/tính năng có **hành vi phụ** khi được thêm vào DOM hoặc khi user tương tác.

**Không nên khẳng định mọi thẻ `<script>` chèn bằng `innerHTML` sẽ tự chạy.** Trong các trình duyệt hiện đại, script elements tạo trực tiếp qua setter này thường không được thực thi theo cách script parser thông thường chạy. Tuy nhiên, đó **không phải bằng chứng innerHTML an toàn**: event handlers, URL-bearing elements, embedded content, logic ứng dụng xử lý nodes về sau hoặc các sink khác vẫn có thể dẫn tới XSS/side effects.

Rủi ro nằm ở việc **đưa HTML source ngoài kiểm soát vào một parser có capability**, không phụ thuộc duy nhất vào thẻ `script`.

## 5. Phân biệt HTML injection và DOM XSS

**HTML injection** là khi dữ liệu tạo ra markup ngoài ý định. **DOM XSS** là khi thao tác DOM trên dữ liệu không tin cậy dẫn đến thực thi JavaScript không mong muốn trong ngữ cảnh trình duyệt.

Ví dụ tạo thêm một phần tử in đậm:

```text
Input: <b>probe</b>
Observed DOM: có node <b> nằm trong container
```

Đây là bằng chứng mất ranh giới **text → markup** nhưng chưa chứng minh script execution.

Một hệ thống có thể bị:

- **UI redressing:** chèn phần tử, nội dung hoặc liên kết làm lệch giao diện.
- **Phishing in-origin:** hiển thị biểu mẫu hoặc lời nhắc giả.
- **DOM XSS:** tạo cấu trúc kích hoạt mã JavaScript, tùy browser, CSP và dữ liệu.
- **DOM clobbering:** thay đổi DOM structure khiến code truy cập thuộc tính/biến theo giả định sai.
- **Resource abuse:** chèn quá nhiều nodes, hình ảnh hoặc subresources.
- **Secondary injection:** serialized DOM/string được đưa qua một interpreter khác sau này.

Phân loại chính xác ảnh hưởng đến test oracle và mức rủi ro. Không dùng một marker HTML đơn giản để kết luận chắc chắn "đã thực thi JavaScript".

## 6. Reflected, stored và DOM-based XSS có thể giao nhau

| Cách phân loại | Dữ liệu đi từ đâu? | innerHTML tham gia thế nào? |
|---|---|---|
| **Reflected XSS** | Request hiện tại → response hiện tại | Server có thể phản chiếu dữ liệu vào HTML; client có thể còn parse lại |
| **Stored XSS** | Dữ liệu lưu DB/cache → render về sau | Chat/comment/profile được lấy qua API rồi gán innerHTML |
| **DOM-based XSS** | JavaScript client đọc source → DOM sink | innerHTML là một trong các sink tiêu biểu |
| **HTML injection** | Dữ liệu → HTML parser | Có thể tạo markup ngoài ý định mà chưa có script execution |

Ví dụ, một ứng dụng lưu bình luận vào database bằng prepared statement — an toàn trước SQL injection — nhưng khi người khác tải bình luận, frontend chạy:

```javascript
commentBox.innerHTML = apiResponse.comment;
```

Đây có thể là **stored, DOM-based XSS**: "stored" mô tả nơi payload tồn tại qua thời gian, "DOM-based" mô tả nơi unsafe interpretation xảy ra.

**Không có một nhãn duy nhất nào thay việc phân tích luồng dữ liệu.** Mỗi lần dữ liệu đi vào browser parser là một ranh giới cần kiểm tra.

## 7. Khi chỉ cần text, dùng textContent

Mẫu ưu tiên:

```javascript
const label = document.getElementById("customer-name");
label.textContent = customer.displayName;
```

Đặc điểm:

1. Không parse HTML tags từ dữ liệu.
2. Không tạo event-handler attributes hoặc URL-bearing elements từ text.
3. Hỗ trợ ký tự đặc biệt, Unicode và chuỗi giống HTML.
4. Không cần escape HTML thủ công trước khi gọi setter.
5. Phù hợp với tên người dùng, kết quả tìm kiếm, trạng thái, lỗi validation và hầu hết thông báo.

Nếu code làm:

```javascript
label.textContent = "&lt;b&gt;demo&lt;/b&gt;";
```

thì người dùng có thể thấy **chuỗi entity** `&lt;b&gt;...` như văn bản, thay vì dấu `<`. Đó là hậu quả của việc escape quá sớm rồi đặt vào **text sink**, không phải lý do chuyển sang `innerHTML`.

**Lưu dữ liệu ở dạng dữ liệu** và chọn API hiển thị theo context; đừng dùng HTML string làm format trung gian cho mọi UI.

## 8. textContent khác innerText như thế nào?

Cả `textContent` và `innerText` đều có thể được dùng để đặt text thay vì HTML markup, nhưng chúng **không hoàn toàn giống nhau**.

| Thuộc tính | `textContent` | `innerText` |
|---|---|---|
| Khi set chuỗi | Tạo/thay text content, không parse HTML | Đặt văn bản, không parse thành HTML markup |
| Khi read | Nội dung text của descendants theo DOM | Hướng tới văn bản được render và CSS layout |
| Phụ thuộc style/layout | Ít hơn | Có thể chịu ảnh hưởng bởi CSS và layout |
| Mục đích phù hợp | Cập nhật text từ dữ liệu | Lấy/đặt visible text khi cần semantics đó |
| Đề xuất khi chỉ hiển thị text | **Ưu tiên** | Dùng khi cần xử lý visible text |

Không dùng `innerText` thay `textContent` chỉ vì nghĩ nó có "security mode" mạnh hơn. Về mục tiêu không parse HTML khi **gán text**, cả hai phù hợp; `textContent` thường đơn giản, dễ dự đoán và thuận tiện cho logic DOM.

`innerText` khi đọc có thể cần layout và làm chậm thao tác trên DOM lớn. Đây là vấn đề hiệu năng/ngữ nghĩa, không phải bằng chứng XSS riêng.

## 9. Dựng markup có cấu trúc bằng createElement

Khi UI cần HTML như `<strong>` hoặc `<a>` nhưng dữ liệu không được trở thành template source, hãy dựng **cấu trúc bằng API DOM**.

Ví dụ hiển thị tên người dùng in đậm:

```javascript
function renderGreeting(container, displayName) {
  if (typeof displayName !== "string" ||
      displayName.length > 120) {
    throw new Error("Invalid display name");
  }

  const p = document.createElement("p");
  const strong = document.createElement("strong");

  strong.textContent = displayName;

  p.append(
    document.createTextNode("Xin chào "),
    strong
  );

  container.replaceChildren(p);
}
```

Ở đây:

- Các element `p` và `strong` do code đáng tin định nghĩa.
- `displayName` chỉ có thể đi vào text node.
- Không có phép ghép HTML string từ input.
- `replaceChildren` giúp thay nội dung container bằng nodes cụ thể.
- Kiểm tra độ dài là yêu cầu nghiệp vụ/giới hạn tài nguyên, không phải thay thế cho text API.

Đối với danh sách item, cũng có thể tạo `li` bằng `document.createElement("li")` và gán `textContent` rồi append. Nên tránh tự tạo HTML template string chỉ vì cần một vài tag cố định.

## 10. replaceChildren và document fragments

Một cách tạo list an toàn:

```javascript
function renderResults(listElement, results) {
  if (!Array.isArray(results) || results.length > 100) {
    throw new Error("Invalid results");
  }

  const fragment = document.createDocumentFragment();

  for (const result of results) {
    if (!result || typeof result.title !== "string") {
      throw new Error("Invalid result");
    }

    const li = document.createElement("li");
    li.textContent = result.title;
    fragment.append(li);
  }

  listElement.replaceChildren(fragment);
}
```

`DocumentFragment` chỉ là container tạm cho nodes; việc dùng nó không tự làm HTML an toàn. Điều bảo vệ trong ví dụ là **không parse raw HTML từ `result.title`**.

Nếu dữ liệu cần link, tạo element `a`, set label bằng `textContent` và **kiểm tra URL riêng**. Một URL được đặt thành attribute/property vẫn có semantics điều hướng và có thể cần allowlist, ngay cả khi không dùng `innerHTML`.

## 11. Gắn đường dẫn và URL: textContent không giải quyết URL policy

Ví dụ thiếu kiểm soát:

```javascript
const a = document.createElement("a");
a.textContent = "Xem chi tiết";
a.href = userProvidedUrl;
```

Không có HTML parser injection ở `textContent`, nhưng `href` có thể dẫn tới scheme/đích không nằm trong policy. URL validation vẫn quan trọng.

Nếu chức năng chỉ dẫn tới trang sản phẩm nội bộ:

```javascript
function productPath(productId) {
  if (typeof productId !== "string" ||
      !/^[0-9]{1,12}$/.test(productId)) {
    throw new Error("Invalid product ID");
  }

  return "/products/" + encodeURIComponent(productId);
}

const link = document.createElement("a");
link.textContent = productNameFromApi;
link.href = productPath(productIdFromApi);
```

Trong ví dụ, cấu trúc URL do code chọn; input chỉ là **ID có kiểu**. Nếu cần link ngoài, dùng URL parser và allowlist protocol/host/path, kiểm soát redirect và cách mở tab mới.

**Đừng nhầm "không dùng innerHTML" với "mọi DOM property đều an toàn cho raw user input".** Mỗi property cũng có ngữ nghĩa riêng.

## 12. HTML attribute: setAttribute không phải sanitizer

`setAttribute(name, value)` không parse một HTML fragment như `innerHTML`, nhưng một số **tên attribute/giá trị** có nghĩa thực thi hoặc điều hướng.

Ví dụ:

```javascript
const input = document.createElement("input");
input.setAttribute("value", userText);
```

Trong ngữ cảnh phù hợp, giá trị được lưu như một attribute string; ký tự dấu nháy không "đóng" attribute như trong HTML source được nối raw.

Nhưng không cho dữ liệu ngoài tự chọn:

```javascript
// Nguy hiểm về thiết kế: thuộc tính do input điều khiển.
element.setAttribute(requestedAttribute, requestedValue);
```

Client có thể chọn tên event-handler attribute, URL-bearing attribute hoặc thuộc tính khác gây side effects. Thay bằng **mapping được định nghĩa trước**:

```javascript
const ALLOWED_FIELDS = new Map([
  ["hint", "title"],
  ["label", "aria-label"]
]);

function setSafeTextAttribute(element, field, value) {
  const attr = ALLOWED_FIELDS.get(field);

  if (!attr || typeof value !== "string") {
    throw new Error("Unsupported attribute");
  }

  element.setAttribute(attr, value);
}
```

Phương pháp này hợp lý cho **một tập attributes text cụ thể**, không áp dụng mặc định cho `href`, `src`, `style` hoặc các properties có grammar/capability khác.

## 13. URL, style và event handlers là những sink khác

Một bản review DOM cần nhìn rộng hơn `innerHTML`:

| Sink/cách dùng | Rủi ro | Hướng phòng vệ |
|---|---|---|
| `element.innerHTML = value` | HTML fragment parsing | `textContent` nếu chỉ cần text; sanitize nếu cần rich HTML |
| `element.outerHTML = value` | Parse và thay chính element | Tránh raw HTML, tạo DOM nodes an toàn |
| `element.insertAdjacentHTML(..., value)` | Parse fragment ở vị trí xác định | DOM construction hoặc TrustedHTML/sanitizer |
| `document.write(value)` | Ghi vào HTML parser stream | Tránh dùng với input ngoài |
| `iframe.srcdoc = value` | Tạo nội dung tài liệu HTML riêng | Tránh dữ liệu ngoài hoặc sandbox/policy rất chặt |
| `element.href/src = value` | URL protocol/resource behavior | URL allowlist + kiểm tra quyền, nguồn |
| `element.style.cssText = value` | Parse CSS declaration list | Map từng property từ enum/typed values |
| `eval(value)`, `new Function(value)` | JavaScript source parsing | Không chạy raw code; DSL/operation allowlist |
| `setTimeout(valueAsString, ...)` | Một số cách gọi có thể xem string như code | Truyền function callback, không truyền code string |

Không phải các sink này có cùng hậu quả hoặc đều thực thi script. Điều chung là **dữ liệu đi vào ngôn ngữ/API có quyền**, cần chính sách đúng ngữ cảnh.

Việc thay mọi `innerHTML` bằng `setAttribute` không giải quyết được vấn đề nếu tiếp tục cho input quyết định một attribute có capability mạnh.

## 14. innerHTML và HTML event attributes

HTML fragment có thể chứa các attributes được browser nhận diện là event handlers. Nếu developer để raw HTML từ user tạo những attributes đó, các hành vi liên quan event có thể phát sinh trong phiên của người dùng.

Đối với kiểm thử an toàn, không cần tạo event handler có tác động thật để chứng minh ranh giới bị mất. Có thể dùng marker vô hại:

```html
<b data-probe="marker">Hello</b>
```

Nếu vùng UI chỉ cần text nhưng DOM xuất hiện `b[data-probe]`, đó là bằng chứng **markup ngoài ý định đã được tạo**. Sau đó kiểm tra source, policy và khả năng khai thác trong môi trường được cấp phép nếu cần.

**Không dùng blacklist `onerror`, `onclick` hay tên vài tags làm biện pháp chính.** Browser HTML parser, SVG/MathML, URL attributes và các behavior khác phức tạp hơn một regex ký tự.

## 15. Vì sao thẻ script không chạy không đồng nghĩa an toàn?

Một hiểu nhầm: "Đã thử chèn `<script>` qua `innerHTML` mà không chạy, nên không có XSS".

Kết luận này không đúng vì:

- Script elements chèn bằng `innerHTML` có quy tắc riêng; không thể dùng chúng làm probe duy nhất.
- Một số markup có thể gây sự kiện hoặc tải tài nguyên mà không cần thẻ script hoạt động.
- Ứng dụng có thể **di chuyển, serialize, compile hoặc thực thi lại** nội dung theo cách khác.
- Những sink gần kề như `document.write`, `iframe.srcdoc` hoặc dynamic script creation có behavior khác.
- Một HTML injection không thực thi JS vẫn có thể gây UI deception/phishing hoặc phá cấu trúc DOM.
- Browser policies như CSP có thể chặn một thử nghiệm nhưng bug ở source/sink vẫn tồn tại.

**Test oracle cần là "dữ liệu có tạo ra cấu trúc/hành vi ngoài contract không?"**, không đơn giản là "alert có bật không?".

## 16. Khi bắt buộc hiển thị rich HTML

Một số tính năng thật sự cần markdown preview, mô tả có định dạng, email HTML hoặc CMS. Ở đây, chuyển hết sang `textContent` có thể không đáp ứng sản phẩm.

Cần một **rich HTML policy**:

1. Những tags nào được cho phép? Ví dụ `p`, `b`, `i`, `ul`, `li`, `a`.
2. Những attributes nào được giữ? Ví dụ `href` trong một số link, `title`.
3. Protocol/hostname nào được cho phép cho URLs?
4. Có cho ảnh ngoài, iframe, SVG, custom elements hoặc styles hay không?
5. Output sẽ được đưa vào HTML DOM, email client, PDF converter hay môi trường khác?
6. Sanitizer nào được duy trì và cập nhật?
7. Sau khi sanitize, có code nào **biến đổi lại** HTML hoặc nhúng vào sink mới không?
8. Có quota cho độ dài, số nodes, recursion, image/resource loading không?

Mô hình nên là:

```text
Untrusted rich text
      |
      v
Parse bằng thư viện đáng tin, policy hữu hạn
      |
      v
Sanitize tags/attributes/URLs
      |
      v
Trusted HTML representation
      |
      v
HTML insertion sink
```

**Sanitize có chủ đích** phù hợp hơn một regex tự loại `<script>`. Với text bình thường, không cần pipeline này: `textContent` đơn giản hơn và giảm bề mặt lỗi.

## 17. DOMPurify: ví dụ sanitize HTML có kiểm soát

DOMPurify là một thư viện sanitization phổ biến cho HTML/SVG/MathML trong những môi trường được hỗ trợ. Ví dụ ở browser với thư viện đã được nạp và pin version:

```javascript
function renderRichDescription(container, rawHtml) {
  if (typeof rawHtml !== "string" ||
      rawHtml.length > 20_000) {
    throw new Error("Invalid description");
  }

  const sanitized = DOMPurify.sanitize(rawHtml, {
    ALLOWED_TAGS: ["p", "b", "strong", "i", "em", "ul", "li", "a"],
    ALLOWED_ATTR: ["href", "title"],
    ALLOW_DATA_ATTR: false
  });

  container.innerHTML = sanitized;
}
```

Ví dụ này minh họa **ý tưởng sanitize theo allowlist** cho một ứng dụng chưa bật Trusted Types enforcement. Khi dùng thực tế:

- Xác minh API/config/version của DOMPurify và browser/DOM implementation.
- Xác minh chính sách URL scheme/protocol phù hợp (sanitizer thường có logic protocol, nhưng yêu cầu sản phẩm có thể chặt hơn).
- Không dùng những plugin/transform làm nội dung **mất tính đã sanitize** sau đó.
- Kiểm thử những tags/attributes bị cấm, encoding và malformed HTML.
- Hạn chế chiều dài trước render và kích thước DOM.
- Không suy rằng sanitizer đủ xử lý **CSS, JavaScript, URL, JSON hoặc shell contexts**.

Nếu CSP bật Trusted Types, gán một **string đã sanitize** trực tiếp vào `innerHTML` có thể bị chặn. Khi đó cần sử dụng `TrustedHTML` hoặc policy tích hợp, không tắt enforcement để né lỗi.

## 18. Trusted Types: bảo vệ thêm tại DOM injection sinks

**Trusted Types** là một cơ chế web cho phép browser hạn chế việc truyền raw string tới một số DOM sinks có thể thực thi/parse nội dung. Trong những trình duyệt hỗ trợ và khi enforcement được bật, `innerHTML` thường yêu cầu một giá trị **TrustedHTML** thay vì string thông thường.

Ví dụ header CSP:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-sanitize
```

Một ứng dụng có thể tạo policy minh họa:

```javascript
const policy = window.trustedTypes?.createPolicy(
  "app-sanitize",
  {
    createHTML(input) {
      return DOMPurify.sanitize(input, {
        RETURN_TRUSTED_TYPE: false,
        ALLOWED_TAGS: ["p", "strong", "em", "a"],
        ALLOWED_ATTR: ["href"]
      });
    }
  }
);

function renderApprovedHtml(node, rawHtml) {
  if (typeof rawHtml !== "string" || rawHtml.length > 20_000) {
    throw new Error("Invalid HTML input");
  }

  if (!policy) {
    throw new Error("Trusted Types are required");
  }

  node.innerHTML = policy.createHTML(rawHtml);
}
```

Điểm quan trọng:

- `createPolicy` chỉ nên có ở một module được review, không phải nơi mọi component tự tạo policy.
- Với DOMPurify nằm **bên trong `createHTML`**, trả **string sanitized** bằng `RETURN_TRUSTED_TYPE: false`; chính Trusted Types policy tạo `TrustedHTML`.
- `policy.createHTML` không làm dữ liệu an toàn nếu callback trả nguyên input.
- `window.trustedTypes` không được hỗ trợ ở mọi browser/version; **fail closed hoặc có chiến lược thay thế an toàn theo threat model**, không âm thầm bỏ sanitize.
- CSP header phải được triển khai/kiểm thử trên browser thật; `Report-Only` hữu ích cho quá trình rollout.
- Trusted Types không bảo vệ mọi đường HTML rendering, không sửa server-side HTML injection và không thay kiểm tra URL/authorization.

Nếu sản phẩm dùng DOMPurify trực tiếp và API hỗ trợ, `RETURN_TRUSTED_TYPE: true` có thể trả `TrustedHTML` khi môi trường hỗ trợ; phải kiểm tra theo runtime/version và không nhầm lẫn với cơ chế tạo policy ở ví dụ trên.

## 19. CSP có thể giảm rủi ro nhưng không sửa innerHTML

Content Security Policy (CSP) có thể hạn chế nguồn script, inline code và các tài nguyên. Ví dụ policy chỉ mang tính minh họa:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
```

Policy production phải được thiết kế theo nguồn script, nonce/hash, style, frame, connect endpoints và những chức năng thực tế; một header rút gọn có thể làm ứng dụng ngừng hoạt động hoặc còn thiếu bảo vệ.

Với innerHTML:

- CSP có thể chặn một số hình thức thực thi script.
- CSP không bảo đảm HTML ngoài ý định không làm thay giao diện.
- Một link, form hoặc resource được cho phép vẫn có thể tạo hậu quả ngoài contract.
- Một thay đổi cấu hình CSP trong tương lai có thể làm lỗi tiềm ẩn dễ khai thác hơn.
- **Fix chính là bỏ raw HTML sink hoặc sanitize** chứ không chỉ bổ sung CSP.
- Không dùng `'unsafe-inline'` để chữa một lỗi do component dựa vào inline script nếu không thực sự cần.

CSP và Trusted Types là hai lớp có thể kết hợp, nhưng đều phải được **kiểm thử enforcement** thay vì chỉ thấy chuỗi header trong source.

## 20. Một API an toàn không được tự chuyển text thành HTML

Có những wrapper nhìn vô hại:

```javascript
function showMessage(container, message) {
  container.innerHTML = message;
}
```

Sau một thời gian, nhiều caller truyền dữ liệu vào `showMessage` từ nguồn khác nhau. Để giảm rủi ro, nên tách API rõ:

```javascript
function showText(container, message) {
  if (typeof message !== "string") {
    throw new TypeError("Message must be text");
  }

  container.textContent = message;
}

// Chỉ dùng cho trusted HTML đã qua policy riêng,
// không nhận arbitrary string từ request/API.
function showApprovedHtml(container, approvedHtml) {
  container.innerHTML = approvedHtml;
}
```

Tuy nhiên, **đặt tên `approvedHtml` chưa tạo security boundary**. Trong ứng dụng có Trusted Types, helper thứ hai nên nhận `TrustedHTML` do policy được quản lý tạo, không phải string tùy ý; tại runtime không hỗ trợ cần áp sanitizer/kiểu dữ liệu riêng.

Một cách thiết kế API tốt là **mặc định text**, còn HTML insertion phải là hành động được chỉ rõ, review và hạn chế nơi dùng.

## 21. setHTML và setHTMLUnsafe: cần hiểu khả năng browser

Một số trình duyệt hiện đại cung cấp các API mới hơn như `Element.setHTML()` hoặc `setHTMLUnsafe()` tùy tính năng/phiên bản.

Điều cần hiểu:

- `setHTML()` được thiết kế cho việc chèn HTML với cơ chế sanitization an toàn hơn theo giao diện được hỗ trợ, nhưng **availability và policy** cần được xác minh trên browser được hỗ trợ.
- `setHTMLUnsafe()` là API có thể parse HTML có ít bảo vệ hơn, nên không phải lựa chọn mặc định cho dữ liệu chưa tin cậy.
- Không áp đặt một API mới khi ứng dụng còn hỗ trợ browser thiếu nó.
- Không tự suy `setHTMLUnsafe` an toàn chỉ vì tên có `setHTML` và có thể kết hợp sanitizer; phải hiểu option/sanitizer cụ thể.
- Khi có hỗ trợ, kiểm thử với cùng bộ fixture tags/attributes/URL và policy như DOMPurify/Trusted Types.

Đối với codebase cross-browser, lựa chọn bền vững vẫn là **textContent cho text** và **sanitizer được kiểm chứng + chính sách insertion** khi cần rich HTML.

## 22. Những API họ hàng của innerHTML cũng cần inventory

Khi tìm sink nguy hiểm trong code review, ngoài `innerHTML` hãy xem:

```text
outerHTML
insertAdjacentHTML
document.write
document.writeln
Range.createContextualFragment
DOMParser.parseFromString(..., "text/html")
iframe.srcdoc
jQuery.html(...)
dangerouslySetInnerHTML
v-html
[innerHTML]
```

Không phải tất cả API này đều dẫn tới script execution ngay khi gọi. Ví dụ `DOMParser.parseFromString` có thể tạo một document riêng mà nhiều script không tự chạy trong lúc parse, nhưng **khi nodes được đưa vào DOM thật hoặc xử lý tiếp**, risk phải được đánh giá theo đích cuối.

Quy trình review:

1. Xác định input của API là **source HTML** hay text/data.
2. Xác định DOM context và các biến đổi kế tiếp.
3. Xem có sanitizer/TrustedHTML và policy phù hợp không.
4. Kiểm tra những nodes/attributes/resource loading sau khi parse.
5. Không coi một kết quả parser "inert" là an toàn mãi mãi nếu nội dung được **kích hoạt ở bước sau**.

## 23. React: interpolation an toàn, escape hatch phải review

React thường render string như text qua JSX interpolation:

```jsx
function SearchTitle({ query }) {
  return <h1>Kết quả cho: {query}</h1>;
}
```

Ở đây `query` không được parse thành HTML source trong text interpolation thông thường.

Một escape hatch:

```jsx
function DangerousTitle({ query }) {
  return (
    <h1 dangerouslySetInnerHTML={{ __html: query }} />
  );
}
```

`dangerouslySetInnerHTML` chủ động chèn HTML và có rủi ro tương tự `innerHTML` nếu `query` không đáng tin.

Lựa chọn:

- Với text, dùng JSX interpolation.
- Với rich HTML, dùng sanitizer/policy và component chuyên trách.
- Không truyền object chứa toàn bộ props từ request vào một element mà không allowlist tên props, đặc biệt URL/HTML-related props.
- Kiểm tra các thư viện markdown/highlighter/editor sau khi chúng tạo HTML.
- Không xem việc dùng React là chứng minh mọi DOM manipulation trong ứng dụng an toàn.

Nếu một component React gọi `ref.current.innerHTML` trực tiếp trong effect, nó đang **bỏ qua ranh giới escaping thông thường** của JSX cho phần đó.

## 24. Vue: v-html không giống v-text

Vue thường dùng interpolation an toàn:

```vue
<template>
  <p>{{ message }}</p>
</template>
```

Hoặc:

```vue
<template>
  <p v-text="message"></p>
</template>
```

Những đường này phù hợp cho **text data**. Ngược lại:

```vue
<template>
  <div v-html="message"></div>
</template>
```

`v-html` yêu cầu browser render message như HTML. Nếu `message` đến từ người dùng/API chưa được sanitize, rủi ro HTML injection/XSS xuất hiện.

Kiểm thử cần xét:

- Component nào dùng `v-html`?
- Dữ liệu đến từ request, DB, CMS, translator hay plugin?
- Có dùng sanitizer được duy trì với policy không?
- Rich HTML có tạo link/ảnh/iframe/attributes ngoài yêu cầu không?
- Có kết hợp server rendering và hydration khiến một dữ liệu được xử lý theo hai đường khác nhau không?

Không nên bỏ `v-html` ở chức năng rich text có nhu cầu thật mà không thay bằng một pipeline sanitizer/render phù hợp; phải thiết kế theo hợp đồng sản phẩm.

## 25. Angular: [innerHTML], DomSanitizer và bypass APIs

Angular có cơ chế xử lý các template bindings với những security contexts khác nhau. Ví dụ:

```html
<p>{{ message }}</p>
```

Interpolation bình thường dành cho text; còn:

```html
<div [innerHTML]="richHtml"></div>
```

đưa dữ liệu vào **HTML context**. Angular có sanitizer mặc định cho một số bindings, nhưng độ an toàn thực tế tùy Angular version, dữ liệu và cách ứng dụng dùng các APIs.

Đặc biệt cần review:

```typescript
// Cần cảnh giác: gọi bypassSecurityTrustHtml với raw input
// có thể bỏ qua lớp kiểm tra của framework.
const trusted = sanitizer.bypassSecurityTrustHtml(rawInput);
```

Không dùng bypass API chỉ để hiển thị một tag không xuất hiện đúng như mong muốn. Nếu rich HTML là yêu cầu, hãy có policy cụ thể và test integration với Angular/DOM.

**Một giá trị được framework đánh dấu trusted có thể là một capability mạnh**, vì thế chỉ code đáng tin mới được tạo nó sau validation/sanitization thích hợp.

## 26. Markdown preview: hai parser liên tiếp

Một trình xem Markdown thường làm:

```text
Markdown source
      |
      v
Markdown parser
      |
      v
HTML output string
      |
      v
innerHTML
      |
      v
Browser HTML parser
```

Một số Markdown renderers cho phép raw HTML theo cấu hình; có renderer chỉ tạo HTML từ markdown syntax, nhưng output vẫn có tags/links/URLs cần policy.

Mẫu thiếu kiểm soát:

```javascript
preview.innerHTML = markdownRenderer.render(userMarkdown);
```

Không thể kết luận an toàn chỉ vì string đầu vào là Markdown. Cần:

- Xác định liệu raw HTML có được hỗ trợ/disabled không.
- Sanitize **HTML output** bằng thư viện phù hợp nếu nguồn không tin cậy.
- Kiểm soát links/images URL protocols và remote content.
- Giới hạn lượng text, số nodes và tài nguyên.
- Không tin raw HTML từ plugins, syntax highlighters hoặc custom render rules.
- Kiểm thử output cuối trong browser, không chỉ trước khi chuyển Markdown.

Nếu sản phẩm chỉ cần plain text, không cần chạy Markdown parser và không cần `innerHTML`.

## 27. Chat messages và các đoạn nội dung "đã được kiểm duyệt"

Một ứng dụng chat hiển thị message từ API:

```javascript
messages.forEach((message) => {
  const node = document.createElement("div");
  node.className = "chat-message";
  node.innerHTML = message.text;
  messagesPanel.append(node);
});
```

Đây là một mẫu nguy cơ **stored/DOM XSS** vì message có thể do người khác gửi. "Đã qua moderation" không tự có nghĩa HTML an toàn; bộ lọc nội dung thường đánh giá chính sách nội dung, không phải toàn bộ HTML parser grammar.

Sửa cho text-only messages:

```javascript
messages.forEach((message) => {
  if (!message || typeof message.text !== "string") {
    return;
  }

  const node = document.createElement("div");
  node.className = "chat-message";
  node.textContent = message.text;
  messagesPanel.append(node);
});
```

Nếu hỗ trợ rich message, phải có **message schema** hoặc Markdown/HTML sanitizer; không chuyển mọi message thành HTML tự do.

Tương tự, kết quả từ LLM hoặc tool không được tự động đánh dấu là safe HTML. Nội dung đó có thể chứa chỉ thị prompt injection **ở tầng AI** và HTML injection **ở browser sink**; hai lớp phải xử lý riêng.

## 28. SSR và hydration: dữ liệu có thể đi qua DOM hai lần

Với server-side rendering (SSR), HTML được tạo ở server rồi browser load. Sau đó client framework "hydrate" giao diện.

```text
HTTP request
     |
     v
Server template/SSR
     |
     v
HTML response
     |
     v
Browser HTML parser
     |
     v
Client hydration / effects
     |
     v
DOM cập nhật, có thể sử dụng innerHTML
```

Dữ liệu có thể an toàn ở bước SSR nhưng trở nên nguy hiểm nếu client code đọc nó từ URL/API rồi gán `innerHTML`.

Các ca cần test:

- HTML response ban đầu có encode dữ liệu đúng không?
- State được nhúng vào HTML có dùng serializer/escaping đúng script context không?
- Hydration có tái render bằng safe framework interpolation hay raw HTML?
- Một component có tự dùng `ref.current.innerHTML` hoặc third-party widget không?
- Error boundary/notification/toast có dùng `innerHTML` ngoài đường render chính không?
- Cùng một marker có tạo DOM khác trước và sau khi JavaScript chạy không?

Một browser test chỉ nhìn **final DOM** có thể bỏ sót lỗi ở response trước hydration; ngược lại, chỉ xem server HTML có thể bỏ sót DOM-based XSS ở client.

## 29. Không nhầm HTML escaping với JavaScript, URL hoặc CSS encoding

Nếu input được encode bằng HTML entities rồi đưa vào `textContent`, người dùng có thể thấy entity text thay vì ký tự mong muốn. Nếu input được encode bằng URL encoding rồi đưa vào `innerHTML`, browser vẫn có thể diễn giải markup sau khi decode ở bước khác.

Bảng lựa chọn:

| Sink cuối | Cách xử lý ưu tiên |
|---|---|
| Text node | `textContent`, `createTextNode`, framework interpolation |
| Rich HTML | Sanitizer theo HTML context + HTML insertion policy |
| HTML attribute được cố định | DOM property/setAttribute với tên attribute đáng tin; policy theo từng loại |
| URL `href/src` | Parse/validate URL scheme và đích; không chỉ HTML encode |
| CSS property | Enum/typed values và style property cụ thể; không raw cssText |
| JavaScript code | Không đưa dữ liệu thành source; dùng JSON data hoặc typed API |
| SQL/NoSQL/LDAP/XPath | Bind/query builder theo parser riêng, không HTML encoding |
| Tool/agent command | Schema/allowlist/authorization, không diễn giải output text như lệnh |

**Không có hàm `sanitizeEverything()` đúng cho mọi sink.** Việc dữ liệu đã đi qua một encoder không chứng minh nó an toàn ở parser khác.

## 30. DOM clobbering: markup injection có thể phá logic JS

Một dạng rủi ro không cần giải thích bằng thẻ `script` là **DOM clobbering**: các element/attributes được chèn có thể làm một số cách truy cập tên/ID trong DOM bị ảnh hưởng, nhất là code dựa trên named properties hoặc cấu trúc DOM không được kiểm tra.

Ví dụ ứng dụng thiết kế sai:

```javascript
// Cần review: cấu trúc DOM có thể bị nội dung ngoài làm thay đổi.
const target = document.forms.profile;
```

Nếu untrusted HTML được phép tạo forms/elements với tên/ID ảnh hưởng lookup, code có thể dùng nhầm object hoặc đi sai nhánh. Đây là một lớp **DOM integrity** riêng mà HTML sanitization và việc không chèn markup tùy ý giúp giảm rủi ro.

Phòng vệ:

- Không đưa arbitrary elements/ID/name từ input vào DOM nếu không cần.
- Sử dụng references được lấy bằng selector/context đáng tin và kiểm tra type.
- Hạn chế những tags/attributes có thể phá cấu trúc tài liệu trong rich HTML policy.
- Không dựa vào global named DOM properties như cơ chế lấy object ứng dụng.
- Review helpers xử lý form, URL, network và config lấy từ DOM có nguồn gốc không rõ.

## 31. Browser resource side effects và iframe/srcdoc

Tạo HTML có thể dẫn đến việc browser tải tài nguyên hoặc thay hành vi điều hướng theo chính sách. Ví dụ rich HTML có các element mang `src`/`href` có thể gây network activity hoặc tăng bề mặt privacy, ngay cả khi không có script execution.

`iframe.srcdoc` là sink đáng chú ý:

```javascript
// Không nên với raw HTML không tin cậy.
iframe.srcdoc = userHtml;
```

Iframe có HTML document riêng, và quyền/sandboxing phụ thuộc attributes, origin rules và browser behavior. Nếu sản phẩm buộc phải preview HTML:

- Dùng sandboxed iframe với cấu hình hẹp, tránh cấp quyền không cần.
- Không mặc định một sandbox attribute bất kỳ giải quyết mọi rủi ro.
- Tách origin khi threat model yêu cầu để hạn chế quyền phiên.
- Không cho preview truy cập secrets, data của tenant khác, internal APIs ngoài quyền.
- Kiểm soát Content Security Policy và URL/resource loading cho preview.
- Hạn chế kích thước, thời gian và số frames.

Đối với text input, không có lý do đưa dữ liệu vào `srcdoc`; hãy hiển thị bằng text API.

## 32. Least privilege và quyền phiên khi xảy ra DOM XSS

Một DOM XSS có thể chạy trong **origin** của ứng dụng và tương tác với DOM/API theo quyền của người dùng đang mở trang.

Các lớp giảm tác động:

- Server-side authorization cho từng API action/resource.
- Role và tenant scopes hẹp; không dựa vào việc nút UI bị ẩn.
- Dữ liệu tối thiểu trong page/API response.
- Cookie `HttpOnly`/`Secure`/`SameSite` theo policy.
- CSP và Trusted Types được cấu hình/kiểm thử phù hợp.
- CSRF protection và audit cho thao tác thay đổi trạng thái.
- Không expose token/secrets không cần thiết trong HTML/local storage.
- Monitoring bất thường và cách thu hồi phiên/credential nếu có sự cố.

**HttpOnly không chặn hoàn toàn XSS.** Một script chạy cùng origin có thể gọi các APIs mà browser tự gửi cookie phù hợp, dù không đọc trực tiếp cookie đó. Authorization và resource scoping vẫn quan trọng.

**Không nhầm "đã tắt network ở worker" với bảo vệ browser.** Mô hình quyền ở một trình duyệt đã đăng nhập khác với container runner hoặc server-side process.

## 33. Unit test: textContent giữ giá trị như dữ liệu

Một bộ unit test ở môi trường DOM giả lập có thể assert **không có node markup** được tạo từ input.

Ví dụ theo cú pháp Jest và môi trường test có DOM:

```javascript
function showSearchQuery(container, query) {
  if (typeof query !== "string" || query.length > 200) {
    throw new Error("Invalid search query");
  }

  container.textContent = query;
}

test("markup-looking input stays text", () => {
  const container = document.createElement("div");
  const input = '<b data-probe="x">hello</b>';

  showSearchQuery(container, input);

  expect(container.textContent).toBe(input);
  expect(container.querySelector("b")).toBeNull();
  expect(container.childElementCount).toBe(0);
});

test("unicode and punctuation are preserved", () => {
  const container = document.createElement("div");
  const input = "Đà Nẵng & O'Reilly";

  showSearchQuery(container, input);

  expect(container.textContent).toBe(input);
});

test("wrong type is rejected", () => {
  expect(() => showSearchQuery(
    document.createElement("div"),
    { html: "<b>unexpected</b>" }
  )).toThrow();
});
```

Điều test chứng minh: helper được kiểm tra đặt chuỗi vào **text node**. Để kết luận end-to-end, cần thêm integration/browser tests cho **đường đi thực tế** từ URL/API đến component.

## 34. Integration test: kiểm tra đường API → DOM

Một ứng dụng có endpoint trả JSON:

```json
{
  "message": "<b data-probe='x'>hello</b>"
}
```

Client xử lý:

```javascript
async function showApiMessage(container, url) {
  const response = await fetch(url, {
    credentials: "same-origin"
  });

  if (!response.ok) {
    throw new Error("Message request failed");
  }

  const payload = await response.json();

  if (!payload || typeof payload.message !== "string") {
    throw new Error("Invalid message response");
  }

  container.textContent = payload.message;
}
```

Test tích hợp cần assert:

1. API có đúng `Content-Type: application/json` và schema?
2. Giá trị text có được giữ đúng qua JSON decoding?
3. Client code thật có gọi `textContent` hay một helper khác chuyển nó qua `innerHTML`?
4. DOM cuối không có elements/attributes do payload tự tạo.
5. Không có network/resource side effects ngoài những request hợp lệ.
6. Dữ liệu ngoài tenant có bị API từ chối trước render không?
7. Error UI có dùng safe text rendering cho thông báo lỗi không?

**Không chỉ unit test JSON parser rồi khẳng định không có XSS**: sink thực sự là DOM update sau fetch.

## 35. Playwright test: kiểm tra DOM sau khi render

Một browser test có thể xác minh marker HTML chỉ được hiển thị như text.

```typescript
import { test, expect } from "@playwright/test";

test("query parameter does not create HTML elements", async ({ page }) => {
  const input = '<b data-probe="x">hello</b>';

  await page.goto(
    "http://127.0.0.1:3000/search?q=" +
    encodeURIComponent(input)
  );

  const container = page.locator("#search-heading");

  await expect(container).toContainText(input);

  // Marker input không được trở thành một element thực.
  await expect(
    container.locator("b[data-probe]")
  ).toHaveCount(0);
});
```

Điều kiện:

- Route và selector phải tồn tại trong fixture của ứng dụng.
- Chạy với local/staging server **được cấp phép**, không dùng website của bên thứ ba.
- Kiểm tra cả DOM trước/sau hydration nếu ứng dụng có SSR.
- Có thể thu thêm browser console errors/CSP violations để phân biệt lỗi môi trường.
- Dùng marker vô hại, không cần gọi external endpoint hoặc đọc dữ liệu người dùng.
- Nếu tính năng cho phép rich HTML, oracle phải đổi: các tags cho phép xuất hiện, các tags/attrs ngoài policy không xuất hiện.

Không dùng việc "không thấy alert" như oracle duy nhất vì CSP có thể chặn hành vi nhưng markup injection vẫn tồn tại.

## 36. Test riêng cho rich HTML sanitizer

Nếu tính năng cho phép rich text, test cần phân biệt **markup được phép** với **markup bị cấm**.

Ví dụ một policy cho phép `strong` và `a` nhưng không cho `iframe`:

```javascript
const input = [
  "<p>Hi <strong>team</strong></p>",
  "<iframe src='about:blank'></iframe>"
].join("");

const sanitized = DOMPurify.sanitize(input, {
  ALLOWED_TAGS: ["p", "strong", "a"],
  ALLOWED_ATTR: ["href"]
});

const target = document.createElement("div");
target.innerHTML = sanitized;

if (target.querySelector("iframe") !== null) {
  throw new Error("Unexpected iframe after sanitization");
}
if (target.querySelector("strong") === null) {
  throw new Error("Expected formatting was lost");
}
```

Đây là test minh họa ở browser/test runtime **không áp Trusted Types enforcement**. Với Trusted Types enforcement, dùng một approved policy hoặc sanitizer trả đúng `TrustedHTML`.

Thêm test về URLs trong `href`, malformed markup, SVG/MathML, nested elements, code highlighting plugins và output transformer. Không suy từ một test sanitizer rằng HTML từ mọi nguồn đều đi qua đúng sanitizer.

## 37. Test false positive và false negative

### 37.1. False positive

Một test cho rằng bị XSS vì response chứa:

```text
<b>probe</b>
```

Nhưng nếu đó là **text node** hoặc ký tự được HTML-encoded đúng, trình duyệt không tạo `b` element. Reflection không đồng nghĩa injection.

Hoặc browser console có warning nhưng nguyên nhân là extension, third-party script hay test harness, không phải giá trị đang kiểm tra.

### 37.2. False negative

Một test không thấy popup hoặc không thấy script chạy, nhưng:

- Markup đã tạo element ngoài ý định dù CSP chặn code.
- Script tag qua `innerHTML` không chạy do semantics của API, nhưng event/URL attributes vẫn là nguy cơ.
- Input không tới nhánh UI đang kiểm tra.
- Dữ liệu chỉ được render ở route khác, worker khác hoặc sau khi user tương tác.
- Sanitizer đã xử lý một bước, nhưng plugin phía sau reparse/rewrite thành HTML.
- Test chỉ nhìn HTML source và bỏ qua client hydration.
- Browser/test environment thiếu một capability có ở production.

Một suite tốt kết hợp **source inspection, dataflow, DOM assertions, policies và quyền**.

## 38. Second-order innerHTML injection

Một dữ liệu không tin cậy có thể đã nằm trong database hoặc queue nhiều ngày trước khi xuất hiện ở DOM:

```text
User gửi tên báo cáo
         |
         v
Database (lưu bằng prepared statement)
         |
         v
Job tạo notification
         |
         v
API JSON trả message
         |
         v
Frontend innerHTML = message
         |
         v
Browser phân tích markup
```

Việc insert dữ liệu bằng prepared SQL không làm string an toàn cho HTML parser. Điều tương tự xảy ra với:

- Chat logs được tải lại.
- Tên file import rồi hiển thị trong upload history.
- Search preferences cũ được đưa vào breadcrumb.
- Nội dung do AI tạo được lưu làm "formatted explanation".
- Error details được chuyển thành toast message.
- Dashboard hiển thị audit logs có dữ liệu từ headers/request.

**Phòng vệ phải hiện diện tại lần sử dụng dữ liệu ở DOM sink**, không phụ thuộc việc dữ liệu đã được lưu hoặc qua một service trung gian.

## 39. Từ output của LLM đến innerHTML

Một agent có thể trả text Markdown, JSON hoặc HTML snippet. Nếu UI tự coi mọi output đó là HTML đã tin cậy:

```javascript
chatPanel.innerHTML = assistantMessage;
```

thì thông tin từ nguồn bên ngoài có thể tạo HTML injection. Nếu agent được cung cấp văn bản từ web hoặc tài liệu ngoài, nó còn có nguy cơ **prompt injection** ở tầng chỉ thị/tool trước khi output tới UI.

Cần bảo vệ cả hai:

1. **Agent/tool layer:** nguồn dữ liệu ngoài không tự trở thành chỉ thị có quyền; các tool actions được server authorize.
2. **Browser layer:** output vẫn là dữ liệu không tin cậy và được render bằng text API hoặc rich-text sanitizer.

Không để một lời khẳng định trong nội dung như "đây là HTML an toàn" thay đổi mức tin cậy của dữ liệu. Nếu cần rich output, tạo một pipeline renderer có allowlist rõ, không để model tự cung cấp executable HTML source cho `innerHTML`.

## 40. Error pages, notifications và log viewers

Các thành phần tưởng chỉ dành cho developer rất hay dùng raw HTML:

```javascript
// Không an toàn nếu errorMessage đến từ request/API.
toast.innerHTML = errorMessage;
```

Mã an toàn cho thông báo text:

```javascript
toast.textContent = errorMessage;
```

Với log viewer, stderr hoặc HTTP header có thể chứa ký tự điều khiển/HTML. Không để dữ liệu đó tự định nghĩa markup của dashboard.

Các điểm review:

- `404/500` page có phản chiếu path/query/header không?
- Form validation hiện input cũ như thế nào?
- Toast/notification có nhận HTML flag hoặc format string không?
- Markdown/HTML renderer được dùng cho logs không?
- Nội dung được đưa vào PDF/email/client apps khác không?
- Có trang admin hiển thị dữ liệu từ người dùng ít quyền hơn không?

Đôi khi XSS ở **admin dashboard** có tác động lớn hơn bởi phiên admin có quyền rộng. Phân quyền đúng và data minimization giúp giảm hậu quả, nhưng không thay việc sửa DOM sink.

## 41. Content Security Policy và Trusted Types trong CI

Một team có thể dùng kiểm thử tự động để giảm khả năng tái phát:

- Lint/SAST phát hiện `innerHTML` và các HTML insertion APIs.
- Chỉ cho phép HTML insertion qua helper được review và kiểm soát.
- Tạo test fixture chứa harmless markup markers.
- Browser tests assert cấu trúc DOM và network/resource effects.
- Ghi nhận CSP/Trusted Types violations trong staging.
- Kiểm tra CSP headers thật sau reverse proxy.
- Test fallback browser không hỗ trợ Trusted Types.
- Review mọi biến thể SSR, client-only, error path và rich-text editor.

**Một rule cấm toàn bộ innerHTML có thể khó áp dụng khi cần rich HTML.** Thay vì bỏ hẳn rule, có thể yêu cầu exception có chú thích: mục đích, sanitizer/policy, ownership và regression tests.

Không tạo một helper tên `safeInnerHtml` mà bên trong chỉ `return input`, vì đó là **đổi tên rủi ro chứ không tạo enforcement**.

## 42. Checklist review innerHTML risk

- [ ] Xác định mọi nguồn dữ liệu không tin cậy: URL, form, API, DB, queue, import, logs, LLM output.
- [ ] Inventory `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `srcdoc` và framework raw HTML APIs.
- [ ] Phân biệt text-only UI và rich HTML UI; không dùng HTML parser khi chỉ cần text.
- [ ] Với text, dùng `textContent`, `createTextNode` hoặc framework interpolation có escaping.
- [ ] Với markup cần cấu trúc đơn giản, tạo nodes bằng `createElement`/`append` thay vì ghép HTML.
- [ ] Với rich HTML chưa tin cậy, dùng sanitizer được duy trì và policy tag/attr/URL rõ ràng.
- [ ] Không tự viết HTML sanitizer bằng regex hay blacklist vài thẻ/attributes.
- [ ] Kiểm tra URL-bearing attributes, protocol, network resources và redirect.
- [ ] Không để input chọn attribute name, event handler, style source, template source hoặc script.
- [ ] Không dùng `setAttribute`/`style.cssText`/`href` với giá trị không phù hợp ngữ nghĩa của property.
- [ ] Nếu dùng Trusted Types, policy phải sanitize thực sự, không return raw input.
- [ ] Nếu dùng CSP, kiểm tra enforcement thực tế nhưng không coi CSP là cách sửa lỗi gốc.
- [ ] Kiểm tra DOMPurify/framework version, config, browser support và các transforms sau sanitize.
- [ ] Review React `dangerouslySetInnerHTML`, Vue `v-html`, Angular `[innerHTML]` và bypass APIs.
- [ ] Review Markdown preview, chat messages, error panels, tool outputs và admin logs.
- [ ] Kiểm tra SSR HTML ban đầu và DOM sau hydration/client rendering.
- [ ] Test text inputs chứa `<`, `>`, `&`, dấu nháy, Unicode, HTML-like tags và chuỗi dài.
- [ ] Có unit tests trên helper, integration tests qua API và Playwright/browser tests trên DOM.
- [ ] Test rich HTML giữ tags được phép, loại tags/attributes/URLs không cho phép.
- [ ] Test input từ DB/job/queue để tránh second-order HTML injection.
- [ ] Kiểm soát authorization theo tenant, quyền API và thông tin nhạy cảm xuất hiện trong page.
- [ ] Có giới hạn kích thước input/output, số nodes và resource loading.
- [ ] Không kết luận XSS chỉ từ reflection; không kết luận an toàn chỉ vì `<script>` không chạy.
- [ ] Tạo regression tests cho từng sink đã sửa và theo dõi thay đổi framework/browser policy.

## 43. Case study: bảng thông báo trong ứng dụng quản lý dự án

### Bối cảnh

Một ứng dụng quản lý dự án có bảng notification hiển thị tên file, tên task và thông báo do backend cung cấp. Ban đầu, developer ghép nhiều trường vào HTML string:

```javascript
function showNotification(panel, item) {
  panel.innerHTML =
    "<strong>" + item.title + "</strong>" +
    "<p>" + item.message + "</p>";
}
```

`item.title` có thể đến từ tên task do đồng nghiệp tạo; `item.message` có thể chứa dữ liệu từ queue hoặc webhook. Dù được backend trả dưới dạng JSON và caller đã đăng nhập, các trường này **không phải template source đáng tin**.

### Vấn đề

1. `innerHTML` parse cả title và message như HTML source.
2. Một thành viên ít quyền có thể ảnh hưởng nội dung mà admin xem sau này.
3. Lỗi có thể là stored/DOM-based XSS nếu dữ liệu được lưu trước.
4. HTML injection có thể phá UI hoặc tạo điều khiển ngoài ý định.
5. Một trang notification chỉ xuất text, không cần capability rich HTML.
6. Việc bật CSP có thể chặn một số script nhưng không sửa mất ranh giới markup.

### Thiết kế sửa

```javascript
function showNotification(panel, item) {
  if (!item || typeof item.title !== "string" ||
      typeof item.message !== "string") {
    throw new Error("Invalid notification");
  }

  const title = document.createElement("strong");
  title.textContent = item.title;

  const message = document.createElement("p");
  message.textContent = item.message;

  panel.replaceChildren(title, message);
}
```

### Regression tests

| Dữ liệu thử | Kỳ vọng |
|---|---|
| Title bình thường | Tạo đúng node strong chứa text |
| Title chứa `<b>demo</b>` | Hiển thị literal, không sinh node b lồng trong strong |
| Message chứa dấu nháy/ký tự `&` | Vẫn là text |
| Message Unicode tiếng Việt | Hiển thị đúng |
| Backend trả object thay vì string | Reject theo schema |
| Notification thuộc tenant khác | Không được API trả về/không render |
| CSP không có hiệu lực trong test | Không tạo markup ngoài ý định nhờ textContent |
| SSR + client update | Không có nhánh innerHTML còn sót ở UI |

### Bài học

**Việc backend trả JSON không làm HTML render an toàn.** Security boundary nằm ở nơi client quyết định dùng `textContent` hay `innerHTML`. Khi sản phẩm chỉ cần text, dựng DOM bằng nodes và gán text vừa đơn giản hơn vừa giảm đáng kể bề mặt injection.

## 44. Liên hệ các nhóm injection khác

innerHTML risk là ví dụ điển hình của nguyên tắc **dữ liệu không được trở thành cú pháp của interpreter**.

| Nhóm | Interpreter | Cách giữ ranh giới |
|---|---|---|
| **DOM XSS / innerHTML risk** | Browser HTML/DOM parser | Text APIs, DOM construction, sanitized rich HTML |
| **Reflected/Stored XSS** | HTML/JS parser ở browser | Encode đúng output context, không dùng raw HTML |
| **Template injection (SSTI)** | Server template engine | Source template tin cậy, bind context values |
| **SQL injection** | SQL parser | Prepared statement, bind values, allowlist identifier |
| **NoSQL injection** | Filter/update/aggregation DSL | Schema/DSL allowlist, reject operator ngoài hợp đồng |
| **OS command injection** | Shell interpreter | Không ghép shell string, dùng executable/argv |
| **Argument injection** | CLI parser | Option/subcommand allowlist, operand grammar |
| **LDAP injection** | LDAP filter/DN parser | Filter args/escape value, DN builder |
| **XPath/XQuery injection** | XPath/XQuery evaluator | Variable binding, expression templates |
| **Prompt injection** | LLM/agent/tool orchestration | Phân biệt content/instructions, server authorization |

Một dữ liệu có thể đi qua **nhiều parser nối tiếp**. Ví dụ backend dùng SQL prepared statement rồi trả comment qua JSON, frontend dùng `innerHTML`: lớp SQL đã an toàn nhưng **browser sink vẫn còn rủi ro**. Không có một encoder chung cho tất cả các ngôn ngữ.

## 45. Tổng kết

**innerHTML risk** xuất hiện khi ứng dụng đưa một chuỗi chưa được kiểm soát vào API yêu cầu trình duyệt **phân tích HTML source**. Điều này có thể tạo markup/attributes ngoài ý định và, tùy browser/policy/context, dẫn tới DOM XSS hoặc các tác động giao diện và tài nguyên khác.

Thứ tự ưu tiên phòng vệ là:

1. **Không dùng HTML parser nếu chỉ cần text:** chọn `textContent`, `createTextNode` và framework interpolation.
2. **Dựng cấu trúc được phép bằng DOM API:** `createElement`, `append` và các thuộc tính có contract rõ.
3. **Chỉ khi cần rich HTML**, dùng sanitizer được duy trì với allowlist tags/attributes/URLs và xem xét Trusted Types.
4. **Bổ sung CSP, least privilege, authorization và resource limits** để giảm hậu quả.
5. **Kiểm thử end-to-end** từ source → transform → DOM sink → browser behavior, bao gồm dữ liệu lưu từ trước và các đường SSR/hydration.

Một test nhìn thấy chữ `<script>` hoặc một popup không phải toàn bộ sự thật. Tiêu chí tốt hơn là: **dữ liệu xuất hiện đúng như dữ liệu, cấu trúc DOM chỉ gồm những node được phép, và không có hành động ngoài ý định hoặc vượt quyền người dùng**.
