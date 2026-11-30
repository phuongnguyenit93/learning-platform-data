# Quản lý phiên bản thư viện và khả năng tương thích với máy chủ

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java cần truy cập nhiều kiểu lưu trữ NoSQL: MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Việc chọn đúng driver chỉ là bước đầu. Khi triển khai và nâng cấp, nhóm phát triển phải quản lý **phiên bản thư viện, JDK, framework, giao thức mạng, phiên bản máy chủ và tính năng được sử dụng** như một tập hợp thống nhất.

Một ứng dụng có thể **biên dịch thành công** nhưng lỗi ngay lúc mở kết nối; hoặc kết nối thành công nhưng không thực hiện được một lệnh mới trên server cũ. Nghiêm trọng hơn, client vẫn đọc/ghi được trong thử nghiệm đơn giản nhưng lỗi khi cluster failover, khi dùng TLS, khi xảy ra timeout hoặc khi một tính năng giao dịch cần mức hỗ trợ cụ thể từ máy chủ.

Mục tiêu của bài học là biết cách lập ma trận tương thích, giữ dependency nhất quán, thiết kế quy trình nâng cấp có kiểm chứng và nhận diện sự cố tương thích trước khi ảnh hưởng đến dữ liệu production.

## 1. Tương thích không chỉ là số phiên bản

Một tích hợp Java–NoSQL hoạt động qua nhiều lớp:

~~~text
Ứng dụng Java và mã nghiệp vụ
          |
          v
JDK / JVM / cấu hình TLS / hệ điều hành
          |
          v
Spring Boot / Spring Data (nếu dùng)
          |
          v
Driver và các dependency đi kèm
          |
          v
Giao thức mạng, authentication, TLS, discovery/routing
          |
          v
MongoDB / Redis / Cassandra / Neo4j server
          |
          v
Tính năng thật: truy vấn, transaction, index, failover, consistency
~~~

Một tổ hợp phiên bản phải được đánh giá trên **năm mặt**:

| Mặt tương thích | Câu hỏi cần trả lời | Ví dụ lỗi |
| --- | --- | --- |
| **Mã và bytecode Java** | Driver chạy được trên JDK đang triển khai và framework có hỗ trợ API của driver không? | `UnsupportedClassVersionError` hoặc `NoSuchMethodError` |
| **Dependency trong classpath** | Có một tập phiên bản đồng nhất cho các module của driver, Netty, codec, logging và Spring Data không? | `NoClassDefFoundError` khi chạy dù dự án build thành công |
| **Giao thức và kết nối** | Client và server có thương lượng được phiên bản protocol, TLS, auth và topology không? | Handshake thất bại, routing sai node, lỗi chứng chỉ |
| **Tính năng** | Server cụ thể hỗ trợ câu lệnh, transaction, loại dữ liệu, index và mức nhất quán đang dùng không? | Kết nối được nhưng lệnh bị từ chối hoặc mang ngữ nghĩa khác |
| **Vận hành và nâng cấp** | Khi cluster chứa cả node cũ và mới, driver có làm việc được suốt quá trình rolling upgrade không? | Sự cố chỉ xuất hiện khi thay primary hoặc thay node |

**Tương thích kết nối** khác với **tương thích đầy đủ tính năng**. Một compatibility matrix có thể phân loại tổ hợp thành “hỗ trợ toàn bộ”, “kết nối được nhưng thiếu tính năng mới”, “chưa được kiểm thử” hoặc “không hỗ trợ”. Không thể suy từ việc `PING`/`RETURN 1` thành công rằng giao dịch nhiều bản ghi, tìm kiếm vector hoặc failover cũng đã được bảo đảm.

### 1.1. Cách ghi nhận một môi trường cụ thể

Không nên ghi đơn giản “dùng MongoDB mới nhất”. Hãy lưu một **compatibility inventory** có thể tái hiện:

~~~yaml
# Ví dụ hồ sơ kỹ thuật, không phải cấu hình trực tiếp của driver.
service: order-service
runtime:
  java: "21"
  framework: "Spring Boot - phiên bản được khóa trong build"
datastores:
  mongodb:
    driver: "phiên bản thực tế trong runtimeClasspath"
    server: "phiên bản thấp nhất và cao nhất trong cluster"
    deployment: "replica set"
    features: ["retryable writes", "transactions"]
  redis:
    client: "Lettuce - phiên bản thực tế"
    server: "phiên bản đang triển khai"
    topology: "Redis Cluster"
    protocol: "RESP2 hoặc RESP3 đã kiểm chứng"
  cassandra:
    driver: "Java Driver - phiên bản thực tế"
    server: "phiên bản thấp nhất và cao nhất trong cluster"
    topology: "multi-node, local DC xác định"
    features: ["prepared statements", "LWT"]
  neo4j:
    driver: "Java Driver - phiên bản thực tế"
    server: "phiên bản đang triển khai"
    protocol: "Bolt được driver/server thương lượng"
    features: ["managed transactions"]
