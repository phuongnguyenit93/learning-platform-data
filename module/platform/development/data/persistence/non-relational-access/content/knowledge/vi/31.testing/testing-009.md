# Kiểm thử TTL, hết hạn và nhất quán cuối cùng với thời gian chờ có giới hạn

> **Phạm vi:** Kiểm thử một hệ thống Java truy cập NoSQL khi bản ghi có thời hạn tồn tại (**TTL – Time To Live**) hoặc kết quả đọc được đồng bộ bất đồng bộ theo mô hình **eventual consistency**. Trọng tâm là viết kiểm thử đúng ngữ nghĩa từng kho dữ liệu, có thời hạn chờ cụ thể, báo lỗi rõ ràng và chạy ổn định trong CI.

## 1. Vì sao cần kiểm thử thời gian và tính nhất quán riêng?

Với truy vấn đồng bộ trên một nguồn dữ liệu đã cập nhật, kiểm thử thông thường có thể ghi dữ liệu rồi đọc ngay để so kết quả. Nhưng trong kiến trúc NoSQL, hai điều thường làm cách kiểm thử ấy sai:

- **TTL:** dữ liệu có một mốc hết hiệu lực, nhưng thời điểm bắt đầu bị từ chối đọc và thời điểm hệ thống dọn vật lý có thể khác nhau.
- **Nhất quán cuối cùng:** một ghi đã được xác nhận ở nguồn chính có thể chưa xuất hiện ngay ở cache, replica, search index hoặc read model. Đọc quá sớm dễ cho kết quả cũ; chờ vô hạn khiến bài kiểm thử treo.

Trong phạm vi **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java cần kiểm thử đúng hành vi của Redis (key-value), MongoDB (document), Cassandra (wide-column) và Neo4j (graph), đồng thời cân nhắc driver, lệnh ghi/đọc, consistency, chỉ mục, phân vùng, retry và lỗi vận hành.

**Mục tiêu:** thay các giả định “đợi vài giây chắc là xong” bằng hợp đồng rõ ràng: *trạng thái nào phải quan sát được, bắt đầu đo từ lúc nào, cho phép chậm bao lâu, kiểm tra lại theo nhịp nào, và phải thất bại thế nào nếu quá hạn*.

### Tình huống xuyên suốt

Một dịch vụ Java nhận lệnh tạo phiên đăng nhập và đơn hàng:

1. Lưu phiên đăng nhập vào Redis với TTL 3 giây. Hết hạn, API không được chấp nhận phiên cũ.
2. Lưu thông tin phiên có `expiresAt` vào MongoDB; một TTL index dọn tài liệu đã quá hạn ở nền.
3. Lưu một bản ghi tạm trong Cassandra với TTL; sau khi hết hạn, đọc theo khóa không còn thấy giá trị.
4. Ghi đơn hàng vào nguồn chính, rồi phát sự kiện để cập nhật read model (chẳng hạn MongoDB hoặc một mô hình tra cứu trong Neo4j). Read model có thể chậm hơn nguồn ghi nhưng phải hội tụ trong khoảng thời gian dịch vụ đã cam kết.

Bốn trường hợp cần các phép thử khác nhau. Đặc biệt, test Redis “đọc key không còn tồn tại” không tương đương với test MongoDB “tài liệu đã bị TTL monitor xóa vật lý”, và cả hai khác test “replica đã nhận được lần ghi mới nhất”.

## 2. Phân biệt những khái niệm dễ nhầm

| Khái niệm | Nghĩa trong kiểm thử | Chứng cứ phù hợp |
|---|---|---|
| **TTL được thiết lập** | Một bản ghi/key có thời hạn sống đúng cấu hình | TTL/remaining TTL hoặc trường `expiresAt` tại nguồn lưu |
| **Hết hiệu lực logic** | Ứng dụng không được trả/cho dùng dữ liệu đã quá hạn | API từ chối token, truy vấn có điều kiện `expiresAt > now` |
| **Hết hạn ở storage** | Engine coi giá trị đã hết hạn và không trả về bằng lệnh đọc tương ứng | Redis `GET` trả nil; Cassandra đọc cell hết hạn không còn giá trị |
| **Dọn vật lý** | Dữ liệu nền, tombstone hoặc bản ghi đã được loại bỏ/thu gom | Trạng thái cleanup/compaction/TTL monitor, không suy từ một GET |
| **Read-after-write** | Lần đọc sau ghi thấy ngay phiên bản đã ghi | Chỉ đòi khi cơ chế đọc/ghi thực tế bảo đảm |
| **Eventual consistency** | Khi ngừng cập nhật và điều kiện vận hành phù hợp, các bản sao cuối cùng hội tụ | Poll tới khi thấy phiên bản đích, trong một ngân sách kiểm thử |
| **Timeout của bài test** | Giới hạn kiểm thử chờ một trạng thái đến khi báo thất bại | Deadline cố định, thông báo có trạng thái cuối và thời gian thực tế |

**Mốc thời gian cần ghi nhận:**

```text
t0: lệnh ghi thành công / đã nhận acknowledgement
  |
  +---- tExpire: hết hiệu lực theo hợp đồng TTL
  |       |
  |       +---- tCleanup: engine/worker dọn vật lý (có thể muộn hơn)
  |
  +---- tVisibleReplica: phiên bản mới xuất hiện ở read model
                  |
                  +---- deadline = t0 + allowedPropagationDelay
```

