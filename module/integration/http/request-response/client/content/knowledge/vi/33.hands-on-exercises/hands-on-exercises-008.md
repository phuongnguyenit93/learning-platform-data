# Thu thập dữ liệu nhiều trang với quota và khả năng tiếp tục

Một hệ thống tích hợp cần tải toàn bộ danh mục sản phẩm từ đối tác để đồng bộ sang kho dữ liệu nội bộ. API trả từng trang gồm danh sách items và cursor của trang tiếp theo. Provider giới hạn **60 requests mỗi phút trên một API key**; khi vượt quota, API trả **HTTP 429** kèm header **Retry-After**. Job có thể chạy hàng chục phút, bị deploy lại, mất mạng, hoặc process chết giữa lúc ghi dữ liệu và lưu vị trí đã đọc.

Một vòng lặp while (hasNext) { callApi(); save(items); } là chưa đủ. Nếu retry không giới hạn, job làm quota tệ hơn. Nếu lưu cursor trước khi commit dữ liệu, crash có thể làm mất records. Nếu commit dữ liệu trước rồi crash trước checkpoint, một trang sẽ được đọc lại; sink phải xử lý duplicate an toàn. Nếu hai instances chạy cùng job, chúng có thể tranh cursor và vượt quota dù mỗi instance tự giới hạn đúng.

Trong bài thực hành này, bạn xây dựng một **collector đồng bộ, có giới hạn tài nguyên, tuân thủ quota và có thể resume**. Mỗi trang được fetch tuần tự theo cursor, ghi vào sink bằng upsert/idempotency, rồi mới commit checkpoint. Khi gặp 429, client đọc Retry-After, chờ trong deadline hoặc lưu trạng thái pause để chạy tiếp sau. Một job đang chạy phải có owner/lease để hai workers không xử lý cùng checkpoint.

Bài thuộc module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** và chương **Bài tập tổng hợp**. Module học cách thiết kế HTTP client tin cậy cho tích hợp dịch vụ: URI, headers, methods, responses, authentication, timeouts, retry, connection pooling, observability và kiểm thử tình huống mạng bất thường. Ví dụ dùng **Java 21+, Spring Framework 6.1+ RestClient, JUnit 5 và MockWebServer**. Không có SPECIAL_NOTE bổ sung.

Sau khi hoàn thành, bạn có thể:

- Phân biệt **offset/page-number, keyset và cursor pagination**; chọn đúng mô hình theo contract provider.
- Xây một collector có page-size, max-pages, deadline, cancellation và bounded memory.
- Đọc **429, Retry-After, RateLimit-Limit, RateLimit-Remaining và RateLimit-Reset**.
- Áp dụng retry/backoff/jitter có giới hạn, không retry trước thời điểm provider cho phép và không vượt overall deadline.
- Phân biệt **per-process rate limiter** với quota dùng chung cho nhiều instances/API keys.
- Thiết kế **durable checkpoint** chứa query fingerprint, cursor, snapshot, page count và version.
- Ghi page data trước checkpoint, dùng idempotent upsert để chịu crash/replay.
- Kiểm soát concurrent job bằng lease/optimistic locking và tránh xử lý cùng cursor hai lần.
- Viết integration tests cho pagination, 429, Retry-After, crash/resume, cursor loop và quota.
- Quan sát progress, attempts, remaining quota, lag, duplicate records và trạng thái pause/failure.

> **Giới hạn ví dụ:** API /v1/items và các header/JSON trong bài là contract giả định. RateLimit-* theo RFC 9333 hoặc các header X-RateLimit-* của provider có thể có cú pháp/semantics khác; luôn theo tài liệu API cụ thể. Retry delay, page size và quota chỉ là số minh họa, không phải cấu hình production chung. Code fragments là hướng dẫn thực hành, cần compile/test với dependency BOM thực tế. Không có provider credentials hoặc dữ liệu production trong bài.

## 1. Bài toán và acceptance criteria

### 1.1. Scenario

~~~http
GET /v1/items?limit=100
Accept: application/json
Authorization: Bearer <token>
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
RateLimit-Limit: 60
RateLimit-Remaining: 57
RateLimit-Reset: 42

{
  "items": [
    {"id":"item-001","name":"Cable"},
    {"id":"item-002","name":"Adapter"}
  ],
  "nextCursor":"opaque-cursor-2",
  "hasMore":true,
  "snapshotId":"catalog-snapshot-2026-12-11"
}
~~~

Trang kế tiếp:

~~~http
GET /v1/items?limit=100&cursor=opaque-cursor-2
~~~

Khi vượt quota:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 12
RateLimit-Limit: 60
RateLimit-Remaining: 0
RateLimit-Reset: 12
Content-Type: application/problem+json
~~~

Các response mẫu có **100 records mỗi trang trong API thực**, nhưng snippet chỉ hiển thị hai records để dễ đọc. Cursor là **opaque token**: client lưu và gửi lại đúng giá trị provider cấp, không giải mã, không tự tăng số hoặc ghép chuỗi.

### 1.2. Acceptance criteria

Collector chỉ được xem là hoàn tất khi:

1. Mọi trang thuộc cùng query/snapshot được đọc theo thứ tự hợp đồng.
2. Không bỏ qua trang khi nhận 429, 503 hoặc lỗi transport tạm thời.
3. Không vượt giới hạn retry, page count, total duration, response bytes và concurrency.
4. Mỗi item được upsert theo stable identity; page replay không tạo duplicate business records.
5. Checkpoint chỉ tiến sau khi dữ liệu trang đã commit.
6. Restart từ checkpoint không phải bắt đầu lại toàn bộ nếu cursor còn hợp lệ.
7. Nếu cursor hết hạn hoặc snapshot thay đổi, job dừng ở trạng thái cần restart/reconcile, không âm thầm nhảy trang.
8. Hai workers không cùng sở hữu một job/checkpoint.
9. Job tuân thủ quota **trên toàn bộ instances dùng cùng credential**, không chỉ một JVM.
10. Metrics/logs cho biết pages/items/attempts, remaining quota, last cursor fingerprint, pause/failure state và thời gian chạy.

### 1.3. Đầu ra cần tạo trong lab

Ở cuối bài thực hành, cần có:

- Một PageSource gọi HTTP và trả page + quota metadata.
- Một QuotaGate giới hạn request starts.
- Một RetryPolicy xử lý 429/503/transport failures có deadline.
- Một CheckpointStore lưu vị trí tiếp tục.
- Một IdempotentSink ghi dữ liệu theo stable item ID.
- Một PageCollector điều phối pagination và commit order.
- JUnit tests cho success, 429, crash/replay, invalid cursor, concurrency conflict và cancellation.

## 2. Pagination: chọn mô hình đúng trước khi viết vòng lặp

### 2.1. Offset/page-number pagination

Ví dụ:

~~~http
GET /items?page=3&size=100
~~~

Ưu điểm là dễ lưu checkpoint (page=3), dễ ước lượng số trang nếu provider trả total count, và đôi khi có thể fetch song song. Nhược điểm: nếu records được thêm/xóa giữa các pages, offset có thể **trượt** khiến duplicate hoặc missing records. Một page-number checkpoint chỉ an toàn khi provider có snapshot/stable ordering contract hoặc dữ liệu không thay đổi theo cách ảnh hưởng offset.

### 2.2. Keyset pagination

Ví dụ:

~~~http
GET /items?afterId=SKU-00999&limit=100
~~~

Provider chọn records có key lớn hơn cursor hiện tại. Với ordering ổn định và key duy nhất, insert ở đầu danh sách ít làm page bị trượt hơn offset. Tuy nhiên key phải có **unique tie-breaker**; nếu sort theo createdAt mà nhiều records trùng timestamp, dùng (createdAt, id) thay vì timestamp đơn.

### 2.3. Cursor pagination

Ví dụ:

~~~json
{
  "items": [],
  "nextCursor": "opaque-cursor-2",
  "hasMore": true
}
~~~

Cursor có thể encode server-side snapshot, filter, sort position, tenant, expiry hoặc signature. Client cần:

- Lưu nguyên cursor, không chỉnh sửa.
- Gắn cursor với đúng **query fingerprint** và snapshot.
- Không dùng cursor của một API/tenant/filter cho query khác.
- Không log raw cursor nếu nó có thể chứa dữ liệu hoặc quyền truy cập.
- Xử lý cursor expired theo contract (restart snapshot, full rescan/dedupe hoặc manual recovery).

### 2.4. So sánh nhanh

| Mô hình | Checkpoint tối thiểu | Điểm cần chú ý |
| --- | --- | --- |
| **Page number/offset** | page index, page size | Data mutation có thể gây skip/duplicate. |
| **Keyset** | last unique sort key | Stable ordering và unique tie-breaker. |
| **Cursor** | opaque nextCursor + snapshot | Token có thể expire/invalid và không được tự tạo. |

### 2.5. Trong bài này chọn cursor pagination

Ta dùng nextCursor vì nó mô phỏng provider có thể giữ snapshot và giới hạn page traversal. null cursor có nghĩa **trang đầu tiên**. nextCursor == null và hasMore == false là trang cuối theo contract mẫu. Nếu hasMore == true nhưng nextCursor == null, response không hợp lệ: dừng job thay vì lặp vô hạn hoặc đánh dấu complete.

### 2.6. Không suy hasMore từ số items

Một trang có ít hơn pageSize items vẫn có thể còn trang tiếp theo, và trang rỗng có thể là terminal hoặc provider anomaly tùy contract. Hãy dùng hasMore/nextCursor hoặc link relation do API định nghĩa. Đừng suy hasMore = items.size() == pageSize nếu provider không cam kết điều đó.

## 3. Quota và HTTP rate limiting

### 3.1. 429 là tín hiệu điều tiết, không phải lỗi để retry ngay

**HTTP 429 Too Many Requests** cho biết client đã gửi quá nhiều requests trong một khoảng thời gian theo policy server. Response có thể mang **Retry-After** để gợi ý thời điểm thử lại. Một vòng retry tức thời:

~~~text
GET page 8 -> 429
retry immediately -> 429
retry immediately -> 429
... thousands of requests
~~~

sẽ tạo retry storm, tăng quota pressure và làm các callers khác cùng credential bị ảnh hưởng. Khi nhận 429, collector phải **ngừng phát request mới**, tính delay theo Retry-After, điều chỉnh quota gate và chỉ retry nếu còn budget.

### 3.2. Retry-After có hai dạng thường gặp

~~~http
Retry-After: 12
~~~

Delta seconds: chờ ít nhất 12 giây.

~~~http
Retry-After: Fri, 11 Dec 2026 10:30:00 GMT
~~~

HTTP-date: tính thời gian còn lại tới timestamp đó bằng wall clock. Sau khi tính delay, dùng **monotonic clock** để đo khoảng chờ trong process. Nếu header sai định dạng, fallback theo policy có giới hạn; không parse lỗi rồi retry ngay.

### 3.3. RateLimit headers

~~~http
RateLimit-Limit: 60
RateLimit-Remaining: 57
RateLimit-Reset: 42
~~~

Các trường này cho biết quota limit, số requests còn lại và thời gian tới reset theo semantics/format của chuẩn/provider. RFC 9333 định nghĩa các field RateLimit-*; API thực tế có thể dùng X-RateLimit-* hoặc cấu trúc riêng. **Đọc docs provider**, đừng giả định mọi reset là Unix timestamp hoặc mọi header value là integer.

### 3.4. Quota key phải phản ánh phạm vi server

Quota có thể tính theo:

- API key hoặc OAuth client ID.
- Tenant/merchant/account.
- Endpoint family hoặc resource.
- IP address hoặc organization.
- Tổng requests across all regions/instances.

Rate limiter local của một JVM chỉ điều tiết **process đó**. Nếu 10 instances dùng chung một API key, mỗi instance cho phép 60 requests/minute sẽ tạo tổng tối đa 600 requests/minute, vượt quota 60 của provider. Cần distributed limiter/shared coordinator hoặc partition quota được provider xác nhận.

### 3.5. Phân biệt request rate và page rate

Một trang có thể phát sinh:

- 1 GET page.
- 1 GET retry sau 429.
- 1 GET token refresh.
- 1 GET status reconciliation.

