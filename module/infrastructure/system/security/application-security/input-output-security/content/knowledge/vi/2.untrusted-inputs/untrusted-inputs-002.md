# Request body, form field và multipart upload

Request body, các trường form và từng phần của multipart upload đều là dữ liệu không tin cậy. Người gửi có thể sửa request bằng công cụ tùy ý, bỏ qua giao diện, gửi kiểu dữ liệu khác dự kiến, lặp lại field, thay header hoặc gửi nội dung lớn được tạo có chủ đích để làm parser hay bộ xử lý gặp lỗi. Điều này vẫn đúng khi request đi qua HTTPS, đến từ cùng website hoặc được gửi bởi người dùng đã đăng nhập.

Bài học này đặt các kênh dữ liệu đó vào ranh giới tin cậy của ứng dụng. Mục tiêu là đọc dữ liệu có giới hạn, phân tích cú pháp nhất quán, kiểm tra theo hợp đồng, xử lý tệp an toàn và chỉ đưa dữ liệu tới nơi sử dụng bằng cơ chế phù hợp với ngữ cảnh.

## Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt JSON body, form URL-encoded và multipart/form-data; nhận diện những giả định không an toàn về header, kiểu dữ liệu và field lặp.
- Thiết kế luồng nhận dữ liệu có giới hạn kích thước, độ sâu, số lượng phần tử và thời gian xử lý.
- Phân biệt input validation, canonicalization, sanitization và output encoding.
- Kiểm soát việc đưa dữ liệu vào truy vấn cơ sở dữ liệu, HTML, JavaScript, URL, JSON, shell và log.
- Xây dựng quy trình nhận, lưu, kiểm tra và phân phối tệp tải lên mà không tin tên tệp hay MIME type do client gửi.

## 1. Xác định ranh giới tin cậy

Dữ liệu trong request là đầu vào do bên ngoài kiểm soát. Không thể kết luận dữ liệu an toàn chỉ vì nó đã được trình duyệt kiểm tra, đã có kiểu trong TypeScript, nằm trong DTO phía client hoặc được gửi bởi tài khoản hợp lệ. Kiểm tra phía client hữu ích cho trải nghiệm người dùng; server vẫn phải kiểm tra độc lập trước khi dùng dữ liệu.

Các dạng body thường gặp:

| Content-Type | Cách dữ liệu được biểu diễn | Điểm cần kiểm soát |
|---|---|---|
| application/json | Object, array, string, number, boolean và null | Kiểu dữ liệu, cấu trúc lồng nhau, độ sâu, số phần tử, key trùng và kích thước body |
| application/x-www-form-urlencoded | Các cặp key/value đã mã hóa theo quy tắc form | Field lặp, giải mã phần trăm, dấu cộng, charset và giới hạn độ dài |
| multipart/form-data | Nhiều part gồm field văn bản và có thể có file | Boundary, số part, kích thước từng part, header của part, field lặp và luồng file |
| Các loại khác | Text, XML hoặc định dạng riêng | Chỉ chấp nhận khi ứng dụng có nhu cầu rõ ràng và parser được cấu hình an toàn |

Content-Type do client gửi chỉ là một khai báo. Server phải đối chiếu nó với endpoint đang xử lý và từ chối loại nội dung không được hỗ trợ. Không nên tự động thử nhiều parser cho đến khi một parser nào đó chấp nhận body. Việc này dễ tạo khác biệt trong cách proxy, middleware và ứng dụng diễn giải cùng một request.

Content-Length cũng không phải giới hạn bảo mật đáng tin cậy. Request có thể được truyền theo dạng chunked, header có thể thiếu hoặc không khớp với số byte thực tế. Hãy giới hạn số byte thực sự đọc, đồng thời cấu hình giới hạn ở reverse proxy, web server và ứng dụng. Giới hạn ở nhiều lớp giúp giảm tải trước khi request đi sâu vào hệ thống.

### Những tình huống dễ bị bỏ sót

