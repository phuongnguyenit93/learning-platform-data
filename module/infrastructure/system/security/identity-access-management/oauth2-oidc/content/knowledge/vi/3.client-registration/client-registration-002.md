# Web server, SPA, native app và workload tự động

Trong OAuth 2.0, **client** là ứng dụng hoặc thành phần phần mềm yêu cầu quyền truy cập tài nguyên. Trong OpenID Connect (OIDC), client thực hiện luồng đăng nhập OIDC còn được gọi là **Relying Party (RP)**. Việc đăng ký client xác định ứng dụng nào được phép giao tiếp với Authorization Server hoặc OpenID Provider (OP), được dùng loại luồng nào, được chuyển hướng về đâu và phải xác thực ra sao khi đổi authorization code hoặc yêu cầu token.

Các kiểu triển khai như web server, Single-Page Application (SPA), native app và workload tự động có khả năng bảo vệ thông tin xác thực khác nhau. Vì vậy, cùng một giao thức OAuth/OIDC cần cấu hình client, grant và phương thức xác thực phù hợp với môi trường chạy. Chủ đề này thuộc phạm vi bảo mật danh tính và truy cập đa nền tảng: OAuth 2.0 phục vụ ủy quyền, OIDC bổ sung xác thực người dùng; các ứng dụng web, mobile và dịch vụ cần bảo vệ authorization code, token, phiên và thông tin xác thực client theo đúng ranh giới tin cậy.

## 1. Client là gì và đăng ký client để làm gì?

Client là phần mềm khởi tạo yêu cầu tới Authorization Server. Client có thể đại diện cho một ứng dụng có người dùng tương tác hoặc một dịch vụ chạy tự động. `client_id` nhận diện client trong phạm vi Authorization Server; nó thường xuất hiện trong yêu cầu authorization và không phải là mật khẩu. Một số client còn có credential để chứng minh danh tính của chính client tại token endpoint.

Đăng ký client tạo ra cấu hình mà Authorization Server dùng để kiểm soát yêu cầu. Thông tin đăng ký thường gồm:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `client_id` | Mã định danh do Authorization Server cấp hoặc chấp nhận cho client. |
| `client_secret` | Bí mật dùng để xác thực confidential client trong các phương thức dựa trên secret; không phải mọi client đều có trường này. |
| `redirect_uris` | Các địa chỉ callback được phép nhận phản hồi authorization. |
| `grant_types` | Các loại grant mà client được phép sử dụng, ví dụ `authorization_code`, `refresh_token` hoặc `client_credentials`. |
| `response_types` | Các kiểu phản hồi authorization được hỗ trợ, ví dụ `code` trong Authorization Code Flow. |
| `scope` | Phạm vi quyền mà client có thể yêu cầu; việc đăng ký scope không tự động cấp quyền cho mọi yêu cầu. |
| `token_endpoint_auth_method` | Cách client xác thực tại token endpoint, ví dụ `client_secret_basic`, `private_key_jwt`, mTLS hoặc `none`. |
| `jwks_uri` | Địa chỉ bộ khóa công khai của client, thường dùng khi client xác thực bằng `private_key_jwt` hoặc cơ chế dựa trên khóa. |
| `client_name`, `logo_uri`, `contacts` | Thông tin giúp người dùng và quản trị viên nhận biết ứng dụng, tùy chính sách của nhà cung cấp. |

Đăng ký xác định client và giới hạn cấu hình kỹ thuật. Việc này không thay thế consent của người dùng, quyết định phân quyền tại Resource Server hay kiểm tra quyền trên từng tài nguyên. Authorization Server vẫn có thể từ chối một yêu cầu vì scope, chính sách người dùng, trạng thái client hoặc điều kiện bảo mật.

### 1.1. Đăng ký tĩnh và đăng ký động

**Đăng ký tĩnh (static registration)** thường được quản trị viên hoặc nhà phát triển cấu hình trước trong bảng điều khiển của nhà cung cấp danh tính. Ứng dụng nhận `client_id`, khai báo callback và chọn grant cùng phương thức xác thực. Cách này phù hợp với ứng dụng nội bộ, ứng dụng có vòng đời phát hành rõ ràng hoặc tích hợp với một số OP đã biết.

