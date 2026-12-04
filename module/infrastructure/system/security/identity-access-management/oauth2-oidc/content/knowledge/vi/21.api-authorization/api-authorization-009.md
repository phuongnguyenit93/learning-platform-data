# Kiểm tra quyền theo từng yêu cầu nhạy cảm

Một access token hợp lệ chỉ cho biết request đến từ client/chủ thể được Authorization Server cấp token và token còn đáp ứng các điều kiện xác minh. Scope hoặc app permission cho biết phạm vi chức năng được cấp. Những thông tin đó chưa đủ để cho phép mọi thao tác nhạy cảm. Trước mỗi yêu cầu có thể làm lộ dữ liệu, thay đổi trạng thái, chuyển tiền, phê duyệt, xóa hoặc thay đổi cấu hình bảo mật, Resource Server phải đánh giá lại quyền trên hành động và tài nguyên cụ thể theo chính sách hiện hành.

Không được suy ra quyền từ việc người dùng đã đăng nhập, đã mở được trang, đã xem được bản ghi trước đó hoặc đã thực hiện thành công một thao tác khác. Giao diện có thể ẩn nút, nhưng API vẫn phải kiểm tra độc lập. Quyền có thể thay đổi giữa hai request do membership bị thu hồi, tài nguyên đổi chủ, giao dịch bị khóa, hạn mức thay đổi hoặc quản trị viên cập nhật policy.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module tập trung phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. Vì sao phải kiểm tra lại ở từng request?

Xác thực trả lời câu hỏi “ai đang gọi?”. Phân quyền trả lời “chủ thể này có được thực hiện hành động này trên tài nguyên này, trong trạng thái hiện tại hay không?”. Hai câu hỏi liên quan nhưng không thể thay thế nhau.

Ví dụ một nhân viên có access token hợp lệ với scope `payments.approve`. Buổi sáng, nhân viên được giao phê duyệt khoản thanh toán 8 triệu đồng. Buổi chiều, quản trị viên gỡ nhân viên khỏi nhóm phê duyệt hoặc giao dịch bị bộ phận kiểm soát đóng băng. Token có thể vẫn chưa hết hạn, nhưng request phê duyệt mới phải bị từ chối vì chính sách hiện tại đã thay đổi.

Một số tình huống cần đánh giá lại quyền ở mỗi request:

- Đọc hồ sơ nhạy cảm, dữ liệu tài chính, hồ sơ nhân sự hoặc dữ liệu sức khỏe.
- Tạo, sửa, xóa, chia sẻ, tải xuống hoặc xuất hàng loạt dữ liệu.
- Phê duyệt giao dịch, hoàn tiền, thanh toán, chuyển tiền hoặc thay đổi hạn mức.
- Thay đổi vai trò, thành viên, quyền truy cập, khóa bảo mật hoặc cấu hình tenant.
- Thực hiện thao tác quản trị, impersonation, cấp credential hoặc tạo API key.
- Gọi endpoint batch, webhook hoặc tác vụ nền có thể thay đổi nhiều tài nguyên.

Việc một request trước đó đã được cho phép không tạo ra quyền vĩnh viễn cho request tiếp theo. Mỗi request phải được đánh giá dựa trên principal, action, resource và environment hiện tại.

## 2. Phân biệt kiểm tra token và quyết định phân quyền

Resource Server cần thực hiện nhiều lớp kiểm tra:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Xác minh token | Token có được phát hành bởi issuer tin cậy, còn hạn và đúng audience không? | Chữ ký/introspection, `iss`, `aud`, `exp`, token profile. |
| Xác định principal | Request đại diện cho user hay workload nào? | Subject `(iss, sub)`, client/workload identity đã xác minh. |
| Quyền chức năng | Chủ thể có scope/permission cho thao tác này không? | `payments.approve` hoặc app permission đã được cấp. |
| Quyền tài nguyên | Chủ thể có quyền trên đúng giao dịch/hồ sơ/tenant không? | Người phê duyệt được phân công cho transaction cụ thể. |
| Chính sách thời điểm | Trạng thái và điều kiện hiện tại có cho phép không? | Giao dịch chưa bị khóa, hạn mức còn đủ, thời gian phê duyệt hợp lệ. |
| Xác thực tăng cường | Thao tác có yêu cầu xác thực gần đây hoặc assurance level cao hơn không? | Yêu cầu xác thực lại/MFA theo policy. |

