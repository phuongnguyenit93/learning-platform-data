# Mô hình hóa luồng OAuth 2.0 và OpenID Connect trong phạm vi kiểm thử

## 1. Vì sao phải mô hình hóa luồng đăng nhập trước khi chạy DAST?

Giả sử một nhóm DevSecOps chạy OWASP ZAP trên API đặt hàng ở staging. Scanner bắt đầu ở `/api/orders`, nhận `401 Unauthorized`, sau đó thử lại với một cookie đã hết hạn. Báo cáo có rất ít cảnh báo, dù các endpoint chỉ dành cho khách hàng và nhân viên quản trị chưa từng được truy cập thành công. Một nhóm khác cho scanner dùng một access token có quyền admin cho mọi phép thử rồi kết luận phân quyền an toàn, trong khi chưa kiểm tra tình huống Customer B yêu cầu đơn hàng thuộc Customer A.

Vấn đề chung là **chưa mô hình hóa danh tính, phiên và ranh giới ủy quyền trước khi quét**. Với ứng dụng sử dụng OAuth 2.0 và OpenID Connect (OIDC), công cụ kiểm thử cần hiểu ai cấp token, ai sử dụng token, API kiểm tra token thế nào, người dùng có quyền gì và phiên hết hạn ở thời điểm nào. Nếu không, một phản hồi `401`, `403` hoặc redirect có thể phản ánh **lỗi thiết lập kiểm thử**, chứ chưa phải bằng chứng về lỗ hổng hoặc độ an toàn của API.

Bài học thuộc chương **Đăng nhập và phiên** trong module **DEVSECOPS_SAST_DAST**. Mục tiêu module là phân biệt phân tích mã nguồn bằng **SAST** với kiểm thử ứng dụng đang chạy bằng **DAST**, chọn phương pháp tìm lỗ hổng phù hợp, xác minh cảnh báo, xử lý false positive và đưa các công cụ như **Semgrep, CodeQL, OWASP ZAP** vào CI/CD. Ở đây, chúng ta sử dụng một **mô hình luồng đăng nhập và ủy quyền** làm nền cho phạm vi DAST có xác thực và kiểm tra SAST trên mã xử lý token, session, quyền truy cập.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **OAuth 2.0 (ủy quyền truy cập)** với **OIDC (lớp nhận dạng dựa trên OAuth 2.0)**.
2. Vẽ luồng **Authorization Code + PKCE** gồm browser, client, authorization server/identity provider và resource server.
3. Phân biệt **authorization code, access token, ID token, refresh token và cookie phiên**; xác định nơi từng giá trị được phép xuất hiện.
4. Xây dựng **ma trận người dùng–vai trò–scope–tài nguyên–trạng thái phiên** để xác định DAST cần quét những gì.
5. Thiết lập kế hoạch thu thập traffic đăng nhập bằng ZAP mà không lộ token hoặc quét nhầm hệ thống định danh.
6. Xác minh phản hồi `401`, `403`, redirect, kiểm tra quyền đối tượng và lỗi phiên bằng SAST, DAST cùng kiểm thử API có chủ đích.
7. Đưa các bài kiểm tra OAuth/OIDC vào CI/CD với tài khoản test, dữ liệu giả và guardrail an toàn.

## 2. Hiểu đúng OAuth 2.0, OpenID Connect và phiên ứng dụng

### 2.1. OAuth 2.0 giải quyết bài toán gì?

OAuth 2.0 là một **khung ủy quyền** cho phép client nhận quyền truy cập có giới hạn tới tài nguyên được bảo vệ. Ví dụ một ứng dụng web được cấp token để gọi Orders API thay mặt người dùng với scope `orders.read`. Token là bằng chứng ủy quyền theo mô hình của hệ thống, **không mặc nhiên là bằng chứng đầy đủ về danh tính người dùng**.

OAuth thường có các vai trò:

| Vai trò | Trách nhiệm | Ví dụ minh họa |
|---|---|---|
**Resource owner** | Chủ thể có quyền quyết định/cho phép truy cập tài nguyên theo mô hình ủy quyền. | Người dùng Customer A. |
**Client** | Ứng dụng yêu cầu quyền và sử dụng token để truy cập tài nguyên. | Web frontend hoặc backend-for-frontend (BFF). |
**Authorization server (AS)** | Xác thực/chấp thuận theo chính sách và cấp token cho client. | Identity provider của staging. |
**Resource server (RS)** | API nắm giữ tài nguyên và kiểm tra token cùng chính sách truy cập. | Orders API. |
**User agent** | Trình duyệt tham gia chuyển hướng đăng nhập. | Browser của người dùng thử nghiệm. |

Một hệ thống có thể đặt AS và RS trong cùng nền tảng hoặc tách thành các service khác nhau. **API gateway** có thể kiểm tra một phần token, nhưng backend vẫn phải thực thi những kiểm tra quyền phù hợp với tài nguyên và nghiệp vụ.

### 2.2. OIDC bổ sung điều gì?

**OpenID Connect** là một lớp nhận dạng xây dựng trên OAuth 2.0. Khi client yêu cầu xác thực bằng OIDC (thường có scope `openid`), client có thể nhận **ID token** và thông tin người dùng theo hợp đồng OIDC để biết **ai đã đăng nhập**, với điều kiện xác thực token đúng.

| Khái niệm | OAuth 2.0 | OIDC |
|---|---|---|
Mục tiêu chính | Cấp quyền truy cập tài nguyên. | Đăng nhập/xác nhận danh tính người dùng. |
Giá trị quan trọng | Access token, có thể có refresh token. | ID token bổ sung; vẫn có access token. |
Đối tượng tiêu thụ token | Resource server kiểm tra access token. | Client xác minh ID token; resource server kiểm tra access token. |
Thông tin người dùng | Không được bảo đảm chỉ từ một access token bất kỳ. | ID token/UserInfo theo hợp đồng và các scope/claim được cho phép. |
Điểm kiểm thử | Scope, audience, resource access, token lifecycle. | Thêm issuer, nonce/claim validation, login/session binding, redirect. |

**Không dùng ID token để thay access token gọi API chỉ vì cả hai có thể là JWT.** ID token thường hướng tới client (audience là client); access token hướng tới resource server. Quy tắc kiểm tra token và mục đích sử dụng khác nhau.

### 2.3. Authentication, authorization và session khác nhau

- **Authentication (xác thực):** chủ thể là ai hoặc đã được AS xác thực thế nào?
- **Authorization (phân quyền):** chủ thể/client có được phép thực hiện hành động trên **tài nguyên cụ thể** không?
- **Session (phiên):** ứng dụng duy trì trạng thái đăng nhập giữa nhiều request bằng cookie, token hoặc cơ chế khác thế nào?

Một user đăng nhập hợp lệ không tự có quyền xem tài nguyên của user khác. Một access token được AS cấp hợp lệ cũng không tự chứng minh ứng dụng đã áp dụng đúng quyền theo object/tenant.

## 3. Vẽ ranh giới tin cậy trước khi quét

Giả sử hệ thống staging có các thành phần:

```mermaid
flowchart LR
    U["Browser của user test"] --> W["Web client / BFF"]
    U -. "Redirect đăng nhập" .-> AS["Authorization Server / OIDC Provider"]
    W --> GW["API Gateway / WAF"]
    GW --> RS["Orders Resource Server"]
    RS --> DB[("DB test")]
    W -. "Token request qua back channel" .-> AS
    RS -. "JWKS hoặc introspection nếu cấu hình" .-> AS
```

