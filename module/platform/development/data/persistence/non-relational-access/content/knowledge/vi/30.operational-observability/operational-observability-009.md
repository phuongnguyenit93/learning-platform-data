# Kịch bản chẩn đoán khi kết nối được nhưng truy vấn sai hoặc quá chậm

> **Bối cảnh:** Ứng dụng Java đã kết nối thành công tới MongoDB, Redis, Cassandra hoặc Neo4j, health check báo xanh, nhưng người dùng nhận dữ liệu sai, thiếu, cũ, trùng lặp hoặc phải chờ quá lâu. Bài này hướng dẫn điều tra theo bằng chứng, khoanh vùng từ yêu cầu nghiệp vụ đến driver, truy vấn và đặc tính của từng kho NoSQL.

## 1. Kết nối thành công chưa chứng minh truy vấn đúng

Kết nối thành công thường chỉ chứng minh client có thể mở kết nối, xác thực và trao đổi một số lệnh cơ bản. Một truy vấn thực tế còn phụ thuộc vào dữ liệu đầu vào, quyền theo tenant, kiểu dữ liệu, bộ lọc, định tuyến, consistency level, index, số lượng bản ghi, trạng thái cluster, giải mã kết quả và logic phía Java. Vì thế, kiểm tra `ping` thành công không loại trừ lỗi dữ liệu hoặc hiệu năng.

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ta quan sát luồng truy cập NoSQL của ứng dụng Java qua các mô hình document (MongoDB), key-value (Redis), wide-column (Cassandra) và graph (Neo4j). Cùng một triệu chứng có thể bắt nguồn từ các cơ chế rất khác: MongoDB chọn kế hoạch quét lớn, Redis trả giá trị cache cũ, Cassandra đọc từ replica chưa hội tụ hoặc Neo4j mở rộng quá nhiều quan hệ.

Hai câu hỏi đầu tiên phải được tách riêng:

1. **Đúng hay sai?** Kết quả có thỏa hợp đồng nghiệp vụ về tập bản ghi, thứ tự, kiểu dữ liệu, tính mới, quyền truy cập và giới hạn trang hay không?
2. **Nhanh hay chậm?** Độ trễ nằm ở ứng dụng, hàng đợi kết nối, mạng, server, thực thi truy vấn, trả dữ liệu hay xử lý kết quả? Chậm với mọi yêu cầu hay chỉ một số khóa hoặc tenant?

Một truy vấn chạy nhanh nhưng trả sai dữ liệu vẫn là lỗi nghiêm trọng. Truy vấn chạy chậm có thể vẫn đúng về nghiệp vụ; nếu tối ưu bằng cách bỏ bộ lọc, nới consistency hoặc cache tùy tiện thì dễ biến lỗi hiệu năng thành lỗi tính đúng đắn.

### Tình huống xuyên suốt

API Java `GET /v1/customers/{customerId}/orders?limit=20` lấy 20 đơn hàng gần nhất của một khách hàng trong một tenant. MongoDB lưu đơn hàng; Redis cache trang đầu; Cassandra lưu lịch sử sự kiện, Neo4j lưu quan hệ hỗ trợ phân tích. Sau lần triển khai mới:

- Một số người dùng thấy đơn hàng không thuộc tenant của họ hoặc thiếu đơn vừa tạo.
- P95 độ trễ từ khoảng 150 ms tăng lên 2,5 s, chỉ với vài khách hàng có rất nhiều đơn.
- `/health` và thao tác `ping` tới bốn kho dữ liệu đều thành công.

Nếu có dấu hiệu trả dữ liệu **sai tenant**, phải ưu tiên giới hạn đường truy cập có lỗi, áp dụng quy trình xử lý sự cố bảo mật và cân nhắc rollback bản phát hành trước khi tiếp tục tối ưu hiệu năng. Bằng chứng điều tra phải được ẩn danh và kiểm soát truy cập.

Ta sẽ dùng tình huống này để minh họa cách lập giả thuyết, thu thập bằng chứng và xác nhận sửa lỗi.

## 2. Xác định hợp đồng truy vấn trước khi điều tra

Không thể kết luận dữ liệu sai nếu chưa định nghĩa kết quả đúng. Hãy viết một hợp đồng ngắn, đủ cụ thể để đối chiếu kết quả ứng dụng với dữ liệu gốc.

| Thành phần | Câu hỏi cần chốt | Ví dụ cho API đơn hàng |
|---|---|---|
| Phạm vi | Yêu cầu truy cập tenant, khách hàng hoặc shard nào? | Chỉ `tenantId=T7`, `customerId=C42` |
| Điều kiện | Đơn bị hủy, xóa mềm, chưa hoàn tất có xuất hiện không? | `deleted=false`, trạng thái thuộc tập được công bố |
| Kiểu dữ liệu | ID và mốc thời gian được lưu ở kiểu gì? | `customerId` là string, `createdAt` là BSON Date UTC |
| Thứ tự | Sắp theo trường nào, xử lý trường hợp bằng nhau ra sao? | `createdAt DESC, _id DESC` |
| Trang | Trang đầu có tối đa bao nhiêu bản ghi và cursor hoạt động thế nào? | Tối đa 20; dùng cursor ổn định |
| Tính mới | Bản ghi vừa ghi cần xuất hiện sau bao lâu? | Đọc từ nguồn chính ngay sau ghi; cache có chính sách làm mới |
| Độ trễ | Đo ở ranh giới nào, theo phân vị nào? | P95 end-to-end dưới SLO đã thỏa thuận |
| Lỗi | Khi dữ liệu hoặc kho lưu trữ không khả dụng thì trả gì? | Lỗi rõ ràng; không giả vờ trả danh sách trống |

