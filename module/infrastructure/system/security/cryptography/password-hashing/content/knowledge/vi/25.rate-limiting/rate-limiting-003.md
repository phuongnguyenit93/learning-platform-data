# Rate limit theo IP trong luồng đăng nhập và password hashing

> **Chương:** Rate limiting
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; sử dụng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.
>
> **Mục tiêu:** Thiết kế cơ chế **giới hạn tốc độ theo địa chỉ IP** cho các endpoint xác thực, biết lấy IP phía client từ hạ tầng proxy đáng tin cậy, chọn thuật toán và tham số phù hợp, triển khai bộ đếm nguyên tử khi có nhiều instance, xử lý NAT/IPv6 và phối hợp các biện pháp chống brute force, credential stuffing cũng như gây quá tải password hasher.

## 1. Rate limit theo IP là gì và dùng để làm gì?

**Rate limiting theo IP** là cơ chế quy định một địa chỉ IP nguồn được thực hiện tối đa bao nhiêu yêu cầu trong một khoảng thời gian hoặc được tiêu thụ tối đa bao nhiêu “đơn vị cho phép” theo một thuật toán điều tiết.

Ví dụ, ứng dụng có thể đặt **ngưỡng thử nghiệm** tối đa 10 yêu cầu đăng nhập cho một IP trong 60 giây, rồi trả phản hồi hạn chế tốc độ tới những yêu cầu tiếp theo. Đây là **ví dụ minh họa**, không phải số ngưỡng được khuyến nghị cho tất cả dịch vụ. Ngưỡng sản xuất cần được lựa chọn dựa trên mức độ rủi ro, loại endpoint, số lượng người dùng chia sẻ IP, tính chất lưu lượng và phép đo tải.

Trong hệ thống dùng password hashing, rate limit theo IP có ba vai trò chính:

1. **Giảm đoán mật khẩu trực tuyến:** đối thủ không thể gửi số lượng lớn mật khẩu ứng viên qua API từ cùng một IP mà không gặp giới hạn.
2. **Giảm credential stuffing:** hạn chế số lần thử cặp email/mật khẩu có được từ vụ lộ dữ liệu khác, dù biện pháp IP đơn lẻ chưa đủ chống mạng botnet phân tán.
3. **Bảo vệ tài nguyên xác minh:** mỗi phép verify Argon2id/scrypt có thể chiếm nhiều CPU và RAM. Từ chối trước khi chạy KDF giúp giảm nguy cơ endpoint đăng nhập bị lợi dụng gây từ chối dịch vụ (DoS).

Điểm cần hiểu rõ: **rate limit theo IP không làm password hash mạnh hơn**. Nếu kẻ tấn công đã lấy được cơ sở dữ liệu chứa hash và salt, họ có thể đoán mật khẩu **ngoại tuyến** trên phần cứng của mình mà không gửi request tới API. Để chống tình huống đó, vẫn cần Argon2id/scrypt hoặc thuật toán password hashing chuyên dụng với salt riêng, tham số chi phí phù hợp và mật khẩu khó đoán.

## 2. IP là tín hiệu hữu ích, không phải danh tính người dùng

Địa chỉ IP phản ánh điểm thoát mạng trong đường đi của gói tin, **không xác nhận một con người hay một thiết bị cụ thể**.

| Môi trường | Một IP có thể đại diện cho | Hệ quả đối với rate limit |
| --- | --- | --- |
| Mạng gia đình | Nhiều thiết bị phía sau router/NAT. | Một người dùng thử sai có thể khiến người khác bị giới hạn chung. |
| Trường học, công ty, quán cà phê | Hàng trăm người cùng IP công cộng. | Ngưỡng thấp gây false positive và khó đăng nhập hợp lệ. |
| Mạng di động dùng CGNAT | Nhiều thuê bao cùng IP đầu ra. | Có thể khóa nhầm số lượng người dùng lớn. |
| Người dùng VPN hoặc proxy | Nhiều người cùng nút thoát, hoặc một người đổi nút. | Một IP không còn là định danh ổn định. |
| IPv6 với địa chỉ tạm thời | Một thiết bị thay IPv6 trong cùng prefix. | Đếm từng địa chỉ /128 có thể bị né bằng cách xoay địa chỉ. |
| Botnet phân tán | Mỗi IP chỉ thực hiện ít lần thử. | Per-IP limit có thể không kích hoạt dù tổng số lần thử lớn. |

**Hệ quả:** Không thiết kế bảo vệ xác thực chỉ từ “IP nào sai quá N lần thì khóa vĩnh viễn”. IP có thể thay đổi hoặc bị chia sẻ, nên quyết định phải có **thời hạn, khả năng hồi phục và tín hiệu bổ sung**.

Phân biệt:

- **Rate limiting:** giới hạn số yêu cầu hoặc tốc độ tiêu thụ tài nguyên trong một thời gian.
- **Account-based throttling:** hạn chế các lần thử nhắm tới một tài khoản, bất kể IP.
- **Adaptive risk control:** thay đổi biện pháp theo nguy cơ, ví dụ nhiều tài khoản bị thử từ cùng IP, fingerprint hoặc tín hiệu bất thường.
- **WAF/bot mitigation:** chặn, làm chậm hoặc yêu cầu kiểm tra ở lớp edge; không thay thế logic bảo vệ credential trong backend.
- **Account lockout:** hạn chế quyền đăng nhập vào tài khoản một thời gian; cần cân nhắc DoS với nạn nhân và khả năng khôi phục.

Kết hợp hợp lý thường là **theo IP + theo tài khoản/định danh + hạn mức tài nguyên trên toàn dịch vụ**, thay vì chọn một trong các cách rồi coi đã bảo vệ hoàn chỉnh.

## 3. Lấy đúng IP client: ranh giới tin cậy của reverse proxy