`tVisibleReplica` không bắt buộc nằm trước hay sau `tExpire`: đó là hai cơ chế độc lập. Nếu một sự kiện đến sau khi dữ liệu đã hết hiệu lực, read model phải xử lý theo quy tắc nghiệp vụ thay vì vô tình hồi sinh dữ liệu cũ.

**Điểm quan trọng:** eventual consistency là tính chất hội tụ khi hệ thống hoạt động theo các giả định đã thiết kế; bản thân thuật ngữ này **không cam kết** một giới hạn mili giây tuyệt đối. Ngân sách chờ như 2 giây hoặc 10 giây trong test là **SLO/tiêu chí chấp nhận của sản phẩm**, không phải bảo đảm chung cho mọi kho NoSQL.

## 3. Chuyển yêu cầu nghiệp vụ thành hợp đồng kiểm thử

Trước khi viết `await()` hay `sleep()`, chốt điều kiện bắt đầu, điều kiện thành công, ngưỡng chờ và phạm vi quan sát.

| Kịch bản | Điều kiện bắt đầu | Điều kiện chấp nhận | Chờ tối đa ví dụ |
|---|---|---|---|
| Cache Redis | Lệnh `SET ... EX 3` trả thành công | Đọc được giá trị ban đầu; sau hết hạn `GET` trả null và API không chấp nhận | 6 giây sau ghi |
| TTL MongoDB – logic | Tài liệu có `expiresAt` cố định | API không trả tài liệu từ mốc hết hiệu lực, kể cả trước khi cleanup | Có thể dùng `Clock` giả lập, không cần ngủ |
| TTL MongoDB – cleanup | TTL index đã sẵn sàng và tài liệu quá hạn | Tài liệu thực sự biến mất sau chu kỳ TTL monitor | Ngân sách integration riêng, đủ rộng và có thể cấu hình |
| TTL Cassandra | Insert ghi thành công với TTL đã đặt | Cột tạm không còn được đọc sau hết hạn, không đòi compaction ngay | TTL + biên độ xử lý |
| Projection/replica | Ghi nguồn chính hoàn tất; sự kiện đã được chấp nhận phát | Đọc qua đúng đường eventual thấy **phiên bản mới** | SLO lan truyền, ví dụ 5 giây |
| Xóa lan truyền | Xóa tại nguồn được xác nhận | Read model không còn cho thấy đối tượng bị xóa | SLO xóa, ví dụ 5 giây |

Các giá trị **3/5/6 giây là minh họa**, phải lấy từ hợp đồng sản phẩm và thực tế môi trường. Giới hạn chờ cần đủ để không báo lỗi ngẫu nhiên khi CI bị tải nhẹ, nhưng không được nới đến mức che mất vi phạm SLO.

Ghi rõ **điểm kết thúc quan sát**: Redis primary hay replica; MongoDB primary hay secondary; Cassandra consistency level; Neo4j writer hay read replica; API trước hay sau cache. Hai test có cùng ID nhưng đọc qua các đường khác nhau có thể có kỳ vọng khác nhau.

## 4. Chiến lược kiểm thử ba tầng

### 4.1. Unit test: điều khiển đồng hồ của logic ứng dụng

Đối với logic “phiên không còn hiệu lực sau `expiresAt`”, tiêm `java.time.Clock` thay vì gọi trực tiếp `Instant.now()`. Điều này giúp kiểm tra chính xác ngay trước, tại và sau ranh giới hết hạn mà không phụ thuộc tốc độ CI.

```java
import org.junit.jupiter.api.Test;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import static org.junit.jupiter.api.Assertions.*;

class SessionExpiryTest {

    static boolean isActive(Instant expiresAt, Clock clock) {
        // Tại chính expiresAt, phiên đã hết hiệu lực.
        return clock.instant().isBefore(expiresAt);
    }

    @Test
    void expiresExactlyAtBoundary() {
        Instant t0 = Instant.parse("2026-11-29T00:00:00Z");
        Instant expiresAt = t0.plus(Duration.ofSeconds(3));
        Clock base = Clock.fixed(t0, ZoneOffset.UTC);

        assertTrue(isActive(expiresAt, base));
        assertTrue(isActive(expiresAt,
            Clock.offset(base, Duration.ofSeconds(3).minusNanos(1))));
        assertFalse(isActive(expiresAt,
            Clock.offset(base, Duration.ofSeconds(3))));
        assertFalse(isActive(expiresAt,
            Clock.offset(base, Duration.ofSeconds(4))));
    }
}
```

Tính chất cần đảm bảo: **`now < expiresAt` mới hợp lệ**. Nếu sản phẩm định nghĩa ranh giới khác, phải đổi hợp đồng, code và test nhất quán. Unit test nên bổ sung timezone, leap day, parser thời gian và đầu vào hết hạn ngay nếu có yêu cầu thực tế.

> `Clock.fixed` chỉ điều khiển **đồng hồ của code Java đã tiêm Clock**. Nó không tự làm nhanh TTL của Redis, MongoDB TTL monitor, Cassandra hay hệ thống chạy bên ngoài JVM.

### 4.2. Integration test: dùng engine thực để xác minh TTL

Dùng Testcontainers hoặc môi trường integration chuyên dụng để kiểm tra cú pháp lệnh, TTL engine và hành vi thật của driver. Tạo key/document/partition riêng cho mỗi test và bảo đảm cleanup. Không dùng mock in-memory để kết luận TTL server thực sự hoạt động.

