# Output bị browser, template engine hoặc client thông dịch

Bài học thuộc module **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** và chương **Mô hình đe dọa**. Nội dung tập trung vào tình huống dữ liệu được đưa vào output rồi bị browser, template engine hoặc mã phía client diễn giải như cú pháp có thể thực thi. Đây là một đường tấn công phổ biến dẫn đến Cross-Site Scripting (XSS), template injection, điều hướng ngoài ý muốn và rò rỉ dữ liệu. Khi phân tích, cần xác định nguồn dữ liệu, ranh giới tin cậy, bộ thông dịch ở mỗi bước và điểm sử dụng cuối cùng.

## 1. Vì sao output có thể trở thành điểm tấn công?

Ứng dụng thường lấy dữ liệu từ request, database, service khác, file import hoặc người dùng quản trị rồi đưa dữ liệu đó vào trang web. Khi dữ liệu được đặt vào một vị trí mà browser hoặc client diễn giải, nó có thể thay đổi cấu trúc hay hành vi của tài liệu.

Ví dụ, tên hiển thị được lưu trong database dưới dạng chuỗi. Khi template render tên đó thành nội dung của một phần tử HTML, browser sẽ parse kết quả. Nếu ứng dụng đưa chuỗi vào một HTML sink không an toàn, browser có thể hiểu một phần dữ liệu như markup hoặc mã. Giá trị đã đi qua database và backend không vì thế mà trở nên đáng tin.

Cần phân biệt ba vai trò:

- **Dữ liệu (data):** giá trị mà ứng dụng muốn hiển thị hoặc chuyển tiếp, chẳng hạn tên, bình luận, tiêu đề, URL hay nội dung Markdown.
- **Cú pháp (syntax):** cấu trúc mà một bộ thông dịch nhận diện, chẳng hạn thẻ HTML, thuộc tính, biểu thức template, mã JavaScript, CSS hoặc URL.
- **Bộ thông dịch (interpreter):** thành phần biến chuỗi hoặc cấu trúc thành hành vi, chẳng hạn template engine, HTML parser, JavaScript engine, CSS parser, URL handler hoặc thư viện render Markdown.

Rủi ro xuất hiện khi dữ liệu do bên không tin cậy kiểm soát được đặt vào vị trí cú pháp mà không có cơ chế giữ nó ở dạng dữ liệu. Output encoding đúng ngữ cảnh giúp browser hiểu giá trị là văn bản. Sanitization phù hợp khi ứng dụng cố ý chấp nhận một tập con markup. API DOM an toàn giúp cập nhật giao diện mà không cần parse chuỗi HTML.

## 2. Mô hình source – transformation – sink

Một cách hữu ích để threat model là lần theo đường đi của dữ liệu từ nguồn đến điểm sử dụng:

1. **Source:** request parameter, cookie, header, nội dung người dùng, database, API response, queue, file upload, nội dung CMS hoặc dữ liệu do quản trị viên nhập.
2. **Transformation:** decode, normalize, nối chuỗi, serialize JSON, render template, chuyển Markdown thành HTML, sanitize, cache hoặc hydrate state phía client.
3. **Sink:** vị trí mà dữ liệu được diễn giải thành HTML, JavaScript, CSS, URL, template expression hoặc lệnh của một API phía client.
4. **Principal và browser context:** người xem trang, quyền của phiên đăng nhập, origin, cookie, token và các tài nguyên mà mã phía client có thể truy cập.

Hãy vẽ đường đi qua từng thành phần thay vì chỉ hỏi dữ liệu có được validate khi nhận request hay không. Một giá trị có thể được kiểm tra ở API, lưu vào database, trả về qua JSON, rồi được một widget phía client đưa vào `innerHTML`. Sink cuối cùng vẫn có thể tạo lỗ hổng.

| Thành phần | Câu hỏi threat model |
|---|---|
| Nguồn dữ liệu | Ai có thể tạo hoặc sửa giá trị? Người dùng ẩn danh, người dùng đã đăng nhập, quản trị viên hay service khác? |
| Ranh giới tin cậy | Dữ liệu đi qua browser, backend, database, CDN, cache, template engine hoặc thư viện client nào? |
| Biến đổi | Có decode, serialize, normalize, nối chuỗi, render Markdown hoặc đánh dấu dữ liệu là “safe” không? |
| Bộ thông dịch | Thành phần nào parse dữ liệu và theo ngữ cảnh nào? HTML text, attribute, script, CSS, URL hay template source? |
| Sink | API hoặc cú pháp cụ thể nào nhận giá trị? `textContent`, `innerHTML`, template raw output, URL navigation hay script execution? |
| Tác động | Người xem có thể bị thực thi script trong origin của ứng dụng, bị điều hướng, lộ dữ liệu hoặc thực hiện hành động bằng phiên của họ không? |
| Kiểm soát | Có auto-escaping, contextual encoding, sanitizer, API an toàn, CSP hoặc Trusted Types phù hợp không? |

