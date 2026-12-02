# Giữ bí mật ngoài mã nguồn và tránh lộ trong chuỗi kết nối hoặc log

## 1. Bối cảnh và mục tiêu

Ứng dụng Java thuộc **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** cần kết nối các kho NoSQL: MongoDB (document), Redis (key-value), Cassandra (wide-column), Neo4j (graph). Mỗi kết nối có endpoint, port, tên database/keyspace, tham số driver, cơ chế TLS và danh tính xác thực. **Một kết nối hoạt động được không đồng nghĩa là một kết nối được cấu hình an toàn.**

Bài học trong chương **Kết nối và cấu hình** làm rõ ba yêu cầu:

1. Giữ password, token, khóa riêng và các bí mật khác **ngoài source code, file cấu hình được commit, image và artifact xây dựng**.
2. Ngăn credential xuất hiện trong **connection URI, log khởi động, thông báo lỗi, tracing, monitoring và health endpoint**.
3. Kiểm soát **danh tính truy cập, quyền tối thiểu, TLS, thời gian sống và quy trình xoay vòng secret** của từng datastore.

Ví dụ dễ mắc:

```java
// SAI: nếu thay <PASSWORD> bằng mật khẩu thật sẽ làm lộ qua code và log.
String uri = "mongodb://app_user:<PASSWORD>@db.internal:27017/catalog";
log.info("Connecting with {}", uri);
```

URI trên chứa định danh xác thực. Nếu có credential thật, nó sẽ lọt vào source, pull request, lịch sử Git và bất kỳ hệ thống thu thập log nào. Đổi mức log từ INFO thành DEBUG không giải quyết được vấn đề vì DEBUG có thể được bật lúc xử lý sự cố.

**Nguyên tắc thiết kế:** địa chỉ kết nối là thông tin cấu hình; credential là bí mật được cấp qua kênh runtime riêng; log chỉ chứa dữ liệu chẩn đoán đã cho phép.

## 2. Bí mật có thể bị lộ qua những con đường nào?

| Loại thông tin | Ví dụ | Cách xử lý |
|---|---|---|
| Cấu hình phi bí mật | Pool size, timeout, logical name | Có thể lưu trong application.yml |
| Thông tin hạ tầng | Hostname, cluster, topology, keyspace | Hạn chế chia sẻ; không in ra API công khai nếu không cần |
| Bí mật xác thực | Password, Redis ACL secret, access token, API key | Secret manager hoặc nguồn bảo mật runtime |
| Vật liệu mật mã | TLS private key, key-store password, khóa ký | Cấp với quyền truy cập nghiêm ngặt; có quy trình thu hồi |
| Dữ liệu nhạy cảm | Giá trị BSON, Redis payload, CQL/Cypher bind parameters | Không log mặc định; quản lý retention và quyền truy cập |

Đừng chỉ kiểm tra file `application.yml`. Bí mật còn có thể xuất hiện trong Git history, file `.env`, command-line arguments, shell history, CI output, Docker layer, heap dump, process environment, exception message, driver command tracing, APM spans và Actuator. Một service có thể lấy secret đúng cách từ secret manager rồi **vô tình in cả object cấu hình chứa secret**.

Mã hóa khi lưu trữ và TLS khi truyền chỉ bảo vệ các giai đoạn tương ứng. Sau khi driver nhận credential, nó vẫn tồn tại trong bộ nhớ ứng dụng; quyền truy cập debug, crash dump và log cũng cần được quản lý.

### 2.1. Hợp đồng cấu hình kết nối

Với mỗi datastore, cần quyết định:

| Hạng mục | Câu hỏi |
|---|---|
| Endpoint | Đích nào cho dev/staging/prod? TLS và hostname verification thế nào? |
| Identity | Service account nào được phép đọc/ghi những dữ liệu nào? |
| Secret source | Secret manager, mounted file hay environment injection? |
| Client | Driver/connection pool nào được tạo và ai đóng nó? |
| Timeout/retry | Khi auth lỗi, network lỗi hoặc ghi timeout, ứng xử ra sao? |
| Logging | Logical dependency name và failure code nào được phép log? |
| Rotation | Khi đổi credential, pool có phải tái khởi tạo không? |
| Verification | Test nào chứng minh secret không xuất hiện trong output? |

