# Binding tham số, ánh xạ kiểu và quản lý câu lệnh chuẩn bị

## 1. Vì sao binding và prepared statement là nền tảng của Java Cassandra?

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java truy cập nhiều mô hình NoSQL: MongoDB cho document, Redis cho key-value, Cassandra cho wide-column và Neo4j cho graph. Ở chương **Java và Cassandra**, chủ đề này tập trung vào **binding tham số, ánh xạ kiểu và quản lý câu lệnh chuẩn bị** khi ứng dụng dùng Apache Cassandra Java Driver.

Giả sử Order Service nhận một sự kiện:

~~~text
tenantId   = tenant-a
customerId = cust-01
month      = 202611
occurredAt = 2026-11-29T08:30:00Z
eventId    = 7b69022e-8f5b-4b64-b4e6-19248df672c9
eventType  = ORDER_CREATED
orderId    = ord-102
~~~

Ứng dụng cần ghi sự kiện vào Cassandra rồi lấy 30 sự kiện mới nhất của khách trong tháng. Nếu mã Java nối các giá trị thành chuỗi CQL, nó dễ sai dấu nháy, sai kiểu UUID/timestamp, gây injection hoặc làm tăng lượng công việc prepare/parse. Nếu mỗi request tạo một <code>CqlSession</code> hay prepare statement mới vô tội vạ, kết nối và metadata có thể gây áp lực không cần thiết lên driver/server.

Hướng đúng là:

1. Thiết kế bảng theo **partition key và clustering key** phù hợp truy vấn.
2. Dùng một <code>CqlSession</code> có vòng đời do ứng dụng quản lý.
3. **Prepare** câu CQL có bind markers, thông thường ở bước khởi tạo/repository initialization.
4. Mỗi request tạo một **BoundStatement** mới với dữ liệu được kiểm tra và đúng kiểu.
5. Thực thi theo consistency level, timeout và idempotence policy đã chọn.
6. Đọc <code>Row</code> với getter đúng kiểu; xử lý null, timeout, paging và retry.
7. Tái sử dụng <code>PreparedStatement</code>, không dùng chung state mutable của builder giữa các thread.

### Mục tiêu học tập

Sau bài, người học có thể:

- Phân biệt <code>SimpleStatement</code>, <code>PreparedStatement</code>, <code>BoundStatement</code> và <code>BoundStatementBuilder</code>.
- Dùng bind markers **theo vị trí** và **theo tên** với những giới hạn của CQL.
- Ánh xạ đúng <code>text</code>, <code>int</code>, <code>bigint</code>, <code>timestamp</code>, <code>date</code>, <code>time</code>, <code>uuid</code>, <code>timeuuid</code>, <code>decimal</code>, <code>varint</code>, <code>blob</code>, collections, UDT và tuple.
- Giải thích <code>null</code>, <code>UNSET</code> và giá trị thực đối với INSERT/UPDATE.
- Đảm bảo bind đầy đủ partition key để driver có thể tính routing key.
- Quản lý cache/reprepare prepared statements và thay đổi schema.
- Sử dụng đúng <code>CqlSession</code> và prepared statements trong Spring singleton.
- Tránh replay không an toàn với counter, TTL, list operations và timeout không xác định.
- Kiểm thử Cassandra thật để xác minh data type, schema, routing và concurrency.

## 2. Các tầng trong một truy vấn Cassandra từ Java

~~~mermaid
flowchart LR
    A["Application command / event"] --> B["Validate dữ liệu"]
    B --> C["PreparedStatement dùng lại"]
    C --> D["Bind values → BoundStatement"]
    D --> E["CqlSession"]
    E --> F["Driver codec + routing"]
    F --> G["Coordinator / Cassandra replicas"]
    G --> H["ResultSet / Row"]
    H --> I["Map sang domain DTO"]
~~~

Bốn đối tượng cốt lõi:

| Đối tượng | Ý nghĩa | Khi tạo / dùng |
|---|---|---|
| <code>CqlSession</code> | Quản lý kết nối, metadata, topology, execution | Một instance có vòng đời dài, thường Spring bean |
| <code>PreparedStatement</code> | CQL đã chuẩn bị, metadata bind variables và result columns | Tạo cho mỗi query shape, tái sử dụng |
| <code>BoundStatement</code> | Prepared query gắn giá trị cụ thể và execution options | Tạo mỗi lần gọi |
| <code>BoundStatementBuilder</code> | Builder sửa giá trị/options trước khi build | Dùng cục bộ trong một request/thread |

Một <code>PreparedStatement</code> **không chứa sẵn dữ liệu của từng request**. Nó mô tả statement và metadata từ server; bound statement mới mang dữ liệu của một lần thực thi. Tính chất này giúp tránh trộn ID của request A vào request B khi service nhiều thread.

### 2.1. Prepare khác execute

~~~mermaid
sequenceDiagram
    participant Repo as Java Repository
    participant Driver as CqlSession/Driver
    participant Cass as Cassandra

    Repo->>Driver: prepare(CQL có bind markers)
    Driver->>Cass: PREPARE nếu cần
    Cass-->>Driver: prepared ID + metadata
    Driver-->>Repo: PreparedStatement
    loop Mỗi request
        Repo->>Driver: bind(values)
        Repo->>Driver: execute(BoundStatement)
        Driver->>Cass: EXECUTE prepared ID + encoded values
        Cass-->>Driver: Result rows / write result
        Driver-->>Repo: ResultSet / Row
    end
~~~

Sơ đồ giản lược: driver có cache và có thể prepare trên những node cần thiết, đồng thời có cơ chế reprepare nếu server quên statement. Không khẳng định mỗi lần khởi tạo <code>PreparedStatement</code> luôn đi qua đúng một network round trip, hay prepared statement vĩnh viễn có hiệu lực trên mọi node.

### 2.2. Prepared không sửa được truy vấn sai mô hình dữ liệu

Một query <code>WHERE event_type = ?</code> thiếu partition key trên bảng partitioned theo tenant/customer/month vẫn có thể bị Cassandra từ chối hoặc kém hiệu quả. Bind markers tránh trộn values vào cú pháp CQL, **không biến full scan thành partition-local lookup**. Thiết kế access pattern vẫn là điều kiện tiên quyết.

## 3. Schema ví dụ dùng xuyên suốt

Một keyspace minh họa có replication theo datacenter:

~~~sql
CREATE KEYSPACE IF NOT EXISTS activity_app
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3
}
AND durable_writes = true;
~~~

Đây là **schema minh họa cho DC tên dc1 có RF=3**. Không chạy trên cluster một node rồi mong CL <code>LOCAL_QUORUM</code> có tính khả dụng tương đương production. Nếu tên DC khác, phải thay bằng tên thật từ cluster; số replica và topology phải khớp môi trường.

Bảng lịch sử:

~~~sql
CREATE TABLE IF NOT EXISTS activity_app.activities_by_customer_month (
    tenant_id text,
    customer_id text,
    bucket_yyyymm int,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    order_id text,
    payload_json text,
    total_cents bigint,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_yyyymm),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
~~~

Ý nghĩa:

- <code>(tenant_id,customer_id,bucket_yyyymm)</code> là composite partition key, phải bind đúng các thành phần để truy vấn một partition hiệu quả.
- <code>occurred_at</code> và <code>event_id</code> là clustering columns, xác định identity và thứ tự row trong partition.
- Các field còn lại là regular columns; chúng không trở thành key query tự động.
- Một INSERT cùng toàn bộ primary key có ngữ nghĩa upsert/ghi đè cells theo timestamp conflict rules; không có hai row độc lập cùng primary key.

### 3.1. Các câu CQL sẽ prepare

INSERT:

~~~sql
INSERT INTO activity_app.activities_by_customer_month
  (tenant_id, customer_id, bucket_yyyymm,
   occurred_at, event_id, event_type, order_id,
   payload_json, total_cents)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
~~~

SELECT:

~~~sql
SELECT occurred_at, event_id, event_type, order_id, total_cents
FROM activity_app.activities_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND bucket_yyyymm = ?
LIMIT ?;
~~~

UPDATE một field:

~~~sql
UPDATE activity_app.activities_by_customer_month
SET payload_json = ?
WHERE tenant_id = ?
  AND customer_id = ?
  AND bucket_yyyymm = ?
  AND occurred_at = ?
  AND event_id = ?;
~~~

Nhìn cả ba statement: **cú pháp CQL ổn định, giá trị thay đổi qua binding**, không qua việc nối string.

### 3.2. Hai điều dễ nhầm từ PRIMARY KEY

Ví dụ <code>PRIMARY KEY (tenant_id, customer_id, occurred_at)</code> có partition key là **tenant_id duy nhất**. Muốn partition key gồm tenant và customer phải viết <code>PRIMARY KEY ((tenant_id, customer_id), occurred_at)</code>. Dấu ngoặc thay đổi placement, không chỉ thay hình thức cú pháp.

Một event xảy ra cùng timestamp với event khác vẫn cần <code>event_id</code> phân biệt hai row. <code>timestamp</code> có độ chính xác mili giây và dữ liệu thực có thể trùng thời gian; không dùng timestamp như định danh duy nhất nếu nguồn không bảo đảm.

## 4. Khởi tạo CqlSession và lifecycle

Java Driver 4.x có các API thuộc namespace <code>com.datastax.oss.driver.api</code>. Artifact Maven minh họa:

~~~xml
<dependency>
    <groupId>com.datastax.oss</groupId>
    <artifactId>java-driver-core</artifactId>
    <version>4.17.0</version>
</dependency>
~~~

Phiên bản **chỉ minh họa nhánh Driver 4.x**, không xác nhận là mới nhất hay phù hợp mọi deployment. Kiểm tra compatibility với Cassandra server, JDK, SSL/auth và dependency management của dự án.

### 4.1. Session dùng cho ứng dụng đồng bộ

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

public class CassandraBootstrap {
    public static void main(String[] args) {
        try (CqlSession session = CqlSession.builder()
                .addContactPoint(
                    new InetSocketAddress("127.0.0.1", 9042))
                .withLocalDatacenter("dc1")
                .withKeyspace("activity_app")
                .build()) {

            System.out.println(
                session.getMetadata().getKeyspaces().keySet());
        }
    }
}
~~~

<code>CqlSession</code> có thể được dùng chung từ nhiều thread theo thiết kế Driver 4.x. Nó nắm connection pools/topology và metadata; tạo một session mỗi HTTP request làm tăng kết nối, handshake và chi phí không cần thiết.

Trong production, externalize contact points, local DC, SSL, auth provider và settings. Dùng <code>withLocalDatacenter</code> đúng tên DC Cassandra; sai DC có thể dẫn tới driver không có node đủ điều kiện để gửi request.

### 4.2. Spring bean để quản lý đóng tài nguyên

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.net.InetSocketAddress;

@Configuration
public class CassandraClientConfig {

    @Bean(destroyMethod = "close")
    CqlSession cqlSession() {
        return CqlSession.builder()
                .addContactPoint(
                    new InetSocketAddress("127.0.0.1", 9042))
                .withLocalDatacenter("dc1")
                .withKeyspace("activity_app")
                .build();
    }
}
~~~

Host và port chỉ dành cho demo. Nếu dùng Spring Boot/Spring Data Cassandra auto-configuration, cân nhắc dùng **session do framework tạo**, tránh cấu hình thêm session thứ hai không chủ đích. Repository không đóng session sau mỗi <code>execute</code>; Spring gọi <code>close</code> khi application context dừng.

### 4.3. Spring singleton không có nghĩa mọi builder đều thread-safe

Bean repository có thể chứa các trường <code>final PreparedStatement</code>. Mỗi request lấy từ chúng một <code>BoundStatement</code> riêng. Nhưng không nên giữ **một <code>BoundStatementBuilder</code> mutable** ở field rồi cho các request cùng thay bind values.

