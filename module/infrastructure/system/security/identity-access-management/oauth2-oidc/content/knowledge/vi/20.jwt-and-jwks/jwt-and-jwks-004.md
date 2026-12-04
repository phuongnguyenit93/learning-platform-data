# Kid, nguồn khóa và xử lý khóa không biết

Trong JWT được ký bằng JWS, header có thể chứa trường **kid** (Key ID) để gợi ý khóa nào trong một tập khóa nên được dùng để xác minh chữ ký. Với OAuth 2.0 và OpenID Connect (OIDC), authorization server thường công bố các khóa công khai trong JSON Web Key Set (JWKS). Resource server hoặc OIDC client lấy JWKS từ nguồn đã được tin cậy, chọn khóa phù hợp rồi xác minh chữ ký trước khi sử dụng claim trong token.

**Kid chỉ là nhãn nhận diện khóa**, không phải khóa công khai, không chứng minh nguồn gốc token và không tạo ra độ tin cậy. Giá trị kid nằm trong JWT header do bên gửi token cung cấp, nên phải coi là dữ liệu không tin cậy cho đến khi toàn bộ quy trình xác minh hoàn tất. Nguồn khóa phải được ràng buộc với issuer đã cấu hình; không tải khóa từ URL tùy ý trong token và không dùng một khóa chỉ vì nó có cùng kid.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, kiến thức này áp dụng cho xác minh token ở resource server, OIDC client và dịch vụ nói chung. Phạm vi là giao thức và kiến trúc bảo mật tổng quát, không phụ thuộc Java, Spring hoặc Spring Security.

## Kid có vai trò gì?

JWT/JWS compact thường có ba phần:

~~~text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
~~~

Header có thể chứa alg, typ và kid. Ví dụ:

~~~json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "signing-key-2026-04"
}
~~~

Kid giúp bên xác minh chọn một khóa trong JWKS khi issuer có nhiều khóa, đặc biệt trong giai đoạn xoay vòng khóa. Một JWKS có thể chứa khóa đang dùng và một hoặc nhiều khóa dự phòng/khóa cũ còn cần thiết cho token đã phát hành trước đó.

Các điểm cần nhớ:

- Kid là một chuỗi phân biệt chữ hoa/chữ thường; cấu trúc nội dung do issuer quy định.
- Kid có thể vắng mặt nếu profile và cấu hình cho phép, nhưng hệ thống cần quy tắc chọn khóa rõ ràng, không chọn tùy tiện.
- Khi một JWKS có nhiều khóa, issuer nên dùng kid phân biệt để bên nhận chọn đúng khóa.
- Kid không bí mật và không phải bằng chứng xác thực. Kẻ tấn công có thể tự tạo header với bất kỳ giá trị kid nào.
- Kid chỉ có ý nghĩa trong phạm vi nguồn khóa/issuer tương ứng. Hai issuer khác nhau có thể cùng dùng chuỗi key-1 cho hai khóa hoàn toàn khác nhau.
- Không dùng kid làm khóa cache toàn cục nếu không gắn với issuer và nguồn JWKS.

Ví dụ, một issuer có thể phát hành JWT với kid là signing-key-2026-a, sau đó xoay sang kid là signing-key-2026-b. Resource server dùng kid để tìm khóa công khai tương ứng trong JWKS của issuer đó. Nếu token mang kid không tồn tại trong tập khóa tin cậy, bên xác minh phải xử lý như trường hợp không có khóa phù hợp; không tự tạo khóa hoặc lấy khóa từ nơi khác.

## JWKS là gì và lấy từ đâu?

JSON Web Key (JWK) biểu diễn một khóa mật mã dưới dạng JSON. JSON Web Key Set (JWKS) là một đối tượng JSON chứa mảng keys, mỗi phần tử mô tả một khóa. Với chữ ký bất đối xứng, issuer thường công bố public key để client/resource server xác minh token; private key dùng để ký phải được giữ bí mật ở phía issuer.

Ví dụ JWKS rút gọn:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "signing-key-2026-04",
      "alg": "RS256",
      "n": "PUBLIC_MODULUS_VALUE",
      "e": "AQAB"
    },
    {
      "kty": "EC",
      "use": "sig",
      "kid": "signing-key-2026-03",
      "alg": "ES256",
      "crv": "P-256",
      "x": "PUBLIC_X_COORDINATE",
      "y": "PUBLIC_Y_COORDINATE"
    }
  ]
}
~~~

