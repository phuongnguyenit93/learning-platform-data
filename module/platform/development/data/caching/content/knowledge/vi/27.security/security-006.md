# Bảo vệ kết nối bằng xác thực, phân quyền và mã hóa truyền tải

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Vẽ đường kết nối từ Spring Boot đến Redis và chỉ ra **ai được xác thực**, **ai được phân quyền**, **dữ liệu được mã hóa ở đoạn nào**.
- Phân biệt **xác thực ứng dụng/người dùng**, **xác thực dịch vụ đến Redis**, **Redis ACL**, **phân quyền tenant tại tầng nghiệp vụ** và **network access control**.
- Cấu hình và xác minh **TLS đúng chuẩn**: chuỗi CA tin cậy, tên máy chủ trong SAN, thời hạn chứng chỉ và khả năng chống kết nối tới endpoint giả.
- Hiểu lúc nào cần **mTLS**, cách cấp phát/luân chuyển thông tin kết nối và tránh ghi mật khẩu vào code, URL, shell history hay logs.
- Thiết kế **nguyên tắc ít quyền nhất** cho cache reader/writer/maintenance; không cấp Redis `+@all` hay key pattern toàn bộ namespace cho mọi service theo thói quen.
- Tích hợp Spring Data Redis/Lettuce và phân biệt Caffeine cache nội bộ JVM (không có kết nối mạng tới cache).
- Kiểm tra an toàn Redis qua proxy, Sentinel/Cluster, nhiều instance và failover; xử lý mất kết nối/TLS lỗi mà không vô tình bỏ qua bảo mật.
- Xây dựng kịch bản kiểm thử, metric, cảnh báo và checklist bảo mật cho hệ thống cache production.

## 1. Vì sao bảo vệ kết nối cache là một phần của thiết kế dữ liệu?

Trong module **DATA_CACHING**, chúng ta thiết kế key, TTL, eviction, invalidation, chống cache stampede, cache phân tán, rồi sử dụng **Caffeine, Redis và Spring Cache** để giảm độ trễ và tải nguồn. Một Redis cache thường chứa dữ liệu được nhiều service tái sử dụng: product snapshot, session-like state, idempotency metadata, quota hoặc kết quả truy vấn. Nếu kẻ tấn công nghe lén, giả mạo server hoặc lấy được quyền kết nối, họ có thể:

- Đọc data/PII nếu cache đã lưu thông tin nhạy cảm.
- Đổi hoặc xóa cache key để gây sai lệch dữ liệu, stale read hoặc cache poisoning.
- Đọc idempotency/lock/version metadata và làm gián đoạn workflow.
- Gửi lệnh tốn tài nguyên, chiếm bộ nhớ hoặc làm service mất khả dụng.
- Truy cập dữ liệu của tenant khác nếu namespace và quyền được thiết kế sai.

**Cache không phải “dữ liệu phụ nên bảo vệ nhẹ hơn database”.** Một cache value có thể chứa bản sao chính xác của dữ liệu nhạy cảm trong nguồn; còn quyền ghi/invalidation sai có thể làm nhiều JVM cùng trả kết quả sai.

### Ba câu hỏi tách biệt

1. **Bạn đang nói chuyện với đúng server không, và ai có thể nghe gói tin?** → TLS, server certificate validation, routing và network segmentation.
2. **Service này có quyền chạy những lệnh/cache namespace nào?** → Redis AUTH/ACL, credential lifecycle và nguyên tắc least privilege.
3. **Người dùng hoặc job có quyền đọc/sửa dữ liệu nghiệp vụ nào?** → Authentication/authorization tại ứng dụng và nguồn có thẩm quyền, tenant isolation, cache key scope.

Không một lớp đơn lẻ thay thế được tất cả lớp còn lại.

## 2. Ranh giới tin cậy trong kiến trúc nhiều tầng

```mermaid
flowchart LR
    U[Browser / caller] -->|HTTPS + user identity| GW[API gateway / Spring Security]
    GW -->|authenticated request| S[Spring service]
    S --> L1[Caffeine L1 trong JVM]
    S -->|TLS + Redis credentials| RP[Redis endpoint / proxy]
    RP --> RC[(Redis cache nodes)]
    S -->|authenticated DB connection| DB[(Authoritative source)]
    S -.authorization theo principal/tenant.-> POL[Business permission policy]
```

Ranh giới bảo vệ không giống nhau:

| Đoạn đường | Cơ chế chính | Không giải quyết được điều gì? |
| --- | --- | --- |
| Browser → API | HTTPS, login/token/session, CSRF protection khi thích hợp, API authorization | Không tự bảo vệ Redis connection nội bộ |
| Spring → Redis | TLS, endpoint identity, ACL username/password hoặc cơ chế identity được provider hỗ trợ | Không tự xác nhận caller được đọc order của tenant nào |
| Spring → Caffeine | Object trong cùng JVM, không có TCP/TLS riêng cho Caffeine | Không tránh mutable reference, PII trong heap hoặc caller chưa được authorize |
| Spring → database | DB connection security, transaction, business constraints | Không tự xóa Redis/Caffeine ngay sau commit |
| Redis proxy → Redis nodes | TLS/mTLS hoặc kênh tin cậy theo topology và provider | TLS ở client → proxy không tự mã hóa proxy → backend |
| Replica/failover/backup | Node authentication, internal TLS, role-based admin, backup encryption | Không bảo đảm value luôn mới hoặc ACL thay thế business authorization |

Không được kết luận “TLS enabled” chỉ vì **client → load balancer** có ổ khóa: phải khảo sát toàn đường truyền cho những đoạn có dữ liệu nhạy cảm.

## 3. Threat model tối thiểu cho một cache kết nối mạng

Một thiết kế connection security hữu ích phải đặt ra kẻ tấn công và khả năng của họ.

| Đe dọa | Điều kiện | Tác động | Kiểm soát chính |
| --- | --- | --- | --- |
| Nghe lén traffic | Cùng mạng hoặc chiếm network hop | Lộ key/value/credentials | TLS toàn đoạn phù hợp, xác thực server |
| Redis endpoint giả (MITM) | DNS/routing/CA trust bị lạm dụng | Đọc/sửa phản hồi, đánh cắp secret | Hostname verification, trusted CA, kiểm soát DNS/cert |
| Lộ Redis credentials | Secret trong repo/log/URI, quyền máy chạy | Đọc/ghi/xóa namespace | Secret manager, rotation, ACL ít quyền |
| Sideways/lateral movement | Workload bị chiếm trong cùng VPC | Đánh vào Redis từ pod/VM khác | Network policies, firewall, workload identity, ACL |
| Service có quyền quá rộng | Mọi app dùng Redis admin user | Xóa dữ liệu service khác, xem PII | Tách cache users/key prefixes/command ACL |
| Key collision giữa tenant | Key thiếu tenant hoặc Redis ACL chung quá rộng | Cross-tenant data leak | Business authorization + key scoping + test |
| Cache poisoning | Writer không đáng tin, parser/value không kiểm chứng | Trả dữ liệu giả/đã quá version | Restricted writer, schema validation, version guard |
| DoS bằng lệnh tốn tài nguyên | Tài khoản app có quyền admin/scan không kiểm soát | Latency/availability giảm | Least privilege, quotas, monitoring, capacity |
| Certificate/secret hết hạn | Thiếu vận hành rotation | Connection failures toàn cụm | Expiry alerts, overlapping rollout, pool reconnect tests |
| Failover sang endpoint kém an toàn | Discovery/fallback sai | Bỏ kiểm tra TLS/ACL ngoài ý muốn | Security settings nhất quán trên mọi node/proxy |

**Chọn biện pháp dựa trên threat model**; không chỉ tick “Redis password configured”. Mật khẩu không mã hóa đường truyền, còn TLS không tự hạn chế quyền của một tài khoản đã bị đánh cắp.

## 4. Phân biệt xác thực, phân quyền và mã hóa

