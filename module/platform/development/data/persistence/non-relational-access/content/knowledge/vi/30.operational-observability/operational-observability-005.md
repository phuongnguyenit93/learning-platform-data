# Log truy vấn chậm với giới hạn dữ liệu nhạy cảm

## 1. Mục tiêu và bối cảnh

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Các truy vấn chậm có thể bắt nguồn từ thiếu chỉ mục, đọc quá nhiều dữ liệu, partition nóng, traversal graph phình to, chờ connection, chờ replica, nghẽn mạng hoặc tranh chấp tài nguyên. Muốn tối ưu, nhóm vận hành cần bằng chứng về thời điểm, loại thao tác, mức độ và nơi phát sinh độ trễ.

Tuy nhiên, câu truy vấn và tham số rất dễ chứa **email, số điện thoại, ID khách hàng, thông tin thanh toán, địa chỉ, access token, session key, dữ liệu trong document hoặc nội dung quan hệ graph**. Ghi lại nguyên văn để điều tra có thể tạo một bản sao dữ liệu nhạy cảm trong hệ thống log, nơi có nhiều người truy cập và có vòng đời lưu trữ khác với database nguồn.

Chủ đề **Quan sát vận hành** đặt ra mục tiêu: **phát hiện truy vấn chậm, định vị nguyên nhân và bảo vệ dữ liệu trong toàn bộ chuỗi thu thập, truyền, lưu trữ và truy vấn log**. Người học cần:

- Phân biệt độ trễ đầu cuối của request, thời gian lời gọi driver, thời gian chờ pool và thời gian thực thi phía database.
- Thiết kế sự kiện slow-query có cấu trúc, chỉ chứa các trường được phép, hạn chế cardinality.
- Biết đặc điểm và giới hạn bảo mật của công cụ quan sát MongoDB, Redis, Cassandra, Neo4j.
- Sử dụng metric, trace, slow-query event và server statistics cùng nhau mà không ghi tham số người dùng.
- Thiết lập ngưỡng, sampling, chính sách retention, quyền truy cập và quy trình chẩn đoán sâu có thời hạn.

## 2. "Chậm" ở tầng nào?

Một thao tác đọc dữ liệu đi qua nhiều giai đoạn:

~~~text
HTTP request / message consumer
          |
          v
Java service  -- chờ thread hoặc executor
          |
          v
Repository    -- chờ connection / queue của driver
          |
          v
Network       -- truyền và nhận
          |
          v
Database      -- thực thi câu lệnh, chờ tài nguyên/replica
          |
          v
Java driver   -- đọc batch, decode, ánh xạ kết quả
          |
          v
HTTP response
~~~

**Client operation latency** là khoảng thời gian từ khi ứng dụng gọi driver đến lúc thao tác cần đo hoàn tất. **Server execution time** do database ghi nhận theo ngữ nghĩa của nó; thường không bao gồm chờ connection ở Java hoặc toàn bộ round trip. **API end-to-end latency** bao gồm nhiều công việc khác, chẳng hạn xác thực, xử lý logic, serialize kết quả và gọi dịch vụ khác.

Ví dụ API mất **510 ms**: chờ pool 170 ms, mạng 55 ms, server xử lý 95 ms, đọc và giải mã nhiều batch 190 ms. Nếu chỉ thấy server execution 95 ms, rất dễ kết luận sai rằng truy vấn không có vấn đề. Ngược lại, API chậm không có nghĩa thêm index sẽ giúp nếu phần lớn thời gian nằm ở hàng đợi Java.

| Điểm đo | Phạm vi | Hỏi được điều gì? |
| --- | --- | --- |
| API latency | Từ tiếp nhận đến trả response | Người dùng mất bao lâu? |
| Driver/client latency | Từ gọi driver đến hoàn tất thao tác cần đo | Tầng truy cập dữ liệu mất bao lâu? |
| Pool acquisition duration | Từ xin connection đến nhận connection | Có nghẽn pool không? |
| Server execution duration | Thời gian database báo cho lệnh | Database có thực thi chậm không? |
| Cursor/stream consumption | Từ trang đầu đến tải xong dữ liệu cần dùng | Phần đọc kết quả có quá lớn không? |

