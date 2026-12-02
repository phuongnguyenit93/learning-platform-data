# Đọc ResultSet theo trang và quản lý trạng thái phân trang

## 1. Đọc hàng triệu bản ghi không có nghĩa phải đưa tất cả vào bộ nhớ Java

Giả sử ứng dụng Java phục vụ lịch sử quét của một kiện hàng. Cassandra lưu rất nhiều sự kiện `PICKED_UP`, `ARRIVED_AT_HUB`, `OUT_FOR_DELIVERY` và `DELIVERED`. Người dùng muốn xem 30 sự kiện gần nhất rồi cuộn tiếp. Một batch đối soát lại cần duyệt nhiều trang để xử lý toàn bộ lịch sử theo lô.

Nếu lập trình viên gọi `session.execute("SELECT ...")`, lặp hết `ResultSet` rồi `collect` vào một `List` lớn, ứng dụng có thể:

- Tải nhiều trang từ Cassandra dù màn hình chỉ cần 30 hàng.
- Giữ quá nhiều đối tượng Java trong heap.
- Phát sinh các lần lấy trang tiếp theo ngầm khi vòng lặp đi qua ranh giới trang.
- Tăng thời gian giữ kết nối, gây timeout hoặc áp lực lên cluster.
- Không biết cách đưa một **trạng thái phân trang** an toàn cho request HTTP kế tiếp.

Bài **“Đọc ResultSet theo trang và quản lý trạng thái phân trang”**, trong chương **Java và Cassandra**, thuộc module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, giải quyết những câu hỏi này. Module đặt Cassandra bên cạnh MongoDB, Redis và Neo4j trong quá trình thiết kế truy cập NoSQL bằng Java; bài này tập trung vào **Cassandra Java Driver 4.x** và những giới hạn phân trang gắn với mô hình wide-column.

Sau bài học, bạn sẽ:

1. Phân biệt **page size do driver yêu cầu**, **trang trả về thực tế** và **giới hạn số phần tử của API**.
2. Dùng `ResultSet` đồng bộ mà không vô tình tải hết dữ liệu.
3. Dùng `AsyncResultSet.currentPage()`, `hasMorePages()` và `fetchNextPage()` để điều khiển việc lấy trang tường minh.
4. Hiểu `PagingState` là trạng thái tiếp tục một truy vấn, không phải page number hoặc snapshot.
5. Trả continuation token qua API có ràng buộc tenant, filter, thời hạn và bảo vệ chống sửa token.
6. Kiểm tra query design, partition key, clustering order, consistency, timeout, backpressure và tombstones.
7. Viết integration tests cho các trang rỗng/ít hàng, dữ liệu đổi giữa hai lần đọc, cursor sai và lỗi giữa các trang.

**Nguyên tắc then chốt:** phân trang Cassandra là **tiếp tục đọc theo trạng thái của câu truy vấn và thứ tự dữ liệu**, không phải phép “nhảy tới trang N” có chi phí cố định như một mảng trong RAM.

## 2. Mô hình dữ liệu mẫu: thiết kế truy vấn trước khi phân trang

Một hệ thống giao vận lưu lịch sử sự kiện theo từng kiện hàng:

```sql
CREATE TABLE shipment_events (
    tenant_id text,
    shipment_id text,
    event_time timestamp,
    event_id timeuuid,
    status_code text,
    location text,
    PRIMARY KEY ((tenant_id, shipment_id), event_time, event_id)
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id DESC
);
```

Ý nghĩa khóa:

- **Partition key:** `(tenant_id, shipment_id)`. Các sự kiện của một kiện hàng thuộc cùng partition logic, tạo đường đọc xác định.
- **Clustering columns:** `event_time`, `event_id`. Dữ liệu trong partition có thứ tự theo clustering order được chọn.
- **`event_id`:** khóa phá hòa khi nhiều sự kiện có cùng timestamp; cần bảo đảm tính duy nhất phù hợp với nghiệp vụ.
- **Các cột còn lại:** status/location để hiển thị; không phải điều kiện tìm arbitrary trên mọi partition.

Ví dụ đọc lịch sử gần nhất của một kiện hàng:

```sql
SELECT event_time, event_id, status_code, location
FROM shipment_events
WHERE tenant_id = ?
  AND shipment_id = ?
  AND event_time >= ?
  AND event_time < ?;
```

Đây là truy vấn xác định đầy đủ partition và giới hạn thời gian theo clustering key. Java driver có thể phân trang kết quả phù hợp mà không cần quét mọi kiện hàng.

### 2.1. CQL không tự tương đương SQL offset pagination

Trong những hệ quản trị quan hệ, người học có thể quen:

```sql
SELECT ...
ORDER BY event_time DESC
LIMIT 30 OFFSET 3000;
```

Cassandra CQL thông thường **không cung cấp phép OFFSET/skip sâu** tương đương để di chuyển tới vị trí thứ 3.001 trong tập kết quả. Dùng câu `SELECT` rộng rồi bỏ qua 3.000 hàng ở Java vẫn phải đọc các hàng đó; chi phí chỉ bị chuyển từ server/API sang client.

Thay vào đó, Cassandra driver sử dụng **paging state** do server trả để tiếp tục truy vấn. Nếu ứng dụng muốn trang kế tiếp, phải giữ đúng trạng thái tiếp tục hoặc thiết kế keyset/range theo clustering columns.

### 2.2. Cẩn trọng partition quá lớn

Một partition chứa toàn bộ sự kiện của một thiết bị trong hàng chục năm có thể trở nên quá lớn. Truy vấn có paging không tự sửa:

- Partition quá rộng với nhiều SSTables.
- Đọc quét qua dữ liệu cũ và tombstones.
- Độ lệch kích thước giữa các tenant/thiết bị.
- Truy vấn không có ranh giới thời gian, gây tải không giới hạn.

Nếu một shipment/device có lịch sử rất lớn, cân nhắc **bucketing** theo ngày/tháng hoặc một chiều phân đoạn nghiệp vụ phù hợp, ví dụ partition key `(tenant_id, shipment_id, event_month)`. Khi đó việc đọc nhiều bucket cần có **cursor cấp ứng dụng** ghi rõ bucket hiện tại và paging state bên trong bucket. Đừng dùng bucket chỉ để được phân trang: nó thay đổi API, thứ tự tổng và cách đối soát nhiều partition.

## 3. Cassandra paging có những khái niệm nào?

Đừng dùng từ “trang” cho mọi thứ mà không định nghĩa.

| Khái niệm | Nội dung | Điều không bảo đảm |
| --- | --- | --- |
| **Fetch/page size** | Số hàng mong muốn mỗi lượt đọc từ Cassandra, cấu hình trên statement | Không phải số hàng chính xác mỗi response, không là giới hạn tổng |
| **Server result page** | Một phần kết quả server gửi cho driver | Không mặc định là một trang HTTP đã được định dạng |
| **`ResultSet` đồng bộ** | Giao diện lặp kết quả, có thể tự lấy trang tiếp | Không giữ mọi hàng trong RAM ngay từ đầu; không tự giới hạn tổng số hàng Java sẽ lặp |
| **`AsyncResultSet`** | Kết quả của **một trang hiện tại**, có lệnh rõ để lấy trang kế | Không tự kéo các trang tiếp nếu ứng dụng không gọi `fetchNextPage` |
| **`PagingState`** | Trạng thái tiếp tục truy vấn do driver/server cung cấp | Không là page number, không là snapshot, không thể đổi filter tùy ý |
| **API page size** | Giới hạn số phần tử mà HTTP endpoint hứa trả | Có thể không bằng fetch size/CQL LIMIT nếu thiết kế khác |
| **`LIMIT n` trong CQL** | Giới hạn tổng số hàng của một truy vấn theo ngữ nghĩa CQL | Không phải lệnh phân trang tiếp qua nhiều HTTP requests |
| **Keyset cursor** | Giá trị khóa clustering cuối đã xem, dùng để tìm phần tiếp theo theo CQL | Không giống opaque Cassandra paging state hoặc snapshot |

