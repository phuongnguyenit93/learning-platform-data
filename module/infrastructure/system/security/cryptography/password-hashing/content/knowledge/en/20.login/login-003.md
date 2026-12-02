# Rate limiting đăng nhập

Một hệ thống đã dùng Argon2id với salt riêng và tham số chi phí phù hợp vẫn có thể bị tấn công bằng cách gửi liên tục yêu cầu đăng nhập. Đối tượng tấn công không nhất thiết phải lấy được database: họ có thể thử mật khẩu qua chính API đăng nhập, dùng danh sách mật khẩu bị lộ hoặc đoán một mật khẩu phổ biến trên rất nhiều tài khoản. **Rate limiting đăng nhập** là cơ chế giới hạn tần suất và lượng công việc xác thực mà một nguồn hoặc đối tượng có thể yêu cầu trong một khoảng thời gian, nhằm giảm hiệu quả thử đoán **online** và bảo vệ tài nguyên máy chủ.

Bài **“Rate limiting đăng nhập”** thuộc chương **Đăng nhập** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Mục tiêu của module là lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2, thực hành salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Trong bài này, trọng tâm là **thiết kế giới hạn online có nhiều lớp, lựa chọn thuật toán đếm, ngăn account enumeration/khóa tài khoản ác ý, bảo vệ tài nguyên KDF và vận hành trên hệ thống nhiều instance**.

## 1. Rate limiting giải quyết tấn công nào?

Trước hết, cần phân biệt **online** với **offline**:

| Đặc điểm | Dò đoán online | Dò đoán offline |
| --- | --- | --- |
| Đối tượng tấn công có gì? | API hoặc giao diện đăng nhập | Bản sao password verifier/salt/cost bị lộ |
| Mỗi lần đoán phải làm gì? | Gửi yêu cầu đến máy chủ xác thực | Tự tính hash trên thiết bị riêng |
| Rate limiting tại API có tác dụng trực tiếp không? | **Có**, nếu thực thi đúng ở đường xác thực | **Không**, vì phép thử không đi qua API |
| Phòng vệ phù hợp | Rate limiting, phát hiện lạm dụng, MFA, quản lý phiên | Password KDF chuyên dụng, salt riêng, work factor, bảo vệ DB/backup |

**Rate limiting không thay thế password hashing.** Một cơ sở dữ liệu lưu `SHA-256(password)` đơn lẻ vẫn dễ bị thử ngoại tuyến dù API giới hạn một lần đăng nhập mỗi phút. Ngược lại, chỉ dùng Argon2id/scrypt với cost cao cũng chưa ngăn được người khác cố đăng nhập bằng những mật khẩu phổ biến qua API.

Ba kiểu tấn công online thường gặp:

1. **Brute force theo tài khoản:** thử rất nhiều mật khẩu với một định danh đăng nhập, có thể từ một hoặc nhiều địa chỉ IP.
2. **Password spraying:** thử một vài mật khẩu phổ biến trên rất nhiều tài khoản, mỗi tài khoản nhận ít lần thử để né ngưỡng khóa theo tài khoản.
3. **Credential stuffing:** thử các cặp username/password đã bị lộ từ nguồn khác, thường rải qua nhiều IP, thiết bị hoặc dải mạng.

Mỗi kiểu phân tán lưu lượng khác nhau. Do đó, **một ngưỡng theo IP hoặc theo tài khoản đơn lẻ không đủ cho mọi tình huống**.

## 2. Đặt rate limiting ở đâu trong luồng đăng nhập?

Một đường xác thực hợp lý kiểm tra khả năng tiếp nhận yêu cầu **trước khi chạy password KDF đắt tài nguyên**, rồi kết hợp ghi nhận kết quả sau khi verify:

```mermaid
flowchart TD
    A[Yêu cầu đăng nhập qua HTTPS] --> B[Giới hạn payload và kiểm tra nguồn]
    B --> C[Rate limit trước KDF: source + attempted identifier + global]
    C --> D{Được xử lý?}
    D -->|Không| E[Từ chối/giãn nhịp với phản hồi có kiểm soát]
    D -->|Có| F[Đọc password verifier từ DB]
    F --> G[Kiểm tra algorithm, format, cost và ngân sách KDF]
    G --> H[Verify password bằng salt/cost đã lưu]
    H --> I{Kết quả}
    I -->|Sai| J[Ghi nhận thất bại, cập nhật tín hiệu rủi ro]
    I -->|Verifier lỗi| K[Fail closed, cảnh báo kỹ thuật]
    I -->|Đúng| L[Kiểm tra step-up/MFA và trạng thái tài khoản]
    L --> M{Đã qua các bước xác thực?}
    M -->|Chưa| N[Không cấp session; giới hạn MFA riêng]
    M -->|Rồi| O[Tạo phiên an toàn và xét rehash]
```

**Hai lớp thực thi có mục tiêu khác nhau:**

- **Admission control trước KDF:** đếm yêu cầu, kể cả chưa xác định được tài khoản hoặc mật khẩu đúng/sai. Lớp này giảm khả năng kẻ tấn công khiến máy chủ chạy Argon2id, bcrypt, scrypt hoặc PBKDF2 vô hạn.
- **Đếm thất bại/risk signal sau verify:** quan sát sai mật khẩu, nhiều tài khoản, thiết bị mới hoặc hành vi bất thường; dùng để yêu cầu thêm xác thực, giãn nhịp hay thông báo. Không nên nhầm những bộ đếm này với giới hạn tài nguyên trước KDF.

Trước khi tiêu tốn chi phí hash, ứng dụng có thể kiểm tra kích thước request, dạng định danh, rate limiter và số phép verify đồng thời. Tuy nhiên, **không dùng precheck để tiết lộ tài khoản có tồn tại**; quyết định công khai cần được thiết kế nhất quán cho định danh có thật và không có thật.

