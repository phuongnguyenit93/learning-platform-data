# Cookie, phiên đăng nhập và trạng thái trên giao thức không lưu phiên

## Vì sao một giao thức không lưu phiên vẫn có thể hỗ trợ đăng nhập?

HTTP được thiết kế theo mô hình request/response. Mỗi request mang thông tin cần để server hiểu yêu cầu hiện tại; bản thân HTTP không yêu cầu server phải nhớ request trước đó của cùng client. Một request GET hôm nay và một request GET tiếp theo về mặt giao thức có thể được xử lý độc lập.

Tuy nhiên, ứng dụng web thường cần nhớ người dùng đã đăng nhập, giỏ hàng có gì, ngôn ngữ đã chọn hoặc bước hiện tại của một quy trình. Để làm điều đó trên HTTP, ứng dụng bổ sung cơ chế quản lý trạng thái. Cookie là một trong những cơ chế phổ biến nhất: server gửi một giá trị cho browser lưu lại, browser tự gửi giá trị phù hợp trong những request sau, và server dùng nó để liên kết các request với một phiên hoặc một ngữ cảnh.

Bài học này phân biệt ba khái niệm thường bị trộn lẫn:

- **Stateless ở tầng giao thức:** HTTP không tự duy trì trạng thái hội thoại giữa hai request độc lập.
- **Stateful ở tầng ứng dụng:** server có thể lưu session, giỏ hàng hoặc tiến trình nghiệp vụ trong database, cache hay bộ nhớ.
- **Cookie ở phía client:** browser lưu các cặp tên/giá trị theo phạm vi và chính sách, rồi tự động gửi chúng khi request phù hợp.

Cookie không biến HTTP thành giao thức có kết nối phiên ở tầng transport. Nó là dữ liệu ứng dụng được mang trong header HTTP, giúp ứng dụng duy trì mối liên hệ qua nhiều request.

## 1. HTTP stateless và trạng thái ứng dụng

### Mỗi request tự mô tả yêu cầu hiện tại

Một HTTP request thường mang method, target, header và có thể có body. Server nhận request, xác định tài nguyên, kiểm tra thông tin xác thực và xử lý yêu cầu. Response trả kết quả cho request đó.

Ví dụ, hai request sau có thể được xử lý độc lập:

~~~http
GET /products HTTP/1.1
Host: shop.example
Accept: text/html
~~~

~~~http
GET /products/42 HTTP/1.1
Host: shop.example
Accept: text/html
~~~

HTTP không tự biết hai request đến từ cùng một người đang duyệt website. Nếu ứng dụng muốn cá nhân hóa kết quả hoặc giữ giỏ hàng, nó cần một tín hiệu liên kết, chẳng hạn cookie session ID, access token hoặc một mã định danh được gửi rõ trong request.

### Stateless không có nghĩa server không lưu dữ liệu

Một ứng dụng có thể dùng HTTP stateless nhưng vẫn lưu trạng thái nghiệp vụ trong database. Ví dụ:

- Request thêm sản phẩm vào giỏ hàng gửi một session identifier.
- Server dùng identifier để tìm giỏ hàng tương ứng trong Redis hoặc database.
- Request tiếp theo gửi lại identifier đó.
- Server tải trạng thái giỏ hàng và tiếp tục xử lý.

HTTP vẫn xử lý từng request riêng. Trạng thái nằm ở tầng ứng dụng và được tìm lại bằng dữ liệu đi kèm request.

Giữ kết nối TCP hoặc QUIC cũng không tự tạo session đăng nhập. Một connection có thể phục vụ nhiều request, nhưng connection reuse và trạng thái xác thực là hai khái niệm khác nhau. HTTP/2 multiplex nhiều stream trên một connection; HTTP/3 có nhiều QUIC stream; cả hai vẫn cần cơ chế ứng dụng để xác định người dùng và quyền của request.

### Ba cách duy trì ngữ cảnh

| Cách tiếp cận | Dữ liệu trạng thái nằm ở đâu? | Client gửi gì? | Đặc điểm |
|---|---|---|---|
| Session phía server | Server-side store | Session ID thường nằm trong cookie | Có thể thu hồi session bằng cách xóa hoặc vô hiệu hóa record |
| Token mang claims | Trong token do server phát hành | Token, thường trong Authorization hoặc cookie | Server có thể xác minh chữ ký mà không tra session store cho mỗi request; thu hồi khó hơn nếu không có cơ chế bổ sung |
| Trạng thái gửi tường minh | Client hoặc dữ liệu nghiệp vụ | Dữ liệu cần thiết trong từng request | Phù hợp với thao tác độc lập, nhưng server vẫn phải kiểm tra quyền và tính hợp lệ |

Một ứng dụng có thể kết hợp các cách trên. Ví dụ, cookie giữ refresh token hoặc session ID, còn access token ngắn hạn được gửi trong Authorization header. Điều quan trọng là xác định rõ nguồn dữ liệu nào có thẩm quyền và cách thu hồi khi thông tin xác thực bị lộ.

## 2. Cookie là gì và luồng trao đổi diễn ra thế nào?

Cookie là một cơ chế HTTP cho phép server yêu cầu user agent lưu một cặp tên/giá trị cùng các thuộc tính điều khiển phạm vi, thời hạn và cách gửi. Browser quản lý cookie jar và chọn cookie phù hợp với request sắp gửi.

### Server tạo cookie bằng Set-Cookie

Ví dụ response:

~~~http
HTTP/1.1 200 OK
Set-Cookie: session_id=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: text/html
~~~

Browser đọc header Set-Cookie, kiểm tra các quy tắc cookie và lưu cookie nếu hợp lệ. Ở đây:

- Tên cookie là session_id.
- Giá trị là một mã định danh phiên ngẫu nhiên, khó đoán.
- Path=/ cho phép gửi cookie tới các path phù hợp bên dưới root của host.
- Secure yêu cầu gửi cookie qua kết nối an toàn.
- HttpOnly ngăn JavaScript truy cập cookie qua các API cookie của browser.
- SameSite=Lax hạn chế một số request cross-site mang cookie.

