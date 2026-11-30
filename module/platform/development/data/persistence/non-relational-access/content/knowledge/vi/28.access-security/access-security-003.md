# Giữ thông tin xác thực trong cấu hình bí mật và hỗ trợ thay đổi an toàn

## 1. Vấn đề: thông tin xác thực là một phụ thuộc vận hành có vòng đời

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java kết nối các mô hình NoSQL như MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Kết nối thành công thường cần credential: tên người dùng/mật khẩu, token, certificate/private key, identity được cấp quyền hoặc kết hợp những yếu tố đó. Ở chương **Bảo mật truy cập**, bài này giải quyết hai câu hỏi khó hơn việc “đưa mật khẩu vào application.yml”:

1. **Credential nằm ở đâu và ai được phép đọc**, sao cho không lọt vào mã nguồn, log, image, bản sao lưu hay kênh hỗ trợ?
2. **Khi credential bị thay đổi/thu hồi**, ứng dụng và connection pools tiếp nhận phiên bản mới thế nào mà không gây gián đoạn, không giữ phiên bản cũ vô hạn và không làm hỏng thao tác đang thực thi?

Một Java service có thể giữ hàng chục MongoDB connections, Redis connections, Cassandra sessions và Neo4j driver sessions lâu dài. Thay đổi một giá trị ở secret store **không tự làm tất cả kết nối đã mở xác thực lại**. Không có quy trình chuyển đổi, một thao tác xoay vòng đơn giản có thể biến thành outage hàng loạt.

### 1.1. Các tình huống thực tế

- Một mật khẩu database bị lộ qua log và phải thu hồi khẩn cấp.
- Nhân viên/ứng dụng không còn cần quyền đọc dữ liệu tenant cũ.
- Chính sách tổ chức yêu cầu đổi credentials định kỳ.
- Certificate mTLS sắp hết hạn và cần cấp chứng chỉ mới.
- Kubernetes Secret được cập nhật nhưng các pod hiện tại vẫn dùng giá trị cũ.
- Một connection URI chứa username/password bị ghi vào tracing.
- Client đã mất kết nối; reconnect bằng mật khẩu cũ sau khi quyền cũ đã bị thu hồi.
- Một worker batch dài 2 giờ giữ session cũ trong khi rotation diễn ra.
- Vault/secrets manager tạm ngừng hoạt động; ứng dụng cần quyết định tiếp tục bằng credential còn hiệu lực hay fail closed.

### 1.2. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt secret, credential, identity, authorization, certificate và secret reference.
2. Nhận diện các nơi credential có thể bị lộ ngoài source code.
3. Tổ chức cấu hình Java/Spring Boot để không chứa giá trị bí mật trong repository.
4. Chọn phương thức cấp bí mật qua secret manager, workload identity, volume mount hoặc environment variables với trade-off rõ ràng.
5. Giới hạn quyền truy cập cả ở secret store lẫn database đích.
6. Thiết kế xoay vòng credential có thời gian chồng lấp, xác minh và rollback được.
7. Hiểu connection pool/driver lifecycle trong MongoDB, Redis, Cassandra và Neo4j.
8. Phân biệt reload một giá trị cấu hình với tái tạo client/session và các kết nối hiện tại.
9. Xử lý authentication failures, outage của secret manager, expiry và secret revocation.
10. Kiểm thử zero-downtime rotation, read/write correctness, observability và incident response.

## 2. Bộ khái niệm: secret, identity, credential và quyền

| Khái niệm | Ví dụ | Vai trò |
|---|---|---|
| Workload identity | Kubernetes ServiceAccount, cloud IAM role | Xác định **ứng dụng nào** đang yêu cầu quyền |
| Credential | Mật khẩu, access token, private key | Bằng chứng dùng khi xác thực |
| Secret | Giá trị nhạy cảm cần bảo mật | Bao gồm credential và có thể gồm key/API secret |
| Secret reference | Tên/path/ARN định danh secret | Định vị secret, **không phải** giá trị mật |
| Authentication | Kiểm tra danh tính bằng credential | “Bạn là ai?” |
| Authorization | Role/privilege/ACL trong DB | “Bạn được đọc/ghi cái gì?” |
| Rotation | Tạo/cấp phát và chuyển sang credential mới | Đổi credential có kiểm soát |
| Revocation | Vô hiệu hóa credential cũ | Ngăn xác thực bằng phiên bản cũ |
| Lease/TTL | Khoảng hiệu lực token/secret động | Quyết định thời điểm cần làm mới |
| Trust anchor | CA/chứng chỉ gốc được tin cậy | Xác minh server/cert chain |
| Audit event | Ai truy cập, cập nhật, thu hồi secret | Bằng chứng phục vụ vận hành |

**Tên secret không được tự xem là bí mật tuyệt đối**, nhưng path/name có thể tiết lộ tên môi trường, tenant hoặc kiến trúc. Cần bảo vệ metadata ở mức phù hợp và không đưa giá trị thực của secret vào log hoặc ticket.

### 2.1. Lấy secret không đồng nghĩa được dùng dữ liệu

Một service có thể được quyền đọc một secret trong Vault nhưng database vẫn từ chối vì user bị thu hồi hoặc role không phù hợp. Ngược lại, một DB user có quyền lớn nhưng secret store chỉ cấp credential cho workloads được chứng thực. **Hai lớp authorization độc lập** đều cần đúng.

### 2.2. Nguyên tắc vòng đời

~~~text
IDENTITY ESTABLISHED
  -> SECRET AUTHORIZED
  -> SECRET RETRIEVED / LEASED
  -> CLIENT INITIALIZED
  -> CONNECTION AUTHENTICATED
  -> DATABASE OPERATIONS AUTHORIZED
  -> SECRET REFRESHED / ROTATED
  -> OLD CONNECTIONS DRAINED
  -> OLD CREDENTIAL REVOKED
  -> AUDIT / RECOVERY
~~~

Một bước thành công không bảo đảm các bước sau đã hoàn tất.

## 3. Mô hình đe dọa: thông tin bí mật thường lộ từ đâu?

Đừng chỉ tìm mật khẩu trong file source. Credential còn xuất hiện qua:

- Git history, pull request diff, commit message, code review và artifact CI.
- <code>application.yml</code> đóng gói bên trong JAR/container image.
- Dockerfile <code>ENV</code>/<code>ARG</code>, build logs hoặc image layers.
- Biến môi trường bị lộ qua process inspection, crash report, debug tool hoặc hệ thống thu thập cấu hình.
- Command-line arguments hiển thị qua process list và shell history.
- Exception stack trace có nguyên connection URL.
- Application logs, HTTP access logs, debug SQL/Cypher/CQL/BSON traces.
- APM/tracing tags, metrics labels, profiling/heap dumps.
- Admin API như <code>/actuator/env</code>, config endpoints hoặc dump bean properties.
- Secret volume có quyền truy cập quá rộng, file mode không phù hợp, backup/snapshot.
- Notebook, local development <code>.env</code>, ticket, chat, screenshot.
- Kênh network không xác minh TLS, proxy tin cậy sai, hoặc certificate validation bị tắt.
- Credential dùng chung cho nhiều apps, môi trường, cluster hoặc tenants.

### 3.1. Các mục tiêu bảo mật

**Confidentiality:** không để credential lọt khỏi đối tượng được phép biết.

**Integrity:** tránh attacker thay endpoint/credential/CA khiến ứng dụng kết nối nhầm database hoặc nhận secret giả.

**Availability:** rotation không làm dịch vụ ngừng hoạt động vì hết hạn, lỗi phân phối hoặc connection pool khởi tạo lại đồng thời.

**Auditability:** có thể xác định workload nào dùng credential nào, rotation hoàn tất lúc nào, secret cũ đã bị thu hồi hay chưa.

**Recoverability:** có phương án phục hồi khi secret store tạm lỗi hoặc credential mới không hoạt động.

### 3.2. Biên tin cậy và đường truyền secret

~~~mermaid
flowchart LR
    W["Java workload identity"] --> A["Authenticate to secret manager"]
    A --> S["Secret manager / PKI"]
    S -->|Encrypted transport + authorization| J["Java secret provider"]
    J --> C["NoSQL client lifecycle"]
    C -->|TLS + DB authentication| D["NoSQL database"]
    R["Audit / alerts"] -.-> A
    R -.-> S
    R -.-> C
~~~

Không đưa credential trực tiếp qua public HTTP request, user-controlled query parameter hoặc source-control CI variables không được bảo vệ khi có kênh chuyên biệt an toàn hơn.

## 4. Nguyên tắc cốt lõi trước khi chọn công nghệ

1. **Không hardcode:** không ghi giá trị mật trong Java source, YAML được commit, test fixture công khai hoặc Dockerfile.
2. **Least privilege:** credential ứng dụng chỉ có quyền đúng thao tác, database, collection/keyspace/graph, không dùng tài khoản admin thường xuyên.
3. **Scope hẹp:** tách service, environment, workload identity và tenant khi cần; tránh một password dùng chung.
4. **Short-lived khi khả thi:** workload identities/ephemeral tokens/certificates giảm cửa sổ bị lạm dụng, nhưng phải đảm bảo refresh được.
5. **Encryption in transit:** kiểm tra TLS hostname, certificate chain và trust anchors; không tắt verification để “cho chạy”.
6. **Protect at rest:** secret manager encryption, KMS, storage ACL, backup policy, file permissions.
7. **Zero exposure:** không in secret vào log, exception, metrics, tracing, monitoring, actuator endpoints hoặc screenshots.
8. **Safe rotation:** thử credential mới trước khi thu hồi cũ; kiểm chứng tất cả consumers đã chuyển.
9. **Fail predictably:** không tự fallback về credential hardcoded/default hoặc cấp quyền rộng khi secret fetch thất bại.
10. **Evidence:** đo phiên bản credential ở mức **không nhạy cảm**, số clients/pools đang dùng, auth failure rate và rotation completion.
11. **Recovery:** runbook khôi phục khi secret manager, IAM, PKI hoặc database authentication lỗi.
12. **Lifecycle ownership:** có đầu mối chịu trách nhiệm cập nhật driver clients, TLS contexts và connection pools.

### 4.1. Không đánh đồng “đã mã hóa” với “quản lý bí mật an toàn”

Một giá trị <code>password: ENC(...)</code> trong Git không giải quyết vấn đề nếu khóa giải mã cũng nằm trong repository, image hoặc biến môi trường chia sẻ vô kiểm soát. Cần biết ai nắm khóa, nơi giải mã, quyền đọc plaintext, cách rotate cả credential lẫn encryption key.

### 4.2. “Secrets không bao giờ ở memory” là lời hứa không thực tế

Ứng dụng muốn xác thực bằng password/token phải có plaintext hoặc phương tiện dùng credential ở một thời điểm. Mục tiêu là **giảm bề mặt và thời gian lưu**, không copy dư thừa, không ghi log, hạn chế heap dumps, dùng secret provider/driver lifecycle có kiểm soát. Trong Java, <code>String</code> immutable khó chủ động xóa; <code>char[]</code>/<code>byte[]</code> có thể xóa ở phạm vi phù hợp, nhưng SDK nội bộ vẫn có thể copy.

## 5. So sánh các nguồn cấp credential

| Nguồn | Ưu điểm | Rủi ro/giới hạn | Phù hợp |
|---|---|---|---|
| Hardcoded Java/YAML trong Git | Dễ demo | Leak trong history/image, khó rotate | **Không dùng cho secret thật** |
| Local development secret store | Dễ phát triển | Phụ thuộc bảo vệ máy trạm | Dev có quản trị |
| Environment variable | Tích hợp 12-factor đơn giản | Có thể lộ qua debug/process/env dumps; thường không hot-reload | Deployment nhỏ, rotate bằng restart |
| Mounted secret file | Có thể thay file theo cơ chế deployment | File permissions, projection lag, watcher/reload | Container workloads |
| Kubernetes Secret | Phân phối vào Pods | Base64 không phải mã hóa; cần RBAC/encryption/rotation policy | Kubernetes khi được bảo vệ đúng |
| Vault/central secret manager | ACL, audit, versioning, dynamic credentials tùy backend | Phụ thuộc availability, token/identity bootstrap, API limits | Hệ có nhiều workloads |
| Cloud secret manager | IAM/KMS/audit, managed versioning | Region, pricing, rate limits, propagation, lifecycle | Cloud-native workloads |
| Cloud IAM/workload identity | Tránh static password ở nơi backend hỗ trợ | Token expiry/re-auth, role drift | Ưu tiên khi khả thi |
| PKI/mTLS certificate | Xác thực bằng identity cryptographic | Cert/key rotation, CA trust rollover | Service-to-service và DB có hỗ trợ |

Không có một cách cấp secret “mạnh nhất” cho mọi backend. Tiêu chí chính là **workload identity**, phân quyền, hỗ trợ rotation của client/driver và thời gian phục hồi.

### 5.1. Environment variable có phải luôn bị cấm?

Không. Với runtime được kiểm soát, env var có thể là một kênh delivery thực dụng. Nhưng không được coi nó là bí mật tuyệt đối: người/process có quyền xem environment hoặc dump process có thể tiếp cận giá trị. Quan trọng hơn, thay một Kubernetes Secret dùng qua env var **không tự thay đổi môi trường của process đang chạy**. Thường cần rolling restart hoặc cơ chế client reload khác.

### 5.2. Secret volume có tự reload không?

