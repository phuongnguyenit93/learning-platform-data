# Đồng bộ giới hạn phân tán trong hệ thống xác thực mật khẩu

## 1. Vấn đề: một tài khoản, nhiều máy chủ, một giới hạn bảo vệ

**Đồng bộ giới hạn phân tán** (*distributed limit synchronization*) là cách nhiều thành phần của hệ thống cùng áp dụng **một chính sách giới hạn** đối với một chủ thể hoặc tài nguyên, ngay cả khi yêu cầu được xử lý bởi nhiều process, máy chủ, vùng địa lý hay instance được tự động mở rộng.

Trong hệ thống xác thực, đây không chỉ là giới hạn số HTTP request. Một tài khoản có thể bị thử mật khẩu ở nhiều replica; mỗi lần thử có thể chạy **Argon2id, bcrypt, scrypt hoặc PBKDF2** tốn CPU/RAM. Sau khi mật khẩu khớp, một mã TOTP ngắn có thể bị thử đồng thời ở nhiều node. Recovery code chỉ được dùng một lần, nhưng hai request ở hai vùng có thể đến gần như cùng lúc. Nếu mỗi node tự đếm hoặc quyết định độc lập, các giới hạn có thể bị **nhân lên theo số node**.

Ví dụ: tổ chức muốn cho tối đa **5 lần thử mật khẩu** trong một khoảng thời gian theo một chính sách minh họa. Nếu có 12 ứng dụng và mỗi ứng dụng giữ bộ đếm riêng với giới hạn 5, đối thủ có thể phân phối yêu cầu để thử **nhiều hơn đáng kể 5 lần**. Mỗi máy đều báo “đang trong giới hạn”, trong khi tài khoản không được bảo vệ theo ý định ban đầu.

Bài **“Đồng bộ giới hạn phân tán”** thuộc chương **Hệ thống phân tán** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module tập trung vào lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; dùng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Bài này nối lớp **chi phí KDF** với **giới hạn thử trực tuyến**, MFA, recovery, tính nhất quán và vận hành nhiều replica.

### Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt **rate limit**, **quota**, **lockout**, **KDF concurrency limit**, **one-time use** và **chống replay**.
- Giải thích vì sao bộ đếm trong RAM từng node không tạo ra giới hạn toàn hệ thống.
- Chọn phạm vi khóa theo tài khoản, nguồn, yếu tố xác thực, challenge và chính sách, không làm lộ định danh nhạy cảm.
- Triển khai ví dụ giới hạn nguyên tử bằng Redis Lua, hiểu TTL, cửa sổ đếm và rủi ro failover.
- Đánh giá tính nhất quán của Redis, cơ sở dữ liệu giao dịch, gateway và triển khai đa vùng.
- Thiết kế hành vi khi limiter không khả dụng, chống DoS bằng khóa tài khoản và chống bypass MFA.
- Xây dựng ma trận kiểm thử đồng thời, lỗi mạng, khởi động lại, failover, cấu hình drift và rollback.

## 2. Những giới hạn nào cần đồng bộ?

| Loại giới hạn/trạng thái | Khóa hoặc phạm vi mẫu | Đối tượng được bảo vệ | Nguy cơ nếu mỗi node tự xử lý |
| --- | --- | --- | --- |
| **Thử mật khẩu** | Account hoặc định danh đăng nhập được chuẩn hóa; kết hợp nguồn. | Chống online guessing và credential stuffing. | Đối thủ chia request qua nhiều replica để vượt tổng số lần thử. |
| **Thử MFA** | Account + authenticator/flow, có chính sách riêng cho TOTP/SMS/push. | Ngăn đoán mã ngắn, spam push và MFA fatigue. | Mỗi node chấp nhận một số lượt riêng; mã bị thử nhiều hơn dự kiến. |
| **Gửi OTP/challenge** | Account, số điện thoại hoặc yếu tố đã đăng ký, nguồn. | Chống spam, chi phí SMS và lạm dụng gửi thông báo. | Nhiều node cùng gửi OTP/push dù từng node không vượt hạn. |
| **Pending login** | Account + pending flow. | Giới hạn số flow còn sống và TTL. | Một tài khoản có vô số challenge chờ ở các node. |
| **Recovery/reset** | Account + mục đích + token/challenge. | Chống brute force và tái sử dụng bằng chứng khôi phục. | Hai request có thể cùng tiêu thụ token một lần. |
| **TOTP time-step đã dùng** | Authenticator + time-step được chấp nhận. | Chống replay mã đã hợp lệ. | Cùng mã có thể hoàn tất hai phiên ở hai node. |
| **Rehash/migration** | Account/credential record; tài nguyên toàn hệ thống. | Tránh CAS conflict và rehash dồn tải. | Nhiều node tính lại hash, giành quyền ghi, tăng CPU/RAM. |
| **KDF đang chạy** | Instance, pool hoặc cả fleet. | Ngăn CPU/RAM bị bão hòa bởi Argon2id/scrypt. | Autoscaling làm tổng số job lớn hơn ngân sách. |
| **Khóa tài khoản tạm** | Account + lý do + thời điểm hết hiệu lực. | Giảm tấn công sau nhiều lần sai. | Node này khóa, node khác vẫn cho thử hoặc mở khóa sai. |

**Phân biệt hai loại yêu cầu:** “tối đa N lần trong T giây” là **rate policy**; “một mã reset chỉ được tiêu thụ một lần” là **bất biến chính xác của trạng thái xác thực**. Hai yêu cầu không nhất thiết dùng cùng kho lưu trữ hoặc cùng mức nhất quán.

### Ví dụ số học

Giả sử có **8 replica**, mỗi replica cho phép 10 lượt thử trong 60 giây bằng bộ đếm process-local. Nếu phân phối đủ đều, hệ thống có thể xử lý gần **80 lượt** trước khi các bộ đếm riêng chạm ngưỡng. Con số này chỉ minh họa hậu quả của thiết kế, không phải khuyến nghị dùng ngưỡng 10.

Thêm một reverse proxy hoặc autoscaler không tự tạo limiter chung. Ngay cả khi lưu bộ đếm trong Redis, **định danh khóa, thao tác nguyên tử, TTL, replication và chính sách khi store lỗi** vẫn quyết định tính đúng đắn.

## 3. Mô hình đe dọa: attacker không tuân thủ ranh giới replica

Một đối thủ có thể:

1. Gửi thử mật khẩu từ nhiều IP/ASN, botnet, IPv6 address hoặc các phiên trình duyệt khác nhau.
2. Phân phối request qua nhiều API gateway, worker, availability zone và region.
3. Chờ đúng thời điểm bộ đếm hết TTL để thử tiếp; khai thác **burst ở ranh giới cửa sổ**.
4. Gửi cùng OTP/recovery code hai lần gần như đồng thời để khai thác race condition.
5. Cố làm Redis/limiter chậm hoặc không khả dụng để xem ứng dụng **fail-open** hay không.
6. Luân phiên viết tên tài khoản bằng chữ hoa/thường, Unicode hoặc alias email để tạo nhiều khóa đếm khác nhau.
7. Chủ động gửi request sai vào tài khoản nạn nhân nhằm gây **denial of service bằng lockout**.
8. Buộc ứng dụng làm KDF đắt tiền trước khi kiểm tra giới hạn để gây cạn CPU/RAM.