Access token hợp lệ là điều kiện cần để tiếp tục, không phải quyết định cuối cùng. Scope là giới hạn quyền ở mức API/chức năng; policy của ứng dụng mới xác định quyền trên từng tài nguyên và hành động cụ thể.

Không dùng ID token để gọi API hoặc thay thế access token. ID token phục vụ OIDC client xác minh kết quả xác thực; API phải nhận access token đúng audience/resource và xác minh theo token profile của mình.

## 3. Mô hình quyết định: subject, action, resource và context

Một quyết định phân quyền nên được diễn đạt bằng bốn thành phần:

- **Subject (chủ thể):** user hoặc workload đã được xác minh, cùng thuộc tính cần thiết như tenant, nhóm, vai trò và trạng thái tài khoản.
- **Action (hành động):** đọc, tạo, cập nhật, xóa, phê duyệt, hoàn tiền, xuất dữ liệu, thay đổi cấu hình hoặc hành động cụ thể khác.
- **Resource (tài nguyên):** đối tượng đích, chủ sở hữu, tenant, trạng thái, giá trị và quan hệ nghiệp vụ.
- **Environment/context (ngữ cảnh):** thời điểm, thiết bị, mức rủi ro, vị trí theo chính sách, kênh truy cập, trạng thái phiên và các điều kiện vận hành.

Ví dụ quyết định phê duyệt thanh toán:

```json
{
  "subject": {
    "type": "user",
    "issuer": "https://login.example.test",
    "sub": "user-4821",
    "tenant": "tenant-vn-01",
    "roles": ["PaymentApprover"]
  },
  "action": "payment.approve",
  "resource": {
    "type": "payment",
    "id": "PAY-2048",
    "tenant": "tenant-vn-01",
    "amount": 8000000,
    "currency": "VND",
    "status": "PENDING_APPROVAL"
  },
  "context": {
    "channel": "web",
    "risk": "normal",
    "requested_at": "2026-12-04T10:15:00Z"
  }
}
```

Policy có thể cho phép thao tác chỉ khi chủ thể thuộc đúng tenant, có vai trò phê duyệt còn hiệu lực, được phân công cho giao dịch, giao dịch vẫn ở trạng thái chờ, số tiền nằm trong hạn mức và không vi phạm nguyên tắc phân tách nhiệm vụ.

## 4. PEP và PDP: thực thi và quyết định chính sách

Trong kiến trúc kiểm soát truy cập:

- **Policy Enforcement Point (PEP)** nằm trên đường xử lý request và bắt buộc thực thi kết quả cho phép/từ chối.
- **Policy Decision Point (PDP)** đánh giá policy dựa trên subject, action, resource và context rồi trả quyết định.
- **Policy Information Point (PIP)** cung cấp thuộc tính cần thiết như membership, trạng thái tài nguyên, hạn mức hoặc risk signal.

PEP có thể nằm trong API gateway, middleware hoặc ngay trong service. PDP có thể là policy engine tập trung hoặc logic policy được triển khai trong service. Dù kiến trúc nào, mọi đường đi đến thao tác nhạy cảm phải đi qua enforcement point đáng tin cậy.

```mermaid
flowchart LR
    C[Client] -->|Access token + request| PEP[PEP tại API]
    PEP --> TV[Token validation]
    TV -->|Principal đã xác minh| PDP[PDP / Policy engine]
    PIP[PIP: membership, resource state, limits, risk] --> PDP
    PDP -->|ALLOW / DENY / STEP-UP| PEP
    PEP -->|ALLOW| S[Thực hiện thao tác]
    PEP -->|DENY| R[Từ chối]
    PEP -->|STEP-UP| U[Yêu cầu xác thực tăng cường]
```