Provider quota thường đếm **HTTP attempts**, không phải số pages thành công. Metrics phải tách pages_committed với http_attempts và retry_attempts.

### 3.6. Quota gate nằm trước mọi HTTP attempt

~~~mermaid
flowchart TD
    A["Next page cursor"] --> B["Overall deadline check"]
    B --> C["Acquire shared quota permit"]
    C --> D["HTTP attempt"]
    D --> E{"Status"}
    E -->|200| F["Persist page then checkpoint"]
    E -->|429| G["Parse Retry-After / update quota gate"]
    E -->|503/transient| H["Bounded retry decision"]
    G --> I["Wait or durably pause"]
    H --> B
    I --> B
    F --> J{"hasMore?"}
    J -->|Yes| A
    J -->|No| K["Complete job"]
~~~

Quota permit phải được acquire **mỗi lần gửi HTTP**, kể cả retry. Đừng chỉ acquire một permit trước vòng lặp page rồi cho retries chạy ngoài limiter.

## 4. Định nghĩa contract của job và checkpoint

### 4.1. Job key và query fingerprint

Một checkpoint không chỉ chứa cursor. Nó phải gắn với identity của công việc:

~~~text
jobKey = "catalog-sync:tenant-42"
queryFingerprint = SHA-256(
  endpointVersion + tenant + filters + sort + pageSize + snapshotPolicy
)
pageSize = 100
snapshotId = "catalog-snapshot-2026-12-11"
nextCursor = "opaque-cursor-2"
pagesCommitted = 7
complete = false
version = 8
~~~

Nếu restart với **filter khác, tenant khác, page size không tương thích hoặc API version khác**, không được tiếp tục từ cursor cũ. Cursor thường chỉ có ý nghĩa trong query context ban đầu. Query fingerprint nên hash canonical query configuration; không đưa access token/secret vào fingerprint.

### 4.2. Schema checkpoint minh họa

~~~sql
CREATE TABLE pagination_checkpoint (
    job_key             VARCHAR(200) PRIMARY KEY,
    query_fingerprint   VARCHAR(128) NOT NULL,
    next_cursor         TEXT,
    snapshot_id         VARCHAR(200),
    pages_committed     BIGINT NOT NULL,
    complete            BOOLEAN NOT NULL,
    version              BIGINT NOT NULL,
    fencing_token       BIGINT NOT NULL DEFAULT 0,
    updated_at           TIMESTAMP NOT NULL
);
~~~

Đây là schema minh họa; dialect thực tế có thể cần TIMESTAMPTZ, encrypted cursor column, giới hạn độ dài hoặc JSON metadata. Nếu cursor chứa sensitive state, **encrypt at rest** và redacted logs.

### 4.3. Checkpoint phải lưu cursor của trang kế tiếp

Sau khi fetch cursor opaque-cursor-7 và commit items:

~~~text
current request cursor = opaque-cursor-7
response nextCursor    = opaque-cursor-8
sink commit            = page 8 data durable
checkpoint nextCursor  = opaque-cursor-8
pagesCommitted         = 8
~~~

Khi restart, collector gửi **opaque-cursor-8**. Nếu lưu cursor vừa request xong, nó sẽ đọc lại page 8 (có thể an toàn nhờ idempotent sink nhưng tốn quota). Nếu lưu cursor trang tiếp theo **trước khi sink commit**, crash có thể bỏ qua page hiện tại và mất dữ liệu.

### 4.4. Checkpoint và sink: thứ tự commit quan trọng

~~~mermaid
sequenceDiagram
    participant C as Collector
    participant P as Provider
    participant S as Data Sink
    participant K as Checkpoint Store
    C->>P: GET page with cursor N
    P-->>C: items + nextCursor N+1
    C->>S: Upsert page N items
    S-->>C: Commit successful
    C->>K: Save nextCursor N+1
    K-->>C: Checkpoint committed
~~~

**Sink commit trước, checkpoint sau.** Nếu process chết giữa hai commits, trang có thể được replay; upsert/dedup xử lý an toàn. Nếu checkpoint được commit trước sink và process chết sau đó, trang bị bỏ qua và dữ liệu mất. Nếu sink và checkpoint cùng database, có thể commit cả hai trong **một transaction** để atomicity tốt hơn.

### 4.5. At-least-once là kỳ vọng thực tế

Khi provider và sink/checkpoint không cùng transaction, collector thường đảm bảo **at-least-once page processing**. Điều đó có nghĩa một page có thể được đọc và xử lý lại. Với sink idempotent, kết quả cuối cùng tương đương một lần ghi theo business identity. Không tuyên bố exactly-once end-to-end chỉ vì checkpoint được lưu.

### 4.6. Lease/lock để tránh hai workers cùng job

Một row checkpoint có version/optimistic locking giúp phát hiện update race, nhưng cần thêm **job lease** hoặc ownership token để ngăn hai collectors cùng fetch cursor. Lease nên có owner ID, expiry/heartbeat và fencing/version token. Worker hết lease không được tiếp tục ghi/checkpoint sau khi worker mới đã nhận ownership.

### 4.7. Cursor expiration

Provider có thể trả 400/410 khi cursor hoặc snapshot hết hạn. Hành vi phải theo contract:

- Nếu provider cho resume/restart snapshot, tạo một run/snapshot mới và bắt đầu lại có dedupe.
- Nếu cursor có status endpoint, xác minh job/provider state trước.
- Nếu phải full rescan, đánh dấu **RESTART_REQUIRED**; không reset checkpoint im lặng.
- Nếu dữ liệu không idempotent hoặc không có stable key, dừng và yêu cầu reconciliation.

### 4.8. Không lưu cursor trong logs/metrics

Cursor có thể chứa filter/snapshot state hoặc token có chữ ký. Log **cursor hash/fingerprint** và page index, không log raw cursor. Không dùng cursor làm metric label; cardinality sẽ tăng theo từng trang.

## 5. Thiết kế các thành phần của collector

### 5.1. Tách trách nhiệm

~~~mermaid
flowchart TD
    A["PageCollector"] --> B["PageSource / RestClient"]
    A --> C["QuotaGate"]
    A --> D["RetryExecutor"]
    A --> E["IdempotentSink"]
    A --> F["CheckpointStore"]
    A --> G["JobLease"]
    B --> H["Provider API"]
    E --> I["Target database"]
    F --> I
    C --> J["Shared quota coordinator"]
~~~

Collector điều phối thứ tự và state machine; PageSource chỉ biết HTTP contract; QuotaGate chỉ điều tiết request starts; RetryExecutor quyết định delay/attempts; sink lưu records idempotently; checkpoint store lưu vị trí tiếp tục. Tách các thành phần giúp unit test quota/checkpoint mà không cần HTTP server, và integration test HTTP mà không cần database production.

### 5.2. Data types

~~~java
import java.util.List;

public record CatalogItem(String id, String name) {
}

public record PageResponse<T>(
        List<T> items,
        String nextCursor,
        Boolean hasMore,
        String snapshotId) {
    public PageResponse {
        if (items == null) {
            throw new IllegalArgumentException("items field is required");
        }
        if (hasMore == null) {
            throw new IllegalArgumentException("hasMore field is required");
        }
        if (snapshotId == null || snapshotId.isBlank()) {
            throw new IllegalArgumentException("snapshotId is required");
        }
        items = List.copyOf(items);
    }
}

public record QuotaSnapshot(
        Long limit,
        Long remaining,
        Long resetAfterSeconds) {
}

public record FetchedPage<T>(
        PageResponse<T> page,
        QuotaSnapshot quota) {
}
~~~

Nếu provider cho phép null item entries, constructor List.copyOf sẽ reject; đây thường là điều tốt cho catalog records, nhưng hãy xác nhận contract. **snapshotId** phải giữ nguyên trong suốt run nếu provider cam kết snapshot consistency.

### 5.3. Interfaces của các thành phần

~~~java
import java.time.Duration;
import java.util.List;

public interface PageSource<T> {
    FetchedPage<T> fetch(String cursor, int pageSize);
}

public interface IdempotentSink<T> {
    void upsertPage(String jobKey, List<T> items);
}

public interface CheckpointStore {
    Checkpoint loadOrCreate(
            String jobKey, String queryFingerprint);

    void saveAfterSinkCommit(
            Checkpoint next, long expectedVersion,
            long fencingToken);
}

public interface QuotaGate {
    void acquire(Deadline deadline);
    void observe(QuotaSnapshot snapshot);
    void deferFor(Duration delay);
}

public interface JobLease extends AutoCloseable {
    void assertOwned();
    long fencingToken();
    @Override
    void close();
}
~~~

**saveAfterSinkCommit** được gọi sau khi sink xác nhận durable commit. Store phải so version/owner fencing token để không cho stale worker ghi đè checkpoint mới. Nếu sink và checkpoint dùng cùng database, có thể thiết kế một transaction chung thay vì hai commits riêng.

### 5.4. Checkpoint record

~~~java
public record Checkpoint(
        String jobKey,
        String queryFingerprint,
        String nextCursor,
        String snapshotId,
        long pagesCommitted,
        boolean complete,
        long version) {

    public static Checkpoint initial(
            String jobKey, String queryFingerprint) {
        return new Checkpoint(
                jobKey, queryFingerprint, null,
                null, 0, false, 0);
    }
}
~~~

Cursor null ở checkpoint đầu tiên có nghĩa fetch trang đầu. Khi trang cuối được commit, complete=true và nextCursor=null. Khi restart, job đã complete thì không fetch lại. Query fingerprint mismatch phải fail rõ ràng, không overwrite checkpoint cũ.

### 5.5. Job specification

~~~java
import java.time.Duration;

public record JobSpec(
        String jobKey,
        String queryFingerprint,
        int pageSize,
        long maxPages,
        Duration maxRunDuration) {

    public JobSpec {
        if (jobKey == null || jobKey.isBlank()) {
            throw new IllegalArgumentException("jobKey required");
        }
        if (queryFingerprint == null || queryFingerprint.isBlank()) {
            throw new IllegalArgumentException("queryFingerprint required");
        }
        if (pageSize < 1 || pageSize > 500) {
            throw new IllegalArgumentException("pageSize out of range");
        }
        if (maxPages < 1 || maxRunDuration.isNegative()
                || maxRunDuration.isZero()) {
            throw new IllegalArgumentException("invalid job limits");
        }
    }
}
~~~

Giới hạn pageSize 500 và maxRunDuration phải là **policy ứng dụng/provider cụ thể**, không phải giới hạn chung của HTTP. Nếu provider tối đa 100, đặt max=100; nếu payload rất lớn, giảm page size và giới hạn response bytes.

## 6. RestClient PageSource: status, body và quota headers

### 6.1. Exception có giữ metadata

~~~java
public final class RetryablePageFailure
        extends RuntimeException {
    private final int status;
    private final String retryAfter;
    private final QuotaSnapshot quota;

    public RetryablePageFailure(
            int status,
            String retryAfter,
            QuotaSnapshot quota) {
        super("Retryable provider response: HTTP " + status);
        this.status = status;
        this.retryAfter = retryAfter;
        this.quota = quota;
    }

    public int status() { return status; }
    public String retryAfter() { return retryAfter; }
    public QuotaSnapshot quota() { return quota; }
}
~~~

Không lưu raw error body trong exception message. Có thể bổ sung provider request ID đã sanitize để trace, nhưng không đưa Authorization/cursor vào message.

### 6.2. Parse quota snapshot

~~~java
import org.springframework.http.HttpHeaders;

static QuotaSnapshot readQuota(HttpHeaders headers) {
    return new QuotaSnapshot(
            parseLong(headers.getFirst("RateLimit-Limit")),
            parseLong(headers.getFirst("RateLimit-Remaining")),
            parseLong(headers.getFirst("RateLimit-Reset")));
}

static Long parseLong(String value) {
    if (value == null) return null;
    try {
        return Long.parseLong(value.trim());
    } catch (NumberFormatException ignored) {
        return null;
    }
}
~~~

Đây chỉ parse dạng số đơn giản của fixture. Một provider dùng Structured Fields hoặc X-RateLimit-Reset dạng epoch seconds cần parser riêng theo contract. Không biến null/invalid header thành quota=0; **unknown** phải khác **exhausted**.

