# Alert đăng nhập bất thường: phát hiện và phản ứng với hành vi đáng ngờ

## 1. Mục tiêu của alert đăng nhập bất thường

Password hashing bảo vệ **password verifier đã lưu** trước nguy cơ dò đoán ngoại tuyến. Argon2id, bcrypt, scrypt và PBKDF2 với salt riêng cùng work factor phù hợp làm tăng chi phí cho mỗi lần thử mật khẩu ứng viên. Tuy nhiên, KDF không ngăn mọi cuộc tấn công vào endpoint đăng nhập:

- **Brute force:** thử nhiều mật khẩu vào một tài khoản.
- **Password spraying:** thử một vài mật khẩu phổ biến trên nhiều tài khoản.
- **Credential stuffing:** dùng cặp username/password đã lộ ở dịch vụ khác.
- **Distributed guessing:** phân tán request qua nhiều IP, thiết bị hoặc mạng để né giới hạn đơn giản.
- **Account takeover:** có đăng nhập thành công từ bối cảnh lạ, sau đó đổi password, MFA hoặc recovery channel.
- **MFA fatigue:** tạo nhiều yêu cầu xác thực để người dùng mệt mỏi và chấp thuận nhầm.

**Alert đăng nhập bất thường** là cơ chế thu thập sự kiện xác thực, phân tích mẫu hành vi theo thời gian và báo cho đội vận hành khi có dấu hiệu cần điều tra hoặc phản ứng. Mục tiêu không phải cảnh báo mọi lần nhập sai; mục tiêu là phát hiện **mẫu có ý nghĩa**, đủ sớm để giảm nguy cơ chiếm tài khoản mà không làm gián đoạn người dùng hợp lệ.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, log và telemetry hỗ trợ bảo vệ luồng đăng nhập, nâng cấp hash và xử lý lỗi KDF. Nhưng log cũng có thể trở thành nguồn rò rỉ password nếu ghi request body, token hoặc verifier. Một hệ thống alert tốt phải:

1. Quan sát được hành vi xác thực ở mức đủ để phát hiện tấn công.
2. **Không ghi password plaintext, password hash đầy đủ, salt, pepper hay token bí mật.**
3. Phân biệt **password sai** với **lỗi KDF, database hoặc hạ tầng**.
4. Kết hợp rate limit, MFA/step-up, session revocation và quy trình phản ứng.
5. Đo false positive, quyền riêng tư, retention và khả năng vận hành.

> **Nguyên tắc:** Log **sự kiện và kết quả**, không log **bí mật được dùng để tạo kết quả**. Một alert tốt dựa trên nhiều tín hiệu và bối cảnh, không kết luận chiếm tài khoản chỉ từ một IP hoặc một lần nhập sai.

## 2. Phân biệt log, metric, trace và alert

| Loại | Trả lời câu hỏi | Ví dụ trong đăng nhập |
| --- | --- | --- |
| **Log / event** | Điều gì đã xảy ra trong một lần xử lý? | Login thất bại, KDF verify thành công, MFA bị từ chối |
| **Metric** | Hành vi xảy ra bao nhiêu lần, có xu hướng gì? | Số lần login thất bại/phút, tỷ lệ thành công, p95 KDF |
| **Trace** | Request đi qua thành phần nào, tốn thời gian ở đâu? | Gateway → auth API → DB lookup → KDF → session service |
| **Alert** | Khi nào cần người hoặc hệ thống phản ứng? | Password spraying tăng bất thường trong 10 phút |
| **Audit record** | Ai/workload nào thực hiện thay đổi nhạy cảm? | Password reset, MFA enrollment, session revoke |

Không nên dùng một loại thay cho tất cả:

- Metric tổng hợp không đủ để điều tra một account cụ thể.
- Log từng request có thể tạo cardinality và dữ liệu cá nhân quá lớn.
- Trace sampling có thể bỏ qua request hiếm nhưng quan trọng.
- Alert không phải audit trail đầy đủ.

Với sự kiện **password reset, MFA change, credential update và session revoke**, cần audit record đáng tin cậy, retention phù hợp và cơ chế không làm mất sự kiện quan trọng khi telemetry pipeline quá tải.

## 3. Mô hình sự kiện từ request đến session

~~~mermaid
flowchart TD
    A["HTTPS login request"] --> B["Gateway: size check + rate limit"]
    B --> C["Auth API: resolve identifier"]
    C --> D["Credential lookup"]
    D --> E["Validate verifier format/cost"]
    E --> F["Argon2id/bcrypt/scrypt/PBKDF2 verify"]
    F --> G{"Password matches?"}
    G -->|"No"| H["auth.failure event"]
    G -->|"Yes"| I["Account state + MFA/risk checks"]
    I --> J{"Allowed?"}
    J -->|"No"| K["auth.challenge/reject event"]
    J -->|"Yes"| L["Session issuance"]
    L --> M["auth.success event"]
    H --> N["Metrics + detection rules"]
    K --> N
    M --> N
    E -. "Malformed/cost error" .-> O["credential.integrity event"]
    F -. "KDF/DB unavailable" .-> P["auth.dependency_error event"]
    O --> N
    P --> N
~~~

Một request có thể bị từ chối **trước khi KDF chạy** vì rate limit, input quá lớn hoặc account policy. Đừng ghi mọi trường hợp đó thành “password sai”: mật khẩu chưa được xác minh.

| Event outcome | Ý nghĩa |
| --- | --- |
| `invalid_credentials` | Verifier hợp lệ nhưng password không khớp, hoặc thông tin không đủ để xác thực theo policy |
| `rate_limited` | Request bị chặn trước khi chạy KDF |
| `input_rejected` | Request sai cấu trúc, kích thước hoặc encoding |
| `account_not_allowed` | Account state hoặc policy không cho cấp phiên |
| `mfa_required` / `mfa_failed` | Mật khẩu có thể đã đúng nhưng bước xác thực bổ sung chưa hoàn tất |
| `credential_integrity_error` | Verifier hỏng, format hoặc cost ngoài allowlist |
| `kdf_unavailable` | KDF không thể hoàn tất đáng tin cậy |
| `dependency_unavailable` | DB, session store hoặc risk engine gặp lỗi |
| `authenticated` | Các bước bắt buộc hoàn tất và ứng dụng chấp nhận xác thực |

**Không gộp KDF error vào invalid password** trong telemetry nội bộ. Nếu thư viện không thể xác minh, hệ thống phải fail closed; lỗi đó cần alert vận hành, không được tính như một lần người dùng gõ sai thông thường.

## 4. Dấu hiệu đăng nhập bất thường cần theo dõi

Một tín hiệu đơn lẻ hiếm khi đủ kết luận. Nên kết hợp **tần suất, phạm vi tài khoản, phân bố nguồn, thời gian, thiết bị và kết quả xác thực**.

