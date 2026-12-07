# XSS phản chiếu và cách đối chiếu ngữ cảnh phản hồi

Một endpoint tìm kiếm nhận tham số `q` và hiển thị “Kết quả cho: ...”. Nếu ứng dụng đưa trực tiếp giá trị `q` vào nội dung HTML, thuộc tính thẻ, đoạn JavaScript hoặc URL mà không áp dụng bảo vệ đúng ngữ cảnh, dữ liệu của người gọi có thể được trình duyệt **diễn giải thành mã hoặc hành vi**, thay vì chỉ là văn bản. Đây là tình huống điển hình của **XSS phản chiếu (reflected cross-site scripting)**. Tuy nhiên, việc một chuỗi thử nghiệm xuất hiện trong HTTP response chưa đủ để kết luận ứng dụng có XSS: cần xem nó được đặt vào **ngữ cảnh nào, đã được biến đổi/encode ra sao và trình duyệt thực sự xử lý thế nào**.

Bài thuộc chương **Bảo mật trình duyệt** của module **DEVSECOPS_SAST_DAST**. Mục tiêu là kiểm tra đúng ranh giới giữa dữ liệu không tin cậy và ngữ cảnh hiển thị trên trình duyệt, đối chiếu kết quả **SAST bằng Semgrep/CodeQL** với **DAST bằng OWASP ZAP**, xử lý cảnh báo sai và đưa các phép kiểm thử an toàn vào **CI/CD**.

**Sau bài này, bạn có thể:**

- Phân biệt reflected XSS với stored XSS, DOM-based XSS và phản hồi chỉ chứa văn bản đã encode.
- Xác định đường **source → biến đổi → output sink → ngữ cảnh trình duyệt** của dữ liệu từ query, path, body, header hoặc lỗi ứng dụng.
- Nhận diện các ngữ cảnh HTML text, HTML attribute, JavaScript, JSON, URL, CSS và DOM; chọn cách bảo vệ phù hợp thay vì dùng một hàm escape chung.
- Xây dựng phép kiểm chứng trên staging bằng **marker vô hại**, so sánh response thô với DOM sau render và tránh kết luận chỉ từ việc có hoặc không có alert của scanner.
- Sửa lỗi ở template Spring/Thymeleaf, DOM API và HTTP response; đánh giá CSP, Trusted Types và các biện pháp phòng thủ bổ sung.
- Tạo test hồi quy cho từng ngữ cảnh và thiết kế quality gate phân biệt confirmed finding, false positive và scan chưa đủ coverage.

> **Nguyên tắc thực hành:** Chỉ kiểm thử ứng dụng được cấp phép, ưu tiên staging cô lập với tài khoản/dữ liệu giả. Các marker của bài học không thực thi JavaScript và không truy cập thông tin người dùng. Không cần dùng payload đánh cắp cookie, gửi dữ liệu ra ngoài hoặc vượt quyền để chứng minh lỗi render. Nếu phát hiện đường có khả năng thực thi script, dừng tại bằng chứng đủ xác minh theo phạm vi đã cho phép.

## 1. XSS phản chiếu là gì và khác những dạng khác ra sao?

**Reflected XSS** xuất hiện khi ứng dụng lấy dữ liệu từ **request hiện tại** và đưa nó trở lại response theo cách cho phép trình duyệt diễn giải thành nội dung chủ động trong origin của ứng dụng. Dữ liệu đầu vào thường nằm ở query parameter, path, form, header, fragment được JavaScript xử lý hoặc thông điệp lỗi.

Ví dụ người dùng gọi trang tìm kiếm:

```http
GET /search?q=Quarterly HTTP/1.1
Host: staging.example.test
Accept: text/html
```

Nếu response trả:

```html
<h1>Kết quả cho: Quarterly</h1>
```

điều đó là **chức năng bình thường**. Nguy cơ xảy ra nếu input từ `q` được **ghép thành mã HTML/JavaScript** mà không bảo vệ đúng bối cảnh; một chuỗi có ký tự đặc biệt có thể thay cấu trúc trang hoặc được thực thi theo ngữ nghĩa của browser.

| Loại XSS | Nguồn dữ liệu | Đặc điểm chính | Kiểm chứng phù hợp |
|---|---|---|---|
| **Reflected XSS** | Request hiện tại: query, body, header, path | Giá trị được phản hồi trong cùng chu kỳ xử lý | So input với response/DOM và ngữ cảnh |
| **Stored XSS** | Dữ liệu được lưu rồi người khác xem: comment, profile, ticket | Có bước lưu và phát lại sau đó | Kiểm tra luồng lưu → đọc, nhiều phiên |
| **DOM-based XSS** | DOM source như `location.search`, `location.hash`, `postMessage` | JavaScript client-side đưa dữ liệu đến DOM sink nguy hiểm | Truy vết runtime JS và thay đổi DOM |
| **Reflected DOM XSS** | Request ảnh hưởng dữ liệu JS nhận ngay, hoặc URL được JS đọc | Có thể đồng thời mang tính reflected và DOM-based | Kiểm tra cả response server và client-side sink |

Các tên không hoàn toàn loại trừ lẫn nhau: một lỗi có thể **phản chiếu dữ liệu từ request** rồi chỉ được thực thi khi JavaScript ở client xử lý. Mục đích của phân loại là xác định **đường đi và biện pháp sửa**, không chỉ gán nhãn.

**CWE liên quan:** CWE-79 thường dùng cho các dạng XSS. Kết luận một trường hợp cụ thể cần kèm ngữ cảnh, nguồn dữ liệu, cách trình duyệt diễn giải và tác động; một alert có CWE-79 không tự bảo đảm đã xác minh lỗ hổng.

## 2. Điều kiện để dữ liệu phản chiếu trở thành XSS

Một kết luận XSS có chất lượng cần trả lời được bốn câu hỏi:

1. **Người gọi có kiểm soát dữ liệu không?** Ví dụ `q` được nhận từ HTTP mà không ràng buộc bởi một giá trị đáng tin.
2. **Dữ liệu có đi đến response/DOM được trình duyệt diễn giải không?** Một chuỗi được ghi vào log server, file CSV hoặc JSON trả cho service-to-service khác chưa tự tạo XSS trên trang HTML.
3. **Ngữ cảnh có cho phép input làm đổi cấu trúc hoặc hành vi chủ động không?** HTML text, attribute, JavaScript, URL và CSS có quy tắc phân tích khác nhau.
4. **Biện pháp bảo vệ có đúng tại điểm xuất không?** HTML encoding không tự giải quyết JavaScript string, URL scheme hoặc giá trị event-handler. CSP có thể giảm tác động, nhưng không thay cho output encoding.

```mermaid
flowchart LR
    A["HTTP q / path / header / body"] --> B["Controller / view model"]
    B --> C["Template / JSON / script / DOM"]
    C --> D{"Ngữ cảnh phản hồi"}
    D -->|HTML text| E["Encode cho HTML text"]
    D -->|HTML attribute| F["Quote + attribute encoding"]
    D -->|JavaScript| G["Serialization đúng JS/JSON; ưu tiên tránh inline"]
    D -->|URL| H["Allowlist scheme + URL validation + attribute encode"]
    D -->|DOM| I["textContent / API không parse HTML"]
    E --> J["Browser render"]
    F --> J
    G --> J
    H --> J
    I --> J
```

**Quan trọng:** một đường dữ liệu có vẻ “được sanitize” không phải bằng chứng an toàn nếu chưa biết **sanitize cho ngữ cảnh nào**. Một hàm thay dấu ngoặc nhọn hay dấu nháy có thể không phù hợp với nơi output thực tế được dùng.

### Ba hiện tượng cần phân biệt

- **Reflection có kiểm soát:** người dùng nhập `<em>demo</em>`, response chứa `&lt;em&gt;demo&lt;/em&gt;` và DOM hiển thị nguyên văn chuỗi đầu vào như văn bản. Đây là phản chiếu **không làm thay cấu trúc DOM** trong HTML-text context.
- **HTML injection:** cùng input tạo ra phần tử `<em>` thực trong DOM. Điều này chứng minh input có thể làm thay đổi HTML structure ở điểm thử, là dấu hiệu cần xử lý; chưa tự chứng minh đã có JavaScript execution.
- **XSS đã được xác minh:** có bằng chứng trong môi trường cho phép rằng dữ liệu không tin cậy đi vào ngữ cảnh thực thi/điều khiển mã; không nhất thiết cần thực thi hành vi gây hại để xác nhận rủi ro.

## 3. Lập bản đồ nguồn dữ liệu và nơi phản chiếu

Một ứng dụng có thể phản chiếu input tại nhiều điểm hơn kết quả tìm kiếm.

