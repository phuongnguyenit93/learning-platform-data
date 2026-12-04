# FAPI và lựa chọn profile theo yêu cầu bảo mật

OAuth 2.0 và OpenID Connect (OIDC) cung cấp các cơ chế nền tảng để ủy quyền và xác thực. Với ứng dụng thông thường, triển khai đúng OAuth 2.0 Security Best Current Practice (BCP), OIDC Core và các biện pháp bảo vệ phù hợp có thể đáp ứng nhu cầu. Nhưng với API có giá trị cao, dữ liệu tài chính, thanh toán hoặc hệ sinh thái nhiều tổ chức, hệ thống cần một tập yêu cầu bảo mật chặt chẽ và nhất quán hơn.

Financial-grade API (FAPI) là nhóm profile bảo mật do OpenID Foundation phát triển cho các API có yêu cầu bảo vệ cao. FAPI lựa chọn và siết chặt các cơ chế OAuth/OIDC, quy định cách các thành phần phối hợp và tạo cơ sở để kiểm thử khả năng tương thích. FAPI không phải một giao thức xác thực mới và cũng không thay thế OAuth 2.0 hoặc OIDC.

Việc chọn profile cần bắt đầu từ rủi ro của tài nguyên, loại giao dịch, client, threat model và yêu cầu pháp lý/nghiệp vụ. Không nên chọn FAPI chỉ vì tên gọi “financial”, cũng không nên áp dụng một số cơ chế riêng lẻ rồi tự tuyên bố hệ thống tuân thủ FAPI. Bài học này thuộc module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC: phân biệt vai trò OAuth/OIDC, baseline thông thường và các profile FAPI; xác định khi nào cần mức bảo vệ cao; hiểu các cơ chế như PAR, PKCE và sender-constrained token; lập kế hoạch triển khai và kiểm thử. Nội dung áp dụng đa nền tảng, không phụ thuộc Java, Spring hoặc Spring Security.

## FAPI giải quyết vấn đề gì?

API có giá trị cao thường đối mặt với rủi ro lớn hơn một ứng dụng đọc nội dung thông thường:

- Một access token bị đánh cắp có thể cho phép xem dữ liệu tài chính hoặc thực hiện giao dịch.
- Một authorization request bị sửa có thể khiến người dùng chấp thuận sai resource, scope hoặc thông tin giao dịch.
- Nhiều bên độc lập cùng tham gia: ứng dụng của bên thứ ba, authorization server, resource server, ngân hàng hoặc nhà cung cấp dữ liệu.
- Request và response đi qua nhiều thành phần trung gian, gateway và hạ tầng vận hành khác nhau.
- Các tổ chức cần một hợp đồng bảo mật có thể kiểm thử, chứng nhận và đối chiếu giữa nhiều nhà cung cấp.

FAPI đưa ra profile OAuth/OIDC với các yêu cầu bảo mật nâng cao để giảm bề mặt tấn công và tăng khả năng tương tác giữa các bên. Các profile hướng đến môi trường có dữ liệu hoặc giao dịch nhạy cảm, chẳng hạn open banking, thanh toán, dịch vụ tài chính và những API có mức rủi ro tương đương.

FAPI không tự quyết định ai được xem tài khoản, hạn mức chuyển tiền hoặc dữ liệu nào được chia sẻ. Resource server vẫn phải thực thi authorization theo người dùng, client, tenant, tài nguyên và ngữ cảnh giao dịch. FAPI tăng độ an toàn của luồng cấp và sử dụng token; chính sách nghiệp vụ vẫn do hệ thống cung cấp API xác định.

## Phân biệt OAuth 2.0, OIDC và FAPI

| Thành phần | Mục tiêu chính | Câu hỏi được trả lời |
|---|---|---|
| OAuth 2.0 | Ủy quyền truy cập tài nguyên | Client được phép gọi API nào, với phạm vi quyền nào? |
| OpenID Connect | Xác thực người dùng và truyền thông tin đăng nhập | Người dùng đã xác thực là ai trong ngữ cảnh client? |
| FAPI | Profile bảo mật cho triển khai OAuth/OIDC có yêu cầu cao | Các thành phần phải tuân theo tập quy tắc nào để giảm rủi ro và tương tác an toàn? |