PEP không được bỏ qua PDP khi PDP chậm hoặc không khả dụng đối với thao tác nhạy cảm. Chính sách mặc định là deny-by-default: chỉ cho phép khi có quyết định ALLOW rõ ràng. Không có quyết định, thiếu thuộc tính bắt buộc hoặc lỗi kiểm tra đều không được xem là cho phép.

## 5. Quy trình kiểm tra cho mỗi request nhạy cảm

Một quy trình tổng quát:

1. Nhận access token qua kênh được API hỗ trợ, thường là `Authorization: Bearer`.
2. Xác minh token theo profile tin cậy: chữ ký hoặc introspection, issuer, audience, thời hạn, loại token và các claim bắt buộc.
3. Xác định principal và client/workload từ dữ liệu đã xác minh; không lấy danh tính từ header hoặc body tùy ý.
4. Xác định action từ route và phương thức HTTP; không cho client tự chọn action để vượt qua policy.
5. Tải resource trong phạm vi tenant/partition phù hợp và kiểm tra quan hệ cần thiết.
6. Kiểm tra scope/app permission cho chức năng.
7. Đọc trạng thái và thuộc tính hiện tại từ nguồn dữ liệu có thẩm quyền.
8. Đánh giá policy theo subject, action, resource và context.
9. Nếu policy yêu cầu step-up, tạm dừng thao tác và yêu cầu luồng xác thực tăng cường.
10. Ngay trước side effect, kiểm tra lại điều kiện có thể thay đổi và thực hiện mutation trong transaction phù hợp.
11. Ghi audit event an toàn, rồi trả kết quả.

Không chỉ kiểm tra quyền khi người dùng tải trang hoặc lấy danh sách. API phải kiểm tra tại điểm thực thi hành động, vì client có thể gọi endpoint trực tiếp mà không đi qua giao diện.

## 6. Những thao tác nào cần step-up authentication?

Một số thao tác có thể yêu cầu mức xác thực mạnh hơn phiên hiện tại. Đây thường được gọi là step-up authentication hoặc reauthentication. Ví dụ:

- Phê duyệt thanh toán vượt hạn mức thông thường.
- Thay đổi tài khoản nhận tiền hoặc thông tin thanh toán.
- Tạo, tải xuống hoặc chia sẻ dữ liệu nhạy cảm trên diện rộng.
- Thêm quản trị viên, thay đổi role hoặc cấp credential mới.
- Tắt MFA, thay đổi phương thức xác thực hoặc thay đổi recovery information.
- Xóa tenant, khóa tài khoản hoặc thực hiện hành động không thể đảo ngược.

Step-up không phải là một scope mới. Nó là yêu cầu về mức độ hoặc độ mới của bằng chứng xác thực trước khi cho phép hành động. Client có thể cần khởi tạo OIDC authorization request mới với tham số phù hợp theo provider, sau đó nhận kết quả xác thực mới và tiếp tục request theo cơ chế được thiết kế.

### Các tín hiệu OIDC thường gặp

| Claim/tham số | Ý nghĩa | Lưu ý |
|---|---|---|
| `auth_time` | Thời điểm người dùng được xác thực gần nhất theo issuer. | Chỉ dùng sau khi xác minh ID token hoặc token profile mang claim này; so sánh với yêu cầu freshness của policy. |
| `max_age` | Tham số authorization request yêu cầu lần xác thực không cũ hơn khoảng thời gian chỉ định. | OP có thể yêu cầu xác thực lại; khi dùng, client cần kiểm tra `auth_time` theo OIDC. |
| `acr` | Authentication Context Class Reference, biểu thị ngữ cảnh/mức xác thực theo quy ước issuer. | Ý nghĩa giá trị phải được thống nhất với OP; không có một mapping phổ quát cho mọi issuer. |
| `amr` | Authentication Methods References, mô tả phương thức xác thực được sử dụng theo profile/issuer. | Không tự suy ra mức bảo đảm chỉ từ tên như `mfa`; cần policy và semantics đã thỏa thuận. |
| `prompt=login` | Yêu cầu OP thực hiện tương tác đăng nhập theo OIDC. | Không bảo đảm phương thức cụ thể; OP áp dụng chính sách xác thực của mình. |
| `acr_values` | Gợi ý/yêu cầu ngữ cảnh xác thực theo profile OIDC/provider. | Hỗ trợ và thứ tự ưu tiên phụ thuộc OP; phải kiểm tra kết quả thực tế. |