## 3. Chọn đối tượng bị giới hạn: không chỉ theo IP

Một yêu cầu đăng nhập mang nhiều ngữ cảnh: nguồn mạng, định danh người dùng cố nhập, tài khoản nội bộ nếu tìm thấy, session hay thiết bị (nếu có), tenant và các chỉ báo rủi ro.

| Khóa giới hạn | Giúp chống gì? | Giới hạn hoặc nguy cơ |
| --- | --- | --- |
| **Theo IP / dải IP** | Bùng nổ request từ một nguồn, DoS KDF đơn giản | Nhiều người dùng hợp lệ cùng NAT/proxy; botnet có nhiều IP |
| **Theo attempted identifier** (email/tên đăng nhập đã chuẩn hóa) | Dò đoán một tài khoản từ nhiều IP | Dễ bị đối tượng xấu chủ động làm chậm một định danh cụ thể |
| **Theo tài khoản thực** | Tín hiệu liên quan đến account đã được tìm thấy | Nếu chỉ tạo/áp dụng cho tài khoản có thật có thể gây enumeration; lockout cứng dễ bị lạm dụng |
| **Theo tenant hoặc tổ chức** | Phát hiện đợt spraying rộng trong cùng một tổ chức | Cần tránh để một vài người tấn công làm gián đoạn cả tenant |
| **Theo session/thiết bị đã nhận diện** | Phân biệt hành vi có độ tin cậy khác nhau | Client có thể xóa cookie hoặc giả mạo fingerprint; không dùng làm khóa duy nhất |
| **Theo toàn dịch vụ / cụm KDF** | Giới hạn tổng tải khi có bùng nổ | Nếu thiết kế quá chặt sẽ ảnh hưởng mọi người dùng |
| **Tín hiệu mạng hoặc rủi ro bổ sung** | Hỗ trợ phát hiện botnet/credential stuffing | IP reputation, ASN hay fingerprint có sai số, cần xem xét riêng tư và false positive |

### Khóa theo attempted identifier phải có cho cả tài khoản không tồn tại

Một cách sai là chỉ giới hạn theo `account_id` sau khi truy vấn thành công, rồi trả lỗi “quá nhiều lần thử” chỉ cho tài khoản có thật. Người ngoài có thể so sánh phản hồi để suy đoán định danh nào tồn tại.

Cách an toàn hơn là chuẩn hóa **định danh được thử đăng nhập**, tạo khóa giới hạn tương ứng **bất kể tài khoản có tồn tại hay không**, rồi xử lý đồng nhất ở cấp API. Đối với ứng dụng có nhiều phương thức định danh, quy tắc chuẩn hóa phải khớp với cơ chế lookup: không tự động làm `lower()` toàn bộ mọi username nếu sản phẩm có quy tắc khác.

Không lưu email/username dạng rõ vào Redis key hoặc metrics dễ được truy cập rộng. Có thể tạo khóa giả danh từ **HMAC với bí mật máy chủ** trên định danh đã chuẩn hóa:

```text
normalized = canonicalize_identifier_as_login_lookup(raw_identifier)
subject_key = "login:subject:" + HEX(HMAC-SHA256(server_secret, normalized))
```

**HMAC key này không phải salt của password hash.** Nó dùng để làm khóa rate limiter khó đọc trực tiếp. Cần quản lý bí mật và phiên bản khóa, không log định danh gốc hoặc tiết lộ giá trị secret. Việc HMAC identifier cũng không tự loại bỏ mọi rủi ro dữ liệu cá nhân từ telemetry.

### IP phía sau reverse proxy

Không dùng trực tiếp header `X-Forwarded-For` do client có thể tự gửi nếu chưa cấu hình **chuỗi proxy đáng tin**. Ứng dụng phải lấy địa chỉ nguồn đã được gateway/reverse proxy tin cậy xác định; tránh tin mọi hop trong header. Với IPv6 có thể cần chính sách theo prefix thích hợp để giảm né giới hạn bằng thay địa chỉ, nhưng không nhóm dải quá rộng khiến người dùng hợp lệ bị ảnh hưởng.

## 4. Các thuật toán rate limiting và đánh đổi

Ba họ thuật toán thường được dùng:

| Thuật toán | Ý tưởng | Điểm mạnh | Hạn chế |
| --- | --- | --- | --- |
| **Fixed window counter** | Đếm request trong cửa sổ cố định | Đơn giản, ít trạng thái, dễ thực hiện nguyên tử | Có thể xuất hiện burst sát ranh giới cửa sổ |
| **Sliding window** | Đếm trên khoảng thời gian trượt, bằng log sự kiện hoặc xấp xỉ theo bucket | Ổn định hơn quanh ranh giới | Cần nhiều trạng thái hoặc phép xấp xỉ, phải quản lý TTL/bộ nhớ |
| **Token bucket** | Có lượng token tối đa; token được bổ sung theo thời gian; mỗi request tiêu một token | Cho phép burst nhỏ và giới hạn nhịp trung bình | Cần cập nhật nguyên tử và hiểu rõ capacity/refill |

### Fixed window

Giả sử một giới hạn thử nghiệm cho phép **10 request trong 60 giây**. Bộ đếm có thể cho phép 10 request cuối của một cửa sổ và 10 request đầu cửa sổ ngay sau: **20 request trong một khoảng rất ngắn**. Đây là lý do fixed window dễ làm nhưng không làm mượt tải như sliding window hoặc token bucket.

### Sliding window

