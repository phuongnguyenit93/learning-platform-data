# Rà soát HTTP request header

HTTP request header là một phần của bề mặt tấn công web vì nó mang thông tin về đích đến, danh tính, phiên, kiểu nội dung, nguồn yêu cầu, khả năng client và cách các lớp trung gian xử lý request. Header thường được tạo hoặc điều khiển một phần bởi client. Nếu reverse proxy, CDN, WAF, API gateway và ứng dụng diễn giải cùng một request khác nhau, hệ thống có thể định tuyến sai, xác thực sai, ghi log thiếu hoặc áp dụng cache không đúng.

Rà soát request header giúp nhóm hiểu header nào được chấp nhận, header nào được tin cậy, lớp nào có quyền thêm hoặc thay đổi chúng, và ứng dụng sử dụng giá trị đó cho quyết định bảo mật nào. Những trường như Host, Forwarded, X-Forwarded-For, Authorization, Cookie, Origin, Content-Length và Transfer-Encoding có thể ảnh hưởng trực tiếp tới định tuyến, xác thực, phân quyền, xử lý nội dung hoặc ranh giới giữa các thành phần.

Một header xuất hiện trong request không tự động là dữ liệu đáng tin. Kể cả header do proxy thêm cũng chỉ đáng tin khi proxy đó nằm trong chuỗi được xác nhận, loại bỏ giá trị do client tự gửi và ghi lại giá trị theo quy tắc rõ ràng. Bài học này hướng dẫn cách kiểm kê, phân loại, phân tích luồng xử lý, nhận diện rủi ro và gia cố việc xử lý HTTP request header trong phạm vi được phép.

## 1. Request header trong bề mặt tấn công web

HTTP request gồm dòng yêu cầu hoặc các pseudo-header của HTTP/2 và HTTP/3, các header field, dòng trống và phần thân nếu có. Header truyền metadata để máy chủ và các thành phần trung gian hiểu request.

Ví dụ request HTTP/1.1 minh họa:

~~~http
GET /account/profile HTTP/1.1
Host: app.example.org
Accept: application/json
Accept-Language: vi
Authorization: Bearer <access-token>
X-Request-ID: 8f3a2c1d
~~~

Ví dụ trên chỉ minh họa cấu trúc; token là placeholder. Không đưa credential thật vào tài liệu, log hoặc ví dụ kiểm thử.

Cần phân biệt:

- **Request header:** metadata do client hoặc thành phần trung gian gửi tới server.
- **Response header:** metadata do server gửi lại client, ví dụ Content-Security-Policy, Strict-Transport-Security hoặc Set-Cookie.
- **HTTP/2 và HTTP/3 pseudo-header:** các trường bắt đầu bằng dấu hai chấm như :method, :scheme, :authority và :path; chúng biểu diễn thông tin tương ứng của request trong giao thức nhị phân.
- **Hop-by-hop header:** thông tin chỉ áp dụng cho một kết nối hoặc một chặng truyền; proxy phải xử lý theo quy tắc giao thức thay vì chuyển tiếp tùy tiện.
- **End-to-end header:** thông tin được truyền xuyên qua các chặng theo ngữ nghĩa của HTTP, trừ khi có quy tắc cụ thể yêu cầu thay đổi.

Request header là bề mặt đầu vào vì client có thể gửi giá trị do họ kiểm soát. Giá trị đó có thể được dùng cho quyết định quan trọng như chọn tenant, xác định IP nguồn, xây dựng URL, kiểm tra nguồn CORS, xác thực client, chọn backend hoặc tạo khóa cache.

## 2. Mô hình luồng header qua các lớp web

Một request thường đi qua nhiều thành phần trước khi đến ứng dụng. Mỗi lớp có thể đọc, thêm, xóa, chuẩn hóa hoặc chuyển tiếp header.

~~~mermaid
flowchart LR
    C[Browser hoặc API client] --> E[CDN / WAF]
    E --> P[Reverse proxy / Load balancer]
    P --> G[API gateway]
    G --> A[Application]
    A --> S[Service hoặc data store]
    E -->|Edge metadata| L[Central logging]
    P -->|Proxy metadata| L
    G -->|Gateway metadata| L
    A -->|Application event| L
~~~

Cần xác định tại mỗi chặng:

1. Header nào được nhận từ chặng trước?
2. Header nào bị loại bỏ hoặc ghi đè?
3. Header nào được thêm bởi thành phần đó?
4. Header nào được chuyển tiếp nguyên trạng?
5. Header nào được dùng để định tuyến hoặc ra quyết định bảo mật?
6. Header nào được ghi log, che giá trị hoặc loại khỏi log?
7. Khi có lỗi phân tích cú pháp, thành phần sẽ từ chối, chuẩn hóa hay cố gắng phục hồi?

