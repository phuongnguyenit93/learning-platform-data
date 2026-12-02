# Địa chỉ kết nối, cơ sở dữ liệu, không gian khóa và thông tin xác thực

> **Chương:** Kết nối và cấu hình  
> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`  
> **Bối cảnh:** Ứng dụng Java truy cập kho dữ liệu NoSQL dạng document, key-value, wide-column và graph qua MongoDB, Redis, Cassandra và Neo4j. Bài này hướng dẫn xác định đúng **địa chỉ kết nối**, **phạm vi dữ liệu đích**, **danh tính truy cập** và **kênh truyền an toàn** trước khi viết các thao tác đọc/ghi.

Một lệnh `find` hoặc `GET` đúng cú pháp vẫn có thể trả sai dữ liệu nếu ứng dụng đang kết nối nhầm môi trường, chọn nhầm database, truy cập sai keyspace hay đăng nhập bằng tài khoản có quyền không phù hợp. Vì vậy, cấu hình kết nối phải là **hợp đồng có thể kiểm chứng**, từ môi trường phát triển đến production.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **endpoint/topology**, **database/keyspace/namespace**, **principal** và **quyền truy cập**; không dùng một tên “database” chung cho cả bốn sản phẩm.
2. Đọc được connection URI, contact point, driver option và cấu hình TLS của MongoDB, Redis, Cassandra, Neo4j.
3. Khởi tạo client Java theo vòng đời phù hợp, xác minh kết nối và đóng tài nguyên đúng cách.
4. Đưa thông tin xác thực qua môi trường hoặc secret manager thay vì mã nguồn; biết yêu cầu TLS và quyền tối thiểu.
5. Khoanh vùng các lỗi phổ biến: sai DNS/port, sai database hoặc keyspace, sai authentication database, thiếu local datacenter, đọc nhầm Redis logical DB, thiếu quyền, chứng chỉ không hợp lệ.
6. Kiểm thử rằng ứng dụng thật sự đang làm việc với đúng cụm và đúng dữ liệu, kể cả sau failover hay đổi cấu hình.

## 2. Bốn thành phần của một cấu hình kết nối

Một cấu hình cần trả lời bốn câu hỏi độc lập:

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Địa chỉ và topology** | Kết nối đến máy chủ/cụm nào, bằng giao thức và cổng nào? | DNS SRV của MongoDB, Redis Cluster, danh sách contact point Cassandra, Neo4j routing URI |
| **Phạm vi dữ liệu** | Đọc/ghi vào database, keyspace, key prefix hay graph database nào? | MongoDB `orders`, Cassandra `commerce`, Redis `orders:prod:*`, Neo4j `commerce` |
| **Thông tin xác thực** | Danh tính nào chứng minh với máy chủ? | Username/password, SCRAM, token hoặc cơ chế khác được triển khai hỗ trợ |
| **Vận chuyển an toàn và quyền** | Dữ liệu trên đường truyền được bảo vệ ra sao, tài khoản được phép làm gì? | TLS, CA được tin cậy, role chỉ đọc/ghi trong namespace cần thiết |

Các thành phần liên quan nhưng **không thay thế cho nhau**. Đăng nhập thành công chưa có nghĩa là có quyền truy vấn một collection hoặc keyspace. Chọn database đúng chưa có nghĩa là server đó thuộc môi trường production. Có TLS nhưng tắt kiểm tra chứng chỉ vẫn không bảo đảm danh tính máy chủ.

### Sơ đồ luồng thiết lập kết nối

```mermaid
flowchart TD
    A[Ứng dụng Java khởi động] --> B[Đọc cấu hình môi trường]
    B --> C[Kiểm tra tên môi trường và namespace]
    C --> D[Phân giải endpoint và chọn giao thức]
    D --> E[TLS và xác minh chứng chỉ]
    E --> F[Xác thực danh tính]
    F --> G[Kiểm tra quyền với namespace đích]
    G --> H[Khởi tạo client hoặc pool dùng lại]
    H --> I[Readiness check bằng thao tác an toàn]
    I --> J[Thực thi đọc và ghi theo hợp đồng]
