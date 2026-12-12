# Test XSS reflected, stored và DOM

## Mục tiêu

Cross-Site Scripting (XSS) xảy ra khi dữ liệu không tin cậy được đưa vào một ngữ cảnh mà browser diễn giải thành markup hoặc mã thực thi. Kiểm thử XSS cần xác định dữ liệu đi từ đâu, đi qua những bước xử lý nào, được đặt vào output context nào và browser thực sự xử lý nó ra sao. Chỉ tìm thấy một chuỗi giống payload trong response chưa đủ để kết luận có XSS; cần phân biệt dữ liệu được hiển thị như text, markup được tạo ra, và JavaScript thực sự được thực thi.

Ba nhóm thường được kiểm thử là reflected XSS, stored XSS và DOM-based XSS. Reflected XSS thường xuất hiện khi dữ liệu request được đưa ngay vào response. Stored XSS xuất hiện khi dữ liệu được lưu rồi hiển thị trong một hoặc nhiều lần truy cập sau. DOM-based XSS xảy ra khi JavaScript phía client lấy dữ liệu từ source không tin cậy và đưa vào sink nguy hiểm; nó có thể xảy ra mà không cần server phản chiếu dữ liệu trong HTML ban đầu.

Bài kiểm thử phải được thực hiện trong môi trường được phép, với dữ liệu giả và payload canary vô hại. Ví dụ trong bài chỉ ghi một dấu hiệu cục bộ lên DOM để xác nhận việc thực thi; chúng không đọc cookie, gửi dữ liệu ra ngoài, thay đổi tài khoản hay thực hiện hành động nghiệp vụ. Không dùng payload đánh cắp phiên hoặc gọi tới hệ thống bên thứ ba.

Sau bài học, người học có thể:

1. Phân biệt reflected, stored và DOM-based XSS theo luồng dữ liệu.
2. Thiết kế test case an toàn để kiểm tra việc phản chiếu, lưu trữ và thực thi dữ liệu.
3. Xác định source, transformation, sink và output context trong DOM.
4. Kiểm tra HTML text node, attribute, JavaScript, URL, CSS và JSON theo đúng ngữ cảnh.
5. Phân biệt reflection, HTML injection và JavaScript execution.
6. Dùng browser DevTools và automation để thu thập bằng chứng có thể lặp lại.
7. Đánh giá tác động theo người xem, origin, quyền và vòng đời dữ liệu.
8. Ghi nhận kết quả, dọn dữ liệu thử nghiệm và xác nhận remediation bằng regression test.

## 1. Mô hình kiểm thử XSS

### 1.1. Theo dõi dữ liệu từ source tới sink

Một test XSS nên mô tả được chuỗi:

~~~text
Untrusted source
      |
      v
Parsing / decoding / validation
      |
      v
Application transformation
      |
      v
Output context or DOM sink
      |
      v
Browser parser / JavaScript execution
      |
      v
Observable test result
~~~

Cần trả lời các câu hỏi:

- Dữ liệu do ai kiểm soát: người dùng, URL, API, file upload hay hệ thống ngoài?
- Dữ liệu đi qua canonicalization, validation, sanitization hoặc encoding nào?
- Giá trị được chèn vào HTML text, attribute, script, URL, CSS hay DOM?
- Có parser nào diễn giải giá trị sau khi encode không?
- Browser có tạo element, attribute hoặc thực thi JavaScript không?
- Kết quả có thay đổi theo browser, quyền người xem hoặc trạng thái đăng nhập không?

Không kết luận chỉ từ tên field hoặc tên endpoint. Một field có tên description có thể được render trong nhiều nơi với context khác nhau; mỗi nơi cần được kiểm tra.

### 1.2. Ba nhóm XSS

| Nhóm | Nguồn dữ liệu thường gặp | Điểm đưa vào trang | Đặc điểm |
|---|---|---|---|
| Reflected | Query, path, form field, header | Response của request hiện tại | Thường cần nạn nhân mở URL hoặc gửi request được chuẩn bị |
| Stored | Comment, profile, ticket, tên file, nội dung CMS | Trang hiển thị dữ liệu đã lưu | Có thể ảnh hưởng nhiều người xem và tồn tại qua nhiều phiên |
| DOM-based | URL fragment/search, storage, postMessage, referrer, API data | JavaScript phía client ghi vào DOM hoặc API thực thi | Có thể không xuất hiện trong HTML response ban đầu |

Các nhóm có thể chồng lấn. Một giá trị lưu trong database rồi được JavaScript đọc và đưa vào innerHTML vừa có đặc điểm stored, vừa có sink DOM. Phân loại giúp xác định luồng và test surface; không phải ba loại luôn tách biệt tuyệt đối.

### 1.3. Các mức bằng chứng

Dùng các mức bằng chứng rõ ràng:

1. **Input accepted:** ứng dụng nhận giá trị thử nghiệm.
2. **Reflection or persistence:** giá trị xuất hiện trong response hoặc được lưu.
3. **Unsafe interpretation:** browser tạo markup/attribute không mong muốn.
4. **Execution confirmed:** canary JavaScript chạy và tạo marker cục bộ.
5. **Impact established:** xác định được người dùng, origin, dữ liệu hoặc hành động có thể bị ảnh hưởng trong phạm vi được phép.

Một giá trị xuất hiện trong HTML source nhưng được encode đúng có thể hoàn toàn an toàn. Một element được tạo ra không đồng nghĩa JavaScript đã chạy. Một console error cũng không đủ để kết luận không có lỗ hổng; cần kiểm tra đúng context và browser behavior.

## 2. Chuẩn bị môi trường và dữ liệu thử nghiệm

### 2.1. Chỉ kiểm thử trong phạm vi được phép

Trước khi chạy test, xác nhận:

- Hostname, ứng dụng, endpoint và tài khoản nằm trong scope.
- Có môi trường test hoặc staging phù hợp.
- Dữ liệu thử không thuộc người dùng thật.
- Có thể xóa record, file hoặc message sau test.
- Không gửi payload tới email, webhook, analytics hoặc dịch vụ ngoài.
- Không chạy test tải lớn hoặc lặp vô hạn.
- Có người phụ trách nếu test tác động tới workflow dùng chung.

Không dùng production để thử payload thực thi trừ khi có phê duyệt kiểm thử cụ thể và phương án kiểm soát tác động. Với production validation, ưu tiên canary không thực thi và kiểm tra cấu hình/read-only evidence.

### 2.2. Dùng marker duy nhất cho từng test

Tạo marker dễ tìm, không chứa dữ liệu cá nhân hoặc bí mật. Ví dụ:

~~~text
XSS-CANARY-REFLECTED-CASE-017
XSS-CANARY-STORED-CASE-024
XSS-CANARY-DOM-CASE-031
~~~

Marker riêng giúp phân biệt dữ liệu của test này với nội dung sẵn có. Ghi lại test ID, account test, endpoint, thời gian và bước tạo dữ liệu. Không dùng một marker chung cho mọi lần chạy vì có thể nhầm kết quả giữa các test.

### 2.3. Canary thực thi vô hại

Trong môi trường cô lập, có thể dùng một probe chỉ ghi dấu hiệu lên DOM:

~~~html
<svg onload="document.documentElement.dataset.xssTest='executed'"></svg>
~~~

Nếu browser xử lý chuỗi như HTML và chạy event handler, phần tử html sẽ có thuộc tính data-xss-test với giá trị executed. Probe không đọc cookie, local storage, nội dung trang, không gửi request ra ngoài và không thực hiện hành động nghiệp vụ.

Dùng probe này chỉ trong ứng dụng test do nhóm kiểm soát. Nó có thể bị chặn bởi CSP hoặc browser policy; khi đó cần ghi nhận đúng nguyên nhân và kiểm tra thêm bằng test sink/context. Không đưa probe vào dữ liệu production hoặc nội dung người dùng thật.

Có thể dùng một probe khác để kiểm tra attribute context trong fixture kiểm thử:

~~~text
"><svg onload="document.documentElement.dataset.xssTest='executed'"></svg>
~~~

Probe này chỉ phù hợp khi test harness đã xác định giá trị được đặt trong một attribute HTML có dấu nháy. Không dùng cùng một chuỗi cho mọi context vì payload phụ thuộc parser và vị trí output.

### 2.4. Dùng canary không thực thi trước

Bắt đầu bằng marker text thuần. Kiểm tra marker xuất hiện ở đâu:

- HTML response source.
- DOM sau khi browser parse.
- Text content của element.
- Attribute value.
- JavaScript variable.
- URL hoặc CSS property.
- Database record hoặc API response.

Chỉ khi xác định được context và cần xác minh execution mới dùng probe vô hại. Cách này giảm tác động và giúp tránh kết luận nhầm từ chuỗi được phản chiếu an toàn.

## 3. Kiểm thử reflected XSS

### 3.1. Xác định input được phản chiếu

Các nguồn phổ biến:

- Query parameter như search, q, filter hoặc return.
- Path segment và route parameter.
- Form field trong request.
- Header được đưa vào trang lỗi hoặc debug page.
- Redirect target hoặc thông báo sau thao tác.
- Tên file và metadata được hiển thị ngay sau upload.
- Giá trị validation error được trả về cùng response.

Dùng marker duy nhất trong từng input. Gửi request qua giao diện hoặc API theo cách người dùng bình thường thực hiện. Ghi lại status code, URL, response headers và request ID.

Không giả định mọi query parameter đều được phản chiếu. Kiểm tra cả response thành công, lỗi validation, trang đăng nhập, trang tìm kiếm, empty state và redirect landing page.

### 3.2. Kiểm tra response source và DOM

Tìm marker trong raw response và so sánh với DOM sau khi browser parse. Hai kết quả có thể khác nhau vì:

- Server encode dữ liệu trước khi render.
- Framework tạo element hoặc text node.
- Client-side script thay đổi DOM sau load.
- Template escape theo context.
- Browser chuẩn hóa HTML hoặc loại bỏ markup không hợp lệ.

Dùng View Source hoặc Network response để xem bytes server gửi. Dùng Elements/DOM inspector để xem cấu trúc sau parse. Không chỉ nhìn giao diện vì một element có thể ẩn hoặc không tạo thay đổi trực quan.

### 3.3. Kiểm tra output context

Xác định marker được đặt vào vị trí nào:

| Context | Điều cần kiểm tra |
|---|---|
| HTML text node | Ký tự đặc biệt được hiển thị như text hay tạo element |
| Quoted attribute | Dấu nháy có thể thoát khỏi attribute hay không |
| JavaScript string | Giá trị có thể phá cú pháp script hay tạo biểu thức không |
| URL attribute | Scheme và destination có được kiểm soát không |
| CSS value | Dữ liệu có thể làm thay đổi token hoặc cú pháp CSS không |
| JSON response | JSON có hợp lệ và được dùng đúng context sau parse không |

Không dùng một phép escape chung. HTML entity encoding phù hợp cho một số HTML contexts nhưng không bảo vệ JavaScript string, CSS, URL scheme hoặc một sink DOM khác.

### 3.4. Xác minh execution bằng probe có kiểm soát

Khi marker cho thấy input đi vào context đáng ngờ, chạy probe canary phù hợp với context trong môi trường test. Trước khi chạy, xác nhận:

- Test account và endpoint đúng.
- Probe không gọi mạng ngoài.
- Marker quan sát được trên trang hiện tại.
- Có cách reset page hoặc xóa dữ liệu test.
- CSP và browser extension không làm sai kết quả.

