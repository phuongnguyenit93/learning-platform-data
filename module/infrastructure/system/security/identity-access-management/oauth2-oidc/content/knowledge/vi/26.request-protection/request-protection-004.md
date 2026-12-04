# Authorization response issuer và phòng chống mix-up

Một ứng dụng OAuth 2.0 hoặc OpenID Connect có thể kết nối với nhiều authorization server (AS), chẳng hạn đăng nhập bằng tài khoản doanh nghiệp hoặc tài khoản đối tác. Khi nhiều AS cùng trả authorization response về một callback URL, client phải biết chính xác response đến từ AS nào trước khi gửi authorization code đến token endpoint.

Nếu client nhầm AS, nó có thể gửi code hoặc credential đến token endpoint sai. Đây là nhóm tấn công *authorization server mix-up*. Kẻ tấn công có thể lợi dụng sự nhầm lẫn để lấy authorization code, access token hoặc làm sai lệch luồng đăng nhập. OAuth 2.0 Authorization Server Issuer Identification (RFC 9207) bổ sung tham số `iss` trong authorization response để client kiểm tra issuer của response. Một cách phòng vệ khác là dùng redirect URI riêng cho từng AS, sao cho callback URL tự xác định nguồn phát hành response.

## 1. Bối cảnh: một client, nhiều authorization server

Một client có thể hỗ trợ nhiều nhà cung cấp danh tính hoặc nhiều hệ thống cấp quyền. Ví dụ, ứng dụng quản lý nhân sự cho phép nhân viên đăng nhập qua AS của công ty và khách hàng đăng nhập qua AS của đối tác. Cả hai AS có thể dùng cùng một callback URL của ứng dụng.

Ở thời điểm bắt đầu authorization request, client biết AS mà nó định sử dụng. Client đã chọn issuer, authorization endpoint, token endpoint và bộ khóa tin cậy tương ứng từ cấu hình hoặc metadata đã xác minh. Sau khi trình duyệt quay về, client phải giữ được mối liên hệ này.

Một giao dịch authorization nên lưu ngữ cảnh ở phía client:

- Issuer đã chọn và định danh cấu hình AS.
- Authorization endpoint và token endpoint tương ứng.
- Redirect URI đã gửi trong request.
- Giá trị `state` dùng để liên kết response với giao dịch.
- PKCE code verifier và code challenge.
- OIDC `nonce` nếu request có yêu cầu xác thực.
- Thời điểm tạo, thời hạn và trạng thái đã sử dụng của giao dịch.

Không nên chọn token endpoint dựa trên một URL tùy ý do response, trình duyệt hoặc người dùng gửi về. Client phải đối chiếu response với giao dịch đã tạo trước đó.

## 2. Authorization server mix-up là gì?

Mix-up xảy ra khi client hỗ trợ nhiều AS nhưng không xác định chắc chắn AS nào đã tạo authorization response. Client có thể nhận code từ một AS rồi gửi code đó đến token endpoint của AS khác.

Một kịch bản minh họa:

1. Client hỗ trợ AS đáng tin cậy A và AS độc hại B. Client dùng chung callback URI cho cả hai.
2. Kẻ tấn công khiến giao dịch đăng nhập đi qua B, hoặc kiểm soát cách client lựa chọn AS.
3. B chuyển tiếp hoặc sắp xếp một luồng authorization để người dùng thực sự xác thực tại A.
4. Authorization code do A phát hành được đưa về callback URI chung.
5. Client không có thông tin đáng tin cậy để phân biệt response của A với response mà nó nghĩ đến từ B.
6. Client chọn token endpoint của B theo ngữ cảnh sai và gửi code đến đó.

Nếu B nhận được code hoặc các thông tin cần thiết để đổi code, nó có thể tìm cách lấy token hoặc chuyển tiếp code đến endpoint khác. Hậu quả phụ thuộc cách client và AS triển khai, nhưng cốt lõi là client đã mất ranh giới tin cậy giữa các AS.

Sơ đồ rút gọn:

```mermaid
sequenceDiagram
    participant U as User browser
    participant C as OAuth client
    participant B as Malicious AS B
    participant A as Trusted AS A

    C->>U: Redirect authorization request
    U->>B: Authorization request
    B->>A: Forward or arrange authorization flow
    A->>U: Return authorization response with code
    U->>C: Callback to shared redirect URI
    Note over C: Client cannot identify the actual issuer
    C->>B: Send code to wrong token endpoint
    Note over B: Code or token may be exposed
```

