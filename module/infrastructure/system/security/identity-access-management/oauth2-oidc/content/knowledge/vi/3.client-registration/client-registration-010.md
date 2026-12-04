# Giới hạn của việc nhúng client secret trong ứng dụng phân phối cho người dùng

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Client và đăng ký**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực; tìm hiểu authorization code, PKCE, scope, access token và ID token; xác minh token, quản lý phiên, consent, refresh và thu hồi; phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Bài học không gắn với riêng Java, Spring hay Spring Security.

Khi đăng ký một OAuth client, authorization server có thể cấp `client_id` và, với một số loại client, thêm `client_secret`. Hai giá trị này có vai trò khác nhau. `client_id` nhận diện ứng dụng trong yêu cầu OAuth và thường được xem là thông tin công khai. `client_secret` là thông tin xác thực dùng để chứng minh client với token endpoint hoặc trong phương thức xác thực client đã đăng ký. Một bí mật chỉ có tác dụng nếu bên được cấp có thể giữ nó ngoài tầm truy cập của những người không được phép.

Với ứng dụng được phân phối trực tiếp cho người dùng như SPA, ứng dụng mobile hoặc desktop, mã và tài nguyên cần chạy trên thiết bị của người dùng. Người dùng có quyền kiểm soát thiết bị và có thể kiểm tra gói cài đặt, bộ nhớ, cấu hình hoặc hành vi chạy. Vì vậy, một giá trị bí mật được nhúng chung trong ứng dụng không thể được giữ bí mật đáng tin cậy. Theo mô hình OAuth, các ứng dụng như vậy là **public client**.

Sau bài học, người học có thể:

- Phân biệt public client và confidential client dựa trên khả năng giữ bí mật, không chỉ dựa vào tên nền tảng.
- Giải thích cách client secret trong ứng dụng phân phối có thể bị trích xuất và vì sao obfuscation không giải quyết được vấn đề gốc.
- Đánh giá tác động của secret bị lộ theo grant, quyền client và cấu hình của authorization server.
- Chọn cách đăng ký và luồng phù hợp như Authorization Code + PKCE, Backend-for-Frontend (BFF) hoặc workload identity.

## Client secret có nhiệm vụ gì?

OAuth client là ứng dụng yêu cầu quyền truy cập tài nguyên. Khi đăng ký client, nhà cung cấp ủy quyền (authorization server) tạo một bản ghi cấu hình để biết ứng dụng nào được phép dùng các endpoint, redirect URI, grant type, scope và phương thức xác thực nào.

Một bản đăng ký có thể chứa:

| Thuộc tính | Mục đích |
|---|---|
| `client_id` | Định danh client trong các yêu cầu authorization và token. Giá trị này thường xuất hiện trong URL điều hướng hoặc cấu hình ứng dụng nên không phải bí mật. |
| `client_secret` | Bí mật dùng trong phương thức xác thực client tại token endpoint, nếu client được đăng ký là confidential client và phương thức đó yêu cầu secret. |
| Redirect URI | Địa chỉ callback mà authorization server được phép chuyển trình duyệt về sau khi xử lý yêu cầu. |
| Grant types | Các loại luồng cấp quyền mà client được phép sử dụng, ví dụ Authorization Code hoặc Client Credentials. |
| Scope/quyền được phép | Giới hạn phạm vi mà client có thể yêu cầu theo chính sách của provider. |
| Token endpoint authentication method | Cách client chứng minh danh tính tại token endpoint, chẳng hạn `client_secret_basic`, `client_secret_post`, `private_key_jwt`, mTLS hoặc `none` tùy loại client và hỗ trợ của provider. |

Client secret không phải mật khẩu của người dùng, không phải access token và cũng không phải khóa ký ID token. Nó là credential của chính client. Việc một client có secret không tự động chứng minh người dùng đã đăng nhập hay đã consent cho một quyền cụ thể.

