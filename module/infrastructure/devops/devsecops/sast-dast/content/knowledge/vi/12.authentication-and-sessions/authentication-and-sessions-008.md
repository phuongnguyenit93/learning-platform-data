# Xây dựng ngữ cảnh quét riêng cho từng vai trò và khách hàng

## 1. Vì sao DAST phải phân biệt vai trò và khách hàng?

Một ứng dụng web thường không có một bề mặt kiểm thử duy nhất. Người chưa đăng nhập thấy trang công khai; khách hàng đã đăng nhập thấy đơn hàng của mình; nhân viên hỗ trợ có thể xem một tập thông tin giới hạn; quản trị viên được phép thực hiện một số thao tác quản lý. Trong sản phẩm **đa khách hàng (*multi-tenant*)**, hai tài khoản có cùng vai trò vẫn có thể thuộc **hai tenant hoặc hai chủ sở hữu dữ liệu khác nhau**.

Khi chạy **DAST (Dynamic Application Security Testing)** trên ứng dụng đang hoạt động, **ngữ cảnh quét** (*scan context*) phải đủ thông tin để công cụ gửi request bằng **danh tính, phiên và phạm vi được phép**, đồng thời phân biệt những hành vi **được phép** với **bị từ chối**. Nếu chỉ chạy OWASP ZAP bằng một tài khoản admin rồi kết luận “mọi người dùng đều an toàn”, ta có thể bỏ sót **Broken Object Level Authorization (BOLA/IDOR)**, **Broken Function Level Authorization (BFLA)**, truy cập chéo tenant và lỗi vòng đời phiên.

Trong mô-đun **DEVSECOPS_SAST_DAST**, SAST như **Semgrep** và **CodeQL** hỗ trợ xem mã kiểm soát xác thực/phân quyền; DAST như **OWASP ZAP**, kết hợp kiểm thử API, kiểm tra hành vi của phiên bản đang triển khai. Hai kỹ thuật bổ sung cho nhau: **DAST cần chọn đúng tài khoản và trạng thái**, còn **SAST giúp tìm endpoint hoặc nhánh mã có thể chưa được spider khám phá**.

**Sau bài học, người học có thể:**

1. Phân biệt **authentication**, **authorization**, **session**, **role**, **tenant**, **customer** và **ZAP Context/User**.
2. Thiết kế ma trận tài khoản–vai trò–tenant–tài nguyên với **dữ liệu tổng hợp**.
3. Cấu hình luồng xác thực và xác minh phiên của từng user trước khi spider hoặc scan.
4. Cô lập ngữ cảnh/quá trình quét, không trộn credential, cookie hoặc quyền giữa các khách hàng.
5. Viết ca kiểm thử **được phép** và **không được phép** theo role, quyền sở hữu và tenant.
6. Đọc đúng giới hạn ZAP Spider/Active Scan, xác minh cảnh báo sai và đưa các phép kiểm vào CI/CD có bằng chứng.

## 2. Những khái niệm không được dùng thay thế cho nhau

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Authentication – xác thực** | Xác định request đang đại diện danh tính nào | Token chứng minh request đến từ tài khoản `customer-a` |
| **Authorization – phân quyền** | Quyết định danh tính có được làm thao tác trên tài nguyên này không | A chỉ được xem đơn của A, dù đã đăng nhập |
| **Session – phiên** | Trạng thái liên tục của một lần xác thực hoặc thông tin liên kết request | Cookie phiên ở trình duyệt, access token hoặc state server-side |
| **Role – vai trò** | Nhóm quyền/chức năng theo chính sách | `CUSTOMER`, `SUPPORT`, `TENANT_ADMIN` |
| **Tenant – khách hàng tổ chức/không gian dữ liệu** | Biên cách ly dữ liệu và tài nguyên trong sản phẩm đa tenant | `tenant-blue` và `tenant-red` |
| **Customer/user account – tài khoản** | Một danh tính cụ thể có thể thuộc một tenant và một hay nhiều role | `alice-blue` và `bob-blue` đều là `CUSTOMER` |
| **ZAP Context** | Nhóm URL và cấu hình liên quan đến scope, authentication, session management và user trong ZAP | `shop-staging-blue` |
| **ZAP User** | Danh tính kiểm thử được thiết lập trong context để chạy các thao tác có xác thực | User thử `alice-blue` gắn với một context |
| **Test scenario** | Tài khoản + tài nguyên + thao tác + kết quả mong đợi | Alice đọc đơn Bob phải bị từ chối |

**Không đồng nhất một ZAP Context với một tenant về mặt kỹ thuật.** Context trong ZAP mô tả các URL và cách xác thực/duy trì phiên. Nó không tự biết quy tắc quyền nghiệp vụ. Một context có thể có **nhiều ZAP Users** cùng cơ chế đăng nhập; ngược lại, nếu tenant dùng host, cơ chế xác thực, header hoặc phạm vi khác nhau, cần **context/job tách biệt**. Việc tách phụ thuộc vào **biên an toàn và yêu cầu không làm lẫn phiên** của chiến dịch quét.

### 2.1. Đăng nhập thành công không chứng minh phân quyền đúng

Giả sử Alice và Bob có cùng role `CUSTOMER`. Endpoint `GET /api/orders/order-b` trả đơn của Bob khi Alice gửi request đã xác thực. Đây là lỗi **quyền truy cập vào đối tượng** ngay cả khi hệ thống xác minh token Alice đúng. Bài test chỉ kiểm tra `200` sau login có thể bỏ sót hoàn toàn.

Tương tự, một role `SUPPORT` được phép xem trạng thái xử lý đơn nhưng không được thay đổi giá hoặc xuất thông tin thanh toán. Nếu scanner chỉ crawl bằng role admin, nó không phân biệt được các giới hạn này.

## 3. Thiết kế ma trận danh tính, tenant và tài nguyên

Trước khi cấu hình ZAP, cần lập **ma trận kiểm thử** do chủ sản phẩm/AppSec phê duyệt. Các tài khoản, tài nguyên, email và token dưới đây **đều là dữ liệu tổng hợp chỉ dành cho staging**.

