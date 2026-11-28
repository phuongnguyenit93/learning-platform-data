# API authentication

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của xác thực API và phân biệt authentication với authorization.
- Xác định actor, credential, trust boundary và tài sản cần bảo vệ trong API.
- Lựa chọn cơ chế xác thực phù hợp cho người dùng, ứng dụng và workload.
- Thiết kế vòng đời API key, access token, refresh token, client certificate và khóa ký.
- Xác minh Bearer token, JWT, OAuth 2.0 và OpenID Connect theo đúng ngữ cảnh.
- Giảm rủi ro credential theft, replay, token confusion, brute force và cấu hình xác thực sai.
- Kiểm thử và giám sát xác thực API trong phạm vi được phê duyệt.

## 1. API authentication là gì?

**API authentication (xác thực API)** là quá trình API xác minh danh tính của bên đang gửi request. Bên gọi có thể là người dùng, ứng dụng di động, frontend, service-to-service workload, đối tác hoặc một hệ thống tự động.

Khi nhận request, API cần trả lời câu hỏi: “Ai hoặc thành phần nào đang gọi?”. Sau khi xác minh danh tính, hệ thống tiếp tục kiểm tra quyền: “Danh tính này được phép thực hiện hành động nào trên tài nguyên nào?”. Hai bước liên quan nhưng có mục đích khác nhau.

Một API có thể nhận request qua HTTPS, kiểm tra access token, xác định subject và client, sau đó áp dụng authorization policy. Nếu token hợp lệ nhưng chủ thể không có quyền đọc hồ sơ được yêu cầu, API vẫn phải từ chối thao tác.

Authentication là một phần quan trọng của API attack surface vì API thường tiếp xúc với nhiều client, nhiều loại credential và nhiều ranh giới tin cậy. Một lỗi xác thực có thể cho phép truy cập trái phép; một lỗi quản lý token có thể làm lộ danh tính và quyền của người dùng; một cấu hình sai giữa các API có thể khiến token dành cho dịch vụ này được chấp nhận ở dịch vụ khác.

### 1.1. Phân biệt authentication và authorization

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Authentication (AuthN) | Ai đang gọi API? | Xác minh chữ ký access token và nhận diện subject |
| Authorization (AuthZ) | Chủ thể được làm gì? | Kiểm tra người dùng có quyền đọc hồ sơ thuộc tenant của họ |
| Accounting / audit | Điều gì đã xảy ra? | Ghi lại actor, hành động, tài nguyên, kết quả và thời điểm |

Authentication thành công không đồng nghĩa request được phép. API cần kiểm tra authorization ở từng endpoint và từng đối tượng, kể cả khi gateway đã xác thực token.

### 1.2. API authentication nằm ở đâu trong attack surface?

Phạm vi xác thực gồm:

- Endpoint đăng nhập, cấp token, refresh token, logout và thu hồi credential.
- API gateway, reverse proxy, identity provider và authorization server.
- API key, client secret, access token, refresh token, cookie và certificate.
- Cấu hình issuer, audience, signing key, JWKS và trust relationship.
- Cách lưu credential trên trình duyệt, thiết bị, server, CI/CD và secret manager.
- Middleware xác thực, thư viện JWT/OAuth, cache và introspection endpoint.
- Log, audit trail, alert và quy trình ứng cứu khi credential bị lộ.

Cần xem toàn bộ đường đi từ lúc credential được cấp, lưu trữ, gửi qua mạng, xác minh, sử dụng, gia hạn cho tới khi hết hạn hoặc bị thu hồi.

## 2. Threat model và tài sản cần bảo vệ

Trước khi chọn cơ chế xác thực, xác định ai gọi API, từ đâu, với mục đích nào và API có thể tác động tới tài sản gì.

### 2.1. Actor và loại client

| Actor / client | Ví dụ | Nhu cầu xác thực |
|---|---|---|
| Người dùng cuối | Trình duyệt, ứng dụng di động | Xác minh người dùng và phiên đăng nhập |
| First-party frontend | Web app do cùng tổ chức phát triển | Dùng luồng xác thực người dùng phù hợp với kiến trúc |
| Backend workload | Service gọi service | Xác minh workload identity và phạm vi quyền |
| Đối tác tích hợp | Hệ thống bên ngoài gọi API | Credential riêng cho đối tác, khả năng thu hồi và quota |
| Automation / CI/CD | Job triển khai hoặc tác vụ định kỳ | Credential ngắn hạn hoặc workload federation |
| Quản trị viên | Công cụ vận hành | MFA, quyền đặc biệt và kiểm soát phiên |

Không giả định mọi request từ mạng nội bộ đều đáng tin. Workload nội bộ có thể bị xâm nhập; token có thể bị lộ; service account có thể có quyền quá rộng.

### 2.2. Tài sản xác thực

- Danh tính người dùng và danh tính workload.
- API key, client secret, password, private key và certificate.
- Access token, refresh token, session cookie và signing key.
- Identity provider, authorization server, JWKS endpoint và cấu hình federation.
- Quyền truy cập dữ liệu, chức năng quản trị và API nhạy cảm.
- Log xác thực, lịch sử cấp/thu hồi và bằng chứng điều tra.

### 2.3. Các mối đe dọa thường gặp