Các giá trị khóa trong ví dụ là placeholder, không phải public key dùng được. Trường thường gặp:

| Trường JWK | Ý nghĩa | Cách bên xác minh sử dụng |
| --- | --- | --- |
| kty | Loại khóa, ví dụ RSA hoặc EC. | Chọn loại khóa tương thích với thuật toán được cho phép. |
| kid | Định danh khóa. | Ghép với kid trong JWT header nếu profile sử dụng trường này. |
| use | Mục đích sử dụng, thường là sig hoặc enc. | Chỉ dùng khóa đúng mục đích; không lấy khóa mã hóa làm khóa xác minh chữ ký. |
| key_ops | Các thao tác được phép trên khóa, nếu có. | Kiểm tra có cho phép verify khi dùng để xác minh chữ ký. |
| alg | Thuật toán gắn với khóa, nếu có. | Đối chiếu với allowlist thuật toán và thuật toán của token. |
| n, e | Thành phần public key RSA. | Dùng dựng public key RSA. |
| crv, x, y | Đường cong và tọa độ public key EC. | Dùng dựng public key EC theo curve tương ứng. |
| x5c | Chuỗi chứng thư X.509, nếu được cung cấp. | Chỉ dùng khi có chính sách xác minh certificate chain và trust anchor rõ ràng. |

JWKS thường được công bố tại jwks_uri trong metadata của OpenID Provider hoặc authorization server. Với OIDC Discovery, client bắt đầu từ issuer đã được cấu hình/tin cậy, lấy metadata qua HTTPS, kiểm tra trường issuer khớp chính xác issuer mong đợi, sau đó dùng jwks_uri trong metadata đó. Với OAuth authorization server không dùng OIDC Discovery, URI JWKS có thể được cấu hình qua metadata authorization server hoặc cấu hình quản trị đã xác thực.

Quy trình tin cậy là:

1. Có issuer được cấu hình từ trước hoặc được onboarding qua một quy trình tin cậy.
2. Lấy metadata của đúng issuer qua HTTPS.
3. Xác minh issuer trong metadata khớp chính xác issuer đã cấu hình.
4. Lấy jwks_uri từ metadata đã xác minh hoặc từ cấu hình quản trị tin cậy.
5. Tải JWKS qua HTTPS và kiểm tra nội dung/định dạng.
6. Dùng khóa phù hợp để xác minh chữ ký token.
7. Kiểm tra issuer, audience, thời hạn và các claim theo profile token sau khi chữ ký hợp lệ.

Không lấy JWKS từ URL do người dùng, token hoặc một header không tin cậy cung cấp. Nguồn khóa là một phần của trust configuration, không phải thông tin để token tự khai báo.

## Không tin kid hoặc URL khóa từ JWT header

Header JWT là dữ liệu do người phát hành token cung cấp. Trước khi xác minh chữ ký, mọi trường trong header đều chưa đáng tin cậy. Kid chỉ được dùng như một gợi ý tra cứu trong JWKS đã tin cậy. Nó không được phép thay đổi nguồn khóa.

Các header như jku (JWK Set URL), jwk (JWK nhúng) hoặc x5u (URL chứng thư) có thể xuất hiện trong một số định dạng JWS/JWT. Nếu bên xác minh tự động tải khóa từ URL do token cung cấp, kẻ tấn công có thể khiến hệ thống tải tài nguyên không mong muốn, xác minh bằng khóa do chính họ kiểm soát hoặc tạo lỗ hổng Server-Side Request Forgery (SSRF).

Nguyên tắc an toàn:

- Chỉ dùng jwks_uri từ metadata issuer đã xác minh hoặc cấu hình tin cậy.
- Không tự động truy cập jku hoặc x5u trong token nếu profile triển khai không định nghĩa rõ một cơ chế tin cậy an toàn.
- Không chấp nhận JWK nhúng trong header chỉ vì nó có thể xác minh chữ ký của token đó.
- Không tải khóa qua HTTP không mã hóa.
- Không cho token quyết định host, port, scheme hoặc đường dẫn của nguồn khóa.
- Nếu cho phép redirect khi tải JWKS, giới hạn theo chính sách host và HTTPS; không để redirect chuyển request đến mạng nội bộ hoặc endpoint không tin cậy.
- Không dùng DNS, hostname hoặc certificate do token chỉ định làm trust anchor.
- Kiểm tra kích thước response, số lượng khóa và cấu trúc JSON để giảm nguy cơ tiêu thụ tài nguyên quá mức.