**Một mẫu kiểm chứng** gồm: request đã lược bỏ dữ liệu nhạy cảm; tenant và ID đã mã hóa hoặc ẩn danh; thời điểm phát sinh; phiên bản ứng dụng; phiên bản schema; request/trace ID; giá trị kỳ vọng; giá trị quan sát; điều kiện nhất quán cho phép. Đối với lỗi không ổn định, cần ít nhất một mẫu có thể tái hiện và một mẫu hoạt động bình thường để so sánh.

Nếu nghiệp vụ chấp nhận eventual consistency, phải ghi rõ **cửa sổ trễ được chấp nhận**. Không nên tự cho rằng mọi lần đọc đều phải thấy ngay lần ghi gần nhất, cũng không được dùng eventual consistency để giải thích mọi dữ liệu sai.

## 3. Quy trình chẩn đoán theo luồng quyết định

```mermaid
flowchart TD
    A["Có request lỗi, trace ID và thời điểm"] --> B{"Kết quả sai/thiếu/cũ/trùng?"}
    B -- "Có" --> C["Kiểm tra tenant, bộ lọc, kiểu, mapping, sort, paging"]
    C --> D{"Đọc trực tiếp nguồn chính có đúng?"}
    D -- "Có" --> E["So cache, replica, consistency, biến đổi tại Java"]
    D -- "Không" --> F["So dữ liệu ghi, schema, truy vấn và điều kiện nghiệp vụ"]
    B -- "Không; chỉ chậm" --> G["Tách thời gian: chờ pool, network, server, decode"]
    G --> H{"Server xử lý truy vấn chậm?"}
    H -- "Có" --> I["Xem plan, index, cardinality, partition, lock, tải"]
    H -- "Không" --> J["Xem pool, retry, N+1, GC, payload, serialization"]
    E --> K["Sửa giả thuyết nhỏ nhất; đo lại"]
    F --> K
    I --> K
    J --> K
    K --> L{"Đúng hợp đồng và đạt SLO?"}
    L -- "Không" --> A
    L -- "Có" --> M["Ghi bằng chứng, bổ sung cảnh báo/hồi quy"]
```

Thứ tự thao tác thực tế:

1. **Giữ bằng chứng:** chọn 1–3 request lỗi, ghi dấu thời gian, trace ID, fingerprint của truy vấn, phiên bản dịch vụ, cấu hình đọc, số bản ghi trả về và trạng thái pool/cluster cùng thời điểm.
2. **So sánh đường đi:** nếu có cache, đọc lại trực tiếp từ nguồn chính bằng một truy vấn tương đương và quyền truy cập phù hợp. Dùng cả mẫu lỗi và mẫu đối chứng.
3. **Tách lớp:** đo thời gian từ API đến repository, thời gian chờ pool, thời gian thực thi tại server, thời gian nhận/giải mã kết quả; phân biệt retry và truy vấn chạy lặp.
4. **Khoanh một giả thuyết có thể bác bỏ:** chẳng hạn “thiếu index trên `tenantId, customerId, createdAt` khiến số bản ghi được xét tăng theo tổng đơn của tenant”.
5. **Thử thay đổi có kiểm soát:** so plan trước/sau, đo trên dữ liệu đại diện, có rollback. Chỉ áp dụng cho production sau khi đã hiểu độ an toàn của thao tác.
6. **Xác nhận đồng thời hai phía:** kết quả đúng theo hợp đồng và độ trễ/chi phí đạt mục tiêu; ghi bằng chứng và thêm kiểm thử để lỗi khó tái xuất hiện.

### Ranh giới đo thời gian

```text
HTTP request
  ├─ Xác thực / chuẩn hóa đầu vào
  ├─ Cache lookup (nếu có)
  ├─ Chờ lấy kết nối từ pool
  ├─ Driver chọn node / retry / chuẩn bị lệnh
  ├─ Gửi yêu cầu qua mạng
  ├─ Server xếp hàng + lập kế hoạch + thực thi
  ├─ Truyền batch / page về client
  ├─ Deserialize / mapping / ghép dữ liệu
  └─ Trả HTTP response
```

P95 end-to-end không đồng nhất với P95 thực thi tại database. Khi server báo xử lý 8 ms nhưng API chờ 1,4 s, ưu tiên xét pool, các lần gọi nối tiếp, retry, độ lớn payload, network và GC. Ngược lại, khi `executionStats` cho thấy quét hàng trăm nghìn bản ghi cho 20 kết quả, cần xem kế hoạch truy vấn và index.

## 4. Thu thập tín hiệu vận hành mà không làm sai lệch kết luận

| Tín hiệu | Nên gắn nhãn/ghi nhận | Dấu hiệu điều tra |
|---|---|---|
| Request trace | operation name, trace ID, route, phiên bản ứng dụng | Sự cố xuất hiện sau deploy hay sau thay đổi lưu lượng? |
| Query fingerprint | Tên kho, collection/table/label, mẫu truy vấn đã bỏ giá trị, limit | Có cùng cấu trúc nhưng khác cardinality? |
| Latency histogram | P50/P95/P99 theo operation và loại kho | Đuôi phân phối tăng hay mọi request cùng chậm? |
| Pool | active, idle, pending acquisition, timeout | Có chờ pool dù server nhanh? |
| Retry/timeout | số lần retry, deadline, loại exception | Một request có bị thực thi nhiều lần? |
| Result shape | số bản ghi, kích thước payload, số page/batch | Trả quá nhiều hoặc phải phân trang nhiều lần? |
| Server/cluster | CPU, memory, disk I/O, cache hit, queue, throttle | Độ trễ tăng đồng thời với tình trạng bão hòa? |
| Truy vấn | plan, số bản ghi đọc/khớp, index, rows/db hits | Có full scan, fan-out hoặc đọc lệch lớn? |
| Dữ liệu | schema version, TTL, write timestamp, replica lag | Có giá trị cũ, sai kiểu hoặc chưa hội tụ? |

