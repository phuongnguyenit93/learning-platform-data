# Khởi tạo CqlSession và cấu hình nút liên hệ với trung tâm dữ liệu

Một dịch vụ Java triển khai trong trung tâm dữ liệu `dc1` cần đọc đơn hàng từ Apache Cassandra. Nhóm phát triển cấu hình một IP của node `dc2` làm điểm kết nối, bỏ qua `localDatacenter` rồi tạo một `CqlSession` mới mỗi lần có HTTP request. Trên máy cá nhân, ví dụ có thể chạy; trong cluster thật, ứng dụng có thể không khởi tạo được session, gặp độ trễ xuyên vùng, tăng số connection quá mức hoặc không đến được những địa chỉ node do Cassandra quảng bá.

Để sử dụng Cassandra Java Driver an toàn, phải hiểu ba vấn đề **khác nhau nhưng liên quan**: **contact points** giúp driver *khám phá topology ban đầu*; **local datacenter** giúp driver *chọn node điều phối phù hợp*; và **CqlSession** là *đối tượng kết nối, metadata, routing và thực thi truy vấn sống lâu*, không phải một kết nối TCP được tạo cho mỗi lệnh.

Bài học thuộc chương **Java và Cassandra** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module khảo sát các mô hình document, key–value, wide-column và graph, thực hành Java với MongoDB, Redis, Cassandra, Neo4j, đồng thời đánh giá chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Bài này tập trung vào Cassandra Java Driver 4.x và các nguyên tắc cấu hình mà một ứng dụng thực tế phải kiểm chứng. Ví dụ dùng namespace `com.datastax.oss.driver.api` của driver 4.x; tọa độ thư viện, phiên bản và phương thức khởi tạo có thể phụ thuộc bản phân phối/phiên bản được dự án sử dụng.

Sau bài học, người học có thể:

- Giải thích vai trò của `CqlSession`, contact points, local datacenter, topology discovery, connection pools và token-aware routing.
- Khởi tạo session bằng Java builder hoặc cấu hình `application.conf`, quản lý vòng đời trong Spring và không tạo session cho từng request.
- Chọn contact points có thể truy cập từ nơi chạy ứng dụng và tên datacenter **đúng với topology của Cassandra**, bao gồm triển khai nhiều DC.
- Cấu hình keyspace, xác thực và TLS, phân biệt yêu cầu bảo mật với lỗi discovery và query timeout.
- Liên hệ local DC với replication factor, consistency level, dữ liệu được đọc và failover; tránh suy diễn rằng chỉ chọn contact point là đủ bảo đảm nhất quán.
- Xây dựng checklist khởi tạo, observability và integration test cho các trường hợp sai DC, sai IP/port, advertised address không reachable, mất node, timeout và thay đổi topology.

## 1. Một CqlSession thực chất quản lý điều gì?

`CqlSession` là API trung tâm của Cassandra Java Driver 4.x. Nó có nhiệm vụ phối hợp nhiều thành phần:

```text
Java application
  |
  |  CqlSession (thường một instance lâu dài cho một cluster/config)
  |
  +-- Configuration: contact points, local DC, auth, TLS, timeouts
  +-- Control connection: khám phá nodes, topology, schema, metadata
  +-- Load balancing / request routing: chọn coordinator phù hợp
  +-- Pools and in-flight requests: tái dùng connections, quản lý tải
  +-- CQL execution: prepare, bind, execute, paging, async
  +-- Metrics / events: theo dõi các lỗi và hoạt động
  |
  v
Cassandra cluster
  +-- dc1: node A, B, C
  +-- dc2: node D, E, F
```

Một session **không tương đương** với một JDBC `Connection` hay một TCP socket. Nó có thể quản lý nhiều connection tới nhiều node, nhận metadata cluster, duy trì connection kiểm soát topology và phân tải truy vấn tùy chính sách driver.

**Nguyên tắc vòng đời:** tạo `CqlSession` có chi phí (discovery, handshake, authentication, schema, mở connections); nên **tái sử dụng** trong toàn bộ service hoặc trong một phạm vi cấu hình rõ ràng và đóng khi ứng dụng dừng. Driver thiết kế session để nhiều request/thread có thể gửi truy vấn đồng thời; không đồng nghĩa chia sẻ một statement có trạng thái mutable tùy ý giữa các thread.

Một anti-pattern thường thấy:

```java
// SAI: mỗi lần xử lý HTTP request lại bootstrap cluster và tạo pool mới.
public String findStatus(String tenantId, java.util.UUID orderId) {
    try (var session = com.datastax.oss.driver.api.core.CqlSession
            .builder()
            .addContactPoint(new java.net.InetSocketAddress("10.1.0.11", 9042))
            .withLocalDatacenter("dc1")
            .build()) {
        return session.execute("SELECT release_version FROM system.local")
            .one().getString("release_version");
    }
}
```

Mã minh họa anti-pattern và còn **không thực hiện truy vấn đơn hàng thật**. Nếu lặp trong mỗi request, session tạo lại nhiều lần sẽ làm tăng độ trễ, kết nối, metadata discovery và tài nguyên cho cả client lẫn cluster. Hướng đúng là tạo một session được quản lý vòng đời, chuẩn bị statement một lần và dùng lại.

### CqlSession không tự tạo “giao dịch SQL”

Cassandra có mô hình phân tán và semantics riêng: `CqlSession.execute(...)` không mở một transaction quan hệ bao trùm mọi statement. Batch, conditional write/LWT, consistency level và idempotency phải được lựa chọn theo invariant. Đừng nhầm session lâu dài với một transaction lâu dài.

## 2. Contact points: điểm khởi đầu để khám phá, không phải danh sách cố định mọi coordinator

**Contact point** là địa chỉ Cassandra node mà driver có thể kết nối khi khởi tạo và tìm hiểu cluster. Trong triển khai self-managed, đó thường là **host/IP + native protocol port** (mặc định thường `9042`, trừ khi deployment đổi port).

Ví dụ:

```text
Cassandra cluster:

dc1                                    dc2
  10.1.0.11:9042  node A                10.2.0.11:9042  node D
  10.1.0.12:9042  node B                10.2.0.12:9042  node E
  10.1.0.13:9042  node C                10.2.0.13:9042  node F

App chạy gần dc1:
  contact points = [10.1.0.11:9042, 10.1.0.12:9042]
  local datacenter = "dc1"
```

