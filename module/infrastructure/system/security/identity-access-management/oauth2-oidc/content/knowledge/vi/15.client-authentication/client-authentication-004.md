# mTLS client authentication khi được hỗ trợ

Mutual TLS (mTLS) cho phép hai đầu của kết nối TLS xác thực chứng thư của nhau. Trong OAuth 2.0, Authorization Server có thể dùng chứng thư TLS phía client để xác thực confidential client tại token endpoint hoặc các endpoint được hỗ trợ. Cách này thường được gọi là **mTLS client authentication**. Client chứng minh quyền sở hữu khóa riêng tương ứng với chứng thư trong quá trình bắt tay TLS, thay vì chỉ gửi `client_secret` trong HTTP request.

mTLS chỉ có thể dùng khi Authorization Server công bố và hỗ trợ phương thức này, client đã đăng ký đúng chứng thư/định danh chứng thư, và hạ tầng TLS chuyển tiếp danh tính client một cách đáng tin cậy. Cần phân biệt mTLS client authentication với **certificate-bound access token**: xác thực client ở token endpoint không tự động làm access token bị ràng buộc với chứng thư. Muốn bảo vệ việc gọi API bằng proof-of-possession, Authorization Server phải phát hành token có ràng buộc chứng thư và Resource Server phải kiểm tra ràng buộc đó theo RFC 8705.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. mTLS client authentication giải quyết vấn đề gì?

Trong OAuth 2.0, confidential client cần chứng minh danh tính khi gọi token endpoint. Một số phương thức phổ biến là `client_secret_basic`, `client_secret_post`, `private_key_jwt` và mTLS client authentication. Với mTLS, client trình chứng thư trong TLS handshake và chứng minh đang nắm giữ khóa riêng tương ứng. Authorization Server kiểm tra chứng thư và đối chiếu danh tính chứng thư với client registration.

Luồng khái quát:

1. Tổ chức đăng ký client và cấu hình phương thức mTLS được Authorization Server hỗ trợ.
2. Client được cấp chứng thư client cùng khóa riêng, hoặc tự quản lý cặp khóa/chứng thư theo mô hình self-signed đã đăng ký.
3. Client kết nối HTTPS đến endpoint mTLS của Authorization Server.
4. Trong TLS handshake, server yêu cầu client certificate; client gửi certificate chain hoặc chứng thư được cấu hình và chứng minh quyền sở hữu khóa riêng.
5. Authorization Server kiểm tra chuỗi tin cậy, thời hạn, mục đích sử dụng, trạng thái thu hồi và ánh xạ chứng thư đến client đã đăng ký.
6. Nếu xác thực thành công, client tiếp tục gửi yêu cầu OAuth, ví dụ đổi authorization code hoặc refresh token.
7. Authorization Server xử lý grant và trả token response theo quyền đã cấp.

```mermaid
sequenceDiagram
    participant C as OAuth confidential client
    participant AS as Authorization Server
    participant CA as PKI / Certificate Authority
    C->>CA: Đăng ký và nhận chứng thư client
    CA-->>C: Certificate + chain
    C->>AS: HTTPS kết nối tới mTLS endpoint
    AS-->>C: TLS CertificateRequest
    C->>AS: Client certificate + proof of private key
    AS->>AS: Xác minh chain, thời hạn, purpose, revocation và client mapping
    AS-->>C: TLS handshake thành công
    C->>AS: Token request (grant_type, code, redirect_uri, ...)
    AS->>AS: Xác thực OAuth client và kiểm tra grant
    AS-->>C: Token response hoặc lỗi
```

mTLS xác thực đầu cuối kết nối TLS. Nó không thay thế việc kiểm tra authorization code, PKCE, redirect URI, `state`, scope, audience hoặc các điều kiện của grant. Đây là các lớp bảo vệ khác nhau.

## 2. Hai phương thức mTLS client authentication trong RFC 8705

RFC 8705 định nghĩa hai phương thức xác thực client dựa trên chứng thư TLS:

| Phương thức | Mô hình chứng thư | Cách Authorization Server tin cậy client |
|---|---|---|
| `tls_client_auth` | Chứng thư được cấp bởi CA thuộc hệ thống PKI mà Authorization Server tin cậy. | Xác minh chuỗi chứng thư đến trust anchor và đối chiếu thuộc tính chứng thư đã đăng ký với client. |
| `self_signed_tls_client_auth` | Client dùng chứng thư tự ký. | So khớp khóa công khai/chứng thư với khóa đã đăng ký, thường qua `jwks` hoặc `jwks_uri` của client. |

Hai phương thức đều yêu cầu client chứng minh quyền sở hữu khóa riêng trong TLS handshake. Khác biệt nằm ở cách thiết lập niềm tin vào chứng thư:

- Với `tls_client_auth`, niềm tin bắt nguồn từ PKI và CA được Authorization Server cấu hình tin cậy.
- Với `self_signed_tls_client_auth`, niềm tin bắt nguồn từ khóa công khai mà client đã đăng ký với Authorization Server; chứng thư tự ký không được tin chỉ vì chữ ký tự ký hợp lệ.

Không được tự động chuyển từ một phương thức sang phương thức khác khi xác thực thất bại. Client registration phải khai báo phương thức cụ thể và Authorization Server phải thực thi đúng phương thức đó.

## 3. Đăng ký client và ánh xạ chứng thư

Authorization Server cần biết chứng thư nào thuộc client nào. RFC 8705 mô tả metadata để đăng ký thông tin nhận diện chứng thư cho `tls_client_auth`, bao gồm các thuộc tính subject DN hoặc Subject Alternative Name (SAN) tương ứng. Tùy profile và sản phẩm, việc ánh xạ có thể dựa vào:

- Subject Distinguished Name (DN), chẳng hạn `CN=payments-client,OU=Platform,O=Example Corp,C=VN`.
- SAN DNS name.
- SAN URI.
- SAN IP address hoặc email, nếu phương thức và chính sách triển khai cho phép.

Ví dụ metadata khái niệm:

```json
{
  "client_id": "payments-service",
  "token_endpoint_auth_method": "tls_client_auth",
  "tls_client_auth_san_dns": "payments-client.example.test"
}
```

Ví dụ trên chỉ minh họa ý tưởng đăng ký. Tên trường chính xác phải theo RFC 8705 và khả năng của Authorization Server; không tự tạo metadata riêng rồi giả định mọi nhà cung cấp hỗ trợ. Khi dùng `self_signed_tls_client_auth`, client đăng ký khóa công khai tương ứng bằng `jwks` hoặc `jwks_uri` theo dynamic/static client registration được hỗ trợ.

### Quy tắc ánh xạ

- Client ID là định danh OAuth của ứng dụng; chứng thư là bằng chứng xác thực được gắn với client đó.
- Chỉ chấp nhận chứng thư khớp với metadata đã đăng ký cho đúng client.
- Không ánh xạ chỉ bằng Common Name nếu profile yêu cầu SAN hoặc hệ thống có nguy cơ trùng tên.
- Không chấp nhận một chứng thư hợp lệ về PKI nhưng chưa được liên kết với client hiện tại.
- Nếu client có nhiều chứng thư trong giai đoạn xoay vòng, chỉ chấp nhận các chứng thư đã được đăng ký và còn trong thời gian hiệu lực.

## 4. Authorization Server cần xác minh chứng thư như thế nào?

Việc TLS handshake thành công chưa đủ để quyết định client OAuth hợp lệ. Authorization Server cần kiểm tra cả chứng thư lẫn mối liên hệ giữa chứng thư và client registration.

Các kiểm tra thường gồm:

1. **Certificate chain:** chứng thư được ký bởi CA/trust anchor được cấu hình tin cậy; chain không bị đứt hoặc sai thứ tự.
2. **Validity period:** `notBefore` và `notAfter` phù hợp với thời điểm hiện tại, có xét sai lệch đồng hồ theo chính sách.
3. **Key usage và EKU:** chứng thư được phép dùng cho client authentication theo profile PKI, thường cần Extended Key Usage phù hợp như `clientAuth`.
4. **Certificate status:** kiểm tra thu hồi bằng CRL, OCSP hoặc cơ chế PKI được tổ chức lựa chọn; không giả định chứng thư chưa hết hạn thì chưa bị thu hồi.
5. **Subject/SAN mapping:** thuộc tính chứng thư phải khớp metadata đã đăng ký cho đúng `client_id`.
6. **Algorithm policy:** thuật toán chữ ký, loại khóa và độ dài khóa phải nằm trong chính sách được phép.
7. **Private-key possession:** TLS handshake phải chứng minh client đang nắm giữ khóa riêng; chỉ gửi một file certificate không đủ.
8. **Client binding:** yêu cầu OAuth phải được xử lý trong ngữ cảnh client đã xác thực; không để client ID trong body ghi đè danh tính lấy từ chứng thư.

Nếu bất kỳ kiểm tra bắt buộc nào thất bại, Authorization Server phải từ chối xác thực client và không cấp token. Phản hồi lỗi không nên tiết lộ chi tiết trust store, tên CA nội bộ hoặc thông tin khóa nhạy cảm.

## 5. Cấu hình token endpoint và các endpoint khác

mTLS client authentication thường được sử dụng tại token endpoint. Tùy Authorization Server, nó cũng có thể được hỗ trợ tại introspection endpoint, revocation endpoint hoặc các endpoint OAuth khác yêu cầu client authentication.

Client phải xác định rõ endpoint nào yêu cầu mTLS và dùng đúng hostname/port được nhà cung cấp công bố. Một số nền tảng cung cấp hostname riêng cho mTLS, một số nền tảng dùng cùng endpoint với chính sách TLS khác. Không tự giả định rằng mọi endpoint trong cùng domain đều yêu cầu hoặc chấp nhận client certificate.

Ví dụ token request sau khi TLS handshake mTLS đã thành công:

```http
POST /token HTTP/1.1
Host: mtls.login.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=payments.read
```

Trong ví dụ, bằng chứng xác thực client nằm ở TLS handshake; request body không cần gửi `client_secret`. Authorization Server vẫn kiểm tra grant, client registration, scope và chính sách cấp token. Nếu client dùng Authorization Code Grant, request còn có `code`, `redirect_uri` và các tham số cần thiết khác; PKCE vẫn được xác minh theo giao dịch.

## 6. mTLS client authentication không đồng nghĩa certificate-bound access token

Đây là khác biệt quan trọng nhất khi thiết kế:

- **mTLS client authentication:** chứng thư xác thực client khi client kết nối đến Authorization Server, ví dụ tại token endpoint.
- **Certificate-bound access token:** access token được ràng buộc với chứng thư client; khi gọi Resource Server, client phải chứng minh đang sở hữu khóa riêng tương ứng với chứng thư đó.

Một client có thể dùng mTLS để xác thực khi lấy access token nhưng Authorization Server vẫn phát hành bearer token thông thường. Nếu token là bearer token, bất kỳ bên nào có token đều có thể thử sử dụng token trong thời hạn hiệu lực, trừ các biện pháp khác của hệ thống. Việc token được lấy qua mTLS không tự biến nó thành proof-of-possession token.

Khi Authorization Server hỗ trợ certificate-bound access token theo RFC 8705, nó đưa thông tin ràng buộc chứng thư vào token, thường qua claim `cnf` với thumbprint chứng thư `x5t#S256`. Resource Server cần:

1. Xác minh access token theo issuer, chữ ký hoặc introspection, audience/resource, thời hạn và quyền.
2. Đọc claim confirmation `cnf` theo profile được hỗ trợ.
3. Lấy chứng thư client được dùng trong TLS connection của request API.
4. Tính thumbprint SHA-256 theo định dạng quy định và so khớp với `cnf.x5t#S256`.
5. Từ chối request nếu chứng thư không khớp hoặc không có bằng chứng TLS client certificate phù hợp.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: mTLS token request (client certificate)
    AS->>AS: Xác thực client bằng chứng thư
    AS-->>C: Access token có cnf.x5t#S256
    C->>RS: API request qua mTLS + access token
    RS->>RS: Xác minh access token và audience
    RS->>RS: Tính thumbprint chứng thư TLS
    RS->>RS: So khớp cnf.x5t#S256
    alt Chứng thư khớp
        RS-->>C: Cho phép tiếp tục kiểm tra scope/quyền
    else Không khớp hoặc thiếu chứng thư
        RS-->>C: Từ chối request
    end
