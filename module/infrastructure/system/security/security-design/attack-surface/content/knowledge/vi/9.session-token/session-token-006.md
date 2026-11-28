# Access token

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích access token là gì, được dùng ở đâu và khác gì với session, ID token, refresh token hoặc API key.
- Mô tả vai trò của authorization server, client và resource server trong vòng đời token.
- Phân biệt Bearer token, opaque token và JWT access token.
- Đọc các claim quan trọng như issuer, subject, audience, scope, client ID và thời hạn.
- Thiết kế quy trình xác minh token phù hợp với loại token và API nhận token.
- Quản lý thời hạn, refresh, rotation, thu hồi và ràng buộc token với client.
- Bảo vệ token khi lưu trữ, truyền qua mạng, ghi log và xử lý sự cố.
- Kiểm thử access token trong phạm vi được phê duyệt và theo dõi thay đổi chính sách.

## 1. Access token là gì?

**Access token** là thông tin xác thực được cấp cho client để truy cập một resource server hoặc API trong phạm vi quyền đã được cho phép. Token cho biết request đang sử dụng quyền nào, được cấp bởi hệ thống nào và có thể được dùng trong điều kiện nào. Resource server kiểm tra token trước khi xử lý request.

Trong OAuth 2.0, client nhận access token từ authorization server rồi gửi token tới API. API sử dụng token để xác định quyền truy cập theo hợp đồng và chính sách của nó. Người dùng có thể là chủ thể đã cho phép truy cập, nhưng token cũng có thể đại diện cho chính một workload hoặc ứng dụng.

Access token là một credential có giá trị. Nếu token bị lộ, người khác có thể sử dụng nó trong thời gian và phạm vi mà token còn hiệu lực, trừ khi có cơ chế bổ sung ngăn việc sử dụng. Vì vậy token cần được bảo vệ như một bí mật, ngay cả khi payload của nó có thể đọc được.

### 1.1. Access token dùng để làm gì?

Một access token có thể cho phép client:

- Đọc hồ sơ hoặc tài nguyên của người dùng.
- Gọi API nghiệp vụ với một tập scope được cấp.
- Thực hiện tác vụ service-to-service.
- Truy cập một dịch vụ hoặc resource server cụ thể.
- Thực hiện một số thao tác quản trị nếu được cấp quyền phù hợp.

Token không tự động cấp quyền cho mọi endpoint. Resource server vẫn phải kiểm tra scope, role, tenant, object ownership và các điều kiện nghiệp vụ. Ví dụ, token có scope `files.read` không có nghĩa người dùng được đọc mọi tệp trong hệ thống.

### 1.2. Access token nằm ở đâu trong attack surface?

Bề mặt tấn công của access token gồm:

- Endpoint cấp token và refresh token tại authorization server.
- Client lưu và gửi token: browser, mobile app, backend hoặc workload.
- API/resource server nhận và xác minh token.
- Khóa ký, JWKS, introspection endpoint và cấu hình issuer.
- Gateway, proxy, cache và middleware xử lý Authorization header.
- Log, tracing, crash report, analytics và hệ thống hỗ trợ.
- Quy trình refresh, rotation, thu hồi, logout và ứng cứu credential bị lộ.

Cần theo dõi token từ lúc được cấp tới lúc hết hạn hoặc bị thu hồi, bao gồm tất cả nơi token được lưu, sao chép hoặc sử dụng.

## 2. Các vai trò trong vòng đời access token

| Thành phần | Vai trò | Trách nhiệm chính |
|---|---|---|
| Resource Owner | Chủ thể có quyền đối với tài nguyên, thường là người dùng | Cấp quyền khi flow yêu cầu consent hoặc policy cho phép |
| Client | Ứng dụng hoặc workload yêu cầu token | Lưu token an toàn và gửi đúng resource server |
| Authorization Server | Hệ thống cấp token | Xác thực client/user, áp dụng policy và phát hành token |
| Resource Server | API nhận token | Xác minh token và quyết định request có được phép hay không |
| Identity Provider | Hệ thống xác thực người dùng | Cung cấp kết quả xác thực cho authorization server khi được tích hợp |
| Key / token service | Thành phần quản lý khóa hoặc trạng thái token | Bảo vệ signing key, JWKS, introspection và revocation |

Trong một hệ thống, authorization server và identity provider có thể thuộc cùng nền tảng nhưng không phải cùng một vai trò giao thức. Resource server cũng có thể là API gateway hoặc dịch vụ backend tùy kiến trúc.

### 2.1. Luồng cấp và sử dụng token

~~~text
User / Workload
      |
      v
     Client
      |
      | 1. Authorization grant / client authentication
      v
