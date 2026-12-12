# Tin rằng input validation loại bỏ nhu cầu output encoding

Bài học thuộc module **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**, trong chương **Anti-pattern**. Nội dung phân tích một sai lầm phổ biến: cho rằng dữ liệu đã qua input validation thì có thể đưa thẳng vào HTML, JavaScript, URL, CSS hoặc DOM mà không cần output encoding. Validation và output encoding giải quyết hai vấn đề khác nhau. Validation kiểm tra dữ liệu có đáp ứng hợp đồng đầu vào và quy tắc nghiệp vụ hay không; output encoding bảo đảm dữ liệu được biểu diễn an toàn trong ngữ cảnh hiển thị, thay vì trở thành cú pháp hoặc mã thực thi.

Một chuỗi hợp lệ trong nghiệp vụ vẫn có thể chứa ký tự đặc biệt. Tên hiển thị, tiêu đề, mô tả, địa chỉ, nội dung tìm kiếm hoặc tên tệp có thể chứa dấu nháy, dấu ngoặc nhọn, dấu gạch chéo hay ký tự Unicode. Những giá trị đó không nhất thiết là input sai, nhưng có thể làm thay đổi cấu trúc HTML hoặc JavaScript nếu được ghép vào output không an toàn. Vì vậy, phải giữ validation ở đầu vào và áp dụng encoding theo ngữ cảnh tại điểm xuất dữ liệu.

## 1. Anti-pattern: validate một lần rồi tin dữ liệu ở mọi nơi

Một luồng xử lý thường gặp:

1. API nhận một chuỗi từ người dùng.
2. Validator kiểm tra độ dài, định dạng hoặc danh sách ký tự.
3. Ứng dụng lưu chuỗi vào database.
4. Một trang HTML lấy chuỗi đó để hiển thị.
5. Developer cho rằng chuỗi đã hợp lệ nên nối trực tiếp vào HTML.

Bước 5 là sai. Validation có thể chứng minh chuỗi đáp ứng một số quy tắc nghiệp vụ, nhưng không chứng minh chuỗi an toàn khi được đặt vào mọi ngữ cảnh output.

Ví dụ một tên hiển thị như **An & Bình** có thể hoàn toàn hợp lệ. Khi đưa vào HTML text node, dấu ampersand phải được encode để browser hiển thị đúng ký tự. Nếu đưa cùng chuỗi vào một JavaScript string, quy tắc escaping lại khác. Nếu đưa vào URL query parameter, cần encode từng URL component. Không có một phép validation chung hoặc một hàm encode chung phù hợp cho mọi vị trí.

Hãy xem validation và output encoding là hai checkpoint độc lập trong data flow:

- Input validation: dữ liệu có đúng kiểu, cấu trúc, miền giá trị và quy tắc nghiệp vụ không?
- Output encoding: dữ liệu có được biểu diễn an toàn trong ngữ cảnh đích không?
- Authorization: principal có quyền xem hoặc thực hiện hành động trên tài nguyên không?
- Sanitization: nếu cho phép một tập con nội dung chủ động, phần nguy hiểm đã được loại bỏ theo policy chưa?

Không bỏ bất kỳ checkpoint nào chỉ vì checkpoint khác đã chạy.

## 2. Validation không phải là một biện pháp chống XSS đầy đủ

Input validation thường kiểm tra:

- Kiểu dữ liệu và schema.
- Độ dài tối thiểu/tối đa.
- Miền số hoặc enum.
- Định dạng email, ngày, mã định danh.
- Tập giá trị được phép theo nghiệp vụ.
- Quan hệ giữa các field.
- Giới hạn số phần tử, độ sâu và kích thước.

Những kiểm tra này rất quan trọng để ngăn dữ liệu sai, giảm bề mặt tấn công parser và bảo vệ invariant nghiệp vụ. Nhưng chúng không xác định cách browser parse một chuỗi khi chuỗi được đặt vào HTML, attribute, script, URL hay CSS.

Ví dụ, một field tên hiển thị có thể cho phép chữ cái, dấu cách, dấu nháy và dấu gạch nối. Dù đã kiểm tra thành công, giá trị vẫn phải được encode khi render. Một field mô tả có thể cho phép văn bản Unicode rộng; điều đó không làm nó an toàn để nối vào HTML.

Không nên mở rộng validation thành một blacklist ký tự kiểu “cấm mọi dấu ngoặc nhọn” chỉ để giảm XSS. Cách này làm hỏng dữ liệu hợp lệ, không giải quyết được mọi ngữ cảnh và dễ bị vượt qua bởi encoding hoặc parser behavior. Hãy validate theo nghiệp vụ, sau đó encode đúng tại sink.

