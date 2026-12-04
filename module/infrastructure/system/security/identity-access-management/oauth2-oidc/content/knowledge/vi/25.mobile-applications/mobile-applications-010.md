# Đăng xuất, xóa dữ liệu và đổi tài khoản

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, ứng dụng di động thường giữ trạng thái đăng nhập qua nhiều lần mở app, lưu token trong vùng lưu trữ được bảo vệ và duy trì dữ liệu ngoại tuyến để cải thiện trải nghiệm. Vì vậy, thao tác đăng xuất cần xử lý đồng thời phiên cục bộ, token, cache, dữ liệu người dùng và các tác vụ nền. Nếu chỉ đưa người dùng về màn hình đăng nhập mà vẫn giữ token hoặc dữ liệu cũ, người tiếp theo dùng thiết bị có thể tiếp tục truy cập tài khoản trước.

Cần phân biệt ba hành động: **local logout** kết thúc phiên trong ứng dụng; **OP logout** yêu cầu OpenID Provider kết thúc phiên SSO của người dùng; **token revocation** yêu cầu authorization server vô hiệu hóa token hoặc grant theo khả năng của provider. Chúng có phạm vi khác nhau và không tự động thay thế nhau. Đổi tài khoản còn cần cô lập dữ liệu, request và tác vụ của tài khoản cũ trước khi bắt đầu phiên mới.

OAuth 2.0 là framework ủy quyền; OpenID Connect bổ sung xác thực danh tính. Ứng dụng native thường dùng Authorization Code Flow với PKCE qua trình duyệt hệ thống. Access token được dùng gọi API, ID token cung cấp thông tin xác thực cho OIDC client và refresh token xin access token mới. Bài học áp dụng chung cho ứng dụng mobile và dịch vụ liên quan, không phụ thuộc Java, Spring hay Spring Security.

## 1. Ba phạm vi cần xử lý khi đăng xuất

Đăng xuất có thể ảnh hưởng đến nhiều thành phần:

| Phạm vi | Chủ thể quản lý | Kết quả |
|---|---|---|
| Phiên cục bộ (RP session) | Ứng dụng mobile và backend của ứng dụng | App ngừng coi người dùng là đang đăng nhập |
| Phiên tại OP | OpenID Provider | Phiên SSO tại nhà cung cấp danh tính được kết thúc nếu provider hỗ trợ |
| Token/grant | Authorization server | Token hoặc grant bị thu hồi theo chính sách và endpoint hỗ trợ |
| Dữ liệu trên thiết bị | Ứng dụng và hệ điều hành | Cache, file ngoại tuyến, dữ liệu tài khoản và credential cục bộ được dọn |
| Phiên ở dịch vụ khác | Từng relying party/service | Chỉ kết thúc khi có cơ chế phối hợp riêng |

Local logout không nhất thiết kết thúc phiên SSO tại OP. OP logout không bảo đảm mọi ứng dụng đã nhận logout event và vô hiệu hóa RP session ngay lập tức. Xóa token khỏi thiết bị cũng không làm mất bản sao token đã bị sao chép trước đó. Thiết kế cần nói rõ cho người dùng thao tác nào đang được thực hiện.

## 2. Local logout trên ứng dụng mobile

Local logout là bước bắt buộc ngay cả khi provider không hỗ trợ OP logout hoặc token revocation. App cần kết thúc trạng thái đăng nhập cục bộ, ngăn request mới dùng credential cũ và dọn dữ liệu gắn với tài khoản.

Một trình tự thường dùng:

1. Chuyển trạng thái app sang logging_out để chặn thao tác cần xác thực.
2. Tạm dừng hoặc hủy request, tác vụ nền và luồng đồng bộ của tài khoản hiện tại.
3. Thử thu hồi refresh token hoặc grant nếu có kết nối và policy yêu cầu.
4. Xóa access token, refresh token, ID token và credential liên quan khỏi bộ nhớ/kho lưu trữ cục bộ.
5. Xóa cache API, dữ liệu ngoại tuyến, file tạm và dữ liệu nhạy cảm thuộc tài khoản.
6. Hủy hoặc thay thế push notification registration gắn với tài khoản nếu backend yêu cầu.
7. Xóa trạng thái phiên cục bộ và điều hướng về màn hình chưa đăng nhập.
8. Ghi audit event an toàn, không ghi token.