Thông thường không cần khai báo **mọi node**. Chọn một vài contact point đáng tin và có thể truy cập để bootstrap; sau kết nối, driver khám phá các node còn lại qua metadata và duy trì thông tin topology. Điểm kết nối ban đầu **không có nghĩa** mọi truy vấn sau đó sẽ được gửi qua chính node đó.

### Chọn contact points thế nào?

1. Ưu tiên vài node **có thể truy cập từ network của application**, thông thường thuộc local DC hoặc theo hướng dẫn của nhà cung cấp.
2. Tránh chỉ dùng một IP dễ mất mà không có cơ chế DNS/discovery đáng tin.
3. Không mặc định `localhost` trỏ tới Cassandra khi Java chạy trong Docker/Kubernetes: `localhost` là network namespace của chính process/container.
4. Xác định đúng native CQL port; cổng inter-node gossip/management không thay thế port client CQL.
5. Kiểm tra cả các node **được khám phá sau bootstrap**, không chỉ contact point ban đầu.
6. Không dùng tên node/cụm dev cho production chỉ vì cú pháp URI giống nhau.

### Bootstrap thành công nhưng query vẫn thất bại?

Có thể driver kết nối đến một seed qua NAT/load balancer, sau đó Cassandra trả metadata chứa **advertised client addresses** của các node mà application không thể truy cập. Khi đó control connection có thể hoạt động nhưng data connections đến các node được khám phá thất bại.

Cần kiểm tra các địa chỉ mà driver **nhìn thấy** và cấu hình native transport/broadcast client address của Cassandra theo version/deployment. Trong Kubernetes, địa chỉ service, pod DNS, port và chính sách mạng phải phù hợp với cách driver khám phá topology. Một TCP check tới seed không đủ để chứng minh route từ ứng dụng tới toàn cluster.

**Không nên mặc định** che tất cả các node phía sau một load balancer TCP chung mà không xác minh driver vẫn có đúng nhận diện node/token, metadata và routing. Một proxy/managed service có thể cung cấp cách kết nối riêng; hãy theo tài liệu của hệ đó.

## 3. Local datacenter là tên Cassandra DC, không phải vùng địa lý suy đoán

Cassandra phân node vào các datacenter logic, thường được cấu hình qua snitch và metadata cluster. Ví dụ `dc1`, `dc2`, `eu-west` là **tên do hệ thống Cassandra công bố**, không tự suy ra từ hostname, múi giờ, tên vùng cloud hay IP của ứng dụng.

Trong Java Driver 4.x, thuộc tính `localDatacenter` hoặc cấu hình tương ứng:

```text
datastax-java-driver.basic.load-balancing-policy.local-datacenter
```

là thông tin quan trọng để load-balancing policy phân biệt node local và remote. Với thiết lập contact points thủ công của driver 4.x, nên chỉ định **rõ ràng** local DC theo cluster thực tế; một số đường cấu hình yêu cầu giá trị này khi contact points được cung cấp rõ ràng.

### Sai local DC gây hậu quả gì?

| Cấu hình | Nguy cơ |
| --- | --- |
| Đặt `localDatacenter="dc1"` trong khi Cassandra công bố `datacenter1` | Driver có thể không tìm được node local đủ điều kiện, bootstrap/request fail |
| Đặt local DC trùng tên nhưng app thực ra triển khai ở xa | Độ trễ mạng, phí truyền dữ liệu và đường định tuyến có thể không đáp ứng SLO |
| Chọn contact point ở `dc2` nhưng local DC là `dc1` | Có thể dùng seed để khám phá, nhưng cần kiểm tra node local có được phát hiện và reachable không; không nên lấy remote seed làm mặc định |
| Tưởng local DC là `NetworkTopologyStrategy` replication DC duy nhất | Có thể đọc/ghi theo CL khác và nhận hành vi không như mong muốn; cần xem keyspace replication và query |
| Dùng tên DC của cloud provider thay cho tên snitch thực tế | Không phù hợp metadata cluster, client có thể không gửi được request |

**Local datacenter là khái niệm định tuyến của driver.** Nó không phải một tham số thay đổi replication factor, không tự tạo keyspace hoặc replica và không đảm bảo dữ liệu đã được nhân bản đủ. Phải kiểm tra thêm `NetworkTopologyStrategy`, consistency level và node placement.

### Làm sao xác minh tên DC?

Khi đã có đường quản trị/kiểm tra được cấp quyền, có thể hỏi cluster theo công cụ vận hành hoặc truy vấn metadata, ví dụ:

```sql
SELECT cluster_name, data_center, release_version
FROM system.local;
```

Kết quả trên `system.local` mô tả **node đang thực thi query**, không phải kết luận về mọi node trên cluster. Có thể xem topology từ metadata của driver hoặc công cụ quản trị cluster; không suy ra toàn bộ cluster chỉ từ một row local.

**Không sửa tên DC trong ứng dụng chỉ để “cho kết nối được”** nếu cluster được cấu hình sai hoặc đặt nhầm node. Thay đổi topology và DC ở Cassandra là vấn đề vận hành dữ liệu, cần quy trình migration/replication phù hợp.

## 4. Khởi tạo CqlSession bằng Java builder

Ví dụ Java Driver 4.x với hai contact points, local DC và keyspace **đã tồn tại**:

```java
import java.net.InetSocketAddress;
import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.CqlSession;

public final class CassandraSessionFactory {

    public static CqlSession open() {
        return CqlSession.builder()
            .addContactPoint(new InetSocketAddress("10.1.0.11", 9042))
            .addContactPoint(new InetSocketAddress("10.1.0.12", 9042))
            .withLocalDatacenter("dc1")
            .withKeyspace(CqlIdentifier.fromCql("orders_app"))
            .build();
    }
}
```

Ở đây:

- `addContactPoint(...)` cung cấp một địa chỉ bootstrap. Nó không “chỉ định coordinator cho mọi query”.
- `withLocalDatacenter("dc1")` cấu hình locality cho load balancing policy.
- `withKeyspace(...)` xác định default keyspace dùng cho các câu CQL không ghi đầy đủ tên bảng; **keyspace phải tồn tại** trước khi session hoạt động đúng với thiết lập này.
- `build()` có thể mất thời gian và throw exception nếu không discovery/auth/connect được. Không gọi nó liên tục trong request handler.
- Driver tự quản lý các data connections và metadata sau bootstrap; không giữ array contact points làm danh sách node cố định để round-robin thủ công.

