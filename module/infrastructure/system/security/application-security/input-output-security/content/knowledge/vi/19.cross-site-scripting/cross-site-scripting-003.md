# DOM XSS do client đọc source và dùng unsafe sink

DOM-based Cross-Site Scripting (DOM XSS) xảy ra khi JavaScript phía trình duyệt lấy dữ liệu có thể bị attacker kiểm soát, xử lý dữ liệu đó không an toàn rồi đưa vào một API khiến trình duyệt diễn giải nó thành HTML, JavaScript hoặc một URL nguy hiểm. Lỗ hổng có thể tồn tại ngay cả khi server chỉ trả về một trang HTML tĩnh và không phản chiếu input vào response. JavaScript trong trang tự đọc dữ liệu từ URL, DOM, storage hoặc message rồi đưa dữ liệu vào một unsafe sink.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học thuộc chương **Cross-site scripting** và tập trung vào data flow từ source đến sink trong trình duyệt. Cần nhận diện nguồn dữ liệu không tin cậy, theo dõi các phép biến đổi, xác định sink có thể diễn giải dữ liệu thành mã và chọn API an toàn theo mục đích. Validation hoặc encode ở server không tự bảo vệ một luồng DOM XSS nếu client sau đó lại diễn giải dữ liệu như HTML hay JavaScript.

## 1. DOM XSS khác gì XSS phản chiếu hoặc lưu trữ?

XSS là tình huống nội dung không tin cậy khiến trình duyệt thực thi mã trong origin của ứng dụng hoặc thay đổi trang theo cách có thể gây hại cho người dùng. Có thể phân loại theo đường dữ liệu:

- **Reflected XSS:** input từ request được server đưa vào response không an toàn; trình duyệt nhận trang có nội dung nguy hiểm.
- **Stored XSS:** nội dung không tin cậy được lưu lại rồi server hoặc client hiển thị không an toàn cho người dùng khác.
- **DOM XSS:** JavaScript phía client đọc dữ liệu từ một source, biến đổi dữ liệu rồi đưa vào sink nguy hiểm. Server không nhất thiết phải chèn dữ liệu đó vào HTML response.

Các loại này có thể cùng xuất hiện trong một ứng dụng. Một giá trị lưu trong database có thể được API trả về rồi client đưa vào innerHTML; đây vừa là dữ liệu stored vừa là DOM sink không an toàn. Tên loại lỗ hổng giúp lần theo đường dữ liệu, nhưng cách khắc phục vẫn phải xử lý đúng source, transformation và sink.

DOM XSS thường khó phát hiện nếu chỉ xem response HTML ban đầu. Nội dung có thể được tạo sau khi JavaScript chạy, sau khi người dùng bấm một liên kết, nhận message hoặc mở một route cụ thể. Vì vậy, cần kiểm tra cả mã client và DOM runtime.

## 2. Mô hình source → transformation → sink

Một cách phân tích thực tế là lần theo ba phần:

1. **Source:** nơi JavaScript nhận dữ liệu có thể bị kiểm soát từ bên ngoài hoặc từ trạng thái có nguồn gốc không tin cậy.
2. **Transformation:** thao tác parse, decode, nối chuỗi, chuẩn hóa, validate hoặc serialize dữ liệu trên đường đi.
3. **Sink:** API mà trình duyệt dùng để diễn giải hoặc thực hiện dữ liệu, ví dụ parser HTML, JavaScript engine, navigation hoặc CSS parser.

~~~mermaid
flowchart LR
    A["Source không tin cậy"] --> B["Parse / validate theo semantics"]
    B --> C["Biến đổi dữ liệu"]
    C --> D{"Sink cuối"}
    D -->|"textContent"| E["Hiển thị như văn bản"]
    D -->|"innerHTML / eval"| F["Unsafe: diễn giải thành markup hoặc code"]
    D -->|"href / location"| G["Kiểm tra URL policy"]
    F --> H["DOM XSS có thể xảy ra"]
    G --> I["Navigation theo policy"]
~~~