Một sliding-window log lưu thời điểm các request còn nằm trong khoảng gần nhất rồi tính tổng. Cách này có độ chính xác theo thời điểm nhưng tốn bộ nhớ nếu lưu từng event; cần TTL, giới hạn kích thước và chống tạo vô hạn key. Biến thể sử dụng bucket thời gian giảm bộ nhớ nhưng có sai số gần ranh giới.

### Token bucket

Gọi `capacity=B` là số token tối đa, `refill_rate=R` là số token được bổ sung mỗi giây. Nếu tại thời điểm trước đó có `tokens_old` và đã trôi qua `Δt` giây:

```text
tokens_new = min(B, tokens_old + R × Δt)

Nếu tokens_new >= 1:
    cho phép, rồi tokens_new -= 1
Ngược lại:
    từ chối/giãn nhịp
```

Ví dụ `B=5` và `R=1/12 token/giây`: một nguồn có thể gửi tối đa năm request sát nhau từ bucket đầy; về lâu dài trung bình hồi phục gần một token mỗi 12 giây. **Đây chỉ là ví dụ toán học**, không phải ngưỡng an toàn chung cho production.

**Không có ngưỡng duy nhất dùng cho mọi hệ thống.** Sản phẩm dành cho người dùng cá nhân, doanh nghiệp có nhiều nhân viên chung NAT, hoặc API xác thực với lưu lượng lớn sẽ có phân bố và ngưỡng false positive khác nhau. Hãy đo lưu lượng hợp lệ, đánh giá threat model và thử các tình huống tấn công trong môi trường được phép.

## 5. Cấu hình nhiều lớp thay vì một ngưỡng cứng

Một chính sách có thể dùng các lớp độc lập:

```text
Lớp A: Giới hạn nguồn IP/prefix trước khi tốn CPU
Lớp B: Giới hạn attempted identifier trên nhiều IP
Lớp C: Theo dõi thất bại và tín hiệu rủi ro theo account/tenant
Lớp D: Giới hạn toàn cụm và số phép password KDF chạy đồng thời
Lớp E: Giới hạn riêng cho MFA / reset password
```

Các lớp không nhất thiết phải cùng thuật toán. Ví dụ source bucket có thể dùng token bucket để hấp thụ burst nhỏ; tín hiệu thất bại theo account có thể dùng sliding window; còn hệ thống worker KDF có semaphore/queue giới hạn số phép hash chạy song song.

**Các ví dụ ngưỡng như 30 request/phút/IP hay 10 request/5 phút/identifier trong bài là con số LAB**, không phải lời khuyên áp dụng trực tiếp. Ở hệ thống có nhiều người dùng chung một IP, IP-only limit quá chặt sẽ gây từ chối dịch vụ cho người dùng hợp lệ. Với account-only lockout, người xấu có thể cố tình khóa tài khoản của nạn nhân.

Thay vì “năm lần sai thì khóa tài khoản 24 giờ” một cách máy móc, nên đánh giá các lựa chọn như **giãn nhịp tăng dần, thách thức bổ sung, MFA/step-up, tín hiệu rủi ro và thông báo bảo mật**, kết hợp phục hồi tài khoản. Các biện pháp này phải có giới hạn để kẻ tấn công không thể dùng chúng làm công cụ gây phiền hoặc khóa người dùng lâu dài.

```mermaid
flowchart LR
    A[Request login] --> B[Giới hạn nguồn mạng]
    B --> C[Giới hạn identifier được thử]
    C --> D[Ngân sách KDF toàn cụm/instance]
    D --> E[Verify với password hasher]
    E --> F[Đếm thất bại, phát hiện spraying/stuffing]
    F --> G[Step-up/MFA hoặc hoàn tất xác thực]
```

## 6. Thực hành Python: mô phỏng token bucket tại một tiến trình

Ví dụ sau chỉ dùng thư viện chuẩn Python, có khóa bảo vệ thao tác cập nhật bucket để minh họa **nhịp bổ sung token**, phân biệt nguồn IP và định danh đăng nhập. Nó **không phải rate limiter production**: trạng thái chỉ nằm trong RAM của một tiến trình, mất khi restart, không chia sẻ giữa nhiều instance và có thể tăng bộ nhớ không giới hạn nếu client gửi vô số khóa khác nhau.

```python
import hmac
import hashlib
import secrets
import threading
import time


class InMemoryTokenBucket:
    def __init__(self):
        self._lock = threading.Lock()
        self._states = {}  # key -> (tokens, last_refill_time)

    def consume(self, key: str, *, capacity: float, refill_per_sec: float):
        now = time.monotonic()
        with self._lock:
            tokens, last = self._states.get(key, (capacity, now))
            elapsed = max(0.0, now - last)
            tokens = min(capacity, tokens + elapsed * refill_per_sec)
            if tokens < 1.0:
                self._states[key] = (tokens, now)
                return False
            self._states[key] = (tokens - 1.0, now)
            return True


# Bí mật tạm chỉ dùng trong bài LAB. Ở production, secret ổn định
# giữa các node và được lấy từ secret manager.
DEMO_HMAC_KEY = secrets.token_bytes(32)
limiter = InMemoryTokenBucket()


def pseudonymous_subject_key(normalized_identifier: str) -> str:
    digest = hmac.new(
        DEMO_HMAC_KEY,
        normalized_identifier.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return "login:subject:" + digest


def may_begin_password_verify(
    trusted_source_key: str, normalized_identifier: str
) -> bool:
    # Ví dụ LAB; các con số này không là ngưỡng production.
    source_ok = limiter.consume(
        "login:source:" + trusted_source_key,
        capacity=30,
        refill_per_sec=30 / 60,
    )
    if not source_ok:
        return False

    subject_ok = limiter.consume(
        pseudonymous_subject_key(normalized_identifier),
        capacity=10,
        refill_per_sec=10 / 300,
    )
    return subject_ok


# trusted_source_key: nguồn mạng do proxy tin cậy xác định.
# normalized_identifier: chuẩn hóa bằng cùng quy tắc tra cứu account.
# Mọi identifier đều có bucket, kể cả account không tồn tại.
for i in range(3):
    print(
        "attempt", i + 1,
        may_begin_password_verify("198.51.100.0/24", "sample@example.test"),
    )
```

