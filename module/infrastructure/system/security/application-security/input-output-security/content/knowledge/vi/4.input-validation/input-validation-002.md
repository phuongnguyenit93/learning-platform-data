# Allowlist định dạng được phép

## Mục tiêu và phạm vi

Allowlist định dạng được phép là cách xác định rõ những cấu trúc dữ liệu mà một trường hoặc endpoint chấp nhận, rồi từ chối mọi đầu vào nằm ngoài hợp đồng đó. Thay vì cố đoán tất cả chuỗi nguy hiểm, ứng dụng mô tả trước kiểu dữ liệu, cú pháp, miền giá trị và quy tắc nghiệp vụ hợp lệ. Cách làm này giúp giảm bề mặt tấn công và làm cho hành vi API dễ dự đoán, kiểm thử.

Bài học thuộc chương **Input validation** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này tập trung thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng; phân biệt input validation, canonicalization, sanitization và output encoding theo ngữ cảnh HTML, JavaScript, URL hoặc JSON. Các kiểm soát đó hỗ trợ phòng chống injection, XSS, xử lý tệp nguy hiểm và rò rỉ dữ liệu qua log, API hoặc shell.

Trong bài này, “định dạng” được hiểu rộng: kiểu dữ liệu, mẫu cú pháp, tập giá trị cho phép, cấu trúc object, giới hạn kích thước và quy tắc liên trường. Một chuỗi có thể khớp regex nhưng vẫn không hợp lệ về ngữ nghĩa; một giá trị đúng định dạng cũng chưa chắc người gửi được phép sử dụng nó. Vì vậy allowlist phải là một phần của quy trình xác thực đầu vào ở server, đi cùng kiểm tra nghiệp vụ và phân quyền.

## 1. Allowlist là hợp đồng đầu vào

Với mỗi endpoint, hãy xác định rõ:

- **Nguồn dữ liệu**: path, query string, header, cookie, form, JSON, multipart upload hay thông điệp bất đồng bộ.
- **Kiểu và cấu trúc**: chuỗi, số nguyên, số thập phân, boolean, mảng, object hoặc một kiểu miền cụ thể.
- **Cú pháp được phép**: ví dụ UUID, slug, mã bưu chính, ngày ISO 8601 hoặc một tập enum.
- **Miền giá trị**: độ dài, khoảng số, số phần tử, độ sâu, đơn vị và giới hạn thời gian.
- **Quy tắc nghiệp vụ**: ví dụ ngày kết thúc không trước ngày bắt đầu, số lượng phải dương, trạng thái phải hợp lệ trong vòng đời đơn hàng.
- **Chính sách dữ liệu dư**: từ chối hay bỏ qua trường không được khai báo; không để trường dư vô tình cập nhật dữ liệu đặc quyền.

Ví dụ, endpoint tạo nhãn có thể chấp nhận một chuỗi Unicode dài tối đa 60 ký tự, không rỗng sau khi áp dụng quy tắc khoảng trắng đã công bố. Endpoint thay đổi trạng thái đơn hàng chỉ chấp nhận một trong các giá trị `pending`, `approved` hoặc `cancelled`. Hai trường này cần hai allowlist khác nhau; không có một biểu thức “chuỗi an toàn” dùng chung cho mọi input.

Allowlist phải gắn với mục đích của trường. Đừng áp đặt một mẫu chỉ cho phép chữ cái ASCII lên tên người, địa chỉ hoặc nội dung đa ngôn ngữ nếu nghiệp vụ cần Unicode. Ngược lại, đừng chấp nhận mọi chuỗi Unicode cho một mã định danh kỹ thuật vốn chỉ cho phép chữ thường, chữ số và dấu gạch nối.

### 1.1. Phân biệt cú pháp, ngữ nghĩa và quyền

Ba câu hỏi cần được xử lý riêng:

1. **Cú pháp**: dữ liệu có tuân theo định dạng không? Ví dụ `2026-12-12` có hình dạng ngày ISO.
2. **Ngữ nghĩa**: giá trị có thực sự có ý nghĩa trong miền nghiệp vụ không? Ví dụ ngày 30 tháng 2 không phải ngày hợp lệ; số lượng âm không hợp lệ với thao tác nhập kho.
3. **Phân quyền**: actor hiện tại có được phép dùng giá trị đó trên tài nguyên này không? Ví dụ UUID đúng định dạng vẫn có thể trỏ tới hồ sơ của người khác.