Execution được xác nhận khi marker cục bộ được tạo bởi probe và có thể liên hệ với input cụ thể. Chụp bằng chứng gồm request, response context, DOM và marker. Không cần chứng minh đánh cắp cookie hoặc thao tác thay người dùng để xác nhận XSS.

### 3.5. Ví dụ quy trình reflected test

1. Mở trang tìm kiếm trong môi trường test.
2. Gửi marker như XSS-CANARY-REFLECTED-CASE-017 qua query parameter.
3. Kiểm tra response và DOM để xác định marker nằm trong context nào.
4. Nếu marker được hiển thị trong text node, ghi nhận encoding hiện tại.
5. Nếu dữ liệu đi vào markup hoặc script context, xác minh bằng probe vô hại phù hợp.
6. Kiểm tra cả trạng thái đăng nhập và không đăng nhập nếu endpoint có hai behavior.
7. Lặp lại với các giá trị rỗng, Unicode, ký tự quote và dấu phân cách phù hợp context.
8. Xóa history hoặc dữ liệu test nếu ứng dụng lưu tạm.

### 3.6. Các điểm dễ bỏ sót

- Trang lỗi phản chiếu giá trị request dù trang thành công đã encode.
- Redirect message dùng query parameter sau khi chuyển trang.
- Search term xuất hiện trong title, breadcrumb và input value.
- Một phần response được server encode, nhưng JavaScript lại decode rồi chèn vào DOM.
- API trả JSON an toàn nhưng frontend dùng innerHTML để render field.
- Response khác nhau theo locale, theme hoặc account role.
- Error tracking hoặc debug endpoint hiển thị raw request metadata.

## 4. Kiểm thử stored XSS

### 4.1. Xác định nơi dữ liệu được lưu

Các bề mặt phổ biến:

- Comment, review và forum post.
- Display name, biography và profile field.
- Ticket, note nội bộ và chat message.
- Tên file, mô tả upload và metadata.
- CMS content, announcement và rich text editor.
- Product title, address hoặc custom field.
- Import CSV, webhook payload hoặc dữ liệu đồng bộ từ hệ thống ngoài.

Lập bản đồ nơi tạo, nơi lưu và tất cả nơi hiển thị. Một field có thể được hiển thị trong nhiều component với context khác nhau.

### 4.2. Kiểm tra vòng đời lưu trữ

Dùng account test tạo record có marker duy nhất. Sau khi lưu:

1. Kiểm tra response của thao tác tạo.
2. Mở lại record từ trang danh sách.
3. Mở trang chi tiết.
4. Reload hoặc đăng xuất rồi đăng nhập lại.
5. Mở bằng account test khác có quyền xem.
6. Kiểm tra trang quản trị hoặc moderation nếu nằm trong scope.
7. Kiểm tra preview, notification hoặc export nếu chúng hiển thị cùng dữ liệu.
8. Xóa record thử nghiệm sau khi hoàn tất.

Stored XSS có thể chỉ xuất hiện ở một view như admin dashboard, moderation queue hoặc notification preview. Không kết luận an toàn chỉ vì trang tạo nội dung render đúng.

### 4.3. Kiểm tra nhiều nhóm người xem

Đánh giá người xem có thể gồm:

- Chính người tạo nội dung.
- Người dùng khác cùng tenant.
- Người dùng thuộc tenant khác.
- Moderator hoặc support staff.
- Administrator.
- Người dùng chưa đăng nhập qua public page.

Tác động thay đổi theo quyền và origin. Một stored XSS chỉ kích hoạt trong trang admin có thể có mức độ nghiêm trọng cao vì người xem có quyền lớn hơn. Ghi rõ điều kiện cần để payload được hiển thị; không tự ý truy cập tài khoản thật hoặc vượt quyền.

### 4.4. Kiểm tra mọi nơi render dữ liệu đã lưu

Lập bảng source-to-view:

| Dữ liệu lưu | View cần kiểm tra |
|---|---|
| Comment | Detail, list, search result, notification |
| Display name | Profile, header, mention, audit view |
| File name | Upload list, preview, download dialog |
| Rich text | Detail, email preview, moderation |
| Imported record | Admin list, export preview, report |
| Ticket note | User portal, support console, email template |

Không chỉ test trang chính. Stored XSS thường xuất hiện ở một view phụ sử dụng template hoặc frontend component khác.

### 4.5. Phân biệt lưu raw với render an toàn

Lưu dữ liệu gốc không tự động là lỗi nếu mọi nơi render đều encode đúng context. Ngược lại, sanitize khi ghi database không đảm bảo mọi sink an toàn vì cùng một dữ liệu có thể được render trong HTML, attribute, URL hoặc email template.

Ghi nhận:

- Giá trị gốc được lưu như thế nào.
- Có sanitizer hoặc transformation nào lúc ghi.
- View nào thực hiện encoding.
- Có API trả dữ liệu cho frontend không.
- Có component nào dùng raw HTML hoặc dangerouslySetInnerHTML không.
- Có đường export hoặc email nào bỏ qua sanitizer không.

Ưu tiên output encoding tại điểm render theo context. Nếu sản phẩm cho phép rich HTML, dùng sanitizer có allowlist rõ ràng và vẫn encode các phần được đặt ngoài HTML fragment.

### 4.6. Stored test phải có cleanup

Sau khi test:

- Xóa comment, profile value, ticket hoặc asset fixture.
- Xóa file trong quarantine/test storage nếu được tạo.
- Xóa cache hoặc preview artifact có chứa marker nếu cần.
- Xác nhận dữ liệu không còn ở list/detail view.
- Ghi nhận cleanup đã hoàn thành hoặc ai chịu trách nhiệm.
- Không xóa record không thuộc test.

