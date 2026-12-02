# Health check và readiness check phản ánh đúng khả năng phục vụ

## 1. Vấn đề thực tế: ứng dụng còn chạy nhưng không còn phục vụ được

Một API Java có thể vẫn trả HTTP 200 tại `/health` dù mọi request `POST /orders` đều thất bại vì không tìm được primary MongoDB. Ngược lại, một Pod có thể bị Kubernetes liên tục khởi động lại vì Redis Cluster đang mất kết nối trong thời gian ngắn, mặc dù tiến trình Java hoàn toàn khỏe và chỉ cần chờ Redis phục hồi. Cả hai trường hợp đều bắt nguồn từ việc **định nghĩa sai ý nghĩa của health check**.

Trong module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, ứng dụng Java truy cập các dạng NoSQL: MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Các hệ này có cách định tuyến, replication, consistency và xử lý lỗi khác nhau, nên **kết nối TCP thành công không tự động chứng minh API thực hiện được thao tác nghiệp vụ mong đợi**.

Bài học tập trung vào việc thiết kế probe để trả lời ba câu hỏi tách biệt:

1. **Tiến trình Java có còn hoạt động và có cần khởi động lại không?**
2. **Tiến trình đã hoàn tất khởi tạo, có thể nhận lưu lượng mới không?**
3. **Các chức năng quan trọng (đọc, ghi, truy vấn theo khóa, transaction) thực sự còn phục vụ được trong điều kiện lỗi hiện tại không?**

Một thiết kế tốt phải nhận biết được trạng thái suy giảm, giảm dương tính giả/âm tính giả, tránh tạo thêm tải cho NoSQL và cung cấp tín hiệu đủ rõ cho vận hành.

## 2. Tách liveness, readiness, startup và dependency health

| Tín hiệu | Câu hỏi chính | Bên sử dụng | Hành động điển hình |
|---|---|---|---|
| **Liveness** | Tiến trình có bị kẹt ở trạng thái không thể tự hồi phục? | Kubernetes hoặc watchdog | Khởi động lại container khi probe thất bại đủ ngưỡng |
| **Readiness** | Instance này **ngay lúc này** có nên nhận request mới không? | Service/load balancer | Đưa instance vào hoặc loại khỏi danh sách endpoint nhận traffic |
| **Startup** | Ứng dụng đã hoàn tất giai đoạn khởi động chưa? | Kubernetes | Trì hoãn liveness/readiness trong thời gian startup được cho phép |
| **Dependency health** | MongoDB/Redis/Cassandra/Neo4j có đáp ứng tiêu chí kiểm tra nào? | Ứng dụng, dashboard, cảnh báo | Điều tra, định tuyến, đánh giá chức năng |
| **Business capability** | Endpoint đọc/ghi cụ thể có đáp ứng yêu cầu nghiệp vụ và consistency không? | Service, SLO, synthetic monitoring | Kích hoạt degraded mode, tạm ngừng một chức năng hoặc chuyển tuyến |

**Liveness không nên phụ thuộc vào sự sẵn sàng của một dịch vụ ngoài.** Nếu một database chung bị mất kết nối, việc khởi động lại hàng loạt Pod Java thường không sửa được database và còn gây áp lực kết nối khi hệ thống phục hồi.

**Readiness là quyết định nhận traffic ở cấp instance.** Nếu instance chưa có cấu hình bắt buộc, chưa hoàn tất khởi tạo hoặc pool của nó đang hỏng đến mức không thể xử lý request, readiness nên thất bại. Nếu *tất cả* Pod phụ thuộc cùng một database đang lỗi, đặt mọi Pod thành NotReady có thể khiến Service không còn endpoint. Điều này có thể phù hợp khi mọi endpoint đều thực sự không thể phục vụ, nhưng cũng có thể chặn những endpoint vẫn dùng được. Cần định nghĩa trước hợp đồng phục vụ và cách ứng xử với sự cố chung.

**Dependency health không phải lúc nào cũng bằng readiness.** Ví dụ, API `GET /catalog` vẫn phục vụ từ cache nhưng `POST /checkout` cần database ghi. Có thể giữ Pod ready cho traffic đọc, đồng thời trả lỗi có kiểm soát tại endpoint ghi, phát cảnh báo và cung cấp health chi tiết cho vận hành.

### 2.1. Sơ đồ ra quyết định

```mermaid
flowchart TD
    A[Process Java bắt đầu] --> B{Đã khởi tạo đủ?}
    B -- Chưa --> C[Startup chưa đạt / không nhận traffic]
    B -- Rồi --> D{Tiến trình còn tự hồi phục được?}
    D -- Không --> E[Liveness DOWN / có thể restart]
    D -- Có --> F{Có thể đáp ứng hợp đồng traffic được nhận?}
    F -- Không --> G[Readiness DOWN / ngừng nhận traffic mới]
    F -- Có --> H[Readiness UP]
    H --> I{Có chức năng phụ bị suy giảm?}
    I -- Có --> J[Ghi nhận DEGRADED, metric và cảnh báo]
    I -- Không --> K[Vận hành bình thường]
```