Khi lập sơ đồ, đánh dấu rõ ranh giới giữa dữ liệu không tin cậy và thành phần có quyền diễn giải dữ liệu. Một template engine là ranh giới quan trọng vì nó có thể biến dữ liệu thành HTML. Browser là ranh giới khác vì HTML parser, JavaScript engine và URL handler có quy tắc diễn giải riêng. Mã client có thể tạo thêm sink mới sau khi trang đã tải.

## 3. Browser diễn giải output qua nhiều ngữ cảnh

Browser không xử lý mọi chuỗi giống nhau. Nó parse response theo content type và cấu trúc tài liệu, sau đó các API hoặc phần tử có thể chuyển dữ liệu sang parser khác.

Một luồng trang web thường gồm:

1. Server trả response bytes cùng header như `Content-Type` và charset.
2. Browser xác định loại nội dung và parse HTML nếu response là tài liệu HTML.
3. HTML parser tạo DOM; thuộc tính và phần tử đặc biệt có thể dẫn tới xử lý URL, CSS hoặc JavaScript.
4. JavaScript chạy và có thể tạo, sửa hoặc parse thêm DOM.
5. Client framework, widget, Markdown renderer hoặc thư viện bên thứ ba có thể diễn giải dữ liệu lần nữa.

Do đó, cùng một chuỗi có thể là văn bản trong một vị trí nhưng trở thành cú pháp khi được chuyển sang vị trí khác.

| Ngữ cảnh | Browser diễn giải | Biện pháp phù hợp |
|---|---|---|
| HTML text node | Nội dung văn bản giữa các thẻ. | HTML text encoding hoặc API `textContent`. |
| HTML attribute | Giá trị thuộc tính; một số thuộc tính có ý nghĩa đặc biệt. | Attribute encoding theo template, luôn đặt trong dấu nháy; kiểm tra riêng thuộc tính URL và tránh event handler. |
| JavaScript trong HTML | Mã được JavaScript engine thực thi sau khi HTML parser xử lý thẻ script. | Tránh nội suy dữ liệu vào mã; dùng endpoint JSON hoặc serializer dành riêng cho ngữ cảnh script. |
| URL trong `href`, `src`, form hoặc điều hướng | URL handler chọn scheme, host, path và đích. | URL builder, encode component, allowlist scheme/host theo chức năng. |
| CSS hoặc style | CSS parser diễn giải declaration, selector và giá trị. | Tránh ghép CSS từ input; dùng giá trị enum/allowlist hoặc API escape dành riêng cho đúng vị trí. |
| HTML được tạo động | HTML parser xử lý chuỗi do JavaScript đưa vào DOM. | Dùng API DOM tạo node và `textContent`; nếu cần rich HTML, sanitize bằng thư viện chuyên dụng. |
| JSON được nhúng trong trang | JSON có thể nằm trong một tài liệu HTML và chịu quy tắc parse của HTML trước JSON. | Dùng cơ chế serialize an toàn cho ngữ cảnh HTML/script của framework hoặc tải JSON riêng qua endpoint. |

### HTML text và attribute

Trong text node, dữ liệu nên được hiển thị như văn bản. Với JavaScript phía client, `textContent` đặt giá trị thành nội dung text mà không parse chuỗi như HTML:

~~~js
const message = document.querySelector("#message");
message.textContent = apiResponse.message;
~~~

Nếu dùng template, giữ auto-escaping bật. Với thuộc tính HTML, dùng cơ chế contextual escaping của template engine và đặt giá trị trong dấu nháy. Tuy nhiên, một thuộc tính URL như `href` còn cần chính sách scheme/host. Một thuộc tính event như `onclick` là ngữ cảnh mã JavaScript và nên tránh đưa dữ liệu vào đó.

