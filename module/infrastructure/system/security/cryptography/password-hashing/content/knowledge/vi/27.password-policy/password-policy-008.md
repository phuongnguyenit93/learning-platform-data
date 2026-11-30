# Đánh giá hiệu quả password policy: đo bảo mật, khả năng sử dụng và chi phí vận hành

## 1. Bài toán: policy nghiêm ngặt hơn có chắc an toàn hơn?

Trong chương **Chính sách mật khẩu**, chủ đề **“Đánh giá hiệu quả policy”** tập trung vào câu hỏi thực tế: **làm sao biết một quy định mật khẩu mới đang giảm rủi ro, thay vì chỉ khiến người dùng khó đăng ký hoặc tăng chi phí vận hành?**

Ví dụ, một sản phẩm yêu cầu mật khẩu gồm chữ hoa, chữ thường, số và ký tự đặc biệt; ba tháng sau, tỷ lệ nhập sai và yêu cầu đặt lại mật khẩu đều tăng. Không thể suy ra chỉ từ độ phức tạp hình thức rằng tài khoản đã an toàn hơn. Ngược lại, một chính sách cho phép passphrase dài, khuyến khích trình quản lý mật khẩu và chặn chuỗi đã bị lộ có thể **ít quy tắc hơn nhưng cho kết quả tốt hơn**.

Đây là phần ứng dụng của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**: lưu và xác minh mật khẩu trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, dùng salt, chọn chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Đánh giá policy phải xem **cả chất lượng mật khẩu đầu vào, bảo vệ password hash và hoạt động xác thực thực tế**.

Sau bài học, bạn có thể:

1. Định nghĩa “hiệu quả policy” theo **kết quả bảo mật, trải nghiệm người dùng và chi phí vận hành**.
2. Phân biệt các mối đe dọa: dò đoán ngoại tuyến, brute-force trực tuyến, credential stuffing và phishing.
3. Xây dựng bộ chỉ số có **tử số, mẫu số, cửa sổ thời gian và nhóm đối tượng** rõ ràng.
4. Đo mật khẩu yếu/bị lộ mà **không đưa mật khẩu nguyên văn hoặc hash nhạy cảm vào analytics**.
5. Đánh giá các quy tắc về độ dài, blocklist, password managers, nhập liệu Unicode, throttling và MFA.
6. Xác định giới hạn của việc dùng tỷ lệ account takeover làm thước đo cho một thay đổi nhỏ.
7. Thiết kế thí nghiệm hoặc rollout an toàn với giả thuyết, nhóm so sánh và guardrail.
8. Minh họa phép tính chỉ số bằng SQL/Python trên dữ liệu tổng hợp giả định.
9. Thiết lập giám sát, tiêu chí rollback và cải tiến chính sách theo chu kỳ.

## 2. Phân biệt ba nghĩa của “policy”

Trong thực tế, **password policy** không chỉ là regex của ô “Mật khẩu mới”. Có ít nhất ba lớp cần được phân biệt khi đo hiệu quả.

| Lớp | Ví dụ | Rủi ro được xử lý | Không thể thay thế |
|---|---|---|---|
| **Chính sách lựa chọn mật khẩu** | Độ dài tối thiểu, hỗ trợ passphrase, denylist password đã lộ, giới hạn đầu vào hợp lý | Password dễ đoán, dùng lại mật khẩu phổ biến | KDF và bảo vệ login |
| **Chính sách lưu password hash** | Argon2id/scrypt/bcrypt/PBKDF2, salt ngẫu nhiên riêng, work factor, version/rehash | Dò đoán **ngoại tuyến** sau khi có dump hash | Chất lượng password và MFA |
| **Chính sách xác thực và vòng đời** | Rate limiting, phát hiện credential stuffing, MFA/passkeys, reset/recovery, session revocation | Tấn công **trực tuyến**, chiếm phiên, lạm dụng recovery | Hashing mạnh khi DB lộ |

Một tổ chức có thể áp dụng chặn password bị lộ rất hiệu quả nhưng vẫn dùng một hash nhanh, không có salt; như vậy rủi ro offline vẫn cao. Hoặc có Argon2id với cost cao nhưng để endpoint đăng nhập không rate limit; đó là một vấn đề khác.

**Nguyên tắc đánh giá:** gắn **mỗi điều khiển với threat model và chỉ số đích của chính nó**, rồi xem các tương tác giữa chúng. Tránh gộp tất cả vào một điểm “password strength = 90/100”.

### 2.1. Policy phải có phiên bản

Một phiên bản chính sách có thể được mô tả ở mức cấu hình:

```yaml
# Ví dụ minh họa — không phải cấu hình production được khuyến nghị.
policy_id: password-policy-v3
minimum_length: 14
allow_spaces_and_unicode: true
reject_known_compromised: true
composition_rule: none
periodic_rotation_without_evidence: false
password_manager_and_paste: allowed
hash_scheme: argon2id
hash_profile: benchmarked-profile-2026
login_anti_abuse_profile: adaptive-v2
```

Các giá trị trong ví dụ **chỉ phục vụ phân tích**, không phải bộ ngưỡng áp dụng cho mọi ứng dụng. Khi so sánh kết quả, cần biết mỗi nhóm đã chịu **phiên bản policy nào**, có thay đổi KDF, UX hay rate limiting đồng thời không.

Nếu nhiều thay đổi được bật cùng lúc, dữ liệu quan sát có thể cho thấy **tác động của cả gói**, nhưng khó kết luận riêng phần nào tạo ra cải thiện.

## 3. Đặt threat model trước khi chọn KPI

### 3.1. Bốn tình huống có mục tiêu phòng vệ khác nhau

| Mối đe dọa | Đối thủ có gì? | Điều khiển quan trọng | Kết quả nên quan sát |
|---|---|---|---|
| **Dò đoán ngoại tuyến** | Bản dump password hash, salt và metadata | Password đủ khó đoán; Argon2id/scrypt/bcrypt/PBKDF2, salt/cost phù hợp | Tỷ lệ password yếu trong credential mới, phân bố KDF profile, benchmark chi phí |
| **Credential stuffing** | Danh sách username/password bị lộ ở dịch vụ khác | Blocklist mật khẩu đã lộ, MFA/passkeys, chống lạm dụng, phát hiện rủi ro | Tỷ lệ đăng nhập trái phép đã xác nhận, thử nghiệm từ credential bị lộ, phản ứng của anti-abuse |
| **Brute-force trực tuyến** | Quyền gửi nhiều yêu cầu tới login API | Rate limiting, throttling, MFA, phát hiện bot | Yêu cầu bị chặn, tỷ lệ tài khoản bị khóa nhầm, mức độ xử lý dưới tải |
| **Phishing hoặc chiếm phiên** | Link giả, kẻ tấn công lừa nhập OTP hoặc lấy bearer token | Passkey/phishing-resistant MFA, step-up, session revocation | Sự cố phishing, thời gian thu hồi token, tỷ lệ sử dụng xác thực mạnh |

**Không có KPI đơn lẻ nào** chứng minh phòng thủ trước cả bốn nhóm. Ví dụ, độ dài mật khẩu lớn hơn không trực tiếp giải quyết việc người dùng nhập password vào website giả, và rate limiting không ngăn đối thủ có bản dump thực hiện đoán ngoại tuyến.

### 3.2. Phân biệt dẫn xuất mật khẩu với lựa chọn mật khẩu

- **Password policy:** quyết định password mới có được chấp nhận không.
- **Password KDF:** biến password thành verifier có chi phí đoán hợp lý khi DB bị lộ.
- **Salt:** ngẫu nhiên riêng cho mỗi lần tạo hash, khiến các bản ghi cùng mật khẩu không có cùng kết quả KDF thông thường.
- **Pepper (nếu dùng):** bí mật phía server, quản lý riêng; không thay salt/KDF.
- **MFA/passkey:** giảm khả năng password đơn lẻ đủ để chiếm tài khoản.
- **Recovery:** có thể tạo đường yếu dù login chính mạnh.

