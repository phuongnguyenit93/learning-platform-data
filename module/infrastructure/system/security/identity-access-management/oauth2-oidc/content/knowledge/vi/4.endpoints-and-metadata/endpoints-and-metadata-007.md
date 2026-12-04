# TLS, hostname và kiểm tra chứng thư

Các endpoint OAuth 2.0 và OpenID Connect (OIDC) trao đổi những dữ liệu có giá trị cao: authorization code, access token, refresh token, ID token, thông tin đăng nhập client và metadata mô tả hệ thống cấp quyền. Nếu kết nối đến endpoint không được xác thực đúng, ứng dụng có thể gửi thông tin xác thực cho máy chủ giả mạo hoặc nhận metadata và khóa công khai từ nguồn không đáng tin. TLS bảo vệ kênh truyền, nhưng chỉ phát huy tác dụng khi client xác minh đúng chứng thư và hostname của máy chủ.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OIDC dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung bài trình bày các nguyên tắc giao thức và vận hành chung, không phụ thuộc Java, Spring hay một framework cụ thể.

## 1. Vì sao TLS và kiểm tra chứng thư quan trọng với OAuth/OIDC?

Một ứng dụng thường giao tiếp với nhiều endpoint trong quá trình đăng nhập và gọi API:

- Authorization endpoint để chuyển người dùng đến hệ thống đăng nhập và cấp quyền.
- Token endpoint để đổi authorization code hoặc refresh token lấy token.
- Endpoint metadata để khám phá cấu hình của Authorization Server hoặc OpenID Provider.
- JWKS endpoint để lấy khóa công khai phục vụ xác minh chữ ký token.
- UserInfo endpoint để lấy thông tin người dùng theo OIDC.
- Introspection và revocation endpoint để kiểm tra hoặc thu hồi token khi được hỗ trợ.
- Resource Server để gửi access token và truy cập API.

Các yêu cầu có thể chứa authorization code, client credential hoặc bearer token. Nếu ứng dụng kết nối đến máy chủ giả mạo, kẻ tấn công có thể thu thập dữ liệu xác thực, thay đổi phản hồi hoặc cung cấp khóa công khai giả. TLS giúp mã hóa dữ liệu trên đường truyền, phát hiện sửa đổi và xác thực máy chủ bằng chứng thư số. Để xác thực máy chủ có ý nghĩa, client phải kiểm tra cả chuỗi chứng thư lẫn việc chứng thư có đại diện cho hostname mà ứng dụng định kết nối hay không.

Ví dụ, ứng dụng được cấu hình gọi `https://login.example.test`. Chứng thư mà máy chủ trình bày phải được xác minh đến một CA mà client tin cậy và phải hợp lệ cho hostname `login.example.test`. Một chứng thư hợp lệ cho `api.example.test` không thể dùng thay thế chỉ vì nó được CA tin cậy ký.

## 2. TLS bảo vệ điều gì?

TLS (Transport Layer Security) thiết lập một kênh truyền có ba thuộc tính chính:

1. **Bí mật (confidentiality):** người quan sát trên mạng không thể đọc nội dung trao đổi khi thuật toán và cấu hình TLS an toàn.
2. **Toàn vẹn (integrity):** dữ liệu bị sửa đổi trên đường truyền sẽ bị phát hiện.
3. **Xác thực đầu bên kia:** trong HTTPS thông thường, client xác minh danh tính máy chủ dựa trên chứng thư và hostname. Với mutual TLS (mTLS), máy chủ cũng có thể yêu cầu client trình chứng thư để xác thực client ở tầng TLS.

TLS không tự quyết định người dùng được truy cập tài nguyên nào, ứng dụng có scope gì, token có đúng audience hay không, hoặc người dùng đã consent hay chưa. Những quyết định đó thuộc về OAuth/OIDC và chính sách của Resource Server. Một kết nối HTTPS hợp lệ vẫn có thể mang một access token hết hạn hoặc một yêu cầu không đủ quyền.

### HTTPS là HTTP chạy trên TLS

Khi URL dùng scheme `https`, client cần thực hiện TLS handshake trước khi gửi HTTP request. Trong handshake, hai bên thương lượng phiên bản TLS và bộ thuật toán, máy chủ trình chứng thư, client kiểm tra chứng thư và hostname, rồi hai bên thiết lập khóa phiên. Sau khi handshake thành công, HTTP request và response được truyền trong kênh TLS.

