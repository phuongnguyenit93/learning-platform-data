# Khác biệt giữa render text và render trusted HTML

Template engine thường cung cấp nhiều cách đưa dữ liệu vào giao diện. Render text coi giá trị là nội dung văn bản; render trusted HTML cho phép trình duyệt phân tích một chuỗi thành markup và tạo các node HTML. Hai thao tác có mục đích và mức rủi ro khác nhau. Nếu dữ liệu không tin cậy được đưa vào đường render HTML đặc quyền, nội dung có thể tạo phần tử, thuộc tính hoặc hành vi mà ứng dụng không dự định, dẫn đến HTML injection và cross-site scripting (XSS).

Quy tắc cốt lõi là render text theo mặc định. Chỉ render HTML khi sản phẩm thực sự cần nội dung có cấu trúc, và khi đó phải có một quy trình tạo trusted HTML rõ ràng bằng nội dung do ứng dụng kiểm soát hoặc sanitizer HTML chuyên dụng với chính sách allowlist. Một cờ như safe, raw hoặc trusted thường chỉ tắt auto-escaping hoặc đánh dấu một giá trị đã được tin cậy; bản thân cờ đó không làm sạch nội dung.

Bài học này giải thích khác biệt giữa text và trusted HTML, cách template engine và DOM xử lý hai loại dữ liệu, cách thiết kế ranh giới tin cậy, những lỗi thường gặp và cách kiểm thử kết quả sau khi trình duyệt parse markup.

## 1. Render text và render HTML làm hai việc khác nhau

Giả sử người dùng nhập nội dung:

~~~text
Xin chào <strong>mọi người</strong>
~~~

Nếu ứng dụng render text, trình duyệt phải hiển thị nguyên chuỗi, bao gồm cả dấu ngoặc nhọn và tên tag. Phần tử strong không được tạo ra từ dữ liệu.

Nếu ứng dụng render HTML, trình duyệt phân tích chuỗi và tạo một phần tử strong. Chữ bên trong phần tử được hiển thị đậm. Cách thứ hai hữu ích cho nội dung rich text do người dùng soạn, nhưng mở ra khả năng dữ liệu tạo markup và thuộc tính.

| Hành vi | Render text | Render trusted HTML |
|---|---|---|
| Cách trình duyệt hiểu giá trị | Nội dung văn bản | Cú pháp HTML được parse |
| Thẻ nằm trong dữ liệu | Hiển thị như ký tự | Có thể tạo phần tử |
| Attribute trong dữ liệu | Hiển thị như ký tự | Có thể tạo attribute |
| XSS risk | Thấp hơn khi dùng đúng text sink | Cao hơn; cần kiểm soát nguồn và sanitizer |
| Ví dụ DOM API | textContent | innerHTML |
| Trường hợp phù hợp | Tên, tiêu đề, bình luận thuần văn bản | Nội dung rich text đã được kiểm soát |

Ví dụ dùng DOM API:

~~~javascript
const message = 'Xin chào <strong>mọi người</strong>';

document.querySelector("#plain").textContent = message;
document.querySelector("#rich").innerHTML = message;
~~~

Phần tử có id plain hiển thị nguyên văn các ký tự tag. Phần tử rich tạo node strong. Sự khác biệt này không phụ thuộc người nhập có ý định tốt hay xấu; nó xuất phát từ sink mà ứng dụng chọn.

Không dùng innerHTML chỉ để giữ dấu nháy, dấu nhỏ hơn hoặc định dạng hiển thị. Nếu cần xuống dòng, nhấn mạnh hoặc danh sách, hãy dùng text và cấu trúc component/template do ứng dụng tạo. Trusted HTML chỉ cần thiết khi nội dung thực sự phải chứa markup.

## 2. Auto-escaping của template engine

Nhiều template engine hỗ trợ auto-escaping để giá trị interpolation thông thường được encode trước khi đặt vào HTML. Khi dùng đúng chế độ, template có thể render dữ liệu không tin cậy như text mà không cho dữ liệu đó tạo tag hoặc attribute.

Ví dụ khái quát:

~~~html
<p class="comment">{{ comment }}</p>
~~~

Nếu auto-escaping được bật cho HTML template, một comment chứa dấu nhỏ hơn sẽ được biểu diễn thành character reference phù hợp. Sau khi browser parse, người dùng nhìn thấy nội dung ban đầu dưới dạng văn bản.

