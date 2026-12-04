# Ràng buộc refresh token theo cơ chế hỗ trợ

Refresh token thường có tuổi thọ dài hơn access token và được dùng để xin access token mới mà người dùng không phải đăng nhập lại. Vì có giá trị cao, refresh token bị đánh cắp có thể giúp kẻ tấn công duy trì quyền truy cập qua nhiều lần cấp token. Với bearer refresh token, bất kỳ bên nào sở hữu chuỗi token đều có thể thử sử dụng nó tại token endpoint.

Ràng buộc người gửi (sender constraint) làm giảm rủi ro này bằng cách yêu cầu client chứng minh đang giữ một khóa hoặc chứng thư đã gắn với refresh token. Hai cơ chế thường được sử dụng là Demonstrating Proof of Possession (DPoP) và mutual TLS (mTLS), tùy khả năng của authorization server và loại client.

**Refresh token được ràng buộc chỉ có thể được sử dụng khi request làm mới chứng minh được quyền sở hữu khóa hoặc chứng thư tương ứng.** Việc gửi đúng chuỗi refresh token là chưa đủ. Client, authorization server và hạ tầng TLS phải phối hợp để duy trì mối liên kết đó trong suốt vòng đời token.

## 1. Vì sao cần ràng buộc refresh token?

Access token thường được gửi đến resource server ở nhiều request. Refresh token được gửi đến authorization server để đổi lấy access token mới. Nếu refresh token bị lấy cắp từ bộ nhớ, log, bản sao lưu hoặc thiết bị, kẻ tấn công có thể dùng nó để duy trì phiên sau khi access token hiện tại hết hạn.

Có thể phân biệt hai loại token:

- **Bearer refresh token:** người gửi chỉ cần trình bày đúng chuỗi token. Authorization server không có bằng chứng mật mã rằng request đến từ client ban đầu.
- **Sender-constrained refresh token:** authorization server yêu cầu thêm bằng chứng sở hữu khóa hoặc chứng thư đã gắn với token khi token được cấp hoặc khi quan hệ binding được thiết lập.

Ràng buộc người gửi không loại bỏ mọi rủi ro. Nếu kẻ tấn công chiếm được cả refresh token lẫn private key, chứng thư hoặc môi trường có thể tạo proof, họ vẫn có thể sử dụng token. Mục tiêu là làm cho việc đánh cắp riêng chuỗi token không đủ để chiếm phiên.

RFC 9700 (OAuth 2.0 Security Best Current Practice) yêu cầu authorization server bảo vệ refresh token của public client bằng sender constraint hoặc refresh token rotation để phát hiện replay. Hai biện pháp này có thể được kết hợp nếu phù hợp với hệ thống.

## 2. Mối liên kết giữa refresh token và khóa người gửi

Khi phát hành sender-constrained refresh token, authorization server cần lưu mối liên hệ giữa token và bằng chứng sở hữu. Mối liên hệ có thể dựa trên:

- Thumbprint của public key DPoP.
- Thumbprint của chứng thư client mTLS.
- Client hoặc phiên đã được ràng buộc với khóa/chứng thư theo chính sách.
- Thời hạn, trạng thái, issuer và grant mà token thuộc về.

Khi nhận request refresh, authorization server xác minh refresh token, kiểm tra binding và xác minh proof tương ứng. Nếu token đã được gắn với key A, request chứng minh key B phải bị từ chối dù chuỗi refresh token đúng.

Một mô hình khái niệm:

```text
Phát hành refresh token
          |
          v
Lưu refresh token + binding key/certificate
          |
          v
Client gửi refresh request
          |
          v
Xác minh token và proof sở hữu
          |
          v
Binding khớp?
     /         \
   Không        Có
    |            |
 Từ chối      Đánh giá grant,
              rotation và policy
                  |
                  v
             Cấp token mới
```

Binding cần được xác định rõ trong dữ liệu phía authorization server. Không nên chỉ dựa vào client ID hoặc địa chỉ IP làm bằng chứng sender constraint: client ID có thể công khai, còn IP có thể thay đổi hoặc được chia sẻ qua NAT và proxy.

## 3. Ràng buộc bằng DPoP

