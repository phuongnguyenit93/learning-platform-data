# JSON response

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của JSON response và xác định các điểm tạo, biến đổi, cache và tiêu thụ dữ liệu phản hồi.
- Thiết kế response contract có schema rõ ràng, chỉ chứa trường cần thiết cho use case.
- Ngăn lộ dữ liệu nhạy cảm và kiểm tra quyền ở cấp object, tenant và property trước khi serialize.
- Phân biệt JSON serialization với HTML encoding và xử lý an toàn khi đưa dữ liệu JSON vào browser.
- Cấu hình Content-Type, CORS, CSRF protection, cache và các HTTP header phù hợp.
- Xử lý lỗi, pagination, dữ liệu lớn và versioning mà không làm lộ thông tin nội bộ.
- Kiểm thử JSON response trong phạm vi được phê duyệt và theo dõi thay đổi của response contract.

## 1. JSON response trong output và browser attack surface

JSON (JavaScript Object Notation) là định dạng dữ liệu phổ biến để API trao đổi thông tin với browser, mobile app, service và hệ thống tích hợp. JSON response thường được tạo từ dữ liệu nghiệp vụ rồi serialize thành chuỗi JSON và gửi qua HTTP.

Ví dụ, API hồ sơ có thể trả về tên hiển thị, ngôn ngữ và ảnh đại diện của người dùng. API đơn hàng có thể trả về mã đơn, danh sách sản phẩm, trạng thái và tổng tiền. Response là một phần của attack surface vì nó quyết định dữ liệu nào rời khỏi server, ai có thể nhận dữ liệu và client sẽ diễn giải dữ liệu đó như thế nào.

Một response được serialize hợp lệ vẫn có thể không an toàn. Nó có thể chứa trường nội bộ, dữ liệu của tenant khác, token hoặc thông tin cá nhân không cần thiết. Khi browser đưa giá trị JSON vào DOM sai cách, nội dung có thể trở thành HTML hoặc script. Nếu response bị cache sai phạm vi, dữ liệu riêng tư có thể được trả cho người dùng khác.

Bề mặt tấn công của JSON response bao gồm:

- Controller, handler và serializer tạo response.
- DTO, schema, field mapping và logic lọc dữ liệu.
- Quyết định authorization trước khi trả object.
- HTTP status, Content-Type và response headers.
- CORS, cookie, CSRF và chính sách cross-origin.
- Browser code parse JSON rồi render dữ liệu.
- Cache ở browser, proxy, CDN và API gateway.
- Error handler, pagination, export và endpoint trả dữ liệu lớn.
- Logging, tracing, analytics và hệ thống lưu response.

### 1.1. JSON không tự động an toàn

JSON là định dạng dữ liệu, không phải cơ chế bảo mật. JSON parser chuẩn không tự thực thi giá trị string như JavaScript. Tuy nhiên, ứng dụng có thể biến dữ liệu thành nội dung chủ động khi đưa nó vào HTML, dùng eval hoặc gán vào DOM bằng API diễn giải markup.

Cần tách ba bước:

1. **Data authorization:** quyết định dữ liệu nào người gọi được phép nhận.
2. **Serialization:** chuyển dữ liệu đã được chọn thành JSON theo schema.
3. **Client-side handling:** browser hoặc consumer parse và sử dụng giá trị theo đúng ngữ cảnh.

Kiểm soát một bước không thay thế kiểm soát các bước còn lại.

## 2. Response contract và schema

Response contract xác định cấu trúc, kiểu dữ liệu, ý nghĩa và quy tắc tương thích của dữ liệu API trả về. Mỗi endpoint nên có contract rõ thay vì serialize trực tiếp toàn bộ object nội bộ.

### 2.1. Thiết kế response DTO

Dùng DTO hoặc response model riêng cho từng use case. DTO chỉ chứa các trường được phép xuất hiện trong response. Tránh serialize trực tiếp domain entity, ORM model hoặc object có nhiều thuộc tính nội bộ.

Ví dụ, response hồ sơ công khai có thể gồm:

~~~json
{
  "id": "usr_7f31",
  "displayName": "Nguyen An",
  "avatarUrl": "https://cdn.example.test/avatar/7f31",
  "locale": "vi-VN"
}
~~~

Các trường như password hash, reset token, internal note, fraud score, permission flags hoặc credential không nên xuất hiện trong DTO này.

### 2.2. Allowlist field

Xác định rõ field được trả cho từng endpoint. Nếu thêm thuộc tính mới vào domain model, response không nên tự động bao gồm thuộc tính đó.

