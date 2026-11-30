# Giới hạn lần thử: thiết kế rate limiting an toàn cho đăng nhập

## 1. Vì sao phải giới hạn lần thử xác thực?

Giả sử dịch vụ lưu mật khẩu bằng **Argon2id** với salt ngẫu nhiên riêng và chi phí CPU/RAM được điều chỉnh đúng. Điều đó giúp làm chậm kẻ tấn công có bản sao database muốn **dò đoán ngoại tuyến**. Nhưng kẻ tấn công vẫn có thể gửi liên tục yêu cầu `POST /login` để thử mật khẩu, hoặc dùng cặp email–mật khẩu đã bị lộ ở nơi khác. Mỗi yêu cầu có thể buộc máy chủ chạy một phép kiểm tra password hash tốn tài nguyên.

**Rate limiting** là cơ chế đặt **ngân sách số lần thực hiện một hành động trong một khoảng thời gian hoặc theo tốc độ xác định**. Với đăng nhập, giới hạn lần thử nhằm giảm khả năng brute force, password spraying, credential stuffing, quấy rối tài khoản và cạn CPU/RAM do xác minh mật khẩu.

Bài **“Giới hạn lần thử”** thuộc chương **Rate limiting**, mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Mục tiêu là phối hợp:

1. **Password hashing** bằng Argon2id, scrypt, bcrypt hoặc PBKDF2 với salt và work factor phù hợp để chống thử mật khẩu ngoại tuyến.
2. **Giới hạn thử trực tuyến** theo nhiều chiều để ngăn bot gọi API không hạn chế.
3. **MFA, xác minh bổ sung, bảo vệ session và reset** khi có dấu hiệu rủi ro.
4. **Chống account enumeration và lockout DoS** để người dùng thật không bị chặn dễ dàng.
5. **Đo tải, vận hành hệ thống phân tán và kiểm thử hành vi** thay vì chọn một ngưỡng cố định tùy ý.

**Ý chính:** không thể chỉ đặt một câu lệnh “sai mật khẩu 5 lần thì khóa tài khoản” rồi coi đăng nhập đã an toàn. Một chính sách giới hạn tốt phải xét **tài khoản, nguồn, toàn hệ thống, cửa sổ thời gian, chi phí KDF và ảnh hưởng tới người dùng hợp lệ**.

## 2. Mô hình đe dọa: kẻ tấn công thử những gì?

| Hình thức | Hành vi đặc trưng | Vì sao phải giới hạn đa chiều? |
| --- | --- | --- |
| **Brute force một tài khoản** | Một định danh bị thử nhiều mật khẩu | Bộ đếm theo tài khoản hữu ích; IP có thể thay đổi liên tục |
| **Password spraying** | Một vài mật khẩu phổ biến được thử trên nhiều định danh | Mỗi tài khoản chỉ nhận ít lần sai nên ngưỡng theo tài khoản dễ bị né |
| **Credential stuffing** | Thử các cặp tài khoản/mật khẩu lấy từ vụ lộ khác | Có thể có lần thử đúng; chỉ đếm mật khẩu sai chưa đủ |
| **Distributed low-and-slow** | Nhiều nguồn, mỗi nguồn thử rất ít và cách nhau lâu | Giới hạn per-IP/cửa sổ ngắn không nhìn thấy tổng thể |
| **Account lockout DoS** | Kẻ xấu cố tình nhập sai để khóa tài khoản của nạn nhân | Khóa cứng vô thời hạn biến chính sách an toàn thành công cụ quấy rối |
| **KDF exhaustion** | Gửi rất nhiều yêu cầu xác minh mật khẩu | Argon2id/scrypt tiêu tốn RAM; bcrypt/PBKDF2 tiêu tốn CPU |
| **Thử mã MFA / recovery** | Thử OTP ngắn hoặc token phục hồi | OTP có entropy thấp hơn reset token mạnh; cần ngân sách thử riêng |
| **Tấn công từ IP dùng chung** | Lưu lượng bot trộn với người thật ở NAT/VPN/cơ quan | Chặn toàn bộ IP gây dương tính giả và mất khả năng truy cập |

Phân biệt hai môi trường:

```text
Offline:
  Kẻ tấn công lấy được password hash + salt + cost từ database.
  Họ tự thử ứng viên trên phần cứng riêng, không gọi API của dịch vụ.
  Bảo vệ chính: mật khẩu khó đoán + KDF mạnh + salt riêng + cost phù hợp.

Online:
  Kẻ tấn công gửi các request /login, /mfa/verify, /password-reset.
  Dịch vụ nhìn thấy và có thể giới hạn lưu lượng / lần thử.
  Bảo vệ chính: nhiều lớp rate limit + MFA + phát hiện lạm dụng.
```

**Rate limiting không làm một hash SHA-256 trực tiếp trở thành cách lưu mật khẩu an toàn.** Nếu database bị lộ, kẻ tấn công không cần tuân thủ giới hạn API. Ngược lại, password hash mạnh không ngăn bot làm nghẽn chính API đăng nhập.

## 3. “Một lần thử” cần được định nghĩa chính xác

Trước khi chọn ngưỡng, hãy quyết định một **attempt** là gì:

- **Request được nhận:** tính trước khi thực hiện password KDF, kể cả sai định danh, để bảo vệ tải.
- **Password verify thất bại:** dùng cho phát hiện brute force theo tài khoản hoặc nguồn.
- **Password verify thành công:** vẫn có thể là credential stuffing; chưa chắc MFA đã hoàn tất.
- **MFA verify thất bại:** có ngân sách riêng, thường chặt hơn vì mã ngắn.
- **Reset/recovery token thất bại:** cần giới hạn khác với đăng nhập bằng mật khẩu.
- **Đăng nhập hoàn tất:** chỉ khi tất cả bước xác thực cần thiết đã đạt yêu cầu.