### 6.3. RestClientPageSource hoàn chỉnh

~~~java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class RestClientPageSource
        implements PageSource<CatalogItem> {
    private final RestClient client;
    private final ObjectMapper mapper;

    public RestClientPageSource(
            RestClient client, ObjectMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    @Override
    public FetchedPage<CatalogItem> fetch(
            String cursor, int pageSize) {
        return client.get()
                .uri(builder -> {
                    var uri = builder.path("/v1/items")
                            .queryParam("limit", pageSize);
                    if (cursor != null) {
                        uri.queryParam("cursor", cursor);
                    }
                    return uri.build();
                })
                .accept(MediaType.APPLICATION_JSON)
                .exchange((request, response) -> {
                    int status =
                            response.getStatusCode().value();
                    HttpHeaders headers = response.getHeaders();
                    QuotaSnapshot quota = readQuota(headers);

                    if (status == 429 || status == 503) {
                        throw new RetryablePageFailure(
                                status,
                                headers.getFirst(HttpHeaders.RETRY_AFTER),
                                quota);
                    }
                    if (status < 200 || status >= 300) {
                        throw new IllegalStateException(
                                "Provider HTTP status " + status);
                    }

                    PageResponse<CatalogItem> page =
                            mapper.readValue(
                                    response.getBody(),
                                    new TypeReference<
                                            PageResponse<CatalogItem>>() {});
                    if (page == null) {
                        throw new IllegalStateException(
                                "Empty page response");
                    }
                    return new FetchedPage<>(page, quota);
                });
    }
}
~~~

Ở đây dùng **exchange** để đọc status và Retry-After trước khi decode success body. Exchange callback chịu trách nhiệm phân loại status vì default retrieve status handlers không áp theo cùng cách. Spring quản lý đóng response sau callback; nếu tự retain stream/buffers ra ngoài callback, phải thiết kế resource ownership khác. Trong production nên có status taxonomy riêng cho 400 cursor expired, 401/403, 404, 429/503 và response schema errors.

### 6.4. Xây RestClient bean theo upstream

~~~java
import org.springframework.web.client.RestClient;

RestClient catalogClient = RestClient.builder()
        .baseUrl("https://catalog.example.test")
        .defaultHeader(
                HttpHeaders.ACCEPT,
                MediaType.APPLICATION_JSON_VALUE)
        .requestFactory(configuredPooledRequestFactory)
        .build();

PageSource<CatalogItem> source =
        new RestClientPageSource(catalogClient, objectMapper);
~~~

**configuredPooledRequestFactory** và **objectMapper** được quản lý/inject từ application. Không tạo RestClient/request factory/connection pool cho mỗi page. Authentication interceptor phải lấy token hợp lệ theo request và giới hạn đúng provider origin. Không log raw cursor hoặc bearer token.

### 6.5. Body và error response

429/503 được phân loại trước khi đọc success DTO. Nếu cần parse problem body, đọc bounded bytes và giữ actual status. Với HTTP 200 nhưng body rỗng, malformed JSON hoặc thiếu nextCursor khi hasMore=true, dừng job như **PROVIDER_CONTRACT_FAILURE**, không tự coi là trang cuối. Nếu body quá lớn, giới hạn bytes/decoder và fail an toàn.

### 6.6. Cursor trong query string

Cursor là opaque string, cần encode như query parameter qua UriBuilderFactory. Không tự nối query string hoặc double-encode. Test cursor có ký tự plus, slash, equals, percent, Unicode; provider phải nhận lại cùng logical token sau URI decoding. Nếu cursor rất dài hoặc nhạy cảm, provider có thể hỗ trợ POST-based pagination hoặc token header thay query string.

## 7. Deadline, Retry-After và bounded retry

### 7.1. Deadline cho một lần chạy job

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

public record Deadline(long atNanos) {
    public static Deadline after(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("positive budget required");
        }
        return new Deadline(System.nanoTime() + budget.toNanos());
    }

    public Duration remaining() {
        long nanos = atNanos - System.nanoTime();
        return nanos <= 0 ? Duration.ZERO : Duration.ofNanos(nanos);
    }

    public void requireRemaining() {
        if (remaining().isZero()) {
            throw new IllegalStateException(
                    "Job run deadline exceeded");
        }
    }
}
~~~

Deadline dùng **System.nanoTime()** để đo elapsed trong một JVM. Không persist atNanos và không truyền nó qua HTTP sang process khác; khi pause/resume, lưu wall-clock nextRunAt ở durable job scheduler và tạo deadline mới cho lần chạy mới. Với durations cực lớn cần kiểm tra overflow; job đồng bộ thường nên có budget hữu hạn theo giờ/phút.

### 7.2. Parser Retry-After cho delta seconds và HTTP-date

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;

public final class RetryAfterParser {
    private RetryAfterParser() {}

    public static Optional<Duration> parse(
            String value, Clock clock) {
        if (value == null || value.isBlank()) {
            return Optional.empty();
        }

        String trimmed = value.trim();
        try {
            long seconds = Long.parseLong(trimmed);
            if (seconds < 0) return Optional.empty();
            return Optional.of(Duration.ofSeconds(seconds));
        } catch (NumberFormatException ignored) {
            // Try HTTP-date below.
        }

        try {
            Instant retryAt = ZonedDateTime.parse(
                    trimmed,
                    DateTimeFormatter.RFC_1123_DATE_TIME)
                    .toInstant();
            Duration delay = Duration.between(
                    clock.instant(), retryAt);
            return Optional.of(
                    delay.isNegative() ? Duration.ZERO : delay);
        } catch (DateTimeParseException ignored) {
            return Optional.empty();
        }
    }
}
~~~

Nếu Retry-After không parse được, dùng bounded exponential backoff theo policy; không retry ngay. Với HTTP-date, clock skew giữa client/provider có thể ảnh hưởng delay. Nên có clock sync tốt và **không bao giờ thử trước** thời điểm server yêu cầu khi giá trị hợp lệ; có thể thêm positive jitter sau thời điểm đó để giảm herd. Cap inline wait; nếu server yêu cầu chờ quá lâu, persist nextRunAt thay vì giữ một thread ngủ nhiều phút.

### 7.3. Retry policy

Một policy minh họa:

~~~text
maxAttempts       = 4 (tính cả lần đầu)
baseBackoff       = 250 ms
maxBackoff        = 5 s
maxInlineWait     = 3 s
overallRunBudget  = 20 s
jitter            = 0..200 ms, positive only
retry statuses    = 429, 503 (GET pagination only)
retry transport   = selected transient connect/reset failures
never retry       = 400 cursor invalid, 401/403, schema error
~~~

Nếu Retry-After hợp lệ là 30 giây mà maxInlineWait=3 giây, **không rút ngắn 30 giây thành 3 giây**. Lưu job ở trạng thái PAUSED/DEFERRED với nextRunAt ít nhất 30 giây sau, rồi release worker/lease theo policy. Nếu deadline hiện tại chỉ còn 2 giây, không giữ thread chờ; kết thúc lượt chạy và để scheduler resume sau.

### 7.4. RetryExecutor mẫu cho 429/503

~~~java
import java.time.Clock;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.function.DoubleSupplier;
import java.util.function.Supplier;

public final class RetryExecutor {
    private final int maxAttempts;
    private final Duration baseBackoff;
    private final Duration maxBackoff;
    private final Duration maxInlineWait;
    private final Clock clock;
    private final DoubleSupplier jitter;

    public RetryExecutor(
            int maxAttempts,
            Duration baseBackoff,
            Duration maxBackoff,
            Duration maxInlineWait,
            Clock clock,
            DoubleSupplier jitter) {
        this.maxAttempts = maxAttempts;
        this.baseBackoff = baseBackoff;
        this.maxBackoff = maxBackoff;
        this.maxInlineWait = maxInlineWait;
        this.clock = clock;
        this.jitter = jitter;
    }

    public <T> T execute(
            Deadline deadline,
            QuotaGate quota,
            Supplier<T> operation) {
        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            deadline.requireRemaining();
            quota.acquire(deadline);
            deadline.requireRemaining();
            try {
                return operation.get();
            } catch (RetryablePageFailure failure) {
                quota.observe(failure.quota());
                Duration serverDelay = RetryAfterParser
                        .parse(failure.retryAfter(), clock)
                        .orElse(null);
                Duration delay = chooseDelay(attempt, serverDelay);
                boolean sharedDefer = failure.status() == 429
                        || (failure.status() == 503
                            && failure.retryAfter() != null);
                if (attempt == maxAttempts) {
                    if (sharedDefer) quota.deferFor(delay);
                    throw new JobDeferredException(
                            failure.status(), delay);
                }
                waitOrDefer(
                        deadline, quota, failure.status(), delay,
                        sharedDefer);
            } catch (RetryableTransportFailure failure) {
                Duration delay = chooseDelay(attempt, null);
                if (attempt == maxAttempts) {
                    throw new JobDeferredException(null, delay);
                }
                waitOrDefer(deadline, quota, null, delay, false);
            }
        }
        throw new IllegalStateException("unreachable retry state");
    }

    private void waitOrDefer(
            Deadline deadline,
            QuotaGate quota,
            Integer status,
            Duration delay,
            boolean sharedDefer) {
        // A 429 (or provider-wide 503 Retry-After) pauses the quota scope.
        if (sharedDefer) quota.deferFor(delay);
        Duration remaining = deadline.remaining();
        if (delay.compareTo(remaining) >= 0
                || delay.compareTo(maxInlineWait) > 0) {
            throw new JobDeferredException(status, delay);
        }
        try {
            TimeUnit.NANOSECONDS.sleep(delay.toNanos());
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new JobInterruptedException(ex);
        }
    }

    private Duration chooseDelay(
            int attempt, Duration serverDelay) {
        if (serverDelay != null
                && serverDelay.compareTo(maxInlineWait) > 0) {
            return serverDelay;
        }
        long multiplier = 1L << Math.min(attempt - 1, 20);
        Duration exponential = baseBackoff.multipliedBy(multiplier);
        if (exponential.compareTo(maxBackoff) > 0) {
            exponential = maxBackoff;
        }
        Duration floor = serverDelay == null
                ? exponential
                : serverDelay.compareTo(exponential) > 0
                    ? serverDelay : exponential;

        long jitterMillis =
                Math.max(0, Math.min(200, (long) (jitter.getAsDouble() * 200)));
        return floor.plusMillis(jitterMillis);
    }
}
~~~

**JobDeferredException** và **JobInterruptedException** là exception ứng dụng cần định nghĩa. Ví dụ retry 429/503 và transient transport đã phân loại ở mục 7.5. Không catch mọi RuntimeException hoặc mọi ResourceAccessException rồi retry. Validate constructor inputs (maxAttempts >= 1, durations không âm, jitter trong [0,1]) ở implementation đầy đủ. Với Retry-After dài hơn maxInlineWait, defer durable; không giảm delay server yêu cầu.

### 7.5. Phân loại lỗi transport transient

Chỉ bọc các lỗi được đánh giá transient và có thể replay an toàn cho **GET pagination**:

~~~java
import org.springframework.web.client.ResourceAccessException;
import java.util.function.Predicate;

public final class ClassifiedPageSource<T>
        implements PageSource<T> {
    private final PageSource<T> delegate;
    private final Predicate<Throwable> transientClassifier;

    public ClassifiedPageSource(
            PageSource<T> delegate,
            Predicate<Throwable> transientClassifier) {
        this.delegate = delegate;
        this.transientClassifier = transientClassifier;
    }

    @Override
    public FetchedPage<T> fetch(String cursor, int pageSize) {
        try {
            return delegate.fetch(cursor, pageSize);
        } catch (ResourceAccessException ex) {
            if (transientClassifier.test(ex)) {
                throw new RetryableTransportFailure(ex);
            }
            throw ex;
        }
    }
}
~~~

RetryableTransportFailure là exception ứng dụng:

~~~java
public final class RetryableTransportFailure
        extends RuntimeException {
    public RetryableTransportFailure(Throwable cause) {
        super("Transient HTTP transport failure", cause);
    }
}
~~~

