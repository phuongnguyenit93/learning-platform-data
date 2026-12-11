# Tải tuần tự hoặc song song có giới hạn

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, một HTTP client đáng tin cậy phải quản lý URI, method, headers, response, authentication, timeout, retry và connection pool. Khi API trả dữ liệu theo nhiều trang, client còn phải quyết định **gọi trang tiếp theo khi nào, có thể tải song song đến đâu, giữ thứ tự kết quả ra sao và xử lý thế nào khi một trang lỗi**.

Bài thuộc chương **Phân trang và tổng hợp**, tập trung vào **tải tuần tự hoặc song song có giới hạn**. Ta sẽ phân biệt offset pagination với cursor/keyset pagination, xác định khi nào trang có thể tải độc lập, xây dựng bounded concurrency bằng JDK HttpClient và Spring WebClient, dùng RestClient cho luồng cursor tuần tự, tổng hợp dữ liệu với bộ nhớ hữu hạn, và thiết kế retry/cancellation/partial failure theo deadline và API contract.

Các ví dụ sử dụng Java 17+, Jackson, Spring Framework 6.1+, Spring WebFlux/Reactor và JUnit 5. Tên DTO và endpoint là ví dụ; cần điều chỉnh theo response contract thực tế của upstream.

> **Nguyên tắc:** Chỉ tải song song khi API bảo đảm các trang có thể được đọc độc lập trong cùng một snapshot hoặc partition ổn định. Với cursor mà trang sau phụ thuộc `nextCursor` từ trang trước, phải tải tuần tự. Dù chọn cách nào, **giới hạn concurrency, queue, số trang, tổng deadline và memory**; không tạo hàng nghìn futures/requests cùng lúc.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt offset/page-number, cursor và keyset pagination.
2. Giải thích vì sao cursor pagination thường phụ thuộc tuần tự.
3. Nhận biết điều kiện để tải offset pages song song mà không bỏ sót hoặc trùng dữ liệu.
4. Chọn page size, concurrency, pool size và request rate theo giới hạn upstream.
5. Viết vòng lặp tuần tự có dừng đúng khi hết trang, chống cursor lặp và giới hạn số trang.
6. Dùng JDK HttpClient `sendAsync` để tải theo cửa sổ có giới hạn.
7. Dùng Spring RestClient cho cursor pagination tuần tự.
8. Dùng WebClient `concatMap`, `flatMap` và `flatMapSequential` đúng semantics.
9. Giữ thứ tự kết quả khi request hoàn thành không theo thứ tự gửi.
10. Tổng hợp theo batch hoặc sink streaming thay vì giữ mọi records trong heap.
11. Xử lý 429/503, `Retry-After`, timeout, retry budget và cancellation.
12. Phân loại lỗi một trang, lỗi toàn bộ job và kết quả partial.
13. Kiểm thử bounded concurrency, ordering, cursor loops và cancellation.
14. Đo page latency, active requests, pool pending, retry và aggregation lag.

## 2. Phân trang là một hợp đồng dữ liệu

Một API có thể chia danh sách lớn thành nhiều response nhỏ. Ví dụ:

~~~http
GET /v1/orders?page=0&size=100 HTTP/1.1
Host: api.partner.example
Accept: application/json
Authorization: Bearer ACCESS_TOKEN
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id":"A-101","status":"PAID"},
    {"id":"A-102","status":"PENDING"}
  ],
  "page": 0,
  "size": 100,
  "totalElements": 245,
  "totalPages": 3
}
~~~

Client cần biết:

- Trang đầu tiên có index 0 hay 1.
- `size` có phải kích thước tối đa hay luôn bằng số phần tử trả về.
- Có `totalPages`/`totalElements` hay không.
- Thứ tự sort có ổn định không.
- Dataset có thể thay đổi trong lúc đọc không.
- Trang tiếp theo được xác định bằng page number, cursor hay `next` link.
- Empty page có nghĩa hết dữ liệu hay chỉ là một page rỗng hợp lệ.
- API có snapshot token hoặc consistent read không.
- Có rate limit/concurrency limit riêng không.

Không suy ra hết dữ liệu chỉ vì `items.size() < requestedSize` trừ khi contract nói rõ. API có thể trả page ngắn do shard, filter hoặc limit nội bộ mà vẫn còn dữ liệu tiếp theo.

### 2.1. Offset/page-number pagination

Ví dụ:

~~~text
GET /v1/orders?offset=0&limit=100
GET /v1/orders?offset=100&limit=100
GET /v1/orders?offset=200&limit=100
~~~

Hoặc:

~~~text
GET /v1/orders?page=0&size=100
GET /v1/orders?page=1&size=100
GET /v1/orders?page=2&size=100
~~~

Các trang có thể được tính trước khi biết nội dung từng trang, đặc biệt khi trang đầu trả `totalPages`. Điều đó làm offset/page-number **có tiềm năng tải song song**.

Tuy nhiên, offset pagination có thể không ổn định khi dataset thay đổi. Nếu một order mới được chèn vào đầu danh sách sau khi trang 0 đã đọc, các offset sau có thể bị dịch, khiến một record xuất hiện hai lần hoặc bị bỏ qua. Parallel requests càng làm timing khó dự đoán.

### 2.2. Cursor pagination

Ví dụ:

~~~http
GET /v1/orders?limit=100
~~~

Response:

~~~json
{
  "items": [
    {"id":"A-101","status":"PAID"},
    {"id":"A-102","status":"PENDING"}
  ],
  "nextCursor": "opaque-cursor-001"
}
~~~

Client phải dùng cursor nhận được để lấy trang kế tiếp:

~~~http
GET /v1/orders?limit=100&cursor=opaque-cursor-001
~~~

Request trang 3 chỉ hình thành sau khi nhận `nextCursor` của trang 2. Vì vậy, cursor chain thông thường phải **tải tuần tự**:

~~~mermaid
flowchart LR
    A["Request page 1"] --> B["Response + cursor 1"]
    B --> C["Request page 2 bằng cursor 1"]
    C --> D["Response + cursor 2"]
    D --> E["Request page 3 bằng cursor 2"]
    E --> F["..."]
~~~

Cursor thường opaque: không decode, chỉnh sửa, tự tăng hoặc suy ra từ số trang. Nó có thể mã hóa sort key, snapshot ID, shard state hoặc dữ liệu nội bộ.

### 2.3. Keyset/seek pagination

Keyset pagination dùng một giá trị sort ổn định để tìm phần tiếp theo, ví dụ:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE (created_at, id) > (:lastCreatedAt, :lastId)
ORDER BY created_at, id
LIMIT 100;
~~~

Client gửi cặp key cuối cùng của trang trước. Đây thường là luồng phụ thuộc tuần tự, nhưng có thể hỗ trợ **partition/range parallelism** nếu API thiết kế rõ các range độc lập và snapshot nhất quán.

