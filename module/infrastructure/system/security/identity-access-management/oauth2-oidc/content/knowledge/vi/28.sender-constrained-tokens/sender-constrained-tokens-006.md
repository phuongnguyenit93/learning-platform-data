# DPoP nonce khi server yêu cầu

## Mục tiêu bài học

Sau bài học, người học có thể giải thích vì sao Authorization Server (AS) hoặc Resource Server (RS) yêu cầu DPoP nonce; nhận biết phản hồi `use_dpop_nonce` và header `DPoP-Nonce`; tạo DPoP proof mới có claim `nonce`; cập nhật nonce theo đúng máy chủ; xử lý challenge tại token endpoint và protected resource; đồng thời phân biệt DPoP nonce với OIDC `nonce`, OAuth `state` và các giá trị chống replay khác.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung; bỏ qua nội dung chỉ riêng Java, Spring hoặc Spring Security.

## DPoP nonce giải quyết vấn đề gì?

Demonstrating Proof of Possession (DPoP) là cơ chế OAuth 2.0 ràng buộc việc sử dụng access token với một khóa công khai/riêng do client nắm giữ. Client ký một JWT proof bằng private key; AS hoặc RS xác minh chữ ký và đối chiếu khóa với token. Nhờ vậy, chỉ có access token thôi chưa đủ để sử dụng token nếu bên gọi không chứng minh được quyền sở hữu khóa tương ứng.

DPoP proof có thể bị phát lại nếu kẻ tấn công lấy được toàn bộ proof và gửi lại trong thời gian proof còn được chấp nhận. Các claim như `iat` và `jti` giúp server kiểm tra thời điểm tạo và phát hiện proof trùng lặp. Tuy nhiên, server còn có thể muốn ràng buộc proof với một giá trị ngẫu nhiên do chính server tạo ra.

**DPoP nonce** là giá trị opaque do AS hoặc RS cung cấp. Khi server yêu cầu nonce, client phải đưa giá trị đó vào claim `nonce` của một DPoP proof mới. Server kiểm tra nonce để xác nhận proof được tạo nhằm đáp ứng challenge gần đây của chính server đó.

Nonce giúp server tăng khả năng chống replay và kiểm soát độ mới của proof. Nó không thay thế chữ ký DPoP, `iat`, `jti`, kiểm tra access token hoặc ràng buộc khóa của token. Nonce cũng không phải một secret dài hạn hay một token truy cập.

## DPoP proof và vị trí của claim `nonce`

DPoP proof là JWT được client ký bằng private key. Một proof điển hình có header và payload như sau:

```json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "PUBLIC_KEY_X",
    "y": "PUBLIC_KEY_Y"
  }
}
.
{
  "jti": "unique-proof-id-71c2",
  "htm": "POST",
  "htu": "https://identity.example.com/token",
  "iat": 1796400000,
  "nonce": "SERVER_NONCE_VALUE"
}
```

Các giá trị là ví dụ minh họa. Header chứa public JWK để server xác định khóa xác minh; private key không bao giờ được gửi. Payload thường có:

- `jti`: định danh duy nhất cho proof, hỗ trợ phát hiện proof bị phát lại.
- `htm`: HTTP method của request.
- `htu`: HTTP URI đích theo quy tắc DPoP.
- `iat`: thời điểm proof được tạo.
- `nonce`: giá trị server yêu cầu client đưa vào proof.
- `ath`: hash của access token, được dùng trong DPoP proof gửi đến protected resource; không dùng cho proof tại token endpoint khi chưa có access token cần ràng buộc.

Claim `nonce` chỉ xuất hiện khi client cần đáp ứng nonce challenge hoặc sử dụng nonce đã được server cung cấp theo quy trình DPoP. Client phải ký proof mới sau khi nhận nonce. Không sửa payload của proof cũ rồi giữ nguyên chữ ký, cũng không gửi lại nguyên proof đã bị từ chối.

## Server gửi nonce bằng cách nào?

AS hoặc RS gửi nonce trong HTTP response header có tên chính xác là `DPoP-Nonce`:

```http
DPoP-Nonce: SERVER_NONCE_VALUE
```

Nếu server yêu cầu nonce mà proof hiện tại thiếu nonce hoặc có nonce không được chấp nhận, server có thể trả lỗi `use_dpop_nonce` cùng `DPoP-Nonce` chứa giá trị client phải dùng trong proof tiếp theo.

