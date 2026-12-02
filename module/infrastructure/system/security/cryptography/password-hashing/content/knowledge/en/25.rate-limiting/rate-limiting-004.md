# Rate limit phân tán

**Rate limit phân tán** là cơ chế giới hạn tần suất hoặc lượng tài nguyên mà một tác nhân có thể tiêu thụ **trên toàn bộ một dịch vụ chạy qua nhiều instance, container, máy chủ hoặc vùng triển khai**. Thay vì mỗi máy tự đếm số lần đăng nhập, hệ thống phải có cách **chia sẻ hoặc phân bổ hạn mức** để kẻ tấn công không thể gửi request lần lượt tới nhiều máy rồi nhận tổng ngân sách lớn gấp số máy.

Bài thuộc chương **Rate limiting** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Mục tiêu của module là lưu và xác minh mật khẩu an toàn trước **dò đoán ngoại tuyến**, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2, sử dụng salt, chọn chi phí KDF, nâng cấp hash và bảo vệ luồng đăng nhập. Trong đó, rate limit phân tán là lớp bảo vệ **trực tuyến**: giảm brute force, credential stuffing, spam khôi phục tài khoản và lạm dụng tài nguyên khi nhiều request cùng bắt server chạy password KDF tốn CPU/RAM.

> **Ý chính:** Rate limiting không thay thế password KDF, salt, mật khẩu mạnh hay MFA/passkey. KDF tăng chi phí thử một ứng viên **trên bản hash bị đánh cắp**; rate limiting giới hạn số request hoặc tài nguyên **qua endpoint đang hoạt động**. Hệ thống nhiều node cần định nghĩa rõ **hạn mức toàn cục, khóa nhận diện tác nhân, mức nhất quán, thao tác đếm nguyên tử và chính sách khi kho đếm gặp lỗi**.

## 1. Tại sao giới hạn từng máy là chưa đủ?

Giả sử một API đăng nhập có bốn instance sau load balancer. Mỗi instance dùng một biến trong RAM để cho tối đa **10 yêu cầu/phút theo IP**:

```text
                        Load balancer
                             |
              +--------------+--------------+
              |              |              |
           Node A          Node B         Node C         Node D
         10 req/phút     10 req/phút    10 req/phút    10 req/phút
              |              |              |              |
              +--------------+--------------+--------------+
                         Cùng endpoint login
```

Nếu các request được phân phối tương đối đều, một tác nhân có thể nhận tổng hạn mức **xấp xỉ 40 request/phút**, thay vì 10. Khi autoscaling từ bốn lên tám node, hạn mức hiệu dụng còn có thể tăng thêm. Nếu pod restart, bộ đếm RAM bị đặt lại; nếu một client chuyển vùng, bộ đếm ở vùng mới không biết những request đã được chấp nhận ở vùng cũ.

Những tình huống này không nhất thiết là “lỗ hổng trong Redis” hoặc “lỗi load balancer”. Đơn giản là hệ thống đã định nghĩa hạn mức **cho từng node**, trong khi mục tiêu bảo mật lại là **cho toàn bộ dịch vụ**.

| Cơ chế | Đếm ở đâu? | Điều có thể xảy ra |
| --- | --- | --- |
| Bộ đếm RAM riêng trong mỗi process | Từng process | Tổng số request tăng theo process/replica; restart đặt lại |
| Sticky session | Node gắn với client | Không bảo đảm khi bot thay IP/cookie, node hỏng hoặc autoscaling |
| Bộ đếm trong DB/Redis chung | Kho trạng thái được chia sẻ | Các node có thể áp cùng ngân sách nếu cập nhật **nguyên tử** |
| Hạn mức tại API gateway chung | Lớp ingress | Giảm tải sớm nhưng cần xét bypass, multi-gateway và multi-region |
| Ngân sách chia trước cho từng vùng | Nhiều bộ đếm vùng | Giảm độ trễ nhưng có thể lệch và cần quy tắc phân bổ/tái cân bằng |

**Hạn mức toàn cục** là một yêu cầu nghiệp vụ/bảo mật, không tự phát sinh chỉ vì dùng load balancer hay Redis. Phải xác định một request được tính ở đâu, những node nào dùng chung ngân sách, và khi nào có thể chấp nhận sai số.

## 2. Rate limit bảo vệ những mối đe dọa nào?

Trong dịch vụ xác thực, nhiều loại tấn công đều có số lượng request lớn nhưng mẫu hành vi khác nhau:

| Mô hình tấn công | Đặc điểm | Kiểm soát liên quan |
| --- | --- | --- |
| **Brute force trực tuyến** | Thử nhiều mật khẩu lên một tài khoản | Hạn mức theo tài khoản và nguồn, backoff, MFA |
| **Password spraying** | Một/vài mật khẩu phổ biến trên rất nhiều tài khoản | Hạn mức nguồn/nhóm nguồn, tín hiệu hành vi, phát hiện phân tán |
| **Credential stuffing** | Thử cặp username/password bị lộ từ nơi khác | Giới hạn thử, MFA/passkey, đánh giá rủi ro, mật khẩu duy nhất |
| **Spam reset password** | Liên tục yêu cầu gửi email/SMS khôi phục | Hạn mức gửi theo kênh/identifier, cooldown, chống quấy rối |
| **Dò reset token/OTP** | Thử nhiều giá trị trong một cửa sổ hiệu lực | TTL, token entropy cao, one-time, số lượt thử, rate limit |
| **KDF exhaustion** | Ép máy chủ chạy nhiều phép Argon2id/scrypt/bcrypt/PBKDF2 tốn tài nguyên | Rate limit **trước** KDF, admission control, trần phép verify đồng thời |
| **Account enumeration** | Dò tài khoản tồn tại dựa vào phản hồi khác nhau | Lỗi chung, giới hạn nhất quán, đánh giá timing/status/header |

**Điểm phân biệt:** khi cơ sở dữ liệu password hash bị lấy đi, đối tượng tấn công có thể chạy thử ứng viên **ngoại tuyến**, hoàn toàn không gọi API đăng nhập. Rate limit không áp được lên những phép thử nằm ngoài hạ tầng của bạn. Phòng chống ở đó là password KDF chuyên dụng, salt ngẫu nhiên riêng và mật khẩu khó đoán.

Ngược lại, tăng cost KDF không thể thay thế rate limiting: mỗi lần verify hợp lệ đều tiêu tốn tài nguyên của **chính server**. Khi bot gửi đủ nhiều request, KDF càng đắt thì nguy cơ quá tải CPU/RAM càng cần được kiểm soát.

## 3. Cần giới hạn theo khóa nào?

Không có một khóa duy nhất chống được mọi loại lạm dụng. Một thiết kế thường dùng **nhiều chiều hạn mức** (*multi-dimensional rate limiting*) kết hợp:

| Chiều hạn mức | Có ích khi nào? | Sai lệch/rủi ro phải xét |
| --- | --- | --- |
| **Địa chỉ IP nguồn** | Giảm burst từ một nguồn rõ ràng | NAT, CGNAT, VPN và mạng doanh nghiệp chia sẻ IP; botnet phân tán |
| **IP prefix hoặc network/ASN** | Nhận diện nhóm IP đổi liên tục | Có thể ảnh hưởng người vô tội trong cùng nhà mạng |
| **Identifier tài khoản đã chuẩn hóa** | Hạn chế nhiều lần thử vào cùng mục tiêu từ nhiều IP | Có thể bị lợi dụng để gây khóa/DoS cho nạn nhân |
| **Cặp IP + identifier** | Hạn chế một nguồn nhắm vào một tài khoản cụ thể | Botnet hoặc spraying trên nhiều tài khoản vẫn có thể lọt |
| **Session/device signal** | Đo tính liên tục của hành vi ở phía client | Cookie/device ID có thể bị reset hoặc giả mạo |
| **API route/hành động** | Tách login, reset, MFA, đăng ký theo chi phí/rủi ro | Nhiều đường dẫn thực hiện cùng chức năng có thể bị bỏ sót |
| **Tenant/organization** | Bảo vệ quota của một tổ chức và hệ thống đa tenant | Một nguồn có thể gây ảnh hưởng tới người dùng hợp lệ cùng tenant |
| **Ngân sách tổng dịch vụ** | Chặn làn sóng request hoặc KDF làm cạn hạ tầng | Cần tránh từ chối hàng loạt mà không có ưu tiên hợp lý |