Sort key phải có tính xác định. Nếu chỉ sort theo `created_at` nhưng nhiều records có cùng timestamp, cursor có thể bỏ sót hoặc lặp. Thêm unique tie-breaker như `id` vào ordering.

### 2.4. So sánh các kiểu pagination

| Kiểu | Trang sau được xác định bởi | Có thể tải song song? | Rủi ro chính |
| --- | --- | --- | --- |
| Page number | `page=0,1,2...` | Có điều kiện | Dataset dịch chuyển |
| Offset/limit | `offset += limit` | Có điều kiện | Insert/delete làm lệch offset |
| Cursor | `nextCursor` từ response trước | Thường không | Cursor hết hạn, chain bị đứt |
| Keyset | Sort key cuối trang trước | Thường tuần tự | Sort key không unique/immutable |
| Partition/range | Các range độc lập | Có nếu contract cho phép | Range overlap/gap, snapshot mismatch |
| Server-provided next links | URL/link của response trước | Phụ thuộc contract | Link phụ thuộc trang trước hoặc host không tin cậy |

**Không chọn parallel chỉ vì endpoint có tham số `page`.** Phải xác minh ordering, snapshot semantics, total count, rate limit và behavior khi dữ liệu thay đổi.

## 3. Quyết định tuần tự hay song song

### 3.1. Tải tuần tự khi

- Trang tiếp theo cần cursor/token từ response hiện tại.
- API không bảo đảm snapshot consistency.
- Upstream yêu cầu request order.
- Server rate limit thấp hoặc có giới hạn một export/job tại một thời điểm.
- Việc đọc trang sau có side effect hoặc phụ thuộc state của trang trước.
- Cần dừng ngay khi phát hiện page/schema/business error.
- Giữ thứ tự response và checkpoint đơn giản là ưu tiên.

### 3.2. Tải song song có giới hạn khi

- API hỗ trợ offset/page number hoặc partitions độc lập.
- Tổng số trang/ranges có thể xác định.
- Các trang thuộc cùng một snapshot/version hoặc dataset không thay đổi theo contract.
- Mỗi request độc lập và idempotent.
- Upstream cho phép concurrency/rate phù hợp.
- Client có thể giữ ordering hoặc không yêu cầu ordering.
- Có thể giới hạn số requests đang chạy và số pages chờ xử lý.

### 3.3. Ma trận quyết định

| Điều kiện | Tuần tự | Song song giới hạn |
| --- | --- | --- |
| Cursor phụ thuộc response trước | **Chọn** | Không thể lập lịch trước |
| Offset có snapshot ID ổn định | Có thể | **Phù hợp** |
| Dataset thay đổi, không có snapshot | An toàn hơn nhưng vẫn cần contract | Dễ duplicate/skip |
| Thứ tự đầu ra bắt buộc | Dễ giữ | Dùng ordered merge/buffer bounded |
| API rate limit chặt | **Ưu tiên** | Concurrency thấp theo quota |
| Hàng nghìn trang độc lập | Chậm hơn | Window/batch giới hạn |
| Side effect không idempotent | **Tuần tự có kiểm soát** | Chỉ nếu server contract hỗ trợ |

## 4. Tải tuần tự: đơn giản, dễ kiểm soát

Một cursor loop thường có dạng:

~~~text
cursor = null
repeat:
    page = fetch(cursor)
    process(page.items)
    if page.nextCursor is null:
        stop
    cursor = page.nextCursor
~~~

Ưu điểm:

- Chỉ có một request trang đang chạy tại một thời điểm.
- Không cần reorder results.
- Cursor chain và checkpoint rõ.
- Dễ tôn trọng backpressure từ downstream consumer.
- Giảm áp lực lên API đối tác.

Nhược điểm là tổng thời gian gần bằng tổng latency các trang. Nếu có 100 trang, mỗi trang 200 ms, thời gian tối thiểu xấp xỉ 20 giây chưa tính xử lý/backoff.

### 4.1. Dừng đúng điều kiện

Không chỉ kiểm tra `items.isEmpty()` nếu contract cho phép empty page nhưng vẫn có cursor. Điều kiện dừng đáng tin hơn là:

- `nextCursor == null` hoặc `hasNext == false` theo contract.
- Link `next` không tồn tại.
- Page index đạt `totalPages` đã xác minh.
- Có completion marker/snapshot metadata theo hợp đồng.

Cần có `maxPages` để chống vòng lặp vô hạn nếu server trả cursor lặp hoặc metadata sai.

### 4.2. Phát hiện cursor lặp

Opaque cursor không nên được log nguyên văn, nhưng client có thể phát hiện cursor đã thấy bằng hash/identifier nội bộ. Nếu server trả cùng cursor liên tiếp hoặc quay về cursor cũ, dừng job với protocol error. Giới hạn số cursor giữ trong memory; với export cực lớn có thể dùng bounded set/checkpoint store.

## 5. Ví dụ DTO và hợp đồng page

Một DTO tổng quát:

~~~java
import java.util.List;

public record PageResult<T>(
        List<T> items,
        String nextCursor,
        boolean hasNext,
        Integer page,
        Integer totalPages,
        String snapshotId) {

    public PageResult {
        items = items == null ? List.of() : List.copyOf(items);
    }
}
~~~

`PageResult` hỗ trợ hai kiểu minh họa:

- Cursor: `nextCursor` và `hasNext`.
- Offset/page: `page`, `totalPages`, `snapshotId`.

Trong production, thường nên có DTO riêng cho từng API thay vì một record đa mục đích có nhiều field nullable. Snapshot ID phải do server cấp hoặc được contract định nghĩa; không tự tạo snapshot giả ở client.

Một record nghiệp vụ:

~~~java
public record Order(
        String id,
        String status,
        String createdAt) {}
~~~

### 5.1. Validate response metadata

Sau mỗi response, kiểm tra:

- Page index trả về có đúng page yêu cầu không (nếu API cam kết).
- `totalPages` không âm và không vượt maxPages policy.
- `nextCursor` không rỗng khi `hasNext=true`.
- Cursor không lặp.
- `snapshotId` không đổi trong cùng một export nếu contract yêu cầu.
- `items` không null hoặc normalize theo contract.
- Không có duplicate IDs ngoài semantics được cho phép.

Không dùng metadata từ server để cấp phát mảng/list khổng lồ ngay lập tức. `totalPages=2_000_000_000` cần bị từ chối theo policy trước khi tạo công việc.

## 6. Spring RestClient: cursor pagination tuần tự

RestClient là blocking client phù hợp với một worker thread xử lý tuần tự. Mỗi request chỉ được tạo sau khi nhận cursor của response trước.

~~~java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.web.client.RestClient;

import java.util.HashSet;
import java.util.Set;
import java.util.function.Consumer;

public final class OrdersCursorReader {
    private static final int PAGE_SIZE = 100;
    private static final int MAX_PAGES = 10_000;

    private final RestClient client;

    public OrdersCursorReader(RestClient client) {
        this.client = client;
    }