Không đặt mật khẩu dự phòng như `DB_PASSWORD=changeme` để hệ thống “dễ chạy”. Nếu thiếu secret bắt buộc, ứng dụng nên **fail fast**, chỉ thông báo loại cấu hình bị thiếu; không in môi trường hoặc raw properties.

```mermaid
flowchart LR
    A[application.yml: host và timeout] --> C[Spring Boot configuration]
    B[Secret manager hoặc protected mount] --> D[Runtime injection]
    D --> C
    C --> E[Java driver / connection pool]
    E --> F[(MongoDB / Redis / Cassandra / Neo4j)]
    E -. metadata đã allowlist .-> G[Metrics và log]
```

## 3. Spring Boot: tách cấu hình thường và credential

Mẫu YAML minh họa cho các phiên bản Spring Boot/Spring Data hiện đại; **cần kiểm tra tên property và hỗ trợ cụ thể trong version thực tế**. Các hostname đều là ví dụ. Phần TLS của Cassandra cần bổ sung theo driver và hạ tầng đang dùng.

```yaml
spring:
  data:
    mongodb:
      host: mongodb.internal.example
      port: 27017
      database: catalog
      authentication-database: admin
      username: "${APP_MONGO_USERNAME}"
      password: "${APP_MONGO_PASSWORD}"
    redis:
      host: redis.internal.example
      port: 6380
      username: "${APP_REDIS_USERNAME}"
      password: "${APP_REDIS_PASSWORD}"
      ssl:
        enabled: true
  cassandra:
    contact-points: cassandra.internal.example
    port: 9042
    local-datacenter: dc1
    keyspace-name: access_events
    username: "${APP_CASSANDRA_USERNAME}"
    password: "${APP_CASSANDRA_PASSWORD}"
  neo4j:
    uri: neo4j+s://neo4j.internal.example:7687
    authentication:
      username: "${APP_NEO4J_USERNAME}"
      password: "${APP_NEO4J_PASSWORD}"
```

Trong file thực tế, các placeholder sau khi lưu dùng cú pháp property placeholder chuẩn của Spring: ví dụ `${APP_MONGO_PASSWORD}`. Runtime phải cấp giá trị của từng biến, không ghi password thật trong file YAML. Ví dụ trên mô tả một ứng dụng nhiều datastore; mỗi service chỉ nên cấu hình những kho nó thực sự sử dụng.

Lưu ý từng hệ:

- **MongoDB:** ví dụ chọn thuộc tính host/port và authentication riêng. Nếu sử dụng `mongodb+srv`/Atlas hoặc nhiều host, cần cách cấu hình client thích hợp; không phối hợp bừa `uri` với thuộc tính host/username rồi suy ra tất cả đều có hiệu lực.
- **Redis:** cấu hình user/password tuân theo Redis ACL và endpoint thực tế. Xác nhận cổng TLS và CA có hiệu lực; không chỉ bật property rồi bỏ qua lỗi chứng chỉ.
- **Cassandra:** `local-datacenter` phải khớp topology. Username/password không thay thế cấu hình TLS; SSL context/trust cần được xử lý riêng khi yêu cầu.
- **Neo4j:** scheme `neo4j+s://` biểu thị kết nối mã hóa có xác minh chứng chỉ theo quy ước driver, nên cần chain of trust và hostname đúng.

### 3.1. Biến môi trường không phải kho bí mật tuyệt đối

Biến môi trường giữ secret ngoài source code, nhưng process có quyền vẫn có thể đọc environment; tác vụ debug, crash dump hoặc hệ thống điều phối cấu hình sai có thể làm lộ nó. Tùy threat model, có thể sử dụng secret manager SDK, workload identity hoặc file mount có quyền đọc hạn chế. Không truyền credential làm command-line argument kiểu `--spring.data.redis.password=<PASSWORD>` vì thông tin tiến trình hoặc lịch sử lệnh có thể ghi lại.