Lưu ý các IP và tên `orders_app` chỉ là ví dụ. Trong dự án, truyền các giá trị qua cấu hình deploy được kiểm soát, không hardcode địa chỉ nội bộ hoặc thông tin xác thực.

### Ví dụ chạy một lần rồi đóng session

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;

public final class CassandraSmokeCheck {
    public static void main(String[] args) {
        try (CqlSession session = CassandraSessionFactory.open()) {
            Row row = session.execute(
                "SELECT cluster_name, data_center FROM system.local"
            ).one();

            if (row == null) {
                throw new IllegalStateException(
                    "No system.local response");
            }
            System.out.println(
                "cluster=" + row.getString("cluster_name") +
                ", coordinatorDc=" + row.getString("data_center")
            );
        }
    }
}
```

Smoke check hữu ích cho môi trường thử, **không thay thế** kiểm thử truy vấn vào keyspace thực với quyền thật. Query `system.local` có thể chạy ở một coordinator được chọn; nó không đảm bảo các replica giữ dữ liệu nghiệp vụ đều khỏe.

### Có thể dùng addContactPoints?

Driver có cách nạp danh sách contact points bằng builder/config; dù dùng một hay nhiều lời gọi, phải chắc địa chỉ đã resolve đúng và local DC được khai báo phù hợp. Không tạo một session trên mỗi contact point với ý định “driver không làm được failover”; một session có thể khám phá và route đến nhiều node.

## 5. Cấu hình trong application.conf và ưu tiên quản trị môi trường

Với Java Driver 4.x, cấu hình HOCON dưới namespace `datastax-java-driver` có thể đặt contact points, local DC, request timeout và keyspace. Ví dụ file `application.conf` ở classpath:

```hocon
datastax-java-driver {
  basic {
    contact-points = [
      "10.1.0.11:9042",
      "10.1.0.12:9042"
    ]

    load-balancing-policy.local-datacenter = "dc1"
    session-keyspace = "orders_app"
    request.timeout = 3 seconds
  }
}
```

Khi ứng dụng dùng cấu hình mặc định mà không override bằng builder:

```java
import com.datastax.oss.driver.api.core.CqlSession;

public final class ConfigDrivenSession {
    public static CqlSession open() {
        // Driver đọc các nguồn cấu hình đã được cấu hình cho phiên bản đó.
        return CqlSession.builder().build();
    }
}
```

Trong ứng dụng thực, configuration loader có thể nhận dữ liệu từ `application.conf`, system properties, environment injection hoặc builder theo các cơ chế được driver/framework hỗ trợ. **Phải xác minh precedence** sau khi triển khai, không đoán rằng một giá trị trong HOCON luôn thắng một giá trị được đặt qua builder.

Đặc biệt:

- Không khai báo cùng một option ở nhiều nguồn mà không biết nguồn nào có hiệu lực.
- Không chép username/password hoặc private key vào Git; dùng secret manager/biến môi trường có quyền truy cập.
- Không tự gán local DC giống nhau cho dev/staging/prod nếu cluster khác đặt tên.
- Validate contact points/port/DC/keyspace bắt buộc trước khi bắt đầu nhận request.
- Nếu dùng Spring Boot tự động cấu hình Cassandra, nên dùng **một tuyến cấu hình nhất quán**; tránh vừa để Boot tạo session vừa tạo thủ công một session khác không được quản lý.

### Driver config khác server config

`basic.load-balancing-policy.local-datacenter` là tham số **Java Driver**, không phải cách chuyển node Cassandra từ `dc1` sang `dc2`. Server DC, replication và network broadcast addresses được quản lý ở phía Cassandra. Mọi thay đổi server topology phải có quy trình DBA/ops riêng.

### Ví dụ dùng biến môi trường có validation

```java
import java.net.InetSocketAddress;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

import com.datastax.oss.driver.api.core.CqlSession;

public final class EnvironmentCassandraFactory {
    public static CqlSession open() {
        String hosts = requireEnv("CASSANDRA_CONTACT_HOSTS");
        String dc = requireEnv("CASSANDRA_LOCAL_DC");

        int port = Integer.parseInt(
            System.getenv().getOrDefault("CASSANDRA_PORT", "9042"));
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException(
                "CASSANDRA_PORT must be 1..65535");
        }

        List<String> hostList = Arrays.stream(hosts.split(","))
            .map(String::trim)
            .filter(s -> !s.isEmpty())
            .toList();
        if (hostList.isEmpty()) {
            throw new IllegalArgumentException(
                "At least one Cassandra contact host required");
        }

        var builder = CqlSession.builder()
            .withLocalDatacenter(dc);

        hostList.forEach(host ->
            builder.addContactPoint(new InetSocketAddress(host, port)));

        return builder.build();
    }

    private static String requireEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(key + " is required");
        }
        return value.trim();
    }
}
```

Ví dụ giới hạn mọi host dùng chung một port và giả định danh sách host không có cú pháp dấu phẩy phức tạp; trong production, chọn một parser/configuration schema cho endpoints hỗ trợ hostname, IPv4, IPv6 và per-host port nếu cần. `Objects` ở đây không cần thiết cho logic; production nên bỏ import không dùng, đồng thời bổ sung validation tên DC/secret và khả năng cấu hình TLS.

**Quan trọng:** việc kiểm tra chuỗi cấu hình hợp lệ về cú pháp **không chứng minh** endpoint thực sự thuộc đúng cluster hoặc chứng chỉ TLS đáng tin. Cần một bước bootstrap/probe thực tế trên môi trường.

## 6. Contact point và local DC trong Spring Boot/Spring Data Cassandra

Nhiều ứng dụng Java dùng Spring Boot để cấu hình tự động một `CqlSession` và tích hợp `CassandraTemplate` hoặc Cassandra repositories. Ví dụ ý tưởng với Spring Boot 3.x:

```yaml
spring:
  cassandra:
    contact-points:
      - 10.1.0.11
      - 10.1.0.12
    port: 9042
    local-datacenter: dc1
    keyspace-name: orders_app
    request:
      timeout: 3s
