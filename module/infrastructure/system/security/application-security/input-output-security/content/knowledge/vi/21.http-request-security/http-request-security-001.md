# Parse method, path, query và header nhất quán

## Mục tiêu

Một HTTP request thường đi qua nhiều thành phần trước khi tới logic nghiệp vụ: CDN, reverse proxy, load balancer, API gateway, web server và framework ứng dụng. Nếu mỗi thành phần diễn giải method, request path, query string hoặc header theo cách khác nhau, cùng một request có thể dẫn tới quyết định định tuyến, xác thực hoặc phân quyền khác nhau ở từng tầng. Sự không nhất quán này tạo ra lỗi bảo mật như request smuggling, bypass kiểm soát truy cập, cache poisoning, route confusion và log sai lệch.

Sau bài học này, bạn có thể:

- Mô tả các thành phần của HTTP request và các dạng request-target.
- Xây dựng quy tắc parse và chuẩn hóa method, path, query và header nhất quán.
- Nhận diện rủi ro từ percent-encoding, duplicate parameter, duplicate header và header framing mơ hồ.
- Hiểu vì sao proxy, gateway và origin server phải thống nhất cách xác định ranh giới request.
- Thiết kế kiểm thử end-to-end cho đường đi của request qua toàn bộ hệ thống.

## 1. Vì sao parsing không nhất quán là vấn đề bảo mật

Một request có thể được kiểm tra ở gateway rồi được parse lại ở ứng dụng. Nếu gateway và ứng dụng không đồng ý về method, path, query hoặc header nào đang có hiệu lực, kẻ gọi có thể khiến lớp bảo vệ kiểm tra một ý nghĩa trong khi lớp thực thi dùng ý nghĩa khác.

Ví dụ về sự lệch cách hiểu:

- Gateway giải mã path một lần, nhưng ứng dụng giải mã thêm lần nữa.
- Gateway dùng giá trị query parameter đầu tiên, còn backend dùng giá trị cuối cùng.
- Proxy gộp hai header trùng lặp, trong khi server phía sau chọn một header khác.
- CDN định tuyến theo một path đã chuẩn hóa, nhưng ứng dụng phân quyền theo path chưa chuẩn hóa.
- Proxy và origin server không thống nhất độ dài body do cách diễn giải `Content-Length` và `Transfer-Encoding` khác nhau.

Những khác biệt này có thể khiến request vượt qua kiểm tra ở một tầng rồi được xử lý theo cách khác ở tầng tiếp theo. Đây là nguyên nhân nền của nhiều dạng request smuggling và parser differential.

**Nguyên tắc:** xác định một cách diễn giải chuẩn cho mỗi request và bảo đảm mọi thành phần trong chuỗi xử lý tuân theo cùng hợp đồng. Nếu một request mơ hồ hoặc sai cú pháp, hãy từ chối sớm thay vì cố đoán ý định của người gửi.

## 2. Các thành phần cần parse thống nhất

Trong HTTP/1.1, request thường có request line, header fields, dòng trống và có thể có message body. Ví dụ khái quát:

```http
GET /products?category=books HTTP/1.1
Host: shop.example
Accept: application/json
```

Ứng dụng cần xử lý nhất quán ít nhất bốn thành phần:

| Thành phần | Câu hỏi bảo mật cần trả lời |
| --- | --- |
| Method | Request đang yêu cầu thao tác nào? Method có được nhận diện và cho phép ở route này không? |
| Path / request-target | Tài nguyên nào được yêu cầu sau khi parse và chuẩn hóa? |
| Query | Mỗi tham số có giá trị nào, có bị lặp hoặc diễn giải khác nhau giữa các tầng không? |
| Headers | Header nào có hiệu lực, header trùng lặp được xử lý ra sao và thông tin nào chỉ được tin từ proxy? |

Body cũng cần được parse theo `Content-Type`, charset và giới hạn kích thước đã công bố. Tuy nhiên, bài học này tập trung vào việc các tầng hiểu giống nhau về method, path, query và header trước khi chuyển request cho logic ứng dụng.

## 3. Parse method nhất quán

