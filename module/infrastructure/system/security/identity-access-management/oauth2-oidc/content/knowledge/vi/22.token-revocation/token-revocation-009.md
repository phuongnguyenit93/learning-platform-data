# Phân biệt revoke token, logout và xóa phiên cục bộ

Trong OAuth 2.0 và OpenID Connect (OIDC), ba thao tác thường bị gọi chung là “đăng xuất” nhưng thực chất có phạm vi khác nhau:

- **Revoke token** yêu cầu authorization server vô hiệu hóa access token hoặc refresh token theo khả năng provider.
- **Logout tại OpenID Provider (OP)** kết thúc phiên đăng nhập SSO tại nhà cung cấp danh tính theo giao thức OIDC và chính sách của OP.
- **Xóa phiên cục bộ** kết thúc phiên của người dùng tại chính ứng dụng, xóa cookie/session hoặc credential mà ứng dụng đang lưu.

Ba thao tác này không tự động thay thế lẫn nhau. Xóa cookie của ứng dụng không thu hồi refresh token đã được cấp. Thu hồi refresh token không nhất thiết làm access token JWT đã phát hành mất hiệu lực ngay. Kết thúc phiên SSO tại OP cũng không tự động xóa dữ liệu phiên ở mọi ứng dụng đã đăng nhập. Một quy trình logout hoàn chỉnh cần xác định người dùng muốn kết thúc phiên ở phạm vi nào và phối hợp đúng các thành phần.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, việc phân biệt ba hành động giúp thiết kế logout rõ ràng, xử lý thiết bị mất, thu hồi consent và ngăn phiên còn hoạt động sau khi người dùng nghĩ rằng mình đã đăng xuất. Nội dung áp dụng cho web, SPA, mobile và service, không phụ thuộc Java, Spring hoặc Spring Security.

## Ba hành động có phạm vi khác nhau

| Hành động | Thành phần thực hiện chính | Đối tượng bị tác động | Điều không thể mặc định |
|---|---|---|---|
| Revoke token | Authorization server qua revocation endpoint hoặc API quản trị | Token cụ thể, token liên quan hoặc grant theo chính sách provider | Không thể mặc định mọi access token bị chặn ngay tại mọi API |
| Logout tại OP | OpenID Provider qua RP-Initiated Logout hoặc cơ chế logout được hỗ trợ | Phiên đăng nhập SSO của người dùng tại OP | Không thể mặc định mọi ứng dụng đã đăng nhập đều xóa session hoặc mọi token bị thu hồi |
| Xóa phiên cục bộ | Ứng dụng/client | Session cookie, session server-side, trạng thái đăng nhập và credential cục bộ của ứng dụng | Không thể mặc định phiên OP hoặc token đã sao chép ở nơi khác bị vô hiệu hóa |

Một ví dụ: người dùng đăng nhập vào calendar.example.test qua OP. Ứng dụng tạo session cookie riêng và backend giữ refresh token. Khi người dùng chọn “Đăng xuất khỏi ứng dụng này”, backend có thể hủy session, xóa cookie và gửi refresh token đến revocation endpoint. Nếu sản phẩm còn cung cấp “Đăng xuất khỏi tài khoản SSO”, ứng dụng có thể điều hướng trình duyệt đến end-session endpoint của OP. Hai lựa chọn có mục đích và tác động khác nhau.

## Revoke token: vô hiệu hóa credential tại authorization server

OAuth 2.0 định nghĩa token revocation tại RFC 7009. Client gửi token cần thu hồi đến revocation endpoint được công bố hoặc cấu hình tin cậy. Thông thường, request dùng HTTP POST qua TLS với tham số token và có thể kèm token_type_hint.

~~~http
POST /revoke HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

token=<refresh-token>&token_type_hint=refresh_token
~~~

Confidential client xác thực tại endpoint bằng phương thức đã đăng ký nếu provider yêu cầu. Public client không có shared secret đáng tin cậy; nó sử dụng cách nhận diện client theo quy tắc provider hỗ trợ. Không gửi token qua URL, query string, shell history hoặc log.

### Revoke refresh token

