# Client trong mô hình OAuth 2.0

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Xác định vai trò **Client** trong OAuth 2.0, phân biệt với Resource Owner, Authorization Server và Resource Server.
- Phân loại **public client** và **confidential client** dựa trên khả năng giữ bí mật thông tin xác thực.
- Giải thích cách Client nhận, lưu giữ, sử dụng và gia hạn **opaque access token** mà không cần đọc nội dung token.
- Chọn luồng cấp quyền phù hợp; hiểu vai trò của authorization code, PKCE, redirect URI, scope và audience.
- Xử lý token hết hạn, bị thu hồi, thiếu quyền hoặc lỗi hệ thống mà không làm suy yếu cơ chế bảo mật.

## 1. Client là ai trong OAuth 2.0?

Trong OAuth 2.0, **Client** là ứng dụng yêu cầu quyền truy cập vào tài nguyên được bảo vệ và sử dụng quyền đã được cấp để gọi **Resource Server**. Client có thể là ứng dụng web, ứng dụng điện thoại, dịch vụ backend hoặc chương trình chạy theo lịch.

Ví dụ: Một ứng dụng quản lý đơn hàng cần hiển thị lịch sử mua sắm của người dùng. Ứng dụng đóng vai trò **Client**; API đơn hàng là **Resource Server**; hệ thống cấp token là **Authorization Server**. Khi người dùng là chủ sở hữu dữ liệu và cho phép ứng dụng truy cập, họ đóng vai trò **Resource Owner**.

| Vai trò | Câu hỏi trọng tâm | Ví dụ |
|---|---|---|
| Resource Owner | Ai có thẩm quyền cấp quyền đối với tài nguyên? | Người dùng sở hữu dữ liệu đơn hàng. |
| Client | Ứng dụng nào yêu cầu và sử dụng quyền truy cập? | Website hoặc app quản lý đơn hàng. |
| Authorization Server (AS) | Ai cấp access token và quản lý quyền được cấp? | Dịch vụ OAuth của tổ chức. |
| Resource Server (RS) | Ai nhận token và bảo vệ tài nguyên? | API đơn hàng. |

**Client không nhất thiết là trình duyệt**: một dịch vụ backend gửi yêu cầu tự động cũng là OAuth Client. Đồng thời, Client không phải lúc nào cũng đại diện cho một người dùng; trong luồng **client credentials**, ứng dụng có thể truy cập tài nguyên dưới định danh của chính nó.

**OAuth 2.0 là khung ủy quyền truy cập**, không tự động là một giao thức đăng nhập. Nếu cần xác thực danh tính người dùng cho Client, thường sử dụng **OpenID Connect (OIDC)** ở lớp phía trên OAuth 2.0.

## 2. Client làm gì và không làm gì?

Ở góc nhìn một hệ thống dùng **opaque access token**, Client có các nhiệm vụ chính:

1. Đăng ký với AS theo cấu hình phù hợp, có định danh **client_id** và các thông tin như redirect URI, phương thức xác thực Client, grant type được phép dùng.
2. Bắt đầu luồng xin cấp quyền, yêu cầu **scope** và tài nguyên đích khi cần.
3. Nhận access token thông qua luồng OAuth đã được AS cho phép.
4. Bảo vệ token khi lưu trữ, truyền qua mạng và dùng token gọi Resource Server.
5. Theo dõi thời hạn được thông báo, chủ động xin token mới hoặc yêu cầu người dùng cấp quyền lại theo chính sách.
6. Xử lý các phản hồi từ RS và AS, ví dụ token không hợp lệ, thiếu scope hoặc yêu cầu đăng nhập lại.

Resource Server mới là thành phần quyết định một request tới API có được phép hay không. Với opaque token, RS có thể gọi **token introspection** tới AS để lấy trạng thái **active**, scope, audience và metadata cần thiết. **Client không được tự suy đoán tính hợp lệ từ hình dạng opaque token**; một token trông đúng định dạng vẫn có thể hết hạn, bị thu hồi hoặc không dành cho API được gọi.