Kubernetes có thể cập nhật projected Secret volume sau một khoảng trễ theo cơ chế watch/cache/kubelet, nhưng ứng dụng Java không tự đọc lại file và tái tạo client chỉ vì file đổi. Các mount kiểu <code>subPath</code> còn có hạn chế cập nhật projection. Dùng file-based secret cần cơ chế refresh/rollout, kiểm thử rotation và quyền file rõ ràng.

### 5.3. Kubernetes Secret không mã hóa chỉ nhờ Base64

Trong YAML Kubernetes, <code>data</code> thường chứa giá trị mã hóa Base64 để biểu diễn bytes, **không phải bảo vệ confidentiality**. Bảo vệ thực sự yêu cầu API/RBAC, encryption at rest của etcd/KMS khi cấu hình, admission policies, namespace/workload access và hạn chế dump/log backups.

## 6. Một luồng cấu hình secret hợp lý cho Java/Spring Boot

Nên tách hai nhóm cấu hình:

- **Non-secret config:** địa chỉ cluster, database/collection/keyspace, timeouts, pool sizes, TLS mode, secret reference.
- **Secret material:** password/token/private key, hoặc reference để hệ thống lấy thông tin qua identity đã xác thực.

Ví dụ cấu trúc không chứa credential:

~~~yaml
app:
  stores:
    mongo:
      hosts: "mongo-a.internal.example:27017,mongo-b.internal.example:27017"
      database: "orderdb"
      tls-enabled: true
      secret-ref: "services/order-api/prod/mongodb"
      connect-timeout: 5s
    redis:
      host: "redis.internal.example"
      port: 6379
      tls-enabled: true
      secret-ref: "services/order-api/prod/redis"
~~~

Tên/hosts ở đây chỉ là ví dụ. Không đưa secret value vào <code>secret-ref</code> và không tự suy “internal” nghĩa TLS không cần xác minh. Không tạo một <code>spring.config.import</code> trỏ tới file chứa plaintext trong source-controlled repo.

### 6.1. Kiến trúc dependency injection

~~~mermaid
flowchart TD
    A["App config (non-secret)"] --> C["Client factory"]
    B["SecretProvider: workload identity"] --> C
    C --> D["MongoClient / RedisClient / CqlSession / Driver"]
    E["Rotation coordinator"] --> B
    E --> C
    C --> F["Connection pools / sessions"]
    F --> G["DB operations"]
~~~

Service nghiệp vụ nên phụ thuộc repository/DAO hoặc client wrapper an toàn, không truyền password như một parameter qua tất cả tầng business code. Secret provider có trách nhiệm kiểm soát cache TTL, retry, failure policy, audit và version metadata.

### 6.2. Cấu hình không được log nguyên object

Các record dùng <code>@ConfigurationProperties</code> hoặc Lombok <code>@ToString</code> có thể in cả password nếu giữ credential trong object. Với những bean chứa secret, tránh <code>toString()</code>/serialization; cấu hình actuator phải bật masking/sanitization và được bảo vệ. Không chỉ dùng <code>@JsonIgnore</code> rồi tin rằng mọi logger/IDE dump sẽ được che.

### 6.3. Profile và môi trường

Tách dev/staging/prod thành workload identities, secret references và DB users riêng. Không dùng password production trong integration tests hoặc notebook; không sao chép database production sang dev mà không xử lý dữ liệu nhạy cảm và phân quyền.

## 7. Cấp secret an toàn: provider, cache và metadata

Một interface Java đơn giản:

~~~java
import java.time.Instant;

public interface SecretProvider {
    SecretMaterial load(String reference);
}

public record SecretMaterial(
        String versionId,
        String username,
        char[] password,
        Instant expiresAt
) {
    public SecretMaterial {
        if (versionId == null || versionId.isBlank()) {
            throw new IllegalArgumentException("missing secret version");
        }
        if (username == null || username.isBlank()) {
            throw new IllegalArgumentException("missing username");
        }
        if (password == null || password.length == 0) {
            throw new IllegalArgumentException("missing credential");
        }
        password = password.clone(); // Không giữ reference từ caller.
    }

    @Override
    public char[] password() {
        return password.clone();     // Caller quản lý bản sao nhận được.
    }
}
~~~

Đây là abstraction minh họa; một implementation production cần làm rõ ownership/lifecycle của <code>char[]</code>, thread safety, wiping, exceptions và secret version. Java <code>record</code> tự sinh <code>toString()</code>: với <code>char[]</code>, mặc định <code>toString</code> của array thường không in nội dung trực tiếp nhưng **không nên dựa vào điều đó để bảo vệ secret**; hãy không log object secret và cân nhắc custom secret holder không có serialization/toString lộ thông tin.

### 7.1. Tránh cache vô hạn

Một secret provider có thể cache credential trong memory để tránh gọi secret manager cho mọi query, nhưng:

- Có TTL hoặc subscription/notification khi rotation.
- Có khả năng refresh chủ động.
- Không trả credential đã hết hiệu lực một cách âm thầm.
- Giới hạn concurrent refresh (single-flight) để tránh refresh storm.
- Nếu secret manager lỗi, chỉ dùng cached value còn hợp lệ theo policy.
- Không tự chuyển sang credential cũ đã revoked vì refresh thất bại.
- Ghi metric version metadata, refresh age và failure count, **không** ghi plaintext.

### 7.2. Secret được trả về phải đủ thông tin vận hành

Một secret record có thể chứa <code>username</code>, <code>password/token</code>, <code>versionId</code>, <code>expiresAt</code>, <code>audience/scope</code> và optional CA/certificate references. Không trộn nhiều credentials có lifecycle khác nhau thành một JSON blob chỉ đổi toàn bộ mỗi lần nếu nó làm tăng blast radius.

### 7.3. Secret không phải input nghiệp vụ

Người dùng HTTP không được chỉ định <code>secretRef</code>, <code>dbHost</code>, <code>authMechanism</code> hoặc credential để service dùng tùy ý. Secret reference phải đến từ trusted configuration/authorization scope; nếu không có thể tạo SSRF, cross-tenant access hoặc đọc bí mật ngoài quyền.

## 8. Cấu hình kết nối không lộ mật khẩu trong URI

Một anti-pattern phổ biến:

~~~text
mongodb://myUser:myPassword@mongo.internal.example:27017/orderdb
redis://:myPassword@redis.internal.example:6379
bolt://neo4j:myPassword@neo4j.internal.example:7687
~~~

Các chuỗi trên là **mẫu mô tả rủi ro**, không phải URL nên đưa vào log. Nếu username/password chứa ký tự đặc biệt, URI encoding còn gây lỗi nếu không xử lý đúng. Nghiêm trọng hơn, URI dễ xuất hiện trong exception, config dump hoặc tracing. Nên truyền authentication qua API cấu hình riêng của driver hoặc một secret-aware client factory, và tuyệt đối không in thông tin đó.

### 8.1. Không ghi secret vào command line

~~~text
java -jar service.jar --db.password=...  # KHÔNG NÊN
mongosh "mongodb://user:password@host"     # RỦI RO PROCESS/SHELL HISTORY
~~~

Một số công cụ CLI hỗ trợ interactive password prompt, credential files có quyền hạn hoặc cloud IAM; ưu tiên các cơ chế đó. Nếu phải dùng CLI theo quy trình sự cố, bảo đảm không log, không lưu shell history và credential tạm hết hiệu lực sau thao tác.

### 8.2. Hostname là một phần của trust boundary

Ngay cả khi user/password đúng, nếu endpoint có thể bị sửa thành host của attacker, credential có thể bị gửi sai nơi hoặc dữ liệu bị đánh cắp. Non-secret endpoint config cũng cần integrity, kiểm soát quyền thay đổi và TLS server identity validation.

## 9. TLS, certificate và mật khẩu giải quyết các rủi ro khác nhau

Một ứng dụng có thể giữ mật khẩu rất kín nhưng vẫn bị nghe lén hoặc kết nối nhầm server nếu tắt TLS validation. Ngược lại, TLS đúng không thay thế quyền phân tích theo từng user/database/collection.

### 9.1. Server authentication và hostname verification

Khi kết nối NoSQL qua TLS:

1. Xác minh certificate chain đến trust anchor được chấp nhận.
2. Kiểm tra hostname/SAN tương ứng endpoint.
3. Kiểm tra thời hạn hiệu lực, thuật toán và chính sách PKI.
4. Không bật <code>trustAll</code>, <code>insecureSkipVerify</code>, <code>invalidHostNameAllowed(true)</code> hoặc tương đương trong production.
5. Thiết kế truststore/CA rollover song song trước khi certificate server đổi.
6. Dùng TLS cho mạng nội bộ khi threat model và policy yêu cầu; mạng “private” không tự loại rủi ro misrouting hoặc compromised host.

### 9.2. TLS và mTLS khác nhau

**TLS server-authenticated:** client xác minh server, gửi username/password hoặc token qua kênh đã xác thực.

**mTLS:** thêm client certificate để server xác minh client, có thể là chính credential xác thực hoặc kết hợp auth khác tùy backend. Cần bảo vệ private key, CA trust và vòng đời certificate riêng.

Certificate mới được cấp không đồng nghĩa connection đang mở tự thay identity; TLS handshake dùng certificate tại thời điểm kết nối, nên thường cần tạo kết nối mới/refresh TLS context. Server có thể vẫn giữ sessions cũ tới khi đóng tùy giao thức/policy.

### 9.3. CA rotation là một ca đặc biệt

Khi đổi CA phát hành server certificate:

~~~text
Phase 1: client trust cả CA cũ và CA mới
Phase 2: server phát certificate ký bởi CA mới
Phase 3: xác minh mọi clients kết nối lại thành công
Phase 4: xóa CA cũ khỏi truststores
~~~

Nếu đổi server certificate trước khi clients tin CA mới, có thể gây outage. Ngược lại, giữ CA đã bị compromised lâu hơn cần thiết tăng rủi ro; trong sự cố phải có quyết định security rõ và ưu tiên containment.

## 10. Least privilege ở cả secret store lẫn NoSQL

Một credential application không nên có quyền tạo user, đổi roles, xóa database, chỉnh backup hoặc đọc tenants khác nếu workload chỉ cần đọc/ghi một tập records.

| Thành phần | Ví dụ scope nên giới hạn | Lỗi phổ biến |
|---|---|---|
| Secret manager | Chỉ đọc secret reference của workload/môi trường | Một IAM role đọc mọi secrets trong account |
| MongoDB | Role theo database/collection và operation | Dùng user admin cho web API |
| Redis | ACL user chỉ có command categories và key patterns cần thiết | Dùng <code>default</code> user có quyền rộng |
| Cassandra | Quyền SELECT/MODIFY theo keyspace/table thích hợp | Dùng superuser trong app |
| Neo4j | Role chỉ truy cập database/graph nghiệp vụ | Ứng dụng dùng DBMS admin |
| DynamoDB | IAM role chỉ thao tác table/index cần thiết | <code>dynamodb:*</code> trên mọi resources |
| Kubernetes | Pod SA chỉ đọc secrets cần thiết; hạn chế access API | Một namespace role list/get mọi secrets |
| CI/CD | Deployment identity chỉ publish/reference secrets | Pipeline có plaintext prod password trong logs |

### 10.1. Tách identity cho từng workload

~~~text
order-api-prod        -> orderdb read/write scope
analytics-reader-prod -> read-only analytics
order-import-prod     -> batch-write scope
order-api-staging     -> staging database only
~~~

Dùng chung một user cho nhiều services làm khó rotation từng dịch vụ, khó audit nguồn request và tăng blast radius nếu một app bị compromise. Khi rotation cần tạo identity tạm thứ hai, phải có quyền **tương đương mức tối thiểu** thay vì cấp admin để “đảm bảo không lỗi”.

### 10.2. Role thay đổi cần kiểm tra trong giao dịch thật

Kết nối/auth thành công không chứng minh user mới có quyền chạy query hoặc write mà service yêu cầu. Một canary nên xác minh một tập thao tác đại diện:

- Đọc collection/keyspace/table cần dùng.
- Ghi vào test namespace hoặc thực hiện một idempotent canary được cho phép, nếu workload cần ghi.
- Thực hiện giao dịch/index-backed query trong đúng database.
- Kiểm tra TTL/transactions/stream read/write khi thuộc nghiệp vụ.
- Không dùng thao tác có side effect nguy hiểm chỉ để kiểm tra credential.

Nếu dùng health-check chỉ gọi <code>ping</code>, user có thể ping được nhưng fail các lệnh update thực tế vì role thiếu quyền.

## 11. Vòng đời rotation: prepare, cutover, revoke, verify

Một quá trình đổi credential an toàn không phải chỉ thao tác “generate new password”. Có ít nhất bốn bước phải phân biệt:

~~~mermaid
flowchart TD
    A["PREPARE new credential"] --> B["VALIDATE independent login + permissions"]
    B --> C["PUBLISH new secret version"]
    C --> D["CUT OVER workloads/clients"]
    D --> E["DRAIN old sessions and verify"]
    E --> F["REVOKE old credential"]
    F --> G["CONFIRM no old usage + audit"]
    H["Rollback / incident controls"] -.-> B
    H -.-> C
    H -.-> D
    H -.-> E
~~~

### 11.1. Ba đồng hồ cùng chạy

- **Credential validity:** thời điểm credential được DB chấp nhận.
- **Secret propagation:** thời điểm secret phiên bản mới tới app/pod.
- **Client connection lifecycle:** thời điểm toàn bộ clients/pools thực sự tạo connection dùng phiên bản mới.

Nếu chỉ giám sát secret store version mà không theo dõi clients, rotation có thể báo “thành công” dù nhiều pods vẫn dùng credential cũ.