| Mối đe dọa | Ví dụ | Tác động |
|---|---|---|
| Credential theft | API key hoặc refresh token bị lộ trong source code hoặc log | Truy cập trái phép |
| Brute force / credential stuffing | Thử nhiều mật khẩu hoặc credential đã bị lộ | Chiếm tài khoản, cạn tài nguyên |
| Token replay | Token bị sao chép và dùng lại từ nơi khác | Mạo danh người dùng hoặc workload |
| Token confusion | API chấp nhận token sai issuer hoặc audience | Token của hệ thống khác được sử dụng |
| Weak validation | Bỏ qua chữ ký, thời hạn hoặc thuật toán | Chấp nhận token giả hoặc hết hạn |
| Overprivileged client | Client credential có quyền quản trị rộng | Tăng blast radius |
| Secret lifecycle failure | Secret không rotation, không thu hồi khi nhân sự rời đi | Credential cũ tiếp tục hoạt động |
| Downgrade / misconfiguration | Cho phép cơ chế xác thực yếu ngoài dự kiến | Bỏ qua chính sách xác thực |
| Session fixation / theft | Session ID bị chiếm hoặc tái sử dụng | Mạo danh người dùng |
| Availability attack | Request xác thực tốn tài nguyên hoặc gọi introspection quá mức | API hoặc identity service bị quá tải |

Threat model cần gắn từng mối đe dọa với endpoint, credential, actor, trust boundary, điều kiện khai thác, tác động và kiểm soát.

## 3. Nguyên tắc thiết kế xác thực API

### 3.1. Xác thực ở đúng ranh giới

Xác thực request tại điểm mà API nhận trách nhiệm bảo vệ tài nguyên. Gateway có thể thực hiện xác thực tập trung, nhưng service vẫn cần kiểm tra token hoặc thông tin danh tính được truyền tới theo một cơ chế tin cậy. Không tin các header như `X-User`, `X-Role` hoặc `X-Tenant` do client tự đặt.

Nếu gateway thêm header danh tính, phải bảo đảm client không thể gửi header giả vượt qua gateway và service chỉ chấp nhận header từ đường truyền đã được xác thực, giới hạn truy cập và bảo vệ phù hợp.

### 3.2. Dùng cơ chế phù hợp với loại client

- Người dùng tương tác: dùng OpenID Connect hoặc cơ chế liên kết danh tính phù hợp.
- Ứng dụng server-to-server: dùng OAuth 2.0 client credentials, workload identity federation hoặc mTLS tùy kiến trúc.
- Đối tác tích hợp đơn giản: có thể dùng API key hoặc cơ chế chữ ký request với phạm vi hẹp, nếu đáp ứng yêu cầu.
- Quản trị viên: dùng danh tính doanh nghiệp, MFA và quyền đặc biệt có thời hạn.

Không dùng một API key tĩnh dùng chung cho người dùng, service và môi trường khác nhau.

### 3.3. Bảo vệ credential theo vòng đời

Credential phải có owner, mục đích, phạm vi quyền, nơi lưu, thời hạn, cơ chế rotation và thu hồi. Không đưa secret vào source code, image, log, URL, ticket công khai hoặc biến môi trường được chia sẻ quá rộng.

Ưu tiên credential ngắn hạn hoặc federation khi nền tảng hỗ trợ. Với secret dài hạn bắt buộc phải dùng, giới hạn quyền, lưu trong secret manager, theo dõi truy cập và lên lịch rotation.

### 3.4. Mặc định từ chối

Nếu credential thiếu, sai, hết hạn, không xác minh được hoặc không phù hợp với API, request phải bị từ chối. Nếu identity provider hoặc introspection service không khả dụng, hành vi fallback cần được định nghĩa rõ; không tự động bỏ qua xác thực để duy trì tính sẵn sàng.

### 3.5. Tách xác thực khỏi phân quyền

Token có thể chứng minh danh tính hoặc client, nhưng quyền trên object cần được kiểm tra theo ngữ cảnh nghiệp vụ. Không suy ra quyền truy cập từ việc người dùng có token hợp lệ hoặc biết một ID khó đoán.

## 4. HTTP authentication và Bearer token

### 4.1. Authorization header

HTTP thường truyền credential qua header `Authorization`. Ví dụ với Bearer token:

~~~http
GET /v1/profile HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

Ví dụ chỉ minh họa định dạng; không dùng token thật trong tài liệu, log hoặc ví dụ công khai.

Bearer token có nghĩa bên sở hữu token có thể sử dụng token đó. Nếu token bị lấy cắp, kẻ khác có thể sử dụng cho tới khi token hết hạn hoặc bị thu hồi theo cơ chế áp dụng. Vì vậy cần bảo vệ token khi lưu, truyền và xử lý.

### 4.2. Basic authentication

Basic authentication mã hóa username và password thành Base64 để truyền trong header. Base64 không phải mã hóa bảo mật. Basic chỉ nên dùng trong các tình huống được kiểm soát và luôn qua TLS; không phù hợp làm cơ chế mặc định cho API công khai hiện đại.

Nếu phải hỗ trợ, cần giới hạn endpoint, chống brute force, bảo vệ password, hỗ trợ rotation và không ghi header Authorization vào log.

### 4.3. Bearer token

Bearer token có thể là JWT hoặc opaque token. API phải biết loại token và cách xác minh tương ứng. Không cố phân tích token như JWT chỉ vì chuỗi có dấu chấm; opaque token thường cần introspection hoặc cơ chế tra cứu phía authorization server.

