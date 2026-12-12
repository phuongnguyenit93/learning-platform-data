# Rà soát thư viện encoder, sanitizer và parser

## Mục tiêu

Ứng dụng thường dựa vào thư viện để encode output, sanitize rich HTML, parse HTML/XML/JSON/URL, xử lý file upload và chuyển đổi nội dung. Các thư viện này nằm trực tiếp trên ranh giới giữa dữ liệu không tin cậy và cách hệ thống diễn giải dữ liệu. Một lựa chọn sai, phiên bản lỗi thời hoặc cấu hình quá rộng có thể biến lớp bảo vệ thành điểm yếu: encoder dùng sai context, sanitizer bỏ sót cấu trúc nguy hiểm, parser bị khai thác để cạn CPU/bộ nhớ hoặc đọc tài nguyên ngoài dự kiến.

Rà soát thư viện không chỉ là kiểm tra có CVE hay không. Cần xác minh thư viện giải quyết đúng bài toán, được duy trì và phân phối đáng tin cậy, có semantics phù hợp với runtime và browser mục tiêu, được cấu hình theo allowlist, có giới hạn tài nguyên, và được gọi đúng cách ở mọi nơi. Một thư viện tốt vẫn có thể bị dùng sai; một thư viện không có advisory công khai vẫn có thể không đáp ứng threat model hoặc đã bị bỏ bảo trì.

Bài học tập trung vào ba nhóm:

- **Encoder:** biến dữ liệu thành representation an toàn cho một output context cụ thể, chẳng hạn HTML text, HTML attribute, JavaScript string, URL component hoặc CSS value.
- **Sanitizer:** phân tích và loại bỏ hoặc chuẩn hóa cấu trúc không được phép, thường dùng khi sản phẩm cần chấp nhận một tập con HTML hoặc định dạng rich content.
- **Parser:** đọc dữ liệu theo grammar của định dạng như HTML, XML, JSON, URL, image hoặc archive; parser cần được kiểm soát input size, complexity, entity/reference và resource usage.

Sau bài học, người học có thể:

1. Lập inventory encoder, sanitizer và parser trực tiếp lẫn gián tiếp trong ứng dụng.
2. Đánh giá mức độ phù hợp, khả năng bảo trì, provenance và rủi ro supply chain của dependency.
3. Phân biệt bảo đảm của encoder, sanitizer và parser; chọn đúng công cụ cho đúng context.
4. Review cấu hình allowlist, URL scheme, namespace, SVG và các tính năng parser.
5. Thiết kế giới hạn kích thước, độ sâu, thời gian, bộ nhớ và số lượng phần tử.
6. Theo dõi advisory, đánh giá khả năng khai thác và lập kế hoạch nâng cấp.
7. Xây dựng regression test cho encoding, sanitization, parser edge case và browser behavior.
8. Lưu bằng chứng review, owner, quyết định chấp nhận rủi ro và lịch rà soát định kỳ.

## 1. Vì sao phải rà soát các thư viện này?

### 1.1. Chúng xử lý dữ liệu ở ranh giới tin cậy

Encoder, sanitizer và parser thường nhận dữ liệu từ request, database, file upload, API bên ngoài hoặc nội dung do người dùng tạo. Kết quả của chúng có thể được đưa trực tiếp vào browser, filesystem, log, API response hoặc một parser khác.

Một lỗi có thể xuất hiện ở nhiều lớp:

- Encoder không đúng context khiến ký tự thoát khỏi HTML attribute hoặc JavaScript string.
- Sanitizer không nhận biết một element, attribute, namespace hoặc URL scheme nguy hiểm.
- Parser có lỗi memory corruption, stack exhaustion hoặc xử lý entity ngoài dự kiến.
- Parser và browser diễn giải cùng một markup khác nhau, làm sanitizer bỏ sót cấu trúc sau khi browser phục hồi HTML.
- Thư viện phụ thuộc vào package khác có lỗ hổng hoặc đã bị chiếm quyền phát hành.
- Ứng dụng gọi đúng thư viện nhưng sau đó sửa output, decode hoặc nối chuỗi làm mất bảo đảm.

### 1.2. Một dependency có thể có nhiều vai trò

Cùng một package có thể cung cấp parser và serializer, hoặc sanitizer dùng parser bên trong. Một framework có thể kéo parser qua nhiều tầng dependency mà nhóm phát triển không gọi trực tiếp.

Do đó, inventory cần gồm:

- Dependency trực tiếp được khai báo trong manifest.
- Dependency bắc cầu trong lockfile.
- Package được framework hoặc plugin nạp động.
- Runtime/browser API được dùng như parser hoặc serializer.
- Native library hoặc binary được gọi qua binding.
- Service ngoài thực hiện sanitize, parse hoặc chuyển đổi.
- Phiên bản được đóng gói trong container, serverless image hoặc desktop/mobile client.

Không chỉ tìm tên package trong source. Kiểm tra dependency tree, lockfile, SBOM hoặc artifact đã build để biết thành phần thực sự được triển khai.

### 1.3. Rủi ro không chỉ là CVE

Rà soát cần xét cả:

- **Correctness:** thư viện có xử lý đúng grammar và context không?
- **Security design:** default có an toàn, cấu hình có thể giới hạn quyền không?
- **Maintenance:** có release, xử lý issue và cập nhật security không?
- **Supply chain:** package, maintainer, repository và artifact có đáng tin không?
- **Compatibility:** behavior có nhất quán với browser/runtime được hỗ trợ không?
- **Performance:** input bất thường có làm CPU, memory hoặc queue tăng không?
- **Governance:** ai sở hữu, ai theo dõi advisory, ai phê duyệt nâng cấp?

## 2. Lập inventory và xác định phạm vi sử dụng

### 2.1. Tìm dependency trực tiếp và bắc cầu

Thu thập danh sách package từ manifest và lockfile của từng ứng dụng, worker, CLI, build tool và service. Với mỗi package, ghi:

- Tên và ecosystem.
- Phiên bản được resolve.
- Dependency trực tiếp hay bắc cầu.
- Runtime hoặc build-time.
- Thành phần nào gọi package.
- Chức năng thực tế đang sử dụng.
- Phiên bản và nguồn artifact được triển khai.
- Owner chịu trách nhiệm.

Dependency chỉ dùng lúc build vẫn có thể ảnh hưởng đến output hoặc artifact phát hành. Không bỏ qua build plugin, code generator, bundler hoặc package xử lý source map nếu chúng tham gia chuỗi phát hành.

### 2.2. Lập bản đồ luồng dữ liệu

Liên kết dependency với nguồn dữ liệu và sink:

| Nhóm thư viện | Nguồn | Sink hoặc kết quả |
|---|---|---|
| HTML encoder | User field, template data | HTML text hoặc attribute |
| JavaScript encoder/serializer | API data, server-rendered state | Script context hoặc JSON data block |
| URL encoder/parser | Query, redirect, link, resource URL | href, src, navigation hoặc HTTP client |
| CSS handling | Theme, style customization | style attribute hoặc stylesheet |
| HTML sanitizer | Rich text, comment, CMS | HTML fragment được render |
| XML parser | Upload, integration message | DOM/tree hoặc transformed output |
| JSON parser/serializer | API, queue, config | Object model hoặc response |
| Image/document parser | File upload | Thumbnail, preview hoặc converted file |
| Archive parser | Upload package | File được giải nén vào storage |

Ghi rõ dữ liệu có đi qua nhiều parser hay không. Ví dụ, HTML được sanitize rồi đưa vào template, sau đó frontend lại dùng innerHTML; hoặc XML được parse rồi serialize thành HTML. Mỗi bước là một boundary cần review.

### 2.3. Phân loại mức độ quan trọng

Ưu tiên dependency theo:

- Mức độ dữ liệu không tin cậy mà nó xử lý.
- Khả năng tạo output active như HTML, script, URL hoặc CSS.
- Mức quyền của process hoặc origin sử dụng kết quả.
- Mức độ phổ biến của dependency trong ứng dụng.
- Khả năng khai thác từ xa hoặc không cần xác thực.
- Khả năng giới hạn tài nguyên và cô lập parser.
- Mức độ khó thay thế hoặc nâng cấp.

Một parser xử lý mọi file upload ở backend có thể có mức ưu tiên cao hơn một encoder chỉ dùng cho chuỗi nội bộ đã cố định. Một sanitizer được dùng trong admin preview có thể có tác động cao nếu người dùng đặc quyền xem nội dung do người khác tạo.

## 3. Rà soát encoder

### 3.1. Encoder phải phù hợp với context

Không có một encoder chung an toàn cho mọi nơi. Chọn thư viện theo output context cụ thể:

| Context | Yêu cầu |
|---|---|
| HTML text node | Encode ký tự đặc biệt của HTML text |
| HTML attribute | Encode theo attribute context và luôn quote attribute |
| JavaScript string | Tránh nối dữ liệu vào code; nếu bắt buộc, dùng serializer/encoder chuyên dụng cho JS context |
| URL component | Encode component theo quy tắc URL; validate URL và scheme riêng |
| CSS value | Ưu tiên enum/schema; nếu cần, dùng xử lý CSS-aware |
| JSON | Dùng JSON serializer; sau parse vẫn phải render theo context |
| Shell argument | Truyền argument tách biệt; không dùng HTML/URL encoder để bảo vệ shell |

Một thư viện được gọi là HTML encoder không tự động an toàn cho script block, style block hoặc URL scheme. Review API cụ thể và context mà API cam kết hỗ trợ.

### 3.2. Kiểm tra contract và semantics

Đọc tài liệu của encoder để xác định:

- Context được hỗ trợ chính xác.
- Ký tự nào được encode và representation tạo ra.
- Có xử lý Unicode, surrogate, invalid sequence và null byte không?
- Có phân biệt text node với attribute không?
- Có encode dấu nháy đơn và kép khi cần không?
- Có xử lý URL component hay toàn URL?
- Có chuẩn hóa input trước khi encode không?
- Có behavior khác nhau giữa server và browser runtime không?
- Có trường hợp double-encoding hoặc decode không nhất quán không?