DPoP được mô tả trong RFC 9449. Đây là cơ chế proof-of-possession ở tầng ứng dụng, trong đó client tạo một DPoP proof dưới dạng JWT được ký bằng private key. Public key tương ứng được gửi trong header JWT để server xác minh chữ ký và tính binding.

Khi cấp refresh token có DPoP binding, authorization server gắn token với thumbprint của public key DPoP. Trong các lần refresh sau, client phải tạo proof bằng đúng private key tương ứng.

### 3.1. DPoP proof gồm những gì?

Một DPoP proof JWT thường có:

- Header `typ` là `dpop+jwt`.
- Header `alg` là thuật toán chữ ký bất đối xứng được cho phép.
- Header `jwk` chứa public key để xác minh chữ ký.
- Claim `htm` chứa HTTP method.
- Claim `htu` chứa URI đích theo quy tắc DPoP.
- Claim `iat` ghi thời điểm tạo proof.
- Claim `jti` là định danh duy nhất để chống replay.
- Claim `nonce` nếu server yêu cầu DPoP nonce.

Với request gửi đến token endpoint để làm mới refresh token, proof phải ràng buộc với method và URI của token endpoint. Vì request này trình bày refresh token chứ không trình bày access token, claim `ath` không được dùng như trong proof gắn với access token ở resource request.

Mỗi request cần một proof mới với `jti` mới. Không tái sử dụng nguyên proof JWT cho nhiều request.

### 3.2. Luồng refresh token bằng DPoP

1. Client nhận refresh token đã được authorization server gắn với DPoP public key.
2. Client giữ private key trong vùng lưu trữ phù hợp, có thể là secure enclave hoặc hardware-backed keystore nếu nền tảng hỗ trợ.
3. Khi cần làm mới, client tạo DPoP proof mới bằng private key đã binding.
4. Client gửi refresh token và proof đến token endpoint.
5. Authorization server xác minh chữ ký proof, `htm`, `htu`, `iat`, `jti`, nonce nếu có và thumbprint của key.
6. Server xác minh refresh token thuộc đúng grant, client và key.
7. Nếu mọi kiểm tra đạt, server áp dụng rotation và chính sách cấp token mới.
8. Refresh token mới, nếu được cấp, tiếp tục được ràng buộc với key theo chính sách của server.

Ví dụ request rút gọn:

```http
POST /token HTTP/1.1
Host: identity.example
Content-Type: application/x-www-form-urlencoded
DPoP: <signed-dpop-proof>

grant_type=refresh_token
&refresh_token=<url-encoded-refresh-token>
&scope=orders%3Aread
```

Ví dụ chỉ minh họa cấu trúc. Client phải gửi đúng các tham số được authorization server hỗ trợ, dùng TLS và không ghi refresh token hoặc proof vào log.

### 3.3. Kiểm tra DPoP proof ở token endpoint

Authorization server cần xác minh ít nhất:

- Chữ ký hợp lệ bằng public key trong header `jwk`.
- Thuật toán nằm trong allowlist; không chấp nhận thuật toán không an toàn.
- `typ` đúng là `dpop+jwt`.
- `htm` khớp method của request.
- `htu` khớp URI token endpoint theo quy tắc chuẩn hóa của RFC 9449.
- `iat` nằm trong cửa sổ thời gian chấp nhận.
- `jti` chưa được sử dụng trong phạm vi chống replay.
- `nonce` khớp nếu authorization server đã yêu cầu nonce.
- Thumbprint của public key khớp binding đã lưu cho refresh token.

Server phải giới hạn thời gian chấp nhận proof và lưu dấu `jti` đủ để ngăn proof bị phát lại trong cửa sổ đó. Nếu server hỗ trợ DPoP nonce, nonce giúp ràng buộc proof với một thử thách gần thời điểm request, giảm khả năng tái sử dụng proof đã thu thập.

### 3.4. DPoP và token response

Khi authorization server cấp access token sender-constrained bằng DPoP, token được gắn với public key tương ứng và response thường dùng `token_type=DPoP`. Resource server cần xác minh DPoP proof trên request API và kiểm tra binding giữa token với key.

