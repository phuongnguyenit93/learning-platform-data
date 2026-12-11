# Ngăn mô hình N+1 và cân nhắc API nhận theo lô

## 1. Bài toán: một trang dữ liệu kéo theo hàng chục hoặc hàng trăm HTTP calls

Trong chương **Phân trang và tổng hợp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, chúng ta thiết kế HTTP client tin cậy cho ứng dụng tích hợp: URI, headers, method, phản hồi, xác thực, timeout, retry, quản lý kết nối và quan sát mạng bất thường. Khi cần tổng hợp nhiều dịch vụ để trả về một trang dữ liệu, một lỗi thiết kế phổ biến là **mô hình N+1 request**.

Giả sử endpoint của ứng dụng trả danh sách đơn hàng kèm trạng thái giao hàng:

~~~http
GET /api/orders?pageSize=50&cursor=...
Authorization: Bearer <redacted>
~~~

Ứng dụng gọi dịch vụ Order để lấy 50 đơn hàng, rồi gọi Shipping **riêng cho từng đơn**:

~~~text
1 GET /orders?pageSize=50
+ 50 GET /shipping/status/{orderId}
= 51 outbound HTTP requests cho một trang 50 đơn hàng.
~~~

Khi người dùng kéo tiếp 20 trang, ứng dụng có thể tạo hơn 1.000 HTTP calls chỉ để trình bày trạng thái vận chuyển.

Tệ hơn, nếu mỗi order lại gọi Product và Customer theo từng item, tổng số requests còn tăng theo tầng phụ thuộc. Đây là **N+1 HTTP** — gần với N+1 truy vấn cơ sở dữ liệu nhưng xảy ra qua network, với chi phí TCP/TLS, connection pool, DNS, response parsing, rate limits và retry.

### 1.1. Mục tiêu bài học

Sau bài này, người học có thể:

1. Nhận diện N+1 từ code, trace, số outbound calls và biểu đồ phụ thuộc.
2. Ước lượng chi phí request/latency khi tổng hợp một trang nhiều phần tử.
3. So sánh endpoint theo từng ID, batch endpoint, embedding/expansion, materialized read model và cache.
4. Thiết kế batch contract với giới hạn IDs, deduplication, order, per-item errors và tenant isolation.
5. Kết hợp **pagination** với **batching** mà không tải toàn bộ dataset vào memory.
6. Triển khai JDK HttpClient, Spring RestClient và WebClient ở mức phù hợp.
7. Áp bounded concurrency, backpressure, connection-pool limits, retry budget và overall deadline.
8. Phân biệt HTTP batch giảm fan-out ở client với N+1 SQL vẫn còn bên trong server.
9. Kiểm thử partial failures, duplicate/missing IDs, page drift, 429/503 và các tình huống mạng bất thường.
10. Quan sát fan-out, outbound requests trên mỗi trang, p95/p99 và chất lượng dữ liệu tổng hợp.

### 1.2. Thuật ngữ

- **Parent**: một bản ghi trong danh sách chính, ví dụ order.
- **Enrichment**: trường bổ sung lấy từ dịch vụ khác, ví dụ shipping status.
- **Fan-out**: một request cấp trên tạo nhiều requests cấp dưới.
- **N+1**: một lần lấy danh sách cộng N lần gọi bổ sung tương ứng N phần tử.
- **Batch API**: một HTTP request nhận nhiều IDs hoặc operations.
- **Pagination**: đọc tập kết quả từng trang, thường bằng cursor hoặc offset.
- **Aggregation**: kết hợp dữ liệu nhiều upstream theo một contract đầu ra.
- **Bulkhead**: giới hạn tài nguyên/concurrency cho một dependency để tránh kéo sập toàn hệ thống.

## 2. N+1 HTTP diễn ra như thế nào?

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Order API / Aggregator
    participant O as Order Service
    participant S as Shipping Service
    U->>A: GET /orders?pageSize=5
    A->>O: GET /orders?pageSize=5
    O-->>A: [o1, o2, o3, o4, o5]
    loop Mỗi order
        A->>S: GET /shipping/status/{orderId}
        S-->>A: Status for one order
    end
    A-->>U: 5 orders + 5 statuses
~~~

Với 5 phần tử, hành vi này có thể chưa gây vấn đề. Với 200 phần tử trên trang và hàng trăm requests/giây, downstream dễ bị quá tải.

### 2.1. Anti-pattern Java

~~~java
List<Order> orders = orderClient.fetchPage(pageSize, cursor);

List<OrderView> views = new ArrayList<>();
for (Order order : orders) {
    // Một network round-trip cho MỖI order:
    Shipment shipment = shippingClient.getShipment(order.id());

    views.add(new OrderView(
            order.id(),
            order.customerName(),
            shipment.status()));
}
~~~

Vấn đề không nằm ở vòng `for` tự thân. Vấn đề là **I/O ở bên trong vòng lặp chạy theo từng record**, và đường đi network này được thực hiện trên mỗi page request.

### 2.2. N+1 ẩn trong mapper hoặc lazy property

~~~java
return orders.stream()
        .map(order -> new OrderView(
                order.id(),
                order.total(),
                shipmentResolver.resolve(order.id())))
        .toList();
~~~

Nếu `shipmentResolver.resolve` thực hiện GET HTTP, dòng `map` cũng là N+1. Một số abstraction như GraphQL field resolvers, mapper, template helper, gateway facade hoặc reactive `flatMap` có thể che giấu network call.

### 2.3. Dấu hiệu vận hành

- Outbound request count tăng gần tuyến tính với số phần tử trả về.
- Trang 10 items nhanh nhưng trang 100 items chậm hơn nhiều.
- Rate limit từ downstream dù traffic inbound không cao.
- Connection pool pending/acquire tăng theo trang.
- Traces chứa hàng chục child HTTP spans cùng host và URI template.
- Một thao tác tổng hợp nhỏ tạo nhiều timeout, retries và log lines.
- Aggregate success rate giảm khi số subrequests tăng.

**Đừng kết luận “N+1” chỉ vì có nhiều HTTP calls.** Một số calls song song là hợp lý khi upstream không hỗ trợ batch, dữ liệu cần mỗi item khác nhau hoặc một số requests được cache. Hãy đo chi phí thực, fan-out và contract.

## 3. Mô hình chi phí: request count, latency và throughput

Giả sử:

- N = số records trên một trang.
- B = kích thước batch tối đa.
- L = latency trung bình của một request downstream (chỉ để minh họa).
- C = số calls đồng thời được phép tại client.
- P = số trang mà một workflow đọc.

Số network calls:

\[
R_{\mathrm{individual}}=1+N
\]

\[
R_{\mathrm{batch}}=1+\left\lceil\frac{N}{B}\right\rceil
\]

Với P trang cùng kích thước:

\[
R_{\mathrm{individual,total}}=P(1+N)
\]

\[
R_{\mathrm{batch,total}}=P\left(1+\left\lceil\frac{N}{B}\right\rceil\right)
\]

Những công thức này giả định mỗi trang có một list request và không có HTTP cache hits, retries hoặc requests bổ sung để lấy token. Trong production, **số attempts thực** có thể cao hơn.

### 3.1. Ví dụ định lượng

Trang có 100 orders, batch service cho tối đa 25 IDs:

| Phương án | List calls | Enrichment calls | Tổng calls/trang |
| --- | ---: | ---: | ---: |
| Per-item tuần tự | 1 | 100 | 101 |
| Per-item tối đa 10 đồng thời | 1 | 100 | 101 |
| Batch 25 IDs/lần | 1 | 4 | 5 |
| Embed shipping status trong list response | 1 | 0 | 1 |

**Concurrency không giảm request count**, nó chỉ có thể giảm thời gian đợi của một trang bằng cách tăng áp lực đồng thời lên downstream. Batch giảm round-trips nhưng upstream batch vẫn phải thực hiện công việc nghiệp vụ; chưa chắc giảm CPU hoặc truy vấn SQL nếu implementation server kém.

### 3.2. Ước lượng thời gian và tail latency

Với N calls tuần tự:

\[
T_{\mathrm{sequential}}\approx T_{\mathrm{list}}+\sum_{i=1}^{N}T_i
\]

Với bounded parallelism C, một ước lượng thô trong điều kiện calls độc lập và tương đối đồng đều:

\[
T_{\mathrm{parallel}}\gtrsim T_{\mathrm{list}}+
\left\lceil\frac{N}{C}\right\rceil L
\]

Batch K calls có thể có:

\[
T_{\mathrm{batch}}\approx T_{\mathrm{list}}+
\sum_{j=1}^{K}T_{\mathrm{batch},j}
\]

nếu tuần tự, hoặc phụ thuộc max/tail của K calls nếu chạy song song có giới hạn. Không thay `T_batch` bằng `L` vô điều kiện vì batch có thể tốn CPU/DB lâu hơn request đơn.

### 3.3. Khuếch đại lỗi

Nếu xác suất thành công của mỗi subrequest độc lập là p, xác suất **tất cả N** subrequests thành công xấp xỉ:

\[
P(\mathrm{all\ succeed})=p^N
\]

Với p = 0,999:

| Số subrequests | Xác suất tất cả thành công (mô hình độc lập) |
| ---: | ---: |
| 1 | 99,9% |
| 10 | khoảng 99,0% |
| 100 | khoảng 90,5% |
| 500 | khoảng 60,6% |

Đây là mô hình minh họa, không dự đoán chính xác production vì lỗi có thể tương quan theo upstream/network. Nhưng nó cho thấy chiến lược **“một subcall lỗi thì toàn bộ trang lỗi”** trở nên mong manh khi fan-out lớn.

## 4. Những cách giảm N+1: không phải lúc nào cũng cần batch mới