Hãy ghi **điểm vào public** và **đường liên lạc nội bộ** khác nhau:

- Trình duyệt thường đi qua redirect tới authorization endpoint của IdP.
- Client hoặc BFF có thể trao đổi authorization code lấy token với token endpoint qua kênh server-to-server.
- API nhận access token trực tiếp từ client hoặc từ BFF/gateway, tùy thiết kế.
- Resource server có thể xác minh JWT cục bộ bằng khóa công khai đã được tin cậy hoặc gọi introspection cho opaque token, tùy cấu hình.
- Cookie phiên ứng dụng có thể đại diện cho session tại BFF; browser **không nhất thiết giữ trực tiếp access token**.

**Ranh giới scope:** được phép quét `https://staging.example.test` không tự có nghĩa được phép active scan trên domain IdP, trang đăng nhập do bên thứ ba quản lý, callback production hay tất cả upstream service. Các hệ thống liên quan phải được xác định riêng theo chủ sở hữu và quyền kiểm thử.

## 4. Luồng Authorization Code + PKCE từ đầu đến cuối

**Authorization Code + PKCE** là luồng phổ biến cho ứng dụng cần đăng nhập tương tác. PKCE (*Proof Key for Code Exchange*) gắn việc đổi authorization code với client đã khởi tạo yêu cầu, giúp giảm rủi ro khi code bị chặn hoặc bị dùng bởi bên khác. Trong mô hình OIDC, client còn phải xác minh ID token và liên kết nó với đúng yêu cầu đăng nhập.

### 4.1. Sơ đồ tuần tự

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant C as Client/BFF
    participant AS as Authorization Server
    participant API as Resource Server
    B->>C: 1. Mở chức năng yêu cầu login
    C->>C: 2. Tạo state, nonce và PKCE verifier/challenge
    C-->>B: 3. Redirect tới authorization endpoint
    B->>AS: 4. Đăng nhập/chấp thuận trong môi trường test
    AS-->>B: 5. Redirect callback với code và state
    B->>C: 6. Gửi code + state tới callback
    C->>C: 7. Kiểm tra state, phiên và redirect
    C->>AS: 8. Đổi code + code_verifier tại token endpoint
    AS-->>C: 9. Access token, ID token (OIDC), tùy chọn refresh token
    C->>C: 10. Xác minh token và thiết lập session
    B->>C: 11. Yêu cầu tài nguyên trong phiên
    C->>API: 12. Gọi API bằng access token theo thiết kế
    API-->>C: 13. Response theo token và quyền tài nguyên
    C-->>B: 14. Kết quả cho người dùng
