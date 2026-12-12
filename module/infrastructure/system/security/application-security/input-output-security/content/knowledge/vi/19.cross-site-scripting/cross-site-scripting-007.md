# Coverage của mọi output point quan trọng hơn một filter chung

Bài học thuộc phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, trong chương **Cross-site scripting**. Phạm vi này thiết kế kiểm soát dữ liệu không tin cậy khi đi vào và đi ra khỏi ứng dụng; phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Các kiểm soát giúp phòng chống injection và XSS, xử lý tệp nguy hiểm, đồng thời hạn chế rò rỉ dữ liệu qua log, API và shell.

Một ứng dụng có thể nhận một giá trị từ biểu mẫu, lưu nó vào database, rồi hiển thị ở nhiều nơi: trang hồ sơ, trang quản trị, email, thông báo, API, dashboard hoặc nội dung do JavaScript tạo trong trình duyệt. Mỗi nơi là một **output point** với parser và ngữ cảnh riêng. Một giá trị được hiển thị an toàn ở trang này vẫn có thể gây XSS ở trang khác nếu được đưa vào innerHTML, thuộc tính sự kiện, URL hoặc một template không escape.

Vì vậy, phòng thủ hiệu quả cần bao phủ mọi đường đi từ nguồn dữ liệu đến sink. Một filter chung ở đầu vào không thể biết trước dữ liệu sẽ được sử dụng trong HTML text, HTML attribute, JavaScript, CSS, URL, JSON, log hay shell. **Kiểm soát tại từng output point, theo đúng parser đích, quan trọng hơn việc cố làm sạch mọi dữ liệu bằng một filter duy nhất.**

## 1. Tư duy source-to-sink: dữ liệu đi từ đâu và kết thúc ở đâu?

Trong threat model XSS, hãy theo dõi cả nguồn dữ liệu (source), các bước biến đổi và điểm sử dụng cuối cùng (sink). Nguồn không chỉ là form do người dùng gửi. Dữ liệu từ database, cache, message queue, webhook, tệp tải lên, nội dung nhập từ hệ thống đối tác hoặc API nội bộ cũng có thể không đáng tin.

Một số source phổ biến:

- Trường form, query parameter, path parameter, header, cookie và nội dung request.
- Dữ liệu đã lưu trong database, kể cả dữ liệu do phiên bản ứng dụng cũ tạo ra.
- Nội dung từ webhook, message queue, dịch vụ bên thứ ba hoặc import file.
- Tên tệp, metadata, nội dung rich text, SVG và tài liệu được chuyển đổi.
- Dữ liệu được client cache, local storage hoặc nhận từ API rồi render lại.

Một số sink quan trọng:

- Server-side template render HTML text hoặc HTML attribute.
- DOM API như innerHTML, outerHTML, insertAdjacentHTML và document.write.
- JavaScript inline, event-handler attribute và các API biến chuỗi thành mã.
- URL trong href, src, redirect hoặc resource loader.
- CSS selector, property name, property value và stylesheet động.
- HTML rich text, SVG, iframe srcdoc và nội dung tải lên được browser hiển thị.
- JSON API mà client có thể đưa trường chuỗi vào DOM.
- Email HTML, trang quản trị, dashboard, PDF preview hoặc màn hình hỗ trợ.

Log, shell và SQL cũng là output sink có rủi ro injection hoặc rò rỉ, nhưng không phải tất cả đều là XSS. Hãy phân loại đúng parser đích để chọn kiểm soát: output encoding cho HTML, parameterized query cho SQL, process API với argument tách biệt cho shell, và log có cấu trúc với dữ liệu nhạy cảm được loại bỏ.

## 2. Vì sao một filter chung không thể bảo vệ mọi output point?

Một filter chung thường cố xóa hoặc thay thế một số ký tự như dấu ngoặc nhọn, dấu nháy, từ khóa script hoặc chuỗi có vẻ nguy hiểm. Cách làm này có ba vấn đề chính.

