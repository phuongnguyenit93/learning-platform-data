# Auto-escaping theo template context

Bài học thuộc phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, trong chương **Template engine**. Phạm vi này thiết kế kiểm soát cho dữ liệu không tin cậy khi đi vào và đi ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Các kiểm soát giúp phòng chống injection và XSS, xử lý tệp nguy hiểm, đồng thời hạn chế rò rỉ dữ liệu qua log, API và shell.

Template engine giúp ứng dụng tạo HTML hoặc tài liệu đầu ra bằng cách kết hợp template với dữ liệu. Auto-escaping tự động encode một số ký tự có ý nghĩa cú pháp trước khi đưa giá trị vào output, nhờ đó dữ liệu được hiển thị như văn bản thay vì trở thành markup. Tuy nhiên, không phải template engine nào cũng phân tích đầy đủ mọi ngữ cảnh lồng nhau. Một số engine chỉ escape theo quy tắc HTML tổng quát; chúng không tự làm an toàn dữ liệu khi được đặt trong JavaScript, CSS, URL hoặc event-handler attribute.

**Auto-escaping chỉ có tác dụng khi engine biết đúng output context và áp dụng encoder phù hợp với context đó.** Cần hiểu template engine đang bảo vệ vị trí nào, khi nào cơ chế escape bị tắt và những sink nào vẫn cần kiểm soát riêng. Quy tắc an toàn là giữ auto-escaping bật cho HTML text và thuộc tính thông thường, tránh đưa dữ liệu vào ngữ cảnh có thể thực thi mã, dùng serializer/API chuyên dụng cho JavaScript, URL và JSON, và chỉ cho phép HTML đã được sanitizer khi sản phẩm thật sự cần rich text.

## 1. Auto-escaping hoạt động như thế nào?

Một template có thể chứa phần cấu trúc cố định và các biến lấy từ người dùng, database hoặc dịch vụ bên ngoài:

~~~html
<p>Xin chào, {{ displayName }}</p>
~~~

Khi auto-escaping HTML được bật, template engine chuyển các ký tự có ý nghĩa trong HTML thành dạng biểu diễn văn bản phù hợp trước khi tạo response. Ví dụ, dấu mở thẻ được encode để browser hiển thị nó như ký tự thay vì bắt đầu một phần tử HTML. Nhờ đó, dữ liệu không thể tự tạo thêm markup chỉ bằng cách chứa ký tự đặc biệt.

Quá trình khái quát:

1. Ứng dụng cung cấp template và các giá trị dữ liệu.
2. Template engine xác định vị trí biến trong template theo khả năng phân tích context của engine.
3. Encoder được chọn chuyển giá trị thành dạng phù hợp với output context được hỗ trợ.
4. Browser hoặc parser đích nhận output và diễn giải phần dữ liệu như dữ liệu.

Mức độ phân tích context khác nhau giữa các engine. Một engine có thể biết biến nằm trong HTML text hoặc attribute nhưng không phân tích được JavaScript expression, CSS grammar hay một context lồng phức tạp. Vì vậy, không nên hiểu auto-escaping là một lớp bảo vệ toàn diện cho mọi chỗ đặt biến trong template.

## 2. HTML text context

HTML text context là vị trí văn bản nằm giữa hai thẻ, chẳng hạn nội dung của paragraph, heading hoặc label. Đây là context phổ biến mà HTML auto-escaping thường hỗ trợ tốt.

~~~html
<p class="profile-name">{{ displayName }}</p>
<p>{{ comment }}</p>
~~~

Với auto-escaping bật, giá trị được render như text. Nếu ứng dụng tạo DOM ở phía client thay vì render template, dùng text API:

~~~js
nameElement.textContent = displayName;
commentElement.textContent = comment;
~~~

Không tắt escape chỉ để giữ nguyên ký tự do người dùng nhập. Nếu người dùng gửi chuỗi giống markup, thông thường sản phẩm nên hiển thị chính chuỗi đó. Dữ liệu cần rich formatting là một yêu cầu riêng và cần quy trình sanitize HTML riêng.

Một số template engine có cú pháp đánh dấu giá trị safe, raw hoặc unescaped. Không dùng các cú pháp này cho nội dung người dùng, nội dung lấy từ database chưa được kiểm soát hoặc dữ liệu từ API. Một giá trị chỉ nên được đánh dấu an toàn khi nó được tạo bởi code đáng tin cậy hoặc đã qua sanitizer phù hợp với đúng HTML context.

