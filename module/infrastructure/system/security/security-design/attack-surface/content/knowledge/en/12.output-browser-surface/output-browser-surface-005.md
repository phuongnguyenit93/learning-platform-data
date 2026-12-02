# Template rendering

Template rendering là quá trình kết hợp mẫu giao diện với dữ liệu để tạo HTML, email, tài liệu hoặc nội dung hiển thị cho người dùng. Trong ứng dụng web, template có thể được render trên server, trong trình duyệt hoặc ở cả hai phía. Dữ liệu đưa vào template thường đến từ người dùng, API, database, CMS, đối tác hoặc hệ thống nội bộ; do đó, cách template xử lý dữ liệu quyết định nội dung nào được trình duyệt diễn giải thành văn bản, thuộc tính, URL, mã JavaScript hay HTML có thể hoạt động.

Trong quản lý output và browser attack surface, template rendering là một điểm chuyển đổi giữa dữ liệu và nội dung có thể được trình duyệt thực thi. Nếu dữ liệu không được encode theo đúng ngữ cảnh, ứng dụng có thể tạo ra Cross-Site Scripting (XSS). Nếu dữ liệu không tin cậy bị dùng làm chính source template, ứng dụng có thể gặp Server-Side Template Injection (SSTI), dẫn đến truy cập dữ liệu hoặc khả năng thực thi ngoài ý muốn tùy engine và cấu hình. Các lỗi khác có thể phát sinh khi template tải partial/include từ nguồn không tin cậy, hiển thị HTML giàu nội dung không được làm sạch, hoặc đưa trạng thái ứng dụng vào script một cách không an toàn.

Mục tiêu là kiểm kê các điểm render, xác định nguồn và mức tin cậy của template cùng dữ liệu, áp dụng output encoding theo ngữ cảnh, ngăn dữ liệu không tin cậy trở thành template source, kiểm soát HTML chủ động và bảo vệ các sink phía trình duyệt. Inventory cần liên kết template với route, owner, engine/version, dữ liệu đầu vào, kiểu đầu ra, cơ chế escape, sanitizer, chính sách browser và bằng chứng kiểm thử.

## 1. Template rendering là gì?

Template là một mẫu có cấu trúc chứa nội dung tĩnh cùng các vị trí được điền dữ liệu hoặc điều kiện khi render. Engine có thể thay biến, lặp qua danh sách, chọn nhánh điều kiện, gọi helper và đưa partial/component vào kết quả.

Ví dụ một template hiển thị tên người dùng:

```html
<p>Xin chào, {{ displayName }}</p>
```

Engine sẽ thay displayName bằng giá trị tương ứng. Nếu giá trị là dữ liệu do người dùng nhập, engine cần xuất nó như văn bản an toàn trong ngữ cảnh HTML. Khi template hoặc helper tắt escaping, giá trị có thể bị trình duyệt diễn giải thành markup thay vì văn bản.

Một luồng render thường gồm:

1. Nhận request hoặc sự kiện cần tạo nội dung.
2. Lấy dữ liệu từ session, database, API, CMS hoặc payload.
3. Chọn template và layout phù hợp.
4. Chuẩn hóa dữ liệu và tạo view model.
5. Render template bằng engine.
6. Gửi kết quả đến browser, email service, file storage hoặc downstream system.
7. Trình duyệt parse HTML, tạo DOM và có thể thực thi script hoặc tải tài nguyên.

Template rendering không chỉ áp dụng cho trang HTML. Email HTML, PDF được tạo từ HTML, trang quản trị, notification, báo cáo, trang preview, nội dung CMS và template dùng cho mobile web đều có thể tạo ra output cần được bảo vệ.

## 2. Template rendering nằm ở đâu trong attack surface?

Các điểm render có thể xuất hiện ở nhiều thành phần:

| Điểm render | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| Server-side page | Trang hồ sơ, tìm kiếm, đơn hàng | Reflected/stored XSS, template injection |
| Client-side component | React/Vue/Angular component | DOM XSS, unsafe HTML insertion, hydration issues |
| Email template | Email xác nhận, hóa đơn, reset password | HTML injection, link manipulation, data leakage |
| CMS/content platform | Bài viết, landing page, rich text | HTML không an toàn, quyền biên tập quá rộng |
| Admin dashboard | Log viewer, user notes, support ticket | Stored XSS trong ngữ cảnh đặc quyền |
| PDF/report renderer | HTML-to-PDF, export | Template injection, resource access, output leakage |
| Notification | Toast, activity feed, in-app message | Dữ liệu không tin cậy được render sai ngữ cảnh |
| Search/result snippet | Từ khóa, highlight, excerpt | Reflected XSS, unsafe highlighting |
| Preview/editor | Preview email, Markdown hoặc template | Nội dung preview và template source không được cách ly |
| Shared component/partial | Header, footer, modal, reusable widget | Một lỗi escape có thể ảnh hưởng nhiều route |

Một template có thể được dùng bởi nhiều route hoặc nhiều tenant. Khi đó, cần xác định nơi gọi, dữ liệu truyền vào và ngữ cảnh đầu ra của từng lần sử dụng; không thể kết luận một template an toàn chỉ vì một route đang dùng nó đúng cách.

## 3. Các mô hình render: server, client và hybrid

| Mô hình | Cách hoạt động | Điểm cần quản lý |
|---|---|---|
| Server-side rendering (SSR) | Server kết hợp template và dữ liệu để trả HTML | Contextual escaping, template source, dữ liệu được serialize vào HTML |
| Client-side rendering (CSR) | Browser nhận JavaScript và dữ liệu rồi tạo DOM | DOM sinks, framework binding, API response và unsafe HTML |
| Static site generation (SSG) | HTML được tạo trước khi deploy | Dữ liệu build-time, nội dung CMS và cache/CDN |
| Hydration | Client gắn hành vi JavaScript vào HTML đã render | Serialization, markup mismatch và script state |
| Incremental/dynamic rendering | Một phần trang được render theo request hoặc cache | Cache key, tenant isolation và dữ liệu cá nhân |
| Email/document rendering | Server render HTML hoặc markup cho hệ thống khác | Context đầu ra, URL, attachment và engine riêng |