### 11.2. Định nghĩa của "hoàn tất"

Rotation chỉ được coi là hoàn tất khi:

1. Credential mới đã được tạo trong auth backend.
2. Secret version mới đã được xuất bản có kiểm soát.
3. Tất cả workloads yêu cầu đã đổi sang bản mới hoặc được chủ động loại bỏ.
4. Read/write representative probes pass với credential mới.
5. Phiên cũ không còn cần cho traffic, backlog và reconnect.
6. Credential cũ đã bị vô hiệu hóa theo kế hoạch.
7. Quan sát hậu thu hồi không có retry storm, credential-old attempts hoặc data loss.
8. Audit ghi rõ thời điểm, chủ thể, version IDs (không phải plaintext), bằng chứng và rollback window.

### 11.3. “Zero downtime” không phải luôn đạt

Nếu backend chỉ cho một credential hoạt động, không cho phiên chồng lấp và không có cơ chế refresh không gián đoạn, có thể cần maintenance window hoặc kiến trúc tạm thời khác. Không hứa không gián đoạn chỉ bằng cách chỉnh Spring property. Mức availability phải theo khả năng backend/driver và thiết kế rollout.

## 12. Rotation hai user A/B: mẫu chồng lấp an toàn

Một cách triển khai nếu database hỗ trợ **hai principal** có cùng scope quyền tối thiểu:

~~~text
T0:
  userA active (old secret)
  applications authenticate as A

T1:
  Create userB with equivalent least-privilege role
  Verify B can read/write required scope

T2:
  Secret version v2 points to B
  Deploy/reload applications gradually

T3:
  Existing requests on A finish
  New requests use B
  Observe B connection/auth success, A usage declines

T4:
  Verify no active app or batch worker needs A
  Disable/revoke A
  Confirm revoked A cannot reconnect

T5:
  Finish audit; next rotation can reverse A/B
~~~

### 12.1. Vì sao khác với đổi password cùng user?

Nếu cùng username A được thay password in-place, ứng dụng còn phiên A với password cũ có thể:

- Vẫn dùng được connection đã authenticated đến khi session đóng, tùy backend.
- Không reconnect được sau network failure.
- Tạo một làn sóng login errors khi pool refresh hoặc autoscale.
- Bị chặn ngay nếu backend thu hồi active sessions, tùy cơ chế.

Hai principals A/B tách **credential cũ** và **credential mới** rõ, cho phép canary và rolling cutover. Nhưng không phải mọi DB/IdP hỗ trợ A/B hoặc cho hai identities có quyền như nhau; nếu không hỗ trợ, chọn maintenance/cert overlap/token refresh phù hợp.

### 12.2. Tránh thời gian overlap vô hạn

Trong overlap, cả A và B đều có quyền truy cập; đó là bề mặt rủi ro tăng. Đặt <code>overlapDeadline</code>, theo dõi app versions và sessions, tự cảnh báo nếu chưa revoke A đúng hạn. Không để A hoạt động nhiều tháng chỉ vì sợ ngắt kết nối.

### 12.3. Rollback không nên làm mất an toàn

Trước lúc revoke A, nếu B gây lỗi, có thể rollback ứng dụng sang secret v1 trong khoảng thời gian được phép. Sau khi A đã revoked, rollback image/config về v1 **không tự khôi phục quyền truy cập**; phải sửa forward, kích hoạt credential recovery có kiểm soát hoặc tạo credential khác. Không lén phục hồi password đã bị xác định compromised chỉ để chữa outage.

## 13. Rotation theo versioned secret và alias

Nhiều secrets managers hỗ trợ **phiên bản bất biến** và con trỏ/alias trỏ đến phiên bản hiện tại. Một mô hình:

~~~text
secretRef: services/order-api/prod/mongodb

v17:
  username = app_user_A
  password = [REDACTED]
  status = previous/overlap

v18:
  username = app_user_B
  password = [REDACTED]
  status = current

application reports:
  credentialVersion = v18
  clientGeneration = 42
~~~

<code>v18</code> hoặc generation ID có thể xuất trong telemetry nếu không nhạy cảm và chính sách cho phép. **Không** gửi password, access token, connection string chứa secret hoặc plaintext certificate key vào metrics/traces.

### 13.1. Quy trình chuyển alias an toàn

1. Tạo phiên bản mới ở DB/auth backend.
2. Lưu secret version mới nhưng chưa cho mọi workloads dùng.
3. Dùng canary/service test đọc **version cụ thể** và xác thực quyền.
4. Chuyển alias/current pointer nếu manager hỗ trợ.
5. Rollout/reload consumers.
6. Kiểm tra các consumers dùng version mới, không chỉ value trong secret store.
7. Thu hồi version/auth principal cũ khi hết overlap.
8. Cập nhật audit và remove stale cached copies theo policy.

### 13.2. Alias thay đổi nhưng cache không đổi

Nếu Java SecretProvider cache 30 phút, chuyển alias current lúc 10:00 không có nghĩa mọi application pods đổi trước 10:30. Hệ cần pull refresh, notification/watch hoặc rollout control và monitoring <code>secret_refresh_age</code>. Khi revoke credential cũ trước khi cache hết hạn, những pod chậm sẽ lỗi auth.

### 13.3. Tránh “version confusion”

Một vài deployment components có thể đọc new username từ v18 nhưng password từ v17 nếu cấu hình được cập nhật riêng rẽ. Nên tải credential như **một bundle/version thống nhất** (user/password/token/expiry) và swap atomically tại client boundary. Nếu TLS cert/private key là một cặp, phải luôn cập nhật nhất quán.

## 14. Các giai đoạn rollout có cổng kiểm tra rõ

| Giai đoạn | Việc làm | Điều kiện qua cổng |
|---|---|---|
| PREPARE | Tạo credential/role mới | Không thiếu quyền, không privilege escalation |
| VALIDATE | Kết nối canary độc lập | TLS, auth, read/write probes pass |
| PUBLISH | Lưu version mới | Secret audit/version integrity |
| CANARY | 1 pod/tenant nhỏ dùng bản mới | Auth error thấp, API SLO ổn |
| EXPAND | Rolling rollout toàn workloads | Tỷ lệ phiên mới tăng, old usage giảm |
| DRAIN | Đợi active operations/sessions cũ | Không còn pool/scheduled job lệ thuộc cũ |
| REVOKE | Disable/delete principal cũ | Old reconnect bị từ chối |
| VERIFY | Monitor hậu thu hồi | Không outage/retry storm; audit hoàn chỉnh |

### 14.1. Đừng chỉ nhìn startup readiness

Một pod mới khởi tạo được MongoClient hoặc Neo4j Driver chưa chắc đã **thực hiện authentication/network IO**; nhiều clients lazy-connect. Canary cần buộc tạo kết nối và làm representative read, đôi khi một safe write theo scope. Đồng thời cần kiểm tra Redis/Cassandra/Neo4j operations riêng nếu mỗi backend có secret khác.

### 14.2. Retry storm lúc rotation

Nếu revoke A trước khi 500 pods nhận B, tất cả pods có thể đồng loạt:

~~~text
auth fail
 -> retry immediately
 -> auth fail
 -> retry immediately ...
~~~

Hệ vừa quá tải auth backend vừa làm mất SLA. Phải phân loại auth failures là lỗi cấu hình/quyền, **không** transient query retry vô hạn. Refresh secret một lần có kiểm soát, backoff+jitter và cảnh báo; không fallback về user admin.

### 14.3. Cutover theo version, không theo wall clock

Nếu một worker chưa xác nhận dùng v18, không được suy “đã qua 10 phút nên chắc tất cả đã mới”. Theo dõi deployment revision, pool generation, credential version và active leases. Một batch worker chạy lâu không xuất hiện trong HTTP fleet dashboard cũng có thể vẫn dùng A.

## 15. Kubernetes: Secret volume, env, rolling deployment

Kubernetes có nhiều cách gắn secret vào Pod và mỗi cách có vòng đời khác nhau.

### 15.1. Environment variables

Khi env var được gán tại thời điểm process được tạo, cập nhật Secret **không thay giá trị của JVM đang chạy**. Để áp credential mới, thường cần:

1. Cập nhật Kubernetes Secret hoặc nguồn external secret controller.
2. Trigger rolling rollout theo Deployment (ví dụ thay pod template annotation).
3. Đảm bảo rolling update budget/readiness cho phép pod mới healthy trước khi pod cũ dừng.
4. Đảm bảo old DB credential còn hiệu lực trong overlap.
5. Thu hồi old credential sau khi mọi pods chuyển và drain.

Không dùng việc “Secret updated” làm bằng chứng pod đã restart.

### 15.2. Mounted/projected secret files

~~~text
/run/secrets/nosql/username
/run/secrets/nosql/password
/run/secrets/nosql/version
~~~

Ba đường dẫn này là ví dụ cấu trúc. Nếu cơ chế cập nhật files là eventual, Java phải có reload/polling/notification và bảo đảm đọc bundle nhất quán. Khi dùng atomic directory/symlink swap, watcher có thể thấy file event không như kỳ vọng; kiểm tra volume implementation. Mount <code>subPath</code> có giới hạn cập nhật với projected Secret; không dựa vào hot reload nếu chưa test.

### 15.3. Spring Boot config tree

Ở Spring Boot có hỗ trợ config tree, có thể cấu hình import từ file-system secret directory:

~~~yaml
spring:
  config:
    import: "optional:configtree:/run/secrets/nosql/"
~~~

Khi directory chứa files với tên cấu hình tương ứng, Spring Boot có thể đưa chúng vào Environment khi khởi tạo theo cơ chế version áp dụng. **Import lúc startup không tự bảo đảm live reload** cho beans/clients. Muốn xoay vòng an toàn, thường ưu tiên rolling restart hoặc thiết kế explicit reload client generation được kiểm thử.

### 15.4. Runtime access control

- Hạn chế Kubernetes RBAC get/list/watch Secret theo namespace/service account cần thiết.
- Bật encryption at rest của etcd phù hợp platform.
- Dùng read-only mounts và permissions tối thiểu.
- Hạn chế debug/exec, ephemeral containers và privileged pods có thể đọc file khác.
- Không để secret xuất hiện trong Pod template literal/plain Helm values được commit.
- External Secrets/CSI drivers là một lớp phân phối; cần hiểu sync lag, rotation trigger và file lifecycle.
- Không expose secret volumes vào sidecars không cần quyền hoặc share process namespace không kiểm soát.

### 15.5. Rollout với maxUnavailable

Một phương án rolling deployment có thể đặt <code>maxUnavailable: 0</code> và <code>maxSurge</code> phù hợp để pod mới ready trước khi pod cũ kết thúc, nhưng cần tính cluster capacity, readiness accuracy, preStop/drain và database connection surge. Cấu hình đó không là bảo đảm tuyệt đối zero downtime nếu endpoint health check sai hoặc DB không chịu được số connection tăng.

## 16. Java connection pools: giá trị mới không thay sessions đã mở

Hầu hết Java NoSQL drivers có clients, sessions và pools được khởi tạo từ authentication settings tại **thời điểm tạo**. Việc gán lại một field <code>password</code> trong Spring config bean không bắt pool hiện tại xác thực lại.

### 16.1. Bốn cấp lifecycle khác nhau

~~~text
SecretProvider:
  load new credential version

Client factory:
  construct new client/driver/session settings

Connection pool:
  open new connections authenticated using new credential

Business operations:
  acquire clients/sessions; finish or cancel safely
~~~

Nếu dừng ở bước đầu, các operations có thể vẫn dùng connection cũ. Nếu chỉ đóng pool mà không cho phép old operations drain, request đang chạy có thể lỗi hoặc transaction bị hủy giữa chừng.

### 16.2. Rolling restart vs in-process hot swap

| Phương pháp | Ưu điểm | Thách thức |
|---|---|---|
| Rolling restart pods | Đơn giản, rõ client lifecycle, dễ quan sát | Connection surge, startup/readiness, long jobs |
| In-process client hot swap | Không phải restart JVM, linh hoạt | Generation/ref-count/draining/race/close khó |
| Driver native token callback/refresh | Ít phải tạo client nếu API hỗ trợ | Phụ thuộc auth mechanism và driver version |
| Short-lived connection mỗi request | Tưởng dễ rotate | Overhead lớn, quá tải auth/handshake; thường không nên |
| Revoke old trước rồi reconnect new | Nhanh về lý thuyết | Outage/retry storm rất dễ xảy ra |

### 16.3. Quy tắc cutover generation

Một live client manager có thể công bố <code>activeGeneration</code>:

~~~text
gen-41 -> credential v17 (DRAINING)
gen-42 -> credential v18 (ACTIVE)

New operations -> gen-42
Existing operations with leased gen-41 -> finish
After drain timeout + zero leases -> close gen-41
Then revoke v17 when all pods/services verified
~~~

Điểm mấu chốt: mọi request phải **lease** một generation đủ lâu cho tới khi operation stream/transaction kết thúc; một <code>AtomicReference</code> swap rồi đóng client cũ ngay có thể làm các requests đang dùng client cũ fail.

### 16.4. Không giữ bản cũ vô hạn

Nếu long-running cursor/transaction kéo dài mãi, quá trình drain có thể bị kẹt. Cần max operation duration, cancellation policy, drain deadline, quiescing batch jobs và runbook xử lý request quá hạn. Khi hết deadline phải quyết định đóng cưỡng bức hoặc kéo dài overlap theo phê duyệt, không để credential cũ tồn tại vô hạn.