| Source | Ví dụ | Vị trí xuất hiện | Câu hỏi cần kiểm tra |
|---|---|---|---|
| Query string | `/search?q=...` | Heading kết quả, title, URL lọc | HTML text hay giá trị thuộc tính? |
| Path segment | `/products/{slug}` | Breadcrumb, thông báo 404, `canonical` link | Có decode/encode nhiều lớp không? |
| Form body | `name`, `message` | Form validation error, preview, confirmation | Có được render thành HTML không? |
| Header | `User-Agent`, `Referer`, locale header | Debug page, error message | Header có do client điều khiển và bị đưa vào view không? |
| Cookie hoặc session metadata | `displayName`, locale | Banner, navbar, lỗi đăng nhập | Có được server xác minh và encode không? |
| API error message | `error.detail` | Toast, dialog, trang lỗi | Client dùng `innerHTML` hay `textContent`? |
| Server response từ API nội bộ | Trường do user từng ghi | Dashboard, widgets | Stored hoặc second-order hay reflected? |
| Browser location | `location.search/hash` | Client-side routing và DOM update | DOM-based sink nào nhận giá trị? |

**Giới hạn tin cậy:** dữ liệu từ API nội bộ hoặc database không tự động an toàn. Nếu attacker có thể điều khiển nội dung ở một bước trước đó, nó vẫn cần được xử lý như dữ liệu không tin cậy khi đưa ra trình duyệt.

Khi truy vết bằng SAST, ghi **đúng chuỗi biến đổi**: input → URL decoding → normalization → validation → view model → template/serializer → output sink. Bước biến đổi có thể làm khác hành vi; ví dụ encode đúng một lần ở controller rồi được template escape thêm một lần tạo double encoding, hoặc template dùng “raw HTML” làm mất tác dụng của bước kiểm soát.

### Kết hợp API và browser

Nếu endpoint trả `application/json`, phải xác định **cách client tiêu thụ**: dùng `textContent`, gán input vào thuộc tính an toàn, hay dùng `innerHTML`/template engine? JSON hợp lệ không tự thành XSS nếu chỉ được xem như dữ liệu; nhưng cùng chuỗi JSON có thể trở thành nguy hiểm khi được nhúng vào script inline hoặc chuyển thành HTML không an toàn.

## 4. Ngữ cảnh phản hồi quyết định cách phòng ngừa

Bảng này là trọng tâm của bài. Một marker có ký tự giống nhau có thể cho kết luận khác nhau tùy nơi xuất hiện.

| Context | Ví dụ điểm xuất | Bảo vệ ưu tiên | Sai lầm thường gặp |
|---|---|---|---|
| **HTML text node** | `<p>...</p>` | HTML text encoding; template auto-escape | Nối raw input vào response |
| **HTML attribute có quote** | `<input value="...">` | Quote attribute và attribute encoding | Không quote hoặc chỉ escape `<` |
| **HTML attribute dạng sự kiện** | `onclick="..."` | **Không chèn dữ liệu vào code event handler**; dùng listener riêng | Dùng HTML escaping rồi nghĩ đã an toàn cho JS |
| **JavaScript string/script** | Inline `<script>...` | Tránh inline; nếu bắt buộc, serialization đúng cho cả HTML-script và JS context | Dùng HTML encoding như JS escaping; quên `</script>` |
| **JSON response** | `Content-Type: application/json` | JSON serializer chuẩn + content type chính xác | Ghép JSON thủ công, hoặc client đưa JSON field vào `innerHTML` |
| **URL attribute** | `href`, `src`, `action` | URL/scheme allowlist + attribute encoding | Chỉ HTML-escape nhưng chấp nhận scheme chủ động |
| **CSS context** | `style` hoặc style tag | Tránh CSS từ user; allowlist thuộc tính/giá trị | Coi HTML escaping là đủ cho CSS grammar |
| **DOM text** | `textContent` | Dùng text API | Đổi sang `innerHTML` để “hỗ trợ format” |
| **DOM markup** | `innerHTML`, `insertAdjacentHTML` | Tránh; nếu cần rich HTML, sanitizer đáng tin đúng policy | Dùng regex tự viết để xóa vài tag |
| **HTML trong SVG/MathML** | Embedded markup | Không đưa markup không tin cậy trực tiếp; sanitizer phù hợp | Chỉ kiểm thử thẻ HTML thông thường |

**Không tồn tại một “escape XSS” đúng cho mọi ngữ cảnh.** Kiểm thử phải ghi rõ **input cuối cùng được parse bởi cú pháp nào**: HTML, JS, URL, CSS hay một chuỗi xử lý gồm nhiều cú pháp.

### Ngữ cảnh lồng nhau

Ví dụ một giá trị nằm trong **URL được đặt trong thuộc tính HTML**: trước hết phải xác nhận URL và scheme được cho phép, sau đó encode để đưa giá trị vào thuộc tính HTML có quote. Nếu giá trị nằm trong **JavaScript string bên trong HTML script element**, phải xét cả bước parse HTML và parse JavaScript; không thể chỉ gọi `replaceAll("'", "\\'")` rồi cho rằng an toàn.

## 5. HTML text: phân biệt văn bản với markup thật

Một controller Spring nhận từ khóa tìm kiếm:

```java
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@Controller
class SearchPageController {
    @GetMapping("/search")
    String search(
        @RequestParam(defaultValue = "") String q,
        Model model
    ) {
        model.addAttribute("query", q);
        return "search";
    }
}
```

Controller **chỉ đưa dữ liệu vào model**. Lời gọi `model.addAttribute` không tự quyết định có XSS hay không; cách template đưa `query` ra response mới là yếu tố then chốt.

Với **Thymeleaf**, cách đưa giá trị vào HTML text node an toàn hơn là sử dụng cơ chế escape của engine:

```html
<!-- templates/search.html: ví dụ an toàn cho vùng văn bản -->
<!doctype html>
<html lang="vi" xmlns:th="http://www.thymeleaf.org">
<head>
  <meta charset="utf-8">
  <title>Search</title>
</head>
<body>
  <h1>Kết quả cho:
    <span data-testid="search-query" th:text="${query}">Từ khóa</span>
  </h1>
</body>
</html>
```

**Ý tưởng quan trọng:** `th:text="${query}"` lấy giá trị từ model và escape khi đưa vào **văn bản HTML**, ngăn input trở thành thẻ mới tại vị trí này. Khả năng escaping vẫn phải được kiểm chứng trên template và phiên bản Thymeleaf thực tế của dự án.

**Dạng cần cảnh báo:**

```html
<!-- KHÔNG dùng với input không tin cậy nếu chưa sanitizer đúng policy. -->
<span th:utext="${query}"></span>
```

`th:utext` cho phép xuất **unescaped text**; đó là dấu hiệu đáng review khi nguồn là user input. Tuy nhiên, không thể kết luận mọi `th:utext` đều có XSS: nếu value là markup tĩnh do server kiểm soát hoặc HTML đã được sanitize đúng chính sách, kết quả và mức rủi ro khác. Phải truy ngược nguồn và kiểm chứng.

### Hai marker thử nghiệm không thực thi script

Dùng `MARKER_REFLECT_001` để xác nhận có reflection. Sau đó dùng marker cấu trúc **vô hại**:

```text
<em data-xss-probe="1">MARKER_REFLECT_001</em>
```

Với khu vực hiển thị **văn bản thuần**:

- Response thô có thể chứa HTML entities như `&lt;em data-xss-probe=...&gt;`. Browser DOM sẽ có `textContent` bằng đúng chuỗi người dùng nhập.
- DOM **không được có element** `em[data-xss-probe="1"]` do input tạo ra.
- Nếu DOM xuất hiện element mới `<em>`, input đang ảnh hưởng cấu trúc HTML. Đây là **HTML injection** tại ngữ cảnh kiểm tra, cần triage và sửa; nó chưa phải bằng chứng payload JavaScript đã được thực thi.

Kết quả phải đối chiếu với **hợp đồng giao diện**. Nếu trường đó được phép hiển thị rich HTML đã sanitize, test “không được có `em`” có thể là **false positive của test**; cần chính sách allowlist markup và bộ test về các cấu trúc chủ động không được phép.

## 6. HTML attribute: quote và encoding theo thuộc tính

Một trường tìm kiếm có thể phản chiếu từ khóa trong `value`:

```html
<input type="text" name="q" value="TEXT_FROM_REQUEST">
```

Nếu giá trị được chèn thô vào thuộc tính có quote, ký tự dấu nháy có thể kết thúc giá trị thuộc tính và thay đổi cấu trúc thẻ. HTML attribute encoding đúng làm các ký tự đặc biệt trở thành **nội dung attribute**, không phải cú pháp tạo attribute khác.

