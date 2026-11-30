# Phân loại lỗi xác thực, cấu hình, kết nối, timeout và dữ liệu không hợp lệ

Ứng dụng Java gọi một lệnh đọc MongoDB và nhận exception. Nếu thông báo là “không kết nối được”, nhóm phát triển có thể vội thêm retry; nhưng nguyên nhân thật có thể là mật khẩu sai, chứng chỉ TLS không được tin cậy, hostname không định tuyến tới replica, pool kết nối đã cạn hoặc dữ liệu BSON không giải mã được. Mỗi trường hợp có **chủ sở hữu xử lý, biện pháp khắc phục và mức an toàn khi thử lại khác nhau**.

Bài học thuộc chương **Xử lý lỗi** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, nơi ứng dụng Java truy cập các mô hình NoSQL document (MongoDB), key–value (Redis), wide-column (Cassandra) và graph (Neo4j). Mục tiêu là xây dựng cách **phân loại nguyên nhân**, không chỉ bắt ngoại lệ, để hệ thống có thể khôi phục hợp lý, giữ tính đúng đắn khi ghi và cung cấp tín hiệu vận hành hữu ích.

Sau bài học, người học có thể:

- Phân biệt lỗi **xác thực**, **phân quyền**, **cấu hình**, **kết nối**, **timeout** và **dữ liệu không hợp lệ**, kể cả khi nhiều nhóm dùng chung một exception bề ngoài.
- Xác định một lỗi xảy ra ở bước nạp cấu hình, khởi tạo driver, thiết lập đường truyền, xác thực, thực thi truy vấn hay giải mã kết quả.
- Thiết kế lớp lỗi trung gian trong Java mà không làm rò exception/secret của driver sang domain và API.
- Phân biệt **lệnh ghi bị từ chối**, **điều kiện nghiệp vụ không đạt** và **kết quả ghi không xác định**; đặt retry theo deadline và idempotency.
- Xây dựng log/metric, checklist chẩn đoán và integration test cho cả bốn hệ NoSQL.

## 1. Taxonomy lỗi: nhóm theo nguyên nhân và hành động

| Nhóm | Dấu hiệu thường gặp | Bản chất | Nên xử lý |
| --- | --- | --- | --- |
| **Authentication** (xác thực kết nối) | Credential sai/hết hạn, cơ chế auth không tương thích | Driver không chứng minh được danh tính với database | Kiểm tra secret, auth mechanism, credential rotation; **không retry vô hạn** |
| **Authorization** (phân quyền database) | Tài khoản đăng nhập được nhưng bị từ chối đọc/ghi/DDL | Danh tính hợp lệ nhưng thiếu quyền cho tài nguyên/thao tác | Kiểm tra role, database/keyspace/collection và quyền tối thiểu |
| **Configuration** (cấu hình) | Thiếu URI, sai port, sai local DC, database chưa chọn, thông số không hợp lệ | Ứng dụng/hạ tầng được cấu hình không đúng hợp đồng | Fail fast, validate trước khi nhận tải, sửa deployment/config |
| **Connectivity** (kết nối/định tuyến) | DNS không phân giải, connection refused/reset, không đến được node | Chưa thiết lập hoặc đã mất kênh giao tiếp phù hợp | Kiểm tra DNS, network policy, TLS, routing, node health, pool |
| **Timeout** (quá hạn chờ) | Hết hạn chọn server, lấy connection, thực thi hoặc chờ response | Một bước không hoàn thành trong deadline quan sát được | Xác định **pha timeout**, tải và khả năng lệnh đã được áp dụng |
| **Invalid input/data** (dữ liệu không hợp lệ) | Sai kiểu, thiếu field bắt buộc, enum lạ, vi phạm schema, codec không đọc được | Dữ liệu yêu cầu hoặc dữ liệu đã lưu không đáp ứng hợp đồng | Validation, migration/repair, kiểm tra serialization, không retry như lỗi mạng |
| **Business precondition/conflict** | `matchedCount=0`, LWT `[applied]=false`, version mismatch | Database thực thi điều kiện nhưng **không áp dụng cập nhật** | Trả kết quả nghiệp vụ, đọc lại khi cần, không báo outage |
| **Unknown write outcome** | Timeout/reset sau khi gửi request ghi, commit response bị mất | Client chưa biết lệnh đã commit chưa | Tra cứu operation ID/trạng thái nguồn, retry idempotent, đối soát |

**Chú ý:** một triệu chứng có thể nằm ở nhiều nhóm. Ví dụ TLS handshake thất bại là vấn đề **kết nối bảo mật hoặc cấu hình chứng chỉ**, không nhất thiết là sai password. “No host available” trong Cassandra có thể là lỗi discovery, TLS, auth hoặc node không phục vụ. Phân loại cần dựa trên **chuỗi nguyên nhân và ngữ cảnh thao tác**, không chỉ một câu trong message.

### Năm câu hỏi phải trả lời khi xảy ra lỗi

1. **Thao tác nào?** Đọc một key, ghi có điều kiện, quét partition, mở transaction hay giải mã DTO?
2. **Lỗi ở pha nào?** Startup/config, DNS/connect, authentication, pool wait, server execution hay response decoding?
3. **Request đã đến server chưa?** Nếu không biết mà đang ghi, outcome có thể mơ hồ.
4. **Có thể retry an toàn không?** Đọc thuần túy thường dễ retry hơn `INCR`, thanh toán hoặc side effect ngoài database.
5. **Ai có thể khắc phục?** Người dùng sửa input, nhóm phát triển sửa mapping, vận hành sửa secret/network hay hệ thống tự phục hồi nhờ failover?

Nhờ phân loại đúng, telemetry có thể phân biệt “người dùng gửi dữ liệu sai” với “database đang không sẵn sàng”, tránh tăng retry làm tệ hơn một cluster quá tải.

## 2. Xác định lỗi theo từng pha truy cập dữ liệu

Một truy vấn Java thường đi qua nhiều ranh giới:

```mermaid
flowchart TD
    A[Nhận request] --> B[Validate input và quyền ứng dụng]
    B --> C[Nạp cấu hình database]
    C --> D[Khởi tạo client và chọn endpoint]
    D --> E[DNS / TCP / TLS / xác thực]
    E --> F[Chờ pool / session / route]
    F --> G[Gửi command hoặc query]
    G --> H[Server xử lý / replicate / commit]
    H --> I[Nhận response]
    I --> J[Decode và map dữ liệu]
    J --> K[Trả kết quả nghiệp vụ]
```

