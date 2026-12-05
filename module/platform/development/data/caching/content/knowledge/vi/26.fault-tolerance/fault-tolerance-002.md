# Chọn tiếp tục qua nguồn hoặc từ chối khi cache lỗi

> **Học phần:** DATA_CACHING · **Chương:** Khả năng chịu lỗi

Một API tra cứu khóa học chạy trên 12 instance Spring Boot. Mỗi JVM có Caffeine L1, Redis là cache L2 dùng chung, PostgreSQL là nguồn dữ liệu. Bình thường Redis giúp API đáp ứng p95 dưới 30 ms. Một buổi tối, Redis Cluster bắt đầu timeout. Nhóm phát triển muốn xử lý đơn giản: **“Redis lỗi thì đọc thẳng database”**. Vài phút sau, connection pool PostgreSQL cạn vì tất cả instance đồng loạt bypass cache. Nhóm khác đưa ra giải pháp ngược lại: **“Redis lỗi thì trả HTTP 503 cho tất cả”**. Cách này tránh làm quá tải database, nhưng khiến cả những request đọc danh mục công khai vẫn thất bại dù database còn khỏe.

Cả hai phản ứng đều có thể đúng trong **một số** tình huống và nguy hiểm trong tình huống khác. Quyết định chịu lỗi phải bắt đầu từ **hợp đồng nghiệp vụ và khả năng của nguồn**, không chỉ từ trạng thái kết nối Redis.

Trong module **DATA_CACHING**, mục tiêu là thiết kế cache để giảm độ trễ và tải nguồn dữ liệu, đồng thời kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede và cache phân tán với Caffeine, Redis và Spring Cache rồi đo hiệu quả vận hành. Bài này tập trung vào quyết định **tiếp tục qua nguồn (cache bypass/fail-open ở tầng tối ưu)** hay **từ chối/degrade request (fail-closed ở tầng bảo đảm)** khi cache lỗi, kết hợp circuit breaker, bulkhead, deadline, fallback theo rủi ro và kiểm thử mất cache trên nhiều instance.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích chính xác **cache fail-open** và **fail-closed** theo operation và phân biệt với fail-open về bảo mật.
2. Phân loại lỗi **GET**, **PUT**, **EVICT**, **CLEAR**, timeout, lỗi serializer và cache miss bình thường.
3. Chọn fallback bằng **mức độ nhạy cảm**, **yêu cầu nhất quán**, **độ mới**, **khả năng nguồn** và **ngân sách độ trễ**.
4. Chứng minh vì sao bypass Redis không thể mặc định biến toàn bộ traffic thành truy vấn database.
5. Thiết kế **timeout, circuit breaker, bulkhead, single-flight, bounded queue và load shedding** trên đường fallback.
6. Dùng stale-if-error/last-known-good chỉ khi business cho phép và không kéo dài hard freshness deadline.
7. Tránh phục vụ quyền truy cập bị thu hồi, kết quả đọc replica quá cũ hoặc cache stale sau lỗi invalidation.
8. Triển khai chính sách riêng cho thao tác GET/PUT/EVICT qua Spring CacheErrorHandler hoặc cache-aside service tường minh.
9. Phân biệt Redis làm cache tùy chọn với Redis đang giữ **session, rate limit, coordination** hoặc state không thể khôi phục tức thì.
10. Xây ma trận test lỗi xuyên nhiều JVM, giám sát DB QPS/p99, quy trình canary/rollback và runbook khi Redis sự cố.

## 2. Hai thuật ngữ phải định nghĩa theo tầng

### 2.1. Cache fail-open: bỏ qua tầng tăng tốc

~~~text
Request -> cache GET -> timeout / unavailable
                        |
                        v
                  Bỏ qua cache
                        |
                        v
             Kiểm tra quyền như bình thường
                        |
                        v
          Load nguồn dữ liệu có thẩm quyền
                        |
                        v
             Trả kết quả nếu nguồn hợp lệ
~~~

**Cache fail-open** ở đây có nghĩa **không để một tầng cache tùy chọn ngăn mọi request**, mà cho request đi tới nguồn. Nó **không** có nghĩa bỏ qua authentication, authorization, version validation, rate limit hoặc quy tắc thanh toán.

### 2.2. Fail-closed: từ chối hoặc không phục vụ dữ liệu chưa xác minh

~~~text
Request -> cache lỗi
              |
              v
      Không thể chứng minh dữ liệu/quyền đủ mới
       hoặc nguồn không còn ngân sách tải
              |
              v
      Trả lỗi có kiểm soát / từ chối thao tác
~~~

**Fail-closed** phù hợp khi tiếp tục sẽ làm sai dữ liệu, vượt quyền, vi phạm consistency contract hoặc phá hệ thống nguồn. Hành vi cụ thể có thể là HTTP 503/429/409 tùy nguyên nhân và API contract; **không mặc định tất cả thành 503**.

### 2.3. Fail-open cache khác fail-open authorization

Ví dụ đúng:

~~~text
Redis lưu metadata public bị timeout.
-> Bypass Redis.
-> Đọc PostgreSQL và vẫn kiểm tra mọi điều kiện ứng dụng cần.
-> Trả public metadata nếu nguồn sẵn sàng.
~~~

Ví dụ sai nghiêm trọng:

~~~text
Redis lưu permission decision bị timeout.
-> Mặc định coi user có quyền, trả thông tin private.
~~~

Trong ví dụ thứ hai, hệ đã **fail-open bảo mật**, không chỉ bỏ cache. Nếu không xác minh được quyền từ một authority khác, không được cấp quyền chỉ vì cache thất bại.

### 2.4. “Fallback” là hành vi nghiệp vụ, không phải một khối catch

Một fallback hợp lệ phải trả lời:

- Fallback từ **lỗi nào** và ở **operation nào**?
- Nguồn tiếp theo có **đủ mới/đúng scope** không?
- Có **timeout, concurrency budget, retry budget** không?
- Nếu nguồn cũng lỗi, có được dùng **stale value** không?
- Nếu không có phương án an toàn, trả lỗi gì và đo bằng metric nào?

Không dùng một `catch (Exception ex) { return null; }` rồi coi mọi sự cố là cache miss.

## 3. Bức tranh tổng thể: cache là tầng tối ưu có điều kiện

~~~mermaid
flowchart TD
    A["API request"] --> Auth["Authenticate / authorize"]
    Auth --> Mode{"Required consistency / privacy?"}
    Mode -->|"Strong read / sensitive rule"| SourceGate["Authoritative source gate"]
    Mode -->|"Eligible for cache"| L1["Caffeine L1 GET"]
    L1 --> L1Hit{"Valid hit?"}
    L1Hit -->|"Có"| Ret["Return authorized result"]
    L1Hit -->|"Không"| L2["Redis L2 GET"]
    L2 --> RedisResult{"L2 outcome"}
    RedisResult -->|"HIT và hợp lệ"| Ret
    RedisResult -->|"MISS"| SourceGate
    RedisResult -->|"ERROR"| Policy{"Fallback được phép và còn ngân sách?"}
    Policy -->|"Có"| SourceGate
    Policy -->|"Không"| Reject["Controlled rejection/degrade"]
    SourceGate --> Budget{"Source available, deadline còn?"}
    Budget -->|"Có"| Load["Read source with required freshness"]
    Budget -->|"Không"| Reject
    Load --> Verify{"Result đủ mới/đúng quyền?"}
    Verify -->|"Có"| Ret
    Verify -->|"Không"| Reject
~~~

Sơ đồ là mô hình **đọc**; không bao gồm mọi đường PUT/EVICT. Một chi tiết quan trọng: **trả được giá trị từ nguồn không có nghĩa nên ghi nó lại vào Redis đang lỗi**, và **cache GET lỗi không phải cache MISS thành công**. Có thể tiếp tục trả response nhưng cần ghi nhận cache unavailable và áp bảo vệ nguồn.

### 3.1. Nguồn là gì?

Nguồn có thể là PostgreSQL primary, read replica đã đạt watermark, service khác, search index hoặc configuration authority. Không phải cứ “không phải Redis” thì đều là nguồn sự thật; một search index trễ có thể cũng là bản sao eventual.

### 3.2. Không tạo “cache authority” vô tình

Nếu ứng dụng chỉ tồn tại dữ liệu trong Redis và không có authoritative store/rebuild protocol, Redis lúc này **không chỉ là cache có thể bỏ qua**. Quyết định fail-open về nguồn sẽ không có nghĩa vì không tồn tại nguồn tương đương.

## 4. Cache MISS và cache ERROR là hai kết quả khác nhau

~~~text
HIT_VALID: cache có value và các điều kiện chấp nhận đều đúng.
MISS: cache hoạt động nhưng không có entry phù hợp.
EXPIRED: cache có/đã có entry nhưng quá freshness deadline.
ERROR_TIMEOUT: không có câu trả lời tin cậy trong thời gian cho phép.
ERROR_CONNECTION: không kết nối được cache/provider.
ERROR_DECODE: bytes có nhưng không đọc thành DTO hợp lệ.
ERROR_UNCERTAIN_WRITE: lệnh PUT/DEL timeout, không biết đã áp dụng chưa.
~~~

Nếu Redis GET timeout, không biết key không tồn tại hay mạng lỗi; ghi metric “miss” sẽ làm hit ratio sai và che outage. Với PUT/DEL timeout, còn có **kết quả không chắc chắn**: server có thể đã thực hiện lệnh rồi nhưng client không nhận phản hồi.

### 4.1. Phân loại kết quả ở API cache adapter

~~~java
sealed interface CacheRead<T>
    permits CacheHit, CacheMiss, CacheUnavailable {}

record CacheHit<T>(T value) implements CacheRead<T> {}
record CacheMiss<T>() implements CacheRead<T> {}
record CacheUnavailable<T>(
    String reason, boolean retryable) implements CacheRead<T> {}
~~~

Đây là mô hình Java 17+ minh họa. Không trả một `Optional.empty()` cho **cả MISS lẫn Redis timeout** nếu use case cần phân biệt, chẳng hạn để thống kê và kích hoạt bulkhead.

### 4.2. Decode error có thể là corruption hoặc schema mismatch

Một entry Redis JSON v3 nhưng code mới chỉ hiểu schema v4 có thể ném exception. Có thể xử lý như **unusable cache value** rồi đi nguồn, nhưng phải ghi nhận decode failures, sửa compatibility và chỉ evict entry sai khi có quyền/scope rõ. Không xóa hàng loạt cache vì một key lỗi, cũng không nuốt mọi lỗi mã hóa dữ liệu nguồn như thể cache hỏng.

## 5. Lỗi cache READ, WRITE, EVICT, CLEAR không tương đương

| Operation | Cache lỗi ảnh hưởng gì? | Có thể tiếp tục qua nguồn? | Điều kiện quan trọng |
| --- | --- | --- | --- |
| **GET** | Không lấy được bản sao, tăng latency/miss | Thường **có** với data tái tạo được | Source đủ mới và còn capacity |
| **PUT/SET** | Value mới không được cache; request sau tiếp tục miss | Thường **có** với read-only load | Không đòi cache publish là bước bắt buộc của nghiệp vụ |
| **EVICT/DEL** | Cached value cũ còn có thể được phục vụ | **Không mặc định** | Invalidation là điều kiện correctness hay best-effort? |
| **CLEAR/group invalidation** | Nhiều entry cũ có thể còn | Tùy policy; thường rủi ro cao | Versioned namespace/fencing/reconciliation |
| **generation bump** | Reader tiếp tục dùng namespace cũ | Có thể không được | Mức freshness và generation authority |
| **distributed lock** | Không bảo đảm mutual exclusion | **Không** đơn giản bỏ qua lock | Lock có bảo vệ correctness hay chỉ hiệu năng? |
| **rate limit state** | Không biết request có vượt hạn mức | Tùy chính sách abuse/security | Không vô tình default allow mọi traffic |
| **session/credential state** | Không chứng minh session hợp lệ | Thường cần từ chối/chuyển auth path | Không tạo phiên “anonymous được quyền” |

