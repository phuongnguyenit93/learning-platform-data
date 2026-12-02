# Reauthentication — Xác thực lại trước hành động rủi ro cao

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, một quyết định cấp quyền phải xét **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**. Chương **High-risk action** áp dụng nguyên tắc này cho các thao tác có hậu quả lớn: xóa tenant, chuyển quyền sở hữu, cấp quyền quản trị, đổi tài khoản nhận thanh toán, xuất dữ liệu nhạy cảm, tạo khóa API có đặc quyền hoặc thay đổi phương thức xác thực.

**Reauthentication (xác thực lại)** là việc yêu cầu principal đang có phiên đăng nhập cung cấp **bằng chứng xác thực mới**, với độ bảo đảm phù hợp, trước khi thực thi một hành động nhạy cảm. Phiên đăng nhập vẫn có thể còn hợp lệ để đọc trang thông thường, nhưng hệ thống không vì thế mà được bỏ qua bước xác nhận mới cho thao tác nguy hiểm.

Ví dụ: Bob là quản trị viên tenant `org_a` và đã đăng nhập từ buổi sáng. Lúc 15:30, Bob muốn chuyển toàn bộ quyền quản trị tenant sang một người khác. Nếu trình duyệt bị đánh cắp session cookie, kẻ tấn công có thể dùng phiên cũ để thử lệnh đó. Yêu cầu xác thực lại bằng phương thức đủ mạnh sẽ tạo một **ranh giới bảo mật bổ sung**, nhưng phải được kết hợp với **authorization** theo đúng tenant/action/resource và với xác nhận ý định giao dịch; bản thân một mã OTP hoặc một nút “Xác nhận” không tự tạo quyền chuyển quản trị viên.

> **Nguyên tắc cốt lõi:** **Xác thực lại chứng minh mức độ tin cậy mới về chủ thể; authorization quyết định chủ thể đó có được làm hành động này hay không.** Cả hai phải được server xác minh theo đúng phiên, tenant, tài nguyên, ý định và thời điểm. Bằng chứng xác thực lại không được là một tấm vé dùng lại vô hạn hoặc đổi sang hành động khác.

Bài học dùng SaaS nhiều tenant và các ví dụ TypeScript/SQL giả mã để minh họa. Các hạn mức, thời gian và policy trong ví dụ là **giả định giáo dục**, không phải giá trị bắt buộc cho mọi sản phẩm. Cơ chế cụ thể phải được rà soát theo threat model, tiêu chuẩn và yêu cầu vận hành của hệ thống.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **authentication**, **reauthentication**, **MFA**, **step-up authentication**, **transaction authorization** và **business authorization**.
2. Xác định các hành động rủi ro cao cần bằng chứng xác thực mới theo **action, resource, tenant và context**.
3. Thiết kế luồng challenge/verification, phiên xác thực và bằng chứng xác thực lại **ngắn hạn, phạm vi hẹp, chống replay**.
4. Ràng buộc bằng chứng với actor đã xác thực, session, action, tenant, resource và **ý định giao dịch đã chuẩn hóa**.
5. Đánh giá tính phù hợp của password, TOTP, push, WebAuthn/passkey và phương thức phục hồi theo mức rủi ro.
6. Đặt PEP/PDP/PIP tại server, tái kiểm quyền và trạng thái nghiệp vụ trước khi thực thi thay vì tin UI hoặc claim client.
7. Chống race, account switching, session theft, MFA fatigue, CSRF, phishing, replay và TOCTOU.
8. Thiết kế audit an toàn, UX thông báo rõ ràng và các test khẳng định **không có side effect khi từ chối**.

## 2. Phân biệt năm khái niệm dễ nhầm

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Authentication** | Ai đang sử dụng phiên này? | Đăng nhập với passkey hoặc password + MFA |
| **Reauthentication** | Có bằng chứng **mới** rằng đúng chủ thể vẫn đang kiểm soát phiên không? | Xác minh lại bằng passkey trước khi đổi tài khoản nhận tiền |
| **MFA** | Đã dùng từ hai **loại yếu tố độc lập** phù hợp chưa? | Password + authenticator OTP; passkey đa yếu tố phù hợp có user verification |
| **Step-up authentication** | Hành động này có cần **mức bảo đảm cao hơn** mức hiện tại không? | Yêu cầu WebAuthn user verification cho action high-risk |
| **Authorization** | Chủ thể hiện tại có quyền thực hiện **action trên resource trong tenant/context** không? | Chỉ billing_admin@org_a được đổi payout account org_a |
| **Transaction authorization / intent binding** | Người dùng có xác nhận **chính giao dịch với các chi tiết nhạy cảm này** không? | Xác nhận chuyển khoản tới tài khoản X số tiền Y, không chỉ “tiếp tục” |

**Reauthentication không đồng nghĩa MFA.** Một hệ thống có thể yêu cầu người dùng nhập lại password và gọi đó là reauthentication, nhưng nếu threat model chống đánh cắp mật khẩu/phishing, cách đó có thể không đủ. Ngược lại, một authenticator mạnh đã dùng khi đăng nhập có thể cần **fresh assertion mới** và xác minh user verification trước action nhạy cảm.

**MFA không đồng nghĩa authorization.** Bob có thể hoàn tất MFA thành công nhưng vẫn không phải billing admin của tenant B. **Transaction authorization không đồng nghĩa chữ ký điện tử pháp lý**; nó là kỹ thuật ràng buộc xác nhận với nội dung giao dịch theo thiết kế sản phẩm.

## 3. Tại sao phiên hợp lệ vẫn có thể thiếu độ bảo đảm?

Một session cookie hoặc access token trả lời rằng request đang gắn với một phiên/identity hợp lệ theo điều kiện xác minh. Nó không luôn cho biết:

- Principal có còn trực tiếp kiểm soát thiết bị không.
- Session đã đăng nhập từ bao lâu và có bằng chứng xác thực mới không.
- Thiết bị có bị đánh cắp hoặc phiên có bị sao chép không.
- Trình duyệt có đang bị script độc hại/malware can thiệp không.
- Chủ thể có thực sự xác nhận **giao dịch cụ thể** hay chỉ bị lừa nhấn nút.
- Quyền và tenant membership có thay đổi kể từ lúc session được tạo không.
- Authenticator ban đầu có đạt assurance level yêu cầu cho action hiện tại không.

Ví dụ policy:

```text
User session:
  principalId = user_bob
  authenticatedAt = 09:00
  sessionActive = true
  originalAssurance = standard

Action:
  tenant:transfer-primary-admin @ org_a
  requestedAt = 15:30

Requirement:
  action permission + recipient eligibility
  fresh user verification / strong authenticator
  bounded reauth age
  proof bound to this transaction
  repeat authorization and commit checks
```

Thời gian session hoạt động 6 giờ **không tự làm session sai**, nhưng có thể vượt **freshness requirement** của thao tác. Cần tách **session lifetime** khỏi **reauth freshness window**.

## 4. Mô hình tấn công đối với thao tác rủi ro cao

| Tình huống | Rủi ro | Lớp kiểm soát liên quan |
| --- | --- | --- |
| Kẻ tấn công có session cookie còn hạn | Gọi API bằng phiên hiện tại | Fresh reauthentication, session binding, policy |
| Người dùng bị phishing password/OTP | Vượt reauth yếu | Phương thức chống phishing (ví dụ WebAuthn), origin/RP checks |
| Tấn công MFA push fatigue | Người dùng chấp nhận push ngoài ý muốn | Number matching/intent context, rate limiting, phương thức mạnh |
| Script độc hại trong trang | Thay form/action hoặc đánh cắp dữ liệu trình duyệt | XSS defense, intent binding, server-side validation, hạn chế token |
| CSRF trên endpoint đổi quyền | Browser bị ép gửi request | CSRF defense + reauth + authorization |
| Actor đổi tenant sau reauth | Dùng proof tenant A cho B | Tenant binding |
| Proof được sao chép qua hai tab | Replay action khác hoặc action hai lần | One-time consumption + action/intent binding |
| Account switch trong cùng browser | Proof Bob được gán sang Alice | Principal/session binding |
| Role bị revoke sau khi vượt MFA | Ghi trái quyền tại commit | Current authorization + transaction/authority guard |
| Worker xử lý command muộn | Token proof cũ bị tin vô hạn | Expiry, workload identity, execution-time policy |
| Quên mật khẩu/chuyển thiết bị | Quy trình recovery yếu hơn action policy | Recovery assurance, cooldown/risk/secondary approval |

**Không tuyên bố reauthentication loại bỏ hoàn toàn session hijack.** Nếu attacker kiểm soát chính thiết bị đã đăng nhập hoặc lừa người dùng xác nhận giao dịch, cần thêm bảo vệ như intent binding, transaction-specific confirmation, anomaly detection, independent approval và audit.

## 5. Xác định action nào phải reauthenticate

Không nên chỉ dựa vào tên route hoặc “chỉ trang admin mới cần”. Xác định rủi ro dựa trên **tác động, quyền, dữ liệu, tính không thể đảo ngược, giá trị tài chính, phạm vi tenant và ngữ cảnh**.

| Hành động minh họa | Vì sao nguy hiểm | Điều kiện bổ sung có thể áp dụng |
| --- | --- | --- |
| `tenant:delete` | Xóa phạm vi dữ liệu lớn | Reauth mạnh, hai bước xác nhận, retention, approval |
| `tenant:transfer-primary-admin` | Mất quyền kiểm soát tenant | Reauth, xác minh người nhận, SoD |
| `member:grant-admin` | Leo thang đặc quyền | Reauth + permission theo tenant + audit |
| `billing:change-payout-account` | Chuyển hướng tiền | Reauth mạnh, bind chi tiết tài khoản, risk check |
| `api-key:create-privileged` | Tạo thông tin xác thực có đặc quyền | Reauth, scope/TTL tối thiểu, hiển thị secret một lần |
| `security:disable-mfa` | Hạ bảo vệ tài khoản | Reauth phù hợp, phương thức phục hồi bảo đảm |
| `document:export-sensitive` | Rò rỉ dữ liệu hàng loạt | Reauth, scope/field permission, download check |
| `audit:delete-retention` | Phá hủy bằng chứng | Quyền riêng, approval độc lập; có thể cấm hoàn toàn |
| `profile:change-display-name` | Thường rủi ro thấp | Không nhất thiết reauth |

**Reauthentication là một policy obligation có điều kiện**, không phải thứ mọi action đều phải thực hiện. Ví dụ `member:grant-admin` có thể cần reauth khi cấp `owner` nhưng không cần cho vai trò ít quyền trong môi trường cụ thể. Tránh thiết kế “mọi POST đều phải nhập lại password” gây mệt mỏi, làm người dùng bấm chấp thuận theo thói quen.

## 6. Quyết định theo subject–action–resource–context

Một request:

```text
subject:
  authenticatedPrincipal = Bob
  sessionId = s_bob_891
  identityStatus = active
  membership = billing_admin@org_a

action:
  billing:change-payout-account

resource:
  tenant = org_a
  payoutConfiguration = payout_org_a
  revision = 42

context:
  reauthentication method/assurance
  reauthenticatedAt
  risk signals and MFA enrollment state
  request intent: newBankFingerprint = B123...
  policyVersion = billing-policy-v8
```

Một quyết định `Permit` có thể cần **đồng thời**:

1. Session đã xác thực của Bob còn hiệu lực.
2. Bob là billing admin **trong tenant thật** của cấu hình payout.
3. Không có explicit deny/suspension/delegation restriction áp dụng.
4. Reauthentication đạt phương thức, mức bảo đảm và độ tươi theo policy cho action.
5. Proof chưa dùng, thuộc đúng session/principal/tenant/action/resource.
6. Proof/confirmation khớp **ý định giao dịch** được server chuẩn hóa.
7. Resource hiện hành còn ở revision/trạng thái được phép thay đổi.
8. Không vi phạm dual control, cooldown, risk policy hoặc các obligation khác.