| Pha | Một lỗi có thể xảy ra | Cách phân biệt |
| --- | --- | --- |
| Validate application | ID sai định dạng, giá trị âm, chưa đủ quyền dùng API | Trả lỗi yêu cầu; **chưa cần gọi database** |
| Nạp config | Thiếu biến môi trường, local datacenter rỗng, URI parse thất bại | Lỗi cấu hình khởi động hoặc triển khai |
| Resolve/connect | DNS fail, TCP refused, firewall chặn, TLS CA sai | Connection/TLS error; server có thể chưa thấy query |
| Authenticate/authorize | Credential không hợp lệ, tài khoản không có quyền | AuthN/AuthZ, có thể phụ thuộc database đích |
| Acquire/route | Pool cạn, không chọn được node phù hợp | Resource saturation, topology/routing, timeout riêng |
| Execute/commit | Query không hợp lệ, conflict, node overloaded, leader đổi | Kiểm tra response/error code của engine |
| Receive | Kết nối reset hoặc timeout sau khi gửi lệnh | **Không được suy luận chắc chắn chưa commit** |
| Decode/map | BSON/CQL/Cypher/JSON có kiểu không phù hợp hoặc schema cũ | Invalid stored data, codec/converter issue |

Ví dụ `ReadTimeout` ở tầng driver Cassandra không cùng ý nghĩa với `java.net.SocketTimeoutException` ở một tầng khác; error category cần gắn **tên operation, deadline, tầng phát sinh và thông tin topology**, thay vì ghi duy nhất “timeout”.

Phân biệt thêm **lỗi ở client trước khi gửi lệnh** và **lỗi khi yêu cầu đang bay**. Đây là ranh giới quan trọng nhất để quyết định retry một lệnh có tác dụng phụ.

## 3. Authentication và authorization: đừng trả 401 sai chỗ

**Authentication (AuthN)** là database xác định tài khoản/client nào đang kết nối. **Authorization (AuthZ)** là tài khoản đó có được thực hiện thao tác cụ thể hay không.

Các nguyên nhân thường gặp:

- Password/token sai, secret cũ sau xoay vòng, user bị vô hiệu hóa.
- Sai auth database hoặc auth mechanism, định danh client certificate không đúng.
- Workload identity không được cấp vai trò cần thiết hoặc token đã hết hạn.
- Đăng nhập thành công nhưng không có quyền trên collection, keyspace, graph database, key prefix hoặc command dự kiến.
- Môi trường staging/prod có chính sách auth khác dev, gây lỗi chỉ khi triển khai.

### Không nhầm với authentication của người dùng API

Ứng dụng Java có thể xác thực người dùng HTTP thành công nhưng **database credential của ứng dụng** bị từ chối. Đây là lỗi **hạ tầng**, thường tương ứng phản hồi 5xx thích hợp, **không phải** tự trả `401 Unauthorized` cho người dùng và yêu cầu họ đăng nhập lại.

| Tình huống | Người có thể xử lý | Phản hồi API thường hợp lý |
| --- | --- | --- |
| Người gọi API không đăng nhập | Client/người dùng | `401` theo chuẩn API |
| Người gọi không có quyền với đối tượng | Client/người dùng | `403` hoặc `404` theo chính sách che giấu |
| MongoDB user của service sai mật khẩu | DevOps/secret manager | Lỗi dịch vụ 5xx, cảnh báo vận hành |
| Cassandra account thiếu quyền SELECT | Vận hành/DBA/IAM | Lỗi dịch vụ 5xx, sửa quyền tối thiểu |
| Neo4j role không cho cập nhật node | Vận hành/quyền dữ liệu | Lỗi dịch vụ 5xx; không tự nâng quyền bằng user admin |

Khi sửa sự cố, không in credential, URI chứa password, access token, private key hoặc chi tiết nhạy cảm trong log, trace, HTTP body hay ticket. Nếu cần xác minh, log **nguồn cấu hình và danh tính không nhạy cảm** (tên secret reference, profile, database đích đã làm sạch), không log secret value.

### Khi nào retry được?

Đa số lỗi sai credential, auth mechanism hoặc thiếu quyền sẽ không tự hết qua retry nhanh. Đặt chúng vào nhóm **non-retryable cho đến khi cấu hình hoặc credential thay đổi**. Khi có cơ chế xoay vòng secret, driver có thể cần tạo lại connection hoặc pool; cần kế hoạch refresh an toàn và kiểm tra credential mới trên staging.

Một số lỗi nhìn như auth nhưng gốc là **TLS hoặc kết nối**: certificate hết hạn, hostname mismatch, chain CA không được tin. Dù xác thực chứng chỉ cũng là một dạng xác thực danh tính, thao tác sửa khác với “đổi mật khẩu database”.

## 4. Configuration error: kiểm tra trước khi chạm vào mạng

Cấu hình nên được kiểm tra **fail fast** lúc startup, trước khi mở readiness và nhận lưu lượng. Đừng để request đầu tiên sau triển khai mới phát hiện thiếu biến môi trường.

| Giá trị | Rủi ro nếu cấu hình sai | Kiểm tra tối thiểu |
| --- | --- | --- |
| MongoDB URI/database/authSource | Kết nối sai database, sai auth database, replica routing lỗi | URI hợp lệ, database bắt buộc, TLS policy |
| Redis URI/cluster mode/key prefix | Gọi client standalone vào Redis Cluster, ghi đè key môi trường khác | Scheme `redis://`/`rediss://`, topology, namespace |
| Cassandra contact points/local DC/keyspace | Không tìm node hoặc chọn nhầm datacenter, query sai keyspace | Host, DC bắt buộc, keyspace, TLS/auth |
| Neo4j URI/database/routing | Kết nối direct/routing sai, query sai database | URI scheme, database và TLS tương ứng |
| Timeout/deadline | Quá ngắn dẫn đến timeout giả; quá dài treo request | Số dương, mối quan hệ với SLO và retry |
| Pool/queue size | Cạn pool, tạo bão kết nối hoặc queue không giới hạn | Range hợp lý và giới hạn tài nguyên |
| Credentials | Secret tham chiếu sai, không được mount | Đường cấp secret, quyền đọc của workload, không log giá trị |

### Ví dụ Java validation có kiểu

