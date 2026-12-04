# Không tự thiết kế cơ chế ký hoặc parser token

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, ta phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, sau đó áp dụng authorization code, PKCE, scope, access token và ID token cho ứng dụng web, mobile và dịch vụ. Bài này tập trung vào một nguyên tắc khi xử lý JWT và JWKS: hãy dùng thư viện JOSE/JWT đã được kiểm chứng để phân tích, ký, xác minh và giải mã token. Việc tự viết thuật toán ký, xử lý byte, parser hoặc quy tắc xác minh rất dễ tạo ra lỗi bảo mật khó nhận biết.

Các nguyên tắc trong bài áp dụng cho mọi ngôn ngữ và nền tảng. Ví dụ dùng thuật ngữ và giả mã chung; cách gọi API cụ thể phụ thuộc thư viện của từng hệ sinh thái.

## Vì sao không nên tự xây dựng cơ chế token?

JWT (JSON Web Token) là định dạng gọn để mang một tập claim dưới dạng JSON. Một JWT thường gặp được biểu diễn bằng JWS, gồm header, payload và chữ ký, ngăn cách bằng dấu chấm. Header và payload được mã hóa Base64URL để truyền thuận tiện; cách mã hóa này **không phải mã hóa bí mật**. Người nhận có thể đọc payload mà không cần khóa. Chữ ký giúp phát hiện token bị sửa và xác thực nguồn phát hành khi được kiểm tra đúng cách.

JWE là định dạng JOSE dùng để mã hóa nội dung nhằm bảo vệ tính bí mật. Không nên suy luận rằng mọi JWT đều được mã hóa hoặc mọi token có ba phần đều an toàn. Cần biết hệ thống đang phát hành loại token nào và thư viện đang xử lý JWS hay JWE.

Tự cài đặt Base64URL, ghép chuỗi header/payload, tính HMAC, gọi hàm băm hoặc so sánh chữ ký có thể dẫn đến các lỗi như xử lý sai byte, so sánh không an toàn, chấp nhận thuật toán ngoài dự kiến, bỏ qua kiểm tra claim hoặc giải mã nhầm định dạng. Parser tự viết còn có thể hiểu khác thư viện ở các trường hợp biên như JSON trùng khóa, kiểu dữ liệu không hợp lệ, padding, encoding và cấu trúc token lỗi.

Một lỗi nghiêm trọng khác là coi việc đọc được payload như bằng chứng token hợp lệ. Hàm `decode` hoặc thao tác parse thường chỉ giúp đọc dữ liệu. Nó không chứng minh chữ ký đúng, token đến từ issuer đáng tin cậy, hay token được cấp cho dịch vụ hiện tại. Không sử dụng claim từ token chưa xác minh để quyết định quyền truy cập.

## Chọn và sử dụng thư viện đã được kiểm chứng

Chọn thư viện JOSE/JWT có lịch sử bảo trì rõ ràng, hỗ trợ tiêu chuẩn đang dùng, có bản vá bảo mật, tài liệu về cách xác minh và cơ chế kiểm thử. Kiểm tra phiên bản, tình trạng bảo trì, cảnh báo bảo mật và cách thư viện xử lý lỗi. Ưu tiên thư viện được cộng đồng hoặc nhà cung cấp nền tảng sử dụng rộng rãi; không chọn chỉ vì API ngắn hoặc ví dụ trên mạng dễ sao chép.

Thư viện nên đảm nhiệm các công việc nhạy cảm sau:

- Phân tích cấu trúc JWS/JWE và JSON theo chuẩn, đồng thời từ chối token sai định dạng.
- Thực hiện thuật toán mật mã và xác minh chữ ký theo cách triển khai đã được kiểm chứng.
- Hạn chế thuật toán được chấp nhận theo cấu hình của ứng dụng.
- Hỗ trợ chọn khóa từ JWKS, kiểm tra thời hạn và áp dụng quy tắc xác minh claim.
- Trả lỗi rõ ràng khi chữ ký, khóa, thuật toán hoặc claim không hợp lệ.

Ứng dụng vẫn phải cấu hình đúng chính sách. Thư viện không thể tự biết issuer, audience, loại token, scope hoặc mức độ tin cậy phù hợp với hệ thống của bạn.

## Hiểu vai trò của JWKS và khóa ký

