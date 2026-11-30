# Thao tác bất đồng bộ và giới hạn số yêu cầu đang xử lý

## 1. Vì sao gọi Cassandra bất đồng bộ vẫn có thể làm nghẽn hệ thống?

Một API Java phải lấy timeline đơn hàng từ Cassandra. Khi có 50 người dùng, mỗi request phản hồi nhanh; khi có 5.000 request cùng lúc, latency p99 tăng mạnh và một số request bị timeout. Developer đã dùng `CqlSession.executeAsync()`, không chặn thread xử lý HTTP, nhưng hệ thống vẫn quá tải.

**Nguyên nhân:** *bất đồng bộ* giúp ứng dụng không chiếm một thread trong suốt thời gian chờ I/O, nhưng **không tự giới hạn** số lệnh đang được gửi, độ dài hàng đợi, số trang đang tải hoặc áp lực lên Cassandra cluster. Nếu cứ gọi `executeAsync` cho mọi request ngay khi nhận được, hệ thống có thể tạo:

- Quá nhiều request **in-flight** ở client/driver và coordinator.
- Hàng đợi chờ connection/stream ID hoặc request throttler tăng nhanh.
- Nhiều completion callbacks chạy trên driver I/O threads khiến các response khác bị chậm.
- Fan-out tới hàng trăm partition cho một HTTP request.
- Retry/speculative executions nhân tải đúng lúc cluster đang yếu.
- Kết quả bất đồng bộ không được quan sát, dẫn đến mất lỗi, quá nhiều memory hoặc cập nhật trùng sau timeout.

Bài thuộc chương **Java và Cassandra** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, học cách Java truy cập MongoDB (document), Redis (key–value), Cassandra (wide-column) và Neo4j (graph), lựa chọn driver, đọc/ghi, chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Trọng tâm tại đây là **API bất đồng bộ Cassandra Java Driver 4.x** và cơ chế **giới hạn số yêu cầu đồng thời/đang chờ**. Các kho khác chỉ xuất hiện trong ví dụ nguồn có thẩm quyền, cache và read model.

**Mục tiêu học tập:** sau bài này, bạn có thể dùng `CompletionStage<AsyncResultSet>` để đọc/ghi không chặn; nối các thao tác qua `thenApply/thenCompose`; phân trang bất đồng bộ; tránh chặn I/O thread; áp dụng admission control, bounded concurrency và driver throttler; phân biệt timeout, overload, consistency error và outcome chưa rõ; đo p95/p99, queue depth và in-flight; viết bài kiểm thử tải và concurrency.

## 2. Bất đồng bộ, song song và backpressure là ba khái niệm khác nhau

| Khái niệm | Ý nghĩa | Không bảo đảm |
|---|---|---|
| **Asynchronous I/O** | Caller nhận ngay một stage đại diện kết quả tương lai, không ngồi chờ Cassandra ở cùng thread | Request tự nhiên ít đi hoặc cluster chịu tải vô hạn |
| **Concurrency** | Có nhiều request cùng đang thực hiện hoặc chờ response | Chúng đều thành công hoặc cùng latency thấp |
| **Parallelism** | Nhiều tác vụ thực sự chạy song song ở CPU/node/connection | Không phải mọi async callback chạy song song |
| **Backpressure** | Downstream/giới hạn tài nguyên khiến upstream giảm tốc, đợi có hạn hoặc bị từ chối | Không tự xuất hiện khi chỉ có một `CompletionStage` |
| **Admission control** | Quyết định nhận bao nhiêu công việc ngay từ đầu | Không thay đổi giới hạn vật lý của Cassandra |
| **Rate limiting** | Giới hạn tần suất *bắt đầu* request trong một khoảng thời gian | Không cố định số request đang chờ I/O |
| **Concurrency limiting** | Giới hạn số request được *thực thi đồng thời* | Không tự giới hạn tổng RPS khi latency ngắn |

Ví dụ có 2.000 req/s, thời gian Cassandra trung bình 25 ms, số yêu cầu *trung bình* đang xử lý xấp xỉ **50** theo định luật Little (`L = λ × W`). Khi latency trung bình tăng lên 250 ms với cùng tốc độ đến, lượng công việc chưa hoàn tất có thể lên tới **500**. Nếu không giới hạn, hiệu ứng **tải tăng → chờ lâu hơn → nhiều in-flight hơn → tải tiếp tục tăng** có thể làm hệ thống suy sụp.

Đây chỉ là **phép ước lượng từ giả định**, không phải giá trị tuning dùng nguyên xi trong production. Khi chọn ngưỡng, cần xem phân phối p95/p99, retry, số service instances, số replica, hot partitions, throughput và SLO thật.

## 3. Cấu trúc một lời gọi async từ Java tới Cassandra

~~~mermaid
sequenceDiagram
    participant H as HTTP handler
    participant A as Application adapter
    participant D as Cassandra Java Driver
    participant C as Cassandra coordinator
    H->>A: GET /orders/O-42/events
    A->>D: executeAsync(boundStatement)
    D-->>A: CompletionStage (chưa có kết quả)
    Note over H,A: Không giữ thread chỉ để chờ I/O
    D->>C: CQL request
    C-->>D: Response page / error
    D-->>A: Complete stage
    A-->>H: DTO / mapped error
~~~

Trong Java Driver 4.x:

- `CqlSession.executeAsync(...)` trả **`CompletionStage<AsyncResultSet>`**.
- `CompletionStage` biểu diễn kết quả, lỗi và sự kết hợp thao tác **mà không yêu cầu `get()`/`join()`**.
- `AsyncResultSet` chỉ chứa **trang dữ liệu hiện tại**. Nếu cần trang khác, gọi `fetchNextPage()` và nối stage tiếp.
- Các callback gắn trực tiếp vào stage có thể chạy **trên driver Netty I/O threads**; không được chặn những thread này bằng JDBC, HTTP blocking, `sleep` hoặc `session.execute()`.
- Driver quản lý connection pool, stream IDs, coordinator selection, retry policy và các giới hạn khác; application vẫn phải giới hạn lượng công việc mà nó sinh ra.

### 3.1. Hai loại giới hạn quan trọng

**Giới hạn ở tầng ứng dụng:** “Trong mỗi instance Java, chỉ tối đa 80 Cassandra operations thuộc API timeline đang chạy; khi hết suất thì trả overload hoặc đưa vào hàng đợi hữu hạn.” Nó bảo vệ tài nguyên application, theo use case, tenant hoặc loại tác vụ.

**Giới hạn trong Cassandra Java Driver:** request throttler có thể chặn số request được phép thực thi đồng thời **trên cả session**, kèm hàng đợi giới hạn. Driver còn giới hạn số stream IDs/requests trên connection. Các giới hạn này **bổ trợ**, không thay thế hoàn toàn nhau.

## 4. Workload mẫu: timeline đơn hàng theo partition

Để nhìn rõ giới hạn I/O, dùng bảng Cassandra thiết kế theo query:

~~~sql
CREATE TABLE order_events_by_order (
    tenant_id text,
    order_id text,
    event_ts timestamp,
    event_id uuid,
    event_type text,
    source_version bigint,
    PRIMARY KEY ((tenant_id, order_id), event_ts, event_id)
) WITH CLUSTERING ORDER BY (
    event_ts DESC,
    event_id DESC
);
~~~

Query chủ đạo:

~~~sql
SELECT event_ts, event_id, event_type, source_version
FROM order_events_by_order
WHERE tenant_id = ?
  AND order_id = ?
LIMIT ?;
~~~

Một query có đủ **composite partition key `(tenant_id,order_id)`**, lấy tối đa một số event đã khống chế là nền tảng tốt hơn query phải quét hàng trăm partition. Async API **không thể làm tốt một câu CQL không phù hợp data model**.

Trong kiến trúc minh họa, MongoDB là nguồn có thẩm quyền cho trạng thái đơn, Redis giữ cache summary, Cassandra giữ timeline và Neo4j có graph projection. Nếu Cassandra trả rỗng ngay sau MongoDB commit, cần xét **projection lag**, không tự khẳng định Order không tồn tại. Mức nhất quán giữa các kho độc lập không được giải quyết chỉ bằng `executeAsync`.

## 5. Vòng đời CqlSession và PreparedStatement

### 5.1. Một session cho vòng đời service

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

// Fragment minh họa ở môi trường thử nghiệm.
try (CqlSession session = CqlSession.builder()
    .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
    .withLocalDatacenter("datacenter1")
    .withKeyspace("demo")
    .build()) {
    // Khởi tạo adapter, prepare statement rồi phục vụ workload.
}
~~~

Ở ứng dụng thật, **`CqlSession` thường được tạo một lần** tại infrastructure và dùng lại. Đừng mở session mới mỗi HTTP request: việc mở kết nối, khám phá topology và quản lý pool sẽ tốn tài nguyên hơn nhiều. Driver chịu trách nhiệm quản lý I/O/connection, không có nghĩa một session phải gắn với một thread request.

Đối với service thật:

- Cấu hình contact points/local datacenter đúng topology; sử dụng TLS, authentication và secrets an toàn.
- Xác định các execution profiles, consistency, timeout, page size, load balancing và metrics theo workload.
- Không đóng `CqlSession` trong khi vẫn còn các stage đang được dùng; shutdown nên **ngừng nhận việc mới, đợi các tác vụ được cho phép rồi đóng session** có giới hạn thời gian.
- Dùng method async initialization nếu cần khởi tạo non-blocking; ở lifecycle startup cho phép khởi tạo synchronous khi phù hợp.

### 5.2. Chuẩn bị query một lần và tái sử dụng

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

final class OrderEventQueries {
    final PreparedStatement byOrder;

    OrderEventQueries(CqlSession session) {
        this.byOrder = session.prepare(
            "SELECT event_ts, event_id, event_type, source_version " +
            "FROM order_events_by_order " +
            "WHERE tenant_id = ? AND order_id = ? LIMIT ?"
        );
    }
}
~~~