Một JWT có chữ ký hợp lệ bằng khóa do kẻ tấn công cung cấp vẫn là token giả đối với issuer mà ứng dụng đang tin cậy. Điều quan trọng là khóa xác minh phải thuộc đúng issuer, chứ không chỉ là một khóa có thể kiểm tra được chữ ký.

## Chọn khóa phù hợp từ JWKS

Khi nhận JWT, bên xác minh có thể đọc header để lấy kid và alg, nhưng phải dùng cấu hình tin cậy để quyết định thuật toán được phép và tập khóa có thể dùng. Không để token tự chọn thuật toán ngoài allowlist.

Quy trình chọn khóa tham khảo:

1. Phân tích JWT theo định dạng nghiêm ngặt và giới hạn kích thước.
2. Kiểm tra alg có nằm trong allowlist cho loại token và issuer này không; từ chối none.
3. Xác định issuer theo cấu hình/transaction, không dựa vào iss chưa xác minh để tải khóa tùy ý.
4. Tìm JWKS đã tải từ jwks_uri tin cậy của issuer.
5. Lọc các khóa theo kid nếu token có kid.
6. Kiểm tra kty, use, key_ops, alg và các thuộc tính cần thiết có tương thích không.
7. Nếu chỉ có đúng một khóa phù hợp theo profile, dùng khóa đó để xác minh chữ ký.
8. Nếu không có khóa hoặc có nhiều khóa mơ hồ, không chọn ngẫu nhiên; xử lý theo quy tắc refresh/rotation hoặc từ chối.
9. Xác minh chữ ký trên đúng bytes của phần header và payload theo JWS.
10. Sau khi chữ ký hợp lệ, kiểm tra iss, aud, exp, nbf, iat và claim bắt buộc khác theo loại token.

Bên xác minh phải có quy tắc rõ khi kid vắng mặt. Nếu issuer/profile yêu cầu kid, token thiếu kid phải bị từ chối. Nếu profile cho phép thiếu kid, chỉ có thể chọn khóa khi tập khóa phù hợp là duy nhất và không có sự mơ hồ. Không thử lần lượt mọi khóa trong một JWKS lớn nếu điều đó tạo bề mặt DoS hoặc làm mờ quy tắc xác minh.

Nếu JWKS có hai khóa cùng kid và cùng các thuộc tính khiến lựa chọn trở nên mơ hồ, không chọn khóa đầu tiên theo thứ tự mảng. Xem đây là lỗi cấu hình/nguồn khóa và từ chối token cho đến khi provider khắc phục. Trong một JWKS, kid nên phân biệt các khóa cần chọn riêng biệt.

## Kid không biết: xử lý key rotation an toàn

Một token có kid chưa xuất hiện trong cache không nhất thiết là token giả. Có thể issuer vừa xoay khóa và resource server chưa tải JWKS mới. Tuy nhiên, cũng có thể kẻ tấn công cố ý gửi token với kid ngẫu nhiên để kích hoạt tải JWKS liên tục hoặc làm cạn tài nguyên.

Quy trình xử lý cần cân bằng giữa cập nhật khóa và chống DoS:

1. Kiểm tra token có cấu trúc hợp lệ và thuật toán nằm trong allowlist.
2. Tìm kid trong JWKS cache của đúng issuer.
3. Nếu không tìm thấy, kiểm tra thời điểm cache và chính sách refresh.
4. Thực hiện tối đa một lần refresh có kiểm soát cho issuer đó trong cửa sổ thời gian phù hợp; gộp các request đồng thời để chỉ một request tải JWKS.
5. Sau khi nhận JWKS mới, kiểm tra cấu trúc và cập nhật cache an toàn.
6. Tìm lại kid và xác minh chữ ký nếu có đúng một khóa phù hợp.
7. Nếu vẫn không có khóa, từ chối token. Không thử khóa từ issuer khác, không dùng khóa trong header và không bỏ qua chữ ký.