### 4.3. End-to-end/contract test: xác minh đường bất đồng bộ

Chạy luồng `source write → event/CDC → consumer → read model → API` qua các thành phần thực. Bài test cần poll từ **điểm đọc eventual** mà người dùng thực sự truy cập. Nếu đọc trực tiếp nguồn chính, test có thể luôn xanh nhưng không phát hiện consumer ngừng hoạt động.

```mermaid
flowchart LR
    A["Java API / command"] --> B["Nguồn ghi chính"]
    B --> C["Outbox / CDC / event"]
    C --> D["Consumer"]
    D --> E["Read model / cache"]
    F["Test: ghi và nhận ACK"] --> A
    F --> G["Poll có deadline"]
    G --> E
    G --> H{"Đúng version?"}
    H -- "Không, còn thời gian" --> G
    H -- "Đúng" --> I["PASS"]
    H -- "Quá hạn" --> J["FAIL + chẩn đoán"]
```

## 5. Chờ có giới hạn bằng polling, tránh sleep cố định

Kiểm thử kiểu sau mong manh:

```java
repository.save(entity);
Thread.sleep(5_000); // Không chứng minh kết quả đã hội tụ.
assertEquals("READY", view.read(entity.id()).state());
```

Nếu đồng bộ hoàn tất trong 100 ms, test lãng phí 4,9 giây. Nếu mất 5,1 giây, test thất bại dù có thể đang nằm trong SLO đã công bố. Nếu sự kiện bị rơi, thời gian ngủ cũng không cho biết nguyên nhân.

Với Java/JUnit 5, thư viện **Awaitility** giúp poll kết quả đến khi đúng hoặc quá hạn:

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Duration;
import java.util.function.Supplier;

public final class EventualAssertions {
    private EventualAssertions() {}

    public static void eventuallyEquals(
        String expected,
        Supplier<String> actualReader,
        Duration deadlineBudget
    ) {
        await("read model converges to target state")
            .pollInterval(Duration.ofMillis(100))
            .atMost(deadlineBudget)
            .untilAsserted(() ->
                assertEquals(expected, actualReader.get()));
    }
}
```

Ví dụ gọi bên trong integration test đã khởi động các adapter thật:

```java
String orderId = "order-" + java.util.UUID.randomUUID();

// publishAndWaitForAck phải đợi xác nhận ở ranh giới nguồn ghi đã cam kết.
writePort.publishAndWaitForAck(orderId, "CONFIRMED");

EventualAssertions.eventuallyEquals(
    "CONFIRMED",
    () -> projectionPort.findState(orderId).orElse(null),
    Duration.ofSeconds(5)
);
```

`writePort` và `projectionPort` là adapter fixture cần cung cấp trong dự án. Nếu publish chỉ thêm việc vào hàng đợi mà chưa xác nhận ghi tại nguồn, cần thay điểm bắt đầu đo cho đúng hợp đồng.

**Quy tắc polling:**

1. Chọn `atMost` từ SLO lan truyền cùng biên độ môi trường đã thỏa thuận. Nếu cần tách “SLO production” và “ngân sách test CI”, ghi cả hai; không âm thầm nới ngưỡng.
2. `pollInterval` phải đủ nhỏ để phát hiện hội tụ mà không tạo tải dồn dập; 50–200 ms là điểm khởi đầu cho ví dụ ngắn, còn tùy hệ thống.
3. Dừng ngay khi kết quả đạt điều kiện; khi hết hạn, test **phải fail** và cho biết giá trị cuối cùng đã đọc.
4. Chỉ chờ lại các trạng thái *được mong đợi là tạm thời*: chưa có bản ghi, phiên bản cũ, cờ trạng thái đang xử lý. Lỗi xác thực, sai tenant, lỗi schema hoặc lỗi lập trình phải báo riêng; đừng dùng `ignoreExceptions()` để nuốt mọi exception.
5. Dùng timeout cho chính lệnh đọc của driver **ngắn hơn** deadline tổng; nếu một lần đọc có thể treo lâu hơn budget thì `atMost` không bảo đảm kết thúc đúng giờ.
6. Nếu cần bảo đảm kết quả **ổn định** sau khi hội tụ, thêm khoảng xác nhận nhiều lần liên tiếp và nêu rõ điều kiện này không bảo đảm trạng thái sẽ đúng mãi mãi.

Có thể kiểm tra trạng thái ổn định trong một khoảng ngắn bằng Awaitility:

```java
await("projection stays confirmed while observed")
    .pollInterval(Duration.ofMillis(100))
    .during(Duration.ofMillis(500))
    .atMost(Duration.ofSeconds(6))
    .until(() -> "CONFIRMED".equals(
        projectionPort.findState(orderId).orElse(null)));