**Threat model không chỉ có bot đoán mật khẩu:** người dùng hợp lệ có thể ở sau NAT chung của công ty, proxy di động hoặc mạng công cộng. Một limiter chỉ dựa IP có thể gây tổn hại cho nhiều người vô tội; một limiter chỉ dựa account lại dễ bị kẻ tấn công khóa tài khoản đích.

## 4. Ba lớp giới hạn cần kết hợp

```mermaid
flowchart TD
    A["Request đăng nhập qua TLS"] --> B["Edge: body size, anti-bot và source budget"]
    B --> C["Shared limiter: account, source, flow"]
    C --> D{"Được phép tiếp tục?"}
    D -- "Không" --> E["Throttled/retry sau theo chính sách"]
    D -- "Có" --> F["Instance KDF semaphore và hàng đợi giới hạn"]
    F --> G{"Còn ngân sách KDF?"}
    G -- "Không" --> H["Từ chối/quay lại sau; không chạy KDF"]
    G -- "Có" --> I["Verify hash bằng salt/cost đã lưu"]
    I --> J{"Password khớp?"}
    J -- "Không" --> K["Ghi kết quả an toàn, không cấp quyền"]
    J -- "Có" --> L["Pending MFA + limiter/anti-replay"]
    L --> M["Đủ yếu tố, trạng thái account còn hợp lệ"]
    M --> N["Cấp session đầy đủ"]
```

**Lớp 1 — Edge/source admission:** kiểm tra kích thước request, hành vi bot, giới hạn theo nguồn và chống volumetric DoS trước khi request chiếm nhiều tài nguyên.

**Lớp 2 — Shared authentication budgets:** áp dụng chính sách nhất quán theo tài khoản/định danh, yếu tố MFA, recovery flow và sự kiện có giới hạn qua các replica.

**Lớp 3 — KDF resource admission:** giới hạn số phép Argon2id/scrypt/bcrypt/PBKDF2 đang chạy và hàng đợi theo instance/fleet. Đây là rào cản **khả dụng** riêng, không thay thế bộ đếm account.

Một dịch vụ cần cả ba. **Rate limit chỉ theo account** không ngăn một cuộc tấn công vào hàng triệu username khác nhau làm tiêu tốn CPU; **CPU semaphore** không giới hạn số mật khẩu đối thủ có thể thử trong thời gian dài.

## 5. Khóa đếm phải phản ánh một chủ thể, không phản ánh một chuỗi tùy ý

Một thiết kế giới hạn phân tán chỉ đúng nếu mọi replica cùng tạo ra **cùng khóa** cho cùng đối tượng cần bảo vệ.

| Scope | Khóa logic ví dụ | Lưu ý |
| --- | --- | --- |
| Theo tài khoản đã xác định | `account-id + password-attempt` | Không dùng email hiện tại nếu email có thể đổi/alias khi account đã biết. |
| Theo tên đăng nhập chưa xác định | `canonical-login-identifier` | Phải thống nhất rule chuẩn hóa và chống account enumeration. |
| Theo nguồn | `canonical-ip/network-scope` | IP có thể là proxy/NAT/shared address; kiểm tra header tin cậy. |
| Theo account + nguồn | `account-id + source-bucket` | Giảm tác hại khóa toàn account, nhưng không được thay thế giới hạn tổng account. |
| Theo MFA authenticator | `account-id + factor-id + mfa-attempt` | Không để client chọn factor ID hoặc tự đổi để reset limit. |
| Theo pending challenge | `pending-id + attempts` | Token ngẫu nhiên, có TTL; gắn account và chỉ đúng phương thức được phép. |
| Theo recovery token | `account-id + recovery-purpose + token-id` | Tách với login/MFA, tiêu thụ một lần bằng thao tác nguyên tử. |
| Theo KDF workload | `worker-pool + profile-id` | Giới hạn tài nguyên, không lấy account làm đơn vị concurrency tổng. |

### Chuẩn hóa định danh và bảo vệ riêng tư

- Sau lookup account thành công, ưu tiên **ID tài khoản nội bộ ổn định**, không để alias email tạo nhiều ngân sách thử độc lập.
- Trước khi biết account có tồn tại, dùng cùng quy tắc chuẩn hóa định danh đăng nhập mà **hệ thống tài khoản thực sự dùng**, nhưng không tự lowercase/normalize mật khẩu. **Password input không phải username**.
- Không tin `X-Forwarded-For` từ client trực tiếp. Chỉ nhận metadata nguồn do reverse proxy/gateway đáng tin cậy thiết lập sau khi xử lý chuỗi proxy theo cấu hình.
- Cân nhắc IPv6 prefix và nhóm địa chỉ khi chống nguồn phân tán; không mặc định gộp cả mạng quá lớn vì có thể ảnh hưởng người dùng hợp lệ.
- Không đưa email/username/địa chỉ IP dạng rõ vào Redis key, metric label hoặc log nếu không có nhu cầu chính đáng. Có thể dùng **HMAC của định danh đã chuẩn hóa với khóa dịch vụ** để tạo key khó đảo ngược hơn hash thường.
- Với account không tồn tại, giới hạn theo source và định danh đầu vào để chống enumeration; **không trả thông báo khác** chỉ vì account đã tìm được.

### Ví dụ key dạng có version

```text
auth:rl:v3:password:acct:<opaque-hmac>
auth:rl:v3:password:source:<opaque-hmac>
auth:rl:v3:mfa:factor:<opaque-hmac>
auth:rl:v3:recovery:acct:<opaque-hmac>
```

`v3` là **phiên bản chính sách khóa minh họa**, không phải phiên bản thuật toán hash mật khẩu. Cần xem xét chuyển đổi version: đổi prefix toàn bộ có thể khiến **bộ đếm cũ bị reset đồng loạt**, tạo cửa sổ tấn công. Với release quan trọng có thể cần dual-read/bridge hoặc thay đổi có thời điểm kiểm soát.

## 6. Chọn thuật toán giới hạn: không có một loại tốt cho mọi yêu cầu

