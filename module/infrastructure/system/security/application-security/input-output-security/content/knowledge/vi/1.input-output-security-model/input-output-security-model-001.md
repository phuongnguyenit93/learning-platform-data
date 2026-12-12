# Dữ liệu đi vào ứng dụng qua những boundary nào

Trong phạm vi `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, kiểm soát dữ liệu đầu vào và đầu ra là việc bảo vệ mọi điểm dữ liệu đi qua một ranh giới tin cậy, được phân tích cú pháp hoặc được chuyển sang một ngữ cảnh có cách diễn giải khác. Mục tiêu của module là thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng; phân biệt input validation, canonicalization, sanitization và output encoding theo ngữ cảnh HTML, JavaScript, URL và JSON; đồng thời phòng chống injection, XSS, xử lý tệp nguy hiểm và rò rỉ dữ liệu qua log, API hay shell.

Một dữ liệu đã được ứng dụng nhận, lưu trong cơ sở dữ liệu hoặc chuyển qua một dịch vụ nội bộ vẫn có thể không đáng tin cậy. Dữ liệu có thể đã bị người dùng kiểm soát từ trước, đến từ một đối tác, được tạo bởi một tác vụ nền cũ hoặc bị thay đổi bởi một hệ thống trung gian. Vì vậy, cần xác định boundary theo luồng dữ liệu và nơi tiêu thụ dữ liệu, thay vì chỉ dựa vào việc dữ liệu đến từ mạng bên ngoài hay bên trong.

## 1. Bản đồ các boundary dữ liệu

Một ứng dụng web thường có nhiều boundary nối tiếp nhau:

```mermaid
flowchart LR
    A[Trình duyệt hoặc client] --> B[Gateway, proxy, WAF]
    B --> C[HTTP server và framework parser]
    C --> D[Controller và service]
    D --> E[Cơ sở dữ liệu, cache]
    D --> F[Queue và worker]
    D --> G[Dịch vụ bên ngoài]
    D --> H[HTML hoặc JavaScript gửi tới trình duyệt]
    D --> I[API response JSON]
    D --> J[Log và hệ thống giám sát]
    D --> K[Tệp và tiến trình hệ điều hành]