## 3. HTML attribute context

HTML attribute context là vị trí giá trị của thuộc tính trên một phần tử. Hãy dùng tên thuộc tính cố định, đặt giá trị trong dấu nháy và để template engine auto-escape:

~~~html
<input type="text" name="displayName" value="{{ displayName }}">
<span title="{{ helpText }}">Thông tin</span>
~~~

Không tạo tên thuộc tính từ dữ liệu và không ghép trực tiếp chuỗi markup. Thuộc tính không có dấu nháy làm việc kiểm soát ranh giới khó hơn và dễ phát sinh lỗi khi giá trị có khoảng trắng hoặc dấu phân cách. Dù engine có auto-escape, vẫn nên đặt giá trị trong dấu nháy và dùng thuộc tính HTML thông thường có ngữ nghĩa rõ ràng.

Không phải mọi attribute đều là nơi an toàn để đặt dữ liệu:

- Event-handler attribute như onclick, onerror hoặc onload chứa JavaScript và là dangerous context.
- style chứa CSS grammar, không chỉ là một chuỗi văn bản thông thường.
- srcdoc được parse như một tài liệu HTML riêng.
- href và src có ngữ nghĩa URL; HTML attribute escaping không xác thực scheme hoặc đích đến.

Auto-escaping HTML attribute chỉ bảo vệ cấu trúc attribute theo quy tắc mà engine hỗ trợ. Nó không tự xác thực URL, không làm JavaScript trong event handler thành dữ liệu và không kiểm tra CSS value. Tránh đặt dữ liệu không tin cậy vào event-handler attribute, style hoặc srcdoc. Dùng JavaScript event listener, CSS class cố định và API phù hợp cho URL.

## 4. URL trong HTML attribute là context lồng nhau

Một liên kết có thể chứa dữ liệu trong query parameter:

~~~html
<a href="/search?q={{ searchTerm }}">Tìm kiếm</a>
~~~

Đoạn template trên có hai lớp cần xem xét: query parameter thuộc URL context, còn toàn bộ URL nằm trong HTML attribute context. HTML auto-escaping không thay thế việc encode query parameter và cũng không kiểm tra URL đích. Cách an toàn hơn là tạo URL bằng thư viện URL, encode từng thành phần, kiểm tra chính sách đích và sau đó đưa URL vào attribute qua cơ chế HTML attribute escaping.

Ví dụ JavaScript tạo URL:

~~~js
const target = new URL("/search", window.location.origin);
target.searchParams.set("q", searchTerm);
searchLink.href = target.toString();
~~~

Nếu người dùng được phép cung cấp URL đầy đủ, parse URL và kiểm tra scheme, host hoặc origin theo allowlist trước khi gán. Không dựa vào HTML escaping để chặn URL có scheme không được phép hoặc open redirect. Không kiểm tra host bằng một phép so sánh prefix chuỗi; hãy đọc các thành phần đã parse của URL.

Trong server-side template, có thể truyền URL đã được tạo và kiểm tra như một giá trị vào attribute cố định. Vẫn giữ auto-escaping HTML bật để bảo vệ cú pháp attribute ở lớp ngoài.

## 5. JavaScript context: không dựa vào HTML auto-escaping

Đưa dữ liệu trực tiếp vào mã JavaScript nội tuyến là một lỗi thiết kế phổ biến:

~~~html
<script>
  const displayName = "{{ displayName }}";
</script>
~~~

HTML auto-escaping thông thường không phải JavaScript string encoding. Một chuỗi có thể làm thay đổi cú pháp JavaScript; đồng thời, phần tử script được parse theo quy tắc HTML trước khi nội dung được xử lý như JavaScript. Vì vậy, không giả định rằng biến đã được HTML-escape là an toàn khi đặt bên trong script.

Ưu tiên tải dữ liệu qua endpoint JSON và xử lý nó như giá trị:

~~~js
const response = await fetch("/api/profile");
if (!response.ok) {
  throw new Error("Không tải được hồ sơ");
}

const profile = await response.json();
nameElement.textContent = profile.displayName;
~~~

Nếu cần truyền một số giá trị nhỏ từ server sang client, cân nhắc data attribute cố định hoặc cơ chế state/bootstrap được framework hỗ trợ. Giá trị phải được serialize đúng định dạng và sau đó được đọc như dữ liệu; không dùng eval, Function hoặc ghép chuỗi để biến giá trị thành mã.

