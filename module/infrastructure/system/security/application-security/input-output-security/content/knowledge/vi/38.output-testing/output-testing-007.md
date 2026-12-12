# Test double encoding và canonicalization mismatch

Kiểm thử output phải xác minh dữ liệu được diễn giải đúng tại nơi nhận cuối cùng. Một chuỗi có thể đi qua nhiều lớp encode, decode, parse và chuẩn hóa trước khi được render hoặc dùng để truy cập tài nguyên. Nếu producer mã hóa một lần, gateway giải mã, consumer giải mã thêm lần nữa hoặc hai thành phần chuẩn hóa theo quy tắc khác nhau, giá trị cuối cùng có thể khác với giá trị đã được kiểm tra. Sai lệch đó có thể tạo ra XSS, injection, path traversal, bypass allowlist, lỗi phân quyền hoặc hỏng dữ liệu.

Double encoding là tình huống một giá trị đã được encode lại như dữ liệu thô, khiến chuỗi escape bị encode thêm một lớp. Canonicalization mismatch xảy ra khi các thành phần không thống nhất cách chuyển biểu diễn về dạng chuẩn hoặc so sánh các dạng khác nhau. Hai hiện tượng có liên quan nhưng không đồng nhất: double encoding là một kiểu sai lệch giữa các lớp biểu diễn; canonicalization mismatch có thể xuất hiện ngay cả khi không có encode hai lần, chẳng hạn khi hai parser xử lý dấu phân cách hoặc Unicode khác nhau.

Mục tiêu kiểm thử là xác định rõ:

- Giá trị ban đầu là byte hay chuỗi đã decode.
- Thành phần nào sở hữu trách nhiệm encode, decode, parse và canonicalize.
- Số lần mỗi lớp encoding được xử lý.
- Giá trị nào được dùng cho validation, authorization và thao tác cuối cùng.
- Output được encode theo đúng ngữ cảnh đích và không bị encode hoặc decode thêm ở lớp sau.

## 1. Phân biệt encoding, decoding và canonicalization

Các thao tác này có vai trò riêng:

| Khái niệm | Mục đích | Ví dụ | Rủi ro khi dùng sai |
|---|---|---|---|
| Encoding | Biểu diễn dữ liệu theo cú pháp của một giao thức hoặc ngữ cảnh. | URL percent-encoding, HTML entity encoding, JSON serialization. | Encode sai ngữ cảnh hoặc encode lặp làm thay đổi dữ liệu. |
| Decoding | Khôi phục dữ liệu theo một lớp encoding đã được quy định. | Giải mã percent-encoding trong URL path hoặc parse JSON escape. | Decode lặp có thể biến dữ liệu thành cú pháp hoặc ký tự phân cách mới. |
| Parsing | Diễn giải cấu trúc của một định dạng. | URL parser, HTML parser, JSON parser, multipart parser. | Parser khác nhau có thể diễn giải cùng input khác nhau. |
| Canonicalization | Chuyển các biểu diễn được quy định tương đương về một dạng chuẩn. | Unicode NFC cho định danh; resolve path theo quy tắc filesystem. | Chuẩn hóa khác nhau khiến kiểm tra và thao tác dùng hai giá trị khác nhau. |
| Validation | Kiểm tra giá trị có được phép theo schema và nghiệp vụ hay không. | Allowlist mã tài nguyên, kiểm tra scheme URL, giới hạn độ dài. | Validation trên dạng chưa chuẩn có thể bỏ sót biểu diễn tương đương. |
| Output encoding | Bảo đảm dữ liệu được hiểu là dữ liệu trong đúng sink. | HTML-escape text, JSON serializer, truyền process arguments riêng. | Encoder không đúng ngữ cảnh có thể dẫn đến injection hoặc XSS. |

Không có một hàm encode hoặc decode chung an toàn cho mọi định dạng. HTML entities, URL percent-encoding, JSON escapes và JavaScript string escaping có quy tắc khác nhau. Một chuỗi được encode an toàn cho HTML text chưa chắc an toàn cho HTML attribute, JavaScript, URL hoặc CSS.

## 2. Double encoding hình thành như thế nào?