Thí nghiệm dùng marker không gây thực thi:

```text
" data-xss-probe="marker-attr-001
```

Nếu phần tử input có thêm attribute `data-xss-probe` sau render, đó là dấu hiệu **attribute boundary bị phá**. Nếu marker chỉ nằm bên trong giá trị `value` như văn bản, và không tạo thêm attribute, đó là kết quả mong đợi cho điểm output này.

### Ví dụ Thymeleaf ở thuộc tính

```html
<!-- Query là giá trị dữ liệu trong thuộc tính đã được engine xử lý. -->
<input type="text" name="q" th:value="${query}">
```

Dù engine hỗ trợ escape giá trị, nên **luôn quote attribute trong HTML source** và kiểm tra cú pháp chính xác. Đừng dùng phép nối chuỗi để dựng nguyên tag HTML từ input rồi đưa qua `th:utext`.

**Một khác biệt quan trọng:** không được dùng input không tin cậy làm **tên attribute**, tên tag hoặc nội dung event-handler. Ví dụ `onclick`, `onerror` có ngữ nghĩa JavaScript, nên “đã HTML-escape” chưa giải quyết rủi ro nếu ứng dụng cố tình đưa input vào code được thực thi. Dùng `addEventListener` với logic cố định, truyền dữ liệu qua thuộc tính dữ liệu được encode/DOM API phù hợp.

## 7. URL: HTML encoding chưa đủ nếu scheme nguy hiểm

Một link có thể chứa input như sau:

```html
<a href="USER_SUPPLIED_URL">Xem liên kết</a>
```

Bảo vệ chỉ bằng HTML attribute encoding giúp giữ cấu trúc thẻ, nhưng **không xác định URL đích có an toàn hay không**. Một URL với scheme chủ động/không được phép có thể bị browser xử lý khác với URL HTTP thông thường. Để giảm rủi ro:

1. Xác định link chỉ được dẫn đến **đường dẫn nội bộ**, hoặc một allowlist scheme/host cụ thể theo nhu cầu nghiệp vụ.
2. Phân tích URL bằng API phù hợp và kiểm tra scheme, origin/host, redirect, path và encoding; đừng chỉ tìm chuỗi `"http"` ở đầu.
3. Chuẩn hóa và giới hạn theo chính sách, bao gồm các dạng URL tương đối/protocol-relative khi liên quan.
4. Đưa URL **đã được chấp thuận** vào thuộc tính có quote bằng cơ chế attribute encoding.
5. Với link mở tab mới, áp dụng `rel="noopener noreferrer"` khi phù hợp và kiểm soát `target` theo thiết kế; đó là phòng thủ cho liên kết, không thay thế URL validation.

### Không đánh đồng URL validation với HTML escaping

- `href` cần kiểm tra loại URL/scheme.
- `src` của image hoặc media có chính sách tài nguyên khác với link điều hướng.
- `form action` quyết định nơi gửi dữ liệu, có thể làm lộ input nếu cho phép URL tùy ý.
- `iframe src` và `srcdoc` có mức rủi ro riêng; `srcdoc` chứa HTML, không thể xử lý như URL thông thường.

Một trang có **CSP** nghiêm ngặt có thể hạn chế thực thi một số hành vi, nhưng CSP không phải lý do để cho phép input không tin cậy được chuyển thành URL tùy ý.

## 8. JavaScript và JSON: hai lớp parser khác nhau

### Tránh nhúng dữ liệu vào inline script

Ví dụ dễ gây lỗi:

```html
<script>
  const searchQuery = "USER_INPUT_INSERTED_HERE";
</script>
```

Ở đây dữ liệu phải an toàn không chỉ theo **JavaScript string grammar** mà còn theo **HTML parser** bao quanh `<script>`. Trong HTML, trình phân tích HTML có thể xử lý chuỗi kết thúc script trước khi JavaScript parser xử lý nội dung như string. Vì vậy, không tự viết một vài phép thay dấu nháy để cố xử lý toàn bộ ngữ cảnh.

**Giải pháp ưu tiên:** tránh inline script chứa dữ liệu của user. Trả dữ liệu từ API JSON bằng JSON serializer chuẩn, nhận trên client bằng `fetch()` rồi gắn vào DOM bằng `textContent` hoặc thuộc tính thích hợp.

```javascript
async function renderSearchSummary() {
  const response = await fetch("/api/search-summary", {
    credentials: "same-origin"
  });
  if (!response.ok) throw new Error("Không tải được dữ liệu");

  const data = await response.json();
  document.querySelector("#search-summary").textContent =
    String(data.query ?? "");
}
```

Trong ví dụ này, **chuỗi từ JSON không được parse thành HTML** tại điểm gắn DOM. Bản thân API vẫn cần kiểm tra authentication/authorization và response content type; `textContent` không phòng ngừa lỗi nếu cùng giá trị được dùng ở một sink nguy hiểm khác.

### JSON response đúng cần gì?

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff

{"query":"<em data-xss-probe=\"1\">MARKER_REFLECT_001</em>"}
```

Một chuỗi có dấu `<` bên trong **JSON hợp lệ** chưa tự chứng minh XSS: trình duyệt không tự biến dữ liệu JSON của API thành phần tử HTML ở trang khác. Cần xem client dùng `textContent`, `innerHTML`, template renderer hay thư viện nào.

**Không nên dựng JSON bằng string concatenation**; dùng serializer chuẩn để escape chuỗi và kiểu dữ liệu đúng. Cẩn trọng khi nhúng serialized JSON **trực tiếp vào HTML `<script>`**, vì phải xét thêm HTML script parsing; nên tránh thiết kế này hoặc dùng cơ chế escaping đúng và được framework hỗ trợ.

### JavaScript context khác HTML text

Các thao tác cần review:

- Chèn input vào string literal, template literal hoặc code source.
- Dùng `eval` hoặc `new Function` với input.
- Dùng `setTimeout`/`setInterval` theo dạng string code.
- Chèn input vào inline event handler.
- Gán raw HTML vào DOM thay vì text.

Không mặc định mọi hoạt động chuỗi trong JavaScript là XSS; rủi ro phụ thuộc **sink có diễn giải như mã/HTML hay chỉ lưu/hiển thị dưới dạng text**.

## 9. DOM-based reflected XSS: khi response server không chứa input

Một ứng dụng SPA có thể trả HTML shell cố định và để JavaScript đọc tham số URL:

```javascript
const params = new URLSearchParams(window.location.search);
const query = params.get("q") ?? "";

// Ví dụ có nguy cơ: query có thể được parse thành HTML markup.
document.querySelector("#summary").innerHTML = query;
```

Đường này có thể không phản chiếu input trong **HTTP response bytes từ server**. Nếu chỉ tìm marker trong `response.text()`, DAST dễ bỏ sót. Cần quan sát **DOM sau khi script chạy**, xác định input đến từ `location.search` và đi vào `innerHTML`.

Cách sửa cho chức năng chỉ cần văn bản:

```javascript
const params = new URLSearchParams(window.location.search);
const query = params.get("q") ?? "";

