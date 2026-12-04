# Authorization server mix-up

Một OAuth 2.0 client có thể hỗ trợ đăng nhập qua nhiều authorization server (AS), chẳng hạn identity provider của doanh nghiệp, nhà cung cấp danh tính bên ngoài hoặc nhiều tenant. Mỗi AS có issuer, authorization endpoint, token endpoint, signing keys và policy riêng. Nếu client không giữ được mối liên hệ giữa giao dịch đăng nhập ban đầu và AS đã khởi tạo giao dịch, client có thể gửi authorization code hoặc token đến nhầm server. Đây là **authorization server mix-up**.

Mix-up là lỗi ranh giới tin cậy ở phía client. Kẻ tấn công lợi dụng việc client hỗ trợ nhiều AS và xử lý callback thiếu ràng buộc để làm client nhầm response của AS này với response của AS khác. Hậu quả có thể là authorization code, PKCE verifier hoặc client credential bị gửi đến token endpoint không đáng tin cậy; client cũng có thể chấp nhận token được phát hành bởi issuer khác với issuer mà người dùng đã chọn.

Cách phòng vệ cốt lõi là ràng buộc mọi bước của một authorization transaction với **một issuer đã được tin cậy từ trước**: discovery metadata, authorization endpoint, redirect URI, response issuer, token endpoint và issuer của token. Client phải xác định đúng AS trước khi gửi authorization code đến token endpoint. Kiểm tra issuer trong ID token sau khi đổi code là quá muộn để ngăn việc code đã bị gửi đến nhầm server.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, bài học này xem xét threat model cho OAuth 2.0 và OpenID Connect (OIDC) client đa issuer. Nội dung áp dụng cho ứng dụng web, mobile, desktop và dịch vụ nói chung; không phụ thuộc Java, Spring hoặc Spring Security.

## Các thành phần và ranh giới tin cậy

Một client đa issuer có thể kết nối đến nhiều AS. Mỗi AS có thể phục vụ một nhóm người dùng hoặc tenant riêng.

| Thành phần | Vai trò | Dữ liệu cần ràng buộc |
| --- | --- | --- |
| OAuth/OIDC client | Khởi tạo authorization request, nhận callback, đổi code và xác minh token. | Issuer được chọn, client ID, redirect URI, state, PKCE verifier và token endpoint. |
| Honest AS | Authorization server hợp lệ mà client được phép sử dụng. | Issuer, authorization endpoint, token endpoint, JWKS URI và policy. |
| Malicious AS | AS do attacker kiểm soát hoặc AS không được client tin cậy. | Không được trở thành nguồn token/key hợp lệ chỉ vì response được gửi đến callback của client. |
| Browser/user-agent | Chuyển người dùng giữa client và AS, trả authorization response về redirect URI. | Callback phải được liên kết với đúng transaction và issuer. |
| Resource server | Nhận access token và bảo vệ API. | Issuer, audience, chữ ký/introspection, thời hạn và scope. |
| Metadata/JWKS endpoint | Cung cấp thông tin endpoint và public keys cho issuer. | URL phải đến từ issuer đã được onboarding và xác minh. |

Ranh giới quan trọng nằm giữa các issuer. Một client có thể tin cậy AS A và AS B, nhưng không có nghĩa mọi response đến cùng callback đều có thể được xử lý giống nhau. Token của AS A không được gửi đến token endpoint của AS B; JWKS của AS A không được dùng để xác minh token của AS B; client ID và redirect URI cũng có thể khác nhau theo issuer.

## Authorization server mix-up xảy ra như thế nào?

Giả sử một ứng dụng hỗ trợ hai issuer:

- AS A là identity provider hợp lệ của tổ chức.
- AS M là một AS độc hại do attacker kiểm soát hoặc được attacker dùng để thao túng luồng đăng nhập.

Client tạo authorization request cho một issuer, nhưng khi callback quay về, client không xác định chắc chắn response thuộc issuer nào. Nếu client quyết định token endpoint dựa trên một trạng thái toàn cục, một tham số không đáng tin cậy hoặc một lựa chọn issuer bị ghi đè, client có thể gửi code đến token endpoint sai.

Một kịch bản khái quát:

1. Client hỗ trợ cả AS A và AS M.
2. Người dùng bắt đầu đăng nhập qua AS A.
3. Attacker điều khiển luồng browser hoặc lợi dụng cấu hình callback để đưa client vào trạng thái nhầm lẫn về issuer.
4. Callback mang authorization code được client xử lý như thể thuộc AS M.
5. Client gửi code đến token endpoint của AS M.
6. AS M nhận được code mà client không có cơ chế ràng buộc issuer đủ mạnh để ngăn việc gửi nhầm.

Tùy cấu hình và loại client, hậu quả có thể là lộ authorization code, PKCE verifier hoặc client authentication material; hoặc client nhận token từ issuer không đúng và dùng token đó như kết quả đăng nhập hợp lệ. Kịch bản cụ thể phụ thuộc cách client lựa chọn endpoint và cách AS xử lý code.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Client đa issuer
    participant A as AS A hợp lệ
    participant M as AS M độc hại
    U->>C: Chọn đăng nhập
    C->>A: Authorization request dự định đến AS A
    Note over C: Client không ràng buộc response với issuer của transaction
    A-->>U: Authorization response / code
    U-->>C: Callback quay về client
    Note over C: Client nhầm issuer hoặc dùng endpoint sai
    C->>M: Gửi code đến token endpoint của AS M
    M-->>C: Response do AS M kiểm soát
~~~

Sơ đồ mô tả rủi ro ở mức khái quát. Điểm thất bại là client gửi authorization code đến token endpoint trước khi xác định response thuộc đúng issuer. Không cần giả định mọi AS độc hại đều có thể đổi code của AS khác; việc gửi credential hoặc verifier đến một endpoint không tin cậy đã là một sự cố bảo mật.

## Tại sao đây là lỗi nghiêm trọng?

Authorization code là credential ngắn hạn, dùng một lần và gắn với client/redirect URI. Tuy nhiên, nếu client tự gửi code cùng PKCE verifier đến token endpoint do attacker kiểm soát, client đã chuyển cả code và bằng chứng cần để đổi code sang bên không đáng tin cậy. Với confidential client, nếu client gửi client secret hoặc assertion đến token endpoint sai, thông tin xác thực client cũng có thể bị lộ.

Các tác động có thể gồm:

- **Code disclosure:** authorization code bị gửi đến AS không đúng.
- **Verifier disclosure:** PKCE verifier bị gửi cùng code đến endpoint độc hại.
- **Client credential disclosure:** confidential client có thể gửi secret hoặc client assertion đến token endpoint sai.
- **Issuer confusion:** client tạo session cục bộ dựa trên danh tính từ issuer không được kỳ vọng.
- **Account mix-up:** tài khoản hoặc tenant không đúng được gắn với phiên ứng dụng.
- **Token substitution:** client hoặc backend sử dụng token từ issuer/resource không đúng ngữ cảnh.
- **Audit ambiguity:** sự kiện đăng nhập ghi nhận sai issuer, tenant hoặc danh tính.

Mức độ ảnh hưởng phụ thuộc vào quyền của client, token được phát hành và dữ liệu mà ứng dụng truy cập. Với ứng dụng doanh nghiệp đa tenant, nhầm issuer có thể dẫn đến truy cập dữ liệu tenant sai hoặc gắn một danh tính bên ngoài vào tài khoản nội bộ.

## Vì sao PKCE, state và nonce riêng lẻ chưa đủ?

PKCE, state và nonce là các kiểm soát quan trọng nhưng xử lý những rủi ro khác nhau.

| Kiểm soát | Bảo vệ chính | Không tự giải quyết |
| --- | --- | --- |
| PKCE | Ràng buộc authorization code với verifier của transaction ban đầu; giảm code interception. | Không tự xác định client đang nói chuyện với issuer nào nếu client gửi code và verifier đến nhầm token endpoint. |
| state | Liên kết callback với transaction đang chờ và giảm CSRF/unsolicited response. | Không tự chứng minh response đến từ issuer được chọn nếu client không lưu và kiểm tra issuer binding. |
| OIDC nonce | Liên kết ID token với authentication request và giảm replay ID token. | Được kiểm tra sau token exchange; không ngăn client gửi code đến nhầm token endpoint. |
| Redirect URI chính xác | Giới hạn nơi AS được phép trả authorization response. | Một callback dùng chung cho nhiều issuer vẫn cần xác định response thuộc issuer nào. |
| Client authentication | Xác thực confidential client với token endpoint. | Không bảo vệ nếu client gửi credential đến endpoint độc hại hoặc endpoint bị chọn sai. |
| ID token issuer check | Xác minh issuer phát hành ID token sau khi nhận token. | Có thể quá muộn nếu code/verifier/client credential đã được gửi đến token endpoint sai. |