`PreparedStatement` có thể được dùng nhiều lần để tạo các `BoundStatement`. Không dựng CQL bằng ghép chuỗi từ tenant, orderId hay pageSize do người dùng gửi: dùng bind parameters và validation. Việc prepare bên trong **mọi request** cũng tạo overhead và có thể góp vào throttle/queue.

Với driver 4.x, các statement kiểu immutable: các setter như `setPageSize` hoặc `setConsistencyLevel` trả **statement mới**; phải giữ return value.

## 6. Đọc bất đồng bộ bằng executeAsync và thenApply

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

record OrderEvent(
    Instant at, UUID eventId, String type, long sourceVersion
) {}

final class AsyncOrderEventReader {
    private final CqlSession session;
    private final PreparedStatement select;

    AsyncOrderEventReader(CqlSession session) {
        this.session = session;
        this.select = session.prepare(
            "SELECT event_ts, event_id, event_type, source_version " +
            "FROM order_events_by_order " +
            "WHERE tenant_id = ? AND order_id = ? LIMIT ?"
        );
    }

    CompletionStage<List<OrderEvent>> latest(
        String tenantId, String orderId, int limit
    ) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }

        BoundStatement statement = select.bind(
            tenantId, orderId, limit
        ).setPageSize(100).setConsistencyLevel(
            DefaultConsistencyLevel.LOCAL_QUORUM
        );

        return session.executeAsync(statement).thenApply(page -> {
            List<OrderEvent> events = new ArrayList<>();
            for (Row row : page.currentPage()) {
                events.add(new OrderEvent(
                    row.getInstant("event_ts"),
                    row.getUuid("event_id"),
                    row.getString("event_type"),
                    row.getLong("source_version")
                ));
            }
            return List.copyOf(events);
        });
    }
}
~~~

**Vì `LIMIT ≤ 100` và page-size hint là 100**, ví dụ được thiết kế để thông thường dữ liệu nhỏ được lấy từ một trang; tuy nhiên kích thước trang là **gợi ý**, không phải bảo đảm tuyệt đối, nên với API cần đủ tất cả hàng phải kiểm tra `hasMorePages()` hoặc đặt hợp đồng chỉ xử lý một page rõ ràng.

**`LOCAL_QUORUM` ở đây chỉ là cấu hình minh họa**, không có nghĩa mọi deployment đều nên dùng. Chọn consistency theo replication factor, datacenter và yêu cầu đọc; đừng sao chép số hoặc CL mà không hiểu môi trường.

### 6.1. Không trả AsyncResultSet ra tận controller nếu không cần

Adapter nên trả DTO/domain view (`OrderEvent`) hoặc một kết quả có kiểu. `Row`, `AsyncResultSet` và `BoundStatement` thuộc tầng persistence, không nên rò sang business logic. Cách này giúp xử lý null/schema lỗi ở một nơi và bảo vệ controller khỏi phụ thuộc Cassandra Driver.

### 6.2. Đọc thiếu phiên bản không nên âm thầm thành 0

`row.getLong("source_version")` giả định cột tồn tại, đúng kiểu và non-null. Dữ liệu migration có thể thiếu giá trị. Khi version mang ý nghĩa business (so thứ tự event), mapper cần kiểm tra `row.isNull("source_version")` trước rồi trả lỗi dữ liệu lưu trữ/compatibility rõ ràng, thay vì sử dụng version 0 như thể hợp lệ.

## 7. Kết hợp các thao tác bằng CompletionStage

### 7.1. thenApply: biến đổi dữ liệu sau một I/O

~~~java
CompletionStage<Integer> eventCount =
    reader.latest("T-01", "O-1024", 20)
        .thenApply(List::size);
~~~

`thenApply` chạy function sau khi stage trước hoàn thành. Nó **không tạo một request Cassandra mới** trong ví dụ. Với phép ánh xạ nhỏ, nhanh, đây là lựa chọn gọn.

### 7.2. thenCompose: bước I/O thứ hai phụ thuộc bước đầu

~~~java
CompletionStage<String> result =
    reader.latest("T-01", "O-1024", 1)
        .thenCompose(events -> {
            if (events.isEmpty()) {
                return java.util.concurrent.CompletableFuture
                    .completedFuture("EMPTY");
            }
            return auditLookup.fetchStatusAsync(
                events.get(0).eventId()
            );
        });
~~~

`auditLookup` là **dependency minh họa** có API async `fetchStatusAsync(UUID)` cần tự định nghĩa; snippet chỉ minh họa pattern. `thenCompose` làm phẳng `CompletionStage<CompletionStage<T>>` khi việc sau **phụ thuộc kết quả trước**.

Không gọi `session.execute(... )` synchronous bên trong callback rồi nghĩ toàn chuỗi vẫn non-blocking.

### 7.3. thenCombine: hai I/O độc lập

~~~java
CompletionStage<List<OrderEvent>> a =
    reader.latest("T-01", "O-1024", 10);
CompletionStage<List<OrderEvent>> b =
    reader.latest("T-01", "O-1025", 10);

CompletionStage<Integer> combined =
    a.thenCombine(b, (left, right) -> left.size() + right.size());
~~~

Hai request **được khởi chạy trước** rồi mới combine. Nếu áp dụng công thức này trên danh sách hàng nghìn partition mà không giới hạn, application có thể tạo hàng nghìn in-flight — chính là tình huống bài này cần tránh.

### 7.4. whenComplete/handle/exceptionally không đồng nghĩa

| Phương thức | Dùng để | Chú ý |
|---|---|---|
| `thenApply` | Transform kết quả khi thành công | Exception được truyền xuống stage mới |
| `thenCompose` | Gọi async step kế tiếp có phụ thuộc | Bảo toàn chuỗi lỗi |
| `thenCombine` | Ghép hai stage độc lập | Cả hai có thể đã gửi request trước khi combine |
| `whenComplete` | Quan sát thành công/thất bại và cleanup | Không tự recovery error theo ý định |
| `handle` | Biến cả kết quả lẫn lỗi thành giá trị khác | Tránh biến timeout thành empty result |
| `exceptionally` | Recovery từ lỗi theo phân loại | Không catch-all để báo thành công giả |

Callback dùng để log hoặc metric cũng có thể ném exception. **Phải giữ và quan sát stage được trả về** từ `whenComplete`/`thenApply` nếu callback có logic có thể lỗi; đừng fire-and-forget rồi bỏ qua failure.

## 8. Driver I/O threads: tuyệt đối không gọi blocking API trong callback

Driver 4.x dùng Netty I/O threads để nhận response và hoàn thành stage. Theo tài liệu driver, **callback thường được thực thi trên thread hoàn thành stage**, có thể là driver I/O thread. Vì thế:

~~~java
// PHẢN VÍ DỤ — không sử dụng trong production.
session.executeAsync(bound).thenApply(page -> {
    // Driver có thể phát hiện và từ chối lời gọi sync này
    // vì nó có nguy cơ deadlock I/O thread.
    return session.execute(otherStatement);
});
~~~

Những việc khác cũng không nên làm trực tiếp trong callback I/O:

- `Thread.sleep` hoặc chờ `CountDownLatch.await()`.
- `CompletableFuture.join()/get()` trên một stage khác.
- Gọi JDBC blocking, HTTP client blocking hoặc filesystem I/O nặng.
- JSON serialize payload cực lớn, image processing, mã hóa nặng, nén batch lớn.
- Vòng lặp CPU dài, đồng bộ mutex có contention hoặc log synchronous quá nhiều.

Nếu mọi response handler của driver mất vài chục mili giây để xử lý CPU, các response khác phải **xếp hàng trên I/O thread** dù Cassandra đã trả nhanh. Async I/O không giải quyết tắc nghẽn này.

### 8.1. Offload xử lý CPU nặng ra executor riêng

~~~java
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;

// computeExecutor là Executor dùng chung có giới hạn và vòng đời rõ.
CompletionStage<EnrichedEvents> result =
    session.executeAsync(bound).thenApplyAsync(
        page -> expensiveMapping(page),
        computeExecutor
    );
~~~

`EnrichedEvents` và `expensiveMapping` là **kiểu/hàm minh họa**. Ý tưởng là `thenApplyAsync(..., computeExecutor)` đưa công việc CPU nặng sang **bounded executor của ứng dụng**. Không tạo `new Thread` hoặc `newCachedThreadPool` vô hạn mỗi request. Nếu executor queue tăng nhanh, đó là dấu hiệu overload khác cần backpressure.

Không tự động dùng `thenApplyAsync` cho mọi ánh xạ một vài primitive vì chuyển context cũng có overhead. Chọn theo đo đạc, độ nặng và giới hạn callback.

## 9. Phân trang bất đồng bộ với AsyncResultSet

Một khác biệt quan trọng giữa sync và async API: iterator của `ResultSet` đồng bộ có thể tự lấy các trang kế tiếp trong khi duyệt; **`AsyncResultSet.currentPage()` chỉ trả hàng của trang hiện tại** và **`fetchNextPage()`** trả một `CompletionStage<AsyncResultSet>` cho trang tiếp.

~~~mermaid
flowchart TD
    A["executeAsync(bound)"] --> P["AsyncResultSet: currentPage"]
    P --> M["Map số hàng trong trang hiện tại"]
    M --> Q{"hasMorePages và còn budget?"}
    Q -- "Không" --> R["Trả kết quả / cursor"]
    Q -- "Có" --> N["fetchNextPage()"]
    N --> P
~~~

### 9.1. Một pipeline lấy tối đa N trang

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

final class LimitedAsyncPaging {
    private final CqlSession session;

    LimitedAsyncPaging(CqlSession session) {
        this.session = session;
    }

    CompletionStage<List<String>> readEventTypes(
        BoundStatement query, int maxPages
    ) {
        if (maxPages < 1 || maxPages > 10) {
            throw new IllegalArgumentException("maxPages must be 1..10");
        }
        return session.executeAsync(query)
            .thenCompose(first -> collect(
                first, 1, maxPages, new ArrayList<>()
            ));
    }