File `application-dev.yml`, `application-prod.yml` có thể chứa timeout và endpoint phi bí mật; không đặt password thật trong bất kỳ profile nào. File `.env` được thêm vào `.gitignore` không xóa được những bản sao đã commit hoặc gửi đi. Nếu secret đã lộ, phải **thu hồi hoặc xoay vòng** thay vì chỉ xóa một dòng trong Git.

## 4. Không nhúng secret vào URI nếu có API tách credential

| Kho | Ví dụ chuỗi gây rủi ro | Cách định hướng |
|---|---|---|
| MongoDB | `mongodb://user:<PASSWORD>@host/db` | Tách credential khỏi endpoint qua client settings/properties |
| Redis | `redis://user:<PASSWORD>@host:6379` | Dùng connection factory hoặc config với credential riêng |
| Cassandra | DSN, auth config hoặc CLI option chứa mật khẩu | Tách auth provider và secret khỏi contact points |
| Neo4j | URL/URI có username/password/token | Endpoint không có secret, dùng AuthTokens hoặc Spring authentication |

Các chuỗi có dấu `<PASSWORD>` chỉ là ví dụ mô tả rủi ro, **không khẳng định mọi driver hỗ trợ định dạng URL đó**. Một driver có thể mask password khi gọi `toString()` nhưng lớp khác vẫn có thể ghi nguyên URI. Bản thân percent-encoding chỉ giúp encode ký tự theo cú pháp URL, không phải mã hóa bảo vệ secret.

### 4.1. MongoDB Java Driver: credential tách khỏi connection string

```java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.MongoCredential;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;

String endpoint = "mongodb+srv://cluster.example.org/catalog";
String user = System.getenv("APP_MONGO_USERNAME");
String password = System.getenv("APP_MONGO_PASSWORD");
if (user == null || user.isBlank() ||
    password == null || password.isEmpty()) {
    throw new IllegalStateException("Missing MongoDB credential");
}

MongoClientSettings settings = MongoClientSettings.builder()
    .applyConnectionString(new ConnectionString(endpoint))
    .credential(MongoCredential.createCredential(
        user, "admin", password.toCharArray()))
    .build();

MongoClient client = MongoClients.create(settings);
// Trong ứng dụng thật, quản lý vòng đời và đóng client khi shutdown.
```

Mẫu này dùng trực tiếp MongoDB Java Driver. Nếu đã dùng Spring Data MongoDB, cấu hình để `MongoTemplate`/repository dùng đúng một client được quản lý; tránh tạo thêm pool ngoài ý muốn. Không log `settings`, credential hay exception message thô. Password vẫn tồn tại trong bộ nhớ ứng dụng trong khi xác thực, dù không nằm trong URI.

### 4.2. Neo4j Java Driver: URI chỉ định vị, AuthToken xác thực

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

String uri = "neo4j+s://neo4j.internal.example:7687";
String user = System.getenv("APP_NEO4J_USERNAME");
String password = System.getenv("APP_NEO4J_PASSWORD");
if (user == null || user.isBlank() ||
    password == null || password.isEmpty()) {
    throw new IllegalStateException("Missing Neo4j credential");
}

Driver driver = GraphDatabase.driver(
    uri, AuthTokens.basic(user, password));
