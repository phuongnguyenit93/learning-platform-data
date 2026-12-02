# DOM-based XSS: Khi dữ liệu chưa tin cậy trở thành mã trong trình duyệt

## 1. DOM-based XSS là gì?

**DOM-based Cross-Site Scripting (DOM-based XSS)** là lỗ hổng xảy ra khi mã chạy trong trình duyệt lấy dữ liệu từ **nguồn chưa tin cậy** rồi truyền dữ liệu ấy tới một **DOM sink** hoặc một API khác có khả năng diễn giải nội dung thành HTML, JavaScript, URL hoặc cú pháp thực thi. Khi đó, nội dung lẽ ra chỉ là dữ liệu có thể làm thay đổi cấu trúc trang, thực thi script hoặc tác động tới hành vi của ứng dụng theo cách không được phép.

Điểm đặc trưng của DOM-based XSS là **thao tác nguy hiểm xảy ra ở phía client**, trong luồng xử lý JavaScript/DOM. Payload có thể đến từ URL, `location.hash`, `location.search`, `postMessage`, storage, dữ liệu API hoặc một đoạn văn bản đã lưu. Nó **không nhất thiết được server ghép trực tiếp vào HTML response**.

Bài thuộc chương **XSS và HTML injection** trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu injection khi dữ liệu không tin cậy được diễn giải như lệnh, truy vấn hoặc cú pháp thực thi; phạm vi bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng phòng vệ bằng tham số hóa, output encoding, kiểm thử và kiểm soát theo ngữ cảnh. Ở đây, trọng tâm là **trust boundary giữa dữ liệu JavaScript và browser interpreter**, cách chọn DOM API an toàn và các lớp bảo vệ bổ sung.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích cơ chế **source → transformations → sink → execution** của DOM-based XSS.
2. Phân biệt DOM-based XSS với reflected XSS, stored XSS và HTML injection không dẫn tới script execution.
3. Nhận diện các nguồn như URL, message, storage, API response và các sink như `innerHTML`, `insertAdjacentHTML`, `document.write`, `eval`.
4. Dùng `textContent`, `createElement` và các DOM API phù hợp để **giữ text là text**.
5. Kiểm tra scheme/origin/path trước khi đưa dữ liệu vào URL-bearing attributes hoặc navigation API.
6. Sử dụng sanitization, **Trusted Types** và **Content Security Policy (CSP)** đúng vai trò, không xem chúng là phép thay thế sửa sink.
7. Xây test và quy trình review cho client-side data flow, bao gồm route, message và dữ liệu đã lưu.

## 2. DOM, source và sink: ranh giới quan trọng nhất

**Document Object Model (DOM)** là mô hình đối tượng của tài liệu mà JavaScript có thể đọc và thay đổi. Cùng một string có thể trở thành:

- Một **text node** vô hại nếu đưa vào `textContent`.
- Một đoạn **HTML markup** nếu đưa vào `innerHTML`.
- Một **URL có khả năng điều hướng** nếu đưa vào `href` hoặc `location`.
- Một đoạn **JavaScript source** nếu đưa vào `eval` hoặc một API nhận code dạng string.

Vì vậy, “đã có biến string” không có nghĩa nội dung sẽ luôn được xem như dữ liệu. **Sink quyết định ngữ pháp mà string được diễn giải**.

~~~mermaid
flowchart TD
    A["Nguồn chưa tin cậy: URL, message, storage, API"] --> B["JS đọc dữ liệu"]
    B --> C["Biến đổi: decode, concatenate, template, routing"]
    C --> D{"DOM / JS sink nào?"}
    D -->|"textContent hoặc text node"| E["Trình duyệt hiển thị literal text"]
    D -->|"innerHTML hoặc document.write"| F["HTML parser xây nodes từ input"]
    D -->|"eval hoặc string-based API"| G["JavaScript interpreter đọc input như code"]
    D -->|"href/navigation/script URL"| H["URL parser và navigation behavior"]
    F --> I["Có thể tạo active content"]
    G --> I
    H --> I
    E --> J["Vẫn cần kiểm tra quyền và dữ liệu"]
~~~

### 2.1. Nguồn dữ liệu khác nguồn đáng tin

Một **source** không nhất thiết là dữ liệu trực tiếp từ người dùng đang gõ phím. Dữ liệu có thể đi qua nhiều bước:

~~~text
URL fragment -> JavaScript router -> state store -> component -> innerHTML
API response -> cache -> formatter -> HTML preview -> insertAdjacentHTML
cross-origin message -> event handler -> DOM update
stored profile name -> backend JSON -> browser render
~~~

Nguồn đã đi qua API hoặc database **không tự trở thành đáng tin**. Mọi đường đi cần đánh giá dựa trên **ai kiểm soát nội dung** và **sink cuối cùng xử lý như thế nào**.

### 2.2. Một nguồn có thể tới nhiều sink

Giá trị `displayName` có thể vừa được hiển thị bằng text node vừa được dùng làm HTML email preview và URL query parameter. Mỗi đường đi yêu cầu cơ chế riêng. Một phép escape thực hiện cho URL không mặc nhiên phù hợp với HTML hoặc JavaScript; một lần sanitize HTML cũng không có nghĩa giá trị được phép trở thành tên function hoặc destination URL.

## 3. DOM-based khác reflected và stored XSS như thế nào?

Có hai cách phân loại thường được dùng, và chúng **không hoàn toàn loại trừ lẫn nhau**:

- **Reflected XSS:** giá trị từ request được phản chiếu vào response theo cách có thể trở thành nội dung thực thi.
- **Stored XSS:** payload được lưu ở một nơi như database rồi phục vụ cho người xem sau đó.
- **DOM-based XSS:** lỗ hổng nằm ở **luồng dữ liệu phía client**, nơi JavaScript/DOM API đưa giá trị vào một interpreter nguy hiểm.

Ví dụ:

| Kịch bản | Điểm nguy hiểm | Phân loại hữu ích |
| --- | --- | --- |
| Server ghép raw query param vào HTML response | Tạo response HTML chưa an toàn | Reflected XSS. |
| Server lưu bình luận rồi render raw vào HTML | Tạo response HTML từ dữ liệu lưu | Stored XSS. |
| JavaScript đọc URL fragment và gán vào `innerHTML` | DOM sink phía client | DOM-based XSS. |
| API trả tên đã lưu qua JSON, JavaScript gán vào `innerHTML` | DOM sink phía client, nguồn là stored data | **Stored delivery + DOM-based sink** có thể cùng tồn tại. |
| JavaScript đọc URL parameter rồi gọi `eval` | JS code-evaluation sink phía client | DOM-based/client-side XSS theo nguồn và nơi thực thi. |

**Không nên kết luận “DOM-based nghĩa là server không liên quan”.** Server có thể cung cấp JSON hoặc HTML chứa dữ liệu, cấu hình CSP hoặc xác định quyền. Nhưng tại code path DOM-based, việc biến dữ liệu thành cú pháp nguy hiểm xảy ra trong trình duyệt.

### 3.1. HTML injection không đồng nghĩa mọi trường hợp là XSS

Chèn HTML trái phép có thể làm giả giao diện, tạo form lừa đảo hoặc thay đổi liên kết ngay cả khi không có script chạy. Khi HTML injection kích hoạt hành vi JavaScript hoặc ảnh hưởng browser execution context theo cách tương ứng, đó có thể là XSS.

Cũng không nên suy rằng mọi thẻ `<script>` được chèn vào `innerHTML` sẽ tự thực thi: một số phương thức/parsing path làm script element không được chạy trực tiếp. **Điều đó không chứng minh `innerHTML` an toàn**, vì event handler attributes, một số URL hoặc những active constructs khác vẫn có thể tạo đường thực thi tùy browser/context.

## 4. Ví dụ tối giản: URL fragment tới innerHTML

Giả sử trang profile hiển thị lời chào lấy từ phần fragment của URL.

### 4.1. Phiên bản không an toàn

~~~html
<div id="welcome"></div>
<script>
  const label = decodeURIComponent(location.hash.slice(1));
  document.getElementById("welcome").innerHTML =
    "Xin chào, " + label;
</script>
~~~

Fragment sau ký tự `#` thường được xử lý ở trình duyệt và **không tự được gửi lên server như phần của HTTP request thông thường**. Vì vậy, server có thể trả cùng một HTML sạch, nhưng JavaScript phía client lại chèn fragment vào HTML parser.

Ví dụ đầu vào thử trong môi trường phát triển:

~~~text
/profile#<img src=x onerror=alert(1)>
~~~

Chuỗi này minh họa việc markup có **event handler** có thể được tạo ra ở HTML sink. Trong URL thực tế, ký tự có thể được percent-encode; ví dụ chỉ để nhìn rõ trust boundary, không dùng để kiểm thử trái phép trên website khác.

**Nguyên nhân:** `innerHTML` nhận dữ liệu chưa tin cậy ở **vị trí cú pháp HTML**.

### 4.2. Sửa bằng textContent

~~~html
<div id="welcome"></div>
<script>
  const label = decodeURIComponent(location.hash.slice(1));
  document.getElementById("welcome").textContent =
    "Xin chào, " + label;
</script>
~~~