Regex thường chỉ giải quyết một phần cú pháp. Parser hoặc thư viện theo chuẩn giúp đọc cấu trúc; kiểm tra nghiệp vụ xác nhận ý nghĩa; authorization kiểm tra quyền truy cập. Không gộp ba việc này thành một phép kiểm tra chuỗi.

### 1.2. Allowlist giá trị và allowlist định dạng

Allowlist giá trị phù hợp khi tập giá trị hữu hạn và ổn định, ví dụ enum trạng thái hoặc mã loại giao dịch. Allowlist định dạng phù hợp khi có nhiều giá trị có thể hợp lệ nhưng cùng tuân theo một grammar, ví dụ UUID, slug hoặc số thập phân có tối đa hai chữ số sau dấu chấm.

| Loại allowlist | Ví dụ | Kiểm soát chính |
| --- | --- | --- |
| Tập giá trị hữu hạn | `draft`, `published`, `archived` | So sánh chính xác với enum đã định nghĩa ở server. |
| Mẫu cú pháp | UUID, slug, mã đơn hàng | Parser hoặc kiểm tra toàn chuỗi theo grammar rõ ràng. |
| Cấu trúc dữ liệu | JSON object có `name` và `quantity` | Schema về kiểu, trường bắt buộc, trường dư và giới hạn lồng nhau. |
| Miền số/ngày | Số lượng từ 1 đến 1000; ngày trong tương lai | Parse đúng kiểu rồi kiểm tra biên và quy tắc nghiệp vụ. |
| Danh sách định danh được quản lý | ID đối tác hoặc mã quốc gia được hỗ trợ | Tra cứu trong danh mục server quản lý và kiểm tra trạng thái hiện hành. |

Không nhầm lẫn giữa “định dạng trông hợp lệ” và “giá trị được hệ thống chấp nhận”. Một mã đối tác có đúng mẫu chữ-số vẫn phải tồn tại, đang hoạt động và được phép dùng trong tenant hiện tại.

## 2. Thiết kế allowlist theo từng kiểu dữ liệu

### 2.1. Chuỗi và mã định danh

Với chuỗi, quy định tối thiểu độ dài, tối đa độ dài, chính sách khoảng trắng, Unicode và tập ký tự phù hợp với mục đích. Nếu là slug URL, có thể chỉ chấp nhận chữ thường ASCII, chữ số và dấu gạch nối giữa các thành phần. Nếu là tên hiển thị, thường cần chấp nhận chữ có dấu, ký tự từ nhiều hệ chữ và dấu câu hợp lệ.

Ví dụ grammar đơn giản cho slug kỹ thuật:

```text
slug := lowercase-letter-or-digit (lowercase-letter-or-digit | '-')*
```

Trong triển khai, ngoài kiểm tra grammar còn cần giới hạn độ dài, từ chối slug rỗng, tránh dấu gạch nối ở đầu/cuối nếu quy tắc yêu cầu, và kiểm tra trùng lặp sau khi áp dụng quy tắc chuẩn hóa. Không lấy slug làm bằng chứng quyền truy cập.

Đối với username hoặc mã định danh không phân biệt hoa thường, hãy xác định rõ quy tắc chuyển chữ hoa/thường và Unicode normalization trước khi kiểm tra tính duy nhất. Không tự ý dùng phép chuyển chữ thường phụ thuộc locale cho mọi ngôn ngữ. Với định danh nhạy cảm, cân nhắc chính sách ký tự và chống nhầm lẫn giữa các ký tự đồng hình (confusable); hiển thị tên người dùng vẫn nên giữ dạng người dùng đã chọn.

### 2.2. Số nguyên, số thập phân và tiền

Không dùng phép ép kiểu lỏng để biến chuỗi tùy ý thành số. Các runtime có thể diễn giải `"12abc"`, chuỗi rỗng, ký hiệu mũ, dấu phân cách hàng nghìn hoặc giá trị vượt giới hạn theo cách khác nhau. Hãy quy định định dạng số theo giao thức của API, parse chặt chẽ, sau đó kiểm tra miền và độ chính xác.

