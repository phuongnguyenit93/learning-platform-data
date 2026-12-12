# ID dạng UUID, integer và opaque identifier

ID (identifier) là giá trị dùng để nhận diện một bản ghi, tài nguyên hoặc đối tượng trong hệ thống. Ứng dụng thường nhận ID từ route, query parameter, request body, form field, webhook hoặc thông điệp từ hàng đợi. Vì vậy, ID cũng là dữ liệu không tin cậy: client có thể thay đổi, làm sai định dạng, gửi giá trị vượt miền số, thử ID của người khác hoặc khai thác khác biệt giữa các tầng parse.

UUID, integer ID và opaque identifier có đặc tính biểu diễn khác nhau. Chọn kiểu phù hợp giúp API rõ ràng, lưu trữ nhất quán và giảm một số rủi ro như lỗi ép kiểu, tràn số, enumeration và IDOR. Tuy nhiên, không kiểu ID nào tự cấp quyền truy cập. Server vẫn phải kiểm tra quyền trên tài nguyên được yêu cầu ở mỗi thao tác.

## Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt ID dạng UUID, integer và opaque identifier theo cách biểu diễn, khả năng sắp xếp, mức độ đoán được và yêu cầu lưu trữ.
- Thiết kế quy tắc parse và validation nghiêm ngặt cho ID đến từ route, query, body và form.
- Tránh lỗi ép kiểu, tràn số, mất độ chính xác và diễn giải khác nhau giữa client, API và database.
- Chuẩn hóa UUID theo quy tắc nhất quán, đồng thời giữ nguyên tính phân biệt hoa thường của opaque identifier khi hợp đồng yêu cầu.
- Kiểm tra authorization theo tài nguyên và tenant, không dựa vào việc ID khó đoán.
- Ghi log, serialize và đưa ID vào URL hoặc truy vấn theo cơ chế an toàn.

## 1. ID là dữ liệu đầu vào và là ranh giới truy cập

Một request như GET /api/accounts/12345 yêu cầu server tìm một tài khoản. Phần 12345 do client gửi; nó có thể được thay bằng ID khác dù giao diện không cung cấp lựa chọn đó. Tương tự, một UUID dài hoặc chuỗi opaque trông ngẫu nhiên vẫn có thể được gửi tùy ý.

Khi nhận ID, server cần trả lời hai nhóm câu hỏi:

**ID có đúng hợp đồng không?**

- Có đúng kiểu và cú pháp được endpoint công bố không?
- Có nằm trong miền giá trị hợp lệ không?
- Có vượt giới hạn độ dài, phạm vi số hoặc giới hạn parser không?
- Có được parse duy nhất và nhất quán ở mọi tầng không?

**Người gọi có được phép thao tác trên tài nguyên này không?**

- Danh tính đã được xác thực chưa?
- Người gọi có quyền thực hiện hành động được yêu cầu không?
- Tài nguyên có thuộc đúng tenant, tổ chức hoặc chủ sở hữu không?
- Trạng thái tài nguyên có cho phép thao tác không?

Validation ID chỉ trả lời nhóm câu hỏi thứ nhất. Việc một ID parse thành công hoặc khó đoán không chứng minh người gọi có quyền truy cập.

### Các vị trí thường nhận ID

| Vị trí | Ví dụ | Kiểm soát cần có |
|---|---|---|
| Route path | /users/42 hoặc /documents/{uuid} | Parse path segment, kiểm tra cú pháp và authorization |
| Query parameter | ?ownerId=42 | Kiểm tra kiểu, số lần xuất hiện, giá trị mặc định và quyền |
| JSON body | {"projectId":"..."} | Schema validation, từ chối kiểu sai và field ngoài hợp đồng |
| Form field | project_id=42 | Kiểm tra field lặp, giải mã theo form parser và validation phía server |
| Header hoặc webhook | X-Resource-Id: ... | Chỉ dùng khi giao thức quy định; xác thực nguồn gửi và kiểm tra ID |
| Message queue | resourceId trong event | Xác minh producer, schema, phiên bản và quyền xử lý sự kiện |