Trong kiến trúc nhiều server, một request có thể retry qua gateway, một sự kiện bị gửi lặp hoặc nhiều kết quả đến không đúng thứ tự. **Bộ đếm dùng để chặn trước khi chạy KDF phải được cập nhật nguyên tử và kịp thời**, không chỉ được tính lại từ pipeline analytics xử lý chậm.

### 3.1. Đếm trước và đếm sau verify có vai trò khác nhau

| Bộ đếm | Cập nhật khi nào? | Mục đích |
| --- | --- | --- |
| **Admission counter** | Trước password KDF, khi xin ngân sách xử lý | Bảo vệ máy chủ và hạn chế tổng số phép thử |
| **Failure counter** | Sau khi verify sai | Phát hiện, cảnh báo, điều chỉnh chính sách |
| **MFA failure counter** | Khi một mã/challenge bị từ chối | Giới hạn thử một bí mật ngắn và chống replay |
| **Source/tenant/global counter** | Trước hoặc tại quyết định admission | Bắt hành vi spraying, bot và bảo vệ năng lực toàn hệ thống |

Không nên **chỉ** giới hạn theo kết quả “sai mật khẩu”. Bot có thể gửi request gây tải KDF trước khi hệ thống biết đúng hay sai; credential stuffing còn có thể chứa nhiều cặp thông tin đăng nhập hợp lệ.

## 4. Giới hạn theo khóa nào?

Một khóa rate limit xác định **những request nào chia sẻ ngân sách**. Chọn sai khóa dẫn tới bypass hoặc khóa nhầm người dùng.

| Chiều giới hạn | Ví dụ khóa | Ưu điểm | Cạm bẫy |
| --- | --- | --- | --- |
| **Định danh đăng nhập** | Định danh đã chuẩn hóa hoặc khóa HMAC của nó | Chặn nhiều IP cùng thử một tài khoản | Kẻ xấu có thể cố ý làm cạn ngân sách của nạn nhân |
| **Nguồn IP** | IP thật do proxy tin cậy cung cấp | Chặn bot tập trung | NAT/CGNAT/VPN; IP xoay hoặc IPv6 thay đổi |
| **Cụm mạng/ASN** | Prefix mạng hoặc nhãn nguồn được kiểm soát | Nhận diện chiến dịch đổi IP gần nhau | Có thể bao gồm nhiều người dùng vô tội |
| **Cặp định danh + nguồn** | `account_key + source_key` | Nhìn hành vi lặp của một nguồn trên một tài khoản | Không bắt một nguồn thử hàng nghìn tài khoản khác nhau |
| **Thiết bị / phiên sơ bộ** | Cookie thiết bị hoặc tín hiệu bot đã được kiểm tra | Giảm dương tính giả cho người dùng quen thuộc | Dễ giả mạo/xóa; fingerprint xâm lấn gây rủi ro riêng tư |
| **Tenant/tổ chức** | ID tenant nội bộ | Phát hiện tăng đột biến trên một tổ chức | Tenant lớn có giờ cao điểm hợp lệ |
| **Toàn dịch vụ** | `auth:global` và hạn mức KDF | Ngăn vượt năng lực xác minh của cụm | Phải đặt theo quy mô và bảo đảm không để một nguồn chiếm hết ngân sách |

### 4.1. Không tin IP do client tự khai

Nếu ứng dụng đứng sau reverse proxy/CDN, IP nguồn có thể được chuyển qua `X-Forwarded-For` hoặc header do hạ tầng cung cấp. **Không tin header do request bên ngoài tự gửi**. Chỉ lấy IP đã được xác định qua chuỗi proxy tin cậy, cấu hình đúng số hop và loại bỏ thông tin giả mạo ở biên.

Với IPv6, một thiết bị có thể sử dụng nhiều địa chỉ thay đổi theo thời gian; cân nhắc giới hạn theo prefix phù hợp với hạ tầng, nhưng không gộp quá rộng làm ảnh hưởng người dùng thật.

### 4.2. Định danh không tồn tại vẫn phải được xử lý nhất quán

Nếu chỉ tạo bộ đếm cho email **có tài khoản**, phản hồi hoặc thời gian từ chối có thể làm lộ email nào tồn tại. Tạo khóa hạn mức **cho mọi định danh đã chuẩn hóa**, kể cả không tồn tại, với chính sách nhất quán.

Khi không muốn lưu email rõ trong Redis/metrics, có thể dùng HMAC với **khóa riêng cho mục đích rate limiting**:

```python
import hashlib
import hmac


def identifier_key(normalized_identifier: str, limiter_secret: bytes) -> str:
    # normalized_identifier phải được tạo theo quy tắc định danh
    # giống nhau giữa request thực và request không có tài khoản.
    return hmac.new(
        limiter_secret,
        normalized_identifier.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
```

Khóa HMAC phải được quản lý như secret, **không lấy password salt hay pepper của KDF để tái sử dụng**. HMAC chỉ giảm việc ghi định danh dạng rõ trong key; nó **không biến toàn bộ log/IP thành dữ liệu ẩn danh**. Đồng thời, kẻ tấn công có thể gửi vô số định danh mới để gây tăng số key; cần thêm hạn mức theo nguồn/toàn hệ thống, TTL và giới hạn tài nguyên kho bộ đếm.

## 5. Các thuật toán rate limiting thường dùng

Không có thuật toán duy nhất tối ưu mọi hệ thống. Cần hiểu độ chính xác, hành vi ở ranh giới và chi phí lưu trạng thái.

### 5.1. Fixed window counter

Cho phép tối đa `L` yêu cầu trong cửa sổ dài `W` giây. Có thể dùng khóa `source:window_id` với `window_id = floor(timestamp / W)` hoặc cửa sổ bắt đầu từ request đầu tiên.

Ví dụ giới hạn **5 lần/phút**:

```text
12:00:55 - 12:00:59: 5 request được nhận
12:01:00 - 12:01:04: 5 request tiếp tục được nhận

=> Có thể có 10 request trong khoảng ~10 giây sát ranh giới phút.
```

Ưu điểm: dễ triển khai, chi phí nhỏ. Nhược điểm: **burst ở ranh giới cửa sổ**, không kiểm soát tốt phân phối các lần thử trong thời gian liên tục.

### 5.2. Sliding window

**Sliding log** giữ thời điểm từng lần thử trong cửa sổ cuối `W` giây, xóa sự kiện cũ rồi đếm. Chính xác hơn về “tối đa `L` trong bất kỳ `W` giây nào” nhưng tốn bộ nhớ và thao tác lưu trữ khi tải cao.

**Sliding window counter** dùng các bộ đếm cửa sổ kề và ước lượng theo tỷ lệ thời gian trôi qua; nhẹ hơn nhưng chỉ xấp xỉ. Khi xử lý tấn công quy mô lớn, phải cân đối độ chính xác với chi phí dữ liệu.

### 5.3. Token bucket

Một “xô” có tối đa `C` token, nạp lại `r` token/giây; mỗi request tiêu một token. Công thức khái niệm:

```text
available = min(C, previous_tokens + r * elapsed_seconds)

if available >= 1:
    available = available - 1
    allow
else:
    reject_or_delay
```

Token bucket phù hợp khi cần chấp nhận **burst hợp lệ ngắn** nhưng khống chế tốc độ dài hạn. `C` và `r` phải do policy quyết định; việc triển khai phân tán cần cập nhật token và thời điểm **nguyên tử**.

### 5.4. Leaky bucket, concurrency limiter và backoff

- **Leaky bucket / queue điều tiết:** làm đều lưu lượng, nhưng hàng đợi không được dài vô hạn, đặc biệt với KDF tốn RAM.
- **Semaphore/concurrency limiter:** giới hạn số phép hash đang chạy **cùng lúc**, không tương đương giới hạn số lần thử trong một khoảng thời gian.
- **Progressive backoff:** tăng thời gian giữa các lần thử khi phát hiện sai lặp; cần giới hạn thời gian và khả năng phục hồi để tránh lockout DoS.
- **Challenge/step-up:** yêu cầu bằng chứng bổ sung khi rủi ro tăng; không sử dụng challenge dễ bị bot vượt qua làm lớp duy nhất.

| Cơ chế | Giải quyết tốt | Điều chưa giải quyết |
| --- | --- | --- |
| Fixed/sliding window | Số lượt thử theo khoảng thời gian | Có thể chưa bảo vệ tốt số KDF chạy đồng thời |
| Token bucket | Tốc độ trung bình và burst có kiểm soát | Không tự phát hiện spraying phân tán |
| Concurrency limit | Bảo vệ CPU/RAM tức thời | Một bot vẫn có thể thử lâu dài với tốc độ dưới trần |
| Backoff/challenge | Làm chậm hoặc tăng ma sát khi đáng ngờ | Dễ làm phiền/ngăn người dùng thật nếu quá mạnh |
| MFA | Ngăn đăng nhập hoàn tất chỉ vì mật khẩu bị biết | Không làm máy chủ bớt tốn KDF nếu yêu cầu đầu vào vô hạn |

## 6. Đặt chính sách đa lớp thay vì một ngưỡng cứng

Ví dụ **chỉ để minh họa**, không phải giá trị mặc định áp dụng sản xuất:

| Phạm vi | Ngân sách minh họa | Phản ứng gợi ý |
| --- | --- | --- |
| Một định danh đã chuẩn hóa | 8 request password verify / 15 phút | Điều tiết ngắn, theo dõi; không khóa tài khoản vĩnh viễn |
| Một nguồn mạng | 40 request / phút | Giảm tốc hoặc challenge; xét NAT/gateway |
| Cặp tài khoản–nguồn | 5 request / 5 phút | Làm chậm lặp lại từ cùng nguồn |
| Một tenant | Điều chỉnh theo số người dùng và baseline | Cảnh báo chiến dịch spraying; bảo vệ giờ cao điểm |
| Cụm xác thực | Ngân sách QPS từ benchmark thực tế | Queue giới hạn, ngăn cạn tài nguyên |
| Một luồng MFA hoặc recovery | Chặt hơn, theo độ mạnh của mã và chính sách | Không cho brute force mã ngắn; one-time semantics |

**Các ngưỡng này không phải khuyến nghị “8 lần” phổ quát.** Cần căn cứ số lượt đăng nhập hợp lệ, loại tài khoản, yếu tố MFA, nhu cầu truy cập, chi phí hash, khả năng hỗ trợ và các quy tắc/chuẩn hiện hành.

### 6.1. Không khóa cứng vô thời hạn chỉ do request sai

Nếu kẻ tấn công biết email nạn nhân, họ có thể cố ý nhập sai liên tục để làm khóa tài khoản. Đó là **denial of service do chính cơ chế bảo vệ tạo ra**.

Các phương án giảm thiểu:

1. Giới hạn có thời hạn và tự phục hồi, thay vì cấm vĩnh viễn.
2. Đặt quota theo **nhiều chiều** (tài khoản, nguồn, nguồn+tài khoản, tổng tải), không buộc mọi người chung IP chịu cùng một khóa cứng.
3. Sau xác minh mật khẩu hợp lệ, có thể yêu cầu MFA/step-up thay vì tự động cấp quyền hoặc chặn vô hạn.
4. Cho người dùng hợp lệ quy trình **khôi phục quyền truy cập** mà không làm yếu xác thực.
5. Theo dõi mức độ khóa nhầm, nhất là học viên/nhân viên dùng chung mạng và trình quản lý mật khẩu.