### 4.4. Không truyền credential trong URL

Không đặt API key, password hoặc access token trong query string hay URL path. URL thường được lưu trong browser history, reverse proxy log, analytics, referrer và hệ thống giám sát. Dùng header hoặc cơ chế truyền credential an toàn theo giao thức.

## 5. API key và client secret

API key thường nhận diện một ứng dụng hoặc consumer, phục vụ quota, attribution và kiểm soát truy cập đơn giản. Nó không nhất thiết xác minh danh tính con người đang thao tác và không thay thế authorization theo object.

### 5.1. Khi nào dùng API key?

API key có thể phù hợp cho API ít nhạy cảm hoặc tích hợp server-to-server có phạm vi hẹp, nếu tổ chức có quy trình cấp, giới hạn, giám sát và thu hồi. Với dữ liệu nhạy cảm hoặc quyền đặc biệt, cần cơ chế mạnh hơn hoặc kết hợp thêm kiểm soát.

Không đặt API key bí mật trong ứng dụng frontend hoặc mobile binary nếu người dùng có thể trích xuất nó. Nếu client công khai cần định danh, dùng public identifier kết hợp hạn mức và kiểm soát phù hợp; không xem public key đó là secret.

### 5.2. Vòng đời API key

Một quy trình an toàn nên gồm:

1. Tạo key bằng bộ sinh số ngẫu nhiên mật mã, đủ entropy.
2. Gắn key với một consumer, owner, môi trường và use case.
3. Chỉ hiển thị secret một lần khi cấp nếu mô hình hỗ trợ.
4. Lưu bản hash có salt phù hợp hoặc dùng hệ thống secret manager; tránh lưu plaintext không cần thiết.
5. Giới hạn scope, quota, thời hạn và các API được phép.
6. Ghi nhận lần sử dụng, thời điểm cuối và nguồn truy cập theo chính sách.
7. Rotation có giai đoạn chuyển tiếp được kiểm soát.
8. Thu hồi ngay khi lộ, hết nhu cầu hoặc owner không còn chịu trách nhiệm.

Không dùng cùng một key cho development và production. Không tái sử dụng key giữa nhiều đối tác vì khó xác định nguồn lạm dụng và thu hồi riêng lẻ.

### 5.3. Client secret

Client secret là credential của OAuth client. Giữ secret trong backend hoặc secret manager; không nhúng vào JavaScript chạy trên trình duyệt hoặc ứng dụng native. Native app và browser app là public client, không thể bảo vệ một secret tĩnh như confidential client trên server.

Với public client, dùng Authorization Code Flow với PKCE theo thiết kế OAuth/OIDC phù hợp, không dựa vào client secret nhúng trong app.

## 6. OAuth 2.0 và OpenID Connect

### 6.1. OAuth 2.0 giải quyết việc gì?

OAuth 2.0 là framework ủy quyền cho phép client nhận quyền truy cập có giới hạn tới resource server thông qua authorization server. OAuth access token thể hiện quyền hoặc phạm vi truy cập được cấp theo cấu hình.

OAuth 2.0 không tự định nghĩa một chuẩn đăng nhập người dùng hoàn chỉnh. Để xác thực người dùng và nhận thông tin danh tính theo chuẩn, thường dùng OpenID Connect (OIDC) xây dựng trên OAuth 2.0.

### 6.2. Các vai trò chính

| Vai trò | Ý nghĩa |
|---|---|
| Resource Owner | Chủ thể có quyền đối với tài nguyên, thường là người dùng |
| Client | Ứng dụng yêu cầu quyền truy cập |
| Authorization Server | Xác thực hoặc xử lý cấp quyền và phát hành token |
| Resource Server | API nhận và kiểm tra access token để bảo vệ tài nguyên |

### 6.3. Authorization Code Flow với PKCE

Đối với ứng dụng có người dùng tương tác, Authorization Code Flow với PKCE là lựa chọn phổ biến. PKCE ràng buộc authorization code với một verifier do client tạo, giúp giảm nguy cơ code bị chặn hoặc sử dụng trái phép.

Luồng khái quát:

~~~text
User / Client
     |
     | 1. Authorization request + code challenge
     v
Authorization Server
     |
     | 2. Authenticate user / obtain consent
     v
User
     |
     | 3. Redirect with authorization code
     v
Client
     |
     | 4. Token request + code verifier
     v
Authorization Server
     |
     | 5. Access token (and optional refresh token)
     v
Client
     |
     | 6. API request with access token
     v
Resource Server
~~~

Trong triển khai thực tế, phải xác minh redirect URI chính xác, state để chống CSRF trong authorization response, nonce trong OIDC khi áp dụng, PKCE verifier và các tham số giao thức. Không cho phép redirect URI tùy ý hoặc dùng wildcard rộng.

### 6.4. Client Credentials Flow

Client Credentials Flow phù hợp cho confidential client gọi API bằng danh tính của chính client, không đại diện cho người dùng tương tác. Client xác thực với authorization server để nhận access token có scope phù hợp.

Ví dụ use case: một worker nội bộ gọi API báo cáo. Token nên gắn với workload identity, audience của API đích và quyền tối thiểu. Không dùng client credentials để giả lập người dùng hoặc bỏ qua authorization nghiệp vụ.