```

`during` đòi điều kiện liên tục đúng trong các lần poll thuộc khoảng quan sát; đây là **kiểm tra theo mẫu**, không thay cho bảo đảm giao dịch/linearizability.

### 5.1. Đồng hồ đo timeout và đồng hồ nghiệp vụ khác nhau

- **Thời điểm hết hiệu lực:** dùng `Instant`/UTC theo hợp đồng, cùng quy ước với database.
- **Đo khoảng thời gian chờ:** dùng đồng hồ đơn điệu như `System.nanoTime()` (Awaitility xử lý logic timeout) để không bị ảnh hưởng nếu đồng hồ hệ thống được chỉnh lùi/tiến.
- **TTL engine:** phụ thuộc clock và ngữ nghĩa của engine. Redis TTL theo thời gian của Redis server; MongoDB TTL index so thời gian Date của document với cơ chế background; Cassandra TTL được áp dụng theo cơ chế lưu trữ của Cassandra.
- **Kiểm thử ranh giới:** ưu tiên `Clock` giả khi có thể; nếu phải dùng thời gian thực, tránh assert “đúng tại một mili giây”, vì độ phân giải TTL, scheduler, network và clock skew có thể tạo sai số.

Không thay đồng hồ hệ điều hành trong môi trường dùng chung để làm test nhanh; cách này có thể làm hỏng các quy trình khác và không kiểm soát được nhiều node.

## 6. Redis: kiểm thử key hết hạn bằng engine thật

Redis hỗ trợ TTL theo key. `SET key value EX seconds` đặt giá trị và TTL trong cùng lệnh, tránh khoảng trống giữa `SET` và `EXPIRE`. `GET` trên key đã hết hạn trả nil; Redis có thể xóa key khi được truy cập (passive expiration) hoặc bởi cơ chế quét nền (active expiration).

### 6.1. Ví dụ JUnit 5 + Testcontainers + Lettuce + Awaitility

Các dependency test tương ứng: JUnit Jupiter, Testcontainers core và module JUnit Jupiter, Lettuce, Awaitility. Ví dụ dưới đây tạo Redis container và kết nối driver thật; phiên bản image nên được ghim và quản lý thống nhất với dự án.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import java.time.Duration;
import java.util.UUID;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class RedisExpiryIntegrationTest {

    @Container
    static final GenericContainer<?> redisServer =
        new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
            .withExposedPorts(6379);

    @Test
    void keyStopsBeingReadableAfterTtl() {
        String url = "redis://" + redisServer.getHost() + ":"
            + redisServer.getMappedPort(6379);
        RedisClient client = RedisClient.create(url);
        StatefulRedisConnection<String, String> connection = client.connect();
        try {
            RedisCommands<String, String> redis = connection.sync();
            String key = "testing:session:" + UUID.randomUUID();

            assertEquals("OK", redis.setex(key, 3, "ACTIVE"));
            assertEquals("ACTIVE", redis.get(key));
            assertTrue(redis.ttl(key) > 0);

            await("redis key expires")
                .pollInterval(Duration.ofMillis(100))
                .atMost(Duration.ofSeconds(7))
                .until(() -> redis.get(key) == null);

            assertEquals(-2L, redis.ttl(key).longValue());
        } finally {
            connection.close();
            client.shutdown();
        }
    }
}
```

**Giải thích kỳ vọng:** `TTL` trả `-2` nếu key không tồn tại và `-1` nếu key còn tồn tại nhưng không có thời hạn; giá trị không âm là số giây còn lại (độ phân giải theo giây). Lệnh `PTTL` đọc thời gian còn lại ở độ phân giải mili giây. Test trước tiên xác nhận `SET EX` và đọc tức thời, rồi **chờ điều kiện thực sự** là `GET == null` thay vì ngủ một khoảng cố định.

Kiểm thử bổ sung cần có:

- `SET` mới vào cùng key có thể thay đổi hoặc xóa TTL tùy chọn lệnh; kiểm tra `KEEPTTL` nếu quy tắc nghiệp vụ yêu cầu giữ hạn cũ.
- `EXPIRE` trên key thiếu, `PERSIST`, `TTL = -1/-2`, thay đổi TTL và gia hạn TTL khi hoạt động.
- Sau khi session hết hạn, **API xác thực phải từ chối** ngay cả khi còn cache ở tiến trình Java.
- Với Redis replica, xác định rõ đường đọc và yêu cầu consistency; kiểm thử primary không chứng minh replica hội tụ tức thời.
- Với cluster, unique key và routing slot nên được kiểm soát; không dùng `KEYS *` để dọn dữ liệu của test trong môi trường chung.

**Cạm bẫy:** test “xóa vật lý trong bộ nhớ xảy ra đúng sau 3 giây” không phù hợp vì Redis kết hợp passive/active expiration. Thuộc tính thường cần chứng minh là **không còn đọc được giá trị đã hết hạn**.

## 7. MongoDB: tách kiểm thử lọc logic khỏi TTL index dọn nền

MongoDB có TTL index giúp xóa document chứa trường ngày hết hạn (dạng BSON Date) theo cơ chế nền. Với expiration dạng “hết hạn vào thời điểm `expiresAt`”, có thể tạo TTL index với `expireAfterSeconds: 0`:

```javascript
// mongosh: minh họa trên collection sessions của môi trường kiểm thử
db.sessions.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);

db.sessions.insertOne({
  _id: "s-demo",
  tenantId: "t-demo",
  expiresAt: new Date(Date.now() + 3000),
  state: "ACTIVE"
});
```

Đối với truy vấn API cần *không bao giờ trả phiên đã hết hạn*, **không nên chỉ dựa vào việc tài liệu đã được TTL monitor xóa hay chưa**. Thêm điều kiện hết hiệu lực logic:

```javascript
db.sessions.findOne({
  _id: "s-demo",
  tenantId: "t-demo",
  expiresAt: { $gt: new Date() }
});
```