Không lấy ID từ client làm bằng chứng về chủ sở hữu. Nếu tài nguyên cần được thao tác theo người dùng hiện tại, có thể lấy actor từ session/token đã xác thực và truy vấn tài nguyên trong phạm vi quyền của actor.

## 2. So sánh UUID, integer ID và opaque identifier

| Loại ID | Biểu diễn thường gặp | Ưu điểm | Hạn chế và lưu ý |
|---|---|---|---|
| Integer ID | 42, 9001 | Nhỏ gọn, dễ index, dễ đọc và thường hiệu quả với khóa chính nội bộ | Thường có thể đoán thứ tự; dễ enumeration nếu API lộ ra; cần kiểm soát miền số và độ chính xác |
| UUID | 550e8400-e29b-41d4-a716-446655440000 | Không cần bộ cấp số tập trung; phù hợp trao đổi giữa dịch vụ; UUID ngẫu nhiên khó đoán hơn ID tăng dần | Dài hơn; cần parse đúng; không thay thế authorization; một số biến thể có thể tiết lộ thời gian hoặc thứ tự |
| Opaque identifier | doc_7Kp3mQ... | Che giấu cấu trúc nội bộ; có thể dùng namespace và alphabet riêng; có thể tạo ngẫu nhiên | Cần quy định alphabet, độ dài, tính phân biệt hoa thường và nguồn sinh; chuỗi khó đọc không tự động an toàn |

Không có lựa chọn đúng cho mọi hệ thống. Một thiết kế thường dùng integer hoặc bigint làm khóa nội bộ, còn public API dùng UUID hay opaque identifier. Lựa chọn này cần được cân nhắc cùng khả năng tương thích, hiệu năng index, nhu cầu phân phối ID giữa dịch vụ và chính sách bảo mật.

### Integer ID

Integer ID thường thuận tiện cho database và quan hệ khóa ngoại. Với ID tăng dần, hệ thống dễ tạo bản ghi mới và truy vấn hiệu quả. Tuy nhiên, ID tuần tự có thể tiết lộ số lượng hoặc nhịp tăng của bản ghi, đồng thời giúp người tấn công thử các ID lân cận.

Không nên dựa vào tính khó đoán của integer ID để bảo vệ tài nguyên. Nếu API công khai ID tuần tự, authorization vẫn phải được kiểm tra như với mọi ID khác.

### UUID

UUID là định danh có cấu trúc chuẩn, thường biểu diễn bằng 32 chữ số hex và 4 dấu gạch nối theo nhóm 8-4-4-4-12. Ví dụ:

~~~text
550e8400-e29b-41d4-a716-446655440000
~~~

UUID có các phiên bản và cách tạo khác nhau. UUID v4 dựa trên giá trị ngẫu nhiên; UUID v7 có tính sắp xếp theo thời gian và có thể hữu ích cho index hoặc thứ tự tạo. UUID v7 có thể tiết lộ thông tin thời gian tương đối, do đó không nên mặc định rằng mọi UUID đều che giấu thời điểm tạo. Hãy chọn phiên bản theo yêu cầu của hệ thống và dùng thư viện chuẩn để tạo, parse và kiểm tra.

UUID không phải secret token. Một UUID bị lộ qua URL, log hoặc referrer vẫn cần được bảo vệ bằng authorization. Nếu cần một bí mật dùng để cấp quyền truy cập, hãy tạo token chuyên dụng với entropy, thời hạn, phạm vi và khả năng thu hồi phù hợp.

### Opaque identifier

Opaque identifier là ID mà client được yêu cầu coi như một chuỗi định danh không mang ý nghĩa nghiệp vụ có thể suy luận. Ví dụ:

~~~text
usr_4x9Kq2mN7p
file_01J8Y2QH8R6M
order_A7pQ9xV3
~~~

