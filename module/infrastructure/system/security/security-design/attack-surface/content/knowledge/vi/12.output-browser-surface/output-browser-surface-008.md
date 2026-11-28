# DOM output

## Mục tiêu bài học

Sau bài này, bạn có thể giải thích cách ứng dụng đưa dữ liệu vào Document Object Model (DOM), xác định nguồn dữ liệu và điểm diễn giải dữ liệu trong JavaScript, phân biệt API DOM an toàn với các sink có thể thực thi hoặc phân tích markup, đồng thời đánh giá rủi ro DOM-based XSS, HTML injection, DOM clobbering và mutation XSS. Bạn cũng sẽ biết cách dùng API DOM theo ngữ cảnh, sanitize rich HTML, áp dụng Trusted Types và CSP, kiểm thử source-to-sink trong phạm vi được phê duyệt và theo dõi thay đổi ở client code.

## 1. DOM output là gì?

**DOM output** là dữ liệu mà JavaScript hoặc framework đưa vào, cập nhật hoặc thay thế trong cây DOM của trang web. DOM là mô hình đối tượng mà trình duyệt tạo từ tài liệu HTML; script có thể đọc và thay đổi các node, thuộc tính, nội dung, trạng thái form và cấu trúc giao diện trong quá trình trang hoạt động.

DOM output xuất hiện trong nhiều thao tác:

- Hiển thị tên, thông báo, nội dung tìm kiếm hoặc dữ liệu API.
- Tạo phần tử HTML, liên kết, ảnh, form và menu bằng JavaScript.
- Render danh sách, bảng, biểu đồ hoặc nội dung tải động.
- Cập nhật giao diện sau khi người dùng thao tác.
- Hiển thị nội dung rich text hoặc HTML do người dùng cung cấp.
- Đưa query parameter, fragment URL hoặc thông điệp `postMessage` vào trang.
- Hydrate ứng dụng từ dữ liệu được server nhúng trong HTML.
- Cập nhật thuộc tính, URL, CSS class, style hoặc trạng thái của phần tử.

DOM output là một ranh giới bảo mật vì trình duyệt không xem mọi giá trị được gán như văn bản thuần. Một số API đặt dữ liệu dưới dạng text; một số API khác yêu cầu trình duyệt phân tích chuỗi thành HTML, URL, CSS hoặc script. Nếu dữ liệu không đáng tin đi vào API diễn giải sai ngữ cảnh, nó có thể thay đổi cấu trúc trang hoặc thực thi mã trong origin của ứng dụng.

## 2. DOM và luồng dữ liệu source-to-sink

Khi review DOM output, cần theo dõi dữ liệu từ **source** (nguồn) đến **sink** (điểm sử dụng). Source có thể nằm trong URL, storage, response API hoặc thông điệp từ cửa sổ khác. Sink là API hoặc thao tác DOM tiếp nhận dữ liệu và quyết định cách trình duyệt diễn giải nó.

```mermaid
flowchart TD
    A[URL, API, storage, postMessage, user input] --> B[JavaScript state / transformation]
    B --> C{Output context}
    C -->|Text| D[textContent / text node]
    C -->|HTML| E[HTML parser / innerHTML]
    C -->|URL| F[href / src / location]
    C -->|CSS| G[style / class]
    C -->|Script| H[eval / dynamic script]
    D --> I[DOM rendering]
    E --> I
    F --> I
    G --> I
    H --> I
```

Một giá trị có thể đi qua nhiều bước trước khi đến sink. Ví dụ, ứng dụng đọc `location.hash`, giải mã chuỗi, nối vào template rồi gán cho `innerHTML`. Việc đổi tên biến hoặc chuyển dữ liệu qua một hàm không làm nó trở nên đáng tin. Cần xác định mọi phép biến đổi, validation, encoding và điểm sử dụng cuối cùng.

### 2.1. Các source phổ biến

| Source | Ví dụ | Lưu ý |
|---|---|---|
| URL | `location.search`, `location.hash`, `location.pathname` | Người dùng có thể kiểm soát hoặc gửi liên kết chứa giá trị tùy ý |
| API response | JSON từ backend hoặc dịch vụ đối tác | Dữ liệu trong database vẫn có thể bắt nguồn từ người dùng |
| Web storage | `localStorage`, `sessionStorage` | Có thể bị sửa bởi script cùng origin hoặc người dùng |
| Browser messaging | `message` event, `postMessage` | Cần kiểm tra origin, schema và quyền của hành động |
| Form/input | `value`, file name, contenteditable | Client-side validation có thể bị bỏ qua |
| Referrer | `document.referrer` | Có thể chứa URL do nguồn điều hướng kiểm soát |
| DOM hiện có | `textContent`, `innerHTML`, `dataset` | Nội dung có thể đã bị thay đổi bởi extension hoặc script khác |
| Third-party SDK | Callback, event payload, widget data | Phụ thuộc vào nhà cung cấp và quyền script trong trang |