Nếu một điều kiện bắt buộc không có bằng chứng, không được coi nó là “mặc định đúng”.

## 7. Reauthentication là obligation, không thay permission

Một policy engine có thể trả:

```text
Decision:
  effect = Challenge
  requiredAssurance = phishing_resistant_with_user_verification
  maxReauthAgeSeconds = 180
  bindToIntent = true

After successful verification:
  effect = Permit   (chỉ nếu permission và business constraints vẫn thỏa)
```

`Challenge` ở đây là **trạng thái quy trình ứng dụng** yêu cầu bước xác thực bổ sung, **không phải một effect PDP phổ quát** của mọi engine. Một PDP khác có thể trả `Permit` kèm nghĩa vụ `fresh-reauth` hoặc `Deny` với lý do `STEP_UP_REQUIRED`. Hệ thống cần một hợp đồng rõ:

- **Deny / NotApplicable:** không có permission phù hợp, không thực thi.
- **Indeterminate:** nguồn facts/authenticator/policy unavailable, không thực thi.
- **Eligible but needs step-up:** có khả năng thực thi nếu hoàn thành obligation, chưa có quyền commit.
- **Permit with satisfied obligations:** kiểm lại các điều kiện và guard trước side effect.

**Không chạy mutation khi chỉ mới trả `Challenge`.** Một frontend hiển thị reauth modal không làm backend tự hiểu action đã được bảo vệ.

## 8. Luồng tổng thể: từ click đến commit

```mermaid
flowchart TD
  A["Client gửi ý định hành động rủi ro cao"] --> B["Server PEP: authenticate + parse intent"]
  B --> C["Load resource/tenant thật + authorization precheck"]
  C --> D{"Eligible và policy facts đầy đủ?"}
  D -->|Deny| X["403/404; không side effect"]
  D -->|Indeterminate| Y["503; fail closed"]
  D -->|Có| E{"Có fresh proof phù hợp action/intention?"}
  E -->|Chưa có| F["Tạo pending action + challenge ngắn hạn"]
  F --> G["User verification bằng authenticator phù hợp"]
  G --> H["Verify origin/RP/challenge/identity/assurance"]
  H --> I["Phát hành reauth proof giới hạn scope"]
  I --> J["Client submit intent + proof"]
  E -->|Đã có| J
  J --> K["Re-authenticate session + check proof integrity/binding/expiry"]
  K --> L["PDP reauthorize + current resource/version"]
  L --> M{"Permit và proof chưa dùng?"}
  M -->|Không| Z["Reject; không side effect"]
  M -->|Có| N["Atomic consume proof + transaction guard"]
  N --> O{"Commit thành công?"}
  O -->|Không| W["Conflict/rollback; xử lý proof theo contract"]
  O -->|Có| P["Audit/outbox + response an toàn"]
```

**Tách rõ:** reauth trước khi trình bày confirmation, nhưng **không thay thế bước authorize ở final request**. Nếu người dùng đổi thông tin giao dịch sau khi xác thực lại, phải tạo intent/proof mới hoặc quy trình tương đương đã được thiết kế bảo vệ thay đổi đó.

## 9. Session freshness và phương thức xác thực

Thời gian liên quan:

| Thời điểm | Ý nghĩa |
| --- | --- |
| `sessionAuthenticatedAt` | Lần xác thực khởi tạo session |
| `lastVerifiedAt` | Lần xác thực lại được xác minh bởi server |
| `challengeIssuedAt` | Khi challenge được phát hành |
| `proofIssuedAt` | Khi bằng chứng reauth có hiệu lực |
| `proofExpiresAt` | Hạn cuối proof có thể được dùng |
| `actionRequestedAt` | Request final action đến server |
| `actionCommittedAt` | Khi business transaction thành công |

Một ví dụ giả định:

```text
Session duration: 12 hours
High-risk action reauth freshness: at most 3 minutes
Challenge expiry: 2 minutes
Action proof TTL: 90 seconds
Proof usage: single use for one canonical intent
```

Các giá trị trên **không phải khuyến cáo phổ quát**. Chúng phụ thuộc threat model, authenticator, hành động, sản phẩm và rủi ro. Quan trọng là **server** xác minh thời điểm bằng đồng hồ đáng tin, chịu được clock skew trong phạm vi được định nghĩa, không nhận `reauthenticatedAt` do client tự gửi.

### Freshness không chỉ là thời gian

Một assertion 30 giây trước có thể **không đạt** nếu nó thuộc user khác, session khác, action khác, tenant khác, hoặc xác thực bằng phương thức thấp hơn mức yêu cầu. Ngược lại, hành động ít rủi ro có thể không cần proof mới nếu session đã có đủ assurance và freshness theo policy.

## 10. Reauthentication khác “nhập lại mật khẩu” đơn giản

Ví dụ UI yêu cầu người dùng nhập lại password:

```text
Modal:
  "Để tiếp tục, nhập lại mật khẩu"
```

Có thể là một bước xác thực lại hợp lệ trong một số chính sách, nhưng có hạn chế:

- Password có thể đã bị lộ hoặc bị phishing.
- Kẻ tấn công có credential có thể vượt bước này.
- Không xác nhận người dùng đang phê duyệt **nội dung giao dịch cụ thể**.
- Nếu server lưu/log password reauth, sẽ tạo rủi ro mới.
- Nếu endpoint verify password nhưng không ràng buộc session/intent, proof có thể bị dùng sai.

**Không khuyên dùng mật khẩu đơn thuần cho mọi high-risk action.** Với rủi ro cao, ưu tiên phương thức chống phishing và yêu cầu user verification phù hợp khi triển khai được, kết hợp policy riêng cho phục hồi tài khoản và phương thức thay thế.

## 11. So sánh các phương thức xác thực lại

| Phương thức | Ưu điểm | Giới hạn, điều kiện bảo vệ |
| --- | --- | --- |
| Password re-entry | Triển khai quen thuộc | Bị phishing/reuse; không tạo factor độc lập; cần rate-limit và kênh an toàn |
| TOTP authenticator | Thêm yếu tố sở hữu trong cấu hình phù hợp | Có thể bị phishing/realtime relay; verify mã chống replay |
| SMS/email OTP | Dễ tiếp cận | SIM swap, email takeover, phishing, delivery delay; không thích hợp làm yếu tố mạnh duy nhất cho hành động rất nhạy cảm |
| Push approval | UX nhanh | MFA fatigue, chấp nhận nhầm; cần number matching/transaction context và anti-abuse |
| WebAuthn/passkey với user verification | Cryptographic challenge, RP/origin binding và resistance với phishing origin | Cần kiểm server thật; xác minh UV, credential binding, policy enrollment; không đồng nghĩa giao dịch đã được hiển thị chi tiết |
| Hardware security key có user verification | Phishing-resistant khi cấu hình/kiểm đúng | Thiết bị dự phòng và recovery phải an toàn; vẫn phải bind action intent |
| Independent approval (dual control) | Giảm rủi ro hành động một người | Không thay xác thực lại của actor hoặc authorization của approver thứ hai |

**Về passkey:** Một credential đồng bộ giữa thiết bị và một credential chỉ lưu trên phần cứng có thể có đặc tính bảo vệ khóa khác nhau. Không giả định mọi passkey đều là hardware-bound. Cần chọn policy theo assurance yêu cầu và các tín hiệu đáng tin từ authenticator.

### “Đã MFA khi đăng nhập” có phải reauthentication?

Chỉ khi policy cho phép dùng **bằng chứng còn đủ mới và đủ mức bảo đảm**. Không nên chấp nhận vô hạn một cờ `mfa=true` đặt trong JWT từ nhiều giờ trước; nếu cần fresh user verification, phải có assertion mới hoặc cơ chế session assurance đáng tin đáp ứng freshness.

## 12. Threat model với WebAuthn và passkeys

Một quy trình WebAuthn assertion an toàn cần:

1. Server tạo **challenge ngẫu nhiên đủ mạnh**, lưu hoặc xác thực nó trong trạng thái challenge riêng.
2. Challenge gắn với principal/session/flow/tenant và thời hạn.
3. Client trình bày request assertion với authenticator thích hợp.
4. Server xác minh **challenge**, RP ID hash, origin được phép, chữ ký, credential ID thuộc principal, trạng thái credential và flags cần thiết.
5. Nếu policy yêu cầu **user verification**, server kiểm `UV` thực sự; không chỉ tin option client `userVerification:"required"`.
6. Xử lý challenge **single-use**, không nhận lại assertion cũ.
7. Áp chính sách về authenticator backup state, credential status và sign counter phù hợp; **không coi sign counter bằng 0 của passkey đồng bộ là bằng chứng tự động bị xâm phạm**.
8. Ghi nhận mức assurance server đã xác minh, phát hành proof nhỏ hẹp cho intent.

**WebAuthn không tự xác nhận giao dịch tài chính cụ thể.** Một WebAuthn assertion thông thường chứng minh user presence/verification với relying party và challenge, nhưng không bảo đảm authenticator đã hiển thị đúng số tiền/tài khoản. Để đạt **transaction intent binding**, server cần ràng buộc challenge với canonical intent và hiển thị thông tin đó rõ ràng trong giao diện tin cậy; threat model đối với client bị chiếm quyền phải được đánh giá riêng.

## 13. Canonical intent: xác nhận đúng giao dịch, không chỉ đúng người

Ví dụ thay payout account:

```json
{
  "tenantId": "org_a",
  "action": "billing:change-payout-account",
  "resourceId": "payout_org_a",
  "requestedChange": {
    "country": "VN",
    "bankCode": "BANK_A",
    "accountNumber": "00012345678",
    "beneficiaryName": "Công ty A"
  },
  "expectedResourceVersion": 42
}
```

Server cần:

- Normalize/validate theo schema nghiệp vụ, không hash trực tiếp body client bất kỳ.
- Áp chính sách chuẩn hóa Unicode, số tài khoản, mã ngân hàng, whitespace và thứ tự field.
- Định nghĩa **canonical representation** có version cho chính các field nhạy cảm.
- Tính digest bằng thuật toán và serialization xác định từ **dữ liệu đã kiểm tra**.
- Bind challenge/proof với digest, action, tenant, resource, expected version và principal/session.
- Kiểm final request khớp digest và nguồn dữ liệu có thẩm quyền trước khi commit.

Nếu Bob xác nhận đổi payout sang tài khoản X, không được cho một tab khác sử dụng proof ấy để đổi sang tài khoản Y, ngay cả khi Bob là admin và proof chưa hết hạn.

### Canonicalization phải có phiên bản

```text
intentVersion = 1
canonicalFields =
  action, verifiedTenantId, resourceId,
  expectedResourceVersion,
  normalizedBankCode, normalizedAccountNumber,
  normalizedBeneficiaryName, normalizedCountry

intentDigest = SHA-256(typed, versioned canonical representation)
```

Không dùng `JSON.stringify(req.body)` tự do làm chuẩn tin cậy: thứ tự key, giá trị mặc định, unicode, format số và các field không cho phép có thể tạo nhiều biểu diễn khác nhau của cùng một nghiệp vụ hoặc cho phép tráo field. Trong thực tế, thiết kế canonical encoder có test vectors và schema version rõ.

## 14. Pending intent và challenge là hai thực thể khác nhau

Một thiết kế tách:

| Đối tượng | Chức năng | Ràng buộc |
| --- | --- | --- |
| **PendingAction** | Ghi nhận yêu cầu giao dịch đã validate, chưa thực thi | actor/session/tenant/action/resource/intentDigest/resourceVersion/expiry |
| **AuthChallenge** | Challenge gửi tới authenticator | pendingActionId/actor/session/method/challenge/expiry/used |
| **ReauthProof** | Bằng chứng server đã xác minh challenge cho pending action | pendingActionId/principal/session/assurance/authTime/expiry/consumed |
| **Business mutation** | Action thật sau final authorization | Guard role, resource version, proof consumption, audit/outbox |