Prefix có thể giúp định tuyến hoặc phân biệt loại tài nguyên. Phần giá trị có thể được tạo ngẫu nhiên hoặc từ một định dạng ID có cấu trúc. Nếu ID được quảng bá là opaque, client không nên tách, sửa, giải mã hoặc dựa vào nội dung bên trong để suy luận thuộc tính tài nguyên.

Opaque không đồng nghĩa với bí mật. Nếu ID được tạo từ bộ đếm, timestamp hoặc dữ liệu dễ dự đoán thì vẫn có thể bị đoán. Nếu dùng alphabet phân biệt hoa thường, AbC và abc có thể là hai ID khác nhau; không tự ý chuyển chữ thường khi parse hoặc lưu.

## 3. Quy tắc parse và validation cho integer ID

Integer ID phải được kiểm tra như một số nguyên thuộc miền đã công bố, không phải bất kỳ chuỗi nào có thể ép thành số.

### Quy định miền giá trị

Với từng endpoint, xác định:

- Kiểu lưu trữ: 32-bit signed, 64-bit signed, unsigned hay kiểu khác.
- Miền được phép: ví dụ số nguyên dương, hoặc cho phép một giá trị đặc biệt đã quy định.
- Quy tắc biểu diễn trên wire: JSON number hay chuỗi thập phân.
- Cách xử lý số 0, số âm, dấu cộng, khoảng trắng và số có số 0 ở đầu.
- Hành vi khi thiếu field, field rỗng, null hoặc field lặp.

Không để parser tự quyết định những trường hợp mơ hồ. Nếu ID là số nguyên dương, một hợp đồng chặt chẽ có thể yêu cầu chuỗi chỉ gồm chữ số ASCII, không có dấu, không có khoảng trắng, không có dấu thập phân hoặc số mũ và không có số 0 ở đầu trừ giá trị 0 nếu được phép.

Ví dụ, nếu endpoint chấp nhận ID dạng thập phân dương:

~~~text
validIntegerIdText(value):
    return value matches "^[1-9][0-9]*$"
~~~

Đây chỉ là kiểm tra hình dạng ban đầu. Sau đó phải parse bằng kiểu số có miền phù hợp và từ chối nếu vượt giới hạn. Nếu API cho phép 0, ID âm hoặc biểu diễn khác, quy tắc phải thể hiện rõ trong schema thay vì nới lỏng ngầm.

### Tránh ép kiểu mơ hồ

Các đầu vào sau có thể được một số ngôn ngữ hoặc thư viện diễn giải khác nhau:

| Đầu vào | Vấn đề có thể xảy ra |
|---|---|
| "042" | Có tầng coi là 42, tầng khác giữ nguyên chuỗi hoặc xử lý như dạng octal trong ngữ cảnh cũ |
| "+42" | Một parser chấp nhận dấu cộng, parser khác từ chối |
| "42 " | Tự động trim ở một tầng nhưng không ở tầng khác |
| "4.2e1" | Ép thành số 42 dù hợp đồng yêu cầu số nguyên thập phân |
| "42.0" | Là số có phần thập phân trong biểu diễn, dù giá trị toán học là nguyên |
| "-1" | Có thể bị chuyển sang kiểu unsigned hoặc gây truy cập chỉ số không hợp lệ |
| Chuỗi số cực dài | Gây tốn tài nguyên hoặc tràn miền khi parse |

Đừng dùng một hàm parse có hành vi “đọc đến khi gặp ký tự không hợp lệ” nếu nó có thể chấp nhận một phần chuỗi. Hãy yêu cầu toàn bộ giá trị khớp hợp đồng trước khi chuyển kiểu, rồi kiểm tra miền số sau parse.

### Tràn số và mất độ chính xác

Các hệ thống thường dùng integer 64-bit trong database. JavaScript Number chỉ biểu diễn chính xác mọi số nguyên đến \(2^{53}-1\), tức 9007199254740991. Một ID 64-bit lớn hơn giới hạn này có thể bị làm tròn khi đi qua client JavaScript, JSON parser hoặc tầng trung gian.