Tại token endpoint, lỗi OAuth có thể có dạng:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
DPoP-Nonce: NONCE_FROM_AUTHORIZATION_SERVER
Cache-Control: no-store
Pragma: no-cache

{
  "error": "use_dpop_nonce"
}
```

Tại protected resource, RS thường phản hồi bằng challenge DPoP trong `WWW-Authenticate` và nonce trong header riêng:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: NONCE_FROM_RESOURCE_SERVER
```

Đây là các ví dụ điển hình. Client cần đọc đúng status, OAuth error và header theo RFC 9449 cùng hợp đồng của server. Không suy ra nonce challenge chỉ từ HTTP status; một phản hồi 400 hoặc 401 có thể có nguyên nhân khác.

## Xử lý nonce challenge tại token endpoint

Khi đổi authorization code, refresh token hoặc thực hiện một grant khác tại token endpoint, client gửi DPoP proof trong header `DPoP`. Nếu AS yêu cầu nonce, nó có thể từ chối request bằng `use_dpop_nonce` và trả `DPoP-Nonce`.

Quy trình xử lý:

1. Nhận response từ đúng token endpoint và xác định lỗi `use_dpop_nonce`.
2. Đọc `DPoP-Nonce` từ response header.
3. Lưu nonce gắn với AS/token endpoint đã trả nó; không dùng nonce này cho RS hoặc AS khác.
4. Tạo DPoP proof mới cho cùng request logic, với `nonce` chứa giá trị server vừa cấp.
5. Sinh `jti` mới và `iat` mới; tạo chữ ký mới bằng private key tương ứng.
6. Gửi lại token request với header `DPoP` chứa proof mới.
7. Nếu AS trả nonce mới trong response tiếp theo, cập nhật nonce theo response đó và dùng cho lần kế tiếp khi cần.

Ví dụ request ban đầu:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded
DPoP: SIGNED_DPOP_PROOF_WITHOUT_NONCE

grant_type=authorization_code&code=AUTHORIZATION_CODE&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&client_id=mobile-client&code_verifier=PKCE_VERIFIER
```

Sau khi AS trả `use_dpop_nonce`, client tạo proof mới:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded
DPoP: NEW_SIGNED_DPOP_PROOF_WITH_SERVER_NONCE

grant_type=authorization_code&code=AUTHORIZATION_CODE&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&client_id=mobile-client&code_verifier=PKCE_VERIFIER
```

Request thứ hai giữ các tham số grant cần thiết của giao dịch, nhưng DPoP proof phải là JWT mới. Chỉ retry khi nhận được challenge nonce rõ ràng và biết request đã bị từ chối theo giao thức. Nếu client chỉ gặp timeout và không biết AS đã xử lý authorization code hay chưa, không được giả định rằng gửi lại code là an toàn; cần xử lý trạng thái không rõ kết quả theo quy trình của client/provider.

## Xử lý nonce challenge tại Resource Server

Khi gọi API được bảo vệ bằng DPoP-bound access token, client gửi token trong Authorization scheme `DPoP` và gửi proof trong header `DPoP`:

```http
GET /api/profile HTTP/1.1
Host: api.example.com
Authorization: DPoP ACCESS_TOKEN_VALUE
DPoP: SIGNED_DPOP_PROOF
```

Proof tại protected resource phải ràng buộc với access token thông qua claim `ath`, bên cạnh method, URI và các claim DPoP khác. Nếu RS yêu cầu nonce mà proof không có nonce hợp lệ, RS có thể trả `use_dpop_nonce` cùng header `DPoP-Nonce`.

Client xử lý như sau:

1. Xác định response đến từ đúng RS đã gọi và có challenge `use_dpop_nonce`.
2. Đọc nonce mới từ `DPoP-Nonce`.
3. Tạo proof mới với `nonce` đó, `jti` mới, `iat` mới và các claim request tương ứng.
4. Tính lại `ath` theo access token đang gửi; không thay token bằng một giá trị khác.
5. Ký proof bằng private key đã ràng buộc với access token.
6. Gửi lại request với cùng access token và proof mới.

Không gửi token theo scheme `Bearer` nếu token được cấp theo DPoP sender constraint. Resource server phải kiểm tra access token được ràng buộc với đúng khóa DPoP và proof hiện tại chứng minh quyền sở hữu khóa đó.