```mermaid
sequenceDiagram
    participant C as OAuth/OIDC client
    participant S as HTTPS endpoint
    C->>S: ClientHello (phiên bản, thuật toán, SNI)
    S-->>C: ServerHello và chứng thư máy chủ
    C->>C: Kiểm tra CA, chuỗi, thời hạn và hostname
    alt Chứng thư hợp lệ
        C->>S: Hoàn tất handshake và thiết lập khóa phiên
        C->>S: HTTPS request
        S-->>C: HTTPS response
    else Chứng thư không hợp lệ
        C-->>C: Dừng kết nối và báo lỗi xác minh
    end
```

Sơ đồ mô tả ở mức khái niệm. Chi tiết thông điệp khác nhau giữa TLS 1.2 và TLS 1.3, nhưng nguyên tắc quan trọng vẫn là client phải hoàn tất xác minh máy chủ trước khi gửi dữ liệu OAuth/OIDC nhạy cảm.

## 3. Chứng thư số và chuỗi tin cậy

Chứng thư máy chủ TLS thường là chứng thư X.509. Nó liên kết một danh tính máy chủ (chẳng hạn tên DNS) với khóa công khai, cùng thời hạn và thông tin về tổ chức phát hành. Máy chủ thường gửi chứng thư đầu cuối (leaf certificate) và các chứng thư trung gian cần thiết để client xây dựng chuỗi đến một trust anchor.

### Các thành phần trong chuỗi chứng thư

| Thành phần | Vai trò |
|---|---|
| Leaf/server certificate | Chứng thư được cấp cho hostname hoặc địa chỉ IP của endpoint; chứa khóa công khai của máy chủ. |
| Intermediate CA certificate | Chứng thư CA trung gian dùng để ký leaf certificate hoặc CA cấp dưới khác. |
| Root CA / trust anchor | CA gốc hoặc điểm tin cậy được cài đặt trong trust store của client. |
| Private key của máy chủ | Khóa bí mật tương ứng với khóa công khai trong leaf certificate; máy chủ dùng trong quá trình TLS theo bộ thuật toán đã thương lượng. |

Client xác minh chữ ký và đường dẫn chứng thư từ leaf qua các CA trung gian đến trust anchor được tin cậy. Chứng thư leaf không tự trở nên đáng tin chỉ vì nó tự khai báo tên một CA. Client cũng cần kiểm tra các ràng buộc trong chuỗi, mục đích sử dụng, thời hạn, thuật toán và chính sách chứng thư.

### Trust store

**Trust store** là tập hợp các CA hoặc trust anchor mà một hệ điều hành, runtime, trình duyệt hay ứng dụng tin cậy. Nhiều ứng dụng dùng kho CA của hệ điều hành hoặc môi trường chạy. Một số ứng dụng có kho tin cậy riêng hoặc bổ sung CA riêng cho môi trường doanh nghiệp.

Trust store cần được quản lý như một cấu hình bảo mật. Nếu thêm một CA không đáng tin, ứng dụng có thể chấp nhận chứng thư do CA đó cấp cho hostname nhạy cảm. Nếu bỏ một CA đang được sử dụng, kết nối đến endpoint hợp lệ có thể thất bại. Khi dùng CA nội bộ, phải phân phối trust anchor qua kênh quản trị tin cậy và giới hạn phạm vi tin cậy; không cài một chứng thư leaf bất kỳ làm CA gốc chỉ để bỏ qua lỗi kết nối.

### Kiểm tra thời hạn và mục đích sử dụng

Chứng thư có `notBefore` và `notAfter`. Client phải xác nhận thời gian hiện tại nằm trong khoảng hiệu lực, có tính đến chính sách sai lệch đồng hồ. Máy chủ hoặc client có đồng hồ sai có thể báo chứng thư chưa có hiệu lực hoặc đã hết hạn dù cấu hình còn đúng.

Client cũng cần kiểm tra mục đích sử dụng được phép, chẳng hạn `serverAuth` trong Extended Key Usage khi được quy định, Key Usage và các ràng buộc CA. Một chứng thư chỉ dành cho mục đích khác không tự động phù hợp để xác thực HTTPS server.