~~~mermaid
flowchart LR
    RO["Resource Owner<br/>Người dùng"] -->|"Ủy quyền khi cần"| AS["Authorization Server"]
    C["Client<br/>Ứng dụng"] -->|"Xin cấp quyền / nhận token"| AS
    C -->|"Gọi API với Bearer token"| RS["Resource Server<br/>API"]
    RS -->|"Introspection nếu áp dụng"| AS
~~~

Trong một sản phẩm, cùng một hệ thống có thể vận hành ở nhiều vai trò: backend của ứng dụng có thể vừa là **Client** khi gọi API bên ngoài, vừa là **Resource Server** khi cung cấp API cho ứng dụng khác. Phải phân biệt vai trò theo **từng lượt tương tác**, thay vì mặc định mỗi phần mềm chỉ có một vai trò.

## 3. Public Client và Confidential Client

OAuth phân loại Client theo **khả năng bảo vệ thông tin xác thực Client**, không chỉ theo nhãn “web”, “mobile” hay “backend”.

| Đặc điểm | Public Client | Confidential Client |
|---|---|---|
| Có thể bảo vệ client secret dài hạn? | Không thể đảm bảo; mã hoặc dữ liệu có thể bị người dùng hay kẻ tấn công đọc. | Có thể bảo vệ thông tin xác thực trong môi trường máy chủ kiểm soát được. |
| Ví dụ phổ biến | Single-page application (SPA) chạy trong trình duyệt; ứng dụng mobile/native phân phối cho người dùng. | Backend web chạy trên máy chủ; dịch vụ server-to-server. |
| Cách chứng minh danh tính ở token endpoint | Không dựa vào secret nhúng trong ứng dụng; authorization code + PKCE bảo vệ trao đổi code. | Xác thực Client theo phương thức AS cho phép, ví dụ client_secret_basic hoặc private_key_jwt. |
| Rủi ro đặc trưng | Rò rỉ token qua JavaScript độc hại, thiết bị hoặc lưu trữ không an toàn. | Lộ secret/khóa riêng từ cấu hình, log, pipeline hoặc máy chủ. |

Một **client_id** giúp AS định danh ứng dụng được đăng ký; nó **không phải bí mật** và bản thân nó **không xác thực Client**. Đặt **client_secret** trong mã JavaScript, ứng dụng mobile hoặc gói cài đặt không biến ứng dụng đó thành confidential client. Bí mật có thể bị trích xuất từ môi trường phân phối.

### Phân biệt hai kiến trúc web thường gặp

**SPA trực tiếp làm Client:** Mã trong trình duyệt tham gia luồng authorization code + PKCE và có thể nhận access token. Cần kiểm soát XSS, nơi lưu token, vòng đời token và cách gọi API. Không nhúng client secret vào SPA.

**Backend for Frontend (BFF):** Backend đáng tin cậy là OAuth Client, xử lý token ở phía máy chủ. Trình duyệt giao tiếp với BFF bằng phiên ứng dụng, thường qua cookie an toàn; BFF sử dụng access token để gọi API. Cách này hạn chế phơi bày token OAuth cho mã phía trình duyệt nhưng đòi hỏi thiết kế session, cookie, CSRF và bảo vệ backend đúng cách.

Không thể chọn kiến trúc chỉ bằng tiêu chí “opaque hay JWT”; phải xét môi trường chạy Client, bề mặt tấn công, độ nhạy dữ liệu và vận hành.

## 4. Đăng ký Client: các cấu hình cần hiểu

Trước khi nhận token, Client thường phải được AS nhận biết thông qua đăng ký tĩnh hoặc động. Các thuộc tính quan trọng gồm:

| Thuộc tính | Ý nghĩa thực tế |
|---|---|
| **client_id** | Mã định danh Client khi giao tiếp với AS. |
| **redirect_uri** | Điểm nhận phản hồi sau bước ủy quyền ở các luồng có chuyển hướng; cần được đăng ký và kiểm tra chính xác theo chính sách. |
| **grant_types** | Các cơ chế Client được phép dùng, ví dụ authorization_code hoặc client_credentials. |
| **response_types** | Kiểu phản hồi từ authorization endpoint, như code. |
| **token_endpoint_auth_method** | Phương thức Client xác thực ở token endpoint; public client có thể không dùng xác thực Client bằng secret. |
| **scope được phép** | Tập quyền Client có thể yêu cầu, nhưng quyền thực cấp còn do AS và chính sách quyết định. |
| **Tài nguyên/audience đích** | API mà token dự kiến được sử dụng; cách khai báo phụ thuộc AS và giao thức mở rộng được hỗ trợ. |

**Scope** diễn tả quyền thao tác, chẳng hạn **orders:read**. **Audience** diễn tả nơi token được phép sử dụng, chẳng hạn **orders-api**. Client phải xin token với quyền tối thiểu và dùng cho đúng tài nguyên đích. Resource Server là bên thực thi kiểm tra audience và scope khi chấp nhận token.

Một cách tiêu chuẩn để Client chỉ rõ tài nguyên đích, **nếu AS hỗ trợ**, là tham số **resource** theo [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707). Một số nhà cung cấp dùng tham số **audience** riêng; không nên coi đây là tham số bắt buộc của OAuth 2.0 ở mọi AS.

## 5. Authorization Code + PKCE: Client nhận opaque access token như thế nào?

Với ứng dụng có tương tác người dùng, **authorization code flow kết hợp PKCE** là lựa chọn phổ biến được khuyến nghị trong OAuth hiện đại. PKCE (Proof Key for Code Exchange) ràng buộc lần đổi authorization code với Client đã khởi tạo yêu cầu, giảm nguy cơ code bị chặn rồi sử dụng trái phép.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant B as Trình duyệt
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Muốn xem đơn hàng
    C->>C: Tạo code_verifier, code_challenge và state
    C->>B: Chuyển tới authorization endpoint
    B->>AS: client_id, scope, redirect_uri, PKCE challenge, state
    AS->>U: Xác thực và xin chấp thuận khi cần
    AS-->>B: Redirect về Client với code và state
    B-->>C: Chuyển authorization code
    C->>C: Kiểm tra state / ngữ cảnh luồng
    C->>AS: Đổi code + code_verifier (và xác thực Client nếu cần)
    AS-->>C: opaque access token, thời hạn, metadata
    C->>RS: Authorization: Bearer <opaque_token>
    RS->>AS: Introspection nếu RS triển khai
    AS-->>RS: Trạng thái token và quyền được phép tiết lộ
    RS-->>C: Kết quả API theo chính sách truy cập
~~~

### Bước 1 — Khởi tạo yêu cầu ủy quyền

Client tạo **code_verifier** ngẫu nhiên đủ mạnh và tính **code_challenge** theo phương thức **S256**. Client cũng tạo và gắn **state** không thể đoán với giao dịch ủy quyền, sau đó chuyển trình duyệt người dùng đến authorization endpoint.

~~~http
GET /authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders%3Aread&state=STATE_RANDOM&code_challenge=CHALLENGE_S256&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
~~~

Yêu cầu này là ví dụ minh họa. Các giá trị **STATE_RANDOM** và **CHALLENGE_S256** phải được tạo thật bằng cách thức an toàn, không dùng chuỗi cố định. Nếu AS hỗ trợ **resource indicator**, Client có thể bổ sung resource tương ứng với API đích.

AS xác thực Resource Owner, áp dụng chính sách cấp quyền và chuyển hướng về redirect URI đã đăng ký với một **authorization code** ngắn hạn. Việc phát hành token có thể đòi hỏi sự chấp thuận của người dùng, nhưng không phải tất cả trường hợp đều luôn hiển thị màn hình consent.

### Bước 2 — Đổi authorization code lấy token