## 3. Cùng một dữ liệu có nhiều ngữ cảnh output

Một giá trị có thể đi qua nhiều thành phần và được render ở nhiều nơi:

| Ngữ cảnh | Ví dụ vị trí | Kiểm soát phù hợp |
|---|---|---|
| HTML text | Nội dung giữa hai thẻ | HTML text encoding hoặc text binding an toàn. |
| HTML attribute | Giá trị thuộc tính trong thẻ | Attribute encoding và quote attribute; tránh attribute nguy hiểm. |
| URL component | Một query parameter hoặc path segment | URL component encoding; kiểm tra scheme/host khi tạo URL. |
| JavaScript | Dữ liệu bên trong script | Tránh inline data; dùng serializer đúng hoặc truyền dữ liệu qua DOM/API an toàn. |
| CSS | Giá trị trong style hoặc stylesheet | Tránh ghép dữ liệu tùy ý; dùng property/value allowlist và API phù hợp. |
| JSON | Response API | JSON serializer; khi nhúng vào HTML vẫn cần xử lý theo ngữ cảnh HTML. |
| Rich HTML | Nội dung người dùng được phép định dạng | HTML sanitizer theo allowlist, sau đó render theo policy. |

Một chuỗi đã encode cho HTML text không mặc nhiên an toàn trong JavaScript, URL hoặc CSS. Cũng không thể encode một lần lúc nhận request rồi lưu kết quả đã encode để dùng cho mọi nơi. Output context chỉ được biết khi ứng dụng quyết định nơi hiển thị.

## 4. Ví dụ lỗi: validation pass nhưng HTML vẫn bị phá cấu trúc

Giả sử ứng dụng chỉ kiểm tra tên hiển thị không rỗng và tối đa 80 ký tự:

~~~java
public record ProfileRequest(
    @NotBlank
    @Size(max = 80)
    String displayName
) {}
~~~

Validation này phù hợp với hợp đồng dữ liệu. Nhưng nếu trang được tạo bằng cách ghép chuỗi:

~~~java
String html = "<p>Xin chào " + profile.displayName() + "</p>";
~~~

thì dữ liệu có thể được browser parse như markup. Giới hạn độ dài không ngăn được ký tự có ý nghĩa cú pháp HTML. Thậm chí một payload rất ngắn có thể thay đổi DOM hoặc tạo phần tử chủ động.

Cách đúng là dùng template engine có auto-escaping và output binding an toàn:

~~~html
<p th:text="${profile.displayName}">Tên hiển thị</p>
~~~

Trong template thực tế, biểu thức Thymeleaf phải tham chiếu biến model theo cú pháp của framework. Thuộc tính th:text hiển thị giá trị như text và áp dụng escaping phù hợp. Không thay bằng th:utext cho dữ liệu không tin cậy, vì nó render nội dung như HTML thô. Nếu sản phẩm cần rich text, phải có sanitizer riêng với allowlist tag/attribute rõ ràng.

## 5. HTML text context và attribute context

HTML parser phân biệt text node với attribute. Mỗi vị trí có quy tắc cú pháp khác nhau.

HTML text:

~~~html
<p>Xin chào USER_VALUE</p>
~~~

Attribute:

~~~html
<input value="USER_VALUE">
~~~

Với text node, encoder cần encode các ký tự có ý nghĩa như ampersand và dấu ngoặc nhọn. Với attribute, ngoài encoding cần đặt giá trị trong quote và tránh đưa dữ liệu vào event handler, style, srcdoc hoặc thuộc tính có ngữ nghĩa thực thi.

Không tự tạo encoder bằng cách thay thủ công một vài ký tự. Dùng thư viện encoding theo context hoặc template engine đã được cấu hình đúng. Encoder phải tương ứng với parser context và được áp dụng tại điểm render.

Một thuộc tính title hoặc value được quote vẫn cần attribute encoding. Quote không biến chuỗi không tin cậy thành an toàn. Đặc biệt, không đưa dữ liệu vào thuộc tính event như onclick, onerror hoặc onload; những vị trí đó tạo ngữ cảnh JavaScript.

## 6. JavaScript context: tránh nhúng input trực tiếp vào script

Một lỗi thường gặp là ghép dữ liệu đã validate vào JavaScript inline:

~~~html
<script>
  const displayName = "USER_VALUE";
