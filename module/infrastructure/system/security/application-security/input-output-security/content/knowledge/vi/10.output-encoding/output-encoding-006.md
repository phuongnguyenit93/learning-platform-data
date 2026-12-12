# Framework auto-escaping và điểm bypass

Các framework giao diện hiện đại thường tự mã hóa dữ liệu khi render template. Cơ chế auto-escaping giúp chuỗi do người dùng cung cấp được hiển thị như văn bản thay vì bị trình duyệt diễn giải thành HTML hoặc JavaScript. Đây là lớp bảo vệ quan trọng trước cross-site scripting (XSS), nhưng chỉ an toàn khi dữ liệu đi qua đúng cơ chế render và đúng ngữ cảnh.

Lỗ hổng thường xuất hiện ở những điểm ứng dụng chủ động bỏ qua cơ chế mặc định: chèn HTML thô, đánh dấu dữ liệu là “safe”, dùng API DOM nhận chuỗi HTML, đặt dữ liệu vào URL hoặc JavaScript, hay ghép template bằng chuỗi. Một giá trị đã được framework escape trong HTML text vẫn có thể nguy hiểm khi được đưa vào một URL, CSS, JavaScript hoặc một sink khác.

Bài học này thuộc phạm vi thiết kế kiểm soát dữ liệu không tin cậy ở đầu ra. Mục tiêu là hiểu framework auto-escaping bảo vệ điều gì, nhận diện các điểm bypass và chọn cách render an toàn theo đúng ngữ cảnh.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Giải thích auto-escaping hoạt động ở đâu và giới hạn của nó.
- Phân biệt HTML text, HTML attribute, URL, JavaScript, CSS, JSON và DOM sink.
- Nhận diện API hoặc cú pháp làm mất bảo vệ mặc định của framework.
- Render văn bản không tin cậy bằng binding/template an toàn.
- Chỉ cho phép HTML có định dạng sau khi sanitizer theo allowlist xử lý.
- Kiểm tra scheme URL, tránh chèn dữ liệu vào script và hạn chế DOM-based XSS.
- Thiết kế kiểm thử để phát hiện bypass trong template, component, SSR và client-side rendering.

## 1. Auto-escaping bảo vệ điều gì

Khi một template hiển thị dữ liệu không tin cậy trong HTML text node, framework có thể thay thế các ký tự có ý nghĩa cú pháp bằng dạng entity tương ứng. Ví dụ, ký tự dấu nhỏ hơn được hiển thị như văn bản thay vì mở đầu một thẻ HTML.

Ví dụ tổng quát:

~~~html
<p>{{ userComment }}</p>
~~~

Nếu framework hỗ trợ auto-escaping và template đang ở HTML text context, nội dung do người dùng gửi được hiển thị như văn bản. Một chuỗi chứa thẻ script không được trình duyệt tạo thành phần tử script chỉ vì nó xuất hiện trong biến.

Auto-escaping thường có các đặc tính:

- Được áp dụng khi template render biến trong một số ngữ cảnh đã biết.
- Xử lý các ký tự đặc biệt theo quy tắc của ngữ cảnh được hỗ trợ.
- Không xác nhận dữ liệu có đúng nghiệp vụ hay không.
- Không loại bỏ HTML hoặc script khỏi dữ liệu gốc.
- Không bảo vệ mọi API DOM, mọi cách ghép chuỗi hoặc mọi ngữ cảnh JavaScript, CSS và URL.
- Có thể bị tắt hoặc bị bỏ qua bởi cú pháp và API đánh dấu nội dung là an toàn.

Vì vậy, auto-escaping là một lớp bảo vệ ở sink render. Nó không biến dữ liệu thành “đáng tin cậy” để dùng ở mọi nơi.

### 1.1 Escape khác với sanitize

Hai thao tác này có mục đích khác nhau:

| Cơ chế | Mục đích | Kết quả |
|---|---|---|
| Output encoding / escaping | Ngăn ký tự được diễn giải thành cú pháp ở sink cụ thể | Nội dung được hiển thị như dữ liệu |
| Sanitization | Cho phép một tập con nội dung có cấu trúc sau khi loại bỏ phần không được phép | Có thể giữ một số thẻ và thuộc tính an toàn |
| Validation | Kiểm tra dữ liệu có đúng cấu trúc và quy tắc nghiệp vụ | Chấp nhận hoặc từ chối giá trị |
| Canonicalization | Đưa biểu diễn tương đương về dạng chuẩn theo chính sách | So sánh và quyết định nhất quán hơn |