### 5.1. GET lỗi thường dễ fallback hơn EVICT lỗi

Một `GET` timeout ở catalog công khai không nhất thiết làm giá trị nguồn sai; bỏ qua cache và đọc DB có thể đủ. Nhưng sau `UPDATE permissions`, `DEL permission:old` timeout có thể khiến **cache hit tiếp theo phục vụ ALLOWED cũ**. Nếu xử lý DEL lỗi bằng cùng một “log rồi đi tiếp” như GET lỗi, hệ có thể trả “đã thu hồi quyền” khi các reader khác vẫn dùng giá trị cũ.

### 5.2. PUT lỗi thường chỉ giảm hiệu suất, nhưng không luôn luôn

Nếu một method đọc metadata đã nạp source rồi Redis `SET` lỗi, trả DTO mới mà không cache thường hợp lý. Nhưng nếu PUT là bước publish một **snapshot cấu hình mà các reader bắt buộc phải nhận** trước khi hệ được xác nhận đã đổi policy, thành công của PUT là một phần protocol. Lúc này **không thể bỏ lỗi như một cache optimization thuần túy**.

### 5.3. DEL timeout không chứng minh key còn hay đã mất

~~~text
Client -> Redis DEL K
Redis thực hiện DEL thành công
Network response bị mất -> client timeout
~~~

Hoặc:

~~~text
Client gửi DEL K nhưng kết nối hỏng trước khi Redis xử lý.
-> Key K vẫn tồn tại.
~~~

Hai tình huống không phân biệt được chỉ từ timeout. Retry `DEL K` có thể idempotent theo key, nhưng vẫn cần biết một **loader cũ có thể SET K lại** sau DEL. Kết hợp version/fencing, chứ không chỉ retry đến khi nhận OK.

## 6. Ma trận chọn policy theo nghiệp vụ

| Loại thao tác | Khi cache READ lỗi | Khi không đọc được nguồn | Nếu cache invalidation lỗi |
| --- | --- | --- | --- |
| Catalog công khai, stale ngắn được chấp nhận | Bypass sang source trong ngân sách | Có thể dùng LKG còn hard deadline hoặc trả 503 | TTL/eventual contract có thể cho phép retry |
| Chi tiết bài học public | Bypass + kiểm tra phiên bản phù hợp | Trả 503 nếu không có bản hợp lệ; stale chỉ khi policy cho phép | Giữ freshness limit, retry/reconcile |
| Dashboard cá nhân | Chỉ source khi đã auth và đủ capacity | Không trả dữ liệu user khác hoặc permission stale | Không xác nhận quyền mới trước khi bảo đảm |
| Read-your-writes sau UPDATE | Bypass cache, đọc nguồn đủ minVersion | Lỗi consistency/503 phù hợp | Không phục vụ version cũ cho client yêu cầu version mới |
| Quyết định quyền truy cập | Verify từ authority hoặc đường auth tin cậy | **Từ chối**, không default ALLOW | Không bảo đảm revoke nếu còn stale ALLOW |
| Thanh toán/hạn mức đăng ký | Đọc nguồn/transaction authoritative | Từ chối thao tác thay đổi nếu không xác minh | Không cho cache thay invariant giao dịch |
| Search public eventual | Bypass trong budget, có thể giảm tính năng | Có thể trả kết quả stale trong SLO | Bounded TTL + invalidation retry |
| Rate limit chống abuse | Fallback limiter đáng tin, nếu có | Theo abuse policy: thường limit/từ chối khi không đo được | Không reset quota để cho toàn bộ traffic |
| Redis-backed session | Chuyển sang session authority tương đương nếu có | Không công nhận session chưa xác minh | Không cho login/logout/revoke bị bỏ qua |

Đây là ma trận **gợi ý thiết kế**. Không có quy tắc “public luôn fail-open, private luôn fail-closed”: một endpoint private vẫn có thể đọc trực tiếp từ DB **sau khi** quyền được xác thực đúng, còn một endpoint public có thể cần từ chối khi DB đã quá tải.

### 6.1. Ba chiều bắt buộc

Quyết định ít nhất theo:

1. **Correctness/security:** Có đáp ứng scope, permission, minVersion và age không?
2. **Capacity/reliability:** Nguồn có chịu thêm traffic và không kéo sập hệ thống không?
3. **Latency/user contract:** Còn thời gian để hoàn thành request hay không?

Một phương án chỉ tốt ở một chiều vẫn có thể là sai: “bypass Redis và trả đúng DB” nhưng khiến DB gục sau 20 giây là fail-open không được kiểm soát.

## 7. Thứ tự quyết định khi cache GET lỗi

~~~text
onCacheReadError(request, cacheError):
    record cache_error (không tính là miss)
    if security/consistency cannot be verified by alternative:
        reject with controlled response

    if request requires source freshness:
        choose authoritative source route

    if source circuit is OPEN:
        maybeEligibleStaleOrReject(request)

    if no bulkhead permit / overload admission:
        maybeEligibleStaleOrReject(request)

    if timeRemaining < minimumUsefulSourceBudget:
        reject/degrade

    load source with explicit timeout and minVersion

    if source FOUND and authorization/freshness valid:
        return source value
    if source CONFIRMED_NOT_FOUND:
        return normal domain not-found response
    if source error or cannot meet version:
        maybeEligibleStaleOrReject(request)
~~~

Pseudocode mô tả luồng, không ngụ ý mọi permission check cần Redis. `maybeEligibleStaleOrReject` chỉ dùng stale khi có **business approval, hard deadline và scope check**; tuyệt đối không mặc định trả stale cho payment/permission/strong reads.

### 7.1. Bypass khác làm lại Redis GET nhiều lần

Khi đã biết Redis timeout, tiếp tục retry GET 3–5 lần trên mỗi HTTP request có thể nhân traffic Redis outage và tăng p99 mà vẫn không có result. Circuit breaker và bounded retry cần ngăn điều này; trong giai đoạn Open, request tránh liên tục chọc vào Redis.

### 7.2. Đừng tự động fallback vào cùng một điểm hỏng

Nếu Redis và database cùng nằm trên network segment gặp sự cố, đọc DB không nhất thiết thành công. Nếu source là search index phụ thuộc Redis hoặc permission service cũng dùng Redis, “fallback sang source” có thể tạo chuỗi lỗi. Mô hình **failure domains** phải dựa trên kiến trúc thật.

## 8. Lỗi không phải đối tượng để negative cache

~~~text
FOUND(value)            -> Source có dữ liệu hợp lệ.
CONFIRMED_NOT_FOUND     -> Nguồn có thẩm quyền xác nhận vắng mặt.
SOURCE_TIMEOUT          -> Không có câu trả lời, không phải NOT_FOUND.
CACHE_UNAVAILABLE       -> Tầng cache không đáp ứng, không nói gì về nguồn.
UNAUTHORIZED            -> Từ chối theo auth, không phải cache miss.
CONSISTENCY_NOT_MET     -> Nguồn chưa đạt requiredMinVersion.
~~~

Đừng viết:

~~~java
try {
    return redisCache.get(key);
} catch (Exception ex) {
    return null; // null bị hiểu thành "course không tồn tại" ở caller
}
~~~

Trả null ở cache adapter có thể là một quy ước cho **cache miss** nếu contract được ghi rõ; nhưng không được lan sang tầng API thành `404 Not Found` cho một lỗi hạ tầng. Nếu dùng Spring Cache interceptor tự bypass khi GET exception, cần ghi metric/log cache unavailable riêng để source fallback có kiểm soát.

## 9. Không dùng fail-open để bỏ qua xác thực hoặc ràng buộc ghi

Một flow đăng ký khóa học:

~~~text
POST /enrollments
  -> authenticate user
  -> check course visibility/eligibility
  -> enforce active-enrollment quota
  -> commit DB transaction
  -> publish invalidation event
~~~

Nếu Redis chứa cached quota=10 nhưng DB đã đổi quota=3, việc Redis outage không cho phép business tự nhận “quota=10 là tốt nhất”. Lệnh ghi cần đọc policy revision phù hợp ở transaction boundary hoặc từ service cấu hình có bảo đảm.

### 9.1. Một ví dụ permission cache nguy hiểm

~~~java
@Cacheable(cacheNames="allowedCourse", key="#courseId")
public boolean canView(long userId, long courseId) {
    return authorizationService.check(userId, courseId);
}
~~~

Key thiếu user/tenant; cache hit có thể trả decision của người khác. Nếu cache lỗi rồi fallback bằng `return true` còn nguy hiểm hơn. Cần key đúng scope và authoritative verification, permission epoch/revocation contract, hoặc tránh cache decision nhạy cảm.

### 9.2. “Fail-closed” cũng phải có UX/contract

Nếu không thể xác minh quyền, trả 403 có thể gây hiểu lầm rằng user **đã bị từ chối theo chính sách**, trong khi hệ chỉ tạm không kết nối được authority. Tùy API contract, có thể trả **503** (không xác minh được do service unavailable), không cấp quyền; nếu thực sự xác minh user không có quyền, trả **403**. Không cố biến mọi lỗi thành 401/403.

### 9.3. Lỗi cache không được làm lộ dữ liệu qua fallback

Một cached value thuộc tenant 17 không được dùng cho tenant 18 chỉ vì Redis L2 hỏng và code lấy LKG theo key quá chung. Scope authorization phải được xác thực trên **mỗi đường**: L1 hit, L2 hit, nguồn, stale fallback và backup snapshot.

## 10. Phân biệt GET error, PUT error và invalidation error bằng một bảng quyết định

| Điều kiện | GET | PUT | EVICT |
| --- | --- | --- | --- |
| Public metadata, DB khỏe, tải trong budget | Bypass → DB, trả value | Ghi không thành: trả result nguồn | Retry/reconcile, giữ TTL stale budget |
| Public metadata, DB đã chạm bulkhead | Không thêm tải; degrade/503 hoặc stale hợp lệ | Không cố retry PUT vô hạn | Event queue + cảnh báo, không xác nhận hard freshness nếu không đạt |
| Personal data, auth independent cache | Bypass → auth+DB | Có thể bỏ PUT nếu chỉ tối ưu | Không được coi revoke hoàn tất nếu reader còn dùng stale |
| Permission decision trong Redis | Xác minh bằng authority khác nếu có | Nếu publish decision là bắt buộc, phải theo protocol | Fail-safe và invalidation/revision fence |
| Business write cần atomic invariant | Source transaction đủ mạnh | Cache write có thể không bắt buộc nếu chỉ invalidate | Phải có after-commit/eventual policy hoặc chặn xác nhận theo contract |
| Redis là session/rate limiter authority | Không tự bypass sang business DB | Không bỏ qua state bắt buộc | Không xác nhận revoke/quota nếu không bảo đảm |

**Lưu ý:** Nếu operation `@CacheEvict` chạy sau method đã update DB, một exception cache xảy ra **sau business side effect**. Không thể đơn giản trả lỗi để đảm bảo transaction DB rollback. Cần thiết kế transaction/outbox/idempotency và thông báo kết quả rõ với caller.

## 11. Deadline tổng của request: không cộng timeout tùy ý

Một HTTP request chỉ có một khoảng thời gian hữu ích để hoàn thành. Nếu deadline đầu cuối là **300 ms**, không nên cấu hình Redis timeout 250 ms rồi source timeout 250 ms và ba lần retry mỗi chặng. Kể cả source khỏe, request sẽ vượt timeout client.

### 11.1. Ví dụ phân bổ ngân sách

~~~text
Request deadline (illustrative): 300 ms
  Authentication/authorization:  30 ms budget
  Cache L1:                       ~1 ms budget
  Cache Redis GET:                15 ms budget
  DB fallback:                   180 ms budget
  Serialization + network:       30 ms budget
  Safety margin:                 44 ms
