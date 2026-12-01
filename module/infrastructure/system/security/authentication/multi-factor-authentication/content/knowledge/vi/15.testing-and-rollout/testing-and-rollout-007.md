# Ma trận kiểm thử theo phương thức, loại tài khoản và chính sách

## 1. Vì sao một ca đăng nhập thành công chưa đủ

Một ứng dụng có thể xác thực TOTP đúng với nhân viên nhưng lại cho quản trị viên dùng SMS dù chính sách yêu cầu phương thức chống phishing; hoặc từ chối người dùng hợp lệ trong khi cho service account đăng nhập qua giao diện người dùng. Ma trận kiểm thử phải bao phủ **ba chiều kết hợp**: phương thức xác thực, loại tài khoản và chính sách áp dụng. Thêm chiều trạng thái phiên, thiết bị, rủi ro và giai đoạn vòng đời để kiểm tra các ranh giới thật sự.

Mục tiêu không phải tạo mọi tổ hợp toán học bằng mọi giá. Cần ưu tiên các tổ hợp có thể làm giảm bảo đảm, tạo ngoại lệ sai, bỏ qua MFA hoặc khiến người dùng không thể đăng nhập. Ma trận phải giúp giải thích tại sao một yêu cầu được chấp nhận hay từ chối và xác minh quyết định đó ở máy chủ.

## 2. Chuẩn hóa thuật ngữ và biến đầu vào

**Phương thức** không luôn tương đương **yếu tố**. Mật khẩu và PIN đều thường thuộc nhóm kiến thức; OTP được gửi SMS có hạn chế chống phishing và rủi ro SIM swap; TOTP do người dùng nhập cũng dễ bị phishing proxy; khóa FIDO2/passkey với kiểm tra origin/RP ID có khả năng chống phishing theo cách OTP không có. Sinh trắc học kích hoạt khóa cục bộ không có nghĩa server nhận và lưu mẫu vân tay.

**Loại tài khoản** cần tách ít nhất:
- Người dùng thường trong tổ chức; người dùng khách/đối tác; nhân viên tuyến đầu.
- Quản trị viên đặc quyền và người phê duyệt giao dịch nhạy cảm.
- Tài khoản phục hồi/truy cập khẩn cấp do quy trình riêng quản lý.
- Tài khoản dịch vụ và workload identity: không áp dụng lưu đồ MFA tương tác như tài khoản con người.
- Tài khoản chưa đăng ký MFA, đã đăng ký, bị khóa, đang bị điều tra sự cố hoặc có ngoại lệ có thời hạn.

**Chính sách** cần ghi thành yêu cầu có thể kiểm thử: phương thức được phép, mức bảo đảm tối thiểu, thời gian xác thực mới nhất, nhóm tài nguyên, thiết bị đáng tin, đánh giá rủi ro và cơ chế recovery. “MFA enabled” là trạng thái cấu hình, không phải bảo đảm rằng phiên cụ thể đã thỏa một chính sách cụ thể.

## 3. Thiết kế ma trận có thứ tự ưu tiên

Một bộ tối thiểu minh họa:

| Tài khoản | Phương thức / trạng thái | Chính sách | Kết quả dự kiến |
| --- | --- | --- | --- |
| Nhân viên | TOTP hợp lệ | MFA cơ bản cho tài nguyên thường | Có thể cho phép nếu policy chấp nhận TOTP |
| Nhân viên | Password + PIN | Yêu cầu hai yếu tố độc lập | Từ chối; không phải hai factor |
| Quản trị viên | SMS OTP | Bắt buộc phishing-resistant | Từ chối dù OTP đúng |
| Quản trị viên | Passkey phù hợp, UV thỏa | Bắt buộc phishing-resistant | Cho phép khi tất cả ràng buộc và phiên đúng |
| Đối tác | Khóa FIDO2 chưa đăng ký | Enrollment và login | Không nhận credential chưa được bind vào tài khoản |
| Người dùng đã đăng ký | Mã OTP từ phiên khác | MFA cho phiên hiện tại | Từ chối |
| User có ngoại lệ đã hết hạn | SMS/các bước yếu | Policy mạnh hiện hành | Từ chối ngoại lệ cũ |
| Service account | Không có thao tác người dùng | Chính sách workload | Áp dụng credential workload riêng, không “bypass” policy của con người |
| Người dùng mất thiết bị | Recovery token hợp lệ | Quy trình phục hồi | Bắt buộc kiểm tra một lần, TTL và bằng chứng nhận dạng |

