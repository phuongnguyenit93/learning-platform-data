# Chống credential stuffing bằng rate limiting và phòng thủ nhiều lớp

## 1. Credential stuffing là gì?

**Credential stuffing** là hành vi thử những **cặp định danh và mật khẩu đã bị lộ hoặc thu thập từ nguồn khác** vào dịch vụ đăng nhập, với hy vọng người dùng **tái sử dụng cùng mật khẩu** trên nhiều hệ thống. Người thực hiện thường không cần đoán mật khẩu từ đầu: danh sách thử đã chứa những kết hợp có khả năng đúng.

Ví dụ giả định: một người dùng từng đặt cùng mật khẩu cho diễn đàn A và ứng dụng B. Cơ sở dữ liệu credential của A bị lộ. Kẻ tấn công thử cặp email–mật khẩu đó trên B; nếu B chỉ dựa vào mật khẩu và không có các lớp bảo vệ bổ sung, tài khoản ở B có thể bị chiếm dù password hash của B **chưa từng bị rò rỉ**.

Đây là một trong những lý do việc dùng Argon2id, bcrypt, scrypt hay PBKDF2 **không đủ để bảo vệ toàn bộ luồng đăng nhập**. Password KDF có salt và work factor phù hợp làm tăng chi phí **dò hash ngoại tuyến**, nhưng khi kẻ tấn công **đã biết chính xác mật khẩu được tái sử dụng**, họ chỉ cần gửi một yêu cầu trực tuyến để kiểm tra nó.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, chống credential stuffing là phần thiết yếu của **bảo vệ luồng đăng nhập**, bên cạnh lưu mật khẩu an toàn, kiểm tra mật khẩu bị lộ, xác minh, nâng cấp hash và quản lý phiên.

> **Nguyên tắc:** Không dùng một giới hạn IP đơn lẻ làm lá chắn duy nhất. Phòng thủ cần kết hợp **rate limit nhiều chiều**, phát hiện rủi ro, MFA/passkey, chính sách mật khẩu không tái sử dụng, chống lộ trạng thái tài khoản và kiểm soát tải trước password KDF.

## 2. Phân biệt credential stuffing, brute force, password spraying và dò ngoại tuyến

| Hành vi | Đầu vào chủ yếu | Mục tiêu | Bảo vệ nổi bật |
| --- | --- | --- | --- |
| **Credential stuffing** | Nhiều cặp username/email và password từ nguồn rò rỉ | Tìm tài khoản dùng lại bí mật đã biết | Rate limit đa chiều, phát hiện bất thường, MFA/passkey, denylist |
| **Password spraying** | Một hoặc vài mật khẩu phổ biến thử trên nhiều tài khoản | Tránh ngưỡng khóa từng tài khoản khi thử trên diện rộng | Giới hạn toàn hệ thống, IP/nhóm nguồn, phát hiện mẫu phân tán |
| **Online brute force** | Nhiều mật khẩu đoán cho một tài khoản | Tìm mật khẩu qua API xác thực | Rate limit theo định danh và cặp định danh–nguồn, MFA |
| **Offline password cracking** | Bản sao database hash và salt | Đoán mật khẩu mà không cần gọi API | Argon2id/scrypt/bcrypt/PBKDF2, salt riêng, cost phù hợp, password denylist |
| **Session/token theft** | Cookie, access token hoặc refresh token bị lấy cắp | Truy cập mà không cần đoán password | Bảo vệ token, quản lý phiên, phát hiện và thu hồi |

Credential stuffing **không nhất thiết tạo nhiều lần nhập sai cho một tài khoản**. Bot có thể thử đúng một hoặc hai cặp trên mỗi tài khoản, nhưng trải ra hàng nghìn tài khoản và địa chỉ IP. Vì thế:

- Chỉ đặt giới hạn **theo tài khoản** có thể bỏ sót lưu lượng phân tán.
- Chỉ đặt giới hạn **theo IP** có thể bỏ sót mạng botnet hoặc làm phiền nhiều người dùng sau cùng một NAT.
- Chỉ khóa tài khoản khi thất bại nhiều lần có thể bị biến thành công cụ **khóa tài khoản hàng loạt** (*denial of service*).

**Không nên xem 401 là bằng chứng chắc chắn một cuộc tấn công.** Người dùng hợp lệ có thể nhập sai mật khẩu, thiết bị có thể lưu credential cũ và một ứng dụng tự động có thể retry không đúng cách. Phát hiện rủi ro phải dựa trên nhiều tín hiệu và có quy trình giảm tác động lên người dùng thật.

## 3. Mô hình đe dọa và hậu quả

Giả sử dịch vụ có một API đăng nhập và bảng tài khoản lưu password hash đúng cách. Attacker không biết salt/pepper hoặc hash của ứng dụng, nhưng có dữ liệu username–password bị lộ ở nơi khác.

~~~mermaid
flowchart TD
    A["Cặp định danh và mật khẩu đã lộ ở nơi khác"] --> B["Bot thử trên endpoint đăng nhập"]
    B --> C{"Rate limit + risk controls"}
    C -->|"Vượt hạn mức"| D["Giảm tốc, từ chối hoặc challenge"]
    C -->|"Được xử lý"| E["Lấy credential và gọi password KDF verify"]
    E --> F{"Mật khẩu có khớp?"}
    F -->|"Không"| G["Lỗi chung; ghi nhận telemetry an toàn"]
    F -->|"Có"| H["MFA/passkey/risk check và trạng thái tài khoản"]
    H --> I{"Đủ điều kiện cấp phiên?"}
    I -->|"Không"| J["Chặn hoặc yêu cầu bước xác minh thêm"]
    I -->|"Có"| K["Cấp phiên có kiểm soát; giám sát bất thường"]
~~~

Rủi ro của một lần thành công có thể gồm đọc thông tin cá nhân, lạm dụng ưu đãi, đặt hàng trái phép, chuyển tiền, thay email khôi phục, thêm MFA do attacker kiểm soát hoặc phát hành API key. **Chống stuffing cần kéo dài đến các thao tác sau đăng nhập**, không dừng ở lúc password match.

### Ba điểm attacker có thể tác động

1. **Tần suất:** số request từ IP, vùng mạng, thiết bị, định danh hoặc toàn dịch vụ.
2. **Nội dung:** định danh, mật khẩu, biến thể nhập và metadata client có thể bị giả mạo.
3. **Phân tán:** nhiều IP/ASN, bot, proxy hoặc nguồn truy cập khiến một bộ đếm cục bộ khó nhìn thấy toàn cảnh.

Đừng mặc định một IP tương ứng một người dùng, hoặc một User-Agent tương ứng một thiết bị thật. Những tín hiệu này có thể chung, thay đổi hoặc bị điều khiển bởi client.