Trạng thái `DEGRADED` ở đây là **khái niệm vận hành**. Kubernetes readiness probe thông thường vẫn cần quyết định bằng HTTP success/failure; không tự hiểu một payload JSON có chữ `DEGRADED` là có thể nhận traffic. Nếu thêm trạng thái tùy chỉnh trong Spring Boot Actuator, phải định nghĩa rõ ánh xạ trạng thái sang HTTP code và cách các hệ thống tiêu thụ trạng thái đó.

## 3. Health endpoint phải có hợp đồng rõ ràng

Ví dụ thiết kế các endpoint:

| Endpoint | Dùng cho | Kiểm tra | Không nên làm |
|---|---|---|---|
| `/livez` | Liveness probe | Trạng thái tiến trình và tín hiệu khả năng tự hồi phục | Gọi MongoDB/Redis/Cassandra/Neo4j trên mỗi lần kiểm tra |
| `/readyz` | Readiness probe | Khởi tạo, khả năng nhận request và điều kiện bắt buộc theo hợp đồng | Chạy một nghiệp vụ ghi nặng theo mỗi lần probe |
| `/actuator/health` | Tổng quan tại ứng dụng | Health groups và contributors theo cấu hình | Dùng nguyên trạng thái tổng hợp làm liveness |
| `/internal/diagnostics` | Vận hành nội bộ có xác thực | Kết quả health theo dependency, năng lực đọc/ghi, topology, độ trễ | Công khai connection string, key, credential hoặc stack trace |

Một điểm cần tránh: endpoint `/readyz` trả HTTP 200 với JSON `{"status":"DOWN"}`. Kubernetes HTTP probe coi mã trạng thái **200–399** là thành công; nếu muốn báo NotReady, endpoint phải trả mã ngoài khoảng thành công, thường là **503**. Ngược lại, endpoint chậm hoặc treo vượt `timeoutSeconds` sẽ bị tính thất bại dù logic bên trong có thể đang trả `UP`.

Đặt endpoint probe trên cổng phục vụ ứng dụng khi muốn kiểm tra cả đường HTTP chính. Nếu probe chỉ chạy trên management port tách riêng, cổng quản trị có thể vẫn trả lời trong khi cổng API đã quá tải hoặc bị cấu hình sai. Có thể dùng management port riêng cho chẩn đoán, nhưng cần kiểm chứng ràng buộc đó trong thiết kế readiness.

## 4. Xác định chính xác “khả năng phục vụ”

Trước khi viết code, liệt kê những khả năng bắt buộc của service và nguồn phụ thuộc của từng khả năng.

Giả sử ứng dụng Java có các endpoint:

| API | Dependency | Tính chất cần bảo đảm | Khi một phần hệ thống lỗi |
|---|---|---|---|
| `GET /products` | MongoDB hoặc Redis cache | Đọc danh sách còn đủ mới theo yêu cầu | Có thể dùng cache với thời hạn rõ ràng |
| `GET /orders/{id}` | Cassandra | Đọc theo partition, consistency đã chọn | Có thể thành công nếu đủ replica cho CL |
| `POST /orders` | MongoDB primary hoặc Cassandra | Ghi đúng một đơn hàng, xác nhận theo write policy | Không cam kết thành công khi không thể xác nhận ghi |
| `GET /recommendations` | Neo4j | Traversal đủ quyền và đủ tài nguyên | Có thể trả tập gợi ý rút gọn nếu hợp đồng cho phép |
| `GET /version` | Nội bộ tiến trình | Trả metadata build | Vẫn trả lời dù database đang lỗi |

Những câu hỏi cần trả lời:

1. Thành công của thao tác là **có kết nối**, **truy vấn chạy được**, hay **dữ liệu đáp ứng yêu cầu độ mới/nhất quán**?
2. Có loại traffic nào vẫn phục vụ được khi một dependency down, khi database chỉ còn đọc, hoặc khi replica tạm thời lỗi?
3. Đặt toàn bộ Pod NotReady có giúp điều phối lưu lượng sang Pod khỏe khác không, hay tất cả Pod đều phụ thuộc cùng một thành phần đang lỗi?
4. Recovery được tự động thử lại bằng driver khi hạ tầng hồi phục, hay cần restart tiến trình vì trạng thái lỗi không thể tự sửa?

Một mô hình đơn giản cho chức năng bắt buộc:

```text
readiness(instance) =
    startupComplete
    AND canAcceptTraffic
    AND requiredLocalResourcesUsable
    AND any dependency requirement that truly blocks this instance's traffic contract
```

Đây là biểu thức thiết kế, không phải công thức bắt buộc áp dụng đồng nhất cho mọi service. Với hệ thống có nhiều chức năng độc lập, một readiness nhị phân không diễn đạt được mọi năng lực. Có thể dùng định tuyến tách service, phân loại lưu lượng hoặc kiểm tra năng lực ở tầng ứng dụng thay vì cố gộp vào một Boolean.

## 5. Những cấp kiểm tra dependency: từ rẻ đến sâu

Mức kiểm tra càng sâu càng phản ánh tốt nghiệp vụ nhưng thường càng tốn tài nguyên và dễ gây tác dụng phụ.

