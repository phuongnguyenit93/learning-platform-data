# HTTP method

Một endpoint web không chỉ được xác định bằng URL. Cùng một đường dẫn có thể hỗ trợ nhiều hành động tùy theo HTTP method mà client gửi. Ví dụ, GET có thể đọc đơn hàng, POST có thể tạo đơn mới, PATCH có thể cập nhật một phần thông tin và DELETE có thể yêu cầu xóa tài nguyên. Vì vậy, khi kiểm kê bề mặt tấn công web, cần ghi nhận tổ hợp method, path, host, phiên bản API, danh tính và quyền tương ứng.

**HTTP method** mô tả ý định của client đối với tài nguyên được định danh bởi request target. Danh sách method được hỗ trợ xác định những hành động mà endpoint có thể thực hiện, đồng thời ảnh hưởng đến cách trình duyệt, proxy, cache, gateway và ứng dụng xử lý yêu cầu. Một method bị cấu hình sai, được mở rộng ngoài nhu cầu hoặc được kiểm soát quyền không nhất quán có thể tạo ra điểm vào và đường tấn công mới.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, rà soát HTTP method là một phần của việc kiểm kê endpoint và đánh giá web attack surface. Mục tiêu là biết mỗi route hỗ trợ hành động nào, hành động đó có cần xác thực và phân quyền ra sao, các lớp trung gian có xử lý nhất quán không và phương thức nào cần tắt hoặc giới hạn.

## 1. HTTP method là gì?

HTTP method là token nằm trong request line hoặc pseudo-header tương ứng của giao thức HTTP, thể hiện hành động client muốn thực hiện trên tài nguyên. Trong HTTP/1.1, một request thường có dạng:

~~~~http
GET /api/v1/orders/123 HTTP/1.1
Host: shop.example.test
Accept: application/json
~~~~

Trong ví dụ này, GET là method, còn /api/v1/orders/123 là request target. Máy chủ định tuyến request theo method và target, sau đó áp dụng xác thực, phân quyền, xử lý nghiệp vụ và trả response.

Method là một phần của định danh hành vi endpoint. Hai request tới cùng một path nhưng dùng method khác nhau có thể thực hiện thao tác và yêu cầu quyền hoàn toàn khác nhau. Do đó, inventory chỉ liệt kê URL mà không ghi method sẽ bỏ sót một phần quan trọng của bề mặt tấn công.

### Các thuộc tính ngữ nghĩa quan trọng

HTTP định nghĩa một số thuộc tính ngữ nghĩa cho method:

- **Safe:** phương thức được định nghĩa là chỉ đọc hoặc không yêu cầu thay đổi trạng thái nghiệp vụ của máy chủ. Các tác động phụ như ghi log hoặc cập nhật bộ đếm truy cập vẫn có thể xảy ra.
- **Idempotent:** gửi cùng một request nhiều lần có cùng hiệu quả dự kiến trên trạng thái máy chủ như gửi một lần. Response của từng lần gọi không nhất thiết giống nhau.
- **Cacheable:** response có thể được lưu cache theo ngữ nghĩa HTTP và các chỉ thị cache áp dụng. Điều này không có nghĩa mọi response của method đó đều được cache.

Safe và idempotent là ngữ nghĩa giao thức, không phải bằng chứng rằng endpoint được triển khai an toàn. Một endpoint GET được viết sai có thể vẫn thay đổi dữ liệu; một endpoint PUT idempotent vẫn có thể cho phép ghi đè tài nguyên nếu thiếu phân quyền.

## 2. Các method phổ biến và ý nghĩa bảo mật