Có thể phân loại field:

- Public: có thể hiển thị cho mọi người.
- User-private: chỉ chủ thể hoặc vai trò được phép xem.
- Tenant-private: chỉ người thuộc tenant tương ứng.
- Restricted: chỉ nhóm đặc quyền hoặc use case cụ thể.
- Secret: không được trả qua API thông thường.

Field classification cần được ghi trong schema hoặc tài liệu contract và được review khi thay đổi.

### 2.3. Kiểu dữ liệu và tính nhất quán

Xác định rõ kiểu của từng field:

- ID dùng định dạng ổn định và không thay đổi ý nghĩa theo endpoint.
- Timestamp dùng chuẩn ISO 8601 với timezone rõ, thường là UTC.
- Boolean không nên được trả lúc là true/false, lúc là chuỗi.
- Enum có danh sách giá trị và quy tắc mở rộng.
- Null và field vắng mặt cần có semantics rõ.
- Số tiền cần kiểu biểu diễn chính xác theo currency và precision.

JavaScript Number chỉ biểu diễn chính xác số nguyên tới giới hạn an toàn 2^53 - 1. Với số nguyên lớn như database ID hoặc số tiền ở đơn vị nhỏ, cân nhắc chuỗi hoặc định dạng decimal rõ ràng để tránh mất chính xác ở client.

### 2.4. Unknown field và schema evolution

Client có thể bỏ qua field mới nếu contract cho phép mở rộng; server không nên thay đổi kiểu hoặc ý nghĩa field hiện có mà không có kế hoạch tương thích.

Ghi rõ:

- Field bắt buộc và tùy chọn.
- Kiểu dữ liệu và format.
- Enum và default.
- Nullability.
- Phiên bản API hoặc schema.
- Hành vi khi field bị loại bỏ hoặc đổi tên.

Không dùng tên field chung chung khiến client diễn giải khác nhau theo thời gian.

## 3. Data minimization và ngăn lộ thông tin

Nguyên tắc quan trọng nhất của JSON response là chỉ trả dữ liệu cần thiết cho mục đích của endpoint. Mọi field được trả đều có thể bị ghi lại, cache, sao chép hoặc hiển thị ở client.

### 3.1. Những dữ liệu không nên trả

Tùy use case, cần loại trừ:

- Password, password hash và password reset token.
- Access token, refresh token, API key, client secret và private key.
- Session ID hoặc cookie value.
- Internal notes, fraud signals và moderation metadata.
- Stack trace, filesystem path, database query và connection detail.
- Dữ liệu cá nhân không liên quan tới chức năng.
- Thông tin của user hoặc tenant khác.
- Internal role hoặc feature flag có thể làm lộ logic quản trị.
- Dữ liệu chưa được phép công khai hoặc chưa qua bước kiểm duyệt.

Không dựa vào việc client “không hiển thị” field để bảo vệ dữ liệu. Nếu field có trong response, người dùng có thể xem nó qua developer tools hoặc network proxy.

### 3.2. Field-level authorization

Một user có thể được phép xem một object nhưng không được xem mọi thuộc tính của object đó. Ví dụ, nhân viên có thể xem tên và trạng thái đơn hàng nhưng không được xem địa chỉ thanh toán hoặc thông tin xác thực.

Xác định quyền ở cấp property khi cần. Có thể dùng response DTO khác nhau cho owner, support agent, auditor và administrator. Không tạo một response đầy đủ rồi trông chờ frontend ẩn field.

### 3.3. Tenant isolation

Khi API phục vụ nhiều tenant, dữ liệu phải được lọc theo tenant context đã xác thực. Không lấy tenant ID do client gửi làm nguồn có thẩm quyền nếu chưa kiểm tra quyền.

Trước khi serialize:

- Xác định principal và tenant từ context đáng tin cậy.
- Truy vấn object trong phạm vi tenant hoặc kiểm tra quan hệ ownership.
- Áp dụng field-level policy.
- Chỉ đưa object đã được phép vào response.
- Kiểm tra các quan hệ lồng nhau và dữ liệu liên kết.

Một response danh sách có thể lộ dữ liệu chéo tenant ngay cả khi endpoint chi tiết đã kiểm tra ownership.

### 3.4. BOLA và excessive data exposure

Broken Object Level Authorization (BOLA) xảy ra khi người gọi truy cập object ngoài quyền. Excessive data exposure xảy ra khi API trả nhiều dữ liệu hơn nhu cầu và để client tự lọc.