| Cách | Nguyên tắc | Khi phù hợp | Đánh đổi |
| --- | --- | --- | --- |
| Embed/expand | List endpoint trả luôn trường liên quan | Cùng domain/service sở hữu dữ liệu | Payload lớn hơn, coupling |
| API batch | Gửi nhiều IDs trong một request | Upstream hỗ trợ bulk lookup | Contract phức tạp, partial failures |
| Bounded fan-out | Vẫn gọi từng ID nhưng giới hạn concurrency | Không thể thay API upstream | Request count giữ nguyên |
| Read-through cache | Tránh gọi lại IDs lặp | Dữ liệu đủ ổn định, scope rõ | Freshness, invalidation |
| Materialized read model | Tập hợp trạng thái trước, khi ghi/event | Dashboard đọc nhiều, cập nhật bất đồng bộ chấp nhận | Eventual consistency, pipeline vận hành |
| Backend-for-Frontend aggregation | Hợp đồng response đúng màn hình | Nhiều clients cần một view cụ thể | Tải cho aggregator |
| Change query shape | Lấy chỉ vài fields thật sự cần | Response gốc chứa thừa | Phải kiểm contract mới |
| Page size nhỏ hơn | Giảm N trong một request | UX và upstream pagination cho phép | Nhiều page requests hơn |

Một lời giải kiến trúc thường kết hợp **phân trang + batch + cache có kiểm soát + giới hạn đồng thời**.

### 4.1. Không chuyển N+1 từ HTTP sang SQL một cách vô hình

Server hỗ trợ `POST /shipping/status:batchGet` nhưng bên trong:

~~~java
for (String id : requestedIds) {
    database.findShipmentByOrderId(id);  // 1 query / ID
}
~~~

Client giảm từ 100 HTTP calls xuống 1, nhưng server vẫn làm 100 DB queries, có thể chiếm connection pool/transaction lâu. API batch đúng cần được benchmark và tối ưu truy vấn khi thích hợp (ví dụ `WHERE order_id IN (...)`, repository bulk lookup, chunk DB parameters), đồng thời giữ auth per item.

## 5. Cân nhắc batch hay per-item: bảng quyết định

| Câu hỏi | Batch có lợi khi... | Cẩn trọng khi... |
| --- | --- | --- |
| Danh sách N lớn? | Hàng chục/hàng trăm IDs trong một trang | Chỉ 1–3 IDs, cache hit cao |
| Upstream có batch chính thức? | Định nghĩa max items, errors và semantics rõ | API không có, phải tự viết gateway |
| Kích thước mỗi response? | Metadata nhỏ/medium cho mỗi ID | Binary payload lớn cần streaming riêng |
| Concurrency/quota? | Một call chứa nhiều items nhưng vẫn tính hợp lý trong quota | Vendor tính quota per item hoặc giới hạn payload chặt |
| Partial failure? | Có per-item result và error codes rõ | Chỉ trả 500 cho cả batch |
| Độ mới dữ liệu? | Cho phép snapshot/gộp hợp lý | Mỗi ID phải có freshness/transaction khác nhau |
| ID trùng lặp? | Dedupe giúp giảm truy vấn | Mỗi occurrence cần side effect riêng |
| Authentication? | Mọi ID cùng principal/scope | IDs của nhiều tenants/scopes |
| Operation semantics? | Bulk **read** thuần hoặc idempotent contract | Bulk write có side effects khó rollback |
| Cache? | Server có khả năng batch cache lookup | Caching GET từng ID hiệu quả hơn |

Không có chuẩn HTTP nào tự động định nghĩa “batch endpoint”: các đường dẫn `/batch`, `:batchGet` hoặc GraphQL/DataLoader là **application conventions**, phải công bố trong API contract.

## 6. Hai kiểu API nhận theo lô

### 6.1. GET với nhiều IDs

~~~http
GET /v1/shipping/status?orderId=o-17&orderId=o-18&orderId=o-19 HTTP/1.1
Host: shipping.partner.example
Accept: application/json
~~~

Ưu điểm: là retrieval qua GET, thuận lợi cho HTTP caching/observability nếu API và cache key đúng. Nhược điểm: URL dài, query parameters có giới hạn ở gateway/proxy, log có thể chứa IDs nhạy cảm, thứ tự/duplicate params cần contract.

Không tùy tiện tạo một GET body chứa JSON danh sách IDs; RFC 9110 không định nghĩa semantics chung cho GET content và nhiều intermediary có thể từ chối.

### 6.2. POST cho batch lookup

~~~http
POST /v1/shipping/status:batchGet HTTP/1.1
Host: shipping.partner.example
Content-Type: application/json
Accept: application/json

{"orderIds":["o-17","o-18","o-19"]}
~~~

Ưu điểm: request JSON rõ, không phụ thuộc URL length, dễ thêm selector/filter. Nhược điểm: dù đây là **read-only nghiệp vụ**, POST **không được mặc định coi idempotent/cachable giống GET** ở HTTP transport và generic retry libraries. Contract cần nói rõ đây là bulk read không có side effect, retry safe ở mức API nào, giới hạn size, timeout và caching policy riêng.

### 6.3. Một response hữu ích

~~~json
{
  "results": [
    {"orderId":"o-17","status":"OK","shipment":{"state":"IN_TRANSIT"}},
    {"orderId":"o-18","status":"NOT_FOUND","shipment":null},
    {"orderId":"o-19","status":"OK","shipment":{"state":"DELIVERED"}}
  ],
  "snapshotVersion":"shipments-2478"
}
~~~

Response contract cần định nghĩa:

- ID nào được yêu cầu và ID nào thực sự có kết quả.
- Per-item statuses: OK, NOT_FOUND, FORBIDDEN (nếu an toàn để tiết lộ), TEMPORARY_ERROR.
- Thứ tự mảng result có được bảo đảm hay không.
- Duplicate IDs trong input được xử lý ra sao.
- Có snapshot/version/timestamp đồng nhất không.
- Max IDs, max bytes và deadline.
- Authentication/authorization cho **từng ID**, không chỉ toàn endpoint.
- HTTP-level 400/401/403/429/5xx khác per-item error như thế nào.

**Không mặc định dùng HTTP 207 Multi-Status cho mọi batch.** 207 bắt nguồn từ WebDAV; nếu ứng dụng muốn dùng, phải định nghĩa JSON body contract rõ. HTTP 200 kèm per-item statuses cũng là một lựa chọn, miễn không che lỗi transport và business.

## 7. Batch request có thể nhỏ nhưng vẫn nguy hiểm

Một request chứa 5.000 IDs có thể:

- Vượt giới hạn payload/gateway.
- Tiêu thụ quá nhiều memory, CPU hoặc connection ở server.
- Kích hoạt SQL IN clause quá lớn, lock/transaction dài.
- Vượt time budget và làm client phải retry **toàn batch**.
- Làm response lớn và parser giữ nhiều dữ liệu trên heap.
- Vượt quota vendor mặc dù HTTP call count chỉ là 1.
- Tạo cạnh tranh tài nguyên giữa tenants.

**Batch size là giới hạn vận hành và hợp đồng**, không phải “càng lớn càng tốt”.

### 7.1. Cách chọn cỡ batch ban đầu

Giả sử một trang 100 IDs, max batch B=25:

~~~text
Page 100 IDs
    ├─ Batch 1: IDs 1–25
    ├─ Batch 2: IDs 26–50
    ├─ Batch 3: IDs 51–75
    └─ Batch 4: IDs 76–100
~~~

Bắt đầu từ max size nhà cung cấp quy định, đo latency/p95, payload bytes, error/retry rate và số requests. Nếu server có giới hạn 100 IDs nhưng chỉ cho 64 KiB request body, cả **item count** lẫn **byte size** đều phải được enforce.

### 7.2. Không chia trộn nhiều security contexts

Không gộp IDs của tenant A và tenant B vào cùng một batch mang token của tenant A, ngay cả khi cách này làm ít HTTP calls hơn. Batching chỉ nên diễn ra trong **cùng authentication/audience/tenant/trust context**. Nếu nhiều người dùng khác nhau gọi cùng aggregator, cache/dedupe cũng cần partition theo quyền.

## 8. Chunk, dedupe và khôi phục thứ tự kết quả

Trang đầu vào có thể chứa ID trùng lặp:

~~~text
[o-17, o-18, o-17, o-19, o-18]
~~~

Đối với **bulk read** theo ID, có thể chỉ gửi:

~~~text
[o-17, o-18, o-19]
~~~

rồi map result về **từng occurrence** ở đầu ra. Nếu use case là bulk write có side effect, dedupe không mặc nhiên đúng vì hai occurrences có thể là hai business operations khác nhau.

### 8.1. Hàm chia theo lô an toàn với input bounded

~~~java
import java.util.ArrayList;
import java.util.List;

public static <T> List<List<T>> partition(
        List<T> items, int batchSize) {

    if (batchSize < 1) {
        throw new IllegalArgumentException(
                "batchSize must be positive");
    }

    List<List<T>> batches = new ArrayList<>();

    for (int start = 0; start < items.size(); start += batchSize) {
        int end = Math.min(start + batchSize, items.size());
        batches.add(List.copyOf(items.subList(start, end)));
    }

    return List.copyOf(batches);
}
~~~

Hàm này dành cho **một trang đã giới hạn kích thước**, không nên nhận 10 triệu IDs rồi tạo mọi chunks trong RAM. Với dataset cực lớn, dùng lazy batches, stream theo page và backpressure.

### 8.2. Map theo ID thay vì tin thứ tự response

Client không nên giả định result ở vị trí i tương ứng requested ID ở vị trí i nếu hợp đồng không bảo đảm điều đó. Ưu tiên xử lý:

~~~java
Map<String, ShipmentResult> byOrderId = new HashMap<>();
for (ShipmentResult result : response.results()) {
    String id = result.orderId();
    if (!requestedIds.contains(id)) {
        throw new IllegalStateException(
                "Unexpected ID in batch response");
    }
    if (byOrderId.putIfAbsent(id, result) != null) {
        throw new IllegalStateException(
                "Duplicate ID in batch response");
    }
}
~~~

Sau đó iterate theo danh sách order gốc để bảo toàn thứ tự, xử lý ID trùng và đánh dấu kết quả thiếu. `ShipmentResult` và `response.results()` là ví dụ DTO do ứng dụng định nghĩa.

### 8.3. Thiếu kết quả không phải “shipment DELIVERED mặc định”

Nếu order o-18 không có trong response, phải phân biệt:

- NOT_FOUND được upstream khai báo.
- Upstream bỏ sót ID ngoài hợp đồng.
- Partial error có reason rõ.
- Request bị cắt/timeout và batch response không đáng tin.
- ID không thuộc quyền truy cập.

Không biến các trường hợp này thành status “OK” hoặc số lượng `0`, vì dữ liệu giả có thể gây quyết định nghiệp vụ sai.

## 9. Batch cùng pagination: một trang là đơn vị làm việc hợp lý

Một workflow có thể:

1. Lấy một page orders kích thước P.
2. Trích xuất IDs cần enrichment.
3. Dedupe; chia thành chunks B.
4. Gọi batch API với concurrency C đã giới hạn.
5. Validate results, merge đúng thứ tự.
6. Trả một page response có nextCursor và metadata.
7. Chỉ khi consumer yêu cầu trang tiếp theo mới tải tiếp.

~~~mermaid
flowchart TD
    A["GET page Order Service"] --> B["Validate pageSize/cursor"]
    B --> C["Extract IDs from this page"]
    C --> D["Deduplicate IDs within auth scope"]
    D --> E["Chunk IDs with maxItems/maxBytes"]
    E --> F["Call Shipping batch API with bounded concurrency"]
    F --> G["Validate per-item status and returned IDs"]
    G --> H["Merge into original order and preserve pagination cursor"]
    H --> I["Return page + nextCursor + partial/error policy"]
    I --> J{"Caller requests next page?"}
    J -- "Có" --> A
    J -- "Không" --> K["Stop, release resources"]
~~~

### 9.1. Vì sao không gom mọi pages trước rồi mới batch?

Nếu một report có 100.000 orders, việc tải toàn bộ trang vào memory rồi gọi batch sẽ phá vỡ phân trang, tăng latency to first result và làm khó cancellation. Đừng viết:

~~~java
// Anti-pattern: lấy hết tất cả pages vào memory.
List<Order> everyOrder = new ArrayList<>();
while (cursor != null) {
    Page<Order> page = fetchPage(cursor);
    everyOrder.addAll(page.items());
    cursor = page.nextCursor();
}
// Bây giờ mới gọi enrichment cho 100.000 IDs.
~~~

Có thể xử lý từng page độc lập hoặc một sliding window gồm vài pages nếu throughput thực sự cần và có memory/consistency budget rõ.

### 9.2. Cursor và offset

| Cơ chế | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Offset + limit | Dễ debug và nhảy trang | Khi dữ liệu thêm/xóa, có thể skip/duplicate; truy vấn offset cao tốn |
| Cursor/keyset | Ổn định hơn với ordering được xác định | Cursor opaque, phải xử lý expiry/scope |
| Snapshot token | Có thể bảo đảm nhiều pages cùng data version nếu upstream hỗ trợ | Cần TTL, storage và consistency contract |
| Page number + total count | Phù hợp UI truyền thống | Count có thể stale/đắt |

Batching không tự sửa page drift do offset. Muốn tổng hợp nhất quán giữa pages và upstreams, cần snapshot contract hoặc chấp nhận eventual consistency có mô tả rõ.

### 9.3. Bẫy dừng phân trang

Không suy `items.size() < pageSize` nghĩa là hết pages nếu API trả `nextCursor` rõ. Không suy `totalCount` cố định nếu upstream cập nhật dữ liệu liên tục. Định nghĩa:

- Dừng khi `nextCursor == null` theo hợp đồng.
- Giới hạn max pages, total items, wall-clock deadline.
- Phát hiện cursor lặp/không tiến để tránh infinite loop.
- Không gửi lại một cursor của tenant khác; cursor là opaque, có thể chứa thông tin nhạy cảm.

## 10. Batch contract: trạng thái HTTP và lỗi từng phần tử

Một batch endpoint cần phân biệt **HTTP request status** với **kết quả của từng ID**. Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "results": [
    {"orderId":"o-17","outcome":"OK","state":"IN_TRANSIT"},
    {"orderId":"o-18","outcome":"NOT_FOUND","state":null},
    {"orderId":"o-19","outcome":"TEMPORARY_ERROR","state":null}
  ]
}
~~~

HTTP 200 báo **request batch được xử lý theo contract**, không có nghĩa tất cả items đã thành công. Vì vậy không chỉ check `response.statusCode() == 200` rồi gán tất cả `state="DELIVERED"`.

| Cấp lỗi | Ví dụ | Hành động client |
| --- | --- | --- |
| Transport | DNS, TLS, timeout | Có thể retry whole batch nếu read-safe và còn deadline |
| HTTP 400 | JSON hoặc size sai | Không retry mù, sửa request |
| HTTP 401/403 | Token/quyền sai | Không chuyển sang credential khác của tenant |
| HTTP 429 | Rate limit | Retry-After, rate budget |
| HTTP 503 | Upstream quá tải | Backoff/jitter, max attempts |
| Item OK | Shipment tìm thấy | Dùng giá trị |
| Item NOT_FOUND | Không có shipment | Hiển thị đúng trạng thái không tìm thấy |
| Item TEMPORARY_ERROR | Một lookup lỗi tạm thời | Selective retry nếu contract cho phép |
| Missing item | Kết quả không xuất hiện trong response | Contract error hoặc partial theo protocol rõ |
| Duplicate/unrequested item | Response sai ID | Không merge mù; reject/alert |

### 10.1. All-or-nothing hay partial?

**Strict response:** fail toàn trang khi bất kỳ trường bắt buộc nào không có, phù hợp tài chính hoặc phân quyền.

**Best effort:** trả phần có sẵn, kèm `partial=true` và per-item error; phù hợp UI phụ trợ. Không chuyển `NOT_FOUND` hoặc `TEMPORARY_ERROR` thành một giá trị “OK” mặc định.

**Cached fallback:** chỉ dùng nếu cache còn đủ mới và đúng security scope. Stale không được dùng để né authorization.

**Deferred enrichment:** trả danh sách trước, trạng thái phụ được tải bằng request hoặc job khác. Giảm thời gian phản hồi đầu nhưng tăng complexity ở UI/API.

### 10.2. HTTP 207 có cần không?

`207 Multi-Status` xuất phát từ WebDAV (RFC 4918). Một JSON batch API tùy biến không bắt buộc dùng 207; dùng 200 với per-item statuses là một hợp đồng hợp lệ nếu được tài liệu hóa. Chọn mã và shape nhất quán, đừng giả định HTTP client tự hiểu lỗi từng item.

## 11. Spring RestClient: gọi batch theo chunk và ghép đúng ID

Giả định Shipping Service có endpoint `POST /v1/shipments:batchGet` (chỉ đọc), tối đa 25 IDs. DTO Java 17 minh họa:

~~~java
record Order(String id, String customerName) {}
record OrderPage(List<Order> items, String nextCursor) {}

record ShippingBatchRequest(List<String> orderIds) {}
record ShippingItem(
        String orderId, String outcome, String state) {}
record ShippingBatchResponse(List<ShippingItem> results) {}

record OrderView(
        String id, String customerName,
        String shippingOutcome, String shippingState) {}
record OrderViewPage(
        List<OrderView> items, String nextCursor) {}
~~~

Code gateway hoàn chỉnh về mặt flow đồng bộ, còn timeout/retry/cache và error mapping được cấu hình ở tầng client:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class OrderViewGateway {
    private final RestClient orderClient;
    private final RestClient shippingClient;

    public OrderViewGateway(
            RestClient orderClient,
            RestClient shippingClient) {
        this.orderClient = orderClient;
        this.shippingClient = shippingClient;
    }

    public OrderViewPage getPage(String cursor, int limit) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid limit");
        }

        OrderPage page = orderClient.get()
                .uri(builder -> builder.path("/v1/orders")
                        .queryParam("limit", limit)
                        .queryParamIfPresent(
                                "cursor", Optional.ofNullable(cursor))
                        .build())
                .retrieve()
                .body(OrderPage.class);

        if (page == null || page.items() == null ||
                page.items().size() > limit) {
            throw new IllegalStateException("Invalid Order page");
        }

        LinkedHashSet<String> unique = new LinkedHashSet<>();
        for (Order row : page.items()) {
            if (row == null || row.id() == null ||
                    !row.id().matches("[A-Za-z0-9_-]{1,64}")) {
                throw new IllegalStateException("Invalid order ID");
            }
            unique.add(row.id());
        }

        List<String> ids = List.copyOf(unique);
        Map<String, ShippingItem> byId = new HashMap<>();

        for (List<String> chunk : partition(ids, 25)) {
            ShippingBatchResponse response =
                    shippingClient.post()
                            .uri("/v1/shipments:batchGet")
                            .contentType(
                                    MediaType.APPLICATION_JSON)
                            .body(new ShippingBatchRequest(chunk))
                            .retrieve()
                            .body(ShippingBatchResponse.class);

            if (response == null ||
                    response.results() == null) {
                throw new IllegalStateException(
                        "Missing Shipping batch response");
            }

            Set<String> requested = new HashSet<>(chunk);
            for (ShippingItem item : response.results()) {
                if (item == null || item.orderId() == null ||
                        !requested.contains(item.orderId())) {
                    throw new IllegalStateException(
                            "Unexpected returned ID");
                }
                if (item.outcome() == null ||
                        !Set.of("OK", "NOT_FOUND",
                                "TEMPORARY_ERROR")
                                .contains(item.outcome())) {
                    throw new IllegalStateException(
                            "Unknown item outcome");
                }
                if (byId.putIfAbsent(
                        item.orderId(), item) != null) {
                    throw new IllegalStateException(
                            "Duplicate returned ID");
                }
            }
        }

        if (byId.size() != ids.size()) {
            throw new IllegalStateException(
                    "Incomplete batch response");
        }

        List<OrderView> merged = new ArrayList<>();
        for (Order row : page.items()) {
            ShippingItem shipment = byId.get(row.id());
            merged.add(new OrderView(
                    row.id(), row.customerName(),
                    shipment.outcome(), shipment.state()));
        }

        return new OrderViewPage(
                List.copyOf(merged), page.nextCursor());
    }

    private static <T> List<List<T>> partition(
            List<T> values, int size) {
        List<List<T>> result = new ArrayList<>();
        for (int i = 0; i < values.size(); i += size) {
            result.add(List.copyOf(values.subList(
                    i, Math.min(i + size, values.size()))));
        }
        return result;
    }
}
~~~

