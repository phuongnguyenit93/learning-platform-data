# Identity Provider trong hệ thống OAuth 2.0 sử dụng opaque token

**Identity Provider (IdP)** là thành phần chịu trách nhiệm **xác thực danh tính** của người dùng hoặc tổ chức và cung cấp thông tin định danh đáng tin cậy cho ứng dụng. Khi người dùng đăng nhập bằng tài khoản doanh nghiệp, passkey hoặc một phương thức đa yếu tố, IdP quyết định danh tính nào đã được xác thực và trong ngữ cảnh nào.

Trong hệ thống OAuth 2.0, IdP thường hoạt động cùng **Authorization Server (AS)**. Authorization Server thực hiện các giao thức ủy quyền, cấp access token và có thể cung cấp **token introspection** để Resource Server kiểm tra hiệu lực của **opaque access token**. Hai vai trò thường nằm trong cùng một sản phẩm, nhưng **không đồng nghĩa về trách nhiệm**: IdP xác thực *ai đang đăng nhập*; Authorization Server quyết định *client được cấp quyền gì và token nào có thể được phát hành*; Resource Server quyết định *request có được truy cập tài nguyên cụ thể hay không*.

Bài học tập trung vào Identity Provider như một thành phần kiến trúc: quan hệ với OAuth 2.0 và OpenID Connect (OIDC), quy trình phát hành opaque token, quản lý danh tính và phiên, scope/audience, thu hồi token, cache và khả năng chịu lỗi.

## 1. Identity Provider là gì và giải quyết vấn đề nào?

Nếu mỗi ứng dụng tự lưu mật khẩu, xác thực người dùng, quản lý phiên, MFA và khôi phục tài khoản, tổ chức phải duy trì nhiều tập dữ liệu và chính sách bảo mật trùng lặp. IdP tập trung các chức năng này để ứng dụng dựa vào **kết quả xác thực từ một nguồn được tin cậy**, thay vì tự xử lý toàn bộ vòng đời định danh.

IdP có thể đảm nhiệm:

- **Quản lý danh tính:** duy trì tài khoản, định danh ổn định, nhóm, tổ chức và liên kết với kho người dùng như LDAP hoặc Active Directory.
- **Xác thực:** kiểm tra mật khẩu, passkey, khóa bảo mật, xác thực đa yếu tố (MFA) và chính sách đăng nhập theo rủi ro.
- **Single Sign-On (SSO):** cho phép sử dụng một phiên đăng nhập IdP để đi qua nhiều ứng dụng theo chính sách.
- **Liên kết danh tính (federation):** chấp nhận bằng chứng xác thực từ IdP khác thông qua giao thức như OIDC hoặc SAML.
- **Quản lý phiên và sự kiện danh tính:** đăng xuất, khóa tài khoản, vô hiệu hóa phiên, phát hiện đăng nhập bất thường và ghi log kiểm toán phù hợp.
- **Cung cấp thuộc tính định danh:** subject, tên hiển thị, email đã xác minh, nhóm hoặc thông tin tenant; chỉ công bố dữ liệu cần thiết và được phép.

Lợi ích của IdP không nằm ở việc mọi API đều phải gọi IdP để biết người dùng là ai. Tùy giao thức, ứng dụng nhận thông tin từ ID token, phiên phía server hoặc lời gọi tới dịch vụ danh tính. API nghiệp vụ thường dựa trên **access token do Authorization Server phát hành**, có chính sách kiểm tra độc lập.

### Ví dụ dễ hình dung

Một công ty có ba ứng dụng: Quản lý đơn hàng, Quản lý kho và Báo cáo. Nhân viên đăng nhập tại IdP của công ty. Sau khi IdP xác thực thành công, từng ứng dụng tiếp tục dùng luồng OAuth 2.0/OIDC để nhận token theo **scope và audience riêng**. Một người dùng đã đăng nhập thành công không có nghĩa họ được phép tạo lệnh thanh toán hoặc truy cập mọi đơn hàng.

## 2. Phân biệt IdP, Authorization Server, Client và Resource Server

| Thành phần | Trách nhiệm chính | Nhận và xử lý dữ liệu gì? |
|---|---|---|
| **Identity Provider** | Xác thực người dùng, duy trì danh tính và phiên đăng nhập | Credential, yếu tố MFA, chính sách xác thực, thuộc tính định danh |
| **Authorization Server** | Xử lý OAuth 2.0 authorization grant, cấp và quản lý token, cung cấp introspection/revocation nếu hỗ trợ | Authorization request, grant, scope, audience/resource, token |
| **Client** | Ứng dụng yêu cầu quyền truy cập thay mặt người dùng hoặc bằng danh tính của chính nó | Authorization code, access token, có thể có refresh token và ID token |
| **Resource Server** | Bảo vệ API, kiểm tra access token và thực thi ủy quyền trên tài nguyên | Bearer access token, kết quả introspection hoặc claims JWT, dữ liệu nghiệp vụ |
| **User Agent** | Trình duyệt hoặc môi trường người dùng tương tác với đăng nhập và consent | Cookie phiên IdP, redirect, trang đăng nhập; không tự trở thành nơi đáng tin cậy để xác minh access token |

