# Reject method hoặc protocol version không được hỗ trợ

## Mục tiêu

HTTP request mang theo method và thông tin giao thức để server biết client muốn thực hiện thao tác nào và message đang được trao đổi theo quy tắc nào. Nếu ứng dụng chấp nhận method không được hỗ trợ, để request rơi vào route mặc định hoặc xử lý protocol version không nhất quán giữa gateway và backend, một request có thể đi vào luồng xử lý ngoài dự kiến. Điều này có thể dẫn đến truy cập chức năng không được công bố, thay đổi dữ liệu sai cách, bypass kiểm soát ở proxy, lỗi parser hoặc làm mất đồng bộ kết nối.

Ứng dụng cần xác định rõ method được hỗ trợ ở cấp server và từng resource, từ chối method không phù hợp bằng status code đúng, đồng thời chỉ chấp nhận protocol version mà hạ tầng thực sự hỗ trợ. Việc kiểm tra phải nhất quán qua reverse proxy, API gateway, web server và framework. Các lớp này cần thống nhất request nào được chuyển tiếp và method/version nào được phép.

Bài học này thuộc phạm vi bảo vệ HTTP request và dữ liệu không tin cậy khi vào ứng dụng. Nội dung giải thích cách phân biệt 400, 405, 501 và 505; cách thiết lập method allowlist theo route; xử lý HTTP/1.x, HTTP/2, HTTP/3 và protocol negotiation; kiểm soát method override; cùng các bước kiểm thử và giám sát.

Sau bài học, người học có thể:

1. Phân biệt method không được phép trên resource với method server không hỗ trợ.
2. Chọn status code phù hợp cho method sai, method không được triển khai và protocol version không hỗ trợ.
3. Thiết kế allowlist method cho từng endpoint và trả Allow header đúng.
4. Xử lý method token theo đúng quy tắc, không tự đổi chữ hoa/thường.
5. Hiểu sự khác nhau giữa HTTP/1.x request version và HTTP/2, HTTP/3 negotiation.
6. Đồng bộ chính sách giữa proxy, gateway và ứng dụng, bao gồm method override.
7. Kiểm thử request hợp lệ, không hợp lệ, protocol negotiation và các đường lỗi.

## 1. Method và protocol version là một phần của hợp đồng HTTP

### 1.1. Method xác định thao tác được yêu cầu

Trong HTTP/1.x, request line có method, request target và version, ví dụ:

    GET /api/profile HTTP/1.1

Method là token xác định semantics của thao tác. Các method phổ biến gồm GET, HEAD, POST, PUT, DELETE, CONNECT, OPTIONS, TRACE và PATCH. Server và framework có thể hỗ trợ thêm extension method, nhưng chỉ nên triển khai khi có nhu cầu và hợp đồng rõ ràng.

Method không chỉ là tên route. Nó ảnh hưởng tới:

- Việc đọc hay thay đổi trạng thái tài nguyên.
- Cách xử lý request body.
- Cache và điều kiện thực hiện request.
- Tính an toàn (safe) và tính idempotent theo semantics HTTP.
- Kiểm soát CSRF và authorization.
- Cách proxy, gateway và middleware áp dụng policy.

Không cho request có method lạ rơi vào handler mặc định hoặc được diễn giải như một method khác.

### 1.2. Protocol version xác định quy tắc trao đổi

HTTP/1.0 và HTTP/1.1 thể hiện version trong request line. HTTP/2 và HTTP/3 dùng framing và cơ chế protocol negotiation riêng; chúng không truyền một request line dạng văn bản có token version HTTP/2 hoặc HTTP/3 ở cuối như HTTP/1.x.

Protocol version ảnh hưởng tới cách message được đóng khung, truyền tải, multiplexing, header compression, stream lifecycle và cách kết nối được thiết lập. Một ứng dụng thường không tự parse các chi tiết này; web server hoặc proxy terminate protocol và chuyển request theo một giao thức upstream khác.

Cần phân biệt HTTP version với TLS version. TLS 1.2 hoặc TLS 1.3 là version của lớp bảo mật truyền tải; HTTP/1.1, HTTP/2 và HTTP/3 là version của giao thức ứng dụng. Không dùng kiểm tra HTTP version để thay thế policy TLS, hoặc ngược lại.

### 1.3. Vì sao phải từ chối rõ ràng?

Nếu server xử lý method hoặc version không được hỗ trợ theo cách mơ hồ:

- Một route có thể nhận thao tác ngoài hợp đồng.
- Proxy và backend có thể áp dụng policy khác nhau.
- Request bị fallback sang GET hoặc POST ngoài ý muốn.
- Một lớp có thể bỏ qua body hoặc hiểu sai framing trong khi lớp khác tiếp tục parse.
- Client có thể retry theo cách không an toàn hoặc diễn giải sai response.
- Log và monitoring có thể phân loại nhầm lỗi cấu hình thành lỗi nghiệp vụ.

