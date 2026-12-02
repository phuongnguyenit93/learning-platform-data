# Cookie input: dữ liệu cookie và rủi ro tại điểm tiếp nhận

**Cookie input** là dữ liệu cookie mà trình duyệt hoặc client gửi đến ứng dụng trong HTTP request, thường nằm trong header Cookie. Ứng dụng có thể dùng cookie để nhận diện phiên, lưu lựa chọn giao diện, ghi nhớ trạng thái hoặc mang một tham chiếu đến dữ liệu phía máy chủ. Vì cookie được gửi từ client, server phải xem giá trị nhận được là dữ liệu đầu vào không tin cậy và xác minh trước khi sử dụng.

Trong quản lý bề mặt tấn công, cookie là một điểm vào quan trọng vì nó thường tham gia vào xác thực, duy trì phiên và điều khiển hành vi ứng dụng. Cookie bị sửa, phát lại, gửi trùng hoặc được tạo trong một ngữ cảnh tên miền không mong muốn có thể dẫn đến truy cập sai phiên, vượt quyền, CSRF hoặc rò rỉ thông tin. Rủi ro không chỉ nằm ở giá trị cookie mà còn ở cách ứng dụng đặt thuộc tính, phân tích header, chia sẻ cookie giữa subdomain, lưu trữ và ghi log.

Để quản lý cookie input đúng cách, cần phân biệt dữ liệu client gửi lên với chỉ thị server gửi xuống; xác định cookie nào mang thông tin xác thực; kiểm tra tính hợp lệ và trạng thái ở server; giới hạn phạm vi cookie; bảo vệ phiên khỏi giả mạo và phát lại; đồng thời kiểm soát cách cookie đi qua proxy, cache và hệ thống quan sát.

## Cookie request và Set-Cookie response

Cookie có hai chiều trao đổi khác nhau:

- **Set-Cookie** là header trong HTTP response do server gửi để yêu cầu trình duyệt lưu hoặc cập nhật cookie. Header này có thể chứa các thuộc tính như Domain, Path, Expires, Max-Age, Secure, HttpOnly và SameSite.
- **Cookie** là header trong HTTP request do trình duyệt gửi lại các cặp tên-giá trị phù hợp với phạm vi và điều kiện cookie. Các thuộc tính như Secure, HttpOnly, SameSite, Domain và Path không được gửi lại như metadata trong Cookie header.

Ví dụ response:

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=opaque-random-value; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
~~~

Ví dụ request tiếp theo:

~~~http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-session=opaque-random-value; theme=dark
~~~

Server chỉ nhận được tên và giá trị trong Cookie header. Nó không thể dựa vào request để biết trình duyệt đã áp dụng thuộc tính nào khi lưu cookie. Vì vậy, thuộc tính bảo vệ cần được thiết lập đúng trong Set-Cookie, còn server vẫn phải xác minh mọi giá trị nhận được.

Một client không phải trình duyệt cũng có thể tự tạo Cookie header. Do đó, server không được giả định rằng cookie chắc chắn đã được trình duyệt kiểm tra hoặc tuân thủ chính sách trước khi gửi.

## Cookie tham gia vào bề mặt tấn công như thế nào?

Cookie có thể mang nhiều loại dữ liệu, với mức độ nhạy cảm khác nhau:

| Loại cookie | Mục đích | Rủi ro nếu xử lý sai |
|---|---|---|
| Session cookie | Tham chiếu đến phiên đã xác thực | Chiếm phiên, phát lại, session fixation hoặc truy cập sau khi phiên đã bị thu hồi |
| Authentication cookie | Mang thông tin xác thực hoặc token | Giả mạo, sửa claim, phát lại hoặc lộ credential |
| Preference cookie | Lưu ngôn ngữ, giao diện hoặc lựa chọn | Giá trị sai định dạng, injection nếu đưa trực tiếp vào HTML hoặc truy vấn |
| Workflow cookie | Lưu trạng thái tạm thời của quy trình | Bỏ qua bước, thay đổi trạng thái hoặc làm sai luồng nghiệp vụ nếu không kiểm tra phía server |
| Cart / state cookie | Lưu tham chiếu hoặc một phần trạng thái giỏ hàng | Thay đổi giá trị, số lượng, mã giảm giá hoặc dữ liệu nghiệp vụ |
| Tracking cookie | Hỗ trợ phân tích hoặc quảng cáo | Rò rỉ định danh, theo dõi vượt mục đích hoặc chia sẻ dữ liệu không phù hợp |