## 4. Rate limiting cần bảo vệ hai mục tiêu khác nhau

**Mục tiêu chống đoán trực tuyến:** giảm số phép thử credential có thể hoàn tất trong một thời gian và tạo cơ hội cho phát hiện, xác minh bổ sung hoặc thu hồi bí mật bị lộ.

**Mục tiêu bảo vệ tài nguyên:** ngăn khối lượng lớn request buộc server thực hiện password KDF tốn CPU/RAM và gây suy giảm dịch vụ cho người dùng hợp lệ.

| Thứ cần giới hạn | Vì sao quan trọng? |
| --- | --- |
| **Số request nhận vào** | Ngăn hàng đợi, DB và bộ xác minh bị ngập trước khi phân biệt sai/đúng |
| **Số phép KDF đồng thời** | Argon2id/scrypt có thể dùng nhiều RAM; bcrypt/PBKDF2 dùng nhiều CPU |
| **Số lần xác thực thất bại** | Tạo tín hiệu cho phát hiện đoán password và kiểm soát rủi ro |
| **Số bước MFA/challenge** | Không để kẻ tấn công chuyển từ password stuffing sang spam OTP/push |
| **Số phiên/token được phát hành** | Tránh lạm dụng đăng nhập thành công, thiết bị không tin cậy hoặc token dài hạn |
| **Tốc độ toàn hệ thống/tenant** | Chống nhiều IP thử nhiều tài khoản với tần suất thấp trên mỗi cặp |

Một công cụ giới hạn tốt không phải công cụ “đếm số mật khẩu sai rồi khóa user”. Nó cần giải quyết đồng thời **lượng yêu cầu**, **rủi ro thành công** và **tính công bằng** giữa các người dùng.

## 5. Những chiều rate limit nên kết hợp

Các chiều dưới đây phục vụ những kiểu phân tán khác nhau:

| Chiều giới hạn | Khóa logic minh họa | Phát hiện hoặc hạn chế | Nhược điểm nếu dùng một mình |
| --- | --- | --- | --- |
| **Nguồn IP** | `login:ip:<trusted-ip>` | Burst từ một nguồn | NAT/VPN khiến nhiều người bị ảnh hưởng; bot đổi IP |
| **Dải mạng/ASN** | `login:net:<network>` | Nhiều IP có liên hệ | Có thể chặn nhầm ISP/đám mây hợp lệ |
| **Định danh được nhập** | `login:id:<hmac-id>` | Nhiều phép thử nhắm một tên đăng nhập | Attacker có thể làm người dùng thật bị throttle |
| **Cặp IP + định danh** | `login:pair:<ip>:<hmac-id>` | Hành vi dồn từ một nguồn vào một account | Botnet có thể chia mỗi cặp ra nhiều IP |
| **Device/session/risk context** | `login:device:<risk-key>` | Thiết bị có hành vi đáng ngờ | Client có thể xóa cookie, giả User-Agent hoặc né fingerprint |
| **Endpoint/tenant toàn cục** | `login:global` hoặc `login:tenant:<id>` | Tấn công trải rộng hàng loạt account | Có nguy cơ ảnh hưởng cả dịch vụ khi vượt ngưỡng |
| **Sau khi password khớp** | Risk score theo sự kiện xác thực | Thành công bất thường từ nguồn lạ, impossible travel, MFA fail | Không thay được giới hạn trước password KDF |

### Định danh chưa chắc đã tồn tại

Ở bước **trước khi xác minh**, chưa nên giả định identifier gửi lên tương ứng một tài khoản có thật. Nếu chỉ tạo bộ đếm `login:id` cho tên **có tồn tại**, một kẻ quan sát có thể dùng khác biệt 429/thời gian để dò tài khoản.

Nên tạo **khóa giới hạn từ định danh đã được chuẩn hóa theo chính sách**, **trước khi tra cứu DB**, cho cả trường hợp tồn tại và không tồn tại. Định danh cần có giới hạn độ dài/kiểu dữ liệu trước khi đưa vào kho counter để tránh kẻ lạm dụng tạo vô hạn khóa.

Đối với email, **không tự lowercase/loại dấu chấm hoặc dấu cộng cho mọi nhà cung cấp** nếu sản phẩm chưa định nghĩa rõ. Hàm canonicalization phải nhất quán với tra cứu tài khoản; nếu không, kẻ tấn công có thể tạo biến thể để né limit hoặc khiến người dùng thật bị ảnh hưởng.

### Không tin trực tiếp header IP do client tự gửi

Khi có reverse proxy, địa chỉ client có thể nằm trong `X-Forwarded-For` hoặc header được hạ tầng tin cậy thiết lập. Chỉ sử dụng nó sau khi gateway **xác minh chuỗi proxy và loại bỏ header không đáng tin**, không lấy phần đầu của một header do Internet gửi tùy ý. Nếu không, attacker có thể thay địa chỉ hiển thị để né rate limit.

## 6. Thuật toán giới hạn: fixed window, sliding window và token bucket

| Kỹ thuật | Nguyên tắc | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **Fixed window counter** | Cho tối đa `q` yêu cầu trong một cửa sổ thời gian cố định | Dễ triển khai, bộ nhớ nhỏ | Có thể có burst ở ranh giới hai cửa sổ |
| **Sliding window log** | Lưu dấu thời gian của các request trong khoảng gần nhất | Kiểm soát chính xác số request trong cửa sổ | Tốn bộ nhớ/ghi khi lưu lượng cao |
| **Sliding window counter** | Ước lượng số request ở cửa sổ trượt từ các bộ đếm | Tiết kiệm hơn log | Có sai số do nội suy |
| **Token bucket** | Bucket chứa tối đa `B` token; token bổ sung theo tốc độ `r` | Cho phép burst nhỏ nhưng kiểm soát tốc độ dài hạn | Cần cập nhật atomically khi nhiều node |
| **Leaky bucket / queue shaping** | Xử lý request theo nhịp có kiểm soát | Có thể làm mượt tải | Queue dài dễ làm tăng độ trễ và chiếm tài nguyên |

Với **token bucket**, nếu `b(t)` là số token hiện có, `B` là sức chứa và `r` là số token được thêm mỗi giây, có thể mô hình hóa:

\[
b_{\mathrm{new}}=
\min\left(B,\;b_{\mathrm{old}}+r\Delta t\right).
\]

Mỗi request được phép tiêu thụ một token nếu bucket còn ít nhất một token. Một request bị từ chối **không nhất thiết khiến bucket âm**; hệ thống có thể trả thời gian thử lại ước lượng hoặc áp dụng chính sách khác.

