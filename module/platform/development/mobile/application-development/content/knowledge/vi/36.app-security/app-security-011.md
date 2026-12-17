# Thiết kế phản ứng khi phát hiện phiên bị lạm dụng hoặc khóa bị lộ

Một ứng dụng di động có thể bảo vệ token trong Android Keystore hoặc iOS Keychain, sử dụng HTTPS và yêu cầu đăng nhập đúng quy trình nhưng vẫn gặp sự cố: refresh token bị lộ qua log, một phiên đăng nhập bị sử dụng trên thiết bị lạ, khoá ký JWT phía máy chủ bị lộ từ CI, một SDK gửi thông tin xác thực đến endpoint ngoài ý muốn hoặc người dùng báo mất điện thoại đang đăng nhập. Khi đó, câu hỏi quan trọng không còn là “token đã được lưu ở đâu?” mà là: **phát hiện thế nào, chặn những hành vi nào ngay, thu hồi ở đâu, bảo toàn dữ liệu ngoại tuyến ra sao, xoay khóa như thế nào để không mở lại quyền trái phép và lấy bằng chứng nào cho kết luận sự cố đã được khống chế?**

Đây là bài học của chương **Bảo mật ứng dụng** trong mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng native Android/iOS với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời hiểu điểm giao với giải pháp đa nền tảng. Chủ đề này tập trung vào **thiết kế phản ứng sự cố xác thực và khóa** trên cả **thiết bị, API/backend, nhà cung cấp danh tính (IdP), hệ thống ký khóa, CI/CD và bộ phận hỗ trợ**. Không thể giải quyết sự cố chỉ bằng cách hiện hộp thoại “Đăng nhập lại”.

> **Nguyên tắc chính:** **Thu hồi quyền phải được thực thi ở ranh giới tin cậy của máy chủ**, trong khi ứng dụng Android/iOS phải đồng bộ trạng thái an toàn, dừng công việc dùng credential cũ, bảo vệ dữ liệu cục bộ và hỗ trợ người dùng khôi phục. Không giả định push, logout UI, xóa một token trong bộ nhớ, JWT tự hết hạn, đổi mật khẩu hoặc cập nhật app là đủ để ngăn kẻ đang giữ credential còn hiệu lực.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **phiên người dùng, access token, refresh token, refresh-token family, device-bound key, API key, server signing key, CI/store signing key và recovery credential** theo nơi lưu, mức quyền, khả năng thu hồi và phạm vi ảnh hưởng.
2. Phân loại tín hiệu nghi ngờ lạm dụng phiên hoặc lộ khóa theo **độ tin cậy, tác động, độ khẩn, khả năng giả dương** và chính sách xác minh.
3. Thiết kế một luồng **phát hiện → triage → containment → revoke → key rotation → recovery → monitoring → postmortem** có owner và kiểm chứng ở từng bước.
4. Thiết kế **server-enforced session revocation** có hiệu lực trên mọi API nhạy cảm, bao gồm nền/đồng bộ ngoại tuyến, thay vì chỉ logout trên thiết bị bị phát hiện.
5. Giải thích vì sao **JWT access token tự xác minh**, cache auth, clock skew, offline API gateway và propagation lag có thể làm thời điểm thu hồi khác thời điểm bấm “Thu hồi”.
6. Hiểu refresh-token rotation, reuse detection, idempotency/concurrency và phân biệt reuse có vẻ đáng ngờ với retry hợp lệ có thể xảy ra trong điều kiện mạng chập chờn.
7. Phân biệt **xoay refresh-token/session credential** với **xoay server signing key và JWKS**, API secrets, push credentials hoặc application-signing key; chọn playbook tương ứng.
8. Dùng Android Kotlin/Jetpack và iOS Swift/Keychain để xử lý `REAUTH_REQUIRED`, chặn stale callbacks, dừng worker/request và cô lập outbox theo account.
9. Giữ đúng quyền riêng tư và trải nghiệm người dùng: thông báo bảo mật có thể kiểm chứng, khôi phục tài khoản, xóa/giữ dữ liệu offline theo policy, hỗ trợ thiết bị bị mất và không phơi bày token trong log.
10. Xây ma trận test theo **unit, API, integration, database, Android device, iOS device, CI security** và ghi bằng chứng trung thực về những nhánh đã/ chưa được chạy.

## 2. Tình huống xuyên suốt: hai thiết bị, một phiên khả nghi

Bài dùng tình huống **“Nhật ký hiện trường”** hoàn toàn **giả định** để kiểm tra phản ứng ở nhiều tầng. Người dùng lưu ghi chú/ảnh offline rồi đồng bộ qua API. Một tài khoản thử nghiệm `acct-A` đang đăng nhập trên Android `D-A1` và iPhone `D-I1`; tài khoản `acct-B` là tài khoản thử nghiệm khác để kiểm tra không trộn dữ liệu.

### 2.1. Bộ dữ kiện synthetic

| Thuộc tính | Giá trị dùng trong bài | Lưu ý |
|---|---|---|
| Chủ tài khoản | `acct-A` | Không dùng email/PII làm log identifier |
| Tài khoản kiểm tra cách ly | `acct-B` | Không có quyền đọc tài liệu của A |
| Android test device | `D-A1` | Có một phiên hiện hành và outbox offline |
| iPhone test device | `D-I1` | Phiên độc lập cùng tài khoản A |
| Phiên nghi ngờ | `S-A1` | Gắn owner, device, issuedAt, revokedAt |
| Phiên còn hợp lệ ban đầu | `S-I1` | Có thể hoặc không bị thu hồi theo phạm vi sự cố |
| Token truy cập trên D-A1 | `AT-A1-01` | **Chỉ nhãn fixture, không phải giá trị bearer token** |
| Refresh token hiện hành | `RT-A1-07` | Nhãn fixture; server không lưu raw token để tra cứu |
| Refresh-token family | `RF-A1` | Cho phép thu hồi cả chuỗi rotation |
| Ghi chú offline chờ đồng bộ | `NOTE-042` / `op-042` | Không gửi bằng token đã bị thu hồi |
| Tài khoản B sau đổi phiên | `acct-B` | Không nhận callback/outbox A |
| Thời điểm cảnh báo | `T0 = 10:00:00` | Mốc **synthetic**, không phải thời điểm sự cố thật |
| Thời điểm backend ghi revoke | `T0+15s` | Target trong bài thực hành, **không phải SLA thực tế** |
| Token access lifetime | 10 phút giả định | Chỉ để nêu rủi ro quyền còn hiệu lực nếu không có kiểm tra thu hồi |
| Kênh thông báo | UI phiên hợp lệ, email/push khi phù hợp | Push có thể đến trễ/mất |

Các token IDs ở trên **không có giá trị xác thực**; chúng được chọn để viết timeline và test assertions. Không tạo raw bearer tokens hoặc private keys thật trong tài liệu, logs, screenshots, bug tickets hay CI artifacts.

### 2.2. Dữ kiện đầu vào và dấu hiệu

Backend thấy **hai lần sử dụng refresh credential được đánh dấu giống một token đã consumed**, nhưng một sự kiện có thể là retry sau mất ACK; đồng thời có request nhạy cảm từ một network origin chưa từng quan sát với phiên `S-A1`. Đây là **tín hiệu nghi ngờ**, không tự chứng minh người dùng có hành vi sai hoặc token đã bị đánh cắp. Hệ thống triage:

1. Có chứng cứ credential bị dùng lại theo cách không phù hợp với rotation policy.
2. Có hoặc chưa có bằng chứng token xuất hiện trong crash log, CDN log hoặc vendor SDK.
3. Có request thay đổi dữ liệu từ một client không khớp device binding hay chỉ thay IP/VPN?
4. Có thể là concurrent refresh từ hai worker của cùng app không?
5. Các backend API còn chấp nhận access token phiên `S-A1` sau thời điểm revoke không?

Mục tiêu là chặn việc tiếp tục sử dụng một phiên bị xác nhận có nguy cơ, **đồng thời giảm khóa nhầm tài khoản** và bảo vệ ghi chú offline chưa đồng bộ.

### 2.3. Các nhánh cần tách biệt

| Nhánh | Sự kiện độc lập | Phạm vi phản ứng cần cân nhắc |
|---|---|---|
| **A** | Người dùng báo mất `D-A1` | Thu hồi `S-A1`, bảo vệ data local trên thiết bị mất, giữ `S-I1` nếu policy cho |
| **B** | Refresh token `RT-A1-07` bị reuse bất thường | Thu hồi `RF-A1` và đánh giá sessions liên quan, chống false-positive do retry |
| **C** | Access token có thể còn dùng 10 phút | Enforce revocation ở backend, không chỉ chờ `exp` |
| **D** | Khóa ký JWT phía server bị lộ | Xoay signing keys/JWKS, ngăn token giả, phạm vi lớn hơn một user |
| **E** | Key API/CI hoặc vendor SDK secret bị lộ | Rotate/restrict secret đúng loại, review signing/publish pipeline |
| **F** | Android offline outbox `op-042` chờ sync trong lúc revoke | Dừng upload bằng old credential, giữ/giải quyết draft theo owner/reauth policy |
| **G** | A logout, B login rồi callback A đến muộn | Không commit dữ liệu A/đổi UI của B |
| **H** | Cảnh báo do retry hợp lệ sau timeout | Triage có evidence, không khóa tài khoản hàng loạt vô điều kiện |

**Không cộng dồn dữ kiện các nhánh** thành một incident duy nhất nếu không có bằng chứng. Mỗi test run có initial state, timeline, trigger, expected và bằng chứng riêng.

## 3. Xác định “phiên”, “khóa” và ranh giới tin cậy

### 3.1. Phân loại credential

| Thành phần | Ai sở hữu và thường lưu ở đâu? | Hậu quả nếu lộ | Phương án chính |
|---|---|---|---|
| Access token dạng bearer | Client có bản tạm; server/gateway xác minh | Gọi API trong quyền scope/lifetime | Hết hạn ngắn, server revocation check hoặc introspection khi yêu cầu tức thời |
| Refresh token | Client secure storage; server lưu hash/reference | Tạo access token mới liên tục nếu chưa revoke | Rotation, reuse detection, family revocation |
| Session record `sid` | Backend/IdP | Đại diện quan hệ owner–device–status | Server-side revoke, audit trail |
| Device private key | Keystore/Keychain/Secure Enclave/StrongBox khi có | Ký/chứng minh sở hữu thiết bị tùy thiết kế | Không xuất raw private key, revoke device binding, re-enroll |
| Public key/JWKS | Phổ biến cho verifiers | Public key **không phải bí mật** | Rotation theo private signing key/alg/kid trust |
| JWT issuer signing private key | Server KMS/HSM/IdP | Có thể giả token cho nhiều sessions/audiences | Emergency rotation/rejection old key, issuer/audience checks |
| Backend API secret/vendor secret | Server/CI secret manager | Truy cập dịch vụ hoặc gửi dữ liệu dưới danh nghĩa app | Revoke/rotate secret, scope/quotas, trace affected calls |
| Client-embedded API key | Nằm trong ứng dụng phát hành | **Giả định có thể trích xuất** | Không dùng làm server secret; restrict scope/package/bundle/cert/backend authorization |
| Android app signing key | Release signing infrastructure | Phát hành/tamper distribution tùy hệ sinh thái | Incident playbook theo Play App Signing/key upgrade policy |
| iOS distribution certificate/private key | Apple developer/release infrastructure | Ký/phân phối artifact trong phạm vi quyền | Revoke/reissue theo Apple process, kiểm provisioning/build access |
| Push credentials/APNs token | Server credentials hoặc device push routing | Gửi push giả, mất khả năng giao tiếp | Rotate auth credentials, validate sender, không coi push là auth |
| Recovery codes/backup factors | User/identity system | Chiếm quyền trong quy trình recovery | Vô hiệu hóa/reissue yếu tố bị lộ, step-up recovery |

Không nên dùng chữ “**xoay khóa**” một cách chung chung. Thu hồi `RF-A1` khác hoàn toàn với xoay private key ký JWT của cả dịch vụ, khác với đổi credential gửi APNs, và khác nữa với app-store signing certificate. Mỗi loại có **phạm vi blast radius, thời điểm hiệu lực, dependency và rollback** riêng.

### 3.2. Một access token và refresh token có vòng đời khác

```text
User signs in / completes step-up
  -> server creates session S-A1
  -> issues access token AT-A1-01 (short lived)
  -> issues refresh token RT-A1-07 in family RF-A1

AT expires
  -> client presents RT-A1-07 to authorized token endpoint
  -> rotation returns RT-A1-08 + new access token
  -> server marks RT-A1-07 consumed according policy

Incident:
  -> backend revokes RF-A1 / S-A1
  -> no new refresh; protected API checks revocation policy
  -> client enters reauthentication workflow
```

Ví dụ này không yêu cầu toàn bộ ứng dụng dùng refresh token; có thể có session cookies, OAuth device credentials hoặc IdP-managed SDK. **Nguyên tắc** vẫn là: máy chủ phải có trạng thái thu hồi mà các điểm thực thi quyền truy cập tôn trọng.

### 3.3. JWT tự xác minh là điểm dễ hiểu sai

JWT được ký có thể chứa `exp`, `sub`, `aud`, `iss`, `sid`, `jti` và scopes; API gateway có thể xác minh chữ ký và hạn dùng **mà không hỏi backend session store**. Nếu access token sống 10 phút và session bị revoke ngay ở `T0`, một verifier chỉ kiểm signature+`exp` có thể **vẫn chấp nhận token tới khi hết hạn**. Tính “đã logout” của UI không thay đổi điều này.

Các thiết kế kiểm soát rủi ro:

- **Opaque token + introspection/session store:** kiểm trạng thái hiện hành ở điểm thực thi theo policy.
- **JWT ngắn hạn + kiểm `sid`/revocation generation:** API nhạy cảm hỏi session state hoặc sử dụng cache revocation với SLA xác định.
- **Denylist theo `jti`/`sid`:** cần TTL và phân phối nhất quán giữa services.
- **User/session version:** issuer/validator so phiên bản đã thay khi revoke, chú ý propagation.
- **Sender-constrained tokens** khi kiến trúc phù hợp: giảm khả năng dùng bearer bị lộ, nhưng không thay revoke hoặc chống thiết bị bị compromise hoàn toàn.

Phải xác định **độ trễ chấp nhận được** giữa revoke và hiệu lực tại mỗi protected API. Với yêu cầu thu hồi ngay, một cache auth 5 phút không thể gọi là “immediate”. Tùy mức độ khẩn, phải bypass cache, push invalidation đáng tin cậy kết hợp server check, hoặc ngừng chấp nhận key/token cũ.

### 3.4. Thiết bị không phải nguồn quyết định quyền cuối cùng

Client có thể:

1. Xóa credential khỏi local Keychain/Keystore khi nhận server revoke.
2. Dừng request mới, hủy worker chỉ thuộc phiên cũ và buộc reauthenticate.
3. Che dữ liệu nhạy cảm trên màn hình, phân vùng offline store.
4. Thông báo người dùng về tình trạng tài khoản và bước khôi phục.

Nhưng client **không thể bảo đảm** kẻ đã sao chép token cũng xóa bản sao, thiết bị bị mất còn kết nối, hoặc push đến đúng lúc. **Backend** phải chặn token, refresh family, session và quyền tương ứng cho những request sau đó. Một ứng dụng bị can thiệp có thể bỏ qua UI logout, nên mọi authorization decision quan trọng vẫn phải được bảo vệ phía server.

### 3.5. Phân biệt “rò khóa” và “khóa công khai”

Public key/JWKS được công bố để xác minh chữ ký **không phải một sự cố lộ bí mật**. Sự cố là lộ **private signing key**, API secret, refresh token, device private key hoặc recovery factor. Nếu một hệ thống thấy public JWKS trong network traffic rồi báo “lộ khóa”, đó có thể là false alarm, cần kiểm loại key và trust boundary trước khi phát lệnh emergency rotate.

### 3.6. Rooted/jailbroken device và attestation

Một thiết bị được root/jailbreak hoặc có integrity signal bất thường **có thể tăng rủi ro** nhưng không tự chứng minh user gian lận hoặc token bị sao chép. Android Play Integrity, Android Keystore key attestation, Apple App Attest/DeviceCheck (khi phù hợp) cung cấp **tín hiệu** với coverage và khả năng lỗi riêng. Không coi attestation là danh tính người dùng hoặc bằng chứng không thể bị giả; cần kiểm server-side challenge, freshness, replay protection và fallback hợp lý cho thiết bị không hỗ trợ.

Nếu nghi device key bị compromise, revoke **binding/registration** tương ứng trên backend và yêu cầu enrollment mới, không chỉ xóa một file chứa public key.

## 4. Vòng đời xử lý sự cố từ cảnh báo đến khôi phục

### 4.1. Tám giai đoạn có thể quan sát

```mermaid
flowchart TD
  A["Detection: suspicious session / exposed secret signal"] --> B["Triage: verify evidence and scope"]
  B --> C{"Risk/action threshold met?"}
  C -->|"No / ambiguous"| D["Step-up verification, monitor, limit risky actions"]
  D --> B
  C -->|"Yes"| E["Contain: block risky action and protect data"]
  E --> F["Revoke sessions / refresh families / compromised keys"]
  F --> G["Rotate credentials and verify every enforcement point"]
  G --> H["Recover account and mobile offline state"]
  H --> I["Monitor recurrence, notify, postmortem and update playbooks"]
```

Mỗi mũi tên đại diện một **quyết định có người chịu trách nhiệm**. Một incident thực tế có thể cần containment **trước khi** triage hoàn chỉnh nếu có bằng chứng nghiêm trọng (ví dụ signing private key bị đưa lên kho công khai). Ngược lại, chỉ thấy IP di chuyển nhanh không đủ để khẳng định token bị trộm. Đừng biến flowchart thành quy tắc máy móc khóa tất cả tài khoản khi một tín hiệu yếu xuất hiện.

### 4.2. Phân loại mức độ rủi ro theo bằng chứng