Ví dụ, nếu API nhận số lượng nguyên dương, hợp đồng có thể yêu cầu chuỗi chữ số ASCII không có dấu, sau đó parse thành integer và kiểm tra từ 1 đến giới hạn nghiệp vụ. Nếu API nhận số tiền, cần quy định đơn vị và số chữ số thập phân. Dùng kiểu decimal hoặc số nguyên theo đơn vị nhỏ nhất (ví dụ xu) thay vì số dấu phẩy động nhị phân để tránh sai số làm tròn.

Không tự suy đoán dấu thập phân theo locale trên API máy-máy. Một client gửi `1,25` có thể muốn nói một phẩy hai năm hoặc một nghìn hai trăm năm mươi. Chọn một định dạng duy nhất, ghi rõ trong hợp đồng API và trả lỗi nếu dữ liệu không theo định dạng đó.

### 2.3. Ngày, giờ và múi giờ

Ngày lịch, thời điểm và thời lượng là các khái niệm khác nhau. Chọn kiểu đầu vào tương ứng:

- Ngày không có thời điểm, ví dụ ngày sinh: dùng kiểu ngày như `YYYY-MM-DD` và kiểm tra ngày tồn tại trong lịch.
- Thời điểm toàn cục: yêu cầu timestamp ISO 8601 có offset hoặc `Z`, parse thành instant và lưu theo quy ước UTC.
- Giờ địa phương theo lịch hẹn: cần cả ngày, giờ và múi giờ IANA như `Asia/Ho_Chi_Minh`; không tự gán múi giờ máy chủ.
- Thời lượng: dùng đơn vị rõ ràng như giây hoặc phút, kèm giới hạn.

Không chỉ kiểm tra ngày bằng regex. Chuỗi `2026-02-31` có thể khớp mẫu `YYYY-MM-DD` nhưng không phải ngày lịch hợp lệ. Hãy dùng parser nghiêm ngặt và xác minh kết quả round-trip hoặc dùng kiểu ngày có kiểm tra lịch. Với thời điểm có offset, kiểm tra offset và quy tắc nghiệp vụ như khoảng đặt lịch, thời hạn hoặc ngày quá khứ.

### 2.4. Email, số điện thoại và địa chỉ

Định dạng email có nhiều quy tắc và trường hợp hợp lệ hơn các regex ngắn thường dùng. Dùng thư viện đã được duy trì để phân tích theo yêu cầu sản phẩm, giới hạn độ dài và xác nhận địa chỉ bằng quy trình gửi mã hoặc liên kết. Kiểm tra email có cú pháp hợp lệ không chứng minh hộp thư tồn tại hoặc người gửi sở hữu nó.

Số điện thoại nên được parse bằng thư viện nhận biết vùng/quốc gia và chuẩn hóa sang dạng lưu trữ thống nhất như E.164 khi phù hợp. Không chỉ xóa ký tự rồi đoán mã quốc gia. Địa chỉ bưu chính thay đổi theo quốc gia; nếu cần cấu trúc, hãy thu thập theo trường phù hợp và dùng dữ liệu tham chiếu được duy trì. Đừng áp đặt một regex quốc gia duy nhất cho người dùng toàn cầu.

### 2.5. Enum, trạng thái và lựa chọn do server quản lý

Với trường có tập giá trị hữu hạn, so sánh chính xác với enum do server định nghĩa. Không chấp nhận giá trị gần đúng, tiền tố hoặc giá trị chưa biết rồi tự chuyển thành trạng thái mặc định. Nếu client gửi trạng thái không hỗ trợ, trả lỗi validation có cấu trúc.

Ngay cả enum hợp lệ cũng phải được kiểm tra theo ngữ cảnh. Ví dụ `approved` có thể là trạng thái hợp lệ trong hệ thống, nhưng người dùng thường không được tự chuyển đơn hàng sang trạng thái này. State machine ở server cần quyết định chuyển trạng thái nào được phép từ trạng thái hiện tại và actor có quyền thực hiện hay không.