Một ứng dụng có thể dùng SSR cho trang đầu, CSR cho tương tác, rồi dùng API để cập nhật một phần DOM. Mỗi bước có thể có cơ chế escape khác nhau. Dữ liệu đã được escape cho HTML server-side không nhất thiết an toàn khi được đưa vào JavaScript, CSS hoặc một thuộc tính URL ở client.

## 4. Ranh giới tin cậy giữa template và dữ liệu

Điểm quan trọng nhất là phân biệt template source với dữ liệu được truyền vào template.

- **Template source:** cấu trúc và logic render, thường được quản lý trong repository, package hoặc hệ thống CMS có quyền biên tập được kiểm soát.
- **Template data:** giá trị dùng để điền vào mẫu, có thể đến từ người dùng, đối tác, database hoặc API; cần được coi là không tin cậy cho đến khi được xác minh.
- **Trusted markup:** một phần HTML đã được tạo hoặc làm sạch bằng quy trình có kiểm soát và chỉ được dùng trong ngữ cảnh được chỉ định.
- **Rendered output:** chuỗi hoặc DOM sau khi engine kết hợp template với dữ liệu; cần được xử lý an toàn ở nơi nó được đưa vào browser hoặc hệ thống đích.

Không ghép dữ liệu do người dùng kiểm soát vào source template rồi biên dịch hoặc render như một mẫu mới. Hãy dùng template cố định và truyền dữ liệu qua context/parameter. Việc một chuỗi đến từ database không làm nó trở thành dữ liệu tin cậy; nội dung đã lưu có thể bắt nguồn từ người dùng hoặc tích hợp bên ngoài.

Ví dụ an toàn về mặt thiết kế:

```python
# Template do ứng dụng quản lý; display_name là dữ liệu.
return render_template("profile.html", display_name=user_input)
```

Thiết kế rủi ro là lấy user_input làm nội dung của template rồi chuyển nó cho hàm compile/render-string. Khi đó, ký hiệu điều khiển của template engine có thể được diễn giải như logic của mẫu. Đây là nguồn gốc phổ biến của SSTI.

## 5. Output encoding phải theo đúng ngữ cảnh

Escaping không phải một thao tác chung có thể dùng ở mọi nơi. Ký tự có ý nghĩa trong HTML text có thể có ý nghĩa khác trong thuộc tính, JavaScript, CSS hoặc URL. Cần dùng encoder phù hợp với đúng vị trí output.

| Ngữ cảnh | Cách xử lý phù hợp | Lưu ý |
|---|---|---|
| HTML text node | HTML entity encoding qua template autoescape | Dữ liệu hiển thị như văn bản |
| HTML attribute | Attribute encoding và luôn đặt giá trị trong dấu nháy | Không đưa dữ liệu vào tên thuộc tính hoặc event handler |
| URL trong href/src | Parse và allowlist scheme/host khi cần, encode từng URL component | HTML escaping đơn thuần không chặn scheme nguy hiểm |
| JavaScript | Tránh nội suy dữ liệu trực tiếp; serialize bằng JSON serializer an toàn | Không nối chuỗi vào code hoặc script source |
| CSS | Không đưa input tùy ý vào CSS; dùng giá trị/enum allowlist | CSS escaping phức tạp và không thay thế validation |
| JSON response | Dùng JSON serializer chuẩn và đúng content type | Không tự ghép JSON bằng chuỗi |
| HTML trong rich text | Sanitizer theo allowlist, sau đó chỉ render ở HTML context | Sanitization khác với encoding |
| SVG/XML | Dùng parser và sanitizer phù hợp với định dạng, hạn chế external references | SVG có thể chứa hành vi chủ động tùy ngữ cảnh |

### HTML text và attribute

Template engine có autoescape thường xử lý các ký tự đặc biệt khi dữ liệu được đặt trong text node hoặc thuộc tính HTML thông thường. Tuy vậy, thuộc tính phải được quote và không nên tạo tên thuộc tính động từ dữ liệu.

Ví dụ:

```html
<input value="{{ displayName }}">
```

Việc dùng thuộc tính có dấu nháy kết hợp autoescape giúp dữ liệu được xem như giá trị thuộc tính. Không dùng giá trị người dùng cho các thuộc tính sự kiện như onclick, onload hoặc các thuộc tính nhận JavaScript.

### URL context

Khi tạo liên kết, ngoài encoding cần xác minh scheme và đích đến theo nhu cầu. Nếu ứng dụng chỉ cần liên kết web, có thể chỉ chấp nhận https (và http trong môi trường được phép), hoặc route nội bộ do ứng dụng tạo. Không tin URL chỉ vì nó đã được HTML-escape; một URL có scheme không phù hợp vẫn có thể mang hành vi nguy hiểm trong browser.

Với redirect hoặc liên kết ngoài, dùng parser URL chuẩn, allowlist host khi nghiệp vụ yêu cầu và tạo URL từ route helper. Không kiểm tra URL bằng phép so sánh chuỗi con đơn giản.

### JavaScript context

Tránh đặt dữ liệu người dùng trực tiếp vào mã JavaScript inline. Nếu cần truyền trạng thái từ server sang client, serialize thành JSON bằng thư viện chuẩn và dùng cơ chế nhúng dữ liệu được framework hỗ trợ. Không tạo script bằng cách nối chuỗi, vì dấu nháy, dấu gạch chéo và các chuỗi đặc biệt có thể làm thay đổi cấu trúc code.