`textContent` đặt một **text node**. Các ký tự `<`, `>`, dấu nháy và chuỗi trông giống event handler được hiển thị như text, **không được HTML parser diễn giải thành element hoặc attribute**.

Trong production, cần xử lý thêm `decodeURIComponent` có thể ném lỗi với percent-encoding không hợp lệ, kiểm tra chiều dài và hợp đồng fragment. **Tuy nhiên, lỗi parse/giới hạn input và lỗi injection là hai vấn đề khác nhau:** sửa sink thành text node là phòng vệ chính trước HTML interpretation.

### 4.3. Ví dụ với fragment có cấu trúc

Nếu ứng dụng cần fragment `#name=Alice`, dùng parser phù hợp:

~~~javascript
function renderWelcomeFromHash() {
  const params = new URLSearchParams(location.hash.slice(1));
  const rawName = params.get("name") ?? "";

  if (rawName.length > 100) {
    throw new RangeError("Name is too long");
  }

  document.querySelector("#welcome").textContent =
    "Xin chào, " + rawName;
}

renderWelcomeFromHash();
window.addEventListener("hashchange", renderWelcomeFromHash);
~~~

`URLSearchParams` giúp parse query-like data; nó **không phải sanitizer cho HTML**. Đầu ra vẫn phải dùng `textContent`. Khi dữ liệu đã được parser URL giải mã, không decode nhiều lần theo một vòng lặp không được hợp đồng quy định.

## 5. Những source thường gặp trong DOM-based XSS

| Source | Ví dụ đọc | Lưu ý về mức tin cậy |
| --- | --- | --- |
| URL query | `new URLSearchParams(location.search).get("q")` | Người mở link hoặc tác nhân chia sẻ link có thể chọn query. |
| URL fragment | `location.hash` | Có thể được điều khiển qua link; xử lý client-side, thường không gửi fragment đến server. |
| URL path | `location.pathname` | Có thể chứa dữ liệu từ route; cần phân biệt path và encoded segments. |
| Referrer | `document.referrer` | Phụ thuộc referrer policy và nguồn điều hướng, không tin làm HTML. |
| Window name | `window.name` | Giá trị có thể tồn tại/đổi qua navigation theo hành vi browser; không tin là cấu hình an toàn. |
| Cross-window message | `messageEvent.data` | Bên gửi và nội dung phụ thuộc origin/source; phải kiểm tra cả hai. |
| Web storage | `localStorage.getItem(...)`, `sessionStorage` | Dữ liệu có thể do script cùng origin trước đó hoặc extension/luồng khác ghi. |
| Cookie được JS đọc | `document.cookie` | Không phải dữ liệu đã được sanitize và không nên dùng làm HTML source. |
| API response | `response.json()`, `response.text()` | Server trả về không đảm bảo field là HTML an toàn; dữ liệu có thể do user lưu. |
| DOM hiện có | `element.dataset.value`, `input.value` | Có thể bắt nguồn từ HTML server, extension hoặc người dùng. |
| Third-party widget | Callback/event/SDK return data | Không chuyển thẳng vào HTML hoặc code sink. |

**Không áp cùng mức nghi ngờ như nhau với mọi source một cách máy móc.** Ranh giới cụ thể phụ thuộc kiến trúc, chính sách nhập liệu và actor. Nhưng khi nội dung có thể bị người ngoài hoặc tài khoản ít quyền ảnh hưởng, phải coi nó là **data** và không đưa tới interpreter như cú pháp.

### 5.1. Source có thể gián tiếp và second-order

Một tên phòng/đơn hàng được lưu ở database, được backend trả về trong JSON rồi frontend format thành HTML là **nguồn stored**. Một client-side cache lưu markup từ lần tải trước cũng có thể tạo **second-order DOM XSS** khi component khác dùng lại qua sink nguy hiểm.

### 5.2. Không lấy tính “đã xác thực” để thay kết luận an toàn

Một actor đã đăng nhập có thể viết nội dung mà actor khác sẽ xem. Role được phép sửa profile không đồng nghĩa được phép nhúng script vào trang của người xem. Authorization và sink safety cần được thiết kế **độc lập**.

## 6. Những sink nguy hiểm trong trình duyệt

### 6.1. HTML parsing sinks

| API / thuộc tính | Công dụng | Vấn đề khi nhận raw untrusted HTML |
| --- | --- | --- |
| `element.innerHTML` | Thay HTML content của element | HTML parser tạo node/attribute có thể mang hành vi active. |
| `element.outerHTML` | Thay cả element bằng HTML | Tạo markup và cấu trúc ngoài ý muốn. |
| `element.insertAdjacentHTML(...)` | Chèn HTML tại vị trí chỉ định | Vẫn parse HTML source từ string. |
| `document.write(...)` / `writeln` | Viết nội dung vào document parser | Rủi ro HTML/script interpretation và thay đổi document. |
| `DOMParser.parseFromString(html, "text/html")` | Parse HTML thành Document | Bản parse thường inert với script tại thời điểm parse, nhưng **không biến HTML không tin cậy thành an toàn khi đưa node vào DOM sống**. |
| Framework raw HTML directive | `dangerouslySetInnerHTML`, `v-html`, `{@html}` | Bỏ qua escaping mặc định; cần policy/sanitization riêng. |

Với API như `innerHTML`, việc gán raw string từ source chưa tin cậy là **mẫu cần review**, không phải bằng chứng rằng payload bất kỳ đều thực thi ở mọi browser. Tác động cần được kiểm thử trong ngữ cảnh cụ thể.

### 6.2. JavaScript evaluation sinks

~~~javascript
// KHÔNG AN TOÀN nếu expression/code đến từ URL hoặc message.
eval(untrustedSource);
new Function(untrustedSource)();
~~~

Các sink này biến string thành **JavaScript source**, dù không qua HTML parser. Trong browser, timer nhận code dạng string cũng là một dạng sink nên loại bỏ:

~~~javascript
// Không nên: browser có thể coi string là code.
setTimeout(untrustedSource, 1000);

// Tốt hơn: dùng callback cố định.
setTimeout(() => renderKnownState(), 1000);
~~~

Nếu chỉ cần parse JSON từ response, dùng `JSON.parse` và schema thay vì `eval`. Nếu cần chọn hành động, dùng dispatch table allowlist; không cho input tự định nghĩa tên function hoặc code.

### 6.3. URL và navigation sinks

Gán untrusted data vào `a.href`, `location.href`, `location.assign(...)` hoặc API mở cửa sổ có thể tạo rủi ro như **URL scheme injection**, điều hướng đến nơi không được phép hoặc open redirect. Không phải mọi URL manipulation đều là XSS; cần xác định scheme, browser context và ngữ nghĩa điều hướng.

~~~javascript
// RỦI RO: raw URL do người dùng chọn.
link.href = untrustedUrl;
~~~

Phải **parse URL và enforce scheme/origin/path policy**; HTML escaping không đủ để chặn một scheme không được phép.

### 6.4. Event-handler và một số attribute có ngữ nghĩa thực thi

~~~javascript
// KHÔNG AN TOÀN: name của attribute là một sink động.
element.setAttribute("onclick", untrustedString);
~~~

`setAttribute` **không tự là safe sink** cho mọi attribute. Attribute `title` với text đơn giản khác hẳn `onclick`, `srcdoc` hoặc `href`. Đừng cho client chọn tên attribute và giá trị tùy ý.

### 6.5. CSS và các sink nhiều ngữ cảnh

Một string được chèn vào CSS, `style`, `srcset`, HTML attribute hoặc URL có thể mang ngữ nghĩa khác nhau tùy browser và parser. Một số đường gây **data exfiltration hoặc UI redress** mà không nhất thiết thực thi JavaScript; vẫn cần chính sách riêng. Nếu nghiệp vụ chỉ cho chọn màu/chủ đề, ưu tiên **theme token allowlist**, không chấp nhận raw stylesheet.

## 7. Safe sinks: giữ input ở vai trò text

### 7.1. textContent và document.createTextNode

~~~javascript
const name = new URLSearchParams(location.search).get("name") ?? "";
const container = document.querySelector("#welcome");

container.textContent = "Xin chào, " + name;
~~~

Đây là cách trực tiếp và thường được ưu tiên nếu chỉ cần hiển thị văn bản. Không cần escape HTML thủ công trước khi đặt bằng `textContent`; việc double-encoding có thể gây hiển thị `&lt;` như chuỗi literal không mong muốn.

Một lựa chọn tương đương:

~~~javascript
const node = document.createTextNode(name);
container.replaceChildren(node);
~~~

### 7.2. createElement và gán thuộc tính đã biết

~~~javascript
function buildUserCard(user) {
  if (!user || typeof user !== "object" ||
      typeof user.displayName !== "string" ||
      user.displayName.length > 100) {
    throw new TypeError("Invalid user data");
  }

  const card = document.createElement("article");
  const heading = document.createElement("h2");
  heading.textContent = user.displayName;
  card.append(heading);
  return card;
}

document.querySelector("#profiles").replaceChildren(
  buildUserCard(apiUser)
);
~~~

Điểm quan trọng là **tên element do code quyết định**, còn input chỉ là text value. Nếu cho client tự chọn tag name, attribute hoặc một HTML fragment, bạn lại mở đường điều khiển cấu trúc.

### 7.3. Dùng form controls bằng thuộc tính giá trị