| Thuật toán | Cách hoạt động | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **Fixed window** | Đếm số sự kiện trong từng khoảng thời gian. | Đơn giản, ít trạng thái, dễ triển khai nguyên tử. | Có burst ở ranh giới giữa hai cửa sổ. |
| **First-hit anchored window** | Bắt đầu TTL kể từ lần thử đầu tiên trong chu kỳ. | Không cần đồng bộ đồng hồ từng app cho khóa. | Vẫn có thể burst gần thời điểm TTL kết thúc. |
| **Sliding window log** | Lưu timestamp của từng lần thử và đếm sự kiện còn trong khoảng. | Biểu diễn chính xác hơn giới hạn cửa sổ trượt. | Tốn bộ nhớ và thao tác, cần dọn trạng thái, cẩn thận đồng thời. |
| **Sliding window counter** | Ước lượng từ hai bucket liên tiếp. | Bộ nhớ nhỏ, ít thao tác hơn log. | **Xấp xỉ**, không phù hợp bất biến cần chính xác tuyệt đối. |
| **Token bucket** | Token được bổ sung theo tốc độ và tiêu thụ khi request đến. | Cho phép burst hữu hạn, phù hợp kiểm soát tốc độ liên tục. | Cần cập nhật token/last refill nguyên tử; tính đúng thời gian. |
| **Leaky bucket/GCRA** | Dùng lịch phát hành ảo hoặc hàng đợi để làm mượt tốc độ. | Điều khiển nhịp đều. | Phức tạp hơn, cần xử lý thời gian và retry. |
| **Semaphore/lease** | Giới hạn số công việc đang thực thi cùng lúc. | Phù hợp bảo vệ KDF RAM/CPU. | Không giới hạn số lượt thử theo thời gian; lease có thể hết hạn khi công việc còn chạy. |

**Thứ tự quyết định:** xác định **bất biến bảo mật** trước, rồi mới chọn thuật toán và store. Nếu yêu cầu “recovery code dùng đúng một lần”, dùng **transaction/CAS hoặc atomic consume**; **không** dùng token bucket như cách chứng minh one-time use.

### Ranh giới fixed window

Giả sử giới hạn 5 lượt/phút tính theo phút đồng hồ. Đối thủ có thể gửi 5 lượt ngay trước mốc phút mới và 5 lượt ngay sau đó, tức **10 lượt trong một khoảng rất ngắn** dù mỗi bucket chỉ chứa 5. Nếu điều này không phù hợp threat model, cân nhắc sliding window hoặc token bucket chặt hơn.

Ngưỡng “5 lượt” trong bài chỉ để hiểu cơ chế; **không phải giá trị khuyến nghị chung**. Chính sách thực tế phụ thuộc mật khẩu, MFA, khả năng hồi phục của người dùng, rủi ro và tiêu chuẩn áp dụng.

## 7. Đồng bộ trạng thái: atomicity khác với durability và global consistency

Ba khái niệm cần tách:

1. **Atomicity của một thao tác:** hai request đồng thời cập nhật cùng khóa có tạo kết quả hợp lệ theo một thứ tự rõ ràng không?
2. **Durability sau lỗi:** bộ đếm hoặc trạng thái vừa ghi có bị mất nếu process/store failover, restart hoặc restore dữ liệu cũ không?
3. **Tính nhất quán giữa các vùng:** khi hai region bị partition hoặc replication chậm, chúng có cùng quyết định về giới hạn đang áp dụng không?

Redis có thể cung cấp thao tác atomic trên primary cho một khóa; điều đó **không tự bảo đảm** mọi request toàn cầu thấy trạng thái ngay lập tức dưới mọi dạng replication/failover. Một cơ sở dữ liệu có giao dịch mạnh cũng phải được cấu hình transaction isolation và triển khai đúng để đạt bất biến mong muốn.

| Nhu cầu | Mức nhất quán đáng cân nhắc |
| --- | --- |
| Throttling có thể dung sai nhỏ khi failover | Kho counter shared tốc độ cao, có rủi ro còn lại được chấp nhận. |
| Recovery code/OTP đã sử dụng, chỉ một lần thành công | Trạng thái consume nguyên tử bền vững hoặc giao dịch đủ mạnh. |
| Giới hạn toàn cầu **nghiêm ngặt** qua nhiều region | Điều phối một authority/quorum/transaction nhất quán; phải đánh đổi tính sẵn sàng khi phân vùng. |
| Metric/thống kê sau sự kiện | Có thể tổng hợp bất đồng bộ; **không** dùng metric delayed làm nguồn quyết định xác thực. |

**Không thể hứa một giới hạn toàn cầu chính xác trong mọi tình huống partition mà vẫn cho mọi vùng tự quyết hoàn toàn độc lập**. Nếu cần giới hạn bảo mật nghiêm ngặt, phải chấp nhận từ chối/tạm dừng một số yêu cầu khi không liên hệ được authority.

## 8. Redis Lua: limiter nguyên tử cho một khóa

Ví dụ dưới đây dùng **cửa sổ bắt đầu từ lần thử đầu tiên**, chứ không phải sliding window. Một khóa đại diện cho **một scope**. Mọi replica cùng gửi yêu cầu đến một authority Redis đang giữ khóa đó; script thực hiện check và tăng đếm dưới một thao tác atomic ở primary.

```lua
-- KEYS[1] : khóa đã chuẩn hóa, ví dụ auth:rl:v3:password:acct:<opaque>
-- ARGV[1] : số lượt cho phép trong mỗi cửa sổ, >= 1
-- ARGV[2] : TTL của cửa sổ tính bằng giây, >= 1
--
-- Kết quả: {allowed 0/1, count, ttl_seconds}
-- Chỉ một key => phù hợp các trường hợp Redis Cluster chia slot.

local limit = tonumber(ARGV[1])
local window_seconds = tonumber(ARGV[2])

if limit == nil or window_seconds == nil
    or limit < 1 or window_seconds < 1
    or limit ~= math.floor(limit)
    or window_seconds ~= math.floor(window_seconds) then
    return redis.error_reply("invalid_rate_limit_policy")
end

-- Lần đầu SET NX EX khởi tạo giá trị và TTL cùng lúc.
local created = redis.call("SET", KEYS[1], "1", "EX", window_seconds, "NX")
local attempts
if created then
    attempts = 1
else
    attempts = redis.call("INCR", KEYS[1])
end

local ttl = redis.call("TTL", KEYS[1])
local allowed = 0
if attempts <= limit then
    allowed = 1
end
return {allowed, attempts, ttl}
```

### Vì sao dùng script thay vì GET rồi SET?

Nếu 10 request cùng đọc `count=4`, mỗi request có thể thấy vẫn còn chỗ trước khi một request khác cập nhật. Một lối viết kiểu `GET -> if count < limit -> SET count+1` gồm nhiều round trip **không atomic**, gây thất thoát lượt đếm và vượt giới hạn. Script đảm bảo thứ tự tăng đếm trên cùng primary/key.

### Cần hiểu đúng giới hạn của ví dụ