Từ chối sớm và đúng semantics giúp giới hạn bề mặt xử lý, giữ hợp đồng API rõ ràng và giảm sai lệch giữa các thành phần.

## 2. Phân biệt các status code quan trọng

Không dùng một status code chung cho mọi trường hợp. Mã phản hồi cần phản ánh đúng nguyên nhân.

| Tình huống | Status | Ý nghĩa và xử lý |
|---|---:|---|
| Request syntax hoặc request line không hợp lệ | 400 Bad Request | Message không thể được parse hoặc không đáp ứng cú pháp HTTP |
| Method được server hiểu nhưng không được phép trên resource hiện tại | 405 Method Not Allowed | Từ chối method cho resource; phải gửi Allow header liệt kê method hiện được hỗ trợ |
| Server không hỗ trợ chức năng cần thiết để thực hiện method | 501 Not Implemented | Server chưa triển khai hoặc không hỗ trợ method/functionality đó |
| Server không hỗ trợ hoặc từ chối major HTTP version trong request | 505 HTTP Version Not Supported | Protocol version không được hỗ trợ ở tầng server/protocol |
| Server yêu cầu client nâng cấp protocol | 426 Upgrade Required | Dùng cho yêu cầu upgrade theo cơ chế HTTP Upgrade; không phải mã thay thế chung cho 505 |
| Request có media type body không được endpoint hỗ trợ | 415 Unsupported Media Type | Lỗi Content-Type của body, không phải lỗi HTTP method/version |
| Không có representation phù hợp với Accept | 406 Not Acceptable | Lỗi content negotiation, không phải lỗi protocol version |

### 2.1. 405 Method Not Allowed

Dùng 405 khi method được server hiểu nhưng không được phép trên resource đích. Ví dụ, một endpoint chỉ cho GET và HEAD nhưng nhận DELETE.

Response 405 phải có Allow header chứa danh sách method hiện được resource hỗ trợ:

    HTTP/1.1 405 Method Not Allowed
    Allow: GET, HEAD
    Content-Type: application/json

    {
      "error": {
        "code": "METHOD_NOT_ALLOWED",
        "message": "Method này không được hỗ trợ cho tài nguyên."
      }
    }

Allow phải phản ánh chính sách thực tế của resource, không chỉ một danh sách chung của toàn server. Không liệt kê method mà route không thể thực hiện. Nếu route hỗ trợ OPTIONS, cần quyết định rõ cách trả OPTIONS và phản ánh nhất quán trong Allow.

### 2.2. 501 Not Implemented

Dùng 501 khi server không hỗ trợ functionality cần thiết để đáp ứng request. Một method token mà server không triển khai thường thuộc trường hợp này.

Ví dụ, server không có implementation cho một extension method và không có handler nào có thể thực hiện semantics của nó. Không giả vờ xử lý bằng một route mặc định, không đổi method sang GET và không trả thành công chỉ vì request target tồn tại.

Một số hệ thống có thể có policy riêng để chặn method ở tầng edge. Hãy xác định rõ trường hợp đó là method không được phép trên resource (405) hay server không hỗ trợ functionality (501), rồi áp dụng thống nhất. Đừng để gateway trả 405 trong khi backend lại xử lý như POST hoặc GET.

### 2.3. 505 HTTP Version Not Supported

Dùng 505 khi server không hỗ trợ hoặc từ chối major HTTP version được dùng trong request message. Với HTTP/1.x, version nằm trong request line. Nếu request line sai cú pháp hoặc version token không parse được, xử lý như request malformed theo parser và đặc tả áp dụng; không tùy tiện gán mọi chuỗi version lạ thành 505.

505 không phải status cho Content-Type không được hỗ trợ, TLS version cũ hoặc method không biết. Những trường hợp đó thuộc các lớp và status khác nhau.

### 2.4. 426 Upgrade Required không phải 505

426 biểu thị server yêu cầu client nâng cấp protocol để tiếp tục request và response cần chỉ ra protocol upgrade được yêu cầu theo cơ chế HTTP Upgrade. Nó không phải cách nói chung rằng server không hiểu request version.

Nếu server chỉ hỗ trợ một tập HTTP version nhất định và từ chối major version không được hỗ trợ, xem xét 505 theo semantics. Nếu server yêu cầu chuyển sang protocol khác qua cơ chế upgrade, xem xét 426. Không tự phát minh header hoặc hành vi upgrade ngoài hợp đồng.

## 3. Thiết lập method allowlist theo resource

### 3.1. Khai báo method rõ ràng cho từng route

