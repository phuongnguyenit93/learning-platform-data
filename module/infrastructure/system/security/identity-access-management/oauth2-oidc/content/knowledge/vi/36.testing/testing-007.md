# Đăng nhập đồng thời nhiều tab và nhiều thiết bị

Một người dùng có thể mở cùng ứng dụng trong nhiều tab, nhiều cửa sổ hoặc nhiều thiết bị. Mỗi tab có thể bắt đầu một luồng đăng nhập riêng; một thiết bị có thể refresh token trong khi thiết bị khác vẫn đang hoạt động; người dùng có thể đăng xuất ở một nơi trong lúc request đang chạy ở nơi khác. Nếu ứng dụng dùng chung trạng thái xác thực mà không quản lý giao dịch và vòng đời phiên rõ ràng, các tình huống đồng thời có thể gây nhầm tài khoản, mất refresh token, đăng xuất không nhất quán hoặc truy cập dữ liệu sau khi quyền đã bị thu hồi.

Kiểm thử nhiều tab và nhiều thiết bị cần xác minh ba điều: mỗi authorization transaction được ràng buộc với đúng tab/client/session; thao tác dùng chung credential như refresh token được đồng bộ an toàn; và logout/revocation được phản ánh đúng phạm vi trên các tab, thiết bị và API. Các kiểm thử phải bao gồm cả thứ tự sự kiện bình thường lẫn callback đến muộn, retry, mất kết nối và request chạy đồng thời.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, bài học này hướng dẫn cách kiểm thử đăng nhập đồng thời nhiều tab và nhiều thiết bị, bao gồm state/nonce/PKCE theo từng giao dịch, callback race, refresh token rotation, account switch, logout propagation, thu hồi theo thiết bị và cách tạo kiểm thử concurrency có thể tái hiện. Nội dung áp dụng cho web, mobile, API và service-to-service; không phụ thuộc Java, Spring hoặc Spring Security.

## Những trạng thái có thể xảy ra đồng thời

Một trình duyệt có thể có nhiều tab cùng dùng cookie phiên của một ứng dụng. Các tab chia sẻ cookie theo domain/path, nhưng mỗi tab có thể có luồng điều hướng, bộ nhớ và trạng thái UI riêng. Nếu ứng dụng native được cài trên nhiều thiết bị, mỗi bản cài đặt có thể có session và grant riêng.

| Tình huống | Rủi ro cần kiểm thử |
|---|---|
| Tab A và Tab B cùng bắt đầu đăng nhập | state, nonce hoặc PKCE verifier của giao dịch này ghi đè giao dịch kia |
| Callback của Tab B về trước Tab A | Callback bị ghép nhầm với giao dịch hoặc principal |
| Người dùng bấm callback/refresh hai lần | Authorization code hoặc refresh token bị dùng lại |
| Hai tab refresh cùng lúc | Refresh token rotation bị race; một tab dùng token cũ sau khi tab kia đã xoay |
| Một tab đổi tài khoản | Tab khác tiếp tục hiển thị hoặc gửi request bằng principal cũ |
| Một tab logout | Tab khác vẫn giữ token/cache hoặc tiếp tục request |
| Thiết bị A bị thu hồi | Thiết bị B bị đăng xuất ngoài ý muốn hoặc vẫn dùng grant đã bị thu hồi |
| Access token hết hạn trong lúc request | Nhiều request cùng kích hoạt refresh |
| Mạng mất sau khi token endpoint xử lý refresh | Client không biết token cũ đã bị tiêu thụ hay response bị mất |
| Tenant context thay đổi | Request hoặc cache của tenant trước bị dùng trong tenant mới |

Không thể chỉ kiểm thử một lần đăng nhập thành công trên một browser tab rồi kết luận quản lý phiên an toàn. Các lỗi quan trọng thường chỉ xuất hiện khi hai thao tác thay đổi cùng một trạng thái xảy ra gần như đồng thời.