Ví dụ, confidential client có thể gửi yêu cầu đến token endpoint bằng HTTP Basic:

```http
POST /token HTTP/1.1
Host: identity.example
Authorization: Basic {base64(client_id:client_secret)}
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code={authorization_code}&
redirect_uri=https%3A%2F%2Fapp.example%2Fcallback
```

Ví dụ chỉ minh họa phương thức `client_secret_basic`. Không phải mọi client đều phải hoặc được phép dùng cách này. Client cần sử dụng đúng phương thức đã đăng ký và được provider hỗ trợ. Base64 không phải mã hóa bảo mật; secret vẫn là dữ liệu cần được bảo vệ.

## Public client và confidential client

Sự phân biệt quan trọng là client có thể giữ credential bí mật một cách đáng tin cậy hay không.

| Loại client | Đặc điểm | Ví dụ thường gặp | Có thể dựa vào shared client secret? |
|---|---|---|---|
| Confidential client | Có môi trường thực thi do tổ chức kiểm soát, có thể giữ credential ở phía máy chủ hoặc hạ tầng được bảo vệ. | Web app có backend; dịch vụ backend gọi token endpoint. | Có, nếu secret được lưu và vận hành đúng cách; cũng có thể dùng phương thức xác thực mạnh hơn như `private_key_jwt` hoặc mTLS. |
| Public client | Mã chạy trong môi trường người dùng kiểm soát; credential nhúng có thể bị đọc hoặc sử dụng lại. | SPA chạy trong trình duyệt; ứng dụng native trên mobile; ứng dụng desktop phân phối cho người dùng. | Không. Không thể coi secret dùng chung được nhúng trong bản phân phối là bí mật. |

Phân loại dựa trên khả năng bảo vệ credential, không chỉ dựa vào việc ứng dụng có giao diện hay được cài đặt trên máy chủ. Một ứng dụng web có backend riêng thường có phần backend là confidential client; phần JavaScript gửi đến trình duyệt vẫn là môi trường public. Một ứng dụng desktop nội bộ cũng không tự động trở thành confidential client chỉ vì chỉ một nhóm nhân viên được dùng.

`client_id` có thể được đưa vào ứng dụng public client. Nó giúp provider nhận biết bản đăng ký client, nhưng không phải bằng chứng xác thực. Public client thường được đăng ký với phương thức xác thực token endpoint là `none`, sau đó dùng các biện pháp phù hợp như PKCE để bảo vệ luồng Authorization Code.

## Vì sao secret nhúng có thể bị trích xuất?

Ứng dụng phân phối cần chứa đủ mã và cấu hình để hoạt động. Nếu cùng một `client_secret` được đóng gói trong mỗi bản cài đặt, người có bản cài đặt có thể tìm cách lấy giá trị đó. Họ không cần vượt qua ranh giới máy chủ; họ chỉ cần phân tích tài nguyên đã được giao cho thiết bị của mình.

Các đường lộ thường gặp:

- **SPA:** secret có thể nằm trong JavaScript đã build, bundle, source map, file cấu hình, biến được thay thế lúc build hoặc request mà trình duyệt gửi đi. Mọi người dùng tải được mã có thể lưu và phân tích nó.
- **Mobile:** secret có thể xuất hiện trong gói ứng dụng, tài nguyên, file cấu hình, hằng số trong binary hoặc bộ nhớ khi ứng dụng chạy. Công cụ phân tích gói, reverse engineering và instrumentation có thể hỗ trợ trích xuất.
- **Desktop:** secret có thể nằm trong executable, thư viện, file cấu hình hoặc bộ nhớ tiến trình. Việc đóng gói, nén hay làm rối mã không loại bỏ khả năng quan sát giá trị khi ứng dụng cần sử dụng nó.
- **Thiết bị đã bị kiểm soát:** người dùng có quyền quản trị, thiết bị đã root/jailbreak hoặc mã độc có thể quan sát file, bộ nhớ, log hay lời gọi mạng.
- **Kho mã và quy trình phát hành:** secret có thể vô tình đi vào repository, artifact build, log CI/CD, crash report hoặc hệ thống phân phối gói cài đặt.