</script>
~~~

Nếu dữ liệu chứa dấu quote, dấu gạch chéo ngược hoặc ký tự kết thúc script, nó có thể phá vỡ cú pháp dự kiến. HTML parser xử lý thẻ script theo quy tắc riêng; chỉ escape JavaScript string chưa chắc bảo vệ được ranh giới HTML.

Ưu tiên không nhúng dữ liệu động vào inline script. Các lựa chọn an toàn hơn:

- Tải dữ liệu qua API trả JSON và parse bằng JSON parser.
- Gắn dữ liệu vào DOM bằng text node hoặc property an toàn.
- Dùng data attribute đã được template engine encode theo HTML attribute context, sau đó đọc bằng API DOM.
- Nếu bắt buộc phải nhúng JSON vào HTML, dùng serializer và cơ chế template chuyên dụng được thiết kế để bảo vệ cả ranh giới script/HTML; không tự ghép JSON string.

Ví dụ DOM:

~~~javascript
const nameNode = document.querySelector("#profile-name");
nameNode.textContent = profile.displayName;
~~~

textContent tạo text node, không parse chuỗi thành HTML. innerHTML có hành vi parse markup nên không phù hợp cho dữ liệu text không tin cậy.

## 7. URL context: encode component và kiểm tra đích đến

URL có cấu trúc gồm scheme, authority, path, query và fragment. Khi dữ liệu người dùng trở thành một phần của URL, cần encode đúng thành phần chứ không encode toàn bộ URL một cách mù quáng.

Ví dụ tạo query parameter trong Java:

~~~java
String query = URLEncoder.encode(searchTerm, StandardCharsets.UTF_8);
URI uri = URI.create("https://search.example.test/results?q=" + query);
~~~

Ví dụ minh họa query component. Với path segment, fragment hoặc URI phức tạp, dùng API chuyên biệt để build từng thành phần. URLEncoder trong Java mô tả form encoding cho query-style data; không dùng nó như một encoder phổ quát cho mọi URL context.

Encoding không xác minh URL có an toàn để điều hướng hay không. Nếu người dùng cung cấp URL đích, cần parse và kiểm tra scheme, hostname, port và policy redirect. Ví dụ, javascript: có thể là scheme nguy hiểm trong một số sink; URL hợp lệ về cú pháp không đồng nghĩa được phép điều hướng.

Khi đặt URL vào HTML attribute như href, có hai lớp: kiểm tra URL/scheme theo policy và attribute encode khi render. Chỉ URL encode query component là chưa đủ để đặt toàn bộ URL vào HTML.

## 8. CSS context: không ghép chuỗi vào style

Dữ liệu không tin cậy có thể bị đưa vào thuộc tính style, thẻ style hoặc stylesheet động. CSS có cú pháp riêng, có URL function và có các cách ảnh hưởng giao diện.

Không làm:

~~~html
<div style="color: USER_VALUE">Nội dung</div>
~~~

Ngay cả khi chuỗi được giới hạn độ dài hoặc chỉ cho phép một tập ký tự rộng, việc ghép CSS tùy ý vẫn khó kiểm soát. Nếu ứng dụng cho phép người dùng chọn màu, dùng enum hoặc allowlist mã màu theo format được định nghĩa; gán qua property API hoặc template binding an toàn.

Ví dụ:

~~~javascript
const allowedColors = new Set(["navy", "teal", "gray"]);
const color = allowedColors.has(userChoice) ? userChoice : "gray";
element.style.color = color;
~~~

Đây là validation theo miền giá trị CSS cụ thể. Với các property khác, cần policy tương ứng. Không cho user cung cấp cả đoạn CSS tùy ý trừ khi có sanitizer chuyên dụng và môi trường cô lập.

## 9. JSON serialization không thay thế HTML encoding

API thường trả JSON:

~~~java
return ResponseEntity.ok(profileResponse);
~~~

Spring/Jackson serialize object theo JSON, xử lý dấu quote, dấu gạch chéo và các ký tự điều khiển theo cú pháp JSON. Đây là điều cần thiết để client parse dữ liệu đúng.

Nhưng nếu frontend nhận JSON rồi đưa một field vào innerHTML, JSON serialization không bảo vệ sink HTML. Dữ liệu vẫn là chuỗi và có thể trở thành markup khi được DOM parser diễn giải.

Ví dụ:

~~~javascript
const response = await fetch("/api/profile");
const profile = await response.json();

document.querySelector("#profile-name").textContent =
  profile.displayName;
