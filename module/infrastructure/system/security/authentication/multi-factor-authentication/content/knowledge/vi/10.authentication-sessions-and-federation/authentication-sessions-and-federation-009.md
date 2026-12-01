# Ngăn API, đăng nhập cũ và đường thay thế bỏ qua yêu cầu MFA

## 1. Khi MFA chỉ có ở màn hình đăng nhập mới

Một tổ chức triển khai đăng nhập qua nhà cung cấp danh tính (Identity Provider — **IdP**): nhân viên nhập mật khẩu rồi xác thực bằng khóa bảo mật. Trình duyệt đã được bảo vệ tốt. Tuy nhiên, ứng dụng di động phiên bản cũ vẫn gọi một API nhận tên đăng nhập và mật khẩu, sau đó được phát access token. Một dịch vụ khác cho phép người dùng đăng nhập bằng đường *legacy login* không chuyển qua IdP. Kẻ tấn công có mật khẩu bị lộ chỉ cần chọn **đường không yêu cầu MFA**.

Đó là **MFA bypass bằng đường truy cập thay thế**. Nguyên nhân không nhất thiết nằm ở yếu tố thứ hai; vấn đề là các đường đăng nhập và cấp quyền không cùng thực thi chính sách xác thực.

Bài học thuộc chương **Phiên xác thực và liên kết định danh**, trong học phần **Xác thực đa yếu tố (MFA)**. Nội dung là **bảo mật chung**, không phụ thuộc ngôn ngữ lập trình, framework hay nhà cung cấp. Mục tiêu là bảo đảm mọi đường đưa một người dùng đến dữ liệu hoặc quyền nhạy cảm đều cần **bằng chứng xác thực tương đương mức chính sách yêu cầu**, thay vì chỉ dựa vào giao diện đăng nhập hiện đại.

Sau bài, bạn có thể nhận diện đường bypass qua API, giao thức cũ và đăng nhập liên kết; phân biệt người dùng với workload tự động; thiết kế cổng kiểm tra MFA ở phía máy chủ; bảo vệ access/refresh token, phiên và recovery; xây dựng kế hoạch loại bỏ đường cũ và ma trận kiểm thử có thể kiểm chứng.

## 2. MFA bypass xảy ra ở đâu trong kiến trúc?

```mermaid
flowchart LR
  U[Người dùng hoặc kẻ có mật khẩu] --> W[Đăng nhập web mới]
  U --> L[Đăng nhập cũ / giao thức cũ]
  U --> M[Ứng dụng di động / API trực tiếp]
  U --> R[Reset / fallback / recovery]
  W --> IDP[IdP / Verifier có MFA]
  IDP --> T[Phiên / access token]
  L --> X[Đường cấp token khác]
  M --> X
  R --> X
  X --> T
  T --> API[API tài nguyên và dịch vụ]
  API --> D[Dữ liệu / hành động nhạy cảm]
```

Nếu `X` phát hành token hoặc phiên có quyền giống `IDP` mà không kiểm tra cùng điều kiện MFA, chính sách của trang đăng nhập mới trở nên **không nhất quán**. Một đường khác cũng nguy hiểm: `API` chấp nhận cookie mới được tạo sau bước mật khẩu, khi MFA còn đang chờ.

Các bề mặt cần xem không chỉ là `/login`:

| Bề mặt | Mẫu lỗi thường gặp | Tác động |
|---|---|---|
| **API đăng nhập trực tiếp** | API nhận password rồi trả bearer token dù web yêu cầu MFA | Đăng nhập bằng một yếu tố |
| **Endpoint phiên bản cũ** | `/v1/...` không có middleware MFA mới | Đường cũ cấp cùng quyền |
| **Ứng dụng desktop/mobile cũ** | Có luồng đăng nhập riêng, không qua IdP hoặc không hỗ trợ step-up | Người dùng có thể chọn phiên thấp hơn chính sách |
| **Giao thức xác thực cũ** | Cơ chế chỉ trao đổi username/password, không hỗ trợ xác thực nhiều bước | Một mật khẩu lộ vẫn đủ tạo phiên |
| **Token đã phát hành trước khi bật MFA** | Token lâu hạn hoặc refresh token cũ không được thu hồi/đánh giá lại | MFA mới không có hiệu lực với phiên cũ |
| **SSO/liên kết danh tính** | Ứng dụng tin `SSO success` mà không xác minh AAL/thời điểm xác thực | Phiên từ IdP hoặc đường khác yếu hơn được chấp nhận |
| **Fallback/recovery** | Mất khóa thì chuyển sang email/SMS yếu, hoặc tự gỡ MFA | Kẻ tấn công cố ý chọn đường yếu |
| **API nghiệp vụ** | API kiểm tra người dùng tồn tại nhưng không kiểm tra phiên đã hoàn tất MFA | Có dữ liệu trước khi vượt yếu tố thứ hai |

**Phân biệt rõ:** API không tự động là đường bypass; API được thiết kế đúng có thể sử dụng phiên đã xác thực mạnh. Lỗi xảy ra khi **API bỏ qua bằng chứng, mức bảo đảm hoặc phân quyền mà tài nguyên yêu cầu**.

## 3. Một chính sách phải bao phủ toàn bộ đường truy cập

Chính sách nên được phát biểu theo **tài khoản/người dùng, loại tài nguyên, hành động và mức bảo đảm**, không theo trang nào đang hiển thị nút MFA.

Ví dụ chính sách khái niệm:

> Một người dùng muốn truy cập dữ liệu cá nhân phải có phiên xác thực hợp lệ ở mức được tổ chức phê duyệt. Khi thay yếu tố xác thực, xuất dữ liệu hàng loạt hoặc quản trị, dịch vụ phải kiểm tra mức mạnh hơn/độ mới của xác thực nếu chính sách yêu cầu, **bất kể yêu cầu đến từ web, mobile, API hay SSO**.