### 3.1. Fetch size là gợi ý, không phải hợp đồng “đúng N hàng”

Một statement có `setPageSize(50)` thể hiện kích thước trang được yêu cầu. Nhưng số hàng thực tế có thể thấp hơn vì:

- Kết thúc tập kết quả trước khi đủ 50 hàng.
- Giới hạn dữ liệu/page bytes trong giao thức và server.
- Bộ lọc, tombstones hoặc điều kiện triển khai làm việc đọc khó hơn.
- Hệ thống chỉ còn ít hàng trong partition.
- Cấu hình driver/server và dữ liệu thay đổi trong khi truy vấn.

Vì vậy, API không được mặc định “ít hơn 50 hàng tức là đã hết”. Cần dựa vào **trạng thái còn trang** hoặc bằng chứng đã hết kết quả theo API driver.

### 3.2. HTTP limit không nên âm thầm biến thành `ALLOW FILTERING`

Giả sử người dùng muốn “50 sự kiện gần nhất của tất cả kiện hàng trong mọi tenant”. Một query không định danh partition, thêm `LIMIT 50` rồi mong Cassandra dùng một index tổng quát có thể là đường đọc rất tốn kém hoặc không hợp lệ.

**Phải thiết kế partition key và read model cho mẫu truy vấn.** Paging chỉ điều khiển cách chuyển dữ liệu; nó không biến một truy vấn sai partition key thành rẻ.

## 4. Chuẩn bị Java Driver 4.x: phiên, statement và prepared query

Ví dụ API phía dưới sử dụng package `com.datastax.oss.driver.api.*` phổ biến ở Cassandra Java Driver 4.x. Một số artifact/namespace hoặc chế độ bảo trì có thể thay đổi theo phân phối và release; trong dự án thật phải khóa version, xác minh API ở bản đang sử dụng và chạy integration test với cluster tương thích.

### 4.1. Giữ `CqlSession` như tài nguyên dùng lại

```java
import java.net.InetSocketAddress;

import com.datastax.oss.driver.api.core.CqlSession;

final class CassandraBootstrap {
    static void example() {
        try (CqlSession session = CqlSession.builder()
            .addContactPoint(
                new InetSocketAddress("127.0.0.1", 9042))
            .withLocalDatacenter("datacenter1")
            .withKeyspace("shipping")
            .build()) {

            // Query through repositories/adapters using session.
            System.out.println(session.getName());
        }
    }
}
```

Đoạn này chỉ phù hợp cho chương trình thử nghiệm với contact point/DC/keyspace đúng. Trong một service chạy lâu, nên quản lý `CqlSession` ở cấp ứng dụng và **tái sử dụng**; không mở/đóng session cho từng HTTP request. Kết nối, topology, policy, timeout và local datacenter phải được cấu hình theo deployment thật.

### 4.2. Chuẩn bị truy vấn với parameters

```java
import java.time.Instant;

import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

final class ShipmentQueryFactory {
    private final PreparedStatement selectHistory;

    ShipmentQueryFactory(CqlSession session) {
        this.selectHistory = session.prepare("""
            SELECT event_time, event_id, status_code, location
            FROM shipment_events
            WHERE tenant_id = ?
              AND shipment_id = ?
              AND event_time >= ?
              AND event_time < ?
            """);
    }

    BoundStatement bind(
        String authenticatedTenantId,
        String shipmentId,
        Instant fromInclusive,
        Instant toExclusive,
        int pageSize
    ) {
        if (pageSize < 1 || pageSize > 200) {
            throw new IllegalArgumentException(
                "pageSize must be within 1..200");
        }
        if (!fromInclusive.isBefore(toExclusive)) {
            throw new IllegalArgumentException("invalid time range");
        }

        return selectHistory.bind(
                authenticatedTenantId,
                shipmentId,
                fromInclusive,
                toExclusive)
            .setPageSize(pageSize)
            .setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM)
            .setIdempotent(true);
    }
}
```

Cần thêm import `CqlSession` trong file thực tế; ví dụ được tách thành các đoạn để nhấn mạnh trách nhiệm. `text blocks` yêu cầu Java 15+. `LOCAL_QUORUM` là lựa chọn minh họa, không phải mặc định cho mọi workload: cân nhắc R/W consistency, độ sẵn sàng, số replica và phạm vi DC.

**Không nối trực tiếp** `tenantId`, `shipmentId` hoặc timestamp vào CQL từ HTTP request. Bind parameters vừa tránh lỗi cú pháp vừa giữ semantics kiểu dữ liệu; tenant phải xuất phát từ identity đã xác thực.

## 5. `ResultSet` đồng bộ: nó có thể lấy trang tiếp theo ngầm

Một API phổ biến:

```java
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

ResultSet resultSet = session.execute(statement);

for (Row row : resultSet) {
    process(row);
}
```

Điểm dễ bị bỏ qua là `ResultSet` đồng bộ thực hiện **automatic paging** khi iterator cần thêm hàng. Vòng lặp này có thể đọc nhiều trang cho tới khi hết toàn bộ kết quả, không chỉ một page size đã cấu hình.

Nếu application service gọi `resultSet.all()`, nó có thể khiến client tiêu thụ toàn bộ kết quả còn lại và materialize chúng thành một danh sách lớn. Tránh `all()` cho dataset chưa biết kích thước và API chỉ cần một cửa sổ.

### 5.1. Chỉ tiêu thụ hàng đã ở trang hiện tại

Driver cung cấp `getAvailableWithoutFetching()` để biết số hàng **đã sẵn trong bộ đệm trang hiện tại, không cần fetch mạng bổ sung**. Ví dụ:

```java
import java.util.ArrayList;
import java.util.List;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

final class SyncPageReader {
    static List<String> currentBufferedStatuses(
        CqlSession session,
        BoundStatement statement
    ) {
        ResultSet rs = session.execute(statement);

        int available = rs.getAvailableWithoutFetching();
        List<String> statuses = new ArrayList<>(available);

        for (int i = 0; i < available; i++) {
            Row row = rs.one();
            if (row == null) {
                break;
            }
            statuses.add(row.getString("status_code"));
        }

        // Không gọi rs.one() thêm nếu cần chỉ đọc trang hiện tại:
        // lời gọi tiếp có thể kích hoạt fetch trang sau.
        return statuses;
    }
}
```

Ví dụ này cho thấy cách tránh **automatic fetch ngoài ý muốn**. Nó chưa trả cursor và chỉ lấy field `status_code` để minh họa. `getAvailableWithoutFetching()` mô tả số hàng đã có sẵn ở local result buffer; cần đo đúng trước vòng lặp, vì việc gọi `one()` tiêu thụ hàng và bộ đếm giảm theo thời gian.

Không dùng `rs.isFullyFetched()` như một cách đếm số hàng hay bằng chứng snapshot; nó mô tả tình trạng fetch của kết quả theo API driver, không có nghĩa người dùng đã xem/xử lý hết mọi hàng.

### 5.2. Vì sao sync result set dễ mắc lỗi ở controller?

Giả sử:

```java
ResultSet rs = session.execute(statement.setPageSize(50));

return StreamSupport.stream(
    rs.spliterator(), false
).map(this::toDto).limit(50).toList();
```

Nhìn thì có vẻ luôn chỉ đọc 50 hàng. Nhưng nếu server trả một page có **ít hơn 50 hàng nhưng còn paging state**, stream có thể gọi iterator thêm và tự phát sinh một lần fetch để đủ 50. Điều này không nhất thiết sai, nhưng có thể làm tăng latency ngoài dự tính. Một controller muốn **đúng một lượt fetch từ Cassandra** nên điều khiển ranh giới page, không chỉ áp dụng `limit(50)` ở Java sau khi tạo iterator.

Nếu service cần gộp nhiều server pages để đủ 50 DTO, nên làm **có chủ đích**, có deadline, giới hạn số page đọc và backpressure.

