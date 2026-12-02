# Nội dung lưu trữ khi hiển thị trên trình duyệt (Stored output)

Stored output là nội dung được ứng dụng lưu lại rồi hiển thị cho người dùng trong trình duyệt ở một thời điểm sau đó. Nội dung có thể đến từ biểu mẫu, bình luận, hồ sơ, tin nhắn, tên tệp, mô tả sản phẩm, CMS, ticket hỗ trợ, log vận hành hoặc dữ liệu đồng bộ từ hệ thống khác. Vì dữ liệu có thể được tạo bởi người dùng, nhân viên, đối tác hoặc tiến trình tự động, ứng dụng không được mặc định rằng nội dung đã lưu là an toàn để đưa vào HTML hoặc DOM.

Rủi ro tiêu biểu là **stored cross-site scripting (stored XSS)**: dữ liệu có nội dung không an toàn được lưu, sau đó được đưa vào trang mà trình duyệt diễn giải như mã hoặc markup có thể thực thi. Khác với lỗi chỉ xuất hiện trong một request, nội dung độc hại có thể tồn tại lâu, được hiển thị cho nhiều người và xuất hiện trong nhiều màn hình, kể cả dashboard quản trị hoặc hệ thống hỗ trợ. Người xem có thể là người có quyền cao hơn người tạo nội dung, khiến tác động lan rộng.

Bảo vệ stored output cần kết hợp kiểm soát nguồn dữ liệu, quy tắc lưu trữ, output encoding theo đúng ngữ cảnh, HTML sanitization khi nghiệp vụ thực sự cần rich text, API DOM an toàn, chính sách trình duyệt và kiểm thử tất cả nơi nội dung được hiển thị. Bài học này trình bày cách kiểm kê luồng dữ liệu lưu trữ, nhận diện điểm render, chọn cơ chế bảo vệ phù hợp và theo dõi thay đổi trong bề mặt browser.

## 1. Stored output là gì?

Stored output là dữ liệu đã được ghi vào một kho hoặc hệ thống trung gian rồi được đọc lại để tạo giao diện hoặc tài liệu cho người dùng. Kho lưu trữ có thể là database, object storage, search index, cache, message store, CMS, log platform hoặc hệ thống của nhà cung cấp.

Ví dụ:

- Bình luận và đánh giá do khách hàng gửi.
- Tên hiển thị, địa chỉ, mô tả hồ sơ và nội dung giới thiệu.
- Nội dung bài viết, trang trợ giúp hoặc thông báo trong CMS.
- Ticket, ghi chú nội bộ và tệp đính kèm trong hệ thống hỗ trợ.
- Tên tệp, metadata ảnh, mô tả tài liệu và nội dung OCR.
- Dữ liệu nhập từ CSV, webhook, API đối tác hoặc đồng bộ directory.
- Log, audit event và thông tin lỗi được hiển thị trong dashboard.
- Nội dung Markdown, HTML hoặc rich text được lưu để chỉnh sửa sau này.

Điểm chung là dữ liệu không nhất thiết được tạo bởi ứng dụng đáng tin cậy. Một bản ghi trong database chỉ chứng minh dữ liệu đã được lưu; nó không chứng minh dữ liệu an toàn khi trình duyệt diễn giải.

## 2. Stored XSS và các dạng lỗi liên quan

Stored XSS xảy ra khi ứng dụng lưu dữ liệu không tin cậy rồi hiển thị dữ liệu đó trong trình duyệt mà không áp dụng biện pháp phù hợp với ngữ cảnh. Trình duyệt có thể diễn giải nội dung như HTML, thuộc tính, URL hoặc JavaScript thay vì văn bản thuần.

Luồng khái quát:

~~~mermaid
flowchart TD
    U[User, partner or imported data] --> I[Input endpoint]
    I --> V[Validation and storage]
    V --> DB[(Database or content store)]
    DB --> R[Read model / API]
    R --> T[Template or frontend component]
    T --> B[Browser interprets output]
    B --> X[Unexpected markup or script behavior]
~~~

Các dạng liên quan:

- **Stored XSS:** dữ liệu được lưu và hiển thị sau đó.
- **Reflected XSS:** dữ liệu từ request được phản hồi ngay trong response.
- **DOM-based XSS:** JavaScript phía client đưa dữ liệu không tin cậy vào DOM sink nguy hiểm.
- **HTML injection:** dữ liệu làm thay đổi cấu trúc hoặc giao diện HTML; không phải mọi HTML injection đều thực thi script nhưng vẫn có thể gây lừa đảo hoặc thay đổi nội dung.
- **Template injection:** dữ liệu được xử lý như biểu thức hoặc cú pháp template thay vì giá trị.
- **Unsafe URL rendering:** liên kết hoặc thuộc tính URL cho phép scheme hay destination ngoài chính sách.
- **Content spoofing:** nội dung được hiển thị khiến người dùng hiểu sai nguồn, trạng thái hoặc hành động.
- **CSV / spreadsheet formula injection:** dữ liệu lưu trữ được xuất ra bảng tính và có thể bị ứng dụng bảng tính diễn giải như công thức.

