# Token hợp lệ nhưng API trả 401 hoặc 403

Một access token có thể được phát hành thành công, chữ ký JWT có thể xác minh được và thời hạn vẫn còn, nhưng API vẫn trả HTTP 401 hoặc 403. Điều này không nhất thiết có nghĩa Authorization Server (AS) đã cấp token sai. Resource Server (RS), API Gateway hoặc lớp authorization có thể đang kiểm tra một điều kiện khác với điều kiện client đã giả định: audience, issuer, token type, scope, tenant, quyền trên đối tượng hoặc sender constraint.

Khi chẩn đoán, cần tách ba câu hỏi: token có được phát hành bởi issuer tin cậy không; token có dành cho API đang nhận request không; và subject/client có quyền thực hiện đúng thao tác trên tài nguyên cụ thể không. Chữ ký hợp lệ chỉ trả lời một phần câu hỏi đầu tiên. Token còn hạn cũng không tự chứng minh request có quyền.

## 1. Phân biệt 401 và 403

Theo ngữ nghĩa HTTP, hai status code biểu thị hai loại vấn đề khác nhau:

| HTTP status | Ý nghĩa thường gặp | Hướng kiểm tra đầu tiên |
|---|---|---|
| 401 Unauthorized | Request thiếu credential xác thực phù hợp hoặc credential không được chấp nhận. Server cần gửi WWW-Authenticate challenge. | Header Authorization, scheme, token type, chữ ký, issuer, audience, thời hạn và sender proof. |
| 403 Forbidden | Server hiểu request nhưng từ chối thực hiện do không đủ quyền hoặc policy không cho phép. | Scope, role, tenant membership, ownership, resource policy và điều kiện nghiệp vụ. |

Tên Unauthorized của 401 dễ gây nhầm: trong thực tế đây thường là lỗi xác thực credential. 403 thường xuất hiện sau khi hệ thống đã nhận diện được principal nhưng principal không có quyền thực hiện thao tác.

Với OAuth Bearer Token theo RFC 6750, các lỗi thường gặp:

| OAuth error | Status thường dùng | Diễn giải |
|---|---|---|
| invalid_request | 400 | Request gửi token sai cấu trúc hoặc dùng nhiều cách truyền token không được phép. |
| invalid_token | 401 | Token hết hạn, bị thu hồi, sai chữ ký, không hợp lệ hoặc không được chấp nhận. |
| insufficient_scope | 403 | Token hợp lệ nhưng không có scope đủ cho resource/action. |

Một gateway hoặc reverse proxy cũng có thể trả 401/403 trước khi request đến ứng dụng. Vì vậy, không nên kết luận chỉ từ status code; cần xem response header, error code và log của đúng thành phần đã tạo response.

## 2. Quy trình chẩn đoán tổng thể

Hãy đi từ lớp ngoài vào trong, giữ nguyên request gây lỗi và thay đổi từng yếu tố một:

~~~text
Client request
     |
     v
Gateway / reverse proxy
     |
     v
Token extraction and scheme
     |
     v
Token validation
  - issuer / signature / time
  - audience / token type
  - introspection state
     |
     v
Sender constraint
  - DPoP / mTLS
     |
     v
Authorization
  - scope / role / tenant
  - object ownership / policy
     |
     v
API handler
~~~

Thứ tự thực hiện:

1. Ghi lại method, path, thời điểm, status, response headers và correlation ID.
2. Xác định thành phần trả lỗi: CDN/WAF, gateway, service mesh hay API.
3. Xác minh client thực sự gửi access token dự kiến và đúng Authorization scheme.
4. Kiểm tra token theo profile mà API chấp nhận.
5. Kiểm tra audience, scope, tenant và quyền trên đối tượng.
6. Kiểm tra DPoP hoặc mTLS nếu token bị ràng buộc với sender.
7. So sánh kết quả giữa gateway và backend để tìm lớp policy gây từ chối.
8. Chỉ thay đổi cấu hình sau khi xác định được điều kiện validation hoặc authorization thất bại.