Dùng timestamp thống nhất theo UTC/BSON Date và xác minh cách ứng dụng xác định “now” khi các node có thể lệch đồng hồ. TTL index phải được tạo xong trước khi xác nhận tác dụng; nếu không tồn tại hoặc trường sai kiểu, document có thể không được xóa như mong đợi.

### Hai loại test cần tách riêng

**Test A – chính xác ở ranh giới nghiệp vụ:**

- Tạo `expiresAt`, dùng `Clock.fixed` ở lớp dịch vụ Java để giả lập trước, tại và sau hạn.
- Kiểm tra API lọc đúng tenant và `expiresAt`; tại hạn phải trả không hợp lệ.
- Không đợi TTL monitor. Test chạy nhanh, ổn định và chẩn đoán đúng lỗi ứng dụng.

**Test B – cleanup do MongoDB engine thực hiện:**

1. Chạy MongoDB thật (ví dụ Testcontainers) và tạo index đúng.
2. Tạo tài liệu có `expiresAt` trong quá khứ; xác nhận trước đó có document hoặc ghi nhận kết quả lệnh insert.
3. Poll `findOne({_id: ...}) == null` trên **collection thô**, không dùng filter `expiresAt > now`.
4. Đặt timeout integration **riêng**, đủ cho chu kỳ TTL monitor, độ trễ dưới tải và cấu hình môi trường; lưu số liệu quan sát.
5. Nếu quá hạn, báo trạng thái index, `expiresAt`, tình trạng cluster và lần đọc cuối.

TTL monitor thường kiểm tra theo chu kỳ khoảng một phút; việc xóa thực tế có thể diễn ra muộn hơn khi tải lớn. Vì thế **không** lấy TTL “3 giây” để khẳng định MongoDB phải xóa vật lý ngay ở giây thứ ba. Ngân sách integration phải dựa vào engine, cấu hình test và SLO cleanup nếu thực sự có. Nếu nghiệp vụ cần kiểm soát expiry tức thì, hãy kiểm thử điều kiện lọc logic ở đường đọc.

**Dấu hiệu test sai:** dùng `find({_id, expiresAt: {$gt: now}})` để khẳng định TTL monitor đã dọn; truy vấn đó chỉ chứng minh *lọc logic*, không chứng minh document bị xóa.

## 8. Cassandra: TTL của cell, tombstone và consistency level

Cassandra áp dụng TTL cho giá trị cột không thuộc primary key. Khi một giá trị hết hạn, đọc thông thường không trả giá trị đó; dữ liệu hết hạn liên quan đến tombstone và compaction, nên không thể kết luận “đã bị xóa vật lý ngay”.

```sql
-- CQL ví dụ trên dữ liệu thử nghiệm
CREATE TABLE session_tokens_by_id (
    tenant_id text,
    token_id text,
    payload text,
    PRIMARY KEY ((tenant_id), token_id)
);

INSERT INTO session_tokens_by_id (tenant_id, token_id, payload)
VALUES ('t-test', 'session-test-001', 'ACTIVE')
USING TTL 3;

SELECT payload, TTL(payload)
FROM session_tokens_by_id
WHERE tenant_id = 't-test'
  AND token_id = 'session-test-001';
```

Ngay sau khi insert thành công, có thể xem `TTL(payload)` như tín hiệu còn hạn. Khi quá hạn, kiểm thử poll một `SELECT` có đúng partition key để xác minh `payload` không còn thấy. Nếu chỉ còn giá trị khóa chính nhưng không còn giá trị cột dữ liệu, cách hiện thị hàng và hành vi theo schema cần được xét khi viết assertion; nên ràng buộc trực tiếp vào **trường payload cần bảo vệ**, tránh đồng nhất “không có payload” với “row đã được compact”.

Phép thử tích hợp tốt nên ghi nhận:

- Partition key, clustering key, TTL thực tế và consistency level của đọc/ghi.
- Replication factor, số node, timeout/retry policy, số lần đọc lại và latency.
- Trạng thái khi có TTL khác nhau cho các cột; cập nhật sau ghi có thể tạo timestamp/TTL mới.
- Tác động tombstone và partition lớn đến hiệu năng; một test TTL đúng không chứng minh compaction đã hoàn tất.

Nếu kiểm thử *độ hội tụ* giữa replica Cassandra, dùng CL phù hợp với kịch bản và ghi rõ nguồn đọc. Không dùng kết quả từ CL mạnh hơn để suy ra ứng dụng production ở CL yếu hơn cũng có cùng behavior. Tách test consistency khi ghi/đọc khỏi test thời hạn tồn tại của dữ liệu.

## 9. Neo4j: kiểm thử thời hạn ở lớp ứng dụng và cleanup

Neo4j không cung cấp một cơ chế TTL tự động cho mọi node/relationship theo cách Redis `EXPIRE` làm với key. Khi mô hình graph có entity cần hết hạn (ví dụ quan hệ quyền truy cập tạm thời), thường phải thiết kế `expiresAt` và quy trình lọc/cleanup của ứng dụng.

```cypher
// Ghi property thời hạn theo kiểu temporal của Neo4j
CREATE (s:Session {
  id: $sessionId,
  tenantId: $tenantId,
  expiresAt: datetime() + duration({seconds: 30})
});

// Đọc logic: không trả phiên đã hết hiệu lực
MATCH (s:Session {id: $sessionId, tenantId: $tenantId})
WHERE s.expiresAt > datetime()
RETURN s;
```