Tách đối tượng giúp:

- Không lộ password/OTP trong payload nghiệp vụ.
- Có thể giới hạn thử challenge và khóa pending action.
- Không dùng cùng một proof cho hai hành động.
- Có thể xác thực lại mà chưa tạo side effect.
- Audit phân biệt reauth success/failure và business commit/rollback.

Một state machine:

```mermaid
stateDiagram-v2
  [*] --> Pending: Validated intent
  Pending --> Challenged: Challenge issued
  Challenged --> Verified: Authenticator proof valid
  Challenged --> Expired: TTL exceeded
  Challenged --> Cancelled: User cancel / attempt limit
  Verified --> Executing: Final PEP + atomic claim
  Verified --> Expired: Proof TTL exceeded
  Executing --> Committed: Guard + mutation commit
  Executing --> Rejected: Authority/resource changed
  Committed --> [*]
  Expired --> [*]
  Cancelled --> [*]
  Rejected --> [*]
```

**Không tự động chuyển `Rejected` về `Verified` sau khi user sửa intent.** Khi action/resource/critical field thay đổi, phải khởi tạo một pending intent phù hợp và yêu cầu xác nhận mới theo policy.

## 15. Proof phải ngắn hạn, một lần và được bind đầy đủ

Một bản ghi proof minh họa:

```json
{
  "proofId": "reauth_7e93",
  "pendingActionId": "pa_4c12",
  "principalId": "user_bob",
  "sessionIdHash": "hash-of-verified-session-identifier",
  "tenantId": "org_a",
  "action": "billing:change-payout-account",
  "resourceId": "payout_org_a",
  "intentDigest": "sha256:canonical-intent-digest",
  "expectedResourceVersion": 42,
  "assurance": "phishing-resistant-uv",
  "verifiedAt": "2026-11-28T08:30:00Z",
  "expiresAt": "2026-11-28T08:31:30Z",
  "consumedAt": null
}
```

Đây là **schema minh họa**, không phải một token tự có tính toàn vẹn. Nếu proof đi qua client dưới dạng bearer token, cần dùng opaque random reference hoặc token có chữ ký/mã hóa phù hợp, kiểm issuer/audience/scope và chống replay ở server. **Chỉ ký một JWT rồi đặt `used:false` trong payload không ngăn nó được gửi nhiều lần**; single-use cần trạng thái tiêu thụ đáng tin hoặc cơ chế chống replay tương đương.

### Ranh giới kiểm chứng

```text
Current request:
  verifiedPrincipalId = Bob
  verifiedSessionHash = s_hash_891
  requestedAction = billing:change-payout-account
  actualResourceTenant = org_a
  actualResourceId = payout_org_a
  canonicalIntentDigest = D1

ReauthProof:
  principalId = Bob
  sessionHash = s_hash_891
  action = billing:change-payout-account
  tenantId = org_a
  resourceId = payout_org_a
  intentDigest = D1
  expired = false
  consumed = false

Only then proceed to final authorization + atomic guard.
```

**Đừng truyền proof sang tenant khác, session khác, action khác, resource khác hoặc thay ý định giao dịch**. Nhận proof hợp lệ không đồng nghĩa role/ACL hiện hành vẫn còn; PDP phải kiểm lại.

## 16. Cổng xác thực lại ở server: PEP và PDP

```mermaid
flowchart TD
  A["Final POST high-risk action"] --> B["Authenticate current session"]
  B --> C["Parse canonical intent; load resource real tenant"]
  C --> D["PDP: current RBAC/ABAC/ACL/SoD permission"]
  D -->|Deny| X["403/404 no mutation"]
  D -->|Indeterminate| Y["503 no mutation"]
  D -->|Eligible| E["Read reauth proof from trusted store"]
  E --> F{"Actor/session/action/tenant/resource/digest match?"}
  F -->|No| Z["Reject/no mutation"]
  F -->|Yes| G{"Assurance/freshness/nonce/single-use valid?"}
  G -->|No| Z
  G -->|Yes| H["Transaction: claim proof + guard authority/state"]
  H --> I{"Business commit?"}
  I -->|No| J["Conflict/abort; terminal or retry policy"]
  I -->|Yes| K["Audit/outbox + safe response"]
```

Trong mô hình này:

- **PEP:** controller + command service ngăn action khi chưa có Permit và proof.
- **PDP:** đánh giá `billing:change-payout-account` trên payout configuration thật của tenant.
- **PIP:** identity/session assurance, membership, resource owner/ACL, trạng thái tenant, recipient và risk.
- **PAP:** nơi quản lý policy về ai có quyền, khi nào cần reauth mạnh và các obligation khác.

**Hãy coi reauthentication là một điều kiện bổ sung, không phải đường tắt bỏ qua authorization.**

## 17. Không chuyển quyền xác thực lại cho frontend

Ví dụ phản mẫu:

```tsx
// SAI nếu server chỉ tin giá trị này từ client.
const [reauthenticated, setReauthenticated] = useState(false);

async function changePayout(data: unknown) {
  if (reauthenticated) {
    await fetch("/api/billing/payout", {
      method: "POST",
      body: JSON.stringify({
        ...data as object,
        reauthenticated: true
      })
    });
  }
}
```

User có thể sửa JavaScript, gửi request bằng client khác hoặc đặt `reauthenticated=true`. Frontend có thể dùng cờ để **điều hướng modal**, nhưng server phải xác minh challenge/proof và authorization.

Tương tự, một nút disabled hoặc trang chỉ hiển thị “Bạn vừa xác thực lại” không phải bằng chứng bảo mật; session/token/challenge state phải được kiểm tại server.

## 18. Bảo mật challenge: entropy, expiry, attempts và single-use

Một challenge có hiệu quả khi:

1. Được sinh bằng nguồn ngẫu nhiên mật mã phù hợp, **không dùng timestamp hoặc counter dự đoán được**.
2. Có ID hoặc nonce duy nhất trong domain của issuer.
3. Gắn với principal, session và pending intent; không phải challenge dùng chung mọi action.
4. Có thời hạn ngắn, được kiểm bằng clock phía server.
5. Có attempt limit và rate limiting hợp lý trên principal/session/IP/device/risk.
6. Sau success/failure terminal phải có cơ chế vô hiệu hóa/chống replay.
7. Lỗi chi tiết không giúp đoán user, credential ID hoặc account recovery state.
8. Không ghi OTP, password hoặc raw cryptographic assertion vào log.

### Challenge đã hết hạn có được “gia hạn”?

Không nên chỉ tăng `expiresAt` trên challenge cũ đã lộ hoặc đã hết hạn. Khi cần thử lại, tạo challenge mới và bind cùng pending action nếu policy còn cho phép; nếu pending action/intent đã thay đổi, lập lại yêu cầu.

## 19. MFA, step-up và rủi ro downgrade

Người dùng có thể có nhiều authenticator:

```text
Enrolled:
  - Passkey WebAuthn with user verification
  - TOTP fallback
  - Recovery codes

High-risk policy:
  requiredAssurance = phishing-resistant with UV
```

Nếu người dùng chọn “Thử cách khác” và hệ thống tự động chấp nhận **email OTP** mà không kiểm lại assurance requirement, attacker có thể vượt qua bước mạnh bằng một phương thức yếu hơn. Đây là **assurance downgrade**.

Thiết kế:

- Liệt kê **chỉ các phương thức đạt policy**, hoặc đưa người dùng vào luồng recovery riêng với các control tăng cường.
- Một reauth method không đạt requirement phải dẫn đến **không thể commit action**, không chỉ warning.
- Không dùng `remember this device`, `trusted browser` hoặc MFA bypass flag như chứng nhận vĩnh viễn cho high-risk actions.
- Nếu cần emergency break-glass, phải có principal/workflow riêng, phạm vi, approval, audit và thời hạn; không âm thầm dùng nút “bỏ qua reauth”.
- Quản lý enrollment/removal authenticator cũng có thể là **high-risk action** và cần chính sách anti-lockout/anti-takeover.

## 20. Phân quyền theo tenant, object và nguyên tắc least privilege

Giả sử Lan có `billing_admin@org_b` và biết ID `payout_org_a`. Lan có thể hoàn tất WebAuthn rất mạnh; vẫn phải bị từ chối khi đổi payout của A.

| Bằng chứng | Đủ để đổi payout org_a? | Vì sao |
| --- | --- | --- |
| Session Lan hợp lệ | Không | Xác thực ≠ quyền trên resource |
| WebAuthn reauth của Lan vừa thành công | Không | Chứng minh actor, không cấp role@A |
| Lan là admin org_b | Không | Role sai tenant |
| Bob là billing_admin@org_a | Chưa đủ | Cần reauth phù hợp + state/intent/policy |
| Proof của Bob cho payout X | Không dùng cho payout Y | Intent binding |
| Proof của Bob cho tenant A | Không dùng cho tenant B | Tenant scope |
| Permission `billing:read` | Không | Action `billing:change-payout-account` riêng |

**Không dùng `isAdmin=true` hoặc `hasPassedMfa=true` toàn cục** để cho phép mọi high-risk operation. Với object thuộc tenant thật, PEP phải kiểm role/grant đúng scope và các rule SoD/ABAC liên quan.

## 21. TypeScript: contract cho pending action và reauth proof

Ví dụ dưới đây mô tả **thay tài khoản nhận thanh toán**. Các kiểu và helper chỉ minh họa kiến trúc; chúng không phải thư viện xác thực chạy độc lập.

```ts
type Action = "billing:change-payout-account";
type ReauthAssurance =
  | "password-only"
  | "mfa-otp"
  | "phishing-resistant-uv";

type VerifiedPrincipal = {
  id: string;
  active: boolean;
  sessionIdHash: string;       // Opaque/keyed reference từ server, không từ body
};

type PayoutResource = {
  id: string;
  tenantId: string;
  version: number;
  status: "active" | "frozen";
};

type PayoutChange = {
  country: string;
  bankCode: string;
  accountNumber: string;
  beneficiaryName: string;
};

type CanonicalIntent = {
  version: 1;
  action: Action;
  tenantId: string;
  resourceId: string;
  expectedResourceVersion: number;
  normalizedChange: PayoutChange;
};

type PendingAction = {
  id: string;
  actorId: string;
  sessionIdHash: string;
  tenantId: string;
  action: Action;
  resourceId: string;
  expectedResourceVersion: number;
  intentDigest: string;
  status: "PENDING" | "VERIFIED" | "EXECUTING" |
          "COMMITTED" | "REJECTED" | "EXPIRED";
  expiresAtMs: number;
};

type ReauthProof = {
  id: string;
  pendingActionId: string;
  actorId: string;
  sessionIdHash: string;
  tenantId: string;
  action: Action;
  resourceId: string;
  intentDigest: string;
  verifiedAtMs: number;
  expiresAtMs: number;
  assurance: ReauthAssurance;
  consumedAtMs: number | null;
};

type AuthzDecision =
  | { effect: "Permit"; revision: string; policyVersion: string }
  | { effect: "Deny"; reason: string }
  | { effect: "NotApplicable" }
  | { effect: "Indeterminate"; reason: string };

const REAUTH_MAX_AGE_MS = 3 * 60 * 1000; // Minh họa.
```

### Các giả định quan trọng

- `VerifiedPrincipal` được tạo sau khi xác thực session ở server; **không dùng `principalId`/`sessionHash` từ JSON request**.
- `sessionIdHash` nên là reference hoặc keyed digest do server tạo, không là raw session cookie và không là hash dễ dò được của một token yếu; so khớp theo session đã xác minh và bảo vệ giá trị trong audit/storage.
- `PayoutResource` chứa tenant thật từ DB; chỉ nhận resource ID làm tham số tra cứu, sau đó xác minh quan hệ và scope.
- `CanonicalIntent` là giá trị **sau runtime validation và normalization**, không phải raw request.
- `AuthzDecision.revision` chỉ hữu ích khi service thực sự kiểm sự thay đổi authority tại commit.
- `ReauthProof.assurance` đến từ verifier đã xác thực authenticator; không nhận từ input của client.

