# Phân quyền truy cập dữ liệu nhận dạng trong vận hành

## Mục tiêu bài học

Sau bài học, người học có thể phân loại dữ liệu nhận dạng trong hệ thống OAuth 2.0/OIDC; xác định ai được truy cập dữ liệu nào, trong mục đích và thời hạn nào; thiết kế quyền theo vai trò, thuộc tính, tenant và trường dữ liệu; áp dụng nguyên tắc quyền tối thiểu, cấp quyền đúng lúc (Just-in-Time), masking và quy trình break-glass; đồng thời xây dựng audit trail đủ để truy vết mà không làm lộ thêm dữ liệu cá nhân.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung; bỏ qua nội dung chỉ riêng Java, Spring hoặc Spring Security.

## Dữ liệu nhận dạng xuất hiện ở đâu?

Hệ thống OAuth 2.0/OIDC xử lý nhiều loại dữ liệu có thể nhận dạng hoặc liên kết đến một người dùng. Dữ liệu có thể nằm trong token, UserInfo response, hồ sơ tài khoản, bản ghi phiên, nhật ký vận hành, dữ liệu hỗ trợ khách hàng và hệ thống phân tích.

Ví dụ:

- **Định danh:** `sub`, username, email, số điện thoại, mã nhân viên hoặc mã khách hàng.
- **Thuộc tính hồ sơ:** tên, ảnh đại diện, địa chỉ, ngôn ngữ, ngày sinh hoặc thông tin liên hệ.
- **Thông tin xác thực:** thời điểm xác thực, phương thức/MFA, mức assurance, trạng thái tài khoản, credential và khóa liên quan.
- **Thông tin phiên:** session ID, `sid`, thời điểm đăng nhập, thiết bị, địa chỉ IP và lịch sử phiên.
- **Thông tin ủy quyền:** scope, role, group, consent, grant, client đã truy cập và tài nguyên được phép.
- **Dữ liệu vận hành:** sự kiện đăng nhập thất bại, yêu cầu khôi phục tài khoản, cảnh báo rủi ro, audit log và ticket hỗ trợ.

Không phải mọi trường đều có độ nhạy như nhau. `sub` có thể không trực tiếp tiết lộ tên người dùng nhưng vẫn là định danh ổn định, có thể liên kết hoạt động qua nhiều lần truy cập. Session ID, refresh token và credential là dữ liệu bí mật cần bảo vệ như thông tin xác thực. Email hoặc số điện thoại là dữ liệu cá nhân có thể gây rủi ro khi bị lộ hoặc bị dùng sai mục đích.

## Phân loại dữ liệu trước khi cấp quyền

Một chính sách truy cập tốt bắt đầu bằng việc biết dữ liệu nào đang được lưu, ai sở hữu, mục đích xử lý, nơi dữ liệu xuất hiện và hậu quả khi bị lộ.

| Nhóm dữ liệu | Ví dụ | Mức bảo vệ gợi ý |
|---|---|---|
| Định danh nội bộ | Internal user ID, tenant ID, subject reference | Hạn chế theo nhiệm vụ; không dùng làm thông tin công khai nếu không cần. |
| Thông tin liên hệ/hồ sơ | Email, phone, địa chỉ, tên đầy đủ | Truy cập theo mục đích; masking khi hiển thị cho hỗ trợ hoặc vận hành. |
| Thuộc tính nhạy cảm | Ngày sinh, dữ liệu định danh chính thức, thông tin tài khoản nhạy cảm | Cần lý do nghiệp vụ cụ thể, phạm vi trường hẹp, phê duyệt và audit tăng cường. |
| Credential và token | Password verifier, refresh token, access token, private key, recovery code | Không cho nhân sự vận hành xem giá trị thô; dùng secret/key management và cơ chế xử lý chuyên biệt. |
| Dữ liệu xác thực/phiên | `auth_time`, `acr`, `amr`, `sid`, session history | Chỉ truy cập khi cần điều tra đăng nhập, rủi ro hoặc hỗ trợ phiên. |
| Audit và telemetry | Thời điểm, client, outcome, correlation ID, IP | Giới hạn người xem, thời hạn lưu và khả năng liên kết ngược về người dùng. |