Không phải mọi cookie đều cần mức bảo vệ như cookie phiên. Cần phân loại theo dữ liệu, quyền và tác động. Cookie dùng để xác thực hoặc khôi phục trạng thái nhạy cảm cần được bảo vệ nghiêm ngặt; cookie giao diện vẫn cần validation và encoding phù hợp khi được dùng trong xử lý dữ liệu.

## Các thuộc tính cookie và phạm vi gửi

Thuộc tính cookie quyết định khi nào trình duyệt lưu và gửi cookie. Chúng là một phần của cấu hình bảo mật và cần được kiểm tra ở response Set-Cookie.

| Thuộc tính | Ý nghĩa | Hướng cấu hình |
|---|---|---|
| Secure | Trình duyệt chỉ gửi cookie qua kết nối bảo mật HTTPS | Bật cho cookie phiên và cookie nhạy cảm; bảo đảm ứng dụng sử dụng HTTPS |
| HttpOnly | Ngăn JavaScript đọc cookie qua API truy cập cookie của trình duyệt | Bật cho cookie phiên và credential không cần truy cập từ script |
| SameSite | Kiểm soát việc gửi cookie trong một số ngữ cảnh cross-site | Chọn Strict, Lax hoặc None theo luồng nghiệp vụ; None cần Secure trên trình duyệt hiện đại |
| Domain | Xác định host hoặc phạm vi domain được phép nhận cookie | Bỏ thuộc tính Domain nếu không cần chia sẻ subdomain để tạo host-only cookie |
| Path | Giới hạn các đường dẫn request mà trình duyệt gửi cookie kèm theo | Thường dùng Path=/ cho cookie phiên toàn ứng dụng; không xem Path là ranh giới bảo mật mạnh |
| Expires / Max-Age | Xác định thời điểm cookie hết hạn ở phía trình duyệt | Đặt thời hạn phù hợp; server vẫn phải có expiry và revocation riêng |

### Host-only cookie và Domain cookie

Nếu server không đặt thuộc tính Domain, trình duyệt tạo host-only cookie và chỉ gửi cookie đến host đã đặt nó. Nếu đặt Domain rộng, cookie có thể được gửi đến các subdomain phù hợp. Chia sẻ cookie giữa nhiều subdomain làm tăng phạm vi tiếp xúc và cần lý do rõ ràng.

Ví dụ, cookie đặt với Domain là example.com có thể được gửi đến app.example.com và portal.example.com. Nếu một subdomain ít tin cậy hoặc bị chiếm quyền, nó có thể ảnh hưởng đến ranh giới cookie của domain cha, tùy cách cookie được đặt và ứng dụng xử lý. Vì vậy, tránh đặt Domain rộng cho cookie phiên nếu không cần chia sẻ.

### Cookie prefix

Một số trình duyệt hỗ trợ prefix trong tên cookie để áp dụng điều kiện khi nhận Set-Cookie:

- **__Host-** yêu cầu Secure, Path=/ và không có thuộc tính Domain. Đây là lựa chọn hữu ích cho cookie cần gắn với một host cụ thể.
- **__Secure-** yêu cầu cookie được đặt qua kết nối bảo mật và có thuộc tính Secure.

Prefix giúp trình duyệt từ chối một số cấu hình không phù hợp, nhưng không thay thế kiểm tra phía server hoặc chính sách cookie tổng thể. Cần xác minh khả năng hỗ trợ của môi trường client mà ứng dụng phục vụ.

### Path không phải ranh giới phân quyền

Path giúp trình duyệt quyết định request nào sẽ mang cookie, nhưng không nên dùng Path để phân tách quyền giữa các ứng dụng hoặc thư mục. Các route cùng host vẫn có thể chia sẻ ngữ cảnh bảo mật khác nhau; server phải kiểm tra session và quyền trên mỗi request.

## Cookie input là dữ liệu không tin cậy

Server không nên tin giá trị cookie chỉ vì nó có tên quen thuộc hoặc đã được phát hành trước đó. Người dùng có thể sửa cookie bằng công cụ trình duyệt, client tùy chỉnh, proxy hoặc script. Một cookie có thể bị gửi lại sau khi phiên đã hết hạn, bị thu hồi hoặc quyền người dùng đã thay đổi.