| Tín hiệu | Độ tin cậy điển hình | Câu hỏi triage | Can thiệp có thể phù hợp |
|---|---|---|---|
| User báo mất điện thoại đăng nhập | Mạnh cho mất quyền kiểm soát thiết bị | Có xác minh danh tính người báo? Device/session ID? | Cho revoke thiết bị cụ thể ngay qua kênh an toàn |
| Refresh-token reuse sau rotation | Có thể mạnh; cũng có race/retry | Hai bên có cùng attempt/nonce? ACK loss? Reuse từ origin lạ? | Suspend family, step-up, revoke theo policy |
| Token literal xuất hiện trong log được bảo vệ | Evidence credential exposure | Token còn hiệu lực? Log/copy đã đến đâu? | Revoke token/family, bảo vệ log, điều tra data access |
| Một IP/geo bất thường | Yếu nếu đơn lẻ | VPN, roaming, NAT, shared carrier? | Risk score/step-up, không khóa ngay mọi tài khoản |
| Auth failures cao liên tục | Có thể là credential stuffing | Có brute-force pattern, account enumeration? | Rate limit, bot defense, MFA/step-up |
| Private issuer signing key bị lộ | Rất nghiêm trọng nếu chứng minh được | Key ID, phạm vi issuers, verifiers, thời điểm exposure? | Emergency key revocation/rotation và incident coordination |
| Mobile embedded API key lộ | Thường **giả định public** | Có bị cấu hình quá quyền/quota không? | Restrict backend API access, rotate nếu có misuse, không tin key một mình |
| Crash SDK thu raw Authorization | Mạnh cho privacy/credential leak | Báo cáo nào, vendor retention, user scope? | Tắt dữ liệu rò, revoke affected credentials, vendor incident process |
| Integrity signal fail | Không đủ kết luận user xấu | Thiết bị không hỗ trợ, version, network? | Risk-adjusted friction/step-up theo policy |

Risk score phải có cơ chế **giám sát false positives và kháng phân biệt đối xử**: người dùng đổi mạng, đi du lịch, chuyển vùng hoặc sử dụng thiết bị trợ năng không được bị mặc định coi là kẻ tấn công. Với các hành động phá vỡ trải nghiệm như “đăng xuất tất cả”, cần nêu chính sách, kênh hỗ trợ và trường hợp khẩn cấp.

### 4.3. Triage bằng dữ liệu đã tối thiểu hóa

Nhật ký điều tra có thể chứa:

```json
{
  "eventType": "REFRESH_REUSE_SIGNAL",
  "incidentId": "INC-DEMO-042",
  "accountRef": "acct-A",
  "sessionRef": "S-A1",
  "tokenFamilyRef": "RF-A1",
  "requestRef": "req-demo-18",
  "observedAt": "2026-12-15T03:00:00Z",
  "riskDecision": "PENDING_TRIAGE",
  "credentialValue": "NOT_COLLECTED"
}
```

Đây là bản ghi **synthetic** với nhãn tham chiếu vô hại. Dữ liệu thật không nên chứa raw access/refresh token, password, OTP, private key, full user agent fingerprints, full IP/location hoặc payload ghi chú nếu không có mục đích bảo mật đã được phê duyệt. Nếu cần correlating token, dùng **random server-side token record ID hoặc keyed digest** với quyền kiểm soát phù hợp; một hash đơn giản không phải phép thay thế bảo mật cho secrets nếu threat model cho phép dò.

### 4.4. Bảo toàn chứng cứ mà không khuếch tán sự cố

Nếu có dấu hiệu một token xuất hiện trong log:

1. **Dừng việc ghi mới** loại dữ liệu nhạy cảm ở nguồn, không copy tiếp token sang ticket.
2. Giới hạn quyền truy cập, retention và xuất bản log/trace bị ảnh hưởng.
3. Lưu metadata về thời gian, bản app, session, request IDs và nơi đã lan truyền theo quy trình điều tra.
4. Revoke credential bị lộ, không đợi tới khi người khác có bằng chứng đã dùng.
5. Đánh giá vendor/CI/cloud storage có bản copy và thực hiện quy trình xóa/notification tương ứng.
6. Giữ bản evidence theo pháp lý/chính sách tổ chức; tránh xóa toàn bộ dấu vết điều tra nếu chưa được phê duyệt.

Không dùng screenshot chứa raw token làm bằng chứng “dễ đọc hơn”. **Bảo vệ evidence** quan trọng ngang việc thay credential, vì công cụ điều tra có thể trở thành điểm rò mới.

### 4.5. Roles, ownership và kênh ra quyết định

| Vai trò | Trách nhiệm |
|---|---|
| Incident commander/security on-call | Điều phối severity, phạm vi, thời điểm containment và hậu kiểm |
| Identity/IdP owner | Revoke token families, password/MFA recovery, account restrictions |
| Backend/API owner | Enforce session/issuer revocation ở endpoints/gateways/services |
| Android owner | Secure storage, auth state, worker cancellation, cache/outbox isolation |
| iOS owner | Keychain/auth actor, background URLSession, local file/Keychain lifecycle |
| KMS/CI/release owner | Private key/API secret/signing credential rotation và build provenance |
| Privacy/legal/compliance owner | Data exposure assessment, notifications/retention theo quy định áp dụng |
| Support/product owner | Thông báo không phishing, account recovery, người dùng offline/mất thiết bị |

Không để đội mobile tự xoay private server signing key khi không có quyền và không hiểu tất cả verifiers; cũng không để đội backend tuyên bố incident closed nếu app vẫn đồng bộ bằng token cũ ở một endpoint phụ. Kế hoạch phải có **đầu mối xác nhận hiệu lực** ở mỗi ranh giới.

### 4.6. Timeline ví dụ và cách đo

```text
T0 = 10:00:00  Suspicious refresh reuse detected.
T0+05s         Risk policy triggers containment for S-A1.
T0+15s         Session S-A1 and refresh family RF-A1 committed REVOKED.
T0+20s         Main API rejects requests for S-A1 in test.
T0+35s         Offline-sync API independently verified REJECT.
T0+50s         Authorized user sees security review on active iPhone.
T0+??          Lost Android D-A1 receives no push (may remain offline).
```

Các mốc là **mục tiêu giả định của bài tập**. Từ thời điểm backend revoke commit tới main API reject: **5 giây**, tới sync API reject: **20 giây**; từ detection tới sync API reject: **35 giây**. Đây không phải cam kết thực tế, và cách tính chỉ hợp lệ khi lấy timestamps có clock/correlation đủ chính xác. Nếu một API vẫn nhận token S-A1, incident chưa thể gọi “đã ngăn mọi request”.

**Điểm quan trọng:** thông báo UI ở `T0+50s` không quyết định thời điểm backend từ chối. Thiết bị offline có thể không nhận push bao giờ, nhưng server vẫn phải từ chối khi nó online trở lại.

## 5. Thu hồi phiên ở backend — điểm kiểm soát thật

### 5.1. Trạng thái phiên tối thiểu

Một mô hình backend có thể gồm:

```text
sessions
  sid (opaque random ID, primary key)
  ownerAccountId
  deviceRegistrationId
  status: ACTIVE | SUSPENDED | REVOKED
  createdAt / authenticatedAt / lastSeenAt
  revokedAt / revokeReasonCode / sessionVersion

refresh_families
  familyId
  sid / ownerAccountId
  currentTokenRecordId
  status: ACTIVE | REVOKED
  lastRotationAt / revokedAt / version

refresh_token_records
  tokenRecordId
  familyId
  tokenVerifierHash (not raw refresh token)
  issuedAt / consumedAt / expiresAt
  replacementTokenRecordId (when rotation succeeds)
```

Các trường chỉ là **schema khái niệm**; backend thực cần thiết kế unique constraints, transactions, secure hashing/pepper/HMAC policy, retention, encryption, audit permissions, replication và recovery. Nếu token verifier hash có thể bị dùng thay token để xác thực, đó cũng là secret và phải được bảo vệ. Không để admin UI hiển thị raw refresh token.

### 5.2. Revoke phiên một cách idempotent và có phạm vi

Lệnh revoke có thể mang:

```json
{
  "incidentId": "INC-DEMO-042",
  "target": {
    "accountRef": "acct-A",
    "sessionRef": "S-A1"
  },
  "reasonCode": "USER_REPORTED_DEVICE_LOSS",
  "requestedBy": "AUTHORIZED_SECURITY_WORKFLOW"
}
```

Đây là **mẫu payload cho luồng nội bộ được xác thực**, không phải endpoint cho bất kỳ client nào gửi tùy ý một `sid`. Máy chủ phải xác thực actor, quyền thu hồi, ownership, CSRF nếu dùng cookies, step-up khi cần và rate limit. Với user self-service, cần chỉ cho revoke sessions thuộc chính họ; với admin, enforce scoped authorization + dual control theo policy.

Revoke nên **idempotent**: gọi hai lần không “mở lại” phiên hoặc trả về credential mới. Cần atomic update session/family cùng revocation event, kiểm failures và khả năng retry nếu event bus downtime.

### 5.3. Pseudocode xử lý revoke ở server

```text
revokeSession(actor, sid, incidentId):
  authenticate + authorize(actor, sid, action=REVOKE)
  BEGIN transaction
    session = SELECT ... FOR UPDATE WHERE sid = ?
    if missing: return generic not-found/authorized-safe outcome
    if already revoked: return idempotent result
    mark session REVOKED with revokedAt, increment version
    mark related refresh families REVOKED
    insert outbox event session-revoked(sid, version, incidentId)
  COMMIT
  asynchronously deliver revocation event to caches/services
  return audit receipt with no token values
```

**Atomic DB commit** không tự bảo đảm mọi API node đã cập nhật. Với broker/outbox retry, có thể gửi event nhiều lần; consumers phải idempotent và dựa trên version/timestamp phù hợp. Nếu policy yêu cầu chặn ngay, **protected API kiểm source-of-truth hoặc cache được cấu hình fail-safe** cho hành động nhạy cảm trong thời gian propagation.

### 5.4. Mọi đường truy cập phải chung quyết định

```mermaid
flowchart LR
  M["Mobile Android/iOS"] --> G["API Gateway/Auth Middleware"]
  G --> S["Session active? Token valid? Owner/scope?"]
  S -->|"Yes"| A["Notes API"]
  S -->|"Yes"| B["Attachment Upload API"]
  S -->|"Yes"| C["Offline Sync API"]
  S -->|"No"| D["401 / typed SESSION_REVOKED"]
  A --> O["Authorized data store"]
  B --> O
  C --> O
```

Nếu Notes API kiểm revoke nhưng Attachment upload URL vẫn dùng long-lived capability không còn ràng buộc phiên, file có thể tiếp tục được tải sau revoke. Các tài nguyên cần inventory:

- REST/GraphQL endpoints, background sync API, upload/download pre-signed URLs.
- WebSocket/session connections, background jobs, job queue subscriptions.
- API gateway caches, CDN/auth proxies, microservices tự validate JWT.
- Refresh/token endpoints tại IdP, account/device session listing/revocation.
- Vendor integrations, push, offline export endpoints, admin tools.
- Đường truy cập file/tệp riêng tư đã cấp cho phiên cũ.

**Revoke session không tự hủy một URL ký sẵn còn hiệu lực** nếu object storage kiểm riêng và URL đã phát; cần chính sách TTL rất ngắn, server-controlled revocation/authorization, giới hạn nội dung và đánh giá khả năng hủy capability.

### 5.5. Kết quả HTTP và UI semantics

| Tình huống | Hành vi server | Client nên làm |
|---|---|---|
| Access token hết hạn có thể refresh | `401` hoặc typed expired theo contract | Thử refresh **một lần qua single-flight** nếu session active |
| Session/family đã revoke | `401` với safe code `SESSION_REVOKED` theo contract | Dừng refresh, vào reauth/security flow |
| Thiếu quyền resource khác | `403` | Không biến thành “session bị trộm” |
| Rate limit/abuse throttle | `429`/Retry-After theo contract | Backoff, không xóa credential vì 429 |
| Backend/IdP tạm lỗi | `503`/transport | Giữ trạng thái unknown/offline, không kết luận revoke |
| Account suspended vì điều tra | Typed restricted state/authorized response | Hướng dẫn verification/support, không lặp login vô hạn |
| Local offline không có response | Chưa biết server decision | Không tự xác nhận phiên còn hợp lệ |

Không dựa duy nhất status 401 để kết luận attack: token hết hạn, thiếu credentials, đồng bộ clock và configuration cũng có thể tạo 401. Client cần **typed server error code** đáng tin + auth state machine. Không gửi reason chi tiết giúp kẻ tấn công enumerate tài khoản; user-facing text có thể khác audit reason nội bộ.

### 5.6. Cache và availability tradeoff

Nếu API gateway cache `isSessionActive(S-A1)=true` trong 60 giây, một lệnh revoke có thể bị chậm thấy ở node đó. Các lựa chọn:

1. Cache invalidation theo event version, có retry và đo propagation.
2. TTL ngắn hơn cho auth-sensitive decisions, đánh đổi latency/DB load.
3. Query authoritative session store cho hành động thay đổi dữ liệu/rủi ro cao.
4. Duy trì denylist/epoch version với replication đủ theo SLO.
5. Định nghĩa fail-open/fail-closed khác nhau theo endpoint, tránh fail-open auth nguy hiểm.
6. Nếu region mất liên lạc với revocation store, có thể tạm chặn thao tác nhạy cảm để bảo toàn quyền truy cập theo policy.

**Không có giải pháp “revoke ngay mọi nơi không tốn chi phí”**. Hãy đặt yêu cầu theo threat model, kiểm chậm nhất giữa gateway/service/cache và đo bằng test integration multi-region khi hệ thống có kiến trúc đó.

## 6. Refresh-token rotation, reuse detection và race khi mất mạng

### 6.1. Vì sao rotation hữu ích?

Nếu một refresh token được giữ nguyên trong nhiều tháng, bản sao bị lộ có thể tiếp tục cấp access tokens khi chưa bị phát hiện. Với **refresh-token rotation**, một token được dùng thành công sẽ bị đánh dấu consumed và server cấp token mới thuộc cùng một family. Khi một token cũ xuất hiện lại, hệ thống có tín hiệu **có thể có hai bên cùng giữ credential**.

Ví dụ synthetic:

```text
At T0:
  active token record = RT-A1-07
  family = RF-A1, session = S-A1

Refresh request R1:
  validates RT-A1-07
  atomically marks it CONSUMED
  issues RT-A1-08 + new access token

Later R2:
  presents RT-A1-07 again
  result = possible reuse signal; investigate/act per policy
```

**Không biến refresh-token rotation thành việc tự động “thu hồi toàn bộ tài khoản” với mọi request kép**. Mobile app có thể gửi cùng lúc từ foreground và worker, hoặc server đã rotate nhưng response chứa RT-A1-08 bị mất trước khi client nhận. Thiết kế cần client **single-flight refresh** và server policy xử lý race/replay theo threat model.

### 6.2. Atomic consume và family revocation

Một triển khai conceptual:

```text
refresh(presentedToken, clientContext):
  tokenRecord = locate by secure verifier
  BEGIN transaction
    lock tokenRecord + family + session
    if family/session REVOKED: reject
    if token expired: reject
    if token previously CONSUMED:
       record suspected reuse with context
       enforce family policy (quarantine/revoke/step-up)
       reject or restricted outcome
    else:
       mark token CONSUMED
       create new verifier record and family current pointer
  COMMIT
  return new access + refresh token through protected channel
```

Không ghi raw token/response vào audit log, không dùng so sánh chuỗi không an toàn cho token verification và không thực thi hai lần consume song song thiếu transaction. **Bản phát hành thực** phải theo chuẩn OAuth/IdP và cơ chế rotation được vendor hỗ trợ; pseudocode không bao gồm toàn bộ replay/CSRF/DPoP proof, secure cookie handling, network idempotency hay cơ chế recovery khi ACK bị mất.

### 6.3. Hai requests hợp lệ cùng refresh

Giả sử Android app có foreground ViewModel và WorkManager:

```text
Foreground F: access token expired -> starts refresh RT-A1-07.
Worker W:    upload job observes same expired access token.
W incorrectly starts another refresh RT-A1-07.

F response succeeds: new RT-A1-08.
W request sees RT-A1-07 consumed.
Server may classify reuse suspicious and revoke RF-A1.
```

**Phòng ngừa:** cả F và W dùng một **session credential manager/single-flight refresh gate** trong phạm vi process phù hợp, hoặc cơ chế serialization durable khi nhiều process. Worker không giữ bản sao refresh token từ lúc enqueue; lấy credential hiện hành qua repository đã được kiểm session generation ngay trước request. Client concurrency correctness quan trọng để giảm false-positive, nhưng **không thay server replay detection**.

### 6.4. Khi ACK chứa refresh token mới bị mất

```text
Client sends RT-A1-07.
Server atomically consumes 07 -> creates 08.
Network drops response before client securely stores 08.
Client still has only 07; retries it.
Server observes old token and cannot assume harmless retry.
```

Đây là **ambiguous outcome**. Một số IdP có cấu hình **reuse interval/grace period** hoặc idempotent retry mechanism được ràng buộc đúng client/request; policy phải đánh giá nguy cơ token replay. Trả lại raw RT-A1-08 cho bất kỳ ai cầm RT-A1-07 trong một khoảng rộng có thể giúp người đánh cắp duy trì quyền. Không tự invent “grace 30 giây” như một giải pháp phổ quát; dùng cơ chế vendor được thiết kế bảo mật, request correlation và bước reauthentication khi không thể xác định.

### 6.5. Quyết định theo risk score không phụ thuộc một IP

Mỗi reuse signal nên được đánh giá theo:

- Token record và family có đúng bị consumed không?
- Cùng session/device registration và cùng request idempotency key không?
- Có dấu vết refresh đang in-flight và response bị mất không?
- Thời gian monotonic/server time, mức lệch clock, network reset, app version?
- Có bằng chứng token bị lộ qua logs/SDK/crash report không?
- Có requests bất thường ngoài refresh (đổi email/MFA/export dữ liệu) không?
- Client có device-bound key proof hợp lệ không nếu flow sử dụng?

IP/ASN/geo chỉ là tín hiệu phụ; carrier NAT, VPN, roaming và privacy relay có thể làm thay đổi. Với nghi ngờ cao, family revoke + step-up có thể phù hợp; với nghi ngờ thấp, có thể tạm chặn hành động rủi ro và thu thêm bằng chứng theo policy.

### 6.6. Revocation scope: một phiên hay tất cả?

| Bằng chứng | Có thể cân nhắc |
|---|---|
| Thiết bị `D-A1` mất, `S-I1` vẫn tin cậy | Revoke `S-A1`/`RF-A1`, giữ `S-I1` sau step-up nếu policy |
| Token `RT-A1-07` lộ rõ trong public log | Revoke family `RF-A1` và các sessions có cùng credential exposure |
| Password và recovery factors cũng nghi bị lộ | Revoke toàn bộ sessions + reset factors/recovery verification |
| Signing private key của issuer bị compromise | Phạm vi toàn issuer/audience/keys, không chỉ `acct-A` |
| Một client-embedded public API key bị copy | Restrict public API abuse, không tự revoke người dùng hợp lệ |

Một “global logout” có thể cần khi compromise diện rộng; nhưng **không xóa dữ liệu offline** của hàng triệu người dùng như phản xạ. Cần per-user/account recovery, change management và khả năng liên lạc rõ.