~~~mermaid
flowchart TD
    A[Nhận JWT] --> B[Đọc header và lấy kid]
    B --> C[Chọn issuer đã cấu hình]
    C --> D[Tìm kid trong JWKS cache của issuer]
    D --> E{Có đúng một khóa phù hợp?}
    E -- Có --> F[Xác minh chữ ký và claims]
    E -- Không --> G[Refresh JWKS có kiểm soát]
    G --> H{JWKS mới có kid duy nhất?}
    H -- Có --> F
    H -- Không --> I[Từ chối token]
    F --> J{Chữ ký và claims hợp lệ?}
    J -- Có --> K[Chấp nhận token]
    J -- Không --> I
~~~

Không refresh JWKS vô hạn cho mỗi kid lạ. Nếu một attacker gửi hàng nghìn token có kid khác nhau, mỗi token không được phép tạo một request ra ngoài. Có thể áp dụng rate limit theo issuer, negative cache ngắn cho kid không tìm thấy, request coalescing và giới hạn số lần refresh đồng thời.

### Unknown kid không đồng nghĩa phải tải JWKS ngay lập tức

Một số hệ thống có cache JWKS còn mới và chỉ cần chờ refresh theo TTL; một số hệ thống cần refresh ngay một lần khi gặp khóa mới. Cách chọn phụ thuộc yêu cầu key rotation và tải hệ thống. Dù chọn cách nào, phải có giới hạn tần suất, timeout và xử lý lỗi rõ ràng. Không dùng cache refresh để biến token không hợp lệ thành token được chấp nhận.

## Cache JWKS và cập nhật khóa

Tải JWKS ở mọi request token vừa tốn tài nguyên vừa tạo phụ thuộc mạng. Resource server thường cache metadata và JWKS trong một khoảng thời gian, nhưng cache phải hỗ trợ rotation và thu hồi khóa.

Các nguyên tắc:

- Cache riêng theo issuer và jwks_uri; không dùng chung một tập khóa giữa các issuer.
- Tuân theo HTTP cache headers như Cache-Control, Expires, ETag và Last-Modified khi provider hỗ trợ.
- Có TTL hợp lý và cơ chế refresh khi cache hết hạn hoặc gặp kid chưa biết.
- Gộp request refresh đồng thời để nhiều request không cùng tải JWKS.
- Giới hạn timeout, kích thước response và số lượng khóa.
- Khi refresh thất bại, chỉ tiếp tục dùng khóa cache nếu chính sách cho phép và khóa đó vẫn phù hợp; không dùng stale cache vô thời hạn.
- Nếu khóa bị nghi lộ hoặc bị thu hồi khẩn cấp, cần cơ chế loại bỏ khóa khỏi cache nhanh hơn TTL thông thường.
- Không xóa khóa cũ quá sớm khi token ký bằng khóa cũ vẫn còn hạn và chưa có thông báo thu hồi; đồng thời không giữ khóa đã bị thu hồi nếu policy yêu cầu chặn ngay.
- Khi nhận JWKS mới, thay thế hoặc hợp nhất cache theo quy tắc rõ ràng; không giữ khóa không còn được công bố vô thời hạn.

ETag có thể giúp client hỏi xem JWKS có thay đổi không mà không tải toàn bộ nội dung. Tuy nhiên, 304 Not Modified chỉ có ý nghĩa trong ngữ cảnh đúng URI/issuer và cache policy. Không dùng ETag của issuer A cho issuer B.

## Xoay vòng khóa (key rotation)

Issuer cần xoay khóa để giảm thời gian sử dụng một private key, thay thế khóa hết hạn hoặc ứng phó khi nghi khóa bị lộ. Một quy trình rotation bình thường thường có giai đoạn chuyển tiếp:

1. Tạo cặp khóa mới và bảo vệ private key trong HSM/KMS hoặc hệ thống quản lý khóa phù hợp.
2. Công bố public key mới trong JWKS với kid mới.
3. Chờ thời gian phân phối/cache phù hợp để resource server có cơ hội tải khóa mới.
4. Bắt đầu ký token mới bằng private key mới.
5. Giữ public key cũ trong JWKS đủ lâu để xác minh token cũ còn hiệu lực, theo TTL token và cache policy.
6. Khi token cũ đã hết hạn hoặc đã có cơ chế thu hồi phù hợp, gỡ public key cũ.
7. Theo dõi tỷ lệ token dùng kid cũ và mới để xác nhận quá trình chuyển đổi.

