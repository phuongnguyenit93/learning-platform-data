# Deep link, khởi động lại ứng dụng và khôi phục giao dịch

## 1. Mục tiêu và phạm vi

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Bài này tập trung vào việc đưa người dùng từ ứng dụng mobile sang trình duyệt hệ thống để đăng nhập, rồi chuyển kết quả authorization trở lại ứng dụng qua deep link. Luồng này có thể bị gián đoạn khi hệ điều hành tạm dừng hoặc hủy process, người dùng chuyển ứng dụng, thiết bị thiếu mạng hoặc callback được gửi lặp.

Ứng dụng cần khôi phục đúng giao dịch đang chờ mà không nhầm callback với một giao dịch khác, không chấp nhận authorization code bị phát lại và không làm lộ PKCE verifier. Trạng thái giao dịch phải được lưu đủ bền vững để xử lý app restart, nhưng credential nhạy cảm phải được bảo vệ và xóa ngay khi không còn cần.

Sau bài học, người học có thể:

- Phân biệt verified app/universal links với custom URI schemes.
- Chọn redirect URI phù hợp cho native app và ràng buộc nó với client registration.
- Giải thích vai trò của state, nonce và PKCE trong authorization transaction.
- Lưu và khôi phục transaction khi app bị suspend hoặc process bị hệ điều hành hủy.
- Xử lý callback trùng, callback sai, callback đến muộn và nhiều login song song.
- Thiết kế trạng thái token exchange để tránh gửi lại authorization code một cách mù quáng.
- Bảo vệ code verifier, authorization code và token trong secure storage.
- Kiểm thử deep link, app restart, process death, network failure và các tình huống tấn công.

Phạm vi là giao thức và kiến trúc bảo mật tổng quát cho ứng dụng native/mobile. Có thể liên hệ tới iOS Universal Links, Android App Links hoặc custom URI scheme, nhưng bài không phụ thuộc framework hay ngôn ngữ cụ thể. Không sử dụng hướng dẫn riêng cho Java, Spring hoặc Spring Security.

## 2. Vì sao ứng dụng mobile cần deep link trong OIDC?

Ứng dụng native không nên hiển thị trang đăng nhập của authorization server trong một webview do ứng dụng tự kiểm soát. Best practice cho native app là dùng external user-agent, thường là browser hệ thống, để người dùng xác thực với OP/authorization server. Native app là public client: không nhúng client secret dùng chung vào binary và không coi client_id là bí mật. Authorization server dựa vào PKCE cùng các kiểm tra redirect/client registration phù hợp để bảo vệ luồng code.

Luồng Authorization Code với PKCE có dạng:

1. Ứng dụng tạo một giao dịch đăng nhập mới.
2. Ứng dụng sinh state, nonce và cặp PKCE code_verifier/code_challenge.
3. Ứng dụng mở browser hệ thống tới authorization endpoint.
4. Người dùng xác thực và cấp consent nếu cần.
5. Authorization server chuyển browser về redirect URI đã đăng ký, mang theo authorization code và state hoặc thông tin lỗi.
6. Hệ điều hành định tuyến URI tới ứng dụng đã đăng ký xử lý callback.
7. Ứng dụng kiểm tra callback, đối chiếu state và đổi code tại token endpoint bằng code_verifier.
8. Ứng dụng xác minh ID token nếu có OIDC, sau đó lưu token/session theo chính sách an toàn.

Deep link là cơ chế chuyển kết quả từ browser sang app. Nó không xác minh người dùng, không thay PKCE và không tự chứng minh callback là hợp lệ. Mọi dữ liệu nhận từ deep link phải được xem là đầu vào không tin cậy cho tới khi transaction và response được kiểm tra.

## 3. Các loại redirect URI cho native app

OAuth 2.0 for Native Apps (RFC 8252) mô tả những cách dùng redirect URI phù hợp cho native app. Ba nhóm thường gặp:

| Cách định tuyến | Ví dụ minh họa | Đặc điểm |
|---|---|---|
| Claimed HTTPS URI | https://login.example.com/mobile/callback | Domain được liên kết với app qua cơ chế xác minh của nền tảng; thường là lựa chọn tốt khi có thể triển khai |
| Private-use/custom URI scheme | com.example.product:/oauth2redirect | App đăng ký scheme riêng; có nguy cơ ứng dụng khác đăng ký cùng scheme hoặc chiếm callback |
| Loopback interface | http://127.0.0.1:51004/callback | Thường phù hợp hơn với ứng dụng desktop/native chạy local listener; cần port và binding an toàn |

Ứng dụng mobile nên ưu tiên claimed HTTPS URI khi nền tảng và authorization server hỗ trợ. Custom URI scheme có thể cần thiết trong một số hệ sinh thái hoặc trường hợp triển khai, nhưng phải kết hợp PKCE và kiểm tra callback nghiêm ngặt.

Không tự chọn redirect URI tùy ý tại runtime. URI phải được đăng ký và so khớp theo quy tắc của authorization server. Không dùng wildcard rộng hoặc kiểm tra prefix sơ sài.

## 4. Verified App Links và Universal Links

Claimed HTTPS links cho phép một domain chứng minh mối liên kết với ứng dụng được cài trên thiết bị. Tên gọi khác nhau theo nền tảng, chẳng hạn Android App Links và Apple Universal Links. Việc xác minh thường dựa trên file association được phục vụ từ domain qua HTTPS và khai báo app identifier/package tương ứng; domain, app signing identity và đường dẫn callback phải được quản lý như một phần của cấu hình redirect.

Khái niệm chung:

1. Tổ chức kiểm soát domain HTTPS.
2. Domain công bố một file association theo định dạng của nền tảng.
3. Ứng dụng khai báo domain và đường dẫn callback được phép xử lý.
4. Hệ điều hành xác minh quan hệ giữa domain và ứng dụng.
5. Khi người dùng mở link phù hợp, hệ điều hành có thể chuyển link trực tiếp tới app đã xác minh.

Ưu điểm so với custom scheme:

- Giảm nguy cơ một ứng dụng khác đăng ký cùng scheme và nhận callback.
- Domain có thể được kiểm soát bởi tổ chức phát hành ứng dụng.
- Link có thể mở trang web dự phòng nếu app không được cài, tùy cấu hình nền tảng.
- Người dùng và hệ điều hành có cơ chế xác định app được liên kết với domain.

Verified link không loại bỏ nhu cầu xác minh OAuth response. Link có thể được gửi thủ công, được mở từ nguồn khác hoặc chứa tham số bị sửa đổi. Ứng dụng vẫn phải kiểm tra state, issuer, authorization code, transaction expiry và PKCE.

## 5. Custom URI scheme và nguy cơ callback interception

Custom URI scheme là scheme do ứng dụng đăng ký, ví dụ:

    com.example.product:/oauth2redirect

Một thiết bị có thể có nhiều ứng dụng cùng khai báo xử lý một scheme. Hệ điều hành hoặc nền tảng có thể có hành vi lựa chọn handler khác nhau; một ứng dụng độc hại có thể cố đăng ký scheme giống ứng dụng thật để nhận authorization response.

Nếu attacker chặn được authorization code, PKCE vẫn là lớp bảo vệ quan trọng: attacker không có code_verifier nên không thể đổi code thành token. Tuy nhiên, callback interception vẫn có thể gây từ chối dịch vụ, rò rỉ metadata hoặc khai thác lỗi triển khai nếu ứng dụng không ràng buộc transaction đúng cách.

Biện pháp:

- Ưu tiên claimed HTTPS redirect URI khi có thể.
- Nếu dùng custom scheme, dùng scheme có tính duy nhất gắn với tổ chức/ứng dụng và đăng ký chính xác.
- Dùng Authorization Code Flow với PKCE, method S256.
- Sinh verifier ngẫu nhiên đủ mạnh và giữ bí mật trong ứng dụng.
- Không dùng implicit flow để đưa access token trực tiếp qua URI.
- Không xử lý token hoặc code chỉ dựa vào việc callback có đúng scheme.
- Giới hạn callback path và kiểm tra host/path/scheme theo cấu hình.

PKCE giảm tác động của việc đánh cắp authorization code; nó không bảo vệ code_verifier nếu verifier bị lộ hoặc ứng dụng có XSS/mã độc đọc được secure storage.