```

Sơ đồ mô tả mô hình **web/BFF confidential client** để người học dễ theo dõi. Với SPA/public client, bước trao code và nơi lưu token khác đi: browser có thể là chính client thực hiện token exchange; **không được giả định có client secret an toàn trong mã JavaScript chạy trên browser**. Mọi biến thể vẫn cần áp dụng chính sách tương ứng về redirect, PKCE, xác minh token, storage và bảo vệ request.

### 4.2. Tạo yêu cầu authorization

Một request minh họa đã **lược bỏ giá trị thực**:

```http
GET /authorize?response_type=code&client_id=orders-web-stg&redirect_uri=https%3A%2F%2Fstaging.example.test%2Fauth%2Fcallback&scope=openid%20profile%20orders.read&state=STATE_TEST_RANDOM&nonce=NONCE_TEST_RANDOM&code_challenge=CHALLENGE_S256&code_challenge_method=S256 HTTP/1.1
Host: idp.staging.example.test
```

Các giá trị `STATE_TEST_RANDOM`, `NONCE_TEST_RANDOM` và `CHALLENGE_S256` chỉ là placeholder, **không phải giá trị bí mật đủ ngẫu nhiên để dùng thật**. Trong triển khai, các giá trị cần được sinh bằng nguồn ngẫu nhiên mật mã phù hợp và gắn với phiên/yêu cầu.

| Tham số | Vai trò khi kiểm thử |
|---|---|
`response_type=code` | Chỉ rõ authorization code flow, không phải implicit response. |
`client_id` | Xác định ứng dụng đã đăng ký tại AS. |
`redirect_uri` | Callback đã đăng ký và được AS kiểm tra theo chính sách. |
`scope` | Các quyền được yêu cầu; `openid` biểu thị yêu cầu OIDC. |
`state` | Ràng buộc redirect response với yêu cầu ban đầu; giúp bảo vệ khỏi CSRF/login CSRF theo thiết kế phù hợp. |
`nonce` | Ràng buộc/kiểm tra ID token với yêu cầu xác thực OIDC và giảm nguy cơ replay trong những luồng yêu cầu dùng nonce. |
`code_challenge` và `code_challenge_method=S256` | Chứng minh khi đổi code rằng client có `code_verifier` tương ứng. |

`state`, `nonce` và PKCE **không thay thế nhau**; chúng giải quyết các vấn đề khác nhau. Việc có mặt một tham số trên URL chưa chứng minh client/AS đã **xác minh** nó ở bước cần thiết.

### 4.3. Authorization response và token exchange

Sau khi người dùng test đăng nhập, AS có thể redirect đến callback của client:

```http
HTTP/1.1 302 Found
Location: https://staging.example.test/auth/callback?code=<redacted-one-time-code>&state=<redacted-state>
Cache-Control: no-store
```

Client phải so khớp `state` với yêu cầu đã lưu và dùng authorization code theo đúng thiết kế. Ở token endpoint, client gửi code cùng `code_verifier` mà nó đã tạo trước đó; AS kiểm tra đối sánh với challenge. Với confidential client, còn có cơ chế xác thực client phù hợp.

**Không đưa authorization code, code verifier, access/ID/refresh token hoặc client secret vào log thường, screenshot, ticket hay báo cáo ZAP.** Code thường tồn tại ngắn và chỉ đổi được theo chính sách AS, nhưng vẫn là dữ liệu nhạy cảm trong quá trình chạy.

### 4.4. Sau khi nhận token phải xác minh điều gì?

Client OIDC cần xác minh ID token theo profile/flow áp dụng, thường bao gồm:

- **Chữ ký/thuật toán** được phép theo cấu hình và khóa từ nguồn tin cậy; không tin vào lựa chọn thuật toán do token không tin cậy tự đưa ra.
- **`iss` (issuer)** đúng IdP được cấu hình.
- **`aud` (audience)** chứa đúng client; kiểm tra bổ sung khi có nhiều audience tùy yêu cầu OIDC.
- **Thời hạn** như `exp`, các điều kiện `iat`/`auth_time` khi cần và sai lệch đồng hồ được cho phép.
- **`nonce`** đối chiếu với yêu cầu đã khởi tạo khi nonce được sử dụng/yêu cầu.
- Ràng buộc session và trạng thái login để tránh gán nhầm kết quả xác thực cho user khác.

**Resource server** phải tự áp dụng các quy tắc chấp nhận access token: issuer, audience/đích sử dụng, thời hạn, chữ ký hoặc introspection, scope và những điều kiện khác theo profile/token format. Không cho API chấp nhận ID token chỉ vì chữ ký hợp lệ; không suy ra access token luôn là JWT.

## 5. Phân biệt từng loại credential và thời điểm nó xuất hiện

| Giá trị | Do ai tạo/cấp? | Dùng cho mục đích gì? | Nơi cần chú ý khi quét |
|---|---|---|---|
**Authorization code** | AS sau bước authorize. | Trao đổi một lần để nhận token theo policy. | Redirect callback, không log code, xác minh one-time/TTL theo thiết kế. |
**PKCE code verifier** | Client tạo trước authorization request. | Chứng minh quyền đổi code tương ứng với challenge. | Không đưa vào URL authorize; bảo vệ khi lưu tạm và trao token. |
**Access token** | AS. | Truy cập resource server được cấp quyền. | Header `Authorization: Bearer ...` hoặc cơ chế transport được duyệt. |
**ID token** | OIDC provider. | Thông tin xác thực cho client. | Xác minh `iss/aud/exp/signature/nonce` đúng ngữ cảnh; không dùng thay access token. |
**Refresh token** | AS nếu được cấp. | Xin access token mới theo policy. | Lưu trữ an toàn, rotation/revocation/lifetime; không đưa cho API resource. |
**Session cookie** | Ứng dụng/BFF hoặc hệ thống session. | Gắn browser với phiên ứng dụng. | `Secure`, `HttpOnly`, `SameSite`, CSRF và vòng đời session. |
`state` / `nonce` | Client theo yêu cầu/flow. | Ràng buộc yêu cầu đăng nhập và xác thực token. | So khớp sau redirect, replay, session binding. |

Một API có thể yêu cầu access token dạng **opaque**; khi đó không thể giải nghĩa trực tiếp payload như JWT. Kiểm tra cần dựa trên cấu hình AS/RS, introspection hoặc nguồn trạng thái đáng tin, **không suy đoán quyền từ độ dài hay hình thức token**.

### 5.1. Scope không đồng nghĩa role

Ví dụ access token có scope `orders.read` chỉ nói rằng client/token được cấp **quyền thao tác đọc theo policy**, chưa chứng minh token được phép xem **mọi** đơn hàng.

| Cấp kiểm soát | Câu hỏi |
|---|---|
Token hợp lệ | Do issuer tin cậy cấp, còn hiệu lực, đúng audience và policy? |
Scope/permission | Có được phép gọi nhóm chức năng đọc đơn không? |
Role | Subject có vai trò Customer, Support hay Admin theo hệ thống không? |
Object authorization | Đơn hàng này có thuộc user/tenant hoặc nằm trong phạm vi hỗ trợ được duyệt không? |
Business state | Đơn `PAID` có được thay đổi theo thao tác yêu cầu không? |

**BOLA/IDOR** có thể tồn tại dù token, scope và role đều hợp lệ. Cần kiểm tra quyền với **từng tài nguyên** chứ không chỉ dựa vào một nhãn scope.

## 6. Session web, token trực tiếp và ranh giới trình duyệt

### 6.1. Mô hình BFF/cookie session

Trong một kiến trúc BFF, browser nhận **session cookie** và gửi cookie cho web backend; BFF giữ/điều phối token để gọi API. Ưu điểm là browser không cần truy cập trực tiếp một số token, nhưng kiểm thử phải đánh giá:

- Cookie có `Secure`, `HttpOnly`, `SameSite` và phạm vi domain/path phù hợp không?
- Session có được **đổi ID** khi xác thực/nâng mức quyền theo thiết kế không (chống session fixation)?
- Logout có vô hiệu hóa session tại server không, hay chỉ xóa cookie phía client?
- Các thao tác thay đổi trạng thái có bảo vệ CSRF tương ứng với loại cookie/authentication mechanism không?
- Cookie có được gửi qua HTTP, subdomain không đúng hoặc vào request ngoài ý muốn không?

Một cookie có `SameSite=Lax` hoặc `Strict` có thể giảm một số tình huống CSRF, **không phải lời bảo đảm chung rằng mọi request đã an toàn**. Hãy xem kiến trúc và threat model, đặc biệt khi có cross-site navigation, iframe, CORS hoặc subdomain tin cậy.

### 6.2. Mô hình client gửi Bearer token trực tiếp

Một SPA hoặc native app có thể gọi Orders API trực tiếp bằng access token:

```http
GET /api/v1/orders HTTP/1.1
Host: staging.example.test
Authorization: Bearer <redacted-test-access-token>
Accept: application/json
```

Với phương án này, vấn đề kiểm thử là **token acquisition, refresh, storage, replay, CORS, logout** và cách scanner giữ phiên mà không lộ token. Không mặc định `localStorage` là nơi lưu phù hợp cho mọi ứng dụng; lựa chọn storage phụ thuộc client type, khả năng chống XSS, mô hình BFF và hướng dẫn bảo mật đang áp dụng.

### 6.3. OAuth login không đồng nghĩa có phiên backend

Nếu SPA nhận token và trực tiếp gọi API, web backend có thể không tạo session cookie. Nếu BFF xử lý đăng nhập, scanner chỉ cần cookie hợp lệ để truy cập trang nhưng API downstream vẫn dùng access token do BFF cấp/giữ. **Hãy xác minh kiến trúc thật** trước khi đặt quy tắc “mọi request phải có Authorization header” hoặc “mọi request phải có cookie”.

## 7. Lập bản đồ các điểm chạm xác thực

Một bước mô hình hóa tốt không chỉ liệt kê URL. Nó ghi **điểm vào, phương thức, chủ sở hữu, state và kết quả dự kiến**.

| Điểm chạm | Dữ liệu/credential | Điều gì cần xác minh? |
|---|---|---|
Client khởi tạo login | `state`, `nonce`, PKCE challenge, redirect URI | Chỉ tạo request đến IdP được phép, bảo vệ và ràng buộc các giá trị. |
AS authorization endpoint | Phiên đăng nhập IdP, consent | Ứng dụng không tự kiểm thử chủ động IdP ngoài scope. |
Client callback | `code`, `state` | So khớp yêu cầu, không nhận callback giả/ngoài session, tránh open redirect. |
Token endpoint | Code/verifier, client authentication | Chỉ client thích hợp được đổi code, không lộ response token. |
OIDC discovery/JWKS | `issuer`, `jwks_uri`, metadata | URL và khóa đến từ nguồn đã cấu hình tin cậy. |
Ứng dụng session | Cookie/session ID, expiry | Session fixation, cookie flags, logout, rotation. |
Resource server | Access token, scopes, ownership | Kiểm tra issuer/audience/expiry, scope, quyền theo object. |
Token refresh | Refresh token, session binding | Lifetime, rotation/reuse/revocation theo chính sách. |
Logout và expired session | Cookie/token trạng thái cũ | Session phía ứng dụng không còn truy cập được khi hết hạn/hủy; token access có thể còn hiệu lực tới hạn nếu không có cơ chế thu hồi. |

Không phải hệ thống nào cũng có tất cả endpoint. Ví dụ client credentials dùng cho service-to-service không có phiên browser và ID token người dùng như một luồng OIDC tương tác.

## 8. Thiết lập phạm vi DAST theo danh tính và quyền

### 8.1. Scope không chỉ là host/path

Một test case có xác thực nên được xác định tối thiểu bằng:

`(environment, entry_point, endpoint, method, identity, scopes, role, object_owner, session_state)`

Ví dụ `GET /api/v1/orders/{id}` với Customer A và B là **hai phép kiểm tra khác nhau** dù cùng URL template. Gửi request cùng token Admin cho cả hai không kiểm tra được BOLA ở cấp Customer.

### 8.2. Ma trận tài khoản–quyền–tài nguyên

| Chủ thể test | Scope/role dự kiến | Tài nguyên | Hành vi mong đợi |
|---|---|---|---|
Anonymous | Không token | `GET /api/v1/orders` | Từ chối theo policy, thường `401`. |
Customer A | `orders.read` / Customer | Đơn `order-A-1` của A | Đọc được các trường được phép. |
Customer B | `orders.read` / Customer | Đơn `order-A-1` của A | Không được lộ dữ liệu của A. |
Customer A | Thiếu `orders.write` | Thao tác sửa đơn test | Từ chối theo policy. |
Support test | Quyền hỗ trợ giới hạn | Đơn trong tenant được chỉ định | Chỉ thấy phần dữ liệu và thao tác cho phép. |
Admin test | Quyền quản trị đã phê duyệt | Tài nguyên quản trị test | Chỉ kiểm tra operation đã nằm trong scope. |
Token expired | Đã hết hạn | Endpoint cần xác thực | Không được chấp nhận làm phiên hợp lệ. |
Token wrong audience | Được cấp cho dịch vụ khác | Orders API | Phải bị từ chối theo policy xác minh token. |

Tất cả danh tính và dữ liệu trong bảng là **test fixture minh họa**. Không dùng account thật, token production hoặc tài nguyên khách hàng thật để thử phân quyền.

### 8.3. Cần ghi các trạng thái phiên

- Chưa login.
- Login thành công và phiên còn hạn.
- Session hết hạn, token cần refresh.
- Token bị từ chối hoặc sai audience.
- Logout ở client nhưng vẫn còn access token tồn tại theo chính sách.
- Đổi user từ A sang B trong cùng trình duyệt/công cụ.
- Phiên của role khác với cookie/token riêng biệt.

Một scanner chỉ chạy trong **một phiên Admin đang còn hạn** sẽ không kiểm tra toàn bộ đường đăng nhập và phân quyền của ứng dụng.

## 9. Dùng ZAP quan sát luồng OAuth/OIDC một cách có kiểm soát

### 9.1. Thu traffic trước, quét sau

Với OWASP ZAP, phương pháp ban đầu nên là **quan sát một luồng đăng nhập hợp lệ trên staging** bằng browser/proxy hoặc traffic nhập vào công cụ từ một bài test tự động. Khi ghi HTTP history:

1. Xác định hostname được cấp phép: web app, API, IdP staging. **IdP có thể chỉ được phép quan sát login, không được phép scan.**
2. Dùng account thử nghiệm, không có dữ liệu cá nhân thật.
3. Xác nhận redirect tới AS, redirect callback về client và request API thành công với session phù hợp.
4. Ghi **mốc sự kiện** và tên endpoint, nhưng ẩn mọi `code`, `state`, `nonce`, cookie, token và client secret trong bản báo cáo.
5. Kiểm tra một request **đọc an toàn** ở endpoint cần đăng nhập, xác nhận đúng user/role.
6. Cho passive scanner xem response đã thu thập; **chưa cần active scan trên authorization/token endpoint**.

Trong ZAP, thiết lập **Context**, danh sách in-scope URL, User/Authentication/Session Management và các tùy chọn khác phải phù hợp với phiên bản/cơ chế đăng nhập thực tế. Một số trường hợp cần script/custom authentication hoặc test harness cấp token có thời hạn. Không giả định ZAP tự hiểu mọi OIDC flow chỉ vì đã thấy URL `/authorize`.

### 9.2. Dừng quét ở ranh giới cần phê duyệt

Nút quét/Spider không được tự do làm các việc sau:

- Thử mật khẩu hàng loạt tại IdP hoặc gọi lại login liên tục gây khóa account.
- Quét token/revocation/consent endpoints của IdP bên ngoài phạm vi.
- Theo redirect sang production hoặc domain bên thứ ba chưa được cho phép.
- Gửi active payload vào callback/token exchange khi không có kế hoạch thử an toàn.
- Ghi token thật vào báo cáo chia sẻ rộng hoặc log runner.
- Thực thi các thao tác đổi mật khẩu, logout tất cả thiết bị, xóa tài khoản hay thanh toán thật.

**Passive scanning** phân tích các thông điệp đã được thu thập; nếu browser/spider tạo request để thu traffic thì hoạt động đó **vẫn tác động lên ứng dụng**. “Passive” không có nghĩa không có request nào tới AS/API.

### 9.3. Dùng một bộ kiểm thử đã quản lý phiên

Nếu việc ZAP tự đăng nhập rất phức tạp, có thể dùng **API integration tests hoặc browser tests** được thiết kế riêng để khởi tạo phiên theo cách hợp lệ, sau đó đưa traffic qua proxy để phân tích. Cần bảo đảm token/cookie không xuất hiện trong artifact và không chia sẻ session giữa nhiều user test sai cách.

Đối với CI, tốt hơn nên phân tách:

1. **Authentication smoke test:** có thể đăng nhập test user và duy trì session?
2. **Authorization matrix tests:** dùng tài khoản A/B/role khác trên resource fixture.
3. **ZAP passive scan:** xem response/headers/cookie đã quan sát.
4. **DAST active có chọn lọc:** chỉ trên endpoint được cho phép sau khi đã xác minh guardrails.

## 10. Các phép kiểm thử cần thực hiện tại từng ranh giới

### 10.1. Authorization request và redirect

Những câu hỏi an ninh:

- Client chọn đúng **issuer/authorization endpoint** hay có thể bị điều hướng sang provider không đáng tin?
- AS chỉ chấp nhận `redirect_uri` đã đăng ký theo chính sách, không có wildcard/open redirect ngoài kiểm soát?
- Client sinh và **xác minh `state`** đúng yêu cầu/phiên?
- PKCE `S256` được sử dụng và token exchange kiểm tra `code_verifier`?
- Các giá trị one-time có hết hạn, không dùng lại được và được gắn với client đúng?
- Browser history, referrer, log hay telemetry có lưu authorization code hoặc thông tin nhạy cảm không?

Những trường hợp cần thay đổi `state`, code hoặc redirect phải được triển khai thành **test case riêng trong IdP staging thuộc quyền kiểm thử**, không bắn một tập payload tùy ý vào hệ thống xác thực đang phục vụ người dùng thật.

### 10.2. ID token validation

Với OIDC, kiểm tra client:

- Từ chối token có chữ ký không hợp lệ hoặc thuật toán không được cấu hình chấp nhận.
- Từ chối issuer/audience không phù hợp, token hết hạn và claim quan trọng bị thiếu/sai theo profile.
- Kiểm tra `nonce` khi luồng yêu cầu có nonce và xác minh liên kết với login hiện tại.
- Không chỉ parse Base64 payload rồi tin ngay thông tin user.
- Không tin vào claim `role`/profile tùy ý từ nguồn ngoài cơ chế xác minh và mapping quyền tin cậy.

Không nên coi mọi kiểm tra trên là mặc định có sẵn chỉ vì SDK OAuth/OIDC đã được dùng. Người review cần biết **đường validation thực tế** trong framework và code tùy biến.

### 10.3. Access token tại resource server

Xác minh:

- Chỉ token dành cho API phù hợp mới được chấp nhận; không chấp nhận ID token hoặc token cấp cho API khác.
- Token còn hạn và được AS tin cậy cấp; chữ ký hoặc introspection được kiểm tra đúng.
- Scope/permission đủ cho **method/route**.
- Quyền theo **object/tenant** được kiểm tra trong code hoặc policy thực thi.
- Khi token lỗi/thiếu, response không trả dữ liệu nhạy cảm hoặc stack trace.
- Service downstream không tin vô điều kiện vào user-id header do client tự gửi.

### 10.4. Session, refresh và logout

Các tình huống cần quan sát:

| Tình huống | Kết quả cần xác minh |
|---|---|
Browser login thành công | Phiên gắn với đúng user và không dùng ID session cũ khi cần rotate. |
Hết hạn access token | Client xử lý theo policy, không tiếp tục dùng token hết hạn vô thời hạn. |
Refresh token rotation | Việc phát token mới và xử lý reuse/revocation đúng theo thiết kế AS. |
Logout khỏi app | Session ứng dụng bị hủy; không truy cập lại được qua cookie cũ nếu policy yêu cầu. |
Logout tại IdP | Tác động đến app session tùy cơ chế phối hợp; không mặc định đồng bộ tức thì. |
Đổi từ user A sang user B | Không có cache/session/token của A bị dùng cho B. |
CSRF trên thao tác cookie-auth | Có biện pháp chống CSRF phù hợp cho request thay đổi trạng thái. |

**Logout không tự thu hồi mọi access token còn hạn** trong tất cả kiến trúc OAuth. Điều đó phụ thuộc kiểu token, TTL, revocation/introspection và cơ chế quản lý phiên; phải ghi rõ policy và xác minh phạm vi tác động.

## 11. Đọc HTTP response đúng ngữ cảnh OAuth/OIDC

| Response quan sát | Có thể là | Bằng chứng cần bổ sung |
|---|---|---|
`302` tới IdP | Client chuyển hướng login vì thiếu session. | Chuỗi `Location`, return URL, state, đúng issuer. |
`302` về callback | AS trả code sau xác thực. | State khớp và callback đúng domain; **không đưa code vào báo cáo**. |
`200` ở `/login` | Đã tải form login. | Chưa có nghĩa user được xác thực. |
`401` ở API | Thiếu/hết hạn/sai token; policy của gateway/RS. | WWW-Authenticate nếu có, log auth và user state. |
`403` ở API | Token hợp lệ nhưng thiếu quyền, WAF chặn hoặc chính sách khác. | Log WAF/gateway/RS, scope/role/object. |
`404` ở resource | Không có tài nguyên hoặc che thông tin quyền sở hữu. | Dùng fixture ID thuộc A; kiểm tra B độc lập. |
`429` ở IdP/API | Rate limit hoặc chống bot. | Ngừng/gỡ lỗi scan theo chính sách, không cố vượt. |
`200` HTML thay vì JSON API | Login page/SPA fallback/proxy response. | Content-Type/body, redirect/cookie và upstream log. |
`5xx` trong auth flow | AS, BFF, gateway hoặc API gặp lỗi. | Tương quan log trước khi quy trách nhiệm. |

**Lỗi xác thực/thiếu coverage không phải là kết quả “không có lỗ hổng”.** Nếu phần lớn HTTP history là redirect login hoặc `401`, scanner chưa đi sâu vào các đường code cần đăng nhập.

### 11.1. Đọc challenge mà không nhầm với chứng cứ phân quyền

Một resource server có thể trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
```