Ví dụ, hai ID lớn khác nhau có thể bị biến thành cùng một giá trị Number sau khi parse. Khi đó, server có thể truy vấn nhầm tài nguyên hoặc client gửi lại một ID đã bị thay đổi.

Các cách xử lý:

- Nếu ID có thể vượt giới hạn số nguyên an toàn của JavaScript, truyền nó dưới dạng chuỗi thập phân trong JSON.
- Dùng kiểu số nguyên 64-bit hoặc kiểu decimal/integer chính xác ở backend; không chuyển qua floating point.
- Kiểm tra giới hạn signed/unsigned trước khi ghi database.
- Giữ cùng một quy tắc biểu diễn giữa route, API response, event và database.
- Không tự ép kiểu khi vượt miền; trả lỗi validation rõ ràng.

Ví dụ response API:

~~~json
{
  "id": "9223372036854775000",
  "name": "Example"
}
~~~

Trong hợp đồng này, ID là chuỗi thập phân. Client phải giữ nguyên chuỗi khi gửi lại, không parse thành Number rồi serialize trở lại.

## 4. Quy tắc parse và validation cho UUID

UUID cần được parse bằng thư viện chuẩn hoặc parser đã được kiểm thử. Không chỉ kiểm tra rằng chuỗi “trông giống UUID” rồi sử dụng chuỗi chưa chuẩn hóa trong database hoặc authorization.

### Cú pháp và dạng chuẩn

Một UUID dạng văn bản chuẩn có nhóm hex với dấu gạch nối theo định dạng 8-4-4-4-12. Các chữ số hex có thể được viết hoa hoặc thường. Nếu API chấp nhận cả hai, hãy parse rồi serialize về một dạng chuẩn thống nhất, thường là chữ thường với dấu gạch nối.

Ví dụ:

~~~text
Input:      550E8400-E29B-41D4-A716-446655440000
Canonical:  550e8400-e29b-41d4-a716-446655440000
~~~

Quy tắc chuẩn hóa cần được áp dụng nhất quán trước khi so sánh, lưu hoặc tạo cache key. Không dùng phép so sánh chuỗi phân biệt hoa thường nếu hợp đồng UUID xem hai cách viết trên là cùng một ID.

### Cú pháp không đồng nghĩa với phiên bản được phép

Một chuỗi có thể có hình dạng UUID nhưng không thuộc phiên bản mà hệ thống chấp nhận. Nếu ứng dụng yêu cầu UUID v4 do server tạo, hãy kiểm tra phiên bản và variant theo thư viện chuẩn. Nếu chấp nhận UUID v7 hoặc UUID được tạo từ hệ thống khác, hãy ghi rõ các phiên bản hợp lệ.

Không tự áp dụng một kiểm tra phiên bản cứng cho mọi ứng dụng. UUID có thể được cấp bởi dịch vụ bên ngoài hoặc dữ liệu lịch sử. Quy tắc phải xuất phát từ hợp đồng thực tế của hệ thống.

### Kiểm tra duy nhất và khóa ngoại

Validation cú pháp chỉ xác định chuỗi có phải UUID hợp lệ không. Database vẫn cần unique constraint để ngăn trùng ID và foreign key để bảo đảm quan hệ dữ liệu. Không dựa vào xác suất va chạm thấp thay cho ràng buộc lưu trữ.

Khi UUID được dùng làm ID public, hãy kiểm tra authorization theo tài nguyên đã tìm thấy. Một UUID hợp lệ nhưng không tồn tại nên được xử lý theo chính sách API; một UUID hợp lệ thuộc người dùng khác không được phép truy cập chỉ vì parser chấp nhận nó.

## 5. Quy tắc cho opaque identifier

Opaque identifier thường được biểu diễn bằng chuỗi có prefix và một phần giá trị:

~~~text
invoice_7Kp3mQ9rT2
~~~