    private CompletionStage<List<String>> collect(
        AsyncResultSet page,
        int pagesRead,
        int maxPages,
        List<String> accumulator
    ) {
        for (Row row : page.currentPage()) {
            accumulator.add(row.getString("event_type"));
        }

        if (pagesRead >= maxPages || !page.hasMorePages()) {
            return CompletableFuture.completedFuture(
                List.copyOf(accumulator)
            );
        }

        return page.fetchNextPage().thenCompose(
            next -> collect(
                next, pagesRead + 1, maxPages, accumulator
            )
        );
    }
}
~~~

Ví dụ chỉ nhằm giải thích **nối page stages mà không block thread**. Nó chưa giới hạn tổng số hàng/bytes trong mỗi page, chưa cung cấp token để tiếp tục sau trang cuối được đọc. Đối với API phục vụ người dùng, nên giới hạn đồng thời **page size, max pages, max rows, payload bytes và deadline** theo query shape.

Lưu ý `List` accumulator chỉ được mutate theo chuỗi stage của một lời gọi, không được chia sẻ giữa những request khác. Nếu mỗi callback xử lý page lớn hoặc làm việc nặng, chuyển xử lý sang bounded executor hoặc dùng cơ chế streaming có backpressure.

### 9.2. Vì sao mỗi fetchNextPage cũng tiêu tốn concurrency?

Khi gọi `fetchNextPage()`, driver tạo một yêu cầu để lấy thêm dữ liệu từ Cassandra. Nếu application đồng thời đọc 2.000 result sets và mỗi result set tự lấy trang kế, có thể có **nhiều page fetches in-flight** bên cạnh truy vấn ban đầu. Driver throttler tính cả hoạt động lấy trang; một semaphore đặt quanh **chỉ `executeAsync` lần đầu** không tự giới hạn mọi page fetch ngoài đó.

Hai chiến lược:

1. **Driver request throttler** để kiểm soát request trong cả session, bao gồm page fetch theo semantics driver.
2. **Application-level budget** cho toàn bộ logical operation (giữ một permit đến khi API hoàn thành tất cả trang cần thiết), kết hợp giới hạn kích thước trang/số trang.

Nếu chọn giữ permit cho toàn logical query, không giải phóng sau trang đầu rồi xem API đã xong; completion phải tương ứng với toàn bộ workflow mà permit bảo vệ.

### 9.3. Paging state là cursor opaque

`AsyncResultSet` và execution information của driver hỗ trợ lấy trạng thái phân trang theo contract. Với API client có nút "Next":

- Lưu/biểu diễn **paging state opaque**, không sửa bytes.
- Ràng buộc token với CQL, params, tenant, user authorization, page size và schema/query version.
- Giới hạn thời gian sống; xử lý token không hợp lệ/đổi schema.
- Không chia sẻ cursor tenant A để truy vấn dữ liệu tenant B.
- Paging không cung cấp **snapshot bất biến** khi dữ liệu được ghi/xóa trong lúc client duyệt nhiều trang.

Đừng dùng một token paging của query `WHERE tenant_id=? AND order_id=?` cho một query shape khác. Cassandra không hỗ trợ offset pagination rẻ kiểu `OFFSET 100000` trên dữ liệu phân tán; giới hạn fan-out là quyết định kiến trúc.

## 10. Tại sao ứng dụng cần giới hạn số request in-flight?

Giả sử server Cassandra xử lý tốt 200 request song song từ một service instance. Nếu application khởi phát 20.000 stage cùng lúc, chúng không biến mất chỉ vì thread HTTP đã được trả lại:

- Mỗi request giữ metadata, callback, bound values và kết quả tương lai trong JVM.
- Driver có thể phải queue, tìm stream IDs và kết nối còn chỗ.
- Cassandra coordinator/replicas phải thực hiện nhiều phép đọc/ghi.
- Khi latency tăng, request tồn đọng lâu hơn, tăng heap và số lượng timeouts.
- Request timeout ở hàng đợi có thể xảy ra trước khi Cassandra kịp nhận lệnh.

**Giới hạn in-flight là bảo vệ cả client và Cassandra**, không phải thủ thuật để che latency. Nếu bị vượt, cần **backpressure hoặc fail fast** thay vì tạo hàng đợi vô hạn.

### 10.1. Phân biệt giới hạn theo tầng

| Tầng | Giới hạn nên đặt | Nếu vượt |
|---|---|---|
| HTTP/API | Concurrent requests, body/page limits, tenant quotas | 429/503 hoặc trì hoãn hữu hạn |
| Application use case | Số logical Cassandra workflows đồng thời | Reject/fail fast hoặc bounded queue |
| Driver session throttler | Số request driver được thực thi đồng thời, queue size | Queue/throttling exception |
| Driver connection pool | Số connection và stream IDs/requests trên mỗi connection | Busy connection / node error |
| Cassandra cluster | CPU, memory, disk, compaction, coordinator capacity | Overload/timeouts/tail latency |
| Projection consumer | Event inflight, max retry, pending backlog | Lag/đợi/rebalance/DLQ |

Nhiều tầng giới hạn là bình thường, nhưng các con số phải **được phối hợp**. Nếu application cho phép 10.000 request mà driver throttler có queue 10.000, lỗi có thể bị dồn thành latency dài trước khi HTTP deadline hết.

## 11. Ước lượng ban đầu bằng Little's law và tải thực

Công thức hữu ích:

\[
L = \lambda W
\]

Trong đó:

- `L`: số lượng công việc trung bình đang ở trong hệ thống được đo.
- `λ`: tốc độ đến/hoàn thành trong trạng thái ổn định (operations/s).
- `W`: thời gian trung bình trong hệ (s), **bao gồm phần đang chờ** nếu ranh giới đo bao gồm queue.

Ví dụ **giả định**:

| Khối lượng | Mean latency quan sát | Số in-flight trung bình ước lượng |
|---|---:|---:|
| 1.000 ops/s | 10 ms | 10 |
| 1.000 ops/s | 50 ms | 50 |
| 1.000 ops/s | 200 ms | 200 |
| 2.000 ops/s | 200 ms | 400 |

**Không lấy L làm max concurrency cố định ngay.** Dữ liệu burst, p99, số trang, retries, speculative executions, không đồng nhất theo tenant và một số hot partition có thể khiến mức in-flight thực cao hơn rất nhiều so với trung bình.

### 11.1. Quy trình chọn ngưỡng đầu tiên

1. Chọn SLO cho **end-to-end** latency, không chỉ thời gian server xử lý một CQL.
2. Đo throughput bền, mean/p95/p99 và số requests in-flight hiện tại.
3. Chạy bài thử tải tăng dần với phân bố tenant/partition/key đại diện.
4. Tìm vùng mà tăng concurrency **không còn tăng throughput hữu ích** nhưng p99/timeouts tăng.
5. Chọn max concurrent requests thấp hơn vùng sụp đổ, với headroom và điều chỉnh theo số instance.
6. Chọn **queue size nhỏ có hạn** theo deadline; queue dài có thể khiến toàn bộ lời gọi hết thời gian trước khi tới Cassandra.
7. Đo lại sau thay đổi query, page size, driver pooling hoặc topology cluster.

**Ví dụ:** nếu có 10 Java instances và mỗi instance cho phép 300 driver requests, tổng hệ có thể phát sinh hàng nghìn requests đồng thời, chưa tính những client khác vào cùng cluster. Không tune một instance độc lập rồi bỏ qua hệ thống nhiều service.

## 12. Semaphore tryAcquire: giới hạn ngay tại tầng ứng dụng

Một lựa chọn đơn giản, dễ hiểu là **fail fast** khi không còn permit. Không gọi `Semaphore.acquire()` trên event loop/driver callback, vì nó **block thread**.

~~~java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;

final class AsyncAdmissionGate {
    private final Semaphore permits;

    AsyncAdmissionGate(int maxConcurrent) {
        if (maxConcurrent < 1) {
            throw new IllegalArgumentException("maxConcurrent must be > 0");
        }
        this.permits = new Semaphore(maxConcurrent);
    }

    <T> CompletionStage<T> admit(
        Supplier<? extends CompletionStage<T>> operation
    ) {
        if (!permits.tryAcquire()) {
            return CompletableFuture.failedFuture(
                new RejectedExecutionException("Cassandra busy")
            );
        }

        try {
            CompletionStage<T> stage =
                Objects.requireNonNull(operation.get());
            return stage.whenComplete(
                (result, failure) -> permits.release()
            );
        } catch (Throwable failure) {
            permits.release();
            return CompletableFuture.failedFuture(failure);
        }
    }

    int availablePermits() {
        return permits.availablePermits();
    }
}
~~~

### 12.1. Sử dụng gate

~~~java
AsyncAdmissionGate gate = new AsyncAdmissionGate(80);

CompletionStage<List<OrderEvent>> result = gate.admit(
    () -> reader.latest("T-01", "O-1024", 20)
);
~~~

**Điểm quan trọng:**

- `tryAcquire()` không block; nếu hết permit, stage được hoàn thành lỗi **RejectedExecutionException** ngay.
- Permit được giữ từ khi bắt đầu thao tác cho đến khi **stage operation đó hoàn thành**, dù thành công hay exception.
- Nếu supplier ném exception trước khi trả stage, `catch` giải phóng permit.
- Ví dụ chỉ bảo vệ phạm vi **một instance Java** và một nhóm operation đi qua gate; các nơi gọi driver trực tiếp vẫn có thể vượt giới hạn.
- Một permit là **một logical workflow**. Nếu supplier gọi đến hết 10 trang rồi mới trả stage cuối, permit bảo vệ cả workflow; nếu supplier chỉ trả kết quả của trang đầu, phần tiếp theo không còn nằm trong phạm vi đó.
- `CompletionStage` không phải cơ chế hủy toàn bộ I/O. **Cancel stage được trả cho client không bảo đảm request đã gửi bị dừng trên server ngay**; cần thử và theo dõi lifecycle thật để tránh giữ quá nhiều công việc sau HTTP disconnect.

Đoạn code thể hiện mô hình đơn giản khi stage của operation cuối cùng sẽ hoàn thành. Trong production cần lifecycle/shutdown, metric permits/inflight và bảo vệ fairness/cancellation/độ trễ theo thực tế.