## 3. Allowlist cấu trúc JSON và form

Đối với JSON, dùng parser chuẩn và schema validator. Schema nên quy định kiểu, trường bắt buộc, trường tùy chọn, giới hạn chuỗi/số/mảng, độ sâu object và chính sách đối với thuộc tính chưa khai báo.

Ví dụ một payload tạo sản phẩm có thể chỉ cho phép:

```json
{
  "name": "Bình nước",
  "quantity": 12,
  "category": "accessories"
}
```

Hợp đồng tương ứng có thể quy định `name` là chuỗi Unicode từ 1 đến 100 ký tự sau quy tắc khoảng trắng, `quantity` là số nguyên từ 1 đến 1000, `category` thuộc enum do server quản lý. Nếu `price`, `ownerId`, `isPublished` hoặc `role` không nằm trong schema, không được để cơ chế bind tự động cập nhật các trường này.

Đối với object lồng nhau, xác định schema riêng cho từng object và giới hạn số phần tử, độ sâu, tổng kích thước. Tránh schema quá rộng như “mọi thuộc tính đều là chuỗi” hoặc cho phép client gửi một object tùy ý rồi chuyển thẳng vào model nội bộ. Với API cập nhật từng phần, xác định rõ khác biệt giữa trường vắng mặt, `null`, chuỗi rỗng và giá trị mặc định.

**Từ chối hay bỏ qua trường dư?** Với API công khai hoặc thao tác nhạy cảm, từ chối trường không khai báo thường giúp phát hiện client lỗi và giảm nguy cơ mass assignment. Một số giao thức mở có thể cần bỏ qua extension field; nếu vậy, phải quy định rõ và bảo đảm các trường dư không được bind vào đối tượng nghiệp vụ.

Form HTML, hidden field và query parameter cũng cần validation phía server. Ràng buộc `required`, `maxlength`, `type="number"` hay kiểm tra JavaScript chỉ cải thiện trải nghiệm người dùng; chúng có thể bị bỏ qua bằng cách gửi request trực tiếp.

## 4. URL, redirect và tham số định tuyến

URL là cấu trúc gồm scheme, authority/host, port, path, query và fragment. Không kiểm tra URL bằng một regex chung hoặc chỉ kiểm tra chuỗi bắt đầu bằng `https`. Hãy parse bằng thư viện URL chuẩn, sau đó kiểm tra từng thành phần theo mục đích:

- Với link ngoài, chỉ cho phép scheme cần thiết, thường là `https`; từ chối `javascript:`, `data:` hoặc scheme không được hỗ trợ.
- Với redirect, ưu tiên nhận một mã đích nội bộ rồi ánh xạ sang URL server quản lý. Nếu cần URL tuyệt đối, kiểm tra origin/host theo allowlist chính xác.
- Với callback URL của tích hợp, lưu danh sách URL đã đăng ký và so khớp origin/path theo chính sách; không cho client tự chọn host tùy ý.
- Với query parameter, kiểm tra từng giá trị theo schema; không dùng một chuỗi query thô để tạo lệnh hoặc truy vấn.
- Với path segment, encode từng segment theo API phù hợp và kiểm tra sau khi parser định tuyến đã xử lý encoding.

Kiểm tra allowlist host cần tránh so khớp hậu tố ngây thơ. Ví dụ kiểm tra `endsWith("example.com")` có thể chấp nhận `attackerexample.com`. Hãy so sánh hostname đã parse với hostname chính xác, hoặc áp dụng quy tắc subdomain có dấu chấm phân cách rõ ràng và chính sách IDN nhất quán.

Không coi allowlist URL là biện pháp chống XSS đầy đủ. Một URL được phép trong thuộc tính `href` vẫn cần được đưa vào HTML bằng template auto-escaping hoặc API DOM an toàn. Allowlist kiểm soát đích điều hướng; output encoding bảo vệ cú pháp nơi hiển thị.

## 5. Tên tệp, MIME type và nội dung upload

Với upload, client có thể tự khai tên tệp, phần mở rộng và `Content-Type`. Các giá trị này chỉ là gợi ý, không chứng minh định dạng nội dung. Một tệp có phần mở rộng `.jpg` có thể chứa nội dung khác; MIME type gửi lên có thể bị giả.