Hai vấn đề có thể xuất hiện cùng nhau. Hãy lọc dữ liệu tại server, kiểm tra quyền theo object và field, rồi mới serialize response.

## 4. Serialization an toàn

Serializer chuyển object hoặc DTO thành JSON. Dùng thư viện chuẩn thay vì nối chuỗi JSON thủ công.

### 4.1. Không tự ghép chuỗi JSON

Không tạo response bằng cách nối string từ input:

~~~javascript
// Không an toàn: input có thể làm hỏng cấu trúc hoặc chèn nội dung ngoài ý muốn.
const body = '{"displayName":"' + userInput + '"}';
~~~

Dùng serializer chuẩn:

~~~javascript
// Serializer xử lý escape ký tự theo cú pháp JSON.
const body = JSON.stringify({
  displayName: userInput
});
~~~

JSON serializer xử lý các ký tự cần thiết cho cú pháp JSON. Nó không quyết định người dùng có được phép nhận field hay dữ liệu có an toàn khi đưa vào HTML hay không.

### 4.2. Serializer và object nội bộ

Không serialize toàn bộ object chỉ vì thư viện hỗ trợ. Một object có thể chứa property ẩn, lazy-loaded relation, getter hoặc metadata nội bộ. Một số serializer gọi getter hoặc hook trong quá trình tạo output.

Tạo response DTO rõ ràng, kiểm tra field và tránh side effect trong quá trình serialize.

### 4.3. Chu kỳ tham chiếu và object graph

Object graph có thể chứa tham chiếu vòng hoặc quan hệ lồng sâu. Serializer có thể lỗi, lặp vô hạn hoặc tạo response lớn. Xác định cách biểu diễn quan hệ: dùng ID tham chiếu, nested object có giới hạn hoặc endpoint riêng.

Không serialize toàn bộ graph của ORM entity. Chỉ truy xuất và trả các relation cần thiết.

### 4.4. Null, số và ngày giờ

Thống nhất cách biểu diễn null, field vắng mặt, số decimal, timezone và độ chính xác. Tránh chuyển số tiền qua floating point nếu nghiệp vụ yêu cầu độ chính xác. Client và server cần cùng hiểu semantics của timestamp và currency.

## 5. JSON response và browser rendering

JSON response thường được browser parse rồi đưa dữ liệu vào giao diện. XSS có thể xảy ra ở bước sử dụng dữ liệu, không nhất thiết ở bước server serialize.

### 5.1. DOM-based và stored XSS

Một giá trị như display name, comment hoặc tên tệp có thể được trả hợp lệ trong JSON. Nếu frontend gán giá trị đó vào innerHTML, browser có thể diễn giải nó như markup.

Ưu tiên:

- Dùng textContent hoặc API đặt text an toàn khi chỉ cần hiển thị văn bản.
- Dùng framework binding có escaping mặc định.
- Tránh API render HTML thô hoặc tắt escaping.
- Nếu cần rich HTML, sanitize bằng thư viện được duy trì với allowlist tag và attribute.
- Kiểm tra cả dữ liệu từ API, local storage, URL và message event.
- Áp dụng Content Security Policy như lớp phòng vệ bổ sung.

### 5.2. JSON không phải HTML

Một chuỗi JSON hợp lệ không nên được đưa trực tiếp vào vị trí HTML và giả định browser sẽ coi mọi thứ là dữ liệu. Khi nhúng JSON vào script block hoặc HTML attribute, cần xử lý theo quy tắc của ngữ cảnh đó.

Tốt nhất tải JSON qua API và parse bằng response.json(). Nếu bắt buộc nhúng dữ liệu vào HTML, dùng serializer hoặc framework hỗ trợ safe JSON embedding, escape các ký tự có thể kết thúc script element như dấu nhỏ hơn trong chuỗi kết thúc script, và không tự nối chuỗi.

### 5.3. Không dùng eval

Không dùng eval, Function constructor hoặc cơ chế tương tự để parse JSON. Dùng JSON.parse hoặc response.json() và xử lý lỗi parse. Eval biến dữ liệu thành code và mở rộng attack surface không cần thiết.

### 5.4. URL từ JSON

Nếu response chứa URL do người dùng hoặc đối tác cung cấp, frontend cần kiểm tra scheme và destination trước khi điều hướng hoặc tạo link. Tránh gán URL không tin cậy vào các sink có thể thực thi như javascript URL. Dùng allowlist cho host hoặc scheme nếu use case yêu cầu.

## 6. Content-Type và HTTP response headers