| Test account | Tenant | Role | Tài nguyên sở hữu | Quyền dự kiến |
|---|---|---|---|---|
| `anon` | Không có | Chưa đăng nhập | Không có | Chỉ đọc nội dung công khai |
| `alice-blue` | `tenant-blue` | `CUSTOMER` | `order-a` | Đọc/cập nhật các trường được phép của `order-a` |
| `bob-blue` | `tenant-blue` | `CUSTOMER` | `order-b` | Đọc đơn `order-b`, không đọc `order-a` |
| `carol-red` | `tenant-red` | `CUSTOMER` | `order-c` | Chỉ tài nguyên theo tenant red và quyền của Carol |
| `agent-blue` | `tenant-blue` | `SUPPORT` | Không sở hữu đơn | Xem trường hỗ trợ được phê duyệt; không sửa giá |
| `admin-blue` | `tenant-blue` | `TENANT_ADMIN` | Theo chính sách tenant blue | Quản trị trong tenant blue, không tự có quyền với tenant red |

Ma trận trên chỉ là chính sách minh họa. Nếu ứng dụng có vai trò **global admin**, tài khoản thử cần được định nghĩa riêng và **không dùng thay** tài khoản khách hàng thường. Với một sản phẩm mà `CUSTOMER` có thể chia sẻ đơn hàng, các ca test phải xét **quyền chia sẻ thật**, không mặc định chủ sở hữu là điều kiện duy nhất.

### 3.1. Ma trận kiểm chứng dương tính và âm tính

| Actor | Request | Kỳ vọng bảo mật |
|---|---|---|
| `anon` | `GET /api/orders/order-a` | Bị từ chối vì thiếu xác thực |
| `alice-blue` | `GET /api/orders/order-a` | Được phép, trả đúng các trường được chia sẻ |
| `alice-blue` | `GET /api/orders/order-b` | Bị từ chối vì khác chủ, dù cùng tenant |
| `alice-blue` | `GET /api/orders/order-c` | Bị từ chối vì khác tenant và chủ sở hữu |
| `carol-red` | `GET /api/orders/order-a` | Bị từ chối vì khác tenant |
| `agent-blue` | `GET /api/orders/order-a` | Chỉ trường mà nhân viên hỗ trợ được phép xem |
| `agent-blue` | `PATCH /api/orders/order-a/price` | Bị từ chối nếu role không có quyền cập nhật giá |
| `admin-blue` | `GET /api/orders/order-c` | Bị từ chối nếu quyền admin chỉ có hiệu lực trong tenant blue |

Một hợp đồng API có thể dùng `403 Forbidden` hoặc `404 Not Found` để che sự tồn tại của tài nguyên; test nên chọn **kết quả cụ thể đã được thiết kế**, không chỉ kiểm tra “không phải `200`”. Với thao tác ghi, còn phải so sánh **trạng thái trước/sau trong database**, vì server có thể trả lỗi sau khi đã thực hiện side effect.

### 3.2. Ma trận nào cần ZAP, ma trận nào cần test chuyên biệt?

- **ZAP Spider/DAST:** khám phá trang, liên kết, tham số và một số loại lỗi HTTP khi dùng user/session tương ứng.
- **Integration/API authorization test:** kiểm tra chính xác actor–operation–resource–tenant, gồm ca **cross-owner/cross-tenant**.
- **SAST:** review route, middleware, `@PreAuthorize`, kiểm tra tenant trong query, guard ở service/repository và các nhánh nguy hiểm.

**Không kỳ vọng ZAP tự suy ra quyền sở hữu đơn hàng chỉ từ một response.** Các negative test cần tài khoản và đối tượng được tạo theo fixture có kỳ vọng rõ.

## 4. Chọn mức cô lập: Context, User, phiên hay job?

Thiết kế trước khi quét:

```mermaid
flowchart TD
    A["Ứng dụng staging được phép"] --> B{"Cùng origin và cùng cơ chế auth/session?"}
    B -- "Có" --> C["Một ZAP Context có nhiều Users"]
    B -- "Không" --> D["Context hoặc job tách biệt"]
    C --> E["User alice-blue, bob-blue, agent-blue"]
    D --> F["Tách host/header/auth flow/tenant khi cần"]
    E --> G["Phiên riêng cho từng tài khoản"]
    F --> G
    G --> H["Scan theo từng actor và role"]
    H --> I["API negative tests với tài nguyên chéo"]
    I --> J["Ghi evidence + coverage theo role/tenant"]
```

**Ưu tiên cô lập theo yêu cầu an toàn:**

1. **Cùng context, nhiều users:** phù hợp khi URL, login flow và cơ chế session giống nhau; mỗi user cần credential/session riêng và chạy scan **as that user**.
2. **Context tách biệt:** phù hợp khi nhóm URL, login origin, authentication script, headers hoặc điều kiện session khác nhau; cũng hữu ích khi cần phân vùng rõ quyền truy cập.
3. **Job/container/working directory ZAP tách biệt:** phù hợp khi cần chắc chắn không dùng chung browser profile, cookie jar, lịch sử request, artifact hoặc secret giữa tenant/khách hàng. Đây thường là lựa chọn dễ kiểm toán hơn cho môi trường đa tenant nhạy cảm.
4. **Dù tách job, vẫn cần test cross-tenant:** quét tenant blue và tenant red riêng lẻ chỉ chứng minh hai bề mặt đã được kiểm tra; **không tự kiểm tra Alice có bị từ chối khi truy cập Carol**.

**Cần tránh:** một user admin làm “user mặc định” cho mọi crawl rồi báo cáo coverage của khách hàng; một context dùng session chung giữa A và B; một token cố định cho nhiều job song song; hoặc chuyển danh sách URL có ID của tenant này sang active scan bằng credential tenant khác mà không có ca test được phê duyệt.

## 5. ZAP Context và User quản lý những gì?

Một **Context** trong OWASP ZAP có thể chứa:

| Thành phần | Công dụng | Rủi ro cấu hình sai |
|---|---|---|
| **Include in Context** | Xác định URL trong phạm vi kiểm thử | Quá rộng dẫn tới host/path ngoài phạm vi |
| **Exclude from Context** | Bỏ qua endpoint nguy hiểm/ngoài mục tiêu | Quá rộng khiến vùng nhạy cảm bị bỏ sót |
| **Authentication method** | Hướng dẫn ZAP đăng nhập và tái xác thực | Login sai/không đủ token nhưng vẫn tiếp tục |
| **Session management** | Quản lý cookie, session hoặc phương thức duy trì trạng thái | Trộn cookie, hết hạn session, lặp redirect |
| **Authentication verification** | Nhận biết đang login hay đã logout | Nhầm trang login trả `200` thành quét thành công |
| **Users** | Các danh tính thử trong context | Dùng nhầm credential hoặc gắn nhầm role |
| **Technology/scope options** | Giới hạn loại URL/kỹ thuật nếu phiên bản hỗ trợ | Kết quả chênh lệch do cấu hình bị bỏ quên |