Không đánh giá dựa trên tên hàm như escape, encode hoặc sanitize. Đọc API contract, ví dụ chính thức và test của thư viện.

### 3.3. Tách encoding khỏi validation

Encoding bảo vệ representation trong context đích. Nó không xác nhận dữ liệu có hợp lệ về nghiệp vụ.

Ví dụ, HTML encoding không chứng minh URL là HTTPS hoặc hostname thuộc allowlist. URL encoding không chứng minh đường dẫn nằm trong thư mục cho phép. JSON serialization không chứng minh object không chứa secret.

Cần review hai câu hỏi riêng:

1. Giá trị có được phép theo schema và policy không?
2. Nếu được phép, nó được biểu diễn an toàn trong sink cụ thể như thế nào?

### 3.4. Tránh encode quá sớm và double-encoding

Không lưu một chuỗi HTML-encoded rồi dùng representation đó cho mọi nơi. Cùng dữ liệu có thể được hiển thị trong HTML, email, JSON, log hoặc CSV; mỗi sink có quy tắc riêng.

Pattern nên là:

~~~text
Canonical application data
        |
        +----> HTML text encoder ----> HTML text node
        |
        +----> Attribute encoder ---> quoted attribute
        |
        +----> JSON serializer ------> JSON response
        |
        +----> URL component encoder -> URL component
        |
        +----> Log serializer -------> structured log
~~~

Không decode một chuỗi không tin cậy chỉ để hiển thị đẹp hơn rồi đưa nó vào sink. Mọi bước decode có thể thay đổi ký tự và tạo ra cấu trúc mới cần được đánh giá như một boundary.

### 3.5. Review API và cách gọi

Tìm tất cả call site và xác nhận:

- Đúng hàm cho context.
- Đúng thứ tự parse, validate, encode.
- Không có raw output bypass.
- Không có decode sau encode trước khi render.
- Không có template hoặc framework escape bị tắt tùy tiện.
- Không dùng safe/trusted wrapper để đánh dấu raw input là đáng tin.
- Không nối thêm markup sau khi encode một phần.
- Error path và fallback path cũng được encode.

Đặc biệt review helper nội bộ. Một helper tên safeHtml có thể được tái sử dụng sai ở URL hoặc JavaScript context nếu contract không nói rõ.

## 4. Rà soát HTML sanitizer

### 4.1. Xác định sản phẩm có thực sự cần HTML không

Nếu chỉ cần văn bản, lưu và render text bằng text API hoặc template auto-escaping. Chỉ chấp nhận rich HTML khi có yêu cầu nghiệp vụ rõ như editor bài viết hoặc nội dung định dạng.

Mỗi tính năng cần policy riêng:

- Cho phép element nào?
- Cho phép attribute nào?
- Cho phép URL scheme và host nào?
- Có cho phép image, iframe, SVG hoặc embed không?
- Có cho phép style inline hoặc class không?
- Có cần target, rel hoặc accessibility attribute không?
- Nội dung hiển thị trong browser, email, PDF hay nhiều sink?

Không bật toàn bộ tính năng sanitizer chỉ vì package hỗ trợ chúng.

### 4.2. Ưu tiên allowlist

Sanitizer nên bắt đầu từ danh sách cho phép tối thiểu, gồm:

- Element cần thiết cho use case.
- Attribute cần thiết trên từng element.
- URL scheme và resource origin được phép.
- Namespace được hỗ trợ.
- CSS property/value được phép nếu style được hỗ trợ.
- Quy tắc xử lý link, target và rel.
- Chính sách với SVG, MathML, iframe, object và embed.

Blocklist các tag nguy hiểm đơn lẻ thường không đủ vì HTML có nhiều element, attribute, namespace và cách browser phục hồi markup.

### 4.3. Kiểm tra sanitizer có dùng parser đúng không

Sanitizer HTML phải hiểu HTML parser behavior, malformed markup, namespace và attribute. Regex hoặc thay thế chuỗi không thể mô phỏng đầy đủ cách browser tạo DOM.

Rà soát:

- Parser được sanitizer sử dụng.
- Phiên bản parser và browser compatibility.
- Xử lý malformed nesting và duplicate attribute.
- Xử lý SVG/MathML namespace.
- URL parsing và scheme normalization.
- Entity decoding và reserialization.
- Mutation XSS hoặc parser differential.
- Behavior khi fragment được đưa vào document khác.

Kết quả cần được đánh giá bằng cách parse lại trong browser context mục tiêu, không chỉ so sánh chuỗi output.

### 4.4. Kiểm tra policy URL

Một sanitizer có thể cho phép href hoặc src nhưng vẫn cần xác minh URL policy. Kiểm tra:

- Scheme được phép.
- Relative URL và protocol-relative URL.
- Host allowlist nếu có external resource.
- Credentials/userinfo trong URL.
- Port và redirect behavior.
- Whitespace, control character và encoding bất thường.
- URL đã canonicalize có thay đổi scheme hay host không.

Không dựa vào regex đơn giản để xác minh hostname. Dùng URL parser chuẩn và policy cụ thể.