Đối với refresh token, client cần giữ private key đủ lâu để thực hiện các lần refresh tiếp theo. Nếu ứng dụng xóa key nhưng vẫn giữ refresh token, token có thể trở nên không sử dụng được. Khôi phục hoặc đổi key phải tuân theo quy trình được authorization server hỗ trợ; không thể tự tạo key mới rồi tiếp tục dùng token cũ.

## 4. Ràng buộc bằng mutual TLS

mTLS sử dụng xác thực TLS hai chiều. Ngoài việc client xác minh chứng thư máy chủ, client cũng trình bày chứng thư của mình trong quá trình bắt tay TLS. Server xác minh chứng thư và client chứng minh đang giữ private key tương ứng bằng các thao tác trong giao thức TLS.

Authorization server có thể gắn refresh token với thumbprint của chứng thư client. Khi refresh, request phải đến qua kết nối mTLS với chứng thư phù hợp. Nếu refresh token đã được binding với chứng thư A, request chỉ trình bày chứng thư B phải bị từ chối.

RFC 8705 định nghĩa OAuth 2.0 Mutual-TLS Client Authentication và certificate-bound access tokens. Việc ràng buộc refresh token bằng chứng thư cần được authorization server hỗ trợ và mô tả trong chính sách triển khai; không nên mặc định mọi server hỗ trợ mTLS client authentication đều tự động binding refresh token.

### 4.1. Luồng refresh bằng mTLS

1. Client được cấp chứng thư và private key theo quy trình quản lý danh tính workload hoặc client.
2. Authorization server phát hành refresh token và lưu binding đến chứng thư theo chính sách.
3. Khi refresh, client mở kết nối TLS và trình bày chứng thư.
4. Server xác minh chuỗi chứng thư, thời hạn, trạng thái thu hồi và quyền sử dụng chứng thư.
5. Server so sánh thumbprint chứng thư với binding của refresh token.
6. Server kiểm tra grant, client, trạng thái token và chính sách rotation.
7. Nếu đạt, server cấp token mới theo chính sách.

Request HTTP có thể trông giống request refresh thông thường:

```http
POST /token HTTP/1.1
Host: identity.example
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token
&refresh_token=<url-encoded-refresh-token>
```

Khác biệt nằm ở kết nối TLS: client phải trình bày đúng chứng thư và chứng minh quyền sở hữu private key. Không thể biểu diễn bằng một header tùy ý như `X-Client-Certificate` rồi coi đó là mTLS. Nếu TLS được kết thúc tại reverse proxy, proxy phải xác thực client certificate và truyền thông tin đã xác thực đến authorization server qua một kênh nội bộ tin cậy; server phải loại bỏ hoặc ghi đè mọi header do client bên ngoài tự gửi.

### 4.2. Phân biệt mTLS client authentication và token binding

mTLS client authentication chứng minh danh tính OAuth client tại token endpoint. Certificate-bound token ràng buộc token với chứng thư để resource server yêu cầu cùng chứng thư khi dùng token. Hai mục tiêu liên quan nhưng không đồng nhất.

Một client secret hoặc chứng thư dùng chung cho toàn bộ fleet có thể xác thực một client tổ chức, nhưng chưa chắc phân biệt được từng cài đặt hoặc từng thiết bị. Nếu cần bảo vệ refresh token của public client, chứng thư phải được cấp và quản lý theo cách tạo được bằng chứng sở hữu riêng cho client instance. Authorization server cần lưu và kiểm tra đúng binding, không chỉ kiểm tra client ID.

## 5. DPoP và mTLS: chọn cơ chế phù hợp

| Tiêu chí | DPoP | mTLS |
|---|---|---|
| Lớp hoạt động | HTTP/application layer | TLS transport layer |
| Bằng chứng | JWT proof ký bằng private key | Client certificate và private key trong TLS handshake |
| Binding | Thumbprint của DPoP public key | Thumbprint của client certificate |
| Hạ tầng | Có thể dùng qua nhiều mạng/proxy nếu proof được giữ nguyên | Cần hỗ trợ client certificate trên đường kết nối TLS |
| Quản lý khóa | Private key DPoP và vòng đời key | Private key, certificate issuance, renewal và revocation |
| Phù hợp | Mobile, desktop, browser-based public client khi có lưu trữ khóa phù hợp | Workload, service và môi trường kiểm soát được chứng thư |
| Rủi ro vận hành | Proof replay, clock skew, nonce và mất key | Certificate rotation, proxy termination và mất private key |