## Mô hình trạng thái cần kiểm thử

Trước khi viết test, xác định những đối tượng có vòng đời riêng:

- **Authorization transaction:** một lần điều hướng đến OP, gắn state, nonce, PKCE verifier, issuer, client và redirect URI.
- **Application session:** phiên của ứng dụng/BFF, thường được nhận diện bằng cookie hoặc session handle.
- **OIDC subject:** danh tính đã xác thực, được xác định từ issuer và sub đã xác minh.
- **OAuth grant:** quyền được người dùng/client cấp cho một resource hoặc tập scope.
- **Refresh token family:** chuỗi token thay thế khi provider dùng rotation; cách quản lý phụ thuộc provider.
- **Device session:** phiên hoặc grant gắn với một lần đăng nhập/thiết bị nếu kiến trúc hỗ trợ.
- **Local tab state:** trạng thái UI, request đang chạy và token cache của tab.

Các đối tượng này không đồng nghĩa. Một người dùng có thể có nhiều authorization transaction, nhiều application session, nhiều grant và nhiều device session. Một tab không nên được coi là một danh tính riêng; nhiều tab có thể cùng dùng một application session nhưng vẫn cần transaction state độc lập.

## Mỗi authorization transaction phải có state riêng

Khi nhiều tab bắt đầu Authorization Code Flow gần nhau, mỗi giao dịch cần state ngẫu nhiên riêng. Với OIDC, nonce cũng cần gắn với đúng giao dịch. PKCE tạo code_verifier riêng và code_challenge tương ứng cho mỗi lần authorization.

Không dùng một biến session đơn như current_state hoặc current_code_verifier rồi ghi đè mỗi khi có tab mới. Nếu Tab A tạo giao dịch A và Tab B tạo giao dịch B, trạng thái của A phải còn nguyên khi B bắt đầu.

Mô hình lưu trữ giao dịch phía server có thể được biểu diễn như sau:

~~~text
pending_transactions:
  state-A:
    issuer: issuer-prod
    client_id: web-client
    nonce: nonce-A
    code_verifier: verifier-A
    redirect_uri: callback
    created_at: ...
    status: pending
  state-B:
    issuer: issuer-prod
    client_id: web-client
    nonce: nonce-B
    code_verifier: verifier-B
    redirect_uri: callback
    created_at: ...
    status: pending
~~~

Đây là mô hình khái niệm; verifier và nonce phải được lưu ở nơi phù hợp với loại client và được bảo vệ. Bản ghi cần có thời hạn, trạng thái một lần dùng và liên kết với đúng client/session/browser transaction.

Khi callback đến:

1. Lấy state từ authorization response.
2. Tìm đúng transaction đang pending.
3. Kiểm tra transaction chưa hết hạn và chưa được tiêu thụ.
4. Kiểm tra issuer/authorization response phù hợp với transaction đã khởi tạo.
5. Đổi code bằng code_verifier của chính transaction đó.
6. Xác minh ID token, gồm issuer, audience, chữ ký, thời hạn và nonce theo OIDC.
7. Đánh dấu transaction đã hoàn tất theo thao tác nguyên tử; callback lặp phải bị từ chối.

Nếu callback A đến sau callback B, nó vẫn phải lấy verifier/nonce của A. Không lấy trạng thái “giao dịch mới nhất” để xử lý callback cũ.

## Kiểm thử callback đến sai thứ tự và callback lặp

Một bộ test nên tạo hai authorization transaction độc lập rồi điều khiển thứ tự callback:

| Bước | Tab A | Tab B | Kết quả cần xác minh |
|---|---|---|---|
| 1 | Bắt đầu login A | — | Lưu state-A, nonce-A, verifier-A |
| 2 | — | Bắt đầu login B | Lưu state-B, nonce-B, verifier-B |
| 3 | — | Nhận callback B | Dùng đúng transaction B và hoàn tất B |
| 4 | Nhận callback A | — | Dùng đúng transaction A, không lấy state của B |
| 5 | Gửi lại callback A | — | Bị từ chối vì state/code đã tiêu thụ |