Thứ nhất, filter không biết context đích. Ký tự có ý nghĩa trong HTML text không nhất thiết có cùng ý nghĩa trong JavaScript string, CSS selector, URL component hoặc shell argument. Một chuỗi đã được HTML-escape không vì thế trở thành JavaScript-safe hoặc URL-safe.

Thứ hai, dữ liệu có thể hợp lệ ở đầu vào nhưng được sử dụng ở nhiều context. Dấu nháy, dấu <, &, hoặc Unicode có thể là nội dung hợp lệ của tên, bài viết hoặc mô tả. Xóa chúng ở đầu vào làm hỏng dữ liệu mà vẫn không bảo đảm an toàn ở mọi sink. Nếu sau này giá trị được đưa vào một context khác, filter cũ có thể không phù hợp.

Thứ ba, không thể dự đoán hết các output point trong tương lai. Một trường hiện chỉ hiển thị ở trang người dùng có thể được thêm vào trang quản trị, email, export hoặc API. Nếu chỉ dựa vào filter lúc nhập, sink mới có thể vô tình sử dụng dữ liệu theo cách không an toàn.

| Cách làm không hiệu quả | Vấn đề | Cách tiếp cận phù hợp |
|---|---|---|
| Xóa ký tự đặc biệt ở đầu vào | Làm hỏng dữ liệu hợp lệ và không xử lý được mọi parser | Validation theo hợp đồng; giữ dữ liệu gốc đã kiểm tra |
| Dùng một sanitize() cho HTML, JS, URL và CSS | Mỗi context có grammar riêng | Encoder/API chuyên dụng tại sink |
| Chỉ kiểm tra trang public | Admin, email, preview hoặc client DOM có thể là sink khác | Lập inventory mọi output point |
| Encode khi lưu database | Giá trị bị gắn với một context và dễ double-encode | Encode sát điểm xuất dữ liệu |
| Tin dữ liệu từ database là an toàn | Database có thể chứa dữ liệu từ nguồn không tin cậy | Duy trì nhãn không tin cậy xuyên suốt vòng đời |
| Chỉ dựa vào WAF hoặc CSP | Không bao phủ lỗi logic ở mọi sink và có thể cấu hình thiếu | Phòng thủ tại ứng dụng, CSP là lớp bổ sung |

## 3. Lập inventory output point trước khi chọn biện pháp

Hãy lập danh sách theo chức năng và luồng dữ liệu, không chỉ theo route. Một trang có thể render nhiều fragment; một API có thể được nhiều client sử dụng; một trường dữ liệu có thể xuất hiện ở cả giao diện người dùng lẫn giao diện quản trị.

Một bảng inventory hữu ích gồm:

| Trường cần ghi | Câu hỏi |
|---|---|
| Source | Dữ liệu đến từ form, database, webhook, upload, API hay nguồn nào? |
| Data field | Trường nào được truyền đi, có thể chứa dữ liệu không tin cậy nào? |
| Transform | Có parse, canonicalize, validation, sanitize hoặc mapping nào trước sink? |
| Output point | Trang, component, template, API consumer, email hay worker nào sử dụng dữ liệu? |
| Sink | API hoặc vị trí cú pháp cuối cùng là gì? |
| Context | HTML text, attribute, JS, CSS, URL, JSON, rich HTML hay context khác? |
| Control | Encoder, serializer, sanitizer, allowlist hoặc API an toàn nào được dùng? |
| Owner/test | Ai sở hữu output point và test nào chứng minh kiểm soát hoạt động? |

Sơ đồ đơn giản:

~~~mermaid
flowchart TD
  A[Form / API / Upload / Partner] --> B[Parse and validate]
  B --> C[Store original validated data]
  C --> D1[Public profile template]
  C --> D2[Admin dashboard]
  C --> D3[Email renderer]
  C --> D4[JSON API]
  C --> D5[Client-side component]
  D1 --> E1[HTML text/attribute encoding]
  D2 --> E2[HTML encoding + authorization]
  D3 --> E3[Email HTML encoding]
  D4 --> E4[JSON serialization]
  D5 --> E5[textContent / safe DOM API]