Server có thể gửi nhiều header Set-Cookie trong cùng response để tạo nhiều cookie. Mỗi cookie nên có một header Set-Cookie riêng. Không gộp nhiều cookie vào một header bằng dấu phẩy vì thuộc tính Expires có thể chứa dấu phẩy và việc phân tích sẽ trở nên mơ hồ.

### Browser gửi cookie bằng Cookie

Khi request tiếp theo khớp domain/host, path, thời hạn và các chính sách bảo mật, browser tự gửi cookie:

~~~http
GET /account HTTP/1.1
Host: shop.example
Cookie: session_id=RANDOM_OPAQUE_VALUE
Accept: text/html
~~~

Header Cookie chỉ mang các cặp tên/giá trị được gửi. Các thuộc tính Path, Secure, HttpOnly, SameSite, Domain và Expires không được lặp lại trong request header. Browser dùng các thuộc tính này để quyết định cookie nào được gửi.

Ứng dụng không nên tin giá trị cookie chỉ vì browser đã gửi nó. Client có thể sửa request bằng công cụ lập trình, proxy hoặc script. Server phải kiểm tra session identifier, trạng thái session, thời hạn, quyền và tính hợp lệ ở phía server.

### Cookie không phải lúc nào cũng là session

Cookie có thể lưu nhiều loại dữ liệu:

- Session identifier ngẫu nhiên.
- Tùy chọn giao diện ít nhạy cảm như theme hoặc ngôn ngữ.
- Mã phân tích hoặc đo lường theo chính sách quyền riêng tư.
- Token xác thực hoặc token phục vụ một chức năng cụ thể.

Không nên lưu mật khẩu, secret dài hạn, quyền quản trị hoặc dữ liệu cá nhân nhạy cảm trực tiếp trong cookie dạng rõ. Cookie thường được gửi tự động với request phù hợp, nên một giá trị đặt trong cookie có thể đi theo nhiều request tới cùng phạm vi host/path.

Một cookie chứa token ký số hoặc mã hóa vẫn cần kiểm tra chữ ký, audience, issuer, thời hạn và mục đích sử dụng. Mã hóa không tự giải quyết replay, thu hồi hay việc token bị đánh cắp.

### Cookie khác localStorage và sessionStorage

Cookie, localStorage và sessionStorage đều có thể lưu dữ liệu phía browser, nhưng cách truy cập và gửi dữ liệu khác nhau:

| Cơ chế | Phạm vi chính | Tự gửi theo HTTP request? | JavaScript đọc được? | Vòng đời |
|---|---|---|---|---|
| Cookie | Host/domain, path và các policy cookie | Có, nếu request khớp scope và policy | Có, trừ cookie HttpOnly | Session cookie hoặc persistent cookie |
| localStorage | Origin | Không | Có | Thường tồn tại qua lần mở browser cho đến khi bị xóa |
| sessionStorage | Origin và browsing context/tab | Không | Có | Thường gắn với page session của tab |

Session cookie là cookie không khai báo Expires/Max-Age; nó không phải sessionStorage. localStorage và sessionStorage không có thuộc tính HttpOnly. Nếu lưu bearer token trong Web Storage, JavaScript chạy cùng origin có thể đọc token, nên XSS có thể đánh cắp nó. Nếu dùng cookie HttpOnly, JavaScript không đọc trực tiếp được cookie nhưng browser tự gửi cookie, làm CSRF trở thành rủi ro cần xử lý. Lựa chọn phụ thuộc threat model và cách ứng dụng bảo vệ XSS/CSRF; không có một nơi lưu token phù hợp cho mọi ứng dụng.

## 3. Phạm vi cookie: host, domain, path và scheme

Browser không gửi mọi cookie cho mọi request. Nó áp dụng quy tắc phạm vi trước khi tạo header Cookie.

### Host-only cookie và thuộc tính Domain

Nếu server bỏ thuộc tính Domain, cookie là host-only cookie: nó chỉ được gửi tới đúng host đã tạo cookie.

~~~http
Set-Cookie: session_id=abc123; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Nếu server chỉ định Domain:

~~~http
Set-Cookie: preference=compact; Domain=example.com; Path=/
~~~

cookie có thể được gửi tới domain example.com và các subdomain phù hợp, tùy quy tắc domain-match. Domain mở rộng phạm vi cookie, nên không nên dùng nếu không cần chia sẻ giữa subdomain.

Một server không thể đặt cookie cho domain tùy ý bên ngoài domain mà nó được phép quản lý. Browser cũng áp dụng danh sách public suffix để ngăn việc đặt cookie cho các hậu tố công cộng như một TLD hoặc một public suffix không thuộc quyền quản trị của site. Dấu chấm đầu trong Domain như .example.com không tạo ra khác biệt ngữ nghĩa trong xử lý hiện đại.

Host-only và Domain cookie có thể cùng tồn tại với tên giống nhau nhưng phạm vi khác nhau. Điều đó có thể làm request chứa các cặp trùng tên; server không nên dựa vào thứ tự để đoán cookie nào là đúng. Hãy dùng tên cookie rõ ràng, scope nhất quán và xóa cookie cũ đúng Domain/Path khi thay đổi thiết kế.

### Path điều khiển việc gửi cookie

Path giới hạn những URL path mà browser sẽ gửi cookie. Ví dụ Path=/admin có thể giới hạn cookie vào các request có path phù hợp với /admin; quy tắc path-match xét ranh giới dấu gạch chéo, nên /administrator không mặc nhiên khớp với /admin.

Path hữu ích để giảm việc gửi cookie không cần thiết, nhưng **không phải ranh giới bảo mật**. Các ứng dụng trên cùng host có thể có nhiều cách tương tác; không nên dùng Path để bảo vệ secret giữa các ứng dụng không tin cậy. Nếu cần cô lập bảo mật, hãy dùng host riêng và chính sách xác thực phù hợp.

### Cookie không được cô lập theo port

Cookie không có thuộc tính Port. Các dịch vụ HTTP trên các port khác nhau của cùng host có thể nằm trong phạm vi cookie giống nhau nếu các thuộc tính khác khớp. Vì vậy, chạy hai ứng dụng không tin cậy trên hai port của cùng host không tạo ra sự cô lập cookie.