Chính sách upload nên kết hợp nhiều lớp:

1. Chỉ cho phép các loại tệp mà chức năng thực sự cần, dựa trên danh sách do server quản lý.
2. Kiểm tra phần mở rộng theo allowlist sau khi xử lý tên tệp bằng thư viện phù hợp; không dựa vào phần mở rộng do client tự khai như bằng chứng duy nhất.
3. Kiểm tra MIME type và chữ ký nội dung (magic bytes) như các tín hiệu bổ sung; dùng parser chuyên biệt để xác minh cấu trúc khi rủi ro yêu cầu.
4. Giới hạn kích thước, số lượng, kích thước sau giải nén, số entry và thời gian xử lý.
5. Tạo tên lưu trữ ngẫu nhiên hoặc ID do server cấp; giữ tên gốc như metadata đã được kiểm soát và mã hóa khi hiển thị.
6. Lưu ngoài web root hoặc vùng lưu trữ riêng, không cho thực thi trực tiếp; kiểm tra quyền ở endpoint tải xuống.
7. Cách ly hoặc quét tệp theo rủi ro; cập nhật thư viện phân tích và xử lý lỗi parser an toàn.

Với archive, cần chặn path traversal, đường dẫn tuyệt đối, symlink và tên entry trùng lặp. Sau khi chuẩn hóa đường dẫn, xác minh mọi entry vẫn nằm trong thư mục giải nén dự kiến. Giới hạn tổng dung lượng sau giải nén để giảm nguy cơ archive bomb.

Không tự viết danh sách magic bytes rồi cho rằng điều đó xác minh hoàn toàn một định dạng phức tạp. Ví dụ tài liệu văn phòng, ảnh và PDF có thể chứa cấu trúc hoặc nội dung chủ động; mức kiểm tra phải phù hợp với cách ứng dụng xử lý, hiển thị và chia sẻ tệp.

## 6. Canonicalization trước khi áp dụng allowlist

Canonicalization (chuẩn hóa) đưa các biểu diễn tương đương về một dạng thống nhất để so sánh và kiểm tra. Đây là bước quan trọng khi dữ liệu có Unicode, percent-encoding, dấu phân cách, chữ hoa/thường hoặc nhiều dạng biểu diễn.

Quy trình an toàn cần xác định parser và thứ tự xử lý cho từng giao thức:

1. Giới hạn kích thước và từ chối encoding sai định dạng.
2. Parse theo đúng tầng giao thức bằng thư viện chuẩn; không tự tách chuỗi thô nếu parser đã có.
3. Giải mã đúng một lần theo quy tắc giao thức. Không lặp URL decoding hoặc HTML decoding để “thử cho tới khi sạch”.
4. Áp dụng canonicalization cần thiết theo ngữ nghĩa trường, ví dụ Unicode NFC hoặc chuẩn hóa định dạng số.
5. Kiểm tra allowlist trên biểu diễn chuẩn và kiểm tra ngữ nghĩa.
6. Dùng chính biểu diễn đã xác minh cho tra cứu, so sánh và thao tác tiếp theo; tránh để lớp sau parse lại theo quy tắc khác.

Không phải trường nào cũng nên được chuẩn hóa giống nhau. Chuẩn hóa chữ thường có thể phù hợp với username không phân biệt hoa thường nhưng không phù hợp với mật khẩu hoặc nội dung tự do. Trim khoảng trắng có thể là chính sách tốt cho một trường tên, nhưng có thể làm thay đổi dữ liệu có ý nghĩa trong trường khác. Mọi biến đổi phải được công bố và nhất quán.

Unicode NFC có thể giúp các dạng tổ hợp tương đương có cùng biểu diễn, nhưng không loại bỏ ký tự đồng hình. Hai chữ cái nhìn giống nhau từ hai hệ chữ khác nhau vẫn có thể là hai code point khác nhau. Nếu định danh cần chống giả mạo, bổ sung chính sách hạn chế script hoặc phát hiện confusable; không tự ý thay ký tự trong tên hiển thị.

