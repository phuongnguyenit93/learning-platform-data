# Query parameter

Query parameter (tham số truy vấn) là các cặp tên và giá trị được truyền trong phần query của URL, thường đứng sau dấu hỏi chấm. Ứng dụng web dùng chúng để chọn bản ghi, lọc và sắp xếp dữ liệu, phân trang, tìm kiếm, chọn ngôn ngữ, điều khiển cách hiển thị hoặc truyền trạng thái giữa các trang.

Ví dụ, URL sau có ba query parameter:

~~~text
https://shop.example.test/products?category=books&page=2&sort=price
~~~

Trong đó, category, page và sort là tên tham số; books, 2 và price là giá trị. Các tham số này thường do trình duyệt, ứng dụng di động, đối tác hoặc một hệ thống tự động gửi tới máy chủ. Vì người gửi có thể thay đổi URL, query parameter phải được xem là dữ liệu đầu vào không đáng tin cậy.

Trong quản trị web attack surface, mỗi query parameter mở rộng cách người dùng có thể tác động tới hành vi ứng dụng. Một tham số có thể ảnh hưởng đến truy vấn cơ sở dữ liệu, lựa chọn tệp, URL đích, quyền truy cập, nội dung phản hồi, cache hoặc mức tiêu thụ tài nguyên. Bảo vệ tốt cần xác định rõ tham số nào được hỗ trợ, kiểu dữ liệu, giá trị hợp lệ, tác động của nó và kiểm soát ở phía máy chủ.

## 1. Cấu trúc và cách ứng dụng sử dụng query parameter

Phần query của URL bắt đầu sau dấu hỏi chấm và kết thúc trước fragment hoặc hết URL. Các cặp tên và giá trị thường được phân cách bằng dấu ampersand; dấu bằng phân tách tên với giá trị.

~~~text
/search?q=cloud+security&lang=vi&page=3
~~~

Một số đặc điểm cần hiểu:

- Một URL có thể chứa nhiều query parameter.
- Một tên tham số có thể xuất hiện nhiều lần.
- Giá trị có thể rỗng hoặc không có dấu bằng, tùy cách parser xử lý.
- Ký tự đặc biệt có thể được percent-encode.
- Dấu cộng có thể được diễn giải là dấu cách trong cách mã hóa form URL phổ biến; cách giải mã phụ thuộc định dạng và parser.
- Thứ tự tham số có thể được giữ lại hoặc chuẩn hóa bởi framework, proxy hay ứng dụng.
- Tên tham số có thể phân biệt chữ hoa/chữ thường hoặc không, tùy thành phần xử lý.

Ví dụ về một số mục đích phổ biến:

| Mục đích | Ví dụ tham số | Tác động tới ứng dụng |
|---|---|---|
| Tìm kiếm | q, keyword | Tạo điều kiện tìm kiếm và lọc dữ liệu |
| Phân trang | page, limit, cursor | Chọn phần dữ liệu được trả về |
| Sắp xếp | sort, order | Chọn trường và chiều sắp xếp |
| Lọc | status, category, from, to | Giới hạn tập bản ghi |
| Định danh | id, account, document | Chọn đối tượng cần xem hoặc cập nhật |
| Điều hướng | next, return, redirect | Chọn trang đích sau một thao tác |
| Tùy chọn hiển thị | lang, theme, format | Thay đổi ngôn ngữ hoặc định dạng phản hồi |
| Tích hợp | state, code, signature | Trao đổi trạng thái hoặc dữ liệu trong luồng tích hợp |

Không phải tham số nào cũng có cùng mức rủi ro. Tham số chọn màu giao diện thường ít nhạy cảm hơn tham số chọn tài khoản, URL đích, đường dẫn tệp hoặc câu truy vấn. Tuy nhiên, ngay cả tham số hiển thị cũng có thể gây vấn đề nếu giá trị được đưa trực tiếp vào HTML hoặc được dùng để chọn tài nguyên phía máy chủ.

## 2. Xác định query parameter trong attack surface

Để kiểm kê query parameter, cần hiểu endpoint, phương thức HTTP, người gọi, danh tính, quyền và dữ liệu mà tham số ảnh hưởng. Một tên tham số riêng lẻ không đủ mô tả rủi ro.

Với mỗi endpoint, ghi nhận:

- Hostname, route và HTTP method.
- Tên tham số và liệu tham số có bắt buộc hay không.
- Kiểu dữ liệu, định dạng, giới hạn độ dài và tập giá trị được hỗ trợ.
- Tham số có thể lặp lại hay chỉ được phép xuất hiện một lần.
- Giá trị mặc định khi tham số vắng mặt hoặc rỗng.
- Tác động tới dữ liệu, quyền, truy vấn, điều hướng hoặc kết nối bên ngoài.
- Danh tính và quyền cần có để sử dụng tham số.
- Cách kiểm tra, chuẩn hóa và xử lý lỗi ở phía máy chủ.
- Nguồn tài liệu như OpenAPI, mã nguồn, API gateway hoặc log.
- Owner và trạng thái hỗ trợ của endpoint.

Có thể lấy thông tin từ OpenAPI specification, route/controller trong mã nguồn, API gateway, WAF log, telemetry và tài liệu tích hợp. Log cho thấy tham số đã được gửi trong các request quan sát được; tài liệu và mã nguồn cho biết tham số dự kiến được hỗ trợ. Hai nguồn cần được đối chiếu vì tham số cũ có thể vẫn được client sử dụng hoặc endpoint có thể nhận tham số chưa được tài liệu hóa.

Không nên ghi lại giá trị chứa token, thông tin cá nhân hoặc bí mật trong inventory. Chỉ cần mô tả kiểu dữ liệu, mục đích, mức độ nhạy cảm và cách xử lý.

## 3. Query parameter là dữ liệu đầu vào không đáng tin cậy

Người dùng có thể sửa query string bằng thanh địa chỉ, developer tools, ứng dụng tự viết hoặc proxy. Do đó, không được dựa vào giao diện để bảo đảm giá trị hợp lệ.

Ví dụ, giao diện có thể chỉ hiển thị các lựa chọn status là open và closed. Nhưng người dùng vẫn có thể tự gửi một giá trị khác. Máy chủ phải kiểm tra lại giá trị, quyền và trạng thái nghiệp vụ trước khi thực hiện.

Nguyên tắc cơ bản:

1. Xác định tham số được phép cho từng endpoint.
2. Kiểm tra sự hiện diện và số lần xuất hiện.
3. Kiểm tra kiểu dữ liệu, định dạng, độ dài, phạm vi và tập giá trị.
4. Chuẩn hóa theo một quy tắc rõ ràng trước khi sử dụng.
5. Kiểm tra quyền truy cập đối với đối tượng được tham chiếu.
6. Dùng API an toàn hoặc truy vấn có tham số khi tương tác với hệ thống phía sau.
7. Giới hạn tài nguyên và thời gian xử lý.
8. Trả lỗi nhất quán, không để lộ thông tin nội bộ.

Validation phải diễn ra ở phía máy chủ tại ranh giới nhận dữ liệu. Kiểm tra ở JavaScript phía trình duyệt giúp cải thiện trải nghiệm nhưng không phải biện pháp bảo mật vì có thể bị bỏ qua.

## 4. Các rủi ro thường gặp

### 4.1. Injection vào truy vấn hoặc lệnh

Một tham số có thể được nối trực tiếp vào câu SQL, truy vấn NoSQL, biểu thức tìm kiếm, lệnh hệ điều hành hoặc ngôn ngữ truy vấn khác. Nếu ứng dụng trộn dữ liệu đầu vào với cấu trúc lệnh, giá trị do người dùng kiểm soát có thể làm thay đổi ý nghĩa thao tác.

Ví dụ thiết kế không an toàn:

~~~text
query = "SELECT * FROM products WHERE name = '" + userInput + "'"
~~~

Cách an toàn là dùng parameterized query hoặc API truy vấn có cấu trúc, để dữ liệu được truyền riêng với cú pháp. Nếu cần chọn tên cột hoặc chiều sắp xếp, các giá trị đó thường không thể được xử lý bằng bind parameter; hãy ánh xạ chúng qua allowlist cố định.

~~~text
allowedSort = {
  "price": "price",
  "name": "display_name",
  "created": "created_at"
}

sortColumn = allowedSort.get(sortInput, "created_at")
direction = "DESC" if orderInput == "desc" else "ASC"