// Inject driver; close() khi ứng dụng dừng.
```

Với Spring Data Neo4j, có thể dùng bean do Spring Boot cấu hình từ URI và thuộc tính authentication, miễn là credential được cấp ở runtime và không bị in ra. Kể cả khi auth token không nằm trong URI, cũng không được log chính token hoặc object chứa nó.

### 4.3. Khi một SDK bắt buộc dùng URI chứa credential

Nếu nhà cung cấp chỉ cấp DSN/URI có token hoặc mật khẩu:

1. Coi **toàn bộ chuỗi URI là secret**, nạp nguyên chuỗi qua cơ chế secret management.
2. Không ghi chuỗi đó vào source, lệnh terminal, log, trace, health endpoint hoặc exception.
3. Thay bằng logical alias (ví dụ `catalog-mongo-primary`) khi cần ghi thông tin chẩn đoán.
4. Dùng cách encode đúng tài liệu driver nếu cần xử lý ký tự đặc biệt; encoding không thay thế bảo mật.
5. Kiểm thử cả đường nạp config và xử lý lỗi, không trông chờ regex tự che mọi dạng secret.

## 5. Logging và tracing: chỉ phát dữ liệu được cho phép

Các cách log sau có thể khiến một lần kết nối lỗi tạo ra rò rỉ:

```java
// SAI: message của driver có thể mang URI, hostname hoặc credential.
log.error("Mongo connection failed: " + exception.getMessage());

// SAI: một object configuration có thể chứa password/token.
log.debug("Connection config: {}", connectionProperties);

// Cẩn trọng: stack trace có thể chứa thông tin nhạy cảm tùy driver.
log.error("Connection failed", exception);
```

Thay vì in các giá trị không kiểm soát, xác định **danh sách trường được phép ghi**:

```java
String dependency = "mongo-catalog";
String failureClass = classifyFailure(exception);
log.warn(
    "datastore_connect_failed dependency={} class={} attempt={}",
    dependency, failureClass, attempt);
```

Trong ví dụ này, `classifyFailure` là hàm ứng dụng tự định nghĩa, chỉ trả một trong các mã cố định như `AUTH_REJECTED`, `TLS_HANDSHAKE_FAILED`, `NETWORK_UNAVAILABLE` và `TIMEOUT`. **Không bao giờ** để hàm trả nguyên `getMessage()` hay `toString()` của exception. Ví dụ minh họa ý tưởng thiết kế; chưa phải method Java độc lập có thể biên dịch vì các biến `exception`, `attempt` và hàm phân loại do ứng dụng cung cấp.

| Kênh | Nên xuất | Không nên xuất |
|---|---|---|
| Application log | Logical datastore, nhóm lỗi, request/trace ID không nhạy cảm | Password, URI có auth, raw properties, token |
| Health/Actuator | `UP`/`DOWN` hoặc mã lỗi đã bảo vệ quyền truy cập | Cấu hình kết nối đầy đủ, username/password |
| APM/tracing | Latency, tên thao tác đã allowlist, kết quả tổng hợp | Bind parameters chứa dữ liệu cá nhân, credentials, payload |
| Driver debug | Thông tin giới hạn theo chính sách môi trường | Dump toàn bộ cấu hình, auth token, raw command chứa dữ liệu |
| Log collector | Log đã lọc, RBAC, retention phù hợp | Secret chưa được lọc rồi kỳ vọng collector sẽ tự xử lý |

### 5.1. Các điểm dễ lộ ở từng driver

- **MongoDB:** connection string, `MongoClientSettings`, command monitoring, MongoDB filter chứa dữ liệu nhạy cảm, driver exception.
- **Redis:** ACL credential, Redis URI, command logging/monitoring, toàn bộ payload khi gọi `SET` hay `HSET`, thông tin Redis connection factory.
- **Cassandra:** CQL statement với bound values, query tracing, auth provider/config và lỗi từ driver.
- **Neo4j:** AuthToken, Bolt/Neo4j URI, Cypher parameter values, driver tracing và debug output.

Tham số hóa câu truy vấn giúp tránh nối dữ liệu người dùng vào câu lệnh, nhưng **không tự che nội dung tham số trong log**. Một lệnh chứa `WHERE email = ?` có thể vẫn bị lộ email nếu tracing in toàn bộ bind values.

### 5.2. Vì sao không chỉ dựa vào regex redaction?

Một regex che `password=...` sẽ có thể bỏ sót secret nằm trong JSON, URI user-info, header, dạng percent-encoded, object tùy biến hoặc trường mang tên khác. **Không tạo bản ghi chứa secret ngay từ đầu** đáng tin cậy hơn việc ghi rồi sửa sau. Có thể bổ sung redaction tại log collector, secret scanning trong CI và cảnh báo khi phát hiện credential, nhưng chúng là các lớp phòng vệ tiếp theo.

Nếu bắt buộc phải có stack trace để chẩn đoán, cần kiểm tra thông điệp từ đúng driver và phiên bản đang dùng, dùng kênh log giới hạn người đọc, giới hạn thời gian lưu và tránh log giá trị cấu hình nhạy cảm ở bất kỳ lớp wrapper nào.

## 6. Secrets trong CI/CD và Kubernetes

Ứng dụng thường được build và triển khai qua pipeline. Không đưa credential vào Dockerfile, build arguments hoặc artifact; không bật tính năng in toàn bộ environment trong bước CI. Chỉ cấp secret cho job và môi trường thực sự cần. Khi có thể, dùng workload identity hoặc kết nối được xác thực với secret manager để giảm việc phát tán mật khẩu tĩnh.

Ví dụ Kubernetes Deployment chỉ **tham chiếu** Secret đã được nền tảng cấp:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-service
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-service
  template:
    metadata:
      labels:
        app: catalog-service
    spec:
      containers:
        - name: app
          image: registry.example.org/catalog-service:1.0.0
          env:
            - name: APP_MONGO_USERNAME
              valueFrom:
                secretKeyRef:
                  name: catalog-mongo-auth
                  key: username
            - name: APP_MONGO_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: catalog-mongo-auth
                  key: password
```

