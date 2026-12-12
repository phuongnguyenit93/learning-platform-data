# Test bypass bằng Unicode, case và normalization

Allowlist và blocklist chỉ có tác dụng khi mọi thành phần của ứng dụng hiểu đầu vào theo cùng một quy tắc. Kẻ tấn công có thể gửi một giá trị trông giống chuỗi được phép, nhưng được biểu diễn bằng code point Unicode khác, chữ hoa/thường khác, ký tự vô hình hoặc dạng mã hóa khác. Nếu lớp kiểm tra so sánh một biểu diễn trong khi lớp sử dụng lại chuẩn hóa hay diễn giải theo biểu diễn khác, đầu vào có thể vượt qua bộ lọc rồi kích hoạt hành vi ngoài dự kiến.

Bài học này trình bày cách kiểm thử bypass qua Unicode, case và normalization; cách thiết kế canonicalization nhất quán; và cách xây dựng allowlist phù hợp với từng loại dữ liệu. Trọng tâm là phát hiện khác biệt giữa dữ liệu nhận được, dữ liệu đã được chuẩn hóa và dữ liệu thực sự được dùng ở API, hệ thống tệp, cơ sở dữ liệu, shell hoặc giao diện.

## 1. Vì sao kiểm tra chuỗi có thể bị bypass?

Một chuỗi nhìn thấy trên màn hình không nhất thiết có một cách biểu diễn duy nhất. Unicode cho phép:

- Một ký tự được biểu diễn bằng một code point hoặc một chuỗi code point kết hợp.
- Các ký tự có hình dạng gần giống nhau nhưng thuộc những bảng chữ cái khác nhau.
- Các ký tự tương thích có thể được chuẩn hóa thành dạng khác.
- Các chuỗi có khác biệt chữ hoa/thường theo quy tắc ngôn ngữ.
- Các ký tự điều khiển, ký tự định hướng văn bản hoặc ký tự không chiếm chỗ hiển thị.

Ngoài Unicode, URL và giao thức còn có các lớp biểu diễn như percent-encoding, escape trong JSON, giải mã UTF-8 và quy tắc chuẩn hóa của hệ điều hành. Một giá trị có thể đi qua proxy, web server, framework, validator và thư viện nghiệp vụ; mỗi lớp có thể giải mã hoặc chuẩn hóa khác nhau.

Ví dụ, một bộ lọc chỉ tìm chuỗi ASCII ../ có thể bỏ qua dấu chấm toàn chiều rộng hoặc dấu phân cách toàn chiều rộng. Nếu lớp sau áp dụng compatibility normalization rồi biến chúng thành dấu chấm và dấu gạch chéo ASCII, chuỗi sau chuẩn hóa có thể mang ý nghĩa đường dẫn khác với chuỗi mà bộ lọc đã kiểm tra.

Các nguyên nhân bypass thường gặp:

1. Validator kiểm tra dữ liệu thô, còn lớp xử lý chuẩn hóa dữ liệu sau đó.
2. Validator và lớp sử dụng áp dụng các dạng normalization khác nhau.
3. Một lớp giải mã percent-encoding, lớp sau giải mã lần thứ hai.
4. Bộ lọc so sánh chữ thường bằng quy tắc ASCII, trong khi hệ thống đích áp dụng Unicode case folding.
5. Allowlist chỉ so sánh code point chính xác nhưng nghiệp vụ lại coi nhiều cách biểu diễn là cùng một định danh.
6. Blocklist chỉ cấm một vài chuỗi hoặc ký tự cụ thể, trong khi có nhiều cách biểu diễn tương đương hoặc ký tự nhìn giống nhau.

Vì vậy, kiểm thử cần theo dõi toàn bộ đường đi của dữ liệu, từ byte đầu vào đến giá trị cuối cùng được truy vấn, mở tệp, định tuyến, thực thi hoặc hiển thị.

## 2. Phân biệt code point, ký tự hiển thị và chuỗi byte

Unicode định danh ký tự bằng code point, thường được viết dưới dạng U+XXXX. Một ký tự mà người dùng cảm nhận là một đơn vị hiển thị có thể gồm nhiều code point. Ví dụ, chữ é có thể được biểu diễn bằng:

- U+00E9: LATIN SMALL LETTER E WITH ACUTE.
- U+0065 U+0301: chữ e theo sau bởi COMBINING ACUTE ACCENT.