### 6.1. Content-Type

JSON API nên trả Content-Type phù hợp, thường là application/json. Không trả JSON dưới dạng text/html chỉ vì client cũ mong đợi. Content-Type chính xác giúp browser và intermediary diễn giải response theo đúng định dạng.

### 6.2. X-Content-Type-Options

Có thể dùng header:

~~~http
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff
~~~

nosniff yêu cầu browser không tự suy đoán MIME type theo nội dung trong những ngữ cảnh được hỗ trợ. Nó bổ sung cho Content-Type chính xác; không thay thế output encoding hoặc authorization.

### 6.3. Content negotiation

Nếu API hỗ trợ nhiều representation, kiểm tra Accept header và trả đúng content type. Không để một endpoint có thể chuyển từ JSON sang HTML hoặc định dạng khác mà không có hợp đồng rõ.

Nếu không hỗ trợ representation được yêu cầu, trả lỗi phù hợp. Không âm thầm trả HTML login page cho API đang mong JSON vì frontend có thể parse lỗi hoặc xử lý sai.

### 6.4. Response status

Dùng status code nhất quán:

- 200 cho request thành công có response body.
- 201 cho resource được tạo.
- 202 cho tác vụ được chấp nhận và xử lý bất đồng bộ.
- 204 khi thành công nhưng không có response body.
- 400 cho request không hợp lệ theo contract.
- 401 khi thiếu hoặc credential không hợp lệ.
- 403 khi đã xác thực nhưng không đủ quyền.
- 404 khi resource không tồn tại hoặc policy không muốn tiết lộ sự tồn tại.
- 429 khi vượt giới hạn.
- 5xx cho lỗi server.

Không trả 200 với body chứa lỗi nghiệp vụ không nhất quán nếu client cần dựa vào status để xử lý.

## 7. CORS, CSRF và JSON hijacking

### 7.1. CORS là gì?

Cross-Origin Resource Sharing (CORS) là cơ chế browser dùng để quyết định JavaScript từ một origin có được phép đọc response từ origin khác hay không. CORS chủ yếu điều khiển việc chia sẻ response cho browser; nó không phải cơ chế xác thực và không ngăn mọi request cross-site được gửi đi.

### 7.2. Cấu hình CORS

- Chỉ allow origin cần thiết.
- Không phản chiếu Origin bất kỳ vào Access-Control-Allow-Origin.
- Không dùng wildcard origin với credentialed request.
- Nếu cho phép credentials, xác định origin cụ thể và kiểm soát cookie.
- Chỉ cho phép method và header cần thiết.
- Trả Vary: Origin khi response phụ thuộc Origin.
- Kiểm soát preflight và không coi preflight là authorization.
- Không cho phép origin của môi trường thử nghiệm truy cập dữ liệu production.

CORS policy cần được review khi thêm frontend, partner domain hoặc subdomain mới.

### 7.3. CSRF với cookie authentication

Nếu browser tự gửi cookie để xác thực API, request thay đổi trạng thái có thể chịu CSRF. Cần áp dụng CSRF token hoặc cơ chế tương đương, cookie SameSite phù hợp và kiểm tra Origin/Referer theo policy.

Không dựa vào CORS như lớp CSRF duy nhất. Một số request đơn giản có thể được gửi cross-site dù response không được JavaScript đọc. Server vẫn phải xác minh yêu cầu thay đổi trạng thái.

### 7.4. JSON hijacking

JSON hijacking là nhóm vấn đề lịch sử liên quan tới browser xử lý response JSON nhạy cảm trong một số ngữ cảnh cross-site, đặc biệt với các endpoint GET trả array hoặc dữ liệu có thể truy cập bằng cookie. Browser hiện đại đã thay đổi nhiều cơ chế, nhưng API vẫn cần kiểm tra threat model của client và chính sách cookie.

Biện pháp:

- Không trả dữ liệu nhạy cảm cho request không có authorization hợp lệ.
- Dùng CSRF protection phù hợp với cookie-authenticated API.
- Tránh JSONP cho dữ liệu riêng tư.
- Không dựa vào prefix chống JSON hijacking như lớp bảo vệ duy nhất.
- Thiết lập Content-Type đúng và không trả JSON nhạy cảm dưới dạng executable JavaScript.
- Xem xét SameSite cookie và CORS theo kiến trúc.

### 7.5. JSONP

JSONP bọc dữ liệu trong lời gọi hàm JavaScript và có thể được thực thi khi tải bằng script tag. Không dùng JSONP cho API nhạy cảm. Ưu tiên CORS với JSON response chuẩn và authorization phù hợp.