Các nguyên tắc xử lý cơ bản:

- Chỉ chấp nhận những cookie name mà ứng dụng dự kiến sử dụng trên route đó.
- Kiểm tra giá trị theo định dạng, độ dài, bảng ký tự và cấu trúc đã định nghĩa.
- Không dùng giá trị cookie để quyết định quyền nếu chưa xác minh phía server.
- Không đặt dữ liệu nhạy cảm hoặc bí mật nghiệp vụ trực tiếp trong cookie dạng rõ.
- Không coi mã hóa Base64 hoặc việc khó đọc là bằng chứng toàn vẹn.
- Với session cookie, ưu tiên một định danh ngẫu nhiên, không mang ý nghĩa, được tra cứu ở session store phía server.
- Nếu dùng cookie tự chứa, phải xác minh chữ ký hoặc MAC, thời hạn và các claim cần thiết; chỉ mã hóa khi cần bảo mật nội dung.
- Xử lý cookie không hợp lệ theo hướng từ chối an toàn và không làm lộ chi tiết nội bộ.

Một session ID ngẫu nhiên nên có entropy cao, không thể đoán và không chứa user ID, email, role hoặc timestamp theo cách có thể suy ra. Server dùng ID này để tìm session record, sau đó kiểm tra principal, trạng thái, thời hạn và quyền hiện tại.

### Cookie tự chứa và tính toàn vẹn

Một số hệ thống lưu dữ liệu đã ký trong cookie thay vì chỉ lưu session ID. Khi đó, server cần xác minh chữ ký/MAC bằng khóa tin cậy trước khi sử dụng nội dung. Chữ ký bảo vệ tính toàn vẹn và nguồn gốc theo khóa; nó không che giấu nội dung. Nếu dữ liệu cần giữ bí mật, phải có cơ chế mã hóa phù hợp bên cạnh xác thực tính toàn vẹn.

Với cookie tự chứa, cần kiểm tra:

- Thuật toán được cho phép và khóa được chọn từ cấu hình tin cậy.
- Chữ ký/MAC hợp lệ trước khi đọc hoặc dùng claim.
- Issuer, audience, purpose và thời hạn phù hợp với ứng dụng.
- Không chấp nhận thuật toán hoặc khóa do client tùy ý chỉ định.
- Có quy trình luân chuyển khóa và xử lý cookie được ký bằng khóa cũ.
- Có cơ chế thu hồi hoặc giới hạn thời hạn để xử lý khi credential bị lộ.

Không tự triển khai thuật toán ký hoặc mã hóa. Sử dụng thư viện đã được duy trì và cấu hình theo chuẩn phù hợp.

## Phân tích Cookie header và xử lý cookie trùng tên

Cookie header thường chứa nhiều cặp name=value, phân cách bằng dấu chấm phẩy. Một request có thể chứa nhiều cookie; một tên cookie cũng có thể xuất hiện nhiều lần nếu trình duyệt lưu cookie cùng tên với phạm vi Domain hoặc Path khác nhau.

Ví dụ:

~~~http
Cookie: session=abc123; theme=light; session=other456
~~~

Trường hợp trùng tên có thể khiến các parser, framework, proxy hoặc middleware chọn giá trị khác nhau. Nếu lớp gateway dùng giá trị đầu tiên nhưng ứng dụng backend dùng giá trị cuối cùng, cùng một request có thể được hiểu khác nhau ở các lớp. Đây là dạng bất nhất cần tránh, đặc biệt với cookie xác thực.

Biện pháp xử lý:

- Dùng parser cookie chuẩn của framework hoặc thư viện được duy trì; không tự tách chuỗi theo dấu chấm phẩy bằng logic đơn giản.
- Xác định hành vi khi cookie quan trọng xuất hiện nhiều lần. Với session/authentication cookie, nên từ chối request mơ hồ hoặc áp dụng một quy tắc thống nhất ở mọi lớp.
- Đảm bảo reverse proxy, gateway, middleware và ứng dụng backend diễn giải header nhất quán.
- Không giả định thứ tự cookie là một cơ chế ưu tiên an toàn.
- Kiểm tra các header Cookie lặp, cookie quá dài và giá trị sai định dạng.
- Không tự giải mã URL hoặc chuẩn hóa nhiều lần theo các cách khác nhau ở proxy và backend.