## 17. Java client factory: inject secret material vào đúng ranh giới

Một mẫu hợp lý là giữ ứng dụng nghiệp vụ không biết secret:

~~~text
OrderService
  -> OrderRepository
    -> CurrentMongoClientProvider
      -> MongoClient generation
        -> MongoDB connection pool

SecretManagerClient
  -> VersionedSecretProvider
  -> RotationCoordinator
  -> New ClientFactory generation
~~~

### 17.1. Minh họa factory MongoDB với SCRAM

~~~java
import com.mongodb.MongoClientSettings;
import com.mongodb.MongoCredential;
import com.mongodb.ServerAddress;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import java.util.List;

public final class MongoClientFactory {
    public MongoClient create(
            String host,
            int port,
            String authDatabase,
            SecretMaterial secret) {

        char[] password = secret.password();
        MongoCredential credential =
            MongoCredential.createScramSha256Credential(
                secret.username(),
                authDatabase,
                password);

        MongoClientSettings settings = MongoClientSettings.builder()
            .applyToClusterSettings(cluster ->
                cluster.hosts(List.of(
                    new ServerAddress(host, port))))
            .credential(credential)
            .applyToSslSettings(ssl ->
                ssl.enabled(true))
            .build();

        return MongoClients.create(settings);
    }
}
~~~

Đây là factory minh họa dùng MongoDB Java Sync Driver API trong phạm vi tương thích; cần bổ sung server selection/connection/read/write timeouts, CA truststore, pool bounds, topology và auth mechanism tương ứng production. Ví dụ giả định TLS truststore/hostname verification theo cấu hình mặc định an toàn của runtime; **không** đặt <code>invalidHostNameAllowed(true)</code>.

**Quan trọng:** <code>password</code> là một bản sao do <code>SecretMaterial.password()</code> trả về; factory không nên giữ tham chiếu dư thừa. Nhưng trước khi xóa/zeroize bản sao, phải xác minh semantics của API/driver về việc sao chép và giữ credential để reconnect; một số drivers cần credential tồn tại trong vòng đời pool. Không xóa quá sớm làm lỗi xác thực khi reconnect, và cũng không kết luận xóa một mảng là đã xóa mọi bản sao trong JVM.

### 17.2. Bảo vệ connection URI và exception

Thay vì viết cả password trong URI, dùng <code>MongoCredential</code> như ở ví dụ. Không log <code>MongoClientSettings</code>, credential object hoặc connection string raw; stack trace/logging có thể chứa thông tin endpoint, username hoặc URL tùy library. Có chính sách redaction cho debug/tracing.

### 17.3. Factory nhận version immutable

Một client generation được tạo với **một secret version cụ thể**, không đọc username v17 và password v18 ở những thời điểm khác nhau. Nếu lần load secret version mới thất bại, **không** tạo một client “nửa cấu hình”. Giữ generation hiện tại khi còn hợp lệ và báo degradation; nếu credential hiện tại đã bị revoke, fail closed và kích hoạt incident runbook.

## 18. MongoDB: SCRAM, x.509, cluster user và rotation

MongoDB có nhiều cơ chế xác thực tùy deployment: SCRAM username/password, x.509 và các phương pháp identity liên kết bên ngoài ở những môi trường/version hỗ trợ. Không giả định một snippet SCRAM áp dụng cho tất cả MongoDB Atlas/self-managed deployments.

### 18.1. Phạm vi secret

Một credential MongoDB thường gồm:

~~~text
authMechanism = SCRAM-SHA-256 (khi được hỗ trợ)
authDatabase  = admin / authentication source phù hợp
username      = order-api-v2
password      = secret value
roles         = quyền đọc/ghi đúng database
tls           = enabled + truststore hợp lệ
~~~

Cần kiểm tra database chứa user/authSource; user được xác thực thành công chưa chắc được cấp quyền trên collection cần thao tác. Mỗi environment có credential riêng.

### 18.2. Safe rotation với hai DB users

1. Tạo <code>order-api-v2</code> với role tương đương tối thiểu <code>order-api-v1</code>.
2. Dùng một MongoClient mới chỉ cho canary, xác minh ping và representative find/insert/update đúng scope.
3. Xuất bản version v2 qua secret manager; roll out MongoClient mới.
4. Đảm bảo không có active transactions/cursors từ gen-v1 cần tiếp tục.
5. Đóng gen-v1 pools; kiểm tra reconnect dùng user v2.
6. Disable/drop user v1 theo change policy; kiểm tra v1 không còn auth được.
7. Ghi audit, metrics authentication failures, latency và write concern.

### 18.3. Khi dùng cùng username nhưng đổi password

Chính sách database có thể cho phép nhiều cơ chế/policy password khác nhau, nhưng không tự giả định hai passwords cũ/mới cùng hợp lệ trong giai đoạn overlap. Nếu only single-password, cần phối hợp rotation window + rolling reconnect hoặc identity/certificate strategy khác. Không revoke trước khi có kế hoạch xử lý mọi client.

### 18.4. Rotation không làm mất transactions/cursors

Một MongoDB transaction đang chạy trên session gắn client cũ không thể tùy tiện được chuyển sang MongoClient mới giữa chừng. Cần đợi transaction hoàn tất, deadline và idempotent retry khi lỗi xảy ra. Cursor dài cần giới hạn thời gian; đóng client có thể phá streaming reads.

### 18.5. Tách quyền cập nhật user khỏi quyền ứng dụng

DB account dùng để tạo/drop/rotate users nên là credential vận hành được bảo vệ, không nằm trong cấu hình Order Service. Ứng dụng không cần quyền quản trị user của chính nó. Nếu dùng secret manager dynamic credentials, role creation/revocation do backend integration/service quản lý và phải theo dõi lease.

## 19. Redis: ACL users, TLS và connection reauthentication

Redis có ACL với username/password và command/key patterns ở các phiên bản hỗ trợ; có thể tách <code>order_api_v1</code>, <code>order_api_v2</code> để rotation an toàn. Không mặc định mọi Redis deployment/cluster version có cùng cơ chế ACL, mTLS hoặc permission patterns.

### 19.1. Cấu hình ACL theo nhu cầu

Một user cho cache Order có thể cần <code>GET</code>, <code>SET</code>, <code>DEL</code> trên keys có prefix nghiệp vụ, và nếu dùng Streams có thể cần những lệnh XREAD/XACK riêng. Tránh cấp <code>+@all</code> hoặc access tới mọi keys khi không cần. Một ví dụ **mô tả policy**, không phải command paste vào terminal:

~~~text
principal: order_api_v2
status: enabled
keyPattern: orders:*
allowedCommands: GET, SET, DEL
deniedCommands: FLUSHALL, CONFIG, ACL, KEYS
secret: managed outside app/source control
~~~

Các quy tắc thực tế phải cấu hình bằng cú pháp ACL phù hợp version, có thể cần thêm quyền cho protocol/client behavior. Không đưa password vào CLI arguments/shell history; dùng công cụ quản trị có interactive/masked input hoặc secrets integration.

### 19.2. Lettuce / Spring Data Redis

Với Lettuce Redis client hoặc Spring Data Redis, endpoint, username, password, SSL và pool settings tạo ra connections khi khởi tạo. Thay secret trong một <code>Environment</code> bean không tự thay AUTH của các connections đang mở. Nên tạo client/connection factory generation mới và drain old factory theo lifecycle, hoặc dùng cơ chế reauth được driver/version hỗ trợ đã kiểm thử.

### 19.3. Connection còn sống sau ACL change

Nếu một connection đã AUTH bằng user v1, hiệu lực của đổi ACL/password đối với **session hiện tại** tùy Redis version/cơ chế; không giả định session cũ ngay lập tức bị ngắt hoặc được phép vô hạn. Đảm bảo old connections đóng theo policy và kiểm tra reconnect bằng v1 thất bại sau revoke.

### 19.4. Redis default user và password rotation

Dùng chung <code>default</code> user cho nhiều services làm khó rotate từng workload và giảm khả năng audit. Khi phiên bản hỗ trợ ACL, ưu tiên user riêng với quyền tối thiểu. Với deployment chỉ hỗ trợ một password, có thể cần coordinated restart/maintenance và theo dõi reconnect; không hứa zero downtime tự động.

### 19.5. Redis Streams là một đường thao tác khác

Một consumer đọc Streams có thể đang giữ pending entries trong lúc Redis auth bị thay. Khi reconnect/rotate, phải giữ đúng consumer group semantics, idempotent processing và ACK sau durable handling. Không bỏ pending events hoặc retry ghi destination không điều kiện chỉ vì connection được tái tạo.

## 20. Cassandra: CqlSession, PasswordAuthProvider và lease

Cassandra Java Driver thường tạo một <code>CqlSession</code> lâu dài có pool/metadata/connection lifecycle. Với password authentication ở driver 4.x tương thích:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

CqlSession session = CqlSession.builder()
    .addContactPoint(
        new InetSocketAddress("cassandra.internal.example", 9042))
    .withLocalDatacenter("dc1")
    .withAuthCredentials(username, password)
    .build();
~~~

<code>username</code> và <code>password</code> lấy từ secret provider, không phải hardcode. Ví dụ rút gọn; production cần TLS, truststore, topology discovery, timeouts và role permissions phù hợp deployment. <code>withAuthCredentials</code> thường sử dụng chuỗi trong API; đừng log object/config chứa plaintext.

### 20.1. Tạo CqlSession mới trước khi đóng cũ

Trong rotation A/B:

1. Tạo DB role/user mới với quyền keyspace/table phù hợp.
2. Khởi tạo CqlSession v2 độc lập; buộc thực hiện SELECT/UPDATE canary.
3. Đổi active session generation cho requests mới.
4. Chờ các asynchronous queries/paging streams/batches cũ hoàn tất.
5. Đóng CqlSession v1 theo deadline.
6. Revoke v1; kiểm tra authentication errors, retries và Cassandra coordinator load.

### 20.2. Auth success không đủ bảo đảm consistency

Cassandra role mới có thể SELECT được nhưng không có MODIFY trên bảng timeline hoặc không có quyền cho counter operations/LWT. Canary phải bao phủ representative CQL. Khi các writes gặp timeout lúc rotation, không kết luận không commit; áp idempotent key/version và reconciliation theo workload.

### 20.3. Session reconnect và đổi password

CqlSession/pool có thể reconnect các node khi topology hoặc mạng thay đổi. Nếu credential được giữ từ lúc build session, reconnect có thể tiếp tục dùng password cũ. Vì thế đặt secret value mới vào một bean không có nghĩa mọi reconnect sẽ dùng nó. Tái tạo/drain session hoặc dùng auth provider refresh được chính driver/version hỗ trợ.

### 20.4. Long-running bulk jobs

Một import batch kéo dài nhiều giờ có thể giữ CqlSession cũ ngoài đường HTTP. Rollout pods web không bảo đảm worker cron/job chuyển credential. Rotation inventory phải có tất cả consumers: HTTP app, background worker, scheduled tasks, CDC/ETL, migration tools và admin scripts theo phạm vi.

## 21. Neo4j: Driver, AuthTokens và managed transaction

Với Neo4j Java Driver theo API phổ biến:

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

Driver driver = GraphDatabase.driver(
    "neo4j+s://graph.internal.example:7687",
    AuthTokens.basic(username, password)
);
~~~

Đây là mã minh họa, với username/password từ secret provider. URI <code>neo4j+s://</code> thể hiện TLS certificate verification theo kiểu routing/secure connection hỗ trợ của driver và deployment; phải kiểm tra scheme chính xác cùng certificate trust. Không chuyển sang scheme tắt verification để chữa lỗi certificate.

### 21.1. Driver lifecycle và rotation

Driver dùng connection pooling. Nếu tạo Driver v2 với AuthToken mới, kiểm tra <code>verifyConnectivity()</code> và representative Cypher read/write/transaction theo role trước khi cutover. New requests dùng v2; old transactions/cursors trên v1 phải hoàn tất hoặc được drain theo deadline, rồi <code>driver.close()</code> theo API phù hợp.

### 21.2. Auth token manager tùy driver/version

Các phiên bản Neo4j Java Driver có API hỗ trợ auth token management/refresh trong một số cơ chế. Nếu chọn cơ chế đó, phải kiểm tra docs/API đúng version, semantics token expiry, refresh callback, concurrent requests và connection re-auth. Không mặc định đổi <code>AuthTokens.basic</code> object là đủ cho driver đang chạy hoặc mọi kết nối cũ sẽ đổi identity ngay.

### 21.3. Quản lý session/transaction

Không dùng chung <code>Session</code> không được thiết kế thread-safe giữa requests. Rotation phải đợi transaction scope kết thúc. Với managed transactions có retry trên transient errors, không đặt external non-idempotent side effects như gửi email/Redis INCR trong callback rồi mong Neo4j rollback chúng. Nếu auth failure xảy ra, cần phân loại config issue thay vì retry business command không giới hạn.

### 21.4. Graph privileges

Một user có thể kết nối graph nhưng không được MATCH/CREATE/MERGE các labels/relationships cần thiết. Canary kiểm tra scope đúng, không dùng DBMS admin role cho ứng dụng thông thường. Cần lưu ý multi-database và fine-grained access support theo edition/version.

## 22. DynamoDB và cloud-native auth: ưu tiên workload identity khi có thể

DynamoDB không cần ứng dụng tự quản một “database username/password” kiểu MongoDB. AWS SDK for Java v2 dùng AWS credentials, thường được cấp qua workload identity/IAM role ở nền tảng phù hợp. Tránh hardcode static access key/secret key trong source hay <code>application.yml</code>.