Không coi việc thêm dấu nháy quanh thuộc tính là đủ. Dấu nháy giúp phân định cú pháp, còn encoder đúng ngữ cảnh mới giữ dữ liệu ở dạng literal. Không nối chuỗi để tự tạo thẻ, tên thuộc tính hoặc event handler.

### JavaScript trong HTML

Nội dung trong phần tử `script` được JavaScript engine diễn giải. Dữ liệu không tin cậy được nối vào mã script có thể làm thay đổi chương trình. Ngay cả khi ứng dụng serialize một object thành JSON, việc đặt kết quả trong HTML vẫn cần xử lý theo ngữ cảnh HTML/script: HTML parser xử lý thẻ trước khi JavaScript parser đọc nội dung script.

Thiết kế ưu tiên là giữ mã script tĩnh và tải dữ liệu qua endpoint JSON:

~~~js
const response = await fetch("/api/profile");
const profile = await response.json();

document.querySelector("#profile-name").textContent =
  profile.displayName;
~~~

Nếu cần bootstrap state cùng HTML server-rendered, dùng helper của framework được thiết kế để serialize dữ liệu vào đúng ngữ cảnh script. Không tự nối `JSON.stringify` vào thẻ script và không tự viết vài phép replace để “escape JSON”. Một giá trị có thể hợp lệ với JSON parser nhưng vẫn gây vấn đề ở lớp HTML bao quanh nó.

Tránh các mẫu như inline event handler, `eval`, `Function` hoặc thực thi chuỗi như mã. Những API này tạo thêm sink có thể biến dữ liệu thành chương trình.

### URL và điều hướng

Một giá trị URL có cấu trúc gồm scheme, host, port, path, query và fragment. Khi dữ liệu được đưa vào URL, hãy dùng URL builder để encode từng component. Nếu người dùng cung cấp toàn bộ URL, parse nó rồi kiểm tra scheme và host theo chính sách sản phẩm.

Ví dụ kiểm tra URL trước khi tạo liên kết:

~~~js
function approvedLink(rawUrl) {
  const parsed = new URL(rawUrl, window.location.origin);
  const allowedHosts = new Set([
    window.location.hostname,
    "docs.example.test"
  ]);

  if (parsed.protocol !== "https:" && parsed.protocol !== "http:") {
    throw new Error("Scheme không được phép");
  }

  if (!allowedHosts.has(parsed.hostname)) {
    throw new Error("Host không được phép");
  }

  return parsed.href;
}
~~~

Danh sách host trong ví dụ chỉ minh họa cách tổ chức chính sách; hệ thống thực tế phải dùng danh sách đã được sản phẩm phê duyệt. Nếu chức năng chỉ cần đường dẫn nội bộ, giới hạn đầu vào vào route nội bộ thay vì chấp nhận URL tuyệt đối. Kiểm tra chuỗi bắt đầu bằng `https://` là không đủ vì chuỗi đó chưa được phân tích theo quy tắc URL.

### CSS và selector

Dữ liệu đưa vào CSS có thể thay đổi giao diện, tải tài nguyên ngoài hoặc ảnh hưởng tới cách browser xử lý tài liệu. Không ghép input vào toàn bộ CSS declaration, selector hoặc `style` block. Nếu chức năng chỉ cho phép một số kiểu hiển thị, ánh xạ lựa chọn của người dùng sang enum hoặc giá trị cố định phía server.

`CSS.escape` chỉ dành cho việc escape một giá trị được dùng như một phần của CSS selector. Nó không phải bộ mã hóa cho CSS declaration, URL, HTML hoặc JavaScript. Phải dùng đúng API cho đúng vị trí.

## 4. Các kiểu tấn công cần nhận diện

### Reflected XSS

Dữ liệu từ request được đưa vào response ngay trong cùng một luồng xử lý. Ví dụ, trang lỗi hiển thị lại từ khóa tìm kiếm hoặc thông báo có chứa route parameter. Nếu template đưa giá trị vào HTML mà không encode đúng ngữ cảnh, người gửi request có thể tạo trang khiến người mở nó bị thực thi mã trong origin của ứng dụng.

Khi threat model, hãy xác định:

- Endpoint nào phản chiếu dữ liệu request.
- Dữ liệu xuất hiện trong text, attribute, URL hay script.
- Người nhận có thể bị lừa mở liên kết hoặc trang nào.
- Response có thực sự là HTML và có chạy trong origin đáng tin của ứng dụng không.

### Stored XSS

