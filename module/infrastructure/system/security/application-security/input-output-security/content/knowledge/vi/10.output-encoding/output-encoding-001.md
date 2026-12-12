# Encoding biến dữ liệu không tin cậy thành text an toàn

Bài học thuộc phạm vi `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, trong chương **Output encoding**. Phạm vi này thiết kế kiểm soát cho dữ liệu không tin cậy khi đi vào và đi ra khỏi ứng dụng; phân biệt input validation, canonicalization, sanitization và output encoding theo ngữ cảnh HTML, JavaScript, URL hoặc JSON. Các kiểm soát giúp phòng chống injection và XSS, xử lý tệp nguy hiểm, đồng thời hạn chế rò rỉ dữ liệu qua log, API và shell.

Khi ứng dụng hiển thị tên, bình luận, nội dung hồ sơ hoặc dữ liệu từ API, trình thông dịch ở phía nhận có thể hiểu một số ký tự là dấu phân cách hay cú pháp. Nếu ứng dụng ghép trực tiếp chuỗi không tin cậy vào HTML, JavaScript hoặc URL, dữ liệu có thể bị diễn giải thành cấu trúc hoặc hành động. **Output encoding biến các ký tự có ý nghĩa cú pháp trong một ngữ cảnh cụ thể thành biểu diễn mà parser đích hiểu là dữ liệu.** Mục tiêu là giữ giá trị người dùng ở dạng text, không để nó trở thành markup, mã lệnh hay thuộc tính điều khiển.

> **Quy tắc cốt lõi:** xác định chính xác sink và ngữ cảnh trước khi encode. Không có một hàm escape duy nhất an toàn cho mọi vị trí. HTML text, HTML attribute, JavaScript, URL và JSON có quy tắc cú pháp khác nhau; dùng encoder hoặc API phù hợp với từng ngữ cảnh.

## 1. Output encoding nằm ở đâu trong luồng dữ liệu?

Một ứng dụng thường nhận dữ liệu từ biểu mẫu, URL, cookie, webhook, tệp tải lên, message queue hoặc dịch vụ bên thứ ba. Dữ liệu có thể được lưu trong database rồi hiển thị ở một request khác. Vì vậy, dữ liệu “đã lưu” hoặc “đã qua frontend” vẫn có thể không tin cậy.

Luồng xử lý an toàn thường có các giai đoạn:

1. **Parse và giới hạn:** đọc dữ liệu bằng parser phù hợp, giới hạn kích thước và từ chối cấu trúc sai.
2. **Canonicalization:** đưa dữ liệu về biểu diễn chuẩn khi nghiệp vụ cần so sánh hoặc xử lý nhất quán.
3. **Input validation:** kiểm tra kiểu, miền giá trị, độ dài, định dạng và quy tắc nghiệp vụ.
4. **Authorization:** kiểm tra người dùng có quyền thực hiện hành động hoặc xem trường dữ liệu hay không.
5. **Xử lý:** lưu và tính toán bằng API tách dữ liệu khỏi cú pháp, chẳng hạn parameterized query.
6. **Output encoding hoặc serialization:** tại điểm xuất dữ liệu, chuyển nó thành dạng đúng với context của parser đích.

Output encoding thường được thực hiện sát điểm hiển thị hoặc truyền dữ liệu. Không nên encode quá sớm khi lưu dữ liệu trong database, vì một giá trị có thể được sử dụng ở nhiều context khác nhau. Nếu lưu sẵn HTML-escaped text rồi sau đó đưa vào JSON hoặc HTML attribute, ứng dụng có thể double-encode hoặc dùng sai encoder.

## 2. Phân biệt encoding với validation, canonicalization và sanitization

| Kỹ thuật | Mục đích | Ví dụ | Không thay thế được |
|---|---|---|---|
| Input validation | Quyết định dữ liệu có phù hợp hợp đồng và nghiệp vụ không | Tên hiển thị tối đa 80 ký tự; role thuộc allowlist | Output encoding |
| Canonicalization | Thống nhất biểu diễn trước khi so sánh hoặc kiểm tra | Chuẩn hóa Unicode NFC; parse URL bằng URL parser | Validation hoặc encoding |
| Sanitization | Giữ lại một tập cấu trúc được cho phép khi cần nội dung có định dạng | Cho phép một số thẻ HTML bằng HTML sanitizer | Encoding cho JavaScript, URL, SQL hay shell |
| Output encoding | Ngăn parser đích hiểu dữ liệu thành cú pháp | Encode chuỗi khi đặt vào HTML text node | Authorization, validation hoặc parameterized query |

Ví dụ, dấu nháy kép có thể là dữ liệu hợp lệ trong tên người dùng. Validation không nhất thiết phải xóa dấu nháy. Khi hiển thị tên đó trong HTML attribute, encoder của HTML attribute phải xử lý dấu nháy theo đúng cú pháp. Khi hiển thị trong HTML text node, cần encoder dành cho HTML text. Cùng một giá trị nguồn có thể cần cách encode khác nhau tùy sink.

Sanitization chỉ cần thiết khi sản phẩm cho phép người dùng cung cấp nội dung có cấu trúc, như rich text. Nếu chỉ hiển thị văn bản, dùng API text hoặc auto-escaping của template engine đơn giản và an toàn hơn. Kết quả HTML sanitizer không phải dữ liệu an toàn để đặt vào JavaScript, CSS, URL tùy ý, SQL hoặc shell.

## 3. Xác định context trước khi xuất dữ liệu

Parser đích quyết định cách dữ liệu được hiểu. Cần xác định cả loại tài liệu lẫn vị trí bên trong tài liệu:

- HTML text node: nội dung nằm giữa các thẻ.
- HTML attribute: giá trị của một thuộc tính, thường phải đặt trong dấu nháy.
- JavaScript: chuỗi hoặc giá trị bên trong mã JavaScript.
- URL: path segment, query parameter hoặc fragment.
- JSON: giá trị trong một tài liệu JSON được truyền cho API hoặc client.
- CSS, SVG, template hoặc các ngữ cảnh lồng nhau: cần API/encoder chuyên dụng; tốt nhất tránh đưa dữ liệu không tin cậy vào cú pháp động.

Một vị trí có thể có nhiều lớp cú pháp. Ví dụ, URL nằm trong thuộc tính `href` của HTML có cả quy tắc URL lẫn quy tắc HTML attribute. Phải xử lý từng lớp theo đúng thứ tự: xây dựng URL và encode thành phần URL, kiểm tra scheme/host, sau đó để template engine encode giá trị thuộc tính HTML. Chỉ URL-encode toàn bộ chuỗi không bảo vệ cú pháp HTML; chỉ HTML-encode không ngăn một URL có scheme nguy hiểm.

## 4. HTML text: hiển thị chuỗi như văn bản

Khi cần hiển thị dữ liệu trong nội dung trang, hãy dùng template engine tự động escape hoặc API DOM đặt text. Trong trình duyệt, `textContent` tạo text node; chuỗi được hiển thị như văn bản thay vì được parse thành HTML:

```js
const comment = getUntrustedComment();
commentElement.textContent = comment;
```

Nếu `comment` chứa ký tự `<`, `>` hoặc `&`, trình duyệt hiển thị chúng như nội dung văn bản. Không dùng `innerHTML` cho văn bản không tin cậy:

```js
// Không an toàn: trình duyệt parse chuỗi thành markup.
commentElement.innerHTML = getUntrustedComment();