Không gửi token thật vào ticket, chat, ảnh chụp màn hình hoặc công cụ decode JWT trực tuyến. Khi cần chia sẻ bằng chứng, dùng token đã redacted hoặc fingerprint một chiều được tạo theo quy trình an toàn.

## 3. Xác nhận request thực sự gửi đúng token

Lỗi đơn giản nhưng thường gặp là client dùng nhầm token, token cũ trong cache hoặc token dành cho API khác. Trước khi phân tích claim, hãy xác nhận:

- Header Authorization có được gửi không?
- Có đúng một credential theo scheme mà API yêu cầu không?
- Client có gửi ID token thay cho access token không?
- Token có bị cắt, URL decode sai, thêm dấu ngoặc kép hoặc khoảng trắng không?
- Có proxy nào xóa, ghi đè hoặc nhân đôi Authorization header không?
- Request có đi qua đúng environment, host, API version và route không?
- Client có đang dùng token từ phiên đăng nhập hoặc tài khoản khác không?

Ví dụ với Bearer token:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example.net
Authorization: Bearer <access-token>
~~~

Không gửi access token trong query string. URL thường xuất hiện trong browser history, proxy log, analytics và referrer. Dùng header Authorization qua TLS.

Nếu ứng dụng có nhiều loại token, hãy kiểm tra nơi token được lấy. ID token dùng để OIDC client xác minh đăng nhập; access token dùng để gọi protected resource. Cùng issuer ký cả hai không làm chúng thay thế cho nhau.

## 4. Đọc response challenge và error code

Với Bearer token, WWW-Authenticate thường cung cấp scheme và OAuth error. Ví dụ:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token",
                  error_description="The access token expired"
~~~

Hoặc:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope",
                  scope="orders.read"
~~~

Response thực tế có thể lược bỏ error_description hoặc thông tin scope để tránh tiết lộ policy. Hãy dùng error code nội bộ và correlation ID để tra log phía server.

Nếu response không có challenge hoặc có format khác, có thể request bị từ chối bởi gateway, WAF hoặc ứng dụng trước khi OAuth middleware xử lý. Kiểm tra header như Server, request ID của gateway và trace để xác định nguồn response; các header này chỉ là manh mối, không phải bằng chứng tuyệt đối.

## 5. Xác minh issuer và chữ ký

Với JWT access token, RS cần lấy public key từ JWKS gắn với issuer đã tin cậy, xác minh chữ ký theo thuật toán được cho phép rồi kiểm tra claim. Một JWT decode được không có nghĩa chữ ký hợp lệ.

Kiểm tra:

1. iss có khớp chính xác issuer đã cấu hình cho API không?
2. kid có tồn tại trong JWKS của đúng issuer không?
3. Key type, use, alg và thuật toán ký có phù hợp policy không?
4. Chữ ký có xác minh thành công không?
5. Token có đúng profile/type mà endpoint chấp nhận không?
6. RS có vô tình dùng JWKS cache của issuer hoặc environment khác không?

Các lỗi thường gặp:

- Client lấy token từ staging nhưng gọi production API.
- API tin issuer cũ sau khi cấu hình chuyển sang issuer mới.
- JWKS cache chưa cập nhật khóa mới sau key rotation.
- kid trùng giữa hai issuer nhưng cache chỉ namespace theo kid.
- API chấp nhận thuật toán hoặc key type không nằm trong allowlist.
- Một service dùng nhầm validator của ID token cho access token.

Nếu dùng opaque access token, không decode token để tìm claim. RS cần introspection theo RFC 7662 hoặc cơ chế xác minh trạng thái được hệ thống định nghĩa.

## 6. Kiểm tra audience: token có dành cho API này không?

Audience mismatch là nguyên nhân phổ biến khiến token có chữ ký hợp lệ vẫn bị 401. Claim aud xác định bên nhận token; API phải kiểm tra audience có chứa định danh resource server mà nó đại diện hay không.

Ví dụ:

~~~text
Access token:
  iss = https://identity.example.net
  aud = profile-api
  scope = profile.read

Request:
  GET https://api.example.net/orders/42

Orders API expects:
  aud = orders-api
~~~

Orders API phải từ chối token dành cho profile-api, kể cả khi token chưa hết hạn và chữ ký đúng. Không bỏ qua audience chỉ vì hai API cùng tin một issuer hoặc request đến từ mạng nội bộ.

Kiểm tra thêm:

- Client có yêu cầu đúng resource/audience ở authorization hoặc token request không?
- AS có ánh xạ resource URI sang audience theo cấu hình dự kiến không?
- Gateway có chuyển token dành cho gateway xuống API backend không?
- Token có nhiều audience và API có policy chấp nhận chính xác tập audience đó không?
- API đang so khớp audience chính xác hay dùng wildcard/substring quá rộng?

Nếu cần gọi nhiều API, hãy yêu cầu token dành cho từng resource hoặc dùng Token Exchange theo policy của AS. Không sửa claim aud trong JWT ở client.

## 7. Kiểm tra thời gian và trạng thái token

Token có thể hợp lệ khi client nhận nhưng đã hết hạn trước khi API xử lý. So sánh thời gian hiện tại của RS với các claim:

| Claim/trạng thái | Điều cần xác minh |
|---|---|
| exp | Thời điểm token hết hạn; không chấp nhận sau thời điểm này, có xét clock skew nhỏ theo policy. |
| nbf | Token chưa được sử dụng trước thời điểm này. |
| iat | Thời điểm phát hành; phát hiện token có thời gian bất thường hoặc quá cũ theo policy. |
| Introspection active | Token có còn active theo AS không. |
| Revocation/session state | Token hoặc grant có bị thu hồi, session có bị disable không. |

Đồng hồ máy client, gateway, RS và AS có thể lệch nhau. Đồng bộ thời gian server bằng nguồn đáng tin và cấu hình clock skew có giới hạn. Không tăng clock skew quá rộng chỉ để che lỗi NTP.

Với opaque token hoặc hệ thống yêu cầu thu hồi nhanh, kiểm tra introspection cache:

- Cache positive response còn fresh không?
- TTL có vượt revocation latency budget không?
- Token có bị revoke sau thời điểm cache được tạo không?
- Có event invalidation bị mất hoặc xử lý trễ không?
- Cache key có namespace đúng issuer, RS và token type không?

Introspection active=true chỉ cho biết token active theo ngữ cảnh AS trả về. RS vẫn phải kiểm tra audience, scope và quyền trên resource.

## 8. Kiểm tra token type và profile

Một API có thể từ chối token dù token được ký đúng vì token thuộc loại không phù hợp:

- ID token được gửi đến API thay cho access token.
- Access token opaque được xử lý như JWT hoặc ngược lại.
- JWT access token có typ không đúng profile mà API yêu cầu.
- DPoP-bound token được gửi theo Bearer scheme.
- Token được phát hành cho một protocol flow hoặc resource khác.

RS cần công bố rõ token type/profile được chấp nhận. Với JWT access token theo RFC 9068, validator cần tuân thủ profile JWT access token thay vì dùng một bộ quy tắc JWT chung. Không chỉ dựa vào hình dạng ba phần của chuỗi JWT để xác định token type.

Không dùng ID token để gọi API chỉ vì ID token có sub, email hoặc role claim. API phải nhận access token có audience và quyền phù hợp.

## 9. Kiểm tra scope và quyền chức năng

Nếu token đã qua authentication/validation nhưng API trả 403, hãy kiểm tra quyền được cấp:

- Token có scope cần thiết cho endpoint không?
- Scope được biểu diễn bằng scope, scp hay claim riêng của provider?
- API có ánh xạ scope sang permission đúng không?
- Client đã yêu cầu đúng scope và AS đã thực sự cấp scope đó chưa?
- Scope có phân biệt hoa/thường hoặc tên resource prefix không?
- Endpoint có yêu cầu role, permission hoặc authorization detail bổ sung không?