Scheme cũng không phải một phần của host-only/domain matching. Thuộc tính Secure điều khiển việc gửi qua kênh an toàn; nó không biến cookie thành một cookie chỉ thuộc một origin HTTPS duy nhất theo mô hình origin của trình duyệt.

### Cookie theo host và subdomain

Giả sử có các host:

- shop.example.com
- admin.example.com
- blog.example.com

Cookie host-only tạo từ shop.example.com chỉ dành cho host đó. Cookie Domain=example.com có thể được gửi đến cả ba host nếu path và các điều kiện khác phù hợp. Vì vậy, một subdomain bị chiếm quyền hoặc chạy ứng dụng yếu có thể tạo rủi ro cho cookie chia sẻ ở domain cha.

Với session đăng nhập, ưu tiên host-only cookie khi ứng dụng không cần chia sẻ session giữa các subdomain. Nếu phải chia sẻ, đánh giá mức độ tin cậy của mọi subdomain và cách chúng xử lý cookie.

## 4. Thuộc tính cookie và vòng đời lưu trữ

Các thuộc tính cookie giúp browser và server phối hợp về phạm vi, thời gian tồn tại và bảo vệ. Chúng không thay thế kiểm tra quyền ở server.

### Expires và Max-Age

Cookie không có Expires hoặc Max-Age thường được gọi là session cookie. Browser giữ nó trong phạm vi phiên duyệt theo cách triển khai của browser. Một số browser có thể khôi phục session sau khi khởi động lại, vì vậy không nên dùng khái niệm session cookie để đảm bảo dữ liệu chắc chắn biến mất ngay khi cửa sổ đóng.

Cookie có Max-Age hoặc Expires là persistent cookie:

~~~http
Set-Cookie: language=vi; Max-Age=2592000; Path=/; Secure; SameSite=Lax
~~~

Max-Age=2592000 yêu cầu cookie có tuổi thọ khoảng 30 ngày tính từ lúc nhận. Có thể dùng Expires với thời điểm tuyệt đối:

~~~http
Set-Cookie: notice_seen=1; Expires=Wed, 21 Oct 2026 07:28:00 GMT; Path=/
~~~

Nếu cả Max-Age và Expires xuất hiện, Max-Age được ưu tiên theo quy tắc cookie hiện đại. Thời điểm hết hạn ở browser không thay thế TTL của session ở server: session có thể bị thu hồi hoặc hết hạn sớm hơn, và server phải từ chối identifier không còn hợp lệ.

Để xóa cookie, server thường gửi lại cookie cùng tên và cùng phạm vi Domain/Path với thời hạn đã hết hoặc Max-Age=0:

~~~http
Set-Cookie: session_id=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Nếu cookie ban đầu được tạo với Domain hoặc Path khác, gửi lệnh xóa sai phạm vi có thể không xóa đúng cookie. Xóa cookie trên browser cũng không nhất thiết vô hiệu hóa session record ở server; ứng dụng cần thu hồi session phía server khi logout hoặc khi phát hiện rủi ro.

### Secure

Secure yêu cầu browser chỉ gửi cookie qua kênh được xem là an toàn, thường là HTTPS. Nó giúp tránh gửi cookie trong request HTTP thuần. Tuy nhiên, Secure không mã hóa giá trị khi cookie được lưu trong browser và không bảo vệ nếu endpoint HTTPS hoặc thiết bị client bị xâm nhập.

Một ứng dụng đăng nhập nên đặt Secure cho cookie session và chuyển toàn bộ luồng xác thực sang HTTPS. HSTS có thể giúp browser tránh downgrade sang HTTP, nhưng không thay thế Secure flag cho cookie.

### HttpOnly

HttpOnly ngăn script phía client đọc cookie qua các API như document.cookie. Điều này làm giảm khả năng JavaScript lấy trực tiếp session cookie khi có XSS.

HttpOnly không ngăn browser tự gửi cookie theo request phù hợp. Vì vậy, mã JavaScript bị khai thác vẫn có thể thực hiện hành động thay người dùng trong trang đang đăng nhập, dù không đọc được giá trị cookie. HttpOnly giảm một dạng đánh cắp credential nhưng không loại bỏ tác động của XSS.

### SameSite

SameSite điều khiển việc browser gửi cookie trong một số ngữ cảnh cross-site. Nó giúp giảm nguy cơ Cross-Site Request Forgery (CSRF), vì browser không phải lúc nào cũng đính kèm cookie xác thực khi request được khởi tạo từ site khác.

Nếu không khai báo SameSite, nhiều browser hiện đại áp dụng chính sách mặc định gần với Lax; chi tiết tương thích có thể khác giữa user agent. Cookie xác thực nên khai báo giá trị rõ ràng để hợp đồng không phụ thuộc vào mặc định của browser.

Ba giá trị thường dùng:

| Giá trị | Hành vi khái quát | Tình huống |
|---|---|---|
| Strict | Hạn chế gửi cookie trong ngữ cảnh cross-site | Session cần chính sách chặt; có thể làm người dùng chưa đăng nhập khi đi từ liên kết bên ngoài |
| Lax | Cho phép một số điều hướng top-level an toàn từ site khác, hạn chế nhiều request cross-site khác | Lựa chọn mặc định thực dụng cho nhiều session web |
| None | Cho phép gửi trong ngữ cảnh cross-site nếu các điều kiện browser đáp ứng | Một số luồng đăng nhập liên site hoặc nhúng nội dung cần cookie cross-site; phải đi cùng Secure trong browser hiện đại |

Ví dụ:

~~~http
Set-Cookie: session_id=abc123; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

SameSite dựa trên khái niệm site, không hoàn toàn giống origin. Site thường được xác định từ scheme và registrable domain (phần domain đăng ký được, theo public suffix rules); vì vậy hai subdomain có thể là same-site dù khác origin, còn hai hostname khác registrable domain có thể là cross-site. Cách tính site hiện đại còn xét scheme, vì vậy không nên xem SameSite là một phép so sánh đơn giản giữa hostname.

SameSite là một lớp phòng vệ CSRF, không phải biện pháp duy nhất. Ứng dụng vẫn cần bảo vệ thao tác thay đổi trạng thái bằng CSRF token hoặc cơ chế tương đương, kiểm tra Origin/Referer khi phù hợp, không dùng GET cho hành động thay đổi dữ liệu và thiết kế xác thực đúng.