Không phải mọi source đều chắc chắn do attacker điều khiển trong mọi ứng dụng. Cần xác định attacker có thể tác động đến giá trị bằng cách nào, qua route, link, storage, message, nội dung API hay một tính năng khác. Nhưng mặc định, dữ liệu đi qua ranh giới tin cậy cần được xem là không tin cậy cho đến khi ứng dụng xác minh nguồn và semantics.

### 2.1. Các source thường gặp

| Source phía client | Ví dụ dữ liệu | Cần kiểm tra |
|---|---|---|
| URL query | search term, filter, redirect target | Người dùng có thể tạo link với giá trị tùy ý; parser query có thể đã decode. |
| URL fragment | route state, tab, anchor hoặc dữ liệu phía client | Fragment thường không gửi đến server nhưng JavaScript có thể đọc trực tiếp. |
| Pathname | route hoặc tên tài nguyên | Router có thể đã decode/normalize; không decode lại mù quáng. |
| document.referrer | URL của trang trước | Có thể thiếu, bị giới hạn hoặc do trang ngoài kiểm soát. |
| window.name | dữ liệu tồn tại qua điều hướng trong một số luồng | Có thể mang giá trị từ trang khác; không coi là trusted state. |
| postMessage event.data | message từ frame hoặc window khác | Kiểm tra origin, source window và schema message. |
| localStorage / sessionStorage | cài đặt, bản nháp, nội dung đã lưu | Script cùng origin có thể ghi; XSS trước đó cũng có thể đầu độc dữ liệu. |
| IndexedDB | record phía client | Dữ liệu có thể đến từ API, import hoặc script cùng origin. |
| DOM attributes / form fields | data-* attribute, input value, nội dung phần tử | Có thể được sửa bởi người dùng, extension hoặc script khác. |
| API response | tên, mô tả, comment, nội dung rich text | Server có thể lưu dữ liệu do người dùng khác gửi; cần output handling ở client. |
| Clipboard / drag-and-drop / file metadata | văn bản, tên tệp, nội dung được dán | Nguồn ngoài ứng dụng, có thể chứa ký tự hoặc markup tùy ý. |

Source không trở nên an toàn chỉ vì dữ liệu được đọc từ DOM hoặc storage. Ví dụ, nội dung trong data attribute có thể đã được tạo từ một API response không tin cậy; localStorage có thể chứa dữ liệu do phiên trước ghi; postMessage có thể đến từ một origin không được phép.

### 2.2. Transformation không tự động làm dữ liệu an toàn

Các thao tác như trim, lowercase, decodeURIComponent, JSON.parse, replace hoặc nối chuỗi thường chỉ thay đổi biểu diễn hoặc kiểu dữ liệu. Chúng không chứng minh giá trị an toàn cho HTML hay JavaScript.

Ví dụ:

- URLSearchParams trả về query value đã được decode theo form semantics; không nên decode lần hai nếu không có hợp đồng cụ thể.
- JSON.parse biến JSON text thành dữ liệu object; không biến string field thành HTML an toàn.
- HTML entity decoding có thể khôi phục ký tự có ý nghĩa cú pháp; không dùng nó như bước làm sạch chung.
- Regex loại bỏ một vài chuỗi đáng ngờ có thể bỏ sót cách diễn giải khác của browser parser.
- Validation theo allowlist nghiệp vụ có thể cho phép một dấu nháy hoặc dấu góc nhọn trong tên hiển thị; khi render vẫn phải dùng text sink.

Phải xác định transformation đang giải quyết vấn đề gì. Validation quyết định giá trị có được phép theo hợp đồng; canonicalization tạo dạng biểu diễn nhất quán; sanitizer loại bỏ hoặc giới hạn cấu trúc nội dung theo policy; output encoding giữ dữ liệu ở vai trò dữ liệu trong context cuối.

## 3. Nhận diện unsafe sink trong DOM

Unsafe sink là API khiến chuỗi hoặc đối tượng đầu vào được diễn giải theo cú pháp có thể tạo markup, thực thi mã hoặc điều hướng. Một số sink đáng chú ý:

| Nhóm sink | API hoặc thuộc tính | Rủi ro |
|---|---|---|
| HTML parsing | innerHTML, outerHTML, insertAdjacentHTML | Parser tạo node và attribute từ chuỗi. |
| Document writing | document.write, document.writeln | Chèn chuỗi vào luồng parser HTML. |
| Fragment parsing | Range.createContextualFragment | Parse chuỗi thành DocumentFragment. |
| HTML document source | iframe.srcdoc | Tạo tài liệu HTML lồng nhau. |
| JavaScript execution | eval, Function, setTimeout(string), setInterval(string) | Diễn giải chuỗi như source code. |
| Script content | gán mã vào script text hoặc tạo script từ chuỗi | Có thể thực thi JavaScript. |
| Event handler | setAttribute với tên on* hoặc HTML có onclick | Diễn giải giá trị như mã xử lý sự kiện. |
| Navigation / resource URL | location, window.open, href, src, form action | Có thể mở URL với scheme hoặc đích không được phép. |
| CSS parsing | style.cssText, style attribute hoặc stylesheet text | Diễn giải dữ liệu như CSS; URL trong CSS có thể tạo thêm rủi ro. |

Không phải mọi sink trong bảng đều dẫn trực tiếp đến XSS trong mọi tình huống. Ví dụ, gán href có thể tạo open redirect hoặc điều hướng sang scheme nguy hiểm; mức độ ảnh hưởng phụ thuộc browser và policy. Tuy nhiên, các sink này cần kiểm soát theo semantics riêng, không thể dựa vào HTML escaping chung.

### 3.1. Ví dụ DOM XSS qua innerHTML

Một đoạn code không an toàn:

~~~js
const params = new URLSearchParams(window.location.search);
const name = params.get("name") || "";
document.querySelector("#greeting").innerHTML = "Xin chào " + name;
~~~

Giá trị name đến từ query string. Attacker có thể gửi liên kết chứa dữ liệu được trình duyệt hiểu như markup; innerHTML parse chuỗi nối thành HTML. Nếu markup tạo được phần tử hoặc thuộc tính có hành vi thực thi, trang có thể bị DOM XSS.

Nếu mục đích chỉ là hiển thị lời chào, dùng textContent:

~~~js
const params = new URLSearchParams(window.location.search);
const name = params.get("name") || "";
document.querySelector("#greeting").textContent = "Xin chào " + name;
~~~

textContent đặt chuỗi làm văn bản, không yêu cầu HTML parser diễn giải nó thành node. Đây là lựa chọn đúng khi nội dung chỉ cần hiển thị. Không cần xóa các ký tự đặc biệt khỏi tên chỉ để dùng textContent; vẫn áp dụng giới hạn độ dài và validation theo nghiệp vụ.

### 3.2. Ví dụ qua document.write và eval

Không dùng dữ liệu từ URL hoặc API trong document.write:

~~~js
// Không an toàn: dữ liệu được đưa vào HTML parser.
document.write("<h2>" + window.location.hash + "</h2>");
~~~

Không dùng eval để diễn giải dữ liệu:

~~~js
// Không an toàn: chuỗi được chạy như JavaScript source.
eval(localStorage.getItem("savedAction"));
~~~

Nếu cần dữ liệu có cấu trúc, dùng JSON.parse trên JSON text đã nhận từ nguồn phù hợp rồi kiểm tra schema. JSON.parse chỉ parse dữ liệu; không thực thi JavaScript. Không thay eval bằng Function hoặc setTimeout truyền chuỗi, vì các API đó vẫn diễn giải chuỗi như mã.

## 4. Dùng safe sink phù hợp với mục đích

Ưu tiên API biểu diễn rõ ý định:

| Nhu cầu | API nên dùng | Lý do |
|---|---|---|
| Hiển thị văn bản | textContent hoặc createTextNode | Không parse nội dung thành HTML. |
| Đặt nội dung trường form | value | Gán giá trị form thay vì tạo markup. |
| Tạo phần tử | createElement và append/replaceChildren | Tách cấu trúc DOM khỏi dữ liệu. |
| Đặt attribute văn bản cố định | setAttribute với tên attribute do ứng dụng định nghĩa | Tránh nối dữ liệu vào HTML source; vẫn phải xét semantics attribute. |
| Gắn sự kiện | addEventListener với function reference | Không tạo event handler từ chuỗi. |
| Đặt URL | URL API, kiểm tra policy, sau đó gán property phù hợp | Tách URL parsing/validation khỏi HTML parsing. |
| Parse JSON | response.json() hoặc JSON.parse | Chuyển JSON thành dữ liệu; sau đó kiểm tra schema. |

Ví dụ tạo giao diện từ dữ liệu:

~~~js
function renderNotice(container, message, detailUrl) {
  const paragraph = document.createElement("p");
  paragraph.textContent = message;

  const link = document.createElement("a");
  const target = new URL(detailUrl, window.location.origin);
  if (
    target.origin !== window.location.origin ||
    target.protocol !== "https:"
  ) {
    throw new Error("Địa chỉ liên kết không được phép");
  }
  link.href = target.href;
  link.textContent = "Xem chi tiết";

  container.replaceChildren(paragraph, link);
}
~~~

Ví dụ này giả định ứng dụng chỉ cho phép URL cùng origin và HTTPS. Với ứng dụng chạy local hoặc dùng scheme khác trong môi trường phát triển, policy cần được cấu hình theo môi trường. Việc dùng setAttribute hoặc property không tự validate semantics; URL vẫn phải được parse và kiểm tra trước khi điều hướng.

## 5. Khi thật sự cần hiển thị rich HTML

Một số sản phẩm cho phép người dùng nhập nội dung rich text có định dạng như đoạn văn, liên kết hoặc danh sách. Trong trường hợp đó, textContent sẽ hiển thị toàn bộ markup như văn bản. Nếu nghiệp vụ thực sự cần render HTML, phải dùng sanitizer HTML chuyên dụng với allowlist tag, attribute và URL policy rõ ràng.

Sanitizer cần:

- Parse HTML theo mô hình DOM phù hợp, không chỉ xóa vài chuỗi bằng regex.
- Chỉ giữ tag và attribute được phép; loại bỏ script, event handler và cấu trúc nguy hiểm.
- Kiểm tra URL trong href/src theo scheme và policy đích.
- Xử lý namespace, SVG, MathML và các context lồng theo khả năng thư viện.
- Cập nhật phiên bản thư viện và chạy regression test khi có bản vá bảo mật.
- Không sửa chuỗi đã sanitize sau đó bằng thao tác có thể tái tạo markup nguy hiểm.

Ví dụ minh họa với DOMPurify:

~~~js
const cleanHtml = DOMPurify.sanitize(untrustedRichText, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});
container.innerHTML = cleanHtml;
~~~

Đây là trường hợp ngoại lệ có kiểm soát: nội dung đã được sanitizer xử lý theo allowlist trước khi đưa vào HTML parser. Cấu hình thực tế phải phù hợp với sản phẩm; ví dụ trên không bao gồm mọi policy về URL, target, rel, CSS hoặc nội dung nhúng. Không dùng sanitizer HTML cho JavaScript, CSS, SQL hay shell.

Nếu ứng dụng hỗ trợ Trusted Types, có thể tạo policy chỉ cấp TrustedHTML sau khi sanitizer chạy:

~~~js
const htmlPolicy = trustedTypes.createPolicy("app-rich-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
      ALLOWED_ATTR: ["href", "title"]
    });
  }
});

container.innerHTML = htmlPolicy.createHTML(untrustedRichText);
~~~

Trusted Types giúp kiểm soát các DOM XSS sink bằng cách yêu cầu kiểu dữ liệu được tin cậy thay cho chuỗi tùy ý khi policy được enforce. Nó không tự sanitize; policy tạo TrustedHTML phải có sanitizer đúng và không được cấp quyền cho raw input. Cần triển khai CSP require-trusted-types-for 'script' theo khả năng hỗ trợ và kiểm thử các thư viện bên thứ ba có dùng sink hay không.