Không nên mặc định một source là an toàn chỉ vì nó đến từ API cùng domain. Nếu backend lưu nội dung người dùng hoặc đồng bộ dữ liệu bên ngoài, response vẫn có thể chứa chuỗi không đáng tin. Tương tự, `localStorage` không phải kho dữ liệu có tính toàn vẹn; người dùng và script cùng origin có thể sửa giá trị.

### 2.2. Các sink phổ biến

| Sink/API | Cách trình duyệt xử lý | Rủi ro cần xem xét |
|---|---|---|
| `textContent` | Đặt nội dung dạng text | Thường phù hợp để hiển thị chuỗi không tin cậy |
| `innerText` | Đặt/đọc text theo cách tính đến layout | Thường không phân tích HTML; có thể gây reflow và khác biệt về whitespace |
| `createTextNode()` | Tạo node text | Phù hợp với nội dung văn bản |
| `innerHTML` | Phân tích chuỗi thành markup | HTML injection và XSS nếu dữ liệu không được sanitize |
| `outerHTML` | Thay thế phần tử bằng markup | Cùng nhóm rủi ro với HTML parser sink |
| `insertAdjacentHTML()` | Phân tích chuỗi HTML tại vị trí chỉ định | HTML injection và XSS |
| `document.write()` | Ghi nội dung vào luồng tài liệu | Có thể phân tích markup/script và làm thay đổi document |
| `DOMParser` | Phân tích chuỗi thành document | Parsing không phải sanitization; nội dung có thể nguy hiểm khi được chèn vào trang |
| `Range.createContextualFragment()` | Tạo fragment từ chuỗi markup | Trình duyệt phân tích HTML theo context |
| `eval()` / `Function()` | Diễn giải chuỗi như JavaScript | Code injection |
| Dynamic script `src` | Tải và thực thi script | Script source có thể bị kiểm soát hoặc không đáng tin |
| `href`, `src`, `action` | Gán đích URL cho phần tử | Scheme hoặc destination không an toàn |
| `style` / CSSOM | Gán giá trị CSS | CSS injection hoặc tải tài nguyên ngoài dự kiến |

Danh sách này là điểm bắt đầu. Framework, thư viện và wrapper có thể ẩn sink bên trong helper như `html()`, `renderRaw()`, `dangerouslySetInnerHTML` hoặc directive tương tự. Review cần tìm cả API trực tiếp lẫn abstraction của framework.

## 3. Chọn API DOM an toàn theo mục đích

Đối với dữ liệu cần hiển thị như văn bản, ưu tiên API tạo text node thay vì HTML parser sink.

Ví dụ:

```javascript
const message = document.querySelector("#status");
message.textContent = apiResponse.message;
```

Nếu cần tạo cấu trúc giao diện, hãy tạo phần tử bằng DOM API và gán từng giá trị theo đúng loại thuộc tính:

```javascript
const item = document.createElement("li");
const label = document.createElement("span");

label.textContent = product.name;
item.append(label);
document.querySelector("#products").append(item);
```

Cách này giữ `product.name` ở dạng text, không yêu cầu trình duyệt phân tích nó như HTML. Nó cũng giúp cấu trúc phần tử và dữ liệu được tách riêng.

### 3.1. `textContent` và `innerText`

`textContent` đặt nội dung text của node mà không diễn giải chuỗi thành HTML. Đây thường là lựa chọn phù hợp cho nội dung động. `innerText` có hành vi tính đến layout và CSS, có thể gây reflow hoặc trả về nội dung khác với `textContent`; nó cũng không phải HTML parser sink.

Không dùng `innerHTML` chỉ vì muốn hiển thị chuỗi có ký tự đặc biệt. Nếu mục tiêu là text, hãy dùng text API. Nếu cần xuống dòng, có thể tạo các node `<br>` hoặc dùng CSS `white-space` theo nhu cầu thay vì chuyển chuỗi thành HTML.

### 3.2. Thuộc tính và `setAttribute`

Gán thuộc tính cố định bằng property hoặc `setAttribute` có thể phù hợp khi tên thuộc tính được kiểm soát bởi code. Tuy nhiên, giá trị vẫn cần xử lý theo ngữ cảnh. Không tạo tên thuộc tính từ input và không gán dữ liệu không đáng tin vào thuộc tính sự kiện như `onclick`, `onerror` hoặc `onload`.

Ví dụ, `element.setAttribute("title", userText)` không có cùng ngữ nghĩa với việc tạo `onerror` từ chuỗi. Nhưng nếu thuộc tính là `href`, `src`, `action` hoặc một thuộc tính có thể kích hoạt điều hướng/tải nội dung, cần kiểm tra URL trước khi gán.