Hiệu quả cần được đo **theo lớp bảo vệ**, nhưng khi đánh giá rủi ro tài khoản phải kiểm tra **đường yếu nhất vẫn được phép**.

## 4. Định nghĩa một policy “hiệu quả”

Một policy hiệu quả nên đạt đồng thời các mục tiêu:

1. **Giảm mật khẩu có khả năng bị đoán cao:** chặn mật khẩu phổ biến/đã lộ và tránh những quy tắc tạo mẫu dễ dự đoán.
2. **Không tạo động cơ dùng lại mật khẩu:** người dùng có thể dùng password manager, tạo chuỗi riêng cho từng dịch vụ.
3. **Đăng ký/đổi/reset mật khẩu không khó hơn cần thiết:** thông báo lỗi rõ và hỗ trợ passphrase, Unicode theo chính sách.
4. **Duy trì khả năng đăng nhập hợp lệ:** không tăng lỗi input, khóa nhầm tài khoản hay recovery tickets ngoài mức chấp nhận.
5. **Chống tấn công có hiệu suất hợp lý:** KDF đủ đắt với đối thủ offline nhưng phù hợp ngân sách CPU/RAM server.
6. **Không phát sinh đường bypass:** admin/helpdesk/mobile/legacy API phải enforce chính sách nhất quán.
7. **Có thể đo và cải thiện:** event, version, cohort và telemetry đủ để phân tích mà không thu thập mật khẩu hoặc secret.

Một sai lầm quản lý là tối ưu **một chỉ số đẹp** (ví dụ “100% password có ký tự đặc biệt”) thay vì **outcome** (ít mật khẩu dễ đoán và ít tài khoản bị chiếm hơn, với trải nghiệm chấp nhận được).

### 4.1. Dùng mục tiêu chính và guardrails

Ví dụ giả thuyết:

> “Cho phép passphrase dài, không ép mẫu ký tự và từ chối mật khẩu đã biết bị lộ sẽ giảm tỷ lệ mật khẩu yếu trong những credential mới, đồng thời không làm tăng tỷ lệ bỏ dở đăng ký và lỗi recovery.”

Cần định nghĩa ít nhất:

- **Mục tiêu bảo mật:** tỷ lệ credential mới được đánh giá là phổ biến/đã lộ trong một **tập đối chiếu độc lập**.
- **Guardrail UX:** tỷ lệ hoàn tất đăng ký, số lần thử password trước khi đạt policy, thất bại đăng nhập hợp lệ.
- **Guardrail vận hành:** thời gian verify KDF, RAM đồng thời, tỷ lệ 429/503 không mong muốn, support/recovery.
- **Guardrail riêng tư:** tuyệt đối không log password, raw hash hoặc token ở pipeline đo.

Nếu chỉ đo tổng số password bị chặn, một policy chặn nhiều **chưa chắc tốt**: nó có thể đang chặn cả chuỗi mạnh vì lỗi parser hoặc buộc người dùng thêm ký tự theo mẫu dự đoán được.

## 5. Ma trận KPI: đo gì và chia cho mẫu số nào?

Bảng dưới đây là khung thiết kế, **không phải bộ benchmark chuẩn cho mọi tổ chức**.

| Nhóm | Chỉ số | Tử số / mẫu số đề xuất | Cách diễn giải |
|---|---|---|---|
| **Chất lượng password** | Tỷ lệ credential mới khớp tập password bị lộ trong kiểm tra độc lập | Số credential được đánh giá có match / số credential đủ điều kiện và đã được đánh giá | Thấp hơn thường tốt, nhưng phụ thuộc độ mới/tập tham chiếu |
| **Chất lượng password** | Tỷ lệ password phổ biến bị chặn khi chọn | Số đề xuất bị chặn theo blocklist / tổng đề xuất password được kiểm tra | Phản ánh hành vi đề xuất; không tự là tỷ lệ tài khoản rủi ro |
| **Đăng ký** | Completion rate | Số hành trình đăng ký hoàn tất / số hành trình đủ điều kiện bắt đầu | Cần phân biệt người bỏ dở vì password và nguyên nhân khác |
| **Đổi/reset** | Password-setting success | Số luồng đổi/reset hoàn tất / số luồng hợp lệ bắt đầu | Theo dõi kèm bước MFA, mail và lỗi kỹ thuật |
| **Trải nghiệm** | Số lần nhập password đến khi hợp lệ | Số đề xuất trên mỗi luồng hoàn thành; p50/p90 | Nhiều lần thử có thể phản ánh UX/policy khó hiểu |
| **Trải nghiệm** | Recovery support incidence | Số account cần hỗ trợ / số account mới hoặc số account hoạt động trong cửa sổ | Mẫu số và cửa sổ phải cố định |
| **Đăng nhập** | Legitimate login success | Số lần login hợp lệ thành công / các lần login hợp lệ đã được xác định | Khó gắn nhãn người thật vs bot; cần nguồn nhãn đáng tin |
| **Anti-abuse** | False-positive challenge/lockout | Số người hợp lệ bị chặn nhầm / người hợp lệ có cơ hội đăng nhập | Không tính mọi 429 là ngăn tấn công thành công |
| **Sự cố** | Account takeover xác nhận | Số sự cố xác nhận / active account-months hoặc user-years | Hiếm, bị ảnh hưởng bởi phát hiện và cách báo cáo |
| **KDF** | p95/p99 verify latency | Phân bố thời gian verify KDF / mỗi phép verify hợp lệ | Tách queue wait với thời gian thư viện chạy |
| **KDF** | Peak memory/CPU và saturation | Dung lượng đo được theo node/pod và tải | Phải xét số KDF song song |
| **Recovery/phiên** | Revocation effectiveness | Token cũ bị từ chối / các trường hợp token cũ được thử trong bài kiểm thử | Cần đo tại API sử dụng token, không chỉ DB |
| **Bảo mật dữ liệu** | Secret exposure in telemetry | Số sự kiện lộ được phát hiện / tập bề mặt được kiểm thử | Mục tiêu thiết kế là không có secret trong telemetry |

### 5.1. Luôn ghi rõ bốn yếu tố

Mỗi KPI phải có:

1. **Population:** nhóm tài khoản/luồng nào đủ điều kiện?
2. **Numerator:** sự kiện gì được đếm, có loại trừ duplicate/retry?
3. **Denominator:** tổng người, tổng phiên, tổng đề xuất hay tổng sự kiện?
4. **Time window:** một ngày, một tuần, 30 ngày sau đăng ký hoặc nhiều tháng?

Ví dụ, `blocked_password_attempts / signup_starts` có thể lớn hơn 100% vì một người thử nhiều password. Đó không phải lỗi nếu chỉ số đã được định nghĩa là **attempts per start**, nhưng **không được gắn nhãn** “% người dùng bị chặn”.

### 5.2. Đơn vị người, phiên và đề xuất không hoán đổi

- **Account-level:** mỗi tài khoản được đếm một lần trong cửa sổ.
- **Flow-level:** mỗi lần bắt đầu đăng ký/đổi/reset là một đơn vị.
- **Attempt-level:** mỗi password đề xuất hoặc mỗi login attempt; một người có thể tạo nhiều lần.
- **Request-level:** API request, bao gồm retry, bot traffic hoặc preflight.
- **Account-time:** mỗi tài khoản đóng góp thời gian phơi nhiễm rủi ro.

Lẫn lộn các đơn vị này gây kết luận sai. Chính sách mới có thể làm số đề xuất tăng, nhưng tỷ lệ hoàn tất account không đổi; tùy mục tiêu, hai kết quả đó có ý nghĩa khác nhau.

## 6. Đo độ mạnh password mà không thu thập password

### 6.1. Không tạo kho password thứ hai cho analytics

