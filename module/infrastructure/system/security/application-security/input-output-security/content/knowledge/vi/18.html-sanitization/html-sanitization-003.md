# Không sửa nội dung sau sanitize theo cách làm mất an toàn

## Mục tiêu

HTML sanitizer phân tích markup không tin cậy và loại bỏ hoặc chuẩn hóa những phần không nằm trong policy cho phép. Kết quả chỉ có thể được tin cậy trong phạm vi policy, phiên bản sanitizer và context sử dụng đã xác định. Nếu ứng dụng tiếp tục sửa chuỗi sau bước này, các thao tác như nối markup, thay thế bằng regex, giải mã entity, đổi URL hoặc serialize lại qua parser khác có thể tạo ra cấu trúc mới mà sanitizer chưa kiểm tra.

Một lỗi thường gặp là sanitize nội dung đầu vào, sau đó thêm thuộc tính, ghép template, chuyển đổi HTML hoặc dùng plugin để “hoàn thiện” giao diện rồi render trực tiếp. Bước biến đổi cuối có thể đưa trở lại event handler, URL không được phép, thẻ nguy hiểm hoặc cú pháp ngoài allowlist. Vì vậy, thứ tự xử lý và ranh giới tin cậy phải được thiết kế rõ ràng.

Nguyên tắc cốt lõi là thực hiện các chuyển đổi nghiệp vụ trước, sanitize sau cùng theo policy của điểm sử dụng, rồi chuyển kết quả tới đúng HTML fragment sink. Nếu cần sửa nội dung sau sanitization, phải dùng thao tác có cấu trúc, đánh giá lại các invariant và sanitize lại kết quả cuối trước khi render.

Sau bài học, người học có thể:

1. Giải thích vì sao kết quả sanitizer chỉ an toàn trong policy và context đã định nghĩa.
2. Nhận diện các phép biến đổi có thể làm mất bảo đảm sau sanitization.
3. Sắp xếp pipeline parse, transform, sanitize, serialize và render đúng thứ tự.
4. Sửa nội dung bằng DOM hoặc rich-text model thay vì thao tác chuỗi HTML tùy tiện.
5. Xử lý URL, attribute, class, style và nội dung được thêm sau sanitize theo policy riêng.
6. Quản lý bản gốc, bản sanitized, policy version và cache.
7. Kiểm thử toàn bộ chuỗi biến đổi bằng parser và trình duyệt thực tế.

## 1. Sanitizer bảo đảm điều gì và không bảo đảm điều gì?

### 1.1. Kết quả chỉ được kiểm soát theo một policy cụ thể

Sanitizer HTML thường parse markup, áp dụng allowlist hoặc policy tương đương, loại bỏ hay sửa những node và attribute không được phép rồi trả về HTML fragment. Policy có thể quy định:

- Những tag nào được giữ.
- Attribute nào được phép trên từng tag.
- Scheme và dạng URL nào được chấp nhận.
- Cách xử lý class, id, style và data attribute.
- Có cho phép SVG, MathML, custom element hoặc namespace hay không.
- Cách xử lý comment, template, nội dung lồng nhau và markup lỗi định dạng.

Kết quả được kiểm soát theo chính sách đó. Nếu policy cho phép đoạn văn, danh sách và liên kết HTTPS thì không thể mặc nhiên coi kết quả là an toàn khi đưa vào một trang có yêu cầu khác, hoặc khi chuyển sang CSS, JavaScript, URL, XML hay shell.

### 1.2. Sanitization không phải trạng thái tin cậy vĩnh viễn

Sanitization là một bước trong pipeline. Nó không gắn một dấu xác nhận vĩnh viễn lên chuỗi HTML để mọi thành phần phía sau có thể sửa tùy ý.

Ví dụ, kết quả đã sanitize có thể được xem là HTML fragment theo policy A. Nếu một module khác nối thêm thuộc tính, chèn một node mới hoặc thay URL, nội dung mới chưa chắc tuân thủ policy A. Tương tự, nếu HTML được chuyển qua một parser, serializer, template engine hoặc thư viện khác, cách biểu diễn và cây DOM có thể thay đổi.

Do đó, cần xem kết quả sanitizer như một artifact có phạm vi:

- Được tạo bởi sanitizer và cấu hình nào?
- Theo policy version nào?
- Dành cho loại nội dung nào?
- Được render ở sink nào?
- Những bước nào đã diễn ra sau khi sanitize?

Nếu không trả lời được các câu hỏi đó, không nên đưa chuỗi vào raw HTML sink.

### 1.3. Phân biệt bốn kiểm soát