Authorization Server
      |
      | 2. Validate request and policy
      | 3. Issue access token
      v
     Client
      |
      | 4. API request + access token
      v
Resource Server
      |
      | 5. Validate token and authorization
      v
Protected resource
~~~

Client không tự tạo access token được resource server tin cậy. Token phải đến từ issuer được cấu hình và đáp ứng điều kiện của API nhận token.

## 3. Phân biệt access token với các loại credential khác

| Loại | Mục đích | Ai thường sử dụng? |
|---|---|---|
| Access token | Truy cập API/resource theo quyền được cấp | Resource server |
| ID token | Truyền thông tin xác thực về người dùng cho OIDC client | OIDC client |
| Refresh token | Yêu cầu cấp access token mới | Authorization server |
| Session cookie | Duy trì phiên ứng dụng giữa browser và server | Ứng dụng phát hành session |
| API key | Nhận diện consumer hoặc client theo một cơ chế đơn giản | API/gateway |
| Client secret | Xác thực confidential client với authorization server | Authorization server |

Không gửi ID token tới API thay cho access token. ID token được thiết kế cho client OIDC để biết kết quả xác thực người dùng; access token được thiết kế để resource server kiểm tra quyền truy cập.

Refresh token cũng không phải access token có thời hạn dài hơn. Nó có khả năng yêu cầu cấp access token mới và thường có giá trị cao hơn. Chỉ gửi refresh token tới authorization server theo đúng flow; không gửi refresh token trong API request thông thường.

Session cookie là cơ chế phiên của ứng dụng. Một ứng dụng có thể dùng cookie để duy trì phiên browser rồi backend giữ access token ở phía server. Hai lớp này cần chính sách riêng về thời hạn, CSRF, logout và thu hồi.

## 4. Bearer token, opaque token và JWT

### 4.1. Bearer token

Bearer token là token mà bên sở hữu có thể sử dụng. Resource server thường nhận token qua HTTP Authorization header:

~~~http
GET /v1/documents HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

Đây là ví dụ minh họa, không phải token thật. Nếu token bị sao chép, kẻ khác có thể gửi request như client hợp lệ trong phạm vi token. Bearer token vì vậy cần TLS, lưu trữ an toàn, thời hạn phù hợp và khả năng thu hồi.

Bearer mô tả cách sử dụng token, không nhất thiết mô tả định dạng bên trong. Một Bearer token có thể là opaque token hoặc JWT.

### 4.2. Opaque access token

Opaque token thường là chuỗi ngẫu nhiên không chứa claim có thể được resource server tự xác minh. API có thể gửi token tới introspection endpoint của authorization server để hỏi token có còn active và được cấp cho ai, client nào, audience nào và scope nào.

Ưu điểm:

- Nội dung token không phơi bày claim khi token bị nhìn thấy.
- Authorization server có thể cập nhật trạng thái và thu hồi tập trung.
- Resource server không cần tự quản lý bộ khóa ký token.

Trade-off:

- API phụ thuộc vào availability và latency của introspection service.
- Cần bảo vệ credential giữa resource server và authorization server.
- Cache quá lâu có thể làm chậm hiệu lực thu hồi.
- Không cache có thể tăng tải và tạo điểm nghẽn.

### 4.3. JWT access token

JWT (JSON Web Token) là định dạng biểu diễn claim. JWT có thể được ký hoặc mã hóa. Trong nhiều hệ thống OAuth, access token dạng JWT được ký dưới dạng JWS để resource server xác minh cục bộ.

JWT ký thường có ba phần Base64URL: header, payload và signature. Header và payload không được mã hóa chỉ vì token có chữ ký; người có token thường có thể đọc claim. Không đặt password, private key, API secret hoặc dữ liệu nhạy cảm vào payload.

Không phải JWT nào cũng là access token. Resource server cần kiểm tra token type và hợp đồng của issuer thay vì chỉ thấy ba phần ngăn bằng dấu chấm rồi chấp nhận.

### 4.4. Chọn loại token

| Điều kiện | Lựa chọn có thể phù hợp | Điểm cần cân nhắc |
|---|---|---|
| Cần xác minh cục bộ, nhiều API và độ trễ thấp | JWT access token | Quản lý signing key, claim, cache và thu hồi |
| Cần trạng thái tập trung hoặc thu hồi nhanh | Opaque token + introspection | Availability, cache và bảo vệ kênh introspection |
| Token có nguy cơ bị đánh cắp từ client | Sender-constrained token | Hỗ trợ DPoP hoặc mTLS ở client và API |
| Tích hợp đơn giản, ít nhạy cảm | API key theo policy | Không thay thế user identity hoặc object authorization |