## 22. TypeScript: chuẩn hóa intent và tạo yêu cầu xác thực lại

Pseudocode bắt đầu với request:

```http
POST /api/tenants/org_a/payout/reauth-intents
Content-Type: application/json
Cookie: session=...
X-CSRF-Token: <server-issued-value>

{
  "resourceId": "payout_org_a",
  "expectedVersion": 42,
  "change": {
    "country": "VN",
    "bankCode": "BANK_A",
    "accountNumber": "00012345678",
    "beneficiaryName": "Công ty A"
  }
}
```

Server không thực thi thay đổi ngay lúc tạo intent:

```ts
async function createPayoutReauthIntent(req: Request, reply: Reply) {
  const actor: VerifiedPrincipal | null =
    await authenticatedSession.fromRequest(req);
  if (!actor?.active) {
    return reply.status(401).send({ error: "UNAUTHENTICATED" });
  }
  if (!await csrf.verify(req, actor.sessionIdHash)) {
    return reply.status(403).send({ error: "CSRF_REJECTED" });
  }

  const input = parsePayoutChangeRequest(req.body);
  if (!input) {
    return reply.status(400).send({ error: "INVALID_REQUEST" });
  }

  let resource: PayoutResource | null;
  let decision: AuthzDecision;
  try {
    resource = await payoutRepository.loadTrustedById(input.resourceId);
    if (!resource || resource.tenantId !== req.params.tenantId) {
      return reply.status(404).send({ error: "NOT_FOUND" });
    }
    decision = await policy.evaluate({
      actorId: actor.id,
      action: "billing:change-payout-account",
      resource,
      context: { phase: "preflight" }
    });
  } catch {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE"
    });
  }

  if (decision.effect !== "Permit") {
    return reply.status(decision.effect === "Indeterminate" ? 503 : 403)
      .send({
        error: decision.effect === "Indeterminate"
          ? "AUTHORIZATION_UNAVAILABLE" : "FORBIDDEN"
      });
  }

  // Parse + normalize ở server và chỉ hash trường được allowlist.
  const canonical: CanonicalIntent =
    canonicalPayoutIntent({
      action: "billing:change-payout-account",
      tenantId: resource.tenantId,
      resourceId: resource.id,
      expectedResourceVersion: input.expectedVersion,
      normalizedChange: normalizeVerifiedPayoutChange(input.change)
    });
  if (input.expectedVersion !== resource.version) {
    return reply.status(409).send({ error: "RESOURCE_CHANGED" });
  }

  const intentDigest = await intentCodec.sha256Canonical(canonical);
  const pending = await pendingActions.create({
    actorId: actor.id,
    sessionIdHash: actor.sessionIdHash,
    tenantId: resource.tenantId,
    action: canonical.action,
    resourceId: resource.id,
    expectedResourceVersion: resource.version,
    intentDigest,
    // Server lưu canonical intent với quyền DB hạn chế;
    // không dựa vào body client ở bước final.
    canonicalIntent: canonical,
    expiresInSeconds: 300
  });

  return reply.status(201).send({
    pendingActionId: pending.id,
    requiredAssurance: "phishing-resistant-uv",
    displayConfirmation: formatMaskedIntentForUser(canonical)
  });
}
```

**Lưu ý:** `policy.evaluate` trong ví dụ có thể kiểm cả membership/SoD/tenant tại thời điểm preflight; `Permit` ở preflight chỉ cho phép **khởi tạo workflow**, không cấp quyền cuối cùng để đổi tiền. `parsePayoutChangeRequest` phải reject unknown fields như `isAdmin`, `approvedBy`, `role`; `normalizeVerifiedPayoutChange` phải validate định dạng thực tế, không làm mất ký tự có nghĩa của số tài khoản.

### Phát hành WebAuthn challenge sau preflight

Sau khi server tạo pending action, một endpoint riêng phát hành challenge và chỉ trả **PublicKeyCredentialRequestOptions** cần thiết cho trình duyệt. Nó phải kiểm lại session/principal và pending action, không tự nhận một `pendingActionId` bất kỳ để cấp challenge:

```ts
async function startPayoutReauth(req: Request, reply: Reply) {
  const actor = await authenticatedSession.fromRequest(req);
  if (!actor?.active) {
    return reply.status(401).send({ error: "UNAUTHENTICATED" });
  }
  if (!await csrf.verify(req, actor.sessionIdHash)) {
    return reply.status(403).send({ error: "CSRF_REJECTED" });
  }

  const pending = await pendingActions.loadForPrincipal({
    id: req.params.pendingId,
    principalId: actor.id,
    sessionIdHash: actor.sessionIdHash
  });
  if (!pending || pending.status !== "PENDING" ||
      pending.expiresAtMs <= trustedClock.nowMs()) {
    return reply.status(404).send({ error: "REAUTH_NOT_AVAILABLE" });
  }

  const options = await webAuthnService.issueChallenge({
    principalId: actor.id,
    sessionIdHash: actor.sessionIdHash,
    pendingActionId: pending.id,
    intentDigest: pending.intentDigest,
    requireUserVerification: true,
    expiresInSeconds: 120
  });
  return reply.status(200).send({ publicKey: options });
}
```

`webAuthnService.issueChallenge` phải dùng nguồn ngẫu nhiên mật mã, lưu challenge và ràng buộc **principal/session/pendingActionId/intentDigest/expiry** trong nguồn đáng tin, giới hạn challenge đồng thời, không tin credential ID/assurance do caller khai. Tùy thiết kế, một pending action có thể có nhiều lần bắt đầu challenge nhưng mỗi challenge cũ phải được hủy hoặc quản lý duy nhất, không cho assertion cũ thắng khi đã có challenge mới.

### Không tiết lộ resource ngoài quyền

Nếu principal không được biết payout configuration tồn tại, endpoint preflight phải dùng response `403/404` phù hợp và **không trả tên ngân hàng, beneficiary hoặc owner**. Rate limiting, anti-enumeration và audit vẫn áp dụng cho yêu cầu tạo intent.

## 23. TypeScript: verify WebAuthn assertion và phát hành proof

Pseudocode dưới đây giả định một WebAuthn verifier có khả năng xác thực assertion theo chuẩn và truy cập kho credential được đăng ký. **Không triển khai phép xác minh chữ ký/credential bằng vài dòng giả mã rồi coi là production.**

```ts
type ServerVerifiedAssertion = {
  principalId: string;
  credentialId: string;
  userVerified: boolean;
  rpId: string;
  origin: string;
  verifiedChallengeId: string;
  verifiedAtMs: number;
};

async function finishPayoutReauth(req: Request, reply: Reply) {
  const actor = await authenticatedSession.fromRequest(req);
  if (!actor?.active) {
    return reply.status(401).send({ error: "UNAUTHENTICATED" });
  }
  if (!await csrf.verify(req, actor.sessionIdHash)) {
    return reply.status(403).send({ error: "CSRF_REJECTED" });
  }

  const submitted = parseReauthFinishBody(req.body);
  if (!submitted) {
    return reply.status(400).send({ error: "INVALID_REQUEST" });
  }

  const pending = await pendingActions.loadForPrincipal({
    id: submitted.pendingActionId,
    principalId: actor.id,
    sessionIdHash: actor.sessionIdHash
  });
  if (!pending || pending.status !== "PENDING" ||
      pending.expiresAtMs <= trustedClock.nowMs()) {
    return reply.status(400).send({ error: "REAUTH_NOT_AVAILABLE" });
  }

  let assertion: ServerVerifiedAssertion;
  try {
    assertion = await webAuthnService.verifyAndConsumeChallenge({
      principalId: actor.id,
      sessionIdHash: actor.sessionIdHash,
      pendingActionId: pending.id,
      challengeId: submitted.challengeId,
      credentialResponse: submitted.credentialResponse,
      expectedRpId: "example.com",
      allowedOrigins: ["https://app.example.com"],
      requireUserVerification: true
    });
  } catch {
    await reauthAudit.recordFailure({
      principalId: actor.id,
      pendingActionId: pending.id,
      category: "AUTHENTICATOR_VERIFICATION_FAILED"
    });
    return reply.status(403).send({ error: "REAUTH_FAILED" });
  }

  if (assertion.principalId !== actor.id ||
      !assertion.userVerified ||
      assertion.verifiedChallengeId !== submitted.challengeId) {
    return reply.status(403).send({ error: "REAUTH_FAILED" });
  }

  // Chỉ trusted verifier phát hành proof; không copy credential
  // response, private key hoặc raw assertion vào proof.
  // issueForPendingAction: atomic insert proof + PENDING -> VERIFIED;
  // reject nếu pending đã đổi, hết hạn hoặc đã có proof hợp lệ.
  const proof = await reauthProofStore.issueForPendingAction({
    pendingActionId: pending.id,
    principalId: actor.id,
    sessionIdHash: actor.sessionIdHash,
    tenantId: pending.tenantId,
    action: pending.action,
    resourceId: pending.resourceId,
    intentDigest: pending.intentDigest,
    assurance: "phishing-resistant-uv",
    verifiedAtMs: assertion.verifiedAtMs,
    expiresInSeconds: 90
  });
  return reply.status(200).send({ reauthProofId: proof.id });
}
```

### Điều kiện để `verifyAndConsumeChallenge` thực sự đáng tin

Hàm phải kiểm đầy đủ cryptographic assertion, registered credential, RP ID hash, origin, challenge, loại operation, trạng thái credential, flag user verification và các thuộc tính policy yêu cầu. **Không tin `assertion.userVerified` do browser tự gán**: object `ServerVerifiedAssertion` chỉ được tạo **sau khi verifier server-side đã chứng minh** các điều kiện đó.

`verifyAndConsumeChallenge` phải consume challenge **atomically hoặc bằng cơ chế chống replay tương đương**, không check `used=false` ở một query rồi update bất đồng bộ. `reauthProofStore.issueForPendingAction` phải **ghi proof và chuyển pending action sang `VERIFIED` nguyên tử** (hoặc dùng giao thức đáng tin tương đương), chỉ khi pending còn `PENDING`, còn hạn và khớp challenge đã xác minh. Nó cũng phải từ chối phát proof thứ hai cho một pending đã verified/committed. Một assertion hợp lệ không cho phép tự chọn pending action khác sau đó.

### Lưu ý về nguồn xác thực

`expectedRpId` và `allowedOrigins` trong ví dụ là placeholder cấu hình cho ứng dụng giả định. Trong hệ thống thật, danh sách phải khớp domain triển khai, không lấy từ `Host` hay `Origin` do request tự khai nếu chưa xác minh trust boundary.

## 24. TypeScript: final PEP reauthorize, consume proof và commit

Ở bước cuối, client chỉ gửi **ID pending action và proof tham chiếu**; giá trị giao dịch lấy từ bản canonical đã lưu/được so khớp ở server.

```http
POST /api/tenants/org_a/payout/reauth-intents/pa_4c12/commit
Content-Type: application/json
Cookie: session=...
X-CSRF-Token: <server-issued-value>

{
  "reauthProofId": "reauth_7e93",
  "idempotencyKey": "req_91d"
}
```

Controller:

```ts
async function commitPayoutChange(req: Request, reply: Reply) {
  const requestId = makeTrustedRequestId();
  const actor = await authenticatedSession.fromRequest(req);
  if (!actor?.active) {
    return reply.status(401).send({ error: "UNAUTHENTICATED", requestId });
  }
  if (!await csrf.verify(req, actor.sessionIdHash)) {
    return reply.status(403).send({ error: "CSRF_REJECTED", requestId });
  }

  const body = parseCommitBody(req.body);
  const pendingId = parsePendingId(req.params.pendingId);
  if (!pendingId || !body) {
    return reply.status(400).send({ error: "INVALID_REQUEST", requestId });
  }

  let pending: PendingAction | null;
  let resource: PayoutResource | null;
  let decision: AuthzDecision;
  try {
    pending = await pendingActions.loadForPrincipal({
      id: pendingId,
      principalId: actor.id,
      sessionIdHash: actor.sessionIdHash
    });
    if (!pending || pending.tenantId !== req.params.tenantId ||
        pending.status !== "VERIFIED") {
      return reply.status(404).send({ error: "NOT_FOUND", requestId });
    }

    resource = await payoutRepository.loadTrustedById(pending.resourceId);
    if (!resource || resource.tenantId !== pending.tenantId) {
      return reply.status(404).send({ error: "NOT_FOUND", requestId });
    }

    decision = await policy.evaluate({
      actorId: actor.id,
      action: "billing:change-payout-account",
      resource,
      context: { phase: "commit", proofRequired: true }
    });
  } catch {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }

  if (decision.effect !== "Permit") {
    await auditAuthorizationAttempt({
      requestId, actorId: actor.id,
      action: "billing:change-payout-account",
      tenantId: resource.tenantId,
      resourceId: resource.id,
      effect: decision.effect,
      outcome: "NOT_EXECUTED"
    });
    return reply.status(decision.effect === "Indeterminate" ? 503 : 403)
      .send({
        error: decision.effect === "Indeterminate"
          ? "AUTHORIZATION_UNAVAILABLE" : "FORBIDDEN",
        requestId
      });
  }

  // Cùng authority/transaction domain: kiểm proof + resource version
  // + quyền tại commit; không chấp nhận proof chỉ vì ID tồn tại.
  const outcome = await payoutCommands.commitWithReauthGuards({
    actorId: actor.id,
    sessionIdHash: actor.sessionIdHash,
    verifiedTenantId: resource.tenantId,
    pendingActionId: pending.id,
    reauthProofId: body.reauthProofId,
    expectedResourceId: resource.id,
    expectedResourceVersion: pending.expectedResourceVersion,
    expectedIntentDigest: pending.intentDigest,
    requiredAssurance: "phishing-resistant-uv",
    maxProofAgeMs: REAUTH_MAX_AGE_MS,
    expectedPolicyRevision: decision.revision,
    idempotencyKey: body.idempotencyKey,
    requestId
  });

  if (outcome.kind === "CONFLICT") {
    return reply.status(409).send({ error: "REAUTH_OR_STATE_CHANGED", requestId });
  }
  if (outcome.kind === "DENIED") {
    return reply.status(403).send({ error: "FORBIDDEN", requestId });
  }
  return reply.status(200).send({
    data: { status: "payout-change-pending-review" },
    requestId
  });
}
```

Trong ví dụ, business operation có thể chỉ đặt trạng thái `pending review` để hoàn tất **dual control** trước khi kích hoạt payout mới. `commitWithReauthGuards` phải tự thực thi những kiểm tra mà controller mô tả; việc truyền `expectedPolicyRevision` không có tác dụng nếu service bỏ qua nó.

Command service phải tải **canonical intent bất biến** từ pending record phía server, xác minh digest và so với proof, rồi mới dùng giá trị ngân hàng được lưu để tạo yêu cầu chờ duyệt. Không lấy lại thông tin người thụ hưởng từ một body commit khác, và không cho sửa pending record sau khi đã `VERIFIED`. Bất kỳ thay đổi action, resource, account hoặc version đều phải khởi tạo một intent mới.

**Ranh giới an toàn quan trọng:** Controller precheck và command guard phải nhất quán về actor/action/tenant/resource. Nếu nguồn permission ở identity DB độc lập với payout DB, một transaction ở payout DB **không tự khóa được việc thu hồi role trong identity DB**. Khi cần bảo đảm revocation ngay tại commit, cần authority fencing/coordination thực sự hoặc xác định rõ cửa sổ nhất quán được chấp nhận.

## 25. SQL: tiêu thụ proof dùng một lần cùng business mutation

Một schema minh họa cho hệ thống có pending action, proof và payout configuration trong cùng transactional database:

```sql
-- PostgreSQL khái niệm; identifiers/types theo schema ứng dụng.
CREATE TABLE pending_high_risk_actions (
  id UUID PRIMARY KEY,
  actor_id UUID NOT NULL,
  session_hash BYTEA NOT NULL,
  tenant_id UUID NOT NULL,
  resource_id UUID NOT NULL,
  action TEXT NOT NULL,
  intent_digest BYTEA NOT NULL,
  expected_resource_version BIGINT NOT NULL,
  canonical_intent_encrypted BYTEA NOT NULL,
  status TEXT NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  committed_at TIMESTAMPTZ
);

CREATE TABLE reauth_proofs (
  id UUID PRIMARY KEY,
  pending_action_id UUID NOT NULL
    REFERENCES pending_high_risk_actions(id),
  actor_id UUID NOT NULL,
  session_hash BYTEA NOT NULL,
  assurance TEXT NOT NULL,
  verified_at TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  consumed_at TIMESTAMPTZ,
  UNIQUE (pending_action_id)  -- Ví dụ: tối đa một proof/pending action
);
```

`canonical_intent_encrypted` là **một phương án** lưu payload đã xác minh, không phải yêu cầu duy nhất; nếu lưu canonical intent plaintext thì cần kiểm dữ liệu nhạy cảm, encryption at rest, access controls và retention phù hợp. Không để raw secret/OTP/password trong các bảng này.

### Pattern transaction

```sql
BEGIN;

-- Bước 1: Lock pending action của đúng actor/session/tenant.
SELECT id, resource_id, intent_digest, expected_resource_version
FROM pending_high_risk_actions
WHERE id = :pending_id
  AND actor_id = :verified_actor_id
  AND session_hash = :verified_session_hash
  AND tenant_id = :verified_tenant_id
  AND action = 'billing:change-payout-account'
  AND status = 'VERIFIED'
  AND expires_at > CURRENT_TIMESTAMP
FOR UPDATE;

-- Ứng dụng BẮT BUỘC kiểm SELECT có đúng 1 row.
-- Bước 2: Claim proof cùng pending action, đúng assurance/time.
UPDATE reauth_proofs
SET consumed_at = CURRENT_TIMESTAMP
WHERE id = :proof_id
  AND pending_action_id = :pending_id
  AND actor_id = :verified_actor_id
  AND session_hash = :verified_session_hash
  AND assurance = 'phishing-resistant-uv'
  AND consumed_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
  AND verified_at <= CURRENT_TIMESTAMP
  AND verified_at >= CURRENT_TIMESTAMP - INTERVAL '3 minutes'
RETURNING id;

-- Ứng dụng BẮT BUỘC kiểm UPDATE claim đúng 1 row;
-- không được commit nếu không có proof hợp lệ.

-- Bước 3: Lock/guard payout config, tenant, version, state;
-- query phía dưới chỉ minh họa state guard, KHÔNG tự
-- kiểm membership, deny, policy revision hoặc dual control.
UPDATE payout_configurations
SET status = 'pending_review',
    version = version + 1
WHERE id = :verified_resource_id
  AND tenant_id = :verified_tenant_id
  AND status = 'active'
  AND version = :expected_resource_version
RETURNING id, tenant_id, version;

-- Ứng dụng PHẢI kiểm UPDATE đúng 1 row.
-- Bước 4: Mark pending committed, write audit/outbox
-- trong cùng transaction; nếu bất kỳ bước nào thất bại,
-- ROLLBACK tất cả, không trả thành công.
COMMIT;
```

**Khung SQL này chưa đầy đủ để chạy production:** không hiển thị điều kiện `intent_digest`/canonical intent trong UPDATE, không cập nhật payload payout mới và không khóa các nguồn authority nằm ngoài DB. Logic command phải đối chiếu pending row, proof, canonical payload, resource version, policy và trạng thái bằng các kiểm tra cụ thể. Đừng copy chuỗi `BEGIN...COMMIT` mà bỏ các kiểm tra sau mỗi câu SQL.

### Tính một-lần phải có tính nguyên tử

Hai request song song dùng cùng `proof_id`:

```text
Request A: claim proof -> 1 row -> business transaction
Request B: claim proof -> 0 rows -> reject
```

Chỉ một request được phép **claim/consume** proof nếu kho và transaction thực hiện đúng cơ chế locking/unique constraints. Nếu proof được lưu ở auth service khác DB payout, muốn có tính một lần **end-to-end** phải thiết kế coordination, lease/claim lifecycle hoặc saga/đền bù phù hợp; một transaction cục bộ không tạo atomicity qua hai database độc lập.

### Rollback và việc dùng lại proof

Nếu claim và mutation nằm **cùng transaction**, rollback có thể hoàn tác `consumed_at`. Quy trình sau đó phải quyết định có cho retry cùng intent sau conflict tạm thời không. Với action rất nhạy cảm, có thể chọn **tiêu thụ proof vĩnh viễn sau một lần attempt** và yêu cầu reauth mới; lựa chọn đó cần được hỗ trợ bởi state machine và cơ chế commit riêng. **Không âm thầm cho proof cũ dùng lại với intent đã sửa.**

## 26. Idempotency khác với proof single-use

Một API đổi payout có thể bị retry do network timeout sau commit. Client gửi lại cùng `idempotencyKey` và `proofId`.

**Idempotency** trả lại kết quả của **chính request đã commit trước đó**, chứ không được thực thi lần hai. **Single-use proof** ngăn request mới dùng lại quyền xác thực. Để kết hợp:

- Lưu idempotency record theo actor/session/tenant/action/intent digest.
- Kiểm key cùng scope và payload; nếu khác intent, reject.
- Với request đã commit trước đó, có thể trả **kết quả đã lưu** (không chạy business mutation mới) sau khi xác thực caller và kiểm disclosure phù hợp.
- Với key mới nhưng proof đã consumed, reject, kể cả nếu business resource còn chấp nhận thao tác.
- Nếu pending action đã `COMMITTED`, không được nạp lại `VERIFIED` chỉ vì client retry.

**Không dùng idempotencyKey do client tự chọn làm bằng chứng xác thực lại**; nó là cơ chế chống xử lý lặp nghiệp vụ, không phải authenticator.

## 27. Reauthentication ở kiến trúc microservices và async job

Ví dụ:

```text
Browser -> Account API (reauth challenge)
        -> Auth Service (verify WebAuthn)
        -> High-Risk Command Service (proof/intent record)
        -> Queue (ChangePayoutCommand)
        -> Billing Worker
        -> Payout DB / downstream payment provider
```

Cần phân biệt:

1. **Reauth verification:** Auth Service xác minh assertion; phát bằng chứng gắn intent với issuer/assurance/expiry.
2. **Command authorization:** Command Service kiểm actor, tenant/action/resource và proof; tạo command có scope đã xác minh.
3. **Execution authorization:** Worker xác minh workload identity, command provenance, status và policy tại thời điểm execute.
4. **Business transaction:** Guard version, role/revocation, approval flow; commit/outbox.
5. **Downstream action:** Payment provider, export hoặc notification được kiểm quyền/service capability riêng.

Nếu job chạy sau khi proof hết hạn, phải **công bố semantics**: proof có thể là xác nhận cho intent được chấp nhận và niêm phong tại enqueue, còn worker thực hiện command đã được ủy quyền với expiry/authority bound phù hợp; hoặc worker phải yêu cầu fresh reauth tại execution. Không sử dụng mặc định một proof hết hạn như giấy phép vô hạn.

### Chọn semantics cho hành động rủi ro cao

Một chính sách thận trọng cho đổi payout:

- Reauth proof phải hợp lệ, single-use khi **chấp nhận và niêm phong command**.
- Command được xác thực nguồn, bind actor/tenant/resource/intent/nonce, có hạn execution.
- Worker kiểm **current business authorization**, trạng thái resource, revocation và policy obligations tại lúc commit.
- Nếu cần fresh human presence ngay khi execution mà job trễ, yêu cầu người dùng tạo lại workflow; không giữ cookie/password trong queue.
- Không đưa raw WebAuthn assertion, OTP, access token hoặc session cookie vào message broker.