Với hệ thống có retention hoặc audit, không tự xóa log/audit ngoài scope; ghi nhận marker test và phối hợp quy trình cleanup phù hợp.

## 5. Kiểm thử DOM-based XSS

### 5.1. Tìm source phía client

DOM XSS xảy ra khi JavaScript đọc dữ liệu không tin cậy rồi đưa vào một API có thể tạo markup hoặc thực thi code. Source có thể là:

- location.search.
- location.hash.
- location.href hoặc pathname.
- document.referrer.
- window.name.
- postMessage event.data.
- localStorage hoặc sessionStorage.
- Dữ liệu từ API, WebSocket hoặc service worker.
- Nội dung từ clipboard hoặc drag-and-drop nếu ứng dụng xử lý.
- Dữ liệu import hoặc file preview được parse phía client.

Không phải mọi source đều luôn không tin cậy trong mọi use case, nhưng cần xác định ai có thể kiểm soát nó và có kiểm tra nguồn/định dạng hay không.

### 5.2. Tìm sink nguy hiểm

Các sink cần review kỹ:

- innerHTML và outerHTML.
- insertAdjacentHTML.
- document.write và document.writeln.
- DOMParser khi kết quả được đưa vào document active.
- eval, Function và các API thực thi chuỗi.
- setTimeout hoặc setInterval khi truyền chuỗi thay vì callback.
- Event handler attribute được tạo từ dữ liệu.
- URL sink như href, src, location hoặc window.open.
- CSS/style sink khi dữ liệu được diễn giải thành cú pháp hoặc URL.
- Framework API cho phép render raw HTML.

Không phải mọi sink đều có cùng tác động. Ví dụ, đặt một URL vào href cần kiểm tra scheme và destination; đặt chuỗi vào innerHTML cần kiểm soát HTML parsing. Hãy đánh giá theo API và context thực tế.

### 5.3. Sink an toàn hơn

Ưu tiên API giữ dữ liệu ở dạng text hoặc node:

~~~javascript
const output = document.querySelector("#preview");
output.textContent = untrustedValue;
~~~

Tạo element và gán thuộc tính đã được kiểm soát:

~~~javascript
const link = document.createElement("a");
link.textContent = labelFromUser;
link.href = validatedHttpUrl;
container.replaceChildren(link);
~~~

Với URL, parse bằng URL API, giới hạn scheme và origin theo nghiệp vụ. Không cho phép javascript: hoặc scheme không cần thiết. Với attribute, dùng tên attribute cố định do ứng dụng quyết định; không nhận tên attribute từ user.

Nếu cần rich HTML, dùng sanitizer được duy trì với policy allowlist, rồi dùng API render được tài liệu hóa. Không dùng regex thay HTML parser và không sửa chuỗi đã sanitize theo cách làm mất bảo đảm.

### 5.4. Trace source-to-sink

Để kiểm thử DOM XSS:

1. Tìm source được điều khiển bởi URL, storage, message hoặc API.
2. Đặt marker duy nhất vào source.
3. Theo dõi biến qua decode, concatenate, template và helper.
4. Xác định sink cuối cùng.
5. Kiểm tra có text API, safe DOM construction hoặc sanitizer đúng policy không.
6. Nếu cần, dùng canary vô hại trong môi trường test.
7. Quan sát DOM và marker thực thi.
8. Thử reload, navigation và browser khác để xác định điều kiện tái hiện.

DevTools Sources, breakpoints và call stack giúp xác định đoạn JavaScript đưa dữ liệu vào sink. Search source code theo sink API có thể hỗ trợ review, nhưng phải theo luồng dữ liệu chứ không chỉ đếm từ khóa.

### 5.5. Ví dụ DOM XSS và cách sửa

Mẫu không an toàn:

~~~javascript
const query = new URLSearchParams(location.search).get("q") || "";
document.querySelector("#result").innerHTML = query;
~~~

Mẫu an toàn khi chỉ cần hiển thị text:

~~~javascript
const query = new URLSearchParams(location.search).get("q") || "";
document.querySelector("#result").textContent = query;
~~~

Nếu yêu cầu nghiệp vụ thực sự là render rich HTML, hãy parse/sanitize bằng thư viện phù hợp với allowlist được review. Không chuyển raw query sang HTML chỉ để hỗ trợ formatting.

### 5.6. DOM XSS không nhất thiết xuất hiện trong response source

Một trang có thể tải HTML tĩnh hoàn toàn an toàn nhưng sau khi JavaScript chạy, dữ liệu từ hash hoặc storage được chèn vào DOM. Vì vậy:

- Xem response HTML ban đầu.
- Quan sát DOM sau load.
- Theo dõi network/API response.
- Kiểm tra event handler và asynchronous rendering.
- Thử tương tác mở modal, tab, preview hoặc component lazy-loaded.
- Kiểm tra state sau client-side navigation.

Nếu chỉ tìm marker trong raw response, DOM XSS có thể bị bỏ sót.

## 6. Kiểm thử theo từng output context

### 6.1. HTML text node

Khi dữ liệu chỉ cần hiển thị, ký tự có ý nghĩa với HTML phải được encode để browser tạo text node thay vì element. Kiểm tra marker chứa dấu ngoặc nhọn, ampersand và chuỗi giống tag.

Kết quả an toàn thường là:

- Marker xuất hiện như text.
- Không có element do input tạo ra.
- Không có event handler được thêm.
- Không có JavaScript marker thực thi.

### 6.2. HTML attribute

Kiểm tra dữ liệu nằm trong attribute có được quote đầy đủ và encode đúng không. Các trường hợp cần xem xét:

- Attribute có dấu nháy kép.
- Attribute có dấu nháy đơn.
- Attribute value bị nối vào markup.
- Event handler như onclick.
- URL attribute như href và src.
- Attribute name có bị điều khiển bởi input không.