## 8. Cache và dữ liệu nhạy cảm

JSON response có thể được lưu ở browser cache, reverse proxy, CDN, API gateway hoặc service worker. Cache sai key hoặc sai policy có thể làm dữ liệu của một user được trả cho user khác.

### 8.1. Cache-Control

Với response chứa dữ liệu nhạy cảm hoặc theo người dùng, cân nhắc:

~~~http
Cache-Control: private, no-store
~~~

no-store yêu cầu cache không lưu response theo semantics HTTP. private ngăn shared cache lưu response. Với dữ liệu công khai có thể cache, đặt max-age và policy rõ.

Không dùng một header cache chung cho mọi endpoint. Phân loại response theo độ nhạy cảm và tính cá nhân hóa.

### 8.2. Shared cache và CDN

Nếu response được cache ở shared cache, cache key phải phản ánh các yếu tố ảnh hưởng tới representation. Tuy nhiên, không nên dựa vào cache key phức tạp để bảo vệ response riêng tư nếu có thể tắt shared caching.

Kiểm tra:

- CDN có cache Authorization response hay không.
- Cookie có được đưa vào cache key không.
- Query parameter nào ảnh hưởng nội dung.
- Vary header có đúng không.
- Purge khi quyền hoặc dữ liệu thay đổi.
- Service worker có lưu response nhạy cảm không.

### 8.3. ETag và conditional request

ETag có thể giúp client cache representation và gửi If-None-Match. Với dữ liệu riêng tư, ETag không thay thế authorization. Server cần kiểm tra quyền trước khi trả 304 hoặc xác nhận representation vẫn hợp lệ theo user hiện tại.

Tránh ETag dễ đoán hoặc được dùng làm bearer secret. Không đưa dữ liệu nhạy cảm vào ETag.

### 8.4. Cache và token

Không đưa access token, refresh token hoặc session secret vào response body để client cache tùy tiện. Nếu API trả credential theo use case, phải xác định nơi lưu, thời hạn và chính sách cache rõ ràng.

## 9. Error response an toàn

Error response cũng là JSON output và có thể làm lộ thông tin.

### 9.1. Không trả chi tiết nội bộ

Tránh trả:

- Stack trace và exception class.
- SQL query, tên bảng và database connection detail.
- Filesystem path, internal hostname và IP.
- Secret, token, cookie hoặc key.
- Debug configuration và phiên bản dependency không cần thiết.
- Dữ liệu của object mà người gọi không có quyền xem.

### 9.2. Cấu trúc lỗi nhất quán

Có thể dùng cấu trúc theo Problem Details for HTTP APIs, với type, title, status, detail và instance khi phù hợp. Detail chỉ nên chứa thông tin cần cho client; mã lỗi nội bộ và correlation ID giúp support tra cứu log.

Ví dụ minh họa:

~~~json
{
  "type": "https://api.example.test/problems/validation",
  "title": "Request không hợp lệ",
  "status": 400,
  "detail": "Một hoặc nhiều trường không đáp ứng yêu cầu.",
  "instance": "/v1/profile"
}
~~~

Không trả giá trị input nhạy cảm trong thông báo lỗi. Không phản chiếu nội dung do user gửi mà không encode khi frontend hiển thị lỗi.

### 9.3. Enumeration

Lỗi khác nhau có thể tiết lộ account, email hoặc resource tồn tại hay không. Với endpoint nhạy cảm, cân nhắc response nhất quán để giảm khả năng enumeration trong khi vẫn hỗ trợ xử lý hợp lệ.

Không che giấu mọi lỗi bằng một status chung nếu điều đó làm client không thể xử lý; xác định ranh giới thông tin được phép tiết lộ.

## 10. Pagination, filtering và response lớn

Endpoint danh sách thường trả nhiều record. Nếu không giới hạn, response có thể làm lộ dữ liệu rộng hoặc tiêu tốn tài nguyên.

### 10.1. Page size và giới hạn

- Đặt page size mặc định và tối đa.
- Giới hạn số filter, sort và field selection.
- Không cho client yêu cầu toàn bộ dữ liệu không giới hạn.
- Giới hạn độ sâu nested relation.
- Kiểm tra authorization trên từng record.
- Dùng streaming hoặc export job cho dữ liệu lớn.
- Giới hạn thời gian truy vấn và kích thước response.

### 10.2. Cursor pagination