DPoP thường thuận tiện khi client cần chứng minh sở hữu khóa ở tầng HTTP mà không cần cấu hình client certificate cho mọi kết nối. mTLS phù hợp với workload hoặc dịch vụ có hạ tầng quản lý chứng thư và TLS tốt. Cả hai đều cần authorization server hỗ trợ rõ ràng và resource server/token endpoint kiểm tra đúng profile.

Không nên chọn cơ chế chỉ vì một thư viện client có thể tạo proof. Cần xem toàn bộ đường đi: nơi giữ private key, cách xoay vòng, proxy, gateway, token endpoint, resource server và quy trình xử lý mất khóa.

## 6. Kết hợp sender constraint với refresh token rotation

Sender constraint và refresh token rotation giải quyết hai khía cạnh khác nhau:

- Sender constraint yêu cầu bằng chứng sở hữu khóa hoặc chứng thư.
- Rotation thay refresh token cũ bằng refresh token mới sau khi sử dụng, đồng thời cho phép phát hiện việc dùng lại token đã bị thay thế theo chính sách.

Một hệ thống có thể kết hợp cả hai. Ví dụ, mỗi lần refresh bằng DPoP, client gửi proof với key đã binding; authorization server xác minh proof, vô hiệu hóa refresh token cũ và cấp refresh token mới vẫn gắn với cùng key. Nếu token cũ bị phát lại, server có thể phát hiện sự kiện reuse và áp dụng chính sách thu hồi token family hoặc grant.

Với mTLS, token mới có thể tiếp tục gắn với chứng thư hiện tại. Nếu chứng thư được xoay vòng, server cần quy trình chuyển binding được kiểm soát. Không tự động cho phép bất kỳ chứng thư mới nào sử dụng refresh token cũ, vì điều đó làm mất ý nghĩa sender constraint.

### 6.1. Phát hiện replay

Nếu refresh token đã bị rotation nhưng token cũ lại xuất hiện, có thể có hai nguyên nhân:

- Kẻ tấn công đã sao chép refresh token và thử dùng lại.
- Client hợp lệ retry request do response lần đầu bị mất hoặc mạng timeout.

Authorization server không thể luôn phân biệt hai trường hợp chỉ bằng chuỗi token. Sender constraint cung cấp thêm bằng chứng: request có đúng key hoặc certificate không? Rotation và trạng thái token family giúp xác định token đã được thay thế hay chưa.

Chính sách nên:

- Từ chối refresh token đã bị thay thế.
- Ghi nhận reuse theo grant/token family.
- Thu hồi hoặc yêu cầu xác thực lại theo mức rủi ro và mô hình client.
- Tránh cấp hai nhánh refresh token hợp lệ từ cùng một token cũ.
- Có xử lý retry rõ ràng để client hợp lệ không vô tình tự làm hỏng phiên khi response bị mất.

Nếu client không nhận được response sau khi server đã rotate token, client có thể không biết refresh token mới. Cần thiết kế recovery phù hợp, chẳng hạn buộc xác thực lại hoặc dùng cơ chế idempotency riêng được server hỗ trợ. Không giữ token cũ hoạt động vô thời hạn chỉ để giải quyết timeout.

## 7. Quản lý khóa và chứng thư trong vòng đời refresh token

Sender constraint chỉ có hiệu lực nếu private key hoặc chứng thư được bảo vệ tốt. Vòng đời cần bao gồm cấp phát, lưu trữ, sử dụng, xoay vòng, khôi phục và thu hồi.

### 7.1. Lưu trữ private key

- Mobile nên dùng secure enclave hoặc hardware-backed keystore khi nền tảng hỗ trợ.
- Workload nên lấy key từ hệ thống quản lý khóa hoặc identity agent được bảo vệ.
- Tránh đặt private key trong source code, image container, file cấu hình công khai hoặc log.
- Hạn chế quyền đọc và sử dụng key theo workload hoặc client instance.
- Có audit cho hoạt động ký DPoP proof hoặc sử dụng chứng thư.
- Không xuất private key nếu kiến trúc có thể dùng thao tác ký trong phần cứng hoặc key store.