~~~

Cách này dùng JSON parser cho response và text sink cho DOM. Nếu thay textContent bằng innerHTML, ứng dụng đã đổi ngữ cảnh và cần một thiết kế khác; không thể dựa vào việc API trả application/json để khẳng định an toàn.

JSON encoding bảo vệ cú pháp JSON. HTML encoding bảo vệ ngữ cảnh HTML. DOM safe sink tránh parse chuỗi thành markup. Ba điều này không thể thay thế lẫn nhau.

## 10. Encoding tại sink, không encode sớm khi nhận input

Không nên lưu giá trị đã HTML-encode vào database rồi dùng nó ở mọi nơi. Dữ liệu đó có thể cần xuất hiện trong JSON, email, CSV, HTML text, attribute hoặc URL. Encoding sớm khiến dữ liệu bị biến đổi theo một context chưa biết và có thể tạo double encoding.

Ví dụ, người dùng nhập **A & B**. Nếu encode HTML trước khi lưu, database có thể giữ **A &amp; B**. Khi hiển thị trong text context, template engine lại encode ampersand, browser có thể hiện chuỗi entity thay vì nội dung dự kiến. Khi trả JSON, giá trị cũng không còn là dữ liệu gốc.

Quy tắc:

1. Validate input theo schema và nghiệp vụ.
2. Lưu dữ liệu chuẩn hóa theo canonical data model nếu cần.
3. Khi xuất ra một sink, xác định context cụ thể.
4. Encode hoặc dùng safe API đúng với context đó.
5. Tránh decode/encode nhiều vòng và không tin dữ liệu chỉ vì nó đã được encode ở một nơi khác.

Canonicalization và output encoding có mục đích khác nhau. Canonicalization đưa biểu diễn dữ liệu về dạng chuẩn để so sánh/kiểm tra; output encoding biểu diễn dữ liệu an toàn cho parser đích. Không dùng một bước thay cho bước còn lại.

## 11. Không có một hàm escape dùng được cho mọi ngữ cảnh

Các tên hàm như escape, sanitize, encode hoặc safeString thường quá chung chung. Một hàm escape HTML không thể dùng thay URL component encoder hoặc JavaScript encoder.

Ví dụ sai về thiết kế:

~~~java
String safe = escape(userInput);
html.append("<a href=\"" + safe + "\">Open</a>");
script.append("const value = '" + safe + "';");
~~~

Không biết escape đang encode theo context nào, và cùng một output lại được dùng cho hai parser khác nhau. Đây là dấu hiệu của abstraction không an toàn.

Đặt tên API theo ngữ cảnh và mục đích, hoặc tốt hơn dùng template engine/DOM API tự xử lý binding:

- HTML text output.
- HTML attribute output.
- URL query/path component.
- JavaScript data serialization.
- CSS property allowlist.
- JSON serialization.
- Rich HTML sanitization.

Không tạo một wrapper chung trả về kiểu SafeString nếu kiểu đó không ghi rõ safe cho context nào. Nếu framework có safe type, hiểu rõ trust boundary và cách nó được sử dụng.

## 12. Sanitization khác validation và output encoding

Sanitization thường áp dụng khi sản phẩm muốn chấp nhận một tập con nội dung chủ động, ví dụ rich text có in đậm, liên kết hoặc danh sách. Sanitizer parse HTML theo mô hình DOM/tokenizer và loại bỏ tag, attribute, scheme hoặc cấu trúc không nằm trong allowlist.

Phân biệt:

| Biện pháp | Mục tiêu | Ví dụ |
|---|---|---|
| Validation | Chấp nhận dữ liệu đáp ứng schema/nghiệp vụ | Email có format phù hợp, tên không vượt giới hạn. |
| Canonicalization | Chuẩn hóa biểu diễn trước so sánh hoặc policy check | Chuẩn hóa Unicode theo form đã chọn. |
| Sanitization | Giữ một tập con cấu trúc được phép | Chỉ cho phép p, strong, em, a và attribute an toàn. |
| Output encoding | Ngăn dữ liệu trở thành cú pháp ở parser context | Encode chuỗi trước khi render vào HTML text. |

Nếu field chỉ là plain text, không cần sanitizer HTML; dùng text sink và output encoding. Nếu field được phép chứa rich HTML, cần sanitizer đã được duy trì, cấu hình allowlist rõ ràng, sau đó vẫn phải render trong đúng context.

Không dùng regex để xóa các chuỗi trông giống tag. HTML có parser state, entity, attribute và namespace phức tạp; regex đơn giản không thay thế HTML sanitizer.