| Method | Mục đích thường gặp | Safe | Idempotent | Điểm cần rà soát |
|---|---|---:|---:|---|
| GET | Lấy representation hoặc dữ liệu của tài nguyên | Có | Có | Không thực hiện thay đổi nghiệp vụ; kiểm tra quyền đọc và dữ liệu trả về |
| HEAD | Như GET nhưng chỉ trả metadata của response, không có response body | Có | Có | Header có thể tiết lộ kích thước, trạng thái, cache hoặc metadata |
| POST | Gửi dữ liệu để xử lý, tạo tài nguyên hoặc kích hoạt hành động | Không | Không được bảo đảm | Xác thực, phân quyền, chống lặp, CSRF, validation và rate limit |
| PUT | Tạo hoặc thay thế trạng thái tài nguyên tại URI đích | Không | Có | Quyền ghi/ghi đè, phạm vi đối tượng, validation và cập nhật đồng thời |
| PATCH | Áp dụng thay đổi một phần lên tài nguyên | Không | Không được bảo đảm | Quyền theo trường, loại patch, validation và tác động của request lặp |
| DELETE | Yêu cầu xóa tài nguyên được định danh | Không | Có | Quyền xóa, xác nhận nghiệp vụ, xử lý phụ thuộc và khôi phục |
| OPTIONS | Hỏi các tùy chọn giao tiếp được hỗ trợ | Có | Có | Phản hồi Allow, CORS preflight và thông tin cấu hình bị lộ |
| TRACE | Phản hồi lại request để chẩn đoán đường đi | Có theo ngữ nghĩa HTTP | Có | Có thể làm lộ header hoặc thông tin xác thực; thường nên tắt nếu không cần |
| CONNECT | Yêu cầu tạo tunnel tới đích qua proxy | Không | Không | Có thể mở đường tunnel; chỉ bật trên proxy và đích được phép |

Một số ứng dụng còn dùng method mở rộng hoặc method do giao thức khác định nghĩa. WebDAV có các method như PROPFIND, PROPPATCH, MKCOL, COPY, MOVE, LOCK và UNLOCK. Nếu dịch vụ không cần WebDAV, không nên để các method này hoạt động ngoài dự kiến. Nếu cần, phải kiểm soát quyền và phạm vi tài nguyên tương ứng.

### GET và HEAD

GET được dùng để đọc representation của tài nguyên. Theo ngữ nghĩa HTTP, GET là safe và idempotent. Hệ thống không nên dùng GET để thực hiện thao tác như xóa tài khoản, phê duyệt giao dịch hoặc thay đổi cấu hình. Nếu thay đổi được kích hoạt qua GET, trình duyệt, crawler, prefetcher hoặc hệ thống cache có thể gọi URL ngoài ý định của người dùng.

HEAD tương tự GET nhưng response không có body. Nó hữu ích để kiểm tra metadata như status, content type, content length hoặc cache headers. HEAD cũng cần được kiểm soát quyền phù hợp; không nên cho phép HEAD tiết lộ metadata của tài nguyên mà caller không được phép biết.

### POST

POST thường dùng để gửi dữ liệu cho tài nguyên xử lý, tạo đối tượng hoặc kích hoạt hành động. POST không được bảo đảm idempotent theo ngữ nghĩa chung. Client có thể gửi lại request sau timeout và vô tình tạo nhiều giao dịch nếu ứng dụng không có cơ chế chống lặp.

Với các hành động quan trọng như thanh toán, hoàn tiền, tạo đơn hoặc gửi lời mời, cần xác định cách xử lý request lặp, ví dụ idempotency key, mã giao dịch duy nhất hoặc kiểm tra trạng thái trước khi thực hiện.

### PUT và PATCH

PUT thường thay thế trạng thái tài nguyên tại URI đích hoặc tạo tài nguyên tại URI đó nếu thiết kế cho phép. Một request PUT giống nhau được lặp lại có cùng hiệu quả dự kiến, nhưng quyền ghi và phạm vi thay thế vẫn cần được kiểm soát.

PATCH áp dụng thay đổi một phần. Ngữ nghĩa idempotency của PATCH phụ thuộc vào loại patch và cách triển khai; không nên mặc định rằng mọi PATCH đều an toàn khi gửi lại. Cần kiểm tra từng trường có thể thay đổi, quyền trên từng trường và khả năng cập nhật thuộc tính nhạy cảm như role, owner, trạng thái thanh toán hoặc quyền truy cập.

### DELETE

DELETE yêu cầu xóa quan hệ hoặc tài nguyên tại URI đích. Method được định nghĩa là idempotent, nhưng response có thể khác nhau giữa lần đầu và lần sau. Việc lặp lại request không nên tạo thêm tác động ngoài ý muốn.