Khi cookie bị trùng, cần xác định nguyên nhân: cookie cũ còn tồn tại, phạm vi Path/Domain chồng lấn, nhiều ứng dụng dùng chung tên hoặc client gửi header tùy chỉnh. Xử lý nguồn gốc giúp tránh việc cùng một lỗi xuất hiện lại.

## Cookie tossing và ranh giới giữa các subdomain

**Cookie tossing** là tình huống một host hoặc subdomain có thể đặt cookie cùng tên với cookie được ứng dụng khác sử dụng, thường thông qua cookie có Domain rộng. Nếu ứng dụng nhận nhiều giá trị cùng tên và parser chọn giá trị không mong muốn, attacker có thể gây nhầm lẫn hoặc tác động đến xử lý phiên.

Ví dụ, một tổ chức có app.example.com và một subdomain do nhóm khác hoặc nhà cung cấp quản lý. Nếu ứng dụng chính đặt cookie phiên với Domain=example.com, subdomain có thể nằm trong phạm vi nhận hoặc tạo cookie cùng tên tùy điều kiện trình duyệt và cấu hình. Rủi ro tăng khi ứng dụng chấp nhận cookie trùng tên mà không có quy tắc rõ ràng.

Giảm rủi ro bằng cách:

- Dùng host-only cookie cho phiên nếu không cần chia sẻ giữa subdomain.
- Ưu tiên prefix __Host- cho cookie phiên quan trọng khi môi trường hỗ trợ.
- Không dùng chung cookie name cho nhiều ứng dụng hoặc nhiều loại dữ liệu có mức tin cậy khác nhau.
- Xử lý cookie trùng tên theo một chính sách thống nhất và từ chối trường hợp mơ hồ đối với cookie xác thực.
- Kiểm kê subdomain, chủ sở hữu và mức độ tin cậy; không cấp cookie Domain rộng chỉ để tiện đăng nhập giữa các ứng dụng.

## Session fixation, tampering và replay

Ba nhóm rủi ro này thường liên quan đến cookie phiên:

- **Session fixation:** attacker tìm cách khiến nạn nhân sử dụng một session ID đã được attacker biết hoặc kiểm soát. Sau khi nạn nhân đăng nhập, ID đó có thể tiếp tục đại diện cho phiên đã xác thực nếu ứng dụng không rotate ID.
- **Cookie tampering:** client sửa giá trị cookie, chẳng hạn role, user ID, tenant hoặc trạng thái giao dịch. Nếu server tin dữ liệu mà không xác minh toàn vẹn và quyền, có thể dẫn đến vượt quyền.
- **Cookie replay:** cookie hợp lệ bị sao chép rồi gửi lại từ client hoặc thiết bị khác. Nếu phiên chưa hết hạn hoặc chưa bị thu hồi, server có thể chấp nhận request.

Kiểm soát quan trọng:

1. Tạo session ID ngẫu nhiên và không cho client chọn giá trị phiên.
2. Rotate session ID sau đăng nhập, hoàn tất MFA hoặc thay đổi mức quyền.
3. Không nhúng role hoặc quyền có thể tin cậy trực tiếp vào cookie dạng rõ.
4. Kiểm tra trạng thái session, tài khoản và quyền phía server ở mỗi request.
5. Đặt idle timeout và absolute timeout; thu hồi phiên khi logout, đổi mật khẩu hoặc phát hiện rủi ro.
6. Dùng TLS và cookie Secure để bảo vệ cookie khi truyền qua mạng.
7. Giám sát việc sử dụng session bất thường và xử lý theo chính sách ứng phó.

Secure bảo vệ việc gửi cookie qua kênh HTTPS theo hành vi trình duyệt; nó không ngăn người dùng sửa cookie trong client và không thay thế tính toàn vẹn ở server.

## Cookie, CSRF và XSS

### CSRF

Trình duyệt có thể tự động gửi cookie phù hợp cùng request đến một website. Vì vậy, nếu ứng dụng dựa vào cookie để xác thực, một trang bên ngoài có thể tìm cách khiến trình duyệt gửi request thay đổi trạng thái trong ngữ cảnh phiên đang đăng nhập.

SameSite giúp giảm một số request cookie cross-site nhưng không phải biện pháp duy nhất. Ứng dụng cần chọn SameSite phù hợp, dùng CSRF token hoặc cơ chế bảo vệ tương đương cho thao tác thay đổi trạng thái, kiểm tra Origin/Referer khi phù hợp và tránh dùng GET cho hành động thay đổi dữ liệu. CORS không thay thế CSRF protection.

