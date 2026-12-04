# Không lấy jku, x5u hoặc URL khóa tùy ý từ token

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, JSON Web Token (JWT) thường được ký bằng khóa riêng của issuer và được xác minh bằng khóa công khai. Với JWT ký bất đối xứng, resource server có thể lấy public key từ một JSON Web Key Set (JWKS) do authorization server hoặc OpenID Provider công bố. Việc chọn đúng khóa là một phần của chuỗi tin cậy.

Các trường trong JOSE header như **jku**, **x5u**, **jwk**, **x5c** và **kid** nằm trong token do bên gửi cung cấp. Trước khi chữ ký được xác minh, không trường nào trong header được xem là nguồn tin cậy để quyết định tải khóa từ đâu. Đặc biệt, resource server tuyệt đối không nên tải khóa từ URL tùy ý được chỉ định bởi jku hoặc x5u trong token. Làm vậy có thể biến bước xác minh chữ ký thành một điểm SSRF, đọc tài nguyên nội bộ hoặc chấp nhận khóa do kẻ tấn công kiểm soát.

Nguyên tắc an toàn là thiết lập trust từ cấu hình issuer đáng tin cậy hoặc metadata được lấy từ issuer đã được tin cậy; sau đó chỉ tải JWKS từ endpoint đã được xác định theo cấu hình đó. Token có thể cung cấp kid để chọn một khóa trong JWKS tin cậy, nhưng không được tự quyết định URL của JWKS.

OAuth 2.0 là framework ủy quyền; OpenID Connect bổ sung xác thực danh tính. JWT là định dạng token/claim thường gặp trong các hệ thống này, còn JWKS là định dạng công bố tập khóa. Bài học áp dụng cho resource server, API gateway, web backend, mobile backend và dịch vụ nói chung; không phụ thuộc Java, Spring hay Spring Security.

## 1. Vì sao JWT cần khóa xác minh?

JWT có thể được ký bằng JSON Web Signature (JWS). Khi dùng chữ ký bất đối xứng, issuer ký bằng private key và resource server xác minh bằng public key tương ứng. Resource server cần biết public key nào thuộc issuer nào và khóa đó được phép dùng cho thuật toán nào.

Một JWT JWS compact thường có ba phần Base64URL:

~~~text
BASE64URL(protected-header).
BASE64URL(payload).
BASE64URL(signature)
~~~

Protected header có thể chứa các trường như:

~~~json
{
  "alg": "RS256",
  "kid": "signing-key-2026-01",
  "typ": "at+jwt"
}
~~~

Payload chứa claims; signature bảo vệ tính toàn vẹn của header và payload theo thuật toán đã chọn. Tuy nhiên, trước khi xác minh chữ ký, cả header lẫn payload đều là dữ liệu chưa được tin cậy. Kẻ tấn công có thể tạo token giả với bất kỳ giá trị jku, x5u, kid, iss hoặc aud nào.

Vì vậy, không được đọc header rồi lập tức gọi URL trong đó để lấy public key. Resource server phải có nguồn tin cậy độc lập để xác định issuer và bộ khóa hợp lệ.

## 2. Các trường khóa trong JOSE header

Một số trường JOSE có thể liên quan đến khóa:

| Trường | Ý nghĩa | Cách xử lý an toàn |
|---|---|---|
| kid | Key ID để nhận diện khóa trong một tập khóa | Chỉ dùng làm khóa tra cứu trong JWKS đã tin cậy của issuer tương ứng |
| jku | URL trỏ đến JWK Set | Không tải URL do token cung cấp |
| x5u | URL trỏ đến chứng thư X.509 hoặc chuỗi chứng thư | Không tải URL do token cung cấp |
| jwk | JWK nhúng trực tiếp trong header | Không dùng làm trust anchor để xác minh token tùy ý |
| x5c | Chuỗi chứng thư X.509 nhúng trong header | Không tin chỉ vì chứng thư xuất hiện trong token; cần quy trình xác minh chain và trust riêng |
| alg | Thuật toán JWS được khai báo | Chỉ chấp nhận thuật toán nằm trong allow-list cấu hình sẵn |
| crit | Các extension header bắt buộc phải hiểu | Từ chối nếu có critical parameter không được hỗ trợ |