Classifier phải kiểm tra cause chain và chỉ nhận các lỗi transient đã xác định theo transport/JDK; **không** retry SSL certificate/hostname failures, invalid URI, authentication, JSON decode, cursor expired hoặc mọi IOException một cách blanket. Nếu request body không replayable hoặc operation có side effect, policy cần khác. RetryExecutor hiện chỉ nhận RetryablePageFailure (429/503) và RetryableTransportFailure; các exception khác dừng job.

### 7.6. Quota gate phải chặn cả retries

### 7.5. Quota gate phải chặn cả retries

RetryExecutor gọi quota.acquire ở **mỗi attempt**. Khi nhận RateLimitRemaining thấp, QuotaGate có thể giảm tốc request starts trước khi nhận 429. Khi 429 (hoặc 503 có Retry-After áp dụng cho toàn provider), deferFor(delay) cập nhật not-before time cho workers dùng cùng quota key. Backoff do transport failure được áp ở job hiện tại; không tự chặn quota của các workers khác. Với nhiều replicas, lưu shared not-before trong Redis/database/distributed rate limiter hoặc dịch vụ quota coordinator; local sleep chỉ chặn một worker.

### 7.7. Chọn retry theo operation semantics

Pagination GET là read-only theo contract mẫu nên có thể retry hữu hạn. Không áp RetryExecutor này một cách mù quáng cho POST tạo đơn/charge. Một POST timeout sau send có thể đã commit; cần idempotency key và provider reconciliation. Retry policy nên nằm sau một lớp **retry eligibility** biết method, request replayability, provider contract, remaining deadline và operation state.

### 7.8. Retry-After và quota headers cùng cập nhật gate

Khi response 200/429/503 có quota snapshot:

- Remaining thấp: giảm tốc độ cấp permit.
- Reset gần: schedule next allowed attempt theo provider contract.
- 429 + Retry-After: set shared not-before tối thiểu theo delay.
- Header thiếu/không parse: giữ limiter conservative, không assume unlimited.

RateLimit-Reset có thể chỉ là **gợi ý thời gian reset**, không thay Retry-After nếu server đã gửi Retry-After cho response 429.

## 8. QuotaGate: local và distributed

### 8.1. Interface chưa đủ để bảo vệ quota toàn cụm

~~~java
public interface QuotaGate {
    void acquire(Deadline deadline);
    void observe(QuotaSnapshot snapshot);
    void deferFor(Duration delay);
}
~~~

Interface chỉ là hợp đồng. Implementation cần một **quota key** phù hợp với provider, ví dụ:

~~~text
provider = catalog
credentialId = catalog-service-account-1
quotaScope = API_KEY + /v1/items
region = global (nếu provider quota global)
~~~

Không dùng raw API key làm Redis key/log; dùng stable non-secret credential identifier hoặc HMAC fingerprint.

### 8.2. Token bucket

Một token bucket có:

- Capacity: số tokens tối đa được tích lũy.
- Refill rate: tốc độ tạo token.
- Acquire: một HTTP attempt tiêu một token.
- No token: chờ hoặc reject theo deadline.

Với quota 60 requests/minute, một limiter đơn giản có thể refill trung bình 1 token/second. Nhưng nếu provider áp sliding window, burst limit hoặc quota theo endpoint/tenant, token bucket chỉ là approximation. **Không vượt burst limit** bằng cách tích lũy 60 tokens rồi bắn cùng lúc nếu provider không cho phép.

### 8.3. Leaky bucket/fixed window/sliding window

| Cơ chế | Đặc điểm | Rủi ro |
| --- | --- | --- |
| **Fixed window** | Reset theo phút cố định. | Burst ở ranh giới hai windows có thể gấp đôi. |
| **Sliding window** | Đếm requests trong cửa sổ trượt. | Cần state/memory/distributed coordination. |
| **Token bucket** | Cho burst trong capacity, refill đều. | Không phù hợp nếu provider không cho burst. |
| **Leaky bucket** | Phát request đều theo tốc độ. | Có thể queue latency; cần bounded queue. |

Chọn algorithm dựa vào provider quota semantics và yêu cầu latency. Quota headers quan sát từ server giúp hiệu chỉnh nhưng không thay thế limiter.

### 8.4. Distributed coordination

Với 4 instances cùng một API key, local rate=1 req/s mỗi instance vẫn tạo tổng 4 req/s. Nếu provider quota=1 req/s global, cần một limiter dùng chung hoặc partition quota thành các allocations có fencing/lease. Shared limiter nên:

- Atomic acquire across instances.
- Có TTL/cleanup cho quota keys.
- Xử lý clock/time drift.
- Bounded wait và deadline.
- Chịu Redis/network outage theo fail-closed hoặc conservative fallback policy.
- Hỗ trợ fairness giữa jobs/tenants khi cùng credential.

Nếu quota service không sẵn sàng, fail-open có thể gây 429 storm; fail-closed có thể dừng sync. Quyết định phụ thuộc mức độ quan trọng của dữ liệu và provider contract.

### 8.5. Không giữ job lease trong thời gian chờ dài

Nếu Retry-After 60 giây, worker không nhất thiết phải ngủ giữ job lease và thread. Có thể:

1. Persist state PAUSED và nextRunAt.
2. Ghi checkpoint hiện tại (cursor chưa tiến).
3. Release worker/lease.
4. Scheduler reacquire lease khi đến hạn.
5. Verify query fingerprint/snapshot/lease token rồi resume.

Nếu giữ lease, phải heartbeat và lease expiry đủ dài; worker crash không được khóa job vĩnh viễn.

## 9. PageCollector: fetch, persist, checkpoint, resume

### 9.1. Thứ tự xử lý của một page

~~~text
1. Assert job lease still owned.
2. Check run deadline and maxPages.
3. Acquire quota permit.
4. Fetch current cursor (with bounded retries).
5. Validate page schema, cursor progression and snapshot.
6. Upsert page items into durable sink.
7. Assert lease/fencing token still valid.
8. Save nextCursor and increment checkpoint version.
9. Continue, or mark complete when hasMore=false.
~~~

Nếu bước 6 thành công nhưng bước 8 thất bại, lần chạy sau có thể fetch lại cùng page. Sink phải upsert theo identity để replay an toàn. Nếu bước 8 chạy trước bước 6, crash có thể làm mất records; **không đảo thứ tự này**.

### 9.2. Collector implementation

~~~java
import java.time.Duration;
import java.util.HashSet;
import java.util.Set;

public final class PageCollector {
    private final PageSource<CatalogItem> source;
    private final IdempotentSink<CatalogItem> sink;
    private final CheckpointStore checkpoints;
    private final QuotaGate quota;
    private final RetryExecutor retries;

    public PageCollector(
            PageSource<CatalogItem> source,
            IdempotentSink<CatalogItem> sink,
            CheckpointStore checkpoints,
            QuotaGate quota,
            RetryExecutor retries) {
        this.source = source;
        this.sink = sink;
        this.checkpoints = checkpoints;
        this.quota = quota;
        this.retries = retries;
    }

    public void collect(JobSpec spec, JobLease lease) {
        Deadline deadline = Deadline.after(spec.maxRunDuration());
        Checkpoint checkpoint = checkpoints.loadOrCreate(
                spec.jobKey(), spec.queryFingerprint());

        if (!checkpoint.queryFingerprint()
                .equals(spec.queryFingerprint())) {
            throw new IllegalStateException(
                    "Checkpoint belongs to another query");
        }
        if (checkpoint.complete()) return;

        Set<String> cursorsSeenThisRun = new HashSet<>();
        if (checkpoint.nextCursor() != null) {
            cursorsSeenThisRun.add(checkpoint.nextCursor());
        }

        while (!checkpoint.complete()) {
            lease.assertOwned();
            deadline.requireRemaining();

            if (checkpoint.pagesCommitted() >= spec.maxPages()) {
                throw new JobPageLimitReached(
                        checkpoint.pagesCommitted());
            }

            String requestCursor = checkpoint.nextCursor();
            FetchedPage<CatalogItem> fetched =
                    retries.execute(
                            deadline,
                            quota,
                            () -> source.fetch(
                                    requestCursor, spec.pageSize()));

            PageResponse<CatalogItem> page = fetched.page();
            validatePage(page, requestCursor, checkpoint,
                    cursorsSeenThisRun, spec.pageSize());
            quota.observe(fetched.quota());

            // Durable and idempotent. Must commit before checkpoint.
            sink.upsertPage(spec.jobKey(), page.items());

            // If lease was lost while writing, don't let stale worker
            // advance the cursor. A replay is safe because sink upserts.
            lease.assertOwned();

            boolean complete = !page.hasMore();
            Checkpoint next = new Checkpoint(
                    checkpoint.jobKey(),
                    checkpoint.queryFingerprint(),
                    complete ? null : page.nextCursor(),
                    page.snapshotId() != null
                            ? page.snapshotId()
                            : checkpoint.snapshotId(),
                    checkpoint.pagesCommitted() + 1,
                    complete,
                    checkpoint.version() + 1);

            checkpoints.saveAfterSinkCommit(
                    next, checkpoint.version(),
                    lease.fencingToken());
            checkpoint = next;
        }
    }

    private static void validatePage(
            PageResponse<CatalogItem> page,
            String requestCursor,
            Checkpoint checkpoint,
            Set<String> cursorsSeen,
            int pageSize) {
        if (page == null || page.items() == null) {
            throw new IllegalStateException("Invalid page payload");
        }
        if (page.hasMore() == null
                || page.items().size() > pageSize) {
            throw new IllegalStateException(
                    "Invalid page fields or page size");
        }
        Set<String> itemIds = new HashSet<>();
        for (CatalogItem item : page.items()) {
            if (item.id() == null || item.id().isBlank()
                    || !itemIds.add(item.id())) {
                throw new IllegalStateException(
                        "Missing or duplicate item id within page");
            }
        }
        if (page.hasMore()) {
            if (page.nextCursor() == null
                    || page.nextCursor().isBlank()) {
                throw new IllegalStateException(
                        "hasMore=true but nextCursor is missing");
            }
            if (page.nextCursor().equals(requestCursor)
                    || !cursorsSeen.add(page.nextCursor())) {
                throw new IllegalStateException(
                        "Provider returned a repeated cursor");
            }
        } else if (page.nextCursor() != null) {
            throw new IllegalStateException(
                    "Terminal page must not return nextCursor");
        }

        String previousSnapshot = checkpoint.snapshotId();
        if (previousSnapshot != null
                && page.snapshotId() != null
                && !previousSnapshot.equals(page.snapshotId())) {
            throw new IllegalStateException(
                    "Provider snapshot changed during pagination");
        }
    }
}
~~~

**JobPageLimitReached** là exception ứng dụng cần định nghĩa; khi đạt maxPages mà chưa complete, job nên chuyển sang PAUSED/CONTINUE_REQUIRED chứ không đánh dấu complete. Trong production, PageCollector cần phân biệt **JobDeferredException**, deadline, lease loss, cursor expiry, contract error và permanent HTTP failure để persist đúng job state. CursorsSeenThisRun chỉ phát hiện vòng lặp trong một invocation; maxPages và persisted cursor history/hash là guard bổ sung qua các lần resume.

### 9.3. Vì sao page fetch tuần tự?

Cursor của page N+1 chỉ được biết sau khi nhận page N. Fetch song song các cursor không tồn tại trước đó là không thể; tạo cursor giả là sai contract. Với cursor pagination, **tuần tự là lựa chọn mặc định**. Nếu provider cung cấp page-number pagination và stable snapshot cho phép concurrency, có thể fetch bounded parallel pages nhưng checkpoint cần một **contiguous committed watermark**: không đánh dấu page 8 complete nếu page 7 chưa commit.

### 9.4. Snapshot consistency

Nếu response page đầu trả snapshotId S1, các pages sau nên thuộc S1. Nếu provider trả S2 giữa chừng, dữ liệu có thể trộn hai snapshots và thiếu/duplicate records. Dừng job và chọn policy: restart snapshot mới + idempotent full rescan, hoặc provider cung cấp cursor/snapshot recovery. Đừng cập nhật snapshotId tùy tiện rồi tiếp tục.

### 9.5. Empty page vẫn có thể tiến cursor