```

Trong triển khai thực tế, driver có thể khởi tạo đối tượng client trước khi thiết lập kết nối vật lý; vì vậy khởi tạo thành công **chưa chứng minh** endpoint sẵn sàng hoặc thông tin xác thực đúng. Muốn kiểm tra, phải chạy một lệnh xác minh phù hợp.

## 3. Khác biệt về database và namespace giữa bốn hệ

| Công nghệ | Đơn vị kết nối | Đơn vị logic dữ liệu | Chọn đích trong ứng dụng | Cần chú ý |
| --- | --- | --- | --- | --- |
| **MongoDB** (document) | Replica set/sharded deployment qua URI | Database → collection → document | `client.getDatabase("orders").getCollection("purchases")` | `authSource` (database xác thực) có thể **khác** database đọc/ghi |
| **Redis** (key-value) | Redis standalone, Sentinel hoặc Cluster | Các key trong logical database; prefix là quy ước phân nhóm | `SELECT n` ở standalone nếu được hỗ trợ; key như `orders:prod:42` | Redis Cluster chỉ hỗ trợ **logical database 0**; prefix **không phải** ranh giới phân quyền |
| **Cassandra** (wide-column) | Cụm Cassandra qua CQL native protocol, contact points | Keyspace → table → partition/row | `session` với keyspace mặc định hoặc CQL tên đầy đủ `keyspace.table` | Keyspace định nghĩa replication; contact point **không** quyết định duy nhất nơi lưu dữ liệu |
| **Neo4j** (graph) | Neo4j server/cluster qua Bolt, có thể qua routing | Graph database → nodes/relationships | `SessionConfig.forDatabase("commerce")` | URI routing và tên database là hai lựa chọn riêng; database có thể cần được tạo trước |

**Quy tắc:** Chỉ cho phép truy cập namespace được cấu hình và cấp quyền. Đừng lấy tên database, keyspace hoặc key prefix chưa kiểm chứng từ đầu vào của người dùng rồi dùng để chọn nơi lưu dữ liệu. Tên namespace không phải cơ chế phân quyền cho từng tenant; phải áp dụng kiểm soát quyền riêng.

### 3.1. Hai loại “database” dễ nhầm lẫn

- MongoDB: Một database chứa các collection; URI có thể chứa tên database mặc định, nhưng Java vẫn có thể gọi `getDatabase("anotherDb")` nếu tài khoản được phép. **Database xác thực** được xác định qua `authSource` (hoặc mặc định của cơ chế/URI), không nhất thiết là nơi dữ liệu nghiệp vụ được lưu.
- Redis: “DB 0/1/2” là logical database trong một server standalone, không tương đương MongoDB database hay Cassandra keyspace. Redis Cluster không cho dùng `SELECT` để chuyển sang DB khác; dữ liệu phải phân nhóm bằng key naming và mô hình cluster phù hợp.
- Cassandra: Keyspace định nghĩa không gian đặt table cùng chiến lược replication. Chuyển keyspace làm thay đổi tên đích CQL, **không** chuyển sang một server độc lập.
- Neo4j: Một DBMS có thể lưu nhiều graph database; ứng dụng chọn database ở session. Một kết nối mạng có thể được định tuyến đến các thành viên cluster khác nhau.

## 4. Mẫu cấu hình theo môi trường

Đặt một cấu hình logic cho mỗi môi trường để tránh lẫn endpoint và phạm vi dữ liệu. Ví dụ minh họa (giá trị không phải địa chỉ có thể kết nối thực tế):

```yaml
storage:
  environment: production
  mongodb:
    uri: "${MONGODB_URI}"
    database: "orders"
    authDatabase: "admin"
  redis:
    uri: "${REDIS_URI}"
    keyPrefix: "orders:prod:"
    logicalDatabase: 0
  cassandra:
    contactPoints: "${CASSANDRA_CONTACT_POINTS}"
    localDatacenter: "dc1"
    keyspace: "commerce"
  neo4j:
    uri: "${NEO4J_URI}"
    database: "commerce"
```

Đây là **sơ đồ cấu hình ứng dụng tự thiết kế**, không phải file chuẩn mà cả bốn Java driver tự đọc. Ứng dụng phải ánh xạ các trường đó vào API của từng driver. Cú pháp `${...}` chỉ minh họa placeholder được hệ thống cấu hình/triển khai thay thế, không bảo đảm tự được xử lý trong mọi thư viện Java.

Các giá trị cần được xác thực ngay khi startup:

- `environment` thuộc tập được cho phép; production chỉ dùng những endpoint đã được cấp phát cho production.
- Database/keyspace/prefix không rỗng và thỏa quy ước đặt tên; không âm thầm dùng tên database mặc định của driver.
- Secret và endpoint TLS đúng định dạng; URI không chứa password chưa được percent-encode nếu nhà cung cấp cho phép đưa password trong URI.
- Timeout, pool size và mức retry được khai báo; app thất bại rõ ràng khi thiếu cấu hình bắt buộc.
- Tài khoản chỉ có quyền cần thiết và được tách giữa read-only, writer và admin/migration nếu yêu cầu.

**Không commit file chứa credential thật, private key hoặc token.** Dùng secret manager của nền tảng, environment variables do runtime cung cấp hoặc cơ chế identity được driver/server hỗ trợ. Với biến môi trường, nhớ rằng bảo vệ quyền truy cập máy, process và hệ thống deployment vẫn rất quan trọng.

## 5. MongoDB: URI, database đích và authentication database

### 5.1. Địa chỉ MongoDB

Hai dạng URI thường gặp:

```text
mongodb://db1.example.internal:27017,db2.example.internal:27017,db3.example.internal:27017/?replicaSet=rs0
mongodb+srv://cluster.example.net/?retryWrites=true&w=majority
```

- `mongodb://` thường liệt kê một hoặc nhiều host/port; cấu hình replica set và TLS tùy cách triển khai.
- `mongodb+srv://` dùng DNS SRV để khám phá host và có thể đọc TXT option; phiên bản driver hỗ trợ truy vấn SRV. SRV URI mặc định bật TLS theo quy tắc driver, nhưng vẫn cần trust store/chứng chỉ hợp lệ.
- `/orders` trong URI có thể xác định database mặc định/đích xác thực tùy cấu hình. Ứng dụng vẫn nên gọi `getDatabase("orders")` rõ ràng.
- Tùy chọn `authSource=admin` xác định database xác thực cho cơ chế username/password thông thường; không có nghĩa các collection nghiệp vụ nằm trong `admin`.
- Tham số timeout, read/write concern, server selection và pool có tác động tới khả năng failover và hành vi đọc/ghi; chúng không thay thế kiểm tra namespace.