Các assertion quan trọng:

- state-A và state-B không trùng nhau.
- nonce và verifier không bị ghi đè.
- Callback A không thể dùng verifier-B.
- Callback có state không tồn tại, hết hạn hoặc đã tiêu thụ phải bị từ chối.
- Authorization code không thể đổi thành công lần thứ hai.
- Callback của issuer/client khác không được xử lý bằng transaction hiện tại.
- Lỗi ở một tab không làm mất giao dịch hợp lệ của tab khác.

Nếu client dùng sessionStorage, cần kiểm thử hành vi mở tab mới, tab được mở từ window.opener và trình duyệt có thể sao chép session state trong một số tình huống. Nếu dùng BFF, kiểm thử kho transaction server-side khi nhiều request cùng dùng cookie session.

## Kiểm thử cookie và session dùng chung giữa các tab

Trong mô hình BFF, nhiều tab thường gửi cùng session cookie. Cookie xác định phiên ứng dụng; state/nonce/PKCE transaction phải được quản lý riêng theo từng authorization attempt.

Kiểm thử:

- Hai tab cùng dùng một session cookie và cùng bắt đầu login.
- Callback ở một tab không thay đổi pending transaction của tab còn lại.
- Session ID được xoay khi đăng nhập hoặc thay đổi security context theo chính sách.
- Logout ở một tab làm mất hiệu lực session server-side.
- Cookie hết hạn hoặc bị xóa không khiến backend tiếp tục tin một session đã bị thu hồi.
- Cookie Secure, HttpOnly và SameSite hoạt động đúng với callback flow đã chọn.
- CSRF protection vẫn có hiệu lực cho endpoint thay đổi trạng thái.

Không nhầm việc browser chia sẻ cookie với việc các tab chia sẻ toàn bộ JavaScript memory. Cookie có thể được gửi trong mọi tab thuộc phạm vi; access token lưu trong memory của một tab thường không tự xuất hiện trong memory tab khác.

Nếu nhiều tab dùng chung session server-side, thao tác đổi tài khoản hoặc tenant cần cập nhật security context theo cách nguyên tử. Các request đang chạy phải được kiểm tra để không ghi kết quả của principal cũ vào session mới.

## Kiểm thử refresh token rotation giữa nhiều tab

Refresh token rotation tạo ra race condition đặc biệt. Giả sử Tab A và Tab B cùng có refresh token R1:

1. Tab A gửi R1 đến token endpoint.
2. Authorization server chấp nhận R1, vô hiệu hóa R1 và trả R2.
3. Tab B vẫn gửi R1 vì chưa biết Tab A đã refresh.
4. Nếu provider phát hiện reuse, có thể thu hồi token family hoặc grant theo chính sách.

Kết quả có thể là người dùng bị đăng xuất dù một tab vừa refresh thành công. Đây là lý do cần đồng bộ refresh trên các tab nếu chúng dùng chung một refresh token.

### Mô hình đồng bộ

Ưu tiên kiến trúc BFF khi phù hợp: backend giữ refresh token và thực hiện một thao tác refresh duy nhất cho session/grant; các tab chỉ gọi backend. Backend cần khóa hoặc cơ chế single-flight theo grant để hai request đồng thời không refresh cùng token.

Với public client chạy trực tiếp trong browser, nếu refresh token được chia sẻ giữa các tab, cần một cơ chế phối hợp liên tab. Có thể dùng Web Locks API hoặc khóa nguyên tử trong IndexedDB để chỉ một tab thực hiện refresh tại một thời điểm. BroadcastChannel có thể thông báo trạng thái như “token đã được cập nhật” hoặc “cần đăng nhập lại”, nhưng không nên phát token hoặc refresh token qua message.

