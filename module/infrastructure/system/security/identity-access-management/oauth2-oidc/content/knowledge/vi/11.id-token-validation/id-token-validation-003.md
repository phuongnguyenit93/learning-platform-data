# Kiểm tra `iss`, `aud` và `azp` theo điều kiện của OIDC

Khi một ứng dụng nhận ID token từ OpenID Provider, nó phải xác minh token được phát hành bởi đúng issuer và dành cho đúng client. Ba claim `iss`, `aud` và `azp` giúp kiểm tra ba khía cạnh khác nhau: **ai phát hành token, token dành cho những đối tượng nhận nào, và client nào là bên được ủy quyền sử dụng token**. Nếu bỏ qua các kiểm tra này, ứng dụng có thể chấp nhận một ID token hợp lệ về chữ ký nhưng được phát hành cho hệ thống khác, từ issuer khác hoặc cho một bên không mong đợi.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung bài áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay một framework cụ thể.

## 1. Vì sao phải kiểm tra `iss`, `aud` và `azp`?

ID token là JWT do OpenID Provider phát hành để truyền kết quả xác thực người dùng cho OIDC client (Relying Party). Một ID token có thể có chữ ký hợp lệ nhưng vẫn không được phép dùng trong ứng dụng đang nhận nó.

Ví dụ, một tổ chức có hai ứng dụng:

- `client_id=planner-web`: ứng dụng quản lý công việc.
- `client_id=expense-portal`: ứng dụng quản lý chi phí.

Cả hai ứng dụng có thể tin cùng một OpenID Provider. Nếu `expense-portal` nhận ID token được phát hành cho `planner-web`, chữ ký vẫn có thể hợp lệ vì cùng issuer ký. Tuy nhiên, token không được phát hành cho `expense-portal`, nên ứng dụng phải từ chối. Kiểm tra chữ ký mà bỏ qua audience sẽ làm mất ranh giới giữa các client.

Ba claim có vai trò riêng:

| Claim | Câu hỏi | Kiểm tra cốt lõi |
|---|---|---|
| `iss` (issuer) | Ai đã phát hành ID token? | Giá trị phải khớp chính xác issuer mà client đã cấu hình và tin cậy. |
| `aud` (audience) | Token được phát hành cho đối tượng nhận nào? | Phải chứa `client_id` của OIDC client đang xác minh token. |
| `azp` (authorized party) | Client nào là bên được ủy quyền sử dụng token? | Nếu xuất hiện, cần kiểm tra theo OIDC; thông thường phải bằng `client_id`. Đặc biệt cần xem xét khi `aud` có nhiều giá trị. |

Có thể ghi nhớ ngắn gọn: `iss` xác định nguồn phát hành; `aud` xác định người nhận; `azp` xác định bên được ủy quyền. Không claim nào thay thế việc xác minh chữ ký, thời hạn, nonce hoặc các điều kiện OIDC khác.

## 2. `iss`: xác minh đúng OpenID Provider

`iss` là issuer identifier của OpenID Provider đã phát hành ID token. Khi cấu hình OIDC, client cần có một issuer tin cậy, thường được lấy từ cấu hình tích hợp hoặc được xác minh trong quy trình onboarding nhà cung cấp.

Theo OIDC Core, giá trị `iss` trong ID token phải khớp chính xác với issuer identifier mà client mong đợi. Việc so khớp là chính xác theo chuỗi, có phân biệt chữ hoa/thường; client không tự ý chuẩn hóa URL trước khi so sánh.

Ví dụ, client đã cấu hình issuer:

```text
https://login.example.test/tenant-a
```

Các giá trị sau không được tự động coi là tương đương:

```text
https://login.example.test/tenant-a/
https://LOGIN.example.test/tenant-a
https://login.example.test/tenant-b
https://other-idp.example.test/tenant-a
```

Khác biệt dấu `/` cuối, chữ hoa/thường, path hoặc hostname đều có thể biểu thị issuer khác. Client không được xóa dấu `/`, đổi hostname, hoặc suy luận hai issuer là một chỉ vì chúng trỏ đến cùng hạ tầng.

### Lấy issuer từ đâu?

Client nên bắt đầu từ issuer đã được cấu hình và tin cậy. Nếu dùng OIDC Discovery, client tải metadata qua HTTPS từ địa chỉ discovery gắn với issuer đã biết, xác minh chứng thư/hostname và kiểm tra trường `issuer` trong metadata khớp chính xác issuer cấu hình. Sau đó client sử dụng các endpoint và JWKS URL theo metadata đã được xác minh.