Double encoding thường xảy ra khi một lớp xử lý nhận chuỗi đã encode nhưng coi nó là dữ liệu thô rồi encode thêm lần nữa. Ví dụ, ký tự phần trăm trong một URL đã được percent-encode thành dạng có escape; nếu tiếp tục percent-encode toàn bộ chuỗi, dấu phần trăm của escape trước cũng bị encode. Khi một lớp phía sau decode, kết quả chỉ trở về trạng thái đã encode trước đó, không phải giá trị ban đầu.

Một số nguyên nhân phổ biến:

- Producer encode dữ liệu trước khi lưu, consumer lại coi giá trị đã encode là chuỗi thô và encode lại.
- Framework tự encode tham số URL nhưng ứng dụng encode thủ công trước khi gọi framework.
- Middleware decode một lớp, sau đó controller hoặc thư viện decode lại.
- Một dịch vụ lưu HTML entity-encoded text rồi template engine encode lần nữa khi render.
- Dữ liệu JSON được serialize, sau đó serialize thêm lần nữa thành một chuỗi JSON chứa JSON.
- Một lớp encode path segment, lớp khác encode toàn bộ URL như một chuỗi duy nhất.

Double encoding không phải lúc nào cũng sai. Một giao thức có thể cần biểu diễn một chuỗi đã encode bên trong một lớp bao ngoài, chẳng hạn JSON chứa một URL. Điều quan trọng là hợp đồng phải chỉ rõ lớp nào chứa lớp nào và consumer phải giải mã đúng cấu trúc đó. Lỗi xảy ra khi các lớp không phân biệt dữ liệu thô với dữ liệu đã encode hoặc tự giải mã theo phỏng đoán.

### 2.1 Ví dụ với URL percent-encoding

Giả sử một giá trị chứa khoảng trắng được đưa vào URL path. Một lần encode tạo biểu diễn percent-encoded. Nếu ứng dụng encode lại toàn bộ chuỗi đã encode, dấu phần trăm cũng được mã hóa. Một consumer giải mã một lần sẽ nhận lại chuỗi vẫn còn escape thay vì giá trị ban đầu.

~~~text
Raw segment:       report final.txt
Encoded once:      report%20final.txt
Encoded again:     report%2520final.txt
Decode once:       report%20final.txt
Decode twice:      report final.txt
~~~

Nếu gateway kiểm tra chuỗi sau một lần decode nhưng backend decode thêm lần nữa, hai lớp có thể không đồng ý về tên tài nguyên. Cần test ở ranh giới thật của URL parser và router, không chỉ gọi hàm decode độc lập.

### 2.2 Ví dụ với HTML entities

Khi text được encode cho HTML text context, dấu ampersand và dấu ngoặc nhọn được biểu diễn bằng HTML character references. Nếu một lớp encode trước khi lưu, rồi template engine tự động encode khi render, người dùng có thể nhìn thấy chuỗi entity thay vì ký tự mong muốn. Ngược lại, nếu một lớp decode entity sau khi đã render hoặc trước một sink khác, dữ liệu có thể trở thành markup.

Test phải phân biệt:

- Text thô được truyền tới template engine và được auto-escape đúng một lần.
- Text đã HTML-encoded được xử lý theo hợp đồng riêng, không bị encode hoặc decode ngầm.
- Nội dung HTML được cho phép phải đi qua sanitizer chuyên dụng và vẫn được xuất trong đúng ngữ cảnh.
- HTML entity không được dùng như một cách giữ bí mật; người dùng có thể đọc và giải mã chúng.

### 2.3 Ví dụ với JSON lồng nhau

Một API có thể trả object JSON, nhưng ứng dụng lại serialize object đó thành chuỗi rồi đặt chuỗi vào một trường JSON khác. Đây có thể là thiết kế hợp lệ nếu schema quy định trường đó là JSON text. Tuy nhiên, nếu consumer nghĩ rằng trường là object, nó có thể parse sai số lần hoặc xử lý chuỗi escape khác nhau.

