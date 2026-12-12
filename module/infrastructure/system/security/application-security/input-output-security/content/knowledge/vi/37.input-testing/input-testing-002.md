# Test Unicode, encoding và normalization

Kiểm thử dữ liệu đầu vào không thể chỉ dựa vào những chuỗi nhìn thấy được trong giao diện. Một giá trị văn bản có thể có nhiều biểu diễn byte hoặc nhiều chuỗi code point nhưng vẫn hiển thị giống nhau. Các lớp truyền tải và parser cũng có thể giải mã cùng một dữ liệu theo những cách khác nhau. Nếu gateway, framework, ứng dụng và kho dữ liệu không thống nhất cách diễn giải, kiểm tra bảo mật có thể chạy trên một giá trị trong khi thao tác cuối cùng sử dụng một giá trị khác.

Kiểm thử Unicode, encoding và normalization giúp phát hiện những sai lệch đó trước khi chúng dẫn đến bypass validation, lỗi phân quyền, injection, XSS, path traversal, trùng định danh hoặc rò rỉ dữ liệu. Trong module bảo mật đầu vào và đầu ra, mục tiêu là xác minh rằng dữ liệu được giải mã theo đúng giao thức, chuẩn hóa theo hợp đồng của trường dữ liệu, kiểm tra trên giá trị thực sự sẽ được sử dụng và encode đúng ngữ cảnh khi xuất.

## 1. Các lớp biểu diễn cần phân biệt

Một chuỗi có thể được nhìn nhận ở nhiều lớp khác nhau:

1. **Byte:** dữ liệu thực tế được truyền qua mạng, lưu trong file hoặc nhận từ thiết bị.
2. **Encoding:** quy tắc ánh xạ byte thành ký tự, ví dụ UTF-8.
3. **Code point:** giá trị Unicode của từng ký tự trong chuỗi.
4. **Grapheme cluster:** đơn vị mà người dùng thường cảm nhận là một ký tự hiển thị; có thể gồm nhiều code point.
5. **Biểu diễn theo giao thức:** percent-encoding trong URL, escape trong JSON, HTML character reference hoặc encoding của multipart.
6. **Dạng chuẩn của trường:** biểu diễn mà ứng dụng quy định để so sánh và xử lý một loại dữ liệu cụ thể.

Không nên đồng nhất các lớp này. Hai chuỗi có thể trông giống nhau nhưng có byte khác nhau; hai byte sequence khác nhau có thể decode thành chuỗi có ý nghĩa tương đương; và hai chuỗi tương đương về Unicode vẫn có thể khác nhau theo quy tắc nghiệp vụ của ứng dụng.

Ví dụ, ký tự é có thể được biểu diễn bằng một code point U+00E9 hoặc bằng hai code point U+0065 và U+0301. Hai dạng thường hiển thị giống nhau nhưng byte UTF-8 khác nhau. Nếu một dịch vụ so sánh dạng thứ nhất còn dịch vụ khác lưu dạng thứ hai, kiểm tra uniqueness, allowlist hoặc authorization có thể không nhất quán.

## 2. Unicode normalization và lựa chọn dạng chuẩn

Unicode cung cấp các dạng normalization để xử lý những chuỗi có biểu diễn tương đương theo quy tắc Unicode. Các dạng phổ biến:

| Dạng | Ý nghĩa khái quát | Trường hợp sử dụng và lưu ý |
|---|---|---|
| NFC | Phân rã chuẩn tắc rồi kết hợp theo dạng chuẩn. | Thường phù hợp cho mã định danh văn bản cần biểu diễn ổn định; phải áp dụng nhất quán khi tạo, lưu và tra cứu. |
| NFD | Phân rã chuẩn tắc thành dạng tách. | Hữu ích cho một số xử lý văn bản; không tự chọn làm dạng lưu trữ nếu hệ thống đang quy định dạng khác. |
| NFKC | Chuẩn hóa tương thích rồi kết hợp. | Có thể gộp nhiều ký tự tương thích về cùng dạng; chỉ dùng khi nghiệp vụ chủ động chấp nhận thay đổi ngữ nghĩa hoặc phân biệt ký tự. |
| NFKD | Phân rã tương thích. | Có thể hữu ích cho tìm kiếm hoặc so khớp phụ trợ; không nên mặc định dùng làm giá trị định danh gốc. |