- Script dùng **TTL ấn định từ lần đầu**; lúc key hết hạn, counter bắt đầu lại. Nó không đảm bảo sliding window chính xác.
- Mỗi **request được admission** phải bị tính lượt đúng một lần theo chính sách; retry tự động của client khi không biết script đã chạy có thể làm tăng đếm **hai lần**. Đây là bảo thủ nhưng ảnh hưởng người dùng; cần policy idempotency nếu yêu cầu.
- **Không có một transaction chung** cho nhiều key khác nhau trong ví dụ. Khi kiểm tra account và source lần lượt, key đầu có thể đã tiêu thụ một lượt dù key sau bị từ chối. Phải chấp nhận rõ điều này hoặc thiết kế atomic multi-key trong cùng slot, có giới hạn của Redis Cluster.
- Cần giới hạn/validate `ARGV` ở ứng dụng, không để client quyết định `limit` hoặc `window_seconds`.
- Nếu Redis replication là bất đồng bộ, failover có thể mất một số lần tăng gần nhất. **Atomic script trên primary không đồng nghĩa giới hạn toàn cầu bền vững tuyệt đối.**
- Cần chính sách kiểm soát memory growth/eviction, số lượng key và TTL. Kẻ tấn công có thể tạo rất nhiều username giả để làm đầy store nếu mọi chuỗi đầu vào đều sinh key.

### Python wrapper minh họa

```python
import hashlib
import hmac
from typing import NamedTuple


class Admission(NamedTuple):
    allowed: bool
    count: int
    retry_after_seconds: int


def opaque_scope_id(canonical_subject: str, hmac_key: bytes) -> str:
    # hmac_key lấy từ secret manager, không log và không dùng password làm key.
    if not canonical_subject or not hmac_key:
        raise ValueError("missing_scope_or_key")
    digest = hmac.new(
        hmac_key,
        canonical_subject.encode("utf-8", "strict"),
        hashlib.sha256,
    ).hexdigest()
    return digest  # HMAC không tự xóa rủi ro correlation/access-pattern.


def take_password_attempt(
    redis_client, script: str, account_scope: str, hmac_key: bytes
) -> Admission:
    key = "auth:rl:v3:password:acct:" + opaque_scope_id(
        account_scope, hmac_key
    )
    # 5/60 chỉ là policy minh họa, không phải ngưỡng chung.
    allowed, count, ttl = redis_client.eval(script, 1, key, 5, 60)
    return Admission(bool(allowed), int(count), max(int(ttl), 0))
```

Đoạn wrapper **không độc lập chạy được** vì `redis_client` và `script` được truyền từ hệ thống gọi. Trong production, cần thêm timeout, pool limit, retry policy, nguồn account scope đáng tin cậy, source limiter, cấu hình thống nhất, lỗi Redis và cách xử lý khi key không tồn tại hoặc store bị hỏng. **Không gửi đầy đủ `account_scope`, password hay HMAC key vào log**.

## 9. Multi-key limit: kiểm tra cả account lẫn nguồn

Một chính sách thường kết hợp nhiều chiều:

```text
source budget                 (ngăn một IP/ASN gửi quá nhiều thử)
    AND
account budget                (ngăn botnet thử cùng tài khoản)
    AND
account+source budget         (giảm tác hại lên account từ một nguồn)
    AND
global/KDF admission budget   (bảo vệ CPU/RAM)
```

**Không dùng chỉ một chiều:**

- Chỉ account: đối thủ biết tên tài khoản có thể cố tình khóa hoặc làm chậm nạn nhân.
- Chỉ IP: botnet hoặc dải proxy phân tán vượt giới hạn dễ hơn; NAT chung gây false positive.
- Chỉ global: một đợt tấn công có thể chiếm toàn bộ ngân sách của người dùng hợp lệ.
- Chỉ session/cookie: bot tạo session mới là reset được counter.

### Khi khóa nằm ở nhiều shard

Trong Redis Cluster, một Lua script chỉ thao tác an toàn với các key được khai báo và **cùng hash slot** theo yêu cầu của cluster. Vì vậy:

1. Với **một khóa**, script ở phần trước có tính atomic trong phạm vi authority đó.
2. Với nhiều khóa khác slot, không thể giả định một script tự tạo **giao dịch toàn cluster**.
3. Hash tag có thể ép khóa cùng slot, nhưng nếu ép **mọi tài khoản** vào một slot thì gây hotspot và làm giảm khả năng phân tán.
4. Một cách thực dụng là tiêu thụ các hạn mức theo thứ tự rồi chấp nhận khả năng **tiêu thụ thừa** khi scope sau từ chối. Điều này có thể làm hạn mức chặt hơn dự kiến và cần đo false positive.
5. Nếu bất biến đòi **all-or-nothing** cho nhiều scope, cần thiết kế authority/transaction phù hợp thay vì gắn nhãn “atomic” cho chuỗi thao tác rời rạc.

**Quan trọng:** application không được coi kết quả `allowed=true` của **một** key là đủ để bỏ qua những key còn lại. Nếu quá tải hoặc lỗi ở key khác, xử lý theo failure policy đã được phê duyệt.

## 10. Khóa tài khoản phân tán: tránh biến phòng thủ thành DoS

Một quy tắc “sai 5 lần thì khóa tài khoản 24 giờ” có thể cho phép đối thủ từ chối dịch vụ của nạn nhân chỉ bằng việc biết username. Đồng bộ bộ đếm đúng là **cần thiết**, nhưng chính sách khóa cứng cũng có thể sai.

Một thiết kế cân bằng hơn có thể kết hợp:

- Giới hạn thử theo **account** để botnet không nhân ngân sách theo IP.
- Giới hạn theo **source** và `account+source` để hãm nguồn lạm dụng rõ ràng.
- **Delay tăng dần hoặc cooldown ngắn** thay vì khóa vĩnh viễn.
- Phân tích rủi ro, step-up MFA hoặc bot challenge phù hợp, nhưng không lộ thông tin tồn tại account.
- Thông báo khi có dấu hiệu tấn công và một đường **recovery/unlock an toàn**.
- Tách lỗi hạ tầng hoặc record parser khỏi lỗi `MISMATCH` để không khóa người dùng do database timeout.

### Reset bộ đếm lúc nào?

**Không nên xóa toàn bộ counter khi chỉ password đúng nhưng MFA chưa hoàn thành.** Đối thủ có password bị lộ có thể tận dụng password-stage để liên tục làm mới ngân sách thử MFA hoặc đăng nhập. Cần định nghĩa độc lập:

| Sự kiện | Password attempt budget | MFA attempt budget |
| --- | --- | --- |
| Password sai | Ghi nhận theo policy. | Không có proof MFA hợp lệ để đánh giá. |
| Password đúng nhưng MFA đang chờ | Có thể ghi nhận password-stage thành công theo policy; **không tự reset toàn bộ abuse state**. | Giữ limiter riêng cho factor/pending flow. |
| MFA sai | Không tự tăng “password mismatch” nếu mật khẩu đã đúng. | Ghi nhận factor failure và chống thử mã ngắn. |
| MFA thành công và account state còn hợp lệ | Có thể điều chỉnh/cooldown counters theo risk policy. | Không quên anti-replay của factor vừa dùng. |
| DB/KMS lỗi | Không coi là sai password do người dùng. | Không cấp quyền; ghi lỗi hạ tầng an toàn. |

Đồng bộ trạng thái là nền tảng để policy vận hành nhất quán. Nhưng **cách đếm và cách mở khóa** mới quyết định nguy cơ lockout DoS và khả năng người dùng phục hồi.