| Loại yêu cầu | Bằng chứng tối thiểu cần có | Kiểm soát bổ sung |
|---|---|---|
| Xem nội dung công khai | Không nhất thiết cần đăng nhập | Giới hạn dữ liệu công khai |
| Bắt đầu phiên đăng nhập | Kiểm tra đầu vào, giới hạn thử | Chỉ cấp giao dịch xác thực tạm |
| Hoàn tất MFA | Verifier xác minh đúng tài khoản và authenticator, đủ điều kiện | Chống replay/race, phát hành phiên phù hợp |
| Đọc dữ liệu tài khoản | Session hoặc token tin cậy từ sự kiện xác thực đủ mức | Kiểm tra quyền với đối tượng dữ liệu |
| Đổi email/thiết bị khôi phục | Phiên đủ mức và đủ mới | Reauthentication, cảnh báo và kiểm soát thay đổi |
| Cấp quyền admin, xuất dữ liệu hàng loạt | Mức bảo đảm theo đánh giá rủi ro | Step-up, phê duyệt nội dung, giới hạn quyền và audit |
| Tác vụ giữa các hệ thống không có người dùng tương tác | Xác thực **workload identity** phù hợp | Token scope hẹp, vòng đời khóa, phân quyền máy; không giả lập MFA người dùng |

Trong NIST **SP 800-63B-4 (2025)**, phiên **không được coi là đạt AAL cao hơn sự kiện xác thực đã tạo ra phiên**. Ở AAL2, verifier phải cung cấp ít nhất một lựa chọn chống phishing; ở AAL3, phải đáp ứng các điều kiện mạnh hơn, bao gồm chống phishing. Hãy dùng AAL làm đầu vào chính sách khi áp dụng NIST, nhưng **AAL không thay authorization**: một phiên xác thực rất mạnh vẫn có thể thiếu quyền đối với một tài nguyên.

## 4. Ranh giới xác thực ở API: token có mặt chưa đủ

Đối với mỗi yêu cầu bảo vệ, phía dịch vụ cần biết ít nhất:

1. **Ai hoặc cái gì đang gọi?** Người dùng trong một phiên, ứng dụng được ủy quyền, hay một workload tự động?
2. **Credential có đáng tin không?** Chữ ký hoặc kết quả tra cứu token hợp lệ, đúng issuer/audience, còn hạn, chưa bị thu hồi, đúng resource/scope?
3. **Bằng chứng xác thực người dùng đã hoàn tất chưa?** Một ticket chờ MFA không thể dùng như access token đầy đủ.
4. **Đủ mức và độ mới cho thao tác này không?** Mức xác thực đã được kiểm chứng; có bắt buộc chống phishing/step-up/reauth không?
5. **Đủ quyền và đúng đối tượng không?** Tài khoản A không được xem dữ liệu B chỉ vì đã vượt MFA.

Một **access token** chứng minh rằng bên gọi đang sở hữu credential mà máy chủ tài nguyên chấp nhận; bản thân việc có token **không chứng minh người dùng hiện diện ngay lúc gọi API**, cũng không tự chứng minh lần đăng nhập ban đầu đã qua MFA. Phải hiểu token được phát hành từ **luồng nào, cho chủ thể nào, với phạm vi và bằng chứng xác thực nào**. Đặc biệt, access token của ứng dụng máy tự động có ngữ nghĩa khác token thay mặt người dùng.

### 4.1. Chặn `MFA_PENDING` truy cập tài nguyên

Sau khi mật khẩu hợp lệ, ứng dụng có thể cần một ticket tạm để hoàn tất MFA. Ticket này phải chỉ cho phép các thao tác **tiếp tục hoặc hủy xác thực**; không được mở API hồ sơ, tài chính, export, cấu hình, token refresh hay quyền quản trị.

```text
Ví dụ minh họa (không phải endpoint thật):

POST /auth/start              → bắt đầu xác thực
POST /auth/complete-mfa       → xác minh thử thách còn hạn
GET  /api/profile            → chỉ cho session AUTHENTICATED đủ mức
POST /api/admin/grant-role    → còn phải có quyền và step-up nếu cần

Sai: /api/profile chấp nhận cookie 'password_verified'.
Đúng: /api/profile kiểm tra phiên đã hoàn tất MFA + quyền đối tượng.
```

Không được tin cờ `mfa=true`, `login_complete=true` hay `aal=3` do client tự gửi. Việc cấp phiên đầy đủ chỉ diễn ra **sau** khi verifier kiểm tra bằng chứng của đúng tài khoản/thử thách, ngăn dùng lại và ghi nhận mức bảo đảm đã đạt.

### 4.2. Kiểm soát ở gateway và dịch vụ cùng phải nhất quán

Một API gateway có thể kiểm tra token, xác thực issuer và chặn những đường thiếu xác thực. Nhưng gateway **không biết toàn bộ quyền nghiệp vụ** của từng bản ghi hay giao dịch, và có thể có đường nội bộ/legacy bỏ qua gateway.

- **Tầng nhận yêu cầu:** xác thực token/phiên, kiểm tra thời hạn và đối tượng nhận, loại client, giới hạn cơ bản.
- **Tầng nghiệp vụ:** kiểm tra AAL/chính sách với hành động, quyền đối tượng, step-up, trạng thái tài khoản và phê duyệt giao dịch.
- **Tầng phát hành token/phiên:** chỉ phát hành quyền khi bằng chứng MFA hợp lệ, không chuyển token pending thành token đầy đủ bằng đổi scope đơn giản.

Quy tắc **deny by default** áp dụng cho đường chưa được phân loại. Không cho phép một API mới tự động được truy cập chỉ vì không nằm trong danh sách endpoint cấm.

## 5. Đăng nhập cũ: vì sao username/password không còn là đủ?

**Legacy authentication** là những cơ chế/endpoint cũ có thể được thiết kế khi dịch vụ chưa yêu cầu MFA hoặc chưa có luồng tương tác nhiều bước. Chúng có thể tồn tại trong ứng dụng cũ, giao thức email, phần mềm tự viết, luồng desktop hay integration. Không phải mọi giao thức cũ đều chắc chắn mất an toàn trong mọi kiến trúc; vấn đề phải kiểm tra là **nó có cho phép truy cập cùng tài nguyên mà không thực thi được chính sách xác thực hiện hành hay không**.