Không lưu mật khẩu ứng viên trong event stream, error report, log, A/B platform hoặc data warehouse chỉ để phân tích policy. Thậm chí **toàn bộ SHA-1/SHA-256 không salt của mật khẩu** hoặc **password hash đã lưu** đều có thể là dữ liệu nhạy cảm, hữu ích cho dò đoán ngoại tuyến.

Một luồng đo tối thiểu có thể chạy:

```text
Người dùng chọn password
    -> Auth service kiểm tra policy trong bộ nhớ
    -> Trả quyết định ACCEPT / REJECT / UNKNOWN
    -> Gửi event chỉ chứa:
       policy_id, cohort_id, reason_code,
       coarse_length_bucket, flow_id/pseudonymous unit nếu thật cần,
       event_time (đã giảm độ chính xác nếu phù hợp)
    -> Không gửi password, fingerprint nhanh, salt/digest, OTP hay token
```

Nếu event chứa định danh người dùng hoặc bucket rất chi tiết, vẫn cần kiểm soát **quyền truy cập, retention, minimization và khả năng liên kết**. Không phải cứ thay password bằng `length_bucket` là mọi dữ liệu trở nên vô hại.

### 6.2. Cách kiểm tra mật khẩu đã lộ

Có thể dùng:

- **Danh sách blocklist nội bộ:** so khớp cục bộ, không chuyển password ứng viên ra bên ngoài.
- **Range lookup theo prefix hash:** tính digest tra cứu trong vùng tin cậy, chỉ gửi prefix ngắn theo giao thức được đánh giá, đối chiếu suffix cục bộ.
- **Tập kiểm tra độc lập trong môi trường kiểm soát:** dùng cho đánh giá outcome, không đưa raw password vào pipeline BI.

Với range lookup, **không gửi plaintext password hoặc toàn bộ digest nhanh** cho nhà cung cấp; prefix cũng có rò rỉ thông tin và cần đánh giá quyền riêng tư. Nếu nguồn không sẵn sàng, phải phân biệt **UNKNOWN** với **NOT_FOUND**.

**Lưu ý:** nếu chính sách đang dùng blocklist X để chặn, rồi cũng dùng đúng blocklist X làm metric “độ yếu sau chính sách”, nhóm được chặn có thể đạt 0 theo định nghĩa. Kết quả này đo **mức tuân thủ rule X**, không nhất thiết đo tốt **mức kháng dự đoán** trong thế giới thực. Có thể đánh giá theo một tập tham chiếu khác được quản lý cẩn thận để tránh tự chấm điểm bằng chính đáp án.

### 6.3. Mật khẩu dài không đồng nghĩa có entropy cao

Ví dụ `12345678901234567890` dài 20 ký tự nhưng dễ đoán. Một câu dài có cấu trúc phổ biến cũng có thể nằm trong từ điển. Chính sách đánh giá nên quan tâm đến:

- Mật khẩu đã biết xuất hiện trong tập dữ liệu lộ.
- Chuỗi phổ biến và mẫu lặp/tuần tự dễ đoán.
- Việc dùng lại mật khẩu giữa dịch vụ (khó đo trực tiếp mà không xâm phạm quyền riêng tư).
- Khả năng password manager tạo mật khẩu ngẫu nhiên độc lập cho mỗi tài khoản.

**Không thể đo entropy thật của một mật khẩu người dùng chỉ từ độ dài hoặc số nhóm ký tự.** Điểm strength của thư viện ước lượng chỉ nên được dùng theo giới hạn của mô hình, không như “số bit bảo mật” chính xác đã được chứng minh.

### 6.4. Không lấy số password bị chặn làm kết quả cuối cùng

Một policy có thể chặn 35% đề xuất vì cấm khoảng trắng và ký tự Unicode, trong khi nhiều đề xuất đó là passphrase mạnh. Chỉ số “block rate cao” lúc này là **tín hiệu cần điều tra**, không phải thành công.

Nên phân loại các reason code rõ:

```text
TOO_SHORT
KNOWN_COMPROMISED
COMMON_OR_PREDICTABLE
TOO_LONG_FOR_SUPPORTED_PROFILE
UNSUPPORTED_INPUT_ENCODING
RATE_LIMITED
LOOKUP_UNAVAILABLE
ACCEPTED
```

Tuyệt đối không đưa **giá trị password bị chặn** vào reason code hoặc message telemetry.

## 7. Đánh giá policy lựa chọn mật khẩu: những điều nên ưu tiên

### 7.1. Độ dài và passphrase

Chính sách nên hỗ trợ mật khẩu đủ dài cho mô hình rủi ro, cho phép chuỗi nhiều từ và ký tự hợp lý. Đánh giá:

- Tỷ lệ người dùng hoàn tất việc chọn mật khẩu.
- Khả năng sử dụng passphrase, khoảng trắng và Unicode theo quy tắc rõ ràng.
- Các trường hợp bị từ chối do giới hạn byte/ký tự.
- Hành vi của các client cũ, trình quản lý mật khẩu và API đổi password.
- Khả năng backend lưu/verify **đầy đủ nội dung**, không cắt ngầm.

**Không tự dùng ngưỡng ví dụ của tài liệu này làm tiêu chuẩn sản phẩm.** Độ dài tối thiểu, tối đa cần phù hợp yêu cầu tổ chức, khả năng nhập và triển khai password KDF.

### 7.2. Quy tắc ký tự phức tạp

Quy tắc bắt buộc “1 chữ hoa + 1 số + 1 ký tự đặc biệt” dễ đo trên dashboard nhưng có thể dẫn tới mẫu dự đoán như viết hoa chữ đầu, thêm số và ký hiệu cuối. Cần đánh giá bằng **khả năng password bị đoán**, không chỉ tỷ lệ đáp ứng regex.

Không có lý do bảo mật chung để cấm paste mật khẩu từ password manager hoặc cấm nhiều ký tự hợp lệ chỉ vì parser cũ chưa hỗ trợ. Nếu cần ràng buộc đặc biệt vì hệ thống legacy, phải công bố và có kế hoạch loại bỏ.

### 7.3. Rotation định kỳ

Buộc đổi password sau một khoảng thời gian cố định có thể khiến người dùng tăng số đuôi hoặc chọn biến thể có thể đoán. Thay vì lấy **tỷ lệ đổi password mỗi 90 ngày** làm KPI bảo mật, cần hỏi:

- Có **bằng chứng lộ credential hoặc nghi ngờ xâm nhập** không?
- Người dùng có đang dùng password bị lộ không?
- Có sự kiện cần thu hồi session/refresh token không?
- Rotation có làm tăng helpdesk, password reuse hoặc account lockout không?

Đổi mật khẩu theo sự cố/chính sách đặc thù có thể cần thiết. Nhưng một dashboard có nhiều lần đổi **không tự chứng minh** tài khoản an toàn hơn.

### 7.4. Password manager và nhập liệu

Một policy dễ dùng với password manager có thể tạo điều kiện cho password riêng, dài và ngẫu nhiên. Theo dõi khả năng sử dụng autofill/paste bằng **kiểm thử UX và telemetry tối thiểu**, không cố đọc hoặc phân tích nội dung password mà password manager điền.

Tránh lưu từng phím gõ, clipboard hoặc session replay của trường password. Kiểm thử việc màn hình signup, login và reset hoạt động với trình quản lý mật khẩu phổ biến và thiết bị hỗ trợ tiếp cận.

## 8. Trải nghiệm người dùng: đo đúng điểm gây ma sát

### 8.1. Funnel của một luồng tạo password

```mermaid
flowchart TD
    A["Người dùng bắt đầu đăng ký/đổi password"]
    B["Nhập password ứng viên"]
    C["Kiểm tra policy + danh sách bị lộ"]
    D{"Đạt policy?"}
    E["Hiển thị hướng dẫn cụ thể, không lộ secret"]
    F["Tạo hash bằng KDF với salt mới"]
    G["Cập nhật credential/hoàn tất các bước còn lại"]
    H["Đăng ký/đổi password hoàn tất"]
    I["Bỏ dở hoặc cần hỗ trợ"]
    A --> B --> C --> D
    D -- "Chưa" --> E --> B
    D -- "Đạt" --> F --> G --> H
    B --> I
    E --> I
    G --> I
```