**Ví dụ chỉ để suy nghĩ:** bucket sức chứa 10 token, nạp 1 token mỗi 6 giây, cho phép burst ngắn nhưng trung bình khoảng 10 request/phút khi hoạt động lâu dài. Đây **không phải khuyến nghị threshold cho production**; mật độ người dùng, mạng di động, hành vi đăng nhập bằng password manager, cấu hình MFA và rủi ro dịch vụ đều khác nhau.

### Vì sao phải đo ngưỡng trong môi trường thật?

- Mức quá thấp có thể khóa cả người dùng hợp lệ sau vài lần gõ sai.
- Mức quá cao có thể cho bot thử quá nhiều cặp mật khẩu bị lộ.
- Một rule theo IP có thể gây bất công ở mạng công ty/trường học dùng NAT.
- Một rule theo identifier có thể bị attacker khai thác để **throttle nạn nhân**.
- Khi KDF tốn 100–300 ms hoặc dùng nhiều RAM, năng lực phần cứng giới hạn số request có thể xử lý ngay cả trước khi phát hiện tấn công.

**Rate limit là biện pháp thích ứng theo rủi ro và tải**, không chỉ một con số được chép từ hướng dẫn ví dụ.

## 7. Thực hành Python: token bucket nhiều chiều trên bộ nhớ

Đoạn mã sau minh họa một limiter **trong một tiến trình**. Mỗi request phải có token từ **tất cả các chiều** (IP, định danh, cặp và toàn cục). Nếu một chiều đã hết, request bị từ chối **trước password KDF**.

Mục đích là hiểu ý tưởng; **không đưa nguyên trạng vào production phân tán** vì bộ nhớ riêng theo process, khóa có thể tăng không giới hạn, restart làm mất số đếm và không chống nhiều instance. Chính sách và số quota đều **giả định phục vụ học tập**.

~~~python
import hashlib
import hmac
import secrets
import threading
import time


class LayeredTokenBuckets:
    """Token bucket minh họa, atomically trong một process."""

    def __init__(self):
        self._lock = threading.Lock()
        # key -> (tokens, last_refill_monotonic)
        self._state = {}

    def allow(self, specs: list[tuple[str, float, float]]):
        # Mỗi spec là (key, capacity, refill_tokens_per_second).
        now = time.monotonic()
        candidate = {}
        longest_retry = 0.0

        with self._lock:
            for key, capacity, rate in specs:
                if capacity <= 0 or rate <= 0:
                    raise ValueError("Invalid limiter policy")
                previous_tokens, previous_time = self._state.get(
                    key, (capacity, now)
                )
                elapsed = max(0.0, now - previous_time)
                tokens = min(
                    capacity, previous_tokens + rate * elapsed
                )
                candidate[key] = (tokens, now)

                if tokens < 1.0:
                    longest_retry = max(
                        longest_retry, (1.0 - tokens) / rate
                    )

            # Chỉ refill trạng thái; không trừ token nếu BẤT KỲ
            # một chiều nào không đủ, tránh xử lý được một phần.
            if longest_retry > 0:
                self._state.update(candidate)
                return False, longest_retry

            for key, (tokens, refreshed_at) in candidate.items():
                self._state[key] = (tokens - 1.0, refreshed_at)
            return True, 0.0


limiter = LayeredTokenBuckets()

# Secret dùng một lần trong demo. Production: lấy từ secret manager,
# ổn định theo deployment và có chính sách rotation.
HMAC_KEY = secrets.token_bytes(32)