Mỗi endpoint nên có danh sách method được phép. Ví dụ:

| Resource | Method được phép | Ghi chú |
|---|---|---|
| GET /api/profile | GET, HEAD | Đọc hồ sơ hiện tại |
| POST /api/orders | POST | Tạo đơn hàng |
| GET /api/orders/{id} | GET, HEAD | Đọc đơn hàng |
| PUT /api/orders/{id} | PUT | Thay thế representation theo contract |
| PATCH /api/orders/{id} | PATCH | Cập nhật một phần theo contract |
| DELETE /api/orders/{id} | DELETE | Xóa hoặc vô hiệu hóa theo policy |
| OPTIONS /api/orders/{id} | OPTIONS | Cung cấp thông tin method hoặc xử lý preflight theo CORS |

Đây là ví dụ minh họa. Method thực tế phải theo nghiệp vụ, framework và API contract. Không mở mọi method cho mọi route chỉ vì router hỗ trợ chúng.

### 3.2. Không dùng fallback method

Một route không được hỗ trợ method không nên tự động chuyển sang handler khác. Tránh các pattern như:

- Method không nhận diện thì xử lý như GET.
- Tất cả request có body đều đưa vào POST handler.
- Một route wildcard nhận mọi method rồi tự suy đoán ý định.
- Middleware bỏ method không biết và để handler mặc định tiếp tục.
- Method bị viết sai chữ hoa/thường nhưng được sửa tự động rồi thực thi.

Nếu route không có handler cho method, trả response phù hợp. Không để fallback thay đổi semantics hoặc bỏ qua kiểm soát của route.

### 3.3. Method token có phân biệt chữ hoa và chữ thường

HTTP method token có tính case-sensitive. Các method chuẩn thường được viết bằng chữ hoa. Không tự uppercase hoặc lowercase một method không chuẩn trước khi kiểm tra, vì thao tác đó có thể làm một token khác bị diễn giải thành method chuẩn.

Ví dụ, GET và một token viết thường tương ứng không nên được xem là cùng một token chỉ vì ứng dụng tự chuẩn hóa. Nếu method không khớp token được hỗ trợ, xử lý theo quy tắc method không hỗ trợ.

Framework hoặc server có thể có behavior riêng; cần xác minh behavior thực tế và không thêm lớp normalization tùy tiện ở gateway hoặc middleware.

### 3.4. Method chuẩn và extension method

Nếu ứng dụng hỗ trợ extension method, phải định nghĩa rõ:

- Tên method chính xác và semantics.
- Route hoặc resource được phép sử dụng.
- Quy tắc request body và response.
- Cách proxy và gateway nhận diện.
- Cách client, cache và monitoring xử lý.
- Cách xác thực, authorization và audit áp dụng.

Không cho phép extension method chỉ vì server chấp nhận token cú pháp hợp lệ. Một token hợp lệ về cú pháp vẫn có thể không được triển khai hoặc không được phép trên resource.

## 4. Kiểm soát các method có semantics đặc biệt

### 4.1. GET và HEAD

GET dùng để lấy representation và được định nghĩa là safe method: client không yêu cầu thay đổi trạng thái nghiệp vụ. HEAD tương tự GET nhưng response không có body; nó thường dùng để lấy metadata.

Không triển khai thao tác thay đổi trạng thái qua GET chỉ vì thuận tiện. Các hành động như xóa, phê duyệt hoặc tạo giao dịch phải dùng method và flow phù hợp, kèm authorization và CSRF protection khi cần.

Nếu route hỗ trợ GET, hãy quyết định HEAD có được hỗ trợ tự động hay không. Một số framework tự ánh xạ HEAD sang GET nhưng loại body; xác minh hành vi này. Không trả body HEAD hoặc tạo side effect chỉ vì handler GET được gọi.

### 4.2. POST, PUT, PATCH và DELETE

Các method này thường liên quan tới thay đổi trạng thái hoặc xử lý dữ liệu. Server cần:

- Kiểm tra Content-Type và parse body theo schema.
- Kiểm tra kích thước và giới hạn tài nguyên.
- Xác thực danh tính và authorization cho hành động cụ thể.
- Áp dụng CSRF protection nếu xác thực dựa trên cookie và request đến từ browser.
- Kiểm tra idempotency hoặc concurrency theo contract.
- Ghi audit event cho thao tác nhạy cảm.

Method allowlist không thay thế các kiểm soát này. Một request POST được phép trên route vẫn có thể không được phép với caller hiện tại hoặc tài nguyên cụ thể.

### 4.3. OPTIONS và CORS preflight

OPTIONS có thể được dùng để hỏi thông tin về communication options của resource. Browser cũng dùng OPTIONS trong CORS preflight để hỏi server có cho phép origin, method và header dự kiến hay không.