**Ba khái niệm thường bị lẫn:**

1. **Authentication (xác thực):** chứng minh một chủ thể là ai. Đây là thế mạnh của IdP.
2. **Authorization (ủy quyền):** quyết định client được truy cập tài nguyên nào và thao tác gì. Authorization Server cấp token theo grant; Resource Server vẫn phải kiểm tra quyền ở từng request.
3. **Token validation (xác minh token):** xác định access token từ issuer tin cậy có còn hợp lệ và dành cho API không. Resource Server thực hiện việc này bằng introspection hoặc xác minh JWT, tùy định dạng token và hợp đồng hệ thống.

**OAuth 2.0 là khung ủy quyền, không tự cung cấp giao thức đăng nhập chuẩn cho ứng dụng.** Khi ứng dụng cần đăng nhập liên kết và biết danh tính người dùng, **OpenID Connect** bổ sung lớp xác thực trên OAuth 2.0. Trong OIDC, thành phần xác thực và phát hành ID token được gọi là **OpenID Provider (OP)**, một vai trò IdP cụ thể. Không phải mọi IdP đều là OpenID Provider và không phải mọi Authorization Server đều cung cấp OIDC.

## 3. Hai kiểu bố trí IdP trong kiến trúc

### 3.1. IdP và Authorization Server là một nền tảng

Đây là mô hình phổ biến ở hệ thống doanh nghiệp. Một nền tảng danh tính vừa cung cấp đăng nhập/MFA/SSO, vừa phát hành OAuth access token và có thể cung cấp introspection endpoint.

```mermaid
flowchart LR
    U[Người dùng] --> C[Client ứng dụng]
    C -->|OIDC / OAuth 2.0| I[IdP + Authorization Server]
    I -->|Xác thực và consent| U
    I -->|Opaque access token| C
    C -->|Bearer token| R[Resource Server]
    R -->|Introspection| I
    I -->|active, scope, aud, exp| R
```

Ưu điểm là chính sách tài khoản, phiên, cấp token và thu hồi có thể được quản lý tập trung. Tuy nhiên, IdP/AS trở thành thành phần vận hành quan trọng: một sự cố tại token endpoint hoặc introspection endpoint có thể ảnh hưởng đến đăng nhập mới, làm mới token hoặc xác minh token.

### 3.2. IdP ngoài và Authorization Server nội bộ tách rời

Một tổ chức có thể xác thực người dùng qua **IdP doanh nghiệp bên ngoài**, trong khi một **Authorization Server nội bộ** phát hành access token dùng cho các API của chính sản phẩm.

```mermaid
flowchart LR
    U[Người dùng] --> C[Ứng dụng]
    C -->|Đăng nhập qua federation| E[IdP doanh nghiệp]
    E -->|Bằng chứng danh tính| A[Authorization Server nội bộ]
    A -->|Opaque access token cho API nội bộ| C
    C -->|Bearer token| R[Orders API]
    R -->|Introspection token do AS nội bộ phát hành| A
    A -->|active, scope, aud| R
```

Sơ đồ là **mô hình logic**: trong triển khai thực tế, việc redirect, callback, trao đổi authorization code hoặc assertion giữa thành phần tùy giao thức federation. Không được nhận một chuỗi JWT hoặc assertion từ IdP ngoài rồi mặc nhiên coi nó là access token dành cho API nội bộ.

Khi tách hai vai trò, Authorization Server nội bộ cần:

- Xác minh nguồn và nội dung bằng chứng từ IdP ngoài theo giao thức liên kết tin cậy.
- Ánh xạ chủ thể bên ngoài sang tài khoản/tenant nội bộ, tránh dựa vào email có thể thay đổi hoặc trùng lặp.
- Kiểm tra quyền truy cập của client, consent và chính sách sản phẩm.
- Phát hành token có **issuer, audience, scope và vòng đời** của chính hệ thống nội bộ.
- Xác định cách khóa tài khoản hoặc kết thúc phiên từ IdP ngoài ảnh hưởng đến grant/access token nội bộ.

Khóa tài khoản ở IdP ngoài **không tự động** khiến mọi opaque access token đã phát hành bởi Authorization Server nội bộ bị thu hồi, trừ khi hệ thống có đồng bộ trạng thái hoặc chính sách hiệu lực phù hợp.

## 4. Luồng đăng nhập OIDC kết hợp opaque access token