// Chuỗi được coi là text, không phải HTML.
document.querySelector("#summary").textContent = query;
```

Nếu nghiệp vụ yêu cầu rich text có định dạng, phải xác định tập markup cho phép, dùng **sanitizer được duy trì** phù hợp ngữ cảnh và áp dụng chính sách khi chèn DOM. Không viết regex tùy ý để xóa tag hoặc chỉ bỏ `<script>`: HTML có nhiều cú pháp, thuộc tính, namespace và cơ chế thực thi khác.

### Những DOM sink cần rà soát

| Sink/API | Hành vi | Hướng xử lý |
|---|---|---|
| `element.textContent` | Đặt nội dung văn bản | Ưu tiên cho text không tin cậy |
| `document.createTextNode` | Tạo node văn bản | Ưu tiên khi dựng DOM theo từng phần |
| `element.setAttribute("title", text)` | Gán dữ liệu attribute | Phù hợp cho attribute không thực thi; cần chọn đúng tên attribute |
| `element.innerHTML` | Parse chuỗi thành HTML | Tránh với input không tin cậy; sanitize nếu buộc dùng rich HTML |
| `element.outerHTML` / `insertAdjacentHTML` | Thay/chèn markup parse bởi browser | Rà soát theo HTML sink |
| `document.write` | Ghi markup vào document | Tránh trong code mới, đặc biệt với input |
| `eval` / `Function` | Diễn giải chuỗi thành JavaScript | Không đưa input không tin cậy tới đây |
| `location.href` / `window.open` | Điều hướng | Validate URL/scheme/origin, không coi là text sink |
| `setAttribute("on...", value)` | Gán handler trong một số trường hợp | Không dùng dữ liệu ngoài cho handler code |

**Nuance:** `setAttribute` an toàn tương đối với những thuộc tính dữ liệu vô hại, không an toàn như một sanitizer chung. Tên thuộc tính và nội dung quyết định semantics: `title` khác `href` và khác `onclick`.

### DOM XSS và CSP/Trusted Types

CSP có thể hạn chế script thực thi trong nhiều tình huống. **Trusted Types** (trên các trình duyệt hỗ trợ, chủ yếu hệ Chromium) có thể hỗ trợ chính sách khiến một số DOM sink yêu cầu giá trị đã qua cơ chế được kiểm soát. Nhưng cả hai đều **phòng thủ bổ sung**; chúng không tự giải quyết việc render sai ngữ cảnh, thiếu URL validation hoặc browser khác không hỗ trợ đầy đủ.

## 10. Đối chiếu response theo ngữ cảnh: quy trình xác minh

Một finding reflected XSS nên được xác minh bằng **bằng chứng của cả luồng dữ liệu và ngữ cảnh phản hồi**, không chỉ việc scanner tìm được marker.

### Bước 1 — Ghi input và điều kiện chạy

Ghi method, route template, parameter, content type, user/role, trạng thái login, locale, feature flag và version artifact. Ví dụ:

```text
Method: GET
Route: /search
Input: q
Role: anonymous
Expected context: HTML text in #search-query
Test data: MARKER_REFLECT_001
Artifact: commit/image digest của staging (ghi khi chạy)
```

### Bước 2 — Gửi marker trung tính

Trước hết dùng chuỗi không có markup như `MARKER_REFLECT_001`. Xem response có phản chiếu hay không, ở đâu, bao nhiêu lần, và liệu có redirect hoặc một API khác phụ trách render.

**Không tìm thấy marker** có thể do input được normalize, app đổi route, response cache, auth lỗi, branch chưa kích hoạt hoặc chỉ có **client-side reflection**. Không có marker trong một response chưa chứng minh “không có XSS”.

### Bước 3 — Chọn marker vô hại theo vị trí

| Vị trí nghi ngờ | Marker không thực thi | Cần xác minh |
|---|---|---|
| HTML text | `<em data-xss-probe="1">MARKER</em>` | Có tạo element mới hay chỉ hiển thị text? |
| Quoted HTML attribute | `" data-xss-probe="marker` | Có tạo attribute ngoài dự kiến không? |
| JS string | Chuỗi chứa dấu quote/backslash được quy định trong fixture | Có được serialize thành data hay làm đổi cú pháp script? |
| JSON | Chuỗi chứa `<`, `"`, newline theo fixture | Response còn JSON hợp lệ và client sử dụng như dữ liệu? |
| URL attribute | URL test thuộc allowlist và biến thể scheme không hợp lệ | Scheme/origin nào được chấp thuận, có redirect không? |
| DOM source | Marker nằm trong `location.search` | DOM sau render có node mới hoặc HTML sink không? |

Không cần thực thi JavaScript để nhận biết một trường HTML text không được escape. Một marker cấu trúc **chỉ làm xuất hiện phần tử vô hại** là đủ để chứng minh **HTML injection** trong bối cảnh đó; việc xếp hạng thành XSS cần xem khả năng đi tới ngữ cảnh chủ động và chính sách lọc thực tế.

### Bước 4 — So response thô với DOM đã parse

Đối chiếu **hai lớp**:

1. **HTTP response bytes:** `Content-Type`, `charset`, `X-Content-Type-Options`, body, redirect, HTTP status; ký tự đã được encode như thế nào?
2. **DOM runtime:** node, attribute, textContent, JavaScript-generated changes, DOM structure trong browser với CSP hiện hành.

Ví dụ với HTML-text context:

| Input | Response thô kỳ vọng | DOM kỳ vọng |
|---|---|---|
| `MARKER_REFLECT_001` | Có marker trong text | Text node hiển thị marker |
| `<em>MARKER</em>` | `&lt;em&gt;MARKER&lt;/em&gt;` hoặc encoding tương đương | Hiển thị nguyên văn `<em>MARKER</em>`, không tạo `em` |
| `" data-xss-probe="x` trong `value` | Dấu quote được encode phù hợp | Vẫn một thuộc tính value, không tạo attribute mới |

**Đừng so sánh response thô bằng một chuỗi duy nhất** nếu framework có thể dùng entity tương đương hoặc Unicode normalization khác. Khi kiểm tra thuộc tính, DOM API và parser cho kết quả sát hành vi browser hơn. Khi kiểm tra JavaScript context, phải xét **cách browser parse HTML script block**, không chỉ giá trị string cuối cùng.

### Bước 5 — Kiểm tra các biến thể làm đổi ngữ cảnh

- Cùng input có được phản chiếu ở **heading, input value, page title, script và link** cùng lúc không?
- Có phản hồi khác cho `Accept: text/html` và `Accept: application/json` không?
- Trang 404/validation error có dùng template riêng, bỏ qua escaping của trang thành công không?
- Có chế độ desktop/mobile, locale khác, feature flag hoặc A/B variant dùng render khác không?
- Có response cache/CDN/proxy thay đổi `Content-Type` hoặc chèn header/template không?
- Sau khi redirect, input xuất hiện trong `Location` header hoặc trang đích nào?

Một endpoint có thể **an toàn ở chỗ phản chiếu thứ nhất** nhưng có lỗi ở chỗ thứ hai. Đánh giá từng **sink × context**, không gộp toàn bộ trang vào một kết luận.

## 11. Ví dụ Spring/Thymeleaf: lỗi thật nằm ở template

Cùng controller đưa `q` vào model, nhưng có thể tồn tại ba template implementation:

```html
<!-- Cách A: escape như HTML text -->
<p>Search: <span th:text="${query}"></span></p>

<!-- Cách B: in unescaped markup, cần xem nguồn/sanitizer -->
<p>Search: <span th:utext="${query}"></span></p>

<!-- Cách C: hiển thị giá trị trong thuộc tính bằng engine -->
<input type="search" th:value="${query}">
```

Trong ví dụ trên, `${query}` là biểu thức model của Thymeleaf. Với **A** và **C**, engine áp dụng escaping tại vùng output tương ứng theo contract; với **B**, unescaped output là điểm rà soát đặc biệt. Nếu vẫn cần `th:utext` cho rich HTML, phải chứng minh **sanitizer đáng tin bảo vệ toàn bộ đường đi của dữ liệu**.

### Vì sao chỉ “sanitize input” có thể không đủ?

Giả sử controller chạy `escapeHtml(q)` rồi lưu giá trị vào model. Nếu template lại encode, user có thể thấy `&amp;lt;` do **double encoding**. Nếu giá trị được dùng ở ngữ cảnh JavaScript sau đó, HTML escaping của controller chưa chắc đủ. Vì vậy, thiết kế nên giữ **dữ liệu dưới dạng dữ liệu** trong mô hình và áp dụng **output encoding tại sink**, bằng đúng template engine/API cho ngữ cảnh hiển thị.

Input validation vẫn cần để giới hạn độ dài, schema, loại giá trị và ngữ nghĩa tìm kiếm, nhưng **không thay thế output encoding**. User hợp lệ có thể nhập dấu `<`, `>`, quote hoặc tên chứa dấu nháy.

### Khi response là HTML dựng thủ công

Một Java Servlet hoặc handler có thể ghi thẳng vào output:

```java
// MÃ KHÔNG AN TOÀN: ví dụ để nhận diện raw reflection.
String q = request.getParameter("q");
response.setContentType("text/html; charset=UTF-8");
response.getWriter().write("<p>Search: " + q + "</p>");
```

Dữ liệu `q` đi trực tiếp vào vùng **HTML text** mà không được encode. Hướng khắc phục là dùng template engine auto-escape, hoặc bộ encoding được duy trì **đúng ngữ cảnh HTML text** tại lúc ghi. Không dùng cùng cơ chế này để viết JavaScript string, URL scheme hay CSS.

Nếu API đơn giản chỉ cần trả dữ liệu thuần, `text/plain` với MIME type đúng có thể phù hợp hơn; tuy nhiên, việc thay response content type phải theo hợp đồng client và cần xác minh không có chỗ khác đưa text sang HTML sink.

## 12. Ví dụ Playwright: kiểm tra reflection an toàn bằng DOM

Một browser-based test cho trang `/search` có thể kiểm tra rằng input trông giống markup nhưng được hiển thị **nguyên văn như text**. Không cần tải file ngoài, tạo event handler hay thực thi script từ input.