## 6. `AsyncResultSet`: lấy trang tường minh

Với Java Driver 4.x, `session.executeAsync(statement)` trả một `CompletionStage<AsyncResultSet>`. `AsyncResultSet` cho phép xem phần kết quả hiện tại qua:

- `currentPage()`: các hàng thuộc page hiện tại.
- `hasMorePages()`: còn khả năng có trang tiếp theo.
- `fetchNextPage()`: yêu cầu trang tiếp theo và trả `CompletionStage<AsyncResultSet>`.
- `getExecutionInfo()`: thông tin thực thi của page, bao gồm paging state theo API version.

Điều này phù hợp với HTTP endpoint chỉ muốn đọc một server page rồi gửi continuation token; hoặc batch cần tự quyết định **khi nào** gọi page tiếp theo.

### 6.1. Trả đúng một Cassandra page trong Java

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;

record ShipmentEventRow(
    Instant eventTime,
    UUID eventId,
    String status,
    String location
) {}

record DriverPage(
    List<ShipmentEventRow> rows,
    boolean hasMorePages
) {}

final class AsyncShipmentPageReader {
    private final CqlSession session;

    AsyncShipmentPageReader(CqlSession session) {
        this.session = session;
    }

    CompletionStage<DriverPage> readOne(
        BoundStatement statement
    ) {
        return session.executeAsync(statement)
            .thenApply(this::mapPage);
    }

    DriverPage mapPage(AsyncResultSet page) {
        List<ShipmentEventRow> rows = new ArrayList<>();

        // Chỉ có phần tử thuộc current page;
        // không tự fetch các page tiếp theo.
        for (Row row : page.currentPage()) {
            rows.add(new ShipmentEventRow(
                row.getInstant("event_time"),
                row.getUuid("event_id"),
                row.getString("status_code"),
                row.getString("location")
            ));
        }

        return new DriverPage(
            List.copyOf(rows),
            page.hasMorePages()
        );
    }
}
```

Ví dụ tách **chuyển đổi dữ liệu** khỏi **cơ chế lưu continuation token**. `hasMorePages()` phải được xem là tín hiệu điều khiển; `rows.size() < pageSize` không chứng minh đã hết dữ liệu.

Một `CompletionStage` không tự khiến phần chuyển đổi CPU nặng trở nên miễn phí. Callback `thenApply` có thể chạy trên thread xử lý completion của driver; không thực hiện I/O blocking, gửi email, truy vấn khác hoặc tính toán CPU rất nặng trong callback ấy. Khi cần logic nặng, dùng executor riêng với giới hạn tải.

### 6.2. Duyệt nhiều trang bằng hàm bất đồng bộ có kiểm soát

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

final class AsyncPageCounter {
    CompletionStage<Long> countTraversed(
        AsyncResultSet page,
        long soFar
    ) {
        long next = soFar;
        for (Row ignored : page.currentPage()) {
            next++;
        }

        if (!page.hasMorePages()) {
            return CompletableFuture.completedFuture(next);
        }

        final long accumulated = next;
        return page.fetchNextPage()
            .thenCompose(
                following -> countTraversed(
                    following, accumulated
                )
            );
    }
}
```

Đoạn này minh họa cơ chế đi qua các pages, không phải cách tốt nhất để đếm mọi bản ghi: **đếm bằng cách tải toàn bộ các trang là thao tác tốn I/O**. Với một batch thật, cần đặt giới hạn số hàng, số page, deadline, cancellation, backpressure và checkpoint.

Không dùng `CompletableFuture.join()` một cách tùy tiện trong Netty event-loop/reactive pipeline; việc chờ blocking có thể làm nghẽn thread. Nếu ứng dụng dùng Spring MVC đồng bộ, phải cân nhắc mô hình thread và timeout đầu-cuối riêng.

## 7. Paging state là gì và không phải gì?

Trong cơ chế paging của Cassandra, server/driver sử dụng **paging state** để biết vị trí tiếp tục khi truy vấn còn hàng. Nó có thể được lấy từ execution information theo khả năng API và giao thức driver.

```mermaid
sequenceDiagram
    participant UI as Client UI
    participant API as Java API
    participant C as Cassandra
    UI->>API: GET shipment history, limit 50
    API->>C: SELECT + pageSize 50
    C-->>API: Rows of page 1 + paging state
    API-->>UI: Rows + opaque nextCursor
    UI->>API: GET history with nextCursor
    API->>API: Validate tenant/filter/expiry/signature
    API->>C: Same SELECT/bind + paging state
    C-->>API: Page 2 + next paging state
    API-->>UI: Page 2 + nextCursor or null
```

**Paging state không phải:**

- Số trang 0, 1, 2 mà bạn được phép cộng/trừ tùy ý.
- Offset tuyệt đối để nhảy đến bất kỳ vị trí.
- Snapshot bất biến của toàn bộ dữ liệu trong lúc UI xem nhiều trang.
- Token chung có thể dùng cho câu CQL khác, tenant khác, khoảng thời gian khác hoặc một cách sort khác.
- Bằng chứng rằng dữ liệu đã được commit bền qua mọi failover.
- Một giá trị an toàn để public trực tiếp nếu nó có thể lộ thông tin hoặc bị sửa.

### 7.1. Dùng lại đúng truy vấn, tham số và cách diễn giải

Để tiếp tục, nên giữ **cùng query identity**: câu CQL hoặc prepared statement phù hợp, cùng bound values, scope tenant, giới hạn thời gian, consistency/read policy phù hợp và các điều kiện ảnh hưởng tập kết quả.

Ví dụ không hợp lệ:
- Trang đầu đọc `tenantId=A`, trang sau lấy cursor nhưng đổi thành `tenantId=B`.
- Trang đầu đọc trong khoảng `2026-11-01..2026-11-30`, trang sau đổi `from` hoặc `to`.
- Trang đầu đọc `status=PAID`, trang sau đổi filter tùy ý.
- Bắt đầu với partition key của một shipment rồi dùng state cho shipment khác.
- Tự decode bytes của paging state như một khóa CQL và sửa chúng để “nhảy trang”.

Một paging state từ **query đầu** phải được gắn với **cùng ý định đọc**. Driver 4.x cung cấp dạng paging state an toàn có khả năng kiểm tra tương thích với statement theo API tương ứng; tuy nhiên ứng dụng vẫn phải tự kiểm tra **authorization, tenant, filter và thời hạn cursor**.

### 7.2. Khi nào paging state có thể không dùng lại được?

Các tình huống thực tế:
- Token bị truncate, sửa, encode sai.
- Statement/query/parameters không còn tương thích.
- Thay đổi driver/protocol hoặc cluster version làm trạng thái không tương thích theo deployment.
- Cơ sở dữ liệu thay đổi schema, routing hoặc topological constraints trong quá trình nâng cấp.
- Cursor được tạo cho một schema/query version cũ mà endpoint mới không còn chấp nhận.
- Token đã vượt chính sách TTL của ứng dụng.

Không cần suy đoán rằng **mọi** thay đổi schema đều làm token hỏng, cũng không hứa token vẫn chạy sau mọi lần upgrade. Ứng dụng phải có lỗi **cursor không hợp lệ/đã hết hạn** và cho client khởi động lại truy vấn từ đầu theo chính sách.

## 8. Lấy và phục hồi paging state trong Java Driver 4.x

Tại ranh giới giữa hai HTTP request, không thể giữ nguyên một `ResultSet` hay `AsyncResultSet` trong bộ nhớ của một instance rồi trông chờ client quay lại đúng JVM. Nên serialize **trạng thái tiếp tục** theo API driver, sau đó phục hồi trên **statement tương thích**.

Một mẫu theo Java Driver 4.x:

```java
import com.datastax.oss.driver.api.core.cql.PagingState;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

final class DriverPagingStateHelper {

    // Gọi sau khi server trả page, trước khi trả HTTP response.
    static String stateForNextPage(AsyncResultSet page) {
        if (!page.hasMorePages()) {
            return null;
        }

        // Safe state is bound to statement/query compatibility.
        PagingState state =
            page.getExecutionInfo().getSafePagingState();

        if (state == null) {
            throw new IllegalStateException(
                "Missing paging state for next page");
        }

        return state.toString(); // Driver textual encoding.
    }

    // Chỉ gọi sau khi ứng dụng đã kiểm tra token,
    // tenant, filter, phiên bản và thời hạn.
    static BoundStatement resume(
        BoundStatement original,
        String encodedDriverState
    ) {
        PagingState state =
            PagingState.fromString(encodedDriverState);

        return original.setPagingState(state);
    }
}
```

Điểm cần xác minh tại phiên bản driver đang dùng: kiểu trả về và cách encode/decode `getSafePagingState()`, `PagingState.fromString(...)` và `setPagingState(...)`. Một số API khác có thể trả **raw ByteBuffer**; nên ưu tiên **safe paging state** khi được hỗ trợ để kiểm tra tương thích statement. Không tự biến raw ByteBuffer thành chuỗi bằng `toString()` vì chuỗi đó có thể không phải biểu diễn round-trip của bytes.

**Quan trọng:** `PagingState.toString()` không phải cơ chế ký hay mã hóa bảo mật. Nó vẫn cần **opaque cursor envelope** của ứng dụng trước khi đưa ra HTTP. Dữ liệu page state có thể chứa thông tin nội bộ về truy vấn và khóa, tùy driver/protocol.

### 8.1. Trạng thái nằm ở đâu khi dùng sync `ResultSet`?

Với `ResultSet` đồng bộ, `getExecutionInfo()` phản ánh execution information phù hợp với page hiện hành theo API. Nếu bạn đã để iterator tự fetch qua nhiều pages, không nên lấy paging state từ đầu rồi mặc định nó vẫn là state của page đầu.

Với use case “một HTTP request = một Cassandra page”, `AsyncResultSet` thường dễ lý giải hơn: `currentPage()` và `getExecutionInfo()` cùng đại diện page hiện tại; application biết chính xác lúc nào gọi `fetchNextPage()`.

Không gọi `all()` rồi cố xuất một cursor cho “trang vừa hiển thị”: lúc đó driver có thể đã tiêu thụ toàn bộ result set.

## 9. Thiết kế HTTP API trả trang và token

Một response đơn giản:

```json
{
  "items": [
    {
      "eventTime": "2026-11-20T09:15:00Z",
      "eventId": "f8ad...-timeuuid",
      "status": "IN_TRANSIT",
      "location": "HUB-3"
    }
  ],
  "nextCursor": "opaque-signed-token",
  "hasMore": true
}
```

Trong API thật, `nextCursor` là **chuỗi opaque** do server tạo; client không được giải mã/cộng số trang/sửa token. Trường `hasMore` nên được định nghĩa theo **driver paging state** thay vì “items.size() == pageSize”.

Ví dụ:
- `GET /shipments/S-101/events?limit=50`: trang đầu.
- `GET /shipments/S-101/events?limit=50&cursor=...`: trang kế.
- Khi hết kết quả, `hasMore=false` và `nextCursor=null`.

**Không hứa `totalElements` hay `totalPages`** nếu chưa có một hệ thống tính tổng được thiết kế riêng. Đếm toàn bộ một partition/lịch sử nhiều năm chỉ để hiển thị “Page 1 of 34.120” có thể rất đắt và không phải query phù hợp cho API trực tuyến.

### 9.1. HTTP cursor envelope nên chứa gì?

Nội dung logic trước khi bảo vệ (minh họa, không gửi nguyên JSON plaintext nếu có thông tin nhạy cảm):

```json
{
  "v": 1,
  "purpose": "shipment-events-v1",
  "tenantScopeHash": "sha256-of-authenticated-scope",
  "shipmentId": "S-101",
  "queryHash": "sha256-of-canonical-query-and-bound-values",
  "pageSize": 50,
  "issuedAtEpochSec": 1795000000,
  "expiresAtEpochSec": 1795000900,
  "driverPagingState": "driver-text-encoding"
}
```

Một token nên:
- Có **version và purpose** để tránh dùng nhầm endpoint.
- Bị ràng buộc với tenant/identity và filter.
- Ràng buộc hoặc xác minh **page size**, order, query version và consistency nếu ảnh hưởng hợp đồng.
- Có thời hạn và giới hạn độ dài token.
- Được ký HMAC hoặc dùng mã xác thực chống sửa tương đương, với khóa bí mật được quản lý an toàn.
- Được **mã hóa** nếu không muốn lộ nội dung paging state, tên partition, scope hoặc trường nhạy cảm. **HMAC không che nội dung**.
- Không đưa token đầy đủ vào log, metrics hoặc analytics.
- Có quy trình rotate signing keys khi cần; token cũ có thể hết hạn có kiểm soát.

Với hệ thống có dữ liệu nhạy cảm, một phương án khác là cursor **stateful**: server lưu paging state ở một kho được kiểm soát, còn client chỉ giữ token ngẫu nhiên tham chiếu. Cần đánh giá TTL, HA, memory, eviction và auth: nếu lưu duy nhất trong Redis cache có `allkeys-lru`, token có thể bị mất trước thời hạn.

### 9.2. Xác thực cursor không thay xác thực từng request

Mỗi lần gọi trang tiếp, API vẫn phải:
1. Xác thực người dùng/tenant.
2. Kiểm tra quyền đọc `shipmentId` ở thời điểm request mới.
3. Kiểm tra token integrity, thời hạn, purpose và query hash.
4. Bind cùng câu CQL và parameter values đã được xác nhận.
5. Áp paging state, chọn consistency phù hợp.
6. Trả một page và token kế tiếp nếu còn.

Không được tin `tenantId` trong cursor như một giấy phép truy cập vĩnh viễn. Khi quyền bị thu hồi, request trang tiếp phải bị từ chối dù cursor được ký hợp lệ.

## 10. Dùng paging state an toàn trong application service

Một adapter có thể tách token của ứng dụng khỏi paging state của driver:

```java
import java.time.Instant;
import java.util.List;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

record CursorContext(
    String tenantId,
    String shipmentId,
    Instant fromInclusive,
    Instant toExclusive,
    int pageSize
) {}

record VerifiedCursor(String driverPagingState) {}

interface CursorProtector {
    // Validates authenticated tenant, query hash, expiry,
    // format version and token authenticity.
    VerifiedCursor decode(
        String opaqueToken,
        CursorContext expected
    );

    // Applies signature and optional encryption.
    String encode(
        String driverPagingState,
        CursorContext context
    );
}

record ShipmentHistoryPage(
    List<ShipmentEventRow> items,
    String nextCursor
) {}

final class ShipmentHistoryPager {
    private final CqlSession session;
    private final ShipmentQueryFactory queryFactory;
    private final CursorProtector cursorProtector;
    private final AsyncShipmentPageReader rowReader;

    ShipmentHistoryPager(
        CqlSession session,
        ShipmentQueryFactory queryFactory,
        CursorProtector cursorProtector,
        AsyncShipmentPageReader rowReader
    ) {
        this.session = session;
        this.queryFactory = queryFactory;
        this.cursorProtector = cursorProtector;
        this.rowReader = rowReader;
    }

    CompletionStage<ShipmentHistoryPage> read(
        CursorContext context,
        String optionalCursor
    ) {
        BoundStatement statement = queryFactory.bind(
            context.tenantId(),
            context.shipmentId(),
            context.fromInclusive(),
            context.toExclusive(),
            context.pageSize()
        );

        if (optionalCursor != null) {
            VerifiedCursor verified = cursorProtector.decode(
                optionalCursor, context
            );

            statement = DriverPagingStateHelper.resume(
                statement, verified.driverPagingState()
            );
        }

        return session.executeAsync(statement)
            .thenApply(page -> {
                DriverPage mapped = rowReader.mapPage(page);

                String next = page.hasMorePages()
                    ? cursorProtector.encode(
                        DriverPagingStateHelper
                            .stateForNextPage(page),
                        context)
                    : null;

                return new ShipmentHistoryPage(
                    mapped.rows(), next
                );
            });
    }
}
```