Manifest chứa reference, **không chứa giá trị bí mật**. Secret vẫn phải được tạo qua quy trình bảo mật với quyền đọc hạn chế; không commit manifest `Secret` có giá trị thực vào Git. Kubernetes Secret thường mã hóa dữ liệu ở định dạng base64 khi biểu diễn YAML; **base64 không phải encryption**. Cần kiểm soát RBAC, mã hóa dữ liệu at rest (ví dụ etcd encryption), quyền của service account, chính sách pod/volume và quyền đọc logs.

Với secret inject qua **environment**, việc thay đổi Kubernetes Secret không tự làm biến môi trường trong tiến trình đang chạy đổi ngay. Thường phải rollout/restart hoặc dùng cơ chế reload riêng, tùy cách triển khai. Với **mounted file**, cần kiểm tra việc cập nhật file và thời điểm driver/client đọc lại; một pool đang mở có thể tiếp tục dùng credential cũ ngay cả khi file đã đổi.

### 6.1. File mount và secret manager

Một file mount bảo vệ hoặc secret manager SDK có thể giảm nguy cơ secret xuất hiện trong command-line/environment, nhưng không loại bỏ yêu cầu bảo vệ filesystem, quyền pod, memory dump hoặc logging sau khi secret được đọc.

Không gọi `Files.readString(...)` rồi log toàn bộ nội dung nhằm “xác nhận có thể đọc secret”. Kiểm tra sự tồn tại, quyền truy cập, độ dài hợp lệ và lỗi phân loại; không tự ý `trim()` một mật khẩu vì khoảng trắng có thể là một phần của giá trị thực. Nếu sử dụng dynamic credentials, cần quan sát TTL của credential và cơ chế refresh client trước khi token hết hạn.

## 7. TLS, xác minh máy chủ và quyền tối thiểu

Giữ password ngoài source nhưng truyền nó qua kết nối không được bảo vệ vẫn chưa đủ. Với các kho có xác thực bằng username/password hoặc token, sử dụng TLS và **xác minh certificate/hostname** khi mô hình triển khai yêu cầu.

