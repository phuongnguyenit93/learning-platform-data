# Cache metadata, JWKS và introspection

Ứng dụng OAuth 2.0 và OpenID Connect (OIDC) thường phải đọc metadata của issuer, tải khóa công khai từ JWKS và gọi introspection để biết access token opaque còn active hay không. Nếu mọi request đều gọi các endpoint này, hệ thống tăng độ trễ và phụ thuộc trực tiếp vào Authorization Server (AS)/OpenID Provider (OP). Cache giúp giảm số lần gọi mạng, nhưng cache sai hoặc giữ dữ liệu quá lâu có thể khiến hệ thống chấp nhận token đã bị thu hồi, dùng khóa không còn tin cậy hoặc gửi token đến endpoint sai.

Vận hành cache cần cân bằng ba mục tiêu: tính sẵn sàng, hiệu năng và độ mới của thông tin bảo mật. Metadata và JWKS thường thay đổi ít nên có thể cache theo HTTP freshness/validator. Introspection phản ánh trạng thái token nên thời gian cache phải gắn với yêu cầu thu hồi và mức rủi ro của API. Mỗi cache phải được phân vùng theo issuer, resource/client và ngữ cảnh xác minh; không chia sẻ dữ liệu giữa các trust domain chỉ vì chúng dùng chung một cache server.

## 1. Ba loại dữ liệu cần cache

| Dữ liệu | Nguồn | Dùng để | Rủi ro nếu cache sai |
|---|---|---|---|
| Authorization Server Metadata / OIDC Discovery | Metadata endpoint của issuer đã tin cậy | Tìm authorization endpoint, token endpoint, JWKS URI, introspection endpoint và capability. | Dùng endpoint cũ hoặc endpoint bị thay đổi ngoài dự kiến. |
| JWKS | jwks_uri trong metadata đã xác minh | Lấy public key để xác minh chữ ký JWT. | Không nhận ra khóa mới, tiếp tục tin khóa đã bị thu hồi hoặc dùng nhầm key set. |
| Introspection response | Introspection endpoint của AS | Kiểm tra trạng thái active và thuộc tính của opaque access token hoặc token cần kiểm tra trạng thái. | Token đã revoke vẫn được chấp nhận trong thời gian cache còn hiệu lực. |

Ba loại dữ liệu có vòng đời khác nhau. Metadata mô tả cấu hình issuer; JWKS chứa public key; introspection mô tả trạng thái của một token cụ thể tại thời điểm kiểm tra. Không áp dụng một TTL chung cho cả ba.

## 2. Trust metadata trước khi cache

OIDC Discovery và OAuth 2.0 Authorization Server Metadata cung cấp thông tin về issuer và các endpoint. Client hoặc Resource Server (RS) phải bắt đầu từ issuer đã được cấu hình hoặc onboarding qua quy trình tin cậy.

Quy trình lấy metadata:

1. Xác định issuer từ cấu hình tin cậy, tenant registry đã được quản trị hoặc registration đã xác minh.
2. Gọi metadata endpoint qua HTTPS.
3. Kiểm tra trường issuer trong metadata khớp chính xác issuer dự kiến.
4. Kiểm tra endpoint và capability cần dùng có hợp lệ theo policy.
5. Lưu metadata cùng issuer, thời điểm lấy, thời điểm hết hạn và validator HTTP.
6. Chỉ sử dụng JWKS URI, token endpoint hoặc introspection endpoint lấy từ metadata đã xác minh.

Không lấy issuer hoặc URL JWKS từ JWT chưa xác minh rồi tự động gọi URL đó. Không dùng jku/x5u do token header cung cấp làm nguồn khóa tùy ý. Cách làm này có thể dẫn đến SSRF hoặc khiến hệ thống tin metadata/khóa do attacker kiểm soát.

Ví dụ metadata rút gọn:

~~~json
{
  "issuer": "https://identity.example.net",
  "authorization_endpoint": "https://identity.example.net/authorize",
  "token_endpoint": "https://identity.example.net/token",
  "jwks_uri": "https://identity.example.net/.well-known/jwks.json",
  "introspection_endpoint": "https://identity.example.net/introspect"
}
~~~

Đây là ví dụ minh họa; metadata thực tế có thể chứa nhiều trường khác và endpoint cụ thể phụ thuộc AS. Khi refresh metadata, kiểm tra issuer vẫn khớp và không tự động tin một host mới chỉ vì response được trả về từ một request trước đó.

## 3. Cache freshness và HTTP validators