Điểm cần hiểu khi đọc ví dụ:

- Mỗi request được **kiểm tra nguồn trước**, rồi mới kiểm tra định danh; nguồn bị lạm dụng không thể tạo vô hạn phép verify tốn CPU.
- Một bucket mới ban đầu đầy; sau đó token hồi phục theo nhịp `refill_per_sec`.
- Khóa cho attempted identifier được giả danh bằng HMAC; đừng tự động dùng chữ thường, cắt khoảng trắng hoặc các phép biến đổi email không trùng chính sách lookup.
- Hai phép `consume()` độc lập **không tạo thành một giao dịch nguyên tử cho cả hai khóa**: nếu nguồn đã tiêu token nhưng subject bị chặn, token nguồn vẫn mất. Đây là mô hình mang tính bảo thủ; khi thiết kế chính sách thật phải hiểu tác động và tránh các phép trừ/hoàn trả có race.
- Việc dùng một `threading.Lock` chỉ bảo vệ thread **trong tiến trình hiện tại**; không chia sẻ với tiến trình khác, không cung cấp TTL hay giới hạn số key. Không triển khai đoạn mã này như lớp phòng vệ cho nhiều instance.

## 7. Rate limiting phân tán: vì sao cần thao tác nguyên tử?

Một ứng dụng chạy nhiều máy chủ đăng nhập có thể có một bộ đếm tại mỗi node. Nếu mỗi node cho phép 10 lần thử, tổng số lần thử qua 10 node có thể lớn hơn nhiều ngưỡng mong muốn. Cần một bộ đếm **chia sẻ** hoặc giải pháp rate limiter phân tán có đặc tính nhất quán được xác định rõ.

Với Redis, một lỗi phổ biến là dùng chuỗi lệnh `GET` rồi `SET` mà không bảo đảm nguyên tử. Khi hai request chạy đồng thời, cả hai có thể thấy count cũ và ghi đè nhau, tạo điều kiện vượt giới hạn. Redis Lua script cho phép thực thi **cập nhật một khóa** nguyên tử.

### Ví dụ Redis Lua: đếm cửa sổ đơn giản theo một khóa

```lua
-- KEYS[1]: một khóa limiter đã tạo từ nguồn/identifier giả danh
-- ARGV[1]: window_ms, ví dụ 60000
-- ARGV[2]: limit, ví dụ 30
-- Trả về [allowed (0/1), count, ttl_ms].
-- Mọi tham số phải được server kiểm tra trước khi gọi script.

local window_ms = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
if not window_ms or not limit or window_ms < 1 or limit < 1 then
    return redis.error_reply("invalid limiter parameters")
end

local count = redis.call("INCR", KEYS[1])
if count == 1 then
    redis.call("PEXPIRE", KEYS[1], window_ms)
end
local ttl_ms = redis.call("PTTL", KEYS[1])
local allowed = 0
if count <= limit then
    allowed = 1
end
return {allowed, count, ttl_ms}
```

Script minh họa một **fixed window bắt đầu ở lần thử đầu tiên** và không làm mượt burst gần ranh giới. Vì `INCR` và `PEXPIRE` được thực hiện trong cùng script, cập nhật một khóa không gặp race kiểu đọc-sửa-ghi. Nó vẫn **không phải bộ rate limiter hoàn chỉnh**:

- **Giới hạn số khóa và TTL:** kẻ tấn công có thể đổi vô số username/IP để tạo key mới. Cần hạn chế đầu vào, đặt TTL và kiểm soát dung lượng Redis, kết hợp giới hạn toàn nguồn/toàn dịch vụ trước những khóa có cardinality cao.
- **Giới hạn tăng counter:** nếu vẫn `INCR` mọi request đã bị chặn, giá trị có thể tăng nhiều lần trong cùng cửa sổ; cần xem xét khả năng lưu trữ, ngưỡng số nguyên và hành vi bất thường.
- **Nhiều khóa:** nếu kiểm tra cả IP và identifier bằng hai lần gọi script, chúng là hai thao tác nguyên tử **riêng**, không phải giao dịch nguyên tử chung. Redis Cluster còn có quy tắc về hash slot của thao tác nhiều key; không giả định một script đa khóa chạy xuyên slot.
- **Sự cố Redis:** nếu bộ đếm không khả dụng, cần chính sách có kiểm soát (ví dụ từ chối tạm thời hoặc fallback giới hạn cục bộ nghiêm ngặt đã đánh giá), không im lặng bỏ toàn bộ kiểm soát và mở không giới hạn khả năng chạy KDF.
- **Đồng hồ và cụm:** fixed/sliding window hoặc token bucket cần cơ chế thời gian nhất quán; không phụ thuộc tùy tiện vào đồng hồ các node có thể lệch nhau.

Hệ thống thật nên dùng một implementation rate limiting được duy trì, có tính nguyên tử, cơ chế hết hạn, giám sát, khả năng chịu lỗi và cách xử lý multi-tenant. Việc chọn fixed window, sliding window hay token bucket phải dựa vào yêu cầu burst, thông lượng và chi phí lưu trữ, không chỉ vì mã dễ viết.

## 8. Account lockout, giãn nhịp và trải nghiệm người dùng hợp lệ