### XSS

HttpOnly ngăn JavaScript đọc trực tiếp giá trị cookie qua API cookie của trình duyệt. Tuy nhiên, XSS vẫn có thể thực hiện request từ origin của ứng dụng bằng quyền của người dùng vì trình duyệt tự gửi cookie theo điều kiện. Do đó, HttpOnly không loại bỏ tác động của XSS.

Ứng dụng cần mã hóa đầu ra theo ngữ cảnh, tránh chèn dữ liệu không tin cậy vào DOM theo cách nguy hiểm, dùng Content Security Policy như lớp bổ sung và giới hạn quyền phiên. Cookie nhạy cảm nên đặt HttpOnly nếu JavaScript không cần truy cập.

## Các lỗi xử lý cookie thường gặp

| Lỗi | Hậu quả có thể xảy ra | Kiểm soát |
|---|---|---|
| Cookie phiên thiếu Secure | Cookie có thể bị gửi qua kết nối không bảo mật nếu client truy cập HTTP | HTTPS, Secure và HSTS phù hợp |
| Cookie phiên thiếu HttpOnly | Script cùng origin có thể đọc giá trị cookie | HttpOnly cho cookie không cần JavaScript truy cập |
| SameSite cấu hình không phù hợp | Cookie có thể được gửi trong ngữ cảnh cross-site ngoài dự kiến hoặc làm hỏng luồng hợp lệ | Chọn chính sách theo luồng và bổ sung CSRF token |
| Domain quá rộng | Cookie được chia sẻ đến nhiều subdomain hơn cần thiết | Host-only cookie, prefix __Host- khi phù hợp |
| Cookie trùng tên | Parser hoặc các lớp proxy/backend chọn giá trị khác nhau | Từ chối trường hợp mơ hồ và chuẩn hóa cách phân tích |
| Tin cookie chưa xác minh | Client có thể sửa role, tenant, trạng thái hoặc định danh | Session store phía server hoặc chữ ký/MAC được xác minh |
| Không rotate sau đăng nhập | Session fixation | Phát hành session ID mới sau xác thực và nâng quyền |
| Không thu hồi phiên | Cookie bị đánh cắp tiếp tục hoạt động | Server-side revocation, timeout và giám sát |
| Cookie quá lớn | Request bị từ chối, vượt giới hạn proxy hoặc gây tiêu thụ tài nguyên | Giới hạn kích thước và chỉ lưu dữ liệu cần thiết |
| Parser khác nhau | Request smuggling ở tầng logic hoặc xác thực không nhất quán giữa các lớp | Dùng parser chuẩn và đồng bộ proxy/backend |
| Ghi cookie vào log | Lộ session ID hoặc credential | Redact header Cookie và Set-Cookie |
| Dữ liệu cookie được đưa vào HTML/query | XSS, injection hoặc lỗi nghiệp vụ | Validation đầu vào và output encoding theo ngữ cảnh |

## Thiết kế bản ghi Cookie inventory

Cookie quan trọng nên được ghi trong inventory ứng dụng hoặc danh mục bề mặt tấn công để biết cookie nào được phát hành, nơi sử dụng và cách bảo vệ.

| Trường | Nội dung cần ghi |
|---|---|
| Cookie ID | Định danh bản ghi trong inventory |
| Cookie name | Tên cookie, không ghi giá trị thực |
| Application / environment | Ứng dụng và môi trường sử dụng |
| Purpose | Session, authentication, preference, workflow hoặc tracking |
| Issuing host | Host phát hành Set-Cookie |
| Domain / Path | Phạm vi được cấu hình; ghi rõ host-only hay Domain cookie |
| Secure / HttpOnly / SameSite | Thuộc tính bảo vệ đã cấu hình |
| Lifetime | Max-Age/Expires và thời hạn server-side tương ứng |
| Value format | Opaque ID, signed value, encrypted value hoặc định dạng khác |
| Server validation | Cách kiểm tra định dạng, chữ ký, session state và quyền |
| Duplicate handling | Quy tắc xử lý cookie trùng tên hoặc header mơ hồ |
| Revocation | Cách vô hiệu hóa phiên hoặc credential liên quan |
| Owner | Nhóm kỹ thuật và nghiệp vụ chịu trách nhiệm |
| Logging / redaction | Nơi ghi log và quy tắc che giá trị cookie |
| Evidence / last verified | Cấu hình, kiểm thử, nguồn xác minh và ngày kiểm tra |