Ngay cả khi ứng dụng không hiển thị secret trên giao diện, nó vẫn phải đọc hoặc sử dụng secret để gửi yêu cầu. Kẻ tấn công có thể quan sát điểm sử dụng, can thiệp runtime hoặc trích xuất giá trị từ artifact. Một lần lấy được secret dùng chung có thể ảnh hưởng mọi bản cài đặt cùng chứa giá trị đó.

```mermaid
flowchart TD
    S[Client secret dùng chung] --> B[Đóng gói vào ứng dụng]
    B --> D[Phân phối cho nhiều người dùng]
    D --> E[Người dùng hoặc kẻ tấn công kiểm tra gói cài đặt]
    D --> R[Ứng dụng chạy trên thiết bị]
    R --> M[Quan sát bộ nhớ, file hoặc request]
    E --> X[Trích xuất secret]
    M --> X
    X --> A[Sử dụng secret để giả mạo client theo cấu hình provider]
```

Làm rối mã, mã hóa chuỗi hoặc lưu secret trong một file cấu hình khác chỉ thay đổi độ khó trích xuất. Nếu ứng dụng phải tự giải mã hoặc đọc secret trên thiết bị, người kiểm soát thiết bị có thể tìm cách lấy cả giá trị hoặc quan sát lúc nó được sử dụng. Không nên xem các kỹ thuật này là cách biến public client thành confidential client.

## Hệ quả khi client secret bị lộ

Khi secret bị lộ, người khác có thể thử sử dụng credential đó để xác thực như client tại token endpoint hoặc trong các giao thức mà provider chấp nhận. Mức độ ảnh hưởng phụ thuộc vào cấu hình client và chính sách authorization server, chẳng hạn:

- Client có được phép dùng Client Credentials grant hay không; nếu có, secret bị lộ có thể giúp kẻ tấn công xin access token đại diện cho chính client trong phạm vi quyền được cấp.
- Token endpoint có yêu cầu secret cho việc đổi authorization code hoặc refresh token hay không; kẻ tấn công có thể giả mạo phần xác thực client nếu đồng thời có hoặc lấy được các dữ liệu cần thiết khác.
- Client được cấp scope, audience, grant type và quyền nào; quyền càng rộng thì hậu quả tiềm tàng càng lớn.
- Provider có ràng buộc token với người gửi, giới hạn nguồn gọi, phát hiện bất thường hoặc thu hồi credential nhanh hay không.

Không nên suy luận rằng chỉ riêng client secret bị lộ luôn đủ để đăng nhập thành một người dùng bất kỳ hoặc lấy mọi token. Với Authorization Code flow, kẻ tấn công thường vẫn cần authorization code hợp lệ và phải đáp ứng các ràng buộc như redirect URI, PKCE nếu được áp dụng. Với refresh token, khả năng sử dụng phụ thuộc việc token có bị ràng buộc với client và phương thức xác thực cụ thể hay không. Tuy nhiên, nếu provider tin secret nhúng là bằng chứng xác thực client, secret đó đã mất giá trị bảo mật và cần được xử lý như credential bị xâm phạm.

Một secret dùng chung cho hàng triệu bản cài đặt tạo ra phạm vi ảnh hưởng lớn: không thể thu hồi riêng bản cài đặt đã bị phân tích nếu tất cả đều dùng cùng một giá trị. Thay secret cũng có thể đòi hỏi phát hành lại ứng dụng hoặc duy trì giai đoạn chuyển đổi, trong khi các bản cũ vẫn còn được cài đặt.

## Những cách xử lý không giải quyết được vấn đề