Cursor có thể chứa vị trí tiếp tục trong tập kết quả. Cursor cần được tạo và xác minh ở server; không chứa dữ liệu nhạy cảm hoặc quyền tùy ý.

Ràng buộc cursor với filter, sort, tenant và principal phù hợp. Nếu client sửa cursor, server phải từ chối hoặc xử lý theo contract. Cursor opaque không thay thế authorization trên từng record.

### 10.3. Field selection

Một số API cho client chọn field. Đây là tính năng cần kiểm soát vì có thể tạo đường truy cập tới thuộc tính nội bộ.

Chỉ cho phép field trong allowlist theo role và use case. Không dùng reflection để serialize mọi property được yêu cầu. Field selection không được vượt qua field-level authorization.

### 10.4. Nested response

Nested object giúp giảm số request nhưng có thể tạo response quá rộng. Giới hạn relation được include, độ sâu và số record lồng nhau. Kiểm tra quyền trên từng relation; quyền đọc parent không tự động bao gồm quyền đọc mọi child object.

## 11. Compression và side-channel

HTTP compression giảm băng thông nhưng có thể tạo rủi ro side-channel trong một số thiết kế. Nếu response chứa secret và đồng thời phản chiếu input do attacker kiểm soát trong cùng vùng nén, độ dài compressed response có thể làm lộ thông tin qua nhiều lần quan sát.

Đánh giá:

- Response có chứa CSRF token, secret hoặc dữ liệu xác thực không?
- Attacker có thể điều khiển nội dung phản chiếu trong cùng response không?
- Có thể quan sát kích thước response qua nhiều request không?
- Compression có cần thiết cho endpoint đó không?

Với response nhạy cảm có nguy cơ, cân nhắc tắt compression hoặc tách secret khỏi dữ liệu do attacker điều khiển. TLS bảo vệ nội dung trên đường truyền nhưng không loại bỏ mọi side-channel dựa trên kích thước.

Không tắt compression toàn hệ thống một cách máy móc; đánh giá theo loại response và khả năng quan sát.

## 12. Versioning và compatibility

JSON response contract thay đổi theo thời gian khi thêm, đổi hoặc bỏ field. Thay đổi không tương thích có thể khiến client xử lý sai, hiển thị dữ liệu sai hoặc vô tình bỏ qua kiểm soát.

Quản lý:

- API version hoặc schema version.
- Quy tắc thêm field tùy chọn.
- Quy trình deprecate và remove field.
- Thay đổi enum và default.
- Kiểu số, ngày giờ và nullability.
- Client cũ và thời gian chuyển đổi.
- Contract test giữa producer và consumer.

Không thay đổi ý nghĩa field mà giữ nguyên tên và kiểu nếu client có thể dựa vào semantics cũ. Thay đổi dữ liệu nhạy cảm hoặc field quyền cần security review.

## 13. Logging, monitoring và privacy

### 13.1. Sự kiện cần ghi

- Endpoint, method, status code và correlation ID.
- Actor, client và tenant đã xác minh.
- Response schema/version và loại representation.
- Quyết định field-level authorization ở mức cần thiết.
- Cache status, CORS decision và response size.
- Error category và thời gian xử lý.
- Sự kiện export hoặc trả dữ liệu nhạy cảm.
- Thay đổi response DTO, serializer hoặc policy.

Không mặc định ghi toàn bộ response body. JSON có thể chứa PII, thông tin tài chính, access token hoặc dữ liệu khách hàng. Nếu cần lưu bằng chứng, dùng kho kiểm soát truy cập, redaction và retention rõ ràng.

### 13.2. Dấu hiệu cần cảnh báo

- Response chứa field nhạy cảm ngoài schema.
- Một user truy cập số lượng lớn object hoặc tenant khác.
- Response size tăng đột biến.
- API trả dữ liệu cá nhân qua shared cache.
- CORS allowlist thay đổi ngoài quy trình.
- Error response có stack trace hoặc path nội bộ.
- Một client liên tục yêu cầu field hoặc relation không được phép.
- Tỷ lệ 304 hoặc cache hit bất thường trên endpoint cá nhân hóa.
- Browser report hoặc telemetry phát hiện DOM XSS liên quan dữ liệu API.

### 13.3. Ứng phó sự cố lộ dữ liệu