Không lấy `iss` từ ID token chưa xác minh rồi dùng giá trị đó để tự động khám phá endpoint hoặc tải khóa từ một máy chủ tùy ý. Cách làm này cho phép token do kẻ tấn công tạo ra định hướng client đến issuer hoặc JWKS không đáng tin. Với ứng dụng hỗ trợ nhiều issuer, cần một danh sách issuer được phép hoặc một quy trình xác minh issuer độc lập trước khi xử lý giao dịch.

### Vì sao issuer mismatch nguy hiểm?

Issuer mismatch có thể xuất hiện trong các tình huống:

- Client chấp nhận token từ một IdP khác có khóa hoặc tài khoản cùng tên.
- Ứng dụng nhiều tenant nhầm token của tenant này sang tenant khác.
- Client bị tấn công issuer mix-up khi giao dịch với nhiều Authorization Server.
- Cấu hình discovery trỏ sai môi trường, ví dụ staging thay vì production.
- Kẻ tấn công gửi token hợp lệ từ một issuer mà ứng dụng không định tin cậy.

Ngay cả khi `sub` hoặc email trong token giống với tài khoản nội bộ, issuer không khớp vẫn phải làm token bị từ chối. Danh tính OIDC cần được hiểu trong phạm vi issuer; cùng một `sub` ở hai issuer khác nhau không mặc nhiên là cùng một người.

## 3. `aud`: kiểm tra ID token có dành cho client này không

`aud` là audience claim, xác định một hoặc nhiều đối tượng nhận mà ID token được phát hành cho. Theo OIDC Core, `aud` phải chứa OAuth 2.0 `client_id` của Relying Party đang xác minh ID token.

Ví dụ client đang xác minh có:

```text
client_id = planner-web
```

Các trường hợp:

| Giá trị `aud` trong ID token | Kết quả kiểm tra cho `planner-web` |
|---|---|
| `"planner-web"` | Đạt kiểm tra audience. |
| `["planner-web"]` | Đạt kiểm tra audience. |
| `["planner-web", "reporting-client"]` | Có chứa client; cần kiểm tra thêm `azp` theo điều kiện OIDC. |
| `"expense-portal"` | Từ chối: token không dành cho client này. |
| `["reporting-client", "expense-portal"]` | Từ chối: không có `planner-web`. |

`aud` có thể được biểu diễn dưới dạng một chuỗi hoặc một mảng chuỗi. Khi xác minh, client cần kiểm tra `client_id` của chính mình là một audience hợp lệ, không so sánh mảng với chuỗi theo cách máy móc và không chấp nhận chỉ vì `aud` có một giá trị bất kỳ.

### Audience không phải issuer

Hai claim này dễ bị nhầm:

- `iss` thường là URL định danh OpenID Provider.
- `aud` chứa `client_id` hoặc các audience được chỉ định trong ID token.

Không so sánh `aud` với issuer URL. Cũng không dùng `client_id` để thay thế việc kiểm tra `iss`. Một token cần đồng thời đến từ đúng issuer và dành cho đúng client.

### Không dùng ID token làm access token cho API

Trong OIDC, ID token thường có `aud` là client OIDC. API thường cần access token có audience/resource của chính API đó. Ví dụ, ID token có `aud=planner-web` không được dùng để gọi `calendar-api` chỉ vì cả hai cùng tin một issuer. Resource Server phải xác minh access token theo hợp đồng của API, còn OIDC client xác minh ID token theo hợp đồng OIDC.

## 4. `azp`: xác định authorized party

`azp` là claim **Authorized Party** trong ID token. Claim này biểu thị bên được ủy quyền sử dụng ID token. Trong trường hợp thông thường, giá trị `azp` là `client_id` của OIDC client.

`azp` đặc biệt hữu ích khi `aud` có nhiều giá trị. Khi một ID token được gửi đến nhiều audience, client cần biết client nào là bên được ủy quyền sử dụng token trong giao dịch hiện tại.

OIDC Core đưa ra các khuyến nghị kiểm tra sau:

- Nếu `aud` chứa nhiều audience, client **SHOULD** kiểm tra `azp`.
- Nếu claim `azp` xuất hiện, client **SHOULD** kiểm tra giá trị của nó bằng `client_id` của mình.