| Mẫu hành vi | Dấu hiệu quan sát | Có thể gợi ý |
| --- | --- | --- |
| **Brute force nhắm một account** | Nhiều lần thất bại cho cùng account trong cửa sổ ngắn | Thử mật khẩu liên tục |
| **Password spraying** | Một nguồn thử ít password trên nhiều account | Né giới hạn chỉ theo account |
| **Credential stuffing** | Nhiều login thất bại hoặc thành công theo danh sách account phân tán | Dùng cặp credential bị lộ |
| **Distributed guessing** | Một account bị thử từ nhiều IP/ASN/thiết bị | Phân tán nguồn để né IP rate limit |
| **Success after failures** | Chuỗi thất bại rồi thành công trong cùng account hoặc cụm nguồn | Có thể đã đoán đúng hoặc credential hợp lệ bị dùng |
| **New device/context** | Login thành công từ thiết bị/bối cảnh ít gặp | Có thể là người dùng đi du lịch hoặc account takeover |
| **Unusual ASN/network** | Đột ngột xuất hiện mạng hosting/proxy/VPN không quen | Cần xem cùng tín hiệu khác; VPN hợp lệ cũng phổ biến |
| **Impossible travel / velocity** | Vị trí suy ra thay đổi nhanh bất khả thi theo mô hình | Có thể là chia sẻ/chiếm credential; geolocation có sai số |
| **MFA fatigue** | Nhiều challenge bị từ chối/hết hạn rồi có lần được chấp nhận | Người dùng bị làm phiền để bấm chấp thuận |
| **Password reset then login** | Reset, đổi MFA hoặc recovery channel rồi login từ context mới | Có thể là takeover hoặc thay đổi hợp lệ |
| **Dormant account wakes up** | Account lâu không hoạt động bỗng login, đổi thông tin nhạy cảm | Cần risk check theo loại account |
| **Session anomaly** | Refresh token replay, nhiều thiết bị mới, session context khác | Có thể lộ token hoặc thiết bị |
| **Auth service degradation** | KDF exception, OOM, DB timeout, latency tăng trên nhiều account | Sự cố vận hành hoặc DoS, không nhất thiết credential attack |

### Tín hiệu liên quan password KDF

Không cần ghi full verifier để phát hiện bất thường. Có thể theo dõi **scheme family và cost bucket ở dạng metric tổng hợp**, cùng:

- p50/p95/p99 thời gian verify theo scheme/cost bucket.
- Tỷ lệ `needs_rehash` và số login chạy **verify cũ + hash mới**.
- Số lỗi malformed verifier, cost ngoài allowlist hoặc unsupported scheme.
- Số KDF đồng thời, queue wait, CPU/RAM và OOM.
- Tỷ lệ verify mismatch so với dependency/KDF errors.

Nếu KDF errors tăng đồng loạt trên nhiều account, hãy điều tra **dependency, DB, deployment hoặc quá tải** trước khi kết luận người dùng nhập sai hàng loạt.

## 5. Event schema tối thiểu và an toàn

Một event login có thể ghi:

~~~json
{
  "event_name": "auth.login.failure",
  "event_version": 1,
  "occurred_at": "2026-11-29T10:30:00Z",
  "request_id": "req_7c2f1a",
  "service": "identity-api",
  "environment": "production",
  "outcome": "invalid_credentials",
  "account_ref": "hmac:v3:8d3b...",
  "source_ref": "hmac:v2:5ac1...",
  "source_network_class": "residential",
  "device_trust": "unknown",
  "mfa_state": "not_reached",
  "risk_signals": ["failure_burst"],
  "latency_ms": 184
}
~~~

Đây là **schema minh họa**, không phải tiêu chuẩn bắt buộc. `account_ref` và `source_ref` là pseudonymous reference, không phải hash password. Nếu cần liên kết sự kiện, tạo chúng bằng cơ chế phù hợp và quản lý key riêng.

| Field | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `event_name` | Loại sự kiện có version | Dùng danh mục thống nhất |
| `occurred_at` | Thời gian UTC | Đồng bộ clock của node |
| `request_id` / `trace_id` | Correlation | Không chứa email/token |
| `service` / `environment` | Nguồn tạo event | Tách dev/staging/prod |
| `outcome` | Kết quả xác thực | Phân biệt mismatch/rate limit/KDF error |
| `account_ref` | Định danh pseudonymous | HMAC bằng key dành riêng cho telemetry |
| `source_ref` | Nguồn mạng pseudonymous | IP là dữ liệu nhạy cảm; hạn chế retention |
| `device_trust` | Nhóm độ tin cậy thiết bị | Tránh fingerprinting quá mức |
| `mfa_state` | Trạng thái MFA | Không ghi seed, OTP hoặc recovery code |
| `risk_signals` | Tín hiệu đã phát hiện | Danh mục hữu hạn, không free-form secret |
| `latency_ms` | Thời gian xử lý | Có thể dùng metric nếu không cần event chi tiết |
| `correlation_group` | Cụm điều tra/alert ID | Dùng ID ngẫu nhiên |

Không phải mọi field đều cần có ở mọi event. **Data minimization** là chỉ ghi thông tin cần cho mục tiêu cụ thể, không thu thập toàn bộ request “để sau này có thể hữu ích”.

## 6. Dữ liệu không được ghi vào log/telemetry

Các dữ liệu sau không nên xuất hiện trong log thường, metric label, trace attribute, crash report hoặc alert payload:

| Không ghi | Vì sao |
| --- | --- |
| **Password plaintext** | Bí mật đăng nhập trực tiếp; log có thể tồn tại lâu và có nhiều bản sao |
| **Normalized password / UTF-8 bytes** | Vẫn là password có thể dùng đăng nhập |
| **Full encoded password verifier** | Có thể bị dùng để dò đoán offline; chứa salt/cost/tag |
| **Derived key hoặc digest password** | Có thể trở thành verifier hoặc thông tin hữu ích cho tấn công |
| **Pepper, HMAC key, KMS secret** | Bí mật hệ thống; có thể làm mất lớp bảo vệ bổ sung |
| **Reset token thô** | Bearer secret cho phép thay password |
| **Session/access/refresh token** | Có thể cho phép truy cập tài khoản |
| **MFA seed, OTP, recovery code** | Có thể vượt qua yếu tố xác thực bổ sung |
| **Authorization/Cookie header** | Thường chứa token/session |
| **Toàn bộ request/response body** | Có thể chứa password, token hoặc dữ liệu cá nhân |
| **Raw exception không rà soát** | Message/stack/params có thể chứa secret hoặc query data |

### Có nên log email/username?

Không mặc định. Email và username có thể là dữ liệu cá nhân, đồng thời bị dùng để liệt kê tài khoản. Nếu cần tương quan sự kiện:

- Dùng **pseudonymous identifier** tạo bằng HMAC với key dành riêng cho telemetry.
- Chỉ role điều tra được ủy quyền mới có thể ánh xạ reference về account, nếu thật sự cần.
- Đặt thời hạn lưu và lịch xoay key; cân nhắc mất khả năng tương quan khi key được xoay.
- Không dùng SHA-256(email) không khóa làm pseudonym nếu identifier dễ đoán; attacker có thể tạo bảng tra ngược.

**Pseudonymization không phải anonymization tuyệt đối.** Nếu có thể liên kết về một người bằng key hoặc dữ liệu khác, vẫn cần xử lý theo chính sách dữ liệu cá nhân.

## 7. Pseudonym hóa account và source IP