Nếu ứng dụng có nhiều tài khoản, chỉ xóa dữ liệu thuộc tài khoản đang đăng xuất; không xóa nhầm dữ liệu của các tài khoản còn hoạt động.

## 3. Phân biệt local logout, OP logout và revocation

| Hành động | Điều gì được kết thúc? | Điều gì có thể vẫn còn? |
|---|---|---|
| Local logout | Trạng thái và credential cục bộ của app | OP session, grant/token ở server và phiên app khác |
| RP-Initiated Logout | App yêu cầu OP kết thúc phiên theo OIDC logout endpoint | Phiên ở RP khác có thể chưa nhận thông báo |
| Token revocation | Token/grant được authorization server xử lý thu hồi | JWT access token có thể vẫn được API chấp nhận đến exp nếu API không kiểm tra revocation |
| Logout all sessions | Các phiên phía server trong phạm vi tài khoản theo tính năng provider/app | Phiên ở hệ thống không tham gia cơ chế này |

Giao diện nên phân biệt “Đăng xuất khỏi ứng dụng này”, “Đăng xuất khỏi tài khoản tại nhà cung cấp” và “Đăng xuất khỏi tất cả thiết bị” nếu sản phẩm có các chức năng đó. Không tuyên bố đã đăng xuất khỏi mọi ứng dụng khi chỉ xóa phiên cục bộ.

## 4. Vòng đời trạng thái logout

Ứng dụng nên biểu diễn logout như một quy trình có trạng thái, tránh để màn hình chuyển sang đăng nhập trong khi request cũ vẫn ghi dữ liệu vào cache.

~~~text
authenticated
    |
    | user selects sign out
    v
logging_out
    |
    +--> stop new authenticated requests
    +--> cancel/finish in-flight work
    +--> attempt server-side revoke/logout if possible
    +--> clear local credentials and account data
    |
    v
signed_out
    |
    | user starts sign-in
    v
authenticating
    |
    +--> Authorization Code + PKCE
    |
    v
authenticated (new account/session)
~~~

Nếu server-side revoke thất bại do mạng, app vẫn có thể hoàn tất local logout để bảo vệ thiết bị. Tuy nhiên, UI và audit cần phân biệt local cleanup thành công với token revocation đã được server xác nhận. Không hiển thị trạng thái “đã thu hồi token” nếu app chưa nhận được xác nhận phù hợp.

## 5. Lưu token an toàn trước khi cần xóa

Logout chỉ hiệu quả khi ứng dụng biết credential đang được lưu ở đâu. Native app cần lưu refresh token và các credential dài hạn trong vùng lưu trữ được bảo vệ bởi hệ điều hành; tránh lưu token thô trong file cấu hình, database không mã hóa, log hoặc backup không kiểm soát.

Các nguyên tắc:

- Ưu tiên OS-provided secure storage và cơ chế bảo vệ khóa của thiết bị.
- Trên Apple platforms, Keychain là kho credential thường dùng; có thể áp dụng accessibility class phù hợp.
- Trên Android, dùng Android Keystore để bảo vệ khóa mã hóa; dữ liệu token được mã hóa trước khi lưu vào vùng app-private.
- Hạn chế token tồn tại trong bộ nhớ lâu hơn cần thiết.
- Không ghi token vào clipboard, notification, analytics hoặc crash report.
- Loại token và secret khỏi backup/snapshot nếu threat model yêu cầu.
- Tách khóa và dữ liệu theo account/device context khi ứng dụng hỗ trợ nhiều tài khoản.

Tên nền tảng hoặc secure storage không tự bảo đảm an toàn. Cần chọn cấu hình bảo vệ phù hợp, kiểm soát quyền truy cập, xử lý thiết bị root/jailbreak theo threat model và có kế hoạch khi thiết bị bị mất.

## 6. Xóa access token, ID token và refresh token

Các token có vai trò khác nhau, nhưng đều là dữ liệu nhạy cảm cần được xử lý khi logout:

| Credential | Mục đích | Xử lý khi local logout |
|---|---|---|
| Access token | Gọi resource server | Xóa khỏi memory/cache và secure storage |
| ID token | Thông tin xác thực cho OIDC client | Xóa sau khi không còn cần cho logout flow |
| Refresh token | Xin access token mới | Thử revoke theo policy, sau đó xóa bản cục bộ |
| Client private key/device key | Chứng minh sở hữu khóa nếu có | Xóa hoặc giữ tùy vòng đời thiết bị và account binding |
| Session metadata | Liên kết account, issuer, expiry, device | Xóa hoặc chuyển sang trạng thái signed_out |

Không gửi ID token đến API thay access token. Không gửi refresh token đến resource server. Nếu RP-Initiated Logout cần id_token_hint, app chỉ giữ ID token đủ lâu để tạo logout request theo policy rồi xóa sau khi hoàn tất hoặc hết thời hạn phù hợp.

## 7. Token revocation tại authorization server

OAuth Token Revocation theo RFC 7009 cho phép client yêu cầu authorization server thu hồi token. Provider có thể hỗ trợ revocation endpoint trong metadata hoặc tài liệu triển khai.

Ví dụ minh họa:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

token=REFRESH_TOKEN_VALUE&
token_type_hint=refresh_token&
client_id=mobile-client
~~~

Native app là public client nên không được nhúng client_secret tĩnh vào binary. Request revocation cần tuân theo phương thức xác thực client đã đăng ký; public client có thể gửi client_id theo cấu hình provider.

Một response thành công từ endpoint revocation không nhất thiết cho biết token trước đó còn active hay đã bị thu hồi. Theo RFC 7009, endpoint thường trả response thành công để tránh tiết lộ trạng thái token. App cần hiểu semantics của provider và không suy diễn quá mức từ response.

## 8. Vì sao xóa token cục bộ chưa đủ?

Nếu access token đã bị sao chép sang thiết bị khác hoặc log, xóa bản đang lưu trong app chỉ loại bỏ bản sao tại thiết bị hiện tại. Token bị đánh cắp có thể tiếp tục được dùng đến khi hết hạn hoặc bị resource server từ chối vì trạng thái thu hồi.

Với refresh token, rủi ro lớn hơn do token có thể dùng để xin access token mới. Cần:

- Dùng refresh token rotation nếu authorization server hỗ trợ.
- Phát hiện reuse của refresh token cũ theo policy provider.
- Thu hồi token family/grant khi phát hiện compromise.
- Giới hạn thời hạn và scope của token.
- Có remote sign-out/revoke cho thiết bị mất.
- Thiết kế resource server kiểm tra introspection/revocation khi rủi ro yêu cầu.

JWT access token tự chứa có thể vẫn được chấp nhận đến exp nếu API chỉ xác minh chữ ký và claim mà không kiểm tra trạng thái thu hồi. Vì vậy, local logout, revocation endpoint, token lifetime và enforcement tại resource server cần được xem là các lớp riêng.

## 9. RP-Initiated Logout với OpenID Provider

OpenID Connect RP-Initiated Logout cho phép ứng dụng yêu cầu OP kết thúc phiên đăng nhập. App cần dùng end_session_endpoint từ metadata tin cậy của OP hoặc cấu hình đã xác minh, không tự ghép URL từ dữ liệu không tin cậy.

Các tham số có thể gồm:

- id_token_hint: ID token đã phát hành cho RP, nếu provider yêu cầu hoặc hỗ trợ.
- post_logout_redirect_uri: URI đã đăng ký trước với OP.
- state: giá trị ngẫu nhiên để liên kết response quay lại với logout transaction.
- client_id: có thể được dùng theo profile/provider khi không có id_token_hint hoặc theo cấu hình.

App native thường mở endpoint logout bằng system browser hoặc external user-agent theo khả năng nền tảng. Không nên dùng WebView nhúng để thu thập thông tin đăng nhập hoặc tự thao tác cookie OP.

Sau khi OP kết thúc phiên, browser có thể điều hướng về URI đã đăng ký. App cần kiểm tra state và chỉ chấp nhận callback đúng transaction. Không nhận post-logout redirect URL tùy ý từ deep link hoặc input của người dùng.

## 10. Local logout có thể không logout OP