- **Field lặp:** role=user&role=admin có thể được parser này hiểu là giá trị đầu, parser khác hiểu là giá trị cuối hoặc một mảng. Hợp đồng API phải quy định rõ field nào được lặp; từ chối trường hợp mơ hồ nếu endpoint chỉ nhận một giá trị.
- **Key JSON trùng:** Một số parser giữ giá trị đầu, một số giữ giá trị cuối. Hãy dùng parser có thể phát hiện và từ chối key trùng để các lớp của hệ thống không diễn giải request khác nhau.
- **Kiểu dữ liệu sai:** Chuỗi "10" không nhất thiết tương đương số 10; boolean false không tương đương chuỗi "false"; null, field bị thiếu và chuỗi rỗng cũng là ba trạng thái khác nhau.
- **Field ngoài hợp đồng:** Một object có thể chứa thêm isAdmin, ownerId hoặc price. Không ánh xạ toàn bộ body trực tiếp vào model lưu trữ.
- **Cấu trúc quá sâu hoặc quá lớn:** JSON lồng nhau, mảng rất dài, nhiều part hoặc chuỗi cực lớn có thể tiêu tốn CPU, bộ nhớ và thời gian dù tổng kích thước request không quá lớn.
- **Giá trị mã hóa nhiều lần:** Một chuỗi có thể mang dạng mã hóa phần trăm hoặc Unicode khác nhau. Nếu mỗi tầng giải mã thêm một lần, kiểm tra ở tầng trước có thể bị vô hiệu hóa.

## 2. Thiết kế pipeline nhận dữ liệu

Một pipeline có thể áp dụng cho nhiều framework:

1. **Giới hạn tài nguyên trước khi parse.** Đặt giới hạn byte của toàn request, thời gian đọc, tốc độ tối thiểu nếu phù hợp, số field, số part, độ dài field và độ sâu cấu trúc. Trả lỗi sớm khi vượt giới hạn.
2. **Kiểm tra loại nội dung và charset.** Endpoint chỉ nhận những media type đã công bố. Chuẩn hóa cách xử lý charset, thường ưu tiên UTF-8; không đoán encoding từ nội dung.
3. **Parse bằng thư viện phù hợp.** Dùng parser chuẩn, được cập nhật và cấu hình giới hạn. Không tự viết parser JSON, multipart hoặc URL-encoded. Tắt các tính năng parser không cần thiết.
4. **Giải mã lớp truyền tải đúng một lần.** Để parser xử lý percent-encoding, boundary và escape theo đúng định dạng. Không gọi thêm hàm decode tùy tiện ở các tầng sau.
5. **Canonicalize có chủ đích.** Chỉ chuẩn hóa những trường có quy tắc biểu diễn rõ ràng, trước khi so sánh hoặc kiểm tra theo quy tắc đó.
6. **Validate theo schema và nghiệp vụ.** Kiểm tra kiểu, trường bắt buộc, miền giá trị, độ dài, định dạng, enum và quan hệ giữa các trường. Không chỉ kiểm tra bằng regex.
7. **Ánh xạ sang đối tượng nội bộ có quyền hạn rõ ràng.** Chỉ gán những thuộc tính endpoint cho phép thay đổi. Xác thực danh tính và kiểm tra quyền truy cập đối với tài nguyên đích.
8. **Xử lý tại sink bằng cơ chế tương ứng.** Dùng parameterized query, API thao tác file an toàn, serializer và output encoding theo ngữ cảnh. Việc validation thành công không làm dữ liệu trở thành an toàn cho mọi nơi sử dụng.

### Giới hạn phải có ở nhiều cấp

Giới hạn body tổng thể không thay thế giới hạn từng field. Một request nhỏ vẫn có thể chứa cấu trúc lồng nhau gây tốn CPU; một multipart request có thể chứa hàng nghìn part nhỏ; một ảnh có kích thước file nhỏ nhưng khi giải nén lại chiếm bộ nhớ rất lớn.

Hãy xác định giới hạn theo khả năng thực tế của endpoint:

- Số byte tối đa của toàn request và của từng part.
- Số field, số file, độ dài tên field và kích thước header multipart.
- Độ sâu object JSON, số phần tử mảng và số key trong object.
- Thời gian đọc, parse, giải nén, quét virus và xử lý ảnh.
- Số request theo người dùng, IP hoặc tài nguyên; hạn mức lưu trữ và số upload đồng thời.

