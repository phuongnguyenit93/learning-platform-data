# Phân biệt điều kiện condition với unless

> **Học phần:** DATA_CACHING · **Chương:** Spring Cache

Một API trả metadata khóa học từ PostgreSQL và dùng Spring Cache để giảm thời gian phản hồi. Có hai quy tắc: **chỉ sử dụng cache cho những request được phép** và **không lưu kết quả nếu DTO không đáng cache**. Hai quy tắc đều có vẻ là “cache khi thỏa điều kiện”, nhưng phải được thực thi ở **hai thời điểm khác nhau**. Nếu đặt sai thời điểm, cache có thể phục vụ kết quả cũ, bỏ qua kiểm tra quyền hoặc liên tục đọc database.

Spring Cache cung cấp hai thuộc tính quan trọng:

- **`condition`:** biểu thức SpEL đánh giá **trước khi tra cache**. Nếu sai, annotation không tham gia lookup/put cho lời gọi đó; method vẫn thực thi.
- **`unless`:** biểu thức SpEL đánh giá **sau khi method trả kết quả**, trước khi cache put. Nếu đúng, **không ghi kết quả mới vào cache**. Nó không tự xóa cache entry cũ và không phải bộ lọc áp trên mọi hit.

Trong module **DATA_CACHING**, chúng ta thiết kế cache để giảm độ trễ và tải nguồn dữ liệu nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Bài này tập trung vào `condition` và `unless` trong `@Cacheable`, liên hệ `@CachePut`, `@CacheEvict`, Caffeine, Redis, Spring Cache, TTL, invalidation, chống cache stampede và kiểm thử hiệu quả vận hành.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Xác định chính xác khi nào `condition` và `unless` được đánh giá.
2. Dự đoán cache hit/miss, số lần method chạy và có cache put hay không theo từng trường hợp.
3. Viết SpEL đúng với tham số, `#root`, `#result`, null và `Optional`.
4. Phân biệt `@Cacheable`, `@CachePut` và `@CacheEvict` về các điều kiện.
5. Giải thích giới hạn của `@Cacheable(sync = true)` khi dùng `unless`.
6. Tránh nhầm cache condition với xác thực quyền, consistency và invalidation.
7. Thiết kế TTL, key theo tenant/locale, sourceVersion và multi-tier Caffeine/Redis phù hợp.
8. Viết integration test cho proxy, hit, miss, null, exception, concurrent miss và stale fill.

## 2. Mô hình tư duy: cổng vào và cổng ra cache

~~~mermaid
flowchart TD
    Start["Lời gọi method qua Spring proxy"] --> Pre{"condition đúng?"}
    Pre -->|"Không"| Bypass["Bỏ qua cache, gọi method"]
    Bypass --> Return1["Trả kết quả trực tiếp"]
    Pre -->|"Có hoặc không khai báo"| Read["Tra cache theo key"]
    Read --> Hit{"Cache hit?"}
    Hit -->|"Có"| Return2["Trả cached value; không gọi method"]
    Hit -->|"Không"| Invoke["Thực thi method"]
    Invoke --> Result["Có result thành công"]
    Result --> Post{"unless đúng?"}
    Post -->|"Có"| NoPut["Không ghi kết quả mới"]
    Post -->|"Không hoặc không khai báo"| Put["Cache put theo policy/provider"]
    NoPut --> Return3["Trả result"]
    Put --> Return3
~~~

Đây là đường đi chính của một operation `@Cacheable` **đồng bộ**, đơn giản. Lỗi nguồn, nhiều cache annotations, những kiểu trả về bất đồng bộ và `sync=true` có giới hạn riêng.

**Câu nhớ nhanh:** `condition` là **cổng vào cache lookup**; `unless` là **cổng phủ quyết cache put sau khi có result**.

### 2.1. Chênh lệch lớn nhất

~~~text
condition = true  -> Có thể tra cache
condition = false -> Không tra cache, method vẫn chạy

unless = true     -> Không cache put kết quả vừa tính
unless = false    -> Có thể cache put kết quả vừa tính
~~~

Tính phủ định của tên `unless` dễ gây nhầm: nó không phải “lưu khi expression đúng” mà là “**không lưu nếu expression đúng**”.

## 3. condition được kiểm tra trước cache lookup

Ví dụ chỉ dùng cache cho metadata công khai ở locale tiếng Việt:

~~~java
@Cacheable(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #locale + ':' + #courseId",
    condition = "#tenantId > 0 && #locale == 'vi'"
)
public CourseView findPublic(
        long tenantId, String locale, long courseId) {
    return repository.loadPublic(tenantId, locale, courseId);
}
~~~

Với `tenantId=17` và `locale="vi"`, condition đúng: Spring tra cache; nếu hit thì trả value, nếu miss thì chạy method và có thể lưu result. Với `locale="en"`, condition sai: Spring **không lookup cũng không put** qua operation này; method vẫn được gọi.

### 3.1. condition false không hủy method

Một sai lầm là dùng `condition="#isAuthorized"` với kỳ vọng Spring sẽ từ chối request nếu không đủ quyền. Không đúng. Biểu thức chỉ kiểm soát cache operation; business method vẫn chạy và phải tự bảo đảm authorization.

### 3.2. condition false không xóa entry đang tồn tại

Giả sử Redis có key K từ một request trước, TTL còn 80 giây. Request hiện tại có condition=false:

~~~text
Cache K vẫn ở Redis.
Request bỏ qua lookup và gọi repository.
Một request khác có condition=true vẫn có thể hit K.
~~~

Nếu yêu cầu mới là “không được phục vụ entry K nữa”, phải dùng invalidation, versioned key hoặc đường đọc có kiểm tra điều kiện thật, không trông chờ condition xóa value.

### 3.3. condition phải dùng dữ liệu có trước invocation

Thích hợp:

- `#tenantId > 0`.
- `#locale == 'vi'`.
- `#minSourceVersion == null` để bypass cache cho request cần bản đủ mới.
- `#requestOptions.useCache` nếu options là tham số đáng tin.

Không thích hợp:

~~~java
// SAI: chưa có result ở thời điểm condition được đánh giá.
@Cacheable(cacheNames = "course", condition = "#result != null")
public CourseView read(long id) {
    return repository.load(id);
}
~~~

`#result` không sẵn cho quyết định trước lookup. Nếu quyết định có lưu dựa trên kết quả, hãy dùng `unless`.

### 3.4. Không đặt I/O tốn kém trong SpEL

Một biểu thức gọi remote service để kiểm tra có nên cache hay không có thể làm tăng latency ngay cả trên hit. Với quyết định phức tạp, tách nghiệp vụ ra service, tính flag đúng thời điểm và truyền qua input được quản lý rõ.