Sự khác biệt giữa các lớp là nguồn gốc của nhiều vấn đề. Ví dụ, CDN có thể chọn backend theo Host, proxy tiếp theo có thể tạo lại Host, còn ứng dụng lại dùng X-Forwarded-Host để tạo liên kết đặt lại mật khẩu. Nếu các lớp không thống nhất nguồn dữ liệu có thẩm quyền, một giá trị do client gửi có thể ảnh hưởng đến quyết định nội bộ.

## 3. Kiểm kê các header quan trọng

Bắt đầu bằng việc lập danh mục header quan sát được ở từng điểm vào và từng lớp. Không chỉ ghi tên header; cần ghi nguồn, cách xử lý, consumer và quyết định mà nó ảnh hưởng.

| Nhóm | Header thường gặp | Vai trò |
|---|---|---|
| Định tuyến | Host, :authority | Chọn hostname hoặc virtual host |
| Proxy và nguồn kết nối | Forwarded, X-Forwarded-For, X-Forwarded-Host, X-Forwarded-Proto, X-Real-IP | Chuyển thông tin client và kết nối qua proxy |
| Xác thực | Authorization, Cookie, Proxy-Authorization | Chuyển credential hoặc thông tin phiên |
| Nội dung request | Content-Type, Content-Length, Content-Encoding | Mô tả định dạng và kích thước phần thân |
| Đóng khung thông điệp | Transfer-Encoding, Trailer | Điều khiển cách truyền và kết thúc nội dung |
| Nguồn trình duyệt | Origin, Referer, Sec-Fetch-Site, Sec-Fetch-Mode | Cung cấp ngữ cảnh nguồn và cách điều hướng |
| Đàm phán nội dung | Accept, Accept-Language, Accept-Encoding | Thể hiện loại nội dung client chấp nhận |
| Cache và điều kiện | Cache-Control, If-None-Match, If-Modified-Since, Range | Điều khiển cache, xác thực phiên bản và tải từng phần |
| Client và tương quan | User-Agent, X-Request-ID, traceparent | Mô tả client và liên kết request |
| Header tùy chỉnh | X-Tenant-ID, X-Internal-User, X-Role | Metadata do hệ thống hoặc client định nghĩa |

Tên header không đủ để kết luận mức độ tin cậy. Một header tùy chỉnh có thể tác động tới quyền truy cập; một header chuẩn có thể chỉ phục vụ hiển thị. Phải xem mã nguồn, cấu hình gateway và cách ứng dụng sử dụng giá trị.

### 3.1. Sổ đăng ký header

Với mỗi header quan trọng, ghi nhận:

| Thuộc tính | Nội dung |
|---|---|
| Tên và chuẩn | Tên header, quy tắc giao thức liên quan |
| Nguồn | Client, CDN, proxy, gateway, service nội bộ |
| Có thể bị client điều khiển? | Có, không hoặc chỉ một phần |
| Thành phần ghi đè | Lớp có quyền tạo giá trị đáng tin cậy |
| Consumer | Thành phần đọc hoặc sử dụng header |
| Mục đích | Định tuyến, xác thực, phân quyền, cache, log hoặc nội dung |
| Quy tắc xác thực | Allowlist, cú pháp, kích thước, số lần xuất hiện |
| Quy tắc chuyển tiếp | Giữ, loại bỏ, chuẩn hóa hoặc tạo lại |
| Dữ liệu nhạy cảm | Credential, định danh, IP hoặc dữ liệu cá nhân |
| Bằng chứng | Cấu hình, mã nguồn, log đã che dữ liệu và người xác nhận |

Sổ đăng ký cần được cập nhật khi thêm proxy, thay gateway, đổi framework, bật HTTP/2 hoặc thay đổi cơ chế xác thực.

## 4. Header định tuyến: Host và :authority

Host trong HTTP/1.1 xác định hostname của request. Trong HTTP/2 và HTTP/3, :authority mang thông tin authority tương ứng. Các thành phần có thể dùng giá trị này để chọn virtual host, backend, tenant hoặc tạo URL tuyệt đối.

Rủi ro phát sinh khi hệ thống chấp nhận hostname không nằm trong danh sách hợp lệ hoặc khi các lớp khác nhau dùng các nguồn authority khác nhau.

Các câu hỏi cần kiểm tra:

- Có allowlist hostname cho từng ứng dụng không?
- CDN, load balancer, gateway và ứng dụng có cùng quy tắc chọn host không?
- Host lạ hoặc authority không hợp lệ có bị từ chối sớm không?
- Ứng dụng có dùng Host để tạo liên kết reset mật khẩu, URL callback hoặc nội dung email không?
- Có thể chọn tenant chỉ bằng cách thay Host không?
- Host có được ghi log và giám sát khi không khớp cấu hình không?

**Host header injection** có thể xảy ra khi ứng dụng dùng Host do client gửi để tạo URL tuyệt đối, liên kết khôi phục tài khoản hoặc nội dung chuyển hướng mà không kiểm tra. Điều này có thể dẫn đến liên kết sai đích hoặc nội dung bị gắn với hostname không mong muốn.

Biện pháp kiểm soát:

- Dùng danh sách hostname được cấu hình rõ ràng.
- Chọn canonical host ở edge hoặc gateway và từ chối host không được hỗ trợ.
- Không xây dựng URL bảo mật từ Host tùy ý; dùng cấu hình public base URL đã được phê duyệt.
- Không dùng Host làm bằng chứng xác thực hoặc bằng chứng quyền truy cập.
- Kiểm tra tính nhất quán giữa Host và :authority khi chuyển giao giữa giao thức.
- Ghi nhận request bị từ chối do host không hợp lệ mà không lưu dữ liệu nhạy cảm.

## 5. Header proxy: Forwarded và X-Forwarded-*

Khi ứng dụng đứng sau CDN hoặc reverse proxy, địa chỉ kết nối mà ứng dụng nhìn thấy thường là địa chỉ của proxy. Proxy có thể truyền thông tin về client ban đầu qua Forwarded hoặc các header X-Forwarded-*.

Các header thường gặp:

| Header | Thông tin thường được biểu diễn |
|---|---|
| Forwarded | for, by, host và proto theo cú pháp chuẩn |
| X-Forwarded-For | Địa chỉ IP được cho là của client hoặc các proxy trước đó |
| X-Forwarded-Host | Host ban đầu được proxy nhận |
| X-Forwarded-Proto | Scheme ban đầu như http hoặc https |
| X-Forwarded-Port | Port ban đầu |
| X-Real-IP | Địa chỉ IP client theo quy ước của một số proxy |

Các header này có thể bị client gửi trực tiếp nếu edge không loại bỏ hoặc ghi đè chúng. Nếu ứng dụng tin giá trị từ mọi nguồn, người dùng có thể giả mạo IP nguồn, scheme hoặc host trong các quyết định như allowlist, audit, rate limit hoặc tạo URL.

Nguyên tắc xử lý:

1. Xác định chính xác các proxy được tin cậy và thứ tự các hop.
2. Tại điểm biên tin cậy, xóa giá trị Forwarded và X-Forwarded-* do client cung cấp hoặc xử lý chúng theo cấu hình đã kiểm chứng.
3. Proxy tin cậy tạo lại hoặc nối thêm thông tin theo một quy tắc nhất quán.
4. Ứng dụng chỉ đọc forwarded metadata từ kết nối đến qua proxy đã được cấu hình tin cậy.
5. Giới hạn số hop và xác thực cú pháp địa chỉ.
6. Không dùng forwarded header làm yếu tố xác thực người dùng.
7. Không cho phép client tự chọn X-Forwarded-Host để tạo URL bảo mật.

Ví dụ về luồng tin cậy:

~~~text
Client
  -> CDN: loại bỏ forwarded header không đáng tin
  -> Reverse proxy: ghi nhận client IP theo cấu hình
  -> Gateway: chỉ chấp nhận metadata từ proxy đã tin cậy
  -> Application: dùng trusted client address cho mục đích đã xác định
~~~

Không nên lấy phần tử đầu tiên hoặc cuối cùng của X-Forwarded-For một cách tùy tiện. Cách chọn địa chỉ phụ thuộc topology và danh sách proxy tin cậy. Nếu topology thay đổi, cần cập nhật cấu hình và kiểm thử lại.

## 6. Header xác thực và phiên: Authorization, Cookie

Authorization thường mang thông tin xác thực như Bearer token hoặc cơ chế xác thực khác. Cookie có thể mang session identifier, refresh token hoặc trạng thái ứng dụng. Đây là các header có độ nhạy cảm cao.

Các rủi ro thường gặp:

- Credential bị ghi vào access log, trace, error report hoặc debug output.
- Token bị chuyển tiếp tới upstream không cần thiết.
- Proxy hoặc middleware xử lý nhiều Authorization header theo cách khác nhau.
- Cookie không được giới hạn đúng domain, path hoặc thuộc tính bảo vệ.
- Session token cũ vẫn còn hiệu lực sau khi người dùng đăng xuất hoặc đổi mật khẩu.
- Cache lưu response cá nhân hóa dựa trên request có Cookie hoặc Authorization.
- Header bị cắt ngắn do giới hạn kích thước và ứng dụng xử lý không nhất quán.

Kiểm soát đề xuất:

- Chỉ chấp nhận cơ chế xác thực được ứng dụng hỗ trợ.
- Từ chối request có nhiều Authorization header hoặc biểu diễn mơ hồ theo chính sách rõ ràng.
- Không ghi giá trị Authorization hoặc Cookie vào log.
- Giới hạn nơi credential được chuyển tiếp; xóa header trước khi gọi dịch vụ không cần nó.
- Đặt thuộc tính Cookie phù hợp: Secure, HttpOnly, SameSite và phạm vi Domain/Path tối thiểu.
- Xoay vòng hoặc thu hồi session khi có sự kiện bảo mật.
- Không cache response nhạy cảm trừ khi chính sách cache đã được thiết kế và kiểm thử.
- Dùng secret redaction tại gateway, ứng dụng, APM và hệ thống hỗ trợ.