Một lỗi stored output có thể không xuất hiện trên trang mà người tạo dữ liệu nhìn thấy. Nó có thể chỉ xảy ra ở màn hình quản trị, trang tìm kiếm, email preview, export, lịch sử hoạt động hoặc giao diện hỗ trợ.

## 3. Xác định nguồn và mức độ tin cậy của dữ liệu

Không nên phân loại dữ liệu chỉ theo vị trí lưu. Dữ liệu từ database nội bộ vẫn có thể bắt nguồn từ client hoặc đối tác; dữ liệu do nhân viên nhập cũng có thể chứa nội dung sao chép từ email hoặc website không đáng tin.

| Nguồn | Ví dụ | Cách xem xét |
|---|---|---|
| Người dùng cuối | Bình luận, tên, mô tả | Không tin cậy; giới hạn và kiểm tra theo nghiệp vụ |
| Nhân viên | Ghi chú hỗ trợ, nội dung kiểm duyệt | Có thể chứa dữ liệu sao chép; không mặc định an toàn |
| Đối tác | Webhook, feed, profile đồng bộ | Xác thực nguồn và schema; vẫn kiểm soát output |
| CMS | Bài viết, banner, rich text | Xác định editor, workflow và quyền publish |
| Import | CSV, XML, JSON, migration | Kiểm tra schema, encoding và nguồn gốc |
| Hệ thống tự động | Log, alert, OCR, report | Chuỗi lỗi và metadata có thể chứa input không tin cậy |
| Nhà cung cấp | Tên, trạng thái, URL, mô tả | Ghi provenance và kiểm soát khi hiển thị |

Nên gắn metadata về nguồn, thời điểm nhập, actor hoặc integration, trạng thái kiểm duyệt và phiên bản quy tắc xử lý. Metadata giúp truy vết nhưng không thay thế encoding hoặc sanitization ở nơi render.

## 4. Lập bản đồ stored output

Để tìm hết bề mặt, cần lần theo cả đường ghi và đường đọc. Chỉ kiểm tra biểu mẫu nhập liệu sẽ bỏ sót nơi dữ liệu được render lại.

### 4.1. Nguồn dữ liệu và kho lưu trữ

Lập danh sách:

- Form và API tạo hoặc cập nhật bản ghi.
- CMS và workflow publish.
- Import job, webhook và connector.
- Database table, document store và object metadata.
- Search index và cache.
- Log platform, analytics và hệ thống ticket.
- Replica, backup và kho lưu trữ lịch sử.

### 4.2. Điểm hiển thị

Tìm mọi nơi dữ liệu được đưa tới người dùng:

- Trang chi tiết và danh sách.
- Dashboard quản trị và màn hình moderation.
- Trang tìm kiếm, autocomplete và filter result.
- Tooltip, popover, toast và notification.
- Modal, preview và rich text editor.
- Email HTML và bản xem trước email.
- Báo cáo, export, print view và tài liệu tải xuống.
- Trang audit log, error console và support tool.
- Ứng dụng mobile hoặc desktop dùng chung API.

### 4.3. Ma trận luồng

| Trường dữ liệu | Nguồn | Kho | Điểm render | Ngữ cảnh output | Owner |
|---|---|---|---|---|---|
| displayName | Profile form | User DB | Header, member list | HTML text | Account team |
| commentBody | Comment API | Comment DB | Thread, moderation | Plain text hoặc rich HTML | Community team |
| attachmentName | Upload | Object metadata | File list, download | HTML text, header | Document team |
| supportNote | Agent console | Ticket DB | Ticket detail, admin view | HTML text | Support platform |
| productDescription | CMS / partner feed | Catalog DB | Product page, search | Sanitized rich HTML | Commerce team |
| eventMessage | Worker / webhook | Event store | Operations dashboard | HTML text | Platform team |

Ma trận cần phản ánh các điểm render thực tế, không chỉ tên màn hình. Một trường có thể được hiển thị ở nhiều ứng dụng với các framework và ngữ cảnh khác nhau.

## 5. Nguyên tắc: encode khi xuất theo ngữ cảnh

Output encoding chuyển ký tự đặc biệt thành dạng mà parser của ngữ cảnh đích không diễn giải như cú pháp. Encoding phải phù hợp nơi dữ liệu được đưa vào.

