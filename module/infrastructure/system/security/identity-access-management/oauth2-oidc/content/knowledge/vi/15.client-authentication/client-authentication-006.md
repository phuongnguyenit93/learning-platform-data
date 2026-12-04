# Client công khai sử dụng PKCE khác client bí mật

Trong OAuth 2.0, client là ứng dụng yêu cầu authorization server cấp token để truy cập tài nguyên. Client có thể là ứng dụng web, SPA, ứng dụng mobile, chương trình desktop hoặc một dịch vụ chạy trên máy chủ. Một khác biệt bảo mật quan trọng là **public client** và **confidential client**: public client không thể giữ thông tin xác thực của ứng dụng một cách bí mật, còn confidential client có môi trường phía máy chủ đủ khả năng bảo vệ credential.

PKCE (Proof Key for Code Exchange) bổ sung bằng chứng rằng bên đổi authorization code đang giữ verifier được tạo ở đầu giao dịch. PKCE đặc biệt cần thiết cho public client vì client không có client secret đáng tin cậy. Tuy nhiên, PKCE không phải một loại client authentication và cũng không biến public client thành confidential client. Confidential client vẫn phải xác thực bằng phương thức đã đăng ký tại token endpoint, đồng thời nên dùng PKCE trong Authorization Code Flow để tăng bảo vệ.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, việc phân biệt hai loại client giúp chọn đúng luồng OAuth/OIDC, bảo vệ authorization code và quản lý credential theo môi trường thực thi. Các nguyên tắc dưới đây áp dụng chung cho web, SPA, mobile và service, không phụ thuộc Java hay Spring Security.

## Public client và confidential client

Loại client được xác định bởi khả năng thực tế bảo vệ credential, không phải tên nền tảng hoặc nhãn do nhóm phát triển tự đặt.

| Đặc điểm | Public client | Confidential client |
|---|---|---|
| Khả năng giữ bí mật | Không thể bảo vệ một credential tĩnh dùng chung khỏi người sử dụng hoặc người kiểm soát thiết bị | Có môi trường được kiểm soát để lưu credential an toàn, thường là backend hoặc workload server |
| Ví dụ thường gặp | SPA chạy trong trình duyệt, ứng dụng mobile cài trên thiết bị người dùng, ứng dụng desktop phân phối rộng | Web app có backend, API gateway hoặc service backend được quản trị |
| Client ID | Là định danh công khai, không phải bí mật | Cũng là định danh; không thay thế credential xác thực |
| Client secret | Không thể dùng secret nhúng trong ứng dụng như bằng chứng đáng tin cậy | Có thể dùng secret nếu lưu trữ và xoay vòng an toàn; có thể chọn phương thức mạnh hơn |
| Authorization Code Flow | Dùng PKCE để ràng buộc code với giao dịch của client | Xác thực client tại token endpoint và nên dùng PKCE bổ sung |
| Credential lưu ở đâu? | Tránh lưu shared secret; bảo vệ verifier và token theo khả năng nền tảng | Lưu trong secret manager, HSM, kho khóa hoặc môi trường server được kiểm soát |

Một SPA vẫn là public client dù mã JavaScript được minify hoặc obfuscate. Người dùng có thể tải mã về, xem bundle, kiểm tra request hoặc trích xuất chuỗi được nhúng trong ứng dụng. Tương tự, ứng dụng mobile có thể bị phân tích gói cài đặt hoặc chạy trên thiết bị đã bị kiểm soát. Một chuỗi được gọi là client secret nhưng được đóng gói trong ứng dụng không còn là bí mật.

Ngược lại, một web application có backend có thể là confidential client nếu backend giữ credential và thực hiện trao đổi token ở phía server. Trình duyệt chỉ tương tác với ứng dụng qua session cookie; nó không cần biết client secret hoặc refresh token.

## Client ID không phải client secret