Đây là **mô hình ghép các thành phần**, không phải ứng dụng hoàn chỉnh: `CursorProtector` phải được triển khai bằng cơ chế ký/mã hóa an toàn, có quản lý khóa và validate input; controller phải xác thực quyền, áp deadline và giới hạn kích thước response. `rowReader.mapPage` chỉ đi qua trang hiện tại, không gọi `fetchNextPage`.

Nếu server trả một trang **rỗng nhưng vẫn còn trang kế**, response hợp lệ có thể có `items=[]` và `nextCursor` khác null. Client không được coi danh sách rỗng là kết thúc. Cũng không được cho phép request HTTP lặp cùng token tạo side effect; truy vấn đọc phải giữ semantics read-only.

### 10.1. Tránh giữ paging state trong biến static/session HTTP

Không làm:

```java
static ResultSet lastResultSet;
static int lastPageNumber;
```

Nhiều người dùng, nhiều tenant và nhiều replica Java sẽ làm trạng thái xung đột. Một request có thể tới instance khác; restart làm mất object; result set giữ tài nguyên và không phải một cursor serializable an toàn.

Ưu tiên một continuation token được xác minh hoặc stateful cursor store có scope rõ, TTL, HA và cleanup policy.

### 10.2. Cursor token vẫn có giới hạn

Để tránh abuse:
- Giới hạn token length và JSON/pageSize/depth ngay tại API gateway.
- Không tạo token với TTL vô hạn.
- Không nhận raw `ByteBuffer` do caller gửi thẳng vào `setPagingState` mà chưa kiểm tra.
- Không log đầy đủ token, vì nó có thể giúp người khác tiếp tục truy vấn.
- Không dùng token của truy vấn cũ sau khi thay đổi tenant, sort/query version hoặc quyền.
- Kiểm tra mã lỗi invalid cursor và response thích hợp (ví dụ HTTP 400/410 tùy hợp đồng), không trả 500 vô nghĩa cho input bị sửa.


## 11. Phân trang không tạo một snapshot bất biến

Paging state cho phép tiếp tục đọc một câu truy vấn, **không khóa toàn bộ tập dữ liệu** xuyên nhiều HTTP requests.

```text
Trang 1 lúc t0:
  EVT-09 (09:09)
  EVT-08 (09:08)
  EVT-07 (09:07)

Giữa hai request:
  Writer ghi EVT-10 (09:10).
  Một event cũ bị xóa hoặc TTL hết hạn.

Trang 2 lúc t1:
  Cassandra tiếp tục với paging state của trang 1.
  Tập dữ liệu hiện tại đã khác t0.
```

Tùy điểm chèn/xóa, consistency, tombstones và thời điểm lấy page, client có thể thấy kết quả khác việc đọc một snapshot tại t0. Không hứa “mỗi event xuất hiện chính xác một lần” chỉ vì sử dụng paging state.

### 11.1. Batch cần checkpoint và idempotency riêng

Một tác vụ đối soát xử lý từng event nên:

- Gắn mỗi event với `eventId` duy nhất và ổn định.
- Chọn **high-water mark** hoặc khoảng thời gian cố định nếu cần đóng tập cần duyệt.
- Xử lý idempotent theo `(tenantId, shipmentId, eventId)`.
- Chỉ lưu checkpoint sau khi downstream effect đã được bảo vệ.
- Có replay/deduplicate và cơ chế phục hồi khi paging state hết hạn/không còn tương thích.

Đặc biệt, `event_time` của một sự kiện có thể khác **ingestion time**. Khi dữ liệu được backfill với timestamp cũ, một high-water mark theo event time không tự chứng minh tất cả sự kiện trước t0 đã được đọc.

### 11.2. TTL và tombstones có thể làm một page ít hàng

Cassandra sử dụng tombstones cho việc xóa/TTL theo mô hình lưu trữ. Một truy vấn vào partition có nhiều dữ liệu bị xóa có thể:

- Phải đọc qua nhiều tombstones để tìm hàng còn sống.
- Trả ít hàng hơn page size.
- Tăng CPU/I/O và latency, thậm chí timeout/cảnh báo.
- Trả kết quả khác khi TTL hết hạn giữa hai lần fetch.

`LIMIT` hoặc `setPageSize` không sửa được partition design kém hoặc quá nhiều tombstones. Cần xem TTL, compaction, mô hình partition, read pattern và giới hạn dữ liệu.

### 11.3. Consistency level không tạo snapshot đa request

`LOCAL_ONE` có tradeoff latency/availability/độ mới riêng, còn `LOCAL_QUORUM` cần đáp ứng nhiều replica hơn trong local DC. Cả hai **không biến toàn bộ các trang thành một snapshot**. Nếu use case cần read-your-writes, phải đánh giá write/read CL, topology và version/ordering, không chỉ tăng page size.

## 12. Native paging state so với keyset/range cursor

Hai chiến lược phổ biến:

1. **Native paging state:** driver/server duy trì trạng thái tiếp tục một truy vấn.
2. **Application keyset:** dùng clustering key cuối đã xem để xây truy vấn range kế tiếp.

| Tiêu chí | Paging state | Keyset theo clustering key |
| --- | --- | --- |
| Nội dung | Opaque state do Cassandra/driver tạo | Giá trị khóa sort do ứng dụng nắm |
| Tương thích | Phụ thuộc statement/driver/protocol | Phụ thuộc schema, CQL, thứ tự clustering |
| Random page number | Không | Không tự cung cấp |
| Tiếp tục sau token invalid | Thường cần reset hoặc checkpoint riêng | Có thể tái tạo query từ khóa cuối nếu có đủ dữ kiện |
| Bảo mật | Ký/ràng buộc; mã hóa nếu nhạy cảm | Vẫn cần chống sửa token và kiểm tra quyền |
| Snapshot | Không | Không |
| Hợp use case | UI “xem thêm” với cùng query | Batch checkpoint theo clustering key ổn định |

### 12.1. Ví dụ keyset trong một partition

Với table `shipment_events` có clustering `event_time DESC, event_id DESC`, trang đầu:

```sql
SELECT event_time, event_id, status_code, location
FROM shipment_events
WHERE tenant_id = ?
  AND shipment_id = ?
LIMIT 30;
```

Một cách seek tới trang sau (cần kiểm tra quy tắc **tuple comparison** theo phiên bản Cassandra và schema thực):

```sql
SELECT event_time, event_id, status_code, location
FROM shipment_events
WHERE tenant_id = ?
  AND shipment_id = ?
  AND (event_time, event_id) < (?, ?)
LIMIT 30;
```

Hai giá trị cuối là khóa clustering của **hàng cuối trang trước**. Với thứ tự giảm dần, phần tử có khóa nhỏ hơn đứng phía sau. Điều kiện tuple này chỉ phù hợp khi các cột là clustering columns liên tiếp và CQL/driver hỗ trợ tương ứng; không sử dụng tương tự cho các field bất kỳ.

Nếu chỉ dùng `event_time < ?` và có hai sự kiện trùng timestamp, trang sau có thể **bỏ sót** một event chưa thấy tại cùng timestamp. Phải lưu cả khóa phá hòa `event_id`.

### 12.2. Keyset cũng chịu thay đổi dữ liệu

Một sự kiện được backfill với timestamp nhỏ hơn ranh giới có thể xuất hiện ở trang sau; một sự kiện mới có timestamp lớn hơn ranh giới có thể không có trong đợt duyệt. Keyset không phải giải pháp tự động cho snapshot hoặc exactly-once.

## 13. Phân trang khi đọc nhiều bucket hoặc partition

Nếu partition theo tháng:

```sql
PRIMARY KEY (
    (tenant_id, shipment_id, event_month),
    event_time,
    event_id
)
```