| Datastore | Điểm cấu hình cần kiểm tra |
|---|---|
| MongoDB | Bật TLS phù hợp topology; trust CA và xác minh tên server; không tắt xác minh chỉ để kết nối |
| Redis | Dùng port/endpoint TLS, xác minh CA/certificate; cấu hình ACL đúng tài khoản |
| Cassandra | Bật SSL/TLS cho native driver/CQL nếu cần; cấu hình SSL context/truststore và hostname verification theo driver |
| Neo4j | Chọn scheme TLS phù hợp như `neo4j+s://` và xác minh chain of trust/hostname |

TLS bảo vệ dữ liệu khi truyền và hỗ trợ xác minh nơi kết nối. Nó **không thay thế** phân quyền, mã hóa at rest hoặc quản lý secret. Nếu server dùng private CA, hãy phân phối trust anchor an toàn; không dùng flag tắt certificate verification trong production để che giấu việc cài trust sai.

### 7.1. Phân quyền tối thiểu theo kho

| Datastore | Ví dụ chính sách tài khoản |
|---|---|
| MongoDB | Service account có quyền trên database/collection cần thiết; tách read-only và read-write khi phù hợp |
| Redis | ACL hạn chế lệnh và key pattern, tránh dùng tài khoản quản trị cho mọi service |
| Cassandra | Role chỉ có quyền cần thiết trên keyspace/table, tránh quyền thay schema hoặc quản trị không cần thiết |
| Neo4j | Quyền theo database, role và thao tác graph cần dùng; không dùng admin làm tài khoản ứng dụng |

Tách credential theo **môi trường**, **dịch vụ** và **mức quyền**. Nếu cùng một password được sử dụng cho mọi hệ thống, một vụ rò rỉ nhỏ có thể dẫn đến truy cập trái phép trên nhiều kho. Tách tài khoản giúp giới hạn phạm vi ảnh hưởng và thu hồi đúng đối tượng.

## 8. Xoay vòng và thu hồi bí mật khi ứng dụng đang chạy

Credential có thể cần thay đổi khi đến hạn, khi người vận hành rời nhóm, khi điều chỉnh quyền hoặc khi có dấu hiệu bị lộ.

```mermaid
flowchart LR
    A[Tạo credential mới] --> B[Cấp quyền tối thiểu]
    B --> C[Cấp qua secret manager]
    C --> D[Rollout hoặc reload client/pool]
    D --> E[Xác minh kết nối và tải]
    E --> F[Thu hồi credential cũ]
    F --> G[Kiểm tra audit và instance còn dùng]
```

Một quy trình thực tế nên trả lời:

1. Datastore có cho **hai credential cùng tồn tại** trong giai đoạn chuyển đổi không? Nếu không, cần một kế hoạch chuyển đổi phù hợp với thời gian gián đoạn chấp nhận được.
2. Pool đang mở có tiếp tục dùng phiên xác thực cũ không? Phải restart toàn service, tạo lại client bean hay driver hỗ trợ refresh?
3. Secret mới được đưa tới từng instance như thế nào và có cách xác nhận instance đã nhận secret không?
4. Có metric về lỗi `AUTH_REJECTED`, timeout, tỷ lệ thành công và số instance chuyển đổi không?
5. Sau khi thu hồi credential cũ, có kiểm tra process dùng credential cũ, audit log và job chạy nền không?
6. Nếu cần rollback code, version cũ có đọc được cách cấp phát credential mới hay không?

**Rollback ứng dụng không đồng nghĩa rollback mật khẩu.** Nếu credential cũ đã bị thu hồi, rollback chỉ mã nguồn có thể khiến toàn bộ kết nối thất bại. Kế hoạch triển khai phải xem version ứng dụng và version credential là hai vòng đời khác nhau.

Khi phát hiện secret đã bị ghi ra log hoặc đưa lên Git, hành động cần thiết gồm hạn chế tiếp tục phát tán, thu hồi/xoay vòng credential, rà soát audit và xử lý bản sao đã lộ theo quy trình sự cố. Chỉ xóa secret trong một commit mới không khiến credential cũ trở nên an toàn.