Kiểm thử cần xác minh schema của từng lớp: response ngoài là JSON object hay JSON string; trường con có kiểu string hay object; parser nào chịu trách nhiệm parse lớp bên trong. Không parse lặp một trường chỉ vì nó trông giống JSON.

## 3. Canonicalization mismatch giữa các thành phần

Canonicalization mismatch xuất hiện khi hai thành phần cùng nhận một dữ liệu nhưng tạo ra dạng chuẩn khác nhau. Các nguyên nhân thường gặp gồm:

- Khác số lần percent-decode hoặc HTML entity decode.
- Khác quy tắc Unicode normalization, case folding hoặc xử lý whitespace.
- Khác cách parse URL path, query, duplicate parameter hoặc dấu phân cách đã mã hóa.
- Khác cách xử lý dấu gạch chéo xuôi/ngược, dấu chấm đơn/lùi và symlink trong filesystem.
- Khác charset hoặc cách xử lý byte sequence lỗi.
- Khác cách parse JSON có khóa trùng, số lớn hoặc kiểu dữ liệu bất thường.
- Khác quy tắc chuẩn hóa hostname, IDNA, dấu chấm cuối hoặc port.

Ví dụ, WAF kiểm tra path sau một lần decode và không thấy đoạn lùi thư mục. Backend tiếp tục decode rồi router resolve path thành một tài nguyên khác. Một ví dụ khác là gateway kiểm tra query parameter đầu tiên trong khi backend sử dụng giá trị cuối cùng khi tham số bị lặp. Cả hai trường hợp đều khiến kiểm soát ở lớp trước không còn áp dụng cho giá trị thực tế.

### 3.1 Kiểm tra một giá trị, sử dụng một giá trị khác

Đây là lỗi cốt lõi cần phát hiện:

1. Hệ thống nhận một biểu diễn đầu vào.
2. Một thành phần chuẩn hóa hoặc decode để kiểm tra.
3. Thành phần khác parse hoặc decode lại.
4. Giá trị được dùng để truy cập tài nguyên khác với giá trị đã được kiểm tra.

Để tránh lỗi, cần lưu và truyền một giá trị chuẩn có kiểu rõ ràng sau khi parse. Authorization và thao tác cuối cùng phải dùng cùng định danh đã kiểm tra. Không dựng lại path, URL hoặc resource identifier từ chuỗi thô ở bước sau.

## 4. Xây dựng hợp đồng biểu diễn cho từng ranh giới

Trước khi kiểm thử, ghi rõ hợp đồng dữ liệu giữa producer, proxy, gateway, consumer và sink:

| Thành phần hợp đồng | Câu hỏi cần trả lời |
|---|---|
| Kiểu dữ liệu | Giá trị là byte, text, URL, path segment, JSON object hay chuỗi JSON? |
| Charset | UTF-8 hay charset khác? Byte lỗi được từ chối hay xử lý theo quy tắc nào? |
| Encoding | Lớp encoding nào được áp dụng và ở thành phần nào? |
| Decoding | Thành phần nào giải mã lớp đó? Có bảo đảm chỉ xử lý một lần không? |
| Parser | Thư viện hoặc framework nào phân tích định dạng? Cấu hình có thống nhất không? |
| Canonicalization | Dạng chuẩn nào được áp dụng cho trường này? Có phụ thuộc hệ điều hành hoặc phiên bản thư viện không? |
| Validation | Validation chạy trên dạng nào? Giá trị nào được dùng sau khi validation thành công? |
| Authorization | Quyền được kiểm tra trên principal và resource identifier nào? |
| Output sink | Dữ liệu được đưa vào HTML text, attribute, URL, JavaScript, JSON, SQL, shell hay log? |
| Lỗi | Dữ liệu mơ hồ, lỗi encoding hoặc parser failure bị từ chối như thế nào? |

Không đánh dấu một chuỗi bằng một cờ chung kiểu “safe” hoặc “encoded”. Nếu cần biểu diễn trạng thái, dùng kiểu hoặc tên biến chỉ rõ ngữ cảnh, ví dụ rawBytes, parsedUrl, canonicalPath và htmlText. Một giá trị HTML-encoded không được coi là URL-encoded hoặc JavaScript-safe.