Để tránh các tầng diễn giải khác nhau, định nghĩa một hợp đồng cụ thể:

- **Prefix:** Có bắt buộc không? Nó có xác định loại tài nguyên hay phiên bản định dạng không?
- **Alphabet:** Chỉ ASCII hay có Unicode? Có phân biệt hoa thường không? Có cho phép dấu gạch nối hoặc dấu gạch dưới không?
- **Độ dài:** Chiều dài tối thiểu/tối đa là bao nhiêu? Có độ dài cố định không?
- **Nguồn sinh:** Dùng bộ sinh ngẫu nhiên an toàn hay bộ cấp phát có cấu trúc? Có bảo đảm không trùng ở database không?
- **So sánh:** So sánh byte, so sánh chuỗi chính xác hay theo quy tắc khác? Có chuẩn hóa Unicode không?
- **Phiên bản:** Nếu định dạng thay đổi, làm sao phân biệt ID cũ và mới?

Nếu hợp đồng chỉ cho phép alphabet ASCII, hãy từ chối ký tự ngoài alphabet đó. Điều này làm giảm khác biệt Unicode và rủi ro ký tự nhìn giống nhau. Không tự trim, lowercase, Unicode-normalize hoặc giải mã chuỗi opaque trừ khi hợp đồng quy định chính xác thao tác đó.

Nếu opaque ID chứa prefix, hãy kiểm tra prefix có phù hợp với endpoint. Ví dụ, endpoint tài liệu không nên nhận ID có prefix của invoice rồi chuyển chuỗi đó vào một truy vấn không phân biệt loại tài nguyên.

### Đừng tự thiết kế bộ sinh yếu

Không dùng Math.random(), timestamp đơn thuần, bộ đếm dễ đoán hoặc hash của email làm nguồn sinh ID được quảng bá là khó đoán. Dùng cryptographically secure random number generator hoặc thư viện ID đã được đánh giá. Database vẫn cần unique constraint và logic xử lý xung đột khi sinh ID.

Opaque ID cũng không nên chứa thông tin nhạy cảm như email, số điện thoại, tenant secret hoặc quyền truy cập. ID có thể xuất hiện trong URL, log, analytics, lịch sử trình duyệt và referrer.

## 6. Canonicalization và biểu diễn trên đường truyền

Một hệ thống cần có đúng một quy tắc diễn giải ID ở các tầng. Những khác biệt nhỏ trong parse có thể tạo lỗ hổng kiểm soát truy cập hoặc lỗi tìm nhầm bản ghi.

### Parse một lần theo đúng tầng

- HTTP framework xử lý URL path và percent-encoding theo quy tắc của nó.
- JSON parser xử lý escape trong JSON.
- Form parser xử lý encoding của form field.
- Ứng dụng nhận giá trị đã parse và không nên tự decode thêm lần nữa nếu hợp đồng không yêu cầu.

Ví dụ, một path segment được percent-decode ở tầng router. Nếu code ứng dụng gọi thêm URL decode, chuỗi có thể biến đổi lần thứ hai và tạo ra ký tự phân cách hoặc giá trị khác với ID đã kiểm tra.

Không ghép nhiều bước decode/trim/replace mà không xác định thứ tự và mục đích. Parse thành kiểu ID nội bộ một lần, sau đó truyền kiểu đã parse qua các lớp thay vì truyền chuỗi tùy ý.

### Chuẩn hóa tùy theo loại

| Loại | Chuẩn hóa phù hợp | Điều cần tránh |
|---|---|---|
| Integer ID | Parse chuỗi thập phân theo miền đã định nghĩa; serialize theo một dạng duy nhất | Chấp nhận dấu, khoảng trắng, số mũ hoặc leading zero tùy tiện |
| UUID | Parse UUID rồi serialize về dạng chuẩn; thường lowercase và giữ dấu gạch nối | So sánh chuỗi thô theo cách không nhất quán |
| Opaque identifier | Giữ nguyên byte/chuỗi theo hợp đồng; chỉ xử lý prefix hoặc alphabet đã quy định | Tự lowercase, trim hoặc Unicode-normalize làm đổi ID |