~~~

Các con số minh họa, không phải cấu hình mặc định hoặc thời gian đảm bảo. Trong thực tế các chặng có thể chồng lấp hoặc biến thiên. Nguyên tắc là **mỗi chặng phải bị giới hạn bởi deadline còn lại**, không được tiêu quá thời gian mà caller còn chờ.

### 11.2. Timeout là điều kiện cần, không đủ

Timeout ở client Redis có thể kiểm soát thời gian chờ của request, nhưng không tự dừng một tác vụ server/database đã bắt đầu. Khi fallback, cần giới hạn cả **số hoạt động in-flight** và thời gian query server, tránh request client đã rời mà DB vẫn chạy tới khi pool cạn.

### 11.3. Thứ tự ưu tiên khi còn ít deadline

~~~text
if remainingBudget < minimumReasonableSourceLatency:
    do not start another expensive source query
    -> eligible stale / predefined degrade / reject
~~~

Đừng tạo thêm DB transaction biết chắc đã quá hạn chỉ để “cố cho có fallback”. Nếu SLO yêu cầu response đúng trong 300 ms, một 503 có kiểm soát có thể tốt hơn 5 giây chờ rồi timeout cả chuỗi.

### 11.4. Retry budget

Một GET Redis idempotent có thể retry một lần khi **lỗi transient đã được xác định** và còn deadline, nhưng không retry mù khi cluster outage. PUT/DEL timeout có outcome không chắc chắn; thao tác idempotent có thể retry với giao thức phù hợp. Đối với business write, không được retry toàn transaction sau một timeout nếu request có thể đã commit, trừ khi có idempotency key và kiểm tra kết quả.

## 12. Bài toán capacity: fallback tự do có thể giết nguồn

Giả sử hệ nhận **18.000 GET/s**:

- Caffeine L1 hit **80%**.
- Trong **20%** request L1 miss, Redis L2 hit **90%**.
- Mỗi L2 miss dẫn tới một source read.

Khi khỏe:

\[
\text{Source reads/s}=18{,}000\times(1-0.80)\times(1-0.90)=360.
\]

Nếu **Redis outage nhưng L1 vẫn có hit 80%**:

\[
\text{Source reads/s}=18{,}000\times(1-0.80)=3{,}600.
\]

Source QPS tăng **10 lần**. Nếu Caffeine cũng hết TTL hoặc bị bypass toàn bộ:

\[
\text{Source reads/s}=18{,}000.
\]

Lúc đó tải đọc nguồn tăng **50 lần** so với trạng thái khỏe, theo mô hình đơn giản. Những số trên **chưa tính** coalescing, retries, write traffic, nguồn bị chặn bởi concurrency limit hay traffic thay đổi.

| Trạng thái | Ước lượng source reads/s | So với bình thường |
| --- | ---: | ---: |
| L1 80% hit, L2 90% hit | 360 | 1× |
| L1 80% hit, Redis không dùng được | 3.600 | 10× |
| Cả L1/L2 không dùng được | 18.000 | 50× |

Nếu PostgreSQL chỉ có **ngân sách bổ sung 1.200 reads/s** sau khi trừ các workload khác, phương án “mọi miss tự động vào DB” **không khả thi**. Cần admission control, giới hạn tải và/hoặc degrade.

### 12.1. Source budget không phải giá trị max_connections

DB có thể chấp nhận 200 connections nhưng chỉ xử lý 1.200 queries/s theo workload đang chạy. Một SELECT vài ms khác hoàn toàn một query join/search 300 ms. Năng lực nguồn phải đo bằng **workload đại diện**, CPU/IO, pool wait, lock contention và p95/p99 chứ không chỉ số connections.

### 12.2. Little's Law như kiểm tra sơ bộ

Với workload ở trạng thái tương đối ổn định:

\[
L=\lambda W
\]

trong đó \(L\) là số tác vụ in-flight trung bình, \(\lambda\) là throughput và \(W\) là thời gian mỗi tác vụ. Nếu nguồn xử lý 1.200/s và mỗi query mất 100 ms trung bình, khoảng **120 query in-flight** là mức trung bình suy ra. **Không** suy rằng đặt 120 connections luôn an toàn: variance, queue và contention có thể làm p99 vượt ngân sách sớm hơn.

### 12.3. “Dùng DB đến khi hết pool” không phải backpressure

Nếu 12 JVM mỗi JVM có connection pool tối đa 50, tổng các pool có thể tạo tới **600 client connections** nếu không có giới hạn tổng. Khi Redis outage, mỗi instance có thể đổ traffic riêng lẻ về DB và làm cạn connection/CPU. Cần **global source capacity planning** và per-instance quotas có tổng phù hợp.

## 13. Bulkhead: giới hạn số request được phép fallback

Bulkhead là giới hạn concurrency cho một dependency/path. Ý tưởng:

~~~mermaid
flowchart LR
    Miss["Redis failure / cache bypass"] --> Gate{"Bulkhead permit?"}
    Gate -->|"Yes"| DB["Bounded DB fallback"]
    Gate -->|"No"| Degrade["Valid stale / shed / reject"]
    DB --> Result["Return verified result"]
~~~

Một ví dụ Java nhỏ:

~~~java
public final class SourceFallbackGate {
    private final Semaphore permits;

    public SourceFallbackGate(int maxConcurrent) {
        this.permits = new Semaphore(maxConcurrent);
    }

    public <T> T call(Callable<T> sourceAction)
            throws Exception {
        if (!permits.tryAcquire()) {
            throw new SourceOverloadedException();
        }
        try {
            return sourceAction.call();
        } finally {
            permits.release();
        }
    }
}
~~~

`SourceOverloadedException` là class do dự án định nghĩa. `Callable.call()` **chưa bị giới hạn thời gian** trong code này; source timeout/deadline phải cấu hình riêng. Semaphore giảm số tác vụ chạy đồng thời nhưng **không tự giới hạn queries/s toàn cluster**. Dùng rate limiter/admission budget bổ sung nếu cần.

### 13.1. Còn phải chừa năng lực cho write path

Nếu API read cache outage chiếm toàn DB pool, các lệnh đặt hàng/cập nhật/quyền có thể không commit được. Cần phân vùng pool, concurrency quotas hoặc ưu tiên workload để **fallback reads không làm nghẽn writes**. Một public catalog read có thể bị shed trước khi cắt mất lệnh thanh toán đã xác thực.

### 13.2. Queue không vô hạn

Một bulkhead cho 100 concurrent calls nhưng queue vô hạn vẫn tạo memory pressure và timeout dây chuyền. Queue nên có **giới hạn thời gian và kích thước**, với response rõ khi đầy. Khi request hết deadline, loại khỏi queue thay vì tiếp tục dùng nguồn vô ích.

### 13.3. Distributed admission

Nếu từng instance có 20 permits và có 12 instances, có thể có **240** concurrent fallback loads. Đặt per-instance budget theo số replicas thực, có scaling policy. Khi HPA tăng replicas, tổng permit có thể tăng nếu không điều chỉnh; đừng chỉ dựa vào một semaphore trong từng JVM để bảo vệ backend toàn hệ.

## 14. Circuit breaker: dừng gọi một dependency đang lỗi

Circuit breaker giúp tránh liên tục gọi Redis khi nó có tỷ lệ lỗi/độ trễ quá cao.

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Lỗi/timeouts vượt ngưỡng
    OPEN --> HALF_OPEN: Hết thời gian chờ thử
    HALF_OPEN --> CLOSED: Probe thành công đủ điều kiện
    HALF_OPEN --> OPEN: Probe thất bại
~~~

### 14.1. CLOSED

Cho các request qua Redis bình thường, đo sliding-window failure rate, slow-call rate và timeout. Không mở circuit dựa trên **cache miss bình thường**: MISS không phải lỗi.

### 14.2. OPEN

Không tiếp tục gọi Redis cho mọi request, trả về outcome `CACHE_UNAVAILABLE` nhanh. Lúc này fallback sang nguồn vẫn phải đi qua **bulkhead**; nếu không, circuit breaker chỉ chuyển cuộc tấn công từ Redis sang DB.

### 14.3. HALF_OPEN

Cho một số probe có kiểm soát kiểm tra Redis đã phục hồi chưa. Không cho cả 12 JVM mở rộng full traffic cùng lúc ngay sau vài probe thành công; cân nhắc gradual ramp, jitter và metrics.

### 14.4. Ngưỡng theo signal thích hợp

Redis cache miss, expired key, empty `MGET` là **business-as-usual**, không nên count là lỗi. Connection refused, read timeout, MOVED redirect loop, command failures có thể là lỗi. Cluster reshard có redirect hợp lệ và client có thể retry theo protocol; đo redirect chứ không tự gán mọi MOVED là outage.

### 14.5. Một circuit breaker không thay request deadline

Breaker đánh giá xu hướng qua nhiều lời gọi; từng request vẫn cần timeout. Breaker OPEN không ngăn nguồn overload nếu fallback không có budget. Bulkhead không ngăn request quá chậm nếu thiếu deadline. **Các cơ chế phối hợp, không thay thế nhau.**

## 15. Single-flight và cache stampede khi Redis hỏng

Giả sử cache key `course:735` nhận 3.000 GET/s. Redis outage khiến mọi request cache miss về mặt sử dụng. Nếu mỗi request tự đọc DB, source có thể quá tải dù bulkhead được cấp khá lớn.

### 15.1. Coalescing cùng key trong một JVM

~~~java
CourseView result = caffeineCache.get(
    courseKey,
    key -> repository.loadCourse(key));
~~~

Caffeine `Cache.get(key, mappingFunction)` có thể giúp tính value atomically cho cùng key trong **một local cache instance**. Nhưng phải kiểm tra null/exception contract, loadedAt/hard deadline và trường hợp chưa được phép cache result. Một phép GET có lỗi không được bị biến thành negative result rồi cache lâu.

### 15.2. Nhiều JVM vẫn nhân source load

Với 12 JVM, mỗi instance coalesce được một loader, vẫn có thể có 12 DB loads khi L2 miss đồng thời. Có thể chấp nhận nếu nguồn đủ capacity; nếu không, cần bounded distributed coordination, prewarm, routing hoặc materialized read model.

### 15.3. Lock phân tán cần owner token và fencing

Không dùng:

~~~text
SET lock:K "1" NX PX 3000
... query nguồn 10 giây ...
DEL lock:K
~~~

Một owner có thể giữ lock quá 3 giây, lock hết hạn rồi owner khác chiếm. Owner cũ `DEL` sau đó có thể xóa lock mới; và owner cũ vẫn có thể publish result stale. Nếu dùng distributed lease, cần **random owner token + compare-and-delete**, kiểm soát lease expiry và **fencing/sourceVersion** cho writes. Lock chỉ giảm tính toán trùng, không tự đảm bảo read consistency.

### 15.4. Hot key, negative caching và TTL jitter

Negative caching confirmed not-found có TTL ngắn có thể giúp giảm source load do nhiều request hỏi ID không tồn tại. Nhưng source timeout không phải not-found; replica lag có thể làm false negative. Jitter giảm nhiều keys expire cùng lúc, không chữa single hot key outage khi Redis hoàn toàn mất.

## 16. Stale-if-error / last-known-good: một quyền được cấp có điều kiện

Một L1 Caffeine có thể giữ **bản đã đọc từ nguồn trước đó**, ngay cả khi Redis timeout. Có thể phục vụ bản cũ trong thời gian ngắn cho danh mục public nếu policy cho phép. Nhưng **không thể lấy lỗi cache làm lý do tự gia hạn freshness mãi mãi**.

Một envelope:

~~~json
{
  "cacheFamily": "public-course-catalog",
  "tenantId": 17,
  "sourceVersion": 42,
  "loadedAt": "2026-12-05T08:00:00Z",
  "softExpiresAt": "2026-12-05T08:00:30Z",
  "hardExpiresAt": "2026-12-05T08:02:00Z",
  "value": {"courses": ["735", "736"]}
}
~~~