**Đừng đặt lại mọi bộ đếm về 0 ngay khi có một mật khẩu đúng.** Kẻ tấn công có thể có một cặp credential hợp lệ và dùng thành công để che chuỗi thử rộng. Phân biệt “quota admission”, “số lần sai gần đây” và “rủi ro chiến dịch”; việc giảm rủi ro cần chính sách, không chỉ một nhánh `if success: reset_all()`.

## 7. Rate limiting nằm ở đâu trong luồng đăng nhập?

```mermaid
flowchart TD
    A["POST /login qua TLS"] --> B["Kiểm tra định dạng, kích thước request"]
    B --> C["Xác định nguồn từ trusted proxy; chuẩn hóa định danh"]
    C --> D["Kiểm tra quota nguồn, định danh và ngân sách tổng"]
    D --> E{"Được nhận?"}
    E -->|Không| F["Điều tiết/từ chối có kiểm soát; ghi sự kiện"]
    E -->|Có| G["Xin slot KDF concurrency có giới hạn"]
    G --> H{"Có tài nguyên?"}
    H -->|Không| F
    H -->|Có| I["Tra cứu account, verify hash lịch sử hoặc dummy có kiểm soát"]
    I --> J["Cập nhật kết quả/risk counters"]
    J --> K{"Mật khẩu đúng và tài khoản hợp lệ?"}
    K -->|Không| L["Phản hồi lỗi đăng nhập chung"]
    K -->|Có| M["MFA/step-up và trạng thái tài khoản"]
    M --> N["Rehash khi cần, cập nhật có điều kiện"]
    N --> O["Chỉ cấp phiên khi mọi bước xác thực hoàn tất"]
```

Luồng trên là **mô hình logic**, không phải mã có thể sao chép nguyên xi. Trong triển khai thật, slot KDF phải được **giải phóng cả khi verify lỗi hoặc timeout**, bằng khối `finally`/cơ chế tương đương. Công việc rehash cũng tiêu thụ CPU/RAM nên cần tính vào ngân sách tài nguyên. MFA có nhánh riêng, không nên được coi là hoàn tất chỉ vì password verify đúng.

### 7.1. Tránh lộ tài khoản qua status code và thời gian

Nếu dịch vụ trả `429` chỉ khi email **có tồn tại** nhưng trả `401` với email không tồn tại, người gọi có thể liệt kê tài khoản. Chính sách quota theo định danh phải áp dụng **nhất quán cho cả định danh tồn tại và không tồn tại**; phản hồi công khai không tiết lộ chi tiết account state.

Sử dụng `429 Too Many Requests` khi phù hợp với ý nghĩa throttling và có thể kèm `Retry-After` cho trường hợp không nhạy cảm; nhưng tránh header/body hé lộ số lần sai, số tài khoản liên quan, kiểu MFA hay trạng thái khóa. Có thể trả thông báo xác thực chung theo chính sách UI nếu điều đó không tạo kênh liệt kê rõ rệt.

### 7.2. Dummy verify và timing side channel

Nhánh “không có tài khoản” bỏ qua password KDF có thể nhanh hơn nhiều so với nhánh tài khoản tồn tại. Một **dummy hash hợp lệ** được chuẩn bị trước giúp giảm khác biệt đó bằng cách thực hiện verify tương tự, nhưng lại làm mỗi request nhắm định danh lạ **tốn tài nguyên KDF**.

Vì vậy cần đặt quota và giới hạn concurrency **trước** bước verify giả; đừng tạo hash dummy mới trong mỗi request. Dummy hash không bao giờ được coi là tài khoản thật và không thể cấp phiên dù mật khẩu ứng viên vô tình khớp.

## 8. Ví dụ triển khai: bộ đếm nguyên tử trong Redis

Một lỗi phổ biến của triển khai nhiều server:

```python
# PHẢN VÍ DỤ: GET rồi SET không nguyên tử.
count = redis.get(key) or 0
if count < limit:
    redis.set(key, int(count) + 1)
    allow_request()
```

Hai request đồng thời có thể cùng nhìn thấy `count = 7`, cùng ghi `8`, khiến bộ đếm thực tế chỉ tăng một lần. Nếu dùng dictionary trong tiến trình web, mỗi instance lại có bộ đếm khác nhau, bot có thể phân tán request qua nhiều instance.

### 8.1. Một script Lua minh họa quota đa chiều kiểu fixed-window

Ví dụ sau **kiểm tra và tiêu một đơn vị cho ba khóa cùng lúc**, dùng Redis Lua để giảm race trong một Redis instance. Bộ đếm TTL được bắt đầu ở lần request đầu tiên được nhận; đây là **cửa sổ cố định neo tại lần thử đầu**, không phải rolling window chính xác.

```lua
-- KEYS: account identifier key, network source key, global key
-- ARGV: limit_1, ttl_1_ms, limit_2, ttl_2_ms, limit_3, ttl_3_ms
-- Return {allowed (1/0), index_of_blocking_key, retry_after_ms}

for i = 1, #KEYS do
    local limit = tonumber(ARGV[2 * i - 1])
    local count = tonumber(redis.call("GET", KEYS[i]) or "0")
    if count >= limit then
        local ttl = redis.call("PTTL", KEYS[i])
        return {0, i, math.max(ttl, 0)}
    end
end

-- Chỉ cộng nếu TẤT CẢ các quota còn ngân sách.
for i = 1, #KEYS do
    local ttl_ms = tonumber(ARGV[2 * i])
    local count = redis.call("INCR", KEYS[i])
    if count == 1 then
        redis.call("PEXPIRE", KEYS[i], ttl_ms)
    end
end

return {1, 0, 0}
```

Tại bước kiểm tra quota, phải xác định các giới hạn và TTL **ở server**, không nhận `limit`/`ttl` tùy ý từ client. Chỉ sử dụng Redis được cấu hình và truy cập theo chính sách bảo mật.

Ví dụ code Python để gọi script:

```python
import hashlib
import hmac


def account_limit_label(identifier: str, secret: bytes) -> str:
    # Quy tắc normalize phải giống lúc đăng ký/đăng nhập,
    # không tự động lower/trim mật khẩu.
    normalized = identifier.strip().casefold()
    return hmac.new(
        secret,
        normalized.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def reserve_attempt_budget(
    redis_client,
    lua_script: str,
    login_identifier: str,
    source_label: str,
    secret: bytes,
) -> tuple[bool, int]:
    # source_label phải do trusted proxy xác định và chuẩn hóa,
    # KHÔNG lấy từ X-Forwarded-For client tự khai.
    account_key = "rl:auth:acct:" + account_limit_label(
        login_identifier, secret
    )
    network_key = "rl:auth:source:" + source_label
    global_key = "rl:auth:global"

    # Các ngưỡng hoàn toàn minh họa, cần đo/cập nhật khi vận hành.
    # Global key TTL ngắn giúp bảo vệ tốc độ request toàn cụm.
    result = redis_client.eval(
        lua_script,
        3,
        account_key,
        network_key,
        global_key,
        8, 15 * 60 * 1000,      # account: 8 lần / 15 phút
        40, 60 * 1000,          # source: 40 lần / 1 phút
        1200, 1000,             # global: 1200 lần / 1 giây
    )
    allowed, _blocked_index, retry_ms = map(int, result)
    return allowed == 1, retry_ms
```

**Giới hạn của ví dụ:**

- Đây là **mô hình giáo dục**: chưa có xác thực kết nối Redis, validation `source_label`, schema config, metrics, circuit breaker, handling timeout và chính sách cho lỗi Redis. Không dùng nguyên xi trong production.
- Phải đảm bảo mọi request đi qua **cùng cơ chế quota nhất quán**. Trong Redis Cluster, script nhiều khóa thường yêu cầu các khóa cùng hash slot; không thể tùy tiện chạy atomically trên những slot khác nhau. Khi triển khai cluster, cần thiết kế lại phân vùng khóa hoặc dùng một dịch vụ quyết định rate limit có tính nguyên tử phù hợp.
- Script cập nhật **tất cả hoặc không cập nhật khóa nào** khi quota bị chặn. Điều này tránh trừ quota không nhất quán giữa các chiều, nhưng request bị từ chối vẫn cần được giám sát ở gateway để phát hiện bot và hạn chế spam.
- Key theo định danh lạ có thể bị tạo rất nhiều; cần **trần số key, TTL, giới hạn nguồn và kiểm soát cardinality**. Không coi Redis là kho vô hạn.
- Cơ chế fixed-window neo theo lần thử đầu có thể chấp nhận burst gần thời điểm hết TTL. Nếu cần đảm bảo chặt một giới hạn trong **mọi** cửa sổ trượt, dùng thuật toán sliding window phù hợp.
- Quota theo tài khoản có thể bị kẻ xấu cố tình tiêu hết để cản trở chủ tài khoản. Dùng chính sách phản ứng tương xứng, giới hạn theo nguồn và cơ chế khôi phục/challenge; không khóa vĩnh viễn.

### 8.2. Vì sao không chỉ giới hạn trong memory của mỗi ứng dụng?

Nếu có bốn instance cùng xử lý đăng nhập và mỗi instance cho 8 lần thử, một kẻ tấn công có thể đạt **tối đa gần 32 lần** trong cùng khoảng thời gian nếu các bộ đếm độc lập và phân phối request phù hợp. Khi autoscale, số lần thử được phép lại thay đổi.

State dùng để **ra quyết định bắt buộc** cần được chia sẻ/đồng bộ qua các instance và có tính nhất quán thích hợp. Pipeline log bất đồng bộ hữu ích cho phát hiện chiến dịch, nhưng **không thể là cơ chế duy nhất** quyết định xem một yêu cầu có được chạy KDF ở thời điểm hiện tại hay không.

## 9. Giới hạn số phép password KDF đang chạy

Rate limit theo giây/phút và concurrency limit giải quyết hai bài toán khác nhau. Một cụm có thể chỉ nhận 200 request/giây nhưng nếu mỗi lần Argon2id tốn nhiều RAM, số tác vụ đồng thời vẫn gây cạn tài nguyên trong đợt spike.

### 9.1. Ước lượng bộ nhớ theo cấu hình

Giả sử cấu hình Argon2id có `m = 64 MiB` mỗi lần hash, và backend cho phép **32 phép hash chạy đồng thời** trên một instance. Riêng bộ nhớ làm việc cơ sở của các tác vụ hash đã có thể xấp xỉ:

```text
32 × 64 MiB = 2048 MiB ≈ 2 GiB
```

Đây là **ước lượng sơ bộ**, chưa bao gồm web server, allocator, runtime, cache, hệ điều hành, các bản sao dữ liệu hoặc overhead thư viện. Ngoài RAM, còn phải đo CPU và độ trễ p95/p99 khi có tải hỗn hợp.

### 9.2. Cần tính cả hash mới và rehash

| Hoạt động | Khi nào có thể tiêu KDF? | Điều phối tài nguyên |
| --- | --- | --- |
| Đăng ký | Khi tạo password hash mới | Admission + quota tạo tài khoản + semaphore KDF |
| Đăng nhập sai | Khi verify password hash | Rate limit trước verify và giới hạn concurrency |
| Đăng nhập đúng có hash cũ | Verify **và** rehash với cost mới | Ngân sách cho tác vụ hash thứ hai; cập nhật có điều kiện |
| Đổi mật khẩu | Verify cũ (nếu cần) + tạo hash mới | Quota thao tác nhạy cảm và kiểm soát KDF |
| Reset mật khẩu | Kiểm tra reset token + tạo password hash mới | Token một lần, hạn dùng, quota và ngân sách KDF |
| Tài khoản không tồn tại | Có thể chạy dummy verify | Giới hạn sớm để dummy verify không tạo DoS |