Ứng dụng hiện đại thường chạy sau CDN, load balancer, ingress hoặc reverse proxy. Khi đó **địa chỉ peer TCP của app** có thể là IP proxy, không phải IP người dùng.

Ví dụ:

~~~text
Client 203.0.113.10
    |
    v
CDN / WAF (đáng tin cậy)
    |
    v
Load balancer (đáng tin cậy)
    |
    v
Ứng dụng (peer TCP là IP của load balancer)
~~~

Trong mô hình này, proxy có thể ghi IP nguồn vào header như **X-Forwarded-For**, **Forwarded** hoặc header riêng của CDN. Nhưng những header HTTP đó **có thể bị client tự khai báo** nếu không được hạ tầng chuẩn hóa và kiểm soát.

### Sai: tin mọi header X-Forwarded-For

~~~python
# SAI khi request có thể đi trực tiếp từ Internet:
client_ip = request.headers.get("X-Forwarded-For", "").split(",")[0]

if allowed(client_ip):
    verify_password(...)
~~~

Đối thủ có thể tự gửi:

~~~http
POST /login HTTP/1.1
Host: example.test
X-Forwarded-For: 198.51.100.42
Content-Type: application/json

{"email":"user@example.test","password":"wrong"}
~~~

Ở request tiếp theo, đối thủ đổi header sang địa chỉ khác. Nếu backend tin header này, đối thủ có thể **đổi khóa bucket rate limit tùy ý**. Địa chỉ IP trong ví dụ là địa chỉ dùng cho tài liệu, không nhằm chỉ một người thật.

### Đúng: IP phải đến từ chuỗi proxy đã xác minh

Các nguyên tắc:

1. **Chỉ cho phép kết nối đến backend từ những proxy/ingress được tin cậy** bằng firewall, security group, mạng riêng hoặc biện pháp xác thực kết nối thích hợp.
2. Cấu hình proxy ở **biên tin cậy** để ghi đè hoặc làm sạch thông tin forwarded do client giả mạo; thiết kế cách xác định hop nào đáng tin.
3. Ứng dụng chỉ đọc **client IP do framework/proxy đã xác thực và chuẩn hóa**. Không tự chọn phần tử đầu tiên của X-Forwarded-For nếu chưa có hợp đồng hạ tầng.
4. Kiểm thử cả **đường đi bình thường** và **đường bypass CDN**: nếu backend có thể bị gọi trực tiếp thì cấu hình trust-proxy có thể biến thành lỗ hổng.
5. Bảo trì danh sách proxy tin cậy khi hạ tầng thay đổi; không cấu hình “trust all proxies” tùy tiện.

**Ví dụ khái niệm:** API gateway xác định địa chỉ IP qua kết nối nguồn và chuỗi proxy tin cậy, sau đó truyền một thuộc tính nội bộ **verified_client_ip** cho middleware xác thực. Backend sử dụng giá trị này, không sử dụng chuỗi header chưa xác minh do người dùng gửi.

~~~text
untrusted HTTP request
  -> trusted edge: xác định IP, loại bỏ forwarded header không tin cậy
  -> authenticated ingress
  -> trusted_client_ip (đã chuẩn hóa)
  -> rate limiter
  -> password verifier
~~~

Tài liệu của framework thường có chế độ cấu hình trust proxy hoặc trusted hosts/proxies. Cần cấu hình theo **sơ đồ mạng thực tế**, vì cùng một lựa chọn có thể đúng khi chạy sau proxy được bảo vệ và sai khi backend mở trực tiếp ra Internet.

## 4. Chuẩn hóa địa chỉ IPv4 và IPv6 trước khi làm khóa

Cùng một địa chỉ có thể có nhiều dạng chuỗi. Ví dụ IPv6 có dạng đầy đủ và dạng rút gọn; một số hệ thống còn nhận **IPv4-mapped IPv6 address**. Nếu tạo bucket trực tiếp bằng chuỗi chưa chuẩn hóa, một địa chỉ có thể bị tính thành nhiều bucket.

~~~text
IPv6 dạng dài:  2001:0db8:0000:0000:0000:0000:0000:0001
IPv6 dạng gọn: 2001:db8::1

IPv4:              192.0.2.10
IPv4-mapped IPv6:  ::ffff:192.0.2.10
~~~

Các địa chỉ trên chỉ là ví dụ từ không gian địa chỉ tài liệu. Hệ thống nên parse bằng thư viện IP chuẩn và chuẩn hóa **trước khi** tạo khóa rate limit.

**Đối với IPv6**, cần cân nhắc chọn cách nhóm:

- **Theo địa chỉ /128:** chính xác với địa chỉ cụ thể, ít gây tác động giữa các địa chỉ; có thể bị né nếu client dễ dàng đổi IPv6 tạm thời.
- **Theo prefix như /64:** hạn chế việc xoay địa chỉ trong một mạng con, nhưng có thể chặn nhầm nhiều người/thiết bị cùng subnet. Không mặc định mọi /64 đại diện cho một người.
- **Cách kết hợp:** bucket cá nhân theo IP và bucket bổ sung theo prefix ở những endpoint/rủi ro phù hợp, với ngưỡng khác nhau.

**Không có một prefix IPv6 tối ưu cho mọi nhà mạng.** Việc cấp phát có thể khác nhau theo nhà cung cấp, mạng gia đình và doanh nghiệp; cần đo tỉ lệ false positive. Tương tự, không nên chặn cả dải IPv4 chỉ vì một IP có hành vi xấu, trừ khi có tín hiệu và chính sách đủ mạnh.

## 5. Chọn thuật toán: fixed window, sliding window hay token bucket?

Một bộ giới hạn tốc độ cần có thuật toán xác định **khi nào request còn được phép**.

