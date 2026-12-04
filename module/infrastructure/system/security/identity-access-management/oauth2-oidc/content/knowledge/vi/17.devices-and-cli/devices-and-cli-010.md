# Đăng xuất và xóa credential cục bộ

Đăng xuất khỏi một ứng dụng thiết bị hoặc command-line interface (CLI) gồm nhiều thao tác có vòng đời khác nhau. Ứng dụng cần kết thúc phiên cục bộ, xóa token và dữ liệu xác thực khỏi nơi lưu trữ trên thiết bị, đồng thời có thể yêu cầu OpenID Provider (OP) kết thúc phiên SSO và authorization server thu hồi grant hoặc token. **Xóa credential trên máy không tự thu hồi token ở máy chủ; thu hồi token ở máy chủ cũng không tự xóa bản sao credential trên máy.** Muốn hoàn tất đăng xuất, cần xử lý cả hai phía theo khả năng của giao thức và provider.

Trong OAuth 2.0, access token cho phép gọi resource server; refresh token có thể dùng để xin access token mới. Trong OpenID Connect (OIDC), ID token mang thông tin xác thực dành cho client. Các token này có mục đích và vòng đời khác nhau. Một CLI có thể giữ token trong OS keychain, credential manager hoặc kho lưu trữ được mã hóa; một ứng dụng trên thiết bị có thể dùng secure storage của hệ điều hành. Khi người dùng chọn đăng xuất, ứng dụng phải biết credential nào thuộc tài khoản, issuer, client và tenant đang được chọn để xóa đúng dữ liệu.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, bài học này tập trung vào ứng dụng thiết bị, CLI và workload nói chung. Các nguyên tắc áp dụng cho web, mobile, desktop, terminal và dịch vụ, không phụ thuộc Java, Spring hay framework cụ thể.

## Đăng xuất có nhiều phạm vi

Một nút hoặc lệnh Logout thường được hiểu là “không còn đăng nhập”, nhưng trong OAuth/OIDC có nhiều trạng thái độc lập:

| Phạm vi | Trạng thái được kết thúc | Thành phần chịu trách nhiệm |
| --- | --- | --- |
| Phiên ứng dụng cục bộ | Trạng thái đăng nhập mà ứng dụng lưu trong bộ nhớ hoặc kho phiên riêng. | Ứng dụng/CLI trên thiết bị. |
| Credential cục bộ | Access token, refresh token, ID token, cache và dữ liệu giao dịch đã lưu. | Ứng dụng và kho lưu trữ an toàn của thiết bị. |
| Grant/token tại authorization server | Quyền đã cấp và khả năng tiếp tục dùng refresh token hoặc access token. | Authorization server qua revocation hoặc policy quản trị. |
| Phiên SSO tại OpenID Provider | Phiên đăng nhập của người dùng tại OP, có thể được chia sẻ với nhiều ứng dụng. | OP qua RP-Initiated Logout hoặc cơ chế logout được hỗ trợ. |
| Phiên tại resource server | Trạng thái cục bộ hoặc cache mà API dùng để chấp nhận token. | Resource server, introspection, denylist hoặc cơ chế đồng bộ thu hồi. |

Các phạm vi này không tự động kết thúc cùng lúc. Ví dụ, xóa token khỏi CLI làm CLI không thể dùng bản sao đó nữa, nhưng refresh token có thể vẫn hợp lệ nếu kẻ khác đã sao chép nó. Gọi revocation endpoint có thể ngăn việc dùng token trong tương lai, nhưng bản sao token vẫn còn trên ổ đĩa cho đến khi ứng dụng xóa. Đăng xuất khỏi OP có thể kết thúc SSO session trong trình duyệt, nhưng không nhất thiết xóa token cache của CLI hoặc vô hiệu hóa ngay JWT access token đã phát hành.

Vì vậy, cần xác định rõ trải nghiệm người dùng muốn đạt được:

- **Sign out this CLI/device:** kết thúc phiên ứng dụng hiện tại và xóa credential của tài khoản trên thiết bị này.
- **Sign out from provider:** yêu cầu OP kết thúc phiên SSO của người dùng.
- **Revoke access:** thu hồi grant hoặc token đã cấp cho client.
- **Disconnect application:** xóa kết nối ứng dụng ở trang quản lý tài khoản hoặc tenant, thường bao gồm thu hồi quyền đã cấp.