### 5.1. Phân loại trước khi xử lý

| Loại đường cũ | Câu hỏi đánh giá | Hướng xử lý |
|---|---|---|
| Username/password trực tiếp tới dịch vụ | Có phát hành phiên đủ quyền mà không qua MFA? | Loại bỏ hoặc thay bằng đăng nhập qua verifier/IdP hỗ trợ MFA |
| Giao thức chỉ trao đổi password | Có thể xác thực tương tác đa yếu tố hoặc có lớp kiểm soát thay thế được thẩm định? | Tắt khi không bảo đảm chính sách; thay bằng giao thức hiện đại/phương thức được hỗ trợ |
| API key lâu hạn cấp cho **người dùng** | Key có được tạo trước MFA, không hết hạn hoặc quá rộng quyền? | Thu hồi/chuyển đổi sang token scope hẹp, lifecycle và xác minh người dùng khi cấp key |
| Thiết bị/ứng dụng không cập nhật | Có còn kết nối và gọi endpoint legacy từ xa không? | Kế hoạch nâng phiên bản, hạn chuyển đổi và chặn endpoint không đạt chính sách |
| Basic authentication tại endpoint nội bộ | Có bị xem là xác thực người dùng đủ mức chỉ với password? | Không cho đường password-only trở thành ngoại lệ MFA của người dùng |
| Luồng quản trị/dự phòng | Có cho phép một mật khẩu riêng vượt quy tắc MFA? | Bảo vệ bằng phương thức tương đương hoặc quy trình khẩn cấp được kiểm soát |

**Không mặc nhiên coi 'app password' là yếu tố thứ hai.** Một mật khẩu riêng dành cho ứng dụng cũ vẫn thuộc nhóm **điều biết** và thường không mang bằng chứng người dùng đã vượt MFA; nếu ứng dụng có quyền rộng, nó có thể trở thành cửa hậu. Nếu một hệ thống bắt buộc giữ kết nối cũ vì thiết bị chuyên dụng, phải có **đánh giá rủi ro, giới hạn tài nguyên, phân vùng, cơ chế giám sát và mốc loại bỏ**, không quảng bá rằng đã đạt MFA đồng nhất.

### 5.2. Vô hiệu hóa đường cũ phải có kiểm chứng

Ẩn nút *đăng nhập kiểu cũ* không đủ. Nếu endpoint, giao thức hoặc token cũ vẫn được chấp nhận, kẻ tấn công có thể sử dụng nó **không qua giao diện**. Cần kiểm tra cả domain phụ, API version cũ, service chạy song song, kênh quản trị và máy chủ dự phòng. Khi tắt endpoint, cần xác minh **không còn token mới được phát hành từ luồng đó** và có chính sách xử lý những token đã phát hành trước đây.

## 6. OAuth/OIDC: tránh cấp token bằng luồng đi vòng MFA

Một trường hợp quan trọng là **Resource Owner Password Credentials (ROPC) grant** của OAuth 2.0: client nhận trực tiếp username/password của người dùng rồi dùng chúng để xin token. Luồng này không có chỗ tự nhiên cho xác thực nhiều bước như MFA hoặc WebAuthn.

**RFC 9700 — OAuth 2.0 Security Best Current Practice (01/2025)** quy định **ROPC MUST NOT be used**. Lý do không chỉ vì MFA: nó khiến người dùng đưa mật khẩu cho client, mở rộng nơi credential có thể lộ và phá vỡ ranh giới với authorization server.

Hướng hiện đại cho ứng dụng đại diện người dùng là **Authorization Code flow** với biện pháp bảo vệ như **PKCE** theo yêu cầu/khuyến nghị tương ứng, thông qua **authorization server/IdP** thực thi MFA. Sau đó client được cấp code/token theo giao thức, không phải thu mật khẩu của người dùng rồi bỏ qua MFA. Theo RFC 9700, public client **phải dùng PKCE** để ngăn authorization code injection; confidential client cũng được khuyến nghị dùng PKCE. Các redirect, issuer và authorization response phải được kiểm tra đầy đủ.

```mermaid
sequenceDiagram
  participant U as Người dùng
  participant C as Ứng dụng client
  participant I as Authorization server / IdP
  participant A as API tài nguyên
  U->>C: Yêu cầu truy cập
  C->>I: Redirect đăng nhập / xin quyền (state, PKCE)
  I->>U: Xác thực và MFA theo chính sách
  U->>I: Hoàn tất bằng chứng tại IdP
  I-->>C: Trả authorization code về redirect đã kiểm tra
  C->>I: Đổi code lấy token với PKCE/kiểm tra thích hợp
  I-->>C: Token cho chủ thể, scope, audience phù hợp
  C->>A: Gọi API bằng access token
  A->>A: Xác minh token + mức bảo đảm cần thiết + quyền
  A-->>C: Dữ liệu hoặc từ chối
```

**Không hiểu nhầm:** chuyển sang OAuth/OIDC không tự bảo đảm MFA. Nếu IdP có luồng *password-only*, cho phép tài khoản cũ hoặc phát token sai ngữ cảnh, ứng dụng vẫn có thể bị bypass. API tài nguyên cũng phải kiểm tra đúng loại token, đối tượng nhận, scope và điều kiện của tài nguyên; **ID token dùng để xác thực với client không phải access token dùng để gọi API**.

### 6.1. Token refresh có thể giữ cửa hậu sống rất lâu

Một refresh token được cấp **trước khi tổ chức bật MFA** hoặc trước khi người dùng bị thay đổi quyền có thể tiếp tục cấp access token nếu hệ thống không có chính sách hết hạn và thu hồi. **Refresh không tự biến sự kiện mật khẩu đơn lẻ thành MFA**. Phải kiểm tra tuổi xác thực, AAL và quyền của phiên gốc; khi chính sách mới yêu cầu xác thực lại, không tiếp tục cấp token đủ quyền chỉ dựa trên refresh token cũ.