### 7.2. Xoay vòng khóa DPoP

Khi DPoP key cần xoay vòng, refresh token đang binding với key cũ không tự động chuyển sang key mới. Authorization server cần có quy trình được xác thực để rebind hoặc phát hành token mới sau một lần xác thực/ủy quyền phù hợp.

Một quy trình có thể là:

1. Client tạo key mới trong vùng lưu trữ an toàn.
2. Client chứng minh quyền sở hữu key cũ và key mới theo giao thức hoặc quy trình riêng được server hỗ trợ.
3. Authorization server kiểm tra grant, trạng thái phiên và chính sách rủi ro.
4. Server cập nhật binding hoặc yêu cầu client thực hiện authorization lại.
5. Client chỉ xóa key cũ sau khi xác nhận token và binding mới hoạt động.

Nếu key cũ đã mất hoặc bị nghi ngờ lộ, không nên cho phép rebind chỉ bằng refresh token. Kẻ tấn công có token có thể lợi dụng quy trình đổi key để chiếm binding. Cần một bằng chứng độc lập như xác thực lại người dùng, khôi phục tài khoản hoặc quy trình quản trị workload.

### 7.3. Xoay vòng chứng thư mTLS

Chứng thư có thể hết hạn, bị thu hồi hoặc được thay thế theo chu kỳ. Nếu refresh token gắn với thumbprint chứng thư cũ, client cần biết liệu authorization server hỗ trợ chuyển binding hay phải thực hiện authorization lại.

Khi dùng proxy hoặc service mesh, phải xác định thành phần nào trình bày chứng thư đến authorization server và nơi nào thực hiện xác minh. Không để proxy dùng một chứng thư dùng chung thay cho mọi workload nếu yêu cầu là ràng buộc từng workload riêng.

## 8. Mất khóa, bị lộ khóa và thu hồi refresh token

Các tình huống mất khóa cần có phản ứng khác nhau:

| Tình huống | Hành động cần cân nhắc |
|---|---|
| Private key bị mất nhưng chưa có dấu hiệu lộ | Refresh token có thể không dùng được; thực hiện recovery hoặc authorization lại |
| Private key bị nghi ngờ lộ | Thu hồi refresh token/grant và key binding; kiểm tra token đã cấp |
| Chứng thư hết hạn | Gia hạn hoặc cấp chứng thư mới theo quy trình rebind được hỗ trợ |
| Chứng thư bị thu hồi | Từ chối refresh dùng chứng thư đó và đánh giá thu hồi token liên quan |
| Thiết bị bị mất | Thu hồi phiên/token của thiết bị và vô hiệu hóa credential thiết bị |
| Workload bị xâm phạm | Thu hồi danh tính workload, token và mapping; kiểm tra access token đã exchange |

Thu hồi refresh token không nhất thiết làm access token đã cấp biến mất ngay. Nếu resource server xác minh JWT ngoại tuyến, access token có thể vẫn được chấp nhận đến khi hết hạn trừ khi có denylist, introspection hoặc cơ chế trạng thái khác. Với thao tác nhạy cảm, cần tính cả cửa sổ này vào quy trình ứng phó.

## 9. Lỗi thường gặp khi triển khai

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ lưu refresh token mà không lưu private key tương ứng | Client không thể chứng minh binding khi refresh | Quản lý token và key như một cặp credential |
| Gửi proof DPoP mới bằng key khác | Binding không khớp, request bị từ chối | Dùng đúng key đã gắn với token hoặc thực hiện rebind được hỗ trợ |
| Tái sử dụng DPoP proof | Có thể bị server từ chối hoặc tạo rủi ro replay | Tạo proof mới với `jti` mới cho từng request |
| Dùng sai `htu` hoặc `htm` | Proof không ràng buộc đúng request | Tạo proof theo URI và method thực tế |
| Cho rằng client ID là sender constraint | Kẻ khác có thể biết client ID và thử dùng token | Kiểm tra proof sở hữu key/chứng thư |
| Coi mTLS client authentication luôn là token binding | Có thể xác thực tổ chức nhưng không ràng buộc đúng client instance | Lưu và kiểm tra certificate thumbprint của refresh token |
| Xoay vòng chứng thư mà không có kế hoạch rebind | Refresh token bị khóa khỏi client hợp lệ | Thiết kế overlap và chuyển binding có kiểm soát |
| Proxy tin header certificate do client gửi | Kẻ tấn công có thể giả mạo danh tính chứng thư | Chỉ nhận metadata chứng thư từ proxy được xác thực |
| Rotation và retry không có quy tắc | Client hợp lệ có thể mất phiên hoặc tạo nhánh token | Xác định xử lý timeout, reuse và token family |
| Chỉ thu hồi refresh token | Access token cũ có thể vẫn được dùng | Đặt TTL ngắn và cơ chế thu hồi cho API theo rủi ro |