Giữ nhãn metric có cardinality thấp: `store=mongodb`, `operation=orders_page`, `outcome=success|error`. **Không** dùng `customerId`, `tenantId`, toàn bộ câu truy vấn, token, khóa cache thực hoặc nội dung tài liệu làm nhãn metric. Trace và log nên chứa correlation ID cùng tham số đã ẩn danh, có giới hạn lưu trữ và quyền đọc phù hợp.

Các phép đo phải cùng ranh giới và đơn vị. Nếu API ghi milliseconds, driver ghi microseconds, server ghi microseconds hoặc nanoseconds thì quy đổi trước khi so. Lấy dữ liệu trong cùng cửa sổ thời gian; chỉ so P95 nếu số mẫu và tập truy vấn tương đương. Khi chẩn đoán, luôn ghi lại lưu lượng, phiên bản index/schema và tỷ lệ cache hit để tránh “cải thiện” do thay đổi tải.

### Đo tại Java bằng Micrometer

Đo toàn bộ lời gọi repository để có tín hiệu đáng tin cậy, kể cả khi truy vấn ném exception:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.List;

public final class OrderQueryService {
    private final MeterRegistry registry;
    private final OrderRepository repository;

    public OrderQueryService(MeterRegistry registry, OrderRepository repository) {
        this.registry = registry;
        this.repository = repository;
    }

