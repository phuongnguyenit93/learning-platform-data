# Profile của provider và các điểm cần kiểm tra tương thích

Một ứng dụng OAuth 2.0 hoặc OpenID Connect có thể tích hợp với nhiều authorization server (AS) hoặc OpenID Provider (OP). Dù cùng công bố hỗ trợ OAuth 2.0 hay OIDC, các provider không nhất thiết hỗ trợ cùng grant type, phương thức xác thực client, thuật toán ký, scope, định dạng token, cơ chế logout hoặc extension. Ngay cả khi hai provider triển khai cùng một RFC, cấu hình mặc định, giới hạn vận hành và cách xử lý lỗi vẫn có thể khác nhau.

Vì vậy, tích hợp provider cần một **profile tương thích**: tập hợp các khả năng đã được xác minh, các tham số cấu hình và hành vi mà client dựa vào. Profile giúp ứng dụng biết endpoint nào được dùng, luồng nào được phép, token được xác minh ra sao và những khác biệt nào cần xử lý riêng.

Profile phải phản ánh cả tiêu chuẩn giao thức lẫn hành vi thực tế đã kiểm thử. Một trường metadata công bố không thay thế kiểm thử đầu cuối; ngược lại, một hành vi tình cờ quan sát được trong sandbox cũng không phải cam kết tương thích lâu dài nếu provider không tài liệu hóa nó.

## 1. Vì sao cùng chuẩn nhưng vẫn có khác biệt?

OAuth 2.0 là framework ủy quyền. OIDC bổ sung lớp xác thực dựa trên OAuth 2.0. Các RFC xác định thông điệp và quy tắc chung, nhưng nhiều phần là tùy chọn hoặc cho phép nhiều phương thức.

Ví dụ, một provider có thể:

- Hỗ trợ Authorization Code nhưng không hỗ trợ Device Authorization Grant.
- Hỗ trợ PKCE với `S256`, trong khi một provider cũ chỉ triển khai `plain`.
- Yêu cầu `private_key_jwt` cho confidential client, còn provider khác cho phép `client_secret_basic`.
- Phát hành access token dạng JWT, opaque token hoặc cả hai tùy resource.
- Hỗ trợ introspection và revocation endpoint nhưng không công bố chúng trong metadata.
- Hỗ trợ RP-Initiated Logout nhưng không hỗ trợ Back-Channel Logout.
- Có các scope, claim, giới hạn thời hạn và chính sách refresh token riêng.
- Triển khai extension như PAR, JAR, JARM, DPoP, mTLS hoặc Token Exchange ở các mức khác nhau.

Sự khác biệt không nhất thiết là lỗi chuẩn. Client cần phân biệt:

1. **Yêu cầu bắt buộc của giao thức:** điều kiện mà một triển khai phù hợp phải tuân thủ.
2. **Khả năng tùy chọn hoặc extension:** chỉ dùng khi provider công bố và hỗ trợ.
3. **Quy ước riêng của provider:** tham số, claim, giới hạn hoặc hành vi ngoài chuẩn cần được ghi rõ.
4. **Hành vi chưa xác minh:** không được coi là một khả năng sẵn có.

Không nên suy ra hỗ trợ một tính năng chỉ từ tên sản phẩm, giao diện quản trị hoặc việc provider hỗ trợ một tính năng gần giống.

## 2. Xây dựng profile từ metadata và tài liệu provider

Bước đầu tiên là khám phá metadata của authorization server hoặc OpenID Provider. OAuth Authorization Server Metadata được định nghĩa trong RFC 8414; OIDC Discovery định nghĩa tài liệu cấu hình của OpenID Provider. Các tài liệu này công bố issuer, endpoint và một phần khả năng giao thức.

Những trường thường cần kiểm tra gồm:

| Nhóm | Trường metadata tiêu biểu | Ý nghĩa |
|---|---|---|
| Danh tính | `issuer` | Định danh issuer cần khớp với cấu hình tin cậy |
| Endpoint | `authorization_endpoint`, `token_endpoint`, `jwks_uri` | Nơi gửi authorization request, đổi token và lấy khóa công khai |
| Grant/response | `grant_types_supported`, `response_types_supported`, `response_modes_supported` | Các luồng và kiểu response được công bố |
| Client authentication | `token_endpoint_auth_methods_supported` | Phương thức xác thực client tại token endpoint |
| Ký JWT | `id_token_signing_alg_values_supported`, `token_endpoint_auth_signing_alg_values_supported` | Thuật toán ký được hỗ trợ cho các mục đích tương ứng |
| OIDC | `subject_types_supported`, `userinfo_endpoint`, `claims_supported` | Khả năng định danh subject, lấy UserInfo và claim |
| Thu hồi/trạng thái | `revocation_endpoint`, `introspection_endpoint` | Endpoint thu hồi hoặc introspection nếu được công bố |
| PKCE | `code_challenge_methods_supported` | Phương thức PKCE được công bố |
| Issuer response | `authorization_response_iss_parameter_supported` | Hỗ trợ tham số issuer theo RFC 9207 |
| DPoP | `dpop_signing_alg_values_supported` | Thuật toán ký DPoP proof được công bố |
| mTLS | `tls_client_certificate_bound_access_tokens` | Khả năng certificate-bound access token theo profile mTLS |

Tên và tập trường cụ thể phụ thuộc loại metadata. Không phải trường nào cũng xuất hiện ở mọi provider. Trường bị thiếu có nghĩa là client chưa có bằng chứng metadata về khả năng đó; cần xem tài liệu chính thức hoặc kiểm thử được provider cho phép, không tự suy diễn là có hỗ trợ.

### 2.1. Xác minh issuer và nguồn metadata

Metadata chỉ đáng tin khi được gắn với issuer dự kiến. Client cần:

- Lấy metadata qua HTTPS và xác minh chứng thư máy chủ.
- Kiểm tra `issuer` trong metadata khớp chính xác issuer đã cấu hình.
- Chỉ chấp nhận endpoint thuộc cấu hình provider tin cậy.
- Không lấy issuer hoặc URL JWKS tùy ý từ authorization response hay token để tự động khám phá một provider mới.
- Lưu nguồn, thời điểm lấy và phiên bản metadata dùng cho profile.

Không dùng kiểm tra chuỗi con để xác minh issuer. Ví dụ `https://login.example.attacker.invalid` không phải issuer `https://login.example`. Các đường dẫn tenant hoặc realm cũng có thể là một phần của issuer identifier.

### 2.2. Metadata không phải toàn bộ hợp đồng

Metadata có thể không mô tả hết các giới hạn như:

- Scope nào được cấp cho client cụ thể.
- Resource hoặc audience nào được phép yêu cầu.
- TTL thực tế của access token và refresh token.
- Quy tắc rotation, reuse detection và thu hồi token family.
- Giới hạn kích thước request, rate limit và timeout.
- Cách provider xử lý claim tùy chỉnh, consent hoặc logout.
- Hành vi khi khóa ký xoay vòng hoặc endpoint gặp sự cố.

Các nội dung này cần được ghi từ tài liệu provider và xác minh trong môi trường thử nghiệm. Nếu metadata và tài liệu mâu thuẫn, đánh dấu profile chưa rõ và làm rõ với nhà cung cấp trước khi đưa vào production.

## 3. Profile của Authorization Code và PKCE

Authorization Code Flow là lựa chọn phổ biến cho ứng dụng web, mobile và nhiều client khác. Tuy nhiên, client phải xác minh các khả năng và quy tắc sau:

- Provider hỗ trợ `response_type=code`.
- Redirect URI được đăng ký và so khớp chính xác.
- PKCE được hỗ trợ với phương thức `S256`; client tạo verifier mới cho mỗi giao dịch.
- Provider có quy tắc rõ về `state`, lỗi authorization và callback.
- Nếu hỗ trợ nhiều issuer, client xác minh issuer response theo RFC 9207 hoặc dùng redirect URI riêng cho từng issuer.
- Client dùng đúng token endpoint và phương thức client authentication đã đăng ký.

Public client như mobile app không thể giữ client secret tĩnh một cách đáng tin cậy. PKCE là biện pháp bảo vệ authorization code, không biến public client thành confidential client.

Một profile có thể ghi:

| Thuộc tính | Giá trị đã xác minh |
|---|---|
| Grant | Authorization Code |
| Response type | `code` |
| PKCE | Bắt buộc, `S256` |
| Redirect URI | URI chính xác theo từng môi trường |
| Issuer identification | RFC 9207 hoặc callback riêng |
| Token endpoint authentication | Theo loại client và đăng ký |
| State/nonce | Ngẫu nhiên, gắn với giao dịch và dùng một lần |