Client ID nhận diện một client đã đăng ký tại authorization server. Giá trị này thường xuất hiện trong authorization request, cấu hình ứng dụng và log đã được làm sạch. Việc người khác biết client ID không đủ để chứng minh họ là client hợp lệ.

Client secret là credential dùng để xác thực confidential client. Nếu một ứng dụng nhúng secret trong mã nguồn phân phối cho người dùng, mọi bản cài đặt đều có thể chứa cùng một credential. Kẻ tấn công có thể trích xuất secret và giả mạo client. Vì vậy:

- Không đặt client secret trong mã JavaScript của SPA, ứng dụng mobile, desktop client hoặc repository công khai.
- Không coi obfuscation, mã hóa bằng khóa nằm cùng ứng dụng hoặc biến môi trường phía trình duyệt là cách bảo vệ secret.
- Chỉ dùng client secret khi thành phần giữ secret là backend được kiểm soát; giới hạn quyền, luân chuyển và thu hồi khi có sự cố.
- Ưu tiên xác thực bằng khóa bất đối xứng hoặc chứng thư khi phù hợp, chẳng hạn private_key_jwt hoặc mutual TLS.
- Không ghi client secret, assertion, private key hoặc token vào log, crash report và hệ thống phân tích.

## PKCE bảo vệ authorization code như thế nào?

Trong Authorization Code Flow, authorization server trả authorization code về redirect URI. Client đổi code tại token endpoint để nhận token. Nếu code bị chặn hoặc bị chèn vào callback của một giao dịch khác, kẻ tấn công có thể tìm cách đổi code thay client hợp lệ.

PKCE tạo một cặp giá trị cho từng giao dịch:

- **code_verifier**: chuỗi ngẫu nhiên do client tạo và giữ lại. Verifier phải có entropy đủ mạnh; RFC 7636 quy định độ dài từ 43 đến 128 ký tự trong tập ký tự cho phép.
- **code_challenge**: giá trị dẫn xuất từ verifier, được gửi trong authorization request.
- **code_challenge_method**: phương thức dẫn xuất. Nên dùng S256.

Với S256, phép tính là:

~~~
code_challenge = BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))
~~~

Client gửi challenge đến authorization endpoint, nhưng giữ verifier ở phía mình. Khi đổi code, client gửi verifier đến token endpoint. Authorization server tính challenge từ verifier và so sánh với challenge đã lưu cùng authorization code. Nếu không khớp, server từ chối cấp token.

Nhờ đó, người chỉ đánh cắp được authorization code mà không có verifier tương ứng sẽ không thể đổi code thành token. Verifier phải được tạo mới cho mỗi giao dịch, gắn với đúng state/session và xóa sau khi hoàn tất hoặc thất bại. Không gửi verifier qua front-channel, không đặt nó trong URL và không ghi vào log.

## Authorization Code Flow với public client

Public client không xác thực bằng một client secret nhúng trong ứng dụng. Với Authorization Code Flow, PKCE là cơ chế chứng minh client đang giữ verifier của giao dịch đã khởi tạo.

Quy trình khái quát:

1. Ứng dụng tạo verifier ngẫu nhiên và challenge S256.
2. Ứng dụng tạo state ngẫu nhiên; với OIDC, tạo thêm nonce nếu cần ràng buộc ID token.
3. Ứng dụng chuyển người dùng đến authorization endpoint với client ID, redirect URI, scope, response type code, state, nonce và PKCE challenge.
4. Authorization server xác thực người dùng, xử lý consent và trả authorization code về redirect URI đã đăng ký.
5. Client kiểm tra state và nhận code từ callback.
6. Client gửi code, redirect URI, client ID và verifier đến token endpoint qua TLS.
7. Authorization server xác minh code, redirect URI, client, PKCE verifier và các điều kiện liên quan trước khi phát hành token.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Public client
    participant AS as Authorization server
    C->>C: Tạo verifier và challenge S256
    C->>U: Chuyển hướng với client_id, state, challenge
    U->>AS: Authorization request
    AS->>U: Xác thực và consent
    AS-->>U: Redirect về callback với code và state
    U-->>C: Callback
    C->>C: Kiểm tra state
    C->>AS: Token request với code và verifier
    AS->>AS: So khớp PKCE challenge
    AS-->>C: Token response nếu hợp lệ