Theo NIST 2025, **access token và refresh token có thể còn giá trị sau khi phiên xác thực gốc đã kết thúc**; ứng dụng không được diễn giải sự hiện diện của access token như bằng chứng người dùng đang hiện diện. Thiết kế riêng TTL, rotation/revocation và reauthentication cho các trường hợp rủi ro.

## 7. Đăng nhập liên kết: RP phải kiểm chứng mức MFA, không chỉ 'SSO thành công'

Trong liên kết định danh (*federation*), IdP xác thực người dùng, còn **Relying Party (RP)** tiếp nhận kết quả. Nếu RP chỉ nhìn thấy browser quay về với trạng thái *login success*, nó chưa chắc biết người dùng đã được xác thực ở **mức mà tài nguyên yêu cầu**.

| Thành phần cần xem | Câu hỏi tại RP |
|---|---|
| **Issuer / chữ ký** | Kết quả có thật sự do IdP đã tin cậy phát hành và chưa bị sửa không? |
| **Audience / client** | Assertion/token này được phát hành **cho ứng dụng này** chứ không phải dịch vụ khác? |
| **Subject** | `sub`/định danh thuộc đúng tài khoản đã liên kết? Có tránh gắn tài khoản theo email trùng không? |
| **Thời hạn, nonce/state, replay** | Giao dịch đăng nhập còn hợp lệ và không bị chuyển code/assertion sang phiên khác? |
| **Authentication context** | `acr`, `amr` hoặc thuộc tính tương ứng đã được IdP xác nhận và **được thống nhất ngữ nghĩa** chưa? |
| **Authentication time** | `auth_time` hoặc bằng chứng tương ứng có đủ mới cho thao tác? |
| **Chính sách RP** | Kết quả xác thực có thỏa AAL, chống phishing và quyền mà tài nguyên yêu cầu? |

Trong OpenID Connect, **`acr`, `amr`, `auth_time`** là các thông tin có thể mô tả phương thức, mức và thời điểm xác thực, nhưng **không tự có một ánh xạ AAL phổ quát giữa mọi IdP**. RP phải kiểm tra token, cấu hình mapping và hợp đồng tin cậy. Không coi `amr=["mfa"]` là bằng chứng AAL3 hoặc chứng nhận phishing resistance chỉ vì chuỗi chữ chứa từ *mfa*.

### 7.1. Step-up qua SSO phải kiểm tra kết quả thực tế

Khi tài nguyên cần phiên vừa được xác thực lại, RP có thể dùng cơ chế hỗ trợ của OIDC như `max_age` và yêu cầu authentication context phù hợp. Với OIDC Core, `max_age` giới hạn tuổi lần xác thực chủ động tại IdP; khi dùng tham số này, ID token trả về phải có `auth_time` để RP đối chiếu. Việc yêu cầu một `acr` cụ thể **không bảo đảm IdP đã thực thi yêu cầu**, vì hỗ trợ và cách xử lý context khác nhau; RP phải **xác minh giá trị thực tế trong kết quả**.

### 7.2. Liên kết tài khoản không nên chỉ dựa trên email

Trong OIDC, định danh liên kết ổn định thường dựa trên **cặp `iss` + `sub`** từ kết quả đã xác minh. Không tự động gắn một tài khoản SSO mới vào tài khoản cũ chỉ vì hai hồ sơ có cùng email hay tên đăng nhập; các trường này có thể thay đổi, được tái cấp hoặc không đủ tính độc nhất. Một thao tác **account linking** cho tài khoản nhạy cảm cần quy trình xác minh chủ tài khoản ở mức phù hợp, không phải đường bypass giúp thay thế danh tính đã đăng ký.

## 8. Đường thay thế thường bị bỏ sót: reset, recovery, 'remember device'

Một hệ thống có thể thực thi MFA ở login nhưng cho phép **đổi lại phương thức đăng nhập** bằng một đường yếu hơn:

| Đường thay thế | Nguy cơ bypass | Kiểm soát |
|---|---|---|
| **Quên mật khẩu** | Reset mật khẩu rồi tự động tắt MFA | Password reset không tự hủy yếu tố khác; recovery được kiểm soát riêng |
| **Mất thiết bị MFA** | Helpdesk gỡ MFA chỉ nhờ một cuộc gọi/email | Xác minh người yêu cầu theo quy trình, quyền helpdesk hạn chế, audit và thông báo |
| **Đổi số/email recovery** | Kẻ tấn công chuyển kênh khôi phục sang của mình | Reauth/step-up phù hợp và thông báo đến liên hệ đã đăng ký |
| **Thêm authenticator mới** | Phiên bị chiếm gắn khóa của kẻ tấn công | Kiểm tra mức xác thực khi binding, xác minh challenge, thông báo độc lập |
| **'Nhớ thiết bị'** | Cookie/đặc điểm thiết bị bị sao chép hoặc sống quá lâu | Chỉ dùng theo quy tắc đã thẩm định; không coi fingerprint/IP tự thân là yếu tố MFA |
| **Magic link / email OTP** | Biến quyền kiểm soát inbox thành đường đăng nhập đủ quyền | Phân biệt login với recovery; email không phải OOB authenticator theo NIST 2025 |
| **Tài khoản khẩn cấp** | Tài khoản password-only không kiểm soát trở thành cửa hậu | Quyền/phạm vi tối thiểu, bảo vệ credential, audit, cảnh báo và diễn tập |

**Authenticator dự phòng đã đăng ký** khác với **account recovery**. Nếu còn khóa/passkey hoặc phương thức khác **đủ mức**, người dùng có thể xác thực bằng nó. Nếu không còn đủ authenticator, phải đi qua **recovery có xác minh**; một mã email hoặc ticket hỗ trợ không tự làm phiên đạt AAL2/AAL3. Không thiết kế fallback dựa trên nguyên tắc *không dùng được MFA thì bỏ MFA*.

## 9. Tài khoản máy tự động: đừng nhầm miễn MFA với miễn xác thực

Không phải mọi API call đều do **con người** thực hiện. Một tác vụ dự phòng tự động, service-to-service hoặc job chạy định kỳ có thể cần credential không tương tác. **Không thể yêu cầu một daemon tự nhập TOTP như người dùng** rồi coi đó là an ninh mạnh hơn; phải sử dụng **workload authentication** phù hợp.