Các điểm đo nên đặt tại:

- Bắt đầu flow.
- Chính sách kiểm tra đề xuất đã cho kết quả (mã trạng thái, không kèm password).
- Số vòng lặp người dùng phải sửa password.
- KDF/DB update thành công hay lỗi.
- Người dùng hoàn tất flow.
- Người dùng trở lại qua recovery/support trong cửa sổ quan sát.

Nếu hoàn tất flow thấp, phải xác định nguyên nhân là **quy tắc password, xác minh email, CAPTCHA, MFA, lỗi backend hay UX**; không đổ mọi drop-off cho password policy.

### 8.2. Các chỉ số về nhóm người dùng

Chính sách có thể tác động khác nhau tới:

- Người dùng mobile so với desktop.
- Người dùng trình quản lý mật khẩu so với nhập tay.
- Người dùng dùng ngôn ngữ, bảng chữ cái hoặc bộ gõ khác nhau.
- Người dùng cần tính năng hỗ trợ tiếp cận.
- Nhóm có thiết bị cũ hoặc frontend không đồng nhất.
- Tài khoản doanh nghiệp, người dùng đặc quyền và tài khoản đại chúng.

Chỉ phân khúc bằng **dữ liệu cần thiết và được phép**, tránh suy đoán thuộc tính nhạy cảm từ mật khẩu. Nếu nhóm nhỏ, cần đánh giá khả năng tái nhận diện trước khi đưa dashboard ra diện rộng.

### 8.3. Phân biệt thử sai của người thật và bot

Một login API có nhiều thất bại có thể vì credential stuffing, không phải người dùng quên password. Nếu chỉ lấy `failure_count / all_requests`, sự thay đổi lưu lượng bot sẽ làm méo kết luận về UX.

Nên kết hợp nhãn thử nghiệm có kiểm soát, hành vi flow đã xác thực, dữ liệu anti-abuse và cohort để ước lượng phần **login hợp lệ**. Báo cáo rõ độ không chắc chắn; không giả vờ có nhãn hoàn hảo cho mọi request.

## 9. Đo hiệu quả chống brute-force và credential stuffing

### 9.1. Phân biệt tín hiệu kiểm soát và kết quả cuối

Chỉ số “10 triệu request bị rate-limit” cho thấy hệ thống xử lý nhiều request, **không chứng minh đã ngăn được 10 triệu lần chiếm tài khoản**.

Bộ đo tốt hơn có thể gồm:

- Số request login theo nguồn và nguy cơ, không lưu password.
- Tỷ lệ yêu cầu bị challenge/throttle bởi các rule đã xác định.
- Sự cố account takeover được điều tra/xác nhận.
- Số người dùng hợp lệ gặp false-positive lockout hoặc challenge.
- Thời gian phát hiện và phản hồi abuse.
- Mức độ ảnh hưởng của attack traffic lên p95/p99 latency và khả năng phục vụ.

Khi đổi password policy, các chỉ số này còn bị ảnh hưởng bởi **MFA, passkey adoption, các chiến dịch bot và thay đổi detection**. Không quy mọi biến động cho một regex password.

### 9.2. Lockout cũng có thể bị lạm dụng

Khóa tài khoản sau N lần sai có thể giảm đoán online nhưng tạo điều kiện cho kẻ tấn công **cố ý khóa tài khoản nạn nhân**. Đánh giá cả:

- Số trường hợp hợp lệ bị khóa nhầm.
- Thời gian phục hồi và support tickets.
- Khả năng người lạ gây khóa tài khoản chỉ bằng identifier.
- Tác động khi nhiều người dùng dùng chung IP/NAT.
- Sự khác nhau giữa account lockout và throttling/challenge có điều kiện.

Một policy tốt phải cân bằng **khả năng chống đoán** với **tính sẵn sàng cho người thật**.

### 9.3. Không tiết lộ sự tồn tại tài khoản khi báo lỗi

Tỷ lệ login failure có thể bị sai lệch nếu endpoint trả nhanh khi identifier không tồn tại và chạy KDF đắt tiền khi tồn tại. Đây còn là kênh **user enumeration**. Cần thông báo lỗi phù hợp, cân nhắc dummy hash và giám sát timing theo mô hình đe dọa; tuy nhiên dummy KDF cũng tiêu hao tài nguyên và cần giới hạn đồng thời.

## 10. Đánh giá password hashing policy dưới góc vận hành

### 10.1. Tách “đắt đối với đối thủ” và “đắt đối với server”

Một password KDF được thiết kế để mỗi lần đoán ngoại tuyến có chi phí đáng kể. Nhưng mỗi lần đăng nhập hợp lệ hoặc không hợp lệ cũng khiến server tốn CPU/RAM. Khi tăng work factor, cần benchmark và đo dưới tải thực tế.

| KDF | Các tham số cần theo dõi | Rủi ro vận hành nổi bật |
|---|---|---|
| **Argon2id** | Memory cost, time cost, parallelism, version | RAM đồng thời, memory bandwidth, CPU và timeout |
| **scrypt** | N, r, p và giới hạn maxmem của API | RAM đồng thời, CPU, cấp phát bộ nhớ |
| **bcrypt** | Cost/variant, giới hạn byte đầu vào | CPU, độ trễ và di trú hash cũ |
| **PBKDF2** | PRF/HMAC, iterations, derived-key length | CPU và độ trễ theo số vòng |

Không so sánh cost number giữa các thuật toán như thể chúng là cùng một đơn vị. Ví dụ **Argon2id m=65536 KiB** không thể đối chiếu trực tiếp với **bcrypt cost=12** bằng phép so số học.

### 10.2. Ví dụ ngân sách bộ nhớ giả định

Giả sử một phép Argon2id sử dụng **64 MiB** cho phần memory cost và một process cho chạy đồng thời **8 phép**:

```text
Phần memory cost theo phép tính sơ bộ:
64 MiB/verify × 8 verify song song = 512 MiB/process

Nếu có 4 process tương tự:
512 MiB/process × 4 process = 2048 MiB ~= 2 GiB
```

Đây chỉ là **phần bộ nhớ thuật toán ước tính**, chưa gồm runtime, stack, buffers, overhead native, cache, tác vụ khác và giới hạn thực tế của pod/host. Nó cũng chưa phản ánh tranh chấp CPU và memory bandwidth.

Khi đánh giá policy work factor, thu thập:

1. Thời gian KDF p50/p95/p99 theo profile và loại hoạt động.
2. Tốc độ xử lý thành công và timeout dưới các mức tải.
3. Peak RSS/memory, OOM, CPU saturation và queue depth.
4. Số KDF đồng thời trên **toàn host/pod**, không chỉ một process.
5. Công việc phụ: đăng ký, đổi/reset password, dummy verify, rehash khi login.
6. Hành vi khi client hủy request nhưng tác vụ KDF native vẫn chạy.

**Không giảm work factor xuống hash nhanh** chỉ vì hệ thống quá tải. Cần xem lại capacity, giới hạn KDF đồng thời, backpressure, chống lạm dụng và cấu hình đã benchmark.

### 10.3. Migration hash cũ ảnh hưởng metric

Khi nâng cost hoặc chuyển từ bcrypt/PBKDF2 sang Argon2id, có thể cùng tồn tại nhiều profile. Chỉ số login p95 thay đổi vì tỷ lệ profile, tải hay migration, **không nhất thiết vì policy lựa chọn password**.

Cần phân tách:

- Thời gian verify với **hash legacy**.
- Thời gian verify với **hash hiện hành**.
- Thời gian rehash sau verify.
- Tỷ lệ credential còn ở profile yếu/cũ.
- Khả năng rollback khi phần mềm cũ vẫn phải đọc hash mới.