localStorage event hoặc BroadcastChannel chỉ là cơ chế thông báo; tự nó không phải khóa phân tán đáng tin cậy. Nếu dùng lease/lock tự xây, cần xử lý tab crash, timeout, chủ khóa cũ quay lại và cập nhật token nguyên tử. Tránh để hai tab cùng nghĩ mình là leader.

### Quy trình refresh được tuần tự hóa

1. Tab kiểm tra access token còn đủ thời gian sử dụng không.
2. Nếu cần refresh, tab lấy lock theo grant/session.
3. Sau khi lấy lock, đọc lại trạng thái token vì tab khác có thể vừa refresh.
4. Nếu token đã được cập nhật, không gọi token endpoint lần nữa.
5. Nếu chưa, gửi đúng refresh token hiện tại.
6. Khi nhận response thành công, lưu token thay thế nguyên tử trước khi nhả lock.
7. Thông báo cho tab khác rằng trạng thái đã thay đổi; không gửi credential trong thông báo.
8. Nếu refresh thất bại do grant hết hạn/revoked/reuse, đánh dấu session cần reauthentication theo policy.
9. Nhả lock trong mọi nhánh, kể cả exception hoặc timeout.

Ví dụ thông báo không chứa credential:

~~~json
{
  "type": "auth_state_changed",
  "reason": "token_refreshed",
  "session_version": 18
}
~~~

Các tab nhận thông báo phải đọc trạng thái mới từ kho được bảo vệ hoặc gọi backend. Không tin message như bằng chứng authorization.

## Kiểm thử refresh race và mất response

Không chỉ test hai request refresh cùng lúc. Cần kiểm thử các thứ tự:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Hai tab đồng thời phát hiện access token hết hạn | Chỉ một refresh request được gửi cho cùng refresh token family |
| Tab B chờ lock, Tab A refresh thành công | Tab B đọc token mới và không gửi token cũ |
| Tab A crash trước khi ghi token mới | Hệ thống phát hiện trạng thái chưa rõ; không để tab khác dùng token cũ một cách mù quáng |
| Token endpoint đã xoay token nhưng response bị mất | Client xử lý trạng thái không chắc chắn theo policy/provider; không retry token cũ vô hạn |
| Hai request refresh chạy do lock hết hạn | Phát hiện race/reuse, không ghi đè token mới bằng response cũ |
| Tab cũ tỉnh lại sau thời gian ngủ | Không được dùng refresh token đã bị thay thế |
| Refresh token bị revoke | Mọi tab cùng session/grant chuyển sang trạng thái cần đăng nhập lại theo policy |
| Refresh response đến muộn sau logout | Không được ghi token mới vào session đã logout |

Trường hợp response bị mất rất quan trọng: server có thể đã tiêu thụ refresh token cũ nhưng client chưa nhận token mới. Không có một cách retry chung áp dụng cho mọi provider. Thiết kế phải dựa trên hành vi rotation/reuse detection của authorization server; trong một số trường hợp, yêu cầu đăng nhập lại là lựa chọn an toàn hơn việc thử lại token cũ.

## Ngăn response cũ ghi đè trạng thái mới

Một race khác xảy ra khi thao tác đã bắt đầu trong session cũ nhưng hoàn tất sau khi người dùng đổi tài khoản hoặc logout.

Ví dụ:

1. Tab A bắt đầu refresh hoặc gọi API bằng principal P1.
2. Người dùng đổi sang principal P2 hoặc logout.
3. Session/token cache được xóa và tạo trạng thái mới.
4. Response của request cũ đến muộn.
5. Callback cũ ghi token hoặc dữ liệu P1 vào state của P2.

Có thể dùng session generation/version hoặc transaction epoch:

- Mỗi lần login, logout, account switch hoặc thay đổi security context, tăng version.
- Mỗi request ghi nhận version tại thời điểm bắt đầu.
- Khi response về, chỉ áp dụng nếu version hiện tại vẫn khớp.
- Hủy request đang chạy nếu có thể; backend vẫn phải xác minh session và quyền khi xử lý.
- Không cho refresh response cũ cập nhật token store của session đã bị thay thế.