| Chủ thể | Hướng xác thực | Phòng tránh bypass |
|---|---|---|
| Người dùng gọi API trực tiếp | Phiên/token đã được phát hành từ xác thực người dùng phù hợp, MFA khi chính sách yêu cầu | Không tạo luồng password-only riêng cho API |
| Ứng dụng gọi API **thay mặt người dùng** | OAuth/OIDC hoặc cơ chế ủy quyền tương ứng, token scope/audience hẹp | Không cho client tự nâng AAL hoặc tự nhận là người dùng khác |
| Service-to-service **không đại diện một người dùng** | Workload identity, chứng chỉ, khóa mật mã hoặc OAuth client authentication/credentials theo mô hình phù hợp | Giới hạn resource, scope, quyền, TTL, quản lý/thu hồi khóa và audit |
| Người quản trị **tạo hoặc đổi** credential của service | MFA/reauth cho người quản lý, phê duyệt khi rủi ro cao | Không cho quyền tạo API key bằng session chưa hoàn tất MFA |

**Cấm nhầm lẫn:** không bắt một workload trải qua push MFA ở mỗi request **không có nghĩa** bất kỳ ai có password của người dùng được phép gọi API dưới danh nghĩa workload. Danh tính máy phải được xác minh riêng, quyền tối thiểu, không được nhận diện bằng header tự khai và không được tự mạo danh người dùng có quyền cao.

### 9.1. API key lâu hạn là vấn đề vòng đời, không phải một yếu tố MFA

API key nằm trong một biến cấu hình hoặc file có thể bị sao chép; khi bị lộ, nó trở thành bearer credential. Nếu thực sự cần key, tổ chức phải giới hạn scope, thời hạn, nguồn truy cập theo threat model, quản lý lưu trữ, phát hiện sử dụng bất thường, xoay/thu hồi và **bảo vệ hành động cấp key bằng MFA cho người có quyền**. Key không được mặc nhiên có quyền giống full user session chỉ vì người tạo ra nó đã từng xác thực MFA.

## 10. Session và token cũ: khi đổi chính sách, phải xử lý quyền còn tồn tại

Việc bật bắt buộc MFA hôm nay **không làm các phiên đã cấp hôm qua tự mất hiệu lực**. Nếu session cookie, refresh token, access token hay API key còn thời hạn, hệ thống phải quyết định **mức xác thực nào cho phép tiếp tục dùng chúng** và khi nào cần tái xác thực.

### 10.1. Dữ liệu cần gắn với phiên người dùng

- Chủ thể (`subject`), IdP/issuer, nguồn phiên và client phù hợp.
- Bằng chứng xác thực đã kiểm chứng: AAL hoặc authentication context được tổ chức hiểu đúng, đặc tính chống phishing khi bắt buộc.
- Thời điểm xác thực (`auth_time` hoặc thông tin tương đương), thời gian phiên và ngưỡng yêu cầu lại.
- Trạng thái revocation, quyền/scope hiện hành và thời điểm thay đổi chính sách.

Theo NIST SP 800-63B-4, session secret do máy chủ phiên phát hành khi xác thực, được truyền qua kênh bảo vệ và **không được nâng AAL vượt quá sự kiện xác thực**. Đối với cookie web, dùng cấu hình phù hợp như `Secure`, `HttpOnly`, `SameSite`, giới hạn thời gian, TLS và chống CSRF. Khi chuyển từ pre-auth/MFA pending sang đã hoàn tất, nên cấp/rotate session secret thay vì tái dùng ticket tạm.

### 10.2. Khi thay đổi từ password-only sang bắt buộc MFA

1. Xác định các **nguồn cấp credential** hiện có (IdP, API login cũ, ứng dụng cũ, service keys).
2. Xác định loại token/session đã cấp, hạn còn lại, cách refresh và khả năng thu hồi thực tế.
3. Quy định chính sách **từ chối hoặc step-up** đối với phiên chưa đủ mức khi truy cập tài nguyên được bảo vệ.
4. Thu hồi/giới hạn quyền những refresh token hoặc API key không phù hợp; cân nhắc thông báo chuyển đổi cho người dùng.
5. Kiểm thử token cũ sau thay đổi: nó không thể tiếp tục thực hiện hành động yêu cầu MFA nếu thiếu bằng chứng.

Không chỉ đổi màn hình login rồi để toàn bộ token password-only cũ sống đến khi người dùng tự logout. Đồng thời cũng không xóa token theo cách gây sự cố diện rộng mà không có kế hoạch khôi phục, hỗ trợ người dùng và rollback có kiểm soát.

## 11. Thiết kế cổng chính sách thống nhất cho mọi đường truy cập

Mã giả sau diễn tả nguyên tắc **độc lập công nghệ**, không phải bản triển khai có thể đưa nguyên vẹn vào sản xuất:

```text
function authorize(request, resource, action):
    if resource_is_public(resource, action):
        return ALLOW_PUBLIC

    credential = validate_credential_or_deny(request)
    # Kiểm tra chữ ký/introspection, issuer, audience, expiry, revocation...

    identity = resolve_verified_identity(credential)
    if identity is invalid:
        return DENY_UNAUTHENTICATED

    if identity.kind == WORKLOAD:
        if policy_allows_workload(resource, action) and
           workload_scope_and_authorization_allow(identity, resource, action):
            return ALLOW
        return DENY

    # Luồng người dùng: không coi password-only hoặc MFA_PENDING là full login
    if not credential.represents_completed_user_authentication:
        return DENY_MFA_PENDING

    if account_disabled_or_session_revoked(identity, credential):
        return DENY

    if not authorization_allows(identity, resource, action):
        return DENY_FORBIDDEN

    required = effective_policy(identity, resource, action)
    evidence = trusted_authentication_context(credential)
    if not meets_assurance(evidence, required.aal, required.properties):
        return REQUIRE_STEP_UP

    if authentication_too_old(evidence.auth_time, required.max_age):
        return REQUIRE_REAUTHENTICATION

    if required.transaction_approval and not approved_exact_action(request):
        return REQUIRE_TRANSACTION_APPROVAL

    return ALLOW
```