### Cookie prefixes

Browser hiện đại có thể áp dụng quy tắc bổ sung cho một số tiền tố tên cookie:

- Cookie bắt đầu bằng __Secure- phải được đặt từ secure context và có thuộc tính Secure.
- Cookie bắt đầu bằng __Host- phải được đặt từ secure origin, có Secure, Path=/ và không có Domain; điều này buộc cookie gắn với host tạo ra nó.

Ví dụ:

~~~http
Set-Cookie: __Host-session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Tiền tố __Host- phù hợp với session cookie cần host-only scope và hạn chế việc subdomain đặt cookie cùng tên với Domain rộng. Đây là lớp bảo vệ do browser thực thi khi hỗ trợ; server vẫn phải kiểm tra session và không được xem tên prefix là bằng chứng xác thực.

### Thuộc tính phụ và giới hạn thực tế

Cookie còn có các thuộc tính khác tùy chuẩn và mức hỗ trợ, chẳng hạn Partitioned để lưu cookie theo partition trong một số kịch bản nhúng cross-site. Browser hỗ trợ cookie partitioned yêu cầu thuộc tính Secure. Cookie partitioning giúp giảm việc theo dõi người dùng xuyên site, nhưng không thay thế thiết kế xác thực của ứng dụng.

Browser đặt giới hạn về kích thước cookie, số lượng cookie và tổng dung lượng theo host/domain. Các giới hạn cụ thể có thể thay đổi giữa browser và phiên bản. Cookie lớn làm request header tăng theo mọi request phù hợp, tiêu tốn băng thông và có thể khiến server hoặc proxy từ chối header quá lớn. Chỉ lưu dữ liệu tối thiểu, tránh nhét toàn bộ profile hoặc giỏ hàng vào cookie.

## 5. Session đăng nhập: định danh không phải toàn bộ trạng thái

### Session ID opaque

Một thiết kế phổ biến là lưu trạng thái ở server và chỉ gửi một mã định danh ngẫu nhiên trong cookie:

~~~text
Browser cookie:
__Host-session=Q9p...random...x2

Server-side session store:
session_id_hash -> {
    user_id,
    authenticated_at,
    created_at,
    last_seen_at,
    idle_expires_at,
    absolute_expires_at,
    privilege_level,
    csrf_secret
}
~~~

Giá trị cookie nên là chuỗi ngẫu nhiên có entropy đủ lớn, được tạo từ bộ sinh số ngẫu nhiên mật mã (CSPRNG); thiết kế phổ biến dùng ít nhất 128 bit ngẫu nhiên. Session ID phải khó đoán và không chứa thông tin cá nhân hay quyền hạn ở dạng có thể đọc trực tiếp.

Trong thực tế, server có thể lưu hash của session ID thay vì giá trị gốc để giảm tác động nếu session store bị đọc trái phép. Khi nhận cookie, server hash giá trị nhận được rồi tra cứu record tương ứng. Cách này cần bảo đảm token đủ ngẫu nhiên và lookup được thiết kế phù hợp.

### Quy trình tạo session sau đăng nhập

Một luồng đăng nhập an toàn thường có các bước:

1. Browser gửi thông tin đăng nhập qua HTTPS.
2. Server xác minh credential và áp dụng chính sách như MFA, rate limit, khóa tài khoản hoặc phát hiện bất thường.
3. Nếu xác thực thành công, server tạo session ID mới bằng nguồn ngẫu nhiên mật mã.
4. Server lưu session record, gắn với user ID và metadata cần thiết.
5. Server gửi Set-Cookie với Secure, HttpOnly, SameSite và Path phù hợp.
6. Browser lưu cookie và tự gửi nó trong các request tiếp theo thuộc phạm vi.
7. Server xác minh session còn tồn tại, chưa hết hạn, chưa bị thu hồi và có quyền cho thao tác hiện tại.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant A as Application
    participant S as Session Store
    B->>A: POST /login (credentials)
    A->>A: Verify credentials
    A->>S: Create session record
    S-->>A: Stored
    A-->>B: 302 + Set-Cookie
    B->>A: GET /account + Cookie
    A->>S: Lookup session ID
    S-->>A: User context
    A->>A: Check authorization
    A-->>B: 200 response
    B->>A: POST /logout + CSRF token
    A->>S: Revoke session
    A-->>B: Response + Set-Cookie Max-Age=0
~~~

Không nên tạo session ID dễ đoán từ user ID, email, timestamp hoặc bộ đếm. Session ID là bearer credential: ai có được giá trị hợp lệ có thể có khả năng sử dụng phiên đó trong phạm vi quyền của nó.

### Session fixation và rotate identifier

Session fixation xảy ra khi kẻ tấn công khiến nạn nhân sử dụng một session ID mà kẻ tấn công đã biết hoặc có thể kiểm soát, rồi chờ nạn nhân đăng nhập để chiếm phiên đã được nâng quyền.

Biện pháp quan trọng là tạo session ID mới sau khi đăng nhập thành công và sau các thay đổi quyền quan trọng. Không tiếp tục dùng một anonymous session identifier như authenticated session identifier nếu nó có thể đã bị lộ hoặc được thiết lập từ trước. Session cũ cần bị vô hiệu hóa hoặc không còn được chấp nhận theo chính sách.

Cũng nên rotate session khi nâng quyền, thay đổi mật khẩu, bật/tắt MFA hoặc thực hiện thao tác nhạy cảm. Việc rotate phải xử lý các request đồng thời để tránh người dùng bị đăng xuất bất ngờ hoặc request cũ tiếp tục dùng session đã bị thu hồi.

### Kiểm tra quyền ở từng request

Session hợp lệ chỉ chứng minh request gắn với một phiên đã được xác thực. Nó không chứng minh người dùng có quyền truy cập mọi tài nguyên.

Server phải kiểm tra authorization cho từng thao tác: user có được đọc đơn hàng này không, có được chỉnh sửa tài khoản kia không, có thuộc tenant đang yêu cầu không, role hiện tại còn hiệu lực không. Không nên chỉ ẩn nút trên giao diện rồi coi đó là bảo vệ.