Không tin claim `acr`, `amr` hoặc `auth_time` từ token chưa xác minh. Cũng không được giả định hai issuer dùng cùng một chuỗi `acr` có ý nghĩa giống nhau. Ứng dụng cần cấu hình rõ các mức assurance mà provider cam kết và kiểm thử mapping đó.

## 7. Quy trình step-up cho một giao dịch nhạy cảm

Ví dụ người dùng muốn phê duyệt khoản thanh toán 80 triệu đồng:

1. Client gửi request phê duyệt với access token hợp lệ.
2. API xác minh token và kiểm tra quyền chức năng/object-level.
3. Policy xác định giao dịch vượt ngưỡng nên cần xác thực gần đây ở mức assurance cao hơn.
4. API không thực hiện phê duyệt; trả phản hồi cho biết cần step-up theo hợp đồng ứng dụng.
5. Client khởi tạo OIDC authorization request mới, dùng `state`, PKCE và yêu cầu `max_age`/`acr_values` phù hợp với OP.
6. Người dùng hoàn tất xác thực tăng cường tại OP.
7. Client xác minh authorization response và ID token mới; kiểm tra `auth_time`, `acr` và các điều kiện đã thỏa thuận.
8. Client tiếp tục yêu cầu phê duyệt với access token phù hợp theo kiến trúc, có thể cần token mới nếu policy/token profile yêu cầu.
9. API đánh giá lại toàn bộ quyền, trạng thái giao dịch và step-up evidence; không chỉ tin rằng client đã quay lại từ trang đăng nhập.
10. API thực hiện thao tác trong transaction, ghi audit event và trả kết quả.

Không gửi ID token thay access token đến Resource Server. Nếu API cần xác minh mức xác thực, thiết kế phải xác định cách đưa assurance evidence đến API một cách đáng tin cậy, ví dụ access token mới có claim theo profile đã thống nhất hoặc một BFF/session server đã xác minh OIDC và truyền ngữ cảnh nội bộ qua kênh được bảo vệ. Không tin một header như `X-MFA: true` do client tự đặt.

## 8. Ràng buộc xác nhận với đúng giao dịch

Với thao tác tài chính hoặc thay đổi có tác động lớn, xác thực lại người dùng chưa chắc đủ. Kẻ tấn công có thể thay đổi dữ liệu giao dịch giữa lúc người dùng xem và lúc xác nhận. Cần ràng buộc xác nhận với nội dung giao dịch cụ thể.

Ví dụ trước khi xác nhận chuyển tiền, giao diện hiển thị:

- Tài khoản nguồn.
- Người nhận và tài khoản nhận.
- Số tiền và loại tiền.
- Phí, thời điểm hoặc lịch chuyển.
- Mã tham chiếu giao dịch.

Server tạo transaction challenge gắn với dữ liệu đã chuẩn hóa, người dùng, phiên, thời hạn và nonce một lần. Sau khi người dùng xác nhận/step-up, server kiểm tra challenge vẫn khớp với transaction đang chờ. Nếu người nhận hoặc số tiền thay đổi, challenge phải mất hiệu lực và cần xác nhận lại.

Không chỉ ký hoặc xác nhận một chuỗi chung như “Tôi đồng ý”. Xác nhận phải gắn với đúng nội dung có ý nghĩa đối với người dùng. Cách triển khai cụ thể tùy ứng dụng và phương thức xác thực, nhưng server phải là nơi giữ trạng thái giao dịch có thẩm quyền.

## 9. Kiểm tra lại ngay trước side effect: tránh TOCTOU

TOCTOU (Time-of-check to time-of-use) xảy ra khi quyền hoặc trạng thái được kiểm tra tại một thời điểm nhưng thay đổi trước lúc thao tác thực sự được thực hiện.

Ví dụ:

1. API kiểm tra An là approver của khoản thanh toán.
2. Quản trị viên gỡ An khỏi nhóm approver.
3. Request cũ tiếp tục chạy và cập nhật payment thành `APPROVED`.