Hai chuỗi trên có thể hiển thị giống nhau, nhưng chuỗi code point ban đầu khác nhau. Trong UTF-8, chúng cũng có chuỗi byte khác nhau.

Không nên dùng số byte, số code point, số đơn vị UTF-16 hoặc số ký tự hiển thị thay thế cho nhau:

- Giới hạn kích thước request và lưu trữ thường cần tính theo byte.
- Kiểm tra grammar thường làm việc trên chuỗi đã decode.
- Giới hạn số ký tự mà người dùng nhìn thấy có thể cần tính theo grapheme cluster.
- API hoặc ngôn ngữ lập trình có thể đo chiều dài chuỗi theo đơn vị UTF-16.

Ví dụ trong JavaScript, thuộc tính length đếm code unit UTF-16, không phải số ký tự hiển thị. Với giới hạn byte, có thể dùng UTF-8 encoder; với giới hạn code point có thể lặp qua code point; nếu yêu cầu giới hạn ký tự người dùng nhìn thấy, cần thư viện xử lý grapheme cluster.

~~~javascript
const byteLength = new TextEncoder().encode(value).length;
const codePointCount = Array.from(value).length;
~~~

Hai phép đo trên phục vụ hai mục đích khác nhau. Chúng không xác định số grapheme cluster. Hãy chọn phép đo theo hợp đồng trường dữ liệu và đặt giới hạn trước khi thực hiện các thao tác tốn tài nguyên.

## 3. Các dạng Unicode normalization

Normalization đưa các chuỗi tương đương theo một quy tắc Unicode về dạng biểu diễn chuẩn. Bốn dạng phổ biến là NFC, NFD, NFKC và NFKD.

| Dạng | Cách xử lý | Trường hợp thường cân nhắc |
|---|---|---|
| NFC | Phân rã canonical rồi kết hợp lại khi có thể | Định danh Unicode cần so sánh ổn định mà vẫn giữ khác biệt tương thích |
| NFD | Phân rã canonical thành các thành phần | Xử lý hoặc phân tích văn bản cần dạng phân rã |
| NFKC | Áp dụng compatibility decomposition rồi kết hợp | Trường định danh có chính sách rõ ràng cho việc gộp các dạng tương thích |
| NFKD | Phân rã cả canonical và compatibility | Xử lý văn bản chuyên biệt cần dạng phân rã tương thích |

NFC và NFD xử lý các chuỗi có quan hệ tương đương canonical. NFKC và NFKD còn gộp một số khác biệt tương thích. Ví dụ, ký tự Latin toàn chiều rộng, một số khoảng trắng tương thích và ligature có thể được chuyển về dạng thông dụng sau NFKC. Điều đó có thể hữu ích cho một số mã định danh, nhưng cũng có thể làm mất khác biệt mà một trường nghiệp vụ cần giữ.

Không có một dạng normalization phù hợp cho mọi trường:

- Username hoặc mã định danh Unicode có thể cần NFC hoặc một profile định danh được định nghĩa rõ.
- Mã sản phẩm, role, quyền, tên lệnh và khóa nội bộ thường nên dùng tập ASCII giới hạn nếu không cần Unicode.
- Nội dung tự do, tên hiển thị và văn bản pháp lý có thể cần bảo toàn cách viết gốc.
- Mật khẩu không nên bị tự ý trim, lowercase hoặc compatibility-normalize; phải tuân thủ chính xác giao thức xác thực và chính sách đã công bố.
- Đường dẫn tệp và URL phải theo quy tắc parser, filesystem và routing thực tế; không tự áp dụng NFKC lên toàn bộ URL rồi giả định mọi lớp khác sẽ làm giống vậy.

Normalization không loại bỏ mọi dạng giả mạo thị giác. Chẳng hạn chữ Latin a và chữ Cyrillic а là hai code point khác nhau. Chúng có thể trông gần như giống nhau nhưng không trở thành cùng ký tự chỉ nhờ NFC hoặc NFKC.

## 4. Bypass bằng chữ hoa/thường và case folding

Chuyển chuỗi sang chữ thường là một phép biến đổi, không phải quy tắc so sánh phổ quát. Cần xác định trường dữ liệu có phân biệt hoa/thường hay không và quy tắc nào được hệ thống đích sử dụng.

Một số ví dụ cho thấy phép lowercase đơn giản không đủ:

- Trong Unicode, chữ ß có dạng case folding đầy đủ tương ứng với ss.
- Chữ sigma Hy Lạp có dạng thường khác nhau tùy vị trí; Unicode case folding xử lý các dạng sigma theo quy tắc so sánh không phân biệt hoa/thường.
- Chữ I trong tiếng Thổ Nhĩ Kỳ có các dạng có và không có dấu chấm; phép chuyển chữ phụ thuộc locale có thể tạo kết quả khác nhau.
- Tên miền và scheme của URL không phân biệt hoa/thường theo quy tắc giao thức, trong khi path của một số web server hoặc filesystem có thể phân biệt.

Vì vậy, cần phân biệt:

- **ASCII lowercase/uppercase:** phù hợp với định danh được giới hạn rõ trong ASCII.
- **Unicode lowercase:** chuyển chữ thường theo quy tắc Unicode, có thể có biến thể theo locale.
- **Unicode case folding:** phục vụ so sánh không phân biệt hoa/thường theo Unicode; có thể thay đổi độ dài chuỗi và gộp một số dạng chữ.

Không dùng toLocaleLowerCase() với locale mặc định của máy chủ làm quy tắc chuẩn cho định danh. Hai máy chủ cấu hình locale khác nhau có thể cho kết quả khác nhau. Cũng không giả định toLowerCase() trong mọi ngôn ngữ lập trình tương đương với Unicode full case folding.

Với định danh ASCII như mã role hoặc tên hành động, cách đơn giản và dễ kiểm soát là từ chối ký tự ngoài ASCII rồi dùng phép chuyển case ASCII theo quy tắc cố định. Với định danh Unicode, dùng thư viện hỗ trợ Unicode case folding và phiên bản dữ liệu Unicode được quản lý rõ ràng. Phải dùng cùng một chính sách khi đăng ký, đăng nhập, tra cứu, kiểm tra allowlist và ghi nhận duy nhất.

## 5. Ký tự nhìn giống nhau, ký tự vô hình và điều khiển văn bản

### Homoglyph và mixed-script

Homoglyph là ký tự ở các bảng chữ cái khác nhau có hình dạng giống hoặc gần giống nhau. Ví dụ:

| Ký tự | Code point | Bảng chữ cái |
|---|---|---|
| a | U+0061 | Latin |
| а | U+0430 | Cyrillic |
| ο | U+03BF | Greek |
| o | U+006F | Latin |

Một tên tài khoản hoặc hostname có thể nhìn giống tên hợp lệ nhưng chứa ký tự từ bảng chữ cái khác. NFC/NFKC không nhất thiết gộp các ký tự này. Kiểm thử cần phát hiện mixed-script, ký tự confusable và các định danh dễ gây nhầm lẫn.

Đối với tài khoản, tên miền hoặc mã định danh nhạy cảm, cân nhắc:

- Giới hạn tập ký tự hoặc bảng chữ cái được phép.
- Có chính sách rõ ràng về mixed-script.
- Dùng cơ chế phát hiện confusable theo Unicode Technical Standard #39 khi phù hợp.
- Hiển thị dạng punycode hoặc thông tin bổ sung trong ngữ cảnh quản trị tên miền.
- Không tự động coi hai chuỗi confusable là cùng một danh tính nếu chưa có quy tắc nghiệp vụ an toàn.

Phát hiện confusable hỗ trợ cảnh báo và kiểm soát đăng ký; nó không thay thế xác thực hay authorization.

### Ký tự vô hình và ký tự điều khiển

Một số ký tự không hiển thị rõ trong giao diện nhưng vẫn tham gia vào phép so sánh chuỗi, xử lý văn bản hoặc hiển thị. Ví dụ:

- Zero-width space (U+200B).
- Zero-width joiner (U+200D) và zero-width non-joiner (U+200C).
- Byte order mark (U+FEFF) khi xuất hiện trong nội dung.
- Non-breaking space (U+00A0).
- Ký tự định hướng văn bản như RIGHT-TO-LEFT OVERRIDE (U+202E).
- Ký tự điều khiển C0/C1 và ký tự xuống dòng.

Không nên xóa toàn bộ ký tự vô hình một cách máy móc. Joiner có thể cần cho cách viết đúng của một số ngôn ngữ; ký tự định hướng có thể cần trong nội dung văn bản đa ngôn ngữ. Nhưng các trường như username, role, tên file, mã lệnh hoặc khóa cấu hình thường có thể cấm control character, bidi override và default-ignorable character theo profile đã xác định.