### 4.5. Không sửa output sau sanitization một cách tùy tiện

Sanitizer tạo ra fragment theo policy. Nếu ứng dụng sau đó thêm attribute, đổi href, nối string, decode entity hoặc di chuyển node vào context khác, bảo đảm ban đầu có thể mất hiệu lực.

Nếu cần biến đổi:

1. Làm trên DOM/model có cấu trúc.
2. Validate các giá trị mới theo policy.
3. Không thêm event handler hoặc resource sink ngoài allowlist.
4. Sanitize lại fragment cuối nếu thay đổi có thể ảnh hưởng cấu trúc.
5. Render vào đúng context mà policy đã đánh giá.

Không đánh dấu raw string là trusted HTML chỉ vì nó đã qua một helper ở bước trước.

### 4.6. Kiểm thử mutation XSS và parser differential

Một fragment có thể được sanitizer parse theo cách này nhưng browser parse lại theo cách khác sau khi được chèn vào document. Rà soát cần kiểm tra:

- Sanitizer parser và browser parser có khác biệt không.
- Malformed markup có tạo node mới sau reparse không.
- Namespace switching có tạo element hoặc attribute ngoài policy không.
- Entity/reference có được decode thêm ở bước sau không.
- DOM mutation có làm xuất hiện sink mới không.
- Fragment có thay đổi behavior khi được đặt trong table, select, template hoặc SVG context không.

Không chỉ test output string. Kiểm tra DOM thực tế sau khi render và sau các bước hydration hoặc mutation.

## 5. Rà soát parser

### 5.1. Parser là một bề mặt tấn công

Parser xử lý grammar phức tạp và thường có đường đi qua nhiều trạng thái. Input crafted có thể gây:

- CPU exhaustion hoặc thuật toán có độ phức tạp cao.
- Memory exhaustion.
- Stack exhaustion do nesting sâu.
- Entity expansion hoặc external resource fetch.
- Decompression bomb.
- Buffer overflow hoặc memory corruption trong native code.
- Parser differential làm thay đổi cấu trúc.
- Path traversal khi archive được giải nén.
- Đọc file hoặc truy cập network nếu parser bật external reference.

Đánh giá parser theo loại dữ liệu, mức độ không tin cậy và quyền process thực hiện parse.

### 5.2. Giới hạn kích thước và độ phức tạp

Áp dụng giới hạn ở nhiều lớp:

- Request body size trước khi parse.
- File size và decompressed size.
- Số node, element, attribute hoặc token.
- Độ sâu nesting.
- Số entity/reference hoặc expansion.
- Số frame, page, entry hoặc record.
- Tổng thời gian parse.
- CPU và memory quota.
- Số parse job đồng thời.
- Số lần redirect hoặc external fetch nếu được hỗ trợ.

Giới hạn byte đầu vào không đủ nếu parser giải nén hoặc mở rộng dữ liệu. Cần giới hạn cả representation sau decode/decompression.

### 5.3. XML parser

Nếu ứng dụng không cần DTD hoặc external entity, tắt chúng. Kiểm tra:

- External general/parameter entities.
- DTD loading.
- XInclude hoặc cơ chế tương tự.
- External schema resolution.
- Network access của parser.
- Entity expansion và nesting.
- Parser error message có tiết lộ path hoặc nội dung không.
- Giới hạn input, depth, entity và thời gian.

Không cho XML parser truy cập filesystem hoặc network chỉ vì default của thư viện cho phép. Nếu cần schema, dùng schema cục bộ đã được quản lý và không resolve URL tùy ý từ tài liệu.

### 5.4. JSON parser

JSON parser cũng cần giới hạn:

- Kích thước body.
- Độ sâu object/array.
- Số phần tử.
- Độ dài string và key.
- Numeric range và overflow behavior.
- Duplicate key handling.
- Invalid Unicode hoặc encoding.
- Error message và vị trí parse.

Các runtime có thể xử lý duplicate object key khác nhau. Nếu dữ liệu được ký, xác thực hoặc dùng trong authorization, đảm bảo parser và serializer có semantics nhất quán. Không để hai thành phần hiểu cùng JSON theo hai cách khác nhau.

### 5.5. HTML và URL parser

HTML parser cần được kiểm thử với malformed markup, namespace và browser compatibility. URL parser cần chuẩn hóa scheme, hostname, port, userinfo và percent-encoding theo chuẩn.

Không tự parse HTML/URL bằng regex hoặc tách chuỗi. Không giả định parser output đã là safe output; parser chỉ tạo cấu trúc theo grammar, còn sanitizer và policy quyết định cấu trúc nào được phép.

### 5.6. Image, archive và document parser

Với file upload:

- Chọn parser được duy trì.
- Xác minh định dạng bằng nội dung và decode thực tế.
- Giới hạn pixel, frame, page, entry và decompressed bytes.
- Xử lý trong worker có quyền tối thiểu.
- Không cho parser tự tải external resource nếu không cần.
- Re-encode hoặc chuyển đổi sang format được hỗ trợ khi phù hợp.
- Quarantine trước khi publish.
- Xóa temporary file an toàn sau xử lý.