## 6. Ràng buộc redirect URI

Redirect URI là một phần của client registration và authorization transaction. Authorization server phải kiểm tra URI trong authorization request theo URI đã đăng ký cho client.

Ứng dụng cần:

- Dùng URI chính xác đã cấu hình cho môi trường và client hiện tại.
- Không chấp nhận callback host hoặc path do dữ liệu bên ngoài tự chỉ định.
- Không tự động chuyển hướng tới URL nằm trong tham số callback.
- Không xử lý một URI có scheme/host/path tương tự nhưng không khớp chính sách.
- Không để development redirect URI được bật trong production nếu không cần.
- Kiểm tra URI scheme, host, path và port theo loại redirect URI đã đăng ký.

Với custom scheme, cách so khớp redirect URI có thể tuân theo quy tắc riêng của RFC 8252 và authorization server. Không tự chuẩn hóa hoặc thay đổi URI theo cách làm hai URI khác nhau trở thành một.

## 7. State, nonce và PKCE trong giao dịch mobile

Ba giá trị này có vai trò khác nhau:

| Giá trị | Sinh bởi | Dùng để | Bảo vệ chính |
|---|---|---|---|
| state | Native app/client | Đối chiếu authorization response với transaction đang chờ | CSRF, callback mix-up và ghép nhầm giao dịch |
| nonce | OIDC client | Đối chiếu claim nonce trong ID token với authentication request | ID token injection/replay trong OIDC |
| code_verifier | OAuth client | Gửi tại token endpoint để đổi authorization code | Authorization code interception |

Client tạo code_challenge từ code_verifier bằng S256 rồi gửi challenge trong authorization request. Verifier chỉ được gửi ở token request. Không đưa verifier vào redirect URI, deep link, log hoặc analytics.

State và nonce phải được tạo bằng nguồn ngẫu nhiên mật mã, đủ khó đoán, gắn với một transaction và chỉ chấp nhận một lần. Không tái sử dụng cùng state/nonce cho nhiều lần đăng nhập.

Không dùng state thay code_verifier. Không dùng nonce để thay state. Không coi việc callback tới đúng app là bằng chứng các giá trị này hợp lệ.

## 8. Lưu transaction trước khi mở browser

Ứng dụng phải lưu transaction trước khi chuyển sang browser ngoài app. Nếu chỉ giữ transaction trong biến RAM, hệ điều hành có thể hủy process và làm mất state, nonce hoặc code_verifier trước khi callback quay về.

Một record khái niệm:

    pending_auth_transaction:
      transaction_id
      state_hash
      nonce
      code_verifier_encrypted
      issuer
      client_id
      redirect_uri
      created_at
      expires_at
      status
      version

Chỉ lưu dữ liệu cần thiết. Code verifier là bí mật cần bảo vệ; có thể mã hóa khi lưu và dùng secure storage do nền tảng cung cấp. State có thể được lưu dạng hash để đối chiếu, miễn ứng dụng vẫn có thể kiểm tra callback một cách an toàn.

Không lưu access token hoặc refresh token trong pending transaction. Chúng chỉ xuất hiện sau khi token exchange thành công và cần được lưu trong kho credential riêng.

### 8.1. Gắn transaction với issuer và client

Nếu ứng dụng hỗ trợ nhiều OP hoặc nhiều môi trường, mỗi transaction phải lưu issuer, client ID và redirect URI đã chọn. Callback không được tự quyết định token endpoint hoặc JWKS URI bằng tham số do deep link cung cấp.

Issuer phải đến từ cấu hình tin cậy của ứng dụng hoặc lựa chọn đã được xác thực ở bước bắt đầu. Nếu hỗ trợ authorization response issuer identification, kiểm tra tham số iss theo RFC 9207. Sau khi đổi code, ID token vẫn phải được xác minh theo issuer mong đợi.

### 8.2. Nhiều giao dịch đăng nhập đồng thời

Người dùng có thể mở nhiều lần đăng nhập hoặc ứng dụng có nhiều tài khoản. Không dùng một biến toàn cục duy nhất cho state và verifier.