## 5. Prepare câu CQL một lần, bind nhiều lần

~~~java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

PreparedStatement insertActivity = session.prepare(
    "INSERT INTO activity_app.activities_by_customer_month " +
    "(tenant_id, customer_id, bucket_yyyymm, occurred_at, " +
    "event_id, event_type, order_id, payload_json, total_cents) " +
    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)");
~~~

<code>prepare()</code> làm server/driver biết statement và thông tin bind markers. Điều đó cho phép driver encode values đúng CQL types và tính routing key khi có đầy đủ thông tin cần thiết.

### 5.1. Vì sao không nối string?

Sai:

~~~java
// ANTI-PATTERN: không làm vậy với dữ liệu người dùng.
String cql = "SELECT * FROM activity_app.activities_by_customer_month "
        + "WHERE customer_id = '" + userSuppliedCustomerId + "'";
session.execute(cql);
~~~

Các vấn đề:

- Dữ liệu người dùng làm thay đổi cú pháp CQL: lỗi escaping/injection.
- Query còn thiếu tenant và bucket để định vị partition.
- UUID/timestamp/string có kiểu và định dạng khác nhau.
- Query text thay đổi theo input, giảm khả năng tái sử dụng prepared metadata.
- Khó phân loại/hạn chế query shape và gắn metrics.

Đúng: dùng statement có <code>?</code> hoặc named markers, bind giá trị đúng type và giữ tên bảng/cột cố định trong code.

### 5.2. Prepare theo *query shape*, không theo mỗi parameter value

Các request khác nhau:

~~~text
tenant-a / cust-01 / 202611
tenant-a / cust-02 / 202611
tenant-b / cust-01 / 202610
~~~

đều có thể dùng **cùng PreparedStatement** nếu CQL text và metadata tương ứng giống nhau, chỉ khác BoundStatement values.

Một cách phổ biến:

~~~java
final class ActivityStatements {
    final PreparedStatement insert;
    final PreparedStatement recent;

    ActivityStatements(CqlSession session) {
        insert = session.prepare(
            "INSERT INTO activity_app.activities_by_customer_month "
          + "(tenant_id, customer_id, bucket_yyyymm, occurred_at, "
          + "event_id, event_type, order_id, payload_json, total_cents) "
          + "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)");

        recent = session.prepare(
            "SELECT occurred_at, event_id, event_type, order_id, total_cents "
          + "FROM activity_app.activities_by_customer_month "
          + "WHERE tenant_id = ? AND customer_id = ? "
          + "AND bucket_yyyymm = ? LIMIT ?");
    }
}
~~~

Trong Spring có thể tạo lớp này như bean singleton, xây sau khi <code>CqlSession</code> sẵn sàng. Việc prepare có thể fail nếu schema chưa tồn tại, thiếu quyền, node unavailable hoặc CQL không hợp lệ; startup/migration cần chiến lược phù hợp.

### 5.3. Prepared metadata có thể thay đổi theo schema

Sau ALTER TABLE, thay đổi keyspace/table hoặc kiểu cột, metadata của một prepared statement có thể không còn hợp lệ. Driver có cơ chế xử lý prepared trên node và reprepare khi cần, nhưng không có nghĩa ứng dụng được **đổi một cột từ text sang uuid** mà vẫn bind String như cũ và hy vọng hoàn toàn tự sửa. Cần migration có kiểm soát, compatibility tests và deploy strategy.

## 6. Binding theo vị trí: dùng đúng thứ tự và kiểu

Với INSERT chín markers ở phần trước:

~~~java
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import java.time.Instant;
import java.util.UUID;

BoundStatement write = insertActivity.bind(
        "tenant-a",                              // 0: tenant_id text
        "cust-01",                               // 1: customer_id text
        202611,                                  // 2: bucket int
        Instant.parse("2026-11-29T08:30:00Z"),  // 3: timestamp
        UUID.fromString(
            "7b69022e-8f5b-4b64-b4e6-19248df672c9"), // 4: uuid
        "ORDER_CREATED",                         // 5: event_type
        "ord-102",                               // 6: order_id
        "{\"source\":\"orders\"}",              // 7: payload text
        259000L)                                 // 8: total_cents bigint
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

session.execute(write);
~~~

Giá trị được cung cấp theo **vị trí của bind markers trong CQL**, không theo vị trí của cột trong schema. Nếu đảo <code>tenant_id</code> và <code>customer_id</code> vì cả hai đều là String, driver có thể không phát hiện lỗi kiểu, nhưng dữ liệu bị ghi vào logical partition sai.

### 6.1. Sự nguy hiểm của hai parameter cùng kiểu

~~~java
// Sai logic: cả hai là String nên có thể không phát hiện bởi codec.
insertActivity.bind(customerId, tenantId, bucket, ...);
~~~

Điều này có thể gây leak tenant và làm dữ liệu bị phân mảnh theo key sai. Các biện pháp:

- Đặt parameter names rõ.
- Dùng domain value objects/validator trước binding.
- Dùng named markers khi query dài để giảm nguy cơ hoán vị.
- Tạo integration test xem row trong đúng partition bằng SELECT đủ key.
- Không chỉ test “execute thành công”.

### 6.2. Bind dữ liệu không đảm bảo đủ partition-key fields

Một statement thiếu WHERE đúng partition key dù có prepared markers vẫn không trở thành token-aware query hiệu quả. Phải thiết kế CQL đúng từ đầu; driver có thể tạo routing key khi statement có đủ bind values cho các thành phần partition key và metadata cần thiết.

### 6.3. Có phải dùng bind cho tất cả giá trị động?

Với giá trị điều kiện, khóa, timestamp, LIMIT tương thích, **nên dùng bind marker**. Nhưng không thể bind marker thay cho **tên table, tên cột hoặc keyword CQL** theo cách giá trị bình thường. Nếu ứng dụng hỗ trợ chọn table/cột động, whitelist các identifier được cho phép, không nối dữ liệu tùy ý.

## 7. Binding theo tên: giảm hoán vị tham số

CQL prepared statement hỗ trợ **named bind markers** với cú pháp phù hợp:

~~~sql
INSERT INTO activity_app.activities_by_customer_month
    (tenant_id, customer_id, bucket_yyyymm,
     occurred_at, event_id, event_type, order_id,
     payload_json, total_cents)
VALUES (
    :tenant, :customer, :bucket,
    :time, :event_id, :type, :order_id,
    :payload, :total
);
~~~

Tạo prepared statement:

~~~java
PreparedStatement namedInsert = session.prepare(
    "INSERT INTO activity_app.activities_by_customer_month "
  + "(tenant_id, customer_id, bucket_yyyymm, occurred_at, "
  + "event_id, event_type, order_id, payload_json, total_cents) "
  + "VALUES (:tenant, :customer, :bucket, :time, "
  + ":event_id, :type, :order_id, :payload, :total)");
~~~

Binding qua builder:

~~~java
import com.datastax.oss.driver.api.core.cql.BoundStatementBuilder;

BoundStatementBuilder builder =
        namedInsert.boundStatementBuilder();

BoundStatement namedWrite = builder
        .setString("tenant", "tenant-a")
        .setString("customer", "cust-01")
        .setInt("bucket", 202611)
        .setInstant("time", Instant.parse(
            "2026-11-29T08:30:00Z"))
        .setUuid("event_id", UUID.fromString(
            "7b69022e-8f5b-4b64-b4e6-19248df672c9"))
        .setString("type", "ORDER_CREATED")
        .setString("order_id", "ord-102")
        .setString("payload", "{\"source\":\"orders\"}")
        .setLong("total", 259000L)
        .setConsistencyLevel(
            DefaultConsistencyLevel.LOCAL_QUORUM)
        .build();

session.execute(namedWrite);
~~~

Named markers có lợi khi statement dài và nhiều values cùng type. Tuy nhiên:

- Tên marker là **tên placeholder**, không phải luôn là tên field CQL. Trong ví dụ <code>:tenant</code> biểu diễn field <code>tenant_id</code>.
- Marker name cần tuân quy tắc định danh CQL và API, bao gồm trường hợp trùng hoặc quoted identifiers.
- Không đặt tên marker tùy ý từ input người dùng.
- Có những giới hạn/ambiguity khi một marker name xuất hiện nhiều lần; hãy dùng tên duy nhất và test metadata.
- Một statement mới dùng named markers vẫn là query shape riêng; không generate tên marker khác cho mỗi request.

### 7.1. Khi nào dùng positional thay vì named?

Positional <code>bind(...)</code> ngắn gọn cho statement có ít markers, có cấu trúc dễ kiểm tra; named builder phù hợp với nhiều fields hoặc update phức tạp. Cả hai được server/driver xử lý theo CQL prepared statement, không có bảo đảm “named luôn nhanh hơn” hoặc “positional luôn ít chi phí”.

### 7.2. Bind theo index với getter/setter rõ type

Nếu không muốn dùng <code>bind(varargs)</code>, builder hỗ trợ setter theo vị trí:

~~~java
BoundStatement select = recentPrepared.boundStatementBuilder()
        .setString(0, "tenant-a")
        .setString(1, "cust-01")
        .setInt(2, 202611)
        .setInt(3, 30)
        .build();
~~~

Cách này giảm rủi ro codec không được nhận diện từ <code>Object...</code> trong những trường hợp phức tạp, nhưng vẫn có rủi ro **đảo index**. Dùng enum/constants cho index hoặc named markers để dễ review hơn.

## 8. Bảng ánh xạ CQL ↔ Java trong Driver 4.x

Các getter/setter và codec thực tế phụ thuộc built-in codec registry, phiên bản driver, kiểu cột và tùy biến codec. Bảng dưới mô tả các mapping thông dụng:

| CQL type | Java type tiêu biểu | API / chú ý |
|---|---|---|
| <code>ascii</code>, <code>text</code>, <code>varchar</code> | <code>String</code> | <code>setString</code>, <code>getString</code> |
| <code>boolean</code> | <code>Boolean</code>/<code>boolean</code> | <code>setBoolean</code>, <code>getBoolean</code>; kiểm tra null |
| <code>tinyint</code> | <code>Byte</code>/<code>byte</code> | <code>setByte</code>, <code>getByte</code> |
| <code>smallint</code> | <code>Short</code>/<code>short</code> | <code>setShort</code>, <code>getShort</code> |
| <code>int</code> | <code>Integer</code>/<code>int</code> | <code>setInt</code>, <code>getInt</code> |
| <code>bigint</code> | <code>Long</code>/<code>long</code> | <code>setLong</code>, <code>getLong</code> |
| <code>counter</code> | <code>Long</code>/<code>long</code> | Lệnh UPDATE counter có semantics riêng |
| <code>float</code> | <code>Float</code>/<code>float</code> | Số thực có sai số |
| <code>double</code> | <code>Double</code>/<code>double</code> | Không thích hợp tiền tệ chính xác |
| <code>decimal</code> | <code>BigDecimal</code> | <code>setBigDecimal</code>, <code>getBigDecimal</code> |
| <code>varint</code> | <code>BigInteger</code> | <code>setBigInteger</code>, <code>getBigInteger</code> |
| <code>timestamp</code> | <code>Instant</code> | <code>setInstant</code>, <code>getInstant</code>; precision mili giây |
| <code>date</code> | <code>LocalDate</code> | <code>setLocalDate</code>, <code>getLocalDate</code> |
| <code>time</code> | <code>LocalTime</code> | <code>setLocalTime</code>, <code>getLocalTime</code> |
| <code>uuid</code> | <code>UUID</code> | <code>setUuid</code>, <code>getUuid</code> |
| <code>timeuuid</code> | UUID theo version/time semantics hợp lệ | Không truyền UUID v4 cho cột timeuuid |
| <code>blob</code> | <code>ByteBuffer</code> | <code>setByteBuffer</code>, <code>getByteBuffer</code> |
| <code>inet</code> | <code>InetAddress</code> | <code>setInetAddress</code>, <code>getInetAddress</code> |
| <code>duration</code> | <code>CqlDuration</code> | Không tương đương <code>java.time.Duration</code> mọi trường hợp |
| <code>list&lt;T&gt;</code> | <code>List&lt;T&gt;</code> | Codec element type, <code>setList/getList</code> |
| <code>set&lt;T&gt;</code> | <code>Set&lt;T&gt;</code> | Codec element type, <code>setSet/getSet</code> |
| <code>map&lt;K,V&gt;</code> | <code>Map&lt;K,V&gt;</code> | <code>setMap/getMap</code> |
| UDT | <code>UdtValue</code> | CQL user-defined type schema phải có |
| Tuple | <code>TupleValue</code> | CQL tuple elements theo thứ tự |