Một ứng dụng tài chính có thể dùng OIDC để đăng nhập người dùng, OAuth 2.0 để cấp quyền truy cập dữ liệu và FAPI để siết chặt cách request authorization, xác minh client, bảo vệ token và trao đổi với API. FAPI không biến ID token thành access token và không thay đổi nguyên tắc rằng resource server phải nhận access token dành cho chính nó.

FAPI cũng không thay thế các kiểm soát ngoài OAuth/OIDC như bảo vệ thiết bị, quản lý khóa, chống gian lận, phân quyền nghiệp vụ, giám sát giao dịch, bảo mật mạng và quy trình vận hành.

## Chọn mức bảo vệ từ rủi ro

Profile nên được chọn sau khi đánh giá tác động nếu credential, request hoặc phiên bị xâm phạm. Một cách phân loại thực tế:

| Mức rủi ro | Ví dụ | Hướng triển khai |
|---|---|---|
| Thấp | Nội dung công khai, dữ liệu không nhạy cảm, không có thao tác ghi | OAuth/OIDC theo BCP hiện hành, PKCE khi dùng authorization code, redirect URI chính xác, token audience/scope hẹp |
| Trung bình | Hồ sơ cá nhân, dữ liệu nội bộ, thao tác cập nhật có thể khôi phục | Bổ sung client authentication phù hợp, refresh token rotation hoặc sender constraint, kiểm soát session, giám sát và thu hồi |
| Cao | Dữ liệu tài chính, thông tin tài khoản, thanh toán hoặc lệnh giao dịch | Đánh giá FAPI profile phù hợp, yêu cầu PAR và các kiểm soát theo profile, sender-constrained token, xác thực client mạnh, kiểm thử tương thích và giám sát giao dịch |
| Rất cao hoặc có quy định riêng | Chuyển tiền giá trị lớn, hệ sinh thái open finance được quản lý, nhiều tổ chức tham gia | Dùng profile/phiên bản được cơ quan quản lý hoặc hệ sinh thái yêu cầu; bổ sung xác nhận giao dịch, risk engine, audit và quy trình ứng cứu |

Đây là khung đánh giá, không phải bảng phân loại pháp lý. Yêu cầu của cơ quan quản lý, hợp đồng hệ sinh thái, chính sách dữ liệu và threat model có thể bắt buộc một profile cụ thể dù ứng dụng có vẻ đơn giản.

## Các profile và cách lựa chọn

### OAuth/OIDC baseline theo BCP

Đây là nền tảng cho phần lớn triển khai. Hệ thống cần tuân theo OAuth 2.0 Security Best Current Practice, OIDC Core nếu có đăng nhập và các RFC/profile liên quan.

Các điểm cơ bản gồm:

- Dùng Authorization Code Flow với PKCE, ưu tiên S256.
- Không dùng Implicit Grant hoặc Resource Owner Password Credentials Grant cho ứng dụng mới.
- Kiểm tra redirect URI chặt chẽ và chống open redirect.
- Ràng buộc authorization response với giao dịch bằng state; dùng nonce cho OIDC theo yêu cầu.
- Xác minh issuer, audience, chữ ký, thời hạn và loại token.
- Giới hạn scope/resource và bảo vệ refresh token.
- Dùng TLS và client authentication thích hợp với loại client.

BCP là nền tảng bảo mật chung; nó không tự đồng nghĩa với việc một triển khai đạt FAPI.

### FAPI 1.0

FAPI 1.0 có các profile như Read-Only và Advanced, được xây dựng cho những hệ sinh thái API tài chính đã triển khai phiên bản này. Advanced đưa ra các yêu cầu mạnh hơn cho luồng OAuth, client authentication, request/response và bảo vệ token so với baseline thông thường.

Nếu hệ sinh thái hoặc hợp đồng tích hợp yêu cầu FAPI 1.0, phải triển khai đúng phiên bản, profile, errata và bộ conformance test được yêu cầu. Không tự chuyển một phần yêu cầu từ FAPI 2.0 vào FAPI 1.0 rồi gọi đó là triển khai tương thích.

### FAPI 2.0 Security Profile

FAPI 2.0 Security Profile là profile mới hơn, thiết kế để bảo vệ API có mức rủi ro cao bằng các yêu cầu OAuth hiện đại. Các cơ chế trọng tâm gồm authorization code, PKCE, Pushed Authorization Requests (PAR), client authentication mạnh và access token được ràng buộc với người gửi (sender-constrained) theo profile/cấu hình được hỗ trợ.