Một sản phẩm có thể kết hợp các thao tác trên trong một lệnh Logout, nhưng phải mô tả chính xác phạm vi đã thực hiện và xử lý lỗi từng bước.

## Phân biệt local logout, OP logout và token revocation

| Thao tác | Tác động chính | Không bảo đảm điều gì? |
| --- | --- | --- |
| Local logout | Xóa trạng thái phiên và credential mà ứng dụng đang giữ trên thiết bị. | Không tự vô hiệu hóa token đã bị sao chép hoặc grant ở authorization server. |
| OIDC RP-Initiated Logout | Yêu cầu OP kết thúc phiên đăng nhập SSO liên quan đến client. | Không tự xóa token cache cục bộ hoặc bảo đảm mọi access token đã phát hành lập tức mất hiệu lực. |
| OAuth token revocation | Yêu cầu authorization server thu hồi token được chỉ định và có thể ảnh hưởng token khác cùng grant theo policy. | Không xóa bản sao token khỏi thiết bị; hiệu lực với JWT tự xác minh phụ thuộc cách resource server kiểm tra thu hồi. |
| Xóa grant/consent | Ngăn client tiếp tục dựa vào quyết định cấp quyền đã lưu. | Không nhất thiết làm mọi request đang chạy hoặc mọi JWT đã phát hành bị chặn ngay lập tức. |

Local logout là việc ứng dụng có thể chủ động thực hiện ngay cả khi mất mạng. OP logout và token revocation cần liên lạc với provider, vì vậy có thể thất bại do offline, timeout hoặc cấu hình endpoint. Ứng dụng nên kết thúc phiên và xóa credential cục bộ theo yêu cầu người dùng, đồng thời báo rõ nếu bước thu hồi từ xa chưa được xác nhận.

## Credential nào cần xóa?

Ứng dụng thiết bị hoặc CLI có thể giữ nhiều loại dữ liệu xác thực. Cần phân biệt credential dài hạn với dữ liệu giao dịch tạm thời.

| Dữ liệu | Vai trò | Khi đăng xuất |
| --- | --- | --- |
| Access token | Gọi resource server trong phạm vi được cấp. | Xóa khỏi bộ nhớ, token cache và secure storage thuộc tài khoản. Có thể gửi revocation nếu provider hỗ trợ và policy yêu cầu. |
| Refresh token | Xin access token mới khi token hiện tại hết hạn. | Thu hồi trước khi xóa nếu cần thu hồi từ xa; sau đó xóa mọi bản sao cục bộ. |
| ID token | Chứa kết quả xác thực OIDC dành cho client; có thể dùng làm `id_token_hint` khi logout. | Giữ tạm đủ để thực hiện RP-Initiated Logout nếu cần, sau đó xóa khỏi cache. Không dùng nó để gọi API. |
| Session cookie hoặc session handle | Duy trì phiên ứng dụng hoặc phiên provider trong ngữ cảnh trình duyệt. | Hủy cookie/session do ứng dụng quản lý; cookie của trình duyệt hệ thống có thể nằm ngoài quyền kiểm soát của CLI. |
| Token cache và metadata nhạy cảm | Giúp ứng dụng tìm token theo account, issuer, tenant, resource và scope. | Xóa bản ghi gắn với tài khoản/phiên; giữ lại cấu hình không nhạy cảm nếu cần. |
| Authorization code, device code, user code, PKCE verifier, state, nonce | Dữ liệu ngắn hạn gắn với một giao dịch đăng nhập. | Hủy ngay khi giao dịch hoàn tất, thất bại, hết hạn hoặc bị hủy. Không giữ chúng như credential dài hạn. |
| Client secret hoặc private key | Xác thực một confidential client hoặc workload. | Đăng xuất người dùng thông thường không nhất thiết xóa danh tính máy dùng chung. Chỉ xóa/thu hồi khi credential đó thuộc tài khoản cần ngắt kết nối hoặc client bị decommission/compromise. |

Một CLI public client không thể giữ an toàn một client secret dùng chung được nhúng trong binary hoặc package phát hành cho mọi người. Không coi secret nhúng trong ứng dụng desktop/mobile là bí mật. Với workload M2M, private key hoặc workload credential có thể đại diện cho danh tính dịch vụ; thao tác logout người dùng không nên xóa credential dùng chung của dịch vụ nếu chưa có quyết định decommission rõ ràng.

## Trình tự đăng xuất an toàn