Version là cơ chế phát hiện response stale, không phải credential. Server vẫn là nguồn quyết định trạng thái phiên.

## Kiểm thử logout đồng thời nhiều tab

Logout có nhiều lớp: kết thúc session của ứng dụng, thu hồi token/grant và kết thúc phiên SSO tại OP. Không phải mọi sản phẩm đều thực hiện tất cả trong một thao tác, nên test phải xác định rõ yêu cầu.

### Logout ở một tab

Khi người dùng logout ở Tab A:

- Backend vô hiệu hóa session server-side theo đúng phạm vi.
- Cookie session được xóa hoặc hết hạn.
- Tab B nhận tín hiệu session đã kết thúc và xóa local state/cache.
- Request mới từ Tab B bị từ chối.
- Request đang chạy không được phép hoàn tất một thao tác nhạy cảm nếu session đã bị thu hồi trước bước authorization cuối.
- Response refresh đến muộn không được khôi phục session.

Có thể dùng BroadcastChannel hoặc sự kiện storage để báo các tab khác cập nhật UI. Message chỉ nên chứa event type và session version, không chứa token, cookie hoặc PII. Nếu tab bị treo hoặc không nhận message, backend vẫn phải từ chối request dựa trên session đã vô hiệu hóa.

### RP logout, OP logout và token revocation

Phân biệt:

- **Local/RP session logout:** kết thúc phiên tại ứng dụng đang dùng.
- **OP/SSO logout:** yêu cầu OpenID Provider kết thúc phiên đăng nhập SSO theo giao thức và khả năng provider.
- **Token/grant revocation:** thu hồi refresh token hoặc grant tại authorization server; access token tự xác minh có thể còn hiệu lực đến exp nếu resource server không kiểm tra trạng thái.

Nếu triển khai OIDC logout notification như front-channel hoặc back-channel logout, cần kiểm thử session được xác định đúng bằng sid/sub và issuer, logout token được xác minh theo đặc tả, và chỉ session liên quan bị vô hiệu hóa. Không để một logout event cho một client hoặc session vô tình kết thúc mọi phiên của người dùng nếu policy không yêu cầu.

## Kiểm thử nhiều thiết bị

Một người dùng có thể đăng nhập trên điện thoại, máy tính bảng và máy tính. Thường nên quản lý grant/session riêng cho từng lần đăng nhập hoặc thiết bị, để có thể thu hồi một thiết bị mà không ảnh hưởng các thiết bị khác.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Đăng nhập cùng tài khoản trên thiết bị A và B | Hai device session được nhận diện riêng theo mô hình hệ thống |
| Refresh trên A | Không làm hỏng refresh token/session của B nếu grant tách biệt |
| Logout A | A bị kết thúc; B tiếp tục hoạt động nếu policy cho phép |
| Thu hồi thiết bị A từ trang quản lý tài khoản | Grant/session A bị thu hồi; B vẫn hoạt động |
| Đăng xuất tất cả thiết bị | Tất cả session/grant thuộc phạm vi được chọn bị vô hiệu hóa |
| Tài khoản bị khóa | Request nhạy cảm trên mọi thiết bị bị từ chối theo policy |
| Mất thiết bị A | Có thể thu hồi riêng grant/session của A mà không cần truy cập thiết bị |
| Thiết bị A dùng token cũ sau revocation | Resource server chặn theo introspection, denylist, session state hoặc TTL đã thiết kế |

Không dùng một refresh token duy nhất được chia sẻ giữa nhiều thiết bị. Nếu provider cấp một grant chung cho nhiều client session, phải hiểu rõ phạm vi revocation; nếu cần thu hồi riêng thiết bị, kiến trúc cần grant/token family hoặc session handle có thể quản lý riêng.