- **Authentication (AuthN)** xác nhận danh tính của bên kết nối: người dùng với Spring Security, Redis client với ACL username/password, server với TLS certificate, hoặc mutual identity qua mTLS nếu topology hỗ trợ.
- **Authorization (AuthZ)** quyết định danh tính đó được làm gì: Redis ACL cho lệnh/key patterns; Spring business policy cho quyền đọc resource, tenant và hành động.
- **Encryption in transit** bảo vệ tính bí mật của dữ liệu trên đường truyền; TLS còn cung cấp bảo vệ integrity và xác thực peer theo cấu hình.
- **Network controls** hạn chế ai có thể tiếp cận cổng Redis, nhưng không tự nhận diện người dùng nghiệp vụ hoặc thay thế TLS khi cần bảo mật trên wire.

Ví dụ người dùng Alice được API xác thực nhưng không có quyền đọc order của Bob:

```text
Alice -- HTTPS/JWT --> Spring API
  Spring kiểm tra Alice được đọc order nào.
  Spring -- TLS/ACL service-redis-reader --> Redis
  Redis biết "service-redis-reader", thường KHÔNG biết "Alice".
```

Redis xác thực **service identity**, không tự suy ra quyền Alice/Bob trên một key nào đó. Ngay cả khi Redis ACL cho phép `GET order:*`, Spring vẫn phải kiểm tra Alice có quyền với order được truy vấn.

## 5. Tại sao Redis AUTH không đủ?

Redis hỗ trợ xác thực kết nối, bao gồm ACL users trong Redis 6 trở lên. Tuy nhiên `AUTH` chủ yếu chứng minh client có credential hợp lệ; nếu traffic đi **không mã hóa**, kẻ có quyền nghe đường mạng có thể quan sát traffic/credential tùy bối cảnh.

### Tài khoản default và ACL users

- Ở các thiết lập Redis cũ hoặc tương thích, một mật khẩu chung trên default user có thể cho quyền rất rộng.
- Redis ACL cho phép tạo **named users**, gán trạng thái on/off, mật khẩu, key patterns và nhóm lệnh/commands.
- Redis managed service có thể cung cấp RBAC/identity riêng và giới hạn thao tác cấu hình ACL trực tiếp; phải theo đúng provider.
- Không giả định mọi Redis 6/7/8, Redis-compatible cache hoặc serverless provider hỗ trợ cùng đầy đủ câu lệnh/ACL syntax.

**Nguyên tắc:** một backend chỉ đọc catalog không cần credential có thể gọi `FLUSHALL`, `CONFIG`, `ACL SETUSER`, `EVAL` hoặc truy cập keys của service khác. Đặc biệt không dùng admin user cho traffic ứng dụng bình thường.

## 6. Thiết kế Redis ACL theo service và nhiệm vụ

Với ứng dụng chỉ đọc public catalog:

```text
Redis user: catalog_reader
Allowed key prefix: catalog:public:*
Intended commands: read commands cần cho cache lookup, PING/negotiation nếu cần
Denied: admin, arbitrary writes, delete, other namespaces
```

Một writer/invalidator có thể cần `SET`, `DEL`, `UNLINK` hoặc một giao thức version/CAS; không tự cho mọi reader những quyền này.

| Identity | Key scope | Quyền mục đích | Nguy cơ nếu cấp quá rộng |
| --- | --- | --- | --- |
| `catalog_reader` | `catalog:public:*` | GET/MGET và các lệnh đọc cần thiết | Lộ toàn bộ namespace khác |
| `catalog_refresher` | `catalog:public:*`, metadata liên quan | Đọc, ghi refresh có guard | Cache poisoning nếu writer bị chiếm |
| `order_projection_reader` | `order-view:<tenant-scope>:*` | Đọc projection theo service policy | Lộ dữ liệu tenant nếu app key thiếu scope |
| `cache_maintenance` | Chỉ namespaces được vận hành | Evict/audit theo workflow có kiểm soát | Xóa nhầm toàn cache |
| `redis_operator` | Admin, hạn chế thời gian và đường truy cập | ACL/config/cluster ops theo phân quyền | Toàn bộ cache cluster bị kiểm soát |

**Tách quyền Redis** khỏi business rule: ACL key prefix `order-view:*` là một biện pháp cô lập service, **không đủ** để cho rằng mọi order ở prefix đều được phép trả cho caller bất kỳ.

### Một ví dụ ACL minh họa, không chứa mật khẩu thật

```redis
ACL SETUSER catalog_reader reset on >REPLACE_WITH_STRONG_SECRET ~catalog:public:* +get +mget +pttl +ping
```

Đây là **mẫu giải thích cú pháp cho quản trị viên**, không phải hướng dẫn dán mật khẩu thật vào terminal production. Chuỗi sau ký hiệu `>` là ví dụ cần thay bằng secret được tạo/cấp qua quy trình bảo mật; nhập trực tiếp có thể bị ghi vào shell history/audit log. `reset` xóa cấu hình quyền/credential cũ của user; không chạy dòng này trên tài khoản đang phục vụ production nếu chưa có kế hoạch rotation.

Client thật có thể dùng thêm `HELLO`, `CLIENT SETINFO`, Redis pipelining, SCAN hoặc lệnh ghi theo cache manager. ACL quá hẹp có thể khiến handshake/operation thất bại; hãy **đo các lệnh được client phát thực sự** rồi thêm quyền tối thiểu cần thiết theo Redis/version/provider, không vội chuyển sang `+@all`.

### ACL không phải một sandbox SQL/business

Ngay cả khi một user chỉ được `GET` với `~catalog:public:*`, value bên trong prefix ấy vẫn có thể là dữ liệu nhạy cảm nếu ứng dụng **lưu nhầm**. Quyền Redis không tự kiểm tra schema, classification hoặc row-level authorization.

## 7. Phân biệt lệnh Redis và access pattern của Spring Cache

Spring Cache không phải lúc nào cũng dùng đúng một `GET`/`SET`:

- Cache-aside read có thể gọi `GET`, ghi cache trên miss có thể cần `SET`/`PSETEX`.
- TTL, serializer và key prefix phụ thuộc Redis cache manager configuration.
- `@CacheEvict` có thể cần `DEL` hoặc cơ chế clear theo key patterns; clear toàn namespace có thể dùng SCAN/DEL theo implementation.
- Một số tính năng atomic put-if-absent, locking writer hoặc Redis scripts cần thêm lệnh đặc thù.
- Connection establishment có thể có `HELLO`, `AUTH`, `PING`, client metadata commands tùy driver/version.

Nếu service dùng **cùng một Redis connection identity** cho read/write cache manager, ACL reader-only có thể không đủ. Có thể tách connection factories/users/beans theo nhiệm vụ, hoặc thiết kế permission tối thiểu cho workload thực sự rồi kiểm thử. **Đừng cấp global admin chỉ vì `@Cacheable` gặp `NOPERM`.**

Một Redis command được ACL cho phép **không có nghĩa business transaction được phép**: lệnh `DEL stock:sku42` chỉ xóa cache value, không có quyền thay đổi tồn kho nguồn.

## 8. TLS bảo vệ gì và không bảo vệ gì?

TLS có ba mục tiêu quan trọng cho đường kết nối:

1. **Confidentiality:** giảm nguy cơ lộ key, value và credential trên mạng.
2. **Integrity:** phát hiện thay đổi dữ liệu đang truyền bởi bên thứ ba trên wire.
3. **Peer authentication:** client xác minh server đang nói chuyện có certificate chain và tên phù hợp với endpoint dự kiến.

TLS **không** tự:

- Ngăn ứng dụng đã bị chiếm, đã xác thực hợp lệ, đọc dữ liệu không nên đọc nếu ACL quá rộng.
- Mã hóa dữ liệu lúc nằm trong Redis memory, RDB/AOF snapshots, backup hoặc JVM heap.
- Đảm bảo cache value còn mới, đúng tenant hay không bị unpublish.
- Kiểm soát các kết nối **khác** như Redis proxy → backend hoặc backup → object storage nếu chưa cấu hình.
- Thay thế application authorization, idempotency hoặc audit.

### Đúng TLS không đồng nghĩa chỉ bật encryption

Một client chấp nhận mọi server certificate (`trust-all`) hoặc tắt hostname verification có thể vẫn tạo kết nối được mã hóa **đến kẻ mạo danh**. Với kết nối tới Redis production, phải xác minh certificate chain tới CA tin cậy và tên server theo Subject Alternative Name (SAN) tương ứng endpoint dùng để kết nối.

