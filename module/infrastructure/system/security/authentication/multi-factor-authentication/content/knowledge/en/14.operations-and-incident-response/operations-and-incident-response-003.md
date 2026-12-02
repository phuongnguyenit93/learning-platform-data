# Phát hiện đăng ký bất thường, yêu cầu dồn dập và thay đổi yếu tố đáng ngờ

Hệ thống xác thực đa yếu tố (Multi-Factor Authentication, **MFA**) có thể chặn một người chỉ biết mật khẩu, nhưng vẫn gặp rủi ro khi kẻ tấn công **đăng ký phương tiện của mình vào tài khoản nạn nhân**, gửi hàng chục yêu cầu xác nhận khiến người dùng bấm nhầm, hoặc lợi dụng quy trình khôi phục để **xóa yếu tố đang bảo vệ tài khoản**.

Những hành động này thường để lại tín hiệu ở nhiều nơi: dịch vụ đăng nhập, danh mục authenticator, hệ thống gửi mã hoặc push, công cụ hỗ trợ và nhật ký quản lý phiên. Muốn phát hiện sớm phải **ghép đúng các sự kiện**, hiểu diễn biến bình thường của người dùng và chuyển cảnh báo thành phản ứng có kiểm soát.

Bài học thuộc chương **Vận hành và ứng phó sự cố** của học phần bảo mật tổng quát về MFA. Nội dung tập trung vào **phát hiện và xử lý ba nhóm hành vi**: đăng ký yếu tố bất thường, yêu cầu xác thực/gửi mã dồn dập và thay đổi yếu tố đáng ngờ. Đây là kiến thức không phụ thuộc ngôn ngữ lập trình, sản phẩm IdP hay nền tảng giám sát cụ thể.

**Mục tiêu học tập**

Sau bài học, bạn có thể:

1. Xác định nguồn dữ liệu và những trường sự kiện cần có để theo dõi vòng đời MFA.
2. Phân biệt **yêu cầu đăng ký** với **credential đã kích hoạt**, và **yêu cầu push đã gửi** với **người dùng đã phê duyệt**.
3. Xây dựng quy tắc phát hiện theo **tần suất, chuỗi hành động và sự thay đổi bối cảnh**, thay vì chỉ chặn một IP.
4. Phân biệt hoạt động bất thường nhưng hợp lệ với dấu hiệu chiếm tài khoản, push fatigue hoặc lạm dụng recovery.
5. Thiết lập quy trình đánh giá, hạn chế rủi ro, thu hồi credential và khôi phục tài khoản đúng chủ.
6. Kiểm thử hiệu quả cảnh báo, đo chất lượng phát hiện và bảo vệ quyền riêng tư trong quá trình vận hành.

## 1. Phạm vi: ba kiểu bất thường khác nhau

| Nhóm | Ví dụ | Rủi ro trọng tâm |
| --- | --- | --- |
| **Đăng ký bất thường (suspicious enrollment)** | Một passkey mới được thêm sau đăng nhập lạ; đăng ký nhiều phương tiện trong thời gian ngắn | Đối thủ thiết lập đường đăng nhập bền vững |
| **Yêu cầu dồn dập (request flooding)** | Nhiều push approval, SMS OTP, cuộc gọi hoặc lần thử mã liên tiếp | Push fatigue, quấy rối, đoán mã, tiêu tốn tài nguyên |
| **Thay đổi yếu tố đáng ngờ (suspicious factor change)** | Xóa khóa bảo mật cuối cùng, đổi số recovery, thay TOTP sau reset MFA | Hạ cấp bảo vệ hoặc chuyển quyền kiểm soát sang đối thủ |

Ba nhóm có thể xuất hiện **cùng nhau**. Ví dụ: nhiều lần yêu cầu push bị từ chối → một lần phê duyệt bất thường → đăng ký phương tiện mới → thu hồi phương tiện cũ. Một cảnh báo đứng riêng có thể ít chắc chắn, nhưng **chuỗi sự kiện có cùng tài khoản và thời gian** đáng được ưu tiên điều tra.

**Bất thường không đồng nghĩa đã bị tấn công.** Người dùng đổi điện thoại, nhận SMS chậm, đăng ký hai khóa dự phòng hoặc bộ phận CNTT triển khai MFA diện rộng cũng có thể tạo tín hiệu tương tự. Mục tiêu của vận hành là **đưa sự kiện tới đúng mức kiểm tra**, không khóa oan tất cả hoạt động khác thường.

## 2. Tài sản và câu hỏi mà hệ thống phát hiện phải trả lời

Một hệ thống phát hiện có ích cần xác định rõ:

- **Tài khoản nào?** Bao gồm định danh tài khoản và tenant/issuer nếu có nhiều tổ chức.
- **Hành động gì?** Bắt đầu đăng ký, xác minh phương tiện, kích hoạt, đổi tên, tạm khóa, thu hồi, thay kênh hay phục hồi?
- **Khi nào?** Thời điểm sự kiện thực sự xảy ra ở dịch vụ; không nhầm với lúc log đến hệ thống giám sát.
- **Từ ngữ cảnh nào?** Phiên, thiết bị, nguồn mạng, loại authenticator, ứng dụng đích, mức xác thực và nguồn thực hiện.
- **Bằng chứng nào đã được kiểm tra?** Có xác thực lại/step-up, xác minh quyền kiểm soát phương tiện mới và phê duyệt recovery không?
- **Kết quả là gì?** Yêu cầu bị từ chối, còn chờ, đã hoàn tất hay đã có hiệu lực ở verifier?
- **Có gì bất thường so với chính tài khoản hoặc nhóm tương ứng?**
- **Cần làm gì ngay?** Đơn thuần ghi nhận, cảnh báo người dùng, hạn chế hành động nhạy cảm hay kích hoạt quy trình ứng phó?

Không nên thiết kế hệ thống chỉ trả lời câu “Có ai bấm nút Thêm MFA không?”. **Nút được bấm chưa đồng nghĩa authenticator đã được gắn và có khả năng đăng nhập.**

## 3. Nguồn telemetry và mức đáng tin của dữ liệu

| Nguồn | Sự kiện hoặc thuộc tính hữu ích | Giới hạn cần nhớ |
| --- | --- | --- |
| **IdP/verifier** | MFA challenge, kết quả xác minh, đăng nhập thành công/thất bại, credential được chấp nhận | Không luôn biết chính xác thiết bị vật lý đã tạo mã TOTP |
| **Dịch vụ đăng ký yếu tố** | Enrollment started, proof verified, activated, suspended, revoked | Sự kiện “started” chưa tạo credential đang hoạt động |
| **Dịch vụ phiên** | Phiên mới, xác thực lại, thay session, thu hồi, thiết bị/bối cảnh truy cập | User-Agent hoặc tên thiết bị có thể bị giả |
| **Gateway SMS/thoại/email** | Yêu cầu gửi, gateway chấp nhận, lỗi vận chuyển, chi phí | “Sent” không chứng minh người dùng đã nhận hoặc đọc |
| **Dịch vụ push** | Push requested, delivered (nếu biết), approved, denied, expired | Callback lặp hoặc đến muộn phải được xử lý theo challenge |
| **Helpdesk/recovery** | Case created, evidence checked, approved, reset executed | Ticket “đã đóng” chưa chứng minh verifier đã thu hồi credential |
| **Hệ thống quản trị quyền** | Thay vai trò, khóa tài khoản, thay chính sách MFA, hành động đặc quyền | Có thể là thay đổi hợp lệ trong đợt vận hành |
| **Hệ thống phát hiện thiết bị/rủi ro** | Thiết bị được quản lý, tín hiệu nguy cơ, thuộc tính mạng | Độ chính xác và quyền riêng tư thay đổi tùy nguồn |