Không có một hàm encode chung dùng an toàn cho mọi nơi. HTML text, HTML attribute, JavaScript string, URL component và CSS có quy tắc khác nhau. Dùng sai encoder có thể để lại lỗ hổng hoặc làm hỏng dữ liệu.

Nguyên tắc:

1. Giữ dữ liệu dưới dạng giá trị, không ghép nó thành mã nguồn.
2. Xác định chính xác ngữ cảnh render.
3. Dùng template engine hoặc framework có auto-escaping.
4. Tránh API đưa chuỗi vào HTML hoặc script thô.
5. Nếu cần rich HTML, dùng sanitizer có cấu hình hẹp.
6. Kiểm tra output sau khi đi qua mọi lớp template, component và DOM.
7. Không encode trước rồi lưu lâu dài như thể đó là dữ liệu an toàn cho mọi ngữ cảnh.

Validation và output encoding giải quyết hai việc khác nhau. Validation kiểm tra dữ liệu có phù hợp với nghiệp vụ; encoding ngăn dữ liệu làm thay đổi cú pháp của ngữ cảnh render.

## 6. HTML text context

Khi hiển thị văn bản trong phần nội dung của một phần tử HTML, dùng text binding hoặc cơ chế auto-escape của template. Các ký tự có ý nghĩa trong HTML như dấu nhỏ hơn, dấu lớn hơn và dấu ampersand cần được encode theo chuẩn của HTML text context.

Ví dụ an toàn với DOM:

~~~javascript
const label = document.createElement("span");
label.textContent = storedDisplayName;
container.appendChild(label);
~~~

textContent tạo nội dung văn bản. Trình duyệt không diễn giải chuỗi như markup HTML.

Ví dụ cần tránh:

~~~javascript
container.innerHTML = storedDisplayName;
~~~

innerHTML yêu cầu trình duyệt parse chuỗi thành markup. Nếu dữ liệu có nguồn không tin cậy, nó có thể tạo element hoặc thuộc tính ngoài dự kiến.

Trong server-side template, dùng cú pháp hiển thị biến đã bật auto-escaping. Tránh tắt escaping hoặc đánh dấu dữ liệu là safe chỉ để sửa lỗi hiển thị.

## 7. HTML attribute context

Dữ liệu đặt trong thuộc tính HTML cần được encode theo ngữ cảnh attribute và luôn đặt trong dấu nháy theo cú pháp template an toàn.

Ví dụ, tên người dùng được đưa vào thuộc tính title nên được render qua binding hoặc template engine có escaping:

~~~html
<span title="{{ escapedDisplayName }}">Profile</span>
~~~

Không nối chuỗi tạo attribute bằng dữ liệu tùy ý. Tránh đưa dữ liệu không tin cậy vào các thuộc tính có hành vi đặc biệt như:

- `onerror`, `onclick` và các event handler khác.
- `style` nếu dữ liệu có thể trở thành CSS.
- `srcdoc` hoặc thuộc tính nhận HTML.
- Thuộc tính điều khiển form hoặc navigation nếu không có allowlist.

Ngay cả khi attribute được quote, việc dùng dữ liệu trong event handler hoặc thuộc tính đặc biệt vẫn cần thiết kế riêng. Không dùng HTML attribute encoder thay cho URL validation hoặc JavaScript encoding.

## 8. JavaScript context và dữ liệu cấu hình

Không chèn trực tiếp dữ liệu lưu trữ vào inline script hoặc ghép nó vào đoạn JavaScript. Dữ liệu có thể phá vỡ chuỗi, cú pháp hoặc cấu trúc script.

Tránh mẫu:

~~~html
<script>
  const profileName = "DỮ_LIỆU_LƯU_TRỮ";
</script>
~~~

Ưu tiên truyền dữ liệu qua cơ chế serialization an toàn do framework hỗ trợ, hoặc tải JSON qua API và parse thành dữ liệu. Nếu buộc phải nhúng JSON trong HTML, dùng serializer được thiết kế cho vị trí đó và xử lý an toàn các ký tự có thể kết thúc phần tử script theo quy tắc của framework.

Không dùng `eval`, `Function` hoặc template compiler để biến dữ liệu lưu trữ thành mã thực thi. Dữ liệu cấu hình cũng cần schema; không để bản ghi trong database tự định nghĩa script hoặc biểu thức có quyền của ứng dụng.

## 9. URL context và liên kết

Dữ liệu lưu trữ có thể được dùng làm `href`, `src`, `action` hoặc URL điều hướng. HTML encoding không đảm bảo URL an toàn vì scheme và destination có thể không phù hợp.

Kiểm soát:

- Parse URL bằng thư viện chuẩn.
- Chỉ cho phép scheme cần thiết, thường là HTTPS và các route tương đối đã định nghĩa.
- Chặn scheme thực thi hoặc scheme không được nghiệp vụ hỗ trợ.
- Dùng allowlist origin hoặc hostname cho liên kết ngoài.
- Không kiểm tra URL bằng prefix chuỗi đơn giản.
- Chuẩn hóa hostname và kiểm tra port theo chính sách.
- Xác định rõ có cho phép URL protocol-relative hay không.
- Mở liên kết ngoài với thuộc tính an toàn phù hợp, ví dụ `rel="noopener noreferrer"` khi dùng `target="_blank"`.
- Hiển thị hostname hoặc nguồn để người dùng hiểu nơi họ sẽ đi tới.

Với URL ảnh hoặc tài liệu, kiểm tra thêm loại nội dung, quyền truy cập và chính sách tải. Không để trường URL trong database trở thành cơ chế tùy ý tải tài nguyên từ mạng nội bộ.

## 10. CSS context và style attribute

Dữ liệu lưu trữ không nên được ghép trực tiếp vào CSS, style block hoặc style attribute. CSS có cú pháp riêng và một số thuộc tính có thể tạo nội dung, tải tài nguyên hoặc che khuất giao diện.

Ưu tiên:

- Chọn class từ allowlist thay vì nhận CSS tùy ý.
- Ánh xạ màu hoặc kích thước qua enum hoặc giá trị đã kiểm tra.
- Không ghép chuỗi vào style block.
- Không dùng dữ liệu lưu trữ để tạo selector hoặc stylesheet.
- Nếu sản phẩm cần theme tùy chỉnh, định nghĩa schema hẹp và chuyển thành style bằng API an toàn.
- Kiểm tra URL trong CSS theo chính sách tài nguyên.
- Giới hạn kích thước và số lượng tùy chọn style.

Không có một phép HTML escaping nào làm cho chuỗi CSS tùy ý trở nên an toàn.

## 11. Khi nào cần HTML sanitization?

Nếu sản phẩm chỉ cần hiển thị văn bản thuần, dùng text rendering và không cho phép markup. Chỉ dùng HTML sanitization khi nghiệp vụ thực sự cần người dùng hoặc biên tập viên tạo rich text như đoạn văn, danh sách, liên kết hoặc định dạng cơ bản.

Sanitizer loại bỏ hoặc chuẩn hóa phần markup không được phép theo allowlist. Nó khác với output encoding: sanitizer tạo ra một tập markup được chấp nhận; encoding biến nội dung thành văn bản trong một ngữ cảnh.

### 11.1. Cấu hình allowlist

Một cấu hình rich text có thể chỉ cho phép:

- Paragraph và line break.
- Heading ở mức được hỗ trợ.
- Danh sách có thứ tự và không thứ tự.
- Bold, italic và emphasis.
- Link với scheme và thuộc tính được phép.
- Hình ảnh nếu có yêu cầu rõ ràng và kiểm soát nguồn.
- Table nếu editor và renderer hỗ trợ an toàn.

Không mặc định cho phép:

- Script, iframe hoặc object.
- Event handler attribute.
- SVG hoặc MathML nếu chưa có nhu cầu và kiểm soát chuyên biệt.
- Form, embedded document hoặc plugin content.
- Style tùy ý.
- URL scheme không an toàn.
- Attribute không được nghiệp vụ sử dụng.

### 11.2. Chọn và vận hành sanitizer

- Dùng thư viện sanitizer được duy trì và cập nhật.
- Cấu hình allowlist hẹp theo nhu cầu sản phẩm.
- Dùng đúng phiên bản và API cho môi trường server hoặc browser.
- Không tự viết sanitizer bằng regex.
- Không bỏ qua sanitizer cho nội dung do nhân viên hoặc CMS tạo.
- Kiểm thử các biến thể HTML lỗi cú pháp và encoding.
- Re-sanitize dữ liệu cũ khi cập nhật thư viện hoặc policy nếu cần.
- Ghi nhận phiên bản policy và provenance khi lưu nội dung rich text.

Sanitizer không thay thế authorization, output encoding trong ngữ cảnh khác hoặc kiểm soát URL. Một HTML đã sanitize để hiển thị trong body không tự động an toàn khi đưa vào JavaScript, CSS hoặc attribute.

## 12. Markdown, editor và nội dung rich text

Markdown thường được xem là văn bản dễ đọc, nhưng renderer có thể chuyển Markdown thành HTML. Một số parser cho phép raw HTML, link, image hoặc extension. Vì vậy, Markdown lưu trữ cũng là đầu vào không tin cậy khi render.

Cần:

- Chọn parser có hành vi rõ ràng và được duy trì.
- Tắt raw HTML nếu sản phẩm không cần.
- Sanitize HTML sau khi chuyển Markdown thành HTML nếu có raw HTML hoặc extension.
- Kiểm soát scheme và destination của link/image.
- Giới hạn extension, embed, shortcode và component tùy chỉnh.
- Không render nội dung Markdown bằng cách ghép vào template hoặc script.
- Kiểm tra preview, edit view, published view và notification.
- Dùng cùng policy ở server và client hoặc xác định rõ nơi sanitizer có thẩm quyền.

WYSIWYG editor không bảo đảm dữ liệu đầu ra an toàn. Nội dung có thể được gửi bằng request thủ công hoặc được nhập từ một nguồn khác, bỏ qua giao diện editor.

## 13. Template engine và server-side rendering

Template engine giúp tách dữ liệu khỏi markup nhưng vẫn có thể tạo lỗ hổng nếu tắt auto-escaping, dùng cú pháp raw hoặc biên dịch template từ dữ liệu lưu trữ.

Nguyên tắc:

- Template là tài sản do ứng dụng quản lý, không phải nội dung người dùng.
- Bật auto-escaping mặc định.
- Dùng helper đã được kiểm chứng cho HTML, URL và JavaScript context.
- Hạn chế raw HTML helper và yêu cầu review rõ ràng.
- Không cho user chỉnh sửa template có quyền thực thi.
- Tách template quản trị khỏi nội dung do người dùng tạo.
- Kiểm thử partial, layout, email template và SSR.
- Theo dõi thay đổi template như thay đổi mã nguồn.

Server-side rendering và hydration có thể tạo nhiều lần diễn giải dữ liệu. Một giá trị được escape trong HTML ban đầu nhưng sau đó được frontend đưa vào `innerHTML` vẫn có thể trở thành lỗ hổng.

## 14. DOM sink và frontend framework

Stored output có thể được lấy từ API rồi đưa vào DOM. Cần phân loại sink theo cách chúng diễn giải dữ liệu.

### 14.1. Sink cần tránh với dữ liệu không tin cậy

- `innerHTML` và `outerHTML`.
- `insertAdjacentHTML`.
- `document.write`.
- `srcdoc`.
- `eval` và `Function`.
- Framework escape bypass như raw HTML directive hoặc thuộc tính tương đương.

### 14.2. API ưu tiên

- `textContent` cho văn bản.
- `createTextNode` để tạo text node.
- `setAttribute` cho thuộc tính đã được allowlist và kiểm tra theo ngữ cảnh.
- Property binding của framework có auto-escaping.
- Component hiển thị rich text đã qua sanitizer.
- Router và URL builder của framework thay vì ghép chuỗi URL.

Một số framework tự escape text interpolation nhưng cung cấp escape hatch cho raw HTML. Mọi vị trí sử dụng escape hatch cần có lý do, owner, sanitizer và test riêng.

## 15. Content type, MIME sniffing và tải tệp

Nội dung được lưu có thể được phục vụ trực tiếp từ web server hoặc object storage. Nếu response có Content-Type không phù hợp, trình duyệt có thể diễn giải nội dung khác dự kiến.

Kiểm soát:

- Đặt Content-Type chính xác dựa trên loại nội dung được xác minh.
- Dùng `X-Content-Type-Options: nosniff` khi phù hợp.
- Không phục vụ upload không tin cậy từ origin có quyền của ứng dụng nếu có thể tách origin.
- Dùng `Content-Disposition: attachment` cho tệp cần tải xuống thay vì render inline.
- Xác minh filename và loại bỏ ký tự điều khiển trong response header.
- Giới hạn MIME type và extension theo nghiệp vụ; không tin Content-Type do client khai báo.
- Lưu tệp upload ở vùng không thực thi.
- Kiểm tra quyền truy cập và URL tải xuống.
- Dùng domain riêng cho nội dung người dùng nếu kiến trúc hỗ trợ.

Một file HTML hoặc SVG được lưu và phục vụ từ origin chính có thể chạy trong ngữ cảnh quyền của origin đó. Với loại tệp nguy cơ cao, cân nhắc tải dưới dạng attachment hoặc phục vụ từ origin tách biệt, không có cookie và quyền ứng dụng.

## 16. CSV và spreadsheet formula injection

Dữ liệu lưu trữ được xuất thành CSV hoặc bảng tính có thể bị ứng dụng bảng tính diễn giải như công thức nếu ô bắt đầu bằng ký tự có ý nghĩa đặc biệt. Điều này thường gặp với tên, ghi chú, comment, dữ liệu CRM và kết quả tìm kiếm.

Kiểm soát:

- Xác định trường nào có thể chứa dữ liệu do người dùng kiểm soát.
- Xử lý giá trị bắt đầu bằng dấu bằng hoặc các ký tự mà spreadsheet có thể xem là công thức.
- Áp dụng quy tắc an toàn theo định dạng và ứng dụng đích.
- Quote và escape delimiter, quote và newline theo chuẩn CSV.
- Không giả định chỉ quote ô là đủ để ngăn công thức.
- Tách export dữ liệu thuần khỏi export có công thức được phê duyệt.
- Kiểm thử trong các ứng dụng bảng tính mà người dùng thực tế sử dụng.
- Ghi rõ định dạng và cảnh báo khi dữ liệu có thể được mở trong spreadsheet.

Việc thêm ký tự prefix để buộc giá trị thành text có thể ảnh hưởng dữ liệu hoặc khác nhau giữa các ứng dụng. Cần chọn cách xử lý có chủ đích và kiểm thử với công cụ đích.

## 17. Admin view, log và nội dung hiển thị cho người có quyền cao

Các trang quản trị thường tập hợp dữ liệu từ nhiều nguồn và cho người dùng có quyền cao xem. Đây là mục tiêu hấp dẫn nếu nội dung lưu trữ có thể gây stored XSS.

Các nguồn cần chú ý:

- Tên người dùng và email.
- Ghi chú hỗ trợ và ticket.
- User-agent, Referer và request metadata.
- Tên tệp, đường dẫn và nội dung lỗi.
- Webhook payload và event description.
- Nội dung report từ khách hàng.
- Nội dung được nhập từ CRM hoặc hệ thống đối tác.

Không giả định dữ liệu nội bộ hoặc log là đáng tin. Kẻ tấn công có thể kiểm soát một phần giá trị được ghi lại thông qua request. Khi admin mở dashboard, giá trị đó có thể được render.

Áp dụng cùng output encoding và sanitization cho admin view. Giới hạn quyền truy cập, tách origin nếu phù hợp, không dùng raw HTML helper và kiểm thử bằng dữ liệu giả lập do người dùng kiểm soát.

## 18. Cache, CDN và nhiều bản sao nội dung

Stored output có thể được cache tại browser, CDN, reverse proxy, API gateway hoặc service cache. Sau khi sửa nội dung hoặc cập nhật sanitizer, bản cache cũ có thể tiếp tục được hiển thị.

Cần xác định:

- Nội dung nào được cache và theo key nào?
- Cache có phân tách theo tenant hoặc người dùng không?
- Khi chỉnh sửa hoặc xóa nội dung, cache được purge ra sao?
- Khi sanitizer policy thay đổi, dữ liệu cũ được xử lý lại thế nào?
- Snapshot, search index và replica có giữ phiên bản cũ không?
- Response riêng tư có bị cache công khai không?
- Service worker hoặc offline cache có giữ nội dung cũ không?

Dùng version hoặc invalidation rõ ràng cho nội dung và policy. Không cache response chứa dữ liệu riêng tư ở nơi dùng chung nếu chưa có thiết kế kiểm soát. Khi xử lý stored XSS, cần xác định mọi bản sao nội dung và đường phân phối, không chỉ bản ghi chính trong database.

## 19. Content Security Policy và Trusted Types

Content Security Policy (CSP) là lớp phòng vệ bổ sung giúp giới hạn nguồn script, object, frame và một số hành vi trình duyệt. CSP không thay thế output encoding hoặc sanitization.

Một chính sách tốt nên:

- Ưu tiên nonce hoặc hash cho script cần thiết.
- Tránh `unsafe-inline` và `unsafe-eval` nếu có thể.
- Giới hạn `script-src`, `object-src`, `base-uri` và `frame-ancestors`.
- Dùng report-only để quan sát trước khi enforce khi cần.
- Theo dõi violation report và điều chỉnh có kiểm soát.
- Tránh cho phép wildcard nguồn script rộng.
- Kiểm tra mọi subdomain và third-party script có trong allowlist.

Trusted Types có thể giúp kiểm soát việc đưa chuỗi vào một số DOM sink nguy hiểm trong trình duyệt hỗ trợ. Khi bật, ứng dụng cần tạo policy hẹp và tránh policy biến mọi chuỗi thành trusted HTML. Kết hợp Trusted Types với sanitizer được duy trì và kiểm thử framework.

CSP hoặc Trusted Types có thể giảm tác động của một số lỗi, nhưng không làm cho việc đưa dữ liệu không tin cậy vào `innerHTML` trở thành thiết kế tốt.

## 20. Quy trình kiểm thử stored output

Kiểm thử cần bao phủ cả đường ghi, kho lưu trữ, API đọc và mọi màn hình render. Dùng tài khoản, dữ liệu và môi trường được phép; không sử dụng dữ liệu khách hàng thật.

### 20.1. Ma trận kiểm thử