Nếu người dùng gửi văn bản thuần, thường chỉ cần render bằng binding có auto-escaping. Nếu sản phẩm cho phép người dùng viết nội dung HTML có định dạng, cần sanitizer chuyên dụng trước khi đưa vào sink HTML. Không dùng HTML escaping như một cách sanitize, và không dùng sanitizer HTML cho JavaScript, URL hay SQL.

## 2. Ngữ cảnh quyết định cách mã hóa

Trình duyệt phân tích dữ liệu khác nhau tùy vị trí mà dữ liệu xuất hiện. Một hàm escape dùng cho HTML text không nhất thiết an toàn khi đưa vào attribute, URL hoặc script.

| Ngữ cảnh | Cách xử lý ưu tiên | Điểm cần chú ý |
|---|---|---|
| HTML text node | Auto-escaping của template/framework | Hiển thị như văn bản |
| HTML attribute | Binding thuộc tính đã biết, có dấu nháy và encoding phù hợp | Tránh tên thuộc tính động và event handler |
| URL / href / src | Parse URL, kiểm tra scheme/host rồi gán qua property/binding | HTML escaping không chặn javascript: |
| JavaScript | Truyền dữ liệu bằng data binding hoặc JSON serialization an toàn | Tránh nối dữ liệu vào mã script |
| CSS | Dùng class hoặc giá trị enum đã allowlist | Tránh chèn chuỗi không tin cậy vào CSS |
| JSON | JSON serializer chuẩn | JSON hợp lệ vẫn có thể trở thành XSS nếu được chèn sai vào HTML |
| DOM HTML sink | Tránh chuỗi HTML; dùng textContent hoặc node API | innerHTML và các sink tương tự cần kiểm soát đặc biệt |
| SQL | Parameterized query | HTML escaping không bảo vệ SQL |
| Shell | Gọi executable với argument tách biệt, không ghép command string | HTML escaping không bảo vệ shell |
| Log | Structured logging và xử lý control character | Không ghi raw payload hoặc secret |

### 2.1 HTML text node

Đây là ngữ cảnh mà auto-escaping của phần lớn template engine xử lý tốt nhất. Dùng interpolation hoặc binding thông thường để render dữ liệu như văn bản.

Không tự escape trước khi đưa vào template nếu framework đã auto-escape. Làm vậy có thể tạo double-encoding, khiến người dùng nhìn thấy chuỗi entity thay vì ký tự dự kiến. Hãy giữ dữ liệu ở dạng dữ liệu và để framework encode tại nơi render.

### 2.2 HTML attribute

Khi gán giá trị cho thuộc tính, dùng binding thuộc tính có tên cố định và để framework xử lý encoding. Luôn dùng cú pháp attribute có dấu nháy trong template HTML tĩnh.

Không đưa dữ liệu vào tên thuộc tính, tên thẻ hoặc tên event handler. Các thuộc tính bắt đầu bằng on như onclick có thể chứa mã JavaScript; không cho phép người dùng kiểm soát chúng.

Một giá trị đã được escape cho attribute vẫn cần validation theo ý nghĩa của thuộc tính. Ví dụ, giá trị gán vào href cần kiểm tra URL scheme và host. Encoding dấu nháy không khiến một URL nguy hiểm trở nên an toàn.

### 2.3 URL và thuộc tính điều hướng

Nếu dữ liệu người dùng quyết định URL, hãy parse URL bằng thư viện chuẩn và xác định scheme, host, port, path theo chính sách.

- Chỉ cho phép scheme cần thiết, thường là https hoặc một tập nhỏ đã được công bố.
- Với liên kết nội bộ, có thể chỉ chấp nhận path tương đối thuộc route đã biết.
- Nếu chỉ cho phép một số host, kiểm tra hostname sau khi parse và canonicalize.
- Không dùng chuỗi URL thô từ request làm đích điều hướng.
- Encode từng path segment hoặc query parameter khi xây URL.
- Kiểm tra lại URL sau redirect nếu ứng dụng tải tài nguyên từ URL đó.

