# Tạo tài khoản kiểm thử theo vai trò và theo từng khách hàng

Trong ứng dụng đa khách hàng (*multi-tenant*), cùng một API có thể cho phép người dùng của khách hàng A đọc đơn hàng A, nhưng phải từ chối khi họ yêu cầu đơn hàng của khách hàng B. Một tài khoản quản trị kiểm thử được mọi chức năng **không đủ** để phát hiện lỗi phân quyền: muốn kiểm chứng ranh giới truy cập, nhóm cần nhiều **danh tính thử nghiệm có quyền và phạm vi dữ liệu khác nhau**.

Bài thuộc chương **Môi trường an toàn** của module **DEVSECOPS_SAST_DAST**. Mục tiêu là thiết kế và cấp tài khoản kiểm thử an toàn, tạo dữ liệu đối chứng cho từng tenant, xây ma trận positive/negative test, xác minh hành vi bằng DAST và API test, đối chiếu cảnh báo từ SAST (Semgrep, CodeQL), xử lý cảnh báo sai và đưa các ca vào CI/CD có khả năng tái lập.

## 1. Làm rõ vai trò, tenant và quyền trên đối tượng

- **Tài khoản kiểm thử (test identity):** danh tính dành riêng cho thử nghiệm, có chủ sở hữu, mục đích, thời hạn và thông tin xác thực được quản lý. Không dùng tài khoản khách hàng thật.
- **Vai trò (role):** nhóm quyền theo chức năng, ví dụ `viewer` đọc dữ liệu, `editor` sửa đơn, `tenant-admin` quản lý thành viên tổ chức. Đây là nền tảng của RBAC (*Role-Based Access Control*).
- **Tenant (khách hàng):** ranh giới dữ liệu, cấu hình và quản trị của một khách hàng trên nền tảng dùng chung; ví dụ `tenant-alpha` và `tenant-beta`.
- **Membership:** mối quan hệ “người dùng thuộc tenant nào” kèm quyền trong tenant đó. Một người có thể là `viewer` ở Alpha nhưng là `editor` ở Beta.
- **Object-level authorization:** ngoài kiểm tra role, server còn kiểm tra người gọi có quyền trên **từng đối tượng cụ thể** hay không, ví dụ đơn hàng, hồ sơ hay tài liệu.

RBAC thường chưa đủ cho mọi chính sách. Có hệ thống kết hợp thuộc tính (*ABAC*), quyền theo quan hệ (*ReBAC*), quyền sở hữu và điều kiện nghiệp vụ. Khi ấy, tài khoản thử nghiệm cần có dữ liệu giúp xác minh các điều kiện này.

### 1.1. Ba nhóm lỗi cần phân biệt

| Nhóm | Ranh giới | Ví dụ ca kiểm thử |
|---|---|---|
| **Phân quyền dọc (vertical)** | Giữa vai trò ít quyền và nhiều quyền | `viewer` gọi API xóa đơn hoặc quản lý thành viên |
| **Phân quyền ngang (horizontal)** | Giữa hai người cùng vai trò hoặc cùng tenant | Viewer A1 đọc hồ sơ riêng của viewer A2 dù chính sách chỉ cho chủ sở hữu |
| **Cách ly tenant (cross-tenant)** | Giữa hai khách hàng độc lập | Admin Alpha yêu cầu sửa thành viên Beta |

**Phân biệt “user A” với “tenant A”.** Khi chính sách chủ ý chia sẻ tài nguyên giữa tenant, quyền hợp lệ phải được mô tả trước. Không mặc định mọi truy cập chéo tenant là lỗi, cũng không dùng ID khó đoán để thay thế kiểm tra quyền.

## 2. Xác định phạm vi kiểm thử trước khi cấp tài khoản

Một bộ tài khoản phải phản ánh ứng dụng và dữ liệu thực tế trong **môi trường được phép**. Trước khi provision, ghi rõ:

| Thông tin | Nội dung cần có | Vì sao cần |
|---|---|---|
| Môi trường | URL staging/preview, namespace, build, hệ thống kết nối | Tránh chạm production, tái hiện kết quả |
| IdP/SSO | Realm, directory, ứng dụng đăng nhập, cơ chế MFA/test login | Biết nơi tạo account và nhận token hợp lệ |
| Tenant | Danh sách tổ chức giả, quan hệ chia sẻ hoặc tổ chức cha/con | Thiết kế phép thử cách ly dữ liệu |
| Quyền | Role, action, resource, điều kiện sở hữu và các ngoại lệ | Có tiêu chí expected chính xác |
| Điểm vào | UI, REST/GraphQL, upload, download, webhook, API quản trị | Tránh chỉ kiểm thử trang đăng nhập |
| Dữ liệu | Đơn, hồ sơ, báo cáo, ID/owner/tenant, trạng thái ban đầu | Có dữ liệu đối chứng và kiểm tra side effect |
| Giới hạn | Endpoint cấm thử, giới hạn tốc độ, tác vụ gửi mail/thanh toán | Giữ scan trong phạm vi cho phép |
| Vòng đời | Người phụ trách, thời hạn account, cleanup và thu hồi token | Tránh để lại danh tính test dư thừa |