### 8.1. Độ chính xác của thời gian

Ví dụ:

~~~java
Instant instant =
        Instant.parse("2026-11-29T08:30:00.123456789Z");

BoundStatement b = namedInsert.boundStatementBuilder()
        .setInstant("time", instant)
        // Các bind marker khác cũng phải được điền.
        .build();
~~~

CQL <code>timestamp</code> lưu thời điểm đến **mili giây**; phần nano còn lại không được bảo toàn đầy đủ trong round-trip. Nếu use case cần thứ tự tuyệt đối giữa các event cùng mili giây, thêm stable event ID hoặc timeuuid phù hợp vào clustering key, đừng mong timestamp nano là khóa duy nhất.

<code>date</code> là ngày lịch không có giờ, còn <code>time</code> biểu diễn thời gian trong ngày; không tự gán zone offset. Nếu nghiệp vụ phân bucket theo timezone địa phương, tính ranh giới với <code>ZoneId</code> rõ ràng trước khi bind.

### 8.2. Money: bigint cents hay decimal?

Ví dụ bảng hoạt động dùng <code>total_cents bigint</code>:

~~~java
long totalCents = 259_000L;

BoundStatement statement = namedInsert
        .boundStatementBuilder()
        .setLong("total", totalCents)
        // ... các marker khác ...
        .build();
~~~

Nếu nghiệp vụ cần số thập phân tùy độ chính xác, chọn CQL <code>decimal</code> với <code>BigDecimal</code> và định nghĩa scale/rounding. Không bind <code>double</code> vào cột decimal rồi kỳ vọng phép cộng tiền có độ chính xác tuyệt đối.

### 8.3. Blob và ByteBuffer

~~~java
import java.nio.ByteBuffer;

ByteBuffer value = ByteBuffer.wrap(new byte[] {1, 2, 3});
// Với cột blob và prepared statement phù hợp:
// builder.setByteBuffer("payload_blob", value);
~~~

<code>ByteBuffer</code> có position/limit và có thể chia sẻ vùng nhớ bên dưới. Không mutate/reuse backing array trước khi driver đã xử lý an toàn trong async operation, và tránh copy các blob khổng lồ nếu không cần. Cassandra không phải object storage để chứa file lớn tùy ý trong mỗi row.

## 9. NULL, UNSET và field không được cập nhật

Một trong các lỗi khó chẩn đoán nhất khi dùng prepared statements là nhầm **NULL** với **UNSET**.

Trong ngữ nghĩa CQL ghi thông dụng:

- **Giá trị thực:** ghi/cập nhật cell với giá trị được bind.
- **NULL:** trong INSERT/UPDATE, có thể mang ý nghĩa xóa cell/tạo tombstone theo semantics Cassandra, không tương đương “bỏ qua field”.
- **UNSET:** bỏ qua bind marker được chỉ định trong phép ghi phù hợp, để cột tương ứng không bị cập nhật; không tạo tombstone chỉ vì có marker không được gán.

Ví dụ bảng:

~~~sql
CREATE TABLE IF NOT EXISTS activity_app.customer_profiles (
    tenant_id text,
    customer_id text,
    display_name text,
    phone text,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id), customer_id)
);
~~~

UPDATE:

~~~sql
UPDATE activity_app.customer_profiles
SET display_name = ?, phone = ?
WHERE tenant_id = ? AND customer_id = ?;
~~~

### 9.1. Chỉ đổi tên, giữ nguyên phone

~~~java
PreparedStatement patchProfile = session.prepare(
    "UPDATE activity_app.customer_profiles "
  + "SET display_name = ?, phone = ? "
  + "WHERE tenant_id = ? AND customer_id = ?");

BoundStatementBuilder builder =
        patchProfile.boundStatementBuilder();

builder.setString(0, "Nguyen A");
builder.unset(1);           // Bỏ qua cập nhật phone
builder.setString(2, "tenant-a");
builder.setString(3, "cust-01");

session.execute(builder.build());
~~~

Điều kiện này khác với:

~~~java
builder.setToNull(1);  // Có thể xóa giá trị phone (tombstone)
~~~

Để đọc dữ liệu đúng, các câu UPDATE nên có policy rõ: field omitted trong JSON PATCH có nghĩa “giữ nguyên”, explicit null có nghĩa “xóa” hay “từ chối”? Mapping DTO cần phân biệt **không cung cấp field** với **cung cấp null** nếu API hỗ trợ partial updates.

### 9.2. UNSET không hợp lệ cho mọi vị trí

Không coi <code>unset</code> là cách bỏ qua partition key/primary key hoặc WHERE conditions. Những marker phục vụ khóa bắt buộc phải có giá trị hợp lệ. UNSET cũng có ràng buộc theo phiên bản server/statement và một số expression/operator; test trên Cassandra thật khi dùng.

### 9.3. Không suy rằng builder tự đặt mọi marker thành NULL

Một builder mới có trạng thái khởi tạo riêng cho các variables chưa set; với Driver 4.x, thường có ngữ nghĩa UNSET cho những giá trị chưa được gán, nhưng không nên phụ thuộc vào điều đó mà không test. Với INSERT yêu cầu đầy đủ khóa và domain fields, **explicitly bind tất cả marker bắt buộc**, tránh silent omissions.

### 9.4. Null khi đọc Row

~~~java
Row row = session.execute(readStatement).one();

if (row != null) {
    Long totalCents = row.isNull("total_cents")
            ? null
            : row.getLong("total_cents");

    Instant time = row.isNull("occurred_at")
            ? null
            : row.getInstant("occurred_at");
}
~~~

Các getter primitive như <code>getLong()</code> không thể biểu diễn null bằng primitive <code>long</code>. Hãy dùng <code>isNull()</code> trước khi đọc nếu cột có thể thiếu, thay vì biến null thành 0 và làm sai báo cáo.

**Tóm tắt:** <code>NULL</code> là dữ liệu/đánh dấu xóa theo semantics Cassandra; <code>UNSET</code> là không cung cấp giá trị để sửa field trong những thao tác hỗ trợ; còn validation của partition key là vấn đề bắt buộc và độc lập.

## 10. Đọc kết quả Row và ánh xạ sang domain model

Driver 4.x cung cấp <code>Row</code> với các getter có kiểu. Tầng repository nên map sang DTO/domain object, không phát tán <code>Row</code> ra business layer nếu không có lý do đặc biệt.

Một DTO bất biến:

~~~java
import java.time.Instant;
import java.util.UUID;

public record ActivityView(
        Instant occurredAt,
        UUID eventId,
        String eventType,
        String orderId,
        Long totalCents) {}
~~~

Hàm chuyển đổi:

~~~java
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;
import java.util.UUID;

static ActivityView toView(Row row) {
    Instant occurredAt = row.getInstant("occurred_at");
    UUID eventId = row.getUuid("event_id");
    String eventType = row.getString("event_type");
    String orderId = row.getString("order_id");

    Long totalCents = row.isNull("total_cents")
            ? null
            : row.getLong("total_cents");

    return new ActivityView(
            occurredAt, eventId, eventType, orderId, totalCents);
}
~~~

Nếu <code>occurred_at</code> hoặc <code>event_id</code> là required key, chúng không được null trong row hợp lệ. Nhưng nếu gặp dữ liệu không hợp schema/codec lỗi, repository nên báo lỗi có phân loại thay vì trả dữ liệu thiếu lặng lẽ.

### 10.1. Column name và alias

Nếu CQL dùng:

~~~sql
SELECT event_type AS type, occurred_at AS at
FROM activity_app.activities_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND bucket_yyyymm = ?;
~~~

thì getter theo name phải phù hợp **tên cột trong result metadata**. Đừng copy mapper dùng <code>getString("event_type")</code> cho query chỉ xuất alias <code>type</code>. Nếu cần nhiều DTO với projection khác nhau, tạo mapper riêng hoặc alias thống nhất, tránh phụ thuộc vào thứ tự cột ngầm.

### 10.2. Nullable primitives và ý nghĩa số 0

Ví dụ <code>total_cents bigint</code> có thể là 0 thật hoặc null do sự kiện chưa có giá trị. Một phép ép <code>null → 0L</code> vô điều kiện sẽ khiến báo cáo kế toán khác ngữ nghĩa. Chọn <code>Long</code>, <code>OptionalLong</code> hoặc DTO có trạng thái rõ. Với <code>boolean</code>, không gộp “chưa có dữ liệu” với false nếu business rule phân biệt.

### 10.3. Không map mọi field thành String

<code>timestamp</code> cần <code>Instant</code>, <code>uuid</code> cần <code>UUID</code>, <code>bigint</code> cần <code>Long</code> và <code>decimal</code> cần <code>BigDecimal</code>. Việc chuyển tất cả thành string khiến so sánh, serialization và domain validation yếu đi. Một JSON API có thể serialize DTO sang string sau cùng; repository nên giữ kiểu mạnh trong logic.

## 11. Collections, UDT, tuple và tùy biến codec

Không phải mọi column CQL đều là scalar. Cassandra có list, set, map, tuple và user-defined types (UDT). Driver dùng codec registry để encode/decode giữa kiểu CQL và Java.

### 11.1. List, Set và Map

Schema phụ minh họa:

~~~sql
CREATE TABLE IF NOT EXISTS activity_app.customer_preferences (
    tenant_id text,
    customer_id text,
    tags set<text>,
    favorite_skus list<text>,
    notification_flags map<text, boolean>,
    PRIMARY KEY ((tenant_id), customer_id)
);
~~~

Ví dụ bind theo tên:

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;

PreparedStatement ps = session.prepare(
    "INSERT INTO activity_app.customer_preferences "
  + "(tenant_id, customer_id, tags, favorite_skus, "
  + "notification_flags) "
  + "VALUES (:tenant, :customer, :tags, :skus, :flags)");

BoundStatement bound = ps.boundStatementBuilder()
        .setString("tenant", "tenant-a")
        .setString("customer", "cust-01")
        .setSet("tags", Set.of("java", "nosql"), String.class)
        .setList("skus", List.of("P-101", "P-102"), String.class)
        .setMap("flags",
                Map.of("email", true, "push", false),
                String.class, Boolean.class)
        .build();

session.execute(bound);
~~~

Getter:

~~~java
Set<String> tags = row.getSet("tags", String.class);
List<String> skus = row.getList(
        "favorite_skus", String.class);
Map<String, Boolean> flags = row.getMap(
        "notification_flags", String.class, Boolean.class);
~~~

Khi set/list/map có thể null, kiểm tra <code>row.isNull()</code> hoặc xử lý nullable collection theo domain. Không mặc định null collection = empty collection. Các collection lớn tăng không giới hạn có thể gây write amplification/tombstone và row/partition overhead; nếu cần phân trang từng sự kiện, thường nên dùng clustering rows thay vì một list khổng lồ.