Thêm các ô âm tính: không có factor, token không đủ scope, yếu tố đã thu hồi, tài khoản bị vô hiệu, sai tenant, phiên bị hủy, thử sai quá giới hạn, phương thức bị tắt và request giả mạo chỉ đổi trường JSON.

Mỗi ô phải được định nghĩa đủ cụ thể để kiểm thử được. Cột “cho phép” phải dẫn tới phạm vi phiên/claim phù hợp, không chỉ HTTP 200; cột “từ chối” phải xác nhận không tồn tại bất kỳ token hay cookie hậu xác thực hợp lệ.

## 4. Policy engine và nguồn chuẩn quyết định

Trong hệ thống thực tế, chính sách có thể nằm ở IdP, ứng dụng, bộ gateway hoặc kết hợp. Phải xác định nguồn quyết định chuẩn và tránh “split brain”: IdP yêu cầu passkey nhưng API nội bộ chỉ kiểm tra trường mfa=true do client gửi. Máy chủ phải kiểm tra assurance/trust theo kết quả xác thực có thể kiểm chứng, phiên và audience, không tin claim tự khai từ trình duyệt.

Thiết kế một hàm quyết định để kiểm thử bằng cùng bộ quy tắc:

~~~text
authorize(request, account, session, policy):
    assert account.active
    assert request.tenant == account.tenant
    assert session.valid && session.bound_to(account)
    require policy.allowed_methods.includes(session.auth_method)
    require session.assurance >= policy.required_assurance
    require session.auth_time meets policy.freshness_window
    require transaction_context bound if policy.requires_transaction_binding
    return ALLOW only if every applicable requirement passed
~~~

Đây là pseudocode khái niệm, không phải triển khai sản xuất. So sánh mức bảo đảm không nhất thiết là phép toán số đơn giản: cần bảng ánh xạ phương thức và kết quả thực tế, tránh coi một chuỗi “AAL2” do client gửi là chứng cứ.

## 5. Chiến lược tạo dữ liệu test

Tách dữ liệu theo tenant để thử account mix-up. Với mỗi tài khoản, chuẩn bị phương tiện test giả/lab, không dùng bí mật thật. Seed credential với các trạng thái: active, pending confirmation, revoked, expired, lost, compromised. Seed session với các trạng thái: chưa MFA, đã MFA, hết hạn, thỏa bảo đảm thấp, thỏa bảo đảm cao, step-up cũ và phiên tạo trên thiết bị khác.

Dùng **pairwise testing** để giảm số tổ hợp cho kiểm thử hồi quy, nhưng bắt buộc giữ toàn bộ tổ hợp rủi ro cao theo threat model: quản trị+phương thức yếu; recovery+thay phương tiện; trust-device+policy mới; cross-tenant+SSO; API cũ+MFA bắt buộc. Không để thuật toán pairwise bỏ sót những case này.

Ví dụ manifest test dễ mở rộng:

~~~yaml
- case: ADMIN_SMS_DENIED
  account_type: privileged
  method: sms_otp
  policy: phishing_resistant_required
  expected:
    decision: deny
    issued_session: false
    audit_reason: insufficient_authentication_method
- case: STAFF_TOTP_ALLOWED
  account_type: workforce
  method: totp
  policy: baseline_mfa
  expected:
    decision: allow_if_session_bound
    audit_reason: policy_satisfied
~~~

YAML chỉ là fixture minh họa; cấu trúc hệ thống có thể khác. Tránh đưa seed secrets vào commit hoặc log CI.

## 6. Các cổng kiểm tra trước khi đánh dấu PASS