Nếu ứng dụng dùng nhiều lớp xác thực, cần mô tả thứ tự xử lý. Ví dụ, gateway xác thực token nhưng ứng dụng vẫn phải kiểm tra quyền nghiệp vụ đối với tài nguyên. Sự hiện diện của Authorization header không tự chứng minh người dùng có quyền thực hiện mọi hành động.

## 7. Header về nguồn trình duyệt: Origin, Referer và Fetch Metadata

Origin cho biết origin của trang khởi tạo request trong các ngữ cảnh trình duyệt nhất định. Referer có thể chứa URL nguồn, tùy chính sách trình duyệt và referrer policy. Các header Sec-Fetch-* cung cấp ngữ cảnh về site, mode, destination và user activation.

Chúng hữu ích cho kiểm soát CSRF và chính sách truy cập từ trình duyệt, nhưng không phải bằng chứng danh tính mạnh. Client không phải trình duyệt có thể gửi header tùy ý.

Cần xem xét:

- Origin có được so sánh với allowlist scheme, host và port không?
- Ứng dụng có phân biệt origin null và origin bị thiếu không?
- CORS có cho phép credential chỉ với các origin cụ thể không?
- Có phản chiếu Origin vào Access-Control-Allow-Origin mà không kiểm tra không?
- Referer có bị dùng làm yếu tố xác thực hoặc phân quyền không?
- Sec-Fetch-Site có được dùng như một lớp tín hiệu bổ sung thay vì kiểm soát duy nhất không?
- Request không phải trình duyệt có đường xác thực và chính sách riêng không?

CORS là cơ chế để trình duyệt kiểm soát việc JavaScript đọc response giữa các origin. Nó không thay thế xác thực, phân quyền hoặc bảo vệ CSRF. Không cho phép mọi origin có credential chỉ vì request có Origin header.

Đối với thao tác thay đổi trạng thái dựa trên cookie, dùng token chống CSRF và kiểm tra origin theo chính sách phù hợp. Không dùng Referer đơn lẻ vì header có thể bị lược bỏ hoặc thay đổi theo môi trường.

## 8. Header mô tả nội dung và đóng khung request

Content-Type mô tả loại nội dung trong body; Content-Length cho biết độ dài body; Transfer-Encoding mô tả cách truyền nội dung trong một số phiên bản HTTP. Những trường này ảnh hưởng tới cách proxy và ứng dụng xác định ranh giới request.

Nếu các thành phần diễn giải framing khác nhau, có thể xuất hiện request desynchronization hoặc HTTP request smuggling. Đây là nhóm rủi ro nghiêm trọng vì proxy và backend có thể không đồng ý request kết thúc ở đâu, khiến dữ liệu của các request bị hiểu lệch.

Các điểm cần kiểm tra:

- Proxy và backend có dùng parser tương thích không?
- Request có cả Content-Length và Transfer-Encoding trong tình huống không được hỗ trợ không?
- Header đóng khung bị lặp hoặc có cú pháp bất thường được xử lý thế nào?
- HTTP/2 hoặc HTTP/3 được chuyển đổi sang HTTP/1.1 ở lớp nào?
- Proxy có tạo lại framing khi chuyển giao giao thức không?
- Request malformed có bị từ chối nhất quán ở edge không?
- Có giới hạn body size và timeout thống nhất không?

Biện pháp phòng thủ:

- Dùng phiên bản proxy, gateway và server đã được hỗ trợ và cập nhật.
- Chuẩn hóa cách phân tích request tại điểm biên.
- Từ chối request có framing mơ hồ hoặc không hợp lệ theo chuẩn.
- Không để backend tự diễn giải lại một request mà edge đã hiểu theo cách khác.
- Khi chuyển từ HTTP/2 hoặc HTTP/3 sang HTTP/1.1, dùng cơ chế chuyển đổi được kiểm thử.
- Giới hạn kích thước header, body, số trường và thời gian đọc request.
- Theo dõi lỗi parser và các request bị từ chối.

Không kiểm tra request smuggling bằng cách gửi chuỗi framing gây mất đồng bộ tới production nếu chưa có phạm vi và môi trường thử nghiệm chuyên biệt. Ưu tiên kiểm tra cấu hình, phiên bản, test harness và môi trường staging được kiểm soát.

## 9. Header tùy chỉnh và quyết định bảo mật

Ứng dụng thường định nghĩa header riêng như X-Tenant-ID, X-Internal-User, X-Role, X-Original-URL hoặc X-Request-Source. Những header này có thể thuận tiện cho tích hợp nhưng tạo rủi ro nếu client có thể tự đặt giá trị.

Các nguyên tắc:

- Không dùng header do client gửi để cấp role, xác định người dùng đã xác thực hoặc bỏ qua kiểm tra quyền.
- Header nội bộ phải được tạo bởi thành phần có thẩm quyền và client không thể giả mạo qua edge.
- Xóa hoặc ghi đè header nội bộ do client gửi trước khi chuyển vào mạng tin cậy.
- Định nghĩa schema, kiểu dữ liệu, độ dài và giá trị cho phép.
- Tránh đặt tên header khiến người vận hành nhầm với dữ liệu đã xác thực.
- Gắn owner và mục đích cho từng header tùy chỉnh.
- Xác minh các service downstream không tự tin vào header mà upstream chưa xác thực.

Ví dụ, X-Tenant-ID có thể được dùng để chọn tenant. Nếu ứng dụng nhận giá trị này trực tiếp từ client mà không đối chiếu với danh tính đã xác thực, người dùng có thể yêu cầu truy cập tenant khác. Tenant context nên được suy ra từ identity và quyền, sau đó được truyền giữa các service qua kênh tin cậy.

## 10. Header cache và nguy cơ cache poisoning

Cache có thể nằm ở CDN, reverse proxy, gateway hoặc ứng dụng. Cache key thường được tạo từ URL và một tập hợp header được chọn. Nếu cache bỏ qua header có ảnh hưởng tới response, người dùng có thể nhận nội dung được tạo cho ngữ cảnh khác.

Các header liên quan:

- Cache-Control và Pragma.
- Vary.
- Accept-Encoding và Accept-Language.
- Authorization và Cookie.
- Conditional headers như If-None-Match.
- Header tùy chỉnh dùng để chọn tenant, locale hoặc nội dung.

Rủi ro gồm:

- Cache key không bao gồm header làm thay đổi response.
- Response cá nhân hóa bị lưu và trả cho người dùng khác.
- Host hoặc forwarded header ảnh hưởng nội dung nhưng không được đưa vào cache key hoặc bị chuẩn hóa sai.
- Cache xử lý query và header khác với backend.
- Cache bỏ qua chỉ thị private hoặc no-store ở một lớp.

Kiểm soát:

- Xác định rõ response nào được phép cache.
- Không cache response có dữ liệu cá nhân hoặc credential trừ khi có thiết kế riêng.
- Cấu hình cache key phù hợp với mọi header thực sự ảnh hưởng response.
- Dùng Vary có chủ đích và tránh tạo quá nhiều biến thể không cần thiết.
- Chuẩn hóa Host và forwarded metadata trước khi cache.
- Kiểm thử hành vi cache giữa các user, tenant và ngôn ngữ.
- Kiểm tra quy tắc purge khi thay đổi nội dung hoặc cấu hình.

Không suy luận cache poisoning chỉ từ việc response có Vary hoặc một header tùy chỉnh. Cần xác minh cache key, response và ngữ cảnh người nhận bằng môi trường được phép.

## 11. Header injection và xử lý ký tự

Một số ứng dụng đưa giá trị header vào response header, log, email, URL hoặc nội dung HTML. Nếu giá trị chứa ký tự điều khiển không được xử lý, có thể phát sinh header injection, response splitting hoặc log injection.

Các điểm rủi ro:

- Ứng dụng phản chiếu User-Agent, Referer hoặc X-Forwarded-Host vào response.
- Giá trị header được ghép vào Location hoặc Content-Disposition.
- Header tùy chỉnh được đưa vào log theo định dạng dòng.
- Dữ liệu header được chuyển vào lệnh hoặc template mà không kiểm tra.
- Framework và proxy có cách xử lý CR/LF hoặc control character khác nhau.

Biện pháp:

- Dùng API header an toàn của framework thay vì ghép chuỗi thủ công.
- Từ chối CR, LF và ký tự điều khiển không được phép trong giá trị header.
- Áp dụng allowlist cho hostname, filename, MIME type và các giá trị được phản chiếu.
- Mã hóa hoặc cấu trúc hóa dữ liệu khi ghi log.
- Không đưa toàn bộ header thô vào response hoặc thông báo lỗi.
- Kiểm tra lỗi validation ở cả gateway và ứng dụng.

Không cố gắng làm sạch một giá trị không hợp lệ bằng cách xóa tùy tiện ký tự rồi tiếp tục dùng nó cho quyết định bảo mật. Với dữ liệu có ý nghĩa cấu trúc, nên từ chối giá trị không hợp lệ và ghi nhận sự kiện.

## 12. Header trùng lặp, thứ tự và chuẩn hóa

Tên header không phân biệt chữ hoa và chữ thường theo HTTP. Một số header có thể xuất hiện nhiều lần; cách kết hợp phụ thuộc ngữ nghĩa của từng trường. Không thể áp dụng quy tắc nối bằng dấu phẩy cho mọi header.

Ví dụ, Cookie, Set-Cookie, Authorization, Content-Length và các trường list-valued có quy tắc khác nhau. Set-Cookie là response header nhưng minh họa rõ vì sao không nên gộp tùy tiện các trường lặp. Đối với request, các parser khác nhau có thể xử lý header trùng lặp theo cách khác nhau.

Cần kiểm tra:

- Header nào được phép lặp?
- Header nào phải xuất hiện tối đa một lần?
- Thứ tự header có được bảo toàn qua proxy không?
- Framework có gộp giá trị lặp không?
- Proxy và backend có cùng quy tắc không?
- Header name có được chuẩn hóa về dạng nhất quán không?
- HTTP/2 có từ chối header name viết hoa theo quy tắc giao thức không?
- Header không hợp lệ có bị từ chối hay tự động sửa?

Thiết kế an toàn nên xác định chính sách rõ ràng cho từng header quan trọng. Với header có tác động bảo mật cao, từ chối trường hợp lặp hoặc mơ hồ nếu chuẩn và ứng dụng không định nghĩa cách xử lý an toàn. Không dựa vào giả định rằng mọi lớp đều chọn cùng một giá trị.

## 13. Giới hạn kích thước và chống lạm dụng tài nguyên

Header có thể chứa nhiều trường, giá trị rất dài hoặc nhiều dữ liệu không cần thiết. Nếu không giới hạn, việc phân tích request có thể tiêu tốn bộ nhớ, CPU và thời gian kết nối.

Các giới hạn cần thống nhất:

- Tổng kích thước header.
- Kích thước tối đa của một header field.
- Số lượng header field.
- Kích thước request line hoặc pseudo-header.
- Kích thước body.
- Thời gian nhận header và body.
- Số kết nối đồng thời và tốc độ request.
- Số lần redirect hoặc hop proxy được phép.

Giới hạn phải tương thích với nhu cầu nghiệp vụ như cookie hợp lệ, token và metadata tracing. Nếu một lớp cho phép kích thước lớn hơn lớp sau, request có thể bị cắt hoặc bị từ chối ở vị trí khó dự đoán. Cấu hình cần được kiểm tra xuyên suốt CDN, load balancer, gateway và ứng dụng.

Theo dõi các tín hiệu như header quá dài, số trường bất thường, parser error, timeout và tỷ lệ request bị từ chối. Không ghi giá trị thô của header chứa credential hoặc dữ liệu cá nhân.

## 14. HTTP/2, HTTP/3 và chuyển đổi giao thức

HTTP/2 và HTTP/3 dùng framing nhị phân và pseudo-header để biểu diễn thông tin request. Các giao thức này có quy tắc riêng về thứ tự pseudo-header, header name, kết nối và chuyển đổi sang HTTP/1.1.

Khi kiến trúc có nhiều giao thức:

- Xác định giao thức client-to-edge và edge-to-backend.
- Kiểm tra cách proxy chuyển đổi pseudo-header thành request line và Host.
- Từ chối pseudo-header không hợp lệ hoặc thứ tự không được phép.
- Đảm bảo header connection-specific không bị chuyển tiếp sai.
- Kiểm tra cách xử lý Content-Length và framing sau chuyển đổi.
- Cập nhật proxy và server theo khuyến nghị của nhà cung cấp.
- Kiểm thử parser consistency bằng test suite trong môi trường được phép.

Một cấu hình hoạt động đúng với HTTP/1.1 chưa chắc có hành vi tương đương khi client dùng HTTP/2 hoặc HTTP/3. Cần kiểm tra từng đường giao thức thực tế và các điểm chuyển đổi.

## 15. Logging, quan sát và bảo vệ dữ liệu header

Log header giúp điều tra định tuyến, lỗi và lạm dụng, nhưng log toàn bộ request header có thể làm lộ token, cookie, định danh cá nhân và thông tin nội bộ.

Nên thiết kế logging theo allowlist:

| Dữ liệu | Cách xử lý |
|---|---|
| Host đã chuẩn hóa | Ghi nếu cần cho định tuyến và điều tra |
| User-Agent | Ghi có giới hạn, xem xét dữ liệu cá nhân và độ dài |
| X-Request-ID / traceparent | Ghi để liên kết sự kiện, xác thực định dạng |
| Forwarded metadata | Chỉ ghi giá trị đã xác định nguồn tin cậy và theo chính sách |
| Authorization | Không ghi giá trị; có thể ghi loại cơ chế xác thực |
| Cookie | Không ghi giá trị; chỉ ghi trạng thái cần thiết |
| Referer | Che query hoặc loại bỏ nếu có nguy cơ chứa dữ liệu nhạy cảm |
| Header tùy chỉnh | Chỉ ghi khi đã phân loại và có lý do |
| Parser error | Ghi loại lỗi, vị trí xử lý và request ID |

Các biện pháp bổ sung:

- Dùng redaction tại mọi lớp thu thập log, trace và telemetry.
- Kiểm soát quyền truy cập và thời gian lưu giữ log.
- Tránh ghi raw header trong exception hoặc debug mode ở production.
- Tạo correlation ID ở điểm tin cậy nếu client cung cấp giá trị không đáng tin.
- Giữ metadata đủ để phân tích sự khác biệt giữa các lớp mà không lưu secret.
- Cảnh báo khi có header lạ hoặc header nội bộ xuất hiện từ nguồn client.

## 16. Quy trình rà soát và kiểm thử header