Với request làm thay đổi dữ liệu, client nên dùng idempotency key hoặc thiết kế xử lý retry phù hợp. Một nonce challenge đúng chuẩn là phản hồi xác thực yêu cầu proof mới, nhưng hệ thống nghiệp vụ vẫn cần bảo đảm retry không tạo giao dịch trùng trong trường hợp lỗi mạng hoặc proxy không rõ kết quả.

## Nonce phải được gắn với đúng server

AS và RS có thể cấp nonce độc lập. Nonce do AS cấp không mặc nhiên hợp lệ tại RS; nonce của API A không được dùng tại API B. Client nên lưu nonce theo nguồn phát hành và ngữ cảnh endpoint, ví dụ:

| Nguồn cấp nonce | Dùng cho | Không dùng cho |
|---|---|---|
| Authorization Server | DPoP proof gửi đến token endpoint của AS đó. | Token endpoint của issuer khác hoặc resource server. |
| Resource Server A | DPoP proof gửi đến protected resource thuộc RS A theo phạm vi nonce của server. | Resource Server B hoặc token endpoint của AS. |
| Resource Server B | DPoP proof gửi đến protected resource thuộc RS B theo phạm vi nonce của server. | RS A hoặc server khác. |

Không dùng một biến nonce toàn cục cho mọi host. Cache nonce nên được phân tách theo issuer/endpoint hoặc server identity đã xác minh. Khi endpoint thay đổi host, issuer hoặc môi trường, không mang nonce cũ sang cấu hình mới.

Nonce là opaque string. Client không giải mã, tự sinh, sửa hoặc đoán cấu trúc của nó. Client chỉ lưu giá trị do server gửi và đưa nguyên giá trị vào claim `nonce` khi tạo proof mới.

## Khi server gửi nonce mà không trả lỗi

Server có thể gửi `DPoP-Nonce` trong response để cung cấp nonce cho request tiếp theo, kể cả khi response hiện tại không phải lỗi `use_dpop_nonce`. Vì vậy, client cần kiểm tra header này trên các response DPoP liên quan, không chỉ response lỗi.

Khi nhận nonce mới:

- Cập nhật nonce cho đúng AS hoặc RS phát hành.
- Dùng giá trị mới nhất theo hợp đồng của server cho proof tiếp theo.
- Không tiếp tục dùng một nonce cũ nếu server đã thay thế nó và yêu cầu giá trị mới.
- Nếu server không gửi nonce mới, xử lý nonce đang lưu theo chính sách hết hạn và challenge của server; không tự suy ra một thời hạn cố định cho mọi provider.

Server có thể đặt nonce có thời hạn hoặc chỉ chấp nhận nonce một lần. Client không được giả định nonce luôn dùng lại được hoặc luôn chỉ dùng một lần; phải tuân theo hành vi server và tạo proof mới cho từng HTTP request.

## DPoP nonce khác OIDC nonce và OAuth state

Ba giá trị này có tên gần giống nhau nhưng bảo vệ các ranh giới khác nhau:

| Giá trị | Ai tạo? | Nằm ở đâu? | Mục đích |
|---|---|---|---|
| DPoP `nonce` | AS hoặc RS | Claim `nonce` trong DPoP proof JWT. | Ràng buộc proof với challenge gần đây của server, hỗ trợ chống replay. |
| OIDC `nonce` | OIDC client | Authorization request và claim `nonce` trong ID token. | Liên kết ID token với authentication request, giảm nguy cơ replay/injection ID token. |
| OAuth `state` | OAuth client | Authorization request và authorization response/callback. | Liên kết callback với giao dịch do client khởi tạo và chống CSRF. |

Không dùng OIDC nonce làm DPoP nonce, hoặc dùng OAuth state trong DPoP proof. Chúng có nguồn phát hành, nơi lưu, vòng đời và đối tượng kiểm tra khác nhau.

DPoP nonce cũng không phải `jti`. `jti` do client tạo để định danh proof; DPoP nonce do server cấp để client chứng minh đã nhận challenge của server.

## Quy trình client tổng quát

Một client hỗ trợ nonce nên duy trì trạng thái theo server và xử lý challenge có giới hạn:

```text
function sendDpopRequest(server, request):
    nonce = nonceStore.get(server)

    for attempt in 1..MAX_NONCE_ATTEMPTS:
        proof = createNewDpopProof(
            request = request,
            nonce = nonce,
            newJti = true,
            newIat = true
        )

        response = send(request, DPoP = proof)

        if response.hasHeader("DPoP-Nonce"):
            nonce = response.header("DPoP-Nonce")
            nonceStore.replace(server, nonce)

        if response.error != "use_dpop_nonce":
            return response

        if response.header("DPoP-Nonce") is missing:
            failSecurely("Nonce challenge without nonce value")

        nonce = response.header("DPoP-Nonce")
        nonceStore.replace(server, nonce)

    failSecurely("Nonce challenge retry limit reached")
```

Đây là pseudocode mô tả nguyên tắc. `MAX_NONCE_ATTEMPTS` phải là giới hạn nhỏ, được thiết kế theo hợp đồng và vận hành thực tế. Không tạo vòng lặp vô hạn nếu server liên tục trả `use_dpop_nonce`; sau giới hạn, dừng và ghi nhận lỗi an toàn.

Mỗi lần retry phải tạo proof mới với `jti` mới. Với protected resource, phải tính lại `ath` cho access token được gửi trong request. Nếu request body hoặc tham số nghiệp vụ thay đổi, client cần đánh giá lại tính an toàn của việc gửi lại request.

## Xử lý lỗi và tình huống bất thường

| Tình huống | Ý nghĩa có thể có | Hướng xử lý |
|---|---|---|
| `use_dpop_nonce` kèm `DPoP-Nonce` | Server yêu cầu proof tiếp theo chứa nonce vừa cấp. | Tạo proof mới có nonce và retry có giới hạn. |
| `use_dpop_nonce` nhưng thiếu header nonce | Response không đủ dữ liệu để đáp ứng challenge hoặc proxy đã loại header. | Không tự tạo nonce; dừng và kiểm tra server/proxy contract. |
| `invalid_dpop_proof` | Proof sai chữ ký, method/URI, thời gian, khóa hoặc claim khác. | Kiểm tra proof; không mặc định đây là nonce challenge. |
| `invalid_token` | Access token không hợp lệ, hết hạn hoặc không được chấp nhận. | Xử lý vòng đời token; nonce mới không sửa được token sai. |
| HTTP 401 không có DPoP challenge | Có thể là token thiếu/sai hoặc lỗi xác thực khác. | Đọc `WWW-Authenticate` và response body; không retry nonce một cách mù quáng. |
| HTTP 429 hoặc 5xx | Bị giới hạn tốc độ hoặc server tạm thời lỗi. | Backoff có giới hạn và tôn trọng `Retry-After`; không nhầm với `use_dpop_nonce`. |
| Timeout | Không rõ server đã xử lý request hay chưa. | Không tự động phát lại request có tác động; dùng idempotency và quy trình khôi phục phù hợp. |
| Nonce liên tục bị từ chối | Có thể dùng nhầm server, nonce cũ, cache sai hoặc clock/request mismatch. | Dừng sau số lần giới hạn; kiểm tra issuer, endpoint, proxy và thời gian. |

Không biến mọi lỗi DPoP thành yêu cầu lấy nonce mới. `use_dpop_nonce` là tín hiệu cụ thể; các lỗi khác cần được xử lý theo nguyên nhân tương ứng.

## Bảo vệ nonce và DPoP proof

Nonce không phải bearer token và thường không cần bảo mật như private key, nhưng vẫn cần quản lý đúng ngữ cảnh:

- Không ghi toàn bộ DPoP proof, access token hoặc request nhạy cảm vào log.
- Không chia sẻ nonce giữa các issuer/resource server.
- Không lấy nonce từ nguồn không xác thực hoặc response không thuộc request/server dự kiến.
- Bảo vệ kết nối TLS và xác minh hostname của AS/RS.
- Lưu private key DPoP an toàn; nonce không thay thế bảo vệ khóa.
- Tạo `jti` mới cho mỗi proof và tránh tái sử dụng proof.
- Giới hạn retry khi nonce challenge lặp lại.
- Kiểm tra cấu hình proxy/CDN có giữ header `DPoP-Nonce` và `WWW-Authenticate` hay không.