Phân loại thuộc tính theo **nguồn gốc**:

1. **Được dịch vụ xác minh:** ID credential, trạng thái đã commit, kết quả chữ ký/OTP hợp lệ, mức chính sách đã kiểm tra.
2. **Do người dùng/client khai:** tên thiết bị, nhãn “điện thoại cá nhân”, chuỗi User-Agent, vị trí tự báo.
3. **Được suy đoán:** vị trí từ IP, “thiết bị mới”, khả năng di chuyển bất thường, dấu hiệu bot.

Chỉ các thuộc tính thuộc nhóm thứ nhất mới phù hợp làm **điều kiện chắc chắn** về trạng thái xác thực. Hai nhóm còn lại có thể hữu ích để **chấm điểm rủi ro**, nhưng phải xét độ tin cậy và sai số.

## 4. Chuẩn hóa sự kiện để có thể tương quan

Một tập sự kiện gợi ý:

| `event_type` | Ý nghĩa | Trọng tâm điều tra |
| --- | --- | --- |
| `factor_enrollment_started` | Bắt đầu đăng ký | Ai bắt đầu, từ phiên nào, có step-up không? |
| `factor_proof_verified` | Bằng chứng phương tiện mới hợp lệ | Có ràng buộc đúng tài khoản/phiên không? |
| `factor_activated` | Credential mới có hiệu lực | Có phải phương tiện do chủ tài khoản cho phép? |
| `factor_activation_rejected` | Bị từ chối khi kích hoạt | Có nhiều lần thử đăng ký lỗi không? |
| `factor_suspended` | Tạm dừng credential | Do điều tra, chính sách hay người dùng? |
| `factor_revoked` | Ngừng chấp nhận credential | Ai thực hiện, credential nào, có đúng phạm vi không? |
| `factor_replaced` | Thay bằng phương tiện khác | Cũ/mới có được liên kết và kiểm chứng không? |
| `recovery_requested` | Bắt đầu quy trình khôi phục | Có mất toàn bộ yếu tố hoặc yêu cầu bất thường không? |
| `recovery_approved` | Phê duyệt phạm vi recovery | Ai phê duyệt, bằng chứng nào, còn hiệu lực không? |
| `recovery_executed` | Thay đổi do recovery đã áp dụng | Trạng thái verifier và session sau đó ra sao? |
| `mfa_challenge_created` | Tạo yêu cầu xác thực | Mục đích, tài khoản, phiên |
| `mfa_delivery_requested` | Yêu cầu gửi mã/notification | Đích nhận, kênh, lần gửi |
| `mfa_challenge_approved` | Phê duyệt challenge | Bằng chứng có đúng yêu cầu và còn hạn không? |
| `mfa_challenge_denied` | Người dùng từ chối | Có nhiều push lạ trước đó không? |
| `mfa_verification_failed` | Xác minh sai/bị từ chối | Số lần thử, nguyên nhân, ngữ cảnh |
| `mfa_rate_limited` | Chặn vì ngưỡng | Ngưỡng theo tài khoản, đích hay nguồn |
| `recovery_channel_changed` | Đổi email/số/phương tiện phục hồi | Trước/sau và bước xác thực lại |

Tên event chỉ là **mô hình tham khảo**. Một sản phẩm có thể dùng tên khác; quan trọng là mapping phải phân biệt **ý định, bằng chứng, quyết định và kết quả có hiệu lực**.

### Mẫu bản ghi sự kiện

```yaml
# Dữ liệu minh họa, không phải schema bắt buộc.
event_ref: "evt-0138"
event_type: "factor_activated"
occurred_at: "2026-01-01T09:24:10Z"
received_at: "2026-01-01T09:24:12Z"
tenant_ref: "tenant-demo"
account_ref: "acct-042"
credential_ref: "cred-new-7"
factor_type: "webauthn"
session_ref: "session-88"
enrollment_ref: "enr-13"
actor_type: "account_owner"
result: "success"
reauthentication_policy: "satisfied"
source_system: "identity-service"
```

Giá trị đều giả định. Không lưu OTP, TOTP seed, recovery code, khóa riêng, session cookie hoặc token xác thực nguyên văn trong sự kiện giám sát.

## 5. Thiết kế chuỗi xử lý sự kiện đáng tin

```mermaid
flowchart LR
    A["IdP / verifier"] --> N["Thu thập và chuẩn hóa"]
    B["Enrollment / recovery"] --> N
    C["SMS / push / helpdesk"] --> N
    N --> D["Xác minh nguồn, khử trùng và đối soát"]
    D --> E["Tương quan theo account / session / thời gian"]
    E --> F["Quy tắc + bối cảnh + mức rủi ro"]
    F --> G["Cảnh báo và case"]
    G --> H["Triage / phản ứng / hậu kiểm"]
```

Cần phân biệt **thời điểm sự kiện diễn ra (`occurred_at`)** với **thời điểm bộ giám sát nhận log (`received_at`)**. Khi hệ thống vận chuyển trễ hoặc gửi lại sự kiện, thứ tự đến có thể khác thứ tự thật.

Những yêu cầu tối thiểu:

- **Định danh sự kiện và khử trùng:** không đếm callback hoặc message được giao lại thành nhiều lần xảy ra.
- **Đồng bộ thời gian:** có timezone rõ, nguồn thời gian đáng tin, chính sách cho log đến muộn.
- **Tương quan đúng tài khoản và tenant:** tránh ghép hai người chỉ vì có cùng email hiển thị.
- **Dấu mốc trạng thái:** “factor activated” phải phản ánh kết quả ở verifier, không chỉ người dùng bấm nút.
- **Tính đầy đủ:** theo dõi mất log hoặc hệ thống nguồn không gửi dữ liệu; thiếu event không phải bằng chứng không có tấn công.
- **Tách xử lý cảnh báo khỏi quyết định xác thực:** hệ thống giám sát có thể chậm mà verifier vẫn phải thực thi chống replay, giới hạn thử và phân quyền.

**SIEM không thay thế kiểm soát ở verifier.** Ví dụ cảnh báo OTP flood đến muộn không thể bù cho dịch vụ đã cho thử mã không giới hạn.

## 6. Phát hiện đăng ký yếu tố bất thường

Đăng ký có thể gồm ba mốc:

```text
enrollment_started
    -> new_authenticator_proof_verified
    -> credential_activated_at_verifier
```

Không được nhầm số lượng yêu cầu bắt đầu với số credential đã hoạt động.

### Tín hiệu có giá trị

1. **Thêm authenticator mới ngay sau đăng nhập bất thường**: phiên mới với ngữ cảnh khó giải thích, thiết bị chưa từng thấy, hoặc tài khoản vừa bị cảnh báo.
2. **Đăng ký sau thay mật khẩu/recovery** trong khoảng thời gian rất ngắn, đặc biệt nếu kênh recovery cũng vừa thay.
3. **Nhiều yêu cầu đăng ký hoặc kích hoạt liên tiếp** cho một tài khoản mà thông thường chỉ có một hoặc hai phương tiện.
4. **Step-up bị bỏ qua hoặc thất bại** nhưng credential vẫn được kích hoạt.
5. **Phương tiện mới làm thay đổi mức bảo đảm**: thay khóa chống phishing bằng phương thức dễ bị phishing nếu chính sách không cho phép.
6. **Đăng ký trên tài khoản quyền cao**, nhất là khi không có phê duyệt hoặc lịch trình thay đổi được biết.
7. **Thao tác được thực hiện bởi nhân viên hỗ trợ/automation** ngoài phạm vi quyền hoặc không có case được phê duyệt.
8. **Đăng ký cùng loại credential đáng ngờ trên nhiều tài khoản** trong một đợt không khớp kế hoạch triển khai.