### 6.7. Recovery sau revoke không tái sử dụng credential cũ

Khi `RF-A1` đã bị revoke, app không tiếp tục retry `RT-A1-07` và cũng không nhận `RT-A1-08` từ một response cũ để “mở lại” phiên. Client yêu cầu **interactive login/step-up** qua luồng IdP hợp lệ, sau đó server tạo session/family mới. Mọi kết quả async thuộc generation cũ phải bị bỏ qua; local drafts/outbox chỉ được reconcile sau khi owner đã được xác minh lại.

### 6.8. Tách lỗi mạng khỏi tín hiệu bị lạm dụng

| Result | Ý nghĩa | Hành động client |
|---|---|---|
| DNS failure | Chưa có response từ auth server | Giữ credential state UNKNOWN/OFFLINE, retry có kiểm soát |
| HTTP 503 của token endpoint | Server tạm lỗi; outcome của POST có thể cần IdP recovery policy | Không tự kết luận bị revoke |
| `invalid_grant` từ IdP | Token grant không hợp lệ; lý do có thể gồm hết hạn/revoke/reuse | Dừng refresh loop, theo flow IdP, không giả security incident cụ thể |
| Typed `SESSION_REVOKED` server code | Backend đã có state revoke đáng tin | Dừng request, vào reauth/security UI |
| HTTP 403 từ resource A khi B login | Ownership/authorization denial | Không coi là token rotation failure |
| Timeout sau refresh POST | Outcome chưa rõ | Áp retry policy của IdP, không tạo token race/infinite loop |

Với OAuth, error semantics chính xác phụ thuộc grant type và nhà cung cấp; không phải IdP nào cũng trả literal `SESSION_REVOKED`. App cần **adapter ánh xạ kết quả đã được xác minh** thành domain outcome, không parse arbitrary string thành quyết định khóa tài khoản.

## 7. Xử lý access token đã bị lộ hoặc session bị chiếm dụng

### 7.1. Bảo vệ mọi mutations, không chỉ GET

Khi phát hiện token `AT-A1-01` có thể bị lộ, backend phải xét:

- Đọc ghi chú riêng tư và tải ảnh (data disclosure).
- Tạo/sửa/xóa ghi chú, đồng bộ outbox (data integrity).
- Đổi mật khẩu/email/MFA hoặc xóa tài khoản (account takeover).
- Tạo upload capability/pre-signed URLs và jobs chạy lâu (indirect access).
- Tạo thêm refresh sessions nếu một endpoint cấp quyền tương đương.
- WebSocket subscription đã mở trước thời điểm revoke.

**Authorization** phải diễn ra tại thao tác nhạy cảm, gồm kiểm account/record ownership và revoke state. Một request đã được phép và commit **trước** revoke có thể cần incident reconciliation/audit riêng; không thể “un-send” dữ liệu đã trả cho kẻ tấn công.

### 7.2. Request in-flight khi revoke xảy ra

Đường đua:

```text
T1: API receives POST /notes with S-A1.
T2: auth middleware verifies session ACTIVE.
T3: incident workflow revokes S-A1.
T4: business transaction commits note.
```

Nếu security policy chỉ kiểm revoke tại T2, một operation bắt đầu trước revoke có thể commit **sau** revoke. Đối với hành động rủi ro cao, nên kiểm lại session/authorization tại transaction/commit boundary hoặc có **fence/session-version** bảo đảm không có mutation không mong muốn sau revocation checkpoint, tùy hệ thống và consistency model. Tuy nhiên việc kiểm chỉ “tại cuối” cũng không thể đảo ngược side effects đã thực hiện bên ngoài transaction. Thiết kế phải xem xét external payments, uploads và queued jobs.

### 7.3. Fencing theo session version

```text
Request captures:
  owner=acct-A, sid=S-A1, sessionVersion=17

At operation commit:
  read authoritative session:
  status must be ACTIVE and version must equal 17

Incident at T3:
  session status=REVOKED, version=18

Late T4 attempt:
  fence condition fails; do not commit protected mutation
```

**Không** cho request tự cung cấp trusted version; version lấy từ server-verified session/claims và so với authoritative DB state. Với các services chạy transaction tách biệt, cần atomicity/ordering hoặc compensating action phù hợp. Một check ở cache replica trễ có thể chấp nhận sai; test thật phải đo điểm commit và propagation.

### 7.4. WebSocket/stream và background capability

Ngay cả khi mọi HTTP request mới bị chặn, một WebSocket connection cũ có thể tiếp tục nhận events. Khi revoke:

1. Đánh dấu session không còn active trong authoritative store.
2. Thông báo/đóng connections theo `sid` hoặc check tại mỗi sensitive event.
3. Hủy/subscription filter dữ liệu riêng tư và pending server jobs.
4. Thu hồi hoặc giới hạn các temporary upload/download capabilities khi có thể.
5. Kiểm retry reconnect sẽ bị từ chối bằng token đã revoke.

Không coi “HTTP gateway 401” là bằng chứng toàn bộ realtime/data channel đã ngừng. Với mobile background delivery, event có thể đến khi app offline; backend vẫn phải enforce.

### 7.5. Khóa account có điều kiện và kênh khôi phục

Khóa **một phiên** thường ít phá vỡ hơn khóa **cả tài khoản**. Với bằng chứng account takeover mạnh (password/MFA recovery bị thay), có thể cần lock thao tác nhạy cảm, buộc step-up qua kênh an toàn, vô hiệu hóa recovery factors bị ảnh hưởng hoặc tạm bảo vệ tài khoản. Nhưng người dùng thật phải có **đường tự xác minh/hỗ trợ**; không bắt gửi raw password/OTP cho nhân viên support. Thông báo phải rõ thay vì “Ứng dụng lỗi, thử lại” vô hạn.

## 8. Khi khóa ký JWT phía server bị lộ: playbook riêng

### 8.1. Mức độ khác biệt so với một refresh token

Với một refresh token của `S-A1`, blast radius thường giới hạn theo session/family và quyền của owner. Nếu **private signing key** của issuer bị lộ và verifiers tiếp tục tin khóa đó, người cầm khóa có thể tạo token trông hợp lệ cho nhiều `sub`/`aud` nếu validations, session binding hoặc issuance controls không đủ. Đây là vấn đề **issuer-wide trust**, không sửa được bằng việc yêu cầu riêng Android `D-A1` logout.

Các yếu tố cần kiểm ngay:

- Khóa nào bị lộ: `kid`, algorithm, issuer, key version và KMS/HSM identity?
- Có evidence private key hay chỉ là **public JWKS**?
- Phạm vi ứng dụng/API/audience dùng khóa đó?
- Các verifiers cache JWKS bao lâu, có chấp nhận unknown `kid` không?
- Có thể rotate/revoke key trong IdP/KMS nào, liên hệ ai?
- Token ký bằng key cũ có thể tồn tại bao lâu, có impersonation risk không?
- Có thể loại bỏ key cũ mà không khiến dịch vụ thiết yếu bị mất truy cập, và khi nào cần ưu tiên security hơn availability?

### 8.2. Rotation **bình thường** và **khẩn cấp** khác nhau

**Rotation bình thường**, khi khóa cũ chưa bị compromise:

```text
1. Generate new private key in approved KMS/HSM.
2. Publish new public JWK (kid=new) before signing with it.
3. Verify all services can fetch/cache new trusted key.
4. Switch issuer to sign new tokens with kid=new.
5. Continue verifying old tokens for max token lifetime
   plus defensible clock skew/cache window under policy.
6. Remove old public key after old tokens safely expire.
7. Record KMS audit and verifier rollouts.
```

**Rotation khẩn cấp khi private key cũ đã lộ**:

```text
1. Declare signing-key compromise and assign incident owner.
2. Stop issuing tokens with compromised private key.
3. Generate/activate trusted replacement key and restrict KMS access.
4. Remove/reject compromised key at verifiers as quickly as
   required by containment policy, even if some real users
   must reauthenticate.
5. Invalidate affected tokens/sessions where needed.
6. Audit and control JWKS/cache propagation for every API.
7. Assess signing/publish permissions, rotate relevant CI/KMS secrets.
8. Verify forged/old-key tokens are rejected, new trusted tokens work.
```

**Không chờ hết hạn token cũ một cách máy móc** nếu private signing key bị lộ và threat model cho phép giả token. Trong khẩn cấp, giữ public key cũ trong JWKS để “người dùng không phải đăng nhập lại” có thể tiếp tục cho phép kẻ tấn công dùng khóa đã bị compromise. Mức availability tradeoff phải được quyết định tại incident command với dữ liệu về user impact.

### 8.3. Chính sách JWKS verifier

Verifier bảo mật nên:

1. Ràng buộc issuer, audience, token type, signature algorithm allowlist.
2. Dùng `kid` như lookup trong **tập khóa đã tin cậy**, không xem `kid` là chứng chỉ an toàn tự thân.
3. Không lấy URL khóa tùy ý từ token header `jku`/`x5u` mà không có trust policy chặt chẽ.
4. Không chấp nhận `alg=none` hay symmetric/asymmetric key confusion.
5. Kiểm `exp`, `nbf`, acceptable clock skew và session/owner authorization.
6. Có cơ chế cache JWKS và invalidation khẩn cấp theo policy, không fallback sang key đã bị revoke khi fetch thất bại.
7. Test nhiều services/regions/instances, không chỉ một API gateway.

Đây là **yêu cầu phòng thủ**, không phải hướng dẫn tạo token giả. Mọi thay đổi validation nên được kiểm với test tokens từ issuer synthetic/trusted test key riêng, không dùng private production key trong test code.

### 8.4. Race giữa publish và consume khóa mới

Nếu issuer bắt đầu ký bằng `kid=K2` **trước khi** verifier biết public JWK K2, người dùng hợp lệ có thể nhận 401 hàng loạt. Với rotation bình thường, publish trước rồi sign. Với emergency, có thể phải chấp nhận gián đoạn có kiểm soát để ngăn key compromised, nhưng cần:

- Verify key distribution/caches và bản release của từng verifier.
- Theo dõi tỷ lệ `unknown-kid` và signature failures không chứa raw tokens.
- Có rollback về **khóa mới an toàn khác** hoặc sửa phân phối, không tự dùng lại khóa đã compromise.
- Không đưa private signing key vào mobile app, build script hoặc issue tracker.

### 8.5. Nếu mất KMS/HSM hoặc compromise IdP

Một key leak có thể là triệu chứng của quyền truy cập KMS/CI bị lộ. Việc xoay key không đủ nếu actor độc hại **vẫn có quyền tạo khóa mới hoặc thay JWKS/issuer configuration**. Cần:

1. Khoanh vùng IAM identities, audit key-use và admin changes.
2. Revoke compromised access/certificates/tokens có quyền ký hoặc sửa issuer.
3. Bảo vệ KMS/HSM policy, dual control và audit trails.
4. Xem lại build/release provenance và ứng dụng đã phân phối.
5. Re-establish trust anchor với cơ chế độc lập và verify verifiers.
6. Giám sát các key/token mới phát hành bất thường sau khi rotate.

**Không kết luận “incident closed” chỉ vì JWKS đã có một dòng key mới.**

## 9. Các khóa/secret khác: không áp playbook JWT một cách máy móc

### 9.1. Client-embedded API key

Một API key nằm trong APK/IPA có thể được trích xuất qua phân tích app; **không được thiết kế như bí mật dùng để authorize người dùng hoặc tài nguyên riêng tư**. Nếu key này bị “lộ”:

- Xem key có intended-public không, và bị lạm dụng request/quota/billing không.
- Restrict key theo API, endpoint, application ID/signing certificate/bundle identity hoặc platform mechanisms khi provider hỗ trợ; hiểu hạn chế spoofing.
- Với resource cá nhân, dùng backend-issued user session authorization và server-side checks.
- Nếu key bị dùng sai/đổi quota, rotate theo vendor policy và phát hành bản app mới khi cần.
- Giữ khả năng tương thích với clients chưa update nếu threat model cho phép; nếu key đang bị abuse nghiêm trọng, có thể phải revoke ngay và xử lý UX.

**Không mã hóa/obfuscate một key nhúng app rồi tuyên bố nó trở thành server secret.** Obfuscation có thể tăng chi phí trích xuất, không biến client thành nơi lưu bí mật đáng tin cậy.

### 9.2. Backend vendor secret

Một secret dùng trên server để gửi telemetry/đọc dữ liệu vendor cần:

1. Xác định scope, environment, service owner, nơi secret được mount/inject.
2. Revoke/rotate tại vendor console hoặc API theo quyền đã được xác minh.
3. Cập nhật backend secret manager/config, không commit giá trị mới vào Git.
4. Nếu vendor hỗ trợ dual credentials và chưa có compromise, chuẩn bị chuyển đổi không downtime; nếu đã bị lộ thì ưu tiên revoke nhanh.
5. Verify old secret bị từ chối, new secret hoạt động đúng scope, audit affected requests.
6. Xem lại logs, backup, CI artifacts và vendor subcontractor exposure.

Không gửi secret mới qua chat nội bộ dưới dạng plain text; dùng secret manager/rotations được audit.

### 9.3. Android app signing key và Play App Signing

Khóa ký ứng dụng Android liên quan **tính toàn vẹn phát hành**, không phải token của một phiên. Trong hệ sinh thái Google Play, cần phân biệt **app signing key do Play quản lý** và **upload key** nếu sử dụng Play App Signing. Khi nghi lộ:

- Xác định key nào thật sự bị lộ (upload, signing, debug, CI test).
- Hạn chế quyền publish/account, thu hồi credential bị lộ, audit releases gần đây.
- Theo quy trình hiện hành của Google Play cho **upload key reset hoặc app signing key upgrade** khi áp dụng; không tự thay keystore và giả mọi thiết bị chấp nhận update.
- Kiểm APK/AAB signing identity, update compatibility và store rollout.
- Đánh giá rủi ro ký app giả ngoài store nếu attacker có signing material.

Không nhầm việc “upload key reset” với xoay private JWT signing key của backend; hai hệ thống trust khác nhau và cơ chế hỗ trợ tùy store.

### 9.4. iOS signing certificate, provisioning và App Store Connect

Nếu nghi lộ Apple distribution certificate/private key hoặc API key dùng cho App Store Connect:

- Xác định loại credential và quyền mà nó cấp.
- Revoke/rotate thông qua Apple Developer/App Store Connect theo policy phù hợp.
- Kiểm entitlement/provisioning profile, CI build signing identity và publication access.
- Audit uploads/releases và yêu cầu xác minh độc lập các artifact có nguy cơ.
- Cấp lại quyền tối thiểu, kiểm developer accounts và MFA.

Không xem việc cấp lại certificate là cách thu hồi access token của người dùng iOS. Client login sessions vẫn phải được revoke tại backend/IdP.

### 9.5. Device-bound key, Android Keystore và iOS Keychain

Một device private key có thể được tạo non-exportable trong Android Keystore/StrongBox hoặc iOS Secure Enclave/Keychain phù hợp hardware/OS. Việc key được bảo vệ phần cứng **giảm khả năng xuất raw key**, không tự bảo vệ khỏi mọi thao tác của attacker có quyền điều khiển app/device; có thể xảy ra unauthorized signing trên thiết bị compromised. Khi nghi key bị dùng sai:

- Backend revoke device registration/binding tương ứng.
- Hủy khả năng tạo session bằng proof cũ.
- Require trusted re-enrollment và fresh key pair theo policy.
- Xóa/đánh dấu key cũ local khi có quyền truy cập thiết bị, nhưng đừng dựa vào thao tác này để revoke.
- Xác minh attestation/challenge hợp lệ nếu dùng, không dùng device identifiers dễ spoof như bảo chứng.

### 9.6. Push messaging credentials

Push notification có thể báo sự kiện bảo mật nhưng **không phải kênh duy nhất để thực thi revoke**. Nếu credentials dùng để gửi APNs/FCM bị lộ, cần rotate qua provider, scope và audit send permissions. Device push token là routing identifier, **không là bằng chứng người dùng đã đăng nhập**; server không chấp nhận một push token như bearer credential để truy cập ghi chú. Khi user báo mất máy, app có thể không nhận notification, nên backend vẫn phải chặn session.

### 9.7. Secrets trong SDK/analytics/crash logs

Nếu một SDK đã gửi token tới vendor:

- Revoke affected credentials, đánh giá phạm vi theo app version/sdk configuration.
- Dừng ghi/sending credentials ở nguồn; không chỉ xóa event trên client.
- Contact vendor theo security/privacy incident process để xác định retention, access, deletion.
- Kiểm retry/offline SDK queues có còn token cũ không.
- Cập nhật app SDK config/allowlist và review các fields trên tất cả flows.
- Theo dõi abnormal authorization attempts sau containment.

Trong báo cáo, không trích dẫn token; dùng `credentialRef`/incident IDs an toàn, redacted sample và nguồn evidence được kiểm quyền.

## 10. Thiết kế state machine xác thực trong ứng dụng di động

### 10.1. Cần trạng thái riêng cho “đã revoke”

```mermaid
stateDiagram-v2
  [*] --> SignedOut
  SignedOut --> Active: Login validated by IdP/backend
  Active --> Refreshing: Access token expired
  Refreshing --> Active: Valid refresh response
  Refreshing --> UnknownNetwork: DNS/timeout/503
  UnknownNetwork --> Refreshing: Retry per policy
  Active --> Suspended: Trusted risk restriction
  Refreshing --> ReauthRequired: Confirmed revocation
  Active --> ReauthRequired: Confirmed revocation
  Suspended --> ReauthRequired: Revoke confirmed
  Suspended --> Active: Authorized review clears risk
  ReauthRequired --> Active: New authenticated session
  ReauthRequired --> SignedOut: User exits / account removal
  Active --> SignedOut: Explicit logout
```

**Không chỉ có** `isLoggedIn: Boolean`. Khi API 503, client không biết session revoked hay không; trạng thái **UNKNOWN_NETWORK** khác **REAUTH_REQUIRED**. Nếu client tự set `SignedOut` khi offline, người dùng có thể mất lối xem bản nháp đã lưu; nếu cứ giữ `Active` sau typed revoke, nền có thể tiếp tục gửi bằng token cũ. Một trạng thái “locally unlocked” bằng biometrics cũng **khác** backend session active.

### 10.2. Các bất biến bất kể framework