Tuy nhiên, cần xác minh các điều kiện:

- Auto-escaping có được bật cho đúng template và đúng file extension không?
- Template có dùng helper raw/safe/triple-brace để tắt escaping không?
- Giá trị có được đưa vào HTML text, attribute, URL, JavaScript hoặc CSS context không?
- Có macro, partial, component hoặc wrapper nào thay đổi loại giá trị không?
- Framework có phân biệt string thông thường với kiểu SafeString/Markup không?
- Giá trị có được nối với một đoạn HTML đã được tin cậy trước khi render không?

Auto-escaping thường dựa vào ngữ cảnh HTML mà template engine hỗ trợ. Không nên mặc định rằng cơ chế này hiểu đầy đủ mọi ngữ cảnh lồng nhau. HTML escaping không tự thay thế JavaScript encoding, CSS encoding, URL validation hoặc kiểm tra scheme.

### Một số cú pháp thường gặp

Các ví dụ sau minh họa quy ước phổ biến; phải kiểm tra phiên bản và cấu hình thực tế của framework:

| Công nghệ | Render text thông thường | Cách có thể đưa raw HTML vào |
|---|---|---|
| Jinja | Interpolation như {{ value }} khi autoescape bật | Filter safe |
| Django templates | Variable output được autoescape mặc định | Filter safe hoặc đánh dấu SafeString trong code |
| Handlebars | {{value}} escape HTML | Triple braces {{{value}}} không escape |
| React JSX | {value} trong text node được escape | dangerouslySetInnerHTML |
| Vue | Interpolation {{ value }} được render như text | v-html |
| Angular | Interpolation được xử lý an toàn theo context | Một số binding HTML có sanitizer và SafeHtml API |

Tên API và hành vi có thể thay đổi theo phiên bản. Không suy ra rằng một giá trị đã được kiểm soát chỉ vì nó mang kiểu SafeString, SafeHtml hoặc tên có chữ trusted. Cần biết ai tạo giá trị đó, dựa trên chính sách nào và sink nào được phép dùng nó.

## 3. Safe, raw và trusted không đồng nghĩa với sanitize

Một số template engine cho phép đánh dấu một chuỗi là an toàn hoặc tắt escaping. Ví dụ, filter safe trong Jinja, safe trong Django, triple braces trong Handlebars hoặc dangerouslySetInnerHTML trong React đều thay đổi cách dữ liệu đi vào DOM.

Những cơ chế đó thường có nghĩa: “ứng dụng chịu trách nhiệm rằng chuỗi này đã an toàn cho sink HTML”. Chúng không có nghĩa: “framework đã tự động loại bỏ mọi nội dung nguy hiểm”.

Ví dụ:

~~~html
<div>{{ userContent }}</div>
<div>{{ userContent | safe }}</div>
~~~

Dòng đầu thường render text khi autoescape được bật. Dòng thứ hai yêu cầu template tin rằng userContent là HTML an toàn. Nếu giá trị đến trực tiếp từ request, database cũ hoặc một dịch vụ bên ngoài mà chưa được sanitizer phù hợp, đánh dấu safe có thể biến dữ liệu không tin cậy thành markup hoạt động.

Cần tránh các anti-pattern:

- Gọi safe/raw trên mọi nội dung để sửa lỗi hiển thị entity.
- Đánh dấu chuỗi là trusted chỉ vì nó đã qua input validation.
- Dùng regex loại bỏ vài tag rồi đưa phần còn lại vào trusted HTML.
- Tin rằng dữ liệu từ database là an toàn chỉ vì đã được lưu từ lâu.
- Ghép HTML trusted với chuỗi không tin cậy rồi giữ nguyên nhãn trusted.
- Tái sử dụng HTML đã sanitize cho context khác hoặc policy khác mà không kiểm tra lại.

Validation kiểm tra dữ liệu có đáp ứng hợp đồng nghiệp vụ. Sanitization xử lý cấu trúc HTML theo một allowlist. Output encoding giữ dữ liệu ở dạng text khi xuất vào context. Trusted HTML là một quyết định tin cậy cho sink HTML cụ thể; nó cần nguồn gốc và quy trình rõ ràng.

## 4. Thiết kế nguồn gốc của trusted HTML