Nếu hệ thống chỉ kiểm tra quyền ở đầu request, thao tác có thể thành công dù quyền đã bị thu hồi. Với thao tác nhạy cảm:

- Đọc trạng thái policy và resource gần thời điểm thực thi.
- Dùng transaction hoặc optimistic concurrency để ràng buộc kiểm tra và mutation.
- Kiểm tra version của resource/membership nếu có thể thay đổi đồng thời.
- Từ chối nếu trạng thái không còn khớp với điều kiện đã đánh giá.
- Với hệ thống phân tán, xác định rõ độ trễ nhất quán và mức rủi ro chấp nhận được.

Không phải mọi policy đều có thể khóa cùng một transaction database. Khi policy nằm ở hệ thống khác, cần xác định thời hạn hiệu lực của quyết định, cơ chế cache invalidation và cách xử lý khi policy source không khả dụng. Với thao tác không thể đảo ngược, ưu tiên kiểm tra mới và fail-closed.

## 10. Delegated và app-only trong request nhạy cảm

API phải xác định đúng ngữ cảnh của token:

### Delegated request

Ứng dụng hành động thay mặt người dùng. Quyết định cần kết hợp:

- User subject đã xác minh.
- Client được phép gọi API.
- Delegated scope đã được cấp.
- Membership/role/relationship hiện tại của user.
- Quyền trên resource và action cụ thể.
- Step-up evidence nếu thao tác yêu cầu.

Scope `payments.approve` không tự biến mọi user thành người phê duyệt mọi giao dịch. API phải kiểm tra assignment, hạn mức, tenant và quy tắc phân tách nhiệm vụ.

### App-only request

Workload hành động bằng danh tính riêng. API kiểm tra workload identity, app permission, tenant/resource được cấp và chính sách tác vụ. Không có user session để step-up theo cách đăng nhập người dùng; nếu thao tác đòi hỏi phê duyệt của con người, workload phải đi qua workflow có người phê duyệt riêng thay vì tự giả lập người dùng.

Một workload có app permission rộng không được bỏ qua giới hạn tenant, resource hoặc trạng thái. App-only permission và user role là hai loại quyền khác nhau.

## 11. Quyền có thể thay đổi dù access token chưa hết hạn

Access token thường chứa scope hoặc permission tại thời điểm cấp. Nếu role, membership, consent hoặc policy thay đổi sau đó, token JWT tự chứa có thể vẫn mang claim cũ cho đến khi hết hạn. Do đó, với thao tác nhạy cảm, không nên chỉ dựa vào snapshot permission trong token.

Các biện pháp có thể kết hợp:

- Token access có thời hạn ngắn phù hợp với rủi ro.
- Introspection hoặc policy check phía server khi cần trạng thái mới hơn.
- Đọc membership/role/resource state từ nguồn dữ liệu có thẩm quyền.
- Phát sự kiện thu hồi và invalidate cache khi grant hoặc membership thay đổi.
- Dùng version/authorization epoch để phát hiện policy đã đổi.
- Yêu cầu step-up hoặc authorization mới cho thao tác rủi ro cao.

Introspection không tự bảo đảm mọi thay đổi nghiệp vụ đã được phản ánh nếu provider cache trạng thái. API vẫn phải kiểm tra dữ liệu nghiệp vụ của chính mình. Với JWT, thu hồi refresh token không nhất thiết làm mọi access token đã phát hành mất hiệu lực tức thời; cần hiểu rõ token lifetime và revocation model của hệ thống.

## 12. Cache quyết định phân quyền có giới hạn

Cache có thể cải thiện hiệu năng, nhưng quyết định authorization cache quá lâu sẽ làm quyền đã thu hồi tiếp tục được sử dụng.

Nếu cache, cần:

- Gắn cache key với subject/workload, action, resource, tenant và policy version.
- Đặt TTL theo mức nhạy cảm; thao tác rủi ro cao có thể cần policy check trực tiếp.
- Invalidate khi membership, ownership, resource status, role hoặc grant thay đổi.
- Không chia sẻ quyết định ALLOW giữa hai user hoặc hai tenant chỉ vì cùng scope.
- Không cache lỗi/timeout của PDP thành ALLOW.
- Định nghĩa rõ hành vi khi cache miss, stale hoặc policy source unavailable.