**Điểm cốt lõi:** cùng một chính sách được áp ở **tài nguyên/hành động**, bất kể request đi qua web, mobile, API version cũ hay federation. Một endpoint `legacy` không được tự gán `completed_user_authentication = true`. Thông tin `aal`, `amr`, `auth_time`, `is_mfa` phải đến từ token/assertion đã xác minh hoặc trạng thái phiên tin cậy, không phải do client tự sửa.

Khi kiểm tra mức bảo đảm, không chỉ so một **con số**; có hành động yêu cầu **đặc tính cụ thể** như phishing resistance hoặc authenticator không cho xuất private key. Nếu người dùng có phiên hợp lệ ở mức thấp nhưng cần step-up, hành động nhạy cảm phải **chưa được thực thi** cho đến khi kết quả xác thực bổ sung được verifier xác nhận.

## 12. Kế hoạch loại bỏ đường bypass mà không làm gián đoạn vận hành

### Giai đoạn 1 — Kiểm kê tất cả đường cấp quyền

Tạo danh sách: web login mới/cũ, API phát token, giao thức legacy, mobile/desktop, SSO/IdP, magic link, password reset, API key, refresh token, recovery và tài khoản khẩn cấp. Ghi rõ **chủ sở hữu, người dùng, tài nguyên truy cập, policy đang áp dụng và token được phát hành**. Không suy từ tài liệu rằng một endpoint đã ngừng dùng; cần bằng chứng từ cấu hình và nhật ký đã được phép truy cập.

### Giai đoạn 2 — Phân loại và xác định đích thay thế

| Nhóm | Quyết định mục tiêu |
|---|---|
| Luồng đăng nhập người dùng hiện đại | Chuyển về verifier/IdP hỗ trợ MFA và bằng chứng AAL |
| API trực tiếp bằng username/password | Chặn cấp token đủ quyền hoặc loại bỏ; chuyển client sang luồng hiện đại |
| Ứng dụng không hỗ trợ MFA | Nâng cấp, thay thế hoặc cô lập giới hạn quyền với ngoại lệ được phê duyệt |
| Workload tự động | Chuyển sang workload identity/credential phù hợp, scope tối thiểu |
| Dự phòng/recovery | Xác minh theo quy trình riêng, không biến thành login password-only |
| Phiên/token đã cấp | Hạn chế, hết hạn, thu hồi hoặc buộc reauth theo thời điểm chính sách có hiệu lực |

### Giai đoạn 3 — Thiết kế kiểm soát chung và rollout

Xác định rõ cổng **session/token assurance** cho tài nguyên; triển khai ở API gateway và các dịch vụ có quyền quyết định nghiệp vụ; giám sát luồng cũ trong môi trường kiểm thử/rollout có giới hạn; có ngày ngừng chấp nhận phương thức không đạt. Chuyển đổi người dùng và ứng dụng trước khi tắt hẳn endpoint cũ. Mọi ngoại lệ phải ghi **người phê duyệt, lý do, tài nguyên giới hạn, thời hạn và kiểm soát bổ trợ**, không có ngoại lệ mở vô hạn.

### Giai đoạn 4 — Đóng đường cũ và xác minh lần cuối

Tắt **thực tế** các đường không đáp ứng chính sách; thu hồi hoặc giới hạn token liên quan, kiểm thử cả đường trực tiếp. Theo dõi request sau ngày ngừng, trường hợp liên tục yêu cầu token qua legacy endpoint và số lượng phiên có assurance thấp. Chỉ tuyên bố 'MFA bắt buộc' khi **không còn một đường khả dụng nào cấp cùng quyền mà thiếu điều kiện MFA**.

## 13. Ma trận kiểm thử chống bypass

Chỉ sử dụng **tài khoản giả và hệ thống lab được cấp phép**. Kiểm tra **response của API, quyền thực tế và loại token được cấp**, không chỉ kiểm tra giao diện có hiện màn hình MFA hay không.

| Ca kiểm thử | Kết quả cần đạt |
|---|---|
| Mật khẩu đúng, MFA chưa hoàn tất, gọi API hồ sơ | Từ chối; không lộ dữ liệu, không có full access token |
| Gọi trực tiếp phiên bản API cũ bằng password-only | Không cấp token đủ quyền hoặc trả lỗi chuyển đổi như chính sách |
| Ứng dụng desktop/mobile cũ dùng flow riêng | Không thể cấp cùng quyền mà không có assurance cần thiết |
| Giao thức legacy chỉ hỗ trợ password | Không tạo phiên người dùng có quyền cao khi thiếu MFA |
| Dùng refresh token được cấp trước chính sách MFA | Không tiếp tục cấp quyền trái yêu cầu hiện hành; buộc reauth/thu hồi khi cần |
| Access token dùng sai audience hoặc scope | API tài nguyên từ chối, dù chữ ký token hợp lệ |
| Sửa claim `amr`, `acr`, `aal` từ client | Không thay đổi bằng chứng tin cậy hay quyền |
| RP nhận assertion SSO đúng chữ ký nhưng **thiếu AAL/độ mới** | Không cấp quyền nhạy cảm; yêu cầu step-up/reauth |
| Trả lời `max_age` bằng phiên IdP cũ không phù hợp | RP phát hiện qua kết quả/`auth_time`, không nhận là fresh MFA |
| Recovery qua email rồi thử dùng như MFA AAL cao | Không tự cấp phiên mức cao; thực hiện recovery theo quy trình |
| Người dùng có MFA nhưng thiếu quyền bản ghi khác | Từ chối (BOLA/authorization), không dựa vào MFA để cấp quyền |
| Tài khoản service dùng token riêng trên API cho phép máy | Chỉ scope workload được phép; không tự biến thành tài khoản người dùng |
| Nhân viên hỗ trợ cố gỡ MFA bằng session chưa đủ mức | Từ chối, yêu cầu xác thực lại và phê duyệt theo chính sách |
| Tài khoản khẩn cấp được dùng ngoài điều kiện quy định | Từ chối/cảnh báo theo thiết kế, đầy đủ audit |
| API gateway kiểm tra đúng nhưng gọi dịch vụ qua đường nội bộ cũ | Dịch vụ vẫn kiểm tra quyền/chính sách cần thiết hoặc chặn đường chưa bảo vệ |