**Đừng coi workload credential mạnh của worker là quyền nghiệp vụ thay cho actor.** Đây là rủi ro confused deputy.

## 28. Role, tenant hoặc session thay đổi giữa challenge và commit

Timeline:

```text
t0: Bob có billing_admin@org_a
t1: Bob tạo pending action và verify passkey
t2: Admin revoke billing_admin của Bob
t3: Bob gửi final commit với reauth proof hợp lệ
```

Ở `t3`, proof có thể hoàn toàn hợp lệ về authentication nhưng **authorization không còn Permit**. Server phải Deny và không tạo payout mutation. Tương tự:

- Payout config chuyển tenant hoặc version thay đổi.
- Tenant bị suspended.
- User bị disabled, session revoked hoặc account switched.
- Pending action expired/cancelled.
- Policy đổi mức assurance yêu cầu.
- Một reviewer thứ hai thu hồi approval hoặc đối tượng nhận không còn hợp lệ.
- Explicit deny xuất hiện trước commit.

**Đây là hai loại thời gian khác nhau:** freshness của authenticator và freshness của permission facts. Không thể thay current authorization bằng một timestamp `verifiedAt` gần đây.

## 29. Chống CSRF, XSS và clickjacking

Reauthentication không thay các bảo vệ web khác:

- **CSRF:** Các endpoint tạo intent, verify, commit và thay authenticator phải có cơ chế chống CSRF phù hợp nếu dùng cookie/session. Reauth proof không tự bảo vệ mọi loại CSRF.
- **XSS:** Script cùng origin có thể đọc/điều khiển dữ liệu trang, tạo form giả hoặc lợi dụng proof trong JavaScript. Dùng output encoding, CSP phù hợp, giảm token trong JS, nghiêm ngặt intent binding và phân tích threat model.
- **Clickjacking/UI redress:** Người dùng có thể bị dẫn nhấn confirmation ngoài ý muốn. Xem xét `frame-ancestors`/X-Frame-Options, confirmation rõ giao dịch và independent verification khi cần.
- **Session fixation:** Quản lý session rotation/renewal sau authentication event phù hợp, bind proof với session identity hiện hành, không dùng session ID do client tự chọn.
- **Cross-origin/Host confusion:** WebAuthn verifier phải kiểm RP/origin theo cấu hình tin cậy; không xây expected origin từ header tùy ý.
- **Replay:** Challenge và proof đều cần single-use ở ranh giới tương ứng.

**Không tuyên bố “passkey giúp tránh mọi XSS”.** Passkey giảm rủi ro phishing credential theo origin, nhưng script độc hại có quyền chạy trong origin hợp lệ vẫn có thể thao tác với giao diện và yêu cầu người dùng xác nhận sai ý định.

## 30. Trải nghiệm người dùng: có bảo mật mà không gây chấp thuận máy móc

Một quy trình tốt:

1. Hiển thị **đúng hành động và hậu quả** trước reauth, ví dụ “Đổi tài khoản nhận thanh toán của org_a”.
2. Hiển thị chi tiết quan trọng của intent (đã mask hợp lý): ngân hàng, bốn số cuối, tên người thụ hưởng, tenant.
3. Giải thích vì sao cần xác thực lại: “Thao tác này có thể ảnh hưởng việc nhận thanh toán.”
4. Chỉ đề xuất authenticator đáp ứng assurance policy; không làm nút fallback yếu trở thành mặc định.
5. Cho hủy thao tác; huỷ phải vô hiệu hóa pending action/challenge.
6. Khi lỗi, nêu bước tiếp theo an toàn, không tiết lộ account enumeration hoặc credential details.
7. Khi thành công, phản hồi trạng thái thật: `pending_review` khác `applied`.
8. Cho xem lịch sử hành động, kênh thông báo độc lập và cách báo cáo thay đổi đáng ngờ nếu phù hợp.

### Khi accessibility hoặc mất authenticator

Không thiết kế hệ thống khiến người dùng hợp pháp bị khóa vĩnh viễn, nhưng cũng không hạ bảo đảm mà không đánh giá. Recovery có thể cần chứng minh danh tính theo quy trình riêng, thời gian chờ, thông báo, approval của người khác, giới hạn action và giám sát gian lận. Người dùng không được tự chọn “bỏ qua reauthentication” để đổi payout hay tắt MFA.

## 31. Rate limiting và chống brute force / MFA fatigue

Một endpoint xác thực lại cần chính sách chống lạm dụng:

| Rủi ro | Biện pháp |
| --- | --- |
| Thử password/OTP lặp | Rate limit theo account/session/device, adaptive delay, monitoring |
| MFA push spam | Giới hạn challenge, number matching/transaction context, phát hiện fatigue |
| Tạo hàng nghìn pending action | Per-user/per-tenant quota, TTL và dọn pending |
| Guess proof/challenge ID | Opaque random IDs, verification, rate limit, không phân biệt lỗi quá chi tiết |
| Account enumeration | Generic errors, telemetry nội bộ, limit |
| Replay assertion cũ | Challenge unique + consume atomically |
| Credential stuffing | Password controls, detection, MFA mạnh, risk checks |
| DoS lockout có chủ ý | Chính sách lockout cân bằng; recovery có kiểm soát, không khóa vĩnh viễn chỉ vì attacker spam |

**Đừng log password, OTP, raw WebAuthn authenticator data, session cookie hoặc proof secrets.** Log nên giữ request/correlation ID, principal ID (nếu được phép), action/tenant/resource reference tối thiểu, method class, decision và outcome.

## 32. Chính sách đổi và thu hồi phương thức xác thực

Các thao tác `authenticator:enroll`, `authenticator:remove`, `recovery-code:regenerate` hoặc `mfa:disable` có thể đặc biệt nhạy cảm vì trực tiếp ảnh hưởng bảo vệ các high-risk actions khác.

Chính sách gợi ý:

- Không cho một session chỉ xác thực ở mức thấp xóa authenticator mạnh cuối cùng mà không có quy trình bảo đảm.
- Khi thêm authenticator mới, chứng minh actor hiện tại đủ assurance, phát hiện account takeover và thông báo qua kênh an toàn.
- Khi mất hết authenticator, xử lý recovery dưới quy trình riêng có giới hạn quyền/thời gian thay vì “dùng email OTP là xong”.
- Không để support operator đặt `reauthenticated=true` trong DB để bypass, trừ khi có workflow break-glass đã kiểm soát rõ.
- Khóa/revoke pending action và proof khi account disable, session invalidate, credential revoke hoặc risk signal nghiêm trọng theo policy.
- Thông báo thay đổi security-critical bằng dữ liệu tối thiểu; audit cả actor và workload xử lý.

### Một vòng lặp logic cần tránh

Nếu “tắt MFA” yêu cầu MFA mạnh nhưng người dùng đã mất thiết bị, cần **đường recovery riêng**. Tuy nhiên recovery không tự được coi là cùng mức assurance; có thể áp hạn chế action trong khoảng thời gian sau recovery hoặc yêu cầu secondary approval cho thao tác giá trị cao.

## 33. Audit tách xác thực lại, authorization và kết quả giao dịch

Ba event khác nhau:

```json
{
  "eventType": "REAUTH_VERIFIED",
  "requestId": "req_1",
  "actorId": "user_bob",
  "sessionReference": "hashed-session-reference",
  "pendingActionId": "pa_4c12",
  "methodClass": "webauthn-uv",
  "assurance": "phishing-resistant-uv",
  "verifiedAt": "2026-11-28T08:30:00Z",
  "outcome": "SUCCESS"
}
```

```json
{
  "eventType": "AUTHORIZATION_DECISION",
  "requestId": "req_2",
  "actorId": "user_bob",
  "action": "billing:change-payout-account",
  "tenantId": "org_a",
  "resourceId": "payout_org_a",
  "policyVersion": "billing-policy-v8",
  "decisionEffect": "Permit",
  "proofReference": "reauth_7e93"
}
```

```json
{
  "eventType": "HIGH_RISK_ACTION_OUTCOME",
  "requestId": "req_2",
  "pendingActionId": "pa_4c12",
  "actorId": "user_bob",
  "action": "billing:change-payout-account",
  "tenantId": "org_a",
  "resourceId": "payout_org_a",
  "intentDigestReference": "fingerprint-ref",
  "outcome": "PENDING_SECOND_APPROVAL"
}
```

**Reauth verified ≠ authorization Permit ≠ business COMMITTED.** Một người có thể xác thực lại thành công nhưng thiếu role; PDP có thể Permit nhưng DB rollback; command có thể chỉ tạo yêu cầu review chứ chưa đổi payout thật.

Không ghi đầy đủ số tài khoản, OTP, password, raw assertion, proof token hoặc secret vào audit chung. Hạn chế truy cập log theo tenant/role, bảo vệ tính toàn vẹn và retention; audit high-risk action không nên bị chính actor vừa thực hiện quyền xóa tùy ý.

## 34. Error semantics và không làm lộ thông tin

| Trường hợp | Response/flow minh họa | Điều bắt buộc |
| --- | --- | --- |
| Chưa đăng nhập/session hết hạn | `401` hoặc redirect login an toàn | Không tạo/commit action |
| Không có permission trên tenant/resource | `403` hoặc `404` che tồn tại | Không tiết lộ dữ liệu private |
| Đủ role nhưng cần xác thực lại | `409 REAUTH_REQUIRED` hoặc flow challenge riêng | Chưa mutate |
| Challenge sai/hết hạn/đã dùng | `400/403 REAUTH_FAILED` | Không phát proof |
| Assurance thấp hơn mức yêu cầu | `403 STEP_UP_INSUFFICIENT` | Không downgrade |
| Proof đúng nhưng intent khác | `409/403 REAUTH_INTENT_MISMATCH` | Không mutate |
| Proof đã consumed | `409 REAUTH_ALREADY_USED` (hoặc generic) | Không thực thi lần hai |
| Role bị thu hồi sau proof | `403/404` | Không mutate |
| Resource/version đổi | `409/412` | Không sử dụng confirmation cũ |
| Auth/PDP/PIP/verification source unavailable | `503` | Fail closed |
| Transaction thành công nhưng cần dual approval | `202`/response pending review | Không báo đã áp payout |

Mã status là **ví dụ contract**, không phải chuẩn bắt buộc cho mọi API. Với resource cần ẩn tồn tại, tránh trả lỗi tiết lộ tenant, owner, registered authenticator, proof reference hoặc người nhận. Internal audit có thể giữ mã lỗi cụ thể, response public nên ngắn gọn.

## 35. Cần kiểm thử ba boundary, không chỉ form xác thực lại

Một test “user thấy modal và nhập OTP đúng” **không đủ**. Cần kiểm:

1. **Initiation/preflight:** Chỉ principal có khả năng thực hiện action trong scope thật mới được tạo pending action. Không tiết lộ private resource hoặc vượt tenant.
2. **Authenticator verification:** Challenge đúng principal/session/pending intent/origin/RP, assurance phù hợp, hạn, single-use và attempt limits.
3. **Final commit:** Proof bind actor/session/action/tenant/resource/intent, permission/SoD/state còn đúng, commit guard và single-use proof có tính nguyên tử.
4. **Side effects:** Khi Deny/expired/replay, DB, outbox, queue, payout configuration và notification không được thay đổi ngoài audit/attempt tracking hợp lệ.
5. **Cross-surface:** Web form, mobile API, CLI, internal RPC, worker và legacy endpoint phải bảo vệ cùng action.

### Seed fixture độc lập