Hãy kiểm tra và hiển thị code point trong công cụ quản trị hoặc log bảo mật để người vận hành có thể nhận ra ký tự ẩn. Khi hiển thị dữ liệu không tin cậy, cần escape hoặc đánh dấu ký tự điều khiển và bidi để tránh giả mạo nội dung hiển thị.

## 6. Compatibility characters và đường dẫn nguy hiểm

Một số ký tự tương thích được NFKC chuyển về dạng ASCII. Điều này có thể làm một chuỗi vượt qua kiểm tra trước chuẩn hóa nhưng trở thành cú pháp đặc biệt sau chuẩn hóa.

Ví dụ minh họa:

| Đầu vào | Code point | Sau NFKC | Rủi ro cần kiểm tra |
|---|---|---|---|
| Fullwidth full stop | U+FF0E | . | Có thể trở thành dấu chấm trong đường dẫn |
| Fullwidth solidus | U+FF0F | / | Có thể trở thành dấu phân cách đường dẫn |
| Fullwidth reverse solidus | U+FF3C | \ | Có thể trở thành dấu phân cách trên nền tảng dùng backslash |
| Fullwidth Latin letters | Ví dụ U+FF21 | A | Có thể trở thành chữ ASCII trong mã định danh |
| No-break space | U+00A0 | Space | Có thể thay đổi cách tách token hoặc so sánh |

Ví dụ, nếu một ứng dụng kiểm tra chuỗi thô để tìm ../ rồi chuẩn hóa NFKC sau đó, các ký tự toàn chiều rộng có thể được chuyển thành dấu chấm và dấu phân cách ASCII. Đây là lý do validation phải áp dụng trên biểu diễn chuẩn mà lớp sử dụng sẽ thực sự tiêu thụ.

Tuy nhiên, không phải mọi ký tự nhìn giống dấu chấm hoặc dấu gạch chéo đều được NFKC chuyển thành ASCII. Các ký tự như division slash hoặc fraction slash có code point riêng và hành vi normalization khác nhau. Hãy kiểm tra bằng thư viện Unicode thực tế và test bằng code point, không dựa vào hình dáng ký tự.

Với đường dẫn tệp, an toàn hơn là nhận file ID do server cấp, tra cứu đường dẫn nội bộ và xác minh đường dẫn sau khi phân giải vẫn nằm trong thư mục gốc được phép. Không dựa riêng vào việc loại bỏ ../, ký tự chấm hoặc dấu gạch chéo trong chuỗi đầu vào.

## 7. Percent-encoding, UTF-8 và giải mã nhiều lần

URL có thể biểu diễn ký tự bằng percent-encoding. Nếu nhiều lớp cùng giải mã, dữ liệu được kiểm tra có thể khác với dữ liệu được dùng.

Ví dụ chuỗi %252e%252e sau một lần percent-decode trở thành %2e%2e; nếu một lớp khác giải mã tiếp, nó trở thành hai dấu chấm ASCII (..). Bộ lọc chỉ kiểm tra sau lần giải mã đầu có thể bỏ qua chuỗi mà lớp sau hiểu thành traversal.

Các nguyên tắc cần áp dụng:

1. Dùng parser URL và framework chuẩn để lấy path segment hoặc query value.
2. Quy định rõ lớp nào chịu trách nhiệm percent-decode từng thành phần.
3. Chỉ giải mã một lần theo hợp đồng giao thức; không giải mã lại một giá trị đã được framework giải mã.
4. Decode UTF-8 theo chế độ strict; từ chối chuỗi byte không hợp lệ thay vì âm thầm thay bằng ký tự thay thế.
5. Thống nhất cách xử lý dấu phân cách được mã hóa giữa reverse proxy, web server, router và ứng dụng.
6. Kiểm tra và sử dụng cùng một giá trị đã parse/canonicalize; không kiểm tra một biến rồi mở tệp hoặc gọi API bằng biến thô khác.

UTF-8 không hợp lệ, chuỗi byte overlong hoặc dạng mã hóa lỗi phải được parser chuẩn từ chối theo đặc tả. Không tự triển khai decoder bằng cách cắt byte hoặc chuyển từng byte thành ký tự. Với dữ liệu form, cần nhớ quy tắc giải mã có thể khác giữa query string, path segment và body; không áp dụng một hàm decode chung cho mọi vị trí.