```typescript
// tests/security/reflected-xss.spec.ts
import { test, expect } from '@playwright/test';

test('search query remains text, not HTML markup', async ({ page }) => {
  const baseUrl = process.env.DAST_STAGING_BASE_URL;
  const approvedHost = process.env.DAST_APPROVED_HOST;

  if (!baseUrl || !approvedHost) {
    throw new Error('Thiếu staging URL/host được phê duyệt');
  }

  const origin = new URL(baseUrl);
  if (origin.protocol !== 'https:' || origin.hostname !== approvedHost) {
    throw new Error('Không chạy trên host ngoài phạm vi staging');
  }

  const marker = 'MARKER_REFLECT_001';
  const probe = '<em data-xss-probe="1">' + marker + '</em>';

  const target = new URL('/search', origin);
  target.searchParams.set('q', probe);

  const response = await page.goto(target.toString(), {
    waitUntil: 'domcontentloaded'
  });

  expect(response).not.toBeNull();
  expect(response!.status()).toBe(200);

  // Hợp đồng của endpoint này là HTML.
  const contentType = response!.headers()['content-type'] ?? '';
  expect(contentType).toContain('text/html');

  const value = page.locator('[data-testid="search-query"]');
  await expect(value).toHaveText(probe);

  // Đảm bảo chuỗi do user nhập không tạo thẻ <em> thực trong DOM.
  await expect(page.locator('em[data-xss-probe="1"]')).toHaveCount(0);
});
```

**Điều kiện và giới hạn của test:**

- Tên selector và hợp đồng endpoint chỉ là ví dụ; phải thay bằng app staging thật. Kiểm tra `textContent` theo contract của text node, không dùng test này cho vùng rich HTML được phép.
- Dùng một marker vô hại với tag `em`; việc tạo được một element không tự chứng minh thực thi JavaScript, nhưng là bằng chứng một lớp escaping thất bại cho **HTML-text-only field**.
- Script chỉ gửi GET tới `/search` trên staging host đã kiểm tra; nếu GET ở app có side effect thì vẫn phải đánh giá tác động trước khi chạy.
- `response.headers()` không cung cấp bằng chứng mọi header/cookie đều an toàn; mục đích ở đây chỉ kiểm tra content type của trang.
- Phải tách phiên user/role khi trang có nội dung riêng, không dùng cookie thật hoặc ghi raw HAR chứa token vào artifact công khai.
- Nếu trang dựng nội dung từ API/JS sau khi tải, assertion trên DOM mới xác minh được phần đó. Nếu cần biết marker có trong response thô, thu response body trên môi trường test và xử lý/redact thích hợp.
- Test không có khả năng bao phủ mọi context trên trang; cần một test riêng cho attribute, URL, JSON, client-side code và error template liên quan.

### Kiểm tra attribute bằng marker không gây thực thi

Nếu trang có ô tìm kiếm `<input data-testid="search-input" ...>`, có thể dùng input vô hại chứa dấu quote. Expected là **toàn bộ chuỗi nằm trong `value`**, không tạo thêm một attribute khác:

```typescript
const probe = '" data-xss-probe="marker-attr-001';
const url = new URL('/search', process.env.DAST_STAGING_BASE_URL!);
url.searchParams.set('q', probe);

await page.goto(url.toString());
const input = page.locator('[data-testid="search-input"]');
await expect(input).toHaveValue(probe);
await expect(input).not.toHaveAttribute('data-xss-probe', 'marker-attr-001');
```

Đây là **đoạn test bổ sung**, giả định page đã được khai báo trong test Playwright và host staging đã được kiểm tra trước đó. Nó chỉ xác minh một thuộc tính vô hại, không chứng minh an toàn của URL/event attributes ở mọi chỗ render.

## 13. Dùng ZAP để phát hiện và đối chiếu response context

**OWASP ZAP** có thể giúp khám phá endpoint, lưu HTTP history, phân tích response và kiểm tra những đường input phản chiếu. Tùy version/add-on và policy, ZAP có passive scan, active scan và hỗ trợ browser-based exploration. Cần phân biệt rõ chức năng:

- **Spider/browser discovery:** tìm URL, form, tham số, route động và API mà người dùng thực có thể chạm tới.
- **Passive scan:** phân tích traffic đã quan sát, không mặc nhiên chủ động tạo nhiều request thử nghiệm.
- **Active scan:** gửi các request thay đổi input để tìm lỗ hổng; có thể gây side effect hoặc tăng tải, chỉ chạy trên môi trường được cấp phép với giới hạn cụ thể.
- **Manual verification:** dùng marker vô hại để so raw response, DOM và nơi render, giảm nhầm lẫn giữa reflection và exploitability.

### Quy trình ZAP trên staging

1. **Tạo context và scope:** chỉ bao gồm host/API origins được cấp quyền, exclude endpoints ghi/xóa hoặc đối tác ngoài phạm vi.
2. **Chuẩn bị phiên:** nếu cần login, tạo tài khoản staging ít quyền; xác nhận scanner thực sự đến được trang cần kiểm tra chứ không chỉ nhận trang login.
3. **Bắt request bình thường:** gọi `/search?q=Quarterly` qua browser/ZAP proxy; kiểm tra method, parameter, status và content type trong History.
4. **Chạy một marker trung tính:** thay `q` bằng `MARKER_REFLECT_001`, tìm các vị trí phản chiếu trong response và sau render.
5. **Dùng marker ngữ cảnh vô hại:** HTML-text marker `<em>...` cho text field; dấu quote có attribute marker cho input value; không cần payload thực thi script.
6. **Ghi mọi vị trí reflection:** heading, input, title, link, script, JSON và client-rendered DOM; một input có thể xuất hiện nhiều chỗ.
7. **Đối chiếu với mã nguồn:** kiểm tra template escaping, helper, DOM sink hoặc serializer. Nếu code không có trong SAST scope, ghi gap thay vì suy an toàn.
8. **Chỉ active scan theo phép:** đặt budget/request rate, xác minh input không gây side effect; chọn plugin/policy phù hợp và giám sát môi trường.
9. **Tái hiện và triage:** ghi rõ context, marker, raw response representation, DOM result, CSP và giới hạn của kết luận.
10. **Sanitize report:** ZAP history/HAR có thể chứa `Cookie`, `Authorization`, session và PII; không đính kèm raw request/response khi chưa kiểm soát.

### Cách đọc một alert “Reflected XSS”

Một scanner có thể đánh dấu phản chiếu chuỗi đáng ngờ. Đừng lập tức chấp nhận hoặc bác bỏ:

- **Nguồn input** có phải giá trị do client điều khiển và đã đi tới đúng endpoint không?
- **Phản hồi** có thực sự được browser render như HTML/JS, hay chỉ là JSON/text/download?
- **Ngữ cảnh** là text node, attribute, event handler, script hay URL?
- **Encoding** có đúng tại sink hay chỉ xuất hiện trong một nhánh?
- **CSP** có đang ngăn một phép kiểm tra cụ thể nhưng code vẫn không encode đúng không?
- **Runtime DOM** có nhận giá trị rồi chèn vào sink không?
- **Scanner** có vượt quá phạm vi cho phép, thiếu auth hoặc thử trên version cũ không?

Cần phân loại **bằng chứng đã quan sát** và **điều chưa kiểm chứng**. Ví dụ response có string `&lt;em&gt;` không tự xác nhận XSS; ngược lại không có alert ZAP chưa đủ chứng minh app không có DOM XSS.

## 14. Semgrep: tìm đường request đến output sink

SAST có thể rà soát các đoạn Java/Spring lấy dữ liệu request rồi xuất vào response. Ví dụ rule Semgrep taint **dùng để review**, không phải một bộ phát hiện mọi ngữ cảnh:

```yaml
rules:
  - id: java-request-to-raw-response-writer-review
    languages: [java]
    mode: taint
    severity: WARNING
    message: HTTP input đi đến response writer; xác minh context và output encoding.
    metadata:
      category: security
      cwe: "CWE-79"
    pattern-sources:
      - pattern: $REQ.getParameter(...)
    pattern-sinks:
      - pattern: $RESP.getWriter().write($DATA)
      - pattern: $RESP.getWriter().print($DATA)

  - id: thymeleaf-unescaped-output-review
    languages: [generic]
    severity: WARNING
    message: Thymeleaf th:utext có thể xuất markup; xác minh nguồn dữ liệu.
    pattern-regex: 'th:utext\s*='
```

Nếu lưu ở `rules/xss-response-context.yml`, lệnh quét minh họa:

```bash
semgrep scan --config rules/xss-response-context.yml .
```

**Giới hạn có chủ ý:**