JSON.stringify() tạo JSON hợp lệ nhưng không tự động làm mọi cách nhúng JSON vào HTML script an toàn. Nếu JSON được đặt trong phần tử script, parser HTML vẫn có thể nhận diện chuỗi kết thúc phần tử script. Nếu kiến trúc bắt buộc nhúng JSON, dùng serializer được thiết kế riêng cho HTML-script context, có xử lý các ký tự có thể kết thúc phần tử; không tự nối JSON.stringify() vào template rồi coi là đủ. API JSON riêng thường đơn giản và dễ kiểm soát hơn.

## 6. CSS context: HTML auto-escaping không phải CSS encoding

Không đưa dữ liệu không tin cậy vào selector, property name hoặc property value bằng cách ghép chuỗi:

~~~html
<style>
  .profile-{{ userClass }} {
    color: {{ userColor }};
  }
</style>
~~~

Template engine có thể escape ký tự theo HTML, nhưng CSS parser có ngữ pháp riêng. HTML escaping không phải CSS identifier escaping hoặc CSS value validation. Ngay cả khi một giá trị được parser CSS chấp nhận, nó vẫn có thể vượt ngoài chính sách giao diện, chẳng hạn tham chiếu tài nguyên hoặc thay đổi layout.

Giữ stylesheet và selector structure cố định. Với lựa chọn giao diện, nhận một mã trong allowlist rồi ánh xạ sang class hoặc giá trị do ứng dụng định nghĩa:

~~~js
const classByTheme = new Map([
  ["ocean", "theme-ocean"],
  ["forest", "theme-forest"]
]);

const className = classByTheme.get(themeChoice);
if (className) {
  cardElement.classList.add(className);
}
~~~

Nếu cần CSSOM, giữ property name cố định và validate value theo kiểu/miền của property. CSS.escape() chỉ dành cho CSS identifier component trong selector; nó không phải encoder tổng quát cho CSS value, property name hoặc stylesheet.

## 7. JSON context và API response

Khi template engine tạo response JSON, không dùng HTML auto-escaping. Hãy serialize object bằng JSON serializer chuẩn và đặt Content-Type phù hợp:

~~~js
res
  .status(200)
  .type("application/json")
  .json({
    displayName: profile.displayName,
    description: profile.description
  });
~~~

JSON serializer đảm bảo cú pháp JSON hợp lệ và xử lý escape theo chuẩn. Nó không đảm bảo client sẽ sử dụng dữ liệu an toàn sau khi parse. Nếu client lấy một trường JSON rồi gán vào innerHTML, XSS vẫn có thể xảy ra. Client nên đưa chuỗi vào textContent hoặc framework binding có cơ chế text rendering an toàn.

Chỉ trả các trường API cần thiết. Không serialize toàn bộ object nội bộ nếu nó chứa token, mật khẩu, khóa, dữ liệu cá nhân hoặc thuộc tính mà người gọi không có quyền xem. Output encoding và serialization không thay thế authorization hoặc response schema.

## 8. Rich HTML: khi nào cần sanitizer?

Auto-escaping HTML biến markup thành text. Nếu sản phẩm cần cho phép người dùng định dạng nội dung, chẳng hạn chữ đậm, danh sách hoặc liên kết, có thể cần giữ một tập HTML được phép. Trong trường hợp này, dùng HTML sanitizer dựa trên parser với allowlist thẻ, thuộc tính và URL scheme.

Ví dụ dùng DOMPurify:

~~~js
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});

contentElement.innerHTML = cleanHtml;
~~~

Ví dụ giả định DOMPurify đã được cài đặt, cập nhật và cấu hình đúng. Cần kiểm tra chính sách URL cho href và chỉ đưa kết quả vào HTML context mà sanitizer hỗ trợ. Không đánh dấu chuỗi gốc là safe hoặc raw để né auto-escaping. Không sửa chuỗi sau khi sanitize bằng cách nối thêm markup hoặc thuộc tính, vì thao tác đó có thể tạo lại cấu trúc nguy hiểm.

Nếu chỉ cần hiển thị văn bản, dùng auto-escaping hoặc textContent. Sanitizer là công cụ dành cho rich HTML, không phải bộ escape đa ngữ cảnh cho JavaScript, CSS, URL, SQL hoặc shell.

## 9. Cấu hình auto-escaping trong template engine

Auto-escaping phải được bật một cách tường minh và nhất quán. Cần kiểm tra cấu hình toàn cục, cách chọn template theo phần mở rộng, template được tạo từ chuỗi, template fragment, email template và các đường render đặc biệt. Một số engine chỉ bật auto-escaping cho một số loại template hoặc phần mở rộng; template được tải bằng API khác có thể có cấu hình khác.