Một cách tạo reference tương quan là HMAC:

~~~python
import hashlib
import hmac


def telemetry_ref(key: bytes, namespace: str, value: str) -> str:
    message = (namespace + ":" + value).encode("utf-8")
    digest = hmac.new(key, message, hashlib.sha256).hexdigest()
    return digest[:32]


# Key lấy từ secret manager/KMS; không hardcode trong source.
# Dùng key riêng cho telemetry; không tái sử dụng password pepper.
# Không ghi input value hoặc key ra log.
account_ref = telemetry_ref(
    telemetry_key, "account", internal_account_id
)
source_ref = telemetry_ref(
    telemetry_key, "source", normalized_client_ip
)
~~~

Đoạn mã chỉ minh họa ý tưởng; production cần xử lý **key rotation, namespace, tenant scope, encoding, IP normalization và quyền truy cập**. Không dùng lại pepper của password KDF hoặc key ký session cho mục đích này.

Một key giữ quá lâu làm reference liên kết được dữ liệu trong thời gian dài; key xoay quá thường xuyên lại làm mất khả năng phát hiện mẫu dài hạn. Chọn **rotation window theo mục tiêu điều tra và retention**, lưu key trong secret manager và phân quyền riêng.

### IP và thiết bị

- IP có thể thay đổi, được chia sẻ qua NAT, proxy hoặc mạng di động; không coi một IP là một người.
- Geolocation chỉ là ước lượng; VPN, roaming và carrier NAT tạo false positive.
- Device fingerprint có thể xâm phạm quyền riêng tư và dễ thay đổi; ưu tiên tín hiệu thiết bị đã được ứng dụng tin cậy quản lý.
- Nếu lưu IP đầy đủ vì nhu cầu điều tra, cần purpose, access control, retention và audit rõ ràng.

## 8. Metrics cho login và password KDF

| Metric khái niệm | Nhãn an toàn gợi ý | Cách sử dụng |
| --- | --- | --- |
| `auth_login_attempts_total` | outcome, service, environment | Tổng login được xử lý |
| `auth_login_failures_total` | failure_class, service | Tách mismatch khỏi rate limit và lỗi hạ tầng |
| `auth_login_success_total` | service, environment, auth_method | Xu hướng thành công |
| `auth_rate_limited_total` | limiter_scope, service | Theo dõi chặn trước KDF |
| `auth_mfa_challenges_total` | outcome, factor_type | Theo dõi challenge và MFA fatigue |
| `password_kdf_duration_seconds` | scheme_family, operation | Histogram latency hash/verify |
| `password_kdf_errors_total` | error_class, scheme_family | Phát hiện lỗi dependency/integrity |
| `password_rehash_total` | source_scheme, target_scheme, result | Tiến độ nâng cấp |
| `password_rehash_needed` | scheme_family, cost_bucket | Số record cần nâng ở dạng tổng hợp |
| `auth_active_kdf_operations` | service, pool | Số phép KDF đang chạy |
| `auth_dependency_errors_total` | dependency, error_class | DB/session/secret manager |
| `auth_session_revocations_total` | reason, result | Theo dõi thu hồi phiên |

### Cardinality: không đưa account ID vào metric label

Đừng tạo metric label bằng email, user ID, IP hoặc device ID. Điều đó tạo **cardinality rất cao**, làm metric backend tốn bộ nhớ, truy vấn chậm và biến nơi lưu metric thành kho dữ liệu cá nhân.

Dùng label có **tập giá trị hữu hạn** như `outcome=success|failure|rate_limited`, `scheme_family=argon2id|bcrypt|scrypt|pbkdf2` hoặc `error_class=malformed|unavailable|resource_limit`. Chi tiết theo account/source nên nằm trong event store có kiểm soát, không phải label metric.

## 9. Xây baseline trước khi đặt alert

Rule kiểu “5 lần thất bại thì alert” có thể phù hợp với một sản phẩm nhỏ nhưng gây ồn ở dịch vụ lớn, hoặc bỏ sót bot phân tán. Cần hiểu hành vi bình thường:

- Tỷ lệ login success/failure theo giờ và ngày.
- Mẫu theo tenant, khu vực, loại tài khoản và phương thức xác thực.
- Khác biệt giữa giờ cao điểm, chiến dịch hoặc đợt phát hành.
- Lưu lượng từ mạng di động, NAT doanh nghiệp, VPN và provider hợp lệ.
- Số tài khoản người dùng thật thường đăng nhập từ một nguồn mạng.
- Tỷ lệ password reset, MFA challenge và login từ thiết bị mới.
- Tỷ lệ lỗi KDF/DB trong điều kiện bình thường.

| Kiểu baseline | Ưu điểm | Rủi ro |
| --- | --- | --- |
| **Ngưỡng tĩnh** | Dễ hiểu, kiểm thử và audit | Có thể không phù hợp khi lưu lượng thay đổi |
| **Ngưỡng theo baseline** | Nhận ra độ lệch so với hành vi trước | Baseline có thể bị đầu độc |
| **Risk score nhiều tín hiệu** | Có thể phân biệt bối cảnh | Khó giải thích nếu model không minh bạch |
| **Rule kết hợp** | Bắt mẫu đã biết, dễ review | Cần owner và lịch rà soát |

Baseline nên đánh dấu hoặc loại trừ các giai đoạn incident, tránh để một cuộc tấn công kéo dài trở thành chuẩn mới. Thay đổi ngưỡng cần có version, người duyệt và khả năng rollback.

## 10. Alert password spraying

**Password spraying** thường thử một hoặc vài mật khẩu phổ biến trên nhiều tài khoản thay vì thử hàng trăm mật khẩu vào một account. Rule chỉ nhìn thất bại trên cùng user có thể bỏ sót.

Tín hiệu:

- Một source hoặc cụm source thử **nhiều account_ref khác nhau** trong cửa sổ ngắn.
- Số lần thất bại trên mỗi account có thể thấp.
- Tỷ lệ lỗi trên nhiều account tăng so với baseline.
- Có thể có một vài lần thành công xen giữa thất bại.

Pseudo-rule minh họa:

~~~sql
-- PSEUDOSQL: điều chỉnh theo schema, SIEM và cửa sổ thực tế.
SELECT
    source_ref,
    COUNT(*) AS attempts,
    COUNT(DISTINCT account_ref) AS distinct_accounts,
    SUM(CASE WHEN outcome = 'invalid_credentials' THEN 1 ELSE 0 END)
        AS failures
FROM auth_events
WHERE occurred_at >= CURRENT_TIMESTAMP - INTERVAL '10 minutes'
GROUP BY source_ref
HAVING COUNT(DISTINCT account_ref) >= 20
   AND SUM(CASE WHEN outcome = 'invalid_credentials' THEN 1 ELSE 0 END) >= 20;
~~~

Các số **20 account / 10 phút** chỉ là ví dụ để giải thích logic, không phải ngưỡng phổ quát. Hiệu chỉnh theo lượng người dùng, NAT, proxy và baseline. Nếu chỉ có IP pseudonym, tấn công phân tán qua nhiều nguồn có thể không hiện ra trong rule đơn nguồn; cần phân tích nhiều chiều.