```

Certificate-bound token giảm nguy cơ token bị sử dụng lại từ một máy khác chỉ nắm giữ chuỗi token. Tuy nhiên, nếu kẻ tấn công lấy được cả token lẫn quyền truy cập khóa riêng/chứng thư hoặc kiểm soát được client, rủi ro vẫn tồn tại.

## 7. mTLS ở Resource Server và TLS termination

Để xác minh certificate-bound access token, Resource Server cần biết chứng thư client thực sự đã tham gia TLS handshake. Nếu TLS kết thúc tại CDN, load balancer hoặc reverse proxy, ứng dụng phía sau có thể không trực tiếp thấy client certificate.

Các rủi ro cần xử lý:

- Proxy có thể bỏ chứng thư client hoặc không truyền thông tin cần thiết đến Resource Server.
- Header như `X-Client-Cert` có thể bị client bên ngoài giả mạo nếu proxy không xóa header đầu vào và thiết lập lại giá trị tin cậy.
- Kênh proxy-to-resource-server có thể không được bảo vệ hoặc không xác thực proxy.
- Một proxy có thể xác thực client certificate nhưng ánh xạ sai certificate sang request downstream.

Nếu TLS termination nằm ở proxy, cần thiết kế trust boundary rõ:

1. Proxy là thành phần duy nhất được phép xác thực client certificate ở biên.
2. Proxy loại bỏ mọi header chứng thư do client gửi trực tiếp.
3. Proxy chỉ chèn metadata chứng thư sau khi xác minh TLS handshake.
4. Kết nối proxy-to-backend được bảo vệ bằng TLS/mTLS nội bộ và backend chỉ tin proxy đã xác thực.
5. Backend xác minh rằng metadata chứng thư được ràng buộc với đúng request, không thể phát lại hoặc sửa đổi trên đường truyền.
6. Nếu không thể đảm bảo chuỗi tin cậy, Resource Server không được coi header chứng thư là bằng chứng possession.

Khi có thể, xác minh certificate-bound token tại thành phần thực sự kết thúc TLS hoặc thiết kế đường truyền mTLS end-to-end đến Resource Server. Không nên giả định một header thông thường tương đương với client certificate đã được TLS xác thực.

## 8. Vòng đời chứng thư client

Chứng thư client có vòng đời và rủi ro vận hành riêng. Chứng thư hết hạn, bị thu hồi hoặc khóa riêng bị lộ có thể làm client không thể xác thực hoặc khiến kẻ tấn công mạo danh client.

### Cấp phát

- Xác minh chủ sở hữu client và mục đích sử dụng chứng thư.
- Dùng CA và profile PKI được tổ chức phê duyệt.
- Đặt subject/SAN có thể ánh xạ rõ ràng đến client registration.
- Giới hạn thời hạn theo chính sách; không cấp chứng thư thời hạn quá dài chỉ để giảm công việc vận hành.
- Lưu khóa riêng trong HSM, KMS hoặc kho bí mật phù hợp khi khả thi; hạn chế quyền đọc và xuất khóa.

### Xoay vòng

1. Cấp chứng thư mới trước khi chứng thư hiện tại hết hạn.
2. Đăng ký chứng thư mới với Authorization Server và cập nhật mapping cần thiết.
3. Cho phép khoảng thời gian chồng lấn có kiểm soát nếu hệ thống hỗ trợ nhiều chứng thư.
4. Triển khai client dùng chứng thư mới và xác minh token endpoint hoạt động.
5. Gỡ chứng thư cũ khỏi registration sau khi xác nhận không còn client hợp lệ sử dụng.
6. Kiểm tra log xác thực để phát hiện client còn gửi chứng thư cũ.

### Thu hồi và xử lý lộ khóa

Khi khóa riêng bị nghi ngờ lộ:

- Thu hồi chứng thư qua CA/PKI và cập nhật trạng thái thu hồi theo chính sách.
- Gỡ chứng thư/khóa khỏi client registration hoặc vô hiệu hóa client nếu cần.
- Xoay khóa và cấp chứng thư mới sau khi khắc phục nguyên nhân.
- Đánh giá token/grant được cấp trong khoảng thời gian bị ảnh hưởng; thu hồi refresh token hoặc grant liên quan theo khả năng.
- Kiểm tra request bất thường tại token, introspection, revocation và Resource Server.
- Không chỉ xóa file certificate ở máy client rồi coi sự cố đã được xử lý; cần vô hiệu hóa niềm tin ở phía Authorization Server và các thành phần liên quan.

## 9. Lưu trữ và bảo vệ khóa riêng

Chứng thư công khai có thể được phân phối, nhưng khóa riêng phải được bảo vệ như credential có giá trị cao.

- Không commit private key vào source control, container image, package hoặc file cấu hình công khai.
- Hạn chế quyền truy cập theo workload identity và nguyên tắc least privilege.
- Ưu tiên HSM/KMS hoặc cơ chế ký/handshake có bảo vệ phần cứng khi môi trường hỗ trợ.
- Có quy trình backup/restore phù hợp mà không tạo bản sao khóa tràn lan.
- Theo dõi việc sử dụng khóa, thay đổi quyền, export và lỗi xác thực.
- Tách chứng thư/khóa giữa production, staging, development và các client khác nhau.
- Không dùng chung một private key cho nhiều client nếu không có thiết kế và chấp thuận rõ ràng.

## 10. Khi nào nên dùng mTLS client authentication?

mTLS phù hợp khi tổ chức có khả năng vận hành PKI và cần xác thực client bằng chứng thư, ví dụ:

- Dịch vụ nội bộ hoặc B2B có danh tính workload ổn định.
- Hệ thống tài chính, thanh toán hoặc tích hợp đối tác có yêu cầu xác thực máy mạnh.
- Client confidential có hạ tầng quản lý chứng thư và khóa riêng tốt.
- Kiến trúc cần ràng buộc access token với client certificate để giảm nguy cơ token replay từ môi trường khác.

mTLS có chi phí vận hành đáng kể: cấp phát CA, gia hạn, thu hồi, phân phối trust anchor, xử lý TLS termination, hỗ trợ nhiều endpoint và khắc phục lỗi chứng thư. Nếu tổ chức không thể quản lý PKI an toàn, việc bật mTLS nhưng không kiểm soát vòng đời chứng thư có thể tạo ra điểm lỗi mới. Hãy so sánh với các phương thức khác như `private_key_jwt` theo threat model, khả năng nền tảng và chính sách tổ chức.

## 11. So sánh mTLS với các phương thức xác thực client khác

| Phương thức | Bằng chứng client | Ưu điểm | Rủi ro/vận hành |
|---|---|---|---|
| `client_secret_basic` | Shared secret trong HTTP Basic Authorization | Đơn giản, được hỗ trợ rộng | Secret có thể bị lộ qua cấu hình/log; cần rotation và lưu trữ bí mật. |
| `private_key_jwt` | JWT client assertion ký bằng private key | Không gửi shared secret; có thể dùng khóa ký được quản lý tập trung | Cần quản lý khóa, `aud`, `exp`, `jti`, assertion replay và JWKS. |
| `tls_client_auth` | Chứng thư PKI và private key trong TLS handshake | Dựa trên PKI, xác thực ở tầng kết nối | Cần vận hành CA, mapping chứng thư, revocation và TLS termination. |
| `self_signed_tls_client_auth` | Chứng thư tự ký đã đăng ký và private key | Không cần CA công khai; client quản lý khóa riêng | Cần quản lý đăng ký khóa/chứng thư và xoay vòng chính xác. |

Không có phương thức nào tự động phù hợp với mọi client. Chọn dựa trên khả năng bảo vệ khóa, hạ tầng PKI, mô hình triển khai, yêu cầu tương tác và mức rủi ro của API.

## 12. Lỗi thường gặp

- **Cho rằng mTLS được bật mặc định:** phải kiểm tra metadata và cấu hình client/endpoint của Authorization Server.
- **Nhầm mTLS client authentication với certificate-bound token:** token chỉ bị ràng buộc chứng thư khi Authorization Server phát hành theo profile và Resource Server kiểm tra `cnf`.
- **Tin mọi chứng thư có chain hợp lệ:** vẫn phải ánh xạ chứng thư đến đúng `client_id` và kiểm tra purpose, thời hạn, revocation.
- **Chỉ kiểm tra Common Name:** có thể trùng hoặc không đáp ứng profile; dùng subject/SAN mapping theo RFC và registration.
- **Tin header chứng thư từ internet:** client có thể tự gửi header giả; proxy phải xóa đầu vào và chỉ chèn dữ liệu sau khi xác minh.
- **Bỏ qua TLS termination:** backend có thể không có bằng chứng client certificate đáng tin nếu proxy không chuyển tiếp theo kênh bảo vệ.
- **Dùng chung private key giữa môi trường:** lộ khóa ở staging có thể ảnh hưởng production.
- **Không có quy trình xoay vòng:** chứng thư hết hạn làm ngừng dịch vụ hoặc buộc phải dùng chứng thư cũ quá lâu.
- **Không thu hồi khi lộ khóa:** kẻ tấn công có thể tiếp tục xác thực cho đến khi niềm tin bị vô hiệu hóa.
- **Cho rằng mTLS thay thế PKCE/state/redirect URI validation:** các cơ chế này bảo vệ những phần khác nhau của authorization flow.

## 13. Ma trận kiểm thử

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Client có chứng thư PKI hợp lệ, đã đăng ký | TLS handshake và client authentication thành công. |
| Chứng thư do CA không tin cậy cấp | Từ chối handshake hoặc client authentication. |
| Chứng thư hết hạn | Từ chối. |
| Chứng thư bị thu hồi | Từ chối theo chính sách kiểm tra revocation. |
| Chứng thư hợp lệ nhưng subject/SAN không khớp client | Từ chối client authentication. |
| Chứng thư tự ký chưa đăng ký | Từ chối `self_signed_tls_client_auth`. |
| Private key không tương ứng với certificate | TLS proof-of-possession thất bại. |
| Client gửi `client_id` khác với mapping chứng thư | Từ chối; không cho body/header ghi đè client identity. |
| Chứng thư mới được đăng ký trong giai đoạn rotation | Chỉ các chứng thư được cho phép mới xác thực được. |
| Chứng thư cũ đã gỡ khỏi registration | Từ chối chứng thư cũ. |
| Header certificate giả gửi trực tiếp đến backend | Backend không tin header do client tự cung cấp. |
| Certificate-bound token với chứng thư đúng | Resource Server xác minh `cnf.x5t#S256` và tiếp tục kiểm tra quyền. |
| Certificate-bound token với chứng thư khác | Resource Server từ chối request. |
| Bearer token lấy qua mTLS nhưng không có `cnf` | Không tự coi token là certificate-bound; xử lý theo profile bearer token. |