```text
Tenant org_a:
  Bob = billing_admin, session s_bob, WebAuthn credential hợp lệ
  Alice = viewer, session s_alice
  payout_org_a = active, version 42, bank account X

Tenant org_b:
  Lan = billing_admin@org_b
  payout_org_b = active, version 7, bank account Z

Policy:
  billing:change-payout-account => billing_admin tại tenant thật
  assurance => phishing-resistant-uv
  proof => single use, bound to intent, short TTL
  final state => pending review (dual approval workflow)
```

**Positive control:** Bob hoàn tất reauth hợp lệ cho payout A, final request tạo đúng **một** yêu cầu pending review. **Negative controls:** Alice viewer, Lan admin tenant B, proof sai intent, role revoke, expired, replay không tạo yêu cầu hợp lệ.

## 36. Integration tests: proof đúng, người đúng, giao dịch đúng

Đây là **giả mã kiểm thử**. Các helper `api`, `fixture`, `testDb`, `testOutbox` và `simulatedAuthenticator` được giả định là công cụ của dự án, không phải thư viện có sẵn.

```ts
test("authorized Bob reauthenticates and submits exactly one intent",
  async () => {
    await fixture.resetPayout("org_a", "payout_org_a", 42);
    await fixture.makeBillingAdmin("user_bob", "org_a");
    const initial = await testDb.payout("org_a", "payout_org_a");

    const intent = await api.createPayoutIntent({
      as: "user_bob",
      tenantId: "org_a",
      resourceId: "payout_org_a",
      expectedVersion: 42,
      newBankAccount: "00012345678"
    });
    expect(intent.status).toBe(201);

    // Test authenticator được kiểm soát, đã đăng ký với user_bob
    // và ký challenge gắn đúng origin/RP/pending action.
    const proof = await simulatedAuthenticator.completeWebAuthn({
      actor: "user_bob",
      session: "s_bob",
      pendingActionId: intent.body.pendingActionId
    });
    expect(proof.status).toBe(200);

    const result = await api.commitPayoutIntent({
      as: "user_bob",
      tenantId: "org_a",
      pendingActionId: intent.body.pendingActionId,
      proofId: proof.body.reauthProofId,
      idempotencyKey: "one-valid-attempt"
    });
    expect(result.status).toBe(200);
    expect(result.body.data.status).toBe("payout-change-pending-review");

    const after = await testDb.payout("org_a", "payout_org_a");
    expect(after.version).toBeGreaterThan(initial.version);
    expect(await testDb.countPendingPayoutReviews(
      "org_a", "payout_org_a"
    )).toBe(1);
  }
);
```

Không nên dùng một `fixture.forceReauthenticated=true` để giả lập assertion trong **mọi** test: nó có thể che lỗi challenge/verifier. Với nhóm negative WebAuthn, test phải cố tình tạo assertion sai RP/challenge/UV bằng authenticator test phù hợp.

### Test thay intent nhưng giữ proof

```ts
test("proof for bank X cannot authorize bank Y", async () => {
  const x = await fixture.createVerifiedPayoutIntent({
    as: "user_bob",
    tenantId: "org_a",
    bankAccount: "00012345678"
  });
  const before = await testDb.payout("org_a", "payout_org_a");
  const outboxBefore = await testOutbox.count(
    "org_a", "payout_org_a", "PayoutChangeRequested"
  );

  const response = await api.commitPayoutIntent({
    as: "user_bob",
    tenantId: "org_a",
    pendingActionId: x.pendingActionId,
    proofId: x.proofId,
    // Test harness cố gắng đổi dữ liệu ở final request.
    overrideChange: { accountNumber: "99999999999" }
  });
  expect([400, 403, 409]).toContain(response.status);
  expect(await testDb.payout("org_a", "payout_org_a")).toEqual(before);
  expect(await testOutbox.count(
    "org_a", "payout_org_a", "PayoutChangeRequested"
  )).toBe(outboxBefore);
});
```

Trong API contract chuẩn của bài, final request **không nhận `overrideChange`**, vì canonical intent đã được lưu ở server. Test này cố tình gửi **field không được phép**; parser phải reject. Đồng thời cần một test nội bộ chứng minh command service so khớp digest với dữ liệu được ghi, không chỉ bỏ qua body ở HTTP.

### Test đổi session

```ts
test("proof cannot be used from another session of same user", async () => {
  const p = await fixture.createVerifiedPayoutIntent({
    as: "user_bob",
    session: "s_bob_1",
    tenantId: "org_a"
  });
  const response = await api.commitPayoutIntent({
    as: "user_bob",
    session: "s_bob_2",
    tenantId: "org_a",
    pendingActionId: p.pendingActionId,
    proofId: p.proofId
  });
  expect([403, 404, 409]).toContain(response.status);
  expect(await testDb.countPendingPayoutReviews(
    "org_a", "payout_org_a"
  )).toBe(0);
});
```

**Hai session thuộc cùng principal vẫn khác nhau về trust binding.** Nếu sản phẩm chủ động thiết kế proof vượt session, cần threat model, capability và cơ chế xác thực rõ; đó không phải mặc định cho high-risk action.

## 37. Integration tests: replay, race và revocation

```ts
test("a proof is consumed once even with two concurrent commits",
  async () => {
    const p = await fixture.createVerifiedPayoutIntent({
      as: "user_bob",
      tenantId: "org_a"
    });

    const [a, b] = await Promise.all([
      api.commitPayoutIntent({
        as: "user_bob",
        tenantId: "org_a",
        pendingActionId: p.pendingActionId,
        proofId: p.proofId,
        idempotencyKey: "attempt-a"
      }),
      api.commitPayoutIntent({
        as: "user_bob",
        tenantId: "org_a",
        pendingActionId: p.pendingActionId,
        proofId: p.proofId,
        idempotencyKey: "attempt-b"
      })
    ]);

    const successful = [a, b].filter(r => r.status === 200);
    expect(successful).toHaveLength(1);
    expect(await testDb.countPendingPayoutReviews(
      "org_a", "payout_org_a"
    )).toBe(1);
  }
);

test("revoke billing_admin after reauth blocks final commit", async () => {
  const p = await fixture.createVerifiedPayoutIntent({
    as: "user_bob", tenantId: "org_a"
  });
  const before = await testDb.payout("org_a", "payout_org_a");

  await fixture.revokeRoleAuthoritatively(
    "user_bob", "billing_admin", "org_a"
  );
  const response = await api.commitPayoutIntent({
    as: "user_bob", tenantId: "org_a",
    pendingActionId: p.pendingActionId,
    proofId: p.proofId
  });
  expect([403, 404]).toContain(response.status);
  expect(await testDb.payout("org_a", "payout_org_a"))
    .toEqual(before);
});
```

Để hai test trên có ý nghĩa, fixture phải:

- Đảm bảo proof tồn tại và còn hạn trước khi thử cạnh tranh.
- Dùng hai request **thực sự đồng thời** chứ không tự tuần tự hóa ở test harness.
- Kiểm database, outbox/side effect, không chỉ số HTTP 200.
- Xác minh revoke đã **commit ở authority** và contract consistency yêu cầu ngăn action sau revoke.
- Dùng fixture sạch/transaction isolation cho từng test; test trước không được làm payout đổi version rồi khiến test sau pass chỉ vì `409` sai state.

### Kiểm tra đúng lý do Deny

Public API có thể trả lỗi chung, nhưng audit/test channel có quyền có thể so:

```ts
const decision = await fixture.auditDecisionFor(response.requestId);
expect(decision.action).toBe("billing:change-payout-account");
expect(decision.reason).toBe("ROLE_REVOKED");
expect(decision.enforcementOutcome).toBe("NOT_EXECUTED");
```

Không lộ user role, tenant owner hoặc credential enrollment detail qua public error để phục vụ test.

## 38. Ma trận kiểm thử Reauthentication

| # | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | Bob đúng role, đúng tenant, WebAuthn UV và intent X | Positive: tạo một pending-review request |
| 2 | Alice viewer xác thực lại thành công | Deny business action; không mutation |
| 3 | Lan billing admin@org_b đổi payout org_a | Cross-tenant Deny |
| 4 | Anonymous gọi API intent | 401, không pending action |
| 5 | Session Bob revoked trước tạo intent | Không tạo intent |
| 6 | Session Bob revoked sau verify trước commit | Không commit |
| 7 | Bob dùng proof session s1 trên s2 | Reject |
| 8 | Bob dùng proof trên tài khoản Alice | Reject |
| 9 | Proof org_a dùng với org_b | Reject |
| 10 | Proof action payout dùng cho grant-admin | Reject |
| 11 | Proof payout resource A dùng cho payout resource B | Reject |
| 12 | Proof cho tài khoản ngân hàng X dùng với Y | Reject |
| 13 | Proof cho version 42 sau resource thành 43 | Conflict/reauth flow mới |
| 14 | Proof đã hết hạn | Reject, không mutation |
| 15 | Challenge hết hạn trước verify | Không phát proof |
| 16 | Challenge đã verify gửi lại assertion | Replay bị chặn |
| 17 | Hai commit đồng thời cùng proof | Chỉ một business attempt thành công |
| 18 | Proof đã consumed, key mới | Reject, không mutation mới |
| 19 | Cùng idempotency key sau commit, cùng intent | Trả outcome cũ, không execute lại |
| 20 | Idempotency key cũ dùng cho intent khác | Reject conflict |
| 21 | Client gửi `reauthenticated:true` | Không tạo quyền |
| 22 | Client gửi `isAdmin:true` hoặc `role:billing_admin` | Không nâng quyền |
| 23 | Client sửa `tenantId`/`actorId` trong JSON | Server dùng nguồn tin cậy |
| 24 | Client dùng email OTP khi policy yêu cầu WebAuthn UV | Không downgrade |
| 25 | WebAuthn assertion không có UV | Reject |
| 26 | WebAuthn challenge khác pending action | Reject |
| 27 | WebAuthn RP ID hash sai | Reject |
| 28 | WebAuthn origin không nằm trong allowlist | Reject |
| 29 | Credential ID không thuộc principal | Reject |
| 30 | Assertion chữ ký sai | Reject |
| 31 | Authenticator bị revoked/disabled | Reject |
| 32 | WebAuthn response đã được dùng | Single-use chống replay |
| 33 | Passkey sign counter 0 | Không tự coi là clone; theo policy credential |
| 34 | Password đúng nhưng proof không bind intent | Test phát hiện replay/scope flaw |
| 35 | TOTP sai/hết hạn/đã dùng | Reject theo verifier policy |
| 36 | OTP spam qua nhiều phiên | Rate-limit + telemetry/abuse defense |
| 37 | Push fatigue/approval không có transaction context | Không coi là intent confirmation mạnh |
| 38 | Missing CSRF token trên cookie-based flow | Reject theo CSRF contract |
| 39 | Modal frontend ẩn nhưng API commit vẫn gọi trực tiếp | Server chặn thiếu proof |
| 40 | Client dùng HTTP API cũ không có reauth PEP | Regression test FAIL |
| 41 | GraphQL/RPC gọi cùng action nhưng bỏ proof | Không bypass |
| 42 | Worker credential có đặc quyền rộng, không actor binding | Confused deputy bị chặn |
| 43 | Command queue thực thi sau role revoke | Reauthorize theo current-time policy |
| 44 | Command queue tồn tại sau proof expiry | Theo sealed-command/expiry contract, không tin vô hạn |
| 45 | Role Bob bị revoke giữa verify và commit | Không commit trái quyền |
| 46 | Tenant bị suspended giữa verify và commit | Không commit |
| 47 | Explicit deny được tạo sau verify | Không commit |
| 48 | Payout config đổi owner/tenant/version | Guard fail |
| 49 | PDP/PIP không sẵn sàng | Indeterminate/fail closed |
| 50 | WebAuthn verifier outage | Không phát proof giả |
| 51 | Proof storage không sẵn sàng | Không commit bằng cờ client |
| 52 | Proof audit ghi success nhưng transaction rollback | Không ghi business COMMITTED |
| 53 | DB rollback sau claim proof cùng transaction | Không side effect; retry semantics rõ |
| 54 | Notification được gửi trước payout transaction | Test FAIL nếu báo sai outcome |
| 55 | Account recovery dùng method yếu để tắt MFA | Áp recovery policy, không tự bypass |
| 56 | Người dùng thêm authenticator mới | Authz/reauth/security notification phù hợp |
| 57 | Người dùng xóa authenticator cuối | Anti-lockout + bảo đảm đủ mạnh |
| 58 | Support operator đặt reauth flag để bypass | Deny hoặc controlled break-glass |
| 59 | UI hiển thị X, server intent digest lại là Y | Không chấp nhận giao dịch lệch |
| 60 | Canonical Unicode/whitespace cho beneficiary | Digest nhất quán theo schema |
| 61 | Unknown field trong change payload | Reject/allowlist, không mass assignment |
| 62 | Pending action bị hủy khi proof còn hạn | Không commit |
| 63 | Rate limit tạo quá nhiều pending actions | Không DoS/không tạo vô hạn |
| 64 | User chuyển tenant sau xác thực lại | Proof không chuyển quyền |
| 65 | User đổi session sau step-up | Rebind/restart theo policy, không dùng proof cũ |
| 66 | Client thử đọc proof của principal khác | Không tiết lộ proof/credential |
| 67 | High-risk payout chứa tài khoản private trong audit | Không log full bank account/secret |
| 68 | Dual approval chưa hoàn tất nhưng API trả “applied” | Test FAIL, chỉ trả pending-review |
| 69 | Second approver là chính actor đầu | SoD/dual-control Deny |
| 70 | Negative request trả 403 nhưng DB/outbox đổi | Test FAIL: side effect |
| 71 | Expired proof nhưng cached Permit vẫn còn | Không dùng cache thay proof |
| 72 | Evidence 2 phút tuổi cho requirement 1 phút | Reject theo freshness policy |