## 11. Alert brute force nhắm một account

Mẫu này thường có nhiều lần thất bại nhắm vào cùng account reference:

~~~sql
-- PSEUDOSQL: phát hiện burst thất bại trên cùng account.
SELECT
    account_ref,
    COUNT(*) AS failed_attempts,
    COUNT(DISTINCT source_ref) AS distinct_sources
FROM auth_events
WHERE occurred_at >= CURRENT_TIMESTAMP - INTERVAL '5 minutes'
  AND outcome = 'invalid_credentials'
GROUP BY account_ref
HAVING COUNT(*) >= 10;
~~~

Kết hợp thêm:

- Có nhiều source khác nhau hay chỉ một mạng?
- Có login thành công ngay sau burst thất bại không?
- Account có quyền cao hoặc dữ liệu nhạy cảm không?
- Các lần thất bại có cùng device context hay phân tán?
- Có sự kiện password reset hoặc MFA change ngay sau đó?

**Không tự động khóa vĩnh viễn account chỉ vì số lần thất bại đạt ngưỡng.** Attacker có thể cố tình gây lockout cho nạn nhân. Cân nhắc progressive delay, challenge, step-up hoặc giới hạn theo nguồn và account với cơ chế phục hồi an toàn.

## 12. Alert credential stuffing và tấn công phân tán

Credential stuffing có thể xuất hiện từ nhiều IP, thiết bị và vùng. Một nguồn IP đơn lẻ có thể không đạt ngưỡng.

Tín hiệu hữu ích:

1. Tỷ lệ login thất bại tăng đồng thời trên nhiều account.
2. Một số account có lần đăng nhập thành công từ nguồn/thiết bị ít gặp.
3. Nhiều account có pattern request tương tự hoặc automation signal giống nhau.
4. Login thành công sau chuỗi thất bại hoặc từ source có nhiều thất bại trên account khác.
5. Tỷ lệ password reset hoặc MFA challenge tăng theo sau.

~~~text
Window = 15 minutes

IF global_failed_login_rate > baseline_p99
AND distinct_account_refs > threshold
AND success_from_unfamiliar_context > baseline
THEN raise "possible_credential_stuffing"
AND attach source clusters, affected account refs, timeline
~~~

Rule nhiều chiều nên tránh phụ thuộc vào một IP. Với botnet, có thể cần **source network class, ASN, device trust, request cadence và threat intelligence**. Các trường này phải có nguồn đáng tin, mục đích sử dụng rõ và kiểm soát false positive.

## 13. Alert “thất bại rồi thành công”

Một lần login thành công sau nhiều lần sai có thể là người dùng nhớ lại mật khẩu. Nhưng nếu cùng lúc xuất hiện **source mới, device mới, ASN lạ hoặc MFA bất thường**, rủi ro tăng.

~~~text
For each account_ref:
  count failures in previous 30 minutes
  detect a successful login
  compare source_ref/device_trust with recent baseline

Raise risk if:
  failed_count >= configured_threshold
  AND successful_login = true
  AND context_is_unfamiliar = true
~~~

Alert nên chứa account reference pseudonymous, mốc thời gian burst thất bại/login thành công, số nguồn khác nhau, context mới/quen ở mức được phép, MFA state và session issuance result. Không đưa password, verifier, cookie hoặc token vào alert.

**Alert là thông tin điều tra**, không phải nơi gửi toàn bộ dữ liệu request.

## 14. Impossible travel, ASN và geolocation có giới hạn

Một account đăng nhập từ hai quốc gia cách xa nhau trong vài phút có thể gợi ý chia sẻ hoặc đánh cắp credential. Nhưng định vị IP không chính xác tuyệt đối:

- VPN có thể khiến IP ở quốc gia khác.
- Nhà mạng di động có thể định tuyến qua vùng khác.
- Corporate proxy hoặc egress NAT có thể tập trung lưu lượng.
- Geolocation database có thể cũ hoặc sai.
- Người dùng có thể dùng nhiều thiết bị hoặc roaming.

Vì vậy:

- Dùng **impossible travel như risk signal**, không phải bằng chứng độc lập.
- Xem xét độ chính xác và nguồn dữ liệu vị trí.
- Ưu tiên step-up/MFA hoặc xác nhận thiết bị hơn là khóa account ngay.
- Không lưu lịch sử vị trí chính xác lâu hơn nhu cầu điều tra.
- Cho phép người dùng báo “đó là tôi” qua kênh đã xác minh, không qua liên kết không tin cậy trong alert.

## 15. MFA fatigue và thay đổi credential sau login

Attacker có password hợp lệ hoặc session tạm thời có thể cố gây nhiều MFA prompt để người dùng chấp thuận. Một account bị takeover cũng có thể bị thay thông tin phục hồi.

| Event | Tín hiệu |
| --- | --- |
| `auth.mfa.challenge.created` | Nhiều challenge trong thời gian ngắn |
| `auth.mfa.challenge.denied` | Người dùng liên tục từ chối |
| `auth.mfa.challenge.expired` | Challenge hết hạn liên tục |
| `auth.mfa.challenge.approved` | Có lần approve sau burst bất thường |
| `credential.password.changed` | Password vừa được thay |
| `credential.reset.completed` | Reset đã hoàn tất |
| `auth.factor.enrolled` | Thêm factor mới |
| `auth.recovery_channel.changed` | Thay email/phone phục hồi |
| `auth.session.created` | Tạo session mới |

**Tín hiệu rủi ro cao** có thể là: password login thành công từ context lạ → nhiều MFA challenge → challenge được approve → đổi recovery channel hoặc thêm factor → tạo session. Hệ thống nên có step-up, thông báo bảo mật, thời gian chờ hoặc xác minh bổ sung cho thay đổi nhạy cảm.

Không log OTP, seed, recovery code hoặc raw factor secret. Chỉ ghi **loại factor, outcome và event ID**.

## 16. Alert cho lỗi KDF, malformed verifier và quá tải

Alert đăng nhập bất thường cũng cần phân biệt **tấn công credential** với **sự cố xử lý password**.

| Tín hiệu | Cách diễn giải ban đầu |
| --- | --- |
| `invalid_credentials` tăng, KDF latency ổn định | Có thể guessing/stuffing hoặc người dùng nhập sai |
| `rate_limited` tăng | Request vượt quota; có thể bot hoặc rule quá chặt |
| `credential_integrity_error` tăng | Verifier hỏng, migration bug, dữ liệu bị sửa hoặc format không hỗ trợ |
| `kdf_unavailable` tăng trên nhiều account | Native library, host, memory hoặc dependency lỗi |
| `db_unavailable` tăng | Sự cố database/network/connection pool |
| KDF duration p99 tăng nhưng attempt rate bình thường | Cost/config thay đổi, CPU contention hoặc hạ tầng suy giảm |
| `password_rehash` tăng đột biến | Rollout writer mới, migration hoặc bug needs-rehash |
| `session_store_error` tăng | Xác thực có thể đúng nhưng chưa thể cấp/revoke phiên an toàn |

### Không giải quyết KDF error bằng fail-open