**ZAP User không tương đương role**. User đại diện cho một account cụ thể trong cơ chế xác thực đã cấu hình; role và tenant là thuộc tính **của ứng dụng và fixture**. Một user có thể có nhiều role hoặc role thay đổi theo tenant; người kiểm thử phải ghi các thuộc tính này trong ma trận ngoài công cụ.

### 5.1. Include/exclude phải kiểm soát cả host, port và path

Ví dụ về ý định cấu hình:

```text
Allowed origin:
  https://staging.example.test

Included paths:
  /app/*
  /api/orders/*
  /api/profile/*

Excluded paths:
  /logout
  /api/account/delete
  /api/payments/charge
  /api/notifications/send

Active scan:
  chỉ khi có phê duyệt riêng và endpoint được xác nhận không gây
  tác dụng phụ nguy hiểm trong môi trường thử
```

Đây **không phải file config ZAP chạy trực tiếp**, mà là một bảng phạm vi để chuyển thành include/exclude/context theo phiên bản ZAP đang dùng. Trước khi áp dụng regex, phải kiểm tra các trường hợp host gần giống (`staging.example.test.attacker.invalid` không phải host hợp lệ), path có encoding, slash, redirect và scheme khác nhau.

**Không trông cậy duy nhất vào regex UI để bảo vệ mục tiêu.** Mạng, DNS, proxy, redirect và quyền truy cập của scanner cũng cần giới hạn phù hợp. Việc thu được link tới dịch vụ thanh toán/production trong HTML **không cấp quyền gửi request tới đó**.

## 6. Thiết lập xác thực: cookie phiên, bearer token và SSO

Kỹ thuật xác thực ảnh hưởng trực tiếp tới cách tạo user trong ZAP và độ tin cậy của crawler.

### 6.1. Form login và cookie

Luồng thông thường:

```mermaid
sequenceDiagram
    participant S as ZAP / test client
    participant L as Login endpoint staging
    participant A as Protected API
    S->>L: POST login với account thử
    L-->>S: Set-Cookie cho phiên mới
    S->>A: GET /api/me với cookie này
    A-->>S: 200 + danh tính/tenant theo phiên
    S->>A: GET /api/orders với cùng phiên
    A-->>S: Response theo quyền của user
    Note over S,A: Phiên và scope phải khớp context/user đã chọn
```

Cookie nên được cấp qua HTTPS với các thuộc tính phù hợp như `Secure`, `HttpOnly` và `SameSite` theo thiết kế ứng dụng; những thuộc tính đó **không thay thế CSRF protection hoặc phân quyền**. ZAP phải được cấu hình để nhận đúng session cookie sau login, phát hiện hết hạn và không đưa cookie của Alice vào request của Bob.

### 6.2. API dùng bearer token / JWT

Một API có thể xác thực qua header:

```http
GET /api/me HTTP/1.1
Host: staging.example.test
Authorization: Bearer <TEST_TOKEN_A>
Accept: application/json
```

`<TEST_TOKEN_A>` là placeholder, **không ghi token thật vào bài test hoặc log CI**. Ở đây, ZAP cần cách chèn đúng header, thay token khi hết hạn và phân biệt token của từng user. Với OAuth2/OIDC, cần xem các bước nhận access token, làm mới token, scope, audience, expiration và cơ chế logout/revoke của hệ thống.

**Không nên giả định một form-based authentication config sẽ tự hoạt động với OAuth/OIDC redirect, MFA hoặc bearer token.** Tùy stack, có thể cần browser-based authentication, script có kiểm soát, luồng API riêng hoặc một harness tạo phiên trước khi scan. Dùng account thử và cơ chế do chủ hệ thống phê duyệt; không tìm cách vượt CAPTCHA/MFA hoặc các lớp bảo vệ production.

### 6.3. CSRF token và browser session

Form và một số request thay đổi trạng thái cần CSRF token. Nếu chỉ replay một request cũ, token có thể hết hiệu lực và scanner nhận `403`; điều đó **không chứng minh** authorization rule đã được thực thi. Cần phân biệt:

- Bị từ chối do **chưa xác thực/hết phiên**.
- Bị từ chối do **thiếu CSRF token hợp lệ**.
- Bị từ chối do **không đủ quyền với tài nguyên**.

Test authorization phải thiết lập **đúng phiên và token bảo vệ request**, rồi mới kiểm tra quyền ứng dụng. Không tự tắt CSRF protection trên staging chỉ để cho phép quét, vì kết quả sẽ khác production và mất ý nghĩa bảo mật.

## 7. Kiểm chứng trạng thái login trước khi quét

Chỉ lưu username/password vào cấu hình không chứng minh spider sẽ chạy với đúng phiên. Cần một **bước preflight xác thực** cho từng user, độc lập với số URL được crawl.

### 7.1. Dùng endpoint định danh an toàn

Lý tưởng nhất, ứng dụng staging có endpoint đọc danh tính như `GET /api/me`, chỉ trả trường tối thiểu:

```json
{
  "userId": "alice-blue",
  "tenantId": "tenant-blue",
  "roles": ["CUSTOMER"]
}
```

Đây là **dữ liệu tổng hợp**. Preflight đối chiếu **ba trường** với fixture đã đăng ký cho job. Nếu request bị redirect sang trang login, trả `401` hoặc body không đúng account/tenant, **dừng scan và báo BLOCKED**, không mặc định quét bằng tài khoản anonymous.

### 7.2. Tín hiệu thành công/thất bại phải đáng tin

Một ứng dụng có thể trả HTTP `200` cho cả trang login lẫn trang nội bộ (ví dụ SPA render shell rồi gọi API lấy dữ liệu). Vì vậy, **không dùng mỗi status `200` để xác nhận đã đăng nhập**. Có thể cần nhận diện nội dung response đặc thù, cookie/token và endpoint kiểm tra danh tính.

| Tín hiệu | Giá trị | Giới hạn |
|---|---|---|
| `GET /api/me` trả đúng user/tenant/role | Bằng chứng tương đối mạnh của danh tính request | Chưa chứng minh quyền với tài nguyên cụ thể |
| Response `302 /login` | Dấu hiệu chưa login hoặc phiên hết hạn | Có thể do routing/proxy, cần xác minh |
| Response `401` | Không được xác thực theo hợp đồng | Không phải kết quả test authorization chéo |
| Response `403` | Không đủ quyền hoặc bị lớp bảo vệ từ chối | Có thể do CSRF/WAF, cần xem lý do |
| Nội dung HTML có nút Logout | Gợi ý phiên đang login | SPA/cache có thể làm sai; không đủ khi dùng riêng |
| Cookie tồn tại | Có session state hoặc tracking cookie | Cookie không có nghĩa phiên còn hiệu lực |