Archive extraction cần kiểm tra đường dẫn sau canonicalization, symlink, absolute path, path traversal, duplicate name và tổng kích thước sau giải nén. Không giải nén trực tiếp vào thư mục có executable hoặc dữ liệu tenant khác.

## 6. Đánh giá chất lượng và độ tin cậy của dependency

### 6.1. Tình trạng bảo trì

Xem xét:

- Ngày phát hành gần nhất và nhịp phát hành.
- Hoạt động xử lý security issue.
- Issue và pull request tồn đọng.
- Số maintainer có quyền phát hành.
- Tính rõ ràng của security policy.
- Hỗ trợ phiên bản runtime hiện tại.
- Compatibility với browser hoặc platform được hỗ trợ.
- Roadmap và kế hoạch deprecation.
- Có fork hoặc successor được dự án upstream khuyến nghị không.

Không dùng số commit hoặc độ phổ biến làm chỉ số duy nhất. Một dự án ít thay đổi có thể ổn định; nhưng parser và sanitizer bảo mật cần quy trình phản hồi lỗ hổng rõ.

### 6.2. Provenance và supply chain

Kiểm tra nguồn package và artifact:

- Package có đúng namespace và repository chính thức không?
- Có package trùng tên hoặc typosquatting không?
- Release artifact có đến từ pipeline dự kiến không?
- Có checksum, signature hoặc provenance/attestation phù hợp không?
- Install script có chạy code hoặc tải binary khác không?
- Package có dependency không cần thiết hoặc bất thường không?
- Quyền publish có tập trung vào một tài khoản không?
- Có cơ chế bảo vệ maintainer account và release token không?
- Có mirror/cache nội bộ và kiểm soát nguồn tải không?

Lockfile giúp cố định dependency graph nhưng không chứng minh package đáng tin hoặc không có lỗ hổng. SBOM giúp inventory nhưng không thay review provenance và behavior.

### 6.3. License và khả năng vận hành

Xác minh license phù hợp chính sách tổ chức, điều khoản phân phối và yêu cầu attribution. Đánh giá kích thước package, native binding, platform support, build reproducibility và khả năng vá nội bộ.

Một thư viện khó nâng cấp vì API không ổn định hoặc thiếu test có thể tạo rủi ro vận hành kéo dài. Ghi nhận chi phí migration và phương án thay thế trước khi dependency trở thành critical path.

### 6.4. API và default behavior

Đọc documentation và source khi cần để hiểu:

- Default policy là allowlist hay permissive.
- Có bật external entity, remote fetch hoặc plugin không.
- Có giới hạn tài nguyên mặc định không.
- Error mode là fail-open hay fail-closed.
- Có silently fallback khi parse lỗi không.
- Có API phân biệt trusted và untrusted data không.
- Có hỗ trợ context-specific encoding không.
- Có mutation hoặc normalization ngoài dự kiến không.

Ưu tiên API có contract rõ, default an toàn và khả năng cấu hình policy tối thiểu. Nếu phải thêm nhiều wrapper để tránh behavior nguy hiểm, đánh giá xem dependency có phù hợp không.

## 7. Theo dõi advisory và đánh giá lỗ hổng

### 7.1. Nguồn theo dõi

Dùng các nguồn phù hợp với ecosystem:

- Security advisory chính thức của dự án.
- Package registry và ecosystem advisory database.
- CVE/NVD hoặc cơ sở dữ liệu vulnerability đáng tin cậy.
- GitHub/GitLab security advisory khi dự án công bố.
- Release note và changelog.
- Vendor bulletin cho runtime hoặc native dependency.
- Scanner và SBOM inventory của tổ chức.

Không chỉ theo dõi package trực tiếp. Một lỗ hổng có thể nằm trong parser bắc cầu được sanitizer hoặc framework sử dụng.

### 7.2. Không chỉ dựa vào severity score

Khi có advisory, đánh giá:

- Phiên bản bị ảnh hưởng và phiên bản đã vá.
- Component có thực sự được deploy không.
- Code path vulnerable có được gọi không.
- Input có thể do attacker kiểm soát không.
- Parser có chạy với quyền hoặc network access nào.
- Có thể khai thác từ xa hay cần quyền trước.
- Có mitigation đang bật không.
- Dữ liệu và tenant nào có thể bị ảnh hưởng.
- Có exploit hoặc bằng chứng khai thác thực tế không.
- Nâng cấp có tương thích và regression test nào cần chạy.

Severity score hỗ trợ phân loại nhưng không thay phân tích reachability và impact trong ứng dụng.

### 7.3. Quy trình xử lý advisory

Một quy trình có thể gồm:

1. Nhận cảnh báo và xác định package/version.
2. Đối chiếu lockfile, SBOM và artifact đang deploy.
3. Xác định call site và loại dữ liệu đi vào.
4. Đọc advisory, phạm vi ảnh hưởng và bản vá.
5. Xác định mức ưu tiên theo exploitability, impact và exposure.
6. Chọn nâng cấp, cấu hình mitigation hoặc thay dependency.
7. Chạy test chức năng, security regression và performance.
8. Triển khai theo rollout có thể rollback.
9. Xác minh version thực tế sau deploy.
10. Lưu quyết định, evidence và ngày review tiếp theo.