Mỗi transaction cần một định danh riêng, state riêng, nonce riêng và verifier riêng. Callback phải tìm đúng transaction bằng state đã xác minh, không chọn transaction “mới nhất” hoặc transaction đang đứng đầu danh sách.

## 9. App restart và process death

Ứng dụng mobile có thể bị hệ điều hành hủy process khi browser đang mở, khi bộ nhớ thấp hoặc khi người dùng chuyển ứng dụng lâu. Đây là tình huống bình thường trong vòng đời mobile, không phải lỗi hiếm.

Khi ứng dụng khởi động lại:

1. Đọc danh sách pending transaction còn hạn từ kho lưu trữ an toàn.
2. Khôi phục trạng thái transaction và kiểm tra version/status.
3. Chờ callback từ hệ điều hành hoặc xử lý callback đã được hệ điều hành chuyển tới app khi launch.
4. Đối chiếu callback với transaction đúng.
5. Nếu transaction không tồn tại, hết hạn hoặc đã hoàn tất, từ chối callback.
6. Xóa transaction khi đã hoàn tất, thất bại hoặc hết hạn.

Không khôi phục một giao dịch bằng cách tự dựng lại state hoặc verifier từ client ID, timestamp hay thông tin có thể đoán. Nếu dữ liệu cần thiết đã mất, hãy khởi tạo một authorization transaction mới.

### 9.1. Lưu bền vững có chọn lọc

Chỉ lưu trạng thái cần để tiếp tục. Một lựa chọn:

- Lưu transaction ID, state hash, issuer, client ID, redirect URI, created_at, expires_at và status.
- Lưu code_verifier trong secure storage hoặc mã hóa bằng khóa được bảo vệ bởi nền tảng.
- Không lưu credential trong log, backup không được bảo vệ hoặc shared preferences không an toàn.
- Xóa verifier sau khi token exchange hoàn tất hoặc transaction hết hạn.

Không cần lưu authorization code trước khi callback đến. Nếu callback được nhận nhưng process bị hủy trước khi exchange, ứng dụng có thể phải bắt đầu lại flow nếu code không được lưu an toàn. Không đánh đổi bảo mật bằng cách ghi code vào log hoặc nơi lưu trữ không được bảo vệ.

## 10. Xử lý deep link callback

Deep link callback là dữ liệu đầu vào từ bên ngoài. Ứng dụng cần parse theo URI parser đáng tin cậy, không tự cắt chuỗi bằng các phép tách đơn giản.

Quy trình:

1. Kiểm tra scheme, host, port và path khớp redirect URI mong đợi.
2. Parse query hoặc form parameters theo response mode đã cấu hình.
3. Kiểm tra không có tham số trùng lặp hoặc cấu trúc mơ hồ đối với state/code/error.
4. Lấy state và tìm pending transaction tương ứng.
5. Kiểm tra transaction chưa hết hạn, chưa hoàn tất và thuộc đúng issuer/client/redirect URI.
6. Kiểm tra response issuer nếu profile/OP cung cấp.
7. Nếu có error response, xử lý lỗi sau khi state được xác minh.
8. Nếu có code, chuyển transaction sang trạng thái xử lý một lần rồi đổi code bằng verifier tương ứng.
9. Xác minh token response và ID token theo OIDC/OAuth profile.
10. Chỉ sau khi token/session được lưu bền vững mới đánh dấu transaction hoàn tất.

Không hiển thị hoặc thực thi các tham số tùy ý trong callback. Không dùng deep link để mở một URL do server hoặc người gửi callback tự cung cấp nếu URL chưa được kiểm tra theo allowlist.

## 11. Chống callback replay và callback trùng

Hệ điều hành có thể chuyển cùng một deep link nhiều lần; người dùng có thể bấm lại link; nhiều activity/scene có thể nhận callback; hoặc một ứng dụng khác có thể cố gửi URI giả.

Ứng dụng cần:

- Dùng state ngẫu nhiên và transaction có trạng thái one-time.
- Chuyển transaction từ PENDING sang CALLBACK_RECEIVED/PROCESSING bằng thao tác nguyên tử.
- Từ chối callback nếu transaction đã PROCESSING, COMPLETED, FAILED hoặc EXPIRED.
- Đánh dấu callback đã nhận trước khi thực hiện side effect.
- Chỉ một worker được quyền đổi code cho transaction.
- Không tạo phiên đăng nhập từ callback trùng.
- Ghi audit reference và trạng thái, không ghi code hoặc token.

Chỉ kiểm tra state bằng phép đọc rồi sau đó mới ghi status có thể vẫn có race: hai callback đồng thời cùng đọc thấy PENDING. Cần compare-and-set hoặc transaction database để chỉ một callback thắng.

## 12. Token exchange và tính không chắc chắn khi mất response

Authorization code thường chỉ dùng một lần. Khi ứng dụng gửi code tới token endpoint, authorization server có thể đã tiêu thụ code và phát hành token dù response bị mất trên đường truyền.

Các tình huống:

- App gửi request nhưng mạng đứt trước khi server nhận.
- Server nhận và xử lý code nhưng response bị mất.
- Server trả token response nhưng app bị hệ điều hành hủy trước khi lưu token.
- App gửi lại callback và cố đổi cùng code lần thứ hai.

Nếu không biết server đã xử lý request hay chưa, không được giả định code vẫn dùng được. Gửi lại code có thể nhận invalid_grant vì code đã bị tiêu thụ; không có bảo đảm rằng retry là an toàn.

### 12.1. Trạng thái exchange

Có thể quản lý transaction bằng state machine:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| PENDING | Đã mở browser, chờ callback | Chấp nhận callback hợp lệ đúng state |
| CALLBACK_RECEIVED | Callback đã được đối chiếu với transaction | Chuẩn bị exchange |
| EXCHANGING | Token request đã bắt đầu | Không cho callback khác dùng cùng code |
| TOKENS_RECEIVED | Đã nhận token response | Lưu token set an toàn |
| COMPLETED | Token/session đã lưu bền vững | Xóa verifier và transaction tạm |
| FAILED | Server trả lỗi xác định hoặc response không hợp lệ | Xóa dữ liệu tạm theo policy |
| UNCERTAIN | Không biết code đã được tiêu thụ hay chưa | Không replay code; bắt đầu flow mới nếu không có recovery protocol |
| EXPIRED | Transaction hết hạn | Từ chối callback và xóa dữ liệu |

### 12.2. Nếu app bị hủy giữa token exchange

Nếu process bị hủy sau khi request có thể đã tới authorization server nhưng trước khi app lưu response, ứng dụng có thể không còn cách lấy lại token đã cấp. Trừ khi authorization server cung cấp cơ chế recovery được tài liệu hóa, cách an toàn thường là bỏ transaction cũ và khởi tạo đăng nhập mới.

Không khôi phục bằng cách gửi lại code vô hạn. Không dùng token response một phần hoặc dữ liệu cũ trong cache để tạo phiên không nhất quán.

### 12.3. Lưu token response

Khi nhận response thành công:

1. Kiểm tra response theo hợp đồng token endpoint.
2. Xác minh ID token nếu có OIDC.
3. Lưu access token, refresh token, expiry và metadata cần thiết một cách nguyên tử trong secure storage.
4. Chỉ sau khi lưu thành công mới đánh dấu transaction COMPLETED.
5. Xóa code_verifier và dữ liệu transaction tạm.

Nếu lưu thất bại sau khi token đã được cấp, đánh dấu trạng thái UNCERTAIN/RECOVERY_REQUIRED. Không giả vờ đăng nhập thành công nếu ứng dụng không thể lưu credential cần thiết.

## 13. Bảo vệ code_verifier và token trên thiết bị

Native app là public client. Không nhúng client secret dùng chung vào binary. PKCE bảo vệ authorization code bằng verifier riêng của từng transaction, nhưng verifier vẫn phải được giữ an toàn.

Thực hành:

- Dùng nguồn ngẫu nhiên mật mã để sinh verifier, state và nonce.
- Ưu tiên PKCE S256; không dùng plain nếu server hỗ trợ S256.
- Lưu verifier trong secure storage hoặc mã hóa bằng khóa được bảo vệ bởi OS.
- Giới hạn quyền đọc dữ liệu giao dịch cho đúng app/process cần thiết.
- Xóa verifier sau exchange hoặc khi transaction hết hạn.
- Lưu access/refresh token trong secure storage phù hợp; không đưa vào log, clipboard, notification hay URL.
- Không dùng backup cloud không được bảo vệ cho credential.
- Cân nhắc bảo vệ dữ liệu nhạy cảm bằng device lock/biometric theo policy, nhưng không nhầm biometric unlock với việc OP đã xác thực lại.

Secure storage giảm nguy cơ trích xuất khi thiết bị ở trạng thái khóa hoặc app không hoạt động. Nó không bảo vệ tuyệt đối khi thiết bị đã bị root/jailbreak, mã độc có quyền cao hoặc app bị instrument trong lúc chạy.

## 14. Deep link là đầu vào không tin cậy

Ứng dụng có thể nhận deep link từ browser, email, QR code, ứng dụng khác, notification hoặc người dùng nhập thủ công. Không phải link nào trỏ tới callback path cũng là callback OAuth hợp lệ.

Kiểm tra:

- Scheme/host/path/port phải khớp redirect URI đã cấu hình.
- State phải tìm được transaction đang chờ và còn hạn.
- Issuer phải khớp transaction và trust configuration.
- Chỉ chấp nhận response parameter được định nghĩa trong flow.
- Từ chối tham số trùng lặp gây parser ambiguity.
- Không tin URL tiếp theo, tenant, user ID hoặc resource ID do link tùy ý truyền.
- Không thực hiện thao tác nghiệp vụ chỉ vì app được mở bằng deep link.

Nếu ứng dụng hỗ trợ nhiều loại deep link, tách router và policy theo route. Callback OIDC nên có path riêng, không dùng chung route điều hướng nội dung không liên quan.

## 15. Error response và hủy đăng nhập

Authorization server có thể trả error thay vì code, ví dụ access_denied khi người dùng từ chối consent. Error response vẫn phải có state tương ứng với request ban đầu theo giao thức.

Ứng dụng nên:

1. Kiểm tra redirect URI và state.
2. Tìm transaction đúng.
3. Xác nhận transaction chưa hoàn tất và còn hạn.
4. Xử lý error theo danh sách mã được giao thức hỗ trợ.
5. Xóa verifier và transaction tạm sau khi kết thúc.
6. Hiển thị thông báo phù hợp, không đưa thông tin nội bộ hoặc raw callback URL vào giao diện.

Không coi một callback có error parameter nhưng thiếu state hợp lệ là kết quả của giao dịch do app khởi tạo. Có thể ghi nhận callback không hợp lệ và bỏ qua.

## 16. Nhiều tài khoản và nhiều authorization transaction

Ứng dụng có thể hỗ trợ đăng nhập nhiều tài khoản, chuyển tài khoản hoặc kết nối nhiều OP. Transaction phải được ràng buộc với ngữ cảnh tài khoản/client cụ thể.

Thiết kế:

- Mỗi transaction có ID và state riêng.
- Lưu issuer, client ID, redirect URI, nonce và verifier theo transaction.
- Không dùng một global currentVerifier cho mọi request.
- Không để callback của tài khoản A hoàn tất transaction của tài khoản B.
- Khi người dùng hủy hoặc xóa tài khoản, đánh dấu transaction liên quan là cancelled.
- Khi logout, không để callback cũ tạo lại phiên đã kết thúc.

Nếu có nhiều transaction đang chờ cùng một redirect URI, state là khóa ghép chính để tìm đúng transaction. Không dựa vào thời gian tạo gần nhất hoặc thứ tự callback.

## 17. Khôi phục sau crash: quy trình tham khảo

Khi app khởi động:

    loadPendingTransactions()
    for each transaction:
        if transaction.expired:
            mark EXPIRED
            delete verifier and temporary data
        else if transaction.status == PENDING:
            wait for matching callback
        else if transaction.status == CALLBACK_RECEIVED:
            resume only if code and verifier are safely available
        else if transaction.status == EXCHANGING:
            mark UNCERTAIN if request outcome cannot be proven
            do not replay authorization code blindly
        else if transaction.status == TOKENS_RECEIVED:
            finish secure atomic persistence if response is recoverable
        else if transaction.status in [COMPLETED, FAILED, CANCELLED]:
            delete temporary transaction data