Một request có thể phải đáp ứng đồng thời các điều kiện:

```text
allow_request =
    under_source_limit
    AND under_identifier_limit
    AND under_source_identifier_limit
    AND under_endpoint_budget
    AND available_KDF_capacity
```

Các hạn mức không nhất thiết có cùng đơn vị. Có thể giới hạn **số lần gọi**, **số lần phát email**, **lượt thử MFA**, **số phép KDF đang chạy** hoặc **công việc ước lượng** của từng thao tác. Mỗi chiều giải quyết một kiểu lạm dụng và có rủi ro false positive riêng.

### Tránh dùng account ID khác nhau cho tài khoản có/không có thật

Nếu rate limiter chỉ tính theo `user_id` sau khi tìm được tài khoản, còn identifier không tồn tại không có bộ đếm tương ứng, request có thể nhận `429`, độ trễ hoặc header **khác nhau theo sự tồn tại tài khoản**.

Khi cần một khóa theo identifier ở bước chưa xác thực, có thể chuẩn hóa theo quy tắc định danh của sản phẩm rồi dẫn xuất khóa giới hạn bằng **HMAC với secret phía server**:

```python
import hashlib
import hmac


def identifier_bucket_key(normalized_identifier: str,
                          secret_key: bytes) -> str:
    digest = hmac.new(
        secret_key,
        normalized_identifier.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return "rl:login:identifier:" + digest
```

Đây là ví dụ về **khóa bucket**, không phải cách lưu mật khẩu người dùng. Secret cần được quản lý như bí mật hệ thống; chính sách chuẩn hóa phải nhất quán giữa các node, không biến email chưa xác minh thành account ID đã tin cậy. Dù đã HMAC, các bucket có thể liên kết hoạt động theo thời gian; cần TTL, giới hạn quyền truy cập và không tự coi dữ liệu này đã ẩn danh tuyệt đối.

## 4. Những thuật toán phân phối hạn mức phổ biến

Các thuật toán khác nhau có **nghĩa** khác nhau, nhất là với burst:

| Thuật toán | Mô hình | Ưu điểm | Điểm yếu/đánh đổi |
| --- | --- | --- | --- |
| **Fixed window counter** | Đếm trong từng cửa sổ lịch cố định | Rẻ, dễ triển khai bằng tăng đếm nguyên tử | Có thể cho burst gần **2 lần** hạn mức ở ranh giới hai cửa sổ |
| **Sliding log** | Lưu timestamp của các request trong khoảng nhìn lại | Đếm gần chính xác từng lượt trong khoảng | Tốn bộ nhớ và CPU theo số request, cần dọn log |
| **Sliding window counter** | Ước lượng bằng bộ đếm cửa sổ hiện tại/trước đó | Ít dữ liệu hơn sliding log | Chỉ xấp xỉ phân bố request thực tế |
| **Token bucket** | Bucket có sức chứa `B`, nạp `r` token/giây | Cho phép burst có giới hạn, tốc độ dài hạn rõ ràng | Cần trạng thái/timestamp và cập nhật nguyên tử |
| **Leaky bucket/queue** | Yêu cầu rời hàng với nhịp được kiểm soát | Làm mượt tốc độ xử lý | Hàng đợi có thể tăng latency, cần trần và timeout |
| **GCRA** | Kiểm soát thời điểm chấp nhận tiếp theo theo lịch lý thuyết | Có thể thực hiện với trạng thái rất gọn | Cần hiểu chính xác burst tolerance và phép tính thời gian |

**Ví dụ fixed window:** nếu cấu hình tối đa 10 request/phút, client có thể gửi 10 request ở giây cuối phút trước và 10 request ở giây đầu phút sau. Trong khoảng 2 giây quanh ranh giới, có thể có gần 20 request hợp lệ. Đây không phải lỗi race; đó là **ngữ nghĩa cửa sổ cố định**.

**Ví dụ token bucket:** bucket `B=10`, nạp `r=1` token/giây. Khi đầy, client có thể gửi burst tối đa 10 request (nếu mỗi request tốn một token), sau đó muốn duy trì phải chờ tốc độ nạp. Công thức trực giác:

\[
\mathrm{tokens}_{new}
=\min(B,\mathrm{tokens}_{old}+r\Delta t).
\]

Nếu `tokens_new \geq cost`, request được nhận và trừ `cost` token; nếu không thì trả từ chối/thử lại sau. **Công thức không tự bảo đảm đúng trong nhiều node**: các node phải cập nhật trạng thái một cách **nguyên tử**, nếu không hai node có thể cùng thấy token còn đủ và cùng chấp nhận.

### Chọn thuật toán nào?

Đối với login, token bucket hoặc sliding window thường phù hợp khi muốn **giới hạn burst và tốc độ duy trì**. Fixed window có thể đủ cho một số quota ít rủi ro, nhưng cần biết hiện tượng biên cửa sổ. Với bảo vệ KDF tốn RAM, **số phép chạy đồng thời** quan trọng không kém số request/phút: token bucket và semaphore/admission control xử lý **hai đại lượng khác nhau**.

Không sao chép nguyên một ngưỡng từ dịch vụ khác. Chính sách cần dựa trên phân phối lưu lượng thật, rủi ro credential stuffing, hành vi mạng dùng chung và khả năng chịu tải.

## 5. Kiến trúc rate limiting nhiều node

Một kiến trúc tham khảo:

```mermaid
flowchart TB
    C["Clients / bots"] --> E["Edge, WAF, API gateway"]
    E --> L["Load balancer"]
    L --> A["Auth node A"]
    L --> B["Auth node B"]
    L --> D["Auth node C"]
    A --> R[("Distributed rate-limit store")]
    B --> R
    D --> R
    A --> K["Bounded KDF worker pool"]
    B --> K
    D --> K
    K --> P[("Password record store")]
    R --> M["Rate-limit metrics / alerts"]
    K --> M
```

**Ý nghĩa các lớp:**

1. **Edge/gateway:** có thể chặn burst rất lớn trước khi request đi sâu vào dịch vụ; kiểm tra độ dài/body, WAF, giới hạn theo IP. Mọi public entry point phải có chính sách tương đương; một endpoint nội bộ hoặc mobile API bỏ qua gateway có thể tạo đường bypass.
2. **Auth node:** áp các hạn mức theo identifier/tài khoản/ngữ cảnh được biết ở tầng ứng dụng, trước khi chạy phép KDF tốn tài nguyên.
3. **Distributed store:** lưu bộ đếm hoặc token bucket chung, cần atomic operations, TTL và khả năng chịu lỗi. Redis là lựa chọn phổ biến nhưng không tự cho tính nhất quán tuyệt đối qua mọi vùng.
4. **KDF worker pool:** giới hạn số phép Argon2id/scrypt/bcrypt/PBKDF2 đang chạy; có hàng đợi có trần và timeout. Giới hạn này độc lập với quota request.
5. **Metrics/audit:** theo dõi số admit/deny, tác nhân bị ảnh hưởng, độ trễ kho đếm, lỗi Redis và CPU/RAM.

Một hệ thống có thể áp **nhiều tầng limiter**: edge rẻ để bảo vệ hạ tầng, limiter ứng dụng để hiểu ngữ nghĩa xác thực, và admission control gần KDF để bảo vệ CPU/RAM. Đây là phòng vệ nhiều lớp, không phải ba bộ đếm có thể tự động thay thế cho nhau.