Không chuẩn hóa ID theo phỏng đoán. Với opaque ID phân biệt hoa thường, chuyển chữ thường có thể biến ID thành một tài nguyên khác hoặc khiến hai ID khác nhau va chạm.

## 7. ID không phải cơ chế authorization

Một trong những lỗi phổ biến là cho rằng UUID hoặc opaque ID đủ khó đoán nên người biết ID có thể truy cập tài nguyên. Đây là thiết kế không an toàn.

Kẻ tấn công có thể lấy ID từ URL được chia sẻ, log, email, dữ liệu trình duyệt, response API hoặc một tài khoản có quyền thấp. Một ID dài không ngăn người dùng thay ID trong request. Lỗi này thường dẫn đến Insecure Direct Object Reference (IDOR) hoặc Broken Object Level Authorization (BOLA).

### Kiểm tra quyền trên đúng tài nguyên

Ví dụ không an toàn:

~~~text
document = database.findDocumentById(request.documentId)
return document
~~~

Ví dụ có kiểm soát phạm vi người dùng:

~~~text
document = database.findDocumentByIdAndTenant(
    parsedDocumentId,
    authenticatedActor.tenantId
)

if document is null:
    return notFound()

authorize(authenticatedActor, "read", document)
return toPublicDocumentResponse(document)
~~~

Tên hàm chỉ là giả mã; điều quan trọng là truy vấn và authorization phải ràng buộc tài nguyên với actor hoặc tenant phù hợp. Nếu hệ thống có mô hình chia sẻ, quyền nhóm hoặc vai trò, kiểm tra chính sách đó trên tài nguyên cụ thể.

### ID trong body không xác định danh tính người gọi

Không nhận userId, ownerId hoặc tenantId từ body rồi coi đó là actor hiện tại. Danh tính người gọi phải đến từ cơ chế xác thực đã được server kiểm chứng. Các ID mục tiêu trong body chỉ định tài nguyên cần thao tác và phải được authorization.

Khi tạo tài nguyên, server nên xác định owner/tenant từ actor đã xác thực hoặc từ ngữ cảnh nghiệp vụ đã được kiểm tra. Nếu API cho phép chỉ định owner khác, cần kiểm tra quyền đặc biệt rõ ràng.

### Không tiết lộ thông tin qua phản hồi

Cân nhắc phản hồi nhất quán cho tài nguyên không tồn tại và tài nguyên người gọi không có quyền truy cập. Một số API trả 404 cho cả hai trường hợp để không tiết lộ sự tồn tại của tài nguyên; API khác dùng 403 khi chính sách cho phép. Điều quan trọng là chọn chính sách rõ ràng và không vô tình tiết lộ dữ liệu qua thông báo lỗi, thời gian xử lý hoặc metadata.

## 8. Lưu trữ, index và quan hệ dữ liệu

Kiểu ID cần nhất quán từ API tới database. Tránh để cùng một ID khi thì là integer, khi thì là chuỗi, hoặc mỗi dịch vụ tự parse theo quy tắc riêng.

### Kiểu cột và constraint

- Dùng kiểu integer phù hợp với miền số; không lưu số lớn dưới dạng floating point.
- Dùng kiểu UUID gốc của database nếu có hỗ trợ, hoặc dạng nhị phân/chuỗi chuẩn với độ dài và collation được xác định.
- Với opaque ID, chọn độ dài cột, collation và quy tắc so sánh phù hợp với alphabet/case sensitivity.
- Đặt primary key hoặc unique constraint cho ID.
- Đặt foreign key để bảo đảm tham chiếu tới bản ghi tồn tại.
- Đặt index theo các truy vấn thực tế; cân nhắc kích thước index và thứ tự chèn nếu ID có đặc tính ngẫu nhiên hoặc theo thời gian.