Không lưu giá trị cookie thật, session ID, token hoặc secret vào inventory. Chỉ ghi tên, mục đích, thuộc tính, định dạng và tham chiếu an toàn đến hệ thống quản lý phiên hoặc bí mật.

## Quy trình kiểm kê và xác minh Cookie input

### 1. Xác định phạm vi

Liệt kê ứng dụng, hostname, môi trường, subdomain, route và nhóm người dùng thuộc phạm vi. Xác định những cookie do ứng dụng phát hành và cookie bên thứ ba có mặt trong luồng. Với mỗi môi trường, ghi rõ host nào được phép kiểm tra và tài khoản thử nghiệm nào được sử dụng.

### 2. Thu thập cookie từ cấu hình và response

Đối chiếu cấu hình ứng dụng, framework, reverse proxy, CDN và response Set-Cookie. Ghi tên, mục đích, Domain, Path, Secure, HttpOnly, SameSite, Expires/Max-Age và host phát hành. Không lưu giá trị cookie thực.

### 3. Xác định nơi đọc và sử dụng cookie

Tìm middleware, session handler, route, API và thành phần frontend đọc hoặc ghi cookie. Ghi cookie nào quyết định phiên, cookie nào chỉ phục vụ giao diện và cookie nào được gửi đến backend hoặc nhà cung cấp khác. Theo dõi xem giá trị được dùng trong query, HTML, redirect hoặc quyết định nghiệp vụ nào.

### 4. Kiểm tra phạm vi và thuộc tính

Xác minh host-only/Domain, Path, Secure, HttpOnly và SameSite có phù hợp với mục đích không. Kiểm tra subdomain nào có thể nhận cookie, cookie name có bị dùng chung giữa ứng dụng và liệu prefix có được áp dụng đúng điều kiện hay không.

### 5. Xác minh parsing và validation phía server

Kiểm tra parser, giới hạn kích thước, giá trị sai định dạng, cookie thiếu và cookie trùng tên. Xác minh server không tin role hoặc định danh do client gửi; session cookie phải được tra cứu và kiểm tra trạng thái; cookie tự chứa phải xác minh chữ ký/MAC, expiry và ngữ cảnh.

### 6. Kiểm tra phiên, CSRF và XSS

Xác minh rotation sau đăng nhập/nâng quyền, idle và absolute timeout, logout và thu hồi. Kiểm tra CSRF protection trên thao tác thay đổi trạng thái và đánh giá tác động XSS đối với cookie. Không coi SameSite hoặc HttpOnly là biện pháp duy nhất.

### 7. Kiểm tra logging, cache và ranh giới hạ tầng

Đối chiếu log ứng dụng, proxy, gateway, CDN và hệ thống phân tích để bảo đảm Cookie/Set-Cookie được redaction. Kiểm tra cache không dùng chung response chứa dữ liệu cá nhân hoặc session-specific. Đảm bảo các lớp proxy và backend phân tích cookie nhất quán.

### 8. Ghi nhận phát hiện và cập nhật inventory

Ghi cookie, route, host, môi trường, chủ sở hữu, bằng chứng, tác động, mức ưu tiên và thời hạn xử lý. Phân biệt cookie đã xác minh với cookie chỉ quan sát được. Cập nhật inventory khi ứng dụng thêm cookie, đổi domain, thay session store hoặc thay chính sách xác thực.

## Ví dụ: cookie phiên cho cổng khách hàng

Một cổng khách hàng sử dụng cookie phiên có tên __Host-session. Server phát hành cookie sau đăng nhập thành công, lưu session record ở phía máy chủ và chỉ đưa một định danh ngẫu nhiên vào cookie. Cookie được đặt Secure, HttpOnly, Path=/ và SameSite=Lax; không có thuộc tính Domain để tạo host-only cookie.

Khi request đến, server phân tích Cookie header bằng parser chuẩn. Nếu cookie phiên bị thiếu, trùng tên hoặc sai định dạng, request được xử lý như không có phiên hợp lệ. Nếu có một session ID hợp lệ, server tra cứu session store, kiểm tra expiry, trạng thái thu hồi, principal và quyền hiện tại. Khi người dùng đăng nhập hoặc nâng quyền, server phát hành ID mới và vô hiệu hóa ID cũ.