## 4. Hostname verification: chứng thư có đúng máy chủ cần kết nối?

Xác minh chuỗi chứng thư trả lời câu hỏi “chứng thư có được cấp bởi một CA mà tôi tin cậy không?”. Hostname verification trả lời câu hỏi “chứng thư này có đại diện cho đúng hostname trong URL mà tôi đang kết nối không?”. Cả hai kiểm tra đều cần thiết.

### Subject Alternative Name (SAN)

Tên DNS hoặc địa chỉ IP được chứng thư đại diện được khai báo trong phần **Subject Alternative Name (SAN)**. Với URL `https://login.example.test`, client cần kiểm tra chứng thư có DNS SAN phù hợp với `login.example.test`. Nếu URL dùng địa chỉ IP, chứng thư cần có IP SAN tương ứng; DNS SAN chứa chuỗi giống địa chỉ IP không thay thế IP SAN.

Không nên dựa vào Common Name (CN) như cách thay thế cho SAN. Các chuẩn và triển khai hiện đại sử dụng SAN để xác định danh tính máy chủ. Nếu SAN không có tên phù hợp, client phải báo lỗi xác minh hostname.

### Wildcard certificate

Chứng thư wildcard có thể đại diện cho một nhóm hostname theo quy tắc so khớp, ví dụ `*.example.test` thường khớp `login.example.test`. Nó không mặc nhiên khớp nhiều cấp như `auth.login.example.test`, cũng không đại diện cho domain gốc `example.test`. Cần tuân theo quy tắc wildcard của TLS client và tránh cấp wildcard quá rộng nếu không cần thiết.

Wildcard certificate tiện cho hạ tầng có nhiều subdomain, nhưng phạm vi ảnh hưởng khi private key bị lộ cũng lớn hơn. Nếu nhiều dịch vụ dùng chung một wildcard key, một máy chủ bị xâm nhập có thể làm tăng rủi ro cho các hostname khác. Có thể tách chứng thư và khóa theo dịch vụ hoặc vùng tin cậy để giới hạn tác động.

### SNI (Server Name Indication)

Một địa chỉ IP có thể phục vụ nhiều hostname. Trong TLS handshake, client thường gửi **SNI** để cho máy chủ biết hostname mà nó muốn kết nối. Máy chủ dùng thông tin đó để chọn chứng thư và cấu hình phù hợp.

SNI không thay thế hostname verification. Client vẫn phải so khớp chứng thư nhận được với hostname trong URL. Nếu client gửi SNI sai, máy chủ có thể trả chứng thư của website khác và client phải từ chối nếu chứng thư không khớp.

## 5. Quy trình client xác minh chứng thư HTTPS

Khi kết nối đến endpoint OAuth/OIDC, một client có thể áp dụng quy trình khái niệm sau:

1. Phân tích URL và lấy hostname hoặc địa chỉ IP cần kết nối.
2. Thiết lập TLS đến đúng máy chủ; gửi SNI phù hợp khi dùng hostname.
3. Nhận leaf certificate và chuỗi chứng thư do máy chủ cung cấp.
4. Xây dựng đường dẫn chứng thư đến trust anchor trong trust store.
5. Kiểm tra chữ ký, ràng buộc CA, thuật toán, Key Usage và Extended Key Usage theo chính sách.
6. Kiểm tra thời hạn hiệu lực và các yêu cầu thu hồi chứng thư theo chính sách của môi trường.
7. So khớp hostname/IP trong URL với SAN của leaf certificate.
8. Chỉ hoàn tất kết nối HTTPS và gửi HTTP request khi mọi kiểm tra bắt buộc đều thành công.

Nếu bất kỳ bước xác minh bắt buộc nào thất bại, client cần dừng kết nối và không gửi authorization code, client secret, refresh token hoặc access token. Không được biến lỗi chứng thư thành cảnh báo có thể bỏ qua trong luồng sản xuất.

## 6. TLS phiên bản và cấu hình an toàn

Các endpoint mới nên hỗ trợ TLS 1.3 và tối thiểu TLS 1.2 khi còn cần tương thích với client hợp lệ. TLS 1.0 và TLS 1.1 đã lỗi thời, không nên bật cho hệ thống mới. Cấu hình cipher suite cần theo khuyến nghị hiện hành của nền tảng và tiêu chuẩn bảo mật; loại bỏ thuật toán yếu, chế độ mã hóa lỗi thời và cấu hình cho phép hạ cấp không an toàn.

