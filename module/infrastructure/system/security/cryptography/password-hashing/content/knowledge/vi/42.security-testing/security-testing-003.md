# Test rate limiting cho password hashing: xác minh giới hạn, tính công bằng và khả năng chịu tải

> **Chương:** Kiểm thử bảo mật
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — nắm cách lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.
>
> **Mục tiêu:** Thiết kế và thực hiện kiểm thử bảo mật cho rate limiting trên các luồng có thể kích hoạt password KDF. Xác minh giới hạn theo IP, định danh, tenant và toàn dịch vụ; thuật toán token bucket/sliding window; tính nguyên tử khi chạy nhiều instance; xử lý trusted proxy, IPv6, Redis failover, clock và overload; bảo đảm request bị chặn trước KDF, không tạo account-lockout DoS và không làm lộ sự tồn tại của tài khoản.

## 1. Vì sao cần test rate limiting cho password hashing?

Password hashing được thiết kế để tốn tài nguyên. Một lần verify Argon2id có thể dùng nhiều RAM và CPU; scrypt cũng memory-hard; bcrypt và PBKDF2 chủ yếu tạo tải CPU theo cost/iterations. Vì vậy, endpoint xác thực cho phép người chưa đăng nhập kích hoạt KDF không giới hạn có thể bị lợi dụng để gây **Denial of Service (DoS)**.

Rate limiting là một lớp kiểm soát số request hoặc số công việc được chấp nhận trong một khoảng thời gian. Nó giúp giảm brute force, password spraying, credential stuffing và lạm dụng signup/reset. Tuy nhiên, chỉ thêm một middleware rate limit không đủ. Cần chứng minh:

- Request bị giới hạn **trước khi** gọi KDF.
- Nhiều API instance cùng tuân thủ một quota được định nghĩa.
- Một attacker đổi IP hoặc username không thể né mọi lớp bảo vệ.
- Một người dùng hợp lệ sau NAT không bị khóa oan bởi quota quá thấp.
- Redis hoặc limiter backend lỗi không khiến toàn bộ giới hạn biến mất.
- Response không tiết lộ account có tồn tại hay không.
- Rate limit không thay thế KDF memory budget, semaphore và bounded queue.
- Đường signup, password change, reset, recovery và rehash cũng được kiểm soát.

**Mục đích của bài test** là xác minh hành vi và bất biến bảo mật của limiter trong điều kiện bình thường, đồng thời khi có concurrency, phân tán và lỗi dependency. Không thực hiện flood test trên production nếu chưa có kế hoạch được phê duyệt, blast-radius giới hạn và runbook dừng thử nghiệm.

## 2. Threat model: attacker có thể làm gì?

Trước khi viết test, cần xác định nguồn request, tài nguyên bị tiêu thụ và hành vi cần ngăn.

| Kiểu tấn công | Hành vi | Tài nguyên/rủi ro |
| --- | --- | --- |
| **Online brute force** | Thử nhiều password cho một account. | Verify KDF, lockout nạn nhân. |
| **Password spraying** | Thử một số password phổ biến trên nhiều account. | Né quota chỉ theo account. |
| **Credential stuffing** | Thử cặp username/password từ nguồn rò rỉ. | KDF, account takeover. |
| **Distributed guessing** | Phân tán request qua nhiều IP/proxy. | Né per-IP limiter. |
| **Random-identifier flood** | Gửi username/email ngẫu nhiên để kích hoạt dummy KDF. | CPU/RAM dù account không tồn tại. |
| **Signup/reset abuse** | Gửi nhiều yêu cầu tạo tài khoản hoặc reset. | Hash mới, email/SMS, database và queue. |
| **KDF parameter abuse** | Khai thác record có cost bất thường hoặc parser yếu. | Memory/CPU exhaustion. |
| **Retry amplification** | Gateway/client retry khi backend chậm. | Một hành động tạo nhiều lần KDF. |
| **Lockout DoS** | Cố ý làm account mục tiêu bị khóa. | Người dùng thật không đăng nhập được. |
| **Noisy neighbor** | Một tenant/route chiếm phần lớn capacity. | Tenant khác bị từ chối dịch vụ. |

Rate limiting chủ yếu kiểm soát **lưu lượng trực tuyến**. Nó không làm password hash an toàn hơn trước một bản sao database bị đánh cắp; chống dò đoán ngoại tuyến vẫn phụ thuộc vào Argon2id/scrypt/bcrypt/PBKDF2, salt riêng, tham số đủ mạnh và bảo vệ pepper nếu sử dụng.

### Security invariants cần kiểm chứng

1. Không request nào vượt limiter được gọi KDF trước khi qua admission control.
2. Một request bị từ chối chỉ tiêu thụ tài nguyên rẻ, có giới hạn; không bị xếp vào queue KDF vô hạn.
3. Một quota phân tán được áp dụng nhất quán theo đúng semantics đã công bố.
4. Request thành công cũng tiêu thụ quota KDF vì nó vẫn sử dụng CPU/RAM.
5. Account không tồn tại vẫn bị áp dụng policy phù hợp, đặc biệt nếu dùng dummy verification.
6. Limiter không tạo lockout vĩnh viễn mà attacker có thể kích hoạt từ xa.
7. Khi limiter backend lỗi, hệ thống đi vào mode suy giảm có giới hạn hoặc fail closed theo policy; không âm thầm bypass mọi bảo vệ.
8. Mọi response public không tiết lộ account existence hoặc trạng thái nội bộ.
9. Thông tin định danh trong limiter key/metrics/log được bảo vệ.
10. Thay đổi rate-limit policy không làm thay đổi KDF cost hay hạ cấp password storage.