```java
import java.time.Duration;
import java.util.Map;

public record DatabaseSettings(
        String uri,
        String database,
        Duration requestTimeout,
        int maxConnections
) {
    public DatabaseSettings {
        if (uri == null || uri.isBlank()) {
            throw new IllegalArgumentException("APP_DATA_URI is required");
        }
        if (database == null || database.isBlank()) {
            throw new IllegalArgumentException("APP_DATA_DATABASE is required");
        }
        if (requestTimeout == null ||
                requestTimeout.isZero() || requestTimeout.isNegative()) {
            throw new IllegalArgumentException(
                "APP_DATA_REQUEST_TIMEOUT_MS must be positive");
        }
        if (maxConnections < 1 || maxConnections > 1000) {
            throw new IllegalArgumentException(
                "APP_DATA_MAX_CONNECTIONS outside allowed range");
        }
    }

    public static DatabaseSettings fromEnv(Map<String, String> env) {
        try {
            String uri = env.get("APP_DATA_URI");
            String database = env.get("APP_DATA_DATABASE");
            long millis = Long.parseLong(
                env.getOrDefault("APP_DATA_REQUEST_TIMEOUT_MS", "3000"));
            int pool = Integer.parseInt(
                env.getOrDefault("APP_DATA_MAX_CONNECTIONS", "30"));
            return new DatabaseSettings(
                uri, database, Duration.ofMillis(millis), pool);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                "Invalid numeric database configuration", ex);
        }
    }
}
```

Đây là ví dụ một hợp đồng cấu hình chung, **không phải** danh sách thuộc tính mà bốn driver đều hiểu trực tiếp. Trong adapter thực, hãy ánh xạ đúng sang timeout/pool của driver cụ thể và kiểm tra các tùy chọn như local DC của Cassandra hoặc URI routing của Neo4j. Giới hạn `1000` trong ví dụ là guardrail của ứng dụng minh họa, không phải khuyến nghị pool 1000 kết nối.

**Tách ba kiểu lỗi:** cấu hình thiếu/sai định dạng là lỗi startup; cấu hình đúng cú pháp nhưng route không đến server là lỗi connectivity; cấu hình đến đúng server nhưng account thiếu quyền là lỗi AuthZ. Cách phân biệt này giúp biết phải sửa nơi nào.

## 5. Connectivity: DNS, TCP, TLS, topology và connection pool

Kết nối thành công đòi hỏi **đúng endpoint và đúng đường đi**, không chỉ đúng hostname/port trên giấy.

### Checklist chẩn đoán theo thứ tự

1. **Ngữ cảnh chạy:** ứng dụng chạy từ IDE, container, CI hay pod? `localhost` của container là chính container đó, không phải service database bên cạnh.
2. **DNS và dịch vụ:** tên máy chủ có phân giải tới IP phù hợp không? Service discovery có trả các node/seed đúng?
3. **Network policy:** cổng có reachable, có firewall, private network, proxy hoặc allowlist chặn không?
4. **TLS:** client tin CA nào, hostname có khớp certificate, giao thức được hai phía hỗ trợ không?
5. **Authentication/authorization:** đã bắt tay đúng server nhưng credential hoặc role có được chấp nhận không?
6. **Topology:** replica set, shard, cluster, local DC, routing table, địa chỉ node quảng bá có thể truy cập từ client không?
7. **Pool và tài nguyên:** client chờ cấp connection quá lâu, server đạt giới hạn kết nối, thread/event loop bị block hoặc query đang giữ connection dài?

Một lệnh `ping` thành công từ host **không chứng minh** ứng dụng đang dùng đúng secret, URI, TLS hoặc đọc/ghi được database đích. Kiểm tra từ **cùng network context và cùng đường driver** với application.

### Các lỗi dễ nhầm

| Triệu chứng | Có thể do | Điều cần kiểm chứng |
| --- | --- | --- |
| `Connection refused` | Service chưa chạy, port sai, endpoint trỏ nhầm | Network path và listen address |
| DNS lookup fail | DNS, tên service, namespace cluster, network nội bộ | Resolver trong container/pod |
| TLS handshake fail | CA, certificate hết hạn, hostname mismatch, TLS mode | Truststore, endpoint name, certificate chain |
| Pool acquisition timeout | Connection leak, query chậm, pool quá nhỏ hoặc DB quá tải | Active/idle/waiting, timeouts, query latency |
| MongoDB server selection timeout | Replica set chưa discover, TLS/network sai, không node phù hợp | Driver topology, primary/secondary, seed URI |
| Redis redirect/topology error | Standalone client trên Cluster, chuyển shard, route sai | `MOVED`/`ASK`, cluster-aware client |
| Cassandra all nodes failed | Contact point, local DC, auth, network hoặc bootstrap | Root cause **theo từng node** |
| Neo4j routing failure | URI direct/routing không hợp topology, database sai hoặc không có writer | Driver routing table, leader, DNS |

Đừng phản ứng bằng cách **tăng pool ngay** khi gặp timeout: nếu query chậm khiến connection bị giữ lâu, tăng pool có thể làm server ngập nhiều request hơn và kéo P99 đi lên. Trước tiên đo thời gian chờ pool so với thời gian query và sức khỏe server.

### Readiness và liveness

- **Liveness** nên phản ánh process còn có thể hoạt động; không nhất thiết restart app hàng loạt chỉ vì database mất kết nối tạm thời.
- **Readiness** phản ánh instance có thể nhận lưu lượng dự kiến; cần tính cả dependency bắt buộc và đường fallback hợp lệ.
- **Startup check** cần timeout, thông báo lý do an toàn và kiểm tra đúng database/role; không chạy migration nặng trong mọi health probe.

Với ứng dụng chỉ dùng Redis như cache có fallback, Redis không sẵn sàng có thể là degradation chứ không nhất thiết readiness DOWN. Với ứng dụng chỉ ghi vào Cassandra mà không có queue bền thay thế, Cassandra unreachable có thể khiến nó không thể phục vụ request.

## 6. Timeout: timeout ở đâu và kết quả ghi có xác định không?

Từ “timeout” mô tả **điều client quan sát được**, không trực tiếp nói nguyên nhân. Cần phân biệt:

| Timeout | Đang chờ gì? | Khả năng server đã thực hiện ghi? |
| --- | --- | --- |
| DNS/connect timeout | Chưa thiết lập connection mới đến endpoint | Nếu thực sự chưa gửi request, chưa thực hiện lần gửi này |
| TLS/authentication timeout | Đang bắt tay hoặc xác thực connection | Lệnh nghiệp vụ chưa gửi trên connection đó; có thể có lệnh khác trước đó |
| Server selection / topology timeout | Chưa chọn được node phù hợp | Thường chưa gửi thao tác hiện tại; cần xác nhận ngữ cảnh driver |
| Pool acquisition timeout | Chưa lấy được connection | Thường chưa gửi thao tác mới; tránh suy diễn nếu tầng trên có retry |
| Request/read/socket timeout | Đã hoặc đang gửi và chờ phản hồi server | **Có thể đã thực hiện hoặc commit** |
| Transaction commit timeout | Không nhận được xác nhận commit đầy đủ | Kết quả có thể chưa xác định; cần tra cứu/reconcile |

Ví dụ một request chuyển trạng thái:

```text
T0  Client Java gửi conditional update version=7 -> 8
T1  Server áp dụng và lưu kết quả
T2  Mạng mất gói phản hồi
T3  Client nhận timeout
T4  Client retry cùng version=7
T5  Server báo điều kiện không khớp vì version hiện là 8
```

Nếu đổi kết quả lần retry `condition not met` thành “thao tác của người dùng đã thất bại”, API sẽ sai: chính yêu cầu ban đầu có thể đã thành công. Đối với `INCR` Redis hoặc counter Cassandra, retry không kiểm soát còn có thể tạo **tác dụng phụ lặp**.

### Retry matrix thực dụng

| Loại thao tác | Nếu lỗi trước khi gửi | Nếu lỗi sau khi có thể đã gửi |
| --- | --- | --- |
| GET/read thuần túy | Có thể retry có giới hạn | Thường retry được nếu chấp nhận consistency/read routing tương ứng |
| Upsert theo business key ổn định | Có thể retry | Chỉ retry khi semantics idempotent, kiểm tra write concern và side effect |
| Conditional update theo version | Có thể retry | Tra cứu operation ID hoặc đọc lại; conflict khi retry chưa chứng minh lần đầu không commit |
| Redis `INCR` / Cassandra counter | Có thể retry nếu chắc chắn chưa gửi | Không retry mù; cần dedup hoặc đối soát |
| Transaction có callback | Theo driver/retry policy | Callback có thể được gọi lại, nên không thực hiện side effect ngoài DB không-idempotent |
| Gọi payment gateway từ use case | Theo hợp đồng provider | Cần idempotency key riêng của payment operation |

### Deadline, backoff và giới hạn số lần thử

Giả sử API có deadline 800 ms, một lời gọi database timeout ở 1.500 ms rồi retry ba lần sẽ vượt ngân sách từ lâu. Thiết kế đúng cần:

- Deadline tổng ở application, phân bổ timeout cho pool, connect, server selection và query.
- Retry có số lần giới hạn, exponential backoff với jitter nếu phù hợp, và **không retry mọi exception**.
- Circuit breaker/backpressure để tránh tạo bão request khi cluster đang quá tải.
- Giữ `operationId` ổn định qua các lần thử.
- Có cách phản hồi **unknown outcome** hoặc trạng thái đang xử lý nếu chưa đối soát xong, thay vì tuyên bố thành công/thất bại không đủ bằng chứng.

Không thể đặt một giá trị timeout chung áp dụng máy móc cho cả MongoDB, Redis, Cassandra và Neo4j: mỗi driver có pha chờ và chính sách retry riêng.

## 7. Dữ liệu không hợp lệ: phải biết nguồn của dữ liệu sai

“Invalid data” không đồng nghĩa tất cả đều là lỗi HTTP 400. Cần phân loại dữ liệu lỗi ở đâu.

| Nguồn lỗi | Ví dụ | Xử lý đúng hướng |
| --- | --- | --- |
| **Input từ client** | ID không đúng định dạng, số lượng âm, JSON sai cú pháp | Validation ở ranh giới API, trả 4xx phù hợp |
| **Điều kiện nghiệp vụ** | Trạng thái `CANCELLED` không thể thanh toán | Domain error/conflict, không phải lỗi codec |
| **Query/schema sai do lập trình** | Sai tên cột CQL, sai Cypher syntax, dùng API codec với kiểu không hỗ trợ | Lỗi triển khai, sửa query/migration; không tự retry |
| **Dữ liệu đã lưu không khớp model** | Field bắt buộc thiếu, enum lạ, kiểu JSON bị đổi | Schema migration/quarantine, metric về dữ liệu hỏng |
| **Serialized payload lỗi** | Redis JSON bị cắt, bytes không đúng charset, double JSON encoding | Kiểm tra serializer/codec, version, dọn cache có kiểm soát |
| **Ràng buộc của database** | Duplicate key, constraint violation | Chỉ chuyển thành business conflict nếu ràng buộc tương ứng với hợp đồng |
| **Dữ liệu không còn phù hợp phiên bản** | Dữ liệu v1 đọc bằng converter chỉ hiểu v2 | Backward reader, migration có version, canary |

### Ví dụ: sai kiểu dữ liệu BSON

Giả sử MongoDB lưu:

```json
{
  "_id": "O-77",
  "status": "PAID",
  "totalMinor": "150000",
  "schemaVersion": 1
}
```

Nhưng model mới kỳ vọng `totalMinor` là số nguyên. Ép kiểu trực tiếp:

```java
Number total = (Number) document.get("totalMinor");
```

sẽ gây `ClassCastException` nếu field đang là `String`. Đây là **lỗi giải mã/mapping dữ liệu đã lưu**, không phải MongoDB mất kết nối.

Một mapper có thể xử lý có chủ đích:

```java
import org.bson.Document;

public final class OrderDataMapper {
    public long readTotalMinor(Document stored) {
        Object raw = stored.get("totalMinor");
        if (raw instanceof Long value) return value;
        if (raw instanceof Integer value) return value.longValue();

        // Chỉ cho phép dữ liệu legacy string khi schemaVersion xác định rõ;
        // không mặc định chuyển mọi String để che corruption.
        Object schemaVersion = stored.get("schemaVersion");
        if (Integer.valueOf(1).equals(schemaVersion)
                && raw instanceof String value) {
            try {
                return Long.parseLong(value);
            } catch (NumberFormatException ex) {
                throw new InvalidStoredDataException(
                    "Invalid legacy totalMinor", ex);
            }
        }
        throw new InvalidStoredDataException(
            "Invalid totalMinor storage type");
    }

    public static final class InvalidStoredDataException
            extends RuntimeException {
        public InvalidStoredDataException(String message) {
            super(message);
        }
        public InvalidStoredDataException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

Ví dụ này giả định `schemaVersion=1` là phiên bản dùng chuỗi tiền, còn bản mới dùng số. Trong hệ thực, cần đảm bảo số tiền không tràn kiểu, đơn vị tiền và precision ổn định; có quy trình migrate dữ liệu cũ, kiểm tra cả null/missing và enum lạ. Nếu converter gặp dữ liệu không hợp lệ, hãy ghi lỗi có **ID đã làm sạch, field, schemaVersion và correlation ID**; không log nguyên document có thể chứa dữ liệu nhạy cảm.

### Phân biệt lỗi dữ liệu nguồn và dữ liệu cache

Nếu Redis chỉ là cache có thể tái tạo, payload JSON hỏng có thể được **invalidate key** rồi đọc lại nguồn chuẩn, kèm metric/cảnh báo. Không nên xử lý mọi lỗi parse bằng cách trả giá trị mặc định `0` hoặc “đơn chưa thanh toán”, vì điều đó thay đổi nghĩa nghiệp vụ.

Nếu dữ liệu nguồn bền (MongoDB document, Cassandra row, Neo4j properties) bị lỗi, tự xóa record để “sửa” có thể phá hỏng bằng chứng và tính toàn vẹn. Cần chiến lược migration, quarantine/dead-letter (nếu qua pipeline), repair có kiểm soát và kiểm tra dữ liệu gốc.

## 8. Nhận diện tín hiệu trong MongoDB, Redis, Cassandra và Neo4j

Tên exception thay đổi theo phiên bản thư viện; cần đối chiếu driver thực tế. Bảng dưới là **gợi ý điểm bắt đầu**, không phải bộ quy tắc phân loại tuyệt đối.

| Hệ | Dấu hiệu/API thường gặp | Cần phân biệt |
| --- | --- | --- |
| **MongoDB Java Driver** | `MongoSecurityException`, `MongoSocketException`, `MongoTimeoutException`, `MongoCommandException`, `MongoWriteException` | AuthN, transport, server selection, command/permission, duplicate key hoặc write concern |
| **Lettuce/Redis** | `RedisConnectionException`, `RedisCommandTimeoutException`, `RedisCommandExecutionException`; lỗi script hoặc lệnh từ server | Không kết nối, command quá hạn, AUTH/ACL, sai type/lệnh, cluster topology |
| **Cassandra Java Driver 4.x** | `AllNodesFailedException`, `DriverTimeoutException`, exception về authentication/query/server; LWT `[applied]` | Mỗi node có nguyên nhân riêng; timeout của driver vs server; điều kiện false không phải exception |
| **Neo4j Java Driver** | `AuthenticationException`, `ServiceUnavailableException`, `SessionExpiredException`, `ClientException`, `TransientException` | Auth, route/leader/session, câu Cypher/constraint, lỗi tạm thời có thể retry |

Không phân loại chỉ bằng `exception.getMessage().contains("timeout")`: message có thể thay đổi, bị wrap, được bản địa hóa hoặc chứa dữ liệu nhạy cảm. Nên kiểm tra **subtype, error code do engine phát hành, nested causes và pha gọi**.

### 8.1. MongoDB: lỗi chọn server khác lỗi write condition

- `MongoTimeoutException` có thể bao gồm việc không chọn được server đúng tiêu chí; đây chưa đủ chứng minh lệnh đã được gửi.
- `MongoSocketException` phản ánh lỗi giao tiếp; nếu xảy ra khi đang ghi, outcome có thể chưa xác định.
- `MongoSecurityException` thường gợi ý authentication/credential. TLS handshake cũng có thể biểu hiện dưới nhóm socket/connect; xem cause.
- `MongoWriteException` hoặc server command error có thể mang code về duplicate key, permission hoặc validation; ánh xạ theo **constraint và operation**.
- `UpdateResult.getMatchedCount() == 0` từ response thành công là **điều kiện không đạt**, không phải ngoại lệ.

Ví dụ khởi tạo một bộ phân loại lỗi MongoDB ở ranh giới adapter:

```java
import com.mongodb.MongoException;
import com.mongodb.MongoSecurityException;
import com.mongodb.MongoSocketException;
import com.mongodb.MongoTimeoutException;

enum AccessPhase { STARTUP, READ, WRITE }

enum FailureKind {
    AUTHENTICATION,
    CONNECTION,
    TIMEOUT,
    UNKNOWN_WRITE_OUTCOME,
    OTHER
}

record FailureInfo(FailureKind kind, boolean retryCandidate) {}