**Đăng ký động (Dynamic Client Registration)** cho phép phần mềm đăng ký thông tin client qua một endpoint do OP công bố. Tùy chính sách, endpoint có thể yêu cầu initial access token, software statement hoặc phê duyệt của quản trị viên. Đăng ký động hữu ích khi có nhiều tenant, nhiều ứng dụng hoặc hệ sinh thái client thay đổi thường xuyên. Endpoint đăng ký phải được bảo vệ vì kẻ tấn công có thể lợi dụng để tạo client giả, khai báo callback độc hại hoặc tiêu thụ tài nguyên.

Dù đăng ký theo cách nào, cần quản lý vòng đời của client: ai sở hữu, môi trường nào được dùng, redirect URI nào còn hiệu lực, credential nào đang hoạt động, ngày hết hạn và quy trình thu hồi khi ứng dụng ngừng hoạt động hoặc bị xâm nhập.

## 2. Phân biệt public client và confidential client

OAuth 2.0 phân loại client dựa trên khả năng giữ bí mật credential trong môi trường triển khai:

| Loại client | Đặc điểm | Ví dụ thường gặp |
| --- | --- | --- |
| **Confidential client** | Có môi trường được kiểm soát để bảo vệ credential khỏi người dùng cuối và các bên không được phép. | Ứng dụng web có backend, dịch vụ chạy trên máy chủ, workload trong hạ tầng được quản lý. |
| **Public client** | Không thể bảo vệ một credential dùng chung khỏi người dùng hoặc phần mềm có quyền kiểm soát thiết bị. | SPA chạy trong trình duyệt, ứng dụng mobile hoặc desktop cài trên thiết bị người dùng. |

Phân loại này dựa trên khả năng thực tế của môi trường, không chỉ dựa trên tên nền tảng. Một ứng dụng web có backend có thể là confidential client vì backend giữ credential; nếu toàn bộ logic OAuth chạy trong trình duyệt thì nó là public client. Một dịch vụ tự động chạy trong hạ tầng không đáng tin cậy hoặc được phân phối cho khách hàng cũng không nên được coi là confidential chỉ vì nó không có giao diện người dùng.

**Không thể biến public client thành confidential client bằng cách nhúng `client_secret` vào mã nguồn.** Secret nằm trong JavaScript tải xuống trình duyệt, gói cài đặt mobile, tệp cấu hình hoặc binary có thể bị trích xuất. Giá trị đó không còn là bí mật riêng của ứng dụng. Public client thường dùng `token_endpoint_auth_method=none` và chứng minh quyền đổi authorization code bằng PKCE.

## 3. Web server application

Web server application có backend chạy trên máy chủ do tổ chức kiểm soát. Trình duyệt tương tác với ứng dụng, còn backend chịu trách nhiệm trao đổi token với OP. Đây là mô hình điển hình của confidential client.

### 3.1. Cấu hình và luồng phù hợp

- Dùng Authorization Code Flow; bật PKCE để bảo vệ authorization code ngay cả khi client có khả năng xác thực tại token endpoint.
- Đăng ký callback HTTPS cụ thể, ví dụ `https://portal.example.com/oidc/callback`.
- Xác thực client tại token endpoint bằng phương thức được OP hỗ trợ. Có thể dùng `private_key_jwt` hoặc mTLS khi cần xác thực dựa trên khóa; `client_secret_basic` có thể phù hợp với hệ thống đơn giản hơn nếu secret được bảo vệ tốt.
- Lưu private key hoặc secret trong secret manager, kho khóa hoặc cơ chế quản lý credential của nền tảng máy chủ. Hạn chế người và tiến trình có thể đọc credential.
- Backend nhận token và quản lý phiên ứng dụng. Trình duyệt thường chỉ nhận cookie phiên có thuộc tính bảo mật phù hợp, thay vì phải giữ toàn bộ token OAuth.