## 3. Xác định điểm đo và thứ tự xử lý request

Test phải phân biệt **HTTP request**, **rate-limit decision**, **KDF invocation** và **login flow**. Một request bị throttle không phải là một lần verify thất bại.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Giới hạn body / validate cấu trúc rẻ"]
    B --> C["Xác định client IP từ trusted proxy"]
    C --> D["Canonicalize identifier"]
    D --> E["IP + identifier + global limiter"]
    E -->|"Denied"| R["Trả response theo policy; chưa gọi KDF"]
    E -->|"Allowed"| F["Load credential / kiểm tra record"]
    F --> G["Guard scheme và cost"]
    G --> H["KDF semaphore + bounded queue"]
    H -->|"No capacity"| Q["Từ chối có kiểm soát; chưa chạy KDF"]
    H -->|"Capacity available"| K["Argon2id / bcrypt / scrypt / PBKDF2"]
    K --> L["Account state + MFA + revision/session"]
    L --> M["Kết quả login"]
~~~

Một số kiến trúc cần lookup credential trước khi chọn verifier; điều đó không có nghĩa KDF phải chạy trước limiter. Đặt các kiểm tra rẻ, global/per-IP admission phù hợp trước lookup, rồi guard record và lấy KDF slot trước khi chạy thuật toán.

### Các điểm cần instrument

- **rate_limit_decision:** allow, deny, degraded, backend_error.
- **rate_limit_key_class:** ip, identifier, tenant, global; không ghi key thật.
- **kdf_invocation:** số lần verify/hash-new/rehash thực sự bắt đầu.
- **kdf_capacity_reject:** request không lấy được slot.
- **kdf_queue_wait:** thời gian chờ slot.
- **login_terminal_outcome:** kết quả cuối của flow.
- **dummy_verify_invocation:** nếu dùng dummy KDF cho account không tồn tại.
- **rate_limit_backend_error:** Redis hoặc limiter provider không đáp ứng.

Test cần chứng minh rằng request bị từ chối ở bước E **không làm tăng KDF invocation**. Request qua limiter nhưng bị parameter guard hoặc semaphore từ chối cũng không được ghi nhận là KDF đã chạy.

## 4. Các thuật toán rate limiting cần phân biệt

### Fixed window counter

Chia thời gian thành các cửa sổ cố định, ví dụ mỗi phút. Một key có counter và TTL cho cửa sổ đó.

**Ưu điểm:** đơn giản, dễ hiểu và dễ triển khai.

**Nhược điểm:** có thể tạo burst ở ranh giới hai cửa sổ. Attacker gửi gần hết quota ở giây cuối rồi tiếp tục ở giây đầu cửa sổ kế tiếp, khiến lưu lượng tức thời gần gấp đôi giới hạn danh nghĩa.

### Sliding window log

Lưu timestamp từng request trong một khoảng trượt; loại bỏ entry quá hạn rồi đếm số entry còn lại.

**Ưu điểm:** giới hạn chính xác hơn theo khoảng thời gian trượt.

**Nhược điểm:** tốn storage/operations hơn khi có nhiều request; cần atomic update và TTL/cleanup đúng.

### Sliding window counter

Kết hợp counter của cửa sổ hiện tại và cửa sổ trước, ước lượng số request trong cửa sổ trượt.

**Ưu điểm:** ít state hơn sliding log, giảm burst ở boundary.

**Nhược điểm:** là phép xấp xỉ; cần test công thức và semantics ở ranh giới.

### Token bucket

Bucket có capacity \(B\), refill rate \(r\) token/giây. Mỗi request tiêu thụ một hoặc nhiều token. Token có thể tích lũy tới capacity, cho phép burst hữu hạn.

\[
T_{\text{new}} = \min(B,\ T_{\text{old}} + r \cdot \Delta t)
\]

Request được cho phép khi số token hiện có đủ cho cost của nó; sau đó trừ token tương ứng.

**Ưu điểm:** kiểm soát tốc độ trung bình và cho burst có giới hạn.

**Nhược điểm:** cần xử lý clock, concurrent updates và state expiry chính xác.

### Leaky bucket / queue shaping

Đưa request vào một queue được phục vụ theo tốc độ cố định. Queue có dung lượng hữu hạn; khi đầy, request bị từ chối.

**Ưu điểm:** làm phẳng burst và kiểm soát throughput.

**Nhược điểm:** queue dài gây latency; nếu không giới hạn sẽ trở thành DoS bằng backlog.

### So sánh nhanh

| Thuật toán | Burst ở boundary | State/độ phức tạp | Phù hợp |
| --- | --- | --- | --- |
| Fixed window | Có thể cao | Thấp | Quota đơn giản, ít nhạy boundary. |
| Sliding log | Thấp, chính xác theo window | Cao hơn | Endpoint nhạy cảm, lưu lượng vừa phải. |
| Sliding counter | Giảm đáng kể | Trung bình | Rate limit tổng quát. |
| Token bucket | Cho burst tối đa B | Trung bình | Kiểm soát average rate và burst. |
| Leaky bucket | Làm phẳng theo queue | Queue cần quản lý | Worker/throughput shaping. |

Không có thuật toán tốt nhất cho mọi endpoint. Cần định nghĩa **quota, burst, thời gian refill, cost mỗi operation, semantics khi backend lỗi** rồi test đúng hợp đồng đó.

## 5. Rate limit theo nhiều chiều

Một limiter chỉ theo IP dễ bị né bằng botnet; chỉ theo account dễ bị attacker phân tán; chỉ theo global có thể bị một nguồn chiếm hết capacity.