Device label như “iPhone của An” chỉ phục vụ quản lý và hiển thị. Nó không phải bằng chứng mật mã rằng request đến từ thiết bị đó. Có thể gắn session với key thumbprint hoặc chứng thư nếu dùng sender-constrained token, nhưng vẫn phải xác minh binding và xử lý thiết bị bị chiếm quyền.

## Kiểm thử đổi tài khoản và tenant giữa nhiều tab

Đổi tài khoản hoặc tenant làm thay đổi security context. Khi có nhiều tab, cần tránh trường hợp Tab A hiển thị principal cũ nhưng cookie đã chuyển sang principal mới, khiến request của A vô tình chạy dưới tài khoản khác.

Các test cần có:

- Tab A và B cùng mở dưới principal P1; Tab A đổi sang P2.
- Tab B gửi request sau khi session đã chuyển; server phải có hành vi rõ ràng theo thiết kế: cùng session mới hoặc yêu cầu refresh UI/re-auth, không được trộn dữ liệu P1 và P2.
- Response của P1 đến muộn không được ghi vào cache P2.
- Tenant A chuyển sang Tenant B; request cũ của Tenant A không được thực hiện dưới context B.
- Callback đang pending của P1 đến sau account switch; không được đăng nhập lại P1 ngoài ý muốn.
- Mỗi transaction callback phải gắn với đúng issuer, client và session.

Với ứng dụng yêu cầu mỗi tab có tài khoản độc lập, cần thiết kế session isolation rõ ràng, chẳng hạn tách browser profile hoặc session namespace. Cookie cùng domain thường được chia sẻ giữa các tab; không thể giả định mỗi tab tự có cookie riêng.

## Ma trận kiểm thử tổng hợp

| Nhóm | Ca kiểm thử chính | Assertion bảo mật |
|---|---|---|
| Authorization transaction | Hai tab login cùng lúc, callback đảo thứ tự | State/nonce/verifier không bị trộn |
| Callback replay | Gửi lại callback hoặc authorization code | Transaction/code chỉ dùng một lần |
| Browser session | Nhiều tab dùng chung cookie | Session context nhất quán; không ghi đè transaction |
| Refresh rotation | Nhiều tab refresh đồng thời | Không gửi lại refresh token cũ do race |
| Refresh timeout | Response bị mất hoặc đến muộn | Không khôi phục token/session cũ |
| Logout | Logout ở một tab | Các tab khác không tiếp tục request bằng session đã revoke |
| OP logout | Logout SSO/front-channel/back-channel | Chỉ session/issuer/client trong phạm vi bị ảnh hưởng |
| Multi-device | Hai thiết bị cùng tài khoản | Session/grant có phạm vi quản lý rõ |
| Device revocation | Thu hồi một thiết bị | Thiết bị khác không bị ảnh hưởng ngoài policy |
| Account switch | P1 đổi sang P2 | Token/cache/response của P1 không chảy sang P2 |
| Tenant switch | Tenant A đổi sang B | Không truy cập chéo tenant và không áp dụng quyền A cho B |
| Security logging | Race/replay/refresh lỗi | Không có token, cookie hoặc verifier trong log |

## Tạo concurrency test có thể tái hiện

Race condition khó tái hiện nếu chỉ dùng sleep hoặc chạy test ngẫu nhiên. Nên điều khiển thời điểm bằng barrier, latch, controllable promise hoặc test hook:

1. Chuẩn bị OP/token endpoint giả lập hoặc môi trường sandbox được kiểm soát.
2. Tạo hai transaction/session riêng và token test.
3. Đặt barrier để hai tab cùng dừng trước bước refresh hoặc callback.
4. Thả barrier theo thứ tự mong muốn để tạo race xác định.
5. Ghi lại request ID, event order, token family reference giả lập và kết quả.
6. Assert số lần gọi token endpoint, trạng thái transaction và session version.
7. Lặp lại với các thứ tự callback, timeout, logout và retry khác nhau.