| Mã | Bất biến | Lý do |
|---|---|---|
| INV-01 | Không có authenticated network request mới sau khi **locally confirmed revoke** | Ngăn app gửi old credential ngoài ý muốn |
| INV-02 | Backend từ chối credential revoked kể cả client bỏ qua UI | Ranh giới quyền thực |
| INV-03 | Callback A không thể mutate phiên B | Không trộn account/token/UI |
| INV-04 | Response cũ không thể phục hồi session/family revoked | Chặn stale async và refresh races |
| INV-05 | Outbox owner A không được upload bằng token B | Bảo vệ dữ liệu và authorization |
| INV-06 | Dữ liệu offline không bị mất do lỗi mạng không xác định | Bảo toàn thao tác người dùng |
| INV-07 | Sau server revoke, retry refresh cũ không cấp token mới | Chặn cấp lại quyền |
| INV-08 | Reauth mới tạo generation mới, owner/session rõ | Phục hồi có kiểm chứng |
| INV-09 | Security event UI không nhận trực tiếp lời khẳng định từ push chưa xác minh | Chống spoofed trigger |
| INV-10 | Audit không chứa raw credential/private user data | Điều tra không tạo rò thứ cấp |

Tối ưu UI và hiệu năng không được phá các bất biến này. Ví dụ cache `isAuthenticated` trong ViewModel để giảm database reads có thể khiến một job nền dùng session đã revoke nếu không có shared credential manager/fencing.

### 10.3. Khi nhận push “có sự cố”

Một push notification có thể đến từ một kênh bị delay, bị mất hoặc có payload bị spoof tùy nền tảng; vì vậy:

1. Push chỉ báo **nên đồng bộ lại trạng thái bảo mật**, không mang raw token/new password.
2. App gọi endpoint server đã xác thực để xác nhận phiên/incident nếu session vẫn có thể xác thực an toàn.
3. Nếu endpoint trả typed revoke, chuyển local state sang reauth.
4. Nếu offline, app không tự khẳng định server đã revoke hoặc hết nguy cơ; hiển thị trạng thái chưa xác minh phù hợp policy và hạn chế thao tác nhạy cảm nếu risk signal đủ mạnh và đáng tin.
5. Nếu logout đã xảy ra hoặc B đã login, event mang tham chiếu A phải **không** thay B state.

Một push có thể dùng để thông báo “Tài khoản cần kiểm tra bảo mật”, nhưng **không nhúng link có token** hoặc yêu cầu nhập OTP vào URL ngoài app. Kênh chính nên là security center trong ứng dụng hoặc domain chính thức.

## 11. Android: Kotlin, Keystore, WorkManager và vòng đời

### 11.1. Ranh giới client an toàn trên Android

Một thiết kế native có thể có:

```text
Compose / Activity navigation
    -> SessionViewModel (displays state)
    -> SessionCoordinator (process owner/session generation)
    -> SecureCredentialStore (Android Keystore-backed mechanism)
    -> AuthRepository / IdP SDK
    -> Retrofit/OkHttp authorized requests
    -> Room + outbox (partitioned by account)
    -> WorkManager sync worker (gets live credentials)
```

**Không** để từng Screen/WorkManager Worker lưu bản sao refresh token dài hạn. Việc nhiều nơi tự refresh tạo race reuse và nguy cơ leak khi logging. Thay vào đó, tất cả đi qua một credential manager có **single-flight refresh, server revocation semantics và version fence**. Nếu app chạy nhiều processes, một Mutex trong một process không serialize processes khác; cần thiết kế coordinator/DB lease/IdP SDK cơ chế thích hợp.

### 11.2. Mô hình SessionStamp và StateFlow

```kotlin
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

data class SessionStamp(
    val owner: String,
    val sessionId: String,
    val generation: Long
)

sealed interface LocalAuthState {
    data object SignedOut : LocalAuthState
    data class Active(val stamp: SessionStamp) : LocalAuthState
    data class ReauthRequired(
        val oldStamp: SessionStamp,
        val reason: String
    ) : LocalAuthState
}

class SessionCoordinator {
    private val mutex = Mutex()
    private var sequence: Long = 0L
    private val mutableState =
        MutableStateFlow<LocalAuthState>(LocalAuthState.SignedOut)

    val state: StateFlow<LocalAuthState> = mutableState

    suspend fun signedIn(owner: String, sessionId: String): SessionStamp =
        mutex.withLock {
            sequence += 1L
            val stamp = SessionStamp(owner, sessionId, sequence)
            mutableState.value = LocalAuthState.Active(stamp)
            stamp
        }

    suspend fun confirmedRevoke(
        expected: SessionStamp,
        reason: String
    ): Boolean = mutex.withLock {
        val state = mutableState.value
        if (state !is LocalAuthState.Active ||
            state.stamp != expected) {
            false // Late callback for an older session: ignore.
        } else {
            sequence += 1L
            mutableState.value = LocalAuthState.ReauthRequired(
                oldStamp = expected, reason = reason
            )
            true
        }
    }

    suspend fun isCurrent(expected: SessionStamp): Boolean =
        mutex.withLock {
            val state = mutableState.value
            state is LocalAuthState.Active && state.stamp == expected
        }
}
```

Đoạn code minh họa state machine một process; để build phải có dependencies tương ứng, cùng wiring thực tế. Không có secure storage, IdP, logout flow, retry hay durable generation database trong snippet. **Điểm đúng cần học:** phản ứng revoke chỉ áp lên **đúng SessionStamp**; một response của A đến sau khi B login không làm B logout hoặc ghi đè UI.

**Cẩn thận:** `isCurrent()` rồi mới commit Room là TOCTOU nếu session đổi giữa check và commit. Trong thiết kế production, owner/generation phải được xác minh ở **cùng transaction/fence** với commit, hoặc có serialize/transaction mechanism thỏa bất biến. Client check chỉ giảm race UI; backend vẫn quyết định authorization.

### 11.3. Chuyển sang ReauthRequired phải ưu tiên chặn request

Quy trình an toàn:

```text
Authenticated API returns verified SESSION_REVOKED for stamp A.
   1. Session coordinator marks stamp A as ReauthRequired.
   2. New calls for A are blocked.
   3. Cancel/deprioritize A's in-flight GET/refresh/background tasks.
   4. Clear credentials only for A; avoid deleting B's new tokens.
   5. Quarantine A outbox and private cache under policy.
   6. Expose reauth/security state to Compose UI.
   7. Interactive login creates a new session/generation.
```

Nếu token clear operation có thể mất vài mili giây hoặc throw, **chặn request trước**, rồi cleanup có retry/audit phù hợp. Không hiển thị “Phiên an toàn trở lại” nếu chỉ xóa local token thành công mà chưa được IdP cấp phiên mới. Cleanup failure là sự kiện cần xử lý nhưng không mở khóa request cũ.

### 11.4. Secure credential store và Android Keystore

Android Keystore cho phép tạo/lưu key material qua Android APIs/hardware-backed security khi hỗ trợ, nhưng **không có API Keystore chung nào tự bảo vệ raw OAuth refresh token**. App thường mã hóa token trước khi lưu vào private app storage bằng key được bảo vệ và chọn thư viện/cấu hình hiện hành được duy trì; hoặc dùng IdP SDK có credential persistence đáng tin. Các lưu ý:

- Không lưu refresh token trong plain SharedPreferences, Logcat, crash breadcrumbs hay notification extras.
- Không đặt Android Keystore key alias dùng chung giữa A/B nếu policy yêu cầu cô lập.
- Khi xóa token, scope rõ session/account và kiểm races với callback mới.
- Auto Backup/restore có thể làm sai trạng thái encrypted store/Keystore nếu không có backup policy phù hợp.
- Biometrics/user authentication bảo vệ **quyền truy cập local**, không là bằng chứng backend session còn active.
- User-unlocked/device reboot/background restrictions ảnh hưởng khả năng worker đọc credential.
- Khi Keystore key bị invalidated hoặc thiết bị restore, thiết kế recovery/reauth thay vì silent fallback plain storage.

Nếu dùng API của thư viện từng bị deprecated hoặc thay đổi theo AndroidX/security ecosystem, cần kiểm tài liệu SDK/version và threat model, không copy cách lưu token cũ mà không review.

### 11.5. WorkManager và outbox bị ngắt giữa chừng

Ví dụ `NOTE-042/op-042` đã được lưu offline trước revoke:

```text
Local Room:
  owner=acct-A
  operationId=op-042
  status=PENDING
  payload stored under owner-specific encryption policy

Worker wakes after network returns:
  gets active SessionStamp from credential manager
  if S-A1 revoked -> do not send op-042
  keep operation pending/quarantined under acct-A
  request user reauthenticate as acct-A
  reconcile operation after fresh authorized session
```

**Không đổi owner của outbox row sang B** khi B login. Không xóa pending drafts chỉ vì request 401: cần biết user sở hữu dữ liệu gì, offline retention, privacy/lost device policy và encryption keys còn truy cập được không. Một policy bảo mật có thể yêu cầu xóa dữ liệu private trên thiết bị bị báo mất; khi đó cần thiết kế backup/durable sync/consent phù hợp trước, không hứa giữ mọi draft trong mọi tình huống.

### 11.6. Worker snippet: chặn credential cũ trước upload

```kotlin
// Pseudocode-oriented WorkManager flow.
override suspend fun doWork(): Result {
    val op = outbox.pendingOperation(operationId)
        ?: return Result.success()

    val active = sessionRepository.activeStampOrNull()
        ?: return Result.success() // Outbox remains PENDING for reauth.

    if (active.owner != op.owner) {
        return Result.success() // Never upload A as B.
    }

    return try {
        val receipt = api.upload(
            owner = op.owner,
            operationId = op.id,
            credential = sessionRepository.credentialFor(active)
        )
        outbox.commitReceiptIfSessionStillValid(
            op = op, stamp = active, receipt = receipt
        )
        Result.success()
    } catch (e: ConfirmedSessionRevoked) {
        sessionRepository.revokeLocalIfCurrent(active)
        Result.success() // Durable op stays PENDING, not dropped.
    } catch (e: TemporaryNetworkFailure) {
        Result.retry()
    }
}
```

Đây là **pseudocode**: không định nghĩa Worker superclass, app DI, exception classes, API và DB store; không copy như production code. `Result.success()` trong ví dụ nghĩa **Worker attempt hoàn tất**, **không nghĩa outbox operation đã SYNCED**. Phải có cơ chế **tạo work mới sau reauth** và reconciliation pending entries. Nếu WorkManager retry tự động khi revoked, app có thể tạo vòng lặp 401 làm hao pin và làm trầm trọng security event. Khi server ACK đã commit nhưng response mất, xử lý idempotency/reconciliation riêng; **không xóa dữ liệu local khi outcome chưa rõ**.

### 11.7. Compose UI cho phiên cần xác minh lại

Giao diện nên:

- Nêu trạng thái có thể hiểu: “Phiên đăng nhập trên thiết bị này đã bị thu hồi. Hãy đăng nhập lại để đồng bộ.”
- Cho người dùng xem hoặc xuất bản nháp local **chỉ khi policy xác thực local cho phép**, tránh lộ dữ liệu sau khi máy bị mất.
- Phân biệt “Đã lưu trên thiết bị” với “Đã đồng bộ thành công”.
- Không tự động mở liên tiếp dialog mỗi recomposition khi state không đổi.
- Không hiện raw token, IP cụ thể, security incident internal ID hoặc số tài khoản của người khác.
- Cho tùy chọn mở phần bảo mật tài khoản từ deep link nội bộ được xác minh, không yêu cầu nhập OTP vào một URL không tin cậy.
- Hỗ trợ TalkBack, phóng to chữ, bàn phím/switch access, màn hình nhỏ và offline message.

### 11.8. Android khi mất thiết bị

Khi người dùng báo mất `D-A1` qua iPhone hoặc web security center, backend revoke `S-A1` ngay. **Không chờ Android D-A1 nhận FCM**. Nếu thiết bị sau đó online, mọi API phải từ chối old credential, app hiển thị reauth khi nhận kết quả; bản nháp local/ảnh đã cache có thể vẫn tồn tại trên thiết bị mất. Do đó, **mã hóa thiết bị, application data protection, local lock, hạn chế cache, remote device management/wipe khi có** là biện pháp giảm thiểu được thiết kế **trước sự cố**, không phải phép xóa từ xa luôn thành công.

## 12. iOS: Swift Concurrency, Keychain và background URLSession

### 12.1. Các owner điển hình

```text
SwiftUI/UIKit screen
   -> @MainActor AuthenticationViewModel
   -> SessionGate actor (owner, sid, generation)
   -> KeychainCredentialStore
   -> URLSession / approved IdP SDK
   -> Core Data / SwiftData / SQLite offline outbox
   -> background URLSession or BGTaskScheduler when appropriate
```

Một SwiftUI View không nên sở hữu secret và tự tạo `URLSession` refresh task trong mỗi `.task`/`.onAppear`. Cấu trúc tách biệt giúp kiểm rằng request A không thể tiếp tục sau khi B đã login. Nếu app dùng một IdP SDK cụ thể, cần dùng API revoke/token reset tương ứng được vendor hỗ trợ, tránh can thiệp private credential state của thư viện sai cách.

### 12.2. Swift actor đại diện generation phiên

```swift
import Foundation

struct LoginStamp: Equatable, Sendable {
    let owner: String
    let sessionID: String
    let generation: UInt64
}

enum LocalLoginState: Equatable, Sendable {
    case signedOut
    case active(LoginStamp)
    case reauthenticationRequired(LoginStamp)
}

actor SessionGate {
    private var generation: UInt64 = 0
    private var state: LocalLoginState = .signedOut

    func establish(owner: String, sid: String) -> LoginStamp {
        generation &+= 1
        let stamp = LoginStamp(
            owner: owner,
            sessionID: sid,
            generation: generation
        )
        state = .active(stamp)
        return stamp
    }

    func confirmedRevocation(for stamp: LoginStamp) -> Bool {
        guard case .active(let current) = state,
              current == stamp else { return false }
        generation &+= 1
        state = .reauthenticationRequired(stamp)
        return true
    }

    func isActive(_ stamp: LoginStamp) -> Bool {
        guard case .active(let current) = state else {
            return false
        }
        return current == stamp
    }

    func currentState() -> LocalLoginState { state }
}
```

Đây là **mô hình minh họa**. Trong production:

- Actor isolation bảo vệ data race đối với `state`, nhưng các methods có `await` ở tầng network/DB **có thể reenter**, nên kiểm `stamp` sau `await` và tại commit.
- `&+=` minh họa counter; production có thể dùng random generation/epoch được lưu bền và quản overflow/wrap policy, không dùng thế hệ chỉ in-memory làm backend revoke source-of-truth.
- `confirmedRevocation` chỉ gọi sau tín hiệu từ **server/IdP đã xác minh**, không theo arbitrary push payload.
- Các APIs của repo/outbox phải mang owner và generation; không chỉ bảo vệ View.
- Khi app bị kill/reinstall, local generation reset có thể xảy ra; server session identity và persisted owner scope vẫn phải bảo vệ.

### 12.3. Mô hình request–response không nhận late A

```swift
// Sketch: illustrates fencing across an async network boundary.
func loadPrivateNotes(
    for stamp: LoginStamp,
    gate: SessionGate,
    api: NotesAPI,
    store: NotesStore
) async throws {
    guard await gate.isActive(stamp) else { return }

    let notes = try await api.fetchNotes(for: stamp)

    guard !Task.isCancelled,
          await gate.isActive(stamp) else {
        return
    }

    try await store.commitIfAuthorized(
        notes,
        owner: stamp.owner,
        sessionID: stamp.sessionID,
        generation: stamp.generation
    )
}
```

`NotesAPI`, `NotesStore` và `commitIfAuthorized` là các interfaces **chưa định nghĩa** trong bài. `commitIfAuthorized` **phải kiểm cùng owner/session fence tại transaction/serialized store boundary**, không chỉ tin vào `gate.isActive()` trước `await`, bởi actor state có thể đổi trong thời gian store commit. Không upload code này như một SDK auth tự hoàn chỉnh. Nếu API trả dữ liệu A rồi B login, không ghi cache/UI B từ response A dù A response là HTTP 200.

### 12.4. Keychain không phải backend revoke

Keychain bảo vệ credential cục bộ dưới OS access controls, nhưng:

- Một refresh token đã bị sao chép trước khi xóa Keychain vẫn có thể dùng ở nơi khác nếu backend không revoke.
- `kSecAttrAccessible` và `ThisDeviceOnly`/biometric access controls phải được chọn theo recovery, background requirements và threat model.
- Keychain items có thể tồn tại qua một số tình huống cài/gỡ/reinstall theo platform behavior; **đừng giả uninstall chắc chắn xóa secrets** trong mọi deployment.
- Access groups/extensions có thể chia sẻ items; khi xoá cần đúng account/service/access group.
- iOS Data Protection/file encryption class cho offline draft không đồng nghĩa với Keychain item accessibility.
- Có thể cần access token trong memory trong phiên; tránh ghi vào `UserDefaults`, URL logs, screenshots và crash attachments.

### 12.5. Ví dụ xóa đúng một item Keychain

```swift
import Foundation
import Security

func deleteRefreshCredential(
    service: String,
    account: String
) throws {
    let query: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: service,
        kSecAttrAccount as String: account
    ]
    let status = SecItemDelete(query as CFDictionary)
    guard status == errSecSuccess ||
          status == errSecItemNotFound else {
        throw NSError(
            domain: NSOSStatusErrorDomain,
            code: Int(status)
        )
    }
}
```

Ví dụ giả định một credential được lưu dưới `kSecClassGenericPassword` và được định danh bằng `service/account`. App thật có thể dùng access groups, generic attributes, Keychain wrapper hoặc IdP SDK khác; **phải dùng đúng keychain query** tương ứng. Nếu có hai tài khoản, việc xóa item A không được dùng truy vấn rộng xóa cả B. Khi credential cleanup fail, local auth gate vẫn phải giữ `reauthenticationRequired` và không cho request mới dùng token cũ.

### 12.6. Background URLSession/BGTaskScheduler và revoke

Trên iOS, background URLSession có thể do OS quản lý và hoàn tất khi app không ở foreground; cancel foreground Swift Task không nhất thiết đã dừng một transfer đã được giao cho background session. Khi revoke:

1. Inventory tasks được gắn `owner`, `sid`, `operationId` và generation trong app store.
2. Với upload không còn hợp lệ, yêu cầu cancel task/mark outbox quarantined theo API và lifecycle thật.
3. Khi completion callback đến, đối chiếu owner/session generation; không commit receipt A vào B.
4. Server phải chặn session đã revoke khi HTTP request đến, bất kể client đã cancel thành công chưa.
5. Nếu task đã upload/commit trước revoke nhưng ACK tới muộn, reconcile bằng idempotency/authorization, không upload duplicate bằng user B.
6. Khi user reauth là A, chỉ resume/recreate tasks theo owner và data-retention policy.

`BGTaskScheduler` không cam kết đúng phút/giây thực thi; một thiết bị mất mạng có thể không biết phiên đã bị revoke cho tới khi truy cập API sau đó. **Không hứa “remote logout sẽ xóa mọi tệp trên iPhone trong 15 giây.”**