### 11.2. UDT

CQL schema:

~~~sql
CREATE TYPE IF NOT EXISTS activity_app.contact_address (
    city text,
    country_code text
);

CREATE TABLE IF NOT EXISTS activity_app.customer_contacts (
    tenant_id text,
    customer_id text,
    address frozen<contact_address>,
    PRIMARY KEY ((tenant_id), customer_id)
);
~~~

Một hướng làm việc với UDT:

~~~java
import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.data.UdtValue;
import com.datastax.oss.driver.api.core.type.UserDefinedType;

UserDefinedType addressType = (UserDefinedType) session
        .getMetadata()
        .getKeyspace(CqlIdentifier.fromCql("activity_app"))
        .orElseThrow()
        .getUserDefinedType(
            CqlIdentifier.fromCql("contact_address"))
        .orElseThrow();

UdtValue address = addressType.newValue()
        .setString("city", "Ha Noi")
        .setString("country_code", "VN");

// Với PreparedStatement chứa một marker address:
// BoundStatement b = prepared.boundStatementBuilder()
//     .setUdtValue("address", address).build();
~~~

Cần xét namespace, schema agreement, frozen/non-frozen restrictions và phiên bản driver. UDT không phải POJO Java tự động nếu không cấu hình mapper/codec tương ứng. Nếu dùng <code>UdtValue</code> trực tiếp, phải đảm bảo schema và field names đúng metadata.

### 11.3. Tuple

CQL <code>tuple&lt;text,int&gt;</code> ánh xạ theo thứ tự thành các tuple elements trong driver. Khác UDT, tuple thường không có tên field; đảo thứ tự hai phần tử cùng kiểu có thể làm sai logic mà codec không phát hiện. Nếu domain đòi semantically named fields và migration dễ đọc, cân nhắc UDT.

### 11.4. Custom codec là quyết định schema

Ví dụ Java có <code>Money</code>, <code>CustomerId</code>, <code>EventType</code> hoặc <code>YearMonth</code>. Có thể:

- Chuyển rõ ở repository sang CQL <code>bigint/text/int</code>.
- Dùng driver <code>TypeCodec</code> tùy biến khi lợi ích đủ lớn.
- Dùng DataStax Object Mapper/Spring Data Cassandra mapping nếu dự án đã chọn.

Custom codec phải bảo đảm encoding/decoding đối xứng, phiên bản tương thích và không gây conflict với codec khác. Không cho rằng thêm codec sẽ tạo index, validate uniqueness hay thay đổi semantics partition key ở server.

### 11.5. Decimal và scale

<code>BigDecimal</code> có scale và precision. Với tiền tệ có fixed currency scale, xác định rounding policy trước khi bind; ví dụ <code>BigDecimal("1.00")</code> có thể mang thông tin scale khác <code>BigDecimal("1")</code> trong một số ngữ cảnh xử lý dù giá trị số bằng nhau. Nếu chỉ cần đơn vị nhỏ nhất của tiền, bigint cents thường đơn giản hơn và ổn định với phép so sánh/range.

## 12. Routing key: binding partition key liên quan hiệu năng

Khi query chứa đầy đủ partition-key values và driver biết metadata của table, driver có thể tính routing key/token. **Token-aware routing** giúp chọn coordinator theo replicas phù hợp khi topology/load-balancing cho phép, thường giảm đường trung gian.

Ví dụ statement:

~~~sql
SELECT occurred_at, event_id, event_type
FROM activity_app.activities_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND bucket_yyyymm = ?
LIMIT ?;
~~~

Binding:

~~~java
BoundStatement recentBound = recentPrepared
        .boundStatementBuilder()
        .setString(0, "tenant-a")
        .setString(1, "cust-01")
        .setInt(2, 202611)
        .setInt(3, 30)
        .build();
~~~

Trong trường hợp này, các thành phần partition key đã có và metadata phù hợp nên driver có thể tính routing key. Nếu một giá trị partition key thiếu/UNSET hoặc statement không có key restriction, token routing không thể được suy đúng theo cách đó.

### 12.1. Partition-local truy vấn vs tìm theo regular column

Một query như:

~~~sql
SELECT event_type
FROM activity_app.activities_by_customer_month
WHERE event_type = ?;
~~~

không có partition key dù marker được bind đúng. Nó vẫn không đáp ứng query pattern của bảng. Cassandra có thể từ chối hoặc yêu cầu chiến lược index/lọc riêng; prepared statement không sửa được mô hình dữ liệu.

### 12.2. Bind marker là giá trị; cột khóa là thiết kế

Dùng prepared statement tránh injection và giúp routing, nhưng chỉ khi CQL đã cung cấp đúng câu WHERE. Nếu query cần “sự kiện PAYMENT_OK mới nhất của cả tenant”, cân nhắc tạo bảng <code>activities_by_type_day</code> với partition key tenant/type/day, rồi chuẩn bị statement riêng. Không dùng một bảng tổng quát và <code>ALLOW FILTERING</code> làm giải pháp mặc định.

### 12.3. Bảng đã có partition lớn thì prepared cũng không cứu được

Nếu một partition có hàng triệu row, SELECT đầy đủ partition key vẫn có thể gây latency/tombstone scan nếu đọc không giới hạn. Kết hợp:

- CQL <code>LIMIT</code> có ý nghĩa.
- Range trên clustering columns khi phù hợp.
- Chọn cột cần trả.
- Bucket theo thời gian và/hoặc deterministic shard.
- Giới hạn fan-out và paging.
- Đo p95/p99 cùng partition sizes và replicas load.

## 13. Quản lý PreparedStatement: cache, lifecycle và reprepare

Một dịch vụ có thể có hàng chục query shapes cố định và hàng triệu lần thực thi. Chiến lược tốt là **prepare khi khởi tạo repository** rồi giữ reference để tái sử dụng.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class ActivityQueryStatements {
    private final PreparedStatement insertActivity;
    private final PreparedStatement listRecent;
    private final PreparedStatement updatePayload;

    public ActivityQueryStatements(CqlSession session) {
        insertActivity = session.prepare(
            "INSERT INTO activity_app.activities_by_customer_month "
          + "(tenant_id, customer_id, bucket_yyyymm, occurred_at, "
          + "event_id, event_type, order_id, payload_json, total_cents) "
          + "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)");

        listRecent = session.prepare(
            "SELECT occurred_at, event_id, event_type, "
          + "order_id, total_cents "
          + "FROM activity_app.activities_by_customer_month "
          + "WHERE tenant_id = ? AND customer_id = ? "
          + "AND bucket_yyyymm = ? LIMIT ?");

        updatePayload = session.prepare(
            "UPDATE activity_app.activities_by_customer_month "
          + "SET payload_json = ? "
          + "WHERE tenant_id = ? AND customer_id = ? "
          + "AND bucket_yyyymm = ? AND occurred_at = ? "
          + "AND event_id = ?");
    }

    public PreparedStatement insertActivity() {
        return insertActivity;
    }
    public PreparedStatement listRecent() {
        return listRecent;
    }
    public PreparedStatement updatePayload() {
        return updatePayload;
    }
}
~~~

Không cần tạo một class như vậy nếu hệ thống chỉ có một statement, nhưng một tập statement có owner rõ giảm copy-paste CQL và giúp theo dõi schema migration.

### 13.1. Driver cache không thay thế application ownership

Driver 4.x có cơ chế lưu/cache prepared metadata để tránh lặp công việc khi statement tương đương đã được chuẩn bị, cùng cơ chế xử lý statement chưa được prepare trên một node mới/restarted. Tuy vậy, việc gọi <code>session.prepare(...)</code> ở mọi request vẫn:

- Tạo thêm thao tác Java và phụ thuộc metadata/cache path.
- Gây khó đặt query lifecycle hoặc xử lý lỗi chuẩn bị.
- Có thể làm tăng memory/cardinality nếu mỗi request sinh CQL text khác nhau.
- Khó đo số query shapes thật sự của service.

Do đó, prepare **theo query shape ổn định**, không theo mỗi request. Không tự xây một global cache không giới hạn cho CQL tạo động theo field từ người dùng.

### 13.2. Reprepare sau restart hoặc node mới

Prepared metadata trên Cassandra node không nhất thiết tồn tại vĩnh viễn qua restart. Driver có thể tự reprepare khi node trả mã <code>UNPREPARED</code> hoặc trong cơ chế đồng bộ prepared metadata phù hợp. Đây là behavior của **driver và topology**, không có nghĩa application phải gửi PREPARE lại thủ công trên mọi execute.

Nhưng nếu schema table/cột bị đổi hoặc keyspace bị xóa, reprepare không thể sửa query không còn hợp lệ. Lỗi schema/auth/codec phải được xử lý rõ, không retry vô hạn.

### 13.3. Cùng CQL text nhưng khác keyspace

Ví dụ query không có prefix <code>activity_app.</code>:

~~~sql
SELECT event_type FROM activities_by_customer_month
WHERE tenant_id = ? AND customer_id = ? AND bucket_yyyymm = ?
LIMIT ?;
~~~

Nếu session/default keyspace thay đổi, text này có thể trỏ tới bảng khác. Production nên chọn chiến lược nhất quán: CQL **fully qualified** khi cần rõ ownership, hoặc session fixed keyspace có config test rõ. Không dùng một prepared reference được khởi tạo cho keyspace A rồi giả định nó tự đổi sang keyspace B khi tenant đổi.

### 13.4. Prepare failure là lỗi startup hay lỗi request?

Nếu repository chuẩn bị statement khi khởi tạo, một lỗi table missing, unauthorized, thiếu node hay CQL sai có thể khiến Spring startup thất bại. Với dependency bắt buộc, fail startup có thể hợp lý; với ứng dụng cho phép degrade, cần một lifecycle/readiness policy riêng, không đơn giản nuốt exception và bắt đầu nhận traffic dù repository không dùng được.

Không thực hiện DDL trên mỗi pod như cách sửa tự động “table chưa có”: migration schema phải được quản lý bởi owner và pipeline triển khai.

## 14. Schema migrations và vòng đời câu lệnh chuẩn bị

Một prepared statement gắn với query shape, CQL column types và table metadata. Khi schema thay đổi, hãy xem các dạng:

| Thay đổi | Nguy cơ | Biện pháp |
|---|---|---|
| Thêm regular column không dùng ở query | Thường ít ảnh hưởng query cũ; still verify | Integration test và schema agreement |
| Rename/drop column được SELECT | Query prepare/execute có thể fail | Deploy theo expand/contract |
| Đổi type của field được bind | Codec mismatch và dữ liệu legacy | Bảng mới/migration đúng semantics |
| Thay partition key | Không phải ALTER nhỏ | Tạo bảng mới/backfill, chuyển traffic |
| Đổi keyspace/default keyspace | Statement có thể trỏ sai bảng | Fully qualified CQL hoặc fixed session keyspace |
| Thay result projection/alias | Row mapper không còn khớp | Version mapper và test schema |
| Node restart | Server quên prepared ID | Cho driver reprepare theo cơ chế hỗ trợ |

### 14.1. Quy trình expand–migrate–contract

1. Thêm schema mới tương thích mà không phá query cũ.
2. Chuẩn bị/readback schema metadata và query shape mới trong staging.
3. Deploy code có thể đọc/ghi theo contract mới.
4. Backfill dữ liệu với checkpoint, bounded concurrency và stable IDs.
5. Chuyển traffic có canary, quan sát codec/UNPREPARED/timeouts.
6. Sau khi không còn người đọc schema cũ, mới retire cột/bảng cũ.
7. Có rollback path dựa trên dữ liệu vẫn còn hợp lệ và các read models được rebuild.