Khi verify hash cũ, dùng **salt/cost đã lưu**. Chỉ khi tạo hash mới mới dùng **salt ngẫu nhiên mới** và chính sách hiện hành. Không thay cost trong bước verify rồi kết luận mật khẩu không khớp.

### 10.4. Đo hiệu quả chống offline guessing có giới hạn

Không thể trực tiếp đo “số giờ kẻ tấn công thực sự cần để phá mọi mật khẩu” nếu không biết password, dữ liệu từ điển, phần cứng đối thủ và chiến lược. Các phép thử cost trên phần cứng được phép có thể cung cấp **ước lượng theo giả định**, không phải bảo đảm phổ quát.

Có thể theo dõi các chỉ số thay thế: profile KDF, cost, độ dài salt, version, tỷ lệ password bị lộ trong tập đánh giá và mức hỗ trợ passphrase. Không lấy một điểm entropy hoặc độ dài trung bình làm bằng chứng toàn diện.

## 11. Account takeover là outcome quan trọng nhưng khó dùng đơn lẻ

### 11.1. Sự cố hiếm và quan sát không đầy đủ

Tài khoản bị chiếm quyền có thể hiếm so với số lần đăng nhập; nhiều sự cố không được phát hiện hoặc được phát hiện chậm. Nếu nhóm thử nghiệm nhỏ hoặc cửa sổ quan sát ngắn, **không thấy sự cố** không chứng minh policy mới an toàn tuyệt đối.

Các yếu tố làm sai lệch dữ liệu:

- Đội phát hiện gian lận nâng cấp rule và ghi nhận thêm sự cố.
- Có một chiến dịch credential stuffing lớn trong tuần của một nhóm.
- Tỷ lệ người dùng mới/cũ hoặc rủi ro địa lý khác nhau.
- Thay đổi MFA, passkey, email recovery hoặc mức hiển thị của báo cáo.
- Sự cố chỉ được xác nhận sau nhiều tuần.
- Một tài khoản có thể bị chiếm nhiều lần hoặc có thời gian phơi nhiễm khác nhau.

### 11.2. Mẫu số account-months

Đối với sự cố theo thời gian, có thể định nghĩa:

```text
ATO rate =
  số account takeover được xác nhận trong kỳ
  ------------------------------------------------
  tổng active account-months có nguy cơ trong kỳ
```

Nếu muốn công bố theo 10.000 account-months thì nhân tỷ lệ với 10.000. **Không đổi giữa “số tài khoản hoạt động cuối tháng” và “account-months” mà không nói rõ**.

Với chính sách được áp dụng lúc tạo password, tác động có thể cần nhiều tháng mới quan sát được. Trong thời gian đó phải ghi nhận **các chính sách khác thay đổi** để không gán nhầm nguyên nhân.

### 11.3. Không đo kết quả bằng credential thật

Đánh giá chống offline guessing **không cho phép** thu thập/khôi phục password thật rồi thử dò trên người dùng. Có thể dùng tài khoản tổng hợp, password giả, mẫu được cho phép và các phép đo hệ thống/chi phí để nghiên cứu kỹ thuật. Không tạo bộ dữ liệu bí mật mới chỉ để “đánh giá strength”.

## 12. Thiết kế thí nghiệm policy an toàn và có khả năng diễn giải

### 12.1. Viết giả thuyết cụ thể

Ví dụ:

> “Thay quy tắc ký tự bắt buộc bằng chính sách cho passphrase, khuyến khích password manager và kiểm tra blocklist sẽ giảm tỷ lệ credential mới khớp tập tham chiếu bị lộ, trong khi completion rate và first-login success không giảm quá ngưỡng guardrail.”

Phải định nghĩa **metric chính** trước khi xem dữ liệu; nếu chọn chỉ số có kết quả đẹp nhất sau thử nghiệm, dễ dẫn tới kết luận thiên lệch.

### 12.2. Chọn nhóm so sánh mà không cố tình làm yếu bảo mật

Có thể sử dụng:

- **Canary rollout:** áp dụng cho nhóm nhỏ, đo guardrail và tiến tới các nhóm lớn hơn.
- **A/B test giữa hai phương án đều đạt mức bảo mật tối thiểu:** không cố tình tắt kiểm soát bắt buộc chỉ để tạo control.
- **Trước–sau có điều chỉnh:** khi không thể chia nhóm, đánh dấu thời điểm và các thay đổi đồng thời.
- **Cohort theo phiên bản policy:** theo dõi người dùng đăng ký dưới policy khác nhau, có điều chỉnh thời gian/thiết bị/rủi ro.
- **Shadow evaluation trong vùng tin cậy:** kiểm tra thêm policy mới trên password ứng viên ở cùng request **mà không lưu password**, chỉ ghi verdict tổng hợp; không làm thay đổi quyết định chính thức.

Nếu shadow policy chặn một mật khẩu đã biết bị lộ trong khi policy chính vẫn cho qua, cần cân nhắc nghĩa vụ bảo vệ người dùng: **không được giữ một đường yếu rõ ràng chỉ vì muốn thí nghiệm lâu hơn**.

### 12.3. Phân nhóm ổn định và kiểm soát thay đổi

- Randomize hoặc gán cohort theo **account/flow** phù hợp và giữ ổn định để không thấy hai policy trái ngược ở mỗi lần retry.
- Chọn population đủ điều kiện trước khi nhìn outcome.
- Ghi `policy_id`, `variant`, `assigned_at` và `exposure_at` riêng nếu khác nhau.
- Kiểm tra cân bằng nhóm ban đầu theo thiết bị, sản phẩm, phân khúc rủi ro; không thu thập thêm dữ liệu nhạy cảm chỉ để cân bằng.
- Không đồng thời sửa UX, captcha, KDF cost và rate limiting nếu mục tiêu là đo riêng một quy tắc.
- Xác định thời hạn quan sát và guardrails/stop conditions trước rollout.
- Tránh dùng dữ liệu chỉ từ **người hoàn thành** để kết luận cho toàn bộ người bắt đầu.

### 12.4. Những vấn đề thống kê thường gặp

- **Selection bias:** người bỏ dở không có password cuối nên sẽ không nằm trong metric password quality.
- **Survivorship bias:** chỉ xem những tài khoản vẫn hoạt động sau 30 ngày.
- **Confounding:** nhóm mới có nhiều người dùng password manager hoặc ít bot hơn.
- **Multiple comparisons:** thử quá nhiều KPI và chỉ công bố chỉ số có vẻ tốt.
- **Low base-rate:** account takeover hiếm, biến động vài sự cố có thể thay đổi phần trăm lớn.
- **Novelty effect:** người dùng mới thấy UI thay đổi nên hành vi ngắn hạn khác dài hạn.
- **Delayed outcomes:** reset, recovery hoặc bị chiếm quyền xảy ra sau thời gian thí nghiệm.
- **Interference:** một người dùng có nhiều tài khoản/thiết bị và nhìn thấy cả hai policy.

Một dashboard không tự loại bỏ những sai lệch này. Cần người phân tích và chuyên gia bảo mật xem **cả nguyên nhân lẫn kết quả**.

## 13. Ví dụ số liệu giả định: lựa chọn giữa hai policy

Giả sử đội sản phẩm có hai phương án **đều đáp ứng mức an toàn tối thiểu được phê duyệt**:

- **A – hiện hành:** yêu cầu nhiều nhóm ký tự, một bộ blocklist cơ bản.
- **B – thử nghiệm:** hỗ trợ passphrase và password manager tốt hơn, bỏ ràng buộc ký tự không có lợi ích rõ, blocklist rộng hơn trong ranh giới quyền riêng tư.

Trong một thử nghiệm giả định, mỗi nhóm có **20.000 hành trình đăng ký đủ điều kiện đã được phơi nhiễm policy**. Người dùng chỉ được tính **một lần** theo flow chính; không lấy tổng số request làm mẫu số.