Đây là ví dụ mô phỏng response yêu cầu xác thực. Nó nói request **chưa được chấp nhận**, chứ chưa chứng minh code xử lý `/api/v1/orders` không có lỗi logic hoặc injection.

Một API có thể dùng `403` khi thiếu scope phù hợp; những API khác có quy tắc phản hồi riêng. Hãy đánh giá theo **hợp đồng và chính sách đã định nghĩa**, không coi mọi cặp status khác kỳ vọng là lỗi bảo mật nghiêm trọng.

## 12. Phân biệt SAST và DAST khi kiểm tra OAuth/OIDC

| Câu hỏi | SAST: Semgrep/CodeQL và review mã | DAST: ZAP/API tests |
|---|---|---|
Client có kiểm tra `state`/nonce không? | Tìm logic tạo, lưu và so khớp nếu được mô hình hóa. | Kiểm tra các kịch bản callback trên IdP staging được phép. |
API có xác minh issuer/audience không? | Review cấu hình resource server và validation tùy biến. | Quan sát API từ chối các token test không phù hợp. |
ID token có bị dùng nhầm như access token? | Tìm chỗ đọc/truyền token và code validation. | Xác minh API không chấp nhận sai loại token trong test có kiểm soát. |
Cookie có flags phù hợp không? | Review cấu hình/framework có thể tạo cookie. | Quan sát `Set-Cookie` thực tế qua public entry point. |
Scope/role được gắn vào endpoint? | Review method security, route policy và code. | Test tài khoản có/không có permission. |
BOLA giữa A và B? | Kiểm tra logic owner/tenant, data access. | Dùng resource fixtures và hai account test. |
WAF/gateway chặn request? | Có thể review config, không thấy toàn bộ runtime. | Thấy response từ điểm vào; cần log để xác định tầng. |
Login/refresh token có đi vào logger không? | Tìm source → sink qua logger và exception. | Kiểm tra log/test artifacts trên môi trường giả lập. |