### 6.5. Các flow cần tránh hoặc cân nhắc kỹ

Resource Owner Password Credentials Grant (password grant) không nên được dùng trong hệ thống mới vì client trực tiếp xử lý mật khẩu người dùng và làm suy yếu mô hình ủy quyền hiện đại. Implicit flow cũng không còn là lựa chọn khuyến nghị cho ứng dụng mới; Authorization Code với PKCE phù hợp hơn.

### 6.6. OpenID Connect ID token và access token

OIDC bổ sung ID token để truyền thông tin xác thực về người dùng tới client. Access token được gửi tới resource server để truy cập API. Hai loại token có mục đích khác nhau:

| Token | Đối tượng sử dụng | Mục đích |
|---|---|---|
| ID token | OIDC client | Thông tin xác thực về phiên đăng nhập và subject |
| Access token | Resource server / API | Cấp quyền truy cập API theo audience và scope |
| Refresh token | OAuth client | Yêu cầu cấp access token mới theo policy |

Không gửi ID token tới API thay cho access token. API cần kiểm tra access token theo audience và policy của chính nó.

## 7. JWT và xác minh token

JWT là định dạng biểu diễn claim có thể được ký hoặc mã hóa. Trong API authentication, signed JWT thường được dùng làm access token, nhưng không phải mọi JWT đều là access token.

Một JWT ký JWS thường có ba phần Base64URL: header, payload và signature. Header và payload có thể đọc được; chữ ký giúp xác minh tính toàn vẹn và nguồn phát hành khi kiểm tra đúng cách. Không đặt secret hoặc dữ liệu nhạy cảm trong payload chỉ vì token được ký.

### 7.1. Các claim quan trọng

| Claim | Ý nghĩa | Kiểm tra |
|---|---|---|
| `iss` | Issuer | Phải khớp issuer được cấu hình tin cậy |
| `sub` | Subject | Định danh principal; diễn giải theo issuer |
| `aud` | Audience | Phải bao gồm API/resource server đang nhận token |
| `exp` | Expiration time | Token không được quá hạn |
| `nbf` | Not before | Chưa tới thời điểm này thì chưa được chấp nhận |
| `iat` | Issued at | Hỗ trợ kiểm tra thời điểm phát hành theo policy |
| `jti` | JWT ID | Có thể hỗ trợ truy vết hoặc chống replay nếu được triển khai |
| `scope` / `roles` | Quyền hoặc vai trò | Được diễn giải theo policy của API, không thay thế kiểm tra object |

Tên và cấu trúc claim có thể khác nhau giữa các issuer. API cần có hợp đồng token rõ ràng thay vì giả định mọi nhà cung cấp dùng cùng schema.

### 7.2. Quy trình xác minh JWT

API nên thực hiện các kiểm tra sau:

1. Chỉ chấp nhận định dạng token và thuật toán ký đã cấu hình cho issuer đó.
2. Xác minh chữ ký bằng khóa tin cậy lấy từ cấu hình hoặc JWKS endpoint đã ghim theo issuer.
3. Kiểm tra `iss` chính xác.
4. Kiểm tra `aud` chứa API đích.
5. Kiểm tra `exp`, `nbf` và clock skew nhỏ, được quy định.
6. Kiểm tra loại token hoặc `typ` khi hợp đồng token yêu cầu.
7. Kiểm tra scope, role hoặc claim bắt buộc theo policy.
8. Áp dụng authorization nghiệp vụ sau khi xác thực thành công.

Không tin `alg`, `jku`, `x5u` hoặc URL khóa do token không đáng tin tự khai báo để quyết định nguồn khóa hay thuật toán. Không chấp nhận thuật toán không được cấu hình. Việc lấy khóa phải gắn với issuer tin cậy và cơ chế JWKS được kiểm soát.

### 7.3. JWKS và key rotation

JWKS là tập khóa công khai mà issuer cung cấp để resource server xác minh chữ ký token. API thường chọn khóa theo `kid`, nhưng phải lấy khóa từ JWKS endpoint tin cậy đã cấu hình, kiểm tra thuật toán và xử lý trường hợp khóa chưa được cache.

Khi issuer rotation signing key, có thể tồn tại khoảng thời gian nhiều khóa hợp lệ cùng lúc. Resource server cần cập nhật JWKS an toàn, cache có giới hạn, xử lý `kid` mới và tránh tải khóa liên tục theo request để giảm nguy cơ DoS.

Không tự động tin khóa mới chỉ vì token chứa `kid` hoặc URL trỏ tới khóa. Khóa phải thuộc bộ khóa của issuer đã được tin cậy.

### 7.4. JWT không tự giải quyết thu hồi

JWT access token thường được xác minh cục bộ và có thể tiếp tục hợp lệ cho tới `exp`, trừ khi API có cơ chế bổ sung như denylist, introspection, version check hoặc token ngắn hạn. Vì vậy cần cân bằng thời hạn token, yêu cầu thu hồi và chi phí kiểm tra trạng thái.

Với quyền nhạy cảm, có thể dùng access token ngắn hạn, introspection hoặc cơ chế thu hồi theo phiên/client tùy kiến trúc. Không giả định logout ở client làm token đã phát hành lập tức mất hiệu lực ở mọi resource server.

## 8. Opaque token, introspection và session

### 8.1. Opaque access token

