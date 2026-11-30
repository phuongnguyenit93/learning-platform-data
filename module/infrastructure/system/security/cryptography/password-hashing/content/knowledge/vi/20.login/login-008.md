# Phát hiện hành vi bất thường trong luồng đăng nhập

## 1. Vì sao một password hash mạnh vẫn chưa đủ?

Một dịch vụ dùng Argon2id với salt ngẫu nhiên và chi phí CPU/RAM phù hợp đã nâng đáng kể giá phải trả cho mỗi lần đoán mật khẩu **ngoại tuyến** nếu database bị lộ. Nhưng kẻ tấn công có thể không cần lấy được database: họ có thể thử thông tin đăng nhập qua API, dùng mật khẩu từ các vụ lộ dữ liệu khác, hoặc khai thác phiên đăng nhập bị đánh cắp.

Ví dụ, trong vòng vài phút, hệ thống thấy 200 tài khoản khác nhau đều đăng nhập thất bại từ cùng một cụm mạng, mỗi tài khoản chỉ bị thử một vài lần. Nếu chỉ đếm số lần sai **trên từng tài khoản**, hệ thống có thể không phát hiện được chiến dịch này. Ngược lại, một người dùng hợp lệ đi công tác, đổi mạng di động và đăng nhập bằng thiết bị mới có thể trông khác thường nhưng không phải kẻ tấn công.

**Phát hiện hành vi bất thường** là quá trình thu thập tín hiệu từ các lần đăng nhập, tìm ra các mẫu đáng ngờ so với chính sách/bối cảnh thông thường và áp dụng phản ứng phù hợp: theo dõi, giới hạn tốc độ, yêu cầu xác thực bổ sung, bảo vệ phiên hoặc điều tra. Đây là một **lớp phòng thủ bổ sung**, không phải phép thay thế password hashing hay MFA.

Bài thuộc chương **Đăng nhập** của mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Sau bài này, bạn sẽ biết:

1. Phân biệt brute force, password spraying, credential stuffing và hành vi bất thường sau xác thực.
2. Chọn các tín hiệu hữu ích, hiểu hạn chế của IP, thiết bị, địa lý và thời điểm truy cập.
3. Kết hợp **rate limit, risk scoring, MFA và bảo vệ phiên** mà không làm lộ tài khoản tồn tại hay gây DoS.
4. Ghi log/đo lường có trách nhiệm; xây quy tắc phát hiện, kiểm thử và xử lý dương tính giả.
5. Tích hợp với **Argon2id, bcrypt, scrypt, PBKDF2**, salt, work factor và lộ trình nâng cấp hash.

**Nguyên tắc trọng tâm:** một tín hiệu lạ không tự chứng minh gian lận. Hãy dựa vào **nhiều tín hiệu độc lập, mức độ chắc chắn, hậu quả của hành động** và khả năng khôi phục của người dùng thật.

## 2. Mô hình đe dọa: những hành vi cần nhận diện

Các chiến dịch đăng nhập nguy hiểm có thể trông rất khác nhau:

| Hành vi | Biểu hiện thường gặp | Vì sao một bộ đếm đơn lẻ dễ bỏ sót? |
| --- | --- | --- |
| **Brute force nhắm một tài khoản** | Nhiều mật khẩu thử trên cùng tài khoản trong khoảng thời gian ngắn | Dễ thấy theo tài khoản, nhưng có thể phân tán IP hoặc kéo dài thời gian |
| **Password spraying** | Một vài mật khẩu phổ biến được thử trên **nhiều tài khoản** | Mỗi tài khoản chỉ có 1–2 lần thất bại, dưới ngưỡng khóa tài khoản |
| **Credential stuffing** | Tự động dùng cặp username/password lấy từ các nguồn đã lộ | Có thể có lần đăng nhập đúng; tỷ lệ thành công/thất bại thay đổi theo chất lượng danh sách |
| **Tấn công phân tán, cường độ thấp** | Thử chậm từ nhiều địa chỉ, thiết bị hoặc mạng | Ngưỡng tính theo một IP/tài khoản trong 5 phút có thể không đủ |
| **Chiếm tài khoản đã có mật khẩu** | Đăng nhập đúng nhưng từ môi trường lạ, sau đó thay email/MFA | Chỉ kiểm tra mật khẩu đúng/sai không phát hiện việc sử dụng trái phép |
| **Lạm dụng API/DoS** | Rất nhiều lần xác minh mật khẩu gây quá tải CPU/RAM | Password KDF mạnh cũng khiến server phải trả tài nguyên cho từng request |
| **Tái sử dụng phiên bị đánh cắp** | Token/session hoạt động từ bối cảnh khó giải thích, không có bước nhập mật khẩu | Sự kiện `login` không quan sát được mọi hành vi chiếm quyền |

Đừng đánh đồng «đăng nhập thất bại nhiều lần» với «đã bị xâm nhập», hay «mật khẩu đúng» với «người dùng hợp pháp». Cần đánh giá cả **sự kiện đăng nhập** và **hành vi nhạy cảm sau khi cấp phiên**.

### Online guessing khác offline cracking

```text
ONLINE:
  Kẻ tấn công -> POST /login -> ứng dụng verify -> phản hồi
  Phòng thủ: rate limit, phân tích bất thường, MFA, bảo vệ session.

OFFLINE:
  Kẻ tấn công có bản sao salt/hash -> tự thử ứng viên trên máy của họ
  Phòng thủ: mật khẩu khó đoán + salt riêng + KDF có work factor đủ mạnh.
```