Các giá trị giới hạn cần được ghi thành cấu hình có thể kiểm tra và điều chỉnh. Tránh đặt một con số tùy ý giống nhau cho mọi endpoint: form cập nhật hồ sơ và endpoint tải video có nhu cầu tài nguyên rất khác nhau.

## 3. Phân biệt bốn biện pháp bảo vệ

Bốn khái niệm này giải quyết những vấn đề khác nhau. Dùng sai khái niệm dễ tạo cảm giác an toàn giả.

| Biện pháp | Câu hỏi cần trả lời | Cách áp dụng |
|---|---|---|
| Input validation | Giá trị có đúng hợp đồng và quy tắc nghiệp vụ không? | Kiểm tra kiểu, định dạng, độ dài, miền giá trị, enum, trường bắt buộc và quan hệ dữ liệu; từ chối dữ liệu sai |
| Canonicalization | Có nhiều cách biểu diễn cùng một giá trị không? | Chuyển về biểu diễn chuẩn được quy định trước khi so sánh hoặc kiểm tra; tránh giải mã lặp |
| Sanitization | Có cần giữ một phần nội dung do người dùng cung cấp nhưng loại bỏ cấu trúc nguy hiểm không? | Dùng bộ lọc allowlist chuyên dụng cho đúng định dạng, chẳng hạn HTML giàu định dạng |
| Output encoding | Khi đưa giá trị vào một ngữ cảnh cụ thể, làm sao để nó được hiểu là dữ liệu thay vì cú pháp? | Encode tại điểm xuất theo ngữ cảnh HTML text, HTML attribute, JavaScript, URL hoặc serialize JSON |

### Input validation

Validation quyết định giá trị có được phép đi tiếp theo hợp đồng của ứng dụng hay không. Ví dụ, trường quantity phải là số nguyên trong khoảng cho phép; status chỉ nhận một trong các enum đã công bố; displayName có giới hạn độ dài; returnUrl phải tuân theo chính sách điều hướng.

Validation nên có cả hai lớp:

- **Cấu trúc:** kiểu dữ liệu, trường bắt buộc, trường tùy chọn, số lượng phần tử, độ dài và định dạng.
- **Nghiệp vụ:** số lượng phải dương, ngày kết thúc không trước ngày bắt đầu, trạng thái được phép chuyển theo vòng đời và người dùng có quyền sửa đối tượng.

Không dùng một danh sách ký tự bị cấm làm chiến lược validation tổng quát. Danh sách đó thường bỏ sót cách biểu diễn khác và có thể loại nhầm dữ liệu hợp lệ. Ưu tiên allowlist về kiểu, miền giá trị và cấu trúc. Với dữ liệu văn bản tự do, kiểm tra giới hạn và quy tắc nghiệp vụ phù hợp thay vì giả định có thể liệt kê mọi chuỗi nguy hiểm.

### Canonicalization

Canonicalization đưa những biểu diễn tương đương về một dạng chuẩn để các bước so sánh, phân quyền và validation nhất quán. Ví dụ, parser form giải mã percent-encoding theo định dạng một lần; ứng dụng có thể chuẩn hóa Unicode về NFC nếu quy tắc định danh yêu cầu coi các dạng Unicode tương đương là cùng một giá trị.

Không áp dụng chuẩn hóa một cách máy móc:

- Chỉ chuẩn hóa những trường có chính sách rõ ràng. Không tự ý đổi chữ hoa/thường cho dữ liệu mà hệ thống xem là phân biệt hoa thường.
- Unicode NFC và NFKC có tác động khác nhau. NFKC có thể gộp các ký tự tương thích và làm thay đổi ý nghĩa hiển thị; chỉ dùng khi chính sách sản phẩm cho phép.
- Với đường dẫn, phải thống nhất cách giải mã, xử lý dấu phân cách, dấu chấm và liên kết tượng trưng trước khi kiểm tra vị trí thực tế. Tốt hơn là không dùng đường dẫn do client cung cấp làm đường dẫn lưu file.
- Không giải mã percent-encoding nhiều lần. Ví dụ %252e%252e%252f sau một lần giải mã trở thành %2e%2e%2f; nếu một tầng khác giải mã lần nữa, kết quả mới thành ../. Các tầng phải thống nhất ai chịu trách nhiệm giải mã.
- Thực hiện so sánh và kiểm tra quyền trên giá trị đã được chuẩn hóa theo cùng một quy tắc với thao tác sử dụng giá trị đó.