Một quy trình đăng xuất có thể thực hiện theo thứ tự sau. Các bước phụ thuộc provider và loại ứng dụng, nhưng nguyên tắc chung là dùng credential khi còn cần để gửi yêu cầu từ xa, sau đó xóa bản sao cục bộ.

1. **Ngăn tạo request mới.** Đánh dấu phiên đang đăng xuất, dừng refresh tự động, ngừng tạo giao dịch authorization mới và chặn các thao tác dùng token.
2. **Chụp trạng thái cần thiết trong bộ nhớ.** Xác định issuer, client, account, tenant và refresh token/access token cần thu hồi. Không ghi credential ra file tạm hoặc log.
3. **Thu hồi token nếu có thể.** Gọi revocation endpoint bằng token phù hợp; xác thực client theo phương thức đã đăng ký. Nếu cần, thu hồi refresh token trước vì nó có thể tiếp tục tạo access token mới.
4. **Kết thúc phiên OP nếu được yêu cầu.** Dùng OIDC RP-Initiated Logout với `end_session_endpoint` đã khám phá/xác minh và ID token hint nếu provider hỗ trợ.
5. **Hủy phiên ứng dụng.** Xóa session handle, cookie do ứng dụng quản lý, trạng thái đăng nhập trong bộ nhớ và các subscription/background task liên quan.
6. **Xóa credential cục bộ.** Xóa token cache, access/refresh/ID token, transaction state, PKCE verifier, device code và dữ liệu bí mật thuộc account hiện tại khỏi secure storage.
7. **Xác minh kết quả.** Kiểm tra cache không còn credential của account đã đăng xuất; lần gọi API/refresh tiếp theo phải yêu cầu xác thực lại hoặc bị từ chối theo policy.
8. **Báo kết quả trung thực.** Phân biệt “đã xóa trên thiết bị”, “đã gửi yêu cầu thu hồi” và “provider xác nhận/đã áp dụng thu hồi” nếu provider cung cấp trạng thái có thể xác minh.

~~~mermaid
flowchart TD
    A[Người dùng chọn Logout] --> B[Đánh dấu phiên đang kết thúc]
    B --> C[Ngừng request và refresh mới]
    C --> D{Có token cần thu hồi và endpoint hỗ trợ?}
    D -- Có --> E[Gửi revocation request qua HTTPS]
    D -- Không --> F[Bỏ qua bước thu hồi từ xa]
    E --> G{Cần kết thúc phiên SSO tại OP?}
    F --> G
    G -- Có --> H[RP-Initiated Logout theo cấu hình OP]
    G -- Không --> I[Hủy phiên ứng dụng]
    H --> I
    I --> J[Xóa token cache và credential cục bộ]
    J --> K[Xóa transaction/session data]
    K --> L[Xác minh cache đã sạch và báo trạng thái]
~~~

Nếu thiết bị offline, không thể xác nhận revocation từ xa. Ứng dụng vẫn có thể xóa credential cục bộ ngay. Nếu cần thử thu hồi lại sau này, chỉ lưu một trạng thái công việc không chứa token, hoặc hướng dẫn người dùng thu hồi từ trang quản lý tài khoản; không giữ lại token bí mật trong một file tạm chỉ để retry.

## Thu hồi token qua OAuth revocation endpoint

OAuth Token Revocation được định nghĩa trong RFC 7009. Authorization server có thể công bố revocation endpoint trong metadata hoặc tài liệu tích hợp. Client gửi token cần thu hồi qua HTTPS, kèm thông tin xác thực client nếu phương thức đăng ký yêu cầu.

Ví dụ minh họa:

~~~http
POST /revoke HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic CLIENT_AUTHENTICATION

token=REFRESH_TOKEN_VALUE&token_type_hint=refresh_token
~~~

Các điểm cần nhớ:

- Tham số `token` là credential cần thu hồi; không đặt token trong URL hoặc query string.
- `token_type_hint` chỉ là gợi ý loại token, ví dụ `refresh_token` hoặc `access_token`; server vẫn phải xử lý token theo quy tắc của nó.
- Client authentication phải phù hợp với loại client và phương thức đã đăng ký.
- Endpoint phải được gọi qua HTTPS; không ghi request body hoặc Authorization header vào log.
- Theo RFC 7009, response thành công thường là HTTP 200 kể cả khi token đã không còn hợp lệ hoặc không được nhận diện. Vì vậy, 200 không chứng minh token chắc chắn đang active trước khi gọi.
- Nếu token là refresh token, authorization server SHOULD thu hồi các access token dựa trên cùng authorization grant nếu có thể. Mức độ hỗ trợ và độ trễ thực tế phụ thuộc triển khai.