~~~

Một source có thể đi tới nhiều sink; mỗi sink cần một quyết định kiểm soát riêng. Một output point có thể nhận dữ liệu từ nhiều source; tất cả các source đều phải được xem xét. Inventory nên được cập nhật khi thêm route, template, component, email, export hoặc tích hợp mới.

## 4. Phân loại output point theo context

Không chọn encoder chỉ dựa vào tên trường hoặc nguồn dữ liệu. Hãy nhìn vị trí chính xác mà dữ liệu được đặt vào.

| Output context | Ví dụ sink | Kiểm soát ưu tiên |
|---|---|---|
| HTML text | Nội dung paragraph, heading, label | Template auto-escape hoặc DOM textContent |
| HTML attribute thông thường | title, value, aria-label | Attribute cố định, có quote và encoder attribute phù hợp |
| Event-handler attribute | onclick, onerror, onload | Không đưa dữ liệu vào; dùng addEventListener() hoặc function reference |
| URL | Query parameter, path segment, href, src, redirect | URL API, encode từng component, allowlist scheme/host/origin; HTML-encode attribute ở lớp ngoài |
| JavaScript | Script block, inline expression | Tránh nhúng; lấy dữ liệu qua JSON API; nếu bắt buộc, dùng serializer cho HTML-script context |
| CSS | Selector, property name/value, style block | CSSOM, property cố định, value validation/allowlist; tránh ghép stylesheet |
| Rich HTML | Bình luận có định dạng, nội dung CMS | Sanitizer HTML dựa trên parser với allowlist |
| JSON | API response hoặc bootstrap data | JSON serializer và Content-Type đúng; client render theo context riêng |
| SVG / srcdoc | SVG inline hoặc iframe document | Tránh đưa chuỗi không tin cậy vào; sanitizer chuyên dụng hoặc cô lập origin |

Một context lồng nhau cần xử lý từng lớp. Ví dụ URL trong thuộc tính href vừa cần URL component encoding và kiểm tra chính sách URL, vừa cần HTML attribute encoding. HTML auto-escape không thay thế kiểm tra scheme; URL encoding không bảo vệ dấu nháy của HTML attribute.

## 5. HTML text và HTML attribute

Với HTML text, ưu tiên template engine có auto-escaping bật hoặc DOM textContent:

~~~js
nameElement.textContent = profile.displayName;
commentElement.textContent = profile.comment;
~~~

Với HTML attribute, giữ tên thuộc tính cố định, đặt giá trị trong dấu nháy và dùng cơ chế attribute escaping của template engine:

~~~html
<span title="{{ helpText }}">{{ displayName }}</span>
~~~

Không tạo tên attribute từ dữ liệu và không dùng thuộc tính sự kiện để truyền hành vi. Auto-escaping HTML text/attribute không có nghĩa mọi attribute đều là sink an toàn. href và src cần kiểm tra URL; style là CSS context; srcdoc là một tài liệu HTML khác; onclick là JavaScript context.

Tránh các API nhận chuỗi HTML như innerHTML, outerHTML, insertAdjacentHTML và document.write nếu chỉ cần hiển thị văn bản. Nếu cần rich HTML, dùng sanitizer được duy trì, giới hạn thẻ/attribute/protocol và đưa kết quả vào đúng HTML context mà sanitizer hỗ trợ.

## 6. DOM-based XSS: output point xuất hiện sau khi tải trang

Không phải mọi XSS đều đến từ server-side template. DOM-based XSS có thể xảy ra khi JavaScript đọc dữ liệu từ URL, fragment, storage, message hoặc API rồi đưa vào sink nguy hiểm.

Ví dụ không an toàn:

~~~js
const query = new URLSearchParams(location.search).get("q");
resultsElement.innerHTML = query;
~~~

Nguồn là query parameter; sink là innerHTML; browser parse giá trị thành HTML. Cách sửa cho trường hợp hiển thị văn bản:

~~~js
const query = new URLSearchParams(location.search).get("q") ?? "";
resultsElement.textContent = query;
~~~

Nếu cần tạo cấu trúc DOM, hãy tạo node và đặt dữ liệu bằng text API:

~~~js
const item = document.createElement("li");
item.textContent = query;
listElement.append(item);
~~~

Rà soát cả các đường dữ liệu gián tiếp: router chuyển query vào state, state đi vào component, component gọi helper render HTML. Một source có thể qua nhiều hàm trước khi tới sink; review cần theo luồng dữ liệu chứ không chỉ tìm chuỗi trong một file.

## 7. JavaScript, JSON và bootstrap data

Không nối dữ liệu vào mã JavaScript inline. Ưu tiên tải dữ liệu qua API JSON, parse thành object và dùng API an toàn để hiển thị:

~~~js
const response = await fetch("/api/profile");
if (!response.ok) {
  throw new Error("Không tải được hồ sơ");
}

const profile = await response.json();
profileName.textContent = profile.displayName;
~~~

JSON serializer bảo đảm cú pháp JSON hợp lệ, nhưng JSON không tự làm an toàn cách client sử dụng giá trị. Nếu client gán một trường JSON vào innerHTML, XSS vẫn có thể xảy ra. Vì thế inventory phải bao gồm cả API response và các consumer của API, không dừng ở server trả JSON.

Nếu cần nhúng bootstrap data trong HTML, dùng cơ chế framework hoặc serializer được thiết kế cho đúng HTML-script context. JSON.stringify() riêng lẻ không phải cam kết an toàn cho mọi vị trí trong thẻ script vì parser HTML xử lý ranh giới script trước JavaScript parser. Tránh dùng eval, Function() hoặc setTimeout(string) để chuyển dữ liệu thành mã.

## 8. URL và CSS là những output point riêng

### URL

Khi tạo URL, dùng API URL và encode từng thành phần:

~~~js
const target = new URL("/search", window.location.origin);
target.searchParams.set("q", searchTerm);
searchLink.href = target.toString();
~~~

Nếu URL đích do người dùng cung cấp, parse thành cấu trúc và allowlist scheme, hostname hoặc origin. Không dựa vào HTML escaping hoặc kiểm tra prefix chuỗi để ngăn open redirect. Nếu URL nằm trong HTML href, template engine vẫn phải escape giá trị ở lớp attribute.

### CSS

Không nối dữ liệu vào selector, property name, style block hoặc declaration tùy ý. Giữ selector và property name cố định; validate property value theo kiểu và miền của property. Dùng class allowlist hoặc CSSOM:

~~~js
const classByTheme = new Map([
  ["ocean", "theme-ocean"],
  ["forest", "theme-forest"]
]);

const selectedClass = classByTheme.get(theme);
if (selectedClass) {
  card.classList.add(selectedClass);
}
~~~

CSS.escape() chỉ dành cho CSS identifier component trong selector, không phải encoder CSS tổng quát. CSS.supports() xác nhận cú pháp được browser hỗ trợ chứ không chứng minh giá trị được nghiệp vụ cho phép.

## 9. Rich HTML, SVG và nội dung do người dùng tạo

Khi sản phẩm cần rich text, không thể chỉ hiển thị mọi nội dung bằng text node. Hãy dùng HTML sanitizer dựa trên parser, allowlist thẻ và thuộc tính cần thiết, loại bỏ event-handler attribute và kiểm tra URL scheme.

Ví dụ dùng DOMPurify:

~~~js
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});
contentElement.innerHTML = cleanHtml;
~~~

Ví dụ giả định thư viện đã được cập nhật và cấu hình đúng. Không sửa chuỗi sau khi sanitize bằng cách nối thêm markup hoặc attribute. Kết quả sanitizer chỉ được sử dụng trong HTML context phù hợp; nó không an toàn cho JavaScript, CSS, URL, SQL hoặc shell.