    public List<OrderView> latestOrders(String tenantId, String customerId) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        try {
            // Repository phải thực thi filter tenant và giới hạn trang.
            return repository.findLatest(tenantId, customerId, 20);
        } catch (RuntimeException e) {
            outcome = "error";
            throw e;
        } finally {
            sample.stop(registry.timer(
                "nosql.operation.duration",
                "store", "mongodb",
                "operation", "orders_page",
                "outcome", outcome
            ));
        }
    }
}
```

`OrderRepository` và `OrderView` ở đây là abstraction của ứng dụng, không phải API của Micrometer. Timer trên đo thời gian nhìn từ caller, **bao gồm** chờ pool, network, thời gian mapping hoặc retry nếu repository thực hiện các việc đó. Muốn biết server thực thi bao lâu, phải đối chiếu thêm driver metrics và công cụ của database. Với API có cache, bổ sung span riêng cho `cache_lookup`, `database_read` và `response_mapping`.

## 5. Khi dữ liệu sai: kiểm tra theo thứ tự từ hợp đồng đến consistency

### 5.1. Bộ lọc và kiểu dữ liệu

Một thay đổi nhỏ có thể tạo kết quả khác hẳn:

- Bỏ điều kiện `tenantId` khi refactor gây trộn dữ liệu giữa các tenant.
- `customerId` được lưu là chuỗi `"42"` nhưng truy vấn bằng số `42`; MongoDB thường phân biệt kiểu BSON và Redis phân biệt nguyên chuỗi khóa.
- Trường `deleted` bị thiếu trong tài liệu cũ nhưng code mới hiểu `null`, `false` và “không tồn tại” như một giá trị.
- Bộ lọc ngày giờ dùng local time thay vì UTC hoặc giới hạn khoảng là `<` thay vì `<=`.
- So sánh chuỗi chịu ảnh hưởng collation/case sensitivity; việc biến đổi giá trị ở Java khác với dữ liệu đã lưu.
- Câu truy vấn được xây từ chuỗi nối trực tiếp, biến đổi thứ tự điều kiện, hoặc chỉ áp dụng filter trên một nhánh của `OR`.

**Cách xác minh:** lấy bản ghi gốc của một ID đã biết bằng công cụ chỉ đọc; so kiểu dữ liệu thật, trường nào vắng mặt, các giá trị query Java truyền xuống driver và số lượng bản ghi trước/sau từng điều kiện. Không in thông tin cá nhân thô ra log.

### 5.2. Mapping và xử lý sau truy vấn

Kho lưu trữ có thể trả đúng nhưng Java tạo kết quả sai khi:

- Converter đổi `Decimal128` sang `double` làm mất độ chính xác tiền tệ.
- Trường thời gian được giải mã theo timezone khác với thời điểm lưu.
- Projection loại trường dùng để phân quyền hoặc sort sau khi đã lấy dữ liệu.
- Cấu trúc document mới không khớp DTO cũ; fallback âm thầm đặt giá trị mặc định.
- Một bước join/merge trong Java nhân bản hoặc làm rơi bản ghi; gọi thêm dịch vụ khác với timeout rồi trả kết quả không đầy đủ.

Đối chiếu **raw record → DTO → domain model → JSON response** cho cùng một request. Nếu bản ghi gốc đúng mà API sai, chưa có cơ sở để sửa index.

### 5.3. Sắp xếp và phân trang không ổn định

`sort(createdAt DESC)` không xác định thứ tự giữa các bản ghi trùng `createdAt`. Khi kết hợp `skip/limit` hoặc nhiều trang, dữ liệu mới chèn vào làm dịch chuyển vị trí; một bản ghi có thể xuất hiện hai lần hoặc bị bỏ sót. Dùng thứ tự tổng quát có tie-breaker duy nhất, ví dụ `createdAt DESC, _id DESC`, rồi keyset pagination dựa trên cặp giá trị của bản ghi cuối. Cursor phải mang đủ các khóa sắp xếp, tenant và filter, được xác thực khi nhận lại.

Keyset pagination giải quyết sự bất ổn do offset, nhưng **không tự tạo snapshot**: bản ghi bị chỉnh sửa hoặc xóa giữa các trang vẫn làm tập kết quả thay đổi theo chính sách đọc. Nếu nghiệp vụ đòi snapshot nhất quán qua nhiều trang, phải thiết kế cơ chế snapshot/version phù hợp với kho lưu trữ.

### 5.4. Cache và trạng thái cũ

Redis có thể trả dữ liệu cũ dù MongoDB/Cassandra đã cập nhật. Chẩn đoán bằng cặp phép đọc có cùng tenant, query và thời điểm:

1. Đọc theo đường API bình thường, ghi `cache_hit`, phiên bản entry, TTL và kết quả.
2. Bypass cache bằng đường debug được kiểm soát hoặc truy vấn nguồn chính chỉ đọc.
3. So thời điểm ghi, thời điểm entry được tạo, thời gian hết hạn và thứ tự invalidate/update.
4. Kiểm tra key có bao gồm **tenant, tham số filter, sort, page, schema version** hay không.
5. Kiểm tra âm tính được cache (`not found`), race condition giữa `GET`/refresh/invalidate và TTL không được gia hạn ngoài ý muốn.

TTL chỉ giới hạn thời gian lưu cache theo chính sách, **không bảo đảm** read-after-write. Nếu nghiệp vụ cần thấy ngay đơn hàng vừa tạo, có thể invalidation sau commit, cập nhật cache có phiên bản, đọc trực tiếp nguồn cho luồng nhạy tính mới, hoặc đổi thiết kế consistency; mỗi cách đều cần xét race và failure.

### 5.5. Replica, consistency và phân tán

| Hệ | Nguồn sai lệch thường gặp | Cần ghi nhận |
|---|---|---|
| MongoDB | Read preference tới secondary đang trễ; read concern/session semantics không phù hợp; đọc nhiều bước tại các thời điểm khác nhau | Node nhận đọc, read preference, read concern, session/transaction, replication lag |
| Redis | Đọc từ replica; cache chưa invalidation; key/TTL sai; cluster chuyển slot | Endpoint/role, nguồn đọc, key version, replication lag |
| Cassandra | Consistency level của đọc/ghi và replication factor; replica tạm thời chưa đồng nhất; timestamp hoặc TTL khác nhau | RF, CL read/write, write timestamp, tombstone, node đích, tracing |
| Neo4j cluster | Đọc tới replica theo cơ chế routing mà chưa bắt kịp giao dịch; thiếu bookmark khi cần quan hệ nhân quả | Database, access mode, bookmark, query parameters, route |
| DynamoDB (khi dùng) | Đọc eventual từ GSI; nhầm `Query` với `Scan`; partition/throttle | Index đích, ConsistentRead hợp lệ hay không, consumed capacity |

Chọn consistency phải dựa trên cam kết nghiệp vụ và tính sẵn sàng/độ trễ thực tế. Ví dụ, với Cassandra, điều kiện thường dùng `R + W > RF` **chưa đủ** để chứng minh mọi đọc đều tuyến tính vì còn topology, thất bại từng node, xung đột timestamp và lựa chọn CL; cần thử trong cấu hình thực tế. Với DynamoDB, strong consistent read chỉ áp dụng cho bảng và LSI ở các điều kiện hỗ trợ, **không áp dụng GSI**.

## 6. Khi truy vấn quá chậm: tìm nút thắt thực sự

Một request chậm có thể bao gồm nhiều thao tác chậm vừa phải. Dùng **trace waterfall** để nhìn từng lần truy cập và thời gian chờ thay vì chỉ tìm “truy vấn chậm nhất”.

| Nhóm nguyên nhân | Dấu hiệu đặc trưng | Phép kiểm tra |
|---|---|---|
| Thiếu/sai index hoặc điều kiện không chọn lọc | Server scan lớn, nhiều bản ghi xét nhưng ít trả | Explain/plan, rows/docs examined, số bản ghi thực tế |
| Sort/aggregation đắt | Sort spill, CPU hoặc I/O tăng; limit không giảm công việc như dự đoán | Plan, sort key, memory/disk usage, index phù hợp |
| Hot key/partition, skew dữ liệu | Chỉ một số customer/tenant chậm | Cardinality theo partition, node metrics, request distribution |
| Payload và pagination | Server nhanh nhưng tải về nhiều batch, JVM nhiều object | Bytes returned, page size, batch count, heap/GC |
| N+1 hoặc truy vấn nối tiếp | Một request HTTP phát hàng trăm lệnh đơn lẻ | Span count, call graph, request-level counters |
| Pool cạn hoặc thread bị chặn | Acquisition wait tăng, active đạt ngưỡng, timeout | Pool metrics, thread dump, reactive blocking |
| Retry/timeout dây chuyền | Một thao tác được thử nhiều lần, P99 vọt | Retry counts, timeout budget, error class |
| Throttle/giới hạn tài nguyên | CPU/I/O bão hòa, quota bị chặn, queue tăng | Server metrics, throttling, rate-limit, concurrent queries |
| Chờ đồng bộ/lock/transaction | Latency tăng khi ghi/đọc cạnh tranh | Transaction traces, lock/contention metrics |
| Index/schema vừa thay đổi | Chậm đúng lúc deploy, migration hoặc build index | Dấu thời gian deploy, schema/index state, plan diff |

**Điểm quan trọng:** tối ưu “truy vấn” chỉ có ích nếu nút thắt thực sự nằm ở server execution. Thay đổi index khi thời gian chờ pool chiếm 90% thường không giải quyết tình trạng người dùng gặp. Tăng timeout có thể giảm lỗi timeout nhưng kéo dài hàng đợi và che giấu nguyên nhân.

## 7. Công cụ chẩn đoán theo từng kho NoSQL

Các ví dụ dưới đây dùng cấu trúc dữ liệu giả định; tên field, index và lệnh cần điều chỉnh cho hệ thống thật. Ưu tiên quyền **chỉ đọc**, dữ liệu ẩn danh, giới hạn số bản ghi và môi trường staging với dữ liệu đại diện. `EXPLAIN`/`PROFILE`, tracing hay `SLOWLOG` cũng tiêu tốn tài nguyên; kiểm tra phạm vi trước khi chạy trong production.

### 7.1. MongoDB: kiểm tra filter, kế hoạch và lượng quét

Giả sử collection `orders` có `tenantId`, `customerId`, `createdAt`, `deleted`. Truy vấn nghiệp vụ yêu cầu 20 đơn chưa xóa gần nhất:

```javascript
// mongosh - chỉ truy vấn đọc trên dữ liệu kiểm thử/đã được cấp quyền
const filter = {
  tenantId: "T7",
  customerId: "C42",
  deleted: false
};