| Thuật toán | Ý tưởng | Ưu điểm | Nhược điểm |
| --- | --- | --- | --- |
| **Fixed window counter** | Đếm số request trong cửa sổ cố định hoặc trong khoảng TTL bắt đầu từ request đầu. | Dễ triển khai, ít bộ nhớ, nhanh. | Có thể tạo burst gần ranh giới hai cửa sổ. |
| **Sliding window log** | Lưu thời điểm các request trong khoảng thời gian trượt. | Kiểm soát chính xác số lần trong từng khoảng trượt. | Bộ nhớ và xử lý cao nếu số request lớn. |
| **Sliding window counter** | Kết hợp bộ đếm các cửa sổ gần nhau để ước lượng cửa sổ trượt. | Ít dữ liệu hơn log, giảm burst ranh giới. | Thường là xấp xỉ, cần hiểu sai số. |
| **Token bucket** | Bucket có dung lượng tối đa, token được bổ sung theo thời gian; mỗi request lấy token. | Cho phép burst có kiểm soát, giữ tốc độ trung bình dài hạn. | Cần cập nhật trạng thái nguyên tử, xử lý đồng hồ và TTL. |
| **Leaky bucket/GCRA** | Điều tiết theo “thời gian đến lý thuyết” hoặc dòng chảy ổn định. | Điều khiển nhịp tốt, có thể gọn dữ liệu. | Cần hiểu đúng cách tính và giới hạn burst. |

### Fixed window và vấn đề ranh giới

Giả sử chính sách minh họa là **10 request/phút** theo cửa sổ lịch cố định. Đối thủ có thể gửi 10 request vào cuối phút thứ nhất và thêm 10 request ngay đầu phút thứ hai. Trong một khoảng rất ngắn, server đã nhận gần 20 request, dù mỗi cửa sổ lịch không vượt 10.

~~~text
Cửa sổ A:   ... 10 request sát giây 59
Cửa sổ B:   10 request sát giây 00 ...
              ^ Hai đợt sát nhau
~~~

Nếu dùng cửa sổ TTL bắt đầu từ request đầu, khả năng burst ở thời điểm hết hạn vẫn tồn tại. Với endpoint tốn nhiều RAM như Argon2id, cần xét **burst/peak concurrency**, không chỉ số request trung bình.

### Token bucket

Gọi:

- **B**: dung lượng bucket tối đa, tính bằng token;
- **r**: tốc độ bổ sung token/giây;
- **q**: số token cần cho một request;
- **t**: thời điểm hiện tại; **t₀**: thời điểm bucket được cập nhật lần trước.

Số token có thể sử dụng trước khi xét request tiếp theo:

\[
T_{\mathrm{new}} = \min\bigl(B,\; T_{\mathrm{old}} + r\cdot\max(0,t-t_0)\bigr).
\]

Request được phép nếu **T_new ≥ q**, khi đó trừ q token. Nếu không đủ, từ chối hoặc trì hoãn theo chính sách; không làm bucket âm vô hạn.

**Ví dụ minh họa:** dung lượng 6 token, bổ sung 0,1 token/giây. Có thể thực hiện tối đa 6 request ngay khi bucket đầy; sau đó tốc độ lâu dài gần 1 request/10 giây cho một IP. Đây là mô hình lưu lượng, **không phải thông số bắt buộc** cho mọi API đăng nhập.

Trong production, cần thiết kế cách cập nhật token **nguyên tử** giữa nhiều instance và cách dùng đồng hồ thống nhất.

## 6. Đặt IP rate limit ở đâu trong luồng đăng nhập?

Một endpoint đăng nhập có thể phải thực hiện nhiều việc: tra user, đọc PHC hash, verify Argon2id hoặc bcrypt, kiểm tra MFA và tạo session. **Rate limit theo IP nên chạy càng sớm càng hợp lý**, trước phép hash đắt tiền.

~~~mermaid
flowchart TD
    A["HTTPS request /login"] --> B["Edge: xác định client IP từ trusted proxy"]
    B --> C["Giới hạn input/body + IP rate limit"]
    C --> D{"IP bucket còn cho phép?"}
    D -- "Không" --> E["429 hoặc phản hồi hạn chế phù hợp"]
    D -- "Có" --> F["Giới hạn theo tài khoản/rủi ro"]
    F --> G{"Còn ngân sách global cho KDF?"}
    G -- "Không" --> H["Từ chối có kiểm soát hoặc queue có giới hạn"]
    G -- "Có" --> I["Đọc credential + verify đúng KDF"]
    I --> J{"Password đúng?"}
    J -- "Không" --> K["Lỗi chung, ghi metric an toàn"]
    J -- "Có" --> L["MFA, chính sách tài khoản, session"]
~~~

**Chú ý thứ tự:**

1. **Giới hạn kích thước body và định dạng cơ bản** trước thao tác phân tích dữ liệu nặng, tránh DoS bằng request rất lớn.
2. **IP limiter** dùng IP đã xác minh; không lấy IP từ field do người dùng nhập.
3. **Account-based limiter** và chính sách rủi ro có thể chạy tiếp, nhưng phải hạn chế tiết lộ một tài khoản có tồn tại hay không.
4. **Global concurrency limiter/semaphore** giữ số phép KDF đồng thời trong ngân sách RAM/CPU.
5. Khi được phép mới chạy thư viện **verify** của thuật toán đã lưu.

Trường hợp tài khoản không tồn tại cần được xử lý cẩn thận để tránh **user enumeration** qua thông điệp/thời gian. Một số hệ thống dùng dummy hash với cost tương tự khi không tìm thấy user, nhưng giải pháp đó **tăng chi phí cho request sai**. Vì vậy IP limiter, account limiter và concurrency limit càng quan trọng; dummy hash không tự bảo đảm toàn bộ luồng constant-time.