~~~javascript
const input = document.querySelector("#searchTerm");
input.value = userSearchText;
~~~

`input.value` gán **giá trị của form control**, không parse như HTML. Dù vậy, input value có thể được dùng tiếp ở sink khác khi submit hoặc render; **không tự chuyển mức độ tin cậy** của dữ liệu thành đáng tin sau bước này.

### 7.4. textContent khác innerText trong mục đích

`innerText` phản ánh văn bản theo layout/rendering semantics và có thể tương tác với style/layout; `textContent` trực tiếp thao tác nội dung text node. Khi chỉ cần chèn một string từ nguồn chưa tin cậy, `textContent` thường rõ ràng và ít phụ thuộc layout hơn.

## 8. Xây giao diện có markup mà không dùng innerHTML

Nếu cần tên người dùng in đậm, **không cần tạo chuỗi HTML**.

### 8.1. Anti-pattern

~~~javascript
// KHÔNG AN TOÀN: name đi vào HTML parser.
box.innerHTML =
  "<strong>" + name + "</strong> đã đăng nhập.";
~~~

### 8.2. Thay thế bằng DOM construction

~~~javascript
function showLogin(box, name) {
  if (typeof name !== "string" || name.length > 100) {
    throw new TypeError("Invalid name");
  }

  const strong = document.createElement("strong");
  strong.textContent = name;

  box.replaceChildren(
    strong,
    document.createTextNode(" đã đăng nhập.")
  );
}
~~~

Cấu trúc `<strong>` được **developer định nghĩa**, còn `name` được đưa vào **text sink**. Dữ liệu chứa `<img ...>` sẽ được hiển thị như ký tự, không tạo một ảnh hay event handler.

### 8.3. Dùng class thay cho raw CSS

~~~javascript
const allowedThemes = new Set(["light", "dark", "contrast"]);

function setTheme(element, requestedTheme) {
  if (!allowedThemes.has(requestedTheme)) {
    throw new TypeError("Unsupported theme");
  }

  element.classList.remove("theme-light", "theme-dark", "theme-contrast");
  element.classList.add("theme-" + requestedTheme);
}
~~~

Theme name chỉ chọn một **class cố định thuộc allowlist**. Điều này phù hợp hơn khi chức năng không cần cho user viết CSS.

## 9. Mỗi output context có quy tắc khác nhau

Đây là lý do không thể “escape một lần cho mọi chỗ”.

| Context / sink | Dữ liệu được diễn giải thành gì? | Chiến lược ưu tiên |
| --- | --- | --- |
| Text node | Văn bản DOM | `textContent`, `createTextNode`. |
| HTML fragment | Markup/DOM structure | Không nhận raw HTML; nếu bắt buộc, sanitize theo HTML và đặt giới hạn. |
| HTML attribute thông thường | Giá trị attribute | Gán property/attribute **cố định và an toàn** sau validation kiểu. |
| URL trong `href`/`src` | Scheme, authority, path | Parse URL, allowlist scheme/origin/resource, rồi gán property. |
| JavaScript string/code | Source JS | Không nội suy raw string vào code; dùng data serialization/API. |
| CSS/style | CSS grammar | Class/theme token, hoặc CSS parser/policy riêng nếu cần. |
| JSON | Dữ liệu có kiểu | `JSON.parse` + schema, không `eval`. |

### 9.1. Vì sao HTML encoding không đủ cho URL?

Một chuỗi URL có thể hoàn toàn không chứa `<` hay `>` nhưng vẫn sử dụng scheme không cho phép. HTML escaping chỉ nhằm giữ cấu trúc HTML, không phải kiểm soát ý nghĩa URL.

### 9.2. Vì sao URL encoding không đủ cho HTML?

`encodeURIComponent` có nhiệm vụ encode thành phần URL. Nó **không phải sanitizer HTML**. Việc một chuỗi từng được percent-encode không bảo đảm sau đó nó không bị decode và đưa tới `innerHTML`.

### 9.3. Vì sao JavaScript escaping không cần thiết khi dùng textContent?

Nếu text được gán trực tiếp vào text node, browser không parse nó như JavaScript hay HTML. Tự xây chuỗi “đã escape JS” có thể làm lỗi dữ liệu và khiến developer nhầm lẫn về ngữ cảnh. **Chọn safe sink thường mạnh hơn việc cố escape cho một interpreter không cần sử dụng**.

## 10. URL validation trước khi gắn liên kết

Nhiều ứng dụng cho phép user thêm link. Đây là use case khác với text node: cần xác định **URL nào được phép điều hướng**.

### 10.1. Ví dụ giới hạn HTTPS và domain cố định

~~~javascript
function validateHelpLink(rawUrl) {
  if (typeof rawUrl !== "string" || rawUrl.length > 2048) {
    throw new TypeError("Invalid URL");
  }

  let parsed;
  try {
    parsed = new URL(rawUrl);
  } catch {
    throw new TypeError("Malformed URL");
  }

  if (parsed.protocol !== "https:" ||
      parsed.hostname !== "docs.example.test" ||
      parsed.port !== "" ||
      parsed.username !== "" ||
      parsed.password !== "") {
    throw new TypeError("URL is outside the allowlist");
  }

  return parsed.href;
}

function setHelpLink(anchor, rawUrl) {
  anchor.href = validateHelpLink(rawUrl);
  anchor.textContent = "Xem hướng dẫn";
}
~~~

Đây là ví dụ **policy cố định**: chỉ chấp nhận HTTPS tới host giả định `docs.example.test` qua cổng mặc định. Nếu sản phẩm cho phép nhiều domain/port hoặc relative URL, cần chính sách riêng. Không dùng kiểm tra `includes("example.test")` hay `endsWith("example.test")` thiếu ranh giới domain vì có thể nhận hostname không mong muốn.

**Lưu ý:** URL host được normalize theo URL parser; với hệ thống nhạy cảm còn cần xem redirect chain, origin mục tiêu, DNS/IP và resource authorization tùy API. URL được phép làm link **không có nghĩa được phép để backend fetch**; server-side fetch cần thêm SSRF protection.

### 10.2. Link nội bộ theo route allowlist

Khi chỉ hỗ trợ các route nội bộ do ứng dụng biết, đơn giản hơn là map key nghiệp vụ:

~~~javascript
const routes = Object.freeze({
  home: "/",
  profile: "/account/profile",
  help: "/help"
});

function navigateTo(key) {
  if (!Object.hasOwn(routes, key)) {
    throw new TypeError("Unsupported destination");
  }
  location.assign(routes[key]);
}
~~~

Người dùng chọn `profile`/`help` chứ không chọn scheme hoặc raw URL. Vẫn phải kiểm tra quyền trên trang/endpoint đích; client-side route allowlist không phải server-side authorization.

## 11. postMessage: xác thực sender và cấu trúc message trước khi render

`window.postMessage` cho phép các window/frame giao tiếp, bao gồm cả cross-origin nếu các bên sử dụng API phù hợp. `message` event có `data`, `origin` và `source`. **Không được coi mọi message là đáng tin chỉ vì nó đến qua browser event**.

### 11.1. Anti-pattern

~~~javascript
window.addEventListener("message", (event) => {
  document.querySelector("#notice").innerHTML = event.data;
});
~~~

Code không kiểm tra sender và đưa raw message vào HTML sink. Có hai trust boundaries bị bỏ qua.

### 11.2. Kiểm tra origin, source, schema và dùng safe sink

~~~javascript
const allowedOrigin = "https://widget.example.test";
const widgetFrame = document.querySelector("#trustedWidget");
const notice = document.querySelector("#notice");

window.addEventListener("message", (event) => {
  if (event.origin !== allowedOrigin) return;
  if (event.source !== widgetFrame.contentWindow) return;

  const data = event.data;
  if (!data || typeof data !== "object" || Array.isArray(data)) {
    return;
  }
  if (data.type !== "status-text" ||
      typeof data.text !== "string" ||
      data.text.length > 200) {
    return;
  }

  notice.textContent = data.text;
});
~~~

Ở đây:

- `origin` được so sánh **chính xác** theo scheme, host và port như origin string, không dùng `endsWith` lỏng lẻo.
- `source` phải khớp window/frame dự kiến, giúp thu hẹp bên gửi.
- `data` được validate như object có kiểu, `type` thuộc contract.
- `textContent` giữ message text ở dạng dữ liệu.

**Không chỉ kiểm tra `event.origin` là đủ để chứng minh message đúng quyền trong mọi workflow.** Script cùng origin của iframe hoặc trạng thái iframe sau navigation có thể thay đổi; service phải thiết kế identity/authorization của message, nonce hoặc correlation khi use case yêu cầu.

### 11.3. Khi gửi message cũng phải hạn chế targetOrigin

~~~javascript
widgetFrame.contentWindow.postMessage(
  { type: "set-theme", theme: "light" },
  "https://widget.example.test"
);
~~~

Tránh dùng targetOrigin `"*"` khi message mang dữ liệu nhạy cảm hoặc workflow có yêu cầu giới hạn người nhận. Một origin được allowlist **không làm nội dung message trở thành HTML an toàn**; vẫn phải chọn sink theo kiểu dữ liệu.

## 12. Client-side routing, query và fragment