Với case thành công, xác minh: tài khoản đúng, tenant đúng, chính sách version đúng, phương thức đã verify thật, challenge chưa hết hạn/chưa dùng, assurance/claim được cấp chính xác, cookie được bảo vệ và audit event có correlation ID. Với case từ chối, kiểm tra không có token được cấp, không có session cũ vô tình nâng cấp, không có API phụ trả kết quả thành công và thông báo lỗi không tiết lộ yếu tố bí mật.

Đặc biệt kiểm thử **tính nhất quán giữa giao diện và API**. Cùng một chính sách được gọi qua web, mobile, CLI, GraphQL/REST và các endpoint legacy phải cho kết quả tương đương. Một giao diện ẩn nút SMS không đủ; attacker vẫn có thể gọi API để yêu cầu method=sms.

Nếu tổ chức có trusted-device hoặc remember-device, thử thay thiết bị, reset cookie, mất khóa, thay policy, hết hạn và đăng nhập account khác trên cùng máy. Không biến một cookie trình duyệt thành quyền bỏ qua mọi step-up vô thời hạn.

## 7. Trạng thái chuyển tiếp và thay đổi chính sách

Ma trận không chỉ xét snapshot. Xây chuỗi chuyển trạng thái:

1. Tài khoản mới → đăng ký yếu tố → xác minh đăng ký → phiên đầu tiên.
2. Yếu tố bị báo mất → thu hồi → đăng nhập bằng yếu tố cũ → thử đăng ký yếu tố mới.
3. Nhóm người dùng chuyển sang policy mạnh hơn → session cũ còn sống → truy cập tài nguyên yêu cầu step-up.
4. Người dùng có ngoại lệ tạm → hết hạn ngoại lệ → thử dùng token có claim cũ.
5. SSO provider đổi cấu hình → downstream app nhận claim cũ → yêu cầu session mới đủ assurance.

Bằng chứng phải cho thấy policy mới áp dụng ở ranh giới tài nguyên, bao gồm session refresh. Không giả định logout hoặc đăng nhập mới luôn diễn ra ngay sau thay đổi cấu hình.

## 8. Phân quyền kiểm thử và bảo vệ dữ liệu

Fixture test phải sử dụng tenant/account riêng, không dùng điện thoại thật hay backup code của người dùng sản xuất. Người chạy CI chỉ có quyền tạo dữ liệu test, không được tự thay policy production. Thu thập log mà không lưu raw OTP, recovery code, private key hoặc dữ liệu sinh trắc học. Dấu thời gian được đồng bộ; hệ thống ghi rõ phiên bản ứng dụng, policy và provider.

Khi test thất bại, báo cáo phải chỉ rõ đầu vào, precondition, expected, actual, cách tái hiện, ảnh hưởng tới bảo đảm và owner xử lý. Không ghi “MFA bị lỗi” chung chung vì sẽ không thể xác định nơi sửa.

## 9. Bài tập và checklist

**Bài tập:** Cho một công ty có hai tenant, hai nhóm tài khoản, ba phương thức TOTP/SMS/passkey và ba policy baseline/privileged/step-up. Tạo 12 case ưu tiên, trong đó có ít nhất bốn case negative về bypass hoặc downgrade. Thêm trạng thái thiết bị bị mất, ngoại lệ hết hạn và phiên SSO đã cũ. Giải thích cách chọn bộ tối thiểu mà vẫn bao phủ rủi ro cao.

**Checklist nghiệm thu:** mọi loại tài khoản có chính sách rõ; phương thức không bị đếm sai yếu tố; có test positive/negative; kiểm tra binding user/tenant/session; kiểm tra enforcement ở API; có test recovery/enrollment; có bằng chứng claim/assurance/freshness; không còn đường vòng; và thất bại được ghi đủ dữ kiện để điều tra.

Một ma trận tốt biến lời hứa “MFA bắt buộc” thành tập mệnh đề kiểm chứng được: ai, dùng phương thức gì, vào tài nguyên nào, trong trạng thái và thời điểm nào, với kết quả gì.