verification:
  official_matrix_checked_on: "ngày xác minh"
  integration_test_run: "mã CI build và ngày thực thi"
  owner: "nhóm chịu trách nhiệm cập nhật"
~~~

Đây là **mẫu dữ liệu quản lý**, các giá trị mô tả cần thay bằng phiên bản, topology và tính năng thật của dự án. Với cụm đang rolling upgrade, hãy ghi **mọi phiên bản node có thể được client truy cập**, không chỉ phiên bản mong muốn ở cuối quá trình.

## 2. Đặc điểm tương thích của từng hệ NoSQL

Mỗi hệ sử dụng một giao thức, mô hình tính năng và cách triển khai riêng. Vì vậy không thể dùng chung quy tắc kiểu “driver phiên bản N luôn hoạt động với server N hoặc N+1”.

### 2.1. MongoDB: Java Driver, wire protocol và tính năng server

Với ứng dụng Java không dùng Spring Data, một lựa chọn phổ biến là **MongoDB Java Sync Driver** (artifact `org.mongodb:mongodb-driver-sync`). Ứng dụng reactive sử dụng dòng driver reactive phù hợp; Spring Data MongoDB bao bọc driver và có **ma trận hỗ trợ riêng**.

Khi đối chiếu phiên bản, cần kiểm tra:

- **Driver ↔ MongoDB Server:** tài liệu chính thức có bảng đánh dấu tương thích đầy đủ, một phần, không hỗ trợ hoặc chưa thử nghiệm. Với MongoDB Server 9.0, tài liệu hiện hành mô tả Java Driver dòng 5.12 trở lên là nhóm có hỗ trợ đầy đủ; đây là **ví dụ có ngày**, không phải quy tắc bất biến cho các lần nâng cấp sau.
- **Driver ↔ JDK:** Java driver có yêu cầu runtime riêng; kiểm tra cả mức JDK tối thiểu và tính tương thích với JDK/virtual threads nếu dự án sử dụng.
- **Deployment:** standalone, replica set và sharded cluster không có cùng khả năng cho mọi cơ chế transaction, retry và failover.
- **Feature gating:** session, transaction, API ổn định, loại index hoặc cú pháp aggregation cần được xác nhận theo **phiên bản và cấu hình server**.

Ví dụ một ứng dụng gọi `collection.insertOne(...)` thành công không đủ chứng minh transaction qua nhiều collection có thể hoạt động; phải kiểm thử đúng topology, session, read concern, write concern và tình huống primary đổi. Khi dùng Spring Data MongoDB, việc thay trực tiếp jar driver có thể phá vỡ tương thích giữa Spring Data và các lớp driver đang được sử dụng.