Một page có items=[] và hasMore=true nhưng nextCursor mới có thể hợp lệ nếu provider lọc records hoặc phân đoạn nội bộ. Collector cần tiến cursor nếu contract cho phép, nhưng có maxPages/repeated cursor guards để tránh lặp vô hạn. Nếu provider contract yêu cầu page không rỗng khi hasMore=true, validate theo contract đó.

## 10. Idempotent sink và crash consistency

### 10.1. Upsert theo stable key

Một bảng target ví dụ:

~~~sql
CREATE TABLE catalog_item (
    tenant_id       VARCHAR(100) NOT NULL,
    provider_item_id VARCHAR(200) NOT NULL,
    item_name       VARCHAR(500) NOT NULL,
    source_version  BIGINT,
    synced_at       TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, provider_item_id)
);
~~~

Sink dùng unique key (tenant_id, provider_item_id). Một page bị replay thì upsert cập nhật cùng row thay vì insert duplicate. Nếu provider có sourceVersion/updatedAt, chỉ cập nhật khi version mới hơn để page replay cũ không ghi đè dữ liệu mới.

### 10.2. Ghi page trong transaction

~~~text
BEGIN
  validate each item id
  UPSERT item-001
  UPSERT item-002
  ...
COMMIT
~~~

Nếu một item invalid, quyết định **atomic page fail** hay quarantine record theo contract. Nếu commit từng item rồi checkpoint page một lần, crash có thể replay một phần; sink upsert phải idempotent cho từng item. Nếu cần page-level atomicity, ghi toàn bộ page trong một transaction.

### 10.3. Failure windows

| Điểm crash | Sink state | Checkpoint state | Resume behavior |
| --- | --- | --- | --- |
| Trước HTTP response | Chưa đổi | Cursor hiện tại | Fetch lại trang. |
| Sau fetch, trước sink commit | Chưa đổi | Cursor hiện tại | Fetch lại trang. |
| Trong sink transaction trước commit | Rollback | Cursor hiện tại | Fetch lại trang. |
| Sau sink commit, trước checkpoint | Page đã lưu | Cursor hiện tại | Fetch lại trang, upsert dedupe. |
| Sau checkpoint commit | Page đã lưu | Next cursor | Fetch trang kế tiếp. |
| Sau terminal page commit/checkpoint | Page cuối đã lưu | complete=true | Không fetch lại. |

### 10.4. Atomic sink + checkpoint khi cùng database

Nếu sink và checkpoint cùng database, cách mạnh hơn:

~~~text
BEGIN TRANSACTION
  UPSERT all items from page
  UPDATE pagination_checkpoint
    SET next_cursor=?, pages_committed=?, version=version+1
    WHERE job_key=? AND version=? AND lease_token=?
COMMIT
~~~

Nếu update checkpoint ảnh hưởng 0 rows do version/lease mismatch, rollback toàn transaction để stale worker không ghi data. Điều kiện là upsert và checkpoint cùng transactional resource. Không thể tạo transaction ACID chung giữa provider HTTP và database chỉ bằng một transaction Spring mặc định.

### 10.5. At-least-once và exactly-once

- **At-least-once page processing:** Có thể fetch/ghi lại trang sau crash.
- **Idempotent sink:** Replay không làm nhân bản business state.
- **Exactly-once effect:** Chỉ có thể tuyên bố ở một boundary được chứng minh, ví dụ unique key + transactional upsert/checkpoint trong cùng DB; không suy rộng sang provider HTTP, event bus và downstream side effects.

### 10.6. Nếu item tạo ra side effect khác

Nếu đồng bộ item còn phát event/email/payment downstream, idempotent DB upsert chưa đủ. Dùng **transactional outbox** và consumer deduplication với stable event ID; không gửi event trực tiếp giữa transaction rồi checkpoint, vì crash có thể phát event trùng hoặc mất event.

### 10.7. Xử lý duplicate item giữa các pages

Provider có thể trả cùng item ở hai pages do dữ liệu thay đổi hoặc cursor semantics. Sink unique key ngăn duplicate rows, nhưng cần policy cho source version/updatedAt và tombstones/deletions. Nếu mục tiêu là snapshot hoàn chỉnh, cân nhắc staging table theo snapshot ID rồi promote atomically sau khi mọi pages complete; record không còn trong snapshot cũ sẽ được xử lý theo quy tắc rõ.

### 10.8. Deletion và full sync

Không xóa các records không xuất hiện trong một page. Với full snapshot sync, chỉ sau khi job complete mới đánh dấu items thuộc snapshot cũ nhưng không có trong snapshot mới là inactive/deleted, hoặc dùng provider tombstone feed. Nếu job dừng giữa chừng vì quota, dữ liệu cũ phải vẫn hợp lệ; không xóa dựa trên một lần scan chưa hoàn tất.
## 11. Kiểm thử tích hợp: nhiều pages, 429 và resume

### 11.1. Dependencies test

Ví dụ dùng Spring Test, JUnit Jupiter và OkHttp MockWebServer:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework</groupId>
    <artifactId>spring-web</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework</groupId>
    <artifactId>spring-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>com.squareup.okhttp3</groupId>
    <artifactId>mockwebserver</artifactId>
    <version>4.12.0</version>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
~~~

Quản lý Spring/JUnit versions bằng dependency BOM phù hợp với dự án. Jackson Databind cần có trên classpath để chạy RestClientPageSource trong ví dụ.

### 11.2. Fake checkpoint store và sink

~~~java
import java.util.HashMap;
import java.util.Map;

final class MemoryCheckpointStore implements CheckpointStore {
    private final Map<String, Checkpoint> rows = new HashMap<>();
    private boolean failNextSave;
    private final long acceptedFencingToken;

    MemoryCheckpointStore(long acceptedFencingToken) {
        this.acceptedFencingToken = acceptedFencingToken;
    }

    @Override
    public Checkpoint loadOrCreate(
            String jobKey, String queryFingerprint) {
        Checkpoint current = rows.computeIfAbsent(
                jobKey,
                key -> Checkpoint.initial(key, queryFingerprint));
        if (!current.queryFingerprint().equals(queryFingerprint)) {
            throw new IllegalStateException("query fingerprint mismatch");
        }
        return current;
    }

    @Override
    public void saveAfterSinkCommit(
            Checkpoint next,
            long expectedVersion,
            long fencingToken) {
        Checkpoint current = rows.get(next.jobKey());
        if (fencingToken != acceptedFencingToken) {
            throw new IllegalStateException("stale job lease");
        }
        if (current.version() != expectedVersion) {
            throw new IllegalStateException("checkpoint version conflict");
        }
        if (failNextSave) {
            failNextSave = false;
            throw new CheckpointStoreUnavailable();
        }
        rows.put(next.jobKey(), next);
    }

    void failOneSave() {
        failNextSave = true;
    }

    Checkpoint current(String jobKey) {
        return rows.get(jobKey);
    }
}

final class MemoryCatalogSink
        implements IdempotentSink<CatalogItem> {
    private final Map<String, CatalogItem> rows = new HashMap<>();

    @Override
    public void upsertPage(
            String jobKey, java.util.List<CatalogItem> items) {
        for (CatalogItem item : items) {
            if (item.id() == null || item.id().isBlank()) {
                throw new IllegalArgumentException("item id required");
            }
            rows.put(item.id(), item);
        }
    }

    int size() {
        return rows.size();
    }
}
~~~

Fake sink upsert theo item ID, vì vậy replay cùng page không tăng số rows. Production sink cần khóa theo tenant/provider/item ID, transaction và source-version policy.

### 11.3. Fake quota gate và job lease

~~~java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

final class TestQuotaGate implements QuotaGate {
    int permits;
    final List<QuotaSnapshot> observed = new ArrayList<>();
    Duration deferred = Duration.ZERO;

    @Override
    public void acquire(Deadline deadline) {
        deadline.requireRemaining();
        permits++;
    }

    @Override
    public void observe(QuotaSnapshot snapshot) {
        if (snapshot != null) observed.add(snapshot);
    }

    @Override
    public void deferFor(Duration delay) {
        deferred = delay;
    }
}

final class TestJobLease implements JobLease {
    private final long token;
    private boolean owned = true;

    TestJobLease(long token) {
        this.token = token;
    }

    @Override
    public void assertOwned() {
        if (!owned) throw new IllegalStateException("lease lost");
    }

    @Override
    public long fencingToken() {
        assertOwned();
        return token;
    }

    @Override
    public void close() {
        owned = false;
    }
}
~~~

Test gate chỉ đếm permits và ghi snapshot; nó không đại diện distributed limiter. Production QuotaGate cần atomic shared state và bounded wait.

### 11.4. Test 3 pages, 429 rồi retry thành công

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Clock;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.RestClient;

class CatalogCollectorIntegrationTest {
    @Test
    void followsCursorsAndRetries429WithinQuotaPolicy()
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.start();
            server.enqueue(page(
                    "[{\"id\":\"a\",\"name\":\"A\"}]",
                    "cursor-2", true));
            server.enqueue(new MockResponse()
                    .setResponseCode(429)
                    .setHeader(HttpHeaders.RETRY_AFTER, "0")
                    .setHeader("RateLimit-Limit", "60")
                    .setHeader("RateLimit-Remaining", "0")
                    .setHeader("RateLimit-Reset", "1"));
            server.enqueue(page(
                    "[{\"id\":\"b\",\"name\":\"B\"}]",
                    "cursor-3", true));
            server.enqueue(page(
                    "[{\"id\":\"c\",\"name\":\"C\"}]",
                    null, false));

            RestClient client = RestClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();
            PageSource<CatalogItem> source =
                    new RestClientPageSource(
                            client, new ObjectMapper());

            MemoryCatalogSink sink = new MemoryCatalogSink();
            MemoryCheckpointStore store =
                    new MemoryCheckpointStore(17);
            TestQuotaGate quota = new TestQuotaGate();
            RetryExecutor retries = new RetryExecutor(
                    3,
                    Duration.ZERO,
                    Duration.ZERO,
                    Duration.ofSeconds(1),
                    Clock.systemUTC(),
                    () -> 0.0);

            PageCollector collector = new PageCollector(
                    source, sink, store, quota, retries);
            JobSpec spec = new JobSpec(
                    "catalog-sync:test",
                    "sha256-query-fingerprint",
                    2,
                    10,
                    Duration.ofSeconds(10));

            collector.collect(spec, new TestJobLease(17));

            Checkpoint done = store.current(spec.jobKey());
            assertTrue(done.complete());
            assertEquals(3, done.pagesCommitted());
            assertEquals(3, sink.size());
            assertEquals(4, server.getRequestCount());
            assertEquals(4, quota.permits);

            RecordedRequest first =
                    server.takeRequest(2, TimeUnit.SECONDS);
            RecordedRequest second =
                    server.takeRequest(2, TimeUnit.SECONDS);
            RecordedRequest third =
                    server.takeRequest(2, TimeUnit.SECONDS);
            RecordedRequest fourth =
                    server.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(first);
            assertNotNull(second);
            assertNotNull(third);
            assertNotNull(fourth);
            assertEquals("/v1/items?limit=2", first.getPath());
            assertTrue(second.getPath().contains("cursor=cursor-2"));
            assertTrue(third.getPath().contains("cursor=cursor-2"));
            assertTrue(fourth.getPath().contains("cursor=cursor-3"));
        }
    }

    private static MockResponse page(
            String items, String nextCursor, boolean hasMore) {
        String cursorJson = nextCursor == null
                ? "null"
                : "\"" + nextCursor + "\"";
        String json = "{\"items\":" + items
                + ",\"nextCursor\":" + cursorJson
                + ",\"hasMore\":" + hasMore
                + ",\"snapshotId\":\"snapshot-1\"}";
        return new MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "application/json")
                .setHeader("RateLimit-Limit", "60")
                .setHeader("RateLimit-Remaining", "50")
                .setHeader("RateLimit-Reset", "30")
                .setBody(json);
    }
}
~~~

Test assert 4 **HTTP attempts** nhưng chỉ 3 pages committed: page 2 có một lần 429 và một lần retry 200. Mỗi attempt tiêu một quota permit. Test dùng Retry-After=0 để không phải đợi; production phải tôn trọng delay thực do provider gửi. Fixture chỉ kiểm tra cursor chain và sink result, chưa mô phỏng nhiều instances hoặc distributed quota.