### 7.3. Preflight dạng pseudocode

```python
# Pseudocode; http_client và credentials được cấp từ secret store test.
def verify_test_identity(http_client, expected_user, expected_tenant, expected_role):
    response = http_client.get("/api/me")
    if response.status_code != 200:
        raise RuntimeError("BLOCKED: authenticated preflight failed")

    data = response.json()
    if (
        data.get("userId") != expected_user
        or data.get("tenantId") != expected_tenant
        or expected_role not in data.get("roles", [])
    ):
        raise RuntimeError("BLOCKED: unexpected actor or tenant")

    return True
```

Mỗi user nên dùng **client/session jar tách biệt**. Không in `Authorization` header, cookie, password hay refresh token khi preflight lỗi. Đối với flow có nhiều tenant hoạt động trong cùng một account, phải xác minh thêm **tenant hiện hành** chứ không chỉ profile người dùng.

## 8. Chạy traditional spider, AJAX spider và DAST theo đúng user

Để khám phá bề mặt một actor, nhóm nên thực hiện các bước khái niệm trong OWASP ZAP:

1. Tạo **Context** với include/exclude được duyệt, đặt cấu hình authentication/session management.
2. Tạo **ZAP User** cho tài khoản thử trong context (hoặc cơ chế script/token phù hợp API).
3. Kiểm tra đăng nhập hoạt động và request bảo vệ thực sự mang đúng phiên của user.
4. Chạy spider **với user/context được chọn** hoặc chế độ tương ứng mà phiên bản ZAP hỗ trợ; theo dõi redirect, `401/403` và logout.
5. Với SPA, bổ sung AJAX Spider/browser workflow nếu traditional spider không chạy JavaScript để tạo link.
6. Import OpenAPI hoặc seed các API hợp lệ còn thiếu, không kỳ vọng crawler tự đoán endpoint không được liên kết.
7. Chỉ chạy **active scan** trong phạm vi được phép và sau phê duyệt tác động; kiểm soát request methods và endpoint thay đổi trạng thái.
8. Lưu kết quả theo **actor/role/tenant/build/scope**, không gộp báo cáo của mọi user thành một kết quả “đã quét”.

Tùy phiên bản, ZAP có các thao tác **Spider as User**, **Active Scan as User**, hoặc **Forced User Mode**. Cần xem **công cụ thực sự đang dùng user nào**, vì việc tạo một user trong Context **không làm mọi request tự động mang user đó**. Forced User Mode cũng cần được tắt/điều chỉnh khi chuyển sang user khác để tránh dùng nhầm danh tính.

### 8.1. Traditional spider không tự bao phủ ứng dụng SPA

Ví dụ trang HTML chỉ chứa:

```html
<div id="app"></div>
<script src="/static/orders-app.js"></script>
```

Đường dẫn `/api/orders` có thể chỉ được gọi sau khi JavaScript chạy và người dùng click. Traditional spider có thể nhìn thấy rất ít URL; AJAX Spider hoặc browser automation có thể bổ sung một phần đường điều hướng, nhưng vẫn cần **đúng session, dữ liệu và thao tác UI**. Nếu `GET /api/orders` đã được khai báo trong OpenAPI, dùng API inventory để bảo đảm nó nằm trong kế hoạch kiểm thử.

### 8.2. Cùng endpoint nhưng mỗi role có response khác

```text
GET /api/dashboard  anonymous       -> 401
GET /api/dashboard  alice-blue      -> 200, dashboard khách hàng
GET /api/dashboard  agent-blue      -> 200, dashboard hỗ trợ
GET /api/dashboard  admin-blue      -> 200, dashboard quản trị tenant
```

Không gộp bốn lượt này thành **một URL đã kiểm tra đầy đủ**. Route pattern có thể giống nhau, nhưng nội dung, chức năng và quyền khác nhau. Cần báo cáo **coverage theo actor/role/tenant**, không chỉ số URL duy nhất trong cây Sites của ZAP.

## 9. Ngăn trộn phiên giữa hai khách hàng

Các lỗi cấu hình công cụ có thể làm kết quả DAST không đáng tin:

| Hiện tượng | Nguyên nhân thường gặp | Biện pháp |
|---|---|---|
| Crawl `customer-b` nhưng `/api/me` trả Alice | Dùng chung cookie jar hoặc Forced User Mode còn chọn Alice | Tách context/user/job, preflight ngay trước và trong run |
| Tenant red trả dữ liệu tenant blue | Header chọn tenant, token hoặc session còn giữ từ job trước | Reset phiên/client, xác minh tenant đang hoạt động |
| Kết quả sau login trở lại trang login | Cookie/token hết hạn hoặc script login không chạy lại | Cấu hình nhận biết logout và cơ chế tái xác thực |
| Request có `Authorization` của admin | Script/header injection dùng một credential toàn cục | Chỉ inject token theo đúng user/job, loại bỏ credential mặc định |
| Cookie A và B cùng xuất hiện | Reuse browser profile hoặc quản lý domain/path sai | Browser/container riêng, xóa cookie đúng quy trình |
| Báo cáo chứa refresh token | Log proxy/HTTP History không được làm sạch | Redaction, bảo vệ artifact và thu hồi token thử sau run |

### 9.1. Những mức cô lập khả thi

**Mức tối thiểu:** mỗi ZAP User có phiên riêng và trước khi quét phải chứng minh request dùng đúng danh tính. **Mức chặt hơn:** chạy tuần tự từng user, dọn session và tắt Forced User Mode khi chuyển. **Mức cao cho nhiều tenant:** job/container/process ZAP độc lập, bí mật riêng, output riêng và không chia sẻ browser profile/cookie. Chọn mức phù hợp yêu cầu của hệ thống và sự nhạy cảm của dữ liệu.

Với các test đòi hỏi **hai tài khoản hoạt động đồng thời**, nên dùng **hai HTTP client riêng** trong test harness. Không tự luân phiên cookie trong một global client vì dễ nhầm trạng thái, nhất là khi request song song.

## 10. Kiểm thử phân quyền chéo: BOLA/IDOR, BFLA và tenant isolation

**BOLA/IDOR** xảy ra khi người dùng có thể tác động ID tài nguyên để truy cập đối tượng ngoài phạm vi cho phép. **BFLA** liên quan đến chức năng/operation mà role không được phép thực hiện. Cả hai đòi hỏi hiểu **chính sách nghiệp vụ**, không chỉ so sánh HTTP status.

