# DOM XSS test: kiểm thử JavaScript và DOM theo ranh giới dữ liệu không tin cậy

Trong ứng dụng web hiện đại, trình duyệt không chỉ hiển thị HTML từ server. JavaScript có thể đọc URL, nội dung fragment sau dấu #, thông điệp từ iframe, dữ liệu đã lưu trong browser hoặc JSON từ API; sau đó thay đổi DOM để hiển thị nội dung. Nếu dữ liệu không tin cậy được đưa vào một API cho phép phân tích **HTML, URL hay JavaScript như cú pháp**, ứng dụng có thể mắc **DOM-based Cross-Site Scripting (DOM XSS)**.

**DOM XSS test** là quá trình kiểm tra đường đi **source → transform → sink → hành vi trình duyệt**: dữ liệu từ bên ngoài có bị biến thành phần tử HTML, event handler, mã thực thi, URL không mong muốn hoặc cấu trúc DOM ngoài chính sách hay không? Mục tiêu không chỉ là tìm một chuỗi gây hộp thoại cảnh báo; cần kiểm tra kết quả render thực tế, side effects, phân quyền và các lớp phòng vệ.

Bài này thuộc chương **JavaScript và DOM** của module phòng chống injection, gắn với nguyên tắc chung của SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection: **dữ liệu không tin cậy không được tự trở thành lệnh, truy vấn hay cú pháp thực thi**. Với browser, ranh giới đặc biệt quan trọng là **text node khác HTML fragment**, **giá trị URL khác JavaScript**, và **dữ liệu JSON khác nội dung được phép gán vào raw HTML sink**.

Những ví dụ payload trong bài dùng **fixture local và canary vô hại**, không gửi dữ liệu tới bên thứ ba, không đọc thông tin bí mật và không chạy trên hệ thống chưa được cấp phép.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích DOM XSS, phân biệt với reflected XSS và stored XSS mà không cho rằng các dạng này loại trừ nhau.
- Nhận diện nguồn không tin cậy: **location.hash**, **location.search**, **postMessage**, **localStorage**, API, WebSocket, referrer và dữ liệu đã lưu.
- Phân loại HTML sinks, JavaScript execution sinks, URL/resource sinks và DOM attribute sinks.
- Phân biệt **textContent**, **innerText**, **innerHTML**, **insertAdjacentHTML**, **setAttribute** và framework raw HTML APIs.
- Xây dựng test oracle về DOM tree, script canary, network activity, navigation, side effects và quyền user/tenant.
- Viết fixture cố ý mắc lỗi, sửa bằng DOM APIs có cấu trúc rồi dùng browser integration test để xác minh.
- Sử dụng **DOMPurify** đúng ngữ cảnh khi cần rich HTML; biết giới hạn của sanitizer và URL policy.
- Hiểu vai trò phòng vệ theo chiều sâu của **Content Security Policy (CSP)**, **Trusted Types** và authorization.
- Lập ma trận kiểm thử DOM XSS có thể đưa vào CI và dùng để review source-to-sink data flow.

## 2. DOM XSS là gì?

**Document Object Model (DOM)** là cấu trúc đối tượng của tài liệu web. JavaScript có thể đọc, tạo, thay thế phần tử, gán attribute, tải tài nguyên hoặc điều hướng trang.

Ví dụ hiển thị tên người dùng như văn bản:

~~~javascript
const name = new URLSearchParams(location.search).get("name") ?? "";
document.querySelector("#greeting").textContent = name;
~~~

Với **textContent**, browser xử lý name như **dữ liệu văn bản**. Nếu name có ký tự nhỏ hơn hoặc giống một thẻ HTML, nó vẫn được hiển thị như text.

Ngược lại:

~~~javascript
// KHÔNG AN TOÀN nếu name đến từ URL hoặc nguồn chưa tin cậy.
const name = new URLSearchParams(location.search).get("name") ?? "";
document.querySelector("#greeting").innerHTML = name;
~~~

**innerHTML** yêu cầu browser phân tích chuỗi như một HTML fragment. Nếu người dùng điều khiển name, họ có thể khiến DOM tạo những phần tử hoặc thuộc tính không thuộc chức năng hiển thị tên.

### 2.1. Ba hình thức XSS có thể giao nhau

| Hình thức | Đường đi điển hình | Nơi cần đánh giá |
| --- | --- | --- |
| **Reflected XSS** | Input trong request được phản chiếu vào HTML response | Server output encoding và HTML context |
| **Stored XSS** | Input được lưu rồi xuất hiện ở trang khác | Điểm lưu, đọc, quyền của người xem, sink |
| **DOM-based XSS** | JavaScript lấy dữ liệu rồi chuyển tới DOM/JS sink | Client source-to-sink flow |

Một bình luận lưu vào database có thể được API trả về dưới dạng JSON, sau đó frontend gọi **innerHTML**. Đây vừa là nội dung được lưu (stored), vừa có **đường phát sinh lỗi tại DOM sink**.

Vì vậy, không nên kết luận “không có XSS” chỉ vì HTTP response là JSON hoặc dữ liệu nguy hiểm không xuất hiện trong HTML ban đầu.

### 2.2. Điều kiện cơ bản để xác định lỗi

Một DOM XSS cần đánh giá ít nhất:

1. **Source**: dữ liệu có thể bị user, partner, trang ngoài hoặc tác nhân không đáng tin điều khiển không?
2. **Data flow**: dữ liệu đi qua parse, decode, state, template hoặc component như thế nào?
3. **Sink**: API đích có diễn giải dữ liệu như HTML/JavaScript/URL có ý nghĩa đặc biệt không?
4. **Ngữ cảnh thực thi**: dữ liệu được đặt trong phần tử, attribute, frame, namespace hoặc URL context nào?
5. **Tác động**: có tạo markup ngoài policy, code execution, resource load, navigation hoặc lỗi quyền không?
6. **Mitigation**: HTML sanitization, CSP, Trusted Types, browser policy hoặc sandbox có thực sự chặn hành vi không?

Không phải mọi lời gọi **innerHTML** đều là lỗ hổng nếu chỉ chứa constant do developer sở hữu. Cũng không phải mọi nguồn URL đều nguy hiểm khi ứng dụng biến nó thành enum rồi ghi qua **textContent**. Rủi ro nằm ở **sự kết hợp của nguồn và sink**.

## 3. Trust boundary và luồng dữ liệu

~~~mermaid
flowchart TD
  A["URL, hash, postMessage,<br/>storage, API, WebSocket, partner"] --> B["Parse và decode theo<br/>schema/kiểu đã công bố"]
  B --> C["Data flow qua state,<br/>component và formatter"]
  C --> D{"Đưa dữ liệu vào đâu?"}
  D --> E["Text-only sink:<br/>textContent, createTextNode"]
  D --> F["HTML parsing sink:<br/>innerHTML, insertAdjacentHTML"]
  D --> G["Code/URL sink:<br/>eval, navigation, resource load"]
  F --> H["HTML parser tạo DOM"]
  G --> I["Interpreter hoặc URL loader"]
  H --> J["Hành vi thực tế trong browser"]
  I --> J
  X["Allowlist, sanitizer,<br/>URL policy, CSP, Trusted Types"] -.-> F
  X -.-> G
~~~

Một ví dụ data flow:

~~~text
location.hash
  -> decodeURIComponent
  -> state.previewContent
  -> reusable component
  -> element.innerHTML
  -> HTML parser
~~~

Một ví dụ khác:

~~~text
postMessage
  -> event.data
  -> message handler
  -> title
  -> document.createTextNode
  -> DOM text node
~~~

Luồng thứ nhất có thể biến dữ liệu thành markup. Luồng thứ hai phù hợp hơn với tính năng chỉ đổi tiêu đề, nếu có kiểm tra origin, schema và quyền.