Rà soát DELETE cần xác định quyền xóa, kiểm tra owner hoặc tenant, tác động tới tài nguyên phụ thuộc, chính sách lưu giữ dữ liệu và khả năng phục hồi. Không dùng một kiểm tra quyền ở giao diện người dùng thay cho kiểm tra phía máy chủ.

### OPTIONS, TRACE và CONNECT

OPTIONS cho phép client hỏi các tùy chọn giao tiếp mà tài nguyên hoặc server hỗ trợ. Response có thể chứa header Allow. OPTIONS cũng được trình duyệt dùng trong CORS preflight để hỏi server có chấp nhận một cross-origin request với method và header dự kiến hay không.

TRACE là method chẩn đoán, có thể phản hồi lại thông tin request. Nếu không có nhu cầu vận hành rõ ràng, nên tắt TRACE để giảm nguy cơ làm lộ header hoặc thông tin nhạy cảm.

CONNECT được dùng để thiết lập tunnel qua proxy, thường cho kết nối TLS tới đích. Chỉ proxy có vai trò phù hợp mới nên hỗ trợ CONNECT, với chính sách giới hạn đích, port và danh tính. Một web application thông thường không nên vô tình xử lý CONNECT như một chức năng công khai.

## 3. Vì sao method là một phần của attack surface?

Mỗi method có thể làm thay đổi khả năng mà endpoint cung cấp:

- Một route chỉ dự kiến đọc dữ liệu có thể vô tình cho phép PUT hoặc DELETE.
- Một method quản trị có thể được bật ở upstream dù gateway chỉ công bố GET.
- Một method PATCH có thể cho phép thay đổi trường nhạy cảm mà giao diện không hiển thị.
- Một endpoint GET có thể gây thay đổi trạng thái, tạo rủi ro CSRF hoặc bị crawler kích hoạt.
- Một method mở rộng có thể được bật bởi module hoặc framework nhưng không được ghi trong inventory.
- Các lớp proxy, WAF, gateway và backend có thể hiểu method khác nhau, tạo ra lỗ hổng kiểm soát hoặc định tuyến.

Rà soát method giúp xác định bề mặt hành động thực tế thay vì chỉ biết đường dẫn. Điều này quan trọng khi lập phạm vi kiểm thử, đánh giá quyền, thiết kế WAF policy và kiểm tra thay đổi sau release.

## 4. Xây dựng HTTP method inventory

Với mỗi endpoint, ghi nhận method được hỗ trợ ở từng lớp và trạng thái của method. Các trường đề xuất:

| Trường | Nội dung |
|---|---|
| Endpoint ID | Mã định danh của endpoint |
| Host và path | Hostname, base path, route và API version |
| Method | GET, POST, PUT, PATCH, DELETE, OPTIONS hoặc method mở rộng |
| Chức năng | Hành động nghiệp vụ hoặc mục đích giao thức |
| Trạng thái | Enabled, disabled, blocked, unsupported hoặc unknown |
| Mức phơi bày | Internet-facing, partner-facing, internal hoặc management |
| Xác thực | Anonymous, session, token, mutual TLS hoặc cơ chế khác |
| Phân quyền | Vai trò, tenant, đối tượng và trường có thể thao tác |
| Dữ liệu | Request body, response data và phân loại dữ liệu |
| Idempotency | Cách xử lý request lặp và khóa chống lặp nếu có |
| CSRF/CORS | Cơ chế chống CSRF và chính sách cross-origin phù hợp |
| Lớp xử lý | CDN, WAF, API gateway, reverse proxy, application server và upstream |
| Bằng chứng | OpenAPI, cấu hình route, log, kết quả kiểm thử và thời điểm xác minh |
| Owner | Nhóm kỹ thuật và chủ sở hữu nghiệp vụ |

Nên phân biệt:

- **Declared methods:** method được khai báo trong API specification, framework route hoặc tài liệu thiết kế.
- **Allowed methods at edge:** method mà CDN, WAF, gateway hoặc reverse proxy cho phép.
- **Accepted methods at application:** method mà ứng dụng và upstream thực sự xử lý.
- **Observed methods:** method xuất hiện trong log hoặc telemetry trong một khoảng thời gian.