### 3.3. `dataset` và hidden state

`dataset` thuận tiện để lưu metadata trên phần tử, nhưng dữ liệu vẫn có thể được người dùng xem và sửa. Không lưu secret, quyền hoặc quyết định bảo mật vào `data-*` rồi tin lại khi nhận event. Server phải xác minh mọi ID, tenant và hành động khi client gửi request.

## 4. Xử lý URL trước khi đưa vào DOM

URL là một ngữ cảnh riêng. Một chuỗi được attribute-encode vẫn có thể chứa scheme hoặc destination không mong muốn. Trước khi gán vào `href`, `src`, `action` hoặc điều hướng, hãy parse và kiểm tra theo policy.

Ví dụ chỉ cho phép liên kết HTTPS đến một host đã được duyệt:

```javascript
function approvedLink(rawValue) {
  const url = new URL(rawValue, window.location.origin);
  const allowedHosts = new Set(["docs.example.com", "support.example.com"]);

  if (url.protocol !== "https:") {
    throw new Error("Unsupported URL scheme");
  }

  if (!allowedHosts.has(url.hostname)) {
    throw new Error("Destination is not allowed");
  }

  return url.href;
}

const link = document.createElement("a");
link.textContent = "Open help page";
link.href = approvedLink(apiResponse.helpUrl);
link.rel = "noopener noreferrer";
document.querySelector("#help").append(link);
```

Ví dụ này cần được điều chỉnh theo nghiệp vụ. Nếu ứng dụng cho phép URL tương đối, cần xác định rõ base origin và quy tắc path. Nếu mở tab mới, dùng `rel="noopener noreferrer"` khi phù hợp. Không chỉ kiểm tra bằng `startsWith("https://trusted.example")`, vì chuỗi có thể chứa hostname khác hoặc cách biểu diễn gây nhầm lẫn.

Đối với ảnh hoặc media, giới hạn scheme và nguồn tải theo policy. Với `iframe`, kiểm tra cả `src`, sandbox, allowlist origin và `postMessage` communication. Không cho phép URL tùy ý chỉ vì nó được lưu trong cấu hình hoặc trả về từ API.

## 5. CSS và class output

Giá trị CSS có thể ảnh hưởng đến giao diện và đôi khi tạo request tải tài nguyên. Tránh ghép chuỗi CSS từ input không tin cậy hoặc cho người dùng cung cấp một đoạn style tùy ý.

Với trạng thái giao diện, ưu tiên map dữ liệu sang class được định nghĩa sẵn:

```javascript
const statusClasses = {
  pending: "status-pending",
  active: "status-active",
  blocked: "status-blocked"
};

const status = document.querySelector("#account-status");
status.className = statusClasses[account.status] ?? "status-unknown";
```

Không dùng dữ liệu không đáng tin làm tên class nếu nó có thể ảnh hưởng selector hoặc kích hoạt logic khác trong ứng dụng. Nếu cần màu sắc tùy chỉnh, xác thực theo định dạng và dải giá trị được phép rồi gán qua CSS custom property; không nhận nguyên một đoạn CSS từ người dùng nếu không có mô hình sandbox riêng.

## 6. HTML insertion và rich content

Một số chức năng cần hiển thị rich text, nội dung CMS hoặc đoạn HTML được tạo bởi editor. Khi đó, việc dùng HTML parser sink có thể là yêu cầu nghiệp vụ, nhưng nội dung phải được sanitize bằng thư viện được duy trì và policy allowlist rõ ràng.

Nguyên tắc:

- Không đưa HTML không tin cậy trực tiếp vào `innerHTML`, `outerHTML` hoặc `insertAdjacentHTML`.
- Dùng sanitizer chuyên dụng thay vì regex tự viết.
- Chỉ cho phép tag, attribute và URL scheme thật sự cần thiết.
- Loại bỏ event handler, script, nội dung nhúng và thuộc tính nguy hiểm.
- Đánh giá SVG, MathML, namespace và các cấu trúc HTML phức tạp nếu sản phẩm cho phép.
- Không nối thêm chuỗi chưa sanitize sau khi đã sanitize.
- Cập nhật sanitizer và kiểm tra lại policy khi browser hoặc thư viện thay đổi.
- Có quy trình xử lý lại nội dung đã lưu nếu phát hiện policy cũ không còn an toàn.

Ví dụ minh họa khi ứng dụng cần hiển thị HTML đã được sanitize:

```javascript
const cleanMarkup = DOMPurify.sanitize(untrustedMarkup, {
  USE_PROFILES: { html: true }
});

document.querySelector("#article-body").innerHTML = cleanMarkup;
```