Opaque token là chuỗi không mang claim có thể tự xác minh tại resource server. API thường gửi token tới introspection endpoint của authorization server hoặc tra cứu qua một cơ chế nội bộ đáng tin cậy để biết token còn active, subject, client, scope và metadata.

Ưu điểm là trạng thái có thể được kiểm tra tập trung và thu hồi nhanh hơn. Đổi lại, API phụ thuộc vào availability, latency, credential và giới hạn của introspection service.

### 8.2. Introspection

Khi dùng introspection:

- Chỉ resource server được xác thực mới được gọi endpoint.
- TLS và credential giữa resource server với authorization server phải được bảo vệ.
- Cache kết quả trong thời gian phù hợp với yêu cầu thu hồi.
- Xử lý timeout hoặc lỗi theo nguyên tắc fail closed cho tài nguyên nhạy cảm.
- Không log raw token hoặc response chứa dữ liệu nhạy cảm.
- Kiểm tra audience, scope và trạng thái active theo hợp đồng.

Cache quá lâu có thể làm chậm hiệu lực thu hồi. Không cache có thể tăng tải lên authorization server. Thời gian cache phải dựa trên mức độ rủi ro.

### 8.3. Session và cookie

Một số API dùng session cookie thay vì Bearer token. Cookie nên có thuộc tính phù hợp:

- `Secure`: chỉ gửi qua HTTPS.
- `HttpOnly`: JavaScript phía client không đọc được cookie.
- `SameSite`: giảm một số tình huống CSRF theo kiến trúc.
- Path và Domain được giới hạn theo nhu cầu.

Cookie authentication cần CSRF protection vì trình duyệt có thể tự gửi cookie theo quy tắc của nó. Sau đăng nhập hoặc thay đổi mức quyền, cân nhắc rotate session ID để giảm session fixation. Session cần thời hạn idle và absolute phù hợp, cơ chế logout/revocation và bảo vệ khi lưu trữ.

## 9. Machine-to-machine authentication

API giữa các workload cần xác minh danh tính workload, không chỉ địa chỉ IP hoặc vị trí mạng.

### 9.1. Client credentials và workload identity

Client Credentials Flow có thể cấp token cho confidential client. Khi nền tảng hỗ trợ, workload identity federation hoặc managed identity giúp tránh lưu secret dài hạn trong ứng dụng.

Một token cho workload nên giới hạn:

- Subject/client cụ thể.
- Audience của API đích.
- Scope hoặc role cần thiết.
- Thời hạn ngắn.
- Môi trường hoặc workload identity được phép.

### 9.2. Mutual TLS (mTLS)

mTLS yêu cầu cả client và server xác thực bằng certificate trong TLS handshake. Nó hữu ích cho kết nối service-to-service hoặc đối tác khi cần danh tính dựa trên certificate.

Cần quản lý:

- CA hoặc trust bundle được chấp nhận.
- SAN/identity mapping và certificate policy.
- Thời hạn, rotation và thu hồi certificate.
- Private key protection.
- Mapping certificate identity tới principal và quyền API.
- Kiểm soát proxy/load balancer để danh tính client không bị giả mạo qua header.

mTLS xác thực peer ở lớp TLS; nó không tự quyết định quyền truy cập từng endpoint hoặc object. API vẫn cần authorization.

### 9.3. Request signing và HMAC

Một số API tích hợp dùng chữ ký request dựa trên secret hoặc private key. Chữ ký có thể ràng buộc method, path, body hash, timestamp và nonce để phát hiện sửa đổi hoặc replay.

Thiết kế cần định nghĩa canonicalization nhất quán, timestamp window, nonce store hoặc cơ chế chống replay, key ID, rotation và cách xử lý clock skew. Nếu server và client canonicalize request khác nhau, chữ ký hợp lệ có thể bị từ chối hoặc kiểm tra không như dự kiến.

Không tự thiết kế giao thức ký mới nếu có chuẩn hoặc cơ chế đã được kiểm chứng phù hợp. Secret HMAC phải được giữ kín và không dùng chung giữa nhiều consumer.

## 10. Lưu trữ token và bảo vệ phía client

Token chỉ an toàn khi toàn bộ đường lưu và sử dụng được kiểm soát.

### 10.1. Browser application

Không có một lựa chọn lưu token phù hợp mọi kiến trúc. Cần đánh giá rủi ro XSS, CSRF, khả năng truy cập của JavaScript và mô hình triển khai.

Với kiến trúc Backend for Frontend (BFF), browser giữ session cookie được bảo vệ; BFF giữ token phía server và gọi API thay client. Cách này giảm việc access token xuất hiện trong JavaScript, nhưng BFF phải xử lý session, CSRF, authorization và bảo vệ cookie.

Nếu SPA giữ token ở client, cần hạn chế thời gian tồn tại, bảo vệ khỏi XSS, tránh lưu secret dài hạn và cân nhắc nơi lưu trữ theo threat model. Local storage có thể bị JavaScript đọc nếu xảy ra XSS. HttpOnly cookie giảm khả năng JavaScript đọc cookie nhưng cần chống CSRF.

### 10.2. Mobile và native app

Native app là public client. Không nhúng client secret tĩnh rồi xem đó là bí mật. Dùng Authorization Code với PKCE qua system browser hoặc user agent phù hợp; lưu refresh token trong secure storage do nền tảng cung cấp và áp dụng khóa thiết bị theo policy khi phù hợp.