Một số nguyên tắc vận hành:

- Ưu tiên TLS 1.3; chỉ duy trì TLS 1.2 với cấu hình an toàn khi có yêu cầu tương thích.
- Tắt SSL và các phiên bản TLS cũ không còn được hỗ trợ.
- Dùng chứng thư có khóa và thuật toán phù hợp với chính sách hiện hành.
- Bảo vệ private key trong hệ thống quản lý khóa, HSM hoặc kho bí mật phù hợp.
- Tự động gia hạn và triển khai chứng thư trước khi hết hạn; giám sát thời gian còn lại.
- Không cho phép downgrade hoặc fallback sang HTTP khi TLS thất bại.
- Với website tương tác trong trình duyệt, cân nhắc HSTS để trình duyệt chỉ kết nối bằng HTTPS sau khi đã thiết lập chính sách.

TLS 1.3 thường giảm số vòng trao đổi khi thiết lập kết nối và loại bỏ nhiều thuật toán cũ. Tuy nhiên, nâng phiên bản TLS không sửa được lỗi hostname, trust store hoặc cấu hình endpoint. Cả phiên bản giao thức lẫn xác minh danh tính máy chủ đều phải đúng.

## 7. Thu hồi chứng thư và trạng thái tin cậy

Một chứng thư có thể bị thu hồi trước ngày hết hạn nếu private key bị lộ, domain không còn thuộc quyền kiểm soát, hoặc CA phát hiện cấp sai. Hai cơ chế phổ biến để phân phối thông tin thu hồi là:

- **CRL (Certificate Revocation List):** danh sách chứng thư đã bị thu hồi do CA phát hành.
- **OCSP (Online Certificate Status Protocol):** cơ chế hỏi trạng thái của một chứng thư với OCSP responder. OCSP stapling cho phép máy chủ gửi kèm phản hồi OCSP trong TLS handshake theo khả năng hỗ trợ.

Việc kiểm tra thu hồi trong thực tế phụ thuộc loại client, CA, chính sách và môi trường mạng. Một số client kiểm tra CRL/OCSP, một số dùng cơ chế khác hoặc có hành vi khác nhau khi không liên hệ được responder. Tổ chức cần xác định rõ chính sách cho endpoint nhạy cảm, kiểm tra khả năng hỗ trợ của client và theo dõi sự cố thu hồi. Không nên mặc định rằng mọi TLS client đều kiểm tra thu hồi giống nhau.

Nếu chứng thư bị thu hồi, cần triển khai chứng thư thay thế, bảo vệ hoặc thay khóa riêng khi có nguy cơ lộ khóa, cập nhật cấu hình load balancer/proxy và kiểm tra các node backend. Với sự cố khóa bị lộ, chỉ cấp chứng thư mới nhưng vẫn dùng lại private key cũ có thể không giải quyết được rủi ro.

## 8. TLS trong các endpoint OAuth 2.0 và OIDC

### Authorization endpoint

Authorization endpoint thường được mở trong trình duyệt. TLS bảo vệ phiên đăng nhập, consent và phản hồi chuyển hướng trên đường truyền. Client phải chuyển hướng đến endpoint HTTPS được lấy từ cấu hình hoặc metadata của issuer đã tin cậy. Không gửi người dùng đến endpoint chỉ vì URL xuất hiện trong một tham số không được xác minh.

Redirect URI của client cũng là một phần của ranh giới tin cậy. Ứng dụng web trong môi trường thực tế cần callback HTTPS thuộc quyền kiểm soát của mình. Ứng dụng native có ngoại lệ loopback hoặc cơ chế redirect được RFC 8252 quy định; ngoại lệ này không có nghĩa có thể dùng HTTP tùy ý cho mọi callback.

### Token endpoint

Token endpoint nhận authorization code, refresh token và thông tin xác thực client tùy grant. Client phải xác minh TLS và hostname trước khi gửi các dữ liệu này. Không tắt xác minh chứng thư chỉ để xử lý lỗi kết nối đến token endpoint.

Nếu token endpoint trả redirect HTTP, client không nên tự động chuyển tiếp credential hoặc request body nhạy cảm sang hostname khác. Hãy kiểm tra cấu hình endpoint và chính sách redirect; chỉ chấp nhận hành vi được đặc tả và tin cậy, tránh để authorization code hoặc client credential bị gửi sang một host không mong muốn.

