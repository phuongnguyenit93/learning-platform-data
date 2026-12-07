# Mã hóa đầu ra theo ngữ cảnh HTML, thuộc tính, URL và JavaScript

## Mục tiêu bài học

Một ứng dụng web có thể nhận tên hiển thị, nội dung bình luận, đường dẫn liên kết hoặc dữ liệu trả về từ API rồi đưa chúng vào giao diện. Nếu chuỗi do người dùng kiểm soát bị trình duyệt diễn giải như **cấu trúc HTML**, **thuộc tính**, **URL có ngữ nghĩa thực thi** hoặc **mã JavaScript**, ứng dụng có thể gặp **cross-site scripting (XSS)**. Không có một phép thay thế ký tự duy nhất an toàn cho mọi vị trí hiển thị: cơ chế bảo vệ phải phụ thuộc vào **ngữ cảnh mà trình duyệt sẽ phân tích dữ liệu**.

Bài này thuộc chương **Bảo mật trình duyệt** của module **DEVSECOPS_SAST_DAST**. Trọng tâm là chọn cách mã hóa đầu ra (contextual output encoding), xác thực URL, sử dụng API DOM an toàn, phân biệt mã hóa với làm sạch HTML và kết hợp **SAST bằng Semgrep/CodeQL** với **DAST bằng OWASP ZAP** để phát hiện, kiểm chứng và xử lý cảnh báo. Khi kiểm thử động, chỉ thao tác trên hệ thống và dữ liệu thử đã được cấp phép.

Sau bài học, bạn có thể:

- Phân biệt **HTML text**, **HTML attribute**, **URL** và **JavaScript** khi đưa dữ liệu không tin cậy lên trang.
- Giải thích vì sao **HTML escaping không đủ** trong URL, event handler hoặc JavaScript.
- Chọn các API an toàn như **textContent**, createTextNode, URLSearchParams và các cơ chế auto-escaping của template engine.
- Nhận biết các sink đáng xem xét: innerHTML, outerHTML, insertAdjacentHTML, srcdoc, eval và inline event handler.
- Xác thực **scheme, origin, host và vai trò của URL** trước khi gán cho href/src hoặc thực hiện điều hướng.
- Phân biệt **output encoding**, **input validation**, **HTML sanitization**, **CSP** và **Trusted Types**.
- Đọc finding XSS từ SAST/DAST, phân loại false positive, xác minh bản sửa và đưa test vào CI/CD.

## 1. Vì sao “escape chuỗi” phải phụ thuộc ngữ cảnh?

Trình duyệt không diễn giải mọi vị trí trong trang theo cùng một ngữ pháp. HTML parser xử lý văn bản và thẻ; cú pháp thuộc tính có quy tắc phân tách riêng; URL parser phân tích scheme/host/path; còn JavaScript engine diễn giải biểu thức và câu lệnh.

Ví dụ, chuỗi đầu vào do người dùng kiểm soát:

~~~text
<strong>A & B</strong>
~~~

Cùng giá trị này có thể được đặt vào:

- Nội dung văn bản giữa hai thẻ, nơi các ký tự **<**, **>**, **&** cần được xem như văn bản.
- Giá trị một thuộc tính HTML, nơi ngoài các ký tự trên còn có **dấu nháy** và **ranh giới thuộc tính**.
- Một thành phần của URL, nơi **dấu &**, **?**, **#** có ý nghĩa tách query/fragment.
- Một chuỗi trong JavaScript, nơi **dấu nháy**, dấu gạch chéo ngược và ngữ cảnh của thẻ script có quy tắc khác.

Mã hóa cho HTML text rồi chèn kết quả vào một chuỗi JavaScript không bảo đảm an toàn, vì JavaScript và HTML có **hai bộ phân tích khác nhau**. Ngược lại, encodeURIComponent dùng cho **thành phần URL**, không thay thế HTML attribute encoding khi kết quả được chèn vào source HTML.

### Bản đồ ngữ cảnh

| Vị trí dữ liệu sẽ đến | Cơ chế bảo vệ ưu tiên | Điều dễ làm sai |
| --- | --- | --- |
| Nội dung text giữa thẻ HTML | Template auto-escape cho HTML text hoặc textContent | Dùng innerHTML với chuỗi chưa tin cậy |
| Giá trị thuộc tính HTML thường | Attribute auto-escape, **đặt trong dấu nháy**, tên thuộc tính cố định | Ghép vào thuộc tính không quote hoặc tự tạo tên thuộc tính |
| Giá trị href/src/form action | **Xác thực URL scheme/đích** + API URL + attribute encoding nếu sinh HTML source | Chỉ escape dấu nháy nhưng vẫn chấp nhận scheme nguy hiểm |
| Tham số query trong URL | URLSearchParams hoặc encodeURIComponent **cho từng thành phần** | Nối nguyên input vào URL hoặc encode toàn bộ URL sai chỗ |
| Dữ liệu đưa vào JavaScript | Tránh inline interpolation; truyền qua JSON response/data channel, dùng DOM API an toàn | Chèn chuỗi vào script hoặc event handler rồi chỉ HTML-escape |
| Nội dung HTML người dùng được phép định dạng | Bộ **sanitizer HTML** được duy trì, cấu hình theo use case | Tự viết regex lọc thẻ hoặc coi HTML escaping là giữ được định dạng |
| CSS/inline style | API/style property và allowlist giá trị phù hợp; tránh ghép CSS | Tưởng HTML escaping xử lý được mọi CSS context |

**Quy tắc thực hành:** nếu có thể, **đừng xây dựng source HTML/JavaScript từ string**. Hãy đặt dữ liệu vào **API có ngữ nghĩa text, URL hoặc property rõ ràng**, để trình duyệt không parse chúng thành code.

## 2. Mối liên hệ với các loại XSS

| Loại XSS | Dữ liệu đi từ đâu đến đâu | Vai trò của contextual encoding |
| --- | --- | --- |
| **Reflected XSS** | Tham số request được phản hồi ngay trong trang | Encode theo vị trí hiển thị khi render phản hồi |
| **Stored XSS** | Dữ liệu đã lưu trong database xuất hiện ở lần xem sau | Encode tại **mọi điểm xuất**, không coi dữ liệu lưu sẵn là đáng tin |
| **DOM-based XSS** | JavaScript lấy dữ liệu từ URL, message, storage, API rồi ghi vào DOM | Dùng safe DOM sinks và kiểm soát dữ liệu trước các sink nguy hiểm |

**Source** có thể là query parameter, fragment, JSON API, nickname từ database, localStorage hoặc thông điệp postMessage. **Sink** là nơi dữ liệu được diễn giải như code/markup, ví dụ innerHTML hoặc script context.