Ví dụ:

~~~text
Token scope:
  orders.read

Request:
  POST /orders/42/cancel

API requires:
  orders.cancel

Expected:
  403 Forbidden (insufficient authorization)
~~~

Không nhầm scope yêu cầu trong authorization request với scope thực tế được cấp trong token/response. RS chỉ được dựa vào quyền đã xác minh trong credential. Nếu AS cấp ít scope hơn, client phải xử lý theo kết quả thực tế.

Scope thường mô tả nhóm chức năng. Nó không nhất thiết cấp quyền trên mọi bản ghi. orders.read không có nghĩa người dùng được đọc đơn hàng của mọi khách hàng hoặc mọi tenant.

## 10. Kiểm tra role, tenant và quyền trên đối tượng

Một token có audience và scope đúng vẫn có thể bị 403 do authorization policy ở tầng nghiệp vụ:

- Người dùng chưa có membership trong tenant đang truy cập.
- Membership đã bị thu hồi nhưng token còn chứa claim cũ.
- Role không đủ cho thao tác quản trị.
- Người dùng không phải owner của object.
- Đơn hàng thuộc tổ chức khác.
- Resource đang ở trạng thái không cho phép thao tác.
- Policy ABAC yêu cầu thuộc tính như vùng, mức rủi ro, thời gian hoặc trạng thái phê duyệt.

Quy trình kiểm tra:

1. Xác định principal từ token đã xác minh.
2. Xác định tenant từ nguồn có thẩm quyền, không tin tenant ID do caller tự khai.
3. Tải membership/role theo trạng thái hiện tại nếu policy yêu cầu.
4. Xác định resource cụ thể và tenant/owner của resource.
5. Đánh giá scope, role, relationship và điều kiện nghiệp vụ.
6. Ghi lý do từ chối ở audit log với thông tin tối thiểu.

Ví dụ token:

~~~json
{
  "iss": "https://identity.example.net",
  "sub": "user-42",
  "aud": "orders-api",
  "tenant_id": "tenant-acme",
  "scope": "orders.read"
}
~~~

Nếu request cố đọc đơn hàng thuộc tenant-northwind, API phải từ chối trừ khi policy đã xác minh cho phép truy cập liên tenant. Tenant claim không thay thế kiểm tra quyền trên từng object.

## 11. Kiểm tra DPoP hoặc mTLS sender constraint

Access token có thể bị ràng buộc với khóa DPoP hoặc chứng thư client mTLS. Khi đó, token đúng chữ ký và audience vẫn không đủ; request phải chứng minh đang được gửi bởi sender giữ khóa/chứng thư đã bind.

### DPoP

Kiểm tra:

- Client dùng Authorization: DPoP <token> theo yêu cầu, không dùng Bearer.
- Header DPoP có proof JWT mới cho request.
- Chữ ký proof xác minh được bằng public JWK.
- cnf.jkt của access token khớp thumbprint public key trong proof.
- htm khớp HTTP method.
- htu khớp URI đã chuẩn hóa.
- iat, jti và nonce đáp ứng policy chống replay.
- ath khớp hash của access token.

Proof cũ hoặc proof được tạo cho URI khác có thể làm API từ chối request dù token còn hạn. Khi server trả use_dpop_nonce, client phải tạo proof mới với nonce và jti mới.

### Mutual TLS

Với mTLS-bound access token, RS/gateway cần xác minh client certificate trong TLS connection và đối chiếu certificate confirmation của token theo profile. Nếu TLS termination xảy ra tại proxy, cần cơ chế chuyển identity chứng thư qua trust boundary an toàn; không tin header certificate do Internet client tự gửi.

Không tự động hạ cấp sender-constrained token sang Bearer khi proof hoặc certificate bị thiếu. Fallback làm mất mục tiêu ràng buộc người gửi.

## 12. Kiểm tra gateway, reverse proxy và service mesh

Request có thể bị từ chối trước khi đến API:

- Gateway yêu cầu audience khác với backend.
- Gateway validate token thành công nhưng không forward Authorization header.
- Proxy xóa header do allowlist chưa cấu hình.
- Gateway chuyển sai scheme Bearer/DPoP.
- Service mesh yêu cầu mTLS workload identity nhưng client gọi trực tiếp.
- Route mapping đưa request đến service/environment khác.
- Policy tại gateway và backend không đồng nhất.

Hãy so sánh trace ở từng hop:

| Hop | Điều cần ghi nhận |
|---|---|
| Edge/WAF | Status, rule ID, request ID, có chặn trước authentication không. |
| API Gateway | Token validator result, issuer/audience decision, route, header forwarding result. |
| Service mesh | Workload identity, mTLS status, authorization policy. |
| Resource Server | Token profile, principal, scope/permission decision, resource policy. |

Không ghi raw token ở bất kỳ hop nào. Dùng fingerprint token được tạo an toàn, issuer ID, kid, correlation ID và lý do validation dạng mã.

Nếu gateway xác minh token nhưng downstream không nhận Authorization header, backend có thể trả 401. Nếu gateway bỏ qua audience và backend kiểm tra đúng, request có thể thành công ở gateway rồi thất bại ở backend. Hãy xác định chính xác lớp trả status.

## 13. JWKS cache và key rotation

JWT có thể bắt đầu thất bại sau khi AS xoay khóa:

- Token mới dùng kid chưa có trong JWKS cache.
- RS vẫn giữ JWKS cũ quá lâu.
- AS gỡ public key cũ trước khi token ký bằng khóa đó hết hạn.
- Cache bị namespace sai issuer.
- Fetch JWKS lỗi nhưng ứng dụng ghi đè cache tốt bằng response rỗng.

Kiểm tra:

1. kid trong JWT có thuộc JWKS của issuer đã xác minh không?
2. Cache age và lần refresh thành công gần nhất là khi nào?
3. JWKS response có Cache-Control, ETag hoặc Last-Modified gì?
4. Có rotation event hoặc thông báo thay đổi key không?
5. Unknown kid có kích hoạt refresh có kiểm soát không?
6. Public key có đúng key type, use và algorithm không?

Nếu kid chưa biết, refresh JWKS từ nguồn tin cậy một lần có kiểm soát; nếu vẫn không tìm thấy key thì từ chối token. Không lấy key từ URL do JWT chưa xác minh cung cấp và không thử mọi key bất kể kid.

## 14. Introspection và cache trạng thái token

Với opaque token hoặc token cần kiểm tra trạng thái tập trung, API có thể gọi introspection endpoint. Nếu introspection trả active=false, token phải bị từ chối. Nếu endpoint timeout, không được coi timeout là active=true.

Nếu token vừa bị revoke nhưng API vẫn chấp nhận, kiểm tra:

- Positive introspection cache TTL.
- exp còn lại so với TTL.
- Invalidation event có được phát và nhận không.
- Cache key có gắn đúng issuer, RS và token fingerprint không.
- API có dùng cache entry của client/resource khác không.
- RS có fallback sang local validation khi introspection thất bại mà không có policy không?

TTL positive cache tạo ra một giới hạn thực tế cho revocation latency. Nếu yêu cầu thu hồi nhanh, giảm TTL hoặc dùng event-driven invalidation/online check. Không cache positive response lâu hơn SLA thu hồi.

## 15. Bảng phân loại lỗi thường gặp