**Không tự hạ iterations/cost khi thấy bot.** Nếu hệ thống đã chọn Argon2id/scrypt/bcrypt/PBKDF2 vì mục tiêu chống dò đoán ngoại tuyến, việc hạ cost trong lúc quá tải có thể tạo ra hash yếu mới. Hãy giới hạn admission, queue/concurrency và tăng năng lực được kiểm soát.

### 9.3. Nếu backend quota gặp lỗi thì sao?

Khi Redis hoặc dịch vụ điều tiết không hoạt động, không có một lựa chọn **fail-open** hoặc **fail-closed** đúng cho mọi luồng:

- **Fail-open vô điều kiện** có thể cho phép bot thử không hạn chế và làm cạn password KDF.
- **Fail-closed toàn bộ** khiến tất cả người dùng không thể đăng nhập, dễ làm gián đoạn nghiêm trọng.

Thiết kế cần có **chính sách suy giảm an toàn** được thử trước: hạn mức tại edge, quota nguồn/tổng dạng dự phòng, giới hạn concurrency KDF cứng, circuit breaker, cảnh báo vận hành và thời gian khôi phục. Với hành động đặc biệt nhạy cảm như reset MFA, có thể cần nghiêng về từ chối có kiểm soát khi không thể xác thực/đếm an toàn.

## 10. Những điểm thường bị bỏ qua ở các endpoint liên quan

Giới hạn `POST /login` là cần thiết, nhưng chưa đủ cho toàn bộ vòng đời tài khoản.

### 10.1. MFA và mã có entropy thấp

Một mã OTP sáu chữ số chỉ có một triệu khả năng lý tưởng. Nó phải đi kèm giới hạn thử chặt, thời hạn ngắn, phạm vi challenge và kiểm soát replay. Không dùng cùng quota rộng của password login rồi cho kẻ tấn công thử mã OTP liên tục.

Theo dõi các lần thử **trên đúng challenge/tài khoản**, không chỉ theo IP. Một thành công MFA cần được xử lý theo chính sách dùng một lần/cửa sổ để không cho mã bị sử dụng lại không phù hợp.

### 10.2. Password reset và account recovery

- `POST /password-reset/request`: giới hạn tần suất **phát hành token và gửi email**, tránh spam/khóa tài khoản bằng các yêu cầu không phải chủ tài khoản.
- `POST /password-reset/complete`: token CSPRNG nên có entropy cao, hạn dùng, mục đích riêng và **dùng một lần nguyên tử**; vẫn phải giới hạn lần thử và tải.
- Mã recovery MFA: giới hạn chặt, ràng buộc tài khoản, một lần sử dụng; tránh cho đường recovery trở thành đường bỏ qua MFA.
- Đổi email, thay thiết bị MFA, đăng ký authenticator mới: yêu cầu xác thực lại/step-up theo rủi ro; không coi việc đã qua rate limit là đủ thẩm quyền.

### 10.3. Login qua SSO/IdP và API

Nếu một số tài khoản xác thực ở IdP bên ngoài, không tạo “đường tắt mật khẩu nội bộ” không chịu hạn mức. Định nghĩa rõ phần việc của ứng dụng và phần việc của IdP (throttling, lockout, MFA, session).

Các API machine-to-machine hoặc service account có profile lưu lượng khác đăng nhập người dùng; không tự áp nguyên ngưỡng cho mọi loại credential. Dù vậy, chúng cũng cần admission control và bảo vệ tài nguyên phù hợp.

## 11. Quan sát, cảnh báo và quyền riêng tư

Một bộ điều tiết tốt cần cho đội vận hành biết **vì sao request bị từ chối**, nhưng không làm lộ chính sách chi tiết cho kẻ tấn công.

### 11.1. Các sự kiện và chỉ số nên có

```text
auth_attempt_received
auth_rate_limit_allowed
auth_rate_limit_denied
auth_password_verify_failed
auth_password_verify_succeeded
auth_mfa_challenge_failed
auth_login_completed
auth_kdf_capacity_rejected
auth_recovery_request_throttled
```

| Chỉ số | Cách sử dụng |
| --- | --- |
| Số request bị điều tiết theo rule ID | Phát hiện đột biến bot và xem mức tác động |
| Số tài khoản/nguồn phân biệt bị tác động | Phân biệt brute force một tài khoản và spraying nhiều tài khoản |
| Tỷ lệ đăng nhập hoàn tất sau challenge | Ước lượng ma sát đối với người dùng hợp lệ |
| p50/p95/p99 của password verify | Theo dõi CPU/RAM và queue KDF |
| Lượng KDF đồng thời, hàng đợi và lỗi quá tải | Đảm bảo rate limit thực sự bảo vệ tài nguyên |
| Tỷ lệ false positive, ticket hỗ trợ, retry thành công | Phát hiện ngưỡng quá chặt |
| Lỗi backend rate limit và chế độ suy giảm | Xác nhận các biện pháp dự phòng hoạt động |

Không ghi **mật khẩu ứng viên, OTP, reset token, pepper, password hash hay session cookie** vào log. IP và identifier có thể là dữ liệu cá nhân; dùng khóa định danh tối thiểu, phân quyền, TTL/retention, kiểm soát truy cập và chính sách lưu/xóa.

### 11.2. Shadow rollout và hiệu chỉnh

Đừng áp ngưỡng mới cho toàn bộ người dùng ngay mà chưa biết baseline. Có thể:

1. **Shadow mode**: đếm và mô phỏng quyết định nhưng chưa chặn, để hiểu lưu lượng thực.
2. So ngưỡng theo giờ, khu vực, tenant, loại tài khoản và tình huống NAT.
3. Bật điều tiết mềm hoặc step-up trên một nhóm nhỏ, theo dõi lỗi và trải nghiệm.
4. Mở rộng nếu hệ thống ổn định, có cách rollback cấu hình khi tăng false positive.
5. Rà soát định kỳ khi lượng người dùng, phần cứng và mô hình tấn công thay đổi.