Một cuộc rà soát có chất lượng cần kết hợp cấu hình, mã nguồn, tài liệu và kiểm thử có phạm vi.

### Bước 1: Lập phạm vi

Ghi rõ domain, hostname, môi trường, giao thức, điểm vào, proxy và gateway được phép rà soát. Xác định loại request, tài khoản kiểm thử và giới hạn tốc độ. Không mở rộng sang hệ thống bên thứ ba chỉ vì nó xuất hiện trong header hoặc redirect.

### Bước 2: Thu thập baseline

Ghi lại request header được hỗ trợ theo tài liệu và cấu hình. Lấy mẫu từ log đã che dữ liệu hoặc request kiểm thử được phê duyệt. Phân loại header do client gửi và header do proxy tạo.

### Bước 3: Lần theo consumer

Tìm nơi ứng dụng đọc Host, Forwarded, Authorization, Cookie, Origin, Content-Type và header tùy chỉnh. Xác định header nào ảnh hưởng định tuyến, tenant, xác thực, phân quyền, cache hoặc tạo response.

### Bước 4: Đối chiếu các lớp

So sánh cách CDN, WAF, reverse proxy, gateway và backend xử lý:

- Header thiếu hoặc không hợp lệ.
- Header lặp.
- Giá trị có chữ hoa/thường khác nhau.
- Host hoặc forwarded metadata không nằm trong allowlist.
- Request chuyển giữa HTTP/2, HTTP/3 và HTTP/1.1.
- Header có kích thước vượt giới hạn.
- Content-Length và Transfer-Encoding theo quy tắc framing.

### Bước 5: Kiểm thử an toàn

Trong môi trường được phép, dùng request vô hại để xác nhận chính sách: host hợp lệ được chấp nhận, host không hợp lệ bị từ chối, client không thể tự đặt trusted proxy metadata, credential không bị ghi log và header quá giới hạn được xử lý nhất quán.

Không thử làm mất đồng bộ request, vượt xác thực, truy cập tenant khác hoặc gây tải trên production nếu chưa có phê duyệt cụ thể. Với parser differential hoặc request smuggling, ưu tiên test harness và staging có cấu hình gần production.

### Bước 6: Ghi nhận và khắc phục

Mỗi phát hiện cần có header liên quan, thành phần xử lý, nguồn dữ liệu, bằng chứng, tác động, owner và khuyến nghị. Phân biệt lỗi cấu hình, hành vi khác nhau giữa parser và vấn đề ứng dụng sử dụng header sai mục đích.

## 17. Ví dụ: bảo vệ trusted proxy header

Giả sử một ứng dụng đặt sau CDN và reverse proxy. Ứng dụng cần địa chỉ client để áp dụng rate limit và cần scheme gốc để tạo redirect HTTPS. Client có thể gửi X-Forwarded-For và X-Forwarded-Proto tùy ý nếu edge không xử lý.

Thiết kế an toàn:

~~~mermaid
flowchart TD
    C[Client request] --> E[CDN edge]
    E -->|Strip client supplied forwarding headers| P[Reverse proxy]
    P -->|Set trusted client address and scheme| G[API gateway]
    G -->|Accept only from trusted proxy range| A[Application]
    A --> R[Rate limit and URL generation]
    G --> L[Audit log with sanitized metadata]
    A --> L
~~~

Các bước triển khai:

1. Edge chỉ nhận hostname hợp lệ và loại bỏ forwarded header do client tự cung cấp.
2. Edge ghi nhận thông tin kết nối theo cấu hình và chuyển tiếp cho proxy tiếp theo.
3. Reverse proxy chỉ tin nguồn kết nối nằm trong topology đã cấu hình.
4. Gateway kiểm tra nguồn proxy, chuẩn hóa metadata và từ chối request có giá trị mơ hồ.
5. Ứng dụng chỉ sử dụng trusted metadata từ gateway cho mục đích đã định nghĩa.
6. Rate limit không dùng IP header do client gửi trực tiếp.
7. URL bảo mật dùng canonical public base URL đã cấu hình, không lấy từ Host hoặc X-Forwarded-Host tùy ý.
8. Log chỉ giữ metadata cần thiết và không ghi Authorization hoặc Cookie.

Nếu một proxy mới được thêm vào, danh sách trusted hop và cách chọn client address phải được rà soát lại. Không mở rộng dải tin cậy theo kiểu cho phép mọi địa chỉ nội bộ.

## 18. Checklist rà soát HTTP request header