Không có định dạng nào tự động an toàn trong mọi kiến trúc. Quyết định cần dựa trên loại client, giá trị tài nguyên, khả năng thu hồi, số lượng API và năng lực vận hành.

## 5. Scope, audience và quyền truy cập

### 5.1. Scope

Scope mô tả phạm vi quyền được cấp cho client. Ví dụ:

- `profile.read`: đọc thông tin hồ sơ theo policy.
- `documents.read`: đọc tài liệu được phép.
- `documents.write`: tạo hoặc cập nhật tài liệu theo policy.
- `payments.initiate`: khởi tạo thao tác thanh toán nếu được cấp.

Tên scope chỉ là hợp đồng giữa authorization server, client và resource server. API phải định nghĩa chính xác mỗi scope cho phép hành động gì. Không dùng scope quá rộng như `admin` cho mọi chức năng nếu có thể tách quyền chi tiết hơn.

### 5.2. Audience

Audience xác định resource server hoặc API mà token được phát hành để truy cập. API phải kiểm tra token được dành cho chính nó. Một token cấp cho API A không nên được API B chấp nhận chỉ vì chữ ký hợp lệ.

Nếu một client gọi nhiều API, có thể cần token riêng theo audience hoặc resource. Không dùng một token có audience quá rộng cho toàn bộ hệ thống nếu kiến trúc không yêu cầu.

### 5.3. Scope không thay thế authorization nghiệp vụ

Scope thường mô tả quyền ở cấp API hoặc chức năng. Nó không nhất thiết mô tả quyền trên từng object. Ví dụ, `documents.read` cho phép sử dụng chức năng đọc tài liệu nhưng API vẫn cần xác minh tài liệu thuộc tenant, user hoặc nhóm mà subject được phép truy cập.

Kiểm tra theo nhiều lớp:

1. Token hợp lệ và dành cho API.
2. Scope/role cho phép chức năng.
3. Subject hoặc client được phép thao tác trên object.
4. Tenant, trạng thái và điều kiện nghiệp vụ đáp ứng policy.
5. Request không vi phạm quota hoặc giới hạn bổ sung.

### 5.4. Least privilege

Cấp scope tối thiểu cho use case. Nếu workload chỉ cần đọc trạng thái giao dịch, không cấp quyền tạo hoặc hoàn tiền. Nếu token chỉ cần truy cập một API, không cấp audience hoặc resource rộng hơn cần thiết.

Review scope khi client đổi chức năng, owner thay đổi hoặc tích hợp kết thúc. Thu hồi scope không còn cần thay vì giữ lại để tránh gián đoạn.

## 6. Các claim quan trọng trong JWT access token

Claim là thông tin được mang trong payload JWT. Tên và ý nghĩa cụ thể phải theo profile và hợp đồng token đã chọn.

| Claim | Ý nghĩa | Cách resource server sử dụng |
|---|---|---|
| `iss` | Issuer phát hành token | So khớp chính xác issuer được tin cậy |
| `sub` | Subject của token | Xác định người dùng hoặc principal theo issuer |
| `aud` | Audience | Xác minh API/resource server là bên nhận dự kiến |
| `exp` | Expiration time | Từ chối token sau thời điểm hết hạn |
| `nbf` | Not before | Không chấp nhận token trước thời điểm hiệu lực |
| `iat` | Issued at | Kiểm tra thời điểm phát hành theo policy |
| `jti` | JWT ID | Có thể dùng để truy vết hoặc phát hiện replay |
| `client_id` | Client được cấp token | Phân biệt ứng dụng gọi API |
| `scope` | Phạm vi quyền | Kiểm tra quyền ở cấp API |
| `cnf` | Confirmation claim | Liên kết token với khóa/chứng thư trong sender-constrained profile |

Không phải token nào cũng chứa tất cả claim trên. Một số issuer dùng claim riêng hoặc cấu trúc khác. Resource server phải có hợp đồng rõ và từ chối token thiếu claim bắt buộc.

### 6.1. Subject và client là hai khái niệm khác nhau

Trong user-delegated token, subject có thể là người dùng còn client ID là ứng dụng thay mặt người dùng gọi API. Trong client credentials, token có thể đại diện cho chính workload/client và không có người dùng tương tác.

API cần hiểu token được cấp theo ngữ cảnh nào. Không gán hành động của workload cho người dùng nếu token không đại diện cho người dùng đó.

### 6.2. Thời gian và clock skew

Resource server kiểm tra `exp` và `nbf` dựa trên đồng hồ hệ thống đã đồng bộ. Có thể cho phép clock skew nhỏ theo policy, nhưng không nới rộng tùy tiện. Đồng hồ sai có thể làm token hợp lệ bị từ chối hoặc token hết hạn được chấp nhận lâu hơn dự kiến.

