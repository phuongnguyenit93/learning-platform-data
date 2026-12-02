# Kiểm tra amr, acr, tính mới và mức bảo đảm khi xác thực qua SSO

## 1. Vấn đề: “đã SSO” không đồng nghĩa “đã đạt MFA”

Ứng dụng tích hợp SSO thường nhận token hoặc assertion từ Identity Provider (IdP) và tin rằng người dùng đã xác thực. Nhưng SSO có thể tái sử dụng một phiên cũ chỉ bằng mật khẩu, hoặc token không chứa bằng chứng phương thức đủ mạnh cho tác vụ hiện tại. Một ứng dụng đòi phishing-resistant MFA không thể suy từ sự tồn tại của ID token rằng yêu cầu đã được đáp ứng.

Bài này thiết kế kiểm thử các claim xác thực như **amr** (Authentication Methods References), **acr** (Authentication Context Class Reference) và **auth_time** trong OpenID Connect; ngữ cảnh xác thực tương ứng trong SAML; cùng chính sách freshness, step-up, token lifecycle và trust giữa IdP và ứng dụng.

## 2. Ý nghĩa và giới hạn các claim

- **amr** thường liệt kê phương thức đã tham gia xác thực (ví dụ password, otp hoặc phương thức khóa), nhưng từ vựng và cách kết hợp có thể phụ thuộc IdP. Không mặc định mọi giá trị hoặc tổ hợp đều là hai yếu tố độc lập. Claim có thể vắng mặt.
- **acr** thể hiện ngữ cảnh/lớp bảo đảm xác thực theo quy ước giữa bên cấp và bên nhận. Các giá trị thường do nhà cung cấp hoặc hệ thống định nghĩa; không tự coi chuỗi AAL2, loa2 hay mfa là bằng chứng tiêu chuẩn nếu chưa có mapping và cam kết triển khai rõ.
- **auth_time** là thời điểm phiên chủ thể được xác thực theo ý nghĩa của IdP, không nhất thiết là thời điểm vừa hoàn tất step-up ở ứng dụng hiện tại. Phải hiểu cách IdP cập nhật khi có MFA và khả năng prompt tương tác.
- **max_age**, **acr_values**, **prompt** và các tham số request có thể đề nghị yêu cầu xác thực mới hoặc ngữ cảnh cao hơn; việc gửi tham số không tự chứng minh IdP đã đáp ứng. Phải kiểm tra response thực tế.
- Với SAML, kiểm tra AuthnContextClassRef, thời điểm AuthnInstant, điều kiện assertion và chính sách xác thực của liên kết federation.

Các claim đều chỉ có giá trị khi token/assertion đã được xác minh cryptographically và context của issuer/audience/subject/tenant đúng. Không chấp nhận claim do browser gửi trực tiếp.

## 3. Ranh giới tin cậy trong một luồng OIDC

Ví dụ: ứng dụng A yêu cầu tài nguyên thường, ứng dụng B cùng SSO yêu cầu thao tác quản trị. IdP có thể trả login “êm” cho A từ phiên cũ; B cần step-up đủ mạnh và mới. B phải đánh giá kết quả xác thực từ IdP theo chính sách của riêng B chứ không chỉ sử dụng cookie ứng dụng A.

Kiểm thử theo thứ tự:
1. Bắt đầu authorization request gắn state/nonce/PKCE (theo flow phù hợp).
2. Nhận authorization response, bảo vệ chống CSRF/mix-up và kiểm tra code đúng client/redirect.
3. Backend xác minh ID token hoặc dữ liệu tương đương: chữ ký, issuer, audience, expiry, nonce, subject và các yêu cầu giao thức khác.
4. Diễn giải amr/acr/auth_time bằng mapping **được quản trị và version hóa**.
5. So sánh với policy của tài nguyên: required assurance, phương thức, thời hạn freshness và nhu cầu transaction binding.
6. Nếu chưa đạt, từ chối quyền nhạy cảm và yêu cầu step-up, rồi kiểm tra lại response mới.

Token hợp lệ về chữ ký nhưng assurance không đạt phải được xử lý là **authenticated-but-insufficient**, không phải cứ xác thực thành công là được cấp quyền.

## 4. Ma trận kiểm thử claim và thời gian

| ID | Đầu vào trong lab | Kết quả cần kiểm |
| --- | --- | --- |
| S01 | amr chỉ phản ánh password; policy cần MFA | Không cấp quyền nhạy cảm |
| S02 | amr có otp; policy cần phishing-resistant | Không nâng lên assurance không chứng minh được |
| S03 | acr thiếu hoặc không biết mapping | Fail closed hoặc policy xử lý rõ; không tự giả định mạnh |
| S04 | acr giá trị mạnh nhưng token issuer khác trust config | Từ chối do trust |
| S05 | auth_time quá cũ so với freshness requirement | Yêu cầu xác thực mới/step-up |
| S06 | auth_time còn mới, nhưng phương thức không đạt | Vẫn từ chối tài nguyên cần phương thức mạnh |
| S07 | max_age=0 được yêu cầu nhưng IdP trả phiên cũ | Detect không đạt chính sách |
| S08 | prompt=none với SSO session chưa đủ | Trả tương tác cần thiết hoặc deny, không cho qua |
| S09 | Token dành cho client A dùng ở client B | Từ chối sai audience |
| S10 | ID token hợp lệ nhưng session app đã revoke | Không hồi sinh session bị thu hồi |
| S11 | IdP thay mapping acr/amr | Bắt mismatch, không âm thầm nới policy |
| S12 | Refresh token tạo token mới sau policy tăng | Không dùng claims cũ để vượt step-up |