## 11. Đồng bộ MFA, OTP và recovery: yêu cầu chặt hơn rate limit

Một OTP sáu chữ số có miền giá trị nhỏ. Ngoài **giới hạn số lượt thử theo account/factor**, một mã TOTP đã được chấp nhận cần có chính sách **chống sử dụng lại trong time-step phù hợp**. Một recovery code phải **chỉ được sử dụng một lần**. Đây là những vấn đề concurrency/consistency, không chỉ tốc độ.

### TOTP: phân biệt kiểm tra mã và tiêu thụ bằng chứng

```text
Request A tới node 1: TOTP khớp time-step 1001
Request B tới node 2: cùng TOTP khớp time-step 1001

SAI:
    A kiểm tra "step chưa dùng" -> true
    B kiểm tra "step chưa dùng" -> true
    A đánh dấu "đã dùng"
    B đánh dấu "đã dùng" -> cả hai cấp session

ĐÚNG:
    verify proof -> chọn step thực sự khớp
    atomic consume step/factor và pending challenge
    chỉ request được chấp nhận theo chính sách mới hoàn tất
```

Cần ràng buộc **account, authenticator ID, bước thời gian thực sự khớp, pending flow và TTL**. Khi chấp nhận cửa sổ TOTP lệch thời gian (ví dụ các bước lân cận), phải ghi lại **step nào đã khớp**, không mặc nhiên lấy step hiện tại của node. Dùng nguồn thời gian có đồng bộ NTP và đánh giá clock drift, không mở rộng cửa sổ tùy tiện.

### Recovery token: giao dịch tiêu thụ một lần

Giả sử reset token được lưu ở DB với `used_at=NULL`, `expires_at` và `purpose`. Một cách minh họa của thao tác atomic là:

```sql
-- PostgreSQL minh họa: token_id là định danh ngẫu nhiên đã được map
-- từ token bí mật qua digest/lookup được thiết kế an toàn.
UPDATE recovery_tokens
SET used_at = CURRENT_TIMESTAMP
WHERE token_id = :token_id
  AND account_id = :account_id
  AND purpose = 'password_reset'
  AND used_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
RETURNING token_id;

-- Trả 1 row: token được đánh dấu dùng lần đầu.
-- Trả 0 row: token không hợp lệ/hết hạn/đã dùng.
```

**Cập nhật mật khẩu mới và tiêu thụ reset token cần cùng transaction hoặc một workflow bảo đảm atomicity**, tránh việc token đã dùng nhưng password chưa đổi hoặc password đổi mà token còn dùng lại được. Token phải có entropy đủ, scope, TTL và rate limit; lưu hash/digest của **token entropy cao** không giống lưu password do người dùng đặt.

Ví dụ SQL trên không phải toàn bộ quy trình recovery: còn kiểm tra quyền, chống CSRF khi dùng cookie, MFA theo policy, session revocation và xử lý lỗi giao dịch. Không dùng Redis counter có replication bất đồng bộ làm bằng chứng duy nhất rằng một token đặc quyền đã được tiêu thụ một lần nếu threat model đòi bền vững mạnh.

## 12. KDF concurrency trong hệ thống tự mở rộng

Rate limiter đếm lượt thử; **KDF concurrency limiter** giới hạn số phép password hashing/verification **đang chạy ở thời điểm hiện tại**. Phải tính cả những đường dùng KDF như login, registration, password change/reset, password history check và rehash-on-login.

Giả sử Argon2id profile có `memory_cost=65536 KiB` (64 MiB danh nghĩa) và mỗi replica cho phép tối đa 4 KDF job đồng thời.

\[
\text{KDF memory/replica} \approx 4 \times 64\ \text{MiB}
=256\ \text{MiB}.
\]

Với 20 replica, tổng **memory cost danh nghĩa cho 80 KDF job** vào khoảng:

\[
20 \times 256\ \text{MiB}=5120\ \text{MiB}=5\ \text{GiB}.
\]

Đây **không phải dự báo peak RSS đầy đủ**: còn overhead runtime, thread stacks, DB buffers, các KDF khác, độ song song nội bộ `p` của Argon2id và giới hạn CPU. Đừng nhân `m` với `p` như thể `m` là RAM cho mỗi lane: `m` là memory cost tổng của một phép Argon2id.

### Bảo vệ hai cấp

**Cấp instance:**

- Semaphore/worker pool với max in-flight KDF cố định theo cấu hình đã benchmark.
- Queue có sức chứa và timeout; không lưu plaintext password dài hạn trong hàng đợi.
- Rate limit/admission **trước khi** chạy KDF đắt tiền.
- Giám sát peak RSS, OOM, p95/p99 verify latency, CPU throttling và queue wait.

**Cấp fleet:**

- Hạn mức theo account/source qua shared store để bot không nhân lượt thử theo số replica.
- Nếu cần hard cap tổng KDF jobs toàn fleet, có thể dùng **dịch vụ điều phối/lease** hoặc một worker pool tập trung với giới hạn đã kiểm thử.
- Autoscaling phải tính cả **số replica × max KDF jobs**, không chỉ CPU trung bình.
- Hạn mức toàn fleet và giới hạn từng instance cần có cơ chế khi coordinator lỗi; tránh vừa chiếm slot toàn cục vừa giữ slot cục bộ không thể giải phóng.

### Bẫy distributed semaphore/lease

Giả sử job A lấy lease TTL 30 giây rồi tiếp tục chạy KDF chậm đến 40 giây. Lease hết hạn và job B được cấp slot mới. Trong 10 giây, cả A và B có thể đang thực thi, nên **lease TTL không tự bảo đảm hard cap số job vật lý**.

Nếu dùng lease, cần owner token, gia hạn có điều kiện, release chỉ khi owner trùng, timeout/worker cancellation rõ và **fencing** khi tài nguyên phía sau cần bảo vệ. Với KDF thuần tính toán, fencing chỉ có thể ngăn các **tác động sau job**, không tự làm CPU job cũ ngừng chạy. Giới hạn tại instance cùng worker lifecycle là lớp bắt buộc cho an toàn RAM.

## 13. Multi-region: đồng bộ hoàn toàn hay giảm phạm vi?

Khi người dùng có thể đăng nhập qua nhiều region, một limiter theo account có thể được:

1. **Định tuyến về authority theo account:** mọi region hỏi cùng store/leader có thẩm quyền. Dễ xây dựng một giới hạn rõ, nhưng tăng latency và phụ thuộc mạng.
2. **Dùng datastore nhất quán/quorum:** yêu cầu sự đồng thuận trước khi nhận lượt thử. Có chi phí latency/capacity và có thể từ chối request khi partition.
3. **Phân bổ ngân sách theo region:** ví dụ chia tổng ngân sách thành các phần độc lập. Giảm phụ thuộc thời gian thực, nhưng sử dụng không đều và thay đổi số region cần quản trị cẩn thận.
4. **Dùng replication bất đồng bộ:** đáp ứng nhanh nhưng các vùng có thể ra quyết định từ bản sao trễ; tổng số lượt có thể vượt chính sách.