Nếu Argon2id/bcrypt/scrypt/PBKDF2 không thể verify đáng tin cậy, **không cấp session**. Không fallback sang SHA-256 trực tiếp, không bỏ qua MFA và không coi dependency timeout là account không tồn tại.

Lỗi toàn hệ thống có thể cần alert mức dịch vụ và response 503 với backoff; lỗi riêng một verifier có thể cần response công khai chung để tránh account enumeration, đồng thời tạo alert nội bộ đã lọc secret.

## 17. Risk score: kết hợp nhiều tín hiệu

Một mô hình minh họa:

| Signal | Điểm minh họa |
| --- | ---: |
| Burst thất bại trên một account | +2 |
| Một nguồn thử nhiều account | +3 |
| Login thành công từ device trust mới | +2 |
| Success ngay sau burst thất bại | +2 |
| MFA challenge bị từ chối liên tục | +2 |
| Reset/factor change ngay sau login lạ | +4 |
| Nguồn có threat intelligence đáng tin | +3 |
| Device đã xác minh gần đây và MFA mạnh | -2 |

Các điểm chỉ minh họa **cách kết hợp**, không phải mô hình production đã thẩm định. Có thể phân mức:

- **Low:** ghi metric, không cần hành động.
- **Medium:** yêu cầu step-up hoặc challenge bổ sung.
- **High:** giới hạn request, xác minh ngoài băng đã đăng ký, tạm giữ thay đổi nhạy cảm hoặc thu hồi session có bằng chứng.
- **Critical:** kích hoạt incident response và phối hợp security/on-call.

### Không tự động chặn chỉ vì score cao

Risk engine có thể sai do VPN, NAT, roaming, thiết bị mới hoặc event đồng bộ trễ. Hành động nên tương ứng độ tin cậy:

- Chặn **nguồn request** trước KDF nếu có mẫu abuse rõ.
- Yêu cầu **MFA/step-up** khi password có thể đúng nhưng context lạ.
- Tạm giữ **thay đổi nhạy cảm** cho tới khi xác minh đủ.
- Thu hồi **session cụ thể** khi có bằng chứng replay/compromise và có quy trình khôi phục.
- Dùng account lockout thận trọng để không biến alert thành công cụ DoS.

## 18. Đặt ngưỡng alert: ví dụ cần hiệu chỉnh

| Rule | Cửa sổ ví dụ | Ngưỡng ví dụ | Phản ứng ban đầu |
| --- | --- | --- | --- |
| Nhiều lần sai cùng account | 5 phút | 10 lần | Medium; step-up/progressive delay |
| Một nguồn thử nhiều account | 10 phút | 20 account | High; source throttle/investigate |
| Một account từ nhiều nguồn | 15 phút | 5 source | Medium/High tùy baseline |
| Thất bại tăng toàn dịch vụ | 5 phút | Trên baseline p99 và đủ volume | High; kiểm tra stuffing/DoS |
| Success sau burst từ context lạ | 30 phút | 1 chuỗi đủ điều kiện | High; step-up/session review |
| MFA denied liên tiếp | 10 phút | 5 challenge | Medium/High; MFA fatigue check |
| KDF/dependency errors | 5 phút | Vượt error budget | Service alert; fail closed |

**Đây không phải cấu hình an toàn phổ quát.** Trước khi bật hành động tự động:

1. Chạy rule ở **monitor-only**.
2. Đo alert volume và false positive theo giờ/ngày/tenant.
3. Kiểm tra ảnh hưởng NAT, VPN, mạng di động và doanh nghiệp.
4. Chọn ngưỡng theo baseline, mức rủi ro account và năng lực đội phản ứng.
5. Đặt owner, version, change record và ngày review.
6. Có kill switch/rollback cho rule gây chặn nhầm diện rộng.

Không khóa tài khoản vô thời hạn chỉ theo một ngưỡng thất bại tĩnh.

## 19. Phân biệt rate limiting với alerting

| Cơ chế | Mục tiêu | Thời điểm |
| --- | --- | --- |
| **Rate limiting** | Bảo vệ tài nguyên và làm chậm hành vi lạm dụng | Trên request path, thường trước KDF |
| **Alerting** | Phát hiện mẫu, cung cấp bối cảnh và yêu cầu phản ứng | Sau khi event/metric được xử lý |
| **Account risk policy** | Quyết định step-up, challenge, hold hoặc revoke | Trước cấp session/thao tác nhạy cảm |
| **Incident response** | Điều tra, khoanh vùng, khắc phục và phục hồi | Khi rủi ro/ảnh hưởng vượt ngưỡng |

Không đợi SIEM phát alert rồi mới rate limit nếu request đang gây quá tải. Ngược lại, không cho rằng một request bị 429 đã chứng minh password sai hoặc account bị chiếm.

Rate limiter cần nhiều chiều:

- IP/source network từ proxy đáng tin.
- Pseudonymous account identifier, kể cả account không tồn tại.
- Cặp source-account.
- Tenant/global quota.
- Device/session risk nếu có cơ sở pháp lý và kỹ thuật.

Không tin `X-Forwarded-For` do client tự gửi nếu gateway chưa xác thực proxy chain; nếu không attacker có thể đổi IP label để né quota.

## 20. Telemetry pipeline: thu thập, truyền và lưu an toàn

~~~mermaid
flowchart LR
    A["Auth service"] --> B["Structured event builder"]
    B --> C["Redaction + schema validation"]
    C --> D["Durable event transport"]
    D --> E["Log/metrics platform"]
    E --> F["Correlation + detection rules"]
    F --> G["Alert routing / on-call"]
    G --> H["Incident case + response"]
    B -. "Secrets prohibited" .-> X["No password/token/hash in event"]
~~~

Các điểm cần kiểm soát:

1. Tạo event có cấu trúc thay vì nối chuỗi message tự do.
2. **Redact tại nguồn** trước khi event rời process; không đợi dashboard mới xóa password.
3. Validate schema và giới hạn độ dài field; ngăn log injection qua username/user-agent.
4. Dùng transport có xác thực, TLS và quyền publish/consume riêng.
5. Queue/collector cần retention, access control, encryption và retry/backpressure.
6. Alert routing dùng nhóm người nhận theo mức độ, không gửi full context nhạy cảm qua email/chat rộng.
7. Khi pipeline lỗi, giữ security event quan trọng bằng durable/outbox hoặc fallback an toàn; tránh chặn login vô hạn chỉ vì logging vendor tạm lỗi.

### Không sampling bừa security events

Trace thông thường có thể sampling để tiết kiệm chi phí, nhưng nếu sampling bỏ qua login failure hoặc reset event, hệ thống có thể mất dấu tấn công tần suất thấp. Có thể:

- Giữ **security audit events** theo chính sách không sampling hoặc sampling được kiểm soát.
- Sampling trace hiệu năng riêng, nhưng giữ correlation ID để nối với event bảo mật.
- Khi burst lớn, dùng metric/counter tổng hợp và giữ tập event đại diện có kiểm soát.
- Không để log flood làm sự kiện thật bị drop mà không có alert về pipeline saturation.

## 21. Correlation ID, trace và OpenTelemetry