| Kịch bản | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| Plain text | Lưu chuỗi có ký tự đặc biệt và xem lại | Hiển thị nguyên dạng văn bản |
| HTML-like text | Lưu chuỗi giống markup | Không tạo element ngoài dự kiến |
| Rich text | Dùng markup thuộc allowlist | Chỉ markup được phép được render |
| Disallowed markup | Dùng tag hoặc attribute ngoài policy | Bị loại hoặc encode theo thiết kế |
| URL field | Dùng scheme hoặc host ngoài allowlist | Link bị từ chối hoặc hiển thị như text |
| Admin view | Xem nội dung do user tạo | Không thực thi nội dung |
| Search result | Hiển thị snippet từ nội dung lưu trữ | Encoding nhất quán |
| Markdown | Xem preview và published view | Raw HTML và link theo policy |
| Attachment | Mở hoặc tải tệp | Content-Type và disposition đúng |
| CSV export | Mở dữ liệu giả lập trong spreadsheet | Giá trị không bị diễn giải thành công thức ngoài ý muốn |
| Cache | Sửa hoặc xóa nội dung rồi tải lại | Không còn bản nội dung cũ ngoài chính sách |
| Multi-render | Cùng trường ở web, email và admin | Mỗi ngữ cảnh được bảo vệ riêng |

### 20.2. Kiểm tra code và cấu hình

- Tìm `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` và escape hatch của framework.
- Rà soát template có raw output hoặc tắt auto-escaping.
- Rà soát sanitizer, allowlist, version và nơi áp dụng.
- Kiểm tra response Content-Type, CSP và `nosniff`.
- Kiểm tra nơi log hoặc telemetry hiển thị dữ liệu do client kiểm soát.
- Kiểm tra export CSV và file preview.
- Kiểm tra cache invalidation khi nội dung hoặc policy thay đổi.
- Xác minh test bao phủ admin view và các màn hình ít được sử dụng.

### 20.3. Giới hạn an toàn

- Dùng chuỗi thử nghiệm vô hại trong môi trường kiểm soát.
- Không thử thực thi mã trên trình duyệt người dùng thật.
- Không đưa payload vào nội dung công khai hoặc hệ thống production nếu chưa được phê duyệt.
- Không truy cập dữ liệu hoặc tài khoản ngoài phạm vi.
- Không dùng script thu thập cookie hoặc token để chứng minh tác động.
- Dừng khi phát hiện nội dung không thuộc phạm vi hoặc có nguy cơ ảnh hưởng người dùng.
- Lưu screenshot, request ID và bằng chứng đã che dữ liệu nhạy cảm.

## 21. Ứng phó khi phát hiện stored XSS

Khi phát hiện nội dung lưu trữ có thể thực thi trong browser:

1. Xác định trường, nguồn, bản ghi và mọi điểm render bị ảnh hưởng.
2. Xác định vai trò người xem và khả năng nội dung được hiển thị cho admin hoặc user khác.
3. Tạm ngừng render nội dung nguy cơ hoặc chuyển sang hiển thị text an toàn theo quy trình.
4. Xác định các bản sao trong cache, search index, email preview, export và replica.
5. Thu thập bằng chứng cần thiết mà không mở nội dung nguy hiểm trong môi trường người dùng.
6. Sửa output encoding, sanitizer hoặc DOM sink ở tất cả điểm render.
7. Làm sạch hoặc vô hiệu hóa bản ghi đã lưu theo chính sách dữ liệu.
8. Purge cache và xử lý các bản sao được phân phối.
9. Rà soát CSP, session và dấu hiệu hoạt động bất thường nếu có khả năng script đã chạy.
10. Thông báo owner và kích hoạt quy trình incident response phù hợp.
11. Thêm regression test cho nguồn và tất cả điểm render.
12. Rà soát dữ liệu cũ và dependency để ngăn tái phát.

Nếu có bằng chứng token hoặc session bị truy cập, xử lý theo quy trình thu hồi phiên và credential. Không mặc định chỉ xóa bản ghi là đủ vì nội dung có thể đã được cache hoặc hiển thị ở nhiều nơi.

## 22. Sai lầm thường gặp

**Tin dữ liệu đã nằm trong database.** Database không chứng minh nguồn dữ liệu đáng tin. Luôn encode hoặc sanitize theo ngữ cảnh khi render.

**Chỉ kiểm tra form nhập.** Dữ liệu có thể đến từ API, import, webhook, CMS hoặc log. Kiểm soát ở mọi nguồn và mọi điểm hiển thị.

**Dùng HTML escaping cho mọi ngữ cảnh.** JavaScript, URL, CSS và attribute có quy tắc riêng. Dùng encoder hoặc API đúng ngữ cảnh.

**Sanitize bằng regex.** HTML có parser và cú pháp phức tạp. Dùng sanitizer chuyên dụng được duy trì.

**Đánh dấu nội dung là safe để giữ định dạng.** Escape hatch có thể bỏ qua bảo vệ mặc định. Chỉ dùng sau sanitization có cấu hình và review.