Điểm yếu không nằm ở việc code có chữ ký hay không. Authorization code là credential ngắn hạn được dùng tại token endpoint; client phải biết AS nào có quyền đổi code đó. Nếu định tuyến code sai, các kiểm tra chữ ký JWT sau này không thể đảo ngược việc credential đã bị gửi nhầm nơi.

## 3. Tham số issuer `iss` trong authorization response

RFC 9207 định nghĩa tham số `iss` để authorization server nhận diện issuer của authorization response. AS hỗ trợ cơ chế này thêm `iss` vào authorization response gửi về client, bao gồm response thành công và response lỗi theo định dạng giao thức.

Ví dụ response thành công:

```http
HTTP/1.1 302 Found
Location: https://client.example/callback?
  code=SplxlOBeZQQYbYS6WxSbIA
  &state=af0ifjsldkj
  &iss=https%3A%2F%2Fas.example
```

Ví dụ response lỗi:

```text
https://client.example/callback?
  error=access_denied
  &state=af0ifjsldkj
  &iss=https%3A%2F%2Fas.example
```

Giá trị `iss` là issuer identifier của AS, thường khớp với trường `issuer` trong metadata của AS. Client phải so sánh giá trị nhận được với issuer đã chọn khi tạo authorization request. Việc so sánh phải chính xác theo định danh issuer đã cấu hình; không dùng kiểm tra chuỗi con, tên hiển thị, domain gần giống hoặc so sánh lỏng.

Ví dụ:

- Issuer đã chọn: `https://login.example.com/tenant-a`
- Issuer response: `https://login.example.com/tenant-a` → khớp.
- Issuer response: `https://login.example.com/tenant-b` → không khớp.
- Issuer response: `https://login.example.com.attacker.invalid/tenant-a` → không khớp.

Không tự chuẩn hóa URI theo cách làm thay đổi issuer identifier. Hãy dùng đúng quy tắc so sánh của giao thức và giá trị issuer từ metadata tin cậy.

### 3.1. Client phải kiểm tra trước khi đổi code

Khi callback nhận `iss`, client so sánh nó với issuer đã lưu trong giao dịch authorization. Nếu không khớp, thiếu tham số trong trường hợp client yêu cầu cơ chế issuer identification, hoặc response không thuộc giao dịch đang chờ, client phải hủy giao dịch và không gửi code đến token endpoint.

Không được lấy `iss` mới nhận làm chỉ dẫn để tự động tải metadata hoặc đổi token tại một issuer chưa được tin cậy. Tham số response là dữ liệu để xác nhận lựa chọn trước đó, không phải cơ chế đăng ký một AS mới.

### 3.2. AS phải công bố khả năng hỗ trợ

Authorization server hỗ trợ issuer identification cần công bố khả năng qua metadata bằng thuộc tính `authorization_response_iss_parameter_supported` với giá trị boolean `true`. Client có thể dùng metadata để xác định AS có hỗ trợ tham số này hay không.

Metadata và issuer phải được lấy qua kênh tin cậy, thường là HTTPS, và phải được ràng buộc với issuer dự kiến. Nếu metadata không cho biết hỗ trợ, client không nên tự giả định AS sẽ luôn trả `iss`.

## 4. Dùng redirect URI riêng cho từng issuer

Một cách phòng vệ khác là đăng ký callback URI riêng cho mỗi AS. Callback được chọn từ trước khi gửi authorization request và ánh xạ cố định đến issuer tương ứng.

Ví dụ:

| Authorization server | Redirect URI đã đăng ký |
|---|---|
| AS A | `https://client.example/callback/as-a` |
| AS B | `https://client.example/callback/as-b` |

Khi request được gửi đến A, client dùng callback `/callback/as-a`. Khi response quay về đường dẫn này, client biết giao dịch thuộc A và chỉ dùng token endpoint đã lưu cho A. Response quay về `/callback/as-b` được xử lý theo cấu hình B.

Cách này có thể dùng khi AS chưa hỗ trợ RFC 9207. Redirect URI riêng chỉ có tác dụng khi việc ánh xạ callback với issuer được cấu hình cố định và kiểm tra nghiêm ngặt. Không để tham số query, header tùy ý hoặc dữ liệu người dùng quyết định callback thuộc AS nào.