### 6.3. Token type

Nếu sử dụng JWT access token theo profile OAuth JWT Access Token, cần kiểm tra token type theo profile, chẳng hạn `at+jwt` trong header `typ`. Cách kiểm tra phải thống nhất với issuer và profile được áp dụng; không áp một quy tắc cho mọi loại JWT.

## 7. Xác minh JWT access token

Resource server không nên chấp nhận JWT chỉ vì có thể decode payload. Decode chỉ đọc dữ liệu; xác minh chữ ký và claim mới xác định token có đáng tin theo cấu hình hay không.

### 7.1. Quy trình xác minh

1. Nhận token qua kênh được bảo vệ, thường là HTTPS.
2. Kiểm tra định dạng và loại token theo hợp đồng API.
3. Chọn thuật toán từ allowlist cấu hình của issuer; không để token tự quyết định thuật toán được chấp nhận.
4. Lấy khóa xác minh từ cấu hình hoặc JWKS endpoint tin cậy đã gắn với issuer.
5. Xác minh chữ ký trên đúng nội dung token.
6. Kiểm tra `iss` chính xác.
7. Kiểm tra `aud` chứa API hiện tại.
8. Kiểm tra `exp`, `nbf` và thời gian phát hành theo policy.
9. Kiểm tra token type, client, scope và claim bắt buộc.
10. Thực hiện authorization theo endpoint, object và tenant.

Nếu bất kỳ điều kiện bắt buộc nào không đạt, từ chối token. Không chuyển sang allow khi xác minh lỗi hoặc không lấy được khóa tin cậy.

### 7.2. Signing algorithm

Chỉ cho phép thuật toán ký được cấu hình và hỗ trợ. Không chấp nhận thuật toán không ký hoặc thuật toán yếu vì token tự khai báo. Tránh tự viết logic kiểm tra chữ ký; dùng thư viện JWT được duy trì và cấu hình đúng.

### 7.3. JWKS và khóa ký

JWKS là tập khóa công khai do issuer công bố để resource server xác minh chữ ký. Token có thể chứa `kid` để chỉ ra khóa tương ứng.

- JWKS URL phải được lấy từ issuer configuration đã tin cậy.
- Không dùng `jku` hoặc `x5u` do token không tin cậy cung cấp làm nguồn khóa.
- Cache JWKS có thời hạn phù hợp và hỗ trợ key rollover.
- Khi gặp `kid` chưa biết, refresh JWKS có giới hạn để tránh request amplification.
- Không chấp nhận khóa trùng hoặc cấu hình mơ hồ.
- Có quy trình khi JWKS không truy cập được hoặc khóa bị thu hồi.

### 7.4. Token confusion

Một token có chữ ký hợp lệ vẫn có thể không phù hợp với API. Rủi ro thường gặp gồm:

- Chấp nhận token từ issuer không đúng.
- Bỏ qua audience hoặc chấp nhận audience quá rộng.
- Dùng ID token thay cho access token.
- Chấp nhận JWT có mục đích khác.
- Dùng cùng một signing key cho nhiều loại token nhưng không phân biệt profile.
- Diễn giải claim theo cách khác với issuer.

Giảm rủi ro bằng issuer/audience chính xác, token type rõ, khóa và profile được quản lý, cùng authorization ở resource server.

## 8. Opaque token và introspection

Với opaque token, resource server không thể tự xác minh claim bằng chữ ký. Nó cần hỏi authorization server hoặc tra cứu qua một cơ chế tin cậy.

### 8.1. Introspection response

Introspection endpoint có thể trả về trạng thái `active`, subject, client ID, scope, audience và thời gian hiệu lực tùy cấu hình. Resource server chỉ sử dụng response từ endpoint tin cậy và được xác thực.

### 8.2. Bảo vệ introspection

- Chỉ resource server được phép gọi introspection endpoint.
- Dùng TLS và credential riêng cho từng resource server khi phù hợp.
- Không gửi token tới endpoint do client chỉ định.
- Không log raw token hoặc response nhạy cảm.
- Giới hạn timeout, retry và concurrency.
- Xác minh audience/resource và scope theo hợp đồng.

### 8.3. Cache và availability

Cache introspection có thể giảm độ trễ và tải. Nhưng cache lâu làm chậm hiệu lực thu hồi. Với tài nguyên nhạy cảm, dùng thời gian cache ngắn hoặc kiểm tra trạng thái thường xuyên hơn. Khi introspection lỗi, áp dụng failure policy đã định nghĩa; không tự chấp nhận token vì hệ thống xác thực đang gián đoạn.

## 9. Thời hạn, refresh và thu hồi

### 9.1. Access token lifetime