```

Cấu trúc thuộc tính có thể đổi giữa major versions của Spring Boot/Spring Data. Ví dụ trên phù hợp kiểu cấu hình Spring Boot 3.x, nhưng **không trộn nguyên xi với Spring Boot 2.x**: cần kiểm tra tài liệu phiên bản dự án, đặc biệt prefix và các property được hỗ trợ. Với Spring Boot hiện đại, không hardcode mật khẩu trong `application.yml`; dùng secret/environment injection.

Khi Boot đã tạo session bean, service/repository nhận đối tượng đó qua dependency injection:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.stereotype.Repository;

@Repository
public final class CassandraHealthRepository {
    private final CqlSession session;

    public CassandraHealthRepository(CqlSession session) {
        this.session = session;
    }

    public String clusterName() {
        var row = session.execute(
            "SELECT cluster_name FROM system.local"
        ).one();
        if (row == null) {
            throw new IllegalStateException("No Cassandra response");
        }
        return row.getString("cluster_name");
    }
}
```

**Đừng** gọi `CqlSession.builder().build()` ngay bên trong từng repository method nếu Spring đã quản lý một session. Nếu muốn tự tạo bean thay vì autoconfiguration, cần bảo đảm bean được đóng khi context tắt và framework không tạo thêm session thứ hai ngoài ý muốn.

Ví dụ bean được quản lý vòng đời:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ExplicitCassandraBeans {
    @Bean(destroyMethod = "close")
    public CqlSession cqlSession() {
        return EnvironmentCassandraFactory.open();
    }
}
```

Hai ví dụ (Boot auto-config và explicit bean) là **hai phương án lựa chọn**, không phải yêu cầu bật cả hai cùng lúc. Khi có nhiều cluster Cassandra, mỗi session phải có cấu hình/định danh riêng, qualifier rõ và chính sách giới hạn tài nguyên. Không trộn cross-cluster access vào một session rồi kỳ vọng driver tự chọn cluster theo keyspace.

## 7. Keyspace, datacenter và replication: ba lớp cấu hình khác nhau

Cassandra lưu replication strategy và replication factor **trong keyspace**. Một ví dụ schema ở môi trường thử:

```sql
CREATE KEYSPACE orders_app
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3,
  'dc2': 3
};
```

Ý nghĩa: mỗi datacenter `dc1` và `dc2` có replication factor 3 đối với keyspace này, nếu topology tương thích. Tùy thực tế, số node/replica và cách phân phối token quyết định độ sẵn sàng. Không áp dụng DDL trên production nếu chưa có kế hoạch capacity và quyền DBA.

So sánh:

| Khái niệm | Nơi cấu hình | Tác động |
| --- | --- | --- |
| `contact-points` | Java driver | Các seed để bootstrap/discovery |
| `local-datacenter` | Java driver | Node nào được xem là local để chọn coordinator và load balancing |
| `NetworkTopologyStrategy` | Cassandra keyspace | Dữ liệu được nhân bản đến các DC nào và với replication factor nào |
| `LOCAL_QUORUM` | CQL operation/driver profile | Yêu cầu số xác nhận từ replica trong local DC theo quy tắc CL |
| `serial consistency` | LWT/conditional mutation | Phạm vi serial quorum cho Paxos/LWT |
| `session-keyspace` | Java driver | Keyspace mặc định để resolve tên bảng không đủ qualifier |

**Chọn `localDatacenter="dc1"` không tạo RF=3 ở dc1.** Ngược lại, tạo keyspace có RF tại dc1 không tự điều hướng Java client tới node dc1 nếu driver cấu hình locality sai.

### Consistency level không phải contact point

Ví dụ statement:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

var bound = prepared.bind(tenantId, orderId)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);
```

`LOCAL_QUORUM` có ý nghĩa dựa trên replica placement và local DC của coordinator. Việc contact point nằm ở `dc1` chỉ giúp bootstrap, **không tự làm mọi truy vấn có consistency LOCAL_QUORUM**. Chọn CL cần xét RF, failure mode, latency và nghiệp vụ.

Với RF=3 trong local DC, LOCAL_QUORUM thường cần hai replica local phản hồi. Nhưng đây không phải bảo đảm transaction giữa hai bảng, và không được tuyên bố mọi read/write là linearizable chỉ vì `R+W>RF` mà bỏ qua timestamps, consistency path, concurrent writes và topology.

### Khi ứng dụng chạy ở nhiều vùng

Một hướng thường dùng là mỗi deployment service trong `dc1` có session configured `localDatacenter="dc1"`, deployment ở `dc2` dùng `dc2`. Mỗi deployment ưu tiên đường đọc/ghi local theo policy; nếu muốn failover sang vùng khác, cần **kế hoạch traffic routing và ứng dụng** rõ ràng, không chỉ đổi một biến môi trường.

Việc client dùng LOCAL_QUORUM tại hai DC khác nhau có thể khiến hai nơi quan sát khác nhau khi replication liên DC bị chậm. Độ mới dữ liệu, yêu cầu phân giải xung đột và consistency cần được thiết kế cùng application semantics.

## 8. Authentication và TLS: kết nối thành công phải đồng thời đúng danh tính

Một contact point reachable chưa có nghĩa ứng dụng được quyền thực thi CQL. Cassandra có thể yêu cầu authentication, authorization và mã hóa transport.

### Xác thực bằng credential từ nguồn an toàn

Ví dụ thêm thông tin đăng nhập:

```java
import java.net.InetSocketAddress;
import com.datastax.oss.driver.api.core.CqlSession;

public final class AuthenticatedCassandraSession {
    public static CqlSession open(
            String username, String password) {
        if (username == null || username.isBlank() || password == null) {
            throw new IllegalArgumentException(
                "Missing Cassandra credentials");
        }

        return CqlSession.builder()
            .addContactPoint(new InetSocketAddress("10.1.0.11", 9042))
            .withLocalDatacenter("dc1")
            .withAuthCredentials(username, password)
            .build();
    }
}
```

**Không ghi username/password vào log** hay gắn vào error message. Nếu dùng môi trường production, lấy secret từ cơ chế quản lý chuyên dụng, có chính sách rotation và quyền tối thiểu cho keyspace/bảng. Authentication thành công khác với authorization: tài khoản có thể đăng nhập nhưng không được SELECT/INSERT trên bảng.

### TLS bảo vệ kết nối client–database

Nếu deployment yêu cầu TLS, client phải tin cậy CA/server certificate hợp lệ, kiểm tra hostname theo chính sách và cấu hình SSL context/truststore tương ứng. Đừng sửa lỗi bằng cách bật chế độ “trust all certificates” ngoài môi trường thử có kiểm soát; điều đó tạo nguy cơ kết nối tới endpoint giả mạo.

Một ý tưởng API:

```java
// sslContext được tạo từ truststore/CA theo policy của tổ chức.
// Không dùng trust-all hay bỏ qua hostname verification tùy tiện.
javax.net.ssl.SSLContext sslContext = createTrustedSslContext();

try (var session = com.datastax.oss.driver.api.core.CqlSession
        .builder()
        .addContactPoint(new java.net.InetSocketAddress("db.example.net", 9042))
        .withLocalDatacenter("dc1")
        .withSslContext(sslContext)
        .build()) {
    // Sử dụng session...
}
```

Snippet cuối **có tính khái niệm**: `createTrustedSslContext()` là hàm placeholder được ứng dụng triển khai theo truststore/PKI và nhà cung cấp Cassandra; nó không phải method sẵn có trong Java. Cấu hình TLS thực tế cũng có thể thực hiện qua driver config thay vì builder.

### Phân biệt các lỗi

| Dấu hiệu | Nguyên nhân thường gặp | Không nên làm |
| --- | --- | --- |
| Connection refused/timeout | Sai endpoint, firewall, native port, node không phục vụ | Đổi password liên tục |
| SSL handshake/certificate failure | CA/truststore/hostname/TLS version sai | Bật trust-all trong production |
| Authentication failed | Sai secret, cơ chế auth, account hết hạn | Retry vô hạn không đổi cấu hình |
| Unauthorized query | Account thiếu quyền CQL trên keyspace/table | Dùng tài khoản admin làm mặc định |
| No local node available | Local DC mismatch, topology/routing, node local unreachable | Tự chọn remote DC để “chữa cháy” mà chưa đánh giá dữ liệu |
| Invalid query/keyspace | Schema/migration/keyspace sai | Coi là mất kết nối rồi retry mãi |

Quy tắc: phân loại lỗi theo **pha bootstrap/connect/auth/query và nguyên nhân gốc**, không chỉ theo một câu ngoại lệ chứa “timeout”.

## 9. Trường hợp managed Cassandra và secure-connect bundles

Một số dịch vụ Cassandra được quản lý cung cấp **secure connect bundle**, proxy, endpoint hoặc cơ chế discovery không giống cluster self-managed. Với các môi trường đó, builder có thể dùng đường kết nối riêng theo nhà cung cấp thay vì một danh sách IP nội bộ.

Ví dụ ý tưởng với driver hỗ trợ bundle:

```java
import java.nio.file.Path;
import com.datastax.oss.driver.api.core.CqlSession;

public final class ManagedCassandraSession {
    public static CqlSession open(
            Path secureConnectBundle,
            String clientId,
            String clientSecret) {
        return CqlSession.builder()
            .withCloudSecureConnectBundle(secureConnectBundle)
            .withAuthCredentials(clientId, clientSecret)
            .build();
    }
}
```

Đây là **ví dụ cho deployment có hỗ trợ secure connect bundle theo driver/provider**; không phải mọi Apache Cassandra cluster hoặc dịch vụ tương thích CQL đều có bundle. Với mô hình này, bundle/provider có thể cung cấp thông tin contact/routing/DC/TLS cần thiết. **Không tự trộn** bundle và contact points/local DC tùy ý; phải dựa vào hợp đồng của provider.

Quản lý bundle như một artifact nhạy cảm: quyền filesystem, rotation, cách mount vào container, phiên bản driver tương thích. Không commit bundle chứa tài liệu kết nối/khóa nhạy cảm lên repository công khai.

## 10. PreparedStatement, routing key và session lifetime

Một session được tạo đúng chỉ là phần đầu. Để route truy vấn hiệu quả, **schema và statement** cũng phải phù hợp query-first Cassandra.

Schema minh họa:

```sql
CREATE TABLE orders_app.orders_by_id (
    tenant_id text,
    order_id uuid,
    status text,
    version bigint,
    total_minor bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
```

Repository Java:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class CassandraOrderRepository {
    private final CqlSession session;
    private final PreparedStatement findById;

    public CassandraOrderRepository(CqlSession session) {
        this.session = session;
        this.findById = session.prepare(
            "SELECT status, version, total_minor " +
            "FROM orders_app.orders_by_id " +
            "WHERE tenant_id=? AND order_id=?"
        );
    }

    public OrderView find(String authorizedTenant, UUID orderId) {
        var bound = findById.bind(authorizedTenant, orderId)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

        Row row = session.execute(bound).one();
        if (row == null) {
            return null;
        }

        return new OrderView(
            row.getString("status"),
            row.getLong("version"),
            row.getLong("total_minor")
        );
    }

    public record OrderView(String status, long version, long totalMinor) {}
}
```

Với prepared statement được bind đầy đủ **partition key** `tenant_id + order_id`, driver có thể tính routing key/token (khi metadata/schema phù hợp) và chọn coordinator có lợi cho đường truy cập. Không suy ra driver chỉ có thể gửi query tới contact point đã cấu hình.

**Đừng tạo lại PreparedStatement cho mỗi HTTP request** nếu CQL shape ổn định. Giữ nó trong repository singleton/service scope phù hợp, còn BoundStatement tạo mới cho mỗi tập tham số. Driver có cơ chế cache và xử lý reprepare theo version, nhưng application vẫn nên tránh prepare lặp vô ích.

### CqlSession có thể dùng từ nhiều thread

`CqlSession` được thiết kế cho hoạt động đồng thời. Tái sử dụng một session không có nghĩa mọi request chạy tuần tự. Ngược lại, cần giới hạn số request đang bay theo SLO/backpressure, đặt timeouts và tránh block event loop khi gọi `session.execute(...)` đồng bộ.

Một method async minh họa:

```java
import java.util.UUID;
import java.util.concurrent.CompletionStage;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;

public CompletionStage<OrderView> findAsync(
        String authorizedTenant, UUID orderId) {
    var statement = findById.bind(authorizedTenant, orderId);
    return session.executeAsync(statement)
        .thenApply((AsyncResultSet rs) -> {
            Row row = rs.one();
            return row == null ? null
                : new OrderView(
                    row.getString("status"),
                    row.getLong("version"),
                    row.getLong("total_minor"));
        });
}
```

Đoạn code này là **method đặt bên trong repository có sẵn `session`, `findById` và `OrderView`**, không phải một class độc lập. Nếu có page tiếp theo, `AsyncResultSet` và driver có API fetch next page; không âm thầm coi `rs.one()` là toàn bộ dữ liệu của query nhiều hàng. Với `CompletionStage`, xử lý lỗi bất đồng bộ và deadline ở tầng gọi, không chỉ ở `try/catch` đồng bộ.

### Prepared statement không sửa được query thiếu partition key

Một CQL `SELECT ... WHERE status=?` trên bảng `orders_by_id` có thể bị từ chối hoặc tốn quét nếu dùng filtering/index không phù hợp. Dù session khám phá đúng DC, query vẫn phải được thiết kế theo partition/clustering key và index thực tế.

## 11. Quan sát topology từ driver để xác minh cấu hình

Metadata của `CqlSession` cho phép kiểm tra cluster nodes mà driver đã phát hiện. Ví dụ:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.metadata.Node;

public final class CassandraTopologyInspector {
    public static void printSummary(CqlSession session) {
        session.getMetadata().getNodes().forEach((hostId, node) -> {
            System.out.println(
                "hostId=" + hostId +
                ", dc=" + node.getDatacenter() +
                ", endpoint=" + node.getEndPoint() +
                ", state=" + node.getState()
            );
        });
    }
}
```