Thu hồi refresh token thường là ưu tiên khi muốn ngăn client tiếp tục lấy access token mới. Có thể gửi yêu cầu thu hồi access token riêng nếu provider hỗ trợ, nhưng không được giả định mọi provider xử lý ngay lập tức mọi access token.

### Access token dạng JWT và độ trễ thu hồi

Một JWT access token có thể được resource server xác minh ngoại tuyến bằng chữ ký và claim. Nếu resource server không tra cứu trạng thái token, token đã phát hành có thể tiếp tục được chấp nhận đến khi hết hạn dù refresh token đã bị thu hồi. Muốn thu hồi có hiệu lực nhanh, kiến trúc có thể dùng:

- Access token có TTL ngắn.
- Opaque token và introspection theo RFC 7662.
- Denylist hoặc trạng thái token/grant được chia sẻ giữa resource server.
- Sự kiện thu hồi được truyền đến các API và cache liên quan.
- Sender-constrained token như mTLS hoặc DPoP khi provider/resource server hỗ trợ.

Mỗi phương án có chi phí về độ trễ, khả năng sẵn sàng và độ phức tạp. Thiết kế cần nêu rõ thời gian tối đa mà token có thể còn được chấp nhận sau khi người dùng đăng xuất hoặc quản trị viên thu hồi quyền.

## Kết thúc phiên SSO bằng OIDC RP-Initiated Logout

OIDC RP-Initiated Logout cho phép Relying Party (RP), tức OIDC client, yêu cầu OpenID Provider kết thúc phiên đăng nhập của người dùng. OP có thể công bố `end_session_endpoint` trong OpenID Provider metadata. Client cần dùng endpoint lấy từ issuer đã tin cậy và tuân theo cấu hình đăng ký.

Một request có thể chứa:

| Tham số | Mục đích |
| --- | --- |
| `id_token_hint` | ID token đã được phát hành trước đó, giúp OP xác định phiên người dùng/client liên quan. |
| `post_logout_redirect_uri` | URI đã đăng ký để OP chuyển trình duyệt về sau khi logout hoàn tất. |
| `state` | Giá trị client tạo để liên kết phản hồi logout với giao dịch đang chờ. |
| `client_id` | Có thể được dùng theo profile/provider khi không gửi `id_token_hint` hoặc khi provider yêu cầu. |

Ví dụ URL minh họa:

~~~text
https://id.example.com/logout?
  id_token_hint=ID_TOKEN_VALUE&
  post_logout_redirect_uri=https%3A%2F%2Fcli.example.com%2Flogout-complete&
  state=RANDOM_LOGOUT_STATE
~~~

Đây chỉ là ví dụ về tham số; client nên điều hướng user agent đến endpoint theo cách được provider hỗ trợ và tránh để token xuất hiện trong log lịch sử URL. Không tự ghép endpoint từ chuỗi issuer hoặc nhận URL logout tùy ý từ phản hồi không tin cậy.

Các nguyên tắc quan trọng:

- `post_logout_redirect_uri` phải khớp URI đã đăng ký theo quy tắc provider; không nhận URL redirect tùy ý từ input người dùng.
- `state` phải ngẫu nhiên, gắn với transaction và được xác minh khi callback trở về.
- `id_token_hint` là dữ liệu nhạy cảm; chỉ dùng trong request logout qua HTTPS và không ghi vào log.
- Nếu provider không hỗ trợ `end_session_endpoint`, ứng dụng vẫn phải thực hiện local logout và token revocation theo khả năng.
- OP logout có thể kết thúc phiên SSO của provider nhưng không tự động xóa token trên thiết bị hoặc đảm bảo access token đã phát hành bị vô hiệu hóa ngay.

Với CLI dùng trình duyệt hệ thống, phiên OP có thể thuộc trình duyệt và được chia sẻ với ứng dụng khác. CLI không nên xóa toàn bộ cookie của trình duyệt hệ thống vì việc đó ảnh hưởng các ứng dụng khác và thường nằm ngoài quyền kiểm soát của CLI. Nếu người dùng yêu cầu đăng xuất SSO, mở luồng RP-Initiated Logout đã đăng ký; nếu chỉ đăng xuất CLI, kết thúc phiên cục bộ và xóa credential của CLI.