Thời hạn token cần cân bằng giữa bảo mật, trải nghiệm và tải vận hành. Token quá dài tăng thời gian credential bị lộ có thể bị lạm dụng. Token quá ngắn có thể tạo nhiều lần refresh và tăng phụ thuộc vào authorization server.

Chọn lifetime dựa trên:

- Mức nhạy cảm của dữ liệu và hành động.
- Loại client và khả năng bảo vệ token.
- Có refresh token hay không.
- Có introspection hoặc revocation check không.
- Khả năng phát hiện và phản ứng khi token bị lộ.
- Yêu cầu độ sẵn sàng của ứng dụng.

Không dùng một lifetime cố định cho mọi loại client và mọi API nếu rủi ro khác nhau.

### 9.2. Refresh token

Refresh token được dùng tại authorization server để yêu cầu access token mới. Nó không được gửi tới resource server trong API request. Vì có thể tạo access token mới, refresh token cần được bảo vệ chặt.

Các kiểm soát có thể gồm:

- Refresh token rotation.
- Phát hiện reuse của token đã bị thay thế.
- Ràng buộc với client và phiên.
- Thời hạn idle và absolute.
- Thu hồi khi logout, thay đổi mật khẩu, user disable hoặc phát hiện xâm nhập theo policy.
- Lưu trữ an toàn theo loại client.

### 9.3. Thu hồi JWT access token

JWT tự xác minh có thể tiếp tục được chấp nhận cho tới `exp` nếu resource server không kiểm tra trạng thái bên ngoài. Cần chọn cơ chế phù hợp:

- Access token lifetime ngắn.
- Denylist hoặc revocation store cho token cụ thể.
- Token/session version check.
- Introspection hoặc kiểm tra trạng thái tập trung.
- Thu hồi refresh token để ngăn cấp access token mới.
- Vô hiệu hóa client hoặc issuer khi có sự cố lớn.

Mỗi cách có chi phí và độ trễ khác nhau. Thu hồi refresh token không tự động làm access token đã cấp mất hiệu lực tức thời.

### 9.4. Logout

Logout ở client thường xóa token khỏi nơi lưu trữ, nhưng không nhất thiết thu hồi token ở authorization server. Nếu yêu cầu logout phải vô hiệu hóa phiên trên server, cần dùng revocation/session management phù hợp và xác định tác động tới các resource server.

## 10. Sender-constrained token: DPoP và mTLS

Bearer token có thể bị sử dụng lại nếu bị đánh cắp. Sender-constrained token ràng buộc việc sử dụng token với một khóa hoặc chứng thư do client nắm giữ.

### 10.1. Mutual TLS-bound access token

Với mTLS-bound token, authorization server liên kết token với certificate của client. Resource server xác minh client certificate trong TLS và kiểm tra confirmation claim tương ứng trong token theo profile.

Điều này làm cho token bị sao chép đơn thuần khó sử dụng từ một client khác. Tuy nhiên, nếu private key hoặc môi trường client bị chiếm quyền, attacker vẫn có thể sử dụng token cùng khóa.

### 10.2. Demonstrating Proof of Possession (DPoP)

DPoP là cơ chế proof-of-possession ở tầng ứng dụng. Client tạo proof được ký bằng private key và gửi kèm access token. Resource server kiểm tra proof và liên kết nó với token theo cơ chế đã triển khai.

Các yếu tố cần kiểm tra có thể gồm:

- Chữ ký proof và khóa công khai.
- HTTP method và URI đích.
- Thời điểm phát hành proof.
- JWT ID để chống replay.
- Hash access token trong proof khi profile yêu cầu.
- Nonce của server nếu được sử dụng.
- Confirmation claim liên kết token với khóa client.

DPoP và mTLS yêu cầu hỗ trợ ở authorization server, client và resource server. Không thể chỉ bật ở một phía rồi coi token đã được ràng buộc.

### 10.3. Khi nào cần sender constraint?

Cân nhắc cho API nhạy cảm, workload có quyền cao, client khó bảo vệ token hoặc môi trường có nguy cơ token bị sao chép. Với mọi trường hợp, vẫn cần lifetime, scope, audience, authorization và logging phù hợp.

## 11. Lưu trữ và truyền access token

### 11.1. Truyền token

- Dùng HTTPS với TLS được cấu hình đúng.
- Gửi Bearer token qua Authorization header.
- Không đặt token trong query string, URL path hoặc fragment để gửi tới API.
- Không gửi token tới domain không thuộc audience.
- Không chuyển tiếp token tới service khác nếu token không dành cho service đó.
- Tránh để reverse proxy, analytics hoặc error tracker ghi lại header Authorization.

### 11.2. Browser application