Thu hồi refresh token nhằm ngăn client dùng token đó để lấy access token mới. Provider có thể thu hồi token đơn lẻ, token family do rotation tạo ra, hoặc các token khác thuộc cùng grant. RFC 7009 cho phép authorization server thu hồi các token khác dựa trên cùng authorization grant; phạm vi cụ thể tùy triển khai.

Sau khi yêu cầu được xử lý, client phải ngừng dùng refresh token, xóa bản sao cục bộ và dừng các tác vụ nền phụ thuộc grant đó. Nếu token đã bị sao chép trước khi thu hồi, xóa bản sao của ứng dụng không làm bản sao của kẻ tấn công biến mất; trạng thái tại authorization server mới quyết định token còn được chấp nhận hay không.

### Revoke access token

Một số provider hỗ trợ thu hồi access token trực tiếp hoặc thu hồi các token liên quan khi grant bị thu hồi. Khả năng này cần được xác nhận trong tài liệu provider.

Tác động đến API phụ thuộc cách resource server xác minh access token:

- Với opaque token được kiểm tra bằng introspection, resource server có thể nhận active=false ở lần kiểm tra sau khi trạng thái thu hồi được cập nhật.
- Nếu introspection được cache, token có thể tiếp tục được chấp nhận cho đến khi cache hết hạn hoặc được invalidation.
- Với JWT tự chứa được xác minh cục bộ chỉ bằng chữ ký và claim thời gian, API có thể tiếp tục chấp nhận token đến exp nếu không có denylist, trạng thái grant hoặc cơ chế thu hồi khác.

Do đó, HTTP 200 từ revocation endpoint có nghĩa request thu hồi được xử lý theo giao thức; nó không tự chứng minh rằng mọi resource server đã ngừng chấp nhận token ngay lập tức. RFC 7009 cho phép phản hồi thành công cả khi token không hợp lệ hoặc đã bị thu hồi để tránh tiết lộ trạng thái token.

## Logout tại OpenID Provider: kết thúc phiên SSO

OIDC RP-Initiated Logout cho phép Relying Party (RP), tức ứng dụng OIDC, yêu cầu OP kết thúc phiên đăng nhập của người dùng. OP thường công bố end_session_endpoint trong OpenID Provider Configuration Metadata nếu hỗ trợ.

RP có thể điều hướng trình duyệt đến endpoint này. Một request thường chứa:

- **id_token_hint**: ID token trước đó được cấp cho RP, giúp OP nhận diện phiên hoặc người dùng liên quan. Đây là tham số được khuyến nghị trong RP-Initiated Logout khi có thể cung cấp.
- **post_logout_redirect_uri**: URI mà OP có thể chuyển trình duyệt về sau logout; URI phải được đăng ký và được OP chấp nhận.
- **state**: giá trị ngẫu nhiên để RP liên kết callback sau logout với giao dịch đang chờ.

Ví dụ minh họa:

~~~text
GET /logout?
    id_token_hint=<previous-id-token>&
    post_logout_redirect_uri=https%3A%2F%2Fapp.example.test%2Flogged-out&
    state=<random-state>
~~~

Đây là ví dụ cấu trúc, không phải endpoint chung cho mọi provider. RP phải lấy end_session_endpoint từ metadata tin cậy hoặc cấu hình đã xác minh, tuân thủ phương thức GET/POST mà OP hỗ trợ và kiểm tra post_logout_redirect_uri đã đăng ký. Không chuyển access token hoặc refresh token vào URL logout.

Logout tại OP nhằm kết thúc phiên SSO tại OP. Điều đó có thể khiến lần đăng nhập tiếp theo cần xác thực lại, nhưng không đồng nghĩa với việc OP đã thu hồi mọi access token, refresh token hoặc grant của RP. Việc thu hồi token cần được thực hiện riêng nếu ứng dụng muốn chấm dứt quyền truy cập API.

### Logout SSO có thể ảnh hưởng đến nhiều ứng dụng