Các danh sách này có thể khác nhau. Một method không xuất hiện trong log chưa chắc không được hỗ trợ; một method bị gateway chặn vẫn có thể được upstream chấp nhận nếu có đường truy cập trực tiếp.

### Ví dụ inventory

| Endpoint | Method | Hành động | Quyền cần kiểm tra |
|---|---|---|---|
| /api/v1/orders | GET | Liệt kê đơn của người dùng | Chỉ đọc đơn thuộc tenant và tài khoản hiện tại |
| /api/v1/orders | POST | Tạo đơn | Tạo đơn trong tenant hiện tại; chống request lặp |
| /api/v1/orders/{id} | GET | Xem chi tiết đơn | Kiểm tra quyền truy cập đối tượng |
| /api/v1/orders/{id} | PATCH | Cập nhật một phần | Chỉ cho phép trường được nghiệp vụ phê duyệt |
| /api/v1/orders/{id} | DELETE | Hủy hoặc xóa đơn theo chính sách | Quyền hủy, trạng thái đơn và audit log |
| /api/v1/admin/users | POST | Tạo người dùng quản trị | Vai trò đặc quyền, phê duyệt và ghi nhận thao tác |

Đây là ví dụ minh họa. Method và quyền thực tế phải lấy từ thiết kế, cấu hình và hành vi đã xác minh của hệ thống.

## 5. Xác thực và phân quyền theo từng method

Không nên gắn một kết luận “endpoint đã xác thực” cho toàn bộ path nếu từng method có chức năng và quyền khác nhau. GET có thể cho phép người dùng đã đăng nhập đọc dữ liệu của chính họ, trong khi DELETE cần quyền cao hơn hoặc điều kiện trạng thái riêng.

Với từng tổ hợp method và route, hãy xác minh:

1. Có cho phép truy cập ẩn danh không? Nếu có, dữ liệu và hành động được giới hạn thế nào?
2. Danh tính được xác thực ở gateway, ứng dụng hay cả hai?
3. Quyền được kiểm tra theo vai trò, tenant, đối tượng và thao tác ra sao?
4. Có kiểm tra quyền ở phía máy chủ cho mọi request, kể cả khi giao diện không hiển thị nút tương ứng?
5. Có thuộc tính nào chỉ một số vai trò được sửa qua PATCH hoặc PUT không?
6. DELETE có cần xác nhận trạng thái, phê duyệt hoặc kiểm tra quan hệ phụ thuộc không?
7. OPTIONS có tiết lộ thông tin nhạy cảm hoặc danh sách chức năng không cần công khai không?
8. Method quản trị có bị giới hạn theo nguồn mạng hoặc danh tính mạnh hơn không?

Kiểm tra quyền phải thực hiện ở phía máy chủ. Việc ẩn nút Delete trong giao diện không ngăn người dùng gửi request DELETE trực tiếp. Tương tự, API specification hoặc tài liệu nội bộ không phải là cơ chế thực thi quyền.

### Phân quyền theo đối tượng và trường

Với API nhiều tenant, cần kiểm tra quyền truy cập đối tượng ở từng method. Người dùng có thể được phép GET đơn của họ nhưng không được GET đơn của tenant khác; có thể được PATCH địa chỉ giao hàng nhưng không được PATCH giá trị hoàn tiền hoặc trạng thái thanh toán.

Một ma trận quyền giúp phát hiện khoảng trống:

| Vai trò | GET | POST | PUT/PATCH | DELETE |
|---|---|---|---|---|
| Người dùng | Đọc tài nguyên được sở hữu | Tạo tài nguyên trong phạm vi của mình | Sửa trường được phép | Hủy nếu nghiệp vụ cho phép |
| Nhân viên hỗ trợ | Đọc dữ liệu theo nhiệm vụ | Tạo yêu cầu hỗ trợ | Sửa trường được giao | Không xóa dữ liệu nghiệp vụ nếu không được cấp quyền |
| Quản trị nghiệp vụ | Đọc trong phạm vi quản lý | Tạo theo chức năng | Sửa theo chính sách | Xóa hoặc hủy theo phê duyệt |
| Service identity | Chỉ đọc tài nguyên cần thiết | Tạo sự kiện hoặc tài nguyên được giao | Chỉ sửa thuộc tính cần thiết | Không cấp quyền xóa nếu không cần |