Không nên bật các luồng cũ chỉ để tương thích nếu chúng làm giảm mức bảo vệ. Implicit Flow và Resource Owner Password Credentials Grant không nên được chọn cho thiết kế mới; RFC 9700 khuyến nghị loại bỏ các mô hình này trong các triển khai hiện đại. Nếu một hệ thống cũ vẫn phụ thuộc, hãy cô lập, đặt thời hạn chuyển đổi và kiểm soát rủi ro.

## 4. Profile của client authentication

Các provider có thể hỗ trợ những phương thức xác thực client khác nhau. Một số phương thức phổ biến:

- `client_secret_basic`: client ID và secret qua HTTP Basic trên TLS.
- `client_secret_post`: client ID và secret trong form body nếu provider cho phép.
- `private_key_jwt`: client ký JWT assertion bằng private key đã đăng ký.
- `tls_client_auth`: xác thực client bằng chứng thư TLS đã đăng ký.
- `self_signed_tls_client_auth`: xác thực bằng chứng thư tự ký đã đăng ký theo cơ chế tương ứng.

Profile cần ghi rõ phương thức được dùng cho từng client và endpoint. Không giả định phương thức được hỗ trợ tại token endpoint cũng được hỗ trợ tại revocation hoặc introspection endpoint. Không tự hạ cấp sang phương thức yếu hơn khi phương thức dự kiến thất bại.

Với `private_key_jwt`, cần kiểm tra thuật toán ký, audience của assertion, thời hạn, `jti`, quy tắc dùng một lần và cách đăng ký public key. Với mTLS, cần kiểm tra chứng thư được trình bày ở đâu, proxy có kết thúc TLS hay không và thumbprint nào được gắn với token.

Client secret không nên được nhúng trong ứng dụng mobile, frontend hoặc image công khai. Nếu provider chỉ hỗ trợ phương thức không phù hợp với loại client, cần chọn kiến trúc hoặc provider khác thay vì giả định có thể bảo vệ một bí mật nhúng.

## 5. Profile của access token và ID token

OAuth access token và OIDC ID token có mục đích khác nhau. Provider có thể dùng định dạng JWT hoặc opaque cho access token, nhưng ID token trong OIDC là JWT theo profile OIDC.

| Thuộc tính | Access token | ID token |
|---|---|---|
| Mục đích | Truy cập resource server | Cung cấp kết quả xác thực cho OIDC client |
| Bên nhận | API/resource server | Client OIDC |
| Định dạng | JWT hoặc opaque tùy provider | JWT theo OIDC |
| Kiểm tra chính | Issuer, audience/resource, thời hạn, quyền và profile access token | Chữ ký, issuer, audience, thời hạn, nonce và quy tắc OIDC |
| Dùng gọi API | Có, nếu API chấp nhận token | Không dùng thay access token |

Profile cần xác định:

- Access token là JWT hay opaque cho từng resource.
- Audience hoặc resource indicator được yêu cầu như thế nào.
- Thuật toán ký và issuer được tin cậy.
- Claim quyền nằm ở `scope`, `roles`, `groups` hay claim tùy chỉnh nào.
- API xác minh cục bộ bằng JWKS hay gọi introspection.
- Cách xử lý `kid` chưa biết, khóa mới và cache JWKS.
- ID token dùng thuật toán nào, có hỗ trợ `RS256`, `ES256` hoặc thuật toán khác đã được chấp thuận không.
- Các claim OIDC như `sub`, `auth_time`, `acr`, `amr` và claim profile có xuất hiện trong trường hợp nào.

Không chấp nhận ID token tại API chỉ vì nó là JWT có chữ ký hợp lệ. ID token dành cho client và audience của nó thường không phải resource server. Ngược lại, client không được dùng access token làm bằng chứng đăng nhập thay cho ID token.

### 5.1. Claim và scope không đồng nhất giữa provider

Một provider có thể đặt role trong `roles`, provider khác dùng `groups` hoặc claim riêng. Tên scope cũng có thể khác nhau. Client nên xây một lớp ánh xạ claim thành mô hình quyền nội bộ có kiểm soát, đồng thời giữ nguyên nguồn gốc issuer.