Người dùng có thể đăng nhập một lần tại OP rồi truy cập nhiều RP. Khi một RP yêu cầu logout tại OP, OP xử lý phiên SSO theo chính sách của mình. Các RP khác có thể được thông báo qua Front-Channel Logout hoặc Back-Channel Logout nếu cả OP và RP hỗ trợ và đã cấu hình.

- **Front-Channel Logout** dùng trình duyệt để gửi thông báo logout đến các RP, thường qua iframe hoặc điều hướng. Cookie bên thứ ba, chính sách trình duyệt và trạng thái tab có thể ảnh hưởng độ tin cậy.
- **Back-Channel Logout** cho phép OP gửi Logout Token trực tiếp đến endpoint đã đăng ký của RP. RP xác minh Logout Token rồi kết thúc session tương ứng, thường dựa trên sid hoặc sub.

Các cơ chế này là thông báo kết thúc phiên ứng dụng. Chúng không tự thay thế revocation endpoint và không bảo đảm resource server từ chối mọi access token đã phát hành. RP phải xác minh Logout Token theo đặc tả, kiểm tra issuer, audience, sự kiện logout và các claim liên quan trước khi xóa session.

## Xóa phiên cục bộ: kết thúc đăng nhập tại ứng dụng

Mỗi ứng dụng có thể duy trì session riêng sau khi hoàn tất OAuth/OIDC. Với web có backend, trình duyệt thường giữ session cookie còn backend giữ session state và có thể giữ access/refresh token. Xóa phiên cục bộ có nghĩa ứng dụng hủy session state và làm cho cookie cũ không còn được chấp nhận.

Quy trình cơ bản:

1. Xác định session hiện tại từ cookie hoặc session identifier.
2. Hủy session server-side hoặc đánh dấu session không còn hợp lệ.
3. Xóa cookie bằng cookie có cùng tên, Path và Domain phù hợp; giữ các thuộc tính Secure, HttpOnly và SameSite theo thiết kế.
4. Xóa token cache hoặc credential cục bộ thuộc session đó theo chính sách.
5. Xóa trạng thái UI và điều hướng đến trang đã đăng xuất.
6. Nếu người dùng chọn logout SSO hoặc revoke token, thực hiện thêm các bước tương ứng.

Chỉ xóa cookie phía trình duyệt mà không vô hiệu hóa session server-side có thể khiến cookie bị sao chép vẫn dùng được. Ngược lại, chỉ xóa session server-side nhưng không xóa cookie làm trình duyệt tiếp tục gửi một cookie cũ, dù server đã từ chối nó. Cần xử lý cả hai phía.

Với ứng dụng dùng JWT như session credential, xóa token khỏi bộ nhớ hoặc cookie chỉ xóa bản sao của client. Nếu JWT vẫn còn hiệu lực và API xác minh độc lập, bản sao bị đánh cắp có thể vẫn dùng được. Khi cần chặn ngay, phải có cơ chế server-side như denylist, session version, introspection hoặc trạng thái thu hồi phù hợp.

## Phân biệt logout cục bộ và logout SSO

| Người dùng chọn | Hành động tối thiểu | Tác động |
|---|---|---|
| “Đăng xuất khỏi ứng dụng này” | Hủy session cục bộ, xóa cookie và credential cục bộ theo chính sách | Ứng dụng hiện tại không còn coi trình duyệt/thiết bị là đã đăng nhập |
| “Đăng xuất khỏi tài khoản SSO” | Hủy session cục bộ và khởi tạo RP-Initiated Logout tại OP nếu hỗ trợ | Phiên tại OP được yêu cầu kết thúc; có thể ảnh hưởng trải nghiệm SSO của các RP khác |
| “Ngắt kết nối ứng dụng” | Hủy session, revoke refresh token/grant theo khả năng provider, xóa credential và dữ liệu được quản lý theo chính sách | Ứng dụng mất quyền tiếp tục truy cập nền trong phạm vi provider đã thu hồi |
| “Đăng xuất mọi thiết bị” | Dùng chức năng quản trị/session management của OP hoặc ứng dụng, thu hồi grant/token liên quan và kết thúc session trên các thiết bị | Phạm vi phụ thuộc khả năng provider và cách ứng dụng theo dõi session |