Tên metric thực tế tùy driver và thư viện observability. Khi so sánh, phải kiểm tra **định nghĩa điểm bắt đầu/kết thúc** và đơn vị thời gian. Không được cộng p95 từng thành phần rồi coi đó là p95 của toàn request, vì các percentile có phân phối và quan hệ khác nhau.

### Ngưỡng truy vấn chậm

Một ngưỡng cố định cho mọi thao tác có thể tạo nhiễu. Truy vấn theo ID với index thường có ngân sách ngắn hơn một báo cáo dài hoặc traversal graph. Nên đặt ngưỡng theo **operation ID** ổn định, dựa trên SLO và baseline dưới tải mục tiêu.

| Operation ví dụ | Ngưỡng minh họa ở client | Lưu ý |
| --- | ---: | --- |
| Đọc sản phẩm theo ID | 100 ms | Đọc đơn giản, kết quả nhỏ |
| Danh sách đơn phân trang | 250 ms | Có sort/filter và phân trang |
| Cập nhật đơn hàng | 350 ms | Có thể gồm chờ transaction/replica |
| Báo cáo nền | 2.000 ms | Mục tiêu khác đường API tương tác |

Đây chỉ là **thông số để thực hành**, không phải tiêu chuẩn hiệu năng cho mọi hệ thống. Ngưỡng phía Redis SLOWLOG lại có ngữ nghĩa và đơn vị khác với client-side slow threshold; không so sánh trực tiếp khi chưa quy đổi và hiểu điểm đo.

## 3. Rủi ro dữ liệu trong công cụ quan sát

| Nguồn phát sinh | Nội dung có thể nhạy cảm | Cách kiểm soát |
| --- | --- | --- |
| MongoDB filter/pipeline/command | Email trong filter, token trong document, giá trị stage aggregation | Không log BSON nguyên văn; dùng ID thao tác cố định |
| Redis command arguments | Key chứa user ID, giá trị SET, token phiên | Không ghi raw command/key/value; dùng logical operation |
| Cassandra CQL/bind values | Partition key, mã tài khoản, tham số SELECT/INSERT | Tắt parameter logging; không ghi BoundStatement nguyên vẹn |
| Neo4j Cypher và parameters | Literal trong query, thuộc tính node, danh sách UNWIND | Không ghi literal hoặc tham số; dùng query ID đã định nghĩa |
| Error messages và stack traces | Câu query hoặc một phần dữ liệu trong exception | Log loại/mã lỗi được cho phép, tránh tự động xuất toàn bộ message |
| Query plan, tracing, profiler | Query text, namespace, values và metadata schema | Chỉ xem trong phạm vi được phân quyền; làm sạch trước khi chia sẻ |
| Auto instrumentation | HTTP query, headers, statement, trace baggage | Kiểm tra cấu hình encoder/exporter và filter ở collector |
| Correlation IDs | Email, account ID hoặc session token do người dùng cung cấp | Sử dụng ID ngẫu nhiên do hệ thống sinh, không nhúng PII |

Đáng chú ý, **hash một giá trị không tự động làm nó an toàn**. Email, số điện thoại hoặc ID có miền giá trị nhỏ vẫn có thể bị dò và liên kết giữa nhiều log. Nếu cần đối chiếu danh tính cho điều tra có kiểm soát, lưu định danh trong hệ thống chuyên dụng với quyền truy cập và vòng đời phù hợp; slow-query log mặc định không cần trường đó.

Một số hệ thống tạo tên key, collection, tenant hoặc namespace bằng dữ liệu người dùng. Vì vậy cả tên tài nguyên cũng phải đến từ **danh sách logic cố định**, thay vì chép chuỗi truy vấn hoặc tên key thực tế.

## 4. Schema slow-query log tối thiểu

