# Logout endpoint

Đăng xuất là thao tác kết thúc hoặc chấm dứt quyền sử dụng một phiên đã xác thực. Một nút “Đăng xuất” trên giao diện chỉ là điểm bắt đầu; hệ thống cần xử lý phiên ở phía máy chủ, cookie, access token, refresh token và các phiên liên quan theo đúng mô hình xác thực đang sử dụng. Nếu chỉ xóa thông tin ở trình duyệt nhưng credential vẫn còn hiệu lực, người khác có thể tiếp tục sử dụng phiên hoặc token đã bị bỏ lại.

**Logout endpoint** là endpoint hoặc luồng giao thức được client gọi để kết thúc phiên đăng nhập, thu hồi credential hoặc yêu cầu nhà cung cấp danh tính kết thúc phiên liên kết. Đây là một điểm tương tác quan trọng trong **session và token attack surface** của module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**. Cần kiểm kê endpoint này như một chức năng bảo mật có tác động tới danh tính, trạng thái phiên và quyền truy cập.

Một thiết kế logout tốt xác định rõ phiên nào bị kết thúc, credential nào bị vô hiệu hóa, phạm vi logout là ứng dụng hiện tại hay toàn bộ hệ thống đăng nhập liên kết, và client nhận được trạng thái nào sau khi hoàn tất. Hành vi phải nhất quán giữa web, mobile, API, identity provider và các dịch vụ phân tán.

## 1. Logout endpoint là gì?

Logout endpoint nhận yêu cầu từ client đã đăng nhập và thực hiện các bước cần thiết để chấm dứt phiên hoặc thu hồi credential. Tùy kiến trúc, endpoint có thể:

- Vô hiệu hóa session ID ở kho phiên phía máy chủ.
- Xóa hoặc hết hiệu lực cookie chứa session identifier.
- Thu hồi refresh token hoặc token family.
- Đánh dấu access token bị thu hồi nếu hệ thống hỗ trợ kiểm tra trạng thái token.
- Xóa thông tin xác thực lưu trên thiết bị hoặc trong ứng dụng client.
- Kết thúc phiên đăng nhập tại identity provider hoặc dịch vụ đăng nhập liên kết.
- Ghi nhận sự kiện logout và cung cấp kết quả cho client.

Logout có thể là một endpoint nội bộ của ứng dụng, một API token revocation, một endpoint đăng xuất của OpenID Connect Provider hoặc một chuỗi phối hợp nhiều thành phần. Không nên giả định rằng mọi ứng dụng đều có một URL logout duy nhất hoặc rằng gọi endpoint đó sẽ tự động kết thúc mọi phiên ở mọi dịch vụ.

### Phân biệt các phạm vi logout

| Phạm vi | Ý nghĩa | Ví dụ |
|---|---|---|
| Local application logout | Kết thúc phiên tại ứng dụng hiện tại | Xóa session của trang thương mại điện tử |
| Device/session logout | Kết thúc một phiên hoặc một thiết bị cụ thể | Đăng xuất phiên trên laptop bị thất lạc |
| All-sessions logout | Kết thúc mọi phiên của tài khoản trong ứng dụng hoặc tenant | Người dùng chọn “Đăng xuất khỏi tất cả thiết bị” |
| Token revocation | Thu hồi một refresh token, token family hoặc credential | Thu hồi refresh token sau khi người dùng đăng xuất |
| Identity-provider logout | Kết thúc phiên SSO tại nhà cung cấp danh tính | Đăng xuất khỏi phiên đăng nhập liên kết |

Phạm vi phải được thể hiện rõ trong giao diện, hợp đồng API và log. “Đăng xuất khỏi ứng dụng này” không nhất thiết đồng nghĩa với “đăng xuất khỏi tài khoản SSO trên mọi ứng dụng”.

## 2. Vì sao logout là một phần của attack surface?

Logout là điểm chuyển trạng thái xác thực. Nếu xử lý sai, phiên có thể tiếp tục tồn tại sau khi người dùng tin rằng đã đăng xuất. Một số tình huống rủi ro:

- Client chỉ xóa cookie cục bộ nhưng session ID phía máy chủ vẫn hợp lệ.
- Refresh token vẫn được chấp nhận và có thể tạo access token mới.
- Access token dạng bearer còn hiệu lực tới thời điểm hết hạn và không có cơ chế kiểm tra thu hồi.
- Endpoint logout chỉ kết thúc phiên hiện tại nhưng giao diện mô tả rằng mọi thiết bị đã được đăng xuất.
- Một yêu cầu logout giả mạo có thể khiến người dùng bị đăng xuất ngoài ý muốn (logout CSRF).
- Endpoint cho phép chỉ định session ID hoặc user ID tùy ý để thu hồi phiên của người khác.
- Callback hoặc redirect sau logout chuyển người dùng tới một URL không được kiểm soát.
- Ứng dụng không ghi nhận hoặc không truyền sự kiện logout tới các dịch vụ liên quan.
- Cache hoặc trình duyệt vẫn hiển thị dữ liệu riêng tư sau logout.

