# Ngày giờ, múi giờ và độ chính xác khi lưu rồi đọc lại

## 1. Vì sao lưu thời gian là một vấn đề về tính đúng đắn?

Một sự kiện thanh toán diễn ra lúc **10:15:30.123456789 ngày 29/11/2026** tại Việt Nam, với múi giờ <code>Asia/Ho_Chi_Minh</code> (UTC+07:00). Có thể biểu diễn sự kiện bằng nhiều cách:

~~~text
Giờ địa phương: 2026-11-29T10:15:30.123456789+07:00
Instant UTC:    2026-11-29T03:15:30.123456789Z
Lưu đến milli:  2026-11-29T03:15:30.123Z
~~~

Hai dòng đầu chỉ **cùng một thời điểm tuyệt đối**, nhưng có cách hiển thị khác nhau. Dòng cuối đã **mất độ chính xác nhỏ hơn một mili giây**. Việc lưu thành công một field thời gian không tự bảo đảm ba tính chất: giữ cùng thời điểm, giữ cùng múi giờ gốc và giữ cùng precision.

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java truy cập bốn nhóm NoSQL: document qua MongoDB, key-value qua Redis, wide-column qua Cassandra và graph qua Neo4j. Bài học thuộc chương **Biểu diễn dữ liệu**, tập trung vào cách chọn kiểu thời gian, serialize bằng driver và kiểm chứng kết quả đọc lại trong từng công nghệ.

Sau bài này, người học cần có khả năng:

1. Phân biệt thời điểm tuyệt đối, ngày giờ địa phương, múi giờ, offset và khoảng thời gian.
2. Chọn đúng kiểu <code>java.time</code>, định dạng API và kiểu lưu trữ cho MongoDB, Redis, Cassandra, Neo4j.
3. Giải thích những thông tin thời gian bị mất khi chuyển đổi nano → milli hoặc bỏ zone ID.
4. Viết truy vấn khoảng thời gian và ngày nghiệp vụ đúng ở các vùng có DST.
5. Phân biệt thời điểm hết hiệu lực nghiệp vụ với TTL/xóa dữ liệu nền.
6. Thiết kế unit test và integration test có kỳ vọng round-trip chính xác.

Câu hỏi cốt lõi là: **Ghi một giá trị vào datastore rồi đọc lại, ta còn biết chính xác những gì?**

## 2. Xác định ý nghĩa nghiệp vụ trước khi chọn kiểu

Không phải mọi trường có tên <code>time</code> hay <code>date</code> đều biểu diễn một thời điểm trên trục UTC.

| Ý nghĩa | Ví dụ | Kiểu Java | Có phải instant? |
|---|---|---|---|
| Sự kiện đã xảy ra | Đơn được xác nhận lúc nào? | <code>Instant</code> | Có |
| Ngày trên lịch | Ngày sinh, ngày hạch toán của chi nhánh | <code>LocalDate</code> | Không |
| Giờ trong ngày | Cửa hàng mở cửa lúc 09:00 | <code>LocalTime</code> | Không |
| Ngày và giờ địa phương | Cuộc họp 01/12 lúc 09:00 | <code>LocalDateTime</code> | Chưa, nếu không có zone/offset |
| Ngày giờ có độ lệch UTC | <code>2026-11-29T10:15:30+07:00</code> | <code>OffsetDateTime</code> | Có thể xác định instant |
| Ngày giờ theo vùng | “09:00 ở America/New_York” | <code>ZonedDateTime</code>, <code>ZoneId</code> | Có sau khi giải quyết DST |
| Thời lượng cố định | Cache trong 30 phút | <code>Duration</code> | Không |
| Khoảng lịch | Thanh toán lại sau một tháng | <code>Period</code> | Không |

### 2.1. Instant không mang múi giờ nguồn

<code>Instant</code> xác định duy nhất một điểm trên timeline UTC. Muốn hiển thị theo vùng cụ thể phải áp dụng <code>ZoneId</code>.

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

Instant instant = Instant.parse(
        "2026-11-29T03:15:30.123456789Z");

ZonedDateTime vietnamTime =
        instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));

System.out.println(vietnamTime);
// 2026-11-29T10:15:30.123456789+07:00[Asia/Ho_Chi_Minh]
~~~

Từ giá trị <code>Instant</code> đơn lẻ không thể biết người dùng ban đầu ở Hà Nội, Bangkok hay một vùng nào khác có cùng offset. Nếu cần tái hiện đúng vùng do người dùng chọn, phải lưu thêm <code>sourceZoneId</code>.

### 2.2. Zone ID và offset không thay thế cho nhau

<code>+07:00</code> là **độ lệch UTC** tại một thời điểm. <code>Asia/Ho_Chi_Minh</code> là **tên vùng IANA** chứa quy tắc múi giờ theo lịch sử và hiện tại. Tương tự, <code>America/New_York</code> có thể sử dụng <code>-05:00</code> hoặc <code>-04:00</code> tùy ngày.

Nếu cần lặp một tác vụ lúc 09:00 theo lịch địa phương mỗi ngày, lưu **giờ địa phương + zone ID** và quy tắc giải quyết DST. Nếu chỉ cần ghi một sự kiện đã xảy ra, dùng <code>Instant</code> làm dữ liệu chính.

### 2.3. Thiết kế hợp đồng rõ nghĩa

Ví dụ một model sự kiện đơn hàng:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

record OrderEvent(
        String eventId,
        String orderId,
        Instant occurredAt,
        Instant receivedAt,
        LocalDate businessDate,
        String sourceZoneId
) {
    OrderEvent {
        if (eventId == null || orderId == null
                || occurredAt == null || receivedAt == null
                || businessDate == null) {
            throw new IllegalArgumentException("Missing required field");
        }
        if (sourceZoneId != null) {
            ZoneId.of(sourceZoneId); // Validate tên vùng IANA.
        }
    }
}
~~~