PKCE vẫn cần được bật cho public clients và nên dùng S256. Nhưng không được coi PKCE là giải pháp duy nhất cho mix-up. Client phải xác minh issuer của authorization response hoặc dùng redirect URI riêng biệt theo issuer, rồi mới gửi code đến token endpoint đã ràng buộc.

## Ràng buộc issuer trong toàn bộ authorization transaction

Mỗi lần đăng nhập cần một transaction record độc lập. Ngay khi người dùng chọn issuer, client phải lưu issuer đó cùng metadata và endpoint đã xác minh.

Một record tham khảo:

~~~json
{
  "transaction_id": "opaque-random-id",
  "issuer": "https://login.example.org/",
  "client_id": "web-client-a",
  "authorization_endpoint": "https://login.example.org/authorize",
  "token_endpoint": "https://login.example.org/token",
  "jwks_uri": "https://login.example.org/jwks",
  "redirect_uri": "https://app.example.org/callback/issuer-a",
  "state": "random-state-value",
  "code_verifier": "high-entropy-verifier",
  "nonce": "random-oidc-nonce",
  "created_at": "2026-12-04T10:00:00Z",
  "expires_at": "2026-12-04T10:10:00Z",
  "status": "pending"
}
~~~

Đây là cấu trúc minh họa. Có thể không cần lưu tất cả endpoint nếu client có cấu hình bất biến theo issuer; nhưng token endpoint dùng để đổi code phải được xác định từ cấu hình/metadata tin cậy của transaction, không lấy từ callback hoặc token chưa xác minh.

Các ràng buộc cần giữ:

- Issuer được chọn phải nằm trong danh sách issuer đã được onboarding hoặc được chấp thuận theo policy.
- Authorization endpoint và token endpoint phải đến từ metadata của đúng issuer hoặc cấu hình quản trị tin cậy.
- Client ID và redirect URI phải khớp registration dành cho issuer đó.
- State, PKCE verifier và nonce phải được tạo mới cho từng transaction.
- Callback phải tìm đúng transaction, kiểm tra issuer và consume một lần.
- Token response và ID token phải được xác minh theo issuer đã lưu.
- Khi transaction hết hạn hoặc thất bại, xóa dữ liệu tạm và không tái sử dụng verifier.

Không dùng một biến global như currentIssuer/currentTokenEndpoint cho mọi lần đăng nhập. Hai transaction đồng thời có thể thuộc hai issuer khác nhau; trạng thái của chúng phải độc lập.

## Xác minh issuer trong authorization response theo RFC 9207

RFC 9207 định nghĩa authorization response issuer identification. AS có thể thêm tham số iss vào authorization response để client biết issuer đã tạo response.

Ví dụ response:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.org/callback?
  code=AUTHORIZATION_CODE&
  state=RANDOM_STATE&
  iss=https%3A%2F%2Flogin.example.org%2F
~~~

Client phải so sánh giá trị iss trong response với issuer đã lưu trong transaction. So sánh phải chính xác theo quy tắc issuer, bao gồm scheme, host, path và dấu slash nếu có; không tự chuẩn hóa theo cách làm hai issuer khác nhau trở thành giống nhau.

Quy trình:

1. Client tạo transaction với issuer đã chọn.
2. Client lấy authorization endpoint từ metadata đã xác minh của issuer đó.
3. Client gửi authorization request kèm state và PKCE challenge.
4. AS trả callback có code/error, state và tham số issuer nếu hỗ trợ RFC 9207.
5. Client tìm transaction bằng state.
6. Client xác minh iss response khớp chính xác issuer đã lưu.
7. Chỉ khi kiểm tra thành công, client mới dùng token endpoint đã lưu trong transaction để đổi code.
8. Sau token exchange, client tiếp tục xác minh chữ ký và claim token, gồm issuer và audience.

Kiểm tra iss phải diễn ra trước token request. Nếu issuer không khớp hoặc thiếu trong trường hợp client yêu cầu RFC 9207, client từ chối callback và không gửi code/verifier đến bất kỳ token endpoint nào.

Authorization response có thể là success hoặc error. Nếu response có tham số iss, client cần xác minh nó trước khi xử lý kết quả. Không xử lý error callback như một ngoại lệ được miễn kiểm tra state/issuer.

## Dùng redirect URI riêng cho từng issuer