Để điều tra lỗi phổ biến, phần lớn trường hợp chỉ cần những thuộc tính sau:

| Trường | Ví dụ | Quy tắc |
| --- | --- | --- |
| event | db_slow_operation | Enum cố định |
| service | order-api | Từ cấu hình service, không từ request |
| datastore | mongodb / redis / cassandra / neo4j | Enum đã cho phép |
| operation | inventory_find_by_sku | ID chức năng do code định nghĩa |
| resource | inventory | Tên logic do code định nghĩa |
| duration_ms | 184 | Số đo; giới hạn giá trị hợp lệ |
| threshold_ms | 120 | Ngưỡng đã dùng khi phát hiện |
| outcome | success / timeout / error / cancelled | Enum, không ghi exception message |
| trace_id | ID ngẫu nhiên nếu có | Không dùng email, userId, session token |
| sampled | true | Phân biệt log được lấy mẫu |

Ví dụ sự kiện JSON **không chứa tham số hoặc dữ liệu kết quả**:

~~~json
{
  "event": "db_slow_operation",
  "service": "order-api",
  "datastore": "mongodb",
  "operation": "inventory_find_by_sku",
  "resource": "inventory",
  "duration_ms": 184,
  "threshold_ms": 120,
  "outcome": "success",
  "sampled": true
}
~~~

Schema này giúp tổng hợp theo thao tác, tìm thời điểm bất thường và nối tới metric hoặc trace. Thông tin về tập khách hàng bị ảnh hưởng nên được điều tra qua hệ thống có quyền phù hợp, không đưa vào tất cả log.

**Danh sách trường cho phép (allowlist) tốt hơn che dữ liệu theo regex.** Regex xóa vài trường tên password, phone hay token không bảo vệ được BSON lồng nhau, Cypher literal, JSON escape, Redis key hoặc giá trị trong thông báo lỗi. Giữ operation ID như **orders_list_by_status_v2** từ code, thay vì băm hoặc lưu nguyên raw query text.

~~~text
Java app / driver instrumentation
             |
     allowlist fields
     validate enums, sizes
             |
             v
Structured logger
             |
     sampling / rate limit
             |
             v
Collector (kiểm tra attributes, quotas)
             |
             v
Central log storage
       |          |
    access       retention,
    control      deletion, audit
       |
       v
Dashboard / incident investigation
~~~

Lưu ý: framework có thể tự thêm **MDC, HTTP headers, principal, userId, baggage hoặc exception** sau khi ứng dụng tạo bản log tối giản. Do đó phải kiểm tra **cả event cuối cùng ở kho log**, không chỉ thông điệp ở lớp repository.

## 5. Ví dụ Java: đo và ghi log thao tác chậm an toàn

Ví dụ dưới đây dùng MongoDB synchronous Java Driver và SLF4J. Tham số **sku** đi vào filter nhưng tuyệt đối không xuất hiện trong log; cả document kết quả cũng không được log.

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import java.util.concurrent.TimeUnit;
import org.bson.Document;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class InventoryReader {
    private static final Logger LOG =
        LoggerFactory.getLogger(InventoryReader.class);

    // Chỉ minh họa. Trong sản xuất, cấu hình theo operation.
    private static final long SLOW_THRESHOLD_MS = 120;

    private final MongoCollection<Document> inventory;

    public InventoryReader(MongoCollection<Document> inventory) {
        this.inventory = inventory;
    }

    public Document findBySku(String sku) {
        long startNs = System.nanoTime();
        String outcome = "error";
        try {
            Document result = inventory
                .find(Filters.eq("_id", sku))
                .first();
            outcome = "success";
            return result;
        } finally {
            long elapsedNs = System.nanoTime() - startNs;
            long elapsedMs =
                TimeUnit.NANOSECONDS.toMillis(elapsedNs);

            if (elapsedMs >= SLOW_THRESHOLD_MS) {
                LOG.warn(
                    "event=db_slow_operation datastore=mongodb " +
                    "operation=inventory_find_by_sku resource=inventory " +
                    "duration_ms={} threshold_ms={} outcome={}",
                    elapsedMs, SLOW_THRESHOLD_MS, outcome
                );
            }
        }
    }
}
~~~