Ma trận này là điểm bắt đầu để xác định quyền cần có. Quyền cụ thể phải dựa trên nghiệp vụ, dữ liệu và mô hình phân quyền của hệ thống.

## 6. Method confusion giữa gateway, proxy và backend

Một request thường đi qua nhiều lớp trước khi tới ứng dụng. Mỗi lớp có thể áp dụng allowlist, route matching, xác thực hoặc biến đổi request. Nếu các lớp không thống nhất, attacker có thể tìm cách khiến một method bị chặn ở lớp ngoài nhưng được chấp nhận ở lớp trong.

Các tình huống cần kiểm tra:

- Gateway chỉ cho GET và POST nhưng backend vẫn chấp nhận PUT, PATCH hoặc DELETE.
- WAF kiểm tra method theo quy tắc khác với framework định tuyến.
- Proxy và ứng dụng chuẩn hóa method hoặc request target không giống nhau.
- Method override qua header hoặc query parameter khiến ứng dụng xử lý hành động khác với method nhìn thấy ở gateway.
- Cấu hình route wildcard hoặc fallback vô tình chuyển method không dự kiến tới handler.
- Một phiên bản API cũ vẫn chấp nhận method đã bị tắt ở phiên bản mới.

### Method override

Một số framework hoặc ứng dụng hỗ trợ header như X-HTTP-Method-Override hoặc trường tương tự để biểu diễn method khác khi client hoặc proxy có giới hạn. Cơ chế này có thể hữu ích trong môi trường đặc thù, nhưng tạo ra khác biệt giữa method trên đường truyền và method mà ứng dụng thực thi.

Nếu sử dụng method override:

- Chỉ bật ở nơi thực sự cần thiết.
- Chỉ chấp nhận từ client hoặc kênh đã xác thực phù hợp.
- Giới hạn các method có thể được override.
- Bảo đảm WAF, gateway, audit log và backend ghi nhận cùng một hành động hiệu lực.
- Kiểm tra rằng override không thể biến request được phép thành thao tác quản trị hoặc xóa ngoài dự kiến.

Nếu không có nhu cầu rõ ràng, tắt cơ chế override để giảm độ phức tạp.

### Kiểm soát nhất quán

Tạo một nguồn cấu hình chuẩn cho danh sách method của từng route. Đảm bảo allowlist được áp dụng ở gateway và backend, đồng thời có kiểm tra tự động phát hiện khác biệt. Không dựa riêng vào WAF để thay thế phân quyền trong ứng dụng.

## 7. OPTIONS, CORS và CSRF

OPTIONS có vai trò đặc biệt trong trình duyệt vì CORS preflight thường dùng OPTIONS trước một cross-origin request không thuộc nhóm simple request. Trình duyệt gửi thông tin về origin, method dự kiến và các header dự kiến; server trả các CORS response header để cho biết request có được phép từ origin đó hay không.

Một số điểm quan trọng:

- CORS là cơ chế mà trình duyệt dùng để kiểm soát việc JavaScript đọc response cross-origin; CORS không phải cơ chế xác thực hoặc phân quyền API.
- Một response preflight thành công không có nghĩa người gọi đã được xác thực hoặc có quyền thao tác tài nguyên.
- Server vẫn phải xác thực và phân quyền request thực tế.
- Không phản chiếu mọi Origin một cách vô điều kiện, đặc biệt khi cho phép credentials.
- Chỉ cho phép method và header cần thiết; tránh dùng wildcard hoặc cấu hình quá rộng nếu không phù hợp.
- Không xem việc OPTIONS trả về danh sách method là lỗ hổng tự thân; đánh giá thông tin tiết lộ và khả năng thực thi method thực tế.