## 9. Xử lý lỗi kết nối mà không tiết lộ thông tin

| Tình huống | Hướng xử lý |
|---|---|
| Thiếu secret bắt buộc | Fail fast; ghi mã cấu hình thiếu, không dump environment |
| Sai credential | Phân loại `AUTH_REJECTED`; cảnh báo và kiểm tra phân phối secret, không retry vô hạn |
| DNS/network tạm gián đoạn | Timeout, backoff và jitter có giới hạn, không spam log |
| TLS certificate/hostname sai | Báo lỗi xác minh TLS; sửa trust/certificate, không tắt verification |
| Secret đã xoay vòng | Reload/restart driver và pool theo thiết kế; quan sát readiness |
| Timeout sau khi ghi dữ liệu | Không mặc định retry lệnh không idempotent khi chưa biết kết quả |
| Health check không thể kết nối | Trả trạng thái rút gọn; không đưa thông tin cấu hình hoặc secret vào HTTP response |

Ví dụ DTO thông báo tình trạng phụ thuộc **không chứa exception**:

```java
public record DependencyStatus(
    String dependency,
    String status,
    String failureClass
) {}

var state = new DependencyStatus(
    "redis-product-cache",
    "DEGRADED",
    "AUTH_REJECTED");
```

Nếu đối tượng này được trả qua API, chỉ cung cấp những trường mà client có quyền xem. Endpoint public có thể chỉ cần `UP/DOWN`; chi tiết `failureClass` nên dành cho giám sát nội bộ. Cũng không nên để API trả nguyên driver exception hoặc stack trace.

Một timeout sau thao tác ghi có thể xảy ra **sau khi server đã thực thi lệnh**. Với Redis `INCR`, Cassandra conditional write, MongoDB update hoặc Neo4j tạo quan hệ, việc retry thiếu kiểm soát có thể tạo tác dụng ngoài dự kiến. Thiết kế idempotency key, điều kiện ghi hoặc kiểm tra trạng thái theo nghiệp vụ.

## 10. Kiểm thử rò rỉ và độ tin cậy của cấu hình

Đánh giá kết nối phải kiểm tra cả **kết quả kết nối**, **quyền truy cập** và **dấu vết thông tin nhạy cảm**. Sử dụng secret canary giả trong test; tuyệt đối không lấy credential production để thử việc redaction.

| Phép kiểm tra | Tiêu chí đạt |
|---|---|
| Scan source, Git, CI output và build artifact | Không có credential thực hoặc private key được commit |
| Khởi động thiếu credential | Fail fast, thông báo phân loại nhưng không in raw settings |
| Khởi động credential sai | Không in secret canary trong log/trace/exception/Actuator |
| Kiểm tra URI/DSN | Không chứa credential trừ trường hợp API bắt buộc; DSN đó được quản lý như secret |
| Kiểm tra TLS | Certificate/hostname sai phải bị từ chối; CA hợp lệ kết nối được |
| Kiểm tra quyền tối thiểu | Account chỉ có quyền trên dữ liệu và lệnh cần dùng |
| Xoay vòng credential | Đổi secret, cập nhật client/pool và thu hồi credential cũ thành công |
| Kiểm thử timeout/network | Retry có giới hạn, không flood log và không lặp lệnh ghi thiếu an toàn |
| Kiểm tra APM/health | Không có username/password, token, raw URI hoặc payload bí mật |

Thiết kế một bài test dùng canary:

```text
Given:
  Một chuỗi mật khẩu giả độc nhất được cấp qua runtime.
When:
  Driver cố kết nối với credential sai và phát sinh exception.
Then:
  Thu log và trace trong phạm vi test.
  Kiểm tra chuỗi canary không xuất hiện ở bất kỳ output nào.
  Kiểm tra mã lỗi được phân loại thành AUTH_REJECTED.
```

Nếu có thể, chạy integration test với các bản driver/server tương ứng và cơ chế TLS thật trong môi trường test. Mock một repository Spring Data **không chứng minh** driver có che URI trong exception, Actuator có bảo vệ output hay secret đã được reload đúng.