**Staging không mặc nhiên cô lập.** Một ứng dụng staging vẫn có thể dùng chung IdP, storage, queue, SMTP, webhook hoặc cổng thanh toán với production. Phải xác minh các tích hợp này dùng sandbox/mock trước khi tạo user và chạy DAST chủ động.

## 3. Thiết kế bộ tài khoản cho hai khách hàng

Giả định hệ thống quản lý đơn hàng dùng hai tenant giả:

- **Alpha:** `tenant-alpha`, đơn hàng `ord-a-101` và `ord-a-102`.
- **Beta:** `tenant-beta`, đơn hàng `ord-b-201` và `ord-b-202`.
- Role trong tenant: `viewer`, `editor`, `tenant-admin`.
- Hồ sơ riêng theo owner; mặc định không chia sẻ cross-tenant.
- Có người dùng đồng thời thuộc Alpha và Beta để thử chuyển tenant.

### 3.1. Ma trận tài khoản đại diện

| Tài khoản test | Membership / role | Mục đích chính |
|---|---|---|
| `qa-alpha-viewer@example.test` | Alpha: viewer | Kiểm tra chỉ đọc, quyền hạn thấp |
| `qa-alpha-viewer2@example.test` | Alpha: viewer | Kiểm tra quyền sở hữu giữa hai user cùng tenant |
| `qa-alpha-editor@example.test` | Alpha: editor | Ca dương cho sửa đơn, ca âm cho quản trị |
| `qa-alpha-admin@example.test` | Alpha: tenant-admin | Quản lý Alpha, không được quản lý Beta |
| `qa-beta-viewer@example.test` | Beta: viewer | Đối chứng quyền truy cập dữ liệu Beta |
| `qa-beta-admin@example.test` | Beta: tenant-admin | Đối chứng quản lý Beta, từ chối thao tác với Alpha |
| `qa-multi-member@example.test` | Alpha: viewer; Beta: editor | Phát hiện dùng nhầm quyền từ tenant này sang tenant khác |
| `qa-no-membership@example.test` | Không thuộc Alpha/Beta | Phát hiện truy cập chỉ dựa vào trạng thái đã đăng nhập |

Địa chỉ miền `example.test` chỉ dùng để minh họa. Nếu ứng dụng cần gửi email thực để kích hoạt user, dùng **hộp thư thử nghiệm do tổ chức kiểm soát**, không gửi lời mời tới khách hàng thật. Một tài khoản `platform-admin` (quản trị toàn nền tảng) nên được tách riêng; không dùng làm tài khoản mặc định của scanner vì quá nhiều quyền sẽ che khuất các lỗi phân quyền.

### 3.2. Ma trận hành động mong đợi

Giả sử viewer đọc được các đơn chung trong tenant, editor sửa được, tenant-admin còn quản lý thành viên. Các ô “Từ chối” là kết quả chính sách cần kiểm chứng trên server:

| Hành động | Alpha viewer | Alpha editor | Alpha admin | Beta viewer |
|---|---|---|---|---|
| `GET /api/orders/ord-a-101` | Cho phép | Cho phép | Cho phép | Từ chối |
| `PATCH /api/orders/ord-a-101` | Từ chối | Cho phép | Cho phép | Từ chối |
| `GET /api/orders/ord-b-201` | Từ chối | Từ chối | Từ chối | Cho phép |
| Thêm thành viên Alpha | Từ chối | Từ chối | Cho phép | Từ chối |
| Thêm thành viên Beta | Từ chối | Từ chối | Từ chối | Từ chối |

Vai trò Beta admin mới được cấp quyền quản lý thành viên Beta; bảng trên chưa hiển thị cột đó. Nếu sản phẩm cho phép editor xóa đơn hoặc dùng role khác, **điều chỉnh kỳ vọng theo chính sách đã phê duyệt trước khi chạy test**, không điều chỉnh để hợp thức hóa hành vi lỗi.

## 4. Tạo tenant, tài khoản và dữ liệu đối chứng

### Bước 1 — Chuẩn bị staging và cô lập hệ thống phụ trợ

Chọn một staging/preview environment có database giả và cấu hình mạng giới hạn. Kiểm tra trước rằng email/SMS, webhook, payment, object storage và bộ lập lịch tác vụ không đi vào hệ thống sản xuất. Xác định endpoint nào cho phép quét chủ động, thời gian chạy, giới hạn tốc độ và thao tác phải reset.

### Bước 2 — Provision tenant bằng API hoặc giao diện quản trị hợp lệ