Canonicalization không phải là cách làm sạch mọi chuỗi. Với dữ liệu mờ hoặc dữ liệu cần giữ nguyên byte, hãy giữ nguyên giá trị và xử lý theo định dạng của nó.

### Sanitization

Sanitization biến đổi nội dung để giữ lại phần được phép và loại bỏ cấu trúc không được phép. Nó phù hợp khi sản phẩm thực sự cần nhận nội dung có cấu trúc do người dùng tạo, chẳng hạn trình soạn thảo mô tả cho phép một tập con HTML.

Nếu chấp nhận HTML, hãy dùng thư viện sanitizer được duy trì, cấu hình allowlist tag, attribute và giao thức URL. Chỉ cho phép những phần tử cần thiết; loại bỏ script, event handler, thuộc tính nguy hiểm và URL như javascript:. Kiểm tra lại cấu hình khi nâng cấp thư viện hoặc thay đổi tập tag được hỗ trợ.

Không có một hàm sanitize() chung có thể làm mọi chuỗi an toàn cho SQL, shell, HTML, JavaScript và URL. Không sanitize dữ liệu văn bản thông thường bằng cách xóa ký tự đặc biệt. Không lưu sẵn một phiên bản đã HTML-escape rồi dùng phiên bản đó ở mọi nơi; cách này vừa làm hỏng dữ liệu vừa không bảo vệ được các ngữ cảnh khác.

### Output encoding

Output encoding được thực hiện khi dữ liệu đi tới một điểm xuất cụ thể. Cùng một chuỗi có thể an toàn trong text node nhưng không an toàn khi đặt vào JavaScript hoặc URL. Vì vậy, encoding phải phù hợp với đúng ngữ cảnh cú pháp.

| Ngữ cảnh | Cách xử lý ưu tiên | Lỗi thường gặp |
|---|---|---|
| HTML text | Dùng template có auto-escape hoặc API đặt text như textContent | Nối chuỗi vào innerHTML |
| HTML attribute | Dùng template tự encode attribute; chỉ đặt vào attribute phù hợp | Chỉ encode HTML text rồi ghép vào thuộc tính sự kiện |
| JavaScript | Tránh nhúng dữ liệu không tin cậy vào mã; truyền dữ liệu qua JSON/API và dùng API DOM | Nối chuỗi vào script, dùng eval hoặc tạo mã từ input |
| URL | Parse URL, kiểm tra scheme/host/path theo allowlist, sau đó để framework encode khi đặt vào HTML attribute | Chỉ percent-encode nhưng không kiểm tra javascript: hoặc open redirect |
| JSON | Dùng serializer JSON chuẩn và đặt đúng Content-Type | Tự nối chuỗi để tạo JSON |
| SQL | Dùng parameterized query hoặc prepared statement | Ghép input vào câu SQL |
| Shell | Tránh gọi shell; truyền đối số theo mảng với shell=false và allowlist lệnh/đối số | Ghép input vào command string |
| Log | Ghi log có cấu trúc, loại bỏ hoặc biểu diễn an toàn ký tự điều khiển và che dữ liệu nhạy cảm | Ghi nguyên request hoặc chuỗi có CR/LF vào log văn bản |

Với SQL và shell, parameterized query và truyền argument riêng là cơ chế tách dữ liệu khỏi cú pháp; chúng không phải output encoding. Bảng đặt chung các điểm sử dụng để nhấn mạnh rằng mỗi sink cần cơ chế bảo vệ riêng.