### 3.1. Method là token có quy tắc rõ ràng

HTTP method xác định ngữ nghĩa thao tác. Các method phổ biến gồm `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, `DELETE`, `OPTIONS` và `CONNECT`. Tên method là token phân biệt chữ hoa/chữ thường theo chuẩn HTTP; các method chuẩn thường được viết bằng chữ hoa.

Không tự ý lowercase mọi method rồi coi chúng tương đương. Hãy để parser HTTP xác định token, sau đó so sánh chính xác với danh sách method mà ứng dụng hỗ trợ. Nếu framework chuẩn hóa method, gateway và backend cần tuân theo cùng quy tắc.

### 3.2. Phân biệt method được nhận diện và method được phép

Hai quyết định khác nhau:

- **Method được nhận diện:** server biết method có ý nghĩa hoặc có triển khai handler tương ứng hay không.
- **Method được phép trên route:** endpoint có cho phép method đó với tài nguyên cụ thể hay không.

Ví dụ, một route hồ sơ có thể hỗ trợ `GET` và `PATCH`, nhưng không cho phép `DELETE`. Kiểm tra quyền cần gắn với cặp route-method và đối tượng cụ thể, không chỉ với path.

| Tình huống | Phản hồi thường dùng |
| --- | --- |
| Method không được server hỗ trợ | `501 Not Implemented` có thể phù hợp |
| Method được nhận diện nhưng route không cho phép | `405 Method Not Allowed` và header `Allow` phù hợp |
| Người dùng không có quyền thực hiện method đó | `403 Forbidden` hoặc phản hồi không tiết lộ tài nguyên theo policy |

Không để proxy cho phép một method mà backend xử lý theo ngữ nghĩa khác. Các kiểm soát rate limit, cache và authorization cũng phải dựa trên cùng method đã được parse.

### 3.3. Method override

Một số ứng dụng hỗ trợ method override qua query parameter hoặc header như `X-HTTP-Method-Override` để tương thích client cũ. Cơ chế này có thể khiến gateway kiểm tra `POST` trong khi framework chuyển thành `DELETE` hoặc `PATCH`.

Chỉ bật method override khi có nhu cầu rõ ràng. Nếu dùng:

- Chỉ cho phép override ở các endpoint và client được xác định.
- Dùng một nguồn override duy nhất; không cho query và header cùng lúc có quyền quyết định.
- Xác thực và phân quyền theo method cuối cùng sau override.
- Bảo đảm proxy, gateway, audit log và backend ghi nhận cùng method hiệu lực.
- Không cho phép override biến một request không an toàn thành thao tác thay đổi trạng thái mà bỏ qua CSRF protection.

## 4. Parse request-target và path

### 4.1. Hiểu các dạng request-target

HTTP có nhiều dạng request-target tùy loại request và vai trò của client:

| Dạng | Ví dụ | Ngữ cảnh thường gặp |
| --- | --- | --- |
| Origin-form | `/items/42?view=full` | Request thông thường tới origin server |
| Absolute-form | `https://shop.example/items/42` | Client gửi request qua forward proxy |
| Authority-form | `shop.example:443` | Request dùng method `CONNECT` |
| Asterisk-form | `*` | Request `OPTIONS` áp dụng cho server |

Gateway và origin server cần xử lý đúng dạng được phép trong vai trò của mình. Không dùng cùng một phép cắt chuỗi cho mọi request-target. Với ứng dụng web thông thường, framework thường cung cấp path đã parse; không nên tự phân tích lại request line bằng thao tác chuỗi tùy tiện.

### 4.2. Chuẩn hóa path một lần và nhất quán

Path có thể chứa percent-encoding, dấu chấm phân đoạn, dấu gạch chéo lặp, dấu gạch chéo ngược hoặc ký tự Unicode. Các tầng khác nhau có thể chuẩn hóa những dạng này khác nhau. Ví dụ, một tầng có thể coi `%2F` là ký tự slash được mã hóa, trong khi tầng khác giải mã nó thành dấu phân cách giữa các segment.

Hãy quy định rõ:

- Path được decode ở tầng nào và bao nhiêu lần.
- Có chấp nhận encoded slash (`%2F`) hoặc encoded backslash (`%5C`) không.
- Có gộp slash lặp hoặc xử lý dot segment (`.` và `..`) không.
- Cách xử lý percent-encoding không hợp lệ.
- Cách xử lý UTF-8 sai định dạng và Unicode normalization nếu ứng dụng cần.
- Router, authorization, cache và logging dùng cùng dạng path chuẩn nào.

Không decode lặp ở nhiều tầng. Không để gateway kiểm tra quyền trên một dạng path rồi backend định tuyến trên một dạng khác. Nếu encoded separator không cần thiết, từ chối rõ ràng ở biên. Nếu cần hỗ trợ, mọi thành phần phải thống nhất cách giải mã và cách chia segment.

### 4.3. Canonicalization trước routing và authorization

Một quy trình hợp lý là:

1. Parse request-target bằng parser HTTP/URL phù hợp.
2. Từ chối cú pháp sai, percent-encoding không hợp lệ và dạng không được hợp đồng hỗ trợ.
3. Áp dụng canonicalization được định nghĩa rõ, đúng một lần.
4. Định tuyến và kiểm tra authorization trên cùng biểu diễn path chuẩn.
5. Dùng cùng route identity cho cache key, audit log và các quyết định bảo mật liên quan.

Ví dụ, nếu một endpoint quản trị chỉ được phép truy cập qua route `/admin`, không nên để gateway kiểm tra prefix trên path chưa decode trong khi router backend decode trước khi định tuyến. Quyết định cho phép phải áp dụng trên cùng path mà ứng dụng thực sự sử dụng.

### 4.4. Không tự sửa path theo cách mơ hồ

Tránh các thao tác tự viết như thay mọi dấu `\\` thành `/`, decode tất cả `%xx` nhiều lần hoặc loại bỏ mọi đoạn `..` bằng regex. Những phép biến đổi này có thể làm hai tầng tạo ra kết quả khác nhau. Hãy dùng parser chuẩn và policy rõ ràng; nếu đầu vào không thể diễn giải duy nhất, từ chối thay vì tự đoán.

## 5. Parse query string nhất quán

### 5.1. Xác định quy tắc giải mã

Query string là phần sau dấu `?`. Các tham số thường được phân tách bằng `&`, và dấu `=` phân tách tên với giá trị đầu tiên. Cần quy định cách xử lý:

- Percent-encoding và ký tự UTF-8.
- Dấu `+`: trong `application/x-www-form-urlencoded`, `+` thường biểu diễn dấu cách; trong cách diễn giải URI query tổng quát, không nên tự động áp dụng quy tắc form nếu hợp đồng không quy định.
- Tham số không có dấu `=`.
- Giá trị rỗng và tham số bị thiếu.
- Tên tham số trùng lặp.
- Thứ tự tham số và giới hạn số lượng/kích thước.

Không để gateway và backend dùng hai parser query có quy tắc khác nhau. Ví dụ, nếu gateway kiểm tra giá trị đầu tiên của `role` nhưng backend dùng giá trị cuối cùng, một request có tham số trùng có thể vượt qua kiểm tra rồi được xử lý theo giá trị khác.

### 5.2. Quy định rõ duplicate parameter

Với mỗi tham số, chọn một chính sách:

- **Từ chối nếu trùng:** phù hợp với các trường đơn trị như `role`, `accountId`, `redirect` hoặc `pageSize`.
- **Chấp nhận danh sách:** phù hợp với trường đa trị như `tag`, `filter` hoặc `id` khi API công bố rõ semantics.
- **Chọn một giá trị theo quy tắc cố định:** chỉ dùng nếu hợp đồng nêu rõ first-wins hoặc last-wins và tất cả tầng áp dụng giống nhau.

Ví dụ schema:

| Tham số | Cardinality | Chính sách |
| --- | --- | --- |
| `page` | `0..1` | Từ chối nếu xuất hiện nhiều lần; mặc định theo API nếu thiếu |
| `sort` | `0..1` | Từ chối duplicate và chỉ nhận enum cho phép |
| `tag` | `0..N` | Giữ danh sách theo thứ tự nếu hợp đồng cần thứ tự |
| `redirect` | `0..1` | Từ chối duplicate; parse URL và kiểm tra origin |