## 9. Certificate chain, hostname và SNI

Đường xác minh điển hình:

```text
Spring/Lettuce → cache.internal.example:6380
    |
    +-- TLS handshake
    +-- Server gửi leaf certificate + intermediate chain
    +-- Client kiểm tra CA trust anchor hợp lệ
    +-- Client kiểm tra hostname: cache.internal.example có trong SAN
    +-- Kiểm tra thời hạn, thuật toán/TLS policy theo runtime
    +-- Handshake thành công → mới bắt đầu AUTH/Redis commands
```

**SNI** giúp endpoint/proxy chọn chứng chỉ thích hợp khi dùng nhiều tên miền chung IP. Khi cấu hình discovery/cluster/Sentinel chuyển hostname, phải xác minh mỗi đích được kết nối có certificate hợp lệ và driver thực hiện xác minh đúng endpoint.

Các lỗi thường gặp:

- Certificate chỉ có SAN `cache.prod.internal` nhưng client kết nối bằng IP `10.0.0.25`.
- Service dùng alias mới, certificate chưa cập nhật SAN.
- Root/intermediate CA chưa nằm trong trust store của JVM/container.
- Certificate hết hạn hoặc clock của node lệch lớn.
- Proxy chấm dứt TLS rồi kết nối backend plaintext qua mạng không được bảo vệ.
- Client tắt xác minh hostname “để kết nối được” thay vì sửa DNS/chứng chỉ.

### Sửa lỗi đúng cách

Sửa SAN/DNS và trust chain qua quy trình cấp phát certificate; không đổi sang chế độ `verifyPeer=false` hoặc custom trust manager chấp nhận mọi chứng chỉ trong production. Khi cần CA nội bộ, quản lý trust anchor được cấp phát rõ ràng, rotate có overlap và xem xét toàn bộ worker/container images.

## 10. TLS phiên bản và cipher suites

Ưu tiên TLS phiên bản hiện đại mà client, proxy và Redis endpoint đều hỗ trợ theo chính sách bảo mật của tổ chức; **TLS 1.3** thường là lựa chọn ưu tiên khi khả dụng, **TLS 1.2** có thể vẫn được cho phép với cấu hình mật mã phù hợp. Tránh cho phép các giao thức/cipher lỗi thời chỉ để hỗ trợ một client cũ không còn kiểm soát.

Không hardcode danh sách cipher từ một blog không tương ứng Java runtime, Redis/OpenSSL và load balancer. Hãy kiểm tra:

- JDK và Redis/server version thực sự.
- Danh sách protocol/ciphers được bật và provider policy.
- Certificate key algorithm và độ dài khóa theo chuẩn nội bộ.
- Các yêu cầu compliance của tổ chức.
- Handshake timing dưới tải; TLS session resumption/pooling khi phù hợp.
- Cấu hình cho cả nodes/proxies được truy cập sau failover.

TLS handshake chiếm CPU, nhưng **không tắt TLS để giảm latency**. Dùng connection pooling hợp lý, giữ kết nối lâu có giới hạn, quan sát new connection rate và latency. Với Caffeine L1 không có remote connection nên không phát sinh TLS handshake riêng cho cache lookup.

## 11. mTLS: khi cả client và server cần chứng minh danh tính

**Mutual TLS** yêu cầu cả hai bên trình certificate và xác minh nhau theo policy. Nó phù hợp khi hệ thống muốn một danh tính workload/certificate bổ sung cho username/password ACL, hoặc có service mesh/managed endpoint hỗ trợ.

```mermaid
sequenceDiagram
    participant S as Spring app
    participant R as Redis endpoint / proxy
    S->>R: ClientHello, SNI
    R-->>S: Server certificate
    S->>S: Validate CA + hostname
    R-->>S: Request client certificate (nếu mTLS)
    S->>R: Client certificate + proof of private key
    R->>R: Validate client identity/policy
    S->>R: Redis AUTH/HELLO theo thiết kế
    R-->>S: ACL-authorized connection
```

Không giả định mTLS **mặc nhiên thay thế Redis ACL**. Có thể endpoint/proxy dùng client certificate để quyết định network/workload access, trong khi Redis server vẫn dùng Redis ACL username/password cho command/key permission. Có provider tích hợp danh tính certificate hoặc IAM khác, nhưng phải kiểm chứng cơ chế cụ thể.

### Quản lý client certificate

- Private key chỉ cấp cho workload cần dùng, với quyền file/secret mount phù hợp.
- Không commit `*.key` hoặc certificate bundle chứa private key vào repository.
- Tự động cấp phát và rotate certificates theo tuổi ngắn/định kỳ.
- Không tái sử dụng một client certificate cho mọi service/tenant nếu policy cần tách.
- Theo dõi thời hạn, chain, trust anchor, bị thu hồi và failover behavior.
- Không đưa raw PEM private key vào log/stacktrace hoặc crash report.

## 12. Network segmentation: lớp giảm diện tấn công

Redis nên được đặt ở mạng private, không mở trực tiếp ra internet chỉ vì “đã có password”. Những nguyên tắc triển khai:

- VPC/subnet/SG hoặc firewall chỉ cho phép traffic từ đúng workload/namespace.
- Kubernetes NetworkPolicy (khi network plugin hỗ trợ enforcement) chỉ cho egress/ingress cần thiết.
- Không để Redis admin/debug port, metrics hoặc management endpoint dùng chung quyền với mọi app.
- Giới hạn quyền điều hành qua bastion/control plane riêng, có audit.
- DNS/discovery được kiểm soát; không cho mọi pod sửa route tới Redis.
- Redis Sentinel, Cluster gossip/bus, replication và monitoring ports được bảo vệ riêng theo topology.
- Với managed Redis, dùng private endpoints và provider-specific firewall/RBAC/TLS policy khi có.

**Network policy không thay thế AuthN/AuthZ/TLS**: một pod đã được phép truy cập Redis nhưng bị chiếm vẫn cần bị giới hạn bằng ACL và tách dữ liệu. Ngược lại, ACL cũng không đủ khi Redis endpoint bị expose rộng gây tăng bề mặt DoS/credential brute-force.

## 13. Spring Boot + Spring Data Redis: cấu hình kết nối có TLS

Với **Spring Boot 3.x** và một Redis endpoint hỗ trợ TLS/ACL, một mẫu `application.yml` minh họa:

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      host: cache.internal.example
      port: 6380
      username: ${REDIS_USERNAME}
      password: ${REDIS_PASSWORD}
      ssl:
        enabled: true
      connect-timeout: 2s
      timeout: 1s
```

**Đây là một ví dụ cấu hình, không phải profile production hoàn chỉnh.**

- `cache.internal.example` là tên giả định; DNS, port và certificate SAN phải khớp endpoint thực.
- `REDIS_USERNAME`/`REDIS_PASSWORD` phải được cấp phát từ nguồn secret đáng tin; không điền giá trị thật trong `application.yml` được commit vào Git.
- `ssl.enabled: true` yêu cầu kết nối TLS theo cơ chế client/version; vẫn phải **xác minh CA và hostname verification thực tế**. Không thêm cấu hình bỏ qua xác thực certificate để tránh lỗi handshake.
- `connect-timeout`/`timeout` là minh họa ngân sách; chọn theo service SLO, topology và workload, tránh những timeout khiến pool treo lâu hoặc gây retry storm.
- Spring Boot **2.x** dùng nhiều tên thuộc tính `spring.redis.*`; version mới có thể hỗ trợ SSL bundles với các thuộc tính bổ sung. Tra tài liệu và metadata cấu hình **đúng phiên bản đang chạy**, không copy YAML mù giữa các release.
- Với cluster/Sentinel, không thay bằng một `host:port` tưởng tượng mà phải cấu hình discovery/topology và bảo mật ở **mọi đích kết nối**.

### Trust store là phần không được bỏ qua

Nếu Redis dùng certificate từ CA nội bộ, có thể cấu hình **JVM trust store** hoặc **Spring SSL bundle** mà phiên bản Boot hỗ trợ. Quản lý CA certificate riêng với client private key. Không biến trust store thành “tin mọi chứng chỉ” và không copy root CA không kiểm soát vào container image.

Khi sử dụng Java trust store, đường dẫn/định dạng/password và quyền file cần được kiểm soát theo runtime thực. Một service có thể cần CA cho nhiều upstream; không vô ý thay toàn bộ default trust store khiến các kết nối HTTPS khác mất tin cậy.

### RedisCacheManager vẫn cần policy dữ liệu riêng

Spring Cache có thể dùng Redis với serializer, TTL, key prefix và cache namespaces:

```java
@Configuration
@EnableCaching
class CacheConfiguration {