Ưu tiên đặt dữ liệu trong JSON response hoặc một phần tử dữ liệu có quy tắc serialize an toàn, rồi đọc nó bằng JavaScript. Không dùng HTML escaping như một cách thay thế cho JavaScript string encoding.

### CSS context

Không ghép dữ liệu tùy ý vào selector, property hoặc stylesheet. Nếu cần cho phép người dùng chọn màu, kích thước hoặc theme, map giá trị đầu vào qua tập giá trị cho phép và tạo style từ các token đã xác định. Việc HTML-escape không bảo vệ dữ liệu được đưa vào CSS.

## 6. Cross-Site Scripting trong template output

XSS xảy ra khi dữ liệu không tin cậy được đưa vào trang và trình duyệt diễn giải nó như nội dung chủ động thay vì dữ liệu thuần. Template rendering là một nguồn phổ biến vì nó chuyển dữ liệu server-side thành HTML.

Các dạng thường gặp:

- **Reflected XSS:** dữ liệu từ request được đưa vào response ngay trong cùng luồng xử lý, ví dụ từ khóa tìm kiếm hoặc thông báo lỗi.
- **Stored XSS:** dữ liệu được lưu rồi render cho người dùng khác, ví dụ bình luận, tên hiển thị, ticket hoặc nội dung CMS.
- **DOM-based XSS:** JavaScript phía client lấy dữ liệu từ nguồn như URL, fragment, postMessage hoặc API rồi đưa vào sink nguy hiểm.
- **Client-side template injection:** dữ liệu không tin cậy bị diễn giải như cú pháp template hoặc expression ở browser framework.

Stored XSS trong admin console hoặc support portal có thể đặc biệt nghiêm trọng vì người xem có quyền cao. Không chỉ kiểm tra trang public; cần rà soát dashboard, audit viewer, notification, email preview và màn hình nội bộ.

### Nguồn dữ liệu không tin cậy

Nguồn cần xem xét gồm query string, path parameter, form, header, cookie, API response, dữ liệu database có nguồn gốc người dùng, nội dung CMS, file import, tên file, metadata, log và message từ đối tác. Việc dữ liệu đã được lưu hoặc đã qua một service khác không tự động làm nó an toàn.

### Sink đầu ra

Các sink thường gặp gồm HTML response, thuộc tính DOM, innerHTML, outerHTML, insertAdjacentHTML, document.write, eval, dynamic script, URL navigation và CSS assignment. Hãy truy vết từ source đến sink và xác định encoder/sanitizer có phù hợp với context cuối cùng hay không.

## 7. Autoescaping và các trường hợp bị vô hiệu hóa

Autoescaping là cơ chế engine tự encode dữ liệu khi đưa vào một số ngữ cảnh output. Đây là lớp bảo vệ quan trọng, nhưng không thể coi là bảo đảm cho mọi vị trí.

Các tình huống có thể làm mất tác dụng:

- Template tắt autoescape ở toàn bộ hoặc một phần block.
- Dùng filter/helper như safe, raw, html_safe, mark_safe hoặc triple-brace để bỏ escaping.
- Dữ liệu được đánh dấu trusted trước khi đã được kiểm tra/sanitize đúng cách.
- Template đưa dữ liệu vào JavaScript, CSS hoặc URL context mà HTML encoder không phù hợp.
- Custom helper tự nối chuỗi HTML hoặc trả về raw markup.
- Một template dùng engine/configuration khác với phần còn lại của ứng dụng.
- Output được render lần hai ở một context mới nhưng không được encode lại đúng cách.

Không nên gọi autoescape hai lần hoặc encode thủ công theo cảm tính; double-encoding có thể làm hỏng nội dung mà vẫn không giải quyết được sai context. Hãy dùng API của framework cho từng output context và giữ quy tắc nhất quán.

## 8. Server-Side Template Injection (SSTI)

SSTI xảy ra khi dữ liệu không tin cậy được đưa vào vị trí mà template engine coi là source template hoặc biểu thức cần đánh giá. Khác với XSS, vốn thường xảy ra ở browser, SSTI có thể thực thi logic trong môi trường server-side template engine. Mức độ ảnh hưởng phụ thuộc engine, quyền tiến trình, sandbox, helper được expose và khả năng truy cập tài nguyên.

Các nguồn có thể tạo SSTI:

- Cho phép người dùng nhập hoặc sửa template email, invoice, notification hoặc report.
- Dùng dữ liệu CMS hoặc database làm source template.
- Ghép tên template, partial hoặc include path từ input mà không allowlist.
- Render chuỗi được gửi từ request bằng API compile/render-string.
- Cho phép plugin hoặc tenant tự định nghĩa template nhưng không cách ly.
- Dùng template preview trong admin tool với quyền server quá rộng.

Biện pháp:

- Giữ template source trong repository/package hoặc kho template được kiểm soát quyền và review.
- Truyền dữ liệu qua context parameter; không compile dữ liệu người dùng như source.
- Nếu nghiệp vụ thật sự cần custom template, dùng ngôn ngữ template giới hạn, sandbox phù hợp và quyền tối thiểu; không expose object, helper hoặc API nhạy cảm.
- Allowlist template ID, partial và include path; không dùng path tùy ý từ request.
- Tách tenant và quyền chỉnh sửa template.
- Chạy renderer với filesystem/network access tối thiểu và giới hạn CPU/memory/time.
- Log ai tạo, sửa, publish và render template.

Sandbox của template engine là lớp giảm thiểu, không phải ranh giới tin cậy tuyệt đối. Nếu custom template có thể gọi helper hoặc object mạnh, cần đánh giá capability được cấp và cô lập renderer.

## 9. HTML giàu nội dung và sanitization

Một số chức năng cần cho phép người dùng định dạng văn bản bằng rich text, Markdown hoặc HTML. Trong trường hợp đó, encode toàn bộ nội dung sẽ làm mất định dạng; nhưng render raw HTML sẽ tạo nguy cơ XSS.