Xét ứng dụng web có Resource Server là `Orders API`. Client sử dụng **Authorization Code + PKCE**. Nền tảng IdP đồng thời đảm nhiệm vai trò Authorization Server và OpenID Provider.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client web
    participant I as IdP / Authorization Server
    participant R as Orders API
    U->>C: Mở ứng dụng cần đăng nhập
    C->>I: Redirect /authorize, scope, state, PKCE
    I->>U: Đăng nhập, MFA nếu cần, consent
    U->>I: Hoàn thành xác thực và đồng ý
    I-->>C: Redirect về redirect_uri với authorization code + state
    C->>I: POST /token, code + code_verifier
    I-->>C: Opaque access token, ID token nếu OIDC, refresh token nếu được cấp
    C->>R: GET /orders + Bearer opaque_access_token
    R->>I: POST /introspect (xác thực Resource Server)
    I-->>R: active=true, aud, scope, exp, sub...
    R->>R: Kiểm tra audience, scope và quyền trên đơn hàng
    R-->>C: 200 OK hoặc 401/403
```

**Diễn giải theo ranh giới trách nhiệm:**

1. **Client khởi tạo:** chuyển người dùng đến authorization endpoint; truyền `client_id`, `redirect_uri`, `response_type=code`, `scope`, `state` và `code_challenge` theo PKCE.
2. **IdP xác thực:** nhận diện người dùng, kiểm tra credential/MFA, áp dụng chính sách phiên và hiển thị consent khi cần.
3. **Authorization Server chấp thuận grant:** kiểm tra client, redirect URI, quyền được cấp và phát hành authorization code ngắn hạn.
4. **Client đổi code:** gửi authorization code cùng `code_verifier` đến token endpoint theo loại client; nhận access token và có thể nhận ID token, refresh token.
5. **Resource Server xác minh access token:** với opaque token, gọi introspection đến đúng Authorization Server tin cậy hoặc dùng kết quả cache còn hiệu lực.
6. **Resource Server ủy quyền:** ngay cả khi `active: true`, API phải kiểm tra audience, scope và quyền trên dữ liệu cụ thể.

Trong bước 1, `state` giúp liên kết authorization response với yêu cầu ban đầu, `PKCE S256` bảo vệ authorization code trước nguy cơ bị chặn lấy. Với OIDC, client còn phải **xác minh ID token** theo issuer, chữ ký, audience, thời hạn và `nonce` khi đã gửi `nonce` trong yêu cầu; các biện pháp này có mục đích khác nhau.

### 4.1. Access token, ID token và refresh token không thể hoán đổi

| Token | Mục đích | Người nhận/điểm xác minh |
|---|---|---|
| **Opaque access token** | Ủy quyền gọi Resource Server | API dùng introspection hoặc nguồn tra cứu được tin cậy |
| **ID token (OIDC)** | Thông báo sự kiện và kết quả xác thực tới client | Client kiểm tra chữ ký và claims OIDC; thường là JWT |
| **Refresh token** | Xin access token mới khi grant còn hợp lệ | Chỉ gửi đến token endpoint của Authorization Server |

Ví dụ, một ứng dụng có thể nhận **ID token dạng JWT** và **access token dạng opaque** trong cùng phản hồi token endpoint. Điều này hoàn toàn bình thường: JWT ở đây giúp client xác minh kết quả đăng nhập; opaque token giúp API kiểm tra quyền truy cập. **Không đưa ID token vào header Bearer khi gọi Orders API** chỉ vì ID token có `sub` và `email`.

## 5. Ví dụ HTTP: IdP, token endpoint và introspection

Giả sử ứng dụng có `client_id=orders-web`, API cần scope `orders:read` và audience `https://api.example.test/orders`. Các địa chỉ và giá trị bên dưới chỉ để minh họa, **không phải credentials thực**.

### 5.1. Authorization request (rút gọn)

```http
GET /authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=openid%20profile%20orders%3Aread&state=<random-state>&code_challenge=<S256-challenge>&code_challenge_method=S256 HTTP/1.1
Host: identity.example.test
```

Trong triển khai thực, client cần yêu cầu resource/audience đúng bằng cách được nhà cung cấp hỗ trợ, ví dụ `resource` theo RFC 8707. Không mặc định mọi IdP hiểu cùng một tham số tùy biến.