### 12.2. Vì sao fail fast có thể tốt hơn queue vô hạn?

Một API p99 mục tiêu 200 ms mà driver queue trung bình 500 ms sẽ trả timeout dù command có thể chạy rất nhanh sau khi được gửi. Nếu queue tăng, **thất bại sớm** có thể tốt hơn việc để người dùng chờ rồi chắc chắn hết hạn. Tùy contract:

- **429 Too Many Requests** cho quota/limit của client/tenant.
- **503 Service Unavailable** khi backend quá tải, có retry guidance hợp lý.
- **202 Accepted** khi command được **ghi bền vào hàng đợi** và xử lý sau; đừng trả 202 chỉ vì giữ một `CompletableFuture` trong RAM.

Không dùng retry vô hạn từ client sau 429/503; nên có backoff, jitter, deadline và quota chống retry storm.

### 12.3. Đếm concurrency bằng Semaphore khác ThreadPool size

Một thread có thể gửi nhiều async requests và không block chờ. Giới hạn pool 20 thread **không tự giới hạn** Cassandra concurrency ở 20 nếu mỗi task gửi 500 stage. Semaphore/throttler **đếm công việc chưa hoàn tất**, không đếm số Java threads.

## 13. Request throttler có sẵn trong Java Driver 4.x

Apache Cassandra Java Driver 4.x hỗ trợ **request throttling** ở session. Mặc định thường là **PassThroughRequestThrottler** (không throttle request), có lựa chọn **ConcurrencyLimitingRequestThrottler** hoặc rate-based throttler.

Ví dụ cấu hình `application.conf` / HOCON cho **driver 4.18.x**:

~~~hocon
datastax-java-driver {
  basic.request {
    timeout = 2 seconds
    page-size = 100
  }

  advanced.throttler {
    class = ConcurrencyLimitingRequestThrottler
    max-concurrent-requests = 300
    max-queue-size = 100
  }
}
~~~

**300 và 100 là số giả định để học, không phải default/khuyến nghị production.** Cần chọn bằng đo đạc như phần 11. Nếu vượt 300 active requests, một request có thể được **xếp hàng**; nếu queue cũng đã đầy, driver trả **RequestThrottlingException**. Hàng đợi không được tăng vô hạn.

### 13.1. Timeout bao gồm cả thời gian chờ trong throttler

Thời gian chờ trong throttling queue **nằm trong request timeout** của driver. Một request có thể hết hạn trước khi được gửi tới Cassandra. Vì vậy chỉ nhìn server query latency thấp là chưa đủ để giải thích API p99 cao.

~~~text
Client starts executeAsync()
  -> wait throttler queue
  -> obtain stream ID / send CQL
  -> wait coordinator/replicas
  -> decode response
  -> complete stage
~~~

Khi xảy ra timeout, phải phân biệt bằng telemetry nếu có: **timeout khi còn queue**, timeout sau khi đã gửi, lỗi coordinator hay lỗi trong callback mapping. Với một lệnh ghi, sau khi đã gửi mà phản hồi bị mất thì outcome có thể **chưa rõ**; không tự retry side effect.

### 13.2. Các hoạt động nào bị throttler tính?

Request throttler không chỉ tính `session.executeAsync` lần đầu mà còn có thể tính:

- Prepare / reprepare statement theo driver.
- Fetch page kế tiếp.
- Các yêu cầu lấy query trace.

Do đó, giới hạn session-wide bảo vệ nhiều loại request mà một semaphore ở adapter có thể bỏ sót. Nhưng driver throttler **không biết quyền tenant hoặc ưu tiên nghiệp vụ**; application nên có quota/giới hạn theo use case trước khi tới driver.

### 13.3. Rate limiter khác concurrency limiter

Driver còn có `RateLimitingRequestThrottler` với giới hạn số request **bắt đầu mỗi giây** và hàng đợi hữu hạn.

~~~hocon
datastax-java-driver {
  advanced.throttler {
    class = RateLimitingRequestThrottler
    max-requests-per-second = 1500
    max-queue-size = 200
    drain-interval = 1 millisecond
  }
}
~~~

Không bật đồng thời hai implementation trong cùng một thuộc tính `class` như thể chúng tự chain. Chọn một cơ chế driver phù hợp hoặc phối hợp driver concurrency limit với **rate/quota ở tầng application/gateway**. Khi latency tăng mà RPS không đổi, concurrency có thể tăng rất nhanh — vì vậy chỉ giới hạn RPS **không bảo đảm giới hạn in-flight**.

## 14. Connection pool, stream IDs và BusyConnectionException

Cassandra native protocol cho phép nhiều request in-flight trên một connection thông qua **stream IDs**. Số stream IDs khả dụng không vô hạn; nó phụ thuộc protocol, số connection/node, cấu hình pool và giới hạn request trên connection.

Driver có những lựa chọn như:

- `advanced.connection.pool.local.size` và các cấu hình pool tương ứng.
- `advanced.connection.max-requests-per-connection`.
- Chọn coordinator/token-aware routing, số node kết nối, replica placement.
- Retry/speculative execution có thể tạo thêm attempt/request so với số logical operation trên API.

**Nếu driver hết stream IDs trước khi throttler chặn**, request có thể lỗi `BusyConnectionException` (thường được bọc trong `AllNodesFailedException` với thông tin theo node), dù bạn nghĩ đã cấu hình concurrency limit.

### 14.1. Một cây phân tích lỗi pool

~~~mermaid
flowchart TD
    A["Async request thất bại"] --> B{"RequestThrottlingException?"}
    B -- "Có" --> C["Session quá ngưỡng hoặc queue đầy"]
    B -- "Không" --> D{"AllNodesFailed / BusyConnection?"}
    D -- "Có" --> E["Kiểm tra pool.available-streams, retries, node health"]
    D -- "Không" --> F{"Timeout / unavailable / codec / app callback?"}
    F -- "Có" --> G["Phân loại theo nguyên nhân và outcome"]
    C --> H["Giới hạn admission, tuning có số đo"]
    E --> H
    G --> H
~~~

**Không lập tức tăng max connections hay max requests lên mức cực lớn.** Tăng in-flight capacity có thể chỉ chuyển bottleneck sang Cassandra coordinator. Đồng thời phải xét cluster size, partition hot spots, CPU, compaction và tài nguyên mạng.

### 14.2. Metric driver cần quan sát

Các tên có thật trong tài liệu driver gồm **`throttling.delay`**, **`throttling.queue-size`**, **`throttling.errors`** và **`pool.available-streams`**. Bạn cần bật metrics theo API của bản driver và exporter đang dùng.

Một triển khai có queue-size thường xuyên gần max và `pool.available-streams` vẫn dư có thể do throttler quá chặt hoặc workload vượt ngân sách. Ngược lại, `available-streams` tiệm cận 0 nhưng throttling queue trống gợi ý pooling/limit bị phối hợp sai hoặc retry/speculative execution tạo tải ẩn.

## 15. Bounded fan-out: lấy nhiều partition nhưng không gửi tất cả cùng lúc

Giả sử giao diện cần ghép timeline của 300 đơn. Nếu làm:

~~~java
// PHẢN VÍ DỤ: list có thể chứa hàng nghìn order IDs.
List<CompletionStage<List<OrderEvent>>> stages =
    orderIds.stream()
        .map(id -> reader.latest(tenantId, id, 20))
        .toList();
~~~

Mỗi `map` **khởi chạy một query**. Dù cuối cùng gọi `allOf` để đợi, việc chờ **không giới hạn** số request đã được gửi. Đây là unbounded fan-out.

### 15.1. Chạy theo từng batch hữu hạn, nối các wave

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

final class BoundedTimelineFanout {
    private final AsyncOrderEventReader reader;

    BoundedTimelineFanout(AsyncOrderEventReader reader) {
        this.reader = reader;
    }

    CompletionStage<Void> processInWaves(
        String tenantId,
        List<String> orderIds,
        int from
    ) {
        if (from >= orderIds.size()) {
            return CompletableFuture.completedFuture(null);
        }

        int until = Math.min(from + 8, orderIds.size());
        CompletableFuture<?>[] wave = new CompletableFuture<?>[
            until - from
        ];

        for (int i = from; i < until; i++) {
            wave[i - from] = reader
                .latest(tenantId, orderIds.get(i), 20)
                .toCompletableFuture();
        }

        return CompletableFuture.allOf(wave)
            .thenCompose(ignored -> processInWaves(
                tenantId, orderIds, until
            ));
    }
}
~~~

**Giới hạn:** tối đa **8 logical queries** được khởi phát mỗi wave từ lần gọi này; sau khi cả wave hoàn thành mới chạy wave tiếp. Đây là ví dụ minh họa bounded fan-out, **không phải thuật toán tối ưu cho mọi workload**:

- Nếu một query trong wave lỗi, `allOf` hoàn thành lỗi; những query khác đã gửi **vẫn có thể tiếp tục**.
- Wave đợi kết quả chậm nhất; một **windowed scheduler** có thể đạt throughput tốt hơn nếu có yêu cầu và test phức tạp hơn.
- Không tự tăng concurrency nếu mỗi logical query đọc tiếp nhiều trang.
- Không đủ khi **100 HTTP requests cùng gọi method này**; cần thêm **admission gate session/use case** để giới hạn tổng.
- Mẫu không trả nội dung merge; hệ thật phải định nghĩa thứ tự, partial failure, deadline và giới hạn memory.

### 15.2. Một partition tốt hơn 100 partitions

Nếu truy vấn thường xuyên cần “20 sự kiện mới nhất của mọi đơn của khách C-71”, đừng mặc định gửi 100 request theo từng order rồi merge. Có thể phù hợp hơn khi tạo **read table Cassandra theo (tenant_id,customer_id,bucket)** với clustering order theo thời gian. Bounded fan-out là biện pháp bảo vệ khi cần truy cập nhiều partition, **không thay thế data model phục vụ query**.

## 16. Batch CQL không phải công cụ giảm số request tùy ý