**Hai hợp đồng riêng:** đọc ứng dụng phải loại phiên hết hạn ngay theo quy tắc thời gian; worker/job dọn graph thực hiện `DELETE` hoặc `DETACH DELETE` theo policy và có ngân sách hoàn thành riêng. `DETACH DELETE` có thể xóa quan hệ liên quan, nên chỉ dùng khi mô hình dữ liệu và quyền thao tác cho phép; không biến nó thành một thao tác cleanup đại trà trong production.

Kiểm thử gồm: node hợp lệ trước hạn; node không còn xuất hiện qua truy vấn có điều kiện sau hạn; job xóa vật lý theo lịch sau hạn; liên kết không bị xóa nhầm; cùng một `sessionId` ở tenant khác không bị ảnh hưởng. Nếu có Neo4j cluster, kiểm tra phiên bản và cơ chế causal bookmark khi cần đọc sau ghi thay vì đổ mọi kết quả cũ cho TTL.

## 10. Kiểm thử eventual consistency một cách có thể bác bỏ

### 10.1. Chỉ rõ phiên bản đích

Thấy “có bản ghi” là điều kiện quá yếu: bản ghi có thể là phiên bản trước đó. Hãy dùng một trường `version` tăng đơn điệu hoặc event sequence có ý nghĩa nghiệp vụ; test chỉ pass khi read model phản ánh **đúng phiên bản/giá trị đã ghi**.

```text
Nguồn ghi: orderId=O21, version=7, state=CONFIRMED
Read model lúc đầu: orderId=O21, version=6, state=PENDING

Mong đợi: version >= 7 và state=CONFIRMED
Trong: SLO propagation tính từ mốc source ACK rõ ràng
```

Không cho phép test pass chỉ nhờ `state=CONFIRMED` nếu bản ghi trước đó cũng từng có cùng state. Với cập nhật có thứ tự, kiểm tra phiên bản và giá trị cần đi cùng nhau; không chấp nhận version cao nhưng payload thuộc một sự kiện khác.

Ví dụ assertion với record kết quả:

```java
record Projection(long version, String state) {}

static void awaitProjection(
    java.util.function.Supplier<java.util.Optional<Projection>> reader,
    long requiredVersion,
    String expectedState,
    java.time.Duration budget
) {
    org.awaitility.Awaitility.await("projection version visible")
        .pollInterval(java.time.Duration.ofMillis(100))
        .atMost(budget)
        .untilAsserted(() -> {
            Projection actual = reader.get().orElseThrow(
                () -> new AssertionError("read model not populated"));
            org.junit.jupiter.api.Assertions.assertTrue(
                actual.version() >= requiredVersion,
                "version=" + actual.version());
            org.junit.jupiter.api.Assertions.assertEquals(
                expectedState, actual.state());
        });
}
```

Trong dự án thật, chọn điều kiện `version == expectedVersion` hay `>=` theo hợp đồng cập nhật song song: nếu có cập nhật mới hợp lệ ngay sau đó, assertion bằng tuyệt đối có thể sai dù hệ thống vận hành đúng; nếu nghiệp vụ đòi thấy đúng từng phiên bản, cần cơ chế snapshot/event history riêng.

### 10.2. Tránh lỗi do kiểm thử đọc nhầm đường dữ liệu

Cùng request có thể đi qua cache → replica → projection. Muốn chứng minh đồng bộ eventual, phải kiểm tra endpoint/adapter thực tế mà người dùng dùng:

- MongoDB: xác định `readPreference`, read concern, session và replica đích.
- Redis: phân biệt cache hit/miss, primary/replica, TTL và key namespace.
- Cassandra: cố định CL đọc/ghi và topology phù hợp với ứng dụng.
- Neo4j: ghi nhận database, access mode và causal bookmark khi cần.
- Event pipeline: nêu rõ “ghi nguồn thành công”, “sự kiện được publish” và “consumer cập nhật projection” là các mốc khác nhau.

Với hệ thống có `transactional outbox`, test phải xác minh sự kiện không bị mất nếu process chết sau commit; đây là kịch bản resilience riêng, không thể suy ra chỉ từ một lần đọc hội tụ thành công.

### 10.3. Thử cả tạo, cập nhật, xóa và cạnh tranh

| Kịch bản | Phép thử chính | Lỗi dễ lộ |
|---|---|---|
| Create | Không tồn tại → ghi → eventually tồn tại đúng version | Consumer không chạy, routing sai |
| Update | Version 4 → 5 → eventually thấy 5 | Cache vẫn giữ 4, event xử lý chậm |
| Delete | Tồn tại → tombstone/xóa → eventually không trả | Projection giữ bản ghi cũ |
| Update liên tiếp | Ghi 5, 6; đọc cuối phải phản ánh 6 | Event đến sai thứ tự, bản ghi 5 ghi đè 6 |
| Duplicate delivery | Gửi lại event cùng ID | Thiếu idempotency, nhân bản graph |
| Recovery | Consumer dừng, backlog tăng, rồi khởi động lại | Sự kiện mất hoặc retry không hồi phục |
| Tenant isolation | Hai tenant cùng ID logic | Cache key/query thiếu tenant |
| Trễ/partition mạng | Tạm thời lỗi kết nối hoặc tăng lag rồi hồi phục | Timeout, retry storm, xử lý lỗi sai |