### 12.7. SwiftUI security screen

Một màn hình `reauthenticationRequired` có thể:

- Nêu rõ người dùng cần **đăng nhập lại vì phiên này không còn hợp lệ**.
- Cho phép mở Security Center qua route nội bộ, có accessibility labels.
- Giữ chức năng không cần quyền nếu policy cho (ví dụ xem bản nháp local đã xác minh local device owner).
- Không render nội dung `acct-A` khi chuyển `acct-B`.
- Không đưa incident token IDs/địa chỉ IP thô vào Text UI hoặc notification.
- Có đường “Tôi không thực hiện hành động này” dẫn tới kênh khôi phục chính thức.

**Không ép người dùng nhấn vào deep link có credential** trong email. User nên có thể tự mở app hoặc trang chính thức và điều hướng tới phần bảo mật.

### 12.8. Khôi phục iOS sau khi reset Keychain hoặc mất Secure Enclave key

Nếu một key vật lý/digital identity đã bị invalidated (thiết bị reset, passcode change khi policy key yêu cầu, hoặc app reinstall/migration), app cần **reauthenticate và provision key mới** khi backend xác minh owner. Không phục hồi một device private key “không xuất được” bằng cách đồng bộ qua account B, cũng không bypass device binding vì “Keychain hỏng”. Nếu outbox được mã hóa bằng key không thể khôi phục, app phải giải thích dữ liệu nào còn khả năng phục hồi từ server/backup và không hứa giữ dữ liệu vĩnh viễn.

## 13. Bảo vệ dữ liệu offline, outbox và khả năng khôi phục

### 13.1. Các loại dữ liệu trên thiết bị

| Loại | Ví dụ | Khi session bị revoke |
|---|---|---|
| Runtime access token | Bearer token trong memory | Block use, clear references an toàn |
| Refresh token | Secure credential store | Xóa/invalidated đúng owner/slot |
| Draft chưa sync | `NOTE-042`, file ảnh local | Quarantine/retain hoặc wipe theo policy + local owner protection |
| Uploaded-but-unacked mutation | `op-042` có thể đã tới server | Reconcile sau reauth, không tự replay dưới B |
| Cached private GET data | Danh sách ghi chú/thumbnail | Hide/lock hoặc clear theo threat model |
| Pending image transfer | WorkManager/background URLSession | Cancel/deprioritize, verify backend auth, preserve state appropriately |
| Analytics/crash SDK queues | Event có owner/PII nếu cấu hình sai | Dừng gửi sai session, clear/partition, xử lý vendor data |
| Keychain/Keystore device keys | Binding/auth/local encryption | Revoke backend mapping, rotate/re-enroll khi thích hợp |

“Đăng xuất” có thể là **session ends**, còn “xóa mọi dữ liệu offline” là một **data-retention decision** lớn. Một người dùng báo mất máy có thể mong thiết bị bị mất không đọc được cache; một người vừa hết hạn token vì mạng lỗi có thể mong nháp không bị mất. Cần tách loại tình huống và mục tiêu bảo mật.

### 13.2. Ba trạng thái lưu local

```text
READY:
  owner A, operationId op-042, may upload using valid A session

QUARANTINED_REAUTH:
  owner A, operationId op-042, do not network-send
  local payload remains protected under approved policy

ACKED_SYNCED:
  owner A, operationId op-042, server receipt verified
  local commit completed under valid A owner/session checks
```

Không đánh `ACKED_SYNCED` khi server 401 hoặc 503, cũng không đặt `DONE` chỉ vì WorkManager worker return `Result.success()` sau khi phát hiện revoke. Khi reauth thành công cho **cùng acct-A** và quyền còn hợp lệ, outbox có thể chuyển lại READY theo policy và kiểm idempotency trước khi gửi.

### 13.3. Không mạo danh B để cứu draft của A

Nếu B đăng nhập trên cùng điện thoại:

- DB/cache A phải partition/lock hoặc xóa theo security policy.
- Không lấy B access token để gửi `op-042` có owner A.
- Không sửa owner của mutation A thành B trong storage.
- Không render thumbnail A trong UI B khi loader trả ảnh trễ.
- Nếu A quay lại bằng reauth thành công, rehydrate data A từ store đúng owner.
- Nếu A không còn quyền, không tự export private drafts sang B.

Một `owner` field trong local record **không thay thế encryption/access controls**; nhưng nó là điều kiện cần để ngăn cross-account logical mix và kiểm backend authorization.

### 13.4. Sự cố mất thiết bị và “remote wipe”

Backend revoke có thể đảm bảo token không còn gọi API được (theo enforcement SLO), **không chắc xóa được local cache** trên máy đang offline hoặc bị can thiệp. Biện pháp đã chuẩn bị trước:

1. Device screen lock và OS data encryption.
2. App-specific secure storage, file protection và giới hạn thời gian unlock.
3. Hạn mức offline cache/personal files, xóa theo retention policy.
4. Không lưu token trong logs/backup có thể khôi phục trái phép.
5. Enterprise MDM/remote wipe chỉ khi có quyền/hạ tầng, không được giả mọi người dùng cá nhân có.
6. Restore drafts từ server sau xác thực mới; nếu drafts **chưa sync** chỉ trên máy mất, có thể không phục hồi được.

Hãy thông báo chính xác giới hạn: “Quyền truy cập từ thiết bị đã được thu hồi” khác “Mọi bản sao dữ liệu trên thiết bị đã bị xóa”.

### 13.5. Encryption key rotation và dữ liệu cũ

Nếu app mã hóa local DB/file bằng key được Keystore/Keychain bảo vệ, xóa/rotate key có thể làm mất khả năng giải mã dữ liệu cũ. Thiết kế cần phân biệt:

- **Authentication credential:** dùng để gọi server; revoke không nhất thiết buộc xóa data encryption key.
- **Data encryption key:** dùng đọc nháp local; cần migration/backup/retention contract.
- **Device binding key:** dùng chứng minh possession; reset có thể cần re-enrollment.
- **Server encryption/signing keys:** phạm vi và rotation khác.

Không xoay/xóa mọi key “cho chắc” khi chỉ refresh token bị lộ. Ngược lại, nếu thiết bị mất và threat model yêu cầu tránh đọc local data, có thể buộc vô hiệu data key; quyết định này phải tính đến dữ liệu offline chưa đồng bộ và quyền người dùng.

## 14. Thông báo bảo mật, khôi phục tài khoản và chống phishing

### 14.1. Phân biệt ba loại thông báo

| Loại | Ví dụ thông điệp | Mục đích |
|---|---|---|
| **Security signal cần xác minh** | “Chúng tôi phát hiện hoạt động đăng nhập cần kiểm tra.” | Không kết tội người dùng khi chưa đủ chứng cứ |
| **Confirmed session revoke** | “Phiên trên một thiết bị đã bị thu hồi. Hãy đăng nhập lại để đồng bộ.” | Thông báo quyết định server và hành động người dùng |
| **Platform-wide key incident** | “Một thành phần xác thực đang được thay đổi để bảo vệ tài khoản; một số phiên có thể cần đăng nhập lại.” | Minh bạch về phạm vi lớn, không tiết lộ secrets |

Đừng viết “Tài khoản của bạn đã bị hacker tấn công” chỉ vì IP khác vùng hoặc session refresh lỗi. Ngược lại, khi đã xác nhận private signing key bị lộ, không gọi đó là “bảo trì thông thường” khiến người dùng không biết cần xác thực lại. Nội dung, thời điểm và kênh thông báo cần được security/privacy/legal review nếu có yêu cầu bắt buộc.

### 14.2. Hướng dẫn người dùng tự khôi phục

Luồng self-service lý tưởng:

1. Người dùng mở **ứng dụng hoặc trang chính thức bằng cách tự điều hướng**, không cần bấm liên kết chứa token.
2. Xem danh sách phiên/thiết bị với thông tin vừa đủ; có thể thu hồi thiết bị lạ/đã mất sau khi xác minh.
3. Thực hiện **step-up authentication** theo risk policy: passkey/MFA/credential còn tin cậy hoặc account recovery.
4. Đổi mật khẩu/thu hồi recovery codes hay authenticators khi đúng loại sự cố.
5. Đăng nhập lại để nhận session/refresh-token family mới.
6. Kiểm tra recent security actions, device registrations và dữ liệu đã thay đổi trái phép.
7. Với offline drafts, hướng dẫn trạng thái có thể khôi phục sau reauth cùng owner.

Một step-up không nên chỉ yêu cầu yếu tố vốn đã nghi bị compromise. Nếu người dùng mất thiết bị chứa authenticator duy nhất, cần alternative recovery đã thiết kế trước với chống account takeover, không buộc gửi ảnh giấy tờ qua email tùy ý hoặc đưa OTP cho nhân viên.

### 14.3. Ví dụ thông báo in-app

> Phiên đăng nhập trên thiết bị này đã bị thu hồi để bảo vệ tài khoản. Dữ liệu chưa đồng bộ vẫn được lưu trên thiết bị nếu chính sách bảo vệ dữ liệu cho phép. Hãy đăng nhập lại bằng tài khoản này để tiếp tục đồng bộ. Nếu bạn không thực hiện yêu cầu thu hồi, hãy mở **Bảo mật tài khoản** trong ứng dụng.

Nội dung này là **mẫu UX**, không khẳng định mọi app giữ draft sau mọi sự cố. Nếu thiết bị đã bị báo mất và chính sách yêu cầu xóa local cache, thông báo phải nói khác. Không ghi raw `sessionId`, `tokenId`, IP đầy đủ hay chi tiết điều tra vào notification preview trên màn hình khóa.

### 14.4. Không để notification thành kênh chiếm tài khoản

- Không gửi access/refresh tokens, session reset credentials hoặc OTP trong push/email.
- Không yêu cầu reply mật khẩu hay recovery code.
- Deep link tới app phải validate scheme/host, state/nonce, owner/session context.
- Nếu user B đang active, một notification cho A không tự mở màn chứa dữ liệu riêng của A.
- Tránh gửi vị trí thiết bị lạ chi tiết có thể nhầm do VPN/roaming.
- Không gửi thông báo lặp vô hạn do một background retry/401.
- Cho phép users tự kiểm qua Security Center; email/push có thể giả mạo.
- Nếu cần liên hệ support, sử dụng kênh tin cậy và xác minh mà không thu thập secrets.

### 14.5. Account recovery và sự khác nhau giữa step-up/relogin

**Reauthentication** chứng minh lại quyền đăng nhập để tạo session mới. **Step-up** yêu cầu một yếu tố/tín hiệu bổ sung cho hành động rủi ro như thay recovery email, tạo API key hoặc xuất dữ liệu. **Recovery** là quy trình khi user mất yếu tố xác thực, và là điểm dễ bị social engineering nếu không thiết kế rate limit, waiting periods/risk checks và audit.

Sau sự cố suspected account takeover:

- Kiểm thay đổi security settings vừa xảy ra; có thể cần rollback unauthorized changes theo quy trình xác minh.
- Revoke recovery factors đã bị thay trái phép.
- Không “khôi phục” bằng cách tái sử dụng raw refresh token cũ.
- Giữ evidence, thông báo người dùng kênh đáng tin và kiểm network/account usage sau recovery.
- Xem xét access privileges còn được ủy quyền cho bên thứ ba và long-lived integrations.

### 14.6. Phân biệt sự cố bảo mật với outage

| Dấu hiệu | Thông điệp/flow phù hợp |
|---|---|
| DNS/connect timeout | “Không thể kết nối. Dữ liệu chưa đồng bộ sẽ được giữ theo policy.” |
| 503 IdP | “Tạm thời không thể xác minh phiên. Hãy thử lại.” |
| 401 access token expired, refresh thành công | Không làm phiền người dùng nếu policy cho phép |
| Confirmed session revoked | “Phiên đã bị thu hồi; cần đăng nhập lại.” |
| Account restricted pending review | “Tài khoản cần xác minh bảo mật; xem các bước khôi phục.” |
| Signing key emergency rotation | Thông báo ảnh hưởng diện rộng theo incident plan |

**Không** biến mọi HTTP 401, 403, 429 hoặc 503 thành “Tài khoản bị xâm nhập”. Domain error mapping cần test riêng; sai UX vừa gây hoảng loạn vừa tạo tickets không cần thiết.

## 15. Quan sát và chứng cứ xác minh containment

### 15.1. Một bảng điều khiển incident cần trả lời gì?

Các metric hữu dụng, đã giảm dữ liệu nhạy cảm:

| Metric | Câu hỏi |
|---|---|
| Revocation committed timestamp | Khi nào authoritative state đổi? |
| Old session token accepted count | Có API nào vẫn nhận token bị revoke? |
| Protected API rejection after revoke | Các vùng/đường gọi nào đã enforce? |
| Refresh reuse signals by family | Có hành vi tiếp tục dùng token cũ, hay race hợp lệ? |
| Signature verification failures by `kid` | Key rotation có khiến request hợp lệ fail/hay old key còn được chấp nhận? |
| JWKS/cache propagation lag | Verifier nào stale? |
| Session reauth completion count | Có nhiều user bị mắc kẹt trong login loop? |
| Offline outbox quarantined count | Có pending drafts cần user action? |
| Unauthorized SDK event count | Còn gửi dữ liệu/credential sau mitigation không? |
| Unexpected account-owner data access | Có cross-account reads/writes? |
| Token exposure recurrence | Logs/SDK sau fix còn leak secret không? |

Không đưa “số users nghi gian lận” lên dashboard công khai thiếu kiểm chứng; metrics theo owner/session cần access controls và retention. Tránh high-cardinality labels chứa raw token, email hoặc full IP; lưu opaque correlation refs theo quyền.

### 15.2. Bằng chứng mạnh hơn việc thấy một 401

Một API 401 có thể do token hết hạn, thiếu token, sai issuer hoặc revocation. Bằng chứng containment tốt:

1. Backend record `S-A1`/`RF-A1` ở trạng thái revoked có audit receipt.
2. Một test client có token synthetically issued cho `S-A1` bị từ chối ở **mọi protected endpoint** đã liệt kê.
3. Refresh cũ không cấp session mới sau revoke.
4. Tương tác với `S-I1` vẫn đúng nếu chỉ revoke S-A1, không collateral logout ngoài policy.
5. Late response/queued worker không thể ghi state mới dưới B.
6. Nếu rotate signing key, token ký bằng test compromised key bị từ chối ở mọi verifier, trusted key mới được chấp nhận.
7. Counters/metrics chứng minh enforcement sau khi caches/regions đã được cập nhật.

Không sử dụng token production bị đánh cắp để “kiểm exploit” trong môi trường thực. Dùng test issuer/tenant và client/records giả; read-only audit evidence cho incident thật theo quy trình có thẩm quyền.

### 15.3. Dữ liệu audit và privacy

Một event có thể ghi:

```json
{
  "incidentRef": "INC-DEMO-042",
  "event": "SESSION_REVOKE_COMMITTED",
  "accountRef": "acct-A",
  "sessionRef": "S-A1",
  "refreshFamilyRef": "RF-A1",
  "revision": 18,
  "actorRole": "AUTHORIZED_SECURITY_WORKFLOW",
  "outcome": "SUCCESS",
  "timestampUTC": "2026-12-15T03:00:15Z"
}
```

**Không ghi** raw token, private signing key, full request headers, body ghi chú hay password reset answers. Incident logs phải được bảo vệ khỏi sửa/xóa trái phép và truy cập không đủ quyền, nhưng retention vẫn phải tuân mục đích/pháp lý áp dụng. Đồng thời kiểm account enumeration trong response: internal reason có thể chi tiết, user-facing response cần hạn chế thông tin có thể lộ.

### 15.4. Timebase, clock skew và phân vị latency

Muốn đo “revoke effective in 5 seconds”, cần biết:

- Thời điểm triage decision, DB commit, event publish, cache invalidation và API rejection.
- Đồng hồ server/region có được đồng bộ, clock skew và sampling accuracy.
- Latency per endpoint/region, không chỉ average.
- Một request đã bắt đầu **trước** revoke nhưng hoàn tất sau đó thuộc loại nào.
- Tiêu chí SLO là “mọi request mới từ thời điểm commit đều reject” hay “không mutation nào commit sau thời điểm đó”.

Không trừ trực tiếp wall-clock client với backend nếu clocks chưa đồng bộ. Với trace cùng host dùng monotonic durations; với distributed trace dùng correlation và đánh dấu giới hạn thời gian.

### 15.5. Incident closure cần tiêu chí khách quan

Một incident có thể được đóng kỹ thuật khi:

1. Affected credentials/keys/permissions đã được revoke hoặc containment có chứng cứ.
2. Không còn known protected endpoints nhận old credential ngoài documented residual risk.
3. Trạng thái revoked đã propagate tới all expected verifiers/regions.
4. App Android/iOS có luồng reauth và giữ/xóa offline data đúng policy.
5. Những users/bản app bị ảnh hưởng được hỗ trợ, thông báo theo quy định áp dụng.
6. Signing/CI/vendor exposure được xử lý nếu có.
7. Telemetry được theo dõi một khoảng phù hợp với risk và token lifetimes.
8. Còn residual risks có owner/deadline, không bị ẩn bởi status `CLOSED`.

Một lỗi server 503 do outage không đủ chứng minh kẻ cầm old token đã bị chặn; một push delivered cũng không chứng minh bản Android offline đã xóa data. Cần **bằng chứng từ điểm thực thi quyền truy cập**.

## 16. Postmortem và giảm khả năng tái diễn

### 16.1. Các câu hỏi nguyên nhân gốc

- Credential xuất hiện trong log/crash report bằng đường code nào?
- Vì sao monitoring không cảnh báo sớm hoặc cảnh báo quá nhiều false positives?
- API nào chỉ kiểm chữ ký JWT mà không kiểm session revoke?
- Vì sao refresh token có thể được dùng đồng thời từ foreground và background worker?
- Vì sao local outbox có thể được gửi bằng token user B?
- Có SD​K/phụ thuộc nào auto-init hoặc upload token/PII không phù hợp?
- Vì sao signing key có thể truy cập từ CI job không cần quyền?
- JWKS caches/regions mất bao lâu để reject old key?
- Người dùng mất thiết bị có thể tự revoke từ iPhone/web chưa?
- Các bản app cũ có đường recovery tốt hay bị stuck trong login loop?

Postmortem nên **tập trung hệ thống/quy trình**, không quy lỗi cá nhân khi chưa có bằng chứng; đồng thời vẫn phân công owner remediation, test và thời hạn.

### 16.2. Quy trình cải tiến