Ví dụ cấu hình từ môi trường:

```text
MONGODB_URI=mongodb+srv://cluster.example.net/?retryWrites=true&w=majority
MONGODB_DATABASE=orders
MONGODB_AUTH_DB=admin
MONGODB_USER=orders_app
MONGODB_PASSWORD=<secret-injected-by-runtime>
```

Không đưa password thật vào ví dụ, log hoặc thông báo lỗi. Khi cần đặt credential trong URI, các ký tự đặc biệt phải được percent-encode đúng cách; cách ít nhầm lẫn hơn là cấu hình credential bằng API driver.

### 5.2. Java Sync Driver: chọn đúng database

```java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.MongoCredential;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoDatabase;
import org.bson.Document;

import java.util.concurrent.TimeUnit;

String uri = requireEnv("MONGODB_URI");
String databaseName = requireEnv("MONGODB_DATABASE");
String authDatabase = requireEnv("MONGODB_AUTH_DB");
String username = requireEnv("MONGODB_USER");
char[] password = requireEnv("MONGODB_PASSWORD").toCharArray();

MongoCredential credential =
    MongoCredential.createCredential(username, authDatabase, password);

MongoClientSettings settings = MongoClientSettings.builder()
    .applyConnectionString(new ConnectionString(uri))
    .credential(credential)
    .applyToClusterSettings(builder ->
        builder.serverSelectionTimeout(5, TimeUnit.SECONDS))
    .build();

try (MongoClient mongoClient = MongoClients.create(settings)) {
    MongoDatabase database = mongoClient.getDatabase(databaseName);

    // Chạy lệnh thực để kiểm tra kết nối/xác thực.
    database.runCommand(new Document("ping", 1));

    var orders = database.getCollection("orders");
    long matching = orders.countDocuments(
        new Document("status", "PAID")
    );
    // Không log toàn bộ thông tin kết nối hoặc credential.
}
```

`requireEnv` là helper do ứng dụng tự viết: ném lỗi khi biến môi trường thiếu/rỗng. Trong dịch vụ chạy lâu dài, thường khởi tạo **một `MongoClient` được dùng lại** trong suốt vòng đời ứng dụng vì driver quản lý connection pool; không tạo client mới cho từng HTTP request. Ví dụ `try` trên minh họa vòng đời khởi tạo/đóng của một ứng dụng thử nghiệm.

**Lưu ý:** `countDocuments` có thể tốn chi phí trên collection lớn; nó chỉ minh họa thao tác với đích dữ liệu. Để kiểm tra readiness, một lệnh `ping` hoặc kiểm tra nhẹ theo hợp đồng dịch vụ phù hợp hơn. Nếu cần kiểm tra quyền đọc collection, dùng truy vấn có giới hạn và được phép.

## 6. Redis: endpoint, logical DB và key prefix

### 6.1. URI và lựa chọn topology

```text
redis://redis.example.internal:6379/0
rediss://redis.example.internal:6380/0
```

- `redis://` là TCP không yêu cầu TLS từ URI; `rediss://` dùng TLS theo quy ước của các client hỗ trợ.
- Với ACL, Redis có thể xác thực theo **username/password**; một số cấu hình cũ chỉ sử dụng password. Không mặc định mọi Redis triển khai có chung cách xác thực.
- `/0` đại diện logical DB 0 trong kết nối mà driver hỗ trợ. Với **Redis Cluster**, chỉ DB 0; dùng cấu hình cluster-aware client để biết topology và xử lý redirect `MOVED`/`ASK`.
- Với **Sentinel**, client cần cấu hình Sentinel endpoints và tên master để phát hiện master hiện tại. Sentinel, Cluster và standalone là các cách kết nối khác nhau; không thay endpoint đơn lẻ rồi kỳ vọng tự hiểu topology.