Để test thực sự phân biệt tình huống, dùng key riêng và khởi tạo trạng thái biết trước. Không tạo update từ nhiều worker test cùng một tài liệu mà không kiểm soát thứ tự. Với test có lỗi mạng chủ động, dùng môi trường cô lập và khôi phục tài nguyên sau khi chạy.

## 11. Kiểm thử TTL khi có cache, replica và sự kiện đến muộn

Một lỗi nguy hiểm là **hồi sinh dữ liệu đã hết hạn**:

```mermaid
sequenceDiagram
    participant API as Java API
    participant DB as Primary DB
    participant Bus as Event queue
    participant RM as Read model/cache
    API->>DB: Ghi session expiresAt = T
    DB-->>API: ACK
    DB->>Bus: SessionCreated (đến muộn)
    Note over RM: T trôi qua, session đã hết hiệu lực
    Bus->>RM: Apply SessionCreated
    RM-->>API: Session ACTIVE (sai nếu không kiểm tra T)
```

Trong thiết kế đúng, dữ liệu hết hạn không được hợp lệ trở lại chỉ vì một event cũ đến muộn. Biện pháp tùy hệ thống: mang `expiresAt`/version trong event, so version khi apply, bỏ qua event cũ, giữ tombstone ngắn hạn cho xóa và kiểm tra expiry tại đường đọc. TTL có thể đếm từ **thời điểm tạo tại nguồn** hoặc từ **lúc projection ghi vào cache**; hai cách có kết quả khác nhau. Test phải khẳng định rõ hợp đồng nào được chọn.

Ví dụ phản ví dụ cần đưa vào bộ test:

1. Tạo phiên `S` có `expiresAt=T`, cố ý làm chậm event tạo.
2. Đợi tới sau T bằng clock giả của logic hoặc mô phỏng thời gian hợp lệ.
3. Cho event tạo đến consumer sau T.
4. Đọc API từ projection; phải từ chối phiên `S`.
5. Nếu cleanup chạy muộn, kiểm tra session vẫn không thể sử dụng qua API.

Với cache-aside, còn cần kiểm thử race `read stale → fill cache` xảy ra sau khi transaction cập nhật dữ liệu và invalidate cache. Nếu cache không mang version, response có thể quay ngược về giá trị cũ dù từng đọc được giá trị mới.

## 12. Test dễ sai và cách sửa

| Anti-pattern | Vì sao sai | Hướng sửa |
|---|---|---|
| `Thread.sleep(5000)` rồi assert một lần | Chậm khi hệ thống nhanh, flaky khi hệ thống chậm | Poll đúng trạng thái với `atMost` |
| Poll không có deadline | CI treo khi pipeline bị lỗi | Timeout tổng + fail rõ nguyên nhân |
| Poll đọc primary để kiểm tra replica | Không kiểm tra đường eventual | Đọc đúng replica/cache/projection |
| Chỉ assert tồn tại | Có thể là dữ liệu hoặc version cũ | Assert ID, tenant, version và payload |
| Bắt mọi exception rồi retry | Che lỗi auth/schema hoặc cấu hình | Chỉ retry trạng thái tạm thời được chỉ định |
| MongoDB TTL 3 giây phải dọn vật lý sau 3 giây | TTL monitor hoạt động bất đồng bộ | Tách logic expiry và cleanup |
| Đồng nhất Redis TTL với MongoDB/Cassandra TTL | Khác đối tượng TTL và cơ chế dọn | Viết contract theo từng engine |
| Chỉnh clock JVM để tăng tốc TTL của DB | Không điều khiển clock storage | Clock giả cho unit; engine thật cho integration |
| Dùng dữ liệu chung giữa nhiều test | Race, key đè nhau, kết quả không ổn định | Namespace/UUID riêng, cleanup riêng |
| Không chờ index/migration sẵn sàng | Test nhầm lỗi khởi tạo thành lỗi TTL | Setup fixture xác nhận schema/index đã sẵn |
| Assert “không còn” ngay sau delete eventual | Có thể chưa lan truyền | Poll tới khi xóa đã hội tụ theo SLO |
| Chỉ test kết quả cuối sau nhiều event | Che việc ghi đè lùi hoặc duplicate | Test idempotency, ordering, version |
| Tăng timeout sau mỗi lần flaky | Che lag vận hành thực tế | Đo phân phối lag, sửa nguyên nhân và đặt ngân sách hợp lý |

## 13. Thiết kế chạy CI ổn định và chẩn đoán được

Một kiểm thử thời gian nên nhất quán trong cách thiết lập dữ liệu, điều kiện môi trường và thông báo khi lỗi.

**Trước test:** khởi động container/cluster và đợi readiness đúng nghĩa; xác nhận TTL index và schema cần thiết đã sẵn; đặt consistency level; tạo tenant/ID riêng; giữ clock ứng dụng có thể điều khiển ở unit test. Thời gian khởi động container **không nên** bị tính nhầm vào ngân sách propagation nếu hợp đồng đo từ source ACK.

**Trong test:** ghi timestamp `t0` sau acknowledgement theo hợp đồng; poll với interval và timeout rõ; gọi driver với request timeout hữu hạn; đo lag thực tế `tVisible - t0`; kết quả phải bao gồm version/tenant đúng. Nếu có nhiều giai đoạn, dành budget riêng cho từng giai đoạn thay vì reset deadline vô hạn sau mỗi lần retry.