Một finding SAST về thiếu object authorization vẫn cần xem ngữ cảnh runtime và chính sách. Một DAST request bị WAF chặn **không chứng minh code phía sau đã an toàn**. Hai nguồn bằng chứng nên được liên kết bằng commit/build ID và request/trace ID.

### 12.1. Ví dụ Java/Spring: xác thực token chưa đủ cho object authorization

Ví dụ API Spring giả định dùng resource server JWT:

```java
@GetMapping("/api/v1/orders/{id}")
public OrderPublicResponse getOrder(
        @PathVariable String id,
        Authentication authentication) {
    // Chỉ biết request đã có Authentication là chưa đủ.
    return orderService.findPublicOrder(id);
}
```

Mẫu trên có nguy cơ **BOLA** nếu `findPublicOrder(id)` trả bất kỳ đơn nào theo ID mà không kiểm tra user/tenant/role. Sửa theo thiết kế cần chuyển **định danh principal đã được framework xác thực** tới tầng policy và chỉ truy vấn những đơn người gọi được phép xem:

```java
@GetMapping("/api/v1/orders/{id}")
public OrderPublicResponse getOrder(
        @PathVariable String id,
        Authentication authentication) {
    String subject = authentication.getName();
    return orderService.findOrderAuthorizedFor(subject, id);
}
```

Tên hàm `findOrderAuthorizedFor` chỉ là ví dụ; **mã thật phải thực hiện kiểm tra tenant/ownership và quyền phù hợp**, không chỉ đặt tên có chữ “Authorized”. Ngoài ra, cấu hình xác minh token/issuer/audience/scope phải đúng; không mặc định có `Authentication` nghĩa là mọi claim đều được xử lý chính xác.

### 12.2. Ví dụ rule SAST cần được kiểm chứng

Một quy tắc cú pháp đơn giản có thể phát hiện lời gọi logger nhận trực tiếp header chứa Bearer token:

```yaml
# Ví dụ Semgrep cho Java, cần test với phiên bản CLI/rule cụ thể.
rules:
  - id: demo.oauth-authorization-header-logged
    languages: [java]
    severity: WARNING
    message: "Không ghi Authorization header trực tiếp vào log."
    pattern-either:
      - pattern: $LOG.info(..., $REQ.getHeader("Authorization"), ...)
      - pattern: $LOG.debug(..., $REQ.getHeader("Authorization"), ...)
      - pattern: $LOG.error(..., $REQ.getHeader("Authorization"), ...)
```

Đây là rule **hẹp mang tính học tập**, chưa bao phủ biến trung gian, framework wrapper, cookie, MDC, token refresh hoặc DTO có `toString()` chứa secret. Cần bổ sung ca dương/âm và model phù hợp trước khi dùng làm gate CI. CodeQL có thể được dùng để đánh giá các đường dữ liệu phức tạp hơn tùy query pack, thư viện và model được hỗ trợ.

## 13. Các tình huống kiểm thử cụ thể với quyền được cấp

### 13.1. Tập ca xác thực và authorization

| Case | Điều kiện test | Hành vi cần kiểm chứng |
|---|---|---|
A01 | Chưa có session/token, GET API bảo vệ | Từ chối; không trả dữ liệu nhạy cảm. |
A02 | Token test hợp lệ, đúng issuer/audience, đủ scope | Truy cập được tài nguyên được phép. |
A03 | Token đã hết hạn | Không chấp nhận; không có fallback bypass. |
A04 | Token sai audience hoặc issuer | API từ chối theo policy xác minh. |
A05 | ID token thay cho access token | API không chấp nhận sai mục đích. |
A06 | Token thiếu scope cần thiết | Từ chối thao tác tương ứng. |
Z01 | Customer A đọc đơn A | Đúng dữ liệu/schema trong quyền. |
Z02 | Customer B đọc đơn A | Không tiết lộ dữ liệu A; mã lỗi theo policy. |
Z03 | Customer A thử thao tác chỉ dành cho admin | Bị từ chối; không phát sinh side effect. |
S01 | Logout rồi dùng cookie phiên cũ | Session ứng dụng không còn được chấp nhận theo policy. |
S02 | Truy cập bằng token test sau khi refresh/expire | Vòng đời token đúng thiết kế. |
S03 | Đổi account trong cùng browser | Không còn cache/session của account trước. |
O01 | Authorization response với `state` không khớp | Client từ chối trong môi trường auth test được phép. |
O02 | ID token nonce không khớp khi nonce được yêu cầu | Client từ chối thay vì đăng nhập nhầm phiên. |

**Phương pháp thử token sai issuer/audience/expiry** cần dùng IdP/test harness hoặc fixture được cấp phép, không dùng token thật, không sửa traffic của người dùng thật và không lạm dụng endpoint IdP bên thứ ba. Những case kiểm tra token khó tạo trong runtime có thể được thực hiện ở unit/integration test cho tầng validation, sau đó dùng DAST xác minh những đường công khai được phép.

### 13.2. Phân biệt quyền “có thể mở trang” với quyền “có thể xem dữ liệu”

Một SPA có thể luôn trả `200` cho `/orders/123` vì web server trả `index.html`. Kiểm tra BOLA phải quan sát **API request tải dữ liệu thật**, không chỉ status của trang HTML.

Để xác minh:

1. Tạo đơn giả `order-A-1` thuộc Customer A.
2. Đăng nhập bằng A, xác định endpoint API thực và trường dữ liệu đúng.
3. Đăng nhập bằng B bằng **phiên/tài khoản riêng**, gọi **đúng resource ID** theo kịch bản đã phê duyệt.
4. Xác minh B không nhận dữ liệu của A và không tạo tác dụng phụ.
5. Đối chiếu log resource server nếu status có thể do gateway/WAF tạo.

Không dùng response `403` của WAF như bằng chứng rằng backend đã kiểm tra quyền theo owner; cần xác định tầng trả response.

## 14. Xử lý false positive, false negative và thiếu coverage

| Quan sát | Phân loại hợp lý | Hành động |
|---|---|---|
ZAP báo ít alert vì toàn bộ request bị redirect login | **Không đủ coverage** | Sửa session/test context; chưa thể kết luận API an toàn. |
Rule SAST cho rằng không kiểm tra scope nhưng middleware đã thực thi đủ policy | **Có thể FP** | Xem filter, annotation, config và code path. |
SAST không thấy BOLA vì query chỉ kiểm tra `@PreAuthorize` | **Có thể FN** nếu BOLA đã được xác minh | Thêm ca regression, review object-level authorization. |
API nhận ID token thay access token trong test được kiểm soát | **Verified issue** khi trái thiết kế/chính sách | Sửa token validation, regression và impact review. |
401 khi token đã hết hạn | **Hành vi mong đợi** theo policy | Phân biệt lỗi auth với finding khác. |
403 khi Customer B gọi đơn của A | Có thể là **từ chối đúng**, vẫn cần xác minh nguồn response | Kiểm tra policy, log và dữ liệu thực không bị lộ. |
Tài khoản test bị khóa vì active scan login | **Sự cố an toàn của phép quét** | Dừng thử, xử lý sự cố và sửa scan plan. |
Scanner không kiểm tra được refresh vì cơ chế IdP ngoài scope | **NOT_COVERED** | Dùng kiểm thử riêng có quyền hoặc đánh giá cấu hình/source. |

**False positive** đòi hỏi bằng chứng rằng rule cảnh báo sai trong ngữ cảnh đã công bố; **false negative** đòi hỏi có lỗi đã được chứng minh mà công cụ bỏ sót. Khi chưa có bằng chứng, ghi `NEEDS_REVIEW` hoặc `NOT_COVERED`, không tự chuyển thành “an toàn”.

## 15. Đảm bảo an toàn và riêng tư cho dữ liệu phiên trong báo cáo

OAuth/OIDC đưa nhiều giá trị nhạy cảm vào URL, header, cookie và body. ZAP HTTP history, proxy logs, browser HAR, CI console và SARIF/JSON findings đều có thể trở thành nơi rò rỉ.

### 15.1. Trường cần ẩn hoặc giới hạn

| Nhóm | Ví dụ | Cách xử lý |
|---|---|---|
Authorization code | `code` trên callback URL | Không in nguyên giá trị vào báo cáo, log hoặc ticket. |
Bearer/refresh/ID token | `Authorization`, token response | Mask toàn bộ giá trị; bảo vệ tài liệu cần giữ lại. |
Session cookie | `Cookie`, `Set-Cookie` | Giữ tên và các thuộc tính an toàn khi cần, ẩn phần value. |
Client secret | Token endpoint form/body, config | Không lưu trong source/report; dùng secret manager phù hợp. |
`state`, `nonce`, verifier | Giá trị liên kết phiên/yêu cầu | Ẩn hoặc thay bằng marker giả; không dùng lại. |
PII và claim | Email, số điện thoại, `sub`, role/tenant nhạy cảm | Giảm dữ liệu, pseudonymize theo chính sách. |
Log correlation | `requestId`, `scanId` | Chỉ lưu định danh không phải credential; kiểm soát khả năng liên kết dữ liệu. |

**Dùng marker giả** như `<redacted-test-token>` trong bài giảng, không dùng giá trị có thể hoạt động. Khi phân tích lỗi thật cần dữ liệu thô, lưu trong kho được phân quyền/mã hóa với retention phù hợp; bản phát hành hoặc chia sẻ rộng phải được khử dữ liệu.