Encoding cho attribute không tự xác thực URL scheme. Một href được quote đúng vẫn cần policy URL để từ chối scheme nguy hiểm và destination không mong muốn.

### 6.3. JavaScript context

Không chèn dữ liệu không tin cậy trực tiếp vào JavaScript source hoặc inline event handler. Nếu cần chuyển dữ liệu từ server sang client, ưu tiên JSON response hoặc data structure được framework serialize đúng cách.

Test các vị trí:

- String literal.
- Template literal.
- Script block.
- Inline event handler.
- JSON embedded trong HTML.
- JavaScript URL hoặc dynamic code construction.

JSON serialization không tự động bảo vệ nếu kết quả được nối vào script text mà không xử lý các ký tự có ý nghĩa với HTML parser. Ưu tiên tách data và code.

### 6.4. URL context

URL cần hai lớp kiểm soát:

1. Encode component khi đưa dữ liệu vào query hoặc path segment.
2. Validate toàn bộ URL hoặc scheme/destination trước khi điều hướng hoặc tải tài nguyên.

Kiểm tra scheme, host, port, redirect target và canonicalization. Không cho dữ liệu user quyết định javascript: URL hoặc URL tới endpoint nội bộ nếu nghiệp vụ không cho phép.

### 6.5. CSS context

Không nối input trực tiếp vào stylesheet, style block hoặc CSS declaration. CSS có grammar riêng và có thể tham chiếu URL hoặc ảnh hưởng giao diện. Ưu tiên map giá trị nghiệp vụ sang enum hoặc số có giới hạn; ví dụ themeColor chỉ chọn từ palette được duyệt.

Nếu cho phép custom CSS, cần parser/sanitizer CSS chuyên dụng, giới hạn property/value và kiểm soát URL. HTML encoding không thay CSS validation.

### 6.6. JSON context

JSON serializer bảo đảm cấu trúc JSON hợp lệ, nhưng dữ liệu sau khi parse vẫn có thể được frontend đưa vào sink nguy hiểm. Kiểm thử cả:

- API response có JSON hợp lệ.
- Content-Type là application/json.
- Client parse bằng JSON.parse hoặc framework.
- Các field text được render bằng text API.
- Không có bước chuyển JSON string thành HTML hoặc code.
- Không dùng JSONP hoặc script callback không cần thiết.

### 6.7. Bảng tổng hợp context

| Context | Rủi ro chính | Kiểm soát cần xác minh |
|---|---|---|
| HTML text | Input trở thành markup | HTML text encoding |
| HTML attribute | Thoát khỏi attribute hoặc event handler | Quoted attribute encoding, attribute name cố định |
| JavaScript | Thoát string hoặc tạo code | Tách data khỏi code, serializer phù hợp |
| URL | Scheme/destination nguy hiểm | Component encoding và URL allowlist |
| CSS | Thay đổi grammar/property hoặc URL | Enum/schema và CSS-aware handling |
| JSON | JSON parse rồi đi vào sink khác | JSON serializer và safe rendering sau parse |
| DOM | Source đi vào parser/execution sink | textContent, safe DOM APIs, sanitizer đúng use case |

Không dùng cùng một payload hoặc encoder cho tất cả context. Payload test phải được thiết kế sau khi xác định vị trí dữ liệu được chèn.

## 7. Phương pháp kiểm thử có hệ thống

### 7.1. Lập inventory input và output

Liệt kê:

- Form field và query parameter.
- Route/path parameter.
- Search/filter/sort.
- User profile và nội dung do người dùng tạo.
- Upload filename và metadata.
- API response được render ở frontend.
- Data từ message, storage và URL.
- Admin, support và moderation view.
- Error page, notification và export.

Với mỗi nguồn, ghi nơi dữ liệu được lưu, biến đổi và hiển thị. Ưu tiên field được nhiều role xem hoặc xuất hiện trong nhiều context.

### 7.2. Tạo test case theo chiều dữ liệu

Mỗi test case nên có:

| Trường | Nội dung |
|---|---|
| Test ID | Mã duy nhất |
| Source | Query, form, stored field, hash hoặc message |
| Endpoint/view | Route hoặc component |
| Output context | HTML text, attribute, JS, URL, CSS hoặc DOM |
| Account/role | Account test và quyền xem |
| Marker | Canary duy nhất |
| Expected | Text-only hoặc không có execution |
| Actual | Reflection, DOM change, execution marker |
| Evidence | Request/response, DOM, console và screenshot |
| Cleanup | Bước xóa dữ liệu test |

Điều này giúp kết quả có thể tái hiện và tránh báo cáo chung chung như “trang có XSS”.

### 7.3. Kiểm tra cả trạng thái trước và sau JavaScript

Đối với mỗi trang:

1. Ghi nhận raw response từ Network.
2. Kiểm tra DOM ngay sau parse.
3. Chờ ứng dụng hoàn tất hydration hoặc async rendering.
4. Kiểm tra DOM sau tương tác.
5. Quan sát console và CSP violation.
6. Kiểm tra marker execution.
7. Reload và kiểm tra lại trạng thái.
8. Nếu có client-side routing, thử chuyển route mà không reload.

Một ứng dụng SPA có thể render an toàn ở lần load đầu nhưng có sink không an toàn khi đổi tab hoặc nhận dữ liệu API sau đó.

### 7.4. Kiểm thử với browser khác nhau

Dùng browser và phiên bản nằm trong support matrix của sản phẩm. Ít nhất kiểm tra các engine được hỗ trợ như Chromium, Firefox và WebKit khi phù hợp.

Khác biệt browser có thể ảnh hưởng:

- Parser recovery với HTML malformed.
- CSP enforcement.
- SVG/document behavior.
- Navigation và download.
- Extension hoặc enterprise policy trong môi trường test.