Đây là ví dụ minh họa, không phải cấu hình phù hợp cho mọi ứng dụng. Cần kiểm tra phiên bản, profile, allowlist, URL policy và cách tích hợp Trusted Types. Nếu chỉ cần hiển thị văn bản, không cần sanitizer HTML; dùng `textContent` đơn giản và ít rủi ro hơn.

### 6.1. Sanitization khác với encoding

Encoding giữ dữ liệu ở dạng text trong một context. Sanitization loại bỏ hoặc biến đổi các phần của markup để chỉ giữ lại một tập con được phép. Hai cơ chế có mục đích khác nhau. Rich HTML cần sanitizer; văn bản thông thường nên được đưa vào DOM bằng text API hoặc contextual encoding.

### 6.2. Không coi `DOMParser` là sanitizer

`DOMParser` có thể tạo một document từ chuỗi HTML, nhưng việc parse không làm nội dung trở nên an toàn. Các node nguy hiểm có thể vẫn tồn tại và trở nên có tác động khi được chuyển vào document đang hoạt động. Nếu cần phân tích markup, vẫn phải sanitize trước khi chèn và kiểm tra các URL, thuộc tính và node được phép.

Tương tự, `Range.createContextualFragment()` và `template.innerHTML` vẫn dùng cơ chế phân tích markup. Việc tạo fragment hoặc template detached không tự loại bỏ XSS.

## 7. DOM-based XSS

**DOM-based XSS** xảy ra khi JavaScript phía client đưa dữ liệu không đáng tin vào sink khiến trình duyệt diễn giải dữ liệu như HTML hoặc script. Khác với reflected hoặc stored XSS truyền thống, lỗi có thể nằm hoàn toàn trong client code và không cần server phản chiếu chuỗi đó vào HTML response.

Một luồng điển hình:

1. Người dùng mở URL chứa query parameter hoặc fragment.
2. JavaScript đọc giá trị từ `location.search` hoặc `location.hash`.
3. Code biến đổi hoặc nối chuỗi thành nội dung giao diện.
4. Chuỗi được gán vào `innerHTML` hoặc một sink tương tự.
5. Trình duyệt phân tích markup và có thể thực thi nội dung nguy hiểm.

Nguồn dữ liệu không chỉ là URL. API response, `postMessage`, web storage, referrer, tên file và nội dung từ widget bên thứ ba cũng có thể đi đến sink.

### 7.1. Phân tích source-to-sink

Khi review, tìm source và theo dõi mọi đường đi đến sink. Một số source phổ biến:

- `location.search`, `location.hash`, `location.href`.
- `document.referrer`.
- `window.name`.
- `message` event và `event.data`.
- `localStorage` và `sessionStorage`.
- API response hoặc dữ liệu từ WebSocket.
- Form value và nội dung `contenteditable`.

Một số sink cần chú ý:

- `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`.
- `eval`, `Function`, timer nhận chuỗi code và dynamic import theo input.
- `href`, `src`, `action`, `srcdoc` và điều hướng `location`.
- `style`, CSS text và các API tạo CSS động.
- Template hoặc framework helper cho phép render raw HTML.

Tìm kiếm tên API là bước đầu; cần đọc ngữ cảnh để biết dữ liệu có thực sự không đáng tin, có validation/sanitization đúng và sink có diễn giải chuỗi hay không. Một chuỗi được dùng trong `textContent` không có cùng rủi ro với chuỗi đưa vào `innerHTML`.

### 7.2. Framework không tự động bảo vệ mọi đường render

Framework thường escape nội dung trong template mặc định. Tuy nhiên, các API escape hatch có thể bỏ qua cơ chế này, ví dụ raw HTML directive, `dangerouslySetInnerHTML`, `v-html`, `bypassSecurityTrust...` hoặc helper render tùy chỉnh.

Review cần xác định:

- Cơ chế escape mặc định và các ngoại lệ của framework.
- Thành phần nào nhận HTML từ API hoặc CMS.
- Helper nào đánh dấu dữ liệu là trusted.
- Có custom sanitizer hoặc bypass policy không.
- DOM được cập nhật trực tiếp ngoài hệ thống component ở đâu.
- Third-party widget có chèn HTML hoặc script vào trang không.

Không đánh dấu dữ liệu là trusted chỉ để loại bỏ cảnh báo hoặc làm giao diện hoạt động. Chỉ dùng escape hatch khi nội dung đã qua kiểm soát và có owner chịu trách nhiệm.

## 8. DOM clobbering

**DOM clobbering** là nhóm kỹ thuật trong đó phần tử HTML có `id` hoặc `name` được đặt để ảnh hưởng đến các thuộc tính được trình duyệt expose trên `window`, `document` hoặc form. Nếu ứng dụng dựa vào các named property đó như biến hoặc tham chiếu đáng tin cậy, phần tử do người dùng kiểm soát có thể làm thay đổi cách code hoạt động.

Ví dụ rủi ro ở mức thiết kế:

- Code dùng `window.config` hoặc `document.forms.login` dựa trên tên phần tử được expose tự động.
- Nội dung HTML được chèn có thể tạo phần tử có `id` trùng với tên biến hoặc thuộc tính mà ứng dụng sử dụng.
- Một form field có `name` trùng với thuộc tính hoặc method dự kiến của form.
- Sanitizer cho phép `id`/`name` tùy ý trong khi ứng dụng dựa vào named access.

Biện pháp giảm thiểu:

- Dùng `document.getElementById()` hoặc `querySelector()` với selector cố định thay vì dựa vào implicit global.
- Giữ tham chiếu DOM trong biến module hoặc closure được tạo bởi code đáng tin cậy.
- Tránh đặt `id`/`name` tùy ý từ nội dung người dùng; prefix hoặc allowlist khi cần.
- Không dùng thuộc tính DOM có thể bị named property che khuất như nguồn cấu hình đáng tin.
- Sanitize HTML theo policy phù hợp và kiểm thử các cấu trúc `id`/`name`.
- Dùng object cấu hình được tạo rõ ràng trong code thay vì đọc từ `window` theo tên động.

DOM clobbering không phải lúc nào cũng dẫn trực tiếp đến XSS. Tác động phụ thuộc cách ứng dụng dùng named properties; nó có thể gây lỗi logic, bỏ qua kiểm tra hoặc dẫn đến sink không an toàn.

## 9. Mutation XSS và khác biệt parser

**Mutation XSS (mXSS)** là tình huống nội dung được sanitize hoặc kiểm tra trong một biểu diễn, nhưng sau khi trình duyệt phân tích, chuẩn hóa hoặc biến đổi DOM, cấu trúc thực tế khác với giả định của sanitizer. Một số tổ hợp HTML/SVG/MathML hoặc markup lồng phức tạp có thể khiến quá trình parse/serialize làm thay đổi ý nghĩa.

Để giảm rủi ro:

- Dùng sanitizer được duy trì, có hiểu biết về parser và cập nhật theo browser behavior.
- Không dùng regex hoặc quy tắc tự viết để làm sạch markup phức tạp.
- Không sanitize một lần rồi chuyển đổi/ghép chuỗi bằng một parser khác mà không kiểm tra lại.
- Giới hạn HTML, SVG, MathML và các namespace được phép theo nhu cầu.
- Dùng Trusted Types để giảm số đường code có thể đưa chuỗi tùy ý vào sink.
- Có test regression cho nội dung đã lưu và các cấu trúc markup được phép.

Nếu ứng dụng không cần rich HTML, cách giảm rủi ro hiệu quả nhất là không dùng HTML parser sink cho dữ liệu không tin cậy.

## 10. Trusted Types

Trusted Types là cơ chế của trình duyệt giúp kiểm soát việc truyền chuỗi vào một số sink nhạy cảm như HTML và script. Khi bật enforcement, ứng dụng cần cung cấp giá trị thuộc loại trusted tương ứng thay vì đưa chuỗi tùy ý vào sink.

Trusted Types giúp tập trung kiểm soát các điểm tạo HTML/script, nhưng không tự làm sạch dữ liệu. Policy tạo trusted value phải dùng sanitizer hoặc quy trình kiểm tra được review. Một policy cho phép mọi chuỗi sẽ làm mất ý nghĩa bảo vệ.

Các bước triển khai:

1. Kiểm kê sink và helper có thể đưa chuỗi vào HTML/script.
2. Xác định nơi cần rich HTML và nơi có thể chuyển sang text API.
3. Tạo policy rõ ràng với sanitizer được duy trì và allowlist phù hợp.
4. Bật report/kiểm tra tương thích trước khi enforcement nếu ứng dụng lớn.
5. Chuyển từng nhóm component sang trusted value.
6. Bật enforcement theo lộ trình và theo dõi lỗi runtime.
7. Review mọi thay đổi policy và không tạo policy bypass tùy tiện.

Trusted Types thường được kết hợp với CSP. Hỗ trợ phụ thuộc browser; cần kiểm tra compatibility và giữ biện pháp bảo vệ cơ bản như output encoding, sanitizer và API DOM an toàn cho mọi client.

## 11. CSP và bảo vệ script

Content Security Policy (CSP) giới hạn nguồn script và một số loại tài nguyên mà trang được phép tải hoặc thực thi. CSP có thể giảm tác động của một số lỗi injection, nhưng không thay thế source-to-sink review hoặc xử lý DOM an toàn.

Các hướng cấu hình:

- Dùng `script-src` với nonce hoặc hash thay vì cho phép nguồn rộng không cần thiết.
- Tránh `unsafe-inline` và `unsafe-eval` nếu ứng dụng có thể chuyển đổi.
- Dùng `object-src 'none'` nếu không cần plugin object.
- Dùng `base-uri` để hạn chế thay đổi URL tương đối ngoài dự kiến.
- Giới hạn `connect-src`, `frame-src` và `img-src` theo các dịch vụ cần thiết.
- Có `frame-ancestors` phù hợp với yêu cầu embedding.
- Thu thập và xử lý CSP violation report một cách an toàn.

Nếu DOM output sử dụng script inline, cần thiết kế nonce/hash nhất quán với response. Không dùng một nonce cố định hoặc tái sử dụng qua nhiều response. CSP cần được kiểm thử với các route và trạng thái thực tế; một policy quá rộng chỉ để tránh lỗi console có thể làm giảm đáng kể hiệu quả.

## 12. Third-party script và DOM trust boundary

Script bên thứ ba chạy trong trang thường có khả năng đọc hoặc sửa DOM trong phạm vi origin, trừ khi được cô lập bằng kiến trúc khác. Một widget chat, analytics hoặc payment script có thể tiếp cận dữ liệu mà trang xử lý và có thể tạo DOM node.

Hãy đánh giá:

- Script được tải từ hostname nào và ai sở hữu nó?
- Nội dung có được pin hoặc xác minh bằng SRI khi phù hợp không?
- Script có đọc form, DOM, token hoặc dữ liệu tài khoản không?
- Dữ liệu nào được gửi ra ngoài và theo mục đích gì?
- Script có được tải trước khi người dùng đồng ý consent không?
- Có thể cô lập bằng iframe sandbox hoặc origin riêng không?
- Có cơ chế tắt script hoặc chuyển nhà cung cấp khi xảy ra sự cố không?

Không đưa secret hoặc dữ liệu không cần thiết vào DOM với giả định rằng script bên thứ ba sẽ không đọc được. Nếu widget cần dữ liệu, chỉ cấp trường tối thiểu và dùng giao thức tích hợp có kiểm soát.

## 13. Web components, iframe và giao tiếp giữa context

Web components và shadow DOM giúp đóng gói cấu trúc, style và logic, nhưng không tự tạo ranh giới bảo mật mạnh. Script cùng origin vẫn có thể có quyền đáng kể; nội dung được đưa vào component vẫn cần xử lý theo context.

Với iframe:

- Dùng `sandbox` với tập quyền tối thiểu cần thiết.
- Giới hạn origin và nguồn frame bằng CSP.
- Kiểm tra `event.origin` và schema của `postMessage`.
- Dùng `targetOrigin` cụ thể thay vì wildcard khi gửi thông điệp nhạy cảm.
- Không gửi token hoặc dữ liệu nhạy cảm nếu không cần.
- Kiểm tra mọi URL `src` và nội dung `srcdoc`.

Khi nhận `postMessage`, không chỉ kiểm tra origin mà còn phải xác thực cấu trúc message, loại hành động và quyền của caller. Một origin hợp lệ vẫn có thể gửi dữ liệu sai hoặc yêu cầu thao tác ngoài phạm vi.

## 14. Quy trình review DOM output có kiểm soát

Review cần có scope rõ ràng: domain, route, môi trường, loại tài khoản, component, source repository và giới hạn thao tác. Có thể kết hợp static code review, browser Developer Tools và test account trong môi trường được phê duyệt.

Quy trình tham khảo:

1. **Xác nhận scope:** liệt kê ứng dụng, route, môi trường, tài khoản và chức năng nằm trong phạm vi.
2. **Lập bản đồ source:** tìm URL, API response, storage, form, `postMessage`, third-party callback và dữ liệu từ DOM.
3. **Lập bản đồ sink:** tìm HTML parser sink, script execution, URL, CSS và framework raw-render helper.
4. **Theo dõi luồng:** nối source với sink qua các bước decode, transform, validation, escaping và sanitizer.
5. **Đánh giá context:** xác định sink diễn giải dữ liệu như text, HTML, URL, CSS hay script.
6. **Kiểm tra sanitizer/framework:** xem auto-escape, allowlist, Trusted Types và các bypass API.
7. **Review browser policy:** kiểm tra CSP, nonce/hash, Trusted Types enforcement và third-party script.
8. **Xác minh an toàn:** dùng marker vô hại, dữ liệu giả và tài khoản thử nghiệm; không chạy payload tác động trên người dùng thật.
9. **Ghi nhận finding:** nêu source, sink, đường đi, context, tác động, owner và cách khắc phục.
10. **Retest:** kiểm tra lại component và mọi route sử dụng helper sau khi phát hành.

```mermaid
flowchart TD
    A[Phê duyệt scope] --> B[Inventory sources]
    B --> C[Inventory sinks]
    C --> D[Trace source-to-sink]
    D --> E[Review context và sanitizer]
    E --> F[Review CSP / Trusted Types]
    F --> G[Validation an toàn]
    G --> H[Finding và remediation]
    H --> I[Retest client code]
```