| Chiều giới hạn | Key logic | Mục tiêu | Rủi ro nếu dùng riêng |
| --- | --- | --- | --- |
| **IP** | Client IP đáng tin | Giảm nguồn request quá nhanh | NAT/proxy và botnet gây false positive/né quota. |
| **Identifier** | HMAC của normalized username/email | Giới hạn thử trên cùng định danh | Attacker đổi identifier hoặc lockout nạn nhân. |
| **Tenant** | Tenant ID lấy từ mapping tin cậy | Chống noisy neighbor | Login trước xác thực cần xác định tenant an toàn. |
| **Endpoint** | login/signup/reset/change/recovery | Tách workload và abuse policy | Không kiểm soát tổng KDF nếu thiếu global cap. |
| **Global** | Service/cluster budget | Bảo vệ tổng CPU/RAM/KDF throughput | Có thể từ chối cả user hợp lệ nếu quota quá thấp. |
| **KDF concurrency** | Local semaphore/worker pool | Bảo vệ RAM/CPU ngay trước KDF | Không thay thế rate limit dài hạn. |

### Một request có thể tiêu thụ nhiều bucket

Ví dụ login được kiểm tra theo IP, identifier và global budget. Semantics cần rõ:

- Chỉ cho phép nếu **tất cả bucket bắt buộc** đều có capacity.
- Nên kiểm tra và tiêu thụ theo cách atomic để tránh một bucket đã trừ token nhưng bucket khác từ chối.
- Nếu không thể atomic trên hạ tầng hiện tại, cần xác định partial consumption có chấp nhận được không và có cơ chế reconcile/refund an toàn hay không.
- Không để caller biết bucket nào bị từ chối nếu điều đó có thể tiết lộ account/tenant state.
- Mọi request được phép đi vào KDF phải tính vào global resource budget, kể cả password match.

## 6. Identifier key, normalization và bảo vệ riêng tư

Rate limit theo username/email cần cùng quy tắc canonicalization với đăng ký, login và recovery. Nếu cùng một định danh tạo nhiều key do khác chữ hoa/thường hoặc Unicode representation, attacker có thể né quota.

Một cách tránh lưu raw identifier trong Redis key:

~~~text
identifier_key =
    HMAC-SHA-256(limiter_secret, canonical_identifier)
~~~

Đây là pseudonymous key, không phải dữ liệu vô danh tuyệt đối. Cần bảo vệ secret, version hóa và giới hạn retention.

### Các điều cần test

- Email domain/username được chuẩn hóa theo quy tắc sản phẩm.
- Không tự xóa dấu chấm hoặc phần plus-tag theo nhà cung cấp email nếu policy không quy định.
- Unicode composed/decomposed được xử lý nhất quán.
- Case sensitivity của username được giữ đúng contract.
- HMAC key version khi rotation không làm quota reset ngoài ý muốn.
- Redis/log/metrics không chứa raw email, username, password hoặc key material.
- HMAC key không dùng một secret công khai hoặc SHA-256(identifier) đơn thuần.
- Hash key không bị client tự khai; server tự tạo từ input đã canonicalize.

Nếu đổi HMAC secret, limiter key có thể thay đổi và counter cũ không còn được nhìn thấy. Test cần mô phỏng rotation: xác định có giai đoạn đọc cả key version cũ/mới, migration state hay chấp nhận quota reset có kiểm soát. Không âm thầm bỏ qua tác động này.

## 7. Xác định IP đúng sau reverse proxy và IPv6

Nếu ứng dụng tin trực tiếp X-Forwarded-For do client gửi, attacker có thể tự đổi header mỗi request để né per-IP limit.

### Quy tắc

- Chỉ tin forwarded headers từ **proxy/load balancer nằm trong trusted proxy list**.
- Parse chain theo cấu hình proxy; không lấy tùy tiện phần tử đầu tiên do client có thể tự thêm.
- Nếu request đến trực tiếp từ nguồn không tin cậy, dùng peer address mà server quan sát được.
- Chuẩn hóa IPv4-mapped IPv6 theo policy.
- Xử lý IPv6 canonicalization nhất quán; cân nhắc prefix grouping theo threat model và ảnh hưởng người dùng chung mạng.
- Không tự lấy X-Real-IP, Forwarded hoặc X-Forwarded-For nếu chưa xác định proxy nào có quyền ghi đè.
- Không cho client chọn network prefix hoặc subnet quota.

### Test spoofing

| Request | Điều cần xác minh |
| --- | --- |
| Client gửi X-Forwarded-For giả trực tiếp tới app | Không thay đổi client IP bucket. |
| Request qua trusted proxy ghi đè header | IP bucket lấy đúng client address theo cấu hình. |
| Nhiều proxy trong chain | Chọn đúng địa chỉ theo thuật toán trusted proxy đã định nghĩa. |
| Header lặp, malformed hoặc quá dài | Reject/ignore theo policy; không crash hoặc chọn nhầm IP. |
| IPv4 và IPv4-mapped IPv6 cùng nguồn | Chuẩn hóa nhất quán theo policy. |
| IPv6 cùng prefix hoặc nhiều prefix | Behavior đúng policy, không tạo false positive bất ngờ. |
| Client đổi IP nhưng giữ identifier | Identifier limiter vẫn áp dụng. |

Không thể giải quyết mọi botnet bằng IP rate limit. Đây là một tín hiệu trong nhiều lớp, không phải identity proof.

## 8. Test token bucket bằng đồng hồ giả