### Không nên suy diễn từ metadata yếu

- “IP mới” không tự chứng minh có tấn công; người dùng có thể đổi mạng, dùng VPN hoặc đi công tác.
- “Tên điện thoại khác” có thể do người dùng tự sửa hoặc client khai.
- Một **passkey đồng bộ** không nhất thiết tương ứng với một thiết bị vật lý duy nhất; đừng tự đếm thiết bị từ số credential.
- TOTP có thể được sao chép từ một secret; lần sử dụng hợp lệ không tự nói thiết bị nào tạo mã.
- Hai khóa được đăng ký gần nhau có thể là người dùng thực hiện yêu cầu cấp **khóa chính và khóa dự phòng**.

**Ưu tiên phát hiện dựa trên chuỗi:** “xác thực yếu hoặc recovery → factor_activated → factor_revoked của phương tiện mạnh cũ” đáng chú ý hơn một cảnh báo “tài khoản đăng ký khóa thứ hai”.

## 7. Phát hiện yêu cầu dồn dập: phân biệt bốn loại

Từ “yêu cầu dồn dập” có thể che giấu các hiện tượng khác nhau:

| Loại | Tín hiệu | Điều tra ưu tiên |
| --- | --- | --- |
| **OTP resend flood** | Nhiều yêu cầu gửi SMS/email/thoại trong thời gian ngắn | Quấy rối, lỗi vận chuyển, gian lận chi phí |
| **OTP guessing** | Nhiều lần nhập sai từ một hoặc nhiều nguồn | Đoán mã, né giới hạn thử theo challenge |
| **Push fatigue/bombing** | Nhiều yêu cầu phê duyệt push liên tiếp | Kẻ có thông tin đăng nhập ban đầu muốn người dùng bấm chấp nhận |
| **Enrollment/recovery request flood** | Nhiều yêu cầu đăng ký/reset MFA hoặc ticket | Thử đường khôi phục, lạm dụng API, DoS |

Một tài khoản nhận tám SMS trong vài phút có thể do người dùng **không nhận được tin nhắn đầu tiên**, nhưng cũng có thể do một bên liên tục gọi API. Phải xem **số challenge được tạo, số lượt gửi lại, kết quả giao mã, số lượt nhập sai và bối cảnh phiên**.

### 7.1. Push fatigue: không chờ tới khi đã có phê duyệt sai

Tín hiệu đáng quan tâm:

- Nhiều push được tạo khi người dùng không có tương tác đăng nhập tương ứng.
- Nhiều lượt `denied` hoặc hết hạn, rồi một lượt `approved`.
- Có sự chuyển từ yêu cầu lặp sang phiên đăng nhập thành công trên ngữ cảnh khác thường.
- Đối thủ gọi điện giả nhân viên CNTT, thúc người dùng phê duyệt để “dừng thông báo” — đây là một kịch bản thao túng xã hội, không phải hành vi người dùng nên làm.

Biện pháp giảm rủi ro phải gồm **giới hạn gửi, hiển thị ngữ cảnh, number matching khi thích hợp và phương thức chống phishing** theo chính sách. Number matching giúp giảm phê duyệt mù quáng nhưng **không tự biến push thành WebAuthn hoặc bảo đảm chống phishing**.

### 7.2. OTP đoán mã không giống OTP gửi lại

Một đối thủ có thể thử nhiều mã mà không tạo nhiều SMS. Ngược lại, SMS flood có thể xảy ra dù không có lần nhập sai nào. Vì vậy cần giám sát **cả lượt gửi và lượt xác minh**, không chỉ một API.

### 7.3. Cửa sổ thời gian và nhiều chiều giới hạn

Có thể quan sát theo:

- Một challenge.
- Tài khoản và tenant.
- Phương tiện nhận (số/email hoặc tham chiếu đã giảm dữ liệu).
- Phiên, thiết bị hoặc nguồn mạng.
- Nhiều tài khoản cùng có mẫu yêu cầu giống nhau.
- Nhà cung cấp và chi phí toàn hệ thống.

Không dùng **một IP** làm khóa phát hiện duy nhất: có thể có NAT, mạng trường học, VPN hoặc người dùng thật chung mạng; kẻ tấn công cũng có thể phân tán nguồn.

## 8. Phát hiện thay đổi yếu tố đáng ngờ

Những thay đổi cần phân loại theo **tác động bảo mật**:

| Hành động | Mức độ cần chú ý | Giải thích |
| --- | --- | --- |
| Đổi nhãn hiển thị | Thường thấp, nhưng có thể che giấu | Không thay credential, song có thể làm người dùng khó nhận ra phương tiện lạ |
| Thêm authenticator | Trung bình đến cao theo ngữ cảnh | Tạo thêm đường đăng nhập lâu dài |
| Tạm dừng authenticator | Tùy trạng thái và người thực hiện | Có thể ngăn truy cập hợp lệ hoặc là phản ứng sự cố |
| Thu hồi authenticator | Tùy số lượng và mức bảo đảm còn lại | Có thể loại bỏ yếu tố mạnh |
| Xóa yếu tố cuối cùng | Cao nếu để tài khoản không còn bảo vệ đúng chính sách | Có thể mở đường hạ cấp hoặc mất truy cập |
| Thay recovery email/số | Cao khi ảnh hưởng quyền đăng nhập | Chuyển kênh nhận mã hoặc phục hồi cho người khác |
| Reset MFA qua helpdesk | Cao, đặc biệt ở tài khoản đặc quyền | Quy trình khôi phục có thể bị thao túng |
| Đổi policy/ngoại lệ MFA | Rất cao trong hệ thống có quyền rộng | Có thể ảnh hưởng nhiều tài khoản cùng lúc |

Với kênh SMS, thông tin thay số hoặc tín hiệu **SIM swap** (chuyển quyền nhận số sang SIM/eSIM khác) có thể tăng mức ưu tiên, nhất là khi xuất hiện gần thời điểm recovery. Tuy nhiên, dịch vụ không phải lúc nào cũng có tín hiệu nhà mạng chính xác; không được coi việc không thấy SIM swap là bằng chứng số điện thoại an toàn.

**Không nên chỉ dựa trên tên sự kiện.** Phải kiểm:

- Credential **đã bị vô hiệu hóa ở verifier hay chưa**.
- Thay đổi có được yêu cầu từ phiên đủ mới và đủ mạnh không.
- Tác nhân là chủ tài khoản, quản trị viên được ủy quyền hay automation.
- Có phê duyệt đặc biệt, ticket và phạm vi hợp lệ không.
- Số phương tiện còn hoạt động và có còn đáp ứng chính sách không.
- Có chuỗi thay đổi trước/sau nhằm giành quyền kiểm soát không.

Ví dụ, thu hồi một khóa bảo mật bị mất là thao tác hợp lệ. Nhưng **thu hồi khóa mạnh cuối cùng ngay sau một recovery bằng kênh yếu** có rủi ro cao hơn và cần cơ chế xét riêng.

## 9. Ghép sự kiện thành chuỗi hành vi

Một cảnh báo đơn lẻ ít chắc chắn có thể trở nên quan trọng khi ghép đúng thứ tự.

### Chuỗi A — Nghi cướp tài khoản qua recovery

```text
09:00  recovery_requested
09:08  recovery_channel_changed
09:10  recovery_executed
09:12  factor_activated (credential mới)
09:14  factor_revoked (credential cũ)
09:16  new_authenticated_session
```

Câu hỏi điều tra:

- Recovery có được phê duyệt từ nguồn độc lập không?
- Kênh recovery đã thay **trước hay sau** khi xác minh chủ tài khoản?
- Credential mới có được kích hoạt bằng đúng challenge/phiên không?
- Ai thực hiện các bước? Có sử dụng cùng một phiên/người hỗ trợ?
- Chủ tài khoản thật có xác nhận thực hiện không, qua kênh đáng tin?

Chuỗi **không tự chứng minh gian lận**: đây cũng có thể là người đổi điện thoại hợp lệ. Nhưng nó đủ cụ thể để ưu tiên kiểm tra, nhất là với tài khoản đặc quyền.

### Chuỗi B — Nghi push fatigue dẫn tới đăng nhập trái phép

```text
10:00–10:03  Nhiều mfa_challenge_created cho cùng account
10:01–10:03  Nhiều mfa_challenge_denied / expired
10:04        Một mfa_challenge_approved
10:04        Phiên mới được xác thực
10:06        Thêm authenticator mới
```

Đây là **tình huống cần đánh giá khẩn** vì một phê duyệt sau nhiều yêu cầu bị từ chối có thể là người dùng bị mệt mỏi hoặc bị lừa. Không được suy rằng mọi trường hợp cuối cùng phê duyệt sau vài lần từ chối đều gian lận; kiểm tra nguồn yêu cầu, thiết bị và hành động sau đăng nhập.

### Chuỗi C — Dấu hiệu rà quét nhiều tài khoản

```text
Một nguồn hoặc tập nguồn:
  -> tạo challenge trên nhiều tài khoản
  -> nhập mã sai lặp lại
  -> thay đổi nguồn mạng
  -> tiếp tục cùng mẫu thời gian
```

Cần kiểm **ngân sách thử theo tài khoản và toàn hệ thống**, tránh chỉ có rate limiting theo IP. Phân tích nên dùng tham chiếu giảm dữ liệu và tránh kết luận từ các IP dùng chung một cách máy móc.

## 10. Thiết kế quy tắc phát hiện theo rủi ro

Một quy tắc thực tế nên gồm bốn phần:

1. **Sự kiện hoặc chuỗi cần theo dõi.**
2. **Ngữ cảnh làm tăng hoặc giảm độ ưu tiên:** quyền tài khoản, phương thức, step-up, thay đổi được lên lịch, nguồn bằng chứng.
3. **Ngưỡng/thời gian và phạm vi:** một challenge, tài khoản, tenant, phương tiện nhận hoặc nhiều tài khoản.
4. **Hành động sau phát hiện:** tạo cảnh báo, kiểm tra, chặn lượt gửi, tạm hạn chế thay đổi hoặc mở điều tra.

### Ma trận quy tắc minh họa

| Quy tắc | Dấu hiệu quan sát | Yếu tố tăng độ ưu tiên | Hành động gợi ý |
| --- | --- | --- | --- |
| **R1: Enrollment sau recovery** | `factor_activated` xuất hiện sát `recovery_executed` | Tài khoản đặc quyền, kênh vừa đổi | Mở case kiểm tra tính hợp lệ của recovery |
| **R2: Enrollment không đủ step-up** | Credential ACTIVE dù event chính sách cho biết bước xác thực lại không đạt | Bất kỳ tài khoản nào | Sự cố kiểm soát cần xử lý khẩn |
| **R3: Push flood** | Nhiều push trong cửa sổ ngắn | Có nhiều deny rồi một approve | Hạn chế gửi, cảnh báo và điều tra đăng nhập |
| **R4: OTP brute force** | Nhiều verification failed | Vượt nhiều challenge hoặc nhiều nguồn | Rate limit và kiểm tra khả năng đoán mã |
| **R5: Yếu tố mạnh cuối bị thu hồi** | `factor_revoked` làm không còn credential đạt policy | Kèm đổi kênh hoặc reset helpdesk | Kiểm tra quyền, policy downgrade và phiên |
| **R6: Phân tán nhiều tài khoản** | Mẫu thất bại giống nhau trên nhiều account | Nguồn phối hợp, chi phí tăng | Điều tra diện rộng, bảo vệ gateway |
| **R7: Admin reset bất thường** | Nhiều `recovery_executed` cùng operator | Ngoài ca/ngoài phạm vi quyền | Kiểm quyền, phê duyệt, điều tra nội bộ |
| **R8: Thay policy giảm bảo đảm** | Ngoại lệ MFA được bật hoặc profile giảm | Áp dụng nhiều account | Cảnh báo chủ sở hữu kiểm soát đặc quyền |

**Ưu tiên:** những trường hợp có bằng chứng **kiểm soát bị bỏ qua** (như ACTIVE dù chưa có proof/step-up hợp lệ) khác với trường hợp chỉ “hơi lạ so với thói quen”. Loại đầu có thể yêu cầu phản ứng ngay; loại sau cần kiểm chứng bối cảnh.

## 11. Pseudocode phát hiện minh họa

Các ngưỡng dưới đây **chỉ là ví dụ để thảo luận, không phải chuẩn hay khuyến nghị mặc định**. Cần đo dữ liệu thật, phân nhóm người dùng và điều chỉnh độ nhạy.

```yaml
# Quy tắc minh họa, không phải cấu hình SIEM/IdP của sản phẩm.
detections:
  - id: push-burst
    scope: "account + tenant"
    event: "mfa_challenge_created"
    filter:
      channel: "push"
    window_seconds: 180
    threshold_greater_than: 5
    correlate:
      - "mfa_challenge_denied"
      - "mfa_challenge_approved"
    response: "alert_and_apply_existing_rate_limits"

  - id: enrollment-after-recovery
    scope: "account + tenant"
    sequence:
      - event: "recovery_executed"
      - event: "factor_activated"
    max_gap_seconds: 900
    increase_priority_when:
      - "privileged_account"
      - "recovery_channel_recently_changed"
    response: "security_triage"

  - id: unexpected-mfa-downgrade
    scope: "account + tenant"
    event: "factor_revoked"
    condition: "remaining_active_factors_violate_policy"
    response: "block_unapproved_downgrade_and_alert"
```

Đối với quy tắc `push-burst`, cùng một người dùng có thể tạo nhiều yêu cầu hợp lệ vì lỗi mạng. Cần **khử trùng sự kiện**, phân biệt push đã tạo với push gửi lại và cân nhắc tín hiệu chấp thuận/từ chối, đăng nhập sau đó.

### Pseudocode tương quan

```text
ON_EVENT(event):
    REQUIRE event came from an authenticated internal source
    NORMALIZE timestamps, tenant, account, event type and result
    DEDUPLICATE by stable event identifier

    context = LOOKUP_RELEVANT_EVENTS(
        same tenant + account,
        defined bounded time window
    )

    findings = EVALUATE_DETECTION_RULES(event, context)
    findings = ENRICH_WITH:
        account risk class,
        known change windows,
        recent recovery and factor changes,
        verified session / credential state,
        applicable rate limit decisions

    FOR each finding:
        ASSIGN severity based on impact + evidence confidence
        CORRELATE into existing case when appropriate
        EMIT alert with non-secret evidence references
        NEVER assume anomaly alone proves compromise
```

Bản minh họa không thay thế kiểm tra thời gian đến muộn, dữ liệu không đầy đủ, chính sách lưu giữ và quyền truy cập. Các luật chặn **tại verifier** phải độc lập với việc pipeline cảnh báo có hoạt động hay không.

## 12. Từ tín hiệu đến mức độ ưu tiên

Có thể đánh giá cảnh báo theo hai trục:

| Trục | Câu hỏi |
| --- | --- |
| **Mức độ tác động** | Nếu sự kiện là gian lận, nó có thể cấp đăng nhập, chiếm tài khoản đặc quyền hoặc ảnh hưởng nhiều người dùng không? |
| **Độ tin cậy của bằng chứng** | Tín hiệu dựa trên trạng thái verifier chắc chắn, chuỗi event đáng tin hay chỉ dựa trên IP/thiết bị suy đoán? |