Các single-page application thường dùng URL để quyết định route, tab, filter hoặc tiêu đề trang. Routing là use case hợp lệ, nhưng cần tách **route identifier** khỏi **raw template/HTML content**.

### 12.1. Chọn view theo enum

~~~javascript
const tabs = new Map([
  ["overview", document.querySelector("#overviewPanel")],
  ["activity", document.querySelector("#activityPanel")],
  ["settings", document.querySelector("#settingsPanel")]
]);

function showTabFromUrl() {
  const params = new URLSearchParams(location.search);
  const requestedTab = params.get("tab") ?? "overview";

  const selected = tabs.has(requestedTab) ? requestedTab : "overview";
  for (const [name, panel] of tabs) {
    panel.hidden = (name !== selected);
  }
}
~~~

URL chỉ **chọn trong các panel cố định**. Không dựng `"<div id='" + tab + "'>"` rồi gán vào `innerHTML`; không nạp script/module bất kỳ từ `tab`.

### 12.2. Decode đúng tầng rồi validate

`URLSearchParams` đã xử lý quy tắc percent encoding của query string. Nếu một layer khác lại gọi `decodeURIComponent` nhiều lần hoặc HTML-decode rồi render như markup, một chuỗi vốn là dữ liệu có thể trở thành cấu trúc sau biến đổi. Cần định nghĩa:

1. URL parser nào chịu trách nhiệm parse/percent decode?
2. Mỗi field có kiểu và độ dài nào?
3. Các transform có giữ nguyên semantics “data” không?
4. Sink cuối cùng có parse HTML/JS/URL lại không?

**Không dùng encoded input làm bằng chứng an toàn**. Phòng vệ ở sink cần được áp sau những transform trước khi kết quả tới interpreter.

### 12.3. Browser history API không phải sanitizer

`history.pushState`, `history.replaceState` và `location` thay đổi URL/state theo những quy tắc riêng; chúng không có trách nhiệm sanitize dữ liệu để render HTML. Một route state “đã lưu” vẫn cần safe sink nếu sau đó được hiển thị.

## 13. Storage, API và DOM data: “đã lưu” không có nghĩa trusted

Giả sử ứng dụng lưu ghi chú mà user nhập:

~~~javascript
localStorage.setItem("note", untrustedNote);
~~~

Rồi lần mở trang sau:

~~~javascript
// KHÔNG AN TOÀN: note vẫn là dữ liệu không tin cậy.
document.querySelector("#note").innerHTML =
  localStorage.getItem("note") ?? "";
~~~

Đây là đường **stored → DOM sink**. Việc note đã đi qua storage không làm nó thành HTML đáng tin.

Sửa:

~~~javascript
document.querySelector("#note").textContent =
  localStorage.getItem("note") ?? "";
~~~

### 13.1. Không coi localStorage là nơi chứa secret an toàn

Trong trường hợp XSS, script chạy trong origin có thể truy cập nhiều API và dữ liệu mà ứng dụng cho phép, bao gồm dữ liệu đọc được qua JavaScript. Vì vậy, ngoài việc sửa DOM sink, cần xem lại cách lưu token/PII, nguyên tắc ít quyền và các đường chia sẻ dữ liệu giữa ứng dụng cùng origin.

`HttpOnly` cookies có thể hạn chế JavaScript đọc trực tiếp cookie, nhưng **không làm XSS vô hại**: script ở origin hợp lệ vẫn có thể thực hiện hành động mà phiên đăng nhập cho phép nếu không có biện pháp bổ sung.

### 13.2. API trả JSON đúng content type vẫn có thể bị đưa vào HTML sai

~~~javascript
const response = await fetch("/api/profile");
const profile = await response.json();

// KHÔNG AN TOÀN nếu displayName có nguồn từ user.
document.querySelector("#profileName").innerHTML =
  profile.displayName;
~~~

Phản hồi JSON chỉ làm rõ **transport/data format**. Khi `profile.displayName` được đưa vào HTML parser, dữ liệu có thể trở thành cú pháp. Sửa bằng `textContent` và schema để tránh các type/value không mong muốn.

### 13.3. DOM dataset và attribute cũng là source

~~~javascript
const label = document.querySelector("#widget").dataset.label;
document.querySelector("#title").textContent = label ?? "";
~~~

`data-label` có thể được server render từ một nguồn khác hoặc được script cập nhật. Không dựa vào việc nó “đã ở trong DOM” để coi là HTML an toàn. Nếu chuyển tiếp sang URL, phải kiểm tra URL; nếu chuyển tiếp sang text, dùng text sink.

## 14. DOM clobbering: lỗi tên element có thể ảnh hưởng logic JavaScript

**DOM clobbering** là tình huống markup có thể tạo ra các phần tử/thuộc tính khiến code JavaScript vô tình đọc một DOM object hoặc giá trị không mong muốn qua tên `id`/`name` hay lookup implicit. Nó có thể trở thành mắt xích trong một chain XSS hoặc lỗi logic, đặc biệt khi ứng dụng cho phép một lượng HTML do user kiểm soát.

Ví dụ thiết kế dễ gây nhập nhằng:

~~~javascript
// RỦI RO khi global property có thể bị tác động bởi DOM.
const config = window.appConfig || { destination: "/home" };
navigateTo(config.destination);
~~~

Không suy rằng `window.appConfig` luôn là object cấu hình đáng tin nếu code không kiểm soát nguồn gán và môi trường DOM.

Tốt hơn:

~~~javascript
// Cấu hình tách khỏi global properties do DOM có thể chi phối.
const appConfig = Object.freeze({
  destination: "/home"
});

navigateTo(appConfig.destination);
~~~

Khi đọc DOM, dùng selector/reference đã biết và xác thực kiểu/trạng thái. Nếu có cho phép rich HTML, sanitizer cũng cần chính sách đối với `id`/`name` và các node/attribute có thể tác động tới code; tránh API dựa vào global object property từ markup.

**Phân biệt:** DOM clobbering không đồng nhất với DOM-based XSS. Nó có thể là **điều kiện hỗ trợ** dẫn đến một sink nguy hiểm. Không báo cáo mọi DOM clobbering là XSS nếu chưa có đường đến hành vi thực thi hoặc tác động bảo mật cụ thể.

## 15. Khi thật sự cần rich HTML: sanitization đúng ngữ cảnh

Có sản phẩm cần hiển thị nội dung rich text như bài viết, mô tả sản phẩm, ghi chú có chữ đậm hoặc một tập thẻ HTML giới hạn. Trong trường hợp này, `textContent` không đáp ứng đầy đủ nhu cầu; nhưng **không nên vì thế mà truyền raw HTML từ user vào `innerHTML`**.

Chiến lược an toàn hơn theo thứ tự ưu tiên:

1. Lưu nội dung thành **structured document/DSL** với component được allowlist; renderer tự tạo DOM bằng các node cố định.
2. Nếu phải nhận HTML, dùng **HTML sanitizer được bảo trì và có policy cấu hình** cho tags, attributes, URL schemes, DOM clobbering, SVG/MathML và custom elements.
3. Giới hạn nơi HTML được phép render; không tái sử dụng kết quả sanitize HTML để làm code, CSS, URL hoặc attribute source.
4. Kết hợp CSP/Trusted Types, validation và kiểm thử browser thực tế.
5. Không sửa chuỗi HTML đã sanitize bằng cách nối thêm dữ liệu chưa được bảo vệ.

### 15.1. Sử dụng DOMPurify để làm sạch HTML theo policy

DOMPurify là một thư viện phổ biến dành cho việc sanitize HTML/SVG/MathML trong những môi trường được hỗ trợ. Ví dụ minh họa dùng thư viện đã được cài đặt từ nguồn đáng tin và đúng runtime:

~~~javascript
import DOMPurify from "dompurify";

function renderApprovedRichText(container, rawHtml) {
  if (typeof rawHtml !== "string" || rawHtml.length > 10000) {
    throw new TypeError("Invalid HTML content");
  }

  const cleanHtml = DOMPurify.sanitize(rawHtml, {
    USE_PROFILES: { html: true },
    ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "br"],
    ALLOWED_ATTR: []
  });

  // Chỉ sử dụng HTML sink vì đây là chức năng rich HTML
  // có sanitizer/policy; với text thông thường, dùng textContent.
  container.innerHTML = cleanHtml;
}
~~~

**Giới hạn cần hiểu:**

- Sanitizer chỉ bảo vệ trong **cấu hình và ngữ cảnh được thiết kế**; không nên coi chuỗi `cleanHtml` là an toàn để đưa vào `eval`, CSS, JavaScript string hoặc URL.
- Nếu app dùng CSP **Trusted Types enforcement**, gán một string vào `innerHTML` có thể bị từ chối; hãy sử dụng **TrustedHTML policy** phù hợp như phần 16.
- Dùng một tập thẻ tối thiểu khi sản phẩm chỉ cần basic rich text. Trường hợp cần link, ảnh hoặc HTML phức tạp phải có URL/resource policy riêng.
- Thư viện và dependencies cần được cập nhật; nếu dùng DOMPurify phía server, phải đảm bảo DOM implementation/phiên bản hỗ trợ an toàn.
- Không xem sanitizer là biện pháp bảo vệ khỏi mọi lỗi authorization, data leakage, SSRF hoặc cạn kiệt tài nguyên.