Khi chọn FAPI 2.0, cần dùng đúng tài liệu profile và phiên bản được hệ sinh thái chấp nhận. Không suy diễn rằng mọi extension thường gặp trong FAPI 1.0 Advanced, chẳng hạn một kiểu authorization response cụ thể, đều tự động là yêu cầu giống hệt trong FAPI 2.0. Hãy triển khai chính xác các MUST/SHOULD của phiên bản đã chọn.

### FAPI 2.0 Message Signing

Message Signing là profile bổ sung dành cho trường hợp cần bảo vệ tính toàn vẹn và nguồn gốc của thông điệp ở cấp ứng dụng, ví dụ một thông điệp cần được ký và xác minh độc lập với kênh truyền. Đây là nhu cầu khác với việc chỉ xác minh access token.

Không phải mọi API dùng FAPI đều cần Message Signing. Chỉ chọn khi threat model và yêu cầu nghiệp vụ cần chữ ký ở cấp thông điệp, và các bên tham gia có thể quản lý khóa, canonicalization, xác minh chữ ký và vòng đời chứng thư tương ứng. Message Signing không thay thế TLS, OAuth authorization hoặc kiểm tra quyền ở resource server.

## Cơ chế quan trọng trong profile bảo mật cao

FAPI sử dụng các chuẩn OAuth/OIDC và RFC liên quan. Cần hiểu mục tiêu của từng cơ chế thay vì xem chúng là các checkbox có thể thay thế nhau.

| Cơ chế | Chuẩn liên quan | Vai trò trong bảo vệ request |
|---|---|---|
| Authorization Code + PKCE | OAuth 2.0 và PKCE | Ràng buộc authorization code với client đã khởi tạo giao dịch |
| Pushed Authorization Requests (PAR) | RFC 9126 | Gửi authorization parameters qua back-channel đến authorization server; browser chỉ mang request_uri tham chiếu |
| JWT-Secured Authorization Request (JAR) | RFC 9101 | Đóng gói request parameters trong request object có chữ ký và/hoặc mã hóa theo cấu hình |
| Sender-constrained token bằng mTLS | RFC 8705 | Ràng buộc token với chứng thư client để giảm nguy cơ token bị sao chép và dùng ở nơi khác |
| DPoP | RFC 9449 | Dùng proof ký bằng khóa client để ràng buộc token/request với người giữ khóa |
| Rich Authorization Requests (RAR) | RFC 9396 | Biểu diễn quyền chi tiết theo cấu trúc, chẳng hạn loại giao dịch hoặc tài nguyên cụ thể |
| OAuth 2.0 Authorization Server Metadata | RFC 8414 | Công bố endpoint và capability của authorization server theo metadata |

Một profile có thể yêu cầu hoặc giới hạn cách dùng một số cơ chế. Luôn đối chiếu đúng tài liệu FAPI và cấu hình hệ sinh thái; không mặc định mọi cơ chế trong bảng đều bắt buộc trong mọi profile.

## PAR: đưa authorization request ra khỏi front-channel

Trong luồng thông thường, browser được chuyển hướng đến authorization endpoint với nhiều tham số như client_id, scope, redirect_uri, state và code_challenge. Các tham số này đi qua front-channel và có thể xuất hiện trong URL hoặc lịch sử điều hướng.

Pushed Authorization Requests (PAR) cho phép client gửi authorization parameters trực tiếp đến PAR endpoint của authorization server qua back-channel đã được bảo vệ. Server xác minh client/request rồi trả một request_uri ngắn hạn. Browser sau đó được chuyển đến authorization endpoint với client_id và request_uri thay vì mang toàn bộ authorization request.

~~~mermaid
sequenceDiagram
    participant C as OAuth client
    participant AS as Authorization server
    participant B as Browser
    participant U as Người dùng
    C->>AS: PAR request qua back-channel
    AS->>AS: Xác minh client và request parameters
    AS-->>C: request_uri và expires_in
    C->>B: Mở authorization endpoint với request_uri
    B->>AS: Authorization request tham chiếu
    AS->>U: Xác thực và consent
    AS-->>B: Redirect với authorization response
    B-->>C: Callback về redirect URI
~~~