Nếu chưa thể nâng cấp, ghi rõ lý do, owner, mitigation, deadline và điều kiện chấp nhận rủi ro. Không để exception không thời hạn.

### 7.4. Xử lý dependency không còn bảo trì

Khi upstream ngừng bảo trì:

- Xác định mức độ quan trọng và exposure.
- Kiểm tra fork hoặc successor được cộng đồng/upstream đề xuất.
- Ước lượng migration effort.
- Đóng gói dependency trong worker cô lập nếu cần thời gian chuyển đổi.
- Giới hạn input và quyền process.
- Tăng regression test và monitoring.
- Đặt deadline thay thế.

Fork nội bộ có thể là biện pháp tạm thời nhưng tạo trách nhiệm duy trì patch, review và release. Không coi việc tự sửa một CVE là thay thế dài hạn cho upstream maintenance.

## 8. Quy trình review encoder, sanitizer và parser

### 8.1. Bước 1: xác định use case và threat model

Mô tả dữ liệu nguồn, attacker control, parser/context, output sink, quyền process và tác động nếu xử lý sai. Xác định ứng dụng cần text, rich HTML, URL, JSON hay file parsing.

### 8.2. Bước 2: xác nhận dependency phù hợp

Đối chiếu chức năng cần với API chính thức. Không dùng sanitizer để thay encoder trong mọi context; không dùng parser để quyết định policy; không dùng URL encoder để xác thực URL.

### 8.3. Bước 3: review phiên bản và nguồn

Kiểm tra package name, version, lockfile, registry, provenance, license, transitive dependency và advisory. Xác định artifact đang chạy, không chỉ version trong manifest.

### 8.4. Bước 4: review cấu hình

Kiểm tra allowlist, default, parser features, external reference, resource limits, error behavior, trusted types và context-specific APIs. Lưu policy ở cấu hình có version và owner.

### 8.5. Bước 5: review call sites

Search call site, wrapper và fallback. Kiểm tra data flow từ source tới sink, decode sau encode, raw HTML bypass và mutation sau sanitize. Xác định mọi view hoặc endpoint dùng chung dependency.

### 8.6. Bước 6: kiểm thử bảo mật và tương thích

Chạy test cho context, malformed input, Unicode, boundary, parser complexity, resource limits, browser behavior và regression của ứng dụng. Kiểm thử trong runtime/browser support matrix.

### 8.7. Bước 7: quyết định và ghi nhận

Ghi kết quả đạt/chưa đạt, rủi ro còn lại, mitigation, owner, deadline, version được duyệt và trigger review tiếp theo. Nếu dependency không phù hợp, tạo kế hoạch thay thế.

## 9. Bộ test tối thiểu theo loại thư viện

### 9.1. Encoder

- HTML text và attribute có quote, ampersand, angle bracket.
- Unicode, invalid sequence và surrogate edge case.
- Double-encoding và decode không nhất quán.
- JavaScript string và dữ liệu embedded trong HTML.
- URL component, scheme và hostname validation tách biệt.
- CSS value không thể tạo property hoặc URL ngoài policy.
- Error path và fallback không bỏ qua encoder.
- Output sau serialize được parse trong context mục tiêu.

### 9.2. Sanitizer

- Tag và attribute trong allowlist.
- Tag và attribute ngoài allowlist.
- Event handler và URL scheme không được phép.
- Malformed nesting, duplicate attribute và entity.
- SVG/MathML namespace nếu có hỗ trợ.
- External resource, iframe, object và embed.
- Style attribute và CSS URL.
- Mutation XSS và parser differential.
- Fragment được render trong nhiều container context.
- DOM sau render không có node/attribute ngoài policy.

### 9.3. Parser

- Input rỗng, malformed và truncated.
- Input lớn, nesting sâu và số phần tử lớn.
- Entity expansion hoặc external reference.
- Decompression ratio và archive entry count.
- Unicode/encoding bất thường.
- Duplicate key và numeric boundary.
- Timeout, memory quota và cancellation.
- Parser error không lộ path, secret hoặc nội dung nhạy cảm.
- Worker không truy cập network/filesystem ngoài quyền.
- Kết quả parse và serialize nhất quán giữa các thành phần.

### 9.4. Regression sau nâng cấp

Mỗi lần nâng version cần chạy lại test dựa trên contract đã dùng, không chỉ test smoke. Kiểm tra behavior có thay đổi về default, output serialization, error handling, parser recovery, URL policy hoặc resource limits không.

Nếu thay sanitizer, cần kiểm thử lại DOM trong browser. Nếu thay parser, cần kiểm thử các consumer tiếp theo. Nếu thay encoder, cần kiểm thử context thực tế chứ không chỉ unit test hàm encode.

## 10. Ví dụ hồ sơ review dependency

Một record review nên chứa:

| Trường | Ví dụ nội dung |
|---|---|
| Dependency | Tên package và ecosystem |
| Version | Version resolved và version deployed |
| Role | HTML sanitizer / XML parser / HTML encoder |
| Data handled | Rich text từ người dùng |
| Call sites | Editor save, article render, admin preview |
| Trust boundary | User input sang browser DOM |
| Upstream | Repository và registry chính thức |
| Maintenance | Release activity, security policy, supported runtime |
| Advisories | Kết quả kiểm tra và phạm vi affected |
| Configuration | Allowlist, parser features, resource limits |
| Tests | Unit, integration, browser, malformed input |
| Decision | Approved / approved with conditions / replace |
| Owner | Team hoặc người chịu trách nhiệm |
| Review date | Ngày đánh giá tiếp theo |
| Exception | Rủi ro còn lại, mitigation và expiry |

Ví dụ decision:

~~~text
Dependency: html-sanitizer-library
Role: Sanitize user-authored rich text
Input: Untrusted article body
Output: HTML fragment rendered in article and moderation views
Policy: Allowlisted tags and attributes; no script, event handlers,
        arbitrary iframe, object or embed
Parser: Maintained HTML parser; SVG disabled
Limits: Request size, fragment size, node count and processing timeout
Tests: Malformed HTML, URL schemes, namespace, browser DOM and regression
Decision: Approved with conditions
Conditions: Keep dependency current; review advisories monthly;
            re-run browser suite after parser or policy changes
Owner: Application Security / Content Platform
~~~

Record phải phản ánh hệ thống thật; ví dụ trên chỉ minh họa cấu trúc hồ sơ.

## 11. Quản lý version và nâng cấp an toàn

### 11.1. Lockfile và reproducibility

Commit lockfile theo quy trình của ecosystem để cố định dependency graph. Dùng version range có chủ đích và quy tắc cập nhật rõ. Không tự động nâng mọi package production mà không có test.

Lockfile không ngăn package bị compromise hoặc vulnerability mới. Nó giúp biết chính xác version được resolve và làm build reproducible hơn.

### 11.2. Quy trình nâng cấp

- Đọc release note và migration guide.
- Kiểm tra security advisory của version cũ và mới.
- Review thay đổi API, default và parser behavior.
- Nâng cấp ở branch riêng.
- Chạy unit/integration/browser tests.
- Chạy performance và resource-limit tests cho parser.
- Kiểm tra SBOM và artifact build.
- Rollout theo môi trường và có rollback plan.
- Xác minh version thực tế sau deploy.

Không chỉ nâng package trực tiếp nếu dependency bắc cầu vẫn giữ parser vulnerable. Kiểm tra graph sau resolution.

### 11.3. Patch nội bộ và pin version

Pin version có thể giúp ổn định rollout nhưng không được dùng để trì hoãn bản vá không giới hạn. Nếu phải pin, ghi lý do, owner, deadline và điều kiện gỡ pin.

Patch nội bộ cần:

- Source diff rõ ràng.
- Review bảo mật.
- Test tái hiện lỗi.
- Test không làm hỏng behavior hợp lệ.
- Cách theo dõi upstream fix.
- Kế hoạch bỏ patch khi có bản chính thức.

### 11.4. Rollback và compatibility

Nâng cấp sanitizer/parser có thể thay đổi output và ảnh hưởng nội dung cũ. Chuẩn bị:

- Snapshot hoặc versioning dữ liệu nếu transformation có thể thay đổi nội dung lưu.
- Rollback artifact.
- Monitoring parse error và rendering regression.
- Kế hoạch xử lý content không còn hợp lệ.
- Tương thích giữa producer/consumer nếu nhiều service dùng chung schema.

Không tự động re-sanitize toàn bộ database bằng version mới mà không đánh giá tác động và có backup/rollback.

## 12. Governance và trách nhiệm

### 12.1. Ownership

Mỗi dependency quan trọng cần owner chịu trách nhiệm:

- Theo dõi advisory và release.
- Duy trì inventory/SBOM.
- Review cấu hình và call site.
- Phê duyệt version.
- Chạy regression test.
- Quản lý exception và deadline.
- Thay thế dependency khi upstream ngừng bảo trì.

Không để dependency security-critical không có owner rõ ràng.

### 12.2. Chu kỳ rà soát

Có thể đặt lịch:

- Khi thêm dependency mới.
- Khi thay major/minor version hoặc API.
- Khi thay parser, sanitizer policy hoặc output context.
- Khi có advisory hoặc incident.
- Khi thay runtime/browser support.
- Theo chu kỳ định kỳ dựa trên criticality.

Parser xử lý file không tin cậy hoặc sanitizer chạy trên nội dung public thường cần theo dõi sát hơn thư viện chỉ dùng trong build/test.

### 12.3. Exception và chấp nhận rủi ro

Nếu chưa thể thay hoặc nâng dependency, exception phải ghi:

- Lý do kỹ thuật/nghiệp vụ.
- Phiên bản và phạm vi sử dụng.
- Dữ liệu và endpoint bị ảnh hưởng.
- Khả năng khai thác.
- Mitigation đang áp dụng.
- Owner phê duyệt.
- Deadline và trigger review.
- Điều kiện đóng exception.