## 8. Thiết kế canonicalization trước allowlist

Canonicalization là đưa dữ liệu về một biểu diễn chuẩn theo chính sách của trường. Để allowlist hoạt động ổn định, cần định nghĩa một pipeline rõ ràng:

1. Giới hạn kích thước đầu vào theo byte.
2. Parse giao thức và decode đúng một lần ở lớp được chỉ định.
3. Từ chối chuỗi encoding lỗi hoặc code point không hợp lệ.
4. Áp dụng normalization phù hợp với loại trường, chẳng hạn NFC hoặc một profile NFKC được cân nhắc.
5. Áp dụng case folding chỉ khi định danh có chính sách không phân biệt hoa/thường.
6. Kiểm tra ký tự, grammar, độ dài và miền giá trị trên dạng canonical.
7. Kiểm tra uniqueness, allowlist và authorization trên cùng định danh canonical.
8. Chuyển chính giá trị canonical đó xuống lớp sử dụng, không chuẩn hóa lại theo một quy tắc khác.

Thứ tự này là mô hình khái quát; parser giao thức có thể phải phân tách URL trước khi decode từng thành phần. Điểm cốt lõi là thứ tự phải được đặc tả, nhất quán và kiểm thử giữa các lớp. Không áp dụng NFKC hoặc case folding toàn cục lên dữ liệu mà ý nghĩa của nó phụ thuộc cách viết gốc.

Với một mã hành động ASCII, có thể dùng chính sách đơn giản: từ chối mọi ký tự ngoài tập ASCII đã định nghĩa, sau đó chuẩn hóa case ASCII theo một quy tắc cố định và kiểm tra allowlist.

~~~javascript
function canonicalAction(raw) {
  if (typeof raw !== "string") {
    throw new BadRequestError("Action must be a string");
  }

  // Mã hành động chỉ cho phép ASCII; không nhận homoglyph hoặc ký tự vô hình.
  if (!/^[A-Za-z][A-Za-z0-9_-]{0,31}$/.test(raw)) {
    throw new BadRequestError("Invalid action");
  }

  return raw.toUpperCase();
}

const action = canonicalAction(requestedAction);
const allowedActions = new Set(["READ", "UPDATE", "EXPORT"]);

if (!allowedActions.has(action)) {
  throw new ForbiddenError("Action is not allowed");
}

dispatch(action);
~~~

Với một trường định danh Unicode có chủ đích hỗ trợ compatibility forms, chính sách có thể khác:

~~~javascript
function canonicalUnicodeId(raw) {
  if (typeof raw !== "string") {
    throw new BadRequestError("Identifier must be a string");
  }

  // Đây là lựa chọn chính sách cho trường định danh này, không áp dụng chung.
  const normalized = raw.normalize("NFC");

  if (Array.from(normalized).length < 3 ||
      Array.from(normalized).length > 40) {
    throw new BadRequestError("Invalid identifier length");
  }

  if (containsDisallowedControlsOrBidi(normalized)) {
    throw new BadRequestError("Identifier contains disallowed characters");
  }

  return unicodeCaseFold(normalized).normalize("NFC");
}
~~~

Hàm unicodeCaseFold và containsDisallowedControlsOrBidi ở đây đại diện cho thư viện và profile Unicode được ứng dụng chọn. JavaScript không cung cấp trực tiếp một API built-in cho Unicode full case folding; không thay thế nó bằng lowercase theo locale mà không đánh giá tương đương. Nếu chính sách trường yêu cầu NFKC thay vì NFC, cần thay đổi có chủ đích và kiểm thử các compatibility characters trước khi triển khai.

Lưu ý: nếu muốn chấp nhận dạng đầu vào tương thích, hãy canonicalize rồi kiểm tra allowlist. Nếu chính sách yêu cầu chỉ chấp nhận dạng chuẩn đã được phát hành, hãy so sánh đầu vào với dạng canonical và từ chối dạng không canonical. Hai lựa chọn đều có thể hợp lệ; không được để validator và lớp sử dụng chọn hai lựa chọn khác nhau.

## 9. Allowlist, blocklist và chính sách theo loại trường

Allowlist xác định chính xác những giá trị hoặc ký tự được phép. Nó phù hợp với trường có miền dữ liệu hữu hạn hoặc grammar hẹp như role, action, mã trạng thái, mã sản phẩm, tên header nội bộ và loại tệp.