Không dùng sleep cố định làm đồng bộ duy nhất; nó khiến test phụ thuộc tốc độ máy và dễ flaky. Nếu cần mô phỏng độ trễ mạng, dùng fake clock hoặc controllable network stub.

Ví dụ kịch bản test dạng pseudocode:

~~~text
given:
  session S with refresh token R1
  tabA and tabB share session S
  token endpoint rotates R1 to R2

when:
  tabA and tabB both detect expired access token
  release both refresh attempts at the same barrier

then:
  exactly one request consumes R1
  R2 is stored atomically
  the waiting tab reads the current token state
  no request reuses R1
  no credential is broadcast or logged
~~~

Pseudocode này mô tả assertion, không phải API hoặc thư viện bắt buộc.

## Kiểm thử an toàn và dữ liệu test

Chỉ dùng tài khoản, client, issuer và token dành cho môi trường test. Không dùng refresh token production để tạo race hoặc kiểm thử replay. Bộ test nên:

- Dùng dữ liệu người dùng tổng hợp và tenant thử nghiệm.
- Có thể reset session/grant giữa các lần chạy.
- Dùng key test riêng, không được trust trong production.
- Che token, cookie, authorization code, verifier và assertion trong log.
- Không đưa token vào test report, screenshot hoặc CI artifact.
- Giới hạn quyền của tài khoản test và thu hồi sau khi hoàn tất.
- Có kiểm tra để bảo đảm test fixture không chứa credential thật.

Nếu cần kiểm tra logout/revocation, dùng token test có TTL và quyền tối thiểu. Đừng để test race làm thu hồi grant hoặc khóa tài khoản thật.

## Ví dụ: portal web mở nhiều tab

Một người dùng mở Portal ở hai tab. Cả hai tab dùng cùng BFF session cookie:

1. Tab A bắt đầu OIDC login và tạo transaction A.
2. Tab B bắt đầu login do người dùng mở lại portal; backend tạo transaction B riêng.
3. Callback B về trước và hoàn tất transaction B.
4. Callback A về sau; backend tìm transaction A và xác minh nonce/verifier của A.
5. Access token hết hạn; cả hai tab gọi API gần như đồng thời.
6. BFF chỉ thực hiện một refresh cho grant/session; request còn lại chờ hoặc dùng access token mới.
7. Người dùng logout ở Tab A; BFF vô hiệu hóa session và xóa cookie.
8. Tab B nhận thông báo session ended; nếu tab không nhận message, request tiếp theo vẫn bị backend từ chối.
9. Refresh response đến muộn không được tạo lại session.

Kiểm thử phải chứng minh không có callback trộn, không có refresh replay do hai tab, và logout có hiệu lực ở backend dù tab B vẫn mở.

## Ví dụ: người dùng đăng nhập trên điện thoại và máy tính

Một người dùng đăng nhập cùng tài khoản trên điện thoại A và máy tính B. Mỗi lần đăng nhập có device session/grant riêng:

1. A và B nhận token riêng theo client/session và policy.
2. A refresh token; B không bị thay đổi trạng thái.
3. Người dùng mở trang quản lý thiết bị trên B và thu hồi A.
4. Authorization server thu hồi grant/refresh token của A.
5. Backend cập nhật trạng thái session A; API từ chối request mới từ A theo cơ chế revocation đã thiết kế.
6. B tiếp tục hoạt động nếu policy không yêu cầu logout all sessions.
7. Nếu người dùng chọn logout mọi thiết bị, cả A và B bị vô hiệu hóa.

Test cần phân biệt revoke one device với revoke all sessions. Không để một thao tác có nhãn “đăng xuất thiết bị này” vô tình thu hồi mọi grant của tài khoản.

## Những lỗi thường gặp