Không nên ánh xạ claim tùy ý chỉ dựa trên tên. Cần kiểm tra issuer, audience, client, loại token và profile trước khi tin claim. Nếu hai provider dùng cùng tên `admin` nhưng ý nghĩa hoặc phạm vi khác nhau, không được tự động coi chúng tương đương.

## 6. JWKS, introspection và vòng đời khóa

Provider phát hành JWT thường công bố `jwks_uri` để client hoặc resource server lấy public key. Nhưng cách xoay vòng khóa và cache có thể khác nhau.

Profile cần xác định:

- JWKS URI đã xác minh và gắn với issuer.
- Thuật toán ký được phép.
- Thời gian cache hoặc HTTP cache directive.
- Cách refresh JWKS khi gặp `kid` chưa biết.
- Cách xử lý khi endpoint JWKS tạm thời không khả dụng.
- Khoảng thời gian overlap giữa khóa cũ và khóa mới.
- Quy trình khẩn cấp khi private key bị lộ.

Không tải khóa từ URL tùy ý trong JWT header. Nếu `kid` không có trong cache, client có thể refresh JWKS từ URI tin cậy theo chính sách, sau đó thử xác minh lại một lần có kiểm soát. Tránh để một token có `kid` ngẫu nhiên tạo ra hàng loạt request JWKS.

Nếu access token là opaque, resource server thường cần introspection hoặc một cơ chế tra cứu tương đương. Cần kiểm tra xác thực client với introspection endpoint, phản hồi `active`, cache TTL và hành vi khi endpoint lỗi. Cache kết quả active làm tăng độ trễ thu hồi, nên TTL phải phù hợp với yêu cầu bảo mật.

## 7. Refresh, revocation và logout

Các provider có thể khác nhau ở cách phát hành refresh token, rotation, phát hiện reuse và phạm vi thu hồi. Profile nên ghi rõ:

- Client nào được nhận refresh token và điều kiện cấp.
- Refresh token có rotation hay không.
- Token cũ có bị vô hiệu hóa ngay sau khi refresh không.
- Cách phát hiện reuse và phạm vi thu hồi token family.
- Sender constraint bằng DPoP hoặc mTLS có được hỗ trợ không.
- Revocation endpoint và loại token được phép thu hồi.
- Thu hồi refresh token có ảnh hưởng đến access token cùng grant không.
- OIDC logout endpoint và các cơ chế front-channel/back-channel có được hỗ trợ không.

Logout ở ứng dụng, OIDC logout, thu hồi token và thu hồi consent là các thao tác khác nhau. Profile phải mô tả cách phối hợp để client không báo “đăng xuất toàn hệ thống” khi mới chỉ xóa cookie cục bộ.

Nếu provider hỗ trợ Back-Channel Logout, cần xác minh logout token theo đặc tả, kiểm tra issuer, audience, chữ ký, `events`, `sid` hoặc `sub`, và chống xử lý sự kiện trùng. Nếu chỉ hỗ trợ logout qua trình duyệt, cần nêu rõ giới hạn khi iframe hoặc redirect bị chặn.

## 8. Extension và khả năng nâng cao

Một số extension có thể tăng bảo mật hoặc hỗ trợ kiến trúc đặc biệt. Chúng không tự động có mặt trong mọi provider.

| Extension/chuẩn | Mục đích | Điều cần xác minh |
|---|---|---|
| PAR (RFC 9126) | Đẩy authorization request qua back-channel trước khi điều hướng trình duyệt | Endpoint PAR, client authentication, thời hạn request URI |
| JAR (RFC 9101) | Đóng gói authorization request trong JWT | Thuật toán, key registration, claim và thời hạn request object |
| JARM | Bọc authorization response trong JWT có chữ ký hoặc mã hóa theo profile | Response mode, thuật toán và cách xác minh response |
| DPoP (RFC 9449) | Ràng buộc token với public key và proof ở tầng HTTP | Thuật toán, nonce, replay cache, token endpoint và resource server |
| mTLS (RFC 8705) | Client certificate authentication và certificate-bound token | PKI, proxy, certificate thumbprint và rotation |
| Token Exchange (RFC 8693) | Đổi subject/actor token lấy token khác | Grant type, token type, audience/resource, scope và policy |
| Rich Authorization Requests (RFC 9396) | Mô tả quyền chi tiết qua `authorization_details` | Loại dữ liệu, validation và chính sách provider |
| RFC 9207 | Xác định issuer trong authorization response | Metadata capability và xử lý response thiếu/sai `iss` |