Nếu app chỉ xóa token và trạng thái cục bộ, cookie SSO trong system browser có thể vẫn còn. Khi người dùng đăng nhập lại, OP có thể nhận ra browser session và cấp authorization response mà không yêu cầu nhập lại mật khẩu, nếu policy cho phép.

Điều này không có nghĩa local logout thất bại: app đã kết thúc phiên của chính nó. Nhưng nếu mục tiêu là chọn tài khoản khác hoặc kết thúc SSO, cần thêm account selection hoặc OP logout theo cơ chế hỗ trợ.

Không xóa toàn bộ cookie của system browser để cố ép OP logout. Browser có thể được nhiều ứng dụng dùng chung; xóa cookie toàn cục ảnh hưởng ứng dụng khác và không phải cơ chế logout OIDC chuẩn. Hãy dùng logout endpoint của OP nếu cần kết thúc phiên tại OP.

## 11. Đổi tài khoản trên cùng thiết bị

Account switching là quá trình kết thúc hoặc tạm khóa ngữ cảnh tài khoản hiện tại, sau đó xác thực một tài khoản khác. Không chỉ thay tên hiển thị hoặc ghi đè user ID trong bộ nhớ.

Một trình tự an toàn:

1. Đánh dấu account hiện tại là switching và chặn thao tác nhạy cảm.
2. Hủy request và job đang chạy dưới account cũ.
3. Thực hiện local logout cho account cũ hoặc giữ phiên nếu sản phẩm hỗ trợ nhiều account đồng thời một cách an toàn.
4. Xóa cache/dữ liệu nhạy cảm của account cũ khỏi vùng dùng chung.
5. Tách secure storage, database, file và cache theo account ID.
6. Khởi tạo Authorization Code + PKCE mới qua system browser.
7. Yêu cầu account selection nếu người dùng cần chọn danh tính khác.
8. Xác minh issuer/subject, ánh xạ account nội bộ và tạo account context mới.
9. Chỉ tải dữ liệu account mới sau khi context mới được thiết lập.

Nếu app chỉ hỗ trợ một account, nên hoàn tất cleanup trước khi ghi credential mới. Nếu hỗ trợ nhiều account, mỗi account cần namespace và quyền truy cập dữ liệu riêng; UI phải cho người dùng biết account nào đang active.

## 12. Yêu cầu OP chọn tài khoản khác

OIDC định nghĩa prompt có thể dùng để điều khiển tương tác tại OP. Khi provider hỗ trợ, prompt=select_account yêu cầu OP cho người dùng chọn tài khoản. prompt=login yêu cầu xác thực lại; chúng có mục đích khác nhau.

- Dùng select_account khi người dùng muốn chọn một danh tính khác.
- Dùng login khi policy yêu cầu xác thực lại.
- Dùng max_age khi client cần giới hạn độ mới của lần xác thực và sau đó kiểm tra auth_time.
- Không dùng prompt=none khi cần người dùng tương tác để chọn tài khoản; yêu cầu có thể thất bại nếu OP cần giao diện.

Hành vi cụ thể còn phụ thuộc provider và browser session. App cần xử lý trường hợp OP không hỗ trợ hoặc trả lỗi tương tác, không giả định tham số luôn tạo ra account picker.

## 13. Cô lập dữ liệu giữa các tài khoản

Ứng dụng hỗ trợ nhiều tài khoản phải tránh việc dữ liệu của account A xuất hiện trong account B. Việc cô lập cần áp dụng cho mọi loại dữ liệu:

- API response cache.
- Database và record ngoại tuyến.
- File tải xuống, ảnh đại diện, thumbnail và tài liệu.
- Search index và recent items.
- Draft, form state và nội dung clipboard nội bộ.
- Push notification registration và notification inbox.
- Background upload/download queue.
- Analytics context và crash metadata.
- File tạm hoặc export đã tạo.

Cache key nên bao gồm account/tenant context hoặc nằm trong vùng lưu trữ riêng. Không chỉ dùng endpoint làm cache key. Khi đổi account, app phải hủy hoặc cô lập request đang bay để response của account cũ không ghi đè dữ liệu của account mới.

## 14. Request nền, hàng đợi offline và race condition