Giao diện cần dùng nhãn chính xác. Nếu nút chỉ xóa session ứng dụng, không nên thông báo rằng mọi phiên SSO hoặc token đã bị thu hồi. Nếu OP không hỗ trợ global logout hoặc revoke theo grant, cần giải thích giới hạn thực tế.

## Thứ tự phối hợp trong một quy trình logout

Thứ tự phụ thuộc mục tiêu và kiến trúc, nhưng ứng dụng cần đảm bảo session cục bộ không tiếp tục được sử dụng trong lúc chờ OP. Một quy trình phổ biến khi người dùng yêu cầu logout SSO và ngắt quyền nền:

1. Đánh dấu session cục bộ đang kết thúc và chặn request nghiệp vụ mới.
2. Hủy session server-side và xóa cookie cục bộ.
3. Nếu cần chấm dứt quyền truy cập API, gọi revocation endpoint với refresh token hoặc token phù hợp theo capability provider.
4. Dừng tác vụ nền, xóa token khỏi cache/kho cục bộ và xử lý dữ liệu theo chính sách.
5. Nếu người dùng yêu cầu logout SSO, điều hướng trình duyệt đến end-session endpoint của OP với tham số hợp lệ.
6. Xác minh state ở callback sau logout nếu có redirect trở lại ứng dụng.
7. Hiển thị kết quả chính xác theo những gì đã thực hiện; không tuyên bố token đã bị chặn tức thời nếu resource server không có cơ chế xác nhận.

~~~mermaid
flowchart TD
    A[Người dùng chọn logout] --> B[Chặn request mới]
    B --> C[Hủy session cục bộ và xóa cookie]
    C --> D{Có yêu cầu revoke token?}
    D -- Có --> E[Gọi revocation endpoint]
    D -- Không --> F[Dừng tác vụ và xóa credential cục bộ]
    E --> F
    F --> G{Có yêu cầu logout SSO?}
    G -- Có --> H[Điều hướng đến OP end-session endpoint]
    G -- Không --> I[Hiển thị trạng thái logout]
    H --> I
~~~

Nếu ứng dụng phải điều hướng đến OP trước khi hoàn tất giao diện logout, vẫn nên vô hiệu hóa session cục bộ trước khi chuyển hướng. Nếu việc gọi revocation endpoint thất bại do mạng, ứng dụng cần ghi nhận trạng thái chưa xác nhận, tiếp tục giữ session cục bộ ở trạng thái đã kết thúc và cung cấp quy trình retry hoặc xử lý quản trị; không khôi phục session chỉ vì revoke thất bại.

## Khác biệt theo loại ứng dụng

| Loại ứng dụng | Xóa phiên cục bộ | Logout tại OP | Revoke token |
|---|---|---|---|
| Web có backend/BFF | Hủy session server-side, xóa cookie trình duyệt | Điều hướng browser đến end-session endpoint nếu người dùng chọn SSO logout | Backend gửi refresh/access token đến revocation endpoint theo chính sách |
| SPA | Xóa trạng thái ứng dụng, token trong bộ nhớ và dữ liệu session được quản lý | Mở luồng logout qua browser nếu OP hỗ trợ | Gọi qua backend an toàn nếu cần client authentication; tránh để secret trong SPA |
| Mobile | Xóa credential trong vùng lưu trữ bảo mật và session app | Có thể mở browser hệ thống để kết thúc phiên OP; browser SSO có thể vẫn được dùng bởi ứng dụng khác nếu OP không logout toàn cục | Gửi token đến endpoint qua TLS trước khi xóa bản sao nếu còn khả năng; xử lý offline/thiết bị mất |
| Service-to-service | Dừng job, xóa token cache và session workload nếu có | Thường không có phiên SSO người dùng; không áp dụng RP-Initiated Logout cho workload thuần | Thu hồi grant/token hoặc vô hiệu hóa workload credential theo chính sách |