Trong production, sử dụng logger cấu trúc với giới hạn cardinality và không log endpoint/host ID ra response cho người dùng. Điều cần kiểm tra:

- Driver có khám phá được đúng số node và các DC dự kiến không?
- Những node `dc1` có địa chỉ reachable từ application không?
- State/connection errors có tập trung vào một node/host không?
- Nếu một contact point chết nhưng các seed khác khỏe, bootstrap có tiếp tục được không?
- Khi topology thay đổi, metadata được làm mới trong phạm vi thời gian hợp đồng không?

**Một điểm rất quan trọng:** `getMetadata().getNodes()` chứa **topology mà driver đã biết**, không phải bằng chứng bất biến rằng mọi node đều sẵn sàng. Node có thể chuyển trạng thái ngay sau snapshot metadata. Sức khỏe query thực tế cần thêm metrics, query probes và logs.

### Readiness, liveness và startup

- **Startup:** cấu hình bắt buộc hợp lệ, session bootstrap tới cluster mục tiêu được; nếu app không thể phục vụ khi thiếu Cassandra, fail fast thay vì nhận request rồi trả lỗi hàng loạt.
- **Readiness:** chỉ nhận tải khi instance có đường CQL cần thiết theo policy. Một probe quá phức tạp hoặc chạy query nặng liên tục có thể tự làm cluster quá tải.
- **Liveness:** thường phản ánh process còn hoạt động; không restart vô hạn mọi instance khi toàn Cassandra cluster tạm mất kết nối.
- **Degraded mode:** nếu Cassandra chỉ phục vụ lịch sử không quan trọng và API chính có nguồn khác, ứng dụng có thể degraded thay vì bị loại khỏi mọi traffic; phải định nghĩa theo từng endpoint.

Ví dụ `system.local` chỉ phù hợp smoke test; readiness cho nghiệp vụ ghi có thể cần đánh giá quyền và khả năng thực thi lệnh thật trên keyspace đúng, nhưng không nên ghi dữ liệu rác trong mỗi health check.

## 12. Lỗi thường gặp khi bootstrap và định tuyến

| Triệu chứng | Nguyên nhân có khả năng | Chẩn đoán theo thứ tự |
| --- | --- | --- |
| `AllNodesFailedException` lúc build | Không contact point nào dùng được, TLS/auth/DC/config hoặc node startup lỗi | Xem **root cause cho từng node**, không kết luận cluster offline ngay |
| `Connection refused` | Node không listen trên port, sai host/port, firewall | Kiểm tra từ cùng container/pod |
| DNS resolution fail | FQDN/service name sai, không có DNS nội bộ | Resolver và namespace network của app |
| TLS handshake fail | CA/truststore/hostname protocol sai | Cert chain, endpoint, SSL policy; không trust-all |
| Authentication exception | Sai user/password/mechanism | Secret rotation và auth provider, không log secret |
| No node in local DC | Tên DC sai, cluster metadata không khớp, node local chưa reachable | So local-datacenter với node metadata |
| Query timeout nhưng bootstrap OK | Pool/queue, node overloaded, CL, index/query shape, replica lag | Tách pool wait, request/response và server timeout |
| Có seed reachable nhưng node khác unreachable | Cassandra quảng bá địa chỉ private/NAT không đúng | Kiểm tra advertised addresses của từng node |
| `InvalidQuery` hoặc keyspace not found | Schema/keyspace/migration hoặc quyền | Kiểm tra đúng keyspace và phiên bản schema |
| Đọc được nhưng ghi lỗi | Quyền chỉ SELECT, consistency cao hơn khả năng replica | Authorization, RF, CL, replica health |
| Lỗi khi DC khác mất | Client/consistency/replication thực tế khác policy | Kiểm tra LOCAL_* vs global CL, topology và cross-DC dependencies |
| Mỗi request tạo nhiều connection | Session được xây mới liên tục | Quản lý singleton lifecycle, pool và concurrency |

Khi `CqlSession.builder().build()` throw, **không** chỉ in `ex.getMessage()` và kết luận “IP sai”. Một exception tổng hợp có thể chứa nhiều lỗi riêng: một host DNS fail, một host từ chối auth, một host mismatch TLS. Phân loại theo operation phase và per-node cause.

### Điều gì xảy ra nếu mọi contact point chết sau khi session đã hoạt động?

Sau bootstrap, driver đã có topology và những data connections riêng. Một contact point ban đầu chết **không nhất thiết** làm mọi truy vấn thất bại nếu các node khác còn phục vụ và load-balancing policy cho phép. Ngược lại, nếu không bootstrap được lúc startup vì mọi seed unavailable, driver có thể không đủ thông tin ban đầu để khám phá cluster.

Không phải cứ thêm hàng chục contact point là sửa được application config sai. Tập seed nhỏ, đa dạng failure domain và có kiểm tra DNS/advertised address thường hữu ích hơn một danh sách quá lớn thiếu bảo trì.

### Timeout phải được gắn đúng pha

Lỗi có thể xảy ra khi DNS, TCP connect, TLS, auth, schema/metadata init, lấy connection từ pool, chạy statement, chờ replica quorum hoặc nhận response. Timeout của **lệnh ghi** có thể xảy ra sau khi server đã áp dụng lệnh, tạo **unknown write outcome**; không tự động retry `counter += 1` hoặc thanh toán không idempotent chỉ vì mất phản hồi.

## 13. Tối ưu vận hành: pool, timeout, consistency và backpressure

Một session sống lâu không có nghĩa có thể gửi request vô hạn. Connection pools, protocol stream IDs, coordinator load và executor threads đều có giới hạn. Những nguyên tắc nên áp dụng:

1. **Tái sử dụng session** và prepared statement; đừng tạo session trong vòng lặp.
2. Dùng giới hạn in-flight requests, backpressure và timeouts theo tổng deadline của API.
3. Đừng tăng connection pool hoặc timeout không giới hạn khi query thiếu partition key hoặc replica đang quá tải.
4. Ưu tiên node local theo cấu hình đúng để giảm network round-trip và kiểm soát chi phí liên DC.
5. Phân biệt driver-side timeout với server-side read/write timeout và unavailable response; retry policy phải hiểu idempotency.
6. Ghi log/metrics theo loại query và DC/node group đã được chuẩn hóa; không dùng order ID, tenant ID như metric labels có cardinality vô hạn.
7. Khi deployment có nhiều local DC, theo dõi remote network latency/replication lag và read consistency thay vì nhìn riêng JVM CPU.

### Consistency level ví dụ

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

var stmt = SimpleStatement.builder(
        "SELECT status FROM orders_app.orders_by_id " +
        "WHERE tenant_id=? AND order_id=?"
    )
    .addPositionalValues(authorizedTenant, orderId)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();
```

Statement có cả partition key được bind và CL tường minh. Nhưng lựa chọn `LOCAL_QUORUM` phải dựa trên RF/schema/thời gian phản hồi mong muốn, không phải vì tên nó “an toàn hơn” trong mọi bối cảnh. Với LWT, cần phân biệt **regular CL** và **serial CL**; một session có local DC đúng không thay thế việc chọn LWT khi cần conditional update.

### Thận trọng với automatic retries

Một request có thể được retry ở driver, repository, service và HTTP gateway. Nếu client không biết write đã commit hay chưa, gửi lại lệnh tăng counter/append event với ID mới có thể làm tác dụng phụ lặp. Dùng stable operation ID, conditional mutation, idempotent upsert và đối soát khi kết quả chưa rõ.

Đối với phép đọc thuần túy, retry có giới hạn thường dễ an toàn hơn, nhưng vẫn cần deadline và giới hạn request storm. Mỗi layer phải biết ai sở hữu retry policy.

## 14. Bài kiểm thử tích hợp: chứng minh đúng contact points và local DC

Unit test có thể kiểm tra việc parse cấu hình nhưng **không chứng minh** driver khám phá topology hoặc route query đúng. Cần một cluster Cassandra thật hoặc môi trường thử với nhiều node/DC khi muốn kiểm chứng locality và failover.

### Ma trận kiểm thử

| Kịch bản | Cấu hình/tác động | Kỳ vọng |
| --- | --- | --- |
| Bootstrap chuẩn | Hai seed `dc1` reachable, local DC `dc1` | Session mở, metadata chứa node/DC phù hợp |
| Một seed unreachable | Một seed tắt, seed còn lại sống | Có đường bootstrap hoặc lỗi rõ nếu không đủ kết nối |
| Mọi seed unreachable | Firewall/DNS hoặc node tắt | Fail fast có thời hạn, log per-node cause an toàn |
| Local DC sai | Khai `dcX` nhưng cluster chỉ có `dc1`/`dc2` | Không âm thầm route sai mà không có bằng chứng |
| Seed remote DC | Chỉ khai seed `dc2` nhưng local DC `dc1` | Kiểm tra discovery tới dc1 và latency; nhận diện sai topology |
| Advertised address không reachable | Seed qua LB/NAT, node metadata trả IP private | Bootstrap có thể thành công nhưng query/node connections lỗi |
| TLS sai CA | Client không tin certificate | Authentication/TLS được phân loại, không tắt verify |
| Credential sai | Đổi mật khẩu test thành sai | AuthN lỗi, không retry vô hạn |
| Account thiếu quyền | User read-only cố INSERT | AuthZ lỗi, không nhầm với mất cluster |
| Keyspace chưa có | Khai default keyspace không tồn tại | Lỗi startup/query rõ, không tự tạo ở request |
| RF/CL không khớp | RF=3, giảm node local, thử LOCAL_QUORUM | Ghi rõ availability, timeout và replica replies |
| Node local mất giữa query | Fault injection trên cluster thử | Driver xử lý routing/topology, outcome phù hợp |
| DC remote mất | App dùng local DC và LOCAL_* | Đánh giá khả năng phục vụ local, không suy đoán remote effect |
| Ghi timeout sau khi gửi | Proxy chặn response | `UNKNOWN`; retry không phá invariant |
| Nhiều HTTP request song song | Dùng chung một session | Không bootstrap mỗi request, đo pool/in-flight |
| Redeploy/rotation | Thay secret/cert hoặc DNS node | Đường refresh/reconnect đúng policy, không lộ secret |

### Phép thử không cần production

- Với test một node replica set? Cassandra **không** dùng replica set MongoDB; hãy dựng đúng cluster Cassandra/test environment tương ứng.
- Với một Cassandra container, có thể test CQL Driver, prepared statements, keyspace và authentication đơn giản; **không** thể chứng minh DC routing/replica failover.
- Muốn test hai DC cần topology thật hoặc môi trường giả lập có nhiều node với snitch/replication strategy phù hợp.
- Test localDC mismatch nên xác minh exception và diagnostic, không chỉ nhìn log có chữ “dc”.
- Thử fault injection trên hệ được phép; không ngắt node production dùng chung để lấy số đo.

### Oracle và bằng chứng

Ghi vào báo cáo: phiên bản Cassandra/driver/JVM, contact points **đã làm sạch**, local DC thực, các DC được discover, keyspace replication/RF, CL của statement, request timeout, TLS/auth profile, số node reachable, độ trễ P95/P99, lỗi bootstrap/per-node, traffic/node load và kết quả query sau failover.

Phân loại test thành:

- **PASS:** metadata/routing/response và invariant phù hợp hợp đồng với bằng chứng.
- **FAIL:** có vi phạm xác minh được, chẳng hạn lộ tenant khác, không chọn local DC khi policy yêu cầu hoặc retry write tạo tác dụng phụ trùng.
- **INCONCLUSIVE:** fault injection không tạo đúng tình huống hoặc client timeout mà thiếu event/operation ID để biết server đã commit.

Không khẳng định cluster “high availability” chỉ vì kết nối thành công một lần từ IDE.

## 15. Runbook xử lý sự cố khởi tạo CqlSession

Khi service Java không vào trạng thái ready vì Cassandra:

1. **Đọc cấu hình đã được redacted:** deployment/profile, danh sách seed, port, local DC, keyspace, auth/TLS mode. Không log secret value.
2. **Xác nhận network context:** container/pod/VM có DNS và TCP route tới ít nhất một seed không, và cổng đó có chạy native CQL?
3. **Kiểm tra certificate/credential:** phân biệt TLS handshake, authn và authz; không dùng tài khoản admin để tắt lỗi tạm.
4. **So tên DC thực:** metadata snitch/cluster có `dc1` hay `datacenter1`? local DC Java có khớp chính xác không?
5. **Kiểm tra advertised addresses:** driver đã khám phá các node nào? IP/DNS của các node này có reachable từ app không?
6. **Xác nhận keyspace/RF:** keyspace tồn tại, có replica trong DC mong muốn, consistency level không đòi số xác nhận bất khả thi?
7. **Phân tích per-node cause:** `AllNodesFailedException` có thể gói nhiều lỗi khác nhau; xem cause không lộ secret.
8. **Phân loại query vs session lỗi:** bootstrap tốt nhưng `SELECT` chậm có thể do query shape, pool wait, disk, compaction hay node overloaded.
9. **Giới hạn retry và overload:** tránh nhiều pod cùng rebuild session liên tục với backoff bằng nhau; dùng jitter/circuit breaker khi cần.
10. **Xác minh khắc phục bằng lệnh thật:** thực thi câu query có partition key và quyền đúng, theo consistency level của service; đo latency và metadata sau khôi phục.

### Không dùng contact points như một cơ chế “cân bằng tải thủ công”

Một sai lầm là mở ba session, mỗi session trỏ tới một node, rồi round-robin theo ứng dụng. Điều này thường làm mất lợi ích của token-aware routing và cluster metadata, tăng connection overhead, gây sai lệch session lifecycle. Một `CqlSession` được cấu hình đúng có thể route nhiều request qua các coordinator được driver chọn.

Nếu có yêu cầu hard isolation giữa nhiều cluster hoặc nhiều security identities, mở nhiều session **có chủ đích** và quản lý rõ resource/qualifier; không tạo một session cho mỗi node chỉ để “tăng HA”.

## 16. Bài tập tổng hợp: dịch vụ đơn hàng Java chạy trên hai datacenter

Một hệ thống có cluster Cassandra:

```text
dc-hcm:
  cas-hcm-1:9042
  cas-hcm-2:9042
  cas-hcm-3:9042