## 14. Ghi nhớ

mTLS client authentication dùng chứng thư TLS và bằng chứng sở hữu khóa riêng để xác thực confidential client với Authorization Server khi phương thức này được hỗ trợ và đăng ký. RFC 8705 định nghĩa `tls_client_auth` dựa trên PKI và `self_signed_tls_client_auth` dựa trên chứng thư tự ký đã đăng ký. Authorization Server phải xác minh chain, thời hạn, mục đích, trạng thái thu hồi, subject/SAN và mapping đến đúng client. mTLS client authentication không tự động ràng buộc access token với chứng thư; certificate-bound access token cần claim `cnf` và Resource Server phải so khớp thumbprint chứng thư TLS. Cần bảo vệ private key, quản lý cấp phát/xoay vòng/thu hồi, và thiết kế trust boundary khi TLS kết thúc ở proxy. mTLS bổ sung cho PKCE, redirect URI validation, scope và token validation, không thay thế các cơ chế đó.

## Tài liệu chuẩn tham khảo

- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*.
- RFC 6749 — *The OAuth 2.0 Authorization Framework*, client authentication và token endpoint.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- RFC 5280 — *Internet X.509 Public Key Infrastructure Certificate and CRL Profile*.
- RFC 8446 — *The Transport Layer Security (TLS) Protocol Version 1.3*.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