### Discovery và Authorization Server Metadata

OIDC Discovery cung cấp tài liệu metadata của OpenID Provider, thường được lấy qua URL well-known dựa trên issuer. OAuth Authorization Server Metadata được mô tả trong RFC 8414. Metadata có thể chứa các URL như `issuer`, `authorization_endpoint`, `token_endpoint`, `jwks_uri`, `userinfo_endpoint`, `revocation_endpoint` và `introspection_endpoint`, cùng danh sách grant, response type, scope và phương thức xác thực được hỗ trợ.

Client cần bắt đầu từ issuer đã được cấu hình hoặc được tổ chức tin cậy. Khi tải metadata:

1. Kết nối đến URL discovery/metadata qua HTTPS và xác minh chứng thư cùng hostname.
2. Kiểm tra giá trị `issuer` trong tài liệu khớp chính xác với issuer đã cấu hình và tin cậy.
3. Kiểm tra các endpoint URL theo chính sách tin cậy của hệ thống; endpoint nhạy cảm phải dùng HTTPS.
4. Không tự động chuyển credential hoặc token đến một hostname mới chỉ vì metadata thay đổi; thay đổi nguồn endpoint cần được kiểm soát và giám sát.
5. Cache metadata theo quy tắc phù hợp và xử lý thay đổi có kiểm soát, tránh dùng dữ liệu cũ vô thời hạn hoặc tải lại không giới hạn.

Metadata là dữ liệu cấu hình có ảnh hưởng trực tiếp đến nơi client gửi code, token và request xác minh khóa. Nếu client chấp nhận metadata từ issuer không tin cậy hoặc không kiểm tra issuer, kẻ tấn công có thể hướng client đến endpoint do mình kiểm soát. Với hệ thống cho phép người dùng tự nhập issuer, cần kiểm soát danh sách issuer và chống SSRF khi backend tải metadata hoặc JWKS từ URL do người dùng cung cấp.

### JWKS endpoint

`jwks_uri` cung cấp tập khóa công khai mà client hoặc Resource Server dùng để xác minh chữ ký token theo giao thức và profile liên quan. HTTPS và hostname verification bảo vệ kết nối đến nguồn khóa. Tuy nhiên, TLS hợp lệ không thay thế việc kiểm tra khóa có thuộc đúng issuer và thuật toán có được phép hay không.

Resource Server phải gắn JWKS với issuer đã tin cậy, chọn khóa phù hợp với `kid` và thuật toán được chính sách cho phép, kiểm tra chữ ký và các claim như `iss`, `aud`, `exp`. Không chấp nhận khóa từ một URL do token tự do chỉ định nếu URL đó chưa được tin cậy. Khi issuer xoay vòng khóa, cache và quá trình tải JWKS cần hỗ trợ cập nhật an toàn, đồng thời tránh việc một token giả có thể ép hệ thống tải liên tục hoặc tải từ nguồn tùy ý.

### UserInfo, introspection và revocation endpoint

UserInfo endpoint nhận access token để trả về thông tin người dùng theo OIDC. Introspection endpoint cho phép bên được ủy quyền hỏi trạng thái token opaque hoặc token theo profile hỗ trợ. Revocation endpoint nhận token cần thu hồi. Các endpoint này đều cần được gọi qua HTTPS và hostname được xác minh trước khi gửi bearer token hoặc credential client.

Với mọi endpoint, hãy xác minh đúng hostname và issuer, không đưa token vào URL, không ghi token vào log và không gửi token đến host khác qua redirect ngoài chính sách. Resource Server vẫn phải thực thi kiểm tra quyền ngay cả khi kết nối TLS thành công.

## 9. TLS termination tại load balancer hoặc reverse proxy

Trong hạ tầng thực tế, TLS có thể kết thúc tại load balancer, API gateway hoặc reverse proxy thay vì tại tiến trình ứng dụng. Khi đó có hai đoạn kết nối:

```mermaid
flowchart LR
    C[Browser / mobile / service] -->|HTTPS: TLS leg 1| P[Load balancer / reverse proxy]
    P -->|TLS nội bộ hoặc kênh được bảo vệ: TLS leg 2| A[OAuth/OIDC application]
```