Dữ liệu được lưu lại rồi hiển thị cho người khác, chẳng hạn bình luận, tên hiển thị, nội dung hỗ trợ khách hàng hoặc mô tả sản phẩm. Kẻ tạo dữ liệu có thể không có quyền truy cập vào tài khoản của người xem, nhưng nội dung của họ được phục vụ trong trang mà người xem tin cậy.

Stored XSS thường có phạm vi ảnh hưởng lớn vì một bản ghi có thể được hiển thị cho nhiều người hoặc trong trang quản trị. Hãy rà soát mọi nơi cùng một field được render: trang công khai, dashboard, email preview, export HTML, màn hình kiểm duyệt và công cụ nội bộ. Dữ liệu lưu trong database vẫn phải được encode tại mỗi sink.

### DOM-based XSS

Lỗ hổng phát sinh ở client khi JavaScript đọc dữ liệu từ nguồn có thể bị kiểm soát, sau đó đưa nó vào sink có khả năng parse hoặc thực thi. Nguồn có thể là URL fragment, query string, `postMessage`, browser storage hoặc response API. Sink có thể là `innerHTML`, `document.write`, `insertAdjacentHTML`, `eval` hay một thư viện render HTML.

Điểm quan trọng là lỗ hổng có thể nằm hoàn toàn trong mã client. Server có thể trả một trang tĩnh hợp lệ; script của trang sau đó mới đọc dữ liệu và tạo DOM không an toàn.

### Template injection

Template injection xảy ra khi input bị coi là **mã nguồn của template** thay vì giá trị dữ liệu. Cần phân biệt:

- **XSS:** dữ liệu được render thành output mà browser diễn giải thành HTML/JavaScript nguy hiểm.
- **Server-side template injection (SSTI):** input được đưa vào template engine phía server như một biểu thức hoặc template source. Engine có thể đánh giá biểu thức trong môi trường server và gây hậu quả vượt ra ngoài browser.
- **Client-side template injection:** dữ liệu không tin cậy được đưa vào một template engine chạy trong browser và được engine xử lý như biểu thức/template source.

Không biên dịch template từ nội dung người dùng. Hãy giữ template source cố định, truyền dữ liệu qua biến đã định danh và giới hạn khả năng của template engine. Nếu sản phẩm có chức năng cho người dùng tạo template, cần thiết kế sandbox, giới hạn helper và quyền truy cập, kiểm soát tài nguyên và threat model riêng cho chức năng đó.

### Markup renderer và rich text

Markdown renderer, WYSIWYG editor, syntax highlighter, email preview và thư viện hiển thị nội dung có thể biến text thành HTML. Khi output được tạo từ nội dung không tin cậy, renderer trở thành một phần của chuỗi xử lý cần đánh giá.

Không giả định Markdown là văn bản thuần sau khi render. Một số cú pháp tạo liên kết, ảnh hoặc HTML; plugin và extension có thể bổ sung hành vi. Cấu hình renderer theo allowlist, tắt raw HTML nếu không cần và sanitize HTML đầu ra bằng thư viện phù hợp. Nếu ứng dụng chỉ cần văn bản, hiển thị bằng `textContent` sẽ giảm đáng kể bề mặt tấn công.

## 5. Template engine: giữ template là mã đáng tin, dữ liệu là giá trị

Template engine có trách nhiệm ghép dữ liệu vào tài liệu. Auto-escaping giúp encode biến theo quy tắc của engine, nhưng hiệu quả phụ thuộc vào engine, cấu hình và ngữ cảnh. Một template có thể có chế độ raw output hoặc đánh dấu giá trị là “safe”; dùng nhầm các tính năng đó có thể vô hiệu hóa escaping.

Ví dụ với cú pháp Handlebars:

~~~handlebars
<p>{{displayName}}</p>
~~~

Cú pháp `{{...}}` mặc định escape HTML trong Handlebars. Cú pháp triple-stash `{{{...}}}` xuất nội dung không escape và chỉ nên dùng cho HTML đã được sanitize theo một chính sách rõ ràng. Cần xác minh hành vi theo engine và cấu hình thực tế; không suy rộng mặc định của một engine sang engine khác.

Các nguyên tắc khi threat model template:

1. **Template source phải đáng tin:** không nối input vào template string rồi compile hoặc render như mã nguồn.
2. **Truyền biến theo API của engine:** truyền dữ liệu dưới dạng context object, không tạo biểu thức template từ chuỗi do người dùng cung cấp.
3. **Giữ auto-escaping bật:** tránh raw output, triple braces, safe-string marker hoặc helper tắt escaping nếu không có lý do và kiểm soát riêng.
4. **Xác định ngữ cảnh:** HTML text, attribute, JavaScript, CSS và URL cần cách xử lý khác nhau. Auto-escaping HTML không tự động bảo vệ mọi ngữ cảnh lồng nhau.
5. **Rà soát helper và partial:** helper tùy chỉnh có thể trả HTML raw; partial có thể dùng cấu hình hoặc ngữ cảnh khác. Xem cả đường đi qua helper, layout và component.
6. **Cập nhật engine:** lỗi parser hoặc sanitizer trong thư viện render có thể ảnh hưởng toàn bộ trang dùng chung.

Ví dụ về sự khác nhau giữa dữ liệu và template source:

~~~js
// Template cố định, giá trị được truyền như dữ liệu.
renderTemplate("Hello {{name}}", { name: userProvidedName });

// Không an toàn: input trở thành template source.
renderTemplate(userProvidedTemplate, context);
~~~

Tên hàm và cú pháp chỉ mang tính minh họa. API thực tế tùy template engine. Ý nghĩa bảo mật là template source phải được kiểm soát như mã; biến truyền vào template phải được xử lý theo ngữ cảnh output.

Auto-escaping cũng không phải cơ chế authorization. Một template có thể hiển thị an toàn một field mà người xem không được phép biết. Hãy kiểm tra quyền trước khi đưa dữ liệu vào context của template, và chỉ truyền những field mà view cần sử dụng.

## 6. Client framework và API DOM

Framework phía client thường escape nội dung text khi render theo cách thông thường. Tuy vậy, framework vẫn cung cấp một số API cho phép chèn HTML raw, gán URL, style hoặc tích hợp thư viện bên ngoài. Những điểm này cần được coi là sink trong threat model.

| Công nghệ/API | Hành vi cần lưu ý | Cách kiểm soát |
|---|---|---|
| React JSX `{value}` trong text | Render giá trị như text và escape ký tự đặc biệt theo cơ chế của React. | Dùng cho text thông thường; tránh `dangerouslySetInnerHTML` với dữ liệu không tin cậy. |
| React `dangerouslySetInnerHTML` | Đưa HTML vào DOM. | Chỉ dùng với HTML đã sanitize theo allowlist; giới hạn component được phép dùng. |
| Vue `{{ value }}` | Nội suy text được escape. | Ưu tiên interpolation; tránh `v-html` với nội dung không tin cậy nếu chưa sanitize. |
| Angular interpolation | Hiển thị text qua cơ chế binding và sanitization theo ngữ cảnh của Angular. | Không bypass bằng `bypassSecurityTrust...` cho dữ liệu tùy ý; kiểm tra ngữ cảnh binding. |
| Svelte `{@html value}` | Chèn HTML raw vào DOM. | Chỉ dùng với nội dung đã sanitize và có chính sách rõ ràng. |
| DOM `textContent` | Đặt nội dung text, không parse thành HTML. | Ưu tiên cho văn bản. |
| DOM `innerHTML` | Parse chuỗi thành HTML và thay đổi DOM. | Tránh với dữ liệu không tin cậy; nếu bắt buộc rich HTML, sanitize trước. |
| `insertAdjacentHTML` / `document.write` | Parse chuỗi như HTML. | Thay bằng API tạo node hoặc loại bỏ sink. |
| `setAttribute` | Hành vi phụ thuộc tên thuộc tính. | Không dùng với tên thuộc tính do người dùng kiểm soát; kiểm tra riêng URL/event/style attributes. |
| `eval` / `new Function` | Diễn giải chuỗi thành JavaScript. | Không truyền dữ liệu không tin cậy; thay bằng cấu trúc dữ liệu và logic tĩnh. |

Ví dụ React: nội dung text được render bình thường, trong khi raw HTML cần chính sách khác:

~~~jsx
function Comment({ text, sanitizedHtml }) {
  return (
    <section>
      <p>{text}</p>
      <div dangerouslySetInnerHTML={{ __html: sanitizedHtml }} />
    </section>
  );
}
~~~

Trong ví dụ, `text` được React render như text. `sanitizedHtml` chỉ được phép truyền vào raw HTML sink nếu nó đã được tạo qua sanitizer đáng tin với allowlist phù hợp và không bị sửa đổi sau khi sanitize. Tên biến `sanitizedHtml` tự nó không chứng minh nội dung an toàn.