Scheme javascript: không an toàn chỉ vì chuỗi đã được HTML-escape. Các URL dạng data: hoặc scheme khác cũng cần chính sách rõ ràng.

Ví dụ:

~~~ts
function safeProfileLink(raw: unknown): string {
  if (typeof raw !== "string") {
    throw new Error("Invalid URL");
  }

  const url = new URL(raw);

  if (
    url.protocol !== "https:" ||
    url.hostname !== "profiles.example.test" ||
    url.username !== "" ||
    url.password !== ""
  ) {
    throw new Error("URL is not allowed");
  }

  return url.toString();
}
~~~

Đây là ví dụ allowlist host cố định. Ứng dụng thực tế cần quy định port, redirect, IDN, địa chỉ IP và các trường hợp URL tương đối theo use case. Nếu server tải URL thay người dùng, phải áp dụng thêm kiểm soát SSRF.

## 3. Điểm bypass phổ biến trong framework

Bypass xảy ra khi ứng dụng yêu cầu framework coi dữ liệu là HTML hoặc nội dung đáng tin cậy, hoặc chuyển dữ liệu sang một API không áp dụng auto-escaping.

### 3.1 API render HTML thô

Các API như innerHTML, outerHTML, insertAdjacentHTML và document.write khiến trình duyệt parse chuỗi như HTML. Nếu chuỗi có dữ liệu không tin cậy, auto-escaping của template trước đó không còn bảo vệ sink mới.

Ví dụ nguy hiểm:

~~~ts
element.innerHTML = userComment;
~~~

Cách an toàn hơn nếu chỉ cần văn bản:

~~~ts
element.textContent = userComment;
~~~

Nếu cần tạo cấu trúc giao diện, dùng createElement và textContent cho từng node thay vì nối HTML string.

Các sink HTML khác cần được rà soát gồm:

- React: dangerouslySetInnerHTML.
- Vue: v-html.
- Angular: binding innerHTML và các API bypass trust.
- Template engine server-side: cú pháp đánh dấu chuỗi là safe hoặc raw.
- Các thư viện thao tác DOM có phương thức nhận HTML string.

Tên API khác nhau theo framework, nhưng rủi ro giống nhau: dữ liệu bị chuyển từ văn bản thành markup.

### 3.2 Đánh dấu dữ liệu là safe hoặc trusted

Nhiều framework có cơ chế đánh dấu một chuỗi là an toàn để bỏ qua escaping. Cơ chế này có thể mang tên SafeString, mark_safe, safe, raw, Html.Raw, trustAsHtml hoặc một API tương tự.

Không dùng cơ chế này để “sửa” lỗi hiển thị, tránh double-encoding hoặc làm cho dữ liệu người dùng xuất hiện đúng định dạng. Việc đánh dấu trusted không tự sanitize nội dung.

Chỉ dùng khi:

- Nội dung do ứng dụng tạo từ template hoặc cấu trúc đã kiểm soát.
- Nội dung người dùng đã qua sanitizer chuyên dụng với allowlist rõ ràng.
- Sink và ngữ cảnh sử dụng đã được giới hạn.
- Có người chịu trách nhiệm duy trì chính sách và cập nhật sanitizer.

Không truyền một giá trị đã đánh dấu safe qua nhiều tầng rồi sử dụng ở sink khác. Một chuỗi được coi là safe cho HTML fragment không mặc nhiên safe cho attribute, URL, JavaScript hoặc CSS.

### 3.3 Tắt auto-escaping

Một số template engine cho phép tắt auto-escaping ở phạm vi block, template hoặc toàn ứng dụng. Việc tắt này có thể khiến mọi biến trong phạm vi đó trở thành HTML thô.

Không tắt auto-escaping chỉ vì một trang có nội dung rich text. Hãy giữ escaping mặc định và xử lý riêng đúng trường rich text qua sanitizer.

Nếu một template bắt buộc tắt escaping do hợp đồng cũ, giới hạn phạm vi nhỏ nhất, không nhận dữ liệu không tin cậy trong phạm vi đó và thêm kiểm thử bảo mật. Lập kế hoạch loại bỏ ngoại lệ khi có thể.

## 4. Ví dụ theo framework