db.orders.find(filter)
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats");
```

Đọc các trường chính trong `executionStats` và `winningPlan`:

- `nReturned`: số bản ghi thực sự trả ra; `totalDocsExamined`/`totalKeysExamined`: lượng dữ liệu/index phải xét. Tỷ lệ examined/returned quá lớn là **dấu hiệu** cần điều tra, không phải một ngưỡng chung cho mọi truy vấn.
- `COLLSCAN` hoặc index scan không phù hợp có thể là nguyên nhân, đặc biệt khi dataset tăng. `IXSCAN` không tự bảo đảm nhanh nếu vẫn phải đọc rất nhiều khóa/tài liệu.
- Stage `SORT` hoặc thao tác aggregation lớn có thể cần thêm bộ nhớ hoặc I/O; kiểm tra có sort theo index được không.
- Với sharding, cần kiểm tra truy vấn có định tuyến đúng shard key hay phải fan-out nhiều shard.
- Plan có thể thay đổi theo phân phối dữ liệu, tập tham số và phiên bản server. So cùng query shape với input có kích thước tương đương.

Một **index ứng viên** cho kiểu truy vấn này (chỉ tạo sau khi đánh giá workload ghi, kích thước index và các query khác) là:

```javascript
// DDL minh họa: chỉ đề xuất, không chạy tự động trên production
db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  deleted: 1,
  createdAt: -1,
  _id: -1
});
```

Đặt các trường equality trước trường sort là một điểm khởi đầu hợp lý; thứ tự và khả năng dùng index thực tế phải xác minh bằng `explain`. Nếu `deleted` có thể vắng trong bản ghi lịch sử, điều kiện `deleted:false` sẽ loại chúng; đó là vấn đề hợp đồng dữ liệu, không phải vấn đề index. Nếu `createdAt` đang lưu dưới dạng chuỗi ở một phần tài liệu, cần xử lý schema và kiểu dữ liệu trước khi kết luận sort.

Ví dụ Java MongoDB Sync Driver để đảm bảo filter, sort và limit được chuyển xuống server:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

List<Document> latestOrders(MongoCollection<Document> orders,
                            String tenantId, String customerId) {
    var filter = Filters.and(
        Filters.eq("tenantId", tenantId),
        Filters.eq("customerId", customerId),
        Filters.eq("deleted", false)
    );

    return orders.find(filter)
        .sort(Sorts.orderBy(
            Sorts.descending("createdAt"),
            Sorts.descending("_id")
        ))
        .limit(20)
        .maxTime(2, TimeUnit.SECONDS)
        .into(new ArrayList<>());
}
```

`maxTime` là giới hạn thời gian xử lý phía server cho thao tác tương ứng; nó **không thay thế** timeout cho network, chọn server hoặc chờ connection pool ở driver. Khi điều tra, ghi rõ cấu hình timeout và cơ chế retry của driver.

### 7.2. Redis: phân biệt giá trị cache cũ với độ trễ truy cập

Dùng một key đã biết từ trường hợp lỗi (trong phạm vi quyền truy cập được cấp):

```text
TYPE tenant:T7:orders:v2:C42
TTL tenant:T7:orders:v2:C42
GET tenant:T7:orders:v2:C42
```

Cách đọc `TTL`: `-2` nghĩa là key không tồn tại, `-1` nghĩa là key tồn tại nhưng không có thời hạn hết hạn, giá trị không âm là số giây còn lại (có thể xê dịch do thời gian). Một key không có TTL chưa chắc là lỗi; đối chiếu chính sách cache của operation.

Các lệnh quan sát hữu ích:

```text
INFO stats
INFO commandstats
SLOWLOG GET 20
LATENCY DOCTOR
```

`SLOWLOG` ghi thời gian thực thi lệnh phía Redis theo ngưỡng cấu hình, **không bao gồm toàn bộ thời gian truyền mạng và xử lý tại client**. `LATENCY DOCTOR` cần dữ liệu latency monitor phù hợp, nếu chưa cấu hình có thể không đủ tín hiệu. Không bật `MONITOR` kéo dài trong production vì tạo tải và có thể lộ tham số lệnh. Không dùng `KEYS *` để dò toàn bộ keyspace khi đang tải lớn; nếu cần duyệt, cân nhắc `SCAN` theo batch, lưu ý nó có thể trả trùng và không là snapshot nhất quán.