Metadata và JWKS thường được phục vụ qua HTTP. Server có thể gửi Cache-Control, Expires, ETag hoặc Last-Modified để hướng dẫn client cache và revalidate.

| Header | Cách sử dụng |
|---|---|
| Cache-Control: max-age | Thời gian response có thể được coi là fresh theo HTTP caching rules. |
| Expires | Thời điểm response hết fresh nếu không có chỉ dẫn ưu tiên khác. |
| ETag | Validator để client gửi If-None-Match khi revalidate. |
| Last-Modified | Validator thời gian để gửi If-Modified-Since. |
| 304 Not Modified | Xác nhận representation chưa thay đổi; client có thể tiếp tục dùng bản cache và cập nhật freshness theo response. |

Client nên tôn trọng chỉ dẫn cache hợp lệ của server, đồng thời có giới hạn TTL tối đa theo policy vận hành. Không tự đặt TTL dài vô hạn chỉ vì endpoint ít thay đổi. Nếu provider không gửi validator, client vẫn cần một TTL có giới hạn và cơ chế refresh có kiểm soát.

Ví dụ:

~~~http
GET /.well-known/openid-configuration HTTP/1.1
Host: identity.example.net
If-None-Match: "metadata-v17"
~~~

Nếu metadata chưa thay đổi:

~~~http
HTTP/1.1 304 Not Modified
ETag: "metadata-v17"
Cache-Control: public, max-age=300
~~~

304 không có body mới; client tiếp tục dùng representation đã cache. Client không được xóa metadata hợp lệ chỉ vì response 304 không chứa JSON.

### Freshness không đồng nghĩa với trust

Một response vừa tải về vẫn có thể không đáng tin nếu issuer hoặc nguồn metadata chưa được xác minh. Ngược lại, một response cũ vẫn có thể còn hợp lệ trong khoảng stale được policy cho phép. Trust đến từ issuer/configuration và xác minh nội dung; freshness chỉ nói representation có mới theo cache policy hay không.

## 4. Thiết kế metadata cache

Một metadata cache entry nên lưu:

- Issuer identifier đã cấu hình.
- Metadata document đã xác minh.
- URL nguồn và thời điểm tải thành công.
- ETag/Last-Modified nếu có.
- Fresh-until và giới hạn stale-until theo policy.
- Version hoặc generation của cấu hình issuer.
- Trạng thái issuer: active, suspended hoặc retired.

Cache key cần gắn với issuer đã chuẩn hóa và môi trường. Không dùng một key chung như oidc-metadata cho mọi tenant hoặc mọi môi trường.

Ví dụ:

~~~text
metadata_cache_key = (
  environment,
  trusted_issuer,
  configuration_version
)
~~~

Khi metadata hết fresh, client có thể revalidate bằng ETag/Last-Modified hoặc tải representation mới. Nếu metadata thay đổi endpoint, hãy kiểm tra lại issuer và policy trước khi cập nhật cache. Có thể cần quy trình phê duyệt thay đổi endpoint với issuer nhạy cảm hoặc tenant có yêu cầu quản trị cao.

Không thay metadata hiện tại bằng response lỗi, JSON thiếu trường bắt buộc hoặc document có issuer không khớp. Giữ trạng thái lỗi riêng để quan sát và thực hiện retry có giới hạn.

## 5. Cache JWKS để xác minh JWT

JWKS là JSON Web Key Set chứa public key mà issuer công bố. RS dùng public key phù hợp để xác minh chữ ký JWT access token; OIDC client dùng key tương ứng để xác minh ID token. JWKS thường được cache để tránh gọi endpoint mỗi request.

Ví dụ JWKS rút gọn:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "signing-key-2026-02",
      "use": "sig",
      "alg": "RS256",
      "n": "<public-modulus>",
      "e": "AQAB"
    }
  ]
}
~~~

Khi xác minh JWT:

1. Xác định issuer từ cấu hình trust đã có.
2. Lấy JWKS cache gắn với issuer đó.
3. Chọn key theo kid và kiểm tra key type, use, alg cùng policy.
4. Xác minh chữ ký bằng thuật toán được allowlist.
5. Kiểm tra iss, aud, exp, token type/profile và các claim cần thiết.

Không chọn khóa chỉ dựa vào kid mà bỏ qua issuer. kid không phải định danh toàn cục; hai issuer có thể cùng dùng một kid cho hai public key khác nhau.

### Namespace cache theo issuer

Cache key nên bao gồm ít nhất issuer và JWKS URI đã xác minh; có thể thêm môi trường và version cấu hình:

~~~text
jwks_cache_key = (
  environment,
  trusted_issuer,
  verified_jwks_uri,
  configuration_version
)
~~~