Từ khóa SHOULD trong đặc tả là khuyến nghị mạnh, không phải câu chữ MUST. Một hệ thống có thể đặt chính sách nghiêm ngặt hơn, ví dụ yêu cầu `azp` phải có khi `aud` chứa nhiều giá trị, nếu hợp đồng với OpenID Provider bảo đảm điều đó. Client cần ghi rõ chính sách này trong cấu hình tích hợp và không được diễn giải tùy tiện.

Ví dụ client đang xác minh là `planner-web`:

| `aud` | `azp` | Đánh giá |
|---|---|---|
| `"planner-web"` | Không có | Audience khớp; không có yêu cầu kiểm tra `azp` chỉ vì thiếu claim này. |
| `"planner-web"` | `"planner-web"` | Audience và authorized party đều khớp. |
| `["planner-web", "reporting-client"]` | `"planner-web"` | Khớp; authorized party là client hiện tại. |
| `["planner-web", "reporting-client"]` | `"reporting-client"` | Không khớp client hiện tại; nên từ chối. |
| `["planner-web", "reporting-client"]` | Không có | OIDC Core khuyến nghị kiểm tra `azp`; chính sách client cần xác định cách xử lý và có thể từ chối theo chế độ nghiêm ngặt. |
| `"expense-portal"` | `"planner-web"` | Từ chối vì `aud` không chứa client, dù `azp` khớp. |

`azp` không phải scope, role hoặc quyền truy cập API. Nó cũng không phải bằng chứng rằng người dùng có quyền trong ứng dụng. Nó bổ sung ngữ cảnh về client được ủy quyền trong ID token; việc kiểm tra audience và issuer vẫn bắt buộc.

## 5. Đặt ba claim vào quy trình xác minh ID token

Kiểm tra `iss`, `aud` và `azp` là một phần của quy trình xác minh ID token hoàn chỉnh. Không được chỉ giải mã JWT rồi tin các claim trong payload. Payload có thể được đọc mà không cần khóa; tính toàn vẹn và nguồn phát hành chỉ được xác lập sau khi xác minh chữ ký bằng khóa tin cậy.

Quy trình tổng quát:

1. Lấy ID token từ token response của giao dịch OIDC đang chờ.
2. Xác định issuer dự kiến từ cấu hình tin cậy của client, không lấy từ token chưa xác minh.
3. Lấy cấu hình OIDC/JWKS gắn với issuer đã xác minh qua HTTPS; xác minh TLS và kiểm tra issuer trong metadata.
4. Kiểm tra cấu trúc JWT, thuật toán ký được phép và chọn khóa công khai phù hợp, thường dựa vào `kid` trong JOSE header.
5. Xác minh chữ ký bằng khóa tin cậy. Nếu token được mã hóa theo cấu hình OIDC, giải mã theo cấu hình rồi tiếp tục xác minh nội dung đã ký theo yêu cầu.
6. So khớp `iss` với issuer dự kiến bằng phép so sánh chính xác.
7. Kiểm tra `aud` có chứa `client_id` của ứng dụng.
8. Nếu `aud` có nhiều giá trị, kiểm tra `azp` theo khuyến nghị OIDC; nếu `azp` xuất hiện, kiểm tra nó khớp `client_id`. Áp dụng chính sách nghiêm ngặt hơn nếu profile tích hợp yêu cầu.
9. Kiểm tra các claim thời gian như `exp`, `iat` và `nbf` nếu có, theo quy tắc OIDC và chính sách clock skew hợp lý.
10. Kiểm tra `nonce` nếu authorization request đã gửi nonce; kiểm tra `auth_time`, `acr`, `amr`, `c_hash` hoặc `at_hash` khi luồng và yêu cầu xác thực cần chúng.
11. Chỉ chấp nhận kết quả xác thực khi tất cả kiểm tra bắt buộc thành công; sau đó mới liên kết danh tính và tạo phiên ứng dụng.