Sanitization là quá trình phân tích markup và loại bỏ hoặc chuẩn hóa các phần tử, thuộc tính, URL hoặc cấu trúc không được phép theo policy. Một sanitizer cần được duy trì và cấu hình bằng allowlist phù hợp với sản phẩm.

Nguyên tắc:

- Ưu tiên lưu nội dung ở dạng Markdown hoặc structured document nếu không cần HTML tùy ý.
- Khi cần HTML, dùng sanitizer chuyên dụng, cập nhật thường xuyên và cấu hình allowlist.
- Chỉ cho phép element, attribute và URL scheme cần thiết.
- Loại bỏ event handler, script-capable content, dangerous URL và cấu trúc không cần thiết.
- Xử lý SVG, MathML, style và embedded content riêng; không mặc định sanitizer HTML cơ bản bảo vệ tất cả.
- Sanitize sau khi chuyển đổi Markdown sang HTML, trước khi render.
- Không sửa chuỗi HTML đã sanitize bằng thao tác nối chuỗi hoặc biến đổi không an toàn sau đó.
- Render kết quả đã sanitize chỉ trong HTML context dự kiến.
- Không dùng sanitizer để thay thế authorization hoặc kiểm tra quyền truy cập nội dung.

Ví dụ về quy trình:

```text
User input
   -> Markdown parser
   -> HTML sanitizer with allowlist
   -> Store sanitized representation or source plus policy version
   -> Render in HTML context
```

Nếu lưu cả source và bản sanitized, cần xác định bản nào được render và khi policy sanitizer thay đổi thì nội dung cũ có được xử lý lại hay không.

## 10. Client-side rendering và DOM sink

Trong CSR, JavaScript nhận dữ liệu từ URL, API hoặc storage rồi cập nhật DOM. Framework hiện đại thường escape text binding mặc định, nhưng các API chèn HTML thô hoặc dynamic code vẫn có thể tạo DOM XSS.

Ví dụ ưu tiên text sink:

```javascript
const message = apiResponse.message;
document.querySelector("#notice").textContent = message;
```

textContent đưa dữ liệu vào node dưới dạng văn bản. Nếu dùng innerHTML, browser sẽ parse chuỗi như markup:

```javascript
// Chỉ dùng khi nội dung HTML đã được sanitize theo policy phù hợp.
container.innerHTML = sanitizedHtml;
```

Các sink cần rà soát:

- innerHTML, outerHTML, insertAdjacentHTML và document.write.
- eval, Function hoặc timer API nhận chuỗi code.
- Dynamic script URL, module loader và script element.
- setAttribute với tên thuộc tính hoặc giá trị nhạy cảm.
- Navigation hoặc resource URL được lấy từ dữ liệu không tin cậy.
- Framework escape bypass như raw HTML directive hoặc dangerously-set-inner-html API.

Ưu tiên API đặt text hoặc tạo node bằng DOM methods. Nếu bắt buộc render HTML, dùng sanitizer đã được kiểm duyệt và cân nhắc Trusted Types để hạn chế các sink nhận chuỗi HTML tùy ý.

## 11. Framework và engine template

Mỗi engine có quy tắc autoescape và cách đánh dấu trusted content khác nhau. Không nên suy rộng cấu hình từ một framework sang framework khác.

| Công nghệ | Hành vi thường gặp | Điểm cần rà soát |
|---|---|---|
| Jinja2 | Có autoescape khi được cấu hình; cấu hình phụ thuộc môi trường và file type | Bật autoescape cho HTML/XML phù hợp; tránh safe; không render user input như template source |
| Django Templates | Autoescape thường bật mặc định trong template HTML | Tránh safe/mark_safe với dữ liệu không tin cậy; xem custom filter và template loader |
| Handlebars | {{value}} escape HTML; {{{value}}} xuất raw content | Tránh triple braces với input không tin cậy; rà soát helper trả SafeString |
| React | JSX text/attribute binding được escape mặc định | Tránh dangerouslySetInnerHTML; không đưa input vào script hoặc URL không kiểm tra |
| Vue | Interpolation text được escape; directive render HTML thô cần thận trọng | Rà soát v-html, dynamic component và template compiler |
| Angular | Có cơ chế contextual sanitization theo binding context | Tránh bypass security trust APIs nếu không có lý do và review |
| Thymeleaf | Có cú pháp text và unescaped HTML riêng | Ưu tiên text output; rà soát th:utext và expression evaluation |
| EJS/Pug và engine tương tự | Có cú pháp escaped/raw output khác nhau | Xác định đúng cú pháp escape của phiên bản và custom helper |

### Ví dụ Jinja2

```python
from flask import render_template

@app.get("/profile")
def profile():
    display_name = load_profile_name()
    return render_template("profile.html", display_name=display_name)
```

Trong HTML template, dùng biến với autoescape được bật. Không chuyển nội dung do người dùng nhập thành template source bằng hàm render chuỗi. Với Jinja2, cần cấu hình autoescape rõ ràng theo loại template thay vì phụ thuộc vào mặc định không được kiểm chứng.

### Ví dụ React

```jsx
function Profile({ displayName }) {
  return <p>Xin chào, {displayName}</p>;
}
```

JSX escape giá trị text binding. Nếu component dùng API raw HTML, trách nhiệm sanitize và context trở lại thuộc về ứng dụng. Việc framework escape mặc định không bảo vệ URL scheme hoặc logic authorization.

### Ví dụ Handlebars

```handlebars
<p>Xin chào, {{displayName}}</p>
```

Dạng double braces thực hiện HTML escaping theo engine. Dạng triple braces xuất raw markup và chỉ phù hợp với nội dung đã được kiểm soát, làm sạch đúng cách. Cần rà soát helper có trả về kiểu SafeString hoặc tương đương.