Phân loại phải phản ánh cả dữ liệu gốc lẫn dữ liệu dẫn xuất. Một log đã bỏ email nhưng vẫn chứa `sub`, IP và timestamp có thể cho phép liên kết đến một người cụ thể. Pseudonymization làm giảm khả năng nhận dạng trực tiếp nhưng không biến dữ liệu thành vô danh trong mọi tình huống.

## Phân biệt quyền người dùng với quyền nhân sự vận hành

OAuth scope và OIDC consent chủ yếu mô tả quyền mà client được phép yêu cầu hoặc sử dụng trong ngữ cảnh người dùng. Chúng không tự động cấp quyền cho nhân viên hỗ trợ, quản trị viên hoặc kỹ sư vận hành xem dữ liệu hồ sơ trong hệ thống nội bộ.

Ví dụ, người dùng đồng ý scope `profile email` cho một ứng dụng nghĩa là client có thể nhận các claim tương ứng theo policy của OP. Điều đó không có nghĩa mọi nhân viên của tổ chức được phép mở email, địa chỉ hoặc lịch sử đăng nhập của người dùng trong công cụ hỗ trợ.

Hệ thống cần tách ít nhất ba mặt phẳng quyền:

1. **Quyền của client/developer:** client được cấp scope nào và gọi API nào.
2. **Quyền của người dùng:** người dùng có thể xem/sửa dữ liệu nào của chính họ hoặc thực hiện hành động nào.
3. **Quyền vận hành nội bộ:** nhân viên, quản trị viên, kiểm toán viên hoặc dịch vụ nội bộ được truy cập dữ liệu nào để hoàn thành nhiệm vụ.

Ba mặt phẳng này có thể tương tác nhưng không thay thế nhau. Một access token có scope `profile.read` không phải bằng chứng rằng nhân viên vận hành đang dùng công cụ nội bộ có quyền xem mọi hồ sơ.

## Nguyên tắc thiết kế quyền truy cập

### Quyền tối thiểu

Chỉ cấp quyền cần thiết cho nhiệm vụ đã xác định. Nhân viên hỗ trợ cấp một không cần quyền đọc toàn bộ thuộc tính định danh; họ có thể chỉ cần tìm tài khoản bằng mã ticket và xem trạng thái xác minh. Kỹ sư vận hành có thể cần xem trạng thái endpoint và mã lỗi nhưng không cần xem refresh token hoặc nội dung hồ sơ.

Quyền tối thiểu áp dụng đồng thời cho:

- **Chủ thể:** người hoặc service account nào được truy cập.
- **Hành động:** đọc, cập nhật, xuất, xóa, thu hồi hay thay đổi quyền.
- **Tài nguyên:** tenant, user record, phiên hoặc nhóm tài khoản nào.
- **Trường dữ liệu:** email, phone, địa chỉ, trạng thái MFA hay dữ liệu credential.
- **Ngữ cảnh:** mục đích, ticket, môi trường, thời gian và mức rủi ro.

### Tách nhiệm vụ

Không để một người vừa tự yêu cầu, tự phê duyệt, tự thực hiện và tự xóa audit cho một thao tác rủi ro cao. Ví dụ, thay đổi địa chỉ email khôi phục hoặc mở khóa tài khoản đặc quyền có thể yêu cầu người thực hiện và người phê duyệt khác nhau.

### Mục đích cụ thể

Mỗi lần truy cập dữ liệu cần gắn với một mục đích nghiệp vụ được phép: xử lý ticket, điều tra gian lận, khắc phục sự cố, kiểm toán hoặc thực hiện yêu cầu của chủ thể dữ liệu. Không dùng lý do chung chung như “để kiểm tra” cho mọi truy cập.

### Có thời hạn