Không dựa vào framework để bảo vệ một giá trị sau khi nó rời khỏi cơ chế render mặc định. Ví dụ, dữ liệu đã lấy từ một prop an toàn có thể được nối vào `innerHTML`, truyền cho thư viện Markdown hoặc dùng làm URL. Hãy theo dõi giá trị đến sink cuối cùng.

## 7. JSON, hydration và dữ liệu khởi tạo client

Ứng dụng server-rendered thường gửi dữ liệu ban đầu cùng trang HTML để client hydrate giao diện. Nếu dữ liệu được nhúng vào thẻ script, thuộc tính HTML hoặc một khối bootstrap, nó đi qua cả quy tắc parse của HTML lẫn định dạng dữ liệu.

Các nguyên tắc cần áp dụng:

- Ưu tiên tải dữ liệu qua endpoint JSON có `Content-Type: application/json`, hoặc dùng helper serialize/hydrate được framework hỗ trợ.
- Nếu phải nhúng state vào HTML, dùng serializer chuyên biệt cho đúng vị trí; không nối chuỗi JSON tự tạo vào thẻ script.
- Không serialize toàn bộ entity hoặc session object. Chỉ đưa các field client cần và được phép biết.
- Không đưa access token, refresh token, secret, thông tin nội bộ hoặc dữ liệu cá nhân không cần thiết vào HTML bootstrap.
- Khi client nhận JSON, vẫn coi field là dữ liệu không tin cậy tại sink tiếp theo. JSON parsing không làm cho chuỗi trở thành HTML an toàn.

Cần rà soát cả cache và CDN. Nếu response chứa state theo người dùng nhưng cache nhầm giữa các phiên, dữ liệu có thể bị lộ cho người khác ngay cả khi không có XSS. Kiểm soát cache key, `Cache-Control`, phạm vi cache và nội dung response theo đúng tính chất dữ liệu.

## 8. Phòng vệ nhiều lớp

Kiểm soát chính phải nằm ở cách tạo output và cách dùng sink. Các biện pháp dưới đây hỗ trợ giảm khả năng khai thác và giới hạn tác động khi một lỗi vẫn tồn tại.

### Contextual output encoding và API an toàn

- Dùng template engine auto-escape mặc định; không đánh dấu dữ liệu là safe chỉ để sửa lỗi hiển thị.
- Chọn encoder theo đúng ngữ cảnh HTML text, attribute, URL hoặc script.
- Ưu tiên `textContent`, `createElement`, `append` và các API DOM có cấu trúc.
- Với URL, parse bằng URL API, kiểm tra scheme/host và chỉ cho phép loại đích mà chức năng cần.
- Với CSS, dùng lựa chọn cố định hoặc allowlist thay vì nhận declaration tùy ý.

### Sanitization cho nội dung rich HTML

Nếu sản phẩm cần cho phép người dùng định dạng nội dung, dùng thư viện sanitizer chuyên dụng dựa trên parser HTML. Cấu hình allowlist thẻ, thuộc tính và giao thức URL; loại bỏ script, event handler và cấu trúc không được phép theo chính sách của thư viện. Giữ thư viện cập nhật và kiểm tra cấu hình khi thêm plugin hoặc extension.

Ví dụ minh họa:

~~~js
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href"]
});

container.innerHTML = cleanHtml;
~~~

Đây là ví dụ cho một trường rich text cần HTML. Danh sách cho phép phải phù hợp nghiệp vụ; cần kiểm tra chính sách URL của liên kết và tránh thay đổi chuỗi sau khi sanitize theo cách có thể đưa cú pháp nguy hiểm trở lại. Với văn bản thuần, dùng `textContent` thay vì sanitizer và raw HTML.

### Content Security Policy (CSP)

CSP có thể hạn chế nơi script được tải và cách script được thực thi. Chính sách nên dùng nonce hoặc hash cho script hợp lệ, giới hạn nguồn tải, tránh `unsafe-inline` và `unsafe-eval` khi có thể, và cân nhắc `object-src 'none'`, `base-uri` cùng `frame-ancestors` theo kiến trúc.