Nguồn tra cứu: [MongoDB Client Library Compatibility Tables](https://www.mongodb.com/docs/drivers/compatibility/?driver-language=java&java-driver-framework=java-sync) và [MongoDB Java Sync Driver Upgrade Guide](https://www.mongodb.com/docs/drivers/java/sync/current/reference/upgrade/).

### 2.2. Redis: client, RESP2/RESP3 và topology

Hai thư viện Java thường gặp là **Lettuce** (`io.lettuce:lettuce-core`) và **Jedis** (`redis.clients:jedis`). Lettuce hỗ trợ kiểu truy cập đồng bộ, bất đồng bộ và reactive; Jedis có API đồng bộ. Chọn một client phù hợp với mô hình sử dụng thay vì kéo cả hai vào classpath một cách không cần thiết.

Các điểm phải đối chiếu:

- **Protocol:** Redis dùng RESP; thay phiên bản client có thể thay cách chọn RESP2/RESP3 hoặc cách giải mã dữ liệu. Hãy kiểm tra server hoặc dịch vụ Redis đang dùng có hỗ trợ chế độ yêu cầu hay không. Khả năng RESP3 của **Redis Open Source** và các phiên bản sản phẩm **Redis Software** phải đối chiếu theo tài liệu tương ứng; không lấy điều kiện của một sản phẩm áp cho sản phẩm khác.
- **Lệnh và module:** hỗ trợ protocol không đồng nghĩa mọi lệnh, module tìm kiếm, JSON hay kiểu dữ liệu mới đều tồn tại trên server.
- **Topology:** standalone, Sentinel và Redis Cluster cần cách kết nối, discovery và xử lý failover khác nhau. Client dùng cho Cluster phải xử lý chuyển slot, chuyển hướng `MOVED`/`ASK` và các ràng buộc lệnh nhiều key.
- **Bảo mật:** TLS, ACL, chứng chỉ và user/password có thể quyết định khả năng kết nối dù phiên bản client/server được đánh dấu tương thích.

Ví dụ khi nâng cấp client Lettuce và thay đổi chế độ RESP, hãy kiểm tra kiểu dữ liệu trả về, pipeline, Pub/Sub và các lệnh module đang được gọi. Nếu cần giữ RESP2 trong một giai đoạn chuyển đổi, có thể **cấu hình protocol tường minh bằng API mà phiên bản Lettuce đang dùng cung cấp**, rồi kiểm chứng trên server mục tiêu; không nên dựa vào giá trị mặc định có thể thay đổi qua release.

Nguồn tra cứu: [Redis Lettuce Guide](https://redis.io/docs/latest/develop/clients/lettuce/), [Redis Jedis Guide](https://redis.io/docs/latest/clients/jedis/) và [Redis Software RESP Compatibility](https://redis.io/docs/latest/operate/rs/references/compatibility/resp/).

### 2.3. Cassandra: native protocol và thay đổi major API của driver

Ứng dụng Java truy cập Cassandra qua Java Driver và CQL. Dòng driver 4.x dùng các kiểu như `CqlSession`, `PreparedStatement`, `BoundStatement` trong package `com.datastax.oss.driver.api.core`. **Driver 4 không tương thích nhị phân với driver 3**: chỉ thay phiên bản dependency có thể làm hỏng import, lời gọi API, mapper hoặc mã hỗ trợ đang được biên dịch theo driver cũ.

Những điều cần đối chiếu:

- **Version của driver ↔ Cassandra server/native protocol:** driver và server thương lượng phiên bản protocol được hỗ trợ; không có nghĩa mọi tính năng của một Cassandra release mới đều hoạt động qua driver cũ.
- **Java runtime:** dòng driver và bản vá cụ thể có mức JDK hỗ trợ riêng; cần đọc tài liệu của release được chọn.
- **Local datacenter và topology:** driver phải biết topology, discovery và local DC; khi đổi node/cluster, cấu hình contact points và chính sách định tuyến có thể tác động độ trễ và khả năng kết nối.
- **CQL, kiểu dữ liệu và tính năng:** LWT, collection, UDT, vector hoặc thay đổi schema cần kiểm thử trực tiếp khi server nâng cấp.
- **Module phụ thuộc:** core driver, query builder và mapper runtime/processor nếu dùng cần đồng bộ phiên bản phù hợp.

Tài liệu hiện hành của dự án Java Driver do Apache quản lý, trong khi tài liệu lịch sử của DataStax vẫn hữu ích để hiểu các bước nâng từ dòng cũ. Cần phân biệt **artifact thực tế được chọn** với tên nhà duy trì hoặc đường dẫn tài liệu; không tự suy nhóm package thay đổi khi tổ chức duy trì thay đổi.

Nguồn tra cứu: [Apache Cassandra Java Driver](https://apache.github.io/cassandra-java-driver/) và [Java Driver Upgrade Guide](https://apache.github.io/cassandra-java-driver/4.18.0/upgrade-README/).

### 2.4. Neo4j: Java Driver, Bolt, Cypher và yêu cầu JDK

Neo4j Java Driver (`org.neo4j.driver:neo4j-java-driver`) kết nối qua giao thức **Bolt**. Khi nâng cấp, cần kiểm tra **cả phiên bản Bolt được thương lượng và cú pháp Cypher/tính năng** của server. Việc dùng driver mới không tự chuyển đổi tất cả truy vấn Cypher cũ.

Theo tài liệu cài đặt hiện hành, **driver dòng 6.x yêu cầu Java 17 trở lên** và tương thích với Neo4j Server 4.4.x, 5.x, 2025.x và 2026.x. Điều này minh họa cách một driver mới có thể kết nối cả server cũ lẫn mới, nhưng ứng dụng vẫn phải đáp ứng phiên bản JDK tối thiểu.

Với kiến trúc cluster, cần chọn đúng URI `neo4j://` hoặc `neo4j+s://` để sử dụng định tuyến; URI `bolt://` thường đại diện kết nối trực tiếp. Các biến thể `+s` và `+ssc` có yêu cầu về chứng chỉ khác nhau; **không dùng chế độ chấp nhận chứng chỉ không tin cậy để che lỗi TLS của môi trường production**.

Tài liệu nâng cấp Neo4j đề xuất nâng driver trước server trong trường hợp ma trận tương thích cho phép, vì thường dễ rollback phiên bản ứng dụng hơn rollback dữ liệu/schema của máy chủ. Dù vậy, vẫn cần thử các câu Cypher, transaction, bookmark và routing được ứng dụng dùng.

Nguồn tra cứu: [Neo4j Java Driver Installation](https://neo4j.com/docs/java-manual/current/install/), [Neo4j Driver Upgrade](https://neo4j.com/docs/java-manual/current/upgrade/) và [Bolt Compatibility](https://neo4j.com/docs/bolt/current/bolt-compatibility/).

## 3. Quản lý dependency Java để tránh lệch phiên bản

Các driver Java không tồn tại đơn lẻ: chúng có thể phụ thuộc vào thư viện network, serialization, logging, metrics và HTTP. Một ứng dụng dùng nhiều công nghệ NoSQL càng dễ gặp **dependency convergence** hoặc **classpath conflict**.

### 3.1. Chọn một nguồn quản lý phiên bản chính

Nếu sử dụng Spring Boot, cách triển khai phổ biến là để **Spring Boot dependency management/BOM** quản lý các phiên bản mà phiên bản Boot đó đã kiểm thử cùng Spring Data. Ví dụ trong một dự án Spring Boot đã cấu hình parent hoặc BOM:

~~~xml
<!-- Đoạn trích pom.xml; Spring Boot parent/BOM được cấu hình ở nơi khác. -->
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-mongodb</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-redis</artifactId>
    </dependency>
</dependencies>
~~~

Chỉ khai báo starter của **những hệ thực sự sử dụng**. Đoạn trên minh họa cách dựa vào BOM; nó không phải yêu cầu mọi microservice phải kết nối MongoDB và Redis. Tùy phiên bản Spring Boot, tên module/starter hoặc phạm vi quản lý có thể khác; luôn tra đúng tài liệu của **release Boot đang khóa**.

Nếu dùng driver trực tiếp, có thể khai báo tọa độ Maven tương ứng:

| Hệ | Artifact phổ biến | Điều cần chú ý |
| --- | --- | --- |
| MongoDB Java Sync | `org.mongodb:mongodb-driver-sync` | Các module BSON và driver core đi kèm phải cùng dòng tương thích. |
| Redis Lettuce | `io.lettuce:lettuce-core` | Kiểm tra Netty, protocol và Spring Data Redis nếu có. |
| Redis Jedis | `redis.clients:jedis` | Kiểm tra API theo major version, cách pooling và Cluster/Sentinel. |
| Cassandra Java Driver | `com.datastax.oss:java-driver-core` (dòng 4.x thường gặp) | Query builder/mapper cùng dòng; kiểm tra tọa độ được công bố bởi release được chọn. |
| Neo4j Java Driver | `org.neo4j.driver:neo4j-java-driver` | Kiểm tra JDK tối thiểu và Bolt/server matrix. |

**Không tự ý thêm một bản driver mới nhất bên cạnh Spring Data** nếu bản Spring Data hiện tại được xây dựng và kiểm thử với API khác. Một bản nâng có thể vẫn compile nhưng gây `NoSuchMethodError`, `AbstractMethodError` hoặc lỗi serialization ở runtime.

### 3.2. Kiểm tra dependency tree thay vì nhìn mỗi pom.xml

Với Maven:

~~~sh
# Liệt kê các dependency hiệu lực theo đồ thị.
mvn dependency:tree

# Chỉ tập trung vào các thư viện liên quan.
mvn dependency:tree -Dincludes=org.mongodb:*,io.lettuce:*,redis.clients:*,com.datastax.oss:*,org.neo4j.driver:*

# Kiểm tra effective POM để thấy quản lý version thực tế.
mvn help:effective-pom
~~~

Với Gradle:

~~~sh
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath --dependency mongodb-driver-sync
./gradlew dependencyInsight --configuration runtimeClasspath --dependency lettuce-core
./gradlew dependencyInsight --configuration runtimeClasspath --dependency neo4j-java-driver
~~~

Trên Windows có thể dùng `gradlew.bat` tương ứng. Khi dùng Maven trên PowerShell, nếu tham số có ký tự bị shell diễn giải, hãy đặt toàn bộ `-Dincludes=...` trong dấu nháy phù hợp.

Đặc biệt cần phân biệt **compileClasspath** và **runtimeClasspath**: bản được dùng lúc biên dịch có thể khác bản thực sự được đóng gói vào JAR/container vì dependency resolution, profile hoặc plugin build. Với Spring Boot executable JAR, hãy kiểm tra tập dependency cuối cùng được đóng gói.

### 3.3. Các nguyên tắc khóa phiên bản

- Khóa phiên bản thông qua parent/BOM, dependency constraints hoặc version catalog và commit cùng source; tránh `LATEST`, `RELEASE` hoặc dải version động trong đường build production.
- Nếu buộc phải override một dependency do CVE, ghi lý do, đánh giá tính tương thích của module sử dụng và chạy lại integration test. Không cho rằng “bản vá mới hơn” luôn tương thích ABI.
- Xem xét SBOM, quy trình quét lỗ hổng, ngày EOL và lịch release notes của driver cùng server. Một cấu hình hỗ trợ kết nối nhưng đã EOL vẫn có rủi ro bảo trì.
- Chọn JDK thống nhất giữa local, CI và container runtime. Dùng toolchain để kiểm soát compile target và chạy thử **JVM đúng phiên bản production**.
- Không tự động nâng tất cả driver theo nhịp server nếu ứng dụng không có nhu cầu; mọi nâng cấp phải có mục tiêu và bằng chứng tương thích.

## 4. Thiết lập ma trận thử nghiệm thay vì chỉ tin vào bảng hỗ trợ

Ma trận chính thức là điều kiện đầu vào quan trọng, nhưng **hệ thống thực tế** còn có proxy, network policy, TLS, cấu hình auth, schema, index và code nghiệp vụ. Mỗi thay đổi driver/server cần được kiểm chứng trên tập tính năng mà ứng dụng thực sự gọi.

Giả sử muốn chuyển từ bộ `D0 + S0` (driver hiện tại, server hiện tại) sang `D1 + S1`:

| Tổ hợp | Mục tiêu kiểm thử | Kết luận trước khi thử |
| --- | --- | --- |
| **D0 + S0** | Baseline để đối chiếu hiệu năng và chức năng | Đã chạy production nhưng vẫn cần đo baseline |
| **D1 + S0** | Xem có nâng driver trước được không | Chỉ hợp lệ nếu tài liệu vendor và JDK/framework cho phép |
| **D0 + S1** | Nếu rollout server trước, client cũ còn hoạt động không | Cần kiểm tra matrix; có thể mất tính năng hoặc không kết nối |
| **D1 + S1** | Trạng thái đích | Phải qua kiểm thử tính năng, failure và hiệu năng |
| **D1 + mixed S0/S1** | Trường hợp rolling upgrade, node cũ mới cùng tồn tại | Chỉ áp dụng khi server hỗ trợ topology nâng cấp hỗn hợp đó |

Không mặc định hai bản server bất kỳ có thể **cùng tham gia một cluster** trong quá trình nâng cấp. Kế hoạch rolling upgrade phải theo **tài liệu nâng cấp server cụ thể**, vì khả năng downgrade, thay đổi định dạng lưu trữ hoặc chế độ tương thích có giới hạn riêng.

### 4.1. Một bộ kiểm thử tối thiểu có giá trị

| Nhóm kiểm thử | Điều kiện cần chứng minh |
| --- | --- |
| **Startup và kết nối** | Chạy trên JDK đích, dependency resolved đúng, handshake/TLS/auth thành công |
| **Đọc/ghi cơ bản** | Ghi một bản ghi bằng API thường dùng rồi đọc lại chính xác kiểu dữ liệu |
| **Tính năng quan trọng** | MongoDB: index/session/transaction; Redis: lệnh, RESP, Cluster; Cassandra: prepared statement/LWT; Neo4j: Cypher/transaction |
| **Topology và failover** | Thay primary, failover Sentinel/Cluster, node Cassandra down, Neo4j routing theo topology được hỗ trợ |
| **Timeout và retry** | Xác định thao tác có thể đã commit khi client timeout; retry không tạo ghi trùng hoặc sai số dư |
| **Tải** | So sánh p95/p99 latency, connection pool, CPU/RAM, retry rate và throughput |
| **Migrate/rollback** | Có quay lại được bản ứng dụng trước không; dữ liệu mới có tương thích với client/schema cũ không |

Testcontainers hoặc môi trường container là cách thuận tiện để chạy integration test với **một phiên bản server xác định**. Nhưng một container đơn lẻ không thay thế thử nghiệm replica set, Redis Cluster, Cassandra multi-node hay Neo4j cluster khi chức năng phụ thuộc topology.

### 4.2. Một smoke test minh họa bằng Neo4j Java Driver

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Values;

// Dùng URI, username và password lấy từ secret/config ngoài mã nguồn.
try (var driver = GraphDatabase.driver(uri, AuthTokens.basic(username, password))) {
    driver.verifyConnectivity();  // Đường kết nối và xác thực hiện tại.

    try (var session = driver.session()) {
        long actual = session.executeRead(tx ->
            tx.run("RETURN $number AS result", Values.parameters("number", 42))
              .single()
              .get("result")
              .asLong()
        );
        if (actual != 42L) {
            throw new IllegalStateException("Unexpected query result");
        }
    }
}
~~~

Đây là **smoke test**, chứng minh Java client ở runtime cụ thể có thể kết nối và thực hiện một truy vấn tối giản. Nó chưa chứng minh schema, transaction nhiều node, causal consistency, tải hay thao tác failover. Trong CI, cần bổ sung test nghiệp vụ có dữ liệu cô lập và dọn dẹp phù hợp.

Một số phép kiểm tra tương ứng ở các hệ khác:

~~~text
MongoDB:  ping/hello + insert/read + transaction nếu deployment hỗ trợ
Redis:    PING + SET/GET + lệnh thực tế, xác nhận RESP và cluster routing
Cassandra:SELECT release_version FROM system.local; +
          prepared INSERT/SELECT, điều kiện LWT nếu ứng dụng sử dụng
Neo4j:    verifyConnectivity + Cypher read/write + transaction/routing
~~~

Một số managed service hạn chế lệnh kiểm tra hoặc quyền đọc thông tin server; khi đó lấy phiên bản từ control plane/metadata được cấp quyền. Không ghi username, password hay connection string có secret vào log kiểm thử.

## 5. Quy trình nâng cấp driver và máy chủ an toàn

Một đợt nâng cấp nên có **người chịu trách nhiệm**, mục tiêu thay đổi rõ ràng và khả năng dừng hoặc quay lại trạng thái ứng dụng được kiểm chứng. Quy trình tham khảo:

1. **Chốt trạng thái hiện tại:** ghi phiên bản JDK, framework, driver, dependency tree, server trên mọi node, topology và các tính năng đang dùng.
2. **Chọn trạng thái đích:** đọc compatibility matrix, release notes, breaking changes, minimum JDK, EOL và điều kiện nâng cấp server qua từng phiên bản trung gian.
3. **Xác định đường chuyển:** nếu matrix cho phép, ưu tiên thử nâng driver trong khi server giữ nguyên; sau đó mới lập kế hoạch nâng server theo đúng hướng dẫn vendor. Với một số sản phẩm, thứ tự hoặc điều kiện nâng khác có thể bắt buộc.
4. **Thử trong CI/staging:** chạy ma trận đã định, đặc biệt với TLS/auth, schema, failover, transaction và workload đặc thù.
5. **Triển khai ứng dụng theo đợt nhỏ:** canary một phần nhỏ instance, theo dõi lỗi và latency; chỉ mở rộng rollout khi chỉ số ở mức chấp nhận.
6. **Nâng máy chủ theo runbook:** khi có rolling upgrade, theo dõi node membership, replication, phiên bản hỗn hợp, backup/restore và tình trạng cluster.
7. **Xác minh sau thay đổi:** so sánh kết quả nghiệp vụ, thời gian truy vấn, lỗi kết nối, retry, timeout và chỉ số dữ liệu; cập nhật bản ghi tương thích cùng runbook rollback.

### 5.1. Rollback phiên bản ứng dụng và rollback server là hai việc khác nhau

Rollback JAR hoặc container ứng dụng có thể tương đối dễ nếu **client cũ vẫn hiểu được schema, kiểu dữ liệu, lệnh và cấu hình kết nối**. Nếu bản mới đã ghi dữ liệu ở định dạng mà bản cũ không đọc được, rollback code đơn thuần sẽ không khôi phục tương thích.

Rollback database thường phức tạp hơn: bản server mới có thể thay đổi định dạng dữ liệu trên đĩa, metadata, index hay cấu hình cluster. Vì vậy hãy có **backup được thử khôi phục**, kế hoạch tạm dừng ghi hoặc cơ chế migration phù hợp, cùng quyết định rõ ràng về điểm không thể quay lại (*point of no return*).

Khi một phần ứng dụng cũ và mới cùng chạy, dữ liệu cần có **hợp đồng tương thích hai chiều** trong khoảng chuyển đổi: ví dụ thêm field tùy chọn trước, để reader cũ bỏ qua field mới nếu hợp lệ, sau khi mọi reader nâng xong mới bật tính năng phụ thuộc field đó. Không dùng feature flag để che một thay đổi dữ liệu không thể đọc lại.

## 6. Phân loại lỗi tương thích trong hệ thống Java

Triệu chứng giúp thu hẹp tầng cần điều tra:

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra đầu tiên |
| --- | --- | --- |
| `UnsupportedClassVersionError` lúc khởi động | JAR được biên dịch cho Java mới hơn JVM runtime | Kiểm tra `java -version` của container thật và yêu cầu JDK của driver |
| `NoSuchMethodError` / `AbstractMethodError` | Trộn phiên bản binary không tương thích giữa framework, driver hoặc dependency | Kiểm tra effective dependency tree và JAR thực sự trong runtime |
| `NoClassDefFoundError` | Thiếu JAR, sai profile, bị loại dependency hoặc shading không đúng | Đối chiếu package cuối cùng với compile/runtime classpath |
| Handshake/protocol negotiation fail | Client/server không có protocol chung hoặc proxy can thiệp | Đối chiếu matrix, protocol, server logs và cấu hình endpoint |
| `SSLHandshakeException` | Chứng chỉ, CA, hostname, JDK/TLS/cipher không tương thích | Kiểm tra truststore, certificate chain, SNI và JDK |
| Authentication/authorization failure | ACL/role/auth mechanism thay đổi; secret sai hoặc quyền không đủ | Xác định quyền ứng dụng, user và cơ chế xác thực của server |
| Lệnh mới báo unsupported | Server/edition/module không hỗ trợ tính năng được driver gọi | Đối chiếu tính năng theo release và plan sử dụng |
| Lỗi chỉ sau failover | Topology discovery, routing, retry hoặc connection pool xử lý sai | Thử failover chủ động, quan sát connection và log của client |
| Timeout và retry tăng sau nâng | Thay đổi default của client, pool, protocol, kế hoạch query hoặc tải server | So sánh cấu hình trước/sau và p95/p99 theo từng thao tác |

Một số lỗi có thể nhìn giống lỗi tương thích nhưng thực chất là **môi trường**: DNS, firewall, credential hoặc chứng chỉ hết hạn. Không vội downgrade driver khi chưa tách nguyên nhân. Ngược lại, bỏ qua các exception kiểu linkage và chỉ tăng timeout sẽ không giải quyết việc trộn JAR không tương thích.

### 6.1. Thông tin chẩn đoán cần có

Ghi trong log/metrics ở mức an toàn: phiên bản ứng dụng, phiên bản driver, JDK, server/cluster được kết nối (khi được phép), endpoint đã ẩn thông tin nhạy cảm, operation, loại exception, retry count, timeout, pool saturation và latency. Tránh log connection string có user/password, token, TLS private key hoặc toàn bộ payload nghiệp vụ.

Khi một cluster có nhiều node khác version, hãy xem **phiên bản node thực sự phục vụ lỗi**, không chỉ một node bất kỳ. Với MongoDB sharding/replica set, Redis Cluster/Sentinel, Cassandra replicas và Neo4j routing, lỗi có thể chỉ phát sinh ở một đường kết nối nhất định.

## 7. Kịch bản thực hành: chuẩn bị nâng cấp ứng dụng nhiều NoSQL

Một hệ thống có ba microservice Java:

- **Order Service** dùng Spring Data MongoDB cho đơn hàng; có transaction nhiều document trong những thao tác xác định.
- **Cart Service** dùng Lettuce với Redis Cluster để lưu giỏ hàng và TTL; có Lua script để giữ tính nguyên tử của một nhóm thao tác.
- **Recommendation Service** đọc sự kiện từ Cassandra và dùng Neo4j để truy vấn quan hệ; sử dụng prepared statements và Cypher.

Đội vận hành muốn nâng JDK, Spring Boot, driver và các server trong cùng quý. Nếu nâng đồng thời tất cả, lỗi sẽ khó quy về nguyên nhân nào và rollback phức tạp. Hãy chia thành các **đường thay đổi kiểm chứng được**:

| Thay đổi | Kiểm tra bắt buộc | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| Nâng JDK runtime | Spring Boot/driver hỗ trợ JDK; TLS; bài kiểm tra trên JVM thật | Build được nhưng runtime không nạp class hoặc handshake lỗi |
| Nâng Spring Boot | Spring Data, các driver transitively managed, dependency conflict | Adapter framework gọi API không còn tương thích |
| Nâng MongoDB driver | Server matrix; session/transaction/retry; BSON codec | Kết nối được nhưng giao dịch hoặc mapper lỗi |
| Nâng Lettuce/Jedis | RESP, Cluster/Sentinel, Lua, pool và timeout default | Routing sai slot, giải mã khác, lệnh không hỗ trợ |
| Nâng Cassandra Java Driver | Major API, native protocol, codec, local DC, LWT | Lỗi biên dịch, mất kết nối hoặc sai xử lý kết quả |
| Nâng Neo4j Java Driver | JDK tối thiểu, Bolt, routing, Cypher, bookmarks | Không mở được kết nối hoặc truy vấn sai cách |
| Nâng từng server | Mixed-version support, backup, schema, tính năng và khả năng rollback | Không thể quay lại dữ liệu/cluster trước khi nâng |

**Ví dụ về thứ tự thay đổi:** khóa JDK và dependency baseline → chạy integration test cho từng driver mới với server đang dùng → canary phiên bản ứng dụng → nâng server theo runbook riêng → kiểm thử lại các đường đọc/ghi và failover. Đây là khung quy trình; nếu ma trận của một sản phẩm không cho tổ hợp trung gian tương ứng, phải thay đổi thứ tự hoặc sử dụng bước cầu nối được vendor hỗ trợ.

Khi đánh giá kết quả, đừng chỉ đếm “0 exception”. Một thay đổi phiên bản có thể gây **regression hiệu năng** do default connection pool, serialization, codec, truy vấn hoặc retry thay đổi. Hãy so sánh cùng workload, cấu hình và topology trước/sau, ưu tiên latency ở phân vị cao, thông lượng, số connection đang dùng và số thao tác retry.

## 8. Bài tập tự kiểm tra

**Tình huống A — ứng dụng không khởi động:** sau khi nâng Neo4j Java Driver lên dòng 6.x, ứng dụng chạy trên Java 11 và ném lỗi về class version. Hãy tìm JDK tối thiểu được vendor công bố, so sánh với JDK của CI và container runtime, đề xuất lộ trình nâng JVM hoặc chọn dòng driver còn được hỗ trợ cho môi trường hiện tại.

**Tình huống B — Redis kết nối nhưng trả kết quả không như mong đợi:** ứng dụng thay Lettuce và Redis server, các lệnh đơn giản vẫn thành công nhưng một nhóm lệnh module trả lỗi. Hãy kiểm tra RESP2/RESP3, phiên bản server, phiên bản module và kiểu dữ liệu được client giải mã. Đề xuất phép thử có thể tái hiện sự cố trên staging.

**Tình huống C — chỉ fail khi chuyển primary:** ứng dụng MongoDB đọc/ghi bình thường ở trạng thái ổn định, nhưng retry tăng mạnh sau khi failover. Hãy xác minh driver/server matrix, topology replica set, timeout/pool, read/write concern và idempotency của các thao tác ghi. Đề xuất test failover có đo tỷ lệ lỗi, dữ liệu trùng và khả năng phục hồi.

**Tình huống D — build thành công nhưng chạy lỗi:** Spring Boot nâng minor, trong POM một service ép Cassandra driver core lên phiên bản khác mapper. Hãy dùng dependency tree tìm bản được chọn ở runtime, xem release notes và sửa bằng một bộ phiên bản được hỗ trợ nhất quán. Sau đó chạy lại test CQL, codec và prepared statement.

Các bài tập trên không có đáp án chỉ dựa vào một số phiên bản. Cần luôn xuất phát từ **ma trận chính thức của đúng release, dependency graph thật và bằng chứng test trên topology thật**.

## 9. Quy tắc đưa vào quy trình phát triển

Một nhóm Java làm việc với nhiều NoSQL nên duy trì những quy tắc thực thi được:

1. **Mỗi service có version inventory** ghi JDK, framework, driver, server, topology và tính năng cốt lõi.
2. **Mỗi dependency được chọn có nguồn quản lý rõ ràng**, ưu tiên BOM/constraints và lockfile theo công cụ; mọi override được ghi lý do.
3. **Mỗi nâng cấp có ma trận hỗ trợ và integration test**, bao gồm hành vi khi server hỗn hợp phiên bản hoặc failover nếu deployment yêu cầu.
4. **Các version hiện hành được rà soát định kỳ** theo security advisory, EOL, release notes và khả năng vận hành, thay vì chỉ nâng khi có lỗi production.
5. **Mỗi rollout có chỉ số chặn và kế hoạch rollback**, xét riêng việc quay lại ứng dụng và quay lại dữ liệu/máy chủ.

Chọn phiên bản driver không phải thao tác cập nhật một dòng trong `pom.xml` hay `build.gradle`. Đó là quyết định về **hợp đồng tương thích giữa mã Java, classpath, giao thức và máy chủ**. Khi hợp đồng này được ghi rõ và được kiểm thử bằng tình huống thực tế, ứng dụng có thể nâng MongoDB, Redis, Cassandra và Neo4j một cách có kiểm soát, đồng thời giữ ổn định đường truy cập dữ liệu.

### Tài liệu chính thức để đối chiếu khi triển khai

- [MongoDB Java Driver — Compatibility](https://www.mongodb.com/docs/drivers/compatibility/?driver-language=java&java-driver-framework=java-sync)
- [MongoDB Java Driver — Upgrade](https://www.mongodb.com/docs/drivers/java/sync/current/reference/upgrade/)
- [Redis — Lettuce Client](https://redis.io/docs/latest/develop/clients/lettuce/) và [Jedis Client](https://redis.io/docs/latest/clients/jedis/)
- [Apache Cassandra Java Driver — Documentation](https://apache.github.io/cassandra-java-driver/)
- [Neo4j Java Driver — Install](https://neo4j.com/docs/java-manual/current/install/) và [Upgrade](https://neo4j.com/docs/java-manual/current/upgrade/)
- [Spring Boot — Working with NoSQL Technologies](https://docs.spring.io/spring-boot/reference/data/nosql.html) và [Managed Dependency Coordinates](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html)

Các trang tương thích thay đổi theo release. Khi sử dụng bảng này cho một hệ production, cần lưu **ngày kiểm tra, phiên bản chính xác và kết quả test** của tổ hợp đã chọn.