Quyền hỗ trợ hoặc quyền truy cập dữ liệu nhạy cảm nên có thời hạn. Khi ticket đóng, sự cố kết thúc hoặc ca trực kết thúc, quyền tạm thời phải hết hiệu lực hoặc được thu hồi.

### Kiểm tra ở phía server

Không dựa vào việc ẩn nút trên giao diện để bảo vệ dữ liệu. API phải xác minh danh tính người vận hành, quyền, tenant, mục đích và phạm vi trường ở mỗi request. Client-side filtering chỉ hỗ trợ trải nghiệm, không phải ranh giới bảo mật.

## RBAC và ABAC trong công cụ vận hành

**Role-Based Access Control (RBAC)** cấp quyền theo vai trò công việc. Ví dụ `support_agent`, `identity_operator`, `security_analyst` và `privacy_auditor` có tập quyền khác nhau.

**Attribute-Based Access Control (ABAC)** quyết định dựa trên thuộc tính của chủ thể, tài nguyên, hành động và môi trường. Ví dụ một nhân viên hỗ trợ chỉ được xem hồ sơ thuộc tenant được phân công, khi có ticket đang mở và trong giờ làm việc.

Hai cách có thể kết hợp: RBAC xác định nhóm nhiệm vụ, ABAC giới hạn tài nguyên và điều kiện.

| Vai trò | Quyền mặc định có thể cấp | Giới hạn cần giữ |
|---|---|---|
| Support agent | Tìm tài khoản bằng reference, xem trạng thái cơ bản và trạng thái ticket. | Mask email/phone; không đọc credential hoặc export hàng loạt. |
| Identity operator | Xem trạng thái provider, client, endpoint, cấu hình và lỗi kỹ thuật. | Không mặc định xem nội dung hồ sơ người dùng. |
| Security analyst | Truy cập sự kiện bảo mật và dữ liệu điều tra theo case. | Dùng pseudonymous ID khi đủ; truy cập trường nhạy cảm cần lý do. |
| Privacy officer/auditor | Xem audit, phê duyệt và báo cáo tuân thủ. | Thường không cần quyền sửa hồ sơ hoặc credential. |
| Account administrator | Thực hiện tác vụ quản trị tài khoản đã được giao. | Tách quyền phê duyệt và giới hạn theo tenant/đối tượng. |

Ví dụ policy ABAC minh họa:

```yaml
policy:
  action: identity.profile.read
  allow_when:
    subject.role: support_agent
    subject.active: true
    resource.tenant_id: subject.assigned_tenant_id
    context.ticket.status: open
    context.purpose: customer_support
  fields:
    allow:
      - display_name
      - account_status
    mask:
      - email
      - phone
    deny:
      - password_verifier
      - refresh_token
      - recovery_secret
```

Đây là policy minh họa, không phải cú pháp chuẩn. Hệ thống thực tế cần quy định cách xử lý khi thuộc tính thiếu, không xác định hoặc không tải được. Với dữ liệu nhạy cảm, mặc định nên từ chối nếu không thể đánh giá đủ điều kiện.

## Phân quyền theo tenant và phạm vi tài nguyên

Trong hệ thống đa tenant, kiểm tra vai trò đơn thuần là chưa đủ. Một support agent có quyền `identity.profile.read` không có nghĩa họ được xem hồ sơ của mọi tenant.

API nên ràng buộc truy vấn theo tenant được phép từ danh tính vận hành đã xác minh. Không tin `tenant_id` do trình duyệt gửi lên nếu nó chưa được đối chiếu với assignment/policy server-side.

Ví dụ:

```text
Nhân viên S có role support_agent
Nhân viên S được phân công tenant T-17
Ticket đang mở thuộc tenant T-17
Request yêu cầu đọc account A-55 thuộc tenant T-17
=> Có thể tiếp tục kiểm tra quyền trường dữ liệu

Nếu account A-55 thuộc tenant T-22
=> Từ chối, dù nhân viên có role support_agent
```