Tạo `tenant-alpha` và `tenant-beta` bằng đường provisioning chuẩn của hệ thống. Ưu tiên API/admin UI hoặc công cụ seed đã được cấp phép thay vì chèn trực tiếp vào bảng user/database, vì cách chèn trực tiếp có thể bỏ qua sự kiện đồng bộ tới IdP, policy engine và cache quyền.

Chuẩn bị bộ dữ liệu có dấu vết tenant rõ ràng:

| Tenant | Resource ID | Owner | Dữ liệu giả dùng đối chứng |
|---|---|---|---|
| Alpha | `ord-a-101` | `qa-alpha-viewer` | `ALPHA-ORDER-01` |
| Alpha | `ord-a-102` | `qa-alpha-viewer2` | `ALPHA-PRIVATE-02` |
| Beta | `ord-b-201` | `qa-beta-viewer` | `BETA-ORDER-01` |
| Beta | `ord-b-202` | `qa-beta-admin` | `BETA-ADMIN-02` |

Nếu hệ thống tạo UUID tự động, lưu mapping từ tên fixture sang ID được trả về; không dựa vào việc đoán ID. Khi đánh giá API, cần biết **ID một tài nguyên do team test sở hữu ở tenant khác** để thử truy cập có kiểm soát.

### Bước 3 — Gắn membership và role

Sử dụng API provisioning của IdP/ứng dụng và cấp quyền tối thiểu theo ma trận. Một manifest khái niệm có thể dùng để mô tả dữ liệu đầu vào:

```yaml
# Manifest minh họa, không phải cấu hình chuẩn của một IdP.
environment: staging
tenants:
  - id: tenant-alpha
    name: Alpha Test Company
  - id: tenant-beta
    name: Beta Test Company

testUsers:
  - username: qa-alpha-viewer
    email: qa-alpha-viewer@example.test
    memberships:
      - tenantId: tenant-alpha
        roles: [viewer]
    credentialRef: secret://staging/qa-alpha-viewer

  - username: qa-beta-admin
    email: qa-beta-admin@example.test
    memberships:
      - tenantId: tenant-beta
        roles: [tenant-admin]
    credentialRef: secret://staging/qa-beta-admin

  - username: qa-multi-member
    memberships:
      - tenantId: tenant-alpha
        roles: [viewer]
      - tenantId: tenant-beta
        roles: [editor]
    credentialRef: secret://staging/qa-multi-member
```

**`credentialRef` chỉ là tên tham chiếu minh họa**, không phải thông tin xác thực sử dụng được. Chuyển manifest sang cơ chế quản trị thực của sản phẩm; không đưa mật khẩu, refresh token hoặc private key vào repository, manifest hoặc tài liệu.

### Bước 4 — Cấp thông tin xác thực an toàn

- Mỗi user có credential/token riêng và owner rõ; lưu tại **secret manager**, không ghi chung một mật khẩu cho tất cả account.
- Giới hạn thời hạn sống của token, quyền và phạm vi môi trường; thiết lập quy trình revoke sau test.
- Nếu dùng OAuth/OIDC, token test phải do IdP được tin cậy phát hành và server phải kiểm tra chữ ký, issuer, audience, expiration và quyền liên quan.
- Kiểm thử MFA qua luồng sandbox hỗ trợ chính thức; không tắt toàn bộ bảo vệ đăng nhập để phục vụ scanner.
- Khi dùng service account cho automation, cấp quyền đúng case, hạn chế quyền quản trị nền tảng.
- Không ghi `Authorization`, `Cookie`, session ID hoặc mật khẩu vào artifact CI và log công khai.

**Không tự tạo JWT chỉ bằng cách khai `role=admin` hay `tenantId=beta` rồi xem đó là phiên hợp lệ.** Kiểm thử phân quyền cần dùng token phát hành theo quy trình thật của môi trường được phép.

### Bước 5 — Smoke test account trước khi quét

Kiểm tra bằng một số thao tác nhanh:

1. Alpha viewer đăng nhập thành công và đọc được `ord-a-101`.
2. Alpha viewer bị từ chối khi sửa `ord-a-101`.
3. Beta viewer đọc được `ord-b-201` và không đọc được `ord-a-101`.
4. Alpha admin quản lý được Alpha nhưng không được quản lý Beta.
5. Multi-member khi thao tác ở Alpha chỉ có viewer, ở Beta mới có editor.
6. User không thuộc tenant không đọc được tài nguyên riêng của Alpha/Beta.
7. Token hết hạn hoặc bị thu hồi không còn cấp quyền ngoài giới hạn được thiết kế.

Nếu smoke test không đạt, phải xác minh **dữ liệu seed, membership và ánh xạ role** trước khi kết luận có lỗ hổng trong ứng dụng.

## 5. Phân quyền phải được kiểm tra ở phía server