Logout không thay thế việc xử lý credential bị lộ. Nếu access token đã bị sao chép và vẫn còn hiệu lực, xóa cookie ở trình duyệt gốc không làm token đó mất tác dụng. Cần xác định loại credential, thời hạn và cơ chế thu hồi tương ứng.

## 3. Mô hình phiên và credential cần hiểu trước khi thiết kế logout

Hành vi logout phụ thuộc vào cách ứng dụng quản lý trạng thái đăng nhập.

### 3.1. Server-side session

Trong mô hình session phía máy chủ, client giữ một session identifier, thường trong cookie. Server dùng identifier để tra trạng thái phiên, người dùng và thông tin liên quan.

Khi logout, server cần vô hiệu hóa session record hoặc đánh dấu session không còn hợp lệ, sau đó gửi response xóa cookie ở client. Xóa cookie mà không vô hiệu hóa session record là chưa đủ vì một bản sao session ID có thể vẫn được sử dụng.

### 3.2. Self-contained access token

Access token dạng JWT có thể được kiểm tra bằng chữ ký và claim mà không cần truy vấn kho phiên ở mỗi request. Vì vậy, logout tại client không tự động làm JWT mất hiệu lực. Token thường tiếp tục được chấp nhận cho tới khi hết hạn, trừ khi hệ thống có cơ chế thu hồi hoặc kiểm tra trạng thái bổ sung.

Các phương án thường gặp:

- Dùng access token có thời hạn ngắn và thu hồi refresh token để ngăn cấp token mới.
- Dùng denylist hoặc trạng thái thu hồi cho các token cần vô hiệu hóa trước hạn.
- Kiểm tra session/version hoặc token family tại dịch vụ xác thực.
- Dùng introspection hoặc cơ chế xác minh trạng thái với authorization server khi phù hợp.

Mỗi lựa chọn có chi phí về độ trễ, khả năng mở rộng, tính sẵn sàng và độ phức tạp đồng bộ. Không nên tuyên bố “logout ngay lập tức” nếu resource server vẫn chấp nhận access token cũ mà không kiểm tra trạng thái.

### 3.3. Refresh token và token family

Refresh token thường có thời hạn dài hơn access token và có thể dùng để cấp access token mới. Nếu refresh token không bị thu hồi, người giữ token có thể tiếp tục tạo phiên truy cập sau khi người dùng đăng xuất.

Với refresh token rotation, mỗi lần sử dụng token có thể tạo token mới và làm token cũ mất hiệu lực. Logout cần thu hồi token hiện tại hoặc cả token family theo chính sách. Nếu phát hiện token đã bị sử dụng lại sau khi rotation, hệ thống có thể cần thu hồi toàn bộ family và yêu cầu xác thực lại.

### 3.4. Cookie và browser session

Cookie session thường chứa identifier hoặc credential. Khi logout, response nên xóa cookie bằng cùng tên, path và domain phù hợp với cookie đã tạo, đồng thời đặt thời hạn hết hiệu lực. Các thuộc tính Secure, HttpOnly và SameSite cần được cấu hình theo mô hình ứng dụng.

Xóa cookie ở client không thay thế việc vô hiệu hóa session phía server. Ngược lại, vô hiệu hóa session phía server nhưng không xóa cookie cũng có thể khiến trình duyệt tiếp tục gửi identifier không còn hợp lệ, gây lỗi hoặc tạo nhầm lẫn cho người dùng.

## 4. Thiết kế hợp đồng logout endpoint

Endpoint logout cần có hợp đồng rõ ràng về method, xác thực, phạm vi, dữ liệu đầu vào và kết quả.

Một ví dụ cho ứng dụng dùng cookie session:

~~~~http
POST /api/v1/session/logout HTTP/1.1
Host: app.example.test
Cookie: session_id=<session-cookie>
Origin: https://app.example.test
Content-Type: application/json

{}
~~~~

Ví dụ này minh họa yêu cầu logout cho phiên hiện tại. Server xác định phiên từ cookie đã xác thực; client không được tự gửi một session ID tùy ý trong body để chọn phiên của người khác.

Một hợp đồng API có thể mô tả:

| Thuộc tính | Nội dung cần xác định |
|---|---|
| Endpoint ID | Mã định danh ổn định trong inventory |
| Method/path | Ví dụ POST /api/v1/session/logout |
| Authentication | Cookie session, bearer token hoặc cơ chế khác |
| CSRF protection | Token CSRF, Origin/Referer validation hoặc cơ chế phù hợp |
| Scope | Phiên hiện tại, một thiết bị, tất cả phiên hoặc token family |
| Input | Thường tối thiểu; tránh nhận session ID tùy ý |
| Server action | Invalidate session, revoke refresh token, cập nhật trạng thái |
| Client action | Xóa cookie/token cục bộ và chuyển tới trạng thái chưa đăng nhập |
| Response | Status, cookie expiry, redirect hoặc nội dung xác nhận |
| Dependencies | Session store, token service, identity provider, audit service |
| Owner | Nhóm ứng dụng và nhóm danh tính chịu trách nhiệm |
| Evidence | API spec, cấu hình cookie, log và kết quả kiểm thử |

### Vì sao thường dùng POST?

Logout làm thay đổi trạng thái xác thực và có thể thu hồi credential. Dùng POST giúp thể hiện rõ đây là thao tác thay đổi trạng thái, tránh đặt hành động logout sau một URL GET có thể bị crawler, prefetch hoặc liên kết tự động gọi. GET được định nghĩa là safe; không nên dùng GET để thực hiện thay đổi trạng thái nghiệp vụ hoặc phiên.

POST không tự động chống CSRF. Với ứng dụng dùng cookie tự động gửi kèm request, cần có biện pháp CSRF phù hợp như synchronizer token, double-submit cookie được triển khai đúng, kiểm tra Origin/Referer theo thiết kế và SameSite cookie. Không dựa riêng vào việc endpoint dùng POST.

## 5. Xử lý logout phía máy chủ

Một luồng logout server-side thường gồm các bước:

1. Xác thực request bằng session hoặc token hiện tại.
2. Xác định danh tính và phiên từ credential đã xác minh.
3. Kiểm tra request có hợp lệ và được bảo vệ khỏi CSRF nếu cần.
4. Xác định phạm vi logout theo hợp đồng endpoint.
5. Vô hiệu hóa session hoặc thu hồi refresh token/token family tương ứng.
6. Phát sự kiện tới các thành phần liên quan nếu hệ thống cần đồng bộ trạng thái.
7. Ghi audit event với thông tin cần thiết, không ghi credential nguyên bản.
8. Gửi response xóa cookie hoặc xác nhận client cần xóa token cục bộ.

Các thao tác phải được thiết kế sao cho lỗi một thành phần không tạo ra trạng thái gây hiểu nhầm. Ví dụ, nếu server không thể thu hồi refresh token, không nên trả thông báo rằng mọi credential đã bị thu hồi. Có thể kết thúc local session, báo trạng thái phù hợp và tạo cảnh báo hoặc tác vụ xử lý phần còn lại.

### Vô hiệu hóa session

Với session store tập trung, đánh dấu session revoked hoặc xóa record theo cơ chế phù hợp. Nếu hệ thống dùng cache nhiều tầng, cần bảo đảm các node không tiếp tục chấp nhận session từ cache cũ sau khi logout.

Session ID nên được tạo lại sau đăng nhập hoặc thay đổi mức xác thực để giảm rủi ro session fixation. Khi logout, session cũ phải mất hiệu lực; không tái sử dụng cùng ID cho phiên đăng nhập sau.

### Thu hồi refresh token

Thu hồi token tại authorization server hoặc token store theo định danh đã xác minh. Nếu hỗ trợ refresh token rotation, cần xác định thu hồi token hiện tại hay toàn bộ token family. API revocation cần kiểm tra client và credential theo giao thức, tránh cho phép một client thu hồi token không thuộc quyền kiểm soát của nó.

### Access token còn hiệu lực

Nếu access token là JWT tự chứa, hệ thống cần nói rõ thời gian token còn có thể được chấp nhận sau logout. Với yêu cầu thu hồi nhanh, có thể dùng token ngắn hạn, denylist, token introspection hoặc trạng thái phiên được kiểm tra ở resource server. Cần đánh giá tác động tới khả năng sẵn sàng nếu dịch vụ kiểm tra trạng thái không hoạt động.

## 6. Xóa cookie và dữ liệu xác thực ở client

Sau khi server xử lý logout, client cần xóa credential cục bộ theo đúng cơ chế lưu trữ.

### Cookie