### Trade-off minh họa

| Thiết kế | Khi mạng khỏe | Khi partition/failover | Cam kết có thể đưa ra |
| --- | --- | --- | --- |
| Một authority nguyên tử | Các request cùng account dùng một nguồn quyết định. | Vùng không liên lạc được phải chờ/từ chối hoặc dùng fallback được phê duyệt. | Giới hạn mạnh khi authority khả dụng; cần đánh giá durability/failover. |
| Replication bất đồng bộ ở mỗi region | Truy cập nhanh tại chỗ. | Các region chấp nhận lượt thử trên state chưa đồng bộ. | **Không** cam kết giới hạn nghiêm ngặt toàn cầu. |
| Chia budget theo vùng | Mỗi vùng có quota riêng; không vượt tổng nếu phân bổ cố định và không tái cấp phát sai. | Một vùng hết quota dù vùng khác còn; chuyển vùng dễ gây vấn đề. | Tổng theo quota phân bổ, nếu các điều kiện và failover bảo toàn. |
| Kho giao dịch đồng thuận | Quyết định có tính nhất quán cao theo thiết kế. | Một số request không thể tiếp tục khi thiếu quorum. | Bảo đảm mạnh hơn, đánh đổi availability/latency. |

**Nguyên tắc:** nếu yêu cầu thực sự là “một recovery code chỉ sử dụng một lần trên toàn cầu”, đừng áp thiết kế eventually consistent có thể chấp nhận hai lần. Nếu yêu cầu là “giảm bot traffic” và có ngân sách sai số khi failover, mô hình nhẹ hơn có thể phù hợp.

### Đồng hồ phân tán

- Các node có thể lệch đồng hồ; không lấy `Date.now()` của từng node làm nguồn thời gian duy nhất nếu kỳ vọng cửa sổ chính xác giống nhau.
- Với limiter dùng TTL, có thể dựa thời gian của authority lưu trữ; vẫn cần hiểu cách expire và failover của store.
- Với TOTP, cần **nguồn thời gian tương đối đồng bộ** và policy độ lệch nhỏ; lưu step đã chấp nhận theo authenticator.
- Không dùng client timestamp để quyết định reset counter, TTL, time-step hoặc mở khóa.
- Hãy thử **clock skew** trong test thay vì chỉ mô phỏng network delay.

## 14. Khi limiter/shared store lỗi: fail-open hay fail-closed?

Một lỗi nguy hiểm là:

```python
try:
    allowed = shared_limiter.check(request)
except Exception:
    allowed = True  # SAI nếu không có policy đánh giá rủi ro.
```

Nếu fail-open vô điều kiện, đối thủ có thể tận dụng sự cố hoặc quá tải của Redis để bỏ qua toàn bộ hạn mức thử password/MFA. Nhưng fail-closed mọi thứ trong một outage cũng có thể gây gián đoạn người dùng nghiêm trọng. Giải pháp là **chính sách xử lý sự cố được phân loại theo loại hành động và risk appetite**, không phải một `except` chung.

| Hoạt động | Khi không đồng bộ được | Định hướng an toàn |
| --- | --- | --- |
| **Login password** | Không biết account còn ngân sách hay không. | Thường từ chối tạm thời/giới hạn chặt tại edge + instance theo policy, **không** mặc nhiên cho vô hạn. |
| **MFA mã ngắn** | Không kiểm chứng được lượt thử hoặc trạng thái chống replay. | **Fail closed** khi thiếu bằng chứng/anti-replay cần thiết. |
| **Recovery code/reset token** | Không chứng minh token chưa dùng hoặc không thể atomic consume. | **Fail closed**; không thực hiện thay đổi credential. |
| **KDF semaphore local** | Không lấy được slot hoặc worker quá tải. | Không chạy KDF; phản hồi retry theo policy. |
| **Global KDF coordinator** | Không có lease/quota toàn fleet. | Dùng phương án fallback đã phê duyệt với local cap, hoặc từ chối; không cấp vô hạn job. |
| **Metrics/analytics** | Pipeline sự kiện chậm. | Có thể degrade quan sát, nhưng **không** dùng metric làm nguồn ra quyết định xác thực. |

### Các trạng thái lỗi nên tách

Limiter trả `DENY` vì vượt ngưỡng **khác** `UNAVAILABLE` vì mạng lỗi; cả hai khác `ERROR` do script/config sai. Nếu trộn chúng, đội vận hành khó phân biệt tấn công với outage, còn API có thể vô tình fail-open.

```text
ALLOW       : trong phạm vi, tiếp tục bước xác thực tiếp theo
THROTTLED   : vượt chính sách, chưa chạy KDF/challenge mới
UNAVAILABLE : không thể chứng minh hạn mức, áp dụng outage policy
INVALID     : cấu hình/kho trạng thái hỏng, chặn và điều tra
```

**Không cấp session đầy đủ** chỉ vì limiter hoặc Redis lỗi; password verification, MFA, account state và authorization vẫn phải được xác minh theo chính sách.

## 15. Idempotency, retry và trạng thái sau timeout

Trong hệ thống phân tán, client có thể không biết request đã được xử lý hay chưa:

```text
Client -> Redis: consume một lượt thử
Redis  -> đã tăng counter, response bị mất
Client -> retry cùng yêu cầu
Redis  -> lại tăng counter
```

Một thiết kế **at-least-once retry** có thể đếm hai lần cho một attempt. Điều này thường an toàn hơn không đếm, nhưng ảnh hưởng khả dụng; nếu policy đòi chính xác một lần, cần **idempotency key có phạm vi chặt**, gắn với request/flow hợp lệ và lưu kết quả atomically.

Ngược lại, **đừng dùng idempotency key do attacker tự chọn** để gửi vô số password guesses dưới cùng một key mà không bị đếm. Chỉ cho phép replay một yêu cầu với **cùng payload xác thực** và cùng ngữ cảnh, theo thiết kế do server kiểm soát; tốt hơn là không trả lại/ghi lại plaintext password để so payload. Với password attempts thông thường, có thể chấp nhận đếm thêm lượt trên retry và giải quyết trải nghiệm bằng hạn mức/bảo vệ timeout.

**One-time token** cần idempotency khác: nếu reset đã commit nhưng response mất, retry không được **thực hiện lại thao tác**. Hệ thống có thể trả kết quả giao dịch đã hoàn tất theo ngữ cảnh an toàn, hoặc yêu cầu bắt đầu flow mới; tuyệt đối không cấp thêm quyền từ token đã dùng.

## 16. Logging, metrics và cảnh báo không làm lộ bí mật