    public long readAll(Consumer<Order> consumer) {
        String cursor = null;
        Set<String> seenCursors = new HashSet<>();
        long processed = 0;

        for (int pageNumber = 0; pageNumber < MAX_PAGES; pageNumber++) {
            final String requestedCursor = cursor;

            PageResult<Order> page = client.get()
                    .uri(builder -> {
                        var uri = builder.path("/v1/orders")
                                .queryParam("limit", PAGE_SIZE);
                        if (requestedCursor != null) {
                            uri.queryParam("cursor", requestedCursor);
                        }
                        return uri.build();
                    })
                    .retrieve()
                    .body(new ParameterizedTypeReference<
                            PageResult<Order>>() {});

            if (page == null) {
                throw new IllegalStateException("Empty page response");
            }

            for (Order order : page.items()) {
                consumer.accept(order);
                processed++;
            }

            if (!page.hasNext()) {
                return processed;
            }

            String next = page.nextCursor();
            if (next == null || next.isBlank()) {
                throw new IllegalStateException(
                        "hasNext=true but nextCursor is missing");
            }

            if (!seenCursors.add(next)) {
                throw new IllegalStateException(
                        "Pagination cursor repeated");
            }

            cursor = next;
        }

        throw new IllegalStateException(
                "Pagination exceeded max pages=" + MAX_PAGES);
    }
}
~~~

`RestClient` cần được tạo một lần và dùng lại; cấu hình base URL, connection pool, authentication, connect/response timeout và observation ở bean cấu hình. Consumer ở đây chạy trên cùng thread. Nếu `consumer.accept` ghi DB, có thể dùng transaction theo page/batch, nhưng phải xác định checkpoint commit semantics.

**Không log cursor nguyên văn** nếu nó chứa token hoặc snapshot internals. Đừng nối cursor vào query bằng string interpolation; URI builder sẽ encode giá trị theo API contract.

### 6.1. Dừng và checkpoint sau mỗi page

Nếu xử lý 100 records xong mới lưu cursor kế tiếp, checkpoint nên được commit cùng kết quả page hoặc theo transaction/outbox phù hợp. Nếu lưu cursor trước khi commit records, crash có thể làm mất dữ liệu. Nếu commit records trước rồi crash trước checkpoint, page có thể được gửi lại; sink phải idempotent/deduplicate.

## 7. JDK HttpClient: tải offset pages theo bounded batches

Khi API cung cấp `totalPages` và snapshot ổn định, có thể tải các page number song song theo từng cửa sổ có giới hạn.

Ví dụ:

- Đọc page 0 để lấy `totalPages` và `snapshotId`.
- Tải tối đa 4 trang mỗi batch.
- Chờ batch hoàn tất.
- Xử lý kết quả theo page number.
- Chuyển sang batch tiếp theo.

Cách này giới hạn số futures và response bodies đang tồn tại ở một thời điểm. Nó cũng giữ thứ tự page khi consumer xử lý.

### 7.1. Fetch một page bằng sendAsync

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public final class OffsetPageClient {
    private final HttpClient http;
    private final ObjectMapper mapper;
    private final URI baseUri;
    private final String token;

    public OffsetPageClient(
            HttpClient http, ObjectMapper mapper,
            URI baseUri, String token) {
        this.http = http;
        this.mapper = mapper;
        this.baseUri = baseUri;
        this.token = token;
    }

    public CompletableFuture<PageResult<Order>> fetchPage(
            int page, int size, String snapshotId) {

        String separator = baseUri.toString().contains("?") ? "&" : "?";
        String query = "page=" + page + "&size=" + size;
        if (snapshotId != null) {
            query += "&snapshotId="
                    + URLEncoder.encode(snapshotId, StandardCharsets.UTF_8);
        }

        URI uri = URI.create(baseUri + separator + query);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Authorization", "Bearer " + token)
                .header("Accept", "application/json")
                .GET()
                .build();

        return http.sendAsync(
                        request, HttpResponse.BodyHandlers.ofString())
                .thenApply(response -> {
                    if (response.statusCode() / 100 != 2) {
                        throw new IllegalStateException(
                                "Page " + page + " HTTP "
                                        + response.statusCode());
                    }
                    try {
                        return mapper.readValue(
                                response.body(),
                                mapper.getTypeFactory().constructParametricType(
                                        PageResult.class, Order.class));
                    } catch (Exception e) {
                        throw new IllegalStateException(
                                "Cannot decode page " + page, e);
                    }
                });
    }
}
~~~

Đây là ví dụ rút gọn để minh họa async request. Production nên dùng URI builder phù hợp để encode từng query parameter; đoạn ghép chuỗi chỉ an toàn với base URI đã kiểm soát, page/size là số nguyên và snapshotId được URL-encode. Base URI phải được kiểm tra scheme/host theo allowlist.

**Lưu ý snapshot:** Nếu API dùng `snapshotId`, page 0 phải trả ID đó và mọi page tiếp theo gửi cùng ID. Chỉ dùng field này khi API thật sự hỗ trợ snapshot; không tự thêm parameter.

### 7.2. Bounded batch fetch, xử lý đúng thứ tự

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.function.Consumer;

public final class BoundedPageLoader {
    private final OffsetPageClient client;

    public BoundedPageLoader(OffsetPageClient client) {
        this.client = client;
    }

    public long loadAll(
            int pageSize,
            int maxPages,
            int concurrency,
            Consumer<Order> consumer) {

        if (pageSize <= 0 || maxPages <= 0 || concurrency <= 0) {
            throw new IllegalArgumentException("Invalid page limits");
        }

        PageResult<Order> first =
                client.fetchPage(0, pageSize, null).join();

        validateFirstPage(first, maxPages);
        String snapshotId = first.snapshotId();

        long processed = consume(first, consumer);
        int totalPages = first.totalPages();

        for (int start = 1; start < totalPages; start += concurrency) {
            int end = Math.min(start + concurrency, totalPages);

            List<CompletableFuture<PageResult<Order>>> futures =
                    new ArrayList<>(end - start);

            for (int page = start; page < end; page++) {
                futures.add(client.fetchPage(page, pageSize, snapshotId));
            }

            try {
                CompletableFuture.allOf(
                        futures.toArray(CompletableFuture[]::new)).join();

                // join theo thứ tự futures/page number, không theo completion.
                for (CompletableFuture<PageResult<Order>> future : futures) {
                    PageResult<Order> result = future.join();
                    validateSnapshot(snapshotId, result);
                    processed += consume(result, consumer);
                }
            } catch (CompletionException failure) {
                // allOf chỉ hoàn tất khi mọi future trong batch đã xong;
                // request timeout/deadline là giới hạn cho các request còn lại.
                throw failure;
            }
        }

        return processed;
    }

    private static long consume(
            PageResult<Order> page, Consumer<Order> consumer) {
        long count = 0;
        for (Order order : page.items()) {
            consumer.accept(order);
            count++;
        }
        return count;
    }