JWKS (JSON Web Key Set) là tập hợp các khóa được biểu diễn theo định dạng JWK. Với mô hình ký bất đối xứng, authorization server giữ khóa riêng để ký token; resource server lấy khóa công khai tương ứng để xác minh chữ ký. Endpoint JWKS thường được công bố qua metadata OIDC của issuer bằng trường `jwks_uri`.

Các trường thường gặp gồm:

| Trường | Ý nghĩa và cách sử dụng |
|---|---|
| `kid` | Định danh khóa. Thư viện dùng nó để chọn khóa phù hợp trong JWKS. |
| `kty` | Loại khóa, chẳng hạn RSA hoặc EC. |
| `use` | Mục đích sử dụng khóa, thường là `sig` cho ký/xác minh. |
| `alg` | Thuật toán gắn với khóa nếu nhà phát hành công bố trường này. Ứng dụng vẫn cần danh sách thuật toán được phép riêng. |
| `n`, `e` | Thành phần công khai của khóa RSA. |
| `crv`, `x`, `y` | Đường cong và tọa độ công khai của khóa EC. |

JWKS công khai phục vụ xác minh nên chỉ chứa thông tin khóa công khai. Không đưa khóa riêng hoặc bí mật HMAC vào endpoint công khai. Khóa riêng phải được bảo vệ bằng cơ chế quản lý khóa phù hợp, chẳng hạn KMS hoặc HSM, với quyền truy cập tối thiểu và quy trình luân chuyển rõ ràng.

Ứng dụng cần lấy `jwks_uri` từ cấu hình issuer đáng tin cậy hoặc metadata OIDC đã được xác minh qua HTTPS. Không lấy URL tải khóa tùy ý từ header token, chẳng hạn `jku` hoặc `x5u`, rồi gọi ra mạng. Cách làm đó có thể biến dịch vụ xác minh token thành điểm truy cập URL nội bộ hoặc tải khóa do kẻ tấn công kiểm soát. Header token là dữ liệu đầu vào chưa đáng tin cho đến khi xác minh thành công.

`kid` chỉ là gợi ý chọn khóa trong tập khóa đã tin cậy. Không dùng giá trị `kid` làm đường dẫn file, câu truy vấn tùy ý hoặc URL. Nếu không tìm thấy khóa tương ứng, hoặc có nhiều khóa phù hợp mà thư viện không thể chọn một cách chắc chắn, phải từ chối token và ghi nhận sự kiện phù hợp.

## Xác minh token theo chính sách của ứng dụng

Quy trình an toàn có hai phần: xác minh chữ ký bằng khóa phù hợp, sau đó kiểm tra claim theo mục đích sử dụng của token. Chữ ký hợp lệ vẫn chưa đủ để cấp quyền.

1. Xác định loại token và issuer mà endpoint chấp nhận. Cấu hình issuer, audience và loại token từ nguồn tin cậy.
2. Đọc header bằng thư viện để lấy thông tin cần thiết như `kid` và `alg`, nhưng chưa tin các giá trị đó.
3. Chỉ cho phép tập thuật toán đã cấu hình trước. Không chấp nhận `none`, không để token tự quyết định thuật toán và không trộn lẫn cách xử lý khóa đối xứng với khóa bất đối xứng.
4. Dùng resolver của thư viện để tìm khóa trong JWKS thuộc issuer đã cấu hình. Xác minh chữ ký bằng thư viện.
5. Chỉ sau khi chữ ký hợp lệ, kiểm tra claim và áp dụng chính sách quyền truy cập.
6. Nếu bất kỳ bước bắt buộc nào thất bại, từ chối token. Không chuyển sang chế độ bỏ qua xác minh để hệ thống tiếp tục hoạt động.

Các claim quan trọng cần xem xét:

| Claim | Cách kiểm tra |
|---|---|
| `iss` | Phải khớp chính xác issuer mà ứng dụng tin cậy. Không chấp nhận issuer bất kỳ chỉ vì chữ ký hợp lệ. |
| `aud` | Phải chứa định danh của API hoặc client dự kiến nhận token. Token dành cho dịch vụ khác không được dùng thay thế. |
| `exp` | Token phải còn hạn tại thời điểm xử lý. Chính sách của ứng dụng nên yêu cầu thời hạn rõ ràng. |
| `nbf` | Nếu có, chỉ chấp nhận token từ thời điểm này trở đi; cân nhắc sai lệch đồng hồ nhỏ và có giới hạn. |
| `iat` | Kiểm tra thời điểm phát hành hợp lý; có thể giới hạn tuổi token theo chính sách. |
| `sub` | Xác định chủ thể trong phạm vi issuer. Không mặc định `sub` có ý nghĩa toàn cục giữa các issuer. |
| `scope` hoặc `roles` | Đối chiếu quyền cần thiết cho thao tác cụ thể. Chữ ký hợp lệ không tự cấp mọi quyền. |
| `jti` | Dùng khi hệ thống cần định danh token hoặc triển khai cơ chế chống phát lại; không tự giả định claim này luôn tồn tại. |