<code>occurredAt</code> là thời điểm sự kiện xảy ra ở nguồn; <code>receivedAt</code> là lúc hệ thống nhận được. Hai thời điểm có thể khác nhau do mạng, hàng đợi và chênh lệch đồng hồ nguồn. <code>businessDate</code> có thể được tính theo vùng nghiệp vụ khác UTC. Không dùng field <code>timestamp</code> không có tài liệu về đơn vị, zone và độ chính xác.

## 3. java.time và nguyên tắc tạo thời gian

### 3.1. Clock giúp kiểm thử

Lấy thời gian từ một <code>Clock</code> được truyền qua constructor thay vì gọi <code>Instant.now()</code> khắp nơi:

~~~java
import java.time.Clock;
import java.time.Instant;

final class EventTimeProvider {
    private final Clock clock;

    EventTimeProvider(Clock clock) {
        this.clock = clock;
    }

    Instant now() {
        return Instant.now(clock);
    }
}
~~~

Production có thể dùng <code>Clock.systemUTC()</code>; test dùng <code>Clock.fixed(...)</code> để tái hiện cùng thời điểm. Các thành phần cùng một nghiệp vụ có thể nhận chung timestamp khi cần ràng buộc nhất quán.

### 3.2. Dùng đúng loại đồng hồ

<code>Instant</code> từ đồng hồ hệ thống phục vụ timestamp nghiệp vụ, logging hoặc chứng từ. Đo duration một thao tác trong một tiến trình nên dùng đồng hồ đơn điệu như <code>System.nanoTime()</code> để không chịu tác động của việc đồng hồ tường thay đổi.

Không lấy phép trừ timestamp từ hai node độc lập rồi mặc định đó là latency chính xác, vì clock skew và NTP adjustment có thể ảnh hưởng kết quả.

### 3.3. Timezone mặc định của máy là nguồn lỗi

Không parse chuỗi <code>2026-11-29 10:15:30</code> và tự gán timezone mặc định nếu hợp đồng đầu vào không nói rõ. Dữ liệu này chưa có offset và có thể được hiểu thành hai instant khác nhau ở máy chạy UTC và Asia/Ho_Chi_Minh. Input cho instant nên có <code>Z</code> hoặc offset theo một hợp đồng rõ ràng.

## 4. Độ phân giải và mất precision qua round-trip

<code>Instant</code> lưu thành phần giây và nanosecond. Datastore có thể chỉ lưu milli giây hoặc giây. Đó là sự khác nhau về **độ phân giải biểu diễn**.

| Mức precision | Nanosecond tương ứng | Ví dụ |
|---|---:|---|
| Giây | 1.000.000.000 ns | <code>.000000000</code> |
| Mili giây | 1.000.000 ns | <code>.123000000</code> |
| Micro giây | 1.000 ns | <code>.123456000</code> |
| Nano giây | 1 ns | <code>.123456789</code> |

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;

Instant original = Instant.parse(
        "2026-11-29T03:15:30.123456789Z");

long epochMillis = original.toEpochMilli();
Instant restored = Instant.ofEpochMilli(epochMillis);

System.out.println(original);
// 2026-11-29T03:15:30.123456789Z

System.out.println(restored);
// 2026-11-29T03:15:30.123Z

System.out.println(
        original.truncatedTo(ChronoUnit.MILLIS).equals(restored));
// true
~~~

Nếu test <code>original.equals(restored)</code> sau khi lưu bằng kiểu chỉ hỗ trợ mili giây, test sẽ thất bại dù adapter đã giữ đúng mức dữ liệu mà kiểu lưu trữ cho phép.

### 4.1. Truncation và rounding

Cần công bố rõ quy tắc chuyển đổi nano → milli: cắt độ chính xác, làm tròn theo quy tắc riêng hay từ chối dữ liệu quá chính xác. Các ví dụ dùng <code>Instant.toEpochMilli()</code> và <code>Instant.ofEpochMilli()</code>; test nên có cả mốc trước 1970 để bắt lỗi xử lý timestamp âm.

Không tự chuyển timestamp thành <code>double</code> để xử lý phần nano. Epoch nanoseconds cho ngày hiện đại có độ lớn vượt phạm vi số nguyên biểu diễn chính xác của IEEE-754 double/JavaScript Number (2^53−1). Nếu cần đủ nano, dùng chuỗi ISO chuẩn hoặc cấu trúc giây + nano.

### 4.2. Epoch seconds và milliseconds

Một timestamp số phải kèm đơn vị:

~~~java
long occurredAtEpochMillis = original.toEpochMilli();
Instant decoded = Instant.ofEpochMilli(occurredAtEpochMillis);
~~~

<code>toEpochMilli()</code> khác <code>getEpochSecond()</code> hệ số 1.000. Field có tên <code>timestamp: 179592...</code> mà không ghi đơn vị là một thiết kế dễ gây lỗi. Đặt tên <code>occurredAtEpochMillis</code> hoặc dùng ISO-8601 UTC có <code>Z</code> để rõ nghĩa.

## 5. Bảng so sánh khả năng lưu trữ thời gian

| Hệ lưu trữ | Kiểu thường dùng | Precision | Có tự giữ zone ID nguồn không? |
|---|---|---|---|
| MongoDB | BSON Date (signed int64 epoch milliseconds) | Mili giây | Không |
| Redis | String/bytes/hash do ứng dụng serialize | Tùy codec: có thể giữ nano | Chỉ khi chủ động lưu |
| Cassandra | CQL <code>timestamp</code> | Mili giây | Không |
| Neo4j | <code>datetime</code> | Có thể biểu diễn nano giây | Có thể giữ zone/offset của temporal value; cần kiểm tra mapper |
| Cassandra <code>date</code> | Ngày lịch | Đơn vị ngày | Không áp dụng |
| Cassandra <code>time</code> | Giờ trong ngày | Nano giây trong ngày | Không |
| Neo4j <code>localdatetime</code> | Ngày giờ không offset/zone | Có phần nano | Không có instant nếu thiếu zone |