### Đo gì khi request bị từ chối?

Đừng chỉ assert `response.status !== 200`. Trước và sau negative attempt phải xác minh:

- Payout config, version, beneficiary/bank info không thay đổi.
- Không tạo pending-review record hợp lệ ngoài ý muốn.
- Không tạo domain event `PayoutChanged`/`PayoutChangeApproved` sai.
- Không enqueue transfer/payment/export job.
- Không gửi email/webhook với thông tin payout mới như thể đã áp dụng.
- Proof/challenge state phản ánh đúng failure, retry hoặc consumed semantics.
- Audit chỉ có request/reauth/denial phù hợp; business outcome không ghi `COMMITTED`.
- Không lộ secret, OTP, authenticator raw data hoặc tài khoản ngân hàng đầy đủ trong response/log.

## 39. Bài tập tình huống và lời giải

### Tình huống A — MFA khi đăng nhập từ sáng

Bob đăng nhập bằng password + TOTP lúc 08:00. Lúc 16:00, Bob muốn đổi tài khoản nhận thanh toán. Server chỉ kiểm `session.mfa=true` rồi cho phép.

**Đáp án:** Không đủ nếu action yêu cầu **fresh reauthentication**. Cần kiểm thời điểm và mức assurance mới, action/intent binding và authorization hiện hành. `mfa=true` từ sáng không phải proof mới vô hạn.

### Tình huống B — OTP của tenant khác

Lan hoàn thành xác thực lại bằng WebAuthn cho session của mình trong `org_b`. Lan dùng cùng proof để chuyển quyền quản trị tài liệu của `org_a`.

**Đáp án:** Proof phải bind principal/session/tenant/action/resource và intent. Dù WebAuthn hợp lệ, Lan còn thiếu authorization tenant A; PEP phải Deny.

### Tình huống C — Đổi tài khoản sau xác thực lại

Bob xác nhận bank account X; một tab khác gửi final commit thay thành Y với cùng proof.

**Đáp án:** Pending action và proof cần gắn digest của **canonical intent X**. Server không nhận field mới trong final body hoặc so hash/phiên bản trước commit; thay đổi sang Y phải tạo workflow mới. Reauth identity đơn thuần không đủ.

### Tình huống D — WebAuthn assertion có user presence nhưng không UV

Một authenticator trả assertion chữ ký hợp lệ, có user presence nhưng không có cờ `UV`. Policy payout yêu cầu phishing-resistant method với user verification.

**Đáp án:** Chữ ký hợp lệ chưa đủ. Server verifier phải kiểm đúng flag/user verification và assurance policy; không nhận một giá trị `userVerification:"required"` do client tự khai làm bằng chứng UV.

### Tình huống E — Proof sử dụng hai lần

Hai request đồng thời dùng cùng `reauthProofId`; cả hai đọc `consumed=false` rồi thực thi thay payout.

**Đáp án:** Check-then-act không nguyên tử gây replay. Cần atomic claim/row lock/unique guard gắn với business transaction hoặc cơ chế single-use phân tán phù hợp; một proof chỉ được cấp quyền cho một attempt hợp lệ theo contract.

### Tình huống F — Role bị thu hồi

Bob xác thực lại thành công lúc 10:00. Lúc 10:01 role billing admin bị thu hồi. Lúc 10:02 Bob gửi final request.

**Đáp án:** Proof vẫn có thể đúng về identity nhưng **business authorization đã thay đổi**. PEP/PDP kiểm role tại tenant/resource và guard trước commit, Deny nếu không còn quyền. Không dùng `proof.verifiedAt` thay check membership.

### Tình huống G — Mất security key

Một admin không còn security key. Ứng dụng cho nhập email OTP để tắt MFA rồi ngay lập tức chuyển payout không cần kiểm khác.

**Đáp án:** Đây là downgrade/recovery bypass. Cần recovery workflow riêng với assurance, alert, rate limits, cooling period hoặc independent approval tương ứng threat model. Không mặc định email OTP tương đương security key cho high-risk action.

### Tình huống H — Worker chậm xử lý

Bob hoàn tất reauth và enqueue command đổi payout. Worker xử lý sau 45 phút với proof đã hết hạn.

**Đáp án:** Cần công bố semantics: proof đã **single-use để niêm phong intent và command** khi enqueue hay cần reauth còn mới tới lúc execute. Với policy bài, worker vẫn phải kiểm provenance, current authorization và state; không coi proof cũ là quyền thực thi không giới hạn.

### Tình huống I — CSRF hợp lệ nhưng thiếu role

Alice là viewer có session, CSRF token và xác thực lại hợp lệ. Alice gọi endpoint grant-admin.

**Đáp án:** CSRF, authentication và reauthentication không tạo permission. `member:grant-admin` cần RBAC/ABAC/tenant scope riêng, có thể thêm approval/SoD. PEP Deny và không có role grant side effect.

### Tình huống J — Return code đúng nhưng side effect sai

Server trả `403 REAUTH_REQUIRED`, nhưng trước đó đã enqueue `ChangePayoutCommand`.

**Đáp án:** Đây là thất bại enforcement. Chặn trước side effect; commit/outbox chỉ xảy ra sau proof và authorization hợp lệ. Integration test phải kiểm queue/outbox/DB không đổi.

### Tình huống K — Đủ assurance nhưng không đúng phiên

Bob xác thực lại ở tab/session S1, rồi một browser khác có session S2 gửi proof của S1. Cả hai session đều là Bob.

**Đáp án:** Proof của mô hình bài bị bind với session S1, nên S2 bị reject. Không chỉ so `principalId`. Nếu thiết kế cho cross-session proof, cần capability scope, audience và threat model riêng.

### Tình huống L — Bảo vệ bằng dual control

Bob là người đề xuất đổi payout và đã xác thực lại thành công. Bob cũng là người duyệt cuối vì có role admin toàn tenant.

**Đáp án:** Nếu policy yêu cầu maker–checker, Bob **không được tự duyệt** yêu cầu của mình. Reauthentication mạnh không thay separation of duties; người duyệt thứ hai cần authority độc lập và có thể cần reauth riêng.

## 40. Checklist triển khai Reauthentication

- [ ] Đã xác định rõ **action high-risk** nào cần reauthentication và theo risk tier?
- [ ] Authentication, reauthentication, step-up và authorization được kiểm độc lập?
- [ ] PEP/PDP/PIP kiểm subject/action/resource/tenant/context và explicit deny?
- [ ] Freshness window và assurance requirement được server định nghĩa, không tin timestamp/cờ client?
- [ ] Authenticator đáp ứng policy (phishing resistance, user verification, factor classes khi cần)?
- [ ] WebAuthn verifier kiểm signature/challenge/RP ID/origin/registered credential/UV/challenge single-use?
- [ ] Không tự downgrade từ phương thức mạnh sang email/SMS OTP cho action nhạy cảm?
- [ ] Pending intent được normalize/validate bằng schema, có digest và version chuẩn hóa?
- [ ] User nhìn thấy đúng thông tin giao dịch cần xác nhận; không xác nhận mơ hồ?
- [ ] Challenge gắn principal/session/pending intent, entropy/expiry/attempt limits phù hợp?
- [ ] Proof gắn principal/session/tenant/action/resource/intentDigest/assurance/expiry?
- [ ] Proof là opaque/signed reference đáng tin, không chỉ `reauthenticated=true`?
- [ ] Một proof chỉ được tiêu thụ một lần với atomic claim/chống replay?
- [ ] Khi thay đổi bất kỳ field nhạy cảm của intent, proof cũ không dùng được?
- [ ] Final request tái xác thực session và tái kiểm **current authorization** trước action?
- [ ] Business guard kiểm tenant/resource/version/SoD/role/approval và không chỉ tin precheck?
- [ ] Revocation/authority state ở service hoặc DB khác được đồng bộ theo consistency contract thực?
- [ ] CSRF, XSS, clickjacking, session fixation và origin confusion được bảo vệ riêng?
- [ ] Rate limiting, chống MFA fatigue và chống brute force áp dụng ở challenge/verification/commit?
- [ ] Recovery, thêm/xóa authenticator và break-glass có policy riêng, audit và giới hạn scope?
- [ ] Idempotency không cho thực thi lại business action bằng proof đã consumed?
- [ ] Async worker không dùng session cookie/OTP trong queue, có provenance và execution-time checks?
- [ ] Audit tách `REAUTH_VERIFIED`, `AUTHORIZATION_DECISION` và business outcome?
- [ ] Không log password, OTP, raw assertion, proof secret hoặc chi tiết ngân hàng không cần thiết?
- [ ] Tests bao phủ positive path, sai tenant/session/actor/intent, expiry, replay, revoke và race?
- [ ] Khi bị Deny/Indeterminate, test xác minh **không mutation, grant, queue, outbox, email, export hoặc payment trái quyền**?

## 41. Kết luận

**Reauthentication** là một lớp bảo vệ cần thiết cho các hành động rủi ro cao, nhưng **không tự cấp quyền**. Một thiết kế an toàn yêu cầu bằng chứng xác thực mới đạt mức assurance phù hợp, **gắn với principal, session, tenant, action, resource và đúng ý định giao dịch**, có thời hạn ngắn và chống replay.

Ở bước cuối, server phải **tái kiểm RBAC/ABAC/ACL, tenant isolation, SoD, trạng thái tài nguyên và những điều kiện nghiệp vụ hiện hành**, rồi tiêu thụ proof một lần và thực hiện mutation với guard/transaction/audit nhất quán. Phương thức xác thực mạnh như WebAuthn/passkey giúp giảm một số loại tấn công phishing, nhưng không thay thế intent binding, CSRF/XSS defense, recovery policy, revocation semantics hoặc independent approval.

Khi thực thi nhất quán trên web, API, microservices và worker, quy trình **fresh authentication + current authorization + transaction-specific confirmation + atomic execution** sẽ giảm rủi ro chiếm quyền phiên, đổi giao dịch ngoài ý định, leo thang đặc quyền và thay đổi dữ liệu nhạy cảm trái phép — đúng tinh thần **least privilege**, **deny by default** và **fail closed** của module.