    private static void validateFirstPage(
            PageResult<Order> page, int maxPages) {
        if (page == null || page.totalPages() == null
                || page.totalPages() < 1
                || page.totalPages() > maxPages) {
            throw new IllegalStateException(
                    "Invalid or excessive totalPages");
        }
    }

    private static void validateSnapshot(
            String expected, PageResult<Order> page) {
        if (page == null || !java.util.Objects.equals(
                expected, page.snapshotId())) {
            throw new IllegalStateException(
                    "Pagination snapshot changed");
        }
    }
}
~~~

`concurrency=4` có nghĩa tối đa bốn page futures được tạo trong một batch. Mỗi batch chỉ giữ một số lượng hữu hạn `PageResult` và body strings. Kết quả được consume theo thứ tự page index dù requests có thể hoàn tất ngoài thứ tự.

**Trade-off:** Cách batch đợi tất cả trang trong cửa sổ hiện tại rồi mới bắt đầu cửa sổ tiếp theo. Một page chậm sẽ làm các trang batch kế tiếp chờ (head-of-line giữa các batch), nhưng cách triển khai đơn giản và giới hạn memory rõ. Nếu cần utilization cao hơn, dùng sliding window/CompletionService với reorder buffer có giới hạn và dừng schedule khi buffer đạt capacity.

### 7.3. Lưu ý quan trọng về cancellation

`CompletableFuture.cancel(true)` không bảo đảm socket/server work đã dừng trong mọi HTTP client implementation. Nó yêu cầu hủy future; transport cancellation là best-effort. Dùng per-request timeout, overall deadline, và không coi cancel là rollback. Nếu một page đã được xử lý/commit, retry batch có thể tạo duplicate; sink cần idempotency.

### 7.4. URI construction phải an toàn

Đoạn ghép URI trong ví dụ fetchPage chỉ minh họa đơn giản cho query page/size. Trong production:

- Dùng URI builder để encode từng parameter.
- Validate baseUri host/scheme với allowlist.
- Không nhận `next` URL tùy ý từ upstream rồi gắn Bearer token.
- Không tự decode/encode opaque cursor nhiều lần.
- Giữ `snapshotId`/cursor đúng contract và không log giá trị nhạy cảm.

## 8. Spring WebClient: bounded concurrency và ordering

WebClient hỗ trợ reactive pipelines. Với offset pages đã biết số lượng, `Flux.range` kết hợp `flatMap` hoặc `flatMapSequential` có thể giới hạn số request đồng thời.

### 8.1. Một page fetch

~~~java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

Mono<PageResult<Order>> fetchPage(
        WebClient client, int page, int size, String snapshotId) {

    return client.get()
            .uri(builder -> builder
                    .path("/v1/orders")
                    .queryParam("page", page)
                    .queryParam("size", size)
                    .queryParamIfPresent(
                            "snapshotId",
                            java.util.Optional.ofNullable(snapshotId))
                    .build())
            .retrieve()
            .bodyToMono(new ParameterizedTypeReference<
                    PageResult<Order>>() {});
}
~~~

`WebClient` nên được tái sử dụng; cấu hình connection provider, response timeout, TLS, authentication, codecs và observation ở client bean.

### 8.2. Bounded parallelism, không yêu cầu giữ thứ tự

~~~java
import reactor.core.publisher.Flux;

int concurrency = 4;
int prefetch = 1;

Flux<Order> unordered = Flux.range(1, totalPages - 1)
        .flatMap(page ->
                fetchPage(client, page, pageSize, snapshotId)
                        .flatMapMany(result ->
                                Flux.fromIterable(result.items())),
                concurrency,
                prefetch);
~~~

Đoạn giả định page 0 đã được fetch/validate riêng. `flatMap` cho phép inner publishers chạy đồng thời và **phát kết quả theo thời điểm hoàn thành**. Trang 4 có thể phát records trước trang 2 nếu request nhanh hơn. Dùng khi thứ tự không quan trọng hoặc record có sort key để downstream sắp xếp/merge.

`prefetch` là demand/buffer hint cho inner publishers, không phải concurrency. `concurrency` giới hạn số inner subscriptions đang hoạt động. Bên cạnh đó, HTTP connection pool và upstream quota vẫn cần cấu hình tương thích.

### 8.3. Bounded parallelism nhưng giữ thứ tự page

~~~java
Flux<Order> ordered = Flux.range(1, totalPages - 1)
        .flatMapSequential(page ->
                fetchPage(client, page, pageSize, snapshotId)
                        .flatMapMany(result ->
                                Flux.fromIterable(result.items())),
                concurrency,
                prefetch);
~~~

`flatMapSequential` subscribe inner publishers đồng thời nhưng giữ thứ tự phát kết quả theo thứ tự source pages. Nếu page sau hoàn tất trước, kết quả của nó có thể phải chờ trong buffer cho đến khi page trước phát xong. Vì vậy, concurrency/prefetch và page size phải hữu hạn.

Nếu muốn tải hoàn toàn tuần tự, dùng:

~~~java
Flux<Order> sequential = Flux.range(1, totalPages - 1)
        .concatMap(page ->
                fetchPage(client, page, pageSize, snapshotId)
                        .flatMapMany(result ->
                                Flux.fromIterable(result.items())));
~~~

`concatMap` chỉ subscribe page tiếp theo sau khi inner publisher hiện tại hoàn tất. Đây là lựa chọn phù hợp khi API/consumer yêu cầu order và tải độc lập theo page number.

### 8.4. Cursor chain dùng concat semantics

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<Order> readCursorPages(String cursor) {
    return Mono.defer(() -> fetchCursorPage(cursor))
            .flatMapMany(page -> {
                Flux<Order> current =
                        Flux.fromIterable(page.items());

                if (!page.hasNext()) {
                    return current;
                }

                String next = requireNextCursor(page.nextCursor());

                return current.concatWith(
                        Flux.defer(() -> readCursorPages(next)));
            });
}
~~~

`fetchCursorPage` và `requireNextCursor` là helpers ứng dụng. `Mono.defer` trì hoãn request tới lúc subscription; `concatWith` bảo đảm trang hiện tại được phát trước khi subscribe trang tiếp. Cần thêm max page count/cursor cycle detection trong implementation. Đừng dùng `flatMap` cho cursor chain nếu nó có thể tạo các requests kế tiếp đồng thời từ cùng một cursor state.

## 9. Tải song song không có nghĩa là tổng hợp song song vô hạn

Một pipeline có concurrency 4 vẫn có thể giữ nhiều dữ liệu nếu downstream tích lũy tất cả records:

~~~java
Mono<List<Order>> allOrders = ordered.collectList();
~~~

`collectList()` giữ toàn bộ kết quả trong heap. Nếu có 10 triệu records, giới hạn HTTP concurrency không ngăn list cuối cùng làm OOM.

Các lựa chọn tổng hợp:

- **Streaming sink:** validate rồi ghi từng record/batch vào DB hoặc file.
- **Bounded batches:** gom tối đa N records, flush rồi giải phóng.
- **Incremental aggregate:** count/sum/min/max/group theo key có giới hạn.
- **External sort/merge:** nếu cần ordering lớn hơn RAM.
- **Partitioned sink:** ghi theo tenant/date/shard và merge sau.

### 9.1. Batch sink có giới hạn

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

public final class BatchingConsumer<T> implements Consumer<T> {
    private final int batchSize;
    private final Consumer<List<T>> writer;
    private final List<T> batch;

    public BatchingConsumer(
            int batchSize, Consumer<List<T>> writer) {
        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be positive");
        }
        this.batchSize = batchSize;
        this.writer = writer;
        this.batch = new ArrayList<>(batchSize);
    }

    @Override
    public void accept(T item) {
        batch.add(item);
        if (batch.size() >= batchSize) {
            flush();
        }
    }

    public void flush() {
        if (batch.isEmpty()) {
            return;
        }
        writer.accept(List.copyOf(batch));
        batch.clear();
    }
}
~~~

Gọi `flush()` sau khi pagination hoàn tất thành công. Nếu stream/page lỗi, quyết định rõ có commit batch đang dở hay discard/rollback theo transaction. `writer` phải có semantics idempotent nếu batch có thể được gửi lại.

### 9.2. Tổng hợp số liệu incrementally

Ví dụ chỉ cần đếm trạng thái, không cần giữ toàn bộ orders:

~~~java
Map<String, Long> countByStatus = new HashMap<>();

Consumer<Order> aggregator = order ->
        countByStatus.merge(order.status(), 1L, Long::sum);
~~~

Nếu số lượng status/category không giới hạn hoặc do upstream tự tạo, map vẫn có thể tăng vô hạn. Kiểm soát cardinality hoặc ghi aggregate ra storage.

### 9.3. Giữ thứ tự mà không giữ toàn bộ pages

`flatMapSequential` có thể buffer các pages hoàn thành sớm trong khi chờ page trước. Concurrency 4 và prefetch 1 giới hạn một phần pressure, nhưng mỗi page có thể rất lớn. Chọn page size và max response bytes phù hợp. Nếu yêu cầu thứ tự nghiêm ngặt, cách tuần tự có thể tiết kiệm memory và đơn giản hơn.

## 10. Chọn concurrency và page size

Concurrency không phải càng cao càng nhanh. Khi tăng từ 1 lên 4, throughput có thể cải thiện nếu upstream và client còn capacity. Tăng tiếp lên 100 có thể làm:

- 429 rate-limit responses.
- Queue/pool pending tăng.
- Tail latency tăng do upstream overload.
- Retry amplification.
- Memory tăng vì nhiều response bodies cùng mở.
- CPU/DB sink bị quá tải.
- Các clients khác cùng upstream bị ảnh hưởng.

### 10.1. Bắt đầu từ ngân sách downstream

Giả sử API cho phép tối đa 10 concurrent requests trên client registration và service có 3 replicas. Nếu mỗi replica dùng concurrency 10, tổng có thể là 30 requests. Cần hiểu quota được tính theo client, IP, tenant hay connection; chia concurrency budget giữa replicas theo policy thực.

Một công thức khởi đầu:

~~~text
per_instance_concurrency
    <= floor(upstream_global_concurrency_budget / replica_count)
~~~

Đây chỉ là upper bound sơ bộ. Cần trừ các HTTP calls khác cùng dùng registration, thêm headroom cho traffic tương tác và điều chỉnh theo rate limit.

### 10.2. Page size và concurrency cùng quyết định memory

Nếu mỗi page có tối đa 500 records và trung bình 2 KB/record, page body khoảng 1 MB chưa tính object overhead. Với 8 pages đồng thời, chỉ riêng response payload đã có thể ở mức vài MB; parse thành object thường tốn nhiều heap hơn raw JSON.

~~~text
in_flight_payload
    ≈ page_size × average_record_bytes × concurrency
~~~

Thêm codec buffers, object overhead, downstream queues, decoded strings và retry copies. Giới hạn response size/page size theo contract; đừng chỉ giới hạn số requests.

### 10.3. Rate limit khác concurrency

- **Concurrency limit:** số requests đang chạy cùng lúc.
- **Rate limit:** số requests được bắt đầu trong một đơn vị thời gian.
- **Connection pool limit:** số connections có thể sử dụng.
- **In-flight bulkhead:** số logical operations được phép xử lý.
- **Page size:** số records tối đa trong một response.

Có thể concurrency thấp nhưng mỗi request rất nhanh khiến QPS vẫn cao. Nếu upstream có QPS quota, cần token bucket/leaky bucket hoặc scheduler ngoài bounded concurrency.

## 11. Timeout, retry và Retry-After

Một trang có thể timeout trong khi các trang khác thành công. Retry policy phải tính vào **tổng deadline của pagination job**, không chỉ từng request.

### 11.1. Timeout nhiều lớp

| Timeout | Phạm vi |
| --- | --- |
| Pool acquire | Chờ connection/slot |
| Connect timeout | TCP/TLS setup |
| Response/header timeout | Chờ status/headers |
| Read/response body timeout | Chờ dữ liệu response theo client semantics |
| Page deadline | Toàn bộ một page request |
| Job deadline | Tất cả pages, retries, backoff và sink |
| Consumer deadline | Xử lý/commit một page/batch |

`HttpRequest.timeout` áp dụng một request. Nó không tự tạo deadline chung cho 100 pages. Dùng deadline monotonic ở tầng orchestration và chỉ schedule page mới khi còn ngân sách.

### 11.2. Retry có chọn lọc

Có thể cân nhắc retry một page GET khi:

- Connection reset/transient network failure.
- 429 với `Retry-After` hoặc policy backoff.
- 502/503/504 theo upstream contract.
- Request còn trong deadline.
- Retry không làm mất snapshot/cursor semantics.

Không retry vô hạn:

- 400 do query/parameter sai.
- 401/403 do auth/authorization sai.
- 404 theo business contract.
- Invalid cursor/expired snapshot nếu API yêu cầu khởi tạo lại flow.
- JSON/schema corruption lặp lại.
- 429 nếu `Retry-After` vượt deadline.

### 11.3. Exponential backoff có jitter

Một policy thường có dạng:

~~~text
delay = random(0, min(maxDelay, baseDelay × 2^attempt))
~~~

Nếu có `Retry-After`, tôn trọng chỉ dẫn theo contract và deadline; không retry sớm hơn chỉ vì local backoff ngắn hơn. Jitter giúp nhiều instances không retry cùng thời điểm.

### 11.4. Không retry toàn bộ aggregation vô điều kiện

Nếu 7 pages đã commit và page 8 thất bại, retry từ page 0 có thể ghi trùng dữ liệu. Tốt hơn:

- Lưu checkpoint page/cursor đã commit.
- Retry page lỗi nếu snapshot còn hiệu lực.
- Sink idempotent bằng ID/version.
- Nếu snapshot hết hạn, bắt đầu job mới có run ID và reconciliation.
- Đánh dấu kết quả partial/incomplete nếu không thể tiếp tục.