| Kiểm soát | Vai trò | Ví dụ |
|---|---|---|
| Validation | Xác nhận dữ liệu đáp ứng schema và nghiệp vụ | Kiểm tra độ dài, trạng thái, quyền sở hữu |
| Canonicalization | Đưa giá trị về dạng chuẩn theo quy tắc của kiểu dữ liệu | Parse URL, chuẩn hóa định danh theo hợp đồng |
| Sanitization | Giới hạn markup được phép trong một HTML policy | Loại bỏ tag, attribute hoặc URL ngoài allowlist |
| Output encoding | Giữ dữ liệu là dữ liệu tại context đích | HTML text encoding, attribute encoding, JSON serialization |

Không dùng output encoding để thay sanitizer khi sản phẩm cần rich HTML. Không dùng sanitizer để thay validation hoặc authorization. Không dùng một kết quả sanitized cho mọi context.

## 2. Vì sao sửa sau sanitize có thể làm mất an toàn?

### 2.1. Thêm markup bằng nối chuỗi

Giả sử ứng dụng sanitize nội dung người dùng rồi bọc nó trong một template bằng cách nối chuỗi. Nếu template hoặc giá trị bổ sung không được kiểm soát, kết quả cuối có thể chứa cấu trúc mà sanitizer chưa nhìn thấy.

Mẫu rủi ro:

~~~javascript
const cleaned = sanitize(userHtml, policy);
const finalHtml = "<section>" + cleaned + userSuppliedSuffix + "</section>";
renderRawHtml(finalHtml);
~~~

Sanitizer chỉ kiểm tra userHtml. Nó không kiểm tra userSuppliedSuffix hoặc toàn bộ tài liệu sau khi ghép. Ngay cả khi phần bổ sung đến từ mã ứng dụng, lỗi nối chuỗi hoặc dữ liệu cấu hình cũng có thể làm thay đổi cấu trúc.

Nếu cần wrapper cố định, hãy tạo wrapper bằng template tin cậy hoặc DOM API. Nếu wrapper có dữ liệu động, đặt dữ liệu vào text node hoặc attribute phù hợp. Nếu thao tác cuối tạo ra HTML fragment mới, kiểm tra và sanitize fragment cuối theo policy trước khi render.

### 2.2. Thay thế chuỗi bằng regex hoặc replace

Một thao tác thay thế có thể làm xuất hiện ký tự cấu trúc, attribute mới hoặc URL khác. Ví dụ, một module có thể thay placeholder, sửa tên miền, thêm class hoặc chuyển đổi tag sau khi sanitizer chạy.

Mẫu rủi ro:

~~~javascript
const cleaned = sanitize(userHtml, policy);
const finalHtml = cleaned.replaceAll("OLD_HOST", configuredHost);
renderRawHtml(finalHtml);
~~~

Thao tác thay thế không hiểu cấu trúc HTML. Nó có thể thay nhầm text, attribute, URL hoặc một phần cú pháp. Kết quả có thể không còn tuân thủ allowlist ban đầu.

Không sửa markup bằng regex để “vá” output sanitizer. Nếu cần thay URL hoặc class, parse thành cấu trúc, chọn đúng node và attribute, xác thực giá trị mới rồi áp dụng policy cuối cùng.

### 2.3. Decode entity hoặc URL sau sanitize

Giải mã HTML entity sau sanitization có thể biến một biểu diễn dữ liệu thành ký tự có ý nghĩa cấu trúc. URL decode cũng có thể làm lộ scheme, dấu phân cách hoặc thành phần đường dẫn mà policy trước đó chưa kiểm tra ở dạng sau decode.

Không gọi HTML entity decoder hoặc URL decoder trên toàn bộ HTML fragment đã sanitize để sửa hiển thị. Nếu một trường cần decode theo hợp đồng, hãy parse và xử lý trường đó trước sanitization, hoặc parse lại cấu trúc, xác thực giá trị sau decode rồi sanitize kết quả cuối.

### 2.4. Thêm attribute hoặc đổi tag sau sanitize

Một bước trang trí giao diện có thể thêm class, target, rel, style hoặc attribute khác. Một số attribute mang ngữ nghĩa riêng, ví dụ event handler, URL, form behavior, style hoặc nội dung HTML lồng nhau.

Không cho plugin hoặc component tự thêm attribute vào HTML đã sanitize mà không có allowlist. Nếu cần thêm rel cho liên kết mở tab mới, chỉ áp dụng cho node liên kết được xác định, dùng giá trị cố định do ứng dụng quyết định và xác minh lại đầu ra. Không sao chép attribute từ một nguồn không tin cậy sang node đã sanitize.