Client phải đăng ký redirect URI đầy đủ với AS và so khớp chính xác khi nhận response. Không dùng wildcard rộng hoặc open redirect để chuyển response giữa các callback. Nếu nhiều đường dẫn callback cùng trỏ vào một handler, handler vẫn phải giữ thông tin issuer gắn với từng đường dẫn và giao dịch.

RFC 9700 (OAuth 2.0 Security Best Current Practice) khuyến nghị client nhiều AS dùng issuer identification hoặc redirect URI riêng cho từng issuer để phòng mix-up. Hai cơ chế này có thể được kết hợp để tăng khả năng phát hiện cấu hình sai.

## 5. Vai trò của `state`, PKCE và OIDC `nonce`

Các cơ chế bảo vệ authorization request thường được dùng cùng nhau, nhưng chúng giải quyết những vấn đề khác nhau.

| Cơ chế | Mục đích chính | Có tự xác định đúng AS không? |
|---|---|---|
| `state` | Liên kết response với giao dịch client khởi tạo; chống CSRF khi được tạo và kiểm tra đúng | Không, trừ khi client ràng buộc state với issuer và kiểm tra ngữ cảnh đó |
| PKCE | Ràng buộc authorization code với code verifier do client giữ; giảm nguy cơ code interception | Không |
| OIDC `nonce` | Liên kết ID token với authentication request và chống phát lại ID token | Không thay thế issuer identification trong authorization response |
| Authorization response `iss` | Xác nhận AS đã tạo authorization response | Có |
| Redirect URI riêng | Phân biệt AS qua callback URI đã chọn trước | Có, nếu ánh xạ được cố định và xác minh nghiêm ngặt |

### 5.1. Ràng buộc `state` với issuer

Client nên tạo `state` ngẫu nhiên, khó đoán và lưu phía server cùng thông tin giao dịch. Khi callback đến, client tìm đúng giao dịch theo state, kiểm tra state chưa dùng, chưa hết hạn và lấy issuer dự kiến từ bản ghi đó.

Không nên mã hóa issuer vào state rồi tin ngay giá trị sau khi giải mã nếu không có bảo vệ toàn vẹn và ràng buộc giao dịch. Lưu state opaque trỏ đến bản ghi phía server thường dễ kiểm soát hơn. Nếu state được ký hoặc mã hóa, vẫn cần xác minh và kiểm tra thời hạn, client, redirect URI cùng trạng thái sử dụng.

### 5.2. PKCE không giải quyết nhầm issuer

PKCE tạo code verifier bí mật ngẫu nhiên và gửi code challenge trong authorization request. Khi đổi code, client gửi verifier để AS xác minh. Cơ chế này bảo vệ code khỏi một số kiểu chặn bắt và phát lại.

Tuy nhiên, PKCE không cho client biết authorization response đến từ AS nào. Nếu client đã chọn sai token endpoint, nó vẫn có thể gửi code và verifier đến endpoint sai. Do đó, client cần xác minh issuer hoặc dùng redirect URI riêng trước khi đổi code; PKCE tiếp tục bảo vệ code trong luồng đổi token.

### 5.3. OIDC `nonce` không thay thế `iss` response

Trong OIDC, client gửi `nonce` và kiểm tra giá trị này trong ID token. Việc này ràng buộc ID token với authentication request và giúp chống replay. Nhưng nếu client gửi authorization code đến token endpoint sai, nonce không ngăn được việc code bị gửi nhầm nơi trước đó.

Sau khi đổi code, client vẫn phải xác minh ID token, bao gồm `iss`, `aud`, chữ ký, `exp`, `nonce` nếu request đã gửi và các điều kiện OIDC khác. Đây là lớp xác minh token sau trao đổi; nó không thay thế kiểm tra issuer trong authorization response trước khi trao đổi.

## 6. Quy trình xử lý response an toàn

Một client nhiều AS nên quản lý từng authorization request như một giao dịch có trạng thái. Mẫu xử lý:

1. Chọn AS từ danh sách issuer tin cậy, dựa trên cấu hình hoặc lựa chọn đã được kiểm soát.
2. Lấy metadata và endpoint của AS đó; xác minh issuer khớp cấu hình.
3. Tạo `state`, PKCE verifier/challenge và OIDC `nonce` nếu dùng OIDC.
4. Lưu bản ghi giao dịch gồm issuer dự kiến, endpoint, redirect URI, state, verifier, nonce và thời hạn.
5. Gửi authorization request đến đúng authorization endpoint.
6. Khi callback đến, xác định giao dịch bằng state hoặc callback URI riêng.
7. Kiểm tra response issuer `iss` khớp issuer dự kiến; nếu không khớp hoặc thiếu trong trường hợp bắt buộc, hủy giao dịch.
8. Kiểm tra response thành công hay lỗi; không đổi code nếu response không hợp lệ.
9. Chỉ gửi code đến token endpoint đã lưu trong bản ghi giao dịch.
10. Xác minh token response và ID token theo profile OAuth/OIDC.
11. Đánh dấu state và giao dịch đã dùng, xóa dữ liệu tạm khi hoàn tất.

Sơ đồ xử lý:

```mermaid
flowchart TD
    A[Chọn issuer tin cậy] --> B[Lưu giao dịch: issuer, state, PKCE, nonce]
    B --> C[Redirect đến authorization endpoint]
    C --> D[Nhận callback]
    D --> E[Khớp state hoặc callback URI riêng]
    E --> F{Issuer response khớp?}
    F -- Không --> X[Hủy giao dịch, không đổi code]
    F -- Có --> G{Response có code hợp lệ?}
    G -- Không --> H[Xử lý authorization error]
    G -- Có --> I[Đổi code tại token endpoint đã lưu]
    I --> J[Xác minh token và ID token]
    J --> K[Đánh dấu giao dịch đã dùng]
```

Việc lưu token endpoint trong bản ghi giao dịch rất quan trọng. Nếu client chỉ lưu state nhưng sau callback lại đọc một endpoint toàn cục có thể bị thay đổi theo response, nó có thể vẫn định tuyến code sai.

## 7. Ví dụ pseudocode cho callback

Đoạn pseudocode sau minh họa thứ tự kiểm tra. Các hàm lưu trữ và xác minh là khái niệm; triển khai cần dùng thư viện OAuth/OIDC đã được kiểm chứng.

```text
handleAuthorizationCallback(params):
    transaction = transactionStore.findByState(params.state)

    if transaction is missing:
        reject("unknown or expired authorization transaction")

    if transaction.used or transaction.expired:
        reject("authorization transaction already consumed")

    if transaction.issuerIdentificationRequired:
        if params.iss is missing:
            reject("missing authorization response issuer")

    if params.iss exists and params.iss != transaction.expectedIssuer:
        transactionStore.markFailed(transaction.id)
        reject("authorization response issuer mismatch")

    if callbackUri != transaction.expectedRedirectUri:
        reject("unexpected redirect URI")

    if params.error exists:
        transactionStore.markCompletedWithError(transaction.id)
        handleAuthorizationError(params.error)
        return

    if params.code is missing:
        reject("missing authorization code")

    tokens = tokenClient.exchange(
        endpoint = transaction.tokenEndpoint,
        code = params.code,
        redirectUri = transaction.expectedRedirectUri,
        codeVerifier = transaction.pkceVerifier
    )

    validateTokenResponse(tokens, transaction)
    transactionStore.markConsumed(transaction.id)
    return tokens
```

Một số điểm cần chú ý:

- State phải được dùng một lần. Hai callback đồng thời không được cùng đổi một code hoặc tạo hai phiên.
- Nếu callback bị lỗi issuer, client không được thử token endpoint còn lại để “xem endpoint nào nhận code”.
- Nếu response là lỗi như `access_denied`, client vẫn phải xác minh state và issuer trước khi kết thúc giao dịch.
- Nếu token endpoint timeout sau khi nhận code, không tự động gửi code đến AS khác. Việc retry phải theo quy tắc của token endpoint và trạng thái code; authorization code thường chỉ dùng một lần.
- Không ghi authorization code, PKCE verifier, access token hoặc ID token nguyên văn vào log.

## 8. Các lỗi triển khai thường gặp