    @Bean
    RedisCacheManager cacheManager(
            RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(2))
                .disableCachingNullValues()
                .computePrefixWith(name -> "app:v3:" + name + "::");

        return RedisCacheManager.builder(connectionFactory)
            .cacheDefaults(defaults)
            .build();
    }
}
```

Đây là mẫu cấu hình `RedisCacheManager` với các imports tương ứng của Spring Data Redis. Cần xem lại serialization, allowed types, key design và provider security theo version đang dùng. **Cache prefix không thay thế Redis ACL**, và TTL 2 phút chỉ là ví dụ; endpoint nhạy cảm vẫn phải kiểm tra business deadline/sourceVersion.

### Một ranh giới quan trọng

`RedisConnectionFactory` được dùng để tạo kết nối Redis với service credentials. Caller HTTP không nên được tự chỉ định Redis username/password hoặc keyspace. Kiểm tra quyền người dùng ở **application service boundary**, rồi mới dùng cache trong phạm vi đã được ủy quyền.

## 14. Kiểm thử đường TLS với redis-cli

Khi operator có quyền và dùng môi trường được phép kiểm thử:

```bash
redis-cli --tls \
  --cacert /run/secrets/redis-ca.pem \
  -h cache.internal.example -p 6380 \
  --user catalog_reader --askpass PING
```

Các dấu hiệu cần kiểm tra:

1. Client bắt tay TLS thành công và tin đúng server certificate theo CA.
2. Hostname dùng để kết nối khớp certificate SAN; một số client/tool versions cần tùy chọn SNI/verification rõ, vì vậy đối chiếu options thực tế của `redis-cli`.
3. `catalog_reader` có credential hợp lệ và được ACL cho `PING`.
4. Kết nối vào đúng môi trường và đúng endpoint — không nhầm staging/production.
5. Các lệnh ngoài quyền reader bị từ chối, **không** tăng quyền chỉ vì health check lỗi.

`--askpass` tránh đặt mật khẩu trên command-line arguments và shell history, dù việc nhập/cấp secret vẫn phải tuân thủ endpoint security. Không chạy thử lệnh phá hoại trên production; dùng tài khoản test và test namespace.

### Xem certificate riêng với OpenSSL

```bash
openssl s_client \
  -connect cache.internal.example:6380 \
  -servername cache.internal.example \
  -verify_hostname cache.internal.example \
  -CAfile /run/secrets/redis-ca.pem \
  -verify_return_error
```

Lệnh này kiểm tra phần TLS/certificate path (nếu endpoint trực tiếp nói TLS), **không tự đăng nhập Redis/ACL**. Kết luận phải dựa trên kết quả verification/exit status và certificate details; chỉ thấy “CONNECTED” không chứng minh hostname/chain đã được xác minh.

### Thử một lỗi có chủ đích

Trong môi trường test, thay hostname bằng alias **không nằm trong SAN** hoặc cấu hình CA test sai, rồi xác nhận client **từ chối handshake**. Nếu kết nối vẫn thành công do `trust-all` hoặc hostname verification bị tắt, đó là **lỗi bảo mật**, không phải “khả năng tương thích tốt”.

## 15. Đừng để thông tin bí mật xuất hiện trong URL, log và metrics

Ví dụ connection string có inline secret:

```text
redis://user:password@cache.internal.example:6379
```

Cú pháp trên chỉ minh họa **anti-pattern**: không đặt mật khẩu thật trong source code, câu lệnh shell, stacktrace hoặc phần URL có khả năng được log. Nếu framework/provider hỗ trợ secret URI, phải chắc toàn bộ config/logging/observability đã redact trước khi dùng.

### Nguồn cấp secret

| Cách cấp | Lợi ích | Rủi ro cần quản lý |
| --- | --- | --- |
| Secret manager tích hợp workload identity | Có kiểm soát truy cập, audit, rotation | Phụ thuộc availability/permission của secret service |
| Secret file/volume mount cho workload | Tránh ghi secret trong Git, có thể kiểm soát quyền file | File access, lifecycle/mount permissions, hot-reload |
| Environment variables được cấp an toàn | Dễ tích hợp với Spring | Có thể lộ qua process dump, debug hoặc cấu hình ứng dụng |
| Hardcode vào source/image | Không có lợi ích bảo mật | **Không sử dụng** |
| Đưa vào command-line arguments | Tiện kiểm thử nhưng có nguy cơ lộ qua process listing/history | Tránh; dùng prompt/secret injection |

**Không có cách cấp bí mật nào tự an toàn trong mọi deployment.** Chọn theo container orchestrator, OS isolation, threat model và policy tổ chức; đảm bảo không lộ trong crash dumps, diagnostic endpoints, heap dumps hoặc trace exporter.

### Sanitization và log

- Không log `RedisURI.toString()` nếu thư viện/version có thể bao gồm credentials.
- Không dump cấu hình đầy đủ khi khởi động.
- Không đưa password, bearer token, cookie, session ID hoặc key chứa PII vào metric labels.
- Redact exception details từ driver trước khi trả HTTP response cho client; log nội bộ cũng phải có access control.
- Không dùng `KEYS *` hay `MONITOR` bừa bãi để debug production: vừa ảnh hưởng tải vừa có thể để lộ toàn bộ key names/commands.
- Redis key names **có thể lộ metadata nhạy cảm** dù values được mã hóa: tránh chứa email/số điện thoại/token trong key.

## 16. Xoay vòng credential không gián đoạn dịch vụ

Một hệ thống có hàng chục Spring instances và connection pools cần có quy trình **rotation** thực tế:

```mermaid
flowchart LR
    A[Credential A đang hoạt động] --> B[Tạo credential B có quyền tương đương cần thiết]
    B --> C[Triển khai B cho canary, xác minh TLS + ACL]
    C --> D[Rollout tất cả instances / reconnect pools]
    D --> E[Theo dõi auth errors và connections còn dùng A]
    E --> F[Thu hồi A sau thời gian chuyển tiếp]
    F --> G[Audit và loại bỏ bản sao secret A]
```

### Quy trình theo từng bước

1. Cấp credential B theo policy và **cùng command/key scope**, không nâng quyền tạm lên admin.
2. Kiểm thử canary với B, xác minh get/put/evict theo nhiệm vụ.
3. Triển khai rolling, cho pool tái tạo kết nối bằng B; pool đang mở có thể vẫn dùng identity A.
4. Kiểm tra tất cả app jobs, background refreshers, schedulers và repair tasks.
5. Quan sát `NOAUTH`, `WRONGPASS`, `NOPERM` và reconnect attempts.
6. Sau khi traffic cũ đã hết, vô hiệu hóa hoặc xóa credential A theo chính sách.
7. Kiểm tra secret cũ không còn trong deployment manifests, dump/log, scripts hoặc back-up không được phép.

**Không giả định đổi environment variable sẽ cập nhật connection đã mở.** Nếu client không hỗ trợ hot reload credentials, cần recreate connection factory/pools hoặc rollout instances có kiểm soát.

### Nếu certificate cũng rotation

Chuẩn bị CA chain/trust overlap trước khi đổi server cert; kiểm tra certificate SAN mới, trust stores trên từng image/node và mTLS client cert renewal. Thử cả đường active và failover; không đợi certificate hết hạn mới phát hiện một node dùng CA cũ.

## 17. Redis Cluster, Sentinel và proxy: mọi kết nối đều phải an toàn

Ở topology đơn giản, ứng dụng kết nối một Redis endpoint. Với Cluster/Sentinel:

- Client có thể cần kết nối đến **nhiều node** được discovery, không chỉ seed node đầu tiên.
- Redis Cluster MOVED/ASK routing có thể chuyển request đến node khác; driver phải áp chính sách TLS/certificate validation cho các node đích.
- Sentinel discovery có thể dùng endpoint/credentials/port và cấu hình bảo mật **khác** với data nodes; kiểm tra đúng driver/provider.
- Cluster node-to-node, replication, gossip và admin ports có security posture riêng.
- Managed Redis proxy/load balancer có thể terminate TLS rồi kết nối backend theo chính sách provider; phải biết đoạn backend có được mã hóa, xác thực hay bảo vệ vật lý.
- Connection factory failover cần tái xác thực và không fallback xuống plaintext khi một node chưa có certificate hợp lệ.

### Một ví dụ rủi ro hostname

```text
Seed: cache-cluster.example.internal (cert SAN hợp lệ)
  |
  +-- Driver discover node-01.internal:6380 (cert SAN hợp lệ?)
  +-- Driver discover node-02.internal:6380 (cert SAN hợp lệ?)
  +-- Driver discover IP 10.0.1.15:6380 (cert có IP SAN?)