Response có thể gửi Set-Cookie với cùng tên và phạm vi cookie, đặt Max-Age bằng 0 hoặc Expires trong quá khứ. Cần khớp Path và Domain để trình duyệt xóa đúng cookie. Nếu cookie được tạo với nhiều path hoặc domain khác nhau, cần xử lý từng cookie tương ứng.

Các thuộc tính quan trọng:

- **Secure:** chỉ gửi cookie qua HTTPS.
- **HttpOnly:** ngăn JavaScript thông thường đọc cookie; không thay thế bảo vệ khỏi XSS.
- **SameSite:** kiểm soát cách cookie được gửi trong một số ngữ cảnh cross-site; cần lựa chọn phù hợp với luồng SSO và CSRF.
- **Path/Domain:** xác định phạm vi cookie và phải được xử lý nhất quán khi xóa.
- **Max-Age/Expires:** điều khiển thời hạn cookie; logout cần làm cookie hết hiệu lực ở trình duyệt.

Ví dụ response xóa cookie:

~~~~http
HTTP/1.1 204 No Content
Set-Cookie: session_id=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store
~~~~

Đây là ví dụ minh họa. Path, Domain và SameSite phải khớp với cấu hình cookie thực tế và luồng ứng dụng. Nếu cookie ban đầu có Domain cụ thể, response xóa cần xử lý đúng Domain đó.

### Token trong ứng dụng mobile hoặc SPA

Client cần xóa access token, refresh token và dữ liệu phiên khỏi nơi lưu trữ phù hợp. Với ứng dụng mobile, ưu tiên kho lưu trữ bảo mật của hệ điều hành và tránh ghi token vào log, clipboard hoặc file thông thường. Với SPA, tránh lưu credential dài hạn ở nơi JavaScript có thể đọc nếu kiến trúc có lựa chọn an toàn hơn.

Xóa token cục bộ không thu hồi bản sao token đã bị sao chép trước đó. Vì vậy, server-side revocation hoặc thời hạn ngắn vẫn cần được cân nhắc.

## 7. Logout trong hệ thống SSO và OpenID Connect

Trong môi trường SSO, một ứng dụng (relying party/client) có thể có phiên riêng trong khi identity provider vẫn giữ phiên đăng nhập chung. Logout tại ứng dụng có thể chỉ kết thúc phiên local; người dùng truy cập ứng dụng khác vẫn được đăng nhập qua identity provider.

OpenID Connect có cơ chế RP-Initiated Logout để ứng dụng yêu cầu OpenID Provider kết thúc phiên. Luồng này có thể dùng endpoint end-session được công bố trong discovery metadata, cùng tham số như id_token_hint, post_logout_redirect_uri và state tùy theo đặc tả và hỗ trợ của provider.

Các điểm cần kiểm tra:

- Chỉ dùng endpoint logout của provider được xác định qua metadata hoặc cấu hình đáng tin cậy.
- Kiểm tra post_logout_redirect_uri theo danh sách URI đã đăng ký; không cho redirect tùy ý.
- Dùng state để liên kết response với yêu cầu khởi tạo và giảm rủi ro request/response bị tráo.
- Không gửi hoặc ghi log ID token, access token hay refresh token ngoài nhu cầu giao thức.
- Xác định rõ local logout đã hoàn tất trước hay sau khi chuyển sang provider.
- Có hành vi dự phòng nếu provider không phản hồi hoặc phiên SSO vẫn tồn tại.
- Giải thích cho người dùng liệu logout chỉ áp dụng ứng dụng hiện tại hay cả phiên SSO.

Front-channel logout và back-channel logout là các cơ chế phối hợp logout giữa OpenID Provider và relying party trong một số triển khai. Front-channel thường dựa vào trình duyệt điều hướng hoặc tải tài nguyên logout; back-channel dùng thông điệp trực tiếp từ provider tới ứng dụng. Cả hai cần xác minh nguồn thông điệp, liên kết đúng phiên và xử lý idempotent để sự kiện lặp không gây lỗi.

Không nên giả định rằng logout khỏi một ứng dụng tự động kết thúc mọi phiên của mọi ứng dụng. Phạm vi thực tế phụ thuộc giao thức, provider, cấu hình client và việc các relying party có tham gia cơ chế logout liên kết hay không.

## 8. Logout CSRF và bảo vệ endpoint

Logout CSRF xảy ra khi một trang hoặc nguồn bên ngoài khiến trình duyệt của người dùng gửi yêu cầu logout tới ứng dụng mà người dùng không chủ động thực hiện. Tác động thường là làm gián đoạn phiên, gây khó chịu hoặc tạo điều kiện cho một số kịch bản lừa đảo và nhầm lẫn quy trình.

Với endpoint dùng cookie:

- Không thực hiện logout qua GET.
- Yêu cầu CSRF token hoặc cơ chế xác minh nguồn request phù hợp.
- Cấu hình SameSite cookie theo yêu cầu của ứng dụng và luồng SSO.
- Kiểm tra Origin/Referer khi phù hợp và xử lý trường hợp header vắng mặt theo chính sách rõ ràng.
- Không tin tham số user ID hoặc session ID do client tự gửi để xác định nạn nhân.
- Không dùng redirect sau logout tới URL tùy ý.

Với endpoint dùng bearer token trong Authorization header, trình duyệt thường không tự động gắn token như cookie; tuy nhiên vẫn cần kiểm tra CORS, nguồn client và nguy cơ token bị lộ qua XSS hoặc lưu trữ không an toàn. CORS không phải cơ chế xác thực và không thay thế kiểm tra quyền.

### Xác định phiên cần thu hồi

Endpoint “logout current session” nên suy ra phiên từ credential đã xác thực. Nếu cung cấp chức năng logout một thiết bị khác hoặc tất cả phiên, yêu cầu phải được xác thực và phân quyền bổ sung; server cần xác định tài khoản từ session hiện tại, kiểm tra quyền quản lý phiên và không tin danh sách session ID tùy ý từ client.

## 9. Redirect và response sau logout

Sau logout, ứng dụng có thể trả 204, 200 với trạng thái, redirect về trang đăng nhập hoặc chuyển tới identity provider. Cần tránh tạo open redirect hoặc làm lộ thông tin phiên.

Các nguyên tắc:

- Chỉ redirect tới URL nội bộ hoặc URI đã đăng ký/allowlist.
- Không đưa access token, refresh token, session ID hoặc thông tin nhạy cảm vào query string.
- Dùng state hoặc correlation ID nếu luồng giao thức yêu cầu.
- Đặt Cache-Control phù hợp, thường là no-store cho response liên quan phiên.
- Không trả session metadata hoặc thông tin của phiên khác.
- Response phải phản ánh đúng phạm vi đã hoàn tất; nếu chỉ local logout, nói rõ trạng thái đó.

Logout thường nên có tính idempotent ở mức kết quả: gọi lặp lại với cùng phiên đã vô hiệu hóa không làm phiên sống lại và không tạo tác động ngoài dự kiến. Request lặp có thể nhận 204 hoặc trạng thái tương đương theo hợp đồng, nhưng không nên tiết lộ liệu một session ID tùy ý có từng tồn tại hay không.

## 10. Logout trên hệ thống phân tán

Ứng dụng có thể chạy nhiều instance và dùng nhiều dịch vụ xác thực. Logout cần đồng bộ trạng thái trên những thành phần thực sự kiểm tra phiên hoặc token.

### Session store và cache

Nếu session được lưu trong Redis hoặc kho dùng chung, việc thu hồi cần có hiệu lực với mọi application node. Cache local có thể giữ session cũ; cần cơ chế invalidation, TTL ngắn hoặc xác minh trạng thái ở kho trung tâm để giới hạn khoảng thời gian tồn tại.

### Nhiều resource server

Access token có thể được chấp nhận ở nhiều API. Nếu một API biết token đã bị thu hồi nhưng API khác chỉ xác minh chữ ký, trạng thái logout sẽ không đồng nhất. Thiết kế cần xác định cách các resource server nhận biết token/session revoked và độ trễ đồng bộ tối đa có thể chấp nhận.

### Event-driven logout

Một sự kiện logout có thể được phát tới session service, token service, audit pipeline và các ứng dụng liên kết. Sự kiện cần có định danh phiên hoặc token family ở dạng an toàn, thời điểm, issuer và correlation ID. Consumer cần xử lý sự kiện lặp, đến trễ hoặc sai thứ tự.

### Lỗi một phần

Nếu local session đã bị vô hiệu hóa nhưng provider SSO không phản hồi, ứng dụng có thể vẫn kết thúc phiên local và thông báo rằng phiên SSO bên ngoài có thể còn tồn tại. Nếu token revocation thất bại, cần ghi nhận trạng thái, cảnh báo và hướng dẫn phù hợp; không khẳng định rằng credential đã bị thu hồi hoàn toàn.

## 11. Quản lý nhiều phiên và logout tất cả thiết bị

Người dùng thường cần xem và kết thúc phiên trên các thiết bị khác. Chức năng này đòi hỏi inventory phiên gắn với tài khoản và một endpoint quản lý phiên có quyền phù hợp.

Thông tin hiển thị có thể gồm:

- Tên thiết bị hoặc loại client ở mức đủ nhận diện.
- Thời điểm tạo phiên và lần hoạt động gần nhất.
- Vị trí gần đúng nếu chính sách và dữ liệu cho phép; tránh khẳng định vị trí chính xác khi chỉ suy ra từ IP.
- Ứng dụng hoặc client đã tạo phiên.
- Trạng thái phiên hiện tại.
- Phiên hiện tại được đánh dấu riêng để người dùng không nhầm lẫn.

Không nên hiển thị token, session ID, IP đầy đủ hoặc metadata nhạy cảm không cần thiết. Khi người dùng chọn kết thúc phiên khác, server phải kiểm tra tài khoản hiện tại có quyền quản lý phiên đó và thu hồi phiên ở phía máy chủ.

“Logout all sessions” có thể cần tăng mức xác thực (step-up), chẳng hạn yêu cầu xác thực lại hoặc MFA, vì thao tác này ảnh hưởng rộng tới tài khoản. Sau khi thực hiện, cần thu hồi refresh token/token family, vô hiệu hóa session server-side và cập nhật các dịch vụ liên quan theo chính sách.

## 12. Inventory cho logout endpoint

Ghi nhận logout như một endpoint bảo mật riêng trong API/session inventory:

| Trường | Nội dung cần lưu |
|---|---|
| Endpoint ID | Mã định danh endpoint logout |
| Application/client | Ứng dụng hoặc client sở hữu |
| Host/path/method | Hostname, path và HTTP method |
| Logout scope | Local, current session, device, all sessions hoặc federated |
| Authentication | Cookie session, bearer token hoặc cơ chế khác |
| CSRF control | Token, Origin validation, SameSite hoặc cơ chế áp dụng |
| Server-side action | Session invalidation, refresh token revocation, token family handling |
| Client-side action | Cookie/token clearing và điều hướng |
| Provider/dependency | Identity provider, session store, token service, event bus |
| Redirect policy | URI được phép và state/correlation handling |
| Failure behavior | Xử lý khi một thành phần logout không khả dụng |
| Logging | Audit event, correlation ID và dữ liệu được phép ghi |
| Owner | Nhóm ứng dụng, IAM/identity và vận hành |
| Evidence | API spec, cookie config, test record và timestamp |

Phân biệt endpoint logout ứng dụng với endpoint revocation của authorization server và endpoint end-session của identity provider. Chúng có mục đích, quyền và hợp đồng khác nhau, dù cùng xuất hiện trong một trải nghiệm đăng xuất.

## 13. Kiểm thử logout có kiểm soát

Kiểm thử nên dùng môi trường, tài khoản và phiên thử đã được cấp. Không thu thập hoặc sử dụng session/token của người khác. Không thử thu hồi phiên production hoặc phiên SSO của người dùng thật nếu chưa có phạm vi và phê duyệt rõ.

### Các bước xác minh

1. Đăng nhập bằng tài khoản thử và xác định session/token được tạo.
2. Ghi nhận cookie attributes, thời hạn token và cơ chế lưu session theo cấu hình.
3. Gọi logout endpoint theo hợp đồng đã công bố.
4. Xác minh response và cookie hết hiệu lực ở client.
5. Thử lại một request đọc vô hại bằng session cũ trong môi trường test; xác nhận server từ chối.
6. Với refresh token, xác minh token đã thu hồi không thể cấp access token mới.
7. Với access token tự chứa, xác minh hành vi theo thiết kế: denylist/introspection hoặc thời gian còn hiệu lực được công bố.
8. Nếu có SSO, kiểm tra local logout và provider logout riêng biệt.
9. Kiểm tra logout CSRF protection và redirect allowlist bằng các ca thử an toàn.
10. Kiểm tra log và sự kiện để bảo đảm không ghi credential nguyên bản.
11. Thử request logout lặp lại và xác nhận kết quả không khôi phục phiên.
12. Ghi lại phạm vi, thời điểm, bằng chứng và giới hạn của kết quả.

### Những trường hợp cần kiểm tra riêng

| Trường hợp | Kết quả mong đợi |
|---|---|
| Logout phiên hiện tại | Session server-side bị vô hiệu hóa; client xóa cookie/token |
| Dùng lại cookie session cũ | Server từ chối và không tạo phiên mới |
| Refresh token cũ sau logout | Authorization server từ chối theo chính sách thu hồi |
| Access token còn hiệu lực | Hành vi đúng với thiết kế; không tuyên bố thu hồi tức thì nếu resource server vẫn chấp nhận |
| Logout tất cả thiết bị | Các phiên trong phạm vi được thu hồi, phiên ngoài phạm vi không bị ảnh hưởng |
| Logout liên kết SSO | Local và provider session có trạng thái được mô tả chính xác |
| Request logout giả mạo | CSRF control từ chối hoặc giảm thiểu request ngoài ý muốn |
| Redirect không nằm trong allowlist | Bị từ chối hoặc chuyển tới đích mặc định an toàn |
| Gọi logout nhiều lần | Không khôi phục session và không tạo lỗi tiết lộ thông tin |
| Token revocation service lỗi | Trạng thái một phần được xử lý và báo cáo trung thực |