```

Ở mỗi chặng, dữ liệu có thể thay đổi cách biểu diễn hoặc đi vào một bộ phân tích cú pháp khác:

| Boundary | Dữ liệu đi qua | Rủi ro tiêu biểu | Kiểm soát cần xem xét |
|---|---|---|---|
| Client → gateway | URL, header, cookie, query string, body | Request quá lớn, header giả mạo, cú pháp mơ hồ, dữ liệu độc hại | Giới hạn kích thước và thời gian; chuẩn hóa cách phân tích HTTP; chỉ tin header proxy khi nguồn proxy được xác thực |
| Gateway → framework | Request đã giải mã hoặc chuyển tiếp | Hai tầng diễn giải request khác nhau, giải mã lặp, sai lệch Content-Type | Cấu hình parser nhất quán; chỉ phân tích và giải mã theo một quy tắc rõ ràng; từ chối request mơ hồ |
| Framework → service | Giá trị đã parse thành object | Sai kiểu, thiếu trường, vượt giới hạn, vi phạm nghiệp vụ | Kiểm tra schema, kiểu, độ dài, miền giá trị và quy tắc nghiệp vụ ở server |
| Service → database hoặc queue | Query, bản ghi, thông điệp | SQL/NoSQL injection, dữ liệu cũ hoặc bị giả mạo, phân quyền sai | API truy cập dữ liệu an toàn, truy vấn tham số hóa, kiểm tra quyền và schema thông điệp |
| Service → trình duyệt hoặc API client | HTML, JavaScript, URL, JSON | XSS, injection, lộ trường nhạy cảm | Mã hóa theo đúng ngữ cảnh; serialize bằng thư viện; chỉ trả trường được phép |
| Service → log, shell, hệ thống tệp | Nội dung log, đối số lệnh, tên và nội dung tệp | Log injection, command injection, path traversal, thực thi tệp tải lên | Log có cấu trúc và che dữ liệu nhạy cảm; API hệ điều hành an toàn; kiểm soát đường dẫn và loại tệp |

Boundary không chỉ nằm ở đầu vào HTTP. Một thông điệp lấy từ queue, một trường trong database, một webhook, một tệp import hoặc dữ liệu do dịch vụ nội bộ trả về đều cần được xem xét theo nguồn gốc và ngữ cảnh sử dụng. Xác thực người gửi cũng không tự động chứng minh rằng mọi trường dữ liệu của họ đều an toàn.

## 2. Bốn kỹ thuật có mục đích khác nhau

Validation, canonicalization, sanitization và output encoding thường xuất hiện cùng nhau, nhưng giải quyết các vấn đề khác nhau.

| Kỹ thuật | Câu hỏi cần trả lời | Ví dụ | Không thay thế được |
|---|---|---|---|
| **Input validation** | Giá trị này có đúng cấu trúc và được phép trong nghiệp vụ không? | ID phải là số nguyên dương; trạng thái thuộc enum; tên tệp không vượt giới hạn | Mã hóa đầu ra hoặc API an toàn khi gọi hệ điều hành |
| **Canonicalization** | Các cách biểu diễn khác nhau có đang chỉ cùng một giá trị không? | Giải mã URL đúng một lần; chuẩn hóa Unicode; phân giải đường dẫn trước khi so sánh | Kiểm tra giá trị có được phép hay không |
| **Sanitization** | Có cần biến đổi nội dung để chỉ giữ lại một tập con an toàn không? | Cho phép một tập thẻ HTML và thuộc tính giới hạn trong nội dung rich text | Output encoding tại nơi hiển thị |
| **Output encoding** | Làm sao để dữ liệu được hiểu là dữ liệu trong ngữ pháp của nơi nhận? | HTML-encode nội dung văn bản; serialize object thành JSON | Kiểm tra quyền, tính hợp lệ nghiệp vụ hoặc lọc nội dung rich text |

Một luồng xử lý thường có dạng:

1. **Parse theo giao thức đã chọn:** dùng đúng parser cho HTTP, JSON, multipart hoặc định dạng tương ứng; từ chối dữ liệu sai cú pháp và cấu trúc mơ hồ.
2. **Canonicalize khi cần:** chuyển dữ liệu về dạng chuẩn được định nghĩa cho miền dữ liệu, với quy tắc giải mã và chuẩn hóa nhất quán.
3. **Validate:** kiểm tra kiểu, cấu trúc, độ dài, miền giá trị, định dạng và quy tắc nghiệp vụ trên dạng chuẩn.
4. **Authorize:** xác định người gọi có quyền thực hiện hành động trên đúng tài nguyên đã được xác định hay không.
5. **Sử dụng API an toàn:** truyền giá trị qua tham số, đối số hoặc object có cấu trúc; tránh ghép chuỗi thành câu lệnh.
6. **Encode tại nơi xuất:** mã hóa hoặc serialize theo đúng ngữ cảnh đích ngay trước khi dữ liệu được đưa vào HTML, JavaScript, URL, JSON hay một bộ tiêu thụ khác.

Không phải dữ liệu nào cũng cần cả bốn kỹ thuật. Canonicalization chỉ nên áp dụng khi có một định nghĩa chuẩn phù hợp; sanitization chỉ cần khi sản phẩm chủ động cho phép một phần nội dung có cấu trúc; output encoding phải theo đúng sink cuối cùng. Một chuỗi đã được validate vẫn có thể gây XSS nếu được chèn sai cách vào HTML.

### Input validation

Ưu tiên allowlist: mô tả rõ những giá trị hợp lệ rồi từ chối phần còn lại. Ví dụ, nếu trường `sort` chỉ hỗ trợ `created_at` và `name`, hãy kiểm tra đúng hai giá trị đó thay vì cố loại bỏ các ký tự có vẻ nguy hiểm. Với dữ liệu có cấu trúc, kiểm tra:

- Kiểu dữ liệu thực tế, trường bắt buộc, trường không được hỗ trợ và cấu trúc lồng nhau.
- Độ dài tối thiểu/tối đa, giới hạn số phần tử, kích thước body và độ sâu lồng nhau.
- Miền giá trị, định dạng, enum, đơn vị và giới hạn số học.
- Quy tắc nghiệp vụ và mối quan hệ giữa các trường, chẳng hạn ngày kết thúc không trước ngày bắt đầu.
- Quyền của người gọi đối với tài nguyên và thao tác, sau khi đã xác định đúng tài nguyên.

Kiểm tra ở client giúp người dùng sửa lỗi sớm, nhưng server phải tự kiểm tra vì client có thể bị sửa hoặc bỏ qua. Thông báo lỗi nên đủ hữu ích cho client hợp lệ nhưng không tiết lộ stack trace, câu truy vấn hay chi tiết nội bộ.

### Canonicalization

Canonicalization xử lý sự khác biệt giữa các cách biểu diễn. Ví dụ, một ký tự có thể được biểu diễn bằng dạng Unicode kết hợp hoặc dựng sẵn; một URL có thể chứa percent-encoding; đường dẫn có thể chứa thành phần `.` hoặc `..`; hệ thống tệp có thể phân biệt hoặc không phân biệt chữ hoa và chữ thường.

Quy tắc thực hành:

- Xác định rõ lớp nào chịu trách nhiệm giải mã từng lớp mã hóa. Tránh giải mã URL lặp nhiều lần ở proxy, framework và ứng dụng.
- Parse trước, sau đó chuẩn hóa theo quy tắc của miền dữ liệu rồi mới kiểm tra và so sánh. Không kiểm tra một biểu diễn nhưng lại sử dụng một biểu diễn khác.
- Với Unicode, chỉ chọn dạng chuẩn phù hợp với nghiệp vụ. NFC thường phù hợp để thống nhất cách biểu diễn văn bản; NFKC có thể làm thay đổi ý nghĩa một số ký tự nên chỉ dùng khi miền dữ liệu cho phép.
- Với đường dẫn, phân giải đường dẫn thực tế rồi xác nhận nó vẫn nằm trong thư mục gốc được phép. Cần tính đến liên kết tượng trưng và đặc tính của hệ điều hành.
- Từ chối biểu diễn sai định dạng hoặc mơ hồ thay vì cố đoán ý định của người gửi.

Ví dụ, kiểm tra chuỗi thô có chứa `../` không đủ để chống path traversal: thành phần đường dẫn có thể được mã hóa hoặc chuẩn hóa theo cách khác. Ứng dụng cần phân giải đường dẫn sau khi parse/chuẩn hóa và xác minh kết quả nằm dưới thư mục gốc cho phép.

### Sanitization

Sanitization là biến đổi nội dung để giữ lại phần được phép theo một chính sách cụ thể. Trường hợp điển hình là trình soạn thảo rich text: sản phẩm có thể cho phép một số thẻ định dạng, liên kết và thuộc tính giới hạn.

Nếu cần cho phép HTML do người dùng cung cấp, hãy dùng thư viện sanitizer chuyên dụng, được cập nhật, có allowlist rõ ràng cho thẻ, thuộc tính và giao thức URL. Sanitizer phải phân tích HTML theo cấu trúc, không chỉ dùng regex hoặc xóa chuỗi `<script>`. Sau khi sanitize, vẫn phải output-encode theo ngữ cảnh khi nội dung được đưa vào một vị trí khác. Không tái sử dụng kết quả đã sanitize cho mọi ngữ cảnh.

Đối với dữ liệu văn bản thuần, thường nên lưu văn bản gốc sau validation phù hợp và encode khi hiển thị. Xóa ký tự hoặc thẻ theo cách tổng quát có thể làm hỏng dữ liệu mà vẫn không ngăn được injection.

## 3. Output encoding phụ thuộc ngữ cảnh

Output encoding biến dữ liệu thành dạng an toàn trong ngữ pháp của nơi tiêu thụ. Cần xác định chính xác dữ liệu được chèn vào đâu: text node, thuộc tính HTML, chuỗi JavaScript, thành phần URL hay tài liệu JSON. Các ngữ cảnh lồng nhau có thể yêu cầu nhiều bước mã hóa theo đúng thứ tự.

| Ngữ cảnh đích | Cách xử lý ưu tiên | Lỗi thường gặp |
|---|---|---|
| HTML text node | Dùng template có auto-escaping hoặc API tạo text node; ký tự đặc biệt như `<`, `>`, `&` và dấu nháy được xử lý theo ngữ cảnh | Ghép chuỗi HTML từ dữ liệu người dùng hoặc dùng `innerHTML` cho văn bản thuần |
| HTML attribute | Dùng thuộc tính tĩnh, có dấu nháy; dùng template engine/API hiểu ngữ cảnh thuộc tính | Đặt dữ liệu vào tên thuộc tính, event handler hoặc thuộc tính không được kiểm soát |
| JavaScript | Tránh nhúng dữ liệu không tin cậy vào mã JavaScript inline; truyền dữ liệu bằng JSON hoặc DOM API | Ghép dữ liệu vào chuỗi script, biểu thức, tên biến hoặc event handler |
| URL | Encode từng thành phần URL bằng API URL; kiểm tra scheme, host và đích theo chính sách | Encode cả URL như một chuỗi tùy ý hoặc cho phép `javascript:` trong liên kết |
| JSON | Dùng serializer chuẩn và đặt `Content-Type: application/json` | Ghép chuỗi JSON thủ công hoặc đưa trường nhạy cảm vào response |

Một số mẫu an toàn:

**Văn bản HTML:**

```javascript
// Hiển thị văn bản; trình duyệt không diễn giải chuỗi này thành HTML.
commentElement.textContent = untrustedComment;
```

Nếu dùng template server-side, bật auto-escaping và không đánh dấu nội dung người dùng là HTML an toàn. Nếu sản phẩm cho phép rich text, sanitize bằng allowlist trước, rồi dùng đúng cơ chế hiển thị cho HTML đã được kiểm soát.

**URL:**

```javascript
const target = new URL("/search", window.location.origin);
target.searchParams.set("q", untrustedQuery);
searchLink.href = target.href;
```

API URL tự xử lý việc mã hóa query parameter. Nếu người dùng được phép cung cấp toàn bộ URL, cần parse URL và kiểm tra scheme, host, cổng và đích theo allowlist trước khi sử dụng. Khi URL được đặt trong thuộc tính HTML, template engine vẫn phải xử lý lớp ngữ cảnh HTML; URL encoding và HTML attribute encoding giải quyết hai lớp khác nhau.

**JSON:**

```javascript
const responseBody = JSON.stringify({ comment: untrustedComment });
```

Ở server, dùng JSON serializer của framework để tạo response. Không tự nối dấu ngoặc kép, dấu phẩy và dữ liệu vào JSON. Nếu JSON phải được nhúng trong tài liệu HTML hoặc thẻ script, cần một cơ chế chuyên dụng xử lý cả ngữ cảnh HTML/script; lựa chọn an toàn hơn thường là gửi JSON qua endpoint riêng hoặc truyền dữ liệu bằng API DOM.

**JavaScript:**

Không tạo mã JavaScript bằng cách nối chuỗi có chứa dữ liệu không tin cậy. Dùng `textContent`, thuộc tính DOM an toàn, event listener và dữ liệu JSON được parse như dữ liệu. Tránh các sink như `eval`, `Function`, `document.write`, inline event handler và `innerHTML` với chuỗi không tin cậy. Content Security Policy là lớp phòng vệ bổ sung, không thay thế việc xử lý sink đúng cách.

**SQL và shell:**

SQL và shell cũng có ngữ pháp riêng. Dùng prepared statement/parameterized query cho giá trị SQL; tên bảng, tên cột hoặc chiều sắp xếp động phải được ánh xạ từ allowlist vì placeholder thường không đại diện cho identifier. Khi gọi tiến trình, ưu tiên API nhận executable và danh sách đối số riêng, tắt shell nếu thư viện hỗ trợ, giới hạn executable được phép và không ghép dữ liệu người dùng thành command string. Escape thủ công một chuỗi shell rất dễ sai vì quy tắc phụ thuộc shell và nền tảng.

## 4. Boundary của tệp tải lên và tệp được xuất

Tệp là dữ liệu không tin cậy có thể chứa nội dung chủ động, cấu trúc sai hoặc khối lượng gây cạn tài nguyên. Tên phần mở rộng và `Content-Type` do client gửi không chứng minh loại nội dung thực tế.

Khi nhận tệp, nên kết hợp các kiểm soát sau:

1. Chỉ cho phép những định dạng nghiệp vụ thực sự cần; kiểm tra phần mở rộng theo allowlist và kiểm tra chữ ký/định dạng bằng parser phù hợp. Không chỉ dựa vào MIME header.
2. Giới hạn kích thước, số lượng, thời gian xử lý, kích thước sau giải nén và độ sâu archive. Tính đến archive bomb, tệp lồng nhau và đường dẫn trong archive.
3. Tạo tên lưu trữ mới do server sinh; không dùng trực tiếp tên hoặc đường dẫn client gửi để quyết định vị trí lưu.
4. Lưu ở vùng riêng tư ngoài web root, không có quyền thực thi; áp dụng phân quyền truy cập và cách ly tệp trước khi xử lý.
5. Dùng parser/thư viện cập nhật; cân nhắc quét mã độc hoặc content disarm and reconstruction theo mức độ rủi ro và loại tệp.
6. Khi tải xuống, kiểm tra quyền truy cập, đặt `Content-Disposition` phù hợp, đặt `X-Content-Type-Options: nosniff` và dùng loại nội dung chính xác. Tránh phục vụ nội dung chủ động từ cùng origin có quyền cao nếu không cần thiết.

Với archive, phải kiểm tra đường dẫn sau khi giải nén để ngăn thành phần `..`, đường dẫn tuyệt đối hoặc liên kết tượng trưng thoát khỏi thư mục đích. Với ảnh, nếu nghiệp vụ chỉ cần ảnh raster, có thể giải mã rồi mã hóa lại sang định dạng được hỗ trợ để loại bỏ metadata hoặc cấu trúc không cần thiết; bước này vẫn cần giới hạn tài nguyên và thư viện an toàn.

## 5. Boundary của API, queue và dữ liệu trả ra

Một API response là một boundary bảo mật vì nó chuyển dữ liệu sang một client có thể nằm ngoài quyền kiểm soát của ứng dụng. Hãy tạo response DTO hoặc schema đầu ra với danh sách trường được phép, thay vì serialize toàn bộ entity trong database. Kiểm tra quyền trên từng đối tượng và từng thao tác; không cho rằng người dùng có quyền xem mọi bản ghi chỉ vì họ gọi được endpoint.

Áp dụng nguyên tắc tối thiểu:

- Chỉ trả các trường cần thiết cho chức năng; loại bỏ token, mật khẩu, secret, dữ liệu cá nhân không liên quan và trường nội bộ.
- Dùng status code và thông báo lỗi phù hợp; không trả stack trace, câu SQL, đường dẫn máy chủ hoặc cấu hình nội bộ.
- Xác định schema, phiên bản và giới hạn kích thước cho thông điệp queue/webhook. Xác minh chữ ký webhook nếu giao thức hỗ trợ, chống replay khi phù hợp và kiểm tra dữ liệu trước khi worker thực hiện hành động.
- Không tin dữ liệu cache hoặc message chỉ vì nó nằm trong hạ tầng nội bộ. Kiểm tra quyền và các bất biến nghiệp vụ tại nơi thực hiện thao tác nhạy cảm.
- Với webhook hoặc API gửi ra ngoài, xác định rõ trường nào được chia sẻ, xác thực đích đến và bảo vệ thông tin xác thực khi truyền.

## 6. Boundary của log và hệ điều hành

Log thường được xem là đầu ra nội bộ, nhưng log có thể được đọc bởi nhiều người, chuyển sang nhà cung cấp khác hoặc hiển thị trong dashboard. Dữ liệu người dùng có thể làm giả cấu trúc log, gây nhầm lẫn khi điều tra hoặc làm lộ bí mật.

- Dùng logging có cấu trúc với trường riêng; không nối trực tiếp input vào dòng log theo cách cho phép chèn newline hoặc ký tự điều khiển. Encode/escape theo định dạng log và viewer sử dụng.
- Không ghi mật khẩu, access token, session cookie, khóa bí mật hoặc toàn bộ nội dung nhạy cảm của request. Che hoặc loại bỏ trường nhạy cảm trước khi ghi.
- Giới hạn quyền đọc, thời gian lưu và nơi chuyển tiếp log; bảo vệ log khỏi sửa đổi trái phép.
- Khi ghi tên tệp hoặc dữ liệu vào hệ thống tệp, dùng API đường dẫn an toàn, thư mục gốc cố định, quyền tối thiểu và kiểm tra đường dẫn đã phân giải.
- Khi gọi shell hoặc tiến trình, dùng danh sách đối số riêng, executable allowlist và môi trường chạy được kiểm soát. Không đưa dữ liệu người dùng vào command string, shell expression hay tên chương trình.

Ví dụ về command injection: nếu ứng dụng tạo lệnh bằng cách nối `"convert " + userFileName`, một tên tệp chứa ký tự điều khiển shell có thể thay đổi cấu trúc lệnh. Hãy truyền tên tệp như một đối số riêng cho chương trình đã chọn, xác minh tệp thuộc vùng lưu trữ được phép và không cho client chọn executable hoặc tùy chọn nguy hiểm.

## 7. Ví dụ xuyên suốt: nhận và hiển thị bình luận

Giả sử API nhận một bình luận JSON rồi hiển thị bình luận đó trên trang web.

1. **Tại HTTP boundary:** giới hạn body, yêu cầu `Content-Type` phù hợp và parse JSON bằng parser chuẩn. Từ chối JSON sai cú pháp, cấu trúc quá sâu hoặc vượt giới hạn.
2. **Tại service boundary:** xác thực kiểu của `comment`, giới hạn độ dài, kiểm tra trạng thái tài khoản và quyền tạo bình luận. Validation xác nhận dữ liệu đáp ứng yêu cầu của chức năng; nó không chứng minh chuỗi không chứa cú pháp HTML nguy hiểm.
3. **Tại storage boundary:** lưu bình luận dưới dạng dữ liệu. Dùng API truy vấn tham số hóa nếu lưu trong SQL; không nối bình luận vào câu truy vấn.
4. **Tại HTML boundary:** khi render văn bản thuần, dùng text node hoặc template auto-escaping. Nếu chức năng hỗ trợ rich text, áp dụng sanitizer HTML allowlist đã được duy trì rồi render theo chính sách đó.
5. **Tại log boundary:** ghi ID bình luận và trạng thái xử lý khi đủ dùng; không ghi cookie, token hoặc toàn bộ request. Escape dữ liệu theo định dạng log.

Một chuỗi có vẻ là HTML vẫn có thể là nội dung bình luận hợp lệ nếu chức năng chỉ hiển thị văn bản. Khi dùng `textContent`, trình duyệt hiển thị chuỗi như văn bản. Nếu ghép chuỗi đó vào `innerHTML`, trình duyệt có thể diễn giải nó thành markup và script, tạo ra XSS. Khác biệt nằm ở sink và ngữ cảnh đầu ra.

## 8. Các lỗi thiết kế thường gặp

- Chỉ validate ở client, hoặc chỉ kiểm tra một lần ở gateway trong khi service khác vẫn nhận dữ liệu từ queue, import hay API nội bộ.
- Dùng blacklist ký tự nguy hiểm thay cho schema và allowlist nghiệp vụ.
- Kiểm tra trước khi giải mã/chuẩn hóa nhưng sử dụng sau khi giải mã, khiến dữ liệu có hai cách diễn giải.
- Dùng một hàm “escape” chung cho HTML, JavaScript, URL, SQL và shell dù mỗi ngữ cảnh có quy tắc khác nhau.
- Coi sanitization là giải pháp thay thế output encoding; dùng regex để xóa thẻ HTML.
- Ghép chuỗi để tạo SQL, JSON, HTML hoặc command; tin rằng dữ liệu từ database hay dịch vụ nội bộ là an toàn.
- Tin tên tệp, MIME header hoặc phần mở rộng do client gửi; lưu tệp tải lên trong web root hoặc cho phép thực thi.
- Trả toàn bộ object nội bộ qua API, hoặc ghi request đầy đủ vào log mà không che bí mật.

## 9. Checklist thiết kế cho mỗi boundary

Trước khi đưa một luồng dữ liệu vào vận hành, hãy trả lời các câu hỏi sau:

- **Nguồn:** Ai tạo dữ liệu? Người dùng, đối tác, dịch vụ nội bộ, worker, tệp import hay hệ thống cũ?
- **Định dạng:** Giao thức và parser nào được dùng? Có thể có nhiều lớp mã hóa hoặc cách diễn giải không nhất quán không?
- **Chuẩn hóa:** Có cần canonicalization không? Tầng nào thực hiện và có nguy cơ giải mã lặp không?
- **Hợp lệ:** Schema, kiểu, độ dài, miền giá trị và bất biến nghiệp vụ nào phải được kiểm tra ở server?
- **Quyền:** Ai được đọc, sửa, gửi hoặc thực thi hành động trên tài nguyên này?
- **Nơi tiêu thụ:** Dữ liệu sẽ đi vào HTML, JavaScript, URL, JSON, SQL, shell, log, đường dẫn hay parser tệp nào?
- **Biện pháp:** Có API tham số hóa/typed API, serializer, template auto-escaping hoặc sanitizer chuyên dụng phù hợp không?
- **Đầu ra và dữ liệu nhạy cảm:** Response, log và tệp xuất có tiết lộ nhiều hơn mức cần thiết không?
- **Kiểm thử:** Đã kiểm tra dữ liệu sai cú pháp, vượt giới hạn, Unicode/encoding khác nhau, ký tự điều khiển, đường dẫn bất thường và payload phù hợp với từng sink chưa?

Thiết kế tốt xem mỗi lần đổi trust zone, đổi biểu diễn hoặc chuyển sang một bộ diễn giải mới là một điểm cần kiểm soát. Validation quyết định dữ liệu có được phép; canonicalization thống nhất cách biểu diễn; sanitization giới hạn nội dung có cấu trúc khi nghiệp vụ cần; output encoding giữ dữ liệu ở đúng vai trò trong ngữ cảnh đích. Kết hợp các kiểm soát này với authorization và API an toàn sẽ giảm nguy cơ injection, XSS, xử lý tệp nguy hiểm và rò rỉ dữ liệu xuyên suốt vòng đời của dữ liệu.