Ví dụ với SDK v2:

~~~java
import software.amazon.awssdk.auth.credentials.DefaultCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;

DynamoDbClient client = DynamoDbClient.builder()
    .region(Region.AP_SOUTHEAST_1)
    .credentialsProvider(
        DefaultCredentialsProvider.create())
    .build();
~~~

Ở runtime cloud phù hợp, default credentials chain có thể tìm credentials từ các nguồn được SDK hỗ trợ. **Cần kiểm soát chain và môi trường thực**: một biến môi trường static key còn sót có thể được ưu tiên ngoài ý muốn so với role của workload. Không giả định mọi context đều lấy đúng IAM role nếu không kiểm tra.

### 22.1. Temporary credentials và expiry

Token/temporary credentials có expiration và phải được refresh trước khi hết hạn. Khi dùng SDK provider được thiết kế để refresh, kiểm tra cấu hình/phiên bản, hệ thống thời gian, network và metrics credential refresh errors. Nếu viết custom provider, phải tránh trả credentials đã hết hạn, xử lý concurrent refresh bằng single-flight và không in token ra log.

### 22.2. IAM authorization là một phần của rotation

Một IAM role thay policy không cần đổi password nhưng có thể làm requests bị <code>AccessDenied</code>. Khi chuyển workload identity v1→v2, phải kiểm chứng quyền trên table, index, Streams, KMS key (nếu dùng), các điều kiện IAM và region. Tránh cấp <code>dynamodb:*</code> chỉ để canary pass.

### 22.3. Khi nào cần Secrets Manager?

Nếu DynamoDB dùng IAM role, có thể **không cần** lưu một password DynamoDB riêng. Secrets Manager vẫn hữu ích cho credentials của external systems, API keys hoặc backend không hỗ trợ identity federation. Không thêm một long-lived AWS static key vào secrets manager rồi dùng nó thay IAM role nếu workload đã có cách cấp short-lived identity tốt hơn.

### 22.4. Cloud roles khác secret versions

Rotation của một IAM-role session/STS token có lifecycle riêng với việc rotate password database. Một cấu hình hỗn hợp có thể cần refresh cả AWS identity (để đọc secret manager) lẫn DB credential (để kết nối MongoDB), và phải giám sát hai nguồn expiry độc lập.

## 23. Dynamic credentials, lease renewal và credential expiry

Một số secret managers hỗ trợ cấp **database credentials tạm thời** với lease/TTL, tạo user theo role policy và tự thu hồi khi lease hết hạn. Mô hình:

~~~text
App authenticates with workload identity
  -> requests DB credential lease L1
  -> receives username/password + lease expiry
  -> creates DB client/session
  -> refreshes/renews before expiry
  -> creates client with L2 (hoặc renew L1, nếu policy hỗ trợ)
  -> drains old client
  -> revokes L1 when safe
~~~

### 23.1. Không nhầm lease renewal với password replacement

- **Renewal:** kéo dài hiệu lực của chính một lease nếu secret manager cho phép.
- **Rotation:** credential/secret version mới, cần auth/cutover tương ứng.
- **Revocation:** kết thúc quyền xác thực trước hoặc khi lease hết hạn.

Một secret lease được gia hạn không nhất thiết cần xây client mới; ngược lại một credential mới không tự được dùng bởi pool cũ. Phải biết cơ chế backend/provider cung cấp.

### 23.2. Thiết kế trước khoảng an toàn

Nếu token hết hạn lúc 12:00, không đợi đúng 12:00 mới refresh. Dùng refresh margin có jitter, kiểm tra <code>expiresAt</code> và deadline để có thời gian tạo client/test/cutover. Tránh hàng nghìn pods gọi manager cùng một giây; dùng jitter và rate limits.

### 23.3. Khi secrets manager mất kết nối

Quyết định theo policy:

- Cached credential còn hợp lệ: có thể tiếp tục công việc hiện tại trong thời gian cho phép, đồng thời alert.
- Credential sắp hết hạn: giảm nhận việc mới nếu không thể refresh, ưu tiên fail predictably.
- Credential đã hết hạn/revoked: không tự fallback về plaintext/default admin secret.
- Lỗi permission denied: cần xử lý IAM/configuration, không retry vô hạn ở tốc độ cao.
- Lỗi transient network: retry có budget/backoff; không block event loop hoặc toàn startup vô hạn.

### 23.4. Clock skew, trust và secret authenticity

Các quyết định TTL/expiry dựa trên đồng hồ hệ thống; node lệch giờ có thể dùng token quá hạn. Đồng bộ thời gian, kiểm tra timestamps, xác minh TLS của secret manager và workload identity metadata, không nhận secret bundle từ endpoint do người dùng tùy ý chỉ định.

## 24. Hot swap client an toàn: lease, refcount và generation

Với rolling deployment, mỗi process thường chỉ có một generation credential và pod cũ được drain. Nhưng một ứng dụng chạy lâu không thể restart trong vòng rotation có thể cần **in-process hot swap**.

### 24.1. Vấn đề race kinh điển

Một cách làm sai:

~~~java
MongoClient old = active.get();
active.set(newClient);
old.close();
~~~

Trong lúc <code>old.close()</code>, một thread khác có thể vừa lấy tham chiếu old và sắp thực hiện query. Đóng client có thể khiến query/cursor/transaction fail. <code>AtomicReference</code> chỉ bảo đảm swap pointer nguyên tử, **không** bảo đảm lifecycle của users đang giữ pointer cũ.

### 24.2. Lease theo generation

~~~text
acquire:
  dưới synchronization/lock:
    chọn active generation
    tăng activeLeaseCount của generation
    trả Lease(client, generationId)

execute:
  dùng client qua Lease trong toàn operation/stream/transaction

release:
  giảm activeLeaseCount đúng một lần
  nếu generation đang DRAINING và count=0:
    đóng pool/client ngoài critical section

promote:
  tạo và validate new client trước
  dưới synchronization/lock:
    ACTIVE old -> DRAINING
    ACTIVE new -> phục vụ new leases
  không cấp thêm new leases cho old

revoke:
  sau khi all pods report old gen unused/closed
  thu hồi credential old tại auth backend
~~~

### 24.3. Java code minh họa lease cho một operation

~~~java
// ClientLease là wrapper do ứng dụng định nghĩa:
// client(), generationId(), close() nhả reference đúng một lần.
try (ClientLease<MongoClient> lease = manager.acquire()) {
    MongoClient client = lease.client();

    // Tạo session/cursor/transaction và hoàn tất trong
    // lifetime của lease, không return lazy Publisher
    // sau khi lease đã bị đóng.
    runOrderLookup(client);
}
~~~

Đây là **mã thiết kế minh họa**, không phải class Java SDK. Với API reactive, phải giữ lease tới khi Publisher phát complete/error/cancel, ví dụ kết hợp resource management của Reactor. Không dùng try-with-resources bao quanh quá trình *tạo* Flux rồi return nó khi subscription thực diễn ra sau đó.

### 24.4. Code hot swap đầy đủ phức tạp hơn tưởng tượng

Một implementation production phải chứng minh:

- Lease acquisition và generation promotion được đồng bộ.
- Reference count không âm, không double-release.
- Không đóng client khi còn leases.
- Mọi đường error/cancel đều release.
- Không cấp new lease cho DRAINING generation.
- New client đã có auth/role/TLS canary pass trước promotion.
- Build new pool có timeout và concurrency limits, tránh connection surge.
- Drain có deadline, theo dõi long-running cursors/jobs.
- Không close client trong critical section nếu close có thể block.
- Nếu close thất bại, có cảnh báo/tái thử và audit.
- Rollback chỉ tới credential còn hợp lệ/được phép.
- Shutdown process đóng mọi generation theo thứ tự phù hợp.

Nếu nhu cầu không bắt buộc hot swap, **rolling restart có kiểm soát thường dễ vận hành và chứng minh hơn**.

## 25. Spring Boot: application config, refresh và lifecycle beans

Spring Boot giúp cấu hình client qua properties và autoconfiguration, nhưng không có một cơ chế mặc định bảo đảm tất cả datasource/NoSQL beans hot reload đồng bộ khi password thay.

### 25.1. Giữ ranh giới secret retrieval trong adapter

Một cấu hình thường chứa các fields:

~~~text
MongoProperties:
  hosts, database, authDatabase
  tlsEnabled, timeouts, secretReference

SecretProvider:
  load(reference) -> versioned credential

MongoClientFactory:
  create(properties, secretMaterial) -> MongoClient

MongoRepositoryAdapter:
  obtain active client lease, execute, release
~~~

Không viết <code>new MongoClient(...)</code> trong từng request hoặc gọi secret manager cho mọi database operation. Client nên có vòng đời phù hợp và secret provider có cache/refresh policy.

### 25.2. Dùng profile và environment đúng mục đích

Một ứng dụng có thể dùng <code>spring.config.import</code> để nạp config tree hoặc cấu hình từ một secrets integration. Nhưng:

- Property binding thường diễn ra lúc startup.
- Một số bean auto-config giữ password trong connection factory tạo một lần.
- <code>@RefreshScope</code> hoặc refresh event của một extension **không tự chứng minh** connection pools cũ đã drain an toàn.
- Secrets manager notification/reload event có thể lặp, trễ hoặc tới sai thứ tự; chỉ promote version mới sau validation.
- Không ghi plaintext values trong <code>application-dev.yml</code> được commit để “test cho nhanh”.

### 25.3. Nếu dùng Kubernetes rolling deployment

Một đường dễ kiểm chứng:

~~~text
External secret manager
  -> sync/provision Kubernetes Secret version v2
  -> rollout new Pod template revision
  -> new pod starts, reads v2, creates clients
  -> readiness checks real DB permission probes
  -> route traffic to new pods
  -> old pods finish/drain
  -> revoke v1 after fleet-wide verification
~~~

Chọn <code>terminationGracePeriodSeconds</code>, readiness/liveness behavior, graceful shutdown và maxUnavailable phù hợp workload. Batch/stream workers cần cơ chế quiesce/checkpoint riêng: không kill job đang commit rồi cho rằng không mất/ghi trùng.

### 25.4. Readiness không nên tự gây side effects

Đừng để mỗi readiness probe ghi một document mới, tăng Redis counter hoặc tạo graph nodes. Dùng read-only probe phù hợp; nếu cần xác minh quyền ghi, làm canary idempotent có kiểm soát trong giai đoạn rollout chứ không phải mỗi vài giây ở health endpoint.

### 25.5. Failure to fetch secret lúc startup

Một pod mới không lấy được secret nên không được chuyển thành Ready trước khi có client hợp lệ. Không fallback về credential default/hardcoded. Nếu pod cũ vẫn healthy trong overlap, deployment có thể giữ traffic trên pod cũ trong thời gian xử lý sự cố; cần alert chứ không âm thầm bỏ qua secret fetch errors.

## 26. Quy tắc logging, metrics, tracing và exception redaction

Thực hành quan trọng không kém secret manager: **một bản debug log có thể làm hỏng toàn bộ thiết kế bảo mật**.

### 26.1. Không bao giờ log credential trực tiếp

Các ví dụ cần tránh:

~~~java
// Không làm những việc này.
logger.info("Mongo URI {}", connectionUriWithPassword);
logger.debug("Redis config: {}", secretMaterial);
logger.error("Auth failed using token=" + accessToken);
meterRegistry.counter("db.auth.failure",
    "password", currentPassword).increment();
~~~

Thay bằng những metadata không nhạy cảm:

~~~java
logger.info(
    "Rotated DB client backend={} version={} generation={}",
    backendName,
    safeVersionId,
    clientGeneration
);

logger.warn(
    "DB authentication failed backend={} credentialVersion={} code={}",
    backendName,
    safeVersionId,
    normalizedErrorCode
);
~~~

Ngay cả <code>versionId</code> có thể là metadata được phân loại; xác nhận security policy trước khi đưa vào logs/metrics. Không log tên/path secret quá chi tiết nếu nó lộ cấu trúc nội bộ.

### 26.2. Allowlist logging tốt hơn blacklist

Không viết một bộ lọc “replace password=...” rồi tin mọi secrets sẽ bị che. Driver hoặc thư viện có thể dùng key khác như <code>token</code>, <code>auth</code>, <code>uri</code>, <code>clientSecret</code>, <code>privateKey</code>. Dùng allowlist các trường được phép log, hạn chế debug-level SDK request/response logs và kiểm tra output thực.

### 26.3. Tracing và propagation

Không đưa Authorization headers, database connection URIs, JWTs, private keys hoặc secret values vào span attributes, baggage hoặc tracing events. Một span có thể được xuất qua nhiều hệ APM; redaction phải áp cả trên instrumentation tự động và custom interceptors.

### 26.4. Metrics labels có cardinality

Không đưa access token, username có hàng triệu biến thể, raw secret path hoặc từng certificate serial number làm label không kiểm soát. Metrics nên có backend, environment, client generation class, result/error category và một tập version metadata nhỏ có thời gian tồn tại giới hạn.

### 26.5. Heap dump, crash report và thread dump

Credential plaintext trong JVM có thể xuất hiện trong heap dumps, diagnostic snapshots hoặc support bundles. Hạn chế ai được tạo/đọc dumps, retention, encryption và kênh chuyển tới support. Không gửi dump production chứa secrets cho công cụ ngoài khi chưa được kiểm duyệt và phê duyệt.

### 26.6. Application actuator/admin endpoints