```mermaid
flowchart TD
    A[Nhận ID token từ token response] --> B[Lấy issuer tin cậy từ cấu hình client]
    B --> C[Tải metadata và JWKS qua HTTPS đã xác minh]
    C --> D[Xác minh thuật toán và chữ ký]
    D --> E{Chữ ký hợp lệ?}
    E -- Không --> X[Từ chối ID token]
    E -- Có --> F{iss khớp chính xác?}
    F -- Không --> X
    F -- Có --> G{aud chứa client_id?}
    G -- Không --> X
    G -- Có --> H{aud có nhiều giá trị hoặc azp xuất hiện?}
    H -- Có --> I[Kiểm tra azp theo OIDC và chính sách]
    H -- Không --> J[Kiểm tra thời hạn, nonce và claim liên quan]
    I --> K{azp hợp lệ?}
    K -- Không --> X
    K -- Có --> J
    J --> L{Các kiểm tra còn lại đạt?}
    L -- Không --> X
    L -- Có --> M[Chấp nhận xác thực và xử lý phiên]
```

## 6. Ví dụ ID token và cách đánh giá

Giả sử OIDC client có cấu hình:

```json
{
  "issuer": "https://login.example.test/tenant-a",
  "client_id": "planner-web"
}
```

### Ví dụ hợp lệ với một audience

Payload minh họa sau khi JWT đã được xác minh chữ ký:

```json
{
  "iss": "https://login.example.test/tenant-a",
  "sub": "user-4821",
  "aud": "planner-web",
  "exp": 1893456000,
  "iat": 1893452400,
  "nonce": "n-0S6_WzA2Mj"
}
```

Đánh giá:

- `iss` khớp issuer đã cấu hình.
- `aud` chứa đúng `client_id`.
- `azp` không xuất hiện; với một audience, không có yêu cầu kiểm tra `azp` chỉ vì claim này vắng mặt.
- Client vẫn phải kiểm tra chữ ký, thời hạn, nonce và các điều kiện khác của giao dịch.

### Ví dụ hợp lệ với nhiều audience và azp khớp

```json
{
  "iss": "https://login.example.test/tenant-a",
  "sub": "user-4821",
  "aud": ["planner-web", "reporting-client"],
  "azp": "planner-web",
  "exp": 1893456000,
  "iat": 1893452400
}
```

`aud` chứa `planner-web`; `azp` cũng chỉ rõ `planner-web` là authorized party. Cặp claim này phù hợp với client đang xác minh, với điều kiện chữ ký và các kiểm tra còn lại đều hợp lệ.

### Ví dụ phải từ chối do issuer sai

```json
{
  "iss": "https://attacker.example.test",
  "sub": "user-4821",
  "aud": "planner-web",
  "azp": "planner-web"
}
```

`aud` và `azp` có thể khớp, nhưng `iss` không phải issuer được tin cậy. Client phải từ chối token. Không được bỏ qua lỗi issuer chỉ vì người dùng hoặc email trong token trông quen thuộc.

### Ví dụ phải từ chối do audience sai

```json
{
  "iss": "https://login.example.test/tenant-a",
  "sub": "user-4821",
  "aud": "expense-portal",
  "azp": "planner-web"
}
```

Issuer khớp nhưng token không được phát hành cho `planner-web`. `azp` không thể bù cho audience sai; client phải từ chối.

### Ví dụ phải từ chối do authorized party không khớp

```json
{
  "iss": "https://login.example.test/tenant-a",
  "sub": "user-4821",
  "aud": ["planner-web", "reporting-client"],
  "azp": "reporting-client"
}
```

`aud` có chứa `planner-web`, nhưng `azp` xác định `reporting-client` là bên được ủy quyền. Theo kiểm tra `azp` cho client hiện tại, token không phù hợp và nên bị từ chối.

Các payload trên chỉ minh họa claim. Không được coi JSON payload là token đáng tin nếu chưa xác minh chữ ký và các điều kiện OIDC. Kẻ tấn công có thể tự tạo JSON với các giá trị trông hợp lệ.

## 7. Xử lý `kid`, JWKS và xoay vòng khóa

ID token thường được ký bằng khóa riêng của OpenID Provider. Client xác minh chữ ký bằng khóa công khai tương ứng, thường được công bố tại `jwks_uri` trong metadata.

JOSE header có thể chứa `kid` (Key ID) để gợi ý khóa nào trong JWKS cần dùng. `kid` chỉ là bộ chọn khóa, không phải bằng chứng khóa đáng tin. Client cần:

- Lấy JWKS từ URL gắn với issuer đã xác minh và được tin cậy.
- Chọn khóa có `kid` phù hợp, loại khóa và thuật toán phù hợp với cấu hình.
- Xác minh chữ ký bằng thư viện JOSE/OIDC đã được kiểm chứng.
- Không tin `jku`, `x5u` hoặc URL khóa tùy ý do token chưa xác minh cung cấp nếu chúng không được profile và chính sách tin cậy cho phép.
- Cache JWKS có thời hạn hợp lý và hỗ trợ cập nhật khi issuer xoay vòng khóa.

Nếu không tìm thấy `kid`, client có thể làm mới JWKS theo chính sách một cách có giới hạn rồi thử xác minh lại. Không tải JWKS liên tục cho mỗi token lỗi, vì điều này có thể bị lợi dụng để gây quá tải. Nếu chữ ký vẫn không xác minh được, từ chối token và ghi nhận lỗi không chứa token thô.

Xoay vòng khóa có thể làm một ID token hợp lệ dùng khóa mới trước khi client cập nhật JWKS cache. Cần có chiến lược cache và refresh phù hợp, nhưng không được chấp nhận khóa bất kỳ để “khắc phục” lỗi. Khóa phải luôn được ràng buộc với issuer đã tin cậy.

## 8. Nhiều issuer, nhiều tenant và liên kết danh tính

Một ứng dụng có thể tích hợp nhiều OpenID Provider hoặc nhiều tenant của cùng một nhà cung cấp. Khi đó, chỉ dùng `sub` để nhận diện người dùng là không đủ. OIDC định nghĩa subject identifier trong phạm vi issuer; cùng một chuỗi `sub` ở hai issuer khác nhau có thể là hai tài khoản khác nhau.

Ứng dụng nên sử dụng cặp `(iss, sub)` làm định danh liên kết OIDC. Ví dụ:

| Issuer | Subject | Danh tính liên kết |
|---|---|---|
| `https://login.example.test/tenant-a` | `user-4821` | Tài khoản A trong tenant A. |
| `https://login.example.test/tenant-b` | `user-4821` | Một tài khoản khác trong tenant B. |

Không tự động gộp hai tài khoản chỉ vì `sub`, email hoặc tên hiển thị giống nhau. Liên kết tài khoản cần quy trình xác minh riêng, chẳng hạn người dùng đã đăng nhập vào tài khoản hiện có và xác nhận liên kết, hoặc quản trị viên thực hiện theo chính sách tổ chức.

Đối với ứng dụng multi-issuer, cấu hình phải xác định rõ issuer nào được phép, client registration nào thuộc issuer đó, redirect URI nào được dùng và token endpoint/JWKS nào tương ứng. Không chọn issuer chỉ từ claim trong ID token chưa xác minh.

## 9. Phân biệt `aud` và `azp` với quyền truy cập API

`aud` và `azp` trong ID token phục vụ kiểm tra token có được phát hành cho OIDC client hay không. Chúng không phải scope hoặc permission. Một ID token hợp lệ chỉ giúp client chấp nhận kết quả xác thực người dùng; nó không cho phép client gọi mọi API.

Khi gọi API:

- Client gửi access token, không gửi ID token thay thế.
- Resource Server xác minh access token theo issuer, audience/resource, chữ ký hoặc trạng thái, thời hạn và profile được hỗ trợ.
- API kiểm tra scope/permission cần cho hành động.
- API tiếp tục kiểm tra quyền trên tài nguyên cụ thể, chẳng hạn chủ sở hữu, tenant và quan hệ chia sẻ.

Access token có thể opaque hoặc JWT. Không giả định claim `aud` trong access token luôn có cùng ý nghĩa hoặc cùng giá trị với `aud` trong ID token; hãy tuân theo profile access token và hợp đồng của API.