Test rate limiter không nên phụ thuộc sleep thật cho từng trường hợp. Dùng clock giả để kiểm soát thời gian và tái hiện chính xác boundary/refill.

Mẫu logic Python minh họa:

~~~python
from dataclasses import dataclass


@dataclass
class Bucket:
    tokens: float
    updated_at: float


class TokenBucket:
    def __init__(self, capacity, refill_per_second, clock):
        self.capacity = capacity
        self.refill_rate = refill_per_second
        self.clock = clock
        self.state = Bucket(capacity, clock())

    def allow(self, cost=1):
        # Clock lùi không được kéo updated_at lùi theo, nếu không lần
        # nhảy thời gian kế tiếp có thể cấp dư token.
        now = max(self.clock(), self.state.updated_at)
        elapsed = now - self.state.updated_at

        available = min(
            self.capacity,
            self.state.tokens + elapsed * self.refill_rate,
        )

        if cost <= 0 or cost > self.capacity:
            return False

        if available < cost:
            self.state.tokens = available
            self.state.updated_at = now
            return False

        self.state.tokens = available - cost
        self.state.updated_at = now
        return True


class FakeClock:
    def __init__(self, start=1000.0):
        self.now = start

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds
~~~

Đây là logic minh họa cho **một bucket trong một process**, không phải implementation phân tán production. Trong thực tế, state update phải atomic khi nhiều thread/request cùng dùng; clock cần thống nhất theo backend hoặc semantics được định nghĩa.

### Test cases cơ bản

~~~python
def test_token_bucket_allows_burst_then_rejects():
    clock = FakeClock()
    limiter = TokenBucket(
        capacity=3,
        refill_per_second=1,
        clock=clock,
    )

    assert limiter.allow()
    assert limiter.allow()
    assert limiter.allow()
    assert not limiter.allow()


def test_token_bucket_refills_over_time():
    clock = FakeClock()
    limiter = TokenBucket(
        capacity=2,
        refill_per_second=1,
        clock=clock,
    )

    assert limiter.allow()
    assert limiter.allow()
    assert not limiter.allow()

    clock.advance(1.0)
    assert limiter.allow()
    assert not limiter.allow()


def test_clock_rollback_does_not_create_tokens():
    clock = FakeClock(start=100.0)
    limiter = TokenBucket(
        capacity=1,
        refill_per_second=1,
        clock=clock,
    )

    assert limiter.allow()
    clock.now = 99.0
    assert not limiter.allow()
    assert limiter.state.updated_at == 100.0

    clock.now = 101.0
    assert limiter.allow()
~~~

Trong test suite thật cần fixture clock và state riêng cho mỗi test. Thêm test cost > 1, cost <= 0, elapsed âm, refill vượt capacity, clock đứng yên, boundary chính xác và state hết hạn. Không dùng số thực tùy tiện nếu implementation production dùng integer token/microseconds; test phải phản ánh cách biểu diễn thật để tránh lỗi rounding.

## 9. Test ranh giới và semantics của quota

Ví dụ token bucket capacity 5, refill 1 token/giây:

| Thời điểm | Hành động | Kết quả kỳ vọng |
| --- | --- | --- |
| t=0 | 5 request liên tiếp | 5 allow. |
| t=0 | Request thứ 6 | Deny. |
| t=0.5 | Một request | Deny nếu refill chưa đủ 1 token. |
| t=1.0 | Một request | Allow. |
| t=5.0 | Chờ bucket refill đầy | Tối đa capacity 5, không vượt 5. |
| t=5.0 | Burst 6 request | 5 allow, 1 deny. |

Các trường hợp phải kiểm tra:

- Đúng tại boundary: token count bằng cost.
- Ngay trước/sau boundary.
- Refill không vượt capacity.
- Thời gian lùi do clock adjustment không tạo thêm token.
- Timestamp tương lai/malformed state được xử lý an toàn.
- TTL key không hết trước khi bucket refill theo semantics.
- Restart process không vô tình reset quota nếu state được kỳ vọng chia sẻ.
- Quota có burst và refill rate đúng như cấu hình.
- Request bị deny không làm token âm hoặc cập nhật timestamp sai.
- Retry-After không âm, không quá lớn và không tiết lộ identifier state.

**Fixed window** cần test boundary burst; **sliding window** cần test loại bỏ timestamp cũ đúng tại cutoff; **token bucket** cần test refill/burst; **leaky bucket** cần test queue capacity và thứ tự phục vụ.

## 10. Tính nguyên tử khi chạy nhiều instance

Giả sử hai auth instance cùng dùng quota còn một token. Nếu mỗi instance đọc state, tự quyết định allow rồi mới ghi decrement, cả hai có thể cùng cho phép request. Đây là **race condition**.

### Test concurrency

~~~text
Given:
    limiter bucket còn đúng 1 token
    instance A và B cùng kết nối shared limiter

When:
    A và B gửi request đồng thời

Expect:
    đúng một request được allow
    request còn lại bị deny
    token không âm
    không có partial update sai
~~~

Với distributed limiter, phép **read-refill-check-consume** cần được thực hiện nguyên tử, ví dụ bằng Redis Lua script, transaction/atomic primitive của backend hoặc dedicated rate-limit service.

### Redis multi-key và cluster

Nếu một quyết định cần kiểm tra IP bucket, identifier bucket và global bucket trong cùng Lua script, Redis Cluster có ràng buộc các key trong một script multi-key phải tương thích slot theo cách triển khai. Không giả định mọi key bất kỳ đều atomic qua nhiều shard.

Các hướng thiết kế có thể gồm:

- Dùng key hash tag để các bucket liên quan nằm cùng hash slot, nếu chấp nhận tập trung tải.
- Dùng limiter service có primitive multi-dimensional atomic riêng.
- Tách global admission khỏi các quota khác với semantics được tài liệu hóa.
- Chấp nhận partial consumption có kiểm soát và test chính xác tác động; không giả định rollback tự động.

**Không viết test chỉ với một instance** rồi kết luận limiter phân tán an toàn. Cần chạy ít nhất hai process/worker cùng dùng shared state và kiểm tra race, failover, restart và key expiry.

## 11. Test limiter theo IP, identifier và global cùng lúc

Một request có thể bị chặn bởi nhiều chiều. Test phải kiểm tra cả **quyết định cuối** lẫn cách tiêu thụ token.

| IP bucket | Identifier bucket | Global budget | Kết quả |
| --- | --- | --- | --- |
| Còn quota | Còn quota | Còn quota | Allow tới bước tiếp theo. |
| Hết quota | Còn quota | Còn quota | Deny; không chạy KDF. |
| Còn quota | Hết quota | Còn quota | Deny; không chạy KDF. |
| Còn quota | Còn quota | Hết quota | Deny/overload; không chạy KDF. |
| Hết quota | Hết quota | Hết quota | Deny một lần, không cập nhật partial sai. |
| Redis limiter lỗi | Không xác định | Có local/global fallback | Hành vi theo degraded policy đã định nghĩa. |

Nếu IP bucket bị từ chối, có cần consume identifier/global token hay không phải được xác định trước. Một lựa chọn là **check all rồi consume all atomically**; một lựa chọn khác là tiêu thụ một phần để chống probe. Cả hai có tradeoff, nên bài test cần xác minh semantics thực tế chứ không mặc định một cách cho mọi hệ thống.

### Test fairness

- Một IP thử nhiều identifier không vượt global KDF budget.
- Nhiều IP thử cùng một identifier vẫn gặp identifier quota.
- Một tenant không chiếm hết capacity của tenant khác.
- Người dùng sau NAT có quota đủ dùng theo chính sách.
- Background rehash không chiếm hết slot interactive login.
- Successful login vẫn tiêu thụ KDF capacity.
- Request không gọi KDF vì account không tồn tại nhưng dùng dummy hash vẫn tiêu thụ KDF budget nếu dummy verify thực sự chạy.

## 12. Rate limiting phải đặt trước KDF và đi cùng KDF budget

Rate limit theo request/giây không tự bảo đảm RAM. Một request mỗi giây có thể đủ gây áp lực nếu KDF cost cao; nhiều IP có thể cùng nằm dưới quota riêng nhưng tổng concurrency vẫn quá lớn.

### Hai lớp kiểm soát khác nhau

| Kiểm soát | Đơn vị | Bảo vệ |
| --- | --- | --- |
| **Rate limit** | Request/operation trong thời gian | Giảm tốc độ và abuse dài hạn. |
| **Concurrency semaphore** | KDF đang chạy đồng thời | Giới hạn RAM/CPU cùng lúc. |
| **Bounded queue** | Request chờ slot | Chặn backlog vô hạn. |
| **Admission budget** | Công việc được nhận vào service/cluster | Giữ throughput trong capacity. |

Ví dụ Argon2id memory_cost 64 MiB:

| Verify đồng thời | Vùng nhớ KDF ước lượng |
| ---: | ---: |
| 4 | 256 MiB |
| 8 | 512 MiB |
| 16 | 1 GiB |
| 32 | 2 GiB |

Đây chỉ là vùng memory cost ước lượng, chưa gồm runtime/native overhead và dịch vụ khác. Test cần đo RSS thực tế, queue, CPU và OOM trên container production-like.

### Invariant cần test

~~~text
rate_limit_allow
    AND parameter_guard_pass
    AND kdf_semaphore_acquired
    -> KDF may start

otherwise
    -> KDF invocation count remains unchanged
~~~

Nếu request được limiter cho phép nhưng không lấy được semaphore, nó vẫn chưa chạy KDF. Không tính nó là mismatch; ghi nhận capacity rejection riêng.

## 13. Bảo vệ signup, reset, password change và rehash

Login không phải endpoint duy nhất tiêu thụ KDF.

| Endpoint | Công việc KDF | Rate-limit test |
| --- | --- | --- |
| **Login** | Verify hash; có thể dummy verify. | IP + identifier + global + concurrency. |
| **Signup** | Hash password mới. | IP/identifier/global quotas, email abuse control, KDF budget. |
| **Password reset** | Hash password mới sau token validation. | Token verification, recipient/IP quota, KDF budget. |
| **Password change** | Verify password cũ và hash password mới. | Cost có thể gần hai KDF; kiểm tra budget theo operation. |
| **Account recovery** | Có thể hash password mới hoặc verify credential. | Recovery-specific limits, chống spam và replay. |
| **Rehash-on-login** | Verify legacy rồi hash mới. | Không chạy batch vô hạn; đo tổng KDF per flow. |
| **Admin reset** | Hash password mới. | Admin permission, audit và quota riêng. |

Password change có thể gồm **một verify + một hash mới**; rehash-on-login cũng có thể gồm **verify + hash mới**. Vì vậy một request thành công có thể tiêu thụ gần gấp đôi công việc so với mismatch. Dashboard cần đo **KDF operations per flow** và tách operation=verify/hash_new/rehash.

### Ưu tiên công việc