**Khi test thất bại:** ghi tối thiểu operation, trace/correlation ID, loại kho, index/collection/table, query fingerprint (không chứa thông tin nhạy cảm), expected version/state, observed version/state cuối, số lần poll, thời gian đã chờ, consistency/read preference, queue lag hoặc TTL còn lại nếu có. Không đưa token, giá trị session thật hoặc thông tin người dùng vào log CI.

**Sau test:** cleanup chỉ những key/document/row/nodes do test sở hữu; dừng container theo cơ chế framework; giải phóng client/connection và retry worker; tránh để tài nguyên dở dang làm sai các test kế tiếp.

### Ước lượng ngân sách suite

Nếu có 100 test mỗi test ngủ cố định 5 giây, chỉ riêng chờ đã tiêu tốn tới 500 giây khi chạy tuần tự. Poll dừng khi đạt điều kiện thường giảm thời gian trung bình, nhưng **không được hứa chắc** thời gian suite giảm trong mọi trường hợp: startup, tải và các test thực sự chờ hết TTL vẫn tốn thời gian. Phân nhóm test:

- **Unit (nhanh):** `Clock` giả, không cần chờ thực.
- **Integration (vừa):** Redis/Cassandra TTL thật, test thời hạn ngắn có biên độ.
- **Slow integration:** MongoDB TTL monitor/cleanup thật, chạy ít ca tiêu biểu.
- **E2E/chaos:** eventual consistency, retry, lag, rollback/recovery của pipeline.

Đặt ngưỡng chờ trong cấu hình test có tên rõ ràng (`ttlCleanupBudget`, `projectionConvergenceBudget`); điều chỉnh dựa trên SLO và số đo, không tự động tăng mỗi khi thất bại.

## 14. Bài thực hành: xác minh phiên đăng nhập và projection đơn hàng

**Đề bài:** ứng dụng Java lưu phiên Redis TTL 3 giây, tạo đơn hàng vào nguồn chính và đọc đơn qua projection cập nhật bất đồng bộ. Yêu cầu nghiệp vụ: phiên hết hạn không còn dùng được; đơn mới hiển thị trong projection trong tối đa 5 giây từ source ACK (ở điều kiện vận hành test). Nếu có MongoDB TTL cleanup riêng, chỉ cam kết dọn nền trong ngân sách vận hành khác.

Hãy xây ba lớp phép thử:

1. **Unit:** dùng `Clock.fixed` kiểm thử trước/đúng/sau `expiresAt`; cố ý viết sai `now <= expiresAt` để xác nhận test bắt được lỗi biên.
2. **Integration:** dùng Redis thật, đặt `SET EX 3`, xác minh `GET` ban đầu và poll tới khi nil; ghi TTL thực, biên độ và thời gian chờ; thêm test gia hạn TTL.
3. **End-to-end:** tạo đơn có version mới, poll đúng API/projection đến khi thấy phiên bản đích trong 5 giây; cố ý tạm dừng consumer để bảo đảm test fail khi quá hạn, sau đó chạy lại để xác nhận phục hồi.

Đối với Cassandra, bổ sung một test cột có TTL và đọc theo đúng partition key/consistency level. Đối với MongoDB, tách test API lọc logical expiry khỏi test TTL monitor xóa document thô. Đối với Neo4j, thử điều kiện thời gian trên node/quan hệ và kiểm tra job cleanup không ảnh hưởng tenant khác.

### Bảng báo cáo mẫu

| Trường | Ví dụ |
|---|---|
| Test name | `projectionConvergesAfterOrderWrite` |
| Starting point | Source write ACK (trace `trace-42`) |
| Path observed | API → projection MongoDB (secondary, theo cấu hình thử nghiệm) |
| Expected | `orderId=O21, version=7, state=CONFIRMED` |
| Poll interval / budget | 100 ms / 5 s |
| Actual | version 6 trong 420 ms, version 7 ở 610 ms |
| Result | PASS nếu đạt hợp đồng; FAIL nếu quá hạn |
| Evidence | Log đã ẩn danh, thời gian lag, số lần đọc, version cuối |

Mẫu báo cáo chỉ minh họa số liệu, không phải kết quả chạy test của một hệ thống thật.

## 15. Kết quả học tập mong đợi

Sau bài này, người học có thể:

- Giải thích sự khác biệt giữa TTL ở Redis, MongoDB, Cassandra và chính sách hết hiệu lực ứng dụng trên Neo4j.
- Viết unit test ranh giới thời gian bằng `Clock`, integration test TTL qua engine thực và end-to-end test eventual consistency.
- Chọn **deadline, poll interval, đường đọc, consistency level và điều kiện pass/fail** phù hợp với hợp đồng.
- Phát hiện dữ liệu cũ, event đến muộn, cập nhật đảo thứ tự, cache hồi sinh bản ghi hết hạn và dọn nền chậm.
- Chứng minh bằng số đo rằng dữ liệu hội tụ trong ngân sách vận hành được yêu cầu, đồng thời biết khi nào phải báo thất bại thay vì chờ thêm.

Giá trị cốt lõi của bài kiểm thử không nằm ở việc “chờ đủ lâu”, mà ở việc chứng minh **đúng trạng thái theo đúng thời điểm, đúng đường đọc và đúng giới hạn chờ**.