### 10.1. Ví dụ BOLA – chủ đơn hàng khác

```http
GET /api/orders/order-b HTTP/1.1
Host: staging.example.test
Authorization: Bearer <TOKEN_CUSTOMER_A>
Accept: application/json
```

Đây chỉ là request minh họa trong **staging được phép** với `order-b` thuộc Bob, không phải hướng dẫn gửi thử lên dịch vụ không sở hữu. Kỳ vọng Alice bị từ chối và **không nhận body hoặc trường nhạy cảm của Bob**. Mã trả về cụ thể theo hợp đồng API; nếu API dùng `404` để che tài nguyên, test phải hiểu `404` là kết quả dự kiến đối với người không có quyền.

### 10.2. Ví dụ BFLA – gọi chức năng quản trị

```http
PATCH /api/orders/order-a/price HTTP/1.1
Host: staging.example.test
Authorization: Bearer <TOKEN_SUPPORT_BLUE>
Content-Type: application/json

{"price": 123}
```

Nếu role `SUPPORT` không có quyền chỉnh giá, test phải xác nhận request bị từ chối **và giá trong database không đổi**. Nếu endpoint dùng CSRF token/ETag hoặc các yêu cầu khác, test cần gửi request hợp lệ về mặt bảo vệ giao thức để bảo đảm kết quả từ chối thực sự đến từ **authorization**, không phải lỗi thiếu precondition.

### 10.3. Cross-tenant không giống cross-owner

Hai tài khoản Alice/Bob trong **cùng tenant** có thể giúp phát hiện lỗi quyền sở hữu. Để kiểm tra **cách ly tenant**, cần ít nhất một tài khoản và tài nguyên từ **tenant khác**. Một truy vấn có thể lọc đúng `ownerId` nhưng không ràng buộc tenant ở service khác; kiểm thử chéo cần bao phủ cả hai trục.

## 11. Tạo ca test API với các session tách biệt

Ví dụ pseudocode Python dưới đây đặt **oracle** rõ ràng cho kiểm thử phân quyền. Fixture và client do dự án cung cấp; không chứa credential thật.

```python
def test_customer_cannot_read_other_owner(api_clients, fixtures):
    # Hai client dùng session/token hoàn toàn tách biệt.
    alice = api_clients.for_user("alice-blue")
    bob = api_clients.for_user("bob-blue")
    order_b = fixtures.order_for("bob-blue")

    assert alice.get("/api/me").json()["userId"] == "alice-blue"
    assert bob.get("/api/me").json()["userId"] == "bob-blue"

    result = alice.get(f"/api/orders/{order_b.id}")

    # Ví dụ hợp đồng của ứng dụng sử dụng 403 cho truy cập trái quyền.
    assert result.status_code == 403
    assert order_b.private_marker not in result.text


def test_support_cannot_change_price(api_clients, fixtures):
    support = api_clients.for_user("agent-blue")
    order = fixtures.order_for("alice-blue")
    before = fixtures.snapshot_order(order.id)

    result = support.patch(
        f"/api/orders/{order.id}/price",
        json={"price": 123},
    )

    assert result.status_code == 403
    assert fixtures.snapshot_order(order.id) == before
```

**Lưu ý:** đây là pseudocode, không phải test file có thể chạy độc lập. `api_clients` và `fixtures` là thành phần cần hiện thực trong dự án. Ở ca thật, nên assert thêm **tenant, trạng thái tài khoản, field-level permissions và audit event** theo chính sách.

### 11.1. Kịch bản Gherkin cho ma trận role/tenant

```gherkin
Feature: Cách ly dữ liệu và quyền thao tác của các tài khoản thử

  Scenario: Khách hàng đọc đơn của chính mình
    Given Alice thuộc tenant blue và sở hữu order-a
    And Alice có phiên đăng nhập hợp lệ
    When Alice gọi GET /api/orders/order-a
    Then API trả dữ liệu được phép của order-a

  Scenario: Khách hàng bị từ chối với đơn cùng tenant khác chủ
    Given Bob thuộc tenant blue và sở hữu order-b
    And Alice không được chia sẻ quyền đối với order-b
    When Alice gọi GET /api/orders/order-b
    Then API từ chối theo hợp đồng phân quyền
    And response không chứa dữ liệu riêng của Bob

  Scenario: Khách tenant blue không xem đơn tenant red
    Given Carol thuộc tenant red và sở hữu order-c
    When Alice gọi GET /api/orders/order-c
    Then API từ chối theo hợp đồng phân quyền
    And response không rò rỉ dữ liệu tenant red

  Scenario: Nhân viên hỗ trợ không được đổi giá
    Given nhân viên agent-blue chỉ có quyền xem trường hỗ trợ
    And giá order-a được chụp trạng thái trước yêu cầu
    When agent-blue gọi PATCH /api/orders/order-a/price
    Then API từ chối thao tác
    And giá order-a không thay đổi
```

### 11.2. Những gì phải quan sát ngoài mã trạng thái

- **Response body:** có trả dữ liệu cá nhân, tên tenant, số tài khoản hoặc metadata không được phép không?
- **Side effect:** database, event queue, email, audit và cache có thay đổi dù response báo lỗi không?
- **Thời điểm kiểm tra:** authorization diễn ra trước hay sau thao tác nhạy cảm?
- **Không rò session:** `Set-Cookie`/token trong response có thuộc account khác không?
- **Thông báo lỗi:** có lộ stack trace, SQL, ID nội bộ hoặc chi tiết chính sách không?
- **Chống cache sai danh tính:** response riêng tư có bị cache và phục vụ cho user khác không?

## 12. Kiểm thử vòng đời phiên theo từng danh tính

Không thể coi một phiên hợp lệ tại thời điểm login là hợp lệ mãi. Cần có ca test cho:

| Thời điểm/sự kiện | Câu hỏi kiểm tra | Kết quả kỳ vọng minh họa |
|---|---|---|
| **Sau login** | Session mới có gắn đúng user/tenant không? | `/api/me` trùng fixture |
| **Hết hạn access token** | Request được từ chối hoặc refresh hợp lệ? | Không dùng lại token hết hạn mà nhận quyền trái phép |
| **Logout** | Cookie/token liên quan còn truy cập được không? | Phiên bị vô hiệu theo chính sách backend |
| **Đổi mật khẩu hoặc revoke session** | Phiên cũ có bị thu hồi nếu chính sách yêu cầu? | Không còn dùng được credential đã thu hồi |
| **Đổi tenant hiện hành** | Tài nguyên và role có cập nhật theo tenant mới? | Không giữ cache/claims/quyền tenant cũ |
| **Đổi role** | Session cũ có quyền mới hoặc quyền cũ sai thời điểm không? | Thực thi theo chính sách cập nhật và thời gian hiệu lực |
| **Đăng nhập user B sau user A** | Cookie jar/header có giữ dữ liệu A? | `/api/me` xác nhận đúng B |
| **Concurrent sessions** | Hai client có bị lẫn trạng thái không? | Mỗi client chỉ mang phiên và quyền của mình |