Spring Boot Actuator có masking/sanitization capabilities nhưng behavior tùy phiên bản/cấu hình. Không công khai <code>env</code>, <code>configprops</code>, heapdump hoặc management endpoints chứa cấu hình cho Internet. Yêu cầu authentication, authorization, network restrictions và kiểm tra key redaction sau khi thay phiên bản thư viện.

## 27. Quản lý secret trong CI/CD và local development

### 27.1. Source control

Repository chỉ chứa secret references, examples với placeholder, policy và metadata không bí mật. Không commit <code>.env</code> chứa prod credential, private key hoặc kubectl output. Nếu một secret đã commit, **xóa khỏi file mới không đủ**: secret có thể còn trong Git history, clones, caches, PR artifacts. Cần rotate/revoke và theo quy trình incident response; rewrite history không thay thế revocation.

### 27.2. Build time và runtime

Không đưa prod secrets vào Docker <code>ARG</code>/<code>ENV</code> tại build khi chúng có thể nằm trong layers/history/caches. Ưu tiên cấp secret khi chạy bằng workload identity/volume/manager. Nếu pipeline cần credential để tải private dependencies, dùng scoped short-lived build secret facility và kiểm soát logs/artifacts.

### 27.3. Test fixtures

Unit tests dùng fake provider trả dữ liệu giả rõ ràng. Integration tests sử dụng DB test users tạm hoặc local testcontainers; test secrets phải có quyền hạn nhỏ, riêng staging và tự thu hồi. Không dùng password production để kiểm tra “đảm bảo gần thực tế”.

### 27.4. Secret scanning

Bổ sung secret scanners vào PR/CI và nơi phù hợp trong image/artifact checks; quản lý false positives và policy phát hiện leaked keys. Scanner là hàng rào bổ trợ, không bảo đảm phát hiện mọi chuỗi được mã hóa/obfuscate hoặc credential chỉ lộ trong logs runtime.

### 27.5. CLI operations

Runbook dùng identity tạm thời và công cụ không hiển thị credentials trong process arguments/shell history khi được hỗ trợ. Khi bắt buộc thao tác thủ công, kiểm soát terminal recording/ticket attachments và thu hồi temporary credential ngay sau change window.

## 28. Observability của rotation: đo trạng thái thực, không chỉ secret version

| Metric/event | Ý nghĩa | Khi nào cảnh báo? |
|---|---|---|
| secretFetchSuccess/Failure | Workload đọc secret được không | Failure liên tiếp, rate vượt SLO |
| secretVersionAge | Phiên secret hiện tại quá cũ? | Lâu hơn rotation policy |
| clientActiveGeneration | Client pool đang dùng version nào | Pod chậm chuyển |
| credentialExpiryTime | Còn bao lâu hết hạn | Nhỏ hơn thời gian refresh/cutover |
| authFailuresByBackend | Login/auth bị từ chối | Spike sau publish/revoke |
| rolePermissionFailures | Auth được nhưng thiếu quyền | Canary/traffic fail |
| oldGenerationActiveLeases | Work cũ còn giữ pool | Không giảm trước revoke deadline |
| oldCredentialLoginAttempts | Ai vẫn dùng credential cũ | Có attempts sau revoke |
| newClientCreateLatency | Thời gian init pool/session | Tăng đột biến; capacity |
| secretManagerLatency/Throttling | Secret manager có nghẽn | Refresh storm/outage |
| backendConnectionPoolAcquisition | Pool có cạn slots không | Outage khi cutover |
| requestErrorRate/p95/p99 | Impact user-facing | Vượt error/latency budget |
| outbox/batchWorkerLag | Jobs nền có kẹt không | Work cũ giữ credential |
| TLSHandshakeFailures | Truststore/cert chain lỗi | CA/server cert rollover |
| certificateDaysToExpiry | TLS/mTLS cert sắp hết hạn | Chưa gia hạn đúng lịch |
| auditOldRevokeComplete | Credential cũ đã bị vô hiệu | Quá overlap deadline |

### 28.1. Phân biệt authentication và authorization failures

- **Authentication failure:** user/password/token/cert sai, hết hiệu lực, hoặc không thể xác minh.
- **Authorization failure:** đã xác thực nhưng role/ACL/IAM không cho thực hiện operation.
- **TLS handshake failure:** thường liên quan trust/certificate/protocol/hostname; không nên tự đổi password để chữa.
- **Network timeout:** chưa chắc auth đã diễn ra; cần phân loại riêng.

Nếu hệ chỉ gom tất cả thành <code>DatabaseUnavailable</code>, rotation có thể bị điều tra sai hướng và retry storm.

### 28.2. Không dùng secret plaintext để chứng minh version

Thay vì log mật khẩu, dùng version ID từ secret manager hoặc deployment revision. Nếu backend không có version ID, có thể dùng opaque internal generation identifier; không xuất hash của password như một “version” công khai vì có thể làm lộ thông tin/cho phép offline guessing đối với secret yếu.

### 28.3. Inventory tất cả consumers

Không chỉ HTTP pods. Danh sách cần bao gồm:

- API services, scheduled/cron jobs và batch workers.
- Stream/CDC connectors, migration tools và admin scripts.
- Third-party integration/BI/report tools được phép.
- Sidecars, health probes hoặc background reindex jobs.
- Disaster recovery/staging standby nếu dùng credential production có chủ đích.
- Automation tạo backups hoặc restores.
- Systems dùng certificate truststore được đổi.

Một credential cũ còn tồn tại vì một scheduled job chạy mỗi tháng có thể bị bỏ sót trong canary 30 phút.

## 29. Runbook bình thường: rotate credential trong production

### Trước change window

1. Xác minh inventory clients, DB principals, secret references, owners và environment.
2. Kiểm tra mức quyền của principal mới tương đương least-privilege cũ.
3. Xác nhận secret manager, IAM workload identities, TLS/CA và audit hoạt động.
4. Chọn overlap window, rollback deadline và rotation completion criteria.
5. Ghi trạng thái baseline: auth errors, p95/p99, active pools, batch backlog.
6. Chuẩn bị canary, read/write smoke tests và phương án roll back **trước revoke**.
7. Kiểm tra giới hạn connection surge khi pod mới và pod cũ cùng tồn tại.
8. Bảo đảm các long-running transactions/batch jobs có drain/checkpoint policy.

### Trong change window

1. Provision new DB principal/credential hoặc cert/token.
2. Kiểm tra riêng credential mới với scope/quyền đại diện.
3. Publish secret version mới, không log plaintext.
4. Roll out canary và theo dõi auth + business operations.
5. Mở rộng rollout từng nhóm, kiểm soát concurrency.
6. Drain sessions/jobs dùng old generation.
7. So inventory và telemetry bảo đảm không còn consumers cũ.
8. Thu hồi old principal/credential theo phê duyệt.
9. Theo dõi reconnect failures sau revoke và verify old credential không còn dùng được.

### Sau change window

1. Ghi audit: version IDs, timestamps, users/workloads, change ticket, kết quả.
2. Xóa tài liệu tạm/credentials tạm theo retention policy.
3. Kiểm tra lỗi ở jobs chạy theo lịch và ở replica/standby.
4. Theo dõi lease expiry, pool authentication và user-facing SLO trong một khoảng quan sát phù hợp.
5. Điều tra nếu old credential login attempts còn xuất hiện.
6. Đánh dấu rotation complete khi có **bằng chứng chuyển đổi và thu hồi**.
7. Cập nhật runbook/automations nếu cần.

### 29.1. Rollback checkpoint quan trọng nhất

Trước revoke old principal, rollback có thể đơn giản hơn: trỏ current alias về v1 và restart/reload workloads theo policy. Sau revoke, v1 không được coi là một fallback hợp lệ nữa, đặc biệt nếu compromised. Thay vì tự khôi phục credential bị lộ, triển khai sửa-forward/new identity hoặc chạy quy trình incident recovery được cấp quyền.

## 30. Emergency rotation khi nghi lộ credential

Khi nghi bị đánh cắp, ưu tiên **containment và thu hồi** hơn mục tiêu zero downtime tuyệt đối. Một kế hoạch:

~~~text
Detect possible compromise
  -> Scope impacted credential/principal
  -> Limit privileges / isolate suspected workload
  -> Provision replacement via secure channel
  -> Cut over critical services quickly
  -> Revoke compromised credential
  -> Verify old auth denied
  -> Audit DB access and data exposure
  -> Reconcile business mutations during the incident
  -> Rotate dependent secrets if necessary
~~~

### 30.1. Đừng bật lại password bị lộ chỉ để “hết lỗi”

Trong routine rotation, rollback trước revoke có thể là lựa chọn chấp nhận được. Trong suspected compromise, tái cấp quyền cho credential cũ có thể cho attacker quyền truy cập tiếp. Quyết định ưu tiên security và availability phải do incident owner thực hiện theo threat model, có thể chấp nhận giảm chức năng tạm thời.

### 30.2. Revocation không luôn cắt mọi session ngay

Một số hệ có session/connection đã xác thực và xử lý chính sách revoke khác nhau. Ngoài disable user/token, có thể cần:

- Chủ động đóng sessions/connections cũ.
- Chặn network path hoặc cô lập host/pod.
- Revoke certificate và thực thi PKI mechanism có hỗ trợ.
- Kiểm tra audit của DB/IdP xem còn operations từ principal cũ không.
- Xử lý long-lived tokens/sessions ở tất cả regions/clusters.

Không tuyên bố incident được containment chỉ vì một API secret manager báo “rotated”.

### 30.3. Đối soát dữ liệu sau sự cố

Nếu credential cũ có thể bị dùng để sửa/xóa dữ liệu, rotation chỉ ngăn truy cập tương lai, **không khôi phục những thay đổi đã xảy ra**. Phải kiểm tra DB audit logs, change streams/event logs, snapshots, backup integrity và những business records ảnh hưởng. Với cross-store projections, có thể cần rebuild từ source-of-truth đã xác minh.

## 31. Lỗi thường gặp trong rotation và cách phản ứng

| Hiện tượng | Giả thuyết cần kiểm tra | Xử lý |
|---|---|---|
| New pods báo auth failed | Wrong version, username, authSource, role | Kiểm tra secret bundle và DB user (không log password) |
| TLS handshake fail | CA/truststore/SAN sai | Xác minh chain/hostname, không tắt verify |
| Canary ping OK, writes fail | Authorization thiếu quyền | Kiểm tra representative operation/role |
| Old pods vẫn healthy | Pools cũ tiếp tục sống | Quan sát generation/lease và reconnect probes |
| Autoscale pods mới fail | Old secret vẫn trong env/template | Refresh rollout/secret version source |
| Background job fail sau revoke | Job không nằm inventory | Drain/restart worker với new secret |
| Secret manager fetch throttled | Refresh stampede | Cache TTL, jitter, single-flight |
| Application OOM khi swap | Double pool surge, long cursors | Bounded parallel init/drain, memory budget |
| Auth errors tăng sau revoke | Consumers cũ còn kết nối/reconnect | Xác định workloads từ logs và fix forward |
| Credential mới bị invalid sau timeout | DB user chưa được tạo/propagate | Verify backend state before publish |
| Read success nhưng wrong data | Nhầm tenant/DB/cluster | Check trusted endpoint/config/authorization |
| Retry storm sau auth failure | Lỗi auth bị coi transient | Fail fast/config refresh, bounded retries |
| Mất records trong batch khi restart | Checkpoint trước durable write | Idempotent replay/reconciliation |
| Pool generation không drain | Leaked leases/long tasks | Trace owners, apply deadlines |
| Secret value nằm trong log | Redaction thiếu, debug SDK | Incident response, revoke, fix logging |
| Rollback về v1 sau revoke thất bại | Old credential không còn hợp lệ | New credential/forward fix, không rely old |

### 31.1. Authentication errors không nên retry như temporary query failure

Nếu user/password sai, lặp query nhanh không làm credential trở nên đúng. Nên trigger secret refresh/metadata validation có kiểm soát, hạn chế attempts, cảnh báo và trả lỗi rõ. Nếu sau rotate quyền bị thu hồi, blind retry có thể còn làm backend bị lock account theo policy.

### 31.2. Secret manager availability không nên phụ thuộc vòng tròn

Tránh một kiến trúc trong đó app phải vào DB để lấy credential đọc secret manager, nhưng secret manager lại cần chính DB đó để cấp quyền cho app. Bootstrap trust phải có nguồn độc lập, recovery path và test khi một thành phần không sẵn sàng.

## 32. Case study: đổi credential MongoDB cho Order Service nhiều pod

**Bối cảnh:** Hệ Order Service Java/Spring Boot có 12 HTTP pods, 4 background workers và 2 scheduled jobs. MongoDB là source-of-truth, Redis làm cache, Cassandra giữ timeline, Neo4j giữ quan hệ graph. Mỗi backend có identity/secret riêng. Nhóm vận hành muốn rotate MongoDB password vì credential sắp hết hạn, đồng thời không làm gián đoạn API đọc/ghi đơn hàng.

### 32.1. Kiến trúc ban đầu

~~~mermaid
flowchart TD
    S["Secret manager Mongo credential v17"] --> A["12 HTTP pods gen-41"]
    S --> W["4 workers gen-41"]
    S --> J["2 scheduled jobs gen-41"]
    A --> M["MongoDB cluster"]
    W --> M
    J --> M
    M --> O["Durable outbox"]
    O --> R["Redis / Cassandra / Neo4j projectors"]
~~~

Giả định:

- MongoDB user <code>order-api-A</code> có quyền thích hợp trong database <code>orders</code>.
- Credential được cấp qua secret manager, không trong source/image.
- Workloads có readiness và graceful shutdown.
- Các writes có stable orderId/version/idempotency policy theo module data persistence.
- MongoDB supports additional user <code>order-api-B</code> với quyền tương đương tối thiểu.
- Traffic/users không cần nhận biết thay đổi principal.
- Scheduled jobs được inventory, không bỏ sót khi rollout.

### 32.2. Các mốc chuyển đổi

| Mốc | Sự kiện | Bằng chứng/điều kiện |
|---|---|---|
| T0 | Thu baseline | 12 pods + 4 workers + 2 jobs đang v17 |
| T1 | Tạo user B | Role/database scope match, audit OK |
| T2 | Canary v18 với B | TLS, auth, find/update và transaction probe PASS |
| T3 | Publish secret v18 | Metadata version, không log plaintext |
| T4 | Rollout 1 HTTP pod | Readiness + p99 + auth failures ổn |
| T5 | Rollout 11 pods còn lại | Generation v18 trên toàn HTTP fleet |
| T6 | Rollout 4 workers và 2 scheduled jobs | Không còn job phụ thuộc v17 |
| T7 | Drain old connections | Old gen active leases = 0, pool closed |
| T8 | Revoke user A | Fresh A reconnect bị từ chối |
| T9 | Verify hậu cutover | Không auth storm, metrics/SLO ổn, audit complete |

### 32.3. Pod mới báo Ready nhưng query thực tế lỗi

Tại T4, giả sử pod mới có health check chỉ trả <code>status=UP</code> mà chưa mở kết nối MongoDB. Traffic chuyển sang pod và thao tác UPDATE thất bại vì user B chỉ có read permission.

**Phân tích:** readiness không thực hiện representative permission probe. Lỗi không phải secret version “chưa propagated” nếu client xác thực được nhưng không có quyền ghi. Đừng retry UPDATE liên tục hoặc cấp role admin cho B.

**Khắc phục:** dừng rollout, giữ A còn hợp lệ, sửa role B theo least privilege, tạo lại canary, kiểm thử read/write và xác minh cả transactions. Chỉ sau đó tiếp tục T5.

### 32.4. Một worker cũ nằm ngoài HTTP rollout

Tới T5, dashboard HTTP cho biết 100% pods v18, nhưng scheduled job <code>daily-order-reconciliation</code> chỉ chạy vào 02:00 và vẫn dùng v17. Nếu revoke A ngay lúc này, job ngày hôm sau sẽ fail authentication.

**Nguyên nhân:** inventory chỉ nhìn Deployments HTTP, không nhìn CronJobs/standalone workers. **Giải pháp:** tracking theo workload class/identity/version; require ack của scheduled consumers hoặc chủ động rollout và chạy một smoke execution an toàn trước T8.

### 32.5. Long-running batch đang giữ session cũ

Một worker import 50.000 Orders bằng MongoDB client gen-41, mỗi batch chạy nhiều minutes. Khi T6 bắt đầu, không thể chỉ đóng client cũ ngay sau publish v18.

Một drain an toàn:

~~~text
new jobs:
  use client generation v18

existing gen-v17 job:
  finish current atomic unit
  checkpoint durable progress
  release old connection/session
  resume next unit with v18

after all workers:
  old lease count -> 0
  close old clients
~~~

Nếu một operation bị timeout khi phải đóng cưỡng bức, readback và idempotent retry phải xử lý **unknown outcome**; không tạo Order ID mới vì rotation làm mất response.

### 32.6. Nếu secret manager down lúc T4

- Các pods cũ đang chạy và còn credential A hợp lệ tiếp tục theo policy.
- Pod canary mới không lấy được v18: không Ready, rollout pause.
- Retry secret manager có rate limit/backoff, không lặp nhanh vô hạn.
- Không fallback vào password hardcoded hoặc secret của staging.
- Không revoke A trong lúc phần lớn fleet chưa có v18.
- Khi manager phục hồi, validate v18 rồi resume rollout.

Đây là routine rotation. Nếu A đã bị compromise, incident commander có thể chọn revoke ngay dù availability tạm giảm; quy trình security incident khác với routine change.

### 32.7. Kết quả mong đợi

Một báo cáo cuối change window có thể nêu:

~~~text
Rotation change: rot-mongo-orders-2026-11-29
Affected workloads: 18/18
New credential version: v18
New generation active: all listed workloads
Read/write probes: PASS
Old generation leases: 0
Old MongoDB user A: REVOKED
New MongoDB user B: ACTIVE
Fresh login using A: REJECTED
TLS verification: ENABLED
Auth error increase after revoke: 0 within observation window
Batch/outbox reconciliation: PASS
Rollback to A: NOT ALLOWED after revoke
Status: COMPLETED
~~~

Các giá trị minh họa phải được xác minh bằng metrics/audit thực trong lab. “18/18” là inventory đã định, không thể tự kết luận từ 12 HTTP pods; nếu có app mới hoặc cron chưa kiểm kê, phải cập nhật denominator.

### 32.8. Vì sao cần giữ Redis/Cassandra/Neo4j tách riêng?

Nếu chỉ rotate MongoDB user A→B, không có lý do mặc định thay mọi secrets của Redis/Cassandra/Neo4j cùng lúc. Thay đồng loạt tăng blast radius và khó xác định lỗi. Tuy nhiên nếu nghi credential chung hay host/workload identity bị xâm phạm, phạm vi incident có thể bao gồm các backend liên quan; phải theo threat model và evidence.

## 33. Kiểm thử: chứng minh rotation hoạt động thay vì chỉ “config đã đổi”

### 33.1. Mức độ test

| Cấp độ | Kiểm tra | Chưa chứng minh |
|---|---|---|
| Unit | SecretProvider, bundle validation, version compare | Driver auth thật |
| Integration | MongoDB/Redis/Cassandra/Neo4j client với users A/B | Tải production, 20 pods |
| Component | Client generation swap/drain, cancellation | IAM/secret manager propagation thật |
| Deployment/staging | Kubernetes sync/rolling rollout, readiness, LB | Mọi tình huống production |
| Soak/load | Pool surge, long cursors, auth error spikes | Mọi failure mode hiếm |
| Incident drill | Revocation khẩn, recovery, audit | Không còn attacker trong hệ |
| Security review | Quyền tối thiểu, no secret leak, TLS | Không có bug ứng dụng khác |

### 33.2. Unit tests của secret provider

- Missing reference → fail closed, không dùng giá trị giả/default.
- Secret bundle có username từ v1 và password từ v2 → reject.
- Version cũ đến sau v2 notification → không tự downgrade.
- Hai refresh calls cùng lúc → single-flight/bounded requests.
- Secret manager trả HTTP transient error → retry có budget.
- Permission denied của manager → alert/config issue, không retry storm.
- <code>expiresAt</code> gần hạn → refresh trước hạn có safety margin.
- Secret material không bị đưa vào <code>toString</code>/JSON/log theo policy.
- Repeated refresh cùng version → không tạo pool mới không cần thiết.
- Auth scope và secret reference không do HTTP user tự chọn.

### 33.3. Integration tests trên MongoDB user A/B

1. Tạo test users A và B với least privilege trên test database.
2. Tạo MongoClient A, xác nhận read/write canary hợp lệ.
3. Tạo MongoClient B trước khi revoke A, xác nhận quyền tương đương.
4. Có request dài dùng A và request mới dùng B đồng thời.
5. Promote B, đảm bảo không cấp lease mới cho A.
6. Đợi/drain A; verify tất cả transactions/reads A hoàn tất theo policy.
7. Revoke A.
8. Tạo **new connection** dùng A và xác nhận authentication bị từ chối.
9. Reconnect B và kiểm tra read/write vẫn pass.
10. Đảm bảo không có lost/double business mutations khi client chuyển.

Chạy test với TLS hostname verification; không tắt security để dễ dựng môi trường. Với self-managed database, test user administration cần quyền riêng và môi trường cô lập, không chạy create/drop users bừa trên production.

### 33.4. Redis và Cassandra scenarios

**Redis:** hai ACL users có command/key patterns tương đương; rotate connections; xác minh <code>GET/SET</code> đúng namespace, lệnh quản trị bị từ chối, Redis Streams pending entries không bị mất khi consumer restart.

**Cassandra:** hai roles có SELECT/MODIFY đúng keyspaces; xây hai CqlSessions với TLS; test paging và write timeout giữa cutover; bảo đảm stale worker không retry một non-idempotent counter update bừa bãi.

### 33.5. Neo4j và graph permissions

Tạo hai users/roles test; xây two Driver generations; thực hiện MATCH/MERGE với unique constraints và transaction scope. Đóng old Driver sau khi records/cursors được consume; canary phải xác nhận graph mutation được phép, không chỉ <code>verifyConnectivity()</code> pass.

### 33.6. Kubernetes rotation tests

- Secret qua env: đổi Secret rồi xác minh process cũ **không** tự đổi credential; rolling restart cập nhật.
- Secret qua projected volume: kiểm tra propagation lag, watcher event, atomic bundle, config reload và client reconstruction.
- Có stale pod chưa được update: không revoke A sớm.
- Pod mới startup thất bại: rollout không mất các pods healthy cũ theo policy.
- Secret store outage và kubelet/cache lag: alert, no unsafe fallback.
- Pod bị OOM lúc double pool init: capacity controls/drain working.
- Autoscale giữa rotation: pod mới phải lấy v2, không nhận old template.
- Long-running CronJob: version inventory và resume sau rotation.

### 33.7. Fault injection

| Tình huống | Bằng chứng cần đạt |
|---|---|
| Secret v2 sai password | Canary fail, chưa revoke v1 |
| Secret v2 thiếu quyền update | Rollout dừng, không cấp admin tùy tiện |
| Server cert đổi CA trước client | TLS fail được phát hiện và xử lý trust rollover |
| Old client chưa drain | Revoke gate chặn hoặc có explicit incident override |
| Client bị cancel giữa query | Lease release, không close sai generation |
| Commit write rồi mất response | Idempotent retry/readback; không double effect |
| Redis ACL v1 revoked | New login v1 fail, v2 still works |
| Cassandra pool reconnect | Dùng credential đúng version sau promote |
| Neo4j transaction đang chạy | Không đóng driver trước scope theo policy |
| Secret manager rate limited | Refresh bounded/jitter, không storm |
| Two rotation events đảo thứ tự | Version mới không bị downgrade |
| Rollback sau v1 revoke | Fail predictably/forward fix, không reuse compromised |
| Tracing bật debug | Không xuất password/token/URI private |
| Pod clock drift lớn | Alert token expiry/clock issue |

### 33.8. Test secret leak riêng

Dùng credential giả có mẫu nhận diện duy nhất trong môi trường test, thực hiện startup/auth failure/rotation/timeout, rồi **quét chính test logs/traces/artifacts** để bảo đảm mẫu đó không xuất hiện. Không làm test này bằng credential thật. Dùng secret scanner cho source/CI và kiểm tra các management endpoints có được bảo vệ/sanitized.

### 33.9. Test zero-downtime đúng nghĩa

Một smoke test 3 requests không đủ. Với lưu lượng đọc/ghi đều và nhiều connections:

- Theo dõi HTTP 5xx, latency p95/p99 và backend auth errors trong cả quá trình.
- Đo active generations/leases và pool connection surge.
- Ghi tính đúng dữ liệu theo business IDs, không chỉ số request thành công.
- Nếu có single-password backend không hỗ trợ overlap, test maintenance/failure budget thực tế, không tuyên bố zero downtime.
- Khi process restart đột ngột, đảm bảo batch/stream checkpoints không làm mất hoặc nhân đôi records.
- Chỉ đặt nhãn PASS khi phù hợp SLO đã được định trước.

## 34. Bài thực hành: xoay vòng credential an toàn cho một Java NoSQL service

**Mục tiêu:** xây một Java service nhỏ dùng MongoDB hoặc backend NoSQL khác, nhận credential qua secret provider, rotate sang phiên bản mới với bằng chứng xác thực, phân quyền, drain và thu hồi phiên bản cũ. Không dùng credential production hoặc mở quyền admin trong bài lab.

### Phần A — Định nghĩa hai loại cấu hình

~~~text
Non-secret configuration:
  backend type, host/port, database
  tlsEnabled, truststore reference
  connectTimeout, poolSize
  secretReference

Secret material (separate, protected):
  versionId, principal/username
  password/token/certificate reference
  expiresAt (if any)
~~~

Yêu cầu: không plaintext trong source/image/CI logs; workload chỉ được đọc secret reference của chính nó; tất cả kết nối dùng TLS verification; không cho HTTP caller chỉ định secretRef hoặc DB host tùy ý.

### Phần B — SecretProvider giả lập có version

~~~java
import java.time.Instant;

public interface VersionedSecretSource {
    SecretMaterial load(String reference);
    String activeVersion(String reference);
}

public record RotationEvent(
    String secretReference,
    String newVersionId,
    Instant publishedAt
) {}
~~~

Tạo test secret v1/v2 với dữ liệu **giả**. Test refresh notification v2 tới trước v1; client không được downgrade về bản cũ. RotationEvent chỉ chứa metadata, không chứa password/token. Secret bundle thiếu username/password phải bị reject, không ghép v1/v2 tùy ý.

### Phần C — Chọn chiến lược client lifecycle

**Rolling deployment:** pod mới lấy v2 khi startup, tạo client mới và pass readiness trước khi pod cũ được drain.