Header là một phần của thông điệp do người gửi kiểm soát. Việc một trường có tên chuẩn hoặc có vẻ hợp lệ không làm nó trở thành nguồn tin cậy.

## 3. Rủi ro khi tải khóa từ jku hoặc x5u

Giả sử resource server nhận một JWT có header:

~~~json
{
  "alg": "RS256",
  "kid": "attacker-key",
  "jku": "https://attacker.example/keys.json"
}
~~~

Nếu resource server tải JWKS từ URL này rồi dùng khóa do kẻ tấn công cung cấp để xác minh chữ ký, kẻ tấn công có thể tự tạo token và ký bằng private key của họ. Resource server đã vô tình để token tự chọn nguồn xác minh token.

Rủi ro không chỉ là chấp nhận chữ ký giả. Nếu URL được gọi bởi server nội bộ, attacker có thể thử yêu cầu đến:

- Địa chỉ loopback hoặc private network.
- Metadata endpoint của nền tảng cloud.
- Dịch vụ quản trị chỉ truy cập được từ mạng nội bộ.
- Endpoint nội bộ có thể trả dữ liệu nhạy cảm.
- Hostname được cấu hình để đổi DNS sang địa chỉ nội bộ sau khi kiểm tra.

Đây là nhóm rủi ro Server-Side Request Forgery (SSRF). Ngay cả khi server không trả nội dung phản hồi cho attacker, việc tạo request đến một dịch vụ nội bộ vẫn có thể gây tác động hoặc rò rỉ qua side channel.

x5u có rủi ro tương tự: nếu server tải chứng thư từ URL tùy ý, token có thể điều khiển server tạo outbound request đến đích do attacker chọn.

## 4. Quy tắc cốt lõi: trust issuer trước, lấy JWKS sau

Resource server cần biết trước issuer nào được tin cậy. Nguồn trust có thể là cấu hình triển khai, registry của tenant hoặc một quy trình onboarding issuer có kiểm soát. Khi đã có issuer tin cậy, resource server lấy metadata từ endpoint được cấu hình cho issuer đó và đọc jwks_uri từ metadata đã xác minh nguồn gốc.

Quy trình khái quát:

1. Quản trị viên hoặc hệ thống onboarding xác định issuer được phép.
2. Resource server lưu chính xác issuer identifier và trust policy.
3. Resource server lấy metadata của issuer qua HTTPS từ nguồn đã cấu hình.
4. Resource server xác minh issuer trong metadata khớp chính xác issuer mong đợi.
5. Resource server lấy jwks_uri từ metadata tin cậy.
6. Resource server tải JWKS từ jwks_uri theo network policy.
7. Resource server chọn khóa phù hợp từ JWKS và xác minh chữ ký JWT.
8. Sau chữ ký, resource server kiểm tra issuer, audience, thời hạn và claims theo token profile.

~~~mermaid
flowchart TD
    A[Issuer được cấu hình và tin cậy] --> B[Lấy metadata qua HTTPS]
    B --> C{Metadata issuer khớp cấu hình?}
    C -- Không --> X[Từ chối cấu hình / token]
    C -- Có --> D[Đọc jwks_uri từ metadata tin cậy]
    D --> E[Tải JWKS theo network policy]
    E --> F[Chọn key phù hợp trong JWKS]
    F --> G[Xác minh chữ ký JWT]
    G --> H{Chữ ký hợp lệ?}
    H -- Không --> X
    H -- Có --> I[Kiểm tra iss, aud, exp, nbf, scope và profile]
    I --> J[Chấp nhận hoặc từ chối request]
~~~

Điểm quan trọng: URL JWKS được lấy từ metadata của issuer đã được tin cậy, không lấy từ jku/x5u trong JWT. Nếu hệ thống cấu hình jwks_uri tĩnh, endpoint đó cũng phải đến từ cấu hình triển khai đáng tin cậy.

## 5. Không dùng iss chưa xác minh để tự động khám phá issuer