query = "SELECT ... ORDER BY " + sortColumn + " " + direction
~~~

Ví dụ trên minh họa cách chỉ đưa vào cấu trúc truy vấn những giá trị đã được chọn từ allowlist do ứng dụng định nghĩa. Không ghép trực tiếp dữ liệu tùy ý từ request vào truy vấn.

### 4.2. Cross-site scripting (XSS)

Nếu giá trị query parameter được phản chiếu vào HTML, thuộc tính HTML, JavaScript hoặc nội dung trang mà không được encode theo đúng ngữ cảnh, ứng dụng có thể tạo ra XSS.

Biện pháp chính:

- Encode đầu ra theo ngữ cảnh HTML, attribute, JavaScript hoặc URL.
- Dùng template engine có cơ chế escaping an toàn theo mặc định.
- Tránh chèn chuỗi tùy ý vào DOM bằng API không an toàn.
- Không xem validation đầu vào là thay thế cho output encoding.
- Áp dụng Content Security Policy như một lớp phòng vệ bổ sung, không phải cách sửa lỗi render.

Một giá trị hợp lệ về mặt cú pháp vẫn có thể không an toàn khi đưa vào ngữ cảnh khác. Ví dụ, chuỗi tìm kiếm bình thường có thể chứa ký tự đặc biệt cần được encode khi hiển thị lại trên trang.

### 4.3. Server-side request forgery (SSRF) và URL điều hướng

Các tham số như url, target, callback, image hoặc webhook có thể khiến máy chủ truy cập một địa chỉ do người gửi lựa chọn. Nếu ứng dụng tải URL hoặc gọi tới địa chỉ không được kiểm soát, nó có thể bị lợi dụng để kết nối tới dịch vụ nội bộ hoặc đích không mong muốn.

Với chức năng cần truy cập URL:

- Ưu tiên danh sách hostname hoặc dịch vụ đích được phê duyệt.
- Chỉ cho phép scheme cần thiết, thường là HTTPS.
- Kiểm tra DNS và địa chỉ IP sau phân giải, bao gồm cả IPv4 và IPv6.
- Chặn địa chỉ loopback, link-local, private hoặc vùng nhạy cảm theo chính sách.
- Xử lý redirect một cách an toàn; không mặc định tin đích redirect.
- Đặt timeout, giới hạn kích thước phản hồi và số lần chuyển hướng.
- Dùng egress control để giới hạn nơi máy chủ có thể kết nối.

Với tham số redirect như next hoặc return, nên dùng route nội bộ hoặc mã định danh đích được ánh xạ phía máy chủ. Nếu cho phép URL tuyệt đối, cần kiểm tra chính xác scheme, hostname và cách chuẩn hóa để tránh open redirect.

### 4.4. Broken object-level authorization và IDOR

Tham số id, user, account hoặc document thường chọn một đối tượng. Việc người gọi đã đăng nhập không có nghĩa họ được phép truy cập mọi ID.

Máy chủ cần kiểm tra quyền trên chính đối tượng được yêu cầu, dựa trên danh tính, tenant, quan hệ sở hữu và chính sách nghiệp vụ. Không dựa vào việc ID khó đoán hoặc được ẩn khỏi giao diện.

Ví dụ, một request đọc đơn hàng phải xác minh người dùng hiện tại có quyền xem đơn hàng đó trong tenant tương ứng. Cùng một kiểm soát cần áp dụng cho thao tác cập nhật, xóa, xuất hoặc tải tệp.

### 4.5. Parameter pollution và cách diễn giải không nhất quán

Một query string có thể chứa cùng tên tham số nhiều lần:

~~~text
/items?role=user&role=admin
~~~

Các framework hoặc thành phần trung gian có thể chọn giá trị đầu tiên, giá trị cuối cùng, kết hợp thành mảng hoặc từ chối request. Nếu proxy, WAF, cache và ứng dụng diễn giải khác nhau, một lớp có thể kiểm tra giá trị này trong khi lớp khác sử dụng giá trị khác.

Cách xử lý:

- Quy định rõ tham số nào được phép lặp lại.
- Với tham số đơn trị, từ chối request có nhiều giá trị.
- Dùng cùng quy tắc parsing ở gateway và ứng dụng khi có thể.
- Chuẩn hóa trước khi kiểm tra chữ ký, cache key hoặc quyền.
- Kiểm thử các trường hợp tham số lặp, tham số rỗng và thứ tự khác nhau.