1. Xác định endpoint, field, tenant, actor và khoảng thời gian.
2. Giữ log, response schema/version, cache configuration và bằng chứng truy cập.
3. Tắt hoặc giới hạn endpoint/field bị lộ nếu cần.
4. Purge cache hoặc CDN theo phạm vi; kiểm tra browser/service worker cache nếu phù hợp.
5. Đánh giá người dùng và dữ liệu bị ảnh hưởng.
6. Thu hồi credential nếu response làm lộ token hoặc secret.
7. Sửa DTO, authorization, serializer hoặc cache policy.
8. Kiểm thử lại bằng principal thuộc nhiều role/tenant.
9. Cập nhật inventory và quy trình review response contract.

## 14. Kiểm thử JSON response có phạm vi

Kiểm thử cần xác định rõ API, endpoint, môi trường, role, tenant, loại dữ liệu và client. Chỉ dùng account và dữ liệu thử nghiệm được phê duyệt.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Field allowlist | Response của từng role | Chỉ có field được phép |
| Sensitive data | Password hash, token, secret, internal note | Không xuất hiện |
| Object authorization | Truy vấn object ngoài quyền | Bị từ chối hoặc không tiết lộ theo policy |
| Tenant isolation | List/detail có dữ liệu tenant khác | Không có record chéo tenant |
| Property authorization | User được xem object nhưng không được xem field nhạy cảm | Field bị loại hoặc che theo policy |
| Serialization | Ký tự đặc biệt, Unicode, null và số lớn | JSON hợp lệ, semantics nhất quán |
| Browser rendering | Dữ liệu được đưa vào DOM | Không diễn giải text không tin cậy thành HTML/script |
| Content-Type | JSON endpoint | application/json và header phù hợp |
| CORS | Origin không được phép hoặc credentialed request | Không được cấp quyền đọc ngoài policy |
| CSRF | Cookie-authenticated state-changing request | Có CSRF control |
| Cache | Response riêng tư qua CDN/proxy/browser | Không bị shared cache phân phối sai |
| Error response | Lỗi parser/database/authentication | Không lộ stack trace hoặc dữ liệu nội bộ |
| Pagination | Page size, cursor và field selection | Có giới hạn, cursor được ràng buộc |
| Resource limits | Response lớn hoặc nested sâu | Bị giới hạn an toàn |
| Compression | Secret cùng nội dung attacker-controlled | Được đánh giá side-channel |
| Logging | Response chứa PII/token | Không log raw body hoặc secret |
| Versioning | Client cũ và schema mới | Tương thích theo contract |

### 14.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thêm field, nested relation hoặc endpoint mới.
- Thay serializer, DTO hoặc ORM mapping.
- Thay đổi role, tenant hoặc field-level policy.
- Thay đổi CORS, cookie, CSRF hoặc authentication.
- Bật CDN, cache, ETag hoặc service worker.
- Thêm field selection, filtering, export hoặc pagination.
- Thay error handler hoặc API version.
- Thay cách frontend đưa JSON vào DOM.

Mỗi phát hiện cần liên kết endpoint, field, actor, tenant, schema version, bằng chứng, owner và kết quả xác minh lại.

## 15. Ví dụ: JSON response cho hồ sơ khách hàng

Giả sử một ứng dụng có API trả thông tin hồ sơ. Người dùng cuối được xem thông tin cá nhân của họ; nhân viên hỗ trợ được xem một tập field hạn chế khi có nhiệm vụ hợp lệ.

### 15.1. Contract theo vai trò

Response cho người dùng có thể gồm:

- ID hồ sơ.
- Tên hiển thị.
- Email đã xác minh.
- Ngôn ngữ.
- Ảnh đại diện.

Response cho support agent có thể thêm trạng thái tài khoản và thời điểm tạo, nếu policy cho phép. Không trả password hash, reset token, internal risk score hoặc private note.

### 15.2. Luồng xử lý

1. Xác thực principal và xác định tenant.
2. Truy vấn hồ sơ trong phạm vi tenant và quan hệ ownership.
3. Xác định role/use case và field policy.
4. Map dữ liệu sang DTO riêng.
5. Serialize bằng JSON serializer chuẩn.
6. Trả Content-Type application/json và cache policy phù hợp.
7. Frontend parse JSON và render text bằng binding an toàn.
8. Ghi audit event mà không lưu raw response body.

### 15.3. Kiểm soát theo lớp

| Lớp | Kiểm soát |
|---|---|
| Identity | Principal và tenant context được xác minh |
| Authorization | Object-level và property-level policy |
| DTO | Field allowlist theo use case |
| Serialization | Serializer chuẩn, kiểu và format rõ |
| HTTP | Content-Type, nosniff, status và cache policy |
| Browser | Parse JSON, text binding, không dùng innerHTML tùy tiện |
| Cross-origin | CORS allowlist và CSRF control khi dùng cookie |
| Operations | Audit, redaction, monitoring và cache purge |