dc-sgp:
  cas-sgp-1:9042
  cas-sgp-2:9042
  cas-sgp-3:9042

Keyspace: commerce
Replication: NetworkTopologyStrategy
  dc-hcm: 3
  dc-sgp: 3

Service A triển khai gần dc-hcm
Service B triển khai gần dc-sgp
```

Dịch vụ có API đọc đơn theo `(tenant_id,order_id)`, liệt kê lịch sử theo khách/tháng và ghi một event `OrderPaid`. Dữ liệu nguồn thanh toán có thể nằm trong MongoDB; Cassandra có thể là read model nhận event qua outbox. Phần Redis cache và Neo4j recommendation được đồng bộ sau.

**Nhiệm vụ thực hành:**

1. Chọn hai contact points cho Service A và Service B; giải thích vì sao không nhất thiết liệt kê tất cả sáu node.
2. Chọn đúng `localDatacenter` cho mỗi service, phân biệt với tên cloud region và với keyspace RF.
3. Viết mã `CqlSession.builder()` cho Service A và biến thể `application.conf`/Spring Boot. Quản lý session như một singleton được đóng khi ứng dụng tắt.
4. Dùng metadata `getNodes()` để kiểm tra mỗi DC và các địa chỉ được khám phá có thể truy cập.
5. Tạo PreparedStatement đọc đơn theo partition key; chọn CL `LOCAL_ONE` hay `LOCAL_QUORUM` theo contract, không dựa vào tên CL đơn lẻ.
6. Kiểm thử một seed chết trước bootstrap; giải thích khác biệt với một seed chết **sau** khi session đã discover toàn cluster.
7. Cố tình khai local DC sai rồi phân tích lỗi. Thử contact points là địa chỉ LB có metadata trả IP private để phát hiện vấn đề advertised address.
8. Thiết kế kiểm thử TLS, credential sai, thiếu keyspace, mất node local, mất DC remote và timeout khi request ghi đang bay.
9. Giải thích vì sao contact points không phải coordinator cố định, tại sao session không phải transaction và tại sao nó không tự bảo đảm đồng bộ Redis/Neo4j.
10. Đề xuất log/metrics và runbook an toàn, tránh in mật khẩu, token hoặc địa chỉ nhạy cảm ra API response.

**Gợi ý đối chiếu:**

- Service A chọn seed từ `cas-hcm-*` và `localDatacenter="dc-hcm"`; Service B chọn `cas-sgp-*` và `"dc-sgp"`. Driver dùng chúng để bootstrap rồi khám phá topology, không mặc định mọi query đi qua seed.
- Tạo một `CqlSession` sống lâu cho mỗi cấu hình cluster/identity và tái sử dụng PreparedStatement. Trong Spring, chọn auto-config hoặc bean tự tạo có lifecycle rõ ràng.
- Keyspace `commerce` có RF=3 mỗi DC; `LOCAL_QUORUM` thường cần hai local replicas, khác với `localDatacenter` là nhãn định tuyến.
- Nếu seed reachable nhưng node được discover không reachable, cần sửa network/advertised addresses/provider configuration, không chỉ thêm seed.
- Một write timeout có thể để kết quả chưa xác định; eventId/idempotency và đối soát nguồn là cần thiết. Cassandra read model không thay thế transaction nguồn MongoDB.
- Kiểm thử trên cluster nhiều node/DC để chứng minh bootstrap và locality; một node đủ kiểm tra CRUD cơ bản nhưng không chứng minh failover/replication.

**Điểm cần nhớ:** khởi tạo `CqlSession` đúng không chỉ là truyền IP và gọi `build()`. **Contact points phục vụ khám phá ban đầu; local datacenter định hướng lựa chọn node; keyspace replication/consistency quyết định bảo đảm dữ liệu; session giữ kết nối và metadata lâu dài.** Khi các lớp này được cấu hình và kiểm chứng đồng bộ với topology thật, ứng dụng Java mới có cơ sở truy cập Cassandra ổn định, hiệu quả và có thể chẩn đoán khi lỗi xảy ra.