Không dùng response 200 hoặc 204 làm bằng chứng duy nhất rằng logout đã hoàn tất. Cần xác minh session store, token service và resource server có thực sự từ chối credential cũ hay không.

## 14. Lỗi thiết kế thường gặp và biện pháp giảm rủi ro

| Tình huống | Rủi ro | Biện pháp |
|---|---|---|
| Chỉ xóa cookie ở trình duyệt | Session ID bị sao chép vẫn hợp lệ phía server | Vô hiệu hóa session record và xóa cookie |
| Không thu hồi refresh token | Có thể tạo access token mới sau logout | Thu hồi refresh token hoặc token family |
| JWT access token vẫn được chấp nhận | Token sao chép còn hiệu lực tới khi hết hạn | Token ngắn hạn hoặc kiểm tra trạng thái thu hồi phù hợp |
| Logout qua GET | Crawler, prefetch hoặc nguồn ngoài có thể kích hoạt | Dùng POST và bảo vệ CSRF |
| Tin session ID trong request body | Caller có thể nhắm tới phiên của người khác | Xác định phiên từ credential đã xác thực và kiểm tra quyền |
| Xóa cookie sai Path/Domain | Trình duyệt vẫn gửi cookie cũ | Xóa bằng thuộc tính phạm vi phù hợp với cookie đã tạo |
| Redirect tới URL tùy ý | Open redirect hoặc lừa người dùng | Allowlist redirect URI và xác minh state |
| Local logout được mô tả là SSO logout | Người dùng tưởng mọi ứng dụng đã đăng xuất | Nêu rõ phạm vi và trạng thái từng lớp |
| Cache vẫn lưu response riêng tư | Dữ liệu có thể xuất hiện sau logout trên thiết bị dùng chung | Cache-Control phù hợp, xóa dữ liệu client và kiểm soát back-button |
| Không đồng bộ session trên nhiều node | Một node vẫn chấp nhận phiên cũ | Shared session store, invalidation hoặc TTL phù hợp |
| Không có audit event | Khó điều tra và xác nhận sự kiện logout | Ghi log có bảo vệ, không chứa token nguyên bản |
| Revocation lỗi nhưng response báo thành công toàn phần | Trạng thái credential bị hiểu sai | Báo trạng thái một phần, cảnh báo và xử lý bù |

## 15. Bảo vệ dữ liệu sau logout

Sau khi đăng xuất, trình duyệt có thể vẫn hiển thị trang đã tải trước đó khi người dùng nhấn Back. Điều này không nhất thiết có nghĩa session còn hợp lệ, nhưng có thể làm lộ thông tin trên thiết bị dùng chung.

Các biện pháp:

- Dùng Cache-Control phù hợp cho response chứa dữ liệu riêng tư, thường gồm no-store theo yêu cầu bảo mật.
- Không dựa vào JavaScript redirect để bảo vệ tài nguyên; server phải kiểm tra session trên mỗi request.
- Xóa dữ liệu nhạy cảm khỏi state và storage của client khi logout.
- Hạn chế lưu response riêng tư trong service worker hoặc cache ứng dụng nếu không có chính sách rõ.
- Khi người dùng quay lại trang cũ, server yêu cầu xác thực lại trước khi cung cấp dữ liệu mới.
- Không để API trả dữ liệu chỉ vì trang đã được mở trước đó.

Logout không xóa được ảnh chụp màn hình, bản tải xuống hoặc dữ liệu mà người dùng đã lưu trước đó. Cần phân biệt việc kết thúc quyền truy cập phiên với việc xóa dữ liệu đã được sao chép hợp lệ trước đó.

## 16. Theo dõi và vận hành logout

Các tín hiệu vận hành hữu ích:

- Số yêu cầu logout theo ứng dụng, client và phạm vi.
- Tỷ lệ logout thành công, thất bại và lỗi một phần.
- Số session hoặc refresh token được thu hồi.
- Độ trễ từ lúc logout tới khi resource server từ chối credential cũ.
- Số lỗi đồng bộ session store hoặc token revocation.
- Số redirect bị từ chối do không nằm trong allowlist.
- Số yêu cầu logout tất cả phiên và yêu cầu step-up authentication.
- Số sự kiện SSO logout thất bại hoặc callback không hợp lệ.
- Số lần credential cũ tiếp tục được sử dụng sau logout.