~~~mermaid
flowchart LR
    A["Nguồn không tin cậy: request/API/database/URL"] --> B["Controller / template / JS frontend"]
    B --> C{"Dữ liệu đi vào ngữ cảnh nào?"}
    C --> D["HTML text hoặc attribute"]
    C --> E["URL / navigation"]
    C --> F["JavaScript / DOM"]
    D --> G["Escape hoặc safe text sink"]
    E --> H["Validate scheme/origin và URL API"]
    F --> I["Tránh code interpolation; safe DOM API"]
    G --> J["Kiểm thử phản hồi và trình duyệt"]
    H --> J
    I --> J
~~~

Không phải mọi nội dung chứa ký tự **<** đều là XSS. Nếu người dùng nhập chuỗi trông giống HTML và trang hiển thị nó như văn bản, đó thường là hành vi đúng. Ngược lại, một chuỗi không chứa thẻ HTML vẫn có thể nguy hiểm nếu nó được dùng như URL điều hướng hoặc tên thuộc tính sự kiện.

## 3. HTML text context: hiển thị dữ liệu như văn bản

HTML text context là vùng nội dung thông thường của phần tử, ví dụ nội dung của thẻ p hoặc span (không phải nội dung đặc biệt như script/style).

### 3.1. Các ký tự thường cần escape

Khi tự xây dựng HTML source cho text context, những ký tự đáng chú ý là:

| Ký tự dữ liệu | Dạng thực thể HTML thường dùng | Lý do |
| --- | --- | --- |
| & | &amp;amp; | Tránh được nhận thành bắt đầu entity |
| < | &amp;lt; | Tránh được nhận là mở thẻ |
| > | &amp;gt; | Giảm nhập nhằng với cú pháp markup |
| " | &amp;quot; | Quan trọng cho attribute context |
| ' | &amp;#x27; | Quan trọng cho thuộc tính có dấu nháy đơn |

Trong cột trên, các dạng entity được **ghi có lớp escape bổ sung để đọc rõ tên entity** trong tài liệu Markdown: ví dụ tên entity cho dấu nhỏ hơn là **&lt;** khi viết ở dạng text thuần. Trong ứng dụng, hãy dùng encoder của framework đã được kiểm chứng, không tự thay ký tự thủ công rồi quên trường hợp biên.

**Khuyến nghị:** để framework hoặc template engine auto-escape văn bản, hoặc dùng textContent. Không cần “HTML-encode trước khi lưu database” như một cách khắc phục chung; lưu dữ liệu gốc rồi encode ở đúng ngữ cảnh xuất giúp tránh **double encoding** và cho phép sử dụng dữ liệu ở nhiều ngữ cảnh khác.

### 3.2. Ví dụ nguy hiểm: innerHTML

~~~html
<div id="display-name"></div>
~~~

~~~javascript
const nameFromApi = "<strong>A & B</strong>"; // Dữ liệu mẫu không tin cậy.
const target = document.querySelector("#display-name");

// KHÔNG AN TOÀN nếu giá trị là dữ liệu tùy ý từ API/người dùng:
target.innerHTML = nameFromApi;
~~~

Ở đây DOM parser tạo thẻ strong thật, thay vì hiển thị chuỗi văn bản. Nếu dữ liệu được kiểm soát từ bên ngoài, thao tác gán innerHTML đưa markup vào một HTML parsing sink.

### 3.3. Cách đúng: textContent

~~~javascript
const nameFromApi = "<strong>A & B</strong>";
const target = document.querySelector("#display-name");

// Nội dung được hiển thị nguyên văn như text.
target.textContent = nameFromApi;
~~~

**textContent** không yêu cầu lập trình viên tự HTML-escape chuỗi trước. Trình duyệt đặt giá trị vào text node, không parse như HTML. Khi dùng textContent, đừng encode thành chuỗi entity trước theo thói quen, vì người dùng có thể thấy **&lt;** như chữ nếu dữ liệu đã bị encode một lần rồi.

Các safe DOM API khác gồm **document.createTextNode**, phần tử được tạo bằng **document.createElement** kết hợp textContent, và những cơ chế binding text của framework.

## 4. HTML attribute context: cần quote và cố định tên thuộc tính

Giá trị thuộc tính HTML có ngữ cảnh riêng:

~~~html
<input type="text" value="DỮ LIỆU NGƯỜI DÙNG">
~~~

Khi sinh HTML source, cần đặt attribute trong **dấu nháy** và escape giá trị theo ngữ cảnh thuộc tính. Thiếu quote làm dấu cách, dấu bằng hoặc ký tự khác có thể ảnh hưởng tới cấu trúc HTML. Auto-escaping của template engine thường hỗ trợ thuộc tính theo cách sử dụng được khuyến nghị, nhưng phải đọc tài liệu ngữ cảnh và bảo đảm không tắt escape.

### 4.1. Không ghép trực tiếp vào source HTML

~~~javascript
const displayValue = getDisplayNameFromApi();

// RỦI RO: tạo thuộc tính bằng string mà không encode đúng context.
container.innerHTML = '<input value="' + displayValue + '">';
~~~

Thay thế bằng API DOM:

~~~javascript
const input = document.createElement("input");
input.type = "text";
input.value = getDisplayNameFromApi();
container.replaceChildren(input);
~~~

Ở đây input.value là **property của phần tử**, không phải thao tác tạo source HTML từ chuỗi. Giá trị có dấu nháy, dấu nhỏ hơn hoặc khoảng trắng vẫn là dữ liệu của ô nhập.

### 4.2. Không phải attribute nào cũng an toàn

| Thuộc tính / vị trí | Cần thận trọng vì |
| --- | --- |
| title, alt, value | Thường là dữ liệu văn bản, dùng binding/property đúng cách |
| href, src, action, formaction | Là **URL**, phải xem scheme, đích, quyền điều hướng/tải tài nguyên |
| onclick, onload, các thuộc tính bắt đầu bằng on | Là **event handler JavaScript context**; không đưa dữ liệu không tin cậy vào |
| style | Là **CSS context**, không chỉ HTML attribute context |
| srcdoc | Chứa **HTML document** cần kiểm soát/sanitization riêng |
| tên thuộc tính được ghép từ input | Client có thể chọn thuộc tính nguy hiểm, ví dụ event handler |

Đừng đưa cả tên attribute từ client vào setAttribute một cách tự do. Ví dụ **setAttribute("onclick", input)** vẫn tạo điểm thực thi code theo ngữ nghĩa event handler; nó **không** trở thành an toàn chỉ vì dùng DOM API.

Với dữ liệu muốn ghi vào một thuộc tính văn bản, nên dùng API/property chuyên dụng như input.value, image.alt hoặc element.title; đối với tập attribute cho phép, dùng allowlist tên và xử lý riêng các attribute có ngữ nghĩa URL/style.

## 5. URL context: encoding không thay thế kiểm tra scheme

Một URL có cấu trúc riêng: **scheme://host/path?query#fragment**. HTML attribute escaping giúp giữ dấu nháy trong source HTML, nhưng **không chặn URL có scheme nguy hiểm**. Một chuỗi có dạng URL vẫn có thể mang ngữ nghĩa thực thi hoặc điều hướng ngoài dự kiến sau khi trình duyệt giải mã entity và phân tích URL.