## 6. Race condition: vì sao thao tác đếm phải nguyên tử?

Giả sử bucket còn đúng một token. Hai node xử lý song song:

```text
Thời điểm       Node A                       Node B
-----------------------------------------------------------
t0             đọc tokens = 1              đọc tokens = 1
t1             kiểm tra: còn đủ             kiểm tra: còn đủ
t2             ghi tokens = 0              ghi tokens = 0
t3             chấp nhận request A         chấp nhận request B

Kết quả: 2 request được nhận dù chỉ còn 1 token.
```

Anti-pattern thường gặp:

```python
# PSEUDOCODE SAI: read/modify/write nhiều bước không nguyên tử.
tokens = store.get(bucket_key)
if tokens >= 1:
    store.set(bucket_key, tokens - 1)
    allow_request()
```

Gọi Redis `GET` rồi `SET` không giải quyết race, dù hai lệnh chạy rất nhanh. Các cách đúng cần đảm bảo **kiểm tra điều kiện và cập nhật trạng thái diễn ra như một thao tác nguyên tử**:

- Dùng lệnh tăng đếm nguyên tử và gắn TTL đúng cách cho fixed window.
- Dùng **Lua script** hoặc một cơ chế transaction/compare-and-set được xác nhận phù hợp cho token bucket/GCRA.
- Dùng cơ chế atomic update có điều kiện trong database nếu tần suất và yêu cầu độ trễ cho phép.
- Nếu dùng Redis Cluster và một script cần nhiều khóa, phải xử lý **hash slot** và giới hạn cross-slot; không giả định có transaction nguyên tử qua các shard độc lập.

Nguyên tử trên **một primary của một shard** không đồng nghĩa một thiết kế active-active đa vùng sẽ có cùng mức nhất quán. Khi failover/replication, còn các lựa chọn về độ bền và khả năng chấp nhận vượt hạn mức mà kiến trúc cần xác định.

## 7. Ví dụ Redis Lua: token bucket nguyên tử cho một khóa

Ví dụ sau minh họa thao tác **đọc → nạp token → quyết định → ghi** trong một Lua script trên Redis, để các request cùng khóa được xử lý nguyên tử tại nơi thực thi script. Nó **không** tự triển khai multi-dimensional rate limiting nguyên tử, global multi-region quota hoặc trần KDF đồng thời.

```lua
-- Script minh họa cho một key Redis do server tính.
-- KEYS[1]: bucket key trong một Redis primary.
-- ARGV[1]: capacity > 0
-- ARGV[2]: refill_per_ms > 0 (token mỗi mili-giây)
-- ARGV[3]: cost > 0 và <= capacity
-- ARGV[4]: ttl_ms >= ceil(capacity / refill_per_ms)
-- Các tham số và key cần được validate ở tầng ứng dụng.

local capacity = tonumber(ARGV[1])
local refill_per_ms = tonumber(ARGV[2])
local cost = tonumber(ARGV[3])
local ttl_ms = tonumber(ARGV[4])

local clock = redis.call("TIME")
local now_ms = tonumber(clock[1]) * 1000
             + math.floor(tonumber(clock[2]) / 1000)
local old = redis.call("HMGET", KEYS[1], "tokens", "last_ms")
local tokens = capacity
local last_ms = now_ms

if old[1] and old[2] then
    tokens = tonumber(old[1])
    last_ms = tonumber(old[2])
end

-- Chặn đồng hồ lùi khiến thời gian nạp thành số âm.
if now_ms < last_ms then now_ms = last_ms end
local elapsed_ms = now_ms - last_ms
tokens = math.min(capacity, tokens + elapsed_ms * refill_per_ms)

local allowed = 0
if tokens >= cost then
    tokens = tokens - cost
    allowed = 1
end

redis.call("HSET", KEYS[1],
           "tokens", string.format("%.12f", tokens),
           "last_ms", now_ms)
redis.call("PEXPIRE", KEYS[1], ttl_ms)

local retry_ms = 0
if allowed == 0 then
    retry_ms = math.ceil((cost - tokens) / refill_per_ms)
end
return {allowed, retry_ms}
```

**Các điều kiện và giới hạn của ví dụ:**

1. `capacity`, `refill_per_ms`, `cost` và `ttl_ms` phải được **validate** với giới hạn rõ ràng. Không cho client tự chọn `cost=0`, giá trị âm, NaN, số vô hạn hoặc một TTL gây tiêu tốn bộ nhớ vô hạn.
2. Script dùng thời gian từ **Redis server**, hạn chế khác biệt đồng hồ giữa auth node; đồng hồ máy Redis vẫn có thể dịch chuyển. Đối với chính sách đòi bảo đảm nghiêm ngặt, cần kiểm thử cơ chế thời gian/replication theo phiên bản Redis cụ thể.
3. Hai phép tính token dùng **số thực**, nên có sai số làm tròn. Bài toán tài chính hoặc quota nghiêm ngặt có thể cần đơn vị nguyên cố định và xử lý overflow chính xác.
4. `ttl_ms` cần đủ dài để không xóa bucket **trước khi nó có thể nạp đầy trở lại**. Với traffic liên tục, script gia hạn TTL, có thể dẫn đến nhiều bucket tồn tại; cần quota số lượng khóa và đo bộ nhớ.
5. Khi request bị từ chối, ví dụ vẫn cập nhật timestamp và token đã nạp; điều này không “phạt thêm” vì thiếu token, nhưng giúp lưu trạng thái hiện tại.
6. Trong Redis Cluster, `KEYS[1]` phải trỏ đúng shard. Script có tính nguyên tử **cho key được xử lý ở đó**; không tự bảo đảm khi các tầng khác cũng áp quota hoặc khi failover làm mất ghi chưa được nhân bản.
7. Đây là đoạn mã **học tập để hiểu trạng thái và tính nguyên tử**, chưa bao gồm triển khai, sandbox, version pinning, retry, telemetry, test thực tế hay mọi trường hợp cấu hình Redis. Khi dùng production, ưu tiên thư viện rate limiter được bảo trì hoặc kiểm định/thử tải kỹ implementation của chính mình.

Nếu ứng dụng dùng token bucket cho **đăng nhập**, một lần `allowed=1` chỉ nghĩa là request **được phép đi tới bước xác thực tiếp theo**, không nghĩa là mật khẩu đúng hay đã được cấp phiên.

## 8. Nhiều hạn mức đồng thời: vấn đề atomicity giữa các khóa

Giả sử login cần thỏa **bucket IP** và **bucket identifier**:

```text
bucket A = rl:login:ip:<key>
bucket B = rl:login:identifier:<key>

Request hợp lệ khi cả A và B đều còn ngân sách.
```

Nếu ứng dụng **trừ bucket A trước, rồi bucket B**, có thể xảy ra:

1. Bucket A còn token: trừ thành công.
2. Bucket B đã hết: trả `429`.
3. Request bị chặn, nhưng ngân sách bucket A đã bị trừ.

Việc “trừ dở” có thể khiến client hợp lệ dễ bị từ chối hơn, nhất là khi bot cố ý gửi nhiều username đã vượt hạn mức. Tùy chính sách, **tính mọi attempt vào bucket nguồn** có thể là chủ ý; nhưng nếu yêu cầu là **chỉ trừ khi mọi điều kiện đều pass**, đó là một vấn đề transaction thật sự.

### Các chiến lược xử lý