### 11.1. Tại sao cách này loại bỏ N+1 ở tầng HTTP?

Trang 100 orders có tối đa bốn calls tới Shipping (25 IDs/batch), không phải 100 calls. Dùng `LinkedHashSet` để bỏ ID trùng mà vẫn giữ thứ tự lần đầu xuất hiện; khi trả view, iterate theo **page.items() gốc** để giữ thứ tự và duplicate occurrences.

Kết quả được ghép bằng `orderId`, không dựa vào thứ tự mà server trả. Client reject duplicate/missing/unrequested IDs trước khi trả data.

### 11.2. Giới hạn ví dụ

1. Đây là **read-only batch**; POST không mặc nhiên idempotent theo RFC 9110, chỉ retry nếu API contract xác nhận an toàn.
2. Client phải được cấu hình fixed base URL, auth đúng tenant, TLS, timeout, redirect policy và max response bytes.
3. Đoạn code hiện tuần tự giữa các chunks; thường đủ với bốn batch calls nhỏ. Chỉ song song hóa sau đo benchmark.
4. Chưa xử lý selective retry cho `TEMPORARY_ERROR`; tầng domain chọn strict/partial policy.
5. Chưa có total deadline, circuit breaker, quota và cache; những lớp này cần trong production.
6. Phải kiểm `NOT_FOUND` có đúng semantics, không tự gán shipment state như thành công.
7. Nếu server có batch result pagination, code phải đọc theo protocol đó, không giả định một response có đủ IDs.
8. Đảm bảo upstream không trả thông tin trái quyền; việc ID thuộc requested set **chưa đủ** thay authorization per ID.

## 12. WebClient: bounded concurrency khi gọi nhiều batches

Spring WebClient + Reactor cho phép chạy đồng thời các batch calls với giới hạn rõ. Ví dụ sau dùng DTO mục 11 và helper validation `mergeById(...)` do ứng dụng triển khai.

~~~java
import java.time.Duration;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Optional;

import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Mono<OrderViewPage> getPageReactive(
        WebClient orders,
        WebClient shipping,
        String cursor,
        int limit) {

    if (limit < 1 || limit > 100) {
        return Mono.error(
                new IllegalArgumentException("Invalid limit"));
    }

    return orders.get()
            .uri(builder -> builder.path("/v1/orders")
                    .queryParam("limit", limit)
                    .queryParamIfPresent(
                            "cursor", Optional.ofNullable(cursor))
                    .build())
            .retrieve()
            .bodyToMono(OrderPage.class)
            .switchIfEmpty(Mono.error(
                    new IllegalStateException("Missing page")))
            .flatMap(page -> {
                if (page.items() == null ||
                        page.items().size() > limit) {
                    return Mono.error(
                            new IllegalStateException(
                                    "Invalid page"));
                }

                LinkedHashSet<String> unique =
                        new LinkedHashSet<>();
                for (Order row : page.items()) {
                    if (row == null || row.id() == null ||
                            !row.id().matches(
                                    "[A-Za-z0-9_-]{1,64}")) {
                        return Mono.error(
                                new IllegalStateException(
                                        "Invalid ID"));
                    }
                    unique.add(row.id());
                }

                List<List<String>> chunks =
                        partition(List.copyOf(unique), 25);

                return Flux.fromIterable(chunks)
                        .flatMap(chunk -> shipping.post()
                                .uri("/v1/shipments:batchGet")
                                .contentType(
                                        MediaType.APPLICATION_JSON)
                                .bodyValue(
                                        new ShippingBatchRequest(chunk))
                                .retrieve()
                                .bodyToMono(
                                        ShippingBatchResponse.class),
                                4) // <= 4 active batches
                        .collectList()
                        .map(results -> mergeById(
                                page, unique, results));
            })
            .timeout(Duration.ofSeconds(5));
}
~~~

`partition` ở mục 8, `mergeById` là helper domain phải kiểm được: mỗi ID đã yêu cầu có một kết quả, status hợp lệ, ID không thuộc requested set bị từ chối, duplicates không hợp lệ, và output theo thứ tự page gốc. Không để helper chỉ zip hai lists theo index.

### 12.1. Tại sao collectList ở đây không phải unbounded aggregation?

Một page được giới hạn tối đa 100 items và batch size 25, nên tối đa bốn batch responses. `collectList()` ở đây gom **số responses hữu hạn** của một page, không gom tất cả pages hay mọi hàng của một dataset. Nếu page size tăng hoặc mỗi batch trả nội dung lớn, cần giám sát codec memory và tổng response bytes.

### 12.2. flatMap không giữ thứ tự responses

Kết quả batch thứ tư có thể về trước batch thứ nhất. Vì vậy `mergeById` phải map dựa trên key; không được giả định results[0] là kết quả của chunk đầu. Nếu thực sự cần giữ thứ tự phát mà vẫn muốn overlap, cân nhắc `flatMapSequential`; nếu muốn tuần tự dùng `concatMap`.

### 12.3. Bounded concurrency khác tổng quota

Tham số `4` chỉ giới hạn số batch publishers đang active cho **một subscription**. Với 200 inbound requests đồng thời, lý thuyết có thể có 800 outstanding batches trước khi các layers khác giới hạn. Cần bulkhead/rate limiter **dùng chung cho dependency**, connection pool limits và queue capacity rõ.

### 12.4. Hủy, timeout và thread affinity

`timeout(Duration.ofSeconds(5))` giới hạn subscription operation này; connector phải propagate cancellation và giải phóng response/pooled buffers. Không thực hiện blocking RestClient call trực tiếp trên Reactor Netty event-loop. Nếu cần client blocking, chuyển sang bounded worker pool và đặt bulkhead.

## 13. JDK HttpClient: một JSON batch request

JDK HttpClient hỗ trợ POST JSON trực tiếp. Ví dụ dùng Jackson để serialize/deserialize; Java records dành cho request và response:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;

record BatchGetRequest(List<String> orderIds) {}
record BatchGetResponse(List<ShippingItem> results) {}

BatchGetResponse callBatch(
        HttpClient client,
        ObjectMapper mapper,
        List<String> ids) throws Exception {

    if (ids.isEmpty() || ids.size() > 25) {
        throw new IllegalArgumentException("Bad batch size");
    }
    for (String id : ids) {
        if (id == null ||
                !id.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Bad ID");
        }
    }

    byte[] json = mapper.writeValueAsBytes(
            new BatchGetRequest(List.copyOf(ids)));
    if (json.length > 16 * 1024) {
        throw new IllegalArgumentException(
                "Batch request too large");
    }

    HttpRequest request = HttpRequest.newBuilder(
            URI.create("https://shipping.partner.example"
                    + "/v1/shipments:batchGet"))
            .header("Accept", "application/json")
            .header("Content-Type", "application/json")
            .timeout(Duration.ofSeconds(5))
            .POST(HttpRequest.BodyPublishers.ofByteArray(json))
            .build();

    HttpResponse<byte[]> response = client.send(
            request, HttpResponse.BodyHandlers.ofByteArray());

    if (response.statusCode() != 200) {
        throw new IllegalStateException(
                "Shipping HTTP " + response.statusCode());
    }

    // Ví dụ chỉ phù hợp batch JSON nhỏ.
    // Production phải giới hạn ACTUAL response bytes.
    return mapper.readValue(
            response.body(), BatchGetResponse.class);
}
~~~

`BodyHandlers.ofByteArray()` gom toàn bộ response vào heap, nên **không đủ an toàn** nếu upstream có thể trả body không giới hạn. Production nên dùng `BodyHandlers.ofInputStream()` và đọc tối đa MAX_RESPONSE_BYTES + 1, đóng stream khi quá giới hạn, hoặc một bounded BodySubscriber. Không mặc định response nhỏ chỉ vì input có 25 IDs.

### 13.1. Dùng chung transport

~~~java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(3))
        .build();
~~~

HTTP/2 multiplexing và connection pooling giúp giảm overhead transport, nhưng **không biến 100 GET per-item thành một batch**. Không tạo HttpClient mới cho mỗi batch; quản lý lifecycle theo ứng dụng.

## 14. Khi upstream không có batch: bounded fan-out