**Quan trọng:** Bảo vệ chỉ tại đầu vào đôi khi không đủ, vì các bước downstream có thể decode thêm hoặc dùng dữ liệu ở ngữ cảnh khác. Cần kiểm tra **sink cuối và contract của component**.

## 4. Những source phổ biến của DOM XSS

### 4.1. URL query và fragment

~~~javascript
const fragment = window.location.hash;
const query = window.location.search;
const fullUrl = window.location.href;
const path = window.location.pathname;
~~~

Các giá trị này có thể bị ảnh hưởng bởi URL mà người dùng truy cập. Trong nhiều trường hợp, fragment sau dấu **#** không được gửi trong HTTP request tới server. Do đó, DOM XSS bắt nguồn từ location.hash có thể **không hiển thị trong access log hoặc response HTML server**.

~~~javascript
const q = new URLSearchParams(location.search).get("q") ?? "";
~~~

**URLSearchParams giúp parse query, không sanitize HTML, CSS, URL hay JavaScript.** Nếu muốn hiển thị q như text thì dùng textContent; nếu muốn dùng q làm route key thì so với enum; nếu dùng q làm URL đích thì áp URL policy.

### 4.2. postMessage

~~~javascript
window.addEventListener("message", (event) => {
  // Không nên tin trực tiếp event.data.html.
  const incoming = event.data;
});
~~~

Message có thể đến từ window, iframe hoặc popup trong mô hình giao tiếp đã thiết lập. Với một số luồng, cross-origin window có thể gửi dữ liệu đến trang đích.

Cần kiểm tra:

- **event.origin** có khớp chính xác origin được phép không?
- **event.source** có đúng iframe/window mà giao thức mong đợi không?
- **event.data** có đúng shape, type và version của protocol không?
- Một message được phép có thể kích hoạt những hành động gì?
- Dữ liệu cuối có đi vào raw HTML/code sink không?
- Bên gửi có dùng **targetOrigin** cụ thể để tránh lộ thông điệp nhạy cảm không?

**Origin validation và HTML sanitization là hai lớp riêng.** Một sender đúng origin vẫn có thể chuyển tiếp dữ liệu user không tin cậy.

### 4.3. Browser storage

~~~javascript
const name = localStorage.getItem("displayName");
const view = sessionStorage.getItem("selectedView");
~~~

Dữ liệu lưu ở browser không mặc nhiên trusted. Nó có thể có nguồn gốc từ input trước đây, script cùng origin, extension hoặc quá trình đồng bộ.

Nếu code lúc lưu chỉ xem đó là string nhưng code lúc đọc đưa vào innerHTML, đây là **second-order DOM XSS**.

### 4.4. API, WebSocket và dữ liệu đã lưu

Một API có thể trả:

~~~json
{
  "commentText": "<strong>Xin chào</strong>",
  "authorName": "guest"
}
~~~

**JSON.parse** không tạo HTML. Tuy nhiên, giá trị commentText có thể trở thành DOM nếu frontend gán qua innerHTML hoặc framework raw HTML directive.

Dữ liệu từ API nội bộ vẫn có thể bắt nguồn từ user, partner hoặc record đã lưu. Chỉ nhìn domain nội bộ không đủ để xác định tính đáng tin cậy.

### 4.5. Các source khác

| Source | Vì sao cần kiểm tra |
| --- | --- |
| **document.referrer** | Phản ánh đường dẫn trang trước tùy browser/referrer policy |
| **window.name** | Giá trị tên window có thể thay đổi theo luồng điều hướng |
| **location.search/hash** | URL do người truy cập lựa chọn |
| **DOM data-* attributes** | Có thể do HTML/user/plugin tạo ra |
| **Form values** | Dữ liệu người dùng nhập trực tiếp |
| **postMessage** | Dữ liệu từ window/iframe/popup |
| **Web Storage/IndexedDB** | Dữ liệu tồn tại qua reload và phiên bản app |
| **REST/GraphQL/WebSocket** | Có thể mang user-generated content |
| **Clipboard text/html** | Paste từ web/email/editor ngoài |
| **Third-party widgets** | Code và dữ liệu từ nhà cung cấp khác |
| **Service-worker messages** | Một giao thức message cần schema riêng |

Một source không bị điều khiển trực tiếp trong request hiện tại vẫn có thể bị điều khiển từ **bước lưu hoặc hệ thống upstream**.

## 5. Những DOM sink quan trọng

### 5.1. HTML parsing sinks

| Sink | Ý nghĩa | Thay thế khi chỉ cần text |
| --- | --- | --- |
| **innerHTML** | Parse chuỗi thành HTML fragment | textContent |
| **outerHTML** | Parse rồi thay thế element | DOM builder |
| **insertAdjacentHTML** | Chèn markup được parse | append/createElement |
| **document.write** | Ghi nội dung vào document parser | Tránh; dùng DOM API |
| **Range.createContextualFragment** | Parse HTML theo context | DOM node builder |
| **DOMParser("text/html")** | Parse thành HTML document | Không đưa raw output vào live DOM |
| **iframe.srcdoc** | Tạo một document HTML nhúng | Tránh với user text; policy riêng |
| **ShadowRoot.innerHTML** | Parse HTML trong shadow root | textContent hoặc sanitized HTML |
| **Framework raw HTML APIs** | Bypass interpolation/escaping thông thường | Render text hoặc rich renderer đã kiểm soát |

Không nên suy đoán một API có tên **setHTMLUnsafe** sẽ sanitize; đúng như tên gọi, loại API này yêu cầu người dùng kiểm soát nguồn và chính sách. Một số browser có **setHTML()** với cơ chế xử lý an toàn hơn, nhưng hỗ trợ/semantics phụ thuộc phiên bản. Kiểm tra đúng runtime nếu lựa chọn API mới.

### 5.2. JavaScript execution sinks

~~~javascript
// KHÔNG dùng input chưa tin cậy ở các vị trí này:
eval(untrustedText);
new Function(untrustedText);
setTimeout(untrustedText, 100);
setInterval(untrustedText, 1000);
~~~

Đây là các trường hợp dữ liệu có thể trở thành **JavaScript source**. HTML sanitizer không phải cơ chế bảo vệ cho JavaScript expression. Tránh dùng eval để parse JSON; dùng JSON.parse với schema validation.

Nếu cần timer:

~~~javascript
setTimeout(() => {
  updateCountdown();
}, 100);
~~~

### 5.3. URL, navigation và resource loading

Các API như:

~~~javascript
// Chỉ minh họa một sink cần URL policy.
window.location.assign(untrustedUrl);
link.href = untrustedUrl;
frame.src = untrustedUrl;
script.src = untrustedUrl;
~~~

không giống nhau về tác động. Điều hướng có thể dẫn tới website ngoài; script.src tải code; iframe.src mở nội dung nhúng; link.href là hành vi khi user click.

**URL validation cần đúng loại resource.** URL an toàn để người dùng click chưa chắc được phép làm script source hoặc backend fetch. Chặn việc đưa URL string tùy ý vào script loaders.

### 5.4. setAttribute cần kiểm tra tên thuộc tính

~~~javascript
element.setAttribute("title", userText);
~~~

thường phù hợp cho một tooltip text nếu tên attribute cố định. Nhưng:

~~~javascript
// KHÔNG AN TOÀN nếu value chưa tin cậy.
element.setAttribute("onclick", userText);
element.setAttribute("href", userUrl);
element.setAttribute("style", userCss);
~~~

có ngữ nghĩa khác:

- Event handler attribute có thể chứa JavaScript;
- href yêu cầu URL policy;
- style yêu cầu CSS policy;
- srcdoc có thể tạo document HTML;
- id/name có thể tác động DOM clobbering trong một số trường hợp.

**Không có quy tắc “mọi setAttribute đều an toàn”.** Cần kiểm tra **attribute name + value + context**.

## 6. Test oracle: chứng minh đúng điều cần chứng minh

**Test oracle** là kết quả mong đợi được xác định trước. Với một tính năng preview chỉ hiển thị văn bản, oracle nên là:

| Input | Được phép | Dấu hiệu sai |
| --- | --- | --- |
| **Xin chào** | Hiển thị text | Không có lỗi |
| **<strong>Minh</strong>** | Hiển thị nguyên ký tự tag | DOM xuất hiện phần tử strong mới |
| Dấu nháy đơn/kép | Hiển thị như ký tự | Attribute hoặc HTML structure thay đổi |
| Dấu **&**, Unicode | Hiển thị đúng theo contract | Decode lặp hoặc biến đổi sai |
| Canaries có event handler | Chỉ là text hoặc bị từ chối | Element/event handler xuất hiện |
| Giá trị vượt length limit | Thông báo lỗi có kiểm soát | Treo UI hoặc hết bộ nhớ |
| Dữ liệu tenant khác | Không xuất hiện | Data leakage dù không chạy script |

### 6.1. Những bất biến quan trọng

1. Dữ liệu của field text **không tạo element HTML mới**.
2. Dữ liệu không tạo **event handler**, script execution hay navigation ngoài policy.
3. Không có **network/resource requests** do markup không được phép sinh ra.
4. Không có thuộc tính, CSS hoặc DOM structure ngoài hợp đồng.
5. Rich HTML, nếu được hỗ trợ, chỉ chứa tags/attrs/URLs nằm trong allowlist.
6. Authorization theo identity/tenant vẫn đúng khi dữ liệu được thay đổi.
7. Khi sanitizer lỗi, không có fallback gán raw input vào sink.

### 6.2. Canary vô hại trong fixture

Trong một ứng dụng test do bạn sở hữu, có thể dùng:

~~~html
<img src="/intentionally-missing-test-image"
     onerror="window.__domXssCanary = 1">
~~~

Canary chỉ thay đổi một biến trong window test, không tải dữ liệu bí mật hay gửi dữ liệu ra domain khác.

Nếu chức năng là **plain text preview**, output đúng phải là các ký tự của chuỗi này, **không có phần tử img thực**. Khi dùng test này, cần kiểm tra:

- DOM có tạo img không?
- Có thuộc tính onerror không?
- Biến marker có thay đổi không?
- Có request tới đường dẫn ảnh giả không?
- CSP có chặn handler nhưng markup vẫn tồn tại không?

**Không dùng một canary này làm bằng chứng tuyệt đối**. Có thể event chưa chạy, resource chưa tải, CSP đã chặn inline code hoặc payload không khớp HTML context. Test phải phân tích source-to-sink và DOM structure.

### 6.3. Lỗi HTML injection không nhất thiết phải có alert

Một input có thể tạo form giả, link, lớp phủ giao diện hoặc DOM clobbering mà không cần JavaScript thực thi. Bởi vậy, test bảo mật cần kiểm tra cả **DOM integrity và UI behavior**, không chỉ canary script.

## 7. Fixture: location.hash chuyển thẳng sang innerHTML

Giả sử tính năng cho người dùng chia sẻ lời nhắn qua fragment URL, sau đó hiển thị như **văn bản**.

### 7.1. Phiên bản cố ý sai (chỉ dùng local)

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Local DOM XSS lab</title>
  </head>
  <body>
    <h1>Preview</h1>
    <div id="preview"></div>

    <script>
      function updatePreview() {
        const raw = location.hash.slice(1);
        let text;

        try {
          text = decodeURIComponent(raw);
        } catch {
          text = "";
        }

        // SAI: fragment bị parse thành HTML.
        document.querySelector("#preview").innerHTML = text;
      }

      window.addEventListener("hashchange", updatePreview);
      updatePreview();
    </script>
  </body>
</html>
~~~

Với fragment là một chuỗi giống thẻ **strong**, DOM có thể xuất hiện strong element. Điều này đã chứng minh **dữ liệu bị diễn giải như HTML**, trái với hợp đồng plain text.

Fragment thường không xuất hiện trong HTTP request tới server. Vì vậy, **chỉ xem response server không đủ** để phát hiện lỗi này.

### 7.2. Phiên bản sửa đúng theo ngữ cảnh

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Safe preview</title>
  </head>
  <body>
    <h1>Preview</h1>
    <div id="preview"></div>

    <script>
      const MAX_LENGTH = 2000;

      function updatePreview() {
        const preview = document.querySelector("#preview");
        const raw = location.hash.slice(1);

        let text;
        try {
          text = decodeURIComponent(raw);
        } catch {
          preview.textContent = "Fragment không hợp lệ";
          return;
        }

        if (text.length > MAX_LENGTH) {
          preview.textContent = "Nội dung quá dài";
          return;
        }

        // Đúng: chỉ tạo text node content.
        preview.textContent = text;
      }

      window.addEventListener("hashchange", updatePreview);
      updatePreview();
    </script>
  </body>
</html>
~~~

**textContent** giúp bảo đảm string trở thành văn bản. Length limit hữu ích cho tài nguyên nhưng **không thay được việc chọn sink an toàn**.

### 7.3. Decode một lần và kiểm soát lỗi

**decodeURIComponent** có thể ném lỗi khi chuỗi percent-encoding không hợp lệ. Không nên tự decode lặp đi lặp lại theo cảm tính vì có thể khiến dữ liệu đã được kiểm tra ở dạng encoded biến thành markup sau một bước giải mã khác.

Nên xác định **canonical representation** mà ứng dụng dùng để validate và đưa vào sink, rồi test trên representation cuối cùng.

## 8. Test URL query, router và history

Một màn hình tìm kiếm có thể đọc:

~~~javascript
const params = new URLSearchParams(location.search);
const q = params.get("q") ?? "";
document.querySelector("#search-term").textContent = q;
~~~

Đây là cách phù hợp khi q chỉ cần hiển thị.

Các ca test nên bao gồm:

- Không có query;
- Query rỗng;
- Nhiều tham số cùng tên;
- Dấu nháy, dấu **&**, dấu nhỏ hơn/lớn hơn;
- Percent-encoding hợp lệ/không hợp lệ;
- Unicode tiếng Việt và emoji;
- Chuỗi vượt giới hạn;
- Browser Back/Forward;
- Client-side navigation;
- Reload và hydration;
- Router state từ API hoặc storage.

**URLSearchParams chỉ parse query, không xử lý HTML/JS injection.**

### 8.1. Đường dẫn điều hướng nên được allowlist

Một API có thể nhận **destination key**:

~~~json
{
  "destination": "orders"
}
~~~

Backend/frontend map key sang đường dẫn cố định:

~~~javascript
const ROUTES = Object.freeze({
  orders: "/orders",
  profile: "/profile",
  help: "/help"
});

function navigate(destinationKey) {
  if (typeof destinationKey !== "string") {
    throw new Error("invalid_destination");
  }

  // Kiểm tra khóa sở hữu trực tiếp để loại cả inherited properties.
  const path = Object.prototype.hasOwnProperty.call(ROUTES, destinationKey)
    ? ROUTES[destinationKey]
    : undefined;

  if (!path) {
    throw new Error("unsupported_destination");
  }

  window.location.assign(path);
}
~~~

Nếu nghiệp vụ chỉ cần ba route nội bộ, không nên cho client gửi một URL tùy ý. Nếu phải hỗ trợ liên kết ngoài, cần chính sách scheme/host và xử lý redirect riêng.

### 8.2. Link xây bằng DOM API vẫn cần URL policy

~~~javascript
const link = document.createElement("a");
link.textContent = "Xem thêm";
link.href = userProvidedUrl;
~~~

Đoạn trên bảo vệ **link text**, không tự chứng minh **href** hợp lệ. Với external URL, dùng URL parser để kiểm tra protocol, thông tin đăng nhập trong URL, host nếu cần và target/rel.

## 9. Test postMessage: nguồn gửi, dữ liệu và sink

### 9.1. Handler không an toàn