### 5.1. Ví dụ thường gặp

~~~html
<!-- Rủi ro nếu userLink chưa được validate, dù attribute đã escape. -->
<a href="DỮ LIỆU URL TỪ CLIENT">Mở liên kết</a>
~~~

Thay vì hỏi “đã HTML-escape href chưa?”, phải hỏi:

1. Link được phép trỏ tới **chính ứng dụng**, một nhóm domain tin cậy hay bất kỳ trang HTTPS nào?
2. Scheme nào được chấp nhận: **https:**, hoặc cả **http:** theo yêu cầu nghiệp vụ?
3. Có chấp nhận **URL tương đối**, fragment, query, port hoặc subdomain không?
4. Client có thể tạo **javascript:**, **data:** hoặc scheme không được phê duyệt không?
5. Nếu mở tab mới, cần dùng **rel="noopener noreferrer"** theo chính sách và mức hỗ trợ trình duyệt không?
6. Nếu server phải fetch URL hoặc redirect, còn cần kiểm soát **SSRF/open redirect** hay không?

### 5.2. Tạo URL từ phần được phép

~~~javascript
const url = new URL("/search", window.location.origin);
const searchTerm = "A & B?";

url.searchParams.set("q", searchTerm);

const anchor = document.createElement("a");
anchor.href = url.href;
anchor.textContent = "Xem kết quả";
document.querySelector("#links").append(anchor);
~~~

**URLSearchParams** xử lý encoding cho **giá trị query parameter**. Nó tránh trường hợp nối chuỗi làm dấu **&** trong searchTerm bị hiểu thành tham số mới. Không cần encodeURIComponent thêm một lần trước khi gọi searchParams.set.

Nếu bắt buộc xây URL từ các thành phần string, **encodeURIComponent** có thể được dùng cho một thành phần query hoặc path segment theo ngữ cảnh thích hợp. Không áp dụng encodeURIComponent lên **toàn bộ URL**, vì sẽ encode cả dấu phân tách cấu trúc như dấu hai chấm và dấu gạch chéo.

### 5.3. Kiểm tra URL do client cung cấp

Ví dụ chính sách chỉ cho phép điều hướng **cùng origin** qua HTTP(S):

~~~javascript
function approvedSameOriginHref(rawValue) {
  if (typeof rawValue !== "string" || rawValue.length > 2048) {
    return null;
  }
  try {
    const candidate = new URL(rawValue, window.location.origin);
    const schemeAllowed =
      candidate.protocol === "https:" || candidate.protocol === "http:";
    if (!schemeAllowed || candidate.origin !== window.location.origin) {
      return null;
    }
    return candidate.href;
  } catch {
    return null;
  }
}

const approved = approvedSameOriginHref(linkFromApi);
if (approved !== null) {
  const anchor = document.createElement("a");
  anchor.href = approved;
  anchor.textContent = "Đọc thêm";
  document.querySelector("#links").append(anchor);
}
~~~

Trong ví dụ, hàm URL parser sẽ nhận dạng scheme và origin. Nó từ chối điều hướng tới origin khác kể cả khi input là URL tương đối dạng hai dấu gạch chéo. Nếu nghiệp vụ cho phép URL bên ngoài, cần chính sách allowlist host/scheme khác được thiết kế rõ, không đơn giản xóa điều kiện origin.

**Giới hạn:** đây là ví dụ validate URL ở **trình duyệt** cho link. Các hệ thống redirect/fetch từ **server** cần tự kiểm soát URL, DNS/IP đích, redirect chain và ranh giới mạng theo mô hình SSRF/open redirect. Xác thực ở client không thay thế kiểm soát phía server.

### 5.4. Cẩn trọng với href, src và iframe

- Với **a.href**, scheme có thể quyết định một URL thực thi hay điều hướng.
- Với **img.src**, mục tiêu chính thường là giới hạn nguồn tải, bảo vệ dữ liệu referrer và chính sách nội dung; không suy rằng mọi giá trị src đều tương đương thực thi script.
- Với **iframe.src** và **form.action**, cần đánh giá nguồn đích, sandbox, quyền điều hướng và thao tác phát sinh.
- Với **iframe.srcdoc**, nội dung là HTML và có thể mang markup hoạt động; áp dụng ranh giới trusted HTML hoặc tránh dùng.

**Không dùng một danh sách “URL an toàn” chung cho mọi thành phần**: link điều hướng, tải ảnh và request phía server có mô hình đe dọa khác nhau.

## 6. JavaScript context: tránh chèn dữ liệu vào code

Khi dữ liệu được đưa trực tiếp vào **inline script**, còn có hai tầng phân tích:

1. HTML parser xác định vùng của thẻ script.
2. JavaScript engine diễn giải các biểu thức trong vùng script đó.

Escape dấu nháy của JavaScript **không tự giải quyết** vấn đề HTML parser, chẳng hạn chuỗi có chứa dấu đóng thẻ script. Ngược lại, HTML-escaping không bảo đảm đúng cú pháp và ngữ nghĩa của một JavaScript string literal.

### 6.1. Ví dụ dễ mắc lỗi

~~~html
<!-- KHÔNG AN TOÀN nếu template ghép data trực tiếp vào script. -->
<script>
  const displayName = "GIÁ TRỊ NGƯỜI DÙNG GHÉP THẲNG VÀO ĐÂY";
</script>
~~~

Nếu ứng dụng server-rendered thay phần placeholder bằng dữ liệu người dùng mà không dùng **encoder an toàn cho JavaScript trong HTML script context**, dữ liệu có thể phá vỡ ranh giới literal hoặc ảnh hưởng cách HTML parser đóng script.

**Khuyến nghị mặc định:** đừng cần chèn dữ liệu không tin cậy vào source JavaScript. Đặt mã trong file JavaScript riêng, lấy dữ liệu qua JSON API hoặc qua một data channel an toàn, rồi hiển thị bằng textContent/property thích hợp.

### 6.2. Cách truyền dữ liệu qua JSON API

Phía server trả dữ liệu đúng định dạng, ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff

{"displayName":"<strong>A & B</strong>"}
~~~

Ở frontend:

~~~javascript
async function showProfile() {
  const response = await fetch("/api/me/profile");
  if (!response.ok) {
    throw new Error("Profile unavailable");
  }
  const profile = await response.json();
  const name = typeof profile.displayName === "string"
    ? profile.displayName
    : "";

  document.querySelector("#profile-name").textContent = name;
}
~~~

**JSON serialization** giúp truyền dữ liệu có cấu trúc ở tầng HTTP; **textContent** quyết định dữ liệu đi vào DOM như văn bản. Nếu sau khi đọc JSON lại dùng innerHTML, nguy cơ DOM XSS vẫn có thể xuất hiện.

### 6.3. Nếu bắt buộc nhúng JSON vào HTML