| Chiến lược | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| **Áp nhiều limiter tuần tự, coi lần bị chặn vẫn là attempt** | Dễ triển khai, số request bị lạm dụng vẫn tác động bucket nguồn | Không có all-or-nothing; cần tài liệu hóa thứ tự và semantics |
| **Check-and-debit nhiều key trong một script Redis** | Có thể quyết định và trừ nhiều bucket cùng lúc tại một shard | Cần đồng nhất hash slot; không tùy tiện áp với Redis Cluster đa shard |
| **Một quota tổng tại edge + các limiter ứng dụng riêng** | Phân tách trách nhiệm, giảm yêu cầu transaction xuyên lớp | Không đảm bảo “chấp nhận đồng thời mọi chiều” dưới một lock |
| **Dùng dịch vụ quota trung tâm có transaction** | Có thể hỗ trợ chính sách nghiêm ngặt, trạng thái rõ | Độ trễ, SPOF/khả dụng và chi phí vận hành |
| **Đặt ngân sách vùng và đối soát** | Thích hợp latency liên vùng thấp | Tổng hạn mức có thể vượt hoặc thiếu khi traffic đổi vùng |

Từ “phân tán” không bắt buộc toàn bộ các bucket phải cập nhật trong một transaction toàn cầu. Điều bắt buộc là **định nghĩa rõ mức bảo đảm đang có**, đo tác động của nó, không khẳng định “strict global 5 attempts” nếu chỉ có một số bộ đếm eventual-consistency.

## 9. Nhận diện IP và client trong hạ tầng proxy

Giới hạn theo IP có thể bị phá hoặc gây chặn nhầm nếu nhận diện địa chỉ nguồn không đúng.

### Không tin `X-Forwarded-For` do client tự gửi

Một request có thể chứa:

```http
X-Forwarded-For: 203.0.113.10
```

Header này **không tự đáng tin**. Nếu ứng dụng lấy giá trị đầu tiên và không có chuỗi proxy được cấu hình rõ, client có thể giả mạo header để **đổi bucket IP** tùy ý.

Ứng dụng phải biết danh sách **trusted proxies/hops**, cách ingress ghi đè hoặc thêm IP và cơ chế trích xuất nguồn tin cậy. Nên để **gateway chuẩn hóa metadata nguồn** rồi chuyển qua kênh nội bộ được xác thực, thay vì tin mọi header đến từ Internet.

### IPv4, IPv6, NAT và mạng chia sẻ

- **CGNAT và Wi-Fi doanh nghiệp:** nhiều người thật dùng cùng một IP; hạn mức IP thấp có thể gây chặn hàng loạt.
- **IPv6 privacy addresses:** client có thể đổi địa chỉ trong cùng prefix; hạn mức theo từng IPv6 /128 dễ bị lách. Việc gom prefix như /64 cần đánh giá chính sách, không mặc định đúng cho mọi nhà mạng.
- **VPN, proxy, botnet:** một đối tượng có thể dùng nhiều IP; cần thêm identifier, hành vi, session/tenant và các tín hiệu khác.
- **Mạng di động:** client đổi IP giữa các request; chỉ giới hạn theo IP không bảo vệ mục tiêu tài khoản.

Không coi địa chỉ IP là bằng chứng chắc chắn về danh tính người dùng. Với dữ liệu mạng và thiết bị, cần giới hạn thời hạn lưu, phân quyền và tuân thủ chính sách bảo vệ dữ liệu.

## 10. Đa vùng và đa trung tâm dữ liệu: nhất quán hay độ trễ?

Một hệ thống chạy ở hai vùng có thể có **hai kho Redis gần auth node**:

```text
                  Global traffic routing
                    /             \
               Region A         Region B
              Auth nodes        Auth nodes
                 |                 |
              Redis A           Redis B
                    \             /
                  Sync / replication
```

Nếu Redis A và Redis B cập nhật bằng **nhân bản bất đồng bộ**, một tác nhân có thể dùng gần hết hạn mức ở A rồi chuyển sang B trước khi trạng thái mới được đồng bộ. Nếu mỗi vùng được cấp đủ quota toàn cục, tổng số phép thử có thể **nhân theo số vùng**.

### Ba cách tiếp cận

1. **Một nơi ra quyết định quota toàn cục:** request từ mọi vùng gọi dịch vụ/primary chung. Điều này đơn giản hóa tính nhất quán nhưng tăng độ trễ liên vùng, chi phí mạng và phụ thuộc vùng trung tâm.
2. **Phân bổ ngân sách theo vùng:** ví dụ tổng hạn mức `Q` được chia thành `Q_A + Q_B \leq Q` trong một chu kỳ, nếu cần bảo đảm tổng chặn. Tuy nhiên, vùng ít traffic sẽ có quota dư trong khi vùng đông có thể chặn nhầm; tái cân bằng cần cơ chế không double-spend.
3. **Đếm/nhân bản eventually consistent:** giảm độ trễ và cải thiện hoạt động độc lập theo vùng, nhưng cho phép vượt hạn mức trong khoảng đồng bộ. Phải xem sai số là một quyết định rủi ro, không coi đó là quota strict.

### Những câu hỏi kiến trúc phải trả lời

- **Hạn mức toàn cục có bắt buộc chính xác** hay có thể vượt một lượng nhỏ trong giây/phút?
- Khi mất kết nối liên vùng, dịch vụ nên **tiếp tục có hạn mức cục bộ** hay dừng các hành động rủi ro cao?
- Mỗi vùng có thể chấp nhận bao nhiêu request/KDF trong lúc cô lập?
- Có thể giảm cost từ một kiểm tra tập trung bằng cách áp limiter rẻ ở edge trước không?
- Những hành động **rủi ro cao** như đặt lại mật khẩu, thử OTP hoặc thay MFA cần bảo đảm chặt hơn login thông thường không?

Không có một lựa chọn luôn thắng. **Tính nhất quán, độ trễ và khả dụng** tạo ra các đánh đổi khi có partition. Cần ghi rõ những bảo đảm được hỗ trợ và thử tình huống failover/multi-region thực tế.

## 11. Khi Redis hoặc dịch vụ quota bị lỗi: fail-open hay fail-closed?

Một lỗi khó của limiter phân tán là nó tự trở thành **phụ thuộc của đăng nhập**. Nếu kho đếm không khả dụng, có thể chọn:

| Chính sách | Hệ quả | Khi cân nhắc |
| --- | --- | --- |
| **Fail-open**: vẫn xử lý request khi limiter lỗi | Người dùng hợp lệ tiếp tục đăng nhập, nhưng attacker có thể nhận rất nhiều lượt thử | Chỉ khi rủi ro được chấp nhận, có guard khác và quan sát chặt |
| **Fail-closed**: từ chối khi không kiểm tra được quota | Bảo vệ khỏi bỏ hạn mức, nhưng sự cố limiter có thể làm dịch vụ không dùng được | Hành động nhạy cảm hoặc đòi bảo đảm chặt, có phương án hỗ trợ |
| **Conservative local fallback** | Mỗi node áp ngân sách nhỏ trong RAM khi store lỗi | Hạn chế phần nào lạm dụng nhưng **không có quota toàn cục chính xác** |
| **Degraded mode theo loại hành động** | Login thông thường có thể tiếp tục có giới hạn; reset/MFA admin bị dừng hoặc yêu cầu step-up | Chính sách rủi ro phân tầng, phải thiết kế trước sự cố |

**Không áp dụng một công tắc fail-open/fail-closed cho mọi endpoint mà không đánh giá tác động.** Ví dụ, khóa toàn bộ người dùng khỏi login vì Redis lỗi có thể tạo sự cố diện rộng, nhưng cho phép **vô hạn** lần thử OTP/reset khi Redis lỗi cũng có thể là lỗ hổng nghiêm trọng.

### Chế độ dự phòng cần giới hạn

Nếu chọn local fallback, mỗi node phải có **trần nghiêm ngặt cho RAM/bucket**, cleanup, hạn mức request và KDF concurrency. Với `N` node, tổng ngân sách fallback có thể tăng theo `N`; do đó không được tuyên bố policy toàn cục vẫn được bảo đảm khi store không còn dùng chung.