PAR giúp giảm việc lộ hoặc sửa authorization parameters trên front-channel và cho phép authorization server xác minh request sớm. Tuy nhiên, PAR không tự bảo vệ mọi bước sau đó: client vẫn cần PKCE, state, redirect URI chính xác, xác minh response và bảo vệ token.

request_uri là tham chiếu có thời hạn, không phải access token. Client phải dùng đúng URI do PAR endpoint trả về, tuân thủ thời hạn và quy tắc sử dụng của provider. Không tự tạo request_uri hoặc tái sử dụng request đã hết hạn.

## JAR: bảo vệ authorization request bằng request object

JWT-Secured Authorization Request (JAR) cho phép đóng gói tham số authorization trong một JWT request object. Tùy cấu hình, request object có thể được ký để xác nhận nguồn gốc/tính toàn vẹn và có thể được mã hóa để bảo vệ nội dung.

JAR giúp authorization server xác minh request object theo client/key đã đăng ký. PAR và JAR có thể được dùng cùng nhau khi profile yêu cầu: client gửi request object qua PAR endpoint và browser chỉ tham chiếu request đã được đẩy lên server.

Chữ ký request object không thay thế xác minh authorization response, PKCE hoặc access token. Hệ thống phải thống nhất thuật toán, khóa, thời hạn, audience và cách xử lý request object theo profile; không chấp nhận JWT request tùy ý từ client.

## Sender-constrained token: giảm nguy cơ bearer token bị phát lại

Bearer access token có thể được sử dụng bởi bất kỳ bên nào sở hữu token. Nếu token bị lấy từ log, memory, proxy hoặc thiết bị, attacker có thể thử gửi token từ một máy khác trước khi token hết hạn.

Sender-constrained token gắn token với một khóa hoặc chứng thư. Khi sử dụng token, client phải chứng minh quyền sở hữu tương ứng:

- **mTLS-bound token:** client dùng certificate/private key trong TLS; resource server xác minh token gắn với certificate đó.
- **DPoP-bound token:** client tạo proof JWT mới cho request bằng private key; resource server xác minh proof và ràng buộc với token.

Sender constraint làm token bị sao chép đơn lẻ khó sử dụng ở nơi khác. Nó không bảo vệ khi attacker kiểm soát cả client và khóa, hoặc có thể yêu cầu ứng dụng hợp lệ ký proof thay mình. Khóa cần được bảo vệ, xoay vòng và thu hồi; resource server phải thực sự kiểm tra binding, không chỉ nhận token như bearer thông thường.

## Client authentication mạnh

Confidential client cần chứng minh danh tính tại token endpoint và các endpoint theo yêu cầu profile. Các phương thức có thể gồm:

- private_key_jwt: client ký assertion bằng private key đã đăng ký; authorization server xác minh public key.
- mTLS client authentication: client trình chứng thư được tin cậy trong TLS handshake.
- Client secret-based authentication chỉ khi profile và chính sách cho phép; cần quản lý secret an toàn và xoay vòng.

Public client như SPA hoặc ứng dụng native không thể giữ shared client secret như bí mật. Không nhúng secret vào binary hay JavaScript rồi coi đó là client authentication mạnh. Với public client, cần tuân thủ cách nhận diện client và các biện pháp bảo vệ được profile cho phép, bao gồm PKCE và sender constraint/rotation khi áp dụng.

## Scope, resource và quyền chi tiết

Profile bảo mật cao không làm scope trở nên tự động chính xác. Client vẫn cần yêu cầu quyền tối thiểu và resource server vẫn phải kiểm tra quyền trên đối tượng cụ thể.

Ví dụ scope tổng quát:

~~~text
accounts.read
payments.create
payments.status.read
~~~

Với thao tác nhạy cảm, scope có thể chưa đủ để mô tả chính xác giao dịch. Rich Authorization Requests (RAR) cho phép biểu diễn authorization_details có cấu trúc, ví dụ loại giao dịch, tài khoản nguồn, người nhận hoặc giới hạn giao dịch theo schema mà authorization server và resource server đã thống nhất.

RAR không tự bảo đảm người dùng đã xác nhận nội dung giao dịch. Ứng dụng cần hiển thị rõ thông tin quan trọng, ràng buộc sự chấp thuận với nội dung chính xác và để backend xác minh quyền/giao dịch. Không nhận thông tin tài khoản hoặc người nhận chỉ từ client mà không kiểm tra server-side.