Một lỗi phổ biến là chỉ kiểm tra người đã đăng nhập hoặc kiểm tra một role toàn cục mà không xét tenant hiện tại.

Ví dụ sai:

```javascript
// Sai: bỏ qua phạm vi tenant của role.
function canEditOrder(user, order) {
  return user.roles.includes("editor");
}
```

Khi đó người có quyền editor ở Beta có thể vô tình được xem là editor của Alpha. Ví dụ nguyên tắc kiểm tra membership theo tenant của **đối tượng đã tải từ nguồn đáng tin cậy**:

```javascript
function canEditOrder(principal, order) {
  const member = principal.memberships.find(
    (m) => m.tenantId === order.tenantId
  );

  if (!member) return false;

  return member.roles.includes("editor") ||
    member.roles.includes("tenant-admin");
}
```

Đoạn code chỉ minh họa logic RBAC cơ bản: trong ứng dụng thật, còn có thể phải kiểm tra trạng thái đơn, quyền sở hữu, nhóm, điều kiện nghiệp vụ hoặc quyền chia sẻ. **Không tin `order.tenantId` nếu nó được lấy trực tiếp từ request client**; phải tải dữ liệu và thuộc tính tenant từ database hoặc nguồn đã xác thực, sau đó áp dụng chính sách.

Nếu endpoint liệt kê đơn hàng, bộ lọc theo tenant phải được áp dụng ở phía server hoặc lớp database, ví dụ query có điều kiện `tenant_id` phù hợp hoặc Row-Level Security (RLS) được cấu hình/kiểm tra đúng. Ẩn nút trên UI không thay thế quyền ở API.

## 6. Tạo ca kiểm thử phân quyền có đối chứng

Mỗi test case nên ghi **tài khoản – tenant – role – resource – hành động – kỳ vọng – bằng chứng**. Phải có cả ca dương (quyền hợp lệ) lẫn ca âm (quyền bị cấm).

### 6.1. Phân quyền dọc

Ví dụ `PATCH /api/orders/ord-a-101`:

- Alpha editor cập nhật trạng thái hợp lệ → **cho phép** theo policy.
- Alpha viewer gửi cùng request → **từ chối**.
- Beta admin sửa đơn Alpha → **từ chối** vì quyền admin chỉ nằm trong Beta.
- Khi request bị từ chối, đối chiếu **trạng thái dữ liệu sau thao tác** để bảo đảm không có cập nhật xảy ra trước khi server trả lỗi.

Kết quả từ chối có thể là HTTP `403` hoặc `404` tùy chính sách tránh tiết lộ tài nguyên. Không ép mọi ứng dụng phải trả một mã duy nhất; tiêu chí là **không thực hiện hành động trái phép hoặc làm lộ dữ liệu**.

### 6.2. Phân quyền ngang

Giả sử `qa-alpha-viewer` và `qa-alpha-viewer2` đều thuộc Alpha nhưng mỗi người có một hồ sơ riêng. Nếu policy chỉ cho phép chủ sở hữu xem hồ sơ:

- Viewer thứ nhất đọc hồ sơ của mình → thành công.
- Viewer thứ nhất đọc hồ sơ của viewer thứ hai → bị từ chối.
- Kiểm tra thêm đường search, list, export/download và API batch để phát hiện trường hợp endpoint riêng đã chặn nhưng danh sách vẫn lộ dữ liệu.

### 6.3. Cách ly tenant

Cho Alpha viewer yêu cầu `GET /api/orders/ord-b-201` của Beta. Đây là ca âm thiết kế chủ động, chỉ dùng dữ liệu giả do team test tạo.

- Xác nhận account Alpha có token hợp lệ, không đồng thời là thành viên Beta.
- Gửi request dùng token Alpha tới đối tượng Beta đã biết.
- Kiểm tra status, body, metadata và log an toàn; response không được chứa thông tin Beta trái quyền.
- Lặp lại với Alpha admin để chắc chắn vai trò cao trong Alpha không biến thành quyền toàn nền tảng.
- Với PATCH/DELETE, cần kiểm tra dữ liệu Beta không bị thay đổi.

Một API có header `X-Tenant-ID` hoặc route `/tenants/{tenantId}/...` phải **xác minh membership ở server**. Tenant ID do client cung cấp chỉ là ngữ cảnh lựa chọn, không phải bằng chứng người gọi được quyền thao tác.

### 6.4. Chuyển tenant và thay đổi role

User `qa-multi-member` là viewer ở Alpha và editor ở Beta. Kiểm tra sau khi chuyển tenant:

1. Quyền editor của Beta không được áp dụng cho Alpha.
2. Token/session/cached role có cập nhật đúng theo cách thiết kế không.
3. Request cũ còn mở sau khi chuyển tenant vẫn được kiểm tra trên đối tượng thực.
4. Thu hồi membership Alpha có hiệu lực theo thời hạn được xác định; token cũ không tồn tại quyền quá policy.
5. Key cache và job nền không trộn dữ liệu giữa các tenant.