## 12. Template loader, include và partial

Template engine thường hỗ trợ include, inheritance, import hoặc partial. Nếu tên template hoặc đường dẫn được lấy từ request, người dùng có thể tác động đến mẫu được chọn hoặc đường dẫn được tải.

Kiểm soát:

- Dùng template ID hoặc tên trong allowlist; không nhận filesystem path tùy ý.
- Giới hạn template loader vào thư mục/package được phép.
- Không cho phép include từ URL hoặc filesystem bên ngoài nếu không cần.
- Rà soát path normalization, symlink và quyền đọc của tiến trình.
- Tách template theo tenant và môi trường; không để tenant đọc mẫu của tenant khác.
- Kiểm soát quyền tạo, sửa, preview và publish template.
- Review thay đổi template như thay đổi code vì template có thể chứa logic và markup.
- Version hóa template, ghi người thay đổi và có khả năng rollback.

Nếu cho phép tenant tùy biến email hoặc report template, hãy xác định rõ capability được cung cấp. Không expose object toàn cục, service container, filesystem helper hoặc API quản trị cho template tùy chỉnh nếu không cần.

## 13. Serialization và hydration

SSR thường đưa một phần trạng thái ứng dụng vào HTML để JavaScript phía client tiếp tục hoạt động. Nếu trạng thái được nhúng vào script hoặc một node HTML mà không serialize/escape đúng cách, dữ liệu có thể làm thay đổi cấu trúc document hoặc script.

Nguyên tắc:

- Dùng JSON serializer chuẩn thay vì nối chuỗi JSON thủ công.
- Dùng cơ chế framework khuyến nghị để nhúng trạng thái SSR.
- Bảo đảm serializer xử lý các ký tự có thể kết thúc hoặc làm thay đổi ngữ cảnh script/HTML.
- Không đưa secret, access token hoặc dữ liệu không cần thiết vào HTML gửi xuống browser.
- Giữ dữ liệu hydration tối thiểu theo trang và người dùng.
- Xác minh server và client diễn giải cùng một schema, tránh fallback sang HTML thô khi mismatch.
- Kiểm tra cache không phục vụ trạng thái của user hoặc tenant khác.

Một JSON response có content type application/json và được đọc bằng response.json() thường rõ ràng hơn việc nhúng dữ liệu vào inline script. Nếu cần nhúng, dùng helper/serializer được framework thiết kế cho mục đích đó.

## 14. Cache và phân tách tenant trong rendered output

Rendered HTML có thể được cache ở browser, reverse proxy, CDN hoặc application cache. Nếu response chứa dữ liệu theo người dùng hoặc tenant mà cache key không phân biệt đúng ngữ cảnh, nội dung có thể bị trả cho người khác.

Rà soát:

- Trang có session hoặc dữ liệu cá nhân có được cache public không?
- Cache key có bao gồm các thuộc tính cần thiết như tenant, locale hoặc role không?
- Response có Set-Cookie hoặc thông tin xác thực có bị cache không?
- Static page generation có chứa dữ liệu riêng được lấy từ thời điểm build không?
- Preview template có dùng chung cache với trang production không?
- Invalidation có xảy ra khi quyền hoặc dữ liệu thay đổi không?
- CDN có tôn trọng cache-control và Vary policy của ứng dụng không?

Không thêm mọi header vào cache key một cách tùy tiện vì có thể gây cache fragmentation. Xác định chính xác biến nào ảnh hưởng đến output và chọn policy phù hợp. Với nội dung nhạy cảm theo người dùng, cân nhắc Cache-Control private hoặc no-store theo yêu cầu nghiệp vụ.

## 15. Content Security Policy và Trusted Types

Output encoding và sanitization là các kiểm soát chính để ngăn dữ liệu bị diễn giải thành code. Content Security Policy (CSP) là lớp phòng vệ bổ sung giúp giới hạn nguồn script, style, frame và các tài nguyên khác mà browser được phép tải hoặc thực thi.

Một CSP tốt thường:

- Dùng nonce hoặc hash cho script cần thiết thay vì cho phép script inline tùy ý.
- Tránh unsafe-inline và unsafe-eval nếu ứng dụng có thể hoạt động không cần chúng.
- Giới hạn script-src, object-src, base-uri, frame-ancestors và các directive liên quan theo kiến trúc.
- Kiểm thử ở chế độ report-only trước khi enforce khi cần đánh giá tác động.
- Thu thập violation report mà không ghi dữ liệu nhạy cảm.
- Không coi CSP là biện pháp thay thế output encoding hoặc sửa XSS.

Trusted Types trên các browser hỗ trợ có thể yêu cầu dữ liệu đi vào một số DOM sink nguy hiểm phải qua policy được định nghĩa. Điều này giúp giảm việc vô tình đưa chuỗi không tin cậy vào innerHTML hoặc sink tương tự. Trusted Types không tự sanitize mọi dữ liệu; policy cần dùng sanitizer đúng và không tạo một default policy quá rộng chỉ để làm ứng dụng chạy.

## 16. Template cho email, PDF và nội dung ngoài browser

Không phải mọi output đều được browser render ngay, nhưng nội dung có thể được mở trong browser sau đó hoặc đi qua một renderer khác.

### Email HTML

Email có thể chứa tên, địa chỉ, mã đơn hàng và link xác nhận. Cần encode dữ liệu theo HTML context, tạo URL từ route helper, kiểm tra host và tránh đưa input vào CSS/HTML thô. Email reset password hoặc invitation cần token có thời hạn, scope hẹp và không xuất hiện trong log.

### PDF và tài liệu

HTML-to-PDF engine có thể tải font, image hoặc URL trong lúc render. Không cho template tùy chỉnh truy cập tài nguyên ngoài dự kiến; giới hạn filesystem/network, kích thước và thời gian xử lý. Tách renderer khỏi hệ thống có quyền truy cập rộng.