Session record có thể lưu user ID và metadata; quyền nghiệp vụ nên được kiểm tra theo chính sách và dữ liệu hiện tại. Nếu role bị thu hồi, hệ thống cần có cách để thay đổi đó có hiệu lực mà không phải chờ session cookie tự hết hạn.

## 6. Session lifecycle: tạo, gia hạn, hết hạn và thu hồi

Một session cần có vòng đời rõ ràng. Nếu chỉ đặt cookie hết hạn sau nhiều tháng mà server không quản lý session record, session bị đánh cắp có thể còn dùng được rất lâu.

### Idle timeout và absolute timeout

- **Idle timeout:** phiên hết hạn sau một khoảng thời gian không có hoạt động hợp lệ.
- **Absolute timeout:** phiên hết hạn tại một thời điểm tối đa tính từ lúc tạo, dù người dùng vẫn hoạt động.
- **Reauthentication window:** một số thao tác nhạy cảm yêu cầu xác thực lại gần đây, dù session vẫn còn hợp lệ.

Ví dụ, ứng dụng có thể đặt idle timeout 30 phút và absolute timeout 12 giờ. Đây chỉ là giá trị minh họa; chính sách thực tế phải dựa trên mức độ nhạy cảm, rủi ro và trải nghiệm người dùng. Không nên chỉ dựa vào browser cookie expiration vì client có thể sửa hoặc giữ cookie cũ; server mới là nơi quyết định session còn hiệu lực hay không.

### Sliding expiration

Một số ứng dụng cập nhật last_seen_at hoặc idle_expires_at sau mỗi request hợp lệ. Đây là sliding expiration. Cần giới hạn absolute timeout để một session không kéo dài vô hạn chỉ vì có request nền hoặc polling.

Nếu mỗi request đều ghi session store, lưu lượng cao có thể tạo write amplification. Có thể cập nhật theo khoảng thời gian, dùng TTL ở cache hoặc tách last-seen telemetry khỏi trạng thái xác thực cốt lõi. Nhưng phải bảo đảm việc gia hạn không làm session bị kéo dài ngoài chính sách.

### Logout và thu hồi session

Logout nên làm nhiều hơn việc xóa cookie trong browser:

1. Server nhận request logout được bảo vệ khỏi CSRF.
2. Server đánh dấu session ID là revoked hoặc xóa record khỏi session store.
3. Server trả Set-Cookie xóa cookie đúng tên, Domain và Path.
4. Browser xóa cookie theo response.
5. Các request tiếp theo dùng session ID cũ phải bị từ chối.

Nếu ứng dụng chỉ xóa cookie phía client mà không thu hồi session ở server, một bản sao cookie bị đánh cắp vẫn có thể dùng được. Ngược lại, nếu server thu hồi nhưng browser chưa xóa cookie, request sau sẽ bị từ chối và có thể khiến client phải đăng nhập lại.

Ứng dụng có thể hỗ trợ logout một phiên, logout mọi phiên của user, thu hồi tất cả session sau đổi mật khẩu hoặc sau phát hiện rủi ro. Một user_sessions index hoặc session version theo user có thể giúp thực hiện thao tác thu hồi hàng loạt.

### Concurrent sessions và thiết bị

Một người dùng có thể đăng nhập trên laptop, điện thoại và nhiều browser. Mỗi thiết bị nên có session ID riêng để có thể thu hồi từng phiên, hiển thị danh sách thiết bị và phát hiện hoạt động bất thường.

Không nên dùng một session ID chung cho mọi thiết bị. Nếu một thiết bị bị mất, server cần có thể thu hồi riêng phiên của thiết bị đó mà không bắt buộc đăng xuất tất cả người dùng khác, trừ khi chính sách rủi ro yêu cầu.

## 7. Cookie, CSRF và XSS: browser tự động gửi credential tạo ra rủi ro gì?

### CSRF: request hợp lệ được gửi từ ngữ cảnh không mong muốn

Cross-Site Request Forgery xảy ra khi browser của người dùng đã đăng nhập gửi một request mang cookie xác thực tới website, dù thao tác được kích hoạt từ một site khác. Vì cookie được browser tự động đính kèm theo quy tắc phạm vi, website đích có thể nhận được credential mà người dùng không chủ động cung cấp trong thao tác đó.

Ví dụ, người dùng đang đăng nhập tại bank.example. Một trang độc hại có thể cố gắng khiến browser gửi form POST tới endpoint thay đổi thông tin nhận tiền. Nếu browser gửi session cookie và ứng dụng không kiểm tra nguồn gốc hoặc CSRF token, request có thể được xử lý như hành động của người dùng.

CSRF không đòi hỏi kẻ tấn công đọc được response. Chỉ cần khiến browser gửi request có tác động là có thể gây hại.

~~~mermaid
sequenceDiagram
    participant X as Attacker Site
    participant B as Victim Browser
    participant A as Authenticated App
    Note over B,A: Browser đang có session cookie hợp lệ
    X->>B: Kích hoạt form hoặc navigation cross-site
    B->>A: Request (cookie được gửi nếu policy cho phép)
    A->>A: Kiểm tra SameSite, Origin và CSRF token
    alt Kiểm tra thất bại
        A-->>B: Reject request
    else Kiểm tra hợp lệ
        A-->>B: Process request
    end
~~~

### Các lớp phòng vệ CSRF

1. **CSRF token:** server cấp token gắn với session hoặc một ngữ cảnh tin cậy; form hoặc JavaScript gửi token trong body/header. Server xác minh token trước khi xử lý thao tác thay đổi trạng thái.
2. **SameSite cookie:** chọn Strict hoặc Lax khi phù hợp để giảm cookie được gửi trong request cross-site.
3. **Origin/Referer validation:** kiểm tra nguồn của request trên các endpoint nhạy cảm theo chính sách được xác định rõ.
4. **Custom request header:** với API chỉ gọi bằng script cùng origin, có thể yêu cầu header tùy chỉnh và cấu hình CORS chặt chẽ; đây là lớp bổ sung, không phải lý do bỏ các kiểm tra khác.
5. **Không dùng GET để thay đổi trạng thái:** GET phải an toàn theo ngữ nghĩa HTTP; thao tác thay đổi dữ liệu cần method và bảo vệ phù hợp.