Ví dụ:

- **Tác động cao, bằng chứng mạnh:** yếu tố ACTIVE dù chính sách xác thực lại bị bỏ qua; reset MFA của tài khoản quản trị với phê duyệt không hợp lệ. Ưu tiên khẩn và điều tra kiểm soát.
- **Tác động cao, bằng chứng trung bình:** khóa mạnh bị xóa sau recovery và kênh nhận mã vừa đổi. Ưu tiên cao, cần xác minh với hệ thống nguồn/chủ tài khoản.
- **Tác động thấp, bằng chứng trung bình:** người dùng phổ thông bấm gửi lại SMS vài lần vì chậm. Có thể theo dõi hoặc trợ giúp thay vì khóa tài khoản.
- **Bằng chứng yếu:** chỉ có IP khác quốc gia được suy từ dịch vụ định vị. Cần thêm ngữ cảnh, không coi đó là bằng chứng tấn công đã thành công.

**Không tồn tại thang điểm số chung áp dụng mọi tổ chức.** Một công thức điểm có thể hữu ích để sắp xếp case, nhưng phải được đo lại theo dữ liệu thực, tỷ lệ cảnh báo sai và hậu quả của việc bỏ sót.

## 13. Triage: quy trình kiểm tra một cảnh báo MFA

Trước khi thu hồi credential hoặc khóa tài khoản, người trực vận hành cần xác định **chính xác chuyện gì đã xảy ra**.

### Bước 1 — Xác minh dữ liệu đầu vào

- Event từ IdP/verifier hay chỉ từ hệ thống vận chuyển?
- Có trùng event do queue retry không?
- Mốc `occurred_at` và `received_at` có lệch đáng kể không?
- Tài khoản, tenant, session/challenge có được ghép đúng không?
- Có khoảng trống log hoặc nguồn không hoạt động không?

### Bước 2 — Xác định thay đổi thật

- Credential mới ở `PENDING` hay `ACTIVE`?
- Credential cũ bị `REVOKED` tại verifier hay chỉ bị ẩn trên giao diện?
- Push đã `requested` hay thật sự `approved`?
- Recovery được `requested`, `approved` hay `executed`?
- Có phiên xác thực mới hoặc thao tác nghiệp vụ nhạy cảm sau thay đổi không?

### Bước 3 — Kiểm tra quyền và bằng chứng

- Ai thực hiện: chủ tài khoản, operator hay dịch vụ tự động?
- Phiên có còn hợp lệ, có step-up đúng yêu cầu không?
- Enrollment đã kiểm chứng quyền kiểm soát phương tiện mới chưa?
- Recovery có case, người phê duyệt và phạm vi phù hợp không?
- Có chương trình triển khai hoặc đợt thay thiết bị được phê duyệt không?

### Bước 4 — Ước lượng phạm vi và chọn phản ứng

Xác định liệu có một người, nhiều tài khoản hoặc toàn tenant bị ảnh hưởng. Ưu tiên biện pháp **ngăn hành vi nguy hiểm tiếp diễn** nhưng giữ khả năng khôi phục hợp lệ.

Triage không được trở thành quá trình kéo dài vô hạn khi có bằng chứng rõ ràng một credential lạ vừa được kích hoạt trên tài khoản đặc quyền. Cần có **điều kiện chuyển sang ứng phó sự cố** đã định trước.

## 14. Hành động phản ứng phù hợp với tình huống

| Tình huống đã xác minh hoặc nghi vấn mạnh | Phản ứng có thể cần | Điều phải kiểm soát |
| --- | --- | --- |
| Push flood đang diễn ra | Giới hạn/tạm dừng luồng yêu cầu bất thường, cảnh báo người dùng, bảo vệ phiên | Không khóa toàn tài khoản vô thời hạn vì đối thủ có thể gây DoS |
| OTP guessing | Giới hạn thử/challenge/tài khoản/nguồn, kiểm tra luồng xác minh | Không chỉ chặn một IP và coi đã giải quyết |
| Authenticator lạ ACTIVE | Thu hồi credential đáng ngờ tại verifier; xem xét phiên liên quan | Không thu hồi nhầm phương tiện của chủ thật nếu chưa có bằng chứng |
| Recovery bị lạm dụng | Tạm dừng quyền recovery nghi vấn, kiểm soát operator/approval, bảo toàn audit | Có quy trình hợp lệ cho người đang bị khóa thật |
| Đổi kênh phục hồi trái phép | Chặn tiếp tục sử dụng kênh nghi bị chiếm, xác minh lại quyền sở hữu | Không dùng chính kênh mới để “xác nhận” quyền thay đổi |
| Tài khoản đặc quyền bị nghi chiếm | Giới hạn thao tác nhạy cảm, thu hồi phiên/token/credential theo playbook | Đảm bảo vẫn còn đường quản trị khẩn có kiểm soát |
| Cảnh báo sai do triển khai được phê duyệt | Ghi lý do, thời gian, phạm vi ngoại lệ chính xác | Không vô hiệu hóa mọi cảnh báo tương tự về sau |

**Một cảnh báo không nhất thiết dẫn tới reset MFA.** Reset bừa bãi vừa gây gián đoạn, vừa có thể tạo điều kiện cho kẻ tấn công khai thác lại kênh recovery yếu.

## 15. Runbook A — Nghi thêm authenticator trái phép

**Điều kiện kích hoạt:** có `factor_activated` bất thường, nhất là sau một phiên nghi bị chiếm hoặc sau recovery không rõ nguồn.

1. **Đối soát trạng thái** ở verifier: credential reference, loại, thời điểm, tài khoản/tenant, phương thức đã kích hoạt.
2. **Kiểm chứng enrollment:** có challenge hợp lệ, ràng buộc đúng phiên/account, proof và step-up không?
3. **Xác định ảnh hưởng:** có phiên mới hoặc truy cập tài nguyên nhạy cảm sau lúc kích hoạt không?
4. **Liên hệ chủ tài khoản qua đường chính thức** nếu phù hợp và an toàn; không yêu cầu họ gửi OTP hoặc recovery code.
5. **Hạn chế rủi ro:** thu hồi credential lạ/tạm khóa thay đổi nhạy cảm nếu bằng chứng đạt ngưỡng ứng phó.
6. **Đánh giá tài sản liên quan:** session/token, thay email/số, mã recovery, các credential khác, phân quyền.
7. **Khôi phục cho chủ thật** qua phương thức/đường recovery đáng tin, không tái sử dụng luồng đã bị khai thác.
8. **Ghi lại bằng chứng và nguyên nhân gốc:** yếu tố xác thực lại yếu, lỗi session binding, lạm dụng helpdesk hoặc cấu hình sai.

**Không kết luận thành công chỉ vì giao diện không còn hiển thị credential.** Kiểm tra việc verifier thực sự không chấp nhận credential đã thu hồi.

## 16. Runbook B — Push/OTP dồn dập

**Điều kiện kích hoạt:** số lượng challenge, resend hoặc phản hồi trong khoảng ngắn vượt ngưỡng theo chính sách.