Argon2id/scrypt tiêu tốn bộ nhớ và CPU theo cấu hình; bcrypt/PBKDF2 tăng chủ yếu chi phí tính toán. Các thuật toán này nâng chi phí đoán ngoại tuyến, nhưng **không tự phát hiện bot gửi yêu cầu đăng nhập trực tuyến**. Đồng thời, bộ phát hiện bất thường ở API **không giới hạn** chương trình đang thử hash trên bản dump.

## 3. Những tín hiệu hữu ích và giới hạn của chúng

Một hệ thống phát hiện tốt sử dụng cả **tín hiệu theo yêu cầu**, **lịch sử trong cửa sổ thời gian** và **bối cảnh sau xác thực**.

| Nhóm tín hiệu | Ví dụ thu thập | Giá trị và giới hạn |
| --- | --- | --- |
| **Theo tài khoản** | Số lần sai trong 5/15/60 phút; lần đăng nhập đúng gần nhất; số phiên bất thường | Hữu ích cho brute force và thay đổi hành vi, nhưng dễ bị kẻ tấn công cố ý gây khóa tài khoản |
| **Theo nguồn mạng** | IP hoặc prefix, ASN, số tài khoản được thử, lỗi/giây | Hữu ích cho chiến dịch tập trung; NAT, VPN, mạng cơ quan và mạng di động khiến nhiều người chung IP |
| **Theo nhóm tài khoản** | Một nguồn thử nhiều định danh, mật độ lỗi theo tên miền/tổ chức | Có thể phát hiện password spraying; phải giới hạn dữ liệu để tránh lưu thừa định danh |
| **Theo thiết bị/phiên** | Thiết bị đã tin cậy hay mới, khóa passkey/MFA, thay đổi session context | Thiết bị mới có thể là hợp lệ; fingerprint dễ sai, bị giả mạo và có vấn đề quyền riêng tư |
| **Theo địa lý/đường đi mạng** | Quốc gia hoặc vùng ước tính, thay đổi ASN, quãng thời gian giữa hai lần truy cập | GeoIP có sai số, VPN/proxy gây tín hiệu giả; “impossible travel” không phải bằng chứng chắc chắn |
| **Theo thời gian** | Tăng đột biến lưu lượng, nhiều đợt đều đặn, truy cập ngoài giờ thông thường | Múi giờ, ca làm việc, ngày nghỉ và tính mùa vụ tạo biến động hợp lệ |
| **Sau đăng nhập** | Thay MFA, email khôi phục, đổi mật khẩu, token mới, tải dữ liệu nhạy cảm | Có thể nhận ra chiếm tài khoản dù mật khẩu đã đúng; cần bảo vệ thao tác và phiên riêng |
| **Threat intelligence** | Mạng bị ghi nhận lạm dụng, dấu hiệu bot có căn cứ | Danh sách có thể sai/cũ; không nên dùng làm lý do khóa vĩnh viễn duy nhất |

### 3.1. Nhận diện người dùng đúng cách

Không dùng **email dạng rõ** làm khóa lưu trữ mọi bộ đếm nếu không cần. Có thể dùng ID tài khoản nội bộ khi tài khoản tồn tại; với các định danh chưa tồn tại, có thể cân nhắc khóa dẫn xuất từ định danh đã chuẩn hóa bằng **HMAC có khóa riêng của hệ thống** để liên kết các lần thử mà không lưu tên/email nguyên văn trong hệ thống phân tích.

Điều này **không làm dữ liệu tự động vô danh hoàn toàn**: IP, thời gian và khóa định danh vẫn có thể liên quan đến một cá nhân. Cần quyền truy cập, mục đích thu thập, thời hạn lưu và cách bảo vệ khóa HMAC phù hợp. Không dùng salt password hash hoặc pepper password hashing làm khóa phân tích hành vi.

### 3.2. Tránh tuyệt đối hóa IP, vị trí và fingerprint

- Một IP có thể đại diện cho hàng nghìn người phía sau **CGNAT** hoặc gateway công ty; khóa toàn bộ IP dễ gây gián đoạn cho người dùng thật.
- Địa lý IP là **ước lượng**, không xác nhận vị trí thật của thiết bị. VPN, proxy, mạng di động và định tuyến làm thay đổi vị trí quan sát.
- Hai lần đăng nhập gần nhau ở hai quốc gia có thể đến từ đường ra VPN khác nhau hoặc lỗi GeoIP. Chỉ gọi là tín hiệu *impossible travel* đáng quan tâm khi **chất lượng dữ liệu đủ cao** và có các tín hiệu bổ sung.
- Fingerprint thiết bị có thể đổi sau cập nhật trình duyệt, chặn cookie, thay máy hoặc dùng chế độ riêng tư. Không coi fingerprint đơn lẻ là chứng cứ danh tính; hạn chế theo dõi quá mức.

## 4. Thiết kế sự kiện đăng nhập và luồng thu thập

Muốn phát hiện có căn cứ, trước hết phải biết một **sự kiện đăng nhập** diễn ra ở giai đoạn nào. “Mật khẩu đúng” không tương đương “xác thực hoàn tất” nếu còn MFA.

### 4.1. Các sự kiện nên phân biệt

```text
login_attempt_received    -> yêu cầu được nhận và kiểm tra điều kiện đầu vào
password_verify_failed    -> bước mật khẩu không hợp lệ (phản hồi ngoài chung)
password_verify_succeeded -> bước mật khẩu hợp lệ, chưa chắc hoàn tất MFA
login_challenge_required  -> cần MFA/step-up trước cấp phiên
login_completed           -> xác thực hoàn tất, cấp phiên theo chính sách
login_rejected            -> bị từ chối theo chính sách/rate limit
session_risk_detected     -> hành vi bất thường sau khi có phiên
```

Một sự kiện có thể chứa dữ liệu sau, **nếu thực sự cần** cho mục đích bảo mật:

| Trường | Vai trò | Biện pháp bảo vệ |
| --- | --- | --- |
| `event_id`, `timestamp_utc` | Chống đếm trùng, xếp thứ tự sự kiện | Đồng bộ thời gian, ID duy nhất |
| `stage` và `outcome` | Phân biệt sai mật khẩu, bước MFA, hoàn tất đăng nhập | Phân quyền log chi tiết; phản hồi ngoài không lộ trạng thái |
| `account_key` | Liên kết các sự kiện theo định danh | ID nội bộ/HMAC, không cần bản email rõ ở pipeline |
| `network_key`, ASN, vùng ước tính | Nhận diện lưu lượng cùng nguồn | Giới hạn chi tiết và thời hạn lưu dữ liệu cá nhân |
| `device_context` | Xem bối cảnh mới/cũ của phiên | Không lưu fingerprint xâm lấn nếu không có cơ sở cần thiết |
| `rule_ids`, `risk_score`, `action` | Giải thích vì sao hệ thống phản ứng | Chỉ dùng nội bộ; không trả cho người gọi |
| `trace_id` | Liên kết với hoạt động vận hành | Không chứa mật khẩu, token, raw cookie |

**Tuyệt đối không ghi** mật khẩu người dùng nhập, mật khẩu đã chuẩn hóa, hash trung gian, pepper, secret KMS, mã OTP, mã khôi phục, reset token hoặc session cookie vào log bảo mật.

### 4.2. Kiến trúc minh họa

```mermaid
flowchart TD
    A["POST /login qua TLS"] --> B["Validate input và hạn mức tài nguyên"]
    B --> C["Tra cứu trạng thái/các bộ đếm rủi ro gần đây"]
    C --> D{"Được phép tiếp tục verify?"}
    D -->|Không| E["Điều tiết/từ chối bằng phản hồi chung"]
    D -->|Có| F["Verify password hash theo thuật toán/salt/cost đã lưu"]
    F --> G["Ghi sự kiện có kiểm soát và cập nhật bộ đếm"]
    G --> H["Đánh giá tín hiệu rủi ro"]
    H --> I{"Mật khẩu hợp lệ và tài khoản thật?"}
    I -->|Không| J["Lỗi chung, không cấp phiên"]
    I -->|Có| K{"Có cần step-up?"}
    K -->|Có| L["Yêu cầu MFA/challenge theo chính sách"]
    K -->|Không| M["Hoàn tất các chính sách xác thực"]
    L --> M
    M --> N["Cấp phiên và theo dõi rủi ro sau đăng nhập"]
    E --> O["Metrics và giám sát có giới hạn dữ liệu"]
    J --> O
    N --> O
```

Sơ đồ thể hiện **kiến trúc khái niệm**, không phải thứ tự bất biến cho mọi sản phẩm. Ví dụ, sự kiện `password_verify_succeeded` được ghi sau khi verify nhưng trước MFA; chỉ ghi `login_completed` sau khi thỏa các bước xác thực bắt buộc. Các hệ thống phân tán có thể xử lý sự kiện bất đồng bộ nhưng bộ **hạn mức an toàn** cho request phải quyết định đủ sớm để tránh quá tải.

## 5. Phát hiện theo cửa sổ thời gian và nhiều chiều

Đơn giản nhất là đếm các sự kiện trong **cửa sổ trượt**: 5 phút, 15 phút hoặc 1 giờ. Nhưng chỉ đếm `failed_attempts(account)` là chưa đủ.

### 5.1. Các nhóm bộ đếm

| Khóa tổng hợp | Chỉ số | Mẫu hành vi gợi ý |
| --- | --- | --- |
| `account_key` | Số lần xác minh sai trong 15 phút | Nhắm một tài khoản |
| `network_key` | Số lần sai và số định danh khác nhau trong 15 phút | Password spraying hoặc credential stuffing tập trung |
| `device_key` (nếu phù hợp) | Số tài khoản được thử và tỷ lệ lỗi | Một thiết bị/bot thử nhiều tài khoản |
| `account_key + network_key` | Số lần sai theo cặp | Tấn công lặp một đích từ một nguồn |
| `organization/tenant` | Lưu lượng bất thường so với đường cơ sở | Chiến dịch nhắm một tổ chức |
| `global` / per-instance | Số phép password KDF đang chạy, độ trễ | DoS hoặc quá tải xác thực |

Để nhận biết một mạng thử nhiều tài khoản, cần **đếm định danh phân biệt**, không chỉ số request. Đếm phải chịu được event trùng, sự kiện đến muộn, đồng hồ lệch và lưu lượng trên nhiều instance; dùng kho bộ đếm có thao tác nguyên tử/thời hạn thay vì dictionary cục bộ của một worker web.

### 5.2. Ví dụ minh họa quy tắc, không phải ngưỡng chuẩn

- **Brute force:** một tài khoản có từ 8 lần xác minh sai trong 15 phút.
- **Password spraying:** cùng nguồn mạng thử từ 12 định danh khác nhau và có từ 25 lần sai trong 15 phút.
- **Credential stuffing đáng ngờ:** một nguồn gửi nhiều cặp định danh/mật khẩu, có tỷ lệ thất bại cao, cùng dấu hiệu tự động hóa; **không yêu cầu 100% thất bại**.
- **Rủi ro sau đăng nhập:** thiết bị chưa từng thấy cộng với thay đổi thông tin khôi phục ngay sau khi hoàn tất đăng nhập.

Các con số chỉ giúp hiểu cách viết quy tắc. **Không lấy nguyên các ngưỡng trên đưa thẳng vào production**: cần baseline của ứng dụng, quy mô người dùng, hành vi hợp lệ, tần suất login và mức rủi ro.

### 5.3. Vì sao cần nhiều cửa sổ?