Cần phân biệt:

- Allow: các method được resource hỗ trợ theo HTTP.
- Access-Control-Allow-Methods: method mà policy CORS cho phép trong cross-origin request.
- Access-Control-Allow-Origin: origin được phép đọc response theo CORS.

Hai danh sách Allow và Access-Control-Allow-Methods có liên quan nhưng không thay thế nhau. Cấu hình CORS không tự làm cho một method được triển khai hoặc được authorization. Hãy bảo đảm preflight không mở đường cho method mà route thực tế từ chối.

### 4.4. TRACE và CONNECT

TRACE và CONNECT có semantics đặc biệt. TRACE có thể phản chiếu thông tin request; CONNECT dùng để thiết lập tunnel tới đích. Nếu ứng dụng không cần các khả năng này, hãy vô hiệu hóa hoặc giới hạn chúng ở server/proxy theo cấu hình phù hợp.

Không chuyển CONNECT tới route nghiệp vụ thông thường. Không để client tùy ý tạo tunnel qua proxy nếu dịch vụ không được thiết kế làm forward proxy. Đánh giá TRACE theo rủi ro lộ header và cấu hình server. Việc từ chối phải được thực hiện ở tầng có quyền hiểu method và quản lý kết nối.

## 5. Xử lý method override

### 5.1. Method override là gì?

Một số framework hoặc API hỗ trợ method override qua header như X-HTTP-Method-Override hoặc field form như _method. Client gửi POST nhưng yêu cầu ứng dụng diễn giải như PUT hoặc DELETE.

Cơ chế này đôi khi được dùng cho client cũ hoặc form HTML, nhưng tạo thêm một lớp semantics. Gateway có thể kiểm tra POST trong khi backend xử lý DELETE. Nếu authorization, CSRF hoặc audit dùng method khác nhau giữa các lớp, có thể xuất hiện bypass.

### 5.2. Tắt nếu không cần

Nếu API không cần method override, tắt hỗ trợ ở framework và middleware. Không chấp nhận một header hoặc field tùy ý chỉ vì thư viện bật mặc định.

Nếu bắt buộc hỗ trợ:

1. Chỉ chấp nhận override trên transport method đã quy định, thường là POST.
2. Chỉ cho phép các method đích nằm trong allowlist rõ ràng.
3. Từ chối nhiều nguồn override hoặc giá trị mâu thuẫn.
4. Xác định một điểm duy nhất chuyển đổi effective method.
5. Áp dụng routing, authorization, CSRF, audit và rate limit trên cùng effective method.
6. Bảo đảm gateway và backend có cùng hợp đồng.
7. Ghi log cả transport method và effective method dưới dạng metadata có cấu trúc.

Không để một middleware authorize POST nhưng handler thực hiện DELETE. Nếu override được dùng, effective method phải được xác lập trước các kiểm soát quyết định quyền và route.

### 5.3. Không tin header do client tự khai là metadata đáng tin

Header override do client gửi vẫn là dữ liệu không tin cậy. Nếu proxy thêm metadata nội bộ, proxy phải loại bỏ header cùng tên từ client trước khi ghi giá trị đã xác minh. Backend chỉ được tin header nội bộ khi request đến từ proxy được xác thực và đường truyền được kiểm soát.

## 6. Protocol version và negotiation

### 6.1. HTTP/1.0 và HTTP/1.1

Với HTTP/1.x, server parser đọc version trong request line. Hãy để HTTP server hoặc reverse proxy xử lý cú pháp và version. Ứng dụng nghiệp vụ thường chỉ nên nhận request đã được parser chấp nhận.

Nếu server không hỗ trợ major version trong request, có thể trả 505. Nếu request line bị lỗi cú pháp, parser thường trả 400 hoặc đóng kết nối theo behavior được quy định. Không dùng regex trong application middleware để tự parse request line thô sau khi server đã xử lý.

Quyết định có hỗ trợ HTTP/1.0 hay không cần dựa trên yêu cầu client, hạ tầng và chính sách. Nếu chỉ hỗ trợ HTTP/1.1 trở lên, cấu hình tại listener hoặc edge proxy và kiểm thử các response thực tế.

### 6.2. HTTP/2

HTTP/2 dùng binary framing và không có request line văn bản dạng GET /path HTTP/2.0. Với HTTPS, client và server thường thương lượng HTTP/2 qua TLS ALPN với protocol identifier h2. Một số môi trường hỗ trợ prior knowledge hoặc upgrade theo cơ chế riêng.

Ứng dụng không nên tự đọc một chuỗi HTTP version giả định trong request. Hãy cấu hình HTTP/2 ở web server, load balancer hoặc gateway và để protocol stack xử lý preface, frame, stream và lỗi giao thức.