1. Xác định **loại yêu cầu**: push, SMS gửi lại, OTP nhập sai hay cùng callback được giao nhiều lần.
2. Khử trùng event, kiểm nguồn và đánh giá cửa sổ thời gian.
3. Xem có **tín hiệu chiếm thông tin đăng nhập ban đầu** hay không: đăng nhập lạ, nhiều push không do người dùng khởi tạo.
4. Kiểm **quyết định thành công gần đây**: có một lần approve sau hàng loạt deny không?
5. Áp dụng giới hạn thử/gửi phù hợp **theo nhiều chiều**, không mở vô hạn challenge mới.
6. Nếu có dấu hiệu xác thực trái phép, chuyển sang runbook chiếm tài khoản: bảo vệ phiên và phương tiện.
7. Hỗ trợ người dùng thật theo kênh chính thức, khuyến nghị **không phê duyệt yêu cầu không do mình khởi tạo**.
8. Kiểm nhà cung cấp/kênh vận chuyển nếu lỗi gửi mã gây resend hợp lệ.

Tăng TTL hoặc nới rate limit không phải cách sửa chung cho mọi sự cố không nhận mã. Cần tìm nguyên nhân lỗi vận chuyển và cân bằng khả năng tiếp cận.

## 17. Runbook C — Nghi thay đổi yếu tố/recovery đáng ngờ

**Điều kiện kích hoạt:** xóa khóa mạnh cuối cùng, đổi kênh recovery, reset MFA qua helpdesk hoặc hàng loạt thay đổi cấu hình yếu tố.

1. Thu thập **chuỗi sự kiện trước–sau**, không chỉ trạng thái hiện tại.
2. Kiểm tra **actor/operator, quyền, phiên, phê duyệt và case reference**.
3. Phân biệt các hành động `requested`, `approved` và `executed`.
4. Xác minh kênh cũ/mới có thực sự thuộc người dùng hoặc đang bị nghi chiếm không.
5. Đánh giá có việc **hạ cấp chính sách** hay không: từ yếu tố chống phishing sang SMS/thoại, hoặc từ MFA sang đăng nhập yếu hơn.
6. Nếu nghi chiếm tài khoản, bảo vệ các phiên và credential liên quan, ngăn đăng ký tiếp theo trái phép.
7. Thực hiện phục hồi an toàn với bằng chứng độc lập, ghi nhận người phê duyệt.
8. Bảo toàn lịch sử trợ giúp và trạng thái verifier, rà soát quyền quản trị đã thực hiện reset.

**Phê duyệt hai người không tự chứng minh người yêu cầu là chủ thật**, nếu cả hai người đều chỉ dựa trên cùng dữ liệu hồ sơ dễ biết hoặc chứng cứ giả.

## 18. Chống cảnh báo sai và thiên lệch

Nếu mọi hoạt động không giống thói quen đều bị khóa, người dùng thật sẽ gặp khó và tìm cách né MFA. Hệ thống phát hiện cần hỗ trợ **đánh giá bối cảnh**.

### Các trường hợp hợp lệ có thể giống tấn công

- Đợt triển khai MFA bắt buộc cho hàng nghìn nhân viên.
- Người dùng đăng ký khóa chính và khóa dự phòng gần nhau.
- Đổi điện thoại kèm TOTP, passkey và số liên hệ trong một buổi.
- Người dùng gửi lại SMS nhiều lần vì nhà mạng chậm.
- Người có nhu cầu trợ năng cần thêm thời gian xác nhận hoặc phải thử cách khác.
- Nhân viên đi công tác, dùng VPN hoặc mạng công cộng.
- Nhà cung cấp push gửi webhook trùng vì timeout.

### Điều chỉnh phát hiện

- Dùng **baseline theo loại tài khoản, rủi ro, sản phẩm và lịch trình vận hành**, thay vì một ngưỡng toàn cầu.
- Có danh sách **thay đổi đã được phê duyệt** với phạm vi, thời gian và chủ sở hữu rõ.
- Giảm độ ưu tiên từ **tín hiệu địa lý/thiết bị suy đoán** khi nguồn thiếu tin cậy.
- Không làm nhẹ cảnh báo có bằng chứng **bỏ qua step-up, phê duyệt sai hoặc credential lạ đã ACTIVE** chỉ vì trùng “khung giờ triển khai”.
- Ghi lý do false positive để cải thiện luật; ngoại lệ phải có hạn.
- Đánh giá tác động tới người dùng dùng chung IP, vùng kết nối kém hoặc không có smartphone.

**Đo chất lượng phát hiện, không chỉ số lượng cảnh báo.** Cảnh báo ít nhưng bỏ sót chiếm tài khoản nghiêm trọng không phải thành công; cảnh báo dày nhưng làm người dùng bị khóa oan cũng là vấn đề an ninh và vận hành.

## 19. Độ tin cậy dữ liệu và bảo mật trong pipeline giám sát

### 19.1. Không tin dữ liệu từ client như bằng chứng xác thực

Một HTTP request có thể mang `device_name`, `geo`, `amr` hoặc `mfa_passed=true` do client tự khai. Hệ thống phát hiện không được biến những trường này thành sự thật đã xác minh nếu backend chưa kiểm chứng.

Các khẳng định như “có step-up”, “đã kích hoạt credential”, “đã thu hồi” phải xuất phát từ thành phần tin cậy **thực thi và lưu trạng thái đó**.

### 19.2. Chống mất log và trạng thái trễ

Cần biết:

- Bao nhiêu event tới chậm hoặc không tới.
- Có sự kiện bị đếm trùng do retry không.
- Có những vùng/node không ghi đủ log không.
- Khi IdP không sẵn sàng, hệ thống có bỏ qua ghi vết thay đổi MFA không.
- Có thể đối soát **danh mục credential hiện tại** với **chuỗi event vòng đời** không.

Một sự kiện `factor_revoked` không xuất hiện trong SIEM **không chứng minh** credential chưa bị thu hồi. Ngược lại, log báo “thao tác thu hồi đã yêu cầu” không chứng minh verifier đã hoàn tất.

### 19.3. Giảm thiểu thông tin cá nhân

Nhật ký đăng nhập và MFA có thể làm lộ hành vi, thiết bị, giờ làm việc và tình trạng bảo mật của cá nhân. Vì vậy:

- Dùng tham chiếu tài khoản/thiết bị đủ cho tương quan, không phát tán số điện thoại/email rõ khi không cần.
- Tách quyền điều tra an ninh, hỗ trợ và phân tích tổng hợp.
- Đặt thời hạn giữ, quyền xuất và yêu cầu bảo toàn bằng chứng theo quy định áp dụng.
- Không lưu **OTP, TOTP seed, mã recovery, khóa riêng, cookie phiên, access token** trong log.
- Với dữ liệu vị trí/IP/thiết bị, nêu rõ nguồn suy luận và giới hạn của nó.

Giảm dữ liệu không làm mất khả năng điều tra nếu có **tham chiếu nhất quán và cơ chế truy xuất có quyền** tới hồ sơ gốc.

## 20. Đo hiệu quả vận hành

| Chỉ số | Giúp trả lời | Lưu ý |
| --- | --- | --- |
| Số `factor_activated` theo nhóm tài khoản | Có đợt đăng ký bất thường không? | Tách đợt rollout đã phê duyệt |
| Số recovery/change MFA theo actor | Có nhân viên hoặc luồng reset bất thường không? | Phụ thuộc khối lượng hỗ trợ |
| Số push/challenge theo account và thời gian | Có dấu hiệu fatigue không? | Phải khử trùng event và xem retry |
| Tỷ lệ deny/approve/expired trong chuỗi push | Có mô hình phê duyệt lạ không? | Không kết luận từ một tỷ lệ đơn lẻ |
| Số lần nhập OTP sai và rate-limited | Giới hạn thử có bị thăm dò/né không? | Phân biệt lỗi người dùng và tự động |
| Số cảnh báo có xác nhận đúng | Luật nào có giá trị thực tế? | Phải có quy trình phân loại outcome |
| Thời gian từ sự kiện tới phát hiện | Pipeline có phát hiện đủ nhanh không? | Phân biệt sự kiện phát sinh và ingest |
| Thời gian từ cảnh báo tới hạn chế rủi ro | Playbook có thực thi hiệu quả không? | Tính theo mức độ ưu tiên |
| Số tài khoản bị khóa oan và thời gian khôi phục | Có gây tác hại cho người dùng thật không? | Cần theo dõi khả năng tiếp cận |
| Tỷ lệ sự kiện thiếu nguồn/trễ | Dữ liệu có đủ tin cậy không? | Thiếu log làm giảm độ chính xác |
| Số credential trái phép được thu hồi | Ứng phó có xử lý đường truy cập bền vững không? | Đối soát với verifier |