### 2.5. Parse, serialize hoặc chuyển đổi qua parser khác

HTML parser có thể phục hồi markup sai định dạng và tạo DOM khác với cách một bộ xử lý trước đó hiểu chuỗi. Việc chuyển qua DOM, XML parser, Markdown renderer, email renderer hoặc thư viện format có thể làm thay đổi cây node và biểu diễn.

Các khác biệt parser có thể tạo ra mutation XSS (mXSS): nội dung trông như đã được làm sạch ở một bước nhưng trở thành cấu trúc khác sau khi parser khác xử lý hoặc serialize lại.

Không giả định round-trip qua parser/serializer là trung tính. Nếu nội dung đi qua một parser hoặc renderer mới, kiểm tra cây DOM cuối và áp dụng sanitizer phù hợp sau bước biến đổi.

## 3. Các thao tác cần xem xét sau sanitization

| Thao tác | Vì sao có rủi ro | Cách xử lý |
|---|---|---|
| Nối thêm HTML hoặc wrapper | Có thể tạo tag/attribute chưa được kiểm tra | Dùng template cố định hoặc DOM API; sanitize fragment cuối nếu tạo markup |
| Regex/replace trên HTML | Không hiểu cấu trúc và có thể sửa nhầm cú pháp | Parse DOM và thao tác node/attribute cụ thể |
| HTML entity decode | Có thể tái tạo ký tự markup | Decode trường dữ liệu trước sanitizer theo hợp đồng; không decode toàn fragment |
| URL decode hoặc rewrite | Có thể thay đổi scheme, host, path hoặc delimiter | Parse URL, xác thực sau biến đổi và sanitize lại |
| Thêm class hoặc attribute | Có thể tạo selector hoặc behavior ngoài policy | Allowlist theo tag và dùng giá trị cố định |
| Chèn style hoặc CSS | CSS có parser và khả năng tải tài nguyên riêng | Dùng design token hoặc CSS policy riêng |
| Chèn script/event handler | Biến dữ liệu thành mã thực thi | Không cho phép; dùng callback tin cậy trong ứng dụng |
| Markdown render sau sanitize | Renderer có thể tạo thêm HTML | Render Markdown trước, sanitize HTML cuối |
| Minify/format HTML | Có thể thay đổi token hoặc cách parser phục hồi | Dùng công cụ tương thích, kiểm thử rồi sanitize/validate đầu ra |
| Template hoặc email conversion | Context và parser đích khác nhau | Tạo representation riêng và áp dụng policy cho từng sink |
| Hydration hoặc plugin phía client | Có thể sửa DOM sau bước server | Kiểm soát module và kiểm thử DOM cuối |
| Truncate hoặc cắt chuỗi | Có thể cắt giữa tag, entity hoặc attribute | Giới hạn trước parse; cắt text node theo độ dài rồi serialize |
| Serialize lại DOM | Có thể thay biểu diễn và làm lộ khác biệt parser | Kiểm thử round-trip; sanitize sau chuyển đổi nếu còn HTML không tin cậy |

Không phải mọi thao tác đều luôn nguy hiểm. Ví dụ, thêm một text node bằng textContent không biến chuỗi thành markup. Nhưng cần phân loại chính xác thao tác, API và context. Không dùng nhận định chung “chỉ thêm một chút HTML” để bỏ qua kiểm tra.

## 4. Thiết kế pipeline để sanitization là bước cuối của xử lý markup

### 4.1. Thứ tự đề xuất

Một pipeline dễ kiểm soát:

    Nhận dữ liệu không tin cậy
              |
              v
    Xác thực quyền và loại nội dung
              |
              v
    Parse theo định dạng nguồn
              |
              v
    Validate schema và giới hạn
              |
              v
    Chuẩn hóa/biến đổi nghiệp vụ
              |
              v
    Tạo markup từ model hoặc template tin cậy
              |
              v
    Sanitize toàn bộ HTML cuối theo policy của sink
              |
              v
    Đưa vào HTML fragment sink được phép
              |
              v
    Không sửa chuỗi HTML tùy tiện sau bước này

Các bước trước sanitizer có thể thay đổi nội dung vì sanitizer sẽ kiểm tra kết quả cuối. Các bước sau sanitizer nên được giới hạn ở việc chuyển giao tới sink phù hợp và những thao tác cấu trúc đã được kiểm soát.

### 4.2. Thực hiện mọi chuyển đổi nghiệp vụ trước