- **Interactive login verify:** ưu tiên đủ để không làm người dùng hợp lệ chờ vô hạn.
- **Password change/reset:** quan trọng nhưng cần quota/queue rõ.
- **Background migration/rehash:** ưu tiên thấp hơn, có thể pause khi auth traffic tăng.
- **Synthetic health checks:** tần suất thấp và được giới hạn.

Không để background migration chiếm hết RAM khi login traffic tăng; cũng không để một nhóm endpoint ưu tiên có thể tiêu thụ toàn bộ KDF pool.

## 14. Account lockout có thể trở thành DoS

Một policy “sai 5 lần thì khóa account vĩnh viễn” cho phép attacker chỉ cần biết email để khóa tài khoản nạn nhân. Đây là **account-lockout DoS**.

### Cách thiết kế cần test

- Progressive delay/cooldown thay vì lockout vĩnh viễn dễ bị kích hoạt.
- Per-IP, per-identifier và global limits phối hợp.
- Identifier limiter áp dụng cho cả account có thật và không tồn tại.
- Có recovery/unlock path an toàn, không tiết lộ trạng thái.
- Không để attacker reset lockout bằng cách đổi IP vô hạn.
- Không khóa account chỉ vì một IP/NAT có nhiều người dùng chung.
- Tài khoản đặc quyền có policy chặt hơn nhưng cần bảo vệ recovery và emergency access.
- MFA step-up có thể giảm rủi ro nhưng không được gửi push vô hạn.

### Test account-lockout DoS

1. Tạo synthetic account.
2. Gửi request sai từ một IP tới identifier đó.
3. Xác minh progressive throttle/cooldown theo policy.
4. Gửi request từ IP khác nhưng cùng identifier.
5. Xác minh identifier quota vẫn có hiệu lực.
6. Kiểm tra người dùng hợp lệ có recovery path.
7. Kiểm tra account không bị khóa vĩnh viễn chỉ do request chưa xác thực.
8. Lặp với identifier không tồn tại và so sánh response behavior.

Không dùng account thật của nhân viên/khách hàng làm đối tượng thử.

## 15. Redis outage, failover và degraded mode

Nếu Redis giữ rate-limit state, failover có thể làm mất một số counter hoặc bucket update chưa replicate. Nếu ứng dụng fail-open hoàn toàn, attacker có thể tận dụng khoảng thời gian đó để kích hoạt KDF không giới hạn.

### Những mode cần xác định

| Mode | Hành vi | Rủi ro cần kiểm soát |
| --- | --- | --- |
| **Normal** | Shared limiter hoạt động. | Kiểm tra atomicity và latency. |
| **Degraded-local** | Per-process limiter + edge/global guard. | Tổng quota cluster có thể tăng theo số instance. |
| **Fail-closed** | Từ chối các operation nhạy cảm khi không thể xác định quota. | Availability giảm; cần thông báo service error chung. |
| **Recovery** | Reconcile state, khôi phục backend và mở tải từ từ. | Tránh burst ngay sau khi reset counter. |

### Test failover

- Redis timeout trước khi ra quyết định.
- Redis timeout sau khi script có thể đã commit nhưng response bị mất.
- Primary failover làm mất update gần nhất.
- Hai API instance cùng chuyển sang local fallback.
- Redis trở lại nhưng counter cũ/mới không đồng nhất.
- Limiter key hết TTL sớm hoặc bị eviction.
- Network partition giữa app và Redis.
- Rate-limit backend trả malformed state.
- App restart trong degraded mode.
- Global KDF admission vẫn giữ local ceiling khi Redis down.

**Không giả định local fallback giữ nguyên quota toàn cluster.** Nếu 10 instance mỗi instance có quota 10 request/giây, tổng có thể lên tới 100 request/giây. Phải đặt giới hạn local đủ an toàn, edge protection hoặc một global budget độc lập.

### Atomicity và timeout mơ hồ

Nếu Redis script đã tiêu thụ token nhưng response bị mất, retry có thể consume lần nữa. Nếu chưa commit thì retry có thể là lần đầu. Test cần xác định semantics và chấp nhận việc **over-consumption có giới hạn** nếu không thể bảo đảm exactly-once. Không được vì timeout mà tự cho request đi qua không cần limiter.

## 16. HTTP behavior, Retry-After và account enumeration

Response rate limit có thể tự trở thành side channel. Ví dụ chỉ account tồn tại mới bị 429, còn account không tồn tại luôn 401. Attacker sẽ suy ra account state.

### Điều cần test

- Cùng nhóm trạng thái login invalid có response policy nhất quán.
- Identifier quota áp dụng cho cả định danh có và không có account.
- Không trả account_locked, user_not_found, mfa_enabled trước khi caller được phép biết.
- 429/503 phản ánh limiter/capacity theo policy, không gắn với việc account có thật.
- Retry-After là giá trị không âm, có giới hạn và không tiết lộ chi tiết nội bộ.
- Response không chứa Redis key, quota còn lại theo account hoặc debug headers.
- Không cache auth response nhạy cảm trong shared proxy.
- Không trả HTTP 200 giả để che một request bị reject trước KDF rồi ghi nhận nhầm là mismatch.

### Timing

Generic body chưa đủ. Test timing phân phối giữa:

- Account tồn tại, password sai.
- Account không tồn tại, có dummy verification.
- Account disabled/locked.
- Account legacy bcrypt/PBKDF2 và account Argon2id current.
- Request bị limiter từ chối.
- Redis/KMS/DB dependency lỗi.

Không cần mọi nhánh có thời gian bằng nhau tuyệt đối; cần giảm tín hiệu account existence và đảm bảo overload rejection xảy ra **trước khi phân nhánh theo credential** khi policy yêu cầu.

## 17. Test theo thời gian, clock skew và TTL