| Metric hoặc event | Mục đích | Không ghi kèm |
| --- | --- | --- |
| `auth_rate_limit_allowed` / `throttled` | Tỷ lệ chấp nhận theo scope, policy version. | Username/email/IP rõ hoặc password trong metric label. |
| `limiter_latency_p95_p99` | Phát hiện Redis/DB nghẽn. | Redis key gắn người dùng hoặc request body. |
| `limiter_unavailable` | Báo outage, failover, deadline/timeouts. | Secret manager keys, session token. |
| `auth_fleet_policy_version` | Cảnh báo node/region dùng policy khác nhau. | Dump toàn bộ environment. |
| `mfa_attempt_throttled` | Phát hiện dò OTP/push fatigue. | OTP, TOTP seed, recovery code. |
| `mfa_replay_rejected` | Phát hiện dùng lại mã/flow. | Mã OTP hoặc assertion thô không cần thiết. |
| `recovery_consume_conflict` | Giám sát token one-time và race. | Reset token đầy đủ. |
| `kdf_jobs_inflight` / `kdf_queue_wait` | Bảo vệ CPU/RAM. | Candidate password hoặc hash record. |
| `kdf_peak_rss` / `oom_count` | Phát hiện quá tải bởi memory-hard KDF. | Heap dumps với credential người dùng. |

Tránh cardinality cao khi gắn `account_id` hoặc địa chỉ IP vào metric label. Những sự kiện cần điều tra theo tài khoản phải nằm ở **audit store có phân quyền, retention và masking thích hợp**, không phải dashboard công khai.

### Cảnh báo nên có

- Tỷ lệ `THROTTLED` tăng bất thường theo account/source hoặc region.
- Limiter `UNAVAILABLE`, tăng latency/timeout, Redis evictions hoặc replica lag.
- Số lần OTP replay/recovery token consume conflict tăng.
- Số KDF jobs in-flight tăng, queue quá dài, p99 login tăng hoặc container OOM.
- Drift policy key/version giữa instance hoặc các region.
- Tỷ lệ khóa tài khoản/false positives tăng ở một NAT hoặc một phân khúc người dùng.

## 17. Ma trận kiểm thử đồng bộ giới hạn phân tán

| Kịch bản | Kỳ vọng |
| --- | --- |
| 10 request đồng thời vào **cùng account** trên 10 replica | Tổng lượt được chấp nhận tuân theo semantics limiter đã chọn; không mỗi node có quota riêng. |
| 8 request vượt mức giới hạn của một key | Chỉ số lượt trong hạn được `ALLOW`; phần còn lại `THROTTLED`. |
| Nhiều key account khác nhau trên cluster | Tránh hotspot không cần thiết, kiểm tra phân bổ shard. |
| Account có alias/chữ hoa thường | Cùng danh tính sau canonicalization được quy về ngân sách đã thiết kế. |
| Account không tồn tại và tên nhập tùy ý | Có source/global budget và chống account enumeration; tránh key explosion. |
| Botnet thay IP khi đánh một account | Account-level limiter vẫn hoạt động. |
| Nhiều người sau cùng NAT | Không tạo lockout hàng loạt không cần thiết, có policy fairness. |
| Redis script được gọi đồng thời | Atomic count; không lost update kiểu GET/SET. |
| Request có hai scope, một scope bị deny | Không cho bypass scope bị deny; metric phản ánh consumption không all-or-nothing. |
| Request timeout sau khi counter đã tăng | Retry được xử lý theo policy; không vô hạn lần thử vì timeout. |
| Key hết TTL | Hạn mức mở lại theo đúng mô hình cửa sổ đã chọn, có test boundary burst. |
| Redis primary failover/replication lag | Ghi nhận sai số hoặc chuyển sang chính sách outage; không tuyên bố durability tuyệt đối. |
| Network partition giữa region | Kiểm tra hành vi authority/quorum/quota, không để cả hai vùng tự tạo giới hạn toàn cầu giả. |
| Worker restart hoặc autoscale từ 2 lên 20 pods | Account limit không được nhân lên; KDF resource budget được tính lại. |
| TOTP đúng gửi hai request đồng thời | Chỉ một proof/step được tiêu thụ theo chính sách chống replay. |
| Recovery code đã sử dụng | Không thể tạo thêm lần reset hoặc cấp quyền mới. |
| Password đúng, MFA chưa hoàn tất | Không reset MFA limiter sai cách; không cấp full session. |
| Database timeout khi verify | Không cộng nhầm thành password mismatch và không cho qua password check. |
| KDF queue quá tải | Không chạy vượt local semaphore, request được xử lý theo shedding policy. |
| Distributed lease hết hạn khi job còn chạy | Không giả định hard cap còn đúng; đánh giá worker timeout/fencing. |
| Deployment đổi policy/version/key format | Không vô tình reset toàn bộ counters hoặc cho hai nhóm node dùng limits khác nhau. |
| OTP/password xuất hiện trong API errors/APM | Test canary phát hiện và loại bỏ bí mật khỏi log/trace. |

## 18. Tình huống thực hành

**Tình huống A — Mỗi pod giữ `failed_login_count` trong RAM.** Hệ thống có 16 pod; attacker luân phiên pod bằng nhiều kết nối.

*Phân tích:* Bộ đếm cục bộ bị nhân theo số pod. Chuyển account/source budgets sang authority chung với thao tác atomic, giữ semaphore KDF cục bộ để bảo vệ RAM/CPU và đo hiệu quả khi scale.

**Tình huống B — Redis limiter dùng GET và SET.** Hai request cùng đọc count=4 dưới limit=5, sau đó đều ghi count=5.

*Phân tích:* Lost update khiến cả hai được chấp nhận. Dùng script/transaction atomic phù hợp, không tách check và increment thành hai round trip không bảo vệ.

**Tình huống C — Một IP công ty có 3.000 nhân viên.** IP limiter thấp khiến nhiều người không thể đăng nhập khi một người thử sai liên tục.

*Phân tích:* IP-only hạn mức gây false positive do NAT. Phối hợp account, account+source, tổng source, adaptive throttling và kênh khôi phục; không bỏ account-level limiter chỉ vì NAT.

**Tình huống D — Attacker thay IP sau mỗi lần thử mật khẩu.** Mỗi IP đều ở dưới ngưỡng nhưng cùng account nhận rất nhiều password guesses.

*Phân tích:* Source-level limiter không đủ; cần giới hạn theo account/định danh ổn định, giám sát account targeting, MFA và không ép khóa account vĩnh viễn cho phép DoS.

**Tình huống E — Hai request dùng cùng recovery token.** Node A và B đều thấy `used=false` trước khi đánh dấu.

*Phân tích:* Phải tiêu thụ token và cập nhật credential trong transaction/atomic state transition phù hợp. Cơ chế đếm rate limit không thay thế tính dùng một lần.

**Tình huống F — Redis failover mất vài counters chưa replicate.** Nhiều login được cho tiếp tục ngay sau sự cố.

*Phân tích:* Atomic tại primary không bảo đảm các write đã bền vững sau failover bất đồng bộ. Phải ghi nhận residual risk, quan sát, lựa chọn datastore/replication phù hợp hoặc áp outage policy chặt hơn.

**Tình huống G — Bộ limiter Redis lỗi, code trả `allowed=True`.** Ứng dụng vẫn xác minh password nhưng không còn throttling.