### Markdown và rich text

Markdown parser có thể tạo HTML, link, image hoặc embedded content. Cần sanitize HTML sau khi chuyển đổi và kiểm soát URL scheme. Nếu ứng dụng hỗ trợ raw HTML trong Markdown, hãy xem đó là tính năng cần policy riêng.

## 17. Error handling và logging

Lỗi render có thể tiết lộ đường dẫn template, tên biến, stack trace, cấu trúc nội bộ hoặc dữ liệu truyền vào. Với template engine có expression evaluation, lỗi chi tiết đôi khi tiết lộ object hoặc helper được expose.

Nguyên tắc:

- Trả lỗi chung và mã tham chiếu cho client.
- Ghi log kỹ thuật có kiểm soát quyền, nhưng không ghi toàn bộ context chứa secret hoặc dữ liệu cá nhân.
- Không đưa access token, session cookie, reset link hoặc dữ liệu nhạy cảm vào template debug output.
- Ghi template ID/version, route, engine/version, request ID, thời gian render và loại lỗi.
- Theo dõi các lần dùng raw HTML, template compile từ input hoặc helper bypass.
- Bảo vệ preview và debug route bằng authentication/authorization.
- Giới hạn quyền truy cập template source và render logs.
- Không để thông báo lỗi hiển thị nội dung template hoặc expression nội bộ cho người dùng cuối.

## 18. Thiết kế inventory cho template rendering

Inventory cần mô tả mỗi điểm render cùng engine, template source, dữ liệu và browser context. Một template dùng nhiều output context nên có các kiểm soát tương ứng cho từng context.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | Render flow ID, application ID, template ID | Liên kết với ứng dụng và mẫu |
| Điểm gọi | Route, job, event, component, email trigger | Xác định nơi render được kích hoạt |
| Engine | Engine/framework, version, runtime | Xác định hành vi escape và dependency |
| Template source | Repository, package, CMS, tenant editor | Xác định ai kiểm soát source |
| Data sources | User input, database, API, CMS, partner | Xác định mức tin cậy |
| Output context | HTML text, attribute, URL, JS, CSS, JSON, SVG, email | Chọn encoder/sanitizer |
| Escape policy | Autoescape, context encoder, raw bypass | Xác minh cơ chế output |
| Sanitizer | Library, version, allowlist, policy version | Quản lý rich HTML |
| Template capability | Helpers, includes, filters, loader, sandbox | Đánh giá quyền của template |
| Browser controls | CSP, Trusted Types, security headers | Ghi nhận lớp bảo vệ bổ sung |
| Cache | Cache layer, key dimensions, private/public policy | Ngăn rò rỉ chéo user/tenant |
| Ownership | Business owner, technical owner, content owner | Giao trách nhiệm |
| Evidence | Source, test date, observed_at, review date | Truy vết và độ mới |
| Lifecycle | Active, deprecated, retired, exception | Quản lý thay đổi |

Ví dụ bản ghi:

```yaml
render_flow_id: customer-profile-page
application: customer-portal
entry_point:
  route: /profile
  method: GET
rendering:
  mode: server_side
  engine: approved-template-engine
  version: managed-version
  template_id: profile-page-v3
template_source:
  location: application-repository
  editable_by: application-maintainers
data_sources:
  - authenticated-profile-service
  - user-managed-display-name
output_context:
  - html_text
  - html_attribute
controls:
  autoescape: enabled
  raw_html: prohibited
  url_allowlist: enforced
  csp: nonce_based
  cache_policy: private
owner: customer-platform
lifecycle_status: active
```

Các giá trị chỉ minh họa. Không lưu nội dung người dùng, session data, token hoặc secret trong inventory. Ghi tham chiếu đến template source và policy version thay vì sao chép toàn bộ nội dung nhạy cảm.

## 19. Kiểm thử template rendering có phạm vi

Kiểm thử nên dùng ứng dụng và tài khoản thử nghiệm, dữ liệu marker không nhạy cảm và các route đã được phê duyệt. Mục tiêu là xác minh dữ liệu được hiển thị như dữ liệu, không bị diễn giải thành markup/script, và template source không bị điều khiển bởi input.

Kế hoạch nên ghi:

- Ứng dụng, route, template ID, engine/version và môi trường.
- Nguồn dữ liệu và output context cần kiểm tra.
- Tài khoản, tenant và quyền thử nghiệm.
- Các trường hợp HTML text, attribute, URL, JavaScript, CSS và rich HTML nếu có.
- Raw output bypass, custom helper, template include và template preview nằm trong phạm vi.
- Giới hạn request, dữ liệu marker và điều kiện dừng.
- Các chức năng production hoặc dữ liệu thật bị loại trừ.
- Người liên hệ, ticket phê duyệt và cách lưu bằng chứng.

Các bước xác minh:

1. Đọc cấu hình engine và xác định autoescape theo file type/context.
2. Truy vết dữ liệu từ request/database/API đến template và browser sink.
3. Dùng marker văn bản an toàn để xác nhận ký tự đặc biệt được encode trong HTML text/attribute.
4. Kiểm tra URL được parse và giới hạn scheme/host theo policy.
5. Rà soát vị trí dữ liệu được serialize vào script hoặc JSON.
6. Tìm raw HTML bypass, helper trusted, innerHTML và các sink tương đương.
7. Kiểm tra rich text qua sanitizer bằng fixture an toàn, xác minh allowlist.
8. Xác minh dữ liệu người dùng không được compile thành template source.
9. Kiểm tra CSP/Trusted Types và cache policy nếu có.
10. Kiểm tra log/error response không làm lộ template source, token hoặc dữ liệu nhạy cảm.
11. Sau khắc phục, lặp lại test và cập nhật inventory.