~~~

PKCE không thay thế state. State giúp client liên kết callback với giao dịch đang chờ và chống CSRF hoặc nhầm lẫn phản hồi. Với OIDC, nonce được kiểm tra trong ID token để ràng buộc kết quả xác thực với request. Mỗi giá trị có mục đích riêng.

## Authorization Code Flow với confidential client

Confidential client có backend được kiểm soát và phải xác thực tại token endpoint bằng phương thức đã đăng ký. Client secret hoặc khóa riêng không được gửi đến trình duyệt và không được đặt trong ứng dụng mobile.

Quy trình vẫn dùng Authorization Code Flow. Client tạo PKCE verifier/challenge, gửi challenge trong authorization request, nhận code ở callback và đổi code tại token endpoint. Điểm khác là token request có thêm bước client authentication:

1. Backend tạo verifier và challenge, gắn chúng với session đăng nhập.
2. Backend chuyển trình duyệt đến authorization endpoint.
3. Authorization server trả code về callback của backend.
4. Backend kiểm tra state và đổi code bằng verifier.
5. Backend xác thực client bằng phương thức đã đăng ký, ví dụ client_secret_basic, private_key_jwt hoặc mutual TLS.
6. Authorization server kiểm tra cả client authentication và PKCE trước khi cấp token.

PKCE và client authentication bảo vệ hai điều khác nhau. Client authentication chứng minh credential của client đã đăng ký. PKCE chứng minh bên đổi code đang giữ verifier gắn với authorization request. Dùng cả hai tạo nhiều lớp bảo vệ và giảm nguy cơ code bị đánh cắp hoặc chèn.

## Các phương thức xác thực confidential client

Authorization server và client thống nhất phương thức xác thực trong client registration. Một số lựa chọn phổ biến:

| Phương thức | Cách hoạt động | Lưu ý bảo mật |
|---|---|---|
| client_secret_basic | Client gửi client ID và secret qua HTTP Basic tại token endpoint | Chỉ dùng qua TLS; lưu secret trong kho bảo mật, giới hạn quyền và xoay vòng |
| client_secret_post | Client gửi client ID và secret trong body form | Ít được ưu tiên vì secret dễ xuất hiện trong log hoặc hệ thống ghi nhận body |
| private_key_jwt | Client ký JWT assertion bằng private key; OP xác minh bằng public key đã đăng ký | Bảo vệ private key, kiểm tra audience, thời hạn, jti và chống phát lại assertion |
| mutual TLS | Client chứng minh sở hữu private key tương ứng chứng thư TLS đã đăng ký | Quản lý vòng đời chứng thư, khóa và binding giữa token với chứng thư |

Không phải mọi authorization server đều hỗ trợ tất cả phương thức. Client phải dùng đúng phương thức đăng ký và metadata/tài liệu của OP. Không tự chuyển sang phương thức yếu hơn khi xác thực thất bại.

Client secret không nên được xem là cách duy nhất để xác thực confidential client. Khóa bất đối xứng giúp tránh chia sẻ một secret tĩnh giữa nhiều hệ thống; mutual TLS có thể ràng buộc kết nối và token với chứng thư. Dù dùng phương thức nào, credential vẫn cần quản lý vòng đời, quyền truy cập và quy trình xử lý khi bị lộ.

## PKCE không biến public client thành confidential client

PKCE chỉ ràng buộc authorization code với verifier của giao dịch. Nó không tạo ra bí mật dài hạn cho ứng dụng và không chứng minh danh tính client theo cách client authentication làm.

Các nhận định sau cần phân biệt:

- Public client dùng PKCE vẫn là public client; client ID vẫn có thể quan sát được và không phải credential.
- Confidential client xác thực tại token endpoint vẫn nên dùng PKCE để bảo vệ authorization code.
- Không thể thay client secret bị lộ bằng một verifier cố định; verifier phải ngẫu nhiên và mới cho từng giao dịch.
- Không được dùng cùng verifier giữa nhiều phiên hoặc lưu verifier lâu dài để tái sử dụng.
- PKCE không bảo vệ access token hoặc refresh token sau khi chúng đã được cấp nếu token bị đánh cắp từ bộ nhớ, thiết bị hoặc log.
- PKCE không thay thế redirect URI chính xác, HTTPS, state, xác minh ID token hoặc kiểm tra quyền tại resource server.

## Chọn mô hình theo nền tảng

| Nền tảng/kiến trúc | Phân loại thường gặp | Thiết kế khuyến nghị |
|---|---|---|
| SPA chạy hoàn toàn trong trình duyệt | Public client | Authorization Code + PKCE S256; cân nhắc BFF để giữ token ở backend và giảm token exposure trong trình duyệt |
| Ứng dụng mobile | Public client | Authorization Code + PKCE qua trình duyệt hệ thống; dùng redirect URI được đăng ký, ưu tiên claimed HTTPS links khi nền tảng hỗ trợ |
| Ứng dụng desktop phân phối cho người dùng | Public client | Authorization Code + PKCE; không nhúng shared client secret |
| Web app có backend | Confidential client | Authorization Code + PKCE; backend xác thực tại token endpoint và giữ token phía server |
| API gateway hoặc backend service | Confidential client | Dùng phương thức client authentication phù hợp; khi thực hiện Authorization Code Flow, vẫn dùng PKCE |
| Service-to-service không có người dùng | Confidential client | Thường dùng Client Credentials hoặc cơ chế workload identity phù hợp; xác thực client bằng credential được bảo vệ |

Phân loại dựa trên nơi credential được bảo vệ. Một ứng dụng có giao diện web nhưng mọi thao tác OAuth đều chạy ở backend có thể dùng confidential client. Một ứng dụng desktop cài trên máy chủ của doanh nghiệp vẫn có thể là public client nếu người dùng kiểm soát môi trường và có thể trích xuất credential.

## Client Credentials không phải Authorization Code Flow

Client Credentials Grant thường được dùng khi service truy cập API bằng danh tính workload, không có người dùng cuối tham gia authorization request. Trong trường hợp này, service xác thực trực tiếp với token endpoint bằng phương thức client authentication được đăng ký và nhận access token.

PKCE được thiết kế cho Authorization Code Flow, nơi authorization code được trả qua redirect và sau đó đổi tại token endpoint. Client Credentials không có authorization code để ràng buộc, nên không dùng cặp code_challenge/code_verifier như trong Authorization Code Flow. Service vẫn phải bảo vệ client credential, giới hạn scope/audience và bảo vệ access token.

Không dùng Client Credentials để giả lập người dùng hoặc bỏ qua consent trong một luồng cần quyền đại diện người dùng. Nếu service cần hành động thay mặt người dùng, kiến trúc phải xác định rõ cơ chế delegation/token exchange và chính sách tương ứng.

## Quản lý credential và vòng đời client

Đối với confidential client:

- Lưu secret hoặc private key trong secret manager, HSM hoặc kho khóa được kiểm soát.
- Cấp quyền truy cập tối thiểu cho workload cần dùng credential.
- Xoay vòng secret/chứng thư/khóa theo chính sách; hỗ trợ giai đoạn chuyển tiếp khi OP cho phép.
- Thu hồi credential cũ ngay khi nghi ngờ bị lộ hoặc client bị ngừng hoạt động.
- Tách credential giữa development, staging và production; không dùng một secret cho mọi môi trường.
- Theo dõi lần xác thực client thất bại và hoạt động bất thường mà không ghi giá trị credential.

Đối với public client:

- Không tạo shared client secret giả định là bí mật.
- Dùng PKCE S256 cho Authorization Code Flow và verifier riêng từng giao dịch.
- Bảo vệ token trong bộ nhớ/kho lưu trữ phù hợp với nền tảng.
- Hạn chế scope và audience; dùng access token thời hạn phù hợp.
- Với refresh token, áp dụng rotation hoặc sender constraint theo chính sách của OP và hướng dẫn bảo mật hiện hành.
- Cập nhật client registration và redirect URI khi ứng dụng đổi domain, package hoặc nền tảng.

## Các lỗi triển khai thường gặp

- Nhúng client secret vào SPA hoặc ứng dụng mobile rồi coi đó là confidential client.
- Dùng client ID như thể đó là bằng chứng xác thực.
- Cho rằng PKCE thay thế client authentication đối với confidential client.
- Bỏ PKCE vì confidential client đã có secret.
- Dùng PKCE với phương thức plain khi S256 được hỗ trợ.
- Tái sử dụng verifier hoặc tạo verifier từ giá trị cố định.
- Không kiểm tra state ở callback hoặc không gắn verifier với đúng giao dịch.
- Đổi code mà không kiểm tra redirect URI theo yêu cầu của authorization server.
- Dùng client_secret_post không cần thiết hoặc ghi request body chứa secret vào log.
- Dùng Client Credentials cho hành động cần danh tính và consent của người dùng.
- Dùng chung credential giữa nhiều môi trường hoặc nhiều client registration.
- Cho rằng PKCE bảo vệ token sau khi token đã được phát hành.

## Ví dụ: cùng một sản phẩm có SPA và backend

Một sản phẩm quản lý dự án có giao diện SPA và backend API. Có hai cách tổ chức:

**SPA tự làm OAuth:** SPA đăng ký như public client, dùng Authorization Code + PKCE S256. Trình duyệt nhận callback, kiểm tra state, đổi code bằng verifier và bảo vệ token theo khả năng của trình duyệt. Không có client secret trong bundle. Thiết kế phải giảm nguy cơ XSS và token bị đọc từ môi trường JavaScript.

**Backend-for-frontend (BFF):** Trình duyệt chỉ làm việc với BFF qua session cookie được bảo vệ. BFF đăng ký như confidential client, thực hiện Authorization Code + PKCE ở phía server và xác thực client tại token endpoint. Access token và refresh token được giữ ở backend; trình duyệt không trực tiếp nhận chúng. BFF vẫn cần bảo vệ CSRF cho cookie session, kiểm tra quyền người dùng và không trở thành proxy cho mọi URL tùy ý.

Hai mô hình có bề mặt rủi ro khác nhau. Việc chọn mô hình cần xét năng lực vận hành, loại dữ liệu, yêu cầu trải nghiệm và khả năng bảo vệ backend. Dù chọn cách nào, không được dựa vào secret nhúng trong SPA để phân loại client là confidential.

## Tự kiểm tra

1. Vì sao SPA và ứng dụng mobile thường là public client dù có thể chứa một chuỗi gọi là client secret?
2. Client ID khác client secret như thế nào?
3. PKCE chứng minh điều gì khi client đổi authorization code? Nó có thay thế client authentication không?
4. Vì sao confidential client nên dùng PKCE cùng với client authentication?
5. Nêu hai phương thức xác thực confidential client ngoài client_secret_basic và rủi ro cần quản lý.
6. Vì sao Client Credentials không sử dụng PKCE theo cách của Authorization Code Flow?
7. Khi nào BFF giúp giảm rủi ro token trong SPA và backend phải chịu trách nhiệm bảo vệ những credential nào?

Người học nắm vững bài này khi có thể phân loại client dựa trên khả năng giữ bí mật, mô tả đúng vai trò của PKCE và client authentication, lựa chọn phương thức phù hợp với từng nền tảng và chỉ ra các credential cần bảo vệ trong suốt vòng đời.