CSRF có thể xảy ra khi trình duyệt tự động gửi thông tin xác thực như cookie trong request tới một site. Nếu một thao tác thay đổi trạng thái được triển khai bằng GET hoặc một method safe khác, crawler, prefetch hoặc liên kết do người dùng mở có thể kích hoạt ngoài ý muốn. Các thao tác thay đổi trạng thái cần dùng method phù hợp và cơ chế chống CSRF tương ứng, chẳng hạn token CSRF, SameSite cookie và kiểm tra Origin/Referer theo thiết kế.

Không nên dựa vào việc chỉ dùng POST để tuyên bố đã chống CSRF. POST cũng có thể được gửi từ trang khác; cần đánh giá cookie, token, CORS và kiểm tra nguồn request theo mô hình ứng dụng.

## 8. Xử lý method không được hỗ trợ

Response status giúp client hiểu server xử lý method như thế nào:

- **405 Method Not Allowed:** server nhận biết method nhưng tài nguyên không hỗ trợ method đó. Response nên cung cấp Allow để liệt kê các method được hỗ trợ cho tài nguyên.
- **501 Not Implemented:** server không hỗ trợ hoặc không nhận diện chức năng method cần thiết để xử lý request.
- **404 Not Found:** tài nguyên không được tìm thấy hoặc ứng dụng cố ý không tiết lộ sự tồn tại của tài nguyên. Không nên dùng 404 như một cách thay thế nhất quán cho xử lý method nếu điều đó gây khó vận hành.

Phản hồi cần nhất quán giữa gateway và backend, tránh để response tiết lộ thông tin nhạy cảm. Không nên trả 200 cho method không được hỗ trợ hoặc âm thầm thực hiện một hành động khác.

Với 405, header Allow có thể giúp client hiểu method hợp lệ. Tuy nhiên, danh sách này phải phản ánh đúng chính sách công bố và không được dùng thay cho kiểm soát quyền.

## 9. Rà soát HTTP method có kiểm soát

Trước khi kiểm tra, xác định hostname, path, môi trường, nguồn kiểm tra, cửa sổ thời gian và method được phép. Ưu tiên kiểm tra cấu hình và tài liệu trước, sau đó mới gửi request đọc trong phạm vi được phê duyệt.

### Nguồn kiểm tra

| Nguồn | Thông tin có thể cung cấp |
|---|---|
| OpenAPI hoặc API specification | Method được khai báo, schema, security scheme và operation |
| Framework route configuration | Method gắn với handler và middleware |
| API gateway/WAF | Allowlist, route policy, method filtering và CORS policy |
| Reverse proxy/web server | Cấu hình location, verb restriction và upstream |
| Application logs | Method đã được gọi, status và danh tính/request ID nếu có |
| WAF/security logs | Request bị chặn, nguồn và rule đã kích hoạt |
| Kiểm tra trực tiếp được phê duyệt | Hành vi response của endpoint tại điểm quan sát cụ thể |

### Ví dụ request đọc

Với endpoint được phép kiểm tra, có thể hỏi các tùy chọn bằng OPTIONS:

~~~~bash
curl -i -X OPTIONS https://service.example.test/api/v1/orders
~~~~

Response có thể chứa header Allow hoặc CORS header. Kết quả chỉ cho biết điều endpoint công bố tại điểm quan sát; nó không chứng minh mọi method trong danh sách đều có thể thực hiện thành công với mọi danh tính.

Có thể dùng HEAD để kiểm tra metadata của endpoint nếu hệ thống hỗ trợ:

~~~~bash
curl -I --max-time 5 https://service.example.test/api/v1/orders
~~~~

Không gửi PUT, PATCH hoặc DELETE tới production chỉ để thử xem method có hoạt động hay không. Không gửi POST tạo giao dịch hoặc thao tác thay đổi dữ liệu nếu chưa có môi trường, dữ liệu thử, tài khoản và phạm vi được phê duyệt. Với các method có tác động, xác minh trước bằng cấu hình, sau đó thử trong môi trường kiểm thử được chỉ định.

### Các bước đánh giá