Ý nghĩa:

- Trước `softExpiresAt`: value đủ mới theo policy cache.
- Sau soft expiry, trước hard expiry: có thể phục vụ stale **chỉ khi business cho phép và có điều kiện lỗi cụ thể**; chạy refresh có giới hạn.
- Sau hoặc bằng `hardExpiresAt`: **không phục vụ** ngay cả khi Redis/source lỗi, trừ khi có một **chính sách nghiệp vụ khác được định nghĩa minh bạch**, không phải tự động reset TTL.

### 16.1. Chỉ stale khi không vi phạm quyền và version

~~~text
eligibleStale(entry, request, now):
    entry belongs to exact tenant/audience/projection
    AND authorization is still valid
    AND request does not require stronger sourceVersion
    AND now < entry.hardExpiresAt
    AND stale-if-error is explicitly allowed for cache family
    AND error is one of the approved failure classes
~~~

Nếu cached entry có `permissionAllowed=true` nhưng quyền đã bị thu hồi, không được dùng stale decision trong một fallback tùy tiện. Hard deadline 2 phút của metadata public không tương đương permission freshness 2 phút.

### 16.2. Phải giữ đủ thông tin để fallback

Một provider cache được cấu hình tự xóa entry đúng `expireAfterWrite(30s)` sẽ không còn value để phục vụ soft-stale sau 30 giây. Nếu business muốn stale window từ 30–120 giây, cần thiết kế **logical soft TTL trong envelope và physical retention tới hard deadline** hoặc một kho last-known-good phù hợp. Không gọi `getIfPresent` sau entry bị evict rồi trông mong value còn.

### 16.3. Không gia hạn hard age khi chuyển L2 → L1

~~~text
T0 L2 nạp v42 từ DB, hardExpiresAt=T0+120s.
T0+110s L1 copy value từ Redis.
L1 expireAfterWrite=30s mà không check envelope.
T0+125s L1 có thể còn value v42 quá hard deadline.
~~~

Khi L1 hit, vẫn phải kiểm tra `now < hardExpiresAt`, hoặc cap physical TTL theo remaining lifetime. Tính từ thời điểm **nguồn đã được xác minh**, không từ thời điểm mới vào L1.

### 16.4. HTTP stale-if-error khác backend stale policy

Directive HTTP `stale-if-error` cho HTTP caches hoạt động theo các điều kiện của HTTP caching; nó **không tự cấu hình** Caffeine/Redis stale fallback. Ngược lại, service dùng L1 stale không tự thêm HTTP header an toàn. Với dữ liệu cá nhân/permission-sensitive, tránh shared HTTP stale caching và bảo đảm `Cache-Control: private, no-store` khi thích hợp.

### 16.5. LKG cần chống corruption

Một last-known-good phải từng được **validate schema, tenant scope, source revision** và có provenance. Không biến “bất kỳ value cũ nào tìm thấy trong Redis” thành LKG. Nếu codec lỗi hoặc payload bị ghi từ schema cũ, tốt hơn reject/fetch source thay vì phục vụ nội dung không kiểm chứng.

## 17. Read-your-writes và replica lag khi fallback sang nguồn

Một client vừa cập nhật course v43, yêu cầu đọc tối thiểu v43. Redis GET timeout, service fail-open sang read replica đang ở v42:

~~~text
T0 Writer COMMIT primary v43.
T1 Client GET requiredMinVersion=43.
T2 Redis timeout -> fallback.
T3 Read replica chỉ ở v42.
T4 Service trả v42 với HTTP 200.  <-- Vi phạm hợp đồng.
~~~

“Đã đọc nguồn” **không chứng minh** “đọc đủ mới”. Cần chọn:

- Route tới primary khi request có `requiredMinVersion`.
- Hoặc chờ replica replay tới commit watermark trong deadline.
- Hoặc dùng source API `readAtLeast(version)` trả lỗi consistency-not-satisfied nếu chưa đạt.
- Nếu không thể bảo đảm trong thời gian cho phép, từ chối/degrade theo hợp đồng; không trả v42 giả là mới.

### 17.1. SourceVersion của một row và revision tập dữ liệu

Một query danh sách có thể không chứa row mới vừa được publish, nên `MAX(version)` của các row đang có trong response **không chứng minh membership đủ mới**. Với list/search/count, cần revision theo query scope hoặc nguồn snapshot đủ mới, không chỉ row version.

### 17.2. Không ghi lại stale từ replica vào cache sau Redis phục hồi

Sau fallback, một loader từ replica có thể đọc v42 rồi PUT Redis khi kết nối phục hồi, trong lúc DB đã commit v43. Nếu put không có version/generation fencing, value v42 được cấp TTL mới và làm stale kéo dài. Cần chỉ cache result đủ watermark và dùng conditional publish.

### 17.3. Không mặc định cả đọc nguồn và cache đều eventual

Mỗi API nên công bố tính nhất quán: public catalog cho phép stale 60s, enrollment write cần current quota, permission check cần security freshness. Khi cache lỗi, **consistency không được yếu hơn** mức API đã cam kết.

## 18. Cache invalidation lỗi sau DB commit: rủi ro khác hẳn GET

Sequence:

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as PostgreSQL
    participant Redis
    participant R as Reader
    W->>DB: UPDATE course v43
    DB-->>W: COMMIT
    W->>Redis: DEL course cache
    Redis--xW: Timeout / unavailable
    R->>Redis: GET existing v42 sau khi Redis hồi phục
    Redis-->>R: v42 còn TTL
    Note over R: GET hit cũ, không vào nguồn
~~~

Nếu writer bỏ qua `DEL` lỗi nhưng trả “policy đã thu hồi hoàn toàn”, cached reader có thể trái contract. Lựa chọn phụ thuộc yêu cầu:

1. **Eventual read, stale budget rõ:** persist invalidation intent (outbox), retry, TTL dự phòng, đo lag. Writer có thể thành công nếu contract công bố propagation eventual.
2. **Read-your-writes:** writer trả sourceVersion/minVersion; client đọc kèm minVersion và bypass/validate cache; không chấp nhận v42.
3. **Immediate revoke:** không chỉ phụ thuộc DEL. Phải có permission epoch, authoritative gate hoặc kill-switch propagation đạt mức bắt buộc; nếu không bảo đảm, chặn những đường đọc có nguy cơ.

### 18.1. Outbox bảo đảm ý định, không tự bảo đảm thời điểm quan sát

~~~text
BEGIN DB
  UPDATE course -> version=43
  INSERT outbox CourseChanged(eventId, version=43, dependencies=...)
COMMIT

Publisher/consumer:
  retry invalidation khi Redis/queue lỗi
  dedup event, đo event lag
  fan-out tới Caffeine L1
  repair nếu cache snapshot không khớp version
~~~

Outbox giúp phục hồi khi writer crash sau commit, nhưng **không tự khiến Redis xóa key ngay**; phải có freshness/authorization protocol bổ sung nếu thời gian propagation không được phép kéo dài.

### 18.2. Tránh stale fill sau invalidation

~~~text
Loader A đã đọc DB v42, chưa put.
Writer COMMIT v43.
Consumer DEL Redis key.
Loader A PUT v42 với TTL 120s.
~~~

Ngay cả khi DEL thành công, loader cũ có thể lấp lại key trống. Một `SET NX` lên key trống không giúp. Cần sourceVersion/generation fence nguyên tử theo cache backend; khi reader yêu cầu version v43 thì xác minh/bypass cache.

### 18.3. Kiểm tra transaction interceptor

`@CacheEvict(beforeInvocation=false)` thường chạy sau method return, **không bảo đảm** sau commit DB nếu thứ tự Spring caching/transaction interceptors thay đổi. Cần thử nghiệm thực tế hoặc dùng after-commit/outbox tường minh; không giả định một annotation làm Redis và PostgreSQL atomic.

## 19. Cache đa tầng: L1 còn sống khi L2 chết, nhưng đừng bị ru ngủ

~~~mermaid
flowchart LR
    API["Request"] --> L1["Caffeine L1"]
    L1 -->|"valid hit"| Good["Return"]
    L1 -->|"miss/expired"| L2["Redis L2"]
    L2 -->|"Redis unavailable"| Gate["Source fallback gate"]
    Gate --> DB["DB / authority"]
    Gate --> Reject["shed / error / safe stale"]
~~~

Caffeine L1 có thể giúp phục vụ 80–95% reads khi Redis outage. Nhưng:

- Các entry L1 tiếp tục expire, nên **fallback load tăng theo thời gian**.
- 12 JVM có **những bản sao khác nhau** và không nhận invalidation khi event system cũng lỗi.
- Một entry có TTL vật lý còn nhưng **hard deadline hoặc permission epoch đã quá hạn**.
- Feature flag/security kill switch bị stale có thể gây lỗi chính sách.
- L1 cold trên pod mới/restart khiến một instance trút tải lên DB.

### 19.1. Không tự ghép hai CacheManager thành read-through

Spring `CompositeCacheManager` thường chọn một cache theo tên từ các manager, không tự xây pipeline **Caffeine → Redis → DB**. Nếu cần fallback L1→L2 rõ ràng, dùng cache decorator/service riêng đã test semantics GET/PUT/EVICT và error paths.

### 19.2. L1 stale và Redis unavailable

Nếu business cho phép stale-if-error, đọc L1 stale hợp lệ có thể tránh DB. Nhưng local object phải mang `loadedAt`, `hardExpiresAt`, tenant/projection/version và kiểm tra trong use case. Không dùng `expireAfterAccess` làm cơ chế hard freshness duy nhất: nhiều hits có thể kéo dài tuổi entry.

### 19.3. Khi Redis phục hồi

Không đồng loạt làm:

~~~text
all instances:
  clear entire L1
  reload entire catalog
  rebuild all Redis keys
~~~

Điều này có thể tạo **thundering herd**. Cần gradual ramp, jitter, limited prewarm, kiểm tra version, và không ghi đè result mới bằng LKG cũ.

## 20. Khi Redis đồng thời làm cache và hạ tầng bắt buộc

Một Redis Cluster có thể được dùng cho nhiều vai trò:

~~~text
Redis DB/cache keys:
  cache:course:...       -> dữ liệu tái tạo được
  session:...            -> session state
  limit:...              -> rate-limit counters
  lock:...               -> coordination
  config:current...      -> config revision pointer
~~~

Không được coi tất cả lỗi của những keys này đều là **cache unavailable → bypass tới PostgreSQL**. Nếu Redis giữ session hoặc limiter authority, nguồn dữ liệu thay thế phải **có cùng khả năng chứng minh trạng thái**; nếu không có, API liên quan cần fail-safe.

### 20.1. Redis session mất

Ứng dụng không thể xác thực session chỉ từ cookie ID nếu server-side state không đọc được. Không biến lỗi Redis thành “session được tin tưởng” hoặc “tự động login guest nhưng giữ role cũ”. Có thể trả 503/challenge phù hợp, tùy session protocol; cần phân biệt **không có session** với **không đọc được session**.

### 20.2. Rate limiting

Nếu Redis rate limiter lỗi, cho phép vô hạn requests có thể biến outage nhỏ thành lỗ hổng chống abuse. Fallback có thể là per-instance emergency limit chặt hơn, trusted gateway limiter hoặc reject requests theo policy. Per-instance limiter **không tương đương quota toàn cluster**; phải định rõ điều kiện cho phép và rủi ro.

### 20.3. Distributed locks

Một Redis lock chỉ bảo vệ **hiệu năng** khi duplicate loads được phép khác với lock bảo vệ **correctness** của một thao tác. Nếu lock chỉ chống stampede, có thể tạm mất coalescing nhưng cần bulkhead. Nếu lock là điều kiện bảo đảm “chỉ một writer publish snapshot”, không được bỏ lock rồi tiếp tục mà không có idempotency/fencing thay thế.