### 6.2. Java với Lettuce ở chế độ standalone

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;

String redisUriText = requireEnv("REDIS_URI");
// Ví dụ giá trị từ secret manager: rediss://.../0
RedisURI redisUri = RedisURI.create(redisUriText);

RedisClient redisClient = RedisClient.create(redisUri);
try {
    try (StatefulRedisConnection<String, String> connection =
             redisClient.connect()) {

        String response = connection.sync().ping();
        if (!"PONG".equals(response)) {
            throw new IllegalStateException("Redis ping failed");
        }

        // Key prefix là quy ước của ứng dụng.
        String key = requireEnv("REDIS_KEY_PREFIX") + "session:42";
        connection.sync().setex(key, 300, "example-value");
        String value = connection.sync().get(key);
    }
} finally {
    redisClient.shutdown();
}
```

Trong ứng dụng server, **`RedisClient` được dùng lại** và các connection được quản lý theo khối lượng công việc. Lettuce có thể hỗ trợ dùng chung connection cho nhiều lệnh thông thường, nhưng thao tác có trạng thái (transaction, blocking command, pub/sub) cần thiết kế connection phù hợp. Không đóng client sau từng request.

### 6.3. Prefix không phải database và cũng không phải phân quyền

Giả sử có hai nhóm key:

```text
orders:prod:order:104
orders:test:order:104
```

Nếu cả hai nằm trong DB 0 cùng một Redis server, chúng chỉ được phân biệt bằng tên. Một lỗi ghép prefix có thể khiến môi trường test sửa dữ liệu production. Một prefix khác cũng **không ngăn được truy cập** nếu ACL không hạn chế key pattern.

Cần thực hiện song song:

1. Dùng Redis instance/cluster và credential tách biệt theo môi trường khi thích hợp.
2. Có hàm tạo key duy nhất, kiểm tra prefix và hạn chế quyền bằng Redis ACL (ví dụ pattern key) theo nhu cầu.
3. Với Redis Cluster, các thao tác nhiều key thường yêu cầu các key thuộc cùng **hash slot**; có thể cân nhắc hash tag như `order:{104}:meta` và `order:{104}:items` nếu thực sự cần thao tác liên quan, đồng thời phân tích nguy cơ tập trung tải vào một slot.
4. Chọn TTL, eviction policy và persistence theo hợp đồng dữ liệu; `PING` thành công không chứng minh dữ liệu ghi sẽ sống sót sau crash.

Nếu mục tiêu là cache, prefix giúp tổ chức. Nếu Redis là nguồn dữ liệu quan trọng, đòi hỏi cơ chế bền vững và kiểm chứng failover tương ứng.

## 7. Cassandra: contact point, local datacenter, keyspace và CQL credentials

### 7.1. Contact point không phải vị trí duy nhất của dữ liệu

Cassandra lưu các partition trên nhiều replica theo chiến lược replication của keyspace. Java driver dùng contact point để khám phá topology, sau đó chọn coordinator theo load-balancing policy, datacenter và consistency level.

Các tham số cơ bản:

```text
CASSANDRA_HOST=cassandra-1.example.internal
CASSANDRA_PORT=9042
CASSANDRA_LOCAL_DC=dc1
CASSANDRA_KEYSPACE=commerce
CASSANDRA_USER=commerce_app
CASSANDRA_PASSWORD=<secret-injected-by-runtime>
```

- **Port 9042** là cổng CQL native protocol thường dùng; cần lấy cổng thực tế từ triển khai.
- **`localDatacenter`** ảnh hưởng lựa chọn node và routing. Sai tên DC có thể làm kết nối thất bại hoặc hoạt động sai kỳ vọng.
- **Keyspace** định nghĩa không gian bảng và replication. Cần tạo keyspace/table trước bằng quy trình schema migration/DBA thích hợp; chọn keyspace không tự tạo nó.
- Một ứng dụng có thể chỉ định tên đầy đủ `commerce.orders_by_customer` thay vì dùng default keyspace, nhưng cần nhất quán để tránh query nhầm nơi.
- Với dịch vụ managed Cassandra hoặc Apache Cassandra khác phiên bản, cú pháp TLS/authentication và driver config cần điều chỉnh theo nhà cung cấp.

### 7.2. Java với Cassandra Java Driver 4

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.CqlIdentifier;

import java.net.InetSocketAddress;

String host = requireEnv("CASSANDRA_HOST");
int port = Integer.parseInt(requireEnv("CASSANDRA_PORT"));
String localDc = requireEnv("CASSANDRA_LOCAL_DC");
String keyspace = requireEnv("CASSANDRA_KEYSPACE");

try (CqlSession session = CqlSession.builder()
        .addContactPoint(new InetSocketAddress(host, port))
        .withLocalDatacenter(localDc)
        .withAuthCredentials(
            requireEnv("CASSANDRA_USER"),
            requireEnv("CASSANDRA_PASSWORD"))
        .withKeyspace(CqlIdentifier.fromCql(keyspace))
        .build()) {

    var prepared = session.prepare(
        "SELECT order_id FROM orders_by_customer " +
        "WHERE customer_id = ? LIMIT 1"
    );

    // UUID customerId được lấy từ ngữ cảnh nghiệp vụ hợp lệ.
    var rows = session.execute(prepared.bind(customerId));
    var firstRow = rows.one();
}
```