Ví dụ timeline:

~~~text
T0       Công bố public key K2 trong JWKS, vẫn giữ K1
T0 + Δ   Resource servers tải JWKS có K1 và K2
T1       Issuer bắt đầu ký token bằng private key K2
T1..T2   Token K1 cũ và K2 mới cùng có thể được xác minh
T2       Token ký bằng K1 đã hết hạn/được xử lý theo policy
T3       Gỡ public key K1 khỏi JWKS
~~~

Các khoảng thời gian phụ thuộc TTL access token, cache JWKS, clock skew, thời gian phân phối và khả năng thu hồi. Không có một thời gian cố định phù hợp cho mọi hệ thống. Nếu gỡ public key cũ trước khi resource server cập nhật hoặc trước khi token cũ hết hạn, request hợp lệ có thể bị lỗi. Nếu giữ khóa cũ quá lâu sau khi private key bị lộ, kẻ tấn công có thể tiếp tục ký token giả.

### Rotation khẩn cấp khi khóa bị lộ

Khi private key bị nghi lộ, quy trình khác với rotation định kỳ:

- Ngừng dùng private key bị ảnh hưởng để ký token mới.
- Gỡ hoặc đánh dấu khóa công khai bị ảnh hưởng theo cơ chế provider hỗ trợ.
- Phát hành khóa mới và cập nhật JWKS ngay.
- Thông báo cho resource server/client về thay đổi khẩn cấp qua kênh vận hành đáng tin cậy.
- Làm mới JWKS cache và xóa khóa bị xâm phạm khỏi cache theo policy khẩn cấp.
- Xác định token đã ký bằng khóa bị lộ còn hạn; cân nhắc revoke grant/token, denylist hoặc yêu cầu xác minh trạng thái.
- Kiểm tra log theo kid, issuer, thời điểm và nguồn request để tìm dấu hiệu giả mạo.
- Không chấp nhận token ký bằng khóa bị lộ chỉ vì token có iat cũ hoặc exp chưa qua, trừ khi có quy trình ứng phó được phê duyệt rõ.

Xóa khóa khỏi JWKS không đảm bảo mọi resource server lập tức nhận biết thay đổi nếu họ đang dùng cache. Cần thiết kế kênh phân phối cập nhật khẩn cấp hoặc introspection/denylist để giảm cửa sổ rủi ro.

## Ràng buộc khóa với issuer

Kid không có tính duy nhất toàn cục. Một issuer có thể dùng kid=key-01, issuer khác cũng có thể dùng cùng chuỗi đó cho hai khóa hoàn toàn khác nhau. Vì vậy, cache và lựa chọn khóa phải gắn với issuer:

~~~text
cache_key = (trusted_issuer, jwks_uri, kid)
~~~

Đây là khóa cache minh họa. Có thể bổ sung thuật toán, loại token hoặc phiên bản cấu hình nếu cần. Không chỉ dùng kid làm cache key.

Một quy trình đa issuer cần:

- Dùng issuer allowlist hoặc tenant/provider mapping đã được cấu hình.
- Lấy metadata và JWKS riêng cho từng issuer.
- Kiểm tra iss trong token sau khi xác minh chữ ký, khớp chính xác issuer được mong đợi.
- Kiểm tra audience theo client hoặc resource server.
- Không dùng khóa của issuer A để xác minh token của issuer B, kể cả khi kid trùng.
- Không cho người dùng nhập issuer tùy ý rồi server tải JWKS từ host bất kỳ nếu chưa có cơ chế onboarding và chống SSRF.
- Tách cache, metric và trạng thái refresh theo issuer để tránh một issuer gây ảnh hưởng đến issuer khác.

## Thuật toán, loại khóa và mục đích sử dụng

Một kid phù hợp chưa đủ để chọn khóa. Bên xác minh cần kiểm tra loại khóa và mục đích sử dụng:

- kty phải tương thích với thuật toán chữ ký được phép.
- use nếu có phải là sig khi dùng xác minh chữ ký.
- key_ops nếu có phải cho phép verify.
- alg nếu có phải khớp với thuật toán đã cấu hình và thuật toán của token.
- Với EC, curve phải nằm trong tập được cho phép.
- Với RSA, độ dài khóa phải đáp ứng policy bảo mật.
- Không dùng khóa đối xứng chia sẻ với client không tin cậy để xác minh token phát hành bởi authorization server nếu mô hình cho phép client tự tạo MAC hợp lệ.
- Không để header alg tự quyết định thuật toán; cấu hình của ứng dụng và issuer mới là nguồn cho phép.

JWT có thể là JWS được ký hoặc JWE được mã hóa. Với JWE, header và quy trình chọn khóa giải mã có các quy tắc riêng. Bài này tập trung vào kid khi chọn khóa xác minh chữ ký JWS/JWT; không dùng quy trình chọn khóa JWS một cách máy móc cho JWE. Nếu token lồng JWS trong JWE, cần giải mã lớp ngoài và tiếp tục xác minh chữ ký lớp trong theo profile đã đăng ký.

## Các lỗi thường gặp khi xử lý kid

| Lỗi | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Tin kid như bằng chứng token hợp lệ | Token giả có thể chọn một khóa không tin cậy. | kid chỉ chọn khóa trong JWKS thuộc issuer tin cậy; sau đó vẫn xác minh chữ ký. |
| Tải jku/x5u tùy ý từ header | SSRF hoặc xác minh bằng khóa của attacker. | Chỉ dùng jwks_uri đã xác minh hoặc khóa cấu hình. |
| Cache theo kid toàn cục | Khóa của issuer khác có thể bị dùng nhầm. | Cache theo issuer và JWKS URI. |
| Không refresh khi gặp khóa mới | Token hợp lệ sau rotation bị từ chối. | Refresh JWKS có kiểm soát một lần, rồi thử lại. |
| Refresh JWKS cho mọi kid lạ | DoS hoặc tải quá mức lên issuer. | Rate limit, request coalescing, negative cache và timeout. |
| Chọn khóa đầu tiên khi trùng kid | Xác minh không xác định hoặc dùng sai khóa. | Từ chối khi có nhiều khóa phù hợp mơ hồ; yêu cầu provider sửa JWKS. |
| Chấp nhận khóa use=enc để verify | Dùng khóa sai mục đích. | Kiểm tra use, key_ops, kty, alg. |
| Chấp nhận alg từ token mà không allowlist | Algorithm confusion hoặc downgrade. | Cấu hình allowlist theo issuer và loại token. |
| Dùng cache stale vô thời hạn | Khóa đã thu hồi có thể tiếp tục được tin. | TTL, refresh và quy trình cập nhật khẩn cấp. |
| Xóa khóa cũ quá sớm | Token hợp lệ còn hạn bị từ chối. | Rotation có giai đoạn chuyển tiếp và tính đến TTL/cache. |
| Dùng khóa cùng kid giữa nhiều issuer | Token có thể bị xác minh bằng khóa của issuer khác. | Ràng buộc khóa với issuer và kiểm tra iss chính xác. |
| Bỏ qua xác minh khi JWKS endpoint lỗi | Token không được xác minh vẫn có thể được chấp nhận. | Fail closed nếu không có khóa tin cậy còn phù hợp. |

## Xử lý lỗi và hành vi fail closed

Khi không tìm được khóa phù hợp, bên xác minh không được tự bỏ qua chữ ký. Cần phân loại lỗi để vận hành có thể xử lý mà không hạ thấp bảo mật:

| Tình huống | Hành vi phù hợp |
| --- | --- |
| kid không có trong cache, JWKS refresh thành công và tìm thấy một khóa phù hợp | Xác minh chữ ký bằng khóa mới, rồi kiểm tra claim. |
| kid không có trong JWKS sau refresh | Từ chối token; ghi nhận unknown key theo issuer và correlation ID. |
| JWKS endpoint timeout nhưng cache có khóa phù hợp còn được policy cho phép | Có thể dùng khóa cache theo chính sách đã định; không vượt TTL/stale window tùy tiện. |
| JWKS endpoint lỗi và không có khóa phù hợp | Từ chối token hoặc trả lỗi tạm thời; không chấp nhận token chưa xác minh. |
| Có nhiều khóa trùng kid phù hợp | Từ chối vì lựa chọn mơ hồ và báo lỗi cấu hình. |
| Chữ ký sai dù kid tìm thấy | Từ chối token; không thử nguồn khóa khác không tin cậy. |
| Thuật toán không được allowlist | Từ chối trước khi xác minh. |
| Issuer hoặc audience sai | Từ chối dù chữ ký hợp lệ. |
| Khóa bị đánh dấu compromise | Từ chối token dùng khóa đó theo quy trình ứng phó. |

Fail closed nghĩa là hệ thống không cấp quyền dựa trên token chưa được xác minh. Nếu lỗi hạ tầng khiến không thể xác minh, có thể trả lỗi tạm thời để client retry theo backoff; không biến lỗi JWKS thành chấp nhận token. Đồng thời, không để một token sai liên tục gây tải vô hạn lên JWKS endpoint.

## Quan sát và vận hành JWKS

Vận hành key discovery cần metric và log đủ để phát hiện rotation lỗi, token giả và DoS mà không làm lộ credential.

Nên theo dõi:

- Số lượng token theo issuer và kid đã xác minh thành công.
- Tỷ lệ unknown kid, chữ ký sai, issuer/audience sai và thuật toán bị từ chối.
- Số lần refresh JWKS, thời gian phản hồi, lỗi mạng và số lần refresh bị rate limit.
- Thời điểm JWKS cache được cập nhật và tuổi của cache.
- Số lượng khóa trong JWKS, khóa trùng kid hoặc metadata khóa không tương thích.
- Tỷ lệ token còn dùng khóa cũ trong giai đoạn rotation.
- Các sự kiện key compromise, key removal và cache invalidation.

Không ghi toàn bộ JWT, access token hoặc ID token. Có thể log kid, issuer alias, client/resource identity và correlation ID nếu không chứa dữ liệu nhạy cảm. Không ghi payload đầy đủ chỉ để debug.

Khi một issuer đột ngột có tỷ lệ unknown kid cao, có thể là rotation hợp lệ chưa được phân phối, cấu hình issuer sai hoặc hoạt động tấn công. Cần so sánh thời điểm phát hành khóa, cache age, refresh result và nguồn request. Không tự động mở rộng allowlist hoặc chấp nhận khóa mới từ nguồn khác để làm giảm cảnh báo.

## Ví dụ tổng hợp: issuer xoay khóa ký access token

Giả sử authorization server https://id.example.com/ đang ký JWT access token bằng khóa K1, có kid=signing-2026-a. Resource server Billing API đã cache JWKS chứa K1. Authorization server chuẩn bị xoay sang K2.

1. Authorization server tạo K2 và công bố public key K2 trong JWKS cùng với K1.
2. Billing API refresh JWKS theo cache policy và nhận cả K1/K2.
3. Authorization server bắt đầu ký token mới bằng K2, header chứa kid=signing-2026-b.
4. Billing API nhận token mới, chọn đúng K2 từ cache, xác minh chữ ký.
5. Billing API kiểm tra iss, aud, exp, scope và policy trước khi chấp nhận request.
6. Token cũ ký bằng K1 vẫn có thể được xác minh trong giai đoạn chuyển tiếp nếu còn hiệu lực và K1 chưa bị thu hồi.
7. Sau khi token K1 đã hết hạn hoặc đã được xử lý theo policy, authorization server gỡ K1 khỏi JWKS.
8. Billing API refresh JWKS và loại K1 khỏi cache theo policy.

Nếu Billing API nhận kid=attacker-key không có trong JWKS, nó refresh một lần có giới hạn. Nếu JWKS mới vẫn không có khóa đó, API từ chối token. API không tải jku từ header để tìm public key khác và không dùng khóa của issuer khác.