- Rule Java nhìn một số cách gọi `getParameter` → `getWriter().write/print`; không bao phủ `@RequestParam`, `Model`/Thymeleaf, JSON serialization, JSP, template custom, async renderer hoặc DOM JavaScript.
- Sự xuất hiện của output writer **không tự chứng minh XSS**; response có thể là text/plain, JSON, hoặc giá trị đã được encode đúng.
- Rule generic tìm mọi `th:utext`, kể cả markup tĩnh đáng tin; vì thế là rule **inventory/review**, không phải confirmed vulnerability.
- Không đặt một hàm `htmlEscape` làm sanitizer toàn cục cho JavaScript, CSS, URL; sanitizer phải được đánh giá theo đúng **ngữ cảnh output**.
- Semgrep engine/version có thể khác về taint propagation và pattern matching; cần chạy fixture trên phiên bản dùng trong CI, không tuyên bố rule mẫu bao phủ mọi đường liên file.

### Fixture kiểm tra rule Java

```java
class SearchServletExample {
    void unsafe(
        jakarta.servlet.http.HttpServletRequest request,
        jakarta.servlet.http.HttpServletResponse response
    ) throws java.io.IOException {
        String q = request.getParameter("q");
        response.setContentType("text/html; charset=UTF-8");
        // ruleid: java-request-to-raw-response-writer-review
        response.getWriter().write("<p>" + q + "</p>");
    }

    void noReflection(
        jakarta.servlet.http.HttpServletRequest request,
        jakarta.servlet.http.HttpServletResponse response
    ) throws java.io.IOException {
        String q = request.getParameter("q");
        if (q.isBlank()) {
            // ok: java-request-to-raw-response-writer-review
            response.getWriter().write("<p>Empty query</p>");
        }
    }
}
```

Test trên chỉ xác nhận những pattern được viết trong fixture; muốn chứng minh rule phát hiện lỗi ở **template view** hoặc **client JS**, cần source/sink và fixture khác.

## 15. CodeQL: truy nguồn, theo luồng và phân biệt sink

**CodeQL** có thể hỗ trợ phân tích dataflow trong Java/Kotlin và JavaScript/TypeScript, tùy query suite, language version, extraction và mô hình thư viện. Khi đọc finding về XSS:

1. Xác định source: `HttpServletRequest.getParameter`, `@RequestParam`, query/header, hoặc JS `location.search`?
2. Xác định bước biến đổi: decode, normalize, sanitize, mapping sang model, serialization?
3. Xác định sink thật: `response.getWriter`, template raw output, `innerHTML`, event handler, URL navigation hoặc JavaScript code generation?
4. Kiểm tra **ngữ cảnh** sink: HTML-text khác attribute, script và JSON; sanitizer đang dùng có tương ứng không?
5. Xác định runtime reachability: endpoint/feature flag có bật, role nào được gọi, response content type là gì?
6. Với JS, xác nhận input đi qua wrapper/framework nào và DOM sink có được model đúng không.
7. Với Java, đảm bảo database/query bao phủ controller, service, template rendering helper và custom views của module.
8. Ghi code flow, rule ID và giới hạn; tránh kết luận do tên hàm `render` hoặc `sanitize` mà chưa đọc implementation.

### Mô hình dataflow theo ngữ cảnh (khái niệm)

```text
SOURCE:
  request.getParameter("q")
  @RequestParam String q
  location.search / location.hash
  response JSON field từ API nếu do user điều khiển

PROPAGATION:
  controller -> view model -> template
  API result -> state store -> DOM render

SINK:
  raw HTML response writer
  Thymeleaf unescaped template output
  element.innerHTML / insertAdjacentHTML
  inline JavaScript code/string interpolation
  URL/event-handler output theo ngữ cảnh

VALIDATION:
  nguồn dữ liệu và cách browser parse output
  auto-escape/encoding đúng context hoặc safe DOM API
```

Đây là **đặc tả khái niệm**, không phải mã QL chạy được. Nhiều framework có cơ chế escaping do engine thực hiện nên một query đánh dấu raw dataflow mà không hiểu template engine có thể báo **false positive**. Ngược lại, một bộ model không biết custom DOM wrapper có thể bỏ sót sink và tạo **false negative**.

### Kết hợp kết quả của nhiều công cụ

| Quan sát | Cách hiểu và hành động |
|---|---|
| Semgrep báo raw write, CodeQL im lặng | Có thể thiếu model, rule khác phạm vi, hoặc dataflow không thực; đọc code và test |
| CodeQL báo JavaScript `innerHTML`, ZAP không báo | Thêm browser journey đến state có sink; xác minh DOM runtime |
| ZAP quan sát element được tạo từ marker, SAST không báo | Kiểm tra template/generated JS, thư viện render, scope scan và code path |
| SAST báo `th:utext`, marker được sanitizer giữ trong allowlist rich text | Xem hợp đồng rich HTML và sanitizer; có thể là alert review chứ không phải XSS |
| Marker có trong response đã encode và DOM chỉ chứa text | Chưa có bằng chứng XSS ở sink đó; ghi phạm vi kiểm chứng |
| Cả SAST lẫn DAST không báo | Chỉ là không phát hiện trong phạm vi đã quét, không chứng nhận ứng dụng an toàn |

## 16. Những trường hợp làm scanner hiểu sai ngữ cảnh

### 16.1. Double encoding và lỗi hiển thị

Nếu controller đã chuyển `<` thành `&lt;` rồi template lại escape `&` thành `&amp;`, người dùng có thể thấy text lạ. Đây thường là **bug hiển thị**, không tự động là XSS. Nhưng một nhánh template khác có thể dùng raw output để “sửa” lỗi hiển thị và vô tình tạo XSS. Hãy sửa tại thiết kế encode output, không luân phiên escape/unescape mà không hiểu sink.

### 16.2. Thư viện sanitizer cho phép rich HTML

Một trình soạn thảo nội dung có thể cho phép `<b>`, `<em>` hoặc link HTTP(S). Việc DOM xuất hiện một tag `<em>` chưa chắc vi phạm chính sách; phải kiểm tra sanitizer có ngăn **các thành phần/attribute/scheme chủ động** ngoài allowlist hay không. Bộ test cần có chính sách rõ và fixture cho cả markup được phép lẫn markup bị cấm.

### 16.3. Content type và content sniffing

Một API có thể trả JSON với content type chính xác và header `X-Content-Type-Options: nosniff`. Điều đó giúp browser diễn giải nội dung theo loại mong đợi, nhưng **không thay thế** việc client tránh `innerHTML` hoặc serializer không đưa dữ liệu vào inline script sai cách. Cần xem content negotiation, response từ error handler và các đường proxy/CDN.

### 16.4. CSP có thể che triệu chứng

CSP giới hạn nguồn script và có thể cấm inline script. Một phép kiểm thử “không thấy JavaScript thực thi” dưới CSP chưa chứng minh code output an toàn. Nếu CSP bị nới lỏng ở environment khác hoặc một đường khác vẫn còn, rủi ro tồn tại. Ghi cả CSP policy lẫn việc output đã được encode/sanitize đúng hay chưa.

### 16.5. HTML parser sửa DOM

Browser có thể tự sửa markup không hợp lệ, chuẩn hóa attribute, entity và nested tags. Vì vậy, đánh giá chỉ bằng `response.includes(input)` hoặc regex HTML dễ sai. Dùng DOM parser/browser assertion cho kết quả cuối; giữ raw response để hiểu điểm biến đổi.

### 16.6. Authentication, cache và redirect

Trang có thể trả login HTML khi chưa xác thực; scanner thấy marker ở thông báo lỗi chứ không phải trang đích. Cache/CDN có thể phục vụ response cũ, hoặc một redirect đưa marker vào trang error. Cần xác định đúng **request, response chain, role, cache state, Content-Type và target DOM**.

### 16.7. Locale, template variants và frontend routing

Một app có template khác cho `vi` và `en`, lỗi hiển thị validation trong modal, một A/B flag hoặc trang SSR và SPA tương ứng. Một sink an toàn ở đường `/vi/search` không bảo đảm trang `/en/search` hay client-side error banner dùng cùng API. Lập inventory **vị trí phản chiếu** theo route và context thay vì chỉ theo URL.

## 17. Sửa nguyên nhân gốc và phòng thủ nhiều lớp

### Ưu tiên thứ tự giảm rủi ro