Không dựa vào một browser duy nhất để kết luận tất cả người dùng đều được bảo vệ.

## 8. Browser automation cho regression test

### 8.1. Nguyên tắc automation

Automation nên:

- Dùng account và dữ liệu fixture riêng.
- Tạo marker duy nhất cho mỗi test.
- Chạy trên localhost hoặc staging được phê duyệt.
- Không gửi payload tới domain ngoài.
- Chờ app hoàn tất render.
- Quan sát marker trong DOM thay vì chỉ kiểm tra response status.
- Dọn record/file sau test, kể cả khi test fail.
- Lưu console error và request/response liên quan.

### 8.2. Ví dụ Playwright cho reflected XSS

Ví dụ sau dùng probe chỉ đặt data attribute cục bộ. Chạy trong môi trường test do nhóm kiểm soát:

~~~javascript
import { test, expect } from "@playwright/test";

test("reflected input is rendered as text", async ({ page }) => {
  const marker = "XSS-CANARY-REFLECTED-CASE-017";

  await page.goto(
    "/search?q=" + encodeURIComponent(marker)
  );

  await expect(page.locator("#search-result"))
    .toContainText(marker);

  await expect(page.locator("html"))
    .not.toHaveAttribute("data-xss-test", "executed");
});
~~~

Test này xác nhận marker hiển thị như nội dung mong đợi và không có execution marker. Nếu ứng dụng không dùng selector search-result, thay bằng selector thuộc fixture của ứng dụng.

### 8.3. Ví dụ probe thực thi có kiểm soát

Chỉ dùng trong local/staging fixture, không dùng trên dữ liệu thật:

~~~javascript
import { test, expect } from "@playwright/test";

test("unsafe HTML execution is detectable in isolated fixture", async ({ page }) => {
  const probe =
    "<svg onload=\"document.documentElement.dataset.xssTest='executed'\"></svg>";

  await page.goto(
    "/xss-test/reflected?q=" + encodeURIComponent(probe)
  );

  await expect(page.locator("html"))
    .toHaveAttribute("data-xss-test", "executed");
});
~~~

Test này chỉ xác nhận execution trong fixture có sink cố ý phục vụ kiểm thử. Trong ứng dụng thật, expected behavior là marker không được thực thi. Không triển khai endpoint test sink trong production.

### 8.4. Ví dụ kiểm thử stored XSS

~~~javascript
import { test, expect } from "@playwright/test";

test("stored content remains inert for another viewer", async ({ page, request }) => {
  const marker = "XSS-CANARY-STORED-CASE-024";

  const created = await request.post("/test-fixtures/comments", {
    data: { body: marker }
  });

  expect(created.ok()).toBeTruthy();

  try {
    await page.goto("/test-fixtures/comments/latest");

    await expect(page.locator("#comment-body"))
      .toContainText(marker);

    await expect(page.locator("html"))
      .not.toHaveAttribute("data-xss-test", "executed");
  } finally {
    await request.delete("/test-fixtures/comments/latest");
  }
});
~~~

Endpoint fixture chỉ tồn tại trong môi trường test. Dùng ID trả về từ API để cleanup chính xác trong triển khai thực tế; không xóa theo latest nếu nhiều test có thể chạy song song.

### 8.5. Ví dụ kiểm thử DOM source

~~~javascript
import { test, expect } from "@playwright/test";

test("URL fragment is displayed as text", async ({ page }) => {
  const marker = "XSS-CANARY-DOM-CASE-031";

  await page.goto(
    "/preview#" + encodeURIComponent(marker)
  );

  await expect(page.locator("#preview"))
    .toContainText(marker);

  await expect(page.locator("html"))
    .not.toHaveAttribute("data-xss-test", "executed");
});
~~~

Test này xác nhận URL fragment được hiển thị như text. Nếu component không dùng fragment, thay source bằng query, postMessage hoặc storage theo luồng dữ liệu thực tế.

### 8.6. Tránh false positive trong automation

- Marker nằm trong response source nhưng không được parse thành markup.
- Probe bị CSP chặn; cần ghi nhận policy violation và đánh giá sink.
- Browser extension làm thay đổi DOM hoặc inject script.
- Test dùng dữ liệu cũ từ cache hoặc database.
- Async rendering chưa hoàn tất khi assertion chạy.
- Một test khác đã đặt data attribute trước đó.
- Service worker trả response cũ.
- Stored fixture bị dùng chung giữa các test.

Reset page, dùng unique test ID và cô lập test data để giảm nhầm lẫn.

## 9. Công cụ hỗ trợ và giới hạn

### 9.1. Browser DevTools

Dùng:

- Network: xem request, response, headers và raw body.
- Elements: xem DOM sau parse và mutation.
- Sources: breakpoint, call stack và theo dõi source-to-sink.
- Console: JavaScript error, CSP violation và warning.
- Application/Storage: kiểm tra fixture trong local/session storage khi được phép.
- Security: xem một số thông tin origin và connection.

DevTools giúp xác định hành vi nhưng không tự động chứng minh mọi đường dữ liệu đều an toàn.

### 9.2. Proxy kiểm thử và scanner

Proxy hoặc DAST scanner có thể hỗ trợ tìm reflected input và một số stored XSS. Tuy nhiên, scanner có thể:

- Bỏ sót DOM sink chạy sau tương tác.
- Không biết dữ liệu cần được lưu rồi xem lại.
- Tạo record hoặc side effect không mong muốn.
- Không xác định đúng context.
- Báo false positive khi chỉ thấy marker trong response.
- Không kiểm tra các view chỉ dành cho role đặc biệt.

Chỉ chạy scanner trong scope được phép, cấu hình rate limit và cleanup. Xác minh thủ công mọi finding quan trọng bằng browser.