Một số cú pháp phổ biến minh họa việc escape và cách bypass:

| Engine / hệ template | Cách render thường dùng | Cách cần đặc biệt rà soát |
|---|---|---|
| Jinja | {{ value }} khi autoescape được bật | Filter safe, đối tượng Markup và cấu hình autoescape theo tên template |
| Django Template | {{ value }} trong chế độ autoescape mặc định của template | Filter safe, tag autoescape off và nội dung được đánh dấu safe |
| Handlebars | {{value}} escape HTML | {{{value}}} hoặc helper trả HTML không escape |
| Thymeleaf | th:text hiển thị text có escape | th:utext chèn nội dung không escape |
| ASP.NET Razor | Expression thông thường được HTML-encode | Html.Raw() hoặc API trả HTML đã đánh dấu an toàn |

Đây là các ví dụ khái quát; hành vi chính xác phụ thuộc phiên bản, cấu hình và loại template. Hãy đọc tài liệu của engine đang dùng và kiểm thử output đã render. Không suy ra rằng cú pháp có dấu ngoặc kép hoặc cú pháp biến tương tự nhau sẽ có cùng chính sách auto-escaping.

Các nguyên tắc cấu hình:

- Bật auto-escaping HTML theo mặc định cho template HTML.
- Không tắt escape toàn cục để sửa một lỗi hiển thị cục bộ.
- Hạn chế API đánh dấu nội dung safe/raw/unescaped; chỉ dùng với nội dung do ứng dụng tạo hoặc kết quả sanitizer đúng context.
- Không compile template do người dùng cung cấp như template tin cậy. Template có thể chứa biểu thức, include, helper hoặc lệnh gọi tùy engine.
- Phân biệt template HTML, email, JavaScript, CSS, XML và JSON; mỗi định dạng cần serializer/encoder phù hợp.
- Kiểm tra các template fragment và template được render qua đường code khác để bảo đảm chúng không bỏ qua cấu hình mặc định.

## 10. Vì sao không nên encode khi lưu dữ liệu?

Một giá trị có thể được sử dụng ở nhiều output context: tên người dùng có thể xuất hiện trong HTML text, thuộc tính title, JSON API, email hoặc log. Nếu encode HTML trước khi lưu, dữ liệu đã bị gắn với một context cụ thể và có thể bị double-encode hoặc hiển thị sai khi dùng ở context khác.

Thông thường, hãy lưu giá trị gốc sau khi parse, canonicalize và validation theo hợp đồng dữ liệu. Khi render, chọn encoder phù hợp với sink. Nếu sản phẩm lưu một trường rich HTML đã sanitize, hãy ghi nhận rõ nó là nội dung HTML đã qua chính sách sanitizer nào và chỉ render ở HTML context được hỗ trợ; không coi nó là an toàn cho mọi nơi.

Không dùng một chuỗi “đã làm sạch” chung cho HTML, JavaScript, URL, SQL và shell. Mỗi sink cần kiểm soát riêng: parameterized query cho SQL, process API với argument tách biệt cho shell, URL API cho URL, JSON serializer cho JSON và output encoding theo context cho template.

## 11. Các lỗi thường gặp

| Lỗi | Vì sao không an toàn hoặc không đúng | Cách xử lý |
|---|---|---|
| Cho rằng auto-escaping HTML bảo vệ mọi context | JavaScript, CSS và URL có ngữ pháp riêng | Xác định sink và dùng API/encoder chuyên dụng |
| Tắt auto-escaping cho cả template | Mọi biến có thể trở thành markup | Giữ mặc định bật; xử lý riêng trường hợp rich HTML |
| Dùng safe/raw/unescaped cho dữ liệu người dùng | Bỏ qua encoder và đưa dữ liệu vào parser | Không bypass; dùng sanitizer HTML khi cần |
| Chèn biến vào event handler attribute | Giá trị được xử lý như JavaScript | Dùng addEventListener và function reference |
| Đặt biến trực tiếp trong script block | HTML escaping không phải JavaScript serialization | Dùng API JSON; nếu bắt buộc nhúng, dùng serializer HTML-script chuyên dụng |
| HTML-escape URL nhưng không kiểm tra scheme | Attribute an toàn về cú pháp vẫn có thể trỏ tới đích nguy hiểm | Parse URL và allowlist scheme/host/origin |
| Dùng template interpolation để tạo CSS | CSS grammar không được bảo vệ bởi HTML escape | CSSOM, property cố định, value allowlist |
| Tự nối JSON bằng chuỗi | Dễ sai quy tắc quote, backslash và ký tự điều khiển | JSON serializer chuẩn |
| Encode trước khi lưu | Giá trị bị gắn với context, dễ double-encode | Lưu dữ liệu gốc đã validation; encode tại sink |
| Chỉ test template mẫu | Fragment, email hoặc đường render khác có thể tắt escape | Kiểm thử mọi template và đường render thực tế |