Không dùng kiểu cột chuỗi có collation không phân biệt hoa thường nếu opaque ID phân biệt hoa thường. Ngược lại, với UUID, hãy thống nhất cách lưu và so sánh để chữ hoa/chữ thường không tạo ra hai biểu diễn cho cùng một định danh.

### ID nội bộ và ID public

Một số hệ thống giữ integer khóa chính nội bộ và thêm public ID cho API. Cách này có thể giảm lộ cấu trúc nội bộ và hỗ trợ di chuyển dữ liệu, nhưng tạo thêm quan hệ cần quản lý:

- Public ID phải unique và có index.
- Mapping giữa public ID và bản ghi nội bộ phải được bảo vệ.
- API chỉ trả public ID khi hợp đồng yêu cầu.
- Log và event cần ghi loại ID rõ ràng để tránh nhầm trường.
- Không để một endpoint vô tình nhận public ID ở nơi cần internal ID hoặc ngược lại.

Đặt tên field có ý nghĩa như userId, publicDocumentId hoặc internalRecordId; tránh dùng một trường id mơ hồ khi có nhiều namespace.

## 9. ID trong API, URL, log và event

### API contract

Công bố ID dưới đúng kiểu dữ liệu và định dạng:

~~~json
{
  "userId": "550e8400-e29b-41d4-a716-446655440000",
  "legacyRecordId": "9223372036854775000",
  "documentId": "doc_7Kp3mQ9rT2"
}
~~~

Ví dụ này dùng chuỗi cho cả ba ID để giữ biểu diễn chính xác và nhất quán qua các client. Một API có thể công bố integer JSON number nếu miền ID nằm trong giới hạn an toàn của mọi client được hỗ trợ; phải ghi rõ giới hạn đó.

Không âm thầm đổi kiểu giữa các phiên bản API. Nếu chuyển từ integer sang UUID hoặc opaque ID, hãy version hóa hoặc cung cấp giai đoạn tương thích, mapping và thời hạn ngừng hỗ trợ rõ ràng.

### URL path và query

Dùng router/framework để tạo URL và encode từng path segment hoặc query parameter bằng API chuẩn. Không nối ID chưa kiểm tra vào URL hoặc dùng phép replace thủ công. Với opaque ID, alphabet được giới hạn có thể giảm nhu cầu escaping, nhưng vẫn phải dùng API URL chuẩn.

Không đặt token bí mật hoặc thông tin cá nhân trong ID chỉ vì nó được truyền qua URL. URL có thể được lưu trong lịch sử, access log, analytics và referrer. Nếu một ID là capability token cấp quyền, hãy áp dụng chính sách token riêng: entropy cao, scope tối thiểu, hết hạn, thu hồi và hạn chế rò rỉ.

### Log và trace

Ghi ID ở dạng có cấu trúc và kèm tên trường/loại tài nguyên rõ ràng. Không ghi toàn bộ request tùy tiện. Nếu ID có thể chứa ký tự điều khiển theo hợp đồng, cần biểu diễn an toàn khi ghi log; tốt hơn là giới hạn alphabet của opaque ID.

ID không phải lúc nào cũng vô hại: ID có thể cho phép liên kết hoạt động của một người qua nhiều hệ thống. Hạn chế ghi ID cá nhân vào log không cần thiết, đặt quyền truy cập và thời hạn lưu phù hợp, và tránh đưa token cấp quyền vào trace.

### Event và message queue

Event nên công bố kiểu ID và phiên bản schema. Consumer phải parse lại theo hợp đồng, xác thực nguồn phát và xử lý idempotency. Không tin ID chỉ vì message đến từ queue; message có thể cũ, lặp hoặc được gửi bởi producer có lỗi.

Nếu event mang cả tenantId và resourceId, kiểm tra quan hệ giữa chúng khi consumer tải tài nguyên. Không lấy tenant từ payload làm bằng chứng quyền hạn nếu producer chưa được xác thực và chính sách chưa cho phép.