### 11.5. Retry song song có thể nhân tải

Nếu 4 requests cùng trả 503 và mỗi request retry 3 lần, upstream có thể nhận thêm 12 requests trong thời gian ngắn. Retry phải chia sẻ budget với concurrency/rate limiter và circuit breaker; đừng đặt retry policy độc lập ở nhiều lớp (HTTP transport + service + job scheduler) mà không biết tổng số attempts.

## 12. Partial failure và tính đầy đủ của kết quả

Một pagination job không nên chỉ trả `List<Order>` rồi bỏ qua thông tin trang lỗi. Kết quả nên thể hiện:

- Job ID/snapshot ID.
- Pages expected/completed/failed.
- Records read/committed.
- First/last cursor hoặc page index.
- Retry attempts.
- Error category.
- `COMPLETE`, `PARTIAL` hoặc `FAILED`.
- Checkpoint để resume nếu contract hỗ trợ.

Ví dụ trạng thái:

~~~json
{
  "jobId": "export-2026-04-17",
  "snapshotId": "snap-88",
  "pagesExpected": 20,
  "pagesCompleted": 19,
  "pagesFailed": [12],
  "recordsCommitted": 1876,
  "state": "PARTIAL"
}
~~~

Không trả HTTP success hoặc log “export completed” chỉ vì đã nhận được một phần pages. Nếu caller chấp nhận partial result, hãy biểu diễn rõ phần thiếu và cách tiếp tục.

### 12.1. Atomicity theo page

Có thể xử lý/commit từng page như một đơn vị:

1. Fetch page.
2. Validate metadata và toàn bộ records trong page.
3. Ghi batch theo transaction/idempotent upsert.
4. Commit.
5. Cập nhật checkpoint.
6. Schedule page tiếp theo.

Nếu xử lý một page record-by-record và lỗi giữa page, checkpoint phải phản ánh **record nào đã commit**, không chỉ page index. Nếu transaction page quá lớn, chia batch nhưng dùng cursor/sequence để resume chi tiết.

### 12.2. Snapshot consistency

Với dataset thay đổi liên tục, một page 0 lúc 10:00 và page 10 lúc 10:05 có thể không thuộc cùng một trạng thái dữ liệu. Các lựa chọn:

- Server cung cấp snapshot token/version.
- Dùng immutable sort key + keyset pagination.
- Export job tạo snapshot trước rồi pages đọc từ snapshot.
- Chấp nhận eventual consistency và deduplicate/reconcile.

Không dùng `totalPages` từ response đầu như bảo đảm dataset vẫn giữ nguyên số trang trong suốt job nếu server không cam kết snapshot.

## 13. Server-provided next links và bảo vệ credentials

Một số API trả link tiếp theo:

~~~json
{
  "items": [],
  "links": {
    "next": "https://api.partner.example/v1/orders?page=2"
  }
}
~~~

Dùng link theo contract giúp client không tự tạo query. Nhưng link đến từ response bên ngoài, vì vậy trước khi gửi request tiếp:

- Chỉ chấp nhận HTTPS.
- Kiểm tra hostname/port thuộc allowlist.
- Không gửi Bearer token tới host ngoài.
- Giới hạn redirect và số trang.
- Không cho phép scheme khác nếu không được phép.
- Giữ base path/tenant boundary theo contract.

Không giả định `next` URL luôn an toàn chỉ vì server trước đó được tin cậy; API response có thể bị lỗi, bị compromise hoặc chứa URL không hợp lệ.

## 14. Spring WebClient: kiểm soát lỗi và cancel

Khi một inner page publisher lỗi, `flatMap`/`flatMapSequential` thường làm outer Flux terminate theo lỗi. Các subscriptions khác có thể bị cancel theo reactive semantics. Nếu cần tiếp tục các trang độc lập sau một lỗi, phải biến lỗi thành kết quả có kiểu rõ ràng và có policy partial result; không dùng `onErrorContinue` một cách tùy tiện.

Ví dụ wrap kết quả page:

~~~java
record PageOutcome<T>(
        int page,
        PageResult<T> result,
        Throwable error) {}

Flux<PageOutcome<Order>> outcomes =
        Flux.range(0, totalPages)
                .flatMap(page ->
                        fetchPage(client, page, pageSize, snapshotId)
                                .map(result -> new PageOutcome<>(
                                        page, result, null))
                                .onErrorResume(error ->
                                        Mono.just(new PageOutcome<>(
                                                page, null, error))),
                        4,
                        1);
~~~

Với cách này outer stream vẫn có thể emit `PageOutcome` cho từng page, nhưng job orchestrator phải kiểm tra error và đánh dấu `PARTIAL`/`FAILED`. Không âm thầm bỏ page lỗi rồi báo complete.

Khi caller cancel subscription, không schedule thêm page; cancel active requests best-effort. Nếu đã commit pages trước đó, checkpoint phải được lưu trước khi kết thúc job.

## 15. Aggregation ordering và duplicate records

Có ba khái niệm thứ tự khác nhau:

1. **Request order:** thứ tự client gửi page requests.
2. **Completion order:** thứ tự response hoàn thành.
3. **Output order:** thứ tự records downstream nhận/commit.

Parallel loading thường làm completion order khác request order. Nếu output cần stable ordering, dùng:

- `flatMapSequential` trong Reactor.
- Batch `CompletableFuture` rồi consume theo page index.
- Reorder buffer có giới hạn.
- External merge theo sort key nếu data quá lớn.

### 15.1. Stable sort cần unique tie-breaker

Nếu API sort `createdAt ASC`, nhiều records có thể cùng timestamp. Để tránh order không xác định, yêu cầu sort theo `(createdAt, id)` hoặc key duy nhất khác. Nếu không, các pages có thể overlap/gap khi dataset đổi.

### 15.2. Dedup theo business identity/version

Có thể deduplicate bằng `(orderId, version)` hoặc event ID. Chỉ dedup theo `orderId` nếu API bảo đảm một phiên bản/order duy nhất trong snapshot; nếu order có nhiều trạng thái/version, dedup theo ID có thể làm mất updates.

### 15.3. Không sắp xếp toàn bộ list nếu không cần

`allOrders.sort(...)` cần giữ toàn bộ records trong RAM. Nếu API đã cung cấp stable order và parallel fetch giữ page order, không cần sort lại. Nếu cần merge nhiều partitions đã sort, dùng k-way merge với buffer giới hạn.

## 16. Kiểm thử pagination bằng MockWebServer

Test nên chứng minh **concurrency thực tế không vượt giới hạn**, thứ tự kết quả, dừng đúng và không tạo requests vô hạn.

### 16.1. Đếm số requests đang xử lý đồng thời