Không dùng riêng số “blocked requests” làm thước đo thành công: một hệ thống chặn nhiều người thật có thể có chỉ số này rất cao nhưng vẫn là thiết kế tệ.

## 12. Bộ kiểm thử cho giới hạn lần thử

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| RL-01 | Một tài khoản gửi request dưới ngưỡng | Được xét admission; mật khẩu vẫn phải verify đúng mới đi tiếp |
| RL-02 | Một tài khoản vượt ngưỡng trong cửa sổ | Bị điều tiết theo chính sách; không khóa vĩnh viễn |
| RL-03 | Cùng định danh bị thử từ nhiều IP | Quota định danh vẫn có hiệu lực |
| RL-04 | Một IP thử nhiều tài khoản khác nhau | Quota nguồn nhận diện chiến dịch; không chỉ tính per-account |
| RL-05 | Người dùng ở mạng cơ quan/NAT chung IP | Không chặn toàn bộ người dùng hợp lệ chỉ do ngưỡng thô |
| RL-06 | Định danh chưa tồn tại bị gửi lặp lại | Áp chính sách tương tự, không lộ account tồn tại qua lỗi/timing dễ thấy |
| RL-07 | IP giả mạo trong `X-Forwarded-For` | Không được tin header client, không bypass quota |
| RL-08 | Bot thay đổi IPv6/IP liên tục | Quota account/global và phân nhóm nguồn vẫn hữu ích |
| RL-09 | Nhiều request đồng thời khi còn đúng một slot quota | Tối đa một request lấy được slot nếu cần tính nguyên tử |
| RL-10 | Server có nhiều instance/autoscale | Quota không nhân lên theo số instance |
| RL-11 | Request ở sát ranh giới fixed window | Hành vi burst được hiểu và chấp nhận hoặc đã chọn thuật toán khác |
| RL-12 | KDF concurrency đã đầy | Reject/queue có giới hạn, không chạy hash không kiểm soát |
| RL-13 | Backend limiter mất kết nối | Chế độ suy giảm an toàn hoạt động và có cảnh báo |
| RL-14 | Đăng nhập đúng sau nhiều request sai | Không tự reset toàn bộ tín hiệu rủi ro; vẫn có MFA/step-up nếu cần |
| RL-15 | Hash legacy cần rehash sau login | Verify lịch sử và tính ngân sách KDF cho rehash, update có điều kiện |
| RL-16 | Nhiều lần thử OTP cùng challenge | Chặn đúng ngân sách MFA, không cho thử vô hạn |
| RL-17 | Gửi yêu cầu reset mật khẩu hàng loạt | Giới hạn email/issuance, phản hồi không liệt kê tài khoản |
| RL-18 | Bot tạo nhiều username lạ | Cardinality bộ đếm có trần/TTL; nguồn/global quota không bị né |
| RL-19 | Retry do gateway hoặc event trùng | Không gây đếm sai ngoài chính sách idempotency được chọn |
| RL-20 | Người dùng hợp lệ bị điều tiết nhầm | Có đường khôi phục/challenge phù hợp và theo dõi false positive |

### 12.1. Thử nghiệm logic fixed-window nguyên tử

Với ví dụ Redis Lua, nên kiểm tra các tính chất:

```text
Giả định:
  account limit = 3 trong một cửa sổ,
  source/global limit đủ rộng.

Request 1 -> allow, account count = 1
Request 2 -> allow, account count = 2
Request 3 -> allow, account count = 3
Request 4 -> deny, account count vẫn = 3

Khi TTL hết:
  Request mới -> allow, account count = 1

Khi 20 request đến đồng thời lúc count = 2:
  Chỉ tối đa một request được nhận theo quota account,
  các request còn lại bị từ chối.
```

Đây là kiểm thử cho **đúng ngân sách** của ví dụ, không chứng minh hệ thống chống mọi bot. Cần thêm kiểm thử Redis Cluster, thay đổi giờ máy chủ, TTL, mất kết nối, key cardinality, lỗi nguồn proxy và tải đồng thời của KDF.

## 13. Case study: giới hạn “5 lần sai là khóa tài khoản” bị lợi dụng

Một nền tảng học tập đặt quy tắc: mỗi tài khoản sai mật khẩu 5 lần sẽ bị khóa **24 giờ**. Hệ thống không giới hạn theo nguồn và chỉ có một bộ đếm in-memory trên mỗi web instance. Sau khi triển khai, có ba sự cố:

1. Kẻ tấn công biết địa chỉ email giáo viên, cố tình nhập sai năm lần khiến họ không thể truy cập bài giảng.
2. Bot thử một mật khẩu phổ biến trên 500 tài khoản, mỗi tài khoản chỉ một lần, nên không chạm ngưỡng khóa.
3. Khi hệ thống chạy thêm web instance, bot được thử nhiều lần hơn vì mỗi instance có bộ đếm riêng; đồng thời các yêu cầu Argon2id làm cạn RAM giờ cao điểm.

### Phân tích

| Vấn đề | Nguyên nhân | Hướng sửa |
| --- | --- | --- |
| Giáo viên bị khóa 24 giờ | Khóa cứng theo tài khoản có thể bị kích hoạt bởi người ngoài | Điều tiết có thời hạn ngắn, rủi ro đa chiều, step-up/đường khôi phục |
| Spraying trên 500 tài khoản | Chỉ có ngưỡng per-account | Bổ sung quota nguồn, đa định danh, tenant/global và cửa sổ dài |
| Bypass khi autoscale | State rate limit nằm cục bộ từng instance | Bộ đếm phân tán nguyên tử, nhất quán giữa các instance |
| Cạn RAM Argon2id | Không có admission/concurrency budget cho KDF | Semaphore/queue giới hạn, đo RAM và p95/p99 |
| Nguy cơ lộ tài khoản | Chỉ khóa hoặc trả mã khác nhau cho account tồn tại | Quota theo định danh chuẩn hóa cho cả account thật và lạ, lỗi công khai chung |