**Rate limit theo IP không phải cơ chế kiểm tra mật khẩu.** Dù request đã qua limiter, server vẫn phải verify bằng Argon2id/scrypt/bcrypt/PBKDF2 theo salt và cost của bản ghi; không dùng SHA-256(password) cho tài khoản mới chỉ để giảm độ trễ.

## 7. Triển khai minh họa với Redis: bộ đếm có TTL nguyên tử

Với nhiều server cùng xử lý login, bộ đếm trong bộ nhớ của **một instance** không đại diện cho tổng lưu lượng. Nếu có 5 instance độc lập và mỗi instance cho phép 10 request, đối thủ có thể nhận nhiều lần cho phép hơn dự kiến tùy cách load balancer phân phối.

Một cách đơn giản là dùng **Redis** làm kho đếm dùng chung với thao tác **nguyên tử**. Ví dụ dưới đây triển khai **cửa sổ TTL bắt đầu từ request đầu tiên**, không phải sliding window chính xác. Mỗi request được xử lý bằng **một Lua script** để tránh race giữa INCR và EXPIRE.

### Lua script: INCR và PEXPIRE cùng một thao tác

~~~lua
-- KEYS[1]: key của bucket đã được dựng từ client IP đáng tin cậy.
-- ARGV[1]: limit > 0; ARGV[2]: window_ms > 0.
local limit = tonumber(ARGV[1])
local window_ms = tonumber(ARGV[2])

if not limit or limit < 1 or not window_ms or window_ms < 1 then
    return redis.error_reply("invalid limiter configuration")
end

local count = redis.call("INCR", KEYS[1])
if count == 1 then
    redis.call("PEXPIRE", KEYS[1], window_ms)
end

local ttl_ms = redis.call("PTTL", KEYS[1])
if ttl_ms < 0 then
    -- Phòng trạng thái cũ bất thường: đặt lại TTL để tránh key tồn tại mãi.
    redis.call("PEXPIRE", KEYS[1], window_ms)
    ttl_ms = window_ms
end

if count <= limit then
    return {1, ttl_ms, count}
end
return {0, ttl_ms, count}
~~~

**Tại sao cần cùng một script?** Nếu ứng dụng chạy hai lệnh tách biệt INCR rồi EXPIRE, tiến trình có thể chết sau INCR mà chưa gắn TTL. Key có thể tồn tại lâu bất thường, khiến IP bị giới hạn không đúng thời hạn. Script giúp việc tăng và đặt TTL diễn ra nguyên tử ở một Redis primary.

**Giới hạn của script:**

- Nó là **fixed-window-from-first-request**, không giải quyết triệt để burst ở ranh giới TTL.
- Mọi request tính một đơn vị; nếu muốn trọng số khác nhau theo endpoint cần thiết kế thêm.
- Kết quả dựa trên một Redis primary/nhóm khóa nhất quán; replication/failover, mất dữ liệu hoặc partition có thể ảnh hưởng độ chính xác của bộ đếm.
- Giá trị count có thể tăng liên tục khi bị tấn công mạnh trong một cửa sổ; nếu cần chống lạm dụng cực lớn, có thể dùng cấu trúc saturating counter và các giới hạn bảo vệ Redis.
- Không gửi token, password hoặc raw credential qua key/metric. IP có thể là dữ liệu cá nhân và cần được bảo vệ phù hợp.

### Python: tạo khóa bucket từ IP đã chuẩn hóa

Ví dụ dùng **redis-py** và một IP mà API gateway/framework đã xác định là đáng tin cậy. Để tránh lưu **IP ở dạng rõ trong key Redis**, sử dụng HMAC-SHA256 với một bí mật quản lý bên ngoài Redis.

~~~bash
pip install redis
~~~

~~~python
import hashlib
import hmac
import ipaddress
import math

import redis

# Nội dung LIMITER_LUA lấy từ khối Lua ở phần trên.
# Nạp script này từ hằng trong ứng dụng vào Redis khi khởi tạo.
LIMITER_LUA = """
local limit = tonumber(ARGV[1])
local window_ms = tonumber(ARGV[2])
if not limit or limit < 1 or not window_ms or window_ms < 1 then
    return redis.error_reply("invalid limiter configuration")
end
local count = redis.call("INCR", KEYS[1])
if count == 1 then redis.call("PEXPIRE", KEYS[1], window_ms) end
local ttl_ms = redis.call("PTTL", KEYS[1])
if ttl_ms < 0 then
    redis.call("PEXPIRE", KEYS[1], window_ms)
    ttl_ms = window_ms
end
if count <= limit then return {1, ttl_ms, count} end
return {0, ttl_ms, count}
"""


def normalized_ip(trusted_client_ip: str) -> str:
    # Hàm này KHÔNG kiểm chứng nguồn IP: API gateway phải đảm nhiệm.
    ip = ipaddress.ip_address(trusted_client_ip)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.compressed