### 20.4. Tách failure domains và nguồn lực

Khi có thể, nên tách cache workloads khỏi critical session/limiter control planes hoặc cấu hình resource isolation phù hợp. Một hot key cache không nên làm Redis CPU/memory/network của session service bị nghẽn. Nếu buộc dùng cùng Redis, phải hiểu eviction policy, namespaces, ACL, maxmemory, persistence và blast radius.

## 21. Định nghĩa một policy engine thay vì catch mọi Exception

Tầng application có thể ra quyết định dựa trên loại request và năng lực nguồn, còn Redis adapter chỉ phát hiện lỗi hạ tầng.

~~~java
enum FailureChoice {
    READ_SOURCE,
    SERVE_APPROVED_STALE,
    REJECT
}

record FailureFacts(
    boolean authorizationVerified,
    boolean sourceHealthy,
    boolean sourceAdmissionAvailable,
    boolean enoughDeadline,
    boolean staleSnapshotValid,
    boolean strongRead,
    boolean staleAllowedByBusiness
) {}

final class CacheFailurePolicy {
    FailureChoice choose(FailureFacts facts) {
        if (!facts.authorizationVerified()) {
            return FailureChoice.REJECT;
        }

        if (facts.sourceHealthy()
                && facts.sourceAdmissionAvailable()
                && facts.enoughDeadline()) {
            return FailureChoice.READ_SOURCE;
        }

        if (!facts.strongRead()
                && facts.staleAllowedByBusiness()
                && facts.staleSnapshotValid()) {
            return FailureChoice.SERVE_APPROVED_STALE;
        }

        return FailureChoice.REJECT;
    }
}
~~~

Code trên là **một hàm policy thuần**, không hề thực hiện Redis GET hoặc DB query. `authorizationVerified` phải đến từ **đường bảo mật đáng tin**, không phải boolean do client gửi. `staleSnapshotValid` phải kiểm tra tenant, audience, sourceVersion, hard deadline và bản sao đã được xác minh. Nó không đơn thuần nghĩa là “Caffeine còn một object”.

### 21.1. Vì sao tách policy?

- Unit test có thể bao phủ mọi tổ hợp đúng/sai mà không cần Redis.
- Đội bảo mật/nghiệp vụ có thể review bảng quyết định.
- Cache adapter có thể đổi từ Redis sang provider khác mà không đổi chính sách.
- Observability có thể ghi lý do `REJECT` hoặc `SERVE_APPROVED_STALE` rõ.
- Tránh một `catch (Exception)` nằm ở 12 controller có chính sách khác nhau.

### 21.2. Đây chưa phải một fallback implementation

Trong thực tế, `sourceHealthy` chỉ là signal tức thời; source có thể lỗi sau khi được chọn. `sourceAdmissionAvailable` cần được **acquire atomically** lúc gọi source, không check boolean trước rồi cho tất cả request cùng vào. Với circuit breaker HALF_OPEN và concurrent traffic, phải xử lý retry/reject theo trạng thái cập nhật.

### 21.3. Fail-closed không đồng nghĩa hardcode 403

`REJECT` chỉ là decision. API layer phải mapping theo nguyên nhân:

| Lý do | HTTP response có thể phù hợp | Diễn giải |
| --- | --- | --- |
| Chưa authentication hợp lệ | 401 | Auth thực sự thất bại/chưa có |
| Đã xác minh không đủ quyền | 403 (hoặc masked 404 theo policy) | Authorization denial |
| Không xác minh được authority do outage | 503 | Service unavailable; **không cấp quyền** |
| Dependency đang quá tải, có giới hạn tạm | 429 hoặc 503 theo API contract | Có thể kèm Retry-After |
| Required version chưa thể đáp ứng | 503/409 tùy contract, semantics | Đừng giả 200 với stale |
| Cấu hình/cache lỗi nhưng source thành công | 200 | Trả result nguồn hợp lệ, metric fallback |

Không trả `Retry-After` tùy ý nếu không có một khoảng retry đáng tin hoặc rate-limit contract; `Retry-After` không bảo đảm lần sau sẽ thành công.

## 22. Cache-aside tường minh: fallback có kiểm soát

Khi rủi ro/độ mới phức tạp, explicit use case dễ quan sát hơn chỉ dựa vào annotation:

~~~java
public record CourseReadRequest(
    long tenantId,
    long courseId,
    Long requiredMinVersion
) {}

public record CourseEnvelope(
    CourseView value,
    long tenantId,
    long sourceVersion,
    Instant hardExpiresAt
) {}

public interface CourseCache {
    CacheRead<CourseEnvelope> get(CourseReadRequest request);
    void put(CourseReadRequest request, CourseEnvelope value);
}

public interface CourseSource {
    CourseEnvelope loadAtLeast(CourseReadRequest request);
}

public interface CourseAuthorization {
    void checkCanRead(AuthenticatedPrincipal principal,
                      CourseReadRequest request);
}
~~~

`CourseView` và `AuthenticatedPrincipal` là kiểu miền minh họa. Caller phải lấy principal từ authentication context đã được xác minh. Contract `loadAtLeast` phải có khả năng phân biệt source timeout, confirmed not found và cannot-meet-minimum-version.

### 22.1. Đường đọc minh họa

~~~java
public final class CourseReadUseCase {
    private final CourseCache cache;
    private final CourseSource source;
    private final CourseAuthorization auth;
    private final SourceFallbackGate sourceGate;
    private final Clock clock;

    public CourseView read(CourseReadRequest request,
                           AuthenticatedPrincipal principal)
            throws Exception {
        auth.checkCanRead(principal, request);

        boolean strongRead = request.requiredMinVersion() != null;
        boolean redisFailed = false;

        if (!strongRead) {
            CacheRead<CourseEnvelope> outcome = cache.get(request);
            if (outcome instanceof CacheHit<?> hit
                    && hit.value() instanceof CourseEnvelope envelope
                    && envelope.tenantId() == request.tenantId()
                    && clock.instant().isBefore(envelope.hardExpiresAt())) {
                return envelope.value();
            }
            redisFailed = outcome instanceof CacheUnavailable<?>;
        }

        CourseEnvelope fresh = sourceGate.call(
            () -> source.loadAtLeast(request));

        if (fresh.tenantId() != request.tenantId()
                || !clock.instant().isBefore(fresh.hardExpiresAt())
                || (request.requiredMinVersion() != null
                    && fresh.sourceVersion() < request.requiredMinVersion())) {
            throw new ConsistencyNotSatisfiedException();
        }

        if (!strongRead && !redisFailed) {
            try {
                cache.put(request, fresh);
            } catch (RuntimeException cachePutFailure) {
                recordCachePutFailure(cachePutFailure);
            }
        }

        return fresh.value();
    }
}
~~~

Đây là **mã minh họa trách nhiệm**, chưa phải class copy-paste: cần import, constructor/wiring, kiểu `ConsistencyNotSatisfiedException`, `recordCachePutFailure` và error mapper. `sourceGate.call` chỉ giới hạn concurrent source loads trong một JVM; đường source cần timeout, circuit breaker và kiểm soát capacity toàn cụm.

**Điểm cần nhìn kỹ:**

1. **Auth trước cache hit** — không bỏ qua khi Caffeine/Redis có data.
2. Strong read bypass cache và gọi source có version contract.
3. Cache error được phân biệt với miss; khi Redis đã lỗi, ví dụ không tiếp tục `put` để tránh timeout bổ sung.
4. Source vẫn phải trả đúng tenant/version/hard deadline.
5. Chỉ nuốt lỗi `put` trong kịch bản **đọc metadata tái tạo được**, không áp dụng cho publish bắt buộc/permission state.

### 22.2. Điểm nâng cấp cho production

Service trên chưa xử lý source bị overload, fallback stale hợp lệ, Redis/Caffeine nhiều tầng hoặc single-flight theo key. Với cache `get` trả lỗi như một exception thay vì `CacheUnavailable`, adapter phải **bắt lỗi provider ở đúng boundary** rồi chuyển thành typed outcome; không để `try/catch` làm mất phân biệt data corruption và source timeout.

### 22.3. Không return stale khi source vừa trả kết quả nhạy cảm mới hơn

Nếu source xác nhận course bị unpublish hoặc permission bị revoke, không được quay về LKG chỉ vì result mới “khó dùng”. Stale-if-error chỉ dành cho **lỗi thật** và stale policy đã chấp thuận, không dùng để phủ nhận business update.

## 23. Spring CacheErrorHandler: không nuốt mọi operation một cách mù quáng

Spring Cache hỗ trợ `CacheErrorHandler` cho những lỗi phát sinh khi thực hiện cache operations qua abstraction. Một implementation có thể xử lý `get` khác `put`, `evict` và `clear`:

~~~java
import org.springframework.cache.Cache;
import org.springframework.cache.interceptor.CacheErrorHandler;

public final class SelectiveCacheErrorHandler
        implements CacheErrorHandler {

    @Override
    public void handleCacheGetError(
            RuntimeException exception, Cache cache, Object key) {
        recordCacheFailure("GET", cache.getName(), exception);
        // Chỉ nuốt lỗi đọc đối với cache metadata tùy chọn;
        // method @Cacheable có thể chạy như một cache miss.
    }

    @Override
    public void handleCachePutError(
            RuntimeException exception, Cache cache,
            Object key, Object value) {
        recordCacheFailure("PUT", cache.getName(), exception);
        // Chỉ bỏ lỗi nếu đây là cache put best-effort.
    }

    @Override
    public void handleCacheEvictError(
            RuntimeException exception, Cache cache, Object key) {
        recordCacheFailure("EVICT", cache.getName(), exception);
        throw exception;
    }

    @Override
    public void handleCacheClearError(
            RuntimeException exception, Cache cache) {
        recordCacheFailure("CLEAR", cache.getName(), exception);
        throw exception;
    }

    private void recordCacheFailure(
            String operation, String cacheName, RuntimeException error) {
        // Instrument theo operation/cache name, KHÔNG log full key/token.
    }
}
~~~

Ví dụ cố ý phân biệt **best-effort GET/PUT** với **invalidation lỗi cần được nhìn thấy**. Tuy nhiên chỉ `throw` khi EVICT lỗi **không chứng minh rollback DB**, nhất là khi method đã commit. Ở hệ có outbox/eventual invalidation contract, có thể dùng handler khác và ghi durable retry intent theo protocol. Đừng dùng một global handler cho permission/session và public catalog nếu policy khác nhau.

### 23.1. Wiring qua CachingConfigurer

~~~java
@Configuration
@EnableCaching
class CacheErrorHandlingConfiguration implements CachingConfigurer {

    @Override
    public CacheErrorHandler errorHandler() {
        return new SelectiveCacheErrorHandler();
    }
}
~~~

Đoạn code minh họa Spring CachingConfigurer trong các phiên bản tương thích; kiểm tra imports, dependency injection, các bean `CacheManager`/`CacheResolver` và cách Spring version ứng dụng đăng ký cấu hình. Một handler được đăng ký toàn cục có thể ảnh hưởng nhiều cache names; policy cần phân biệt operation, cache family và mức độ nhạy cảm.

### 23.2. Vì sao nuốt get exception có thể gây tải DB bất ngờ?

~~~text
GET Redis lỗi -> CacheErrorHandler nuốt lỗi
  -> @Cacheable gọi method nguồn
  -> 12 JVM × hàng nghìn requests đều query DB
~~~

Handler chỉ đổi **đường exception**, không tự cung cấp bulkhead hay single-flight cho method. Nếu annotation được đặt trực tiếp lên repository method, cần chắc rằng source method có **bounded execution** hoặc đưa logic vào một use case có admission control.

### 23.3. Vì sao nuốt evict exception rủi ro?

~~~java
@CacheEvict(cacheNames = "coursePublicV3", key = "#courseId")
public void updateCourse(long courseId, CourseUpdate change) {
    repository.update(courseId, change);
}
~~~