## Chọn FAPI 1.0 hay FAPI 2.0

Quyết định phụ thuộc yêu cầu hệ sinh thái, khả năng của provider và vòng đời hệ thống:

| Tiêu chí | FAPI 1.0 | FAPI 2.0 |
|---|---|---|
| Tình huống thường gặp | Hệ sinh thái đã triển khai profile FAPI 1.0, hợp đồng hoặc quy định yêu cầu phiên bản này | Thiết kế mới hoặc nâng cấp sang profile hiện đại hơn khi hệ sinh thái/provider hỗ trợ |
| Profile | Read-Only và Advanced | Security Profile; Message Signing là profile riêng khi cần bảo vệ thông điệp |
| Tương thích | Phải tuân thủ chính xác phiên bản/errata được yêu cầu | Phải tuân thủ đúng FAPI 2.0 profile và phiên bản được chấp nhận |
| Nâng cấp | Có thể cần duy trì để tương thích đối tác hiện hữu | Cần kiểm tra hỗ trợ PAR, PKCE, sender constraint, client auth và bộ conformance |
| Rủi ro | Triển khai sai hoặc pha trộn yêu cầu giữa các phiên bản | Giả định profile mới tự động tương thích ngược hoặc mọi provider hỗ trợ đầy đủ |

Không chọn profile chỉ dựa trên tên phiên bản. Trước khi nâng cấp, lập ma trận đối tác và xác nhận authorization server, client, gateway, resource server, thư viện và hệ thống chứng nhận đều hỗ trợ cùng profile.

## Quy trình lựa chọn profile

Một quy trình lựa chọn có thể thực hiện theo các bước:

1. **Phân loại dữ liệu và hành động:** xác định API chỉ đọc dữ liệu công khai, dữ liệu cá nhân hay có giao dịch tài chính/ghi dữ liệu.
2. **Đánh giá tác động:** ước lượng thiệt hại nếu credential, request hoặc phiên bị xâm phạm.
3. **Lập threat model:** xem xét attacker ở browser, thiết bị, mạng, client, authorization server, resource server và thành phần trung gian.
4. **Xác định yêu cầu bên ngoài:** quy định, hợp đồng đối tác, hệ sinh thái open banking/open finance và profile phiên bản nào bắt buộc.
5. **Chọn baseline:** áp dụng OAuth 2.0 Security BCP và OIDC Core phù hợp trước; xác định khoảng trống so với mức rủi ro.
6. **Chọn FAPI profile:** dùng FAPI 1.0 nếu hệ sinh thái yêu cầu; cân nhắc FAPI 2.0 Security Profile cho triển khai mới/high-risk khi các bên hỗ trợ.
7. **Chọn extension cần thiết:** PAR/JAR, mTLS hoặc DPoP, RAR và Message Signing theo yêu cầu profile và threat model.
8. **Kiểm tra khả năng provider:** đối chiếu endpoint, thuật toán, client authentication, token binding, metadata và hành vi lỗi.
9. **Kiểm thử tương thích:** chạy conformance test phù hợp, kiểm tra negative cases và tích hợp đầu-cuối với đối tác.
10. **Vận hành và giám sát:** quản lý khóa, chứng thư, token lifetime, thu hồi, sự kiện bất thường và quy trình ứng cứu.

~~~mermaid
flowchart TD
    A[Phân loại API và dữ liệu] --> B[Đánh giá tác động và threat model]
    B --> C{Có yêu cầu pháp lý/hệ sinh thái?}
    C -- Có --> D[Chọn đúng profile/phiên bản bắt buộc]
    C -- Không --> E[Áp dụng OAuth BCP và OIDC baseline]
    E --> F{Rủi ro ở mức cao?}
    F -- Có --> G[Đánh giá FAPI 2.0 Security Profile]
    F -- Không --> H[Giữ baseline và kiểm soát phù hợp]
    D --> I[Kiểm tra capability của các bên]
    G --> I
    H --> I
    I --> J[Conformance và negative testing]
    J --> K[Triển khai, giám sát và ứng cứu]
~~~

## Kiểm thử conformance và negative cases

FAPI là profile có yêu cầu cụ thể; kiểm thử happy path là chưa đủ. Cần kiểm tra cả trường hợp request sai, token không hợp lệ và thành phần không tuân thủ.