final class MongoFailureClassifier {
    static FailureInfo classify(MongoException error, AccessPhase phase) {
        if (error instanceof MongoSecurityException) {
            return new FailureInfo(FailureKind.AUTHENTICATION, false);
        }
        if (error instanceof MongoSocketException) {
            // Một ghi đang bay có thể đã được server áp dụng.
            return phase == AccessPhase.WRITE
                ? new FailureInfo(FailureKind.UNKNOWN_WRITE_OUTCOME, false)
                : new FailureInfo(FailureKind.CONNECTION, true);
        }
        if (error instanceof MongoTimeoutException) {
            // Không biết từ subtype tổng quát liệu đã gửi command chưa.
            return phase == AccessPhase.WRITE
                ? new FailureInfo(FailureKind.UNKNOWN_WRITE_OUTCOME, false)
                : new FailureInfo(FailureKind.TIMEOUT, true);
        }
        return new FailureInfo(FailureKind.OTHER, false);
    }
}
```

Đây là **mẫu bảo thủ** để tránh retry một write có outcome mơ hồ, không phải classifier hoàn chỉnh cho mọi mã lỗi MongoDB. Với log driver đủ tin cậy cho thấy chưa gửi request, application có thể phân loại lại; với retryable writes được driver hỗ trợ, cần biết semantics của thao tác và quyết định không chồng thêm retry bừa bãi. Lỗi authorization, schema validation, write concern và duplicate key phải được bổ sung theo trường hợp thực tế.

### 8.2. Redis: command failure không nhất thiết là connection failure

- Kết nối Redis thành công nhưng gọi sai kiểu dữ liệu (ví dụ `HGET` trên string key) thường là **lỗi command/data model**, không phải mất mạng.
- `NOAUTH`/`NOPERM` phản ánh authentication/authorization, nhưng tùy client/version chúng có thể được bọc thành command execution error. Cần xem server error code/response an toàn.
- Với Redis Cluster, `MOVED`/`ASK` và thay đổi topology cần client hỗ trợ cluster/routing; không phải sai business key.
- Timeout sau `SET`, `INCR` hoặc Lua script có thể có kết quả mơ hồ; Redis replication/failover còn tác động độ bền.

Không dùng `catch (RedisCommandTimeoutException) { redis.incr(key); }` cho nghiệp vụ tính tiền mà thiếu bảo vệ idempotency. Nếu Redis chỉ là cache, có thể degrade/fallback về nguồn chuẩn, nhưng cần chính sách dữ liệu stale và telemetry.

### 8.3. Cassandra: kiểm tra lỗi từng node và từng mức nhất quán

- `AllNodesFailedException` thường chứa nguyên nhân trên từng node; một số node có thể timeout, một số auth/TLS hoặc unreachable. Không gộp toàn bộ thành “database offline” khi root cause chưa rõ.
- Driver-side timeout khác với server-side read/write timeout hay unavailable; mức consistency và replica placement ảnh hưởng cách phản hồi.
- `InvalidQueryException` hoặc lỗi type/schema thường là lỗi câu CQL/migration, không retry như network.
- LWT `[applied]=false` là kết quả có điều kiện; nếu timeout không nhận được LWT response, **không thể tự coi applied=false**.
- Counter update không idempotent; retry hoặc replay có thể làm tăng trùng.

Kiểm tra contact points, `localDatacenter`, keyspace, authentication, TLS và regular/serial consistency level được dùng bởi **đúng statement**. Một query có thể chạy ổn tại `LOCAL_ONE` nhưng timeout ở `LOCAL_QUORUM` khi replica gặp sự cố; cần ghi cấu hình trong log và test.

### 8.4. Neo4j: Cypher no-match khác transaction error

- `MATCH ... WHERE` không tìm thấy node có thể trả **không có record** một cách hợp lệ; không phải network failure.
- `ClientException` có thể gợi ý lỗi query/constraint hoặc yêu cầu không hợp lệ đối với database, tùy error code.
- `TransientException` có thể báo một số tình huống server cho phép retry; cần xét transaction function và side effects.
- `SessionExpiredException`/`ServiceUnavailableException` gợi ý topology/connection/session; khi commit không rõ, phải xác minh.
- Authentication/authorization phải phân biệt với việc graph database không tồn tại hoặc route sai.

Neo4j Java Driver có các transaction function như `executeRead`/`executeWrite` với cơ chế retry cho lỗi transient theo cấu hình. Đừng gửi email hoặc gọi thanh toán không-idempotent **bên trong callback có thể chạy lại**.

## 9. Ranh giới lỗi trong Java: kết quả nghiệp vụ và lỗi hạ tầng

Một repository nên **trả outcome nghiệp vụ khi database đã xác nhận điều kiện không đạt** và **phát tín hiệu kỹ thuật khi không thực hiện được truy vấn**. Không nên dùng chung `Optional.empty()` cho “không có row” và “mất kết nối”.

Ví dụ các loại kết quả:

```java
public sealed interface WriteOutcome
        permits WriteOutcome.Applied,
                WriteOutcome.ConditionNotMet,
                WriteOutcome.Unknown {
    record Applied(long newVersion) implements WriteOutcome {}
    record ConditionNotMet() implements WriteOutcome {}
    record Unknown(String operationId) implements WriteOutcome {}
}

public interface OrderRepository {
    WriteOutcome markPaidIfVersion(
        String tenantId,
        String orderId,
        long expectedVersion,
        String operationId
    );
}
```

Contract có thể bổ sung các lỗi cấu hình/xác thực bằng exception hạ tầng riêng hoặc một kiểu failure result, nhưng phải thống nhất:

- `Applied`: database đã **xác nhận** thao tác theo write semantics được chọn.
- `ConditionNotMet`: đã nhận response xác minh điều kiện không match; lý do cụ thể có thể cần đọc lại.
- `Unknown`: sau khi gửi ghi không đủ bằng chứng commit/rollback; caller dùng `operationId` để tra cứu.
- Lỗi xác thực, cấu hình, kết nối không phục hồi hoặc dữ liệu hỏng phải giữ **error category** và thông tin an toàn để xử lý/quan sát.

### Chống chuyển sai exception thành lỗi nghiệp vụ

**Sai:**

```java
try {
    repository.markPaidIfVersion(tenantId, orderId, version, operationId);
} catch (Exception ignored) {
    throw new BusinessConflictException("Order cannot be paid");
}
```

Nhánh này che giấu mọi lỗi: database mất mạng cũng thành “trạng thái đơn sai”, request có thể đã commit nhưng client bị thông báo nhầm.

**Hướng đúng về trách nhiệm:**

```text
Application:
  authorize + validate input
  -> gọi repository
     -> Applied: xử lý thành công theo hợp đồng
     -> ConditionNotMet: đọc/đánh giá trạng thái nếu cần, trả conflict/not found
     -> Unknown: tra cứu operationId hoặc trả trạng thái không xác định
     -> Technical failure: dùng category để quyết định retry/fail fast/alert

Adapter:
  driver response hợp lệ -> domain-aware result
  driver exception -> phân loại theo phase/cause/code
  invalid stored data -> báo integrity/migration error riêng