## 5. Quy trình kiểm thử double encoding

Có thể tổ chức kiểm thử theo các bước sau:

1. **Xác định điểm vào:** ghi lại byte hoặc chuỗi đầu vào chính xác, Content-Type, charset và giao thức.
2. **Theo dõi từng lớp:** xác định thành phần encode, decode và parse; ghi nhận giá trị sau mỗi ranh giới trong môi trường test.
3. **Tạo cặp dữ liệu:** gồm raw, encoded once, encoded twice, malformed escape và biểu diễn tương đương theo hợp đồng.
4. **Xác định kết quả kỳ vọng:** giá trị nào phải được parse, chấp nhận, từ chối hoặc giữ nguyên.
5. **Kiểm tra validation:** xác minh allowlist, schema và giới hạn chạy trên giá trị chuẩn sẽ được dùng.
6. **Kiểm tra authorization:** xác minh cùng resource identifier đã kiểm tra được dùng trong thao tác cuối cùng.
7. **Kiểm tra sink:** quan sát DOM, URL thực tế, JSON object, câu truy vấn đã parameterize hoặc process arguments.
8. **Kiểm tra lỗi:** dữ liệu mơ hồ hoặc sai encoding phải thất bại an toàn và không rơi vào nhánh xử lý ít kiểm soát hơn.

Trong test tích hợp, ghi lại biểu diễn tại các ranh giới bằng fixture giả lập. Tránh ghi token, mật khẩu hoặc dữ liệu cá nhân thật. Log test cần chỉ rõ đó là byte thô, chuỗi đã parse hay dạng chuẩn để không vô tình tạo thêm một lớp encode trong chính công cụ quan sát.

## 6. Ma trận test double encoding

Một ma trận cơ bản nên bao phủ cả encoding hợp lệ và biểu diễn lặp:

| Lớp | Trường hợp test | Kết quả cần xác minh |
|---|---|---|
| URL percent-encoding | Raw segment, encode một lần, encode hai lần. | Router xử lý đúng số lần theo hợp đồng; không decode ngoài ý muốn. |
| URL separator | Slash, backslash và separator đã encode. | Gateway và backend thống nhất path; dạng bị cấm bị từ chối. |
| HTML entity | Text thô, entity-encoded text, entity-encoded nhiều lớp. | Template encode đúng một lần; không decode entity thành markup ngoài ý muốn. |
| JSON | Object, JSON string, JSON string lồng nhau. | Schema quyết định số lần parse; không tự parse lặp. |
| Unicode | NFC/NFD và chuỗi có ký tự tương thích. | Các dịch vụ dùng cùng quy tắc canonicalization cho trường tương ứng. |
| Form/query | Dấu cộng, percent-encoding, tham số trùng. | Parser query và backend chọn cùng giá trị hoặc từ chối tham số mơ hồ. |
| Charset | UTF-8 hợp lệ, byte lỗi, charset khai báo không khớp. | Hành vi decode nghiêm ngặt và nhất quán. |
| Filesystem path | Dấu chấm lùi, dấu phân cách khác nền tảng, symlink. | Resolve path và kiểm tra containment trên cùng giá trị cuối cùng. |

Mỗi test case nên lưu input dưới dạng byte hoặc chuỗi có biểu diễn chính xác, không chỉ ghi một chuỗi hiển thị. Với Unicode, lưu code point hoặc byte fixture. Với URL, ghi rõ thành phần path hay query. Với HTML, ghi rõ sink là text node, attribute hay script-data.

## 7. Ví dụ kiểm thử URL và path traversal

URL path thường đi qua reverse proxy, gateway, router và filesystem. Các lớp này có thể decode hoặc chuẩn hóa path theo quy tắc khác nhau. Test cần bao gồm:

- Path segment chứa khoảng trắng và ký tự Unicode.
- Percent escape hợp lệ và escape không hoàn chỉnh.
- Dấu phân cách được percent-encode.
- Chuỗi encode nhiều lớp có thể trở thành dấu chấm hoặc separator sau decode.
- Dấu chấm đơn và đoạn lùi thư mục.
- Backslash trên hệ điều hành có hỗ trợ nó như separator.
- Path tuyệt đối, drive prefix và UNC path nếu ứng dụng chạy trên nền tảng tương ứng.
- Symlink hoặc thay đổi filesystem giữa bước kiểm tra và bước mở file.