Ví dụ, nếu cần thay URL cũ bằng URL mới, thực hiện thay đổi trên dữ liệu có cấu trúc trước khi render HTML:

1. Parse nội dung thành rich-text model hoặc DOM có cấu trúc.
2. Xác định đúng node liên kết theo ID hoặc loại node.
3. Parse URL mới và xác minh scheme/host theo policy.
4. Gán URL đã xác minh vào field tương ứng.
5. Render model thành HTML.
6. Sanitize HTML cuối theo policy của trang.
7. Render kết quả mà không nối hoặc decode thêm.

Cách này giúp sanitizer nhìn thấy toàn bộ markup và giá trị cuối cùng.

### 4.3. Nếu bắt buộc sửa sau sanitize

Đôi khi ứng dụng phải sửa DOM sau sanitization, chẳng hạn gắn một nhãn cố định hoặc thêm nội dung do hệ thống tạo. Khi đó:

- Chỉ dùng DOM API có cấu trúc.
- Dùng textContent cho nội dung văn bản.
- Dùng property hoặc attribute cố định và allowlist cho dữ liệu.
- Không dùng innerHTML, outerHTML, insertAdjacentHTML hoặc document.write với dữ liệu không tin cậy.
- Không thêm event handler, style, URL chưa xác minh hoặc raw fragment.
- Serialize kết quả nếu cần lưu hoặc chuyển tiếp.
- Sanitize lại fragment cuối theo policy trước khi dùng như HTML.

Một thao tác DOM an toàn ở một điểm không tự chứng minh toàn bộ cây vẫn an toàn. Đặc biệt, nếu DOM được serialize rồi parse lại, kiểm thử parser đích và sanitize lại kết quả cuối.

## 5. Xử lý dữ liệu được thêm vào sau sanitize

### 5.1. Văn bản mới

Nếu cần thêm thông báo, nhãn hoặc tên người dùng vào một fragment đã sanitize, hãy tạo text node:

~~~javascript
const label = document.createElement("span");
label.textContent = userLabel;
container.appendChild(label);
~~~

textContent giữ dữ liệu ở dạng văn bản. Không tạo chuỗi HTML bằng cách nối label vào fragment.

Nếu kết quả được serialize thành chuỗi và lưu lại, kiểm tra lại toàn bộ fragment theo policy trước khi render ở lần tiếp theo.

### 5.2. URL mới hoặc URL được cập nhật

URL phải được xử lý riêng. Một URL nằm trong nội dung đã sanitize có thể được thay đổi bởi module khác, redirect service hoặc chức năng rút gọn liên kết.

Quy trình:

1. Parse URL bằng thư viện chuẩn.
2. Xác định relative hay absolute URL theo hợp đồng.
3. Allowlist scheme.
4. Kiểm tra hostname, port hoặc origin nếu tính năng giới hạn đích.
5. Kiểm tra redirect hoặc URL sau resolve nếu hệ thống có chuyển hướng.
6. Gán qua DOM property hoặc API có cấu trúc.
7. Sanitize lại HTML cuối nếu kết quả được serialize thành markup.

Không chỉ HTML-escape URL. Encoding bảo vệ cú pháp HTML, không xác minh đích điều hướng.

### 5.3. Class, id và data attribute

Class và id có thể tác động tới CSS selector, script trong trang hoặc logic component. Nếu ứng dụng thêm class sau sanitize, dùng danh sách class cố định theo tính năng. Không cho dữ liệu người dùng đặt class tùy ý có thể ảnh hưởng thành phần ngoài vùng nội dung.

Data attribute có thể được JavaScript của ứng dụng đọc và dùng làm lệnh hoặc cấu hình. Không cho phép người dùng thêm data attribute tùy ý nếu client có behavior tự động diễn giải các thuộc tính đó. Chỉ thêm tên và giá trị đã định nghĩa.

### 5.4. Style và CSS

Không thêm style attribute hoặc thẻ style sau sanitization trừ khi có một CSS policy độc lập. CSS có thể thay đổi giao diện, che nội dung hoặc tải tài nguyên. Nếu cần nhấn mạnh hoặc bố cục, dùng class/design token do ứng dụng quản lý. Nếu tính năng thật sự cần CSS do người dùng điều khiển, parse và sanitize CSS riêng, giới hạn property/value và kiểm thử resource loading.

## 6. Không nhầm sanitized HTML với Trusted HTML ở mọi nơi

### 6.1. Phạm vi context

Kết quả sanitizer được tạo để dùng như HTML fragment theo policy cụ thể. Không chuyển nó sang:

- JavaScript string hoặc inline script.
- CSS declaration hoặc stylesheet.
- URL hoặc thuộc tính URL.
- XML document.
- Shell command hoặc truy vấn.
- Log không cấu trúc.
- HTML attribute value.

Nếu một consumer chỉ cần văn bản, hãy trích xuất text và hiển thị bằng textContent hoặc output encoding tương ứng. Nếu consumer cần JSON, serialize object dữ liệu bằng JSON serializer. Nếu cần email HTML, áp dụng policy và kiểm thử riêng cho email client.

### 6.2. Trusted Types và kiểu dữ liệu nội bộ

Một số ứng dụng dùng Trusted Types để hạn chế chuỗi tùy ý đi vào DOM sink nguy hiểm. Đây là lớp phòng vệ hữu ích khi trình duyệt và framework hỗ trợ.

Thiết kế tốt có thể dùng wrapper hoặc kiểu dữ liệu nội bộ để phân biệt:

- RawHtml: dữ liệu nguồn chưa tin cậy.
- SanitizedHtml: kết quả từ sanitizer với policy version cụ thể.
- PlainText: văn bản đã parse, không phải markup.
- UrlValue: URL đã parse và xác minh theo policy.

Chỉ module sanitizer được phép tạo giá trị SanitizedHtml. Không cung cấp hàm chung để bất kỳ thành phần nào cast một chuỗi thành trusted. Khi thay đổi nội dung hoặc policy, tạo artifact mới thay vì giữ nhãn tin cậy cũ.

Trusted Types không tự sanitize nội dung. Nó chỉ giúp kiểm soát ai có thể tạo giá trị được phép đưa vào các sink được bảo vệ.

## 7. Lưu trữ bản gốc và bản sanitized

### 7.1. Lưu trạng thái rõ ràng

Một hệ thống rich content có thể cần lưu source để người dùng chỉnh sửa lại. Nếu giữ source HTML ban đầu, phải coi nó là dữ liệu không tin cậy và không bao giờ render trực tiếp.

Có thể quản lý riêng:

| Dữ liệu | Mục đích | Quy tắc |
|---|---|---|
| Source content | Cho phép chỉnh sửa, audit hoặc reprocess | Quyền truy cập hạn chế; không render raw |
| Sanitized artifact | Dùng để hiển thị theo policy đã áp dụng | Gắn policy ID/version và sink profile |
| Plain-text extraction | Tìm kiếm, preview hoặc thông báo | Encode theo context khi hiển thị |
| Metadata | Chủ sở hữu, tenant, trạng thái, thời điểm | Validate và authorization như dữ liệu nghiệp vụ |

Không ghi đè source bằng artifact đã sanitize nếu sản phẩm cần khả năng chỉnh sửa đầy đủ, trừ khi đó là quyết định dữ liệu có chủ ý. Ngược lại, không dùng source để render khi artifact sanitized bị thiếu hoặc lỗi.

### 7.2. Gắn phiên bản policy

Sanitized artifact nên được liên kết với:

- ID policy.
- Phiên bản sanitizer.
- Phiên bản parser hoặc môi trường liên quan nếu cần.
- Thời điểm xử lý.
- Loại nội dung và sink profile.
- Phiên bản source hoặc hash để xác định artifact có còn tương ứng với source hay không.

Nếu policy thay đổi, có thể cần tái tạo artifact. Không coi bản sanitized cũ là tự động đáp ứng policy mới hoặc browser mới.

### 7.3. Cache và invalidation

Cache key cần tính đến nội dung, policy version, loại sink và các tùy chọn ảnh hưởng đến đầu ra. Nếu chỉ cache theo content ID, một artifact được tạo theo policy rộng có thể bị dùng trong nơi cần policy hẹp hơn.

Khi source hoặc policy thay đổi:

1. Đánh dấu artifact cũ hết hiệu lực.
2. Tạo artifact mới từ source hoặc model đã xác minh.
3. Sanitize theo policy hiện hành.
4. Kiểm tra kết quả và cập nhật cache nguyên tử.
5. Không phục vụ artifact cũ nếu không thể xác minh policy phù hợp.

Không để CDN hoặc cache chia sẻ HTML giữa tenant hoặc audience nếu quyền truy cập khác nhau.

## 8. Parser khác nhau, mutation XSS và round-trip

### 8.1. Cùng chuỗi có thể tạo DOM khác nhau

HTML parser có cơ chế phục hồi markup lỗi định dạng. Các browser, DOM implementation, server-side parser và thư viện sanitizer có thể khác nhau về cách xử lý một số cấu trúc. Nếu ứng dụng sanitize bằng parser A nhưng render bằng parser B, cần kiểm thử sự tương thích.