Rate limiter phụ thuộc thời gian. Một lỗi clock có thể làm refill quá nhanh, khóa request quá lâu hoặc tạo burst.

### Các test bắt buộc

- Clock tăng bình thường.
- Clock đứng yên.
- Clock lùi do NTP adjustment.
- Clock nhảy về phía trước.
- Hai app instance có clock lệch nhau.
- Backend sử dụng server time hoặc một clock source nhất quán.
- TTL bucket đủ dài để giữ state đến khi refill/expire theo semantics.
- Key expiry không reset quota sớm hơn dự kiến.
- Redis restart/restore không làm token count thành giá trị mặc định cho phép toàn bộ request.
- Timestamp malformed/future/negative được xử lý an toàn.

Đối với distributed token bucket, nên dùng **thời gian do limiter backend quản lý** hoặc monotonic time phù hợp với kiến trúc; không tin timestamp do client gửi. Monotonic clock của từng process không so sánh trực tiếp được giữa nhiều máy.

## 18. Property-based và concurrency testing

Rate limiting có nhiều trạng thái và boundary, phù hợp với property-based testing.

### Các thuộc tính

- Token count luôn nằm trong khoảng \([0, B]\).
- Một request chỉ được allow khi đủ token theo policy.
- Refill không vượt capacity.
- Elapsed time âm không tạo thêm token.
- Sau khi không có request trong đủ thời gian, bucket đạt tối đa capacity.
- Một request bị deny không làm token âm.
- Concurrent updates không tạo tổng allow vượt semantics đã định nghĩa.
- Một request bị deny trước KDF không tăng KDF invocation.
- Quota theo identifier áp dụng giống nhau cho account có và không có.
- Key rotation không âm thầm reset quota ngoài kế hoạch.
- Limiter backend error không tự chuyển sang allow-all.
- Queue depth không vượt giới hạn cấu hình.

### Pseudocode property test

~~~python
def property_token_count_never_exceeds_capacity(
    limiter, generated_requests_and_times
):
    for now, cost in generated_requests_and_times:
        limiter.clock.set(now)
        limiter.allow(cost=cost)

        state = limiter.inspect_test_state()
        assert 0 <= state.tokens <= limiter.capacity


def property_rejected_request_never_invokes_kdf(
    auth_service, kdf_spy, rate_limiter
):
    rate_limiter.force_deny()

    response = auth_service.login(
        identifier="synthetic-user@example.test",
        password="synthetic-password-only",
    )

    assert response.is_rate_limited
    assert kdf_spy.invocation_count == 0
~~~

Đây là **pseudocode**, các method set, inspect_test_state, force_deny và kdf_spy cần được xây dựng trong test harness. Không expose test-state API trong production.

### Concurrency test

- Khởi chạy nhiều worker đồng thời với một bucket có quota nhỏ.
- Dùng barrier để request đến cùng thời điểm.
- Ghi lại allow/deny và state cuối.
- So kết quả với semantics đã định nghĩa.
- Chạy trên nhiều process/container cùng backend thật.
- Lặp lại quanh boundary và khi backend timeout.
- Xác nhận không có KDF invocation vượt số request được admit.

Không chỉ test thread trong một process; shared Redis/database race chỉ xuất hiện khi nhiều client/process cùng truy cập.

## 19. Load test và chaos test có kiểm soát

Một load test tốt không chỉ tìm throughput tối đa; nó phải xác nhận **khi vượt capacity thì hệ thống từ chối đúng cách**.

### Kịch bản tải

1. Baseline với login hợp lệ và sai ở concurrency thấp.
2. Tăng dần request/giây theo một IP.
3. Tăng dần số IP cùng thử một identifier.
4. Gửi nhiều identifier ngẫu nhiên để kiểm tra dummy KDF.
5. Chạy signup/reset/password change song song với login.
6. Tăng KDF memory cost trong staging để đo headroom.
7. Tạo burst ở boundary của fixed/sliding window.
8. Chạy nhiều instance với shared limiter.
9. Tắt Redis hoặc tạo network latency/partition.
10. Tắt một phần auth nodes để mô phỏng failover.
11. Tạo retry ở gateway trong môi trường test.
12. Đối soát request count, limiter decisions, KDF invocations, queue và RSS.

### Kết quả cần ghi

| Chỉ số | Điều cần quan sát |
| --- | --- |
| Allow/deny rate | Quota có được thực thi đúng không? |
| KDF invocation count | Có request bị chặn nhưng vẫn chạy KDF không? |
| KDF p50/p95/p99 | KDF chậm do cost hay queue? |
| Queue depth/wait | Queue có bounded không? |
| RSS/peak memory/OOM | Memory-hard workload có vượt budget? |
| CPU utilization | CPU saturation có xuất hiện trước RAM? |
| Redis latency/error | Limiter dependency có tạo bottleneck? |
| 429/503 distribution | Overload được phản hồi đúng contract? |
| Successful login rate | User hợp lệ có còn được phục vụ ở tải mục tiêu? |
| False-positive rate | Người dùng sau NAT/tenant đông có bị chặn quá mức? |

### Chaos test

- Redis primary failover.
- Network partition giữa auth service và limiter.
- Một auth node chết khi đang có KDF in-flight.
- Global quota service chậm hoặc unavailable.
- Clock skew giữa nodes.
- Autoscaling tăng/giảm replica.
- HMAC limiter secret rotation.
- Key eviction hoặc storage pressure.
- KMS/pepper unavailable.
- Metrics exporter down.