def identifier_counter_key(canonical_identifier: str) -> str:
    digest = hmac.new(
        HMAC_KEY, canonical_identifier.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()
    return "id:" + digest


def before_password_verify(
    verified_client_ip: str,
    canonical_identifier: str
) -> tuple[bool, float]:
    # verified_client_ip phải đến từ proxy/gateway tin cậy.
    # canonical_identifier phải theo chính sách tra cứu tài khoản,
    # được kiểm tra độ dài và định dạng trước hàm này.
    user_key = identifier_counter_key(canonical_identifier)

    policies = [
        (f"ip:{verified_client_ip}", 30.0, 30.0 / 60),
        (user_key, 8.0, 8.0 / (15 * 60)),
        (f"pair:{verified_client_ip}:{user_key}", 4.0, 4.0 / (10 * 60)),
        ("login:global", 600.0, 600.0 / 60),
    ]
    return limiter.allow(policies)


ip = "198.51.100.10"  # Dải IP dành cho ví dụ tài liệu.
identifier = "demo@example.test"
for _ in range(4):
    allowed, _ = before_password_verify(ip, identifier)
    assert allowed

allowed, retry_after = before_password_verify(ip, identifier)
assert not allowed and retry_after > 0
~~~

### Đọc đoạn mã cho đúng

1. **Tất cả các chiều được kiểm tra trước KDF**; không phải cứ password sai mới cập nhật counter. Nếu chỉ giới hạn sau khi chạy Argon2id, attacker vẫn có thể gây nghẽn trước khi bị chặn.
2. **Định danh được HMAC** để tránh lưu email dạng rõ trong khóa counter. HMAC ở đây bảo vệ tính riêng tư của **khóa Redis/log**, không phải password hashing.
3. Thao tác kiểm tra và trừ token được bảo vệ bởi một `threading.Lock` nên nhất quán **trong một process**, nhưng không có ý nghĩa atomic khi có nhiều service instance.
4. Nếu bất kỳ chiều nào đã hết quota, code **không trừ token** của các chiều khác trong request đó. Đây là một lựa chọn thiết kế; một limiter chống spam có thể muốn ghi nhận **mọi request bị chặn** trong metric/counter riêng để phát hiện flood.
5. Quota, tốc độ bổ sung và thời gian thử lại trong ví dụ **không phải ngưỡng an toàn chuẩn**. Cần thiết kế theo SLO và kiểm thử công bằng.
6. Tập `_state` có thể tăng vô hạn khi attacker gửi nhiều identifier giả. Production phải có **TTL, dọn khóa, giới hạn cardinality, sharding và quota tài nguyên** cho kho counter.

**Quan trọng:** `canonical_identifier` phải được tính **trước DB lookup** với quy tắc thống nhất, cho cả tài khoản tồn tại và không tồn tại; không cho client trực tiếp chọn counter key tùy ý. Rate limiter cũng cần giới hạn tốc độ toàn cục/IP để tránh làm cạn kho khóa bởi hàng loạt identifier mới.

## 8. Triển khai phân tán: cần tính nguyên tử và cùng chính sách trên mọi node

Trong production, request có thể đi qua nhiều API node:

~~~mermaid
flowchart LR
    A["Người dùng/bot"] --> B["Gateway / WAF"]
    B --> C["Login API node A"]
    B --> D["Login API node B"]
    C --> E["Rate-limit store dùng chung"]
    D --> E
    E --> F{"Còn quota + KDF slot?"}
    F -->|"Không"| G["Throttled/challenge"]
    F -->|"Có"| H["Xác minh password + MFA"]
~~~

Nếu mỗi node lưu bộ đếm riêng, attacker có thể nhận nhiều quota hơn khi load balancer phân phối request. Do đó thường cần:

- **Kho trạng thái dùng chung** hoặc một lớp gateway có chính sách nhất quán.
- **Thao tác atomic** để hai request đồng thời không cùng nhìn thấy “còn một token” rồi cả hai được phép.
- **TTL** cho khóa counter, giới hạn số khóa đang tồn tại và kiểm soát memory.
- **Quy tắc xử lý khi kho limit lỗi**: nếu cho qua hết, có thể khiến KDF quá tải; nếu từ chối hết, làm gián đoạn đăng nhập. Cần chính sách suy giảm theo mức rủi ro và bảo vệ tài nguyên.
- **Idempotency** cho các luồng liên quan nếu client retry do timeout, tránh tính một request nhiều lần ngoài ý muốn.
- **Clock có thể tin cậy** khi tính cửa sổ: dùng đồng hồ đơn điệu trong process; với kho phân tán, dùng cơ chế thời gian phù hợp của chính hệ thống đó.

### Ví dụ Redis Lua: một fixed-window counter atomically

Đoạn mã minh họa một **chiều giới hạn** với cửa sổ tính từ request đầu tiên. Redis thực thi script atomically trong một instance phù hợp, giảm race của `GET` và `SET` riêng lẻ:

~~~lua
-- KEYS[1] = key đã được server tạo, không lấy raw email/password
-- ARGV[1] = số request tối đa trong cửa sổ
-- ARGV[2] = TTL cửa sổ (mili giây)
local current = redis.call("INCR", KEYS[1])
if current == 1 then
    redis.call("PEXPIRE", KEYS[1], tonumber(ARGV[2]))
end
local ttl = redis.call("PTTL", KEYS[1])
local allowed = 0
if current <= tonumber(ARGV[1]) then
    allowed = 1
end
return {allowed, current, ttl}
~~~

**Đây không phải limiter đầy đủ cho nhiều chiều**: áp dụng riêng nhiều script có thể làm mỗi chiều tăng count dù request đã bị từ chối ở chiều khác. Nếu cần quyết định *all-or-nothing* cho nhiều bucket, thiết kế **một thao tác atomic nhiều khóa** hoặc cơ chế phân cấp được đánh giá rõ. Với Redis Cluster, các khóa của một script nhiều khóa còn phải đáp ứng quy tắc **hash slot**; không giả định Lua atomic xuyên tất cả node/partition.

Nếu request liên tục bị chặn, đoạn script vẫn tăng `current` cho đến khi TTL hết. Đó là cách đếm số request đến, không phải token bucket; nên giám sát tràn bộ đếm, TTL và hạn mức xử lý. Sử dụng bộ đếm như một phần kiến trúc có **giới hạn tài nguyên**, không dùng nó làm bằng chứng tự động tài khoản có vấn đề.

## 9. Đặt limiter ở đâu trong luồng đăng nhập?

Một thứ tự khái niệm hợp lý:

1. **Edge/gateway:** chặn lưu lượng rõ ràng bất thường, giới hạn kích thước HTTP body, số kết nối và request; xác nhận IP thật từ nguồn tin cậy.
2. **Ứng dụng:** kiểm tra cú pháp/canonical identifier, rồi thực hiện **rate limit nhiều chiều** trước DB/KDF.
3. **Lookup credential:** lấy bản ghi và account state; không lộ trạng thái qua thông báo lỗi.
4. **Password verification:** dùng API `verify()` của Argon2id/bcrypt/scrypt/PBKDF2, với salt/cost của bản ghi đã lưu.
5. **Rủi ro sau password match:** quyết định MFA, step-up, quản lý thiết bị và phát hành phiên.
6. **Ghi nhận sự kiện:** cập nhật metrics/anomaly detection an toàn, hỗ trợ điều tra mà không log bí mật.

~~~text
HTTPS request
  -> gateway validation, edge limit
  -> parse + validate identifier, password size
  -> per-IP + per-identifier + per-pair + global limit
  -> bounded KDF concurrency
  -> database credential lookup / account-state check
  -> password KDF verify
  -> MFA/risk/state/credential-version check
  -> issue rotated session token when fully authenticated
~~~

Việc tra cứu DB và cấp slot KDF có thể được sắp xếp theo kiến trúc thực (ví dụ chỉ chiếm slot KDF ngay trước phép tính), nhưng **không để công việc mật mã nặng chạy trước mọi giới hạn**.

### Một pseudocode cho đường đăng nhập

~~~python
def login_flow(request):
    # Pseudocode: các hàm bên dưới là thành phần cần được
    # triển khai, không phải code có thể chạy độc lập.
    ensure_https_and_csrf_policy(request)
    validate_request_size_and_format(request)

    identifier = canonicalize_identifier(request.identifier)
    source_ip = trusted_client_ip(request)

    if not layered_limiter_allow(identifier, source_ip):
        return generic_throttled_response()

    # Một số hệ thống cần chống enumeration bằng dummy verifier;
    # kỹ thuật đó không thay rate limit/KDF concurrency budget.
    record = lookup_account(identifier)
    encoded_hash = record.hash if record else DUMMY_HASH

    with bounded_password_kdf_slot():
        password_ok = password_hasher.verify(
            encoded_hash, request.password
        )

    if not record or not password_ok or not record.is_allowed:
        record_safe_failed_login_event(identifier, source_ip)
        return generic_auth_failure()

    # Chưa cấp session nếu chỉ biết mật khẩu mà MFA còn thiếu.
    require_mfa_or_step_up_when_needed(record, request)
    return issue_session_after_rechecking_auth_state(record)
~~~

Trong hệ thống thật, `password_hasher.verify()` có thể ném lỗi định dạng/cost không hợp lệ; phải xử lý bằng thư viện và **giới hạn thuật toán/cost cho phép**. Không triển khai `try/except` nuốt mọi lỗi hạ tầng rồi kết luận mật khẩu sai mà không có cảnh báo nội bộ.

**Đừng để việc kiểm tra limiter riêng cho tài khoản tồn tại** làm response throttled trở thành kênh dò username. Nếu dùng dummy hash để giảm chênh giữa account có/không, đặt rate limit và giới hạn đồng thời KDF **trước** khi tính dummy.

## 10. Tránh account enumeration qua HTTP, timing và 429

Một API có thể trả “Sai email hoặc mật khẩu” cho tất cả lần đăng nhập thất bại nhưng vẫn tiết lộ account qua:

- Mã HTTP khác nhau: 404 cho email không tồn tại, 401 cho mật khẩu sai.
- 429 chỉ xuất hiện khi username tương ứng bản ghi thật.
- Redirect/cookie/header/body length phụ thuộc trạng thái tài khoản.
- Thời gian trả lời khác nhau nếu username không tồn tại bỏ qua hoàn toàn KDF.
- Một số nhánh khóa account hoặc CAPTCHA có cách hiển thị khác nhau.

**Đối với thất bại xác thực**, dùng thông báo đủ chung, chẳng hạn:

> Không thể đăng nhập với thông tin đã cung cấp. Vui lòng kiểm tra lại hoặc sử dụng quy trình khôi phục tài khoản.

Nếu bị rate limit, `429 Too Many Requests` có thể hợp lý, kèm `Retry-After` khi phù hợp; nhưng việc **khi nào** xuất hiện 429 và thời gian chờ không nên phụ thuộc trực tiếp vào việc account có tồn tại. Cần thiết kế counter theo định danh được gửi **bất kể tài khoản có được lưu hay không**, và đánh giá hệ quả của rule theo IP/tenant.

### Dummy hash có giải quyết tất cả không?

**Không.** Với trường hợp không tìm thấy account, có thể xác minh một password hash giả có cost giống chính sách để giảm chênh timing. Nhưng:

1. Tra cứu DB/cache vẫn có thể khác nhau.
2. Các hash cũ có cost khác nhau.
3. Phản hồi khi MFA, locked hoặc disabled có đường riêng.
4. Dummy verify **tốn RAM/CPU**, dễ bị bot lạm dụng nếu không có limit trước KDF.

**Không cần làm mọi request mất đúng cùng số mili giây.** Mục tiêu là giảm rò rỉ có ý nghĩa trong mô hình đe dọa, không thêm random sleep hay tiêu thụ tài nguyên vô hạn để tạo cảm giác “constant-time”.

## 11. Vì sao khóa tài khoản cứng có thể phản tác dụng?

Một quy tắc kiểu “sai năm lần thì khóa tài khoản 24 giờ” có thể giúp giảm số lần đoán password của một account, nhưng người ngoài **có thể cố tình nhập sai năm lần cho mọi email họ biết**, khiến chủ tài khoản bị từ chối dịch vụ.

Các lựa chọn giảm rủi ro:

- **Throttling có thời hạn** thay vì khóa cứng kéo dài theo một ngưỡng đơn độc.
- **Adaptive step-up:** yêu cầu MFA/phương thức đáng tin cậy ở hành vi rủi ro cao, sau khi xác định có đủ điều kiện.
- **Dùng kết hợp IP/identifier/pair/global** để không đặt mọi hậu quả vào riêng chủ tài khoản.
- **Cho phép khôi phục có bảo vệ** và gửi thông báo cảnh báo khi có dấu hiệu bất thường, không tạo thêm kênh lộ account.
- **Risk engine có giải thích và kiểm thử:** tránh chặn người dùng đi công tác, dùng mạng di động hoặc chia sẻ IP.
- **Giới hạn các lần thử MFA riêng** để không chuyển thành spam OTP/push.

Một chính sách chặn gắt nhưng khiến người dùng thật phải đặt lại mật khẩu mỗi ngày có thể dẫn đến việc họ chọn mật khẩu đơn giản hoặc bỏ bảo mật. Cần đo cả **false positive**, thời gian khôi phục và tác động hỗ trợ khách hàng.

## 12. Credential stuffing phân tán: vì sao IP limit không đủ?

Trong một đợt tấn công phân tán, bot có thể thử mỗi IP chỉ vài request, mỗi định danh chỉ một lần và trải đều nhiều vùng mạng. Không có một bucket đơn lẻ vượt ngưỡng nhưng **tổng thể** vẫn bất thường.

Một số tín hiệu bổ sung:

| Tín hiệu | Điều hữu ích có thể thấy | Giới hạn/riêng tư |
| --- | --- | --- |
| Tỷ lệ lỗi đăng nhập toàn dịch vụ tăng | Dấu hiệu thử credential hàng loạt | Có thể cũng do lỗi tích hợp hoặc outage |
| Nhiều tài khoản khác nhau từ một cụm nguồn | Dạng password spraying/stuffing | VPN/NAT doanh nghiệp có thể giống cụm |
| Tỷ lệ thành công thấp nhưng tổng request cao | Nhiều cặp credential được thử | Không chứng minh tất cả là bot |
| Nhiều lần thành công ở thiết bị/vùng lạ | Nguy cơ account takeover | Geolocation có thể không chính xác |
| Một tài khoản xuất hiện từ nhiều nguồn trong thời gian ngắn | Có thể bị thử từ mạng phân tán | Người dùng hợp lệ đổi mạng, dùng nhiều thiết bị |
| Nhiều phiên mới, refresh replay hoặc thay email/MFA đột ngột | Dấu hiệu hậu xâm nhập | Cần đối chiếu mục đích sử dụng thực tế |

### Phòng thủ theo rủi ro

Khi hệ thống phát hiện một nhóm sự kiện bất thường, có thể tăng mức bảo vệ:

1. Giảm quota hoặc tăng kiểm tra cho **nguồn có hành vi đáng ngờ**, không phạt tràn lan toàn hệ thống.
2. Yêu cầu bước xác thực bổ sung **theo rủi ro** sau password match, thay vì tự cấp session toàn quyền.
3. Nếu có bằng chứng mật khẩu bị lộ, yêu cầu người dùng **đổi mật khẩu**, xem xét thu hồi session/refresh token, khuyến khích MFA/passkey.
4. Gửi thông báo sự kiện bảo mật không chứa token, password hoặc thông tin nhạy cảm.
5. Rà soát false positive trước khi mở rộng một block theo ASN/quốc gia/cụm IP.

**Không nên mặc định chặn cả quốc gia hay ASN** chỉ vì vài request lỗi; biện pháp thô có thể ảnh hưởng lớn tới khách hàng hợp lệ và khả năng truy cập. Những quyết định đó phải dựa trên mô hình rủi ro, dữ liệu được phép sử dụng và chính sách riêng tư.

## 13. MFA, passkey và mật khẩu không tái sử dụng

Rate limiting giảm tần suất đoán, nhưng **một cặp mật khẩu đã lộ có thể đúng ngay ở lần thử đầu**. Vì thế cần lớp bảo vệ sau password match.

### MFA

MFA yêu cầu người đăng nhập chứng minh yếu tố bổ sung. Khi triển khai:

- Ưu tiên **phương thức chống phishing** khi có thể, ví dụ WebAuthn/FIDO2/passkey hoặc security key.
- Nếu dùng OTP/TOTP, giới hạn số lần thử và tốc độ gửi mã; không để attacker chuyển sang brute-force yếu tố thứ hai.
- Đừng coi **push approval** vô hạn là an toàn: có rủi ro *MFA fatigue*. Cần kiểm soát challenge và cảnh báo.
- Không tự động cho phép bỏ qua MFA chỉ vì mật khẩu khớp; kiểm tra session/risk và luồng khôi phục MFA.

### Passkeys

Đăng nhập bằng passkey/WebAuthn có thể giảm rủi ro **tái sử dụng mật khẩu** và hỗ trợ chống phishing theo cơ chế xác thực dựa trên khóa. Nếu ứng dụng vẫn cho phép fallback bằng mật khẩu, **đường fallback vẫn cần chống stuffing**, kể cả khi passkey là lựa chọn mặc định.

### Password denylist

Khi **đăng ký, đổi hoặc đặt lại mật khẩu**, kiểm tra mật khẩu bị lộ/phổ biến trước khi băm. Có thể dùng danh sách cục bộ hoặc dịch vụ range lookup có đánh giá riêng tư; **không gửi plaintext mật khẩu tới dịch vụ bên ngoài**. Mật khẩu không nằm trong danh sách không tự nhiên trở thành “không thể đoán”, nhưng việc chặn các lựa chọn phổ biến giúp giảm rủi ro từ reuse và offline guessing.

**Không dùng denylist để suy ra người khác đã nhập đúng mật khẩu tại endpoint login**; chỉ password KDF verify với credential hiện hành mới quyết định kết quả yếu tố mật khẩu.

## 14. Chi phí Argon2id, bcrypt, scrypt, PBKDF2 và chống DoS

Rate limiting là lớp bảo vệ trước khi các password KDF tốn tài nguyên được kích hoạt.

| KDF | Chi phí cần tính khi chống stuffing | Điểm lưu ý |
| --- | --- | --- |
| **Argon2id** | Bộ nhớ `m`, số lượt `t`, song song `p`; tổng RAM khi nhiều verify | Thường ưu tiên cho hệ thống mới nếu thư viện/hạ tầng phù hợp |
| **scrypt** | Bộ nhớ phụ thuộc `N, r` và công việc phụ thuộc `p` | Phải giới hạn số KDF đồng thời và bộ nhớ đỉnh |
| **bcrypt** | Thời gian CPU tăng gần theo `2^cost` | Chú ý giới hạn lịch sử khoảng 72 byte ở nhiều thư viện |
| **PBKDF2** | Chi phí CPU theo số vòng PRF/HMAC | Tham số phải theo hướng dẫn và yêu cầu tương thích hiện hành |

Ví dụ ước lượng: nếu một phép Argon2id dùng **64 MiB** cho vùng nhớ chính và **24 phép verify** được chạy cùng lúc, chỉ phần này đã khoảng:

\[
24\times64\ \text{MiB}=1536\ \text{MiB}=1{,}5\ \text{GiB}.
\]

Đây là phép tính lý thuyết, **chưa tính** overhead, thread, runtime, database và các worker khác. Vì vậy cần:

- **Giới hạn số phép KDF đang chạy** bằng semaphore/worker pool có kích thước phù hợp.
- **Hàng đợi hữu hạn và backpressure** khi vượt năng lực; không giữ hàng chục nghìn request chờ trong RAM.
- **Giới hạn kích thước mật khẩu đầu vào** nhưng vẫn hỗ trợ passphrase dài; không âm thầm cắt mật khẩu.
- Giữ chính sách cost đủ mạnh trước dò ngoại tuyến và điều chỉnh capacity bằng benchmark; không đổi password KDF thành SHA-256 trực tiếp để “xử lý được nhiều login hơn”.
- Đo latency p95/p99, CPU/RAM, số KDF đang chạy, queue wait, tỷ lệ throttled/timeout và độ ổn định của các API khác.

Một limiter tốt giúp **không phải chạy KDF cho mọi request của bot**. Nhưng limiter quá gắt cũng có thể ngăn người dùng hợp lệ, nên cần kiểm soát fairness và quy trình phục hồi.

## 15. Telemetry và bảo vệ quyền riêng tư

Phát hiện stuffing thường cần quan sát nhiều sự kiện, nhưng **không cần và không nên ghi mật khẩu người dùng**.

| Có thể đo hoặc ghi nhận ở mức phù hợp | Không nên ghi trong log/analytics |
| --- | --- |
| Số request, số 401/429, số MFA challenge thất bại | Mật khẩu plaintext hoặc giá trị mật khẩu người dùng thử |
| IP/network được quản lý theo chính sách retention | Password hash, salt nếu không cần, pepper, reset token |
| Khóa định danh dùng HMAC, phiên bản bucket, tình trạng nguồn | Raw email gắn với chuỗi mật khẩu thử hoặc full hash có thể bị thử từ điển |
| Thuật toán KDF và nhóm cost, độ trễ tổng hợp | Cookie session, access/refresh token hoặc header Authorization |
| Số account khác nhau bị nhắm trong một khoảng | Dữ liệu thiết bị quá mức cần thiết không có cơ sở riêng tư |
| Tỷ lệ đăng nhập thành công/thất bại và nguồn bất thường | Trace đầy đủ chứa request body nhạy cảm |

**HMAC của định danh** trong counter key có thể giúp hạn chế lộ email dạng rõ trong một số kho dữ liệu, nhưng vẫn có thể liên kết sự kiện theo người dùng và phải được bảo vệ, phân quyền, có thời hạn lưu giữ. Secret HMAC phải lưu trong **secret manager**, không hardcode trong mã nguồn production.

### Một bộ dashboard tối thiểu

- Login requests/second, tỷ lệ 401, 429, 5xx, theo toàn dịch vụ và tenant.
- Số định danh bị nhắm, nguồn IP/network khác nhau, mẫu burst và tỷ lệ thành công sau nhiều lần thất bại.
- p50/p95/p99 end-to-end, KDF duration, queue wait, CPU/RAM, saturation và timeout.
- Tỷ lệ MFA challenge thất bại, push spam, refresh replay và thay đổi session đáng ngờ.
- False positive: tỷ lệ người dùng hợp lệ bị throttle, thời gian phục hồi, số liên hệ hỗ trợ.
- Tình trạng kho rate limit: latency, errors, TTL/eviction và số lượng khóa.

Đặt cảnh báo theo **xu hướng và bối cảnh**, không chỉ một tỷ lệ lỗi đơn độc. Một đợt outage hệ thống danh tính cũng có thể làm tỷ lệ đăng nhập thất bại tăng mà không có stuffing.

## 16. Kiểm thử chiến lược phòng thủ

Kiểm thử chỉ nên dùng **tài khoản và mật khẩu giả do đội kiểm thử kiểm soát** trên môi trường được ủy quyền. Không lấy danh sách credential bị lộ để thử vào dịch vụ của bên thứ ba.

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Một IP gửi burst vượt quota | Request bị limit trước KDF, có metric và phản hồi phù hợp |
| Một identifier bị nhiều IP khác nhau thử | Rule theo identifier/risk kiểm soát được, không hoàn toàn phụ thuộc IP |
| Nhiều identifier từ một IP | Rule IP/tenant/global giúp giảm tần suất |
| Bot phân tán với mỗi IP ít request | Có telemetry phát hiện xu hướng toàn hệ thống và risk step-up |
| Tài khoản không tồn tại, request cùng nhịp với tài khoản thật | Hành vi 429/status/body không vô tình xác nhận existence |
| Khác biệt `X-Forwarded-For` giả | Gateway chỉ tin IP/forwarded chain đã xác minh, không cho né bucket |
| 100 người hợp lệ dùng chung NAT | Rate limit công bằng, tránh khóa nhầm hàng loạt |
| Attacker cố nhập sai cho nạn nhân | Không khóa cứng tài khoản vô hạn chỉ vì request chưa xác thực |
| Password khớp từ thiết bị rủi ro cao | MFA/step-up và kiểm tra session theo chính sách |
| MFA OTP/push bị spam | MFA endpoint có giới hạn và giám sát riêng |
| Kho limiter bị lỗi | Hành vi suy giảm phù hợp, có bảo vệ KDF capacity và cảnh báo |
| Hai node xử lý đồng thời ở sát quota | Atomic counter/bucket, không cho vượt quota do race |
| Redis key tăng theo identifier giả | Có TTL, giới hạn cardinality và đo memory |
| Hệ thống bị tải cao với Argon2id/scrypt | RAM/CPU/queue trong ngân sách, backpressure hoạt động |
| KDF hash cũ có cost thấp và hash mới có cost cao | Không lộ scheme quá mức, không bypass limiter |
| Đăng nhập đúng đồng thời với đổi mật khẩu | Không phát hành session dựa trên credential đã bị thay |
| Nhiều thất bại rồi thành công bất thường | Có risk event, MFA/alert thích hợp, không tự cấp phiên quá quyền |
| Password reset hoặc đăng ký cũng bị abuse | Có giới hạn riêng, không lấy quota login áp mù cho mọi endpoint |

### Kiểm thử hiệu năng

Đo cả **một phép KDF đơn lẻ** và **luồng đăng nhập toàn tuyến** dưới mức tải thường, cao điểm và burst. Tăng số request đồng thời có thể khiến CPU/RAM/queue tăng đột biến, làm p95/p99 xấu đi ngay cả khi số request/giây không lớn.

Cần phân biệt **request đến**, **request bị throttle**, **request được phép tính KDF** và **request xác thực thành công**. Nếu chỉ đo throughput của API mà không xem số KDF đồng thời, có thể đánh giá sai khả năng chống DoS.

## 17. Triển khai theo giai đoạn và xử lý lỗi

Rate limiting ảnh hưởng trực tiếp đến đăng nhập của người dùng, nên việc rollout cần có quan sát:

1. **Đo hiện trạng**: lưu lượng hợp lệ, tỷ lệ nhập sai, đặc trưng NAT/VPN, số người dùng/tenant, SLO và năng lực KDF.
2. **Chạy chế độ quan sát** (*shadow mode*) nếu kiến trúc cho phép: tính xem request nào sẽ bị throttle, nhưng chưa chặn; kiểm tra false positive.
3. **Bật dần theo nhóm hoặc tenant** với các quota được phê duyệt và cơ chế rollback.
4. **Kết hợp policy nhiều chiều**: không để một rule “thắng tất cả” khiến tài khoản hợp lệ bị khóa vĩnh viễn.
5. **Đưa cảnh báo rõ**: metric saturation, 429, cache/Redis unavailable, khuynh hướng bot và lỗi MFA.
6. **Kiểm thử hạ tầng lỗi**: Redis unavailable, gateway bypass, lệch thời gian, multi-region, reconnect và burst sau outage.
7. **Điều chỉnh với dữ liệu thực**: có chính sách xử lý người dùng bị ảnh hưởng và giới hạn retention dữ liệu.

### Khi kho rate limit không khả dụng

Không có câu trả lời fail-open/fail-closed áp dụng cho mọi endpoint. Một dịch vụ có thể:

- Dùng **giới hạn khẩn cấp tại gateway/process** ở mức an toàn hơn thay vì cho tất cả request đi vào KDF.
- Giảm concurrency KDF và giới hạn queue, tạm từ chối một phần tải khi năng lực xác minh không bảo đảm.
- Dùng chính sách ưu tiên luồng đã được xác thực thêm hoặc nguồn tin cậy, nhưng phải tránh tạo cửa hậu cho attacker mạo danh.
- Với dịch vụ mức rủi ro cao, **từ chối có kiểm soát** đến khi nguồn trạng thái an toàn hoạt động, theo SLO và quy trình sự cố.

Không được diễn giải một lỗi Redis thành “mọi login an toàn, cứ verify không giới hạn”. Đồng thời, không nên giữ trạng thái lỗi đến mức người dùng hợp lệ không có đường phục hồi. Đây là quyết định kiến trúc cần được thử nghiệm trước.

## 18. Những hiểu nhầm thường gặp

**“Dùng Argon2id đủ mạnh thì không cần rate limit.”** Sai. Argon2id chống dò hash ngoại tuyến; stuffing kiểm tra cặp credential đã bị lộ qua API và còn tạo tải CPU/RAM.

**“Có rate limit theo IP là đã chống được mọi botnet.”** Sai. Bot có thể dùng nhiều IP và thử số cặp nhỏ từ mỗi nguồn.

**“Cứ khóa tài khoản sau 5 lần sai là an toàn nhất.”** Không hẳn. Attacker có thể cố ý làm khóa tài khoản của người dùng hợp lệ.

**“429 chỉ cần xuất hiện với tài khoản có thật.”** Nguy hiểm. Khác biệt throttling có thể làm lộ username tồn tại.

**“Header `X-Forwarded-For` chứa IP thật nên cứ tin.”** Sai nếu chưa được gateway tin cậy xác nhận; header có thể bị client giả mạo.

**“MFA không cần nếu login được rate-limit.”** Sai. Một cặp credential tái sử dụng có thể đúng ngay lần thử đầu tiên.

**“MFA giải quyết hoàn toàn credential stuffing.”** Không tuyệt đối. Phishing, session hijacking, MFA fatigue và yếu tố khôi phục yếu vẫn là các rủi ro cần kiểm soát; phương thức chống phishing nên được ưu tiên.

**“Giảm password KDF xuống SHA-256 để chống tải là hợp lý.”** Không. Đây là đánh đổi nghiêm trọng đối với bảo vệ hash ngoại tuyến; phải dùng rate limiting, capacity planning và KDF đúng.

**“Counter trong RAM một node là đủ cho hệ thống 20 node.”** Sai. Mỗi node có quota riêng nếu không phối hợp; cần nguồn chung hoặc phân cấp policy.

**“Token bucket có một ngưỡng khuyến nghị cho mọi hệ thống.”** Sai. Quota phải gắn SLO, UX, đặc điểm người dùng, tải và rủi ro; các số trong ví dụ không phải chuẩn.

**“Trả thông báo lỗi chung thì không có account enumeration.”** Chưa đủ. Timing, status, rate-limit và phản hồi nhánh khác vẫn có thể lộ thông tin.

**“Đăng nhập thất bại nhiều là chắc chắn có tấn công.”** Không. Cũng có thể là lỗi sản phẩm, outage SSO, credential cũ hoặc người dùng quên mật khẩu.

**“Chặn quốc gia hoặc cả một ASN luôn tốt hơn phân tích rủi ro.”** Không. Có thể gây tác hại lớn cho người dùng thật; cần bằng chứng, kiểm thử và chính sách.

**“Password denylist thay rate limit.”** Không. Denylist ngăn chọn bí mật yếu ở thời điểm tạo, còn rate limit hạn chế việc thử credential trực tuyến.

## 19. Checklist phòng thủ credential stuffing

- [ ] Phân biệt stuffing, spraying, online brute force và offline cracking trong mô hình đe dọa.
- [ ] Triển khai rate limit **trước password KDF**, bảo vệ cả DB/gateway và tài nguyên tính toán.
- [ ] Kết hợp quota IP, định danh, cặp, tenant/global; không dựa vào một IP hoặc một account.
- [ ] Tạo khóa identifier **trước DB lookup** cho cả account có/không; không biến 429 thành tín hiệu enumeration.
- [ ] Canonicalize định danh theo chính sách nhất quán; giới hạn độ dài input và số khóa limiter.
- [ ] Chỉ tin địa chỉ client từ gateway/proxy đã xác minh; không tin forwarded headers do client tự gửi.
- [ ] Dùng thuật toán bucket/window và kho counter có cập nhật **atomic**, TTL, giới hạn memory.
- [ ] Kiểm soát lỗi kho limiter, load balancer bypass, multi-node/multi-region và cửa sổ đồng bộ.
- [ ] Tránh khóa cứng tài khoản vô hạn bởi request sai chưa xác thực; có cơ chế phục hồi công bằng.
- [ ] Áp dụng MFA, ưu tiên passkey/phishing-resistant MFA khi có thể, và rate limit các endpoint MFA.
- [ ] Kiểm tra password denylist khi tạo/đổi/reset; không coi danh sách là phép xác minh đăng nhập.
- [ ] Lưu password bằng Argon2id/scrypt/bcrypt/PBKDF2 đúng cách, salt riêng và cost được benchmark.
- [ ] Giới hạn số KDF chạy đồng thời và hàng đợi, theo dõi RAM/CPU/p95/p99 trong tải cao điểm.
- [ ] Trả thông báo thất bại không lộ account state; đánh giá timing, HTTP status, header và redirect.
- [ ] Giám sát cả thành công bất thường, MFA fail, token/refresh replay và hành vi hậu đăng nhập.
- [ ] Không log plaintext password, token, hash hoặc dữ liệu thiết bị quá mức; bảo vệ metric và retention.
- [ ] Thử tải với nhiều IP, chung NAT, nhiều tài khoản, identifier không có, lỗi Redis và các tình huống race.
- [ ] Có phương án rollout, shadow mode/rollback và kịch bản ứng phó sự cố credential stuffing.

## 20. Câu hỏi tự kiểm tra

1. **Credential stuffing khác online brute force thế nào?** Stuffing chủ yếu thử cặp định danh–mật khẩu đã lộ ở nơi khác; brute force thường tạo nhiều ứng viên để đoán một bí mật.
2. **Vì sao mật khẩu được hash bằng Argon2id vẫn có thể bị stuffing?** Vì attacker có thể đã biết plaintext từ dịch vụ khác và kiểm tra nó trực tuyến ngay lần đầu.
3. **Tại sao chỉ limit theo IP chưa đủ?** Vì bot có thể phân tán trên nhiều IP; đồng thời người dùng hợp lệ sau NAT có thể chia sẻ một IP.
4. **Vì sao limit theo identifier phải áp dụng cả username không tồn tại?** Để response 429/timing không trở thành công cụ dò sự tồn tại tài khoản.
5. **Vì sao không tin mọi `X-Forwarded-For`?** Header có thể do client tùy ý gửi nếu không được proxy/gateway tin cậy chuẩn hóa.
6. **Token bucket có hai tham số quan trọng nào?** Sức chứa bucket `B` và tốc độ bổ sung token `r`.
7. **Vì sao cần giới hạn đồng thời KDF riêng với request/second?** Vì nhiều Argon2id/scrypt verify cùng lúc có thể vượt ngân sách RAM/CPU.
8. **Điểm yếu của hard lockout sau vài lần nhập sai là gì?** Attacker có thể cố ý khiến nạn nhân bị khóa tài khoản.
9. **MFA có tác dụng gì khi một cặp mật khẩu bị lộ là đúng?** Buộc chứng minh yếu tố khác trước khi cấp phiên, giảm rủi ro chiếm quyền tài khoản.
10. **Counter trong bộ nhớ mỗi node đã đủ cho hệ thống có nhiều node chưa?** Chưa; cần chia sẻ trạng thái hoặc cơ chế giới hạn nhất quán ở gateway/cluster.
11. **Khi kho rate limiter lỗi, có nên cho mọi request vào password KDF không giới hạn không?** Không. Cần chính sách suy giảm và bảo vệ khả năng phục vụ.
12. **Chỉ số nào giúp phát hiện stuffing phân tán?** Tỷ lệ lỗi tổng thể, số tài khoản khác nhau bị nhắm, nguồn đa dạng, thành công bất thường, MFA thất bại và tương quan theo thời gian.

**Ghi nhớ:** **Chống credential stuffing** đòi hỏi nhiều hơn việc tăng work factor của password hash. Kẻ tấn công có thể thử **mật khẩu đã lộ từ nơi khác**, đôi khi đúng ngay lần đầu. Hãy bảo vệ API bằng **rate limiting nhiều chiều, cập nhật counter atomic, giới hạn KDF đồng thời**, kết hợp **MFA/passkey, password denylist, phản hồi không lộ tài khoản, giám sát và thu hồi phiên khi cần**. Điều chỉnh ngưỡng dựa trên dữ liệu thực và bảo vệ người dùng hợp lệ khỏi khóa nhầm.