### 9.3. Static analysis và code review

Tìm các sink như innerHTML, outerHTML, insertAdjacentHTML, document.write, eval và Function; truy ngược dữ liệu từ URL, storage, message hoặc API. Kiểm tra helper encode/sanitize và cách component framework render raw HTML.

Static analysis có thể phát hiện pattern nguy hiểm nhưng không phải lúc nào cũng hiểu sanitizer, context hoặc data flow liên component. Review phải xác định sink cụ thể và điều kiện thực thi.

### 9.4. Kết hợp nhiều nguồn bằng chứng

Một finding vững chắc thường có:

- Source có thể bị attacker hoặc user kiểm soát.
- Đường dữ liệu từ source tới sink.
- Context output hoặc DOM API cụ thể.
- Bằng chứng browser parse/execute.
- Điều kiện cần để tái hiện.
- Vai trò và phạm vi người bị ảnh hưởng.
- Remediation đề xuất và regression test.

Không dùng một screenshot hoặc một chuỗi reflection làm toàn bộ bằng chứng.

## 10. Đánh giá tác động và mức độ ưu tiên

### 10.1. Những yếu tố cần xem xét

Tác động của XSS phụ thuộc:

- Ai có thể đưa dữ liệu vào.
- Ai có thể xem trang chứa dữ liệu.
- Trang chạy trên origin nào.
- Người xem có quyền gì.
- Có session hoặc dữ liệu nhạy cảm trong origin không.
- Có CSP và cookie controls không.
- Payload có cần tương tác hoặc điều kiện đặc biệt không.
- Stored content tồn tại bao lâu và có lan sang nhiều view không.
- Lỗ hổng có thể khai thác từ link công khai hay chỉ bởi người dùng nội bộ.

Không khẳng định mọi XSS đều có thể đọc mọi cookie. HttpOnly hạn chế JavaScript đọc cookie được đánh dấu HttpOnly, nhưng XSS vẫn có thể thực hiện hành động trong context người dùng và truy cập dữ liệu mà trang được phép đọc.

### 10.2. Reflected, stored và DOM có thể khác mức độ

Stored XSS thường có phạm vi rộng nếu nhiều người xem cùng nội dung, nhưng không phải lúc nào cũng nghiêm trọng hơn mọi reflected hoặc DOM XSS. Reflected XSS có thể ảnh hưởng tài khoản đặc quyền nếu endpoint dễ bị dụ truy cập. DOM XSS có thể nằm trong route chỉ admin sử dụng.

Đánh giá theo exploitability và impact thực tế, không chỉ theo nhãn phân loại.

### 10.3. CSP là defense in depth

CSP có thể chặn một số đường thực thi và giảm tác động, nhưng không thay thế output encoding, sanitizer đúng context hoặc safe DOM API. Một ứng dụng vẫn có thể có DOM injection, HTML injection hoặc đường thực thi khác dù một probe inline bị CSP chặn.

Ghi nhận CSP như một lớp giảm thiểu, đồng thời sửa source-to-sink không an toàn.

## 11. Phân tích kết quả và phân loại finding

### 11.1. Các kết quả có thể gặp

| Kết quả | Diễn giải | Hành động |
|---|---|---|
| Marker không xuất hiện | Input bị từ chối, đổi hoặc không đi tới view | Xác nhận request đúng và thử luồng khác trong scope |
| Marker xuất hiện như text | Có reflection/persistence nhưng chưa thấy XSS | Kiểm tra context và encoding |
| Element được tạo nhưng không có execution | HTML injection hoặc execution bị chặn | Xem attribute, event handler, CSP và context |
| Canary execution marker xuất hiện | JavaScript thực thi trong browser context | Ghi finding XSS và xác định impact |
| Scanner báo nhưng browser không tái hiện | Có thể false positive hoặc điều kiện chưa đủ | Xác minh source, sink và browser behavior |
| Chỉ admin view bị ảnh hưởng | Stored hoặc DOM XSS theo role | Đánh giá quyền và phạm vi người xem |

### 11.2. Ghi nhận finding

Một báo cáo nên có:

- Tiêu đề và loại XSS.
- Asset, endpoint, component hoặc view.
- Source và sink.
- Output context.
- Account/role dùng để tái hiện.
- Các bước tái hiện tối thiểu.
- Marker và probe an toàn đã dùng.
- Expected và actual behavior.
- Bằng chứng response, DOM, console hoặc automation.
- Tác động và điều kiện khai thác.
- Remediation theo context.
- Regression test đề xuất.
- Trạng thái cleanup.

Không đưa cookie, token, dữ liệu cá nhân hoặc payload có khả năng gây tác động ra ngoài vào báo cáo. Redact evidence trước khi chia sẻ.

### 11.3. Phân biệt lỗi bảo mật và lỗi hiển thị

Một ký tự bị encode hai lần có thể gây lỗi hiển thị nhưng không nhất thiết là XSS. Một element bị sanitizer loại bỏ có thể là behavior đúng. Một scanner finding có thể phản ánh chuỗi trong response nhưng không có execution.

Mô tả chính xác bằng chứng: reflection, persistence, DOM injection hay script execution. Không phóng đại finding.

## 12. Remediation và regression testing

### 12.1. Encode khi render theo context

- HTML text: dùng template auto-escaping hoặc text API.
- Attribute: quote attribute và encode đúng context; tên attribute cố định.
- JavaScript: tách data khỏi code, dùng JSON serialization đúng vị trí hoặc không nhúng dữ liệu vào script.
- URL: encode component và validate scheme/host/destination.
- CSS: dùng enum/schema hoặc parser/sanitizer CSS chuyên biệt.
- DOM: ưu tiên textContent và safe node construction.