MockWebServer có thể trả response chậm. Dùng counter để server ghi nhận peak in-flight requests; test cần release responses có kiểm soát để tạo concurrency.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class BoundedPaginationTest {

    @Test
    void neverExceedsConfiguredConcurrency() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();

        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();
        CountDownLatch allArrived = new CountDownLatch(3);
        CountDownLatch release = new CountDownLatch(1);

        try {
            for (int i = 0; i < 6; i++) {
                server.enqueue(new MockResponse()
                        .setResponseCode(200)
                        .setHeader("Content-Type", "application/json")
                        .setBodyDelay(100, TimeUnit.MILLISECONDS)
                        .setBody("{\"items\":[],\"page\":"
                                + i + ",\"totalPages\":6}"));
            }

            // Ý tưởng test:
            // instrument server handler/dispatcher để tăng active khi
            // request bắt đầu và giảm active khi response kết thúc.
            // Gọi loader với concurrency=3, xác minh peak <= 3.
        } finally {
            release.countDown();
            server.shutdown();
        }
    }
}
~~~

MockWebServer `enqueue` đơn giản không cung cấp hook trực tiếp cho mọi điểm lifecycle request/response. Nếu cần đo peak chính xác, dùng custom `Dispatcher` hoặc một test HTTP server có handler tăng/giảm counter quanh response. Đừng assert peak từ timing ngẫu nhiên chỉ vì đặt `bodyDelay`.

### 16.2. Test thứ tự khi response hoàn thành đảo ngược

- Page 1 response chậm.
- Page 2 response nhanh.
- Page 3 response trung bình.
- `flatMap` có thể phát page 2 trước page 1.
- `flatMapSequential` phải phát theo source order.

Dùng latches hoặc custom dispatcher để điều khiển response timing, không dựa vào `Thread.sleep` cố định làm đồng bộ.

### 16.3. Test cursor chain

Mock các response:

1. Page đầu trả `cursor-A`.
2. Request thứ hai phải chứa `cursor-A`.
3. Page hai trả `cursor-B`.
4. Request thứ ba phải chứa `cursor-B`.
5. Page cuối trả `hasNext=false`.

Assert chỉ có **một request đang chạy tại một thời điểm** nếu client dùng sequential cursor flow, và cursor không bị encode/decode sai.

### 16.4. Test cursor lặp và maxPages

Trả `cursor-A` ở hai response liên tiếp, xác minh job dừng với protocol error thay vì lặp vô hạn. Trả `hasNext=true` liên tục tới maxPages, xác minh giới hạn page count có hiệu lực.

### 16.5. Test partial failure

Giả lập page 3 trả 503:

- Page 0–2 đã commit.
- Page 3 retry theo budget hoặc đánh dấu failed.
- Page 4+ không schedule nếu policy fail-fast.
- Kết quả là `PARTIAL` hoặc `FAILED`, không phải `COMPLETE`.
- Checkpoint phản ánh pages/records đã commit.

Nếu policy cho phép tiếp tục các pages độc lập sau page 3, assert error outcome vẫn được ghi nhận và báo cáo đầy đủ.

## 17. Observability và vận hành

Theo dõi metrics theo upstream/endpoint template:

| Metric | Ý nghĩa |
| --- | --- |
| `http.client.pagination.pages.requested` | Tổng pages được gọi |
| `http.client.pagination.pages.completed` | Pages hoàn tất |
| `http.client.pagination.pages.failed` | Pages lỗi |
| `http.client.pagination.active` | Pages đang chạy |
| `http.client.pagination.max_active` | Peak concurrency |
| `http.client.pagination.page.duration` | Latency mỗi page |
| `http.client.pagination.records` | Records nhận/commit |
| `http.client.pagination.retry_attempts` | Retry amplification |
| `http.client.pagination.cursor_loop` | Cursor bị lặp |
| `http.client.pagination.snapshot_mismatch` | Snapshot không nhất quán |
| `http.client.pagination.partial` | Job partial/incomplete |
| `http.client.pool.pending` | Chờ connection pool |
| `http.client.rate_limit.wait` | Thời gian chờ quota |

Đây là metric names minh họa, không mặc định framework tự tạo. Dùng tags cardinality thấp: downstream, page strategy, status class, job type. Không gắn cursor, access token, order ID hoặc raw next URL vào labels.

### 17.1. Log theo page index và job ID

Log nên có:

- Job/correlation ID.
- Downstream logical name.
- Page index hoặc sequence range.
- Strategy: `OFFSET`, `CURSOR`, `KEYSET`.
- Snapshot ID dạng safe identifier nếu contract cho phép.
- Attempt count/status/error category.
- Active concurrency/records committed.
- Job state `COMPLETE/PARTIAL/FAILED`.

Không log raw cursor nếu nó có thể chứa signed token hoặc sensitive state.

### 17.2. Phân biệt pool pending và upstream chậm

Nếu page latency tăng, xem:

- Thời gian chờ pool acquire.
- DNS/connect/TLS setup.
- Time to response headers.
- Body read/decode.
- Consumer processing/DB commit.
- Retry/backoff wait.

Tăng concurrency khi pool đã pending hoặc upstream trả 429 thường làm tình hình xấu hơn. Tìm bottleneck trước khi thay đổi concurrency.

## 18. Sai lầm thường gặp

**“Có page number là tải song song an toàn.”** Sai. Cần snapshot/stable ordering và API contract.

**“Cursor là page index có thể tự tăng.”** Sai. Cursor thường opaque và phải lấy từ response trước.

**“Tải song song càng nhiều càng nhanh.”** Sai. Nó có thể gây 429, pool starvation, tail latency và retry storm.

**“flatMap giữ thứ tự source.”** Sai. Nó phát theo completion; dùng flatMapSequential nếu cần source order.

**“flatMapSequential không buffer.”** Sai. Nó có thể phải giữ kết quả page hoàn thành sớm để chờ page trước.

**“Concurrency 4 nghĩa chỉ có 4 records trong memory.”** Sai. Mỗi page có thể chứa nhiều records; còn codec buffers và downstream prefetch.

**“collectList an toàn vì HTTP concurrency đã giới hạn.”** Sai. Nó vẫn tích lũy toàn bộ records.

**“Tổng pages từ response đầu luôn chính xác.”** Chỉ đúng nếu snapshot/contract bảo đảm dataset ổn định.

**“Empty page luôn là hết dữ liệu.”** Không nếu API cho phép page rỗng và vẫn có cursor/next link.

**“Một page lỗi thì retry cả job.”** Có thể duplicate side effects và tăng tải; ưu tiên retry/checkpoint theo page/snapshot.

**“Cancel future đồng nghĩa server đã dừng xử lý.”** Không. Cancellation best-effort và không rollback nghiệp vụ.

**“Connection pool max connections là global request limit.”** Không. HTTP/2 multiplexing, nhiều routes và in-flight logical requests có semantics khác; cần admission/concurrency limit riêng.

**“Rate limit và concurrency limit là một.”** Không. Một cái giới hạn requests đang chạy, cái kia giới hạn tốc độ bắt đầu request.