Trước khi cho phép render trusted HTML, cần xác định chính xác nguồn và cách tạo nội dung đó. Có thể chia thành ba nhóm:

| Nguồn nội dung | Ví dụ | Cách xử lý |
|---|---|---|
| Markup cố định do ứng dụng viết | Template, component hoặc đoạn HTML tĩnh trong source code | Review như code; không trộn dữ liệu không tin cậy vào chuỗi |
| Rich text do người dùng tạo | Bài viết, mô tả, bình luận có định dạng | Parse và sanitize theo allowlist trước khi dùng HTML sink |
| HTML từ dịch vụ hoặc nội dung import | CMS, webhook, file chuyển đổi, nội dung bên thứ ba | Coi là không tin cậy; kiểm tra nguồn, sanitize và áp dụng cùng policy |

Không xem database, cache, message queue hoặc API nội bộ là ranh giới tin cậy. Dữ liệu có thể đã được tạo bởi người dùng, import từ hệ thống khác hoặc ghi trước khi policy bảo mật hiện tại được áp dụng.

Một mô hình hữu ích là lưu riêng:

- **raw source:** nội dung gốc để chỉnh sửa hoặc kiểm toán, với quyền truy cập và thời hạn lưu phù hợp.
- **sanitized representation:** HTML đã qua sanitizer theo một policy/version cụ thể.
- **plain text representation:** nội dung text phục vụ tìm kiếm, preview hoặc notification.

Không bắt buộc phải lưu cả ba dạng. Nếu có lưu bản dẫn xuất, cần ghi nhận nguồn, thời điểm và phiên bản policy để có thể tái tạo khi sanitizer hoặc allowlist thay đổi. Không dùng raw source làm trusted HTML chỉ vì nó nằm cạnh sanitized representation.

## 5. Sanitization HTML bằng parser và allowlist

Khi sản phẩm cho phép người dùng nhập rich text, cần dùng HTML sanitizer được duy trì và thiết kế cho mục đích này. Sanitizer nên parse HTML thành cấu trúc, áp dụng allowlist phần tử, attribute và URL scheme, rồi serialize lại thành markup an toàn theo policy.

Một policy có thể cho phép một tập nhỏ như:

- Phần tử văn bản: p, br, strong, em.
- Danh sách: ul, ol, li.
- Liên kết: a với href đã kiểm tra.
- Một số heading hoặc blockquote nếu sản phẩm cần.

Policy thường loại bỏ:

- script, iframe, object, embed và các phần tử không cần thiết.
- Attribute event handler như onclick, onerror và onload.
- Attribute hoặc namespace có thể tạo nội dung chủ động ngoài policy.
- URL scheme không được phép như javascript:.
- CSS tùy ý hoặc style attribute nếu chưa có policy CSS riêng.
- Markup sai cấu trúc có thể tạo DOM khác với dự định.

Ví dụ pseudocode:

~~~javascript
const sanitizedHtml = sanitizer.sanitize(untrustedRichText, {
  allowedTags: ["p", "br", "strong", "em", "ul", "ol", "li", "a"],
  allowedAttributes: {
    a: ["href", "title"]
  },
  allowedSchemes: ["https", "http", "mailto"]
});
~~~

Tên option chỉ minh họa; API chính xác phụ thuộc thư viện. Cấu hình sanitizer phải được review và test với phiên bản thư viện cụ thể. Không tự xây sanitizer bằng regex vì HTML parser có quy tắc lồng nhau, entity, namespace, attribute và sửa chữa markup phức tạp.

Sanitizer không chỉ xóa tag script. XSS có thể xuất hiện qua event handler, URL scheme, SVG, MathML, CSS hoặc cấu trúc DOM bất thường. Chỉ cho phép những phần tử và thuộc tính sản phẩm thực sự cần.

## 6. Kiểm soát URL trong trusted HTML

Một liên kết có thể không chứa script tag nhưng vẫn dẫn tới một URL nguy hiểm nếu policy cho phép scheme không phù hợp. Ví dụ, một href có scheme thực thi script không an toàn chỉ vì nó nằm trong thẻ a.

Khi sanitizer cho phép liên kết:

- Chỉ chấp nhận scheme cần thiết, thường là https, http và mailto nếu sản phẩm yêu cầu.
- Xử lý URL tương đối theo base URL được kiểm soát.
- Từ chối URL có scheme không được phép, protocol-relative URL nếu policy không hỗ trợ, hoặc dạng mơ hồ mà parser không xử lý thống nhất.
- Không chỉ kiểm tra prefix bằng regex; parse bằng URL parser và kiểm tra protocol/host.
- Nếu mở liên kết trong tab mới, thêm chính sách rel phù hợp như noopener và noreferrer.
- Cân nhắc hiển thị cảnh báo hoặc xác nhận cho liên kết ngoài.

Một sanitizer tốt thường có kiểm soát URL tích hợp, nhưng cần xác minh cấu hình thực tế. Sau khi nội dung được sanitize, không nối thêm URL không tin cậy vào trusted HTML. Nếu cần link động, tạo node bằng DOM API hoặc dùng component/template có binding URL được kiểm tra riêng.

## 7. CSS, SVG và các ngữ cảnh lồng nhau

HTML có thể chứa style, SVG, MathML, iframe hoặc nội dung nhúng. Những phần này có grammar và bề mặt tấn công riêng. Cho phép chúng làm tăng đáng kể độ phức tạp của policy.

Nếu rich text không cần CSS, loại bỏ style attribute và style element. Nếu sản phẩm cần định dạng màu hoặc căn chỉnh, chỉ cho phép một tập thuộc tính và giá trị CSS được xác định; dùng sanitizer hiểu CSS thay vì tự lọc chuỗi.

Nếu không có yêu cầu sản phẩm rõ ràng, loại bỏ SVG, MathML, iframe, object và embed khỏi nội dung người dùng. Những định dạng này có thể có liên kết, namespace, thuộc tính hoặc khả năng tải nội dung ngoài. Nếu sản phẩm bắt buộc hỗ trợ, cần một policy riêng, kiểm thử chuyên sâu và thư viện sanitizer có hỗ trợ rõ cho chúng.

Không đưa dữ liệu không tin cậy vào:

- Attribute event handler.
- Nội dung script hoặc style.
- srcdoc.
- Template literal hoặc JavaScript string trong HTML.
- CSS URL hoặc biểu thức CSS.
- URL redirect chưa được kiểm tra.

Một chuỗi HTML đã sanitize vẫn chỉ được tin cậy cho HTML sink và policy tương ứng. Nó không phải JavaScript, CSS, URL hoặc SQL an toàn.

## 8. Ví dụ trong các framework

### Jinja

Khi autoescape được bật cho HTML template, interpolation thông thường hiển thị dữ liệu như text:

~~~jinja
<p>{{ comment }}</p>
~~~

Filter safe bỏ qua HTML escaping. Chỉ dùng nó cho markup do ứng dụng kiểm soát hoặc kết quả sanitizer:

~~~jinja
<div class="rich-content">{{ sanitized_html | safe }}</div>
~~~

Không truyền trực tiếp comment hoặc request parameter vào filter safe. Với template được render trong chế độ autoescape khác nhau, hãy kiểm tra cấu hình environment và file extension.

### Django

Django template autoescape biến mặc định thành HTML-safe representation. Filter safe hoặc mark_safe trong code có thể đánh dấu chuỗi không cần escape:

~~~django
<p>{{ comment }}</p>
<div>{{ sanitized_html|safe }}</div>
~~~

mark_safe không phải sanitizer. Chỉ dùng sau khi đã xác định nguồn và policy của HTML. Tránh gọi mark_safe trên dữ liệu người dùng hoặc chuỗi được ghép từ dữ liệu không tin cậy.

### Handlebars

Handlebars thường escape với hai dấu ngoặc nhọn:

~~~handlebars
<p>{{comment}}</p>
~~~

Triple braces xuất raw HTML:

~~~handlebars
<div>{{{sanitizedHtml}}}</div>
~~~

Giá trị triple braces phải được kiểm soát trước đó. Không dùng triple braces để sửa việc người dùng nhìn thấy entity trong text.

### React

JSX interpolation trong text node được React escape:

~~~jsx
function Comment({ comment }) {
  return <p>{comment}</p>;
}
~~~

React có API đặc biệt để đặt raw HTML:

~~~jsx
function RichContent({ sanitizedHtml }) {
  return (
    <div
      className="rich-content"
      dangerouslySetInnerHTML={{ __html: sanitizedHtml }}
    />
  );
}
~~~