## 10. Các lỗi xác minh thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Bỏ kiểm tra `iss` | Chấp nhận token từ issuer không tin cậy hoặc tenant khác. | So khớp chính xác issuer với cấu hình tin cậy. |
| So sánh issuer sau khi tự chuẩn hóa URL | Có thể gộp nhầm hai issuer khác nhau. | So sánh chính xác theo OIDC, không tự bỏ slash hoặc đổi chữ hoa/thường. |
| Chỉ kiểm tra chữ ký, bỏ `aud` | Client có thể chấp nhận ID token phát hành cho ứng dụng khác. | Bắt buộc kiểm tra `aud` chứa `client_id`. |
| Chấp nhận `azp` bất kỳ | Token có thể chỉ định client khác là authorized party. | Nếu `azp` xuất hiện, kiểm tra khớp `client_id`; xem xét khi `aud` có nhiều giá trị. |
| Cho rằng `azp` thay thế `aud` | Token không dành cho client vẫn có thể bị chấp nhận. | Kiểm tra cả `aud` và `azp` theo điều kiện; không dùng claim này để bù claim kia. |
| Lấy JWKS URL từ token chưa xác minh | Kẻ tấn công có thể hướng client đến khóa do mình kiểm soát. | Gắn JWKS với issuer đã cấu hình và metadata đã xác minh. |
| Chỉ giải mã JWT rồi tin payload | Payload có thể bị sửa hoặc tự tạo. | Xác minh chữ ký và tất cả claim bắt buộc. |
| Dùng `sub` hoặc email làm định danh toàn cục | Liên kết nhầm tài khoản giữa issuer/tenant. | Dùng `(iss, sub)` và quy trình liên kết tài khoản an toàn. |
| Dùng ID token để gọi API | API nhận token sai audience/mục đích. | Dùng access token đúng resource và xác minh tại Resource Server. |

## 11. Ma trận kiểm thử `iss`, `aud`, `azp`

Giả sử client có issuer tin cậy `https://login.example.test/tenant-a` và `client_id=planner-web`.

| Ca kiểm thử | `iss` | `aud` | `azp` | Kết quả mong đợi |
|---|---|---|---|---|
| 1 | Khớp | `planner-web` | Không có | Qua các kiểm tra claim này. |
| 2 | Khớp | `planner-web` | `planner-web` | Qua các kiểm tra claim này. |
| 3 | Khớp | `[planner-web, reporting-client]` | `planner-web` | Qua các kiểm tra claim này. |
| 4 | Khớp | `[planner-web, reporting-client]` | `reporting-client` | Từ chối do authorized party không khớp client hiện tại. |
| 5 | Khớp | `[planner-web, reporting-client]` | Không có | Áp dụng khuyến nghị OIDC và chính sách; có thể từ chối theo profile nghiêm ngặt. |
| 6 | Sai | `planner-web` | `planner-web` | Từ chối do issuer mismatch. |
| 7 | Khớp | `expense-portal` | `planner-web` | Từ chối do audience không chứa client. |
| 8 | Khớp | `[reporting-client, expense-portal]` | `planner-web` | Từ chối do audience không chứa client. |
| 9 | Khớp | `planner-web` | `expense-portal` | Từ chối do `azp` xuất hiện nhưng không khớp client theo kiểm tra OIDC. |
| 10 | Khớp | Đúng | Đúng | Vẫn từ chối nếu chữ ký, `exp`, nonce hoặc kiểm tra bắt buộc khác không đạt. |

“Qua các kiểm tra claim này” không đồng nghĩa token được chấp nhận hoàn toàn. Chữ ký, thuật toán, thời hạn, nonce và các điều kiện OIDC khác vẫn phải đạt.

## 12. Ghi nhớ

Khi xác minh ID token, `iss` phải khớp chính xác issuer tin cậy; `aud` phải chứa `client_id` của OIDC client; `azp` xác định authorized party và cần được kiểm tra theo điều kiện OIDC, đặc biệt khi `aud` có nhiều giá trị. OIDC Core khuyến nghị kiểm tra `azp` khi có nhiều audience và khi claim này xuất hiện; hệ thống có thể đặt chính sách nghiêm ngặt hơn theo hợp đồng provider. Không dùng `azp` để thay thế `aud`, không tự chuẩn hóa issuer và không lấy JWKS từ nguồn do token chưa xác minh chỉ định. Ba claim này phải được kiểm tra cùng chữ ký, thời hạn, nonce và các điều kiện OIDC khác trước khi tạo phiên. ID token dành cho client; API cần access token đúng audience/resource và phải tự xác minh quyền truy cập.

## Tài liệu chuẩn tham khảo

- OpenID Connect Core 1.0 — mục 2 (ID Token) và 3.1.3.7 (ID Token Validation).
- RFC 7519 — *JSON Web Token (JWT)*, các claim `iss`, `aud` và cách biểu diễn audience.
- RFC 8414 — *OAuth 2.0 Authorization Server Metadata*.
- OpenID Connect Discovery 1.0 — issuer, metadata và JWKS endpoint.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