| Tình huống | Kết quả mong đợi |
|---|---|
| Cookie phiên hợp lệ và session còn hiệu lực | Tiếp tục xử lý sau khi xác minh quyền |
| Cookie bị sửa hoặc không tìm thấy session record | Từ chối phiên và yêu cầu đăng nhập |
| Cookie phiên xuất hiện hai lần với giá trị khác nhau | Từ chối request mơ hồ hoặc xử lý theo quy tắc thống nhất đã công bố |
| Session đã logout hoặc bị thu hồi | Không chấp nhận cookie cũ |
| Người dùng đăng nhập thành công | Phát hành session ID mới, vô hiệu hóa ID trước đó |
| Request thay đổi trạng thái từ site khác | Áp dụng CSRF protection; không chỉ dựa vào cookie tự gửi |
| Cookie bị ghi vào log | Redaction phải che giá trị trước khi lưu |

Ví dụ này cho thấy cookie chỉ là định danh phiên được client mang theo. Quyết định xác thực và phân quyền vẫn dựa trên trạng thái server-side, không dựa vào việc cookie có tên đúng hoặc có hình thức giống giá trị đã phát hành.

## Kiểm thử Cookie input trong phạm vi được phép

Kiểm thử cần dùng ứng dụng, môi trường, tài khoản và dữ liệu giả lập đã được phê duyệt. Không thu thập cookie của người dùng khác hoặc sử dụng credential thật ngoài phạm vi.

Các trường hợp có thể kiểm tra:

- Cookie phiên hợp lệ, thiếu, hết hạn hoặc đã bị thu hồi.
- Giá trị cookie rỗng, quá dài, sai định dạng hoặc chứa ký tự không được hỗ trợ.
- Cookie phiên bị thay đổi thủ công trong tài khoản thử nghiệm.
- Cookie cùng tên xuất hiện nhiều lần trong request thử nghiệm.
- Cookie host-only và Domain cookie có phạm vi gửi đúng như thiết kế.
- Thuộc tính Secure, HttpOnly, SameSite, Path và Domain trên Set-Cookie.
- Cookie prefix __Host- hoặc __Secure- có đáp ứng điều kiện tương ứng không.
- Session ID có được rotate sau đăng nhập và nâng quyền không.
- Logout, đổi mật khẩu hoặc thu hồi quyền có làm cookie cũ mất hiệu lực không.
- Request thay đổi trạng thái có CSRF protection phù hợp.
- Giá trị preference cookie được validate và encode trước khi hiển thị.
- Cookie và Set-Cookie có được che trong log, trace, error report và analytics không.
- Gateway, proxy và backend có diễn giải cookie trùng tên nhất quán không.
- Response cá nhân có bị cache dùng chung hoặc trả lại sau logout không.

Ghi kết quả mong đợi, kết quả thực tế, host, route, môi trường, loại cookie, bằng chứng tối thiểu và giới hạn. Nếu phát hiện cookie có thể truy cập phiên thật hoặc dữ liệu nhạy cảm, dừng kiểm tra và báo theo quy trình ứng phó của tổ chức.

## Theo dõi thay đổi và quản lý vòng đời cookie

Cookie thay đổi khi ứng dụng thêm subdomain, chuyển domain, thay IdP, đổi session store, bổ sung chức năng hoặc tích hợp nhà cung cấp. Cần cập nhật inventory khi:

- Thêm, đổi tên hoặc ngừng cookie.
- Thay Domain, Path, Secure, HttpOnly, SameSite hoặc thời hạn.
- Thay định dạng cookie, cách ký/mã hóa hoặc khóa xác minh.
- Thay session ID, session store, timeout, rotation hoặc revocation.
- Thêm subdomain, ứng dụng hoặc consumer cần chia sẻ cookie.
- Thay proxy, CDN, gateway hoặc middleware phân tích header.
- Phát hiện cookie trùng tên, giá trị bất thường hoặc cookie bị lộ trong log.

Mỗi thay đổi cần có owner, lý do, môi trường, phạm vi ảnh hưởng, review và kết quả kiểm thử. Khi ngừng ứng dụng, xóa cookie theo đúng host/path/domain, thu hồi session hoặc token liên quan và xác minh các subdomain không còn phụ thuộc. Thay đổi Domain hoặc Path có thể khiến cookie cũ vẫn tồn tại trong trình duyệt; cần có kế hoạch hết hạn hoặc xóa đúng phạm vi cookie cũ.