### 15.2. Nếu cần link, phải kiểm tra cả link destination

Khi cho phép `<a href="...">`, bộ sanitize phải có chính sách scheme và thuộc tính tương ứng. Tùy use case, có thể phải giới hạn **origin** hoặc domain, không chỉ cấm các scheme nguy hiểm. Không dựa vào regex tự viết để parse HTML và xóa các thẻ bị cho là nguy hiểm.

### 15.3. “Sanitize rồi lại nối chuỗi” có thể tạo lỗi mới

~~~javascript
// KHÔNG NÊN: phần title chưa tin cậy được nối sau khi sanitize.
const cleanHtml = DOMPurify.sanitize(untrustedRichText);
container.innerHTML = cleanHtml + "<h2>" + untrustedTitle + "</h2>";
~~~

Giải pháp là tạo thêm heading bằng DOM API:

~~~javascript
const heading = document.createElement("h2");
heading.textContent = untrustedTitle;
container.append(heading);
~~~

Nếu cần dùng cả rich HTML đã sanitize, phải quản lý đúng sink và cấu hình Trusted Types. **Một giá trị được sanitize không làm các giá trị nối vào sau đó tự an toàn.**

## 16. Trusted Types: ràng buộc một số DOM sinks nhận giá trị đã được phê duyệt

**Trusted Types** là một cơ chế trình duyệt giúp hạn chế việc đưa **string tùy ý** trực tiếp vào một số sink nguy hiểm liên quan tới HTML và script. Khi được hỗ trợ và bật enforcement qua CSP, các sink như `innerHTML` có thể yêu cầu kiểu như `TrustedHTML` thay vì raw string.

Trusted Types không tự sanitize HTML. Nó buộc ứng dụng tạo giá trị thông qua **policy**; mức độ an toàn phụ thuộc logic trong policy đó.

### 16.1. Ví dụ tạo policy với sanitizer

~~~javascript
import DOMPurify from "dompurify";

const trustedPolicy = window.trustedTypes?.createPolicy(
  "app-html",
  {
    createHTML: (rawInput) => DOMPurify.sanitize(rawInput, {
      USE_PROFILES: { html: true },
      RETURN_TRUSTED_TYPE: false
    })
  }
);

function setRichHtml(element, rawInput) {
  if (typeof rawInput !== "string" ||
      rawInput.length > 10000) {
    throw new TypeError("Invalid HTML");
  }

  if (trustedPolicy) {
    element.innerHTML = trustedPolicy.createHTML(rawInput);
  } else {
    // Fallback vẫn dùng sanitizer; không fallback sang raw input.
    element.innerHTML = DOMPurify.sanitize(rawInput, {
      USE_PROFILES: { html: true }
    });
  }
}
~~~

**Giải thích:** `RETURN_TRUSTED_TYPE: false` được dùng trong callback `createHTML` vì callback dự kiến trả một string đã sanitize để policy tạo `TrustedHTML`. Ở cách tích hợp khác, DOMPurify có thể trả TrustedHTML trực tiếp khi được cấu hình và runtime hỗ trợ. Hãy chọn một cách tích hợp nhất quán theo phiên bản thực tế.

### 16.2. Ví dụ CSP mang tính minh họa

~~~http
Content-Security-Policy: script-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'; object-src 'none'; base-uri 'none'; require-trusted-types-for 'script'; trusted-types app-html
~~~

`{RANDOM_PER_RESPONSE}` là **ký hiệu minh họa**, không phải một nonce được phép dùng nguyên trong production. Mỗi response cần nonce đúng định dạng, khó đoán và được đưa tương ứng vào script được cho phép.

Trong những browser hỗ trợ Trusted Types enforcement, `require-trusted-types-for 'script'` hạn chế raw strings ở một tập sink. `trusted-types app-html` giới hạn tên policy được tạo. Không mở policy rộng rồi chỉ return raw input mà không sanitize: điều đó làm mất ý nghĩa kiểm soát.

### 16.3. Những giới hạn của Trusted Types

- **Browser support không đồng đều**; cần kiểm tra hỗ trợ và kế hoạch fallback. Không mặc định policy này được mọi trình duyệt áp dụng.
- Trusted Types chủ yếu nhắm đến **một số injection sinks**; không tự xác thực message origin, URL đích hoặc quyền dữ liệu.
- Một `TrustedHTML` được tạo bởi policy yếu vẫn có thể nguy hiểm.
- Không cấp quyền tạo policy tùy tiện cho những module không đáng tin.
- Không dùng một policy “bypass” chỉ để tắt lỗi mà không sửa data flow.
- Nên kiểm tra chính sách trên **Report-Only trước khi enforce** nếu ứng dụng có nhiều nơi gán `innerHTML` hợp lệ.

Đối với phần lớn text trong UI, **`textContent` vẫn là giải pháp đơn giản hơn TrustedHTML**.

## 17. CSP: giảm tác động XSS, không thay thế sửa source-to-sink

**Content Security Policy (CSP)** giúp browser giới hạn nguồn script và một số hoạt động nguy hiểm. Một chính sách `script-src` dùng nonce/hash phù hợp, không mở `unsafe-inline` và `unsafe-eval` nếu ứng dụng không cần, có thể hạn chế nhiều dạng script execution.

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'; object-src 'none'; base-uri 'none'
~~~

Đây là khung **minh họa**. Chính sách thực tế còn cần xem xét `connect-src`, `img-src`, `style-src`, `frame-ancestors`, `form-action` và các directive phù hợp với use case. Nonce phải được tạo mới ngẫu nhiên và chỉ dùng đúng script được cấp quyền.

### 17.1. Vì sao CSP không đủ một mình?

- Chính sách có thể cấu hình thiếu chặt hoặc bị nới rộng để tương thích legacy code.
- CSP không bảo đảm ngăn mọi **HTML injection, UI manipulation, data exfiltration** hoặc business-logic abuse.
- Không bảo vệ các sink ở mọi browser/runtime giống nhau.
- Không thay **authorization** hoặc URL policy.
- Nếu ứng dụng tiếp tục gán untrusted string vào `innerHTML`, lỗi trust boundary vẫn tồn tại dù một payload cụ thể bị chặn bởi CSP.

### 17.2. Triển khai từng bước

1. Kiểm kê inline scripts, event handlers và các sink HTML/JS.
2. Sửa những luồng có thể dùng text node hoặc DOM construction.
3. Áp dụng CSP **Report-Only** và quan sát violation reports.
4. Loại bỏ phụ thuộc `unsafe-inline`/`unsafe-eval`, chuyển script hợp lệ sang nonce/hash hoặc module nguồn tin cậy.
5. Thêm Trusted Types policy khi platform hỗ trợ và cần giảm nguy cơ từ HTML sinks còn tồn tại.
6. Enforce chính sách, kiểm thử trình duyệt mục tiêu và đo tác động khi rollout.
7. Không log nguyên URL chứa dữ liệu nhạy cảm trong báo cáo CSP nếu không cần thiết.

**CSP là defense in depth**, không phải cơ chế biến mọi string thành dữ liệu an toàn.

## 18. Hướng dẫn theo framework frontend

Framework thường tự động encode dữ liệu trong **text interpolation**, nhưng hầu hết đều có escape hatch cho raw HTML. Khi review DOM-based XSS, phải kiểm tra **đúng API và phiên bản**, không chỉ dựa vào tên framework.

### 18.1. React

React thông thường hiển thị text thông qua JSX expression dưới dạng text node:

~~~jsx
function ProfileName({ name }) {
  return <p>{name}</p>;
}
~~~

Với `name` là string, React escape text để tránh coi nó là raw markup. Ngược lại:

~~~jsx
// RỦI RO nếu htmlContent không có policy/sanitization.
function RichContent({ htmlContent }) {
  return (
    <div dangerouslySetInnerHTML={{ __html: htmlContent }} />
  );
}
~~~

`dangerouslySetInnerHTML` là đường bypass cơ chế text escaping. Chỉ dùng cho nhu cầu rich HTML có sanitizer/policy phù hợp. Đồng thời kiểm tra các props URL như `href` hoặc `src` theo contract; **việc JSX encode text không tự thay thế URL allowlist**.

### 18.2. Vue

Interpolation thường render text:

~~~vue
<template>
  <p>{{ displayName }}</p>
</template>
~~~

Chỉ thị `v-html` cho phép đưa nội dung thành HTML:

~~~vue
<!-- RỦI RO nếu htmlContent chưa được kiểm soát. -->
<template>
  <div v-html="htmlContent"></div>
</template>
~~~

Không đưa raw HTML từ user vào `v-html`. Nếu cần rich text, dùng component structure hoặc sanitizer chính thức và kiểm tra lại phiên bản/cấu hình.

### 18.3. Angular

Angular template interpolation như:

~~~html
<p>{{ displayName }}</p>
~~~

thường đưa dữ liệu vào text context. Angular cũng có cơ chế sanitization cho một số binding context, nhưng **không nên suy rằng mọi context và mọi bypass method đều an toàn**. Đặc biệt các API như `DomSanitizer.bypassSecurityTrustHtml` biểu thị **developer chủ động tin một giá trị**; không gọi chúng trên dữ liệu chưa tin cậy chỉ để bỏ cảnh báo.