### 11.5. Test crash sau sink commit nhưng trước checkpoint

Đặt method test sau trong cùng class test đã khai báo helper page() ở mục 11.4, hoặc sao chép helper vào class test riêng.

~~~java
@Test
void replayAfterCheckpointFailureDoesNotDuplicateItems()
        throws Exception {
    try (MockWebServer server = new MockWebServer()) {
        server.start();
        server.enqueue(page(
                "[{\"id\":\"a\",\"name\":\"A\"}]",
                "cursor-2", true));
        server.enqueue(page(
                "[{\"id\":\"a\",\"name\":\"A\"}]",
                "cursor-2", true));
        server.enqueue(page(
                "[{\"id\":\"b\",\"name\":\"B\"}]",
                null, false));

        RestClient client = RestClient.builder()
                .baseUrl(server.url("/").toString())
                .build();
        PageSource<CatalogItem> source =
                new RestClientPageSource(client, new ObjectMapper());
        MemoryCatalogSink sink = new MemoryCatalogSink();
        MemoryCheckpointStore store =
                new MemoryCheckpointStore(17);
        store.failOneSave();
        TestQuotaGate quota = new TestQuotaGate();
        RetryExecutor retries = new RetryExecutor(
                1, Duration.ZERO, Duration.ZERO,
                Duration.ofSeconds(1), Clock.systemUTC(),
                () -> 0.0);
        PageCollector collector = new PageCollector(
                source, sink, store, quota, retries);
        JobSpec spec = new JobSpec(
                "catalog-sync:crash-test",
                "query-fingerprint",
                2, 10, Duration.ofSeconds(10));

        assertThrows(
                CheckpointStoreUnavailable.class,
                () -> collector.collect(
                        spec, new TestJobLease(17)));
        assertEquals(1, sink.size());
        assertEquals(0L,
                store.current(spec.jobKey()).pagesCommitted());

        // A new invocation resumes from the unchanged checkpoint.
        collector.collect(spec, new TestJobLease(17));
        assertTrue(store.current(spec.jobKey()).complete());
        assertEquals(2, store.current(spec.jobKey()).pagesCommitted());
        assertEquals(2, sink.size());
        assertEquals(3, server.getRequestCount());
    }
}
~~~

**CheckpointStoreUnavailable** là exception giả định cần định nghĩa. Lần đầu page a đã được upsert nhưng checkpoint chưa tiến. Lần resume, provider trả lại page a; sink upsert giữ một row, sau đó page b và checkpoint hoàn tất. Test chứng minh **at-least-once fetch + idempotent sink** trong failure window này.

### 11.6. Parser test với fixed clock

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class RetryAfterParserTest {
    private final Clock clock = Clock.fixed(
            Instant.parse("2026-12-11T10:00:00Z"),
            ZoneOffset.UTC);

    @Test
    void parsesDeltaSeconds() {
        assertEquals(
                Duration.ofSeconds(12),
                RetryAfterParser.parse("12", clock).orElseThrow());
    }

    @Test
    void parsesHttpDate() {
        assertEquals(
                Duration.ofSeconds(30),
                RetryAfterParser.parse(
                        "Fri, 11 Dec 2026 10:00:30 GMT",
                        clock).orElseThrow());
    }

    @Test
    void rejectsMalformedAndNegativeValues() {
        assertTrue(RetryAfterParser.parse("soon", clock).isEmpty());
        assertTrue(RetryAfterParser.parse("-1", clock).isEmpty());
    }
}
~~~

Fixed clock khiến tests không phụ thuộc giờ máy. Bổ sung test HTTP-date trong quá khứ, whitespace, header missing và delay rất lớn được defer chứ không overflow.

### 11.7. Exceptions cần có trong lab

~~~java
import java.time.Duration;

public final class JobDeferredException extends RuntimeException {
    private final Integer httpStatus;
    private final Duration retryAfter;

    public JobDeferredException(
            Integer httpStatus, Duration retryAfter) {
        super("Job deferred; HTTP status=" + httpStatus);
        this.httpStatus = httpStatus;
        this.retryAfter = retryAfter;
    }

    public Integer httpStatus() { return httpStatus; }
    public Duration retryAfter() { return retryAfter; }
}

public final class JobInterruptedException extends RuntimeException {
    public JobInterruptedException(Throwable cause) {
        super("Job interrupted while waiting for quota", cause);
    }
}

public final class JobPageLimitReached extends RuntimeException {
    public JobPageLimitReached(long pages) {
        super("Maximum pages reached: " + pages);
    }
}

public final class CheckpointStoreUnavailable
        extends RuntimeException {
}
~~~

Trong production, JobDeferredException nên được scheduler bắt để lưu **PAUSED + nextRunAt**, không đánh dấu FAILED/COMPLETE. JobInterruptedException phải giữ interrupt flag. Page limit đạt mà chưa hết dữ liệu cũng là PAUSED/CONTINUE_REQUIRED; không bỏ qua phần còn lại.

### 11.8. Test matrix tối thiểu

| Test | Setup | Expected result |
| --- | --- | --- |
| 1. First page | cursor null, 200, hasMore=true | Fetch page 1 và checkpoint nextCursor. |
| 2. Multiple pages | cursor c1 -> c2 -> terminal | Items đủ, pagesCommitted đúng. |
| 3. 429 delta seconds | Retry-After: 12 | Không retry trước 12 giây. |
| 4. 429 HTTP-date | Retry-After date | Tính delay bằng fixed clock. |
| 5. 429 missing header | no Retry-After | Bounded fallback backoff, không retry ngay. |
| 6. 429 huge delay | delay > inline wait | Persist PAUSED/nextRunAt, release worker. |
| 7. 503 transient | 503 rồi 200 | Retry GET trong maxAttempts. |
| 8. 401/403 | auth failure | Không retry vô hạn; alert credential/scope. |
| 9. 400 cursor invalid | provider rejects cursor | RESTART_REQUIRED/manual recovery. |
| 10. 410 cursor expired | expired snapshot | Không tự nhảy cursor. |
| 11. Repeated cursor | nextCursor bằng cursor hiện tại | Contract failure, stop. |
| 12. Cursor cycle | c1 -> c2 -> c1 | Detect within run or stop by maxPages. |
| 13. hasMore true, no cursor | malformed response | Contract failure, no checkpoint advance. |
| 14. Empty page, new cursor | items empty, hasMore true | Continue if contract permits. |
| 15. Snapshot changes | snap-1 then snap-2 | Stop and require restart/reconcile. |
| 16. Crash before sink | no page commit | Resume re-fetches current cursor. |
| 17. Crash after sink before checkpoint | data durable, cursor old | Replay safely through upsert. |
| 18. Crash after checkpoint | next cursor durable | Resume at next page. |
| 19. Query fingerprint mismatch | changed filter/tenant | Refuse resume. |
| 20. Two job owners | same job key | Lease/fencing rejects stale worker. |
| 21. Sink item duplicate | same item in two pages | Unique key/upsert, no duplicate row. |
| 22. Sink transaction fails | rollback page | Checkpoint stays current. |
| 23. Checkpoint version conflict | stale version | Stale worker cannot advance. |
| 24. Quota shared by replicas | concurrent requests same key | Aggregate starts stay within policy. |
| 25. Caller/job cancellation | interrupted while waiting | No new page; checkpoint remains safe. |
| 26. Response too large | body exceeds cap | Fail safely; no OOM/checkpoint advance. |
| 27. Slow response body | read deadline | Retry/defer only if policy says safe. |
| 28. RateLimitRemaining=0 on 200 | quota exhausted after this call | Gate pauses subsequent requests. |

### 11.9. Không để retry test làm chậm suite

Unit test dùng fixed Clock và deterministic jitter. Integration test dùng Retry-After: 0 cho đường success sau 429; test delay 12 giây nên kiểm tra **decision/deferred state** thay vì thật sự sleep 12 giây. Không dùng Thread.sleep trong tests để chứng minh exact ordering; dùng latch, fake scheduler/clock hoặc bounded await.

### 11.10. Test nhiều instances

Fake QuotaGate trong memory không kiểm tra distributed atomicity. Với Redis/database limiter, cần integration test chạy ít nhất hai workers song song cùng quota key:

- Tổng HTTP starts không vượt allocation/window.
- Acquire atomic khi hai workers đến cùng thời điểm.
- Lease expiry và process crash không giữ tokens/job lock mãi.
- Retry-After từ một worker chặn các workers cùng quota scope.
- Quota key của tenant/API key khác không bị ảnh hưởng.

Nếu chưa có distributed limiter, ghi rõ giới hạn deployment: chỉ một active collector cho mỗi credential hoặc partition quota do provider xác nhận.


## 12. Điều phối job, resume và concurrency

### 12.1. Job state machine

~~~mermaid
stateDiagram-v2
    [*] --> READY
    READY --> RUNNING: acquire lease
    RUNNING --> RUNNING: page committed
    RUNNING --> PAUSED: Retry-After / quota wait
    RUNNING --> PAUSED: run budget or page limit
    PAUSED --> READY: nextRunAt reached
    RUNNING --> COMPLETE: terminal page committed
    RUNNING --> FAILED: permanent contract/auth error
    RUNNING --> RESTART_REQUIRED: cursor/snapshot expired
    RUNNING --> CANCELLED: operator request
    PAUSED --> CANCELLED: operator request
    FAILED --> READY: explicit retry/recovery
    RESTART_REQUIRED --> READY: new snapshot/run approved
~~~

Không dùng một boolean running/finished để biểu diễn mọi trạng thái. PAUSED do quota có thể tự resume; FAILED do invalid credentials cần operator fix; RESTART_REQUIRED do cursor expired có thể cần full scan mới; CANCELLED là quyết định riêng.

### 12.2. Lease và fencing token

Một job lease record có thể chứa:

~~~text
job_key
lease_owner
lease_until
fencing_token
heartbeat_at
~~~

Acquire lease phải atomic: chỉ một owner thắng; mỗi lần takeover tăng fencing_token. Worker phải kiểm tra token ở **mỗi lần commit checkpoint**. Nếu lease cũ hết hạn trong khi HTTP request vẫn chạy, stale worker không được cập nhật checkpoint sau khi worker mới đã bắt đầu.

### 12.3. Checkpoint optimistic locking

SQL concept:

~~~sql
UPDATE pagination_checkpoint
SET next_cursor = :nextCursor,
    pages_committed = :pagesCommitted,
    snapshot_id = :snapshotId,
    complete = :complete,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE job_key = :jobKey
  AND version = :expectedVersion
  AND fencing_token = :fencingToken;
~~~

Nếu affected rows = 0, checkpoint conflict/lease lost. Không retry update mù quáng với version mới; reload state, xác minh owner và xác định page sink đã commit chưa. Nếu sink và checkpoint cùng DB transaction, rollback sink page khi checkpoint CAS fail; nếu khác resource, sink upsert idempotent để replay.

### 12.4. Scheduler và nextRunAt

Khi quota yêu cầu chờ lâu:

1. Persist job state PAUSED.
2. Persist nextRunAt theo Retry-After + positive jitter policy.
3. Giữ cursor hiện tại, không tiến checkpoint.
4. Release worker thread và job lease theo policy.
5. Scheduler chọn job tới hạn, reacquire lease.
6. Kiểm tra query fingerprint, snapshot và cursor còn hợp lệ.
7. Tạo deadline mới và tiếp tục.

Không giữ một thread Java ngủ 30 phút cho hàng nghìn jobs. Nếu cần sleep ngắn (ví dụ vài trăm ms) có thể inline; chờ dài nên durable scheduling.

### 12.5. Parallelism

Với opaque cursor chain, chỉ page tiếp theo mới biết sau page hiện tại nên fetch **sequentially**. Có thể xử lý item transforms song song trong page nếu:

- Có bounded executor/concurrency.
- Sink đảm bảo idempotency và commit hoàn tất trước checkpoint.
- Không làm mất page ordering requirement.
- Overall deadline/cancellation được truyền tới tasks.