Tenant boundary cần được kiểm tra ở mọi đường truy cập: API đọc hồ sơ, tìm kiếm, export, báo cáo, công cụ quản trị, background job và truy vấn audit. Không chỉ lọc dữ liệu ở giao diện hoặc trang danh sách.

## Quyền theo trường dữ liệu và masking

Một người có thể được phép xem một phần hồ sơ nhưng không cần toàn bộ dữ liệu. Field-level authorization giúp giới hạn dữ liệu trả về theo nhiệm vụ.

Ví dụ hiển thị:

| Trường | Support cơ bản | Security investigation | Privacy audit |
|---|---|---|---|
| Tên hiển thị | Được xem | Có thể xem nếu liên quan | Theo mục đích audit |
| Email | Mask một phần | Chỉ mở đầy đủ khi cần | Thường chỉ cần reference/mask |
| Số điện thoại | Mask một phần | Chỉ mở đầy đủ khi cần | Thường không cần |
| Trạng thái MFA | Trạng thái tổng quát | Chi tiết sự kiện theo case | Bằng chứng kiểm soát ở mức cần thiết |
| Refresh token | Không được xem | Không xem giá trị thô | Không được xem |
| Recovery secret | Không được xem | Không được xem giá trị thô | Không được xem |
| Lịch sử đăng nhập | Tóm tắt giới hạn | Theo case và thời hạn | Theo phạm vi kiểm toán |

Masking có thể hiển thị `a***@example.com` hoặc chỉ bốn chữ số cuối của số điện thoại. Masking là giảm lộ dữ liệu trong giao diện; API vẫn phải giới hạn dữ liệu thực sự trả về. Không gửi toàn bộ email rồi chỉ dùng CSS che phần giữa.

Đối với dữ liệu không cần nhân viên đọc được, dùng thao tác có kiểm soát thay cho hiển thị giá trị. Ví dụ, nhân viên có thể kích hoạt quy trình gửi email xác minh mà không nhìn thấy mã xác minh hoặc token trong email.

## Cấp quyền Just-in-Time và quyền đặc biệt

Không nên cấp quyền nhạy cảm thường trực cho mọi người chỉ vì có thể phát sinh tình huống hiếm. Just-in-Time (JIT) access cho phép nhân viên yêu cầu quyền trong thời gian ngắn khi có nhiệm vụ hợp lệ.

Một quy trình JIT có thể gồm:

1. Người vận hành đăng nhập bằng tài khoản cá nhân và MFA phù hợp.
2. Tạo yêu cầu nêu ticket/incident, mục đích, tài nguyên, trường dữ liệu và thời lượng cần thiết.
3. Policy engine kiểm tra vai trò, tenant, mức rủi ro và điều kiện phê duyệt.
4. Người có thẩm quyền phê duyệt nếu quyền vượt mức mặc định.
5. Cấp quyền tạm thời với scope hành động/tài nguyên/trường cụ thể.
6. Ghi audit khi quyền được cấp, sử dụng, gia hạn hoặc thu hồi.
7. Hết thời hạn hoặc đóng ticket thì quyền tự động hết hiệu lực.

JIT cần giới hạn cả thời lượng lẫn số lượng đối tượng có thể truy cập. Một quyền “xem mọi tài khoản trong 8 giờ” vẫn quá rộng nếu công việc chỉ cần một hồ sơ.

## Break-glass trong tình huống khẩn cấp

Break-glass là cơ chế truy cập đặc biệt khi quy trình bình thường không đáp ứng được sự cố nghiêm trọng. Nó không phải tài khoản dùng chung hoặc cách bỏ qua kiểm soát.

Quy trình break-glass cần:

- Chỉ áp dụng cho tình huống được định nghĩa trước, ví dụ sự cố ảnh hưởng khả năng đăng nhập toàn hệ thống hoặc xử lý tài khoản bị chiếm quyền ở mức nghiêm trọng.
- Xác thực mạnh và sử dụng danh tính cá nhân có thể truy vết.
- Yêu cầu lý do, incident ID và phạm vi tài nguyên.
- Cấp quyền có thời hạn ngắn, giới hạn hành động và ghi audit bất biến/tách biệt.
- Gửi cảnh báo cho nhóm giám sát hoặc người phê duyệt độc lập.
- Rà soát sau sự cố: ai truy cập, dữ liệu nào được xem/thay đổi, vì sao và có cần thông báo hay khắc phục không.
- Thu hồi quyền và credential khẩn cấp ngay sau khi tình huống kết thúc.

Nếu cần thao tác không thể phê duyệt trước, có thể dùng hậu kiểm độc lập theo chính sách đã được phê duyệt. Không được xóa audit hoặc cho phép người dùng break-glass tự sửa dấu vết của mình.

## Truy cập dữ liệu qua OAuth/OIDC API

API nội bộ phục vụ công cụ vận hành cũng cần mô hình authorization rõ ràng. Có thể dùng access token để xác thực client hoặc nhân viên, nhưng token chỉ là đầu vào cho quyết định truy cập.

Một API đọc hồ sơ vận hành nên kiểm tra:

1. Token hợp lệ: chữ ký/introspection, issuer, audience, thời hạn và loại token.
2. Danh tính chủ thể: nhân viên hoặc workload nào đang gọi.
3. Client: công cụ vận hành nào đang đại diện cho chủ thể.
4. Quyền: role/permission phù hợp với hành động.
5. Phạm vi: tenant, account, ticket hoặc incident có thuộc assignment không.
6. Mục đích: request có gắn với use case được phép không.
7. Trường dữ liệu: chỉ trả những field cần thiết và áp dụng masking.
8. Audit: ghi lại quyết định và reference để điều tra.

Không suy ra quyền vận hành nội bộ chỉ từ scope người dùng đã consent cho ứng dụng bên ngoài. Dùng client/audience riêng cho API quản trị và áp dụng policy dành cho nhân sự nội bộ.

## Quyền truy cập token và credential

Token và credential không phải dữ liệu hồ sơ thông thường. Nhân viên hỗ trợ hoặc quản trị viên không nên đọc giá trị raw của access token, refresh token, client secret, password verifier, private key hoặc recovery secret.

Thay vì hiển thị credential, công cụ vận hành nên cung cấp các hành động được kiểm soát:

- Thu hồi refresh token hoặc session theo user/client/device.
- Xoay client secret hoặc certificate qua secret/key management.
- Đặt lại quy trình xác thực hoặc phát hành recovery flow mới.
- Kiểm tra thời hạn, trạng thái, issuer, client reference hoặc `kid` mà không hiển thị token đầy đủ.
- Kiểm tra số lần sử dụng, thời điểm phát hành và sự kiện liên quan theo audit.

Nếu cần thao tác với private key, sử dụng HSM/KMS hoặc dịch vụ ký; nhân viên chỉ được cấp quyền gọi thao tác cần thiết, không tải khóa riêng ra máy cá nhân.

## Consent của người dùng không thay thế kiểm soát nội bộ

Consent ghi nhận lựa chọn của người dùng đối với việc client truy cập một số dữ liệu hoặc chức năng theo phạm vi được giải thích. Consent không thay thế:

- Cơ sở pháp lý và mục đích xử lý dữ liệu của tổ chức.
- Quyền nội bộ của nhân viên vận hành.
- Kiểm tra tenant và quyền truy cập từng bản ghi.
- Giới hạn lưu trữ, chia sẻ và export.
- Nghĩa vụ bảo vệ dữ liệu nhạy cảm.

Ngược lại, nhân viên có quyền hỗ trợ cũng không có nghĩa tổ chức có thể bỏ qua lựa chọn consent của người dùng khi chia sẻ dữ liệu cho client. Hai hệ thống quyết định phục vụ mục đích khác nhau và cần được kiểm soát riêng.

## Audit truy cập dữ liệu nhận dạng