### 5.2. Đổi authorization code lấy token

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<authorization-code>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&client_id=orders-web&code_verifier=<original-pkce-verifier>
```

Request thể hiện cách một **public client** có thể gửi `client_id` mà không có client secret. Với **confidential client**, Authorization Server còn yêu cầu phương pháp xác thực client phù hợp, ví dụ HTTP Basic, private_key_jwt hoặc mTLS theo cấu hình.

Phản hồi có thể có cấu trúc:

```json
{
  "access_token": "opaque-access-token-demo-AT1",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "id_token": "<signed-oidc-id-token>",
  "refresh_token": "<opaque-refresh-token-if-issued>"
}
```

`expires_in` nêu thời hạn **access token** tính bằng giây; không phải thời hạn bắt buộc của refresh token. Authorization Server có thể không cấp refresh token, và chỉ cấp ID token khi thực hiện OIDC hợp lệ. Phản hồi chứa token phải được bảo vệ khỏi cache ngoài ý muốn, ví dụ `Cache-Control: no-store`.

### 5.3. Resource Server hỏi introspection

API nhận:

```http
GET /orders HTTP/1.1
Host: api.example.test
Authorization: Bearer opaque-access-token-demo-AT1
```

Resource Server gọi introspection endpoint, sử dụng TLS và tự xác thực bằng credential được cấp riêng:

```http
POST /oauth2/introspect HTTP/1.1
Host: identity.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token-demo-AT1>&token_type_hint=access_token
```

Phản hồi minh họa:

```json
{
  "active": true,
  "iss": "https://identity.example.test",
  "sub": "user-123",
  "client_id": "orders-web",
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "iat": 1796400000,
  "exp": 1796400600
}
```

`active` là trường cơ bản trong RFC 7662; các trường khác phụ thuộc token, cấu hình Authorization Server và chính sách dữ liệu dành cho bên introspect. API không được giả định mọi phản hồi đều chứa đầy đủ `sub`, `aud`, `exp` hay `iss`; nếu thiếu metadata mà chính sách API bắt buộc phải có, API cần từ chối hoặc áp dụng cơ chế kiểm tra khác đã được thiết kế.

Nếu token hết hạn, bị thu hồi hoặc không hợp lệ, Authorization Server có thể trả:

```json
{"active": false}
```

**Không nhầm lẫn:** HTTP `200` chứa `active: false` là một câu trả lời introspection hợp lệ nhưng token không có hiệu lực. HTTP `401` từ **introspection endpoint** có thể cho biết Resource Server gọi introspection chưa được xác thực đúng; không phải bằng chứng rằng access token của người dùng bị vô hiệu hóa.

### 5.4. Quyết định cuối cùng nằm tại Resource Server

Các kiểm tra tối thiểu:

1. Tin đúng Authorization Server/issuer đã cấu hình; không chọn endpoint kiểm tra bằng dữ liệu tùy ý do client cung cấp.
2. Kiểm tra `active` là boolean `true` và token còn trong hạn theo thông tin có được.
3. Kiểm tra `aud` dành cho Orders API; một token dành cho Billing API phải bị từ chối ngay cả khi còn active.
4. Kiểm tra scope `orders:read` trên endpoint đọc dữ liệu; endpoint ghi yêu cầu scope khác, ví dụ `orders:write`.
5. Kiểm tra quyền dữ liệu: người dùng `user-123` có quyền trên đơn hàng cụ thể hay không, tenant có khớp không và chính sách sản phẩm có cho phép không.

**Xác thực thành công tại IdP không cấp quyền truy cập mọi API.** IdP cung cấp bằng chứng danh tính; Authorization Server cấp token trong phạm vi grant; Resource Server thực thi quyền trên request thực tế.

## 6. Scope, audience và danh tính khi nhiều ứng dụng cùng dùng IdP

SSO mang lại khả năng đăng nhập thuận tiện, nhưng mỗi API phải có biên giới quyền riêng.

Giả sử một nhân viên truy cập ba ứng dụng dùng cùng IdP:

| Ứng dụng | Audience dự kiến | Scope ví dụ | Có thể làm gì? |
|---|---|---|---|
| Ứng dụng bán hàng | `orders-api` | `orders:read` | Đọc đơn hàng được phép |
| Ứng dụng kho | `inventory-api` | `stock:read` | Xem hàng tồn kho được phép |
| Ứng dụng thanh toán | `payment-api` | `payments:create` | Tạo thanh toán khi chính sách nghiệp vụ cho phép |

Một access token có `aud=orders-api` và `scope=orders:read` **không hợp lệ cho** `payment-api`. API thanh toán không được bỏ qua audience vì nhận thấy cùng người dùng đã đăng nhập tại IdP.

Một số IdP phát hành thông tin nhóm hoặc vai trò doanh nghiệp. Những thông tin này hỗ trợ xây dựng chính sách nhưng cần được kiểm tra ngữ nghĩa:

- **Scope** mô tả quyền được cấp cho client đối với một API, không phải mọi quyền của người dùng trong tổ chức.
- **Audience** giới hạn Resource Server được sử dụng token.
- **Role/Group** là thuộc tính định danh hoặc ứng dụng; chỉ có ý nghĩa khi nguồn dữ liệu, thời điểm cập nhật và chính sách ánh xạ được định nghĩa.
- **Subject (`sub`)** xác định chủ thể trong không gian của issuer; khi liên kết nhiều IdP, nên nhận diện bằng cặp **(issuer, subject)** thay vì chỉ dựa vào email.
- **Tenant/Organization** cần được kiểm tra khi truy cập dữ liệu đa khách hàng; một scope hợp lệ vẫn không cho phép truy cập chéo tenant.

Nếu ứng dụng muốn quyền mới, ví dụ `payments:create`, nó cần đi qua quy trình cấp quyền được Authorization Server cho phép. Không thể chỉ thêm scope vào request introspection hay sửa client-side claim để nâng quyền.

## 7. IdP và vòng đời tài khoản, phiên, token

Trong vận hành, cần phân biệt tối thiểu **ba trạng thái**:

1. **Tài khoản tại IdP:** đang hoạt động, bị khóa, đang yêu cầu MFA hoặc bị xóa.
2. **Phiên đăng nhập tại IdP:** còn hiệu lực để SSO hay đã đăng xuất/hết hạn.
3. **Authorization grant và token:** client có quyền còn hiệu lực hay không; access token/refresh token đã bị thu hồi hoặc hết hạn chưa.

Ba trạng thái này thường liên quan nhưng **không mặc nhiên thay đổi đồng thời**. Ví dụ, người dùng đăng xuất khỏi ứng dụng A không nhất thiết kết thúc SSO ở IdP, và khóa tài khoản tại IdP không tự động thu hồi mọi access token đã phát hành nếu AS không có cơ chế đồng bộ trạng thái.

### 7.1. Mô hình thu hồi

- **Đăng xuất khỏi ứng dụng:** client xóa phiên và token lưu cục bộ; nếu chính sách yêu cầu, gọi revocation endpoint để thu hồi refresh token và các access token liên quan.
- **Đăng xuất SSO:** chấm dứt phiên tại IdP, có thể sử dụng cơ chế logout của OIDC khi được hỗ trợ; các phiên ứng dụng và token phải có chính sách xử lý riêng.
- **Khóa tài khoản:** IdP từ chối đăng nhập mới; AS nên xác định liệu các grant và token đang hoạt động phải bị thu hồi hoặc vô hiệu khi introspection.
- **Thu hồi grant:** ngăn tiếp tục sử dụng quyền đã cấp; điều này có thể dẫn tới từ chối refresh token hoặc access token tùy thiết kế.

RFC 7009 định nghĩa token revocation endpoint. Thu hồi **refresh token** chủ yếu ngăn phát hành access token mới; các access token cũ không luôn bị vô hiệu ngay nếu thiếu chính sách thu hồi liên quan.

### 7.2. Độ trễ thu hồi do cache

Giả sử:

```text
10:00:00  IdP khóa tài khoản nhân viên.
10:00:01  Authorization Server đánh dấu opaque access token bị vô hiệu.
10:00:02  Orders API còn cache introspection active=true, TTL 20 giây.
10:00:20  Cache cũ hết hạn; API introspect lại và nhận active=false.
```

Nếu API đã cache trạng thái trước khi thu hồi, nó **có thể tiếp tục chấp nhận token trong cửa sổ cache**. Do đó mục tiêu “khóa người dùng có hiệu lực trong tối đa 5 giây” phải được chuyển thành cấu hình và yêu cầu cụ thể đối với **đồng bộ trạng thái IdP → AS**, **TTL cache**, cơ chế invalidation và đường truy cập thực tế.

Với API rất nhạy cảm, có thể dùng cache TTL ngắn, hủy cache chủ động hoặc kiểm tra trạng thái ở thời điểm giao dịch. Cần đo thời gian thu hồi thực tế qua nhiều instance thay vì chỉ dựa vào cấu hình của một máy.

## 8. IdP với OAuth opaque token: yêu cầu bảo mật

### 8.1. Bảo vệ tài khoản và phiên IdP

IdP là đích tấn công có giá trị cao. Một cuộc chiếm đoạt tài khoản tại đây có thể dẫn đến quyền truy cập nhiều ứng dụng. Vì vậy, cần:

- Ưu tiên xác thực chống phishing như passkey/WebAuthn khi phù hợp; áp dụng MFA cho tình huống cần.
- Giới hạn thử mật khẩu, phát hiện đăng nhập bất thường và kiểm soát khôi phục tài khoản.
- Bảo vệ cookie phiên với `Secure`, `HttpOnly`, `SameSite` phù hợp, chống CSRF và session fixation theo mô hình web.
- Yêu cầu xác thực lại hoặc xác thực tăng cường (`step-up authentication`) cho thao tác rủi ro cao, nếu chính sách sản phẩm cần.
- Theo dõi việc thay đổi phương thức xác thực, reset mật khẩu, đăng ký thiết bị và các thay đổi quyền quan trọng.

### 8.2. Bảo vệ luồng OAuth/OIDC

- Client phải đăng ký `redirect_uri` chính xác, kiểm tra `state`, triển khai PKCE S256 và xác thực ID token theo OIDC khi sử dụng OIDC.
- Token endpoint yêu cầu xác thực confidential client theo phương thức được hỗ trợ; public client không thể bảo mật một `client_secret` đóng gói sẵn trong ứng dụng.
- Authorization Server không cấp scope/audience vượt grant hoặc chính sách của client; đánh giá lại trạng thái phiên và consent khi cần.
- Access token và refresh token không xuất hiện trong URL, log hoặc hệ thống analytics; bảo vệ kênh truyền bằng TLS.
- Khi phát hành bearer token cần chống đánh cắp và replay; có thể sử dụng **sender-constrained token** như mTLS-bound token hoặc DPoP nếu kiến trúc và nhà cung cấp hỗ trợ.

### 8.3. Bảo vệ introspection endpoint

Introspection endpoint không phải API công khai cho bất cứ ai hỏi trạng thái token:

1. Chỉ Resource Server hoặc client được ủy quyền mới được gọi, với xác thực và phân quyền phù hợp.
2. Bắt buộc TLS, giới hạn rate, giám sát truy cập bất thường và bảo vệ credential của bên gọi.
3. Giảm lượng metadata trả về theo bên gọi và policy: một API không cần mọi thuộc tính nhạy cảm của người dùng.
4. Không trả thông tin chi tiết khiến kẻ tấn công dùng introspection làm công cụ liệt kê token.
5. Không log token thô; có thể ghi mã định danh an toàn hoặc fingerprint/HMAC phục vụ liên kết sự kiện.

Với opaque token, Authorization Server thường lưu trạng thái token ở server. Token cần được sinh bằng nguồn ngẫu nhiên mật mã với entropy đủ cao; có thể lưu **mã băm/HMAC của token** thay cho chuỗi gốc khi thiết kế kho tra cứu. Không tạo token từ ID tuần tự hoặc thông tin người dùng dễ đoán.

## 9. Federation, multi-tenant và nhiều IdP

Một ứng dụng B2B có thể hỗ trợ đăng nhập từ IdP của nhiều khách hàng. Khi đó, vấn đề phức tạp không còn chỉ là xác thực mật khẩu mà là **ánh xạ danh tính và xác định nhà phát hành được tin cậy**.

Ví dụ hai doanh nghiệp đều có một người dùng email `admin@example.test` trong dữ liệu thử nghiệm. Nếu hệ thống chỉ dùng email làm khóa chính, nó có thể liên kết nhầm người dùng giữa các tổ chức. Một định danh ổn định hơn là:

```text
internal_principal = map(tenant_id, external_issuer, external_subject)
```

Khi IdP ngoài gửi OIDC ID token hoặc SAML assertion, lớp federation phải kiểm tra bằng chứng theo giao thức: chữ ký, issuer, audience/recipient, hạn dùng, nonce hoặc điều kiện replay khi áp dụng, sau đó ánh xạ subject và tenant. **Không lấy một chuỗi JWT bất kỳ từ trình duyệt rồi tin `sub` trong đó.**

Hai mô hình thường dùng:

- **Một Authorization Server nội bộ:** tiếp nhận bằng chứng đã xác thực từ nhiều IdP doanh nghiệp, phát hành opaque access token có issuer nội bộ. Resource Server chỉ introspect token của issuer này. Cách tiếp cận đơn giản hóa chính sách và ánh xạ quyền giữa các ứng dụng.
- **Nhiều Authorization Server đáng tin:** mỗi issuer phát hành token cho những API nhất định. Resource Server cần cấu hình allowlist issuer và cách xác minh phù hợp với **từng issuer**, chống nhầm lẫn token giữa tổ chức, audience và client.

Không tự suy ra introspection endpoint chỉ từ dữ liệu không đáng tin cậy trong token. Opaque token thường không công khai issuer; cần xác định nguồn phát hành qua **cấu hình route/tenant/client hoặc lớp môi giới tin cậy**, chứ không thử lần lượt mọi IdP bằng một bearer token không xác thực nguồn.

Khi sử dụng nhiều IdP, cần cân nhắc **đồng bộ deprovisioning**, thay đổi tên/email, đăng xuất liên kết, quyền của nhóm doanh nghiệp, luân chuyển khóa liên kết và trường hợp IdP ngoài không sẵn sàng.

## 10. Khả năng chịu lỗi: IdP hoặc Authorization Server gián đoạn

IdP/AS tập trung giảm công sức quản lý danh tính nhưng cũng tập trung rủi ro vận hành. Cần biết hệ thống thất bại ở bước nào, bởi **đăng nhập**, **cấp token**, **refresh token** và **introspection** là các đường xử lý khác nhau.

| Sự cố | Hệ quả | Cách xử lý an toàn |
|---|---|---|
| Trang đăng nhập IdP không khả dụng | Người dùng mới không thể xác thực hoặc hoàn tất SSO | Thông báo gián đoạn; không bỏ qua đăng nhập/MFA |
| Token endpoint gặp lỗi | Client không đổi được code hoặc refresh token | Retry có giới hạn, backoff; không tự tạo token hay kéo dài `exp` |
| Introspection timeout, không có cache hợp lệ | API không xác minh được opaque token | **Fail closed**, có thể trả `503` theo hợp đồng API |
| Introspection trả `active: false` | Token không có hiệu lực | Từ chối access token, thường `401 Unauthorized` |
| Introspection trả `active: true` nhưng thiếu scope | Token không đủ quyền | Từ chối thao tác, thường `403 Forbidden` |
| Phản hồi introspection xác thực thất bại | API không đủ quyền hỏi trạng thái token | Xử lý lỗi cấu hình/bên gọi, không coi token người dùng tự động vô hiệu |
| IdP ngoài ngừng hoạt động nhưng AS nội bộ còn hoạt động | Đăng nhập mới hoặc xác thực lại có thể gián đoạn | Đánh giá chính sách sử dụng phiên/grant đã xác thực; không tin assertion không kiểm chứng |
| Kênh đồng bộ khóa tài khoản bị chậm | Token cũ có thể còn hoạt động | Theo dõi độ trễ đồng bộ, thu hồi và giới hạn TTL phù hợp |

### 10.1. Cache introspection là công cụ hiệu năng, không phải nguồn chân lý vĩnh viễn

Nếu API cache kết quả `active: true`, thời hạn cache nên dựa trên yêu cầu thu hồi và không vượt thời gian còn lại của token:

```text
ttl_cache = min(ttl_chinh_sach, max(0, exp - now))
```

Đây là công thức minh họa trong trường hợp có `exp`. Nếu `exp` vắng mặt, Resource Server cần giới hạn TTL độc lập đủ chặt, không mặc định “hợp lệ mãi”. Cache nên phân biệt **kết quả active**, **kết quả inactive** và **lỗi không thể xác minh**; timeout/`5xx` không phải `active: false` và không nên biến thành cache âm làm sai trạng thái token.

Cache key nên tính đến token và ngữ cảnh xác minh đáng tin như issuer/audience/Resource Server; tránh ghi token thô vào log hoặc bộ nhớ cache chia sẻ không kiểm soát. Nhiều instance cần thiết kế nhất quán và đo tác động đến thu hồi.

### 10.2. Tăng độ sẵn sàng ở đúng lớp

Các biện pháp thông dụng gồm:

- Chạy nhiều instance cho các chức năng IdP và AS quan trọng, có health check và cân bằng tải.
- Dùng kho trạng thái/phiên/token có cơ chế sao lưu và khôi phục, kiểm soát tính nhất quán của thu hồi.
- Tách giới hạn tải đăng nhập, token endpoint và introspection để tránh một đợt refresh lớn làm ảnh hưởng toàn hệ thống.
- Đặt timeout hợp lý, giới hạn retry, rate limit và circuit breaker; đảm bảo log/metrics không rò credential.
- Thiết kế quy trình xoay khóa ký ID token/JWT, certificate TLS và credential introspection mà không ngắt dịch vụ quá mức.

**Fail closed** có thể khiến một phần API tạm không sẵn sàng khi introspection gặp lỗi. Đây là lựa chọn phải được thể hiện rõ trong mục tiêu dịch vụ và kế hoạch dự phòng, thay vì âm thầm cho phép token chưa được xác minh.

## 11. Trường hợp thực tế: khóa một nhân viên trong hệ thống nhiều API

Giả sử doanh nghiệp sử dụng IdP `Corporate Identity`. Một nhân viên đăng nhập vào ứng dụng `Operations Portal` và nhận opaque access token cho `Orders API`, scope `orders:read`, audience `orders-api`. Cùng người dùng đó chưa được cấp scope `payments:create` cho `Payments API`.

| Tình huống | Thành phần chịu trách nhiệm | Kết quả mong đợi |
|---|---|---|
| Nhân viên đăng nhập với MFA | IdP | Xác minh danh tính, tạo phiên theo chính sách |
| Portal yêu cầu access token | Authorization Server | Cấp opaque token cho `orders-api` với `orders:read` theo grant |
| Portal gọi `GET /orders` | Orders API | Introspect token, kiểm tra `active`, `aud`, `scope` và quyền dữ liệu |
| Portal dùng cùng token gọi `POST /payments` | Payments API | Từ chối vì audience/scope không phù hợp |
| Quản trị viên khóa tài khoản | IdP và cơ chế đồng bộ trạng thái với AS | Ngăn đăng nhập mới, áp dụng quy tắc kết thúc grant/thu hồi |
| Portal tiếp tục gửi token cũ | Orders API và Authorization Server | Từ chối khi trạng thái thu hồi đã được phản ánh; chịu ảnh hưởng TTL cache |
| Introspection không liên lạc được với AS | Orders API | Dùng cache còn hạn nếu được phép; nếu không, từ chối an toàn |

Từ góc nhìn thiết kế, **IdP quyết định nhân viên còn được xác thực hay không**; **Authorization Server quyết định token còn hiệu lực và grant có còn được chấp nhận không**; **Orders API quyết định token đó có được đọc đơn hàng được yêu cầu không**. Một hệ thống an toàn phải kết nối ba lớp chính sách mà không đánh đồng trách nhiệm của chúng.

## 12. Checklist triển khai Identity Provider cho hệ thống opaque token

### Danh tính và liên kết

1. Xác định IdP/OP tin cậy, issuer rõ ràng, nguồn danh tính và cơ chế ánh xạ `(issuer, subject)` sang tài khoản/tenant nội bộ.
2. Bảo vệ đăng nhập bằng chính sách MFA, session, phát hiện rủi ro và quy trình khôi phục tài khoản; áp dụng quyền tối thiểu cho quản trị IdP.
3. Xác định cách khóa tài khoản, đăng xuất SSO, xóa người dùng và thay đổi nhóm ảnh hưởng đến grant, refresh token và access token.

### OAuth 2.0 và quyền truy cập

4. Tách vai trò IdP, Authorization Server, Client và Resource Server, kể cả khi chúng chạy trong một sản phẩm.
5. Dùng Authorization Code + PKCE cho client có người dùng khi phù hợp; kiểm tra `state`, `redirect_uri` và ID token theo OIDC.
6. Phát hành opaque access token khó đoán, có thời hạn; xác định scope, audience và nguồn issuer cho từng Resource Server.
7. Bảo vệ token endpoint, introspection endpoint và revocation endpoint bằng TLS, xác thực bên gọi khi yêu cầu, phân quyền và giới hạn lưu lượng.
8. Resource Server phải kiểm tra `active`, audience, scope, hạn dùng và quyền trên tài nguyên, không chấp nhận token chỉ vì user đã SSO.

### Vận hành, thu hồi và quan sát

9. Xác định mục tiêu hiệu lực thu hồi, bao gồm đồng bộ IdP → AS, TTL cache introspection và nhiều instance.
10. Thiết kế timeout, retry và fail closed cho sự cố AS; không coi lỗi introspection là token inactive, không tiếp tục cấp quyền nếu không có bằng chứng hợp lệ.
11. Theo dõi đăng nhập thất bại, phát hành/thu hồi token, lỗi introspection, cache hit/miss, độ trễ thu hồi, lỗi liên kết tenant và sự kiện thay đổi danh tính.
12. Tránh ghi token/credential thô vào log, giới hạn dữ liệu cá nhân trong introspection và áp dụng chính sách lưu trữ, truy cập, xóa dữ liệu thích hợp.

## 13. Những hiểu lầm thường gặp

**“Identity Provider và Authorization Server luôn là một.”** Không đúng. Một sản phẩm có thể đảm nhiệm cả hai, nhưng xác thực danh tính và cấp quyền/token là trách nhiệm khác nhau; trong federation chúng thường do các hệ thống riêng xử lý.

**“Đăng nhập thành công qua IdP đồng nghĩa có quyền gọi mọi API.”** Không đúng. Resource Server phải kiểm tra audience, scope, quyền trên tài nguyên và trạng thái access token.

**“ID token có `sub` nên có thể dùng thay opaque access token.”** Không đúng. ID token phục vụ xác thực với client OIDC; access token mới là credential để gọi Resource Server. Không dùng nhầm các token khác mục đích.

**“Khóa người dùng tại IdP khiến mọi access token lập tức vô hiệu.”** Không mặc nhiên. Cần cơ chế cập nhật trạng thái tại Authorization Server và xử lý cache introspection. Token đã cấp có thể còn hiệu lực trong một khoảng thời gian.

**“Opaque token không cần xác minh, chỉ cần chuỗi có hình dạng hợp lệ.”** Không đúng. API phải kiểm tra trạng thái và metadata từ nguồn tin cậy. Opaque token không tự mang bằng chứng quyền truy cập mà API có thể suy ra bằng cách giải mã.

**“Khi introspection lỗi, nên trả `active: true` để hệ thống không gián đoạn.”** Không đúng. Đây là cấp quyền cho credential chưa được xác minh. Có thể dùng cache dương **còn hạn** nếu chính sách cho phép; không có bằng chứng hợp lệ thì fail closed.

**“Hai IdP có cùng email thì chắc chắn là cùng một người.”** Không đúng. Phải xét issuer, subject, tenant và quy trình liên kết tài khoản đáng tin.

## 14. Kết luận

**Identity Provider** là nền tảng quản lý và xác thực danh tính, thường kết hợp với **Authorization Server** để hỗ trợ đăng nhập liên kết, SSO và cấp token trong hệ thống OAuth 2.0/OIDC. Với kiến trúc dùng **opaque access token**, Authorization Server giữ trạng thái và cung cấp introspection; **Resource Server** dùng dữ liệu đó để xác minh token, kiểm tra audience/scope và thực thi quyền nghiệp vụ.

Thiết kế đúng cần nối liền **vòng đời tài khoản**, **phiên IdP**, **authorization grant**, **token**, **cache introspection** và **chính sách API**. Khi ranh giới trách nhiệm rõ ràng, hệ thống có thể vừa tạo trải nghiệm đăng nhập thống nhất, vừa giới hạn quyền theo tài nguyên và duy trì khả năng thu hồi cũng như chịu lỗi theo yêu cầu bảo mật.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0), RFC 6750 (Bearer Token Usage), RFC 7009 (Token Revocation), RFC 7636 (PKCE), RFC 7662 (Token Introspection), RFC 8414 (Authorization Server Metadata), RFC 8707 (Resource Indicators), RFC 9068 (JWT Access Token Profile), RFC 9700 (OAuth 2.0 Security Best Current Practice), OpenID Connect Core và OpenID Connect Discovery.