Mỗi tháng là một partition riêng. Cursor của ứng dụng có thể giữ:

```text
tenant scope: SHOP-A
shipment: S-101
time range: fixed
month: 2026-11
driver paging state: page N within 2026-11
schema/query version: v1
expiry: fixed timestamp
```

Khi tháng 11 hết, ứng dụng chuyển sang tháng 10, xây statement **cho partition tháng 10** và khởi tạo paging state mới. Không lấy paging state của tháng 11 rồi áp vào tháng 10.

### 13.1. Tổng thứ tự ở nhiều partition

Nếu bucket theo các khoảng thời gian không chồng lấn và event time đúng khoảng, có thể duyệt từ tháng mới tới cũ. Nhưng nếu nhiều partitions có event times chồng nhau, phải **merge** các streams và giữ cursor/row đệm cho từng partition.

Một paging state đơn không chứa trạng thái của cả phép merge. Không tạo hàng nghìn query cùng lúc mà không giới hạn concurrency, memory, deadline và số partition. Nếu muốn timeline toàn tenant, cần cân nhắc **read model theo tenant/time** thay vì cố ép query nhiều partitions vào một pagination của Cassandra.

### 13.2. `IN` không phải sort toàn cục miễn phí

Truy vấn với nhiều partition keys hoặc `IN` có ngữ nghĩa/chi phí riêng. Không suy rằng nó cung cấp `ORDER BY event_time DESC` trên toàn bộ partitions như RDBMS. Khi cần ranking/traversal toàn cục, thiết kế bảng phục vụ truy vấn ấy trước khi quyết định fetch size.

## 14. Chọn page size theo số hàng, bytes và tail latency

| Kích thước minh họa | Lợi ích | Rủi ro |
| --- | --- | --- |
| 20–50 rows | Phù hợp UI và payload nhẹ | Nhiều round trips khi batch dài |
| 100–500 rows | Cân bằng throughput và calls | Tăng response bytes và latency |
| 1.000+ rows | Có thể giảm round trips cho row nhỏ | Memory, tombstones, timeout, tải coordinator |
| Điều chỉnh theo workload | Linh hoạt hơn | Khó test và phải giữ cursor policy rõ |

Không có con số chung cho mọi dataset; một row có vài field scalar khác nhiều so với row chứa payload lớn.

### 14.1. Fetch size khác HTTP limit

Một HTTP endpoint `limit=100` có thể thực hiện:

- **Một server page/response:** trả ít hơn 100 hàng khi server page underfill, cùng `nextCursor` nếu còn.
- **Gộp nhiều server pages:** chủ động gọi `fetchNextPage()` để cố đủ 100, có giới hạn số pages/bytes/deadline.

Hai hợp đồng này khác nhau. Cần chọn trước, không dùng `stream().limit(100)` rồi vô tình để `ResultSet` tự fetch vượt ngân sách latency.

Các giới hạn nên đặt đồng thời:
- Số hàng/page và giá trị `limit` tối đa.
- Serialized response bytes.
- Kích thước tối đa một cell/row theo schema.
- Số server pages được phép fetch trong một request.
- Deadline, cancellation và in-flight requests.
- Backpressure khi downstream chậm.

### 14.2. Đo workload thật

Đo `p50/p95/p99` cho trang đầu và trang sau, row/page distribution, bytes/page, coordinator CPU/disk/network, tombstone warnings, retries, heap/GC, concurrent requests và throughput tổng. Đừng tăng page size chỉ vì “ít round trips hơn” nếu tải lớn làm tail latency tệ đi.

## 15. Batch processing: checkpoint sau effect, không fetch vô hạn

Một batch hợp lý:

```text
cursor = load_verified_checkpoint()
while within_deadline_and_budget:
    page = read_one_cassandra_page(cursor)
    for event in page.rows:
        process_idempotently(event.eventId)
    commit_downstream_effect_and_checkpoint()
    cursor = page.nextCursor
    if cursor == null:
        finish
```

Khó khăn lớn nhất:

```text
process page N at downstream
CRASH before checkpoint N
restart -> process page N again
```

Do vậy consumer phải idempotent hoặc effect và checkpoint cần chung một ranh giới nguyên tử phù hợp. Cassandra paging state không có một cơ chế `XACK` hay “ACK page” để đảm bảo exactly-once cho MongoDB/Redis/Neo4j.

### 15.1. Async phải có backpressure

Một chuỗi `CompletionStage` gọi `fetchNextPage()` **sau khi** xử lý trang trước có thể tạo backpressure. Khi đọc nhiều shipments song song, phải có giới hạn concurrency và in-flight requests, không tạo một triệu futures rồi hy vọng driver tự giới hạn memory cho ứng dụng.

Tránh `Thread.sleep` hoặc CPU-heavy processing trong callback completion của driver. Nếu downstream chậm, tạm dừng fetch, giữ checkpoint và giới hạn retry. TTL/retention của dữ liệu Cassandra phải đủ để replay, hoặc chuyển những event cần xử lý vào workflow bền phù hợp.

### 15.2. Đừng giữ toàn bộ trang trong heap

Mỗi trang nên được chuyển đổi và giải phóng trước khi tải quá nhiều trang kế tiếp; không làm:

```java
List<Row> everyRow = new ArrayList<>();
for (Row row : session.execute(statement)) {
    everyRow.add(row); // Unbounded memory for large histories.
}
```

Một biến `ArrayList` tăng vô hạn có thể khiến GC/OOM dù driver paging đã hạn chế số hàng **truyền trên từng round trip**. Driver paging không quản lý vòng đời các list mà code tự tích lũy.


## 16. Lỗi giữa các trang và retry có giới hạn

Một câu `SELECT` là thao tác đọc, dễ retry hơn ghi có side effect. Nhưng **trang đã giao cho UI hoặc đã xử lý ở downstream** vẫn cần được theo dõi để không gây lặp hoặc kết thúc sai.

| Tình huống | Kết luận | Hành động đề xuất |
| --- | --- | --- |
| Request page đầu timeout | Chưa nhận page hợp lệ | Retry cùng statement trong deadline khi an toàn |
| Trang 1 thành công, trang 2 timeout | Trang 1 đã được giao/xử lý | Retry từ token trang 1, không tự tăng page number |
| Read unavailable/failure | Cluster/replicas không đáp ứng đọc | Phân loại lỗi theo CL/topology, không báo tập rỗng |
| Paging state invalid/mismatch | Không tiếp tục đáng tin | Trả invalid cursor/expired, cho khởi động lại |
| Schema/query version thay đổi | Token cũ có thể không dùng được | Versioning, compatibility policy hoặc reset |
| Quyền tenant bị thu hồi | Cursor cũ không còn quyền | Từ chối request dù token ký hợp lệ |
| TTL hết giữa hai request | Tập kết quả thay đổi | Công bố live-read semantics, không gọi driver lỗi |
| HTTP client hủy request | Query đang chạy có thể cần hủy | Giới hạn việc fetch tiếp vô ích |
| Deadline hết khi batch chưa xong | Kết quả chưa được xử lý hết | Giữ checkpoint và tiếp tục bằng workflow bền |

### 16.1. Retry từ điểm đã xác minh

Với UI, nếu trang 2 lỗi nhưng token trang 1 còn hợp lệ, thử lại **chính token** ấy. Không tự tăng `page=3`, vì Cassandra không định nghĩa continuation state như số trang.

Với batch, checkpoint được lưu **sau** khi trang đã xử lý. Khi retry sau crash, một số rows có thể được xử lý lại; consumer downstream cần deduplicate theo `eventId`. Nếu token không còn tương thích, có thể dùng khóa cuối của domain để phục hồi nếu thiết kế và semantics cho phép.

### 16.2. Không che lỗi Cassandra bằng response rỗng

Một anti-pattern:

```java
// Không nên:
try {
    ResultSet rs = session.execute(statement);
    return rs.all();
} catch (Exception error) {
    return List.of(); // Timeout bị biến thành "không có lịch sử".
}
```