### 15.2. Guardrail cho phép thử

Quy trình cần có:

- Scope allowlist bao gồm đúng web/API staging; quan sát IdP chỉ trong phạm vi được phê duyệt.
- User test, quyền test và tài nguyên fixture đủ cho role/tenant matrix.
- Request budget, concurrency, timeout và giám sát lỗi/latency/account lockout.
- Quy trình dừng scan, ngăn retry tự động, xác minh không còn request từ scanner.
- Không quét chủ động endpoint login, token, revocation, consent hoặc logout trừ khi có kịch bản chuyên biệt được cấp phép.
- Không gửi password spray, brute-force hoặc thao tác gây tác dụng phụ ngoài mục tiêu.

Trạng thái “scan hoàn thành” **không đủ** nếu account test bị khóa, token đã hết hạn giữa chừng hoặc báo cáo chứa dữ liệu nhạy cảm.

## 16. Tích hợp mô hình OAuth/OIDC vào CI/CD

Một pipeline DevSecOps nên kiểm tra **mã nguồn và cấu hình ở PR**, sau đó **đường đăng nhập và phân quyền tại runtime ở staging**.

```mermaid
flowchart TD
    A["PR thay đổi client/API/IdP config"] --> B["Semgrep / CodeQL + config review"]
    B --> C["Unit tests token, state, PKCE, owner checks"]
    C --> D["Build + deploy staging + test IdP"]
    D --> E["Auth smoke: login, callback, session"]
    E --> F["Authorization matrix A/B/role/tenant"]
    F --> G["ZAP passive + API tests có giới hạn"]
    G --> H["Triage findings + coverage + artifact redaction"]
    H --> I{"Policy đã đạt?"}
    I -- "Có trong phạm vi" --> J["Ghi quyết định release"]
    I -- "Không / chưa đủ coverage" --> K["Sửa code, fixture hoặc scope"]
    K --> A
```

### 16.1. Ví dụ mức độ kiểm tra theo giai đoạn

| Giai đoạn | Kiểm tra | Điều không được suy luận |
|---|---|---|
PR/SAST | Token validation config, logger, handler, missing owner check theo rule. | Không có finding không chứng minh mọi redirect/session/role đúng. |
Unit tests | Kiểm tra `state`, nonce, validation `iss/aud/exp`, mapping claim. | Mock thành công không bảo đảm IdP/gateway staging cấu hình đúng. |
Integration tests | AS giả hoặc test IdP, code exchange/refresh/logout theo flow. | Không tự bao phủ tất cả browser/SDK/client types. |
Staging smoke | Login đúng user, auth context hợp lệ, cookie/token lifecycle. | Một phiên Admin không chứng minh Customer A/B được phân quyền. |
Authorization tests | Ma trận scope, role, tenant, ownership và business state. | Chưa kiểm tra đầy đủ nếu chỉ thử một object ID. |
DAST | ZAP phân tích traffic và active scan an toàn trên endpoint được phép. | Không biến redirect/401/403 do thiếu auth thành “0 lỗ hổng”. |
Release gate | Báo cáo findings + coverage + an toàn test và owner. | CI exit 0 không chứng minh mọi scenario đã kiểm tra thành công. |

### 16.2. Những trạng thái pipeline nên phân biệt

```text
AUTH_FLOW_OK             Đăng nhập test, callback và session thành công
AUTH_FLOW_FAILED         Login/redirect/PKCE/state hoặc IdP chưa hoạt động
AUTH_NOT_CONFIGURED      Scanner thiếu test credential/session context
TOKEN_VALIDATION_FAILURE Test chỉ ra RS/client chấp nhận token trái policy
AUTHZ_VIOLATION          User/role không được phép vẫn truy cập tài nguyên
NOT_COVERED              Chưa kiểm tra được role, object hoặc phiên
SCAN_ABORTED_SAFETY      Dừng vì lockout, rate limit hoặc ảnh hưởng hệ thống
FINDING_NEEDS_TRIAGE     Alert chưa đủ bằng chứng xác minh
TESTED_NO_FINDING        Các test được chỉ định đã chạy; chưa phát hiện lỗi tương ứng
```

Một lượt kiểm thử có thể **đăng nhập thành công** nhưng vẫn có **NOT_COVERED** ở các role khác. Đừng ép toàn bộ kết quả thành một PASS duy nhất.

### 16.3. Không đưa token thật vào artifacts

Khi cần xuất kết quả, chỉ giữ URL đã bỏ code/query secret, method, HTTP status, loại token/role giả định, policy expected và trace ID an toàn. Không in body token response hoặc session cookie trong CI console. Với test có 401/403, lưu bằng chứng đã redacted và kết quả log ở tầng đáng tin để điều tra.

## 17. Tình huống thực hành: “Đã đăng nhập nhưng scanner vẫn chỉ nhận 401”

### 17.1. Bối cảnh

Ứng dụng staging giả định:

- Web client: `https://staging.example.test`.
- OIDC Provider test: `https://idp.staging.example.test`.
- Orders API: `https://staging.example.test/api/v1/orders`.
- Customer A và B có các đơn hàng thử khác nhau.
- Login sử dụng Authorization Code + PKCE; web app có BFF lưu access token và gửi session cookie cho browser.

Scanner được cấu hình gửi trực tiếp `GET /api/v1/orders` nhưng không mang cookie đúng ứng dụng. HTTP history:

```text
1. GET /orders                    -> 302 /login
2. GET /login                     -> 302 https://idp.staging.example.test/authorize?...
3. GET /auth/callback?code=***    -> 302 /orders   (đã redacted)
4. GET /orders                    -> 200 HTML
5. GET /api/v1/orders             -> 401 JSON
6. GET /api/v1/orders             -> 401 JSON
```

Các dòng trên là **dữ liệu mô phỏng** và chưa đủ để suy ra nguồn tạo `401`.

### 17.2. Câu hỏi điều tra

1. Browser đã có session cookie sau callback chưa? Cookie `Domain`, `Path`, `Secure`, `SameSite` có cho phép gửi đến path API qua BFF không?
2. ZAP đang gửi request **qua browser/BFF có session**, hay tự gọi API trực tiếp không mang Bearer token?
3. Orders API đòi access token do BFF gửi, hay chấp nhận cookie trực tiếp? Sơ đồ luồng nào đúng với implementation?
4. Token có hết hạn hoặc bị refresh thất bại giữa lúc scanner chạy không?
5. Response 401 đến từ gateway hay resource server? Có request ID và log tương quan không?
6. Scanner có vô tình dùng cookie của user khác hoặc mất context khi chuyển host không?
7. Kết quả quét đã thực sự bao phủ endpoint Orders sau xác thực chưa?

### 17.3. Cách xử lý theo thứ tự

1. **Không lặp active scan để thử may rủi.** Dừng các job gây 401/429 liên tục nếu chạm ngưỡng.
2. **Đối chiếu một request thành công từ client test**: đường đi, host/path, cookie hoặc Authorization header đã được ẩn giá trị.
3. **Xác định cách scanner phải giữ session**; cấu hình Context/session/role hoặc dùng test harness sinh traffic phù hợp.
4. **Chạy lại request đọc an toàn** với Customer A, ghi response schema và request ID.
5. **Tách phiên Customer B** và tạo test object-level authorization cho đơn của A.
6. **Đánh dấu coverage đúng**: những lần 401 trước đó là thiếu phiên/chưa được xác minh, không phải proof of security.
7. Lưu kết quả, bổ sung kiểm tra refresh/expiry và test hồi quy cho pipeline.