JSON serialization không tự làm chuỗi an toàn khi nhúng vào HTML hoặc thẻ script. Tương tự, HTML encoding không bảo vệ một chuỗi khi dùng làm URL, SQL hay tham số shell. Mỗi điểm xuất phải dùng đúng API của nó.

## 4. Kiểm soát theo loại dữ liệu và nơi sử dụng

### Field văn bản và dữ liệu nghiệp vụ

Với mỗi endpoint, định nghĩa schema rõ ràng. Ví dụ endpoint cập nhật hồ sơ có thể nhận displayName và locale; endpoint không nên nhận role, isAdmin, ownerId hay các thuộc tính nội bộ khác nếu chúng không thuộc hợp đồng.

Sau khi parse và validate, ánh xạ từng field được phép sang lệnh nghiệp vụ. Tránh kiểu cập nhật toàn bộ object từ body vào ORM/model. Đây là cách giảm lỗi mass assignment và ngăn client ghi đè thuộc tính chỉ server mới được quyết định.

ID trong request cũng không chứng minh quyền truy cập. Người dùng có thể thay accountId hoặc documentId bằng ID của người khác. Sau khi xác thực, server phải kiểm tra người dùng có quyền thực hiện hành động trên đúng tài nguyên đó. Không dựa vào việc ID khó đoán để thay thế authorization.

### SQL và truy vấn dữ liệu

Validation giúp dữ liệu đúng miền nghiệp vụ; parameterized query giúp dữ liệu được xử lý như giá trị thay vì cú pháp SQL. Hãy dùng cả hai:

~~~text
db.execute(
    "SELECT * FROM orders WHERE order_id = ? AND owner_id = ?",
    [validatedOrderId, authenticatedUserId]
)
~~~

Tên bảng, tên cột hoặc chiều sắp xếp thường không thể truyền như một value parameter. Nếu ứng dụng cần chọn chúng theo request, hãy ánh xạ lựa chọn sang một danh sách định danh cố định do server định nghĩa. Không ghép trực tiếp chuỗi client gửi vào câu truy vấn.

### HTML và JavaScript

Khi hiển thị tên, mô tả hoặc nội dung form, ưu tiên template có auto-escaping. Ở client, đặt văn bản bằng API coi giá trị là text:

~~~javascript
nameElement.textContent = profile.displayName;
~~~

Không dùng innerHTML cho dữ liệu không tin cậy. Nếu sản phẩm cần hiển thị HTML do người dùng tạo, sanitizer allowlist phải chạy trước, và cấu hình phải phù hợp với các tag/attribute mà giao diện thực sự hỗ trợ.

Không tạo mã JavaScript bằng cách nối chuỗi chứa input. Tránh eval, new Function, inline event handler và các API nhận chuỗi rồi diễn giải thành mã. Cách đơn giản hơn là trả dữ liệu bằng JSON, đọc dữ liệu trong ứng dụng và cập nhật DOM qua API an toàn.

### URL và chuyển hướng

Nếu field được dùng làm URL, hãy parse bằng thư viện URL của nền tảng rồi kiểm tra chính sách. Ví dụ, một endpoint chỉ cho phép chuyển hướng tới các host HTTPS đã đăng ký:

~~~javascript
const target = new URL(input.returnUrl);
if (
  target.protocol !== "https:" ||
  !allowedHosts.has(target.hostname) ||
  target.username !== "" ||
  target.password !== ""
) {
  throw new Error("Invalid redirect target");
}
~~~

Ví dụ trên minh họa chính sách allowlist host; ứng dụng có thể cần cho phép URL tương đối hoặc giới hạn port/path theo thiết kế. Hãy định nghĩa chính sách rõ ràng cho từng endpoint. Khi đưa URL hợp lệ vào href, vẫn để template/framework encode attribute HTML đúng ngữ cảnh. URL encoding không thay thế kiểm tra scheme và host.

### JSON API và phản hồi lỗi

Tạo response object theo schema được phép công khai rồi serialize bằng thư viện JSON. Đặt Content-Type: application/json; charset=utf-8 phù hợp với response. Không tự ghép chuỗi JSON vì dấu nháy, dấu gạch chéo, ký tự điều khiển và Unicode cần được serializer xử lý chính xác.