Nếu Shipping chỉ hỗ trợ `GET /status/{id}`, client vẫn phải gọi N IDs. Giải pháp chuyển tiếp:

1. Dedupe trong một principal/scope.
2. Giới hạn số HTTP calls đang active bằng bulkhead, ví dụ 8.
3. Reuse HTTP client/connection pool.
4. Áp per-call timeout và overall page deadline.
5. Rate limit, circuit breaker và retry theo loại lỗi.
6. Cache các IDs có freshness và authorization policy phù hợp.
7. Thu thập số fan-out calls và tail latency để đàm phán API batch.

Trong WebClient:

~~~java
Flux<Shipment> statuses = Flux.fromIterable(pageIds)
        .flatMap(id -> webClient.get()
                .uri("/v1/shipping/status/{id}", id)
                .retrieve()
                .bodyToMono(Shipment.class),
                8); // 8 active per subscription
~~~

Vẫn là N HTTP calls, chỉ giảm thời gian chờ nếu downstream chịu được. Không dùng `orders.parallelStream()` hay `CompletableFuture.supplyAsync(...)` không có bounded executor/bulkhead rồi tưởng đã giải quyết N+1. Một fixed-size executor nhưng queue unbounded cũng có thể gây memory pressure.

## 15. Bulkhead, rate limit và deadline: không có một limit nào đủ

Giảm request count là quan trọng nhưng nếu mọi request inbound gửi nhiều batches đồng thời, upstream vẫn có thể quá tải.

| Giới hạn | Mục đích | Giá trị minh họa |
| --- | --- | --- |
| Max page size | Không lấy vô hạn parent records | 100 |
| Max batch items | Giảm query/payload cost | 25 |
| Max request/response bytes | Tránh body quá lớn | 16/256 KiB |
| Active batches per page | Bounded local fan-out | 4 |
| Global active batches | Chặn toàn bộ ứng dụng flood upstream | 24 |
| HTTP pool connections/streams | Giới hạn transport resources | Theo benchmark |
| Pool/bulkhead acquire wait | Không queue vô hạn | 200 ms |
| Rate limit | Số HTTP calls hoặc IDs mỗi giây | Theo quota vendor |
| Connect timeout | Chờ DNS/TCP/TLS phù hợp | Vài giây theo SLO |
| Per-attempt deadline | Không đợi một exchange quá lâu | Theo upstream SLO |
| Overall page deadline | Gồm list, batches, backoff, merge | 5 giây |
| Max retries | Chặn retry storm | 0–2 tùy lỗi |

Các giá trị đều minh họa; hệ thống thật phải đo p95/p99, response size, concurrent traffic và rate-limit policy của vendor.

### 15.1. Bounded concurrency per page không có nghĩa global bounded

`flatMap(..., 4)` giới hạn bốn batches **trong một subscription**. Nếu 100 requests inbound cùng gọi, có thể tạo tới 400 batch operations. Phải bổ sung dependency-wide bulkhead với queue bounded và permit timeout, cùng connection-pool limits và rate limiter.

### 15.2. Concurrency quá cao làm p99 xấu

Tăng concurrency có thể giảm latency lúc tải nhẹ, nhưng khi upstream/pool bị bão hòa, queue wait, timeouts và retries làm p99 tăng. Tối ưu dựa trên benchmark và upstream quota, không dựa trên “càng nhiều threads càng nhanh”.

### 15.3. Deadline tổng cho một page

Nếu inbound SLO là 3 giây mà Order list mất 0,9 giây, Shipping có hai attempts mỗi attempt 2 giây cộng backoff 0,5 giây, tổng có thể quá 5 giây nếu từng lần gọi reset timeout. Mỗi bước phải lấy **remaining budget**, không cho retries kéo dài vô hạn.

### 15.4. Backpressure và memory

Ngay cả `Flux` còn có queues/prefetch, codecs và kết quả batches chưa merge. Max page size, batch count, per-response body cap, concurrency và số subscriptions đồng thời cùng quyết định memory. Đừng dùng `collectList()` của mọi pages hoặc tạo một danh sách hàng triệu IDs trước khi batch.

## 16. Retry whole batch hay retry từng item lỗi?

### 16.1. Lỗi cấp HTTP

HTTP 503/429 hoặc timeout có thể khiến không có per-item results hợp lệ. Có thể retry **whole batch** nếu hợp đồng xác nhận đây là bulk read an toàn/retry-safe và còn deadline, rate budget.

**POST không mặc nhiên idempotent theo RFC 9110**, dù endpoint có hậu tố `:batchGet`. Không cho generic retry library lặp POST dựa trên tên endpoint. Cần hợp đồng xác nhận semantics và body replayability.

### 16.2. Lỗi từng item

Với 25 results, nếu 24 OK và 1 TEMPORARY_ERROR:

1. Giữ các kết quả OK đã kiểm.
2. Retry chỉ ID transient được phép.
3. Giới hạn số attempts của ID và toàn page.
4. Dùng backoff/jitter, tôn trọng Retry-After khi có.
5. Không retry NOT_FOUND/INVALID/FORBIDDEN như transient error.
6. Khi hết budget, trả partial/fail theo contract rõ.

Không gửi lại toàn 25 IDs nếu một phần nhỏ lỗi, trừ khi upstream không hỗ trợ partial semantics hoặc một consistency requirement buộc dùng toàn snapshot.

### 16.3. 429 và Retry-After

`Retry-After` có thể là delta seconds hoặc HTTP-date. Nếu thời gian chờ vượt remaining deadline thì trả rate-limited outcome; đừng giữ tasks/thread vô hạn. Không đổi account hoặc token để né vendor quota.

### 16.4. Retry amplification qua nhiều tầng

Nếu aggregator retry 2 lần, HTTP proxy cũng retry 2 và transport lại retry, một logical batch call có thể tạo nhiều physical attempts hơn dự kiến. Chọn owner của retry, đếm network attempts và dùng budget tập trung.

### 16.5. Bulk write hoàn toàn khác

Một `POST /payments:batchCreate` có side effects. Timeout không chứng minh server chưa commit. Retry cần idempotency key **cho từng operation**, dedupe, transaction/reconciliation và trả kết quả từng item. Không dùng chính sách batch read cho batch mutations.

## 17. Partial failure và response contract của aggregator

Một page 50 orders có 47 shipping statuses OK, 3 lỗi tạm thời.

| Chiến lược | Hành vi | Đánh đổi |
| --- | --- | --- |
| Strict | Trả lỗi toàn page | Không phát dữ liệu thiếu; giảm availability |
| Best effort | Trả page và đánh dấu 3 items lỗi | UI còn dùng được, cần contract rõ |
| Cached fallback | Dùng cache đúng scope và freshness | Có thể stale |
| Deferred enrichment | Trả order page trước, bổ sung shipping sau | Tăng client coordination |
| Criticality-based | Field bắt buộc fail, phụ trợ có error indicator | Cần phân loại trường |

Ví dụ partial response:

~~~json
{
  "items": [
    {"orderId":"o-17","shipping":{"outcome":"OK","state":"IN_TRANSIT"}},
    {"orderId":"o-18","shipping":{"outcome":"TEMPORARY_ERROR","state":null}}
  ],
  "partial": true,
  "errors": [
    {"dependency":"shipping","resourceId":"o-18","code":"UPSTREAM_UNAVAILABLE"}
  ],
  "nextCursor": "opaque-next-token"
}
~~~

Không che lỗi quyền truy cập, contract violation hoặc duplicate/unrequested ID bằng best-effort output. Không trả internal IP/host, raw tokens, stack traces cho caller.

## 18. Tính nhất quán: batch không phải distributed transaction

~~~mermaid
sequenceDiagram
    participant A as Aggregator
    participant O as Order Service
    participant S as Shipping Service
    A->>O: GET page with cursor
    O-->>A: Orders at time t1
    Note over O,S: Shipping data changes
    A->>S: Batch statuses for IDs
    S-->>A: Statuses at time t2
    A-->>A: Merge data from t1 and t2
~~~

Batch giảm network calls nhưng không tự bảo đảm dữ liệu Order và Shipping cùng một snapshot. Nếu nghiệp vụ yêu cầu nhất quán, cần snapshot/version token được hỗ trợ bởi các services, materialized read model hoặc mô hình “as-of” được tài liệu hóa.

### 18.1. Cursor, offset và page drift

Offset pagination có thể skip/duplicate khi dữ liệu chèn/xóa giữa hai trang. Cursor/keyset thường giúp ổn định hơn nếu sorting/consistency contract đúng, nhưng vẫn có expiry, security scope và khả năng lặp cursor. Giới hạn max pages/items, deadline và phát hiện cursor không tiến.

### 18.2. Trạng thái chuyển tiếp

Order có thể đã tạo nhưng shipment chưa có; `NOT_FOUND` có thể là trạng thái nghiệp vụ bình thường. Đừng gán `state=DELIVERED` hoặc `quantity=0` chỉ để lấp null; trả outcome riêng theo hợp đồng.

## 19. Security: IDs trong batch không tự có quyền

Batch endpoint dễ bị **Broken Object Level Authorization (BOLA/IDOR)** nếu chỉ kiểm token ở request rồi query toàn bộ IDs.

~~~http
POST /v1/shipments:batchGet HTTP/1.1
Authorization: Bearer <tenant-A-token>
Content-Type: application/json

{"orderIds":["tenantA-o17","tenantB-o92"]}
~~~

Bảo vệ cần có:

1. Aggregator lấy principal/tenant từ authentication context, không tin tenant ID do caller tự khai.
2. Upstream **tự** kiểm authorization từng ID trong batch.
3. DB queries dùng tenant filtering, parameter binding và batch size cap.
4. Không đưa dữ liệu ID không được yêu cầu vào response.
5. Không merge ID ngoài requested set hoặc scope.
6. Không gộp IDs của nhiều tenants vào chung batch mang token tenant A.
7. Cache/single-flight phải key theo identity/scope.
8. Không để caller chọn tùy ý upstream URL, phòng SSRF/credential leakage.
9. Không tiết lộ existence của ID tenant khác qua error/latency quá chi tiết.
10. Log/metrics tránh raw tokens, PII và unbounded labels.

### 19.1. Max batch là một security control

Batch hàng trăm nghìn IDs có thể gây request-body exhaustion, SQL IN quá lớn, CPU/memory pressure và log flooding. Limit phải áp **trước** DB lookup/fan-out và trên cả request body bytes lẫn number of IDs.

## 20. Batch endpoint phía server phải tránh N+1 DB

Nếu Shipping Service có batch endpoint nhưng code:

~~~java
// Anti-pattern: chỉ chuyển N HTTP calls thành N DB queries.
for (String id : ids) {
    output.add(repository.findByOrderId(id));
}
~~~

client giảm roundtrips nhưng server vẫn làm N DB calls. Tối ưu theo repository bulk query:

~~~sql
SELECT order_id, state, updated_at
FROM shipments
WHERE tenant_id = :authenticatedTenant
  AND order_id IN (:authorizedOrderIds);
~~~

Dùng bind parameters, limit số IDs, xét DB driver parameter cap và index phù hợp (ví dụ tenant_id, order_id). Đo query plan, p95 DB, CPU/rows scanned, không chỉ p95 HTTP.

### 20.1. Server pseudocode

~~~java
BatchResponse batchGet(
        AuthenticatedPrincipal principal,
        List<String> requestedIds) {

    validateCountAndBytes(requestedIds);
    List<String> unique = dedupeAndValidate(requestedIds);

    AuthorizationResult authorized =
            authorizer.checkPerId(principal, unique);

    Map<String, ShipmentRecord> records =
            repository.findByTenantAndIds(
                    principal.tenantId(),
                    authorized.permittedIds());

    return perIdResults(requestedIds, authorized, records);
}
~~~

Đây là domain pseudocode; mọi classes/methods ngoài JDK đều do ứng dụng định nghĩa. Server có thể áp transaction snapshot cho bulk DB read, nhưng nếu tiếp tục gọi thêm dịch vụ khác, không có distributed snapshot tự động.

## 21. Cache, coalescing và DataLoader

### 21.1. Cache per-ID

Nếu 50 orders chỉ tham chiếu 12 product IDs, 8 IDs đã có cache hợp lệ và đúng scope, chỉ còn 4 IDs cần gọi upstream. Kết hợp:

~~~text
Page rows → unique IDs → scope-aware cache lookup
          → batch only cache misses → validate → merge by ID
~~~

Cache key cần upstream identity, tenant/scope, product ID, locale/currency/region và freshness/schema version. Cache không giải quyết cold-start N+1 nếu các keys đều miss; batch giúp giảm calls ngay cả khi cache trống.

### 21.2. Single-flight

Nếu nhiều inbound requests đồng thời cùng tìm `product-17`, single-flight có thể chia sẻ một in-flight fetch **trong cùng security context**. Cần deadline, max waiters, cancellation và expiry; không coalesce dữ liệu private chỉ vì ID giống nhau.

### 21.3. ETag/304

Per-ID GET với ETag có thể dùng `If-None-Match` và nhận 304 khi body đã lưu không đổi: tiết kiệm bytes nhưng vẫn tạo network call. Batch có thể có validator cấp collection hoặc per-item, chỉ khi API contract định nghĩa. Không dùng ETag của một item như validator cho toàn batch.

### 21.4. GraphQL DataLoader

Một GraphQL field resolver `shipment` gọi HTTP riêng cho mỗi order cũng tạo N+1. DataLoader là pattern gom IDs và memoize theo request context, gọi bulk loader. **Request-scoped** cache thường cần thiết để không trộn identity/authorization giữa users; không dùng singleton DataLoader có global memoization keyed ID cho private data.

### 21.5. Materialized read model

Nếu dashboard đọc nhiều hơn dữ liệu thay đổi, có thể dựng projection cập nhật bằng events/CDC:

~~~mermaid
flowchart LR
    A["Order events"] --> C["Read model updater"]
    B["Shipment events"] --> C
    C --> D["Order+shipping materialized view"]
    D --> E["GET page without runtime fan-out"]
~~~

Đánh đổi: eventual consistency, event ordering, duplicates, rebuild, schema migration và lag monitoring. Không cần read model phức tạp nếu batch HTTP đơn giản đã đáp ứng SLO.

## 22. Xử lý nhiều pages: stream theo cửa sổ, không giữ cả dataset

Với export 100.000 orders, đừng tải tất cả pages vào memory rồi enrich. Thay vào đó:

~~~text
Page 1 → dedupe IDs → batches → validate → write output → release
Page 2 → dedupe IDs → batches → validate → write output → release
...
Page k → EOF / cancel / deadline
~~~

### 22.1. Đừng collectList tất cả pages

~~~java
// Anti-pattern nếu fetchAllPages() không có upper bound:
Flux<Order> orders = fetchAllPages();
Mono<List<Order>> everything = orders.collectList();
~~~

Một `collectList` chứa **4 batch responses của một page 100 records** là bounded; một `collectList` của hàng triệu records là O(total items) và có thể gây OOM.

### 22.2. Cursor và tiến độ

- Dừng theo `nextCursor == null` nếu contract quy định.
- Giới hạn max pages, total items và overall deadline.
- Phát hiện cursor lặp/không tiến.
- Giữ cùng filter, sort, principal, locale và snapshot token cho các pages.
- Không chia sẻ cursor giữa hai tenants hoặc log raw cursor chứa secret.
- Cho caller cancel pending HTTP calls và file writer, không tiếp tục background work không có owner.

### 22.3. Sliding window

Có thể prefetch một hoặc hai pages để tăng throughput, nhưng phải đặt max in-flight pages và bytes; không gửi 100 pages × 4 batches trước khi consumer xử lý xong trang đầu. Hãy đo tail latency, memory/connection pool và yêu cầu consistent ordering trước khi tăng prefetch.

## 23. Observability: đo amplification, không chỉ HTTP p95

Trace trước tối ưu có thể có 1 Order GET + 100 Shipping GET; sau batching còn:

~~~text
GET Aggregator /api/orders
  ├─ GET Order /v1/orders?limit=100
  ├─ POST Shipping /v1/shipments:batchGet (25 IDs)
  ├─ POST Shipping /v1/shipments:batchGet (25 IDs)
  ├─ POST Shipping /v1/shipments:batchGet (25 IDs)
  └─ POST Shipping /v1/shipments:batchGet (25 IDs)
~~~

Nhưng **100 IDs vẫn được xử lý** ở upstream. Đo cả số HTTP calls và số items.

| Metric | Ý nghĩa |
| --- | --- |
| `aggregation_inbound_operations_total` | Số page requests |
| `aggregation_parent_items_total` | Số parent rows |
| `aggregation_distinct_ids_total` | IDs duy nhất cần enrich |
| `aggregation_http_calls_total` | Logical outbound calls |
| `aggregation_http_attempts_total` | Physical requests kể cả retries |
| `aggregation_batch_size` histogram | IDs per batch |
| `aggregation_batch_latency_seconds` | p50/p95/p99 downstream |
| `aggregation_page_latency_seconds` | End-to-end latency |
| `aggregation_partial_items_total` | Số items bị thiếu/chưa xác nhận |
| `aggregation_item_errors_total` | Per-ID errors theo loại |
| `aggregation_cache_hits_total` | Bao nhiêu IDs tránh network |
| `aggregation_bulkhead_rejections_total` | Hết slots |
| `aggregation_pool_pending_acquires` | Connection acquire queue |
| `aggregation_rate_limit_total` | HTTP 429 hoặc local rate rejects |

### 23.1. Fan-out ratio

\[
fanoutRatio =
\frac{\text{outbound physical HTTP attempts}}
     {\text{inbound aggregation operations}}
\]

Phải phân biệt logical calls và physical attempts; retry có thể khiến ratio tăng dù số batches logic không đổi.

### 23.2. Log có cấu trúc

~~~json
{
  "event": "aggregation_page_finished",
  "operation": "ordersWithShipping",
  "dependency": "shipping",
  "parentItems": 100,
  "distinctIds": 97,
  "batchLimit": 25,
  "outboundBatchCalls": 4,
  "retriedAttempts": 1,
  "partial": false,
  "durationMillis": 412
}
~~~

Không log raw danh sách IDs chứa PII, Authorization/Cookie, full URI query hoặc batch response bodies. Dùng route template và correlation ID thay vì metric labels cardinality cao như orderId/tenantId.

### 23.3. HTTP 200 không đồng nghĩa 100% item success

Một batch HTTP 200 có 20 items OK và 5 TEMPORARY_ERROR vẫn tạo `http_success_rate=100%` nhưng `item_success_rate=80%`. Dashboard phải có cả hai. Khi best effort trả partial page, đo `partial=true` rõ ràng.

## 24. Unit tests: chunk boundaries, dedupe và response completeness

### 24.1. Chia batch

Dùng hàm `partition` ở mục 8:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

@Test
void partitionsAtExpectedBoundaries() {
    var ids = List.of("a", "b", "c", "d", "e");
    var chunks = partition(ids, 2);

    assertEquals(3, chunks.size());
    assertEquals(List.of("a", "b"), chunks.get(0));
    assertEquals(List.of("c", "d"), chunks.get(1));
    assertEquals(List.of("e"), chunks.get(2));
}