**Bằng chứng kiểm thử:** yêu cầu/đáp ứng đã ẩn credential, loại token, session/authentication context, quyền đã được cấp hay từ chối, đường truy cập, thời điểm và phiên bản chính sách. Không ghi mật khẩu, OTP, refresh token hoặc session cookie vào báo cáo ở dạng có thể sử dụng được.

## 14. Bốn tình huống minh họa

### Tình huống A — Web có MFA, mobile cũ vẫn nhận mật khẩu

Ứng dụng web chuyển tới IdP có WebAuthn. Ứng dụng mobile đời cũ gọi endpoint trực tiếp trả access token sau khi kiểm tra username/password.

**Phân tích:** hai đường cấp token khác mức bảo đảm. **Khắc phục:** đưa mobile sang đăng nhập tương tác phù hợp qua authorization server, phát hành token đúng scope/audience chỉ sau khi MFA đạt policy; chặn hoặc giới hạn endpoint cũ, thu hồi/đánh giá token đã cấp và cung cấp kế hoạch cập nhật ứng dụng. Không giải quyết chỉ bằng thông báo 'hãy sử dụng ứng dụng mới'.

### Tình huống B — Ứng dụng được cấp refresh token trước khi bật MFA

Tổ chức bật MFA bắt buộc. Một client vẫn giữ refresh token cũ có quyền đọc dữ liệu cá nhân và dùng nó để lấy access token mới mà không có sự kiện xác thực mạnh hơn.

**Phân tích:** login mới đã chặt, nhưng **vòng đời token cũ chưa được xử lý**. **Khắc phục:** xác định nguồn và quyền token, thời hạn, revoke/reauth theo chính sách; resource server kiểm tra yêu cầu bảo đảm và quyền hiện hành, không cho refresh token cũ kéo dài quyền ngoài điều kiện.

### Tình huống C — SSO hoàn tất nhưng RP không kiểm tra MFA

RP chấp nhận mọi ID token hợp lệ từ IdP. Một luồng tại IdP được phép password-only, nhưng RP yêu cầu AAL2 cho dữ liệu nhạy cảm.

**Phân tích:** **chữ ký hợp lệ không đồng nghĩa mức xác thực đủ**. **Khắc phục:** RP xác minh authentication context theo hợp đồng, `auth_time` khi cần, yêu cầu step-up và **kiểm tra kết quả**; không coi `mfa` trong hồ sơ người dùng là bằng chứng lần đăng nhập này.

### Tình huống D — API key máy được dùng như tài khoản quản trị người

Một hệ thống có API key dành cho tác vụ đồng bộ dữ liệu. Endpoint quản trị lại chấp nhận key đó như thể người dùng sở hữu role admin, vì chỉ kiểm tra chuỗi header có hợp lệ.

**Phân tích:** nhầm **workload identity** với **human identity**. **Khắc phục:** tách loại chủ thể, scope, audience và quyền; service token chỉ chạy tác vụ máy đã được duyệt. Quản trị thay API key phải do người được xác thực mạnh thực hiện theo chính sách.

## 15. Các quyết định sai thường gặp

| Nhận định sai | Vì sao sai | Nguyên tắc đúng |
|---|---|---|
| 'MFA bắt buộc vì trang web đã bật OTP' | API và legacy có thể không dùng trang web đó | Kiểm soát tại mọi đường cấp phiên/token và tài nguyên |
| 'Đã có token thì chắc chắn người dùng đã MFA' | Token có thể từ password-only, refresh cũ hoặc workload | Kiểm tra nguồn, chủ thể, context và chính sách của token |
| 'Chặn endpoint ở UI là đã vô hiệu hóa' | Endpoint vẫn có thể được gọi trực tiếp | Tắt hoặc enforce ở server, kiểm thử các API version |
| 'Có OAuth thì mặc nhiên chống bypass' | Grant/configuration có thể cho password-only | Dùng flow hiện đại và kiểm tra IdP/RP/resource server |
| 'ROPC vẫn cần vì app cũ' | RFC 9700 đã quy định MUST NOT dùng | Chuyển sang authorization code/PKCE theo loại client |
| 'Phân quyền chỉ cần kiểm tra tại gateway' | Dịch vụ nội bộ có thể bỏ qua gateway; thiếu ngữ cảnh đối tượng | Enforce quyền tại đúng dịch vụ/tài nguyên |
| 'Claim `amr=mfa` luôn là AAL3' | Không có ánh xạ mặc định phổ quát | Thẩm định IdP, nghĩa claim, AAL/đặc tính và độ mới |
| 'Mất MFA có thể dùng email để đăng nhập tương đương' | Recovery là quy trình riêng, email không phải OOB MFA theo NIST | Dùng backup đủ mức hoặc recovery được kiểm soát |
| 'Tài khoản máy không cần MFA nên có thể dùng password người dùng' | Trộn danh tính máy và người, mở cửa hậu | Workload credential riêng với quyền tối thiểu |
| 'Bật MFA sẽ vô hiệu hóa mọi phiên cũ' | Token/session còn hạn có thể tiếp tục sử dụng | Có kế hoạch revoke, expiry, step-up và migration |

## 16. Bài tập tự đánh giá

### Bài 1 — Tìm đường MFA bypass trong sơ đồ

Một sản phẩm có: (a) web SSO + MFA, (b) mobile `/v1/login` chỉ dùng mật khẩu, (c) API dữ liệu chấp nhận token từ cả hai. Hãy xác định lỗ hổng và hai vị trí cần thực thi chính sách.

**Đáp án định hướng:** luồng mobile cấp token dưới mức yêu cầu; cần sửa/tắt đường **cấp token** và kiểm tra mức bảo đảm/authorization tại **API tài nguyên**. Chỉ sửa màn hình web không đủ.

### Bài 2 — Phân biệt user token với workload token