## 6. Kiểm tra postMessage và dữ liệu từ frame

postMessage là cơ chế giao tiếp hợp lệ giữa các browsing context, nhưng event.data là dữ liệu đến từ một nguồn khác. Không đưa event.data trực tiếp vào innerHTML, eval hoặc URL sink.

~~~js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://portal.example.com") return;
  if (event.source !== expectedFrame.contentWindow) return;

  const message = event.data;
  if (
    message === null ||
    typeof message !== "object" ||
    message.type !== "show-status" ||
    typeof message.text !== "string"
  ) {
    return;
  }

  statusElement.textContent = message.text;
});
~~~

Kiểm tra origin và source giúp xác minh nơi gửi theo trust model của ứng dụng; schema validation kiểm tra cấu trúc message. Cả hai vẫn không làm message.text an toàn cho HTML. Nếu chỉ hiển thị văn bản, dùng textContent; nếu cần rich HTML, sanitizer riêng phải được áp dụng.

Khi gửi message, dùng targetOrigin cụ thể thay vì wildcard nếu có thể xác định origin đích. Không gửi token hoặc dữ liệu nhạy cảm đến origin không được phép. Nếu ứng dụng chấp nhận nhiều origin, dùng allowlist chính xác và quản lý vòng đời origin tin cậy.

## 7. URL source, fragment và navigation sink

DOM XSS không chỉ xảy ra qua HTML parser. JavaScript có thể đọc location.hash hoặc query rồi dùng giá trị làm URL đích. Các thao tác như location.assign, window.open, gán href hoặc src cần URL policy:

1. Parse giá trị bằng URL API với base tin cậy nếu cho phép URL tương đối.
2. Allowlist scheme; thường chỉ cho phép HTTPS và các scheme nội bộ được định nghĩa rõ.
3. Kiểm tra origin/hostname/port theo nhu cầu, không dùng prefix string.
4. Từ chối userinfo nếu không có use case hợp lệ.
5. Xem xét redirect ở đích và kiểm tra từng hop khi server thực hiện fetch.

Một URL có thể không tạo XSS trực tiếp nhưng vẫn dẫn đến open redirect, phishing hoặc SSRF nếu server fetch URL đó. Phân biệt sink điều hướng phía client với sink kết nối mạng phía server; mỗi loại có policy riêng.

## 8. Framework không tự loại bỏ mọi DOM XSS

Framework thường escape nội dung văn bản mặc định, nhưng vẫn có các API cho phép chèn HTML thô hoặc thao tác DOM trực tiếp. Ví dụ:

- React: dangerouslySetInnerHTML.
- Vue: v-html.
- Angular: các API bypass security trust hoặc thao tác DOM trực tiếp không đúng cách.
- jQuery: html(), append() với chuỗi markup hoặc các API parse HTML.
- Web Components: innerHTML trong component hoặc template tự tạo.

Không giả định framework tự động bảo vệ khi sử dụng API raw HTML hoặc bypass sanitizer. Kiểm tra tài liệu phiên bản framework đang dùng, giữ escaping mặc định, và review các điểm chuyển kiểu sang TrustedHTML/SafeHtml. Một wrapper tiện dụng cũng có thể che giấu unsafe sink bên trong.

Khi review source code, tìm các API nguy hiểm và lần ngược dữ liệu về source. Static analysis hoặc taint analysis có thể giúp phát hiện luồng source-to-sink, nhưng kết quả cần được xác minh theo context, sanitizer và policy thực tế. Một phép sanitize ở giữa không tự chứng minh sink an toàn nếu sanitizer sai loại hoặc dữ liệu bị biến đổi sau đó.

## 9. Kiểm thử DOM XSS theo data flow

Kiểm thử phải xác minh hành vi trong browser, không chỉ kiểm tra string. Với mỗi source, xác định cách attacker kiểm soát dữ liệu; với mỗi sink, xác minh browser xử lý giá trị như văn bản hay markup/code.

### 9.1. Ma trận source và sink