Cú pháp cụ thể thay đổi giữa framework và phiên bản. Những ví dụ sau minh họa cách nhận biết đường render an toàn và điểm cần review.

### 4.1 React

JSX escape chuỗi khi render như text:

~~~tsx
function Comment({ text }: { text: string }) {
  return <p>{text}</p>;
}
~~~

Dữ liệu được hiển thị như văn bản. Không cần gọi một hàm HTML escape thủ công trước khi truyền vào JSX.

Điểm bypass:

~~~tsx
function UnsafeComment({ html }: { html: string }) {
  return <div dangerouslySetInnerHTML={{ __html: html }} />;
}
~~~

dangerouslySetInnerHTML yêu cầu ứng dụng cung cấp HTML thô. Chỉ dùng với kết quả sanitizer đã được cấu hình allowlist và được kiểm tra ở đúng sink. Không đưa chuỗi trực tiếp từ API hoặc người dùng vào thuộc tính này.

### 4.2 Vue

Interpolation thông thường render nội dung như text:

~~~vue
<template>
  <p>{{ comment }}</p>
</template>
~~~

Directive v-html đưa chuỗi vào HTML:

~~~vue
<template>
  <div v-html="comment"></div>
</template>
~~~

Không dùng v-html với dữ liệu chưa được sanitize. Nếu chỉ cần văn bản, giữ interpolation mặc định.

### 4.3 Angular

Interpolation thông thường được framework xử lý theo cơ chế bảo vệ của Angular:

~~~html
<p>{{ comment }}</p>
~~~

Binding vào innerHTML là một ngữ cảnh HTML khác:

~~~html
<div [innerHTML]="comment"></div>
~~~

Angular có cơ chế sanitization theo một số security context, nhưng không được hiểu rằng mọi giá trị hoặc mọi API đều an toàn. Các phương thức bypass security trust của DomSanitizer chủ động yêu cầu framework tin nội dung do ứng dụng cung cấp. Không gọi chúng trên dữ liệu không tin cậy để loại bỏ cảnh báo.

### 4.4 Template engine phía server

Nhiều template engine bật auto-escaping theo mặc định trong HTML template:

- Django template có autoescape mặc định trong cấu hình thông thường; filter safe hoặc mark_safe có thể bỏ qua escaping.
- Jinja có thể bật autoescape theo template/environment; filter safe hoặc Markup đánh dấu nội dung là an toàn.
- Twig dùng cơ chế autoescape theo môi trường và ngữ cảnh; filter raw bỏ qua escaping.
- Razor encode dữ liệu khi render bằng cú pháp biểu thức thông thường; Html.Raw trả HTML thô.

Tên hàm và mặc định có thể thay đổi theo cấu hình. Hãy kiểm tra phiên bản, loại template, cấu hình autoescape và cách framework xử lý từng context. Không suy luận rằng một template engine luôn bật escaping trong mọi file.

## 5. Bypass qua JavaScript và script block

Không nối dữ liệu không tin cậy vào mã JavaScript:

~~~html
<script>
  const displayName = 'USER_VALUE';
</script>
~~~

Nếu dữ liệu chứa dấu nháy hoặc cú pháp script, nó có thể thay đổi cấu trúc mã. HTML escaping thông thường không phải là JavaScript string encoding.

Cách ưu tiên:

- Giữ dữ liệu trong HTML text hoặc attribute phù hợp rồi đọc qua data binding an toàn.
- Tải dữ liệu qua API JSON và parse bằng JSON parser.
- Dùng framework state/props thay vì tạo mã script từ chuỗi.
- Tránh nhúng JSON thủ công vào script block. Nếu bắt buộc, dùng serializer và cơ chế nhúng được thiết kế cho HTML script context, đồng thời xử lý an toàn chuỗi có thể kết thúc thẻ script.
- Không dùng eval, Function constructor hoặc setTimeout/setInterval với chuỗi không tin cậy.

JSON serialization chỉ tạo JSON hợp lệ. Nếu JSON được đặt trực tiếp trong HTML, vẫn cần xử lý ranh giới HTML, đặc biệt là chuỗi có thể kết thúc phần tử script. Cách an toàn hơn thường là tải JSON qua endpoint hoặc để framework truyền dữ liệu qua cơ chế đã hỗ trợ.