Một lỗi phổ biến là giải mã JWT, đọc claim iss rồi tự động truy cập metadata của URL đó để tìm JWKS. Nhưng iss nằm trong payload chưa được xác minh. Attacker có thể đặt iss thành domain của họ hoặc URL nội bộ.

Không thực hiện quy trình:

~~~text
decode untrusted JWT
read iss
fetch discovery document from iss
fetch jwks_uri
trust returned key
verify JWT
~~~

Đây là vòng tin cậy sai: server dùng dữ liệu chưa xác minh để quyết định nguồn khóa cần xác minh chính dữ liệu đó.

Thay vào đó, ứng dụng cần biết issuer dự kiến từ cấu hình hoặc ngữ cảnh đã được xác thực trước. Với hệ thống multi-issuer, ánh xạ tenant/client/route sang issuer allow-list bằng dữ liệu tin cậy. Sau khi chọn issuer từ allow-list, mới lấy metadata và JWKS tương ứng. Cuối cùng, claim iss trong token phải khớp chính xác issuer đã chọn.

Không cho phép người gọi API gửi một URL issuer tùy ý rồi yêu cầu resource server tự khám phá và tin issuer đó, trừ khi có quy trình federation/onboarding độc lập và được kiểm soát chặt.

## 6. JWKS là gì và cần tin cậy thế nào?

JWKS là JSON Web Key Set, một tập các JWK công bố khóa công khai. Một JWKS có thể chứa nhiều khóa để hỗ trợ nhiều thuật toán, nhiều client hoặc quá trình rotation.

Ví dụ JWKS minh họa:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "signing-key-2026-01",
      "alg": "RS256",
      "n": "BASE64URL_MODULUS",
      "e": "AQAB"
    }
  ]
}
~~~

Với khóa RSA công khai, n và e biểu diễn modulus và public exponent. Với EC, JWK có thể chứa crv, x và y. JWKS là dữ liệu công khai, nhưng endpoint cung cấp JWKS vẫn phải được xác định từ nguồn issuer tin cậy.

Không phải mọi khóa trong JWKS đều tự động phù hợp cho mọi token. Resource server cần lọc theo loại khóa, mục đích sử dụng, thuật toán và policy. Ví dụ, một khóa dùng cho encryption không nên được dùng để xác minh chữ ký; một khóa EC với curve không được hỗ trợ phải bị từ chối.

## 7. Dùng kid đúng cách

kid là gợi ý chọn khóa trong tập khóa. Nó không phải URL, không phải bằng chứng khóa đáng tin cậy và không được dùng làm đường dẫn file hoặc tham số truy vấn tùy ý.

Quy trình an toàn:

1. Xác định issuer dự kiến từ cấu hình tin cậy.
2. Lấy JWKS đã gắn với issuer đó.
3. Tìm các JWK có kid phù hợp.
4. Kiểm tra kty, use, key_ops, alg và các thuộc tính khóa cần thiết.
5. Nếu không có khóa phù hợp hoặc có nhiều khóa mơ hồ, từ chối hoặc refresh JWKS theo policy.
6. Xác minh chữ ký bằng khóa đã chọn.
7. Kiểm tra claims sau khi chữ ký hợp lệ.

Không nối kid vào URL, tên file, câu truy vấn cơ sở dữ liệu hoặc đường dẫn hệ thống mà không có kiểm soát. Không giả định kid là duy nhất trên toàn hệ sinh thái; kid chỉ có ý nghĩa trong phạm vi tập khóa của issuer và context phù hợp.

Nếu hai khóa trong cùng JWKS có cùng kid và cùng điều kiện khớp, không chọn ngẫu nhiên. Cần xử lý mơ hồ bằng cách từ chối token và ghi nhận sự kiện cấu hình bất thường.

## 8. Kiểm tra thuộc tính JWK trước khi dùng

Resource server cần xác minh khóa phù hợp với mục đích và thuật toán đã cấu hình. Các thuộc tính thường gặp:

- kty: loại khóa như RSA hoặc EC.
- use: mục đích như sig hoặc enc, nếu có.
- key_ops: thao tác được phép như verify, nếu có.
- alg: thuật toán gắn với khóa, nếu issuer công bố.
- kid: định danh khóa trong JWKS.
- crv: đường cong elliptic với khóa EC.
- n và e: tham số public key RSA.
- x và y: tọa độ public key EC.