Không âm thầm chọn một giá trị khi hợp đồng API quy định tham số đơn trị nhưng request lại gửi nhiều giá trị.

### 4.6. Rò rỉ dữ liệu qua URL

Query parameter có thể xuất hiện trong:

- Browser history và bookmark.
- Access log, proxy log, WAF log và analytics.
- Header Referer khi người dùng điều hướng sang trang khác.
- Screenshot, ticket, chat hoặc tài liệu hỗ trợ.
- Cache của trình duyệt hoặc proxy tùy cấu hình.

Không đặt mật khẩu, access token, session identifier, mã xác thực dùng một lần hoặc dữ liệu nhạy cảm trong URL. Dùng header Authorization, cookie với thuộc tính bảo vệ phù hợp hoặc request body theo thiết kế giao thức. Nếu URL chứa mã tham chiếu nhạy cảm, giới hạn thời hạn, phạm vi sử dụng và tránh ghi lại giá trị nguyên bản trong log.

### 4.7. Denial of service và tiêu thụ tài nguyên

Các tham số page, limit, query, fields, expand, regex hoặc filter có thể làm tăng chi phí xử lý. Giá trị quá lớn, truy vấn quá rộng, biểu thức phức tạp hoặc nhiều bộ lọc kết hợp có thể gây tải cao.

Cần áp dụng:

- Giới hạn page size và tổng số bản ghi.
- Giới hạn độ dài chuỗi và số lượng tham số.
- Timeout cho truy vấn và thao tác bên ngoài.
- Rate limiting theo danh tính, client hoặc endpoint.
- Giới hạn độ sâu và độ phức tạp cho GraphQL hoặc bộ lọc lồng nhau.
- Index và truy vấn phù hợp với mẫu sử dụng.
- Giới hạn số trường hoặc quan hệ được mở rộng trong một request.

Không chỉ kiểm tra mỗi tham số riêng lẻ. Sự kết hợp của nhiều tham số có thể tạo ra truy vấn rất tốn kém.

## 5. Thiết kế validation theo kiểu dữ liệu

Validation nên được định nghĩa như hợp đồng rõ ràng cho từng endpoint. Một tham số cần có kiểu, phạm vi, định dạng và hành vi khi không hợp lệ.

| Kiểu tham số | Kiểm soát nên áp dụng | Ví dụ |
|---|---|---|
| Integer | Parse nghiêm ngặt, giới hạn min/max, từ chối overflow | page từ 1 đến 1000 |
| Boolean | Chỉ chấp nhận các biểu diễn được quy định | true hoặc false |
| Enum | Allowlist giá trị được hỗ trợ | status là open, closed hoặc pending |
| Date/time | Định dạng rõ, timezone và kiểm tra khoảng thời gian | ISO 8601 |
| Identifier | Kiểm tra định dạng và authorization trên đối tượng | UUID hợp lệ và đúng tenant |
| Search string | Giới hạn độ dài, chuẩn hóa, truy vấn có tham số | q tối đa 200 ký tự |
| Sort field | Ánh xạ allowlist sang cột nội bộ | price, name, created |
| URL | Kiểm tra scheme, host, IP, redirect và egress policy | Chỉ host đối tác được duyệt |
| Cursor | Kiểm tra cấu trúc, chữ ký nếu có và quyền gắn với cursor | Cursor gắn với truy vấn và user |
| Field selection | Allowlist trường có thể trả về | id, name, status |

Validation cần xác định cả trường hợp thiếu, rỗng, null, sai kiểu, vượt giới hạn và xuất hiện nhiều lần. Tránh tự động ép kiểu quá rộng nếu có thể dẫn tới diễn giải khác nhau giữa các thành phần.

## 6. Encoding, decoding và canonicalization

URL encoding biểu diễn ký tự đặc biệt trong query string bằng dạng percent-encoded. Server hoặc framework sẽ giải mã trước khi ứng dụng sử dụng giá trị. Nếu các lớp giải mã khác số lần hoặc theo thứ tự khác nhau, kiểm tra bảo mật có thể áp dụng trên một giá trị trong khi logic nghiệp vụ nhận một giá trị khác.