## 6. Bypass qua CSS và style

Không chèn chuỗi tùy ý từ người dùng vào CSS, style block, selector hoặc tên class động. CSS có cú pháp riêng và một số thuộc tính có thể tải tài nguyên hoặc ảnh hưởng giao diện theo cách không mong muốn.

Ưu tiên:

- Chọn class từ allowlist cố định.
- Ánh xạ lựa chọn giao diện thành token đã định nghĩa trong ứng dụng.
- Với số như chiều rộng hoặc khoảng cách, parse thành kiểu số, kiểm tra miền giá trị rồi gán qua property phù hợp.
- Không tạo CSS rule bằng nối chuỗi.
- Không dùng style string từ người dùng làm giá trị trusted.
- Với SVG hoặc CSS phức tạp do người dùng cung cấp, cân nhắc loại bỏ hoặc dùng pipeline sanitizer chuyên biệt.

HTML auto-escaping không bảo vệ một chuỗi được đưa vào CSS parser.

## 7. Rich text: khi sản phẩm cần cho phép HTML

Một số sản phẩm cần nội dung có định dạng như đoạn văn, danh sách, liên kết hoặc nhấn mạnh. Trong trường hợp đó, việc escape toàn bộ HTML sẽ làm mất định dạng; bỏ escape hoàn toàn lại tạo XSS.

Dùng sanitizer HTML được duy trì và cấu hình allowlist:

- Chỉ cho phép các thẻ thực sự cần thiết.
- Chỉ cho phép thuộc tính cần thiết trên từng thẻ.
- Loại bỏ event handler như onclick và các thuộc tính có thể thực thi mã.
- Chỉ cho phép URL scheme phù hợp, thường là https hoặc liên kết tương đối đã kiểm tra.
- Không cho phép script, iframe, object, embed hoặc SVG nếu sản phẩm không có nhu cầu và biện pháp bảo vệ riêng.
- Kiểm soát CSS nếu thật sự cần; mặc định nên loại bỏ style tùy ý.
- Cập nhật sanitizer khi có bản vá bảo mật.

Sanitizer phải chạy trên HTML đã parse bằng thư viện hiểu cấu trúc HTML. Không dùng regex để xóa thẻ script hoặc thuộc tính nguy hiểm. HTML parser có nhiều cách diễn giải và cú pháp lồng nhau mà regex đơn giản không xử lý đúng.

### 7.1 Không thay đổi HTML sau sanitization

Một chuỗi đã sanitize có thể trở nên không an toàn nếu ứng dụng nối thêm thuộc tính, thay đổi markup hoặc đưa nó vào một context khác sau đó.

Thực hiện sanitizer gần sink sử dụng nhất có thể. Nếu nội dung cần biến đổi sau sanitization, phải đánh giá lại và sanitize lần nữa bằng chính sách phù hợp. Không đánh dấu safe một lần rồi coi giá trị đó đáng tin cậy mãi mãi.

### 7.2 Lưu rich text ở dạng nào

Có thể lưu nội dung gốc và sanitize khi hiển thị, hoặc lưu thêm bản sanitized theo chính sách cụ thể. Cả hai cách đều cần version sanitizer và quy trình cập nhật khi chính sách thay đổi.

Nếu lưu bản sanitized:

- Ghi nhận phiên bản sanitizer và cấu hình allowlist.
- Khi cập nhật sanitizer, xác định có cần chạy lại nội dung cũ không.
- Không cho phép API trả bản HTML thô tới client không có nhu cầu.
- Không dùng bản sanitized HTML làm dữ liệu nguồn để xử lý nghiệp vụ.

## 8. DOM-based XSS và dữ liệu đi qua nhiều bước

Không phải mọi XSS đều xuất phát từ template server. Dữ liệu có thể đi từ URL, fragment, local storage, message, API hoặc thuộc tính DOM tới một sink nguy hiểm ở client.

Ví dụ:

~~~ts
const params = new URLSearchParams(window.location.search);
const name = params.get("name") ?? "";

document.querySelector("#greeting")!.textContent = name;
~~~

textContent tạo nội dung văn bản. Nếu thay bằng innerHTML, dữ liệu có thể bị diễn giải thành markup.

Các nguồn dữ liệu cần xem là không tin cậy:

- Query string, fragment và path parameter.
- Dữ liệu API hoặc message từ hệ thống ngoài.
- localStorage, sessionStorage và IndexedDB.
- postMessage từ cửa sổ hoặc iframe khác.
- Nội dung clipboard hoặc file người dùng tải lên.
- Thuộc tính DOM đã bị script khác thay đổi.

Các sink cần review:

- innerHTML, outerHTML, insertAdjacentHTML, document.write.
- API nhận HTML string của framework hoặc thư viện.
- eval, Function và các API thực thi chuỗi.
- URL navigation hoặc resource loading từ dữ liệu chưa kiểm tra.
- API gán thuộc tính động, đặc biệt event handler và URL.

Dùng textContent hoặc API tạo node khi chỉ cần văn bản. Với HTML chủ động được phép, dùng sanitizer. Với URL, kiểm tra scheme và host. Không dựa vào việc dữ liệu đã đi qua template auto-escaping ở một bước trước.

## 9. Trusted Types và Content Security Policy

Trusted Types có thể giúp giới hạn việc truyền chuỗi thông thường vào một số DOM XSS sink trong trình duyệt hỗ trợ. Ứng dụng định nghĩa policy để tạo TrustedHTML sau khi nội dung được xử lý theo chính sách.

Trusted Types không tự sanitize mọi chuỗi. Một policy trả nguyên input dưới dạng TrustedHTML chỉ chuyển điểm bypass vào policy đó. Policy phải gọi sanitizer phù hợp, có kiểm thử và được quản lý như một ranh giới bảo mật.

Content Security Policy (CSP) có thể hạn chế script được phép chạy và giảm tác động của một số lỗi XSS. Tuy nhiên:

- CSP không thay thế output encoding.
- Không dùng unsafe-inline hoặc unsafe-eval nếu không có lý do và biện pháp kiểm soát rõ.
- Nonce hoặc hash phải được tạo và quản lý đúng cho mỗi response theo chính sách.
- CSP cần được triển khai và kiểm thử trong chế độ report-only trước khi enforce nếu ứng dụng có nhiều nguồn script.
- Trusted Types và CSP là lớp phòng thủ bổ sung; không biến sink nguy hiểm thành an toàn.

## 10. SSR, hydration và ranh giới giữa server/client

Ứng dụng server-side rendering (SSR) tạo HTML ban đầu rồi client có thể hydrate hoặc cập nhật DOM. Cần bảo đảm dữ liệu được serialize và truyền giữa hai môi trường đúng cách.

Rủi ro gồm:

- Server render một chuỗi như text an toàn, nhưng client đọc lại và đưa vào innerHTML.
- State được serialize vào script block bằng cách nối JSON thủ công.
- Khác biệt cấu hình autoescape giữa template server và component client.
- Một component đánh dấu HTML là trusted ở server nhưng client không có cùng chính sách.
- Cache HTML theo người dùng nhưng thiếu phân tách cache key hoặc response headers phù hợp.

Quy tắc:

- Dùng cơ chế serialize state chính thức của framework.
- Không tự nối JSON vào script tag.
- Kiểm tra dữ liệu ở ranh giới server và client.
- Dùng binding thông thường cho text.
- Không truyền một cờ trusted do client điều khiển.
- Kiểm tra cả HTML được render trên server và DOM sau hydration.
- Đặt chính sách cache phù hợp nếu nội dung có dữ liệu theo người dùng.

## 11. JSON và API response không tự bảo vệ DOM

API trả JSON nên dùng serializer chuẩn và content type application/json. JSON serializer xử lý dấu nháy, dấu gạch chéo và ký tự điều khiển theo định dạng JSON, nhưng dữ liệu trong JSON vẫn là dữ liệu không tin cậy.

Một client có thể nhận chuỗi từ JSON rồi:

- Hiển thị bằng text binding: thường an toàn với framework.
- Gán vào innerHTML: có nguy cơ XSS.
- Gán vào href: cần kiểm tra URL.
- Dùng làm selector hoặc tên thuộc tính: cần giới hạn và kiểm tra.
- Đưa vào script hoặc CSS: cần cơ chế riêng.