Không nên chỉ kiểm tra kid rồi đưa mọi khóa vào thư viện xác minh. Một JWK có thể không phù hợp với thuật toán, mục đích hoặc loại token đang xử lý.

Resource server cũng cần cấu hình allow-list thuật toán độc lập. Không để token quyết định thuật toán được chấp nhận chỉ bằng trường alg. Ví dụ, nếu hệ thống chỉ cho phép RS256, token khai báo HS256 hoặc none phải bị từ chối; không thử tự động nhiều thuật toán cho đến khi một thuật toán xác minh thành công.

## 9. Không dùng x5c như trust anchor tùy ý

x5c có thể chứa chuỗi chứng thư X.509 trong JOSE header. Tuy nhiên, chứng thư nhúng trong token do người gửi cung cấp. Chỉ có chứng thư không đồng nghĩa chứng thư đó thuộc issuer được tin cậy.

Nếu một profile yêu cầu xử lý x5c, cần xác minh đầy đủ:

- Certificate chain dẫn đến trust anchor được cấu hình.
- Chứng thư còn hiệu lực theo thời gian.
- Key usage và extended key usage phù hợp.
- Subject, SAN hoặc thuộc tính định danh khớp policy issuer.
- Thuật toán và kích thước khóa được phép.
- Trạng thái thu hồi được kiểm tra theo yêu cầu vận hành.
- Public key trong certificate phù hợp với thuật toán JWS.

Không chấp nhận certificate chỉ vì nó nằm trong x5c hoặc vì chữ ký JWT xác minh được bằng public key trong certificate đó. Nếu hệ thống dựa trên JWKS của issuer, nên dùng JWKS làm nguồn khóa chính theo trust configuration.

## 10. Phòng chống SSRF khi tải metadata và JWKS

Ngay cả khi không lấy jku/x5u từ token, endpoint metadata hoặc jwks_uri cũng cần được bảo vệ. Cấu hình issuer sai hoặc metadata bị xâm nhập có thể khiến server tải tài nguyên không mong muốn.

Các biện pháp network-level:

- Chỉ cho phép egress đến host/port cần thiết của issuer đã được cấu hình.
- Bắt buộc HTTPS và xác minh chứng thư TLS.
- Hạn chế hoặc tắt redirect; nếu cho phép, kiểm tra từng đích redirect theo allow-list.
- Chặn loopback, link-local, private IP và địa chỉ metadata nội bộ trừ khi kiến trúc có chủ đích cho phép.
- Xử lý DNS resolution và chống DNS rebinding; kiểm tra địa chỉ đích sau phân giải theo policy.
- Đặt timeout kết nối và timeout đọc ngắn, có giới hạn.
- Giới hạn kích thước response, số lượng JWK và độ sâu JSON.
- Không tải file scheme hoặc protocol khác HTTP/HTTPS.
- Tách network identity của key-fetcher khỏi các dịch vụ nội bộ nhạy cảm khi có thể.

Không chỉ kiểm tra hostname bằng chuỗi rồi tin rằng request an toàn. DNS có thể trả nhiều địa chỉ hoặc thay đổi theo thời gian. Network egress control là lớp phòng vệ quan trọng vì parser và URL validation có thể có lỗi.

## 11. Redirect, DNS và phản hồi JWKS không đáng tin

Khi fetch JWKS, resource server phải coi response là dữ liệu bên ngoài. Endpoint được tin cậy không có nghĩa mọi phản hồi luôn hợp lệ hoặc an toàn.

Kiểm soát response:

- Chỉ chấp nhận status code và content type theo hợp đồng.
- Giới hạn kích thước body và thời gian xử lý.
- Từ chối JSON sai cấu trúc hoặc tập keys quá lớn.
- Không theo redirect sang host khác nếu chưa được policy cho phép.
- Không để response JWKS chứa khóa private hoặc dữ liệu ngoài mong đợi đi vào log.
- Xử lý duplicate kid hoặc JWK không hợp lệ một cách fail-closed.
- Cache theo issuer và JWKS endpoint, không dùng chung một cache key toàn cục thiếu issuer context.