Chặn cứng tài khoản sau vài lần sai có vẻ hấp dẫn, nhưng kẻ tấn công có thể **cố tình nhập sai mật khẩu vào tài khoản nạn nhân** để làm chủ tài khoản đó không đăng nhập được. Đây là hình thức *denial of service qua lockout*.

| Cách phản ứng | Ưu điểm | Rủi ro | Khi nào cân nhắc |
| --- | --- | --- | --- |
| Giới hạn tạm theo IP/prefix | Chặn burst tại nguồn | NAT/CGNAT có nhiều người hợp lệ; botnet phân tán | Lớp cơ bản, có ngưỡng và quan sát false positive |
| Giới hạn theo attempted identifier | Giảm dò đoán phân tán theo một tài khoản | Người xấu có thể làm chậm nạn nhân | Kết hợp lớp nguồn, step-up và phục hồi |
| Exponential backoff | Tăng thời gian chờ với các lần thử lặp | Delay bị kích hoạt ác ý có thể ảnh hưởng người thật | Áp dụng giới hạn tối đa, tránh kéo dài vô hạn |
| CAPTCHA/challenge theo rủi ro | Tăng chi phí tự động hóa trong một số trường hợp | Có thể bị vượt qua, ảnh hưởng accessibility | Biện pháp bổ sung, không thay password KDF/MFA |
| Step-up/MFA | Giảm nguy cơ chiếm tài khoản dù mật khẩu bị biết | Cần cơ chế phục hồi và chống mệt mỏi thông báo | Khi rủi ro tăng hoặc cho hoạt động nhạy cảm |
| Khóa cứng kéo dài | Chặn request trên account | Targeted denial-of-service, tăng hỗ trợ khách hàng | Chỉ khi có yêu cầu rõ, cân nhắc kỹ chính sách mở khóa |

**Không nên tự động reset toàn bộ dấu hiệu rủi ro ngay khi kiểm tra mật khẩu đúng** nếu người dùng còn chưa vượt qua MFA: kẻ tấn công có mật khẩu bị lộ nhưng không có yếu tố thứ hai có thể lợi dụng để làm sạch bộ đếm. Chính sách xóa/giảm bộ đếm nên dựa trên **mức hoàn tất xác thực** và loại tín hiệu rủi ro, đồng thời có cơ chế hết hạn hợp lý.

Thông báo cho chủ tài khoản về hành vi đáng ngờ có thể hữu ích, nhưng cần chống spam thông báo và không biến cảnh báo thành một kênh tấn công mới. Đặc biệt với MFA push, giới hạn số thử và số thông báo để giảm *MFA fatigue*.

## 9. Bảo vệ CPU/RAM của password KDF

Rate limiting và password hashing liên hệ trực tiếp với nhau. Mỗi lần verify Argon2id hoặc scrypt có thể dùng bộ nhớ lớn, bcrypt/PBKDF2 có thể dùng nhiều CPU. Dù một chính sách “mười lần thử mỗi tài khoản” nghe có vẻ hạn chế, kẻ tấn công có thể gửi request tới **hàng nghìn định danh khác nhau** và khiến máy chủ chạy KDF liên tục nếu thiếu giới hạn ở cấp nguồn/toàn cục.

Giả sử mỗi phép Argon2id sử dụng khoảng **64 MiB** vùng nhớ làm việc, **100 phép verify đồng thời** có thể cần:

```text
100 × 64 MiB = 6.400 MiB ≈ 6,25 GiB
```

Số này chưa tính web server, bộ nhớ runtime, connection pool và chi phí triển khai. **Đây là phép tính ví dụ**, không phải đo RAM thực tế và không phải ngưỡng tối ưu.

Ngoài rate limit theo khóa, cần:

1. **Giới hạn KDF concurrency:** semaphore/worker pool phù hợp với CPU/RAM; không chạy số tác vụ verify chỉ theo số request HTTP nhận được.
2. **Queue có giới hạn và backpressure:** nếu tài nguyên đầy, từ chối/hoãn có kiểm soát; không để hàng đợi phình vô hạn giữ request, mật khẩu và connection.
3. **Phân biệt loại công việc:** signup, đổi/đặt lại mật khẩu, kiểm tra dummy verifier và login đều có thể gọi KDF; phải kiểm soát toàn bộ.
4. **Giới hạn cost từ verifier:** kiểm tra thuật toán, phiên bản, memory/time/iterations trước khi gọi thư viện; dữ liệu hỏng có thể làm cạn tài nguyên.
5. **Benchmark nhiều request đồng thời:** đo p50/p95/p99, CPU, peak RAM, timeout, OOM, queue length và tác động tới API khác.
6. **Theo dõi ngưỡng và năng lực hạ tầng:** tăng tốc độ request hợp lệ có thể đòi hỏi thêm instance, nhưng phải bảo đảm limiter phân tán cùng chính sách.

Không “khắc phục” quá tải bằng cách chuyển sang `SHA-256(password)` một vòng hoặc hạ work factor không được đánh giá: cách đó làm giảm lớp bảo vệ nếu verifier bị sao chép rồi thử ngoại tuyến. Điều chỉnh rate limiting và năng lực hệ thống phải song hành với chính sách password hashing có cơ sở.

## 10. Chống user enumeration và rò rỉ qua phản hồi

Một API có thể tiết lộ tài khoản tồn tại dù không trực tiếp nói “email này đã đăng ký”. Ví dụ:

```text
Định danh không tồn tại:
  HTTP 401 ngay sau 5 ms

Định danh có thật:
  HTTP 401 sau khi chạy KDF ~150 ms

Định danh có thật đã chạm hạn mức:
  HTTP 429 với thông điệp "Account locked"
```