| Cấp | Kiểm tra | Chứng minh điều gì | Chưa chứng minh được điều gì |
|---|---|---|---|
| L0 | Tiến trình và HTTP listener trả lời | Process/endpoint probe có thể phản hồi | Database có thể truy cập |
| L1 | Mở kết nối hoặc `PING`/`verifyConnectivity` | Kết nối/đường đi tới ít nhất một node phù hợp | Quyền đọc/ghi và truy vấn nghiệp vụ |
| L2 | Truy vấn đọc nhỏ theo khóa/index đại diện | Đường đọc và quyền truy vấn đang hoạt động | Ghi, mọi shard/slot/partition đều khỏe |
| L3 | Transaction ghi idempotent có cleanup | Ghi, commit và xác nhận hoạt động trên phạm vi thử | Không đại diện mọi partition hoặc điều kiện consistency |
| L4 | Synthetic transaction đầu-cuối qua API | Tích hợp Java, routing, database, serialization | Không bảo đảm tất cả request người dùng thành công |

**Không dùng L3/L4 trong mỗi lần Kubernetes liveness hoặc readiness probe.** Những kiểm tra này nên chạy theo chu kỳ phù hợp, trong tiến trình quan sát riêng hoặc synthetic monitoring, có giới hạn thời gian và dữ liệu thử chuyên biệt. Có thể phản ánh một phần kết quả đã lấy mẫu vào readiness nếu hợp đồng vận hành yêu cầu.

### 5.1. Tránh dương tính giả

Một probe `PING` MongoDB trả thành công, nhưng write concern yêu cầu đa số replica không đạt: ứng dụng ghi vẫn thất bại. Redis trả `PONG` từ một node, nhưng một số hash slot bị mất phục vụ. Cassandra trả `SELECT * FROM system.local`, nhưng truy vấn theo partition cần `LOCAL_QUORUM` không thành công. Neo4j trả `RETURN 1`, nhưng writer không sẵn sàng cho transaction ghi.

**Probe cần kiểm tra đúng đường thực thi quan trọng**, hoặc ghi rõ nó chỉ xác nhận connectivity.

### 5.2. Tránh âm tính giả

Một probe truy vấn bản ghi canary có thể báo lỗi vì dữ liệu canary bị xóa, dù database hoàn toàn khỏe. Một lần đọc bị timeout ngẫu nhiên cũng có thể làm readiness liên tục dao động.

Giảm sai lệch bằng cách:

- Dùng dữ liệu kiểm tra có vòng đời được quản lý, khóa ổn định, ít bị ghi đè; tách quyền và namespace.
- Hạn chế query theo khóa rõ ràng, tránh scan hoặc full traversal.
- Áp dụng timeout hợp lý, đủ ngắn để không chiếm thread probe lâu.
- Cân nhắc nhiều lần lấy mẫu, ngưỡng lỗi liên tiếp và cửa sổ phục hồi.
- Lưu kết quả gồm timestamp, độ trễ, loại lỗi để phân biệt kiểm tra thất bại với hệ thống thực sự mất khả năng phục vụ.

## 6. Thiết kế riêng cho từng hệ NoSQL

### 6.1. MongoDB: ping không đồng nghĩa khả năng ghi

MongoDB có thể dùng replica set hoặc sharded cluster. Với replica set, nhiều thao tác ghi phụ thuộc primary và write concern; đọc có thể chọn primary/secondary theo read preference và read concern. Trong sharded cluster, tình trạng một shard có thể không đại diện cho toàn bộ dữ liệu.

| Probe | Đo được | Giới hạn |
|---|---|---|
| `runCommand({ ping: 1 })` | Có thể liên lạc server theo routing/cấu hình đang dùng | Chưa kiểm tra query theo collection, quyền ghi hoặc write concern |
| `find({_id: canaryId})` có giới hạn thời gian | Truy cập collection theo mẫu đọc | Chưa chứng minh mọi shard/đường ghi hoạt động |
| Ghi vào collection chuyên dụng, xác nhận phù hợp | Đường ghi của canary | Có side effect; phải có TTL/cleanup và tần suất thấp |
| Đọc + ghi với read/write concern tương ứng nghiệp vụ | Một phần khả năng đạt hợp đồng nhất quán | Không đại diện tất cả shard, key, transaction |

Ví dụ với MongoDB Java Sync Driver:

```java
import com.mongodb.client.MongoClient;
import org.bson.Document;
import com.mongodb.MongoException;

// Chỉ kiểm tra connectivity; dùng định kỳ, không thay cho kiểm chứng write path.
boolean reachable;
try {
    mongoClient.getDatabase("orders")
        .runCommand(new Document("ping", 1));
    reachable = true;
} catch (MongoException ex) {
    reachable = false;
}
```

Trong thực tế không nên dựa vào biểu thức số ở ví dụ làm hợp đồng readiness duy nhất: cần xử lý exception và timeout ở driver, thời gian chọn server, pool và yêu cầu đọc/ghi của endpoint. Nếu service bắt buộc ghi, probe sâu theo chính sách viết dữ liệu (ví dụ write concern `majority`) giúp phát hiện lỗi mà ping bỏ qua.

**Kịch bản:** primary vừa failover, ping từ secondary thành công, nhưng một số thao tác ghi chưa có đích hợp lệ. Liveness vẫn phải UP; readiness chỉ chuyển DOWN nếu service thật sự không còn đáp ứng bất kỳ request cần thiết nào và việc bỏ Pod khỏi traffic giúp ích. Metric `write_capability=0`, mã lỗi và thời gian chuyển primary vẫn phải được ghi nhận để vận hành quyết định đúng.