NFC và NFD xử lý tương đương chuẩn tắc. NFKC và NFKD còn áp dụng tương đương tương thích, có thể làm mất những khác biệt có ý nghĩa trong một số hệ thống. Vì vậy, không nên áp dụng NFKC toàn cục cho mọi đầu vào. Ví dụ, ký hiệu trình bày, ký tự toàn chiều rộng hoặc một số ký tự đặc biệt có thể bị biến đổi thành dạng khác.

Quy tắc normalization phải được chọn theo ngữ nghĩa của trường:

- Với username hoặc mã định danh do người dùng chọn, có thể quy định NFC và áp dụng trước khi kiểm tra uniqueness, lưu và tra cứu.
- Với mã kỹ thuật, enum hoặc mã tham chiếu, ưu tiên tập ký tự hẹp và quy tắc so sánh được công bố.
- Với tên miền quốc tế, dùng thư viện IDNA phù hợp và thống nhất phiên bản, quy tắc xử lý giữa các dịch vụ.
- Với mật khẩu, token opaque, khóa mật mã, chữ ký hoặc dữ liệu nhị phân, không tự ý normalize, trim hay đổi chữ hoa/thường trừ khi giao thức quy định rõ.
- Với nội dung văn bản tự do, có thể giữ nguyên nội dung gốc và chỉ tạo dạng chuẩn phụ trợ cho tìm kiếm hoặc so sánh; không làm thay đổi dữ liệu gốc mà người dùng đã cung cấp.

Normalization không giải quyết mọi vấn đề Unicode. Nó không loại bỏ ký tự đồng hình (homoglyph), không tự xử lý mọi ký tự điều khiển và không chứng minh hai tên hiển thị giống nhau thuộc cùng một người. Cần chính sách riêng cho ký tự vô hình, dấu điều hướng hai chiều, ký tự zero-width và quy tắc hiển thị tên có nguy cơ gây nhầm lẫn.

## 3. Encoding và giải mã theo giao thức

Encoding là quy tắc chuyển đổi dữ liệu giữa các dạng biểu diễn. Mỗi giao thức có cú pháp và parser riêng; không nên áp dụng một chuỗi decode tổng quát cho mọi loại input.

| Nguồn dữ liệu | Parser hoặc bước xử lý phù hợp | Lỗi cần kiểm thử |
|---|---|---|
| HTTP body dạng JSON | Kiểm tra Content-Type/charset rồi dùng JSON parser. | JSON escape sai, byte UTF-8 lỗi, nesting quá sâu, khóa trùng. |
| URL path | Dùng router hoặc URL parser được quy định; xử lý percent-encoding theo thành phần path. | Encoding kép, dấu phân cách đã mã hóa, escape lỗi, khác biệt giữa proxy và ứng dụng. |
| Query string hoặc form-urlencoded | Dùng parser query/form tương ứng. | Dấu cộng, percent-encoding sai, tên tham số trùng, cách xử lý charset. |
| HTML | Để HTML parser xử lý character reference; encode dữ liệu tại điểm xuất. | Giải mã entity lặp, khác biệt parser, chèn dữ liệu vào sai ngữ cảnh. |
| Multipart upload | Dùng parser multipart và giới hạn kích thước. | Header hoặc boundary lỗi, tên tệp bất thường, charset không hợp lệ. |
| File văn bản | Chọn charset theo hợp đồng hoặc metadata tin cậy; decode nghiêm ngặt. | Byte sequence không hợp lệ, BOM không mong đợi, file khai charset giả. |
| Message queue | Dùng schema và encoding được công bố trong hợp đồng message. | Producer/consumer khác phiên bản, dữ liệu cũ, parser khác nhau. |

Các quy tắc quan trọng:

- Chỉ decode lớp encoding thuộc giao thức tại thành phần được chỉ định. Không decode một giá trị nhiều lần cho đến khi nó không còn chứa dấu escape.
- Không vừa decode thủ công vừa đưa dữ liệu vào parser đã tự giải mã cùng lớp.
- Từ chối byte sequence không hợp lệ nếu hợp đồng yêu cầu UTF-8 hợp lệ; không âm thầm thay byte lỗi bằng ký tự thay thế rồi tiếp tục kiểm tra bảo mật.
- Không đoán charset tùy tiện khi giao thức hoặc hợp đồng đã quy định charset.
- Phân biệt percent-encoding của URL với HTML entity và JSON escape. Mỗi dạng phải được xử lý bởi parser tương ứng.
- Giữ byte gốc khi cần xác minh chữ ký, MAC hoặc hash được định nghĩa trên byte truyền tải. Không normalize trước khi xác minh nếu giao thức ký trên byte gốc.

Một điểm dễ nhầm là dấu cộng. Trong dữ liệu form-urlencoded, dấu cộng thường biểu diễn khoảng trắng; trong URL path, dấu cộng thông thường là ký tự cộng. Dùng sai parser có thể làm thay đổi dữ liệu. Kiểm thử phải bao gồm cùng một ký tự trong path, query và form để bảo đảm ứng dụng áp dụng đúng quy tắc của từng thành phần.

## 4. Xác định hợp đồng cho từng trường dữ liệu

Trước khi viết test, cần ghi rõ cách ứng dụng xử lý từng trường. Một hợp đồng tối thiểu nên nêu:

1. Loại dữ liệu: văn bản tự do, mã định danh, tên tệp, URL, mật khẩu, token hay dữ liệu nhị phân.
2. Encoding đầu vào: ví dụ UTF-8 nghiêm ngặt, hoặc định dạng cụ thể của giao thức.
3. Normalization: NFC, không normalization, hoặc quy tắc khác có lý do nghiệp vụ.
4. Quy tắc so sánh: phân biệt hoa/thường hay không, có case folding hay không, có trim hay không.
5. Ký tự được phép: allowlist, giới hạn độ dài và quy tắc cho ký tự điều khiển.
6. Hành vi với dữ liệu lỗi: từ chối, báo lỗi có kiểm soát hay xử lý theo quy tắc thay thế được quy định.
7. Biểu diễn lưu trữ: giữ byte gốc, lưu chuỗi chuẩn, hay lưu cả giá trị gốc và dạng chuẩn phụ trợ.
8. Cách xuất: serializer hoặc output encoding cần dùng cho HTML, JavaScript, URL, JSON, SQL, shell hoặc log.

Không nên để mỗi service tự quyết định cách normalize hoặc decode. Nếu nhiều service cùng xử lý một định danh, tất cả phải dùng cùng quy tắc và phiên bản thư viện hoặc có kiểm thử hợp đồng chứng minh chúng tương thích.

## 5. Bộ test Unicode cần có

Không chỉ kiểm tra một vài ký tự tiếng Việt thông dụng. Bộ test nên có các nhóm sau:

| Nhóm | Ví dụ dữ liệu cần tạo | Điều cần xác minh |
|---|---|---|
| Ký tự dựng sẵn và ký tự kết hợp | U+00E9 so với U+0065 U+0301; chữ có dấu tiếng Việt ở dạng NFC/NFD. | Kết quả normalization, uniqueness và tra cứu nhất quán. |
| Ký tự ngoài BMP | Emoji hoặc ký tự có code point lớn hơn U+FFFF. | Không cắt đôi surrogate pair; độ dài và giới hạn được tính theo đơn vị đã quy định. |
| Combining marks | Một ký tự cơ sở kèm nhiều dấu kết hợp. | Giới hạn số code point, khả năng hiển thị và xử lý chuỗi dài bất thường. |
| Ký tự đồng hình | Các ký tự Latin, Cyrillic hoặc Greek có hình dạng gần giống. | Không coi normalization là giải pháp chống giả mạo; kiểm tra chính sách tên và cảnh báo. |
| Ký tự vô hình | Zero-width joiner/non-joiner, zero-width space và dấu điều khiển định hướng. | Chính sách cho phép/từ chối, hiển thị, so sánh và log. |
| Whitespace và newline | Space, tab, CR, LF, non-breaking space và các dạng space Unicode. | Trim, giới hạn, phân tích dòng và chống log injection theo hợp đồng. |
| Ký tự tương thích | Full-width forms, ligature hoặc ký tự có dạng tương thích. | NFKC chỉ được áp dụng khi trường có chính sách cho phép. |
| Null và control | NUL và các control character được giao thức cho phép hoặc cấm. | Từ chối hoặc xử lý đúng; không cắt chuỗi ngoài ý muốn ở thành phần downstream. |
| Bi-directional controls | Các ký tự điều khiển hướng văn bản. | Hiển thị an toàn, cảnh báo và không làm sai lệch review hoặc log. |
| Chuỗi rất dài | Chuỗi nhiều code point hoặc nhiều combining mark. | Giới hạn kích thước, thời gian xử lý và tránh tiêu thụ tài nguyên bất thường. |