Đây là **ví dụ minh họa** rủi ro khác biệt thông điệp và thời gian, không phải kết quả benchmark. Nếu account-based limiter chỉ có với tài khoản thật, phản hồi 429 có thể làm vấn đề enumeration nặng thêm.

Các nguyên tắc phòng vệ:

- **Phản hồi xác thực thất bại theo cách đủ chung**, không phân biệt “không có tài khoản”, “mật khẩu sai” hay “định danh có record legacy”.
- **Áp dụng pre-auth identifier limit cho cả định danh không tồn tại**, thay vì chỉ khởi tạo bộ đếm cho `account_id` thật.
- Với một số luồng có thể cần **dummy password verification** để giảm chênh lệch thời gian; dummy verifier phải được tạo sẵn, hợp lệ, dùng cùng policy có thể đo và bị giới hạn concurrency/rate như verify thật.
- **Không tuyên bố constant-time cho toàn API:** DB, network, queue, cache và việc dùng nhiều thuật toán/cost khác nhau có thể vẫn tạo chênh lệch. Cần kiểm thử thực tế.
- HTTP `429 Too Many Requests` có thể phù hợp cho throttling, kèm `Retry-After` nếu chính sách cho phép; nhưng không được cấu hình trạng thái/header khác nhau theo **sự tồn tại** của account. Một API cũng có thể chọn thông báo chung phù hợp với UX và threat model.
- Không trả về bộ đếm thất bại theo từng tài khoản, tên thuật toán/hash hoặc thông tin thực thi KDF trong response.

Rate limiting không tự động ngăn enumeration; thực hiện sai có thể **tạo thêm kênh tiết lộ thông tin**.

## 11. MFA, password spraying và credential stuffing

Rate limiting chỉ một lớp trong phòng thủ **credential attacks**:

- **Password spraying:** mỗi tài khoản bị thử một vài mật khẩu, vì vậy limiter chỉ theo account thường khó phát hiện. Cần theo dõi **cùng mẫu thất bại trên nhiều định danh**, tín hiệu theo nguồn, tenant và khoảng thời gian, đồng thời tránh thu thập quá nhiều dữ liệu cá nhân.
- **Credential stuffing:** mật khẩu có thể **đúng** ở lần thử đầu. Do đó, chỉ giới hạn các lần **sai** chưa đủ; cần admission control cho mọi request, MFA, phát hiện đăng nhập bất thường và kiểm tra mật khẩu bị lộ theo chính sách.
- **Brute force phân tán:** thử nhiều IP để vượt per-IP limit; per-identifier/tenant và phát hiện hành vi phối hợp là bổ sung quan trọng.
- **Thử mã MFA/OTP:** phải có limiter riêng cho bước thứ hai, giới hạn thử và thời hạn token; mật khẩu đúng chưa đủ để tạo phiên nếu policy yêu cầu MFA.

Ví dụ sơ đồ phòng vệ theo loại tấn công:

```mermaid
flowchart TB
    A[Hoạt động đăng nhập bất thường] --> B{Hành vi nổi bật?}
    B -->|Nhiều thử trên một định danh| C[Per-identifier + source + backoff]
    B -->|Một mật khẩu trên nhiều tài khoản| D[Source/tenant signals + spraying detection]
    B -->|Cặp credential đã bị lộ| E[Admission mọi request + MFA + risk signals]
    B -->|Nhiều yêu cầu đồng thời| F[Global KDF concurrency + queue limits]
    C --> G[Điều chỉnh challenge/giám sát]
    D --> G
    E --> G
    F --> G
```

**Không nên dựa hoàn toàn vào CAPTCHA.** CAPTCHA có thể tăng chi phí tự động hóa trong vài điều kiện, nhưng không thay thế limiter, MFA, mật khẩu riêng/khó đoán hoặc bảo vệ dữ liệu. Đánh giá accessibility và khả năng người dùng hợp lệ bị ảnh hưởng trước khi dùng như bước bắt buộc.

## 12. Logging, giám sát và điều chỉnh theo số liệu

Để biết rate limiting có hiệu quả hay đang làm phiền người dùng, cần đo **cả lưu lượng bị từ chối và tác động lên yêu cầu hợp lệ**.

| Chỉ số | Câu hỏi |
| --- | --- |
| Attempts/s theo nguồn, theo identifier giả danh và tổng | Có burst hoặc phân tán bất thường không? |
| Accepted/denied theo từng lớp limiter | Lớp nào đang chặn, lớp nào ít tác dụng? |
| Tỉ lệ người dùng hợp lệ bị throttle | Ngưỡng có gây false positive do NAT, tenant lớn hoặc mạng di động không? |
| Password mismatch, success và MFA failure | Có phân biệt sai mật khẩu với lỗi bước thứ hai không? |
| p50/p95/p99 verify và login end-to-end | Tải/KDF có làm SLO xấu đi không? |
| CPU, RAM, concurrent KDF, queue length và timeout | Có dấu hiệu overload hoặc denial of service không? |
| Redis/rate-limit service error, latency và failover | Limiter có đang hoạt động nhất quán giữa node không? |
| Successful logins sau challenge/backoff | Chính sách có gây cản trở quá mức với người thật không? |

**Không log plaintext password, nguyên password verifier, OTP, token phiên hoặc pepper.** Không nên log danh sách username/email thử đoán ở nơi quyền truy cập rộng. Dữ liệu giám sát cần có thời hạn lưu, phân quyền, quy tắc giả danh phù hợp và cơ chế kiểm tra dấu hiệu botnet mà không tạo kho dữ liệu đăng nhập nhạy cảm mới.

Khi thấy tăng đột biến `429`, đừng mặc định tất cả đều là tấn công. Có thể một nhà mạng đổi NAT, một reverse proxy cấu hình sai và gom mọi người vào một IP, hoặc một sự cố client gây retry loop. Cần đối chiếu thông lượng hợp lệ, tỉ lệ MFA/pass thành công, IP attribution và lỗi hạ tầng trước khi thay ngưỡng.