| Cách làm | Vì sao không đủ |
|---|---|
| Đổi tên biến hoặc đặt secret trong file cấu hình khác | Giá trị vẫn được phân phối đến thiết bị và có thể được tìm thấy trong artifact hoặc lúc chạy. |
| Obfuscation, minification hoặc mã hóa chuỗi | Chỉ làm tăng công sức phân tích; ứng dụng vẫn phải khôi phục và sử dụng secret. |
| Đưa secret vào biến môi trường lúc build SPA | Với SPA, giá trị thường được nhúng vào bundle cuối cùng hoặc có thể quan sát từ browser; biến môi trường build không tạo ra vùng bí mật phía client. |
| Dùng một secret khác nhau theo phiên bản ứng dụng nhưng nhúng trong mọi bản cài | Mỗi secret vẫn có thể bị lấy. Kẻ tấn công có thể nhắm vào phiên bản đang phổ biến hoặc phiên bản cũ chưa bị ngừng hỗ trợ. |
| Chỉ dựa vào giới hạn CORS hoặc kiểm tra User-Agent | CORS không xác thực client ở token endpoint; User-Agent do client gửi có thể bị giả mạo. |
| Dùng một client secret dài hơn hoặc khó đoán hơn | Độ dài giúp chống đoán secret, nhưng không ngăn người có bản cài đặt đọc giá trị đã được nhúng. |
| Yêu cầu người dùng không phân tích ứng dụng | Không phải ranh giới kỹ thuật có thể thực thi; người dùng kiểm soát thiết bị và bản cài đặt của họ. |

Các biện pháp này có thể hữu ích cho những mục đích khác, nhưng không làm một credential dùng chung trong public client trở thành bí mật.

## Thiết kế phù hợp cho từng loại ứng dụng

### SPA chạy trong trình duyệt

SPA là public client vì JavaScript và cấu hình được tải về máy người dùng. Không nhúng client secret trong bundle, file `.env` được build vào ứng dụng hoặc biến runtime có thể đọc từ browser.

Nếu SPA trực tiếp thực hiện OIDC/OAuth, hãy đăng ký nó là public client và dùng Authorization Code + PKCE với `S256`. `client_id` được gửi trong authorization request; khi đổi code, SPA gửi `code_verifier` đến token endpoint theo cấu hình public client. PKCE không phải client secret và không chứng minh rằng SPA là confidential client. Nó bảo vệ authorization code khỏi bị một bên khác đổi nếu bên đó không có verifier.

Với ứng dụng cần giảm lượng token nằm trong trình duyệt, có thể dùng mô hình **Backend-for-Frontend (BFF)**. Browser giao tiếp với backend của chính ứng dụng qua cookie phiên; backend giữ client credential và token, thực hiện code exchange và gọi API thay mặt phiên đã xác thực. Khi đó backend là confidential client. BFF cần bảo vệ cookie, CSRF, session fixation và các endpoint proxy; việc chuyển token về backend không tự động loại bỏ các rủi ro web khác.

### Ứng dụng mobile/native

Ứng dụng native phân phối qua cửa hàng ứng dụng hoặc kênh cài đặt riêng vẫn là public client. Không nhúng client secret dùng chung, kể cả khi binary đã ký hoặc được làm rối.

Luồng thường dùng là Authorization Code + PKCE qua trình duyệt hệ thống hoặc user-agent bên ngoài ứng dụng. Redirect URI cần được đăng ký và ràng buộc với ứng dụng theo cơ chế nền tảng hỗ trợ, ví dụ Universal Links/App Links hoặc custom URI scheme được cấu hình cẩn thận. Ứng dụng giữ `code_verifier` trong thời gian giao dịch và xác minh phản hồi theo thư viện OIDC đáng tin cậy. Không dùng WebView nhúng để thu thập mật khẩu của provider.