Trong Cassandra, `BEGIN BATCH ... APPLY BATCH` có semantics/chi phí khác “gom nhiều request để nhanh hơn”. Một **logged batch trên nhiều partition** có thể tăng coordinator overhead và không tự biến một bulk import thành đường ghi có throughput cao nhất. Unlogged batch cũng không có nghĩa là an toàn xuyên partition hoặc miễn phí.

**Phân biệt:**

- **Bounded parallel prepared writes:** nhiều request độc lập với giới hạn concurrency, có thể đạt throughput tốt khi partition phân bố đều.
- **CQL batch:** phù hợp trong các tình huống nghiệp vụ/partition có nguyên tắc rõ, không chọn chỉ để “giảm round trip”.
- **Client-side chunking:** gom task thành những wave hữu hạn, mỗi statement vẫn là lệnh riêng.
- **Atomic conditional update (LWT):** bảo vệ điều kiện cụ thể, thường có chi phí phối hợp; không tự bằng batch.

Nếu mỗi request chỉ cập nhật một hàng theo primary key và không cần ràng buộc cross-row, **prepared async writes với bounded in-flight** thường là cơ sở dễ kiểm soát hơn một giant batch.

## 17. Ghi bất đồng bộ, sự kiện ổn định và idempotency

Trong hệ thống nhận event qua outbox, Cassandra thường được dùng để lưu timeline. Một lệnh ghi có thể chạy bất đồng bộ:

~~~sql
INSERT INTO order_events_by_order
    (tenant_id, order_id, event_ts, event_id, event_type, source_version)
VALUES (?, ?, ?, ?, ?, ?);
~~~

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

final class AsyncOrderEventWriter {
    private final CqlSession session;
    private final PreparedStatement insert;

    AsyncOrderEventWriter(CqlSession session) {
        this.session = session;
        this.insert = session.prepare(
            "INSERT INTO order_events_by_order " +
            "(tenant_id,order_id,event_ts,event_id,event_type,source_version) " +
            "VALUES (?,?,?,?,?,?)"
        );
    }

    CompletionStage<Void> append(
        String tenantId, String orderId, Instant eventTime,
        UUID eventId, String eventType, long sourceVersion
    ) {
        BoundStatement bound = insert.bind(
            tenantId, orderId, eventTime, eventId,
            eventType, sourceVersion
        ).setIdempotent(true);

        return session.executeAsync(bound)
            .thenApply(ignored -> null);
    }
}
~~~

`setIdempotent(true)` là **khai báo cho driver về đặc tính của statement**, có thể ảnh hưởng retry/speculative execution theo policy. Nó **không biến một command không an toàn thành idempotent**. Chỉ đánh dấu như vậy khi:

- Cùng sự kiện luôn dùng **cùng full primary key** qua retry: tenant, order, eventTime, eventId.
- Payload và các giá trị quan trọng **không thay đổi** giữa lần đầu/lần gửi lại.
- Quy tắc CQL write timestamps, TTL và xung đột được đánh giá trong context thật.
- Việc gửi lại không tạo side effect độc lập như trừ tiền, gửi email hoặc tạo UUID mới.
- Nếu có writer khác cạnh tranh trên cùng hàng với dữ liệu khác, **upsert đơn thuần không đảm bảo đúng business semantics**.

Nếu mỗi retry tạo một UUID hoặc `Instant.now()` mới, Cassandra sẽ thấy **một full primary key khác**, có thể sinh hai hàng trong timeline. Với event-driven projections, dùng event ID/time được tạo từ nguồn, giữ nguyên qua mọi attempt.

### 17.1. Có thể retry ngay sau timeout không?

Một timeout có thể xảy ra **trước khi lệnh được gửi**, trong lúc coordinator xử lý, hoặc **sau khi server đã áp dụng nhưng ACK bị mất**. Caller không luôn biết chính xác giai đoạn đó. Phải phân loại **UNKNOWN_OUTCOME** khi cần.

Với timeline event được thiết kế idempotent theo full key, retry bounded có thể chấp nhận, nhưng nên đối soát/kiểm tra payload khi xung đột và theo dõi số lần phát lại. Với `counter increment`, LWT có side effect hoặc thanh toán ở nguồn khác, **không mù quáng retry**.

### 17.2. Async không miễn phí về consistency

`CompletionStage<Void>` hoàn thành thành công cho một lệnh insert chỉ phản ánh **mức xác nhận** theo consistency/write policy đã được cấu hình. Nó không chứng minh các projection khác đã cập nhật hoặc mọi replica luôn lập tức trả cùng dữ liệu. Chọn write/read CL theo replication factor, datacenter và SLO; không lấy `LOCAL_QUORUM` trong ví dụ làm quy tắc chung cho mọi cluster.

## 18. LWT bất đồng bộ: phân biệt condition-not-met với exception

Nếu muốn ghi một locator theo event ID chỉ khi chưa tồn tại:

~~~sql
INSERT INTO event_locator_by_id
    (tenant_id, event_id, order_id, event_ts)
VALUES (?, ?, ?, ?)
IF NOT EXISTS;
~~~

Với LWT, kết quả **`[applied]=false`** nghĩa điều kiện chưa đạt; đó không phải timeout/exception từ driver.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

final class AsyncEventReservation {
    private final CqlSession session;
    private final PreparedStatement reserve;

    AsyncEventReservation(CqlSession session) {
        this.session = session;
        this.reserve = session.prepare(
            "INSERT INTO event_locator_by_id " +
            "(tenant_id,event_id,order_id,event_ts) " +
            "VALUES (?,?,?,?) IF NOT EXISTS"
        );
    }

    CompletionStage<Boolean> reserve(
        String tenantId, UUID eventId,
        String orderId, Instant at
    ) {
        return session.executeAsync(
            reserve.bind(tenantId, eventId, orderId, at)
        ).thenApply(page -> page.wasApplied());
    }
}
~~~

**Hợp đồng kết quả:** `true` = điều kiện được áp dụng; `false` = đã có hàng hoặc điều kiện không thỏa. Lỗi kết nối/timeout được truyền thành **stage thất bại**, không trả `false`. Bảng và câu CQL chỉ là ví dụ; cần tạo DDL tương ứng và đánh giá chi phí LWT ở workload thật. Không dùng `IF NOT EXISTS` trên mọi insert nhằm “cho chắc”, vì LWT có chi phí đồng bộ/coordination.

### 18.1. LWT bị timeout sau commit

Nếu lần đầu áp dụng thành công nhưng response mất, retry có thể trả `wasApplied=false` vì hàng đã tồn tại — **không có nghĩa writer khác chắc chắn đã thắng**. Dùng eventId/commandId và payload để phân biệt idempotent replay với dữ liệu khác.

## 19. Timeout, deadline và cancellation

Không nên chỉ đặt một timeout ở một tầng. Có ít nhất:

| Loại thời hạn | Phạm vi | Điều quan trọng |
|---|---|---|
| HTTP request deadline | Người dùng chờ một response | Có thể hết hạn trước hoặc sau khi Cassandra xử lý |
| Application queue budget | Đợi admission/tenant quota | Queue dài gây timeout trước khi gửi CQL |
| Driver request timeout | Driver xử lý, bao gồm thời gian chờ throttler và retry theo hợp đồng version | Không chứng minh lệnh ghi chưa đến server |
| Cassandra coordinator timeout | Phản hồi/quorum/đường thực thi trong cluster | Không đồng nghĩa client cancellation |
| Stream/consumer deadline | Xử lý một event và ACK | Cần retry/backoff và idempotency |

Ví dụ cấu hình:

~~~hocon
datastax-java-driver {
  basic.request.timeout = 2 seconds
}
~~~

Với từng statement, driver 4.x cũng cho phép đặt timeout tường minh thông qua API statement phù hợp. **Đừng đặt HTTP deadline 150 ms nhưng driver timeout 10 giây và tạo 20.000 tasks không thể phục hồi**, vì các tác vụ có thể tiếp tục chiếm tài nguyên dù client đã ngừng đợi.

### 19.1. Hủy future không đồng nghĩa đã dừng thao tác database

Một số framework hủy subscription hoặc future khi HTTP client disconnect. Tuy nhiên **cancellation của `CompletableFuture`/Reactor publisher không chứng minh Cassandra đã ngừng xử lý request**. Request có thể đã được gửi, thậm chí đã ghi thành công.

Thiết kế permit/metrics phải không báo “đã hết in-flight” chỉ vì HTTP layer trả timeout trong khi driver vẫn còn công việc. Trong mẫu `AsyncAdmissionGate` trước đó, permit được trả khi **stage gốc của operation hoàn thành**; nếu application dùng timeout wrapper để tự hoàn tất sớm stage, phải phân biệt “caller xong” với “driver request xong”, tránh giải phóng permit quá sớm.

### 19.2. Không dùng delay rồi retry không có giới hạn

~~~text
Client timeout → retry ngay → timeout
                      ↘ thêm retry → queue tăng
                                          ↘ p99 tăng
                                              ↘ nhiều timeout hơn
~~~

Mỗi retry cần:

- Có **ngữ nghĩa idempotent** thực tế.
- Có **retry budget** theo request và theo toàn service.
- Tôn trọng deadline còn lại; không retry khi chắc chắn không đủ thời gian.
- Có backoff/jitter nếu chính sách cho phép.
- Không tự hạ consistency level để “chạy cho được” khi nghiệp vụ yêu cầu xác nhận mạnh.
- Quan sát số attempt, candidate coordinator và queue depth.

## 20. Speculative execution: giảm tail latency nhưng có thể nhân tải

Cassandra Java Driver hỗ trợ speculative execution theo cấu hình phù hợp. Ý tưởng: khi một request đọc chậm, driver có thể gửi **attempt bổ sung** tới node khác để rút ngắn tail latency. Nhưng mỗi attempt có thể tiêu thụ stream ID, bandwidth, coordinator/replica work.

**Không tự bật speculative execution cho mọi write**:

- Đánh dấu `isIdempotent` đúng khi và chỉ khi lệnh thực sự cho phép replay.
- Đo trước/sau p99, throughput, retries, available streams và số attempts.
- Khi cluster quá tải, speculative execution có thể **đổ thêm dầu vào lửa**.
- Với hot partition, nhiều attempt vẫn phải tranh cùng replica set; không chữa được partition key không phù hợp.
- Một request logic có thể dẫn tới **nhiều network attempts**, nên sizing throttler/connection pool cần headroom.