Cache của token validation và cache của authorization decision là hai thứ khác nhau. Token có thể còn hợp lệ trong khi quyết định truy cập vào object cụ thể đã thay đổi.

## 13. Batch, export và tác vụ nền

Một endpoint batch có thể thực hiện hàng trăm thao tác trong một request. Việc kiểm tra scope một lần không đủ nếu mỗi object có quyền sở hữu hoặc trạng thái khác nhau.

- Kiểm tra từng object hoặc áp dụng query policy phía server để chỉ chọn tập object được phép.
- Xác định semantics atomic: toàn bộ batch thành công hoặc thất bại, hay cho phép kết quả từng phần; thông báo rõ cho client.
- Không xử lý object không được phép rồi chỉ ẩn khỏi response.
- Export cần kiểm tra quyền trên toàn bộ tập dữ liệu và thời điểm tạo/tải file.
- Job bất đồng bộ phải lưu principal/tenant/action/resource context an toàn và kiểm tra lại quyền theo policy hiện hành khi thực thi hoặc khi tải kết quả.
- Không truyền refresh token vào queue hoặc worker; dùng access token đúng audience hoặc workload identity.

Nếu quyền bị thu hồi sau khi job được tạo nhưng trước khi job chạy, hệ thống cần chính sách rõ ràng: hủy job, thu hẹp tập dữ liệu hoặc yêu cầu phê duyệt lại. Không mặc định quyền tại thời điểm enqueue còn hiệu lực vô thời hạn.

## 14. Idempotency và thao tác có side effect

Request nhạy cảm có thể bị gửi lại do timeout, retry mạng hoặc người dùng bấm nhiều lần. Authorization và idempotency giải quyết hai vấn đề khác nhau:

- Authorization xác định chủ thể có được thực hiện hành động hay không.
- Idempotency ngăn cùng một yêu cầu nghiệp vụ bị thực hiện lặp ngoài ý muốn.

Với thanh toán, phê duyệt hoặc tạo credential, server nên dùng idempotency key hoặc transaction ID được quản lý phía server, gắn với principal và payload đã chuẩn hóa. Không cho phép cùng một idempotency key được tái sử dụng với nội dung giao dịch khác.

Mỗi lần retry vẫn phải xác minh token và policy. Idempotency không phải cách bỏ qua authorization ở request thứ hai; server có thể trả lại kết quả đã ghi nhận nếu cùng operation đã hoàn tất và chính sách cho phép đọc kết quả đó.

## 15. Audit trail cho quyết định nhạy cảm

Audit log giúp giải thích ai đã yêu cầu hành động nào, trên tài nguyên nào, theo policy nào và kết quả ra sao. Một audit event hữu ích có thể gồm:

```json
{
  "event": "authorization_decision",
  "request_id": "req-72d1c4",
  "subject_key": "user-4821",
  "client_id": "payments-web",
  "action": "payment.approve",
  "resource_type": "payment",
  "resource_id": "PAY-2048",
  "tenant_id": "tenant-vn-01",
  "decision": "DENY",
  "reason_code": "APPROVAL_LIMIT_EXCEEDED",
  "policy_version": "payments-policy-18",
  "timestamp": "2026-12-04T10:15:00Z"
}
```

Không ghi access token, refresh token, ID token, cookie, client secret hoặc private key vào audit log. `reason_code` nên là mã nội bộ có kiểm soát, không tiết lộ chi tiết policy nhạy cảm cho client bên ngoài.

Với thao tác thành công, ghi cả quyết định authorization và kết quả nghiệp vụ; hai sự kiện này có thể khác nhau nếu transaction thất bại sau khi được cho phép. Audit log cần có kiểm soát truy cập, tính toàn vẹn, thời hạn lưu và khả năng truy vấn phù hợp.

## 16. Lỗi và hành vi fail-closed