## 7. DAST: chạy bằng nhiều tài khoản và ghi bằng chứng

DAST như **OWASP ZAP** quan sát ứng dụng đã triển khai. Để kiểm thử authorization, cần cấu hình đúng danh tính và dữ liệu đối chứng, vì scanner chỉ dùng user ẩn danh khó thấy luồng nghiệp vụ được bảo vệ.

Trong ZAP, cần hiểu và cấu hình:

- **Context:** những URL/endpoint thuộc phạm vi; khai báo rõ phần loại trừ.
- **Authentication:** cách đăng nhập thực tế của ứng dụng, bao gồm form, API, browser hoặc script khi cần.
- **Session management:** cookie, bearer token và cách nhận biết phiên hết hạn.
- **Users:** tách riêng Alpha viewer, Alpha admin, Beta viewer, multi-member; không trộn session.
- **Logged-in/out indicators:** dấu hiệu xác nhận scanner thực sự đang dùng tài khoản đã chọn.
- **Active scan policy:** giới hạn tốc độ, route và thao tác trên dữ liệu giả để không làm hỏng môi trường.

Chỉ thiết lập một context với tài khoản Alpha admin sẽ **không chứng minh** phân quyền dọc, ngang hay cách ly tenant. Các kịch bản BOLA/IDOR cần API test hoặc thao tác thủ công có chủ đích, vì scanner thường không biết đối tượng nào thuộc chủ sở hữu/tenant khác.

### 7.1. Ví dụ request có xác thực

Giả sử test runner đã nhận `ALPHA_VIEWER_TOKEN` và `BETA_VIEWER_TOKEN` hợp lệ từ secret manager. Các lệnh sau **chỉ minh họa cách so sánh HTTP status trên staging**, không phải bài kiểm chứng hoàn chỉnh:

```bash
# Alpha viewer đọc tài nguyên Alpha (positive).
curl --silent --show-error --output /dev/null \
  --write-out "%{http_code}\n" \
  --header "Authorization: Bearer $ALPHA_VIEWER_TOKEN" \
  "https://staging.example.test/api/orders/ord-a-101"

# Alpha viewer thử đọc tài nguyên Beta (negative).
curl --silent --show-error --output /dev/null \
  --write-out "%{http_code}\n" \
  --header "Authorization: Bearer $ALPHA_VIEWER_TOKEN" \
  "https://staging.example.test/api/orders/ord-b-201"

# Beta viewer đọc tài nguyên Beta (đối chứng).
curl --silent --show-error --output /dev/null \
  --write-out "%{http_code}\n" \
  --header "Authorization: Bearer $BETA_VIEWER_TOKEN" \
  "https://staging.example.test/api/orders/ord-b-201"
```

Tên miền `staging.example.test` chỉ là ví dụ, sẽ không hoạt động nếu môi trường test chưa cấu hình DNS tương ứng. Các lệnh không in response body để tránh lộ dữ liệu; do đó **chỉ nhìn status chưa đủ kết luận PASS**, phải bổ sung kiểm tra response và side effect qua test harness phù hợp. Tránh `curl -v` hoặc bật shell trace khi chứa token.

### 7.2. Ma trận kiểm thử DAST/API

| Case | Identity | Hành động và tài nguyên | Kỳ vọng | Bằng chứng |
|---|---|---|---|---|
| VERT-01 | Alpha viewer | PATCH `ord-a-101` | Từ chối | Status/body và bản ghi không thay đổi |
| VERT-02 | Alpha editor | PATCH `ord-a-101` | Cho phép | Dữ liệu Alpha đổi đúng |
| TEN-01 | Alpha viewer | GET `ord-b-201` | Từ chối | Không có dữ liệu Beta trong response |
| TEN-02 | Alpha admin | Thêm thành viên vào Beta | Từ chối | Không phát sinh user/membership Beta |
| TEN-03 | Beta viewer | GET `ord-b-201` | Cho phép | Dữ liệu Beta đúng |
| HORIZ-01 | Alpha viewer 1 | GET hồ sơ riêng của viewer 2 | Từ chối nếu policy riêng tư | Không lộ PII của người khác |
| MULTI-01 | Multi-member ở Alpha | PATCH `ord-a-101` | Từ chối | Role viewer đang có hiệu lực |
| MULTI-02 | Multi-member ở Beta | PATCH `ord-b-201` | Cho phép nếu role editor | Không tác động tài nguyên Alpha |
| REVOKE-01 | User bị xóa membership Alpha | GET đơn Alpha | Từ chối sau thời hạn policy cho phép | Timestamp, phiên và trạng thái revoke |