Một số ứng dụng server-rendered nhúng trạng thái ban đầu vào một script tag. Chỉ dùng **JSON.stringify** rồi ghép nguyên chuỗi vào inline script có thể gặp ranh giới đóng script do HTML parser xử lý. Nếu thiết kế buộc phải nhúng, phải dùng **serializer an toàn cho ngữ cảnh HTML script**, gồm xử lý ký tự nhỏ hơn để dấu đóng script không xuất hiện nguyên dạng trong source HTML.

Ví dụ khái niệm cho JavaScript serialization trước khi render bằng một hệ thống tin cậy:

~~~javascript
// Minh họa một thành phần của bảo vệ khi nhúng JSON vào HTML.
const serialized = JSON.stringify(initialState).replace(/</g, "\\u003c");
~~~

Đoạn này chuyển ký tự **<** trong JSON thành dạng escape Unicode của JavaScript, giúp tránh xuất hiện nguyên chuỗi đóng script trong HTML source. Tuy nhiên, cần tuân thủ đầy đủ encoder/serializer và template engine thực tế, cũng như đánh giá các ký tự đặc biệt khác, content type và CSP. **Không coi đoạn thay thế một ký tự là thư viện bảo mật tổng quát**. Nếu không thật sự cần inline script, sử dụng JSON API với JavaScript tách file thường đơn giản hơn.

### 6.4. Tránh các sink thực thi string

Không nên đưa dữ liệu ngoài vào:

- **eval(...)**, **new Function(...)**;
- **setTimeout(string, ...)** hoặc **setInterval(string, ...)**;
- HTML event handler như onclick="...";
- Ghép JavaScript vào thuộc tính URL hoặc DOM sink cho phép diễn giải script;
- Tạo source code JavaScript từ dữ liệu rồi chèn vào thẻ script.

Nếu nghiệp vụ cần chọn một hành động, hãy dùng **bảng ánh xạ action → callback đã viết sẵn**, không cho client gửi chuỗi code.

## 7. DOM context: nguồn dữ liệu và sink quan trọng

DOM-based XSS có thể xuất hiện hoàn toàn ở frontend, không cần server phản chiếu một payload vào HTML source.

| Nguồn thường gặp | Rủi ro nếu tin cậy mặc định |
| --- | --- |
| location.search, location.hash | URL do người truy cập kiểm soát hoặc bị dẫn từ liên kết ngoài |
| document.referrer | Giá trị phụ thuộc nguồn điều hướng và chính sách referrer |
| postMessage event.data | Có thể tới từ frame/window khác; cần kiểm tra origin và cấu trúc |
| localStorage/sessionStorage | Có thể chứa dữ liệu do người dùng hoặc mã khác đã lưu |
| JSON API, WebSocket | Dữ liệu trả từ server vẫn có thể chứa nội dung do người dùng khác tạo |
| Dữ liệu database render ra DOM | Nguồn lưu trữ không làm nội dung trở thành HTML tin cậy |

Các sink đáng phân loại:

| Sink / API | Có parse HTML/script không? | Khuyến nghị |
| --- | --- | --- |
| element.textContent | Đặt text; không parse thành HTML | Ưu tiên cho dữ liệu hiển thị |
| document.createTextNode | Tạo nút văn bản | Ưu tiên khi xây cấu trúc DOM |
| input.value, element.title | Gán dữ liệu property tương ứng | Dùng theo ngữ nghĩa property |
| element.innerHTML, outerHTML | Parse HTML string | Tránh với input không tin cậy; chỉ dùng trusted/sanitized HTML khi thật cần |
| insertAdjacentHTML | Parse HTML string | Tương tự innerHTML, cần ranh giới trusted HTML |
| iframe.srcdoc | Parse tài liệu HTML | Hạn chế, sanitize đúng và cấu hình sandbox phù hợp |
| eval, Function, timer dùng string | Diễn giải JavaScript string | Không đưa dữ liệu ngoài vào |
| anchor.href, location.href | Phân tích URL/điều hướng | Validate scheme/host/origin theo policy |
| setAttribute cho event handler | Có thể tạo code handler | Không dùng cho dữ liệu không tin cậy |

### Ví dụ DOM XSS tiềm ẩn

~~~javascript
const banner = document.querySelector("#banner");
const message = new URLSearchParams(location.search).get("message") || "";

// RỦI RO: dữ liệu URL đi vào HTML parsing sink.
banner.innerHTML = message;
~~~

Bản sửa:

~~~javascript
const banner = document.querySelector("#banner");
const message = new URLSearchParams(location.search).get("message") || "";

banner.textContent = message;
~~~

Với postMessage, phải xác minh **event.origin** và các điều kiện về sender thích hợp, đồng thời kiểm tra kiểu của event.data trước khi dùng. Ngay cả message từ một origin được phép cũng không được tự động xem là source HTML tin cậy.

## 8. Khi nào cần HTML sanitization thay vì encoding?

Có sản phẩm cho phép người dùng viết bài dưới dạng rich text (in đậm, liên kết, danh sách). Nếu HTML-escape toàn bộ, người dùng sẽ nhìn thấy mã thẻ và mất định dạng. Khi thật sự cần render **một tập con HTML được phép**, ứng dụng cần **HTML sanitization**.

| Kỹ thuật | Mục đích | Ví dụ |
| --- | --- | --- |
| **Output encoding** | Hiển thị dữ liệu như text/literal ở một ngữ cảnh | textContent cho nickname |
| **Input validation** | Kiểm tra kiểu, độ dài, cấu trúc và quy tắc nghiệp vụ | Chỉ cho phép enum và URL đúng domain |
| **HTML sanitization** | Loại/biến đổi cấu trúc HTML không cho phép, giữ markup an toàn | Bài viết rich text có thẻ strong/em |
| **CSP** | Hạn chế nguồn và cách chạy script/tài nguyên như lớp phòng vệ bổ sung | script-src với nonce/hash hoặc chính sách tương ứng |
| **Trusted Types** | Kiểm soát nơi mã có thể truyền string tới các DOM XSS sink được hỗ trợ | Chính sách TrustedHTML trong trình duyệt hỗ trợ |

### Ví dụ cần hiển thị HTML có giới hạn

~~~javascript
// Ví dụ nguyên tắc: DOMPurify phải được cài đặt và cấu hình đúng.
const untrustedRichText = getRichTextFromApi();
const sanitizedHtml = DOMPurify.sanitize(untrustedRichText);

richTextContainer.innerHTML = sanitizedHtml;
~~~

Ở đây innerHTML vẫn là HTML sink, nhưng đầu vào đã được xử lý bằng một sanitizer chuyên dụng. Trong ứng dụng thực, phải dùng **phiên bản thư viện được bảo trì**, cấu hình danh sách tag/attribute phù hợp và xem các tương tác với các thư viện khác có thể sửa DOM **sau** khi sanitize. Không dùng regex tự viết để xóa thẻ script rồi coi đã an toàn.

Nếu chính sách trình duyệt bật Trusted Types ở chế độ cưỡng chế, có thể cần tích hợp sanitizer với **TrustedHTML/policy** theo API và mức hỗ trợ của môi trường. Không đơn giản tắt Trusted Types để dùng lại innerHTML với string.