**Nền tảng:** giảm chi phí của query và giới hạn concurrency trước, rồi mới đánh giá speculative execution như một chiến thuật tail-latency có kiểm soát.

## 21. Phân loại lỗi và truyền lỗi qua CompletionStage

Async API trả **kết quả tương lai hoặc lỗi tương lai**. Một exception có thể xuất hiện trực tiếp khi tạo statement hoặc nằm trong stage đã hoàn thành thất bại.

| Kết quả / tín hiệu | Diễn giải | Hướng xử lý |
|---|---|---|
| `AsyncResultSet` có 0 hàng | Query hợp lệ, không có hàng theo read policy | Có thể là EMPTY/NOT_FOUND, xét projection lag |
| `RequestThrottlingException` | Driver đang quá ngưỡng/queue đầy | OVERLOADED, bounded retry hoặc báo 429/503 |
| `AllNodesFailedException`, lỗi `BusyConnectionException` bên trong | Không có node/stream capacity phù hợp | Kiểm tra pool, node health, config |
| `QueryTimeoutException` hoặc timeout tương ứng | Không có kết quả trong thời hạn | Với write có thể UNKNOWN_OUTCOME |
| `UnavailableException` hoặc lỗi consistency | Không đạt điều kiện replica/CL phù hợp | STORE_UNAVAILABLE/consistency failure |
| `CodecException`/decode failure | Sai kiểu CQL hoặc codec | INVALID_STORED_DATA/INTEGRATION_ERROR |
| LWT `wasApplied() == false` | CQL condition không được áp dụng | CONDITION_NOT_MET, không phải exception |
| `CompletionException` | Wrapper do stage composition/`join` | Đọc nguyên nhân gốc trước khi phân loại |
| `RejectedExecutionException` từ application gate | Không còn permit ở use case | OVERLOADED trước driver |

**Tên class exception cụ thể có thể khác theo version/path của driver.** Không xây một `catch(Exception) -> null` cho tất cả trường hợp; dùng domain outcome hoặc exception mapping có phân loại, log có redaction và correlation ID.

### 21.1. Phân loại CompletionException có kiểm soát

~~~java
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;