## 13. Rich HTML: sanitize theo allowlist và giữ context

Một sản phẩm như trình soạn thảo bài viết có thể cần cho phép một số định dạng HTML. Trong trường hợp này, output encoding toàn bộ nội dung sẽ hiển thị markup dưới dạng chữ và làm mất định dạng. Nhưng render HTML thô cũng nguy hiểm.

Thiết kế đúng:

1. Parse nội dung bằng HTML sanitizer phù hợp.
2. Allowlist tag cần thiết, ví dụ p, strong, em, ul, ol, li, blockquote.
3. Allowlist attribute tối thiểu, ví dụ href đã kiểm tra.
4. Chặn event handler, style tùy ý, script, iframe, object, embed và URL scheme không được phép.
5. Xử lý URL trong attribute bằng policy riêng.
6. Cập nhật sanitizer và test khi thay đổi phiên bản.
7. Không cho nội dung đã sanitize đi vào JavaScript, CSS hoặc attribute khác như thể nó safe ở mọi nơi.

HTML sanitizer trả về một representation được phép render như HTML theo policy đã chọn. Nó không biến nội dung thành an toàn cho mọi parser context.

## 14. Template engine: auto-escaping có giới hạn theo context

Template engine hiện đại thường có cơ chế auto-escaping cho một số vị trí, nhưng developer cần hiểu engine và cú pháp đang dùng.

Ví dụ Thymeleaf:

~~~html
<p th:text="${profile.displayName}">Tên</p>
~~~

Trong template thực tế, biểu thức Thymeleaf phải tham chiếu biến model theo cú pháp của framework. Thuộc tính th:text hiển thị giá trị như text. Ngược lại, th:utext render HTML không escape. Không sử dụng cho nội dung người dùng nếu chưa đi qua HTML sanitizer được cấu hình đúng.

Một số template engine phân biệt HTML, JavaScript và CSS template mode. Auto-escaping trong HTML text mode không có nghĩa biến được encode đúng khi chèn vào inline script hoặc style. Kiểm tra tài liệu engine, template mode, context và phiên bản. Tránh tắt escaping toàn cục hoặc dùng cú pháp raw/unescaped chỉ để giải quyết vấn đề hiển thị.

Không xây dựng template bằng nối chuỗi ngoài engine rồi giả định auto-escaping vẫn áp dụng.

## 15. React và DOM: chọn sink an toàn

Framework frontend thường cung cấp API mặc định render string dưới dạng text. Ví dụ React:

~~~jsx
function ProfileName({ name }) {
  return <p>{name}</p>;
}
~~~

JSX text interpolation được React render như text, nên string không tự trở thành HTML. Tuy nhiên, các API chủ động render raw HTML như dangerouslySetInnerHTML cần sanitizer và policy riêng.

Trong DOM thuần, ưu tiên:

~~~javascript
element.textContent = untrustedValue;
input.value = untrustedValue;
element.setAttribute("title", untrustedValue);
~~~

Với attribute, vẫn cần kiểm tra tên attribute và tránh các sink nguy hiểm như event handler hoặc srcdoc. Không dùng setAttribute với tên thuộc tính tùy ý do người dùng điều khiển.

Tránh:

~~~javascript
element.innerHTML = untrustedValue;
document.write(untrustedValue);
eval(untrustedValue);
new Function(untrustedValue);
~~~

Các API này có thể parse hoặc thực thi nội dung. Nếu cần chèn rich HTML, dùng sanitizer và API được thiết kế để nhận sanitized fragment; không chuyển raw string trực tiếp vào sink.

## 16. Output encoding không thay thế authorization

Một trang có thể encode hoàn hảo nhưng vẫn trả dữ liệu sai người. Output encoding ngăn dữ liệu làm thay đổi cú pháp hoặc thực thi mã; authorization quyết định principal có được xem dữ liệu hay không.

Ví dụ API trả hồ sơ của user khác:

- JSON serializer encode response hợp lệ.
- Frontend hiển thị bằng textContent.
- Không có XSS từ chuỗi hiển thị.
- Nhưng nếu server không kiểm tra quyền truy cập profile, dữ liệu vẫn bị lộ.

Do đó, trước khi tạo response cần kiểm tra quyền trên resource. Sau đó, serialize và encode đúng ngữ cảnh. Không coi “đã encode” là bằng chứng dữ liệu được phép tiết lộ.

## 17. Output encoding không thay thế input validation