| Source | Luồng cần kiểm thử | Kết quả mong đợi |
|---|---|---|
| location.search | Query value → render lời chào | Chỉ xuất hiện dưới dạng text node. |
| location.hash | Fragment → route/tab/message | Không tạo HTML hoặc JavaScript; route được allowlist. |
| document.referrer | Referrer → nội dung điều hướng | Không tin URL nguồn; validate trước khi dùng. |
| localStorage | Giá trị lưu → component render | Dữ liệu vẫn không tin cậy; dùng safe sink. |
| postMessage | event.data → status panel | Origin/source/schema được kiểm tra; nội dung hiển thị bằng textContent. |
| API response | Comment/title → card | Field văn bản dùng text; rich text qua sanitizer allowlist. |
| DOM attribute | data-* → template động | Xác định nguồn gốc và không đưa vào raw HTML. |
| Clipboard/file metadata | Nội dung dán/tên tệp → preview | Không parse thành markup; giới hạn độ dài và validate semantics. |

### 9.2. Test các sink cụ thể

| Sink | Cách kiểm thử | Điều cần xác minh |
|---|---|---|
| innerHTML / outerHTML | Đưa chuỗi chứa markup và event-handler-like attribute vào source test. | Không tạo node hoặc handler ngoài ý muốn; nếu rich HTML thì sanitizer giữ đúng allowlist. |
| insertAdjacentHTML / document.write | Theo dõi luồng dữ liệu từ source đến API. | Không có raw input đi vào parser HTML. |
| eval / Function / timer dạng chuỗi | Tìm mọi đường gọi nhận dữ liệu động. | Không có input được diễn giải như JavaScript source. |
| href / location / window.open | Test scheme, origin, userinfo và URL tương đối. | Chỉ đích được policy cho phép mới được dùng. |
| setAttribute | Test cả tên attribute và giá trị. | Tên attribute cố định; không tạo on* hoặc attribute nguy hiểm từ input. |
| style / cssText | Test giá trị CSS và URL trong style. | Chỉ thuộc tính/giá trị allowlist được áp dụng. |
| srcdoc | Test dữ liệu HTML lồng. | Không chèn raw content; sandbox và sanitizer theo thiết kế. |

### 9.3. Kiểm tra DOM và side effect

Browser test nên xác minh:

- Dữ liệu văn bản tạo text node, không tạo element ngoài dự kiến.
- Không có event handler mới từ dữ liệu.
- Không có script hoặc resource ngoài policy được tải.
- Navigation không rời origin được phép.
- Console không có lỗi do parser hoặc sanitizer.
- Sanitizer giữ đúng tag/attribute cần thiết và loại bỏ cấu trúc không được phép.
- Luồng không an toàn không xuất hiện ở route, component, trạng thái storage hoặc message khác.

Chạy test cả khi người dùng tải trực tiếp một URL có query/fragment, điều hướng nội bộ, back/forward, mở tab mới và khôi phục state. Một số source chỉ được đọc khi component mount hoặc khi một sự kiện xảy ra.

## 10. Phòng thủ bổ sung

Các biện pháp sau giảm khả năng khai thác và hỗ trợ phát hiện lỗi:

- **Content Security Policy:** hạn chế inline script, script source và các khả năng thực thi không cần thiết. CSP là defense-in-depth, không thay thế safe sink.
- **Trusted Types:** enforce việc cấp kiểu TrustedHTML/TrustedScriptURL tại các sink được hỗ trợ; policy phải dùng sanitizer hoặc validation phù hợp.
- **Dependency management:** cập nhật framework, sanitizer và thư viện thao tác DOM; theo dõi advisory bảo mật.
- **Code review / static analysis:** tìm unsafe sink và lần theo source-to-sink, bao gồm wrapper nội bộ.
- **Least privilege:** giảm dữ liệu nhạy cảm trong DOM/storage và không để script không cần thiết truy cập token.
- **Cookie protection:** dùng HttpOnly, Secure và SameSite phù hợp để giảm một số tác động chiếm phiên; các thuộc tính này không ngăn XSS thực thi trong trang.