Token trong browser có thể bị đánh cắp qua XSS nếu được lưu ở nơi JavaScript đọc được. Local storage tiện sử dụng nhưng không bảo vệ token khỏi script chạy cùng origin.

Một kiến trúc Backend for Frontend (BFF) có thể giữ access token ở server và browser chỉ giữ session cookie được bảo vệ. Khi dùng cookie, cần xử lý CSRF, SameSite, Secure, HttpOnly, session expiry và logout.

Không có lựa chọn lưu trữ duy nhất phù hợp mọi ứng dụng. Quyết định phải dựa trên threat model XSS/CSRF, kiến trúc và khả năng vận hành.

### 11.3. Mobile và native app

Native app là public client và không thể giữ client secret tĩnh như backend. Dùng Authorization Code với PKCE; lưu refresh token hoặc credential trong secure storage của nền tảng khi phù hợp. Hạn chế token xuất hiện trong backup không được bảo vệ, crash report, clipboard hoặc deep link.

### 11.4. Backend và workload

Backend nên dùng secret manager hoặc workload identity để nhận credential. Hạn chế quyền đọc secret, dùng token ngắn hạn, tách credential theo môi trường và không đưa token vào image, source code hoặc log.

CI/CD không nên cấp token production cho job chạy trên mã nguồn không tin cậy. Với workload federation, ràng buộc subject, repository, branch, environment hoặc identity theo policy.

## 12. API gateway và resource server

API gateway có thể xác minh token tập trung, áp dụng rate limit, route và ghi telemetry. Nhưng gateway không nên là lớp duy nhất quyết định quyền truy cập tài nguyên.

Các nguyên tắc:

- Gateway chỉ tin issuer và audience được cấu hình.
- Không tin token hoặc header danh tính do client tự khai báo.
- Xóa hoặc ghi đè header identity do client gửi.
- Backend chỉ nhận traffic qua đường được kiểm soát nếu phụ thuộc gateway.
- Resource server xác minh token hoặc assertion danh tính theo cơ chế tin cậy.
- Authorization object-level và tenant-level nằm ở service sở hữu nghiệp vụ.
- Không chuyển tiếp access token tới API khác nếu audience không phù hợp.
- Phân biệt token cho gateway với token dành cho backend khi kiến trúc yêu cầu.

Nếu nhiều service dùng chung signing key hoặc chấp nhận cùng audience quá rộng, một lỗi ở một thành phần có thể làm tăng blast radius. Hãy tách trust theo resource và mục đích.

## 13. Xử lý lỗi và phản hồi API

| Tình huống | Phản hồi thường dùng | Ghi chú |
|---|---|---|
| Không có token hoặc token không hợp lệ | 401 Unauthorized | Có thể trả WWW-Authenticate phù hợp |
| Token hợp lệ nhưng thiếu scope | 403 Forbidden | Không thực hiện thao tác |
| Subject không có quyền trên object | 403 hoặc 404 theo policy | Không làm lộ sự tồn tại của object nếu cần |
| Token hết hạn | 401 Unauthorized | Client refresh qua authorization server nếu flow cho phép |
| Introspection/JWKS lỗi | 5xx hoặc lỗi dịch vụ phù hợp | Không fallback sang allow |
| Rate limit | 429 Too Many Requests | Có thể kèm Retry-After |

Không trả token, claim nhạy cảm, signing key, stack trace hoặc chi tiết nội bộ trong error response. Thông báo cần đủ cho client xử lý nhưng không hỗ trợ dò danh tính hoặc cấu hình.

## 14. Logging, monitoring và incident response

### 14.1. Sự kiện cần ghi nhận

- Thời điểm, API, resource server và client ID.
- Issuer, audience, subject hoặc principal ở dạng được phép ghi.
- Scope/role được dùng và quyết định authorization.
- Kết quả xác minh token và loại lỗi.
- Token ID hoặc session correlation ID nếu cần và được bảo vệ.
- Sự kiện cấp, refresh, rotate, revoke và key rollover.
- Thay đổi JWKS, issuer configuration hoặc introspection policy.
- Request/correlation ID để liên kết gateway và backend.

Không ghi raw access token, refresh token, API key, password hoặc Authorization header. Nếu cần truy vết token cụ thể, dùng identifier không nhạy cảm hoặc hash theo chính sách được phê duyệt.

### 14.2. Dấu hiệu cần cảnh báo

- Một token được dùng từ client, địa điểm hoặc môi trường bất thường.
- Token xuất hiện ở nhiều nguồn hoặc thiết bị không phù hợp.
- Nhiều request bị từ chối do issuer/audience/scope sai.
- Tăng đột biến refresh hoặc introspection.
- Token bị sử dụng sau thời điểm thu hồi theo cơ chế trạng thái.
- API key hoặc token xuất hiện trong repository, artifact hoặc log.
- JWKS hoặc signing key thay đổi ngoài lịch.
- Một client sử dụng scope hoặc API vượt baseline.
- Nhiều lỗi xác minh chữ ký hoặc clock skew bất thường.