Thêm kiểm thử cho người dùng đổi tài khoản giữa các tab, link federation mới, logout toàn cục và trình duyệt có nhiều session. Chỉ quan sát UI có trang đăng nhập lại là không đủ bằng chứng về assurance.

## 5. Ví dụ cấu hình policy kiểm thử

~~~yaml
resource_policies:
  ordinary_dashboard:
    accepted_assurance_contexts: [baseline_mfa]
    max_auth_age_seconds: 43200
  admin_action:
    accepted_assurance_contexts: [phishing_resistant_verified]
    max_auth_age_seconds: 300
    require_step_up: true
  transaction_approval:
    accepted_assurance_contexts: [phishing_resistant_verified]
    max_auth_age_seconds: 120
    require_transaction_binding: true
identity_provider_mapping:
  issuer: https://idp.example.test
  acr_to_assurance:
    urn:example:baseline: baseline_mfa
    urn:example:strong: phishing_resistant_verified
~~~

Đây là fixture mẫu, các URI/TTL/chính sách chỉ để thử nghiệm. Mapping "strong" phải được kiểm chứng bằng cấu hình IdP và thực tế factor đã dùng; một chuỗi acr do IdP khai không đủ nếu chính IdP không bảo đảm ý nghĩa đó.

## 6. Kiểm thử tính mới và step-up

Đặt thời điểm cố định trong môi trường thử. Xác thực người dùng tại T0, mở ứng dụng A ở T0+2 phút, rồi truy cập thao tác B tại T0+20 phút khi policy B cần độ mới dưới năm phút. Gửi yêu cầu step-up, xác minh B không được cấp quyền trước response mới và so sánh auth_time/method/assurance mới.

Lặp với các sai lệch: IdP trả token mới nhưng giữ auth_time cũ, token từ ứng dụng A được replay sang B, người dùng hủy step-up, token refresh mà không tương tác, policy thay đổi ngay giữa flow và session SSO bị hủy từ IdP. Chốt kết quả theo trạng thái server ở ứng dụng B.

Nếu auth_time là thời điểm đăng nhập mật khẩu ban đầu trong khi MFA xảy ra sau đó, phải có hợp đồng claim/đối chiếu thời điểm của phương thức mạnh. Không tự đoán rằng token vừa ký đồng nghĩa factor vừa được sử dụng.

## 7. SAML và federation đa nhà cung cấp

Với SAML, cần xác minh chữ ký, Issuer, AudienceRestriction, Recipient, InResponseTo, Conditions/NotBefore/NotOnOrAfter và SubjectConfirmation, rồi mới diễn giải AuthnStatement/AuthnContext. Không dùng giá trị context từ assertion chưa verify hoặc từ nguồn chưa được tin cậy.

Trong liên kết qua nhiều IdP, hai nhà cung cấp có thể dùng cùng nhãn nhưng ý nghĩa chính sách khác nhau. Tạo test cùng user với IdP X và IdP Y; policy ứng dụng phải dựa trên mapping theo **issuer**, không mapping toàn cục theo chuỗi acr. Kiểm thử account linking và claim subject khi email đổi để tránh gán sai assurance cho tài khoản khác.

## 8. Test tự động, giám sát và fail closed

Test harness nên có IdP giả hoặc test tenant có khả năng phát ID token/assertion với trường hợp hợp lệ và cố ý sai. Không dùng private key sản xuất để ký test tokens. Với mọi case cần kiểm tra quyết định authorize ở API, số token/session được cấp, phiên bản policy, audit event, thời điểm auth_time và correlation ID; không chỉ kiểm tra mã HTTP.

Khi IdP không cung cấp claim cần thiết, ứng dụng cần lựa chọn rõ: yêu cầu tương tác mới, dùng cơ chế đáng tin khác theo chính sách, hoặc từ chối quyền nhạy cảm. Không tự fallback sang “authenticated=true”. Cache assurance phải có scope session/client/audience, TTL và invalidation khi revoke hay policy tăng.

Quan sát tỷ lệ step-up thất bại, phương thức không đáp ứng, claim vắng mặt, IdP lỗi và phiên bị từ chối. Không log raw token hoặc dữ liệu nhạy cảm; việc gỡ lỗi có thể lưu token hash/correlation ID trong môi trường bảo vệ.

## 9. Bài tập và gate PASS

1. Cho ba ID token giả: một password-only mới, một TOTP cũ, một passkey mới. Xác định policy baseline và admin_action chấp nhận loại nào, giải thích cả phương thức lẫn freshness.
2. Thiết kế test token hợp lệ chữ ký nhưng sai audience, issuer hoặc nonce; chứng minh app từ chối trước khi xét acr.
3. Mô phỏng khi IdP trả acr “strong” nhưng auth_time cũ; xác định cách fail closed.
4. Viết test cho refresh token và silent SSO sau khi chính sách được nâng cấp; không sử dụng lại assurance đã cũ.
5. So sánh kiểm thử tương đương qua OIDC và SAML và nêu trường nào có ý nghĩa gần nhau nhưng không hoàn toàn giống.

**Gate PASS:** mọi quyền nhạy cảm được quyết định từ response xác thực đã verify, mapping theo issuer được quản trị, assurance đúng phương thức, freshness được đo từ mốc có ý nghĩa, step-up thực sự được thực hiện và không có đường vòng qua cache/token refresh/SSO.