1. **Không tạo ra ngữ cảnh nguy hiểm nếu không cần:** tránh dựng HTML/JS từ input, dùng text nodes và view model.
2. **Output encoding theo context:** HTML text, attribute, JavaScript, URL/CSS phải dùng API/encoder phù hợp.
3. **Allowlist URL và identifier:** validate scheme/origin trước khi đưa vào thuộc tính link hoặc hành động điều hướng.
4. **Sanitize rich HTML có mục đích rõ:** chỉ khi nghiệp vụ thực sự cần HTML từ người dùng, dùng sanitizer đáng tin được cập nhật với policy cụ thể.
5. **Client-side safe DOM APIs:** `textContent`, `createTextNode`, DOM component APIs; tránh raw HTML/string-to-code sinks.
6. **CSP và Trusted Types:** thêm lớp phòng thủ và giám sát, không dùng để thay output encoding.
7. **Giới hạn đầu vào/quan sát:** validation độ dài/kiểu, log không chứa credential, theo dõi error và test coverage.
8. **Kiểm thử mọi nhánh output:** happy path, validation error, 404, locale, feature flags, mobile/SSR/SPA và API consumer.

### Header/browser controls

| Biện pháp | Lợi ích | Không phải |
|---|---|---|
| `Content-Security-Policy` | Giảm một số đường thực thi script, kiểm soát nguồn resource | Sanitizer hoặc thay thế escaping |
| `require-trusted-types-for 'script'` khi được hỗ trợ | Giúp hạn chế việc gán string tùy ý vào một số DOM sink | Giải pháp bao phủ mọi browser/API |
| `X-Content-Type-Options: nosniff` | Hạn chế MIME sniffing trong các ngữ cảnh áp dụng | Bảo vệ khi vẫn gán dữ liệu vào `innerHTML` |
| `HttpOnly` trên session cookie | Hạn chế JS đọc cookie | Biện pháp ngăn mọi tác động của XSS; script vẫn có thể thực hiện hành động trong phiên |
| `SameSite`/CSRF controls | Giảm một số rủi ro request giả mạo | Giải pháp chống XSS |
| HTTPS | Bảo vệ truyền dữ liệu giữa các điểm được kết nối phù hợp | Biện pháp chống input được render thành code |

Đừng khuyến nghị sử dụng header `X-XSS-Protection` như biện pháp phòng ngừa chính: cơ chế XSS filter cũ của browser không phải chiến lược hiện đại đáng tin. Dùng output encoding, safe DOM APIs và CSP được thiết kế tốt.

## 18. Phân loại finding và thu thập bằng chứng

Một phát hiện cần ghi đầy đủ:

| Trường | Ví dụ |
|---|---|
| Finding ID | `XSS-REFLECT-01`, CWE-79 |
| Artifact | Commit SHA, image digest và môi trường staging |
| Route + method | `GET /search` |
| Input | Query `q` do client điều khiển |
| Source → sink | `@RequestParam q` → `Model.query` → template `th:utext` |
| Response context | HTML text ở vùng `#search-query` |
| Marker | `<em data-xss-probe="1">MARKER_REFLECT_001</em>` |
| Response evidence | Content-Type, vị trí output, cách encode ở response |
| Browser evidence | Text node hay DOM element thực đã được tạo |
| CSP/environment | Policy, role/session, locale, feature flags |
| Expected | Text field phải hiển thị nguyên văn, không parse HTML |
| Actual | Test đang thấy gì, có đủ bằng chứng không |
| Status | Confirmed / Needs verification / False positive / Fixed |
| Action | Sửa template/DOM sink, thêm regression tests |

### Trạng thái triage

**Confirmed security defect:** Input của người gọi được đưa vào một ngữ cảnh có thể biến thành markup/code không được phép, có bằng chứng và impact phù hợp với chính sách. Nếu chỉ thấy phần tử `em` được tạo, ghi chính xác là **HTML injection confirmed**; để gọi là XSS cần xác minh khả năng đi tới ngữ cảnh có hành vi chủ động hoặc có bằng chứng phù hợp khác.

**Needs verification:** Có cảnh báo SAST/DAST hoặc reflection nhưng thiếu thông tin về context, sanitize policy, DOM behavior, route accessibility hoặc CSP. Không đóng thành false positive chỉ để pipeline xanh.

**False positive:** Rule suy sai nguồn/sink hoặc bỏ qua context-aware escaping của framework, và có bằng chứng code + test cho đường đi cụ thể. Một `th:utext` in constant trusted HTML là ví dụ ứng viên có thể không phải XSS.

**Conditionally unreachable / mitigated:** Endpoint hiện tắt hoặc CSP đang chặn một kiểu hành vi có thể giảm phơi nhiễm, nhưng code raw output vẫn còn. Ghi rõ môi trường/artifact/điều kiện và không đánh đồng với “đã sửa tận gốc”.

**Fixed:** Thay raw output bằng output encoding/DOM API phù hợp, test hồi quy đạt, bản sửa có trong artifact đã triển khai. Nếu chỉ sửa một vị trí reflection nhưng còn sink khác trên cùng trang, chưa nên đóng toàn bộ finding.

**Accepted risk:** Nếu có trường hợp được chấp nhận theo chính sách tổ chức, cần owner, phạm vi, lý do, biện pháp bù và ngày hết hạn; không đổi nhãn thành false positive.

## 19. Đưa kiểm tra reflected XSS vào CI/CD

Các phép kiểm tra nên chạy ở nhiều tầng, từ code đến browser thực:

```mermaid
flowchart LR
    A["Pull request thay controller/view/JS"] --> B["Semgrep + CodeQL SAST"]
    B --> C["Rule fixtures + unit/template tests"]
    C --> D["Build + integration tests"]
    D --> E["Deploy staging với dữ liệu giả"]
    E --> F["Playwright response/DOM probes"]
    F --> G["ZAP discovery / DAST có scope"]
    G --> H{"Coverage & security gate đạt?"}
    H -->|Không| I["Sửa encoding, sink hoặc test"]
    I --> B
    H -->|Có| J["Review/promote release"]
```

### Tầng PR: kiểm tra mã trước

- SAST rà soát raw output và DOM sinks, template unescaped output, URL/JS context injection và custom wrappers.
- Unit tests cho view model, template escaping, JSON serialization và HTML sanitizer nếu dùng.
- Fixture cho Semgrep/CodeQL rule tự viết: có ca dương tính/âm tính để tránh suppression quá rộng.
- Review code mới đưa input vào `innerHTML`, `th:utext`, `document.write` hoặc link scheme động.

### Tầng integration: kiểm tra ngữ nghĩa

- Dùng renderer/template engine thật để xác minh text được encode đúng.
- Với JSON API, xác nhận content type và serializer; test client không đưa data vào raw HTML sink.
- Kiểm tra attribute quoted, URL allowlist, behavior khi input chứa quote, Unicode hoặc markup vô hại.
- Dùng dữ liệu giả và tài khoản test, không in nguyên cookie/token trong report.

### Tầng staging/DAST: kiểm tra browser

- Deploy đúng artifact/commit, bật các route và locale cần đánh giá.
- Chạy Playwright với marker vô hại, assertion **response context + DOM behavior**.
- Dùng ZAP làm proxy để quan sát request/response, bổ sung discovery cho những vị trí phản chiếu chưa có trong journey.
- Chỉ active scan khi được phép, trên scope và ngân sách được xác định; không tăng cường độ tùy tiện để “có finding”.
- Tái hiện finding với test có thể lặp lại; ưu tiên sửa tại sink và xác minh các đường output khác.

### Quality gate gợi ý

| Kết quả | Hành động |
|---|---|
| HTML text-only field tạo thêm element từ marker | Fail test của contract đó; triage và sửa escaping |
| Input tạo được attribute ngoài dự kiến ở output HTML | Fail test ngữ cảnh attribute; sửa template/encoding |
| URL do user điều khiển chấp nhận scheme không được phép | Fail URL policy test |
| SAST tìm `innerHTML` nhưng dữ liệu là constant tĩnh | Review và ghi bằng chứng, có thể là false positive |
| ZAP chỉ thấy login vì phiên thất bại | `SCAN_INCOMPLETE`, không coi là 0 finding |
| Browser test không chạy do fixture/route thiếu | `TEST_INVALID` hoặc `BLOCKED`, không báo pass |
| SAST/DAST job lỗi hoặc thiếu coverage | `SCAN_FAILED`, không kết luận sạch |
| Đã sửa sink, regression tests đạt trên bản deploy | Đánh dấu `FIXED` sau khi đối chiếu artifact |
| Ngoại lệ có kiểm soát | Owner, scope, lý do, thời hạn, quy trình xem lại |

**Các chỉ số nên theo dõi:** số context reflection quan trọng đã kiểm, tỉ lệ route/template được bao phủ, số test phát hiện raw DOM creation, số finding đã xác minh, số false positive đã điều chỉnh, scan health, và những sink chưa thể truy vết.

Không dùng chỉ số “số URL đã crawl” thay thế cho việc kiểm tra **từng vị trí phản chiếu và ngữ cảnh**. Một trang có thể có một URL nhưng nhiều điểm output khác nhau.