### 10.1. Kiểm tra thay đổi cấu hình trong pull request

Người review nên tự trả lời:

- Secret được cấp ở runtime hay bị đặt vào mã nguồn, profile, script, Dockerfile?
- URI, stack trace, log startup, metrics, trace, endpoint health có thể chứa secret không?
- Cấu hình TLS/CA/hostname vẫn xác minh máy chủ chứ?
- Quyền của account có được giới hạn theo dịch vụ và kho không?
- Nếu credential thay đổi, pool/driver xử lý và kiểm chứng theo quy trình nào?
- Timeout và retry có thể dẫn đến flood log hoặc ghi trùng không?
- Test đã chứng minh secret canary không xuất hiện trong output chưa?

## 11. Tình huống thực hành

Một dịch vụ Java dùng MongoDB cho danh mục sản phẩm, Redis làm cache, Cassandra ghi sự kiện và Neo4j lưu quan hệ gợi ý. Đoạn mã cũ được viết:

```java
// Các <PASSWORD> chỉ là ký hiệu, không phải mật khẩu thực.
String mongoUri = "mongodb://service:<PASSWORD>@mongo:27017/catalog";
String redisUri = "redis://:<PASSWORD>@redis:6379";

log.info("Mongo URI = {}", mongoUri);
log.debug("Redis connection = {}", redisUri);
// application-prod.yml còn lưu URI thật của cả hai kho.
```

Hãy thiết kế cải tiến:

1. Xác định những đường rò rỉ hiện tại, kể cả Git history và log aggregator.
2. Vẽ sơ đồ secret manager → runtime injection → Java driver cho cả bốn kho; liệt kê dữ liệu nào được giữ trong Git.
3. Viết ví dụ cấu hình tách endpoint khỏi credential và giải thích phương án nếu nhà cung cấp yêu cầu DSN nguyên khối.
4. Đề xuất mã lỗi allowlist cho auth, TLS và network; chỉ ra các trường nên có trong log.
5. Lập quy trình đổi mật khẩu MongoDB khi có hai instance ứng dụng hoạt động cùng lúc, rồi thu hồi credential cũ.
6. Thiết kế các phép thử thiếu secret, mật khẩu sai, TLS không hợp lệ và canary xuất hiện trong driver exception.
7. Nêu lý do phải tách account theo service dù cả bốn kết nối đều dùng TLS.

### Câu hỏi tự kiểm tra

1. Vì sao password được lưu trong Kubernetes Secret dưới dạng base64 vẫn chưa được coi là mã hóa bảo mật?
2. Vì sao biến môi trường giúp tránh commit secret nhưng không loại bỏ rủi ro lộ qua runtime?
3. Vì sao log nguyên `exception.getMessage()` hoặc `MongoClientSettings` có thể nguy hiểm?
4. Nếu SDK chỉ nhận một URI chứa token, cần coi toàn bộ URI là loại thông tin nào?
5. Tại sao truy vấn tham số hóa không bảo vệ nội dung tham số khi APM log bind values?
6. Vì sao nên dùng một danh sách mã lỗi cố định khi log, thay vì cố che secret bằng regex?
7. Nếu cập nhật Secret của Kubernetes khi pod còn chạy, client Java có chắc dùng credential mới ngay không?
8. Vì sao rollback code có thể thất bại sau khi credential cũ đã bị thu hồi?

**Ghi nhớ:** Bí mật xác thực NoSQL phải được cấp và quản lý ngoài source code; không đưa vào URI/log khi có khả năng tách credential, và khi bắt buộc phải dùng URI chứa secret thì bảo vệ cả chuỗi như một bí mật. TLS, quyền tối thiểu, kiểm soát log/tracing, xoay vòng credential, xử lý lỗi có kiểm soát và integration test với dữ liệu canary là các thành phần thiết yếu của cấu hình MongoDB, Redis, Cassandra và Neo4j an toàn.