Một biện pháp khác là đăng ký redirect URI khác nhau cho từng AS. Ví dụ:

| Issuer | Redirect URI đã đăng ký |
| --- | --- |
| AS A | https://app.example.org/callback/issuer-a |
| AS B | https://app.example.org/callback/issuer-b |

Khi callback đến path dành cho AS A, client chỉ tra cứu transaction thuộc AS A và chỉ dùng token endpoint của AS A. Không dùng cùng một callback path cho mọi issuer nếu không có cơ chế issuer identification đáng tin cậy.

Redirect URI riêng cần được kiểm tra chính xác:

- Scheme phải đúng, ưu tiên HTTPS cho web redirect.
- Host và port phải khớp registration.
- Path phải đúng issuer/transaction route.
- Không cho phép wildcard rộng hoặc redirect tùy ý.
- Không chấp nhận callback có userinfo hoặc cấu trúc URI ngoài profile.
- Không suy issuer chỉ từ một path do người dùng có thể tự sửa; path phải gắn với registration và transaction đang chờ.

RFC 9207 issuer response và redirect URI riêng theo issuer là hai phương án phòng vệ được dùng để phân biệt AS. Client nên triển khai theo yêu cầu của profile và provider, có thể dùng kết hợp khi cần tăng độ chắc chắn.

## Discovery metadata và nguồn endpoint đáng tin cậy

OIDC Discovery và OAuth Authorization Server Metadata giúp client lấy endpoint của issuer. Tuy nhiên, discovery không tự tạo ra trust. Client cần biết issuer nào được phép sử dụng trước khi lấy metadata.

Quy trình an toàn:

1. Nhận issuer từ cấu hình quản trị, tenant onboarding hoặc danh sách provider đã được phê duyệt.
2. Kiểm tra issuer có trong allowlist/policy và có định dạng hợp lệ.
3. Lấy metadata của issuer qua HTTPS theo quy tắc discovery tương ứng.
4. Kiểm tra trường issuer trong metadata khớp chính xác issuer đã chọn.
5. Lấy authorization_endpoint, token_endpoint, jwks_uri và các endpoint cần thiết từ metadata đã xác minh.
6. Kiểm tra endpoint dùng HTTPS và đáp ứng policy host/network.
7. Lưu metadata hoặc cấu hình endpoint gắn với issuer.
8. Khởi tạo transaction mới bằng đúng endpoint đã lưu.

Không nhận URL metadata/JWKS/token endpoint từ authorization response hoặc JWT header. Không cho một người dùng nhập issuer tùy ý rồi backend tự tải metadata từ bất kỳ host nào mà không có onboarding, allowlist và bảo vệ SSRF. Nếu ứng dụng hỗ trợ dynamic issuer, phải có quy trình kiểm tra domain, tenant ownership, TLS, redirect và địa chỉ IP private/internal.

### Không dùng iss chưa xác minh để tự chọn token endpoint

Trong callback, client nhận tham số iss hoặc code. Client chỉ dùng iss để **so sánh** với issuer đã gắn transaction; không dùng nó để tự động discovery một issuer mới rồi gửi code đến token endpoint vừa tìm thấy. Nếu response khai báo issuer khác với transaction, từ chối.

Tương tự, không giải mã ID token chưa xác minh rồi dùng claim iss để quyết định endpoint. Việc chọn issuer và token endpoint phải xảy ra trước callback, dựa trên cấu hình tin cậy.

## Xử lý callback và đổi code đúng thứ tự

Thứ tự kiểm tra là yếu tố quyết định. Client không nên gửi code đi rồi mới kiểm tra response thuộc issuer nào.

~~~mermaid
flowchart TD
    A[Người dùng chọn issuer đã tin cậy] --> B[Discovery và xác minh metadata]
    B --> C[Tạo transaction: issuer, state, verifier, nonce]
    C --> D[Gửi authorization request đến endpoint của issuer]
    D --> E[Nhận callback]
    E --> F[Tìm transaction theo state]
    F --> G{Transaction hợp lệ và chưa dùng?}
    G -- Không --> X[Từ chối callback]
    G -- Có --> H{Response iss khớp issuer?}
    H -- Không --> X
    H -- Có --> I[Kiểm tra redirect URI riêng theo issuer]
    I --> J[Consume transaction một lần]
    J --> K[Gửi code đến token endpoint đã lưu]
    K --> L[Xác minh token và issuer]
    L --> M[Tạo session ứng dụng]