@Test
void emptyInputCreatesNoBatch() {
    assertTrue(partition(List.<String>of(), 25).isEmpty());
}

@Test
void invalidBatchSizeIsRejected() {
    assertThrows(IllegalArgumentException.class, () ->
            partition(List.of("a"), 0));
}
~~~

Đây là các test methods của một JUnit test class có imports. Không dùng một cache/lambda có hidden network calls trong những unit tests thuần này.

### 24.2. Helper kiểm returned IDs

~~~java
import java.util.Collection;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

final class BatchResponseValidator {

    static Map<String, ShippingItem> index(
            Collection<String> requested,
            Collection<ShippingItem> returned) {

        if (requested == null || returned == null) {
            throw new IllegalArgumentException(
                    "Missing request or response");
        }

        Set<String> expected = new HashSet<>(requested);
        Map<String, ShippingItem> byId = new HashMap<>();

        for (ShippingItem item : returned) {
            if (item == null || item.orderId() == null ||
                    !expected.contains(item.orderId())) {
                throw new IllegalStateException(
                        "Unexpected result ID");
            }

            if (byId.putIfAbsent(
                    item.orderId(), item) != null) {
                throw new IllegalStateException(
                        "Duplicate result ID");
            }
        }

        if (!byId.keySet().equals(expected)) {
            throw new IllegalStateException(
                    "Missing result IDs");
        }

        return Map.copyOf(byId);
    }
}
~~~

Helper minh họa completeness và ID validation; production còn phải validate item status, data format, tenant scope và semantic consistency.

### 24.3. JUnit tests quan trọng

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

@Test
void unorderedResultsAreMappedById() {
    var actual = BatchResponseValidator.index(
            List.of("o-1", "o-2"),
            List.of(
                new ShippingItem("o-2", "OK", "DELIVERED"),
                new ShippingItem("o-1", "OK", "IN_TRANSIT")));

    assertEquals("IN_TRANSIT", actual.get("o-1").state());
    assertEquals("DELIVERED", actual.get("o-2").state());
}

@Test
void missingIdIsRejected() {
    assertThrows(IllegalStateException.class, () ->
            BatchResponseValidator.index(
                List.of("o-1", "o-2"),
                List.of(new ShippingItem(
                        "o-1", "OK", "DELIVERED"))));
}

@Test
void foreignIdIsRejected() {
    assertThrows(IllegalStateException.class, () ->
            BatchResponseValidator.index(
                List.of("o-1"),
                List.of(new ShippingItem(
                        "tenantB-o-3", "OK", "DELIVERED"))));
}

@Test
void duplicateIdIsRejected() {
    assertThrows(IllegalStateException.class, () ->
            BatchResponseValidator.index(
                List.of("o-1"),
                List.of(
                    new ShippingItem("o-1", "OK", "A"),
                    new ShippingItem("o-1", "OK", "B"))));
}
~~~

### 24.4. Dedupe input nhưng giữ output rows

Page [o-1,o-2,o-1] chỉ cần batch cho [o-1,o-2], nhưng aggregator trả **ba** order views theo thứ tự ban đầu. Assert cả request body và output rows, không chỉ số Shipping calls.

## 25. Integration tests: chặn N+1 tái xuất hiện

Dùng MockWebServer, WireMock hoặc local HTTP test server, không dùng production vendor để tạo lỗi giả.

| Tình huống | Kỳ vọng |
| --- | --- |
| Page 0 items | 1 Order GET, 0 Shipping calls |
| Page 1 item | 1 Order GET + 1 batch |
| Page 25 items | 1 Order GET + 1 batch |
| Page 26 items | 1 Order GET + 2 batches |
| Page 100 items | 1 Order GET + 4 batches |
| 100 rows nhưng chỉ 10 distinct IDs | 1 Order GET + 1 batch |
| Batch results đảo thứ tự | Merge đúng bằng ID |
| Batch thiếu một ID | Contract failure hoặc explicit partial |
| Batch có duplicate ID | Reject, không overwrite im lặng |
| Batch trả ID không yêu cầu | Reject, không rò dữ liệu |
| Batch 200 với TEMPORARY_ERROR | Selective retry/partial theo policy |
| Whole batch 429 | Retry-After và overall budget |
| Whole batch 503 | Chỉ retry khi API read-safe |
| Socket reset/timeout | Close response, release resources |
| Body JSON quá lớn | Bounded response decoder |
| Caller cancel | Pending calls dừng, không rò connection |
| Two tenants cùng IDs | Cache/auth không bị trộn |
| Retry storm | Attempts bị giới hạn |
| Page cursor lặp | Stop theo max pages/progress check |
| Concurrent requests | Global bulkhead/rate limit có tác dụng |

### 25.1. Assert request count là test bắt buộc

Nếu test chỉ xác nhận JSON đầu ra, một refactor từ batch trở lại GET-by-ID có thể vẫn pass. Với page sizes 1, 25, 26, 100, hãy assert số calls Shipping bằng `ceil(distinctIds/25)` (không tính retry theo cách có kiểm soát), không bằng N.

### 25.2. Assert batch request body và auth context

Mỗi request phải chứa đúng IDs đã dedupe, không vượt 25 IDs, dùng token/scope đúng tenant và không gửi cursor/headers nhạy cảm sang origin khác. Với retries, phân biệt logical batches và physical attempts.

### 25.3. Test dùng connector thật

Mock method `shippingClient.batchGet()` không chứng minh TLS, redirect, connection pool, body buffering hoặc default retry behavior. Dùng test server nội bộ qua request factory/connector giống production cho các network cases.

## 26. Load test: lựa chọn batch size và parallelism bằng số liệu

Thử dưới các điều kiện controlled:

| Trục đo | Giá trị đề xuất |
| --- | --- |
| Page size | 10, 25, 50, 100 |
| Batch size | 1, 10, 25, 50 nếu vendor cho |
| Batches đồng thời | 1, 2, 4, 8 |
| Inbound concurrency | 1, 10, 50, 100 |
| Downstream latency | 20, 100, 500 ms |
| Cache hit rate | 0%, 50%, 90% |
| Error pattern | 0%, 1%, burst 429/503 |
| Response payload | Small và medium |
| Retry attempts | 0, 1, 2 |

Quan sát p50/p95/p99 end-to-end, HTTP calls, IDs/s, CPU, DB/query count, pool acquisition delay, rate limits, retries và memory. **Batch tốt** khi cải thiện SLO và tổng tải mà không tạo một request cực lớn chiếm tài nguyên lâu.

### 26.1. Microbenchmark loop Java chưa đủ

Đo tốc độ `partition(ids, 25)` không phản ánh DNS/TCP/TLS, server DB, queue và retry. Dùng HTTP integration benchmarks với controlled latency/error injection hoặc staging upstream gần production.

### 26.2. Không tối ưu theo một con số duy nhất

Giảm số HTTP calls 95% nhưng làm Shipping DB p99 tăng gấp đôi có thể là trade-off xấu. Đánh giá throughput, reliability, per-item correctness, cost và các quotas cùng nhau.

## 27. Lỗi mạng bất thường và hành vi mong đợi

- **DNS/connect/TLS failure:** không bịa per-item OK; retry chỉ khi deadline cho phép.
- **Connection reset giữa response:** reject batch body bị cắt, không merge partial JSON không có contract.
- **HTTP 200 nhưng JSON hỏng:** contract error, không lấy cache ngẫu nhiên.
- **HTTP 200 với thiếu/duplicate/foreign IDs:** reject hoặc explicit partial theo protocol.
- **429 với Retry-After vượt remaining deadline:** trả rate-limit outcome.
- **503 liên tục:** circuit breaker/bulkhead ngừng khuếch đại requests.
- **Response quá lớn:** bounded codec/body cap và cleanup stream.
- **Pool exhausted:** request acquire bị giới hạn, không queue vô hạn.
- **Caller cancel:** ngừng các subrequests, đóng response bodies.
- **Redirect sang host lạ:** không chuyển auth/token hoặc arbitrary URL.
- **Cache nhầm tenant:** security failure, không silent fallback.
- **Cursor lặp:** stop và ghi diagnostic không lộ cursor.
- **Shutdown giữa export:** cleanup resources/temp, không để job vô chủ.

Một test tốt kiểm số attempts, lỗi trả caller, resource cleanup và security scope, không chỉ assert có exception.

## 28. Bài tập: API đơn hàng kèm trạng thái vận chuyển

Hệ thống có các yêu cầu:

- `GET /api/orders?cursor=...&pageSize=...` trả tối đa 100 đơn hàng.
- Order Service trả orderId, customerName, total và nextCursor.
- Shipping Service ban đầu chỉ có `GET /status/{id}`, nay thêm `POST /status:batchGet` tối đa 20 IDs.
- Shipping trả 200 với outcomes OK/NOT_FOUND/TEMPORARY_ERROR theo ID.
- Vendor rate limit theo **IDs/s**, không chỉ HTTP calls.
- Hai tenants có thể dùng cùng một order ID format nhưng không được thấy dữ liệu của nhau.
- Data thay đổi khi người dùng cuộn qua các pages.
- Một số requests bị 429/503 hoặc timeout.

### 28.1. Nhiệm vụ