Không encode trước khi lưu rồi dùng một representation cho mọi nơi. Cùng một dữ liệu có thể được render trong nhiều context khác nhau.

### 12.2. Sanitization cho rich HTML

Nếu sản phẩm cho phép HTML do người dùng tạo:

- Dùng thư viện sanitizer được duy trì.
- Xác định allowlist element, attribute và URL scheme.
- Loại bỏ event handler, script, nội dung active và reference không cần.
- Xử lý SVG riêng hoặc từ chối.
- Không sửa nội dung sau sanitize theo cách làm mất bảo đảm.
- Kiểm thử sanitizer với browser và các context sử dụng thực tế.
- Cập nhật thư viện khi có advisory hoặc thay đổi policy.

Không dùng regex để parse HTML hoặc xóa tag theo mẫu đơn giản.

### 12.3. Sửa DOM sink

Thay innerHTML bằng textContent khi chỉ hiển thị text. Dùng createElement và set các property an toàn khi tạo cấu trúc. Với URL, parse và allowlist scheme. Nếu bắt buộc render HTML, sanitizer phải chạy ngay trước sink theo contract rõ.

Không cho dữ liệu không tin cậy quyết định tag name, attribute name, event handler hoặc script source.

### 12.4. Regression test ở đúng đường dữ liệu

Sau khi sửa, giữ test cho:

- Reflected input ở endpoint và context đã phát hiện.
- Stored record qua mọi view bị ảnh hưởng.
- DOM source và sink trong component.
- Account role và browser đã tái hiện.
- Nội dung Unicode, quote và boundary.
- CSP behavior nếu được dùng làm defense in depth.
- API response và client rendering.
- Cleanup fixture.

Test phải xác nhận dữ liệu được hiển thị đúng và canary không thực thi. Không chỉ assert status code hoặc marker có trong response.

## 13. Sai lầm thường gặp

- **Chỉ tìm chuỗi trong response:** reflection không chứng minh JavaScript execution.
- **Chỉ kiểm tra View Source:** DOM XSS có thể xuất hiện sau khi JavaScript chạy.
- **Chỉ test trang tạo nội dung:** stored XSS có thể chỉ xuất hiện ở view khác hoặc admin console.
- **Dùng một payload cho mọi context:** HTML, attribute, JavaScript, URL và CSS có parser khác nhau.
- **Dùng alert làm bằng chứng duy nhất:** popup có thể bị browser hoặc automation chặn; marker DOM cục bộ dễ kiểm tra hơn.
- **Dùng payload gửi dữ liệu ra ngoài:** không cần thiết để xác nhận XSS và có thể gây rò rỉ.
- **Coi CSP là cách sửa chính:** CSP không thay safe output handling.
- **Coi sanitize lúc ghi là đủ:** cùng dữ liệu có thể được render trong nhiều context.
- **Dùng regex để lọc HTML:** regex không thay HTML parser và sanitizer chuyên dụng.
- **Không kiểm tra role:** admin-only stored XSS có thể có tác động lớn.
- **Không kiểm tra SPA navigation:** sink có thể chỉ chạy khi đổi route hoặc mở component.
- **Không cleanup stored fixture:** dữ liệu thử có thể ảnh hưởng người dùng hoặc test khác.
- **Tin scanner hoàn toàn:** scanner có thể bỏ sót DOM flow hoặc báo false positive.
- **Không giữ request/response evidence:** finding khó tái hiện và xác minh remediation.
- **Dùng tài khoản thật hoặc dữ liệu thật:** tăng rủi ro ngoài phạm vi test.
- **Không kiểm tra sau remediation:** lỗi có thể còn ở view hoặc sink khác.

## 14. Checklist kiểm thử

Trước và sau khi chạy test, hãy xác nhận:

- [ ] Host, endpoint, account và môi trường nằm trong scope được phép.
- [ ] Dùng dữ liệu giả và marker duy nhất cho từng test.
- [ ] Canary chỉ tạo dấu hiệu cục bộ, không đọc secret hoặc gửi dữ liệu ra ngoài.
- [ ] Đã inventory input source và output view.
- [ ] Reflected test kiểm tra response source và DOM sau parse.
- [ ] Stored test kiểm tra create, reload, viewer khác và mọi view quan trọng.
- [ ] DOM test trace source, transformation và sink.
- [ ] Đã xác định HTML text, attribute, JavaScript, URL, CSS hoặc JSON context.
- [ ] Đã phân biệt reflection, HTML injection và execution.
- [ ] Đã kiểm tra cả async rendering và client-side navigation.
- [ ] Đã kiểm tra role và origin có liên quan.
- [ ] Có browser evidence và request/response correlation.
- [ ] Scanner finding được xác minh bằng browser.
- [ ] CSP được ghi nhận như defense in depth, không thay remediation.
- [ ] Finding ghi rõ source, sink, context, impact và remediation.
- [ ] Stored fixture, file và marker được cleanup.
- [ ] Regression test xác nhận canary không thực thi sau khi sửa.

## 15. Kết luận

Kiểm thử XSS hiệu quả cần theo dõi dữ liệu từ nguồn tới điểm render và xác minh cách browser diễn giải nó. Reflected XSS yêu cầu kiểm tra dữ liệu request trong response hiện tại; stored XSS yêu cầu theo dõi vòng đời dữ liệu qua nhiều lần truy cập và nhiều nhóm người xem; DOM-based XSS yêu cầu trace source tới sink trong JavaScript phía client. Hãy xác định context trước khi chọn test case, dùng marker và canary vô hại trong môi trường được phép, phân biệt reflection với execution, lưu bằng chứng có thể lặp lại và cleanup fixture. Remediation phải xử lý đúng context bằng output encoding, safe DOM API hoặc sanitizer chuyên dụng, sau đó giữ regression test để ngăn lỗi quay lại.