Ví dụ với path parameter chứa mã tài nguyên, hãy để router parse path segment đúng một lần, từ chối encoding sai hoặc dấu phân cách không hợp lệ, chuẩn hóa theo quy tắc mã tài nguyên rồi kiểm tra grammar và tra cứu quyền. Không decode lần hai ở tầng service vì điều đó có thể tạo ra dấu `/` hoặc `..` mà router chưa kiểm tra.

## 7. Allowlist không thay thế output encoding và API an toàn

Một giá trị vượt qua allowlist vẫn có thể gây hại nếu được dùng trong ngữ cảnh sai. Một tên sản phẩm hợp lệ có thể chứa dấu nháy; một URL hợp lệ có thể có ký tự cần encode khi hiển thị; một chuỗi slug hợp lệ vẫn không được nối vào câu SQL.

| Nơi sử dụng | Kiểm soát cần có |
| --- | --- |
| HTML text/attribute | Template engine auto-escaping hoặc DOM API như `textContent`; không nối trực tiếp vào `innerHTML`. |
| JavaScript | Tránh nhúng input vào mã; truyền dữ liệu qua JSON/API và dùng serializer phù hợp nếu cần nhúng. |
| URL | Parse URL, kiểm tra scheme/host theo allowlist và encode từng component; kiểm tra riêng khi hiển thị trong HTML. |
| JSON | Dùng JSON serializer và `Content-Type` chính xác; chỉ trả trường được phép. |
| SQL | Prepared statement/parameterized query; tên cột hoặc chiều sắp xếp phải ánh xạ từ enum allowlist. |
| Shell | Ưu tiên API chuyên biệt; nếu chạy process, truyền đối số riêng qua API không gọi shell và giới hạn executable/option. |
| Log | Logger có cấu trúc, escape ký tự điều khiển và che token, cookie, mật khẩu cùng dữ liệu nhạy cảm. |

Sanitization chỉ phù hợp khi ứng dụng chủ động cho phép một tập nội dung có cấu trúc, chẳng hạn rich text HTML. Khi đó dùng thư viện sanitizer được duy trì với allowlist thẻ, thuộc tính và giao thức. Không dùng regex xóa các chuỗi như `script`, dấu nháy hoặc ngoặc nhọn để thay cho output encoding.

## 8. Ví dụ triển khai validation theo allowlist

Ví dụ dưới đây minh họa endpoint nhận một mã slug và số lượng. Các hàm parse/schema chỉ là tên minh họa; trong ứng dụng thực tế hãy dùng parser và validator đã được duy trì.

```ts
const slugPattern = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

function parseCreateRequest(body: unknown) {
  if (body === null || typeof body !== "object" || Array.isArray(body)) {
    throw validationError("body_must_be_object");
  }

  const input = body as Record<string, unknown>;
  const allowedKeys = new Set(["slug", "quantity"]);
  for (const key of Object.keys(input)) {
    if (!allowedKeys.has(key)) {
      throw validationError("unknown_field");
    }
  }

  if (typeof input.slug !== "string" || input.slug.length > 48) {
    throw validationError("invalid_slug");
  }
  const slug = input.slug;
  const slugMatch = slug.match(slugPattern);
  if (!slugMatch || slugMatch[0] !== slug) {
    throw validationError("invalid_slug");
  }

  if (typeof input.quantity !== "number" || !Number.isInteger(input.quantity)) {
    throw validationError("quantity_must_be_integer");
  }
  if (input.quantity < 1 || input.quantity > 1000) {
    throw validationError("quantity_out_of_range");
  }

  return { slug, quantity: input.quantity };
}
```

Ví dụ này minh họa một số nguyên tắc: body phải là object; trường dư bị từ chối; slug phải khớp toàn bộ chuỗi; số lượng phải là integer trong miền được phép. Trong thực tế cần giới hạn kích thước body ở tầng HTTP trước khi parse JSON, dùng schema validator thống nhất, xử lý lỗi theo định dạng API và kiểm tra quyền trước khi tạo tài nguyên.

Không dùng ví dụ regex trên làm mẫu cho mọi chuỗi. Regex phù hợp với grammar ngắn, ổn định và có giới hạn; với email, URL, ngày giờ, Unicode phức tạp hoặc định dạng tệp, parser/thư viện chuyên dụng thường an toàn và chính xác hơn.