Không cần thực thi payload XSS trên production để chứng minh dữ liệu đi đến sink không an toàn. Có thể xác minh bằng code review, marker vô hại, test harness và cấu hình sanitizer. Nếu cần kiểm thử runtime, dùng staging hoặc môi trường cô lập, tài khoản thử nghiệm và dữ liệu giả.

## 15. Ghi nhận phát hiện và ưu tiên xử lý

Một finding DOM output nên cho biết source, sink, component, route, output context, các bước biến đổi và điều kiện kích hoạt. Bằng chứng cần che token, dữ liệu cá nhân và thông tin nhạy cảm.

| Phát hiện | Tác động có thể có | Hướng khắc phục |
|---|---|---|
| URL fragment đi vào `innerHTML` | DOM-based XSS | Dùng `textContent` hoặc sanitizer theo nhu cầu rich HTML |
| API content render raw | Stored/DOM XSS | Contextual rendering và sanitizer có allowlist |
| URL động được gán không kiểm tra | Điều hướng hoặc tải tài nguyên ngoài dự kiến | Parse URL và allowlist scheme/host |
| Input điều khiển tên thuộc tính | Event handler hoặc markup injection | Dùng property cố định, allowlist và không tạo event attribute |
| HTML có `id`/`name` tùy ý | DOM clobbering | Tránh named access, giới hạn ID/name và kiểm tra sanitizer |
| Markup biến đổi sau sanitize | Mutation XSS | Cập nhật sanitizer, giới hạn namespace và test parser behavior |
| Raw render bypass framework | Vượt qua auto-escaping | Loại bỏ bypass hoặc thêm sanitizer và review |
| Third-party script có quyền quá rộng | Đọc/sửa DOM hoặc dữ liệu | Giảm dữ liệu, cô lập và kiểm soát nguồn script |
| Thiếu Trusted Types/CSP | Tăng số đường injection có thể khai thác | Enforcement theo lộ trình và CSP nonce/hash |

Ưu tiên dựa trên khả năng dữ liệu đến từ người dùng hoặc bên ngoài, mức độ nhạy cảm của trang, quyền của người xem, phạm vi component dùng chung và khả năng thực thi. Một sink dùng trong trang quản trị hoặc được nhiều route gọi có thể tạo tác động rộng hơn một component giới hạn.

## 16. Ví dụ: render nội dung bình luận

Giả sử ứng dụng nhận bình luận từ API và hiển thị trên trang bài viết. Bình luận có thể là văn bản thuần hoặc rich text tùy loại nội dung.

**Trường hợp văn bản thuần:**

```javascript
const comment = document.createElement("p");
comment.textContent = apiComment.body;
document.querySelector("#comments").append(comment);
```

Chuỗi được đưa vào text node và không bị phân tích như HTML.

**Trường hợp rich text được cho phép:**

```javascript
const safeMarkup = DOMPurify.sanitize(apiComment.richBody, {
  USE_PROFILES: { html: true }
});

const comment = document.createElement("div");
comment.innerHTML = safeMarkup;
document.querySelector("#comments").append(comment);
```

Trường hợp rich text cần sanitizer được cấu hình và cập nhật, kiểm tra URL scheme và allowlist tag/attribute. Nếu sản phẩm không cần markup, không nên dùng nhánh này. Cần kiểm tra cả nội dung đã lưu trước đó và mọi route khác hiển thị cùng bình luận.

Trong quá trình review, nhóm kiểm tra source API, nơi lưu comment, sanitizer, component render và CSP. Họ dùng marker vô hại trong tài khoản thử nghiệm, xác nhận marker xuất hiện như text hoặc markup nằm trong allowlist, đồng thời bảo đảm không có dữ liệu của tenant khác trong response.

## 17. Theo dõi thay đổi DOM output

DOM output thay đổi khi thêm component, nâng framework, tích hợp widget, đổi sanitizer hoặc thay luồng dữ liệu. Những thay đổi này cần được theo dõi trong review và CI/CD.

Nên theo dõi:

- Source mới như query parameter, `postMessage`, storage hoặc API response.
- Sink mới hoặc thay đổi cách gọi `innerHTML`, `outerHTML`, `insertAdjacentHTML` và `document.write`.
- Thay đổi raw HTML directive hoặc bypass API của framework.
- Thay đổi sanitizer, allowlist, HTML profile hoặc Trusted Types policy.
- Thay đổi CSP, nonce/hash và nguồn script bên thứ ba.
- Thay đổi URL attribute, redirect, iframe hoặc dynamic script loading.
- Thay đổi DOM ID/name có thể ảnh hưởng named access.
- Thay đổi xử lý SVG/MathML hoặc rich text.
- Thay đổi source map, bundle hoặc dependency có ảnh hưởng đến client rendering.