Một CSRF token có thể là synchronizer token lưu server-side hoặc signed double-submit cookie theo thiết kế cẩn thận. Không đặt token tĩnh, dễ đoán hoặc dùng chung cho mọi người dùng. Token phải được kiểm tra gắn với session và không được lộ qua URL, log hoặc referrer.

### SameSite không thay thế CSRF token

SameSite giảm một số đường tấn công nhưng không giải quyết mọi trường hợp:

- Subdomain khác origin nhưng có thể cùng site; một subdomain yếu có thể tạo request same-site.
- Browser cũ hoặc embedded user agent có thể có hành vi khác.
- Một số luồng cross-site hợp lệ cần cookie SameSite=None.
- XSS trên chính origin vẫn có thể gửi request cùng ngữ cảnh tin cậy.

Vì vậy, với thao tác quan trọng như chuyển tiền, đổi email, đổi mật khẩu hoặc thay đổi quyền, nên có CSRF token và xác thực lại theo mức rủi ro, bên cạnh SameSite.

### CORS khác CSRF như thế nào?

CORS điều khiển việc script từ origin khác có được phép đọc response hay không. CSRF liên quan việc browser gửi request mang credential và tạo side effect. Một request cross-site có thể tới server và làm thay đổi dữ liệu ngay cả khi JavaScript của site khởi tạo không đọc được response.

CORS preflight có thể chặn một số request không đơn giản trước khi gửi request thực, nhưng nhiều request đơn giản như form submission không cần preflight. Không dùng CORS như biện pháp duy nhất để chống CSRF.

### XSS và đánh cắp session

Cross-Site Scripting xảy ra khi attacker đưa script không tin cậy vào trang chạy trong origin của ứng dụng. Nếu cookie không có HttpOnly, script có thể tìm cách đọc cookie qua API browser và gửi giá trị ra ngoài. Nếu cookie có HttpOnly, script thường không đọc trực tiếp được session cookie, nhưng vẫn có thể thực hiện thao tác trong ngữ cảnh đăng nhập của trang.

Phòng vệ XSS cần encode output theo ngữ cảnh, sanitize HTML khi thật sự cần cho phép HTML, dùng Content Security Policy phù hợp, tránh API nguy hiểm và quản lý dependency frontend. HttpOnly là một lớp giảm thiểu, không thay thế việc loại bỏ XSS.

### Session hijacking và replay

Session hijacking là việc kẻ tấn công có được session identifier hoặc token hợp lệ và sử dụng nó để giả làm người dùng. Credential có thể bị lộ qua malware, thiết bị bị xâm nhập, log, extension độc hại, proxy không tin cậy, XSS hoặc kênh truyền không được bảo vệ.

Các biện pháp giảm rủi ro:

- Dùng HTTPS toàn bộ luồng và cookie Secure.
- Dùng HttpOnly để hạn chế script đọc session cookie.
- Chọn SameSite và triển khai CSRF protection.
- Tạo session ID đủ ngẫu nhiên, rotate sau đăng nhập và nâng quyền.
- Đặt idle/absolute timeout hợp lý và hỗ trợ thu hồi.
- Không ghi cookie/token vào URL, log, analytics hoặc thông báo lỗi.
- Cân nhắc phát hiện bất thường và yêu cầu xác thực lại cho thao tác nhạy cảm.

Ràng buộc session với IP hoặc User-Agent có thể làm tăng tín hiệu phát hiện bất thường nhưng không phải bằng chứng danh tính chắc chắn. IP có thể đổi do mạng di động, NAT hoặc VPN; User-Agent có thể giả mạo. Nếu ràng buộc quá cứng, người dùng hợp lệ có thể bị đăng xuất hoặc bị từ chối khi đổi mạng.

### Cookie tossing và cookie shadowing

Khi nhiều subdomain có thể đặt cookie Domain rộng, một subdomain yếu có thể cố tạo cookie cùng tên với cookie của ứng dụng chính. Request có thể chứa nhiều cookie trùng tên và server framework có thể diễn giải khác nhau. Đây là một lý do nên dùng host-only cookie, tên prefix __Host- khi phù hợp, scope rõ ràng và kiểm tra hành vi parser ở server.

## 8. Session phía server và khả năng mở rộng hệ thống

Khi một ứng dụng chạy trên nhiều instance, request liên tiếp của cùng browser có thể đến các backend khác nhau. Session design phải tính đến điều đó.

### Session lưu trong bộ nhớ của một instance

Cách đơn giản là lưu session trong RAM của process. Nó dễ triển khai và truy cập nhanh, nhưng có các giới hạn:

- Restart process có thể làm mất session.
- Load balancer đưa request tiếp theo tới instance khác sẽ không tìm thấy session.
- Scale out tạo nhiều bản session store không đồng bộ.
- Khó thu hồi session toàn cụm nếu không có kênh đồng bộ.

Cách này có thể chấp nhận trong ứng dụng nhỏ hoặc môi trường phát triển, nhưng cần hiểu rõ tác động khi restart và scale.

### Sticky session

Load balancer có thể cố định một client vào một backend bằng cookie affinity hoặc một cơ chế định tuyến khác. Điều này giảm việc request đi tới instance không giữ session, nhưng không loại bỏ trạng thái cục bộ:

- Instance lỗi vẫn làm mất session hoặc cần failover.
- Phân tải có thể mất cân bằng nếu một số client có lưu lượng cao.
- Triển khai nhiều vùng hoặc rolling update phức tạp hơn.
- Sticky cookie của load balancer khác với cookie đăng nhập của ứng dụng; cần phân biệt scope và mục đích.

### Shared session store

Một thiết kế phổ biến là lưu session trong Redis hoặc database dùng chung:

~~~text
Browser
  |
  | Cookie: __Host-session=<opaque-id>
  v
Load balancer
  |------------------|
  v                  v
App instance A       App instance B
  |                  |
  |---- Shared session store ----|
             Redis / Database
~~~