### 6.2. Redis: node khỏe nhưng hash slot có thể không phục vụ

Tùy Redis standalone, Sentinel hay Cluster, `PING` kiểm tra kết nối tới một server; nó không chứng minh mọi key hoặc mọi replica đều hoạt động.

- Với Redis Cluster, key được ánh xạ tới hash slot; chỉ một phần slot có thể bị ảnh hưởng khi node mất kết nối hoặc failover.
- Một client đã kết nối thành công vẫn có thể chưa cập nhật routing topology, gặp `MOVED`/`ASK` hoặc retry.
- Một replica có thể trả dữ liệu đọc cũ theo cấu hình; cần đánh giá độ mới nếu nghiệp vụ yêu cầu.
- `GET` đơn giản không kiểm tra các thao tác `SET`, `INCR`, stream hoặc script Lua mà ứng dụng đang dùng.

Ví dụ Java với Lettuce (đã tạo sẵn `StatefulRedisConnection<String, String> connection`):

```java
String pong = connection.sync().ping();
boolean reachable = "PONG".equals(pong);

// Thử đường đọc nhỏ theo key đại diện (ngoài vòng liveness).
String value = connection.sync().get("health:known-key");
```

Nếu `health:known-key` không tồn tại, `GET` trả null vẫn là một lệnh thành công; kiểm tra correctness phải có kỳ vọng dữ liệu canary rõ ràng. Với cluster, phải thử các slot đại diện và theo dõi lỗi routing, không suy diễn từ một key. Không chạy `KEYS *` hoặc quét toàn bộ dữ liệu trong readiness.

### 6.3. Cassandra: consistency level quan trọng hơn kết nối socket

Trong Cassandra, client/driver có thể kết nối được một coordinator nhưng các replica cần thiết cho partition đang đọc hoặc ghi không đủ để đáp ứng consistency level (CL).

| Kiểm tra | Ý nghĩa |
|---|---|
| `session.isClosed() == false` | Session chưa bị đóng trong Java; không khẳng định database phục vụ tốt |
| Truy vấn `system.local` | Một số đường CQL hoạt động | Không đại diện consistency của bảng nghiệp vụ |
| SELECT theo partition key với CL thật | Đọc theo một partition ở mức CL đã chọn |
| Conditional write/LWT theo quy tắc nghiệp vụ | Kiểm tra một đường CAS/transaction cụ thể | Không nên thực hiện thường xuyên trong probe |

Ví dụ DataStax Java Driver 4, biến `session` và `customerId` đã có:

```java
import com.datastax.oss.driver.api.core.ConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement probe = SimpleStatement.builder(
        "SELECT order_id FROM orders_by_customer " +
        "WHERE customer_id = ? LIMIT 1")
    .addPositionalValue(customerId)
    .setConsistencyLevel(ConsistencyLevel.LOCAL_QUORUM)
    .setTimeout(java.time.Duration.ofMillis(400))
    .build();

var result = session.execute(probe);
var row = result.one();
boolean canReadKnownCanary = row != null;
```

Trong ví dụ, `customerId` cần tham chiếu một partition canary có dữ liệu được quản lý. Nếu truy vấn ném exception, đường CQL đã thất bại; nếu trả về null, phải phân biệt dữ liệu canary thực sự bị thiếu với lỗi cấu hình phép thử. Không dùng `wasApplied()` để đánh giá SELECT; phương thức này dành cho kiểm tra trạng thái áp dụng của câu lệnh điều kiện như LWT.

Cần đo cả timeout/unavailable và mức replication thực tế. Với replication factor 3 ở local data center và CL `LOCAL_QUORUM`, thường cần phản hồi từ hai replica phù hợp. Một node coordinator sống không bảo đảm đủ quorum.

### 6.4. Neo4j: routing và writer availability

Neo4j cluster có thể có đường đọc và đường ghi khác nhau. Kiểm tra connectivity ở driver chưa chứng minh một transaction nghiệp vụ có thể commit.

Ví dụ Neo4j Java Driver với một session đọc:

```java
import org.neo4j.driver.AccessMode;
import org.neo4j.driver.SessionConfig;

try (var session = driver.session(
        SessionConfig.builder()
            .withDefaultAccessMode(AccessMode.READ)
            .build())) {
    boolean readRouteWorks = session.run("RETURN 1 AS ok")
        .single()
        .get("ok")
        .asInt() == 1;
}
```

Truy vấn này chỉ chứng minh một đường query đơn giản hoạt động; không kiểm tra traversal, role của người dùng, index hoặc write transaction. Nếu nghiệp vụ phải ghi, có thể chạy giao dịch canary được thiết kế idempotent theo lịch kiểm tra sâu, đồng thời đo thời gian routing cập nhật khi writer thay đổi. Với managed transaction có khả năng retry, mọi side effect ngoài database trong callback cần được xử lý chống lặp.

### 6.5. Bảng tổng hợp