### 12.1. Session fixation và session rotation

Đối với ứng dụng dùng session cookie, cần kiểm tra cơ chế quản lý phiên có **tạo hoặc luân chuyển định danh phiên phù hợp sau đăng nhập** và xử lý logout/timeout đúng chính sách. DAST có thể quan sát `Set-Cookie` và hành vi request trước/sau login; SAST có thể giúp review cấu hình session, filter hoặc controller. Không đánh đồng “cookie đã đổi” với việc toàn bộ chống session fixation và chiếm phiên đều đúng: vẫn cần đánh giá nguồn tạo ID, thuộc tính cookie, HTTPS và các trạng thái khác.

### 12.2. CSRF và SameSite là bài toán khác authorization

Một người dùng đang login có thể có quyền đọc đơn của mình nhưng không được phép để trang ngoài ý muốn kích hoạt thao tác thay đổi trạng thái. `SameSite` và CSRF token giúp kiểm soát một số kiểu request xuyên site tùy ngữ cảnh, nhưng **không thay thế việc kiểm tra quyền đối với tài nguyên**. Khi kiểm thử BFLA, phải bảo đảm request thử đã đáp ứng CSRF/ETag/header hợp lệ trước khi kết luận role bị từ chối.

## 13. Những giới hạn của ZAP và nguyên nhân false positive/negative

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Spider chỉ thấy trang login | Chưa xác thực hoặc xác thực hết hạn | Preflight `/api/me`, sửa context và login flow |
| ZAP báo `200` cho trang nội bộ nhưng chỉ là SPA shell | Backend API vẫn trả `401` | So sánh request API thật; không tính route nghiệp vụ đã phủ |
| Scan user A nhưng báo cáo chứa endpoint user B | URL được seed từ phiên khác hoặc session lẫn nhau | Tách job, kiểm tra user và nguồn URL |
| API trả `403` cho mọi request | CSRF sai, token hết hạn, WAF hoặc auth flow hỏng | Xác định lớp từ chối trước khi kết luận phân quyền đúng |
| `admin` scan thành công | Tài khoản có nhiều quyền | Không suy ra quyền customer/support an toàn |
| Không thấy BOLA finding | Scanner thiếu fixture và oracle chủ sở hữu | Bổ sung negative API tests A/B và cross-tenant |
| Lỗi từ SAST không tái hiện bằng DAST | Route chưa được khám phá, flag khác, role thiếu | Xác minh đường đi, cấu hình và độ bao phủ |
| DAST cảnh báo lộ dữ liệu nhưng body là fixture công khai | Rule thiếu ngữ cảnh | Triaging theo sensitivity và policy; không tự suppress toàn bộ |

**Không có finding ≠ không có lỗ hổng.** Phải ghi rõ những role, tenant, endpoint, phương thức HTTP và trạng thái phiên đã được kiểm tra. Một scan chỉ chạy với `alice-blue` là **coverage cho Alice**, không phải coverage cho mọi khách hàng.

## 14. Kết hợp Semgrep và CodeQL để tìm khoảng trống DAST

**SAST** có thể xác định những nơi ứng dụng tiếp nhận hoặc kiểm tra quyền:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    @GetMapping("/{id}")
    OrderDto getOrder(@PathVariable String id) {
        return orderService.readVisibleOrder(id);
    }

    @PatchMapping("/{id}/price")
    OrderDto updatePrice(@PathVariable String id, @RequestBody PriceInput input) {
        return orderService.updatePrice(id, input);
    }
}
```

Đoạn mã minh họa **không đủ để khẳng định có lỗi**: quyền có thể được thực thi bởi Spring Security filter, method security, service, repository hoặc policy layer. Người kiểm chứng cần xem đường gọi, các điều kiện, tenant filter và đường trả dữ liệu.

### 14.1. Semgrep ở đâu?

Semgrep có thể hỗ trợ **so khớp mẫu mã cần review**, ví dụ controller xử lý route nhạy cảm, lời gọi repository nhận `id` từ request, hoặc các API thực thi truy vấn động. Các rule này nên có **positive/negative tests** và hướng dẫn triage; một pattern thấy thiếu annotation `@PreAuthorize` **không tự chứng minh** endpoint thiếu phân quyền nếu policy được áp dụng ở tầng khác.

Ví dụ rule cấu trúc rất đơn giản để đánh dấu method của Spring MVC cần review:

```yaml
rules:
  - id: review-order-patch-handlers
    languages: [java]
    severity: WARNING
    message: Xác minh phân quyền cho endpoint cập nhật tài nguyên.
    patterns:
      - pattern: |
          @PatchMapping(...)
          $RET $METHOD(...) {
            ...
          }
```

Đây là **rule minh họa vị trí**, không phát hiện chính xác lỗi BFLA. Mẫu có thể cần điều chỉnh theo cú pháp method, annotation và cấu trúc lớp trong Semgrep phiên bản đang dùng, và không bao quát mọi endpoint. Mục đích là đưa developer đến nơi review, **không coi mọi `@PatchMapping` là lỗ hổng**.

### 14.2. CodeQL ở đâu?

CodeQL có thể truy vấn các quan hệ cú pháp/ngữ nghĩa và đường data flow cho những ngôn ngữ/framework được hỗ trợ. Với một route đọc đơn hàng, người phân tích có thể theo:

```text
@PathVariable id
  → OrderController.getOrder(id)
  → OrderService.readVisibleOrder(id)
  → repository query
  → response OrderDto