```

Nếu cluster trả địa chỉ IP nhưng certificate chỉ có DNS SAN, client có thể fail handshake. Sửa topology advertised addresses, DNS hoặc cert issuance; **không tắt verification**. Với managed provider, dùng endpoint và driver mode mà provider chính thức hỗ trợ.

## 18. mTLS và ACL trong service mesh hoặc Redis proxy

Một proxy có thể chấm dứt mTLS và chuyển request đến Redis bằng một shared Redis user. Khi đó:

```text
Spring instance A -- mTLS identity A --> Redis proxy
Spring instance B -- mTLS identity B --> Redis proxy
Redis proxy   -- Redis AUTH user "shared_cache" --> Redis server
```

Nhận xét:

- Proxy có thể phân biệt A/B qua workload certificate.
- Redis backend có thể chỉ nhìn thấy `shared_cache`, **không phân biệt A/B** nếu proxy không ánh xạ identity/ACL phù hợp.
- Nếu proxy cho mọi workload đọc `order:*` thì mTLS không tự ngăn A lấy order của B.
- Audit tại Redis có thể chỉ ra proxy identity; cần kết hợp proxy logs/trace đáng tin để truy trách nhiệm nguồn.
- Nếu TLS chỉ kết thúc tại proxy, đoạn proxy → Redis vẫn cần được bảo vệ theo topology và threat model.

**Kết luận:** mTLS chứng minh caller của proxy; **authorization phải được thực thi tại nơi biết identity và resource scope cần thiết**, không trông chờ Redis hiểu một principal nó không được cung cấp.

## 19. Tách môi trường, namespace và tenant

Tối thiểu cần phân biệt:

```text
Environment: prod / staging / test
Service: catalog / checkout / order-projection
Tenant: tenant-9 / tenant-10
Data classification: public catalog / private order / authz metadata
Schema version: v3 / v4
```

Mẫu key:

```text
prod:catalog:v3:public:tenant9:product42:vi
prod:order-view:v2:tenant9:order42
```

**Key prefix là một lớp giảm collision, không là quyền truy cập.** Nếu hai service cùng Redis credential có `~prod:*` và cùng endpoint, họ có thể chạm dữ liệu nhau dù prefix trông phân tách. Dùng ACL per-service, network segmentation, tốt hơn là tách Redis deployments khi rủi ro/đòi hỏi compliance cao.

### Khi ứng dụng multi-tenant

- Tenant từ một principal đã xác thực/được authorize, không tin raw `X-Tenant-ID` không có kiểm tra.
- Cache key bao gồm tenant và tất cả biến thể quan trọng của value (locale/currency/schema/permission scope khi cần).
- Cache hit **không bỏ qua** bước kiểm tra quyền hiện hành, nhất là revocation nhạy cảm.
- Redis ACL theo prefix chỉ có thể hạn chế vùng keys mà service được phép truy cập; nó hiếm khi đủ làm row-level authorization cho từng end user.
- Mọi background refresher/evict event phải mang tenant namespace đúng.
- Không cho operator hoặc script bulk-delete dùng wildcard rộng không được phê duyệt.

### Quyết định khi nào không cache dữ liệu nhạy cảm

Nếu values chứa access tokens, private keys, PII hoặc financial account data, hãy hỏi liệu chúng **có cần xuất hiện trong Redis không**. Nếu có, ngoài TLS còn cần data minimization, retention, encryption at rest theo provider, serializer allowlist, backup policy và quyền vận hành. Có trường hợp tốt hơn là cache **ID hoặc public projection** thay vì toàn bộ object.

## 20. Phân quyền ứng dụng phải nằm ngoài đường cache có thể hit

Đây là lỗi hay gặp khi service gắn `@Cacheable`:

```java
@Cacheable(
    cacheNames = "privateOrders",
    key = "#tenantId + ':' + #orderId"
)
public OrderView readOrder(String tenantId, long orderId) {
    permissionService.assertCanReadCurrentOrder(
        SecurityContextHolder.getContext().getAuthentication(),
        tenantId, orderId);
    return repository.loadOrder(tenantId, orderId);
}
```

**Lỗi thiết kế:** khi Spring cache advice trả hit trước khi body method chạy, phép `assertCanReadCurrentOrder` có thể **không được thực thi**. Nếu cache value cho một tenant/order được dùng lại bởi một principal không đủ quyền, dữ liệu có thể bị lộ.

### Thiết kế rõ hai service boundary

```java
@Service
public class AuthorizedOrderReader {
    private final OrderPermissionService permissions;
    private final CachedOrderProjectionReader cached;

    public AuthorizedOrderReader(
            OrderPermissionService permissions,
            CachedOrderProjectionReader cached) {
        this.permissions = permissions;
        this.cached = cached;
    }

    public OrderView read(
            Authentication caller, String tenantId, long orderId) {
        permissions.requireCurrentReadPermission(
            caller, tenantId, orderId);
        return cached.load(tenantId, orderId);
    }
}

@Service
public class CachedOrderProjectionReader {
    private final OrderProjectionRepository repository;

    public CachedOrderProjectionReader(OrderProjectionRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "tenantOrderProjection",
        key = "#tenantId + ':' + #orderId",
        unless = "#result == null"
    )
    public OrderView load(String tenantId, long orderId) {
        return repository.loadProjection(tenantId, orderId);
    }
}
```

Đây là Java/Spring mẫu, các loại domain/beans do dự án định nghĩa. Gọi `cached.load` qua **bean khác** để đi qua Spring AOP proxy trong chế độ thông thường. `OrderView` nên là DTO bất biến không mang JPA lazy proxy. Kiểm tra permission phải đáp ứng **freshness contract** của security; nếu policy yêu cầu revoke tức thì, không được chỉ dùng một cached grant quá hạn.

### Hai rủi ro vẫn còn

1. Nếu `OrderView` khác theo principal/role (ví dụ ẩn giá nội bộ), `tenantId+orderId` **chưa đủ key**. Cần cache projection public/common rồi áp field-level policy sau, hoặc tách cache theo scope phù hợp, hoặc không shared-cache response cá nhân hóa.
2. Sau khi permission được kiểm tra, trước khi dùng value có thể xảy ra **TOCTOU** nếu source thay quyền. Với yêu cầu mạnh, thao tác nhạy cảm phải kiểm tra/ghi tại authority trong cùng decision boundary; việc tách service không tự đem lại linearizable authorization.

## 21. Cache write và invalidation: quyền cao hơn read

Một service có quyền sửa cache có thể làm sai kết quả dù không đọc private data trực tiếp:

```text
Catalog read-only service compromise:
    Đọc những key được phép, không thể DEL toàn namespace.

Catalog writer compromise:
    Có thể SET snapshot giả hoặc DEL các key trong namespace.

Cache operator compromise:
    Có thể FLUSHDB/ACL/CONFIG nếu quyền admin không được bảo vệ.