## 13. Tình huống thiết kế

### Tình huống A — Chỉ chặn theo IP

Một trường học có hàng nghìn người dùng đi qua cùng IP NAT. Chính sách giới hạn 10 login/phút/IP làm nhiều sinh viên bị từ chối dù nhập đúng mật khẩu.

**Phân tích:** per-IP là một lớp nhưng ngưỡng quá thấp hoặc thiếu phân loại. Cần đo lưu lượng thực tế, bổ sung per-identifier/tenant/risk và kiểm tra IP tin cậy; không bỏ hẳn giới hạn nguồn.

### Tình huống B — Chỉ khóa account sau năm lần sai

Người xấu cố tình nhập năm mật khẩu sai vào tài khoản của một nhân viên mỗi ngày khiến người đó bị khóa liên tục.

**Phân tích:** đây là targeted lockout denial-of-service. Cần cân nhắc giới hạn nguồn, giãn nhịp theo rủi ro, step-up, thời gian khóa hợp lý và phục hồi an toàn; không để người ngoài kiểm soát vô hạn trạng thái tài khoản.

### Tình huống C — Password spraying với nhiều username

Một nguồn gửi một mật khẩu phổ biến tới hàng nghìn username; mỗi tên chỉ được thử một lần.

**Phân tích:** limiter theo từng identifier hầu như không chặn. Cần lớp theo nguồn/tenant/toàn cụm và tín hiệu phát hiện nhiều định danh bị thử. Không coi số lần sai trên một account thấp là dấu hiệu chắc chắn an toàn.

### Tình huống D — Credential stuffing có mật khẩu đúng

Bot dùng cặp email/password bị lộ ở dịch vụ khác. Một số lần thử thành công ngay từ lần đầu.

**Phân tích:** chỉ đếm thất bại không đủ. Admission control nên áp dụng cho **mọi request**, kết hợp MFA, kiểm tra rủi ro đăng nhập và chính sách xử lý mật khẩu bị lộ.

### Tình huống E — Dùng Redis nhưng bộ đếm lệch

Các node gọi `GET` rồi `SET` để tăng bộ đếm. Khi lưu lượng đồng thời lớn, nhiều lần thử bị mất đếm.

**Phân tích:** dùng cập nhật nguyên tử (`INCR` + TTL trong Lua/script hoặc thư viện phù hợp), kiểm tra tính nhất quán xuyên node và xử lý sự cố Redis rõ ràng.

### Tình huống F — KDF memory-hard bị làm quá tải

Hệ thống dùng Argon2id với memory cost cao. Đối tượng gửi hàng trăm request mỗi giây qua nhiều IP và username.

**Phân tích:** per-account không đủ vì mỗi request có identifier khác nhau. Cần giới hạn nguồn/tổng, giới hạn KDF worker/queue và giám sát RAM, không tự chuyển sang SHA-256 một vòng.

### Tình huống G — Đã đúng mật khẩu nhưng MFA sai nhiều lần

Ứng dụng xóa ngay toàn bộ limiter khi password đúng, dù người đăng nhập chưa vượt qua mã OTP.

**Phân tích:** nếu mật khẩu đã bị lộ, kẻ tấn công có thể lợi dụng để tiếp tục thử MFA. Cần limiter độc lập cho OTP/push và chính sách chỉ giảm/xóa một số bộ đếm sau khi xác thực đủ mức.

### Tình huống H — 429 chỉ xuất hiện với email có tài khoản

Ứng dụng lưu bộ đếm account thật và trả `429 Account locked`, nhưng email không tồn tại chỉ trả `401`.

**Phân tích:** response làm lộ trạng thái tài khoản. Cần thiết kế pre-auth identifier limiter áp dụng cả input không tồn tại và phản hồi công khai không dựa trên việc account có tồn tại.

## 14. Bảng kiểm triển khai và thử nghiệm

| Kiểm tra | Kết quả mong đợi |
| --- | --- |
| Có phân biệt online và offline guessing không? | Rate limiting bảo vệ API, password hashing chống dò đoán verifier bị lộ |
| Có kiểm soát request trước KDF không? | Giảm CPU/RAM exhaustion, không đợi verify xong mới đếm mọi thứ |
| Có nhiều lớp source/identifier/global không? | Chống brute force, spraying, credential stuffing và burst |
| Có dựa vào IP đúng từ proxy tin cậy không? | Không bị giả `X-Forwarded-For` để vượt limiter |
| Per-identifier limiter áp dụng cho account không tồn tại không? | Tránh phản hồi cho biết account có tồn tại |
| Key chứa email có được giả danh và giới hạn cardinality không? | Không tạo kho plaintext identifier hoặc vô số key |
| Bộ đếm phân tán có nguyên tử không? | Không mất đếm khi nhiều request/node cùng xử lý |
| Có TTL, giám sát Redis và kế hoạch lỗi dependency không? | Không mở vô hạn KDF khi limiter hỏng |
| Có tránh lockout vĩnh viễn hoặc do attacker điều khiển? | Có backoff/step-up/phục hồi và kiểm tra false positive |
| Có limiter cho MFA và signup/reset không? | Password đúng chưa mặc nhiên tạo phiên; OTP không được thử vô hạn |
| Có giới hạn concurrent KDF và hàng đợi không? | Giữ ngân sách CPU/RAM, không nhận vô hạn request |
| Có response và timing không làm lộ account không? | Thông báo đủ chung, kiểm thử enumeration |
| Có đo tác động tới người dùng thật không? | Theo dõi tỉ lệ throttle hợp lệ, SLO và accessibility |
| Có chặn log password/verifier/OTP không? | Telemetry chỉ có metadata và tín hiệu được kiểm soát |