| NoSQL | “Có kết nối” chưa đủ vì | Tín hiệu capability cần xem thêm |
|---|---|---|
| MongoDB | Chưa chắc primary/write concern hoặc shard liên quan phục vụ | Lỗi server selection, khả năng đọc/ghi, thời gian failover |
| Redis | Một node có thể khỏe trong khi slot khác lỗi | Đường đọc/ghi theo slot, routing, failover, độ mới |
| Cassandra | Coordinator khỏe nhưng thiếu replica đạt CL | Query theo partition và CL, unavailable/timeout |
| Neo4j | Reader kết nối được nhưng writer/transaction có thể lỗi | Routing read/write, commit, transient transaction errors |

## 7. Triển khai trong Java với Spring Boot Actuator

Spring Boot Actuator cung cấp health endpoint và khả năng tách **liveness/readiness health groups**. Với Kubernetes, có thể bật đường probe tương ứng. Tên property và tính năng cần kiểm tra theo phiên bản Spring Boot đang sử dụng.

Ví dụ `application.yml`:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState,orderStore
  endpoints:
    web:
      exposure:
        include: health,info
```

Trong ví dụ, `orderStore` là một `HealthIndicator` tùy chỉnh cho khả năng đọc tối thiểu theo hợp đồng dịch vụ. Nếu service có nhiều API có thể vận hành độc lập, không nên thêm một dependency chung vào readiness mà chưa phân tích tác động điều phối traffic.

### 7.1. HealthIndicator có cache, giới hạn thời gian và thông tin tối thiểu

Mỗi Kubernetes probe có thể được gọi nhiều lần từ nhiều Pod. Gọi query thật theo mỗi HTTP health request sẽ làm database nhận thêm tải, nhất là trong sự cố. Có thể tách **thu thập sức khỏe** theo lịch với **phản hồi health** nhanh từ kết quả được lưu ngắn hạn.

Ví dụ Java Spring Boot 3 với MongoDB sync driver:

```java
import com.mongodb.MongoException;
import com.mongodb.client.MongoClient;
import org.bson.Document;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;
import org.springframework.scheduling.annotation.Scheduled;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

@Component("orderStore")
public final class OrderStoreHealthIndicator implements HealthIndicator {
    private final MongoClient mongoClient;
    private final AtomicReference<Snapshot> latest =
        new AtomicReference<>(new Snapshot(false, 0L));

    public OrderStoreHealthIndicator(MongoClient mongoClient) {
        this.mongoClient = mongoClient;
    }

    // Cần @EnableScheduling trong cấu hình ứng dụng.
    @Scheduled(fixedDelay = 10000)
    public void sample() {
        boolean ok;
        try {
            mongoClient.getDatabase("orders")
                .runCommand(new Document("ping", 1));
            ok = true;
        } catch (MongoException ex) {
            ok = false;
            // Ghi metric có nhãn loại lỗi, không lộ credential.
        }
        latest.set(new Snapshot(ok, System.nanoTime()));
    }

    @Override
    public Health health() {
        Snapshot s = latest.get();
        boolean fresh = s.sampledAtNanos() != 0L
            && System.nanoTime() - s.sampledAtNanos()
                < TimeUnit.SECONDS.toNanos(25);

        return fresh && s.ok()
            ? Health.up().build()
            : Health.down().build();
    }

    private record Snapshot(boolean ok, long sampledAtNanos) {}
}
```

**Giới hạn quan trọng của ví dụ:** `ping` chỉ phản ánh connectivity, nên `orderStore` ở trên chỉ phù hợp làm readiness khi hợp đồng đã xác nhận mức này đủ để quyết định nhận traffic. Với endpoint bắt buộc đọc/ghi thực tế, thay logic `sample()` bằng phép thử khả năng tương ứng hoặc kết hợp tín hiệu trong ứng dụng. Việc thay đổi không được làm query lớn và không được tạo tác dụng phụ ngoài ý muốn.

Với driver đồng bộ, cần cấu hình **server selection/connect/read timeout** hữu hạn tương ứng ngân sách health, đồng thời thực thi lấy mẫu trên executor có giới hạn. Nếu lệnh I/O treo lâu, `@Scheduled(fixedDelay = 10000)` có thể bị chặn và mẫu bị cũ; việc health trả DOWN sau 25 giây là cơ chế fail-safe, nhưng cần quan sát tình trạng sampling bị kẹt. Không dùng riêng một callback đồng bộ vô hạn cho nhiều dependency.

### 7.2. Khi nào để readiness phụ thuộc database?

Có hai chiến lược phổ biến, cần chọn theo đặc tính ứng dụng:

**Chiến lược A – Readiness chứa dependency bắt buộc.** Hữu ích khi một instance không thể xử lý bất kỳ request hữu ích nào nếu mất database, và có khả năng các instance khác/đường truy cập khác vẫn hoạt động. Khi dependency lỗi chung, toàn bộ instance có thể NotReady; đó là giới hạn cần được vận hành hiểu và theo dõi.

**Chiến lược B – Readiness chỉ phản ánh khả năng nhận traffic của instance, còn dependency có health riêng.** Hữu ích khi shared database outage ảnh hưởng mọi Pod tương đương, hoặc service vẫn có API cache/read-only hữu ích. Ứng dụng cần tự trả lỗi đúng loại cho endpoint không còn khả năng phục vụ và có circuit breaker/load shedding phù hợp. Nếu giữ Pod ready nhưng tất cả request thật đều thất bại mà không có kiểm soát, chiến lược này không đáp ứng mục tiêu khả năng phục vụ.

Không thể chọn bằng một quy tắc duy nhất như “luôn ping DB trong readiness” hoặc “tuyệt đối không kiểm tra DB”. Phải căn cứ vào traffic contract, topology, cơ chế routing và mục tiêu chịu lỗi.

## 8. Cấu hình Kubernetes để probe có ý nghĩa

Ví dụ Deployment fragment, trong đó Actuator được cấu hình để tạo `/livez` và `/readyz` trên **cổng HTTP chính** của ứng dụng:

```yaml
containers:
  - name: orders-api
    image: example/orders-api:1.0.0
    ports:
      - name: http
        containerPort: 8080
    startupProbe:
      httpGet:
        path: /livez
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 24
    livenessProbe:
      httpGet:
        path: /livez
        port: http
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 6
    readinessProbe:
      httpGet:
        path: /readyz
        port: http
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
      successThreshold: 2