Blocklist từ chối một tập ký tự hoặc mẫu đã biết là nguy hiểm. Nó có thể hữu ích như lớp phát hiện bổ sung, nhưng thường yếu nếu dùng làm cơ chế chính vì kẻ tấn công có thể thay đổi case, dùng Unicode tương thích, mã hóa, ký tự phân cách hoặc cấu trúc tương đương.

| Loại dữ liệu | Chính sách khuyến nghị | Điều cần kiểm thử |
|---|---|---|
| Role, quyền, action | Allowlist enum cố định; thường chỉ ASCII | Case, fullwidth, homoglyph, ký tự thừa |
| Mã định danh nội bộ | ASCII grammar nếu có thể; nếu hỗ trợ Unicode thì profile rõ ràng | NFC/NFKC, case folding, uniqueness, ký tự vô hình |
| Username hiển thị | Chính sách Unicode có giới hạn, kiểm tra mixed-script/confusable | Canonical equivalence, case, bidi, zero-width |
| Hostname/domain | Dùng IDNA library thống nhất; so sánh dạng ASCII A-label theo chính sách | Punycode, Unicode label, case, dấu chấm cuối và phiên bản IDNA |
| Path/file name | Ưu tiên file ID; nếu nhận tên thì dùng API filesystem và containment | Unicode separators, compatibility forms, traversal, case sensitivity của filesystem |
| Password | Theo đúng giao thức; không tự trim/lowercase/normalize ngoài chính sách xác thực | Unicode encoding, round-trip, không cắt hoặc biến đổi âm thầm |
| Nội dung tự do | Giữ nội dung theo yêu cầu; giới hạn tài nguyên và encode khi xuất | Control/bidi khi hiển thị, XSS, log injection |
| MIME/extension | Allowlist loại được hỗ trợ và kiểm tra nội dung thực tế | Case extension, nhiều dấu chấm, Unicode extension, MIME giả mạo |

Đối với tên miền quốc tế hóa, dùng cùng một thư viện IDNA và cùng chế độ xử lý ở các lớp đăng ký, xác minh, lưu trữ và tra cứu. Không tự viết phép chuyển punycode. Đối với đường dẫn, chữ hoa/thường có thể được filesystem hoặc server xử lý khác nhau; không dùng chính sách case-insensitive của ứng dụng nếu lớp lưu trữ phân biệt case, hoặc ngược lại.

Một blocklist có thể phát hiện các ký tự điều khiển, bidi override hoặc dấu phân cách không được phép, nhưng phải xác định profile theo trường. Không xóa mọi ký tự bị nghi ngờ rồi tiếp tục dùng giá trị đã biến đổi. Từ chối rõ ràng thường an toàn và dễ kiểm toán hơn việc âm thầm sửa một định danh.

## 10. Phân biệt normalization với sanitization và output encoding

Normalization làm cho các biểu diễn tương đương theo một quy tắc trở nên nhất quán. Nó không chứng minh nội dung an toàn.

Sanitization loại bỏ hoặc biến đổi cấu trúc không được phép khi ứng dụng chủ đích chấp nhận nội dung có cấu trúc, chẳng hạn HTML rich text. Dùng parser và allowlist phần tử/thuộc tính; không dùng Unicode normalization hoặc regex thay cho HTML sanitizer.

Output encoding biểu diễn dữ liệu an toàn theo ngữ cảnh đích:

- HTML text/attribute: dùng auto-escaping của template engine.
- JavaScript: tránh ghép chuỗi dữ liệu vào mã; truyền dữ liệu qua cơ chế an toàn.
- URL: encode từng component và kiểm tra scheme/host của URL đích.
- JSON: serialize bằng thư viện chuẩn.
- SQL: prepared statement hoặc API có tham số.
- Shell: truyền executable và danh sách đối số riêng, tránh ghép chuỗi lệnh.
- Log: logger có cấu trúc, escape ký tự điều khiển và che dữ liệu nhạy cảm.

Một chuỗi đã qua allowlist vẫn có thể gây XSS nếu được đặt vào HTML không encode. Một tên file hợp lệ theo Unicode vẫn có thể trỏ ra ngoài thư mục cho phép nếu không kiểm tra đường dẫn sau khi resolve. Một action hợp lệ vẫn không chứng minh người gọi có quyền thực hiện action đó. Validation, authorization và bảo vệ tại sink là các lớp kiểm soát riêng.