Với SPA, việc xóa token khỏi JavaScript memory không xóa bản sao ở extension, log hoặc hệ thống đã bị xâm nhập. Với mobile, xóa token khỏi Keychain/Keystore ngăn ứng dụng tiếp tục dùng bản sao cục bộ nhưng không thu hồi token đã bị trích xuất trước đó. Với service, “logout” thường là dừng workload hoặc thu hồi danh tính/credential, không phải kết thúc phiên SSO của một người dùng.

## Bảo vệ endpoint logout và chống logout CSRF

Logout endpoint cũng cần được bảo vệ. Nếu ứng dụng thực hiện logout bằng GET không có kiểm soát, một trang bên ngoài có thể khiến trình duyệt người dùng gửi request và kết thúc phiên ngoài ý muốn (logout CSRF). Với thao tác logout cục bộ của ứng dụng web, nên dùng POST và biện pháp chống CSRF phù hợp với mô hình cookie/session.

Các nguyên tắc:

- Kiểm tra CSRF token hoặc cơ chế tương đương cho request logout thay đổi trạng thái.
- Không dùng GET tùy tiện để hủy session cục bộ.
- Xác thực state của giao dịch RP-Initiated Logout khi nhận callback.
- Chỉ cho phép post_logout_redirect_uri đã đăng ký; không dùng URL tùy ý để tránh open redirect.
- Không đưa access token hoặc refresh token vào URL logout.
- Không tin request logout từ Front-Channel/Back-Channel nếu chưa xác minh theo đặc tả tương ứng.
- Hạn chế thông tin trong phản hồi để tránh lộ session hoặc token state.

RP-Initiated Logout là một luồng điều hướng đến OP; nó không loại bỏ nhu cầu bảo vệ endpoint logout cục bộ của ứng dụng. Hai endpoint có mục tiêu và mô hình tin cậy riêng.

## Logout Token trong Back-Channel Logout

Khi OP hỗ trợ Back-Channel Logout, OP gửi Logout Token đến back-channel logout URI của RP. Logout Token là JWT đặc biệt theo OIDC Back-Channel Logout, không phải access token dùng gọi API và cũng không phải token revocation request.

RP cần xác minh chữ ký, issuer, audience, thời hạn và các claim/sự kiện bắt buộc của Logout Token. Sau đó, RP xác định session cần kết thúc qua sid hoặc subject theo đặc tả. RP phải xử lý logout token idempotently để cùng một thông báo gửi lại không gây lỗi hoặc xóa nhầm session khác.

Logout Token chỉ thông báo rằng một phiên/subject cần được logout ở RP. Nó không tự thu hồi refresh token hoặc làm access token mất hiệu lực tại mọi resource server. Nếu chính sách yêu cầu chặn API, RP hoặc hệ thống quản trị cần phối hợp thêm với authorization server và resource server.

## Những lỗi thường gặp

- Gọi xóa cookie là “revoke token” dù token vẫn còn hợp lệ tại authorization server.
- Gọi revocation endpoint nhưng không hủy session cục bộ, khiến người dùng vẫn truy cập ứng dụng bằng session cookie.
- Chuyển hướng đến OP logout và giả định refresh token hoặc access token đã bị thu hồi.
- Giả định thu hồi refresh token làm JWT access token đang lưu ở client lập tức bị API từ chối.
- Không phân biệt logout một RP với logout SSO có thể ảnh hưởng nhiều RP.
- Dùng ID token, access token hoặc refresh token lẫn lộn trong tham số logout.
- Không xác minh state hoặc cho phép redirect URI không đăng ký sau logout.
- Dùng GET không bảo vệ để hủy session cục bộ, tạo nguy cơ logout CSRF.
- Chỉ xóa cookie mà không vô hiệu hóa session server-side.
- Chỉ xóa session server-side mà không xóa cookie ở trình duyệt.
- Cho rằng Front-Channel/Back-Channel Logout thay thế revocation.
- Báo “đã đăng xuất khỏi mọi thiết bị” khi provider chỉ hỗ trợ logout phiên hiện tại.
- Không có phương án xử lý khi thiết bị offline và không thể gửi revocation request.

## Ví dụ: người dùng mất điện thoại