| Dấu hiệu | Khả năng nguyên nhân | Hướng xử lý |
|---|---|---|
| 401, không có Authorization header | Client không gửi token hoặc proxy xóa header. | Kiểm tra client request và header forwarding. |
| 401, invalid_token | Token hết hạn, sai chữ ký, issuer, audience hoặc bị revoke. | Kiểm tra từng điều kiện validation và trạng thái token. |
| 401 chỉ xảy ra ở production | Issuer/audience/environment hoặc JWKS khác nhau. | So sánh cấu hình production với token claims đã redacted. |
| 401 sau key rotation | JWKS cache cũ hoặc kid chưa biết. | Refresh JWKS có kiểm soát, kiểm tra overlap. |
| 401 với DPoP token | Sai scheme, proof thiếu/sai, ath/htu/htm/nonce mismatch. | Tạo proof mới và xác minh key binding. |
| 401 ở gateway nhưng backend không có log | Gateway/WAF đã từ chối. | Tra gateway request ID và policy log. |
| 403 với insufficient_scope | Scope được cấp không đủ. | Xác định scope endpoint yêu cầu và quyền thực tế trong token. |
| 403 chỉ với một tenant | Membership, tenant mapping hoặc dữ liệu resource sai. | Kiểm tra tenant context và membership hiện tại. |
| 403 chỉ với một object | Ownership/relationship hoặc trạng thái nghiệp vụ. | Kiểm tra object-level authorization. |
| 403 dù scope đúng | Role, policy ABAC, client permission hoặc sender constraint. | Tra decision log của authorization engine. |
| 401/403 chập chờn | Cache, nhiều instance, clock skew hoặc policy không đồng nhất. | So sánh node, cache version, thời gian và cấu hình. |
| Token active nhưng API từ chối | Active không đồng nghĩa đúng audience/scope/resource. | Tiếp tục kiểm tra token claims và authorization. |

## 16. Ví dụ chẩn đoán theo từng tình huống

### Tình huống A: JWT hợp lệ nhưng sai audience

Token đã xác minh chữ ký và chưa hết hạn:

~~~json
{
  "iss": "https://identity.example.net",
  "aud": "profile-api",
  "scope": "profile.read",
  "exp": 1796400000
}
~~~

Request gọi Orders API. Đây là lỗi audience, không phải lỗi scope. Orders API trả 401 invalid_token theo policy vì token không được phát hành cho nó. Cách sửa là yêu cầu token đúng resource/audience, không thêm orders.read vào token sai audience ở phía client.

### Tình huống B: Audience đúng nhưng thiếu scope

~~~json
{
  "iss": "https://identity.example.net",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1796400000
}
~~~

Client gọi POST /orders/42/cancel, endpoint yêu cầu orders.cancel. Token dành đúng API nhưng thiếu quyền chức năng; API trả 403. Cần xác định client có được yêu cầu scope đó không, người dùng có quyền consent/role tương ứng không và AS có cấp scope đó không.

### Tình huống C: Scope đúng nhưng sai tenant

Token có aud=orders-api và scope=orders.read, nhưng tenant trong token là tenant-acme, còn đơn hàng thuộc tenant-northwind. API từ chối bằng 403 theo policy tenant/object. Không sửa tenant ID trong request hoặc token để vượt qua kiểm tra.

### Tình huống D: Token DPoP-bound gửi theo Bearer

Access token có confirmation cnf.jkt, nhưng client gửi:

~~~http
Authorization: Bearer <access-token>
~~~

API yêu cầu DPoP scheme và proof tương ứng. Request bị từ chối dù access token còn hạn. Client cần gửi Authorization: DPoP cùng DPoP proof mới, được ký bằng key đã bind với token.

### Tình huống E: Opaque token đã revoke nhưng cache còn active

AS đã revoke grant, nhưng RS đang dùng positive introspection cache chưa hết TTL. Request có thể tiếp tục được chấp nhận trong cửa sổ cache. Kiểm tra revocation SLA, cache invalidation và TTL; với API nhạy cảm, dùng cache ngắn hoặc online status check theo policy.

## 17. Thu thập log và bằng chứng an toàn

Để chẩn đoán mà không làm lộ credential, log nên ghi:

- Timestamp UTC và clock offset của node.
- Correlation ID/trace ID và request ID của gateway.
- HTTP method, route template và status.
- Component tạo response.
- Issuer ID đã cấu hình, audience dự kiến và kết quả match.
- kid, token type/profile và validation error code.
- Kết quả scope/role/tenant/object authorization dưới dạng mã quyết định.
- DPoP/mTLS validation result nếu áp dụng.
- JWKS/introspection cache hit, age và version.
- Phiên bản policy/configuration đang chạy.