Nếu edge terminate HTTP/2 rồi gửi upstream bằng HTTP/1.1, backend thấy HTTP/1.1 ở hop nội bộ. Điều đó không chứng minh client ban đầu dùng HTTP/1.1.

### 6.3. HTTP/3

HTTP/3 chạy trên QUIC và dùng cơ chế negotiation riêng, thường qua TLS ALPN với identifier h3. Nó cũng không có request line HTTP/1.x chứa version token. Lỗi protocol framing và negotiation cần được xử lý ở QUIC/HTTP/3 stack.

Không cố kiểm tra HTTP/3 bằng cách tìm chuỗi HTTP/3 trong header hoặc request body. Dùng telemetry và metadata đáng tin cậy từ server/proxy để quan sát protocol thực tế.

### 6.4. TLS version không phải HTTP version

Một request có thể dùng HTTP/2 qua TLS 1.3, hoặc HTTP/1.1 qua TLS 1.2. HTTP protocol version và TLS protocol version là hai chính sách riêng.

Nếu TLS version không đạt yêu cầu, handshake hoặc TLS policy xử lý ở lớp bảo mật truyền tải. Không trả 505 chỉ vì TLS 1.0/1.1 không được phép. Ngược lại, không dùng việc TLS handshake thành công để kết luận HTTP method hoặc version được phép.

### 6.5. Không dùng header tùy ý để xác định protocol version

Không tin các header do client gửi như X-HTTP-Version, X-Forwarded-Proto hoặc header tự đặt để quyết định HTTP version đã được dùng. X-Forwarded-Proto thường mô tả scheme phía client như http hoặc https, không phải HTTP version. Proxy có thể thêm metadata nội bộ nhưng phải loại bỏ bản client gửi và bảo vệ đường truyền tới backend.

Nếu cần biết protocol client đã dùng, lấy từ telemetry hoặc metadata do thành phần terminate connection cung cấp và chỉ tin khi nguồn gốc đã xác thực.

## 7. Đồng bộ policy giữa edge, proxy và ứng dụng

### 7.1. Chọn nơi sở hữu kiểm tra protocol

Thành phần terminate kết nối HTTP thường là nơi hiểu protocol version thực tế. Vì vậy, kiểm tra HTTP/1.x, HTTP/2 và HTTP/3 nên được cấu hình tại listener hoặc proxy sở hữu connection. Ứng dụng backend chỉ nhìn thấy protocol của hop upstream trừ khi có metadata đáng tin cậy.

Xác định rõ:

- Edge nhận những HTTP version nào.
- Proxy có chuyển đổi version giữa client và backend không.
- Backend chỉ nhận version upstream nào.
- Method allowlist được thực thi ở gateway hay route handler.
- Error response được tạo ở lớp nào.
- Metadata về method và protocol được chuyển tiếp ra sao.

Không để mỗi lớp tự suy luận policy từ các trường khác nhau.

### 7.2. Tránh parser differential

Nếu proxy và backend diễn giải method hoặc request framing khác nhau, một request có thể được cho qua policy ở lớp đầu rồi được xử lý khác ở lớp sau. Đây là nhóm vấn đề parser differential, có thể liên quan tới request smuggling hoặc route confusion.

Biện pháp:

- Dùng server và proxy được cập nhật, có behavior HTTP được tài liệu hóa.
- Chuẩn hóa và xác minh request tại edge trước khi chuyển tiếp.
- Từ chối request syntax hoặc framing mơ hồ.
- Đồng bộ xử lý Content-Length, Transfer-Encoding và connection reuse theo implementation chuẩn.
- Không tự sửa method hoặc version theo cách khác nhau giữa các lớp.
- Giới hạn upstream chỉ nhận traffic từ proxy được tin cậy.
- Kiểm thử end-to-end qua đúng chuỗi proxy/backend production-like.

Bài học này không thay thế kiểm soát request smuggling chuyên sâu, nhưng method/version policy phải tránh tạo ra một cách diễn giải khác giữa các hop.

### 7.3. Error response nhất quán

Nếu API có hợp đồng JSON, các response 405, 501 và 505 do ứng dụng tạo nên có body JSON và Content-Type application/json. Tuy nhiên, lỗi protocol có thể bị web server hoặc proxy trả về trước khi request tới ứng dụng. Cần cấu hình error handling của edge phù hợp hoặc bảo đảm client xử lý media type thực tế an toàn.

Không trả stack trace, cấu hình nội bộ hoặc phiên bản phần mềm chi tiết trong error body. Với 405, vẫn phải có Allow header chính xác. Log nội bộ có thể giữ thông tin kỹ thuật cần thiết với quyền truy cập phù hợp.

## 8. Body và connection khi từ chối sớm

### 8.1. Không parse body không cần thiết