- Dùng một state, nonce hoặc PKCE verifier chung cho mọi tab.
- Lưu một pending transaction duy nhất rồi ghi đè khi tab mới bắt đầu login.
- Xử lý callback bằng transaction mới nhất thay vì state tương ứng.
- Không đánh dấu callback/code đã dùng một cách nguyên tử.
- Cho hai tab cùng refresh một refresh token đã rotation.
- Dùng BroadcastChannel để phát access token hoặc refresh token.
- Xem localStorage event như một distributed lock chắc chắn.
- Retry refresh token cũ sau khi response có thể đã bị mất.
- Để refresh response đến muộn khôi phục session sau logout.
- Chỉ xóa cookie phía browser mà không vô hiệu hóa session server-side.
- Cho rằng logout RP đồng nghĩa logout OP và revoke mọi token.
- Dùng một refresh token chung cho nhiều thiết bị dù cần thu hồi riêng.
- Thu hồi một thiết bị nhưng không kiểm tra phạm vi grant/token family.
- Không ngăn response/cache của principal cũ ghi đè trạng thái tài khoản mới.
- Dùng sleep cố định thay cho barrier khiến concurrency test không ổn định.
- Chạy test replay/rotation bằng credential production.

## Checklist kiểm thử

- [ ] Mỗi authorization transaction có state, nonce và PKCE verifier riêng.
- [ ] Pending transaction được lưu theo state và có TTL.
- [ ] Callback đảo thứ tự vẫn dùng đúng transaction.
- [ ] Callback lặp, state sai/hết hạn và code đã dùng bị từ chối.
- [ ] Nhiều tab dùng chung cookie không làm trộn transaction hoặc principal.
- [ ] Session ID/security context được xoay khi đăng nhập hoặc đổi tài khoản theo policy.
- [ ] Refresh token rotation được tuần tự hóa giữa các tab dùng chung grant.
- [ ] Tab chờ đọc lại token state sau khi lấy lock.
- [ ] Response refresh cũ không ghi đè token mới hoặc khôi phục session đã logout.
- [ ] Timeout sau khi token endpoint tiêu thụ refresh token được xử lý theo policy provider.
- [ ] Logout ở một tab làm backend session mất hiệu lực và các tab khác cập nhật.
- [ ] Front-channel/back-channel logout chỉ ảnh hưởng session đúng phạm vi.
- [ ] Mỗi thiết bị có session/grant riêng nếu yêu cầu thu hồi độc lập.
- [ ] Revoke one device và revoke all sessions được kiểm thử riêng.
- [ ] Account switch/tenant switch không trộn cache, token hoặc response cũ.
- [ ] Concurrency test dùng barrier/fake clock thay vì sleep ngẫu nhiên.
- [ ] Log/test report không chứa token, cookie, code, verifier hoặc private key.
- [ ] Mọi test dùng credential và dữ liệu tổng hợp của môi trường test.

## Tự kiểm tra

1. Vì sao mỗi tab cần authorization transaction riêng dù các tab dùng chung session cookie?
2. Callback A đến sau callback B phải tìm state và PKCE verifier như thế nào?
3. Refresh token rotation tạo race condition gì khi hai tab dùng chung một grant?
4. Vì sao BroadcastChannel phù hợp để thông báo trạng thái nhưng không nên dùng để gửi token?
5. Cần xử lý ra sao nếu token endpoint đã xoay refresh token nhưng response bị mất?
6. Vì sao response refresh đến muộn không được cập nhật session sau logout?
7. RP logout, OP logout và token revocation khác nhau như thế nào?
8. Vì sao nên tách device session/grant nếu cần thu hồi riêng từng thiết bị?
9. Khi đổi tài khoản, làm sao ngăn response hoặc cache của principal cũ chảy sang principal mới?
10. Làm thế nào tạo concurrency test ổn định mà không phụ thuộc sleep cố định?

Người học nắm vững bài này khi có thể thiết kế bộ kiểm thử cho nhiều tab và nhiều thiết bị, phát hiện callback/refresh/logout race, xác minh phạm vi session và revocation, đồng thời chứng minh trạng thái cũ không thể ghi đè hoặc truy cập sau khi người dùng đổi tài khoản, tenant hay thiết bị.