Một request login có thể qua gateway, auth API, credential repository, KDF worker và session service. Correlation giúp điều tra latency hoặc lỗi giữa các tầng.

Nên truyền:

- Request ID/trace ID ngẫu nhiên, không nhúng email hoặc token.
- Service name, deployment version, environment.
- Operation name khái quát: `credential.lookup`, `password.verify`, `session.issue`.
- Outcome class và duration.
- Error category đã được lọc.

Không gắn vào span attribute:

- Password, password bytes, full verifier.
- Cookie, Authorization header, reset token.
- Raw request body.
- Email/username không có mục đích rõ.
- SQL bind parameters chứa credential.

### Auto-instrumentation có thể thu thập quá nhiều

Agent tracing có thể tự động capture HTTP header/body, SQL statement hoặc database parameters. Cần **kiểm tra cấu hình thực tế**, đặc biệt khi nâng phiên bản agent/framework. Redaction nên chạy trước export tới collector.

Nếu SQL statement được log, cần biết driver có đưa parameter vào log không. Không giả định “chỉ log query template” khi middleware khác có thể log parameter values.

## 22. Alert payload và routing cho người trực

Một alert hữu ích phải giúp người trực biết **điều gì xảy ra, mức độ, phạm vi, bằng chứng và hành động tiếp theo** mà không đưa secret vào thông báo.

~~~json
{
  "alert_id": "alrt_91a4",
  "rule_id": "AUTH-SPRAY-03",
  "severity": "high",
  "title": "Possible password spraying",
  "window": "10m",
  "source_cluster_ref": "srcgrp:v2:51af...",
  "distinct_account_count": 34,
  "failed_attempt_count": 61,
  "successful_attempt_count": 2,
  "first_seen": "2026-11-29T10:20:00Z",
  "last_seen": "2026-11-29T10:29:00Z",
  "recommended_actions": [
    "Review source cluster",
    "Check successful logins and MFA outcomes",
    "Apply approved throttling if confirmed"
  ]
}
~~~

Không đính kèm password, hash, token, email danh sách đầy đủ hoặc IP thô nếu alert channel không được phép xử lý chúng. Dùng link tới **hệ thống điều tra có kiểm soát quyền** để người có thẩm quyền xem chi tiết cần thiết.

| Severity | Ví dụ | Routing |
| --- | --- | --- |
| **Low / informational** | Một account có vài lần sai | Dashboard/metric, không cần đánh thức on-call |
| **Medium** | Burst theo account hoặc device lạ | Security queue, điều tra trong giờ trực |
| **High** | Spraying/stuffing có login thành công hoặc MFA fatigue | On-call security/identity, phản ứng nhanh |
| **Critical** | Nhiều account takeover, credential store bị truy cập trái phép | Incident commander, security, platform và nhóm liên quan |

Mức độ dựa trên **ảnh hưởng và độ tin cậy tín hiệu**, không chỉ số lần thất bại. DB outage toàn hệ thống có thể là incident availability nhưng không phải credential compromise.

## 23. Phản ứng khi alert được kích hoạt

Playbook cơ bản:

1. **Xác nhận tín hiệu:** rule nào kích hoạt, dữ liệu đủ không, pipeline có trễ/lỗi không?
2. **Khoanh vùng:** một account, nhiều account, một source cluster hay toàn dịch vụ? Có success/MFA/reset/session event không?
3. **Phân loại:** brute force, spraying, stuffing, MFA fatigue, takeover hay sự cố hạ tầng?
4. **Bảo vệ tài nguyên:** rate limit/temporary throttle cho nguồn hoặc cụm phù hợp, bảo vệ KDF capacity.
5. **Bảo vệ tài khoản:** step-up/MFA, xác minh ngoài băng đã đăng ký, tạm giữ thay đổi nhạy cảm hoặc thu hồi session có bằng chứng.
6. **Điều tra timeline:** login failures/success, device/source context, password reset, factor changes, session creation/replay.
7. **Khôi phục:** yêu cầu đổi password nếu credential bị lộ, reset MFA nếu factor bị chiếm, thu hồi token/session và hướng dẫn người dùng.
8. **Ghi nhận và cải thiện:** root cause, false positive, rule tuning, control gap và bằng chứng đóng incident.

Không khóa account vĩnh viễn chỉ dựa trên IP lạ; không buộc mọi người đổi password chỉ vì global failure tăng nếu chưa xác định credential exposure; không reset MFA factor khi chưa xác minh quyền; không gửi reset link tới email vừa bị thay trong phiên đáng ngờ mà chưa xác minh bổ sung.

### Khi nào cần thu hồi session?

Nếu có bằng chứng session/token bị replay, account takeover hoặc thay đổi credential trái phép, có thể cần thu hồi session/refresh token theo phạm vi. Alert “new device” đơn lẻ thường phù hợp với step-up hơn là revoke toàn bộ session ngay.

## 24. Privacy, retention và quyền truy cập telemetry

Log đăng nhập có thể cho biết hành vi, vị trí ước lượng, thiết bị, giờ hoạt động và quan hệ giữa account. Đây có thể là **dữ liệu cá nhân hoặc dữ liệu nhạy cảm theo chính sách tổ chức**.

| Kiểm soát | Câu hỏi |
| --- | --- |
| **Purpose** | Dữ liệu thu để chống brute force, incident response hay analytics? |
| **Minimization** | Có cần IP đầy đủ, user-agent đầy đủ hoặc vị trí chính xác? |
| **Access control** | Ai xem được account/source references và raw events? |
| **Retention** | Giữ từng loại event bao lâu? Có thời hạn xóa rõ không? |
| **Key management** | HMAC pseudonym key lưu đâu, ai dùng, xoay ra sao? |
| **Data residency** | Log/alert đi qua region hoặc vendor nào? |
| **Export/sharing** | Alert có được gửi sang email/chat/vendor ngoài không? |
| **Subject access/deletion** | Khi có yêu cầu dữ liệu, xử lý log/audit theo luật/chính sách thế nào? |

Không có một thời hạn retention duy nhất đúng cho mọi hệ thống. Chọn theo **mục đích, threat model, yêu cầu pháp lý và khả năng điều tra**, sau đó thực thi xóa/ẩn danh có kiểm chứng.

Người xem log không mặc định được đọc credential database. DBA cũng không nhất thiết cần quyền xem toàn bộ telemetry người dùng. Tách role, audit truy cập và hạn chế export giúp giảm blast radius.

## 25. Kiểm thử rule alert trước khi bật enforcement