Nếu method không được phép trên route, server nên từ chối sớm trước khi chạy business handler hoặc parser body đắt đỏ. Điều này giảm CPU, memory và bề mặt xử lý dữ liệu không cần thiết.

Tuy nhiên, HTTP server vẫn phải xử lý framing của message để giữ kết nối đồng bộ. Với HTTP/1.x persistent connection, nếu server từ chối trước khi đọc body, nó phải tiêu thụ phần body đúng theo framing hoặc đóng kết nối an toàn trước khi tái sử dụng. Không để byte body còn lại bị hiểu thành request tiếp theo.

Với HTTP/2 và HTTP/3, xử lý stream theo semantics của protocol stack; không áp dụng logic đóng toàn bộ connection của HTTP/1.x một cách máy móc.

### 8.2. Giới hạn tài nguyên trước và trong parse

Method được phép không có nghĩa body được phép lớn tùy ý. Áp dụng:

- Giới hạn kích thước body theo route.
- Giới hạn header size và số lượng header.
- Timeout đọc request và xử lý.
- Giới hạn độ sâu JSON/XML hoặc cấu trúc multipart.
- Rate limit theo identity, IP hoặc resource phù hợp.
- Hủy xử lý khi client ngắt stream hoặc vượt quota.

Không đọc toàn bộ body vào bộ nhớ trước khi xác định route và method nếu framework hỗ trợ route-level limit hoặc streaming.

## 9. Authorization, CSRF và semantics method

Method allowlist chỉ xác định endpoint có hỗ trợ thao tác đó hay không. Nó không xác định caller có quyền thực hiện thao tác.

Ví dụ, DELETE có thể được hỗ trợ trên /api/orders/{id}, nhưng server vẫn phải xác minh caller có quyền xóa đúng đơn hàng đó. Tương tự, POST có thể được hỗ trợ nhưng request có thể thiếu CSRF token hoặc vượt hạn mức nghiệp vụ.

Các nguyên tắc:

- Authorization theo user, tenant, resource và action.
- Không dùng method GET cho side effect nghiệp vụ.
- Với cookie-based browser session, đánh giá CSRF cho các thao tác thay đổi trạng thái.
- Method override phải được tính đến trước authorization và CSRF checks.
- Audit event ghi action hiệu lực và kết quả.
- Idempotency và concurrency control dựa trên semantics của endpoint, không chỉ tên method.

Các method safe và idempotent có semantics theo HTTP, nhưng điều đó không tự động cấp quyền truy cập hoặc bảo đảm implementation không có side effect ngoài ý muốn.

## 10. Logging, monitoring và vận hành

### 10.1. Ghi nhận đủ để điều tra

Với request bị từ chối, log có cấu trúc có thể gồm:

- Request ID hoặc correlation ID.
- Route hoặc resource template.
- Method token nhận được và effective method nếu có override.
- Protocol do thành phần terminate connection xác nhận.
- Status code và lớp xử lý đã từ chối.
- Client identity hoặc nguồn mạng theo chính sách.
- Gateway/upstream metadata đáng tin cậy.
- Thời gian xử lý và kích thước request.

Không log toàn bộ body, Authorization header, cookie, token hoặc dữ liệu cá nhân chỉ để ghi nhận method/version lỗi. Method token là input; encode hoặc giới hạn khi đưa vào log để tránh log injection và giới hạn độ dài.

### 10.2. Theo dõi mẫu bất thường

Metric hữu ích:

- Tỷ lệ 405 theo route và method.
- Tỷ lệ 501 và các method token không nhận diện.
- Tỷ lệ 505 hoặc lỗi negotiation tại edge.
- Tỷ lệ request malformed 400.
- Tỷ lệ method override và giá trị bị từ chối.
- Chênh lệch status giữa gateway và backend.
- Tỷ lệ request bị từ chối trước khi đọc body.
- Lỗi HTTP/2 hoặc HTTP/3 protocol ở listener.

Tăng đột biến có thể cho thấy client lỗi cấu hình, scanner, probing, tích hợp sai hoặc thay đổi proxy. Không coi mọi request method lạ là tấn công; tương quan với nguồn, tần suất, route và các tín hiệu khác.

### 10.3. Error response không tiết lộ nội bộ

Response nên có status code đúng và thông điệp ngắn, ổn định. Tránh tiết lộ:

- Danh sách endpoint nội bộ không liên quan.
- Phiên bản server hoặc framework chi tiết.
- Địa chỉ backend và topology proxy.
- Cấu hình listener hoặc thông tin vận hành.
- Stack trace hoặc dữ liệu request nhạy cảm.

Allow header của 405 cần liệt kê method được resource hỗ trợ; đây là metadata giao thức cần thiết. Không dùng Allow như danh sách toàn bộ chức năng nội bộ.