Đây là logic khái niệm. Ứng dụng cần thiết kế cách ghi trạng thái trước và sau mỗi network side effect để biết process bị dừng ở giai đoạn nào. Nếu không thể xác định request token endpoint đã được gửi hay chưa, chọn phương án an toàn và bắt đầu giao dịch mới khi cần.

Không giữ pending transaction vô thời hạn. Đặt expiry ngắn phù hợp với thời gian authorization flow và xóa transaction hết hạn.

## 18. Ví dụ luồng end-to-end

    Native App
       |
       | tạo state, nonce, verifier
       | lưu pending transaction an toàn
       |
       | mở external user-agent
       v
    System Browser
       |
       | Authorization Code + PKCE S256
       v
    Authorization Server / OP
       |
       | user authentication + consent
       |
       | redirect URI: code + state
       v
    OS Link Dispatcher
       |
       | verified app link / custom scheme
       v
    Native App
       |
       | kiểm tra URI, state, issuer, expiry
       | atomically claim transaction
       |
       | POST code + code_verifier
       v
    Token Endpoint
       |
       | access token + ID token (+ refresh token nếu được cấp)
       v
    Native App
       |
       | validate ID token
       | atomic secure storage
       | mark transaction COMPLETED
       v
    Authenticated App Session

Nếu app process bị hủy sau khi browser mở, app khôi phục pending transaction từ secure storage. Nếu callback bị gửi trùng, chỉ một handler được claim transaction. Nếu token exchange có kết quả không rõ, không phát lại code một cách mù quáng.

## 19. Lỗi triển khai thường gặp

| Lỗi | Rủi ro | Cách xử lý |
|---|---|---|
| Dùng custom scheme phổ biến | App khác có thể đăng ký cùng scheme và chặn callback | Ưu tiên claimed HTTPS link; nếu không thể, dùng scheme riêng và PKCE |
| Tin callback chỉ vì đúng path | Deep link giả có thể đưa code/state tùy ý | Kiểm tra redirect URI, state, issuer và transaction |
| Không dùng PKCE | Code bị chặn có thể bị đổi lấy token | Bắt buộc PKCE S256 cho native public client |
| Lưu verifier trong biến RAM duy nhất | Process death làm mất transaction | Lưu transaction bền vững, bảo vệ verifier |
| Dùng một state/verifier cho nhiều login | Callback có thể bị ghép nhầm | Tạo transaction độc lập cho mỗi lần login |
| Xử lý callback nhiều lần | Code bị gửi đổi nhiều lần, race và lỗi phiên | Atomic one-time transaction claim |
| Retry code sau timeout | Code có thể đã bị tiêu thụ | Đánh dấu UNCERTAIN và không replay mù quáng |
| Lưu code/verifier trong log | Credential bị lộ qua telemetry | Redact và không log credential |
| Lưu token vào URL hoặc clipboard | Token có thể rò rỉ qua history/app khác | Dùng secure storage và truyền qua kênh phù hợp |
| Tin issuer/endpoint từ deep link | Token exchange hoặc validation bị chuyển sang server attacker | Dùng trust configuration đã lưu trong transaction |
| Không xóa transaction hết hạn | Tăng bề mặt replay và lộ dữ liệu | TTL, cleanup và one-time status |
| Callback cũ tạo lại session sau logout | Phiên đã kết thúc bị khôi phục ngoài ý muốn | Gắn transaction với session generation và trạng thái account |

## 20. Checklist triển khai