```

Giải thích:

- **Startup probe** cho ứng dụng có tối đa khoảng 2 phút để hoàn tất startup (24 × 5 giây) trước khi bị coi thất bại; trong thời gian nó chưa thành công, kubelet không thực thi liveness/readiness.
- **Liveness** được cấu hình thận trọng để tránh restart vì một đợt nghẽn ngắn; timeout khi gọi HTTP vẫn được tính là lỗi probe.
- **Readiness** có thể rút Pod khỏi endpoint nhận traffic sau những lần probe thất bại theo ngưỡng; `successThreshold: 2` yêu cầu đủ lần thành công để quay lại Ready sau khi NotReady. Thời điểm chuyển trạng thái thực tế còn phụ thuộc lịch probe và cơ chế cập nhật endpoint.
- **Số ngưỡng là ví dụ**, cần điều chỉnh theo thời gian boot, độ trễ p99, kế hoạch rolling deployment và thời gian phục hồi thực tế. Không tự động lấy số này làm chuẩn cho mọi ứng dụng.

Kubernetes có thể loại một Pod NotReady khỏi tập endpoint thông thường, nhưng việc cập nhật đến từng load balancer không tức thời; request đang xử lý có thể tiếp tục hoặc thất bại theo cơ chế shutdown. Readiness không thay thế **graceful shutdown, drain connection và retry an toàn**.

Nếu Actuator chỉ mở trên management port, hãy kiểm tra rằng probe được phục vụ trên cổng ứng dụng hoặc thêm một cách kiểm tra tuyến phục vụ thực tế; nếu không, probe xanh có thể che giấu lỗi HTTP listener mà người dùng truy cập.

## 9. Kiểm soát tải do health check tạo ra

Giả sử có 200 Pod, kubelet gọi readiness mỗi 10 giây và mỗi probe thực hiện 1 truy vấn database:

```text
Tải bổ sung trung bình = 200 / 10 = 20 truy vấn/giây
```

Con số 20 query/s có thể nhỏ với một hệ khỏe, nhưng khi failover hoặc toàn cluster chậm, chúng cùng tranh pool và thời gian xử lý với traffic thật. Nếu mỗi Pod có 4 endpoint probe gọi truy vấn độc lập, tải còn cao hơn.

Những biện pháp thực tế:

1. **Health nhẹ cho kubelet**: đọc trạng thái cục bộ hoặc snapshot ngắn hạn thay vì yêu cầu một round trip tới DB cho mỗi HTTP request.
2. **Bộ lấy mẫu có giới hạn**: timeout, executor/bulkhead riêng, giới hạn số tác vụ song song, không để sampling chiếm pool chính.
3. **Jitter**: phân tán thời điểm kiểm tra giữa các Pod; tránh đồng loạt tạo lệnh đúng mỗi mốc 10 giây.
4. **Hysteresis**: chỉ đổi trạng thái sau đủ số lần lỗi/thành công liên tiếp, giảm dao động readiness.
5. **Giới hạn dữ liệu**: không scan, không gọi graph traversal lớn, không tạo hàng nghìn bản ghi canary.
6. **Không tự retry nhiều tầng trong probe**: nếu service và driver đều retry, một lần readiness check có thể kéo dài hơn ngân sách.
7. **Tách deep check**: chạy thưa hơn, có giám sát và chỉ dùng kết quả vào readiness nếu tương xứng với yêu cầu nghiệp vụ.

### 9.1. Xử lý mẫu quá hạn và lỗi chập chờn

Một snapshot có giá trị `UP` nhưng đã quá hạn không đại diện trạng thái hiện tại. Có thể đặt thời gian sống (TTL) mẫu và trạng thái mặc định khi không thu thập được:

- Với chức năng bắt buộc để nhận traffic, stale sample có thể khiến readiness chuyển DOWN để tránh gửi request đến instance không rõ tình trạng.
- Với dependency dùng chung nhưng service còn có chức năng fallback, stale sample có thể được ghi là `UNKNOWN` trong diagnostics và không lập tức ảnh hưởng readiness.
- Với LIVENESS, không biến stale dependency sample thành DOWN.

Hysteresis ở tầng ứng dụng cộng với `failureThreshold/successThreshold` của kubelet tạo **hai tầng trễ**; cần đo tổng thời gian phát hiện và khôi phục để tránh phản ứng quá chậm.

## 10. Đo chất lượng health check như một chức năng

Không chỉ đo database. Bản thân probe cũng cần các chỉ số:

| Metric | Ý nghĩa |
|---|---|
| `probe_requests_total{type,outcome}` | Số lần health endpoint được gọi và kết quả |
| `probe_http_duration_seconds` | Thời gian endpoint trả HTTP |
| `dependency_probe_duration_seconds` | Thời gian kiểm tra sâu từng dependency |
| `dependency_probe_error_total{type}` | Lỗi kết nối, auth, timeout, routing, quorum… |
| `readiness_transition_total{from,to}` | Số lần chuyển Ready/NotReady |
| `readiness_state` | 1 nếu Ready, 0 nếu NotReady theo hợp đồng |
| `probe_snapshot_age_seconds` | Mẫu health đã cũ bao lâu |
| `capability_state{operation}` | Khả năng đọc/ghi/gợi ý theo từng nhóm chức năng |
| `api_success_ratio` và `api_latency_p95` | Kiểm chứng readiness có tương quan với khả năng phục vụ thật không |

Chỉ dùng các nhãn có số giá trị hữu hạn như `operation=read|write`, `db=mongo|redis|cassandra|neo4j`, `error=timeout|unavailable|auth`. Không đưa raw key, user ID, connection string hay exception message có secret vào nhãn metric.

Một quality measure rất quan trọng:

```text
False Ready:
  Readiness = UP nhưng các thao tác bắt buộc liên tục thất bại/vượt SLO.