Các nhóm kiểm thử:

- PAR request thiếu tham số bắt buộc, client authentication sai, request_uri hết hạn hoặc bị dùng lại sai cách.
- PKCE thiếu code_verifier, verifier không khớp challenge hoặc dùng phương thức không được phép.
- Redirect URI không khớp chính xác, open redirect hoặc authorization response bị gửi đến client khác.
- Issuer, audience, chữ ký, thời hạn hoặc token type không hợp lệ.
- Sender-constrained token được gửi mà không có proof/certificate phù hợp.
- DPoP proof sai method/URL, hết hạn, bị phát lại hoặc dùng nonce không hợp lệ khi nonce được yêu cầu.
- Client assertion hết hạn, sai audience, sai issuer/subject hoặc bị phát lại.
- Scope/resource/authorization_details vượt grant hoặc không khớp giao dịch được chấp thuận.
- Khóa ký hoặc chứng thư bị xoay vòng, hết hạn hoặc thu hồi.
- Resource server nhận request qua đường truy cập trực tiếp, bỏ qua gateway hoặc policy enforcement point.

Conformance testing kiểm tra khả năng tuân thủ profile theo bộ test tương ứng. Nó không thay thế threat modeling, kiểm thử bảo mật ứng dụng, kiểm tra cấu hình production hoặc đánh giá vận hành. Chứng nhận của một sản phẩm cũng không tự chứng minh toàn bộ hệ thống tích hợp đã cấu hình đúng.

## Vận hành khóa, chứng thư và token

Profile bảo mật cao làm tăng yêu cầu quản lý khóa và chứng thư. Tổ chức cần:

- Lưu private key trong HSM, key management service hoặc vùng bảo vệ phù hợp với loại client.
- Không chia sẻ một private key giữa nhiều client hoặc môi trường không liên quan.
- Có quy trình đăng ký public key, xoay vòng, thu hồi và khôi phục khi khóa bị lộ.
- Theo dõi thời hạn chứng thư mTLS và tránh để chứng thư hết hạn gây gián đoạn.
- Giới hạn thuật toán và độ dài khóa theo profile, tiêu chuẩn mật mã và chính sách tổ chức.
- Bảo vệ client assertion, DPoP proof, authorization code và token khỏi log.
- Đặt access token lifetime phù hợp; refresh token phải rotation hoặc sender-constrain theo profile/chính sách.
- Có cơ chế thu hồi grant/token và truyền trạng thái đến resource server khi cần.
- Theo dõi tỷ lệ lỗi PAR, token endpoint, introspection, chữ ký, client authentication và DPoP/mTLS validation.

Không coi việc sử dụng private_key_jwt hoặc mTLS là hoàn tất bảo mật client. Nếu private key bị đánh cắp, attacker có thể giả mạo client; cần giới hạn quyền khóa, phát hiện bất thường và có quy trình vô hiệu hóa credential nhanh.

## Ví dụ: API thanh toán cho đối tác

Một tổ chức cung cấp Payments API cho nhiều đối tác fintech. API hỗ trợ tạo lệnh thanh toán và truy vấn trạng thái giao dịch:

1. Nhóm sản phẩm phân loại payments.create là hành động rủi ro cao vì có thể làm phát sinh chuyển tiền.
2. Nhóm bảo mật xác định threat model gồm giả mạo client, đánh cắp token, sửa authorization request và replay request.
3. Hệ sinh thái yêu cầu FAPI 2.0 Security Profile; authorization server và các đối tác phải hỗ trợ đúng profile.
4. Client dùng Authorization Code với PKCE và PAR theo yêu cầu profile; client authentication và sender-constrained token được cấu hình theo phương thức đã thống nhất.
5. Người dùng chấp thuận quyền cần thiết; nếu cần giới hạn theo tài khoản/người nhận/giao dịch, hệ thống biểu diễn authorization details theo schema đã thống nhất.
6. Resource server xác minh token, audience, scope, sender constraint và quyền trên tài khoản/giao dịch.
7. Trước khi thực hiện lệnh, backend kiểm tra trạng thái giao dịch, hạn mức, người nhận và yêu cầu xác nhận giao dịch theo chính sách.
8. Hệ thống ghi audit, giám sát replay, bất thường client, lỗi proof và các lần thu hồi token.
9. Đội tích hợp chạy conformance test và negative test với từng đối tác trước khi production.