## 4. unless phủ quyết cache put sau invocation

Ví dụ chỉ cache DTO hợp lệ và không quá 64 KiB theo ước lượng:

~~~java
@Cacheable(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #locale + ':' + #courseId",
    unless = "#result == null || #result.estimatedBytes > 65536"
)
public CourseView findPublic(
        long tenantId, String locale, long courseId) {
    return repository.loadPublic(tenantId, locale, courseId);
}
~~~

Nếu cache miss, method chạy và trả `CourseView`. Spring mới kiểm tra `unless`:

- Result là null: `unless=true`, **không cache put**.
- Result lớn hơn 65.536 bytes theo `estimatedBytes`: **không cache put**.
- Result nhỏ, hợp lệ: `unless=false`, có thể put theo provider.

### 4.1. Unless true không có nghĩa “trả null”

Result đã tính vẫn được trả về cho caller; chỉ hành động **lưu kết quả vào cache** bị bỏ. Ví dụ value lớn trả về HTTP bình thường nhưng request sau có thể lại miss và query DB lần nữa.

### 4.2. Unless không gọi thêm method

Một cache miss chạy repository đúng một lần theo đường thông thường; `unless` chỉ kiểm tra result. Nó không tự retry, tạo bản kết quả khác hoặc fallback. Nếu result không cacheable và key nhận 1.000 req/s, source có thể tiếp tục bị gọi nhiều lần.

### 4.3. Unless không lọc một cache hit

Khi đã có entry:

~~~text
GET key K -> HIT -> trả value cũ.
Method không chạy.
Không có result mới để xét unless.
~~~

Vì thế `unless` **không bảo vệ mọi response khỏi dữ liệu đã bị thu hồi quyền hoặc stale**. Nếu nghiệp vụ yêu cầu kiểm tra ngay cả khi hit, hãy kiểm tra ở đường luôn chạy, hoặc dùng nguồn/version/epoch đủ tin cậy.

## 5. Bảng hành vi đầy đủ của @Cacheable

| condition | Lookup | Method chạy? | unless | Có put mới? | Trả về |
| --- | --- | --- | --- | --- | --- |
| false | Không thực hiện | **Có** | Không xét | Không | Result của method |
| true | HIT | **Không** | Không xét trên hit | Không | Cached value |
| true | MISS | **Có** | false | Có thể có | Result mới |
| true | MISS | **Có** | true | **Không** | Result mới |
| true | MISS | Ném exception | Không có result thành công | Không theo đường thường | Exception |
| Không khai báo | HIT | Không | Không xét | Không | Cached value |
| Không khai báo | MISS | Có | Không khai báo | Theo provider | Result mới |

Nếu CacheManager không hỗ trợ lưu null, hoặc bật cấu hình cấm cache null, hành vi put thực tế có thể bị điều chỉnh. Bảng mô tả quyết định annotation, không bảo đảm mọi provider chấp nhận mọi value.

### 5.1. Bốn lời gọi minh họa

~~~java
@Cacheable(
    cacheNames = "previewV2",
    key = "#id",
    condition = "#useCache",
    unless = "#result == null || #result.temporary"
)
public Preview read(long id, boolean useCache) {
    return source.loadPreview(id);
}
~~~

Giả sử:

1. `read(7,false)`: không tra cache, source chạy.
2. `read(7,true)`: cache miss, source trả `temporary=true`; **không put**.
3. `read(7,true)`: lại miss, source trả `temporary=false`; **put**.
4. `read(7,true)`: cache hit, không gọi source, không xét unless trên một result mới.

Chỉ dùng chung key cho các request nếu representation thực sự giống nhau. Khi `useCache` quyết định kiểu dữ liệu kết quả hoặc quyền, key cần phản ánh đầy đủ scope, hoặc tách cache.

## 6. Kết hợp condition và unless đúng cách

~~~java
@Cacheable(
    cacheNames = "publicCourseV4",
    key = "#tenantId + ':' + #locale + ':' + #courseId",
    condition = "#publicProjection && #tenantId > 0",
    unless = "#result == null || !#result.cacheable || #result.estimatedBytes > 65536"
)
public CourseProjection read(
        long tenantId, long courseId,
        String locale, boolean publicProjection) {
    return repository.loadProjection(
        tenantId, courseId, locale, publicProjection);
}
~~~

Ở ví dụ này:

- `publicProjection=false`: bỏ qua cache qua annotation; **không có nghĩa chặn private data**.
- `publicProjection=true`, cache hit: trả entry có sẵn.
- `publicProjection=true`, cache miss: method chạy rồi `unless` có thể veto cache put.

Với public/private projection khác nhau, thông thường nên tách method/cache name hoặc key chứa projection để giảm nguy cơ chia sẻ nhầm.

### 6.1. Khi nào ưu tiên condition?

Khi quyết định **trước lookup** được:

- Request yêu cầu nhất quán mạnh và phải bỏ qua eventual cache.
- Chế độ debug/batch không nên dùng kết quả được cache.
- Truy vấn dùng một tùy chọn không tương thích cache contract.
- Không có ý nghĩa cache cho một loại input cụ thể.

### 6.2. Khi nào ưu tiên unless?

Khi quyết định phụ thuộc **result sau invocation**:

- Result null.
- Result quá lớn để giữ trong cache.
- Response có cờ trạng thái tạm thời không nên cache.
- Kết quả là confirmed negative mà policy muốn không lưu.

**Điểm mấu chốt:** condition điều khiển việc **đọc lẫn ghi cache** cho lời gọi `@Cacheable`; unless không chặn lookup ban đầu.

## 7. SpEL: tham số, #root và #result

Spring Cache dùng Spring Expression Language (SpEL) cho key, condition và unless. Cần biết biến nào sẵn ở mốc nào.

| Biến | Ví dụ | Ghi chú |
| --- | --- | --- |
| `#tenantId` | `#tenantId > 0` | Tên tham số khi có metadata tên |
| `#p0` / `#a0` | `#p0 > 0` | Tham số thứ nhất theo vị trí |
| `#root.args[0]` | `#root.args[0] > 0` | Lấy từ mảng arguments |
| `#root.methodName` | `#root.methodName == 'read'` | Metadata method |
| `#root.targetClass` | Type metadata | Class trong evaluation context |
| `#result` | `#result == null` | Chỉ khi evaluation context đã có result |

Để dùng tên tham số như `#tenantId` ổn định, dự án Java cần cung cấp metadata tên tham số phù hợp (ví dụ compile với `-parameters`). Nếu không chắc, dùng `#p0`/`#root.args[0]` và integration test.

### 7.1. Dùng #result ở unless