Không thử payload gây tác động trên người dùng thật hoặc trang production ngoài phạm vi. Với test XSS, dùng môi trường thử nghiệm và marker không thực thi; chỉ thực hiện kiểm tra hành vi script trong lab được phê duyệt. Không kiểm tra template tùy chỉnh của tenant khác hoặc dữ liệu CMS ngoài quyền được cấp.

## 20. Khắc phục khi phát hiện lỗi template

Khi phát hiện output không được encode đúng, SSTI hoặc raw HTML không được kiểm soát, cần xác định source, sink, context và phạm vi template dùng chung.

Quy trình xử lý:

1. Xác định route, template ID, engine/version và dữ liệu đầu vào liên quan.
2. Tìm tất cả nơi dùng chung partial/helper/template để xác định phạm vi ảnh hưởng.
3. Phân loại lỗi: contextual escaping, raw HTML, SSTI, URL handling, DOM sink, sanitizer hoặc cache leakage.
4. Sửa tại điểm tạo output hoặc template source; không chỉ lọc một ký tự cụ thể.
5. Dùng encoder phù hợp context hoặc sanitizer allowlist nếu cần rich HTML.
6. Loại bỏ việc compile dữ liệu không tin cậy như template source và giới hạn template capabilities.
7. Rà soát dữ liệu đã lưu có thể được render lại, chẳng hạn comment hoặc CMS content.
8. Kiểm tra CSP, Trusted Types, cache và quyền template editor như lớp bổ sung.
9. Thêm regression test cho route và component bị ảnh hưởng.
10. Triển khai theo quy trình, xác minh lại và cập nhật inventory cùng bằng chứng.

Nếu nội dung độc hại đã được lưu, sửa template hiện tại có thể chưa đủ; cần xác định dữ liệu cũ được render ở đâu và làm sạch hoặc vô hiệu hóa theo quy trình. Nếu có dấu hiệu thực thi server-side hoặc truy cập dữ liệu, chuyển quy trình incident response phù hợp.

## 21. Tích hợp kiểm soát vào SDLC và content workflow

Template là một phần của code và content supply chain. Thay đổi template, helper, sanitizer hoặc CMS permission có thể thay đổi attack surface dù API route không đổi.

Các biện pháp:

- Review template source như code, đặc biệt khi thêm helper, filter, include hoặc raw HTML.
- Quản lý engine và sanitizer version; theo dõi advisory và bản vá.
- Dùng secure default cho autoescape và kiểm tra cấu hình trong CI.
- Tìm API escape bypass như safe, raw, mark_safe, triple braces, v-html hoặc dangerouslySetInnerHTML.
- Static analysis và code review để phát hiện source-to-sink flow.
- Dùng sanitizer allowlist được version hóa và test regression.
- Phân quyền CMS theo role, tenant và workflow draft/review/publish.
- Tách template preview khỏi quyền và dữ liệu production.
- Giới hạn template loader, helper và resource access.
- Đưa CSP/Trusted Types và cache policy vào baseline frontend.
- Ghi nhận template ID/version trong deployment và audit event.

Không nên tự động xóa mọi raw HTML API mà không hiểu mục đích nghiệp vụ; thay vào đó, yêu cầu owner chứng minh nguồn, sanitizer và context an toàn, rồi giới hạn các ngoại lệ có lý do.

## 22. Ưu tiên rủi ro và chỉ số quản lý

Ưu tiên dựa trên nguồn dữ liệu, context output, khả năng thực thi, mức quyền của người xem và phạm vi tái sử dụng template.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Data trust | Dữ liệu có đến từ user, partner, CMS hoặc log không? |
| Output context | HTML, attribute, URL, JS, CSS, JSON hay SVG? |
| Escaping | Engine có autoescape đúng context và có bypass không? |
| Template source | Ai có thể sửa hoặc chọn source template? |
| Render privilege | Engine/helper có quyền filesystem, network hoặc service access nào? |
| Audience | Nội dung được xem bởi public user, admin, support hay tenant khác? |
| Persistence | Dữ liệu được lưu rồi render lại ở nơi khác không? |
| Browser sinks | Có raw HTML, dynamic script hoặc unsafe URL sink không? |
| Defense in depth | CSP, Trusted Types, sanitizer và cache policy có phù hợp không? |
| Confidence | Đường source-to-sink đã được xác minh hay chỉ suy đoán? |

Các tình huống thường cần ưu tiên cao:

- User input được render raw trong trang admin/support.
- Dữ liệu người dùng được compile như template source.
- Template tùy chỉnh có thể gọi helper hoặc object với quyền rộng.
- URL trong output có thể điều hướng đến scheme/host không mong muốn.
- Nội dung rich HTML được lưu và render cho nhiều người dùng nhưng không sanitize.
- SSR hydration đưa dữ liệu nhạy cảm hoặc không serialize an toàn vào HTML.
- Cache phục vụ rendered output của user/tenant này cho user/tenant khác.

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ render flow có owner và engine/version | Đo độ bao phủ inventory |
| Tỷ lệ template HTML bật autoescape theo baseline | Đo mức áp dụng escaping |
| Số raw HTML bypass chưa được review | Theo dõi ngoại lệ nguy hiểm |
| Số route có dữ liệu không tin cậy đi đến DOM sink | Theo dõi source-to-sink risk |
| Tỷ lệ rich text dùng sanitizer được duy trì | Đo quản trị nội dung HTML |
| Số template source có thể bị user/tenant điều khiển | Theo dõi SSTI exposure |
| Tỷ lệ CSP/Trusted Types policy được enforce | Đo lớp phòng vệ browser |
| Số finding XSS/SSTI theo mức độ | Theo dõi rủi ro và remediation |
| Thời gian khắc phục lỗi template nghiêm trọng | Đo hiệu quả xử lý |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn và chu kỳ. Không đánh giá an toàn chỉ bằng số lượng template bật autoescape; phải xét đúng output context và mọi bypass trong luồng.