### 14.3. Ứng phó token bị lộ

1. Xác định loại token, issuer, client, audience, scope và resource server liên quan.
2. Giữ log và bằng chứng; không sao chép token vào ticket hoặc chat không an toàn.
3. Thu hồi refresh token, session hoặc client credential theo cơ chế tương ứng.
4. Vô hiệu hóa access token bằng introspection, denylist hoặc biện pháp phù hợp nếu có.
5. Nếu signing key bị lộ, phối hợp issuer và resource server thực hiện key rollover/incident procedure.
6. Xác định API, object và dữ liệu đã bị truy cập.
7. Xoay credential ở nơi token được lưu hoặc phát hành.
8. Xác minh token cũ không còn được chấp nhận theo chính sách và cập nhật inventory.

Nếu token bị lộ nhưng không có cơ chế thu hồi tức thời, giảm thời hạn chấp nhận theo quy trình sự cố và đánh giá những request đã xảy ra trong cửa sổ rủi ro.

## 15. Kiểm thử access token có phạm vi

Kiểm thử cần xác định rõ issuer, client, API, audience, loại token, principal, môi trường và dữ liệu thử nghiệm. Chỉ sử dụng token thử nghiệm và tài nguyên nằm trong phạm vi được phê duyệt.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Missing token | Request không có token | Bị từ chối |
| Invalid signature | JWT có chữ ký sai hoặc khóa không tin cậy | Bị từ chối |
| Issuer | Token từ issuer khác | Bị từ chối |
| Audience | Token dành cho API khác | Bị từ chối |
| Expiration | Token hết hạn hoặc chưa tới nbf | Bị từ chối |
| Algorithm | Thuật toán ngoài allowlist | Bị từ chối |
| Token type | ID token hoặc JWT sai profile được gửi tới API | Bị từ chối |
| Scope | Token thiếu scope cần thiết | Bị từ chối |
| Object access | Token hợp lệ nhưng subject truy cập object ngoài quyền | Bị từ chối |
| Opaque introspection | Token inactive hoặc introspection lỗi | Không được chấp nhận theo policy |
| Refresh/revocation | Refresh token bị thu hồi hoặc reuse | Không cấp access token mới |
| Key rotation | Token ký bằng khóa mới trong giai đoạn rollover | Xác minh đúng trust window |
| Replay | Sender-constrained proof hoặc request bị dùng lại | Phát hiện/từ chối theo profile |
| Storage | Token bị ghi vào log, URL hoặc artifact | Không xuất hiện trong dữ liệu quan sát |
| Failure mode | JWKS hoặc authorization server không khả dụng | Không fallback sang allow |

### 15.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thêm issuer, client hoặc resource server.
- Thay audience, scope, role hoặc token profile.
- Thay signing algorithm, JWKS hoặc khóa ký.
- Thay token lifetime, refresh hoặc revocation policy.
- Chuyển JWT sang opaque token hoặc ngược lại.
- Thêm introspection, DPoP hoặc mTLS.
- Thay gateway, proxy hoặc cách lưu token ở client.
- Thay đổi authorization theo tenant hoặc object.
- Thay đổi logging, cache hoặc failure policy.

Mỗi phát hiện cần liên kết client, token profile, API, cấu hình, bằng chứng, owner và kết quả xác minh lại.

## 16. Ví dụ: access token cho API tài liệu

Giả sử một nền tảng có web client, API tài liệu và worker xử lý báo cáo. Người dùng đăng nhập qua OIDC; worker gọi API bằng danh tính workload.

### 16.1. Token cho người dùng

- Client yêu cầu scope `documents.read` và audience của API tài liệu.
- Authorization server cấp access token sau khi xử lý flow và policy.
- API xác minh issuer, chữ ký, audience, thời hạn và token type.
- API kiểm tra scope và quyền của subject trên tài liệu thuộc tenant.
- Token không được dùng để gọi API thanh toán vì audience khác.

### 16.2. Token cho worker

- Worker dùng workload identity hoặc client credentials.
- Token chỉ có scope cần thiết, chẳng hạn quyền đọc metadata báo cáo.
- Token có thời hạn ngắn và audience của API đích.
- API nhận diện client/workload và kiểm tra quyền trên tài nguyên.
- Credential được quản lý qua secret manager hoặc federation.

### 16.3. Xử lý token bị lộ