```

Do đó tách:

- **Reader identity** cho `GET/MGET` và metadata TTL cần thiết.
- **Writer/loader identity** cho SET/expiry/CAS trong namespace.
- **Invalidator identity** cho DEL/UNLINK hoặc generation/tombstone theo sự kiện có thẩm quyền.
- **Operator identity** cho ACL/maintenance/config, tách khỏi traffic và yêu cầu audit.

### Không cấp scripting power thiếu kiểm soát

Nếu ứng dụng dùng Redis Lua cho compare-and-set, client có thể cần `EVAL/EVALSHA` hoặc cơ chế script/function tương ứng. Các khả năng này mở thêm surface; phải cân nhắc ACL cho scripts/functions, key access, slot constraints và giới hạn input. Không cấp tất cả lệnh admin chỉ vì một đoạn Lua khó chạy.

Đặc biệt với Redis Cluster, một script multi-key phải dùng key routing/hash-slot phù hợp theo Redis semantics, và không tạo atomic commit giữa Redis và database nguồn.

## 22. Phối hợp security với sourceVersion, TTL và stale fallback

TLS, ACL và cache consistency là **hai nhóm bảo đảm bổ sung nhau**:

```text
TLS/ACL PASS:
    Ứng dụng kết nối đúng Redis, có quyền GET cache key.

Data correctness FAIL nếu:
    Key chứa snapshot quá hạn.
    Caller không được quyền xem tài nguyên.
    SourceVersion dưới minimumVersion.
    Sản phẩm đã bị unpublish/permission revoked.
```

Một snapshot nên gắn ít nhất:

```java
public record ProtectedSnapshot<T>(
    String tenantId,
    long sourceVersion,
    Instant sourceLoadedAt,
    Instant hardExpiresAt,
    T data
) {}
```

Nếu app dùng `stale-if-error` khi Redis/DB unavailable, phải kiểm tra business validity, permission và hard deadline. **Không được dùng stale authz grant** để bỏ qua việc source/permission owner đang unavailable trên đường xử lý nhạy cảm.

Với read-your-writes, caller có thể yêu cầu `minimumVersion`. Redis failover có thể làm cache/value/version floor lùi nếu metadata replication bất đồng bộ; bảo vệ bằng source-issued version guard, reconciliation hoặc bypass/fail closed khi mốc không đáng tin.

**Kết luận cục bộ:** một kết nối an toàn không bảo đảm value đúng, và một value đúng ở thời điểm trước không còn hợp lệ nếu người dùng vừa mất quyền.

## 23. TLS/AuthN/ACL failure: xử lý lỗi đúng thay vì hạ bảo mật

Những lỗi kết nối có thể trông giống “Redis unavailable” nhưng **nguyên nhân bảo mật và cách khắc phục rất khác nhau**:

| Dấu hiệu | Nguyên nhân cần điều tra | Hành động an toàn |
| --- | --- | --- |
| TLS handshake failed | CA không tin cậy, SAN mismatch, protocol/cipher, cert expired | Sửa endpoint/certificate/trust, không tắt verify |
| Hostname verification failed | Dùng IP/alias không nằm trong SAN | Sửa DNS, advertised address hoặc cấp chứng chỉ đúng |
| Authentication failed / `WRONGPASS` | Credential không đúng/đã bị rotate | Kiểm tra secret version và rollout, không thử admin user |
| `NOAUTH` | Client chưa auth hoặc auth bị mất khi reconnect | Sửa connection/client config, không mở Redis anonymous |
| `NOPERM` | User được auth nhưng lệnh/key/channel chưa được phép | Kiểm tra permission cần thiết, không cấp `+@all` |
| Connection refused/reset | Endpoint/SG/firewall/proxy hoặc Redis down | Network diagnostics, bounded retry, alert |
| Redis timeout nhưng TLS/auth đã OK | Quá tải, network latency hoặc pool contention | Backpressure, source bulkhead, latency metrics |
| Chỉ lỗi sau Cluster MOVED/ASK | Node redirect có TLS/DNS/credential khác | Sửa toàn topology, không fallback plaintext |
| Chỉ lỗi sau secret rotation | Pool còn kết nối/credentials cũ | Rolling reconnect, audit canary và revoke timing |

### Không dùng phương án “tạm thời” nguy hiểm

Những cách tránh:

```text
BAD: Bật trust-all cho Redis TLS trong production.
BAD: Tắt hostname verification để nối được IP cluster.
BAD: Chuyển từ rediss/TLS sang Redis plaintext khi TLS lỗi.
BAD: Dùng default/admin user nếu catalog_reader bị NOPERM.
BAD: Đưa password thật vào log để debug WRONGPASS.
BAD: Khi Redis auth lỗi, trả cached private data mà bỏ kiểm tra quyền.
```

Nếu lệnh chỉ là `GET` public Catalog và Redis connection lỗi, ứng dụng có thể dùng Caffeine L1 hoặc database read fallback với giới hạn. Nếu lệnh ảnh hưởng authorization, idempotency hoặc kết quả giao dịch, **không được tự động coi cached state không xác minh là nguồn có thẩm quyền**. Tách lỗi kết nối khỏi quyết định nghiệp vụ.

## 24. Quan sát đúng lỗi bảo mật và lỗi vận hành

| Metric/alert | Ý nghĩa |
| --- | --- |
| `redis_connection_tls_handshake_failures_total` | Bắt tay TLS không thành công |
| `redis_certificate_expiry_days` | Bao lâu tới hạn certificate/CA rotation |
| `redis_auth_failures_total` | Kết nối sai user/credential |
| `redis_acl_denied_total` | Lệnh/key/channel bị từ chối, cần kiểm tra app behavior |
| `redis_connection_reconnect_total` | Pool đang reconnect/failover liên tục? |
| `redis_new_connections_per_second` | Connection storm, TLS CPU overhead? |
| `redis_command_latency_p95/p99` | Lỗi do network hay Redis bị quá tải? |
| `redis_pool_wait_p99` | Thread chờ connection có tăng? |
| `redis_network_timeout_total` | Kết nối được nhưng thao tác không hoàn tất |
| `redis_role_change_or_failover_total` | Thay đổi node đích và security posture |
| `redis_memory_eviction_total` | Lỗi data miss do dung lượng, không phải TLS |
| `cache_unauthorized_scope_rejected_total` | App từ chối cached value sai tenant/quyền |
| `cache_stale_version_rejected_total` | Value dưới minimumVersion bị từ chối |
| `secret_rotation_pending_instances` | Còn app instance dùng credential cũ? |
| `api_authz_denied_total` | Quyền nghiệp vụ bị từ chối, khác Redis ACL denied |

Tên metric là **đề xuất đặt tên**, không mặc định driver/provider đã export nguyên tên ấy. Với Redis self-managed, operator có thể tra ACL logs và security audit theo quyền riêng; **không cấp quyền `ACL LOG` cho mọi app**. Với managed service, dùng audit/metrics của provider.

### Metric không được chứa bí mật

Labels phù hợp: `environment`, `service`, `cache_namespace`, `error_class`, `region`, `client_pool` hoặc `node_role` trong phạm vi cardinality kiểm soát.

Không dùng raw Redis URL chứa password, certificate subject/private name nhạy cảm, key names có PII, principal ID hoặc full command arguments làm label. Với investigation cần key cụ thể, dùng trace/log lấy mẫu có redaction, access controls và retention policy.

## 25. Mẫu health check và readiness có ý thức bảo mật

Một readiness probe không nên tự đặt câu hỏi “Có mở được TCP socket tới Redis không?” rồi kết luận connection an toàn:

```text
Layer 1: TCP reachability?
Layer 2: TLS handshake + CA/hostname verify?
Layer 3: Redis AUTH/HELLO success as intended user?
Layer 4: Required read/write command set allowed?
Layer 5: A small safe operation in test namespace works?
Layer 6: Business permission and cache freshness still validated?
```

Ví dụ:

- Liveness: app process/event loop còn phản hồi; **không** kill mọi pod liên tục chỉ vì Redis tạm down nếu app có bounded fallback.
- Readiness: service còn đáp ứng hợp đồng quan trọng không? Có thể cần degraded-ready cho public GET nhưng unready với endpoint buộc Redis nếu architecture thật sự phụ thuộc Redis.
- Cache probe: dùng `PING`/safe GET theo ACL đã cấp, không yêu cầu `FLUSHALL`/`KEYS *` để chứng minh kết nối.
- TLS probe: xác minh server identity bằng same trust policy như production connection.
- Business authorization: không nằm trong probe Redis; được test riêng qua endpoint/permission source.

Khi Redis outage, tránh health probe của mọi pod đồng loạt tạo reconnect storm. Dùng backoff/jitter và giới hạn số active connections; canary sau secret/cert rotation cần đo connection lifecycle thật, không chỉ kết nối một lần.

## 26. Quản lý Redis Pub/Sub và invalidation channels

Nhiều hệ thống Caffeine L1 dùng Redis Pub/Sub để phát invalidation:

```text
Writer source COMMIT product v18
    |
    v