Ví dụ test fixture:

~~~text
Case A
Input: /documents/annual%20report.pdf
Expected: one URL parse produces the documented path segment

Case B
Input: /documents/%252e%252e%252fprivate.txt
Expected: reject ambiguous or forbidden encoded traversal; never decode repeatedly

Case C
Input: /documents/%2Fprivate.txt
Expected: behavior matches the router contract; reject if encoded separator is disallowed
~~~

Không chỉ kiểm tra chuỗi sau decode. Hãy kiểm tra path đã resolve bằng API filesystem và xác nhận nó nằm bên trong thư mục gốc được phép. Tránh dùng so sánh tiền tố chuỗi để xác định containment. Với upload hoặc archive, kiểm tra cả symlink, đường dẫn tuyệt đối và giới hạn kích thước sau giải nén.

## 8. Ví dụ kiểm thử HTML và XSS

HTML entity encoding được áp dụng theo ngữ cảnh. Test nên xác minh:

- Text node hiển thị ký tự như văn bản, không tạo thêm element hoặc attribute.
- HTML attribute giữ nguyên cấu trúc và không thoát khỏi dấu nháy.
- URL trong attribute được kiểm tra scheme trước khi HTML-encode.
- Dữ liệu không được đưa vào event handler hoặc inline script bằng nối chuỗi.
- Template engine auto-escape không nhận dữ liệu đã encode như thể đó là text thô mà không có hợp đồng rõ ràng.
- Không có bước decode entity sau khi dữ liệu đã đi vào DOM theo cách biến text thành markup.

Ví dụ, nếu một trường bình luận được lưu dưới dạng text thô, mỗi lần render cần dùng cơ chế auto-escape của template hoặc DOM text API. Không lưu sẵn HTML-escaped text rồi dùng lại trong nhiều sink khác nhau. Nếu sản phẩm cho phép người dùng tạo HTML định dạng, phải dùng sanitizer allowlist chuyên dụng; encoding không thay thế sanitization cho nội dung HTML được cho phép.

Test nên kiểm tra cả DOM sau render và response HTML ban đầu. Một chuỗi có thể hiển thị bình thường trong trình duyệt nhưng response vẫn chứa secret hoặc markup nguy hiểm trong một vùng ẩn.

## 9. Kiểm thử JSON và dữ liệu lồng nhau

Double serialization có thể khiến một object trở thành chuỗi JSON chứa escape. Điều này có thể hợp lệ khi schema quy định JSON text, nhưng nguy hiểm nếu consumer parse thêm lần nữa theo phỏng đoán.

Test cần kiểm tra:

- Content-Type và charset của response.
- Kiểu của từng trường trong schema: object, array, number hay string.
- JSON serializer và parser được sử dụng ở mỗi lớp.
- Hành vi với duplicate key, escape Unicode, surrogate pair lỗi và dữ liệu lồng sâu.
- Không parse một trường string lần nữa nếu hợp đồng không quy định.
- Không serialize object nội bộ chứa secret hoặc trường ngoài quyền truy cập.
- Khi JSON được nhúng trong HTML script-data, xử lý riêng ngữ cảnh nhúng; JSON serialization đơn thuần không bảo đảm an toàn cho mọi vị trí HTML.

Một test round-trip cần xác minh object sau serialize rồi parse tương đương theo schema, không chỉ so sánh chuỗi JSON. Thứ tự key và khoảng trắng có thể thay đổi mà không làm thay đổi ngữ nghĩa object, trong khi duplicate key hoặc kiểu dữ liệu lại có thể làm thay đổi cách diễn giải.

## 10. Kiểm thử Unicode và charset mismatch

Canonicalization mismatch cũng có thể xảy ra khi các lớp không thống nhất charset hoặc normalization:

- Producer gửi UTF-8 nhưng gateway diễn giải theo charset khác.
- Một thành phần thay byte lỗi bằng ký tự thay thế trong khi thành phần khác từ chối.
- Producer normalize NFC, consumer giữ nguyên NFD hoặc áp dụng NFKC.
- Một dịch vụ trim khoảng trắng Unicode trong khi dịch vụ khác giữ nguyên.
- Một lớp case-fold tên định danh nhưng lớp khác phân biệt hoa/thường.
- IDNA hoặc xử lý hostname khác phiên bản giữa proxy và ứng dụng.

Test cần dùng byte fixture thật cho encoding lỗi, code point fixture cho normalization và kiểm thử hợp đồng giữa các service. Với định danh, kiểm tra uniqueness và authorization trên dạng chuẩn thống nhất. Với mật khẩu, token, chữ ký và dữ liệu opaque, không normalize hoặc trim ngoài quy tắc giao thức.

Normalization không loại bỏ homoglyph hoặc mọi ký tự vô hình. Nếu ứng dụng cần ngăn tên hiển thị gây nhầm lẫn, hãy kiểm thử chính sách ký tự được phép và cách hiển thị riêng; đừng kỳ vọng NFC/NFKC giải quyết toàn bộ vấn đề.

## 11. Kiểm tra giá trị đã validate chính là giá trị được sử dụng

Một kiểm thử quan trọng là xác nhận không có chênh lệch giữa giá trị validation và giá trị thao tác:

1. Thu thập raw input tại ranh giới đầu tiên.
2. Parse và canonicalize bằng quy tắc được công bố.
3. Validate giá trị canonical.
4. Thực hiện authorization trên cùng resource identifier.
5. Truyền chính giá trị đó tới database, filesystem hoặc upstream.
6. Kiểm tra rằng không có lớp sau decode, normalize hoặc biến đổi thêm.

Có thể dùng kiểu dữ liệu riêng để giảm nhầm lẫn giữa RawInput, ParsedValue và CanonicalResourceId. Tránh đưa chuỗi thô trở lại API truy cập tài nguyên sau khi đã kiểm tra một giá trị khác.

Với SQL, dùng prepared statement để dữ liệu luôn là parameter; không dựa vào canonicalization để ngăn SQL injection. Với shell, truyền executable và argument riêng qua process API; không ghép chuỗi command. Với URL, dùng parser chuẩn và kiểm tra từng thành phần. Với filesystem, resolve path bằng API nền tảng rồi kiểm tra containment.

## 12. Property-based testing và fuzzing

Double encoding và canonicalization mismatch có nhiều biến thể khó liệt kê hết. Property-based testing và fuzzing giúp tạo chuỗi escape, ký tự Unicode, byte lỗi và cách kết hợp nhiều lớp biểu diễn.

Các thuộc tính hữu ích:

- **Encode/decode round-trip:** với dữ liệu hợp lệ theo một charset và giao thức, encode rồi decode đúng một lần khôi phục giá trị theo hợp đồng.
- **Không decode lặp:** một lớp parser không tự giải mã lại dữ liệu đã được parser trước xử lý.
- **Normalization idempotence:** canonicalize một giá trị đã chuẩn hóa lần nữa không làm thay đổi dạng chuẩn theo thuật toán đã chọn.
- **Canonical equivalence:** các biểu diễn được hợp đồng quy định tương đương phải cho cùng canonical value.
- **Invalid encoding rejection:** byte sequence lỗi bị từ chối nhất quán ở các thành phần.
- **Stable authorization target:** resource identifier được kiểm tra là identifier được dùng trong thao tác cuối cùng.
- **Context-safe output:** dữ liệu sau encode không tạo cú pháp mới trong sink.
- **Bounded resource use:** chuỗi lồng sâu hoặc nhiều escape không gây vòng lặp decode hoặc tiêu thụ tài nguyên vô hạn.

Fuzzer phải có giới hạn kích thước, thời gian và bộ nhớ. Mỗi lỗi cần lưu seed và fixture tái hiện được. Không dùng secret hoặc dữ liệu cá nhân production làm corpus nếu chưa được khử định danh và phê duyệt.

## 13. Ma trận kiểm thử tích hợp