| Lỗi | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| Dùng chung callback cho nhiều AS nhưng không xác minh issuer | Client không biết response đến từ AS nào | Dùng RFC 9207 hoặc redirect URI riêng |
| Chọn token endpoint theo `iss` nhận về mà không đối chiếu | Kẻ tấn công có thể khiến client dùng endpoint ngoài dự kiến | So sánh với issuer đã lưu trong giao dịch |
| Chỉ kiểm tra `state` ngẫu nhiên | State chống CSRF nhưng không tự xác nhận issuer | Ràng buộc state với bản ghi giao dịch và issuer |
| Cho rằng PKCE chống mọi kiểu mix-up | PKCE bảo vệ code interception, không xác định AS | Kết hợp PKCE với issuer identification hoặc redirect URI riêng |
| Chỉ kiểm tra `iss` trong ID token sau khi đổi code | Code có thể đã bị gửi đến token endpoint sai | Kiểm tra response issuer trước khi đổi code |
| Chấp nhận issuer gần giống hoặc so sánh chuỗi con | Có thể nhầm domain hoặc tenant | So sánh chính xác issuer identifier |
| Tự khám phá metadata từ issuer không tin cậy trong response | Có thể tạo SSRF hoặc tin một AS giả | Chỉ dùng issuer trong danh sách tin cậy và metadata đã xác minh |
| Bỏ qua issuer trong authorization error response | Lỗi cũng có thể đến từ sai AS | Xác minh state và issuer trước khi xử lý lỗi |
| Dùng callback wildcard hoặc open redirect | Response có thể bị chuyển đến nơi khác | Đăng ký redirect URI cụ thể và so khớp chính xác |

## 9. Kiểm thử phòng chống mix-up

Kiểm thử cần xác nhận client từ chối response sai issuer trước khi gửi code hoặc credential đến token endpoint.

Các tình huống nên có:

- Cấu hình hai issuer tin cậy và cùng dùng một redirect URI; response có `iss` đúng phải được chấp nhận.
- Gửi response với `iss` của AS khác; xác nhận client hủy giao dịch và không gọi token endpoint.
- Gửi response thiếu `iss` khi cấu hình yêu cầu issuer identification; xác nhận client từ chối.
- Gửi issuer có domain giống nhưng khác host, path hoặc tenant; xác nhận so sánh chính xác.
- Gửi authorization error response với issuer sai; xác nhận không bỏ qua kiểm tra issuer vì response không có code.
- Gửi state sai, state hết hạn hoặc state đã dùng; xác nhận không đổi code.
- Cấu hình AS không hỗ trợ RFC 9207; xác nhận callback riêng xác định đúng issuer.
- Gửi callback đến đường dẫn của AS khác; xác nhận handler từ chối giao dịch.
- Thay đổi metadata hoặc token endpoint sau khi request bắt đầu; xác nhận callback vẫn dùng endpoint đã lưu và được tin cậy cho giao dịch.
- Mô phỏng token endpoint timeout; xác nhận client không gửi code hoặc verifier sang AS khác.
- Kiểm tra log, trace và lỗi để bảo đảm không lộ code, verifier hoặc token.

Có thể ghi metric cho số response issuer mismatch, thiếu issuer, state không hợp lệ, callback sai URI và lỗi token exchange. Log cần có mã tương quan và định danh issuer đã cấu hình, không chứa authorization code hoặc token. Sự kiện mismatch nên được xem là tín hiệu bảo mật cần điều tra, nhất là khi xuất hiện lặp lại từ cùng một client hoặc nguồn.

## 10. Nguyên tắc cần nhớ

- Mix-up là lỗi nhầm authorization server trong client hỗ trợ nhiều AS; hậu quả có thể là gửi code hoặc token đến endpoint sai.
- RFC 9207 thêm `iss` vào authorization response để client xác nhận issuer đã tạo response.
- Client phải so sánh `iss` với issuer đã chọn và lưu trong giao dịch trước khi đổi code.
- Nếu AS không hỗ trợ issuer identification, dùng redirect URI riêng cho từng issuer với ánh xạ cố định.
- `state`, PKCE và OIDC `nonce` giải quyết các mục tiêu khác; không cơ chế nào tự thay thế kiểm tra issuer response.
- Authorization error response cũng cần được ràng buộc với giao dịch và issuer.
- Token endpoint phải lấy từ cấu hình/metadata tin cậy đã gắn với giao dịch, không lấy từ response không được xác minh.
- Khi issuer không khớp, thiếu trong trường hợp bắt buộc hoặc callback không đúng, hãy hủy giao dịch và không thử endpoint khác.
- Kiểm thử cả response thành công, response lỗi, timeout và callback đến sai đường dẫn.

Một client an toàn phải duy trì được liên kết từ issuer đã chọn, qua authorization request và callback, đến đúng token endpoint dùng để đổi code.