Audit trail giúp xác định ai đã truy cập dữ liệu nào, vào lúc nào, theo quyền và mục đích nào. Một audit event nên có đủ metadata để điều tra nhưng tránh sao chép giá trị dữ liệu nhạy cảm.

Các trường hữu ích:

| Trường audit | Ví dụ |
|---|---|
| Actor | Nhân viên/service account reference đã xác thực. |
| Role/permission | `support_agent`, `identity.profile.read`. |
| Client/application | `support-console`. |
| Action | `profile.read`, `session.revoke`, `email.masked_view`. |
| Resource reference | Pseudonymous account reference hoặc internal ID đã kiểm soát. |
| Tenant | Tenant reference được phép truy cập. |
| Purpose/ticket | `customer_support`, `CASE-...`. |
| Decision | Allow/deny và policy rule reference. |
| Data fields | Danh sách tên field được đọc/thay đổi, không nhất thiết lưu giá trị. |
| Timestamp/correlation | Thời điểm, request ID, incident ID. |

Không ghi raw access token, refresh token, client secret, password, recovery code hoặc toàn bộ hồ sơ vào audit log. Nếu cần chứng minh một giá trị đã thay đổi, lưu metadata, hash hoặc reference theo thiết kế phù hợp thay vì sao chép nội dung nhạy cảm.

Audit store cần chống sửa/xóa trái phép, phân quyền người xem, đồng bộ thời gian và retention có thời hạn. Quyền đọc audit cũng phải được kiểm soát; audit log chứa metadata có thể tiết lộ hành vi và quan hệ giữa người dùng.

## Giảm dữ liệu trong log và telemetry

Log, trace, crash report và metric thường được nhiều nhóm truy cập hơn database hồ sơ. Vì vậy, đây là nơi dễ phát sinh truy cập quá mức.

Nên:

- Redact `Authorization`, `Cookie`, `Set-Cookie`, token endpoint form body và header nhạy cảm.
- Không ghi ID token, access token, refresh token, authorization code, PKCE verifier hoặc DPoP proof.
- Hạn chế ghi email/phone; dùng account reference hoặc giá trị pseudonymous khi đủ.
- Không đưa user ID, email hoặc session ID có độ đa dạng cao vào metric label.
- Kiểm soát quyền truy cập trace và crash report như dữ liệu vận hành nhạy cảm.
- Đặt retention riêng cho log xác thực, audit và telemetry.
- Có quy trình xóa hoặc hạn chế truy cập khi log vô tình chứa dữ liệu cá nhân.

Không nên dùng hash không khóa của email/phone như giải pháp ẩn danh mặc định: không gian giá trị có thể đoán được và dễ dò ngược. Nếu cần pseudonymization, dùng mã định danh ngẫu nhiên hoặc keyed HMAC với khóa được quản lý, đồng thời giới hạn khả năng liên kết.

## Yêu cầu truy cập và vòng đời quyền

Quyền vận hành cần có vòng đời tương tự credential:

```mermaid
flowchart TD
    A[Phát sinh nhiệm vụ hoặc ticket] --> B[Yêu cầu quyền và nêu mục đích]
    B --> C[Đánh giá actor, tenant, tài nguyên và trường]
    C --> D{Đủ điều kiện?}
    D -- Không --> E[Từ chối và ghi audit]
    D -- Có --> F{Cần phê duyệt?}
    F -- Có --> G[Người có thẩm quyền phê duyệt]
    F -- Không --> H[Cấp quyền giới hạn]
    G --> H
    H --> I[Truy cập và ghi audit]
    I --> J[Hết hạn hoặc đóng ticket]
    J --> K[Thu hồi quyền và rà soát]
```

Quy trình quản trị quyền nên gồm:

1. **Yêu cầu:** ghi rõ mục đích, dữ liệu, hành động, tenant, ticket và thời lượng.
2. **Phê duyệt:** xác định người phê duyệt theo mức nhạy cảm và tách nhiệm vụ.
3. **Cấp:** tạo quyền có phạm vi và thời hạn cụ thể.
4. **Sử dụng:** kiểm tra quyền tại server cho từng request.
5. **Giám sát:** phát hiện truy cập bất thường, export lớn hoặc truy cập ngoài giờ/phạm vi.
6. **Thu hồi:** hết hạn tự động, đóng ticket, đổi vai trò, nghỉ việc hoặc sự cố.
7. **Rà soát:** định kỳ kiểm tra quyền thường trực, tài khoản không hoạt động và ngoại lệ.

## Ví dụ: xử lý ticket người dùng không nhận được email xác minh

Một nhân viên hỗ trợ nhận ticket từ người dùng báo không nhận được email xác minh.

Thiết kế không cần cho nhân viên xem toàn bộ hồ sơ hoặc token xác minh:

1. Nhân viên đăng nhập vào support console bằng danh tính cá nhân và MFA.
2. Ticket được gắn với account reference và tenant cụ thể.
3. API kiểm tra nhân viên có assignment tới tenant và ticket còn mở.
4. Giao diện hiển thị tên rút gọn, email đã masking và trạng thái email verification.
5. Nhân viên có thể kích hoạt gửi lại email qua thao tác server-side được phép; không đọc mã xác minh hoặc link chứa token.
6. Hệ thống ghi audit: actor, ticket, account reference, action `verification_email.resend`, kết quả và thời điểm.
7. Khi ticket đóng, quyền tạm thời hết hiệu lực.

Nếu cần mở đầy đủ email để đối chiếu, nhân viên gửi yêu cầu field-level access có lý do; policy có thể yêu cầu phê duyệt hoặc xác minh bổ sung. Mọi lần mở dữ liệu đều được audit.

## Ví dụ: điều tra đăng nhập đáng ngờ

Nhóm security điều tra một tài khoản có nhiều lần đăng nhập thất bại. Họ cần xem sự kiện, thiết bị, IP và phiên liên quan, nhưng không cần xem mật khẩu, refresh token hoặc toàn bộ nội dung hồ sơ.

Quy trình:

1. Mở incident và xác định account reference/tenant.
2. Cấp quyền JIT cho `security_analyst` trong thời gian điều tra.
3. API trả lịch sử đăng nhập và session metadata theo cửa sổ thời gian của incident.
4. Email/phone được masking; credential và token thô không được trả.
5. Nếu cần kết thúc phiên, analyst dùng action `session.revoke` theo phạm vi đã phê duyệt.
6. Audit ghi các phiên bị thu hồi và policy decision.
7. Khi incident đóng, quyền JIT bị thu hồi và kết quả điều tra được lưu theo retention policy.

## Các lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Cách xử lý |
|---|---|---|
| Coi consent `profile` là quyền cho nhân viên xem hồ sơ | Nhầm quyền client với quyền nội bộ. | Tách client authorization, user authorization và staff access. |
| Cấp quyền toàn tenant cho support agent | Nhân viên có thể xem dữ liệu ngoài assignment. | Ràng buộc tenant, ticket và resource tại server. |
| Chỉ ẩn field trên giao diện | API vẫn có thể trả dữ liệu thô. | Field-level authorization ở backend và chỉ trả field được phép. |
| Cấp quyền nhạy cảm thường trực | Tăng nguy cơ lạm dụng và khó truy vết mục đích. | Dùng JIT, thời hạn và phê duyệt phù hợp. |
| Dùng tài khoản hỗ trợ chung | Không xác định được cá nhân thực hiện hành động. | Danh tính riêng, MFA và audit theo actor. |
| Cho nhân viên xem token/secret thô | Credential có thể bị sao chép và sử dụng trái phép. | Cung cấp thao tác revoke/rotate mà không hiển thị secret. |
| Log toàn bộ ID token hoặc UserInfo response | Tăng bề mặt lộ dữ liệu cá nhân và credential. | Redact, giảm dữ liệu và giới hạn quyền log. |
| Dùng email làm khóa audit duy nhất | Email thay đổi hoặc trùng; liên kết sai hồ sơ. | Dùng internal reference và issuer-scoped subject khi phù hợp. |
| Không hết hạn quyền tạm thời | Quyền JIT trở thành quyền thường trực. | Tự động expiry và rà soát định kỳ. |
| Break-glass không có hậu kiểm | Cơ chế khẩn cấp có thể bị lạm dụng. | Ghi incident, cảnh báo, phê duyệt/hậu kiểm độc lập và thu hồi. |
| Hash email không khóa rồi coi là ẩn danh | Có thể dò ngược bằng dictionary. | Dùng pseudonymous ID hoặc keyed HMAC và quản lý khóa. |
| Chỉ audit lần đọc dữ liệu, không audit export/thay đổi | Không đủ bằng chứng về việc sử dụng dữ liệu. | Audit read, export, update, revoke, deny và administrative actions. |