// An toàn hơn cho văn bản thuần:
commentElement.textContent = getUntrustedComment();
```

Trong server-side template, giữ auto-escaping bật và đặt biến trong vùng text thông thường. Ví dụ cú pháp template phụ thuộc framework; cần xác nhận framework đang encode HTML text theo mặc định và không dùng cú pháp “raw”, “safe” hoặc “unescaped” cho dữ liệu không tin cậy.

Không cần tự encode HTML rồi lại đưa vào `textContent`. `textContent` nhận chuỗi gốc và xử lý nó như text. Nếu tự thay `<` thành `&lt;` trước khi gán `textContent`, người dùng có thể nhìn thấy nguyên văn `&lt;` vì chuỗi entity lúc này cũng chỉ là text.

## 5. HTML attribute: encode đúng giá trị thuộc tính

Khi dữ liệu được đặt trong thuộc tính HTML, hãy dùng thuộc tính cố định, đặt giá trị trong dấu nháy và dùng template engine encode theo ngữ cảnh attribute. Không tạo tên thuộc tính từ dữ liệu không tin cậy, không chèn dữ liệu vào event handler như `onclick`, `onerror`, và không ghép markup thủ công.

Ví dụ với DOM API:

```js
const displayName = getUntrustedDisplayName();
profileLink.setAttribute("title", displayName);
```

Ở đây tên thuộc tính `title` là cố định do ứng dụng kiểm soát. Tránh tạo thuộc tính tùy ý bằng cách nối chuỗi. Với template HTML, dạng minh họa:

```html
<span title="{{ displayName }}">{{ displayName }}</span>
```

Template engine phải hỗ trợ auto-escape cho cả HTML text và attribute. Không dùng một cơ chế raw HTML để render biến. Không đặt dữ liệu vào thuộc tính nhạy cảm như `style`, `srcdoc` hoặc thuộc tính sự kiện. Với `href` và `src`, ngoài encoding attribute còn phải kiểm tra chính sách URL.

## 6. JavaScript: tránh ghép dữ liệu vào mã thực thi

Nội dung JavaScript có cú pháp riêng và thường nằm bên trong HTML. Cách an toàn nhất là không đưa dữ liệu không tin cậy vào mã JavaScript nội tuyến. Hãy tải dữ liệu qua API JSON, parse thành giá trị và thao tác DOM bằng API an toàn:

```js
const response = await fetch("/api/profile");
if (!response.ok) {
  throw new Error("Không tải được hồ sơ");
}