## 10. Lỗi thường gặp và cách xử lý

| Lỗi | Hậu quả | Kiểm soát |
|---|---|---|
| Parse bigint qua JavaScript Number | Mất độ chính xác, truy vấn nhầm ID | Truyền chuỗi thập phân hoặc dùng kiểu integer chính xác |
| Chấp nhận một phần chuỗi khi parse integer | Nhiều tầng hiểu cùng ID khác nhau | Kiểm tra toàn bộ cú pháp rồi parse nghiêm ngặt |
| Tự lowercase opaque ID | ID phân biệt hoa thường bị đổi hoặc va chạm | Giữ nguyên theo hợp đồng; chỉ normalize nếu quy định |
| Dùng UUID như secret | Lộ ID có thể dẫn tới truy cập trái phép nếu thiếu authorization | Kiểm tra quyền trên tài nguyên |
| Dùng timestamp hoặc counter làm opaque ID khó đoán | Enumeration và suy luận thời gian/tần suất tạo | Dùng CSPRNG hoặc thư viện ID phù hợp |
| Không có unique constraint | ID trùng khi có race condition hoặc lỗi generator | Đặt unique constraint và xử lý conflict |
| Tin tenantId trong request | Truy cập chéo tenant | Lấy actor từ authentication và kiểm tra scope |
| Trộn internal ID với public ID | Truy vấn nhầm namespace, lộ cấu trúc | Đặt tên rõ, kiểu riêng và mapping có kiểm soát |
| Decode URL nhiều lần | ID sau kiểm tra khác ID được sử dụng | Parse/decode đúng một lần ở tầng quy định |

## 11. Checklist thiết kế và review

Khi thêm một ID mới hoặc review endpoint nhận ID, hãy kiểm tra:

- [ ] Hợp đồng định nghĩa loại ID, kiểu trên wire, alphabet, độ dài và miền giá trị.
- [ ] Route, query, body và form được parse bằng quy tắc thống nhất; field lặp hoặc kiểu sai được từ chối.
- [ ] Integer ID được kiểm tra cú pháp toàn chuỗi, miền số, tràn số và độ chính xác của client.
- [ ] Integer 64-bit vượt giới hạn JavaScript safe integer được truyền dưới dạng chuỗi hoặc kiểu chính xác.
- [ ] UUID được parse bằng thư viện chuẩn, kiểm tra phiên bản nếu cần và chuẩn hóa theo một dạng.
- [ ] Opaque ID không bị trim, lowercase hoặc Unicode-normalize ngoài hợp đồng.
- [ ] Bộ sinh ID dùng nguồn phù hợp; unique constraint và foreign key được đặt ở database.
- [ ] ID không được dùng như bằng chứng xác thực hoặc quyền truy cập.
- [ ] Mọi truy vấn tài nguyên đều kiểm tra authorization và tenant/owner scope.
- [ ] API response chỉ trả ID và field được phép công khai; lỗi không làm lộ thông tin tài nguyên.
- [ ] URL được tạo bằng API chuẩn; log và event dùng field có cấu trúc, không để lộ token.
- [ ] Có kiểm thử cho giá trị sai định dạng, biên số, UUID không hợp lệ, case-sensitive opaque ID, ID không tồn tại và ID thuộc tenant khác.

## Kết luận

Integer ID, UUID và opaque identifier có đặc tính khác nhau về biểu diễn, lưu trữ và khả năng suy đoán. Hãy định nghĩa hợp đồng parse rõ ràng, kiểm tra miền và độ chính xác, chuẩn hóa đúng loại ID, và giữ kiểu dữ liệu nhất quán giữa API với database. Dù ID là chuỗi dài hay UUID ngẫu nhiên, authorization vẫn phải được thực hiện trên tài nguyên cụ thể và phạm vi tenant của người gọi. ID giúp tìm đúng đối tượng; nó không tự chứng minh ai được phép sử dụng đối tượng đó.