**Circuit breaker** giúp giảm số lần gọi store đang lỗi và tránh làm tình trạng nặng hơn, nhưng circuit breaker **không phải rate limiter**. Cần có telemetry và alert về thời điểm bắt đầu/kết thúc degraded mode, số request được tiếp tục hoặc từ chối trong chế độ này.

### Redis failover và mất ghi gần đây

Redis atomic script có thể bảo đảm tính nhất quán **trong quá trình thực thi trên một primary**, nhưng với replication bất đồng bộ, một phần các ghi bộ đếm mới có thể chưa đến replica khi failover. Sau chuyển primary, bộ đếm có thể **lùi về trạng thái cũ** và cấp thêm ngân sách. Đây là rủi ro khác với race ở `GET/SET`.

Cơ chế xác nhận ghi, durable storage hoặc replication phù hợp có thể giảm rủi ro, nhưng thường đi kèm chi phí/độ trễ. Đối với yêu cầu bảo mật rất nghiêm ngặt, có thể cần dịch vụ quota với **consistency model mạnh hơn**, thay vì hứa Redis async replication bảo đảm không vượt hạn mức trong mọi sự cố.

## 12. Bảo vệ chính phép password KDF trước khi quá tải

**Phân biệt hai lớp bảo vệ:** khi tạo password hash mới, salt riêng phải được sinh bằng **CSPRNG** (bộ sinh số giả ngẫu nhiên an toàn cho mật mã); khi xác minh, thư viện dùng salt và cost đã lưu. Salt và KDF làm khó đoán hash bị lộ **ngoại tuyến**, còn rate limiting và admission control bảo vệ endpoint **trực tuyến**. Không thay salt bằng IP, identifier hoặc thông tin rate-limit bucket.

Rate limit theo phút không đủ khi mỗi phép xác minh tốn hàng chục MiB RAM và nhiều lượt CPU. Giả sử một instance được cấu hình Argon2id với vùng làm việc **64 MiB mỗi phép hash**. Nếu cho phép 100 verify chạy đồng thời, riêng vùng làm việc lý thuyết đã gần **6,25 GiB**:

\[
100 \times 64\ \mathrm{MiB}=6400\ \mathrm{MiB}\approx6{,}25\ \mathrm{GiB}.
\]

Con số trên **chưa tính** bộ nhớ ứng dụng, runtime, worker, OS và overhead của thuật toán/thư viện. Điều cần kiểm soát là **số phép KDF thực sự đang chạy tại cùng thời điểm**, không chỉ số request/minute.

### Tầng admission control trước KDF

```text
HTTP request
    |
    v
Validate shape/body size + trusted client metadata
    |
    v
Distributed rate-limit decision
    |
    v
Acquire bounded KDF slot / semaphore
    |
    +-- không còn slot / queue quá dài -> từ chối có kiểm soát
    |
    v
Load password record, verify bằng đúng KDF và metadata đã lưu
    |
    v
Release slot trong finally, thực hiện MFA/risk/session theo chính sách
```

Trong thực tế, các bước lookup record và rate limit theo identifier có thể xen kẽ; cần thiết kế để **không tiết lộ sự tồn tại tài khoản** qua status, body hoặc timing. Dù thứ tự cụ thể ra sao, endpoint phải có bảo vệ **trước khi chạy KDF nặng** và có trần số phép verify đồng thời.

### Công việc KDF không phải mọi request đều như nhau

- **Argon2id**: có `memory_cost`, `time_cost` và `parallelism`; chi phí RAM tăng theo cấu hình, phải đo concurrency.
- **scrypt**: bộ nhớ/tính toán theo `N, r, p`; cần kiểm tra giới hạn để tránh cấp phát quá mức.
- **bcrypt**: `cost` tăng công việc CPU xấp xỉ theo lũy thừa hai; một số phiên bản có giới hạn **72 byte** đầu vào.
- **PBKDF2**: `iterations` tăng công việc PRF/HMAC; thường chủ yếu dựa trên tính toán.

Khi có các bản ghi legacy với cost khác nhau, **rate limit request đơn thuần không dự đoán được tổng công việc**. Có thể cân nhắc ngân sách “cost unit” theo loại tác vụ **được server tính** cùng với trần CPU/RAM thực tế, nhưng không để client truyền chi phí hoặc buộc endpoint chạy KDF quá đắt để có thể đo/giới hạn sau đó.

**Đừng giảm cost KDF đến mức không đủ bảo vệ hash chỉ vì login dễ bị spam.** Cần giải quyết kiến trúc giới hạn truy cập, năng lực máy chủ và chính sách bảo vệ dữ liệu ở cả hai hướng.

## 13. Rate limit và account enumeration: sự nhất quán rất quan trọng

Một hạn mức theo identifier có thể làm lộ tài khoản nếu policy xử lý khác:

```text
Identifier không tồn tại: không tạo bucket -> luôn lỗi login chung
Identifier tồn tại: sau vài lần thử -> 429 + Retry-After
```

Kẻ tấn công có thể lặp request rồi suy ra identifier nào tồn tại **dù mật khẩu sai**.

### Cách giảm lộ thông tin

1. Tạo khóa identifier từ **chuỗi đầu vào đã chuẩn hóa** theo cùng quy tắc, không phụ thuộc vào việc lookup có thành công.
2. Đảm bảo những trường hợp thông tin xác thực thất bại được che giấu có **lớp phản hồi công khai tương thích**: status, code, header, redirect và thông điệp không tùy tiện lộ account state.
3. Đặt hạn mức rate limit theo **client/source** và hành vi để tránh chỉ một tài khoản có thật mới kích hoạt limiter.
4. Đánh giá sự khác biệt thời gian do một tài khoản không tồn tại có thể không chạy KDF; có thể cân nhắc dummy verifier ở những bối cảnh phù hợp, nhưng phải giới hạn concurrency và bảo vệ DoS.
5. Theo dõi **account lockout abuse**: kẻ tấn công có thể cố tình đẩy bucket của nạn nhân đến giới hạn. Cân nhắc backoff/step-up/cơ chế hỗ trợ thay vì khóa cứng kéo dài theo mọi nguồn.
6. Không trả các thông tin như **“tài khoản X còn 2 lượt thử”** trước khi xác thực đầy đủ, vì đây là dữ liệu trạng thái tài khoản.

Rate limiter có thể trả `429 Too Many Requests` cho request **bị giới hạn theo một policy công khai**. Điều quan trọng là **điều kiện tạo 429 không phụ thuộc vào một bí mật cần bảo vệ**. Nếu chọn chính sách 429 khác nhau cho các endpoint, cần thiết kế và kiểm thử như một **hợp đồng API**.

## 14. HTTP response, Retry-After và trải nghiệm người dùng

Khi một request bị giới hạn, HTTP `429 Too Many Requests` là lựa chọn phù hợp trong nhiều API. Có thể trả header `Retry-After` với thời gian ước lượng, ví dụ:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Cache-Control: no-store
Retry-After: 30