```text
ROOT_CAUSE:
  e.g. background worker persisted stale refresh token

PREVENTION:
  central credential manager, single-flight refresh,
  restrict SDK logs, least-privilege CI

DETECTION:
  safe reuse signals, credential leak scanning,
  key-use anomalies, session revocation metrics

CONTAINMENT:
  server-side revoke, jti/sid cache invalidation,
  emergency JWKS key deny, protected API checks

RECOVERY:
  reauth, owner-partitioned outbox, trusted device re-enroll

VERIFICATION:
  deterministic races, Android/iOS real-device tests,
  API multi-region matrix, auth regression suite
```

### 16.3. Kiểm tra định kỳ trước khi có sự cố

Nên có diễn tập:

- Người dùng tự revoke một thiết bị khi đang có outbox chưa sync.
- IdP trả typed revoke trong lần refresh, khác với 503.
- JWT key rotation bình thường với publish/verify/sign order.
- Emergency revocation của **test-only signing key**, không dùng production private key.
- Offline/reconnect các request cũ không được chấp nhận.
- A→B account switch khi callback A đến muộn.
- Test log/analytics để xác minh không có raw token.
- Auth store outage, cache propagation lag và fail-safe decisions.

Các bài diễn tập có thể chạy trên staging/test tenant và môi trường cô lập; cần được điều phối có phép, không tự gây mất phiên người dùng production.

## 17. Ma trận kiểm thử phản ứng lạm dụng phiên và lộ khóa

Các mã **`IRP-01…IRP-80`** là **kịch bản kiểm thử đề xuất, CHƯA THỰC THI**. Báo cáo cần phân biệt tầng:

- `UNIT` — state machine, token policy, decision engine thuần.
- `BACKEND_API` — test endpoints/auth verifier/IdP trên tenant kiểm soát.
- `DB_TRANSACTION` — transaction, session/refresh family state, outbox.
- `ANDROID_DEVICE` — Keystore, UI/WorkManager/lifecycle, network.
- `IOS_DEVICE` — Keychain, SwiftUI/background URLSession.
- `SECURITY_INTEGRATION` — key rotation, JWKS/verifier/regions, CI/vendor.
- `UX_PRIVACY` — thông báo, accessibility, data retention, permission.

Đánh **PASS** khi thật sự chạy và có evidence đúng tầng; **FAIL** khi expected bị vi phạm; **BLOCKED/NOT_RUN** nếu chưa đủ môi trường; **N/A** chỉ khi có căn cứ. Một fake session repository PASS không chứng minh backend revoke đã có hiệu lực ở mọi API, và một unit test key selection không chứng minh JWKS đã propagate tới production region.

### 17.1. Phát hiện, phân loại và audit (IRP-01…IRP-16)

| Mã | Điều kiện kiểm | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **IRP-01** | User xác minh báo mất `D-A1` | Tạo incident/ticket có owner, session scope chính xác | UX/API |
| **IRP-02** | Chỉ IP/VPN đổi vùng | Không auto-block toàn account khi chưa có bằng chứng đủ | Risk unit |
| **IRP-03** | Refresh token consumed được gửi lại | Sinh reuse signal theo token family, không log token | Auth API |
| **IRP-04** | Hai worker cùng refresh token | Phát hiện client race và giảm duplicate refresh | Android integration |
| **IRP-05** | Response refresh ACK bị mất | Không kết luận chắc chắn compromise hoặc issue token vô kiểm soát | IdP/transport |
| **IRP-06** | Report có raw Authorization header | Redaction và incident response, không copy secret vào ticket | Logging/privacy |
| **IRP-07** | Public JWKS xuất hiện trong HTTP GET | Không đánh nhầm là lộ private signing key | Triage |
| **IRP-08** | Private issuer key bị lộ có evidence | Escalate issuer-wide incident thay vì chỉ revoke một user | Governance |
| **IRP-09** | SDK gửi refresh token trong crash breadcrumbs | Detect/stop collection, revoke, vendor handling | Privacy |
| **IRP-10** | Token hash/digest dùng để correlation | Không trở thành bearer credential hay lộ raw value | Audit/security |
| **IRP-11** | Scanner/monitoring mất kết nối | `UNAVAILABLE` khác `NO_INCIDENT` | Observability |
| **IRP-12** | Unusual login từ shared carrier NAT | Risk signals có review, không khẳng định user sai | Triage |
| **IRP-13** | Incident timestamps client/server lệch | Correlate ID/clock quality, không đo latency sai | Monitoring |
| **IRP-14** | Hai audit events cùng incident | Có immutable/audited chronology và idempotent processing | Audit DB |
| **IRP-15** | User B request xem incident A | Backend từ chối cross-account disclosure | Security API |
| **IRP-16** | Incident response cần lấy evidence | Access/retention theo role, không phát tán secret/PII | Governance |

### 17.2. Server revoke, refresh và API enforcement (IRP-17…IRP-32)

| Mã | Điều kiện kiểm | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **IRP-17** | Authorized user revoke `S-A1` | Session chuyển `REVOKED` idempotently | Backend DB |
| **IRP-18** | Unauthorized B revoke session A | 403/generic denial, không thay A state | Backend API |
| **IRP-19** | Gọi revoke `S-A1` hai lần | Không mở lại phiên/không tạo session mới | Backend |
| **IRP-20** | Revoke S-A1, S-I1 ban đầu active | S-I1 giữ hoạt động nếu scope chỉ S-A1 | Backend |
| **IRP-21** | Family RF-A1 revoked | RT-A1-07/08 không cấp access/refresh mới | IdP/auth |
| **IRP-22** | JWT AT-A1-01 chưa hết `exp` | API nhạy cảm vẫn từ chối vì S-A1 revoked | Gateway/API |
| **IRP-23** | GET notes sau revoke | Không đọc private notes với old session | Backend |
| **IRP-24** | POST sync sau revoke | Không commit unauthorized mutation | Backend DB |
| **IRP-25** | Upload/download capability còn lifetime | TTL/revoke/auth policy được enforce hoặc residual risk ghi rõ | Storage API |
| **IRP-26** | WebSocket đã mở trước revoke | Ngừng gửi sensitive events/reconnect với old sid bị reject | Realtime |
| **IRP-27** | Protected API node nhận invalidation trễ | Theo SLO, không fail-open ở endpoint nhạy cảm | Multi-node |
| **IRP-28** | Session DB unavailable | Fail-safe theo endpoint policy, không mặc định allow | API resilience |
| **IRP-29** | In-flight POST được auth trước revoke | Commit-time fence chặn mutation sau revoke theo contract | DB concurrency |
| **IRP-30** | Refresh HTTP 503/DNS failure | Không nhầm typed `SESSION_REVOKED` hoặc xóa draft | API/client |
| **IRP-31** | 401 expired có refresh hợp lệ | Single-flight reissue, UI không cảnh báo hijack sai | Auth integration |
| **IRP-32** | Reauth mới cho acct-A | Server tạo SID/family mới, token cũ vẫn không dùng được | IdP |

### 17.3. Rotation theo loại khóa và supply chain (IRP-33…IRP-48)

| Mã | Điều kiện kiểm | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **IRP-33** | Rotation bình thường tạo K2 | Public JWK K2 có trên trusted verifier trước khi sign | JWT integration |
| **IRP-34** | Verifier chỉ có K1, nhận token K2 | Test bắt unknown-kid outage trước rollout | JWT integration |
| **IRP-35** | Emergency compromised K1 | Old-key test tokens bị reject theo containment SLO | JWT security |
| **IRP-36** | Compromised key còn trong cache region X | Phát hiện region không enforce, không close incident | Multi-region |
| **IRP-37** | JWT header khai `alg=none` | Verifier từ chối theo algorithm allowlist | JWT unit |
| **IRP-38** | Token sai issuer/audience | Verifier từ chối dù chữ ký hợp lệ với khóa khác | JWT unit |
| **IRP-39** | Token header cố chỉ remote key URL lạ | Verifier không fetch/trust key ngoài configured issuer | JWT security |
| **IRP-40** | `kid` không tồn tại | Không fallback sang revoked K1 hoặc accept default | JWT security |
| **IRP-41** | K2 signing hoạt động, K1 revoked | Test tokens K2 hợp lệ, K1 bị từ chối | End-to-end |
| **IRP-42** | CI job còn quyền tạo/đổi signing key | Audit/least-privilege remediation, rotate identity | CI/KMS |
| **IRP-43** | Public client API key bị copy | Không cấp quyền xem notes bằng key đó một mình | API security |
| **IRP-44** | Vendor secret bị lộ | Old secret bị từ chối, new secret đúng scope | Vendor/API |
| **IRP-45** | Android upload key bị nghi lộ | Play App Signing/upload-key process được phân loại đúng | Release governance |
| **IRP-46** | iOS distribution certificate/key nghi lộ | Chọn revoke/reissue theo đúng Apple credential type | Release governance |
| **IRP-47** | Push credentials bị lộ | Rotate sender, push không dùng làm authentication | Messaging |
| **IRP-48** | Device binding key bị nghi compromise | Backend revoke binding, test re-enrollment | Device/API |

### 17.4. Android/iOS, offline, lifecycle, account isolation (IRP-49…IRP-64)

| Mã | Điều kiện kiểm | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **IRP-49** | Android S-A1 nhận trusted revoke | Local state REAUTH_REQUIRED, không request mới với old token | Android |
| **IRP-50** | Android D-A1 offline lúc backend revoke | Backend từ chối khi reconnect, không phụ thuộc FCM delivery | Device/API |
| **IRP-51** | Android WorkManager có `op-042` pending | Quarantine, không upload bằng old credential | Android/Room |
| **IRP-52** | Worker Result.success sau revoked | Outbox vẫn PENDING/QUARANTINED, không giả SYNCED | Android DB |
| **IRP-53** | Room commit nhận response A sau B login | Transaction fence ngăn cross-account write | Android concurrency |
| **IRP-54** | Android rotation/process death | Reauth state/owner isolation đúng theo persisted policy | Android device |
| **IRP-55** | Keystore credential invalidated | Không fallback plain secret, có recovery flow | Android security |
| **IRP-56** | Android SDK/Logcat có raw token | Redact/stop upload, không đưa vào debug ticket | Android privacy |
| **IRP-57** | iOS confirmed revoke S-A1 | SessionGate ngừng request thuộc old stamp | Swift unit |
| **IRP-58** | iOS A→B và late callback từ A | Không logout B, không ghi A cache vào B | Swift concurrency |
| **IRP-59** | Keychain xóa account A | Không xóa B items theo service/access-group scope | iOS Keychain |
| **IRP-60** | iOS background URLSession task của A hoàn tất muộn | Không commit ACK vào B, backend enforcement độc lập | iOS device |
| **IRP-61** | D-I1 còn hợp lệ sau revoke D-A1 | UI/security listing đúng scope, không collateral logout | iOS/API |
| **IRP-62** | Offline NOTE-042 có ảnh chưa sync | Không xóa vô điều kiện, giữ/wipe theo retention policy | DB/privacy |
| **IRP-63** | A reauth cùng owner sau revoke | Outbox reconcile bằng phiên A mới/idempotency | Android/iOS |
| **IRP-64** | B login sau A, image cache A về muộn | Không render ảnh riêng của A trong B | UI security |

### 17.5. UX, monitoring, recovery và incident closure (IRP-65…IRP-80)

| Mã | Điều kiện kiểm | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **IRP-65** | Push security alert giả/đến muộn | Client không tin để revoke B; xác minh server | Messaging |
| **IRP-66** | Người dùng báo mất D-A1 từ D-I1 | Self-service revoke theo quyền, có receipt an toàn | UX/API |
| **IRP-67** | Reauth cần MFA đã mất cùng thiết bị | Có trusted account recovery, không xin OTP từ support | Identity UX |
| **IRP-68** | Typed 401 revoke vs DNS/503 | User message khác nhau, không gọi mọi lỗi là hijack | UX |
| **IRP-69** | Security notification trên lockscreen | Không lộ PII, IP đầy đủ hoặc token/session secrets | Privacy |
| **IRP-70** | Tài khoản B cố xem security events A | Backend từ chối và không enumerate account | API/security |
| **IRP-71** | Incident audit event được ghi | Không có raw secrets, có access/retention policy | Audit |
| **IRP-72** | Revocation event bus retry/duplicate | Consumer idempotent, cache không hồi sinh ACTIVE | Integration |
| **IRP-73** | Revoke tại T0+15s, main reject T0+20s | Latency synthetic 5s, không khai số đo thật | Unit/timeline |
| **IRP-74** | Sync reject T0+35s | Lag từ commit 20s, từ detection 35s | Unit/timeline |
| **IRP-75** | Một API còn chấp nhận old S-A1 | Incident không được coi contain toàn hệ thống | Monitoring |
| **IRP-76** | Emergency K1 rotation gây 401 hợp lệ | Recovery/communication không tái bật compromised key | Auth/release |
| **IRP-77** | User requests full account logout | Chọn scope owner-wide và recovery policy rõ | UX/governance |
| **IRP-78** | Unit fake PASS nhưng device/API chưa chạy | Ghi NOT_RUN/BLOCKED đúng tầng | QA evidence |
| **IRP-79** | Incident closed nhưng còn key có quyền CI | Closure fail hoặc residual risk owner/deadline rõ | Incident review |
| **IRP-80** | Tình huống A–H độc lập với acct-A/B và S-A1 | Có case evidence từng nhánh, không cộng dữ kiện | Lab/E2E plan |

### 17.6. Cách ưu tiên rủi ro

Trước hết kiểm **không còn unauthorized access**: `IRP-17…29`, `IRP-33…41`, `IRP-49…60` và `IRP-75`. Sau đó kiểm **không mất dữ liệu người dùng và không trộn tài khoản**: `IRP-51…64`; kiểm **triage không gây lockout vô cớ**: `IRP-02…05`, `IRP-65…68`; rồi **theo dõi/khôi phục/incident closure**: `IRP-69…80`. Không hạ nhẹ emergency signing-key compromise để hoàn tất mọi UI polish trước.

Đây là ma trận học thuật. Mọi test với IdP, KMS, signing hoặc user sessions phải chạy trên **test tenant/keys giả và thiết bị được phép**, không tự thao tác production users hoặc thật sự rút khóa production để làm bài thực hành.

## 18. Bài thực hành tổng hợp: INC-DEMO-042

### 18.1. Mục tiêu và fixture

Bạn phụ trách phản ứng cho ứng dụng **Nhật ký hiện trường**. Tại thời điểm synthetic `T0=10:00:00`, hệ thống có `acct-A` với Android `D-A1`/`S-A1`/`RF-A1`/`RT-A1-07`, iPhone `D-I1`/`S-I1`, và một mutation offline `NOTE-042/op-042`. Tài khoản kiểm tra thứ hai là `acct-B`. Access tokens có lifetime giả định **10 phút** nếu chỉ dựa vào `exp`. Tất cả IDs/token labels chỉ để đối chiếu, **không phải bí mật thật**.

**Bài tập:** chia thành các nhánh A–H độc lập. Với mỗi nhánh, nêu signal, mức tin cậy, incident scope, server action, Android/iOS action, dữ liệu offline, thứ cần ghi log, expected assertions và limitation. Không tự “khai thác” token thật; dùng fake IdP/backend/test tokens.

### 18.2. Nhánh A — người dùng báo mất Android D-A1

```text
Given:
  acct-A owns S-A1 on Android D-A1.
  acct-A also owns S-I1 on iPhone D-I1.
When:
  verified acct-A requests "Revoke lost Android session" from iPhone.
Then:
  authoritative backend marks S-A1 and RF-A1 REVOKED.
  S-I1 remains ACTIVE if policy is targeted revocation.
  all protected APIs reject credentials from S-A1.
  D-A1 may remain offline and never receive push.
```

**Cần kiểm:** API revoke chỉ cho chủ account A, có step-up nếu chính sách yêu cầu, idempotent khi bấm hai lần; server enforcement cho Notes/Sync/Attachment/WebSocket; D-I1 thấy xác nhận qua UI; dữ liệu local D-A1 không được **hứa** đã xóa nếu offline. Lập kế hoạch user recovery, không phải giữ kết nối được tới máy mất.

### 18.3. Nhánh B — refresh token reuse

```text
Given: RT-A1-07 is current.
R1 rotates 07 -> 08 in RF-A1, server commits.
R2 presents token record 07 again.
When: audit detects a potential reuse signal.
Then:
  classify as suspicious; check request correlation,
  concurrency and possible lost ACK.
  apply family quarantine/revoke/step-up under risk policy;
  do not blindly mint 08 to whoever presents 07.
```

**Tự đối chiếu:** refresh reuse là tín hiệu có giá trị nhưng có race benign. Client cần single-flight; backend one-time consume atomic; policy quyết định revoke family, không tự kết luận “thiết bị đang bị hacker điều khiển” chỉ từ một request kép.

### 18.4. Nhánh C — access token còn 10 phút

```text
At T0+15s: backend commits S-A1 REVOKED.
AT-A1-01: JWT exp is still in the future.
At T0+20s: Notes API gets request with AT-A1-01.
At T0+35s: Sync API gets request with AT-A1-01.
Expected: both reject because session is REVOKED,
          not because token has expired.
```

**Tự đối chiếu:** JWT signature+exp validation đơn thuần không đáp ứng immediate revocation. Server cần session state, denylist/epoch hoặc cơ chế tương đương ở các endpoints. Đây là **một test của backend**, không thể chứng minh bằng UI logout trên Android.

### 18.5. Nhánh D — private JWT signing key K1 lộ

```text
Issuer A signs access tokens with K1, kid=K1.
Evidence indicates PRIVATE signing material exposed.
All verifiers trust public JWK K1.

Emergency response:
  stop signing with K1;
  provision trusted K2 in KMS/HSM;
  coordinate verifiers to reject compromised K1;
  invalidate/reissue sessions as incident plan requires;
  test K1 rejection and K2 acceptance across all APIs.
```

**Tự đối chiếu:** phạm vi **issuer-wide**, không chỉ `S-A1`. Khóa public K1 không phải bí mật, còn private K1 bị compromise là rủi ro. Bình thường có thể giữ K1 trong JWKS cho tokens chưa hết hạn; **khẩn cấp không thể chờ mặc định** nếu kẻ giữ K1 tạo được tokens giả. Dùng test signing keys và trusted test issuer, không đưa production KMS/private keys vào bài.

### 18.6. Nhánh E — khóa API/vendor hoặc release key lộ

Tách hai tình huống:

1. **Client-embedded API key** bị sao chép từ APK: đánh giá misuse/quota, restrict endpoints, xác thực user riêng, không coi embedded key là secret đáng tin.
2. **CI/store signing secret** bị lộ: đánh giá loại key và quyền publish, revoke/rotate theo store/vendor, kiểm build outputs/release provenance; không áp playbook refresh-token family hay JWT JWKS khi không liên quan.