Không giả định driver reprepare sẽ tự di chuyển dữ liệu giữa hai partition schemas. Reprepare là **vấn đề câu lệnh trên server**, còn migration partition key là **thay đổi cách dữ liệu được lưu và định tuyến**.

### 14.2. Prepared và schema agreement

Khi một node biết schema mới nhưng node khác chưa nhận đầy đủ, queries có thể gặp schema agreement/metadata transition. Khi chạy DDL, chờ và xác minh cluster đã thấy schema phù hợp trước khi bắt đầu workloads dựa trên nó, theo công cụ và phiên bản Cassandra đang dùng.

### 14.3. Nguy cơ số lượng prepared statements tăng vô hạn

Nếu application tạo CQL có số literal, tên bảng hoặc số markers thay đổi không kiểm soát, driver/server có thể tích lũy prepared statement metadata/caches. Một API tìm kiếm cho người dùng chọn 100 kiểu tổ hợp filter cần giải pháp access pattern hoặc whitelist query templates, không phải tự generate hàng trăm nghìn prepared statement shapes.

## 15. Thread safety và tính bất biến của statements

Phân biệt bốn cấp:

| Tài nguyên | Có thể chia sẻ giữa request? | Quy tắc |
|---|---|---|
| <code>CqlSession</code> | Có | Dùng singleton, đóng ở application shutdown |
| <code>PreparedStatement</code> | Có | Reference dùng lại cho nhiều request |
| <code>BoundStatement</code> | Có thể chia sẻ một object immutable đã hoàn chỉnh nếu thực sự cần, nhưng thường tạo cho mỗi request | Không mang values của request khác |
| <code>BoundStatementBuilder</code> | **Không dùng chung mutable builder** | Tạo cục bộ trong method/thread rồi build |

Một anti-pattern:

~~~java
final class UnsafeActivityRepo {
    private final BoundStatementBuilder sharedBuilder;

    UnsafeActivityRepo(PreparedStatement prepared) {
        this.sharedBuilder = prepared.boundStatementBuilder();
    }

    // Nếu nhiều thread cùng gọi, dữ liệu có thể trộn:
    BoundStatement make(String tenant, String customer) {
        return sharedBuilder
                .setString(0, tenant)
                .setString(1, customer)
                .build();
    }
}
~~~

Cách đúng:

~~~java
final class SafeActivityRepo {
    private final PreparedStatement prepared;

    SafeActivityRepo(PreparedStatement prepared) {
        this.prepared = prepared;
    }

    BoundStatement make(String tenant, String customer, int month) {
        return prepared.boundStatementBuilder()
                .setString(0, tenant)
                .setString(1, customer)
                .setInt(2, month)
                .setInt(3, 30)
                .build();
    }
}
~~~

Ở ví dụ này prepared statement cho SELECT có bốn bind markers. Nếu các method dùng khác CQL shape, không tái sử dụng sai một prepared statement cho query khác.

### 15.1. BoundStatement và options kiểu immutable

Driver 4.x dùng statement objects với các setter kiểu trả về statement mới cho các thao tác thường gặp. Khi thay consistency/timeout/page size, cần sử dụng **giá trị trả về**, không giả định một setter trên BoundStatement luôn mutate object hiện tại. Builder lại được thiết kế để thay đổi rồi build.

Ví dụ:

~~~java
BoundStatement base = prepared.bind(
        "tenant-a", "cust-01", 202611, 30);

BoundStatement withConsistency =
        base.setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM);

// Thực thi object có option đã gắn.
session.execute(withConsistency);
~~~

Không thực thi <code>base</code> rồi tưởng dòng <code>base.setConsistencyLevel(...)</code> trước đó đã sửa chính <code>base</code> nếu bạn không giữ giá trị trả về.

### 15.2. Repository singleton và state per-request

Giữ state per-request ở biến local: tenantId, customerId, statement builder, deadline, correlation ID. Không lưu <code>currentTenantId</code> hoặc builder dùng chung trong repository bean singleton. Phần mapping/validation cũng nên là hàm thuần hoặc không có state mutable dùng chung.

## 16. Execution options: consistency, timeout, page size và idempotence

Prepared statement mô tả **CQL cố định**; từng BoundStatement có thể điều chỉnh policy thực thi theo use case.

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import java.time.Duration;

BoundStatement read = recentPrepared
        .boundStatementBuilder()
        .setString(0, tenantId)
        .setString(1, customerId)
        .setInt(2, yearMonth)
        .setInt(3, 30)
        .setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM)
        .setPageSize(30)
        .setTimeout(Duration.ofSeconds(2))
        .setIdempotent(true)
        .build();
~~~

Các option trên là **mẫu minh họa**, không phải ngưỡng được khuyến nghị cho mọi ứng dụng. Phải kiểm tra execution profile, server topology, số node/RF và latency budget thực.

### 16.1. Consistency level: RF khác CL

Nếu RF=3 trong local DC, <code>LOCAL_QUORUM</code> thường cần hai replicas ở DC đó theo quy tắc quorum, trong khi <code>LOCAL_ONE</code> chỉ cần một local replica phù hợp. CL chọn điều kiện ACK, không tự là bảo đảm fsync vào disk trên từng replica.

Nếu data source-of-truth ở MongoDB và Cassandra là projection rebuildable, một CL nhẹ hơn có thể phù hợp khi sản phẩm chấp nhận stale. Nếu Cassandra là dữ liệu gốc, safety/availability policy có thể khác. Không hard-code LOCAL_QUORUM vào mọi query vì một ví dụ giáo trình.

### 16.2. Page size không đồng nghĩa LIMIT

<code>LIMIT 30</code> giới hạn số row trả tổng thể cho query cụ thể. <code>setPageSize(30)</code> điều khiển kích thước trang fetch từ server. Nếu LIMIT=100 và pageSize=25, việc duyệt hết kết quả có thể làm thêm nhiều round trips.

Trong HTTP API, không cố materialize hàng triệu row bằng <code>ResultSet.all()</code> chỉ vì page size nhỏ. Driver fetch từng page nhưng nếu ứng dụng gom tất cả thành List, memory vẫn tăng theo tổng dữ liệu.

### 16.3. Timeout là ngân sách từ đầu đến cuối

Timeout trên driver command phải nằm trong request deadline/transaction workflow tổng, kèm giới hạn retry. Một timeout ở Java **không chứng minh** Cassandra chưa thực hiện INSERT/UPDATE. Nếu retry write không idempotent, có nguy cơ thực hiện nhiều lần.

### 16.4. setIdempotent là nhãn quyết định retry/speculative execution

Driver có thể dựa trên <code>isIdempotent()</code> để quyết định chính sách retry/speculative execution. Nếu đánh dấu <code>true</code> cho lệnh <code>counter += 1</code> hoặc một write có side effect không idempotent, có thể gây kết quả sai khi lệnh lặp.

**Idempotent** phải được quyết định bởi semantics của **toàn bộ command và workflow**, không bởi việc “INSERT là CQL ghi” hay “driver chắc sẽ không retry”.

## 17. Async execute và hoàn thành xử lý

CQL Driver 4.x hỗ trợ async:

~~~java
import java.util.concurrent.CompletionStage;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;

CompletionStage<AsyncResultSet> future =
        session.executeAsync(read);
~~~

Async giúp không block thread gọi trong lúc đợi network, nhưng không tự làm Cassandra nhanh hơn. Nếu application gửi 100.000 requests đồng thời tới cùng partition nóng, đó vẫn là hotspot dù Java code dùng future.

### 17.1. Map một trang async

~~~java
CompletionStage<List<ActivityView>> onePage =
        session.executeAsync(read)
                .thenApply(page -> {
                    List<ActivityView> mapped = new ArrayList<>();
                    for (Row row : page.currentPage()) {
                        mapped.add(toView(row));
                    }
                    return mapped;
                });
~~~

Ví dụ chỉ xử lý **trang đầu**. Nếu muốn toàn bộ kết quả, cần dùng <code>AsyncResultSet.hasMorePages()</code>/<code>fetchNextPage()</code> và compose nhiều future đúng cách. Không vô tình trả “đã đọc hết” khi vẫn còn pages.

### 17.2. Không block event loop driver

Callback mapping nên nhẹ; không làm CPU-heavy parse hoặc gọi HTTP blocking trong driver I/O/event-loop thread. Có thể chuyển xử lý nặng sang executor phù hợp và giới hạn concurrency. Nếu sử dụng Spring WebFlux, tránh đổi async Cassandra future thành blocking <code>join()</code>/<code>get()</code> ngay trên event loop.

### 17.3. Deadline, cancel và partial failures

Khi một Java request bị hủy, việc hủy future không nhất thiết hoàn tác lệnh đã được Cassandra xử lý. Với lệnh ghi, **unknown outcome** vẫn cần đối soát. Với fan-out nhiều partitions, xử lý partial results theo hợp đồng; không trả danh sách đầy đủ nếu một bucket lỗi mà không có dấu hiệu incomplete.

## 18. Pagination và paging state với prepared statement

Cassandra paging state cho phép tiếp tục đọc kết quả truy vấn theo cơ chế driver/server tương ứng. Một pattern:

~~~java
BoundStatement query = recentPrepared
        .boundStatementBuilder()
        .setString(0, tenantId)
        .setString(1, customerId)
        .setInt(2, bucket)
        .setInt(3, 100)
        .setPageSize(20)
        .build();

AsyncResultSet page = session.executeAsync(query)
        .toCompletableFuture()
        .join();

// page.currentPage() là trang hiện tại;
// nếu page.hasMorePages(), dùng fetchNextPage().
~~~

Lệnh <code>join()</code> chỉ minh họa việc thu kết quả trong luồng test/CLI, **không** nên block event-loop của ứng dụng reactive.

### 18.1. Paging state gắn với cùng query shape và bind values

Không lấy paging state từ query tenant A rồi áp vào query tenant B hoặc một prepared statement khác. Cần gắn token với statement, các bind values, page size/consistency policy phù hợp, và bảo vệ integrity của token nếu đưa qua HTTP client.

Paging token không phải tên file hoặc session ID; không tự suy có thể dùng mãi qua schema/topology changes. Các API xử lý <code>PagingState</code> và serialization có khác biệt theo driver version, nên xây wrapper/test đúng phiên bản.

### 18.2. Paging không có snapshot bất biến

Nếu row mới được ghi hoặc row cũ bị xóa giữa các lần fetch, các trang có thể thay đổi theo consistency/timestamp model. Không tuyên bố cursor bảo đảm đọc đúng một snapshot toàn lịch sử. Khi tính đúng đắn yêu cầu nhất quán cao, cần watermark, phiên bản read model hoặc reconciliation.

### 18.3. Multi-bucket không tự chung paging state

Nếu partition key có tháng, một API đọc xuyên ba tháng có **ba logical partition reads**. Driver paging state cho một query không tự tạo continuation token cho lịch trình fan-out/merge nhiều query. Application phải lưu bucket hiện tại, cursor/position từng luồng, sort tiebreakers và giới hạn số bucket đọc.

## 19. Idempotency, retry và kết quả ghi chưa xác định

Một command CQL có thể được server áp dụng nhưng response không đến Java do timeout/network failure. Khi đó kết quả là **unknown outcome**; client không được mặc định ghi đã thất bại.

### 19.1. Một timeline nguy hiểm

~~~text
T0: Consumer nhận OrderCreated event-101
T1: Java gửi INSERT tới Cassandra
T2: Cassandra đã ghi row
T3: Mất kết nối trước khi ACK tới Java
T4: Java nhận timeout
T5: Consumer retry command
~~~