| Nhóm test | Dữ liệu giả lập | Kết quả mong đợi |
| --- | --- | --- |
| **Brute force** | Nhiều failure trên một account | Rule theo account kích hoạt |
| **Password spraying** | Một source, nhiều account, ít lần mỗi account | Rule theo distinct accounts kích hoạt |
| **Distributed stuffing** | Nhiều source, nhiều account, một số success | Rule nhiều chiều phát hiện cụm |
| **Success after failures** | Failures rồi success từ context mới | Tăng risk/step-up |
| **False positive NAT** | Nhiều người dùng hợp lệ chung một IP | Không khóa tất cả account |
| **VPN/mobile roaming** | IP geolocation thay đổi hợp lệ | Impossible travel không tự động khóa |
| **MFA fatigue** | Nhiều challenge denied/expired rồi approve | Alert và policy phù hợp |
| **Account reset** | Reset, factor change, login mới | Event correlation tạo timeline |
| **KDF outage** | Mock library/DB unavailable | Alert service, không tính thành password failure |
| **Malformed verifier** | Cost/prefix sai | Integrity alert, không fallback |
| **Rate limit** | Request bị chặn trước KDF | `rate_limited`, không ghi `invalid_credentials` |
| **Log redaction** | Marker giả trong password/token/header | Marker không xuất hiện trong log/trace/alert |
| **Pipeline outage** | Collector/queue unavailable | Security event quan trọng không âm thầm mất |
| **Clock skew** | Node lệch thời gian | Detection không ghép sai thứ tự hoặc phát alert giả |
| **Rule volume** | Replay traffic bình thường giờ cao điểm | Alert volume trong năng lực on-call |

### Chạy monitor-only

Trước khi tự động khóa/chặn:

1. Chạy rule trên dữ liệu thử hoặc **shadow/monitor-only**.
2. So sánh với incident đã biết và hoạt động người dùng bình thường.
3. Đo false positive/false negative bằng sample được ủy quyền.
4. Review bởi identity/security/on-call.
5. Chỉ bật enforcement có phạm vi, rollback và audit.

**Không dùng dữ liệu credential bị lộ của người khác để thử rule**; tạo fixture synthetic và event giả.

## 26. Python minh họa: tổng hợp event thất bại theo account và source

Ví dụ dùng event đã pseudonymize, không dùng email, password hoặc token. Mã minh họa **aggregation logic trong một cửa sổ đã chọn**; production cần streaming/window store, clock handling, tenant scope, baseline và giới hạn bộ nhớ.

~~~python
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass(frozen=True)
class AuthEvent:
    occurred_at: datetime
    outcome: str
    account_ref: str | None
    source_ref: str | None


def detect_simple_bursts(
    events: list[AuthEvent],
    now: datetime,
    window: timedelta = timedelta(minutes=5),
    account_failure_threshold: int = 10,
    source_account_threshold: int = 20,
) -> dict:
    cutoff = now - window
    by_account = defaultdict(int)
    by_source_accounts = defaultdict(set)
    by_source_failures = defaultdict(int)

    for event in events:
        if event.occurred_at.tzinfo is None:
            continue
        if not cutoff <= event.occurred_at <= now:
            continue
        if event.outcome != "invalid_credentials":
            continue

        if event.account_ref:
            by_account[event.account_ref] += 1
        if event.source_ref and event.account_ref:
            by_source_accounts[event.source_ref].add(event.account_ref)
            by_source_failures[event.source_ref] += 1

    account_alerts = [
        {"account_ref": ref, "failures": count}
        for ref, count in by_account.items()
        if count >= account_failure_threshold
    ]
    source_alerts = [
        {
            "source_ref": ref,
            "distinct_accounts": len(accounts),
            "failures": by_source_failures[ref],
        }
        for ref, accounts in by_source_accounts.items()
        if len(accounts) >= source_account_threshold
    ]

    return {
        "account_bursts": account_alerts,
        "source_sprays": source_alerts,
    }


now = datetime.now(timezone.utc)
sample = [
    AuthEvent(
        occurred_at=now - timedelta(seconds=15),
        outcome="invalid_credentials",
        account_ref="hmac:v3:account-a",
        source_ref="hmac:v2:source-1",
    ),
    AuthEvent(
        occurred_at=now - timedelta(seconds=20),
        outcome="rate_limited",
        account_ref="hmac:v3:account-b",
        source_ref="hmac:v2:source-1",
    ),
]

result = detect_simple_bursts(sample, now)
assert result["account_bursts"] == []
assert result["source_sprays"] == []
~~~

### Giới hạn của ví dụ

- Event phải được tạo **sau redaction**; hàm không tự bảo đảm input không chứa secret.
- Ví dụ bỏ qua event trễ, duplicate, clock skew, distributed state và baseline.
- Threshold chỉ minh họa, không phải ngưỡng production.
- Chỉ đếm `invalid_credentials`; rate-limited và KDF error được giữ riêng.
- Reference giả định đã HMAC/pseudonymize ở nơi tạo event.
- Không tự động khóa account hay revoke session; rule chỉ **tạo tín hiệu** để risk policy/đội phản ứng xử lý.

## 27. Dashboard nên trả lời câu hỏi vận hành nào?

| Dashboard | Câu hỏi |
| --- | --- |
| **Login health** | Tỷ lệ success/failure/429/5xx thay đổi ra sao? |
| **Attack patterns** | Có burst theo account, source cluster hoặc nhiều tenant không? |
| **MFA risk** | Challenge denied/expired/approved có mẫu bất thường không? |
| **KDF health** | Latency theo scheme/cost, OOM, queue và concurrency ra sao? |
| **Credential migration** | Bao nhiêu record còn legacy, needs-rehash, CAS conflict? |
| **Session security** | Session create/revoke/replay và refresh anomaly thế nào? |
| **Telemetry pipeline** | Event lag, dropped events, collector errors, queue depth? |
| **Alert quality** | Alert count, acknowledge time, false positive, incident conversion? |

Không hiển thị password, hash, reset token hoặc session token; không dùng email/user ID làm label metric cardinality cao; hạn chế quyền drill-down tới event chi tiết và audit việc truy cập.

## 28. Những sai lầm thường gặp

**“Chỉ log mỗi lần password sai là đủ.”** Sai. Password spraying và credential stuffing có thể phân tán qua nhiều account/IP; cần correlation nhiều chiều.

**“Một IP lạ chắc chắn là attacker.”** Sai. VPN, roaming, NAT và mạng di động tạo context mới hợp lệ.

**“Log toàn bộ request body để điều tra dễ hơn.”** Sai. Body có thể chứa plaintext password, token và dữ liệu cá nhân.

**“Password hash không phải plaintext nên có thể đưa vào alert.”** Sai. Verifier bị lộ có thể hỗ trợ dò đoán offline.

**“SHA-256(email) là ẩn danh account.”** Không đảm bảo. Email dễ đoán; dùng HMAC với key telemetry riêng nếu cần pseudonymization.

**“Mỗi account/IP là một metric label được.”** Sai. Cardinality và dữ liệu cá nhân có thể tăng mạnh.

**“Trace sampling không ảnh hưởng bảo mật.”** Sai. Sampling có thể làm mất sự kiện hiếm quan trọng; audit/security events cần policy riêng.

**“KDF error nghĩa là người dùng nhập sai.”** Sai. Lỗi thư viện, malformed verifier, OOM hoặc DB outage là operational/integrity failure.

**“Tăng iterations chống credential stuffing.”** Không đủ. Nếu attacker đã có password đúng, họ không cần dò hash; cần MFA, rate limit và risk controls.

**“Một ngưỡng thất bại tĩnh phù hợp với mọi tenant.”** Sai. Baseline, NAT, giờ hoạt động và quy mô khác nhau.

**“Alert high severity phải tự động khóa account.”** Không mặc định. Có thể tạo DoS cho nạn nhân; dùng step-up/throttle và bằng chứng theo risk.