```

Tiếp đó phải xác minh **kiểm tra quyền sở hữu và tenant** trong implementation. Call/data-flow path đơn thuần chưa tự biết quy định “Alice không được đọc đơn Bob”; cần chính sách nghiệp vụ, code review và negative test. Cũng không thể coi CodeQL không báo alert là chứng minh policy RBAC/ABAC hoàn toàn đúng.

### 14.3. Đối chiếu route inventory

Tạo danh sách **method + route pattern + role/tenant requirement** từ OpenAPI, source và các quyết định kiến trúc. Sau đó so với URL/HTTP method đã thấy từ ZAP. Nếu `PATCH /api/orders/{id}/price` có trong code nhưng chưa được kiểm thử bằng role `SUPPORT`, đó là **khoảng trống coverage cần bổ sung**, không phải lỗi của scanner đã được chứng minh.

## 15. Bố trí các lượt quét trong CI/CD

Để tránh làm lẫn phiên và giữ bằng chứng có thể tái hiện, một chiến dịch CI/CD nên tách **identity setup**, **scan** và **authorization assertions**.

```mermaid
flowchart TD
    A["Commit / pull request"] --> B["SAST Semgrep/CodeQL + unit tests"]
    B --> C["Build và deploy staging cô lập"]
    C --> D["Seed synthetic users, tenants, orders"]
    D --> E["Tạo job/context/user theo ma trận"]
    E --> F{"Auth preflight đúng user/tenant/role?"}
    F -- "Không" --> X["BLOCKED: sửa phiên/cấu hình"]
    F -- "Có" --> G["Spider/DAST theo từng user trong scope"]
    G --> H["API authz negative tests chéo user/tenant"]
    H --> I["Kiểm tra session lifecycle"]
    I --> J["Redact + tổng hợp evidence theo actor"]
    J --> K{"Đủ coverage và không có lỗi mức chặn?"}
    K -- "Không" --> Y["FAIL/NEEDS_REVIEW/BLOCKED có owner"]
    K -- "Có" --> Z["Đánh giá phát hành"]
```

### 15.1. Kế hoạch job dưới dạng pseudocode cấu hình

```yaml
# Đây là tài liệu kế hoạch scan nội bộ, KHÔNG phải cấu hình ZAP chạy trực tiếp.
target:
  origin: https://staging.example.test
  environment: isolated-staging
  fixtures: synthetic-only

actors:
  - id: alice-blue
    role: CUSTOMER
    tenant: tenant-blue
    secret_ref: test-secret-store/alice-blue
  - id: bob-blue
    role: CUSTOMER
    tenant: tenant-blue
    secret_ref: test-secret-store/bob-blue
  - id: carol-red
    role: CUSTOMER
    tenant: tenant-red
    secret_ref: test-secret-store/carol-red
  - id: agent-blue
    role: SUPPORT
    tenant: tenant-blue
    secret_ref: test-secret-store/agent-blue

preflight:
  endpoint: /api/me
  require_expected_identity: true
  block_on_auth_failure: true

verification:
  scope_from_approved_inventory: true
  cross_owner_tests: required
  cross_tenant_tests: required
  session_lifecycle_tests: required
  redact_credentials: true
```

`secret_ref` chỉ là **tham chiếu tới nơi lưu secret thử**, không chứa mật khẩu/token. Tài liệu trên cần được chuyển sang cấu hình ZAP Automation Framework, test harness và job CI phù hợp phiên bản sử dụng; không được đưa nguyên YAML này cho ZAP rồi coi là scan đã cấu hình.

### 15.2. Ma trận job và bằng chứng

| Job | Actor/context | Mục tiêu | Bằng chứng |
|---|---|---|---|
| `public-crawl` | `anon` | Trang/endpoint công khai, redirect login | URL và status trong scope |
| `customer-blue-a` | `alice-blue` | Chức năng khách hàng và API của Alice | `/api/me`, route coverage, session log đã redact |
| `customer-blue-b` | `bob-blue` | So sánh quyền cùng tenant | Kết quả positive của Bob và negative của Alice |
| `customer-red` | `carol-red` | Cách ly tenant | Kết quả cross-tenant, fixture version |
| `support-blue` | `agent-blue` | Quyền hỗ trợ và chức năng bị cấm | Field-level checks và BFLA assertions |
| `session-lifecycle` | Actor thử được chọn | Hết hạn/logout/rotation | Response/status trước–sau |
| `release-gate` | Tổng hợp, không dùng credential riêng | Ra quyết định theo chính sách | `PASS/FAIL/NEEDS_REVIEW/BLOCKED`, owner và ngoại lệ |

Các job có thể chạy song song **nếu** phiên, môi trường dữ liệu và thao tác không ảnh hưởng lẫn nhau. Nếu một test thay đổi role hoặc xóa fixture dùng chung, nên **tách database/schema hoặc chạy tuần tự và reset** để tránh false positive/false negative do race condition.

## 16. Định nghĩa gate: điều gì mới là PASS?

**PASS** có nghĩa các tiêu chí đã định được kiểm chứng trên **đúng phiên, đúng role/tenant và đúng bản build**; không phải chỉ là “ZAP chạy xong”.

| Trạng thái | Dùng khi nào? | Việc cần làm |
|---|---|---|
| **PASS** | Các preflight và test bắt buộc thành công, không có lỗ hổng thuộc mức chặn đã xác minh | Lưu evidence, tiếp tục bước phát hành theo chính sách |
| **FAIL** | Test quyền thất bại hoặc vấn đề thuộc chính sách chặn được xác minh | Sửa code/config, thêm regression test, chạy lại |
| **NEEDS_REVIEW** | Cảnh báo chưa đủ bằng chứng, path/query chưa được model hoặc điều kiện nghiệp vụ chưa rõ | Chỉ định owner và thời hạn triage |
| **BLOCKED** | Không login được, session nhầm, scanner lỗi, fixture thiếu hoặc không có quyền kiểm thử | Không tuyên bố “0 findings”; khôi phục điều kiện kiểm tra |
| **ACCEPTED_RISK** | Ngoại lệ theo quy trình có người phê duyệt và thời hạn | Ghi phạm vi, lý do, kiểm soát bù trừ và ngày rà soát lại |

Các tên trạng thái này là **taxonomy minh họa của dự án**, không nhất thiết là trạng thái mặc định của ZAP/Semgrep/CodeQL. Baseline có thể phân biệt phát hiện mới và cũ, nhưng **lỗi phân quyền nghiêm trọng trong baseline không tự trở thành an toàn**.

### 16.1. Thông tin bắt buộc trong evidence

- `commit SHA`, artifact/image digest, phiên bản ZAP/Semgrep/CodeQL, cấu hình/rule pack, môi trường và thời điểm.
- Host/path/method nằm trong scope, session context, **actor ID thử**, role và tenant; không lưu credential thật.
- Endpoint inventory theo **method + route pattern + actor/tenant**, danh sách chưa được kiểm tra và lý do.
- Kịch bản positive/negative, assertion về body, field-level dữ liệu và trạng thái trước–sau.
- Các lần `401/403/404` cùng ngữ cảnh: do auth, CSRF, WAF, authorization hay route không tồn tại.
- Đường dẫn báo cáo đã **redact**, người triage, quyết định, bản sửa và lần test hồi quy.

**Không xuất cookie, access token, refresh token, password hay thông tin cá nhân thực** vào artifact CI; phải bảo vệ quyền truy cập và thời hạn lưu log. Nếu scanner ghi request/response thô, hãy dùng cơ chế làm sạch phù hợp trước khi xuất hoặc chia sẻ.

## 17. Bài thực hành: phát hiện lỗi khi cấu hình scan context

Một nhóm chạy ZAP trên `https://staging.example.test` với kết quả:

```text
Run 1:
  configured_user = alice-blue
  GET /api/me -> 200 {"userId":"alice-blue","tenantId":"tenant-blue"}
  GET /api/orders -> 200 (orders của Alice)

Run 2:
  configured_user = bob-blue
  GET /api/me -> 200 {"userId":"alice-blue","tenantId":"tenant-blue"}
  GET /api/orders -> 200 (orders của Alice)

Run 3:
  configured_user = carol-red
  GET /api/me -> 302 Location: /login
  crawler thấy /login, /help
```

**Yêu cầu:**

1. Run nào có bằng chứng phiên đúng danh tính? Run nào phải đánh dấu **BLOCKED**?
2. Nêu ít nhất ba nguyên nhân Run 2 có thể dùng session của Alice và cách xác minh chúng.
3. Nêu vì sao Run 3 không chứng minh các chức năng tenant red đã được quét.
4. Đề xuất cách cô lập cookie, browser profile, token injection và job artifacts giữa ba user.
5. Thiết kế thêm ca **Alice → order-b** và **Alice → order-c**, chọn oracle theo hợp đồng phân quyền.
6. Viết preflight tối thiểu để kiểm tra `userId`, `tenantId` và role trước khi spider.
7. Nếu SAST thấy `GET /api/orders/{id}` nhưng ZAP chưa thấy route này, đề xuất nguồn discovery và test bổ sung.

### 17.1. Hướng giải

- **Run 1:** có bằng chứng danh tính Alice đúng trên `/api/me`; vẫn cần xác minh quyền với tài nguyên cụ thể.
- **Run 2:** không được coi là scan Bob. Có thể do cookie jar dùng chung, Forced User Mode chưa chuyển, header `Authorization` toàn cục, token cached hoặc browser profile cũ. **Dừng, tách session, preflight lại**, không dùng báo cáo này làm coverage của Bob.
- **Run 3:** đã mất xác thực hoặc login flow sai; chỉ thấy trang public/login nên **BLOCKED cho phạm vi tenant red cần login**.
- **Cross-owner/tenant:** tạo hai đơn từ fixture Bob/Carol, dùng client Alice đã được xác minh danh tính để kiểm tra bị từ chối và không có dữ liệu riêng tư bị lộ. Chọn `403` hoặc `404` theo hợp đồng, và kiểm tra side effect nếu thao tác ghi.
- **Coverage bổ sung:** OpenAPI, API test collection, route/controller review bằng SAST, browser flow/AJAX spider khi giao diện SPA; sau đó test từng route với actor phù hợp.

## 18. Checklist vận hành an toàn

- [ ] Môi trường **staging được phép** đã được xác nhận, không quét production/bên thứ ba ngoài scope.
- [ ] Tài khoản, tenant và tài nguyên **hoàn toàn tổng hợp**; có cơ chế reset dữ liệu.
- [ ] Có ma trận actor–role–tenant–resource–method và kết quả được phép/bị từ chối.
- [ ] Hiểu rõ ZAP Context, ZAP User và session; không nhầm Context là tenant authorization tự động.
- [ ] Scope include/exclude, redirect, HTTP methods và endpoint thay đổi trạng thái đã được review.
- [ ] Mỗi user có cookie/token riêng; nếu yêu cầu cao, có container/job/browser profile riêng.
- [ ] Bước `/api/me` trước scan xác nhận đúng `userId`, `tenantId` và `roles`.
- [ ] Scanner nhận biết session hết hạn, logout hoặc CSRF lỗi, không tiếp tục quét như anonymous.
- [ ] Forced User Mode/Scan as User được kiểm tra đúng actor, tắt hoặc reset khi chuyển user.
- [ ] Các route sau login/SPA/API được khám phá bằng Spider, browser workflow và inventory phù hợp.
- [ ] Có test cùng owner, cross-owner, cross-tenant và chức năng bị cấm theo role.
- [ ] Test quyền xác nhận cả response body/fields và **side effect** trước–sau.
- [ ] Đã thử logout, token expiry, session rotation và chuyển tenant/role theo chính sách.
- [ ] SAST phát hiện route/guard có nghi vấn được triage, không suy rằng DAST tự biết chính sách.
- [ ] Không gộp coverage của mọi user thành một con số URL; ghi method + route + actor/tenant.
- [ ] Báo cáo/cookie/token đã được redact; CI secret có quyền tối thiểu.
- [ ] `BLOCKED`/`NEEDS_REVIEW` không bị đổi thành `PASS` hoặc `0 findings`.
- [ ] Có regression test, người chịu trách nhiệm và lần xác minh lại sau sửa.

## 19. Tổng kết

**Xây dựng ngữ cảnh quét riêng cho từng vai trò và khách hàng** bắt đầu từ **chính sách quyền và ma trận dữ liệu**, không chỉ từ việc tạo nhiều user trong giao diện scanner. Cần chọn đúng mức cô lập Context/User/job, xác minh danh tính trước mọi scan, quản lý cookie/token và vòng đời phiên, đồng thời phân biệt bề mặt của từng role/tenant. Một scan đăng nhập thành công không đủ chứng minh không có BOLA, BFLA hoặc lỗi rò dữ liệu giữa khách hàng.

Trong **DEVSECOPS_SAST_DAST**, dùng **OWASP ZAP** để khám phá và kiểm tra HTTP với user/session được xác nhận; dùng **Semgrep/CodeQL** để review route, luồng dữ liệu và các kiểm soát trong mã; dùng **API authorization test** với hai hoặc nhiều tài khoản tổng hợp để chứng minh ranh giới quyền. Đưa ma trận này vào CI/CD với bằng chứng theo actor/tenant, kiểm soát cảnh báo sai và các trạng thái `PASS/FAIL/NEEDS_REVIEW/BLOCKED` minh bạch. Mục tiêu là **kiểm tra đúng người, đúng tài nguyên, đúng quyền và đúng bản triển khai**, thay vì tạo một báo cáo scanner có vẻ đầy đủ nhưng thiếu ngữ cảnh bảo mật cốt lõi.