**In-process hot swap:** GenerationManager dùng lease/refcount để chặn đóng client còn users. Chứng minh những state transitions:

~~~text
gen-v1: ACTIVE -> DRAINING -> CLOSED
gen-v2: CREATED -> VALIDATED -> ACTIVE

Invalid:
  CREATED -> ACTIVE without auth/role probe
  DRAINING -> CLOSED while activeLeases > 0
  ACTIVE(v2) -> ACTIVE(v1) after v1 revoked
~~~

### Phần D — Canary đúng quyền

1. User A đọc và ghi một record test với stable ID.
2. Tạo user B có quyền **tối thiểu tương đương** A.
3. Kết nối bằng B qua TLS, xác minh read.
4. B thực hiện idempotent update trong phạm vi cho phép.
5. Thử một admin operation không được cấp quyền, phải bị từ chối.
6. Phân biệt auth failure, authorization failure và TLS handshake failure.
7. Không log secret object hoặc connection string trong test.

### Phần E — Rotation A→B

~~~text
T1: Tạo credential B; A vẫn hợp lệ.
T2: Build & validate client generation B.
T3: Publish v2; new work dùng B.
T4: Giữ một long-running operation trên A.
T5: Operation A hoàn tất, lease count về 0.
T6: Close A client/connection pool.
T7: Revoke user A.
T8: Fresh login A fail; login/read/write B pass.
~~~

Đo <code>activeGeneration</code>, <code>oldLeaseCount</code>, <code>secretRefreshAge</code>, <code>authenticationFailures</code> và DB client pool metrics. Sau revoke A, rollback về mật khẩu A không còn là phương án hợp lệ.

### Phần F — Failure injection

| Fault | Kết quả cần chứng minh |
|---|---|
| v2 password sai | Canary FAIL, không promote |
| v2 thiếu quyền write | Canary FAIL; không cấp admin |
| Secret manager down | Không hardcoded fallback; valid v1 theo policy |
| Secret bundle chưa đầy đủ | Reject trước client creation |
| Hai version notifications đến trái thứ tự | Không downgrade |
| Old operation chưa hoàn tất | Drain gate chặn close sớm |
| App cancel giữa write | Không coi cancel là rollback; idempotency |
| DB revoke A trước cutover | Auth failure báo rõ, incident recovery |
| Too many new pools | Có concurrency/capacity limits |
| Certificate server ký CA lạ | TLS FAIL, không tắt verify |
| Password xuất hiện trong log/traces | Test FAIL, sửa redaction |
| Pod crash giữa batch | Replay theo stable operation ID |
| Worker cron chưa rotate | Revoke gate phát hiện |
| Manager trả token quá hạn | Không tạo client với token invalid |

### Phần G — So sánh hai kênh cấp secret

- **Env + rolling restart:** triển khai đơn giản, nhưng update env Secret không thay process hiện tại; cần Deployment rollout.
- **Volume/external manager + hot swap:** refresh linh hoạt, nhưng cần đồng bộ username/password version, client reconstruction, drain và kiểm soát race.

Lựa chọn một cách và giải thích trade-off theo workload: HTTP request ngắn, streaming cursor, transaction dài hoặc batch worker.

### Phần H — Tiêu chí nghiệm thu

| Hạng mục | Bằng chứng |
|---|---|
| Secret placement | Không plaintext trong source/config được commit |
| Workload identity | Chỉ principal phù hợp lấy được secret |
| Least privilege | Read/write cần thiết pass, admin action fail |
| Transport | TLS certificate + hostname verification |
| Versioned bundle | User/password/key cùng version |
| Safe cutover | B đã được xác minh trước khi A revoked |
| Client lifecycle | Lease/drain, old pools closed |
| Expiry/failure | Retry/timeout/fail-closed có policy |
| Zero exposure | Logs/traces/artifacts không chứa test secret |
| Recovery | Routine rollback trước revoke, forward fix sau |
| Data safety | Không mất/nhân writes khi reconnect |
| Observability | Version/old usage/auth failures/expiry |
| Audit | Change owner, timestamps, proof references |
| Final revoke | Fresh authentication A thất bại |

**Đạt** khi dịch vụ tiếp tục chạy theo availability target đã định, new credential được xác minh trên read/write thật, old client không nhận work mới, old credential đã revoked và mọi lỗi được phân loại/quan sát, không có plaintext secret xuất hiện ở những artifact được kiểm tra.

## 35. Anti-pattern trong quản lý credential

| Anti-pattern | Rủi ro | Cách sửa |
|---|---|---|
| Password trong application.yml đã commit | Git history leak | Secret reference + runtime injection |
| Secrets trong Docker ARG/ENV build-time | Image layers/history | Runtime delivery |
| Logging connection URI có password | Credential leak qua logs/APM | Driver auth API, redaction |
| Dùng DB admin cho app | Privilege escalation | Least-privilege principal |
| Một user dùng chung mọi services | Blast radius lớn | User theo workload/environment |
| Dùng cùng secret cho dev và prod | Dev compromise lan sang prod | Identity tách riêng |
| Kubernetes Secret Base64 coi là encryption | Thiếu confidentiality | RBAC + encryption at rest |
| Update env Secret và nghĩ process tự đổi | Pods vẫn dùng v1 | Rolling restart |
| Update volume file và nghĩ pool tự đổi | Old auth còn trong pool | Explicit client rebuild/drain |
| Revoke old password trước rollout | Reconnect outage | Overlap A/B |
| Secret alias mới là rotation đã xong | Pod/CronJob còn bản cũ | Fleet version inventory |
| Close client cũ ngay sau pointer swap | In-flight operations fail | Lease/refcount/draining |
| Để user cũ vô thời hạn | Attack window dài | Overlap deadline |
| Rollback về compromised password | Compromise tiếp tục | Forward fix/incident policy |
| Cấp admin khi canary thiếu quyền | Quyền rộng ngoài cần thiết | Fix minimal role |
| Ping pass nên coi permissions đầy đủ | Writes vẫn fail | Representative read/write probes |
| Tắt TLS hostname verify | MITM/wrong server | Fix CA/SAN/truststore |
| Cert server mới nhưng truststore cũ | TLS outage | CA rollover có overlap |
| Log SecretMaterial hoặc dump config | Lộ secret/metadata | No secret object logging |
| Chỉ blacklist từ khóa password | Token/URI/private key vẫn lộ | Allowlist logs, leak tests |
| Secret token làm metric label | Credential leak/cardinality | Safe metadata |
| Secret cache không TTL | Không bắt được rotation/expiry | Version refresh policy |
| Pods refresh cùng một giây | Secret manager thundering herd | Jitter/single-flight |
| Retry auth lỗi vô hạn | Lockout/retry storm | Fail fast + alert |
| Secret manager outage -> hardcoded fallback | Bypass security | Fail closed |
| Bỏ quên CronJob/CDC worker | Old user vẫn được dùng | Consumer inventory |
| Chỉ đo HTTP error rate | Background jobs ngừng | End-to-end metrics |
| Không thử reconnect bằng old user sau revoke | Không có bằng chứng revoke | Fresh auth-negative test |
| Chỉ remove leaked secret khỏi Git hiện tại | Old value còn history/clones | Revoke/rotate + incident |
| IAM role đọc tất cả secrets | Blast radius | Scoped secret access |
| Heapdump production đưa vào ticket | Plaintext ở memory | Protect dumps/support bundles |
| Retry write sau cancel không idempotent | Double mutation | Stable operation IDs |
| Secret ref nhận trực tiếp từ HTTP input | Cross-tenant/SSRF | Trusted config |
| Chỉ đo secret manager version | Không biết active pool gen | Client-generation telemetry |
| Token lease renewed nên pool tự re-auth | Session lifecycle bị bỏ qua | Driver-specific verification |

### 35.1. Checklist trước khi thu hồi credential cũ

1. New secret đã được tạo và kiểm tra đúng quyền?
2. TLS certificate/hostname verification đã pass?
3. Tất cả workloads gồm pods, workers, CronJobs đã được inventory?
4. Các workloads đã báo client generation mới?
5. Old-generation active leases đã về 0 hoặc được xử lý?
6. Read/write/transaction probes đại diện pass?
7. Auth/authorization error rate và p99 ổn?
8. Connection surge, memory và secret manager rate trong giới hạn?
9. Old credential auth attempts đã giảm theo kỳ vọng?
10. Long-running jobs đã drain/checkpoint?
11. Rollback gate và incident exceptions được ghi rõ?
12. Revoke được authorized/approved?
13. Fresh auth bằng old credential thất bại?
14. Logs/traces/audit không chứa plaintext?
15. Có cần reconciliation business records sau rollout?

Nếu chưa có bằng chứng, routine rotation chưa thể gọi hoàn thành. Trong emergency compromise, security incident owner có thể ưu tiên revoke sớm và chấp nhận availability trade-off đã ghi trong incident report.

## 36. Câu hỏi tự đánh giá

1. Secret khác credential và workload identity ở điểm nào?
2. Authentication và authorization khác nhau thế nào?
3. Vì sao không cho HTTP caller truyền secret reference tùy ý?
4. Password trong private Git repository có nguy hiểm không?
5. Xóa một password khỏi file hiện tại có xóa nó khỏi Git history không?
6. Build-time Docker ARG có thể làm lộ credential thế nào?
7. Biến môi trường có phải kênh secret bảo mật tuyệt đối không?
8. Kubernetes Secret cập nhật có đổi env var của JVM đang chạy không?
9. File Secret volume thay đổi thì MongoClient tự dùng credential mới không?
10. Base64 trong Kubernetes Secret có phải encryption không?
11. TLS và encryption at rest giải quyết rủi ro khác nhau thế nào?
12. Vì sao TLS hostname verification quan trọng?
13. <code>trustAll</code> có làm rotation “dễ hơn” nhưng kém an toàn ra sao?
14. mTLS khác server-authenticated TLS ở điểm nào?
15. Vì sao CA rotation thường cần giai đoạn trust overlap?
16. Secret manager ACL và DB role có thay thế nhau không?
17. Vì sao API service không nên dùng MongoDB admin user?
18. Một principal có thể ping thành công nhưng fail update vì sao?
19. Secret provider cache cần TTL/refresh và giới hạn nào?
20. Vì sao Java <code>String</code> làm khó việc chủ động xóa plaintext?
21. Logs/tracing có thể vô tình làm lộ secret qua trường nào?
22. Vì sao allowlist log fields tốt hơn chỉ lọc từ khóa password?
23. Secret version ID được dùng làm telemetry an toàn thế nào?
24. Khi nào credential rotation thực sự hoàn tất?
25. Vì sao A/B principal overlap thường an toàn hơn đổi password cùng user in-place?
26. Các bước prepare–validate–publish–cutover–drain–revoke là gì?
27. Giai đoạn overlap tăng những rủi ro gì?
28. Có thể rollback về v1 sau khi v1 đã revoked không?
29. Với credential nghi compromised, có nên khôi phục v1 để tránh outage không?
30. Vì sao ping-only readiness không đủ xác minh role?
31. Đóng old client ngay sau AtomicReference swap có race gì?
32. Lease/refcount giải quyết vấn đề lifecycle nào?
33. Reactive Publisher lazy cần giữ client lease tới lúc nào?
34. Vì sao long-running transaction có thể trì hoãn revoke?
35. MongoDB SCRAM và x.509 credentials khác nhau ở vòng đời nào?
36. Vì sao MongoDB auth success chưa đồng nghĩa quyền ghi collection?
37. Redis ACL key patterns giúp giới hạn blast radius ra sao?
38. Redis connections đang sống sau ACL revoke cần được kiểm tra như thế nào?
39. Cassandra CqlSession có thể reconnect bằng secret cũ không?
40. Neo4j Driver dùng AuthTokens tại startup có tự đổi mọi sessions không?
41. DynamoDB có cần long-lived database password không?
42. Cloud workload IAM roles có ưu điểm gì so với static access key?
43. Lease renewal khác rotation sang credential mới thế nào?
44. Vì sao phải refresh token trước expiry có jitter?
45. Secret manager outage nên ảnh hưởng pods đang có credential còn hiệu lực ra sao?
46. Auth failure có nên retry liên tục như transient network timeout không?
47. Chỉ nhìn HTTP pods sẽ bỏ sót những consumers nào?
48. Secret alias/current pointer mới có chứng minh pools đã đổi credential không?
49. Emergency rotation khác routine rotation về security vs availability thế nào?
50. Những bằng chứng nào chứng minh credential cũ không thể xác thực, client mới hoạt động đúng và dữ liệu không bị mất/ghi trùng sau cutover?

**Kết luận:** Trong truy cập NoSQL bằng Java, credential là **bí mật có vòng đời**, không đơn thuần là một cấu hình kết nối. Cần bảo vệ tại nguồn cấp, quyền đọc, logging và TLS; nhưng đồng thời phải biết **client/pool nào đang dùng phiên bản nào**. Rotation an toàn cần tạo credential mới, xác minh quyền bằng operation đại diện, publish version nhất quán, cutover workload, drain phiên kết nối cũ, thu hồi credential cũ và theo dõi hậu thu hồi. MongoDB, Redis, Cassandra, Neo4j và DynamoDB có cơ chế xác thực/refresh khác nhau; thay secret trong manager không tự làm mọi clients cập nhật. Runbook, idempotent retries, kiểm thử kết nối và observability là những bằng chứng giúp hệ vừa **giữ được bí mật**, vừa **vận hành đúng khi thông tin xác thực thay đổi**.