~~~

Nếu dùng redirect URI riêng, bước xác minh route phải kiểm tra callback đúng URI gắn với transaction. Nếu dùng RFC 9207, xác minh tham số issuer. Client không được bỏ qua cả hai cơ chế trong một ứng dụng đa issuer.

Token endpoint phải lấy từ transaction/configuration tin cậy. Không lấy từ iss, jku, x5u, URL trong query hoặc tham số callback không được kiểm tra.

## PKCE, client authentication và token endpoint

Với Authorization Code Flow, PKCE bảo vệ code khỏi bị ứng dụng khác chặn và đổi nếu không có verifier. Nhưng trong mix-up, client có thể tự gửi code cùng verifier đến token endpoint sai. Vì vậy:

- Luôn dùng PKCE cho public clients và ưu tiên cho mọi client theo best practice hiện hành.
- Dùng S256; không fallback xuống plain chỉ vì một issuer không hỗ trợ.
- Gắn verifier với đúng transaction và issuer.
- Chỉ gửi verifier sau khi callback đã vượt qua kiểm tra state, issuer và redirect URI.
- Token endpoint được chọn từ metadata/cấu hình tin cậy của issuer đã khởi tạo transaction.
- Confidential client chỉ gửi client authentication đến token endpoint đã xác minh; không gửi secret/assertion đến endpoint lấy từ callback.
- Nếu token endpoint có thay đổi ngoài metadata đã xác minh, dừng flow và xử lý như cấu hình/issuer compromise.

Client authentication chứng minh client với AS. Nó không thay thế issuer binding và không làm endpoint độc hại trở nên an toàn.

## Kiểm tra token sau token exchange

Sau khi đổi code đúng token endpoint, client vẫn cần xác minh token. Với OIDC ID token, các kiểm tra chính gồm:

- Chữ ký hợp lệ theo thuật toán được phép và JWKS của issuer đã lưu.
- iss khớp issuer của transaction.
- aud chứa client ID mong đợi.
- azp được kiểm tra khi áp dụng, đặc biệt khi có nhiều audience.
- exp, iat, nbf được kiểm tra theo profile.
- nonce khớp giá trị đã lưu trong transaction nếu request gửi nonce.
- Các claim bắt buộc khác của OIDC flow được thỏa mãn.

Với OAuth access token, resource server xác minh token theo audience/resource, issuer, chữ ký hoặc introspection, thời hạn và scope. Không dùng ID token làm access token để gọi API.

Việc kiểm tra iss trong ID token là bắt buộc nhưng không thay thế kiểm tra issuer trong authorization response trước token exchange. Nếu code đã bị gửi đến AS độc hại, kiểm tra ID token sau đó không thể thu hồi thông tin đã tiết lộ cho endpoint đó.

## Multi-issuer và multi-tenant: cô lập trạng thái

Client hỗ trợ nhiều tenant cần tách transaction, token cache và metadata theo issuer. Không dùng tên miền email hoặc display name làm bằng chứng issuer. Cần có mapping tenant/provider được quản trị và xác minh.

Một cache key tham khảo:

~~~text
(trusted_issuer, client_id, tenant_id, resource, configuration_version)
~~~

Một transaction key tham khảo:

~~~text
(state) -> {
  issuer,
  client_id,
  redirect_uri,
  token_endpoint,
  code_verifier,
  nonce,
  expires_at,
  status
}
~~~

Các nguyên tắc:

- Mỗi transaction chỉ thuộc một issuer.
- State ngẫu nhiên và không dùng lại.
- Token cache phân vùng theo issuer, subject, tenant và resource.
- Không dùng khóa JWKS của issuer này để xác minh token issuer khác.
- Callback của transaction đã hoàn tất hoặc hết hạn phải bị từ chối.
- Một issuer bị lỗi hoặc bị disable không được làm client tự chuyển code sang issuer khác.
- Nếu tenant đổi identity provider, cần kết thúc transaction đang chờ theo policy và bắt đầu flow mới.

## Dynamic issuer và nguy cơ SSRF

Một số ứng dụng cho phép người dùng nhập domain tổ chức để tìm identity provider. Tính năng này tiện lợi nhưng tạo thêm bề mặt tấn công: attacker có thể nhập host nội bộ, địa chỉ loopback, metadata endpoint cloud hoặc URL chuyển hướng đến mạng riêng.

Nếu hỗ trợ dynamic issuer:

- Chỉ chấp nhận scheme HTTPS và host hợp lệ theo policy.
- Áp dụng allowlist domain, domain verification hoặc quy trình admin approval.
- Chặn loopback, link-local, private IP và địa chỉ nội bộ theo policy network.
- Kiểm soát DNS rebinding và redirect khi tải metadata/JWKS.
- Giới hạn response size, timeout, redirect count và content type.
- Không gửi client secret, authorization code hoặc token đến endpoint trước khi issuer được xác minh.
- Không tự động tin issuer chỉ vì domain chứa tên tổ chức hoặc email domain khớp.

Một lựa chọn an toàn hơn là onboarding issuer ở cấp tenant bởi quản trị viên, xác minh metadata rồi lưu cấu hình tin cậy. User login chỉ chọn trong danh sách đã được duyệt.

## Error handling và fail closed

Nếu client không xác định được issuer của callback, không có transaction tương ứng hoặc metadata không khớp, phải từ chối flow. Không tự đoán issuer hoặc gửi code đến endpoint dự phòng.

| Tình huống | Hành vi phù hợp |
| --- | --- |
| Response iss khớp issuer đã lưu | Tiếp tục sau khi state/redirect URI và transaction đều hợp lệ. |
| Response iss khác issuer transaction | Từ chối; không gửi code hoặc verifier đến token endpoint. |
| Response thiếu iss trong khi client yêu cầu RFC 9207 | Từ chối callback. |
| Dùng redirect URI riêng nhưng callback đến route issuer khác | Từ chối và ghi nhận sự kiện mix-up nghi vấn. |
| State không tồn tại hoặc đã dùng | Từ chối; không đổi code. |
| Metadata issuer không khớp cấu hình | Từ chối onboarding/flow; không dùng endpoint metadata đó. |
| Token endpoint thay đổi ngoài cấu hình đã xác minh | Dừng flow và yêu cầu xác minh lại cấu hình. |
| JWKS endpoint không truy cập được và không có khóa cache phù hợp | Không chấp nhận token chưa xác minh; trả lỗi tạm thời. |
| ID token có iss khác issuer transaction | Từ chối authentication response. |
| Token request timeout | Không retry mù quáng code đến endpoint khác; xử lý trạng thái không xác định theo policy. |
| Authorization server trả error callback | Kiểm tra state và issuer trước khi xử lý lỗi. |

Fail closed không có nghĩa mọi lỗi phải hiển thị thông báo kỹ thuật cho người dùng. Có thể hiển thị lỗi đăng nhập chung, đồng thời ghi audit event không chứa credential để đội vận hành điều tra.

## Logging và phát hiện mix-up

Log cần đủ thông tin để xác định transaction đã dùng issuer nào và endpoint nào, nhưng không lưu credential.

Nên ghi:

- Transaction correlation ID.
- Issuer alias hoặc issuer URL đã được cấu hình.
- Client ID và tenant ID ở mức cần thiết.
- Redirect URI route/identifier.
- Kết quả so sánh issuer response.
- Endpoint configuration version.
- Lý do từ chối như state mismatch, issuer mismatch, unknown issuer hoặc metadata mismatch.
- Thời điểm và kết quả token exchange ở mức trạng thái, không ghi payload.

Không ghi authorization code, PKCE verifier, access token, refresh token, ID token, client secret, client assertion hoặc cookie. Không ghi toàn bộ callback URL nếu nó chứa code/state hoặc thông tin nhạy cảm.

Các tín hiệu cần theo dõi:

- Tăng đột biến issuer mismatch.
- Callback đến sai redirect route.
- Một transaction có nhiều callback hoặc state replay.
- Metadata issuer thay đổi bất thường.
- Token endpoint host không khớp cấu hình đã lưu.
- Nhiều lần yêu cầu discovery từ host mới hoặc private IP.
- Token response có issuer/audience không khớp transaction.

Khi phát hiện dấu hiệu mix-up, dừng transaction liên quan, không thử endpoint khác để hoàn tất đăng nhập. Điều tra issuer configuration, redirect registration và callback routing trước khi cho phép người dùng thử lại.

## Ví dụ cấu hình an toàn cho hai issuer

Một client hỗ trợ hai provider có thể lưu cấu hình được quản trị:

| Thuộc tính | Provider A | Provider B |
| --- | --- | --- |
| Trusted issuer | https://login.a.example/ | https://identity.b.example/ |
| Authorization endpoint | Metadata A đã xác minh | Metadata B đã xác minh |
| Token endpoint | Metadata A đã xác minh | Metadata B đã xác minh |
| JWKS URI | Metadata A đã xác minh | Metadata B đã xác minh |
| Redirect URI | https://app.example.org/cb/a | https://app.example.org/cb/b |
| Client registration | Client ID A | Client ID B |

Khi người dùng chọn Provider A, client tạo transaction gắn issuer A và redirect URI A. Khi callback đến, client xác minh state, route/issuer response rồi đổi code tại token endpoint A. Cùng lúc, một transaction Provider B có thể tồn tại độc lập với state và verifier riêng.

Không dùng một callback path chung rồi suy issuer từ email người dùng, tên tenant chưa xác minh hoặc một tham số do browser gửi mà không đối chiếu transaction. Không dùng token endpoint B làm fallback nếu endpoint A timeout.

## Pseudocode kiểm tra mix-up

Pseudocode dưới đây mô tả thứ tự kiểm tra, không phải API của một thư viện cụ thể:

~~~text
function begin_authorization(trusted_issuer):
    config = load_verified_issuer_config(trusted_issuer)
    require(config.enabled)
    require(config.issuer == trusted_issuer)

    transaction = {
        issuer: config.issuer,
        authorization_endpoint: config.authorization_endpoint,
        token_endpoint: config.token_endpoint,
        client_id: config.client_id,
        redirect_uri: config.redirect_uri,
        state: secure_random_state(),
        code_verifier: secure_random_verifier(),
        nonce: secure_random_nonce(),
        status: "pending"
    }

    save_transaction(transaction)

    redirect_to_authorization_endpoint(
        transaction.authorization_endpoint,
        client_id = transaction.client_id,
        redirect_uri = transaction.redirect_uri,
        state = transaction.state,
        code_challenge = S256(transaction.code_verifier),
        code_challenge_method = "S256",
        nonce = transaction.nonce
    )


function handle_authorization_response(response):
    transaction = find_pending_transaction(response.state)
    require(transaction exists and not expired(transaction))
    require(consume_once(transaction.state))

    require_exact_redirect_uri(
        response.callback_uri,
        transaction.redirect_uri
    )

    if issuer_parameter_required:
        require(response.iss exists)
        require_exact_issuer(response.iss, transaction.issuer)

    if response.error exists:
        finish_with_authorization_error(response.error)
        cleanup(transaction)
        return

    token_response = post_to(
        transaction.token_endpoint,
        code = response.code,
        client_id = transaction.client_id,
        redirect_uri = transaction.redirect_uri,
        code_verifier = transaction.code_verifier
    )

    verify_id_token(
        token_response.id_token,
        trusted_issuer = transaction.issuer,
        expected_audience = transaction.client_id,
        expected_nonce = transaction.nonce
    )

    create_application_session()
    cleanup(transaction)
~~~

Trong triển khai thật, cần kiểm tra issuer và redirect route trước khi gửi code. Việc consume transaction phải nguyên tử để callback không thể được xử lý lặp. Nếu callback không hợp lệ, không chuyển code sang endpoint khác để thử lại.

## Kịch bản kiểm thử bảo mật

Kiểm thử phải xác nhận client từ chối callback thuộc sai issuer trước khi gửi token request.

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Hai issuer hợp lệ, callback A có iss của A | Transaction A tiếp tục và code chỉ được gửi đến token endpoint A. |
| Callback A có iss của B | Từ chối trước token request; không gửi code/verifier đến B. |
| Callback không có iss khi RFC 9207 được yêu cầu | Từ chối trước token request. |
| Callback đến redirect route của issuer khác | Từ chối. |
| State không khớp transaction | Từ chối; không gọi token endpoint. |
| State đã được dùng | Từ chối callback lặp. |
| Metadata issuer không khớp issuer cấu hình | Từ chối issuer configuration. |
| Token endpoint trong callback bị sửa | Bỏ qua endpoint không tin cậy; dùng endpoint đã lưu hoặc từ chối. |
| JWKS URI do JWT header cung cấp | Không truy cập URL đó; dùng JWKS của issuer đã xác minh. |
| OIDC ID token có issuer khác | Từ chối authentication response. |
| Hai transaction của hai issuer chạy đồng thời | Mỗi callback dùng đúng state, verifier, endpoint và redirect URI của nó. |
| Attacker gửi nhiều issuer lạ | Rate limit/onboarding policy ngăn discovery tùy ý và SSRF. |
| Token endpoint của issuer đúng timeout | Không fallback sang token endpoint của issuer khác. |
| Error callback từ AS | Vẫn kiểm tra state và issuer trước khi xử lý error. |
| Log được kiểm tra | Không chứa code, verifier, token, secret hoặc callback URL nhạy cảm. |