Không xem CSP, Trusted Types hoặc HttpOnly là lý do để tiếp tục đưa raw input vào unsafe sink. Biện pháp gốc vẫn là giữ dữ liệu ở dạng dữ liệu và chọn API đúng với mục đích.

## 11. Những lỗi thiết kế thường gặp

| Lỗi | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| Tin query/hash vì server không nhận fragment | JavaScript client vẫn đọc và đưa fragment vào DOM. | Xem mọi URL source là không tin cậy; dùng safe sink. |
| Tin localStorage hoặc DOM attribute | Dữ liệu có thể do người dùng, API hoặc script khác ghi. | Theo dõi provenance; validate schema và output theo context. |
| JSON.parse rồi gán field vào innerHTML | JSON parse chỉ tạo dữ liệu, không sanitize HTML. | Dùng textContent hoặc sanitizer rich HTML. |
| Dùng replace/regex để xóa vài tag | Browser parser có quy tắc phức tạp; có thể bỏ sót biến thể. | Dùng sanitizer HTML chuyên dụng với allowlist. |
| HTML encode rồi đưa vào eval | HTML encoding không phải JavaScript encoding và eval vẫn chạy code. | Không đưa dữ liệu vào code execution sink. |
| Kiểm tra postMessage bằng schema nhưng không kiểm tra origin | Message có thể đến từ browsing context không tin cậy. | Kiểm tra origin/source và schema. |
| Kiểm tra origin nhưng đưa message vào innerHTML | Nguồn hợp lệ vẫn có thể gửi dữ liệu độc hại hoặc bị chiếm quyền. | Kiểm tra nguồn và dùng safe sink. |
| Gán href mà không kiểm tra scheme | Có thể điều hướng đến scheme hoặc đích không được phép. | Parse URL và áp dụng allowlist. |
| Dùng API raw HTML của framework | Bỏ qua auto-escaping mặc định. | Giữ escaping mặc định; chỉ dùng sanitizer có kiểm soát. |
| Dựa hoàn toàn vào CSP | Policy có thể có ngoại lệ hoặc không bao phủ mọi sink. | Sửa data flow; CSP chỉ là lớp bổ sung. |

## 12. Checklist thiết kế và review

1. Mọi source phía client có thể bị attacker kiểm soát đã được nhận diện chưa?
2. Có thể lần theo từng source qua transformation đến sink cuối không?
3. Dữ liệu URL, storage, DOM, API và postMessage có được coi là không tin cậy cho đến khi kiểm tra không?
4. Có dùng innerHTML, outerHTML, insertAdjacentHTML, document.write, eval, Function hoặc timer dạng chuỗi không?
5. Nội dung chỉ để hiển thị có dùng textContent hoặc DOM API an toàn không?
6. Tên attribute có cố định; event handler có dùng addEventListener thay cho chuỗi không?
7. URL sink có parse và allowlist scheme/origin/host theo policy không?
8. Rich HTML có thật sự cần thiết; sanitizer có allowlist và được cập nhật không?
9. postMessage có kiểm tra origin, source window và schema không?
10. Framework có API raw HTML hoặc bypass sanitizer nào đang được sử dụng không?
11. Browser test có kiểm tra DOM thực tế, event handler, resource load và navigation không?
12. CSP và Trusted Types có được dùng như defense-in-depth với policy an toàn không?

DOM XSS được ngăn chặn bằng cách kiểm soát toàn bộ đường dữ liệu từ source đến sink. Dữ liệu đọc từ URL, storage, DOM, API hoặc message vẫn là dữ liệu không tin cậy; parse và validation không tự biến nó thành HTML hay JavaScript an toàn. Khi chỉ cần hiển thị, hãy dùng textContent và DOM API; khi cần rich HTML, dùng sanitizer chuyên dụng với allowlist; với URL hoặc code execution sink, áp dụng policy riêng hoặc loại bỏ sink. Kiểm thử trong browser để xác nhận dữ liệu không thể thay đổi cấu trúc DOM hay tạo hành vi thực thi ngoài ý muốn.