TLS leg 1 bảo vệ kết nối từ client đến proxy. Nếu proxy chuyển tiếp request qua mạng nội bộ bằng HTTP thuần, dữ liệu có thể bị đọc hoặc sửa trên đoạn mạng đó. Mạng nội bộ không mặc nhiên an toàn; hãy dùng TLS giữa proxy và backend hoặc một cơ chế bảo vệ tương đương theo mô hình đe dọa.

Khi proxy kết thúc TLS, backend có thể nhận các header mô tả scheme, hostname hoặc địa chỉ client. Chỉ tin các header như `Forwarded` hoặc `X-Forwarded-Proto` từ proxy được xác thực và kiểm soát; client bên ngoài không được phép tự gửi giá trị làm backend hiểu nhầm request đến qua HTTPS. Cấu hình sai có thể tạo redirect HTTP, cookie không có thuộc tính Secure hoặc URL endpoint sai.

Nếu dùng mTLS giữa các thành phần nội bộ, cần xác minh chứng thư client ở proxy/backend và gắn danh tính chứng thư với quyền dịch vụ được phép. Không xem việc request đến từ mạng nội bộ là bằng chứng đủ để bỏ xác thực hoặc phân quyền.

## 10. Mutual TLS và ranh giới với OAuth client authentication

Trong HTTPS thông thường, client xác minh chứng thư máy chủ. Với **mutual TLS (mTLS)**, máy chủ cũng yêu cầu client trình chứng thư và chứng minh quyền sở hữu private key tương ứng. mTLS có thể dùng để xác thực workload hoặc confidential client trong các môi trường yêu cầu danh tính máy-với-máy mạnh.

OAuth 2.0 có profile xác thực client bằng mutual TLS trong RFC 8705. Profile này cũng mô tả certificate-bound access token, trong đó token được ràng buộc với chứng thư client để giảm khả năng token bị đánh cắp rồi dùng từ một client khác. Resource Server cần xác minh token và bằng chứng chứng thư theo đúng profile.

Phân biệt ba việc sau:

- TLS server authentication xác minh máy chủ mà client đang kết nối.
- mTLS client authentication xác minh client/workload ở tầng TLS.
- OAuth client authentication xác minh client tại token endpoint theo phương thức đã đăng ký; phương thức đó có thể là client secret, private key JWT, mTLS hoặc cách khác được hỗ trợ.

Các lớp này có thể phối hợp nhưng không tự động thay thế nhau. mTLS không chứng minh người dùng cuối đã đăng nhập; access token vẫn cần scope, audience và quyền phù hợp. Một chứng thư client hợp lệ cũng không có nghĩa client được phép truy cập mọi API.

## 11. Quản lý chứng thư trong vòng đời dịch vụ

Chứng thư TLS thường có thời hạn hữu hạn. Vận hành an toàn cần có quy trình cấp, triển khai, gia hạn, xoay khóa và thu hồi.

### Cấp phát

Trước khi xin chứng thư, xác định chính xác hostname hoặc IP cần bảo vệ, môi trường, chủ sở hữu, nơi kết thúc TLS và CA phù hợp. Chỉ đưa vào SAN những tên cần thiết và thuộc quyền kiểm soát. Private key nên được tạo và lưu ở nơi hạn chế truy cập; trong môi trường có yêu cầu cao, cân nhắc HSM hoặc dịch vụ quản lý khóa.

### Gia hạn và xoay vòng

Thiết lập cảnh báo trước ngày hết hạn và tự động hóa gia hạn khi có thể. Khi triển khai chứng thư mới, xác nhận mọi node, proxy, gateway và vùng triển khai đã nhận đúng chứng thư cùng chuỗi trung gian. Kiểm tra hostname, thời hạn và endpoint sau khi thay đổi. Nếu xoay cả private key, bảo đảm khóa mới được triển khai đúng và khóa cũ được xử lý an toàn.

### Thu hồi và ứng phó lộ khóa

Khi private key bị lộ hoặc chứng thư không còn đáng tin, thu hồi chứng thư, phát hành cặp khóa/chứng thư mới, cập nhật tất cả điểm kết thúc TLS và kiểm tra log truy cập. Nếu chứng thư dùng chung cho nhiều hostname hoặc dịch vụ, xác định toàn bộ phạm vi ảnh hưởng. Xóa bản sao private key cũ khỏi nơi lưu trữ có thể truy cập và rà soát quyền đã dùng để lấy khóa.