Chiều ngược lại cũng đúng. Output encoding không kiểm tra dữ liệu có hợp lệ theo nghiệp vụ hay không. Một chuỗi có thể được HTML-encode an toàn nhưng vẫn chứa email sai, số tiền âm, ID ngoài miền hoặc tên tệp không hợp lệ.

Ví dụ, nếu người dùng gửi một số tiền dưới dạng chuỗi, encode HTML không giúp bảo đảm số đó parse đúng, nằm trong range hoặc không gây lỗi nghiệp vụ. Hãy validate kiểu và miền giá trị ở đầu vào, rồi encode khi hiển thị.

Không bỏ validation với lý do template engine đã escape. Auto-escaping chỉ xử lý cách render; nó không thực thi schema, authorization hoặc business invariant.

## 18. Stored XSS: dữ liệu hợp lệ hôm nay có thể nguy hiểm ở sink khác

Stored XSS xảy ra khi dữ liệu được lưu rồi hiển thị cho người dùng sau đó. Validation thường diễn ra lúc ghi dữ liệu, nhưng dữ liệu có thể được render ở nhiều trang và nhiều context khác nhau.

Ví dụ:

- Tên hiển thị được lưu và xuất trong HTML text.
- Mô tả được xuất vào trang quản trị.
- Nội dung tìm kiếm được nhúng vào một script analytics.
- Tên tệp được đưa vào title hoặc link download.
- Một field được xuất sang email HTML hoặc dashboard.

Cùng một field có thể được dùng bởi nhiều sink khác nhau. Nếu chỉ encode tại thời điểm ghi, không thể bảo đảm mọi consumer đều dùng cùng context. Lưu dữ liệu chuẩn; mỗi consumer encode tại điểm output.

Khi thay đổi frontend/template, rà soát mọi vị trí sử dụng field. Một dữ liệu vốn chỉ hiển thị text có thể được tái sử dụng trong attribute hoặc JavaScript sau này.

## 19. Double encoding và decode không đúng thứ tự

Encode hai lần có thể làm dữ liệu hiển thị sai. Decode một giá trị đã encode có thể đưa ký tự cú pháp trở lại trước khi render. Cả hai đều thường xuất hiện khi ứng dụng không quản lý rõ trạng thái dữ liệu.

Ví dụ:

- Input được HTML encode khi nhận.
- Template engine tự động encode lần nữa.
- UI hiển thị entity literal thay vì ký tự dự kiến.
- Developer thêm bước decode để sửa hiển thị.
- Dữ liệu sau decode lại được render vào sink mà không encode.

Tránh mô hình encode/decode luân phiên. Lưu dữ liệu nghiệp vụ ở dạng chuẩn, xác định sink và để đúng encoder xử lý một lần ở output. Nếu dữ liệu đến từ hệ thống cũ đã lưu encoded, cần migration/normalization có kiểm soát thay vì decode mù quáng ở mọi request.

Không tin marker hoặc tên biến như safeHtml, escapedValue, cleanInput nếu không biết ai tạo và context nào được bảo đảm.

## 20. Encoding phải đi sau mọi biến đổi dữ liệu

Nếu ứng dụng format, concatenate, truncate hoặc transform một giá trị sau khi encode, thao tác đó có thể làm mất bảo đảm.

Ví dụ không an toàn:

1. Encode chuỗi cho HTML.
2. Nối thêm fragment do người dùng cung cấp.
3. Đưa kết quả vào HTML mà không encode lại phần mới.

Hoặc:

1. Encode query component.
2. Decode.
3. Ghép vào URL.
4. Đặt URL vào HTML attribute mà không attribute-encode.

Quy tắc là thực hiện validation, canonicalization và business transformation trước; cuối cùng, ngay tại sink, encode hoặc dùng safe API cho context. Nếu một bước xử lý sau output encoding làm thay đổi nội dung, cần xem lại toàn bộ bảo đảm.

## 21. Canonicalization và validation không đảm bảo an toàn output

Canonicalization có thể chuẩn hóa Unicode, percent-encoding, path separator hoặc dạng biểu diễn khác để so sánh policy nhất quán. Nó giúp tránh kiểm tra một representation rồi xử lý representation khác.

Tuy nhiên, sau canonicalization, dữ liệu vẫn có thể chứa ký tự đặc biệt có ý nghĩa trong HTML/JavaScript/URL. Canonicalization không encode dữ liệu cho parser đích.