### Sai lầm thường gặp

- Đưa **HTML đã sanitize** vào JavaScript string hoặc CSS rồi nghĩ bảo vệ tự động chuyển ngữ cảnh.
- Dùng sanitizer cấu hình quá rộng, cho event handler hoặc URL scheme không phù hợp.
- Sanitize một lần ở server rồi một widget frontend ghép thêm HTML ngoài kiểm soát.
- HTML-encode nội dung rich text một lần rồi lại giải mã tùy ý tại client.
- Coi input validation (ví dụ giới hạn độ dài) là thay thế cho output encoding.

## 9. Framework auto-escaping: phải biết khi nào bị vô hiệu

Framework template hiện đại thường encode các vị trí text hoặc thuộc tính khi dùng cú pháp binding chuẩn. Tuy nhiên, mỗi hệ thống có những cơ chế **render HTML thô**; các cơ chế ấy phải được review riêng.

### 9.1. Spring MVC và Thymeleaf

Giả sử th:object đã được thiết lập cho đối tượng profile ở phần tử cha:

~~~html
<!-- Hiển thị như văn bản: lựa chọn an toàn cho bio không tin cậy. -->
<p th:text="*{bio}">Placeholder bio</p>

<!-- Cẩn trọng: th:utext có thể render HTML không escape. -->
<div th:utext="*{bio}">Placeholder rich text</div>
~~~

**th:text** được dùng cho output escaped; **th:utext** là unescaped text. Nếu cần rich text HTML, phải đưa dữ liệu qua cơ chế sanitizer được kiểm chứng trước khi render unescaped. Tương tự, thuộc tính URL như th:href vẫn cần **URL validation**, dù template engine có escape dấu nháy đúng cách.

### 9.2. React

~~~jsx
function ProfileName({ name }) {
  // Dữ liệu được render như text, không phải HTML.
  return <span>{name}</span>;
}
~~~

Trường hợp cố tình render HTML với **dangerouslySetInnerHTML** cần review nguồn và sanitization:

~~~jsx
function RichText({ sanitizedHtml }) {
  // Chỉ dùng khi đã có ranh giới trusted/sanitized HTML phù hợp.
  return <div dangerouslySetInnerHTML={{ __html: sanitizedHtml }} />;
}
~~~

Trong React, **đừng cho rằng mọi prop đều là text**: URL trong href/src và các API DOM bên ngoài cơ chế rendering vẫn cần xử lý riêng. Các cơ chế bypass hoặc thư viện thao tác DOM có thể vô hiệu giả định auto-escape.

### 9.3. Vue và các thư viện DOM

~~~html
<!-- Nội suy text thông thường được escape. -->
<span>{{ displayName }}</span>

<!-- v-html render HTML thô: cần được kiểm soát riêng. -->
<div v-html="richTextFromApi"></div>
~~~

Trong Vue, **v-html** cho phép render nội dung HTML; không đưa nội dung người dùng chưa sanitize vào đó. Với thư viện DOM hoặc jQuery, phân biệt **text()** với **html()** theo chức năng tương ứng.

### 9.4. Quy tắc chung

- Dùng **cú pháp binding chuẩn** và tìm hiểu ngữ cảnh mà framework thực sự auto-escape.
- Tránh “đánh dấu safe” hoặc bypass sanitizer chỉ để sửa lỗi giao diện.
- Kiểm soát URL và các props/attributes đặc biệt bằng chính sách riêng.
- Khi review mã hỗn hợp server-rendered + SPA, kiểm tra cả nơi server trả dữ liệu lẫn nơi frontend chèn vào DOM.

## 10. CSP và Trusted Types: lớp phòng vệ bổ sung

**Content Security Policy (CSP)** có thể hạn chế nguồn script, cách sử dụng inline script và một số loại tài nguyên. Một policy được thiết kế đúng và giám sát có thể giảm tác động của nhiều kiểu XSS. Tuy nhiên, CSP **không biến một DOM HTML sink nguy hiểm thành an toàn trong mọi tình huống**.

Những điểm cần nhớ:

- Ưu tiên script tách file hoặc cơ chế **nonce/hash** phù hợp thay vì cho phép mọi inline script.
- Tránh thêm **unsafe-inline** và **unsafe-eval** nếu không có lý do kỹ thuật đã đánh giá.
- Kiểm tra các directive theo môi trường và quan hệ với CDN, thư viện, iframe.
- Có thể triển khai **Report-Only** để quan sát trước khi áp chính sách cưỡng chế, nhưng Report-Only không chặn hành vi.
- Trình duyệt không hỗ trợ một directive không tự động áp dụng biện pháp tương đương.

**Trusted Types**, tại những môi trường được hỗ trợ, có thể yêu cầu các DOM sink nguy hiểm chấp nhận loại dữ liệu tin cậy thay vì string tùy ý. Đây là cách làm giảm việc truyền chuỗi không kiểm soát tới XSS sink, nhưng phải có policy an toàn và sửa code gốc, không tạo policy luôn “cho qua”.

**Thứ tự ưu tiên:** kiến trúc tránh sink nguy hiểm → encode/validate/sanitize đúng ngữ cảnh → CSP/Trusted Types phòng vệ bổ sung → kiểm thử liên tục.

## 11. Phân tích bằng SAST: tìm source, đường truyền và sink

**SAST** giúp nhận diện những chỗ mà dữ liệu ngoài có thể được chèn vào sink nguy hiểm trong code. Cần đọc theo chuỗi **source → propagation → sink → biện pháp bảo vệ**, không kết luận từ một từ khóa đơn lẻ.

### 11.1. Những dấu hiệu để tìm trong repository

| Loại mã | Source đáng xem | Sink/điểm review |
| --- | --- | --- |
| Frontend JavaScript/TypeScript | location.search/hash, API JSON, localStorage, postMessage | innerHTML, outerHTML, insertAdjacentHTML, eval |
| Server-side template | Request params, database fields, DTO | Unescaped/raw rendering, inline script interpolation |
| React/Vue | Props, state, API data | dangerouslySetInnerHTML, v-html, URL props, DOM library |
| Spring + Thymeleaf | Model attribute, dữ liệu bình luận/profile | th:utext, inline script, URL attribute |
| Rich-text editor | HTML người dùng tạo | Sanitizer config và nơi render unescaped |

Một match ở innerHTML **không chứng minh XSS** nếu giá trị được tạo hoàn toàn từ markup cố định do ứng dụng kiểm soát, hoặc đã qua sanitizer phù hợp. Ngược lại, chỉ thấy textContent an toàn tại một trang không loại trừ việc cùng dữ liệu được đưa vào innerHTML ở trang khác.

### 11.2. Ví dụ Semgrep rule cấu trúc

Rule minh họa tìm một số thao tác đưa HTML string vào DOM:

~~~yaml
rules:
  - id: demo.javascript.html-parsing-sink
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      Có thao tác gán HTML string cho DOM sink.
      Kiểm tra nguồn dữ liệu và sanitizer; nếu chỉ cần hiển thị
      văn bản, ưu tiên textContent hoặc API DOM an toàn.
    pattern-either:
      - pattern: $EL.innerHTML = $VALUE
      - pattern: $EL.outerHTML = $VALUE
      - pattern: $EL.insertAdjacentHTML(..., $VALUE)
    metadata:
      category: security
      confidence: MEDIUM
      cwe:
        - "CWE-79: Improper Neutralization of Input During Web Page Generation"
~~~

Rule **chỉ khớp theo cấu trúc**, không chứng minh giá trị đến từ user, không mô hình hóa đầy đủ sanitization và có thể bỏ sót wrapper/alias/framework. Trước khi dùng làm CI gate, cần test rule và kiểm tra cú pháp/phạm vi phù hợp với phiên bản Semgrep của dự án.

### 11.3. CodeQL và dataflow

Trong JavaScript/TypeScript, các truy vấn bảo mật CodeQL liên quan XSS có thể hỗ trợ phân tích đường đi dữ liệu tới sink tùy bộ truy vấn và phiên bản đang chạy. Khi đọc báo cáo:

1. Xác định **source** có thật sự do bên ngoài kiểm soát không.
2. Xem **propagation** qua biến, hàm, callback, component props.
3. Phân biệt sink **HTML parsing**, **JavaScript execution** và **URL navigation**.
4. Đánh giá framework auto-escape, sanitizer hoặc validation đã áp dụng **trước sink và đúng ngữ cảnh** chưa.
5. Đối chiếu commit, build bundle, feature flag và URL được deploy.

SAST có thể không theo hết dữ liệu qua code sinh động, thư viện hoặc runtime config. Một query chỉ tìm mẫu nguy hiểm cũng khác query chứng minh đường taint. Báo cáo cần nêu giới hạn thay vì gắn nhãn “exploitable” cho mọi match.

## 12. Kiểm thử bằng DAST với OWASP ZAP

**DAST** quan sát HTML/DOM và phản hồi của **ứng dụng đang chạy**, bổ sung phần mà SAST khó biết như cấu hình deploy, CSP, đường đi từ client thật hoặc xử lý lỗi runtime.

### 12.1. Tiền điều kiện và phạm vi

- Chỉ dùng staging hoặc môi trường được chủ sở hữu cho phép kiểm thử.
- Có tài khoản thử và dữ liệu tổng hợp; không gửi nội dung có thể ảnh hưởng người dùng thật.
- Giới hạn host/path, phương thức, tổng request, RPS, concurrency và thời gian.
- Chuẩn bị trạng thái đăng nhập để scanner tới được trang profile, bình luận hoặc báo cáo.
- Không cho ZAP tự theo redirect tới dịch vụ bên thứ ba ngoài phạm vi.
- Đảm bảo header/cookie/token được xóa khỏi báo cáo và HTTP history xuất ra.

### 12.2. Thử với dữ liệu marker không gây thực thi

Ví dụ dùng một giá trị test để xem server phản hồi:

~~~text
<em>qa-marker-001</em> & "quoted"
~~~

Nếu ứng dụng chỉ cần hiển thị tên bình luận dưới dạng text, kỳ vọng trình duyệt **hiển thị nguyên chuỗi**. Nếu thấy một thẻ em được tạo ra từ dữ liệu đó, đây là dấu hiệu ứng dụng đang render **HTML thay vì text**, cần kiểm tra tiếp các biện pháp hạn chế và mức tác động. Chỉ riêng việc thấy thẻ em **chưa đủ chứng minh mã độc đã thực thi**.

Một kế hoạch kiểm tra:

1. Gửi marker vào một endpoint/field thử được phê duyệt.
2. Mở trang hiển thị bằng tài khoản test; quan sát HTML response và DOM thực tế.
3. Xác định marker nằm trong **text, attribute, URL hay script**.
4. Kiểm tra trình duyệt có tạo HTML node mới ngoài kỳ vọng không.
5. Đối chiếu cách framework escape và CSP/Trusted Types đang áp dụng.
6. Nếu nghi ngờ XSS, xác minh bằng phương pháp **vô hại, giới hạn phạm vi** đã được phê duyệt và bằng chứng rõ.
7. Sau sửa, chạy lại chính test case, xác nhận dữ liệu được hiển thị đúng ngữ cảnh.

ZAP có **passive scanning** để đọc một số tín hiệu phản hồi và **active scanning** khi được cho phép. Tuy nhiên, không nên giả định một lần quét mặc định có thể kiểm tra mọi DOM XSS hoặc mọi luồng SPA; cần bổ sung browser-based tests, rule phù hợp và kiểm thử thủ công có kiểm soát nếu cần.

### 12.3. Những dấu hiệu dễ gây hiểu nhầm

| Dấu hiệu quan sát | Có thể là | Cách xác minh |
| --- | --- | --- |
| Marker chứa dấu < xuất hiện trong response | Reflection thông thường hoặc có HTML parsing | Xem vị trí trong HTML và DOM, không chỉ tìm chuỗi |
| Response chứa &lt; ở text context | HTML text đã escape | Kiểm tra rendered DOM; tránh double encoding |
| URL trong href đã HTML-escape | Attribute được quote/escape | Kiểm tra **scheme, origin và hành vi click** |
| Script block chứa JSON do server sinh | Có thể đúng hoặc sai ranh giới script | Kiểm tra serializer và dấu đóng script trong source |
| CSP chặn việc chạy thử | Một lớp giảm tác động đang hoạt động | Cần sửa sink gốc; không coi CSP là thay thế encoding |
| Trang trả 200 cho request test | Request được xử lý | Không tự chứng minh có/không có XSS |
| Scanner chỉ thấy trang đăng nhập | Session/auth config sai | Cấu hình lại role/phiên trước khi kết luận độ phủ |

## 13. Triage finding XSS: vị trí báo lỗi không phải toàn bộ câu chuyện

Giả sử CodeQL hoặc Semgrep báo:

~~~text
Tool        : CodeQL / Semgrep (minh họa)
Rule        : possible-dom-xss
Source      : location.search
Propagation : URLSearchParams.get("message")
Sink        : banner.innerHTML
Location    : src/ui/banner.js:24
Revision    : sample-commit
Status      : needs-review
~~~

Các bước xác minh:

1. **Đúng mã và bản deploy?** File/dòng, commit, source map/bundle và feature flag phải khớp.
2. **Đúng source?** Người dùng/đường link bên ngoài có thể quyết định tham số message?
3. **Đúng propagation?** Có nhánh điều kiện, transform hoặc sanitizer nào thay dữ liệu không?
4. **Đúng sink?** innerHTML được gọi tại runtime, hay chỉ nằm trong code không sử dụng?
5. **Đúng ngữ cảnh?** Trình duyệt parse dữ liệu là HTML, attribute, URL hay JavaScript?
6. **Có sanitizer hợp lệ không?** Nếu có, nó được áp dụng ở đâu, với cấu hình và phiên bản nào?
7. **Có CSP/Trusted Types không?** Chúng hỗ trợ phòng vệ thế nào; có làm thay đổi mức tác động không?
8. **Khả năng tiếp cận/tác động?** URL/role nào mở được path và dữ liệu nào bị ảnh hưởng?
9. **Xác minh an toàn:** test trên staging bằng marker; xem DOM và behavior thực thay vì suy từ severity.
10. **Sửa và retest:** thay innerHTML bằng textContent khi chỉ cần text; chạy unit/integration/SAST/DAST lại.

### Phân loại kết luận

| Kết luận | Tiêu chí |
| --- | --- |
| **True positive** | Dữ liệu không tin cậy đi tới HTML/script sink mà không có bảo vệ đúng ngữ cảnh, có đường chạy khả thi |
| **False positive** | Có bằng chứng nguồn được kiểm soát hoặc sink được bảo vệ đúng ngữ cảnh trước khi sử dụng; rule chỉ match quá rộng |
| **Needs information** | Thiếu thông tin về sanitizer, bản deploy, quyền hoặc đường chạy |
| **Duplicate** | Nhiều rule báo cùng một nguồn → cùng sink và cùng nguyên nhân |
| **Risk accepted** | Rủi ro đã xác minh được chủ có thẩm quyền chấp nhận có điều kiện và hạn rà soát |

**False positive khác “mức rủi ro thấp”**. Một sink có vấn đề nhưng chỉ xuất hiện trong tính năng nội bộ vẫn có thể là true positive; mức độ phơi lộ chỉ ảnh hưởng ưu tiên xử lý.

## 14. Unit test và kiểm thử hồi quy

Các test nên kiểm tra **DOM cuối cùng** hoặc cấu trúc được tạo ra, không chỉ chuỗi HTML trả về.

### 14.1. Test DOM text với Jest/JSDOM hoặc runner tương đương

~~~javascript
function renderDisplayName(element, value) {
  element.textContent = value;
}

test("untrusted markup stays text", () => {
  const node = document.createElement("div");
  const marker = "<em>qa-marker-001</em> & quoted";

  renderDisplayName(node, marker);

  expect(node.textContent).toBe(marker);
  expect(node.querySelector("em")).toBeNull();
});
~~~

Nếu code đang dùng innerHTML, test loại này sẽ cho thấy một nút em được tạo ra, qua đó phát hiện sự khác biệt giữa text rendering và HTML rendering. Test chỉ dùng marker vô hại, không cần chạy mã từ dữ liệu bên ngoài.

### 14.2. Test URL validation

~~~javascript
test("same-origin link validator rejects unsafe or external URL", () => {
  expect(approvedSameOriginHref("javascript:void(0)")).toBeNull();
  expect(approvedSameOriginHref("https://untrusted.example.test/path")).toBeNull();
  expect(approvedSameOriginHref("/account")).toBe(
    new URL("/account", window.location.origin).href
  );
});
~~~

Test giả định **window.location.origin** thuộc môi trường JSDOM đã thiết lập. URL ví dụ dùng miền test và không phát request. Ngoài unit test, vẫn cần kiểm chứng browser behavior và chính sách redirect trên bản triển khai.

### 14.3. Ma trận regression theo context

| Context | Dữ liệu thử không thực thi | Kỳ vọng |
| --- | --- | --- |
| HTML text | Chuỗi gồm <, >, &, nháy | Hiển thị như văn bản, không sinh node ngoài ý định |
| HTML attribute text | Dấu nháy và khoảng trắng | Giá trị được giữ trong một attribute/property, không tạo attribute khác |
| URL query | Chuỗi có &, ?, # | Chỉ nằm trong **một query value** sau URLSearchParams |
| URL href | URL tương đối được phép, URL ngoài origin, scheme không được phép | Chỉ gán link đúng chính sách |
| JavaScript/JSON | Dữ liệu chứa dấu đóng thẻ script trong chuỗi | Không phá cấu trúc HTML/script khi có nhu cầu nhúng; ưu tiên JSON API |
| Rich text | strong/em hợp lệ và markup không cho phép | Sanitizer chỉ giữ tập markup được cho phép |
| DOM postMessage | Message sai origin hoặc sai schema | Bị từ chối/không đưa vào sink |

Một số trường hợp cần **browser integration test** vì xử lý của HTML parser, DOM, URL và CSP phụ thuộc hành vi trình duyệt thực, không được thay thế hoàn toàn bằng unit test của hàm escape.

## 15. Tích hợp vào CI/CD

~~~mermaid
flowchart LR
    A["Pull request"] --> B["Semgrep + CodeQL: XSS sinks/taint"]
    B --> C["Unit tests: text/URL/sanitizer"]
    C --> D["Build frontend + backend"]
    D --> E["Deploy staging với dữ liệu giả"]
    E --> F["Browser tests + ZAP passive / active có phép"]
    F --> G["Triage finding và độ phủ"]
    G --> H{"Đúng policy và đã xác minh?"}
    H -->|Chưa| I["Sửa code/test và chạy lại"]
    I --> A
    H -->|Có| J["Báo cáo, cleanup và release gate"]
~~~

### Chia trách nhiệm theo từng giai đoạn

| Bước | Mục tiêu | Bằng chứng nên có |
| --- | --- | --- |
| SAST trên PR | Tìm các sink raw HTML, code interpolation hoặc URL không kiểm soát | Commit, rule ID, source/sink, kết quả phân tích |
| Unit test | Kiểm tra xử lý text, attribute/URL và sanitizer wrapper | Test có marker, kiểu input, expectation rõ |
| Build/template review | Không đưa dữ liệu user vào raw template/script | Template diff và cấu hình auto-escaping |
| Browser integration | Xem DOM thực và đường đi của dữ liệu | Assertion không tạo node/handler ngoài ý định |
| DAST/ZAP trên staging | Kiểm tra response/runtime/CSP và phản hồi với input thử | Scope, role, URL, request/response đã che secret |
| Triage và retest | Xác minh finding thật, sửa đúng nguyên nhân | Owner, bản sửa, kết quả SAST/DAST mới |

### Những trạng thái CI không được nhập nhằng

- **Completed without findings:** không thấy finding trong phần đã được kiểm tra, **không phải chứng nhận an toàn**.
- **Completed with findings:** có cảnh báo cần xác minh/giải quyết theo policy.
- **Incomplete authentication:** scanner không vào được trang yêu cầu role/phiên.
- **Incomplete coverage:** bỏ sót route, DOM state, browser flow hoặc rule XSS cần thiết.
- **Tool/build failure:** không có bằng chứng đã quét thành công, không được đánh dấu pass.
- **Stopped for safety:** dừng do vượt phạm vi, tải hoặc tác động dữ liệu; phải xử lý trước khi chạy lại.