Nếu DNS của hostname tin cậy bị chiếm quyền hoặc bị rebinding, attacker có thể hướng fetcher đến IP nội bộ. Vì vậy, cần kết hợp DNS policy, egress firewall, TLS verification và redirect controls.

## 12. Key rotation và unknown kid

Issuer thường xoay signing key định kỳ hoặc khi nghi ngờ khóa cũ bị lộ. JWKS có thể đồng thời công bố khóa cũ và khóa mới trong giai đoạn chuyển tiếp. Resource server cần cập nhật khóa mà không làm gián đoạn xác minh.

Một quy trình điển hình:

1. Resource server cache JWKS theo issuer với TTL phù hợp.
2. Token có kid đã biết: dùng khóa cache phù hợp để xác minh.
3. Token có kid chưa biết: thực hiện tối đa một lần refresh JWKS có kiểm soát cho issuer đó.
4. Nếu JWKS mới có khóa phù hợp: xác minh lại token.
5. Nếu vẫn không có khóa hoặc chữ ký sai: từ chối token.
6. Áp dụng rate limit/single-flight để nhiều request cùng kid lạ không kích hoạt hàng loạt outbound fetch.

Không fetch JWKS mới cho mỗi token có kid lạ. Attacker có thể gửi nhiều JWT với kid ngẫu nhiên để tạo request outbound liên tục, gây DoS hoặc SSRF amplification. Có thể dùng cooldown cho refresh thất bại và giới hạn số lần refresh theo issuer.

## 13. Cache JWKS an toàn

JWKS có thể được cache để giảm độ trễ và tránh phụ thuộc mạng ở mỗi request. Cache cần gắn với issuer và endpoint tin cậy, tôn trọng cache headers phù hợp nhưng không bỏ qua policy tối đa của hệ thống.

Các điểm cần cân nhắc:

- TTL đủ ngắn để nhận biết rotation nhưng không gây fetch quá thường xuyên.
- Cache riêng cho từng issuer và client/tenant context khi cần.
- Hạn chế stale key khi có sự kiện compromise.
- Dùng single-flight khi nhiều request cần refresh cùng lúc.
- Có giới hạn số issuer và số JWKS entry được cache.
- Không cache kết quả lỗi vô thời hạn.
- Có metric cho cache hit/miss, refresh failure, unknown kid và key rotation.
- Không log private material hoặc toàn bộ response nhạy cảm.

Nếu issuer thông báo key bị compromise, cần cơ chế purge cache hoặc cập nhật trust state khẩn cấp. TTL bình thường có thể quá dài cho sự cố. Resource server cần có quy trình vận hành để vô hiệu hóa khóa bị xâm phạm.

## 14. Tránh key confusion và algorithm confusion

Một số lỗi xuất hiện khi resource server chọn khóa hoặc thuật toán dựa trên token mà không ràng buộc với cấu hình.

Ví dụ rủi ro:

- Dùng public key RSA như HMAC secret do chấp nhận thuật toán không đúng.
- Dùng khóa encryption để xác minh chữ ký.
- Chấp nhận alg=none.
- Cho token tự chọn thuật toán ngoài allow-list.
- Dùng cùng kid từ issuer A để tra khóa của issuer B.
- Chọn khóa đầu tiên trong JWKS mà không kiểm tra thuộc tính.
- Chấp nhận JWK nhúng trong token thay vì khóa issuer đã tin cậy.

Cách phòng vệ:

- Allow-list thuật toán theo issuer và token profile.
- Ràng buộc key type với thuật toán.
- Kiểm tra use/key_ops/alg khi có.
- Gắn cache và key selection với issuer cụ thể.
- Không dùng token-provided URL hoặc key material làm nguồn trust.
- Từ chối khi có nhiều khóa khớp mơ hồ.
- Dùng thư viện JWT/JWS đã được kiểm chứng và cấu hình đúng.

## 15. Xác minh chữ ký chưa đủ: kiểm tra claims và token profile