Không thực hiện các thử nghiệm này trên production nếu chưa được phê duyệt và có cách rollback/dừng nhanh. Dùng synthetic accounts, traffic generator giới hạn và môi trường có cấu hình tương tự production.

## 20. Tình huống thực hành: nhiều IP làm đầy KDF pool dù từng IP chưa chạm quota

Một dịch vụ có per-IP quota 10 login attempts/phút. Attacker dùng 1.000 IP, mỗi IP gửi 5 request/phút. Mỗi request được per-IP limiter cho phép, nhưng tổng số request có thể lên tới 5.000/phút. Với Argon2id memory cost 64 MiB, chỉ cần 32 phép verify đồng thời đã tương ứng khoảng 2 GiB vùng nhớ KDF ước lượng.

### Điều tra

1. Xem tổng KDF operations và in-flight theo service/region.
2. Xem phân phối IP; không đưa raw IP vào metric label.
3. Kiểm tra per-identifier và global budget có hoạt động không.
4. Xác định dummy verification chiếm bao nhiêu workload.
5. Đối chiếu queue wait, capacity reject, RSS, CPU và OOM.
6. Kiểm tra Redis limiter có bị phân mảnh key hoặc failover mất counter không.
7. Xác minh trusted proxy parsing không cho attacker spoof IP.
8. Xác định request có bị gateway retry nhân lên không.

### Hành động

- Giữ per-IP quota nhưng bổ sung **identifier và global KDF admission**.
- Giới hạn KDF in-flight bằng local semaphore và queue bounded.
- Tách background rehash khỏi interactive login.
- Bật edge/WAF hoặc bot mitigation theo policy.
- Áp dụng progressive challenge/risk policy mà không tiết lộ account existence.
- Trả 429/503 khi capacity cạn; không tự hạ Argon2id cost.
- Theo dõi false positives với người dùng hợp lệ sau NAT.

### Tiêu chí phục hồi

- KDF in-flight không vượt budget.
- Queue trở về mức bình thường.
- Không có OOM/restart loop.
- Login hợp lệ trong tải mục tiêu vẫn đáp ứng SLO.
- Không có bypass MFA, rate limit hoặc KDF.
- Limiter state và mode degraded được quan sát rõ.
- Không rò identifier/secret qua telemetry.

## 21. Checklist production

1. **Định nghĩa threat model và quota semantics** cho từng endpoint trước khi triển khai limiter.
2. **Rate limit nhiều chiều:** IP đáng tin, normalized identifier, tenant/route và global.
3. **Áp dụng quota cho cả identifier tồn tại và không tồn tại** để tránh enumeration.
4. **Dùng token bucket/sliding window/fixed window có hiểu rõ burst và boundary**, không chỉ dựa tên thuật toán.
5. **Atomic update** cho state phân tán; test hai hoặc nhiều instance cùng tiêu thụ quota.
6. **Trusted proxy parsing** và IPv4/IPv6 canonicalization được test chống spoofing.
7. **Limiter key bảo vệ riêng tư**, HMAC identifier key có version và rotation plan.
8. **Request bị deny không gọi KDF**; assert bằng spy/counter trong test.
9. **Local semaphore + bounded queue** bảo vệ memory-hard KDF kể cả khi Redis down.
10. **Parameter guard** từ chối PHC/cost ngoài policy trước khi cấp phát KDF.
11. **Tính operation cost** cho verify, hash-new, password change và rehash; không cho client tự chọn weight.
12. **Không dùng permanent account lockout** dễ bị attacker kích hoạt để DoS nạn nhân.
13. **Dummy verification có budget** và đi qua cùng limiter/semaphore; đo tải dummy riêng.
14. **Redis failover/degraded mode** có hành vi được tài liệu hóa; không fail-open toàn bộ.
15. **Clock/TTL semantics** được test với clock skew, boundary, restart và key expiry.
16. **Retry/circuit breaker có giới hạn**, không nhân số lần KDF hoặc tạo queue vô hạn.
17. **429/503/Retry-After** nhất quán, không tiết lộ account existence hoặc limiter key.
18. **Metrics và logs** theo dõi allow/deny, KDF invocations, queue, RSS, false positives và backend errors mà không chứa PII/secret.
19. **Load/chaos tests** chạy với synthetic accounts, nhiều IP, nhiều process, Redis outage và node loss.
20. **Không hạ cost Argon2id/bcrypt/scrypt/PBKDF2** để chữa DoS; xử lý bằng admission, capacity và response overload có kiểm soát.

**Ghi nhớ:** Rate limiting cho password hashing phải chứng minh hai điều: **request không được phép không kích hoạt KDF**, và **tổng request được phép không vượt khả năng phục vụ an toàn của hệ thống**. Per-IP limit riêng lẻ không chống botnet; per-account lockout cứng có thể gây DoS nạn nhân; Redis limiter đơn lẻ có thể mất state khi failover. Kết hợp IP, identifier, tenant và global quotas với atomic updates, local KDF semaphore, queue hữu hạn, trusted proxy, privacy-safe telemetry và kiểm thử concurrency/load/chaos. Khi vượt capacity, từ chối có kiểm soát và giữ nguyên KDF policy thay vì âm thầm làm yếu password storage.

**Tài liệu tham khảo:** [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html), [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [Redis Programmability / Lua scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/), [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/), [Prometheus Metric Types](https://prometheus.io/docs/concepts/metric_types/), [Prometheus Histograms](https://prometheus.io/docs/practices/histograms/), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Các quota và con số capacity trong bài chỉ mang tính minh họa; phải benchmark, threat-model và kiểm thử trên hạ tầng thực tế trước khi áp dụng.