Precision của kiểu dữ liệu **không** đồng nghĩa đồng hồ máy chủ thực sự đo được nano giây. Việc lưu một số có 9 chữ số phần thập phân không chứng minh nguồn dữ liệu đã có độ chính xác vật lý tương ứng.

## 6. MongoDB: BSON Date lưu một instant đến mili giây

### 6.1. Document minh họa

~~~javascript
{
  _id: "evt-1001",
  orderId: "ord-501",
  occurredAt: ISODate("2026-11-29T03:15:30.123Z"),
  sourceZoneId: "Asia/Ho_Chi_Minh",
  businessDate: "2026-11-29"
}
~~~

BSON Date giữ epoch milliseconds; cách hiển thị UTC/ISO của công cụ quản trị không chứng minh dữ liệu có chứa zone ID. Field <code>sourceZoneId</code> là metadata độc lập. <code>businessDate</code> ở dạng chuỗi <code>yyyy-MM-dd</code> chỉ là lựa chọn schema được công bố, không phải BSON Date.

MongoDB còn có BSON <code>Timestamp</code>, chủ yếu dùng cho những ngữ cảnh nội bộ như replication/oplog. Không thay BSON Date của sự kiện nghiệp vụ bằng BSON Timestamp chỉ vì tên có chữ “timestamp”.

### 6.2. Java lưu và đọc lại

Ví dụ với MongoDB Java Sync Driver, dùng <code>java.util.Date</code> tại biên adapter. Client/collection được quản lý bên ngoài:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import org.bson.Document;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Date;

final class MongoEventTimeAdapter {
    private final MongoCollection<Document> events;

    MongoEventTimeAdapter(MongoCollection<Document> events) {
        this.events = events;
    }

    Instant saveAndRead(String eventId, Instant original) {
        events.insertOne(new Document("_id", eventId)
                .append("occurredAt", Date.from(original))
                .append("sourceZoneId", "Asia/Ho_Chi_Minh"));

        Document found = events.find(
                Filters.eq("_id", eventId)).first();

        if (found == null) {
            throw new IllegalStateException("Event not found");
        }
        return found.getDate("occurredAt").toInstant();
    }

    static boolean sameStoredInstant(Instant input, Instant readBack) {
        return input.truncatedTo(ChronoUnit.MILLIS)
                .equals(readBack);
    }
}
~~~

<code>Date.from(original)</code> làm mất phần nano dưới milli giây. Với mẫu <code>.123456789</code>, kết quả hợp lệ là <code>.123Z</code>. Nếu dịch vụ bắt buộc bảo toàn nano, lưu thêm biểu diễn chuẩn (ví dụ ISO string hoặc cặp epoch seconds + nano) và xác định rõ nguồn sự thật, khóa sắp xếp, index và quy tắc đồng bộ giữa các field.

### 6.3. Truy vấn đúng ranh giới

Dùng khoảng nửa mở <code>[startInclusive, endExclusive)</code>:

~~~java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.gte;
import static com.mongodb.client.model.Filters.lt;

Instant start = Instant.parse("2026-11-29T00:00:00Z");
Instant end = Instant.parse("2026-11-30T00:00:00Z");

var filter = and(
        gte("occurredAt", Date.from(start)),
        lt("occurredAt", Date.from(end))
);
~~~

Khi lọc/sắp xếp theo đơn hàng, cân nhắc index trên các field filter/order như <code>orderId</code>, <code>occurredAt</code> và ID làm tie-breaker. Xác minh query plan và dữ liệu thật thay vì suy rằng mọi truy vấn thời gian đều chạy nhanh nhờ có một index chung.

## 7. Redis: kiểu thời gian do serializer của ứng dụng quyết định

Redis không có một kiểu dữ liệu instant phổ quát kiểu <code>java.time.Instant</code>. Value có thể là chuỗi ISO, số epoch, JSON hay cấu trúc hash.

| Codec | Giữ nano giây? | Hạn chế |
|---|---|---|
| ISO-8601 UTC string, ví dụ <code>2026-11-29T03:15:30.123456789Z</code> | Có | Phải parse thống nhất; không trộn format |
| Số nguyên epoch milliseconds | Không | Đơn vị phải được ghi rõ |
| Cặp <code>epochSeconds</code> và <code>nanoAdjustment</code> | Có | Cần schema/validation |
| JSON view chứa timestamp | Theo cấu hình | Có thể mất precision khi qua JavaScript Number hoặc mapper |

### 7.1. Java với Lettuce: giữ nano bằng ISO-8601

~~~java
import io.lettuce.core.api.sync.RedisCommands;
import java.time.Instant;

final class RedisEventTimeAdapter {
    private final RedisCommands<String, String> redis;

    RedisEventTimeAdapter(RedisCommands<String, String> redis) {
        this.redis = redis;
    }

    void save(String eventId, Instant timestamp) {
        redis.set("event:" + eventId + ":time",
                timestamp.toString());
    }

    Instant find(String eventId) {
        String raw = redis.get("event:" + eventId + ":time");
        return raw == null ? null : Instant.parse(raw);
    }
}
~~~

<code>Instant.toString()</code> và <code>Instant.parse()</code> có thể round-trip cùng nanoseconds nếu adapter không cắt chuỗi. <code>null</code> ở ví dụ biểu thị key không tồn tại, không đồng nghĩa nguồn sự thật không có sự kiện; nếu Redis là cache cần chính sách cache miss.