Không trả một trường HTML tùy ý từ API rồi yêu cầu mọi client phải biết rằng nó đã sanitize. Nếu API thực sự cung cấp rich text HTML, hợp đồng phải ghi rõ trường đó là HTML đã qua sanitizer, chính sách và phiên bản sanitizer; client vẫn phải dùng đúng sink và không ghép thêm nội dung.

## 12. Không dùng HTML escaping cho SQL hoặc shell

Auto-escaping của framework giao diện chỉ giải quyết cách trình duyệt diễn giải dữ liệu trong một số ngữ cảnh. Nó không bảo vệ truy vấn database hoặc lệnh hệ điều hành.

- SQL: dùng parameterized query hoặc prepared statement. Tên bảng, tên cột và hướng sort động phải lấy từ allowlist.
- Shell: gọi executable cố định với argument riêng qua API không bật shell nếu có thể. Không nối input vào command string.
- Log: dùng structured logging, giới hạn độ dài, xử lý CR/LF và redact secret.
- JSON: dùng JSON serializer chuẩn.
- URL: parse và kiểm tra scheme/host; encode component.

Nếu một giá trị được hiển thị trên trang và sau đó được dùng trong SQL hoặc shell, mỗi sink vẫn cần biện pháp riêng. Việc HTML đã escape không làm giá trị an toàn cho các hệ thống khác.

## 13. Cách review một điểm render

Khi review một template hoặc component, lần theo dữ liệu từ nguồn tới sink:

1. Xác định nguồn: người dùng, API, message, database hay cấu hình.
2. Xác định dữ liệu có thể bị sửa bởi ai và ở thời điểm nào.
3. Xác định sink cuối cùng: HTML text, attribute, URL, JavaScript, CSS, DOM HTML hay API khác.
4. Kiểm tra framework có auto-escape ở đúng context đó không.
5. Tìm mọi thao tác bypass: raw, safe, trust, innerHTML, dangerouslySetInnerHTML, v-html, Html.Raw hoặc tắt autoescape.
6. Kiểm tra sanitizer có được dùng đúng nơi và đúng cấu hình không.
7. Kiểm tra URL scheme, dynamic attribute, event handler và các thuộc tính tải tài nguyên.
8. Kiểm tra dữ liệu sau render, hydration và thao tác DOM tiếp theo.
9. Xác nhận kiểm thử có payload độc hại và kiểm tra cả DOM cuối cùng.
10. Đảm bảo output encoding không bị áp dụng nhầm context hoặc bị double-encoding.

Một quy tắc review hữu ích là không chấp nhận nhãn “safe” nếu không biết ai tạo ra nó, dựa trên chính sách nào, dùng cho sink nào và có thể bị biến đổi sau đó hay không.

## 14. Kiểm thử auto-escaping và bypass

Không chỉ kiểm thử rằng một trang hiển thị bình thường. Cần xác nhận dữ liệu độc hại không tạo node hoặc hành vi thực thi.

### 14.1 Payload cần thử

Dùng các nhóm chuỗi thử nghiệm trong môi trường kiểm thử:

- Thẻ HTML và event handler.
- Dấu nháy đơn, dấu nháy kép, dấu ngoặc nhọn và ký tự ampersand.
- Chuỗi đóng thẻ script hoặc phá vỡ attribute.
- URL với scheme không được phép.
- Ký tự Unicode tương tự, ký tự vô hình và bidi controls.
- Chuỗi rất dài hoặc chứa CR/LF.
- Dữ liệu từ query string, API, local storage và message.
- Rich text có thẻ, thuộc tính hoặc URL ngoài allowlist.

### 14.2 Điều cần xác nhận

- Text binding hiển thị chuỗi như văn bản, không tạo thẻ ngoài dự kiến.
- Không có script hoặc event handler được thực thi.
- URL ngoài allowlist bị từ chối hoặc loại bỏ.
- Các API raw HTML chỉ nhận nội dung đã sanitize.
- Sanitizer loại bỏ event handler, script và scheme URL không được phép.
- JSON response có cấu trúc hợp lệ và không bị đưa vào DOM bằng sink nguy hiểm.
- SSR và client hydration cho cùng kết quả an toàn.
- CSP/Trusted Types hoạt động theo chính sách nếu được bật.
- Thông báo lỗi, rich text và dữ liệu từ API đều được kiểm tra tại sink cuối cùng.