Một người dùng báo mất điện thoại đã đăng nhập vào ứng dụng mobile:

1. Người dùng hoặc quản trị viên mở trang quản lý thiết bị từ một thiết bị khác.
2. Hệ thống xác định session/grant gắn với thiết bị bị mất theo sid, subject, client hoặc định danh thiết bị đã đăng ký.
3. Ứng dụng đánh dấu session thiết bị bị mất là không còn hợp lệ và dừng các request mới nếu có thể.
4. Backend yêu cầu OP thu hồi refresh token/grant tương ứng theo khả năng provider.
5. Resource server nhận trạng thái thu hồi qua introspection, denylist, sự kiện hoặc cơ chế quản trị; nếu chỉ xác minh JWT cục bộ, access token cũ có thể còn hiệu lực đến exp.
6. Phiên SSO của OP được kết thúc nếu người dùng yêu cầu và provider hỗ trợ thao tác tương ứng.
7. Khi điện thoại kết nối lại, ứng dụng xóa credential cục bộ và không cho phép session cũ khôi phục.
8. Audit ghi nhận thiết bị, actor, thời điểm và phạm vi thao tác mà không lưu token.

Ví dụ này cho thấy xóa session, revoke token và logout OP giải quyết các lớp khác nhau. Đối với thiết bị mất, cần ưu tiên vô hiệu hóa quyền ở phía server vì không thể dựa vào việc người dùng tự xóa token trên thiết bị đã mất.

## Checklist thiết kế

- [ ] Phân biệt rõ logout cục bộ, OP logout, revoke token và disconnect consent trong UX/API.
- [ ] Hủy session server-side và xóa cookie với thuộc tính phù hợp.
- [ ] Chặn request mới ngay khi session được đánh dấu kết thúc.
- [ ] Dùng revocation endpoint được provider công bố khi cần thu hồi token.
- [ ] Xác định refresh token, access token và token family nào bị ảnh hưởng.
- [ ] Xác minh resource server có introspection, denylist, sự kiện hoặc cơ chế trạng thái để chặn access token đã thu hồi.
- [ ] Dùng end_session_endpoint và RP-Initiated Logout khi cần kết thúc phiên OP.
- [ ] Kiểm tra id_token_hint, post_logout_redirect_uri và state theo đặc tả.
- [ ] Cấu hình Front-Channel/Back-Channel Logout nếu cần đồng bộ session giữa nhiều RP.
- [ ] Xác minh Logout Token trước khi kết thúc session nhận được thông báo.
- [ ] Bảo vệ logout endpoint khỏi CSRF và open redirect.
- [ ] Có hành vi rõ ràng khi thiết bị offline hoặc revocation endpoint tạm thời không khả dụng.
- [ ] Không tuyên bố logout toàn cục hoặc revoke tức thời vượt quá capability provider.
- [ ] Ghi audit không chứa token, secret hoặc dữ liệu nhạy cảm không cần thiết.

## Tự kiểm tra

1. Revoke token, logout tại OP và xóa phiên cục bộ khác nhau ở thành phần nào và đối tượng nào?
2. Vì sao xóa cookie không làm refresh token đã cấp mất hiệu lực?
3. Vì sao thu hồi refresh token không bảo đảm JWT access token lập tức bị từ chối?
4. end_session_endpoint, id_token_hint, post_logout_redirect_uri và state có vai trò gì trong RP-Initiated Logout?
5. Front-Channel Logout và Back-Channel Logout thông báo kết thúc session cho RP như thế nào?
6. Vì sao logout cục bộ bằng GET có thể tạo logout CSRF?
7. Khi thiết bị bị mất, vì sao phải ưu tiên thu hồi ở phía server thay vì chỉ xóa token trên thiết bị?
8. Service-to-service thuần workload cần xử lý logout và revoke credential như thế nào khi không có phiên SSO người dùng?

Người học nắm vững bài này khi có thể chọn đúng thao tác theo mục tiêu, mô tả giới hạn của từng thao tác, phối hợp client–OP–resource server và truyền đạt chính xác cho người dùng điều gì đã được kết thúc hoặc thu hồi.