const profile = await response.json();
nameElement.textContent = profile.displayName;
```

Không làm như sau:

```js
// Không an toàn: dữ liệu được nối trực tiếp vào mã JavaScript.
const script = "const displayName = '" + untrustedName + "';";
```

Một dấu nháy hoặc chuỗi được tạo có chủ đích có thể làm thay đổi cấu trúc mã. Dùng `JSON.stringify()` giúp tạo biểu diễn JSON hợp lệ cho một giá trị, nhưng không tự động làm mọi cách nhúng kết quả vào HTML an toàn. Khi JSON được chèn trong `<script>`, parser HTML vẫn có quy tắc riêng về kết thúc phần tử script; một chuỗi chứa `</script>` có thể kết thúc phần tử ở tầng HTML. Vì vậy, ưu tiên API JSON bên ngoài thay vì nhúng dữ liệu không tin cậy vào script.

Nếu kiến trúc bắt buộc phải nhúng dữ liệu vào một script block, dùng serializer được thiết kế và kiểm thử riêng cho ngữ cảnh HTML-script, có xử lý các ký tự có thể kết thúc phần tử script. Không tự ghép `JSON.stringify()` với một số phép thay thế tùy ý rồi coi đó là encoder tổng quát. Cũng không dùng `eval`, `Function()` hoặc `setTimeout(string)` để biến dữ liệu thành mã thực thi.

## 7. URL: encode từng thành phần và kiểm tra đích đến

URL có nhiều thành phần: scheme, host, path, query và fragment. Mỗi thành phần có quy tắc riêng. Khi tạo query parameter, hãy dùng API URL thay vì nối chuỗi hoặc encode toàn bộ URL bằng một hàm không phân biệt thành phần:

```js
const target = new URL("/search", window.location.origin);
target.searchParams.set("q", userSearchTerm);
searchLink.href = target.toString();
```

API `URLSearchParams` encode giá trị query parameter theo quy tắc phù hợp. Với path segment do người dùng cung cấp, encode segment riêng và tránh để dấu phân cách do dữ liệu tạo thêm segment. Không encode cả URL như một chuỗi duy nhất vì điều đó có thể phá hỏng scheme, host hoặc dấu phân cách hợp lệ.

Encoding không phải kiểm tra chính sách điều hướng. Nếu ứng dụng nhận URL đích từ người dùng, hãy parse URL thành cấu trúc và kiểm tra scheme, hostname hoặc origin theo allowlist. Ví dụ, một URL hợp lệ về cú pháp vẫn có thể dùng scheme không được phép hoặc điều hướng ra ngoài miền tin cậy. Với liên kết trong HTML, sau khi tạo và kiểm tra URL, template engine vẫn phải encode giá trị khi đặt vào thuộc tính `href`.

Ví dụ kiểm tra URL trước khi dùng:

```js
function allowedExternalLink(input) {
  if (typeof input !== "string" || input.length > 2048) {
    throw new Error("URL không hợp lệ");
  }

  const url = new URL(input);
  const allowedHosts = new Set(["docs.example.com", "support.example.com"]);

  if (url.protocol !== "https:" || !allowedHosts.has(url.hostname)) {
    throw new Error("URL đích không được phép");
  }

  return url;
}
```

Đoạn mã chỉ minh họa allowlist host và HTTPS; ứng dụng cần quyết định có cho phép port, credentials, subdomain hoặc redirect trung gian hay không. Không dùng kiểm tra chuỗi như `startsWith("https://trusted.example")` để xác thực hostname vì chuỗi có thể chứa hostname khác ở phần sau.

## 8. JSON: serialize dữ liệu, không tự nối chuỗi

Khi trả API JSON, dùng serializer của framework hoặc thư viện chuẩn. Không tự tạo JSON bằng cách nối chuỗi vì dấu nháy, dấu gạch chéo ngược, ký tự điều khiển và Unicode có quy tắc escape riêng:

```js
res
  .status(200)
  .type("application/json")
  .json({
    displayName: profile.displayName,
    description: profile.description
  });