### 7.2. Redis TTL không phải timestamp của value

<code>EX</code> chỉ TTL theo **giây**, <code>PX</code> theo **mili giây**. Cơ chế key expiration chỉ quản lý vòng đời khóa; nó không thay thế field <code>occurredAt</code> hay <code>expiresAt</code> của nghiệp vụ.

~~~java
redis.setex("cache:event:evt-1001", 60, "cached-view");
~~~

Lệnh trên đặt key sống tối đa theo chính sách Redis khoảng 60 giây; nó không biểu diễn thời điểm sự kiện xảy ra. Cache có thể bị eviction trước TTL tùy cấu hình, nên cache miss phải được xử lý riêng.

### 7.3. Sorted set score và timestamp

Redis sorted set dùng score dạng double. Epoch milliseconds hiện đại nằm trong phạm vi số nguyên chính xác của double, còn epoch nanoseconds hiện đại thì không. Nếu xếp theo score milliseconds, những sự kiện trong cùng milli giây phải có khóa/tie-breaker hoặc quy ước thứ tự riêng; không suy rằng score tạo ra thứ tự nhân quả toàn cục.

## 8. Cassandra: timestamp milli giây và partition theo thời gian

### 8.1. Thiết kế table

Ví dụ truy vấn sự kiện theo khách và ngày UTC:

~~~sql
CREATE TABLE shop.event_by_customer_day (
    customer_id text,
    day_utc date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY ((customer_id, day_utc), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
~~~

<code>day_utc</code> là bucket theo ngày UTC; <code>occurred_at</code> là instant ở độ chính xác milli giây; <code>event_id</code> tránh trùng primary key khi hai sự kiện trùng millisecond. UUID ở đây tạo thứ tự phụ ổn định theo cách database so sánh, không chứng minh thời điểm nào xảy ra trước.

Nếu partition theo ngày vẫn quá lớn, cần chia bucket dựa trên khối lượng truy cập thực tế. Cũng phải xem consistency level, clustering/query patterns và TTL nếu áp dụng.

### 8.2. Java với Apache Cassandra Java Driver 4.x

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.UUID;

final class CassandraEventTimeAdapter {
    private final CqlSession session;
    private final PreparedStatement insert;
    private final PreparedStatement select;

    CassandraEventTimeAdapter(CqlSession session) {
        this.session = session;
        insert = session.prepare(
            "INSERT INTO event_by_customer_day " +
            "(customer_id, day_utc, occurred_at, event_id, event_type) " +
            "VALUES (?, ?, ?, ?, ?)");
        select = session.prepare(
            "SELECT occurred_at FROM event_by_customer_day " +
            "WHERE customer_id = ? AND day_utc = ? " +
            "AND occurred_at = ? AND event_id = ?");
    }

    Instant saveAndRead(
            String customerId, UUID eventId, Instant original) {

        Instant millis = Instant.ofEpochMilli(original.toEpochMilli());
        LocalDate dayUtc = millis.atZone(
                ZoneOffset.UTC).toLocalDate();

        session.execute(insert.bind(
                customerId, dayUtc, millis, eventId, "PAID"));

        Row row = session.execute(select.bind(
                customerId, dayUtc, millis, eventId)).one();

        if (row == null) {
            throw new IllegalStateException("Event not found");
        }
        return row.getInstant("occurred_at");
    }
}
~~~

Giả định <code>CqlSession</code> đã được cấu hình keyspace <code>shop</code>. CQL <code>timestamp</code> hỗ trợ <code>Instant</code> trong Java Driver 4.x, nhưng phần dưới milli giây không giữ được. Chuẩn hóa <code>millis</code> trước khi đưa vào clustering key giúp query theo giá trị vừa ghi nhất quán với representation được lưu.

### 8.3. Các temporal type cần phân biệt

- <code>date</code> là ngày lịch, không phải thời điểm trên timeline.
- <code>time</code> là giờ trong ngày với độ phân giải nano giây, không chứa ngày/zone.
- <code>timestamp</code> là instant với precision milli giây.
- <code>timeuuid</code> là UUID phiên bản 1 chứa thành phần thời gian ở đơn vị cấu trúc 100 ns, nhưng không đảm bảo nguồn đồng hồ chính xác 100 ns hoặc thứ tự toàn cục.
- <code>duration</code> có thành phần lịch như tháng/ngày và nanosecond; không ép máy móc “một tháng” thành một số mili giây cố định.

Cassandra TTL được xác định bằng giây; hết TTL liên quan tombstone/compaction theo mô hình phân tán, không đồng nghĩa xóa vật lý chính xác tại thời điểm nghiệp vụ yêu cầu.

## 9. Neo4j: datetime giữ instant, localdatetime không có zone

Neo4j cung cấp các temporal type như <code>date</code>, <code>time</code>, <code>datetime</code>, <code>localtime</code> và <code>localdatetime</code>.

~~~cypher
CREATE (e:OrderEvent {
    id: "evt-1001",
    occurredAt: datetime("2026-11-29T10:15:30.123456789+07:00"),
    sourceZoneId: "Asia/Ho_Chi_Minh"
})
~~~

<code>datetime</code> trong ví dụ chứa ngày giờ có offset và phần nano; <code>sourceZoneId</code> là metadata riêng để tái hiện vùng mà hệ thống nguồn sử dụng. <code>localdatetime</code> không có offset/zone và không thể chuyển thành instant duy nhất nếu không bổ sung quy tắc vùng.

### 9.1. Java với Neo4j Java Driver

~~~java
import org.neo4j.driver.Session;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.Map;

final class Neo4jEventTimeAdapter {
    private final Session session;

    Neo4jEventTimeAdapter(Session session) {
        this.session = session;
    }

    Instant saveAndRead(String id, Instant original) {
        ZonedDateTime value = original.atZone(ZoneOffset.UTC);

        ZonedDateTime readBack = session.executeWrite(tx -> {
            var result = tx.run(
                "MERGE (e:OrderEvent {id: $id}) " +
                "SET e.occurredAt = $occurredAt " +
                "RETURN e.occurredAt AS occurredAt",
                Map.of("id", id, "occurredAt", value));
            return result.single().get("occurredAt")
                    .asZonedDateTime();
        });

        return readBack.toInstant();
    }
}
~~~

Adapter dùng <code>ZonedDateTime</code> UTC để bind thuộc tính Neo4j <code>datetime</code>. Với kiểu này có thể kiểm thử round-trip đủ nano giây mà không phải đi qua epoch milliseconds. Khi yêu cầu giữ tên vùng gốc, so sánh riêng zone ID, không chỉ <code>toInstant()</code>.

Managed transaction callback có thể được driver retry trong một số trường hợp. Chỉ nên đặt thao tác database an toàn bên trong callback; không gắn side effect bên ngoài như gửi email hoặc gọi thanh toán không có idempotency.

### 9.2. Truy vấn theo khoảng thời gian

~~~cypher
MATCH (e:OrderEvent)
WHERE e.occurredAt >= $startInclusive
  AND e.occurredAt < $endExclusive
RETURN e.id AS id, e.occurredAt AS occurredAt
ORDER BY occurredAt, id
LIMIT $limit
~~~

Các tham số start/end phải được bind đúng kiểu temporal, ví dụ <code>ZonedDateTime</code> UTC. Với tập dữ liệu lớn, xác minh index và execution plan. Không trộn <code>datetime</code> với <code>localdatetime</code> mà không định nghĩa rõ phép chuyển đổi.

## 10. API và JSON là một chặng của round-trip

Khi API trung gian serialize <code>Instant</code> sang JSON rồi một consumer khác lại parse, việc mất precision có thể xảy ra trước khi đến database.

### 10.1. Hợp đồng API đề xuất

~~~json
{
  "eventId": "evt-1001",
  "occurredAt": "2026-11-29T03:15:30.123456789Z",
  "sourceZoneId": "Asia/Ho_Chi_Minh",
  "businessDate": "2026-11-29"
}
~~~

Với chuỗi ISO-8601 có <code>Z</code>, <code>occurredAt</code> là một instant UTC; <code>sourceZoneId</code> giữ thông tin vùng gốc; <code>businessDate</code> là ngày lịch theo nghiệp vụ. Nếu gửi số epoch, đặt tên có đơn vị như <code>occurredAtEpochMillis</code>.

### 10.2. Jackson và Java Time module

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = new ObjectMapper()
        .registerModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
~~~

Cần dependency <code>jackson-datatype-jsr310</code> tương thích với phiên bản Jackson của dự án. Việc cấu hình serializer vẫn phải đi cùng test: đọc đầu vào có <code>Z</code> hay offset, round-trip giữ bao nhiêu chữ số phần giây và ứng dụng có tự chuyển qua default timezone hay không.

### 10.3. Cùng instant nhưng khác chuỗi

~~~text
2026-11-29T03:15:30Z
2026-11-29T10:15:30+07:00
2026-11-28T22:15:30-05:00
~~~

Ba giá trị đều biểu diễn cùng một instant. Không so sánh chuỗi nguyên bản để kiểm tra “cùng thời điểm”. Dùng <code>Instant</code> sau khi parse. Nếu ứng dụng cần giữ cách người dùng nhập ban đầu, lưu thêm offset, zone ID hoặc nguyên văn input theo quy tắc dữ liệu của hệ thống.

## 11. DST: có local time không tồn tại hoặc xuất hiện hai lần

Các vùng có giờ mùa hè có thể tạo ra thời điểm theo đồng hồ địa phương không hợp lệ hoặc mơ hồ. Ở <code>America/New_York</code> năm 2026:

- <code>2026-03-08T02:30</code> không tồn tại, vì đồng hồ nhảy từ 02:00 lên 03:00.
- <code>2026-11-01T01:30</code> xuất hiện hai lần khi đồng hồ lùi từ 02:00 về 01:00.

~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

ZoneId zone = ZoneId.of("America/New_York");

LocalDateTime gap = LocalDateTime.of(2026, 3, 8, 2, 30);
List<ZoneOffset> gapOffsets =
        zone.getRules().getValidOffsets(gap);
System.out.println(gapOffsets.size()); // 0

LocalDateTime overlap = LocalDateTime.of(2026, 11, 1, 1, 30);
List<ZoneOffset> overlapOffsets =
        zone.getRules().getValidOffsets(overlap);
System.out.println(overlapOffsets.size()); // 2
~~~

Một lịch họp “01:30 ngày 01/11 tại New York” cần lựa chọn lần thứ nhất hay thứ hai; một lịch “02:30 ngày 08/03” cần quy tắc xử lý giờ không tồn tại. Mặc định của <code>LocalDateTime.atZone()</code> không tự thay thế cho quyết định nghiệp vụ.

### 11.1. Lịch lặp theo vùng khác Duration 24 giờ

Lịch “09:00 mỗi ngày ở New York” nên giữ <code>LocalTime</code> + <code>ZoneId</code> + quy tắc lặp. Không tính lần chạy tiếp theo bằng cách luôn cộng <code>Duration.ofHours(24)</code> vào instant trước đó, vì ngày chuyển DST có thể dài 23 hoặc 25 giờ. Nếu múi giờ thay đổi do chính sách quốc gia, quy tắc tương lai có thể được cập nhật trong timezone database.

## 12. Tính khoảng ngày nghiệp vụ trong UTC

Người dùng hỏi “sự kiện ngày 29/11 tại Việt Nam” không có nghĩa ngày 29/11 theo UTC. Tính khoảng thời gian chính xác:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

LocalDate businessDate = LocalDate.of(2026, 11, 29);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant startInclusive =
        businessDate.atStartOfDay(zone).toInstant();
Instant endExclusive =
        businessDate.plusDays(1).atStartOfDay(zone).toInstant();

System.out.println(startInclusive);
// 2026-11-28T17:00:00Z
System.out.println(endExclusive);
// 2026-11-29T17:00:00Z
~~~

Truy vấn dùng:

~~~text
occurredAt >= startInclusive
AND occurredAt < endExclusive
~~~

Khoảng nửa mở tránh đếm trùng sự kiện nằm đúng 00:00 của ngày tiếp theo. Với vùng có DST, **không** mặc định <code>endExclusive = startInclusive + 24 hours</code>; ngày 08/03/2026 ở New York dài 23 giờ, còn ngày 01/11/2026 dài 25 giờ.

### 12.1. Ứng dụng với từng datastore

| Datastore | Hướng xử lý | Lưu ý |
|---|---|---|
| MongoDB | <code>$gte</code>/<code>$lt</code> trên BSON Date | Giới hạn milli giây; index cho filter/sort |
| Redis | Filter timestamp lưu trong value hoặc score sorted set | Key TTL không phải bộ lọc ngày |
| Cassandra | Query partition/bucket liên quan rồi filter clustering | Một ngày địa phương có thể giao hai partition ngày UTC |
| Neo4j | Truy vấn <code>datetime</code> bằng start/end bind kiểu temporal | Giữ cùng timeline; không nhầm localdatetime |

Nếu Cassandra partition theo <code>day_utc</code>, một ngày ở Việt Nam sẽ cắt qua hai ngày UTC. Ứng dụng phải query cả hai partition và gộp đúng thứ tự, hoặc thiết kế read model theo <code>businessDate</code> nếu workload đủ lớn để biện minh.

## 13. Timestamp không tự cung cấp thứ tự nhân quả

Hai sự kiện có thể xảy ra trong cùng milli giây. Một sự kiện sinh trước có thể tới service sau; hai node có thể có clock skew. Vì thế <code>ORDER BY occurredAt</code> không tự bảo đảm thứ tự phát sinh toàn cục.

Các cơ chế bổ sung tùy yêu cầu:

1. **Sequence/version theo aggregate**, chẳng hạn version của một đơn tăng từ 1 lên 2.
2. **ID làm tie-breaker** để phân trang ổn định khi timestamp trùng, nhưng không giả định ID bất kỳ phản ánh thứ tự xảy ra.
3. **Offset/position của event log** nếu hệ thống phát sự kiện có bảo đảm thứ tự tương ứng.
4. **Logical clock hoặc giao thức đồng bộ** nếu cần suy ra quan hệ nhân quả.
5. **Giám sát clock skew** để phát hiện nguồn dữ liệu không đáng tin cậy.

Với Cassandra, timestamp milli kết hợp <code>event_id</code> giúp tránh trùng primary key. Với MongoDB và Neo4j, ORDER BY có thể kết hợp <code>occurredAt, id</code> để kết quả ổn định. Đây là thứ tự kỹ thuật để truy vấn, không tự chứng minh “sự kiện A xảy ra trước B” trong thế giới thực.

## 14. expiresAt và TTL là hai hợp đồng khác nhau

Ví dụ mã xác nhận chỉ có hiệu lực đến <code>expiresAt</code>. Ba mốc cần phân biệt:

1. **Hết hiệu lực nghiệp vụ:** từ lúc nào không được chấp nhận?
2. **Không còn xuất hiện trong truy vấn:** truy vấn đã filter đúng chưa?
3. **Xóa vật lý:** dữ liệu được TTL/cleanup dọn khi nào?

| Datastore | Cơ chế dọn | Giới hạn |
|---|---|---|
| MongoDB | TTL index và tiến trình xóa nền | Không được giả định xóa chính xác tại mili giây hết hạn |
| Redis | Key expiration, có thể eviction theo chính sách bộ nhớ | Cache miss không chứng minh nghiệp vụ chưa từng xảy ra |
| Cassandra | TTL tính theo giây; tombstone và compaction | Cleanup vật lý có thể diễn ra sau khi hết TTL |
| Neo4j | Job/query cleanup hoặc giải pháp phù hợp hệ thống | Không mặc định có TTL tự động cho mọi node/relationship |

Logic nghiệp vụ phải kiểm tra rõ ràng:

~~~java
import java.time.Clock;
import java.time.Instant;

boolean isExpired(Instant expiresAt, Clock clock) {
    return !Instant.now(clock).isBefore(expiresAt);
}
~~~

Ở thời điểm <code>now >= expiresAt</code> phải từ chối theo hợp đồng nghiệp vụ, dù bản ghi chưa được dọn. Dùng TTL để quản lý retention/tài nguyên, dùng <code>expiresAt</code> để đánh giá hiệu lực.

Nếu yêu cầu “hết hạn lúc cuối ngày địa phương”, hãy chuyển <code>LocalDate</code> + <code>ZoneId</code> thành instant kết thúc ngày. Nếu yêu cầu “sống thêm 30 phút”, hãy dùng <code>Duration</code>; không cộng ngày giờ địa phương một cách mơ hồ.

## 15. Migration dữ liệu thời gian cũ

| Dữ liệu cũ | Nguy cơ | Cách xử lý |
|---|---|---|
| <code>"2026-11-29 10:15:30"</code> không offset | Không biết là UTC hay giờ địa phương | Xác minh nguồn/timezone trước khi chuyển |
| Epoch số không có đơn vị | Nhầm giây và milli giây | Tìm schema/tài liệu producer và test mẫu |
| BSON Date chuyển thành LocalDateTime | Có thể tái diễn giải theo default timezone | Chuyển thành Instant trước |
| Timestamp milli được đổi sang nano | Không thể phục hồi precision đã mất | Đánh dấu precision nguồn; không thêm “độ chính xác giả” |
| Lịch lặp chỉ còn instant UTC | Mất ý định giờ địa phương/zone | Tìm metadata nguồn hoặc xử lý trường hợp không chắc chắn |
| Trường <code>expiresAt</code> và TTL trộn nghĩa | Làm thay đổi quy tắc hiệu lực | Phân tách hiệu lực và retention |

Quy trình migration:

1. Kiểm kê kiểu, đơn vị, độ chính xác và vùng thời gian của producer cũ.
2. Xác minh các mẫu quanh thời điểm chuyển ngày, DST, trước năm 1970 và ngày nhuận.
3. Viết hàm chuyển đổi thuần và test cho invalid/ambiguous input; không tự gán UTC nếu nguồn thiếu thông tin.
4. Thêm schema mới tương thích, backfill theo batch có thể resume.
5. Đối chiếu round-trip, thống kê dữ liệu theo khoảng thời gian và kiểm tra các edge case.
6. Chuyển write/read path có giám sát; giữ khả năng rollback nếu định dạng mới chưa được mọi consumer hỗ trợ.

Nếu không xác định chắc timezone nguồn, trạng thái “không rõ” thường chính xác hơn việc tạo ra một instant giả có vẻ đáng tin.

## 16. Unit test và integration test round-trip

### 16.1. Kiểm thử chuyển đổi epoch millis

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import org.junit.jupiter.api.Test;

class InstantRoundTripTest {
    @Test
    void epochMillisLosesSubMillisecondPrecision() {
        Instant original = Instant.parse(
                "2026-11-29T03:15:30.123456789Z");
        Instant restored =
                Instant.ofEpochMilli(original.toEpochMilli());

        assertEquals(
                original.truncatedTo(ChronoUnit.MILLIS),
                restored);
    }

    @Test
    void isoStringRetainsNanoseconds() {
        Instant original = Instant.parse(
                "2026-11-29T03:15:30.123456789Z");

        assertEquals(original, Instant.parse(original.toString()));
    }
}
~~~

Đây chỉ là test Java, chưa chứng minh việc persist/deserialize của driver. Cần chạy cùng testcase với datastore thật để xác minh BSON/CQL/Redis codec/Neo4j temporal.

### 16.2. Kiểm thử ngày nghiệp vụ

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import org.junit.jupiter.api.Test;

class BusinessDateTest {
    @Test
    void eventAtUtcEveningIsNextDayInVietnam() {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T17:15:30Z"),
                ZoneId.of("UTC"));

        LocalDate businessDate = Instant.now(clock)
                .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
                .toLocalDate();

        assertEquals(LocalDate.of(2026, 11, 29), businessDate);
    }
}
~~~

### 16.3. Ma trận test theo datastore

| Test | MongoDB | Redis | Cassandra | Neo4j |
|---|---|---|---|---|
| Ghi <code>.123456789</code> | Mong đợi <code>.123</code> với BSON Date | ISO string có thể giữ đủ nano | <code>timestamp</code> còn <code>.123</code> | <code>datetime</code> có thể giữ nano |
| Cùng instant nhưng khác offset | Đối chiếu epoch milliseconds | Chuẩn hóa <code>Instant</code> từ codec | Đối chiếu milli UTC | So <code>toInstant()</code> |
| Ranh giới ngày nghiệp vụ | <code>$gte/$lt</code> đúng | Query theo timestamp/score đúng đơn vị | Query bucket UTC liên quan | Bind temporal start/end |
| Hai sự kiện cùng milli | Thêm ID phụ cho sort | Member/tie-breaker rõ | Clustering thêm event ID | ORDER BY thêm ID |
| TTL và expiresAt | Không tin TTL xóa tức thời | Không tin key tồn tại là còn hiệu lực | TTL giây và tombstone | Cleanup riêng |
| Dữ liệu sai format | Mapping fail rõ | Parse fail rõ | Type/bind fail rõ | Temporal type mismatch fail rõ |

Các case bổ sung: epoch 0, trước 1970, ngày nhuận, nano khác 0, ngày có 23/25 giờ, local time bị DST bỏ qua/lặp lại, serialization qua JSON và clock skew. Nên dùng Testcontainers hoặc môi trường tích hợp tương đương để chạy database thật, đồng thời ghi lại phiên bản driver/server và cấu hình timezone của hệ thống.

**Bằng chứng round-trip** cần gồm: input Java, representation lưu, representation đọc ra, độ chính xác được kỳ vọng, zone ID được giữ/mất và kết quả assertion. Chỉ log “insert success” không chứng minh dữ liệu thời gian đúng.

## 17. Bài thực hành tổng hợp: Order Timeline Service

Dịch vụ Java nhận sự kiện đơn hàng, ghi nguồn chính vào MongoDB, cache view bằng Redis, chiếu hoạt động theo ngày vào Cassandra và ghi quan hệ sự kiện bằng Neo4j.

Hợp đồng chung:

~~~text
eventId          String/UUID  — ID duy nhất
orderId          String       — đơn hàng
occurredAt       Instant      — mốc sự kiện trên timeline UTC
receivedAt       Instant      — lúc service nhận
sourceZoneId     IANA ZoneId  — vùng của nguồn (nếu có)
businessDate     LocalDate    — ngày nghiệp vụ tại vùng đã chọn
sequenceNumber   long         — thứ tự theo một aggregate, nếu cần
expiresAt        Instant      — mốc hết hiệu lực, nếu có
~~~

| Nơi lưu | Biểu diễn đề xuất | Quy tắc round-trip |
|---|---|---|
| MongoDB chính | BSON Date + sourceZoneId | Mất nano dưới milli, phải ghi rõ |
| Redis cache | ISO UTC string + TTL riêng | Giữ nano nếu codec không cắt chuỗi |
| Cassandra projection | CQL timestamp, partition day_utc và event_id | Milli, ID tránh trùng khóa |
| Neo4j relation/event | datetime + metadata vùng nếu cần | So Instant và kiểm tra riêng zone |

### Yêu cầu thực hành

1. Tạo <code>Instant.parse("2026-11-29T03:15:30.123456789Z")</code> trong Java.
2. Ghi và đọc MongoDB BSON Date: so với <code>.123Z</code>.
3. Ghi và đọc Redis ISO string: so với instant đầy đủ nano.
4. Ghi và đọc Cassandra <code>timestamp</code>: so với giá trị milli và kiểm tra tie-breaker event ID.
5. Ghi và đọc Neo4j <code>datetime</code>: so sánh <code>toInstant()</code>, nếu lưu zone thì kiểm tra zone riêng.
6. Tính biên ngày 29/11/2026 tại Việt Nam: <code>[2026-11-28T17:00:00Z, 2026-11-29T17:00:00Z)</code>.
7. Tính độ dài ngày ở New York khi chuyển DST, xác nhận có ngày dài 23/25 giờ.
8. Tạo bản ghi với <code>expiresAt</code> đã qua nhưng chưa bị dọn; API phải đánh giá nó là hết hiệu lực.
9. Viết ADR ngắn nêu unit, precision, timezone và cách migration/đối soát dữ liệu.

Tiêu chí đạt là các phép thử được chạy qua driver thật, có bằng chứng so sánh giá trị trước/sau, không nhầm local time với instant và không dùng TTL làm điều kiện xác định dữ liệu còn hiệu lực.

## 18. Những sai lầm cần tự phát hiện

| Dấu hiệu | Nguyên nhân | Cách sửa |
|---|---|---|
| Hai server parse cùng local datetime thành hai instant khác nhau | Dùng default timezone | Bắt buộc offset/zone từ nguồn |
| BSON Date mất 456789 nanoseconds | BSON Date chỉ có milli | Chấp nhận/công bố loss hoặc lưu thêm representation |
| Cassandra timestamp không giữ nano | CQL timestamp là milli | Chuẩn hóa và test theo precision |
| Redis score làm mất epoch nanos | Score double không giữ đủ số nguyên lớn | Dùng epoch millis hoặc representation khác |
| Neo4j localdatetime không chuyển được thành instant | Thiếu vùng hoặc offset | Dùng datetime hoặc bổ sung zone rõ ràng |
| Ngày nghiệp vụ sai khi người dùng ở múi giờ khác | Lọc theo ngày UTC | Tính start/end bằng LocalDate + ZoneId |
| Lịch hàng ngày lệch khi DST | Cộng cố định 24 giờ | Lưu local schedule, tính lần chạy theo zone |
| Các sự kiện cùng mili giây không ổn định thứ tự | Chỉ sắp theo timestamp | Thêm event ID hoặc sequence |
| Token vẫn được chấp nhận sau expiresAt | Trông chờ cleanup nền | Kiểm tra expiresAt trong nghiệp vụ |
| Migration gán UTC cho chuỗi không offset | Suy đoán sai zone nguồn | Xác minh hoặc đánh dấu không biết |
| Sau JSON trung gian mất precision | Serializer/mapping đổi sang số hoặc Date | Test toàn đường đi qua codec và API |

## 19. Câu hỏi tự đánh giá

1. <code>Instant</code> có lưu tên vùng <code>Asia/Ho_Chi_Minh</code> không? Muốn tái hiện vùng người dùng chọn phải làm gì?
2. Hai chuỗi <code>10:15+07:00</code> và <code>03:15Z</code> cùng ngày có thể biểu diễn cùng instant ra sao?
3. Vì sao MongoDB BSON Date và Cassandra timestamp thường làm mất phần nano dưới milli giây?
4. Tại sao Redis có thể giữ đủ nano trong string nhưng sorted set score có thể làm mất precision?
5. <code>Neo4j datetime</code> khác <code>localdatetime</code> ở ngữ nghĩa instant như thế nào?
6. Vì sao <code>2026-11-01T01:30</code> tại New York là một giờ địa phương mơ hồ?
7. Làm sao tính khoảng UTC cho ngày 29/11 tại Việt Nam mà không giả định ngày UTC là cùng ngày?
8. Vì sao một ngày địa phương ở vùng có DST có thể dài 23 hoặc 25 giờ?
9. Một timestamp có thể thay thế version/sequence number để bảo đảm thứ tự nhân quả không?
10. Vì sao bản ghi còn tồn tại trong database chưa chứng minh chưa hết hiệu lực theo <code>expiresAt</code>?
11. Làm thế nào kiểm thử round-trip trước/sau một bước serialize JSON?
12. Khi dữ liệu cũ thiếu zone, có nên mặc định coi nó là UTC không?

**Kết quả mong đợi:** mỗi field thời gian được thiết kế với **ý nghĩa**, **đơn vị**, **precision**, **zone/offset**, **quy tắc query** và **kỳ vọng đọc lại** được viết rõ. Với MongoDB, Redis, Cassandra và Neo4j, người học biết tính chất thời gian nào được giữ hoặc mất, rồi chứng minh bằng các phép thử round-trip có dữ liệu thực.