## 10. Kiểm thử sender-constrained refresh token

Cần kiểm thử cả đường đi thành công, sai binding và lỗi mạng:

- Phát hành refresh token gắn với DPoP key A; refresh bằng key A phải được chấp nhận.
- Dùng cùng refresh token nhưng proof ký bằng key B; server phải từ chối.
- Gửi proof có `htm`, `htu` hoặc `iat` sai; server phải từ chối.
- Phát lại cùng DPoP proof và `jti`; server phải phát hiện replay trong cửa sổ chống replay.
- Khi server yêu cầu nonce, proof thiếu hoặc dùng nonce cũ phải bị từ chối.
- Phát hành refresh token gắn với chứng thư A; refresh bằng chứng thư B phải bị từ chối.
- Kiểm tra chứng thư hết hạn, bị thu hồi hoặc không khớp thumbprint.
- Xoay vòng key hoặc certificate; xác nhận chỉ quy trình rebind được hỗ trợ mới thay đổi binding.
- Mô phỏng mất response sau khi rotation đã commit; xác nhận client không thể tạo nhánh refresh token không được kiểm soát.
- Thu hồi refresh token và kiểm tra access token đã cấp theo chính sách của resource server.
- Kiểm tra log, proxy, trace và crash dump để bảo đảm không lộ refresh token, private key hoặc proof nhạy cảm.
- Kiểm tra đồng hồ và clock skew để proof DPoP hợp lệ không bị từ chối bất thường.

Các chỉ số nên theo dõi gồm số refresh request theo cơ chế binding, tỷ lệ proof sai, binding mismatch, DPoP replay, lỗi chứng thư, refresh token reuse, số lần rebind, tỷ lệ refresh thành công và độ trễ thu hồi. Log chỉ ghi mã tương quan, client, issuer, nguyên nhân tổng quát và trạng thái; không ghi token hoặc private key.

## 11. Nguyên tắc cần nhớ

- Refresh token có giá trị cao vì có thể tạo access token mới; cần bảo vệ mạnh hơn một access token ngắn hạn.
- Sender constraint yêu cầu client chứng minh quyền sở hữu key hoặc certificate đã gắn với refresh token.
- DPoP dùng proof JWT ở tầng HTTP; refresh request cần proof mới, đúng method/URI và đúng key đã binding.
- mTLS dùng client certificate trong TLS; binding refresh token với chứng thư cần được authorization server hỗ trợ rõ ràng.
- Client authentication và sender constraint có liên quan nhưng không đồng nghĩa.
- Sender constraint có thể kết hợp refresh token rotation để giảm nguy cơ replay và phát hiện token cũ bị dùng lại.
- Mất hoặc xoay vòng key/certificate phải có quy trình rebind hoặc authorization lại; không cho phép đổi binding chỉ bằng refresh token đang có.
- Thu hồi refresh token không tự bảo đảm access token đã cấp bị từ chối tức thì; cần xét TTL, introspection, denylist và trạng thái phiên.
- Bảo vệ key, token, proxy và log trong toàn bộ vòng đời; kiểm thử sai binding, replay, timeout và recovery.

Một thiết kế vững chắc phải chứng minh được refresh token gắn với key hoặc chứng thư nào, request refresh xác minh quyền sở hữu ra sao, và điều gì xảy ra khi credential bị mất, bị lộ hoặc cần xoay vòng.