Credential hoặc khóa riêng theo từng cài đặt, nếu có, cần được thiết kế theo mô hình riêng. Việc lưu khóa trong secure hardware hoặc kho khóa của hệ điều hành có thể tăng khả năng chống trích xuất và hỗ trợ proof-of-possession, nhưng không biến một shared secret nhúng vào tất cả bản cài thành bí mật. Attestation thiết bị cũng không thay thế PKCE hay xác minh token; chỉ dùng khi provider và hệ thống có giao thức, chính sách rõ ràng cho nó.

### Ứng dụng desktop

Ứng dụng desktop cài trên máy người dùng cũng là public client. Binary, thư viện, file cấu hình và bộ nhớ tiến trình đều nằm trong môi trường người dùng có thể kiểm tra. Không nhúng client secret dùng chung.

Với đăng nhập người dùng, ứng dụng desktop có thể dùng Authorization Code + PKCE và mở trình duyệt hệ thống. Redirect có thể dùng loopback URI hoặc cơ chế redirect URI được nền tảng/provider hỗ trợ; cần đăng ký và xác minh đúng URI, giới hạn giao dịch chờ và kiểm tra state. Nếu ứng dụng cần truy cập API với quyền của tổ chức mà không có người dùng, nên thiết kế một backend hoặc workload identity được quản trị, thay vì đưa credential của dịch vụ vào bản cài.

### Web app có backend và dịch vụ gọi dịch vụ

Backend chạy trong hạ tầng do tổ chức kiểm soát có thể là confidential client. Secret phải được lưu ở secret manager hoặc kho credential được bảo vệ, chỉ cấp cho workload cần thiết, giới hạn quyền đọc và không ghi vào log hay repository. Cần có quy trình xoay vòng, thu hồi, giám sát truy cập và phân tách môi trường development, staging, production.

Với confidential client, có thể cân nhắc phương thức xác thực client như `private_key_jwt` hoặc mutual TLS (mTLS) nếu provider hỗ trợ. Các phương thức này cũng cần bảo vệ private key và vòng đời chứng thư; chúng không loại bỏ yêu cầu quản lý credential.

Đối với dịch vụ gọi dịch vụ không có người dùng cuối, Client Credentials grant thường phù hợp. Mỗi workload nên có danh tính và credential riêng, audience cùng scope tối thiểu, và cơ chế cấp phát/thu hồi có quản lý. Tránh dùng một secret chung được nhúng vào image container hoặc artifact có thể tải công khai. Ưu tiên workload identity hoặc cơ chế cấp credential ngắn hạn từ môi trường triển khai khi hạ tầng hỗ trợ.

## Authorization Code + PKCE dành cho public client

PKCE (Proof Key for Code Exchange) bổ sung một ràng buộc cho Authorization Code flow. Client tạo `code_verifier` ngẫu nhiên cho mỗi giao dịch, tính `code_challenge` và gửi challenge đến authorization endpoint. Khi đổi authorization code, client gửi verifier. Provider tính lại challenge và chỉ chấp nhận nếu hai giá trị khớp.

```mermaid
sequenceDiagram
    participant App as Public client
    participant Browser as Trình duyệt hệ thống
    participant AS as Authorization server
    App->>App: Tạo code_verifier ngẫu nhiên
    App->>App: Tính code_challenge = BASE64URL(SHA256(verifier))
    App->>Browser: Mở authorization request + challenge + state
    Browser->>AS: Authorization request
    AS->>Browser: Đăng nhập / consent
    AS->>Browser: Redirect với authorization code
    Browser->>App: Chuyển code về redirect URI
    App->>App: Kiểm tra state
    App->>AS: Token request: code + code_verifier
    AS->>AS: Tính lại challenge và so khớp
    AS->>App: Token response nếu hợp lệ
```

Ví dụ, yêu cầu authorization có thể chứa:

```text
response_type=code
client_id=public-app-456
redirect_uri={registered_redirect_uri}
scope=openid profile
state={random_state}
nonce={random_nonce}
code_challenge={BASE64URL(SHA256(code_verifier))}
code_challenge_method=S256
```