Độ dài chuỗi cần được định nghĩa rõ. Một hệ thống có thể đếm byte UTF-8, code point, UTF-16 code unit hoặc grapheme cluster; các số này không giống nhau. Nếu giao diện giới hạn theo ký tự người dùng nhìn thấy nhưng backend giới hạn theo byte, test phải xác minh cả hai giới hạn và thông báo lỗi không gây nhầm lẫn.

## 6. Bộ test encoding và decode nhiều lớp

Với từng giao thức, xây dựng test cho dữ liệu hợp lệ, dữ liệu lỗi và biểu diễn có thể bị diễn giải khác nhau:

- UTF-8 hợp lệ ở biên độ dài và với ký tự nhiều byte.
- UTF-8 bị cắt cụt, continuation byte sai, overlong encoding, encoding surrogate hoặc code point vượt giới hạn Unicode.
- BOM có hoặc không có theo hợp đồng.
- Percent-encoding hợp lệ, escape thiếu chữ số, ký tự phân cách đã mã hóa và chuỗi encoding nhiều lớp.
- JSON escape hợp lệ, escape Unicode, cặp surrogate không hợp lệ và dữ liệu JSON bị cắt.
- HTML character reference dạng tên và dạng số, reference thiếu dấu kết thúc hoặc được encode nhiều lớp.
- Charset khai trong header không khớp byte thực tế.
- Dữ liệu multipart có tên tệp chứa ký tự Unicode, dấu phân cách hoặc byte không hợp lệ.

Ví dụ, một test URL có thể so sánh:

~~~text
Input path: /files/report%20final.txt
Expected decoded path: /files/report final.txt

Input path: /files/%2Fprivate
Expected: follow the documented path-decoding policy; reject if encoded separators are forbidden

Input path: /files/%252e%252e%252fsecret
Expected: do not decode repeatedly; reject ambiguous or forbidden encoded traversal forms
~~~

Kết quả mong đợi phải theo hợp đồng của router và ứng dụng. Không dùng một test case để áp đặt rằng mọi URL parser đều xử lý encoded slash giống nhau; thay vào đó, xác định parser được sử dụng, cấu hình proxy và hành vi cần được bảo đảm ở từng ranh giới.

Với UTF-8, cần phân biệt dữ liệu không hợp lệ với dữ liệu hợp lệ nhưng hiếm gặp. Hệ thống không nên từ chối ký tự Unicode hợp lệ chỉ vì test fixture chỉ có ASCII. Ngược lại, không nên âm thầm chấp nhận byte sequence sai rồi để thư viện khác diễn giải khác.

## 7. Kiểm thử normalization, validation và authorization theo cùng giá trị

Một lỗi thường gặp là chuẩn hóa ở một bước nhưng dùng giá trị ban đầu ở bước khác. Ví dụ, ứng dụng normalize username để kiểm tra allowlist, sau đó truy vấn database bằng chuỗi chưa normalize. Hoặc ứng dụng kiểm tra quyền trên một path nhưng thao tác filesystem dùng một path được decode hoặc normalize lần nữa.

Kiểm thử cần xác minh:

- Giá trị được normalize trước khi kiểm tra uniqueness hoặc allowlist theo đúng hợp đồng.
- Giá trị được dùng cho authorization là cùng giá trị chuẩn được sử dụng để truy cập tài nguyên.
- Không có parser downstream tự decode hoặc normalize thêm theo cách thay đổi ý nghĩa.
- Dữ liệu lưu và dữ liệu tra cứu có cùng quy tắc chuẩn hóa.
- Hai biểu diễn được quy định tương đương không thể tạo hai định danh riêng ngoài ý muốn.
- Hai giá trị được quy định khác nhau không bị gộp do dùng normalization quá rộng.
- Các giá trị bị cấm được từ chối nhất quán ở API, message consumer, file upload và tác vụ nền.

Với mật khẩu, token và chữ ký, test phải xác minh rằng ứng dụng giữ nguyên giá trị theo giao thức. Nếu hệ thống trim hoặc normalize một cách vô tình, hai secret khác nhau có thể trở thành cùng một giá trị hoặc chữ ký xác minh sai.

## 8. Kiểm thử parser differential giữa các thành phần

Parser differential xảy ra khi hai thành phần diễn giải cùng một dữ liệu theo cách khác nhau. Đây là rủi ro tại ranh giới giữa CDN, reverse proxy, WAF, API gateway, framework, ứng dụng, queue và database.

Ví dụ cần kiểm thử:

- Proxy giải mã URL một lần nhưng ứng dụng giải mã thêm lần nữa.
- Gateway và backend chọn giá trị khác nhau khi query có tham số trùng.
- Một JSON parser giữ khóa trùng đầu tiên, parser khác giữ khóa cuối cùng.
- Một thành phần thay byte UTF-8 lỗi bằng ký tự thay thế, thành phần khác từ chối.
- Một dịch vụ normalize Unicode NFC còn dịch vụ khác không normalize.
- Windows và Linux diễn giải dấu gạch chéo hoặc đường dẫn khác nhau.
- Một lớp xử lý dấu cộng như khoảng trắng trong khi lớp khác giữ dấu cộng.

Thiết lập test tích hợp để gửi cùng fixture qua toàn bộ chuỗi thành phần và ghi nhận giá trị sau mỗi ranh giới. So sánh kết quả parse, canonical value, quyết định validation và resource cuối cùng. Nếu các thành phần không thể thống nhất, chọn một parser làm nguồn quyết định và từ chối các biểu diễn mơ hồ trước khi chuyển tiếp.

~~~mermaid
flowchart LR
    A[Fixture bytes] --> B[Proxy / WAF]
    B --> C[Gateway]
    C --> D[Application parser]
    D --> E[Canonical value]
    E --> F[Validation and authorization]
    F --> G[Resource operation]
    B -. compare .-> H[Test recorder]
    C -. compare .-> H
    D -. compare .-> H
    E -. compare .-> H
    G -. compare .-> H
~~~

Test recorder chỉ nên thu thập dữ liệu giả lập hoặc đã được che; không ghi secret thật vào log kiểm thử.

## 9. Kiểm thử đầu ra sau khi chuẩn hóa

Normalization không phải output encoding. Một chuỗi sau khi normalize vẫn có thể chứa dấu nháy, dấu ngoặc, ký tự điều khiển hoặc nội dung do người dùng kiểm soát. Vì vậy, cần test chuỗi đã qua normalization khi được xuất ra từng sink:

| Sink | Test cần thực hiện |
|---|---|
| HTML text | Chuỗi chứa dấu ngoặc nhọn, ampersand, dấu nháy và ký tự Unicode phải được hiển thị như text. |
| HTML attribute | Giá trị Unicode và ký tự nháy không được thoát khỏi attribute hoặc thay đổi cấu trúc DOM. |
| JavaScript | Dữ liệu không được nối trực tiếp vào source code; kiểm tra serializer và cơ chế truyền dữ liệu. |
| URL | Encode theo từng thành phần; xác minh scheme, host và separator sau khi parse. |
| JSON | Serializer tạo JSON hợp lệ, round-trip theo schema và không làm lộ trường nhạy cảm. |
| SQL | Dùng parameter binding; Unicode không làm thay đổi cấu trúc truy vấn hoặc so sánh ngoài ý muốn. |
| Shell/process | Truyền argument riêng; Unicode và khoảng trắng không thể biến thành option hoặc lệnh khác. |
| Log | CR/LF, ký tự điều khiển và ký tự hướng văn bản không thể giả mạo log hoặc gây nhầm lẫn khi đọc. |