### Bài tập thiết kế

Hãy đề xuất một phương án mới, trả lời:

1. Giới hạn nào cần áp dụng **trước** khi chạy Argon2id?
2. Làm sao theo dõi một nguồn thử nhiều tài khoản mà không lưu email rõ không cần thiết?
3. Đổi từ fixed window sang token bucket giúp giải quyết kiểu burst nào?
4. Tại sao phải có cả quota theo thời gian và giới hạn số KDF đồng thời?
5. Phản ứng nào giúp giáo viên thật vẫn có thể khôi phục đăng nhập an toàn khi bị bot cố tình làm cạn quota?
6. Nếu Redis bị lỗi, có nên luôn cho tất cả request qua hay từ chối tuyệt đối? Những lớp bảo vệ dự phòng nào phải được thiết kế?
7. Nếu database bị lộ, tại sao mọi cải tiến rate limit vẫn không thay thế việc nâng cost Argon2id và chính sách mật khẩu tốt?

## 14. Checklist triển khai và câu hỏi tự kiểm tra

- [ ] Phân biệt online guessing và offline cracking; không dùng rate limit thay password KDF.
- [ ] Có giới hạn theo định danh, nguồn mạng, cặp định danh–nguồn, tenant và ngân sách toàn hệ thống khi phù hợp.
- [ ] Bộ đếm admission được kiểm tra/cập nhật **nguyên tử**, hoạt động nhất quán giữa nhiều instance.
- [ ] Không dùng IP client tự khai từ header không đáng tin; hiểu NAT và IPv6.
- [ ] Chọn fixed/sliding window hoặc token bucket theo nhu cầu burst, độ chính xác và chi phí.
- [ ] Có hạn mức số KDF đồng thời và queue hữu hạn, bao gồm verify giả và rehash.
- [ ] Không khóa cứng vô thời hạn chỉ do nhiều lần sai từ người chưa xác minh.
- [ ] Không làm lộ tài khoản tồn tại hay trạng thái MFA qua mã lỗi, nội dung hoặc timing rõ rệt.
- [ ] Quota MFA/recovery/reset được thiết kế riêng theo entropy và nguy cơ replay.
- [ ] Có cơ chế giới hạn số khóa/counter cho định danh lạ, tránh tấn công cardinality.
- [ ] Có chính sách khi limiter backend lỗi, giám sát và khả năng phục hồi.
- [ ] Log không chứa mật khẩu, OTP, hash, pepper, token hay session cookie; dữ liệu định danh có retention và phân quyền.
- [ ] Đo false positive, p95/p99, CPU/RAM, tỉ lệ hoàn thành đăng nhập và ảnh hưởng người dùng thật.
- [ ] Rehash hash lịch sử sau verify hợp lệ bằng salt và cost mới; không giảm cost để xử lý bot.

### Câu hỏi tự kiểm tra

1. Vì sao Argon2id mạnh không làm bot tự ngừng gọi `POST /login`?
2. Giới hạn theo tài khoản khác giới hạn theo IP và toàn hệ thống như thế nào?
3. Password spraying có thể né ngưỡng “sai 5 lần trên một tài khoản” ra sao?
4. Khóa tài khoản 24 giờ khi có 5 lần sai có thể bị lợi dụng như một dạng DoS thế nào?
5. Fixed window có hiện tượng burst ở ranh giới; sliding window/token bucket khắc phục khác nhau ra sao?
6. Vì sao `GET` rồi `SET` bộ đếm ở Redis có thể sai khi có request đồng thời?
7. Vì sao không thể dùng bộ đếm trong RAM mỗi server khi hệ thống có autoscale?
8. Tại sao hạn mức request/giây không đủ bảo vệ RAM nếu mỗi phép Argon2id dùng nhiều bộ nhớ?
9. Tại sao cần áp quota cả định danh **không tồn tại** để hạn chế account enumeration?
10. Những điểm nào phải chú ý khi IP được truyền qua reverse proxy và `X-Forwarded-For`?
11. Vì sao không dùng ngưỡng password login giống hệt cho mã TOTP 6 chữ số?
12. Rate limiting nên phối hợp như thế nào với MFA, kiểm soát phiên và khôi phục mật khẩu?

**Điểm cần nhớ:** **giới hạn lần thử** là cơ chế bảo vệ **trực tuyến** quan trọng cho đăng nhập, MFA và khôi phục tài khoản. Thiết kế đúng phải có **quota đa chiều, thuật toán phù hợp, bộ đếm nguyên tử trên hệ thống phân tán, giới hạn CPU/RAM KDF và phản ứng tránh khóa nhầm**. Nó phải phối hợp với MFA, giám sát, session và password hashing mạnh có **salt riêng và work factor được kiểm định**, vì rate limit không chặn dò đoán **ngoại tuyến** trên bản sao database.

### Tài liệu tham khảo

- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — phòng chống brute force, account lockout, phản hồi chung và xác thực nhiều lớp.
- OWASP, [Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html) — phát hiện credential stuffing, password spraying và các biện pháp chống tự động hóa.
- OWASP, [Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html) — kiểm soát tài nguyên và phòng thủ quá tải.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salt, work factor, Argon2id, scrypt, bcrypt và PBKDF2.
- MITRE, [CWE-307 — Improper Restriction of Excessive Authentication Attempts](https://cwe.mitre.org/data/definitions/307.html) — rủi ro thiếu giới hạn lần thử xác thực.
- IETF, [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html) — ý nghĩa `429 Too Many Requests`.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — yêu cầu và hướng dẫn xác thực, hạn chế thử và bảo vệ authenticator (cần đối chiếu phiên bản đang áp dụng).