Khi đổi code, public client gửi `grant_type=authorization_code`, `code`, `redirect_uri`, `client_id` nếu provider yêu cầu và `code_verifier`. Nó không gửi một client secret nhúng trong ứng dụng. Provider kiểm tra code, redirect URI, client và PKCE challenge trước khi trả token.

PKCE giải quyết rủi ro authorization code bị chặn hoặc bị lấy bởi bên không nắm verifier. PKCE không mã hóa access token, không thay thế TLS, không thay thế `state` hoặc `nonce`, và không bảo vệ token sau khi token bị lấy khỏi thiết bị. Ứng dụng vẫn cần bảo vệ token, phiên và endpoint của mình.

## Đăng ký client an toàn

Khi tạo client registration, cần chọn loại client và cấu hình theo cách ứng dụng thực sự chạy:

1. **Chọn loại client đúng.** SPA, mobile và desktop phân phối cho người dùng là public client. Backend do tổ chức kiểm soát có thể là confidential client.
2. **Khai báo redirect URI cụ thể.** Đăng ký chính xác callback được phép; tránh wildcard rộng hoặc open redirect. Mỗi môi trường nên có cấu hình riêng để tránh dùng nhầm callback production ở môi trường thử nghiệm.
3. **Giới hạn grant type.** Chỉ bật các grant ứng dụng thực sự cần. Không bật Client Credentials cho public client chỉ để tận dụng secret nhúng.
4. **Chọn phương thức xác thực token endpoint phù hợp.** Public client dùng `none` theo cấu hình provider và PKCE cho Authorization Code. Confidential client dùng phương thức được hỗ trợ, với credential lưu phía máy chủ.
5. **Giới hạn scope và audience.** Cấp quyền tối thiểu cần thiết, phân biệt scope OIDC như `openid`, `profile`, `email` với scope API như `orders.read`.
6. **Quản lý credential.** Tạo secret hoặc key riêng cho từng confidential client và từng môi trường; đặt thời hạn, xoay vòng, thu hồi và theo dõi việc sử dụng.
7. **Rà soát vòng đời.** Khi ứng dụng ngừng hoạt động, xóa hoặc vô hiệu hóa registration, thu hồi credential và token liên quan theo khả năng provider.

Ví dụ metadata đăng ký rút gọn cho một SPA có thể biểu diễn như sau:

```json
{
  "client_name": "Project Dashboard SPA",
  "application_type": "web",
  "redirect_uris": [
    "https://app.example/callback"
  ],
  "grant_types": [
    "authorization_code"
  ],
  "response_types": [
    "code"
  ],
  "token_endpoint_auth_method": "none"
}
```

Đây là ví dụ khái niệm; metadata và các giá trị được chấp nhận phụ thuộc quy tắc đăng ký của provider. Không thêm `client_secret` vào cấu hình public client. Với OIDC, yêu cầu đăng nhập vẫn cần scope `openid`; PKCE được gửi trong authorization request của từng giao dịch chứ không phải một secret tĩnh trong metadata.

## Nếu secret đã bị nhúng hoặc bị lộ

Nếu phát hiện secret dùng chung trong ứng dụng phân phối, cần coi credential đó đã bị lộ. Các bước xử lý thường gồm:

- Xác định client registration, môi trường, grant type, scope và audience liên quan.
- Kiểm tra log token endpoint, sự kiện cấp token và hoạt động bất thường trong phạm vi có thể quan sát; không ghi hoặc chia sẻ secret đầy đủ trong báo cáo.
- Thu hồi hoặc xoay vòng credential theo khả năng provider. Nếu provider không cho phép loại bỏ secret cũ ngay, lập kế hoạch chuyển đổi có thời hạn và theo dõi việc dùng credential cũ.
- Thu hồi refresh token hoặc token liên quan nếu có bằng chứng bị lộ hoặc chính sách yêu cầu. Hiệu lực của việc thu hồi access token phụ thuộc cách resource server kiểm tra trạng thái token.
- Phát hành bản ứng dụng mới đã loại bỏ secret nhúng và chuyển sang public client + PKCE hoặc mô hình backend phù hợp.
- Rà soát repository, artifact build, source map, log, crash report và quy trình phát hành để loại bỏ các bản sao còn lưu trữ; ngăn secret mới đi vào bundle.