Có thể dùng chỉ số **precision** (tỷ lệ cảnh báo được đánh giá là đúng) và **recall** (tỷ lệ tình huống xấu được phát hiện) khi có tập dữ liệu đánh giá đủ tin cậy. Trong thực tế, số trường hợp bị bỏ sót thường khó biết đầy đủ; **không nên báo recall chính xác nếu chưa có cơ sở đo**.

## 21. Ma trận kiểm thử quy tắc phát hiện và phản ứng

Chỉ kiểm thử bằng **tài khoản, authenticator, gateway mô phỏng và hệ thống được ủy quyền**. Không spam SMS/push thật hoặc cố tình kích hoạt helpdesk thật cho tài khoản người khác.

| Ca | Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Người dùng tự thêm một credential hợp lệ, có step-up | Sự kiện đúng; không tự kết luận tấn công |
| T02 | Enrollment mới chỉ `PENDING` | Không báo như credential đã ACTIVE |
| T03 | Credential ACTIVE dù chính sách step-up bị bỏ qua | Cảnh báo vi phạm kiểm soát mức cao |
| T04 | Thêm credential ngay sau recovery | Tương quan thành chuỗi và xét phê duyệt |
| T05 | Đăng ký khóa chính và khóa dự phòng trong đợt rollout | Giảm cảnh báo sai theo bối cảnh được duyệt |
| T06 | Thêm phương tiện mới rồi nhanh chóng thu hồi phương tiện mạnh cuối | Cảnh báo chuỗi có rủi ro hạ cấp |
| T07 | Người dùng chỉ đổi nhãn hiển thị | Không nhầm thành thay secret hay chứng nhận phương tiện |
| T08 | Nhiều push liên tiếp cho cùng tài khoản | Phát hiện dồn dập và áp dụng kiểm soát gửi |
| T09 | Nhiều push denied/expired, sau đó một approved | Tăng ưu tiên điều tra |
| T10 | Cùng push callback được giao lại ba lần | Khử trùng; không tính thành ba quyết định |
| T11 | Nhiều SMS gửi lại do gateway chậm | Có ngữ cảnh delivery/retry, không tự khóa oan |
| T12 | Nhiều OTP verification failed nhưng ít lượt gửi | Vẫn phát hiện khả năng đoán mã |
| T13 | Đối thủ đổi nhiều challenge để né ngân sách thử | Giới hạn tổng theo account vẫn hoạt động |
| T14 | Nhiều tài khoản bị thăm dò từ nguồn phân tán | Có tương quan theo mẫu hành vi/tenant |
| T15 | Nhiều người dùng hợp lệ cùng IP NAT | Không chặn toàn mạng chỉ vì IP giống nhau |
| T16 | Đổi số/email trước reset MFA | Cảnh báo chuỗi thay kênh và recovery |
| T17 | Helpdesk reset nhiều account ngoài phạm vi | Cảnh báo và kiểm quyền backend |
| T18 | Reset được phê duyệt nhưng chưa thực hiện | Không ghi như thay đổi verifier đã hoàn tất |
| T19 | Thu hồi credential ở giao diện nhưng verifier vẫn chấp nhận | Báo lỗi nhất quán cần xử lý |
| T20 | Account A và B cùng email hiển thị ở hai tenant | Không ghép nhầm sự kiện |
| T21 | Dữ liệu nguồn đến trễ hoặc lệch thứ tự | Correlation dùng mốc thời gian đúng và xử lý late events |
| T22 | Event trùng `event_ref` do queue retry | Không đếm trùng |
| T23 | Nguồn log IdP tạm không có dữ liệu | Có cảnh báo mất độ phủ giám sát |
| T24 | Người dùng thiếu smartphone phải dùng phương thức khác | Có đường hợp lệ, không tự coi là kẻ tấn công |
| T25 | Tài khoản đặc quyền có credential lạ ACTIVE | Chuyển ứng phó ưu tiên cao |
| T26 | Cảnh báo bị đóng vì false positive | Ghi nguyên nhân, không tắt vĩnh viễn quy tắc |
| T27 | Chặn request flood gây khóa oan | Có cơ chế đánh giá/phục hồi quyền người dùng hợp lệ |
| T28 | Sau ứng phó, credential lạ đã REVOKED nhưng session cũ còn hoạt động | Runbook phát hiện và đánh giá phiên liên quan |

Mỗi ca nên kiểm cả **sự kiện gốc, kết quả tương quan, độ ưu tiên, hành động phản ứng, trạng thái verifier và audit**. Chỉ thấy một email cảnh báo được gửi không chứng minh hệ thống đã phát hiện hoặc xử lý chính xác.

## 22. Ba tình huống thực hành tổng hợp

### Tình huống A — Người dùng đổi điện thoại hợp lệ

Người dùng mất điện thoại cũ, thực hiện recovery đúng thủ tục, thêm passkey mới và xóa TOTP cũ. Hệ thống phát hiện chuỗi thay đổi trong 20 phút.

**Phân tích:** chuỗi có đặc điểm rủi ro nhưng có thể hợp lệ. Cần kiểm **bằng chứng xác minh chủ tài khoản, quyền của người xử lý, yêu cầu step-up, trạng thái credential mới/cũ và thông báo**. Nếu mọi điều kiện đạt, case có thể đóng với lý do hợp lệ, không xóa toàn bộ rule phát hiện.

**Bài học:** phát hiện chuỗi để kiểm chứng đúng, không dùng việc “có cảnh báo” làm bằng chứng kết tội.

### Tình huống B — Push fatigue và đăng ký phương tiện lạ

Một tài khoản có nhiều push denied, sau đó có một approved. Ngay tiếp theo xuất hiện một passkey mới ACTIVE rồi một phiên đăng nhập khác.

**Phân tích:** xác suất xảy ra chiếm tài khoản có thể cao hơn sự kiện push riêng lẻ. Cần nhanh chóng kiểm tra **nguồn đăng nhập, tính hợp lệ của phê duyệt, enrollment, quyền kiểm soát passkey mới, các phiên được cấp** và liên hệ chủ thật qua đường tin cậy. Nếu có căn cứ, thu hồi credential lạ và xử lý phiên liên quan.

**Bài học:** phản ứng phải bao phủ **đường truy cập bền vững và phiên**, không chỉ dừng gửi push.

### Tình huống C — Reset hàng loạt bởi công cụ hỗ trợ

Trong một ca trực, nhiều tài khoản có `recovery_executed` với cùng một operator, vượt mức thường thấy. Các tài khoản thuộc nhiều nhóm, một số có quyền đặc biệt.

**Phân tích:** có thể là chương trình hỗ trợ được phê duyệt, tài khoản operator bị chiếm hoặc lạm quyền. Kiểm **lịch thay đổi, phạm vi được duyệt, quyền thực thi, từng case và tình trạng phương tiện sau reset**. Nếu nghi lạm dụng, hạn chế quyền công cụ hỗ trợ và bảo toàn audit; không mặc định thu hồi tất cả authenticator của người dùng thật.