Nên có static analysis hoặc lint rule để phát hiện API nguy hiểm như innerHTML, dangerouslySetInnerHTML, v-html, raw/safe filters và các API bypass trust. Các ngoại lệ phải có review và kiểm thử cụ thể.

## 15. Các lỗi triển khai thường gặp

- **Cho rằng auto-escaping bảo vệ mọi context:** HTML text escaping không phải JavaScript, URL hay CSS encoding.
- **Dùng raw/safe để sửa hiển thị:** bỏ qua bảo vệ mặc định và có thể mở XSS.
- **Dùng innerHTML cho văn bản:** trình duyệt parse dữ liệu như markup.
- **Tin rằng sanitizer được gọi ở đâu đó là đủ:** dữ liệu có thể bị nối thêm hoặc đưa vào sink khác sau sanitizer.
- **Dùng regex để loại bỏ script:** không hiểu đầy đủ cú pháp HTML và cách parser xử lý.
- **Nhúng JSON bằng nối chuỗi vào script:** có thể phá vỡ ranh giới HTML/script.
- **HTML-escape URL rồi tin URL an toàn:** scheme nguy hiểm vẫn cần kiểm tra.
- **Dùng API bypass trust trên dữ liệu từ client:** biến dữ liệu không tin cậy thành trusted mà không có cơ sở.
- **Tắt autoescape cho cả template:** mở rộng phạm vi ảnh hưởng của một ngoại lệ.
- **Escape trước khi lưu và escape lần nữa khi render:** dễ double-encoding và làm mất tính nhất quán.
- **Chỉ kiểm thử template server:** bỏ sót DOM-based XSS, hydration và thao tác client-side.
- **Coi CSP là giải pháp thay thế:** CSP chỉ là lớp giảm thiểu bổ sung.

## 16. Checklist trước khi phát hành

- [ ] Auto-escaping được bật theo mặc định cho template HTML.
- [ ] Văn bản không tin cậy được render bằng text binding/interpolation thông thường.
- [ ] Không dùng raw HTML sink nếu không có nhu cầu rõ ràng.
- [ ] Mọi API raw/safe/trust bypass được liệt kê và review.
- [ ] Không tắt autoescape ở phạm vi rộng.
- [ ] Attribute có tên cố định, có dấu nháy và không nhận event handler từ dữ liệu.
- [ ] URL được parse, kiểm tra scheme/host và encode từng component.
- [ ] Không nối dữ liệu vào JavaScript hoặc CSS.
- [ ] Rich text được sanitize bằng thư viện cập nhật với allowlist cụ thể.
- [ ] Nội dung không bị thay đổi sau sanitizer trước khi render.
- [ ] DOM sink nguy hiểm được thay bằng textContent hoặc node API khi phù hợp.
- [ ] Trusted Types policy không trả nguyên input; CSP được cấu hình như lớp phòng thủ bổ sung.
- [ ] SSR, hydration và client-side rendering dùng chính sách nhất quán.
- [ ] API dùng JSON serializer; client không đưa dữ liệu JSON thẳng vào HTML sink.
- [ ] SQL và shell dùng cơ chế parameterization riêng, không dựa vào HTML escaping.
- [ ] Có test payload XSS, URL nguy hiểm, bypass API, rich text và DOM-based XSS.
- [ ] Static analysis/lint phát hiện các sink và bypass phổ biến.

## Kết luận

Framework auto-escaping bảo vệ tốt khi dữ liệu được render như văn bản trong đúng ngữ cảnh mà framework hỗ trợ. Bảo vệ có thể mất khi ứng dụng dùng raw HTML, safe/trust API, tắt autoescape, thao tác DOM bằng chuỗi hoặc đưa dữ liệu vào JavaScript, CSS và URL. Hãy giữ dữ liệu ở dạng dữ liệu, dùng binding mặc định cho văn bản, kiểm tra URL theo allowlist và chỉ cho phép rich text sau sanitizer chuyên dụng. Review mọi điểm bypass theo nguồn, sink và context; kiểm thử cả SSR lẫn DOM phía client. Auto-escaping là lớp bảo vệ hữu ích khi được giữ đúng ranh giới, còn mỗi sink khác vẫn cần biện pháp phù hợp riêng.