## 11. Bộ kiểm thử bypass Unicode, case và normalization

Kiểm thử cần dùng dữ liệu có code point xác định, không chỉ sao chép ký tự nhìn thấy được. Với mỗi ca, ghi lại đầu vào thô, chuỗi sau decode, chuỗi sau normalization, kết quả case folding, quyết định allowlist và giá trị thực sự được chuyển tới lớp sử dụng.

| Nhóm | Ca kiểm thử | Điều cần xác minh |
|---|---|---|
| Canonical equivalence | U+00E9 so với U+0065 U+0301 | Hai dạng có được xử lý theo cùng chính sách NFC/NFD không |
| Compatibility | Chữ Latin toàn chiều rộng so với ASCII | NFKC có được áp dụng trước allowlist nếu trường cần gộp dạng tương thích không |
| Case folding | ß và ss trong trường không phân biệt case | Quy tắc Unicode case folding có được dùng nhất quán không |
| Locale | Các dạng chữ I có dấu chấm và không dấu chấm | Kết quả có thay đổi theo locale máy chủ không |
| Greek sigma | Sigma hoa và các dạng sigma thường | So sánh không phân biệt case có tuân theo cùng Unicode profile không |
| Homoglyph | Latin a và Cyrillic а | Hệ thống có phát hiện mixed-script/confusable ở trường nhạy cảm không |
| Whitespace | Space, no-break space và các khoảng trắng tương thích | Quy tắc trim/normalize có rõ ràng và không thay đổi ngoài ý muốn không |
| Invisible | Zero-width space/joiner, BOM | Trường định danh có từ chối hoặc xử lý theo profile đã định nghĩa không |
| Bidi | RIGHT-TO-LEFT OVERRIDE trong tên hiển thị | Giao diện quản trị và log có hiển thị an toàn không |
| Path separator | Fullwidth dot, solidus và reverse solidus | Kiểm tra đường dẫn có diễn ra trên dạng mà filesystem thực sự dùng không |
| Double decode | %252e%252e và dạng percent-encoded lồng nhau | Các lớp có giải mã đúng một lần và cùng cách hiểu không |
| Invalid UTF-8 | Byte sequence không hợp lệ | Parser có từ chối thay vì thay thế âm thầm không |
| Case-sensitive storage | Hai tên chỉ khác case | Ứng dụng và filesystem có cùng chính sách về uniqueness không |
| Unicode version | Cùng dữ liệu trên các phiên bản thư viện khác nhau | Kết quả normalization/case folding có được quản lý và tương thích không |

Ngoài các ca riêng lẻ, cần kiểm thử tổ hợp: fullwidth + case, combining mark + ký tự vô hình, percent-encoding + Unicode, mixed-script + normalization và dữ liệu có bidi trong log. Các ca tổ hợp thường phát hiện giả định sai giữa nhiều lớp.

### Kiểm thử property và differential

Có thể thêm các thuộc tính kiểm thử:

- **Idempotence:** chuẩn hóa hai lần cho cùng kết quả với một profile cố định: N(N(x)) = N(x).
- **Consistency:** cùng đầu vào phải cho cùng canonical form tại đăng ký, đăng nhập, tra cứu, validator và lớp lưu trữ.
- **Uniqueness:** hai giá trị được xem là cùng định danh theo chính sách không thể tạo hai bản ghi độc lập.
- **No post-validation mutation:** lớp sử dụng không được âm thầm decode hoặc normalize theo một quy tắc khác sau khi allowlist đã chấp nhận.
- **Strict decoding:** đầu vào UTF-8 không hợp lệ phải bị từ chối nhất quán.
- **Resource bounds:** chuỗi dài, nhiều combining mark hoặc cấu trúc phức tạp không làm parser tiêu thụ tài nguyên vượt giới hạn.

Differential test so sánh kết quả giữa reverse proxy, web server, framework, thư viện Unicode, filesystem và ứng dụng. Nếu một lớp coi hai giá trị là khác nhau nhưng lớp khác coi là giống nhau, cần sửa pipeline hoặc từ chối biểu diễn gây mơ hồ. Không chỉ kiểm thử unit của hàm validator; cần kiểm thử request end-to-end đến thao tác cuối cùng.

## 12. Quan sát, log và xử lý sự cố