Với page-number API có stable snapshot, có thể fetch bounded parallel pages nhưng checkpoint chỉ tiến tới **contiguous completed page**. Ví dụ page 8 hoàn tất trước page 7 thì không được checkpoint nextPage=9 nếu page 7 chưa commit.

### 12.6. Page size là trade-off

| Page size | Ưu điểm | Chi phí/rủi ro |
| --- | --- | --- |
| Nhỏ | Response nhẹ, replay ít dữ liệu, memory thấp. | Nhiều HTTP requests, quota dùng nhanh. |
| Lớn | Ít requests hơn, quota hiệu quả hơn. | Body lớn, decode/GC cao, replay tốn hơn, timeout. |

Chọn page size theo response bytes, API max limit, quota và khả năng sink. Không tăng page size để né quota nếu provider tính cost theo records hoặc payload size. Ghi page size vào query fingerprint/checkpoint.

### 12.7. Bounded memory

Không tích lũy toàn bộ catalog trong một List rồi mới persist:

~~~java
List<CatalogItem> allItems = new ArrayList<>();
while (hasMore) {
    allItems.addAll(fetchNextPage());
}
repository.saveAll(allItems);
~~~

Một catalog hàng triệu records có thể làm heap tăng tuyến tính, GC pause và mất toàn bộ progress khi crash. Ghi từng page vào sink và chỉ giữ **một page + metadata** trong memory. Nếu downstream cần aggregate, dùng database query/materialized view hoặc streaming aggregation bounded.

### 12.8. Response size và parser limits

Giới hạn:

- Max page size theo provider.
- Max response body bytes sau khi giải nén.
- Max JSON nesting/field lengths nếu parser hỗ trợ.
- Max items trong một page.
- Max pages/run duration.
- Max retry attempts và max inline wait.

HTTP Content-Length có thể thiếu hoặc không phản ánh body sau decompression; kiểm soát bytes thực tế. Nếu vượt limit, không checkpoint page đó và không ghi partial data trừ khi sink có explicit partial/quarantine contract.

## 13. Observability và runbook cho pagination job

### 13.1. Metrics theo logical job và HTTP attempt

Các metric gợi ý:

| Metric | Ý nghĩa |
| --- | --- |
| catalog_job_started_total | Số lượt job run được bắt đầu. |
| catalog_job_completed_total | Số job hoàn tất terminal snapshot. |
| catalog_job_paused_total{reason} | Job pause do quota/deadline/page limit. |
| catalog_job_failed_total{reason} | Lỗi permanent hoặc contract. |
| catalog_pages_committed_total | Pages đã sink + checkpoint commit. |
| catalog_items_upserted_total | Items xử lý; không nhất thiết unique trong lần replay. |
| catalog_http_attempts_total{status} | Mọi HTTP attempts, kể cả retry. |
| catalog_http_429_total | Số response rate limited. |
| catalog_retry_total{reason} | Retry attempts theo 429/503/transport. |
| catalog_retry_delay_seconds | Delay trước retry hoặc resume. |
| catalog_quota_remaining | Snapshot remaining quota mới nhất. |
| catalog_page_fetch_duration_seconds | Thời gian fetch page. |
| catalog_sink_commit_duration_seconds | Thời gian ghi page. |
| catalog_checkpoint_commit_duration_seconds | Thời gian lưu checkpoint. |
| catalog_job_last_success_timestamp | Lần complete gần nhất. |
| catalog_job_lag_seconds | Độ trễ dữ liệu theo source watermark nếu có. |
| catalog_checkpoint_conflict_total | Fencing/version conflict. |
| catalog_cursor_expired_total | Cursor/snapshot hết hạn. |

Tên metric là design suggestions, không phải Micrometer defaults. Labels chỉ nên có **provider, operation, status family, pause reason và client version**. Không dùng jobKey chứa tenant ID, raw cursor, item ID, access token hoặc full URL làm labels vì cardinality và bảo mật.

### 13.2. Structured logs

~~~json
{
  "event": "catalog_page_committed",
  "job": "catalog-sync",
  "tenantRef": "tenant-hash-42",
  "pageNumber": 8,
  "cursorFingerprint": "sha256:ab12...",
  "snapshotId": "snapshot-1",
  "items": 100,
  "httpAttempts": 2,
  "lastHttpStatus": 200,
  "quotaRemaining": 47,
  "checkpointVersion": 8,
  "elapsedMs": 230
}
~~~

Không log raw cursor, token, request/response body hoặc PII. Page number và cursor fingerprint giúp correlation mà không lộ opaque cursor. Log nên phân biệt page fetched, sink committed và checkpoint committed; một event tên page_committed chỉ được phát sau khi **cả sink và checkpoint** đã commit.

### 13.3. Progress phải phản ánh durable state

~~~text
job: catalog-sync:tenant-42
state: RUNNING
snapshot: snapshot-1
pages committed: 8
items upserted: 800
next cursor fingerprint: sha256:ab12...
quota remaining: 47
last page duration: 230 ms
last checkpoint version: 8
~~~

Không tăng pagesCommitted ngay sau HTTP 200; chỉ tăng sau sink + checkpoint. Nếu sink commit thành công nhưng checkpoint fail, UI có thể hiển thị last durable checkpoint cũ và trạng thái RECOVERY_REQUIRED/REPLAY_PENDING.

### 13.4. Alert gợi ý

- Nhiều 429 liên tục trong cùng quota scope.
- RateLimitRemaining về 0 thường xuyên.
- Job không có progress trong quá thời gian SLO.
- PAUSED/DEFERRED vượt ngưỡng tuổi.
- Cursor expired hoặc snapshot changed.
- Checkpoint version conflicts hoặc lease takeover bất thường.
- HTTP attempts/pages committed tăng cao bất thường (retry amplification).
- Sink commit hoặc checkpoint latency tăng.
- Job lag vượt freshness objective.
- Error body/schema contract failure tăng.

Alert threshold phải dựa trên quota/provider contract và freshness SLO; một 429 đơn lẻ không nhất thiết là incident nếu hệ thống đã defer đúng policy.

### 13.5. Runbook: nhận 429

1. Xác định quota scope: API key, tenant, endpoint hay organization.
2. Đọc Retry-After và RateLimit headers đã sanitize.
3. Kiểm tra tổng HTTP attempts từ **tất cả instances** dùng cùng quota.
4. Kiểm tra retries có đi qua QuotaGate hay không.
5. Persist nextRunAt nếu wait vượt maxInlineWait; release worker.
6. Kiểm tra nhiều jobs có cùng key cùng bắn request không.
7. Sau khi resume, xác minh cursor/checkpoint không bị tiến khi page chưa commit.

Không tăng maxAttempts hoặc tạo thêm instances để xử lý 429.

### 13.6. Runbook: job bị treo không có page progress

Kiểm tra:

- Pool acquire queue và connection availability.
- DNS/TLS/connect/read timeout stage.
- Worker lease heartbeat/expiry.
- QuotaGate đang chặn vì not-before time nào.
- Retry executor có sleep inline quá lâu không.
- Sink transaction có lock/contention không.
- Checkpoint version conflict có khiến stale worker loop không.
- Có page body quá lớn hoặc parser/sink CPU-bound không.

Nếu job đang PAUSED hợp lệ do Retry-After, progress pagesCommitted đứng yên là đúng; UI cần hiện nextRunAt/reason.

### 13.7. Runbook: resume báo cursor expired

1. Giữ nguyên checkpoint cũ để audit.
2. Lưu provider status/request ID và snapshot metadata.
3. Đánh dấu RESTART_REQUIRED.
4. Xác định provider hỗ trợ snapshot restart, delta feed hoặc full rescan.
5. Tạo run/snapshot ID mới và query fingerprint mới khi cần.
6. Full rescan phải dedupe/upsert theo stable item ID.
7. Chỉ reconcile/delete stale items sau khi snapshot mới hoàn tất.

Không reset nextCursor thành null ngay trong row hiện tại rồi chạy lại mà không lưu run history; điều đó làm mất khả năng giải thích vì sao records bị lặp hoặc thiếu.

### 13.8. Runbook: duplicate/missing records sau crash

Đối chiếu:

- Last sink commit ID/page hash.
- Checkpoint version/cursor fingerprint trước và sau crash.
- Upsert key và source version policy.
- Có checkpoint advance trước sink commit không.
- Có hai job owners cùng chạy không.
- Có provider snapshot mutation hoặc cursor expiry không.

Nếu checkpoint tiến nhưng page data không tồn tại, có thể đã vi phạm commit order. Nếu page replay tạo duplicates, sink chưa idempotent hoặc unique key chưa đúng tenant/provider scope.

### 13.9. Runbook: nhiều instances cùng một API key

Kiểm tra shared limiter key, global token bucket/sliding window, per-instance allocation, retry gate và credential identity. Một instance crash không được giữ quota lease vô thời hạn; một worker takeover không được ghi checkpoint bằng fencing token cũ. Nếu chưa có distributed limiter, giới hạn active worker count theo quota scope.

## 14. Các failure modes và quyết định phục hồi

| Failure | Có retry? | Checkpoint | Job state |
| --- | --- | --- | --- |
| HTTP 429 + Retry-After | Có, sau delay | Giữ cursor hiện tại | PAUSED hoặc retry bounded |
| HTTP 503 transient GET | Có, bounded | Giữ cursor hiện tại | RUNNING/PAUSED |
| DNS/connect reset tạm thời | Theo classifier, bounded | Giữ cursor | RUNNING/PAUSED |
| 401/403 | Không loop; sửa credential | Giữ cursor | FAILED/AUTH_REQUIRED |
| 400 cursor invalid | Không | Giữ checkpoint audit | RESTART_REQUIRED |
| 410 cursor expired | Không blind retry | Giữ checkpoint audit | RESTART_REQUIRED |
| 200 malformed JSON | Không mặc định | Không tiến | FAILED/CONTRACT_ERROR |
| hasMore=true, cursor null | Không | Không tiến | FAILED/CONTRACT_ERROR |
| Cursor lặp | Không | Không tiến | FAILED/CONTRACT_ERROR |
| Snapshot thay đổi | Không tiếp tục snapshot cũ | Giữ checkpoint audit | RESTART_REQUIRED |
| Sink transaction fail | Retry sink theo policy | Không tiến | RUNNING/FAILED |
| Checkpoint store fail sau sink | Resume/replay page | Vẫn cursor cũ | RECOVERY_REQUIRED |
| Lease lost | Không cho stale worker tiếp tục | CAS/fencing ngăn advance | Another owner resumes |
| Max pages reached | Không đánh dấu complete | Giữ nextCursor | PAUSED/CONTINUE_REQUIRED |
| Run deadline hết | Dừng lượt chạy | Giữ nextCursor | PAUSED |
| Operator cancel | Dừng theo cancellation policy | Giữ last durable checkpoint | CANCELLED |
| Response vượt max bytes | Không retry cùng response vô hạn | Không tiến | FAILED/CONTRACT_ERROR |

Retry quyết định theo **HTTP status + failure stage + operation semantics + remaining budget**. Không retry parse errors hoặc invalid cursor chỉ vì exception subclass thuộc RuntimeException.

## 15. Bài tập mở rộng

### 15.1. Bài A — offset pagination bị trượt

Tạo provider giả có 500 records, page size 100. Sau khi client lấy page 1, insert 20 records ở đầu danh sách. Quan sát offset page 2 có thể lặp hoặc bỏ qua items. Sau đó chuyển sang keyset (createdAt, id) hoặc cursor snapshot và so kết quả. Ghi rõ assumptions về ordering/consistency.

### 15.2. Bài B — quota toàn cụm

Chạy hai collector workers với cùng credential. Mỗi worker tự giới hạn 1 request/second; nếu không shared limiter, tổng có thể là 2 requests/second. Thêm distributed gate và test aggregate HTTP starts trong sliding window. Kiểm tra 429 từ worker A làm worker B cũng chờ khi provider quota scope là global.

### 15.3. Bài C — Retry-After quá dài

Provider trả 429 và Retry-After 120 giây; job run budget còn 10 giây. Thay vì Thread.sleep, persist PAUSED + nextRunAt, release lease, và kiểm tra scheduler resume cùng cursor sau thời điểm cho phép. Dùng fixed Clock trong unit test.