## 20. Bài thực hành: kiểm chứng trang tìm kiếm nhiều vị trí phản chiếu

**Bối cảnh:** Một ứng dụng staging có controller `GET /search?q=...` và SPA hiển thị danh sách. Query `q` có thể xuất hiện ở heading, input value, link bộ lọc và một toast sau khi API trả lỗi. Có hai locale `vi` và `en`, các template có thể khác nhau. Chỉ dùng marker vô hại và tài khoản test.

### Nhiệm vụ 1 — Lập inventory ngữ cảnh

Tạo bảng các điểm xuất:

| Điểm | Vị trí | Ngữ cảnh | Expected |
|---|---|---|---|
| H1 | Heading `#search-query` | HTML text | Hiển thị nguyên văn, không tạo markup |
| A1 | `input[value]` | Quoted HTML attribute | Value đúng nguyên chuỗi, không có attribute mới |
| U1 | `a[href]` bộ lọc | URL + HTML attribute | Scheme/host/route được allowlist, không đổi đích |
| J1 | API `/api/search-summary` | JSON | JSON hợp lệ, client dùng như text |
| D1 | Toast error trên SPA | DOM output | Không dùng raw HTML sink cho error từ API |
| E1 | Validation error template | HTML text/attribute | Escaping nhất quán với happy path |
| L1 | Locale `/en/search` | Có thể dùng template khác | Không bỏ sót output sink của locale này |

### Nhiệm vụ 2 — Xác định source và sink

Đọc controller, template và JS: `q` được đưa vào model/response ở đâu? Có dùng `th:text` hay `th:utext`, `innerHTML`, `textContent`, URL builder hay JSON serializer? Ghi output context cho từng sink.

### Nhiệm vụ 3 — Tạo phép thử không gây thực thi

Dùng `MARKER_REFLECT_001` cho baseline, sau đó dùng `<em data-xss-probe="1">MARKER_REFLECT_001</em>` cho HTML text. Với input value, dùng marker quote/attribute ở mục 6. Không dùng script payload hoặc URL truy cập hệ thống ngoài.

### Nhiệm vụ 4 — So raw response và DOM

Ghi response headers và biểu diễn HTML entities; kiểm tra DOM textContent và có/không có element/attribute do marker tạo ra. Với JSON, kiểm tra data được client gắn vào text node. Nếu marker không xuất hiện, xem route, auth, lazy loading hoặc feature flag trước khi kết luận.

### Nhiệm vụ 5 — Chạy SAST/DAST và phân loại

Dùng Semgrep rule review và CodeQL nếu có query tương ứng, đối chiếu ZAP history và Playwright. Phân loại từng điểm là **safe reflection theo context**, **HTML injection**, **confirmed XSS**, **needs verification** hoặc **scan incomplete** tùy bằng chứng; không gộp các điểm output thành một kết luận.

### Nhiệm vụ 6 — Sửa và đưa vào pipeline

Với HTML text, dùng `th:text` hoặc text DOM API. Với attribute, encode/quote đúng; với URL, validate scheme/origin. Với API JSON, dùng serializer chuẩn và không đưa dữ liệu vào `innerHTML`. Viết test hồi quy cho cả vi/en và error path; đưa vào CI trước khi promote.

### Phiếu kết quả mẫu

```yaml
finding_id: XSS-REFLECT-SEARCH-01
artifact: "commit/image digest sẽ điền khi chạy"
route: GET /search
input: q
source: HTTP query parameter
sink: Thymeleaf search heading
context: HTML text
expected: "User input appears as text only"
test_marker: "MARKER_REFLECT_001"
response_observation: "NEEDS_VERIFICATION"
dom_observation: "NEEDS_VERIFICATION"
classification: NEEDS_VERIFICATION
owner: web-platform-team
next_action: "Run controlled DOM test on staging"
```

### Câu hỏi tự kiểm tra

1. **Một input xuất hiện trong HTTP response có tự động là XSS?** Không. Cần xem context, encoding và cách browser diễn giải.
2. **Chuỗi `<em>` tạo thành element trong DOM đã là bằng chứng JavaScript execution?** Chưa. Nó chứng minh HTML injection trong text-only field; phải đánh giá khả năng đi đến hành vi chủ động nếu kết luận XSS.
3. **Thymeleaf `th:text` và `th:utext` khác nhau gì?** `th:text` escape nội dung thành text HTML, còn `th:utext` xuất unescaped text và cần kiểm soát nguồn/sanitization.
4. **HTML escaping có bảo vệ đầy đủ một URL attribute?** Không. Cần validate scheme/đích và encode attribute.
5. **JSON có chuỗi chứa dấu `<` là lỗi XSS?** Không mặc định. Cần xem Content-Type, serializer và client-side sink.
6. **Tại sao response thô không chứa marker nhưng DOM có thể chứa?** SPA có thể đọc `location.search` hoặc API response rồi tự gắn vào DOM.
7. **Dùng CSP rồi có thể bỏ output encoding?** Không. CSP chỉ là lớp giảm thiểu và có giới hạn/khác biệt theo browser.
8. **Semgrep tìm `th:utext` có phải finding confirmed?** Không. Cần truy ngược source và xác minh sanitizer/contract.
9. **ZAP không báo lỗi thì có đóng finding CodeQL?** Không nếu thiếu coverage hoặc browser journey chưa tới sink.
10. **Một route có bốn vị trí reflection, chỉ sửa heading đã đủ?** Chưa. Phải kiểm tra từng sink/context.
11. **Test Playwright tạo thêm một tag vô hại ở text-only field nên được đánh giá thế nào?** Fail của escaping contract; triage để xác định và khắc phục HTML injection/XSS risk.
12. **Vì sao cần test error page và locale khác?** Chúng có thể dùng template/component hoặc encoding khác với happy path.

## 21. Checklist trước khi chốt kiểm chứng XSS phản chiếu

- [ ] Đã xác định nguồn input có thể bị điều khiển: query, path, body, header hoặc client-side location.
- [ ] Đã ghi route, method, auth, artifact, locale, feature flag và content type của phản hồi.
- [ ] Đã kiểm tra **mọi vị trí phản chiếu** trên trang, không chỉ nơi scanner đánh dấu đầu tiên.
- [ ] Mỗi sink có ngữ cảnh rõ: HTML text, attribute, JavaScript, JSON, URL, CSS hoặc DOM.
- [ ] Đã dùng marker vô hại để so **raw response** và **DOM sau render**.
- [ ] Không kết luận XSS chỉ vì chuỗi có mặt trong response; cũng không kết luận an toàn chỉ vì không có alert.
- [ ] HTML-text field dùng auto-escaping hoặc text API, không raw HTML interpolation.
- [ ] HTML attribute có quote/encoding đúng; event-handler không dùng input không tin cậy.
- [ ] URL attribute có validation theo scheme/origin trước khi encode; không dùng HTML escaping làm URL policy.
- [ ] Dữ liệu JSON được serialize chuẩn, gắn vào DOM bằng API không parse HTML.
- [ ] Nếu cần rich HTML, có sanitizer đáng tin với allowlist rõ và test những trường hợp bị cấm.
- [ ] CSP, Trusted Types và các browser controls được xem là phòng thủ bổ sung, không thay thế sửa sink.
- [ ] Semgrep/CodeQL rules có fixture TP/TN và được triage theo model/engine coverage.
- [ ] ZAP/Playwright chỉ chạy trong scope có phép, dùng tài khoản/dữ liệu giả, không lưu token trong report.
- [ ] Test có cả happy path, validation error, 404, locale và client-side DOM sink khi liên quan.
- [ ] Báo cáo tách Confirmed, Needs verification, HTML injection, False positive, Fixed và Scan incomplete.
- [ ] CI/CD có quality gate cho scanner health, các sink quan trọng, regression tests và ngoại lệ có hạn.

**Kết luận:** XSS phản chiếu không được đánh giá bằng câu hỏi đơn giản “input có xuất hiện trong response không?”, mà bằng **ngữ cảnh phản hồi và cách browser parse dữ liệu tại sink**. HTML text, attribute, JavaScript, JSON, URL và DOM đều có quy tắc khác nhau; vì vậy cần so sánh marker vô hại ở response thô và DOM, truy lại dataflow và sửa bằng **output encoding đúng context hoặc safe DOM API**. Semgrep/CodeQL cung cấp góc nhìn source-to-sink, ZAP/Playwright kiểm chứng hành vi của ứng dụng đang chạy, còn CI/CD và test hồi quy giúp giữ các ranh giới này an toàn khi giao diện hoặc template thay đổi.