`List.of()` là kết quả hợp lệ **chỉ khi đọc thành công và không có hàng**. Lỗi CQL, quyền truy cập, schema, server selection, timeout hoặc dữ liệu giải mã sai phải được phân loại và báo rõ. Với `executeAsync`, lỗi thường được truyền qua **CompletionStage thất bại**, nên `try/catch` bao ngoài lời gọi còn không đủ để xử lý toàn bộ.

API không được trả `items=[]`, `nextCursor=null` khi trang 2 bị timeout; người dùng sẽ hiểu toàn bộ lịch sử đã kết thúc.

### 16.3. Deadline xuyên HTTP và driver

Nếu HTTP deadline hai giây nhưng driver read timeout năm giây cộng nhiều lần retry, một query có thể tiếp tục sau khi client đã bỏ đi. Thiết kế đúng cần căn chỉnh deadline, retry budget, request timeout, mapping/serialization time và cancellation theo runtime.

Một trang timeout có thể được thử lại, nhưng khi hàng nghìn requests cùng timeout do failover, retry không kiểm soát sẽ gây tải lên cluster đang phục hồi. Có backoff/jitter, giới hạn đồng thời, giám sát và cơ chế trả lỗi trung thực.

## 17. Spring Data Cassandra: abstraction paging không thay đổi CQL

Spring Data Cassandra có repositories, `CassandraTemplate` và các abstraction query/page, nhưng cuối cùng vẫn dùng khả năng của Cassandra driver và CQL.

Một số phiên bản hỗ trợ `Slice` hoặc request phân trang dựa trên Cassandra paging state, chẳng hạn kiểu `CassandraPageRequest` trong các release phù hợp. Khi áp dụng phải kiểm tra chính xác Spring Data Cassandra release và driver được BOM quản lý.

Phân biệt:

- `Page<T>` mang ý nghĩa tổng số phần tử, có thể đòi count query.
- `Slice<T>` tập trung vào “còn trang tiếp hay không”, thường phù hợp với cursor.
- `Pageable` ở nhiều Spring Data modules gợi ý page number/offset, nhưng Cassandra **không có random offset với chi phí thấp** tương tự cơ sở dữ liệu quan hệ.
- Không lấy một ví dụ `PageRequest.of(100,20)` của Spring Data MongoDB làm bằng chứng có thể nhảy tới offset 2.000 trong Cassandra một cách tương đương.
- Repository abstraction không sửa một truy vấn thiếu partition key hoặc dựa vào `ALLOW FILTERING` tùy tiện.

### 17.1. Port độc lập với driver

```java
import java.util.List;

record EventPageRequest(
    String shipmentId,
    int requestedSize,
    String opaqueCursor
) {}

record EventPageResponse(
    List<ShipmentEventRow> items,
    String nextCursor
) {}

interface ShipmentHistoryReader {
    EventPageResponse readPage(
        String authenticatedTenantId,
        EventPageRequest request
    );
}
```

Port chỉ diễn đạt **ngữ nghĩa của trang**, không trả `PagingState`, `BoundStatement` hoặc kiểu `CassandraPageRequest` cho domain. Khi thay direct driver bằng Spring Data hoặc nâng driver, adapter vẫn có thể duy trì cùng HTTP contract.

Nếu muốn nonblocking, port có thể trả `CompletionStage<EventPageResponse>` hay kiểu reactive phù hợp, nhưng phải giữ toàn bộ tuyến xử lý tránh blocking và có timeout/cancellation/backpressure.

## 18. Quan sát paging trong production

| Metric | Cần quan sát |
| --- | --- |
| `cassandra_page_requests_total` | Tổng số page requests |
| `cassandra_first_page_latency_p95/p99` | Độ trễ trang đầu |
| `cassandra_followup_page_latency_p95/p99` | Độ trễ trang kế |
| `cassandra_rows_per_page` | Phân bố hàng/page và underfill |
| `cassandra_bytes_per_page` | Payload mạng và serialized response |
| `cassandra_pages_per_http_request` | API có vô tình fetch nhiều pages không? |
| `cassandra_cursor_invalid_total` | Token sai integrity/expiry/query hash |
| `cassandra_read_timeouts_total` | Read timeout theo consistency/query class |
| `cassandra_read_failures_total` | Unavailable/failure/schema/driver lỗi |
| `cassandra_retry_attempts_total` | Retry storm và độ ổn định |
| `cassandra_tombstone_warnings_total` | Nhiều tombstones, partition scan |
| `cassandra_batch_checkpoint_lag` | Batch chưa xử lý hết dữ liệu |
| `cassandra_batch_replayed_rows_total` | Rows được xử lý lại khi recovery |
| `cassandra_inflight_requests` | Backpressure và concurrent load |

Một số metric do application instrumentation tạo, không mặc định có sẵn trong Java driver. Không đưa nguyên paging state, access token, tenant ID hoặc shipment ID làm label metrics, vì có thể lộ thông tin và làm cardinality quá cao.

### 18.1. Tìm nguyên nhân trước khi tăng page size

- **Trang đầu nhanh, trang sau chậm:** kiểm tra partition size, tombstones, coordinator và compaction.
- **Nhiều trang trả rất ít hàng:** kiểm tra TTL, tombstones, filtering và giới hạn bytes.
- **HTTP trả 20 rows nhưng Cassandra đọc hàng nghìn:** xem automatic fetch hoặc filter sau khi materialize.
- **Heap tăng trong batch:** tìm `all()`, `collectList()` hoặc list giữ mọi row/page.
- **Cursor invalid tăng sau deploy:** kiểm tra query/version thay đổi, token signing key rotation, driver/protocol compatibility.
- **UI thấy lặp/bỏ sót:** xem khóa sort, mutation giữa hai requests, việc reuse token và nhầm lẫn giữa paging state với snapshot.

## 19. Ma trận kiểm thử tính đúng và khả năng phục hồi

Nên chạy trên Cassandra cluster thử nghiệm phù hợp với phiên bản và schema; không gây failover/tombstone storm trên production.

| ID | Thử nghiệm | Kết quả mong đợi |
| --- | --- | --- |
| C01 | Kết quả ít hơn `pageSize` và không có trang tiếp | `hasMorePages=false`, cursor null |
| C02 | Kết quả lớn hơn một page | Tiếp tục đúng bằng paging state |
| C03 | Server page ít hàng nhưng còn state | Không kết thúc vì `rows.size < pageSize` |
| C04 | Page rỗng nhưng còn state | Có thể tiếp tục hoặc áp ngân sách rõ; không báo hết sai |
| C05 | Sync `ResultSet` lặp toàn bộ | Tự fetch trang sau đúng theo driver semantics |
| C06 | `getAvailableWithoutFetching` | Chỉ lấy hàng buffered khi yêu cầu |
| C07 | Async `currentPage` | Không tự tải trang sau khi chưa gọi `fetchNextPage` |
| C08 | Hai sự kiện trùng timestamp | Dùng event ID phá hòa, không mất event |
| C09 | Client sửa một byte cursor | Token bị từ chối trước khi vào driver |
| C10 | Đổi tenant và giữ cursor | Từ chối dù signature hợp lệ |
| C11 | Đổi shipment/time range/pageSize | Query/scope mismatch |
| C12 | Cursor hết hạn | Error rõ, có hướng reset |
| C13 | Query/schema version đổi | Có compatibility hoặc từ chối có kiểm soát |
| C14 | Read timeout khi lấy trang 2 | Không kết luận toàn bộ dataset rỗng |
| C15 | Retry trang 2 với cùng token | Không nhân đôi downstream effect |
| C16 | HTTP request bị hủy | Không để driver tiếp tục fetch hàng loạt |
| C17 | Batch crash sau effects trước checkpoint | Replay/deduplicate thành công |
| C18 | TTL hết giữa hai lần fetch | Không coi missing rows là driver lỗi |
| C19 | Tombstone-heavy partition | Đo underfill, timeout và query latency |
| C20 | `LOCAL_ONE` so với `LOCAL_QUORUM` | Hiểu độ mới/latency tradeoff |
| C21 | Cluster failover/unavailable | Routing, retry budget, cursor policy đúng |
| C22 | Scan nhiều tháng/bucket | Chuyển bucket không reuse paging state cũ |
| C23 | Merge nhiều partitions | Thứ tự toàn cục đúng hoặc từ chối query không hỗ trợ |
| C24 | Page size 0, âm hoặc quá ngưỡng | Validation từ chối trước CQL |
| C25 | `ResultSet.all()` trên tập rất lớn | Test bảo vệ memory/latency regression |
| C26 | Query không bind đủ partition key | Không dùng `ALLOW FILTERING` làm lối tắt |
| C27 | Rotate signing keys của cursor | Token cũ được xử lý theo chính sách rotation |
| C28 | Downstream chậm hơn Cassandra | Concurrency cap, backpressure và checkpoint đúng |