`customerId` là biến `UUID` do caller cung cấp; `requireEnv` là helper ứng dụng tự định nghĩa. Bảng `orders_by_customer` cần tồn tại và truy vấn phải phù hợp partition key của bảng thực tế. Trong production, thường khai báo nhiều contact point hoặc sử dụng cơ chế discovery/chuyên biệt của dịch vụ managed; cấu hình TLS và trust chain phải theo cluster thực tế.

**Điểm quan trọng:** `CqlSession` là đối tượng **nặng, dùng lại và thread-safe** theo mục đích API driver. Không tạo session mới mỗi request. Cấu hình connection pool, request timeout, TLS và retry nên tập trung tại tầng bootstrap/driver config, tránh để business code ghép chuỗi connection thủ công.

## 8. Neo4j: routing URI, database và quyền truy cập graph

Neo4j Java Driver dùng giao thức Bolt. Hai loại URI nên phân biệt:

```text
neo4j+s://graph.example.internal:7687
bolt+s://graph-node.example.internal:7687
```

- `neo4j://` là chế độ định tuyến (routing) phù hợp khi driver cần khám phá topology; `bolt://` là kết nối trực tiếp đến endpoint chỉ định.
- Hậu tố `+s` yêu cầu TLS với chứng chỉ được CA tin cậy xác minh, còn `+ssc` chấp nhận chứng chỉ tự ký theo chế độ tương ứng. Trong production ưu tiên cấu hình TLS được xác minh danh tính máy chủ.
- Chọn database riêng bằng `SessionConfig.forDatabase("commerce")`; hostname/port **không** chứa đủ thông tin để chọn graph database.
- Routing dùng để chọn server theo loại truy vấn, nhưng không thay thế session/transaction đúng cách hoặc bảo đảm snapshot qua nhiều request.
- `neo4j+s://` không tạo database mới; database/role cần được cấp phát từ trước theo mô hình vận hành.

### Java Driver: Driver dùng lại, Session ngắn hạn

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

String uri = requireEnv("NEO4J_URI");
String databaseName = requireEnv("NEO4J_DATABASE");

try (Driver driver = GraphDatabase.driver(
        uri,
        AuthTokens.basic(
            requireEnv("NEO4J_USER"),
            requireEnv("NEO4J_PASSWORD")))) {

    // Kiểm tra được kết nối và xác thực.
    driver.verifyConnectivity();

    try (Session session = driver.session(
            SessionConfig.forDatabase(databaseName))) {

        long result = session.executeRead(tx ->
            tx.run("RETURN 1 AS ok")
                .single()
                .get("ok")
                .asLong()
        );
        if (result != 1L) {
            throw new IllegalStateException("Neo4j probe failed");
        }
    }
}
```

`RETURN 1` kiểm tra rằng query đơn giản chạy được, **không xác minh quyền truy cập mọi label, relationship hay thao tác ghi**. Nếu cần readiness gắn với namespace/role cụ thể, kiểm tra thêm một thao tác đọc vô hại trên dữ liệu hoặc metadata được phép. `Driver` được dùng lại trong vòng đời ứng dụng; `Session` nên tạo/đóng cho từng đơn vị công việc và **không dùng chung giữa nhiều luồng**. Với graph có nhiều database, chỉ định database rõ ràng giúp tránh phụ thuộc default database của account.

## 9. So sánh các điểm cấu hình quan trọng

| Câu hỏi | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Endpoint | `mongodb://`/`mongodb+srv://` | `redis://`/`rediss://`; Sentinel/Cluster | Contact points CQL `host:9042` hoặc endpoint managed | `neo4j://` routing, `bolt://` direct |
| Đích dữ liệu | Database và collection | Logical DB ở standalone; key prefix/ACL; Cluster DB 0 | Keyspace và table | Graph database |
| Đích xác thực khác nơi dữ liệu? | Có thể, qua `authSource` | ACL user trên server/cluster; prefix không phải auth DB | CQL user/role, quyền trên keyspace/table | User/role, quyền trên database/graph |
| Cấu hình TLS | Driver URI/options và trust store | `rediss` và TLS/CA | Driver/managed-service TLS và trust store | `+s` cho TLS có xác minh CA |
| Khám phá cụm | SRV/seed list, replica set/sharded | Sentinel hoặc Cluster-aware client | Contact points và metadata topology/local DC | Routing URI/table |
| Client dùng lại | `MongoClient` | `RedisClient`/connection theo mục đích | `CqlSession` | `Driver`; session ngắn hạn |
| Lỗi chọn sai namespace | Sai database/collection | Sai logical DB/prefix | Sai keyspace/table | Sai graph database |