Publisher publish "catalog:invalidate" (tenant, id, version)
    |
    +--> Service A invalidates local Caffeine
    +--> Service B invalidates local Caffeine
    +--> Service C invalidates local Caffeine
```

Từ góc nhìn **bảo mật**:

- Tách quyền `PUBLISH` và `SUBSCRIBE` theo nhiệm vụ; Redis ACL có **channel permissions** riêng ở các phiên bản hỗ trợ.
- Không cho service bất kỳ publish event “quyền bị thu hồi” hoặc “cache value v99” nếu nó không có authority.
- Payload event cần schema validation, tenant/id/version source và kiểm soát nguồn phát.
- Pub/Sub không phải reliable log; subscriber offline có thể bỏ lỡ event, cần TTL/generation reconciliation/outbox khi contract yêu cầu.
- TLS, credential và ACL phải được áp dụng cho **connection Pub/Sub**, không chỉ connection GET/SET.

### Cẩn trọng với event giả mạo

Một service bị chiếm có quyền `PUBLISH` rộng có thể khiến các JVM xóa cache hàng loạt hoặc nhận version giả. Không dùng số version chỉ vì nó có trong một message; version nên xuất phát từ source commit, consumer kiểm tra tính đơn điệu và có quy trình đối soát đáng tin.

Một pub/sub channel đúng prefix không làm event “đáng tin” nếu mọi client đều có quyền publish vào đó.

## 27. Redis data at rest và backup: TLS không bao phủ

TLS mã hóa **đường truyền**, nhưng cache vẫn có thể tồn tại tại:

- Redis process memory hoặc memory dump.
- RDB/AOF snapshot (nếu bật persistence).
- Replica memory/disk, backup của managed provider.
- JVM Caffeine heap, heap dump, core dump.
- Logs/traces, diagnostic outputs hoặc debug endpoints.
- Monitoring/backup pipelines có quyền đọc Redis.

Đối với dữ liệu riêng tư:

1. **Data minimization:** đừng cache field không cần cho use case.
2. **Value classification:** public/catalog, tenant-specific, restricted/PII, secret.
3. **Encryption at rest:** theo tính năng Redis/provider, storage/volume/backups, và khi cần encryption ở tầng ứng dụng với key lifecycle rõ.
4. **Retention/erasure:** TTL/eviction không thay thế mọi yêu cầu xóa backup/log/dump.
5. **Key management:** KMS và key rotation có policy, tránh lưu encryption key cùng encrypted value trong repo.
6. **Least privilege operator access:** giới hạn người có thể dump/restore/snapshot.
7. **Serializer allowlist/schema:** không bật deserialization gadget/polymorphic types không kiểm soát chỉ vì Redis value là JSON.

Encryption của value ở ứng dụng có chi phí CPU và phức tạp key rotation; đánh giá cùng threat model, không xem nó là lý do được phép tắt TLS hoặc bỏ Redis ACL.

## 28. Kịch bản tấn công thường gặp và cách phòng thủ

| Kịch bản | Lỗ hổng | Phòng thủ |
| --- | --- | --- |
| Attacker có quyền sniff private network | Redis plaintext | TLS toàn đoạn phù hợp, server verification |
| Đổi DNS Redis sang endpoint giả | Client chấp nhận cert bất kỳ | CA + SAN hostname validation, kiểm soát DNS |
| Lộ reader credential | Reader có `+@all` | Named ACL user theo key/command, rotation |
| Một app gọi `DEL` namespace khác | Key patterns quá rộng | Tách users/namespace, tách deployment khi cần |
| Job bảo trì dùng production admin key | Credential admin được nhúng code | Operator identity riêng, time-bound access, audit |
| User B đọc order A trên `@Cacheable` hit | AuthZ đặt trong method body bị skip | Authorize trước cache, tenant key, field policy |
| Cache key chỉ có `orderId` | Multi-tenant collision | Namespace/tenant từ trusted principal |
| Redis failover tới node cert sai | Discovery TLS không nhất quán | Kiểm thử toàn topology, sửa SAN/advertised hosts |
| Secret rotation làm service down | Pool không reconnect, revoke A quá sớm | Dual credential overlap, rolling rollout |
| Cache poison qua writer bị chiếm | Writer có quyền rộng | Restrict writer, validate schema/version, audit |
| Redis outage bị chữa bằng plaintext fallback | Bỏ bảo vệ đường truyền | Fail bounded, không giảm security policy |
| Redis ACL báo `NOPERM` | Team cấp `+@all` để “chạy được” | Trace lệnh cần dùng, thêm permission hẹp |

### Một ví dụ “cache poisoning” không cần chiếm database

Nếu Redis writer bị chiếm và có thể ghi `catalog:public:product42`, hắn có thể đặt JSON hiển thị giá giả. Việc đường truyền có TLS không ngăn hắn vì client **đã được xác thực**. Để hạn chế hậu quả, cần service identity hẹp, phân tách writer/reader, schema validation, sourceVersion/generation guard và kiểm tra giá chốt tại Pricing authority thay vì cached hint.

## 29. Bộ integration test cho TLS và ACL

Mọi test có quyền phá/đổi cấu hình chỉ chạy trên **Redis test instance/namespace cô lập**, không trên production.

| Test | Cách dựng | Điều cần PASS |
| --- | --- | --- |
| TLS hợp lệ | Spring/Lettuce tới server với CA + SAN đúng | Connection/auth/command thành công |
| CA sai | Test client dùng trust store không chứa CA server | TLS handshake thất bại |
| SAN sai | Client dùng alias không nằm trong cert SAN | Hostname validation thất bại |
| Cert hết hạn | Server test dùng expired cert | Từ chối kết nối theo TLS policy |
| TLS plaintext fallback | Chỉ có TLS endpoint, thử config non-TLS | App không tự tắt TLS rồi tiếp tục |
| Credential sai | Username đúng, password sai | Authentication thất bại, không dùng admin fallback |
| ACL allowed GET | Reader đọc `catalog:public:test:1` | Thành công |
| ACL denied SET | Reader cố ghi vào test key | Bị từ chối bằng ACL |
| ACL denied namespace | Reader GET `order:private:test:1` | Bị từ chối; không rò value |
| Redis CacheManager operations | Test get/miss/put/evict với designated user | Chỉ những lệnh thực sự cần được cho phép |
| Rotation overlap | A và B cùng hợp lệ, rollout sang B | Không outage, cuối cùng revoke A |
| Rotation active pool | Existing connections dùng A | Reconnect/rollout không âm thầm dùng A sau revocation |
| Redis Cluster redirect | MOVED/ASK tới test nodes với certs hợp lệ | Tất cả connections TLS+hostname verified |
| Redis Cluster bad cert | Một target node có SAN mismatch | Không bỏ qua verify dù seed node OK |
| Sentinel security | Test failover/discovery kết nối Sentinel/data nodes | Đúng credentials/TLS cho từng loại |
| mTLS (nếu dùng) | Client cert đúng/sai | Chỉ danh tính được cho phép kết nối |
| Pub/Sub ACL | Subscriber và publisher riêng, channel scope đúng | Không publish/subscribe ngoài scope |
| Application tenant test | User A/B khác tenant, cùng entity ID | Không trả data tenant khác dù cache hit |
| Permission revoke | Cached order vẫn còn, quyền caller bị thu hồi | Authorization từ chối theo contract |
| Misconfigured admin user | App thiếu quyền khi gọi maintenance command | Không được tự nâng quyền qua fallback |
| Secret leak | Quét logs/config/trace từ test | Không xuất hiện password/token/private key |

### Kiểm thử Spring context thật

Không chỉ mock `RedisConnectionFactory`: mock có thể che cấu hình TLS/ACL sai, NOPERM và hostname failure. Cần dùng Redis test endpoint được cấu hình TLS/certificates như thật (hoặc môi trường tích hợp tương đương) và đúng Spring Boot/Redis driver versions.

Không đủ để assert một request trả HTTP 200: nếu Caffeine hit, Spring có thể chưa hề thử Redis. Hãy kiểm tra **cold L1 + forced Redis lookup**, Redis command outcome, TLS handshake và credential identity ở đường thật.

## 30. Bài tập thực hành: tách service và xác minh kết nối an toàn

Một hệ thống có:

- **8 Spring Boot instances** (Caffeine L1).
- **Redis Cluster** dùng chung bởi Catalog, Order Projection và Background Refreshers.
- Một proxy cung cấp TLS endpoint; mỗi node Redis có certificate nội bộ riêng.
- Catalog data public theo tenant/locale; Order Projection chứa PII của user.
- Redis ACL hiện tại dùng một user `default` có quyền `+@all` cho mọi service.
- Một deploy mới thay host từ DNS sang IP làm TLS hostname validation thất bại.
- Team đề xuất tắt TLS verification để “khôi phục nhanh”, sau đó phát hiện cached role cũ làm user xem order đã bị revoke.

**Yêu cầu:**

1. Vẽ trust boundaries browser→Spring→Caffeine/Redis→database; chỗ nào cần TLS, AuthN và AuthZ?
2. Giải thích vì sao `default +@all` là rủi ro, ngay cả khi Redis private network.
3. Thiết kế các Redis identities: Catalog reader, Catalog writer/invalidator, Order reader và operator. Chỉ ra key/command/channel scopes hợp lý.
4. Phân tích Redis ACL có thể bảo vệ service-to-service nhưng không tự bảo vệ user Alice/Bob trong Spring.
5. Mô tả lý do DNS→IP gây SAN mismatch và cách sửa mà không dùng `verifyPeer=false`.
6. Với Spring Boot 3.x, đề xuất cấu hình `spring.data.redis.ssl.enabled` và secret injection không hardcode.
7. Viết lệnh `redis-cli --tls ... --askpass PING` và giải thích vì sao đây chưa test được toàn bộ permission của `@CacheEvict`.
8. Thiết kế test negative: sai CA, sai hostname, expired certificate, invalid password, denied command, wrong key prefix.
9. Nếu cluster redirect tới IP không nằm trong SAN, phương án sửa topology/cert nào phù hợp?
10. Nếu proxy terminate mTLS rồi dùng Redis user chung, Redis có biết Spring service A hay B không? Tầng nào phải enforce policy?
11. Thiết kế rotation A→B không ngắt dịch vụ, xử lý pool giữ connection cũ và revoke timing.
12. Nếu Order endpoint có `@Cacheable` và authorization trong body method, tại sao hit có thể bỏ qua check? Sửa theo pattern AuthorizedOrderReader.
13. Nếu quyền order bị thu hồi, có nên trả cached grant stale khi Redis/authorization source lỗi không?
14. Khi Redis auth lỗi, nguồn data còn khỏe, lựa chọn failover/fallback nào giữ đúng quyền và hạn chế stampede?
15. Đưa ra dashboard metric/alert về TLS handshake, cert expiry, ACL denied, auth failures, pool reconnect, cross-tenant tests và source latency.
16. Thiết kế lịch rà soát keys/values và backup theo data classification, không coi TLS là encryption at rest.

**Gợi ý:** TLS giải quyết kênh và danh tính endpoint; Redis ACL giải quyết quyền thao tác theo service identity; Spring business authorization giải quyết người dùng và tài nguyên. Các lớp phải phối hợp, không thay thế nhau. Sửa certificate/DNS thay vì tắt verification; bỏ shared admin credential; giữ authz check bên ngoài cached method; kiểm tra toàn bộ topology sau failover.

## 31. Checklist trước khi triển khai

- [ ] Đã vẽ toàn bộ các đoạn kết nối browser→API→Redis/proxy/nodes, xác định nơi kết thúc TLS.
- [ ] Caffeine được hiểu là cache nội bộ JVM, không cần Redis/TLS connection cho local hit.
- [ ] Redis không expose công khai; VPC/firewall/NetworkPolicy chỉ cho workload cần thiết.
- [ ] Mọi Redis network hop theo threat model dùng TLS hoặc biện pháp bảo vệ được duyệt.
- [ ] Client xác minh CA trust chain và hostname SAN; không dùng trust-all hoặc tắt peer verification.
- [ ] TLS versions/ciphers phù hợp runtime/provider policy; certs được theo dõi expiry/rotation.
- [ ] Nếu dùng mTLS, client certificate/private key được cấp và rotate theo workload identity riêng.
- [ ] TLS tại proxy không được coi là mã hóa backend nếu proxy→Redis thực tế plaintext.
- [ ] Redis ACL dùng named users theo service/task, không dùng default/admin cho mọi app.
- [ ] ACL giới hạn key prefixes, lệnh và Pub/Sub channels theo quyền thực tế.
- [ ] Reader không được cấp wildcard write/admin chỉ vì `@Cacheable` chạy trong cùng service.
- [ ] Client/driver commands của `RedisCacheManager`, health checks và invalidator được test với ACL đúng.
- [ ] Redis credentials được cấp từ secret management, không hardcode vào source/config Git.
- [ ] Password/token/private keys không xuất hiện trong URL log, shell args, metrics hoặc tracing.
- [ ] Credential rotation có overlap, canary, rolling reconnect và kế hoạch revoke.
- [ ] TLS/ACL được kiểm tra trên cluster redirects, Sentinel, failover và proxy.
- [ ] Mọi HTTP caller được authenticate/authorize tại app, không phụ thuộc Redis ACL để phân quyền user.
- [ ] `@Cacheable` hit không bỏ qua security check cần thiết ở application boundary.
- [ ] Tenant/scope/schema/locale ảnh hưởng value được phản ánh trong key hoặc projection policy.
- [ ] Cached response nhạy cảm không dùng shared/public HTTP caching sai quy tắc.
- [ ] Cache value/serializer không lưu PII/secret quá mức cần, có encryption at rest/retention phù hợp.
- [ ] Mọi lookup/put/evict kiểm tra cache version/hard deadline theo nghiệp vụ; TLS không thay thế data consistency.
- [ ] Lỗi certificate/auth/ACL không kích hoạt fallback plaintext, admin account hoặc stale permission.
- [ ] Có bounded timeout/retry, circuit breaker, bulkhead nếu Redis unavailable.
- [ ] Readiness/probes xác thực đường kết nối thật với identity đúng, không dùng lệnh phá hoại.
- [ ] Có integration test TLS negative, ACL denied, tenant isolation, secret rotation, failover và revocation.
- [ ] Alert được đặt cho certificate expiry, handshake failures, auth/ACL denials, reconnect storm và pool saturation.
- [ ] Audit logs/metrics được redacted; quyền operator/debug/backup được tách và review định kỳ.

## Kết luận

**Bảo vệ kết nối cache cần đồng thời xác thực danh tính, giới hạn quyền và mã hóa truyền tải.** TLS có kiểm tra CA/hostname giúp Spring nói chuyện với đúng Redis endpoint qua kênh được bảo vệ; mTLS có thể tăng xác thực workload khi được hỗ trợ; Redis ACL giới hạn service được dùng lệnh và key/channel nào. Tuy nhiên Redis thường chỉ thấy **service identity**, không biết người dùng cuối có được đọc dữ liệu tenant nào. Vì vậy authorization nghiệp vụ vẫn phải chạy ở Spring/domain boundary, ngay cả khi `@Cacheable` hit. Quản lý secret/credential rotation, certificate expiry, Sentinel/Cluster redirects, network segmentation và audit cũng quan trọng như bật một thuộc tính SSL. Caffeine/Redis/Spring Cache có thể giảm mạnh độ trễ và tải nguồn, nhưng **một kết nối an toàn không tự chứng minh dữ liệu mới, đúng quyền hoặc hợp lệ cho giao dịch**; cần kiểm tra cả ranh giới bảo mật lẫn cache consistency.