~~~javascript
window.addEventListener("message", (event) => {
  // Sai cả về sender validation lẫn HTML sink.
  document.querySelector("#title").innerHTML = event.data.title;
});
~~~

Một message có thể đến từ window không được phép hoặc chứa title do user kiểm soát.

### 9.2. Handler an toàn hơn

~~~javascript
const TRUSTED_ORIGIN = "https://widget.example.org";

window.addEventListener("message", (event) => {
  if (event.origin !== TRUSTED_ORIGIN) return;

  const data = event.data;

  if (data === null || typeof data !== "object") return;
  if (Array.isArray(data)) return;
  if (data.type !== "set-title") return;
  if (typeof data.title !== "string") return;
  if (data.title.length > 120) return;

  // Khi chỉ giao tiếp với một iframe cụ thể,
  // nên kiểm tra event.source theo tham chiếu iframe đó.
  document.querySelector("#title").textContent = data.title;
});
~~~

Đây là schema check tối thiểu để minh họa, không thay thế một validator dữ liệu có kiểu và định nghĩa giao thức đầy đủ.

**event.origin** phải được so sánh chính xác, không dùng **endsWith("example.org")** để suy ra origin đáng tin. Một hostname có thể có tiền tố/hậu tố giống nhau mà không thuộc hệ thống của bạn.

### 9.3. Ma trận cho message handler

| Ca | Kỳ vọng |
| --- | --- |
| Trusted origin, title hợp lệ | Hiển thị title |
| Trusted origin, title giống HTML | Hiển thị literal |
| Untrusted origin | Không thay đổi DOM |
| Sai message type | Không thay đổi DOM |
| data là null/array/string | Không crash hoặc đổi DOM |
| Title vượt length | Từ chối |
| Có trường rawHtml lạ | Không dùng trường ấy |
| Source không phải frame dự kiến | Từ chối nếu protocol yêu cầu |

Nếu sender đáng tin nhưng nội dung tới từ database user, **origin check không làm nội dung đó thành trusted HTML**.

## 10. Test localStorage và second-order DOM XSS

~~~javascript
// Ở lần nhập dữ liệu:
localStorage.setItem("displayName", userInput);

// Ở lần mở trang khác:
const value = localStorage.getItem("displayName") ?? "";
document.querySelector("#name").innerHTML = value; // SAI
~~~

Lỗi có thể chỉ xảy ra ở lần render sau, không xuất hiện khi dữ liệu được lưu.

Sửa:

~~~javascript
const value = localStorage.getItem("displayName") ?? "";
document.querySelector("#name").textContent = value;
~~~

Một regression test nên:

1. Ghi giá trị chứa HTML canary vào storage test;
2. Reload hoặc chuyển sang view khác;
3. Xác minh text hiển thị đúng hoặc input bị từ chối theo schema;
4. Không có event handler hoặc element ngoài chính sách;
5. Không có request đến resource do markup sinh ra;
6. Dọn storage sau test.

Nếu storage chứa **tenantId**, **role** hoặc **isAdmin**, backend không được dựa vào đó để quyết định quyền. DOM XSS và authorization là hai lớp kiểm soát độc lập.

## 11. Framework raw HTML sinks

### 11.1. React

React thường escape string qua JSX:

~~~jsx
function Greeting({ name }) {
  return <p>{name}</p>;
}
~~~

Nhưng API:

~~~jsx
function RawHtml({ html }) {
  return <div dangerouslySetInnerHTML={{ __html: html }} />;
}
~~~

là một **HTML sink**. Nếu html đến từ nguồn user hoặc API có dữ liệu user, phải sanitize hoặc thay bằng renderer cấu trúc. Tên component **SafeHtml** không bảo đảm tính an toàn; cần xem chính xác nội dung được gán vào **__html**.

### 11.2. Vue

Vue interpolation thường dùng cho text, còn **v-html** chèn raw HTML. Khi dùng v-html, cần sanitizer hoặc một rich-text renderer đã có policy.

### 11.3. Angular

Angular có cơ chế xử lý security contexts riêng. **bypassSecurityTrustHtml** thể hiện lời khẳng định HTML đáng tin; nó **không phải một lệnh sanitize input chưa tin cậy**. Test cần dựa vào đúng framework version và phân biệt HTML, URL, Resource URL.

### 11.4. jQuery/editor/Markdown plugins

Các API như **.html()** hoặc những plugin nhận chuỗi HTML có thể là sink dù code của component không trực tiếp gọi innerHTML. Markdown renderer, syntax highlighter và WYSIWYG editor có thể tạo DOM hoặc serialize markup sau bước render ban đầu.

Kiểm tra:

- Dữ liệu đi vào plugin ở kiểu nào;
- Plugin có tự compile HTML/template không;
- Có autoescape/sanitizer/allowlist không;
- Plugin có sửa DOM sau sanitizer không;
- Dữ liệu từ paste hoặc API có đến điểm đó không.

### 11.5. SSR/hydration

Một trang có thể an toàn ở server-rendered HTML nhưng gặp lỗi sau client hydration, hoặc ngược lại. Test cả:

- HTML response ban đầu;
- DOM sau bundle chạy;
- Dữ liệu cập nhật sau API/WebSocket;
- Navigation nội bộ;
- Reload với storage cũ;
- Admin/dashboard hoặc trang khác dùng cùng dữ liệu.

## 12. HTML sanitizer khi thật sự cần rich text

Nếu use case chỉ hiển thị tên, search query hoặc thông báo, **textContent là giải pháp rõ ràng nhất**. Nhưng nếu sản phẩm cho người dùng định dạng văn bản bằng bold, list và link, cần HTML sanitization có allowlist.

Ví dụ với **DOMPurify** trong browser:

~~~javascript
import DOMPurify from "dompurify";

const POLICY = Object.freeze({
  ALLOWED_TAGS: [
    "p", "br", "strong", "em",
    "ul", "ol", "li", "blockquote",
    "code", "pre", "a"
  ],
  ALLOWED_ATTR: ["href", "title"],
  ALLOW_DATA_ATTR: false,
  ALLOW_ARIA_ATTR: false
});

function sanitizeRichHtml(raw) {
  if (typeof raw !== "string") {
    throw new TypeError("rich text must be string");
  }

  if (new TextEncoder().encode(raw).length > 20_000) {
    throw new RangeError("rich text exceeds budget");
  }

  return DOMPurify.sanitize(raw, POLICY);
}

const safeFragment = sanitizeRichHtml(apiResult.bodyHtml);
document.querySelector("#article").innerHTML = safeFragment;
~~~

**Lưu ý quan trọng:**

- DOMPurify dùng HTML parser, không phải regex blacklist.
- Policy chỉ giữ các tag/attribute thật sự cần.
- Allowlist **href** cần kết hợp URL protocol policy theo cấu hình sanitizer.
- Không tự bật các tùy chọn cho phép mọi URI khi một liên kết cũ không render đúng.
- Không coi sanitizer là quyền đọc dữ liệu tenant khác.
- Cần cập nhật DOMPurify/browser/DOM implementation theo advisories.
- Một fragment đã sanitize không tự an toàn để đưa vào JavaScript string, CSS hoặc shell.
- Nếu sau đó nối thêm raw HTML, ranh giới bảo vệ đã bị phá.

### 12.1. Vì sao regex sanitizer thủ công nguy hiểm?

HTML có nhiều biến thể encoding, malformed tags, namespaces, SVG/MathML, parser quirks và URL attributes. Một biểu thức regex chỉ tìm **script** hoặc **onerror** không thể mô phỏng semantics đầy đủ của browser parser.

Dùng HTML sanitizer được duy trì với policy cụ thể và kiểm thử DOM sau parse, không tự viết sanitizer dựa trên string replacement.

### 12.2. Rich-text AST/JSON thay vì HTML tự do

Nếu editor chỉ hỗ trợ paragraph, strong, em, list và link, có thể lưu cấu trúc:

~~~json
{
  "type": "doc",
  "content": [
    {
      "type": "paragraph",
      "content": [
        { "type": "text", "text": "Xin chào " },
        {
          "type": "text",
          "text": "Minh",
          "marks": [{ "type": "strong" }]
        }
      ]
    }
  ]
}
~~~

Backend kiểm tra node types, marks, attributes, depth, count và URL. Renderer tạo DOM bằng những node mà ứng dụng công bố. Tuy nhiên, JSON không tự an toàn nếu có loại node **rawHtml** hoặc attribute tùy ý.

## 13. URL/CSS/iframe là ngữ cảnh riêng

### 13.1. URL validation

Một ví dụ kiểm tra external HTTP(S) URL:

~~~javascript
function parseExternalHttpUrl(value) {
  if (typeof value !== "string" || value.length > 2048) {
    return null;
  }

  let url;
  try {
    url = new URL(value);
  } catch {
    return null;
  }

  if (url.protocol !== "https:" && url.protocol !== "http:") {
    return null;
  }

  if (url.username || url.password) return null;

  return url.href;
}
~~~

Hàm này **chỉ xử lý link tuyệt đối http/https**, chưa giới hạn host, DNS, redirect hoặc IP ranges. Không dùng nó như lớp bảo vệ SSRF khi backend fetch URL. Một chính sách cho script.src hoặc iframe.src cần chặt hơn chính sách link click.

### 13.2. CSS

Không chấp nhận arbitrary **style** hoặc CSS từ user nếu tính năng chỉ cần alignment/màu đơn giản. Map enum sang CSS class do developer quản lý:

~~~javascript
const ALIGNMENT_CLASS = {
  left: "align-left",
  center: "align-center",
  right: "align-right"
};
~~~

Một CSS injection có thể che giao diện, tạo overlay giả hoặc kích hoạt resource tải ngoài dù không có JavaScript.

### 13.3. iframe.srcdoc

**srcdoc** tạo một HTML document nhúng, không phù hợp cho việc hiển thị plain text. Khi cần preview nội dung không tin cậy bên trong iframe, phải thiết kế sandbox, origin, permissions, CSP và message protocol riêng; không mặc định srcdoc của một fragment đã qua regex filter là an toàn.

### 13.4. DOM clobbering

HTML do user tạo với **id/name**, form controls hoặc elements không cần thiết có thể ảnh hưởng cách JavaScript truy cập named properties của document/window. Một rich-text policy chỉ cho phép paragraph/bold/list và không cho arbitrary id/name giúp giảm rủi ro này.

Không dựa vào named global DOM properties để lấy object ứng dụng hoặc quyết định authorization.

## 14. Browser tests với Playwright

**Playwright** là công cụ phù hợp để kiểm tra DOM thật sau khi JavaScript chạy. Ví dụ dưới đây dành cho một fixture local **http://127.0.0.1:4173/dom-xss-fixture** do người học tự triển khai với phần tử **#preview**. Địa chỉ này chỉ minh họa, không phải một endpoint có sẵn.

### 14.1. Test fragment là văn bản literal

~~~typescript
import { test, expect } from "@playwright/test";

const URL = "http://127.0.0.1:4173/dom-xss-fixture";

test("fragment markup không tạo HTML element", async ({ page }) => {
  await page.goto(URL);

  const canary = "<strong>Canary</strong>";

  await page.evaluate((value) => {
    location.hash = encodeURIComponent(value);
  }, canary);

  const preview = page.locator("#preview");

  await expect(preview).toHaveText(canary);
  await expect(preview.locator("strong")).toHaveCount(0);
});
~~~

**toHaveText** và **toHaveCount** quan sát trạng thái DOM; Playwright tự chờ trong khoảng timeout test khi cần. Nếu hợp đồng là “từ chối dấu < trong tên”, oracle có thể là thông báo lỗi, nhưng vẫn phải kiểm tra không sinh element.

### 14.2. Test canary event handler

~~~typescript
test("fragment không tạo event handler", async ({ page }) => {
  await page.goto(URL);

  const canary =
    '<img src="/intentionally-missing-test-image" ' +
    'onerror="window.__domXssCanary = 1">';

  await page.evaluate((value) => {
    location.hash = encodeURIComponent(value);
  }, canary);

  const preview = page.locator("#preview");

  await expect(preview).toHaveText(canary);
  await expect(preview.locator("img")).toHaveCount(0);

  const marker = await page.evaluate(() =>
    Reflect.get(window, "__domXssCanary")
  );

  expect(marker).not.toBe(1);
});
~~~

Nếu CSP chặn inline handler, marker có thể không đổi nhưng img vẫn được tạo trong DOM bởi một sink sai. Vì vậy test kiểm tra **cả img count và marker**.

### 14.3. Quan sát resource requests ngoài policy

~~~typescript
test("fragment text không tạo image request", async ({ page }) => {
  const suspicious: string[] = [];

  page.on("request", (request) => {
    if (request.url().includes("intentionally-missing-test-image")) {
      suspicious.push(request.url());
    }
  });

  await page.goto(URL);

  const text =
    '<img src="/intentionally-missing-test-image">';

  await page.evaluate((value) => {
    location.hash = encodeURIComponent(value);
  }, text);

  await expect(page.locator("#preview")).toHaveText(text);
  expect(suspicious).toHaveLength(0);
});
~~~

Trong fixture text-only, không được tạo img hoặc request do nội dung fragment. Với rich-text image feature, cần oracle dựa trên asset/URL allowlist thay vì chặn mọi image request.

### 14.4. Test timing

Một canary có thể kích hoạt sau load, hashchange, click, hover hoặc render asynchronous. Cần chờ trạng thái hợp đồng, không chỉ gọi **page.goto** rồi kiểm tra ngay.

Khi test postMessage, xác định iframe đã sẵn sàng và sử dụng sender ở origin phù hợp. Khi test storage, reload và kiểm tra consumer sau reload. Với mutation XSS, quan sát DOM cuối cùng sau khi plugin/editor thực hiện bước biến đổi.

## 15. DOM XSS có thể không thực thi khi script tag được chèn qua innerHTML

Một hiểu lầm thường gặp: chèn một **script element** qua innerHTML nhưng script không chạy, rồi kết luận innerHTML an toàn.

Trong các browser hiện đại, script elements được tạo bằng innerHTML **thường không thực thi trực tiếp** như script khi document HTML ban đầu được parse. Nhưng vẫn có những bề mặt khác:

- Event handler attributes;
- URL/resource loads;
- iframe/srcdoc hoặc nested documents;
- DOM clobbering;
- CSS/UI manipulation;
- Những API hoặc plugin parse/execute markup khác.

Do đó, test DOM XSS nên xem **DOM structure + browser behavior**, không chỉ thử một thẻ script.

### 15.1. Browser differences và HTML parser contexts

Một fragment được parse trong div, table, SVG namespace hoặc DOM implementation trên server có thể khác nhau về cấu trúc. Nếu sanitizer chạy phía server với jsdom nhưng browser cuối parse lại HTML, cần có regression tests cho môi trường mục tiêu.

### 15.2. Mutation XSS (mXSS)

Mutation XSS liên quan các trường hợp **parse → sanitize → serialize → reparse/mutate** tạo ra kết quả khác kỳ vọng. Một plugin nối raw HTML sau sanitize hoặc thay attributes ở bước cuối có thể làm mất bảo vệ trước đó.

Phòng vệ:

- Sanitize gần HTML sink cuối cùng hoặc có contract mạnh về provenance của markup;
- Không thêm user HTML sau sanitization;
- Kiểm tra DOM output sau khi framework/plugin chạy;
- Hạn chế SVG/MathML nếu không cần;
- Theo dõi advisories của sanitizer, jsdom, framework và browser.

## 16. Content Security Policy: lớp phòng vệ bổ sung

**Content Security Policy (CSP)** có thể giới hạn những nguồn script và tài nguyên được tải, giảm tác động của một số đường XSS.