**Bài học:** quản lý đặc quyền hỗ trợ và phân tách nhiệm vụ là một phần của mô hình phát hiện MFA.

## 23. Checklist triển khai và vận hành

- [ ] Có event cho **bắt đầu, kiểm chứng, kích hoạt, thu hồi** authenticator; không gộp tất cả thành “MFA changed”.
- [ ] Phân biệt challenge **created/sent/approved/denied/expired** và OTP verification failed.
- [ ] Thu được sự kiện recovery, thay kênh, phê duyệt helpdesk và thay policy liên quan.
- [ ] Có account/tenant/credential/challenge/session/case reference để tương quan mà không cần lộ secret.
- [ ] Event được khử trùng; xử lý clock skew, late delivery, mất nguồn và thứ tự sai.
- [ ] Không dùng nhãn thiết bị, IP định vị hay thông tin do client khai làm bằng chứng xác thực duy nhất.
- [ ] Có quy tắc cho enrollment sau recovery, push fatigue, OTP flood, thay kênh và xóa yếu tố mạnh cuối.
- [ ] Rate limiting chống đoán mã/challenge flood **được thực thi tại hệ thống xác minh**, không chỉ cảnh báo.
- [ ] Luật dùng phạm vi thích hợp: challenge, account, tenant, đích nhận, session và nguồn.
- [ ] Có đánh giá mức ưu tiên theo **tác động và độ tin cậy bằng chứng**, đặc biệt với tài khoản quyền cao.
- [ ] Có điều kiện phân biệt rollout hợp lệ, đổi thiết bị, lỗi gateway và tình huống cần trợ năng.
- [ ] Runbook quy định ai kiểm tra, ai được hạn chế tài khoản, ai được thu hồi credential và cách phục hồi an toàn.
- [ ] Thao tác thu hồi được xác minh tại **verifier**, không chỉ danh mục giao diện.
- [ ] Sau sự cố đánh giá phiên/token, kênh recovery và phương tiện mới có khả năng truy cập lâu dài.
- [ ] Audit phục vụ điều tra nhưng không lưu OTP, seed, recovery code, khóa riêng, token phiên.
- [ ] Có đo thời gian phát hiện/phản ứng, cảnh báo đúng/sai, khóa oan và độ phủ dữ liệu.
- [ ] Cảnh báo và quy tắc được kiểm thử trên dữ liệu mô phỏng, đồng thời rà soát định kỳ theo mối đe dọa.

## 24. Bài tập áp dụng

**Bài 1 — Lập sơ đồ telemetry.** Vẽ IdP, dịch vụ enrollment, gateway SMS/push, helpdesk và SIEM. Với mỗi thành phần, nêu hai sự kiện đáng tin và một dữ liệu không nên coi là bằng chứng chắc chắn.

**Bài 2 — Thiết kế event.** Viết một bản ghi mẫu cho `factor_activated` có account, tenant, credential, session, thời gian và kết quả step-up. Liệt kê các secret không được ghi log.

**Bài 3 — Phân biệt dồn dập.** Một tài khoản có 12 SMS gửi lại nhưng chỉ một lần nhập mã; tài khoản khác có 12 lần nhập OTP sai nhưng không gửi lại. Nêu hai loại cảnh báo và cách phản ứng khác nhau.

**Bài 4 — Phát hiện chuỗi.** Sắp xếp sự kiện: recovery, đổi số, kích hoạt passkey, thu hồi TOTP và phiên mới. Nêu điều kiện làm chuỗi được ưu tiên cao nhưng chưa đủ kết luận gian lận.

**Bài 5 — Push fatigue.** Một loạt push `denied` kết thúc bằng một `approved`. Nêu dữ liệu cần kiểm để xác định phiên và hành động đã được chấp nhận, rồi đề xuất runbook phù hợp.

**Bài 6 — Chống false positive.** Một đợt rollout được phê duyệt tạo hàng trăm enrollment trong hai giờ. Thiết kế ngoại lệ có phạm vi và hạn dùng nhưng vẫn báo nếu step-up bị bỏ qua.

**Bài 7 — Multi-tenant.** Hai tài khoản cùng email hiển thị thuộc hai tenant khác nhau. Đề xuất khóa tương quan để không ghép sai sự kiện và cách bảo vệ dữ liệu người dùng.

**Bài 8 — Thu hồi thật.** Một cảnh báo báo khóa lạ đã bị xóa khỏi giao diện. Hãy liệt kê các kiểm chứng cần có để kết luận khóa không còn được verifier chấp nhận.

**Bài 9 — Đánh giá chất lượng luật.** Cho 100 cảnh báo, 20 được xác nhận là trường hợp đáng ngờ đúng. Tính precision minh họa và giải thích vì sao không thể suy ngay recall khi chưa biết số vụ bỏ sót.

**Bài 10 — Bảng kiểm vận hành.** Chọn mười ca ở mục 21, viết đầu vào mô phỏng, rule mong đợi, mức ưu tiên, người xử lý và bằng chứng kết quả từ verifier.

### Câu hỏi tự đánh giá

1. Đăng ký bắt đầu khác credential kích hoạt ở điểm nào?
2. Vì sao một burst SMS không đồng nghĩa brute-force OTP?
3. Push fatigue thường đi kèm kiểu chuỗi kết quả nào đáng chú ý?
4. Vì sao tên thiết bị và vị trí suy từ IP không đủ chứng minh gian lận?
5. Tại sao phải gắn event với account và tenant thay vì chỉ email?
6. Recovery và thay yếu tố có thể tạo thành một chuỗi chiếm tài khoản như thế nào?
7. Vì sao cần giám sát cả lần nhập mã sai và lần gửi mã?
8. Khi nào xóa yếu tố cuối cùng trở thành rủi ro hạ cấp chính sách?
9. `occurred_at` khác `received_at` ở điểm nào?
10. Vì sao hệ thống phát hiện phải khử trùng callback trùng?
11. SIEM có thay thế rate limiting và kiểm soát trạng thái ở verifier không?
12. Thế nào là bằng chứng mạnh về một credential đã ACTIVE?
13. Vì sao khóa account vĩnh viễn sau push flood có thể tạo DoS?
14. Điều gì cần kiểm sau khi thu hồi một authenticator trái phép?
15. Dữ liệu nào phải bị loại khỏi audit để tránh làm rò bí mật?
16. Vì sao cần đo cả độ trễ phản ứng và số người dùng bị khóa oan?

## 25. Ghi nhớ

- **Phát hiện MFA phải theo dõi vòng đời thật của credential và challenge**, không chỉ số lần người dùng bấm nút hoặc gateway báo đã gửi.
- **Đăng ký bất thường, push/OTP dồn dập và thay đổi yếu tố đáng ngờ** là ba nhóm tín hiệu khác nhau nhưng có thể hợp thành chuỗi chiếm tài khoản.
- **Nguồn dữ liệu, account/tenant binding và trạng thái verifier** quan trọng hơn nhãn thiết bị hoặc vị trí suy đoán.
- **Mức ưu tiên phụ thuộc tác động và độ tin cậy của bằng chứng.** Bất thường cần kiểm tra, không tự đồng nghĩa bị tấn công.
- **Rate limiting, chống replay và quyền thay yếu tố phải được thực thi tại dịch vụ**, không chờ hệ thống cảnh báo.
- **Runbook tốt xử lý cả credential mới, credential cũ, phiên, token và kênh recovery**, đồng thời giữ đường khôi phục đúng chủ tài khoản.
- **Giám sát có trách nhiệm phải giảm dữ liệu nhạy cảm, kiểm thử false positive và đo cả tác hại do khóa oan**, không chỉ tối đa hóa số cảnh báo.