Không log token, không đưa token vào deep link không an toàn và không gửi token tới domain ngoài dự kiến.

### 10.3. Backend và workload

Backend nên lấy credential từ secret manager hoặc workload identity. Hạn chế quyền đọc secret, ghi nhận lần truy cập, xoay vòng khi có nghi ngờ lộ và không đưa secret vào log hoặc exception message.

CI/CD nên dùng credential ngắn hạn và tách quyền theo môi trường. Không để token production xuất hiện trong job chạy trên pull request không tin cậy.

## 11. Token lifecycle: cấp, refresh, rotation và thu hồi

### 11.1. Access token

Access token nên có thời hạn phù hợp với mức độ nhạy cảm và khả năng thu hồi. Token quá dài làm tăng thời gian một credential bị lộ có thể bị lạm dụng; token quá ngắn có thể làm tăng tải lên authorization server và ảnh hưởng trải nghiệm.

Thời hạn phải dựa trên rủi ro, loại client, cơ chế refresh và khả năng kiểm tra trạng thái.

### 11.2. Refresh token

Refresh token có giá trị cao vì có thể cấp access token mới. Bảo vệ refresh token chặt hơn access token:

- Lưu ở nơi phù hợp với loại client.
- Dùng rotation nếu authorization server hỗ trợ.
- Phát hiện reuse của refresh token đã bị thay thế.
- Gắn token với client/session và phạm vi phù hợp.
- Thu hồi khi logout, thay đổi mật khẩu, phát hiện xâm nhập hoặc client bị vô hiệu hóa theo policy.
- Không ghi token vào log hoặc analytics.

Với public client, refresh token rotation và sender-constrained token có thể giảm một số rủi ro, nhưng cần triển khai đúng theo khả năng của authorization server.

### 11.3. Rotation và key rollover

Rotation cần có quy trình chuyển tiếp: phát hành credential mới, cập nhật consumer, xác minh hoạt động và thu hồi credential cũ. Ghi nhận owner, thời gian và kết quả để tránh secret cũ tiếp tục được sử dụng không rõ lý do.

Signing key rotation cần phối hợp issuer và resource server, công bố khóa mới, cho phép xác minh token còn hiệu lực trong giai đoạn chuyển tiếp và ngừng tin khóa cũ theo lịch hoặc khi có sự cố.

### 11.4. Thu hồi

Có thể thu hồi API key, client credential, refresh token, session hoặc certificate bằng cơ chế riêng. Với JWT access token tự xác minh, thu hồi tức thời thường cần cơ chế bổ sung hoặc thời hạn ngắn. Quy trình ứng cứu cần biết chính xác loại credential và nơi kiểm tra trạng thái.

## 12. API gateway và xác thực ở nhiều lớp

API gateway có thể thực hiện TLS termination, kiểm tra token, giới hạn tốc độ, route và ghi nhận metadata. Tuy nhiên, gateway không nên trở thành lý do để backend tin mọi request đến từ mạng nội bộ.

Các nguyên tắc:

- Gateway phải xóa hoặc ghi đè header danh tính do client tự gửi.
- Backend chỉ nhận traffic từ gateway hoặc đường truyền được kiểm soát.
- Danh tính được chuyển tiếp phải có cơ chế bảo vệ tính toàn vẹn.
- Service nhạy cảm có thể xác minh token độc lập hoặc xác minh assertion từ gateway.
- Authorization theo object và nghiệp vụ vẫn được thực hiện ở service chịu trách nhiệm.
- Không để có đường truy cập trực tiếp bypass gateway nếu thiết kế phụ thuộc vào kiểm soát ở gateway.

Nếu gateway và backend dùng các chính sách khác nhau, xác định rõ nơi chịu trách nhiệm kiểm tra issuer, audience, scope, rate limit và authorization.

## 13. Xử lý lỗi xác thực an toàn

HTTP status và response cần nhất quán để client có thể xử lý mà không làm lộ thông tin nội bộ.

| Tình huống | Phản hồi thường dùng | Ghi chú |
|---|---|---|
| Thiếu hoặc credential không hợp lệ | 401 Unauthorized | Có thể kèm WWW-Authenticate phù hợp |
| Đã xác thực nhưng không đủ quyền | 403 Forbidden | Không tiết lộ dữ liệu mà caller không được phép xem |
| Token hết hạn | 401 Unauthorized | Client có thể refresh theo flow hợp lệ |
| Rate limit xác thực | 429 Too Many Requests | Có thể kèm Retry-After |
| Identity provider tạm thời lỗi | 5xx hoặc lỗi dịch vụ phù hợp | Không bỏ qua xác thực |
| Credential bị thu hồi | 401 Unauthorized | Ghi nhận sự kiện theo policy |

Không trả về thông báo như “user tồn tại nhưng password sai” nếu điều đó tạo điều kiện dò tài khoản. Không đưa stack trace, token, secret, signing key hoặc cấu hình nội bộ vào response.

## 14. Logging, monitoring và incident response

### 14.1. Sự kiện cần ghi nhận