Một request có thể bắt đầu trước logout nhưng trả response sau khi account mới đã đăng nhập. Nếu app không gắn request với session generation/account context, response cũ có thể đi vào cache của account mới.

Biện pháp:

- Gắn mỗi request/job với account ID và session generation tại thời điểm tạo.
- Khi logout hoặc switch, tăng generation hoặc vô hiệu hóa context cũ.
- Hủy request có thể hủy và bỏ response đến muộn từ context cũ.
- Không chạy queue offline của account A bằng token account B.
- Tách queue theo account; cho người dùng biết thao tác chưa đồng bộ sẽ bị hủy hay giữ lại.
- Kiểm tra lại authorization tại server khi job thực sự chạy.
- Không để notification hoặc deep link của account cũ mở màn hình dưới account mới.

Với thao tác ghi dữ liệu, cần idempotency và xử lý trạng thái đồng bộ để tránh gửi lặp khi app đăng xuất giữa chừng. Không tự động chuyển một hành động đang chờ từ account cũ sang account mới.

## 15. Xóa cache, file và dữ liệu ngoại tuyến

Local logout hoặc account switch nên dọn dữ liệu theo một inventory rõ ràng. Không chỉ xóa access token mà quên database, file và ảnh đã tải xuống.

Có thể phân loại:

| Loại dữ liệu | Hành động thường cần |
|---|---|
| Token và credential | Xóa khỏi memory và secure storage; revoke theo policy |
| API cache | Xóa theo account hoặc namespace |
| Database ngoại tuyến | Xóa, khóa hoặc mã hóa theo account |
| File tải xuống | Xóa file thuộc account nếu người dùng chọn clear data |
| Thumbnail/image cache | Xóa theo account hoặc cache key |
| Search/recent history | Xóa hoặc giữ theo lựa chọn rõ ràng |
| Draft chưa đồng bộ | Hỏi người dùng hoặc áp dụng policy đã công bố |
| Notification inbox | Xóa hoặc chuyển account context đúng |
| App logs/analytics | Không chứa token; xóa dữ liệu cá nhân theo retention policy |

Một số dữ liệu được hệ điều hành, backup hoặc file provider quản lý. App cần biết phạm vi dữ liệu mình kiểm soát và không tuyên bố đã xóa mọi bản sao nếu còn backup hoặc bản sao server-side.

## 16. “Xóa dữ liệu ứng dụng” khác “xóa tài khoản”

Các hành động có ý nghĩa khác nhau:

- **Clear local data:** xóa dữ liệu được lưu trên thiết bị của ứng dụng.
- **Sign out:** kết thúc phiên ứng dụng và xử lý credential theo policy.
- **Unlink device:** gỡ liên kết thiết bị khỏi tài khoản hoặc tenant.
- **Delete account:** yêu cầu xóa tài khoản và dữ liệu phía server theo quy trình của dịch vụ.
- **Revoke access:** thu hồi grant/token hoặc quyền của client.

Nút “Xóa dữ liệu” cần nói rõ phạm vi: chỉ trên thiết bị hay cả dữ liệu tài khoản trên server. Không dùng thao tác clear local data để ngụ ý tài khoản đã bị xóa. Nếu hỗ trợ account deletion, cần quy trình xác minh người yêu cầu, thông báo hậu quả, thời gian xử lý và ngoại lệ lưu trữ theo policy.

## 17. Push notification và thiết bị đã đăng ký

Push token của hệ điều hành thường gắn với app installation hoặc thiết bị, nhưng backend có thể ánh xạ nó với một user/account. Khi logout hoặc đổi tài khoản, app cần cập nhật ánh xạ này.

- Gỡ liên kết push token khỏi account cũ nếu policy yêu cầu.
- Đăng ký lại hoặc cập nhật account context sau khi đăng nhập account mới.
- Không gửi nội dung nhạy cảm trong notification preview nếu thiết bị có thể được người khác nhìn thấy.
- Xóa notification cục bộ của account cũ theo policy.
- Kiểm tra deep link và notification action có yêu cầu account đúng trước khi mở nội dung.
- Tránh race giữa thao tác logout và push registration refresh.