Không nên lưu một chuỗi đã HTML-escape rồi dùng lại trong JSON hoặc URL. Encode phải được thực hiện tại điểm xuất theo đúng ngữ cảnh. Test nên xác minh cả nội dung hiển thị lẫn cấu trúc thực tế được parser đích tạo ra.

## 10. Property-based testing và fuzzing

Các bộ test cố định hữu ích cho những trường hợp đã biết, nhưng Unicode có không gian biểu diễn rất lớn. Property-based testing và fuzzing giúp tạo thêm chuỗi ngẫu nhiên, kết hợp dấu, ký tự ngoài BMP, escape và byte lỗi.

Một số thuộc tính có thể kiểm tra:

1. **Normalization idempotence:** chuẩn hóa một giá trị đã chuẩn hóa lần nữa phải cho cùng kết quả theo thuật toán và phiên bản được chọn.
2. **Canonical equivalence:** các chuỗi được Unicode định nghĩa tương đương chuẩn tắc phải cho cùng dạng NFC nếu hợp đồng dùng NFC.
3. **Round-trip encoding:** với chuỗi Unicode hợp lệ, encode rồi decode theo cùng charset phải khôi phục đúng chuỗi theo hợp đồng.
4. **Strict invalid-input handling:** byte sequence không hợp lệ phải bị từ chối nhất quán, không được thay thế âm thầm ở một lớp rồi chấp nhận ở lớp khác.
5. **No double-decoding:** parser không được biến một lớp dữ liệu đã decode thành cú pháp mới do decode lặp ngoài hợp đồng.
6. **Stable authorization target:** resource identifier đã kiểm tra phải chính là identifier được dùng trong thao tác cuối cùng.
7. **Bounded resource use:** chuỗi dài hoặc nhiều combining mark không làm parser tiêu thụ tài nguyên vượt giới hạn.
8. **Context-safe output:** sau khi serialize hoặc encode, dữ liệu vẫn là dữ liệu trong ngữ cảnh đích, không tạo thêm node, attribute hoặc cú pháp thực thi.

Fuzz test nên chạy với giới hạn thời gian, bộ nhớ và kích thước đầu vào. Lưu seed và fixture tái hiện được cho mỗi lỗi tìm thấy. Không dùng dữ liệu production có secret hoặc thông tin cá nhân làm corpus nếu chưa được khử định danh và phê duyệt.

## 11. Bộ fixture và ví dụ test tự động

Một bộ fixture có thể tổ chức theo trường hợp và kết quả kỳ vọng:

~~~yaml
cases:
  - id: unicode-canonical-equivalence
    field: username
    input_forms:
      - codepoints: ["U+00E9"]
      - codepoints: ["U+0065", "U+0301"]
    normalization: NFC
    expected: same_canonical_value

  - id: password-preserved
    field: password
    input_forms:
      - value: "example with significant spaces"
    normalization: none
    expected: preserve_exact_value

  - id: malformed-utf8
    field: display_name
    input_bytes: "invalid-utf8-fixture"
    charset: UTF-8
    expected: reject

  - id: url-decode-once
    field: resource_path
    input: "/docs/%252e%252e%252fprivate"
    expected: reject_ambiguous_or_forbidden_form
~~~

Đây là cấu trúc minh họa; test runner cần tạo byte fixture thực tế thay vì dùng chuỗi mô tả thay cho byte không hợp lệ. Đặc biệt, không thể biểu diễn mọi byte sequence lỗi bằng một chuỗi Unicode hợp lệ rồi kỳ vọng decoder xử lý giống nhau.

Ví dụ pseudocode cho một test normalization:

~~~text
test "username canonical equivalence":
    composed = decodeUtf8(bytesForCodePoints(U+00E9))
    decomposed = decodeUtf8(bytesForCodePoints(U+0065, U+0301))

    canonicalA = normalizeNFC(composed)
    canonicalB = normalizeNFC(decomposed)

    assert canonicalA == canonicalB
    assert accountLookup(canonicalA) == accountLookup(canonicalB)
~~~

Test cho password phải thể hiện hợp đồng ngược lại:

~~~text
test "password is not silently normalized":
    supplied = exactInputBytes()
    storedVerifier = passwordVerifierFor(supplied)

    assert verifyPassword(supplied, storedVerifier)
    assert normalizationPolicyForPassword == "none"
~~~

Không ghi password thật vào fixture hoặc log. Dùng dữ liệu giả lập và kiểm tra qua API xác minh được thiết kế cho test.

## 12. Kiểm soát môi trường test và tiêu chí hoàn tất

Kiểm thử encoding và normalization có thể cho kết quả khác nhau nếu môi trường dùng phiên bản Unicode, thư viện IDNA, parser hoặc hệ điều hành khác nhau. Để kết quả có thể lặp lại:

- Ghi nhận phiên bản runtime, thư viện Unicode, parser URL/JSON và thư viện IDNA.
- Khóa phiên bản phụ thuộc quan trọng hoặc có kiểm thử tương thích khi nâng cấp.
- Chạy test trên các hệ điều hành được hỗ trợ, nhất là khi xử lý tên tệp và đường dẫn.
- Dùng fixture có cả dạng code point, byte đầu vào, charset và kết quả kỳ vọng.
- Tách test đơn vị cho normalization khỏi test tích hợp qua proxy, gateway và backend.
- Lưu seed fuzz test và kết quả lỗi để tái hiện sau khi sửa.
- Kiểm tra cả trường hợp hợp lệ để tránh việc tăng cường kiểm soát làm hỏng dữ liệu Unicode bình thường.

Một bộ test được xem là đủ cơ sở khi có thể chứng minh:

- Quy tắc charset và decode được áp dụng đúng một lần tại ranh giới được chỉ định.
- Unicode normalization được chọn theo từng trường, không áp dụng mù quáng.
- Validation và authorization dùng cùng giá trị chuẩn với thao tác cuối cùng.
- Parser giữa các thành phần không tạo ra cách hiểu mâu thuẫn hoặc các trường hợp mơ hồ bị từ chối.
- Dữ liệu hợp lệ được giữ nguyên theo hợp đồng; dữ liệu lỗi bị từ chối nhất quán.
- Output encoding vẫn được áp dụng theo từng sink sau mọi bước chuẩn hóa.
- Bộ test có thể chạy lặp lại và không chứa secret hoặc dữ liệu cá nhân thật.

## 13. Checklist review

- [ ] Đã phân biệt byte, charset, code point, grapheme cluster và dạng chuẩn.
- [ ] Mỗi trường dữ liệu có chính sách normalization rõ ràng.
- [ ] Không áp dụng NFKC hoặc case folding toàn cục khi chưa có lý do nghiệp vụ.
- [ ] Mật khẩu, token, chữ ký và dữ liệu opaque được giữ nguyên theo giao thức.
- [ ] UTF-8 lỗi, BOM và charset không khớp có test rõ ràng.
- [ ] URL, JSON, HTML và multipart dùng parser đúng giao thức; không decode lặp.
- [ ] Có test NFC/NFD, ký tự ngoài BMP, combining mark, homoglyph và ký tự vô hình.
- [ ] Độ dài được kiểm tra theo đơn vị đã quy định.
- [ ] Proxy, gateway và backend có test parser differential.
- [ ] Authorization và thao tác cuối cùng dùng cùng resource identifier đã chuẩn hóa.
- [ ] Output encoding được kiểm tra riêng cho HTML, JavaScript, URL, JSON, SQL, shell và log.
- [ ] Có property-based test hoặc fuzzing với giới hạn tài nguyên và fixture tái hiện.
- [ ] Phiên bản thư viện Unicode/parser được ghi nhận và có kiểm thử khi nâng cấp.

Kiểm thử Unicode, encoding và normalization cần xác minh toàn bộ đường đi từ byte đầu vào đến giá trị được sử dụng và dữ liệu được xuất ra. Khi hợp đồng biểu diễn rõ ràng, parser nhất quán và test bao phủ các trường hợp tương đương, lỗi encoding và sai lệch giữa các thành phần, ứng dụng giảm được nguy cơ bypass validation, injection, XSS và xử lý sai tài nguyên.