Sau khi chữ ký hợp lệ, resource server vẫn phải kiểm tra các claim bảo mật. Tối thiểu cần xác minh:

- iss: khớp chính xác issuer đã chọn.
- aud: chứa resource server hoặc audience được chấp nhận.
- exp: chưa hết hạn.
- nbf: token chưa có hiệu lực trước thời điểm cho phép.
- iat: hợp lý theo policy và clock skew.
- scope hoặc claim quyền: đủ cho endpoint.
- typ/token profile: phù hợp access token nếu issuer/profile quy định.
- azp/client_id hoặc actor claims: kiểm tra khi policy yêu cầu.

Không dùng ID token thay access token. ID token dành cho OIDC client; access token dành cho resource server. Nếu token có typ hoặc profile theo RFC 9068, resource server cần tuân thủ các quy tắc tương ứng.

Không chấp nhận token chỉ vì chữ ký xác minh được bằng một khóa nằm trong JWKS. Token còn phải thuộc issuer, audience, loại token và phạm vi quyền đúng.

## 16. Multi-issuer và tenant isolation

Một API có thể tin cậy nhiều issuer, ví dụ nhiều tổ chức hoặc nhiều identity provider. Trong trường hợp này, việc chọn issuer phải được thực hiện từ context đáng tin cậy, chẳng hạn tenant đã được định tuyến bằng cấu hình hoặc client registration đã xác thực.

Không chọn issuer chỉ bằng claim iss chưa xác minh rồi tự fetch metadata. Cũng không dùng chung một JWKS cache mà bỏ qua issuer context.

Mỗi issuer cần có:

- Issuer identifier chính xác.
- Metadata/discovery endpoint đã cấu hình.
- JWKS URI được lấy từ metadata tin cậy hoặc cấu hình tĩnh.
- Allow-list thuật toán.
- Cache và trạng thái key rotation riêng.
- Audience và token profile được chấp nhận.
- Policy tenant/resource tương ứng.

Sau khi xác minh chữ ký, claim iss phải khớp chính xác issuer đã chọn. Resource server tiếp tục kiểm tra tenant và quyền trên tài nguyên; issuer hợp lệ không tự động cấp quyền truy cập mọi tenant.

## 17. Logging, giám sát và phản ứng khi có khóa bất thường

Các sự kiện nên được giám sát:

- kid không nhận diện lặp lại.
- JWKS refresh thất bại hoặc tăng đột biến.
- Issuer hoặc audience không khớp.
- Token khai báo jku/x5u bất thường.
- JWK có kty/use/alg không phù hợp.
- Duplicate kid trong JWKS.
- Redirect hoặc DNS resolution đến địa chỉ bị policy chặn.
- Lỗi chữ ký tăng đột biến sau key rotation.
- Nhiều request token sai từ cùng client hoặc nguồn mạng.

Log cần đủ thông tin để điều tra nhưng không lưu token đầy đủ, private key, client secret hoặc credential. Có thể ghi issuer alias, kid, reason code, request ID, endpoint fetch và trạng thái policy; cân nhắc bảo vệ dữ liệu tenant và IP theo yêu cầu riêng tư.

Khi phát hiện signing key bị compromise, cần phối hợp issuer và resource server: ngừng tin khóa, purge JWKS cache, xác minh key rotation, thu hồi grant/token liên quan nếu có thể, rà soát request đã được chấp nhận và triển khai key mới theo quy trình khẩn cấp.

## 18. Ví dụ tổng hợp: token giả mang jku trỏ đến máy chủ attacker

Một API nhận JWT có chữ ký nhưng JOSE header chứa jku trỏ đến máy chủ ngoài do attacker kiểm soát. Nếu API tải JWKS từ jku, attacker có thể trả về public key của họ rồi ký token bằng private key tương ứng. API có thể chấp nhận token giả.

Cách xử lý đúng:

1. API xác định issuer dự kiến từ cấu hình tin cậy.
2. API tải JWKS từ jwks_uri đã lấy qua metadata của issuer đó.
3. API bỏ qua jku và x5u trong token khi chọn nguồn khóa.
4. API dùng kid chỉ để tìm khóa trong JWKS tin cậy.
5. API kiểm tra key type, use, key_ops, alg và allow-list thuật toán.
6. API xác minh chữ ký.
7. API kiểm tra iss, aud, exp, nbf, scope và token profile.
8. API từ chối token nếu bất kỳ điều kiện nào không đạt.