API nên dùng response DTO hoặc allowlist field để tránh vô tình trả password hash, token, internal flag, thông tin cá nhân hoặc thuộc tính nội bộ của model. Lỗi trả về client nên có mã lỗi và thông điệp có thể hành động; không trả stack trace, câu SQL, đường dẫn nội bộ, biến môi trường hoặc chi tiết parser.

### Shell và tiến trình bên ngoài

Không ghép dữ liệu request vào một command string. Nếu thật sự cần chạy chương trình bên ngoài, dùng API truyền executable và từng argument riêng, tắt shell, giới hạn chương trình và đối số bằng allowlist, đồng thời kiểm tra quyền và giới hạn tài nguyên của tiến trình.

Ví dụ dạng giả mã:

~~~text
run_process(
    executable = FIXED_TOOL_PATH,
    arguments = ["--", validatedObjectKey],
    shell = false
)
~~~

shell=false loại bỏ bước diễn giải của shell nhưng không tự ngăn mọi dạng argument injection. Chương trình đích vẫn có thể hiểu một giá trị bắt đầu bằng dấu gạch ngang là option. Chỉ dùng -- nếu chương trình hỗ trợ, và xác thực đối số theo hợp đồng của chương trình. Nếu có API thư viện thay thế, ưu tiên API đó.

### Log và dữ liệu quan sát hệ thống

Không ghi toàn bộ request body, cookie, authorization header, mật khẩu, token, dữ liệu thanh toán hoặc tệp tải lên vào log. Chỉ ghi thông tin cần cho điều tra như request ID, mã endpoint, mã lỗi, loại file được phép và kết quả kiểm tra.

Dùng structured logging để giá trị được lưu thành field dữ liệu. Nếu phải ghi chuỗi do người dùng kiểm soát vào log văn bản, xử lý CR, LF, ký tự điều khiển và delimiter để nội dung không thể giả mạo thêm một dòng log hoặc làm hỏng định dạng. Che hoặc loại bỏ dữ liệu nhạy cảm trước khi ghi; quyền truy cập log và thời hạn lưu cũng cần được giới hạn.

## 5. Xử lý multipart upload an toàn

Multipart chứa cả field văn bản và file. Mọi part đều không tin cậy. Tên file, phần mở rộng, MIME type, kích thước khai báo, nội dung và thứ tự part đều do client kiểm soát.

### Giới hạn và parse

- Dùng parser multipart được duy trì và xử lý theo luồng khi có thể; tránh nạp toàn bộ file vào bộ nhớ.
- Đặt giới hạn tổng request, kích thước mỗi file, kích thước field văn bản, số file, số part, kích thước header part và thời gian upload.
- Quy định rõ field nào được phép lặp. Từ chối part trùng hoặc không nhận diện nếu hợp đồng endpoint không cho phép.
- Đếm byte thực tế khi đọc stream. Không chỉ tin Content-Length hoặc kích thước client khai báo.
- Dùng timeout, quota, rate limit và giới hạn số upload đồng thời để giảm nguy cơ DoS.

### Kiểm tra file

Không tin filename hoặc Content-Type trong part. Client có thể gửi file thực thi với tên ảnh, khai báo image/png cho dữ liệu khác hoặc dùng tên chứa ../, dấu phân cách đường dẫn, ký tự null, ký tự điều khiển và tên dành riêng của hệ điều hành.

Một quy trình kiểm tra thường gồm:

1. Kiểm tra phần mở rộng theo allowlist của chức năng. Chuẩn hóa tên theo chính sách, nhưng không dùng tên client làm đường dẫn lưu trữ.
2. Đọc chữ ký file (magic bytes) và kiểm tra định dạng thực tế bằng thư viện parser phù hợp. Chữ ký cũng có thể bị giả mạo; không dùng một phép kiểm tra duy nhất để kết luận file an toàn.
3. Kiểm tra cấu trúc và giới hạn nội dung theo định dạng. Với ảnh, giới hạn chiều rộng, chiều cao, tổng pixel và thời gian giải mã. Với archive, kiểm soát đường dẫn khi giải nén, số entry, tổng kích thước sau giải nén và tỷ lệ nén để chống zip bomb.
4. Tùy rủi ro, quét malware hoặc dùng Content Disarm and Reconstruction (CDR). Xử lý trong môi trường cô lập, có giới hạn CPU, bộ nhớ và thời gian.
5. Chỉ chuyển file sang trạng thái được phép sử dụng sau khi mọi bước kiểm tra bắt buộc hoàn tất. File đang chờ quét nên ở khu vực quarantine riêng.

SVG, HTML, PDF, Office document và archive có thể chứa nội dung chủ động, macro, liên kết hoặc cấu trúc phức tạp. Chỉ cho phép các định dạng mà sản phẩm thực sự cần; cân nhắc chuyển đổi sang định dạng an toàn hơn hoặc phân phối dưới dạng download thay vì hiển thị trực tiếp.

### Lưu trữ và phân phối

- Sinh storage key ngẫu nhiên hoặc định danh do server quản lý. Lưu file ngoài web root hoặc trong object storage private; không ghép tên client vào đường dẫn hệ thống.
- Ngăn ghi đè file hiện có; đặt quyền tối thiểu và gắn file với chủ sở hữu/tài nguyên đã được authorization.
- Lưu metadata cần thiết như storage key, kích thước đã đo, định dạng đã xác minh, trạng thái quét và chủ sở hữu. Tên gốc chỉ là metadata hiển thị, phải được encode khi xuất.
- Không thực thi file tải lên. Không cho phép file tự động được phục vụ như nội dung chủ động từ cùng origin có cookie hoặc quyền của ứng dụng.
- Khi tải xuống, kiểm tra quyền ở server, đặt Content-Type phù hợp với định dạng đã xác minh, dùng Content-Disposition an toàn (thường là attachment), và bật X-Content-Type-Options: nosniff. Tên file trong header phải được thư viện/framework xử lý đúng chuẩn.
- Có quy trình dọn file bị từ chối, upload dở dang và file hết hạn; việc dọn dẹp phải tránh xóa nhầm file còn được tham chiếu.

Một thiết kế điển hình là nhận stream vào vùng quarantine, tạo storage key mới, ghi metadata trạng thái pending, đưa tác vụ quét vào hàng đợi, rồi chỉ chuyển trạng thái sang available sau khi kiểm tra thành công. Endpoint download chỉ phục vụ file ở trạng thái được phép và sau khi kiểm tra quyền của người yêu cầu.

### Field văn bản trong multipart

Các part không phải file vẫn cần validation giống form thông thường. Ví dụ, field description có thể chứa chuỗi rất dài, field category có thể lặp, và field ownerId có thể bị giả mạo. Không cho rằng request multipart chỉ cần kiểm tra file; schema, quyền truy cập và ánh xạ thuộc tính vẫn áp dụng cho toàn request.

## 6. Ví dụ luồng xử lý

Ví dụ giả mã cho endpoint nhận JSON cập nhật hồ sơ:

~~~text
rawBody = readRequestBodyWithLimit(request, MAX_BODY_BYTES)
requireMediaType(request, "application/json")

payload = parseJsonStrict(
    rawBody,
    maxDepth = MAX_JSON_DEPTH,
    rejectDuplicateKeys = true
)

normalized = canonicalizeDocumentedFields(payload)
input = validateSchema(
    normalized,
    allowedFields = ["displayName", "locale"],
    maxDisplayNameLength = 80,
    allowedLocales = SUPPORTED_LOCALES
)

actor = authenticate(request)
profile = loadProfile(validatedRouteProfileId)
authorize(actor, "update", profile)

profile.displayName = input.displayName
profile.locale = input.locale
save(profile)

return serializeJson(toPublicProfileResponse(profile))
~~~