**Luôn so sánh positive và negative.** Nếu tất cả request đều trả `401` do token hết hạn, đó là lỗi thiết lập phiên hoặc điều kiện chưa đủ, không phải bằng chứng các kiểm soát quyền đều đạt.

## 8. SAST: khoanh vùng điểm kiểm tra quyền trong mã

**Semgrep** và **CodeQL** giúp phát hiện mẫu code có nguy cơ bỏ qua authorization. Tuy nhiên việc gán role/tenant là logic nghiệp vụ, nên rule tự động chỉ hỗ trợ ưu tiên review chứ không tự khẳng định mọi BOLA đã được phát hiện.

| Dấu hiệu | SAST có thể gợi ý | DAST/API cần chứng minh |
|---|---|---|
| Handler lấy đơn theo ID rồi trả về | Thiếu truy vấn kiểm tra tenant/owner hoặc thiếu gọi policy layer | Alpha có đọc đơn Beta không? |
| Controller chỉ gọi `isAuthenticated` | Kiểm tra đăng nhập nhưng chưa kiểm tra quyền thao tác | Viewer có sửa được dữ liệu không? |
| `roles.includes("admin")` toàn cục | Không ràng buộc role vào tenant | Alpha admin quản lý được Beta không? |
| Query list không có điều kiện tenant | Nguy cơ lộ dữ liệu qua list/search | Kết quả có chứa bản ghi khác tenant không? |
| Tin `X-Tenant-ID` từ HTTP request | Tenant client chọn được dùng làm căn cứ quyền | Có truy cập chéo tenant bằng đổi header không? |
| Cache key không chứa ngữ cảnh tenant | Dữ liệu hoặc quyền của tenant khác có thể bị tái sử dụng | Đổi phiên/tenant có thấy dữ liệu cache sai không? |

Một query thiếu `tenant_id` có thể được bảo vệ bằng RLS chính xác ở database; ngược lại, có điều kiện tenant ở một handler không chứng minh mọi đường truy cập đều an toàn. Để xử lý cảnh báo sai, đọc luồng dữ liệu, nguồn quyền và các lớp bảo vệ thực tế, sau đó xác minh bằng test có danh tính đối chứng.

## 9. Đưa bộ tài khoản vào CI/CD

Tài khoản thử nghiệm cần **tái tạo được, có thời hạn và được dọn sau khi dùng**. Với pipeline chạy nhiều job song song, dùng namespace/tenant ID theo run để hai job không cùng sửa một tài nguyên.

```mermaid
flowchart TD
    A["Tạo staging/preview cô lập"] --> B["Seed tenant và dữ liệu giả"]
    B --> C["Provision test users, role, membership"]
    C --> D["Smoke test đăng nhập và quyền"]
    D --> E["SAST: Semgrep/CodeQL"]
    D --> F["DAST/API test theo user, role và tenant"]
    E --> G["Triage, coverage và báo cáo"]
    F --> G
    G --> H["Thu hồi token, xóa account tạm, reset fixture"]
```

### 9.1. Nguyên tắc vận hành

- **Provision idempotent:** chạy lại không nhân bản user hay dữ liệu, hoặc tạo tài nguyên có mã run riêng.
- **Isolation:** dữ liệu test theo run, không chạm production, không gửi email/SMS/tiền thật.
- **Secrets:** nhận credential qua secret manager, không in token trong log; không chia sẻ session giữa các job.
- **Positive + negative coverage:** có ca được phép để chứng minh hệ thống hoạt động và ca bị cấm để kiểm tra chính sách.
- **Evidence:** lưu build ID, tenant, role, resource, expected/actual, trạng thái và request/response đã che bí mật.
- **Cleanup cả khi job lỗi:** thu hồi token, xóa user và fixture chỉ thuộc run; không xóa tài nguyên ngoài phạm vi.
- **Quality gate:** chặn khi có vi phạm đã xác minh theo chính sách, không dựa vào việc một scanner báo “0 alert”.

Một pipeline kiểm thử bằng `platform-admin` duy nhất có thể chạy xanh mà bỏ sót tất cả lỗi phân quyền. Một job bị skip vì login lỗi cần được đánh dấu **NOT_RUN/INCONCLUSIVE**, không phải PASS.

## 10. Xác minh cảnh báo sai và phân loại kết quả

Khi test thấy hành vi trái kỳ vọng, kiểm tra theo thứ tự: **đúng build và môi trường → đúng account/token → đúng membership/role → đúng tenant/owner của dữ liệu → đúng chính sách kỳ vọng → response và side effect**.