Các chỉ số hữu ích gồm tỷ lệ cookie phiên có Secure/HttpOnly/SameSite theo chính sách, số cookie Domain rộng, số cookie xác thực trùng tên, số cookie không rõ owner, số phát hiện cookie bị ghi vào log, thời gian thu hồi phiên sau sự kiện bảo mật và tỷ lệ ứng dụng có inventory được xác minh gần đây.

## Những nhầm lẫn thường gặp

- **Cookie là dữ liệu đáng tin vì server đã phát hành.** Client có thể sửa, phát lại hoặc tự tạo Cookie header; server phải xác minh mỗi lần nhận.
- **Secure làm cookie không thể bị sửa.** Secure chỉ giới hạn việc trình duyệt gửi cookie qua kết nối bảo mật; nó không cung cấp tính toàn vẹn cho giá trị.
- **HttpOnly ngăn mọi tác động của XSS.** Script vẫn có thể thực hiện request bằng phiên của trình duyệt dù không đọc được cookie.
- **SameSite thay thế CSRF token.** SameSite giảm một số ngữ cảnh cross-site nhưng cần đánh giá cùng luồng ứng dụng và cơ chế CSRF khác.
- **Domain rộng giúp đăng nhập tiện lợi mà không tăng rủi ro.** Chia sẻ cookie với nhiều subdomain làm tăng phạm vi tin cậy và nguy cơ cookie tossing.
- **Path có thể dùng để tách quyền giữa ứng dụng.** Path không phải ranh giới phân quyền; server vẫn cần xác minh session và quyền.
- **Cookie được mã hóa Base64 thì không thể giả mạo.** Base64 chỉ là biểu diễn dữ liệu, không bảo vệ tính toàn vẹn hoặc bí mật.
- **Cookie header mang theo thuộc tính Secure và HttpOnly.** Các thuộc tính này nằm trong Set-Cookie response và không được gửi lại như metadata trong Cookie request.
- **Parser có thể chọn tùy ý một cookie trùng tên.** Các lớp khác nhau có thể chọn giá trị khác nhau; cần chính sách thống nhất và xử lý mơ hồ an toàn.
- **Logout chỉ cần xóa cookie trên trình duyệt.** Session hoặc token phía server cũng cần được thu hồi theo thiết kế.
- **Cookie nhỏ thì không cần giới hạn.** Header lớn hoặc nhiều cookie vẫn có thể vượt giới hạn proxy/server và tiêu thụ tài nguyên.

## Tự kiểm tra

1. Phân biệt Cookie request header và Set-Cookie response header. Thuộc tính nào chỉ xuất hiện trong response?
2. Vì sao server phải coi giá trị cookie là dữ liệu không tin cậy dù cookie do chính server phát hành?
3. Host-only cookie khác Domain cookie như thế nào và vì sao cookie phiên thường nên có phạm vi hẹp?
4. Cookie trùng tên có thể tạo ra khác biệt xử lý giữa proxy và backend ra sao?
5. Secure, HttpOnly và SameSite bảo vệ những khía cạnh nào, và chúng không giải quyết điều gì?
6. Cookie tossing, session fixation và cookie replay khác nhau như thế nào?
7. Vì sao không nên lưu session ID hoặc token thật trong inventory và log?
8. Những thay đổi nào cần kích hoạt rà soát lại Cookie inventory?

## Kết luận

Cookie input là dữ liệu client gửi đến ứng dụng và có thể ảnh hưởng trực tiếp đến phiên, danh tính, trạng thái và quyền truy cập. Quản lý an toàn cần phân biệt Cookie với Set-Cookie, giới hạn Domain/Path, cấu hình Secure/HttpOnly/SameSite, xử lý cookie trùng tên nhất quán, xác minh giá trị ở server và bảo vệ session khỏi fixation, tampering và replay. Cookie inventory cần ghi mục đích, host, thuộc tính, thời hạn, cách xác minh, chủ sở hữu và bằng chứng mà không lưu giá trị bí mật. Khi cookie được kiểm kê, kiểm thử và cập nhật cùng thay đổi ứng dụng, tổ chức có thể giảm các đường tấn công liên quan đến phiên và dữ liệu đầu vào.