*Phân tích:* Đây là fail-open không được phê duyệt. Phân biệt `THROTTLED`/`UNAVAILABLE`, áp chính sách lỗi bảo mật theo từng flow; đặc biệt MFA mã ngắn/recovery cần fail closed nếu không chứng minh chống replay.

**Tình huống H — Nâng autoscale từ 5 lên 30 replica.** Mỗi pod cho 8 KDF jobs Argon2id, memory cost 64 MiB.

*Phân tích:* Tổng job tối đa theo local cap tăng từ 40 lên 240, tương ứng memory cost danh nghĩa từ khoảng 2,5 GiB lên 15 GiB trên toàn fleet trước overhead. Cần ngân sách pool/fleet cùng bộ đếm account/source và capacity planning.

**Tình huống I — Đổi limiter key prefix từ v2 sang v3.** Toàn bộ bộ đếm chưa hết hạn bị bỏ qua vì writer/reader chỉ nhìn v3.

*Phân tích:* Policy migration làm reset ngân sách thử. Xem xét kế hoạch chuyển đổi key/version, dual-read/bridge nếu cần, canary và kiểm thử mixed-version; không triển khai tùy ý toàn hệ thống.

**Tình huống J — Hai region đồng bộ counter qua replication bất đồng bộ.** Mỗi nơi cho 5 lượt riêng rồi mới nhận bản cập nhật của nơi kia.

*Phân tích:* Không có giới hạn 5 toàn cầu nghiêm ngặt; có thể vượt trong khoảng lag. Chọn authority/quorum, phân bổ budget có giới hạn hoặc chấp nhận sai số theo threat model và ghi nhận rõ.

**Tình huống K — TOTP đúng được gửi hai lần trong cùng time-step.** Mỗi node chỉ kiểm tra mã toán học, không ghi dấu đã dùng.

*Phân tích:* Mã được tái sử dụng để tạo nhiều phiên nếu policy yêu cầu single-use. Cần ràng buộc authenticator + step đã khớp + pending flow, ghi dùng atomically và bảo vệ session.

**Tình huống L — Throttle tài khoản nhưng không throttle KDF jobs.** Kẻ tấn công thử một mật khẩu lên rất nhiều username chưa tồn tại, mỗi request chạy dummy KDF.

*Phân tích:* Account budget không đủ khi mỗi username chỉ dùng một lần. Cần source/edge/global budget và KDF concurrency; dummy verifier chống timing account enumeration vẫn tiêu tốn CPU/RAM và phải được kiểm thử tải.

## 19. Checklist triển khai

- [ ] Có policy rõ cho **password attempts, MFA attempts, OTP delivery, recovery và KDF concurrency**, không gộp tất cả vào một counter.
- [ ] Chọn key ổn định theo account/factor/source; canonicalization giống trên mọi replica, không sửa hoặc normalize password input.
- [ ] Xác thực nguồn IP từ proxy đáng tin; hạn chế false positive với NAT/IPv6 và chống botnet đổi IP.
- [ ] Không dùng counter local làm giới hạn account toàn hệ thống; atomic check/increment tại shared authority phù hợp.
- [ ] Hiểu semantics limiter đang dùng: fixed, first-hit, sliding, token bucket hay GCRA, nhất là burst ở ranh giới TTL.
- [ ] Có rate limit ở edge trước khi request có thể sử dụng KDF đắt tiền.
- [ ] KDF local semaphore/queue có giới hạn; đo RAM/CPU theo cost Argon2id/scrypt, concurrency và autoscaling.
- [ ] Không coi distributed lease TTL là hard cap KDF vật lý nếu job có thể sống lâu hơn lease.
- [ ] Chống key explosion, memory eviction, hotspot và script/cấu hình sai; timeout/pool giới hạn.
- [ ] Xử lý Redis Cluster multi-key: không hứa atomic cross-slot; policy tiêu thụ nhiều scope rõ ràng.
- [ ] Hiểu replication/failover/partition và sự khác nhau giữa atomicity, durability và global consistency.
- [ ] MFA OTP chống brute-force và replay theo factor/time-step, update state nguyên tử.
- [ ] Recovery token/backup code dùng một lần có transaction/CAS và quyền hạn theo purpose, TTL.
- [ ] Không tự reset MFA limiter khi chỉ password đúng; không cấp session đầy đủ trước MFA.
- [ ] Có chính sách `ALLOW/THROTTLED/UNAVAILABLE/INVALID`, không fail-open mặc định khi limiter lỗi.
- [ ] Không xem lỗi DB/KMS/verifier là mật khẩu sai và không bỏ kiểm tra xác thực khi lỗi.
- [ ] Idempotency/retry không cho attacker dùng một key để đoán vô hạn hoặc dùng lại token đã tiêu thụ.
- [ ] Rollout chính sách limiter/key format có version, canary, đồng bộ region và kế hoạch tránh reset budget.
- [ ] Metric/log chỉ chứa metadata an toàn; không chứa password, OTP, recovery code, pepper, PHC hash đầy đủ hoặc session token.
- [ ] Test đồng thời, scaling, TTL boundary, network partition, failover, clock skew, lockout DoS và KDF overload bằng dữ liệu giả.

## 20. Ghi nhớ

**Đồng bộ giới hạn phân tán** bảo vệ tài khoản trước nguy cơ số lượt thử bị nhân lên theo replica, region hoặc flow. Nhưng một **counter chung** không tự giải quyết mọi thứ: phải chọn đúng key, thuật toán cửa sổ, mức nguyên tử, chính sách khi failover, giới hạn tài nguyên KDF và tính nhất quán cho những bằng chứng chỉ được dùng một lần.

Trong module password hashing, một kiến trúc cân bằng cần **KDF có salt/work factor phù hợp để chống dò đoán ngoại tuyến**, **shared rate limit để hạn chế thử trực tuyến**, **semaphore KDF để bảo vệ CPU/RAM**, **MFA và recovery với trạng thái chống replay nguyên tử**, cùng chính sách xử lý outage, quan sát và rollback. Chỉ khi các giới hạn này phối hợp nhất quán, hệ thống nhiều máy mới bảo vệ được tài khoản mà không tự trở thành công cụ khóa người dùng hợp lệ.

### Tài liệu tham khảo

- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — login throttling, chống account enumeration và reauthentication.
- OWASP, [Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html) — nhiều lớp chống credential stuffing và botnet.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, scrypt, bcrypt, PBKDF2, work factor và salt.
- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — MFA, TOTP và bảo vệ đăng ký/khôi phục factor.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — reset token, single-use và rate limit.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — giới hạn thử xác thực và quản lý authenticator.
- Redis, [Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/) — ngữ nghĩa atomic của script và giới hạn triển khai.
- Redis, [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) — hash slot, key placement và giới hạn multi-key.
- PostgreSQL, [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) — giao dịch và tính nhất quán khi cập nhật đồng thời.
- RFC 6238, [TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238) — time-step và xác minh mã dùng một lần.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id, memory/time/parallelism cost.