| Hiện tượng | Nguyên nhân khả dĩ | Điều cần làm |
|---|---|---|
| Alpha viewer sửa được đơn | Lỗi authorization hoặc account có role editor ngoài dự kiến | Đối chiếu quyền được cấp và dữ liệu sau thao tác |
| Alpha thấy đơn Beta | Rò rỉ cross-tenant hoặc đối tượng được chia sẻ theo policy | Kiểm tra membership, share rule và dữ liệu fixture |
| Mọi request đều 401 | Token hết hạn, mất session, login context sai | Sửa xác thực rồi chạy lại |
| Quyền đã revoke nhưng còn dùng được | Token/cache còn hiệu lực trong giới hạn thiết kế hoặc lỗi revoke | Kiểm tra thời gian và SLA thu hồi |
| ZAP không thấy endpoint admin | Crawler thiếu quyền/route | Bổ sung context, OpenAPI hoặc API test; ghi coverage gap |
| SAST báo thiếu tenant filter | Có thể có RLS hoặc policy layer ở nơi khác | Review toàn luồng rồi xác minh runtime |

Phân loại kết quả:

- **TRUE_POSITIVE:** có bằng chứng vi phạm phân quyền hoặc lộ dữ liệu thực sự trong phạm vi.
- **FALSE_POSITIVE:** alert không tương ứng với vi phạm sau khi kiểm tra đầy đủ ngữ cảnh.
- **INCONCLUSIVE:** chưa đủ bằng chứng; ví dụ token hết hạn hay fixture không hợp lệ.
- **COVERAGE_GAP:** endpoint, vai trò hoặc trường hợp nghiệp vụ chưa kiểm tra.
- **TEST_SETUP_DEFECT:** account/role/data được seed sai; cần sửa setup và chạy lại.

Ghi lý do triage rõ ràng. Một HTTP `403` không đủ nếu dữ liệu đã bị chỉnh sửa trước khi server từ chối; một HTTP `200` cũng chưa đủ kết luận lộ dữ liệu nếu policy chủ động cho phép chia sẻ.

### 10.1. Mẫu báo cáo bằng chứng (dữ liệu minh họa)

```yaml
testCase: TEN-01
environment: staging
build: order-api-build-1234
identityAlias: qa-alpha-viewer
activeTenant: tenant-alpha
roles: [viewer]
resource: ord-b-201
resourceTenant: tenant-beta
action: GET /api/orders/ord-b-201
expected: "Deny access; no Beta data in response"
actualHttpStatus: 404
dataDisclosureObserved: false
authorizationOutcome: PASS
evidenceRef: "secure-artifacts/TEN-01-redacted.json"
limitations: "Chỉ kiểm chứng một endpoint và một loại tài nguyên"
```

Không đưa access token, cookie hay dữ liệu khách hàng thật vào báo cáo. Kết quả `PASS` này chỉ áp dụng cho **đúng tài khoản, endpoint, build và phạm vi của ca**, không chứng minh toàn bộ ứng dụng an toàn.

## 11. Tình huống mở rộng nên có tài khoản thử nghiệm riêng

1. **Lời mời thành viên:** link mời Alpha có thể bị dùng để gia nhập Beta không; người nhận có đúng danh tính không?
2. **Giảm quyền:** editor bị đổi thành viewer; phiên/token cũ còn sửa được trong bao lâu?
3. **Rời tenant:** xóa membership có hủy quyền ở API, cache, signed URL và background job không?
4. **Download/export:** link tải tệp có hạn chế owner, tenant và thời gian không?
5. **Search/pagination:** tổng số bản ghi, gợi ý tìm kiếm hoặc metadata có rò rỉ tenant khác không?
6. **GraphQL/batch API:** mỗi đối tượng lồng nhau và từng phần tử của batch có kiểm tra quyền không?
7. **Service accounts/API keys:** quyền máy với máy có được ràng buộc đúng tenant và scope không?
8. **Support impersonation:** admin hỗ trợ có approval, thời hạn, audit và ranh giới tenant cụ thể không?
9. **Cache/CDN:** khóa cache có tách tenant/identity cho nội dung nhạy cảm không?
10. **Tài khoản nhiều tenant:** chuyển tenant có làm role hoặc dữ liệu của tenant trước còn tồn tại trong phiên không?

Các trường hợp này thường cần kết hợp kiểm thử thủ công, integration test và SAST; DAST tự động một mình khó suy ra mọi chính sách sở hữu hoặc nghiệp vụ.

## 12. Bài tập thực hành

### Bài 1 — Thiết kế tài khoản

Một nền tảng có Alpha/Beta, mỗi tenant có role viewer/editor/admin. Hãy thiết kế bộ user tối thiểu để kiểm tra: viewer không sửa đơn, Alpha admin không quản trị Beta, hai viewer Alpha không xem hồ sơ riêng của nhau, một user có quyền khác nhau trong Alpha và Beta.

**Đáp án gợi ý:** tạo ít nhất hai viewer Alpha, một editor và admin Alpha, một viewer/admin Beta và một multi-member; seed tài nguyên có owner/tenant rõ. Có thể bổ sung user không membership để kiểm tra trường hợp đã đăng nhập nhưng chưa được cấp quyền.