Ví dụ định hướng:

~~~text
Content-Security-Policy:
  default-src 'self';
  script-src 'self';
  object-src 'none';
  base-uri 'self';
  frame-ancestors 'self';
~~~

Đây chỉ là ví dụ. Production có thể cần nonce/hash, connect-src, img-src, frame-src và các policy khác theo kiến trúc.

CSP **không thay thế**:

- textContent khi chỉ cần văn bản;
- HTML sanitizer khi cần rich fragment;
- URL validation;
- postMessage origin/schema checks;
- authorization;
- source-to-sink code review.

Nếu CSP chặn canary nhưng DOM vẫn có tag ngoài hợp đồng, không nên đánh dấu bug là đã sửa. CSP là defense-in-depth, không biến raw HTML thành text.

### 16.1. CSP test oracle

- Header CSP có ở route cần bảo vệ;
- Script sources đúng policy;
- Không bật permissive inline execution không cần thiết;
- Inline event trái policy bị chặn trong browser;
- Ứng dụng vẫn hoạt động với nonce/hash phù hợp;
- CSP violations được ghi nhận có kiểm soát;
- DOM sink vẫn được kiểm tra độc lập.

Không log token, cookie hoặc toàn bộ HTML chứa dữ liệu nhạy cảm trong CSP reporting.

## 17. Trusted Types: quản lý đầu vào của HTML sinks

**Trusted Types** giúp một số browser yêu cầu raw HTML/JavaScript sinks nhận giá trị được tạo qua policy, thay vì raw strings.

Ví dụ hướng CSP:

~~~text
Content-Security-Policy:
  require-trusted-types-for 'script';
  trusted-types app-rich-html;
~~~

Cần kiểm tra browser support và scope của những sink được bảo vệ. Trusted Types không hoạt động đồng nhất trên mọi browser.

### 17.1. Trusted Types không tự sanitize

Một policy **createHTML** chỉ trả nguyên input là cách bỏ qua mục tiêu bảo vệ. Policy nên dùng sanitizer được duy trì và allowlist theo use case.

Ví dụ minh họa kết hợp DOMPurify:

~~~javascript
import DOMPurify from "dompurify";

const policy = window.trustedTypes?.createPolicy(
  "app-rich-html",
  {
    createHTML: (raw) => DOMPurify.sanitize(raw, {
      RETURN_TRUSTED_TYPE: false,
      ALLOWED_TAGS: ["p", "strong", "em", "a"],
      ALLOWED_ATTR: ["href", "title"]
    })
  }
);

function putRichHtml(element, raw) {
  if (!policy) {
    // Ví dụ chọn fail closed khi policy không sẵn có.
    throw new Error("Trusted Types policy unavailable");
  }

  element.innerHTML = policy.createHTML(raw);
}
~~~

Callback createHTML cần trả kiểu dữ liệu theo giao diện Trusted Types API; khi dùng DOMPurify trong callback, việc đặt **RETURN_TRUSTED_TYPE: false** tránh lồng TrustedHTML vào một chỗ mong đợi string theo các kết hợp phiên bản tương ứng.

**Đây là ví dụ cho browser có hỗ trợ.** Ứng dụng cross-browser phải thiết kế fallback an toàn, không gán raw HTML chỉ vì Trusted Types API không tồn tại.

### 17.2. Trusted Types test

- Raw string bị từ chối ở sink được enforcement bảo vệ;
- Sanitized TrustedHTML được chấp nhận;
- Policy name nằm trong allowlist CSP;
- Không có một permissive policy khác bypass;
- Không có fallback raw innerHTML khi CSP/Trusted Types không hoạt động;
- Output vẫn đúng rich-text policy;
- Browser không hỗ trợ có đường render an toàn đã được kiểm tra.

## 18. Source-to-sink review trong codebase

### 18.1. Từ khóa hỗ trợ discovery