CSP là lớp phòng vệ bổ sung. Nó không sửa lỗi output encoding, không làm HTML sink an toàn và không thay thế sanitizer. Cấu hình quá rộng hoặc thêm `unsafe-inline` để khắc phục lỗi có thể làm giảm đáng kể hiệu quả chính sách. Triển khai bằng chế độ report-only trước để quan sát vi phạm, sau đó điều chỉnh và áp dụng enforcement.

### Trusted Types

Với ứng dụng hỗ trợ, Trusted Types có thể yêu cầu các giá trị đưa vào một số DOM injection sink phải đi qua policy được định nghĩa. Điều này giúp phát hiện hoặc chặn luồng chuỗi tùy ý đi vào `innerHTML` và một số sink tương tự.

Trusted Types không thay thế việc thiết kế sink an toàn. Policy tạo `TrustedHTML` phải dùng sanitizer đáng tin và allowlist phù hợp; nếu policy chỉ bọc chuỗi tùy ý thì cơ chế bảo vệ mất ý nghĩa. Xem đây là cách tăng khả năng kiểm soát sink trong ứng dụng lớn.

### Content type và origin cho nội dung do người dùng cung cấp

Response cần đặt `Content-Type` chính xác. Với nội dung không cần browser render như trang HTML, không gửi dưới content type HTML. `X-Content-Type-Options: nosniff` giúp browser không tự suy đoán loại nội dung trong các tình huống hỗ trợ. File do người dùng tải lên hoặc nội dung HTML không đáng tin có thể được phục vụ từ origin riêng biệt, không chia sẻ cookie xác thực với ứng dụng chính. Khi download, cân nhắc `Content-Disposition: attachment`.

## 9. Ví dụ phân tích threat model

Giả sử một ứng dụng hỗ trợ người dùng đăng bình luận. Bình luận được lưu trong database, backend trả về trang HTML qua template engine và một widget phía client cũng dùng API để cập nhật danh sách bình luận.

**Tài sản cần bảo vệ:** phiên đăng nhập, dữ liệu tài khoản, thông tin riêng tư và khả năng thực hiện thao tác trong origin của ứng dụng.

**Tác nhân và quyền:** người dùng đã đăng nhập có thể gửi bình luận; người xem có thể là người dùng khác hoặc nhân viên hỗ trợ; một số trang hiển thị bình luận trong khu vực quản trị.

**Đường đi dữ liệu:**

~~~text
Người viết bình luận
       |
       v
Request / API
       |
       v
Validation và lưu database
       |
       +--------------------------+
       |                          |
       v                          v
Server template                JSON API
       |                          |
       v                          v
HTML response                 Client widget
       |                          |
       v                          v
Browser HTML parser           DOM update
       |                          |
       +------------+-------------+
                    |
                    v
             Người xem trang
~~~

**Các câu hỏi cần kiểm tra:**

- Template có auto-escape khi render bình luận không?
- Trang quản trị có dùng cùng template hoặc một component raw HTML khác không?
- Widget có đưa field từ JSON vào `innerHTML` hoặc thư viện Markdown không?
- Nếu bình luận hỗ trợ rich text, sanitizer có dùng cùng chính sách trên mọi đường hiển thị không?
- API có trả field nhạy cảm không cần cho widget không?
- Cache có thể phục vụ bình luận hoặc state của một người dùng sang phiên khác không?

**Kiểm soát thiết kế:**

1. Xác thực kiểu và giới hạn độ dài bình luận tại API; kiểm tra quyền tạo/sửa/xóa riêng biệt.
2. Nếu bình luận là text, lưu nội dung và render qua auto-escaping hoặc `textContent`.
3. Nếu hỗ trợ rich text, dùng một sanitizer chuyên dụng với allowlist được phê duyệt trước khi đưa vào raw HTML sink.
4. Đảm bảo mọi view, kể cả trang quản trị và widget, đều tuân theo chính sách output tương ứng.
5. Dùng DTO cho JSON response và không trả dữ liệu nội bộ.
6. Áp dụng CSP phù hợp, theo dõi vi phạm và kiểm tra các DOM sink trong mã client.

Threat model này cho thấy một source có thể đi đến nhiều sink. Chỉ sửa template server có thể chưa đủ nếu widget client có một đường render độc lập.

## 10. Cách kiểm thử đường đi output

Kiểm thử nên xác minh cả giá trị được render và ngữ cảnh mà browser/client nhận được. Có thể thực hiện trong môi trường kiểm thử với dữ liệu vô hại có ký tự đặc biệt và marker dễ nhận diện.