| Tình huống | Hành vi phù hợp |
|---|---|
| Token thiếu/sai chữ ký/sai issuer hoặc audience | Từ chối xác thực, thường là `401 Unauthorized`. |
| Token hợp lệ nhưng thiếu scope/permission chức năng | Từ chối quyền, thường là `403 Forbidden`. |
| Scope đủ nhưng không có quyền trên object | Từ chối; có thể dùng `404` theo anti-enumeration policy. |
| Membership hoặc resource state không đọc được | Không cho phép thao tác nhạy cảm; trả lỗi tạm thời phù hợp và ghi nhận sự cố. |
| PDP timeout hoặc policy không xác định | Fail-closed cho hành động nhạy cảm; không mặc định ALLOW. |
| Cần step-up | Không thực hiện side effect; trả challenge/response theo hợp đồng ứng dụng để client khởi tạo xác thực tăng cường. |
| Step-up evidence cũ hoặc không đạt mức yêu cầu | Từ chối và yêu cầu xác thực lại theo policy. |
| Resource thay đổi sau khi policy check | Dùng version/transaction để phát hiện; từ chối hoặc đánh giá lại. |
| Người dùng bị gỡ quyền trong lúc xử lý | Kiểm tra lại trước commit hoặc dùng cơ chế đồng bộ policy phù hợp. |

Fail-closed không có nghĩa mọi lỗi đều trả 403. Lỗi hạ tầng có thể cần `503` hoặc mã lỗi tạm thời; điều quan trọng là không thực hiện thao tác khi chưa có quyết định ALLOW đáng tin cậy.

## 17. Ví dụ pseudocode kiểm tra quyền trước khi phê duyệt

```text
function approvePayment(request):
    token = validateAccessToken(request.authorizationHeader)
    if token.invalid or token.audience != paymentsApi:
        return 401

    principal = resolvePrincipal(token)
    if not tokenHasScope(token, "payments.approve"):
        return 403

    payment = loadPayment(request.paymentId)
    if payment is missing:
        return 404

    decision = policy.evaluate(
        subject = principal,
        action = "payment.approve",
        resource = payment,
        context = currentRiskAndSessionContext
    )

    if decision == DENY:
        audit(DENY, principal, payment, decision.reason)
        return 403

    if decision == STEP_UP:
        return stepUpRequired(decision.requirements)

    begin transaction
        currentPayment = loadPaymentForUpdate(payment.id)
        currentMembership = loadCurrentApproverMembership(principal)
        if currentPayment.version != payment.version:
            rollback
            return 409
        if not policy.recheck(principal, "payment.approve", currentPayment,
                              currentMembership, now):
            rollback
            return 403
        if currentPayment.status != "PENDING_APPROVAL":
            rollback
            return 409
        markApproved(currentPayment, principal)
        writeAuditEvent(...)
    commit

    return 200
```

Đây là pseudocode minh họa. Hệ thống thực tế cần thiết kế transaction, locking, policy service và audit phù hợp với kiến trúc dữ liệu. Không nên giữ database transaction mở trong lúc chờ người dùng hoàn tất step-up; sau step-up phải tạo request/continuation an toàn và đánh giá lại policy trước khi commit.