Nếu token chứa kid lạ, API có thể refresh JWKS một lần theo rate limit. Nếu khóa vẫn không tồn tại, API từ chối; không chuyển sang tải URL từ header.

## 19. Checklist triển khai JWT/JWKS an toàn

Trước khi bật xác minh JWT trong production, hãy xác nhận:

- [ ] Issuer được cấu hình hoặc onboarding qua quy trình tin cậy độc lập.
- [ ] Không dùng iss chưa xác minh trong token để tự động khám phá metadata.
- [ ] Không fetch jku hoặc x5u do token cung cấp.
- [ ] Không dùng jwk nhúng trong token làm nguồn khóa tin cậy.
- [ ] Không tin x5c chỉ vì certificate nằm trong header; xác minh chain và trust policy nếu profile yêu cầu.
- [ ] jwks_uri đến từ metadata của issuer đã tin cậy hoặc cấu hình tĩnh.
- [ ] Metadata issuer khớp chính xác issuer mong đợi.
- [ ] JWKS fetch dùng HTTPS, TLS verification, redirect policy, timeout và response-size limit.
- [ ] Egress/DNS policy ngăn SSRF đến loopback, private, link-local và metadata endpoint ngoài ý muốn.
- [ ] kid chỉ dùng để chọn khóa trong JWKS tin cậy của đúng issuer.
- [ ] JWK được kiểm tra kty, use, key_ops, alg và tham số khóa.
- [ ] Thuật toán chữ ký được allow-list; không chấp nhận none hoặc algorithm confusion.
- [ ] Unknown kid chỉ kích hoạt refresh có giới hạn, cooldown và single-flight.
- [ ] JWKS cache phân vùng theo issuer và có quy trình purge khi compromise.
- [ ] Multi-issuer có mapping tin cậy, audience và key cache riêng.
- [ ] Sau chữ ký, kiểm tra iss, aud, exp, nbf, iat, scope và token profile.
- [ ] Log không chứa token, secret hoặc private key; có metric cho key fetch và rotation.
- [ ] Có kiểm thử jku/x5u tới URL ngoài, private IP, redirect, DNS rebinding, kid lạ, duplicate kid và key rotation.

## 20. Những điểm cần ghi nhớ

- JOSE header và payload của JWT là dữ liệu chưa tin cậy cho đến khi chữ ký được xác minh.
- jku và x5u không được dùng để quyết định tải khóa từ URL do token cung cấp.
- iss chưa xác minh cũng không được dùng để tự động khám phá issuer hoặc JWKS.
- Trust phải bắt đầu từ issuer được cấu hình/onboard tin cậy; jwks_uri đến từ metadata tin cậy hoặc cấu hình tĩnh.
- kid chỉ là gợi ý chọn khóa trong JWKS của đúng issuer, không phải URL hay trust anchor.
- JWK cần được kiểm tra loại khóa, mục đích, thao tác và thuật toán.
- x5c không tự tạo trust; certificate chain phải được xác minh theo trust policy nếu sử dụng.
- JWKS fetch vẫn cần HTTPS, egress allow-list, redirect/DNS controls, timeout và response-size limit để chống SSRF.
- Unknown kid cần refresh có giới hạn; không fetch cho mọi token lạ.
- Chữ ký hợp lệ chưa đủ; vẫn phải kiểm tra issuer, audience, thời hạn, token profile, scope và quyền tài nguyên.

Khi xác minh JWT, hãy giữ nguồn khóa nằm ngoài quyền kiểm soát của token đang được xác minh. Token chỉ có thể gợi ý kid để chọn một khóa trong JWKS đã tin cậy; nó không được quyền ra lệnh cho resource server truy cập URL nào. Ranh giới này ngăn một JWT giả biến bộ xác minh thành công cụ SSRF hoặc khiến hệ thống tin khóa do attacker tự cung cấp.