Ngưỡng 15 phút có thể bắt bot nhanh, nhưng bỏ sót chiến dịch phân tán kéo dài nhiều giờ hoặc ngày. Ngược lại, một sự kiện hiếm trong 24 giờ có thể là hành vi bình thường khi người dùng di chuyển. Kết hợp nhiều cửa sổ **ngắn để bảo vệ tài nguyên tức thời** và **dài để tìm mẫu cường độ thấp**, rồi định kỳ điều chỉnh theo dữ liệu thực.

## 6. Risk scoring: kết hợp tín hiệu nhưng không giả vờ có “độ chính xác tuyệt đối”

Một hệ thống có thể cho mỗi tín hiệu số điểm rủi ro và ánh xạ tổng điểm sang biện pháp phản ứng. Điểm số là **công cụ sắp xếp ưu tiên**, không phải xác suất kẻ tấn công đã chiếm tài khoản nếu chưa được hiệu chuẩn thống kê.

Ví dụ:

| Tín hiệu | Điểm minh họa | Lưu ý |
| --- | ---: | --- |
| Một tài khoản sai nhiều lần trong cửa sổ gần | +25 | Có thể do người dùng quên mật khẩu; không khóa vĩnh viễn |
| Nguồn mạng thử nhiều định danh và có nhiều lỗi | +40 | Có thể là NAT; xem các dấu hiệu khác |
| Thiết bị mới tại thời điểm mật khẩu vừa đúng | +15 | Thiết bị mới là chuyện bình thường |
| Thay đổi địa lý rất bất thường, dữ liệu đủ tin cậy | +20 | VPN/GeoIP làm giả tín hiệu |
| Threat intelligence đáng tin xác định lưu lượng bot | +20 | Dữ liệu có thể cũ và cần xác minh |
| Đổi email khôi phục/MFA ngay sau một phiên rủi ro | +30 | Nên có reauthentication/step-up riêng |

Một cách ánh xạ thử nghiệm:

| Điểm rủi ro minh họa | Hành động có thể xem xét |
| --- | --- |
| `0–24` | Cho phép tiếp tục luồng xác minh bình thường, vẫn theo dõi |
| `25–49` | Theo dõi tăng cường; với lần xác minh đúng, có thể yêu cầu MFA/step-up |
| `50–79` | Điều tiết hoặc challenge bổ sung, ưu tiên biện pháp đảo ngược được |
| `80–100` | Từ chối/tạm hoãn yêu cầu có rủi ro cao; yêu cầu kênh khôi phục an toàn nếu cần |

Đây **không** phải bảng chuẩn an toàn. Một số tín hiệu mạnh về session theft cần hành động ngay cả khi tổng điểm thấp, và một cụm IP bị chia sẻ có thể tạo điểm cao giả. Quy tắc nên có **giới hạn tác động**, khả năng giải thích, kiểm thử và quy trình xử lý khi người dùng bị chặn nhầm.

### 6.1. Ví dụ Python: chấm điểm trên dữ liệu đã tổng hợp

Mã sau **không thực hiện đăng nhập** và không truy cập mật khẩu. Nó chỉ minh họa cách đánh giá một bản tóm tắt sự kiện đã được backend tính từ nguồn tin cậy. Các ngưỡng hoàn toàn là ví dụ để học.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class LoginSignals:
    account_failures_15m: int
    origin_failures_15m: int
    origin_distinct_accounts_15m: int
    unfamiliar_device: bool
    reliable_travel_anomaly: bool
    high_confidence_bot_source: bool


def evaluate_risk(signals: LoginSignals) -> tuple[int, list[str]]:
    # Bộ đếm phải đến từ hệ thống nội bộ đã validate,
    # không lấy trực tiếp từ body request.
    if min(
        signals.account_failures_15m,
        signals.origin_failures_15m,
        signals.origin_distinct_accounts_15m,
    ) < 0:
        raise ValueError("Counters must be nonnegative")

    score = 0
    reasons: list[str] = []

    if signals.account_failures_15m >= 8:
        score += 25
        reasons.append("repeated_account_failures")

    if (signals.origin_failures_15m >= 25
            and signals.origin_distinct_accounts_15m >= 12):
        score += 40
        reasons.append("multi_account_failures")

    if signals.unfamiliar_device:
        score += 15
        reasons.append("new_device")

    if signals.reliable_travel_anomaly:
        score += 20
        reasons.append("travel_anomaly")

    if signals.high_confidence_bot_source:
        score += 20
        reasons.append("bot_source")

    return min(score, 100), reasons


def suggested_response(score: int) -> str:
    # Kết quả để công cụ policy cân nhắc, KHÔNG tự cấp session.
    if score >= 80:
        return "temporary_restriction_and_review"
    if score >= 50:
        return "throttle_or_step_up"
    if score >= 25:
        return "enhanced_monitoring_or_step_up"
    return "normal_flow"
```

Một vài ca minh họa:

```python
ordinary = LoginSignals(0, 1, 1, False, False, False)
spraying = LoginSignals(2, 40, 20, False, False, True)
new_device = LoginSignals(0, 0, 0, True, False, False)