1. So sánh method trong specification với route configuration.
2. So sánh allowlist tại CDN, WAF, gateway, proxy và backend.
3. Kiểm tra response OPTIONS và 405 bằng request đọc phù hợp.
4. Xác định method override, custom method và module mở rộng đang bật.
5. Kiểm tra xác thực và phân quyền theo từng method bằng tài khoản thử được cấp.
6. Xác minh method safe không gây thay đổi trạng thái nghiệp vụ.
7. Kiểm tra request lặp và idempotency trong môi trường phù hợp.
8. Ghi nhận khác biệt, owner, bằng chứng và hành động khắc phục.

## 10. Những lỗi cấu hình và cách giảm rủi ro

| Tình huống | Rủi ro | Biện pháp |
|---|---|---|
| PUT hoặc DELETE được mở ngoài nhu cầu | Tạo hoặc xóa tài nguyên ngoài dự kiến | Allowlist method theo route; tắt method không cần tại gateway và backend |
| GET làm thay đổi dữ liệu | Crawler, prefetch hoặc CSRF có thể kích hoạt hành động | Chuyển thao tác sang method phù hợp và bổ sung bảo vệ CSRF |
| PATCH cho phép sửa mọi trường | Có thể thay đổi role, owner hoặc trạng thái nhạy cảm | Allowlist trường và kiểm tra quyền theo thuộc tính |
| POST tạo giao dịch không chống lặp | Retry có thể tạo nhiều giao dịch hoặc đơn | Idempotency key, mã giao dịch duy nhất và kiểm tra trạng thái |
| Backend nhận method mà gateway không công bố | Có thể bỏ qua kiểm soát ở lớp biên qua đường truy cập khác | Đồng bộ allowlist và chặn đường truy cập trực tiếp không cần thiết |
| Method override không được kiểm soát | Hành động thực thi khác method được log hoặc lọc | Tắt nếu không cần; nếu dùng, giới hạn và log method hiệu lực |
| TRACE bật công khai | Có thể phản hồi thông tin request không cần thiết | Tắt TRACE trừ khi có nhu cầu vận hành được phê duyệt |
| CONNECT bật trên web server không phải proxy | Có thể tạo tunnel ngoài ý muốn | Tắt CONNECT ở lớp không có vai trò proxy; giới hạn đích và port ở proxy |
| CORS cho phép origin và method quá rộng | Mở rộng bề mặt tương tác từ trình duyệt | Chỉ cho phép origin, method, header và credentials cần thiết |
| Quyền chỉ kiểm tra ở frontend | Người gọi có thể gửi request trực tiếp | Thực thi xác thực và phân quyền phía máy chủ cho từng method |

Method không dùng nên được tắt ở cả lớp biên và ứng dụng. Tuy nhiên, trước khi tắt cần xác minh phụ thuộc của client, tích hợp và công cụ vận hành để tránh làm gián đoạn chức năng hợp lệ.

## 11. Theo dõi thay đổi và kiểm thử trong quy trình phát hành

Method inventory cần được cập nhật khi:

- Thêm route hoặc operation mới.
- Thay đổi method, schema hoặc quyền của operation hiện có.
- Bật module WebDAV hoặc chức năng quản trị.
- Thay đổi gateway, WAF, reverse proxy hoặc framework.
- Bật/tắt method override.
- Cập nhật CORS policy hoặc cookie/session configuration.
- Thêm phiên bản API hoặc ngừng phiên bản cũ.
- Thay đổi cơ chế idempotency hoặc xử lý request lặp.

Nên lưu baseline method theo từng route và so sánh trong CI/CD hoặc API review. Một thay đổi mở thêm PUT, DELETE, TRACE hoặc method mở rộng cần có lý do, owner và đánh giá quyền trước khi triển khai. Nếu một method bị loại bỏ, kiểm tra client và tích hợp còn phụ thuộc trước khi đóng.

Các kiểm tra tự động có thể xác nhận:

- Method được khai báo trong specification khớp route được triển khai.
- Gateway và backend có allowlist tương thích.
- Method không cần thiết bị từ chối với response phù hợp.
- Route thay đổi trạng thái không được triển khai bằng GET hoặc HEAD.
- Method đặc quyền có xác thực và phân quyền phù hợp.
- CORS chỉ cho phép origin, method và header cần thiết.
- Thay đổi method được ghi vào change record và inventory.