Profile phải ghi extension nào là bắt buộc, tùy chọn hoặc không hỗ trợ. Không gửi tham số extension chỉ vì client library có thể tạo ra chúng. Một request chứa extension không được hỗ trợ có thể bị từ chối hoặc bị bỏ qua theo cách gây hiểu nhầm.

## 9. Kiểm tra tương thích theo ma trận

Một ma trận giúp đội tích hợp so sánh các provider và phát hiện khoảng trống trước khi triển khai.

| Hạng mục | Câu hỏi kiểm tra | Bằng chứng cần lưu |
|---|---|---|
| Discovery | Issuer và metadata có khớp không? | Metadata đã xác minh, thời điểm lấy |
| Endpoint | Authorization, token, JWKS, UserInfo có sẵn không? | URL và TLS verification |
| Grant | Authorization Code, refresh, client credentials có hỗ trợ không? | Metadata và test case |
| PKCE | Có hỗ trợ `S256` không? | Metadata và test thành công/thất bại |
| Client auth | Phương thức nào được đăng ký? | Cấu hình client và test |
| Redirect URI | Có exact match và xử lý nhiều callback đúng không? | Danh sách URI và callback tests |
| Issuer response | Có RFC 9207 hoặc callback riêng không? | Metadata và mix-up tests |
| Token | JWT hay opaque, audience và scope ra sao? | Mẫu token đã redacted, profile claim |
| JWKS | Xoay vòng và cache như thế nào? | Kiểm thử khóa mới/cũ |
| Introspection | Có endpoint, auth và TTL cache ra sao? | Response mẫu đã redacted |
| Refresh | Rotation, reuse detection và sender constraint? | Test refresh và replay |
| Revocation | Thu hồi loại token nào, phạm vi ra sao? | Test token/grant |
| Logout | RP, front-channel, back-channel? | Metadata và logout tests |
| Extension | PAR, JAR, JARM, DPoP, mTLS, exchange? | Capability và test riêng |
| Vận hành | Rate limit, timeout, SLA, sandbox/prod parity? | Tài liệu vận hành và telemetry |

Mỗi ô nên có trạng thái rõ: **đạt**, **không hỗ trợ**, **chưa xác minh**, hoặc **có điều kiện**. “Chưa xác minh” không được coi là “đạt”. Nếu một khả năng không cần cho ứng dụng, có thể ghi “không áp dụng” kèm lý do.

## 10. Quy trình tích hợp một provider mới

Một quy trình có thể triển khai theo các bước sau:

1. **Xác định yêu cầu ứng dụng:** loại client, grant, scope, API, loại token, logout và mức bảo vệ cần thiết.
2. **Đăng ký issuer tin cậy:** ghi issuer chính xác và nguồn metadata.
3. **Thu thập metadata:** lưu bản metadata đã xác minh cùng thời điểm và phiên bản.
4. **Đọc tài liệu provider:** làm rõ các khả năng metadata không mô tả, giới hạn và quy tắc riêng.
5. **Tạo profile:** ánh xạ endpoint, client authentication, grant, PKCE, claim, token, refresh, revocation và logout.
6. **Kiểm thử sandbox:** kiểm thử luồng thành công, response lỗi, token không hợp lệ, sai audience, replay, timeout và rotation.
7. **So sánh với baseline bảo mật:** xác nhận không cần dùng flow cũ hoặc hạ cấp thuật toán để tích hợp.
8. **Đưa vào staging:** kiểm thử redirect URI, TLS, clock skew, proxy, cache, rate limit và hành vi vận hành.
9. **Phê duyệt production:** ghi rõ khoảng trống, biện pháp bù, chủ sở hữu và thời hạn khắc phục.
10. **Giám sát thay đổi:** phát hiện metadata, khóa, endpoint, chứng thư hoặc hành vi provider thay đổi.

Sơ đồ tổng quát:

```mermaid
flowchart TD
    A[Định nghĩa yêu cầu client/API] --> B[Chọn issuer tin cậy]
    B --> C[Khám phá metadata và tài liệu]
    C --> D[Tạo provider profile]
    D --> E[Kiểm thử giao thức và bảo mật]
    E --> F{Đạt baseline?}
    F -- Không --> G[Ghi khoảng trống và biện pháp bù]
    G --> H{Có thể chấp nhận?}
    H -- Không --> X[Không đưa vào production]
    H -- Có --> I[Staging và phê duyệt]
    F -- Có --> I
    I --> J[Production và giám sát]
```