## Xử lý lỗi và trạng thái không đồng bộ

Logout có thể gồm nhiều request từ xa và thao tác local. Mạng có thể mất kết nối sau khi authorization server đã xử lý revocation nhưng trước khi client nhận response. Vì vậy, client không thể luôn biết token đã bị thu hồi hay chưa.

| Tình huống | Cách xử lý |
| --- | --- |
| Thiết bị offline | Xóa credential cục bộ; thông báo chưa xác nhận được revocation từ xa. Hướng dẫn người dùng thu hồi qua trang tài khoản nếu cần. |
| Revocation endpoint timeout | Không khẳng định token đã bị thu hồi. Không giữ token trong log hoặc file tạm; xử lý theo policy retry an toàn. |
| Provider trả HTTP 200 | Ghi nhận endpoint đã phản hồi theo giao thức; không suy ra token trước đó chắc chắn active hoặc mọi access token đã mất hiệu lực. |
| OP logout không hỗ trợ | Local logout vẫn hoàn tất; nêu rõ SSO session tại provider có thể còn tồn tại. |
| Callback logout thiếu/sai state | Không tin callback; giữ ứng dụng ở trạng thái đã logout cục bộ và xử lý như kết quả OP chưa được xác minh. |
| Token đã hết hạn | Vẫn xóa token cache; revocation có thể không cần thiết hoặc provider có thể trả response chung. |
| Refresh token rotation đang diễn ra | Chỉ dùng token mới nhất được lưu thành công; xử lý token cũ theo policy rotation/reuse detection của provider. |
| Xóa secure storage thất bại | Không báo logout hoàn tất; hạn chế mọi thao tác sử dụng token còn lại, báo lỗi cụ thể và yêu cầu xử lý lại an toàn. |

Một logout operation nên có trạng thái nội bộ như `local_cleared`, `revocation_requested`, `provider_logout_completed` hoặc `remote_status_unknown`. Đây là trạng thái ứng dụng tự quản lý, không phải claim OAuth chuẩn. Không dùng một cờ `logged_out=true` để che giấu việc revocation hoặc OP logout chưa hoàn tất.

## Xóa credential an toàn trên thiết bị

Credential nên được lưu ở nơi phù hợp với nền tảng:

| Nền tảng | Nơi lưu trữ nên ưu tiên | Lưu ý khi xóa |
| --- | --- | --- |
| Desktop CLI | OS credential manager/keychain hoặc kho bí mật được mã hóa và giới hạn quyền truy cập. | Xóa đúng record theo issuer, client, account và tenant; không xóa credential của ứng dụng khác. |
| Mobile | Secure storage gắn với Keychain/Keystore hoặc cơ chế bảo mật tương đương của hệ điều hành. | Xóa key/token entry thuộc ứng dụng và account; xử lý backup/sync theo khả năng nền tảng. |
| Web có backend | Session/token store phía server; cookie phiên phía trình duyệt. | Hủy server session và xóa cookie theo domain/path; không chỉ xóa trạng thái giao diện. |
| Container/job | Secret manager, workload identity hoặc volume tạm có kiểm soát. | Xóa secret mount/cache theo vòng đời workload; không bake token vào image hoặc layer. |
| Máy dùng chung | Kho credential tách theo OS user và account. | Xóa đúng profile; bảo đảm người dùng tiếp theo không đọc được cache của người trước. |

Không lưu token dạng plaintext trong file cấu hình, thư mục dự án, source control, shell history, crash dump hoặc log. Nếu bắt buộc dùng file cache, mã hóa bằng khóa được bảo vệ bởi OS keystore, đặt quyền truy cập chỉ cho người dùng phù hợp và có TTL. Không truyền token qua command-line argument vì có thể xuất hiện trong process list hoặc telemetry của hệ điều hành.

### Xóa file không đồng nghĩa với secure erase

Trên SSD, filesystem journal, copy-on-write, snapshot, backup hoặc đồng bộ đám mây, ghi đè một file không bảo đảm mọi bản sao vật lý đều biến mất. Vì vậy:

- Tránh tạo bản sao token không cần thiết ngay từ đầu.
- Mã hóa dữ liệu nhạy cảm khi lưu; quản lý khóa riêng và có thể hủy khóa mã hóa theo thiết kế.
- Xóa bản ghi/khóa trong secure storage và dọn cache, file tạm, backup/sync theo khả năng nền tảng.
- Không tuyên bố “đã xóa vĩnh viễn khỏi mọi nơi” nếu không kiểm soát được snapshot, backup và bản sao đã đồng bộ.
- Ưu tiên thu hồi token phía server để bản sao bị sót lại không còn giá trị sử dụng lâu dài.

## Bảo vệ nhiều tài khoản và nhiều tenant

Một CLI có thể đăng nhập nhiều tài khoản, nhiều issuer hoặc nhiều tenant. Lệnh logout cần cho phép xác định phạm vi rõ ràng: tài khoản hiện tại, một profile cụ thể hay toàn bộ tài khoản của CLI.

Mỗi credential record nên được liên kết với các khóa phân vùng phù hợp, ví dụ:

~~~text
issuer + client_id + account_subject + tenant_id + resource
~~~

Đây là khóa phân vùng minh họa. Không dùng email hoặc tên hiển thị làm định danh duy nhất vì chúng có thể thay đổi hoặc trùng nhau. Với OIDC, cặp `iss` và `sub` là cơ sở liên kết danh tính; trong ứng dụng đa tenant, cần thêm tenant context theo mô hình provider.

Khi người dùng chọn “Logout account A”, chỉ xóa token và session thuộc account A. Không xóa toàn bộ keychain hoặc cache của account B. Khi chọn “Logout all accounts”, ứng dụng có thể lặp qua từng grant để yêu cầu revocation theo policy, sau đó xóa toàn bộ credential do chính ứng dụng quản lý. Nếu có lỗi ở một account, báo riêng account đó thay vì tuyên bố tất cả đã thu hồi.

## Device Authorization Grant và dữ liệu tạm thời

Thiết bị nhập liệu hạn chế hoặc CLI có thể dùng Device Authorization Grant theo RFC 8628. Trong flow này, thiết bị nhận `device_code` và `user_code`, rồi người dùng hoàn tất xác thực/consent trên một trình duyệt hoặc thiết bị khác. Những mã này có vòng đời ngắn và chỉ dùng cho transaction đang chờ.

- Không lưu `device_code` hoặc `user_code` trong token cache dài hạn.
- Khi người dùng hủy đăng nhập hoặc transaction hết hạn, dừng polling và xóa mã tạm.
- Không tiếp tục polling sau khi nhận `access_denied`, `expired_token` hoặc trạng thái kết thúc tương ứng.
- Không coi việc xóa device code cục bộ là thu hồi access/refresh token đã được phát hành sau khi user approve.
- Nếu flow đã hoàn tất và refresh token được cấp, quản lý refresh token như credential dài hạn và thu hồi/xóa khi logout.

Device code và user code không phải refresh token. Xóa transaction đang chờ chỉ dừng quá trình đăng nhập trên thiết bị; nếu token đã được cấp, cần xử lý token riêng.

## Xử lý refresh token rotation khi logout

Một số authorization server xoay refresh token: mỗi lần refresh thành công, client nhận refresh token mới và token cũ bị vô hiệu hóa. Nếu ứng dụng vẫn giữ bản cũ do ghi cache không nguyên tử, logout có thể gửi nhầm token hoặc bỏ sót token hiện tại.

Các nguyên tắc:

1. Khi refresh thành công, ghi token mới vào secure storage một cách nguyên tử trước khi xóa token cũ.
2. Chỉ một tiến trình được refresh cùng một token tại một thời điểm; tránh race giữa CLI command và background task.
3. Logout phải ngăn refresh mới, chờ hoặc hủy thao tác đang chạy theo thiết kế, rồi thu hồi token mới nhất đã được lưu.
4. Nếu provider hỗ trợ token-family/grant revocation, ưu tiên thu hồi toàn bộ family/grant liên quan.
5. Nếu phát hiện reuse token cũ, xử lý theo chính sách provider; có thể toàn bộ token family bị vô hiệu hóa và cần xác thực lại.

Không retry vô hạn bằng refresh token cũ sau khi rotation. Việc tái sử dụng có thể bị coi là dấu hiệu token bị đánh cắp và kích hoạt thu hồi cả family.

## CLI logout: ví dụ thiết kế lệnh

Một CLI có thể cung cấp các lệnh có phạm vi rõ ràng. Tên lệnh dưới đây là ví dụ thiết kế, không phải lệnh chuẩn của OAuth/OIDC:

~~~text
tool auth status
tool auth logout
tool auth logout --account account-alias
tool auth logout --all
tool auth disconnect --account account-alias
~~~

Hành vi nên được mô tả:

| Lệnh ví dụ | Hành vi |
| --- | --- |
| `auth status` | Hiển thị issuer/account/tenant và trạng thái phiên ở mức không nhạy cảm; không in token. |
| `auth logout` | Đăng xuất account đang hoạt động khỏi CLI, thử revoke token theo policy và xóa credential cục bộ. |
| `auth logout --account` | Chỉ xử lý account được chọn. |
| `auth logout --all` | Lặp qua các account do CLI quản lý, báo kết quả riêng cho từng account. |
| `auth disconnect` | Có thể bao gồm thu hồi grant/consent ở provider và xóa kết nối; phải giải thích phạm vi rộng hơn local logout. |

Không in token trong output của lệnh status hoặc logout. Không yêu cầu người dùng dán refresh token vào tham số command line. Nếu cần xác nhận thao tác có ảnh hưởng rộng như disconnect toàn bộ tenant, yêu cầu xác nhận rõ phạm vi trước khi thực hiện.

## Ví dụ pseudocode cho logout

Pseudocode sau minh họa cách tách remote action khỏi local cleanup. Tên hàm và cấu trúc dữ liệu là khái niệm, không phải API của một framework cụ thể.

~~~text
function logout(account):
    session = mark_session_closing(account)
    stop_new_api_requests(account)
    stop_background_refresh(account)

    credentials = load_from_secure_store(account)
    remote_revocation = "not_attempted"
    provider_logout = "not_requested"

    if credentials.refresh_token exists:
        remote_revocation = revoke_at_authorization_server(
            credentials.refresh_token
        )

    if user_requested_provider_sso_logout
       and credentials.id_token exists
       and provider_has_end_session_endpoint:
        provider_logout = start_rp_initiated_logout(
            credentials.id_token,
            registered_post_logout_uri,
            transaction_state
        )

    destroy_local_session(session)
    delete_account_token_cache(account)
    delete_account_credentials_from_secure_store(account)
    delete_temporary_authorization_transactions(account)

    verify_no_local_credentials(account)
    return {
        local_cleanup: "completed",
        revocation: remote_revocation,
        provider_logout: provider_logout
    }
~~~

Trong triển khai thật, không để `credentials` sống lâu hơn cần thiết trong bộ nhớ; xóa tham chiếu hoặc giải phóng vùng nhớ theo khả năng runtime. Nếu revocation timeout, vẫn tiếp tục local cleanup theo yêu cầu người dùng và báo remote status là unknown. Nếu OP logout cần trình duyệt tương tác, lệnh CLI có thể mở user agent hệ thống và hoàn tất callback; không giả định một request HTTP nền có thể kết thúc SSO session trong mọi provider.

## Logging, audit và thông báo cho người dùng

Logout là sự kiện bảo mật có ích cho điều tra, nhưng log không được trở thành nơi lưu credential.

Nên ghi:

- Thời điểm và loại thao tác: local logout, token revocation request, OP logout hoặc disconnect.
- Client ID, issuer alias, account/tenant ID đã được giảm thiểu hoặc pseudonymize theo policy.
- Kết quả từng bước: completed, failed, unknown hoặc unsupported.
- Correlation ID và mã lỗi không nhạy cảm.
- Nguồn yêu cầu: người dùng, quản trị viên, policy hoặc thao tác decommission.

Không ghi:

- Access token, refresh token, ID token hoặc authorization code.
- Device code, user code, PKCE verifier, private key hoặc client secret.
- Cookie, session credential hoặc toàn bộ request/response body chứa token.

Thông báo người dùng cần phân biệt các kết quả. Ví dụ: “Đã đăng xuất khỏi CLI và xóa credential trên thiết bị. Không thể kết nối authorization server để xác nhận thu hồi token; bạn có thể thu hồi ứng dụng trong trang quản lý tài khoản.” Cách nói này rõ ràng hơn thông báo “Đã đăng xuất hoàn toàn” khi thiết bị đang offline.