1. Xác định N+1 ở code hiện tại và ghi số calls/trang.
2. Đo p95/p99 end-to-end cho pageSize 10/50/100.
3. Thiết kế batch request/response contract và per-item outcomes.
4. Dedupe order IDs, chia batches ≤20.
5. Không gộp IDs từ hai tenants.
6. Validate ID, result completeness và status/shape.
7. Merge theo ID vào đúng thứ tự parent rows.
8. Giữ nguyên nextCursor, ngăn cursor loop/max pages.
9. Chọn strict hoặc partial response cho TEMPORARY_ERROR; tài liệu hóa.
10. Giới hạn global active batches, retries và IDs/s rate quota.
11. Thiết lập deadlines/cancellation và no-redirect-to-untrusted-origin.
12. Tạo test pageSize 0/1/20/21/100 và duplicate IDs.
13. Test two-tenant auth, foreign ID trong batch response và cache key.
14. Test 429 Retry-After, 503, timeout và socket reset.
15. Benchmark batchSize 10 vs 20, parallelism 1/2/4.
16. Xem server-side DB query count giảm hay chỉ HTTP calls giảm.
17. Bổ sung metrics fanoutRatio, item errors và partial items.

**Tiêu chí đạt:** số Shipping calls cho một page giảm xuống khoảng `ceil(distinctIds/20)` trước retries, data vẫn chính xác và đúng quyền, không tăng tail latency/DB load quá giới hạn, mọi lỗi được xử lý theo contract.

## 29. Lộ trình cải tiến từ N+1 sang batch

| Giai đoạn | Bước làm | Bằng chứng hoàn thành |
| --- | --- | --- |
| 1. Đo baseline | Trace + count outbound calls theo pageSize | Xác định N+1 thực |
| 2. Giảm rủi ro | Page cap, reuse client, bulkhead, timeout | Không làm sập upstream |
| 3. Chuẩn hóa contract | Per-item outcomes, max IDs/bytes, auth | API docs + contract tests |
| 4. Batch client | Dedupe → chunk → merge-by-ID | Test boundaries và results |
| 5. Tối ưu server | Bulk DB query với tenant filter | Query count và p95 giảm |
| 6. Partial/retry | Selective retry và error policy | Fault tests pass |
| 7. Observability | Fanout/item/latency metrics | Dashboard trước/sau |
| 8. Rollout | Feature flag/canary, kiểm correctness | Không cross-tenant/partial regressions |
| 9. Tối ưu tiếp | Cache/read model nếu cần | SLO + cost ổn định |

Không bật batch cho 100% traffic ngay khi chỉ mới chứng minh happy path. Canary với cả metric latency và correctness (missing/duplicate/security mismatch); chuẩn bị rollback sang bounded fan-out nếu upstream batch contract lỗi.

## 30. Những anti-pattern cần tránh

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| GET theo từng ID trong vòng for | N+1 HTTP | Batch/expand/read model |
| Dùng parallelStream rồi gọi HTTP | Vẫn N calls, uncontrolled concurrency | Bounded async calls hoặc batch |
| CompletableFuture trên common pool | Pool/resource contention | Bounded executor và submission |
| Tạo HTTP client mỗi ID | Pool/TLS churn | Reuse client |
| Batch toàn bộ 1 triệu IDs | Memory/timeout/quota/DoS | Chunk theo page |
| BatchSize bằng max server cho mọi tình huống | p99 DB có thể xấu | Benchmark cỡ lô |
| Dedupe bulk writes vô điều kiện | Mất side effects | Dedupe chỉ khi contract cho phép |
| Dựa vào thứ tự response | Nhầm shipping status | Merge theo ID |
| Dùng Map.put không kiểm duplicate | Silent overwrite | Validate duplicate/extra IDs |
| Thiếu result được coi như OK | Dữ liệu giả | Explicit missing/error |
| HTTP 200 nghĩa mọi item OK | Bỏ qua partial | Per-item outcome |
| Retry whole batch khi 1 ID lỗi | Khuếch đại traffic | Selective retry |
| Retry POST không có contract | Side effects/unknown result | Idempotency semantics |
| Chỉ có per-page concurrency cap | Tổng requests vẫn flood | Global bulkhead/rate limit |
| Cache keyed chỉ theo ID | Cross-tenant leak | Identity/scope-aware key |
| Quên server-side SQL N+1 | DB vẫn quá tải | Bulk query/plan/index |
| Gom mọi pages trong RAM | OOM/slow first result | Stream theo page/window |
| Không test outbound call count | N+1 quay lại không ai biết | Assert fan-out |
| Trả raw upstream lỗi | Lộ host/token/PII | Error mapping và redaction |

## 31. Checklist trước production

1. Có trace chứng minh N+1 và số subrequests theo pageSize không?
2. Đã phân biệt N+1 HTTP, N+1 DB và pagination nhiều pages chưa?
3. Upstream có batch API chính thức hay một expansion/read model tốt hơn không?
4. Hợp đồng batch có max IDs, max bytes, method semantics và quotas rõ không?
5. Nếu dùng POST bulk read, retry-safe/idempotent contract có được xác nhận không?
6. Input pageSize/cursor và total pages/items có được giới hạn không?
7. IDs được dedupe trong **cùng auth scope** và chunk đúng cap không?
8. Batch response có per-item statuses, ID mapping và completeness validation không?
9. Output giữ đúng thứ tự/duplicates của parent rows không?
10. Missing ID, duplicate ID và foreign ID có bị phát hiện không?
11. API có partial-failure policy, không trả giá trị giả khi upstream lỗi không?
12. HTTP 401/403/404/429/503 được phân loại riêng với per-item errors không?
13. Retry có max attempts, jitter, Retry-After và overall deadline không?
14. Global bulkhead, rate limit, connection pool và bounded acquire wait đã có không?
15. Các values timeout/page/batch được đo bằng p95/p99 và tải thực không?
16. Auth token/cookie, URL/redirect/egress chỉ đến đúng upstream không?
17. Từng ID có authorization check ở cả aggregator và upstream không?
18. Cache/single-flight không chia sẻ data sai tenant/scope/locale không?
19. Offset/cursor và snapshot consistency được thiết kế rõ không?
20. Server batch đã tối ưu DB lookup hoặc biết giới hạn N+1 nội bộ chưa?
21. Body/codec memory cap và max response bytes đã có chưa?
22. Có tests pages 0/1/B/B+1/max, partial errors và concurrent tenants không?
23. Có fault tests timeout, 429/503, connection reset, cancel, cursor loop không?
24. Metrics có phân biệt HTTP attempts, distinct IDs, batch size và item-level errors không?
25. Có canary/rollback plan và runbook khi vendor thay batch contract không?

## 32. Tài liệu tham khảo chính thức

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): GET/POST semantics, safe/idempotent methods, status codes.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): 429 Too Many Requests.
- [RFC 4918 — WebDAV](https://www.rfc-editor.org/rfc/rfc4918): nguồn gốc của 207 Multi-Status.
- [Spring Framework — REST clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, request/response handling và errors.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): request/response/reactive client.
- [Spring Framework — WebClient configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html): codecs maxInMemorySize và connector.
- [Project Reactor — Reference](https://projectreactor.io/docs/core/release/reference/): Flux, flatMap concurrency, cancellation, backpressure.
- [Java 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): client reuse, send/sendAsync, lifecycle.
- [Java 21 — CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html): async composition và cancellation semantics.
- [OWASP — API1:2023 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): authorization từng resource.
- [OWASP — Server-Side Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): fixed origins, redirects, DNS/egress.
- [GraphQL DataLoader](https://github.com/graphql/dataloader): batching/caching theo request pattern.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/http-spans/): HTTP client spans và attributes.

Các ví dụ API batch như `:batchGet`, DTO và error outcomes là **contract minh họa**, không phải endpoint chuẩn của một vendor thực. Khi triển khai phải đối chiếu version JDK/Spring và tài liệu provider; bước QA học thuật chuyên sâu thuộc quy trình kiểm tra sau khi viết.

## 33. Ghi nhớ

1. **N+1 HTTP = một list request cộng N subrequests theo từng item.** Nó dễ ẩn trong mapper, resolver và reactive flatMap.
2. **Concurrency không giảm số HTTP calls**; bounded concurrency chỉ kiểm soát thời gian/áp lực khi chưa có batch.
3. **Batch giảm round trips** nhưng không tự giảm CPU, DB query count hoặc bảo đảm snapshot consistency.
4. **Kết hợp pagination + dedupe + chunk** trên một page hữu hạn, không gom toàn bộ dataset.
5. **Batch size/bytes/concurrency/rate/deadline đều cần giới hạn**; tối ưu bằng benchmark.
6. **Gắn kết quả theo ID**, không dựa vào thứ tự response; kiểm duplicate/missing/extra IDs.
7. **HTTP 200 có thể chứa per-item errors**; thiết kế strict/partial response contract.
8. **Bulk read POST chỉ retry khi contract cho phép**; bulk writes cần idempotency và reconciliation riêng.
9. **Global bulkhead quan trọng hơn chỉ cap từng page**, đặc biệt khi nhiều inbound requests cùng lúc.
10. **Batch theo tenant/auth context**, kiểm authorization từng ID và chống cross-tenant cache leakage.
11. **Server batch phải tránh N+1 DB**, dùng bulk lookup với tenant filter, index và DB parameter caps.
12. **Cursor/snapshot phải có hợp đồng rõ**; batching không sửa offset page drift.
13. **Quan sát request count lẫn item count và tail latency**; không coi HTTP success là thành công mọi item.
14. **Kiểm thử N+1 bằng outbound request count**, cùng fault injection và multi-tenant scenarios.
15. **Lựa chọn batch, cache, DataLoader hoặc read model theo SLO và correctness**, không theo trào lưu.

Một HTTP client tích hợp dịch vụ đáng tin cậy phải kiểm soát không chỉ URI, response và retry của từng call mà cả **số network calls được tạo khi tổng hợp một trang**. Bằng cách nhận diện N+1, giới hạn pagination, chia lô theo hợp đồng, validate kết quả từng ID và áp deadline/quota/bảo mật theo tenant, ứng dụng có thể cải thiện độ trễ và khả năng chịu tải mà vẫn bảo toàn dữ liệu nghiệp vụ.