- Thời điểm và endpoint xác thực.
- Client ID hoặc principal đã được xác minh.
- Issuer, audience và key ID ở mức phù hợp.
- Kết quả xác thực và lý do phân loại an toàn.
- Scope hoặc quyền được sử dụng.
- Token ID hoặc session ID đã được bảo vệ/ẩn danh hóa nếu cần truy vết.
- IP, device hoặc workload metadata theo chính sách riêng tư.
- Sự kiện cấp, refresh, rotation, revoke và thay đổi policy.
- Correlation ID để nối request giữa gateway và service.

Không log raw access token, refresh token, API key, password, client secret hoặc private key. Không ghi toàn bộ Authorization header. Nếu cần liên kết sự kiện, dùng identifier không nhạy cảm hoặc hash theo cơ chế được phê duyệt.

### 14.2. Dấu hiệu cần cảnh báo

- Nhiều lần xác thực thất bại từ cùng nguồn hoặc nhiều tài khoản.
- Một API key được dùng từ môi trường hoặc nguồn bất thường.
- Token được sử dụng sai audience hoặc issuer.
- Refresh token reuse hoặc hoạt động sau khi thu hồi.
- Client credential được dùng ngoài thời gian hoặc môi trường dự kiến.
- Thay đổi signing key, JWKS hoặc trust configuration không có phê duyệt.
- Một service account gọi nhiều API nhạy cảm ngoài baseline.
- Tăng đột biến lỗi introspection hoặc độ trễ authorization server.
- Token hoặc secret xuất hiện trong log, repository hoặc artifact.

### 14.3. Ứng phó credential bị lộ

1. Xác định loại credential, owner, issuer, client và API có thể bị ảnh hưởng.
2. Giữ log và bằng chứng liên quan; không sao chép secret vào ticket hoặc chat không an toàn.
3. Thu hồi hoặc vô hiệu hóa credential theo cơ chế tương ứng.
4. Xoay secret, signing key hoặc certificate nếu có dấu hiệu bị lộ.
5. Kiểm tra lịch sử sử dụng, quyền đã đạt được và dữ liệu bị truy cập.
6. Xác định nguồn lộ như repository, CI/CD, log, endpoint hoặc thiết bị.
7. Giảm quyền, sửa cấu hình và kiểm tra lại các consumer.
8. Xác minh credential cũ không còn được chấp nhận và cập nhật inventory.

Nếu credential được dùng bởi nhiều consumer, lập danh sách dependency trước khi rotation khi tình huống cho phép. Trong sự cố đang diễn ra, ưu tiên ngăn truy cập trái phép theo quy trình ứng cứu.

## 15. Kiểm thử API authentication có phạm vi

Kiểm thử cần xác định rõ API, môi trường, client, principal, loại token và giới hạn. Không dùng credential thật ngoài phạm vi hoặc thử truy cập dữ liệu của người khác.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Missing credential | Gọi API không có credential | Bị từ chối |
| Invalid credential | Token sai chữ ký, key hoặc định dạng | Bị từ chối |
| Expiration | Token hết hạn hoặc chưa tới nbf | Bị từ chối |
| Issuer / audience | Token từ issuer khác hoặc dành cho API khác | Bị từ chối |
| Algorithm | Thuật toán không nằm trong allowlist | Bị từ chối |
| Key rotation | Token hợp lệ với khóa mới trong giai đoạn rollover | Xác minh theo policy; khóa không tin cậy bị từ chối |
| Scope | Token thiếu scope cần thiết | Bị từ chối |
| Object authorization | Principal truy cập object ngoài quyền | Bị từ chối |
| Refresh | Refresh token hết hạn, bị thu hồi hoặc reuse | Không cấp token mới |
| API key | Key hết hạn, bị thu hồi hoặc dùng sai client | Bị từ chối |
| mTLS | Certificate không tin cậy, hết hạn hoặc sai identity mapping | TLS/client auth bị từ chối |
| Replay | Request ký hoặc token sender-constrained bị dùng lại trái policy | Phát hiện hoặc từ chối theo thiết kế |
| Rate limit | Thử xác thực vượt ngưỡng | Bị giới hạn và có telemetry |
| Error handling | Identity provider timeout hoặc introspection lỗi | Không fallback sang cho phép |
| Logging | Xác thực thành công/thất bại và rotation | Có audit mà không lộ credential |

### 15.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thêm issuer, client hoặc API audience mới.
- Thay đổi OAuth/OIDC flow, redirect URI hoặc PKCE.
- Thay đổi signing algorithm, JWKS hoặc key rotation.
- Thay đổi gateway, proxy hoặc header danh tính.
- Thêm scope, role, service account hoặc trust relationship.
- Thay đổi thời hạn token, refresh policy hoặc revocation.
- Thay đổi cách lưu token ở browser, mobile hoặc backend.
- Thêm mTLS, request signing hoặc đối tác tích hợp.

Mỗi phát hiện cần liên kết endpoint, client, principal, cấu hình, bằng chứng, owner và kết quả xác minh lại.

## 16. Ví dụ thiết kế: API hồ sơ khách hàng

Giả sử một nền tảng có web application cho người dùng và một worker nội bộ gọi API hồ sơ.

### 16.1. Người dùng tương tác

- Người dùng đăng nhập qua OIDC Authorization Code Flow với PKCE.
- Client nhận phiên theo kiến trúc được chọn; nếu dùng BFF, token được giữ ở server và browser dùng cookie được bảo vệ.
- API nhận access token dành cho đúng audience.
- API xác minh issuer, chữ ký, thời hạn và scope.
- Service kiểm tra user có quyền trên hồ sơ thuộc tenant của họ.