Nếu cache eviction ném lỗi sau khi DB đã commit, việc handler nuốt nó có thể khiến caller nghĩ toàn bộ việc cập nhật đã được phản ánh ở cache. Trả lỗi cũng có thể gây client retry update đã commit. Cần thiết kế **idempotency ở command, outbox và freshness fences** thay vì chỉ đổi return của handler.

### 23.4. Nếu Redis là critical dependency, tách CacheManager/adapter

Một `CacheErrorHandler` “fail open” cho `publicCourseCache` không nên làm `sessionCache` hoặc `permissionCache` nuốt lỗi. Tách cache managers, namespaces, adapters và security gates khi phù hợp; với critical state, **đừng giả vờ provider chỉ là cache tùy chọn**.

### 23.5. Hạn chế của abstraction

`CacheErrorHandler` chủ yếu xử lý lỗi khi interceptor thực thi các cache operations tương ứng. Nó không tự bắt tất cả lỗi mạng của mọi `RedisTemplate` gọi thủ công, không biết business result có hợp lệ, không đồng bộ event bus và không thay DB/source circuit breaker. Với `@Cacheable(sync=true)`, loading semantics phụ thuộc `Cache` provider; không tự kết luận exception path giống hệt multi-layer cache-aside tự viết. Test đúng Spring Framework/Boot/Caffeine/Redis versions đã triển khai.

## 24. Spring Cache và @Cacheable: cân nhắc độ mới trên hit

~~~java
@Cacheable(
    cacheNames = "publicCourseV3",
    key = "#tenantId + ':' + #courseId",
    unless = "#result == null"
)
public CourseView getCourse(long tenantId, long courseId) {
    return repository.loadPublicCourse(tenantId, courseId);
}
~~~

Đây là ví dụ cho dữ liệu public. Nếu cache GET lỗi và handler cho bypass, method có thể chạy. Nhưng nếu cache HIT, **method không chạy**, nên authorization/consistency checks đặt bên trong method có thể bị bỏ qua.

### 24.1. Condition/unless không là fallback engine

- `condition` được đánh giá trước cache lookup và có thể bypass cache cho strong read.
- `unless` đánh giá sau result, veto cache put; không xác minh cached hit.
- `sync=true` của `@Cacheable` không hỗ trợ `unless` theo giới hạn Spring Cache.
- TTL/expiry ở Caffeine/Redis không tự giới hạn permission revocation hay source version.

Nếu cần quyết định stale/fail-open/fail-closed **theo result, source health và deadline trên mỗi request**, explicit service/Cache port thường dễ audit hơn một annotation dài.

### 24.2. Source loader không nên ném lỗi thành null

~~~java
// Anti-pattern:
try {
    return repository.loadPublicCourse(tenantId, courseId);
} catch (DataAccessException ex) {
    return null;
}
~~~

Một null có thể bị HTTP layer hiểu là `404` và `unless="#result == null"` chỉ ngăn lưu null, **không sửa việc báo sai là resource không tồn tại**. Giữ source error tường minh để map 503/timeout đúng.

### 24.3. Self-invocation và @EnableCaching

Gọi `this.getCourse(...)` từ cùng bean thường bypass Spring proxy, nên annotation cache/error handler không hoạt động như mong muốn. Bảo đảm caching được bật, method được gọi qua Spring-managed bean, và test qua Spring context. Không kết luận policy từ test khởi tạo service bằng `new` rồi gọi trực tiếp.

## 25. Quyết định ứng dụng khi Redis phục hồi

Redis phục hồi không có nghĩa **ngay lập tức tất cả cached values hợp lệ**. Cần xét:

- Có operations PUT/DEL nào timeout với **outcome không chắc chắn**?
- Có invalidation events đang backlog?
- Caffeine L1 ở JVM nào còn revision cũ?
- Có config/permission policy mới chưa publish?
- Redis failover/restore có rollback generation/current version không?
- Có loader fallback từ replica chậm đã bắt đầu trước outage chưa?

### 25.1. Phục hồi từng bước

~~~text
1. Xác minh Redis availability + latency bằng probe hạn chế.
2. HALF_OPEN cho số lượng requests nhỏ.
3. Reconcile pending invalidation và current generation/revision.
4. Bắt đầu cho cache GET ở scope đã xác minh.
5. Bật cache PUT/load với concurrency giới hạn, version fencing.
6. Gradually increase traffic, theo dõi Redis/DB p99.
7. Prewarm keys hot cần thiết; không quét/reload toàn bộ vô hạn.
8. Chỉ đánh dấu fully recovered khi freshness và backlog đạt SLO.
~~~

Một circuit breaker CLOSED sau vài probe thành công không thay thế bước đối soát dữ liệu. Hệ có thể **available nhưng stale**.

### 25.2. Chặn retry storm khi half-open

Mỗi JVM nên có giới hạn probes, jitter và retry budget. Nếu 12 instances cùng chuyển HALF_OPEN rồi đồng thời bắn hàng nghìn request, Redis vừa hồi phục có thể bị quá tải lần nữa.

### 25.3. Nếu cache đã lỗi một phần

Với Redis Cluster, vài hash slots có thể bị ảnh hưởng trong khi phần khác vẫn hoạt động; client có thể gặp timeout, MOVED/ASK trong reshard, node failover, replica lag. Không suy từ ping một node rằng **tất cả keys/operations** đã ổn. Test end-to-end GET/SET/DEL trên những cache families/slots đại diện theo quyền vận hành.

## 26. Runtime flags và emergency degradation

Có thể dùng cấu hình để điều khiển chế độ:

~~~text
cache_mode:
  NORMAL:
    use L1 + Redis L2 + source
  REDIS_BYPASS:
    use valid L1 + bounded source fallback
  DEGRADED_PUBLIC_ONLY:
    reject costly searches, allow small public catalog reads
  SOURCE_PROTECTED:
    do not start new expensive source loads
  RECOVERY:
    slowly reopen Redis and reconcile invalidation
~~~

Đây là mô hình state machine logic, **không phải file config chuẩn**. Việc chuyển mode phải có ownership, quyền thao tác, metrics và rollback. Nếu control plane của mode cũng phụ thuộc cùng Redis đang outage, cần **đường điều khiển không cùng failure domain**.

### 26.1. Không dùng một kill switch làm mọi thứ fail-open

`cache.enabled=false` có thể bật bypass vô hạn và làm DB quá tải. Một fallback mode an toàn phải **đồng thời** áp source admission limits và các rule reject/degrade, không chỉ bỏ qua Redis operations.

### 26.2. Không làm yếu security policy bằng config nhanh

Một emergency flag “skipAllAuthorization” không phải failover cache hợp lệ. Trong outage, có thể tắt một chức năng tạm thời hoặc trả 503, nhưng không được tự bỏ quyền kiểm tra tài khoản.

### 26.3. Health/readiness gates

Với API công khai và nguồn độc lập còn khỏe, Redis lỗi có thể không làm liveness thất bại vì app vẫn có khả năng phục vụ có kiểm soát. Với service mà Redis nắm session/quota authority, readiness có thể cần phản ánh không thể xử lý. Phân biệt **liveness (process sống)**, **readiness (có đủ điều kiện nhận traffic)** và **dependency health**; không restart hàng loạt pods khi chỉ Redis gặp sự cố.

## 27. Các lỗi thiết kế thường gặp

### 27.1. “Redis lỗi thì DB” không có giới hạn

Gây fallback stampede, cạn connection pool và làm outage lan sang nguồn. Thêm deadline, bulkhead, single-flight, circuit breaker, rate/load shedding và đo capacity.

### 27.2. “Redis lỗi thì return null”

Lẫn cache error với NOT_FOUND, có thể trả sai 404 hoặc negative cache sai. Dùng typed outcomes, map lỗi rõ ràng.

### 27.3. “Cache GET lỗi thì trả stale bất kỳ”

Có thể trả dữ liệu quá hard age, sai tenant hoặc permission bị revoke. Chỉ stale có provenance, deadline, authorization, version và policy.

### 27.4. “PUT lỗi không sao” áp cho cả publish policy

Best-effort put metadata khác với publish một revision cấu hình bắt buộc. Cần xác định operation nào là **tối ưu tùy chọn**, operation nào thuộc giao thức correctness.

### 27.5. “Evict lỗi thì cũng thành công”

Cached permission/query result có thể còn cũ. Dùng outbox, invalidation retry, version/generation fences và đảm bảo theo contract.

### 27.6. “Trả 503 sẽ rollback DB write”

Không đúng nếu method đã commit. Client retry còn có thể tạo duplicate business operation. Cần idempotency keys, commit-aware result và reconciliation.

### 27.7. “Đọc replica là đọc nguồn nên chắc chắn mới”

Replica có lag; stale từ replica được PUT vào Redis sẽ khuếch đại sự chậm đó. Kiểm tra watermark/sourceVersion.

### 27.8. “Circuit breaker OPEN là đã bảo vệ DB”

Breaker Redis chỉ ngăn Redis calls; fallback requests vẫn đổ vào DB. Source bulkhead là lớp riêng.

### 27.9. “L1 hit nghĩa là an toàn trong outage”

L1 có thể giữ value cũ/khác scope hoặc thiếu invalidation; phải check hard age/permission/version trên đường phục vụ.

### 27.10. “Một lần Redis PING OK là phục hồi”

PING không xác nhận key schema, slot routing, writeability, revisions, event backlog hoặc L1 coherence. Recovery cần đo operation thực và reconcile.

## 28. Observability: nhìn thấy thất bại của cache và tác động lan truyền

Nếu CacheErrorHandler nuốt GET exception mà không ghi metric, hệ có thể trải qua outage Redis trong nhiều giờ nhưng dashboard vẫn báo API `200`. Cần **nhận diện được fallback** cả khi user chưa thấy lỗi, và biết database đang chịu tải tăng bao nhiêu.

| Metric minh họa | Nguồn đo | Vì sao quan trọng |
| --- | --- | --- |
| `cache_operation_total{op,outcome,tier}` | Adapter | GET HIT/MISS/ERROR, PUT/EVICT errors |
| `cache_operation_duration_seconds` | Adapter | Redis/Caffeine p95/p99 |
| `redis_cache_timeout_total` | Client/adapter | Phát hiện timeout theo cache family |
| `redis_circuit_state` | Circuit breaker | CLOSED/OPEN/HALF_OPEN |
| `redis_circuit_rejected_total` | Breaker | Số lượt bypass nhanh khi OPEN |
| `cache_fallback_attempt_total` | Application | Có bao nhiêu requests vào fallback |
| `cache_fallback_success_total` | Application | Fallback source thực sự hoàn tất |
| `cache_fallback_reject_total{reason}` | Application | Deadline/capacity/security/correctness |
| `cache_stale_served_total` | Application | Đang dùng stale-if-error bao nhiêu |
| `cache_stale_age_seconds` | Application | Tuổi data đã phục vụ |
| `source_fallback_inflight` | Bulkhead | Số source calls đồng thời |
| `source_bulkhead_reject_total` | Bulkhead | Mức load shedding |
| `source_fallback_wait_seconds` | Queue/gate | Có queueing vượt budget? |
| `source_load_total` | Source adapter | Lượng DB/service reads thật |
| `db_pool_wait_seconds` | Pool | Connection pool pressure |
| `db_active_connections` | Pool | Có chèn ép write path không |
| `api_request_duration_seconds` | HTTP | End-to-end p50/p95/p99 |
| `api_response_total{status,route}` | HTTP | Tỷ lệ 200/429/503/403 |
| `cache_invalidation_retry_total` | Event consumer | DEL/clear thất bại đang chờ |
| `cache_invalidation_lag_seconds` | Commit → active readers | Freshness SLO |
| `cache_stale_fill_rejected_total` | Publish adapter | Loader cũ bị fence |
| `permission_freshness_violation_total` | Security monitoring | Tín hiệu bảo mật cần xử lý |
| `outbox_backlog_events` | Publisher | Pending invalidation |
| `cache_recovery_probe_failures_total` | Breaker probe | Redis recovery chưa vững |