Không dùng cache chỉ theo kid. Không dùng JWKS của issuer A để xác minh token của issuer B, kể cả khi kid và thuật toán giống nhau.

## 6. Key rotation và overlap

AS cần có thể xoay khóa ký mà không làm gián đoạn tất cả client/RS. Quy trình rotation thông thường:

1. Tạo khóa ký mới.
2. Công bố public key mới trong JWKS trước khi bắt đầu ký token bằng khóa đó.
3. Duy trì đồng thời public key cũ và mới trong khoảng overlap.
4. Chuyển AS sang ký bằng private key mới.
5. Chờ các token ký bằng khóa cũ hết hạn theo lifetime và clock skew đã thiết kế.
6. Gỡ public key cũ khỏi JWKS sau khi không còn cần xác minh token hợp lệ, trừ trường hợp có yêu cầu giữ lâu hơn.

Ví dụ:

~~~text
Thời điểm T0: JWKS = [K_old]
Thời điểm T1: JWKS = [K_old, K_new]
Thời điểm T2: AS bắt đầu ký bằng K_new
Thời điểm T3: Token ký bằng K_old đã hết hạn theo policy
Thời điểm T4: JWKS = [K_new]
~~~

RS phải refresh JWKS khi gặp kid chưa biết, nhưng cần kiểm soát tần suất để không tạo request storm. Nếu RS giữ JWKS quá lâu, nó có thể không nhận ra K_new. Nếu xóa K_old quá sớm, token chưa hết hạn ký bằng K_old sẽ bị từ chối.

### Khi khóa bị compromise

Rotation bình thường có overlap; xử lý khóa bị lộ là tình huống khẩn cấp khác. AS có thể phải ngừng ký bằng khóa bị compromise, gỡ public key, revoke token liên quan hoặc chuyển sang khóa mới ngay. RS cần cơ chế emergency refresh/invalidation hoặc denylist theo key/token khi policy yêu cầu.

Không áp dụng stale-key grace period vô hạn khi có tín hiệu compromise. Nếu không thể xác minh an toàn do không lấy được trạng thái khóa mới, quyết định fail closed hay tiếp tục tạm thời phải theo incident policy, mức nhạy cảm của API và thời hạn stale được phê duyệt.

## 7. Xử lý kid chưa biết

Một JWT có kid không có trong JWKS cache có thể là token hợp lệ được ký bằng khóa mới, hoặc token giả được tạo để ép RS gọi JWKS liên tục.

Quy trình xử lý:

1. Kiểm tra token khai báo issuer có thuộc allowlist không.
2. Chỉ tra JWKS cache của issuer đó.
3. Nếu kid chưa có, thực hiện tối đa một lần refresh đồng thời cho issuer/JWKS cache (single-flight).
4. Nếu refresh thành công, thử tìm key lại và xác minh chữ ký.
5. Nếu kid vẫn không tồn tại, từ chối token.
6. Áp dụng cooldown/negative cache ngắn cho kết quả kid không tồn tại để giảm request lặp.

Negative cache phải có TTL ngắn và được namespace theo issuer, JWKS version hoặc cache generation. Không cache kết quả unknown kid quá lâu vì khóa mới có thể vừa được công bố. Không để mỗi request với một kid ngẫu nhiên tạo một lần fetch JWKS riêng.

Không dùng key khác trong JWKS để thử xác minh chỉ vì kid không khớp. Không bỏ qua kid khi issuer có nhiều khóa và không chấp nhận JWT nếu chữ ký không xác minh bằng key được chọn theo policy.

## 8. HTTP caching và JWKS refresh

JWKS endpoint có thể gửi Cache-Control, ETag và Last-Modified giống metadata. RS nên:

- Cache JWKS trong TTL hợp lý theo header và policy.
- Revalidate bằng ETag/If-None-Match khi hết fresh.
- Xử lý 304 bằng cách giữ key set hiện có và cập nhật freshness.
- Chỉ cập nhật cache khi JSON hợp lệ và có cấu trúc JWKS chấp nhận được.
- Giới hạn response size, số lượng key và thời gian fetch.
- Dùng timeout, retry có backoff và jitter.
- Chống thundering herd bằng single-flight và refresh lock theo issuer.
- Giữ cache riêng cho từng issuer và môi trường.

Nếu response JWKS lỗi hoặc không hợp lệ, không ghi đè cache tốt bằng một key set rỗng. Ghi nhận trạng thái fetch failure và áp dụng stale policy đã định nghĩa.

### Stale-while-revalidate và stale-if-error