{
  "code": "TRY_AGAIN_LATER",
  "message": "Có quá nhiều yêu cầu. Vui lòng thử lại sau."
}
```

**Giới hạn của ví dụ:**

- `Retry-After: 30` chỉ là **con số minh họa**, không phải hứa server sẽ nhận yêu cầu sau đúng 30 giây. Một số limiter tính theo cửa sổ hoặc token bucket cho giá trị tối thiểu; lưu lượng từ cùng tác nhân tiếp tục có thể làm trạng thái thay đổi.
- Không tiết lộ số lượt thử còn lại của một **tài khoản cụ thể** nếu người gửi chưa có quyền biết.
- Với request sai mật khẩu nhưng chưa đạt hạn mức, trả lỗi xác thực chung theo giao thức; với rate limit kích hoạt, phản hồi phải không tạo account-existence oracle.
- Client không nên tự retry password login hàng loạt khi gặp 429. Cần tôn trọng backoff, hỗ trợ người dùng kiểm tra thông tin và sử dụng kênh khôi phục an toàn.
- Trong môi trường có gateway/CDN và auth service cùng giới hạn, cần tránh header mâu thuẫn hoặc client hiểu nhầm ai là bên cấp quyền retry.

Người dùng hợp lệ trên mạng dùng chung có thể bị giới hạn do người khác. Giao diện nên đưa ra hướng xử lý rõ ràng, không khiến họ liên tục bấm thử lại; hỗ trợ phương thức xác thực ít phụ thuộc mật khẩu như **passkey/WebAuthn**, thiết kế exception có kiểm soát và giám sát false positive.

## 15. Chính sách hạn mức mẫu cho luồng xác thực

Một bảng chính sách **minh họa** có thể như sau. **Không áp nguyên những con số này vào production**: phải đo theo lưu lượng, độ nhạy hệ thống, tải KDF và khả năng người dùng ở sau NAT.

| Điểm vào | Hạn mức/thành phần minh họa | Mục tiêu | Cảnh báo |
| --- | --- | --- | --- |
| `POST /login` | Token bucket theo nguồn, bucket theo identifier và cặp nguồn-identifier | Chống brute force, stuffing | Tránh khóa nạn nhân theo identifier; chống enumeration |
| `POST /forgot-password` | Cooldown theo identifier + ngân sách email/SMS theo nguồn/kênh | Giảm spam và chi phí gửi | Phản hồi trung tính có/không có tài khoản |
| `POST /reset-password` | Hạn mức submit theo nguồn và token-flow, TTL và token dùng một lần | Giảm spam/replay và bảo vệ DB/KDF | Không ghi raw token vào key/log, tiêu thụ atomically |
| `POST /mfa/verify` | Giới hạn lượt thử cho challenge và nguồn, timeout ngắn | Chống đoán OTP | Không dùng IP làm kiểm soát duy nhất; chặn token reuse |
| `POST /register` | Quota theo nguồn, hành vi và delivery | Chống tạo tài khoản/ gửi mail tự động | Không gây lộ email tồn tại qua phản hồi |
| `POST /credential/change` | Reauthentication/step-up + số lượt thấp theo phiên và tài khoản | Bảo vệ thay đổi nhạy cảm | Một phiên hợp lệ không được có quyền thay đổi không giới hạn |

**Ví dụ định lượng chỉ để luyện thiết kế:** một bucket token theo nguồn có `B=20` và nạp `r=1/3` token/giây (trung bình 20/phút) vẫn có thể cho burst 20 request tức thì khi đầy. Nếu KDF worker pool chỉ có 8 slot, hệ thống vẫn phải **xếp hàng có trần hoặc từ chối** phần vượt, vì budget tốc độ và concurrency là hai thứ khác nhau.

Để bảo vệ khỏi **password spraying**, chỉ có bucket per-account không đủ: mỗi tài khoản chỉ bị thử một lần nhưng bot có thể thử hàng nghìn tài khoản. Cần thêm các tín hiệu ở nguồn, route, tenant và hành vi phân tán. Ngược lại, chỉ bucket IP sẽ thiếu tác dụng với **botnet** và gây chặn nhầm mạng chia sẻ.

## 16. Vận hành, quan sát và cảnh báo

Một rate limiter phân tán cần **observability** để biết có đang bảo vệ hệ thống hay làm hại người dùng hợp lệ.

### Metrics nên có

| Metric | Ý nghĩa |
| --- | --- |
| `rate_limit_decision_total{route,dimension,outcome}` | Số request được nhận/bị chặn, tách theo chiều hạn mức |
| `rate_limit_store_latency_ms` | p50/p95/p99 cho quyết định limiter, theo vùng/node |
| `rate_limit_store_errors_total` | Redis/store lỗi, timeout, retry, failover |
| `rate_limit_degraded_mode_active` | Có đang chạy local fallback/fail-open/fail-closed không |
| `rate_limit_active_bucket_count` | Số bucket đang lưu và nguy cơ tăng bộ nhớ theo cardinality |
| `kdf_inflight` và `kdf_queue_depth` | Số phép KDF đang chạy/chờ |
| `kdf_verify_latency_ms` và `kdf_resource_errors_total` | Tải thực của Argon2id/bcrypt/scrypt/PBKDF2 |
| `auth_success_failure_ratio` | Biến động đăng nhập hợp lệ/thất bại theo cohort phù hợp |
| `rate_limit_false_positive_signals` | Phàn nàn/hỗ trợ hoặc tỷ lệ bị chặn của nhóm hợp lệ |

**Không gắn username/email/token/IP nguyên văn vào label của metrics.** Điều đó làm bùng nổ số lượng chuỗi thời gian (*high cardinality*) và có thể lộ dữ liệu cá nhân trong dashboard. Dùng route, loại chính sách, zone, kết quả và những nhãn ít biến động; khi cần điều tra một sự kiện, dùng request/correlation ID được phân quyền và log đã lọc secret.

### Alert có ích

- Tỷ lệ `deny` tăng mạnh theo route hoặc vùng, nhất là khi đi kèm dấu hiệu credential stuffing.
- Redis/store tăng độ trễ hoặc lỗi, nhiều node đồng thời chuyển degraded mode.
- KDF queue kéo dài, RAM vượt ngân sách, p95/p99 login tăng đột biến.
- Bộ đếm/bucket cardinality tăng bất thường do một tác nhân sinh identifier ngẫu nhiên.
- Tỷ lệ account lockout/cooldown hoặc ticket hỗ trợ tăng sau thay đổi policy.
- Bất đồng vùng hoặc hoạt động failover khiến hạn mức thực tế thay đổi.

**Không dùng một lượng request bị từ chối làm bằng chứng chắc chắn có tấn công.** Một đợt login hợp lệ do phát hành ứng dụng, sự cố mạng gây retry hoặc mạng trường học dùng chung IP có thể tạo mẫu tương tự. Cần phân tích nhiều tín hiệu và cân nhắc khả năng false positive.

## 17. Bảo vệ kho rate-limit khỏi abuse và rò dữ liệu

Kho đếm có thể bị lạm dụng dù không chứa password hash:

1. **Key-space explosion:** kẻ tấn công gửi hàng triệu identifier ngẫu nhiên, khiến ứng dụng tạo hàng triệu bucket. Cần TTL, giới hạn độ dài/định dạng input, hạn mức nguồn trước khi tạo bucket, budget bộ nhớ và giám sát cardinality.
2. **Memory pressure:** mỗi bucket giữ timestamp/counter; script gia hạn TTL liên tục có thể khiến dữ liệu tích lũy. Cần eviction policy được đánh giá, quota và cách dọn an toàn.
3. **Key injection / collision:** bucket key phải có prefix/namespace, chuẩn hóa nhất quán, cấu trúc không mơ hồ và HMAC nếu identifier nhạy cảm. Không dùng raw input chưa kiểm tra làm một đoạn key có thể đụng namespace khác.
4. **Unauthorized reset:** một service sai quyền có thể xóa bucket hoặc giảm count để bỏ giới hạn. Cần Redis ACL, phân quyền service, TLS và audit thay đổi cấu hình.
5. **Shared Redis với dữ liệu trọng yếu:** rate limiter có tải cao có thể ảnh hưởng cache/session/queue khác nếu dùng chung tài nguyên không kiểm soát.
6. **Log dữ liệu nhạy cảm:** không ghi mật khẩu ứng viên, raw reset token, OTP, session token trong key, log, tracing hoặc telemetry; giới hạn PII.
7. **Clock skew hoặc time manipulation:** nhiều node tự tính cửa sổ theo clock riêng có thể bất đồng. Nếu dùng thời gian Redis, cần kiểm tra ảnh hưởng failover và đồng hồ của store.

### Key design minh họa

```text
rl:v1:login:ip:<source-key>
rl:v1:login:identifier:<hmac-normalized-id>
rl:v1:login:source-identifier:<hmac-composite>
rl:v1:forgot:identifier:<hmac-normalized-id>
rl:v1:mfa:challenge:<server-side-challenge-ref>
```

Mọi giá trị trong dấu `<...>` chỉ là placeholder. Đối với Redis Cluster, việc dùng hash tag như `{tenant}` để gom key vào một slot cần thiết kế thận trọng: gom quá nhiều key có thể tạo **hot shard**, còn hash tag do client điều khiển có thể gây phân bố sai. Không nhúng token bí mật trong key dù key có TTL.

## 18. Kiểm thử phân tán: phải thử tình huống race và failover

Một limiter chỉ được kiểm tra bằng một client gọi tuần tự trên một máy không đủ để chứng minh nó hoạt động khi load balancer trải request lên nhiều instance.

| Tình huống kiểm thử | Kỳ vọng |
| --- | --- |
| 100 request đồng thời trên nhiều node cho một bucket nhỏ | Số admit phù hợp quota và burst policy, không vượt do read-modify-write race |
| Autoscale từ 2 lên 8 replicas | Hạn mức **toàn dịch vụ** không vô tình tăng theo số replicas |
| Restart một instance | Không đặt lại bucket chung trong store |
| Request sát ranh giới fixed window | Hiểu và chấp nhận/điều chỉnh burst ranh giới |
| IP qua trusted proxy | Header client giả mạo không thể tự đổi bucket nguồn |
| Nhiều user qua một IP NAT | Đánh giá false positive; chính sách không khóa toàn bộ người hợp lệ |
| Một user bị botnet từ nhiều IP thử | Limiter theo identifier vẫn hỗ trợ giảm brute force |
| Spraying trên nhiều identifier | Limiter nguồn/tenant/hành vi phát hiện, không chỉ per-account |
| Hàng triệu identifier không tồn tại | Không bùng nổ bộ nhớ, account enumeration không phát sinh từ quota |
| Redis timeout/mất kết nối | Chạy đúng fail-open/closed/fallback đã định, có alert |
| Redis failover khi ghi bộ đếm | Đo khả năng mất recent writes và vượt hạn mức |
| Chuyển giữa hai vùng | Phù hợp guarantee global quota hoặc sai số cho phép |
| KDF worker pool hết slot | Từ chối/xếp hàng có giới hạn; không OOM hoặc tạo queue vô hạn |
| Luồng reset/MFA/OTP bị spam | Có quota riêng, không dùng chung bucket sai mục đích |
| Tài khoản có thật và không có thật | HTTP status/header/body/timing không tạo account enumeration ngoài chính sách |
| Retried request sau timeout | Không vô tình cấp thêm quota hoặc double-charge trái semantics đã định |

### Phân biệt “strict” và “best effort” trong bài kiểm thử

Nếu định nghĩa policy **strict: tối đa 10 admit cho một key trên một store primary trong một khoảng nhất định**, test concurrency phải xác minh **không có lần thứ 11** trong điều kiện mô hình đảm bảo. Nếu policy là **eventually consistent across regions**, test cần báo **mức vượt tối đa hoặc phân phối vượt hạn mức** được chấp nhận, thay vì coi mọi kết quả là tuyệt đối chính xác.

Kiểm thử gồm cả **độ trễ**, vì một dịch vụ quota tập trung có thể đáp ứng tính nhất quán tốt nhưng làm login chậm hoặc sụp khi lượng request cao. Chính sách tốt phải cân bằng **ngăn lạm dụng, tính sẵn sàng và trải nghiệm người dùng hợp lệ**.

## 19. Tình huống thực hành: tăng replica làm brute force tăng gấp bốn

**Bối cảnh:** một dịch vụ web dùng Argon2id, salt riêng từng tài khoản. Trước đây hệ thống có hai auth node; mỗi node dùng một counter trong RAM: tối đa 5 lần đăng nhập sai mỗi phút cho một identifier. Sau khi autoscale lên tám node, đội vận hành thấy nhiều tài khoản bị thử mật khẩu liên tục, trong khi dashboard mỗi node vẫn báo “không vượt 5/phút”.

Đội bảo mật cũng phát hiện:

- Người dùng cùng mạng văn phòng thỉnh thoảng bị chặn do hạn mức IP thấp.
- Bot có thể đổi IP nên hạn mức IP không ngăn được password spraying.
- Khi Redis gặp lỗi, ứng dụng tự bỏ qua limiter và vẫn chạy Argon2id.
- Mỗi verify dùng khoảng 64 MiB vùng làm việc; worker pool không có giới hạn đồng thời rõ ràng.
- Một endpoint mobile cũ bỏ qua API gateway nên không chịu cùng chính sách.

### Phân tích

1. **Counter per-node:** số lượt hiệu dụng có thể tăng theo số node nhận traffic, không đáp ứng hạn mức identifier toàn dịch vụ.
2. **Chỉ chặn IP:** không chống tốt botnet/phun mật khẩu nhiều tài khoản và gây ảnh hưởng NAT.
3. **Fail-open vô hạn:** store gặp sự cố thì lớp bảo vệ trực tuyến biến mất đúng lúc hạ tầng có thể đã yếu.
4. **Không có KDF admission:** dù limiter hoạt động, burst đồng thời có thể làm cạn RAM của các phép Argon2id.
5. **Bypass gateway:** chính sách ở edge không bảo vệ đường truy cập khác vào cùng thao tác xác thực.

### Kế hoạch khắc phục

**Bước 1 — Xác định ngân sách:** thiết kế chính sách theo nhiều chiều nguồn, identifier, cặp nguồn-identifier và route; các con số được benchmark, có cơ chế hỗ trợ mạng dùng chung.

**Bước 2 — Thống nhất state:** chuyển bucket cần chia sẻ sang một store/dịch vụ có atomic decision; xác định consistency guarantee và TTL. Với multi-region, chọn central quota, chia ngân sách vùng hoặc eventual consistency có sai số công khai trong thiết kế.

**Bước 3 — Kiểm soát tài nguyên:** đặt trần số Argon2id in-flight, queue có giới hạn, rate limit **trước KDF**, và theo dõi RAM/CPU/p95.

**Bước 4 — Hoàn thiện entry points:** login web/mobile/API nội bộ được phép truy cập từ Internet đều đi qua một lớp bảo vệ tương đương; header nguồn lấy từ trusted proxy, không tin giá trị client tự gửi.

**Bước 5 — Xử lý lỗi store:** xác định fail policy cho login và recovery/MFA, dùng local fallback bảo thủ nếu phù hợp, alert khi degraded mode và thử failover.

**Bước 6 — Kiểm thử và triển khai dần:** load test request đồng thời, xác minh không có race, kiểm tra false positive của người dùng NAT, đo tác động lên đăng nhập hợp lệ và mở rộng canary trước khi tăng phạm vi.

### Câu hỏi thảo luận

- Nếu tăng từ hai lên tám node mà vẫn giữ limiter in-memory 5 lần/phút/node, hạn mức toàn dịch vụ có thể thay đổi ra sao? Có bảo đảm đúng bằng 40 lần/phút không?
- Tại sao việc thay limiter bằng một Redis chung chưa đủ nếu code vẫn `GET -> SET` không nguyên tử?
- Nếu áp hai bucket nguồn và identifier tuần tự, request bị chặn ở bucket thứ hai có được tính là attempt trong bucket thứ nhất không? Có chủ ý không?
- Redis failover với replication bất đồng bộ có thể làm sai quota theo hướng nào?
- Nếu hệ thống chặn request bằng 429 chỉ với identifier có thật, kẻ tấn công có thể suy ra điều gì?
- Giới hạn request/phút và giới hạn KDF in-flight giải quyết hai vấn đề tài nguyên khác nhau thế nào?

## 20. Ngộ nhận thường gặp

**“Có Redis là rate limiter tự động phân tán đúng.”** Không. Cần atomic decision, đúng khóa bucket, chính sách TTL, failover, quyền truy cập và cách điều phối nhiều hạn mức.

**“Dùng sticky session là đủ.”** Không. Client đổi IP/cookie, node fail hoặc traffic đa vùng có thể chuyển nơi xử lý; quota vẫn chưa được định nghĩa toàn cục.

**“Chỉ chặn theo IP sẽ ngăn credential stuffing.”** Không. Botnet, proxy phân tán và mạng NAT làm IP vừa dễ bị lách vừa có false positive.

**“Chỉ chặn theo account là an toàn nhất.”** Không hẳn. Bot có thể cố tình làm nạn nhân không đăng nhập được; spraying nhiều account cũng không bị chặn đủ.

**“Tăng Argon2id cost đủ mạnh thì khỏi cần rate limiting.”** Sai. Cost bảo vệ hash ngoại tuyến nhưng làm chính máy chủ tốn CPU/RAM khi bị flood trực tuyến.

**“Atomic Redis Lua nghĩa là strict quota trên toàn thế giới trong mọi sự cố.”** Sai. Atomic tại một shard/primary không tự vượt qua các giới hạn của replication/failover/partition đa vùng.

**“Trả 429 không thể làm lộ thông tin.”** Không đúng nếu trigger, header hoặc thời gian 429 khác nhau theo account existence hoặc trạng thái MFA.

**“Khi limiter lỗi, luôn fail-open để người dùng không bị ảnh hưởng.”** Không có đáp án chung. Hành động nhạy cảm có thể cần chặn hoặc degraded mode bảo thủ; phải đánh giá rủi ro và tài nguyên.

**“Rate limit càng thấp càng an toàn.”** Không nhất thiết. Người dùng mạng chia sẻ, thiết bị đổi IP hoặc người quên mật khẩu dễ bị chặn; kẻ tấn công có thể gây DoS bằng cách đẩy bucket nạn nhân tới hạn mức.

**“Metrics nên gắn email đầy đủ để dễ xem dashboard.”** Không nên. Điều này tăng cardinality và dữ liệu cá nhân, trong khi đa số thống kê chỉ cần route, vùng, loại policy và outcome.

**“Rate limiter dùng để chống dò đoán hash bị lộ.”** Không. Khi attacker chạy offline, họ không gửi request vào dịch vụ; cần salt, KDF chuyên dụng và mật khẩu khó đoán.

## 21. Checklist triển khai và câu hỏi tự kiểm tra

### Checklist rate limit phân tán

- [ ] Chính sách đã định nghĩa **hạn mức trên toàn dịch vụ** hay per-region/per-node, đơn vị, burst và mức sai số được chấp nhận?
- [ ] Tất cả auth replicas và các entry point web/mobile/API cùng thao tác đều chịu chính sách cần thiết?
- [ ] Bucket theo **IP/source + identifier + cặp nguồn-identifier + route** phù hợp từng threat model, không chỉ một tín hiệu?
- [ ] Identifier được chuẩn hóa nhất quán và tạo khóa không lộ PII (ví dụ HMAC), kể cả với tài khoản không tồn tại?
- [ ] Xác minh nguồn IP qua **trusted proxy**, không tin `X-Forwarded-For` tùy ý; đã xét NAT/IPv6/botnet?
- [ ] Thuật toán fixed/sliding/token bucket/GCRA được chọn phù hợp burst/chi phí, có mô tả semantics?
- [ ] Check-and-update cho mỗi bucket **nguyên tử**; multi-key có policy rõ về all-or-nothing hoặc partial charge?
- [ ] Redis Cluster/hash slot, replication, failover và multi-region consistency được hiểu và thử tải?
- [ ] Có TTL và giới hạn cardinality/bộ nhớ để tránh key-space explosion?
- [ ] Có chính sách **store outage/degraded mode** theo loại hành động, không tự fail-open vô hạn?
- [ ] Limit được áp trước KDF và có **trần KDF in-flight**, hàng đợi có giới hạn, theo dõi CPU/RAM?
- [ ] HTTP 429/Retry-After và lỗi login được thiết kế để tránh account enumeration, có UX hỗ trợ người hợp lệ?
- [ ] Có rate limit riêng cho reset password, token/OTP, MFA, registration và admin credential changes?
- [ ] Telemetry không ghi mật khẩu, reset token, OTP hay username/email làm metrics label; log có phân quyền và retention?
- [ ] Đã kiểm thử concurrency, multi-node, autoscale, restart, failover, partition, IP spoof, NAT, IPv6, spraying, DoS và false positive?
- [ ] Rate limit đi cùng **KDF + salt riêng + mật khẩu mạnh/duy nhất + MFA/passkey**, không được coi là lớp bảo vệ duy nhất?

### Câu hỏi tự kiểm tra

1. Một limiter 10 request/phút chạy riêng trên sáu replicas sẽ có sai lệch nào so với limiter 10 request/phút toàn dịch vụ?
2. Tại sao `GET -> kiểm tra -> SET` trên Redis có thể cho nhiều request cùng vượt một bucket?
3. Fixed window cho phép burst bất thường ở ranh giới hai cửa sổ như thế nào?
4. Trong token bucket, `capacity` và `refill rate` ảnh hưởng khác nhau ra sao đến burst và tốc độ duy trì?
5. Vì sao cần kết hợp hạn mức theo nguồn và identifier để giảm cả brute force một tài khoản lẫn password spraying?
6. Nếu account không tồn tại không có bucket nhưng account có thật bị 429 sau vài lượt, điều gì có thể bị lộ?
7. Tại sao `X-Forwarded-For` không tự đáng tin, và NAT/IPv6 gây khó khăn gì cho limiter IP?
8. Khi nhiều vùng dùng Redis riêng với replication bất đồng bộ, có thể bảo đảm global quota nghiêm ngặt trong mọi partition không?
9. Fail-open, fail-closed và local fallback khác nhau thế nào khi dịch vụ quota không khả dụng?
10. Một Argon2id verify sử dụng 64 MiB vùng làm việc; 100 verify đồng thời cần tối thiểu bao nhiêu MiB vùng làm việc, chưa tính overhead?
11. Vì sao cần giới hạn **KDF in-flight** dù đã có rate limit theo phút?
12. Trong multi-key limiter, nếu bucket IP bị trừ trước nhưng bucket identifier hết hạn mức, chính sách nên giải thích việc trừ dở ra sao?
13. Rate limiting có giúp kẻ tấn công **ngoại tuyến** sau khi đánh cắp bảng password hash phải giảm số lượt thử không? Lớp bảo vệ nào xử lý việc đó?
14. Bạn sẽ đo những chỉ số nào để biết limiter đang có tác dụng mà không làm người dùng trên mạng chia sẻ bị chặn nhầm?

**Ghi nhớ:** rate limit phân tán phải **có chính sách hạn mức rõ, trạng thái chia sẻ hoặc phân bổ có chủ ý, cập nhật nguyên tử, khóa tác nhân đúng, xử lý lỗi và đo sai số khi nhiều node/vùng cùng hoạt động**. Với đăng nhập, cần nhiều chiều hạn mức, chống account enumeration và **trần KDF đồng thời** để không biến Argon2id/scrypt/bcrypt/PBKDF2 thành tác nhân làm cạn tài nguyên. Hạn mức trực tuyến là lớp bổ sung cho password KDF có salt riêng, mật khẩu mạnh/duy nhất, MFA/passkey và quy trình khôi phục tài khoản an toàn.