Một kiểm thử quan trọng là quan sát outbound request: khi issuer mismatch, client không được phát sinh bất kỳ token request nào. Chỉ kiểm tra giao diện hiển thị lỗi là chưa đủ; cần xác minh hành vi mạng và audit event.

## Bảng kiểm triển khai

| Nhóm | Câu hỏi cần xác nhận |
| --- | --- |
| Issuer onboarding | Issuer có được cấu hình hoặc phê duyệt trước khi discovery không? |
| Metadata | Metadata có lấy qua HTTPS và trường issuer khớp chính xác không? |
| Endpoint binding | Authorization/token/JWKS endpoint có gắn với đúng issuer transaction không? |
| Transaction | Mỗi flow có issuer, state, verifier, nonce và redirect URI riêng không? |
| Response issuer | Có xác minh iss theo RFC 9207 trước token request không? |
| Redirect URI | Có redirect URI riêng theo issuer hoặc cơ chế issuer identification tương đương không? |
| Token endpoint | Có tuyệt đối tránh lấy endpoint từ callback/JWT header không? |
| PKCE | Có dùng S256 và chỉ gửi verifier sau khi issuer/callback hợp lệ không? |
| Client authentication | Secret/assertion có chỉ gửi đến token endpoint đã xác minh không? |
| OIDC | ID token có kiểm tra issuer, audience, chữ ký, thời hạn và nonce không? |
| Multi-tenant | Transaction/cache có cô lập theo issuer và tenant không? |
| Dynamic issuer | Có allowlist/domain verification và chống SSRF/DNS rebinding không? |
| Error handling | Issuer mismatch/missing state có fail closed trước token exchange không? |
| Observability | Có log correlation ID và issuer mismatch mà không ghi credential không? |
| Testing | Có kiểm thử xác nhận không có outbound token request khi issuer sai không? |

## Những lỗi thiết kế thường gặp

- **Dùng một callback chung mà không nhận diện issuer.** Dùng RFC 9207 issuer response hoặc redirect URI riêng theo issuer.
- **Chọn token endpoint theo tham số callback.** Chỉ dùng endpoint đã gắn với issuer trong transaction và metadata đã xác minh.
- **Chỉ kiểm tra issuer trong ID token.** Kiểm tra authorization response trước token exchange; ID token check là lớp tiếp theo.
- **Cho rằng PKCE tự ngăn mọi mix-up.** PKCE không giúp nếu chính client gửi code và verifier đến endpoint độc hại.
- **Dùng state thay cho issuer binding.** State liên kết transaction; cần so sánh issuer response hoặc redirect route.
- **Dùng một biến currentIssuer cho nhiều lần đăng nhập.** Mỗi transaction phải có record độc lập.
- **Tự discovery issuer do người dùng nhập.** Onboard/allowlist và chống SSRF trước khi tải metadata.
- **Dùng JWKS của issuer khác khi không tìm thấy kid.** Không chuyển nguồn khóa giữa issuer.
- **Fallback sang token endpoint khác khi timeout.** Dừng flow; không gửi code đến endpoint thay thế.
- **Gửi client secret đến endpoint chưa xác minh.** Chỉ xác thực confidential client với token endpoint tin cậy.
- **Bỏ qua kiểm tra issuer trên error response.** Kiểm tra state và issuer trước khi xử lý cả success lẫn error.
- **Ghi callback URL đầy đủ vào log.** Loại code, state và dữ liệu nhạy cảm khỏi log.

Authorization server mix-up xảy ra khi client đa issuer không giữ được ranh giới giữa các authorization server trong một authorization transaction. Cách phòng vệ là onboarding issuer đáng tin cậy, xác minh metadata, ràng buộc endpoint với transaction, kiểm tra iss trong authorization response theo RFC 9207 hoặc dùng redirect URI riêng theo issuer, rồi mới gửi code đến token endpoint. PKCE, state, nonce và kiểm tra ID token vẫn cần thiết nhưng mỗi cơ chế giải quyết một phần khác nhau. Client chỉ nên tạo session sau khi response và token được xác minh theo đúng issuer đã chọn.