Một hệ thống có thể cho phép dùng JWKS cache cũ trong thời gian giới hạn khi upstream tạm lỗi. Điều này tăng availability nhưng kéo dài thời gian tin một key có thể đã bị gỡ. Chính sách phải xác định:

- Stale tối đa bao lâu.
- API nào được phép dùng stale key.
- Có tín hiệu compromise hoặc issuer suspension nào buộc dừng ngay không.
- Có cần yêu cầu refresh đồng bộ cho thao tác nhạy cảm không.
- Khi hết stale window thì fail closed như thế nào.

Stale policy không được làm mất khả năng emergency invalidation. Nếu issuer bị compromise hoặc key bị thu hồi khẩn cấp, cache stale không được tiếp tục tin key chỉ để giữ availability.

## 9. Introspection theo RFC 7662

Introspection cho phép RS hỏi AS về trạng thái và thuộc tính của token. Cơ chế này thường được dùng với opaque access token, nhưng cũng có thể được dùng khi hệ thống cần trạng thái tập trung của token.

Request minh họa:

~~~http
POST /introspect HTTP/1.1
Host: identity.example.net
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <resource-server-authentication>

token=<opaque-access-token>
&token_type_hint=access_token
~~~

Response active minh họa:

~~~json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "orders-worker",
  "sub": "user-742",
  "aud": "orders-api",
  "iss": "https://identity.example.net",
  "exp": 1796400000
}
~~~

RS phải xác minh response đến từ introspection endpoint tin cậy qua TLS và áp dụng các thuộc tính theo hợp đồng. Chỉ khi active là true và các điều kiện issuer, audience, thời gian, scope cùng policy đạt thì request mới có thể được tiếp tục. Response active không tự động có nghĩa token được phép gọi mọi endpoint.

Introspection endpoint thường yêu cầu xác thực RS/client. Không công khai endpoint này cho caller bên ngoài tùy ý; nếu attacker có thể introspect token hàng loạt, họ có thể dò trạng thái credential hoặc gây tải lên AS.

## 10. Cache introspection response

Mỗi lần gọi introspection cho mỗi API request có thể tạo tải lớn lên AS và tăng latency. RS có thể cache response, nhưng TTL phải được chọn theo mức trễ thu hồi tối đa mà hệ thống chấp nhận.

Ví dụ:

~~~text
Request -> RS
           |
           v
     Introspection cache
       |           |
     HIT          MISS/EXPIRED
       |           |
       v           v
   Use cached    Call AS introspection
   attributes       |
                    v
               Validate response
                    |
                    v
               Cache briefly
~~~

Cache key không nên chứa raw token ở dạng dễ đọc trong key store, log hoặc dashboard. Có thể dùng keyed hash/HMAC của token làm cache key. Cache entry cần gắn với issuer, RS/client context và token type để tránh cùng một chuỗi token bị diễn giải sai giữa các trust domain.

Ví dụ:

~~~text
introspection_cache_key = (
  trusted_issuer,
  resource_server_id,
  token_type,
  HMAC(cache_key_secret, token)
)
~~~

Cache response chỉ trong thời gian ngắn hơn hoặc bằng giới hạn chính sách. Với positive response, thời hạn cache phải không vượt exp còn lại của token và phải tính đến yêu cầu thu hồi. Với negative response, có thể cache ngắn để giảm lặp nhưng không được giữ lâu đến mức token vừa được kích hoạt hợp lệ vẫn bị từ chối kéo dài.

## 11. TTL introspection và độ trễ thu hồi

Khi AS revoke token, response introspection có thể chuyển từ active=true sang active=false. Nếu RS cache positive response, token đã bị revoke vẫn có thể được chấp nhận cho đến khi cache hết hạn hoặc bị invalidated.

Ví dụ:

| TTL positive cache | Hệ quả vận hành |
|---|---|
| 0 giây | Mỗi request phải gọi AS; độ mới cao nhưng tăng latency và phụ thuộc mạng. |
| 5 giây | Thu hồi có thể trễ tối đa xấp xỉ TTL cộng độ trễ truyền/đồng bộ, tùy hệ thống. |
| 60 giây | Giảm tải tốt hơn nhưng cửa sổ token bị revoke vẫn được chấp nhận dài hơn. |
| 10 phút | Có thể không phù hợp với API nhạy cảm cần thu hồi nhanh. |

Đây là ví dụ so sánh, không phải TTL khuyến nghị chung. TTL thực tế cần dựa trên SLA revocation, token lifetime, rủi ro nghiệp vụ và khả năng invalidation chủ động.

Một cách đặt giới hạn:

~~~text
positive_cache_ttl =
  min(configured_max_ttl,
      token_expiry - now,
      revocation_latency_budget)
~~~

Nếu hệ thống yêu cầu thu hồi gần như tức thời, không thể chỉ dựa vào positive introspection cache dài. Cần cache rất ngắn, event-driven invalidation, denylist/token version hoặc một cơ chế trạng thái trực tuyến khác.

## 12. Active=false và negative caching

Response active=false có nghĩa AS không coi token là active theo ngữ cảnh introspection. RS phải từ chối token. Một negative cache ngắn có thể giảm số lần introspection lặp với token không hợp lệ.

Tuy nhiên:

- Không cache active=false quá lâu nếu provider có khả năng kích hoạt lại hoặc token có thể trở nên hợp lệ sau một trạng thái tạm thời.
- Không cache lỗi mạng/timeout như thể đó là active=false.
- Phân biệt response active=false với introspection endpoint không khả dụng.
- Không cho phép lỗi parse response được chuyển thành active=true.
- Không log raw token khi ghi nhận negative result.

Khi AS không truy cập được, RS phải áp dụng policy availability/security rõ ràng. Với API nhạy cảm, thường cần fail closed nếu không thể xác định trạng thái token; một số hệ thống có thể dùng positive cache còn fresh trong thời gian rất ngắn. Không biến timeout thành quyền truy cập.

## 13. Kết hợp JWT local validation và introspection

JWT access token có thể được xác minh cục bộ bằng chữ ký và claim mà không cần gọi AS mỗi request. Điều này giảm latency và tăng khả năng hoạt động khi AS tạm thời không sẵn sàng, nhưng token tự chứa thường vẫn được chấp nhận đến exp nếu RS không có cơ chế kiểm tra trạng thái bổ sung.

Introspection phù hợp khi:

- Access token opaque.
- Cần biết token đã bị revoke/disable.
- Cần áp dụng trạng thái grant hoặc client theo thời gian thực hơn.
- Hệ thống cần kiểm tra token theo policy tập trung.

Có thể kết hợp:

| Cách | Ưu điểm | Giới hạn |
|---|---|---|
| JWT local validation | Nhanh, ít phụ thuộc AS. | Revocation có thể trễ đến exp hoặc cơ chế invalidation khác. |
| Introspection mỗi request | Trạng thái gần thời gian thực. | Tăng tải, latency và phụ thuộc AS. |
| JWT + trạng thái online chọn lọc | Cân bằng hiệu năng và kiểm soát thu hồi. | Cần thiết kế cache/state đồng bộ. |

Không introspect một JWT chỉ để thay thế toàn bộ kiểm tra chữ ký/audience nếu response không cung cấp và RS không kiểm tra đầy đủ các thuộc tính cần thiết. Hãy định nghĩa rõ token profile và nguồn quyết định authorization.

## 14. Cache trong hệ thống nhiều issuer và nhiều tenant

Trong multi-issuer, cache phải phân vùng theo issuer. Cùng kid, client_id, sub hoặc tenant claim có thể xuất hiện ở nhiều issuer với ý nghĩa khác nhau.

Namespace gợi ý:

~~~text
metadata: (environment, issuer, config_version)
jwks:     (environment, issuer, jwks_uri, config_version)
introspect: (environment, issuer, resource_server, token_type, token_fingerprint)
~~~

Không dùng token fingerprint đơn lẻ làm key nếu cache store dùng chung giữa issuer mà không namespace. Không chia sẻ positive introspection response giữa hai RS nếu policy, audience hoặc quyền của chúng khác nhau.

Với shared issuer và nhiều tenant, introspection response có thể chứa tenant context. Cache entry phải gắn với token cụ thể và policy resource server; không dùng response của một tenant để quyết định request tenant khác nếu token/policy không bảo đảm điều đó.

Nếu issuer hoặc tenant bị suspend, cần invalidation metadata/JWKS/introspection theo phạm vi tương ứng. Không xóa cache của issuer chung chỉ vì một tenant bị offboard nếu điều đó làm gián đoạn tenant khác; thay vào đó vô hiệu hóa membership/grant/token theo tenant policy.

## 15. Chống cache stampede và request storm

Khi cache hết hạn, nhiều request đồng thời có thể cùng gọi metadata/JWKS/introspection. Điều này tạo thundering herd, làm AS quá tải đúng lúc cần xử lý key rotation hoặc outage.

Biện pháp:

- Single-flight: chỉ một request refresh cho mỗi cache key; request khác chờ kết quả.
- TTL jitter: phân tán thời điểm hết hạn giữa nhiều instance.
- Exponential backoff có jitter khi upstream lỗi.
- Timeout và connection pool giới hạn.
- Circuit breaker để ngăn retry liên tục khi AS không khỏe.
- Negative cache ngắn cho unknown kid hoặc token inactive theo policy.
- Giới hạn số lần refresh do kid lạ gây ra.
- Prefetch/refresh chủ động trước khi cache hết hạn với issuer quan trọng.
- Giới hạn số issuer và metadata endpoint được phép onboarding.

Không để mỗi token với kid ngẫu nhiên kích hoạt một lần tải JWKS. Không để một tenant có lỗi cấu hình làm tăng tải lên tất cả issuer khác.

## 16. Khi metadata/JWKS/introspection endpoint không khả dụng

Mỗi loại cache cần một outage policy riêng:

| Tình huống | Hướng xử lý |
|---|---|
| Metadata hết hạn, endpoint tạm lỗi | Dùng bản cache đã xác minh trong stale window giới hạn nếu policy cho phép; không tự tìm issuer thay thế. |
| JWKS hết hạn, token dùng key đã cache | Có thể dùng stale key trong giới hạn policy nếu không có incident/compromise signal; ghi nhận trạng thái stale. |
| JWT có kid mới nhưng JWKS không tải được | Không thể xác minh chữ ký; từ chối token thay vì thử key khác. |
| Introspection timeout nhưng positive cache còn fresh | Có thể dùng entry đó trong revocation budget đã phê duyệt. |
| Introspection timeout và cache miss/expired | Không coi token là active; áp dụng fail-closed hoặc quy trình degraded mode được phê duyệt. |
| Introspection trả active=false | Từ chối token và có thể cache negative result ngắn. |
| Issuer bị đánh dấu compromised/suspended | Bỏ qua stale allowance; chặn theo incident policy và invalidate cache liên quan. |

Availability policy phải được ghi thành runbook, có người chịu trách nhiệm và được kiểm thử. Không quyết định fail-open chỉ để giảm lỗi 5xx. Nếu degraded mode được cho phép cho một API ít rủi ro, phải giới hạn endpoint, scope, thời gian và audit.

## 17. Bảo vệ cache và dữ liệu nhạy cảm

Metadata và JWKS thường là dữ liệu public, nhưng tính toàn vẹn và nguồn gốc của chúng vẫn quan trọng. Introspection response có thể chứa subject, scope, client, tenant và trạng thái token; đây là dữ liệu nhạy cảm.

Kiểm soát cần có:

- Cache server chỉ truy cập từ workload được phép.
- Bảo vệ integrity và quyền ghi cache; không cho client bên ngoài ghi metadata/JWKS/introspection entry.
- Dùng TLS giữa RS và AS, cũng như giữa workload và cache khi môi trường yêu cầu.
- Mã hóa dữ liệu nhạy cảm ở trạng thái lưu trữ theo policy.
- Không lưu raw access token trong cache key dễ đọc, log, metric label hoặc trace.
- Không ghi toàn bộ introspection response vào log.
- Giới hạn retention của entry và xóa khi hết TTL.
- Phân quyền đọc/ghi theo issuer hoặc service nếu cache dùng chung.
- Giám sát truy cập bất thường và thay đổi cache không qua refresh hợp lệ.

Cache poisoning có thể khiến RS tin endpoint hoặc key giả. Chỉ chấp nhận dữ liệu lấy từ nguồn đã xác minh, validate cấu trúc trước khi cập nhật và bảo vệ cache khỏi ghi trái phép.

## 18. Quan sát và cảnh báo

Theo dõi cache giúp phát hiện outage, cấu hình sai và dấu hiệu tấn công. Các chỉ số hữu ích:

| Nhóm | Metric/gợi ý | Ý nghĩa |
|---|---|---|
| Metadata | hit ratio, refresh latency, 304 rate, age of last success | Phát hiện metadata stale hoặc discovery outage. |
| JWKS | cache hit, unknown kid count, refresh count, key count, age | Phát hiện rotation, kid flood hoặc issuer bất thường. |
| Introspection | request rate, latency, active/inactive ratio, timeout/error rate | Đo tải AS và trạng thái token. |
| Revocation | thời gian từ revoke đến RS deny | Đo SLA thu hồi thực tế. |
| Outage | stale usage, circuit breaker state, fail-closed count | Biết hệ thống đang chạy degraded mode. |
| Multi-issuer | metric theo issuer/tenant đã chuẩn hóa | Phát hiện một issuer/tenant gây lỗi lan rộng. |