~~~java
@Cacheable(
    cacheNames = "course",
    key = "#p0",
    unless = "#result == null || !#result.active"
)
public CourseView read(long courseId) {
    return repository.load(courseId);
}
~~~

Đây là biểu thức phù hợp thời điểm vì method đã có result. Toán tử `||` được viết để tránh dereference `#result.active` khi result null.

### 7.2. Lỗi SpEL cũng là lỗi runtime

Nếu viết `unless = "#result.status.name() == 'DRAFT'"` mà method có thể trả null, một cache miss có thể làm biểu thức lỗi sau khi source đã đọc xong. Những lỗi cache expression cần test và có metric/log, không nên “bắt rồi return null” để che đi.

### 7.3. Đừng biến SpEL thành workflow nghiệp vụ

Một biểu thức quá dài chứa nhiều method calls, DB lookups hoặc kiểm tra authorization thường khó quan sát và tái sử dụng. Hãy tính một trường/cờ `cacheable` có contract rõ ở tầng nghiệp vụ, hoặc chuyển sang cache service tường minh khi policy cần nhiều trạng thái/version.

## 8. #result, Optional, null và exception

### 8.1. Optional không luôn là #result kiểu Optional

Ở Spring Cache hỗ trợ `Optional<T>`, abstraction có thể unwrap Optional để làm việc với value. Theo ngữ nghĩa Spring Cache, `#result` trong expression hậu invocation thường là **đối tượng T bên trong**, không phải wrapper Optional; `Optional.empty()` được nhìn như null.

~~~java
@Cacheable(
    cacheNames = "courseOptionalV2",
    key = "#tenantId + ':' + #courseId",
    unless = "#result == null"
)
public Optional<CourseView> find(
        long tenantId, long courseId) {
    return repository.findPublic(tenantId, courseId);
}
~~~

Với cấu hình/phiên bản tương thích, `Optional.empty()` sẽ không được cache bởi predicate trên. Không viết `#result.isEmpty()` nếu `#result` đã là `CourseView` hoặc null. Kiểm thử trên Spring Framework và CacheManager thực tế.

### 8.2. Exception không phải result để unless phủ quyết

Khi method ném `DataAccessException`, Spring không có result thành công để xét `unless` theo đường thường; exception tiếp tục lan truyền nếu không có xử lý thích hợp.

~~~java
// Anti-pattern: lỗi nguồn bị ngụy trang thành không tìm thấy.
try {
    return repository.findOrNull(courseId);
} catch (DataAccessException ex) {
    return null;
}
~~~

Kể cả `unless="#result == null"` ngăn lưu null, API có thể vẫn trả **404 sai** thay vì 503/timeout. Hãy phân biệt rõ confirmed not found với source error.

### 8.3. Negative cache khác cache null

Một hệ có thể cần negative caching cho ID chắc chắn không tồn tại:

~~~java
sealed interface LookupResult<T>
    permits Found, ConfirmedNotFound {}

record Found<T>(T value) implements LookupResult<T> {}
record ConfirmedNotFound<T>() implements LookupResult<T> {}
~~~

Đây là kiểu minh họa theo Java 17+. Result NOT_FOUND chỉ được tạo khi nguồn **xác nhận đáng tin**. TTL negative thường ngắn hơn positive và phải invalidate khi CREATE/RESTORE. `unless` có thể quyết định bỏ lưu sentinel, nhưng **không tự chọn TTL khác nhau** nếu provider/cache name chỉ có TTL cố định.

### 8.4. Đừng cache timeout thành NOT_FOUND

~~~text
DB query 0 dòng thành công         -> Có thể CONFIRMED_NOT_FOUND
DB timeout/connection loss        -> SOURCE_ERROR
Replica chưa replay CREATE        -> Có thể là snapshot cũ
Permission denied được che là 404 -> Quyết định quyền, không phải key chung
~~~

Không dùng `exceptionally(error -> null)` hoặc catch exception thành null như một chiến lược negative caching mặc định.

## 9. unless không bảo vệ cache hit cũ

Giả sử hôm qua source cho phép lưu DTO v41. Hôm nay metadata của khóa học đổi hoặc policy không cho cache nữa, nhưng Redis đang có key K v41.

~~~text
Request -> @Cacheable -> condition=true -> HIT v41
                                     -> trả v41
Method không chạy; unless không xét result mới.
~~~

Nếu đội ngũ chỉ thêm:

~~~java
unless = "#result == null || !#result.cacheable"
~~~

thì các entry đã tồn tại **không bị xóa**. Đối với thay đổi policy/contract:

1. Invalidate đúng key hoặc bump generation.
2. Đổi namespace/version khi schema không tương thích.
3. Đồng bộ việc vô hiệu hóa tới Caffeine L1 ở các JVM khác.
4. Kiểm tra dữ liệu đủ mới ngay tại đường đọc nếu business cần.

### 9.1. Lỗi đọc sau khi vừa ghi

Một client vừa cập nhật course v43 cần read-your-writes. Cache đã có v42. Dùng:

~~~java
@Cacheable(
    cacheNames = "courseEventualV3",
    key = "#tenantId + ':' + #courseId",
    condition = "#requiredMinVersion == null"
)
public CourseView read(
        long tenantId, long courseId, Long requiredMinVersion) {
    return source.readMeetingVersion(
        tenantId, courseId, requiredMinVersion);
}
~~~

Request có `requiredMinVersion=43` sẽ **bypass cache**. Nhưng method `readMeetingVersion` vẫn phải dùng primary/replica đã bắt kịp watermark hoặc trả lỗi phù hợp. Bypass chỉ tránh cached value cũ, không tự ép DB replica trở nên đủ mới.

### 9.2. Vì sao không dùng unless với sourceVersion?

~~~java
// Không đủ cho read-your-writes:
@Cacheable(
    cacheNames = "courseEventualV3",
    key = "#tenantId + ':' + #courseId",
    unless = "#result.sourceVersion < #requiredMinVersion"
)
public CourseView read(
        long tenantId, long courseId, Long requiredMinVersion) {
    return source.read(tenantId, courseId);
}
~~~

Trên HIT v42, method không chạy, nên predicate không kiểm tra v42 với 43. Biểu thức còn có nguy cơ so sánh với null. Muốn enforce minVersion phải bypass/validate hit và bảo vệ put, không chỉ dùng unless.

## 10. @CachePut: condition/unless chỉ kiểm soát update cache

`@CachePut` khác `@Cacheable`: nó **thực thi method** để có result và dùng result cập nhật cache, thay vì trả cache hit để bỏ qua invocation.