Kiểm tra tự động không thay thế xác minh nghiệp vụ. Owner cần xác nhận rằng method cho phép đúng hành động và đúng đối tượng.

## 12. Ví dụ áp dụng: rà soát API quản lý đơn hàng

Một ứng dụng thương mại điện tử có API đơn hàng. Inventory ban đầu ghi nhận path và mô tả chung, nhưng chưa phân biệt method. Khi rà soát, nhóm xác định:

| Route và method | Hành động dự kiến | Vấn đề cần xác minh |
|---|---|---|
| GET /api/v1/orders/{id} | Đọc đơn hàng | Kiểm tra quyền sở hữu và tenant |
| POST /api/v1/orders | Tạo đơn | Chống request lặp và kiểm tra giá/sản phẩm phía server |
| PATCH /api/v1/orders/{id} | Cập nhật địa chỉ giao hàng | Chỉ cho phép sửa trường hợp lệ và trạng thái đơn phù hợp |
| DELETE /api/v1/orders/{id} | Hủy đơn trong điều kiện nghiệp vụ | Kiểm tra quyền, trạng thái và chính sách hoàn tiền |
| OPTIONS /api/v1/orders | Công bố tùy chọn giao tiếp | CORS và Allow có phù hợp không |

Nhóm đối chiếu OpenAPI với gateway và backend. Gateway chỉ cho phép GET và POST, nhưng route backend vẫn có handler DELETE. Nhóm xác minh rằng không có client hợp lệ cần DELETE trực tiếp và cập nhật allowlist ở backend để nhất quán. Họ cũng phát hiện PATCH cho phép thay đổi trường status dù giao diện chỉ cho sửa địa chỉ. Owner nghiệp vụ xác nhận status chỉ được cập nhật bởi workflow thanh toán; nhóm thu hẹp schema và quyền PATCH.

Các thử nghiệm thay đổi dữ liệu được thực hiện trong staging với tài khoản và đơn thử. Nhóm xác nhận người dùng không thể đọc đơn của tenant khác, PATCH không sửa được trường status, request POST lặp không tạo đơn trùng và DELETE chỉ hoạt động trong điều kiện hủy được phê duyệt. Inventory được cập nhật theo từng method, kèm bằng chứng và ngày xác minh.

Ví dụ cho thấy kiểm kê method giúp phát hiện chức năng backend còn mở và quyền theo trường bị rộng hơn nhu cầu, dù URL và tài liệu tổng quát ban đầu có vẻ đúng.

## 13. Danh sách tự kiểm tra

Trước khi kết thúc một lượt rà soát HTTP method, hãy kiểm tra:

1. Inventory có ghi method riêng cho từng route và môi trường không?
2. Đã phân biệt method được khai báo, được phép ở edge, được backend chấp nhận và quan sát trong log chưa?
3. Ý nghĩa safe, idempotent và cacheable có được hiểu đúng cho từng method không?
4. GET và HEAD có tránh thay đổi trạng thái nghiệp vụ không?
5. PUT, PATCH và DELETE có xác thực, phân quyền theo đối tượng và giới hạn trường phù hợp không?
6. POST có xử lý request lặp cho các giao dịch quan trọng không?
7. OPTIONS, CORS và CSRF được đánh giá đúng vai trò không?
8. TRACE, CONNECT, WebDAV và method mở rộng có được tắt hoặc giới hạn khi không cần không?
9. Gateway, proxy và backend có xử lý method nhất quán không?
10. Method override có được kiểm soát hoặc tắt khi không cần không?
11. Kiểm thử method có nằm trong phạm vi, môi trường và tài khoản được phê duyệt không?
12. Thay đổi method có owner, change record, bằng chứng và cập nhật inventory không?

Nếu chưa thể trả lời, hãy ghi rõ route, method, nguồn cần xác minh và người chịu trách nhiệm. Một HTTP method inventory hữu ích phải mô tả chính xác những hành động mà endpoint cung cấp, ai có thể thực hiện chúng và các lớp hệ thống có thực thi cùng một chính sách hay không.