**Tự đối chiếu:** xác định key type **trước** khi ra lệnh rotate. Nếu chỉ public JWKS bị nhìn thấy, không coi là private signing-key incident.

### 18.7. Nhánh F — WorkManager op-042 khi Android offline

```text
10:00:00 D-A1 goes offline with NOTE-042/op-042 pending.
10:00:15 backend revokes S-A1.
10:05:00 D-A1 gets network, Worker starts.
Expected:
  cannot refresh/use S-A1 credential successfully;
  does not send op-042 under acct-B;
  outbox remains protected and not ACKED;
  reauthentication as acct-A required before reconcile.
```

**Tự đối chiếu:** server từ chối bất kể FCM có đến hay không. Nếu người dùng đã báo mất máy và privacy policy yêu cầu xóa local data, xử lý theo policy đó; **không hứa** draft chưa sync trên máy mất sẽ khôi phục được từ server.

### 18.8. Nhánh G — A → B và callback A đến muộn

```text
T1: request/refresh A captured SessionStamp(A,S-A1,17).
T2: user logs out A, logs in B generation=18.
T3: old server response for A arrives, says 200 or revoked.
Expected:
  no A data committed into B cache;
  no revoke event for A logs out B;
  B token never used to upload A's NOTE-042;
  old A refresh response cannot restore A session.
```

**Tự đối chiếu:** UI layer và local database phải kiểm owner/generation, backend vẫn enforce authorization. Test với controlled fake gate cho late callbacks, không dùng sleep tùy ý.

### 18.9. Nhánh H — tín hiệu giả do concurrency/retry

```text
Foreground and worker accidentally send RT-A1-07 concurrently.
Server rotates first request, second request sees consumed token.
No other suspicious mutation or credential exposure is found.
Expected:
  triage checks request correlation and lost ACK possibility;
  client single-flight bug is fixed;
  risk policy makes accountable decision, not automatic
  permanent whole-account lock solely from a weak signal.
```

**Tự đối chiếu:** chưa đủ căn cứ để kết luận chắc chắn bị lạm dụng. Vẫn có thể quarantine/revoke family như một biện pháp phòng thủ tùy risk policy. Đưa ra lý do, owner, evidence và recovery path cho người dùng; không tự hạ mức cảnh báo nếu về sau xuất hiện proof token leak.

### 18.10. Phép tính latency của timeline

Các mốc đã đặt:

| Mốc | Timestamp synthetic | Chênh lệch |
|---|---|---|
| Detection | 10:00:00 | 0 giây |
| Backend revoke commit | 10:00:15 | 15 giây sau detection |
| Main API reject | 10:00:20 | 5 giây sau revoke commit |
| Sync API reject | 10:00:35 | 20 giây sau revoke commit |
| iPhone security UI update | 10:00:50 | 50 giây sau detection |

**Đáp án:** `20s − 15s = 5s`; `35s − 15s = 20s`; `35s − 0s = 35s`. Không gọi “revocation latency = 15s” khi API Sync chỉ từ chối sau `T0+35s`: cần định nghĩa latency là **DB state commit, first API rejection hay all API enforcement**. Đây là số học fixture, **không phải phép đo**.

### 18.11. Phiếu ghi bằng chứng từng nhánh

```text
INCIDENT RESPONSE LAB
Run ID: INC-DEMO-042/<branch A-H>/<synthetic-run>
Platform: BACKEND | ANDROID | IOS | KMS_TEST | IDP_TEST
Test tenant/device: [authorized synthetic environment]
Account / session / family: acct-A / S-A1 / RF-A1
Other session if relevant: S-I1
Offline mutation if relevant: NOTE-042 / op-042
Trigger: [lost-device / reuse / JWT key / API secret / offline / race]
Start conditions: [active? revoked? offline? generation?]

Evidence:
  detection event ID and confidence: [...]
  authorized actor / incident owner: [...]
  authoritative revoke commit: [...]
  token family state: [...]
  all protected API decisions: [...]
  signing key trust/KID status: [...]
  Android/iOS local auth state: [...]
  outbox owner/status and any user data retention: [...]
  user security notification / reauth: [...]

Expected:
  no authorized access by revoked credentials
  no raw secrets in telemetry
  no A-to-B data or token mixing
  no loss of local draft due only to DNS/503
  key rotation matches credential class

Results:
  UNIT: PASS / FAIL / NOT_RUN / N/A
  BACKEND: PASS / FAIL / NOT_RUN / N/A
  DEVICE: PASS / FAIL / NOT_RUN / N/A
  KMS/IDP_TEST: PASS / FAIL / NOT_RUN / N/A
  PRIVACY/UX: PASS / FAIL / NOT_RUN / N/A
Residual risk: [owner, due date, explicit caveat]
```

Không điền PASS vào các trường `BACKEND`, `DEVICE` hoặc `KMS/IDP_TEST` chỉ vì đã viết pseudocode trong bài. Với incident thật, không đính kèm raw tokens, private keys, email hoặc ảnh người dùng vào báo cáo; sử dụng các references và logs được phân quyền.

### 18.12. Tiêu chí tự chấm

Một lời giải đủ tốt phải:

- Gọi đúng **credential type**; không nhầm public JWKS với signing private key.
- Chỉ đúng **server enforcement**; không phụ thuộc push đến thiết bị mất.
- Biết khi nào phải thu hồi **một session/family** và khi nào phạm vi **issuer-wide**.
- Tách **reuse bị nghi ngờ** khỏi **replay đã chứng minh**, có phương án giảm false positives.
- Không dùng HTTP 503/DNS như bằng chứng session bị lạm dụng.
- Không phát hành token mới từ family đã revoked.
- Không gửi `op-042` bằng tài khoản B hoặc đánh SYNCED khi chưa có receipt.
- Không khẳng định remote wipe hoàn tất nếu thiết bị offline.
- Đưa ra kế hoạch **đo và xác minh** all API/jwks verifiers theo dữ kiện thật thay vì chỉ tin một UI screenshot.

## 19. Kiểm thử tự động cơ chế chặn stale session

### 19.1. Kotlin unit test với coroutine Test

Khi dùng Kotlin `SessionCoordinator` từ mục 11, test trạng thái có thể xây dựng như sau:

```kotlin
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SessionCoordinatorTest {
    @Test
    fun revokedSessionIsNoLongerCurrent() = runTest {
        val gate = SessionCoordinator()
        val a = gate.signedIn("acct-A", "S-A1")

        assertTrue(gate.isCurrent(a))
        assertTrue(gate.confirmedRevoke(a, "SESSION_REVOKED"))
        assertFalse(gate.isCurrent(a))
    }

    @Test
    fun lateRevokeADoesNotLogOutB() = runTest {
        val gate = SessionCoordinator()
        val a = gate.signedIn("acct-A", "S-A1")
        val b = gate.signedIn("acct-B", "S-B1")

        assertFalse(gate.confirmedRevoke(a, "SESSION_REVOKED"))
        assertTrue(gate.isCurrent(b))
    }

    @Test
    fun repeatedRevokeCannotRestoreActive() = runTest {
        val gate = SessionCoordinator()
        val a = gate.signedIn("acct-A", "S-A1")

        assertTrue(gate.confirmedRevoke(a, "SESSION_REVOKED"))
        assertFalse(gate.confirmedRevoke(a, "SESSION_REVOKED"))
        assertFalse(gate.isCurrent(a))
    }
}
```

**Lưu ý:** Đây là test source đề xuất, **chưa được biên dịch/chạy**. Nó chỉ kiểm một coordinator một process. Không chứng minh Keystore, WorkManager, Auth SDK, DB transaction hoặc backend session enforcement. Bổ sung integration tests với fake API gate, Room in-memory hoặc test DB, cùng device test riêng.

### 19.2. Swift XCTest với actor gate

```swift
import XCTest

final class SessionGateTests: XCTestCase {
    func testConfirmedRevokeBlocksOldStamp() async {
        let gate = SessionGate()
        let a = await gate.establish(
            owner: "acct-A", sid: "S-A1"
        )

        let accepted = await gate.confirmedRevocation(for: a)
        let active = await gate.isActive(a)
        XCTAssertTrue(accepted)
        XCTAssertFalse(active)
    }

    func testLateARevokeCannotChangeB() async {
        let gate = SessionGate()
        let a = await gate.establish(
            owner: "acct-A", sid: "S-A1"
        )
        let b = await gate.establish(
            owner: "acct-B", sid: "S-B1"
        )

        let accepted = await gate.confirmedRevocation(for: a)
        let bStillActive = await gate.isActive(b)
        XCTAssertFalse(accepted)
        XCTAssertTrue(bStillActive)
    }
}
```

**Lưu ý:** Đây cũng là mã nguồn test chưa chạy, và `SessionGate` phải nằm trong module có thể import từ test target. Test Keychain query, actor/store race, SwiftUI navigation và background URLSession cần các tầng riêng. Đừng dùng `sleep` bất định để chờ callback; dùng fake network/continuation gate với timeout và cleanup test runner.

### 19.3. Contract test phân loại lỗi

```text
Case 1: synthetic API returns 401 + verified SESSION_REVOKED.
  -> local auth gate ReauthRequired; refresh not attempted.

Case 2: access expired, token endpoint gives valid new credentials.
  -> single-flight refresh, same owner, active session.

Case 3: DNS fails before response.
  -> pending/unknown, do not label compromised session.

Case 4: server returns HTTP 503.
  -> retry/backoff for allowed operation, not forced logout.

Case 5: session A confirmed revoked, B currently active.
  -> ignore old A callback, B remains active.

Case 6: backend revoke S-A1, old JWT still within exp.
  -> protected API returns authorized-safe denial.
```

Tests 1–5 có thể dùng fake transports tại app adapter. **Case 6 cần backend/integration**, vì fake mobile mapping không chứng minh signature-only services đã đọc revocation store. Nếu server response là 401 nhưng không có typed code, auth adapter phải theo IDP/product contract và không suy “token đã bị đánh cắp”.

### 19.4. DB race test cho outbox

```text
Given:
  Room/SQLite outbox row op-042 (owner=acct-A, PENDING).
  active session A generation 17.

When:
  server response is gated after upload.
  user logs out A and logs in B generation 18.
  old response A is released.

Then:
  no write into B cache and no SYNCED mutation for B.
  op-042 remains associated with A per retention policy.
  no B authorization is used to retry A's operation.
```

Nếu receipt A đã commit **trước** logout/revoke, kết quả có thể khác: A operation đã được đồng bộ hợp lệ tại thời điểm đó; không tự chuyển nó thành unauthorized. Cần fixture rõ thứ tự và thời điểm backend commit. Nếu server đã commit nhưng ACK mất, idempotency/reconciliation cùng owner là cách kiểm thay vì “gửi lại dưới B vì đã có mạng”.

### 19.5. Integration test cho mọi API khi revoke

Dùng test tenant:

1. Tạo `S-A1` và token hợp lệ từ test issuer.
2. Xác minh các protected APIs cho phép những thao tác A được authorized.
3. Revoke S-A1 qua authorized test actor.
4. Gọi lại Notes GET, mutation POST, Attachment Upload, Sync, WebSocket reconnect.
5. Kiểm tất cả từ chối theo policy và **không tạo side effect**.
6. Xác minh `S-I1` vẫn hợp lệ khi scope chỉ thiết bị Android.
7. Tạo session A mới sau step-up; API mới hoạt động, token cũ không.
8. Khi test multi-region/cache, đo **độ trễ tại điểm hiệu lực**, không chỉ DB commit.

Không chạy bài này trên tài khoản người dùng thật, không lấy private key production để ký test token và không vô hiệu production gateway để kiểm behavior.

### 19.6. Key rotation contract tests

| Bài test | Rotation bình thường | Compromised key emergency |
|---|---|---|
| Old key còn verify | Có thể có trong thời gian overlap có kiểm soát | **Không** khi containment yêu cầu reject |
| New public JWK publish trước sign | Có | Ưu tiên nhanh nhưng vẫn cần verify rollout |
| Token ký bằng key mới | Được accept với đúng iss/aud/alg | Được accept với đúng iss/aud/alg |
| Old-key test token | Hợp lệ tới policy expiry nếu chưa compromise | Bị reject khi key bị revoke |
| Unknown `kid` | Reject, không fetch arbitrary key URL | Reject, không fallback compromised K1 |
| JWKS stale region | Cần đo/update caches | Block incident closure |
| Impact người dùng | Phấn đấu seamless | Có thể cần buộc reauth/gián đoạn được thông báo |

Không dùng production compromised private key để dựng test token; trong diễn tập dùng **test-only K1/K2**. Với sự cố thật, dùng log/issuer/KMS evidence do security owner thu thập và test bằng credentials synthetic được xác thực trong môi trường cô lập.

### 19.7. Kiểm thử bao phủ mạng chập chờn và refresh race

```text
Scenario A:
  DNS failure before sending refresh request.
  Expected: no server response status, no false security incident.

Scenario B:
  Server rotates RT-A1-07 -> RT-A1-08 but response drops.
  Expected: client follows IdP-specific recovery policy;
            no unbounded replay of RT-A1-07.

Scenario C:
  Foreground + WorkManager both request refresh at once.
  Expected: client single-flight serialization.

Scenario D:
  Server has already revoked RF-A1.
  Expected: every refresh attempt rejected, old response cannot
            re-activate client state.

Scenario E:
  Token refresh succeeds but local credential store save fails.
  Expected: fail safe/recover, no false "session healthy" claim.
```

**Những nhánh này độc lập.** Một timeout của refresh request có thể có side effect server mà client không nhận ACK; không gom mọi timeout thành “server chưa rotate”. Đo request count, family state, old/new token acceptance **bằng test token references**, không log raw values.

### 19.8. Test cho thiết bị mất và push delivery

Đặt thiết bị `D-A1` trong chế độ offline dưới quyền kiểm soát test:

1. Revoke `S-A1` qua giao diện trên `D-I1`; xác nhận authorized actor.
2. Cho backend kiểm Notes/Sync/Attachment đều reject old credential.
3. Giữ Android offline và kiểm không đưa thông báo “remote wipe thành công”.
4. Sau khi Android online, thử workflow sync bình thường: nhận deny và chuyển reauth đúng.
5. Kiểm offline drafts owner A còn/wipe theo policy, không tự xóa vì DNS error.
6. Cho B login và xác nhận không hiển thị/đồng bộ data A.
7. Nếu app hỗ trợ device-level local wipe/MDM, test theo OS/enterprise configuration **riêng** và không giả nó luôn hoạt động.

Một test nhận được FCM/APNs push không đủ làm bằng chứng backend revocation. Ngược lại, app có thể không nhận push nhưng session đã được server bảo vệ thành công.

### 19.9. Security tests về quyền quản trị revoke

Đừng quên test **quyền của người gọi lệnh thu hồi**:

- User A chỉ revoke sessions thuộc A.
- User B không list hoặc revoke sessions của A.
- Actor phải được authenticate, step-up/MFA khi risk policy đòi hỏi.
- Admin/support có quyền giới hạn; thao tác khẩn cấp được audit và phê duyệt theo policy.
- Revoke endpoint rate-limited, chống CSRF nếu sử dụng cookie auth.
- Response không tiết lộ sự tồn tại của accounts/sessions ngoài quyền.
- Event bus consumers không cho một untrusted publisher mở/revoke tùy ý.
- Không có endpoint cho anonymous request đổi trạng thái account.

Một backend cho phép revoke ai cũng được thì “phản ứng bảo mật” lại trở thành **denial-of-service primitive**. Cần bảo vệ chính luồng incident response.

## 20. Checklist thiết kế và diễn tập trước khi phát hành

### 20.1. Khả năng phát hiện và phân loại

- [ ] Có hệ thống phát hiện credential leak, refresh-token reuse và risky account actions với mức tin cậy rõ.
- [ ] Cảnh báo không ghi raw access/refresh tokens, passwords, private keys hoặc ảnh người dùng.
- [ ] IP/location/device integrity signals không bị dùng đơn độc để kết tội hoặc khóa toàn tài khoản.
- [ ] Có incident owner, severity, scope, timestamp, tài liệu điều tra và quyền truy cập evidence.
- [ ] Có phân biệt `SUSPECTED` / `CONFIRMED` / `UNKNOWN` / `CLEARED` và lý do.
- [ ] Có quy trình xử lý việc log/SDK/CI làm lộ secret thay vì chỉ xóa một warning.
- [ ] Hệ thống giám sát hoạt động ngay cả khi mobile offline hoặc không nhận push.
- [ ] Event handling tránh duplicate alerts/revoke loops và có test risk false positives.

### 20.2. Backend sessions và tokens

- [ ] Session ID opaque và owner/device binding được quản đúng scope.
- [ ] Authorized revoke endpoint kiểm danh tính/ownership/step-up khi cần.
- [ ] Revoke idempotent, atomic session/family state, có audit receipt.
- [ ] Refresh-token rotation có atomic consume, replay detection và concurrency policy.
- [ ] Token verifier records không lưu raw refresh tokens dưới dạng có thể dùng để auth.
- [ ] Không cấp access/refresh mới từ session/family revoked.
- [ ] JWT validators kiểm `iss`/`aud`/`alg`/`exp`/`nbf` và session/revocation requirements.
- [ ] Gateway/Notes/Attachment/Sync/Realtime có revocation enforcement tương thích với SLO.
- [ ] External side effects/capability URLs/background jobs được kiểm khi revoke.
- [ ] Session store/cache outage không mặc định fail-open cho protected operations.
- [ ] In-flight mutation có commit-time fence hoặc control tương đương theo threat model.
- [ ] Security events không bị dùng để tự authorize request mới.

### 20.3. Signing key, secrets và supply chain

- [ ] Phân biệt public JWK với private signing key; không xoay khẩn vô cớ.
- [ ] Có normal key rotation: publish public JWK trước, sign mới, retire theo token lifetime.
- [ ] Có emergency compromised-key playbook: reject old key kịp thời, kiểm mọi verifier.
- [ ] JWKS caches/regions có cơ chế invalidation và audit propagation lag.
- [ ] Verifier không trust `jku/x5u` ngoài policy hoặc accept `alg=none`.
- [ ] Có kiểm KMS/HSM/IdP access: actor từng có quyền đọc/ký/sửa JWKS.
- [ ] API secrets được rotate/restrict theo vendor, không commit vào repo/app.
- [ ] Client-embedded keys không được dùng làm server secret hoặc chứng minh user identity.
- [ ] Android Play App Signing/upload key và iOS distribution credentials có playbook riêng.
- [ ] CI secrets, signing keys, publishing access dùng least privilege và có incident audit.
- [ ] Push credentials được bảo vệ nhưng push không dùng làm quyết định auth.

### 20.4. Android client