Nếu token người dùng bị lộ, nhóm vận hành xác định issuer, subject, client, audience và scope; kiểm tra request log; thu hồi session/refresh token và vô hiệu hóa access token theo khả năng hệ thống. Nếu token là JWT tự xác minh, API có thể tiếp tục chấp nhận tới `exp` nếu không có kiểm tra trạng thái. Do đó lifetime ngắn và quy trình incident response là một phần của thiết kế.

### 16.4. Kiểm soát theo lớp

| Lớp | Kiểm soát |
|---|---|
| Issuance | Authorization server, client policy và scope tối thiểu |
| Token | Audience, expiry, token type và claim hợp đồng |
| Validation | Signature hoặc introspection, issuer và thời gian |
| Authorization | Scope, tenant và object-level permission |
| Client | Secure storage, TLS và không log token |
| Operations | Rotation, revocation, monitoring và incident response |

## 17. Sai lầm thường gặp

- **Coi token là bằng chứng đăng nhập cho mọi nơi:** token chỉ có ngữ nghĩa và audience được định nghĩa.
- **Dùng ID token làm access token:** nhầm mục đích giữa client OIDC và resource server.
- **Chỉ decode JWT:** bỏ qua xác minh chữ ký và claim.
- **Không kiểm tra audience:** token dành cho API khác được chấp nhận.
- **Cấp scope quá rộng:** tăng tác động nếu token bị lộ.
- **Để token sống quá lâu:** kéo dài cửa sổ lạm dụng credential.
- **Gửi refresh token tới resource server:** làm lộ credential có khả năng cấp token mới.
- **Đặt token trong URL hoặc log:** tạo thêm nơi token bị lưu ngoài kiểm soát.
- **Tin `kid` hoặc JWKS URL do token cung cấp:** để dữ liệu không tin cậy ảnh hưởng nguồn khóa.
- **Cache introspection quá lâu:** làm chậm hiệu lực thu hồi.
- **Không có failure policy:** hệ thống có thể vô tình cho phép request khi issuer hoặc JWKS lỗi.
- **Dùng chung token giữa nhiều client:** khó thu hồi riêng và khó truy vết nguồn lạm dụng.
- **Coi scope là quyền trên mọi object:** bỏ qua authorization theo tenant và quan hệ nghiệp vụ.
- **Không kiểm tra sender constraint:** token bị sao chép có thể được dùng lại từ client khác.

## 18. Checklist rà soát access token

- [ ] Mỗi token có issuer, client, audience, mục đích và owner rõ ràng.
- [ ] API phân biệt access token, ID token, refresh token và session.
- [ ] Client gửi access token qua kênh TLS và Authorization header phù hợp.
- [ ] Token không xuất hiện trong URL, log, source code, artifact hoặc analytics.
- [ ] Scope được giới hạn theo chức năng và use case.
- [ ] Audience được kiểm tra chính xác tại từng resource server.
- [ ] JWT được xác minh chữ ký, issuer, audience, thời hạn, thuật toán và token type.
- [ ] JWKS lấy từ issuer tin cậy; cache và key rollover có kiểm soát.
- [ ] Opaque token introspection có xác thực, timeout, cache và failure policy.
- [ ] Authorization được kiểm tra theo endpoint, object và tenant.
- [ ] Access token lifetime phù hợp với mức độ nhạy cảm và khả năng thu hồi.
- [ ] Refresh token được bảo vệ, rotation và reuse detection được xem xét.
- [ ] Có cơ chế revoke hoặc giảm thời gian chấp nhận token khi sự cố.
- [ ] DPoP hoặc mTLS được cân nhắc cho client/API nhạy cảm.
- [ ] Token storage phù hợp với browser, mobile và backend threat model.
- [ ] Gateway không chuyển tiếp token tới API sai audience.
- [ ] Logging có thể truy vết mà không ghi raw token.
- [ ] Có cảnh báo cho token misuse, refresh bất thường và key/config drift.
- [ ] Có quy trình ứng cứu token bị lộ và xác minh thu hồi.
- [ ] Kiểm thử được thực hiện trong phạm vi phê duyệt và sau thay đổi.

## Kết luận

Access token cho phép client truy cập API trong phạm vi quyền và điều kiện được authorization server cấp. Resource server phải xác minh token theo đúng issuer, audience, thời hạn, loại token và cơ chế chữ ký hoặc introspection; sau đó tiếp tục kiểm tra scope cùng quyền trên từng object. Bảo vệ token đòi hỏi quản lý vòng đời, lưu trữ và truyền an toàn, khả năng thu hồi, giám sát và kiểm thử có phạm vi. Khi token được xem là credential nhạy cảm và được quản lý xuyên suốt vòng đời, tổ chức có thể giảm nguy cơ mạo danh, replay và truy cập vượt quyền qua API.