static Throwable rootCause(Throwable error) {
    Throwable current = error;
    while ((current instanceof CompletionException ||
            current instanceof ExecutionException) &&
           current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
~~~

Đây là **utility method cần đặt trong class**. Không dùng nó để tùy tiện hiển thị thông điệp raw cho HTTP client vì lỗi driver có thể chứa IP/host, query, binding hoặc data nhạy cảm. Trả code có kiểu cho client và lưu dữ liệu chẩn đoán trong log được kiểm soát.

### 21.2. Một lỗi async không được “mất tích”

~~~java
// PHẢN VÍ DỤ: không giữ stage và không xử lý lỗi.
session.executeAsync(bound).thenAccept(page -> {
    publishToMonitoring(page);
});
~~~

`publishToMonitoring` là hàm minh họa; nếu stage trước lỗi, callback có thể không chạy, và nếu callback tự ném lỗi, **stage trả về** có thể hoàn thành thất bại mà không ai quan sát.

Nên trả stage về caller hoặc gắn handler cuối có theo dõi:

~~~java
return session.executeAsync(bound)
    .thenApply(page -> mapSmallPage(page))
    .whenComplete((value, error) -> {
        if (error != null) {
            recordFailure(rootCause(error));
        }
    });
~~~

`mapSmallPage`, `recordFailure` là các method tại adapter, phải có implementation thật. Handler quan sát nên nhanh và không block I/O thread. Khi task fire-and-forget đã được chấp nhận, cần **ownership và một nơi giữ/đếm/đóng lifecycle stage**, không bỏ mặc lỗi.

## 22. Tích hợp với Reactor/WebFlux có backpressure ở tầng gọi

Nếu ứng dụng dùng Reactor, có thể chuyển `CompletionStage` sang `Mono` **một cách lazy**:

~~~java
import reactor.core.publisher.Mono;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;

Mono<AsyncResultSet> pageMono = Mono.defer(
    () -> Mono.fromCompletionStage(
        session.executeAsync(bound)
    )
);
~~~

`Mono.defer` hoãn lời gọi `executeAsync` tới thời điểm subscription. Nếu tạo stage **trước** `Mono` trong mỗi request rồi ghép `Mono.just(stage)`, Cassandra I/O đã khởi phát dù chưa có subscriber.

### 22.1. flatMap(..., concurrency) để giới hạn fan-out

~~~java
import reactor.core.publisher.Flux;

Flux<OrderEvent> events = Flux.fromIterable(orderIds)
    .flatMap(
        id -> Mono.defer(() ->
            Mono.fromCompletionStage(
                reader.latest(tenantId, id, 20)
            )
        ).flatMapMany(Flux::fromIterable),
        8 // Tối đa khoảng 8 inner publishers hoạt động cùng lúc
    );
~~~

`flatMap` với tham số concurrency giúp giới hạn số inner publishers đang được subscribe từ **một dòng Flux này**, nhưng:

- Nếu 100 request cùng chạy Flux, tổng số in-flight vẫn có thể lớn.
- Một inner publisher có thể tự tạo nhiều Cassandra requests/pages.
- `flatMap` có thể làm **thứ tự kết quả khác thứ tự ID đầu vào**. Nếu cần thứ tự xác định, cân nhắc `concatMap`, `flatMapSequential` hoặc sort/merge theo quy tắc có đo đạc.
- Khi subscriber cancel, underlying Cassandra operation không nhất thiết dừng tức thì.
- Đừng dùng `block()` trên WebFlux event loop.

### 22.2. Reactive Streams khác CompletionStage về demand

`CompletionStage<T>` đại diện một kết quả tương lai, **không có giao thức `request(n)`** để áp backpressure cho nhiều phần tử. `Flux<T>`/Reactive Streams có demand và operator để giới hạn concurrency/prefetch, nhưng **không tự biến database driver thành một stream vô hạn được điều tiết hoàn hảo**. Nếu gọi `fetchNextPage` quá nhanh trong operator tự viết, vẫn có thể đẩy nhiều requests vào driver.

Cassandra Java Driver có reactive support trong những phiên bản phù hợp. Khi chọn API đó, kiểm tra contract về demand, paging và execution context; không trộn sync iterator vào reactive flow.

## 23. Backpressure cho consumer sự kiện và nhiều kho dữ liệu

Giả sử một consumer đọc outbox từ MongoDB, viết Cassandra timeline, cập nhật Redis summary và Neo4j projection. Một đợt replay 1 triệu event có thể tạo nhiều Cassandra inserts nếu consumer không tự hạn chế.

~~~mermaid
flowchart LR
    Q["Broker / Outbox events"] --> A["Consumer admission / bounded queue"]
    A --> C["Cassandra executeAsync, max in-flight"]
    C --> O["ACK event sau hiệu ứng được xác nhận"]
    O --> Q
    C --> R["Metrics + retry/unknown outcome"]
    R --> D["Reconciliation/DLQ theo policy"]
~~~

**Thiết kế cần có:**

1. Định nghĩa event ID và full Cassandra primary key ổn định qua retry.
2. Giới hạn **in-flight writes** theo mỗi instance lẫn toàn group (qua partition assignment/concurrency).
3. Chỉ ACK source event sau khi hiệu ứng cần thiết đã được xác nhận theo contract; ACK không tự có transaction xuyên nguồn và Cassandra.
4. Khi Cassandra chậm, **pause/giảm poll/prefetch** để event tồn tại ở broker/outbox thay vì chất vô hạn trong RAM.
5. Nếu event bị redeliver sau consumer crash, ghi lại bằng khóa ổn định/idempotent hoặc đối soát.
6. Với poison event (schema sai, ID thiếu), dùng quarantine/DLQ có theo dõi, không retry vô hạn.

**Chống cập nhật sai thứ tự:** nếu Cassandra là event timeline, có thể giữ nhiều event duy nhất theo event ID; nếu một bảng khác lưu **latest status**, nó cần guard theo `aggregateVersion` và nguồn có thẩm quyền. Một "last write wins" dựa trên thời điểm xử lý consumer có thể khiến event v7 đến muộn ghi đè v8.

## 24. Quan sát workload và đặt alarm trước khi sự cố

Một dashboard có ích gồm **cả metric của ứng dụng, driver và cluster**, không chỉ tổng số async stages.

| Metric đề xuất | Đọc thế nào |
|---|---|
| `app_cassandra_admitted_inflight` | Số logical workflows đang giữ permit |
| `app_cassandra_admission_rejected_total` | Tần suất fail-fast/quota |
| `cassandra_request_p50/p95/p99` | Latency của driver request theo query shape |
| `http_request_p95/p99` | Latency end-to-end, gồm admission/mapping |
| `throttling.delay` | Thời gian chờ throttler của driver |
| `throttling.queue-size` | Độ dài queue driver hiện tại |
| `throttling.errors` | Số request bị throttler từ chối |
| `pool.available-streams` | Stream IDs khả dụng theo node/connection metrics |
| `retry_attempts_total` | Tổng attempts, phân theo operation/idempotent |
| `speculative_attempts_total` | Cảnh báo tải tăng từ speculative execution |
| `paging_fetch_total` | Nhiều page fetch không được dự kiến |
| `consumer_pending_or_lag` | Event bị dồn do Cassandra chậm |
| `cassandra_timeout_total` | Phân biệt timeouts theo read/write/CL |
| `cassandra_hot_partition_signal` | Tìm partition có latency/tải bất thường |

Tên `app_...` là **metric đề xuất do ứng dụng tự định nghĩa**; `throttling.*` và `pool.available-streams` tương ứng với tên trong tài liệu driver. Tên exported thật tùy tích hợp Micrometer/Prometheus.

### 24.1. Ba hình dạng sự cố thường gặp

**A. Queue dài, pool còn stream IDs:** throttler/admission quá chặt so với query throughput hoặc workload đến vượt ngân sách. Đánh giá SLO/cluster capacity; không tăng ngưỡng một cách cảm tính.

**B. Pool.available-streams gần 0, throttler queue không tăng:** stream IDs/connection capacity là giới hạn trước, hoặc speculative/retries nhân attempts. Kiểm tra pooling và giới hạn đồng thời đã phối hợp đúng chưa.

**C. API p99 cao nhưng driver request nhanh:** chờ admission, mapping JSON, HTTP thread, downstream khác hoặc cache miss có thể là bottleneck. Đừng sửa Cassandra data model khi đã có bằng chứng issue ở tầng ứng dụng.

### 24.2. Cardinality và dữ liệu nhạy cảm

Không dùng `orderId`, `tenantId` cá nhân, eventId hoặc payload JSON làm Prometheus label vì cardinality và privacy. Metric labels nên hữu hạn như `operation`, `result`, `consistency`, `table_role`; dùng tracing/log có quyền truy cập và redaction cho một request cụ thể.

## 25. Kiểm thử admission control và callback bất đồng bộ

### 25.1. Unit test giới hạn permit không cần Cassandra thật

Có thể kiểm thử logic gate bằng một `CompletableFuture` do test điều khiển:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class AsyncAdmissionGateTest {
    @Test
    void rejectsWhenFullAndReleasesOnSuccess() {
        AsyncAdmissionGate gate = new AsyncAdmissionGate(1);
        CompletableFuture<String> first = new CompletableFuture<>();

        CompletionStage<String> accepted = gate.admit(
            () -> first
        );
        CompletionStage<String> rejected = gate.admit(
            () -> CompletableFuture.completedFuture("second")
        );

        CompletionException error = assertThrows(
            CompletionException.class,
            () -> rejected.toCompletableFuture().join()
        );
        assertInstanceOf(
            RejectedExecutionException.class,
            error.getCause()
        );
        assertEquals(0, gate.availablePermits());

        first.complete("first");
        assertEquals("first", accepted.toCompletableFuture().join());
        assertEquals(1, gate.availablePermits());

        String third = gate.admit(
            () -> CompletableFuture.completedFuture("third")
        ).toCompletableFuture().join();
        assertEquals("third", third);
    }

    @Test
    void releasesOnFailure() {
        AsyncAdmissionGate gate = new AsyncAdmissionGate(1);

        CompletionStage<String> failed = gate.admit(
            () -> CompletableFuture.failedFuture(
                new IllegalStateException("driver failed")
            )
        );

        assertThrows(
            CompletionException.class,
            () -> failed.toCompletableFuture().join()
        );
        assertEquals(1, gate.availablePermits());
    }
}
~~~

Đây là **test skeleton** dùng JUnit 5, chưa chạy trong bước tạo nội dung. `join()` trong **test thread** là công cụ để kiểm chứng stage, **không có nghĩa nên dùng `join()` trong callback I/O của driver**.

Các trường hợp test thêm:

- Supplier ném exception **trước** khi trả stage: permit phải được giải phóng.
- Supplier trả stage lỗi sau một khoảng thời gian: không giải phóng permit trước khi stage hoàn thành.
- Nhiều thread cùng gọi `admit`: số active không bao giờ vượt max.
- Caller timeout/cancel wrapper sớm: permit không được trả sớm nếu underlying operation vẫn chạy.
- Executor callback bị reject hoặc shutdown: phải quan sát lỗi và không giữ tài nguyên mãi.

### 25.2. Unit test không đủ để xác minh driver throttler

Mock `CqlSession` không chứng minh rằng driver đã thực hiện `advanced.throttler`, pool stream IDs hoặc xử lý paging đúng. Cần **integration test** trên Cassandra test instance/cluster tương thích và cấu hình throttler thật. Kiểm thử `RequestThrottlingException` có thể cần giữ nhiều stage outstanding bằng một workload kiểm soát; không chạy stress test trên production.

## 26. Ma trận kiểm thử tích hợp và tải

| Kịch bản | Phép đo / kỳ vọng |
|---|---|
| 1 query `executeAsync` | Không block thread chờ Cassandra, trả đúng hàng |
| Hai thao tác dependent qua `thenCompose` | Thao tác sau chỉ bắt đầu khi có dữ liệu bước trước |
| Hai thao tác independent qua `thenCombine` | Cả hai hoạt động và lỗi được truyền đúng |
| Callback có `session.execute()` sync | Phải loại khỏi code; test chứng minh nguy cơ/lỗi driver nếu cần |
| Callback CPU nặng | Di chuyển sang bounded executor giúp driver I/O không bị giữ lâu |
| Result nhiều page | Chỉ đọc `currentPage` khi chưa `fetchNextPage` |
| Max pages = 3 | Không fetch trang thứ tư |
| HTTP client cancel | Không coi Cassandra write chắc chắn đã bị hủy |
| 80 permits, 1.000 concurrent callers | Chỉ 80 logical operations được nhận cùng lúc từ gate |
| Supplier ném lỗi synchronous | Permit được trả |
| Stage lỗi/timeout asynchronous | Permit được trả đúng lúc stage kết thúc |
| Driver max concurrency + queue hữu hạn | Có queue delay, rejection khi đầy |
| Pool stream IDs cạn | Quan sát `available-streams` và nguyên nhân per-node |
| LWT `IF NOT EXISTS` lặp | `wasApplied=false` khác exception |
| Timeout sau insert đã commit | Domain event ID ổn định, không nhân đôi event |
| `setIdempotent(true)` sai trên side effect | Test chứng minh không được khai báo idempotency giả |
| 200-partition fan-out | Throttle/gate giới hạn tổng, merge xử lý lỗi rõ |
| Rate 2x bình thường | p99, timeout, queue và throughput hữu ích không sụp |
| Cassandra node down/failover | Retry/CL/deadline theo policy, không tạo retry storm |
| MongoDB event đã commit, Cassandra chưa có | API phân biệt projection lag và source absence |
| 2 service instances cùng nóng một order | Hot partition/replica được đo, không chỉ giảm thread count |
| App shutdown giữa nhiều stage | Có drain deadline, không nhận mới và không bịa thành công |

### 26.1. Thiết kế bài thử tải tăng dần

**Mục tiêu:** tìm mức concurrency giữ được p99 và throughput ổn định, không phải tìm ra ngưỡng khiến Cassandra sập.

Một kế hoạch hợp lý:

1. **Warm-up:** chuẩn bị schema, đủ partition và dữ liệu đại diện; không chỉ một partition rỗng.
2. **Baseline:** chạy tải thấp, đo p50/p95/p99, throughput, CPU, pool streams và queue.
3. **Ramp:** tăng request rate từng bước với cùng tỷ lệ GET/INSERT/LWT/paging như production.
4. **Compare:** thử `max-concurrent-requests`, `max-queue-size` và admission threshold khác nhau **từng biến một**.
5. **Failure injection có kiểm soát:** tăng latency/coordinator failover trong môi trường test, quan sát retry và unknown outcomes.
6. **Recovery:** hạ tải, kiểm tra queue rút xuống, p99 hồi phục, backlog consumer được xử lý không trùng.
7. **Release criteria:** chọn ngưỡng có headroom và đảm bảo cả query correctness, consistency và SLO end-to-end.

Không đo chỉ một biến “số ops/s” khi schema hoặc payload bị thay đổi giữa các lần thử. Với multi-tenant, thêm ca **một tenant chiếm phần lớn tải** và ca tải đều để nhìn rõ contention.

### 26.2. Test dữ liệu bất đồng bộ phải kiểm tra thứ tự và tính đúng

Trong Cassandra, một insert cùng full primary key thường là upsert. Điều đó có thể giúp replay cùng event ID không tạo hàng mới, nhưng **không bảo đảm nội dung event giống nhau** nếu nhiều writer dùng cùng khóa với payload khác. Hãy kiểm tra:

- Event ID/time/version không đổi qua retry.
- Nội dung mới nhất/nguồn có thẩm quyền không bị event cũ ghi đè.
- Consumer xử lý event lặp mà không làm sai counter/summary.
- Khi deadline hết, response API **không khẳng định ghi chưa xảy ra** nếu request đã có khả năng gửi.
- Projection có cơ chế đối soát khi thiếu event/đến sai thứ tự.

## 27. Runbook khi async throughput cao nhưng p99 tăng

~~~mermaid
flowchart TD
    A["p99 tăng, throughput có dấu hiệu bão hòa"] --> B["Đo inflight / queue / errors"]
    B --> C{"Admission rejections cao?"}
    C -- "Có" --> D["Kiểm tra burst, quota, tenant hot, SLO"]
    C -- "Không" --> E{"Throttling queue/delay cao?"}
    E -- "Có" --> F["Kiểm tra threshold, request duration và cluster capacity"]
    E -- "Không" --> G{"pool.available-streams gần 0?"}
    G -- "Có" --> H["Kiểm tra pool, retries, speculative attempts"]
    G -- "Không" --> I["Kiểm tra coordinator, hot partition, tombstones, callback CPU"]
    D --> J["Giảm producer rate / bounded fanout"]
    F --> J
    H --> J
    I --> J
    J --> K["Benchmark và theo dõi p95/p99, error, backlog"]
~~~

**Thứ tự xử lý sự cố:**

1. Xác định thời điểm latency tăng và phân biệt **HTTP timeouts**, **driver request timeouts**, **Cassandra coordinator timeouts**.
2. Đo số in-flight thật và queue, xem overload bị từ chối ở tầng nào.
3. Kiểm tra một query shape hoặc tenant/partition nóng có kéo dài service time không.
4. Kiểm tra callback I/O có bị CPU task, logging hoặc blocking API giữ lâu không.
5. Kiểm tra retries/speculative executions có làm request attempts tăng nhanh hơn logical requests không.
6. Giảm fan-out, ngừng các job backfill không ưu tiên và hạn chế producer có chủ đích.
7. Chỉ tăng cấu hình concurrency/pool khi **cluster thực sự còn capacity** và kiểm thử chứng minh có lợi.
8. Theo dõi recovery, backlog và tính đúng của các event từng gặp timeout.

**Không xóa queue hoặc bỏ event chỉ để metric về 0.** Nếu event đã được nhận bền, phải xử lý hoặc chuyển vào workflow đối soát/DLQ theo chính sách. Nếu queue chỉ nằm trong memory và app restart có thể mất task, đó là một rủi ro kiến trúc cần khắc phục, không phải “đặc tính async”.

## 28. Bài tập thực hành

**Bối cảnh:** Java Order Service dùng MongoDB làm nguồn đơn hàng, Cassandra lưu timeline, Redis giữ cache trạng thái và Neo4j là projection quan hệ. Một đợt backfill và giờ cao điểm cùng chạy khiến Cassandra p99 tăng. Bạn được giao sửa **tầng Java Cassandra adapter và policy concurrency**, không thay đổi owner của đơn hàng.

### Bài A — Chuyển sync sang async đúng cách

Cho API cũ:

~~~java
// Đang chạy trong HTTP handler.
ResultSet result = session.execute(
    prepared.bind(tenantId, orderId, 20)
);
~~~

**Yêu cầu:** viết lại thành `CompletionStage<List<OrderEvent>>` bằng `executeAsync`; ánh xạ trang đầu; giải thích cách giải quyết nếu server trả nhiều trang. Nêu rõ vì sao gọi `join()` ngay trong HTTP event loop làm mất lợi ích async.

### Bài B — Giới hạn concurrent requests

Một application instance phát 600 requests đồng thời trong khi Cassandra chịu được mức thấp hơn trên workload hiện tại. Hãy:

1. Thêm `AsyncAdmissionGate(maxConcurrent=80)` vào adapter.
2. Định nghĩa kết quả khi đã hết permit: fail fast hay queue có hạn?
3. Thêm `ConcurrencyLimitingRequestThrottler` trong driver, lựa chọn ngưỡng ban đầu và metrics.
4. Giải thích vì sao driver queue không nên quá dài so với HTTP deadline.
5. Nêu điều gì xảy ra khi service tăng từ 1 instance lên 10 instances.

### Bài C — Fan-out 500 partitions

Một API lấy sự kiện mới nhất của 500 order IDs bằng `thenCombine/allOf` sau khi đã khởi phát cả 500 truy vấn.

**Yêu cầu:** viết bounded fan-out concurrency 8, áp global gate và chọn limit/page size. Nêu rõ semantics khi một request trong wave thất bại, có nên trả partial result hay fail toàn bộ.

### Bài D — Một triệu event cần ghi

Consumer nhận 1 triệu `OrderPaid` events từ outbox. Mỗi event có `eventId`, `orderId`, `eventTs` và `sourceVersion`.

**Yêu cầu:**

- Viết prepared insert async bảo toàn full primary key.
- Tạo bounded inflight và backpressure cho consumer.
- Phân biệt retry khi INSERT idempotent với retry một counter increment.
- Nếu MongoDB đã commit nhưng Cassandra đang unavailable, event ở đâu để replay?
- Khi consumer crash **sau Cassandra write, trước ACK broker**, sự kiện được xử lý lại ra sao?

### Bài E — Timeout không rõ kết quả

Một `executeAsync(insert)` trả timeout. Event có thể đã tồn tại; lần thử sau dùng **cùng event ID**.

**Yêu cầu:** giải thích khác nhau giữa **timeout, `wasApplied=false` của LWT và overload rejection**. Thiết kế cách tra cứu/đối soát và payload lỗi; không khẳng định chắc “chưa ghi” chỉ vì timeout.

### Bài F — Reactive/WebFlux

Cho danh sách 100 order IDs. Sử dụng `Flux.fromIterable(ids).flatMap(...,8)` để gọi reader async.

**Yêu cầu:** giải thích demand, concurrency, thứ tự kết quả, cancellation và tại sao vẫn cần driver throttler/global gate khi có hàng trăm HTTP clients cùng gọi.

### Hướng giải tham khảo

- **A:** `executeAsync` trả `CompletionStage<AsyncResultSet>`; xử lý `currentPage`, dùng `fetchNextPage` và `thenCompose` khi cần; không block I/O callback.
- **B:** admission fail-fast/queue hữu hạn bảo vệ application; driver throttler chặn requests session-wide, tính cả paging; phối hợp ngưỡng với pool stream IDs và toàn bộ instances.
- **C:** bounded waves tối đa 8 query tại một thời điểm từ một API, nhưng global gate vẫn cần. Đừng coi `allOf` tự giới hạn những request đã phát.
- **D:** cùng eventId/eventTs qua retry, prepared statement dùng full key; outbox giữ event ở nguồn, consumer chỉ ACK sau hiệu ứng hợp lệ, xử lý redelivery idempotent.
- **E:** timeout có thể là unknown outcome; overload rejection có thể xảy ra trước khi gửi; `wasApplied=false` là kết quả điều kiện CQL đã trả về.
- **F:** Reactor `flatMap` concurrency giới hạn inner subscriptions trong một pipeline, không giới hạn tổng request của nhiều request subscriptions; cancellation không chứng minh database chưa ghi.

## 29. Checklist trước khi vận hành

1. **Query shape:** CQL có đủ partition key, clustering range và giới hạn payload không?
2. **Session:** có dùng `CqlSession` chung, connection/TLS/auth/CL đúng topology?
3. **Prepared:** chuẩn bị query dùng lại, bind dữ liệu đúng kiểu, không ghép untrusted values vào CQL?
4. **Async:** mọi đường I/O dùng `executeAsync`, callback không block/sync query?
5. **Callback:** transformation nặng được đưa sang bounded executor nếu cần?
6. **Stage ownership:** mọi failure được quan sát; không fire-and-forget vô chủ?
7. **Paging:** `currentPage` và `fetchNextPage` được hiểu đúng; có limit/page/byte/deadline budget?
8. **Admission:** giới hạn logical operations theo instance/use case, fail-fast hoặc bounded queue?
9. **Driver throttler:** có `max-concurrent-requests` và `max-queue-size` phù hợp workload và version?
10. **Pool:** ngưỡng throttle thấp hơn stream capacity có headroom; không gặp BusyConnection liên tục?
11. **Multi-instance:** tổng concurrency của toàn deployment được xét, không chỉ một JVM?
12. **Fan-out:** số partition mỗi API chạm và số request mỗi wave có giới hạn?
13. **Retry:** policy có xét idempotency, deadline, backoff và speculative execution không?
14. **Writes:** event ID/time giữ nguyên qua retry; unknown outcome không bị coi là failure chắc chắn?
15. **LWT:** phân biệt `wasApplied=false` với exception, dùng đúng chỗ có nhu cầu điều kiện?
16. **Timeout:** biết hàng đợi throttler nằm trong driver request timeout?
17. **Cancellation:** không giải phóng permit sai trước khi underlying operation kết thúc?
18. **Reactive:** `Mono.defer` lazy, `flatMap` concurrency hợp lý, không `block()` trong event loop?
19. **Consistency:** read/write CL, replication factor, projection lag và read-your-writes được công bố?
20. **Consumer:** pause/backpressure, ACK, idempotent redelivery, poison events và reconciliation?
21. **Observability:** theo dõi p95/p99, inflight, queue, throttling errors, available streams, retry/timeout?
22. **Tests:** có unit test gate và integration/load tests driver thật, paging, node failure và concurrent writers?
23. **Security:** không để secret trong CQL/log, tenant scope, token pagination, redaction được kiểm soát?
24. **Shutdown:** ngừng nhận việc mới, drain có deadline, đóng session khi stage không còn bị sử dụng?

## 30. Ghi nhớ

`executeAsync()` giúp Java không giữ một thread chờ response Cassandra, **không phải chiếc van điều khiển lưu lượng tự động**. Một dịch vụ có thể đạt nhiều request/giây với ít thread nhưng vẫn làm cluster quá tải nếu nó phát nhiều yêu cầu hơn mức có thể hoàn tất. **Bounded concurrency, admission control, driver throttling và page/request budgets** mới là những yếu tố giữ hệ thống ổn định.

Trong Cassandra Java Driver 4.x, hãy nối `CompletionStage` bằng `thenApply/thenCompose`, tránh blocking API trong driver I/O callback, dùng `AsyncResultSet.currentPage()` và `fetchNextPage()` đúng cách. Cấu hình `ConcurrencyLimitingRequestThrottler` với queue hữu hạn, phối hợp với pool stream IDs và tính đến tải của nhiều service instances, retries, speculative attempts và fan-out.

Đối với lệnh ghi, **không nhầm timeout với chắc chắn chưa commit**. Giữ event identity ổn định, chỉ khai báo idempotency khi đúng, sử dụng outbox/reconciliation khi Cassandra là projection từ MongoDB và điều tiết consumer theo downstream capacity. Một thiết kế async tốt phải đồng thời **không chặn luồng, không tạo hàng đợi vô hạn, không mất lỗi và không nhân đôi tác dụng phụ khi retry/failover**.

### Tài liệu tham khảo chính thức để đối chiếu phiên bản

- [Apache Cassandra Java Driver 4.18 — Asynchronous Programming](https://apache.github.io/cassandra-java-driver/4.18.0/core/async/)
- [Apache Cassandra Java Driver 4.18 — Request Throttling](https://apache.github.io/cassandra-java-driver/4.18.0/core/throttling/)
- [Apache Cassandra Java Driver 4.18 — Paging](https://apache.github.io/cassandra-java-driver/4.18.0/core/paging/)
- [Apache Cassandra Java Driver 4.18 — Connection Pooling](https://apache.github.io/cassandra-java-driver/4.18.0/core/pooling/)
- [Apache Cassandra Java Driver 4.18 — Retries](https://apache.github.io/cassandra-java-driver/4.18.0/core/retries/)
- [Apache Cassandra Java Driver 4.18 — Idempotence](https://apache.github.io/cassandra-java-driver/4.18.0/core/idempotence/)
- [Apache Cassandra Java Driver 4.18 — Configuration](https://apache.github.io/cassandra-java-driver/4.18.0/core/configuration/)