### 15.4. Kết quả mong đợi

Người dùng chỉ nhận field thuộc hồ sơ và quyền của họ. Support agent chỉ nhận field cần cho nhiệm vụ. Frontend không diễn giải dữ liệu văn bản thành script. Response riêng tư không bị shared cache lưu hoặc phân phối cho người dùng khác.

## 16. Sai lầm thường gặp

- **Serialize toàn bộ domain object:** vô tình trả field nội bộ hoặc quan hệ không cần thiết.
- **Để frontend tự lọc dữ liệu nhạy cảm:** field đã gửi qua network vẫn có thể bị xem.
- **Kiểm tra quyền ở trang nhưng không ở API:** endpoint có thể được gọi trực tiếp.
- **Chỉ kiểm tra quyền trên parent:** relation lồng nhau có thể thuộc tenant khác.
- **Ghép chuỗi JSON thủ công:** tạo lỗi escape hoặc cấu trúc không hợp lệ.
- **Coi JSON là HTML-safe:** đưa JSON vào innerHTML hoặc script context không an toàn.
- **Dùng eval để parse response:** biến dữ liệu thành code.
- **Trả JSON dưới Content-Type sai:** browser/intermediary có thể diễn giải ngoài dự kiến.
- **Cấu hình CORS phản chiếu mọi Origin:** mở rộng quyền đọc response ngoài policy.
- **Coi CORS là CSRF protection:** request có thể được gửi dù response không được đọc.
- **Cache response riêng tư ở CDN:** dữ liệu một user có thể tới user khác.
- **Trả error chi tiết:** lộ schema, path, query hoặc secret.
- **Không giới hạn pagination:** cho phép trích xuất dữ liệu và gây tải lớn.
- **Log toàn bộ response:** tạo bản sao dữ liệu nhạy cảm ngoài kiểm soát.
- **Dùng ETag thay authorization:** conditional request vẫn cần kiểm tra quyền.

## 17. Checklist rà soát JSON response

- [ ] Mỗi endpoint có response contract và owner rõ.
- [ ] Response DTO tách khỏi domain/ORM entity.
- [ ] Field được allowlist theo role, tenant và use case.
- [ ] Không trả password hash, token, secret, internal note hoặc dữ liệu không cần thiết.
- [ ] Object-level và property-level authorization được thực hiện ở server.
- [ ] Nested relation được kiểm tra quyền và tenant riêng.
- [ ] JSON được tạo bằng serializer chuẩn, không nối chuỗi thủ công.
- [ ] Kiểu số, timestamp, nullability và enum có semantics rõ.
- [ ] Browser parse JSON bằng parser chuẩn, không dùng eval.
- [ ] Dữ liệu hiển thị trong DOM được encode theo ngữ cảnh.
- [ ] Không đưa JSON vào HTML/script context bằng cách nối chuỗi.
- [ ] Content-Type là application/json và nosniff được cân nhắc.
- [ ] CORS dùng allowlist; credentialed request không kết hợp wildcard origin.
- [ ] CSRF được xử lý nếu API dựa trên cookie authentication.
- [ ] JSONP không được dùng cho dữ liệu nhạy cảm.
- [ ] Cache-Control phù hợp; response riêng tư không vào shared cache.
- [ ] ETag/304 không bỏ qua authorization.
- [ ] Error response không lộ stack trace, secret hoặc dữ liệu ngoài quyền.
- [ ] Pagination, field selection, nested depth và response size có giới hạn.
- [ ] Compression side-channel được đánh giá cho response nhạy cảm.
- [ ] Log có thể truy vết nhưng không lưu raw response hoặc PII không cần thiết.
- [ ] Contract và security test được chạy sau thay đổi.

## Kết luận

JSON response là ranh giới dữ liệu đi từ server tới browser hoặc consumer khác. Một response an toàn cần trả đúng field cho đúng principal, tenant và use case; serialize bằng thư viện chuẩn; dùng Content-Type, cache và CORS phù hợp; đồng thời bảo đảm browser xử lý dữ liệu theo đúng ngữ cảnh. CORS không thay thế authorization hoặc CSRF protection, JSON serialization không thay thế output encoding, và cache không thay thế kiểm tra quyền. Khi response contract, field policy, browser handling, logging và kiểm thử được quản lý cùng nhau, tổ chức có thể giảm lộ dữ liệu, XSS và truy cập chéo qua output API.