Các nguyên tắc:

- Dùng một parser URL chuẩn của framework được duy trì.
- Xác định rõ encoding được hỗ trợ và quy tắc giải mã.
- Không tự giải mã lặp lại nhiều lần.
- Chuẩn hóa Unicode và chữ hoa/chữ thường khi hợp đồng tham số yêu cầu.
- Kiểm tra giá trị sau bước canonicalization được định nghĩa.
- Tránh để proxy, WAF và ứng dụng dùng các quy tắc parsing xung đột.
- Với chữ ký request, thống nhất cách sắp xếp, encode và biểu diễn tham số trước khi tính chữ ký.

Không nên chuẩn hóa tùy tiện mọi giá trị. Ví dụ, chữ hoa/chữ thường có thể có ý nghĩa với một mã định danh hoặc dữ liệu tìm kiếm. Quy tắc canonicalization phải phù hợp với ý nghĩa của từng tham số và được dùng nhất quán trong kiểm tra quyền, cache và xác thực chữ ký.

## 7. Query parameter và cache

Cache có thể sử dụng URL hoặc một phần query string để tạo cache key. Nếu cache bỏ qua tham số ảnh hưởng tới nội dung phản hồi, hai request khác nhau có thể nhận cùng một bản cache. Điều này có thể dẫn đến dữ liệu sai hoặc lộ dữ liệu giữa người dùng.

Cần xác định:

- Tham số nào thực sự ảnh hưởng tới nội dung response.
- Tham số nào được đưa vào cache key.
- Thứ tự và encoding của tham số có được chuẩn hóa không.
- Response có phụ thuộc vào cookie, Authorization hoặc tenant không.
- Nội dung cá nhân hoặc nhạy cảm có được cache hay cần no-store.
- CDN, reverse proxy và ứng dụng có cùng cách diễn giải cache key không.

Không cache response có dữ liệu riêng tư theo một key chung. Với nội dung phụ thuộc danh tính, phải thiết kế cache theo ngữ cảnh bảo mật hoặc tắt cache ở lớp không thể bảo đảm cách ly.

Cũng cần xem xét cache poisoning khi tham số không được đưa vào cache key nhưng lại ảnh hưởng đến response hoặc header. Chỉ cho phép cache các tham số đã được hiểu rõ và có chính sách rõ ràng.

## 8. Thiết kế query parameter an toàn

Một hợp đồng tham số tốt giúp client sử dụng API nhất quán và giúp server kiểm soát đầu vào.

Mỗi tham số nên mô tả:

| Thuộc tính | Câu hỏi |
|---|---|
| Name | Tên tham số là gì và có quy tắc đặt tên nào? |
| Purpose | Tham số điều khiển hành vi nào? |
| Type | Kiểu dữ liệu chính xác là gì? |
| Required | Có bắt buộc không? |
| Cardinality | Được phép xuất hiện một lần hay nhiều lần? |
| Default | Giá trị mặc định khi vắng mặt là gì? |
| Constraints | Độ dài, phạm vi, định dạng hoặc enum nào được chấp nhận? |
| Sensitivity | Có chứa dữ liệu cá nhân, bí mật hoặc định danh nhạy cảm không? |
| Authorization impact | Có chọn đối tượng hoặc thay đổi phạm vi dữ liệu không? |
| Side effects | Có gây truy cập mạng, truy vấn nặng hoặc thay đổi trạng thái không? |
| Error behavior | Server phản hồi thế nào khi giá trị không hợp lệ? |

Ví dụ hợp đồng cho endpoint danh sách đơn hàng:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /orders:
    get:
      parameters:
        - name: status
          in: query
          required: false
          schema:
            type: string
            enum: [open, paid, cancelled]
        - name: page
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 1000
            default: 1
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: sort
          in: query
          required: false
          schema:
            type: string
            enum: [created, total]
      responses:
        '200':
          description: A page of orders
~~~

Đây là ví dụ rút gọn về hợp đồng API. Ứng dụng vẫn phải kiểm tra quyền truy cập đơn hàng ở phía máy chủ. Việc khai báo enum hoặc giới hạn trong OpenAPI không tự thực thi validation nếu framework hoặc code không áp dụng.

## 9. Logging và giám sát query parameter