Khi phát hiện đầu vào có dạng đáng ngờ, log nên giúp xác định cách biểu diễn mà không làm lộ dữ liệu nhạy cảm hoặc tạo log injection.

Nên ghi theo cấu trúc:

- Mã sự kiện và endpoint.
- Loại trường hoặc tên tham số đã được kiểm soát.
- Mã lý do từ chối, ví dụ DISALLOWED_CODE_POINT, NON_CANONICAL_INPUT, MIXED_SCRIPT hoặc INVALID_ENCODING.
- Phiên bản Unicode/library và profile normalization đang áp dụng nếu cần cho điều tra.
- Correlation ID và thông tin định danh đã được giảm thiểu.

Không ghi nguyên văn token, cookie, mật khẩu hoặc toàn bộ payload. Nếu cần lưu mẫu đầu vào phục vụ phân tích, phải giới hạn quyền truy cập, thời gian lưu, độ dài và che bí mật. Escape CR/LF, bidi và control character trong log hoặc giao diện quản trị để dữ liệu không thể giả mạo cấu trúc hay đánh lừa người xem.

Thông báo cho client nên ngắn gọn và ổn định, chẳng hạn “Giá trị không đúng định dạng được hỗ trợ”. Không trả code point nội bộ, stack trace hoặc chi tiết chính sách có thể giúp dò cấu hình nhạy cảm. Chi tiết kỹ thuật cần thiết thuộc log bảo mật có kiểm soát.

## 13. Quy trình triển khai và checklist

Một quy trình triển khai có thể áp dụng như sau:

1. Phân loại trường dữ liệu: ASCII identifier, Unicode identifier, hostname, path, password hay nội dung tự do.
2. Định nghĩa grammar, độ dài theo byte/code point/grapheme khi phù hợp, tập script, case policy và normalization profile.
3. Parse giao thức và decode đúng một lần bằng thư viện chuẩn; từ chối encoding không hợp lệ.
4. Canonicalize theo profile của trường trước khi so sánh allowlist hoặc uniqueness.
5. Từ chối ký tự điều khiển, bidi, invisible hoặc mixed-script theo chính sách của trường.
6. Kiểm tra allowlist trên canonical value; chỉ dùng blocklist như tín hiệu bổ sung.
7. Kiểm tra uniqueness, trạng thái và authorization trên cùng định danh canonical.
8. Chuyển cùng giá trị canonical tới lớp sử dụng; không decode hoặc normalize lại không có hợp đồng.
9. Encode output theo ngữ cảnh và ghi log an toàn.
10. Chạy unit, integration, differential và regression tests trên các phiên bản thư viện/hạ tầng được hỗ trợ.

Checklist:

- [ ] Mỗi loại trường có chính sách Unicode, case và normalization riêng.
- [ ] Mã định danh nhạy cảm dùng ASCII allowlist nếu nghiệp vụ không cần Unicode.
- [ ] Nếu hỗ trợ Unicode, dạng normalization và phiên bản thư viện được xác định rõ.
- [ ] Không nhầm lowercase với Unicode full case folding.
- [ ] Mixed-script, homoglyph, bidi và ký tự vô hình được kiểm soát theo profile.
- [ ] Percent-encoding và UTF-8 được decode strict, đúng một lần ở lớp đã chỉ định.
- [ ] Allowlist được kiểm tra trên dạng canonical mà lớp sử dụng sẽ nhận.
- [ ] Không dùng blocklist ký tự như cơ chế bảo vệ duy nhất.
- [ ] Đường dẫn tệp được resolve và kiểm tra containment bằng API filesystem.
- [ ] Hostname quốc tế hóa được xử lý bằng IDNA library nhất quán.
- [ ] Password không bị tự ý trim, lowercase hoặc normalization ngoài hợp đồng xác thực.
- [ ] Log escape control/bidi, giới hạn độ dài và không ghi bí mật.
- [ ] Kiểm thử có code point cụ thể, ca tổ hợp, differential test và regression test.

Test bypass bằng Unicode, case và normalization cần kiểm tra sự khác nhau giữa biểu diễn đầu vào và giá trị mà hệ thống thực sự sử dụng. Khi mỗi trường có profile rõ ràng, canonicalization được thực hiện nhất quán trước allowlist, và mọi lớp downstream dùng cùng giá trị đã kiểm tra, ứng dụng sẽ giảm được nguy cơ vượt bộ lọc, giả mạo định danh và diễn giải dữ liệu không đồng nhất.