Khi cần HTML, dùng cơ chế framework với policy rõ, kiểm tra phiên bản và không bỏ qua sanitizer bằng cách tự coi raw source là trusted.

### 18.4. Svelte

Text interpolation thông thường:

~~~svelte
<p>{displayName}</p>
~~~

Svelte cũng có cú pháp raw HTML:

~~~svelte
<!-- RỦI RO nếu rawHtml đến từ nguồn chưa tin cậy. -->
<div>{@html rawHtml}</div>
~~~

Đây là sink cần review và sanitization/capability policy nếu thật sự phải dùng.

### 18.5. Web components, template literals và thư viện DOM

Bất kỳ helper nào cuối cùng gọi `innerHTML` hoặc tạo markup từ template literal có nội suy raw user data đều cần kiểm tra. Với thư viện có cơ chế **text binding** hoặc template parts được escape mặc định, hãy ưu tiên chúng và tránh các directive tương đương `unsafeHTML`.

**Quy tắc chung:** Framework giúp tránh nhiều lỗi mặc định, nhưng **escape hatch + untrusted source** vẫn là sự kết hợp cần threat modeling.

## 19. Case study: tìm kiếm có highlight mà không cần innerHTML

Một trang tìm kiếm hiển thị kết quả với từ khóa được tô đậm. Cách làm dễ gặp nhưng không an toàn:

~~~javascript
// KHÔNG AN TOÀN: resultText hoặc term có thể chưa tin cậy.
preview.innerHTML =
  resultText.replace(term, "<mark>" + term + "</mark>");
~~~

Nếu `resultText` hoặc `term` chứa markup, gán HTML có thể biến dữ liệu thành DOM nodes ngoài ý muốn. Thay bằng DOM construction.

### 19.1. Cách tạo highlight an toàn

~~~javascript
function highlightFirstMatch(container, fullText, term) {
  if (typeof fullText !== "string" ||
      typeof term !== "string") {
    throw new TypeError("Expected strings");
  }
  if (fullText.length > 10000 || term.length > 100) {
    throw new RangeError("Input is too large");
  }

  if (term === "") {
    container.textContent = fullText;
    return;
  }

  const position = fullText.indexOf(term);
  if (position === -1) {
    container.textContent = fullText;
    return;
  }

  const before = document.createTextNode(
    fullText.slice(0, position)
  );
  const mark = document.createElement("mark");
  mark.textContent = fullText.slice(
    position, position + term.length
  );
  const after = document.createTextNode(
    fullText.slice(position + term.length)
  );

  container.replaceChildren(before, mark, after);
}
~~~

Ví dụ này chỉ tô **lần xuất hiện đầu tiên** và so sánh case-sensitive để tập trung vào ranh giới dữ liệu–HTML. Hệ thống thật có thể cần Unicode-aware search, nhiều kết quả và accessibility, nhưng vẫn có thể làm bằng các node do code tạo, **không cần nối HTML từ raw input**.

### 19.2. Bất biến quan trọng

- `term` chỉ quyết định **nội dung text được tô**, không quyết định tag/attribute.
- Tag `mark` là hằng số từ developer.
- `fullText` là text, không được HTML parse.
- Nếu không tìm thấy term, dữ liệu vẫn chỉ vào `textContent`.
- Không cần blacklist ký tự `<`, `>`, dấu nháy hay dấu sao trong term.

## 20. Một tình huống khác: thông báo từ iframe

Giả sử một iframe chứa widget gửi trạng thái đơn hàng về ứng dụng cha. Ứng dụng muốn hiển thị `"Đã xử lý"`, không muốn widget tự cung cấp HTML hoặc gọi action tùy ý.

Một contract tốt:

~~~json
{
  "type": "order-status",
  "orderId": "ORD-123",
  "status": "processed"
}
~~~

Các bước:

1. Kiểm tra `event.origin` và `event.source` theo iframe mong đợi.
2. Validate object schema và độ dài/ký tự nếu cần.
3. Xác minh `orderId` tương ứng đơn hàng mà viewer có quyền xem.
4. Allowlist `status` như `pending`, `processed`, `failed`.
5. Map status sang **message text do ứng dụng định nghĩa**.
6. Gán qua `textContent`, không qua HTML parsing.

~~~javascript
const STATUS_TEXT = Object.freeze({
  pending: "Đang xử lý",
  processed: "Đã xử lý",
  failed: "Không thành công"
});

function applyStatusMessage(data, target) {
  if (!data || data.type !== "order-status" ||
      !Object.hasOwn(STATUS_TEXT, data.status)) {
    throw new TypeError("Unsupported message");
  }

  // Authorization cho orderId phải được kiểm tra ở layer riêng.
  target.textContent = STATUS_TEXT[data.status];
}
~~~

**Origin verification không thay authorization.** Một iframe thuộc origin hợp lệ không có nghĩa được chọn bất kỳ order ID; và một message đã được authorize vẫn phải qua safe sink khi render.

## 21. Defense in depth cho DOM-based XSS

| Lớp phòng vệ | Mục đích | Giới hạn |
| --- | --- | --- |
| **Safe DOM sinks** | Giữ dữ liệu như text/node/value | Không tự kiểm tra URL hoặc quyền truy cập. |
| **Schema/type validation** | Chặn kiểu, độ dài, enum hoặc cấu trúc sai | Không biến `innerHTML` với raw string thành an toàn. |
| **Context-specific encoding** | Bảo vệ ngữ pháp của sink đích | Cần áp đúng context và đúng thời điểm. |
| **HTML sanitization** | Cho phép tập HTML giới hạn khi nghiệp vụ cần | Không thay URL/SSRF/authorization policy; cần cấu hình đúng. |
| **Trusted Types** | Giảm raw string đi vào một số injection sinks | Hỗ trợ browser có giới hạn, policy có thể viết sai. |
| **CSP** | Hạn chế khả năng script execution | Không sửa data flow và không chặn mọi HTML/UI attack. |
| **Message origin/source checks** | Thu hẹp nguồn event/message | Nội dung vẫn cần schema và safe sink. |
| **Authorization** | Ngăn đọc/ghi dữ liệu ngoài actor/tenant/action | Không thay thế phòng chống XSS. |
| **Least privilege/secret handling** | Giảm hậu quả của script chạy ngoài ý muốn | Không bảo đảm ứng dụng miễn nhiễm khi đã XSS. |
| **Tests/monitoring** | Phát hiện regression và route ít được dùng | Không thay sửa lỗ hổng ở source-to-sink. |

### 21.1. Ưu tiên sửa nguyên nhân hơn lọc payload

Nếu chỉ muốn hiển thị text, một PR đổi:

~~~javascript
element.innerHTML = userValue;
~~~

thành:

~~~javascript
element.textContent = userValue;
~~~

có thể loại bỏ **cả một lớp vấn đề HTML interpretation tại sink**. Cách này mạnh hơn việc thêm nhiều regex nhằm loại bỏ `<script>` hay `onerror`, vì browser hỗ trợ nhiều cú pháp HTML/attribute/encoding khác nhau.

### 21.2. Không dùng WAF làm bảo vệ chính

DOM-based XSS có thể dùng fragment không được gửi trong HTTP request, data trong storage hoặc cross-window message. Vì vậy một WAF ở server **có thể không nhìn thấy nguồn thực sự đi vào DOM sink**. WAF, HTTP validation và logging có thể hỗ trợ, nhưng không thay code review và sửa client-side sink.

### 21.3. Giảm tác động nếu XSS vẫn xảy ra

Ứng dụng nên tránh giữ secrets trong JS-accessible storage khi không cần; dùng cơ chế session, CSRF defense, authorization và API permissions phù hợp. CSP hạn chế script theo chính sách, còn logging/audit giúp theo dõi hành động bất thường. Tuy nhiên **XSS chạy trong context origin hợp lệ có thể tận dụng nhiều quyền của phiên**, nên không được xem các lớp này là lý do trì hoãn sửa sink.

## 22. Kiểm thử: ưu tiên bất biến dữ liệu không bị HTML parse

Kiểm thử trong môi trường phát triển, staging hoặc hệ thống được phép. Không cần chứng minh bằng việc làm lộ dữ liệu: có thể đo **DOM structure**, event flow, CSP violation và việc gọi API ngoài dự kiến.

### 22.1. Ma trận source-to-sink