~~~java
@CachePut(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #courseId",
    condition = "#tenantId > 0",
    unless = "#result == null || !#result.cacheable"
)
public CourseView refresh(long tenantId, long courseId) {
    return source.loadFresh(tenantId, courseId);
}
~~~

| Tình huống | Method chạy? | Put vào cache? |
| --- | --- | --- |
| `condition=false` | **Có** | Không |
| `condition=true`, `unless=false` | **Có** | Có nếu provider chấp nhận |
| `condition=true`, `unless=true` | **Có** | Không |
| Method ném exception | Có, nhưng thất bại | Không có result thành công để put |

**Quan trọng:** `condition=false` với `@CachePut` không bỏ qua DB write/refresh. Không dùng annotation cache để quyết định có thực hiện nghiệp vụ hay không.

### 10.1. @CachePut không xóa value cũ khi result không cacheable

Nếu cache đang chứa v41, method refresh trả v42 có `cacheable=false`, `unless` phủ quyết **put v42**. Value v41 **không tự bị xóa**. Nếu v41 không còn hợp lệ, phải invalidate hoặc chuyển sang key/version phù hợp, không chỉ đặt unless.

### 10.2. Không gắn cả @Cacheable và @CachePut tùy tiện

Một annotation muốn **bỏ qua method trên hit**, annotation kia muốn **luôn chạy method**. Khi ghép trên cùng method, việc đánh giá kết quả/điều kiện có thể rất khó hiểu, nhất là với `#result`. Tách read và refresh thành hai operation có contract rõ, test qua Spring proxy.

## 11. @CacheEvict: có condition, không có unless

`@CacheEvict` dùng để loại bỏ entry. Nó có `condition`, `beforeInvocation` và `allEntries`, nhưng **không có thuộc tính `unless`**.

~~~java
@CacheEvict(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #courseId",
    condition = "#tenantId > 0"
)
public void updateCourse(
        long tenantId, long courseId, CourseChange change) {
    repository.update(tenantId, courseId, change);
}
~~~

Với mặc định `beforeInvocation=false`, eviction diễn ra sau khi method thực thi thành công theo cache interceptor. Nếu method lỗi và ném exception, eviction thường không diễn ra theo đường mặc định.

### 11.1. beforeInvocation=true

~~~java
@CacheEvict(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #courseId",
    beforeInvocation = true
)
public void updateCourse(
        long tenantId, long courseId, CourseChange change) {
    repository.update(tenantId, courseId, change);
}
~~~

Entry có thể bị evict **trước** method kể cả khi method sau đó thất bại. Nếu source chưa commit, một reader cache miss có thể load snapshot cũ rồi put lại trước khi writer commit. Do đó `beforeInvocation=true` không mặc định nhất quán hơn.

### 11.2. condition và thời điểm @CacheEvict

`condition` quyết định có thực hiện eviction theo evaluation context thích hợp; `beforeInvocation` ảnh hưởng thời điểm xử lý. Khi evict trước invocation, không thể dựa vào result chưa có. Với nghiệp vụ cần kiểm tra “update thật sự thay đổi trạng thái” và “DB commit thành công”, dùng outcome/transaction-aware invalidation rõ ràng thay vì nhồi logic vào một biểu thức.

### 11.3. allEntries=true có thể rất đắt

~~~java
@CacheEvict(cacheNames = "coursePublicV3", allEntries = true)
public void invalidateAll() {
    // Dùng chỉ khi đã có kế hoạch và quyền vận hành.
}
~~~

Một cache Redis lớn có thể phải quét/xóa nhiều key theo RedisCacheWriter và cấu hình client. Không dùng clear toàn bộ để giải quyết một khóa học đổi tên; ưu tiên exact key, dependency invalidation hoặc generation bump.

## 12. @Cacheable(sync=true) và hạn chế unless

Để hạn chế nhiều request cùng nạp một key khi cache miss:

~~~java
@Cacheable(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #courseId",
    sync = true
)
public CourseView find(long tenantId, long courseId) {
    return repository.loadPublic(tenantId, courseId);
}
~~~

`sync=true` yêu cầu provider hỗ trợ phối hợp loader theo key trong phạm vi cache operation. Nó **không mặc định tạo distributed lock giữa 8 JVM** hay bảo đảm source chỉ được load một lần toàn cluster.

Trong Spring Cache, giới hạn quan trọng của `@Cacheable(sync=true)` gồm:

1. **Không hỗ trợ `unless`.**
2. Chỉ hỗ trợ một cache trong operation sync.
3. Không kết hợp tùy tiện với những cache-related operations khác trên cùng method.

~~~java
// Không dùng: sync=true xung đột với unless trong Spring Cache.
@Cacheable(
    cacheNames = "coursePublicV3",
    sync = true,
    unless = "#result == null"
)
public CourseView find(long courseId) {
    return repository.load(courseId);
}
~~~

### 12.1. Nếu cần vừa single-flight vừa veto result

Cân nhắc:

- Dùng Caffeine `Cache.get(key, mappingFunction)` hoặc `AsyncLoadingCache` với loader/policy rõ.
- Tạo service cache-aside có **single-flight per-key** và chỉ put khi result hợp lệ; tránh `getIfPresent → load → put` không nguyên tử.
- Biểu diễn confirmed NOT_FOUND bằng sentinel có TTL riêng nếu business cho phép.
- Dùng `unless` với `sync=false` khi đã đo concurrency và source load chấp nhận được.

Với nhiều JVM, cần source bulkhead hoặc coordination/lease nếu source không chịu được số loader xuyên cluster. TTL jitter và `sync=true` chỉ giải quyết một phần cache stampede, không thay version fencing.

## 13. Spring proxy, self-invocation và annotation không chạy

`@Cacheable` hoạt động qua cơ chế caching interceptor; trong cấu hình proxy Spring thông thường, gọi method trong cùng bean bằng `this.` có thể bỏ qua interceptor.

~~~java
@Service
public class CourseService {
    @Cacheable(
        cacheNames = "coursePublicV3",
        key = "#courseId",
        unless = "#result == null"
    )
    public CourseView find(long courseId) {
        return repository.load(courseId);
    }

    public CourseView findInternally(long courseId) {
        return this.find(courseId); // self-invocation qua this
    }
}
~~~

Ở đường `this.find`, annotation thường **không được áp** khi dùng Spring proxy mặc định. Do đó cả condition/unless có thể không chạy. Nếu test chỉ `new CourseService()` mà không có Spring context/proxy, annotation cũng không có hiệu lực.

### 13.1. Checklist proxy

- Có `@EnableCaching` hoặc auto configuration tương ứng.
- Bean được tạo/quản lý bởi Spring.
- Lời gọi đi **qua proxy**, không tự gọi method nội bộ.
- CacheManager và cache name tồn tại; key SpEL resolve đúng.
- Kiểu method/class có thể được proxy theo cấu hình JDK/CGLIB.