~~~text
innerHTML
outerHTML
insertAdjacentHTML
document.write
createContextualFragment
srcdoc
eval(
new Function(
setTimeout(
setInterval(
dangerouslySetInnerHTML
v-html
bypassSecurityTrustHtml
.html(
location.hash
location.search
postMessage
addEventListener("message"
localStorage
sessionStorage
~~~

Đây là **gợi ý tìm chỗ cần review**, không phải bằng chứng tự động có lỗi. Có thể có **innerHTML** chỉ gán constant hoặc có sink nguy hiểm nằm trong dependency không chứa từ khóa ở code chính.

### 18.2. Trace bằng DevTools

Trong môi trường được phép, có thể:

1. Đặt breakpoint tại DOM sink hoặc component render;
2. Xem giá trị trước và sau decode/sanitize;
3. Xem call stack khi fragment hoặc message được render;
4. So sánh DOM tree trước/sau;
5. Theo dõi network/navigation/console;
6. Kiểm tra CSP violations;
7. Xem data flow qua state store và reusable components.

Không nên tin một chuỗi hiển thị trong DevTools đã được escape là chứng minh an toàn. Cần xem **DOM object cuối cùng**.

### 18.3. Component contract

Thiết kế reusable UI có hợp đồng rõ:

~~~text
PlainTextView:
  input: string
  render: text node

RichTextView:
  input: validated editor AST hoặc sanitized HTML
  policy: tag/attr/URL allowlist

ExternalLink:
  input: validated URL
  policy: scheme + destination

MessageReceiver:
  input: typed postMessage payload
  policy: origin/source/action
~~~

Tránh một component chung nhận string và “nếu trông giống HTML thì render như HTML”. Heuristic này làm dữ liệu vô tình chuyển ngữ cảnh.

## 19. Ma trận kiểm thử DOM XSS

| ID | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| DX-01 | Fragment text thông thường | Hiển thị đúng |
| DX-02 | Fragment giống thẻ strong | Không tạo element nếu plain text |
| DX-03 | Fragment chứa event canary | Không tạo handler/code |
| DX-04 | Query có dấu nháy, dấu & | Không làm thay đổi DOM grammar |
| DX-05 | Percent-encoded markup | Không bypass policy |
| DX-06 | Malformed percent-encoding | Xử lý lỗi có kiểm soát |
| DX-07 | Unicode/emoji | Hiển thị đúng theo hợp đồng |
| DX-08 | Input vượt size limit | Từ chối sớm |
| DX-09 | Nhiều query params cùng tên | Hành vi nhất quán |
| DX-10 | Browser history navigation | Không đổi sink protection |
| DX-11 | postMessage origin đúng | Dữ liệu đúng schema được dùng |
| DX-12 | postMessage origin sai | Không side effect |
| DX-13 | postMessage source sai | Bị từ chối khi giao thức yêu cầu |
| DX-14 | postMessage sai type/shape | Bị từ chối |
| DX-15 | Message title chứa HTML canary | Chỉ hiển thị literal |
| DX-16 | localStorage sau reload | Không recompile thành markup |
| DX-17 | sessionStorage ở view khác | Cùng xử lý an toàn |
| DX-18 | API trả user HTML trong JSON | Không mặc định trusted HTML |
| DX-19 | WebSocket event cập nhật | Qua cùng content policy |
| DX-20 | React JSX text | Không có raw HTML |
| DX-21 | React dangerouslySetInnerHTML | Chỉ sanitized HTML |
| DX-22 | Vue v-html | Chỉ sanitized HTML |
| DX-23 | Angular bypass trust | Không áp lên user input |
| DX-24 | jQuery html/plugin | Không nhận raw user string |
| DX-25 | href scheme ngoài policy | Bị từ chối |
| DX-26 | Redirect route ngoài allowlist | Bị từ chối |
| DX-27 | Dynamic script source | Không nhận URL tùy ý |
| DX-28 | iframe.srcdoc từ user | Không tạo document ngoài policy |
| DX-29 | setAttribute với on... | Không tạo event handler |
| DX-30 | style attribute từ user | Không arbitrary CSS |
| DX-31 | Rich HTML tag allowlist | Giữ tag hợp lệ, bỏ tag nguy hiểm |
| DX-32 | Rich HTML attribute allowlist | Loại event/raw attributes |
| DX-33 | SVG/MathML nếu không cần | Không được giữ lại |
| DX-34 | Markdown render | Sanitize HTML output hoặc AST renderer |
| DX-35 | DOM mutation sau sanitization | Không có markup ngoài policy |
| DX-36 | DOM clobbering | Không ảnh hưởng named globals/UI |
| DX-37 | Shadow DOM innerHTML | Cùng policy như DOM chính |
| DX-38 | SSR/hydration mismatch | Không tạo raw HTML từ state |
| DX-39 | CSP inline handler | CSP chặn, sink được kiểm tra riêng |
| DX-40 | Trusted Types enforcement | Raw string bị từ chối tại sink hỗ trợ |
| DX-41 | TrustedHTML đúng policy | Markup được phép được render |
| DX-42 | Trusted Types không hỗ trợ | Fallback an toàn |
| DX-43 | Cross-tenant content | Không lộ dữ liệu tenant khác |
| DX-44 | Admin view nhận user content | Không bypass escaping do role |
| DX-45 | Cached sanitized HTML | Không trộn policy/tenant |
| DX-46 | Output rất lớn/nhiều node | Quota áp dụng |
| DX-47 | Browser được hỗ trợ | Đúng oracle trên runtime thực |
| DX-48 | Upgrade DOMPurify/framework | Regression vẫn PASS |
| DX-49 | Sanitizer ném exception | Fail closed, không raw fallback |
| DX-50 | Text canary chứa img URL | Không tạo request ảnh |
| DX-51 | Tài liệu từ partner | Vẫn là untrusted source |
| DX-52 | Data từ editor clipboard | Đúng schema/paste policy |
| DX-53 | Resource/image upload link | Asset policy và quyền |
| DX-54 | Navigation trong iframe | Không vượt origin/permission policy |
| DX-55 | Error/telemetry | Không lộ secret/token/PII |

### 19.1. Khi nào một ca PASS?

Với chức năng plain text:

~~~text
preview.textContent == expectedValue
preview.querySelectorAll("*").length == 0
không sinh event handler ngoài thiết kế
không có resource request mới từ input
không có navigation ngoài policy
~~~

Với rich text, test cho phép những tag như **p**, **strong** và **a**. Khi đó assert trên **danh sách tag/attribute/URL được phép** thay vì yêu cầu không có element.

### 19.2. Browser và environment

Kết quả test cần ghi:

- Browser name/version và OS;
- Route/source;
- Framework/sanitizer version;
- CSP/Trusted Types settings;
- User identity/tenant fixture;
- Expected DOM và side effects;
- Kết quả thực tế;
- Bất kỳ network request hoặc navigation ngoài policy.

Không kết luận an toàn chỉ vì một browser không kích hoạt canary. Nếu sản phẩm hỗ trợ nhiều browser hoặc WebView, test trên những runtime đó.

### 19.3. Dữ liệu và quyền

Bản thân XSS có thể truy cập thông tin mà phiên đăng nhập hiện tại được phép dùng; nhưng một API thiếu authorization có thể lộ dữ liệu ngay cả khi DOM không có XSS. Tách rõ **DOM integrity tests** và **authorization tests**, rồi kết hợp thành integration tests.

## 20. Quy trình kiểm thử có kiểm soát

### Bước 1: xác định phạm vi và threat model

Chỉ test trong môi trường thuộc quyền kiểm soát hoặc được cấp phép. Chuẩn bị fixture, test identities và host tài nguyên giả. Không dùng token hoặc secret thật làm vật canary.

### Bước 2: inventory source và sink

Tìm tất cả đoạn code đọc URL, message, storage, API, clipboard. Tìm raw HTML/code/URL sinks trong component và thư viện. Ghi source-to-sink mapping cho từng chức năng.

### Bước 3: định nghĩa hợp đồng của output

Quyết định dữ liệu là **plain text**, **rich HTML**, **URL**, **CSS enum** hay **JavaScript code do developer sở hữu**. Không để component tự đoán ngữ cảnh.

### Bước 4: chuẩn bị test oracle

Với plain text, payload giống tag phải được hiển thị literal. Với rich HTML, policy quyết định tag/attribute nào được giữ. Ghi side effects mong đợi và quy tắc tenant.

### Bước 5: chạy test trên browser

Bắt đầu với input bình thường và canary đơn giản. Kiểm tra DOM, element count, attributes, resources, navigation và console. Thử luồng reload, hashchange, postMessage, API updates và hydration.

### Bước 6: phân tích nguyên nhân

Nếu input trở thành markup, truy vết cách chuyển dữ liệu tới sink. Phân biệt lỗi ở source validation, template/formatter, sanitizer hoặc component raw HTML.

### Bước 7: khắc phục gốc

Thay raw HTML bằng textContent/DOM API khi chỉ cần text. Với rich HTML, dùng sanitizer/AST renderer và URL policy. Không dùng blacklist từ khóa payload như lớp chính.

### Bước 8: thêm regression và observability

Đưa các bất biến vào test suite. Theo dõi CSP/Trusted Types violations, upgrade thư viện và lỗi sanitizer. Không ghi dữ liệu nhạy cảm vào log.

## 21. Những sai lầm thường gặp

### “Server trả JSON nên không thể có XSS”

Sai. Client có thể parse JSON rồi đưa string vào innerHTML. Bảo vệ ở SQL/JSON API không tự bảo vệ HTML sink.

### “location.hash không tới server nên không cần kiểm tra”

Sai. Nó có thể được browser JavaScript đọc và đưa trực tiếp vào DOM. Vì fragment không hiện ở server log, việc chỉ xem response càng dễ bỏ sót.

### “URLSearchParams đã sanitize dữ liệu”

Không. Nó là parser query string, không phải HTML sanitizer hay authorization mechanism.

### “innerHTML không chạy script element, vậy nó an toàn”

Không. Event handlers, URL, resource loading và DOM clobbering vẫn có thể gây vấn đề. Test cần xem DOM cuối và behavior.

### “setAttribute là API DOM có cấu trúc nên mọi attribute đều an toàn”

Không. href, srcdoc, style, event handlers và id/name có semantics khác nhau. Phải validate tên attribute và value theo ngữ cảnh.

### “postMessage từ origin đúng luôn trusted”

Origin kiểm soát sender, không chứng minh payload có thể đưa vào raw HTML. Cần kiểm tra schema và sink.

### “Storage do ứng dụng ghi nên luôn là dữ liệu sạch”

Không. Dữ liệu có thể do user nhập trước đó hoặc bị script khác tác động. Consumer khi render vẫn phải xử lý đúng context.

### “React/Vue tự escape mọi API”

JSX/Vue interpolation khác với raw HTML APIs. dangerouslySetInnerHTML và v-html cần bảo vệ riêng.

### “CSP chặn canary là đủ kết luận đã sửa”

Không. DOM có thể còn chứa markup ngoài hợp đồng. CSP là lớp phòng vệ bổ sung, không thay việc chọn sink an toàn.

### “Trusted Types tự làm sạch HTML”

Không. Trusted Types quản lý loại giá trị tại những sink được hỗ trợ; policy phải thực hiện sanitization hoặc chỉ chấp nhận markup đáng tin.

### “Một test không thấy alert nghĩa là không có XSS”

Không. Test có thể chưa đi đúng nhánh, chưa chờ event, bị CSP chặn hoặc thử sai context. Dùng DOM structure và side-effect oracles.

### “Đã sanitize từ server thì client có thể nối thêm raw HTML”

Không. Bất kỳ dữ liệu chưa kiểm soát nào được chèn **sau** sanitizer có thể tạo markup mới. Kiểm soát sink cuối và các bước mutation.

### “HTML injection không có JavaScript thì vô hại”

Không. Nội dung có thể giả giao diện, tạo link/form, ảnh hưởng DOM hoặc tài nguyên mạng. Cần kiểm tra UI integrity và quyền.

### “Không có XSS thì không cần test dữ liệu cross-tenant”

Sai. Render một nội dung ngoài quyền vẫn là data exposure, dù không có mã thực thi. Authorization là lớp độc lập.

## 22. Checklist review DOM XSS

- [ ] Đã inventory location.search/hash/href, postMessage, storage, API, WebSocket và saved content.
- [ ] Đã truy vết source qua decode, state, formatter, reusable component tới sink.
- [ ] Plain text dùng textContent, createTextNode hoặc interpolation escape mặc định.
- [ ] Không dùng innerHTML/outerHTML/insertAdjacentHTML/document.write với text chưa tin cậy.
- [ ] Không dùng eval/new Function/string timer với input do user/partner kiểm soát.
- [ ] setAttribute chỉ dùng với tên thuộc tính được phép; không gán event handler từ data.
- [ ] URL navigation/link/resource có policy protocol, host và quyền riêng.
- [ ] postMessage có origin/source checks, schema và action allowlist.
- [ ] localStorage/DB/API values không mặc định trusted chỉ vì đã lưu.
- [ ] Với rich HTML, sanitizer được duy trì và có allowlist tag/attribute/URI.
- [ ] Không nối hoặc mutate raw HTML sau khi sanitize.
- [ ] Markdown/editor plugins được review như HTML producers.
- [ ] Không cho SVG/MathML, CSS tùy ý, iframe/srcdoc khi tính năng không cần.
- [ ] Kiểm tra DOM clobbering và named global property assumptions.
- [ ] React/Vue/Angular/jQuery raw HTML sinks có contract rõ.
- [ ] SSR/hydration và client navigation được kiểm thử.
- [ ] CSP phù hợp và không được dùng để bỏ qua sink fix.
- [ ] Trusted Types policy, khi hỗ trợ, phải sanitize và không cho bypass tùy ý.
- [ ] Có size, depth, DOM output và concurrency budgets phù hợp.
- [ ] Test oracle kiểm tra DOM structure, canary, request/navigation và side effects.
- [ ] Có test hash/query encoding, storage reload và postMessage origins.
- [ ] Có regression tests sau upgrade framework/sanitizer/browser.
- [ ] Authorization kiểm tra server-side cho tenant/owner và các endpoint.
- [ ] Logging/CSP reports không làm lộ PII, token hoặc secrets.
- [ ] Sanitizer failure không fallback thành raw HTML.
- [ ] Kiểm thử chỉ chạy trong phạm vi được cấp phép và dùng canary vô hại.

## 23. Câu hỏi tự đánh giá

**Câu 1.** Vì sao DOM XSS có thể không hiện trong raw HTTP response?

**Trả lời:** JavaScript có thể đọc fragment, storage hoặc API sau khi trang tải rồi xây DOM ngay trong browser. Fragment URL thông thường cũng không được gửi tới server.

**Câu 2.** Vì sao **textContent** phù hợp với tên người dùng hơn innerHTML?

**Trả lời:** Tên là dữ liệu văn bản. textContent tạo text node, còn innerHTML parse string thành HTML markup, mở ranh giới cú pháp không cần thiết.

**Câu 3.** Dùng URLSearchParams rồi gán query vào innerHTML đã an toàn chưa?

**Trả lời:** Chưa. URLSearchParams parse query nhưng không sanitize HTML; nên dùng textContent nếu chỉ hiển thị query.

**Câu 4.** Một chuỗi tạo phần tử strong trong DOM nhưng không chạy script có phải vấn đề không?

**Trả lời:** Nếu hợp đồng plain text, đó là lỗi vì dữ liệu đã bị parse thành HTML. Để kết luận XSS thực thi cần phân tích thêm ngữ cảnh và hành vi có thể kích hoạt.

**Câu 5.** Vì sao chỉ kiểm tra canary event handler không đổi giá trị là chưa đủ?

**Trả lời:** CSP có thể chặn event, event có thể chưa xảy ra hoặc resource chưa tải. Cần xem DOM có tạo element/attribute ngoài chính sách không.

**Câu 6.** postMessage từ origin được phép có thể đưa title vào innerHTML không?

**Trả lời:** Không nên. Origin kiểm soát sender, còn title vẫn có thể chứa dữ liệu không tin cậy. Cần schema và textContent cho tiêu đề.

**Câu 7.** localStorage có thể tạo second-order DOM XSS như thế nào?

**Trả lời:** Một chuỗi được lưu như dữ liệu ở lần đầu, nhưng lần sau trang khác đọc ra và gán vào innerHTML, khiến chuỗi được diễn giải như markup.

**Câu 8.** Vì sao setAttribute("href", value) cần validation riêng dù không dùng innerHTML?

**Trả lời:** href là URL sink, chịu protocol/destination semantics. DOM API không tự giới hạn những URL nào nghiệp vụ được phép điều hướng.

**Câu 9.** React dangerouslySetInnerHTML khác JSX interpolation thế nào?

**Trả lời:** JSX interpolation xử lý string như text, còn dangerouslySetInnerHTML chèn raw HTML. Nếu giá trị đến từ user phải dùng sanitizer/renderer và policy phù hợp.

**Câu 10.** CSP và Trusted Types có thay thế DOMPurify không?

**Trả lời:** Không. CSP giới hạn một số hành vi tài nguyên/script; Trusted Types kiểm soát giá trị đưa vào một số sink. Cả hai bổ sung cho textContent, sanitization và URL policy.

**Câu 11.** Vì sao một test DOM XSS nên chạy trong browser thực thay vì chỉ so sánh chuỗi?

**Trả lời:** HTML parser, events, hydration, CSP và resource loading là hành vi browser. Một string test không phản ánh đầy đủ DOM tree và side effects.

**Câu 12.** DOM XSS và authorization theo tenant liên quan ra sao?

**Trả lời:** DOM XSS có thể lợi dụng quyền của origin/session hiện tại, nhưng thiếu authorization có thể làm lộ tenant data dù không có XSS. Cần test hai lớp bảo vệ độc lập.

**Câu 13.** Khi nào HTML sanitizer không còn bảo vệ fragment?

**Trả lời:** Khi client/plugin nối thêm raw HTML, thay attribute, compile lại markup hoặc render trong ngữ cảnh khác sau bước sanitize. Cần kiểm soát HTML sink cuối và test post-sanitization mutation.

**Câu 14.** Vì sao một payload không kích hoạt trên một browser không chứng minh mọi browser an toàn?

**Trả lời:** Parser, CSP, framework, DOM implementation và thời điểm event có thể khác. Phải test những browser/runtime mà sản phẩm hỗ trợ, với oracle cấu trúc DOM và hành vi.

## Kết luận

**DOM XSS test là kiểm thử ranh giới biến dữ liệu không tin cậy thành HTML, JavaScript, URL hoặc hành vi trình duyệt.** Hãy bắt đầu bằng **source-to-sink mapping**, xác định contract plain text/rich HTML/URL, rồi tạo test oracle và quan sát DOM thực sau khi JavaScript chạy.

Khi chỉ cần văn bản, ưu tiên **textContent** và DOM APIs có cấu trúc. Khi cần rich text, dùng sanitizer/AST renderer có allowlist và không để dữ liệu vượt policy sau bước sanitization. Với URL và postMessage, kiểm tra schema, protocol, origin và quyền theo ngữ cảnh. **CSP và Trusted Types là phòng vệ theo chiều sâu**, không thay thế việc sửa sink gốc. Bộ kiểm thử tốt cần chứng minh dữ liệu hiển thị đúng, không tạo cấu trúc thực thi ngoài ý định, không phát sinh resource requests trái policy và không vượt quyền truy cập của người dùng hoặc tenant.