Audit log nên ghi identity ID, session reference đã được bảo vệ, phạm vi logout, client, thời điểm, kết quả và correlation ID. Không ghi cookie, bearer token, refresh token hoặc secret nguyên bản. Quyền đọc log cần được giới hạn và retention phù hợp.

Đặt cảnh báo cho lỗi revocation tăng đột biến, session cũ vẫn được chấp nhận, sự kiện logout SSO không hoàn tất hoặc một tài khoản thực hiện logout all sessions bất thường. Các tín hiệu này có thể cho thấy lỗi tích hợp, cấu hình sai hoặc hoạt động bảo mật cần điều tra.

## 17. Ví dụ áp dụng: logout cho ứng dụng web dùng SSO

Một cổng quản lý đơn hàng dùng cookie session nội bộ và OpenID Connect để đăng nhập qua identity provider. Người dùng có thể chọn “Đăng xuất khỏi cổng này” hoặc “Đăng xuất khỏi tất cả phiên”.

Nhóm thiết kế hai luồng:

| Luồng | Hành động | Kết quả cần xác minh |
|---|---|---|
| Logout cổng hiện tại | POST tới local logout; vô hiệu hóa session store; xóa cookie | Cookie bị xóa và session cũ không còn truy cập được |
| Logout SSO | Kết thúc local session, sau đó chuyển tới end-session endpoint đã đăng ký | Provider xử lý phiên SSO theo cấu hình và redirect trở lại URI hợp lệ |
| Logout tất cả phiên | Xác thực lại/step-up; thu hồi session và refresh token trong phạm vi tài khoản | Các phiên được liệt kê bị vô hiệu hóa trên mọi application node |

Trong kiểm thử, nhóm nhận thấy cookie đã được xóa nhưng một API node vẫn chấp nhận session cũ do cache local. Họ bổ sung cơ chế invalidation và giảm thời gian cache, sau đó kiểm tra lại trên nhiều node. Nhóm cũng xác minh refresh token đã thu hồi không thể cấp access token mới; access token JWT cũ vẫn được chấp nhận trong khoảng thời gian ngắn theo thiết kế hiện tại, nên giao diện không tuyên bố rằng mọi token bị vô hiệu hóa tức thì.

Cuối cùng, nhóm thêm CSRF protection cho local logout, allowlist cho post-logout redirect, audit event và cảnh báo khi revocation service lỗi. Inventory ghi rõ local logout và SSO logout là hai phạm vi khác nhau, kèm owner và bằng chứng kiểm tra.

## 18. Danh sách tự kiểm tra

Trước khi coi logout endpoint đã được quản lý, hãy kiểm tra:

1. Endpoint có mô tả rõ logout current session, device, all sessions hay federated logout không?
2. Request có xác thực và xác định phiên từ credential đã được xác minh không?
3. Logout có vô hiệu hóa session phía máy chủ thay vì chỉ xóa cookie ở client không?
4. Refresh token hoặc token family có được thu hồi theo chính sách không?
5. Hành vi access token còn hiệu lực sau logout có được mô tả trung thực không?
6. Cookie được xóa với đúng Path/Domain và thuộc tính bảo mật không?
7. Endpoint dùng method phù hợp và có bảo vệ CSRF khi dùng cookie không?
8. Session ID hoặc user ID do client gửi có bị tin cậy để chọn phiên cần thu hồi không?
9. Redirect sau logout có allowlist và cơ chế state phù hợp không?
10. Local logout và identity-provider logout có phạm vi rõ ràng không?
11. Session store, cache và resource server có đồng bộ trạng thái thu hồi không?
12. Response riêng tư và dữ liệu client có được xử lý phù hợp sau logout không?
13. Audit log có đủ thông tin nhưng không ghi token/cookie nguyên bản không?
14. Kiểm thử có xác minh credential cũ thực sự bị từ chối trên các node liên quan không?
15. Ngoại lệ hoặc lỗi một phần có owner, cảnh báo và quy trình xử lý không?

Nếu chưa thể trả lời, hãy ghi rõ loại session/token, endpoint, thành phần phụ thuộc và người chịu trách nhiệm xác minh. Một logout endpoint đáng tin cậy phải kết thúc đúng phạm vi phiên đã công bố, vô hiệu hóa credential theo thiết kế, xử lý nhất quán giữa client và server, đồng thời cung cấp bằng chứng để xác nhận quyền truy cập cũ không còn được chấp nhận.