Nếu hai lần dùng **cùng primary key** và cùng payload, một regular write có thể đạt trạng thái cuối mong muốn theo điều kiện timestamp/TTL và quy tắc upsert. Nhưng nếu retry sinh <code>event_id = UUID.randomUUID()</code> mới hoặc tính bucket theo processing time hiện tại, nó có thể tạo **hai row khác nhau**.

### 19.2. Phân loại operations

| Operation | Có thể idempotent không? | Lưu ý |
|---|---|---|
| SELECT theo partition key | Thường có | Mức consistency có thể làm kết quả thay đổi theo thời gian |
| INSERT cùng stable primary key, cùng giá trị không TTL | Có thể idempotent theo trạng thái cuối | Concurrent writer/timestamp và side effects cần xét |
| UPDATE SET cùng giá trị | Có thể idempotent trong điều kiện phù hợp | Write timestamp/tombstone và event ordering có thể quan trọng |
| UPDATE với TTL | Cần xem xét | Retry có thể làm mới thời gian hết hạn |
| Counter <code>counter = counter + 1</code> | Không idempotent | Retry có thể tăng hai lần |
| List append/prepend | Có thể không idempotent | Có thể thêm phần tử lặp |
| LWT <code>IF NOT EXISTS</code> | Có guard nhưng cần phân loại outcome | Timeout không bảo đảm applied=false |
| Ghi Cassandra rồi gửi event bên ngoài | Không tự atomic | Cần outbox/idempotency và đối soát |

Dù command idempotent ở mức row Cassandra, workflow “ghi Cassandra rồi cập nhật Redis hoặc gửi Kafka event” có thể không idempotent nếu side effect ngoài Cassandra không có dedupe.

### 19.3. Giữ event ID, bucket và toàn bộ key ổn định

~~~java
record ActivityEvent(
        String tenantId,
        String customerId,
        Instant occurredAt,
        UUID eventId,
        String eventType,
        String orderId,
        String payloadJson,
        Long totalCents) {}

static int toMonthBucket(Instant occurredAt) {
    var month = java.time.YearMonth.from(
            occurredAt.atZone(java.time.ZoneOffset.UTC));
    return month.getYear() * 100 + month.getMonthValue();
}
~~~

Trong retry, <code>eventId</code>, <code>occurredAt</code>, <code>customerId</code> và tenant phải lấy từ **event gốc đã xác thực**, không tái tạo từ thời điểm consumer chạy. Nếu replay message đến chậm sang tháng sau, vẫn phải ghi vào partition tháng của sự kiện.

### 19.4. Không bật retry/speculative execution mù quáng

Driver retry policy và speculative execution có thể gửi lại/nhân command theo những điều kiện cấu hình phù hợp. Đánh dấu <code>setIdempotent(true)</code> cho mọi write để “tăng độ tin cậy” là sai khi command không idempotent. Thay vào đó:

1. Xác định semantics của command.
2. Dùng stable key/operation ID khi cần.
3. Quyết định retryable error class.
4. Có deadline và bounded attempts với backoff/jitter.
5. Đối soát sau timeout nếu kết quả không xác định.
6. Ghi metric retry, duplicate/late events và reconciliation outcome.

### 19.5. Đồng thời và last-write-wins

Cassandra normal writes dùng timestamp-based reconciliation theo semantics của engine, không tự có compare-and-set cho mỗi field. Hai writer cùng primary key nhưng nội dung khác nhau có thể tạo kết quả theo write timestamps, không đơn giản “request nào trả lời sau thì thắng”. Nếu nghiệp vụ cần trạng thái chuyển từ PENDING sang APPROVED chỉ một lần, cân nhắc **LWT IF** trên row/partition phù hợp hoặc đặt invariant tại nguồn dữ liệu transaction.

## 20. Binding cho LWT, batch và counter phải hiểu semantics riêng

### 20.1. LWT IF NOT EXISTS

~~~sql
CREATE TABLE IF NOT EXISTS activity_app.events_by_id (
    event_id uuid PRIMARY KEY,
    tenant_id text,
    event_type text
);
~~~

Prepared conditional INSERT:

~~~java
PreparedStatement createOnce = session.prepare(
    "INSERT INTO activity_app.events_by_id "
  + "(event_id, tenant_id, event_type) "
  + "VALUES (?, ?, ?) IF NOT EXISTS");

BoundStatement attempted = createOnce.bind(
        eventId, tenantId, eventType);

boolean applied =
        session.execute(attempted).wasApplied();
~~~

<code>wasApplied()</code> giúp phân biệt điều kiện có được áp dụng theo kết quả server; <code>false</code> không phải lỗi mạng. Nếu timeout, ứng dụng không thể biết chắc kết quả ngay chỉ từ exception; cần đọc/đối soát theo key và payload.

LWT có chi phí coordination lớn hơn normal write và dùng khi thật sự cần CAS/conditional uniqueness. Một uniqueness theo event ID ở bảng <code>events_by_id</code> **không tự bảo vệ** rằng mọi bảng read model khác không có duplicate hoặc mismatch.

### 20.2. Counter

Ví dụ schema counter riêng:

~~~sql
CREATE TABLE IF NOT EXISTS activity_app.event_counts (
    tenant_id text,
    day_bucket int,
    event_type text,
    total counter,
    PRIMARY KEY ((tenant_id, day_bucket), event_type)
);
~~~

Statement:

~~~java
PreparedStatement increment = session.prepare(
    "UPDATE activity_app.event_counts "
  + "SET total = total + ? "
  + "WHERE tenant_id = ? AND day_bucket = ? "
  + "AND event_type = ?");

BoundStatement updateCount = increment.bind(
        1L, tenantId, 20261129, "ORDER_CREATED")
    .setIdempotent(false);

session.execute(updateCount);
~~~

Counter update có semantics đặc thù và **không idempotent**. Đừng tin rằng Cassandra counter kết hợp retry của event consumer sẽ luôn tạo exact count. Nếu cần đếm sự kiện chính xác theo nguồn gốc, cân nhắc event IDs, deduplication, reconciliation hoặc tổng hợp lại từ dữ liệu có thể truy vết.

### 20.3. BatchStatement và prepared bindings

Khi cần một batch CQL, Java Driver có <code>BatchStatement</code> và các statement đã bound. Nhưng batch:

- Không biến nhiều partition writes thành SQL transaction với full isolation.
- Logged batch nhiều partition có chi phí coordination và không nên dùng làm bulk insert optimization mặc định.
- Không giúp giữ nguyên hợp đồng transaction với MongoDB, Redis hoặc Neo4j.
- Phải cân nhắc retry/idempotency của từng lệnh trong batch.

Với nhiều writes độc lập, prepared statements + bounded async concurrency thường là hướng đo lường hợp lý hơn là một batch cực lớn.

### 20.4. Cassandra TTL và prepared values

Khi INSERT/UPDATE có TTL, retry có thể ảnh hưởng **thời điểm hết hạn** tùy cú pháp, timestamp và cách server áp TTL. Nếu muốn lifetime gắn với event time cố định, cần thiết kế retention rõ, không dùng câu “TTL 7 ngày” mà không xét sự kiện được replay sau 6 ngày. Không đánh dấu tất cả lệnh có TTL là idempotent.

## 21. Repository mẫu: một CqlSession, nhiều PreparedStatements

Đoạn sau minh họa một repository Java sử dụng **CqlSession do Spring quản lý**, hai prepared statements ổn định và bound statement riêng cho mỗi operation. Các class <code>ActivityEvent</code>/<code>ActivityView</code> ở các phần trước có thể được đặt trong file Java phù hợp khi triển khai thật.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import org.springframework.stereotype.Repository;

import java.time.Instant;
import java.time.ZoneOffset;
import java.time.YearMonth;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

@Repository
public final class CassandraActivityRepository {
    private final CqlSession session;
    private final PreparedStatement insert;
    private final PreparedStatement recent;

    public CassandraActivityRepository(CqlSession session) {
        this.session = session;

        this.insert = session.prepare(
            "INSERT INTO activity_app.activities_by_customer_month "
          + "(tenant_id, customer_id, bucket_yyyymm, "
          + "occurred_at, event_id, event_type, order_id, "
          + "payload_json, total_cents) "
          + "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)");

        this.recent = session.prepare(
            "SELECT occurred_at, event_id, event_type, "
          + "order_id, total_cents "
          + "FROM activity_app.activities_by_customer_month "
          + "WHERE tenant_id = ? AND customer_id = ? "
          + "AND bucket_yyyymm = ? LIMIT ?");
    }

    public void append(ActivityEvent event) {
        validateEvent(event);

        int bucket = monthBucket(event.occurredAt());

        BoundStatement command = insert
                .boundStatementBuilder()
                .setString(0, event.tenantId())
                .setString(1, event.customerId())
                .setInt(2, bucket)
                .setInstant(3, event.occurredAt())
                .setUuid(4, event.eventId())
                .setString(5, event.eventType())
                .setString(6, event.orderId())
                .setString(7, event.payloadJson())
                .setLong(8, event.totalCents())
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM)
                .build();

        session.execute(command);
    }

    public List<ActivityView> latest(
            String tenantId,
            String customerId,
            int yearMonth,
            int limit) {

        validateKey(tenantId, "tenantId");
        validateKey(customerId, "customerId");

        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException(
                    "limit must be 1..100");
        }

        BoundStatement query = recent
                .boundStatementBuilder()
                .setString(0, tenantId)
                .setString(1, customerId)
                .setInt(2, yearMonth)
                .setInt(3, limit)
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM)
                .setPageSize(limit)
                .setIdempotent(true)
                .build();

        ResultSet result = session.execute(query);

        List<ActivityView> items = new ArrayList<>();
        for (Row row : result) {
            Long amount = row.isNull("total_cents")
                    ? null
                    : row.getLong("total_cents");

            items.add(new ActivityView(
                    row.getInstant("occurred_at"),
                    row.getUuid("event_id"),
                    row.getString("event_type"),
                    row.getString("order_id"),
                    amount));

            if (items.size() >= limit) {
                break;
            }
        }
        return items;
    }

    private static int monthBucket(Instant occurredAt) {
        YearMonth month = YearMonth.from(
                occurredAt.atZone(ZoneOffset.UTC));

        return month.getYear() * 100
                + month.getMonthValue();
    }

    private static void validateEvent(ActivityEvent e) {
        if (e == null) {
            throw new IllegalArgumentException("event is null");
        }
        validateKey(e.tenantId(), "tenantId");
        validateKey(e.customerId(), "customerId");
        if (e.occurredAt() == null || e.eventId() == null
                || e.eventType() == null
                || e.totalCents() == null) {
            throw new IllegalArgumentException(
                    "missing required event field");
        }
    }

    private static void validateKey(String value, String name) {
        if (value == null || value.isBlank()
                || value.length() > 120) {
            throw new IllegalArgumentException(
                    "invalid " + name);
        }
    }
}
~~~

Đoạn code là mẫu học tập; môi trường thực cần:

- Chọn CL phù hợp RF/DC và vai trò dữ liệu, không hard-code theo ví dụ.
- Kiểm tra giá trị <code>yearMonth</code> là tháng hợp lệ và trong khoảng truy vấn được phép.
- Có timeout/deadline ở driver hoặc execution profile.
- Giới hạn JSON payload, mã hóa/ẩn dữ liệu nhạy cảm và validate schema.
- Phân biệt lỗi server unavailable, timeout, write conflicts, codec mismatch.
- Dùng logger/metrics theo operation name, không in toàn bộ event.
- Đặt câu lệnh chuẩn bị vào bootstrap đã được kiểm soát, không chạy DDL trong constructor.
- Nếu trường <code>total_cents</code> là tùy chọn, phải dùng <code>setToNull</code>/<code>unset</code> theo contract thay vì <code>setLong</code> với null.
- Không đặt <code>session.close()</code> trong repository; Spring sở hữu session.