assert evaluate_risk(ordinary)[0] == 0
assert evaluate_risk(spraying)[0] == 60
assert suggested_response(evaluate_risk(spraying)[0]) == "throttle_or_step_up"
assert suggested_response(evaluate_risk(new_device)[0]) == "normal_flow"
```

**Đọc đúng ví dụ:** điểm `15` của thiết bị mới **không** khiến hệ thống tự từ chối đăng nhập. Một nguồn có nhiều lỗi trên nhiều tài khoản bị đánh dấu để kiểm soát tải/step-up, không nhất thiết chặn mọi người dùng chung mạng. Thứ tự đánh giá **trước hay sau mật khẩu đúng**, cách lưu counter và quyền thực hiện hành động cần là quyết định của hệ thống policy ở production.

## 7. Phản ứng theo rủi ro: từ điều tiết đến MFA và bảo vệ phiên

Mục tiêu không phải chặn càng nhiều càng tốt, mà là **giảm xác suất chiếm tài khoản và hạn chế ảnh hưởng tới người dùng hợp lệ**.

### 7.1. Một thang phản ứng thực tế

1. **Quan sát:** ghi sự kiện và tăng mức giám sát khi tín hiệu yếu; không ép người dùng giải thử thách vì chỉ đổi thiết bị.
2. **Điều tiết tốc độ:** giới hạn số lần thử theo tài khoản, nguồn mạng, tenant và tổng năng lực hệ thống; sử dụng cơ chế có thời gian hết hạn.
3. **Step-up authentication:** sau khi mật khẩu hợp lệ nhưng bối cảnh rủi ro, yêu cầu yếu tố xác thực mạnh hơn (ví dụ passkey hoặc phương thức MFA phù hợp).
4. **Bảo vệ thao tác nhạy cảm:** yêu cầu xác thực lại khi đổi email khôi phục, đăng ký MFA mới, vô hiệu MFA, đổi mật khẩu hoặc xuất dữ liệu quan trọng.
5. **Hạn chế phiên tạm thời:** giảm quyền hoặc thời gian sống session khi có bằng chứng đáng kể; có quy trình khôi phục an toàn.
6. **Ứng phó sự cố:** điều tra và xử lý hàng loạt khi phát hiện chiến dịch rõ ràng, nghi ngờ mất kiểm soát phiên hoặc tài khoản.

**Không dùng khóa tài khoản vĩnh viễn đơn giản chỉ vì có nhiều lần đăng nhập sai.** Kẻ tấn công có thể cố ý gửi yêu cầu vào tài khoản nạn nhân để gây từ chối dịch vụ. Ưu tiên giới hạn có thời hạn, chống bot có nhiều chiều và kênh khôi phục phù hợp.

### 7.2. MFA không phải mọi challenge đều như nhau

Nếu hệ thống hỗ trợ **passkey/FIDO2 hoặc MFA chống phishing**, đây thường là phương thức xác thực mạnh hơn OTP truyền qua kênh dễ bị đánh cắp. Tuy nhiên yêu cầu step-up cũng cần xét thiết bị của người dùng, khả năng truy cập và phương án khôi phục; không nên đẩy toàn bộ người dùng đáng ngờ sang một kênh yếu hơn.

Rủi ro **credential stuffing** có thể vẫn cao khi mật khẩu nhập vào đúng, vì nó có thể đã bị lộ từ dịch vụ khác. Đăng nhập thành công bằng mật khẩu không đủ làm rủi ro trở về 0.

### 7.3. Thông báo an toàn

Ví dụ, ứng dụng có thể thông báo về một lần đăng nhập hoàn tất từ thiết bị mới, cho người dùng xem lịch sử phiên và thu hồi phiên đáng ngờ. Nhưng không nên gửi quá nhiều thông báo vô ích cho mọi lần thử thất bại; điều đó tạo mệt mỏi thông báo và đôi khi giúp kẻ tấn công quấy rối người dùng.

Thông báo không được chứa mật khẩu, mã MFA, token reset hoặc liên kết không an toàn; các hành động nhạy cảm nên yêu cầu xác thực theo chính sách, không dựa duy nhất vào một nút trong email.

## 8. Tích hợp với xác minh mật khẩu mà không tạo lỗ hổng khác

Một hệ thống an toàn cần **kiểm soát đồng thời luồng đăng nhập và giá thành của password hashing**.

### 8.1. Thứ tự xử lý minh họa

```text
1. Nhận request qua TLS; kiểm tra kích thước và định dạng đầu vào.
2. Chuẩn hóa định danh tài khoản theo quy tắc sản phẩm.
3. Áp dụng hạn mức theo nguồn/tài khoản/tổng hệ thống.
4. Tra cứu tài khoản và lấy password hash nếu có.
5. Verify đúng thuật toán, salt, cost lưu trong hash; cân nhắc dummy hash
   cho trường hợp không có tài khoản để giảm timing enumeration.