### 13.2. CompletableFuture/reactive results

Spring Framework từ các phiên bản hiện đại (ví dụ 6.1) có hỗ trợ một số kiểu kết quả `CompletableFuture`/reactive trong cache abstraction, nhưng hành vi adaptation và provider async retrieve phụ thuộc version/config. Không sao chép nguyên xi kết luận về kết quả sync cho mọi async wrapper nếu chưa test Spring Framework, CacheManager và serializer cụ thể.

## 14. TTL và eviction độc lập với condition/unless

`condition` và `unless` không thiết lập expiry. Một result được phép cache vẫn cần giới hạn tuổi và dung lượng qua provider.

Ví dụ Spring Data Redis:

~~~java
@Bean
RedisCacheConfiguration courseCacheConfig() {
    return RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofSeconds(120))
        .disableCachingNullValues();
}
~~~

Ví dụ chỉ là cấu hình; phải gắn vào **RedisCacheManager và cache name phù hợp**. Serializer, key prefix và version Spring Data Redis cũng phải được kiểm tra.

Ví dụ Caffeine:

~~~java
CacheManager caffeineManager() {
    CaffeineCacheManager manager = new CaffeineCacheManager("coursePublicV3");
    manager.setCaffeine(Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .recordStats());
    return manager;
}
~~~

`maximumSize` là eviction policy theo số entry, không phải giới hạn chính xác heap bytes; `expireAfterWrite` giới hạn tuổi theo lần ghi/cache load, không bảo đảm bản sao đủ mới khi nguồn thay đổi trước TTL.

### 14.1. Unless true không reset TTL cho result mới

Khi veto cache put, không có value mới được ghi bởi operation đó. Nếu key cũ vẫn tồn tại do đường ghi khác, unless **không xóa hoặc sửa TTL cũ**. Đó là lý do cần phân biệt **skip put** và **evict**.

### 14.2. Condition false không làm expire entry cũ

Một request bypass cache không gia hạn, không giảm và không xóa TTL của entry khác theo annotation. Nếu policy thay đổi, phải tổ chức invalidation/namespace migration riêng.

### 14.3. Không reset hard freshness deadline giữa Redis và Caffeine

~~~text
T0 Redis L2 nạp sourceVersion=42, hardExpiresAt=T0+120s.
T0+110s Caffeine L1 lấy value từ Redis.
Nếu L1 cho TTL mới 30s mà không check hardExpiresAt:
T0+125s vẫn có thể trả bản v42 quá tuổi nghiệp vụ.
~~~

Một cached result hit tại L1 không chạy method để xét unless. Cần envelope với loadedAt/hardExpiresAt hoặc kiểm tra minVersion khi hợp đồng yêu cầu.

## 15. Key và authorization quan trọng hơn hai predicate

Đây là ví dụ nguy hiểm:

~~~java
@Cacheable(
    cacheNames = "privateCourseV1",
    key = "#courseId",
    condition = "#tenantId > 0"
)
public CourseView privateCourse(
        long tenantId, long userId, long courseId) {
    authorization.checkAccess(tenantId, userId, courseId);
    return repository.privateProjection(tenantId, userId, courseId);
}
~~~

Nếu một user có quyền đã gọi và ghi cache, request tiếp theo với cùng `courseId` có thể hit **trước khi method được thực thi**. Khi đó `authorization.checkAccess` trong method bị bỏ qua.

### 15.1. Thiết kế bảo vệ

1. Authorization phải nằm trên đường **luôn thực thi** trước khi cached data có thể được dùng, hoặc cache chỉ dữ liệu thật sự công khai.
2. Key phải chứa tenant, locale, projection, filter và contract version khi chúng ảnh hưởng kết quả.
3. Không cache permission decision có rủi ro stale vượt security SLO.
4. Dùng sourceVersion/permission epoch hoặc kiểm tra nguồn phù hợp với yêu cầu thu hồi quyền.
5. Không coi một boolean condition do caller truyền là bằng chứng người gọi có quyền.

### 15.2. Tại sao thêm userId vào key vẫn chưa chắc đủ?

Key theo user giảm chia sẻ nhầm, nhưng khi quyền **bị thu hồi** giữa TTL, cache hit có thể vẫn trả ALLOWED. Do đó key chính xác là điều kiện cần, **không phải bảo đảm authorization cập nhật**.

## 16. Read-your-writes, replica lag và stale fill

Giả sử:

~~~text
T0 Primary và replica đều có course v41.
T1 Writer COMMIT primary v42.
T2 Redis entry cũ bị evict.
T3 Replica vẫn v41 trong 2 giây.
T4 Cache miss đọc replica v41, put với TTL 120 giây.
~~~

Hệ đã khuếch đại **replica lag 2 giây thành stale cache 120 giây**. `unless="#result != null"` hoặc `condition="#tenantId > 0"` không giải quyết.

### 16.1. Yêu cầu độ mới cần được mô hình hóa riêng

- Eventual consistency: có thể chấp nhận stale trong giới hạn đã xác định.
- Read-your-writes: client sau UPDATE phải thấy ít nhất version mình vừa commit.
- Monotonic reads: client đã thấy v42 không được thấy lại v41 nếu hợp đồng yêu cầu.
- Security-critical reads: cần kiểm tra đủ tin cậy để không phục vụ quyết định quyền lỗi thời.

### 16.2. Condition để bypass eventual cache

~~~java
@Cacheable(
    cacheNames = "courseEventualV3",
    key = "#tenantId + ':' + #courseId",
    condition = "#requiredMinVersion == null"
)
public CourseView read(
        long tenantId, long courseId, Long requiredMinVersion) {
    return source.readMeetingVersion(
        tenantId, courseId, requiredMinVersion);
}
~~~

Nếu requiredMinVersion khác null, annotation không tra cache. Nhưng source vẫn phải dùng primary/verified replica hoặc trả lỗi khi chưa đạt version, không chỉ lặng lẽ đọc một replica bất kỳ.

### 16.3. Stale fill sau invalidation

~~~mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as Primary / replica
    participant W as Writer
    participant Redis
    A->>DB: Đọc v41 (chưa publish)
    W->>DB: COMMIT v42
    W->>Redis: Invalidate / bump generation
    A->>Redis: SET v41 với TTL mới
    Note over Redis: Stale fill nếu không có version fencing
~~~

Cần sourceVersion, minVersion, generation và conditional store **nguyên tử** tại điểm publish cho mức bảo đảm phù hợp. `unless` có thể thấy result v41 của một lần miss, nhưng không tự biết writer vừa commit v42 ở JVM khác; `SET NX` với key trống sau invalidate cũng có thể nhận v41.