## 12. Kiểm thử auto-escaping và template context

Kiểm thử cần tập trung vào HTML cuối cùng sau khi template engine render và cách browser parse output. Không chỉ kiểm tra template source hoặc xác nhận một cấu hình autoescape đã được bật.

Các trường hợp nên có:

- HTML text: ký tự đặc biệt được hiển thị như text và không tạo phần tử mới.
- HTML attribute: giá trị vẫn nằm trong thuộc tính có quote; không tạo thuộc tính hoặc event handler mới.
- URL attribute: URL được kiểm tra scheme/host và query component được encode đúng trước khi HTML attribute được render.
- Event handler: không có dữ liệu người dùng trong thuộc tính bắt đầu bằng on.
- JavaScript: dữ liệu được tải/parse như giá trị; không thay đổi cấu trúc script hoặc được thực thi như mã.
- CSS: không có dữ liệu không tin cậy trong selector, property name hoặc stylesheet string.
- JSON: response parse được, Content-Type đúng và client render chuỗi bằng text API.
- Rich HTML: sanitizer loại bỏ thẻ, thuộc tính và scheme không được phép.
- Bypass: mọi cú pháp safe/raw/unescaped được rà soát và chỉ nhận nội dung tin cậy đúng context.
- Regression: chạy lại khi thay engine, phiên bản, cấu hình autoescape, helper hoặc template loader.

Có thể xây dựng bộ test theo từng nguồn dữ liệu và sink. Ví dụ, lấy một giá trị thử có dấu phân cách HTML, dấu nháy, ký tự Unicode và chuỗi giống markup; render nó vào HTML text, attribute, URL, JSON và vị trí bị cấm. Xác nhận giá trị chỉ xuất hiện ở nơi được cho phép và không tạo thêm node, attribute, script, style hoặc request ngoài ý muốn.

## 13. Checklist review

- [ ] Auto-escaping được bật mặc định cho HTML template.
- [ ] Đã xác định engine, phiên bản, loader và cấu hình autoescape của từng loại template.
- [ ] HTML text và attribute thông thường dùng biến được escape; attribute có quote và tên cố định.
- [ ] Không đưa dữ liệu không tin cậy vào event handler, script, CSS hoặc srcdoc.
- [ ] URL được tạo bằng API, kiểm tra scheme/host/origin và sau đó escape ở HTML attribute context.
- [ ] JSON dùng serializer chuẩn và Content-Type phù hợp.
- [ ] Rich HTML chỉ được render sau sanitizer dựa trên parser với allowlist.
- [ ] Các filter/tag/API safe, raw, unescaped hoặc tương đương được kiểm soát.
- [ ] Template do người dùng cung cấp không được compile như template tin cậy.
- [ ] Dữ liệu gốc được lưu sau validation; output encoding diễn ra tại sink.
- [ ] API, email, fragment, trang lỗi và các đường render phụ được kiểm thử.
- [ ] Test kiểm tra DOM/browser thực tế, không chỉ chuỗi response.

## Kết luận

Auto-escaping là lớp bảo vệ quan trọng khi template engine render dữ liệu không tin cậy, nhưng hiệu quả phụ thuộc vào output context mà engine thực sự hỗ trợ. HTML text và thuộc tính thông thường có thể được bảo vệ bằng auto-escaping HTML; URL vẫn cần parse và kiểm tra chính sách, JavaScript cần serialization/API riêng, JSON cần JSON serializer, CSS cần CSSOM và validation theo property, còn rich HTML cần sanitizer. Không bypass escape bằng safe/raw/unescaped cho dữ liệu không tin cậy, không đặt dữ liệu vào event handler hoặc script inline và không encode sẵn khi lưu. Hãy xác định source và sink, giữ mặc định auto-escaping bật, dùng API chuyên dụng theo context và kiểm thử HTML cuối cùng trong browser.