FAPI giảm nguy cơ tấn công vào luồng cấp quyền và sử dụng token, nhưng không thay thế kiểm tra số dư, hạn mức, chống gian lận, xác nhận người nhận hoặc xử lý idempotency của lệnh thanh toán.

## Những lỗi thường gặp

- Cho rằng FAPI là giao thức thay thế OAuth 2.0/OIDC.
- Dùng OIDC ID token làm access token để gọi API.
- Cho rằng mọi API tài chính đều bắt buộc cùng một profile bất kể quy định/hệ sinh thái.
- Chọn FAPI 2.0 nhưng một đối tác chỉ hỗ trợ FAPI 1.0 mà không có kế hoạch tương thích.
- Tự chọn vài cơ chế như PAR hoặc mTLS rồi tuyên bố đạt FAPI.
- Cho rằng PAR thay thế PKCE, state hoặc kiểm tra redirect URI.
- Cho rằng JAR, JARM, PAR và DPoP là các tên gọi cho cùng một cơ chế.
- Dùng sender-constrained token nhưng resource server không xác minh proof/certificate binding.
- Cho rằng Message Signing cần thiết cho mọi API hoặc thay thế TLS.
- Dựa vào conformance test mà bỏ qua kiểm thử bảo mật và vận hành production.
- Cho rằng FAPI thay thế authorization nghiệp vụ, chống gian lận hoặc xác nhận giao dịch.
- Không có quy trình xoay vòng/thu hồi private key và chứng thư.

## Checklist lựa chọn và triển khai

- [ ] Phân loại dữ liệu, hành động và tác động nếu token/request bị lộ hoặc sửa đổi.
- [ ] Lập threat model cho client, browser/device, authorization server, resource server và mạng.
- [ ] Xác định yêu cầu pháp lý, hợp đồng và hệ sinh thái về profile/phiên bản.
- [ ] Áp dụng OAuth 2.0 Security BCP và OIDC Core làm baseline phù hợp.
- [ ] Chọn đúng FAPI 1.0 hoặc FAPI 2.0 theo yêu cầu và khả năng đối tác.
- [ ] Đối chiếu từng yêu cầu MUST/SHOULD trong đúng tài liệu profile và phiên bản.
- [ ] Cấu hình Authorization Code + PKCE S256 và redirect URI chính xác.
- [ ] Dùng PAR/JAR khi profile và kiến trúc yêu cầu; hiểu rõ vai trò riêng của từng cơ chế.
- [ ] Dùng client authentication và sender-constrained token phù hợp; kiểm tra binding ở resource server.
- [ ] Giới hạn scope, audience/resource và authorization details theo giao dịch.
- [ ] Bảo vệ khóa, chứng thư, client assertion và token; có quy trình rotation/revocation.
- [ ] Chạy conformance test và negative testing với từng bên tích hợp.
- [ ] Có giám sát, audit, xử lý sự cố và quy trình thu hồi hoạt động trong production.
- [ ] Không dùng chứng nhận profile thay cho kiểm thử toàn hệ thống và authorization nghiệp vụ.

## Tự kiểm tra

1. OAuth 2.0, OIDC và FAPI giải quyết những vấn đề nào khác nhau?
2. Vì sao FAPI được xem là profile bảo mật thay vì giao thức mới?
3. Khi nào OAuth/OIDC baseline có thể phù hợp và khi nào cần đánh giá FAPI?
4. FAPI 1.0 và FAPI 2.0 cần được chọn theo những ràng buộc nào?
5. PAR bảo vệ authorization request như thế nào và không thay thế cơ chế nào?
6. JAR khác PAR ở vai trò gì?
7. Sender-constrained token giúp giảm rủi ro bearer token bị đánh cắp ra sao?
8. Khi nào cần cân nhắc RAR hoặc Message Signing?
9. Vì sao conformance test không chứng minh toàn bộ hệ thống production an toàn?
10. FAPI không thay thế những kiểm soát nghiệp vụ nào trong một API thanh toán?

Người học nắm vững bài này khi có thể đánh giá rủi ro API, chọn baseline hoặc đúng FAPI profile theo yêu cầu hệ sinh thái, giải thích vai trò của PAR/PKCE/JAR/sender constraint và lập kế hoạch kiểm thử, vận hành khóa và thu hồi phù hợp.