Không dùng một quy tắc chung cho mọi query parameter. Quan trọng là gateway, ứng dụng, cache và middleware đều nhìn thấy cùng một tập giá trị với cùng semantics.

### 5.3. Giới hạn query

Đặt giới hạn cho tổng độ dài request-target, số tham số, độ dài tên và giá trị, số lần xuất hiện của mỗi tham số và kích thước sau decode. Từ chối percent-encoding sai định dạng và UTF-8 không hợp lệ theo policy. Giới hạn phải được áp dụng trước khi tạo cấu trúc dữ liệu lớn hoặc chạy truy vấn tốn tài nguyên.

Không nối query string thô vào log hoặc HTML. Ghi log theo trường có cấu trúc, giới hạn độ dài và che dữ liệu nhạy cảm. Nếu query được phản chiếu vào trang, vẫn cần output encoding theo ngữ cảnh HTML/attribute/URL.

## 6. Parse header fields nhất quán

### 6.1. Tên header không phân biệt chữ hoa/chữ thường

Tên header HTTP không phân biệt chữ hoa/chữ thường. `Content-Type`, `content-type` và `CONTENT-TYPE` biểu diễn cùng một tên field. Ứng dụng nên dùng API header chuẩn của server/framework thay vì tự tìm chuỗi trong raw header.

Giá trị header có quy tắc riêng theo từng field. Không thể áp dụng một quy tắc gộp hoặc trim chung mà không xem xét grammar của header đó. Parser cần từ chối ký tự điều khiển không hợp lệ, đặc biệt CR và LF trong giá trị, để tránh header injection và response splitting.

### 6.2. Header trùng lặp

Một số header có thể xuất hiện nhiều lần hoặc được gộp theo quy tắc danh sách; một số header khác không nên có nhiều giá trị. Chính sách phải dựa trên định nghĩa của từng field.

| Header | Cách xử lý cần chú ý |
| --- | --- |
| `Accept` | Có grammar danh sách; dùng parser media range thay vì so sánh chuỗi đơn giản |
| `Cache-Control` | Có thể có nhiều directive; không tùy tiện chọn một dòng |
| `Cookie` | Cú pháp và cách ghép phụ thuộc giao thức; dùng API cookie của server/framework |
| `Authorization` | Không tự gộp nhiều giá trị; từ chối trường hợp mơ hồ theo policy server |
| `Host` / `:authority` | Phải nhất quán với routing và virtual host; request mơ hồ cần bị từ chối |
| `Content-Length` | Nhiều giá trị hoặc giá trị mâu thuẫn có thể gây lệch message framing; cần xử lý nghiêm ngặt theo chuẩn |
| `Transfer-Encoding` | Phải được parser HTTP xử lý đúng grammar và thứ tự; không tự parse bằng chuỗi con |
| `Forwarded`, `X-Forwarded-*` | Chỉ tin giá trị do proxy được cấu hình tin cậy tạo hoặc ghi đè |

Đối với header đơn trị hoặc nhạy cảm, từ chối duplicate là lựa chọn an toàn nếu giao thức và framework cho phép. Với header có dạng danh sách, dùng parser chuyên dụng để gộp theo đúng quy tắc. Không để proxy chọn giá trị đầu tiên còn backend chọn giá trị cuối cùng.

### 6.3. Host và authority

Trong HTTP/1.1, `Host` xác định authority của request. HTTP/2 sử dụng pseudo-header `:authority`. Khi gateway chuyển đổi giữa HTTP/2 và HTTP/1.1, nó phải tạo biểu diễn tương đương và xử lý xung đột giữa các trường theo chuẩn.

Host có thể ảnh hưởng tới virtual host, tạo absolute URL, reset password link, redirect, cache key và kiểm soát origin. Không dùng `Host` hoặc `X-Forwarded-Host` tùy ý để tạo liên kết nhạy cảm. Nếu hệ thống đứng sau proxy, chỉ tin header forwarded từ proxy đã xác thực/giới hạn mạng và cấu hình proxy ghi đè giá trị do client gửi.