## 17. Caffeine L1 và Redis L2: annotation không tự tạo multi-level cache

~~~mermaid
flowchart LR
    Req["Spring request"] --> L1["Caffeine L1"]
    L1 -->|"Miss"| L2["Redis L2"]
    L2 -->|"Miss"| DB["DB/source"]
    DB --> L2
    L2 --> L1
~~~

Một `@Cacheable` dùng một cache manager không mặc định có toàn bộ pipeline này. `CompositeCacheManager` thường chọn cache đầu tiên mà manager hỗ trợ theo tên, **không tự đọc L1, rồi đọc L2 và fill L1**. Muốn hai tầng thực sự, cần service/decorator hoặc manager chuyên dụng.

### 17.1. Condition áp ở operation nào?

Nếu annotation dùng Redis manager, condition false bypass **operation Redis do annotation quản lý**. Code trong method vẫn có thể truy cập Caffeine thủ công. Muốn bypass mọi tầng cho strong read, phải route/kiểm soát cả pipeline.

### 17.2. Unless áp ở operation nào?

Nếu annotation chỉ quản lý Redis, unless veto Redis put. Nó không tự phủ quyết một `caffeine.put()` do method thực hiện hoặc put ở custom manager khác. Với multi-level cache, các tầng phải thống nhất eligibility, TTL và freshness.

### 17.3. Redis DEL không xóa các L1

Redis key bị invalidate không làm Caffeine L1 của mọi JVM tự mất. Cần fan-out event, generation check, TTL L1 hoặc fallback có kiểm soát. Một cached L1 hit có thể bỏ qua method và toàn bộ `unless`.

## 18. Transaction và thứ tự invalidation

DB transaction và Redis caching là hai hệ thống độc lập. Một annotation `@CachePut` hoặc `@CacheEvict` không mặc định làm thao tác Redis tham gia cùng atomic commit của PostgreSQL.

~~~text
Nguy cơ A:
    CachePut v42 -> DB ROLLBACK -> Redis có dữ liệu chưa commit.

Nguy cơ B:
    CacheEvict trước COMMIT -> Reader miss, load v41 cũ
    -> Reader put v41 với TTL mới sau khi DB COMMIT v42.
~~~

Một cách tổ chức thường gặp:

~~~text
BEGIN DB
  UPDATE course, bump sourceVersion
  INSERT outbox CourseChanged(version=42)
COMMIT
  -> event consumer
  -> invalidate Redis + Caffeine L1
  -> next loader đọc nguồn đủ mới
~~~

Outbox giúp ghi intent cùng transaction, nhưng không làm event đến ngay và không tự giải quyết stale fill. `@TransactionalEventListener(phase=AFTER_COMMIT)` có thể phù hợp cho một số workflow tại JVM, còn hệ yêu cầu chịu crash cần sự kiện bền vững/retry.

### 18.1. @CacheEvict sau method chưa chắc sau commit

Thứ tự cache interceptor, transaction interceptor và proxy có thể khác theo cấu hình. Không suy từ `beforeInvocation=false` rằng Redis eviction chắc chắn xảy ra **sau khi database đã commit**. Kiểm thử với transaction thực và chọn boundary tường minh.

### 18.2. Cache mới hơn không được bị loader cũ ghi đè

Nếu loader A v41 đến sau khi writer B đã publish v42, atomic conditional put theo sourceVersion/generation là cơ chế phù hợp. SpEL chạy trong một JVM không tự trở thành compare-and-set nguyên tử xuyên Redis Cluster.

## 19. Metrics để kiểm tra hiệu quả của hai điều kiện

| Metric logic | Ý nghĩa |
| --- | --- |
| `cache_eligible_requests_total` | Request đủ điều kiện tham gia cache |
| `cache_condition_bypassed_total` | Request bị condition false |
| `cache_unless_veto_total` | Result bị từ chối put |
| `cache_hit_total` / `cache_miss_total` | Hit/miss ở lookup thật |
| `cache_put_total` | Put thành công theo cache/provider |
| `source_load_total` | Số lần repository/source thật được gọi |
| `source_load_duration_seconds` | Độ trễ source, p95/p99 |
| `api_request_duration_seconds` | Latency end-to-end |
| `redis_cache_operation_seconds` | Redis GET/SET/DEL latency |
| `cache_payload_bytes` | Kích thước result theo bucket |
| `cache_eviction_total` | TTL/size/explicit removal theo provider |
| `db_query_total` / `db_pool_wait_seconds` | Source QPS/pool pressure |
| `cache_stale_response_total` | Có trả result quá freshness SLO? |
| `cache_invalidation_lag_seconds` | Thời gian DB commit đến cache invalidation |
| `cache_expression_error_total` | Lỗi SpEL/caching policy |

Đây là tên metric minh họa, **không khẳng định Spring Cache tự xuất tất cả**. Đặc biệt số lần `condition=false` và `unless=true` thường cần instrumentation riêng. Caffeine stats, Micrometer và Redis exporter có thể hỗ trợ một phần.

### 19.1. Tính hit ratio đúng mẫu số

Nếu 30% request bị condition=false, chúng **không hề lookup cache**. Đừng coi chúng là cache misses khi tính hiệu suất lookup:

~~~text
Eligibility rate = eligible requests / total requests
Cache hit ratio  = cache hits / actual cache lookups
Source avoidance = requests không phải load source / total requests
~~~

Một cache hit ratio 99% chỉ trên 1% request chưa chắc mang lại hiệu quả đáng kể. Đo thêm nguồn DB QPS và p95/p99 API theo cohort.

### 19.2. Chi phí veto

Nếu `unless` loại hết result lớn, RAM Redis có thể giảm nhưng database/serializer CPU tăng vì mọi request liên tục miss. Theo dõi tỷ lệ veto theo payload bucket, cùng với source loads/s và heap/GC để quyết định nên phân trang, tách projection hay nén.

### 19.3. Bảo vệ cardinality và quyền riêng tư

Đừng đưa full cache key, user ID, token hoặc tenant ID hàng triệu giá trị vào metric label. Dùng cache name, outcome, type, size bucket; với hot key có thể dùng trace/log lấy mẫu, masking và RBAC phù hợp.

## 20. Integration test: chứng minh thứ tự đánh giá

Để kiểm tra, tạo một service có bộ đếm số lần method thật chạy:

~~~java
@Service
public class CacheRuleProbe {
    private final AtomicInteger sourceCalls = new AtomicInteger();