## 18. Ma trận kiểm thử

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Token hợp lệ, scope đủ, user được phân công và resource ở trạng thái cho phép | Cho phép đúng thao tác. |
| Token hợp lệ nhưng thiếu scope | Từ chối trước khi thực hiện side effect. |
| Scope đủ nhưng user bị gỡ khỏi nhóm phê duyệt | Từ chối theo membership hiện tại. |
| Token chưa hết hạn nhưng tài khoản bị khóa | Từ chối theo trạng thái tài khoản/policy hiện hành. |
| Giao dịch vượt hạn mức yêu cầu step-up | Không thực hiện; yêu cầu xác thực tăng cường. |
| Step-up hoàn tất nhưng `auth_time` quá cũ | Từ chối hoặc yêu cầu xác thực lại theo policy. |
| `acr` không nằm trong mức được chấp nhận | Không cho phép thao tác nhạy cảm. |
| Client gửi header giả `X-MFA: true` | Bỏ qua header không tin cậy; không coi là step-up evidence. |
| Người nhận/số tiền đổi sau khi user xác nhận | Challenge không còn khớp; yêu cầu xác nhận lại. |
| Resource đổi trạng thái giữa policy check và commit | Transaction/version check phát hiện và từ chối. |
| PDP timeout | Không thực hiện side effect; fail-closed. |
| Hai request approve đồng thời | Chỉ một request chuyển trạng thái thành công theo concurrency policy. |
| Retry cùng idempotency key và payload | Không thực hiện giao dịch lần hai; trả kết quả phù hợp. |
| Cùng idempotency key nhưng payload khác | Từ chối do key conflict. |
| App-only workload không được gán resource/tenant | Từ chối dù app permission ở mức API hợp lệ. |
| Batch chứa object được phép và không được phép | Kết quả tuân theo semantics atomic/partial đã công bố; không rò object bị cấm. |
| Quyền bị thu hồi trong lúc background job chờ chạy | Job bị hủy/đánh giá lại theo policy; không dùng quyền cũ vô thời hạn. |
| Audit log được kiểm tra | Có subject/action/resource/decision/policy version; không có token hoặc secret. |

## 19. Checklist triển khai

- [ ] Mỗi endpoint nhạy cảm có action rõ ràng và policy riêng.
- [ ] API xác minh access token, issuer, audience, thời hạn và token profile.
- [ ] Scope/app permission chỉ được xem là quyền chức năng ban đầu.
- [ ] Principal, tenant, resource state và quan hệ được lấy từ nguồn tin cậy.
- [ ] Kiểm tra quyền tại API/server, không dựa vào nút hoặc route bị ẩn trên UI.
- [ ] Có deny-by-default và fail-closed khi policy không xác định.
- [ ] Thao tác rủi ro cao có tiêu chí step-up rõ ràng.
- [ ] `auth_time`, `acr`, `amr` chỉ được dùng sau xác minh và theo mapping provider đã thỏa thuận.
- [ ] Xác nhận giao dịch được ràng buộc với đúng người nhận, số tiền và dữ liệu nghiệp vụ.
- [ ] Kiểm tra lại trạng thái ngay trước side effect; dùng transaction/version để giảm TOCTOU.
- [ ] Batch/export/background job có policy và semantics riêng.
- [ ] Retry có idempotency phù hợp; vẫn kiểm tra authorization ở mỗi request.
- [ ] Cache authorization có TTL/invalidation theo mức nhạy cảm.
- [ ] Audit log ghi quyết định nhưng không ghi token hoặc secret.
- [ ] Có test cho revoke quyền, step-up, race condition, PDP outage và token còn hạn nhưng policy đã đổi.

## 20. Ghi nhớ

Kiểm tra quyền theo từng yêu cầu nhạy cảm nghĩa là mỗi request phải được đánh giá lại dựa trên principal, action, resource và context hiện tại. Xác minh access token và scope chỉ là lớp đầu; API còn phải kiểm tra tenant, membership, ownership, trạng thái tài nguyên, hạn mức và quy tắc nghiệp vụ. Với thao tác rủi ro cao, có thể yêu cầu step-up bằng OIDC `max_age`, `acr_values` hoặc policy tương ứng, nhưng phải xác minh bằng chứng và ràng buộc xác nhận với đúng giao dịch. Kiểm tra lại ngay trước side effect để giảm TOCTOU, dùng transaction/version, idempotency cho retry và fail-closed khi policy không xác định. Không dựa vào UI, claim cũ trong token, header do client tự đặt hoặc quyết định cache quá lâu. Ghi audit trail đủ để điều tra mà không lưu token/secret.

## Tài liệu chuẩn tham khảo

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, Access Token Scope và grant authorization.
- RFC 6750 — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*.
- RFC 7662 — *OAuth 2.0 Token Introspection*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OpenID Connect Core 1.0 — Authentication Request, `max_age`, `auth_time`, `acr` và `amr`.
- OWASP API Security Top 10 — Broken Object Level Authorization và Broken Function Level Authorization.
- NIST SP 800-63B — Digital Identity Guidelines: Authentication and Authenticator Management.