Đây là mô tả các bước, không phải API cụ thể của một framework. Trong ví dụ này, profileId lấy từ route; server vẫn phải parse và validate route parameter theo hợp đồng endpoint. Nếu ID lấy từ body, field đó phải được khai báo trong schema và kiểm tra quyền trên tài nguyên tương ứng. Phần quan trọng là server giới hạn và parse body, chỉ chấp nhận field đã công bố, kiểm tra quyền trên tài nguyên, gán rõ từng thuộc tính và serialize response qua thư viện.

Với multipart, luồng xử lý có thể được mô tả như sau:

~~~text
requireMediaType(request, "multipart/form-data")
parts = parseMultipartStream(request, configuredLimits)

for part in parts:
    if part.isTextField:
        validateDeclaredTextField(part.name, part.value)
    else:
        metadata = validateUploadPolicy(part)
        storageKey = generateRandomStorageKey()
        streamToPrivateQuarantine(storageKey, part.stream)
        enqueueFileInspection(storageKey, metadata)

return acceptedResponseWithPendingStatus()
~~~

Tác vụ nền kiểm tra định dạng, quét và cập nhật trạng thái. Client chỉ nhận kết quả xử lý cuối cùng qua API trạng thái; không được tải hoặc hiển thị file chỉ vì server đã nhận đủ byte.

## 7. Lỗi và phản hồi có kiểm soát

Chọn mã trạng thái phù hợp với hợp đồng API: 400 cho request sai cú pháp hoặc không hợp lệ, 413 khi vượt giới hạn kích thước, 415 khi media type không được hỗ trợ, và 429 khi vượt rate limit. Một số API dùng 422 cho dữ liệu parse được nhưng không thỏa quy tắc nghiệp vụ; hãy nhất quán trong toàn hệ thống.

Thông báo cho client nên chỉ ra field hoặc quy tắc nào cần sửa mà không tiết lộ nội bộ. Ví dụ, trả unsupported_file_type thay vì đường dẫn parser hoặc stack trace. Log phía server có thể giữ mã lỗi chi tiết hơn cùng request ID, nhưng không lưu nguyên payload độc hại hay bí mật của người dùng.

## 8. Checklist thiết kế và review

Trước khi đưa endpoint vào sử dụng, hãy kiểm tra:

- [ ] Endpoint công bố media type, schema và chính sách field lặp rõ ràng.
- [ ] Server giới hạn byte thực tế, thời gian đọc, số field/part, độ sâu và kích thước từng giá trị.
- [ ] Parser chuẩn được cấu hình an toàn; key JSON trùng và input mơ hồ được xử lý nhất quán.
- [ ] Validation chạy ở server và bao gồm cả quy tắc cấu trúc lẫn nghiệp vụ.
- [ ] Canonicalization được định nghĩa cho từng trường cần thiết; không có giải mã lặp giữa các tầng.
- [ ] Không ánh xạ toàn bộ request vào model; thuộc tính nhạy cảm chỉ được server quyết định.
- [ ] Authorization được kiểm tra trên tài nguyên đích, không dựa vào ID do client gửi.
- [ ] SQL dùng parameterized query; shell không nhận command string ghép từ input.
- [ ] HTML, JavaScript, URL và JSON được xử lý theo đúng ngữ cảnh tại điểm xuất.
- [ ] Log có cấu trúc, không chứa bí mật và không cho phép CR/LF giả mạo bản ghi.
- [ ] Upload dùng allowlist định dạng, kiểm tra nội dung, quarantine, storage key do server sinh và kiểm soát quyền download.
- [ ] File archive/ảnh được giới hạn tài nguyên khi giải nén hoặc phân tích; file bị từ chối và upload dở dang được dọn an toàn.

## Kết luận

Request body, form field và multipart upload là các điểm vào quan trọng của ứng dụng. Một thiết kế tốt kết hợp giới hạn tài nguyên, parser nhất quán, schema validation, canonicalization có chủ đích, xử lý file trong vùng cách ly và bảo vệ tại từng điểm xuất dữ liệu. Hãy xem dữ liệu là không tin cậy trong suốt vòng đời của nó; chỉ dùng đúng cơ chế cho đúng ngữ cảnh khi dữ liệu được truy vấn, hiển thị, ghi log, gọi tiến trình hoặc phân phối qua API.