~~~mermaid
sequenceDiagram
    participant AS as Authorization server
    participant JWKS as JWKS endpoint
    participant API as Billing API
    AS->>JWKS: Công bố K1 và K2
    API->>JWKS: Refresh JWKS theo cache policy
    JWKS-->>API: Public keys K1, K2
    AS->>AS: Ký token mới bằng K2
    AS-->>API: JWT header kid=signing-2026-b
    API->>API: Chọn K2 theo issuer + kid
    API->>API: Xác minh chữ ký và claims
    API-->>AS: Request được xác thực theo policy
    AS->>JWKS: Gỡ K1 sau giai đoạn chuyển tiếp
    API->>JWKS: Refresh JWKS
    JWKS-->>API: Chỉ còn K2
~~~

## Bảng kiểm triển khai

| Nhóm | Câu hỏi cần xác nhận |
| --- | --- |
| Issuer trust | Issuer được cấu hình hoặc onboarding qua nguồn tin cậy chưa? |
| Discovery | Metadata có được tải qua HTTPS và issuer có khớp chính xác không? |
| JWKS source | jwks_uri có lấy từ metadata đã xác minh hoặc cấu hình quản trị không? |
| Header | kid và alg có được coi là dữ liệu chưa tin cậy trước xác minh không? |
| Key selection | Có kiểm tra kid, kty, use, key_ops, alg và tính duy nhất của khóa phù hợp không? |
| Missing kid | Có policy rõ ràng cho trường hợp token không có kid không? |
| Unknown kid | Có refresh giới hạn, request coalescing, rate limit và negative cache không? |
| Multi-issuer | Cache có tách theo issuer/JWKS URI không? |
| Rotation | Có giai đoạn công bố khóa mới, chuyển ký và gỡ khóa cũ không? |
| Emergency revoke | Có cách loại bỏ khóa compromise khỏi cache và xử lý token đã phát hành không? |
| Fail closed | Khi không thể xác minh chữ ký, hệ thống có từ chối token không? |
| Logging | Log có loại bỏ token và dữ liệu bí mật nhưng vẫn đủ metric theo kid/issuer không? |
| Testing | Có kiểm thử unknown key, duplicate kid, issuer sai, JWKS timeout, rotation và refresh không? |

## Những lỗi thiết kế thường gặp

- **Coi kid là khóa hoặc bằng chứng chữ ký.** Kid chỉ là nhãn chọn khóa; cần public key từ JWKS tin cậy và xác minh chữ ký.
- **Dùng nguồn khóa do token chỉ định.** Không tải jku, x5u hoặc JWK nhúng tùy ý; nguồn khóa phải gắn với issuer đã xác minh.
- **Dùng cache chỉ theo kid.** Thêm issuer và JWKS URI để tránh nhầm khóa giữa các provider.
- **Chọn khóa đầu tiên khi có nhiều kết quả.** Nếu lựa chọn mơ hồ, từ chối và xử lý lỗi JWKS.
- **Không xử lý unknown kid.** Hỗ trợ một lần refresh có kiểm soát để nhận khóa mới sau rotation.
- **Refresh vô hạn khi kid lạ.** Rate limit, coalesce request và giới hạn timeout để chống DoS.
- **Cho phép stale key vô thời hạn.** Có TTL và quy trình loại bỏ khẩn cấp khi khóa bị compromise.
- **Xóa public key cũ quá sớm.** Tính đến thời hạn token và JWKS cache trong giai đoạn chuyển tiếp.
- **Tin thuật toán trong header.** Dùng allowlist theo issuer và loại token; kiểm tra khóa tương thích.
- **Dùng khóa của issuer khác.** Tách JWKS cache và kiểm tra issuer/audience độc lập.
- **Fail open khi JWKS endpoint lỗi.** Nếu không có khóa tin cậy để xác minh, từ chối token hoặc trả lỗi tạm thời.

Kid giúp chọn khóa phù hợp trong JWKS, nhưng độ tin cậy đến từ issuer và nguồn khóa đã được xác minh. Bên xác minh cần ràng buộc JWKS với đúng issuer, kiểm tra loại/mục đích/thuật toán của khóa, refresh có giới hạn khi gặp kid chưa biết và hỗ trợ key rotation có giai đoạn chuyển tiếp. Nếu vẫn không tìm thấy khóa phù hợp hoặc chữ ký không hợp lệ, token phải bị từ chối. Cách làm này cho phép hệ thống cập nhật khóa bình thường mà vẫn chống việc token tự chỉ định nguồn khóa, nhầm lẫn giữa issuer và tấn công DoS qua kid.