| Chỉ số (số liệu giả định) | Nhóm A | Nhóm B |
|---|---:|---:|
| Hành trình đăng ký đủ điều kiện | 20.000 | 20.000 |
| Hoàn tất đăng ký | 16.000 | 17.200 |
| Completion rate | 80,0% | 86,0% |
| Credential hoàn tất và được đánh giá với **tập tham chiếu độc lập** | 16.000 | 17.200 |
| Credential khớp tập tham chiếu | 400 | 86 |
| Match rate trong nhóm đã được đánh giá | 2,50% | 0,50% |
| Có yêu cầu hỗ trợ liên quan password trong 30 ngày | 160 | 155 |
| Support incidence / tài khoản hoàn tất | 1,00% | 0,90% (xấp xỉ) |

**Cách tính:**

```text
Completion(A) = 16.000 / 20.000 = 80%
Completion(B) = 17.200 / 20.000 = 86%
Chênh lệch = +6 điểm phần trăm

Breach-match(A) = 400 / 16.000 = 2,5%
Breach-match(B) = 86 / 17.200 = 0,5%
Chênh lệch = -2,0 điểm phần trăm

Support(A) = 160 / 16.000 = 1,0%
Support(B) = 155 / 17.200 ≈ 0,901%
```

### 13.1. Có thể kết luận gì?

Trong mẫu giả định, B có **completion cao hơn** và **ít credential khớp tập tham chiếu hơn** ở nhóm đã hoàn tất. Số lượng support case tuyệt đối gần tương đương, còn tỷ lệ trên account hoàn tất thấp hơn nhẹ.

**Không thể** từ các bảng này khẳng định:

- B giảm account takeover 80% hay một con số cụ thể.
- Mọi password được B chấp nhận đều mạnh.
- B gây cải thiện duy nhất nhờ bỏ quy tắc ký tự, vì B cũng thay blocklist và UX.
- Tỷ lệ support của B chắc chắn cải thiện có ý nghĩa thống kê.
- Nhóm bỏ dở trong B có chất lượng password tốt hơn.
- Kết quả sẽ giống hệt với tài khoản có MFA, mobile cũ, người dùng quốc tế hoặc thời gian dài hơn.

### 13.2. Những câu hỏi cần hỏi trước khi rollout

1. Tập tham chiếu được cập nhật thế nào, và có độc lập với bộ blocklist của B không?
2. Hai nhóm có cùng tỷ lệ trình quản lý mật khẩu và thiết bị không?
3. Kết quả hỗ trợ 30 ngày có đủ thời gian quan sát cho mọi người dùng không?
4. Có lỗi Unicode, autofill hoặc password reset chưa xuất hiện ở dữ liệu signup không?
5. Hệ thống có đạt guardrail KDF p95/p99 và memory peak không?
6. Login success và account recovery của cả hai nhóm có khác nhau không?
7. Có cần dùng khoảng tin cậy/kiểm định thống kê với thiết kế thử nghiệm và nhiều chỉ số không?

**Kết luận phù hợp:** kết quả giả định là tín hiệu tốt để cân nhắc mở rộng thử nghiệm có kiểm soát, **không phải bằng chứng tuyệt đối** rằng mọi rủi ro đã giảm.

## 14. SQL minh họa: tính KPI với đúng mẫu số

Giả sử một bảng phân tích **đã được tối thiểu hóa dữ liệu** ghi **một dòng cho mỗi hành trình được gán policy**. Các cờ `completed`, `reference_evaluated`, `reference_breached_match` được sinh từ hệ thống tin cậy mà **không lưu password hoặc raw hash**.

```sql
-- PostgreSQL minh họa. Không chạy trực tiếp trên database production.
-- Mỗi hàng tương ứng MỘT hành trình đã phơi nhiễm policy.
-- Các cờ outcome đã được xử lý tối thiểu hóa và phân quyền.
SELECT
    policy_variant,
    COUNT(*) AS exposed_flows,
    COUNT(*) FILTER (WHERE completed) AS completed_flows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE completed)
        / NULLIF(COUNT(*), 0),
        2
    ) AS completion_pct,
    COUNT(*) FILTER (
        WHERE completed AND reference_evaluated
    ) AS evaluated_credentials,
    COUNT(*) FILTER (
        WHERE completed AND reference_evaluated
              AND reference_breached_match
    ) AS breached_matches,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE completed AND reference_evaluated
                  AND reference_breached_match
        )
        / NULLIF(COUNT(*) FILTER (
            WHERE completed AND reference_evaluated
        ), 0),
        2
    ) AS breached_match_pct
FROM password_policy_flow_metrics
WHERE exposed_at >= :start_time
  AND exposed_at < :end_time
  AND eligible_at_assignment = TRUE
GROUP BY policy_variant
ORDER BY policy_variant;
```

### 14.1. Dữ liệu nào không được có trong bảng?

**Không lưu** `password`, `new_password`, `SHA1(password)`, `password_hash`, salt/digest, OTP, reset token, session token hoặc toàn bộ form body trong bảng phân tích này.

Nếu cần join nhiều event, dùng định danh giả danh với quyền truy cập và retention có kiểm soát; chỉ lưu cờ và nhóm lý do cần cho mục tiêu đánh giá. Kiểm tra nguy cơ tái nhận diện ở nhóm nhỏ.

### 14.2. Đếm flow, không đếm retry

Nếu một người thử 5 password trong cùng flow, bảng trên vẫn nên có **một hàng exposure**, còn chỉ số attempts có thể được tính riêng trên event tổng hợp. Nếu ingest event thô, cần deduplicate theo event/flow ID trước khi tính completion rate.

Để so support trong **30 ngày sau hoàn tất**, chỉ lấy những account đã có đủ 30 ngày quan sát hoặc dùng phương pháp phân tích sự kiện theo thời gian phù hợp; không đếm người hoàn tất hôm qua như đã hoàn toàn không phát sinh support trong tháng.

## 15. Python minh họa: tỷ lệ, chênh lệch và khoảng tin cậy

Code sau chỉ xử lý **số liệu giả định dạng đếm**, không đọc hay tạo password. Một khoảng tin cậy cho từng tỷ lệ giúp người đọc thấy **độ không chắc chắn lấy mẫu**, nhưng không tự chữa selection bias, confounding hoặc lỗi đo.

```python
from math import sqrt

def rate(numerator: int, denominator: int) -> float:
    if not (0 <= numerator <= denominator) or denominator == 0:
        raise ValueError("Số đếm không hợp lệ")
    return numerator / denominator

def wilson_95(successes: int, trials: int):
    """Wilson interval xấp xỉ 95% cho tỷ lệ nhị phân."""
    p = rate(successes, trials)
    z = 1.96
    z2 = z * z
    den = 1 + z2 / trials
    center = (p + z2 / (2 * trials)) / den
    half = (
        z * sqrt(p * (1 - p) / trials + z2 / (4 * trials * trials))
        / den
    )
    return max(0.0, center - half), min(1.0, center + half)

control = {
    "exposed": 20_000,
    "completed": 16_000,
    "evaluated": 16_000,
    "breached_matches": 400,
    "support_cases": 160,
}
variant = {
    "exposed": 20_000,
    "completed": 17_200,
    "evaluated": 17_200,
    "breached_matches": 86,
    "support_cases": 155,
}

for name, group in [("A", control), ("B", variant)]:
    completion = rate(group["completed"], group["exposed"])
    breached = rate(
        group["breached_matches"], group["evaluated"]
    )
    support = rate(group["support_cases"], group["completed"])
    print(name, {
        "completion_pct": round(100 * completion, 2),
        "breached_match_pct": round(100 * breached, 2),
        "support_pct": round(100 * support, 2),
        "completion_wilson_95": wilson_95(
            group["completed"], group["exposed"]
        ),
        "breached_wilson_95": wilson_95(
            group["breached_matches"], group["evaluated"]
        ),
    })

completion_difference_pp = 100 * (
    rate(variant["completed"], variant["exposed"])
    - rate(control["completed"], control["exposed"])
)
match_difference_pp = 100 * (
    rate(variant["breached_matches"], variant["evaluated"])
    - rate(control["breached_matches"], control["evaluated"])
)
print("Completion difference (pp):", completion_difference_pp)
print("Breach-match difference (pp):", match_difference_pp)
```