### 19.1. Dataset có timestamp trùng

```text
Partition (SHOP-A, S-101):
  2026-11-20T09:05:00Z EVT-005 DELIVERED
  2026-11-20T09:04:00Z EVT-004 OUT_FOR_DELIVERY
  2026-11-20T09:04:00Z EVT-003 AT_HUB
  2026-11-20T09:02:00Z EVT-002 ARRIVED
  2026-11-20T09:00:00Z EVT-001 PICKED_UP

pageSize = 2
  Page 1: EVT-005, EVT-004
  Page 2: EVT-003, EVT-002
  Page 3: EVT-001
```

Bộ ID trong ví dụ là nhãn dễ đọc; khi dùng CQL thực, cột `event_id timeuuid` cần giá trị kiểu `timeuuid` hợp lệ và thứ tự clustering được kiểm tra theo chúng. Nếu keyset chỉ lưu `event_time=09:04` và điều kiện `event_time < 09:04`, sẽ mất EVT-003. Native paging hoặc keyset trên đủ cặp khóa phải tránh lỗi đó.

### 19.2. Integration test khác mock

Mock `AsyncResultSet.currentPage()` giúp test mapping, nhưng không chứng minh:
- Paging state thật có thể round-trip qua driver.
- Truy vấn phục hồi với params như cũ.
- Server page underfill khi TTL/tombstones.
- Cluster failover và consistency.
- Tuple query đúng cú pháp CQL cho schema đã triển khai.
- HTTP cursor phù hợp khi Java services chạy nhiều replicas.

Test correctness với cluster thật của môi trường thử nghiệm; test performance cần dữ liệu đủ đại diện cho partition lớn/tombstone-heavy workload.

## 20. Bài thực hành: phân trang lịch sử quét và batch đối soát

Hệ thống lưu `shipment_events` trong Cassandra. Có hai consumer:

1. **UI tracking:** xem 30 sự kiện gần nhất, cuộn tiếp, tenant auth và giới hạn payload.
2. **Batch đối soát:** duyệt nhiều tháng, cập nhật Neo4j projection, có thể resume sau crash mà không tạo effect trùng.

**Nhiệm vụ:**

1. Viết `CREATE TABLE` theo partition/clustering key và giải thích thứ tự đọc.
2. Viết prepared CQL truy vấn theo tenant, shipment và from/to; không dùng `ALLOW FILTERING` tùy tiện.
3. Minh họa `ResultSet` đồng bộ và `getAvailableWithoutFetching` để không auto-fetch quá một page.
4. Minh họa `AsyncResultSet.currentPage()`, `hasMorePages()` và `fetchNextPage()`.
5. Thiết kế opaque cursor có version, query hash, tenant scope, expiry, paging state và HMAC/mã hóa khi cần.
6. Giải thích vì sao Cassandra không có trang số 500 miễn phí; so sánh keyset với paging state.
7. Tạo dữ liệu có hai event cùng timestamp và kiểm tra cursor không bỏ sót.
8. Xử lý page dưới fetch size nhưng còn `hasMorePages=true`.
9. Thiết kế batch checkpoint và idempotency khi crash sau khi ghi Neo4j nhưng trước checkpoint.
10. Thiết kế cursor đi qua nhiều bucket tháng; cần merge khi partitions chồng lấn thế nào?
11. Chọn page size/CL theo p95/p99, payload, replica availability, tombstones và RYW.
12. Lập ít nhất 10 test cases cho invalid cursor, ACL/tenant, TTL, failover, schema upgrade, page rỗng và timeout ở trang 2.

**Tiêu chí đạt:** phân biệt **page do Cassandra trả**, **giới hạn API**, **trạng thái tiếp tục** và **bất biến nghiệp vụ**. Không công khai raw paging state hoặc giả định kết quả qua nhiều trang là một snapshot.

## 21. Checklist triển khai API phân trang Cassandra

1. Truy vấn bind đủ **partition key**, clustering range/order phục vụ đúng nghiệp vụ.
2. Partition không phình vô hạn; cân nhắc bucketing, tombstones, compaction.
3. Không giả định **OFFSET**, random page number hoặc count tổng miễn phí.
4. Hiểu `ResultSet` sync iterator có thể auto-fetch; tránh `all()` với tập lớn.
5. Dùng `AsyncResultSet` để điều khiển `currentPage/fetchNextPage`.
6. Phân biệt `pageSize` gợi ý với số hàng thực tế và HTTP limit.
7. Trả nextCursor theo paging state, không dựa vào số hàng ít hơn limit.
8. Dùng safe paging state API theo driver release; không sửa raw bytes.
9. Bảo vệ token với signature, tenant/filter binding, expiry và mã hóa khi nhạy cảm.
10. Kiểm tra quyền **mỗi request**, không dùng cursor thay authorization.
11. Có clustering key phá hòa nếu timestamp trùng.
12. Công bố consistency và việc nhiều pages **không là snapshot**.
13. Retry có giới hạn, không biến timeout thành empty page.
14. Batch có checkpoint, replay/dedup và ranh giới downstream rõ.
15. Có giới hạn page bytes, heap, concurrency, deadline và backpressure.
16. Có integration tests chạy trên Cassandra test cluster, không chỉ mock.
17. Theo dõi page latency, underfill, tombstones, cursor invalid và batch lag.
18. Xác minh Java Driver, Spring Data Cassandra và server/protocol version.
19. Cursor invalid/hết hạn có response rõ và đường restart.
20. Không dùng phân trang làm thay thế cho **data modeling theo truy vấn**.

### 21.1. Tài liệu tham khảo theo phiên bản

- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/): CQL, partition/clustering, consistency và vận hành.
- [Cassandra Java Driver 4.x paging guide](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/paging/): synchronous/async paging và paging state.
- [Cassandra Java Driver 4.x API](https://docs.datastax.com/en/drivers/java/4.17/): `ResultSet`, `AsyncResultSet`, `ExecutionInfo`, `PagingState` và statement.
- [Spring Data Cassandra Reference](https://docs.spring.io/spring-data/cassandra/reference/): repository/template/paging theo release.

Tài liệu và tổ chức sở hữu driver có thể thay đổi qua các bản phân phối. Hãy đối chiếu tài liệu **đúng release** rồi kiểm thử trên cluster tương thích; không áp dụng mã từ version khác mà không xác minh API thực tế.

**Kết luận:** Cassandra `ResultSet` đồng bộ có thể **tự lấy trang kế tiếp khi Java iterator cần dữ liệu**, còn `AsyncResultSet` cho phép **điều khiển ranh giới trang tường minh**. `PagingState` giúp tiếp tục cùng truy vấn chứ không phải page number hay snapshot, và phải được bảo vệ khi đưa qua HTTP. Một thiết kế tốt bắt đầu từ **partition/clustering key đúng mẫu đọc**, sau đó mới quyết định fetch size, consistency, cursor policy và backpressure, sao cho Java không giữ vô hạn trong heap và batch có thể khôi phục mà không nhân đôi hiệu ứng.