Không ghi:

- Raw access token, refresh token hoặc ID token.
- Authorization header đầy đủ.
- Private key, client secret hoặc certificate private material.
- DPoP proof đầy đủ hoặc introspection request chứa token.
- PII không cần thiết trong error description.

Nếu cần liên hệ một token giữa nhiều log, dùng fingerprint HMAC với secret dành riêng cho logging và luân chuyển theo policy. Không dùng hash không khóa nếu token có entropy thấp hoặc có khả năng bị dò.

## 18. Quy trình xử lý sự cố

Khi API trả 401/403 trong production:

1. Ghi nhận thời điểm, endpoint, method, status, request ID và tenant đã được xác định.
2. Xác định response đến từ edge, gateway, service mesh hay RS.
3. Kiểm tra client có gửi đúng access token và đúng scheme không.
4. Xác minh issuer, chữ ký, audience, token type và thời gian.
5. Kiểm tra introspection/revocation state nếu hệ thống dùng.
6. Kiểm tra DPoP/mTLS binding nếu token sender-constrained.
7. Nếu token hợp lệ cho API, kiểm tra scope, role, tenant membership và quyền object.
8. So sánh policy/configuration giữa các instance để tìm sai lệch.
9. Thực hiện thay đổi nhỏ nhất có thể và kiểm thử lại bằng request đã redacted.
10. Ghi root cause, ảnh hưởng, biện pháp khắc phục và kiểm thử hồi quy.

Không tăng scope hoặc tắt audience validation như một cách chữa cháy chung. Không cho phép mọi tenant hoặc mọi client chỉ để làm request thành công. Nếu cần cấp quyền mới, thay đổi phải qua quy trình authorization/consent phù hợp.

## 19. Kiểm thử hồi quy

Sau khi khắc phục, cần kiểm tra cả trường hợp được phép và bị từ chối:

| Test | Kết quả mong đợi |
|---|---|
| Access token đúng issuer, audience, thời hạn và scope | Request thành công nếu object policy cho phép. |
| Không gửi token | 401 và challenge phù hợp. |
| ID token gửi đến API | 401; API không coi ID token là access token. |
| Access token sai audience | 401. |
| Token hết hạn hoặc chưa có hiệu lực | 401. |
| Token bị revoke/inactive | 401 theo policy. |
| Token đúng audience nhưng thiếu scope | 403. |
| Token đúng scope nhưng sai tenant | 403. |
| Subject không có quyền trên object | 403 hoặc response không tiết lộ sự tồn tại object theo policy. |
| DPoP-bound token thiếu proof/sai key | Từ chối, không fallback Bearer. |
| mTLS-bound token dùng certificate khác | Từ chối. |
| JWKS cache chưa có key mới | Refresh có kiểm soát; chỉ chấp nhận sau khi xác minh key tin cậy. |
| Introspection timeout và cache hết hạn | Không tự coi token active. |
| Gateway không forward Authorization | Phát hiện ở trace và xử lý đúng cấu hình header. |

Test cần chạy xuyên cả đường đi thật qua gateway/proxy và gọi trực tiếp RS trong môi trường kiểm thử được phép. Không dùng token production thật trong test fixture.

## 20. Các lỗi chẩn đoán thường gặp