    @Cacheable(
        cacheNames = "probeV1",
        key = "#p0",
        condition = "#p1",
        unless = "#result == null || #result.startsWith('SKIP')"
    )
    public String lookup(String key, boolean allowCache) {
        int call = sourceCalls.incrementAndGet();
        if ("missing".equals(key)) {
            return null;
        }
        if ("large".equals(key)) {
            return "SKIP-" + call;
        }
        return "VALUE-" + call;
    }

    public int calls() {
        return sourceCalls.get();
    }
}
~~~

Service minh họa cần `@EnableCaching` và được gọi **qua Spring proxy**. Dùng `#p0` và `#p1` để không phụ thuộc metadata tên tham số.

### 20.1. Kịch bản condition=true, unless=false

~~~text
Cache ban đầu rỗng, sourceCalls=0.
lookup("K", true) -> VALUE-1, calls=1, put K.
lookup("K", true) -> VALUE-1, calls=1, HIT.
~~~

### 20.2. Kịch bản condition=false

~~~text
lookup("B", false) -> source chạy, không lookup/put B.
lookup("B", false) -> source chạy lại, không lookup/put B.
~~~

Nếu K đã được cache trước, `lookup("K", false)` vẫn bypass và gọi source; entry K **không bị evict**.

### 20.3. Kịch bản unless=true

~~~text
lookup("large", true) -> SKIP-..., không put.
lookup("large", true) -> SKIP-... mới, source chạy lại.
lookup("missing", true) -> null, không put.
lookup("missing", true) -> null, source chạy lại.
~~~

### 20.4. Ví dụ test Spring đơn giản

~~~java
@SpringBootTest
@EnableCaching
class CacheRuleProbeIntegrationTest {
    @Autowired CacheRuleProbe probe;
    @Autowired CacheManager cacheManager;

    @Test
    void conditionBypassesLookupAndUnlessVetoesPut() {
        Cache cache = cacheManager.getCache("probeV1");
        assertNotNull(cache);
        cache.clear();

        int before = probe.calls();
        String first = probe.lookup("course-735", true);
        String second = probe.lookup("course-735", true);
        assertEquals(first, second);
        assertEquals(before + 1, probe.calls());

        probe.lookup("large", true);
        probe.lookup("large", true);
        assertEquals(before + 3, probe.calls());
        assertNull(cache.get("large"));

        probe.lookup("bypass", false);
        probe.lookup("bypass", false);
        assertEquals(before + 5, probe.calls());
        assertNull(cache.get("bypass"));
    }
}
~~~

Ví dụ giả định dự án có JUnit 5, Spring Test, đúng import và bean `CacheManager` dành riêng cho `probeV1`. Trong test thật, sử dụng cache manager in-memory cô lập như `ConcurrentMapCacheManager("probeV1")`, không `clear()` cache Redis production; tránh chạy song song các test chia sẻ counter/namespace.

### 20.5. Test “unless không áp trên hit”

~~~text
1. Trong cache test cô lập, đặt trực tiếp K="OLD".
2. Gọi lookup("K", true).
3. Trả "OLD", sourceCalls không tăng.
4. Dù method hiện tại nếu chạy có thể trả null hoặc "SKIP",
   unless không tự xóa value đã có.
~~~

Đây là phép kiểm tra quan trọng cho các rule về quyền/freshness: nếu OLD không được phép phục vụ, phải có policy **trước hoặc trên hit**, không chỉ after-result unless.

## 21. Ma trận kiểm thử mở rộng

| Ca | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| condition false, cache trống | Bypass input | Method chạy, không put |
| condition false, cache có K | K đang tồn tại | Bypass method, K vẫn tồn tại |
| condition true, cache hit | K đã có | Không chạy method, unless không xét result mới |
| condition true, cache miss | Result hợp lệ | Method chạy, put khi unless false |
| unless true | Result quá lớn | Method chạy, không put |
| null result | Source trả null | Null-safe unless, không cache nếu policy cấm |
| Optional.empty | Result Optional | Kiểm tra #result adaptation |
| Source timeout | DB lỗi | Exception không thành NOT_FOUND |
| SpEL thiếu tên tham số | Build không có -parameters | #p0 vẫn hoạt động |
| SpEL result dereference null | Result null | Test bắt lỗi expression |
| @CachePut condition=false | Refresh method | Method vẫn chạy, không put |
| @CachePut unless=true | Invalid result | Không put mới; old entry không tự xóa |
| @CacheEvict mặc định | Method thất bại | Không giả định entry bị xóa |
| @CacheEvict beforeInvocation | Method thất bại | Eviction có thể xảy ra trước |
| sync=true + unless | Annotation xung đột | Phát hiện cấu hình không được hỗ trợ |
| self-invocation | this.cachedMethod() | Interceptor bypass trong proxy mode |
| Tenant isolation | Hai tenant cùng courseId | Không chia sẻ nhầm value |
| Authorization revoke | ALLOWED cũ đang cache | Không phục vụ stale permission ngoài security SLO |
| Source minVersion | Cache v41, cần v42 | Bypass/validate hit, load nguồn đủ mới |
| Replica lag | Replica v41, primary v42 | Không publish v41 trái freshness policy |
| Stale fill | Loader A đến sau invalidation | Version/generation guard hoạt động |
| Multi-instance L1 | Redis evicted, L1 còn | Fan-out/resync hoặc hard deadline được áp |
| Concurrent miss | 100 requests cùng key | Đo source loads, phối hợp theo provider |
| Redis outage | L2 timeout | Fallback có timeout/bulkhead |
| Rolling deployment | Hai versions cùng cache | Key/schema migration tương thích |

### 21.1. Test concurrency

Nếu dùng `sync=true`, dùng latch/barrier để tạo nhiều caller cùng miss key K và đếm source invocations thực. Không kết luận từ một `Thread.sleep(10)`. Với nhiều JVM/Redis, cần kiểm thử đồng thời xuyên instance vì local sync không tạo distributed lease.

### 21.2. Test transaction

Sử dụng hai transaction/connection độc lập: reader bắt đầu trước commit, writer commit rồi invalidation, loader cũ hoàn tất sau đó. Kiểm tra value thực tại Redis và Caffeine L1, không chỉ mock result trong service.

## 22. Bài tập tình huống: cache khóa học và read-your-writes

Nền tảng học trực tuyến có 8 instance Spring Boot, Caffeine L1, Redis L2 và PostgreSQL primary/read replica. API metadata đạt **20.000 request/s**; **15%** request cần đọc tối thiểu một version vừa commit. Một số result quá lớn, một số ID không tồn tại. Nhóm đề xuất:

~~~java
@Cacheable(
    cacheNames = "courseV3",
    key = "#courseId",
    condition = "#result != null",
    unless = "#result.sourceVersion < #minVersion",
    sync = true
)
public CourseView read(
        long tenantId, long userId,
        long courseId, Long minVersion) {
    authorization.checkAccess(tenantId, userId, courseId);
    return replica.load(courseId);
}
~~~

Họ tin cấu hình này bảo đảm chỉ cache dữ liệu có result, không trả stale, không load trùng trên toàn cụm và không cần đưa tenant vào key.

**Câu hỏi:**

1. Nêu ít nhất bốn lỗi trực tiếp trong annotation và method.
2. Thay condition thế nào để 15% request cần `minVersion` bypass eventual cache?
3. Vì sao unless không chặn một cache hit v41 khi client yêu cầu v42?
4. Viết unless null-safe để không cache null, và nêu giới hạn của nó.
5. Nếu bỏ sync=true để dùng unless, làm sao chống load trùng cho hot key?
6. Key phù hợp cho metadata công khai của nhiều tenant và locale là gì?
7. Vì sao authorization đặt trong method có `@Cacheable` là nguy hiểm?
8. Nếu mọi big DTO đều bị veto, DB QPS và p99 có thể ra sao?
9. @CachePut với condition=false có còn gọi method update không?
10. Loader từ replica v41 có thể ghi lại Redis sau commit v42 thế nào? Cần gì để chặn?
11. Chọn ít nhất tám metric và sáu ca kiểm thử trước rollout.

### 22.1. Gợi ý lời giải

**1.** `condition` dùng `#result` trước invocation; `sync=true` không hỗ trợ `unless`; key thiếu tenant/user/locale/projection scope; authorization bên trong cached method có thể bị bỏ qua trên hit; `unless` không bảo vệ hit; thiếu xử lý result null và minVersion null; replica không tự đáp ứng read-your-writes.

**2.** `condition = "#minVersion == null"` giúp bypass cache cho request yêu cầu version cụ thể. Nhưng đường source phải đọc primary/verified replica hoặc từ chối nếu không đáp ứng version.

**3.** Khi cache hit, method không chạy nên không có result mới để unless kiểm tra. Cần bypass hoặc kiểm tra version **trước khi phục vụ hit**.

**4.** Ví dụ `unless="#result == null"`. Nó chặn put null trên miss, **không sửa** source lỗi bị biến thành null và không xóa entry cũ.

**5.** Dùng Caffeine atomic loader/AsyncLoadingCache, single-flight service, bounded DB concurrency và coordination xuyên JVM nếu tải nguồn yêu cầu.

**6.** Ví dụ `course-public:v3:tenant=17:locale=vi:id=735`. Với data riêng user, không chỉ thêm userId rồi bỏ authorization; phải có kiểm tra quyền đúng.

**7.** Cache hit bỏ qua method, do đó bỏ qua cả `authorization.checkAccess`. Auth phải ở đường luôn thực thi.

**8.** Big result luôn bị veto sẽ tạo cache miss liên tục, DB QPS và p99 có thể tăng. Nên tách page/projection, đo hotness, payload bytes, CPU/GC và source budget.

**9.** Có. `@CachePut` vẫn thực thi method; condition chỉ điều khiển cache update.

**10.** Loader đọc v41 khi replica lag, sau DB commit v42 vẫn có thể SET v41 vào key trống sau invalidation. Cần sourceVersion, minVersion/generation, source đủ mới và conditional publish nguyên tử.

**11.** Metric: eligibility, bypass, veto, hit/miss, source loads, DB QPS/pool wait, Redis RTT, payload bytes, API p95/p99, invalidation lag, stale fills rejected. Test: condition bypass, unless veto null/large, hit không xét unless, sync/ unless conflict, self-invocation, tenant isolation, authorization revoke, replica lag, stale fill, Redis outage.

## 23. Checklist trước khi sử dụng condition và unless

~~~text
Yêu cầu hiện tại là bypass lookup hay phủ quyết cache put?
condition có chỉ dùng thông tin biết trước invocation không?
unless có thực sự cần #result sau invocation không?
Đã nhớ unless=true nghĩa là KHÔNG lưu result chưa?
Biểu thức unless có null-safe và xử lý Optional đúng không?
Tên tham số SpEL có metadata -parameters hay dùng #p0/#root.args?
condition=false có bị nhầm thành từ chối request/authorization không?
condition=false có bỏ qua entry cache nhưng không xóa entry không?
unless=true có bị nhầm thành evict entry cũ không?
@Cacheable HIT có bypass method và unless như dự kiến không?
Key có tenant, locale, projection, filter và schema version đúng không?
Authorization có được kiểm tra kể cả khi cached value HIT không?
Request minSourceVersion có bypass/validate cached value không?
@CachePut có được hiểu là method vẫn chạy khi condition=false không?
@CacheEvict có condition nhưng không có unless; beforeInvocation rõ chưa?
Cache invalidation có gắn với DB commit đúng ranh giới chưa?
sync=true có xung đột unless hoặc nhiều cache operations không?
Nếu bỏ sync, nguồn có single-flight/bulkhead tránh stampede không?
Timeout/503 có bị chuyển thành null/NOT_FOUND giả không?
Confirmed NOT_FOUND có negative TTL/invalidation riêng không?
Result quá lớn bị veto có khiến nhiều query lặp đến nguồn không?
CacheManager thực là Redis, Caffeine hay custom nhiều tầng?
Spring proxy và self-invocation đã được test bằng bean thật chưa?
TTL/eviction có được cấu hình độc lập với condition/unless không?
L2 Redis sang L1 Caffeine có giữ loadedAt/hard deadline không?
Replica lag và stale fill có cần sourceVersion/generation CAS không?
Policy mới có invalidate entry cũ/đổi namespace khi cần không?
Metrics có hit/miss, bypass, veto, source QPS, p95/p99 không?
Test có đủ hit, miss, exception, null, Optional, concurrency chưa?
Test multi-JVM, Redis outage, auth revoke và DB transaction chưa?
~~~

**Ghi nhớ:** Trong Spring Cache, **`condition` quyết định có tra cache trước khi method chạy**, còn **`unless` quyết định có bỏ qua cache put sau khi đã có result**. `condition=false` không chặn method; `unless=true` không xóa entry cũ; `@Cacheable` hit thường không gọi method và không đánh giá `unless` trên một result mới. `@CachePut` luôn thực thi method, `@CacheEvict` có condition nhưng không có unless, và `@Cacheable(sync=true)` không hỗ trợ unless. Hai predicate chỉ đúng khi đi cùng **cache key đúng phạm vi, authorization, TTL, invalidation, version fencing, chống stampede và đo tải nguồn**.