## 9. Lỗi thường gặp khi thiết kế allowlist

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ chặn vài chuỗi “nguy hiểm” | Bỏ sót biến thể mã hóa, Unicode hoặc cú pháp khác. | Định nghĩa grammar/enum hợp lệ và từ chối phần còn lại. |
| Regex không neo toàn chuỗi | Một chuỗi có đoạn con hợp lệ nhưng còn phần dư vẫn được chấp nhận. | Dùng parser hoặc kiểm tra khớp toàn bộ input; giới hạn độ dài. |
| Dùng regex phức tạp không giới hạn | Có thể gây ReDoS khi đầu vào được thiết kế để làm regex chạy lâu. | Ưu tiên parser tuyến tính, regex đơn giản, giới hạn kích thước và timeout phù hợp. |
| Dùng một mẫu cho mọi trường | Chặn dữ liệu hợp lệ hoặc chấp nhận dữ liệu không phù hợp mục đích. | Thiết kế allowlist theo ngữ nghĩa từng trường và endpoint. |
| Chỉ validate ở trình duyệt | Request trực tiếp có thể bỏ qua kiểm tra. | Validate lại ở server trước thao tác nghiệp vụ. |
| Chỉ kiểm tra regex cho ngày/URL/email | Cú pháp có thể khớp nhưng giá trị không có nghĩa hoặc đích không an toàn. | Parse bằng thư viện chuẩn rồi kiểm tra ngữ nghĩa và chính sách. |
| Tin phần mở rộng hoặc MIME type upload | Nội dung thực có thể khác khai báo của client. | Kết hợp allowlist, signature, parser, giới hạn và vùng lưu trữ cách ly. |
| Chuẩn hóa sau khi đã kiểm tra nhưng trước khi sử dụng | Thành phần sau có thể nhìn thấy giá trị khác với giá trị đã validate. | Quy định thứ tự parse/normalize/validate và dùng nhất quán biểu diễn chuẩn. |
| Cho phép trường JSON dư được bind vào entity | Client có thể cập nhật thuộc tính đặc quyền (mass assignment). | Schema allowlist, DTO đầu vào và ánh xạ rõ từng trường. |
| Cho rằng input hợp lệ là output an toàn | Dữ liệu vẫn có thể tạo XSS, injection hoặc log forging tại sink. | Encode theo ngữ cảnh và dùng API truy vấn/process an toàn. |

## 10. Kiểm thử allowlist

Với mỗi trường, kiểm thử cả dữ liệu được chấp nhận và dữ liệu phải bị từ chối. Đừng chỉ kiểm thử một ví dụ hợp lệ và một ví dụ sai đơn giản.

Những nhóm trường hợp cần có:

- Giá trị biên: rỗng, chỉ có khoảng trắng, độ dài tối thiểu, tối đa và vượt giới hạn một đơn vị.
- Sai kiểu: `null`, boolean thay cho số, object thay cho chuỗi, số thập phân thay cho integer.
- Sai cú pháp: ký tự ngoài grammar, tiền tố/hậu tố, newline ở cuối, dấu phân cách thừa và chuỗi bị cắt.
- Unicode: ký tự có dấu, dạng NFC/NFD, ký tự đồng hình, ký tự điều khiển và ký tự ngoài script được phép nếu chính sách có giới hạn script.
- Mã hóa: percent-encoding sai, encoding kép, dấu phân cách được mã hóa và dữ liệu không hợp lệ theo charset.
- Cấu trúc: trường dư, thiếu trường bắt buộc, mảng quá lớn, object quá sâu, khóa trùng lặp nếu parser có thể gặp trường hợp đó.
- Ngữ nghĩa: ngày không tồn tại, số ngoài miền, enum đã ngừng hỗ trợ, mã tham chiếu không tồn tại hoặc không còn hoạt động.
- Quyền: ID hợp lệ nhưng thuộc người dùng/tenant khác; trạng thái đúng enum nhưng actor không được phép chuyển sang trạng thái đó.
- Tài nguyên: body quá lớn, chuỗi cực dài, regex đầu vào gây tốn CPU, số lượng phần tử và archive vượt hạn mức.