Với cache miss tăng đột ngột, kiểm tra `expired_keys`, `evicted_keys`, memory pressure, key version và TTL phân phối. Với lỗi dữ liệu cũ, xem tiến trình invalidate khi commit và thứ tự giữa writer với cache writer; **tăng TTL** có thể làm tình hình tệ hơn.

### 7.3. Cassandra: phân vùng, consistency, tombstone và paging

Ví dụ thiết kế bảng truy vấn theo partition key rõ ràng:

```sql
-- CQL: một partition là một khách hàng trong một ngày
CREATE TABLE orders_by_customer_day (
    tenant_id text,
    customer_id text,
    day_bucket date,
    created_at timestamp,
    order_id uuid,
    status text,
    PRIMARY KEY ((tenant_id, customer_id, day_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Để đọc theo ngày, truy vấn phải cung cấp **đầy đủ partition key**, kể cả `day_bucket`:

```sql
SELECT created_at, order_id, status
FROM orders_by_customer_day
WHERE tenant_id = 'T7'
  AND customer_id = 'C42'
  AND day_bucket = '2026-11-29'
LIMIT 20;
```

Bảng minh họa này **không** tự đáp ứng yêu cầu “20 đơn mới nhất qua nhiều ngày”: Java phải truy vấn các bucket cần thiết với giới hạn và ghép kết quả theo thứ tự, hoặc thiết kế mô hình truy vấn khác. Bỏ `day_bucket` rồi thêm `ALLOW FILTERING` có thể khiến query thành quét cực lớn hoặc không phù hợp với thiết kế partition.

Trong `cqlsh`, có thể bật tracing cho **truy vấn chọn lọc, số lượng nhỏ** tại môi trường cho phép:

```text
CONSISTENCY LOCAL_QUORUM;
TRACING ON;
-- Chạy một SELECT cụ thể với partition key đã biết.
TRACING OFF;
```

Đối chiếu CL đọc/ghi, replication factor và node nhận truy vấn với mục tiêu tính mới. Quan sát số SSTable được đọc, tombstone, độ lớn partition, read latency, timeout, GC, compaction và sự phân bổ tải giữa các node. Partition rất rộng hoặc nhiều tombstone có thể khiến `LIMIT 20` vẫn phải quét nhiều cell. `LOCAL_QUORUM` không phải lựa chọn mặc định đúng trong mọi tình huống; nó ảnh hưởng latency và availability, phải căn cứ vào topology, yêu cầu nghiệp vụ và chế độ lỗi.

Ở Java driver, xem `page size`, request timeout, số round trip do paging, idempotency/retry policy và token-aware routing. Không tải toàn bộ `ResultSet` vô hạn vào bộ nhớ để lấy 20 bản ghi; đặt giới hạn tại query và kiểm tra số page/batch đã tiêu thụ.

### 7.4. Neo4j: index lookup và độ mở rộng quan hệ

Giả sử `Customer` có `tenantId`, `id`, quan hệ `PLACED` tới `Order`. Đọc plan bằng `EXPLAIN`:

```cypher
EXPLAIN
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PLACED]->(o:Order)
RETURN o
ORDER BY o.createdAt DESC, o.id DESC
LIMIT 20;
```

Khi dùng `PROFILE` trên truy vấn **chỉ đọc** trong môi trường an toàn, theo dõi số dòng qua từng operator, `DB Hits`, mở rộng quan hệ, sort, memory và operator làm nở số kết quả. `EXPLAIN` cho kế hoạch ước lượng; `PROFILE` thực thi truy vấn và báo số liệu thực. Không `PROFILE` câu Cypher có hiệu ứng ghi nếu không chủ ý cho phép thực thi.

Index ứng viên để tìm customer nhanh:

```cypher
CREATE INDEX customer_tenant_id IF NOT EXISTS
FOR (c:Customer) ON (c.tenantId, c.id);
```

Index trên `Customer` giúp tìm điểm bắt đầu; nó **không** giải quyết fan-out nếu một customer có hàng triệu quan hệ `PLACED`. Khi đó cân nhắc mô hình theo thời gian, hướng cạnh, cách truy vấn trang và tập con đã được materialize. Cẩn thận với `OPTIONAL MATCH` hoặc nhiều đường `MATCH` nhân số hàng; dùng `DISTINCT` để che lặp thường tăng chi phí và có thể che nguyên nhân mô hình sai.

Đối với lỗi tính mới trong cluster, xem access mode/session, database được chọn, bookmark được truyền giữa thao tác ghi và đọc, cùng lag theo routing. Nếu Java mở session mới mà bỏ bookmark khi cần causal chaining, truy vấn đọc có thể gặp trạng thái chưa được replica áp dụng. Tránh ghép giá trị đầu vào trực tiếp vào chuỗi Cypher; dùng parameter vừa an toàn vừa giúp tái sử dụng kế hoạch.

### 7.5. DynamoDB: nhánh mở rộng khi module dùng managed key-value/document

Khi `Query` trả thiếu hoặc chậm, đối chiếu đúng partition key, sort-key condition, `FilterExpression` và index đích. `FilterExpression` được áp dụng sau khi đọc dữ liệu theo khóa và không làm giảm số item đã đọc để tính read capacity theo cách tưởng tượng. So `ScannedCount`, `Count`, `ConsumedCapacity`, `LastEvaluatedKey` và throttling; nếu có `LastEvaluatedKey`, client cần tiếp tục phân trang để có đủ tập kết quả theo hợp đồng. `Scan` toàn bảng là dấu hiệu đáng xem lại nếu access pattern vốn phải truy vấn theo khóa. Với GSI, không yêu cầu strong consistent reads vì GSI chỉ hỗ trợ eventual consistency.

## 8. Bốn kịch bản điều tra có đầu vào, phép thử và kết luận

### Kịch bản A — Sau deploy, API trả sai danh sách khách hàng

**Quan sát:** chỉ một nhóm customer có kết quả trống, trong khi công cụ quản trị nhìn thấy đơn hàng. MongoDB kết nối bình thường; API thường trả HTTP 200 với `[]`.

**Giả thuyết:** client Java bắt đầu truyền `customerId` dưới kiểu số, trong khi tài liệu lưu chuỗi; hoặc nhánh truy vấn mới quên `tenantId`.

**Kiểm chứng:**

1. So request đã ẩn danh và filter do driver gửi với hợp đồng của API.
2. Chọn một ID lỗi; lấy metadata kiểu dữ liệu trực tiếp từ bản ghi gốc bằng quyền chỉ đọc.
3. So kết quả với filter đầy đủ và từng biến thể kiểu dữ liệu trên tập dữ liệu kiểm thử.
4. So mã mapping giữa hai bản phát hành; rà soát kiểm thử phân quyền nhiều tenant.

**Xử lý:** chuẩn hóa kiểu ID tại biên API/repository theo schema, bắt buộc điều kiện `tenantId` tại lớp truy cập, tách lỗi truy vấn với “không tìm thấy”. Nếu đã có dữ liệu lẫn kiểu, cần chiến lược migration có kiểm soát và tương thích đọc trong giai đoạn chuyển đổi.

**Chấp nhận:** cùng bộ fixture tenant/case sensitive/ID kiểu khác nhau phải trả đúng; request của tenant khác không nhìn thấy dữ liệu; không phát sinh silent empty result khi truy vấn thực sự lỗi.

### Kịch bản B — Đơn hàng vừa tạo không xuất hiện ngay

**Quan sát:** thao tác ghi đã xác nhận, truy vấn trực tiếp MongoDB thấy đơn; API đọc lần đầu đôi khi trả dữ liệu cũ, sau một khoảng mới thấy.

**Giả thuyết:** Redis cache giữ page cũ; hoặc đường đọc dùng secondary chưa bắt kịp.

**Kiểm chứng:**

1. Lập timeline `write_ack → commit → cache_invalidate → next_read`.
2. So kết quả cache hit, cache miss và đọc trực tiếp nguồn chính.
3. Kiểm tra version, TTL, cache key theo tenant/filter/sort và nhật ký invalidation.
4. Nếu cache không gây lỗi, thu read preference/concern, node và replication lag.

**Xử lý:** thiết kế invalidate hoặc version hóa cache theo transaction boundary; với luồng cần read-your-writes, dùng phương thức đọc và session/consistency phù hợp. Sự đồng bộ với cache phải xét các race khi hai writer ghi chồng nhau.

**Chấp nhận:** trong ngưỡng freshness đã định, API nhìn thấy đơn mới; các trường hợp write fail/retry/cache miss vẫn trả dữ liệu đúng; theo dõi tỷ lệ stale read nếu có phép đo tin cậy.

### Kịch bản C — P95 cao với khách hàng có nhiều đơn

**Quan sát:** P95 tăng từ 150 ms lên 2,5 s sau khi thêm sort; một vài customer có hàng trăm nghìn đơn gây đa số request chậm.

**Giả thuyết:** truy vấn MongoDB lọc đúng nhưng thiếu compound index phục vụ filter và sort, hoặc ứng dụng đang lấy tất cả đơn rồi sort trong Java.

**Kiểm chứng:**

1. Dùng trace để phân biệt server time, connection wait và mapping time.
2. Đối chiếu `limit` tại server với số document driver tải và số lần round trip.
3. Dùng `explain("executionStats")` với hai cỡ cardinality; so `nReturned`, docs/keys examined và sort stage.
4. Thử index ứng viên và cùng query trên dataset đại diện; đo cả ảnh hưởng tới ghi và storage.

**Xử lý:** đẩy filter/sort/limit xuống MongoDB, sửa compound index theo truy vấn thật, giảm projection, chuyển sang keyset pagination khi cần. Không tăng page size vô hạn để che sort tốn kém.

**Chấp nhận:** vẫn trả đúng 20 đơn mới nhất, không trùng giữa các trang theo hợp đồng, P95/P99 đạt ngưỡng mục tiêu trên cả customer nhỏ và lớn; theo dõi chi phí write sau khi thêm index.

### Kịch bản D — Cassandra chậm chỉ ở một số ngày/partition

**Quan sát:** truy vấn lịch sử sự kiện thường rất nhanh; riêng một số partition có timeout dù kết nối và phần lớn truy vấn bình thường.

**Giả thuyết:** partition quá rộng, tombstone tích lũy từ TTL/xóa hoặc node nhận tải mất cân bằng; `LIMIT` thấp không đồng nghĩa ít dữ liệu phải đọc.

**Kiểm chứng:**

1. So partition key và số event/ngày ở partition nhanh/chậm.
2. Bật tracing chọn lọc, xem latency, số SSTable/tombstone, trạng thái compaction/GC và timeout.
3. Xem truy vấn có dùng đúng bucket và clustering order không; xác nhận paging/retry.
4. Kiểm tra CL và topology trong lúc lỗi, tránh kết luận chỉ từ một trace.

**Xử lý:** điều chỉnh bucket theo tải thực tế, chính sách TTL và lifecycle, hạn chế truy vấn quét partition rộng; lên kế hoạch migration an toàn nếu cần đổi bảng theo query. Với hot partition, có thể cần phân mảnh khóa hoặc điều chỉnh access pattern, đổi lại logic đọc hợp nhất và độ phức tạp.

**Chấp nhận:** cùng bộ request và tỷ lệ phân vùng lớn đạt SLO, timeout giảm, kết quả đúng thứ tự và đủ trang; đo thêm ảnh hưởng compaction và storage sau thay đổi.

## 9. Checklist ngắn khi trực chiến

- [ ] Có request/trace ID, mốc thời gian, phiên bản và mẫu kết quả lỗi đã ẩn danh.
- [ ] Đã xác nhận hợp đồng tenant, filter, sort, page, freshness và trường hợp trả rỗng.
- [ ] Đã so cache/replica với dữ liệu gốc theo cùng điều kiện.
- [ ] Đã đối chiếu raw record, dữ liệu driver nhận, object Java và JSON response.
- [ ] Đã xác định phần thời gian thuộc pool, retry, network, server, paging và mapping.
- [ ] Nếu server chậm: đã xem plan/index/partition/cardinality trên dữ liệu đại diện.
- [ ] Nếu chỉ vài khóa chậm: đã kiểm tra skew, hot partition, tombstone và payload.
- [ ] Đã đánh giá tác động tới write, consistency và phân quyền trước khi tối ưu.
- [ ] Đã đo sau sửa trên cả input bình thường, input lệch lớn và tình huống lỗi.
- [ ] Đã ghi nguyên nhân, bằng chứng, thay đổi, cách rollback và kiểm thử hồi quy.

Mẫu ghi nhận sự cố có thể dùng trực tiếp:

```text
Incident / trace:
Thời điểm + phiên bản ứng dụng:
Operation + store + query fingerprint:
Hợp đồng đúng (scope/filter/sort/page/freshness):
Kết quả thực tế / kết quả kỳ vọng:
Latency end-to-end / chờ pool / server / decode:
Cache hit, TTL, source node, CL/read preference:
Plan / docs examined / partitions / DB Hits:
Giả thuyết và phép thử bác bỏ:
Thay đổi đề xuất + rollback:
Bằng chứng sau sửa (correctness + P95/P99):
```

## 10. Các sai lầm thường làm chẩn đoán kéo dài

1. **Dựa vào health check:** `ping` xanh chỉ khẳng định một đường giao tiếp, không chứng minh đúng dữ liệu, kế hoạch truy vấn hoặc SLO.
2. **Kết luận từ một mẫu nhanh:** dữ liệu NoSQL có độ lệch partition và workload; cần kiểm tra cả key/tenant lớn, nhiều lần đọc và các phân vị.
3. **Chỉ xem server:** phần lớn thời gian có thể nằm tại pool, client retry, tuần tự hóa, N+1 hoặc network.
4. **Bỏ qua tính đúng đắn khi tối ưu:** nới consistency hoặc bỏ filter có thể cải thiện tốc độ nhưng vi phạm yêu cầu nghiệp vụ.
5. **Đánh đồng `LIMIT` với ít việc:** server vẫn phải đọc, lọc, sort hoặc quét tombstone trước khi lấy được số hàng yêu cầu.
6. **Thấy `IXSCAN` rồi dừng:** index có mặt vẫn có thể rất kém chọn lọc; cần xem lượng examined, plan, cardinality và tài nguyên.
7. **Cho rằng cache có TTL là không cũ:** TTL không bảo đảm dữ liệu mới ngay sau ghi và không khắc phục sai cache key.
8. **Thử truy vấn nguy hiểm trực tiếp trên production:** `SCAN` diện rộng, `PROFILE` có ghi, `MONITOR` kéo dài, tạo index lớn hoặc truy vấn không giới hạn có thể làm sự cố nặng hơn.
9. **Tăng timeout trước khi tìm nguyên nhân:** timeout dài hơn có thể chiếm pool lâu hơn và làm P99 xấu hơn.
10. **Không lưu plan và kết quả trước sửa:** thiếu bằng chứng khiến khó xác nhận nguyên nhân gốc, khó rollback và khó phòng tái diễn.

## 11. Kết quả học tập mong đợi

Sau bài này, người học có thể nhận một tình huống “**kết nối được nhưng truy vấn sai hoặc chậm**” trong ứng dụng Java, dựng được hợp đồng dữ liệu và hiệu năng; phân biệt lỗi filter/mapping/cache/consistency với lỗi index/partition/pool/retry; dùng tín hiệu quan sát thích hợp cho MongoDB, Redis, Cassandra và Neo4j; lựa chọn một thay đổi có thể kiểm chứng; và chứng minh bằng dữ liệu rằng kết quả **vừa đúng nghiệp vụ, vừa đạt mức hiệu năng cần thiết**.

Để tự luyện, hãy tạo hai bộ fixture cho API đơn hàng: một customer nhỏ và một customer rất lớn; thêm bản ghi có `createdAt` trùng nhau, bản ghi xóa mềm và một cache entry cũ. Ghi trace của API, so kết quả từ nguồn chính, thử `explain` theo hai mức cardinality, rồi viết một báo cáo nguyên nhân kèm kết quả trước/sau và phép kiểm thử hồi quy.