Mọi instance tra cùng một session store nên request có thể được xử lý ở bất kỳ instance nào. Cần thiết kế TTL, replication, eviction, persistence, consistency và khả năng chịu lỗi phù hợp. Nếu session store không truy cập được, ứng dụng phải quyết định fail closed hay có cơ chế dự phòng an toàn; không nên âm thầm chấp nhận session không xác minh được.

### Lưu session trong database hay cache?

| Tiêu chí | Database | In-memory cache như Redis |
|---|---|---|
| Độ bền | Có thể cấu hình lưu bền và phục hồi | Tùy persistence và cấu hình |
| TTL | Có thể cần job hoặc index để dọn record | Thường có TTL native theo key |
| Độ trễ | Phụ thuộc database và workload | Thường thấp khi truy cập trong mạng gần |
| Khả năng truy vấn | Hỗ trợ truy vấn và audit phong phú | Tối ưu cho key lookup và thao tác đơn giản |
| Rủi ro vận hành | Tải session có thể cạnh tranh với nghiệp vụ | Eviction, failover và memory pressure cần quản lý |

Session store nên chứa dữ liệu tối thiểu để xác minh phiên và tìm user. Không dùng cache có eviction không kiểm soát như nguồn duy nhất cho trạng thái quan trọng nếu việc mất record có hậu quả nghiệp vụ không chấp nhận được.

### Stateless token: JWT và opaque token

Một lựa chọn khác là access token có chữ ký, chẳng hạn JWT. Server xác minh chữ ký, issuer, audience, thời hạn và claims mà không nhất thiết tra session store cho mỗi request. Điều này có thể giảm truy vấn trạng thái tập trung, nhưng token thường khó thu hồi ngay trước khi hết hạn nếu không có denylist, introspection hoặc versioning.

JWT ở dạng JWS thông thường có header và payload được biểu diễn bằng Base64URL; chữ ký bảo vệ tính toàn vẹn nhưng không mã hóa bí mật nội dung. Người giữ token có thể giải mã phần header và payload để đọc claims; không đưa mật khẩu, secret hoặc dữ liệu nhạy cảm vào payload với giả định rằng chữ ký sẽ che giấu nội dung. Server phải kiểm tra thuật toán được cho phép, chữ ký, issuer, audience, thời hạn và các claims bắt buộc theo hợp đồng; không chỉ decode token rồi tin dữ liệu.

Opaque token chỉ là chuỗi ngẫu nhiên; resource server cần tra authorization server hoặc token store để biết trạng thái. Nó dễ thu hồi tập trung hơn nhưng có thể thêm network lookup.

| Tiêu chí | Server-side session | Signed self-contained token |
|---|---|---|
| Trạng thái chính | Server store | Claims trong token |
| Xác minh | Lookup session và kiểm tra trạng thái | Verify chữ ký và claims |
| Thu hồi ngay | Dễ hơn nếu mọi request kiểm tra store | Cần denylist, introspection, versioning hoặc token ngắn hạn |
| Dung lượng request | Cookie thường nhỏ | Token có thể lớn hơn |
| Thay đổi quyền | Có thể cập nhật session/store | Claims đã phát hành có thể cũ đến khi token hết hạn |
| Phù hợp | Web app cần logout/thu hồi rõ ràng | API phân tán có chính sách token phù hợp |

Không có lựa chọn nào tự động an toàn hơn. Chọn dựa trên yêu cầu thu hồi, quy mô, độ trễ, số dịch vụ, khả năng vận hành khóa và mức độ chấp nhận token bị lộ.

## 9. Cookie trong fetch, API và đăng nhập liên site

Browser có thể gửi cookie tự động cho navigation hoặc request phù hợp, nhưng các API fetch/XHR còn chịu quy tắc credentials và CORS.

Cookie là credential tự động được browser gắn vào request khi scope và policy phù hợp. Ngược lại, Authorization: Bearer thường được ứng dụng client thêm tường minh vào request. Điều này làm thay đổi bề mặt CSRF: trang bên ngoài thường không thể tự đọc token của ứng dụng để tạo header Authorization, nhưng XSS hoặc việc lưu token không an toàn vẫn có thể làm lộ bearer token. Không có cơ chế lưu token nào thay thế được kiểm soát XSS và authorization.

Với fetch, chế độ credentials mặc định là same-origin trong môi trường browser hiện đại. Muốn gửi credential tới origin khác, client có thể cần credentials: include; server phải trả các CORS header phù hợp, trong đó Access-Control-Allow-Credentials: true và Access-Control-Allow-Origin phải là origin cụ thể, không dùng wildcard cho response có credentials. Nếu server chọn origin từ allowlist theo request, nên trả Vary: Origin để cache trung gian không dùng nhầm response CORS của origin khác.

SameSite vẫn áp dụng song song. credentials: include không ép browser gửi cookie bị chặn bởi SameSite, third-party cookie policy hoặc phạm vi Domain/Path. CORS cũng không làm cookie vượt qua Secure, HttpOnly hoặc các chính sách cookie khác.

Ví dụ khái quát:

~~~javascript
fetch("https://api.example.net/profile", {
  method: "GET",
  credentials: "include"
});
~~~

Nếu request cross-origin có cookie, server cần cho phép đúng origin và credentials theo CORS. Với request thay đổi trạng thái, vẫn phải áp dụng CSRF protection. Không dùng wildcard origin rồi phản chiếu tùy tiện Origin của request mà không có allowlist.

Đăng nhập liên site có thể cần redirect qua identity provider. Cookie của identity provider và cookie của ứng dụng là hai phạm vi khác nhau; mỗi bên có thể có session riêng. Browser privacy policy và third-party cookie restrictions có thể ảnh hưởng iframe hoặc silent login. Thiết kế hiện đại thường ưu tiên top-level redirect hoặc cơ chế được browser hỗ trợ thay vì phụ thuộc cookie bên thứ ba không ổn định.

## 10. Quan sát và thực hành

### Xem cookie trong Developer Tools

Trong browser, mở Developer Tools và chọn tab Application/Storage -> Cookies (tên menu có thể khác theo browser). Kiểm tra:

- Name và Value.
- Domain và Path.
- Expires/Max-Age.
- Secure và HttpOnly.
- SameSite.
- Partition Key nếu browser hiển thị cookie partitioned.
- Request nào đã gửi cookie và response nào đã đặt/xóa cookie.