### 3.2. Sơ đồ trao đổi

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Trình duyệt
    participant W as Web server / Client
    participant OP as Authorization Server / OP

    U->>B: Mở ứng dụng và chọn đăng nhập
    B->>W: Yêu cầu đăng nhập
    W->>W: Tạo state, nonce và PKCE verifier/challenge
    W-->>B: Chuyển hướng đến authorization endpoint
    B->>OP: Yêu cầu authorization
    OP->>U: Xác thực và xử lý consent nếu cần
    OP-->>B: Trả authorization code về callback
    B->>W: Gửi callback cùng code và state
    W->>W: Kiểm tra state
    W->>OP: Đổi code, gửi PKCE verifier và client authentication
    OP-->>W: Trả ID token và access token (nếu được cấp)
    W->>W: Xác minh ID token, tạo phiên cục bộ
    W-->>B: Đặt cookie phiên an toàn
```

### 3.3. Các điểm bảo vệ

Backend phải kiểm tra `state`, xác minh ID token theo issuer, audience, chữ ký, thời hạn và nonce; đồng thời xác thực client đúng phương thức đã đăng ký. Redirect URI phải khớp với URI đã đăng ký theo quy tắc của OP. Không dùng wildcard hoặc callback do người dùng tùy ý cung cấp.

Cookie phiên nên có `Secure`, `HttpOnly` và `SameSite` phù hợp với luồng điều hướng. Ứng dụng cần phòng vệ CSRF cho các thao tác thay đổi trạng thái, quản lý thời gian sống và xoay vòng session identifier sau đăng nhập. Không ghi authorization code, access token, refresh token, secret hoặc private key vào log, URL, báo cáo lỗi hay hệ thống phân tích trình duyệt.

Nếu backend gọi API thay mặt người dùng, cần gắn access token với đúng Resource Server và scope. Không dùng ID token làm bearer credential cho API. Khi ứng dụng chỉ cần xác nhận đăng nhập, có thể giữ access token ở backend hoặc bỏ qua việc lưu nó nếu không cần gọi API được ủy quyền.

## 4. Single-Page Application (SPA)

SPA chạy phần lớn logic giao diện trong trình duyệt bằng JavaScript. Mã nguồn được tải về và thực thi trên thiết bị người dùng, nên người dùng có thể xem, sửa hoặc trích xuất mọi giá trị được nhúng trong ứng dụng. Vì vậy, SPA là public client.

### 4.1. Cấu hình và luồng phù hợp

- Dùng Authorization Code Flow với PKCE (`S256`), không dựa vào client secret.
- Đăng ký callback chính xác, ví dụ `https://app.example.com/auth/callback`.
- Đặt `token_endpoint_auth_method` là `none` nếu SPA trực tiếp đổi code tại token endpoint.
- Chỉ yêu cầu scope cần thiết và cấu hình CORS của token endpoint theo origin cụ thể của ứng dụng nếu OP hỗ trợ việc gọi trực tiếp từ trình duyệt.
- Kiểm tra `state`, nonce và kết quả OIDC trước khi tạo trạng thái đăng nhập trong ứng dụng.

PKCE bảo vệ authorization code bằng cách yêu cầu bên đổi code cung cấp `code_verifier` tương ứng với challenge đã gửi lúc bắt đầu. Nó không bảo vệ access token sau khi token đã được cấp và không ngăn được mã JavaScript độc hại đang chạy cùng origin đọc dữ liệu mà ứng dụng có thể truy cập.

### 4.2. Rủi ro lưu token trong trình duyệt

JavaScript trong cùng origin có thể truy cập dữ liệu mà ứng dụng lưu trong bộ nhớ hoặc Web Storage. Nếu kẻ tấn công khai thác được Cross-Site Scripting (XSS), token có thể bị đọc hoặc sử dụng thay mặt người dùng. `localStorage` tồn tại qua nhiều lần mở trang và có thể bị truy cập bởi JavaScript, nên không nên coi đây là kho an toàn cho refresh token hoặc access token có giá trị cao. Lưu token trong bộ nhớ làm giảm thời gian tồn tại sau khi tải lại trang nhưng không loại bỏ rủi ro XSS khi token còn hiệu lực.

Các biện pháp cần kết hợp:

- Áp dụng Content Security Policy (CSP), mã hóa đầu ra, kiểm soát dependency và tránh chèn HTML không tin cậy để giảm nguy cơ XSS.
- Giữ token ở phạm vi và thời gian ngắn nhất có thể; tránh đưa token vào URL, lịch sử trình duyệt, log hoặc thông tin telemetry.
- Nếu OP cấp refresh token cho public client, cần cơ chế bảo vệ như refresh token rotation hoặc sender-constrained refresh token theo chính sách của OP; phát hiện việc tái sử dụng token đã xoay vòng và thu hồi chuỗi token khi cần.
- Chỉ cho phép origin CORS cụ thể. CORS kiểm soát việc trình duyệt cho phép JavaScript đọc phản hồi cross-origin; nó không phải cơ chế xác thực client và không thay thế xác minh token.
- Cân nhắc Backend for Frontend (BFF): backend giữ token, còn trình duyệt dùng cookie phiên. BFF giảm việc token OAuth xuất hiện trong JavaScript nhưng vẫn cần phòng vệ CSRF, XSS và quản lý phiên đúng cách.

Không sử dụng Implicit Flow cho ứng dụng mới. Authorization Code Flow với PKCE là lựa chọn phù hợp cho SPA hiện đại; nếu kiến trúc có thể bổ sung backend, BFF là một lựa chọn giúp giảm lượng credential mà trình duyệt trực tiếp nắm giữ.

## 5. Native application: mobile và desktop

Native app được cài đặt trên thiết bị của người dùng, ví dụ ứng dụng iOS, Android hoặc desktop. Nhà phát triển không kiểm soát hoàn toàn thiết bị, vì vậy ứng dụng native cũng là public client. Mã nguồn có thể bị phân tích và secret nhúng trong binary không thể được xem là bí mật dùng chung.

### 5.1. Luồng đăng nhập

Native app nên dùng Authorization Code Flow với PKCE và mở **external user-agent** (thường là trình duyệt hệ thống) để người dùng xác thực tại OP. Trình duyệt hệ thống cho phép tận dụng phiên SSO và các biện pháp bảo vệ của trình duyệt; ứng dụng không nên thu thập mật khẩu OP trong một web view do chính nó kiểm soát.

Ứng dụng tạo `state`, `nonce` và PKCE verifier trước khi mở trình duyệt. Sau khi OP xác thực, trình duyệt chuyển authorization code về redirect URI của ứng dụng. Ứng dụng đối chiếu `state`, gửi code cùng verifier đến token endpoint và xử lý token theo chính sách lưu trữ của nền tảng.

### 5.2. Các kiểu redirect URI

| Kiểu callback | Cách hoạt động | Lưu ý bảo mật |
| --- | --- | --- |
| **App-claimed HTTPS URI** | Hệ điều hành liên kết domain HTTPS đã xác minh với ứng dụng, chẳng hạn Universal Links hoặc Android App Links. | Có thể giảm nguy cơ ứng dụng khác chiếm callback; cần cấu hình và xác minh domain đúng cách. |
| **Private-use URI scheme** | Dùng scheme riêng của ứng dụng, thường theo dạng reverse-domain, ví dụ `com.example.mobile:/oauth2redirect`. | Scheme có thể bị ứng dụng khác đăng ký trùng; PKCE và kiểm tra state rất quan trọng. |
| **Loopback redirect** | Ứng dụng desktop mở cổng loopback trên thiết bị, ví dụ địa chỉ localhost với cổng động. | Chỉ phù hợp với ứng dụng native trên thiết bị có loopback; tuân thủ quy tắc về địa chỉ và cổng của nền tảng/tiêu chuẩn. |

Authorization Server cần áp dụng quy tắc đăng ký redirect dành cho native app. Một số chi tiết như cổng loopback có thể được xử lý linh hoạt theo tiêu chuẩn native app, nhưng không nên tự mở rộng wildcard cho domain hoặc đường dẫn tùy ý. Khi có thể, ưu tiên app-claimed HTTPS URI đã được xác minh.

### 5.3. Lưu trữ và bảo vệ token