Có thể tích hợp lint rule, static analysis, dependency scan và test regression vào pipeline. Các cảnh báo cần được review theo ngữ cảnh; một sink không tự chứng minh lỗ hổng nếu dữ liệu đã được xử lý an toàn, nhưng mọi bypass cần có owner và lý do rõ ràng.

Một số chỉ số có thể theo dõi:

- Số source-to-sink flow chưa được phân loại hoặc chưa có owner.
- Số raw HTML sink còn tồn tại và tỷ lệ có sanitizer/justification.
- Số phát hiện DOM XSS hoặc HTML injection còn mở.
- Tỷ lệ component rich text dùng sanitizer được duy trì.
- Tỷ lệ ứng dụng áp dụng CSP và Trusted Types theo baseline.
- Số third-party script có quyền truy cập DOM và dữ liệu nhạy cảm.
- Số thay đổi DOM sink hoặc bypass được review trước phát hành.
- Thời gian xử lý finding từ phát hiện đến retest.

## 18. Những hiểu lầm thường gặp

- **“Dữ liệu từ API cùng domain là an toàn.”** API có thể trả dữ liệu bắt nguồn từ người dùng hoặc bên thứ ba.
- **“Chỉ `innerHTML` mới nguy hiểm.”** URL, CSS, script, template và các helper framework cũng có thể là sink.
- **“DOMParser làm HTML an toàn.”** Parser chỉ phân tích; nó không sanitize hoặc xác minh nội dung.
- **“Sanitizer có nghĩa mọi HTML đều an toàn.”** Policy, phiên bản, namespace và thay đổi sau sanitize đều ảnh hưởng kết quả.
- **“Framework tự động escape mọi trường hợp.”** Raw HTML directive và bypass API có thể bỏ qua bảo vệ mặc định.
- **“Trusted Types tự làm sạch chuỗi.”** Policy tạo trusted value phải thực hiện sanitization đúng cách.
- **“HttpOnly ngăn DOM XSS.”** Script vẫn có thể thao tác DOM và gửi request trong phiên người dùng.
- **“Shadow DOM là sandbox bảo mật.”** Shadow DOM đóng gói giao diện, không tạo ranh giới bảo mật đầy đủ.
- **“ID và name chỉ là nhãn HTML.”** Named properties có thể ảnh hưởng đến cách code truy cập object trong DOM.
- **“CSP thay thế sửa sink.”** CSP là lớp giảm thiểu; source-to-sink flow vẫn cần được xử lý đúng.

## 19. Checklist DOM output review

- [ ] Đã lập danh sách source từ URL, API, storage, form, `postMessage` và third-party callback chưa?
- [ ] Đã lập danh sách sink trong JavaScript, framework và helper nội bộ chưa?
- [ ] Đã trace source-to-sink qua mọi bước decode, transform và validation chưa?
- [ ] Dữ liệu text có dùng `textContent`, text node hoặc cơ chế render an toàn không?
- [ ] `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` và parser API có được kiểm soát không?
- [ ] URL được parse và allowlist scheme/host trước khi gán vào DOM chưa?
- [ ] CSS và class động có dùng allowlist thay vì ghép chuỗi tùy ý không?
- [ ] Rich HTML có sanitizer được duy trì và allowlist rõ ràng không?
- [ ] DOMParser/fragment có bị hiểu nhầm là cơ chế sanitize không?
- [ ] Framework raw HTML directive và bypass API có owner/justification không?
- [ ] DOM clobbering qua `id`/`name` và named property đã được xem xét chưa?
- [ ] Mutation XSS và các namespace HTML/SVG/MathML có phù hợp với policy không?
- [ ] Trusted Types policy có thực sự sanitize và được review không?
- [ ] CSP có nonce/hash và nguồn script được giới hạn theo nhu cầu không?
- [ ] Third-party script, iframe và `postMessage` có ranh giới tin cậy rõ ràng không?
- [ ] Kiểm thử dùng marker vô hại, dữ liệu giả và môi trường được phê duyệt chưa?
- [ ] Finding có source, sink, context, owner, remediation và retest evidence không?
- [ ] Thay đổi DOM sink, sanitizer, CSP và framework có được theo dõi trong CI/CD không?

## Kết luận

DOM output là nơi dữ liệu được JavaScript đưa vào cấu trúc và hành vi của trình duyệt. Khi theo dõi source-to-sink, dùng text API cho nội dung văn bản, kiểm tra URL và CSS theo allowlist, sanitize rich HTML, hạn chế raw render, xử lý DOM clobbering và mutation XSS, đồng thời áp dụng Trusted Types/CSP phù hợp, đội ngũ có thể giảm nguy cơ DOM-based XSS và kiểm soát tốt hơn cách dữ liệu không đáng tin tác động đến giao diện web.