Trong Network panel, chọn một request và xem Request Headers, Response Headers. Cookie có thể bị browser chặn hoặc loại bỏ theo policy; xem lý do trong tab Issues hoặc thông tin cookie blocked nếu browser cung cấp.

Không chụp hoặc chia sẻ ảnh chứa session cookie thật. Giá trị cookie có thể tương đương credential đang đăng nhập.

### Quan sát bằng curl

curl không có cookie jar mặc định giống browser, nhưng có thể lưu và gửi cookie qua file:

~~~bash
curl -i -c cookies.txt https://shop.example/login
curl -i -b cookies.txt https://shop.example/account
~~~

- -c ghi cookie server gửi vào cookie jar file.
- -b đọc cookie jar để gửi cookie phù hợp với request.
- -i hiển thị response headers, giúp quan sát Set-Cookie.

Đây là cách kiểm tra giao thức cơ bản. curl không tự mô phỏng đầy đủ browser security model, SameSite navigation context, third-party cookie policy, Service Worker hay CORS enforcement. Không dùng cookie jar chứa credential thật trong thư mục chia sẻ hoặc commit vào source control.

### Ví dụ response đăng nhập và request kế tiếp

Response sau khi đăng nhập:

~~~http
HTTP/1.1 302 Found
Location: /account
Set-Cookie: __Host-session=opaque-random-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

Request tiếp theo:

~~~http
GET /account HTTP/1.1
Host: shop.example
Cookie: __Host-session=opaque-random-id
~~~

Server dùng giá trị cookie để tìm session record. Nếu record còn hiệu lực, server tải user context và kiểm tra quyền truy cập. Nếu record hết hạn hoặc bị thu hồi, server từ chối phiên và yêu cầu đăng nhập lại.

Cache-Control: no-store yêu cầu cache không lưu response đăng nhập này. Với response chứa dữ liệu tài khoản hoặc nội dung cá nhân hóa, cần chọn cache policy phù hợp để shared cache không phục vụ nhầm dữ liệu của một người dùng cho người khác. Quy tắc cache response không thay thế cookie/session lifecycle.

### Bài tập quan sát

1. Tạo một trang thử nghiệm có endpoint đặt cookie với Path=/, Secure, HttpOnly và SameSite=Lax. Xem cookie trong DevTools và ghi lại thuộc tính.
2. Thêm Max-Age vào cookie rồi kiểm tra browser hiển thị expiry. Gửi Max-Age=0 với cùng Path/Domain để xóa.
3. Tạo hai subdomain trong môi trường lab. So sánh host-only cookie với cookie Domain rộng và quan sát request nào gửi từng cookie.
4. Tạo session ID ngẫu nhiên ở server, lưu record có TTL và dùng cookie để truy cập endpoint profile.
5. Sau login, rotate session ID và thử lại ID cũ. Xác nhận ID cũ không còn được chấp nhận.
6. Logout bằng cách thu hồi record phía server và xóa cookie. Thử replay cookie cũ để kiểm tra server từ chối.
7. Thử SameSite=Lax và SameSite=Strict trong một luồng điều hướng từ site khác; ghi nhận khác biệt theo browser.
8. Tạo một form thay đổi dữ liệu trong lab và kiểm tra CSRF token, Origin validation cùng SameSite. Chỉ thực hiện trong môi trường do bạn kiểm soát.

## 11. Checklist thiết kế cookie và session an toàn

Trước khi phát hành một tính năng đăng nhập, kiểm tra các điểm sau:

- Session ID được tạo bằng CSPRNG, đủ entropy, không chứa thông tin người dùng và không đoán được.
- Session cookie dùng HTTPS và có Secure, HttpOnly, SameSite phù hợp.
- Ưu tiên host-only cookie; cân nhắc __Host- prefix nếu đáp ứng yêu cầu triển khai.
- Domain và Path được đặt tối thiểu; không xem Path là ranh giới bảo mật.
- Có idle timeout và absolute timeout do server kiểm soát.
- Rotate session sau đăng nhập, nâng quyền và các thay đổi credential quan trọng.
- Logout thu hồi session phía server và xóa cookie đúng phạm vi.
- Authorization được kiểm tra trên từng request; session hợp lệ không đồng nghĩa mọi thao tác đều được phép.
- Các thao tác thay đổi trạng thái có CSRF protection; không dựa riêng vào SameSite hoặc CORS.
- XSS được phòng vệ bằng encode/sanitize output, CSP và kiểm soát script.
- Không ghi session cookie/token vào URL, log, analytics hoặc source control.
- Session store có TTL, kiểm soát truy cập, bảo vệ dữ liệu và phương án khi store lỗi.
- Token tự chứa có chính sách issuer, audience, expiry, key rotation và revocation rõ ràng.
- Có khả năng thu hồi một phiên hoặc toàn bộ phiên khi mất thiết bị, đổi mật khẩu hay phát hiện bất thường.

## Kết luận

HTTP stateless ở tầng giao thức: mỗi request được xử lý theo thông tin mà nó mang và các quy tắc ứng dụng. Cookie giúp browser lưu và tự gửi dữ liệu theo host/domain, path, thời hạn và chính sách bảo mật. Session ID trong cookie thường là chìa khóa tra cứu trạng thái ở server; nó không nên chứa dữ liệu nhạy cảm hoặc quyền hạn có thể tin trực tiếp.

Một hệ thống đăng nhập tốt quản lý trọn vòng đời session: tạo ID khó đoán, rotate sau xác thực, kiểm tra quyền trên từng request, giới hạn idle/absolute timeout, thu hồi ở server khi logout và xử lý session store khi scale. Secure, HttpOnly, SameSite và __Host- là các lớp bảo vệ hữu ích, nhưng không thay thế HTTPS, CSRF token, phòng vệ XSS, authorization và quy trình vận hành.

Khi debug, hãy lần theo cả hai phía: response Set-Cookie cho biết server yêu cầu browser lưu gì; request Cookie cho biết browser đã gửi gì; session store cho biết server còn chấp nhận phiên hay không. Ba góc nhìn này giúp phân biệt lỗi cookie scope, browser policy, session expiration, revocation và lỗi phân quyền trong ứng dụng.