Không nên dùng một biến chung `DATABASE_URL` cho nhiều loại NoSQL khi nội dung và ngữ nghĩa khác nhau. Đặt tên cấu hình rõ dịch vụ và mục đích: `MONGODB_URI`, `REDIS_URI`, `CASSANDRA_CONTACT_POINTS`, `NEO4J_URI`, cùng biến namespace tương ứng.

## 10. TLS, bí mật và phân quyền tối thiểu

### 10.1. Bảo vệ đường truyền

TLS giúp chống đọc trộm/sửa nội dung trên mạng và xác minh server khi kiểm tra chứng chỉ đầy đủ. Quy tắc triển khai:

- Sử dụng TLS cho kết nối qua mạng không tin cậy và theo chính sách bảo mật của đơn vị, kể cả kết nối nội bộ khi cần.
- Xác minh hostname và chuỗi chứng chỉ; cập nhật trust store/CA khi thay chứng chỉ. **Không vô hiệu kiểm tra chứng chỉ để “sửa nhanh” kết nối production.**
- Phân biệt lỗi bắt tay TLS, lỗi DNS, timeout TCP và lỗi username/password; thông báo cho operator đủ để chẩn đoán, không kèm secret.
- Khi triển khai mTLS hoặc IAM/token/cloud identity, cấu hình phải bám đúng công nghệ và phiên bản driver/server; không suy ra rằng tất cả đều dùng username/password.

### 10.2. Quản lý credential

```mermaid
flowchart LR
    A[Secret manager / runtime identity] --> B[Ứng dụng Java]
    C[Cấu hình endpoint + namespace] --> B
    B --> D[Driver được khởi tạo an toàn]
    D --> E[Store]
```

Hướng dẫn:

1. Cấp credential **riêng cho ứng dụng và môi trường**; account migrate schema/admin tách khỏi account chạy API.
2. Giới hạn quyền: MongoDB role trên database cần thiết; Redis ACL theo lệnh và key pattern nếu áp dụng; Cassandra permission trên keyspace/table; Neo4j role trên database và dữ liệu phù hợp.
3. Đảm bảo log/metrics không chứa password, credential trong URI, token, certificate private key hoặc connection-string chứa secret.
4. Dự kiến **rotation**: driver/client sống lâu có thể cần tạo client mới với secret mới hoặc tích hợp cơ chế re-auth tùy sản phẩm. Kiểm thử rotation trước deployment.
5. Với environment variables, không in toàn bộ môi trường khi bắt lỗi. Với secret manager, xét cache TTL và ứng xử khi dịch vụ secret tạm thời không sẵn sàng.

Tài khoản có thể xác thực thành công nhưng bị từ chối do **authorization**: đây là tín hiệu để kiểm tra role, không phải để tự động tăng đặc quyền.

## 11. Vòng đời kết nối, timeout và kiểm tra sức khỏe

### 11.1. Một client/pool cho mỗi ứng dụng

Thông thường:

```text
Application bootstrap
  -> Load + validate configuration
  -> Create MongoClient / RedisClient / CqlSession / Neo4j Driver
  -> Optional: verify connectivity and required permissions
  -> Start request handlers
  -> Reuse clients through service lifetime
  -> Close gracefully at shutdown
```

Tạo client mới mỗi request làm tăng latency, cạn connection pool và gây tải cho server. Ngược lại, sử dụng một session/transaction dùng chung xuyên các request có thể gây rò trạng thái hoặc cạnh tranh sai. Phân biệt **client thread-safe để dùng lại** với **session/transaction được tạo theo thao tác**.

### 11.2. Timeout phải có chủ đích

| Timeout | Ý nghĩa | Điều cần tránh |
| --- | --- | --- |
| Connect | Thời gian chờ bắt TCP/TLS | Treo vô hạn khi endpoint không thể tới |
| Server selection/topology | Thời gian chờ driver chọn node phục vụ | Startup hoặc request mắc kẹt khi cluster chuyển topology |
| Socket/read/request | Thời gian chờ thao tác I/O hay phản hồi | Coi mọi timeout là ghi chắc chắn thất bại |
| Pool acquire | Thời gian chờ lấy connection từ pool | Cạn pool khi spike tải mà không có metrics |
| Application deadline | Ngân sách thời gian toàn request, gồm retries | Retry nhiều lần vượt tổng deadline của API |