Ví dụ với slug, ngoài `san-pham-moi` hợp lệ, cần kiểm tra `-san-pham`, `san-pham-`, `san--pham`, chữ hoa nếu chỉ cho phép chữ thường, dấu cách, dấu gạch chéo, newline và chuỗi dài vượt giới hạn. Với ngày, kiểm tra cả ngày nhuận hợp lệ lẫn ngày không tồn tại. Với URL redirect, kiểm tra host chính xác, host giả có hậu tố giống nhau, scheme không cho phép và URL tương đối ngoài dự kiến.

Kiểm thử property-based hoặc fuzzing có thể giúp tìm đầu vào bất thường cho parser và validator. Giữ giới hạn kích thước khi fuzz; ghi nhận cả kết quả chấp nhận, từ chối, thời gian xử lý và lỗi không mong muốn. Không để exception nội bộ hoặc stack trace trở thành phản hồi công khai.

## 11. Quy trình review một allowlist

Khi review một endpoint, có thể lần lượt trả lời:

1. Trường này phục vụ mục đích nghiệp vụ nào và ai được phép gửi?
2. Dữ liệu đến từ đâu, parser nào diễn giải nó và giới hạn request nằm ở lớp nào?
3. Grammar, enum, kiểu, độ dài, miền giá trị và quy tắc liên trường đã được mô tả đầy đủ chưa?
4. Có cần canonicalization không? Nếu có, thứ tự parse, decode và normalize đã nhất quán giữa proxy, router, ứng dụng và storage chưa?
5. Parser hoặc thư viện có được duy trì không? Regex có đơn giản, neo toàn chuỗi và giới hạn kích thước không?
6. Trường dư và giá trị sai được xử lý ra sao? Có nguy cơ mass assignment hoặc fallback thành giá trị quyền cao không?
7. Sau validation, server có kiểm tra trạng thái và quyền trên tài nguyên đích không?
8. Dữ liệu đi tới HTML, JavaScript, URL, JSON, SQL, shell, tệp hoặc log bằng cơ chế an toàn theo ngữ cảnh nào?
9. Có test cho dữ liệu biên, Unicode, encoding, giá trị sai ngữ nghĩa, ID trái quyền và giới hạn tài nguyên không?

Checklist hoàn thành:

- [ ] Mỗi trường đầu vào có schema/grammar hoặc enum được định nghĩa theo mục đích.
- [ ] Server parse và validate dữ liệu; kiểm tra ở client chỉ phục vụ trải nghiệm.
- [ ] Giới hạn kích thước, độ dài, số phần tử, độ sâu và thời gian xử lý được đặt ở lớp phù hợp.
- [ ] Giá trị được kiểm tra trên biểu diễn đã parse và canonicalize theo chính sách rõ ràng.
- [ ] Regex, nếu dùng, đơn giản, giới hạn kích thước và xác minh toàn chuỗi.
- [ ] Kiểm tra cú pháp, ngữ nghĩa nghiệp vụ và phân quyền được thực hiện độc lập.
- [ ] Trường dư không thể cập nhật thuộc tính đặc quyền.
- [ ] Upload được kiểm tra theo loại nội dung, chữ ký/parser và giới hạn; tên lưu trữ do server tạo.
- [ ] Output được encode đúng ngữ cảnh; SQL/process/log dùng API an toàn.
- [ ] Có kiểm thử hợp lệ, không hợp lệ, giá trị biên, Unicode, encoding, quyền và cạn tài nguyên.

## Kết luận

Allowlist định dạng được phép biến yêu cầu đầu vào thành một hợp đồng cụ thể cho từng trường và endpoint. Hợp đồng đó cần mô tả kiểu, grammar, miền giá trị, cấu trúc và quy tắc nghiệp vụ; được thực thi ở server sau khi parse và canonicalize đúng cách. Regex chỉ là một công cụ cho grammar đơn giản, còn định dạng phức tạp nên dùng parser hoặc thư viện chuyên dụng. Một giá trị vượt qua allowlist vẫn cần kiểm tra quyền và được xử lý bằng API an toàn hoặc output encoding theo đúng ngữ cảnh sử dụng.