**Vì sao đo như vậy?** **System.nanoTime()** phù hợp để tính thời lượng, không bị chi phối bởi việc điều chỉnh giờ hệ thống như đồng hồ wall-clock. Khối **finally** đo cả lời gọi thành công và lời gọi ném exception. **first()** trả về sau khi có document đầu tiên hoặc biết không có dữ liệu; với cursor nhiều batch hoặc stream bất đồng bộ, cần đo đến khi hoàn tất phần dữ liệu mà ứng dụng thực sự tiêu thụ.

Ở đoạn minh họa này:

1. **operation** và **resource** là hằng, không chứa dữ liệu đầu vào.
2. Không log **sku**, BSON filter, document, exception message hoặc toàn bộ **Throwable**; những thông tin này có thể chứa giá trị nhạy cảm.
3. **outcome** chỉ là enum đơn giản. Để phân loại timeout/cancelled chính xác, ánh xạ từ loại lỗi của driver mà không chép nguyên error message.
4. Hệ thống thực có thể xuất JSON bằng structured logging encoder; ví dụ đang dùng định dạng key-value dễ đọc để minh họa nội dung.
5. Ngưỡng slow log không thay thế timeout. Timeout được cấu hình riêng theo ngân sách request và driver.

### Ghi metric ngay cả khi không có slow log

Nếu một thao tác nhanh 15 ms, nó vẫn phải đi vào latency histogram. Nếu chậm 1500 ms nhưng sự kiện được loại do sampling, nó cũng vẫn phải vào histogram để tính p95/p99 và SLO.

~~~java
// Pseudocode: minh họa vị trí ghi metric, không phải API hoàn chỉnh.
long startNs = System.nanoTime();
String outcome = "error";
try {
    executeDatabaseOperation();
    outcome = "success";
} finally {
    long elapsedNs = System.nanoTime() - startNs;
    recordDurationHistogram(
        "db.client.operation.duration",
        "operation", "inventory_find_by_sku",
        "outcome", outcome,
        elapsedNs
    );
    if (elapsedNs >= configuredSlowThresholdNs) {
        emitAllowlistedSlowEvent(elapsedNs, outcome);
    }
}
~~~

Không gắn **userId**, email, query text, Redis key, document ID hoặc account number vào metric labels. Nhãn có cardinality cao vừa gây quá tải hệ thống giám sát vừa có thể tạo rủi ro quyền riêng tư. Thay vào đó dùng enum **datastore / operation / outcome** ổn định.

## 6. Chẩn đoán đúng đặc điểm của từng NoSQL

### 6.1. MongoDB: diagnostic logs, profiler và query shape

MongoDB cung cấp thông tin về thao tác chậm qua **diagnostic logging**, **database profiler** và các cơ chế thống kê/giải thích truy vấn, tùy phiên bản và hình thức triển khai. Ngưỡng chậm, sampling và mức thu thập có thể được điều chỉnh nhưng có chi phí vận hành.

Profiler hoặc diagnostic log có thể bao gồm **command, filter, aggregation pipeline, namespace, plan summary, số document examined và thời gian thực thi**. Không mặc định những trường này đã xóa dữ liệu nhạy cảm. Dữ liệu trong **system.profile** phải được bảo vệ bằng quyền đọc giới hạn và chính sách vòng đời, tương tự log chẩn đoán có dữ liệu người dùng.

Quy trình điều tra:

- Từ log Java, tìm **operation ID** và khoảng thời gian chậm; so sánh driver latency với connection pool wait và thống kê database.
- Nếu thời gian server lớn, xem chỉ mục, lượng document/keys examined, sort, batch size và truy vấn theo **query shape**, ưu tiên dữ liệu thử nghiệm không nhạy cảm cho **explain**.
- Khi phải kích hoạt profiling chi tiết, chỉ thu trên môi trường, khoảng thời gian và tài khoản đã kiểm soát. Tránh sao chép nguyên mẫu BSON/filter từ production sang ticket hoặc chat.
- Xem read/write concern, read preference, replica lag và transaction nếu latency liên quan đến replication hoặc checkout connection.

Nếu server mất 30 ms nhưng pool chờ 300 ms, tối ưu index có thể không giải quyết được; cần quan sát kết nối đang dùng, cursor chưa đóng và mức in-flight.

### 6.2. Redis: hiểu chính xác SLOWLOG

Redis **SLOWLOG** lưu thông tin các command vượt ngưỡng thời gian thực thi mà Redis đã cấu hình. **Thời gian ở SLOWLOG không bao gồm phần lớn thời gian gửi/nhận mạng hoặc xử lý ở Java client**. Do đó một lệnh GET có thể chậm 150 ms nhìn từ Lettuce, dù Redis chỉ thực thi command trong 2 ms.

Trong một môi trường vận hành được phép, có thể kiểm tra các mục gần nhất bằng:

~~~text
SLOWLOG GET 10
~~~

**Không copy nguyên output vào hệ thống log/ticket chung.** Các bản ghi SLOWLOG có thể chứa command và arguments/key nhạy cảm, dù các phiên bản/cấu hình có giới hạn số lượng hoặc độ dài argument. Ngưỡng Redis SLOWLOG tính bằng **microsecond** cho thời gian thực thi phía Redis; ngưỡng ở repository Java thường tính bằng **millisecond**.

Đo bổ sung từ phía client: round-trip latency, số command đang đợi, connection state, event-loop pressure, cache hit/miss và network. Bên server xem command mix, CPU, bộ nhớ, hot key và command chặn. Đừng bật log từng key/value để chẩn đoán một vấn đề có thể nhận biết từ metrics tổng hợp.

### 6.3. Cassandra: partition, node latency và tracing

Cassandra có thể chậm khi đọc partition quá lớn, gặp nhiều tombstone, compaction bận, replica/network bị chậm hoặc consistency level yêu cầu chờ nhiều node. **Cassandra Java Driver** có các metrics liên quan đến request latency, timeout, connection và số request đang xử lý; cần kết hợp với node metrics.

Tracing/query logging tùy phiên bản và distribution có thể ghi **CQL text, partition key hoặc thông tin trace** đủ để nhận diện người dùng hay dữ liệu nội bộ. Không đưa raw **BoundStatement** hoặc kết quả đọc ra logger. Chỉ bật tracing sâu khi có quyền và phạm vi chẩn đoán phù hợp.

Log ứng dụng nên chứa operation ID như **orders_by_account_month**, duration, outcome, datastore, và nhãn consistency level nếu cần phân tích và đã nằm trong tập cho phép. Để tìm nguyên nhân, quan sát partition size, read latency, tombstones, compaction, timeout và node đang chịu tải; thay đổi partition key phải bảo toàn correctness của truy vấn.

### 6.4. Neo4j: Cypher query logs và EXPLAIN/PROFILE

Neo4j hỗ trợ query logging và **EXPLAIN/PROFILE** để quan sát kế hoạch truy vấn, mức quét node/relationship, các bước expand và số hàng trung gian. Cấu hình query log, threshold, obfuscation và parameter logging khác nhau theo phiên bản và hình thức triển khai; luôn kiểm tra đúng cấu hình môi trường đang chạy.

Cypher có thể chứa literal ngay trong câu query:

~~~cypher
MATCH (u:User {email: 'example@sample.invalid'})
RETURN u
~~~

Sử dụng parameter thay literal, chẳng hạn điều kiện **email: $email**, giúp tách dữ liệu khỏi query text, nhưng **không được mặc nhiên log giá trị parameter**. Các plan và query log vẫn cần kiểm soát truy cập trước khi xuất sang kho phân tích chung.