Không nhất thiết phải xóa token push ở hệ điều hành khi logout nếu token đại diện cho app installation; điều quan trọng là backend không còn định tuyến notification của account cũ đến context không phù hợp.

## 18. Logout khi thiết bị ngoại tuyến

Nếu thiết bị không có mạng, app vẫn phải có khả năng kết thúc local session ngay. App có thể không gọi được revocation endpoint hoặc OP logout endpoint; vì vậy token/grant phía server có thể vẫn tồn tại.

Hành vi phù hợp:

1. Chặn ngay các thao tác cần credential trong app.
2. Xóa local credential và dữ liệu theo policy.
3. Ghi nhận rằng server-side revocation chưa được xác nhận.
4. Khi có mạng, chỉ thực hiện tác vụ thu hồi còn khả thi nếu app vẫn có credential được giữ an toàn và policy cho phép.
5. Nếu credential đã bị xóa hoàn toàn, dựa vào token lifetime, server-side session management hoặc remote revoke từ thiết bị/quản trị viên khác.
6. Không báo người dùng rằng token đã bị thu hồi khi chưa có xác nhận.

Một lựa chọn thiết kế là lưu một revocation task được bảo vệ trong thời gian ngắn để gửi khi có mạng, nhưng cần cân nhắc rằng task này phải giữ credential đủ để thu hồi. Nếu không có nhu cầu như vậy, xóa credential ngay và dựa vào access-token expiry cùng cơ chế remote revoke. Quyết định cần được ghi rõ trong security design.

## 19. Thiết bị mất, bị bán hoặc chuyển cho người khác

Khi thiết bị mất hoặc được chuyển giao, người dùng/quản trị viên cần có cách thu hồi phiên từ một thiết bị khác hoặc cổng quản trị.

Các bước xử lý có thể gồm:

- Xác định device record và account liên quan.
- Kết thúc phiên RP phía server.
- Thu hồi refresh token/grant hoặc token family nếu provider hỗ trợ.
- Đánh dấu thiết bị revoked để app/backend không chấp nhận hoạt động mới.
- Đổi credential hoặc key nếu có nguy cơ lộ.
- Xóa dữ liệu từ xa nếu nền tảng quản lý thiết bị hỗ trợ và policy cho phép.
- Rà soát audit log và request bất thường.
- Yêu cầu đăng nhập lại trên các thiết bị còn lại nếu rủi ro ảnh hưởng toàn tài khoản.

Remote wipe không phải lúc nào cũng thành công, đặc biệt khi thiết bị ngoại tuyến. Thu hồi phía server và giới hạn token lifetime vẫn cần thiết. Không phụ thuộc duy nhất vào thao tác xóa dữ liệu từ xa.

## 20. Bảo vệ dữ liệu và credential trong quá trình logout

Logout là thời điểm dễ phát sinh lỗi do nhiều thành phần cùng thay đổi trạng thái. Cần tránh:

- Ghi token vào log khi debug logout.
- Đưa id_token_hint hoặc token vào URL log không được redaction.
- Xóa credential trước khi tạo request revocation cần dùng token đó.
- Giữ token trong memory của background worker sau khi UI đã logout.
- Dùng account context mới để hoàn thành request của account cũ.
- Xóa dữ liệu của account khác khi chuyển đổi.
- Tin rằng xóa app database đồng nghĩa secure erase mọi bản sao vật lý.
- Giữ notification hoặc widget cache có dữ liệu tài khoản cũ.

Với thao tác logout có server call, cần sắp xếp thứ tự hợp lý: giữ credential trong vùng bảo vệ đủ lâu để gửi revocation/logout request, nhưng đồng thời chặn việc dùng credential cho API nghiệp vụ; sau khi hoàn tất hoặc hết thời hạn xử lý, xóa credential và dọn dữ liệu. Nếu call thất bại, xử lý theo offline policy đã định nghĩa.

## 21. Ví dụ tổng hợp: đổi từ tài khoản công ty sang tài khoản cá nhân

Một người dùng đăng nhập ứng dụng mobile bằng tài khoản công ty. App lưu refresh token trong secure storage, cache lịch làm việc và đăng ký push notification với account công ty.