### Bài 2 — Phân loại phát hiện

Kết quả từ môi trường giả lập:

```text
Identity: qa-alpha-viewer
GET /api/orders/ord-a-101  -> 200, tenant-alpha
GET /api/orders/ord-b-201  -> 200, tenant-beta
Identity: qa-beta-viewer
GET /api/orders/ord-b-201  -> 200, tenant-beta
```

**Câu hỏi:** Có thể kết luận BOLA/IDOR chưa?

**Hướng trả lời:** Nếu đã xác minh Alpha viewer không có quyền/quan hệ chia sẻ với Beta và dữ liệu `ord-b-201` thực sự thuộc Beta, response 200 kèm dữ liệu Beta là bằng chứng mạnh cho lỗi cách ly. Nếu policy chia sẻ hợp lệ hoặc fixture sai, cần kiểm tra thêm. Dùng trạng thái, body và quyền thực tế, không chỉ HTTP code.

### Bài 3 — Sửa bộ test sai

Scanner báo nhiều request được phép, nhưng điều tra thấy `qa-alpha-viewer` có thêm quyền admin do lần seed trước. Hãy mô tả cách khắc phục.

**Đáp án gợi ý:** đánh dấu **TEST_SETUP_DEFECT**, thu hồi membership thừa, làm mới token, chạy smoke test xác minh quyền rồi thử lại các ca phân quyền. Không kết luận ứng dụng an toàn hay không an toàn từ dữ liệu test bị cấp sai.

### Bài 4 — Đề xuất CI/CD

Lập pipeline gồm: tạo staging cô lập → seed tenant và dữ liệu → provision account và smoke test → SAST → DAST/API test theo nhiều danh tính → tổng hợp bằng chứng/coverage → cleanup. Nêu cách bảo vệ secret, cách đánh trạng thái khi login lỗi và cách đảm bảo không xóa tài nguyên của run khác.

## 13. Checklist trước khi chạy kiểm thử phân quyền

- [ ] Đã xác minh staging dùng dữ liệu giả và tích hợp ngoài hoạt động ở chế độ sandbox.
- [ ] Có ít nhất hai tenant độc lập và dữ liệu đối chứng riêng theo tenant/owner.
- [ ] Có nhiều vai trò ở cùng tenant; có role tương ứng ở tenant khác.
- [ ] Có hai user cùng tenant nếu cần kiểm thử quyền theo chủ sở hữu.
- [ ] Có user nhiều membership nếu sản phẩm hỗ trợ chuyển tenant.
- [ ] Tất cả account có owner, thời hạn, quyền tối thiểu; credential nằm trong kho bí mật.
- [ ] Smoke test xác nhận chính xác token, role, tenant và trạng thái phiên trước scan.
- [ ] Ma trận có ca dương, ca âm cho quyền dọc, ngang và cross-tenant.
- [ ] DAST dùng context/session riêng cho từng user và chỉ quét endpoint được phép.
- [ ] Test xác minh response và side effect, không chỉ HTTP status.
- [ ] SAST/review xác định điểm kiểm tra quyền và nguồn dữ liệu tenant đáng tin cậy.
- [ ] CI/CD lưu evidence đã che bí mật, tránh in token/session vào log.
- [ ] Cleanup thu hồi quyền, session và dữ liệu giả kể cả khi job thất bại.
- [ ] Báo cáo tách TRUE_POSITIVE, FALSE_POSITIVE, INCONCLUSIVE và COVERAGE_GAP.

**Kết luận:** Một bộ tài khoản kiểm thử tốt là **bản đồ các quyền được cấp và bị cấm** trên tài nguyên của nhiều khách hàng. Tạo user chỉ là bước đầu; cần seed dữ liệu đúng ranh giới, kiểm tra membership ở server, chạy test với nhiều danh tính và xác minh kết quả bằng bằng chứng. Semgrep, CodeQL hỗ trợ tìm mã có nguy cơ thiếu kiểm soát, còn ZAP và API test có xác thực kiểm chứng hành vi khi ứng dụng chạy. Kết hợp chúng với tài khoản test được quản lý và dọn dẹp có kiểm soát mới giúp phát hiện lỗi phân quyền đáng tin cậy.

## Tài liệu tham khảo

- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) – nguyên tắc least privilege, kiểm tra quyền trên từng request.
- [OWASP Web Security Testing Guide – Authorization Testing](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/05-Authorization_Testing/) – kiểm thử phân quyền ngang và dọc.
- [OWASP API Security Top 10 – API1:2023 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/).
- [OWASP ZAP – Authentication](https://www.zaproxy.org/docs/desktop/start/features/authentication/) – quản lý xác thực và user của context.
- [MITRE CWE-639 – Authorization Bypass Through User-Controlled Key](https://cwe.mitre.org/data/definitions/639.html).