```

Một read-only query timeout có thể retry có giới hạn; một write timeout thì **không** tự động replay nếu ứng dụng chưa bảo đảm idempotency. Trong nhiều hệ, driver đã có retry mặc định và có thể điều chỉnh transaction semantics, nên tầng application cần hiểu trước khi bổ sung cơ chế retry khác.

## 10. HTTP, log và metrics phải phản ánh đúng đối tượng bị lỗi

Một số ánh xạ gợi ý cho dịch vụ Java:

| Nguyên nhân đã xác minh | HTTP gợi ý | Cần lưu ý |
| --- | --- | --- |
| Input của người dùng sai cấu trúc/kiểu | `400 Bad Request` | Không đẩy dữ liệu chưa validate xuống DB |
| Không có xác thực của người gọi | `401 Unauthorized` | Khác database credential sai |
| Người gọi không có quyền trên resource | `403 Forbidden` hoặc `404 Not Found` | Theo chính sách bảo mật |
| Không tìm thấy đối tượng theo đường đọc hợp lệ | `404 Not Found` | Không đồng nghĩa query bị timeout |
| Business state không cho phép | `409 Conflict` | Điều kiện thực sự không đạt |
| `If-Match`/ETag không khớp | `412 Precondition Failed` | Chỉ khi xác định precondition failure |
| Driver kết nối tạm thời mất, service chưa phục vụ | `503 Service Unavailable` | Có thể kèm `Retry-After` nếu hợp lý |
| Lỗi triển khai, auth database, schema không tương thích | `500` hoặc `503` tùy ngữ nghĩa availability | Alert nội bộ; không đổ lỗi người dùng |
| Write outcome chưa xác định | Phản hồi theo hợp đồng có mã tra cứu | Không trả success/conflict theo suy đoán |

`202 Accepted` chỉ phù hợp nếu server **đã chấp nhận công việc có trạng thái theo dõi được hoặc được duy trì bền**. Một kết nối bị timeout không tự chứng minh công việc đã được nhận; nếu không có idempotency/status endpoint, phải thành thật về việc chưa biết kết quả.

### Log hữu ích mà không lộ secret

Một event kỹ thuật có thể ghi:

```json
{
  "event": "data_access_failure",
  "operation": "markPaidIfVersion",
  "engine": "mongodb",
  "category": "unknown_write_outcome",
  "phase": "write_response",
  "correlationId": "req-8b0",
  "retryAttempt": 1,
  "elapsedMs": 806,
  "outcomeKnown": false
}
```

Trong log thật, có thể thêm **tên cấu hình/profile, loại exception và code do server trả** đã được làm sạch, node/DC và transaction/operation ID nếu cần. Không ghi thẳng toàn bộ URL kết nối, secret, payload chứa PII hoặc trường nhạy cảm. Trace ID/operation ID có thể nằm ở log phục vụ điều tra nhưng không nên gắn làm metric label có cardinality vô hạn.

Metrics gợi ý:

- `data_access_failures_total{engine,category,operation}` với tập nhãn được kiểm soát.
- `data_access_duration_seconds`, `data_access_pool_wait_seconds` và phân phối P95/P99.
- `data_access_timeouts_total{phase}`, `data_access_retry_total{reason}`.
- `unknown_write_outcomes_total`, `idempotency_reconciliations_total`.
- `stored_data_decode_failures_total{schema_version}`, không đưa giá trị ID cá nhân làm nhãn.

Không gộp số lượng `ConditionNotMet` vào lỗi hạ tầng: một cuộc tranh chấp optimistic lock có thể là diễn biến nghiệp vụ bình thường, còn timeout liên tục đòi hỏi xử lý vận hành.

## 11. Runbook xử lý sự cố theo triệu chứng

### Khi mọi request cùng lỗi xác thực

1. Kiểm tra thời điểm deploy/rotation secret và mapping secret reference tới workload.
2. Xác minh tài khoản tồn tại, auth source/mechanism, quyền tối thiểu trên database thực.
3. Phân biệt password sai với TLS CA/certificate hoặc hostname mismatch.
4. Kiểm tra cách pool tái tạo connection khi credential thay đổi; không xuất secret ra log.
5. Sau khi sửa, thử **một lệnh đọc/ghi giới hạn** theo đúng quyền của service và quan sát tỉ lệ lỗi.

### Khi request timeout tăng đột ngột

1. Phân chia timeout theo connect, server selection, pool wait, query/response và commit.
2. So sánh P95/P99 và số connection chờ với tải/CPU/IO của database.
3. Kiểm tra election, replica lag, cluster routing, network drops và giới hạn node.
4. Xác nhận retry count ở driver, adapter và API gateway; ngăn retry storm.
5. Với các write đã timeout, theo dõi operation ID và đọc lại/truy nguyên outcome trước khi replay.

### Khi chỉ một nhóm bản ghi không đọc được

1. Xác định bản ghi thuộc schemaVersion nào, dùng codec/serializer/converter nào.
2. Kiểm tra field thiếu, kiểu sai, null, enum lạ, datetime precision, số tiền/overflow.
3. So sánh với các phiên bản ứng dụng đã ghi dữ liệu; kiểm tra rollout/migration.
4. Với cache, thử invalidation có kiểm soát và refetch từ nguồn; với dữ liệu bền, không tự xóa.
5. Ghi lại tỉ lệ lỗi và lập kế hoạch read-compatible migration, xử lý quarantine/repair.

### Khi ứng dụng không vào trạng thái ready sau deploy

1. Kiểm tra cấu hình thiếu hoặc không hợp lệ trước khi kết luận server hỏng.
2. Xác minh endpoint theo network context của pod/container, không dùng `localhost` sai chỗ.
3. Kiểm tra xác thực, quyền và TLS bằng chính driver/identity của ứng dụng.
4. Xem dependency nào thực sự là bắt buộc; có đường fallback nào không.
5. Phân biệt startup lâu với liveness thất bại; tránh restart loop vô hạn.

Runbook nên được gắn với **error category có mã ổn định**; tài liệu hóa ai chịu trách nhiệm và hành động an toàn, không chỉ một stack trace dài.

## 12. Kiểm thử lỗi: unit, integration và failure injection

Một bộ kiểm thử đáng tin phải tạo ra **đúng loại lỗi** và kiểm tra cách hệ thống phản ứng, không chỉ assert “có exception”.

| Kịch bản | Cách tạo tình huống ở môi trường test | Kỳ vọng |
| --- | --- | --- |
| Config thiếu URI | Không cấp biến bắt buộc | Fail fast trước khi nhận tải, message không lộ secret |
| Credential sai | Tài khoản test với password sai | AuthN error, không retry vô hạn |
| Account thiếu quyền | Tài khoản chỉ đọc thực hiện thao tác ghi | AuthZ riêng, không biến thành business conflict |
| DNS/port sai | Endpoint không tồn tại hoặc port đóng | Connectivity, retry giới hạn nếu phù hợp |
| TLS CA không được tin | Dùng chứng chỉ test không khớp truststore | Lỗi TLS được chẩn đoán, không tự bật `trustAll` |
| Pool cạn | Giữ connection bằng request test giới hạn | Pool wait/timeout; không tăng pool mù |
| Drop response sau khi server xử lý write | Proxy test chặn response | Unknown outcome; idempotency/reconciliation |
| Dữ liệu legacy | Ghi document/value schema cũ | Converter xử lý theo version, không default sai |
| Payload bị hỏng | Lưu Redis JSON sai format | Cache invalidation có kiểm soát hoặc lỗi decode rõ |
| CAS không match | Hai writer dùng cùng version | Trả conflict/condition, không báo DB outage |
| Cassandra LWT false | Dùng `IF version` cũ | `[applied]=false` là kết quả hợp lệ |
| Neo4j MATCH không có record | Query sai ID hợp lệ | Empty result, không phải network error |
| Retry Redis INCR sau timeout | Gây mất phản hồi, gửi lại cùng operation | Không double-count nếu business cần exactness |
| Redis/Neo4j/Mongo/Cassandra failover | Cluster test có replica/leader phù hợp | Xác định visibility, availability và outcome theo cấu hình |

### Mẫu test cho ranh giới cấu hình

```java
import java.util.Map;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