Tên API thể hiện đây là một sink cần chú ý. Chỉ truyền HTML đã được sanitize theo policy của ứng dụng. Không dùng dangerouslySetInnerHTML với chuỗi từ request hoặc API bên ngoài chưa được xử lý.

### Vue

Interpolation thông thường render text:

~~~vue
<p>{{ comment }}</p>
~~~

v-html yêu cầu trình duyệt parse chuỗi thành HTML:

~~~vue
<div class="rich-content" v-html="sanitizedHtml"></div>
~~~

Không gán nội dung người dùng thẳng vào v-html. Dùng sanitizer và kiểm thử DOM kết quả.

### Angular

Interpolation thông thường được Angular xử lý như text. Các binding vào HTML context có cơ chế sanitization theo context của Angular, và một số API cho phép đánh dấu giá trị là trusted cho context cụ thể. Việc bypass security trust không tự sanitize dữ liệu; nó bỏ qua một lớp bảo vệ và đặt trách nhiệm lên ứng dụng.

Không gọi bypassSecurityTrustHtml cho dữ liệu người dùng chưa được sanitize. Ưu tiên để Angular xử lý giá trị bình thường; chỉ dùng trusted bypass khi có lý do cụ thể, policy rõ và review bảo mật.

## 9. Trusted Types và bảo vệ DOM sink

Trên trình duyệt hỗ trợ Trusted Types, ứng dụng có thể yêu cầu các DOM injection sink nhạy cảm nhận giá trị TrustedHTML thay vì string thông thường. Điều này giúp phát hiện hoặc ngăn một số đường gán chuỗi trực tiếp vào innerHTML và các sink tương tự.

Trusted Types không phải sanitizer. Một policy có thể tạo TrustedHTML từ kết quả sanitizer đã được kiểm soát. Nếu policy chỉ trả lại nguyên chuỗi đầu vào, nó không bổ sung bảo vệ.

Mô hình khái quát:

~~~javascript
const policy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return sanitizer.sanitize(input);
  }
});

target.innerHTML = policy.createHTML(untrustedHtml);
~~~

Ví dụ chỉ minh họa ranh giới policy; cần dùng API sanitizer và cấu hình thực tế đã được review. Tránh tạo policy mặc định cho phép mọi string hoặc có callback trả lại input nguyên trạng.

Có thể triển khai Trusted Types cùng Content Security Policy để tăng khả năng phát hiện sink nguy hiểm. Cần theo dõi các vi phạm ở môi trường thử nghiệm, xử lý các đường code cũ và rollout theo chính sách tương thích của ứng dụng. Đây là defense-in-depth; vẫn phải dùng text sink cho text và sanitizer cho rich HTML.

## 10. Double encoding và lỗi hiển thị

Khi một chuỗi đã HTML-encoded lại được render qua template engine autoescape, browser có thể hiển thị entity dưới dạng ký tự literal. Ví dụ, dữ liệu ban đầu có dấu nhỏ hơn được encode thành một character reference, sau đó ampersand của entity được encode lần nữa. Browser parse một lớp entity và hiển thị phần còn lại như text.

Không sửa lỗi bằng cách tắt autoescape toàn trang hoặc decode mọi dữ liệu trước khi render. Hãy xác định representation đang được lưu:

- Nếu field là plain text, lưu text và để template engine encode khi render.
- Nếu field là raw rich text, coi là không tin cậy và sanitize trước khi tạo trusted HTML.
- Nếu field là sanitized HTML, lưu metadata policy/version và chỉ render qua HTML sink đã định.
- Nếu field là HTML-encoded representation cũ, xác định nguồn và migration có kiểm soát trước khi chuyển về dạng chuẩn.

Không dùng một kiểu dữ liệu string chung cho plain text và trusted HTML nếu có thể tránh. Dùng type wrapper, DTO hoặc tên field thể hiện rõ representation, ví dụ plainComment và sanitizedHtml. Tên gọi không tự bảo vệ dữ liệu nhưng giúp reviewer phát hiện sai luồng.

## 11. Quản lý thay đổi sanitizer và dữ liệu đã lưu

Sanitizer và allowlist có thể thay đổi khi phát hiện bypass, cập nhật browser behavior hoặc thêm tính năng. Dữ liệu đã sanitize theo policy cũ có thể không còn đáp ứng policy mới.

Một quy trình vận hành nên:

1. Ghi nhận phiên bản sanitizer và policy được dùng cho bản HTML dẫn xuất.
2. Giữ nguồn gốc raw content nếu sản phẩm và chính sách lưu trữ cho phép.
3. Khi cập nhật policy, chạy lại sanitizer trên nguồn gốc thay vì sanitize lặp lại bản đã sanitize nếu có thể.
4. Kiểm thử bộ mẫu rich text trước khi rollout.
5. So sánh DOM được tạo trước/sau thay đổi để phát hiện nội dung hợp lệ bị mất hoặc markup nguy hiểm còn sót.
6. Có kế hoạch xử lý record cũ và rollback nếu migration làm hỏng nội dung.

Sanitize lặp có thể không idempotent với mọi cấu hình hoặc phiên bản. Không giả định chạy sanitizer thêm một lần luôn an toàn hoặc tạo cùng kết quả. Quản lý version và test regression giúp hiểu rõ tác động.

## 12. Kiểm thử text và trusted HTML

Kiểm thử cần xác nhận cả cách template render lẫn DOM cuối cùng.

| Trường hợp | Input | Kết quả mong đợi |
|---|---|---|
| Text cơ bản | <strong>Hi</strong> | Hiển thị nguyên văn; không tạo strong element |
| Text có quote và ampersand | A "quote" & B | Nội dung text giữ đúng giá trị |
| Rich HTML được phép | <p><strong>Hi</strong></p> | Chỉ tạo các element trong allowlist |
| Script element | Markup có script | Bị loại bỏ hoặc chuyển thành text theo policy |
| Event handler | Attribute onclick/onerror | Không tồn tại trong DOM kết quả |
| URL scheme | href dùng scheme không cho phép | href bị loại hoặc giá trị bị loại theo policy |
| CSS | style hoặc style element không được phép | Không còn style ngoài policy |
| SVG/iframe | Nội dung nhúng không được hỗ trợ | Bị loại bỏ |
| Malformed HTML | Tag lồng sai hoặc thiếu đóng | Sanitizer/parser tạo kết quả an toàn, ổn định |
| Entity literal | Text chứa character reference literal | Hiển thị đúng chuỗi literal theo hợp đồng |
| Double encoding | Plain text đi qua template nhiều lần | Không bị encode lặp |
| Client update | DOM cập nhật sau fetch | Dùng textContent hoặc sanitized HTML sink đã định |

### Kiểm thử text sink

~~~javascript
const input = '<strong>Hi</strong>';
target.textContent = input;

assert.equal(target.textContent, input);
assert.equal(target.querySelector("strong"), null);
~~~

Kết quả phải chứng minh chuỗi hiển thị như text và không tạo phần tử strong.

### Kiểm thử trusted HTML sau sanitize

~~~javascript
const sanitized = sanitizer.sanitize(untrustedRichText);
target.innerHTML = sanitized;

assert.equal(target.querySelector("script"), null);
assert.equal(target.querySelector("[onclick]"), null);
assert.equal(target.querySelector("iframe"), null);
~~~

Các assertion trên chỉ là ví dụ tối thiểu. Bộ test cần kiểm tra mọi tag, attribute, URL scheme, CSS và namespace mà policy có thể gặp. Nên kiểm tra DOM cuối cùng bằng browser engine được hỗ trợ, không chỉ so sánh chuỗi HTML do sanitizer trả về.

### Kiểm thử framework

Với từng template/component:

- Render một chuỗi chứa markup inert qua interpolation text.
- Xác nhận text node giữ đúng nội dung và không tạo element.
- Render rich HTML đã sanitize qua đúng sink được phép.
- Thử cùng payload qua raw/safe/triple-brace/directive đặc biệt và xác nhận chỉ luồng trusted HTML mới parse markup.
- Kiểm tra component lồng nhau, partial, macro và server-side rendering.
- Kiểm tra hydration hoặc cập nhật DOM phía client nếu ứng dụng dùng server rendering.

Không dùng duy nhất HTTP status hoặc snapshot source làm bằng chứng. XSS có thể xuất hiện sau khi browser parse hoặc sau khi client cập nhật DOM. Kiểm tra cấu trúc node, attribute và URL thực tế.

## 13. Xử lý lỗi, log và trải nghiệm người dùng

Khi sanitizer từ chối hoặc loại bỏ nội dung, ứng dụng cần quyết định rõ:

- Có chấp nhận phần nội dung còn lại sau khi sanitize không?
- Có thông báo cho người soạn biết định dạng nào không được hỗ trợ không?
- Có lưu bản gốc để người dùng chỉnh sửa lại không?
- Có ghi nhận lý do bị loại bỏ mà không lưu payload nhạy cảm không?

Không ghi toàn bộ HTML không tin cậy vào log. Nội dung có thể chứa thông tin cá nhân, token, ký tự điều khiển hoặc markup lớn. Ghi mã sự kiện, loại policy, phiên bản sanitizer, số node/attribute bị loại và correlation ID khi phù hợp. Giới hạn kích thước log và escape CR/LF.

Nếu sanitizer gặp lỗi, không chuyển sang render raw HTML như fallback. Có thể từ chối lưu, chỉ render plain text hoặc báo lỗi kiểm soát được tùy yêu cầu sản phẩm. Không tự động đánh dấu dữ liệu lỗi thành trusted để tránh làm gián đoạn giao diện.

## 14. Quy trình triển khai và checklist

Quy trình đề xuất:

1. Phân loại mỗi field là plain text, rich text hay HTML do ứng dụng tạo.
2. Dùng interpolation text hoặc textContent cho nội dung văn bản thông thường.
3. Xác định các nơi dùng safe/raw/triple braces/innerHTML/v-html/dangerouslySetInnerHTML hoặc trusted bypass.
4. Với rich text, định nghĩa allowlist element, attribute, URL scheme và policy CSS.
5. Sanitize bằng thư viện HTML sanitizer có parser, được duy trì và cấu hình rõ.
6. Quản lý nguồn gốc và version của sanitized representation.
7. Chỉ đưa trusted HTML vào HTML sink được chỉ định; không tái sử dụng nó trong JavaScript, CSS, URL hoặc SQL.
8. Bật auto-escaping mặc định và kiểm soát helper tắt escaping.
9. Cân nhắc Trusted Types và CSP như lớp phòng vệ bổ sung.
10. Kiểm thử DOM sau parse, các URL, event handler, CSS, SVG và nội dung lồng nhau.
11. Rà soát dữ liệu cũ khi sanitizer/policy thay đổi; có migration và rollback.
12. Log tối thiểu, không lưu raw payload không cần thiết và không fallback sang raw HTML khi sanitizer lỗi.

Checklist:

- [ ] Plain text được render bằng interpolation mặc định hoặc textContent.
- [ ] Auto-escaping được bật cho HTML template.
- [ ] Mọi safe/raw/triple-brace/innerHTML/v-html/dangerouslySetInnerHTML đều có lý do và chủ sở hữu rõ.
- [ ] Không coi cờ trusted là sanitizer.
- [ ] Rich text được parse và sanitize bằng thư viện chuyên dụng.
- [ ] Allowlist chỉ chứa tag và attribute sản phẩm thực sự cần.
- [ ] URL scheme và host được kiểm soát riêng.
- [ ] Event handler, script, CSS tùy ý, SVG và nội dung nhúng bị loại nếu không có yêu cầu đã review.
- [ ] Sanitized HTML chỉ dùng ở HTML sink đã định.
- [ ] Không nối chuỗi không tin cậy vào trusted HTML sau sanitize.
- [ ] Có kiểm soát version sanitizer và kế hoạch xử lý nội dung cũ.
- [ ] Trusted Types/CSP được cân nhắc như defense-in-depth.
- [ ] Test kiểm tra DOM thực tế, không chỉ chuỗi response hoặc status code.
- [ ] Sanitizer lỗi không dẫn đến fallback render raw HTML.
- [ ] Log được giới hạn, escape và giảm thiểu dữ liệu nhạy cảm.

Render text giữ dữ liệu ở dạng văn bản và nên là lựa chọn mặc định cho tên, tiêu đề, bình luận và nội dung thông thường. Render trusted HTML cho phép trình duyệt tạo cấu trúc từ chuỗi, nên chỉ phù hợp với markup do ứng dụng kiểm soát hoặc nội dung rich text đã được sanitize theo policy rõ ràng. Auto-escaping, sanitizer, trusted type và DOM assertions cùng tạo thành ranh giới tin cậy; một nhãn safe hoặc trusted đơn lẻ không thay thế được các kiểm soát đó.