SVG và HTML tải lên cần chính sách riêng vì có thể chứa cấu trúc chủ động hoặc tham chiếu tài nguyên. Kiểm tra nội dung bằng parser phù hợp, cân nhắc rasterize hoặc phục vụ từ origin tách biệt, không render trực tiếp tệp không tin cậy trong origin có quyền của ứng dụng. iframe srcdoc cũng là một HTML document context riêng; không đưa dữ liệu thô vào đó.

## 10. Các output point ngoài trang web chính

Inventory thường bỏ sót những nơi không nằm trong luồng trang chính:

- **Trang quản trị:** nhân viên có quyền cao xem nội dung do người dùng tạo; một XSS ở đây có thể ảnh hưởng phiên quản trị.
- **Email HTML:** email client có parser và chính sách riêng; dùng template email escape phù hợp, không giả định browser template có thể dùng nguyên trạng.
- **Thông báo và preview:** toast, modal, tooltip, rich preview hoặc màn hình xem trước có thể sử dụng DOM sink khác.
- **Export và tài liệu:** HTML/PDF report có thể render dữ liệu thành markup; CSV/Excel export có rủi ro công thức (CSV injection), cần kiểm soát riêng theo định dạng.
- **API và ứng dụng khác:** service trả JSON có thể được consumer khác render thành HTML hoặc template; cần xác định trách nhiệm ở cả producer lẫn consumer.
- **Log và công cụ hỗ trợ:** log viewer hoặc dashboard có thể render log field như HTML; log cần cấu trúc, giới hạn và escape tại giao diện xem log.

Không gộp mọi rủi ro này thành XSS. Hãy xác định parser cuối cùng: browser HTML, email renderer, spreadsheet, shell, SQL engine hay log viewer. Dùng kiểm soát tương ứng và ghi rõ output owner.

## 11. Vì sao encode tại sink, không encode một lần khi nhập?

Một trường displayName có thể được sử dụng trong HTML text, HTML attribute, JSON API, email, log và báo cáo. Mỗi context cần biểu diễn khác nhau. Nếu lưu HTML-escaped text trong database, khi đưa vào JSON hoặc attribute, dữ liệu có thể bị double-encode hoặc xử lý sai.

Quy trình phù hợp:

1. Parse đầu vào bằng parser đúng định dạng và giới hạn kích thước/cấu trúc.
2. Canonicalize khi cần để thống nhất biểu diễn.
3. Validate kiểu, miền giá trị và quy tắc nghiệp vụ.
4. Lưu dữ liệu gốc đã validation, duy trì nguồn gốc và mức độ tin cậy.
5. Tại mỗi output point, chọn API/encoder/sanitizer phù hợp với sink cụ thể.
6. Kiểm tra quyền truy cập và chỉ xuất các trường cần thiết.

Validation không phải output encoding. Sanitization không phải bộ escape đa ngữ cảnh. Nếu nội dung rich HTML được lưu sau khi sanitize, phải quản lý rõ chính sách sanitizer và chỉ render ở context tương ứng; không coi nhãn “đã sanitize” là an toàn ở mọi nơi.

## 12. Thiết kế thư viện và quy trình để không bỏ sót sink

Một nhóm phát triển có thể xây dựng các helper tập trung, nhưng helper phải mô tả rõ context:

- renderHtmlText(value) hoặc cơ chế auto-escape của template cho HTML text.
- setText(node, value) dùng textContent.
- buildUrl(base, params) dùng URL API và chính sách allowlist.
- sanitizeRichHtml(value) dùng sanitizer HTML có cấu hình được review.
- setThemeClass(node, theme) ánh xạ lựa chọn sang class allowlist.
- serializeApiResponse(dto) dùng JSON serializer và response schema.

Tránh API mơ hồ như sanitize(value), safeString(value) hoặc cleanInput(value) nếu không nói rõ output context. Tên helper và kiểu dữ liệu nên làm rõ sink được phép. Không tạo một wrapper tự động escape theo phỏng đoán từ chuỗi; khi context không xác định, cần thay đổi cách gọi để sink được xác định tường minh.

Trong review code, coi các API sau là điểm cần rà soát nguồn dữ liệu:

| Nhóm | Ví dụ cần tìm |
|---|---|
| HTML parser sink | innerHTML, outerHTML, insertAdjacentHTML, document.write |
| JavaScript execution | eval, Function, setTimeout/setInterval nhận chuỗi, inline handler |
| DOM attributes | setAttribute, .href, .src, .srcdoc, .style |
| Selector/CSS | querySelector, style.setProperty, thẻ style, template literal CSS |
| Template bypass | safe, raw, unescaped, Html.Raw, th:utext, triple braces |
| Rich content | HTML sanitizer, Markdown renderer, SVG/document preview |

Tìm kiếm mã nguồn chỉ giúp lập danh sách ban đầu. Cần kiểm tra data flow và xác minh mỗi sink có thể nhận dữ liệu nào, encoder nào được áp dụng và liệu có đường đi nào bypass helper.

## 13. Kiểm thử coverage của mọi output point

Kiểm thử một filter hoặc một trang mẫu không chứng minh toàn ứng dụng an toàn. Mỗi output point trong inventory cần có test hoặc bằng chứng review. Test nên xác nhận cả giá trị hiển thị, cấu trúc DOM và side effect của browser.

Một chiến lược thực tế:

1. **Tạo corpus dữ liệu thử:** gồm ký tự đặc biệt HTML, dấu nháy, Unicode, chuỗi giống markup, URL và giá trị biên theo hợp đồng.
2. **Gắn corpus với từng source:** form, database fixture, webhook fixture, upload metadata và API response.
3. **Chạy qua mọi output point:** public page, admin, email, preview, client component, API consumer và export.
4. **Kiểm tra đúng context:** HTML text/attribute, JavaScript, URL, CSS, rich HTML hoặc định dạng khác.
5. **Kiểm tra browser/renderer:** DOM không có node/attribute ngoài dự kiến; không phát sinh request ngoài chính sách; không có mã chạy từ dữ liệu.
6. **Lưu regression test:** khi thêm sink hoặc thay framework, template engine, sanitizer hay component, cập nhật inventory và test tương ứng.

Ma trận ví dụ:

| Output point | Context/sink | Kiểm soát mong đợi | Bằng chứng |
|---|---|---|---|
| Trang hồ sơ public | HTML text | Auto-escape hoặc textContent | Text hiển thị nguyên nghĩa, DOM không phát sinh node mới |
| Trang admin | HTML text/attribute | Cùng quy tắc context; quyền truy cập được kiểm tra | Fixture từ user không tạo markup hoặc handler |
| Link tìm kiếm | URL trong href | URL API, allowlist nếu cần, attribute escaping | Scheme/host đúng, query được encode |
| Component phía client | DOM sink | textContent/DOM API | Không dùng innerHTML cho chuỗi dữ liệu |
| API profile | JSON | JSON serializer và DTO | JSON parse được, không có trường bí mật |
| Email HTML | HTML email | Encoder/template dành cho email | Preview email không tạo markup ngoài dự kiến |
| Rich text editor | HTML rich text | Sanitizer allowlist | Không còn handler/element/protocol bị cấm |
| Dashboard log | Log viewer HTML | Structured logging và escape tại viewer | Log field hiển thị như text |

Coverage có thể được theo dõi bằng trạng thái cho từng output point: đã xác định source, đã xác định context, đã có control, đã có test, owner và ngày rà soát. Sink chưa có owner hoặc chưa có test cần được xử lý trước khi coi inventory hoàn chỉnh.

## 14. Content Security Policy và phòng thủ nhiều lớp

Content Security Policy (CSP) có thể hạn chế script được phép thực thi, giảm tác động của một số lỗi XSS còn sót lại. Chính sách nghiêm ngặt thường tránh inline script và event handler, dùng nonce/hash cho script cần thiết và giới hạn nguồn tải.