- [ ] Dùng external user-agent cho native OAuth/OIDC flow.
- [ ] Ưu tiên claimed HTTPS redirect URI đã xác minh domain-app association.
- [ ] Nếu dùng custom URI scheme, scheme đủ riêng và redirect URI được đăng ký chính xác.
- [ ] Authorization Code Flow dùng PKCE S256.
- [ ] state, nonce và code_verifier được sinh ngẫu nhiên riêng cho mỗi transaction.
- [ ] Transaction được lưu trước khi mở browser.
- [ ] Verifier được bảo vệ trong secure storage hoặc cơ chế mã hóa phù hợp.
- [ ] Transaction gắn với issuer, client ID và redirect URI đã tin cậy.
- [ ] Callback parse bằng URI parser; kiểm tra scheme/host/path/port.
- [ ] State khớp transaction đang chờ, còn hạn và chưa được sử dụng.
- [ ] Error response cũng được ràng buộc với state.
- [ ] Callback trùng được chặn bằng atomic state transition.
- [ ] Chỉ một token exchange được chạy cho một transaction.
- [ ] Không replay authorization code khi kết quả exchange không rõ.
- [ ] Token response được xác minh và lưu nguyên tử trước khi hoàn tất transaction.
- [ ] Verifier và dữ liệu tạm được xóa sau success/failure/expiry.
- [ ] Logout hoặc account removal hủy transaction đang chờ phù hợp.
- [ ] Không log authorization code, verifier, token hoặc session credential.
- [ ] Có test cho app restart, process death, duplicate callback, network timeout và link interception.

## 21. Bài tập thực hành

1. Một ứng dụng dùng custom URI scheme. Một app khác đăng ký cùng scheme và nhận authorization code. Giải thích PKCE ngăn việc đổi code như thế nào và những rủi ro còn lại.
2. Người dùng đăng nhập, browser đang mở thì hệ điều hành hủy process. Thiết kế dữ liệu cần lưu để app tiếp tục đúng transaction khi khởi động lại.
3. Hai callback giống nhau đến gần như đồng thời. Thiết kế thao tác atomic claim để chỉ một callback được đổi code.
4. App gửi code tới token endpoint nhưng bị timeout. Vì sao không nên gửi lại code ngay? Mô tả trạng thái UNCERTAIN.
5. Một deep link có host đúng nhưng state không tồn tại. App phải xử lý thế nào?
6. Ứng dụng hỗ trợ hai OP và nhận callback từ OP thứ nhất. Mô tả cách ràng buộc issuer, token endpoint và JWKS đúng transaction.
7. So sánh claimed HTTPS links với custom URI schemes về ownership, callback interception và vận hành.
8. Xây dựng test matrix cho process death trước callback, sau callback, trong token exchange và sau khi nhận token response nhưng trước khi lưu.

## 22. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Deep link | URI có thể điều hướng tới nội dung/chức năng trong ứng dụng |
| Claimed HTTPS URI | Redirect/link HTTPS được liên kết với ứng dụng qua cơ chế xác minh domain-app |
| Universal Links / App Links | Cơ chế claimed HTTPS link trên các nền tảng mobile |
| Custom URI scheme | Scheme riêng do ứng dụng đăng ký để nhận callback |
| External user-agent | Browser hoặc user-agent bên ngoài ứng dụng dùng cho OAuth/OIDC |
| Authorization code | Mã ngắn hạn, dùng một lần để đổi token |
| PKCE | Cơ chế ràng buộc code với code_verifier |
| state | Giá trị ràng buộc response với authorization transaction |
| nonce | Giá trị ràng buộc ID token với OIDC request |
| Process death | Hệ điều hành hủy process ứng dụng |
| Secure storage | Kho lưu credential có bảo vệ bởi nền tảng/khóa |
| Atomic claim | Thao tác nguyên tử để chỉ một handler nhận quyền xử lý transaction |
| UNCERTAIN | Trạng thái không biết token endpoint đã tiêu thụ code hay chưa |
| Token exchange | Đổi authorization code lấy token tại token endpoint |
| Replay | Phát lại callback, code hoặc credential đã dùng |

Deep link chỉ là đường đưa callback trở lại ứng dụng. Tính an toàn của mobile OIDC phụ thuộc vào việc ràng buộc callback với đúng redirect URI và transaction, dùng PKCE S256, lưu state/nonce/verifier an toàn và xử lý callback đúng một lần. App restart phải khôi phục trạng thái đã lưu thay vì đoán giao dịch; khi không biết authorization server đã tiêu thụ code hay chưa, không phát lại code mù quáng. Nếu không thể phục hồi an toàn, hãy bắt đầu authorization transaction mới.