**Chỉ bảo vệ trang người dùng.** Admin dashboard, ticket và log có thể render cùng dữ liệu nhưng người xem có quyền cao hơn. Kiểm thử mọi view.

**Lưu dữ liệu đã HTML-encode rồi dùng ở nhiều nơi.** Cùng dữ liệu có thể được render trong HTML, email hoặc JSON. Lưu dạng dữ liệu chuẩn và encode ở điểm xuất phù hợp.

**Cho Markdown raw HTML không giới hạn.** Renderer có thể tạo markup nguy hiểm. Tắt raw HTML hoặc sanitize output sau render.

**Tin HttpOnly hoặc CSP giải quyết hoàn toàn XSS.** Đây là các lớp phòng vệ bổ sung. Cần xử lý nguồn và sink đúng cách.

**Quên file, CSV và log.** Stored output không chỉ là trang web. Kiểm tra download, spreadsheet, preview và dashboard vận hành.

**Không purge cache sau khi sửa.** Nội dung cũ có thể tiếp tục được phục vụ. Xác định và xử lý mọi bản sao.

## 23. Checklist rà soát stored output

- [ ] Đã lập inventory nguồn dữ liệu và mọi điểm render.
- [ ] Đã ghi provenance, owner và trạng thái kiểm duyệt của nội dung.
- [ ] Dữ liệu lưu trữ được xem là không tin cậy cho tới khi xử lý đúng.
- [ ] Template bật auto-escaping.
- [ ] HTML text dùng text binding hoặc encoder phù hợp.
- [ ] Attribute được quote và encode đúng ngữ cảnh.
- [ ] Dữ liệu không được ghép trực tiếp vào JavaScript hoặc CSS.
- [ ] URL được parse và kiểm tra scheme, host, port theo allowlist.
- [ ] DOM sink nguy hiểm được loại bỏ hoặc kiểm soát chặt.
- [ ] Rich HTML dùng sanitizer được duy trì với allowlist hẹp.
- [ ] Markdown và WYSIWYG được kiểm soát raw HTML, link và extension.
- [ ] Admin view, search result, notification và preview được kiểm thử.
- [ ] File upload được phục vụ với Content-Type và Content-Disposition phù hợp.
- [ ] CSV export có kiểm soát formula injection.
- [ ] CSP và Trusted Types được cấu hình như defense in depth.
- [ ] Log và dashboard không render raw dữ liệu không tin cậy.
- [ ] Cache, search index và replica có cơ chế invalidation.
- [ ] Có regression test cho từng source-to-render path.
- [ ] Có quy trình xử lý bản ghi nguy cơ và thu hồi session nếu cần.
- [ ] Thay framework, sanitizer hoặc template kích hoạt rà soát lại.

## 24. Đầu ra cần có

Một hoạt động rà soát stored output nên tạo ra:

1. **Stored data inventory:** nguồn, kho lưu trữ, owner, provenance và loại nội dung.
2. **Source-to-render map:** trường dữ liệu đi qua API, service, template và DOM sink nào.
3. **Context matrix:** HTML text, attribute, JavaScript, URL, CSS, email, CSV và file response.
4. **Encoding policy:** encoder hoặc safe API được dùng cho từng ngữ cảnh.
5. **Sanitization policy:** rich text allowlist, sanitizer version và quy trình cập nhật.
6. **DOM sink register:** vị trí raw HTML hoặc framework escape hatch, lý do và kiểm soát.
7. **Browser security configuration:** CSP, Trusted Types, Content-Type và `nosniff`.
8. **Cache and retention plan:** nơi có bản sao, invalidation và xử lý nội dung cũ.
9. **Test evidence:** positive/negative cases cho user view, admin view, export và preview.
10. **Incident procedure:** containment, làm sạch dữ liệu, purge cache, rà soát session và regression test.
11. **Exception register:** nội dung HTML cần thiết, legacy renderer và kế hoạch khắc phục.

Các đầu ra cần liên kết được dữ liệu với nguồn, kho lưu trữ, điểm render, ngữ cảnh trình duyệt và người chịu trách nhiệm. Khi một trường mới được thêm vào CMS, API hoặc dashboard, nhóm có thể xác định nơi dữ liệu được hiển thị và bảo vệ đúng ngữ cảnh.

Stored output là bề mặt tấn công kéo dài theo vòng đời dữ liệu. Khi nội dung được xem là không tin cậy, output được encode theo ngữ cảnh, rich text được sanitize có chủ đích, DOM sink được kiểm soát và mọi điểm hiển thị đều được kiểm thử, tổ chức có thể giảm stored XSS, content spoofing và nguy cơ lạm dụng nội dung lưu trữ trong browser.