### 15.4. Bài D — crash windows

Inject crash/failure ở các điểm:

1. Sau response trước sink.
2. Giữa sink transaction.
3. Sau sink commit trước checkpoint.
4. Sau checkpoint commit.
5. Sau terminal page.

Mỗi lần restart, assert final unique item set chính xác, checkpoint không skip page và số replay được quan sát.

### 15.5. Bài E — cursor expired

Mock provider trả 410 cho checkpoint cursor. Thiết kế state RESTART_REQUIRED, giữ old checkpoint, tạo snapshot/run mới và full rescan qua upsert. Chỉ mark stale/deleted sau khi run mới complete.

### 15.6. Bài F — page size và memory

So page size 20, 100, 500 với payload records có kích thước khác nhau. Đo requests/minute, response bytes, decode time, sink commit, heap/GC và replay cost. Chọn size theo provider max limit, quota và resource budgets.

### 15.7. Bài G — bounded parallel processing

Giữ HTTP cursor fetch tuần tự, nhưng xử lý item transforms trong page với bounded executor. Đảm bảo toàn page processing hoàn tất trước checkpoint. Inject một item lỗi ở giữa để so page atomic transaction với per-item idempotent upsert.

### 15.8. Bài H — idempotent full snapshot promotion

Đồng bộ vào staging table theo snapshotId. Khi mọi pages complete và checkpoint terminal, atomically promote snapshot mới. Nếu job pause do 429, snapshot đang chạy không làm dữ liệu production biến mất. Thử crash ngay trước promote và resume.

## 16. Checklist hoàn thành lab và tiêu chí nghiệm thu

### 16.1. Checklist API và pagination

1. **Đọc đúng pagination contract**: offset, keyset hay opaque cursor.
2. **Dùng stable ordering/snapshot** nếu provider có thể thay đổi dữ liệu trong lúc quét.
3. **Giữ cursor nguyên vẹn**, encode bằng URI builder và không tự sửa token.
4. **Gắn cursor với query fingerprint**, tenant, filter, sort, page size và API version.
5. **Validate hasMore/nextCursor**, phát hiện repeated cursor và đặt maxPages.
6. **Không suy hasMore từ items.size()** nếu provider không cam kết.
7. **Giới hạn page size, response bytes và parser depth**.
8. **Không tích lũy toàn bộ dataset trong heap**.

### 16.2. Checklist quota và retry

9. **Acquire quota permit trước mọi HTTP attempt**, kể cả retries.
10. **Tính quota scope đúng** với API key/tenant/endpoint/organization.
11. **Phân biệt local limiter và distributed limiter** khi có nhiều instances.
12. **Đọc HTTP 429 và Retry-After** dạng delta seconds hoặc HTTP-date.
13. **Parse RateLimit headers theo provider/RFC contract**, không đoán định dạng.
14. **Không retry ngay khi thiếu/parse lỗi Retry-After**; dùng fallback bounded backoff.
15. **Không retry trước Retry-After** hợp lệ; chỉ thêm positive jitter.
16. **Có maxAttempts, maxBackoff, maxInlineWait và overall deadline**.
17. **Khi chờ dài, persist PAUSED/nextRunAt và release worker**.
18. **Chỉ retry transient transport failures đã phân loại**, không retry mọi exception.
19. **Không retry 401/403, cursor invalid, malformed JSON hoặc permanent validation errors**.
20. **Tách HTTP attempts khỏi pages committed** trong metrics.

### 16.3. Checklist checkpoint và data consistency

21. **Persist sink trước checkpoint** hoặc dùng cùng DB transaction.
22. **Dùng upsert/unique key ổn định** để page replay không tạo duplicate.
23. **Ghi nextCursor của trang tiếp theo** sau khi page hiện tại durable.
24. **Lưu snapshotId/query fingerprint và version**.
25. **Dùng optimistic version + fencing token/job lease** chống stale workers.
26. **Nếu checkpoint save fail sau sink commit**, resume phải replay an toàn.
27. **Cursor expired/snapshot changed** phải chuyển RESTART_REQUIRED theo contract.
28. **Không xóa stale items trước khi full snapshot complete**.
29. **Nếu phát events/side effects**, dùng outbox/deduplication riêng.
30. **Không tuyên bố exactly-once end-to-end** nếu chỉ có checkpoint local.

### 16.4. Checklist vận hành

31. **Metrics phân biệt job, page, item và HTTP attempt**.
32. **Logs chỉ lưu cursor fingerprint**, không raw cursor/token/PII.
33. **Progress chỉ tăng sau sink + checkpoint durable commit**.
34. **Có alert 429, stale job, checkpoint conflict, cursor expiry và lag**.
35. **Có runbook cho quota pause, cursor restart và crash replay**.
36. **Có cancellation/shutdown behavior** và bounded job ownership.
37. **Test ít nhất hai workers** nếu production có nhiều instances.
38. **Có canary/quota allocation** trước khi tăng concurrency.
39. **Có audit trail** cho job restarts, new snapshots và operator cancellations.
40. **Có rollback/recovery procedure** không reset checkpoint tùy tiện.

### 16.5. Deliverables mẫu của học viên

Một bài nộp hoàn chỉnh nên có:

~~~text
PageSource + RestClient integration
RetryAfterParser + RetryExecutor
QuotaGate (local test + distributed design)
CheckpointStore + JobLease/fencing
IdempotentSink
PageCollector
JUnit tests:
  - 3 pages + 429 retry
  - Retry-After seconds/date
  - crash after sink before checkpoint
  - query fingerprint mismatch
  - repeated cursor/snapshot change
  - two workers/fencing conflict
README/runbook:
  - quota pause/resume
  - cursor expired recovery
  - data reconciliation
  - metrics and alerts
~~~

### 16.6. Acceptance test cuối cùng

Chạy một fixture có 5 pages, mỗi trang 2 records; page 3 trả 429 một lần với Retry-After 0 trong test. Inject checkpoint failure sau khi sink commit page 4, sau đó restart job. Kết quả mong đợi:

- HTTP attempts nhiều hơn số pages committed do retry/replay.
- Unique item count đúng 10.
- Checkpoint pagesCommitted cuối cùng là 5 và complete=true.
- Không có cursor nào bị bỏ qua.
- Retry attempts đều đi qua quota gate.
- Job không có hai owners hợp lệ cùng lúc.
- Metrics phân biệt retry 429 với replay do checkpoint failure.

Sau đó chạy lại với Retry-After 60 giây và maxInlineWait 3 giây: job phải PAUSED/deferred, không giữ worker ngủ 60 giây và không tiến cursor.

## 17. Câu hỏi tự kiểm tra

1. **Offset pagination** có thể bỏ qua records thế nào khi insert xảy ra ở đầu danh sách?
2. Khi nào keyset pagination cần unique tie-breaker?
3. Vì sao cursor phải được coi là opaque token?
4. Query fingerprint cần bao gồm những thông tin nào?
5. Vì sao cursor của tenant A không được dùng cho tenant B?
6. HTTP 429 khác HTTP 503 ở ý nghĩa quota/transient ra sao?
7. Retry-After có những dạng nào?
8. Vì sao phải dùng wall clock để parse HTTP-date nhưng monotonic clock để đo deadline?
9. RateLimit-Remaining=0 có nghĩa gì đối với request tiếp theo?
10. Tại sao local rate limiter trên 10 instances có thể vượt quota global?
11. Vì sao retry cũng phải acquire quota permit?
12. Nếu Retry-After dài hơn overall deadline, nên làm gì?
13. Vì sao không nên Thread.sleep nhiều phút trong job worker?
14. Page checkpoint nên lưu cursor hiện tại hay cursor kế tiếp?
15. Vì sao sink commit phải đứng trước checkpoint commit?
16. Crash sau sink commit trước checkpoint tạo ra tình huống gì?
17. Upsert theo stable key giúp resume an toàn ra sao?
18. Vì sao không thể tuyên bố exactly-once giữa provider HTTP và DB bằng một local checkpoint?
19. Job lease và fencing token giải quyết race condition nào?
20. Nếu worker cũ mất lease nhưng HTTP request vẫn hoàn tất, nó có được tiến checkpoint không?
21. Vì sao cursor chain thường phải fetch tuần tự?
22. Khi page-number pagination cho phép parallel fetch, checkpoint cần contiguous watermark vì sao?
23. Empty page với nextCursor mới có nhất thiết là lỗi không?
24. Snapshot ID thay đổi giữa pages có thể làm dataset sai thế nào?
25. Khi cursor expired, vì sao cần RESTART_REQUIRED thay vì reset cursor âm thầm?
26. Vì sao không nên xóa records vắng mặt trước khi full scan complete?
27. Quota metrics nên đếm pages hay HTTP attempts?
28. Vì sao không dùng raw cursor/item ID làm metric labels?
29. Khi nào 429 đơn lẻ không cần alert incident?
30. Cần kiểm tra những gì khi job không có progress nhưng chưa báo lỗi?
31. Làm sao test crash sau sink commit mà không dùng Thread.sleep?
32. Test Retry-After 12 giây có cần thật sự đợi 12 giây trong unit suite không?
33. Vì sao retry malformed JSON thường không giúp?
34. Khi nào transport timeout có thể retry GET pagination?
35. Vì sao cùng retry policy không được áp tự động cho POST payment?
36. Page size lớn có thể giảm quota usage nhưng tăng memory/replay cost ra sao?
37. Khi nào staging snapshot + atomic promotion phù hợp hơn upsert trực tiếp?
38. Nếu checkpoint save bị version conflict, vì sao không tự lấy version mới và ghi tiếp?
39. Một event page_committed nên được phát ở thời điểm nào?
40. Những điều kiện nào chứng minh job đã hoàn tất và có thể đánh dấu COMPLETE?

**Kết luận:** Thu thập dữ liệu nhiều trang đáng tin cậy là một workflow phân tán có **quota, state và failure windows**, không chỉ là vòng lặp gọi GET. Collector phải lấy permit trước mỗi HTTP attempt, tôn trọng Retry-After, giới hạn retry/deadline và dừng an toàn khi quota cạn. Mỗi page phải được **ghi bền vững trước khi tiến checkpoint**, sink phải idempotent để chịu replay, checkpoint phải gắn query fingerprint/snapshot/version và job lease phải dùng fencing để ngăn stale workers. Với cursor pagination, fetch tuần tự theo token provider cấp; khi pause hoặc process restart, resume từ nextCursor đã commit. Metrics cần tách logical pages, HTTP attempts và durable progress. Mô hình thực tế là **at-least-once processing + idempotent sink + durable checkpoint/reconciliation**; chỉ tuyên bố exactly-once trong boundary đã được chứng minh bằng transaction/unique constraints.

### Tài liệu tham khảo

- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) — HTTP 429 Too Many Requests.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — Retry-After, status codes, methods và response semantics.
- [RFC 9333 — RateLimit Fields for HTTP](https://www.rfc-editor.org/rfc/rfc9333) — RateLimit-Limit, RateLimit-Remaining và RateLimit-Reset.
- [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288) — link relations cho pagination khi API dùng Link headers.
- [Google AIP-158 — Pagination](https://google.aip.dev/158) — page size, page token và pagination API conventions.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient synchronous API, retrieve và exchange.
- [Spring Framework API — RestClient](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClient.html) — builder, URI, headers, body và response callbacks.
- [Spring Framework API — ClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/client/ClientHttpRequestFactory.html) — synchronous transport abstraction.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — scripted responses, recorded requests và fault tests.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/) — tests, lifecycle và assertions.
- [Micrometer — Reference](https://docs.micrometer.io/micrometer/reference/) — counters, timers, gauges và observations.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/) — span context và correlation.
- [AWS Builders Library — Timeouts, retries and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) — retry budgets, exponential backoff và jitter.
- [Redis — Rate Limiting](https://redis.io/learn/howtos/ratelimiting) — distributed rate limiting patterns.
- [PostgreSQL — INSERT ... ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html) — unique constraints và idempotent upsert pattern.
- [PostgreSQL — Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html) — atomic sink/checkpoint commit trong cùng database.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — redaction, safe logs và data minimization.