Con số timeout phải được kiểm thử với độ trễ mạng, tải và SLO thực tế. **Timeout sau khi gửi lệnh ghi có thể xảy ra sau commit**; retry chỉ an toàn khi thao tác idempotent hoặc có cơ chế nhận diện request đã xử lý. Không mở retry vô hạn cho lỗi xác thực, thiếu namespace, dữ liệu sai hoặc role bị từ chối.

### 11.3. Liveness, readiness, quyền

- **Liveness:** Tiến trình ứng dụng còn hoạt động không? Không nhất thiết phải gọi mọi database ở mỗi lần kiểm tra.
- **Readiness:** Ứng dụng hiện có đủ phụ thuộc thiết yếu để nhận request không? Có thể dùng `ping`/`verifyConnectivity`, cùng kiểm tra nhẹ các namespace thật sự cần.
- **Startup validation:** Thiếu biến môi trường hoặc sai schema cấu hình thì báo lỗi sớm. Nếu có thể, kiểm tra tenant/environment/namespace mong đợi bằng cấu hình triển khai hoặc một sentinel metadata không nhạy cảm.
- **Connection monitoring:** Theo dõi DNS resolution failures, TLS/auth/authorization errors, pool exhaustion, retry rate, timeout, server selection, node availability và session counts.

Không lặp một query tốn tài nguyên làm health check định kỳ; tần suất và timeout health check cần giới hạn để không tự gây quá tải.

## 12. Bảng xử lý lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra / hướng xử lý |
| --- | --- | --- |
| `UnknownHost`/DNS resolution failure | Sai tên endpoint, thiếu DNS SRV, sai DNS VPC | Kiểm tra DNS từ đúng network namespace và cấu hình seed/SRV |
| TCP connection refused / timed out | Sai port, firewall, security group, service down | Kiểm tra network path, port và service health |
| TLS handshake / certificate error | Hostname không khớp, CA thiếu, chứng chỉ hết hạn | Kiểm tra chứng chỉ, trust store, tên host; không tắt validation |
| Authentication failed | Sai user/secret, sai cơ chế auth hoặc `authSource` | Kiểm tra credential từ secret manager và cấu hình server |
| Unauthorized / permission denied | Account thiếu quyền database/keyspace/command | Kiểm tra role/ACL và đúng namespace, không cấp admin tràn lan |
| MongoDB đọc được 0 record bất ngờ | Sai database/collection, đọc replica trễ, filter sai | Log tên namespace (không secret), kiểm tra read preference/concern |
| Redis có dữ liệu nhưng GET trả `nil` | Sai logical DB, prefix, key đã hết TTL hoặc eviction | Kiểm tra key naming, DB index, TTL, node/cluster |
| Redis Cluster trả `SELECT is not allowed` | Đang cố dùng logical DB khác 0 | Chuyển sang DB 0 và tổ chức key bằng prefix |
| Cassandra `InvalidQuery`/unconfigured table | Sai keyspace/table, chưa chạy migration | Kiểm tra schema thật, keyspace mặc định và truy vấn đã chuẩn bị |
| Cassandra lỗi local DC hoặc no host available | DC name sai, contact point không tới được, TLS không khớp | Kiểm tra tên DC, topology, đường mạng và TLS/driver config |
| Neo4j database not found | Sai tên graph database hoặc chưa tạo | Kiểm tra database trong DBMS và quyền truy cập |
| Neo4j routing error | Dùng URI/direct endpoint không phù hợp với cụm, lỗi network tới advertised addresses | Kiểm tra scheme, routing discovery, server advertised address và firewall |
| Hết pool / đợi connection lâu | Tạo nhiều clients, không đóng session, pool quá nhỏ hoặc query lâu | Dùng lại clients, đóng tài nguyên, đo pool và latency |

Phân loại lỗi thành **cấu hình không hợp lệ**, **xác thực/phân quyền**, **sự cố tạm thời của mạng/cluster** và **nghiệp vụ/truy vấn**. Cách phản hồi và retry khác nhau ở mỗi nhóm. Tránh bọc tất cả thành “database unavailable” khiến việc xử lý kéo dài.

## 13. Bài tập thực hành

**Bối cảnh:** Một ứng dụng Java quản lý đơn hàng sử dụng MongoDB cho order document, Redis để cache session, Cassandra cho event log lớn và Neo4j cho quan hệ khách hàng. Môi trường `dev` và `prod` dùng các cụm riêng. Kỹ sư cần cấu hình service không nhầm nơi lưu và có đủ quyền thực thi.

### Bài tập 1 — Đọc cấu hình và khoanh vùng sai sót

Nhóm vận hành đưa cấu hình:

```text
APP_ENV=prod
MONGODB_URI=mongodb+srv://mongo-test.example.net/
MONGODB_DATABASE=orders
MONGODB_AUTH_DB=admin
REDIS_URI=redis://redis-prod.example.net:6379/2
REDIS_KEY_PREFIX=orders:test:
CASSANDRA_HOST=cass-prod.example.net
CASSANDRA_LOCAL_DC=dc-does-not-exist
CASSANDRA_KEYSPACE=commerce
NEO4J_URI=bolt://graph-prod.example.net:7687
NEO4J_DATABASE=system
```

Hãy chỉ ra ít nhất sáu rủi ro và đề xuất quy tắc validation để phát hiện trước khi nhận traffic. Một số điều cần chú ý: MongoDB URI đang trỏ môi trường test, Redis đang chọn logical DB 2 (không hợp lệ nếu là Redis Cluster), prefix chứa “test”, DC Cassandra không khớp và Neo4j đang chọn database hệ thống thay vì database nghiệp vụ. Các URI không có TLS phải được đánh giá theo chính sách mạng và TLS của triển khai; lựa chọn `bolt://` có thể sai nếu cần routing cluster.

### Bài tập 2 — Khởi tạo và kiểm tra Java clients

Viết lớp bootstrap:

```java
record StorageConfig(
    String environment,
    String mongoUri, String mongoDatabase,
    String redisUri, String redisKeyPrefix,
    String cassandraHost, String cassandraDc, String cassandraKeyspace,
    String neo4jUri, String neo4jDatabase
) {}
```

Yêu cầu:

- Ném lỗi rõ ràng khi thiếu/sai các biến bắt buộc; không in password.
- Tạo client/session một lần, dùng lại ở service; đóng khi shutdown.
- Kiểm tra kết nối và quyền đọc vào namespace nghiệp vụ; phân biệt lỗi xác thực và lỗi phân quyền.
- Ghi log tên service, tên môi trường, tên namespace và loại lỗi; không ghi URI có credential.
- Mô phỏng server mất kết nối, DNS sai và đổi secret; kiểm tra readiness/retry tương ứng.

### Bài tập 3 — Lựa chọn quyền tối thiểu

Tạo ma trận quyền cho bốn app component:

| Component | Dữ liệu cần truy cập | Quyền tối thiểu cần thiết |
| --- | --- | --- |
| Order API | MongoDB `orders.purchases` | Read/write collection phục vụ đơn, không phải quyền quản trị toàn cụm |
| Session service | Redis key `session:*` | GET/SET/DEL/EXPIRE theo key pattern thực tế; không cần lệnh quản trị |
| Event service | Cassandra `commerce.events_by_account` | SELECT/INSERT vào bảng liên quan; schema migration có identity riêng |
| Graph service | Neo4j `commerce` | Quyền đọc/ghi graph theo yêu cầu, tránh admin/system không cần thiết |

Với mỗi component, giải thích cách cấp quyền tại store thực tế và cách thử xem tài khoản bị chặn đúng khi truy cập namespace ngoài phạm vi.

## 14. Checklist khi đưa cấu hình vào môi trường thực

- [ ] Mọi endpoint khớp môi trường triển khai; driver được chọn theo topology thực (standalone, replica set, Cluster, Sentinel, routing).
- [ ] Database, collection, logical DB, key prefix, keyspace và graph database được khai báo **rõ ràng**.
- [ ] Cấu hình MongoDB `authSource`, Cassandra `localDatacenter` và Neo4j database selection phù hợp.
- [ ] Secret đến từ runtime/secret manager; rotation được xét và log đã ẩn credential.
- [ ] TLS và kiểm tra chứng chỉ đúng chính sách; không vô hiệu xác minh hostname trong production.
- [ ] ACL/role đủ để chạy nghiệp vụ và không vượt quá phạm vi cần thiết.
- [ ] Client/pool được dùng lại; session/transaction có vòng đời đúng; shutdown đóng tài nguyên.
- [ ] Timeout, retry, health checks và metrics được kiểm chứng khi DNS lỗi, node hỏng và failover.
- [ ] Có kiểm thử chọn nhầm môi trường/namespace và startup từ chối cấu hình nguy hiểm.
- [ ] Tài liệu triển khai ghi rõ đường đi của cấu hình và quyền phụ trách từng secret/namespace.

**Kết quả mong đợi:** Khi nhận một file cấu hình kết nối NoSQL, bạn phải chỉ ra được **nó tới cụm nào**, **đọc/ghi namespace nào**, **dùng danh tính nào**, **bảo vệ đường truyền và cấp quyền ra sao**, và **làm sao chứng minh những giả định ấy bằng một phép thử ngắn từ ứng dụng Java**. Đây là nền tảng để các bước thiết kế chỉ mục, tính nhất quán, giao dịch, mở rộng và xử lý lỗi trong module vận hành đúng dữ liệu và đúng môi trường.