## 7. Message framing và request smuggling

### 7.1. Ranh giới request phải giống nhau ở mọi tầng

HTTP/1.1 dùng quy tắc framing để xác định phần body của request. `Content-Length` và `Transfer-Encoding` có vai trò trong việc xác định độ dài/chuyển mã body. Nếu proxy và origin server diễn giải các header này khác nhau, một tầng có thể nghĩ request kết thúc ở vị trí khác với tầng kia. Sự lệch ranh giới này là nền tảng của request smuggling.

Không nên cố tự xử lý message framing bằng mã ứng dụng. Hãy dùng HTTP server và proxy được duy trì, cập nhật bản vá, cấu hình parser nghiêm ngặt và tránh các chế độ tương thích mơ hồ. Request có framing không hợp lệ hoặc không rõ ràng nên bị từ chối và kết nối được xử lý theo khuyến nghị của nền tảng.

### 7.2. `Content-Length` và `Transfer-Encoding`

Các tầng cần thống nhất cách xử lý header liên quan đến độ dài body. Đặc biệt:

- Từ chối `Content-Length` không hợp lệ, giá trị âm, tràn số hoặc định dạng không được chuẩn hỗ trợ.
- Từ chối các giá trị `Content-Length` trùng lặp mâu thuẫn.
- Xử lý `Transfer-Encoding` theo parser HTTP chuẩn, không bằng regex hoặc tìm chuỗi `chunked`.
- Không để một tầng bỏ qua header mà tầng khác dùng để xác định ranh giới body.
- Cấu hình proxy và origin có hành vi nhất quán đối với request chứa cả `Content-Length` và `Transfer-Encoding`; lựa chọn an toàn thường là từ chối request mơ hồ tại biên.

Không tự viết một parser framing riêng ở middleware ứng dụng. Message framing thuộc trách nhiệm của HTTP stack. Middleware chỉ nên nhận request đã được parser chuẩn xác định ranh giới.

### 7.3. HTTP/2 và chuyển đổi giao thức

HTTP/2 dùng pseudo-header như `:method`, `:scheme`, `:authority` và `:path` thay cho request line HTTP/1.1. Khi proxy chuyển HTTP/2 sang HTTP/1.1, việc ánh xạ pseudo-header thành request line và header phải nhất quán. Các header connection-specific của HTTP/1.x không được dùng tùy tiện trong HTTP/2.

Kiểm tra gateway có từ chối pseudo-header thiếu, trùng, sai thứ tự hoặc xung đột với header thường theo chuẩn hay không. Đặc biệt, `:authority` và `Host` không được tạo ra hai hostname khác nhau cho cùng request. Không cho client gửi các header điều khiển hop-by-hop vượt qua ranh giới proxy theo cách làm thay đổi framing.

## 8. Header forwarded và ranh giới proxy tin cậy

Các header như `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host` và `X-Forwarded-Proto` thường mang thông tin client/protocol ban đầu khi request đi qua proxy. Nhưng client bên ngoài cũng có thể tự gửi header cùng tên.

Hãy:

- Chỉ tin forwarded header từ proxy nằm trong trust configuration.
- Cấu hình proxy xóa hoặc ghi đè giá trị do client cung cấp trước khi thêm giá trị chuẩn.
- Xác định rõ thứ tự và số hop được tin; không lấy phần tử đầu/cuối tùy tiện.
- Dùng cùng nguồn dữ liệu đã xác thực cho rate limit, audit, redirect và URL tuyệt đối.
- Không để backend trực tiếp truy cập từ Internet nếu thiết kế yêu cầu chỉ nhận request từ proxy tin cậy.

Nếu backend tin `X-Forwarded-Host` do client gửi, ứng dụng có thể tạo liên kết reset mật khẩu hoặc redirect tới hostname giả mạo. Nếu rate limiter tin sai `X-Forwarded-For`, người gọi có thể làm sai lệch địa chỉ client được ghi nhận. Trust boundary phải được định nghĩa ở cấu hình mạng và proxy, không chỉ bằng tên header.