Log giúp phát hiện tham số bất thường, lạm dụng và lỗi tích hợp. Tuy nhiên, ghi toàn bộ query string có thể làm lộ token, mã xác thực, email hoặc dữ liệu cá nhân.

Nên ưu tiên log metadata:

- Endpoint và method.
- Tên tham số đã được phép.
- Kết quả validation: accepted, rejected hoặc normalized.
- Loại lỗi và mã phản hồi.
- Danh tính client hoặc request ID theo chính sách.
- Dấu hiệu tham số lặp hoặc không được hỗ trợ.
- Kích thước request và thời gian xử lý.
- Nhóm rủi ro hoặc rule phát hiện đã kích hoạt.

Không log giá trị nhạy cảm nguyên bản. Có thể bỏ qua, redact hoặc mask theo schema. Với định danh cần truy vết, dùng mã nội bộ hoặc hash có kiểm soát thay vì ghi trực tiếp thông tin cá nhân nếu không cần thiết.

Cảnh báo nên tập trung vào hành vi có ý nghĩa, chẳng hạn:

- Tỷ lệ cao request chứa tham số không được hỗ trợ.
- Tham số đơn trị xuất hiện nhiều lần.
- Page size hoặc độ dài tìm kiếm vượt giới hạn.
- Giá trị redirect hoặc URL đích không nằm trong allowlist.
- Lỗi authorization tăng bất thường trên tham số định danh.
- Tỷ lệ request bị từ chối tăng theo một client hoặc endpoint.
- Thay đổi đột ngột trong phân bố giá trị hoặc độ dài tham số.

## 10. Kiểm thử bảo mật query parameter

Kiểm thử cần thực hiện trong môi trường và phạm vi được phép, ưu tiên test tự động trên hợp đồng API và kiểm thử tích hợp.

Các nhóm tình huống:

1. **Kiểu và phạm vi:** chuỗi ở nơi cần số, số âm, số quá lớn, overflow, giá trị rỗng và định dạng sai.
2. **Cardinality:** tham số đơn bị lặp, tham số nhiều giá trị, thứ tự tham số khác nhau.
3. **Encoding:** ký tự percent-encoded, Unicode, dấu cộng, ký tự phân cách và dữ liệu được giải mã.
4. **Injection:** xác minh dữ liệu được truyền qua API truy vấn có tham số và không thay đổi cấu trúc lệnh.
5. **Output encoding:** kiểm tra giá trị được phản chiếu vào HTML hoặc DOM được encode đúng ngữ cảnh.
6. **Authorization:** thay ID hoặc tenant để xác nhận server kiểm tra quyền trên từng đối tượng.
7. **Redirect và URL fetch:** xác minh chỉ đích được phê duyệt mới được sử dụng.
8. **Cache:** kiểm tra các tham số ảnh hưởng response có được phản ánh trong cache key và dữ liệu riêng tư không bị chia sẻ.
9. **Resource limits:** page size, filter complexity, số lượng trường và timeout đều có giới hạn.
10. **Error handling:** lỗi không tiết lộ SQL, stack trace, đường dẫn nội bộ, secret hoặc thông tin cấu hình.

Mỗi test nên ghi endpoint, method, tham số, điều kiện trước, kết quả mong đợi, kết quả thực tế và bằng chứng. Không kiểm tra trên hệ thống ngoài phạm vi hoặc gửi payload có thể gây tác động ngoài dự kiến.

## 11. Ví dụ rà soát một endpoint tìm kiếm

Giả sử ứng dụng có endpoint:

~~~text
GET /api/v1/documents?q=contract&page=1&limit=20&sort=created
~~~

Endpoint này có thể có các rủi ro khác nhau theo từng tham số:

- q ảnh hưởng tới truy vấn tìm kiếm và có thể phản chiếu trong giao diện.
- page và limit ảnh hưởng tới chi phí truy vấn và số lượng dữ liệu trả về.
- sort có thể tác động tới cấu trúc truy vấn nếu được ghép trực tiếp.
- Endpoint trả về document có thể tạo rủi ro IDOR nếu phạm vi tenant không được kiểm tra.

Nhóm phát triển và bảo mật xác định hợp đồng:

- q là chuỗi có giới hạn độ dài và được truyền qua API tìm kiếm an toàn.
- page là số nguyên từ 1 đến giới hạn được quy định.
- limit có giá trị tối đa để ngăn truy vấn quá lớn.
- sort chỉ nhận các trường đã được allowlist và được ánh xạ sang tên cột nội bộ.
- Danh sách document luôn được lọc theo tenant và quyền của người gọi.
- Kết quả hiển thị q được encode theo ngữ cảnh.
- Log chỉ lưu tên tham số, kết quả validation và request ID; không ghi dữ liệu nhạy cảm.
- Cache không dùng chung response riêng tư giữa các danh tính.

Sau khi triển khai, nhóm kiểm thử các trường hợp sai kiểu, tham số lặp, giá trị vượt giới hạn, sort không hợp lệ và ID thuộc tenant khác. Kết quả được ghi lại cùng bằng chứng, sau đó catalog API được cập nhật nếu hợp đồng tham số thay đổi.

## 12. Sai lầm thường gặp

- **Tin dữ liệu từ trình duyệt:** bỏ qua validation phía máy chủ.
- **Chỉ kiểm tra cú pháp:** giá trị hợp lệ về định dạng vẫn có thể không được phép theo nghiệp vụ hoặc quyền.
- **Nối chuỗi truy vấn:** tạo injection khi tham số thay đổi cấu trúc lệnh.
- **Chỉ kiểm tra đăng nhập:** không kiểm tra quyền trên đối tượng được chọn bởi ID.
- **Cho phép redirect tùy ý:** biến tham số điều hướng thành open redirect hoặc SSRF.
- **Bỏ qua tham số lặp:** proxy và ứng dụng có thể hiểu request khác nhau.
- **Giải mã nhiều lần:** tạo chênh lệch giữa giá trị được kiểm tra và giá trị được sử dụng.
- **Ghi query string đầy đủ:** làm lộ token và dữ liệu nhạy cảm trong log hoặc analytics.
- **Không giới hạn truy vấn:** tạo điều kiện cho tiêu thụ tài nguyên quá mức.
- **Cache thiếu ngữ cảnh:** có thể trả nội dung của người dùng này cho người dùng khác.
- **Chỉ dựa vào OpenAPI:** tài liệu khai báo không thay thế kiểm tra ở runtime.

## 13. Checklist thực hành

Khi thiết kế hoặc rà soát query parameter, hãy kiểm tra:

- [ ] Mỗi endpoint có danh sách tham số được hỗ trợ và mục đích rõ ràng không?
- [ ] Kiểu, định dạng, độ dài, phạm vi, giá trị mặc định và cardinality đã được định nghĩa chưa?
- [ ] Server có validation và canonicalization nhất quán không?
- [ ] Tham số được dùng trong truy vấn có được parameterize hoặc ánh xạ qua allowlist không?
- [ ] Giá trị phản chiếu ra HTML hoặc DOM có output encoding đúng ngữ cảnh không?
- [ ] Tham số URL, redirect hoặc callback có giới hạn đích và kiểm soát SSRF không?
- [ ] Tham số chọn ID có kiểm tra authorization trên từng đối tượng và tenant không?
- [ ] Tham số lặp và encoding khác nhau có được xử lý nhất quán giữa gateway và ứng dụng không?
- [ ] Query có giới hạn page size, độ dài, độ phức tạp, timeout và rate không?
- [ ] Cache key phản ánh các tham số ảnh hưởng response và bảo vệ dữ liệu riêng tư không?
- [ ] Log có tránh lưu token, cookie và dữ liệu nhạy cảm trong query string không?
- [ ] Có test cho giá trị sai, tham số lặp, authorization, injection, redirect và resource limits không?
- [ ] Hợp đồng API và inventory được cập nhật khi tham số thay đổi không?

Query parameter là một phần quan trọng của web attack surface vì chúng cho phép client tác động tới dữ liệu, quyền và luồng xử lý của ứng dụng. Khi từng tham số có hợp đồng rõ ràng, được xác thực và chuẩn hóa nhất quán, được dùng an toàn trong hệ thống phía sau và được kiểm tra quyền theo ngữ cảnh, tổ chức có thể giảm các rủi ro injection, XSS, SSRF, IDOR, rò rỉ dữ liệu và tiêu thụ tài nguyên quá mức.