**“Một lần impossible travel chứng minh account takeover.”** Sai. Geolocation có sai số và VPN/roaming phổ biến.

**“Event đã gửi vào collector chắc chắn được lưu.”** Sai. Queue/collector có thể lỗi, drop, retry hoặc quá tải; cần theo dõi delivery.

**“Alert chat có thể chứa full email/IP/token để tiện xử lý.”** Sai. Alert channel có nhiều người nhận và retention khác nhau; chỉ gửi metadata tối thiểu.

**“Nếu collector lỗi thì bỏ security events.”** Không. Cần durable/outbox/fallback phù hợp và alert về pipeline health.

## 29. Checklist triển khai Alert đăng nhập bất thường

- [ ] Có event schema versioned cho login success/failure, rate limit, MFA, reset, KDF error và session.
- [ ] Phân biệt password mismatch với input rejected, rate limited, malformed verifier và dependency unavailable.
- [ ] Không log plaintext/normalized password, password bytes, full verifier, derived key, pepper, OTP hoặc token.
- [ ] Không ghi toàn bộ HTTP body, Authorization/Cookie header hoặc SQL bind values.
- [ ] Dùng structured logging, redaction tại nguồn và validate field length để chống log injection.
- [ ] Pseudonymize account/source bằng HMAC key riêng nếu cần correlation; quản lý rotation và retention.
- [ ] Không dùng account/IP/device ID làm metric label cardinality cao.
- [ ] Theo dõi login success/failure, KDF latency/errors, rehash, concurrency, rate limit, MFA và session revoke.
- [ ] Xây baseline theo tenant, thời gian, mạng và phương thức xác thực; đánh dấu giai đoạn incident.
- [ ] Có rule cho brute force, spraying, stuffing, distributed guessing và success-after-fail.
- [ ] Correlate password reset, MFA changes, recovery channel và session creation.
- [ ] Dùng IP/ASN/geolocation/device như tín hiệu có giới hạn, không phải bằng chứng độc lập.
- [ ] Hiệu chỉnh thresholds bằng monitor-only, false-positive review và owner/version.
- [ ] Kết hợp rate limit trước KDF với alerting; không đợi SIEM để bảo vệ tài nguyên.
- [ ] Giới hạn KDF concurrency; phân biệt KDF/DB outage với attack traffic.
- [ ] Có severity, routing, on-call owner, playbook và rollback cho enforcement.
- [ ] Không tự động lockout vô thời hạn chỉ theo số lần thất bại.
- [ ] Có quy trình step-up/MFA, session revocation, reset credential và user recovery.
- [ ] Theo dõi event pipeline lag/drop/queue depth; không sampling security audit events tùy tiện.
- [ ] Kiểm tra auto-instrumentation/APM/trace không capture body, token hoặc SQL parameters.
- [ ] Có retention, access control, audit và quy trình xóa cho log/telemetry.
- [ ] Test NAT/VPN/mobile roaming, distributed attacks, clock skew và collector outage.
- [ ] Kiểm tra alert payload chỉ chứa pseudonymous reference và dữ liệu tối thiểu.

## 30. Câu hỏi tự kiểm tra

1. **Password hashing giúp chống điều gì khi database bị lộ?** Tăng chi phí thử đoán mật khẩu ngoại tuyến trên verifier.
2. **Vì sao Argon2id không ngăn password spraying?** Spraying tấn công endpoint login trực tuyến bằng nhiều account; KDF không thay rate limit và MFA.
3. **Password spraying khác brute force nhắm một account thế nào?** Spraying thử ít password trên nhiều account; brute force thường thử nhiều ứng viên vào một account.
4. **Tại sao phải phân biệt `invalid_credentials` với `kdf_unavailable`?** Một bên là kết quả xác minh; bên kia là lỗi hạ tầng/implementation và cần alert vận hành.
5. **Vì sao không ghi full PHC string vào log?** Nó chứa verifier có thể bị dùng để dò offline.
6. **Tại sao SHA-256(email) không phải pseudonym tốt?** Identifier dễ đoán và có thể dò ngược; HMAC với key riêng phù hợp hơn cho correlation.
7. **Một IP có nhiều login thất bại có đủ kết luận tấn công không?** Không; NAT/VPN/nhà trường/doanh nghiệp có thể chia sẻ IP.
8. **Rule spraying nên quan sát điều gì ngoài tổng số lần sai?** Số account khác nhau, nguồn, cửa sổ thời gian và kết quả thành công.
9. **Vì sao cần theo dõi success sau failure burst?** Có thể là credential đã bị đoán đúng, nhất là khi context mới xuất hiện.
10. **Impossible travel có thể tạo false positive do đâu?** VPN, roaming, mobile carrier, proxy và dữ liệu geolocation sai số.
11. **Tại sao không đưa email/IP thô vào mọi alert?** Alert có thể được gửi rộng và lưu lâu; dùng reference/metadata tối thiểu.
12. **Metric label có nên chứa user ID?** Không mặc định; cardinality cao và có thể làm lộ dữ liệu cá nhân.
13. **Nếu rate limiter chặn request trước KDF, có phải password đã sai?** Không; password chưa được xác minh.
14. **Tại sao trace sampling cần policy riêng cho security events?** Có thể bỏ qua sự kiện hiếm quan trọng hoặc làm mất audit trail.
15. **Khi nào step-up phù hợp hơn khóa account?** Khi context lạ hoặc risk tăng nhưng chưa đủ bằng chứng takeover; step-up giúp xác minh thêm mà tránh DoS cho nạn nhân.
16. **Nếu KDF errors tăng trên mọi account, nên điều tra gì trước?** Library/native backend, memory/CPU, deployment, database và dependency health.
17. **Tăng PBKDF2 iterations có ngăn attacker dùng password đã biết không?** Không; nếu password đúng, attacker không phải đoán hash.
18. **Alert high severity có nên tự động revoke mọi session không?** Không mặc định; hành động cần dựa trên bằng chứng, phạm vi và playbook.
19. **Tại sao pipeline event phải theo dõi dropped events?** Nếu collector/queue drop event, hệ thống có thể mù trước tấn công dù auth service vẫn hoạt động.
20. **Một alert tốt cần chứa gì?** Rule/severity, cửa sổ thời gian, phạm vi, pseudonymous references, bằng chứng tổng hợp và hành động tiếp theo — không có bí mật xác thực.

**Ghi nhớ:** **Alert đăng nhập bất thường** dựa trên event có cấu trúc, metric, baseline và correlation để phát hiện brute force, password spraying, credential stuffing, MFA fatigue và account takeover. Hệ thống cần phân biệt **password mismatch** với **KDF/DB failure**, kết hợp rate limit trước KDF, step-up/MFA và session response. **Không ghi password plaintext, full password verifier, pepper hoặc token** vào log, metric, trace hay alert. Pseudonymization, data minimization, retention, quyền truy cập telemetry và kiểm thử false positive quan trọng không kém rule phát hiện. KDF mạnh bảo vệ hash đã lưu; quan sát và phản ứng đúng bảo vệ **luồng đăng nhập đang diễn ra**.