### 21.1. Tại sao method append không tạo UUID mới?

Event ID phải được tạo ổn định **trước khi** ghi Cassandra, tốt nhất từ nguồn sự kiện. Nếu repository tự gọi <code>UUID.randomUUID()</code> trong mọi retry, cùng một logical event sẽ có hai primary keys và không còn idempotent.

### 21.2. Tại sao method latest không đọc cả lịch sử?

Nó đọc một partition <code>(tenant, customer, bucket)</code>, dùng limit và projection. Nếu API muốn đọc xuyên tháng, service ở tầng cao cần quy tắc chọn bucket, fan-out có giới hạn và merge/cursor phù hợp, thay vì gửi một query thiếu partition key.

### 21.3. Ký tự đặc biệt trong JSON payload

Khi dùng prepared statements, JSON là **giá trị kiểu text**, không phải một phần của cú pháp CQL. Không cần tự escape dấu nháy thành CQL syntax ở tầng business. Tất nhiên, nội dung JSON cần được serialize từ object bằng thư viện an toàn và validate giới hạn payload, không nối chuỗi JSON tùy ý.

## 22. Kiểm thử tích hợp với Cassandra thật

Mock <code>CqlSession</code> chỉ kiểm tra rằng mã Java gọi <code>prepare</code>, <code>bind</code>, <code>execute</code> theo dự định. Nó không chứng minh:

- CQL đúng với schema và kiểu cột.
- Named bind markers được nhận diện đúng.
- <code>Instant</code> round-trip đúng độ chính xác.
- Null/UNSET hoạt động như mong muốn.
- Query có đủ partition key/không bị Cassandra từ chối.
- Prepared reprepare/schema migration được xử lý phù hợp.
- LWT, counter, paging và consistency có semantics đúng.

Dùng test instance Cassandra thật, chẳng hạn **Testcontainers** hoặc môi trường cluster cô lập. Test một node chỉ chứng minh mapping/statement semantics cơ bản, **không** thay được thử nghiệm RF3/LOCAL_QUORUM/failover đa node.

### 22.1. Mẫu JUnit 5 + Cassandra Testcontainers

Ví dụ thử schema một node cô lập và PreparedStatement cơ bản:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.CassandraContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.net.InetSocketAddress;
import java.time.Instant;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class PreparedBindingIntegrationTest {

    @Container
    static final CassandraContainer<?> CASSANDRA =
            new CassandraContainer<>(
                DockerImageName.parse("cassandra:4.1"));

    static CqlSession session;

    @BeforeAll
    static void setUp() {
        session = CqlSession.builder()
                .addContactPoint(new InetSocketAddress(
                        CASSANDRA.getHost(),
                        CASSANDRA.getMappedPort(9042)))
                .withLocalDatacenter("datacenter1")
                .build();

        session.execute(
            "CREATE KEYSPACE IF NOT EXISTS test_activity "
          + "WITH replication = {'class': 'SimpleStrategy', "
          + "'replication_factor': 1}");

        session.execute(
            "CREATE TABLE IF NOT EXISTS "
          + "test_activity.events_by_id ("
          + "event_id uuid PRIMARY KEY, "
          + "occurred_at timestamp, "
          + "event_type text, "
          + "total_cents bigint)");
    }

    @AfterAll
    static void tearDown() {
        if (session != null) {
            session.close();
        }
    }

    @Test
    void bindsUuidInstantAndLong() {
        PreparedStatement insert = session.prepare(
            "INSERT INTO test_activity.events_by_id "
          + "(event_id, occurred_at, event_type, total_cents) "
          + "VALUES (?, ?, ?, ?)");

        PreparedStatement select = session.prepare(
            "SELECT event_id, occurred_at, event_type, total_cents "
          + "FROM test_activity.events_by_id "
          + "WHERE event_id = ?");

        UUID id = UUID.randomUUID();
        Instant occurredAt =
                Instant.parse("2026-11-29T08:30:00.123Z");

        session.execute(insert.bind(
                id, occurredAt, "ORDER_CREATED", 259000L));

        Row row = session.execute(
                select.bind(id)).one();

        assertNotNull(row);
        assertEquals(id, row.getUuid("event_id"));
        assertEquals(occurredAt, row.getInstant("occurred_at"));
        assertEquals("ORDER_CREATED",
                row.getString("event_type"));
        assertEquals(259000L, row.getLong("total_cents"));
    }
}
~~~

Image tag và dependency là **ví dụ**, cần pin theo chính sách CI và compatibility. Một số phiên bản image/container có tên datacenter khác; test nên lấy/xác minh DC thực và dùng cấu hình driver tương ứng. Keyspace <code>SimpleStrategy, RF1</code> chỉ dùng demo **một node**, không phải khuyến nghị production. Testcontainers yêu cầu Docker runtime.

### 22.2. Test named bindings không đảo tham số

~~~text
Input:
  tenant=tenant-a
  customer=cust-01
  bucket=202611
  event_id=UUID ổn định

Kết quả cần assert:
  - SELECT theo đúng tenant/customer/bucket tìm được row
  - SELECT theo tenant khác không tìm thấy row
  - event_type và order_id đúng cột
  - Row timestamp đọc ra đúng đến mili giây
~~~

Một test chỉ assert “INSERT không ném exception” không phát hiện lỗi đảo <code>tenantId</code> và <code>customerId</code> vì cả hai là String.

### 22.3. Test NULL và UNSET

1. Insert một profile có <code>display_name="Old"</code> và <code>phone="123"</code>.
2. Bind update đổi display_name, dùng <code>unset</code> cho phone.
3. Assert phone vẫn là 123.
4. Bind update khác dùng <code>setToNull</code> cho phone.
5. Assert phone trở thành null/không có value theo CQL read semantics.
6. Dùng test database cô lập và không tùy tiện giảm <code>gc_grace_seconds</code> để xóa tombstone.

### 22.4. Test invalid datatype và missing key

Tạo test cố bind String vào cột <code>timestamp</code>/<code>uuid</code> qua typed setter không tương thích và xác minh lỗi được phân loại. Truy vấn thiếu partition-key component cần được Cassandra từ chối hoặc chứng minh cần chiến lược khác, không được xem query trả rỗng là thành công.

### 22.5. Test retry với stable ID

Hai lần bind cùng logical event ID, timestamp, tenant/customer/bucket và payload; assert row cuối chỉ có một primary key và đúng trạng thái mong muốn. Sau đó thử cố ý sinh UUID mới ở retry, quan sát tạo thêm row trong môi trường test để giải thích vì sao stable ID là bắt buộc.

### 22.6. Test kết quả ghi chưa xác định

Trong môi trường fault-injection, làm đứt network sau khi gửi write, trước khi nhận ACK, rồi đọc lại theo primary key/CL phù hợp để đối soát. Không chạy tình huống phá kết nối trên Cassandra production. Test một node không chứng minh độ bền/quorum khi mất cả replica/DC.

## 23. Lỗi thường gặp khi prepare và bind

| Biểu hiện / exception | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| CQL syntax error lúc prepare | Sai cú pháp, tên bảng/cột, keyword | Kiểm tra CQL và keyspace đúng |
| InvalidQueryException thiếu partition key | WHERE không theo key schema | Thiết kế query/bảng phù hợp |
| Codec not found / conversion error | Java value không có codec đúng CQL type | Kiểm tra schema, type, codec registry |
| IllegalArgumentException với marker name | Bind marker không tồn tại hoặc sai tên | Xem prepared variable definitions |
| Invalid number of bound values | Số markers và số values khác nhau | Dùng named builder hoặc review indexes |
| Timeout lúc prepare | Cassandra unavailable/overloaded | Kiểm tra contact points, DC, deadline |
| UNPREPARED từ node | Node chưa có/đã quên statement ID | Quan sát driver reprepare, reconnect |
| Schema đổi sau deploy | Metadata/type mismatch | Expand-contract migration, rolling deploy |
| Bound statement dùng lại sai values | Mutable builder chia sẻ hoặc sai reference | Tạo builder trong method |
| Null key/UNSET WHERE key | Primary key không hợp lệ | Validate required fields |
| Timeout sau INSERT | Unknown outcome | Stable key và readback/reconciliation |
| Counter tăng hai lần | Retry lệnh không idempotent | Deduplication/đổi thiết kế counter |
| Hàng loạt query timeout một tenant | Hot partition/large partition | Kiểm tra partition sizing/TTL/tombstones |
| Rất nhiều prepared IDs | CQL text shape sinh động, không reuse | Whitelist query templates/caching policy |
| Query đúng nhưng nhiều round trips | Page size/fan-out, nhiều bucket | Limit, paging, batching có giới hạn |
| CL không khả dụng | RF, replicas/down DC không đáp ứng | Xác minh topology và CL |

### 23.1. Những câu hỏi debug phải trả lời

1. CQL text nào được prepare? Có fully qualified keyspace không?
2. Prepared marker definitions có bao nhiêu, tên/type gì?
3. Mỗi bind value Java thực sự có type nào?
4. Có trường nào là NULL/UNSET không? Có phải primary key không?
5. Query có đủ partition key cho routing không?
6. Contact points và local DC có đúng với deployment không?
7. Request dùng consistency/timeout/idempotence gì?
8. Có retry hay speculative execution nào không?
9. Nếu schema vừa migration, các node có schema agreement chưa?
10. Kết quả thất bại là network failure, syntax error, codec issue hay key mismatch?

### 23.2. Truy vết không tiết lộ dữ liệu nhạy cảm

Theo dõi operation names như <code>activity.insert</code>, <code>activity.recent</code>, loại exception, thời gian chờ, số lần retry, CL và host/coordinator khi phù hợp. **Không** log nguyên CQL có literal secrets, toàn bộ payload JSON, tokens, password, số điện thoại hoặc ID người dùng vào metric labels. Prepared statements giảm việc nhúng values vào CQL string, nhưng application vẫn phải kiểm soát tracing và log binding values.

## 24. Quan sát prepared cache, latency và hiệu quả định tuyến

Một danh sách metric tối thiểu:

| Tầng | Dữ liệu cần quan sát |
|---|---|
| Java application | Request p50/p95/p99, error ratio, timeout, retry rate |
| Driver | In-flight requests, pool connections, coordinator latency, reconnect, prepared/reprepare events |
| Cassandra server | Read/write latency, pending tasks, dropped messages, CPU/GC/disk |
| Partition | Hot keys, partition size, tombstone scans, số bucket truy cập |
| CQL | Prepared query shape count, consistency level, paging/fan-out |
| Data correctness | Event replay counts, duplicate key attempts, projection lag/mismatch |
| Schema migration | Schema agreement, failed prepares, old/new model reconciliation |

Prepared metadata giúp driver hiểu bind variables, nhưng không có một SQL-style <code>EXPLAIN</code> chung giống mọi RDBMS để đảm bảo query tối ưu. Có thể dùng Cassandra tracing/driver metrics/system tables/nodetool tùy phiên bản, kết hợp phân tích partition-key restrictions và benchmark trên dữ liệu đại diện.

### 24.1. Benchmark nên đo gì?

Thí nghiệm với 10.000 khách × 20 event/ngày và một khách nóng có 300.000 event/ngày. So sánh:

- Prepare một lần, bind nhiều lần **vs** prepare trong mỗi request.
- Statement có đủ partition key **vs** query shape không hợp key (không chạy full scan trên production).
- Named markers **vs** positional markers về độ dễ bảo trì; không mặc định hiệu năng khác lớn.
- <code>SELECT</code> chỉ các cột cần vs trả payload lớn.
- Page size 20/100 và fan-out 1/12 bucket.
- RF/CL và topology đại diện production khi đánh giá failover.