Một job đồng bộ dữ liệu có client credential hợp lệ, nhưng cố truy cập endpoint 'thay email khôi phục của người dùng'. Tại sao không nên cho phép chỉ vì token còn hạn?

**Đáp án:** token đại diện **workload**, không chứng minh một người dùng hiện diện hoặc đã MFA. Endpoint phải kiểm tra loại chủ thể, scope, quyền và chính sách hành động; tác vụ người dùng không được mạo danh bằng token máy.

### Bài 3 — Kiểm tra bằng chứng SSO

RP yêu cầu phiên vừa xác thực ở mức cao. IdP trả ID token hợp lệ nhưng `auth_time` cách đây nhiều giờ và `acr` không đúng yêu cầu. RP có thể cấp quyền chỉ vì token có chữ ký đúng không?

**Đáp án:** không; chữ ký xác thực nguồn phát hành, chưa chứng minh **AAL/độ mới phù hợp**. Yêu cầu step-up/reauth rồi kiểm tra context thực tế trước khi cấp quyền.

### Bài 4 — Đường reset làm mất hiệu lực MFA

Kẻ xấu có quyền vào email của nạn nhân nhưng không có khóa FIDO2. Dịch vụ cho phép reset mật khẩu qua email rồi tự xóa mọi authenticator. Hãy sửa thiết kế.

**Đáp án:** tách password reset khỏi gỡ MFA; áp dụng account recovery có kiểm soát, xác minh phù hợp IAL/AAL, thông báo độc lập, bảo vệ thay authenticator và thu hồi phiên đáng ngờ.

### Bài 5 — Rủi ro refresh token cũ

Tổ chức chuyển từ password-only sang MFA bắt buộc. Hãy liệt kê ba nhóm credential cần rà soát và phép kiểm chứng rằng đường cũ đã bị đóng.

**Gợi ý:** session cookie cũ, access/refresh token, API key và legacy login. Kiểm tra chúng không thể truy cập tài nguyên bắt buộc MFA khi thiếu bằng chứng, không còn được refresh trái chính sách và không có endpoint phát token mới từ password-only.

### Bài 6 — Chính sách cho client lỗi thời

Một đối tác chưa nâng ứng dụng và không thể chạy luồng xác thực tương tác. Họ đề xuất một tài khoản người dùng mật khẩu không MFA để duy trì tích hợp. Hãy đưa ra hướng thay thế không biến ngoại lệ thành cửa hậu.

**Đáp án:** trước hết phân loại tích hợp thực sự đại diện con người hay service-to-service. Với workload, cấp credential riêng, quyền/scope hẹp, vòng đời và audit; với ứng dụng đại diện người dùng, nâng cấp sang luồng hiện đại. Nếu phải có ngoại lệ tạm, cần đánh giá rủi ro, giới hạn quyền, phân vùng, người phê duyệt và ngày kết thúc; không tuyên bố ngoại lệ đạt mức MFA như tài khoản thường.

## 17. Checklist khi tuyên bố 'MFA bắt buộc cho hệ thống'

- [ ] Đã kiểm kê **tất cả đường đăng nhập, phát token, refresh, API cũ, mobile/desktop và SSO**, không chỉ web UI.
- [ ] Mọi endpoint bảo vệ kiểm tra credential/session đáng tin, đúng chủ thể, resource, audience, scope, thời hạn và trạng thái thu hồi.
- [ ] Ticket `MFA_PENDING` không thể gọi API riêng hoặc đổi lấy access/refresh token đủ quyền.
- [ ] Phiên người dùng có mức bảo đảm từ **sự kiện xác thực đã kiểm chứng**, không từ cờ hoặc claim tự khai của client.
- [ ] Các API/legacy login không thể cấp cùng quyền cho người dùng qua phương thức thấp hơn chính sách MFA.
- [ ] Luồng OAuth ROPC không còn được dùng; client được chuyển sang flow phù hợp và bảo vệ code/redirect/PKCE.
- [ ] RP xác minh assertion/ID token và `acr`, `amr`, `auth_time` theo ngữ nghĩa đã thống nhất; step-up phải được xác nhận bằng kết quả thực tế.
- [ ] Access token, refresh token, cookie và API key phát hành trước chính sách có kế hoạch hết hạn/thu hồi/tái xác thực.
- [ ] Workload identity được tách khỏi human identity; credential máy có quyền tối thiểu và không được mạo danh MFA của người dùng.
- [ ] Đổi MFA, recovery, account linking, 'remember device' và break-glass không tạo đường bypass không kiểm soát.
- [ ] API gateway và dịch vụ thực thi **authorization riêng**; quyền từng đối tượng không được suy từ việc đã qua MFA.
- [ ] Hành động nhạy cảm có step-up/reauth, chống replay và phê duyệt giao dịch khi cần.
- [ ] Tất cả thay đổi được thử bằng tài khoản lab, có giám sát ngoại lệ, quy trình hỗ trợ và ngày ngừng các luồng không đạt.
- [ ] Ghi audit không chứa password, OTP, session token hay secret khôi phục; thực hiện đánh giá định kỳ.

## Tài liệu tham khảo chính thức

- [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): mức bảo đảm phiên, session secret, access token và yêu cầu bảo vệ session.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): các yêu cầu AAL1/AAL2/AAL3, chống phishing và xác thực lại.
- [NIST SP 800-63C-4 — Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): vai trò IdP/RP, assertion và mức bảo đảm liên kết.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA downgrade, đường login cũ, fallback và recovery.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): thiết kế đăng nhập, reauthentication, federated account linking và bảo vệ credential.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default và quyền theo từng request/đối tượng.
- [OWASP API Security Top 10 (2023)](https://api-security.owasp.org/editions/2023/en/0x11-t10/): broken authentication, broken object-level authorization và rủi ro API cũ không được kiểm kê.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security (2025)](https://www.rfc-editor.org/rfc/rfc9700): ROPC MUST NOT, Authorization Code với PKCE và giới hạn token/resource.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID Token, issuer/audience, `acr`, `amr`, `auth_time`, `max_age` và `nonce`.