Với OIDC ID token, client còn phải kiểm tra audience là `client_id` của mình và kiểm tra `nonce` nếu đã gửi nonce trong yêu cầu xác thực. Khi ID token có nhiều audience, cần áp dụng quy tắc `azp` theo đặc tả OIDC. Các quy tắc này phụ thuộc loại token và luồng OIDC; không áp dụng máy móc một bộ kiểm tra cho mọi JWT.

Access token và ID token có mục đích khác nhau. Access token đại diện quyền truy cập tài nguyên và được resource server kiểm tra theo audience, scope hoặc quyền tương ứng. ID token cung cấp thông tin về kết quả xác thực cho OIDC client. Không dùng ID token làm access token để gọi API. OAuth 2.0 cũng cho phép access token dạng opaque; trong trường hợp đó resource server phải dùng cơ chế xác minh/introspection mà authorization server hỗ trợ, thay vì cố parse token như JWT.

Ví dụ dưới đây mô tả luồng gọi thư viện ở mức khái niệm, không phải API của một package cụ thể:

```text
issuer = cấu_hình_issuer_đáng_tin_cậy
keyResolver = thư_viện.tạoResolverJWKS(
    jwksUri = issuer.metadata.jwks_uri,
    cachePolicy = chính_sách_cache_có_giới_hạn
)

claims = thư_viện.verifyAndValidate(
    token,
    keyResolver,
    allowedAlgorithms = ["RS256", "ES256"],
    expectedIssuer = issuer.id,
    expectedAudience = "https://api.example.test/orders",
    requiredClaims = ["iss", "sub", "aud", "exp", "iat"]
)

authorize(claims, requiredScope = "orders:read")
```

Tên hàm và cấu trúc tham số chỉ nhằm minh họa. Khi triển khai, hãy dùng đúng API xác minh của thư viện đã chọn và đọc tài liệu về mặc định bảo mật của phiên bản đó. Nếu thư viện tách riêng bước parse và verify, chỉ dùng kết quả parse chưa xác minh để định tuyến đến bước xác minh; không dùng nó để cấp quyền.

## Quản lý cache và luân chuyển khóa

Issuer có thể thay khóa ký trong quá trình vận hành. Một đợt luân chuyển an toàn thường công bố khóa công khai mới trong JWKS trước khi bắt đầu ký bằng khóa mới. Trong khoảng chuyển tiếp, JWKS có thể chứa cả khóa cũ và khóa mới để các token đã phát hành vẫn được xác minh. Sau khi token ký bằng khóa cũ hết hạn và khoảng chuyển tiếp kết thúc, issuer mới gỡ khóa cũ.

Resource server nên dùng cache JWKS theo chính sách có giới hạn, tôn trọng header cache hợp lý và có cách làm mới khóa khi gặp `kid` chưa biết. Cần tránh tải JWKS liên tục theo mỗi request hoặc để một loạt token với `kid` ngẫu nhiên gây bão truy vấn. Có thể giới hạn tần suất refresh, gộp các lần refresh đồng thời và chỉ tải từ `jwks_uri` đã tin cậy. Không giữ khóa cũ vô thời hạn; thời gian cache phải cân bằng giữa khả năng sẵn sàng và tốc độ thu hồi khóa.

Nếu endpoint JWKS tạm thời không truy cập được, hành vi phải theo chính sách đã thiết kế. Ứng dụng có thể tiếp tục xác minh bằng khóa đã cache còn hiệu lực trong giới hạn cho phép. Với `kid` chưa biết mà không thể tải tập khóa mới, phải từ chối token đó. Không chấp nhận chữ ký không xác minh chỉ vì dịch vụ khóa đang lỗi.