Xóa secret khỏi mã nguồn hiện tại không làm secret đã phát hành biến mất khỏi các bản cài cũ, bản sao hoặc lịch sử repository. Cần thu hồi credential ở phía provider và xử lý các token đã cấp theo khả năng hệ thống.

## Tình huống tổng hợp

Một công ty phát hành ứng dụng quản lý công việc cho nhân viên trên trình duyệt và điện thoại. Trong bản đầu tiên, nhóm phát triển đặt cùng một `client_secret` vào JavaScript bundle và gói cài đặt mobile để gọi token endpoint.

Một người dùng có thể tải bundle hoặc gói cài đặt về máy, phân tích file và tìm ra secret. Khi secret đã bị lấy, bất kỳ ai có giá trị đó đều có thể thử xác thực như client theo cấu hình provider. Nếu client được bật Client Credentials hoặc có quyền rộng, phạm vi ảnh hưởng có thể lớn hơn. Nếu chỉ dùng Authorization Code, kẻ tấn công vẫn cần đáp ứng các ràng buộc khác như code hợp lệ, redirect URI và PKCE nếu được triển khai; secret lộ không đồng nghĩa tự động có token của mọi người dùng.

Thiết kế lại phù hợp:

1. Đăng ký SPA và mobile thành public client, dùng `client_id` công khai và Authorization Code + PKCE với `S256`.
2. Nếu muốn giữ token ngoài browser, triển khai BFF làm confidential client; BFF giữ credential trong secret manager và browser dùng cookie phiên được bảo vệ.
3. Dùng registration riêng cho từng ứng dụng và môi trường, redirect URI cụ thể, grant type tối thiểu và scope cần thiết.
4. Thu hồi secret cũ, đánh giá token đã phát hành và giám sát việc sử dụng credential sau chuyển đổi.

Ứng dụng mobile vẫn dùng PKCE và trình duyệt hệ thống. Không đưa secret BFF xuống mobile để “chia sẻ” xác thực. Backend chỉ nhận yêu cầu từ phiên ứng dụng hợp lệ và tự áp dụng chính sách truy cập trước khi gọi API.

## Nguyên tắc ghi nhớ

- `client_id` là định danh client và có thể công khai; `client_secret` là credential của confidential client, cần được giữ ngoài môi trường người dùng kiểm soát.
- SPA, mobile và desktop phân phối cho người dùng là public client. Một secret dùng chung được nhúng trong ứng dụng có thể bị trích xuất; obfuscation hoặc mã hóa chuỗi không biến nó thành bí mật.
- Secret bị lộ cho phép giả mạo client trong phạm vi phương thức xác thực và quyền mà provider cấu hình; mức ảnh hưởng còn phụ thuộc grant, scope, audience và các ràng buộc khác.
- Public client dùng Authorization Code + PKCE, không dựa vào client secret nhúng. PKCE ràng buộc authorization code với verifier và không thay thế kiểm tra state, nonce, TLS hay bảo vệ token.
- Nếu cần giữ credential, đặt chức năng OAuth trong backend/BFF được kiểm soát. Dịch vụ gọi dịch vụ nên dùng workload identity hoặc credential riêng, ngắn hạn và có quản lý.
- Khi secret đã được phân phối, hãy coi nó là đã lộ: thu hồi hoặc xoay vòng phía provider, đánh giá token liên quan và phát hành thiết kế client phù hợp.