## Bảng kiểm kiểm thử logout và xóa credential

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Logout khi online, refresh token còn hiệu lực | Gửi revocation theo policy, kết thúc phiên và xóa token cục bộ. |
| Logout khi offline | Xóa phiên/credential cục bộ; báo không xác nhận được revocation từ xa. |
| Revocation endpoint trả 200 | Ghi nhận phản hồi; không suy diễn mọi access token lập tức mất hiệu lực. |
| Revocation endpoint timeout | Không báo thu hồi thành công; vẫn thực hiện local cleanup theo yêu cầu. |
| OP không hỗ trợ RP-Initiated Logout | Local logout vẫn hoàn tất; nêu rõ SSO session tại provider có thể còn tồn tại. |
| Callback logout có state sai | Không tin callback; không mở redirect tùy ý. |
| Có nhiều account | Logout account được chọn không ảnh hưởng token của account khác. |
| Có nhiều tenant | Xóa đúng credential theo tenant/client/issuer context. |
| Refresh token rotation vừa xảy ra | Thu hồi token mới nhất; không tái sử dụng token cũ. |
| Background refresh đang chạy | Không phát sinh token mới sau khi logout bắt đầu; xử lý đồng bộ race. |
| Device flow đang chờ | Dừng polling và xóa device/user code tạm thời. |
| Có token cache trên đĩa | Cache và secure storage thuộc account được xóa; không còn token trong log/history. |
| Máy dùng chung | Người dùng khác không đọc được credential của account đã logout. |
| API nhận lại access token đã revoke | Resource server áp dụng cơ chế trạng thái/TTL đã thiết kế; hành vi khớp yêu cầu thu hồi. |
| Secure storage xóa thất bại | Báo lỗi; không tuyên bố local cleanup hoàn tất. |

Kiểm thử cần bao gồm cả tình huống request đồng thời, timeout sau khi server đã xử lý, tiến trình CLI bị dừng đột ngột và thiết bị khởi động lại. Xác nhận token không xuất hiện trong process arguments, shell history, crash dump hoặc log.

## Những lỗi thiết kế thường gặp

- **Chỉ xóa token ở local rồi cho rằng token đã bị thu hồi.** Token bị sao chép vẫn có thể dùng; gửi revocation nếu provider hỗ trợ và policy yêu cầu.
- **Chỉ revoke ở server rồi giữ token trên thiết bị.** Xóa mọi bản sao local để tránh ứng dụng hoặc người dùng khác tiếp tục sử dụng.
- **Coi OP logout là token revocation.** Kết thúc SSO session và thu hồi token là hai thao tác riêng.
- **Coi HTTP 200 từ revocation là bằng chứng token đã active và mọi token đều mất hiệu lực ngay.** RFC 7009 dùng response chung; đánh giá khả năng thu hồi của access token theo kiến trúc.
- **Xóa ID token trước khi gửi RP-Initiated Logout.** Nếu cần `id_token_hint`, giữ trong bộ nhớ đủ lâu để gửi qua HTTPS rồi xóa.
- **Xóa toàn bộ keychain hoặc browser cookie.** Chỉ xóa record thuộc ứng dụng/account; không ảnh hưởng credential của ứng dụng khác.
- **Lưu token plaintext trong file hoặc shell history.** Dùng secure storage, tránh command-line arguments và log.
- **Bỏ qua refresh token rotation.** Thu hồi token mới nhất, xử lý token family và ngăn refresh chạy đua với logout.
- **Không phân biệt logout account và logout all.** Hiển thị phạm vi rõ và chỉ xóa đúng credential được chọn.
- **Tuyên bố xóa vĩnh viễn khỏi mọi bản sao.** Backup, snapshot và đồng bộ có thể còn bản sao; kết hợp mã hóa, quản lý khóa và thu hồi server-side.
- **Để CLI xóa SSO session của toàn bộ trình duyệt.** Dùng luồng OP logout đã đăng ký nếu người dùng yêu cầu; không xóa cookie dùng chung của trình duyệt hệ thống.

Đăng xuất an toàn cần kết thúc phiên ứng dụng, thu hồi quyền/token ở authorization server khi có thể và xóa credential cục bộ thuộc đúng tài khoản. OIDC logout xử lý phiên SSO tại provider; OAuth revocation xử lý token/grant; local cleanup loại bỏ bản sao trên thiết bị. Tách bạch ba thao tác, xử lý lỗi mạng trung thực và lưu credential trong secure storage giúp thiết bị/CLI không tiếp tục dùng token cũ, đồng thời hạn chế ảnh hưởng đến tài khoản và ứng dụng khác.