Kết quả cần có p95/p99, throughput, server load, số kết nối, số reprepare, số bytes và sai lệch dữ liệu. Không dùng một latency đơn lẻ để kết luận một cách bind luôn tốt hơn cách khác.

### 24.2. Hot partition không được sửa bằng cache prepared

Nếu toàn bộ tenant/customer có một partition với hàng triệu row, <code>PreparedStatement</code> chỉ giảm chi phí prepare; hotspot vẫn tồn tại. Hãy tính partition sizing/time buckets và workload distribution trước, rồi mới tối ưu pool/query overhead.

## 25. Ma trận anti-pattern và phương án thay thế

| Anti-pattern | Hệ quả | Cách đúng |
|---|---|---|
| Nối user input vào CQL | Injection, escaping/type errors | Bind markers |
| Prepare query chứa literal ID mỗi request | Nhiều query shapes, overhead | CQL ổn định, prepare/reuse |
| Tạo CqlSession mỗi HTTP request | Pool/handshake/metadata overhead | Singleton session |
| Đóng session sau execute | Các request khác lỗi | Spring/lifecycle owner đóng khi shutdown |
| Chia sẻ BoundStatementBuilder mutable | Values trộn giữa requests | Builder mới mỗi call |
| Bind nhầm tenant và customer | Ghi/query sai partition, leak data | Named markers/validation/test |
| Dùng String cho mọi timestamp/UUID | Codec mismatch, logic sai | Instant/UUID đúng schema |
| Dùng Double cho tiền tệ chính xác | Sai số | BigDecimal hoặc bigint cents |
| Dùng NULL khi muốn giữ nguyên field | Tombstone/xóa dữ liệu | UNSET theo contract |
| UNSET hoặc null ở partition key | Query/write không hợp lệ | Validate mọi key field |
| Bỏ partition key trong SELECT | CQL bị từ chối hoặc scan | Read model/partition-local query |
| Tin rằng prepared tự tạo index | Query vẫn kém | Thiết kế partition/clustering |
| Auto retry counter | Tăng lặp | Idempotency/deduplication |
| Sinh event UUID mới khi retry | Duplicate logical events | Stable source event ID |
| Tính bucket từ lúc consumer xử lý | Replay sang partition khác | Bucket từ event occurredAt |
| Coi timeout = chưa ghi | Retry tạo hiệu ứng lặp | Unknown outcome và reconciliation |
| Coi reprepare tự sửa migration | Schema/type vẫn sai | Expand-contract/backfill |
| Lấy toàn ResultSet thành List không giới hạn | JVM memory tăng | Limit/paging/stream |
| Gộp batch hàng triệu writes | Coordinator/batch overhead | Bounded async concurrency |
| Mark idempotent(true) cho mọi write | Speculative/retry không an toàn | Phân loại command |
| Giữ CQL không prefix keyspace nhiều môi trường | Prepare/execute sai bảng | Fully qualified hoặc fixed keyspace |
| Chỉ mock driver khi test | Không xác nhận codec, schema | Testcontainers/integration |
| Ghi JSON/PII vào log bind parameters | Lộ dữ liệu | Log metadata/operation names có kiểm soát |

## 26. Bài thực hành: Java ActivityStore dùng prepared statements

**Bối cảnh:** ứng dụng Java nhận OrderCreated/PaymentCompleted events. MongoDB lưu Order và event source, Cassandra lưu danh sách hoạt động theo khách/tháng; Redis làm cache, Neo4j làm graph quan hệ. Cassandra được dùng như **read model có thể dựng lại**.

### Phần A — Thiết kế schema và query shape

Định nghĩa:

~~~text
activity_app.activities_by_customer_month
  partition key:
    tenant_id + customer_id + bucket_yyyymm
  clustering:
    occurred_at DESC + event_id DESC
  regular columns:
    event_type + order_id + payload_json + total_cents
~~~

Viết:

1. CQL <code>CREATE KEYSPACE</code> cho test một node và production theo DC/RF thực tế.
2. CQL <code>CREATE TABLE</code>.
3. Prepared INSERT với đủ chín bind markers.
4. Prepared SELECT với tenant/customer/bucket và LIMIT.
5. Prepared UPDATE chỉ đổi một optional field.
6. SELECT đọc một event cụ thể trong một partition.

### Phần B — Java port và repository

~~~java
interface ActivityStore {
    void append(ActivityEvent event);

    List<ActivityView> latest(
            String tenantId,
            String customerId,
            int yearMonth,
            int limit);

    boolean exists(
            String tenantId,
            String customerId,
            int yearMonth,
            Instant occurredAt,
            UUID eventId);
}
~~~

Yêu cầu:

- Chỉ một <code>CqlSession</code> theo lifecycle Spring.
- <code>PreparedStatement</code> được khởi tạo một lần/reuse.
- Mỗi call tạo <code>BoundStatement</code> độc lập.
- Có cả ví dụ positional và named binding.
- Bound values đúng Java↔CQL types và partition key.
- <code>limit</code> được validate, đọc đúng projection.
- Sự kiện được retry giữ cùng event ID, event time, tenant/customer và bucket.
- Chọn CL theo RF/số node và RPO/latency của read model.

### Phần C — Ma trận kiểu và dữ liệu thiếu

| Tình huống | Kết quả cần chứng minh |
|---|---|
| UUID v4 vào cột uuid | Bind/round-trip đúng |
| String vào cột uuid bằng setter không phù hợp | Codec/type error rõ |
| Instant có nano không chia hết cho mili giây | Giải thích precision khi round-trip |
| BigDecimal/Long trong cột tương ứng | Không mất độ chính xác ngoài contract |
| UNSET optional phone | Giữ giá trị cũ |
| NULL optional phone | Xóa giá trị theo CQL semantics |
| NULL/UNSET partition-key field | Không được ghi/query hợp lệ |
| List/Set/Map | Element codec và order/duplicate semantics đúng |
| Hai String tenant/customer bị đảo | Test phát hiện sai partition |
| Query thiếu bucket | CQL từ chối hoặc không phải đường đọc hợp lệ |

### Phần D — Concurrent clients và failover

1. Gửi 1000 request đồng thời dùng cùng CqlSession/PreparedStatement.
2. Đảm bảo không dùng chung mutable BoundStatementBuilder.
3. Thử timeout sau INSERT và đối soát theo stable primary key.
4. Thử counter update lặp hai lần để thấy tại sao không idempotent.
5. Restart một node trong môi trường test phù hợp, quan sát prepared reprepare.
6. Thay schema trong staging, ghi lại ảnh hưởng tới prepared metadata và mapper.
7. Tạo hot partition, đo read latency/partition size so với schema có bucket.

### Phần E — Report

| Nội dung | Bằng chứng |
|---|---|
| Query shapes | CQL có bind markers và partition key rõ |
| Binding | Positional/named, thứ tự/type, validation |
| Mapping | Java↔CQL table, nullable fields, round-trip |
| Resources | CqlSession/PreparedStatement lifecycle |
| Concurrency | Singleton session, new BoundStatement per operation |
| Schema | Compatibility và migration/reprepare |
| Correctness | Stable IDs, time bucket, idempotency, LWT khi cần |
| Resilience | Timeout, retry, unknown outcome |
| Performance | Prepared reuse, routing, paging, p95/p99 |
| Security | Không nối CQL input, không log secrets |
| Testing | Cassandra Testcontainers và fault-injection có kiểm soát |

**Tiêu chí đạt:** đọc/ghi đúng partition với prepared values hợp kiểu, không bị đảo tenant/customer, phân biệt null/UNSET, reuse statements an toàn giữa các thread, retry không tự tạo duplicate logical event và có test Cassandra thật chứng minh kết quả.

## 27. Câu hỏi tự đánh giá

1. SimpleStatement, PreparedStatement và BoundStatement khác nhau như thế nào?
2. Khi gọi <code>session.prepare</code>, câu lệnh đã ghi dữ liệu chưa?
3. Vì sao một PreparedStatement có thể dùng lại với nhiều tenant/customer khác nhau?
4. Bind markers theo vị trí khác named markers ở lỗi nào dễ mắc nhất?
5. Nếu hai field đều là String nhưng bị đảo, driver có nhất thiết ném exception không?
6. Làm sao kiểm tra một BoundStatement có đủ composite partition key?
7. Prepared metadata giúp token-aware routing ra sao?
8. Vì sao query thiếu partition key không được cứu chỉ bằng prepare?
9. Vì sao giữ một BoundStatementBuilder mutable trong Spring singleton là nguy hiểm?
10. CqlSession nên tồn tại theo request hay lifecycle ứng dụng?
11. Tại sao không nên đóng CqlSession ở cuối repository method?
12. Với CQL timestamp, Instant có bảo toàn nano precision không?
13. CQL date, time và timestamp khác nhau như thế nào?
14. UUID v4 và timeuuid có thể dùng thay nhau không?
15. Khi nào dùng bigint cents thay vì decimal?
16. Blob tương ứng Java type nào và ByteBuffer có rủi ro lifecycle gì?
17. CQL list/set/map được ánh xạ bằng collection types nào?
18. UDT và tuple khác nhau về name/order của fields?
19. Custom codec có tự tạo constraint hoặc index không?
20. NULL và UNSET khác nhau thế nào khi UPDATE?
21. Vì sao UNSET không thể được dùng thay thế một partition key hợp lệ?
22. Khi row có bigint null, vì sao cần kiểm tra isNull trước getLong?
23. Row mapper cần xử lý CQL alias và projection như thế nào?
24. Vì sao prepare trong mỗi HTTP request vẫn không phải pattern tốt dù driver có cache?
25. Khi node restart, UNPREPARED và reprepare liên quan gì?
26. Vì sao reprepare không tự sửa schema migration đổi partition key?
27. Tại sao CQL text không fully qualified có nguy cơ trỏ sai keyspace?
28. Page size khác CQL LIMIT như thế nào?
29. Paging state có bảo đảm snapshot khi dữ liệu đang thay đổi không?
30. Trong query đa bucket, vì sao một paging state không đủ biểu diễn cursor tổng?
31. Driver executeAsync có tự giảm tải cho một hot partition không?
32. Vì sao một write timeout vẫn có thể đã áp dụng?
33. Khi retry cùng event, những field nào phải giữ bất biến để không đổi primary key?
34. Vì sao không nên đánh dấu counter increment là idempotent?
35. Set/INSERT có TTL có luôn idempotent dưới retry không?
36. LWT IF NOT EXISTS có chi phí/bảo đảm khác normal INSERT như thế nào?
37. Logged batch có thay thế transaction MongoDB hoặc Redis không?
38. Consistency level khác replication factor và fsync ra sao?
39. Test mock CqlSession không xác minh được những ngữ nghĩa nào?
40. Một query prepared chạy chậm do partition lớn thì cần tối ưu những gì ngoài prepare?

**Kết luận:** Trong Java Cassandra, **PreparedStatement** mô tả query shape và metadata được tái sử dụng; **BoundStatement** mang các giá trị của từng lần thực thi; **CqlSession** quản lý kết nối/topology theo vòng đời ứng dụng. Binding theo vị trí hoặc tên giúp tách dữ liệu khỏi cú pháp CQL, giảm lỗi injection và hỗ trợ encode đúng kiểu, nhưng yêu cầu thiết kế **partition key** vẫn không thay đổi. Ánh xạ Java–CQL phải tôn trọng kiểu số, UUID, thời gian, collections, nullable fields và khác biệt giữa **NULL** với **UNSET**. Dùng prepared statements có quản lý, validation trước bind, timeout/idempotency phù hợp và kiểm thử Cassandra thật là nền tảng để truy cập wide-column an toàn, có thể quan sát và vận hành cùng các kho NoSQL khác.