Không đưa raw token, subject đầy đủ hoặc tenant nhạy cảm vào metric label. Dùng issuer ID nội bộ hoặc nhãn đã được kiểm soát để tránh cardinality cao và rò rỉ dữ liệu.

Cảnh báo khi:

- JWKS refresh thất bại kéo dài hoặc unknown kid tăng đột biến.
- Metadata issuer thay đổi endpoint ngoài lịch bảo trì.
- Introspection timeout vượt ngưỡng.
- Tỷ lệ active=false tăng bất thường.
- Revocation latency vượt SLA.
- Cache stale vượt thời gian cho phép.
- Có nhiều request discovery/refresh từ một nguồn không bình thường.

## 19. Ví dụ chính sách cache tham khảo

Bảng sau là ví dụ để thảo luận thiết kế, không phải giá trị chuẩn bắt buộc:

| Cache | Freshness mục tiêu | Revalidation/invalidation | Giới hạn bảo mật |
|---|---|---|---|
| OIDC/AS metadata | Vài phút đến hàng giờ tùy provider và yêu cầu thay đổi endpoint. | ETag/Last-Modified; refresh khi hết fresh. | Issuer equality, allowlist endpoint, stale window có giới hạn. |
| JWKS | Theo Cache-Control của issuer và rotation policy. | Refresh khi hết fresh hoặc unknown kid; single-flight. | Namespace theo issuer, emergency invalidation khi key compromise. |
| Introspection active=true | Ngắn theo revocation latency budget. | Hết TTL, revoke event hoặc token state change. | TTL không vượt exp còn lại; cache key có issuer/RS/token fingerprint. |
| Introspection active=false | Ngắn để giảm lặp. | Hết TTL hoặc policy state update. | Không cache timeout thành inactive; không cache dài gây false deny. |

Hãy đo tải thực tế và revocation SLA để chọn TTL. Không copy TTL từ một môi trường development sang production mà không đánh giá tác động.

## 20. Runbook xử lý sự cố

### JWKS refresh thất bại

1. Xác định issuer/JWKS URI nội bộ đang lỗi.
2. Kiểm tra DNS, TLS certificate, network egress và trạng thái provider.
3. Kiểm tra cache age, ETag và lần refresh thành công cuối cùng.
4. Xác định token dùng key đã biết hay kid mới.
5. Áp dụng stale policy đã phê duyệt; kid mới không xác minh được thì từ chối.
6. Kiểm tra có tín hiệu key compromise hoặc issuer suspension không.
7. Khi provider phục hồi, refresh một lần có kiểm soát và xác minh key set.
8. Ghi incident và đo thời gian ảnh hưởng.

### Unknown kid tăng đột biến

1. Kiểm tra issuer và tỷ lệ kid lạ theo nguồn request.
2. Xác định có rotation đã được thông báo hay không.
3. Chặn refresh storm bằng single-flight, cooldown và rate limit.
4. Không thử mọi key hoặc tải JWKS từ URL do token cung cấp.
5. Nếu key mới hợp lệ, cập nhật JWKS từ issuer đã tin cậy.
6. Nếu là token giả/flood, từ chối và áp dụng abuse controls.

### Token đã revoke nhưng vẫn được chấp nhận

1. Đo thời gian từ sự kiện revoke đến request cuối cùng được chấp nhận.
2. Kiểm tra positive introspection TTL, cache key và invalidation event.
3. Xác minh RS có dùng cache entry của issuer/resource khác không.
4. Invalidate entry liên quan nếu có thể xác định token fingerprint.
5. Giảm TTL hoặc bật online status check theo revocation SLA.
6. Kiểm tra token JWT local validation có bỏ qua trạng thái thu hồi không.
7. Ghi nhận root cause và cập nhật policy/cache test.