### Giám sát

Theo dõi ngày hết hạn, lỗi handshake, hostname mismatch, chuỗi thiếu intermediate, thay đổi CA, thay đổi `jwks_uri`, lỗi OCSP/CRL theo chính sách và sự kiện triển khai chứng thư. Cảnh báo nên có thông tin endpoint, hostname, môi trường và dấu thời gian, nhưng không chứa token hoặc bí mật.

## 12. Cách kiểm tra TLS và hostname

Có thể dùng các công cụ dòng lệnh phổ biến để kiểm tra endpoint trong môi trường phát triển hoặc điều tra. Chỉ chạy kiểm tra với hostname và hệ thống mà bạn được phép kiểm thử.

### Kiểm tra bằng curl

```bash
curl --verbose --show-error \
  https://login.example.test/.well-known/openid-configuration
```

`curl` thông thường xác minh chứng thư và hostname theo trust store của môi trường. Tùy chọn verbose giúp quan sát thông tin kết nối và lỗi TLS. Không thêm `-k` hoặc `--insecure` trong kiểm tra xác minh vì các tùy chọn đó bỏ qua lỗi chứng thư.

### Kiểm tra chứng thư và SNI bằng OpenSSL

```bash
openssl s_client \
  -connect login.example.test:443 \
  -servername login.example.test \
  -verify_hostname login.example.test \
  -verify_return_error \
  -showcerts
```

Lệnh minh họa yêu cầu máy chủ trả chứng thư phù hợp với SNI, kiểm tra hostname và báo lỗi xác minh. Kết quả còn phụ thuộc trust store và phiên bản OpenSSL. Có thể cần chỉ định CA bundle phù hợp với môi trường; không nên chữa lỗi bằng cách tắt xác minh.

### Danh sách kiểm tra trước khi đưa vào sử dụng

- [ ] URL endpoint dùng HTTPS và hostname đúng với cấu hình issuer.
- [ ] Chuỗi chứng thư xây dựng được đến trust anchor được quản lý tin cậy.
- [ ] Leaf certificate còn hạn và có SAN phù hợp với hostname/IP.
- [ ] Chứng thư có mục đích sử dụng và thuật toán phù hợp.
- [ ] Client hỗ trợ phiên bản TLS an toàn và không fallback sang HTTP.
- [ ] Metadata trả về có `issuer` khớp chính xác issuer đã tin cậy.
- [ ] Các endpoint và JWKS URL được kiểm tra theo chính sách tin cậy.
- [ ] Không có tùy chọn bỏ qua xác minh chứng thư trong cấu hình sản xuất.
- [ ] Proxy và backend bảo vệ cả hai đoạn kết nối theo mô hình đe dọa.
- [ ] Chứng thư có quy trình gia hạn, xoay vòng, thu hồi và giám sát.

## 13. Những lỗi thường gặp và cách xử lý

| Lỗi | Nguyên nhân thường gặp | Cách xử lý đúng |
|---|---|---|
| Certificate expired | Chứng thư hết hạn hoặc node chưa được cập nhật | Gia hạn và triển khai đồng bộ; kiểm tra mọi node, proxy và đồng hồ hệ thống. |
| Hostname mismatch | SAN không khớp hostname trong URL hoặc client kết nối sai host | Sửa URL hoặc cấp chứng thư có SAN đúng; không bỏ hostname verification. |
| Unknown CA / unable to build chain | Thiếu intermediate, trust store không có CA tin cậy hoặc CA nội bộ chưa được phân phối | Cấu hình chuỗi đầy đủ và phân phối trust anchor qua kênh quản trị đáng tin. |
| Certificate not yet valid | Đồng hồ sai hoặc chứng thư được cấp với thời điểm bắt đầu trong tương lai | Đồng bộ thời gian và kiểm tra lại thời hạn chứng thư. |
| Wrong certificate returned | SNI sai, proxy chọn nhầm virtual host hoặc cấu hình binding sai | Kiểm tra SNI, hostname, cấu hình listener và chứng thư trên từng node. |
| TLS handshake failure | Phiên bản TLS, cipher suite, thuật toán hoặc yêu cầu client certificate không tương thích | Đối chiếu chính sách hai đầu, bật phiên bản/cấu hình an toàn được hỗ trợ. |
| Metadata endpoint đổi hostname | Cấu hình issuer hoặc metadata thay đổi ngoài dự kiến | Xác minh issuer và thay đổi với chủ sở hữu; không tự gửi credential đến host mới. |
| Backend tạo redirect HTTP | Proxy kết thúc TLS nhưng backend không nhận biết scheme gốc đáng tin cậy | Cấu hình proxy header có kiểm soát và bảo vệ kết nối proxy-backend. |