| Ca thử | Đầu vào | Kết quả cần chứng minh |
| --- | --- | --- |
| Query chứa ký tự HTML | `?name=<b>Alice</b>` | Text được hiển thị literal, không tạo element `b` do dữ liệu. |
| Fragment chứa markup | `#name=<img ...>` | Không sinh element/handler ngoài cấu trúc đã định. |
| Giá trị chứa dấu nháy | String có `'` và `"` | Không thay đổi HTML attribute hoặc JS source. |
| Unicode và dấu ngoặc | Emoji, ký tự đặc biệt, ký tự kết hợp | Không làm mất text hoặc biến thành markup. |
| Query đã percent-encode | Encoded input qua router | Sau parse vẫn được đưa vào safe sink. |
| Stored data | API trả note/profile string | Client không đưa nó vào raw HTML. |
| localStorage | Giá trị cũ chứa markup | Không thành element khi reload. |
| postMessage origin lạ | Message giả gửi từ origin khác | Không cập nhật DOM hoặc state. |
| postMessage đúng origin, schema sai | Payload thiếu type/field | Bị từ chối trước sink. |
| URL bất thường | Scheme/host ngoài allowlist | Không gắn link/điều hướng. |
| Rich HTML hợp lệ | `<strong>Hi</strong>` | Chỉ tạo những thẻ/attribute được policy cho phép. |
| Rich HTML có handler | HTML chứa event attribute | Sanitizer loại bỏ active construct theo policy. |
| Framework raw HTML directive | Prop user đưa vào raw HTML | Không bypass sanitizer/approval. |
| Trusted Types enforcement | Attempt gán raw string vào sink được bảo vệ | Bị chặn ở browser hỗ trợ; app hợp lệ dùng policy. |
| CSP | Script inline trái policy | Không được thực thi, có báo cáo phù hợp. |
| DOM clobbering | HTML có id/name trùng tên cấu hình | Không thay đổi object config/quyền/sink. |
| Cross-tenant data | Profile/note của tenant B | User A không đọc/sửa được B, dù markup đã an toàn. |

### 22.2. Unit test cho safe DOM construction

~~~javascript
function testShowLogin() {
  const target = document.createElement("div");
  const userInput = "<img src=x onerror=alert(1)>";

  showLogin(target, userInput);

  const strong = target.querySelector("strong");
  if (!strong) throw new Error("Missing strong element");
  if (strong.textContent !== userInput) {
    throw new Error("Text content changed");
  }
  if (target.querySelector("img") !== null) {
    throw new Error("Untrusted markup became an image");
  }
}
~~~

Test này dựa vào hàm `showLogin` ở phần 8. Nó kiểm tra **cấu trúc DOM** thay vì đợi alert xuất hiện. Test môi trường jsdom hoặc mô phỏng DOM có thể giúp xác nhận shape, nhưng **không thay thế browser integration test** cho CSP, URL behavior và HTML parsing cụ thể.

### 22.3. Integration test với trình duyệt thật

Ví dụ dùng Playwright (các đường dẫn và selectors là giả định minh họa, cần điều chỉnh cho ứng dụng):

~~~javascript
import { test, expect } from "@playwright/test";

test("profile fragment is displayed as text", async ({ page }) => {
  const sample = "<b>Untrusted</b>";
  const fragment = "#name=" + encodeURIComponent(sample);

  await page.goto(
    "http://localhost:3000/profile" + fragment
  );

  const target = page.locator("#welcome");
  await expect(target).toContainText(sample);
  await expect(target.locator("b")).toHaveCount(0);
});

test("unapproved URL is rejected", async ({ page }) => {
  await page.goto("http://localhost:3000/links");

  // Điều chỉnh test fixture theo API của ứng dụng.
  const decision = await page.evaluate(() => {
    try {
      validateHelpLink("javascript:alert(1)");
      return "allowed";
    } catch {
      return "rejected";
    }
  });

  expect(decision).toBe("rejected");
});
~~~

**Lưu ý về tính tự chứa của test:** hai test này phụ thuộc app có route và hàm `validateHelpLink` truy cập được từ trang test. Đối với E2E thực tế, nên kích hoạt UI/API công khai thay vì gọi trực tiếp global helper không tồn tại trên production page. Mục tiêu ở đây là minh họa các **bất biến quan sát được**: text hiển thị, node không được sinh và URL ngoài chính sách bị từ chối.

### 22.4. Test trường hợp render nhiều bước

Một số lỗi chỉ lộ khi chuỗi đã qua nhiều transformation:

~~~text
URLSearchParams
   -> router state
   -> localStorage
   -> shared formatting helper
   -> framework component
   -> raw HTML directive
~~~

Cần kiểm tra **toàn bộ đường đi thực tế**. Unit test ở formatter không chứng minh component ở cuối không dùng `innerHTML`. Thiết kế test mô phỏng cả route thay đổi, refresh, message event và data fetch.

### 22.5. Kiểm tra side effects thay vì chỉ HTTP status

Một HTTP 200/400 không đủ để kết luận trình duyệt có hay không chạy code/điều hướng ngoài ý muốn. Integration test nên ghi nhận:

- DOM nodes/attributes thực tế sau render.
- Browser console và CSP/Trusted Types violations.
- Navigation hoặc network requests ngoài allowlist.
- Hành động API bị gọi ngoài dự kiến trong phiên test.
- Tương tác giữa các frame/origin và message source.

Với các hệ thống phức tạp, dùng browser security test harness và dữ liệu giả để tránh gây tác động lên dữ liệu thật.

## 23. Rà soát code: tìm nguồn rồi theo đến sink

Tìm kiếm tên API là bước đầu, nhưng phải dựng lại **luồng dữ liệu**.

### 23.1. Điểm bắt đầu nên kiểm kê

**Sources:**

~~~text
location.hash / location.search / location.pathname
document.URL / document.referrer
window.name / postMessage event.data
localStorage / sessionStorage / cookies
fetch / XMLHttpRequest / WebSocket data
DOM input.value / dataset / third-party SDK
~~~

**Sinks:**

~~~text
innerHTML / outerHTML / insertAdjacentHTML
document.write / DOMParser.parseFromString
eval / Function / string timers
event-handler attributes
href / srcdoc / navigation APIs
framework raw-HTML features
HTML-to-PDF / rich-preview adapters
~~~

Danh sách này **không đầy đủ cho mọi browser/framework**. Một thư viện có thể bọc `innerHTML` bên trong helper tên `renderContent`; cần xem implementation hoặc theo dõi runtime sink.

### 23.2. Các câu hỏi review quan trọng

1. Input này có thể đến từ URL do người khác chia sẻ hoặc API data do user nhập không?
2. Nó đã qua decode, storage, interpolation hoặc transform nào?
3. Sink đang yêu cầu **text, HTML, URL, CSS hay JavaScript**?
4. Có safe API cho cùng tính năng không?
5. Nếu rich HTML bắt buộc, sanitizer/policy có được kiểm thử và dùng **sát sink** không?
6. Có gán dữ liệu vào `href`, `srcdoc`, `onclick` hoặc tên attribute động không?
7. `postMessage` có kiểm tra origin/source/schema và authorization không?
8. Framework có sử dụng raw HTML directive/escape hatch không?
9. CSP/Trusted Types có enforce thực sự hay chỉ báo cáo/cấu hình trên một số trình duyệt?
10. Có browser route, preview, Shadow DOM, iframe hoặc legacy widget chưa được test không?
11. Dữ liệu từ database/storage có bị render lần hai như HTML/template không?
12. Khi lỗi parse hoặc thiếu field, có fallback sang `innerHTML` “cho nhanh” không?

### 23.3. Kết quả mong muốn của một bản sửa

Một PR tốt nên chứng minh ít nhất:

- Không còn raw untrusted data đi tới unsafe sink ở đường đang sửa.
- Trường dữ liệu đúng kiểu, đúng giới hạn và đúng quyền.
- Giao diện vẫn hoạt động với text có ký tự đặc biệt.
- URL/HTML phức tạp, nếu được cho phép, có policy cụ thể.
- Regression tests chạy trên những nguồn thực sự có thể bị kiểm soát.
- Không mở thêm khả năng nguy hiểm qua sanitizer bypass hoặc Trusted Types default policy lỏng lẻo.

## 24. Ứng cứu và phòng ngừa tái diễn

Khi phát hiện một đường DOM-based XSS:

1. **Xác định source và sink chính xác:** URL fragment, query, message hoặc dữ liệu lưu; cuối cùng vào `innerHTML`, JS evaluation, URL attribute hay API nào?
2. **Đánh giá khả năng kiểm soát:** ai có thể đưa dữ liệu vào source, nạn nhân phải thực hiện thao tác gì, có cần quyền không?
3. **Đánh giá impact:** script có thể thực hiện hành động nào trong origin, truy cập dữ liệu JS-readable nào, có network/destination nào?
4. **Khoanh vùng:** nếu cần, tạm tắt tính năng preview/rich content hoặc giới hạn route dễ bị tác động.
5. **Sửa root cause:** thay bằng safe sink, hoặc sanitizer/capability policy nếu bắt buộc render rich HTML.
6. **Rà soát cùng pattern:** tìm nơi khác gọi cùng wrapper hoặc component raw HTML.
7. **Tăng phòng vệ:** CSP/Trusted Types khi phù hợp, giảm dữ liệu nhạy cảm trong frontend, kiểm soát message/URL.
8. **Thêm regression tests:** kiểm tra DOM structure, URL, message và dữ liệu stored.
9. **Theo dõi:** audit sự kiện bất thường và xử lý báo cáo bảo mật theo chính sách tổ chức.

Một payload thử nghiệm không đủ để xác định phạm vi ảnh hưởng. Cần xét **context, quyền, tương tác và browser behavior thực tế**, nhưng cũng không nên xem việc thiếu một `alert()` là bằng chứng hoàn toàn an toàn.

## 25. Những ngộ nhận thường gặp

**“Server không phản chiếu dữ liệu nên không thể có XSS.”** DOM-based XSS có thể xuất hiện hoàn toàn trong client-side code sau khi nhận fragment, message hoặc stored data.