Nếu traversal chậm, kiểm tra index tại điểm bắt đầu, chiều sâu traversal, node degree, số hàng trung gian, điều kiện lọc, pagination và driver pool. Một query graph chậm vì nở số quan hệ cần tối ưu mô hình truy vấn, không đơn thuần tăng số connection.

| Hệ quản trị | Nguồn điều tra | Rủi ro khi chia sẻ nguyên bản | Số liệu nên so kèm |
| --- | --- | --- | --- |
| MongoDB | Profiler, diagnostic log, explain | Command/filter/pipeline và namespace | Driver duration, pool checkout, keys/docs examined |
| Redis | SLOWLOG, server stats | Command/key/arguments | RTT client, pending commands, network |
| Cassandra | Tracing, query logging tùy môi trường, node metrics | CQL, partition key và trace | Request latency, timeout, compaction, tombstones |
| Neo4j | Query log, EXPLAIN/PROFILE | Cypher literals/parameters, schema | Traversal rows, pool acquisition, cluster routing |

## 7. Quy trình điều tra sâu có giới hạn dữ liệu

**Mức mặc định:** thu metric theo operation và log chậm bằng schema allowlist. Dùng **trace ID ngẫu nhiên** để liên kết các span liên quan mà không chép định danh người dùng. Giữ log tập trung với quyền truy cập phù hợp, vận hành dashboard theo tên thao tác và ngưỡng.

**Khi vẫn chưa xác định nguyên nhân:** kỹ sư có quyền có thể kích hoạt công cụ chẩn đoán mạnh hơn trên một nhóm node, operation hoặc khoảng thời gian ngắn. Nếu công cụ có khả năng ghi query text/parameters, dữ liệu phải được xử lý như dữ liệu nhạy cảm; giới hạn người xem, đường xuất, nơi lưu, thời gian tồn tại và xác nhận đã tắt chế độ chẩn đoán sau điều tra. Khi có thể, hãy tái hiện bằng dữ liệu giả lập/sanitized trong môi trường kiểm soát.

Không cho phép client tùy ý bật tham số HTTP như **debug=true** để hệ thống lập tức log toàn bộ query/filter và data cho bất cứ request nào. Bất kỳ thay đổi debug nào cũng cần có phạm vi vận hành, chủ sở hữu và cơ chế tự hết hạn nếu tổ chức cho phép.

### Vòng đời bảo vệ log

| Giai đoạn | Biện pháp | Nếu bỏ sót |
| --- | --- | --- |
| Thu thập | Allowlist, schema validation, không log bind values | Dữ liệu nhạy cảm lọt vào pipeline |
| Truyền | TLS, định danh collector, giới hạn đường xuất | Log bị nghe lén hoặc chuyển nhầm |
| Lưu trữ | Phân quyền, mã hóa dữ liệu lưu, tách môi trường | Người xem log phổ thông truy cập dữ liệu nhạy cảm |
| Truy vấn | Audit truy cập, quyền export riêng, giới hạn truy vấn | Khó phát hiện trích xuất hàng loạt |
| Vòng đời | Retention, xóa định kỳ và xử lý bản sao/snapshot | Bản sao dữ liệu tồn tại quá mục đích |
| Sự cố | Ngắt nguồn thu thập sai, xử lý dữ liệu đã ghi, đánh giá ảnh hưởng | Rò rỉ kéo dài ngay cả sau khi sửa code |

Thời hạn lưu log phải theo mục đích, chính sách của tổ chức và quy định áp dụng. Ví dụ đặt **14 ngày** retention chỉ là đề xuất giả định để thảo luận, không phải thời hạn pháp lý hay chuẩn bắt buộc.

## 8. Kiểm soát khối lượng log và vẫn nhìn được sự cố

Khi tải tăng, số lượng thao tác vượt ngưỡng có thể bùng nổ. Nếu mỗi request lại đồng bộ ghi nhiều log, hệ thống quan sát còn khiến ứng dụng chậm thêm. Giải pháp thường gồm:

1. **Metric histogram cho mọi thao tác phù hợp** để tính p50/p95/p99 và tỉ lệ timeout; tránh phụ thuộc vào log mẫu để đo SLO.
2. **Rate limiting hoặc sampling slow-query events** để giới hạn chi phí. Gắn thông tin sampling rõ ràng và không suy tỷ lệ chậm từ số log thô khi có lấy mẫu.
3. **Giới hạn kích thước trường và event**, kiểm soát queue/buffer của logger và collector; loại bỏ thuộc tính lạ.
4. **Tách quyền truy cập** giữa metric tổng hợp và các log/traces có thể chứa metadata nhạy cảm.
5. **Alert theo latency, error rate, saturation và workload**, không chỉ cảnh báo có vài dòng log vượt 100 ms.

Khi logging pipeline lỗi hoặc bị nghẽn, lựa chọn ứng xử phải được thiết kế rõ ràng để không kéo sập đường giao dịch; tuyệt đối không dùng cơ chế fallback tự động đẩy raw query sang một nơi không kiểm soát.

## 9. Ví dụ điều tra: API chậm nhưng database xử lý nhanh

Sau deploy, API xem danh sách đơn có p99 tăng từ **180 ms lên 1,2 giây**. Slow-query log Java báo operation **orders_list_by_status** mất **680 ms**, trong khi thời gian server MongoDB khoảng **50 ms**.

Trình tự phân tích:

1. Khoanh vùng thời gian, phiên bản release, nhóm API và operation ID. So sánh latency, throughput, timeout, error của cùng workload.
2. Tách driver latency thành chờ pool, mạng, server time và tiêu thụ kết quả. Nếu pool wait tăng, xem số connection đang dùng, in-flight requests và transaction/cursor bị giữ.
3. Nếu server time thực sự tăng, dùng explain an toàn để xem index scan, số document examined, sort, số record trả về và paging.
4. Kiểm tra thay đổi kích thước payload, cache hit/miss, phân bố key, số replica hoặc hot partition (tùy datastore).
5. Thay một yếu tố, chạy lại tải tương đương và kiểm tra cả tính đúng của dữ liệu, throughput và tail latency.

Ví dụ bản log cần thiết cho điều tra, không ghi filter:

~~~text
event=db_slow_operation service=order-api
datastore=mongodb operation=orders_list_by_status
resource=orders duration_ms=680 threshold_ms=250
outcome=success sampled=true
~~~

Nếu cần xem truy vấn thực, sử dụng kênh chẩn đoán được phân quyền và dữ liệu đã làm sạch; không thêm email, raw BSON, Redis key hay userId vào slow-query log mặc định để giải quyết một lần điều tra.

## 10. Bài thực hành theo ba workload

Giả sử hệ thống Java đang có:

- MongoDB: truy vấn **order_get_by_id**, bình thường 30–80 ms, thỉnh thoảng 400 ms; tham số **orderId**.
- Redis/Lettuce: thao tác **profile_cache_get**, bình thường 2–10 ms, thỉnh thoảng 200 ms; key thật chứa **customerId**.
- Neo4j: truy vấn **recommendations_by_user**, bình thường 90 ms, thỉnh thoảng 900 ms; tham số **userId**.

Yêu cầu nghiệp vụ: xác định nguyên nhân chậm mà **không xuất hiện giá trị orderId/customerId/userId, email, Redis key, query text, params hoặc bản ghi kết quả** ở log, metric label và trace export.

**Nhiệm vụ 1 — Thiết kế:** chọn threshold client latency theo operation, chẳng hạn **150/80/350 ms** tương ứng ba thao tác. Định nghĩa schema allowlist của slow-query event và enum outcome. Ghi chú rõ nguồn thông số là thí nghiệm, phải tinh chỉnh theo SLO và tải.

**Nhiệm vụ 2 — Ghi sự kiện:** với truy vấn MongoDB mất 400 ms, xuất:

~~~json
{
  "event": "db_slow_operation",
  "datastore": "mongodb",
  "operation": "order_get_by_id",
  "resource": "orders",
  "duration_ms": 400,
  "threshold_ms": 150,
  "outcome": "success",
  "sampled": true
}
~~~

Làm tương tự cho Redis và Neo4j nhưng vẫn chỉ dùng operation/resource logic, không chép key hoặc Cypher literal. Kiểm tra khi query ném exception: logger không tự đưa exception message chứa tham số ra ngoài.

**Nhiệm vụ 3 — Thử dữ liệu độc hại và dữ liệu nhạy cảm:** gửi tham số giả định chứa email, bearer token, chuỗi xuống dòng, ký tự JSON escape và giá trị rất dài. Soát **log cuối cùng ở collector**, trace attributes, MDC và metric labels. Bảo đảm không có giá trị đầu vào và trường string bất ngờ; event không bị tách dòng hoặc tạo log giả.

**Nhiệm vụ 4 — So sánh tầng đo:** giả lập Redis client latency 180 ms nhưng SLOWLOG chỉ báo command rất nhanh hoặc không ghi. Giải thích khác biệt điểm đo và đề xuất quan sát pending commands, RTT, event-loop pressure, network. Tiếp theo, giả lập MongoDB chờ pool 250 ms trong khi server time 30 ms để chọn hướng điều tra đúng.

**Nhiệm vụ 5 — Kiểm tra sampling:** tăng tải khiến 60% request vượt ngưỡng nhưng chỉ 10% các sự kiện chậm được ghi vì sampling. Xác nhận histogram và tỉ lệ thao tác chậm vẫn tính dựa trên các thao tác phù hợp, không dựa vào số dòng log được giữ lại.

### Tiêu chí hoàn thành

Một giải pháp đạt yêu cầu khi operator phân biệt được **thao tác nào, chậm ở lớp nào, mức độ và xu hướng ra sao** bằng những thuộc tính an toàn; dữ liệu nhạy cảm không xuất hiện ở tất cả điểm quan sát được kiểm tra; và khi cần profiling sâu có quy trình giới hạn phạm vi, quyền và thời gian.

## 11. Câu hỏi tự kiểm tra

1. Vì sao Redis SLOWLOG có thể không có command chậm dù API Java mất 500 ms?
2. Tại sao không thể dùng chỉ một ngưỡng 100 ms cho cả GET key Redis, MongoDB query và Neo4j traversal?
3. Vì sao regex xóa các từ **password** và **token** trong query string vẫn chưa đủ bảo vệ dữ liệu?
4. Tại sao không gắn userId hay orderId làm label trong metric histogram?
5. Có thể dùng trace ID ngẫu nhiên thay cho email để nối log giữa service không? Những attribute tự động nào vẫn cần kiểm tra?
6. Vì sao query profiler và execution plan phải được hạn chế quyền dù log của repository Java đã được làm sạch?
7. Nếu sampling loại bỏ 90% slow log, nhóm vận hành vẫn phải đo p99 bằng dữ liệu nào?

## 12. Tổng kết áp dụng

Slow-query log hữu ích khi trả lời được **thao tác nào, chậm bao lâu, ở thời điểm nào và cần điều tra tầng nào**. Những điều đó thường có thể rút ra từ **operation ID cố định, thời gian, outcome, metric histogram, trace ID an toàn và thống kê database**. Việc log nguyên câu query hoặc tham số chỉ nên xảy ra trong hoạt động chẩn đoán đặc biệt có kiểm soát.

Với MongoDB, Redis, Cassandra và Neo4j, luôn kiểm tra **định nghĩa thời gian đo và thông tin thật sự được công cụ ghi lại**, giữ riêng dữ liệu nhạy cảm khỏi pipeline observability phổ thông. Kiến trúc quan sát tốt vừa giúp tối ưu chỉ mục, kết nối, truy vấn và xử lý lỗi, vừa hạn chế nguy cơ lưu dữ liệu người dùng ngoài ý muốn.