False NotReady:
  Readiness = DOWN trong khi instance vẫn phục vụ được traffic theo hợp đồng.
```

Trong báo cáo sự cố, ghi nhận cả hai. Hệ thống sẽ không đáng tin nếu probe “ổn định” nhưng xanh sai, hoặc nếu probe quá nhạy gây NotReady hàng loạt.

### 10.1. Đo thời gian phản ứng

Tách các mốc:

```text
T0: dependency phát sinh lỗi
T1: bộ lấy mẫu phát hiện lỗi
T2: readiness trả DOWN
T3: Pod bị loại khỏi endpoint sẵn sàng nhận traffic
T4: dependency hồi phục
T5: readiness trả UP
T6: Pod nhận lại traffic
```

Đo `T3 - T0` là thời gian loại bỏ instance kém khả năng phục vụ, và `T6 - T4` là thời gian quay lại xử lý traffic. Không suy trực tiếp từ `periodSeconds × failureThreshold` vì còn timeout, sampling, cache, jitter, endpoint propagation và success threshold.

## 11. Các tình huống lỗi phải kiểm thử

| Kịch bản | Liveness mong đợi | Readiness mong đợi | Bằng chứng cần kiểm tra |
|---|---|---|---|
| Java chưa khởi tạo xong | Chưa bắt đầu đánh giá nếu startup probe còn bảo vệ | DOWN/chưa sẵn sàng | Không có traffic trước khi config/pool chuẩn bị xong |
| Dependency bên ngoài down ngắn | UP | Phụ thuộc hợp đồng traffic | Không restart toàn bộ Pod chỉ vì DB down |
| MongoDB primary failover | UP | Theo khả năng ghi bắt buộc; đọc có thể vẫn còn | Ping có thể xanh dù write lỗi |
| Redis mất một hash slot | UP | Theo nhóm key/traffic; không suy từ một PING | Lỗi theo slot và nhóm key |
| Cassandra thiếu quorum | UP | DOWN nếu CL đó bắt buộc cho mọi traffic | CQL theo CL thật bị unavailable |
| Neo4j writer đổi node | UP | Theo khả năng ghi và routing | Managed transaction/retry, độ trễ leader switch |
| DB auth hết hạn hoặc permission sai | UP | Có thể DOWN nếu mọi thao tác quan trọng bị chặn | Query thật thất bại dù connect thành công |
| DB pool cạn do overload | Có thể UP nếu process vẫn tự phục hồi | Có thể DOWN khi không thể nhận việc mới | Pool wait, queue depth, latency tail |
| Chỉ management port khỏe, API port hỏng | Không được kết luận khỏe từ cổng khác | Phải phản ánh đường request thật | Probe theo listener thực tế |
| Deep check gây write side effect | UP | Không nên phụ thuộc phép ghi dày đặc | Không có record rác hoặc side effect lặp |
| Pod nhận SIGTERM, đang drain | Tiến trình còn sống trong giai đoạn ngắn | DOWN để ngừng nhận request mới | Request đang chạy hoàn tất trong grace period |

Mỗi kịch bản cần chạy với tải đại diện. Nếu thí nghiệm chỉ cho `/readyz` xanh khi không có request thật, kết luận về khả năng phục vụ chưa đủ.

## 12. Bài thực hành: readiness cho dịch vụ đơn hàng Java

**Bối cảnh:** Dịch vụ `orders-api` có 3 instance trong Kubernetes. MongoDB lưu đơn hàng, Redis làm cache sản phẩm. Các API:

- `GET /products` cho phép fallback khi Redis không sẵn sàng, nhưng cần MongoDB đọc đúng.
- `POST /orders` yêu cầu ghi MongoDB với chính sách xác nhận đã thống nhất.
- `GET /health-summary` chỉ phục vụ thông tin theo dõi vận hành.

### 12.1. Yêu cầu triển khai

1. Định nghĩa hợp đồng phục vụ: khi nào `orders-api` vẫn được nhận traffic, khi nào một API phải trả 503 có kiểm soát và khi nào toàn instance phải NotReady.
2. Tạo `/livez` chỉ phản ánh tiến trình; `/readyz` phản ánh khởi tạo cùng các điều kiện bắt buộc.
3. Tạo component diagnostics riêng cho MongoDB read capability, MongoDB write capability và Redis cache capability.
4. Với probe sâu, dùng timeout hữu hạn, giới hạn tần suất và dữ liệu canary riêng; không tạo transaction sản phẩm thực.
5. Cấu hình startup, liveness, readiness trong Kubernetes; đo HTTP status và thời gian chuyển endpoint.
6. Tạo tải đọc/ghi có kiểm soát, lần lượt gây lỗi Redis, lỗi Mongo primary, network delay và credential error.
7. Ghi lại số request thành công, lỗi, thời gian phục hồi, số lần restart Pod và kết quả health trong từng pha.

### 12.2. Bảng kỳ vọng mẫu

| Tình huống | `GET /products` | `POST /orders` | Quyết định readiness |
|---|---|---|---|
| Hệ bình thường | Thành công | Thành công | UP |
| Redis lỗi, Mongo còn đủ năng lực | Thành công qua Mongo (có thể chậm hơn) | Thành công | UP, cache capability DOWN |
| Mongo mất khả năng đọc/ghi, Redis còn cache | Có thể còn dữ liệu cache theo hợp đồng | Không thể xác nhận ghi | Tùy mức traffic được phép; báo degraded và lỗi write |
| Chỉ một instance không tạo được Mongo connection | Instance đó không phục vụ tốt | Instance đó thất bại | DOWN cho instance đó nếu Mongo là bắt buộc |
| Tất cả Pod cùng mất Mongo | Tùy fallback | Thất bại | Cần quyết định theo hợp đồng và tác động mọi Pod cùng NotReady |

### 12.3. Tiêu chí hoàn thành

- `/livez` **không** phụ thuộc trực tiếp vào trạng thái Redis/Mongo và không làm Pod restart chỉ vì sự cố ngoài.
- `/readyz` trả đúng HTTP status theo khả năng nhận traffic đã định nghĩa; không trả 200 khi bản thân instance không thể thực hiện hợp đồng bắt buộc.
- Một node Mongo/Redis lỗi không mặc định kéo theo toàn bộ service NotReady nếu hệ thống vẫn phục vụ được các request đã được xác định.
- Kết quả probe nhanh, bounded và không tạo tải lớn khi số Pod tăng.
- Có biểu đồ/readback chứng minh health state, khả năng đọc/ghi và kết quả request thật tương quan trong các kịch bản lỗi.

## 13. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Gộp DB ping vào liveness | Database down gây restart loop của ứng dụng | Chỉ dùng trạng thái tiến trình/tự hồi phục trong liveness |
| Dùng health tổng hợp làm readiness mà không định nghĩa hợp đồng | Cache lỗi khiến toàn Pod bị gỡ khỏi traffic dù vẫn đọc/ghi được | Tách health group và capability |
| Chỉ kiểm tra TCP hoặc `PING` | Xanh giả khi thiếu quyền, quorum, writer hoặc shard | Test truy vấn/capability theo đường nghiệp vụ |
| Probe sâu trên mỗi HTTP request | Tạo query storm và tăng latency khi DB đang lỗi | Cache kết quả, giới hạn tần suất và concurrency |
| Không đặt timeout cho probe | Endpoint health treo, chặn thread/pool | Bounded deadline và stale sample policy |
| Trả 200 kèm JSON DOWN | Kubelet coi probe thành công | Trả HTTP code đúng theo health contract |
| Chỉ probe management port | Bỏ sót lỗi HTTP listener của API | Kiểm tra cổng ứng dụng |
| Không có hysteresis | Pod chuyển Ready/NotReady liên tục | Điều chỉnh threshold theo dữ liệu thực tế |
| Đặt tất cả Pod NotReady khi dependency chung lỗi | Hết endpoint, có thể chặn cả traffic hữu ích | Thiết kế theo service capability và fallback |
| Xem “node healthy” là dữ liệu nhất quán | Khác biệt read/write concern, CL, routing | Kiểm chứng chức năng và SLO theo đúng policy |

## 14. Ghi nhớ khi vận hành

Một health check đáng tin là **tín hiệu hành động**, không đơn thuần là một endpoint trả chữ `UP`. Hãy xác định rõ điều gì khiến tiến trình cần restart, điều gì khiến instance không nên nhận traffic mới, và điều gì chỉ làm một chức năng suy giảm.

Với ứng dụng Java truy cập MongoDB, Redis, Cassandra và Neo4j, cần kiểm tra năng lực **đọc/ghi theo topology, consistency và quyền truy cập thực tế**, đồng thời giữ các probe thường xuyên nhẹ, có timeout và dễ quan sát. Đối chiếu readiness với tỷ lệ request thành công và latency trong các kịch bản lỗi mới chứng minh được probe đang phản ánh đúng khả năng phục vụ.