Không nên giải quyết các lỗi trên bằng cách tắt xác minh chứng thư, chấp nhận mọi CA, bỏ hostname check hoặc chuyển dữ liệu nhạy cảm qua HTTP. Những cách làm đó biến một lỗi cấu hình có thể điều tra thành lỗ hổng cho phép giả mạo máy chủ.

## 14. Những nhầm lẫn cần tránh

- **“Có HTTPS là endpoint chắc chắn đáng tin.”** HTTPS chỉ xác thực máy chủ theo CA và hostname mà client tin cậy; ứng dụng còn phải xác minh issuer, metadata và token theo OAuth/OIDC.
- **“Chứng thư được CA tin cậy ký thì hostname nào cũng dùng được.”** Chứng thư phải khớp SAN với hostname hoặc IP trong URL.
- **“SNI đã gửi đúng nên không cần hostname verification.”** SNI giúp máy chủ chọn chứng thư; client vẫn phải kiểm tra chứng thư được trả về.
- **“TLS xác minh người dùng.”** TLS server certificate xác minh endpoint; xác thực người dùng thuộc OIDC hoặc cơ chế danh tính khác.
- **“mTLS thay thế access token và scope.”** mTLS xác thực client ở tầng kết nối; API vẫn cần quyết định quyền tài nguyên.
- **“TLS kết thúc ở load balancer nên mạng nội bộ an toàn.”** Đoạn proxy đến backend vẫn cần bảo vệ theo mô hình đe dọa.
- **“Chỉ cần tải metadata qua HTTPS là có thể tin mọi URL trong đó.”** Cần xác minh issuer, chính sách endpoint và nguồn JWKS; không tự động chuyển token đến host lạ.
- **“Có thể tắt xác minh chứng thư tạm thời trong production.”** Tùy chọn bỏ qua xác minh làm mất khả năng chống giả mạo máy chủ và có thể làm lộ credential/token.

## 15. Ghi nhớ

TLS bảo vệ bí mật và toàn vẹn của kết nối, đồng thời giúp client xác thực máy chủ. Để HTTPS an toàn, client phải xác minh chuỗi chứng thư đến trust anchor đáng tin, kiểm tra thời hạn và mục đích sử dụng, rồi so khớp SAN với hostname hoặc IP trong URL. SNI giúp máy chủ chọn chứng thư nhưng không thay thế hostname verification. Các endpoint authorization, token, discovery, JWKS, UserInfo, introspection, revocation và Resource Server đều cần kết nối an toàn. Metadata phải gắn với issuer đã tin cậy; JWKS phải thuộc đúng nguồn; token vẫn cần xác minh chữ ký/trạng thái, issuer, audience, thời hạn và quyền. mTLS có thể bổ sung xác thực client/workload nhưng không thay thế xác thực người dùng hay phân quyền API. Không bỏ qua lỗi chứng thư trong môi trường sản xuất; hãy xử lý bằng cách sửa hostname, chuỗi CA, thời gian, cấu hình TLS hoặc quy trình cấp và xoay vòng chứng thư.

## Tài liệu chuẩn tham khảo

- RFC 8446 — *The Transport Layer Security (TLS) Protocol Version 1.3*.
- RFC 9110 — *HTTP Semantics*, phần URI và HTTPS liên quan.
- RFC 9525 — *Service Identity in TLS*, hướng dẫn xác minh danh tính dịch vụ.
- RFC 8414 — *OAuth 2.0 Authorization Server Metadata*.
- OpenID Connect Discovery 1.0 — cơ chế khám phá metadata của OpenID Provider.
- RFC 8252 — *OAuth 2.0 for Native Apps*, quy tắc redirect và loopback cho ứng dụng native.
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*.