## 21. Lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Cache metadata không gắn issuer | Dùng nhầm endpoint giữa các trust domain. | Namespace theo issuer và môi trường. |
| Tin metadata từ issuer chưa xác minh | SSRF hoặc endpoint/khóa do attacker kiểm soát. | Allowlist issuer, HTTPS và issuer equality. |
| Cache JWKS chỉ theo kid | Dùng nhầm key giữa hai issuer. | Cache key gồm issuer, JWKS URI và kid. |
| TTL JWKS quá dài | Không nhận key mới hoặc tiếp tục tin key bị gỡ. | Tôn trọng HTTP freshness, giới hạn TTL và có emergency invalidation. |
| Xóa key cũ ngay khi publish key mới | Token hợp lệ ký bằng key cũ bị từ chối. | Overlap theo token lifetime và clock skew. |
| Unknown kid luôn gọi JWKS | Request storm hoặc DoS lên AS. | Single-flight, cooldown, rate limit và negative cache ngắn. |
| Ghi đè JWKS tốt bằng response lỗi | Mọi JWT có thể bị từ chối hoặc xác minh sai. | Validate response trước khi atomic replace. |
| Cache introspection positive quá lâu | Token đã revoke vẫn được chấp nhận. | TTL theo revocation budget và exp còn lại. |
| Cache timeout như active=false | Tạo false deny và che giấu outage. | Tách trạng thái inactive khỏi lỗi mạng. |
| Cache introspection chỉ theo raw token | Rò rỉ credential và nhầm context. | Dùng HMAC fingerprint cùng issuer/RS/token type. |
| Chia sẻ cache giữa issuer/tenant | Lẫn token state, scope hoặc membership. | Namespace và policy isolation. |
| Fail open khi AS lỗi | Token không xác minh được vẫn có thể truy cập. | Fail closed hoặc degraded mode giới hạn, có phê duyệt. |
| Không đo revocation latency | Không biết TTL thực tế vi phạm SLA hay không. | Đo từ revoke event đến lần RS từ chối. |
| Log token/introspection body | Lộ credential và dữ liệu danh tính. | Redact và giới hạn audit fields. |

## 22. Checklist vận hành

Trước khi đưa cache vào production, xác nhận:

- Issuer được allowlist và metadata issuer được xác minh chính xác.
- Metadata/JWKS chỉ lấy từ endpoint gắn với issuer tin cậy.
- HTTP Cache-Control, ETag, Last-Modified và 304 được xử lý đúng.
- TTL có giới hạn; stale policy được tài liệu hóa.
- JWKS cache được namespace theo issuer/JWKS URI/môi trường.
- Key rotation có overlap; emergency key removal có đường invalidation riêng.
- Unknown kid không tạo fetch storm; có single-flight và cooldown.
- JWKS response được validate trước khi thay cache.
- Introspection endpoint được xác thực và gọi qua TLS.
- Introspection cache key không làm lộ raw token và có issuer/RS context.
- Positive TTL không vượt exp còn lại hoặc revocation latency budget.
- Negative response được phân biệt với timeout/outage.
- Cache invalidation có cách xử lý khi token/grant bị revoke hoặc tenant bị offboard.
- Multi-issuer cache không chia sẻ nhầm metadata, key hoặc token state.
- Fail-open/fail-closed được quyết định theo API risk và runbook.
- Có metric về hit ratio, cache age, refresh failure, unknown kid và revocation latency.
- Có cảnh báo, incident owner và quy trình khôi phục.
- Log/trace/metric không chứa token hoặc secret.
- Đã kiểm thử rotation, unknown kid flood, issuer outage, stale cache và token revocation.

## 23. Nguyên tắc cần ghi nhớ

1. Metadata mô tả issuer và endpoint; JWKS cung cấp public key; introspection cung cấp trạng thái token. Ba loại dữ liệu cần TTL và policy riêng.
2. Chỉ cache metadata/JWKS lấy từ issuer đã được tin cậy và đã xác minh issuer equality.
3. Dùng HTTP freshness và validators như Cache-Control, ETag, Last-Modified và 304 để giảm tải mà vẫn revalidate.
4. JWKS cache phải được namespace theo issuer; kid không duy nhất toàn cục.
5. Key rotation cần publish key mới trước khi ký và giữ overlap đủ lâu; key compromise cần emergency invalidation.
6. Unknown kid phải kích hoạt refresh có kiểm soát, không tạo một request JWKS cho mỗi token lạ.
7. Positive introspection cache làm tăng độ trễ thu hồi; TTL phải theo revocation SLA và exp còn lại.
8. Timeout không đồng nghĩa active=false và cũng không được coi là active=true.
9. Cache key introspection nên dùng token fingerprint bảo vệ bằng HMAC và gắn issuer/RS/token type.
10. Stale cache chỉ được dùng trong giới hạn policy; compromise hoặc issuer suspension phải vô hiệu hóa stale allowance.

Cache giúp OAuth/OIDC hoạt động nhanh và ổn định khi số lượng request tăng, nhưng cache cũng là một phần của trust boundary. Metadata phải đến từ issuer đã xác minh, JWKS phải theo dõi đúng vòng đời khóa, còn introspection cache phải phản ánh SLA thu hồi token. Hãy thiết kế freshness, invalidation, outage behavior và quan sát vận hành ngay từ đầu để hiệu năng không làm suy yếu quyết định xác minh và authorization.