### 15.1. Giới hạn của code

- Wilson interval tính trên **nhị phân độc lập theo giả định xấp xỉ**, không mô hình hóa clustering, retry, seasonality hay sự phụ thuộc giữa account.
- Không nên đọc hai khoảng tin cậy riêng rồi coi việc chúng chồng lấn/không chồng lấn là **kiểm định đầy đủ của hiệu số**.
- Nếu exposure được gán theo tổ chức hoặc người dùng có nhiều account, cần phương pháp thống kê phù hợp với **cluster**.
- Tỷ lệ breached-match ở đây chỉ tính trong nhóm **đã hoàn tất và được đánh giá**; đó không phải ước lượng không thiên lệch cho mọi người bắt đầu.
- Nên đăng ký trước mục tiêu/guardrail và cách phân tích thay vì thay nhiều cửa sổ cho tới khi kết quả có vẻ tốt.

**Các con số và code trên chỉ để học cách đo**, không phải bằng chứng thực nghiệm về một chính sách thực tế.

## 16. Từ số liệu đến quyết định rollout, rollback và cải tiến

### 16.1. Đặt ngưỡng quyết định trước khi triển khai

Ví dụ nhóm dự án có thể xác định:

- Mục tiêu: giảm tỷ lệ mật khẩu khớp blocklist độc lập ở credential mới.
- Guardrail UX: completion không thấp hơn mức đã thống nhất; tỷ lệ người dùng bị khóa hoặc phải gọi hỗ trợ không tăng đáng kể.
- Guardrail vận hành: p95/p99 KDF, memory peak, CPU saturation và login error không vượt ngân sách.
- Guardrail bảo mật: không cho phép password đã biết bị lộ do outage được ngầm nhận là NOT_FOUND; không bỏ MFA/reauth.
- Guardrail quyền riêng tư: không có password/raw hash/secret trong telemetry và egress không được phê duyệt.

Không có bộ **giá trị phần trăm cố định** phù hợp mọi tổ chức. Ngưỡng phụ thuộc quy mô, mức rủi ro, chi phí hỗ trợ và năng lực xử lý sự cố.

### 16.2. Canary và feature flag

```mermaid
flowchart TD
    A["Xác định threat model và hypothesis"]
    B["Đăng ký trước KPI/guardrails, chuẩn bị telemetry an toàn"]
    C["Pilot trên nhóm nhỏ có recovery hỗ trợ"]
    D["Đo security + UX + KDF"]
    E{"Guardrails ổn và có tín hiệu cải thiện?"}
    F["Điều tra/rollback một cách an toàn"]
    G["Mở rộng cohort từng bước"]
    H["Theo dõi 30/60/90 ngày, phân khúc"]
    I["Duy trì, điều chỉnh hoặc thay thế policy"]
    A --> B --> C --> D --> E
    E -- "Không" --> F --> B
    E -- "Có" --> G --> H --> I
```

Feature flag cần bao phủ **server-side enforcement**, không chỉ thông báo UI. Nếu người dùng đăng ký bằng một policy mà API mobile áp dụng policy khác, kết quả thí nghiệm và bảo mật đều không đáng tin.

### 16.3. Rollback không được làm yếu dữ liệu đã lưu

Nếu policy mới tạo hash Argon2id với profile cao hơn, rollback giao diện hoặc rule password **không làm password hash đã lưu trở lại scheme cũ**. Verifier sau rollback phải tiếp tục đọc được hash mới; nếu không, người dùng hợp lệ sẽ không đăng nhập được.

Cần canary compatibility, định dạng hash có version và kế hoạch rollback. **Không cho phép fallback xuống MD5/SHA-1 không phù hợp** hoặc chấp nhận password cũ chỉ để cứu tỷ lệ login.

### 16.4. Nếu metric xấu thì xử lý theo nguyên nhân

- **Completion giảm, nhiều TOO_SHORT:** xem lại thông điệp UX, chính sách độ dài và hỗ trợ password manager.
- **Nhiều LOOKUP_UNAVAILABLE:** tăng độ sẵn sàng/cache/snapshot của breached-password screening, phân biệt UNKNOWN.
- **KDF p99 tăng, OOM:** kiểm tra concurrency, memory budget và nhóm hash profile, không giảm bảo mật một cách mù quáng.
- **False-positive lockout tăng:** điều chỉnh rate limiting nhiều chiều, challenge và cơ chế phục hồi.
- **ATO tăng:** xem credential stuffing, recovery, MFA và session; không kết luận ngay do password length.
- **Support tăng sau yêu cầu rotation:** kiểm tra tài khoản bị mất quyền, thay đổi hành vi và các nhóm người dùng.

## 17. Tình huống thực hành: “Password mạnh hơn” nhưng sự cố tăng

Một doanh nghiệp giả định áp dụng policy mới:

- Tăng độ dài tối thiểu và ép chữ hoa/số/ký tự đặc biệt.
- Buộc đổi password sau mỗi khoảng thời gian ngắn.
- Tắt paste ở form đổi password.
- Nâng cost bcrypt mà không tăng ngân sách CPU.
- Vẫn cho phép reset password bằng email không có xác minh bổ sung ở tài khoản nhạy cảm.
- Sau rollout, dashboard cho thấy “99,8% password mới đạt complexity rule”.

**Nhưng** login failure tăng, support ticket tăng và KDF pool thường bão hòa. Một số người dùng báo phải ghi password ra ghi chú hoặc tạo chuỗi dễ đoán với số tăng dần.

### 17.1. Vì sao metric complexity đánh lừa?

Tỷ lệ đáp ứng rule cao có thể chỉ vì người dùng **buộc phải tuân thủ**. Nó không nói password đủ khó đoán, chưa bị lộ, không bị tái sử dụng hay đã kháng phishing.

Tắt paste có thể cản password manager; rotation quá thường xuyên có thể làm người dùng chọn mẫu dễ dự đoán. Đồng thời cost bcrypt tăng tạo độ trễ server, khiến đăng nhập lỗi **dù password đúng** khi hệ thống quá tải.

Luồng email recovery yếu vẫn có thể bị lợi dụng, nên các cải thiện hình thức ở password không loại bỏ đường tấn công này.

### 17.2. Thiết kế đánh giá lại

1. Phân loại riêng lỗi password policy, lỗi KDF/resource, MFA/recovery và bot traffic.
2. Kiểm tra tập mật khẩu bị lộ **trong vùng tin cậy**, thu số liệu tổng hợp không log password.
3. Đo completion, password-setting attempts, legitimate login success, support và false-positive lockout.
4. Đo KDF latency/memory theo profile và concurrency; xác định chi phí cần capacity plan.
5. Thử nghiệm chính sách cho passphrase/password manager tốt hơn và denylist mạnh hơn, **không hạ mức an toàn tối thiểu**.
6. Củng cố recovery, MFA/passkey và session revocation, xem xét account takeover theo thời gian.
7. Rollout từng nhóm, theo dõi guardrails và giữ khả năng rollback mà không làm mất tương thích password hash.