6. Ghi sự kiện xác minh an toàn; cập nhật bộ đếm nhất quán.
7. Với mật khẩu sai: trả lỗi chung, không cấp session.
8. Với mật khẩu đúng: đánh giá rủi ro, account status, MFA/step-up.
9. Nếu cần, rehash bằng cost hiện hành SAU khi verify thành công.
10. Chỉ cấp session đầy đủ sau khi các yêu cầu xác thực hoàn tất.
11. Theo dõi rủi ro phiên và kiểm soát hành động nhạy cảm.
```

Đây là thứ tự tham khảo; trong triển khai thật, kiểm soát rủi ro có thể có giai đoạn **trước KDF** và **sau KDF**. Không được để việc cập nhật bộ đếm bất đồng bộ khiến máy chủ vượt hạn mức KDF tức thời. Cũng không nên cho một bất thường mạng làm mất khả năng đăng nhập hợp lệ hàng loạt trong một cơ quan cùng dùng NAT.

### 8.2. Bảo vệ khỏi liệt kê tài khoản và timing leak

Đừng trả nội dung khác nhau cho “email không tồn tại” và “mật khẩu sai” nếu nó làm lộ danh sách tài khoản. Chênh lệch thời gian cũng quan trọng: nhánh không có tài khoản bỏ qua KDF có thể chạy nhanh hơn rất nhiều so với nhánh có tài khoản. **Dummy verify** với hash hợp lệ có thể giảm chênh lệch đó, nhưng tiêu tốn CPU/RAM và không tự giải quyết mọi khác biệt do cache, hash legacy hay KMS.

Nếu pipeline phát hiện cần biết định danh không tồn tại, thông tin đó **chỉ dành cho hệ thống nội bộ có quyền**, không đưa vào HTTP response hoặc log truy cập công khai. Rate limit nên tránh tạo khác biệt rõ rệt tiết lộ rằng một email có tài khoản.

### 8.3. Hash cũ và thay đổi work factor

Một số người dùng còn hash bcrypt cost cũ, PBKDF2 iterations cũ hoặc scrypt/Argon2id tham số khác hiện tại. Verify phải **đọc chính tham số lịch sử từ bản ghi**. Sau khi mật khẩu đúng, tạo hash mới với salt mới/cấu hình hiện hành rồi cập nhật có điều kiện, không ghi đè khi tài khoản vừa đổi mật khẩu.

Không được coi lần đăng nhập chậm hơn của một tài khoản legacy là dấu hiệu gian lận nếu chưa điều chỉnh theo **chi phí KDF và môi trường vận hành**. Tương tự, không tắt password hashing hoặc giảm work factor khi bị bot tấn công để “giảm tải”; hãy giới hạn số tác vụ KDF và thêm năng lực khi cần.

### 8.4. Quản lý tài nguyên chống DoS

Argon2id và scrypt cố ý dùng nhiều RAM; bcrypt và PBKDF2 tốn CPU theo tham số. Bot có thể tạo hàng nghìn phép verify, thậm chí với định danh không tồn tại nếu có dummy verify. Cần có:

- Hạn mức đồng thời toàn instance cho công việc KDF và vùng RAM dùng bởi chúng.
- Queue có giới hạn, timeout và điều tiết trước tác vụ đắt đỏ.
- Rate limit nhiều chiều, không chỉ IP; kiểm tra cả đăng ký/reset.
- Metrics CPU, RAM, latency p95/p99, backlog, tỷ lệ bị điều tiết và ảnh hưởng tới người dùng thật.

Đừng cho phép client quyết định thuật toán, iterations, `m/t/p` hoặc `N/r/p` tùy ý: xác minh dựa trên metadata **server quản lý, có danh sách cấu hình được chấp nhận và trần chi phí**.

## 9. Kiểm thử quy tắc phát hiện và giảm dương tính giả

Một hệ thống phát hiện hiệu quả cần cả **an toàn** lẫn **khả năng sử dụng**. Ngưỡng đặt quá thấp có thể làm chặn hàng loạt nhân viên chung Wi-Fi; ngưỡng quá cao bỏ sót bot phân tán.

### 9.1. Bộ kịch bản kiểm thử

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| A-01 | Một tài khoản sai mật khẩu nhiều lần trong thời gian ngắn | Đếm theo tài khoản, điều tiết tăng dần, không khóa vĩnh viễn tự động |
| A-02 | Một nguồn thử nhiều tài khoản, mỗi tài khoản rất ít lần | Phát hiện mẫu đa tài khoản, không chỉ ngưỡng per-account |
| A-03 | Nhiều nguồn thử chậm một tài khoản | Bộ đếm account và cửa sổ dài bổ trợ per-IP |
| A-04 | Nhiều người dùng hợp lệ chung IP của cơ quan | Không chặn toàn bộ IP chỉ vì số lượt đăng nhập cao |
| A-05 | Người dùng đăng nhập lần đầu bằng thiết bị mới | Tín hiệu thấp/trung bình; không mặc định là gian lận |
| A-06 | VPN khiến GeoIP thay đổi mạnh | Không xem “impossible travel” một mình là chứng cứ |
| A-07 | Mật khẩu đúng nhưng chưa xong MFA | Không ghi là `login_completed`, không cấp session đầy đủ |
| A-08 | Mật khẩu đúng từ môi trường rủi ro, đổi MFA ngay sau đó | Kích hoạt step-up/reauthentication và cảnh báo phù hợp |
| A-09 | Email không tồn tại và email có thật nhập sai | Cùng loại phản hồi công khai; kiểm tra timing có kiểm soát |
| A-10 | Bộ đếm sự kiện đến trùng hoặc muộn | Không đếm sai/cho phép vượt hạn mức vì race |
| A-11 | KMS/pepper hoặc kho phân tích tạm lỗi | Không bỏ qua xác minh, không vô hiệu hóa toàn bộ biện pháp an toàn |
| A-12 | Bot gửi nhiều request đồng thời khi Argon2id dùng RAM cao | Hạn mức KDF bảo vệ CPU/RAM, lỗi được xử lý có kiểm soát |
| A-13 | Người dùng hợp lệ bị điều tiết nhầm | Có khả năng phục hồi/xác thực tăng cường phù hợp |
| A-14 | Thay đổi hash legacy sang Argon2id sau xác minh thành công | Không mất tài khoản, không ghi đè password change đồng thời |

### 9.2. Đo chất lượng phát hiện

Không chỉ đếm số lần bị chặn. Cần theo dõi những chỉ số có ý nghĩa:

- **Precision:** trong những sự kiện hệ thống cảnh báo, bao nhiêu trường hợp được xác nhận là lạm dụng?
- **Recall:** trong những trường hợp lạm dụng đã được xác nhận, hệ thống phát hiện được bao nhiêu? Cần dữ liệu gắn nhãn phù hợp; không thể suy ra đầy đủ từ log cảnh báo đơn thuần.
- **False-positive rate:** người dùng hợp lệ bị yêu cầu challenge, điều tiết hay khóa nhầm bao nhiêu?
- **Time to detect/respond:** mất bao lâu để thấy và xử lý chiến dịch?
- **User friction:** tỷ lệ hoàn thành MFA, khôi phục tài khoản, bỏ đăng nhập, ticket hỗ trợ.
- **Service health:** thời gian xác minh, CPU/RAM, lỗi 429/503, hàng đợi KDF và tỷ lệ từ chối do quá tải.

Việc chỉ tối ưu số lượng “blocked requests” có thể vô tình khuyến khích chặn quá nhiều người hợp lệ. Cần đánh giá hiệu quả trên **các nhóm kết nối/thiết bị khác nhau** và theo dõi ảnh hưởng khi thay ngưỡng.

### 9.3. Rollout an toàn

1. Bắt đầu ở chế độ **shadow**: tính tín hiệu và điểm số, nhưng chưa chặn tự động; đo baseline và dương tính giả.
2. Triển khai phản ứng ít ảnh hưởng trước (quan sát, rate limit mềm hoặc step-up có phương án khôi phục).
3. Bật hạn mức theo nhóm nhỏ, theo dõi UX và sức khỏe dịch vụ; có cơ chế điều chỉnh nhanh.
4. Định kỳ xem xét ngưỡng, dữ liệu lạm dụng đã xác nhận và phản hồi hỗ trợ.
5. Tách rõ các quyết định bắt buộc về an toàn tài nguyên (ví dụ KDF quota) với các quyết định rủi ro có thể giảm nhẹ.

Không nên cập nhật quy tắc bằng cách dùng trực tiếp nhãn sinh ra từ chính hệ thống mà không kiểm tra: điều đó dễ tạo vòng lặp khiến hệ thống “học” lại thiên lệch của quy tắc cũ.

## 10. Bảo vệ dữ liệu, riêng tư và vận hành giám sát

Để phát hiện hành vi bất thường, đội bảo mật có thể muốn thu thập càng nhiều dữ liệu càng tốt. Nhưng **thu thập quá mức** lại tạo kho dữ liệu nhạy cảm mới và làm tăng hậu quả nếu hệ thống giám sát bị lộ.

### 10.1. Nguyên tắc dữ liệu tối thiểu

Chỉ giữ những trường thật sự phục vụ mục đích phòng thủ, trong thời hạn xác định; bảo vệ bằng phân quyền, mã hóa khi cần, audit truy cập và chính sách xóa. IP và thông tin thiết bị có thể là dữ liệu cá nhân tùy bối cảnh; hashing thông thường không tự biến chúng thành dữ liệu phi cá nhân.

Không gửi log đăng nhập thô cho hệ thống analytics bên ngoài mà chưa đánh giá quyền truy cập, mục đích sử dụng và các nghĩa vụ riêng tư liên quan. Không đưa mật khẩu, token hoặc pepper vào hệ thống quan sát để “phục vụ phân tích”.

### 10.2. Cảnh báo và trực xử lý

Một cảnh báo tốt cần có **quy tắc bị kích hoạt, khoảng thời gian, lượng tài khoản/nguồn liên quan, mức chắc chắn và hành động đã áp dụng**. Đừng ghi ra mật khẩu ứng viên, OTP hoặc session token để chứng minh cuộc tấn công.

Nên có quy trình để người vận hành:

1. Xác minh cảnh báo không chỉ do một IP chung hoặc lỗi mạng.
2. Kiểm tra có lần `login_completed` hoặc thay đổi MFA/email bất thường hay không.
3. Điều tiết nguồn lạm dụng theo phạm vi hẹp nhất khả thi.
4. Thu hồi phiên, yêu cầu đổi mật khẩu hoặc bảo vệ tài khoản khi có căn cứ chiếm quyền.
5. Đánh giá mật khẩu có thể đã bị lộ, điều kiện cần reset, thông báo và khôi phục.
6. Ghi nhận kết quả điều tra để hiệu chỉnh quy tắc, tránh lặp dương tính giả.

**Không xem việc mật khẩu đúng là bằng chứng tài khoản an toàn.** Khi mật khẩu được dùng lại hoặc bị phishing, tín hiệu quan trọng có thể nằm ở bối cảnh đăng nhập và hành động tiếp theo của phiên.

## 11. Case study: đợt thử mật khẩu phân tán vào đầu giờ làm việc

Một nền tảng học tập có nhiều tài khoản đăng nhập qua cùng gateway của trường hoặc công ty. Vào 08:30, hệ thống thấy:

- Gateway A có 300 lần đăng nhập, phần lớn thành công; nhiều người dùng chung một IP.
- Nhóm nguồn B tạo 70 lần thất bại trên 42 định danh khác nhau trong 15 phút; một vài lần mật khẩu đúng nhưng MFA thất bại.
- Tài khoản C đăng nhập đúng trên thiết bị mới, sau đó ngay lập tức yêu cầu đổi email khôi phục.
- Tài khoản D có 9 lần nhập sai do người dùng vừa đổi trình quản lý mật khẩu.

### Phân tích theo từng trường hợp

**Gateway A:** không nên khóa cả IP vì số lượng request cao. Đây có thể là giờ vào học/làm việc; cần xem tỷ lệ lỗi, số tài khoản và baseline của mạng.

**Nhóm B:** số lượng định danh khác nhau cùng tỷ lệ lỗi cao gợi ý password spraying hoặc credential stuffing. MFA thất bại sau mật khẩu đúng đáng chú ý; có thể điều tiết nhiều chiều, kiểm tra phiên và điều tra các tài khoản bị ảnh hưởng.

**Tài khoản C:** thiết bị mới đơn lẻ chưa đủ kết luận, nhưng khi kết hợp với yêu cầu đổi thông tin khôi phục ngay sau đăng nhập thì nên yêu cầu **reauthentication/step-up**, đánh giá session và xem xét gửi cảnh báo an toàn.

**Tài khoản D:** bộ đếm theo tài khoản có thể kích hoạt rate limit, nhưng không nên khóa vĩnh viễn. Cần UX khôi phục và khả năng xác thực tăng cường; đồng thời vẫn bảo vệ trước bot thật.

### Câu hỏi thiết kế

1. Vì sao dùng một ngưỡng per-IP cho cả A và B không đủ để đưa quyết định tốt?
2. Những sự kiện nào cho thấy B có thể có cặp thông tin đăng nhập đúng?
3. Vì sao C cần bảo vệ hành động đổi email ngay cả khi mật khẩu vừa verify thành công?
4. Cần làm gì để tránh chặn sai D nhưng vẫn chống brute force?
5. Nếu đường verify dùng Argon2id với chi phí RAM lớn, vì sao không thể giải quyết bằng cách để mọi request chạy KDF không giới hạn?
6. Nếu một hash của tài khoản B đã bị lộ và bị crack **ngoại tuyến**, các bộ đếm API có tự ngăn kẻ tấn công biết được mật khẩu không?

**Định hướng:** thiết kế phát hiện phải kết hợp nhiều chiều và phân biệt kết quả **password verify** với kết quả **hoàn tất MFA**. Ưu tiên phản ứng đảo ngược được, giới hạn KDF và bảo vệ các hành động nhạy cảm. Với rò rỉ hash ngoại tuyến, cần password KDF/salt/work factor phù hợp; phát hiện online không thay thế các biện pháp đó.

## 12. Checklist triển khai và câu hỏi tự kiểm tra

### Checklist

- [ ] Nhận diện brute force, spraying, credential stuffing, tấn công phân tán và bất thường sau login.
- [ ] Tách `password_verify_succeeded` khỏi `login_completed` để không coi bỏ qua MFA là thành công.
- [ ] Đếm theo tài khoản, nguồn mạng, tập định danh và toàn hệ thống trong các cửa sổ thích hợp.
- [ ] Dùng IP/GeoIP/thiết bị như **tín hiệu**, không như bằng chứng duy nhất về gian lận.
- [ ] Có rate limit nhiều chiều, hạn mức KDF/CPU/RAM và quy trình phục hồi khi false positive.
- [ ] Không lộ tài khoản tồn tại qua lỗi hoặc khác biệt timing rõ rệt.
- [ ] Dùng API verify password KDF với salt/cost lịch sử; không giảm cost khi tải cao.
- [ ] Rehash sau đăng nhập hợp lệ nếu cần nâng cấp; cập nhật có điều kiện.
- [ ] Áp dụng MFA/step-up và reauthentication cho thao tác nhạy cảm.
- [ ] Không log mật khẩu, OTP, pepper, token hoặc session cookie.
- [ ] Có retention, phân quyền và giám sát an toàn cho dữ liệu hành vi.
- [ ] Kiểm thử theo baseline, dương tính giả, xử lý đồng thời và tải cao trước rollout.

### Câu hỏi tự kiểm tra

1. Password spraying khác brute force trên một tài khoản ở mô hình thử như thế nào?
2. Vì sao đếm số lần thất bại theo một tài khoản có thể bỏ sót credential stuffing?
3. Tại sao một IP có nhiều lần đăng nhập không tự động chứng tỏ tấn công?
4. Một lần đăng nhập mật khẩu đúng nhưng chưa hoàn tất MFA nên ghi sự kiện gì?
5. Vì sao rủi ro GeoIP và thiết bị mới cần kết hợp thêm tín hiệu?
6. Ngưỡng risk scoring có đồng nghĩa xác suất chiếm tài khoản không?
7. Biện pháp nào làm giảm rò rỉ account enumeration qua thông báo/timing?
8. Tại sao dummy verify và KDF mạnh có thể làm tăng nguy cơ cạn tài nguyên khi bị bot?
9. Work factor của Argon2id/scrypt/bcrypt/PBKDF2 bảo vệ điều gì mà rate limit không bảo vệ?
10. Vì sao không được log mật khẩu ứng viên để phân tích hành vi?
11. Khi nào cần dùng xác thực lại hoặc thu hồi phiên thay vì chỉ điều tiết login?
12. Tại sao phải xem cả false-positive rate và user friction khi đánh giá hệ thống phát hiện?

**Điểm cần ghi nhớ:** phát hiện hành vi bất thường là **lớp phòng vệ của luồng đăng nhập và phiên**, kết hợp lịch sử thử mật khẩu, số tài khoản/nguồn, thiết bị, mạng, các bước MFA và hành vi nhạy cảm sau xác thực. Không dựa vào một tín hiệu hay ngưỡng duy nhất; cần phản ứng tương xứng và khả năng khôi phục. Hãy bảo vệ dữ liệu sự kiện, hạn chế tải password KDF và duy trì thuật toán hashing mạnh với **salt riêng, cost được benchmark, quy trình nâng cấp hash an toàn** để chống cả tấn công online và rủi ro lộ database/offline guessing.

### Tài liệu tham khảo

- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — chống brute force, phản hồi đăng nhập, xác thực tăng cường và bảo vệ luồng xác thực.
- OWASP, [Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html) — chiến dịch thử thông tin đăng nhập, tín hiệu và phòng vệ đa lớp.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salt, work factor, Argon2id, scrypt, bcrypt, PBKDF2 và nâng cấp hash.
- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — trường sự kiện, bảo vệ dữ liệu nhạy cảm và thực hành ghi log.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — bảo vệ xác thực, giới hạn thử và các cơ chế bổ sung.
- MITRE, [CWE-307 — Improper Restriction of Excessive Authentication Attempts](https://cwe.mitre.org/data/definitions/307.html) — nguy cơ thiếu giới hạn lần thử xác thực.