- **Kiểm thử HTML text:** nhập một chuỗi chứa ký tự cần encode như dấu nhỏ hơn, dấu lớn hơn, dấu nháy và dấu và; xác minh browser hiển thị chúng như văn bản, không tạo phần tử ngoài dự kiến.
- **Kiểm thử attribute:** dùng marker có dấu nháy trong giá trị; xác minh thuộc tính vẫn nằm trong đúng phần tử và không sinh thuộc tính mới.
- **Kiểm thử URL:** thử scheme và host ngoài allowlist trong môi trường test; xác minh ứng dụng từ chối hoặc loại bỏ liên kết theo chính sách.
- **Kiểm thử script/bootstrap:** dùng dữ liệu có ký tự phân cách HTML/JSON; xác minh state được serialize và parse đúng, không làm thay đổi cấu trúc tài liệu.
- **Kiểm thử DOM:** rà soát nguồn dữ liệu như query string, fragment, storage và API response đến các sink `innerHTML`, `insertAdjacentHTML`, `document.write`, `eval` hoặc API tương đương.
- **Kiểm thử template:** xác minh input không thể trở thành template source; kiểm tra raw output, helper, partial và chế độ auto-escaping.
- **Kiểm thử rich text:** xác minh thẻ, thuộc tính và URL ngoài allowlist bị loại bỏ theo chính sách; kiểm tra cả nội dung đã lưu từ trước và nội dung mới.
- **Kiểm thử phân quyền và rò rỉ:** bảo đảm người xem chỉ nhận dữ liệu được phép, kể cả qua hydration state, API response, cache và trang quản trị.

Trong review code, tìm các sink và API nhạy cảm rồi lần ngược về nguồn dữ liệu. Có thể tìm các từ khóa như `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `dangerouslySetInnerHTML`, `v-html`, `{@html}`, `eval`, `new Function`, raw template output và các helper đánh dấu safe. Kết quả tìm kiếm chỉ là điểm bắt đầu: cần xem giá trị có thực sự không tin cậy hay không, sanitizer nào được áp dụng, và có biến đổi sau sanitize hay không.

## 11. Checklist threat modeling

- [ ] Đã xác định ai có thể tạo hoặc sửa dữ liệu được đưa vào output.
- [ ] Đã lần theo dữ liệu từ source qua mọi transformation đến sink cuối cùng.
- [ ] Đã xác định browser, template engine, framework, Markdown renderer và thư viện nào diễn giải dữ liệu.
- [ ] Đã phân loại từng vị trí output: HTML text, attribute, JavaScript, CSS, URL, JSON hoặc template source.
- [ ] Template source được kiểm soát; input chỉ được truyền như giá trị dữ liệu.
- [ ] Auto-escaping được bật và không có raw output hoặc safe marker không cần thiết.
- [ ] Client dùng API DOM an toàn; raw HTML sink có sanitizer và allowlist phù hợp.
- [ ] URL được parse và kiểm tra scheme/host theo chính sách; dữ liệu không thể tạo event handler.
- [ ] JSON/hydration được serialize an toàn cho ngữ cảnh HTML và chỉ chứa field cần thiết.
- [ ] Rich text/Markdown được render theo cấu hình hạn chế và sanitize khi tạo HTML.
- [ ] CSP, Trusted Types, content type và origin được dùng như các lớp phòng vệ phù hợp.
- [ ] API, cache và các view quản trị không làm lộ dữ liệu hoặc tạo thêm sink ngoài dự kiến.
- [ ] Có kiểm thử cho các ngữ cảnh output và kiểm tra lại khi thay đổi template, framework hoặc thư viện render.

## 12. Kết luận

Output trở thành điểm tấn công khi dữ liệu không tin cậy đi vào cú pháp mà browser, template engine hoặc client diễn giải. Threat model cần theo dõi nguồn dữ liệu, ranh giới tin cậy, từng bước biến đổi và sink cuối cùng. Hãy giữ template source cố định, dùng auto-escaping và output encoding đúng ngữ cảnh, ưu tiên API DOM an toàn, sanitize khi thật sự cần rich HTML, kiểm soát URL và bảo vệ dữ liệu bootstrap/JSON. CSP, Trusted Types, content type và origin riêng giúp giảm rủi ro còn lại. Đánh giá mọi đường hiển thị của cùng một dữ liệu, vì server template, client widget và trang quản trị có thể tạo ra các sink khác nhau.