**Kết luận tình huống:** policy tốt không phải policy có **nhiều ràng buộc nhất**. Policy tốt là policy giảm rủi ro đoán/xâm nhập với chi phí và tác dụng phụ có thể kiểm soát, được đánh giá bằng số liệu đúng nghĩa.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Tỷ lệ đạt complexity rule cao là policy tốt” | Chỉ đo tuân thủ rule; chưa chứng minh password khó đoán |
| “Password dài là entropy cao” | Chuỗi dài vẫn có thể phổ biến hoặc dự đoán được |
| “Càng nhiều password bị chặn càng tốt” | Có thể chặn cả passphrase mạnh và làm tăng drop-off |
| “Cứ ép đổi password thường xuyên thì an toàn” | Có thể tăng mẫu biến thể dễ đoán; cần xét sự cố và policy |
| “Password manager/paste làm yếu bảo mật” | Có thể giúp tạo credential dài, riêng cho từng dịch vụ |
| “NOT_FOUND trong breached corpus nghĩa là chưa bao giờ lộ” | Dữ liệu có giới hạn độ phủ/độ mới; UNKNOWN là trạng thái khác |
| “Đo strength phải log mọi password để phân tích” | Telemetry nên chỉ giữ verdict/metadata tối thiểu, không lưu secret |
| “Argon2id với cost cao giải quyết mọi password yếu” | KDF tăng chi phí đoán offline; password phổ biến vẫn có rủi ro |
| “Rate-limit nhiều request là giảm ATO đúng bằng số đó” | Số request bị chặn không phải số sự cố đã ngăn |
| “Mọi login failure là lỗi UX” | Bot/credential stuffing có thể chiếm phần lớn failure |
| “Không có ATO trong tuần thử nghiệm tức policy an toàn” | Sự cố hiếm và khó quan sát; cần thời gian/sức mạnh thống kê |
| “Completion tăng nghĩa là an toàn tăng” | Cần outcome bảo mật và guardrails khác |
| “A/B test hai policy khác nhau là đủ chứng minh nguyên nhân” | Cần randomization, kiểm soát thay đổi, đủ mẫu và phân tích bias |
| “Nhóm hoàn tất phản ánh toàn bộ người bắt đầu” | Selection bias: người bỏ dở không có final password |
| “Rollback policy nghĩa là đổi hash mới về hash cũ” | Rollback phải giữ verifier tương thích; không downgrade credential |
| “MFA thay được mọi password-policy control” | MFA bổ sung phòng vệ nhưng không thay KDF, recovery và quản lý phiên |

## 19. Checklist triển khai đánh giá policy

### 19.1. Checklist trước thử nghiệm

- [ ] Đã định nghĩa threat model: offline guessing, online brute-force, credential stuffing, phishing và recovery.
- [ ] Đã tách chính sách lựa chọn password, chính sách KDF và chính sách login/session.
- [ ] Có `policy_id`, cohort/assignment và thời điểm exposure đáng tin.
- [ ] KPI có population, numerator, denominator và time window rõ.
- [ ] Có **một hoặc vài primary outcomes đăng ký trước**, không chọn theo kết quả.
- [ ] Có guardrails bảo mật, UX, KDF tài nguyên, quyền riêng tư và khả năng phục hồi.
- [ ] Các biến thể thử nghiệm đều đáp ứng mức an toàn tối thiểu; không cố tình tắt kiểm soát bắt buộc.
- [ ] Thống nhất tiêu chí blocklist/độ mới và cách xử lý LOOKUP_UNAVAILABLE.
- [ ] Không ghi plaintext password, full hash/digest, OTP, session token hoặc reset token vào telemetry.
- [ ] Kiểm tra user journey với password manager, autofill, paste, Unicode và thiết bị hỗ trợ tiếp cận.
- [ ] Tách flow-level, account-level và attempt-level; có deduplication.
- [ ] Có kế hoạch theo dõi sau 30/60/90 ngày và các outcome trễ.
- [ ] Có phương án rollout, rollback và compatibility cho các KDF profile đang tồn tại.

### 19.2. Checklist khi vận hành

- [ ] Dùng password KDF chuyên dụng với salt ngẫu nhiên riêng và cost đã benchmark.
- [ ] Verify hash cũ theo salt/cost lưu trong credential, rehash mới bằng salt/cost chính sách hiện hành.
- [ ] Giới hạn KDF đồng thời, bounded queue, backpressure và memory budget.
- [ ] Chống credential stuffing/rate limiting mà không tạo lockout DoS không kiểm soát.
- [ ] Có recovery được bảo vệ, MFA/passkey và session revocation theo rủi ro.
- [ ] Báo cáo account takeover xác nhận theo mẫu số account-time phù hợp, nói rõ thiếu dữ liệu.
- [ ] Phân tích kết quả theo phân khúc cần thiết nhưng bảo vệ quyền riêng tư nhóm nhỏ.
- [ ] Đọc cùng security outcome, UX guardrails và hạ tầng; không chỉ một điểm strength.
- [ ] Có dashboard phân biệt policy reject, KDF error, DB outage, rate-limit và người dùng bỏ dở.
- [ ] Thực hiện kiểm thử end-to-end với account/password giả, không thu thập credential thật.
- [ ] Khi sửa rule, có giả thuyết, người phụ trách và quyết định theo bằng chứng.

## 20. Câu hỏi tự kiểm tra

1. Vì sao một policy yêu cầu chữ hoa/số/ký tự đặc biệt có thể có tỷ lệ “đạt rule” cao nhưng vẫn không bảo vệ tốt?
2. Phân biệt ba lớp: policy lựa chọn password, password KDF và chính sách login/session.
3. Thước đo nào phù hợp hơn với nguy cơ đoán ngoại tuyến và thước đo nào phù hợp với credential stuffing?
4. Vì sao không nên log password, SHA-1(password) hoặc raw password hash để làm analytics?
5. Nếu người dùng đề xuất password ba lần trong một flow, tử số và mẫu số cho completion rate là gì?
6. Vì sao tỷ lệ password bị chặn cao chưa phải thành công về bảo mật?
7. Tại sao cần đánh giá blocklist bằng dữ liệu tham chiếu độc lập thay vì chỉ dùng chính danh sách đang chặn?
8. Điều gì khiến một password 20 ký tự vẫn có thể dễ đoán?
9. Một tăng trưởng login failures có thể đến từ những yếu tố nào ngoài password policy?
10. Vì sao password manager, paste và passphrase dài cần được kiểm thử trong rollout?
11. KDF cost cao có thể gây rủi ro gì khi có nhiều phép Argon2id hoặc scrypt cùng chạy?
12. Với 8 phép KDF cùng lúc dùng 64 MiB mỗi phép, phần memory cost thuật toán ước tính là bao nhiêu?
13. Vì sao account takeover là outcome quan trọng nhưng thường khó kết luận sau một thử nghiệm ngắn?
14. Khi nào cần dùng account-months làm mẫu số thay vì số request?
15. Trong ví dụ giả định, completion B hơn A bao nhiêu điểm phần trăm?
16. Vì sao việc support case tuyệt đối giảm không nhất thiết chứng minh tỷ lệ hỗ trợ giảm có ý nghĩa?
17. Selection bias xuất hiện như thế nào khi chỉ đánh giá mật khẩu của những người hoàn tất đăng ký?
18. Khi dùng A/B test, vì sao cần cố định nhóm, theo dõi thay đổi đồng thời và xác định guardrails trước?
19. Vì sao rollback policy không được làm verifier không đọc được hash mới?
20. Một policy được xem là hiệu quả khi nào ngoài điều kiện “mật khẩu đáp ứng regex”?

**Ghi nhớ:** **Đánh giá hiệu quả password policy là đánh giá tác động thực tế, không chấm điểm độ khó của biểu mẫu.** Hãy đo mức password dễ đoán/đã lộ, trải nghiệm người dùng, tình trạng tài khoản bị chiếm, false-positive và chi phí vận hành với mẫu số và thời gian rõ ràng. Giữ bí mật mật khẩu khỏi analytics; hỗ trợ passphrase/password manager, blocklist phù hợp; tiếp tục dùng Argon2id, bcrypt, scrypt hoặc PBKDF2 với salt/work factor đúng; đánh giá cả anti-abuse, MFA, recovery và session. Một policy tốt phải **có bằng chứng giảm rủi ro mà không tạo tác dụng phụ không chấp nhận được**.