**“Next URL từ server luôn đáng tin.”** Không. Validate scheme/host/port trước khi gửi credential.

**“Sort chỉ theo timestamp là đủ.”** Không nếu nhiều records cùng timestamp; cần unique tie-breaker.

**“Đã nhận response 200 nghĩa toàn bộ job hoàn tất.”** Không. Có thể một trang lỗi giữa chừng hoặc downstream commit thất bại.

## 19. Checklist production

- [ ] Đã xác định API dùng offset, page number, cursor, keyset hay next links.
- [ ] Biết rõ trang đầu index 0 hay 1, page size tối đa và termination condition.
- [ ] Có stable sort/unique tie-breaker khi cần ordering.
- [ ] Chỉ parallel khi pages/ranges độc lập và snapshot consistency được bảo đảm.
- [ ] Cursor/keyset chain được xử lý tuần tự khi next token phụ thuộc response trước.
- [ ] Có maxPages, max records và job deadline.
- [ ] Bounded concurrency theo quota của upstream và số replicas.
- [ ] Bounded queue/prefetch/reorder buffer và response body size.
- [ ] Tách concurrency limit khỏi rate limit và pool limit.
- [ ] Có connect/response/page/job timeout phù hợp.
- [ ] Retry chỉ transient errors, bounded attempts, backoff/jitter và Retry-After.
- [ ] Không retry 400/401/403 hoặc invalid cursor một cách mù quáng.
- [ ] Snapshot ID/cursor được giữ đúng trong cả job.
- [ ] Checkpoint chỉ cập nhật sau commit thành công.
- [ ] Sink idempotent/dedup nếu page có thể được replay.
- [ ] Partial result có trạng thái rõ, không báo complete khi thiếu page.
- [ ] flatMap/flatMapSequential/concatMap được chọn theo ordering và dependency.
- [ ] Không collectList cho datasets lớn nếu không có memory budget rõ.
- [ ] Server-provided next links được validate trước khi gửi token.
- [ ] Cancellation không được coi là rollback.
- [ ] Metrics có pages requested/completed/failed, active concurrency, retries và partial state.
- [ ] Test bounded concurrency, out-of-order completion, cursor loops, 429/503 và partial failure.
- [ ] Không log raw cursor, access token hoặc dữ liệu nhạy cảm.

## 20. Bài tập thực hành tổng hợp

Một đối tác cung cấp endpoint /v1/orders với hai chế độ:

- Offset: page, size, response có totalPages, snapshotId.
- Cursor: limit, response có nextCursor, hasNext.
- Upstream giới hạn 8 concurrent requests cho client registration.
- Service có 4 replicas và các request interactive khác cùng dùng API.

Thực hiện:

1. Viết decision record khi nào dùng offset song song, khi nào dùng cursor tuần tự.
2. Tính concurrency budget cho mỗi replica sau khi trừ traffic interactive và headroom.
3. Viết RestClient cursor loop có maxPages và cursor-cycle detection.
4. Kiểm thử request thứ hai chỉ được gửi sau khi nhận nextCursor đầu tiên.
5. Viết JDK HttpClient bounded batch loader với concurrency 3, giữ thứ tự pages khi consume.
6. Cố ý làm response page 2 hoàn tất trước page 1; xác minh output order.
7. Viết WebClient flatMap và flatMapSequential, so sánh completion/output order.
8. Dùng concatMap cho cursor chain; xác nhận không phát sinh requests đồng thời.
9. Mô phỏng snapshotId thay đổi giữa pages; đánh dấu job failed/incomplete.
10. Mô phỏng dataset insert trong lúc offset pagination; xác định duplicate/skip risk.
11. Thêm Retry-After cho 429 và bounded retry với deadline.
12. Mô phỏng page 5 lỗi sau khi pages 0–4 đã commit; tạo partial result và checkpoint.
13. Tạo sink batch 500 records, commit idempotent theo order ID/version.
14. Kiểm tra memory khi concurrency 1, 4, 8 và page size thay đổi.
15. Đo active requests, pool pending, page latency, retry attempts và records/sec.
16. Cho một next link trỏ host khác; xác minh client từ chối trước khi gửi Bearer token.
17. Hủy job giữa batch; xác minh không schedule thêm pages và checkpoint nhất quán.
18. Viết báo cáo hoàn tất gồm pages expected/completed/failed, records committed và snapshot ID.

### Câu hỏi tự kiểm tra

**1.** Cursor pagination thường tải tuần tự vì sao?  
**Đáp án:** Request trang tiếp theo cần nextCursor chỉ có sau khi response trang hiện tại hoàn tất.

**2.** Khi nào offset pages có thể tải song song?  
**Đáp án:** Khi API bảo đảm pages độc lập trong cùng snapshot/stable ordering, số trang xác định và quota cho phép.

**3.** flatMap khác flatMapSequential thế nào?  
**Đáp án:** flatMap phát theo completion; flatMapSequential cho phép concurrent subscription nhưng giữ thứ tự source, có thể buffer kết quả hoàn thành sớm.

**4.** concatMap phù hợp khi nào?  
**Đáp án:** Khi cần tuần tự hóa inner publishers, ví dụ cursor chain phụ thuộc response trước.

**5.** Concurrency limit có phải rate limit không?  
**Đáp án:** Không. Concurrency giới hạn requests đang chạy; rate limit giới hạn số requests bắt đầu trong một khoảng thời gian.

**6.** Vì sao không tạo một future cho mọi page?  
**Đáp án:** Dù active requests có thể bị giới hạn ở tầng khác, danh sách futures/closures/responses có thể tiêu thụ memory lớn và làm cancellation khó kiểm soát.

**7.** totalPages từ response đầu có luôn an toàn để parallel không?  
**Đáp án:** Không. Cần snapshot/consistency contract để dataset không dịch chuyển trong lúc tải.

**8.** Nếu page 4 lỗi sau khi page 0–3 đã commit thì sao?  
**Đáp án:** Ghi nhận partial state, retry/resume từ checkpoint nếu snapshot còn hợp lệ, sink idempotent để tránh duplicate.

**9.** flatMapSequential có thể dùng memory nhiều hơn concatMap không?  
**Đáp án:** Có. Các page hoàn thành sớm có thể được buffer để giữ thứ tự.

**10.** Hủy một CompletableFuture có bảo đảm server rollback không?  
**Đáp án:** Không. Cancellation best-effort; side effects đã commit phải xử lý bằng idempotency/reconciliation.

> **Ghi nhớ:** Chọn pagination strategy theo **dependency và consistency contract**. Cursor chain thường tuần tự; offset/page có thể song song nếu cùng snapshot và pages độc lập. Dùng concatMap cho tuần tự, flatMap cho concurrency không cần thứ tự, flatMapSequential khi cần concurrency nhưng vẫn giữ source order. Luôn giới hạn requests, response memory, retries và deadline; tổng hợp theo batch/checkpoint và báo rõ kết quả partial.