Client kiểm tra **state** phù hợp với yêu cầu đang chờ, sau đó gửi code và **code_verifier** tới token endpoint:

~~~http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_RECEIVED&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&client_id=orders-web&code_verifier=ORIGINAL_VERIFIER
~~~

Ví dụ thể hiện kiểu yêu cầu của **public client**. Confidential client còn phải xác thực đúng cách được AS cấu hình; không nên sao chép ví dụ này cho confidential client mà bỏ bước xác thực. PKCE có thể và nên được dùng cả với confidential client khi phù hợp.

Token endpoint có thể trả:

~~~json
{
  "access_token": "opq_Ud6wKc8XJ4rN1bQ0yT",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

Đây là **opaque access token** minh họa. Client chỉ cần giữ giá trị **access_token**, biết **token_type**, **expires_in** và scope được cấp. Nó **không cần giải mã token** để tìm user ID, audience hay thời hạn. Thời gian hiệu lực do AS trả về qua **expires_in** hoặc cơ chế tin cậy khác; Client không suy luận từ chuỗi token.

**Refresh token** có thể được cấp tùy chính sách, loại Client và grant được sử dụng; không nên mặc định mọi phản hồi đều có refresh token. Nếu sử dụng OIDC, AS có thể trả thêm **ID token**, nhưng ID token không được dùng thay access token để gọi Resource Server.

### Bước 3 — Dùng token để gọi API

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_Ud6wKc8XJ4rN1bQ0yT
~~~

Tại Resource Server, token được kiểm tra theo cơ chế của API. Trong kiến trúc opaque token, RS thường gọi **introspection endpoint** của AS và xác minh **active**, audience, scope và các ràng buộc khác. Sau đó RS kiểm tra quyền trên **đơn hàng 123**.

Client chỉ nhận kết quả API hoặc lỗi thích hợp. **Client không mặc nhiên có quyền gọi introspection endpoint**; endpoint này thường dành cho Resource Server hoặc thành phần đã được AS ủy quyền xác thực. Cơ chế xác minh phía RS là trách nhiệm riêng, không nên đưa thông tin xác thực introspection vào ứng dụng công khai.

## 6. Client Credentials: trường hợp không có người dùng tương tác

Một dịch vụ đồng bộ hóa chạy theo lịch cần gọi **inventory-api** dưới danh tính của chính nó. Khi Client có thể xác thực an toàn với AS và grant phù hợp đã được cấp phép, luồng **client_credentials** có thể được dùng:

~~~http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-client-da-duoc-ma-hoa-phu-hop>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread
~~~

Phản hồi có thể là một opaque access token được cấp cho dịch vụ; RS xác thực và kiểm tra quyền theo chính sách của nó. Trong luồng này **không có bước người dùng nhấn đồng ý**, và token không nên bị diễn giải là đại diện cho một người dùng cụ thể.

Client credentials **chỉ phù hợp với Client có thể bảo vệ thông tin xác thực**, không dùng cho SPA hoặc app mobile phân phối công khai với client secret nhúng sẵn. OAuth còn có nhiều cơ chế cấp token khác nhưng việc chọn grant phải theo yêu cầu và khuyến nghị bảo mật hiện hành; tránh triển khai luồng implicit hoặc Resource Owner Password Credentials cho ứng dụng mới.

## 7. Đặc thù của Client khi dùng opaque access token

Opaque access token có thể chỉ là chuỗi ngẫu nhiên. Client phải xem nó như **giá trị bí mật cần truyền nguyên vẹn**.

| Tình huống | Việc Client nên làm | Lỗi cần tránh |
|---|---|---|
| Nhận token | Đọc trường **access_token**, **token_type**, **expires_in** trong phản hồi tin cậy. | Cắt chuỗi hoặc giả định cấu trúc JWT. |
| Lưu token | Dùng nơi lưu phù hợp với mô hình ứng dụng và bảo vệ khỏi truy cập trái phép. | Ghi token vào log, analytics, URL, console hoặc lưu trữ công khai. |
| Gọi RS | Gửi theo HTTP **Authorization: Bearer** qua TLS. | Đưa token vào query string hoặc gửi sang API không đúng đích. |
| Theo dõi hết hạn | Dựa trên TTL/token response và thời điểm nhận; chuẩn bị xin lại token đúng quy định. | Tìm claim exp bằng cách tự decode opaque token. |
| Phát hiện thu hồi | Xử lý lỗi **invalid_token**/401; xin token mới hoặc yêu cầu ủy quyền lại khi hợp lệ. | Nghĩ rằng token còn dùng được vì vẫn nằm trong bộ nhớ. |
| Thay đổi scope/audience | Yêu cầu cấp token mới cho quyền và tài nguyên đúng. | Tự thêm quyền hoặc tái sử dụng token của API khác. |

Một phân biệt quan trọng: **Client caching token** nhằm tái sử dụng access token còn hạn; **RS caching kết quả introspection** nhằm giảm số lần kiểm tra với AS. Hai loại cache thuộc hai vai trò khác nhau, có rủi ro khác nhau. Client không thể tự quyết token đã bị thu hồi hay chưa bằng cách chỉ nhìn vào cache cục bộ.

### Khi Client gặp lỗi API

- **401 Unauthorized / invalid_token:** token không được RS chấp nhận hoặc đã hết hiệu lực. Client có thể thử luồng lấy token mới theo chính sách đã cấp, rồi gửi lại request **có giới hạn** nếu an toàn; nếu thất bại thì yêu cầu người dùng ủy quyền lại hoặc báo lỗi.
- **403 Forbidden / insufficient_scope:** token có thể hợp lệ nhưng thiếu quyền cần thiết. Không nên lặp lại cùng một request liên tục bằng cùng token; cần quy trình xin quyền thích hợp, nếu được phép, hoặc thông báo thiếu quyền.
- **503 Service Unavailable, timeout, lỗi mạng:** có thể là sự cố tạm thời tại API hoặc hệ thống phụ thuộc. Client áp dụng timeout, retry có giới hạn và backoff, đồng thời tránh tự động phát lại thao tác tạo/sửa dữ liệu có thể gây tác dụng phụ nếu không có cơ chế idempotency.
- **Lỗi token endpoint:** xử lý phản hồi OAuth phù hợp, không sử dụng token không đầy đủ và không ghi access/refresh token vào log để gỡ lỗi.

Không có quy tắc rằng mọi mã 401 đều nên làm mới token vô hạn. Client cần tránh **vòng lặp refresh hoặc login**, giới hạn số lần thử và phân biệt lỗi xác thực với thiếu quyền.

## 8. Quản lý vòng đời token từ phía Client

Giả sử AS cấp token với **expires_in = 600** giây. Client có thể ghi nhận thời điểm nhận phản hồi và lên kế hoạch lấy token mới trước khi hết hạn một khoảng nhỏ để tránh request đang chạy bị lỗi. Khoảng đệm phải được chọn theo đồng hồ, độ trễ và chính sách thực tế; không được tự kéo dài hiệu lực khi đã hết hạn.

~~~text
Nhận access token tại thời điểm t0
  |
  |--- Gọi API khi token có thể sử dụng
  |
  |--- Gần hết thời hạn -> xin token mới nếu có cơ chế được cấp
  |
  |--- Refresh thành công -> thay token cũ, bảo vệ token mới
  |
  |--- Refresh thất bại hoặc bị từ chối -> dừng dùng token cũ,
  |                                   yêu cầu ủy quyền lại khi cần
  |
  +--- Người dùng đăng xuất -> xóa thông tin phiên/token phía Client,
                               kết hợp cơ chế vô hiệu hóa ở AS nếu áp dụng
~~~

Nếu AS cấp **refresh token**, Client phải bảo vệ nó nghiêm ngặt vì nó có thể được dùng để lấy nhiều access token. AS có thể áp dụng **rotation**, sender constraint, giới hạn thời gian sống và thu hồi theo chính sách, đặc biệt với public client. Khi refresh token được xoay vòng, Client phải thay giá trị cũ bằng giá trị mới và xử lý trường hợp refresh token cũ bị từ chối. Khi nhiều request cùng gặp token sắp hết hạn, nên phối hợp để tránh nhiều lượt refresh đồng thời gây xung đột.

**Đăng xuất ở Client** (xóa trạng thái local) và **thu hồi ở AS** là hai thao tác khác nhau. Xóa token khỏi bộ nhớ Client không bảo đảm token đã bị lộ mất hiệu lực tại mọi RS. Nếu hệ thống cung cấp token revocation endpoint, Client sử dụng theo hợp đồng và quyền được cấp; RS có thể vẫn chịu ảnh hưởng bởi caching introspection.

## 9. Bảo vệ Client trước các lỗi bảo mật thường gặp

### Ràng buộc luồng ủy quyền

- Dùng **authorization code + PKCE với S256**, đặc biệt cho public client; lưu code_verifier theo giao dịch và không tiết lộ cho bên ngoài.
- Dùng **state** hoặc cơ chế ràng buộc request tương đương để bảo vệ quá trình chuyển hướng khỏi CSRF và nhầm phản hồi. Không dùng state cố định, dễ đoán.
- Đăng ký và xác minh **redirect URI** đúng chính sách; tránh redirect mở, wildcard không kiểm soát và lạm dụng đường dẫn callback.
- Chỉ giao tiếp với các endpoint AS đã tin cậy. Nếu Client có thể dùng nhiều AS, phải xử lý rủi ro trộn lẫn phản hồi giữa các AS (**mix-up attack**) theo thiết kế.
- Với **native app**, ưu tiên trình duyệt hệ thống và cơ chế redirect an toàn phù hợp nền tảng; không thu thập mật khẩu của người dùng trong giao diện WebView nhúng tự xây dựng.

### Bảo vệ access token và refresh token

- Luôn sử dụng **HTTPS/TLS** khi gọi AS và RS; không gửi Bearer token qua URL, referrer hoặc thông điệp phân tích hành vi.
- Giảm **scope**, thời hạn sống và audience theo nhu cầu; một token dành cho orders-api không được tái sử dụng cho payments-api.
- Với trình duyệt, giảm XSS bằng kiểm soát dữ liệu, CSP phù hợp và giới hạn mã bên thứ ba. Nếu dùng BFF/session cookie, đặt các thuộc tính cookie phù hợp (**Secure**, **HttpOnly**, **SameSite** theo luồng) và áp dụng cơ chế chống CSRF thích hợp.
- Với backend, lưu secret/khóa ở kho bí mật hoặc cơ chế bảo vệ tương đương, kiểm soát quyền truy cập và xoay vòng khi cần. Không commit secret vào mã nguồn.
- Chỉ yêu cầu quyền thực sự cần thiết và thông báo rõ trường hợp cần người dùng cho phép quyền bổ sung.

### Bảo mật tài nguyên là trách nhiệm chia sẻ

Client có thể ẩn các nút mà người dùng không được phép bấm để cải thiện trải nghiệm, nhưng **không thể thay Resource Server thực thi phân quyền**. Ví dụ, dù Client chỉ hiển thị đơn hàng của user-42, API vẫn phải kiểm tra liệu user-42 có quyền đọc đơn hàng được yêu cầu hay không. Scope và audience cũng phải được RS kiểm tra độc lập.

## 10. Ví dụ chọn kiến trúc cho các loại Client

### Tình huống A — Ứng dụng mobile xem lịch sử đơn hàng

Ứng dụng mobile chạy trên thiết bị người dùng là **public client**. Nó mở trình duyệt hệ thống, dùng authorization code + PKCE, nhận opaque access token với quyền tối thiểu **orders:read** và gọi orders-api. App không nhúng client secret. Token được lưu trong cơ chế lưu trữ phù hợp nền tảng và quản lý phiên; nếu cần refresh token, phải theo chính sách bảo vệ/rotation của AS.

RS nhận token và introspect với AS đã tin cậy. Dù token đang active, RS vẫn xác minh scope, audience và quyền sở hữu đơn hàng. Nếu token bị thu hồi, RS trả lỗi token không hợp lệ; Client dừng dùng token đó và tiến hành lấy lại quyền theo quy trình.

### Tình huống B — Website có Backend for Frontend

Trình duyệt giao tiếp với backend ứng dụng qua session cookie được bảo vệ. Backend làm **confidential OAuth Client**, thực hiện authorization code + PKCE, giữ opaque access token phía máy chủ và dùng token gọi orders-api. Browser không cần nhận access token của API. Backend chịu trách nhiệm giới hạn phiên, cookie, CSRF và đồng bộ trạng thái đăng xuất.

### Tình huống C — Job đồng bộ sản phẩm lúc nửa đêm

Một backend chạy theo lịch là **confidential client** và có thể xin token bằng client credentials cho **catalog:read**. Không có Resource Owner đang tương tác. Token được cấp cho đúng API, lưu trong bộ nhớ của job khi cần và không ghi vào log. Khi token không hợp lệ, job thử xin token mới trong giới hạn; nếu AS gặp sự cố, job dừng hoặc lên lịch chạy lại theo chính sách, thay vì bỏ qua lỗi xác thực.

## 11. Các nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Client là người dùng.” | Client là **ứng dụng**; người dùng có thể là Resource Owner. |
| “Ứng dụng có client_id là đã được xác thực.” | client_id chỉ là **định danh**; phương thức xác thực phụ thuộc loại Client và cấu hình AS. |
| “SPA nhúng client_secret là confidential client.” | Secret công khai trong mã phân phối không thể bảo vệ; SPA thường là public client. |
| “Client phải giải mã opaque token để biết còn hạn.” | Client dựa vào phản hồi cấp token và xử lý lỗi; RS xác minh token theo cơ chế tin cậy. |
| “Client gọi introspection để tự quyết API cho phép hay không.” | Thẩm quyền kiểm tra và cấp quyền truy cập API thuộc RS; introspection thường yêu cầu xác thực thành phần tin cậy. |
| “Scope đủ là được truy cập mọi dữ liệu.” | RS còn kiểm tra audience và chính sách đối với đối tượng cụ thể. |
| “Xóa token khỏi trình duyệt nghĩa là đã thu hồi token.” | Xóa local không đồng nghĩa token mất hiệu lực tại AS/RS. |
| “ID token dùng thay access token để gọi API.” | ID token phục vụ OIDC Client; RS cần access token phù hợp. |

## 12. Câu hỏi tự kiểm tra

1. Trong ứng dụng quản lý đơn hàng, đâu là Client, AS, RS và Resource Owner?
2. Vì sao một ứng dụng mobile không thể giữ client secret an toàn như backend?
3. PKCE bảo vệ bước nào của authorization code flow? **state** bảo vệ điều gì?
4. Khi nhận opaque access token có **expires_in = 600**, Client theo dõi thời gian sử dụng như thế nào?
5. Token có scope **orders:read** nhưng được cấp cho audience **payments-api**. Client và RS cần làm gì?
6. Vì sao Client không được quyết định quyền đọc đơn hàng chỉ bằng cách ẩn nút trên UI?
7. Nếu refresh token bị từ chối và RS liên tục trả 401, Client nên chấm dứt vòng lặp như thế nào?
8. Khi nào dùng client credentials thay vì authorization code + PKCE?

**Ghi nhớ:** Client là ứng dụng **xin và sử dụng quyền truy cập**. Trong hệ thống opaque token, Client xử lý token như một giá trị không thể diễn giải, bảo vệ nó khi truyền và lưu trữ, dùng đúng API và xử lý vòng đời. Authorization Server quyết định việc cấp/quản lý token, còn Resource Server xác minh token và thi hành quyền truy cập thực tế.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