Ví dụ tên người có dấu, ký tự kết hợp Unicode hoặc ký tự ampersand có thể là dữ liệu hợp lệ sau normalization. Khi render trong HTML text, vẫn cần HTML encoding. Khi tạo URL, vẫn cần URL component encoding và URL policy.

Thứ tự tổng quát:

1. Giải mã đúng một lần theo giao thức.
2. Canonicalize nếu nghiệp vụ/security policy yêu cầu.
3. Validate schema và quy tắc nghiệp vụ.
4. Lưu/biến đổi dữ liệu chuẩn.
5. Authorize trước khi tiết lộ hoặc thao tác resource.
6. Encode hoặc dùng safe sink theo context output.

## 22. Ví dụ Java end-to-end: validate khi nhận, encode khi render

DTO đầu vào:

~~~java
public record CreateCommentRequest(
    @NotBlank
    @Size(max = 2000)
    String body
) {}
~~~

Controller nhận JSON và lưu dữ liệu nghiệp vụ:

~~~java
@PostMapping(
    value = "/api/comments",
    consumes = MediaType.APPLICATION_JSON_VALUE,
    produces = MediaType.APPLICATION_JSON_VALUE
)
CommentResponse create(@Valid @RequestBody CreateCommentRequest request) {
    Comment saved = commentService.create(request.body());
    return CommentResponse.from(saved);
}
~~~

Khi render bằng template:

~~~html
<article>
  <p th:text="${comment.body}">Nội dung</p>
</article>
~~~

Validation giới hạn nội dung theo hợp đồng; template hiển thị như text và escape theo HTML context. Nếu cùng comment được trả qua JSON, dùng serializer chuẩn. Nếu frontend hiển thị JSON, dùng text sink. Nếu sản phẩm muốn cho phép rich text, chuyển qua HTML sanitizer theo allowlist và tách field rich HTML khỏi plain text.

Không encode body trong controller trước khi lưu. Controller không biết dữ liệu đó sẽ được xuất ra bao nhiêu sink và context nào trong tương lai.

## 23. Kiểm thử theo context, không chỉ kiểm thử validator

Một test xác nhận validator từ chối input sai không chứng minh output encoding đúng. Cần test cả đường đi từ dữ liệu được chấp nhận đến sink thực tế.

| Test | Dữ liệu/điều kiện | Kết quả mong đợi |
|---|---|---|
| Input hợp lệ có ký tự đặc biệt | Tên chứa ampersand hoặc dấu nháy | Được chấp nhận theo nghiệp vụ và hiển thị như text. |
| HTML text sink | Chuỗi có ký tự markup | Browser tạo text node, không tạo phần tử ngoài ý muốn. |
| HTML attribute | Chuỗi có quote/control | Attribute giữ nguyên giá trị an toàn, không thoát khỏi quote. |
| JavaScript data | Chuỗi có quote, backslash hoặc ký tự kết thúc script | Không phá cú pháp hoặc tạo script thực thi. |
| URL component | Query value có dấu cách, ampersand, Unicode | Component được encode; URL scheme/host vẫn theo policy. |
| CSS value | Giá trị không nằm trong enum | Bị từ chối hoặc dùng fallback an toàn. |
| JSON response | Chuỗi chứa quote và control character | JSON parse đúng; frontend dùng safe sink. |
| Rich HTML | Tag/attribute không allowlist | Sanitizer loại bỏ; cấu trúc được phép vẫn hoạt động. |
| Stored data | Dữ liệu lưu rồi hiển thị ở nhiều trang | Mỗi sink áp dụng encoding phù hợp. |
| Double encoding | Giá trị đã lưu ở dạng canonical | Không encode/decode lặp làm sai hiển thị. |
| Template raw output | Field không tin cậy vào raw/unescaped template syntax | Bị cấm hoặc sanitizer bắt buộc. |

Dùng test browser integration để quan sát DOM sau render. Assert rằng giá trị hiển thị dưới dạng text và không tạo node, event handler hoặc navigation ngoài ý muốn. Không chỉ so sánh HTML source string; browser parser có thể xử lý markup theo cách khác với kiểm tra chuỗi đơn giản.

## 24. Kiểm thử an toàn với marker và sink

Dùng các marker tổng hợp để kiểm tra từng context. Ví dụ:

~~~text
HTML marker: <tag-marker>
Quote marker: " ' &
URL marker: ?a=1&b=2
Unicode marker: é / é
Script boundary marker: </script>
Control marker: tab and newline
~~~

Không dùng payload production hoặc dữ liệu cá nhân trong test. Với mỗi marker, kiểm tra:

- Validator có chấp nhận/từ chối theo đúng business contract.
- Template engine hoặc DOM API tạo output đúng context.
- Không xuất hiện element, attribute, script hoặc navigation ngoài dự kiến.
- JSON parser vẫn đọc đúng dữ liệu.
- URL builder giữ đúng component và không cho phép scheme/host ngoài policy.
- Sanitizer chỉ giữ cấu trúc được allowlist.
- Không có double encoding hoặc decode sau encode.

Test cả dữ liệu đã lưu từ trước, vì stored XSS thường xuất hiện khi dữ liệu đi qua một consumer mới chứ không phải ngay lúc nhập.

## 25. Những sai lầm thường gặp

- **Tin rằng validation loại bỏ XSS:** validation không biết dữ liệu sẽ được đặt vào parser context nào.
- **Chặn ký tự đặc biệt trên mọi field:** làm hỏng dữ liệu hợp lệ và không thay thế output encoding.
- **Dùng một hàm escape cho HTML, JavaScript và URL:** mỗi context có quy tắc riêng.
- **HTML encode lúc nhận request rồi lưu database:** tạo dữ liệu phụ thuộc context và nguy cơ double encoding.
- **Dùng JSON serialization để bảo vệ HTML sink:** JSON parser và HTML parser có quy tắc khác nhau.
- **Đưa string đã validate vào innerHTML:** browser vẫn parse string thành markup.
- **Dùng template raw/unescaped output cho plain text:** có thể biến dữ liệu thành HTML.
- **Dùng regex làm HTML sanitizer:** không xử lý đầy đủ cấu trúc và parser behavior.
- **URL encode toàn bộ URL:** có thể làm hỏng cấu trúc và không kiểm tra scheme/host.
- **Cho user cung cấp CSS tùy ý:** tạo parser context phức tạp và bề mặt tấn công lớn.
- **Cho rằng stored data đáng tin vì đã validate lúc ghi:** dữ liệu có thể đi vào sink khác hoặc policy thay đổi.
- **Decode dữ liệu đã encode để sửa hiển thị:** có thể đưa cú pháp nguy hiểm trở lại.
- **Chỉ test validator:** bỏ qua output rendering thực tế trong browser.

## 26. Checklist triển khai

- [ ] Input validation được giữ để kiểm tra schema, miền giá trị và business rules.
- [ ] Không coi validation là output encoding hoặc sanitizer.
- [ ] Xác định context cho từng sink: HTML text, attribute, URL, JavaScript, CSS, JSON hoặc rich HTML.
- [ ] Ưu tiên template engine auto-escaping và safe DOM APIs.
- [ ] Không đưa dữ liệu không tin cậy vào innerHTML, document.write, eval hoặc inline event handler.
- [ ] HTML attribute được quote và encode; không cho input điều khiển tên attribute.
- [ ] URL component được encode riêng; scheme/host được validate theo policy.
- [ ] JavaScript không nhận raw string qua inline script; dùng JSON/API và safe DOM binding.
- [ ] CSS value dùng enum/allowlist hoặc API có kiểm soát.
- [ ] JSON dùng serializer chuẩn; frontend vẫn phải chọn safe sink.
- [ ] Rich HTML dùng sanitizer duy trì được, allowlist tag/attribute/scheme.
- [ ] Canonicalization và business transformation diễn ra trước output encoding.
- [ ] Encode tại sink, không encode sớm để lưu database.
- [ ] Không decode sau encode hoặc tái sử dụng encoded value ở context khác.
- [ ] Authorization được kiểm tra độc lập trước khi tiết lộ dữ liệu.
- [ ] Có browser tests cho HTML, attribute, script, URL, CSS và stored data.
- [ ] Kiểm tra raw template output và mọi API có thể parse string thành code/markup.

## 27. Kết luận

Input validation và output encoding là hai lớp bổ sung, không thay thế nhau. Validation xác định dữ liệu có hợp lệ theo schema và nghiệp vụ; output encoding hoặc safe sink bảo đảm dữ liệu không trở thành cú pháp khi được browser diễn giải trong HTML, attribute, JavaScript, URL hoặc CSS. Hãy giữ dữ liệu ở dạng chuẩn, thực hiện canonicalization và validation trước, rồi encode tại đúng sink. Với rich HTML, dùng sanitizer theo allowlist; với DOM, ưu tiên textContent và API an toàn. Kiểm thử phải theo từng context và bao gồm cả dữ liệu đã lưu.