Mutation XSS có thể xuất hiện khi nội dung sau khi parse hoặc serialize lại thay đổi cấu trúc và tạo ra một cách diễn giải mới. Vì vậy, không chỉ kiểm tra chuỗi sanitizer trả về bằng regex hoặc tìm một số từ khóa.

### 8.2. Kiểm tra sau parser đích

Với nội dung quan trọng:

1. Sanitize theo policy.
2. Đưa kết quả qua parser hoặc môi trường tương đương với sink thực tế.
3. Kiểm tra DOM tree sau parse.
4. Serialize lại nếu ứng dụng có bước đó.
5. Parse lại và kiểm tra invariant lần nữa.
6. Xác nhận không xuất hiện tag, attribute, URL hoặc namespace ngoài allowlist.
7. Chạy test trên browser và webview được hỗ trợ.

Không cần kiểm tra byte-for-byte nếu mục tiêu là cấu trúc DOM; serialization có thể thay đổi khoảng trắng hoặc thứ tự attribute. Cần xác minh ngữ nghĩa và invariant của cây node.

### 8.3. Sanitizer không nhất thiết idempotent

Không giả định rằng gọi sanitizer hai lần luôn tạo cùng output hoặc luôn an toàn hơn. Cấu hình, parser và phiên bản khác nhau có thể tạo kết quả khác. Việc sanitize lặp không thay thế thiết kế pipeline đúng.

Hãy xác định một bước sanitizer có chủ sở hữu, policy và phiên bản. Khi có biến đổi sau đó, tạo một artifact mới và chạy đúng policy cuối. Dùng regression test để phát hiện thay đổi hành vi khi nâng cấp thư viện.

## 9. Ví dụ: cập nhật liên kết sau khi nội dung đã được sanitize

Giả sử một bài viết chứa nhiều liên kết. Ứng dụng muốn thêm thuộc tính rel cho liên kết mở tab mới và đổi URL của một liên kết theo cấu hình mới.

### 9.1. Cách dễ gây lỗi

~~~javascript
const cleaned = sanitize(userHtml, articlePolicy);
const updated = cleaned
  .replaceAll('target="_blank"', 'target="_blank" rel="noopener noreferrer"')
  .replaceAll("old.example", configuredHost);

renderRawHtml(updated);
~~~

Cách này sửa chuỗi mà không hiểu cấu trúc. Nó có thể thay nội dung văn bản, attribute hoặc một phần URL ngoài dự kiến. Giá trị mới không được kiểm tra theo URL policy và kết quả không qua sanitizer sau biến đổi.

### 9.2. Quy trình có cấu trúc

Cách thiết kế tốt hơn:

1. Parse nội dung thành rich-text model hoặc DOM bằng parser được chọn.
2. Xác định node liên kết theo cấu trúc.
3. Parse URL mới và xác minh scheme, host và đích theo policy.
4. Chỉ gán attribute cần thiết bằng API có cấu trúc; giá trị rel là hằng số do ứng dụng chọn.
5. Render model hoặc serialize DOM.
6. Sanitize toàn bộ HTML cuối bằng articlePolicy.
7. Đưa artifact cuối vào đúng HTML fragment sink.
8. Không tiếp tục nối hoặc decode HTML sau đó.

Nếu ứng dụng không cần lưu HTML đã sửa, có thể giữ thay đổi trong model và tạo artifact sanitized khi render. Nếu cần lưu, lưu source/model và artifact có phiên bản riêng.

## 10. Ví dụ: thêm nhãn hệ thống vào nội dung

Một trang hiển thị bài viết do người dùng gửi và muốn thêm nhãn “Đã xác minh” bên cạnh tiêu đề.

Không cần sửa chuỗi HTML đã sanitize. Tạo cấu trúc giao diện riêng:

~~~javascript
const badge = document.createElement("span");
badge.className = "verified-label";
badge.textContent = "Đã xác minh";

header.appendChild(badge);
~~~

Nhãn là nội dung do ứng dụng kiểm soát, được thêm qua DOM API. Nếu nhãn có dữ liệu động như tên người duyệt, gán qua textContent. Không dùng innerHTML để chèn nhãn.

Nếu toàn bộ giao diện sau đó được serialize thành một HTML fragment để lưu hoặc gửi tới consumer khác, hãy đánh giá policy của representation cuối và sanitize lại nếu nó còn chứa HTML không tin cậy.

## 11. Xử lý khi cần chuyển đổi sang định dạng khác