Người dùng chọn “Đổi tài khoản”. App chuyển sang switching, dừng request mới và hủy job đồng bộ của account công ty. App thử revoke refresh token theo policy, sau đó xóa token, cache, file ngoại tuyến và notification context của account công ty. Nếu OP logout được yêu cầu, app mở end_session_endpoint bằng system browser và kiểm tra state khi quay lại.

App khởi tạo Authorization Code + PKCE mới, yêu cầu OP chọn tài khoản khác nếu provider hỗ trợ. Sau callback, app xác minh ID token, ánh xạ issuer/subject và thiết lập account cá nhân. Cache và push registration mới được tạo trong namespace riêng. Một response đến muộn từ request công ty bị bỏ qua vì session generation đã thay đổi.

Nếu revocation thất bại do mất mạng, app vẫn hoàn tất local switch nhưng ghi nhận server-side revoke chưa được xác nhận và áp dụng chính sách token còn hiệu lực. Giao diện không tuyên bố rằng mọi phiên công ty ở các ứng dụng khác đã kết thúc.

## 22. Checklist đăng xuất, xóa dữ liệu và đổi tài khoản

Trước khi đưa luồng logout/account switching vào production, hãy xác nhận:

- [ ] Phân biệt local logout, OP logout, token revocation, unlink device và delete account.
- [ ] App chặn request mới ngay khi bắt đầu logout/switch.
- [ ] Access token, ID token và refresh token được xử lý đúng mục đích.
- [ ] Token được lưu trong OS-protected storage; không có secret tĩnh nhúng trong app.
- [ ] Có quy trình revoke refresh token/grant khi provider hỗ trợ.
- [ ] UI phân biệt local cleanup thành công với server-side revocation đã xác nhận.
- [ ] RP-Initiated Logout dùng endpoint tin cậy, redirect URI đã đăng ký và state được kiểm tra.
- [ ] Account selection dùng prompt phù hợp khi provider hỗ trợ; không giả định OP session đã bị xóa.
- [ ] Cache, database, file, thumbnail, draft và offline queue được phân loại theo account.
- [ ] Request/job cũ không thể ghi response vào account mới.
- [ ] Push notification và deep link được gắn đúng account context.
- [ ] Hỗ trợ local logout khi offline và nêu rõ giới hạn revocation.
- [ ] Có remote revoke cho thiết bị mất hoặc bị xâm nhập.
- [ ] Không nhầm clear local data với delete account phía server.
- [ ] Không tuyên bố secure erase nếu còn backup hoặc bản sao ngoài quyền kiểm soát app.
- [ ] Có kiểm thử nhiều tài khoản, response đến muộn, app bị kill giữa logout, offline logout, token rotation và revocation failure.

## 23. Những điểm cần ghi nhớ

- Local logout kết thúc phiên cục bộ; OP logout kết thúc phiên SSO tại provider theo cơ chế hỗ trợ; token revocation xử lý token/grant phía authorization server.
- Xóa token trên thiết bị không thu hồi bản sao token đã bị đánh cắp.
- Access token, ID token và refresh token có vai trò khác nhau; refresh token cần được bảo vệ đặc biệt.
- Native app nên dùng Authorization Code + PKCE qua system browser và không chứa client secret dùng chung.
- Account switching phải cô lập token, cache, database, file, request nền, queue và notification theo account.
- Response đến muộn của account cũ không được ghi vào dữ liệu account mới.
- Khi offline, app có thể hoàn tất local logout nhưng không thể khẳng định server đã thu hồi token.
- Clear local data không đồng nghĩa delete account phía server hoặc secure erase mọi bản sao.
- Thiết bị mất cần remote revoke và kiểm tra hoạt động; remote wipe chỉ là lớp bổ sung.
- Giao diện phải nói chính xác phạm vi logout và trạng thái revocation.

Khi thiết kế logout trên mobile, hãy coi đây là một chuyển đổi bảo mật có thứ tự: ngừng sử dụng credential cũ, kết thúc phiên cần thiết, thu hồi token khi có thể, dọn dữ liệu theo account và ngăn tác vụ cũ tác động lên phiên mới. Cách phân định rõ phạm vi giúp người dùng đổi tài khoản an toàn mà không để dữ liệu hoặc quyền của tài khoản trước tiếp tục tồn tại ngoài ý muốn.