## 11. Tương thích với hệ thống cũ

Một số hệ thống cũ chỉ hỗ trợ giao thức hoặc cấu hình đã không còn phù hợp cho ứng dụng mới. Các ví dụ gồm:

- Implicit Flow, trả access token trực tiếp qua trình duyệt.
- Resource Owner Password Credentials Grant, yêu cầu client thu thập mật khẩu người dùng.
- Redirect URI wildcard hoặc open redirect.
- PKCE không hỗ trợ `S256` hoặc không bật cho public client.
- Thuật toán ký yếu hoặc cấu hình chấp nhận thuật toán không an toàn.
- Token sống quá lâu, không có rotation hoặc cơ chế thu hồi.
- Không kiểm tra issuer, audience hoặc nonce đúng cách.
- API chấp nhận ID token làm access token.
- Chỉ dùng một client secret nhúng trong ứng dụng phân phối công khai.

Không nên sao chép nguyên cấu hình cũ sang hệ thống mới chỉ để giảm công sức tích hợp. Trước hết, xác định client hoặc nghiệp vụ nào còn phụ thuộc. Sau đó cô lập luồng cũ, giới hạn quyền và thời hạn, tăng giám sát, đặt mốc chuyển đổi và cung cấp luồng hiện đại tương đương.

Nếu hệ thống cũ dùng SAML hoặc một cơ chế danh tính khác, có thể dùng federation hoặc một identity broker để chuyển đổi ở ranh giới tin cậy. Khi dùng token exchange, phải xác định rõ subject, actor, audience và quyền được ánh xạ. Không chuyển đổi mù quáng mọi assertion hoặc claim thành access token có quyền rộng.

### 11.1. Adapter và broker

Adapter có thể chuẩn hóa khác biệt của provider thành giao diện nội bộ chung. Ví dụ, adapter chuyển claim `groups` hoặc `roles` thành mô hình quyền nội bộ, chuẩn hóa lỗi và cung cấp một giao diện logout thống nhất.

Adapter không được che giấu khác biệt bảo mật quan trọng. Profile vẫn phải ghi rõ issuer, audience, client authentication, token validation, refresh và logout. Nếu provider không hỗ trợ một cơ chế bắt buộc, adapter không thể tự tạo ra bằng chứng mật mã hoặc bảo đảm mà provider không cung cấp.

Một identity broker có thể đứng giữa ứng dụng và nhiều provider, xử lý federation, mapping và phát hành token nội bộ. Broker tạo thêm một ranh giới tin cậy cần bảo vệ: issuer bên ngoài phải được xác minh, mapping phải được kiểm soát và token nội bộ phải có audience/scope phù hợp.

## 12. Quản lý thay đổi profile

Provider có thể thay đổi endpoint, khóa ký, thuật toán, claim, scope hoặc hành vi theo thời gian. Profile nên được quản lý như cấu hình có phiên bản:

- Gắn profile với issuer, client ID, môi trường và loại ứng dụng.
- Lưu metadata đã xác minh và ngày kiểm tra gần nhất.
- Ghi rõ khả năng bắt buộc, tùy chọn, không hỗ trợ và chưa xác minh.
- Có người sở hữu cấu hình và lịch xem xét.
- Kiểm thử lại khi provider thay endpoint, key, thuật toán hoặc chính sách.
- Không tự động áp dụng thay đổi có ảnh hưởng bảo mật chỉ vì metadata mới xuất hiện.
- Có kế hoạch rollback và thời gian overlap khi xoay vòng khóa/chứng thư.
- Phân biệt cấu hình sandbox, staging và production.

Thay đổi issuer là thay đổi ranh giới tin cậy, không phải cập nhật URL thông thường. Cần phê duyệt, kiểm tra metadata và kiểm thử lại toàn bộ luồng. Tương tự, thay đổi audience, client authentication hoặc claim mapping có thể làm thay đổi quyền truy cập và phải được xem xét như thay đổi bảo mật.

## 13. Ví dụ profile provider

Một ứng dụng web cần đăng nhập OIDC và gọi Orders API. Profile thử nghiệm có thể được ghi như sau:

```yaml
provider_profile:
  issuer: "https://identity.example"
  client_type: "confidential_web"
  flows:
    authorization_code:
      enabled: true
      response_type: "code"
      pkce: "S256"
      state: "required"
      nonce: "required_for_oidc"
    refresh_token:
      enabled: true
      rotation: "verified"
      reuse_detection: "verified"
  client_authentication:
    token_endpoint: "private_key_jwt"
  tokens:
    access_token_format: "jwt"
    access_token_audience: "orders-api"
    id_token_validation: "oidc"
  endpoints:
    discovery: "verified"
    jwks: "verified"
    userinfo: "verified"
    revocation: "not_verified"
    logout: "rp_initiated_verified"
  extensions:
    authorization_response_iss: "verified"
    dpop: "not_supported"
    mtls: "not_verified"
  environment: "staging"
```

Đây là mẫu minh họa, không phải cấu hình cho một provider thực. Trạng thái `verified` chỉ nên được ghi sau khi có metadata hoặc tài liệu đáng tin cậy và test tương ứng. Profile production cần lưu thêm ngày kiểm tra, phiên bản tài liệu, giới hạn token, scope, claim mapping, redirect URI, timeout, cache và chủ sở hữu.

## 14. Kiểm thử tương thích và vận hành

Kiểm thử không chỉ xác nhận đăng nhập thành công. Cần kiểm tra các trường hợp biên và hành vi khi provider thay đổi:

- Issuer trong metadata không khớp issuer cấu hình; client phải từ chối.
- Endpoint hoặc JWKS URI thay đổi ngoài dự kiến; không tự động tin nguồn mới.
- PKCE verifier sai hoặc thiếu; token exchange phải thất bại.
- Authorization response sai issuer, state hoặc redirect URI; client phải hủy giao dịch.
- ID token sai chữ ký, issuer, audience, nonce hoặc hết hạn; client phải từ chối.
- Access token sai audience hoặc scope; API phải từ chối.
- JWKS có khóa mới, khóa cũ bị loại bỏ hoặc `kid` không biết; verifier phải refresh có kiểm soát.
- Introspection hoặc revocation endpoint timeout; client/API phải áp dụng chính sách lỗi đã định nghĩa.
- Refresh token bị reuse, sender proof sai hoặc chứng thư bị thu hồi; server phải từ chối.
- Logout notification trùng hoặc đến sau khi session đã bị hủy; RP phải xử lý idempotent.
- Provider trả claim tùy chỉnh hoặc thiếu claim; mapping phải theo profile, không cấp quyền mặc định.
- Sandbox và production có khác biệt; các khác biệt phải được ghi và kiểm thử trước rollout.

Nên theo dõi tỷ lệ lỗi authorization/token exchange, lỗi xác minh issuer/audience, lỗi PKCE, độ trễ JWKS refresh, introspection, refresh token reuse, revocation và logout delivery. Log chỉ lưu mã tương quan, issuer đã cấu hình, client, loại lỗi và kết quả tổng quát; không lưu authorization code, access token, refresh token, ID token hoặc client secret.

## 15. Nguyên tắc cần nhớ

- Cùng hỗ trợ OAuth 2.0 hoặc OIDC không có nghĩa các provider có cùng profile và hành vi.
- Bắt đầu bằng issuer tin cậy, metadata đã xác minh và tài liệu provider.
- Metadata công bố khả năng; kiểm thử xác nhận hành vi thực tế và giới hạn.
- Ghi riêng grant, PKCE, client authentication, token format, audience, scope, claim, JWKS, introspection, refresh, revocation và logout.
- Phân biệt yêu cầu bắt buộc, extension tùy chọn, quy ước riêng và khả năng chưa xác minh.
- Không hạ cấp bảo mật chỉ để làm cho hệ thống cũ tương thích; cô lập và đặt lộ trình chuyển đổi.
- Dùng adapter hoặc broker để chuẩn hóa tích hợp nhưng vẫn giữ nguyên các ranh giới tin cậy và bằng chứng xác minh.
- Quản lý profile có phiên bản, kiểm thử thay đổi và giám sát hành vi provider trong production.

Một tích hợp đáng tin cậy phải chỉ ra được provider hỗ trợ những gì, ứng dụng đã kiểm chứng điều đó bằng bằng chứng nào, và những giới hạn nào vẫn cần được xử lý trước khi cấp quyền truy cập.