| Cách xử lý sai | Vì sao nguy hiểm | Cách làm đúng |
|---|---|---|
| Chỉ decode JWT rồi kết luận token hợp lệ | Không xác minh chữ ký hoặc issuer. | Xác minh chữ ký và toàn bộ claim theo profile. |
| Thấy exp còn hạn nên cho qua | Token có thể sai audience, type hoặc bị revoke. | Kiểm tra issuer, audience, type, state và authorization. |
| Tăng clock skew lớn để hết 401 | Mở rộng thời gian chấp nhận token không hợp lệ. | Sửa đồng bộ thời gian và chỉ dùng skew nhỏ có giới hạn. |
| Thêm scope rộng vào mọi token | Tăng quyền vượt nhu cầu và che lỗi policy. | Xác định permission tối thiểu cho endpoint. |
| Tắt audience validation | Cho phép token của API khác bị dùng chéo. | Sửa resource/audience ở luồng cấp token. |
| Tin tenant ID từ request | Có thể tạo cross-tenant access. | Dùng tenant context đã xác minh và membership. |
| Fallback DPoP/mTLS sang Bearer | Bỏ qua sender constraint. | Từ chối request và sửa client proof/certificate. |
| Log token để debug | Credential có thể bị lộ qua log/monitoring. | Dùng fingerprint và mã lỗi đã redacted. |
| Chỉ sửa gateway, bỏ qua RS | Downstream vẫn có thể bị gọi trực tiếp hoặc cấu hình lệch. | Xác minh tại từng RS và trust boundary. |
| Fail open khi introspection lỗi | Token không xác định trạng thái vẫn có thể truy cập. | Áp dụng outage policy được phê duyệt, ưu tiên fail closed cho API nhạy cảm. |

## 21. Checklist nhanh cho on-call

Khi nhận ticket "token hợp lệ nhưng API trả 401/403", hãy xác nhận:

- [ ] Đã xác định thành phần trả status code.
- [ ] Đã lưu method, route, thời điểm, request ID và WWW-Authenticate.
- [ ] Client gửi access token đúng và đúng scheme.
- [ ] Token không phải ID token hoặc token của flow khác.
- [ ] Issuer và chữ ký được xác minh theo trust configuration.
- [ ] Audience khớp chính xác API/resource.
- [ ] Token type/profile phù hợp.
- [ ] exp, nbf, clock skew và trạng thái revocation hợp lệ.
- [ ] JWKS cache/kid/key rotation không gây lỗi.
- [ ] Introspection cache không giữ trạng thái cũ ngoài revocation budget.
- [ ] DPoP hoặc mTLS proof/certificate khớp token nếu có.
- [ ] Scope/role/permission đủ cho endpoint.
- [ ] Tenant membership và quyền trên object hợp lệ.
- [ ] Gateway/proxy/service mesh không xóa header hoặc áp policy khác.
- [ ] Log không chứa token hoặc secret.
- [ ] Đã chạy test hồi quy cho trường hợp thành công và thất bại.

## 22. Nguyên tắc cần ghi nhớ

1. 401 thường chỉ credential không được chấp nhận; 403 thường chỉ principal không đủ quyền. Xác định thành phần trả lỗi trước khi sửa.
2. Chữ ký hợp lệ và token còn hạn không chứng minh token dành cho API hiện tại.
3. RS phải kiểm tra issuer, audience, token type/profile và thời gian.
4. ID token dùng cho OIDC client; access token dùng cho protected resource.
5. insufficient_scope thường dẫn đến 403; scope yêu cầu không đồng nghĩa scope đã được cấp.
6. Scope đúng vẫn chưa đủ nếu role, tenant membership, ownership hoặc policy object không cho phép.
7. DPoP/mTLS-bound token cần proof hoặc certificate tương ứng; không fallback sang Bearer.
8. JWKS và introspection cache có thể tạo lỗi chập chờn hoặc độ trễ thu hồi.
9. Gateway, proxy và service mesh có thể tạo 401/403 trước khi request đến API.
10. Chẩn đoán bằng correlation ID, mã lỗi và log đã redacted; tuyệt đối không đưa token thật vào ticket hoặc log.

Một access token chỉ thực sự phù hợp khi nó được phát hành bởi issuer tin cậy, dành cho đúng resource, còn hiệu lực, đúng loại credential và đáp ứng điều kiện sender binding nếu có. Sau đó, API vẫn phải đánh giá scope, role, tenant và quyền trên đối tượng cụ thể. Phân tách các lớp kiểm tra này giúp tìm đúng nguyên nhân của 401/403 mà không làm suy yếu policy bảo mật để che lỗi.