def bucket_key(trusted_client_ip: str, hmac_key: bytes) -> str:
    normalized = normalized_ip(trusted_client_ip)
    digest = hmac.new(
        hmac_key,
        normalized.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    return "rl:login:ip:v1:" + digest


def check_login_ip_limit(
    redis_client: redis.Redis,
    trusted_client_ip: str,
    hmac_key: bytes,
    limit: int = 10,
    window_ms: int = 60_000,
) -> tuple[bool, int]:
    # limit/window_ms chỉ được lấy từ cấu hình server.
    if limit < 1 or window_ms < 1:
        raise ValueError("Invalid limiter settings")

    key = bucket_key(trusted_client_ip, hmac_key)
    allowed, ttl_ms, _count = redis_client.eval(
        LIMITER_LUA, 1, key, limit, window_ms
    )
    retry_after_seconds = max(1, math.ceil(int(ttl_ms) / 1000))
    return bool(allowed), retry_after_seconds
~~~

**Cách sử dụng (pseudocode framework):**

~~~python
# verified_client_ip: thuộc tính do trusted ingress/framework cấu hình đúng.
# request.email và request.password: dữ liệu đăng nhập, KHÔNG log.
allowed, retry_seconds = check_login_ip_limit(
    redis_client,
    verified_client_ip,
    rate_limit_hmac_key_from_secret_manager,
)

if not allowed:
    return http_response(
        status=429,
        headers={"Retry-After": str(retry_seconds)},
        body={"error": "Too many requests. Please try again later."},
    )

# Tiếp tục với limiter theo account/risk và semaphore trước KDF.
# Sau đó mới verify password bằng thư viện Argon2id/bcrypt/...
~~~

**Điều kiện triển khai:**

- **verified_client_ip phải được xác định an toàn tại gateway**; hàm normalized_ip chỉ chuẩn hóa ký tự, **không biết ai đã gửi IP**. Không đưa header giả mạo trực tiếp vào hàm này.
- Khóa HMAC phải được quản lý trong **secret manager**, có đủ entropy, không hard-code; HMAC ở đây dùng để **tạo key limiter**, không phải phương pháp lưu mật khẩu.
- Namespace nên bao gồm **môi trường/tenant/endpoint** theo thiết kế để các nhóm lưu lượng không vô tình trộn vào nhau.
- TTL/limit trong ví dụ chỉ minh họa; cần định nghĩa riêng cho login, đăng ký, forgot password, reset token và MFA theo nguy cơ.
- Redis client và kết nối phải có **timeout**, TLS/quyền phù hợp, hạn chế số kết nối và metric riêng; nếu Redis gặp sự cố cần có chiến lược suy giảm dịch vụ.
- Không coi một Redis limiter là nguồn sự thật duy nhất để quyết định **đúng mật khẩu**. Thư viện password hashing và chính sách đăng nhập vẫn chịu trách nhiệm xác thực.

### Thông báo lỗi khi bị giới hạn

HTTP **429 Too Many Requests** cùng header **Retry-After** là lựa chọn thường gặp cho một endpoint bị giới hạn tốc độ. Retry-After có thể chứa số giây dương hoặc ngày HTTP theo chuẩn; ví dụ trên sử dụng số giây.

Tuy nhiên, nếu chính sách bảo mật cố gắng tránh phân biệt một tài khoản tồn tại hay không, đừng trả các kiểu phản hồi hoàn toàn khác nhau **dựa trên trạng thái user**. Rate limit nên được áp dụng theo thứ tự và cách đo nhất quán, thông báo không tiết lộ email đã đăng ký hay chưa.

## 8. Kết hợp per-IP với per-account và global limiter

**Một IP có thể là nhiều người**, và **một người tấn công có thể có nhiều IP**. Thiết kế có sức chống chịu thường có nhiều lớp:

| Lớp | Key gợi ý | Giảm nguy cơ | Hạn chế |
| --- | --- | --- | --- |
| Per-IP | Địa chỉ IP/prefix đã xác minh và chuẩn hóa. | Một nguồn gửi request quá nhanh. | Dễ né bằng IP phân tán; có thể chặn nhầm NAT. |
| Per-account identifier | Định danh được chuẩn hóa/hashed theo chính sách, kể cả khi user không tồn tại. | Nhiều IP cùng nhắm một tài khoản. | Có nguy cơ bị dùng gây DoS cho nạn nhân; tránh tiết lộ tồn tại tài khoản. |
| Per-IP + account | Cặp IP và định danh. | Nguồn IP cố thử một tài khoản. | Không thay thế limiter tổng theo account hoặc IP. |
| Device/session risk | Device binding/đặc điểm rủi ro khi đáng tin cậy. | Phát hiện một số hành vi bot bất thường. | Device fingerprint có vấn đề riêng tư và dễ giả mạo. |
| Global KDF concurrency | Số phép Argon2id/scrypt đang chạy. | RAM/CPU cạn khi có nhiều nguồn tấn công. | Không phân biệt được request tốt/xấu; cần hàng đợi và chính sách công bằng. |
| Edge/WAF | Địa chỉ, ASN hoặc tín hiệu bot theo hạ tầng. | Chặn một phần lưu lượng trước app. | Có false positive; không được xem là xác thực danh tính. |

Không nên chỉ giới hạn **lần đăng nhập thất bại** sau khi đã verify KDF: lúc đó server đã phải trả chi phí tài nguyên cho mỗi request. Một lớp **quota trên mọi attempt trước KDF** bảo vệ năng lực tính toán; các bộ đếm thất bại và tín hiệu rủi ro có thể bổ sung để giảm false positive ở người dùng hợp lệ.

**Không tạo cơ chế lockout quá dễ bị thao túng**: một đối thủ có thể cố tình gửi mật khẩu sai để khóa tài khoản người khác. Dùng giới hạn có thời hạn, tăng dần, kênh hỗ trợ và biện pháp xác minh bổ sung, thay vì khóa vĩnh viễn ngay sau một ngưỡng cố định.

Với nhiều instance, mỗi lớp cần chia sẻ trạng thái hoặc có cơ chế phân bổ quota rõ ràng. Nếu bộ đếm theo account nằm cục bộ mỗi máy, đối thủ có thể được hưởng nhiều quota tùy số instance.

## 9. Chống credential stuffing và botnet phân tán

Credential stuffing khác brute force thuần túy: đối thủ mang **cặp tài khoản/mật khẩu đã lộ ở dịch vụ khác** để thử. Một IP chỉ gửi một hoặc hai request cho mỗi tài khoản, trong khi tổng request đến từ hàng nghìn IP.

Vì vậy per-IP limiting thường **không đủ**. Các dấu hiệu nên quan sát:

- Tỷ lệ thất bại cao trên **nhiều định danh**, cùng user agent hoặc mạng có dấu hiệu tự động hóa.
- Nhiều IP khác nhau cùng thử **một tài khoản**.
- Mức độ tăng bất thường ở endpoint login/reset/MFA.
- Các lần đăng nhập thành công nhưng có mô hình rủi ro khác thường, ví dụ từ nguồn trước đó chủ yếu thất bại.

Biện pháp bổ sung:

1. Rate limit trên **định danh tài khoản đã chuẩn hóa**, kể cả với identifier không tồn tại, với cẩn trọng tránh enumeration.
2. Theo dõi credential-stuffing signal và áp dụng **step-up authentication/MFA** khi phù hợp.
3. Sử dụng password breach screening, khuyến khích passphrase dài, từ chối mật khẩu đã lộ và hỗ trợ xác thực kháng phishing.
4. Bảo vệ phiên, token, thông báo đăng nhập bất thường và khả năng thu hồi session sau sự cố.
5. Đặt ngưỡng và hành động khác nhau theo endpoint/rủi ro, tránh phạt toàn bộ người dùng sau NAT của cùng một tổ chức.

**CAPTCHA không phải lá chắn duy nhất**: có thể bị vượt bằng dịch vụ giải CAPTCHA, tự động hóa nâng cao hoặc gây khó cho người dùng thật. Nếu áp dụng, nên dùng theo đánh giá rủi ro và kiểm chứng hiệu quả, không thay cho limiter, MFA và bảo vệ credential.

## 10. Rate limiting và chi phí của Argon2id/scrypt

KDF memory-hard làm mỗi phép verify đắt hơn, nhưng cũng tạo nguy cơ **resource exhaustion** khi endpoint mở cho Internet.

Ví dụ nếu Argon2id dùng memory_cost = **65.536 KiB ≈ 64 MiB** trên một phép tính, **20 phép verify đồng thời** có thể cần gần **1,25 GiB vùng nhớ hashing**, chưa tính runtime, DB client, cache, allocator, worker và overhead. Đây là ước lượng cho ngân sách, không phải cam kết RSS chính xác.

~~~text
Rough KDF memory budget:
    1 phép đang chạy   ~64 MiB
    8 phép đang chạy   ~512 MiB
   20 phép đang chạy   ~1.280 MiB (~1,25 GiB)

Đây là phần memory cost của KDF, không phải toàn bộ bộ nhớ process.
~~~

Với **scrypt**, vùng nhớ ROMix chính thường ước lượng bằng **128 × N × r byte**; memory footprint thực tế cần đo theo thư viện và tham số p. Với bcrypt và PBKDF2, chi phí chủ yếu nằm ở CPU thay vì vùng RAM memory-hard lớn, nhưng vẫn có nguy cơ chiếm CPU khi bị flood.

### Một limiter đủ chưa?

**Chưa.** Nếu giả sử có 100 IP cùng thực hiện 1 request tại một thời điểm, mỗi IP đều nằm dưới ngưỡng 10 request/phút nhưng server vẫn nhận 100 phép Argon2id đồng thời. Vì vậy cần thêm:

- **Global hoặc per-instance semaphore** giới hạn số phép KDF chạy đồng thời.
- **Hàng đợi có kích thước tối đa**, timeout và chính sách trả lỗi khi quá tải; không xếp vô hạn.
- **Rate limiting theo IP và account** để giảm lưu lượng có chủ đích.
- **Giám sát p50/p95/p99, CPU, peak RSS, queue depth, số 429 và timeout** dưới tải thực tế.
- **Thử tải có kiểm soát** trước khi tăng cost, đảm bảo ngưỡng bảo mật được duy trì thay vì giảm tùy tiện để đạt SLO.

Không dùng rate limit làm lý do lưu mật khẩu bằng SHA-1/SHA-256 đơn thuần hoặc bỏ salt. Rate limiting chống đoán trực tuyến và DoS; password hashing chuyên dụng chống dò đoán **ngoại tuyến**.

## 11. Redis không sẵn sàng: fail-open, fail-closed và graceful degradation

Nếu ứng dụng phụ thuộc Redis cho limiter, Redis có thể timeout, mất kết nối, failover hoặc bị quá tải. Bỏ qua tình huống này có thể dẫn tới hai cực đoan:

- **Fail-open hoàn toàn:** tất cả request được đi tiếp; đối thủ có thể lợi dụng downtime để flood phép KDF.
- **Fail-closed hoàn toàn:** không ai có thể đăng nhập, tạo ra outage ngay cả khi DB và password verifier còn hoạt động.

Không có chính sách tuyệt đối đúng cho mọi dịch vụ. Cần quyết định theo **mô hình rủi ro** và tài nguyên:

| Tình huống | Hướng xử lý có thể chấp nhận | Điều cần giám sát |
| --- | --- | --- |
| Redis chậm ngắn hạn | Timeout nhanh; có thể dùng limiter dự phòng cục bộ ngắn hạn với hạn mức nghiêm hơn. | Tỷ lệ timeout, CPU/RAM KDF, số yêu cầu bị từ chối. |
| Endpoint đặc quyền/khôi phục nhạy cảm | Có thể fail-closed hoặc yêu cầu kênh xác minh thay thế. | Tính sẵn sàng và sự cố xác thực. |
| Đăng nhập thông thường | Chọn mode suy giảm phù hợp SLO và rủi ro; **không bỏ global KDF concurrency limit**. | p95/p99, login success và tỷ lệ từ chối. |
| Mất trạng thái limiter sau failover | Có thể reset một phần quota nếu counter chưa được replicate. | Tốc độ request bất thường sau failover, khả năng khôi phục. |
| Lạm dụng chính Redis bằng key cardinality cao | Giới hạn TTL, phân vùng namespace, giám sát số key và eviction. | Memory usage, evicted keys, command latency. |

**Lưu ý:** Nếu dùng limiter dự phòng **tại từng instance**, quota không còn được chia sẻ toàn cluster. Nó chỉ là biện pháp giảm thiệt hại, không thể coi là giữ nguyên chính sách toàn cục.

Hệ thống nên mô tả rõ **điều gì xảy ra khi không tính được limit** trong runbook: từ chối, chấp nhận có điều kiện hay chuyển sang chế độ suy giảm. Không để exception khiến middleware bỏ qua tất cả kiểm soát an toàn một cách vô tình.

## 12. Metrics, kiểm thử và vận hành

### Các metric cần thu thập

Một limiter đúng về mặt thuật toán nhưng có ngưỡng sai vẫn gây khó chịu hoặc không bảo vệ được dịch vụ. Nên đo:

| Nhóm metric | Ví dụ | Mục đích |
| --- | --- | --- |
| **Lưu lượng** | Requests/second theo endpoint, mã phản hồi, số bucket đang hoạt động. | Nhận biết đợt tăng đột biến và định cỡ hệ thống. |
| **Hạn chế** | Tỷ lệ 429, thời gian Retry-After, số nguồn bị giới hạn. | Kiểm tra ngưỡng có quá chặt/quá lỏng. |
| **Sai lệch người dùng thật** | Tỷ lệ đăng nhập hợp lệ bị rate limit tại mạng doanh nghiệp/CGNAT. | Đánh giá false positive theo môi trường chia sẻ IP. |
| **Tài nguyên KDF** | Argon2id p95/p99, CPU, peak RSS, số tác vụ đang chạy. | Kiểm soát DoS do password verification. |
| **Hạ tầng limiter** | Redis latency, timeout, memory/eviction, failover. | Phát hiện limiter trở thành điểm nghẽn. |
| **Tấn công phân tán** | Nhiều IP nhắm một identifier, số tài khoản khác nhau được thử. | Biết lúc nào per-IP limit đang bị né. |

**Quyền riêng tư:** IP là dữ liệu có khả năng định danh cá nhân tùy bối cảnh. Không đưa IP thô vào mọi log hoặc dashboard chỉ vì dễ thao tác; cân nhắc HMAC cho khóa bucket, thời hạn lưu và quyền truy cập. Nếu dùng HMAC, cần quản lý vòng đời khóa: đổi khóa đột ngột sẽ tạo namespace bucket mới, tạm thời reset quota cũ; cần ghi nhận điều này trong kế hoạch vận hành.

### Ma trận kiểm thử tối thiểu

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Dưới ngưỡng IP cho phép | Request đi tiếp tới account/global limiter rồi xác minh mật khẩu. |
| Vượt ngưỡng IP | Phản hồi hạn chế nhất quán, không thực hiện verify KDF tốn RAM. |
| Nhiều request đồng thời cùng IP | Bộ đếm nguyên tử; không cho vượt quota do race INCR/EXPIRE. |
| Hai IP khác nhau | Có bucket độc lập nếu chính sách per-IP. |
| IPv6 dạng đầy đủ và rút gọn | Cùng key sau chuẩn hóa. |
| IPv4 và IPv4-mapped IPv6 | Cùng key sau xử lý mapped address. |
| Client tự sửa X-Forwarded-For | Không đổi verified_client_ip nếu edge cấu hình đúng. |
| Request đi trực tiếp qua đường bypass proxy | Bị chặn hoặc được xử lý theo trust boundary, không tin header giả. |
| Nhiều người sau cùng IP NAT | Hạn mức và chính sách khôi phục giảm false positive; không khóa vĩnh viễn. |
| Một user bị thử từ nhiều IP | Account limiter/risk controls vẫn phát hiện hoặc hạn chế. |
| Redis restart hoặc failover | Hành vi suy giảm đúng chính sách; global KDF concurrency vẫn có hiệu lực. |
| Client gửi payload rất lớn | Bị từ chối trước KDF theo giới hạn input/body. |
| Request 429 | Có Retry-After hợp lệ nếu sử dụng, không lộ user tồn tại. |
| Tăng Argon2id m/t/p | SLO và peak RAM được đo lại dưới tải và concurrency mới. |
| Login thành công từ IP bị giới hạn | Không được âm thầm bỏ limiter chỉ vì thông tin đăng nhập có vẻ đúng. |

### Một tình huống kiểm tra kiến trúc

Giả sử API đăng nhập có 4 instance, mỗi instance có thể chạy tối đa **8 phép Argon2id song song**. Team thiết lập per-IP rate limit **10 request/60 giây** ở bộ nhớ cục bộ trên mỗi instance.

Đánh giá:

1. Với cùng một IP, request có thể phân bố qua nhiều instance; quota thực tế **không còn chắc là 10**. Cần shared limiter ở edge/Redis hoặc quota phân phối có chứng minh rõ.
2. Trong một thời điểm, 4 × 8 = **32 phép KDF** có thể chạy, mỗi phép 64 MiB thì riêng vùng hashing có thể gần **2 GiB** trên toàn cluster. Đây là mức ước lượng, phải kiểm tra theo từng instance và overhead.
3. Nếu kẻ tấn công dùng 100 IP khác nhau với mỗi IP một lần thử, mọi bucket đều dưới ngưỡng; chỉ lớp per-IP **không** ngăn tấn công này. Account limiter, bot mitigation và global KDF concurrency limit vẫn cần thiết.
4. Người dùng từ một văn phòng có 200 nhân viên cùng IP có thể bị ảnh hưởng bởi quota 10/60s; cần điều chỉnh dựa trên dữ liệu thật và rủi ro, không mở ngoại lệ IP vô hạn một cách thiếu kiểm soát.
5. Nếu Redis không hoạt động, chế độ dự phòng cần bảo vệ cả **login availability** và tài nguyên KDF; không tự biến rate limit thành một lời gọi có thể bỏ qua khi exception.

## 13. Sai lầm phổ biến và checklist triển khai

| Sai lầm | Tại sao sai? | Cách làm đúng |
| --- | --- | --- |
| Lấy IP từ X-Forwarded-For do client gửi. | Đối thủ có thể đổi key limiter tùy ý. | Tin chuỗi proxy/ingress đã xác minh, khóa đường bypass. |
| Dùng IP của load balancer làm key. | Mọi người dùng bị gom vào một bucket. | Lấy verified client IP qua trusted proxy. |
| Tạo bucket từ IPv6 chưa chuẩn hóa. | Một địa chỉ có thể có nhiều biểu diễn; IPv6 privacy address có thể xoay. | Chuẩn hóa và cân nhắc bucket theo prefix nếu phù hợp. |
| Mỗi instance tự đếm rồi coi là quota toàn cluster. | Lưu lượng phân tán qua các instance tăng quota thực tế. | Shared limiter hoặc thiết kế quota có giới hạn phân phối. |
| INCR và EXPIRE tách biệt không kiểm soát. | Crash giữa hai lệnh có thể để key không TTL. | Sử dụng script/transaction/primitive nguyên tử. |
| Chặn IP vĩnh viễn sau vài lần sai. | Gây DoS đối với người dùng sau NAT và false positive. | Giới hạn có thời hạn, adaptive controls và quy trình khôi phục. |
| Chỉ dùng IP limiter để chống credential stuffing. | Botnet dùng nhiều IP, mỗi IP ít request. | Kết hợp theo account/identifier và tín hiệu rủi ro. |
| Chỉ đếm password sai sau khi đã chạy KDF. | Không bảo vệ CPU/RAM trước flood. | Áp quota cho mọi attempt trước KDF, bổ sung failed-attempt counters khi cần. |
| Không giới hạn KDF concurrency. | Nhiều IP cùng gửi hợp lệ dưới quota vẫn có thể làm cạn RAM. | Semaphore/hàng đợi tối đa bên cạnh limiter. |
| Tăng ngưỡng cho đến khi không còn 429. | Có thể bỏ mất khả năng cản tấn công. | Đo tradeoff giữa false positive, latency và security objective. |
| Giảm Argon2id cost vì đã có per-IP limiter. | Không bảo vệ được dữ liệu hash khi DB bị lộ. | Giữ KDF mạnh và tài nguyên đủ, benchmark theo hạ tầng. |
| Không định nghĩa hành vi khi Redis down. | Có thể vô tình fail-open hoặc gây outage. | Thiết kế graceful degradation/fail-closed rõ, giám sát lỗi. |
| Log IP, password hoặc raw token tràn lan. | Tạo rủi ro riêng tư và lộ credential. | Log an toàn, key pseudonymized, retention và ACL. |

### Checklist cuối bài

1. **IP client** được xác định qua chuỗi reverse proxy đáng tin, không lấy trực tiếp từ forwarded header tự khai.
2. IPv4/IPv6 được **parse và chuẩn hóa**; có chính sách rõ về exact IP so với prefix.
3. Có lựa chọn thuật toán rate limiting và thông số **limit/window/burst** theo endpoint, đã đo trên lưu lượng thật.
4. Bộ đếm dùng chung **nguyên tử** giữa các instance hoặc có phân phối quota được thiết kế rõ.
5. Rate limit chạy **trước** Argon2id/scrypt/bcrypt/PBKDF2 verify; input lớn bị kiểm tra ngay tại edge.
6. Có **account-based limiter và risk signals** để chống tấn công từ nhiều IP; tránh lockout làm hại nạn nhân.
7. Có **global KDF concurrency limit**, hàng đợi có giới hạn và đo CPU/RAM/p95/p99.
8. Phản hồi bị giới hạn nhất quán (ví dụ HTTP 429/Retry-After), không lộ tài khoản có tồn tại.
9. Mật khẩu vẫn được lưu bằng **password hashing chuyên dụng với salt và cost**, không thay bằng SHA-256 đơn thuần.
10. Đã xác định chính sách khi Redis/proxy gặp lỗi; kiểm thử spoofing, NAT, IPv6, race, distributed traffic và failover.
11. Không đưa password, pepper, token hoặc dữ liệu riêng tư không cần thiết vào Redis key/log/metrics; có retention và phân quyền rõ.
12. Theo dõi ngưỡng theo thời gian và điều chỉnh có kiểm chứng; **không đồng nhất số 429 thấp với một hệ thống an toàn**.

**Ghi nhớ:** Rate limit theo IP là **một lớp bảo vệ trực tuyến** chống lưu lượng xác thực bất thường và DoS đối với password hasher. Nó chỉ đáng tin khi **địa chỉ IP được lấy từ proxy tin cậy**, bộ đếm nhất quán giữa các instance, và ngưỡng không làm hại người dùng chung IP. Để bảo vệ đầy đủ cần phối hợp account-based throttling, giới hạn số phép KDF đồng thời, MFA/đánh giá rủi ro và Argon2id/scrypt/bcrypt/PBKDF2 được cấu hình đúng. **Rate limit không ngăn được dò đoán mật khẩu ngoại tuyến từ bản sao database.**

**Tài liệu tham khảo:** [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html), [OWASP Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html), [RFC 6585 — HTTP 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585), [Redis Lua scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html). Khi triển khai cần đối chiếu tài liệu CDN/proxy, framework và Redis đúng phiên bản hạ tầng đang vận hành.