Nếu ứng dụng cần lưu refresh token để duy trì phiên, hãy dùng kho bảo mật do hệ điều hành cung cấp, chẳng hạn Keychain hoặc Android Keystore-backed storage, và giới hạn khả năng truy cập theo ứng dụng. Tránh lưu token trong tệp văn bản, log, clipboard hoặc vùng backup không được bảo vệ. Dùng khóa thiết bị và sinh trắc học có thể tăng mức bảo vệ khi truy cập dữ liệu cục bộ, nhưng không thay thế xác minh token ở server.

Ứng dụng phải xử lý callback chỉ cho giao dịch đã khởi tạo, tránh chấp nhận code đến từ intent hoặc URL không liên quan. PKCE giảm nguy cơ ứng dụng khác chặn authorization code rồi đổi code thành token; `state` liên kết callback với yêu cầu ban đầu. Secret nhúng trong ứng dụng native không phải phương thức xác thực client đáng tin cậy.

## 6. Workload tự động và service-to-service

Workload tự động là tiến trình hoặc dịch vụ gọi API mà không có người dùng tương tác tại thời điểm lấy token. Ví dụ gồm job xử lý dữ liệu theo lịch, worker trong hàng đợi, dịch vụ backend gọi một API nội bộ hoặc tác vụ triển khai. Trong trường hợp này, client đại diện cho workload hoặc service principal, không phải người dùng cuối.

### 6.1. Client Credentials Grant

Khi một dịch vụ cần quyền truy cập bằng danh tính của chính nó, OAuth 2.0 thường dùng **Client Credentials Grant**. Client xác thực với token endpoint và yêu cầu access token có scope được cấp. Không có authorization code, redirect URI hay consent tương tác của người dùng trong luồng này.

```mermaid
sequenceDiagram
    participant S as Workload / Client
    participant AS as Authorization Server
    participant API as Resource Server

    S->>AS: Xác thực client và yêu cầu token (client_credentials)
    AS->>AS: Kiểm tra client, credential và scope
    AS-->>S: Trả access token
    S->>API: Gọi API với access token
    API->>API: Xác minh token, audience và quyền
    API-->>S: Trả kết quả được phép
```

Access token cần có audience phù hợp với API đích và scope tối thiểu cần thiết. Resource Server phải kiểm tra token và quyền truy cập trên từng thao tác. Một token đại diện cho workload không đồng nghĩa với danh tính người dùng cuối; không dùng nó để giả định có một người dùng đang đăng nhập.

### 6.2. Xác thực workload

Các lựa chọn thường gặp gồm:

- **`private_key_jwt`:** workload dùng private key để ký JWT client assertion; Authorization Server xác minh bằng public key đã đăng ký hoặc JWKS. Private key cần được bảo vệ trong kho khóa hoặc dịch vụ quản lý khóa.
- **mTLS:** workload dùng chứng thư client để xác thực ở tầng TLS. Cách này phù hợp khi hạ tầng có thể quản lý chứng thư, phân phối và xoay vòng khóa.
- **Client secret:** có thể dùng trong hệ thống đơn giản nếu secret được tạo ngẫu nhiên, lưu trong secret manager, phân quyền truy cập và xoay vòng. Không đặt secret trong repository, image công khai, biến cấu hình có thể đọc rộng rãi hoặc log.
- **Workload identity federation:** workload lấy bằng chứng danh tính ngắn hạn từ môi trường thực thi hoặc nền tảng tin cậy, rồi dùng cơ chế trao đổi được Authorization Server hỗ trợ để nhận token. Cách này giảm nhu cầu phân phối secret tĩnh dài hạn; cần giới hạn issuer, subject, audience và điều kiện trust.

Không nên dùng một credential dài hạn chung cho mọi dịch vụ hoặc mọi môi trường. Mỗi workload nên có danh tính riêng, quyền tối thiểu, phạm vi tài nguyên cụ thể và khả năng thu hồi độc lập. Ưu tiên token thời hạn ngắn; nếu cần chứng minh token chỉ được dùng bởi client giữ khóa, cân nhắc access token ràng buộc với sender như mTLS hoặc DPoP khi hệ thống hỗ trợ.

### 6.3. Khi nào không dùng Client Credentials?