## Những lỗi thường gặp và cách phòng tránh

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ decode payload rồi tin claim | Kẻ tấn công có thể tự tạo payload với quyền giả. | Luôn xác minh chữ ký và claim bằng thư viện trước khi sử dụng dữ liệu. |
| Chấp nhận thuật toán theo header mà không giới hạn | Có thể dẫn đến thuật toán yếu, `none` hoặc nhầm lẫn loại khóa. | Cấu hình allowlist thuật toán phù hợp với issuer và loại khóa. |
| Chỉ kiểm tra chữ ký, bỏ qua `iss` hoặc `aud` | Token hợp lệ của hệ thống khác có thể bị dùng sai nơi. | Kiểm tra issuer và audience chính xác cho từng dịch vụ. |
| Tải khóa theo URL trong token | Có thể tạo SSRF hoặc tin khóa do bên ngoài kiểm soát. | Chỉ lấy JWKS từ metadata/cấu hình issuer đáng tin cậy. |
| Dùng ID token để gọi API | Nhầm mục đích token và bỏ qua chính sách access token. | Kiểm tra đúng loại token, audience và scope ở từng thành phần. |
| Cache khóa quá lâu hoặc refresh không giới hạn | Khóa bị thu hồi vẫn được tin cậy, hoặc endpoint JWKS bị quá tải. | Đặt TTL, giới hạn refresh và thiết kế quy trình xoay khóa. |
| Ghi nguyên token vào log | Token có thể bị lộ và bị sử dụng lại. | Che token; chỉ ghi mã tương quan, issuer, `kid` và mã lỗi cần thiết. |

## Kiểm thử hành vi xác minh

Kiểm thử cần bao gồm cả token hợp lệ và token bị sửa đổi. Dùng token và khóa thử nghiệm riêng, không đưa token thật hoặc khóa riêng vào mã nguồn, log hay bộ dữ liệu kiểm thử dùng chung.

- Token có chữ ký hợp lệ, issuer và audience đúng, còn hạn phải được chấp nhận nếu scope đáp ứng yêu cầu.
- Thay đổi một byte trong payload hoặc chữ ký phải khiến xác minh thất bại.
- Token hết hạn, có `nbf` ở tương lai, sai issuer hoặc sai audience phải bị từ chối.
- Thuật toán ngoài allowlist, `alg: none`, kiểu khóa không phù hợp hoặc chữ ký sai phải bị từ chối.
- `kid` không tồn tại phải kích hoạt quy trình refresh có giới hạn; nếu vẫn không có khóa thì token bị từ chối.
- Trong đợt xoay khóa, token mới và token cũ chỉ được chấp nhận trong khoảng thời gian chính sách cho phép.
- Với OIDC, kiểm thử audience, nonce và các điều kiện bổ sung của ID token; với API, kiểm thử scope hoặc quyền truy cập.
- Token malformed, thiếu claim bắt buộc hoặc chứa kiểu dữ liệu bất thường phải được xử lý như đầu vào không hợp lệ, không làm lộ stack trace hay bí mật.

## Quy trình áp dụng trong hệ thống

Khi tích hợp một issuer mới, nhóm phát triển nên xác định trước issuer và audience, loại token mà mỗi endpoint chấp nhận, thuật toán được phép, nguồn JWKS, chính sách cache, thời hạn token và cách xử lý khi khóa thay đổi. Sau đó cấu hình thư viện dùng chung tại ranh giới xác thực của ứng dụng. Các API nghiệp vụ nhận kết quả xác minh đã chuẩn hóa và thực hiện kiểm tra quyền theo scope hoặc vai trò.

Trong hệ thống nhiều dịch vụ, mỗi resource server phải xác minh audience của chính mình và chỉ cấp quyền cần thiết. Không chuyển tiếp token đến dịch vụ khác nếu token không được phát hành cho dịch vụ đó; khi cần gọi dịch vụ tiếp theo, dùng cơ chế cấp token phù hợp như token exchange hoặc luồng ủy quyền đã được thiết kế. Giữ token qua TLS, giới hạn nơi lưu trữ, tránh đưa token vào URL và không ghi token vào log.

Nguyên tắc xuyên suốt là để thư viện chuẩn xử lý định dạng và mật mã, còn ứng dụng chịu trách nhiệm xác định ai được tin cậy, token dành cho ai và token cho phép hành động nào. Cách phân chia này giúp việc xác minh JWT/JWKS nhất quán giữa ứng dụng web, mobile backend và dịch vụ, đồng thời giảm nguy cơ lỗi mật mã do tự triển khai.