## 9. Quy trình xử lý request nhất quán

Một quy trình tham khảo cho hệ thống có proxy và backend:

1. **Edge nhận request:** HTTP parser được cập nhật xác định framing, method, request-target và header hợp lệ.
2. **Kiểm tra cú pháp và giới hạn:** từ chối request line/request-target sai, header lỗi, kích thước quá lớn, duplicate nhạy cảm hoặc framing mơ hồ.
3. **Chuẩn hóa một lần:** tạo method, path, query và header representation theo hợp đồng; không decode lại ở tầng sau.
4. **Định tuyến:** route được chọn theo method và path đã chuẩn hóa.
5. **Xác thực và phân quyền:** áp dụng trên cùng route identity, method hiệu lực và đối tượng mà backend sẽ thao tác.
6. **Cache và rate limit:** dùng cùng method, authority, path và query semantics với tầng thực thi.
7. **Ghi log:** ghi request ID và các trường đã parse; giữ raw data chỉ khi có nhu cầu điều tra được phê duyệt, đồng thời giới hạn và làm sạch dữ liệu.
8. **Backend xử lý:** nhận request đã được proxy chuyển tiếp theo một quy tắc framing rõ ràng; không có bước middleware nào diễn giải lại theo cách khác.

Nếu proxy và backend đều parse request, hãy cấu hình và kiểm thử cả hai. Không giả định rằng việc gateway đã xác thực request có nghĩa backend có thể bỏ qua kiểm tra hợp đồng hoặc authorization.

## 10. Ví dụ hợp đồng parse cho một API

Giả sử API quản lý đơn hàng có endpoint `GET /orders` và `POST /orders`:

| Thành phần | Hợp đồng ví dụ | Quy tắc |
| --- | --- | --- |
| Method | `GET`, `POST` | So sánh chính xác; route khác method trả `405` |
| Path | `/orders` | Chỉ nhận dạng path chuẩn; từ chối encoded separator nếu không cần |
| Query `page` | `0..1` giá trị | Số nguyên dương trong giới hạn; duplicate bị từ chối |
| Query `status` | `0..N` giá trị | Mỗi giá trị thuộc enum; semantics danh sách được công bố |
| `Host` / `:authority` | Một authority hợp lệ | Khớp virtual host được cấu hình |
| `Authorization` | Một giá trị theo scheme hỗ trợ | Duplicate hoặc định dạng mơ hồ bị từ chối |
| Forwarded headers | Chỉ từ proxy tin cậy | Proxy ghi đè dữ liệu client gửi |
| Body framing | Theo HTTP parser chuẩn | Từ chối framing sai hoặc mâu thuẫn |

Hợp đồng này cần được triển khai thống nhất ở edge, gateway và backend. Nếu cache key bỏ qua `status` trong khi backend dùng nó để lọc kết quả, hoặc gateway chọn `page` đầu tiên còn backend chọn giá trị cuối, có thể xuất hiện cache inconsistency hoặc bypass policy.

## 11. Kiểm thử parser differential và đường đi end-to-end

Không chỉ unit test parser trong ứng dụng. Cần kiểm thử request qua đúng chuỗi thành phần triển khai, vì khác biệt có thể nằm giữa proxy và origin.