Nếu dịch vụ gọi API thay mặt một người dùng và quyền truy cập phụ thuộc vào consent hoặc quyền của người dùng đó, Client Credentials không thể tự đại diện cho người dùng. Hệ thống cần một luồng delegated authorization phù hợp, chẳng hạn Authorization Code Flow ở bước người dùng cấp quyền, sau đó backend quản lý token được cấp theo chính sách. Không dùng mật khẩu người dùng trong job tự động và không dùng Resource Owner Password Credentials Grant cho thiết kế mới.

## 7. So sánh bốn kiểu client

| Tiêu chí | Web server | SPA | Native app | Workload tự động |
| --- | --- | --- | --- | --- |
| Môi trường thực thi | Backend do tổ chức quản lý | JavaScript trong trình duyệt | Thiết bị người dùng | Máy chủ, container, job hoặc môi trường chạy dịch vụ |
| Phân loại thường gặp | Confidential | Public | Public | Confidential nếu môi trường giữ credential an toàn |
| Luồng phổ biến | Authorization Code + PKCE | Authorization Code + PKCE | Authorization Code + PKCE | Client Credentials hoặc liên kết danh tính workload |
| Redirect URI | Callback HTTPS đã đăng ký | Callback HTTPS đã đăng ký | App-claimed HTTPS, private-use scheme hoặc loopback | Thường không cần redirect URI |
| Xác thực tại token endpoint | Secret, private key JWT hoặc mTLS | `none`; PKCE bảo vệ việc đổi code | `none`; PKCE bảo vệ việc đổi code | Private key JWT, mTLS, secret hoặc federation |
| Lưu token | Thường ở backend | Bộ nhớ trình duyệt hoặc backend qua BFF | Kho bảo mật của hệ điều hành | Bộ nhớ tiến trình hoặc kho bí mật/khóa của workload |
| Danh tính được đại diện | Người dùng đã đăng nhập khi gọi API thay mặt họ | Người dùng đã đăng nhập | Người dùng đã đăng nhập | Chính workload/dịch vụ, trừ khi có luồng delegated riêng |

Đây là các mô hình phổ biến, không phải quy tắc phân loại chỉ dựa vào tên ứng dụng. Ví dụ, một sản phẩm có thể có SPA làm giao diện và backend BFF làm confidential client; khi đó trình duyệt không trực tiếp giữ client credential hoặc token OAuth.

## 8. Quy trình đăng ký client an toàn

Khi tích hợp một ứng dụng với OP hoặc Authorization Server, có thể thực hiện theo trình tự sau:

1. **Xác định chủ thể và mục đích:** client đại diện cho người dùng hay workload? Nó cần xác thực người dùng, truy cập API thay mặt người dùng hay gọi API bằng quyền của chính dịch vụ?
2. **Chọn loại client:** xác định môi trường có thực sự giữ được credential hay không. Không khai báo public client thành confidential chỉ để dùng secret.
3. **Chọn grant tối thiểu:** dùng Authorization Code + PKCE cho đăng nhập người dùng; dùng Client Credentials cho quyền của workload; tránh bật các grant không được ứng dụng sử dụng.
4. **Khai báo redirect URI chính xác:** chỉ đăng ký callback thuộc quyền kiểm soát của ứng dụng; kiểm tra scheme, host, port và path theo quy tắc nền tảng.
5. **Chọn phương thức xác thực client:** public client dùng `none` kết hợp PKCE; confidential client chọn phương thức được OP hỗ trợ và phù hợp khả năng bảo vệ khóa.
6. **Giới hạn scope và audience:** chỉ yêu cầu quyền cần thiết, giới hạn API nhận token và áp dụng consent/chính sách cấp quyền phù hợp.
7. **Bảo vệ credential và token:** dùng secret manager hoặc kho khóa, phân quyền truy cập, không ghi bí mật vào log và có quy trình xoay vòng.
8. **Kiểm tra vòng đời:** theo dõi chủ sở hữu, môi trường, callback, grant, credential, ngày hết hạn và thu hồi client khi không còn sử dụng.

Ví dụ cấu hình khái niệm cho một web server confidential client:

```json
{
  "client_name": "Employee Portal",
  "redirect_uris": ["https://portal.example.com/oidc/callback"],
  "grant_types": ["authorization_code", "refresh_token"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "private_key_jwt",
  "scope": "openid profile"
}
```