- [ ] Đã lập danh sách header tại CDN, WAF, proxy, gateway và ứng dụng.
- [ ] Đã xác định nguồn, consumer và mục đích của từng header nhạy cảm.
- [ ] Host và :authority được kiểm tra theo danh sách hostname hợp lệ.
- [ ] Ứng dụng không dùng Host tùy ý để tạo URL bảo mật.
- [ ] Forwarded và X-Forwarded-* chỉ được tin từ proxy đã xác định.
- [ ] Edge loại bỏ hoặc ghi đè forwarded header do client tự gửi.
- [ ] Authorization và Cookie không xuất hiện trong log hoặc trace.
- [ ] Session cookie có thuộc tính và phạm vi phù hợp.
- [ ] Origin và Fetch Metadata chỉ là tín hiệu bổ sung, không thay thế xác thực.
- [ ] CORS không cho phép origin tùy ý cùng credential.
- [ ] Content-Length và Transfer-Encoding được phân tích nhất quán.
- [ ] Header trùng lặp hoặc mơ hồ được xử lý theo chính sách rõ ràng.
- [ ] Header tùy chỉnh không thể cấp quyền hoặc chọn tenant chỉ dựa vào client input.
- [ ] Giá trị header phản chiếu vào response được xác thực và mã hóa phù hợp.
- [ ] Cache key bao gồm các header thực sự ảnh hưởng response.
- [ ] Kích thước, số lượng header và timeout được giới hạn xuyên suốt các lớp.
- [ ] HTTP/2 và HTTP/3 được kiểm tra tại điểm chuyển đổi giao thức.
- [ ] Log có allowlist, redaction, owner và thời gian lưu giữ.
- [ ] Kiểm thử có phạm vi, giới hạn và môi trường được phê duyệt.
- [ ] Có quy trình cập nhật khi thay proxy, gateway, framework hoặc auth flow.

## 19. Sai lầm thường gặp

**Tin mọi X-Forwarded-For.** Client có thể tự gửi header này. Chỉ dùng metadata được tạo hoặc xác thực bởi proxy trong chuỗi tin cậy.

**Dùng Host để tạo liên kết nhạy cảm.** Host có thể do client kiểm soát. Dùng canonical base URL đã cấu hình và allowlist hostname.

**Coi CORS là cơ chế xác thực.** CORS chủ yếu điều khiển việc trình duyệt đọc response. API vẫn cần xác thực, phân quyền và bảo vệ CSRF phù hợp.

**Gộp mọi header lặp bằng dấu phẩy.** Ngữ nghĩa từng header khác nhau. Định nghĩa chính sách riêng và từ chối trường hợp mơ hồ ở header nhạy cảm.

**Chỉ kiểm tra tại edge.** Backend có thể được gọi qua đường nội bộ hoặc một proxy khác. Mỗi lớp cần kiểm tra nguồn tin cậy và chính sách xử lý.

**Ghi toàn bộ request header vào log.** Authorization và Cookie có thể làm lộ credential. Dùng allowlist và redaction ở mọi điểm thu thập.

**Bỏ qua HTTP/2 và HTTP/3.** Chuyển đổi giao thức có thể làm thay đổi framing và cách biểu diễn header. Kiểm tra từng đường giao thức.

**Dùng header tùy chỉnh như bằng chứng quyền.** X-Tenant-ID hoặc X-Role do client gửi không chứng minh người dùng có quyền. Suy ra quyền từ identity và policy đã xác minh.

**Cho phép header quá lớn hoặc không giới hạn số trường.** Điều này làm tăng rủi ro tiêu thụ tài nguyên. Áp dụng giới hạn nhất quán và theo dõi parser error.

**Không kiểm tra cache theo ngữ cảnh người dùng.** Cache key thiếu header có thể làm lộ response giữa user hoặc tenant. Kiểm thử cache theo các ngữ cảnh khác nhau.

## 20. Đầu ra cần có

Một lần rà soát request header nên tạo ra:

1. **Sổ đăng ký header:** tên, nguồn, consumer, mục đích, mức tin cậy và quy tắc xử lý.
2. **Sơ đồ luồng header:** cách header đi qua CDN, WAF, proxy, gateway và ứng dụng.
3. **Ma trận tin cậy:** proxy nào được tin, header nào được tạo lại và cách xác minh nguồn.
4. **Ma trận sử dụng bảo mật:** header ảnh hưởng tới định tuyến, xác thực, phân quyền, cache hoặc logging ra sao.
5. **Kết quả kiểm tra parser:** xử lý header thiếu, lặp, sai cú pháp, quá lớn và chuyển đổi giao thức.
6. **Đánh giá cache và dữ liệu:** header nào ảnh hưởng response, cache key và dữ liệu có thể bị ghi log.
7. **Danh sách phát hiện:** bằng chứng, tác động, mức ưu tiên, owner và khuyến nghị.
8. **Phạm vi kiểm thử:** hostname, môi trường, giao thức, giới hạn và hành động được phép.
9. **Kế hoạch theo dõi:** thay đổi cấu hình, phiên bản proxy, framework và chính sách header.

Khi các đầu ra được duy trì, nhóm có thể biết header nào do client kiểm soát, header nào được tạo bởi hạ tầng tin cậy và thành phần nào đang dùng chúng cho quyết định bảo mật. Đây là cơ sở để giảm rủi ro giả mạo metadata, sai khác parser, lộ credential, cache sai ngữ cảnh và định tuyến không mong muốn trong bề mặt tấn công web.