## 23. Ví dụ thực hành: stored content hiển thị trong trang quản trị

Một ứng dụng hỗ trợ khách hàng cho phép người dùng gửi mô tả sự cố. Nội dung được lưu trong database và hiển thị trong trang quản trị cho nhân viên support. Trang này dùng một partial chung để hiển thị nội dung ticket. Nhóm rà soát phát hiện partial dùng raw HTML helper để giữ định dạng do CMS cung cấp, nhưng cùng helper cũng được gọi với nội dung ticket do người dùng nhập.

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| Ticket text và CMS HTML dùng chung output path | Dữ liệu không tin cậy có thể được render như markup | Tách plain text khỏi rich content |
| Partial dùng raw HTML helper | Autoescape bị bỏ qua | Mặc định dùng text binding; chỉ render sanitized HTML ở component riêng |
| Nội dung được lưu lâu dài | Stored content có thể tác động nhiều nhân viên | Xử lý lại dữ liệu cũ và xác định mọi route render |
| Trang support có quyền cao | Tác động XSS có thể ảnh hưởng tài khoản đặc quyền | Ưu tiên khắc phục, tăng CSP và audit |
| Không có inventory cho partial | Không biết những route khác đang dùng cùng helper | Liên kết template, route, owner và output context |

Nhóm thay đổi ticket content thành plain text, dùng text binding trong partial mặc định và tạo một component rich text riêng có sanitizer allowlist cho nội dung CMS đã được duyệt. Nhóm rà soát dữ liệu cũ, thêm regression test, kiểm tra CSP và cập nhật inventory cho tất cả route sử dụng partial. Bằng chứng sau sửa xác nhận nội dung ticket được hiển thị như văn bản và CMS content chỉ được render sau bước sanitize.

Ví dụ này cho thấy cùng một partial có thể nhận dữ liệu từ các mức tin cậy khác nhau. Cách xử lý phải dựa trên nguồn và context, không dựa vào việc dữ liệu đã nằm trong database hay được gọi là nội dung nội bộ.

## 24. Sai lầm thường gặp

- **Cho rằng autoescape giải quyết mọi context:** HTML escaping không thay thế JavaScript, CSS hoặc URL handling.
- **Dùng raw HTML cho dữ liệu từ database:** dữ liệu đã lưu vẫn có thể do người dùng kiểm soát.
- **Compile input thành template source:** tạo nguy cơ SSTI.
- **Chỉ kiểm tra trang public:** bỏ sót admin, support, email preview và report renderer.
- **Tin framework escape mọi sink:** các API bypass và DOM sink vẫn có thể nguy hiểm.
- **Sanitize trước khi chuyển đổi Markdown:** bước chuyển đổi sau đó có thể tạo markup mới chưa được làm sạch.
- **Dùng regex để làm sạch HTML:** không hiểu đầy đủ cấu trúc và ngữ cảnh markup.
- **HTML-escape URL rồi coi là an toàn:** không kiểm tra scheme hoặc host.
- **Đưa input vào script bằng nối chuỗi:** làm thay đổi cú pháp JavaScript hoặc HTML.
- **Cho phép template path tùy ý:** mở rộng khả năng chọn template/partial ngoài dự kiến.
- **Không phân biệt dữ liệu giữa tenant:** cache hoặc template context có thể làm rò rỉ nội dung.
- **Coi CSP là cách sửa XSS:** CSP là lớp bổ sung, không thay thế sửa source-to-sink.
- **Không rà soát nội dung đã lưu:** lỗi stored XSS có thể còn tồn tại sau khi template được sửa.

## 25. Checklist quản lý template rendering

- [ ] Đã kiểm kê SSR, CSR, SSG, email, PDF, CMS, preview và shared partial/component.
- [ ] Đã xác định engine/framework, version, template source và owner.
- [ ] Template source được quản lý quyền; dữ liệu không tin cậy chỉ đi qua context parameter.
- [ ] Không compile hoặc evaluate dữ liệu người dùng như template source.
- [ ] Autoescape được bật theo đúng loại template và output context.
- [ ] Raw HTML bypass/helper được inventory, review và giới hạn.
- [ ] HTML text và attribute được encode đúng; attribute được quote.
- [ ] URL được parse và allowlist scheme/host theo nhu cầu.
- [ ] Dữ liệu không được nối trực tiếp vào JavaScript hoặc CSS.
- [ ] JSON/hydration state được serialize bằng helper chuẩn và không chứa secret.
- [ ] Rich HTML/Markdown được sanitize bằng allowlist trước khi render.
- [ ] DOM sink như innerHTML, document.write và dynamic script được rà soát.
- [ ] Template loader, include, partial và helper bị giới hạn theo allowlist/quyền tối thiểu.
- [ ] CMS và tenant template có phân quyền, review, audit và versioning.
- [ ] CSP/Trusted Types được áp dụng như lớp bảo vệ bổ sung khi phù hợp.
- [ ] Cache không phục vụ output riêng của user/tenant cho người khác.
- [ ] Error/log không làm lộ template source, token hoặc dữ liệu nhạy cảm.
- [ ] Kiểm thử có scope, fixture, account và điều kiện dừng rõ ràng.
- [ ] Nội dung đã lưu được rà soát khi sửa lỗi stored XSS.
- [ ] Inventory có bằng chứng, ngày review và trạng thái vòng đời.

Template rendering là ranh giới giữa dữ liệu và nội dung mà browser hoặc renderer khác diễn giải. Khi template source được kiểm soát, dữ liệu được encode theo đúng context, rich HTML được sanitize, DOM sink được quản lý và các luồng cache/hydration được rà soát, tổ chức có thể giảm nguy cơ XSS, SSTI và rò rỉ dữ liệu trên toàn bộ output surface.