### 11.1. Email HTML

Email client có parser, CSS support và chính sách tài nguyên riêng. Không chuyển nguyên artifact đã sanitize cho web sang email rồi giả định nó phù hợp. Tạo email representation từ rich-text model hoặc source đã xác minh, áp dụng policy email hẹp hơn, loại bỏ thành phần không hỗ trợ và kiểm thử trên các client cần hỗ trợ.

### 11.2. Markdown và plain text

Nếu chuyển HTML sang Markdown hoặc plain text, dùng parser/converter hiểu cấu trúc thay vì regex. Khi Markdown được render lại thành HTML, sanitize HTML cuối vì renderer có thể tạo markup và extension riêng.

Plain-text extraction nên tạo dữ liệu văn bản, sau đó encode theo context hiển thị. Không dùng HTML decode toàn chuỗi để cố lấy text.

### 11.3. PDF, export và báo cáo

PDF renderer có thể dùng HTML/CSS hoặc một engine riêng. Nội dung sanitized cho browser không tự động an toàn trong engine đó. Giới hạn tài nguyên tải, URL, font và file được tham chiếu; áp dụng template riêng và quyền truy cập; kiểm thử output trong môi trường cô lập.

### 11.4. API trả HTML fragment

Nếu API trả HTML fragment, khai báo media type phù hợp theo hợp đồng và xác định rõ policy/sink profile. Client không nên nhận fragment rồi nối thêm chuỗi hoặc gắn event handler. Nếu client cần thay đổi, dùng component hoặc model dữ liệu thay vì chỉnh markup tùy tiện.

## 12. Kiểm thử và tiêu chí chấp nhận

Kiểm thử phải bao phủ cả nội dung đầu vào, bước biến đổi, artifact cuối và sink thực tế.

### 12.1. Kiểm thử từng bước pipeline

| Giai đoạn | Điều cần kiểm tra |
|---|---|
| Source | Nguồn, kích thước, schema và quyền |
| Parse/model | Cây cấu trúc không vượt giới hạn; parser có cấu hình rõ |
| Transform | Các thay đổi chỉ tác động node/field dự kiến |
| Sanitization | Tag, attribute, URL và namespace tuân thủ policy |
| Post-process | Không có nối chuỗi, decode hoặc raw insertion ngoài kiểm soát |
| Serialize | Output được tạo bằng serializer/parser phù hợp |
| Sink | Context đúng; không có HTML fragment trong JS, CSS, URL hoặc attribute |
| Browser | DOM cuối và network request đáp ứng invariant |
| Cache | Artifact đúng policy version và audience |

### 12.2. Invariant cần xác nhận

Có thể định nghĩa invariant sau sanitization:

- Chỉ tag trong allowlist tồn tại.
- Chỉ attribute được phép theo từng tag tồn tại.
- Không có event handler attribute.
- URL dùng scheme và đích được cho phép.
- Không có style, srcdoc, namespace hoặc custom element ngoài policy.
- Không có node hoặc attribute được thêm bởi post-process ngoài schema.
- Nội dung văn bản được giữ đúng, không bị double-encode hoặc decode ngoài ý muốn.
- Artifact được render ở đúng sink và đúng audience.

Kiểm tra invariant trên DOM sau parser đích, không chỉ trên chuỗi raw.

### 12.3. Bộ test hồi quy

Tạo test cho:

- Nội dung có markup hợp lệ theo policy.
- Nội dung có tag và attribute bị cấm.
- URL được thêm hoặc thay đổi sau sanitize.
- Entity decode và percent decode trong các field có hợp đồng.
- Nối wrapper, thêm class và thêm nhãn.
- Chuyển đổi Markdown, email, PDF và export.
- Parse/serialize nhiều lần qua parser khác nhau.
- Nội dung được cache theo policy version.
- Nội dung của tenant khác nhau và quyền truy cập khác nhau.
- Nâng cấp sanitizer, parser, framework hoặc browser support.

Mỗi lỗi phát hiện phải có regression test tại pipeline thực tế, không chỉ unit test cho hàm sanitizer.

### 12.4. Tiêu chí chấp nhận

Một pipeline có thể được coi là kiểm soát tốt khi:

- Tất cả biến đổi nghiệp vụ được xác định và thực hiện trước bước sanitizer cuối.
- Mọi thao tác sau sanitizer có hợp đồng rõ và không tạo markup không kiểm soát.
- Nếu có thay đổi làm ảnh hưởng cấu trúc hoặc giá trị nhạy cảm, artifact cuối được sanitize lại.
- Không có raw HTML path bỏ qua sanitizer.
- Artifact có policy version và sink profile.
- Mọi điểm render và chuyển đổi được lập danh sách.
- DOM cuối tuân thủ tag, attribute và URL allowlist.
- Cache không phân phối artifact sai policy hoặc sai tenant.
- Regression test bao phủ parser, browser và các pipeline chuyển đổi.

## 13. Sai lầm thường gặp

- **Sanitize rồi nối thêm HTML:** phần mới chưa được kiểm tra theo policy.
- **Dùng replace hoặc regex trên markup:** có thể làm thay đổi cấu trúc và giá trị ngoài ý muốn.
- **Decode entity sau sanitize:** có thể tái tạo ký tự cấu trúc.
- **Rewrite URL bằng chuỗi:** không xác minh scheme, host hoặc đích cuối.
- **Thêm attribute tùy ý:** có thể tạo event handler, URL hoặc behavior ngoài allowlist.
- **Thêm style sau sanitize:** CSS có parser và policy riêng.
- **Render HTML đã sanitize trong mọi context:** trạng thái chỉ áp dụng cho HTML fragment policy cụ thể.
- **Tin DOM API là đủ:** API có cấu trúc vẫn cần tên node, attribute và giá trị được kiểm soát.
- **Serialize qua parser khác mà không kiểm thử:** có thể phát sinh khác biệt parser hoặc mXSS.
- **Coi sanitizer idempotent:** output có thể đổi theo config, parser và phiên bản.
- **Dùng artifact cũ sau khi policy thay đổi:** cache có thể giữ markup không còn phù hợp.
- **Tin database là nguồn đáng tin:** dữ liệu đã lưu vẫn có thể cần re-sanitize.
- **Chỉ kiểm tra chuỗi sanitizer trả về:** không chứng minh DOM cuối an toàn.
- **Bỏ qua email, PDF, preview và admin:** mỗi consumer có parser và sink khác nhau.
- **Để plugin sửa DOM tùy ý:** plugin có thể thêm node hoặc attribute sau kiểm soát.
- **Không có chủ sở hữu policy:** không ai chịu trách nhiệm khi allowlist hoặc thư viện thay đổi.

## 14. Checklist review

Trước khi render hoặc phân phối nội dung HTML đã sanitize, hãy xác nhận:

- [ ] Đã xác định source, loại nội dung, audience và sink đích.
- [ ] Validation, authorization và các chuyển đổi nghiệp vụ đã hoàn tất trước bước sanitizer cuối.
- [ ] Sanitizer được cấu hình bằng policy cụ thể và phiên bản được ghi nhận.
- [ ] Không nối chuỗi hoặc dùng regex để sửa HTML sau sanitize.
- [ ] Không HTML-decode hoặc URL-decode toàn fragment sau sanitize.
- [ ] URL được parse và xác minh sau mọi thao tác rewrite.
- [ ] Tag, attribute, class, id, style và namespace được kiểm soát theo policy.
- [ ] Nội dung bổ sung dùng textContent hoặc DOM API có cấu trúc.
- [ ] Nếu DOM hoặc markup thay đổi sau sanitize, kết quả cuối được đánh giá và sanitize lại.
- [ ] Không dùng HTML fragment như JavaScript, CSS, URL, XML hoặc shell input.
- [ ] Template, Markdown renderer, email converter và PDF engine có pipeline riêng.
- [ ] Raw source không bao giờ được render trực tiếp.
- [ ] Artifact lưu trữ có policy ID/version, sink profile và trạng thái hợp lệ.
- [ ] Cache key và invalidation tính đến content version, policy version và audience.
- [ ] DOM cuối được kiểm tra bằng parser/browser tương thích.
- [ ] Có regression test cho mutation, decode, rewrite, parser round-trip và post-processing.
- [ ] Plugin và client-side hydration không thể thêm markup ngoài kiểm soát.
- [ ] Log chỉ ghi metadata cần thiết, không ghi payload nhạy cảm không cần thiết.

Kết quả sanitizer chỉ giữ được ý nghĩa bảo mật khi nội dung không bị biến đổi ngoài policy đã kiểm tra. Hãy thực hiện parse, validation và mọi chuyển đổi nghiệp vụ trước; sanitize toàn bộ markup cuối theo policy của sink; rồi render qua đúng HTML fragment sink mà không nối, decode hoặc sửa chuỗi tùy tiện. Khi buộc phải thay đổi sau sanitization, dùng API có cấu trúc, xác minh lại invariant và sanitize artifact cuối trước khi phân phối.