Đối với finding XSS mới đã xác minh có đường đi dữ liệu không tin cậy tới sink nguy hiểm, chính sách tổ chức có thể chặn merge/release. Với rule pattern chỉ phát hiện innerHTML, cần phân biệt **hành vi đáng review** với **lỗ hổng được chứng minh** để không tạo quá nhiều cảnh báo sai.

## 16. Bài tập tình huống: một dữ liệu, bốn ngữ cảnh

Một ứng dụng cho người dùng đổi tên hiển thị, thêm liên kết cá nhân và xem thông báo. Dữ liệu trong profile do user nhập có thể được người khác xem.

Nhóm frontend đang dùng:

~~~javascript
// A: Hiển thị tên.
nameBox.innerHTML = profile.displayName;

// B: Điền ô nhập.
const html = '<input value="' + profile.displayName + '">';
formHost.innerHTML = html;

// C: Liên kết cá nhân.
personalLink.href = profile.website;

// D: Thông báo lấy từ URL.
const msg = new URLSearchParams(location.search).get("notice");
noticeBox.innerHTML = msg;
~~~

### Câu hỏi

1. A và D có chung nguyên nhân rủi ro gì?
2. B có thể sửa bằng API/property nào, không cần ghép source HTML?
3. C có an toàn chỉ vì dùng href property không?
4. Nếu profile.displayName là chuỗi chứa thẻ em, bạn kỳ vọng hiển thị thế nào?
5. Cần những test nào trước khi kết luận đã sửa hoàn toàn?

### Lời giải tham khảo

| Mẫu | Vấn đề | Cách sửa |
| --- | --- | --- |
| **A** | Dữ liệu profile không tin cậy đi vào HTML parsing sink | Dùng **nameBox.textContent** |
| **B** | Dữ liệu được ghép vào **HTML attribute source** | createElement("input") rồi gán **input.value** |
| **C** | URL property vẫn có thể mang scheme/đích không được phép | Xác thực **scheme và origin/host** theo policy trước khi gán |
| **D** | Input từ URL đi vào innerHTML | Dùng **noticeBox.textContent** |

Với tên hiển thị là chuỗi có thẻ em, yêu cầu thông thường là **hiển thị nguyên văn**, không sinh nút em. Sau sửa cần unit test, browser DOM test, kiểm tra URL scheme, tìm các sink khác nhận cùng dữ liệu và chạy lại SAST/DAST trên đúng bản deploy.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| “Escape một lần” khi lưu database | Dễ double-encode hoặc sai khi dùng dữ liệu ở context khác | Lưu dữ liệu phù hợp, encode tại điểm xuất đúng context |
| Dùng HTML escaping cho inline JavaScript | Không bảo vệ đầy đủ ngữ pháp script/HTML parser | Tránh inline interpolation; dùng JSON API |
| Đặt href qua DOM property rồi bỏ URL validation | Scheme/đích nguy hiểm vẫn có thể được nhận | Validate scheme, host/origin và chức năng link |
| Dùng encodeURIComponent cho toàn bộ URL | Phá URL và gây lỗi định tuyến | Encode đúng thành phần hoặc dùng URLSearchParams |
| Dùng innerHTML chỉ để hiển thị text | HTML parser diễn giải dữ liệu người dùng | Dùng textContent/createTextNode |
| Tự lọc thẻ nguy hiểm bằng regex | Bỏ sót các cấu trúc/encoding phức tạp | Dùng sanitizer HTML được bảo trì |
| Tin rằng CSP xử lý hết XSS | Rủi ro vẫn có ở sink hoặc cấu hình nới lỏng | Sửa source/sink, CSP chỉ là defense-in-depth |
| Tin rằng framework escape mọi trường hợp | Bỏ qua raw HTML APIs, URL props, inline script | Review escape bypass và từng context |
| Kết luận XSS từ việc thấy ký tự < trong response | False positive | Xem DOM, context và khả năng diễn giải thực |
| Chỉ quét trang anonymous | Bỏ sót stored/DOM XSS sau đăng nhập | Cấu hình role/session và browser flows |
| Chạy active scan trên production không có phép | Rủi ro thay đổi dữ liệu, quá tải | Staging có quyền, dữ liệu giả và giới hạn |
| Suppress finding vì CSP chặn một phép thử | Chưa sửa nguyên nhân gốc | Triage risk, sửa unsafe sink và retest |

## 18. Checklist trước khi đóng finding

**Xác định ngữ cảnh**

- [ ] Đã biết dữ liệu từ source nào, qua các hàm nào và đến sink nào.
- [ ] Đã phân biệt **HTML text, attribute, URL, JavaScript và rich HTML**.
- [ ] Có kiểm soát đúng context ở điểm xuất, không chỉ validation chung ở điểm vào.
- [ ] Đã tránh innerHTML/eval/event handler khi chỉ cần văn bản hoặc action cố định.
- [ ] Với URL, đã kiểm tra scheme, origin/host, redirect và vai trò của link.

**Kiểm chứng bản sửa**

- [ ] Đã giữ auto-escaping của framework và tránh cơ chế render raw không cần thiết.
- [ ] Nếu cần rich HTML, sanitizer được cập nhật và cấu hình có chủ đích.
- [ ] CSP/Trusted Types, nếu có, được xem như lớp bổ sung chứ không thay bản sửa.
- [ ] Có unit test và browser test với dữ liệu chứa ký tự HTML, dấu nháy, URL và JSON marker.
- [ ] Đã kiểm tra DOM thực, không chỉ so sánh HTTP status hoặc nội dung string.
- [ ] Đã quét lại SAST và DAST trên đúng commit/bản deploy, ghi phần chưa bao phủ.

**Báo cáo và vận hành**

- [ ] Có rule ID, tool version, file/dòng, URL, role, bằng chứng và owner.
- [ ] Đã phân loại true positive, false positive, duplicate hoặc needs information có lý do.
- [ ] Không lưu cookie, token, dữ liệu người dùng thật hoặc đường dẫn nhạy cảm trong artifact.
- [ ] DAST chạy trong phạm vi đã được duyệt, có giới hạn tốc độ và điều kiện dừng.
- [ ] Quyết định đóng/gate phát hành dựa trên bản sửa và bằng chứng đã xác minh.

## Ghi nhớ

**Mã hóa đầu ra theo ngữ cảnh** là một trong những ranh giới quan trọng nhất để phòng XSS. HTML text cần được đặt như **text**, giá trị thuộc tính cần **quote/escape đúng ngữ cảnh**, URL phải được **xác thực scheme và đích** bên cạnh encoding các thành phần, còn JavaScript cần tránh đưa input vào source code. Nếu thật sự cần HTML do người dùng viết, dùng **sanitizer chuyên dụng**; CSP và Trusted Types chỉ bổ sung khả năng phòng vệ. Hãy dùng **Semgrep/CodeQL** để tìm source–sink trong mã, **OWASP ZAP** và browser tests để kiểm chứng hành vi, rồi lưu bằng chứng, độ phủ và kiểm thử hồi quy trong CI/CD.