### 17.4. Ma trận kết quả minh họa

| Test | Quan sát | Kết luận ban đầu |
|---|---|---|
Browser login và callback | Thành công với test IdP | `AUTH_FLOW_OK` cho đường đã test. |
Scanner gọi Orders API không cookie/token | 401 | `AUTH_NOT_CONFIGURED`, chưa quét được chức năng bảo vệ. |
Customer A đọc đơn A bằng phiên đúng | 200 JSON hợp lệ | Đã xác minh một trường hợp đọc có quyền. |
Customer B đọc đơn A | 403 từ resource server theo log | Từ chối đúng trong case đó; vẫn cần kiểm tra các resource khác. |
Token sai audience | 401 theo test fixture | Dấu hiệu validation hoạt động trong ca đã thử. |
Access token hết hạn giữa chừng | Scanner không refresh được | `NOT_COVERED` cho các phép thử phía sau; cần sửa session management. |

## 18. Bài tập tự đánh giá

1. OAuth 2.0 và OIDC khác nhau ở mục tiêu và token nào?
2. Trong Authorization Code + PKCE, `code_challenge` và `code_verifier` được dùng ở bước nào?
3. Vì sao `state`, `nonce` và PKCE không thể xem là ba tên gọi cho cùng một cơ chế?
4. ID token hợp lệ có thể được dùng thay access token gửi đến mọi API không? Vì sao?
5. Tại sao scope `orders.read` chưa đủ chứng minh Customer A được xem đơn của B?
6. Khi ZAP liên tục nhận redirect `/login`, có thể kết luận gì về độ bao phủ?
7. Nếu logout xong access token vẫn hoạt động tới thời điểm hết hạn, điều đó có luôn là sai cấu hình không?
8. Làm thế nào để test hai role mà không vô tình dùng chung cookie/token trong cùng scanner context?
9. Nếu client được bảo vệ bằng BFF session cookie, điểm nào nên chịu trách nhiệm bảo vệ CSRF và điểm nào kiểm tra access token?
10. Những dữ liệu nào tuyệt đối không nên xuất hiện trong báo cáo HTTP history và log CI?
11. Khi WAF trả `403` cho một phép kiểm thử, vì sao không thể mặc định backend đã thực thi đúng object authorization?
12. Vì sao unit test kiểm tra `iss/aud` có ích nhưng không thay thế được kiểm thử runtime trên staging?

## 19. Những ngộ nhận thường gặp

**“OAuth 2.0 là giao thức đăng nhập.”** OAuth là khung ủy quyền; OIDC bổ sung lớp nhận dạng. Có thể xây login dựa trên OAuth theo nhiều cách, nhưng không được coi mọi access token là chứng cứ nhận dạng đã được xác minh.

**“JWT ký đúng thì API nào cũng được nhận.”** Sai. Token cần đúng issuer, audience, thời hạn, mục đích và quyền sử dụng; ID token không phải access token API.

**“Đã dùng PKCE thì không cần state hay kiểm tra session.”** Sai. PKCE gắn code exchange với verifier, trong khi state/session binding và nonce theo OIDC xử lý những rủi ro khác.

**“User đăng nhập được thì có thể xem mọi tài nguyên có scope read.”** Sai. Scope/role không thay thế kiểm tra quyền sở hữu/tenant của từng object.

**“Quét bằng token Admin là đủ kiểm tra phân quyền.”** Sai. Muốn đánh giá BOLA/BFLA phải có ma trận nhiều principal, role, resource và trạng thái.

**“Response 401/403 nghĩa là scanner đã kiểm thử thành công API.”** Sai. Chưa chắc request đến đúng backend hoặc có đúng phiên, input và quyền.

**“Tắt WAF hoặc bỏ qua login giúp DAST chính xác hơn.”** Không thể tự ý làm vậy. Cần đánh giá môi trường, scope và quyền kiểm thử; lớp WAF là một phần đường đi thực tế, còn lỗi backend cần xác minh bằng code/test được phép.

**“Logout luôn làm mọi token hết hiệu lực ngay.”** Không đúng với mọi kiến trúc. Access token tự chứa có thể tiếp tục hợp lệ tới expiry nếu không có cơ chế từ chối/thu hồi phù hợp.

**“Dùng dữ liệu test thì không cần ẩn log.”** Không hẳn. Token test vẫn là credential có hiệu lực trong phạm vi của nó; không nên lan truyền qua report và artifact không kiểm soát.

## 20. Checklist cho một lượt kiểm thử OAuth/OIDC

| Trước khi quét | Trong khi quét | Sau khi quét |
|---|---|---|
Xác định client type: SPA, BFF hoặc confidential server. | Xác nhận đúng issuer, redirect và callback staging. | Ghi các flow/role/state thực sự đã kiểm tra. |
Liệt kê AS/IdP, resource server, gateway, host được phép. | Theo dõi 302/login, 401/403, 429, session expiry. | Phân biệt FP, verified issue và NOT_COVERED. |
Chuẩn bị user A/B/admin test và tài nguyên theo owner. | Kiểm tra đúng token/cookie thuộc đúng user. | Xóa/ẩn token, code, cookie khỏi báo cáo. |
Cấu hình scope và những endpoint không được active scan. | Quan sát log và guardrail; dừng nếu gây lockout/tải. | Thu hồi credential test khi cần theo policy. |
Xác định trường hợp state/nonce/PKCE cần unit/integration test. | Không mở rộng sang IdP ngoài phạm vi được duyệt. | Bổ sung regression cho token validation/owner checks. |
Kiểm tra cách lưu và bảo vệ test credentials. | Không quét active bừa bãi trên auth/token endpoints. | Lưu tool/rule/build version, request ID và owner xử lý. |

## 21. Tổng kết

**Mô hình hóa OAuth 2.0 và OpenID Connect là điều kiện để DAST có xác thực tạo ra kết quả có ý nghĩa.** Bản đồ cần thể hiện **client, authorization server, resource server, browser/BFF, redirect, token, cookie và các ranh giới tin cậy**. Với Authorization Code + PKCE, phải hiểu code exchange, state, nonce và cách các token được xác minh theo đúng mục đích; không nhầm ID token với access token hoặc scope với quyền trên từng tài nguyên.

Trong kiểm thử, điều quan trọng không chỉ là **đăng nhập thành công**, mà là **đã dùng đúng danh tính, role, scope, trạng thái phiên và tài nguyên** ở mỗi request. DAST với **OWASP ZAP** hỗ trợ quan sát HTTP runtime; API tests có thể chứng minh những kịch bản phân quyền cụ thể; SAST bằng **Semgrep/CodeQL** hỗ trợ xem đường xử lý token, logger, validation và owner checks trong mã nguồn. Khi đưa vào CI/CD, luôn báo cáo rõ **coverage, nguyên nhân 401/403, sự cố phiên, sai dương và khoảng trống chưa kiểm tra**, đồng thời bảo vệ token và dữ liệu đăng nhập trong mọi artifact. Nhờ vậy, kết luận về bảo mật đăng nhập và phiên có thể được kiểm chứng, thay vì chỉ dựa vào một lần quét không có cảnh báo.