Ví dụ cấu hình khái niệm cho một SPA public client:

```json
{
  "client_name": "Employee Portal SPA",
  "redirect_uris": ["https://app.example.com/auth/callback"],
  "grant_types": ["authorization_code"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "none",
  "scope": "openid profile"
}
```

Đây là ví dụ metadata để minh họa quyết định thiết kế; tên trường được OP hỗ trợ, giá trị mặc định và điều kiện bắt buộc có thể khác theo phiên bản giao thức hoặc nhà cung cấp. Hãy đối chiếu metadata và tài liệu đăng ký của OP trước khi áp dụng.

## 9. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Nhúng `client_secret` trong SPA hoặc ứng dụng mobile | Secret có thể bị trích xuất và dùng để mạo danh client. | Đăng ký là public client, dùng Authorization Code + PKCE. |
| Dùng wildcard hoặc callback không được kiểm soát | Authorization code có thể bị chuyển đến endpoint của kẻ tấn công. | Đăng ký redirect URI chính xác và loại bỏ callback cũ. |
| Cho SPA giữ refresh token dài hạn mà không có biện pháp bảo vệ | XSS hoặc rò rỉ dữ liệu trình duyệt có thể chiếm phiên lâu dài. | Cân nhắc BFF; nếu cấp refresh token cho public client, áp dụng rotation hoặc sender constraint. |
| Dùng CORS thay cho xác thực client | Origin được phép đọc phản hồi không chứng minh ứng dụng hợp lệ. | Xác minh client/token theo giao thức; cấu hình CORS chỉ như một lớp chính sách trình duyệt. |
| Dùng cùng một secret cho nhiều workload | Một dịch vụ bị xâm nhập có thể làm lộ danh tính của các dịch vụ khác. | Cấp danh tính và credential riêng, giới hạn quyền và xoay vòng độc lập. |
| Dùng Client Credentials để thay người dùng | API không nhận được ngữ cảnh ủy quyền và consent của người dùng. | Dùng delegated flow phù hợp nếu hành động được thực hiện thay mặt người dùng. |
| Bật mọi grant khi đăng ký client | Tăng bề mặt tấn công và làm khó việc rà soát. | Chỉ bật grant và scope mà ứng dụng thực sự cần. |
| Dùng Implicit Flow hoặc password grant cho ứng dụng mới | Làm tăng rủi ro lộ token hoặc xử lý thông tin xác thực người dùng không an toàn. | Dùng Authorization Code + PKCE hoặc luồng máy-máy phù hợp. |

## 10. Checklist rà soát

Trước khi đưa tích hợp vào sử dụng, hãy xác nhận:

- [ ] Client được phân loại public/confidential theo khả năng giữ credential của môi trường thực tế.
- [ ] Grant và response type chỉ gồm những gì ứng dụng cần.
- [ ] Authorization Code Flow dùng PKCE; callback được đăng ký chính xác và kiểm tra `state`/`nonce`.
- [ ] Public client không chứa client secret; confidential client lưu credential trong kho được bảo vệ.
- [ ] Scope, audience và quyền tại Resource Server được giới hạn theo nhu cầu.
- [ ] Token được lưu và truyền qua kênh phù hợp; không xuất hiện trong URL hoặc log.
- [ ] Refresh token của public client có biện pháp chống phát lại phù hợp nếu được cấp.
- [ ] Workload có danh tính riêng, credential ngắn hạn hoặc cơ chế federation khi khả thi.
- [ ] Có quy trình xoay vòng, thu hồi credential và vô hiệu hóa client khi cần.

Khi chọn cấu hình, hãy bắt đầu từ câu hỏi **client chạy ở đâu và ai có thể đọc được credential của nó?** Backend được kiểm soát có thể bảo vệ khóa và hoạt động như confidential client; mã chạy trong trình duyệt hoặc thiết bị người dùng phải được xem là public client; workload tự động cần danh tính máy-với-máy và quyền tối thiểu. Từ đó mới chọn grant, redirect URI, phương thức xác thực và cách lưu token phù hợp.