```

Serializer JSON chuyển object thành cú pháp JSON hợp lệ. Đặt `Content-Type: application/json; charset=utf-8` phù hợp với response và không phục vụ JSON dưới dạng `text/html`. Client nên parse bằng `response.json()` hoặc JSON parser tương ứng, sau đó hiển thị các trường chuỗi bằng API phù hợp như `textContent`.

JSON serialization không phải output encoding phổ quát. Một giá trị JSON hợp lệ vẫn có thể trở thành XSS nếu client lấy một trường rồi gán vào `innerHTML`. Tính an toàn phụ thuộc cả cách serialize ở server lẫn cách sử dụng giá trị ở client.

Không trả toàn bộ object ORM hoặc bản ghi nội bộ. Tạo DTO/response schema chỉ gồm trường được phép; kiểm tra quyền xem từng trường và loại bỏ token, mật khẩu, khóa nội bộ, dữ liệu cá nhân hoặc thông tin vận hành không cần thiết. Đây là kiểm soát giảm thiểu rò rỉ dữ liệu qua API, bổ sung cho serialization.

## 9. Ngữ cảnh lồng nhau: encode từng lớp theo đúng thứ tự

Một số sink có nhiều parser lồng nhau. URL trong thuộc tính HTML là ví dụ phổ biến:

1. Xây dựng URL bằng API URL.
2. Encode query hoặc path component bằng API tương ứng.
3. Kiểm tra scheme và đích đến theo allowlist.
4. Đưa URL vào thuộc tính `href` cố định qua template engine auto-escape hoặc DOM API phù hợp.

Tương tự, JSON được nhúng trong HTML script cần serializer dành cho context HTML-script. Chỉ serialize JSON không giải quyết parser HTML bên ngoài. Nếu có thể, chuyển dữ liệu qua endpoint JSON riêng để tránh context lồng nhau.

Không đảo thứ tự một cách tùy tiện và không encode lặp nhiều lần. Một encoder cho lớp ngoài có thể biến ký tự của lớp trong thành dạng khác, nhưng không thay thế encoder chuyên dụng cho lớp trong. Hãy dùng API tạo cấu trúc thay vì tự nối chuỗi lồng nhau.

## 10. CSS, SVG và các vị trí không nên nhận dữ liệu động

CSS có thể chứa URL, chuỗi, selector và giá trị có ý nghĩa đặc biệt. Không ghép dữ liệu không tin cậy vào `<style>`, thuộc tính `style`, selector hoặc tên thuộc tính CSS. Nếu cần thay đổi giao diện theo dữ liệu, dùng một tập giá trị đã kiểm tra và gán thuộc tính DOM cụ thể, ví dụ chọn một class cố định trong allowlist.

SVG có thể chứa cấu trúc XML, liên kết và các tính năng có hành vi chủ động tùy môi trường. Không coi SVG do người dùng tải lên là hình ảnh vô hại chỉ vì phần mở rộng. Phân tích bằng thư viện phù hợp, áp dụng chính sách upload và phân phối tệp; cân nhắc rasterize hoặc phục vụ từ origin tách biệt. Không đưa chuỗi SVG không tin cậy vào `innerHTML`.

Với event handler, script URL, `srcdoc`, CSS hoặc các sink có thể thực thi, lựa chọn tốt nhất là không đặt dữ liệu không tin cậy vào đó. Encoding chỉ nên được dùng khi có encoder được thiết kế cho đúng ngữ cảnh và yêu cầu đó thật sự cần thiết.

## 11. Các lỗi thường gặp

| Lỗi | Vì sao không an toàn hoặc không đúng | Cách xử lý |
|---|---|---|
| Dùng HTML escape cho JavaScript hoặc URL | Mỗi parser có quy tắc cú pháp khác nhau | Chọn encoder/API theo context cụ thể |
| Ghép chuỗi vào `innerHTML` | Trình duyệt parse dữ liệu thành markup | Dùng `textContent` hoặc template auto-escape |
| Tắt auto-escaping cho tiện | Dữ liệu có thể tạo thẻ hoặc thuộc tính mới | Giữ auto-escape; chỉ dùng sanitizer khi cần rich text |
| Encode khi lưu database | Giá trị có thể được dùng trong nhiều context, gây double-encode | Lưu dữ liệu gốc đã validation; encode tại sink |
| Encode URL nhưng không kiểm tra scheme/host | URL vẫn có thể trỏ tới đích không được phép | Parse và allowlist scheme/origin/host |
| Dùng `JSON.stringify()` rồi chèn tùy ý vào `<script>` | Parser HTML có quy tắc kết thúc script riêng | Ưu tiên API JSON; nếu bắt buộc nhúng, dùng serializer cho HTML-script |
| Cho JSON API được hiển thị bằng HTML parser | Client có thể dùng sai context | Đặt Content-Type đúng; parse JSON rồi render bằng API text |
| Encode hai lần | Người dùng nhìn thấy entity hoặc dữ liệu bị biến dạng | Chỉ encode đúng một lần tại sink tương ứng |
| Cho rằng encoding thay thế validation hoặc authorization | Encoding không xác định dữ liệu có hợp lệ hay người dùng có quyền không | Kết hợp validation, authorization và encoding |

## 12. Kiểm thử output encoding

Kiểm thử cần xác nhận dữ liệu vẫn hiển thị đúng như nội dung ban đầu và không làm thay đổi cấu trúc tài liệu. Dùng bộ dữ liệu thử chứa ký tự có ý nghĩa cú pháp, Unicode, dấu nháy, dấu phân cách, ký tự điều khiển và chuỗi giống markup. Kiểm thử ở mọi sink thực tế, không chỉ ở một trang mẫu.

Các trường hợp nên có:

- HTML text: chuỗi có `<`, `>`, `&`, dấu nháy và markup giống thẻ được hiển thị nguyên nghĩa, không tạo node ngoài dự kiến.
- HTML attribute: dấu nháy không thể thoát khỏi giá trị thuộc tính; tên thuộc tính luôn cố định; không có event handler được tạo từ dữ liệu.
- JavaScript: dữ liệu đến qua API hoặc serializer được kiểm chứng; không thể thay đổi cấu trúc script hay tạo mã thực thi.
- URL: query/path component được encode đúng; scheme và host bị giới hạn theo chính sách; URL được đặt vào HTML attribute an toàn.
- JSON: response parse được, Content-Type chính xác, trường thừa hoặc bí mật không xuất hiện; client render chuỗi bằng API text.
- Rich text: sanitizer chỉ giữ thẻ, thuộc tính và scheme nằm trong allowlist; kết quả được render ở đúng HTML context.
- Double encoding: chuỗi hợp lệ không bị biến dạng hoặc hiển thị entity ngoài ý muốn.
- Regression: các sink được kiểm thử lại khi thay template engine, framework, sanitizer hoặc thư viện URL/JSON.

Có thể dùng kiểm thử DOM để so sánh số lượng và loại node trước/sau khi render, kiểm tra thuộc tính thực tế và xác nhận không có handler hoặc URL ngoài chính sách. Với server-side template, kiểm tra output HTML đã render trong test và xác nhận các biến được escape. Không chỉ dựa vào việc response chứa chuỗi `&lt;`; phải kiểm tra hành vi parse của trình duyệt ở đúng vị trí.

## 13. Checklist review

- [ ] Mỗi dữ liệu đầu ra có sink và context được xác định rõ.
- [ ] HTML text dùng `textContent` hoặc template auto-escape.
- [ ] HTML attribute dùng tên thuộc tính cố định, có quote và encoder đúng context.
- [ ] Dữ liệu không tin cậy không được ghép vào JavaScript, event handler, CSS hoặc `srcdoc`.
- [ ] JavaScript lấy dữ liệu qua API/JSON và thao tác DOM bằng API an toàn.
- [ ] URL được tạo bằng URL API, encode từng component và kiểm tra scheme/host/origin.
- [ ] JSON được serialize bằng thư viện chuẩn, có Content-Type đúng và response schema tối thiểu.
- [ ] Context lồng nhau được xử lý từng lớp bằng API chuyên dụng.
- [ ] Sanitization chỉ dùng cho rich HTML và kết quả không bị sửa chuỗi sau sanitize.
- [ ] Dữ liệu gốc không bị encode sẵn khi lưu trữ; encoding diễn ra sát sink.
- [ ] Không có double-encoding hoặc decode lại sau khi encode.
- [ ] Có kiểm thử cho mọi sink và mọi context quan trọng.

## Kết luận

Output encoding giúp giữ dữ liệu không tin cậy ở dạng text khi đi qua parser ở phía nhận. Điều kiện quan trọng là phải biết dữ liệu sẽ được đặt vào HTML text, HTML attribute, JavaScript, URL hay JSON và chọn API hoặc encoder tương ứng. Validation quyết định dữ liệu có phù hợp hợp đồng; canonicalization thống nhất cách biểu diễn; sanitization chỉ giữ cấu trúc được phép khi cần rich text; encoding bảo vệ tại sink. Hãy ưu tiên API tạo cấu trúc và text node, tránh ghép chuỗi mã nguồn, serialize JSON bằng thư viện chuẩn, kiểm tra URL theo chính sách và encode từng lớp trong context lồng nhau. Khi encoding được thực hiện đúng nơi, đúng một lần và đúng parser, dữ liệu có thể được hiển thị hoặc truyền đi mà không biến thành cú pháp ngoài ý muốn.