### Gợi ý các bài kiểm thử cụ thể

```text
1. Một IP gửi burst > capacity              -> một số request bị chặn trước KDF
2. Một identifier từ nhiều IP                -> limiter identifier vẫn có tác dụng
3. Nhiều identifier từ một IP                -> limiter source nhận ra spraying
4. Request qua nhiều instance                -> số đếm dùng chung, không reset theo node
5. Cùng lúc nhiều request vào một key        -> tăng counter nguyên tử, không mất đếm
6. Account tồn tại/không tồn tại             -> không rò rỉ rõ qua response limiter
7. User hợp lệ qua NAT đông người            -> đo/điều chỉnh false positive
8. Username chứa ký tự lạ hoặc rất dài       -> chuẩn hóa/giới hạn input trước tạo key
9. Định danh được thử vô hạn                 -> source/global limit bảo vệ Redis và KDF
10. Redis unavailable                        -> áp dụng policy fallback/deny đã thiết kế
11. Password đúng nhưng MFA sai              -> không cấp session; MFA limit vẫn hoạt động
12. Đột biến KDF concurrent                   -> queue/backpressure, không OOM
13. Verifier cost bất thường                 -> từ chối trước khi chạy KDF
14. Request bị chặn                          -> không chạy password hash đắt tài nguyên
15. Password sai trên tài khoản thật          -> generic failure, cập nhật risk
16. Người dùng hoàn tất MFA                  -> cấp session, cập nhật counters theo policy
```

## 15. Những lỗi thiết kế cần tránh

| Sai lầm | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Chỉ giới hạn sau khi chạy password hash | Request vẫn tiêu tốn KDF, dễ quá tải | Admission control trước KDF |
| Chỉ theo IP | NAT gây false positive, botnet né được | Kết hợp source, identifier, tenant, global |
| Chỉ theo account thật | Dễ enumeration và spraying | Giới hạn attempted identifier kể cả account không tồn tại |
| Chỉ đếm mật khẩu sai | Credential stuffing có mật khẩu đúng vẫn chạy | Admission cho mọi request; MFA/risk signals |
| Khóa account cứng quá dễ | Người ngoài gây DoS bằng sai mật khẩu | Backoff, challenge, phục hồi, theo dõi tác động |
| Tin mọi `X-Forwarded-For` | Client có thể giả IP để né giới hạn | Trusted proxy configuration |
| Dùng bộ đếm RAM mỗi node | Tránh hạn mức bằng thay node | Shared limiter hoặc điều phối phân tán |
| Dùng `GET`/`SET` không nguyên tử | Lost update khi concurrency cao | Cập nhật nguyên tử/trọn cửa sổ |
| Cho phép client tự đặt cost hoặc key | Có thể bypass limiter hay gây resource exhaustion | Quyết định bằng chính sách phía server |
| Redis lỗi thì luôn bỏ rate limit | Mở đường DoS đăng nhập | Fallback/deny có kiểm soát, cảnh báo |
| Xóa hết risk state sau password đúng | Bỏ qua thử MFA/hoạt động đáng ngờ | Dựa trên trạng thái xác thực đầy đủ |
| Log đầy đủ username, password và verifier | Rò rỉ dữ liệu có thể dùng để đoán offline | Telemetry tối thiểu, giả danh và phân quyền |
| Dùng CAPTCHA làm phòng vệ duy nhất | Bot vẫn có đường thử, người dùng gặp cản trở | Limiter, MFA, phát hiện lạm dụng và password KDF |

## 16. Ghi nhớ

- **Rate limiting đăng nhập làm chậm việc thử mật khẩu qua API, không ngăn trực tiếp dò đoán ngoại tuyến** từ bản sao password verifier. Phải kết hợp Argon2id/scrypt/bcrypt/PBKDF2 phù hợp, salt riêng và quản lý dữ liệu xác thực.
- **Giới hạn trước khi chạy KDF tốn tài nguyên.** Sau verify, ghi nhận sai mật khẩu và tín hiệu rủi ro để quyết định step-up/MFA; đừng chỉ đếm các lần sai.
- **Không dựa vào một khóa duy nhất.** Phối hợp IP/prefix tin cậy, attempted identifier, tenant/global, số KDF đồng thời và limiter riêng cho MFA/reset.
- **Token bucket, sliding window và fixed window có đánh đổi khác nhau.** Khi chạy nhiều node, phải có thao tác nguyên tử và cơ chế TTL/failover rõ ràng.
- **Tránh account enumeration và targeted lockout.** Rate limit cho cả định danh không tồn tại, phản hồi đủ chung, không khóa tài khoản lâu dài chỉ vì kẻ xấu cố ý đăng nhập sai.
- **Giám sát cả an ninh lẫn trải nghiệm.** Theo dõi false positive, p95/p99, tài nguyên, Redis/limiter errors, MFA và thành công của người dùng hợp lệ để điều chỉnh chính sách có căn cứ.

### Tài liệu tham khảo

- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): chống brute force, phản hồi lỗi chung, MFA và quản lý luồng xác thực.
- [OWASP — Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html): nhận diện credential stuffing, các lớp phòng vệ và phát hiện bot.
- [OWASP — Blocking Brute Force Attacks](https://owasp.org/www-community/controls/Blocking_Brute_Force_Attacks): rủi ro account lockout, giới hạn nguồn và cân bằng khả năng sử dụng.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password hashing, work factor và phòng dò đoán offline.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b/): chống online guessing, password verifier và yêu cầu quản lý phiên/xác thực.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `429 Too Many Requests` và thông tin `Retry-After`.