| Luồng | Lỗi cần mô phỏng | Bằng chứng cần thu thập |
|---|---|---|
| Browser → CDN → gateway → API | Proxy và backend decode khác số lần. | Path sau từng parser, route cuối cùng và quyết định validation. |
| Producer → queue → consumer | Producer gửi dữ liệu đã encode, consumer encode/decode lại. | Schema version, byte payload, parsed value và canonical value. |
| Form → controller → database | Dấu cộng, tham số trùng hoặc charset không thống nhất. | Parsed parameter, giá trị query và row được truy cập. |
| Upload → archive extractor → filesystem | Entry path chứa separator hoặc đoạn lùi nhiều lớp. | Path đã resolve, root containment và file thực tế được tạo. |
| User text → template → DOM | HTML entity bị encode/decode nhiều lần. | Response HTML, text node và cấu trúc DOM sau render. |
| Object → JSON → HTML hydration | JSON được serialize thành string rồi parse lặp. | Kiểu dữ liệu ở từng lớp và các trường thực sự được gửi. |

Kiểm thử tích hợp nên chạy qua đúng phiên bản proxy, framework, parser và hệ điều hành được dùng trong production. Mô phỏng một hàm decode riêng lẻ không đủ để chứng minh toàn bộ đường đi nhất quán.

## 14. Chẩn đoán và khắc phục khi test thất bại

Khi phát hiện mismatch, cần tìm thành phần đầu tiên làm thay đổi giá trị ngoài hợp đồng:

1. So sánh byte đầu vào với chuỗi sau decode đầu tiên.
2. Xác định parser hoặc middleware nào tự decode, normalize hoặc canonicalize.
3. Kiểm tra framework có tự encode URL, HTML hoặc JSON hay không.
4. Đối chiếu cấu hình gateway, reverse proxy và ứng dụng.
5. Xác minh validation và authorization có dùng cùng canonical value.
6. Kiểm tra sink cuối cùng để biết dữ liệu được parse hay hiển thị ra sao.
7. Sửa chủ sở hữu decode/encode hoặc parser contract, rồi thêm fixture hồi quy.

Không khắc phục bằng cách thêm một lần decode hoặc encode khác ở một vị trí tùy ý. Cách vá cục bộ có thể làm một đường đi hoạt động nhưng tạo mismatch ở consumer khác. Sửa hợp đồng ở đúng ranh giới, loại bỏ thao tác trùng lặp và dùng parser/serializer chuẩn.

## 15. Checklist review

- [ ] Mỗi lớp encoding có một thành phần chịu trách nhiệm rõ ràng.
- [ ] Không encode lại dữ liệu đã encode nếu hợp đồng không yêu cầu lớp bao ngoài.
- [ ] Không decode lặp theo phỏng đoán hoặc cho đến khi chuỗi hết escape.
- [ ] URL, HTML, JSON và multipart dùng parser đúng giao thức.
- [ ] Gateway, proxy và backend thống nhất canonicalization.
- [ ] Validation chạy trên canonical value sẽ được sử dụng.
- [ ] Authorization và thao tác cuối cùng dùng cùng resource identifier.
- [ ] Unicode normalization và charset có quy tắc rõ cho từng trường.
- [ ] Mật khẩu, token, chữ ký và dữ liệu opaque không bị normalize ngoài giao thức.
- [ ] Output encoding được thực hiện tại sink theo đúng ngữ cảnh.
- [ ] Có test raw, encoded once, encoded twice, malformed và parser differential.
- [ ] Test tích hợp bao phủ proxy, gateway, consumer và filesystem nếu có.
- [ ] Fuzzing có giới hạn tài nguyên và fixture tái hiện lỗi.
- [ ] Log test không chứa secret thật và ghi rõ trạng thái raw/parsed/canonical.

Kiểm thử double encoding và canonicalization mismatch phải theo dõi dữ liệu qua toàn bộ đường đi từ producer tới consumer và sink cuối cùng. Khi số lần decode, parser, dạng chuẩn, validation và thao tác sử dụng được thống nhất, ứng dụng giảm được nguy cơ một lớp kiểm tra một giá trị trong khi lớp khác lại xử lý một giá trị khác.