**“Đã dùng JSON API nên không còn XSS.”** JSON là format dữ liệu. JavaScript có thể lấy string từ JSON rồi gán vào `innerHTML`.

**“String đã được URL-encode là an toàn cho HTML.”** URL encoding không thay thế HTML sink safety. Sau khi parse/decode, dữ liệu vẫn có thể bị HTML parser diễn giải.

**“Chỉ cần chặn `<script>`.”** Nhiều HTML/DOM constructs và các JS/URL sinks khác không cần một script tag được chèn trực tiếp. Chặn token bằng regex không phải sửa nguyên nhân.

**“innerHTML không chạy script tag nên luôn an toàn.”** Không. Một số script element không chạy khi được chèn theo cách đó, nhưng event handlers/active markup và các hành vi khác vẫn có thể nguy hiểm.

**“setAttribute luôn là safe sink.”** Phụ thuộc tên attribute: `title` khác `onclick`, `href` hoặc `srcdoc`.

**“Chỉ cần dùng textContent một chỗ là toàn app an toàn.”** Giá trị có thể đi đến nhiều sink khác; cần kiểm tra mọi đường dữ liệu quan trọng.

**“Dùng framework hiện đại thì không có XSS.”** Framework thường escape text mặc định nhưng có raw HTML directives, URL bindings và các escape hatches cần kiểm soát.

**“CSP hoặc Trusted Types thay thế sanitization.”** Không. CSP là lớp hạn chế thực thi; Trusted Types kiểm soát đường tạo trusted values ở một số sinks. Policy/sanitization vẫn phải đúng.

**“DOMPurify làm mọi string an toàn trong mọi context.”** Không. Sanitization HTML không biến text thành URL, CSS hoặc JS an toàn; cấu hình và output context phải đúng.

**“Nếu postMessage đến từ origin allowlist thì có thể dùng data làm HTML.”** Không. Origin/source check và schema validation khác với HTML sink safety.

**“Dữ liệu trong localStorage là do ứng dụng tự ghi nên trusted.”** Dữ liệu có thể bắt nguồn từ user hoặc script khác; qua storage không tự được làm sạch.

**“Lỗi hiển thị HTML chưa chạy JS thì không cần quan tâm.”** HTML injection vẫn có thể sửa UI, link hoặc form, dẫn đến phishing/khả năng khác; cần đánh giá tác động và kiểm soát.

**“XSS chỉ nguy hiểm vì đọc cookie.”** Script trong origin có thể thực hiện nhiều hành động mà phiên cho phép, đọc các dữ liệu JS-readable và tương tác với API; HttpOnly cookie không loại bỏ mọi hậu quả.

**“Không xuất hiện alert trong test nên đã sửa XSS.”** Phải kiểm tra cấu trúc DOM, script execution paths, network/navigation và các browser/context có liên quan.

## 26. Checklist trước khi merge

1. **Source:** Có đọc URL query/fragment/path, message, storage, referrer, API data hay DOM dataset không?
2. **Data flow:** Có biến đổi, decode hoặc lưu lại dữ liệu rồi đưa tới sink khác không?
3. **Sink:** Có `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval` hoặc raw HTML directive?
4. **Text first:** Nếu chỉ hiển thị text, đã dùng `textContent` hoặc text node?
5. **DOM construction:** Cấu trúc HTML do code tạo bằng `createElement`/`append` thay vì ghép markup?
6. **HTML needed:** Nếu rich text thật sự cần, có sanitizer được bảo trì và allowlist thẻ/attribute?
7. **Post-sanitize:** Có tránh thêm raw string sau sanitize hoặc render lại dữ liệu như source?
8. **URL:** Đã parse và allowlist protocol/host/origin/path trước link/navigation/fetch?
9. **Dynamic attribute:** Có cấm client quyết định `on...`, `srcdoc` hoặc attribute name bất kỳ?
10. **Messages:** `postMessage` có exact origin/source/schema checks, targetOrigin đúng?
11. **Storage:** Dữ liệu từ local/session storage được coi là untrusted ở mỗi render?
12. **Framework:** Có dùng escape hatch như `dangerouslySetInnerHTML`, `v-html`, `{@html}` hoặc bypass sanitizer?
13. **DOM clobbering:** Có dựa vào named globals bị markup ảnh hưởng hoặc property không được xác thực?
14. **CSP:** Có policy hạn chế script/inline/eval, được kiểm thử theo browser?
15. **Trusted Types:** Nếu áp dụng, policy có sanitize thật, không tạo default bypass?
16. **Authz:** Actor/tenant/resource/action được server kiểm tra độc lập với safe rendering?
17. **Secrets:** Có giảm dữ liệu/token JS-readable và giới hạn quyền API?
18. **Quota:** Đã giới hạn kích thước input/rich HTML/output và tài nguyên rendering?
19. **Testing:** Có test text chứa HTML, fragments, messages, storage, URL, framework và rich HTML?
20. **Monitoring:** Có quan sát CSP/Trusted Types violations và browser/network side effects mà không log PII?
21. **Regression:** Đường render khác dùng cùng component/helper có được rà soát?
22. **Context:** Có phân biệt text, HTML, URL, JS, CSS và parser thứ hai?
23. **Failure mode:** Nếu sanitize/parse lỗi, có fail closed thay vì dùng raw `innerHTML`?
24. **Dependencies:** Sanitizer/framework/browser support và security updates có được kiểm soát?

## 27. Câu hỏi ôn tập

**Câu 1.** Vì sao một trang có thể có DOM-based XSS dù server trả HTML tĩnh và không phản chiếu fragment trong response?

**Trả lời:** JavaScript phía client có thể đọc `location.hash` rồi đưa nó vào `innerHTML` hoặc một sink khác. Chính browser code biến dữ liệu fragment thành cú pháp, không cần server phản chiếu giá trị.

**Câu 2.** Sự khác biệt quan trọng nhất giữa `textContent` và `innerHTML` là gì?

**Trả lời:** `textContent` xử lý nội dung như text node; `innerHTML` dùng HTML parser để tạo DOM từ markup string. Với dữ liệu chỉ cần hiển thị literal, `textContent` là lựa chọn ưu tiên.

**Câu 3.** JSON response đã đúng schema có thể tạo DOM-based XSS không?

**Trả lời:** Có, nếu một string trong JSON được lấy ra rồi đưa vào HTML/JS sink không an toàn. Data format và schema không tự bảo vệ sink khi nó diễn giải giá trị như markup.

**Câu 4.** Dùng `setAttribute("href", value)` thay `innerHTML` đã xử lý mọi rủi ro chưa?

**Trả lời:** Chưa. `href` là URL-bearing attribute; cần parse URL và enforce scheme/origin/resource policy. `setAttribute` an toàn hay không phụ thuộc **attribute và ngữ nghĩa giá trị**.

**Câu 5.** Nếu `postMessage` kiểm tra đúng `event.origin`, có được gán `event.data` vào `innerHTML` không?

**Trả lời:** Không mặc định. Origin check kiểm soát nguồn event; vẫn cần schema/authorization và safe sink. Nên dùng `textContent` nếu message chỉ chứa text.

**Câu 6.** Tại sao Trusted Types không tự thay HTML sanitizer?

**Trả lời:** Trusted Types buộc giá trị cho một số sink được tạo qua policy; nó không bảo đảm policy làm sạch đúng. Cần sanitizer/capability policy đáng tin và kiểm thử browser tương ứng.

**Câu 7.** Một ứng dụng React dùng JSX `{name}` an toàn cho text; có thể đưa cùng `name` vào `dangerouslySetInnerHTML` không?

**Trả lời:** Không. JSX text interpolation và raw HTML có sink semantics khác nhau. `dangerouslySetInnerHTML` cần rich HTML policy/sanitization nếu bắt buộc dùng; không chuyển string untrusted tùy ý vào đó.

**Câu 8.** Vì sao nên test hai node: một text chứa literal `<b>` và một DOM query không tìm thấy element `b` được tạo từ input?

**Trả lời:** Vì đó là bằng chứng **input giữ vai trò dữ liệu** và không bị HTML parser tạo markup. Test chỉ kiểm tra có alert hay không có thể bỏ sót những cách thực thi hoặc UI manipulation khác.

## 28. Ghi nhớ

**DOM-based XSS xảy ra ở ranh giới nơi JavaScript đưa dữ liệu chưa tin cậy vào một DOM/JavaScript/URL sink có khả năng diễn giải nó như cú pháp.** URL fragment, query, storage, API response, `postMessage` hay DOM dataset đều có thể là nguồn; việc dữ liệu đã qua JSON, server hoặc cache không biến nó thành HTML an toàn.

**Phòng vệ ưu tiên là chọn đúng API để giữ dữ liệu là dữ liệu:** `textContent`, text nodes và `createElement` cho giao diện thông thường; URL parser và allowlist cho điều hướng; schema/origin checks cho message; structured renderer hoặc HTML sanitizer có policy rõ khi thật sự cần rich HTML. Trusted Types, CSP, ít quyền, authorization và kiểm thử browser là các lớp hỗ trợ, **không thay việc loại bỏ đường source → unsafe sink**. Nguyên tắc này thống nhất với toàn bộ module injection prevention: **nguồn thấp tin cậy không được tự quyết định cú pháp, hành vi hay quyền của interpreter**.