- [ ] Mọi request/worker đi qua credential repository chung và single-flight refresh.
- [ ] Confirmed revoke đưa state vào ReauthRequired trước khi cleanup chậm.
- [ ] Kotlin StateFlow/Compose không reset session do một lỗi mạng tạm thời.
- [ ] WorkManager không giữ raw refresh token trong `Data`/serialized job params.
- [ ] Android Keystore-backed token storage có backup/reinstall/recovery policy.
- [ ] Room local drafts/outbox/caches partition theo account, xử lý encryption retention rõ.
- [ ] Old A callback không ghi state B; DB commit có owner/generation fence.
- [ ] Reauth cùng A resume/reconcile outbox đúng operation ID và idempotency.
- [ ] Android offline khi revoke vẫn bị backend chặn khi reconnect; không phụ thuộc FCM.
- [ ] Cảnh báo/ticket không chứa Logcat auth headers, crash reports hoặc raw data.
- [ ] UI hỗ trợ TalkBack, font lớn, bàn phím và không lặp security dialogs khi recompose.

### 20.5. iOS client

- [ ] Keychain credentials có service/account/access group scope và xóa đúng mục.
- [ ] Access-control/Data Protection phù hợp background requirements và privacy.
- [ ] SessionGate actor giữ owner/sid/generation, guard sau `await` và tại store commit.
- [ ] Background URLSession tasks/callbacks của A không ghi vào B sau logout.
- [ ] SwiftUI state phân biệt offline/expired/revoked, có reauth route đáng tin.
- [ ] Keychain wipe không bị hiểu là backend revoke; backend kiểm độc lập.
- [ ] Device key reset/re-enrollment có recovery policy, không fallback thiếu auth.
- [ ] App không tin payload push để tự đổi credential/owner khi chưa xác minh.
- [ ] Offline drafts được giữ hoặc xóa đúng policy, không bị clear vì 503.
- [ ] iOS device test khác simulator test được ghi rõ phạm vi/khả năng nền.

### 20.6. Người dùng, hỗ trợ và privacy

- [ ] Người dùng có thể báo mất thiết bị và revoke session qua một kênh trusted.
- [ ] Hỗ trợ không bao giờ yêu cầu gửi raw password/OTP/recovery code.
- [ ] Security notifications không chứa token/private URLs/thông tin tài khoản người khác.
- [ ] Có đường khôi phục khi mất MFA device, nhưng recovery có step-up/anti-abuse.
- [ ] User có thể hiểu local-saved vs server-synced vs quarantined.
- [ ] Không hứa remote wipe khi thiết bị offline và không có MDM quyền kiểm soát.
- [ ] Incident data processing/deletion/notification được review theo quy định áp dụng.
- [ ] Account A/B partition và truy cập incident listing được kiểm ở backend/client.
- [ ] Không lưu private user data thô vào dashboards hoặc tickets.

### 20.7. Đo, diễn tập và đóng incident

- [ ] Test revoke old session trên mọi API và các services/regions liên quan.
- [ ] Test refresh reuse, ACK loss, single-flight, revoke/cache invalidation races.
- [ ] Test key rotation normal vs emergency bằng **test-only keys**.
- [ ] Test Android WorkManager và iOS background URLSession trên thiết bị test khi cần.
- [ ] Test A→B late callback và offline outbox `op-042`.
- [ ] Đo revoke **effective latency** tại mỗi protected API, không chỉ DB timestamp.
- [ ] Ghi status `IRP-01…IRP-80` theo tầng, không đánh PASS những test chưa thực thi.
- [ ] Kết quả incident closure có evidence, residual risk/owner/deadline và postmortem.
- [ ] Không xóa event logs cần giữ làm evidence mà chưa review retention/legal hold.

## 21. Runbook quyết định nhanh theo loại sự cố

### 21.1. Bảng “cần làm ngay”

| Bằng chứng | Phạm vi xử lý tối thiểu | Không nên làm |
|---|---|---|
| Một thiết bị mất, session đã xác minh | Revoke SID/device/family, kiểm protected APIs | Chờ push hoặc tuyên bố đã wipe |
| Refresh token reuse với evidence mạnh | Suspend/revoke family theo policy; step-up/recovery | Tự động phát token mới từ old consumed token |
| JWT access token bị lộ | Revoke SID/jti theo policy, kiểm all APIs | Chỉ xóa token khỏi app |
| Issuer private signing key bị lộ | Emergency rotate KMS/JWKS, reject compromised key | Giữ verify old key tới hết exp vô điều kiện |
| Public JWKS được xem bởi client | Không có private-key leak từ sự kiện này | Kích hoạt global logout chỉ vì public key |
| API secret vendor backend bị lộ | Revoke/rotate + update secret manager, audit misuse | Đưa secret mới vào Git hoặc ticket |
| Client-embedded API key bị copy | Limit scope/quota, thêm backend auth, rotate nếu cần | Gọi embedded key là private authentication |
| Android upload key/Apple distribution credential bị lộ | Store-specific/release security playbook | Dùng JWKS rotation hay user logout để “sửa” |
| HTTP 503/DNS lỗi | Xử lý availability/retry; giữ trạng thái unknown | Báo tài khoản đã bị chiếm |
| A→B callback hoặc outbox cũ | Owner/session fencing, quarantine op A | Gửi dữ liệu A bằng token B |

### 21.2. Tính cấp bách và trade-off

Khi sự cố có thể đang diễn ra, ưu tiên **ngăn truy cập trái phép** dù có thể phải buộc reauth nhiều users. Nhưng không dùng giải pháp phá hoại dữ liệu offline hoặc khóa mọi account từ một tín hiệu yếu khi có lựa chọn phòng thủ ít ảnh hưởng hơn. Quyết định nên dựa:

1. Khả năng credential còn có thể dùng được.
2. Phạm vi tài khoản/API/issuer/thiết bị bị ảnh hưởng.
3. Mức nhạy cảm của dữ liệu và các operations có thể thực hiện.
4. Độ chắc chắn của evidence, khả năng race lành tính.
5. Thời gian revoke có hiệu lực và xác minh.
6. User recovery/support và sự ảnh hưởng đến background/offline.

Phải ghi **ai quyết định, khi nào, vì sao và những tác động còn lại**.

### 21.3. Khi backend báo revoke nhưng app vẫn hiển thị “đang đăng nhập”

Điều tra:

- Client có nhận trusted API response hay vẫn offline?
- IdP SDK có callback khác override state ReauthRequired không?
- Android/Swift auth state có bị recreate/reset khi app foreground?
- Background worker có dùng stale token snapshot thay credential manager không?
- Session A response có bị đưa vào B sau account switch không?
- UI có theo dõi state từ repo hay giữ Boolean cache không?
- Có route navigation không nhận one-shot event/recompose đúng không?

Ngay cả khi UI sai, **backend vẫn phải từ chối** old credential. Fix cả backend enforcement lẫn UX, không coi UI cache bug là bằng chứng backend đã bị bypass.

### 21.4. Khi người dùng nói “Tôi bị đăng xuất nhưng không làm gì cả”

Kiểm risk decision:

- Có confirmed revoke do chính người dùng chọn trên thiết bị khác không?
- Có refresh race do foreground/worker song song không?
- Có network ACK loss hoặc IdP outage không?
- Có token expired nhưng app map thành security revoke sai không?
- Một signing key rotation emergency đã buộc toàn service reauth không?
- Có account recovery/credential changes được audit?

Tránh yêu cầu user gửi token/OTP để “debug”. Dùng audit refs, app build/device time và safe events, có thể khôi phục session sau step-up khi đúng policy. Nếu hệ thống tạo quá nhiều false positive, cải thiện detector và client concurrency thay vì bỏ hoàn toàn reuse detection.

### 21.5. Khi không thể xác nhận đã chặn toàn bộ services

Không tuyên bố incident resolved. Xác định:

- API/service nào chưa hỗ trợ revocation state, đang dùng local JWT verification only?
- JWKS/cache nào chưa invalidate key cũ?
- Có pre-signed URLs hay background jobs vượt qua session check?
- Có data replication/region disconnected không?
- Kết quả test nào chưa chạy vì thiếu quyền/hạ tầng?

Ghi residual risk chính xác, owner và target remediation. Với impact cao, có thể block affected operations cho tới khi verified. Đừng viết “100% contained” từ một test Notes API đơn lẻ.

## 22. Phản ứng sự cố trong ứng dụng đa nền tảng

### 22.1. Chia sẻ domain rules, không phớt lờ OS boundaries

Một app dùng Flutter, React Native hoặc Kotlin Multiplatform có thể chia sẻ:

- Domain outcomes: `AUTH_ACTIVE` / `REAUTH_REQUIRED` / `NETWORK_UNKNOWN`.
- Session/owner/operation identifiers và nguyên tắc stale-generation fencing.
- Typed API contract: `SESSION_REVOKED`, expired, forbidden, temporary failure.
- Outbox idempotency, owner partition, privacy-safe logging.
- Test fixtures, fake IdP/backend và incident monitoring.

Nhưng storage, background scheduler và UI callbacks khác:

| Chức năng | Android native | iOS native | Framework đa nền tảng |
|---|---|---|---|
| Secure credential storage | Android Keystore + app/library persistence | Keychain/Secure Enclave policies | Plugin bridge tới OS API, cần security review |
| Background tasks | WorkManager/OS-managed jobs | BGTaskScheduler/background URLSession | Native plugins và OS constraints vẫn áp dụng |
| Session state | Kotlin Flow/ViewModel | Swift actor/Observable state | Shared state phải đồng bộ với native runtime |
| App lifecycle | Activity/process recreation | Scene/App lifecycle/background session | Framework events không thay server enforcement |
| Local store | Room/SQLite/file sandbox | SwiftData/Core Data/SQLite/file protection | Shared DB plugins vẫn cần owner transaction fence |
| Push | FCM/OS notification | APNs/OS notification | Plugin events không thay session truth |
| Device integrity | Android Play Integrity/Keystore attestation | App Attest/DeviceCheck khi phù hợp | Dùng APIs native, không thể xác thực user chỉ bằng plugin |

**Đừng coi một JavaScript/Dart boolean `loggedOut=true` là toàn bộ containment.** Native modules/workers có thể tiếp tục chạy sau khi UI framework đổi state; server-side session revoke vẫn là bắt buộc.

### 22.2. Đường rò thứ hai: plugins và SDKs

Một plugin analytics/crash có thể nhận:

- Bearer token trong exception messages/log breadcrumbs.
- Deep link chứa authorization code hoặc signed URL.
- Raw response body của endpoint lỗi.
- Tên file/ảnh/EXIF hay location.
- Account owner identifier dùng để correlate events.

Khi xảy ra lộ credential, phải rà **cả native modules, SDKs và framework layer**. Bản vá ở Kotlin/Swift chỉ xóa log trong một layer nhưng Javascript bridge vẫn gửi raw token có thể chưa đủ. Mọi remediation phải được test bằng synthetic data trên Android và iOS thực theo phạm vi.

### 22.3. Release cadence và người dùng chưa update

App đa nền tảng không tự cài bản vá ngay cho mọi thiết bị. Khi một SDK trên client bị rò token, backend revoke/restrict credentials có thể giảm rủi ro cho **những phiên cũ** trước khi người dùng tải app mới. Cần:

1. Xác định app versions/OS/plugin versions affected.
2. Chặn/giới hạn credential issuance cho build bị compromise nếu khả thi và phù hợp policy.
3. Đưa app update có kiểm soát, staged rollout, theo dõi crash/login regressions.
4. Thông báo đúng người dùng cần reauth hoặc cập nhật app.
5. Không phụ thuộc mobile release để vá một private server signing key bị lộ.
6. Không hạ TLS/server authorization cho client cũ chưa update.

Một remote feature flag có thể giảm phạm vi nhưng không xóa code/secret đã được đóng gói; cần đánh giá reachability thật.

## 23. Câu hỏi tự kiểm tra

1. Vì sao xóa token trong Keychain/Keystore không tự thu hồi bản token đã bị sao chép?
2. Session, access token và refresh-token family khác nhau thế nào?
3. Trong tình huống `acct-A`, tại sao revoke `S-A1` không nhất thiết phải revoke `S-I1`?
4. Khi nào nên thu hồi toàn bộ sessions của một tài khoản thay vì một thiết bị?
5. Vì sao JWT có chữ ký hợp lệ và chưa hết hạn vẫn có thể phải bị từ chối?
6. Backend cần làm gì để revoke có hiệu lực trên Notes, Attachment, Sync và WebSocket?
7. Vì sao một pre-signed download URL có thể vẫn truy cập được sau khi session bị revoke?
8. Revoke `sid` idempotent nghĩa là gì?
9. Backend cần xác minh gì trước khi cho user A revoke một session?
10. Vì sao token family records không nên lưu raw refresh token?
11. Refresh-token rotation hoạt động thế nào với RT-A1-07 → RT-A1-08?
12. Một request dùng lại RT-A1-07 có chắc chứng minh bị đánh cắp không?
13. Mất ACK sau một refresh có thể gây false-positive reuse ra sao?
14. Android foreground và WorkManager phải dùng cơ chế nào để tránh refresh song song?
15. Vì sao server không nên trả RT-A1-08 cho bất kỳ ai gửi lại RT-A1-07 trong khoảng grace tùy ý?
16. Một access token `exp` còn 10 phút tạo rủi ro gì nếu gateway không kiểm revoke state?
17. Với mutation bắt đầu trước revoke và commit sau revoke, tại sao cần commit-time fence?
18. Cache auth 60 giây có thể làm hỏng “revoke tức thì” như thế nào?
19. Public JWKS khác private JWT signing key như thế nào?
20. Rotation bình thường khác emergency compromised-key rotation ở điểm giữ/chặn khóa cũ?
21. Vì sao publish public JWK mới trước khi bắt đầu ký token bằng key mới quan trọng?
22. Verifier nên xử lý `kid`, `alg`, `iss` và `aud` thế nào?
23. Vì sao không được fetch/trust URL trong JWT header một cách tùy ý?
24. Nếu KMS/CI identity vẫn bị compromise, xoay signing key mới đã đủ chưa?
25. Client-embedded API key tại sao không thể dùng để thay user authentication?
26. Android upload key và app signing key có cùng vai trò không?
27. Khi iOS distribution certificate bị nghi lộ, có phải logout mọi user mới giải quyết không?
28. Device private key non-exportable có bảo đảm không thể bị lạm dụng trên thiết bị đã bị kiểm soát không?
29. Push FCM/APNs có đảm bảo thiết bị offline sẽ xóa token ngay không?
30. Khi client nhận DNS failure hay HTTP 503, tại sao không nên hiển thị “bạn bị hack”?
31. Kotlin `SessionStamp(owner,sid,generation)` và Swift `LoginStamp` giúp tránh race nào?
32. Vì sao `isCurrent()` rồi `await databaseCommit()` có thể vẫn là TOCTOU?
33. Một callback A về sau khi B login phải xử lý ra sao trong UI, DB và backend?
34. Vì sao WorkManager `Result.success()` không đồng nghĩa `op-042` đã được SYNCED?
35. Khi nào có thể giữ offline drafts sau revoke và khi nào phải wipe theo security policy?
36. Vì sao remote wipe không thể được bảo đảm nếu thiết bị đã mất đang offline?
37. Keychain `SecItemDelete` cần định danh service/account như thế nào để không xóa token B?
38. Security notification có nên đưa token/OTP hoặc raw IP/location lên lockscreen không?
39. Bằng chứng nào cho thấy tất cả protected APIs đã ngừng chấp nhận `S-A1`?
40. Vì sao kết quả Kotlin/Swift unit test PASS không đủ chứng minh backend/JWKS/Keychain trên thiết bị thật?
41. Với timeline `T0+15s` revoke commit và `T0+35s` Sync reject, độ trễ từ commit là bao nhiêu?
42. Làm sao phân biệt một detector false positive với một lần credential compromise có evidence mạnh?
43. Nếu incident chỉ có IP thay đổi do VPN/roaming, có nên khóa tất cả sessions ngay không?
44. Để tránh phishing, người dùng nên tìm Security Center qua kênh nào?
45. Một postmortem đủ tốt cần giải thích những control gaps nào và ai chịu trách nhiệm khắc phục?

## 24. Kết luận: phối hợp backend, thiết bị và con người

Thiết kế phản ứng khi phát hiện **phiên bị lạm dụng hoặc khóa bị lộ** không phải một hàm `logout()`, một lần đổi mật khẩu hay một màn hình cảnh báo. Đó là chuỗi quyết định có bằng chứng:

```text
DETECT:
  credential exposure, suspicious reuse, user-reported loss
      |
      v
CLASSIFY:
  session token? refresh family? issuer signing key?
  client API key? CI/store key? device binding?
      |
      v
CONTAIN AT SERVER:
  authorized session/family revoke and protected API fences
  emergency key rejection or scoped secret restriction
      |
      v
COORDINATE MOBILE:
  stop stale credentials/workers
  protect owner-specific offline drafts/cache
  reject late callbacks and require trusted reauth
      |
      v
VERIFY AND RECOVER:
  all APIs/regions/versions, actual devices,
  user support, postmortem, ongoing monitoring
```

Trong tình huống `INC-DEMO-042`, thu hồi Android `S-A1` **không phụ thuộc** push có tới máy mất hay không; iPhone `S-I1` có thể được giữ nếu chỉ revoke một thiết bị; refresh-token reuse là cảnh báo phải phân tích race/ACK loss; JWT có `exp` còn hạn vẫn phải bị từ chối theo session revoke; sự cố private issuer signing key có blast radius **khác hoàn toàn** với một refresh token riêng. Ghi chú `NOTE-042/op-042` phải được giữ hoặc xử lý theo policy hợp lệ, không gửi bằng token B hoặc đánh đã đồng bộ khi chưa có receipt. Các mốc 15/20/35 giây chỉ là **bài toán synthetic**, không phải số đo thật.

Với **Android**, sử dụng credential manager/Keystore, owner-aware Room/outbox, WorkManager và `SessionStamp` để giảm race; với **iOS**, sử dụng Keychain, Swift actor/URLSession và owner/generation fencing. Cả hai vẫn phụ thuộc vào **server-side revoke, backend authorization, incident governance và kiểm chứng đầy đủ**. Nếu một trong các tầng chưa chạy test, báo **NOT_RUN/BLOCKED**, không gọi hệ thống đã an toàn chỉ vì state machine source code nhìn đúng.

**Nguyên tắc cuối:** ngăn quyền trái phép ở ranh giới đáng tin, bảo vệ chứng cứ và dữ liệu người dùng, xoay đúng **loại** khóa, thông báo minh bạch, và chỉ kết luận sự cố đã được khống chế khi có bằng chứng thực tế từ các điểm thực thi quyền truy cập trên Android, iOS và backend.