### 16.2. Workload nội bộ

- Worker dùng workload identity hoặc Client Credentials Flow.
- Authorization server cấp token có audience của API hồ sơ và scope tối thiểu.
- API xác minh client identity và quyền trên chức năng được gọi.
- Token có thời hạn ngắn; credential được rotation hoặc federation theo policy.
- Audit log liên kết client, action và tài nguyên mà không lưu raw token.

### 16.3. Kiểm soát tổng thể

| Lớp | Kiểm soát |
|---|---|
| User authentication | OIDC, Authorization Code với PKCE |
| Workload authentication | Workload identity hoặc client credentials |
| Token validation | Signature, issuer, audience, expiry, token type |
| Authorization | Scope/role và kiểm tra quyền theo object, tenant |
| Credential storage | Secure storage, secret manager, short-lived token |
| Gateway | TLS, header hygiene, rate limit và telemetry |
| Monitoring | Failed auth, token misuse, refresh reuse và secret exposure |
| Incident response | Revoke, rotate, investigate và verify |

Ví dụ này cho thấy một API có thể nhận request từ nhiều loại client. Mỗi client cần danh tính và credential phù hợp; API vẫn áp dụng cùng nguyên tắc xác minh và authorization theo tài nguyên.

## 17. Sai lầm thường gặp

- **Coi authentication là authorization:** token hợp lệ không có nghĩa chủ thể được truy cập mọi object.
- **Dùng API key làm danh tính người dùng:** key thường nhận diện client hoặc consumer, không chứng minh người dùng cuối.
- **Nhúng client secret trong SPA hoặc mobile app:** secret có thể bị trích xuất.
- **Chấp nhận JWT chỉ vì parse được:** payload đọc được không chứng minh chữ ký hoặc claim hợp lệ.
- **Không kiểm tra audience:** token dành cho API khác được chấp nhận.
- **Tin issuer hoặc key URL từ token:** cho phép token ảnh hưởng nguồn khóa hoặc trust configuration.
- **Không rotation hoặc thu hồi credential:** secret cũ tiếp tục hoạt động sau khi không còn owner.
- **Dùng access token quá dài:** tăng khoảng thời gian credential bị lộ có thể bị lạm dụng.
- **Dùng ID token gọi API:** nhầm mục đích của ID token và access token.
- **Tin header danh tính từ client:** client có thể tự khai báo user hoặc role.
- **Fallback cho phép khi identity service lỗi:** làm suy yếu ranh giới xác thực trong tình huống sự cố.
- **Ghi raw token vào log:** tạo thêm nơi lưu credential có thể bị khai thác.
- **Dựa vào gateway mà bỏ authorization ở service:** đường truy cập khác có thể bypass gateway hoặc quyền object không được kiểm tra.

## 18. Checklist rà soát API authentication

- [ ] Mỗi API có owner, client type và cơ chế xác thực được xác định.
- [ ] Authentication và authorization được phân biệt rõ.
- [ ] Mỗi client có credential riêng, scope và thời hạn phù hợp.
- [ ] Không đặt secret trong URL, source code, frontend bundle hoặc log.
- [ ] API key có owner, entropy đủ mạnh, lưu trữ an toàn, rotation và revoke.
- [ ] Public client dùng flow phù hợp và không dựa vào client secret nhúng.
- [ ] OAuth/OIDC redirect URI, state, nonce và PKCE được xác minh theo flow.
- [ ] API phân biệt ID token, access token và refresh token.
- [ ] JWT được xác minh chữ ký, issuer, audience, thời hạn, thuật toán và loại token.
- [ ] JWKS chỉ được lấy từ issuer tin cậy; key rotation có quy trình.
- [ ] Opaque token introspection có timeout, cache và failure policy rõ ràng.
- [ ] Refresh token được bảo vệ, rotation và reuse detection được xem xét.
- [ ] Workload identity, mTLS hoặc request signing được cấu hình với quyền tối thiểu nếu cần.
- [ ] Gateway không tin header danh tính do client tự gửi.
- [ ] Backend thực hiện authorization theo endpoint, object và tenant.
- [ ] Rate limit và chống brute force phù hợp với loại client.
- [ ] Lỗi xác thực không làm lộ thông tin nội bộ và không fallback sang allow.
- [ ] Log có thể truy vết nhưng không chứa raw credential.
- [ ] Có cảnh báo, quy trình revoke/rotate và ứng cứu credential bị lộ.
- [ ] Kiểm thử được thực hiện trong phạm vi đã phê duyệt và xác minh lại sau thay đổi.

## Kết luận

API authentication xác minh danh tính của người dùng, ứng dụng hoặc workload đang gọi API. Thiết kế an toàn cần chọn cơ chế theo loại client, bảo vệ credential trong toàn bộ vòng đời và xác minh token theo issuer, audience, chữ ký, thời hạn cùng policy. Authentication phải đi cùng authorization ở cấp endpoint và object, logging không lộ secret, khả năng thu hồi và kiểm thử có phạm vi. Khi những kiểm soát này được duy trì cùng inventory và theo dõi thay đổi, tổ chức có thể giảm nguy cơ mạo danh, lạm dụng token và truy cập trái phép qua API.