| Nhóm | Trường hợp kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| Method | Method chuẩn, method không hỗ trợ, method sai chữ hoa/thường | Mọi tầng áp dụng cùng quy tắc nhận diện và route policy |
| Method override | Header và query override cùng xuất hiện | Từ chối hoặc áp dụng đúng một cơ chế đã công bố |
| Path encoding | Percent-encoding hợp lệ/sai, encoded slash, dot segment | Cùng canonical path ở gateway và backend hoặc request bị từ chối |
| Path form | Origin-form, absolute-form, authority-form, asterisk-form | Chỉ chấp nhận dạng phù hợp với vai trò server/proxy |
| Query duplicate | Tham số đơn trị xuất hiện hai lần | Từ chối hoặc áp dụng semantics đã định nghĩa nhất quán |
| Query decoding | `+`, `%2B`, UTF-8 sai và percent-encoding lặp | Tất cả tầng dùng cùng quy tắc decode; không decode lặp |
| Header name | Tên header với các kiểu chữ khác nhau | Được xem là cùng tên field |
| Duplicate header | Header đơn trị và header dạng danh sách xuất hiện nhiều lần | Xử lý theo grammar từng field, không chọn giá trị khác nhau giữa các tầng |
| Host/authority | `Host` và `:authority` xung đột | Từ chối request mơ hồ |
| Message framing | `Content-Length` sai/trùng và xung đột với `Transfer-Encoding` | Parser biên từ chối theo cấu hình an toàn; không lệch ranh giới request |
| Forwarded header | Client tự gửi `X-Forwarded-Host` hoặc `X-Forwarded-For` | Proxy xóa/ghi đè; backend chỉ tin nguồn được cấu hình |
| HTTP/2 translation | Pseudo-header trùng, thiếu hoặc xung đột | Gateway từ chối hoặc ánh xạ đúng theo chuẩn |
| Cache and auth | Cùng request được nhìn qua cache, gateway và backend | Route, key và authorization dùng cùng semantics |

Kiểm thử request framing và request smuggling chỉ nên thực hiện trong môi trường được phép, với công cụ kiểm thử bảo mật phù hợp và không ảnh hưởng hệ thống production. Quan sát request ID, log ở từng tầng và response cuối cùng để xác định thành phần nào đã diễn giải khác nhau.

## 12. Logging và xử lý lỗi

Log cần ghi nhận dạng request đã được parse để hỗ trợ điều tra, nhưng không nên ghi toàn bộ header hoặc query không giới hạn. Các trường như `Authorization`, cookie, token, query chứa thông tin cá nhân và dữ liệu body nhạy cảm phải được che hoặc loại bỏ theo policy.

Nên ghi:

- Request ID/correlation ID được tạo hoặc xác minh tại biên tin cậy.
- Method và route template đã chuẩn hóa.
- Status code, thời gian xử lý và upstream đã chọn.
- Mã lý do từ chối như `invalid_request_target`, `duplicate_singleton_header` hoặc `ambiguous_framing`.
- Thông tin proxy/client chỉ sau khi áp dụng trust configuration.

Không phản chiếu raw request line hoặc header vào trang lỗi. Nếu ghi giá trị không tin cậy, dùng structured logging, giới hạn độ dài và xử lý ký tự điều khiển để tránh log injection.

## 13. Danh sách rà soát khi triển khai

- Edge, gateway và backend có dùng parser HTTP được duy trì và cùng quy tắc framing không?
- Method có được nhận diện chính xác và phân quyền theo method cuối cùng không?
- Method override có bị giới hạn và ghi nhận nhất quán không?
- Request-target được parse theo đúng form và path được canonicalize một lần không?
- Router, authorization, cache và log có dùng cùng path chuẩn không?
- Query duplicate, dấu `+`, percent-encoding và UTF-8 có semantics rõ ràng không?
- Header trùng lặp có được xử lý theo grammar từng field không?
- `Host` và `:authority` có nhất quán; forwarded headers chỉ được tin từ proxy cấu hình không?
- `Content-Length` và `Transfer-Encoding` có được xử lý bởi HTTP stack chuẩn, từ chối framing mơ hồ không?
- Chuyển đổi HTTP/2 sang HTTP/1.1 có kiểm soát pseudo-header và hop-by-hop header không?
- Bộ kiểm thử end-to-end có xác nhận cache, gateway và backend diễn giải cùng một request không?
- Log có ghi dạng chuẩn hóa mà vẫn che token, cookie và dữ liệu nhạy cảm không?

Parse method, path, query và header nhất quán là điều kiện nền để routing, authentication, authorization, cache và logging cùng hiểu một request theo một nghĩa. Dùng parser chuẩn, từ chối dữ liệu mơ hồ, chuẩn hóa một lần và kiểm thử qua toàn bộ chuỗi proxy tới origin giúp giảm parser differential, request smuggling và các lỗi bypass kiểm soát ở ranh giới HTTP.