## Checklist phân quyền dữ liệu nhận dạng

- Dữ liệu có được phân loại theo độ nhạy, mục đích và vòng đời không?
- Có phân biệt quyền của client, quyền của người dùng và quyền vận hành nội bộ không?
- Mỗi vai trò có tập permission nhỏ, có chủ sở hữu và được rà soát không?
- Quyền có giới hạn theo tenant, tài nguyên, hành động và trường dữ liệu không?
- API có kiểm tra policy server-side trên mỗi request không?
- Field nhạy cảm có được mask hoặc loại khỏi response khi không cần không?
- Quyền nhạy cảm có thể được cấp JIT, có thời hạn và phê duyệt phù hợp không?
- Break-glass có lý do, incident ID, MFA, cảnh báo, audit và hậu kiểm không?
- Nhân viên có thể thực hiện thao tác mà không nhìn thấy token/secret thô không?
- Audit có ghi actor, purpose, resource reference, action, decision và timestamp không?
- Log/trace/metric có loại bỏ token, credential và dữ liệu cá nhân không cần thiết không?
- Có retention, xóa, hạn chế truy cập và quy trình xử lý log bị lộ không?
- Quyền có tự thu hồi khi ticket đóng, hết hạn, đổi vai trò hoặc nghỉ việc không?
- Có giám sát truy cập bất thường, export lớn và hành vi vượt phạm vi không?

## Tự kiểm tra

1. Vì sao `sub` vẫn cần được bảo vệ dù không trực tiếp chứa tên hoặc email?
2. Consent scope `profile email` khác quyền nội bộ của nhân viên hỗ trợ như thế nào?
3. RBAC và ABAC có thể phối hợp ra sao để giới hạn truy cập hồ sơ theo tenant và ticket?
4. Vì sao masking ở giao diện không đủ nếu API vẫn trả dữ liệu thô?
5. JIT access cần có những bước nào và vì sao quyền phải tự hết hạn?
6. Break-glass khác tài khoản quản trị dùng chung như thế nào?
7. Audit event nên lưu những metadata nào và cần tránh lưu giá trị gì?
8. Vì sao hash email không khóa không phải lúc nào cũng ẩn danh?
9. Làm thế nào để nhân viên hỗ trợ gửi lại email xác minh mà không xem token hoặc mã xác minh?
10. Khi một nhân viên chuyển nhóm hoặc nghỉ việc, hệ thống cần xử lý vòng đời quyền ra sao?

Phân quyền dữ liệu nhận dạng trong vận hành cần gắn quyền với đúng người, mục đích, tài nguyên, trường dữ liệu và thời hạn. Hãy tách quyền client khỏi quyền nhân viên nội bộ, kiểm tra policy ở server, cấp quyền nhạy cảm đúng lúc, ghi audit có kiểm soát và không để token/credential thô xuất hiện trong công cụ hỗ trợ. Cách làm này giúp tổ chức xử lý công việc vận hành mà vẫn giảm khả năng truy cập quá mức và rò rỉ dữ liệu cá nhân.