Tên trên mang tính **gợi ý**, không khẳng định Spring Cache, Caffeine, Redis hay Micrometer tự có tất cả. Các metric về decision/freshness thường phải được đo ở application và event protocol.

### 28.1. Không dùng full key, credential làm metric labels

Không gắn courseId, userId, access token, cookie, full URL có query nhạy cảm vào labels cardinality cao. Nhóm theo route template, cache name, tier, outcome, error class và size bucket. Khi debug hot key, dùng sampling/masking và quyền truy cập phù hợp.

### 28.2. Ba tỷ lệ riêng

~~~text
Cache hit ratio = valid cache hits / actual cache lookups

Fallback rate = requests entered fallback / eligible requests

Fallback success rate = source fallback successes / fallback attempts
~~~

Khi circuit Redis OPEN, nhiều requests bypass **không thật sự lookup Redis**. Không biến chúng thành Redis cache misses rồi kết luận hit ratio rơi về 0; cần báo **availability, eligibility/bypass và source avoidance** riêng.

### 28.3. Alert theo tác động, không chỉ Redis CPU

Ví dụ điều kiện alert:

~~~text
Redis GET error > bình thường trong một cửa sổ đủ mẫu
AND fallback attempts tăng

Source bulkhead rejects > 0 kéo dài
OR DB pool wait vượt SLO
OR 503/429 rate tăng
OR invalidation lag vượt freshness budget
OR stale served gần hard deadline
~~~

Không dùng một ngưỡng cố định cho mọi service; lấy baseline từ workload, active instances và yêu cầu nghiệp vụ. Với security stale violation, có thể cần xử lý ngay ngay cả khi traffic rất nhỏ.

### 28.4. Tracing một request fallback

Một trace nên cho thấy:

~~~text
http.request
  auth.verify (PASS)
  cache.l1.get (MISS)
  cache.redis.get (TIMEOUT, bounded)
  fallback.policy (READ_SOURCE)
  source.bulkhead.acquire (GRANTED)
  source.db.read (SUCCESS, revision 43)
  response (200)
~~~

Không log bytes payload cá nhân hoặc credentials trong trace attributes. Gắn sourceVersion/epoch ở dạng an toàn khi thật sự phục vụ việc xác minh freshness.

## 29. Ma trận kiểm thử fault-tolerance đầy đủ

Test nên bao phủ **lỗi cache riêng lẻ, tải toàn cụm và correctness**. Không chỉ viết một unit test mock Redis exception rồi assert method trả 200.

| Ca kiểm thử | Dàn dựng | Điều phải chứng minh |
| --- | --- | --- |
| GET MISS bình thường | Key không có, Redis khỏe | Source load, miss metric, put theo policy |
| GET timeout | Redis GET chờ quá timeout | Fallback đúng policy, đo error không phải miss |
| Connection refused | Redis unavailable | Circuit OPEN, nguồn vẫn được bảo vệ |
| Cluster partial failure | Một nhóm slots lỗi | Không cho rằng PING khác slot là đủ |
| Redis redirect | MOVED/ASK khi reshard | Client xử lý hợp lệ, bounded retry |
| Payload decode lỗi | Cache value sai schema | Không dùng value lỗi; metric, source fallback khi an toàn |
| PUT timeout | Source đã trả DTO public | Request có thể thành công nếu put best-effort |
| PUT timeout critical publish | Publish config cần xác nhận | Không báo “publish toàn cụm xong” nếu chưa đạt |
| EVICT timeout | DB commit v43, key có v42 | Retry/outbox/fencing; không trả stale trái contract |
| CLEAR thất bại | Query cache còn generation cũ | Không silently xác nhận đã invalidate |
| Outcome uncertain | Redis thực hiện DEL nhưng reply mất | Retry idempotent, không suy từ timeout |
| Redis DOWN + DB healthy | Catalog public | Bounded fallback thành công trong budget |
| Redis DOWN + DB slow | Query 2 s, request deadline 300 ms | Không kéo dài request vô hạn |
| Redis DOWN + DB saturated | Bulkhead không còn permit | Reject/degrade, không đổ thêm query |
| Source breaker OPEN | Nguồn cũng lỗi | Không retry source thác lũ |
| L1 HIT hợp lệ | Redis DOWN, L1 còn hard age | Trả đúng scope, tránh nguồn |
| L1 stale được phép | Public catalog vừa soft expire | Trả stale trong hard deadline |
| L1 stale không được phép | Payment/permission snapshot | Từ chối hoặc nguồn authoritative |
| Hard age đã quá | L1 value còn memory | Không trả stale vượt deadline |
| Auth trên HIT | User không còn quyền | Không trả cached private value |
| Auth authority unavailable | Không xác minh được quyền | Không default ALLOW |
| Session Redis DOWN | Session không đọc được | Không coi session ID hợp lệ tự động |
| Limiter Redis DOWN | Chống abuse mất counter | Emergency limiter/reject theo policy |
| Read-your-writes | Cần v43, replica v42 | Không trả v42 HTTP 200 |
| Replica fallback stale | Redis hồi, loader v42 cố PUT | Version fence chặn |
| Stale fill sau DEL | Loader v42 hoàn tất sau invalidate | Không làm bẩn cache thế hệ mới |
| Concurrent hot key | 100 requests cùng key | Source load coalescing/budget |
| Nhiều JVM | 12 instances Redis DOWN | Không vượt tổng DB concurrency |
| Pod autoscale | Số instances tăng từ 12 → 24 | Global source budget vẫn đúng |
| Retry storm | Redis lỗi 100% | Retry và probe nằm trong budget |
| HALF_OPEN recovery | Redis hồi một phần | Chỉ cho traffic thăm dò, không overload |
| Recovery với outbox backlog | Pending DELETE events | Reconcile trước khi tin cached reads quan trọng |
| Redis generation reset | Restore state cũ | Không tái dùng key revision cũ |
| DB rollback | Cache invalidation trước commit | Không tạo stale refill trái policy |
| Write commit rồi evict lỗi | Client retry operation | Idempotency ngăn duplicate write |
| CacheErrorHandler GET | Exception swallowed ở public cache | Source method bị giới hạn bằng bulkhead |
| CacheErrorHandler EVICT | Exception surfaced | Không mặc định DB rollback; xử lý riêng |
| Spring self-invocation | `this.cachedMethod()` | Detect AOP bypass |
| Caffeine L1 multi-instance | Một node giữ value cũ | Không vượt stale/security SLO |
| Config kill-switch | Redis DOWN khi cần tắt feature | Không dựa vào stale ALLOW |
| Negative cache | Source trả confirmed NOT_FOUND | TTL/invalidation đúng, không cache timeout |
| HTTP personal response | Backend dùng cache nhưng response private | Không shared CDN stale result |

### 29.1. Unit test thuần cho policy

~~~java
@Test
void rejectsWhenAuthorizationCannotBeVerified() {
    var facts = new FailureFacts(
        false, true, true, true, false, false, false);
    assertEquals(
        FailureChoice.REJECT,
        new CacheFailurePolicy().choose(facts));
}

@Test
void usesSourceOnlyWhenDeadlineAndCapacityAllow() {
    var facts = new FailureFacts(
        true, true, true, true, false, false, false);
    assertEquals(
        FailureChoice.READ_SOURCE,
        new CacheFailurePolicy().choose(facts));
}

@Test
void staleNeverOverridesStrongRead() {
    var facts = new FailureFacts(
        true, false, false, false, true, true, true);
    assertEquals(
        FailureChoice.REJECT,
        new CacheFailurePolicy().choose(facts));
}
~~~

Ví dụ JUnit 5 giả định import đầy đủ và các lớp ở phần 21 hiện diện trong project. Đây là **unit test của policy**, chưa chứng minh Redis/DB timeout, breaker hoặc bulkhead hoạt động.

### 29.2. Integration test bằng proxy và Redis thực

Với Spring, tạo một cache namespace/test Redis cô lập. Dàn dựng Redis timeout hoặc ngắt kết nối trong môi trường test được phép, gọi method qua Spring-managed bean, kiểm tra:

1. GET error được ghi metric, fallback gọi nguồn đúng số lần giới hạn.
2. PUT error không làm request public thất bại nếu best-effort.
3. EVICT error không bị “nuốt” khi policy yêu cầu invalidation bắt buộc.
4. L1 local entry không bị kéo quá hard age khi Redis unavailable.
5. Đường request có `requiredMinVersion` không trả replica cũ.
6. HTTP 200/503/403/429 đúng theo nguyên nhân.

Không dùng một fake `CacheManager` luôn trả miss để kết luận Redis Cluster failover hoạt động. Test contract bằng fake ở unit; test fault behavior trên Redis client/provider thực.

### 29.3. Test tải nguồn toàn cụm

~~~text
Baseline: 12 JVM, 18.000 GET/s, DB reads ~360/s.
Inject Redis L2 failure ở test environment.
Observe:
  fallback attempts/s
  Caffeine hit ratio theo thời gian
  DB reads/s và pool wait
  source bulkhead rejects
  API p95/p99 và 429/503
  circuit breaker state
  rejected stale/invalid permission reads
~~~

Giả lập trong môi trường có kiểm soát, không ngắt Redis production chỉ để test. Kết thúc bằng Redis recovery, backlog reconciliation và kiểm tra source trở về mức bình thường.

### 29.4. Test race bằng barrier

~~~text
1. Loader A bắt đầu đọc source v42, dừng trước Redis PUT.
2. Writer B COMMIT v43, outbox ghi invalidation.
3. Redis DEL lỗi hoặc event retry chậm.
4. Consumer advance generation lên g43.
5. Loader A hoàn tất.
ASSERT: Không cache v42 dưới generation g43.
ASSERT: Client cần minVersion=43 không nhận v42.
ASSERT: Không thể coi DEL timeout là chứng minh cache đã sạch.
~~~

Sử dụng latch/barrier và transaction test với hai connection độc lập; không dựa `Thread.sleep` để hy vọng race xuất hiện.

## 30. Incident runbook: Redis timeout và DB bắt đầu nghẽn

Một runbook cần có hành động cụ thể, giới hạn và người chịu trách nhiệm.

### 30.1. Giai đoạn phát hiện

1. Nhìn Redis GET/PUT/EVICT error rate, timeout distribution, circuit breaker state.
2. So baseline L1 hit, L2 hit, API p95/p99 và DB reads/s.
3. Xác định Redis lỗi toàn cluster, partial slots, một region hay chỉ một client pool.
4. Kiểm tra bất thường ở permission, session, rate limiter và invalidation backlog **trước khi bật cache bypass rộng**.

### 30.2. Giai đoạn bảo vệ nguồn

1. Giới hạn fallback concurrency cho public queries; giữ capacity cho write-critical workloads.
2. Tắt retries vô ích hoặc chuyển Redis breaker OPEN có probe có kiểm soát.
3. Bật L1/local LKG **chỉ** cho families được stale trong hard deadline.
4. Tạm shed expensive search endpoints hoặc giảm page size/feature theo contract.
5. Nếu không còn source budget, trả lỗi có kiểm soát thay vì tự vượt pool.

### 30.3. Giai đoạn bảo đảm đúng đắn

1. Đánh dấu những key families có pending EVICT/generation changes.
2. Kiểm tra read-your-writes và auth vẫn gọi nguồn có thẩm quyền.
3. Không phục vụ stale permission sau revoke.
4. Giữ outbox, retry intent, commit/source versions để đối soát.
5. Nếu không xác minh session/rate limiter, áp fail-safe của từng subsystem.

### 30.4. Giai đoạn phục hồi