CSP không thay thế output encoding tại từng sink. Một policy có thể bị nới lỏng để tương thích ứng dụng, có thể không bao phủ mọi loại injection và không sửa lỗi logic khi dữ liệu được đưa vào DOM. Hãy triển khai CSP như lớp bổ sung sau khi đã giảm dangerous sink, đồng thời theo dõi báo cáo vi phạm và kiểm thử enforcement.

Các lớp hỗ trợ khác gồm:

- Validation và authorization ở server.
- Template auto-escaping và DOM API an toàn.
- Sanitizer HTML được duy trì cho rich content.
- URL allowlist, response schema và giới hạn trường API.
- Cookie HttpOnly, Secure, SameSite phù hợp với mô hình session.
- Giảm quyền của tài khoản, service và origin chứa nội dung người dùng.
- Log có cấu trúc, che dữ liệu nhạy cảm và giới hạn quyền xem.

Không lớp nào thay thế việc biết dữ liệu đi tới output point nào và parser cuối cùng sẽ hiểu nó ra sao.

## 15. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ có một filter ở input | Không biết context đích và không bao phủ sink mới | Lập source-to-sink inventory và kiểm soát tại output |
| Chỉ kiểm tra trang public | Bỏ sót admin, email, preview, API consumer | Rà soát mọi output point và owner |
| Chỉ test template server-side | Bỏ sót DOM-based XSS trong JavaScript client | Test DOM sink và browser |
| Dùng HTML escape cho URL/JS/CSS | Sai grammar của parser đích | Encoder/API theo context; tránh dangerous context |
| Đánh dấu mọi dữ liệu database là safe | Database lưu dữ liệu có nguồn gốc không tin cậy | Giữ provenance và encode tại sink |
| Chỉ serialize JSON ở server rồi kết luận an toàn | Client có thể đưa JSON string vào HTML parser | Kiểm thử cả consumer và DOM rendering |
| Dùng sanitizer HTML cho mọi context | Sanitizer chỉ có phạm vi HTML theo cấu hình | Dùng đúng sanitizer/encoder cho sink |
| Không cập nhật inventory khi thêm feature | Output point mới không có control/test | Đưa inventory vào checklist thiết kế và review |

## 16. Checklist review

- [ ] Đã liệt kê mọi source không tin cậy và đường truyền dữ liệu qua hệ thống.
- [ ] Đã lập inventory output point theo tính năng, template, component và consumer.
- [ ] Mỗi sink có parser/context được xác định rõ.
- [ ] HTML text/attribute dùng auto-escape hoặc DOM API phù hợp.
- [ ] Event handler, inline script và các sink thực thi chuỗi không nhận dữ liệu không tin cậy.
- [ ] URL được parse, encode component và kiểm tra scheme/host/origin theo chính sách.
- [ ] CSS selector/property/value được xử lý theo đúng CSS grammar và allowlist.
- [ ] JSON dùng serializer; client consumer render theo context an toàn.
- [ ] Rich HTML/SVG được xử lý bằng chính sách chuyên dụng và origin phù hợp.
- [ ] Admin, email, preview, export, dashboard và log viewer đã được rà soát.
- [ ] Không dựa vào một filter chung hoặc encode dữ liệu trước khi lưu.
- [ ] Mỗi output point có control, test, owner và regression coverage.
- [ ] CSP và các lớp phòng thủ bổ sung được kiểm thử, không dùng thay cho kiểm soát tại sink.

## Kết luận

Một filter chung không thể bảo vệ mọi cách dữ liệu được sử dụng. Dữ liệu không tin cậy có thể đi từ cùng một source tới nhiều output point, mỗi nơi có parser và context khác nhau. Phòng thủ XSS cần inventory source-to-sink đầy đủ, xác định từng output point trong server template, client DOM, API consumer, admin, email và preview, rồi áp dụng encoder/API hoặc sanitizer đúng context. Lưu dữ liệu gốc đã validation, encode sát sink, tránh dangerous sink và kiểm thử toàn bộ đường render. Coverage của mọi output point tạo ra bằng chứng bảo vệ thực tế; một filter chung chỉ tạo cảm giác rằng dữ liệu đã được xử lý.