Không ghi “accepted” mà không có owner và thời hạn. Nếu rủi ro thay đổi, ví dụ endpoint bắt đầu nhận input public, phải review lại.

### 12.4. Evidence cho audit

Lưu:

- Dependency inventory và SBOM.
- Version deployed.
- Advisory scan result.
- Review checklist và decision record.
- Configuration/policy version.
- Test report và regression result.
- Upgrade PR hoặc release reference.
- Exception và approval record.
- Ngày review và owner.

Evidence cần đủ để người khác hiểu quyết định đã được đưa ra trên cơ sở nào. Không lưu secret, raw payload nhạy cảm hoặc file upload thật trong hồ sơ review nếu không cần.

## 13. Sai lầm thường gặp

- **Chỉ kiểm tra CVE:** bỏ qua API dùng sai, cấu hình yếu hoặc dependency không còn bảo trì.
- **Chỉ kiểm tra package trực tiếp:** parser vulnerable có thể nằm trong dependency bắc cầu.
- **Tin lockfile bảo đảm an toàn:** lockfile cố định version nhưng không chứng minh provenance hoặc không có lỗ hổng.
- **Dùng một encoder cho mọi context:** HTML, JavaScript, URL và CSS có semantics khác nhau.
- **Dùng sanitizer thay output encoding:** sanitizer chỉ phù hợp với policy rich content; text output vẫn cần encode.
- **Dùng parser như security policy:** parser tạo cấu trúc, không quyết định cấu trúc đó được phép.
- **Dựa vào regex để sanitize HTML/URL:** không mô phỏng đầy đủ parser grammar.
- **Cho phép quá nhiều tag/attribute:** tăng bề mặt attack mà không có nhu cầu.
- **Bỏ qua SVG/namespace:** sanitizer có thể cần policy riêng.
- **Không giới hạn parser:** input lớn hoặc nested có thể làm cạn tài nguyên.
- **Chỉ test chuỗi output:** bỏ qua DOM/browser interpretation và parser differential.
- **Sửa output sau sanitize:** có thể tạo lại cấu trúc nguy hiểm.
- **Không review call site:** thư viện tốt vẫn có thể được gọi sai hoặc bị bypass.
- **Nâng version mà không regression test:** thay đổi parser behavior có thể phá policy.
- **Pin version vô thời hạn:** giữ lại dependency đã biết có lỗ hổng.
- **Fork mà không có owner:** tạo thêm gánh nặng duy trì security patch.
- **Không có owner hoặc lịch review:** advisory có thể bị bỏ qua.
- **Lưu evidence có secret:** chính hồ sơ review có thể trở thành nguồn rò rỉ.

## 14. Checklist review

Trước khi phê duyệt hoặc nâng cấp encoder, sanitizer hay parser, hãy xác nhận:

- [ ] Có inventory dependency trực tiếp, bắc cầu và artifact deployed.
- [ ] Có owner và use case cụ thể cho từng dependency.
- [ ] Data source, trust boundary, parser/context và sink đã được lập bản đồ.
- [ ] Encoder được chọn đúng context; không dùng một encoder chung.
- [ ] Validation, canonicalization, sanitization và encoding được phân biệt rõ.
- [ ] Sanitizer dùng parser phù hợp, allowlist tối thiểu và policy URL rõ.
- [ ] SVG, namespace, iframe, object, embed và CSS được xử lý theo use case.
- [ ] Không sửa hoặc decode output sau sanitization theo cách làm mất bảo đảm.
- [ ] Parser tắt external entity/reference không cần thiết.
- [ ] Có giới hạn byte, depth, node, entry, decompressed size, CPU, memory và time.
- [ ] Error handling không lộ path, secret hoặc raw input nhạy cảm.
- [ ] Package name, registry, provenance, release artifact và license đã được review.
- [ ] Maintenance, security policy, runtime support và advisory được kiểm tra.
- [ ] Dependency bắc cầu và native component nằm trong phạm vi scan.
- [ ] Có test malformed input, Unicode, context boundary, parser differential và resource exhaustion.
- [ ] Có regression test trên browser/runtime được hỗ trợ.
- [ ] Lockfile và version deployed được xác minh.
- [ ] Upgrade có migration, rollout và rollback plan.
- [ ] Exception có owner, mitigation, deadline và trigger review.
- [ ] Review evidence, SBOM, test report và quyết định được lưu an toàn.
- [ ] Có lịch rà soát lại khi dependency, runtime, policy hoặc threat model thay đổi.

## 15. Kết luận

Rà soát thư viện encoder, sanitizer và parser là hoạt động quản trị ranh giới dữ liệu không tin cậy. Hãy bắt đầu từ use case và data flow, chọn công cụ theo context, xác minh API contract và default behavior, kiểm tra provenance cùng tình trạng bảo trì, giới hạn parser và review mọi call site. Theo dõi advisory trên toàn dependency graph, nâng cấp có regression test và lưu quyết định cùng owner rõ ràng. Encoder không thay validation, sanitizer không phải bộ lọc phổ quát, parser không phải policy engine; ứng dụng vẫn phải cấu hình và sử dụng từng thư viện đúng mục đích.