1. Redis latency/commands ổn dưới probe, không chỉ PING.
2. Reconcile revisions/invalidation events/namespace migration.
3. HALF_OPEN Redis, tăng tỷ lệ traffic từ từ, prewarm top keys có ngân sách.
4. Theo dõi Redis CPU/memory, DB pool recovery và p99.
5. Tắt degraded mode theo thứ tự bảo đảm DB còn đủ headroom.
6. Postmortem: nguyên nhân gốc, propagation, có rò rỉ/stale hay không, test missing, cải thiện budget.

### 30.5. Không thao tác phá hủy bừa bãi

Tránh `FLUSHALL` hoặc `KEYS *` trên Redis production chỉ để “reset cache cho sạch”, nhất là khi Redis chứa session, limiter hoặc lock. Nếu cần invalidation diện rộng, dùng namespace/generation theo family, SCAN có budget, runbook, quyền vận hành và đánh giá blast radius.

## 31. Bài tập tình huống: nên tiếp tục hay từ chối?

Nền tảng học trực tuyến có:

- 12 Spring Boot instances với Caffeine L1 TTL 30 giây, Redis L2 TTL 120 giây.
- PostgreSQL primary/read replica; replica có thể trễ vài giây.
- 18.000 GET/s, L1 hit 80%, L2 hit 90% trên L1 misses.
- Source đang xử lý 360 reads/s từ cache misses, năng lực bổ sung an toàn khoảng **1.200 reads/s** khi Redis mất.
- `/api/public/categories`: catalog công khai, chấp nhận stale tối đa 120 giây từ source verification.
- `/api/me/enrollments`: dữ liệu cá nhân, phải kiểm tra quyền.
- `POST /api/enrollments`: enforce quota và version policy trong DB transaction.
- `/api/auth/session`: Redis hiện đang là session store, không có session authority tương đương.
- Một admin vừa revoke quyền course của user A, nhưng event invalidation vẫn nằm trong outbox backlog.
- Redis bắt đầu timeout; nhóm bật global CacheErrorHandler nuốt mọi GET/PUT/EVICT error.

Sau ba phút Redis outage, DB pool wait tăng mạnh. Một số Caffeine L1 vẫn giữ dữ liệu permission cũ. Đội vận hành đề xuất:

~~~java
try {
    return redis.get(key);
} catch (Exception anyError) {
    return repository.load(key); // Không giới hạn tải/độ mới.
}
~~~

Nhóm khác đề xuất trả `HTTP 503` cho **mọi endpoint**, kể cả public catalog, cho tới khi Redis khỏe.

### Câu hỏi

1. Hai đề xuất trên sai ở những điểm nào? Có phần nào đúng với một loại request cụ thể?
2. Tính source reads/s khi cache khỏe, Redis L2 down nhưng L1 hit 80%, và cả L1/L2 không dùng được.
3. Với nguồn chỉ có 1.200 reads/s bổ sung an toàn, fallback tự do có được phép không?
4. Trong lúc DB còn capacity, public catalog nên bypass Redis theo điều kiện gì?
5. Khi DB hết budget, public catalog có thể dùng stale L1 không? Những điều kiện nào phải kiểm tra?
6. Với `/api/me/enrollments`, vì sao `Cache-Control: no-store` trên HTTP response không giải quyết permission stale trong Caffeine?
7. Với session Redis down, có thể default ALLOW cookie session ID không? Nếu không, API nên xử lý theo nguyên tắc nào?
8. Sau admin revoke, EVICT Redis lỗi; có được thông báo “quyền đã thu hồi trên mọi reader” không?
9. Client yêu cầu sourceVersion=43, replica chỉ v42. Hệ nên trả v42 để có HTTP 200 không?
10. Vì sao circuit Redis OPEN chưa đủ bảo vệ PostgreSQL? Các giới hạn bổ sung là gì?
11. Nếu writer commit trước khi invalidation lỗi, tại sao trả 503 không đảm bảo UPDATE rollback?
12. Đề xuất những hành động recovery để không tạo second outage ngay lúc Redis vừa hồi.
13. Chọn ít nhất mười metric và tám ca test cần triển khai trước production.

### 31.1. Gợi ý lời giải

**1.** Đề xuất “fallback mọi request” không giới hạn source QPS, không biết quyền/version, không phân biệt cache error và miss. Đề xuất “503 mọi endpoint” gây outage không cần thiết cho public metadata khi DB khỏe và có budget. Phải phân loại theo API/operation và năng lực nguồn.

**2.** Khỏe: \(18{,}000\times0.2\times0.1=360\) reads/s. Redis down, L1 hit 80%: \(18{,}000\times0.2=3{,}600\) reads/s. Cả L1/L2 unavailable: 18.000 reads/s. Tương ứng khoảng **1×, 10×, 50×**.

**3.** Không. Từ baseline 360/s lên 3.600/s là **3.240 source reads/s tăng thêm**, cao gấp **2,7 lần** ngân sách bổ sung 1.200/s. Cần concurrency/rate admission theo toàn hệ, single-flight, LKG hợp lệ cho public catalog và load shedding.

**4.** Có authentication/authorization tương ứng, source khỏe, deadline đủ, source admission được cấp và đường nguồn đáp ứng freshness. Cache GET error phải được ghi metric; nếu Redis OPEN không tiếp tục PUT quá nhiều.

**5.** Có thể nếu business cho phép stale, entry đúng tenant/locale/projection, đã validate, chưa vượt `hardExpiresAt`, permission không bị bỏ qua và không yêu cầu strong version. Nếu không có bản stale hợp lệ, reject.

**6.** HTTP no-store chỉ yêu cầu HTTP caches tuân thủ không lưu; Caffeine server-side không chịu nó. Nếu service lấy cached ALLOWED cũ hoặc auth nằm trong method `@Cacheable` bị skip trên hit, API vẫn có thể trả sai. Cần authoritative revocation check/permission epoch và invalidation L1/L2.

**7.** Không. Session ID tự nó không chứng minh phiên còn hợp lệ. Chuyển sang authority tin cậy khác nếu có; nếu không, fail-safe theo protocol, không tự cấp quyền.

**8.** Không nếu không có cơ chế bảo đảm. Outbox chỉ ghi intent; invalidation backlog và L1 stale có thể còn. Cần version/epoch fence, gate đủ mới và đo propagation theo security SLO.

**9.** Không nếu request yêu cầu read-your-writes. Route primary/chờ replica đạt watermark; nếu không đáp ứng deadline, trả lỗi consistency/availability phù hợp.

**10.** Breaker OPEN ngăn Redis calls, nhưng fallback vẫn có thể gọi DB. Cần bulkhead, rate limiting, bounded queue, deadline, source health/circuit, coalescing và priority isolation.

**11.** DB commit đã hoàn tất trước khi cache eviction error. Trả 503 không quay ngược commit và có thể khiến client retry gây duplicate write. Cần idempotent command, outbox/reconciliation và API contract kết quả.

**12.** Probe thấp, reconcile invalidation/revisions, HALF_OPEN giới hạn, gradual ramp, limited prewarm, version fencing và theo dõi p99/DB headroom.

**13.** Metric: Redis GET errors, circuit state, fallback attempts/success/rejects, source inflight, bulkhead rejects, DB QPS/pool wait, p95/p99, stale served/age, invalidation lag, stale-fill rejects, outbox backlog, auth violations. Test: GET timeout, PUT error, DEL uncertain, auth on L1 hit, replica lag, strong read, multi-JVM fallback overload, source breaker, LKG hard deadline, Redis recovery, event backlog, session fail-safe.

## 32. Checklist lựa chọn tiếp tục hay từ chối khi cache lỗi

~~~text
Đã xác định Redis ở đây là cache optional hay critical session/limiter/lock authority?
Đã phân biệt lỗi cache GET, PUT, EVICT, CLEAR và generation bump?
Cache MISS, EXPIRED và ERROR có được ghi outcome tách biệt không?
Lỗi decode/schema có bị nhầm thành NOT_FOUND hoặc source lỗi không?
Fail-open ở tầng cache có bị hiểu nhầm là bỏ qua authorization không?
Với personal response, authorization có chạy trên cache HIT và fallback không?
Cache key/stale fallback có cô lập tenant, user, locale, projection không?
Request có requiredMinVersion/read-your-writes có bypass/validate cache không?
Source fallback là DB primary hay replica; có kiểm tra watermark không?
Source được lựa chọn có thực sự nằm ngoài failure domain Redis không?
Đã định nghĩa timeout của Redis và source theo request deadline tổng chưa?
Retry có bounded attempts, jitter và timeout, không tạo retry storm chưa?
Circuit breaker có loại cache MISS khỏi error rate không?
Breaker Redis OPEN có đi kèm source bulkhead/load shedding không?
Per-instance source permits có cộng lại đúng capacity toàn cluster không?
Autoscaling có làm tổng fallback concurrency vượt DB budget không?
Source pool có chừa năng lực cho business writes quan trọng không?
Queue có bound về size và duration, hủy khi request hết deadline không?
Hot key misses có local single-flight và source budget không?
Distributed lease nếu có có owner token, TTL, fencing không?
Stale-if-error có được business phê duyệt cho từng cache family không?
LKG có nguồn xác minh, schema, tenant scope và hardExpiresAt không?
Stale L1 có bị kéo dài vì expireAfterAccess hoặc refill TTL mới không?
Permission revoke/kill switch có yêu cầu fresh gate khi cache lỗi không?
Source timeout có bị chuyển thành null/404 hoặc negative cache không?
Redis GET lỗi có bị CacheErrorHandler nuốt và tạo unbounded DB reads không?
PUT best-effort đã được tách khỏi publish cấu hình bắt buộc chưa?
EVICT lỗi sau DB commit có được ghi durable invalidation intent không?
Đã tránh suy từ HTTP 503 rằng DB transaction đã rollback chưa?
Outbox có retry, dedup, version ordering và reconciliation sau outage không?
Stale loader từ replica có thể ghi v42 sau commit v43 hoặc DEL không?
Cache publish có sourceVersion/generation fencing ở backend không?
Caffeine L1 các JVM có nhận invalidation hoặc kiểm tra epoch đúng SLO không?
Redis phục hồi có reconcile revisions trước khi mở lại protected reads không?
Recovery probes có giới hạn, tăng traffic từng bước, không herd không?
Liveness/readiness có phản ánh vai trò optional/critical của cache không?
Runbook có tên owner, quyền thay đổi chế độ, rollback và abort thresholds không?
Metric có GET/PUT/EVICT errors, fallback, breaker, source inflight, DB QPS không?
Metric có API p99, stale age, invalidation lag và security violations không?
Logs/traces có tránh full cache keys, tokens, Cookie và PII không?
Test có Redis timeout, DB saturation, concurrent hot key, multi-JVM outage không?
Test có auth revoke, sourceVersion, replica lag và stale fill không?
Test có DEL uncertain outcome, event backlog, cache recovery và schema mismatch không?
Đã thực hiện game-day ở môi trường kiểm soát và đo database headroom chưa?
~~~

**Ghi nhớ:** Khi cache lỗi, **không có một đáp án “luôn đọc nguồn” hoặc “luôn từ chối” phù hợp mọi tình huống**. Với dữ liệu tái tạo được và source đủ khỏe, **cache fail-open** là bỏ qua tầng tăng tốc để đọc nguồn **trong deadline và capacity budget**, không bỏ qua quyền. Khi không thể xác minh tính đúng đắn, nguồn quá tải hoặc Redis giữ state bắt buộc, phải **fail-safe/fail-closed** theo hợp đồng. Lỗi **GET** khác lỗi **PUT**, đặc biệt khác lỗi **EVICT** có thể để lại cached state sau DB commit. Chỉ dùng **stale-if-error** khi có scope, sourceVersion, hard freshness deadline và business approval; kết hợp **bulkhead, circuit breaker, single-flight, outbox, version fencing, metrics và fault-injection tests** để ngăn sự cố Redis lan sang database hoặc biến thành lỗi bảo mật.