## 11. Ví dụ tổng hợp: API quản lý đơn hàng

Giả sử API có các route:

- GET /api/orders/{id}: xem đơn hàng.
- PATCH /api/orders/{id}: cập nhật một số trường.
- DELETE /api/orders/{id}: hủy đơn theo policy.
- POST /api/orders: tạo đơn hàng.

### 11.1. Request method không được phép trên resource

Client gửi PUT tới /api/orders/{id}, nhưng API chỉ hỗ trợ GET, HEAD, PATCH và DELETE cho resource này.

Server trả:

    HTTP/1.1 405 Method Not Allowed
    Allow: GET, HEAD, PATCH, DELETE
    Content-Type: application/json

    {
      "error": {
        "code": "METHOD_NOT_ALLOWED",
        "requestId": "req-42"
      }
    }

Không chuyển PUT thành PATCH hoặc POST. Nếu API sau này bổ sung PUT, cập nhật route contract, gateway policy, Allow header và test cùng một đợt.

### 11.2. Method server không triển khai

Client gửi một extension method mà server không hỗ trợ. Server trả 501 theo semantics của implementation và không gọi route nghiệp vụ mặc định.

Log ghi method token đã được giới hạn độ dài, route, status và request ID. Không lưu body hoặc credential.

### 11.3. Protocol version không được hỗ trợ

Nếu một HTTP/1.x request đến listener dùng major version không được hỗ trợ và parser có thể xác định request theo protocol, edge trả 505. Nếu request line sai cú pháp, parser xử lý theo lỗi malformed, thường là 400 hoặc đóng connection theo implementation.

Nếu client dùng HTTP/2 qua ALPN nhưng gateway chuyển upstream bằng HTTP/1.1, backend không nên suy ra client đã dùng HTTP/1.1 từ request upstream. Policy về client protocol được thực thi tại edge và metadata được chuyển tiếp chỉ khi cần, qua kênh tin cậy.

## 12. Kiểm thử và tiêu chí chấp nhận

### 12.1. Ma trận method

| Test | Kết quả mong đợi |
|---|---|
| Method được phép trên route | Handler đúng được gọi |
| Method chuẩn nhưng không được route hỗ trợ | 405 và Allow chính xác |
| Method server không triển khai | 501 theo semantics |
| Method token sai cú pháp | Parser từ chối theo protocol, thường 400 |
| Method token khác chữ hoa/thường | Không tự chuẩn hóa thành method chuẩn |
| Method override bị tắt | Header/field override không thay đổi effective method |
| Method override được bật | Chỉ giá trị allowlist; routing/authz/CSRF dùng cùng effective method |
| OPTIONS preflight | CORS policy và route method policy nhất quán |
| HEAD | Không có response body và không phát sinh side effect |
| CONNECT/TRACE không dùng | Bị chặn ở tầng phù hợp |

### 12.2. Ma trận protocol

- HTTP/1.0 và HTTP/1.1 theo policy hỗ trợ.
- Request line malformed.
- Version major không được hỗ trợ.
- HTTP/2 qua ALPN h2.
- HTTP/3 qua ALPN h3 nếu hạ tầng hỗ trợ.
- Kết nối HTTP/2/3 bị proxy chuyển thành HTTP/1.1 upstream.
- TLS version bị từ chối theo policy riêng.
- Proxy/gateway trả lỗi trước khi request tới application.
- Persistent connection khi request bị từ chối trước khi đọc body.
- Stream reset hoặc protocol error theo HTTP/2/3 stack.

Không dùng một test unit cho controller để chứng minh protocol version được xử lý đúng. Cần test qua listener hoặc reverse proxy thật với client hỗ trợ protocol tương ứng.

### 12.3. Kiểm thử end-to-end và regression

- So sánh method policy ở gateway và backend.
- Xác nhận route không có fallback method.
- Xác nhận Allow phản ánh method hiện hỗ trợ.
- Kiểm tra status code và Content-Type của error response.
- Kiểm tra body không bị đọc hoặc parse vượt mức cần thiết khi từ chối.
- Kiểm tra method override không làm lệch authorization, CSRF hoặc audit.
- Kiểm tra log không chứa credential hoặc payload nhạy cảm.
- Kiểm tra CDN/cache không cache response lỗi theo cách ảnh hưởng representation khác.
- Thêm regression test cho mọi method/version bypass đã phát hiện.

### 12.4. Tiêu chí chấp nhận

Có thể coi kiểm soát hoàn chỉnh khi:

- Mỗi route có method allowlist được tài liệu hóa.
- Method không được resource hỗ trợ trả 405 và Allow chính xác.
- Functionality server không triển khai trả 501 theo semantics.
- Protocol major version không hỗ trợ được từ chối tại tầng sở hữu connection.
- HTTP/2 và HTTP/3 được xử lý bởi protocol stack, không parse bằng chuỗi tự chế.
- Gateway và backend không diễn giải method hoặc framing khác nhau.
- Method override bị tắt hoặc có contract và kiểm soát nhất quán.
- Authorization, CSRF, audit và rate limit áp dụng trên action hiệu lực.
- Error response không tiết lộ nội bộ.
- Có test protocol thật và regression test qua toàn bộ đường request.

## 13. Sai lầm thường gặp

- **Trả 404 cho mọi method không hợp lệ:** che khuất semantics; dùng 405 khi resource không cho phép method được hiểu.
- **Trả 405 cho mọi method lạ:** có thể nhầm method server không triển khai với method bị cấm trên resource.
- **Dùng 505 cho TLS version hoặc Content-Type:** nhầm lớp protocol; TLS và media type có policy riêng.
- **Fallback method sang GET/POST:** thay đổi semantics và có thể bỏ qua route policy.
- **Tự uppercase method:** HTTP method token phân biệt chữ hoa/thường.
- **Cho mọi route mọi method:** mở rộng capability không cần thiết.
- **Quên Allow header:** response 405 phải chỉ ra method resource hỗ trợ.
- **Nhầm Allow với Access-Control-Allow-Methods:** HTTP method capability và CORS policy là hai lớp riêng.
- **Bật method override không đồng bộ:** gateway và backend có thể authorize một method nhưng thực thi method khác.
- **Parse HTTP/2 hoặc HTTP/3 như HTTP/1.x:** protocol không có cùng request-line representation.
- **Tin header version do client gửi:** metadata không xác thực không chứng minh protocol thực tế.
- **Cho backend suy ra protocol client từ upstream hop:** proxy có thể đã chuyển đổi version.
- **Đóng hoặc tái sử dụng HTTP/1 connection sai cách:** body chưa đọc có thể làm lệch request tiếp theo.
- **Chỉ kiểm thử controller:** bỏ qua listener, proxy, ALPN và protocol framing.
- **Coi method allowlist là authorization:** route hỗ trợ method không có nghĩa caller được phép thực hiện.
- **Đưa chi tiết nội bộ vào error body:** làm lộ topology hoặc phiên bản triển khai.

## 14. Checklist review

Trước khi phát hành HTTP endpoint hoặc thay đổi protocol policy, hãy xác nhận:

- [ ] Mỗi resource có method allowlist rõ ràng.
- [ ] Không có fallback tự đổi method hoặc route wildcard xử lý mọi method.
- [ ] Method token được xử lý theo đúng case-sensitive semantics.
- [ ] Method được hiểu nhưng không được resource hỗ trợ trả 405.
- [ ] Response 405 có Allow header chính xác.
- [ ] Functionality server không triển khai được xử lý theo 501.
- [ ] Protocol major version không hỗ trợ được xử lý ở tầng terminate connection theo 505 khi phù hợp.
- [ ] Request syntax malformed được phân biệt với version không hỗ trợ.
- [ ] 426 chỉ dùng khi thực sự yêu cầu protocol upgrade theo contract.
- [ ] HTTP/2 và HTTP/3 do server/proxy protocol stack quản lý.
- [ ] HTTP version và TLS version có policy riêng.
- [ ] Proxy metadata được xác thực; header client không được tin như metadata nội bộ.
- [ ] Method override bị tắt hoặc có allowlist và thứ tự kiểm soát rõ.
- [ ] Gateway, proxy và backend thống nhất method, framing và error behavior.
- [ ] Body size, timeout và connection/stream lifecycle được giới hạn an toàn.
- [ ] Authorization, CSRF, audit và rate limit áp dụng trên action hiệu lực.
- [ ] Error body không tiết lộ stack trace, topology hoặc secret.
- [ ] Log có request ID và method/protocol metadata cần thiết, không ghi payload nhạy cảm.
- [ ] Có test qua listener/proxy cho HTTP/1.x, HTTP/2, HTTP/3 và các trường hợp lỗi.

Từ chối method hoặc protocol version không được hỗ trợ là một phần của hợp đồng HTTP và phải được thực hiện tại đúng tầng hiểu request. Hãy dùng allowlist method theo từng resource, phân biệt 405, 501 và 505 theo nguyên nhân, để protocol stack xử lý HTTP/2 và HTTP/3, và giữ policy nhất quán qua proxy với backend. Kết hợp các kiểm tra này với authorization, CSRF, giới hạn tài nguyên và kiểm thử end-to-end giúp request không được hỗ trợ bị từ chối rõ ràng mà không rơi vào handler hoặc cách diễn giải ngoài dự kiến.