Nếu server trả nonce qua header nhưng reverse proxy loại bỏ header đó, client có thể không hoàn thành được challenge. Cần cấu hình allowlist/forwarding cho header cần thiết, đồng thời tránh log giá trị credential và proof.

## Ví dụ: token endpoint yêu cầu nonce

Một ứng dụng mobile dùng Authorization Code Flow với PKCE và DPoP. Ứng dụng gửi authorization code đến token endpoint kèm DPoP proof đầu tiên. AS yêu cầu nonce và trả `use_dpop_nonce` cùng `DPoP-Nonce`.

Ứng dụng lưu nonce gắn với issuer, tạo proof mới với `nonce`, `jti` mới và `iat` mới, rồi gửi lại token request. AS xác minh chữ ký proof, nonce và các tham số grant; nếu hợp lệ, AS phát hành access token được ràng buộc với khóa DPoP của ứng dụng. Token có thể mang claim `cnf.jkt` chứa thumbprint của public key tương ứng.

Khi gọi API, ứng dụng gửi access token bằng scheme `DPoP` và tạo proof mới cho từng request. Nếu API trả `use_dpop_nonce`, ứng dụng cập nhật nonce của API đó, tạo proof mới có `ath` tương ứng với access token và gửi lại request theo giới hạn retry.

Nonce của AS và nonce của API không được dùng thay thế nhau. Nếu API B trả nonce, ứng dụng không được dùng nonce đó cho token endpoint hoặc API A.

## Checklist triển khai

- Client có nhận diện đúng `use_dpop_nonce` thay vì chỉ dựa vào HTTP status không?
- Client có đọc `DPoP-Nonce` từ response header của đúng server không?
- Nonce có được lưu riêng theo AS/RS và endpoint identity không?
- Khi nhận challenge, client có tạo proof mới với `nonce`, `jti` mới và `iat` mới không?
- Proof có được ký bằng private key tương ứng với access token không?
- Protected resource proof có tính `ath` từ đúng access token không?
- Client có dùng Authorization scheme `DPoP` cho sender-constrained token không?
- Client có cập nhật nonce mới khi server gửi `DPoP-Nonce` trong response không?
- Client có giới hạn số lần retry và dừng khi challenge liên tục thất bại không?
- Client có phân biệt nonce challenge với `invalid_dpop_proof`, `invalid_token`, 429, 5xx và timeout không?
- Có xử lý cẩn thận retry với authorization code hoặc request thay đổi dữ liệu không?
- Proxy/CDN có chuyển tiếp `DPoP-Nonce` và `WWW-Authenticate` đúng cách không?
- DPoP nonce có được phân biệt với OIDC `nonce`, OAuth `state` và DPoP `jti` không?
- Log có tránh lưu token, private key, DPoP proof thô và dữ liệu nhạy cảm không?

## Tự kiểm tra

1. DPoP nonce giải quyết rủi ro nào bên cạnh `iat` và `jti`?
2. AS hoặc RS gửi nonce cho client qua HTTP header nào?
3. Khi token endpoint trả `use_dpop_nonce`, client cần thay đổi gì trong DPoP proof tiếp theo?
4. Vì sao không được gửi lại nguyên proof cũ sau nonce challenge?
5. Vì sao nonce của Authorization Server không được dùng cho Resource Server?
6. DPoP proof gửi đến protected resource cần claim `ath` để làm gì?
7. DPoP nonce khác OIDC nonce và OAuth state ở nguồn phát hành và mục đích như thế nào?
8. Client nên làm gì nếu nhận `use_dpop_nonce` nhưng response không có `DPoP-Nonce`?
9. Vì sao cần giới hạn số lần retry khi server liên tục yêu cầu nonce?
10. Nếu request bị timeout thay vì nhận challenge rõ ràng, vì sao không nên phát lại request có tác động một cách mù quáng?

DPoP nonce là challenge do AS hoặc RS cấp để client đưa vào một DPoP proof mới. Hãy nhận diện đúng `use_dpop_nonce`, lưu nonce theo đúng server, tạo proof mới với `jti` và `iat` mới, bổ sung `ath` khi gọi protected resource, rồi retry có giới hạn. Giữ riêng DPoP nonce với OIDC nonce và OAuth state để mỗi cơ chế tiếp tục bảo vệ đúng ranh giới của nó.