final class DatabaseSettingsTest {
    @Test
    void rejectsMissingUri() {
        Map<String, String> env = Map.of(
            "APP_DATA_DATABASE", "orders",
            "APP_DATA_REQUEST_TIMEOUT_MS", "3000",
            "APP_DATA_MAX_CONNECTIONS", "30"
        );
        IllegalArgumentException error = assertThrows(
            IllegalArgumentException.class,
            () -> DatabaseSettings.fromEnv(env)
        );
        assertTrue(error.getMessage().contains("APP_DATA_URI"));
    }

    @Test
    void rejectsInvalidTimeout() {
        Map<String, String> env = Map.of(
            "APP_DATA_URI", "mongodb://localhost:27017",
            "APP_DATA_DATABASE", "orders",
            "APP_DATA_REQUEST_TIMEOUT_MS", "invalid"
        );
        assertThrows(IllegalArgumentException.class,
            () -> DatabaseSettings.fromEnv(env));
    }
}
```

Đây là **unit test cấu hình**; nó không chứng minh lỗi driver đã được map đúng. Đối với lỗi kết nối và timeout, hãy chạy integration test với MongoDB/Redis/Cassandra/Neo4j thật hoặc Testcontainers tùy khả năng; các ca failover đòi hỏi topology tương ứng, không thể tái tạo hoàn toàn bằng một mock client standalone.

### Kiểm tra kết quả theo oracle

Với write timeout, ghi `operationId`, trạng thái nguồn trước/sau, thời điểm gửi và phản hồi, lỗi của driver và các lần retry. Phân loại kết quả kiểm thử:

- **PASS:** hệ thống phân loại đúng, không làm hỏng invariant và có đủ bằng chứng.
- **FAIL:** lỗi rõ ràng, như retry `INCR` tạo hai lần tăng trái hợp đồng.
- **INCONCLUSIVE:** thiếu dữ kiện để kết luận server đã commit hay chưa; cần thêm log/op ID/fault injection.

Đừng biến một test timeout không quan sát được commit thành khẳng định “server không ghi”. Ngược lại, không bắt mọi lỗi timeout phải hoàn thành thành công ngay; hệ thống phải biết xử lý và truyền đạt trạng thái mơ hồ.

## 13. Bài tập tình huống: API đơn hàng có hai kho NoSQL

Ứng dụng Java dùng MongoDB lưu đơn hàng và Redis cache tóm tắt; đồng thời đang cân nhắc Cassandra để giữ lịch sử sự kiện và Neo4j để duyệt quan hệ khách hàng–sản phẩm. Một API `POST /orders/O-17/pay` có `expectedVersion=7` và `operationId=pay-88`.

Trong một đợt triển khai, có các sự cố:

1. Một instance không khởi động vì thiếu `APP_MONGO_URI`.
2. Một instance kết nối MongoDB được nhưng bị từ chối ghi vì tài khoản không có quyền.
3. Sau khi xoay secret Redis, một nhóm request lỗi authentication.
4. Một số request MongoDB timeout sau khi gửi cập nhật trạng thái.
5. Cache Redis chứa JSON version 1 với `totalMinor` là chuỗi, nhưng ứng dụng mới chỉ đọc số.
6. Hai client cùng thanh toán theo `expectedVersion=7`; chỉ một lệnh conditional write match.
7. Consumer Cassandra lưu event sau retry, sau đó duplicate count xuất hiện trong dashboard.
8. Neo4j client đọc graph từ cluster nhưng dùng URI routing và database không đúng cấu hình.

**Yêu cầu:**

- Lập bảng phân loại từng tình huống theo `category`, `phase`, `retrySafety`, `owner`, `API behavior` và `metric/log`.
- Giải thích vì sao MongoDB `matchedCount=0` khác với timeout, và khi nào không thể suy ra operation chưa commit.
- Đề xuất guardrail cấu hình và kế hoạch secret/TLS có thể kiểm chứng trên CI/staging.
- Viết ý tưởng cho mapper Redis legacy JSON, tránh mặc định số tiền bằng 0 khi dữ liệu không hợp lệ.
- Thiết kế idempotency theo `operationId` để request lặp không tạo lần thanh toán thứ hai.
- Đề xuất tối thiểu sáu integration test gồm auth, connectivity, timeout, invalid stored data, conditional conflict và failover.

**Gợi ý lời giải:** sự cố (1) thuộc configuration; (2) là authorization database; (3) là authentication hoặc vấn đề refresh credential; (4) phải phân loại timeout với **unknown write outcome** nếu chưa có chứng cứ; (5) là data compatibility/serializer; (6) là conditional business conflict đối với writer thua cuộc; (7) là retry/idempotency và xử lý dữ liệu dẫn xuất, không đơn thuần “Cassandra lỗi”; (8) thường là configuration/routing/connectivity tùy phản hồi thực. Application dùng source of truth, operation ID và cơ chế đọc lại để đối soát; adapter báo lỗi theo pha/cause, không đổi timeout thành 409. Redis cache có thể invalidate rồi đọc lại nguồn MongoDB khi payload hỏng, nhưng API không được tự suy diễn trạng thái thanh toán hay số tiền mặc định.

**Điểm cần nhớ:** muốn xử lý lỗi đúng trên NoSQL, trước hết hãy xác định **ai đã từ chối, ở pha nào, vì nguyên nhân gì và liệu lệnh đã có hiệu lực chưa**. Authentication, authorization, configuration, connectivity, timeout, invalid data và business conflict là những nhóm khác nhau. Phân loại có ngữ cảnh, retry có giới hạn, idempotency và quan sát được là nền tảng để ứng dụng Java vận hành an toàn khi hệ lưu trữ phân tán gặp sự cố.

