# Tách cấu hình dung lượng, TTL và kết nối theo môi trường

Một cache chạy tốt ở máy lập trình không có nghĩa sẽ hoạt động an toàn trên production. Máy cá nhân có một JVM, vài trăm keys và Redis local không mật khẩu; production có hàng chục JVM, Redis Cluster, dữ liệu nhiều tenant, yêu cầu TLS, secrets, giới hạn RAM và các nguồn PostgreSQL có ngân sách tải cụ thể. Nếu đưa cùng một file cấu hình chứa `maximumSize=100000`, `TTL=30m` và `redis=localhost:6379` lên mọi môi trường, kết quả có thể là: test không tái hiện được eviction; staging không giống production; production tích trữ dữ liệu quá cũ, làm đầy bộ nhớ; hoặc kết nối nhầm một Redis dùng chung và xóa dữ liệu của hệ thống khác.

Ngược lại, “tách theo môi trường” không phải việc copy bốn file YAML rồi sửa thủ công từng tham số không có kiểm soát. Mục đích là **giữ chung hợp đồng nghiệp vụ và các bất biến an toàn**, nhưng **thay đổi có chủ đích** về dung lượng, TTL vận hành, Redis topology, kết nối, retry, quota và observability theo điều kiện dev/test/staging/prod. Mỗi override phải có nguồn gốc, lý do, ràng buộc kiểm tra và cơ chế phát hành/rollback.

Bài **“Tách cấu hình dung lượng, TTL và kết nối theo môi trường”** thuộc chương **Vận hành**, module **DATA_CACHING**. Mục tiêu của module là thiết kế cache giảm độ trễ và tải nguồn dữ liệu mà vẫn bảo đảm tính đúng đắn, độ mới, dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán; áp dụng **Caffeine, Redis, Spring Cache** và đo hiệu quả vận hành. Chúng ta sẽ xây một hệ thống cấu hình cho cache đa tầng, kiểm tra bằng Spring Boot, triển khai trên môi trường khác nhau và thiết lập runbook khi sự thay đổi cấu hình ảnh hưởng SLO.

## 1. Vì sao cần ba nhóm cấu hình độc lập?

Ba câu hỏi cần câu trả lời riêng:

1. **Dung lượng:** có thể giữ bao nhiêu entries/weight/bytes trong mỗi cache region, JVM và Redis node?
2. **TTL/freshness:** một entry được phép tồn tại và được phép phục vụ trong bao lâu, với quy tắc cập nhật và invalidation nào?
3. **Kết nối:** ứng dụng truy cập backend cache ở đâu, qua topology nào, timeout/pool/TLS/credential nào và xử lý unavailable ra sao?

Ba nhóm tương tác, nhưng không thay thế nhau. Ví dụ:

- Tăng TTL có thể **tăng memory pressure**, không chỉ tăng hit rate.
- Giảm dung lượng có thể gây **eviction/miss storm**, không phải chỉ giảm RAM.
- Tăng Redis command timeout có thể làm **deadline fallback nguồn bị chiếm hết**.
- Chuyển từ Redis standalone sang Cluster cần client cluster-aware, không đơn giản chỉ đổi hostname.
- Cấu hình pool có thể tăng **connection count nhân theo JVM replicas**.
- Tăng local Caffeine size làm tăng RAM **ở từng instance**, khác với Redis shared capacity.

**Cấu hình cache phải được xem như một phần của hợp đồng hiệu năng và tính đúng đắn, không phải thông số tiện tay chỉnh sau deploy.**

## 2. Những bất biến không nên thay đổi chỉ vì môi trường

Một số ràng buộc đến từ nghiệp vụ hoặc bảo mật, không nên “nới lỏng ở prod để tăng hit”:

| Bất biến | Ví dụ | Vì sao phải giữ |
| --- | --- | --- |
| Authorization | Kiểm quyền trước mỗi cache hit | Không rò dữ liệu chéo user/tenant |
| Source of truth | PostgreSQL là nguồn đặt hàng | Redis eviction không xóa sự thật |
| Maximum data age | Giá tham khảo không cũ quá 30 giây | Bảo vệ độ mới |
| Version guard | Không ghi đè revision mới bằng rev cũ | Chống stale fill |
| Tenant-scoped key | Tenant A/B có namespace riêng | Đúng dữ liệu |
| Negative semantics | NOT_FOUND khác CACHE_UNAVAILABLE | Không trả 404 giả |
| Deadline propagation | Request hết hạn thì không retry vô hạn | Bảo vệ tài nguyên |
| Sensitive action | Thanh toán/tồn kho xác minh tại nguồn | Cache không quyết định invariant mạnh |
| Cache security | Không log secret/key chứa PII | Bảo vệ dữ liệu |
| No destructive tests | Không `FLUSHALL` shared Redis | An toàn vận hành |

Ví dụ production có thể dùng TTL vật lý 60 giây thay vì 10 giây trên dev, **nhưng không được vượt hard freshness deadline 30 giây** nếu nghiệp vụ không chấp nhận. Cần ghi rõ **giới hạn nghiệp vụ** khác **TTL lưu trữ vật lý**.

## 3. Những gì có thể thay đổi theo môi trường

| Nhóm | Dev | Test/CI | Staging | Production |
| --- | --- | --- | --- | --- |
| Caffeine maxSize/weight | Nhỏ, dễ quan sát | Nhỏ để ép eviction | Gần prod theo tỉ lệ | Sizing theo workload/RAM |
| TTL vật lý | Ngắn hoặc debug-oriented | Có thể test fake clock | Gần prod để kiểm hành vi | Theo SLO + memory |
| Redis topology | Local standalone | Container cô lập | Cluster tương đồng prod | Managed/HA Cluster |
| Redis TLS/ACL | Có thể local đơn giản | Test cả TLS/ACL cases | Bắt buộc theo policy | Bắt buộc theo policy |
| Connection timeouts | Dễ debug nhưng có trần | Ngắn và deterministic | Theo production SLO | Budget theo p99/deadline |
| Pool settings | Ít connections | Ít, có pressure cases | Representative | Theo replicas/shards/limits |
| Test memory pressure | Cho phép trên instance riêng | Chủ động gây | Trong cluster cô lập | Không chạy destructive load tùy tiện |
| Redis data | Synthetic | Ephemeral | Synthetic/masked | Real, access controlled |
| Metrics/tracing | Verbose có kiểm soát | Assertions/fixtures | Như prod | Sampled/privacy-safe |
| Secrets | Local development store | CI secret injection | Secret manager | Secret manager/rotation |

**Staging phải phản ánh những cơ chế production quan trọng**, nhưng không nhất thiết cùng số GB RAM. Điều cần tương đồng là **topology, policy, loại failover, serialization, security và overload behavior**; quy mô nhỏ có thể đủ nếu test dùng tỷ lệ áp lực tương ứng.

## 4. “Environment” không đồng nghĩa một chuỗi profile tùy ý

Định nghĩa các môi trường rõ:

- **Local dev:** một developer, dữ liệu giả, có thể dùng Redis container standalone.
- **CI unit:** không cần Redis thật, dùng fake/cache instance để test thuật toán và cấu hình.
- **CI integration:** Redis container độc quyền với version/policy được pin; có thể cố tình gây eviction/OOM.
- **Staging:** hệ thống gần production, có network/TLS, ACL, cluster routing và deployment strategy tương tự.
- **Production:** runtime thực, ưu tiên SLO, an toàn dữ liệu, change control và incident response.
- **Ephemeral preview:** tự hủy, namespace riêng, TTL tài nguyên có trần.
- **Disaster recovery (DR):** endpoint/tài nguyên dự phòng có topology và secrets riêng, cần kiểm failover.

Một profile Spring `prod` chỉ là **nhãn cấu hình**, không tự đem lại isolation, TLS hay capacity hợp lý. Phải chứng minh ứng dụng đang kết nối đúng endpoint, account và namespace.

## 5. Phân tách bốn lớp cấu hình

Một mô hình dễ vận hành:

```mermaid
flowchart TD
    C[Business cache contract / invariants] --> P[Cache policy theo region]
    E[Environment overlays] --> R[Runtime resource budgets]
    S[Secret manager & platform endpoints] --> CON[Redis connections / identity]
    P --> A[Validated effective configuration]
    R --> A
    CON --> A
    A --> APP[Spring Boot Caffeine / Redis adapters]
    APP --> MET[Metrics / runtime config fingerprints]
```

**Lớp 1 — Contract:** tenant scope, hard freshness, allowed stale, nguồn có thẩm quyền; có thể là code/tests/policy tài liệu.

**Lớp 2 — Cache-region policy:** productCard, dashboard, negativeLookup có TTL/size/admission/serialization khác nhau.

**Lớp 3 — Environment runtime budgets:** Caffeine RAM theo pod, Redis maxmemory theo node, pool, timeouts, replicas, source quota.

**Lớp 4 — Secret/connectivity:** Redis host, TLS, ACL username/password, cluster nodes, trust store, rotation.

Cấu hình cuối cùng (effective configuration) là **kết quả resolve tất cả layers**. Không nên để một env var ngẫu nhiên có thể phá vỡ hard freshness mà không qua validation.

## 6. Bảng phân loại tham số: cái nào thuộc ứng dụng, cái nào thuộc Redis server?

| Tham số | Thuộc tầng | Kiểm thử tại đâu |
| --- | --- | --- |
| `Caffeine.maximumSize` | JVM cache instance | Unit/component |
| `Caffeine.maximumWeight`/weigher | JVM/cache region | Unit/heap load |
| Caffeine expireAfterWrite | Provider/application | Fake-clock/component |
| Redis `maxmemory` | Redis server/node | Redis integration/ops |
| Redis `maxmemory-policy` | Redis server/node | Redis integration/ops |
| `RedisCacheManager` TTL | App-side cache configuration | Spring integration |
| Cache key prefix | App-side identity/namespace | Unit/integration |
| Redis auth/TLS/network | Platform + client configuration | Staging/production preflight |
| Redis command timeout | Client application | Fault integration |
| Lettuce pool size | Client/application (nếu pooling) | Load test |
| Redis Cluster slot/routing | Cluster + client topology | Cluster integration |
| CacheErrorHandler/fallback | Application | Integration/chaos |
| Source bulkhead | Application/platform | Load test |
| Authz / tenant policy | Security/domain | E2E security test |

**Không tìm `maxmemory-policy` trong annotation `@Cacheable`**, và không kỳ vọng Redis tự đổi TTL của mỗi cache region vì chỉnh `maxmemory`.

## 7. Thiết kế một cấu hình theo cache region thay vì một TTL toàn cục

Một dịch vụ giả định có ba cache:

| Region | Dữ liệu | TTL ví dụ | Capacity ví dụ | Lý do |
| --- | --- | --- | --- | --- |
| `product_card` | Thông tin sản phẩm public trong tenant | L1 5s, L2 20s | L1 20k entries/JVM | Read-heavy, có thể tái nạp |
| `merchant_dashboard` | Tổng hợp doanh thu trong tenant | L1 2s, L2 10s | L1 logical 40 MiB/JVM | Data thay đổi nhanh, payload lớn |
| `negative_product_lookup` | NOT_FOUND đã xác minh từ nguồn | 3s | 2k entries/JVM | Tránh lặp misses, không kéo dài 404 |
| `authorization_decision` | Quyết định quyền nhạy cảm | Cấu hình riêng theo revocation SLO | Giới hạn nhỏ | Không cache ALLOW lâu nếu không kiểm generation |
| `idempotency_marker` | Dấu chống xử lý trùng event | Không xếp vào best-effort eviction pool | Durable semantics | Không thể mất tùy tiện |

**Các con số minh họa**, không phải chuẩn cho mọi ngành. Điểm chính là **TTL/capacity tính theo ý nghĩa data**, sau đó môi trường có thể giảm/bổ sung resource budget nhưng không được đổi semantics.

## 8. Cấu trúc YAML: common policy, environment overlay và secrets riêng

Một cách tổ chức cấu hình logic:

```text
application.yml          -> schema, safe defaults, cache region names
application-dev.yml      -> local Redis endpoint, tiny sizes
application-test.yml     -> ephemeral Redis and deterministic controls
application-staging.yml  -> staging cluster, representative budgets
application-prod.yml     -> production budgets, no credentials
Secret manager           -> Redis password/username, certificate material
Deployment manifest      -> hostnames, replicas, resource limits, source quota
```

Đây chỉ là **mô hình minh họa**, bài không tạo các file này. Tránh để cấu hình production trong common file rồi chỉ hy vọng dev/test override đủ. Nếu thiếu một secret hoặc endpoint production, nên **fail startup** thay vì fallback về localhost.

### Một điều quan trọng

Cùng một ứng dụng có thể dùng Spring profiles, configuration server, Kubernetes ConfigMaps/Secrets, environment variables hoặc GitOps; chọn cơ chế nhất quán và đặt quy tắc precedence rõ. Không nên trộn profile, env var và CLI override mà không biết **effective value thắng cuối cùng**.

## 9. Ví dụ `application.yml` common không chứa credentials

```yaml
spring:
  application:
    name: product-service

app:
  cache:
    schema-version: 3
    enabled: true
    hard-freshness:
      product-card: 30s
      merchant-dashboard: 15s
    regions:
      product-card:
        l1-max-entries: 10000
        l1-ttl: 5s
        l2-ttl: 20s
      merchant-dashboard:
        l1-max-weight: 41943040
        l1-ttl: 2s
        l2-ttl: 10s
      negative-product-lookup:
        l1-max-entries: 2000
        l1-ttl: 3s
        l2-ttl: 3s

  source:
    max-concurrent-loads-per-instance: 8
    max-attempts-per-load: 2
```

**Cần class binding/validation riêng** cho `app.cache` và `app.source`; Spring Boot không hiểu chúng chỉ vì có trong YAML. Các trường `hard-freshness` là **business constraints**; khi đặt L2 TTL thấp hơn hard deadline, phải còn kiểm `asOf`/revision khi đọc.

### Cảnh báo

Một CacheManager dùng chung với Caffeine builder duy nhất có thể áp cùng `maximumSize` cho mọi region. Muốn kích thước khác nhau, cần **tạo native cache per region và đăng ký đúng cache name**, không chỉ khai các keys tùy chỉnh rồi kỳ vọng Spring tự cấu hình.

## 10. Ví dụ `application-dev.yml`: dễ thử nhưng không vô hạn

```yaml
spring:
  config:
    activate:
      on-profile: dev
  data:
    redis:
      host: 127.0.0.1
      port: 6379
      timeout: 500ms
      connect-timeout: 500ms

app:
  cache:
    regions:
      product-card:
        l1-max-entries: 100
        l1-ttl: 2s
        l2-ttl: 5s
      merchant-dashboard:
        l1-max-weight: 1048576
        l1-ttl: 1s
        l2-ttl: 3s
      negative-product-lookup:
        l1-max-entries: 30
        l1-ttl: 1s
        l2-ttl: 1s
  source:
    max-concurrent-loads-per-instance: 2
    max-attempts-per-load: 1
```

Development nhỏ giúp dễ thấy cache cold/expiry/eviction; **không chứng minh capacity production**. Nếu team thường xuyên debug, TTL quá ngắn có thể che logic caching, do đó cần một test profile có khả năng chọn đồng hồ giả và property overrides **trong test**.

Host `127.0.0.1` chỉ hợp lý khi Redis thực chạy trên cùng network namespace hoặc port được map tới máy developer. Với Docker Compose, `redis` có thể là service DNS trong network; tuyệt đối không mặc định localhost hoạt động bên trong pod production.

## 11. Ví dụ `application-test.yml`: container riêng, không hard-code port

```yaml
spring:
  config:
    activate:
      on-profile: test

app:
  cache:
    regions:
      product-card:
        l1-max-entries: 3
        l1-ttl: 60s
        l2-ttl: 60s
      merchant-dashboard:
        l1-max-weight: 8192
        l1-ttl: 60s
        l2-ttl: 60s
      negative-product-lookup:
        l1-max-entries: 2
        l1-ttl: 5s
        l2-ttl: 5s
  source:
    max-concurrent-loads-per-instance: 2
    max-attempts-per-load: 1
```

Test integration nên cấp Redis endpoint **từ container runtime**, ví dụ Testcontainers `@DynamicPropertySource` hoặc một endpoint injected bởi CI. Không khai port chung 6379 nếu nhiều tests chạy song song. Khi ép eviction/OOM, dùng **container/instance độc quyền**, không thay `CONFIG SET maxmemory` trên Redis chung.

### Tách test mục tiêu

- **Unit:** Caffeine fake clock/cache instance, không cần Redis.
- **Integration:** Redis thật cô lập, phiên bản/policy pin.
- **Staging load:** topology production-like và workload tổng hợp, không dùng dữ liệu thật chưa được phê duyệt.

**Không biến một profile test thành môi trường được phép thao tác hủy trên production.**

## 12. Ví dụ `application-staging.yml`: giống cơ chế, khác quy mô

```yaml
spring:
  config:
    activate:
      on-profile: staging
  data:
    redis:
      timeout: 120ms
      connect-timeout: 200ms
      ssl:
        enabled: true

app:
  cache:
    regions:
      product-card:
        l1-max-entries: 5000
        l1-ttl: 5s
        l2-ttl: 20s
      merchant-dashboard:
        l1-max-weight: 20971520
        l1-ttl: 2s
        l2-ttl: 10s
      negative-product-lookup:
        l1-max-entries: 1000
        l1-ttl: 3s
        l2-ttl: 3s
  source:
    max-concurrent-loads-per-instance: 4
    max-attempts-per-load: 2
```

Các phiên bản Spring Boot khác nhau có thể có **property keys và TLS/Redis connection semantics khác**; kiểm metadata của bản Boot thực tế. Trong staging, host/port/Cluster nodes và secrets cần được cung cấp bởi deployment configuration, **không** copy production credentials.

Staging nên kiểm:

- TLS/ACL và secret rotation.
- Redis Cluster `MOVED`/`ASK`, failover.
- Connection pool limits, command timeout.
- Serializer/cache names giống prod.
- Redis `maxmemory-policy` cùng loại với prod.
- Key namespace và invalidation TTL đúng.
- Canary/rolling restart và cold cache.
- Alert behavior, source bulkhead và retry.

## 13. Ví dụ `application-prod.yml`: config vận hành có guardrails

```yaml
spring:
  config:
    activate:
      on-profile: prod
  data:
    redis:
      timeout: 100ms
      connect-timeout: 150ms
      ssl:
        enabled: true

app:
  cache:
    regions:
      product-card:
        l1-max-entries: 20000
        l1-ttl: 5s
        l2-ttl: 20s
      merchant-dashboard:
        l1-max-weight: 41943040
        l1-ttl: 2s
        l2-ttl: 10s
      negative-product-lookup:
        l1-max-entries: 2000
        l1-ttl: 3s
        l2-ttl: 3s
  source:
    max-concurrent-loads-per-instance: 8
    max-attempts-per-load: 2
```

Đây **không phải một cấu hình production được khuyến nghị copy**. Mỗi giá trị phải suy từ:

- Request deadline và p95/p99 cache/backend.
- Redis node RAM và working set.
- JVM heap/cgroup memory limits, số replicas.
- Source safe QPS/concurrency.
- Permission/freshness policy.
- Bảo mật kết nối và network.
- Retry/circuit breaker/single-flight behavior.

**Không để production default Redis localhost, insecure TLS hoặc mật khẩu nằm trong repo.** Thiếu endpoint/credentials đúng cần fail-start rõ ràng khi không thể hoạt động an toàn.

## 14. Nguồn của Redis hostname, username và password

Một deployment pattern:

```text
Application config:
    Spring Data Redis connection policy (timeouts, SSL)
Environment/deployment:
    cluster endpoints, DNS, port, client name
Secret manager:
    ACL user, password, certificate/trust roots
Runtime:
    validated effective settings (redacted)
```

Ví dụ property placeholders nếu hệ thống quản lý secrets đã inject:

```yaml
spring:
  data:
    redis:
      host: ${CACHE_REDIS_HOST}
      port: ${CACHE_REDIS_PORT:6379}
      username: ${CACHE_REDIS_USERNAME}
      password: ${CACHE_REDIS_PASSWORD}
      timeout: ${CACHE_REDIS_COMMAND_TIMEOUT:100ms}
      connect-timeout: ${CACHE_REDIS_CONNECT_TIMEOUT:150ms}
      ssl:
        enabled: true
```

Cú pháp `${...}` là placeholder cấu hình Spring được resolve từ các property sources; những tên biến môi trường trong ví dụ chỉ có giá trị khi hệ thống triển khai thực sự cung cấp chúng.

**Không log resolved values của `password`, truststore contents hoặc full Redis URI có credentials.** Nếu cần audit config drift, xuất **redacted/fingerprinted configuration** chỉ chứa các thông số không nhạy cảm.

## 15. Redis standalone, Sentinel và Cluster là ba cấu hình khác nhau

Một mô hình lựa chọn:

| Topology | Connection config | Đặc điểm vận hành |
| --- | --- | --- |
| Standalone | Host/port hoặc URI | Dev/small deployments, một server |
| Sentinel | Master name + Sentinel endpoints | Failover primary discovery; client support |
| Redis Cluster | Danh sách seed nodes/topology refresh | 16.384 hash slots, MOVED/ASK |
| Managed proxy | Endpoint do provider cung cấp | Cần đọc contract TLS/failover/slot handling |

Không trộn cấu hình `sentinel.master` với `cluster.nodes` chỉ để “đề phòng”. Một ứng dụng nên chọn **một topology rõ** tại runtime và kiểm config không mâu thuẫn.

### Redis Cluster topology không phải một host duy nhất trong mọi kiến trúc

Với client cluster-aware, seed nodes dùng để khám phá topology; các nodes thực tế có thể thay đổi khi failover/reshard. Cần kiểm network routing, TLS hostname validation, DNS, advertised endpoints và client refresh/reconnect. Cấu hình endpoint proxy managed Redis có thể khác; không tự assume proxy là Redis Cluster direct.

**Thay topology giữa môi trường phải được test đúng protocol**, không chỉ kiểm một `PING` thành công.

## 16. Spring Boot Redis property keys cần xác minh theo phiên bản

Các series Spring Boot có thể khác:

- Một số dự án cũ dùng prefix `spring.redis.*`.
- Các phiên bản mới phổ biến dùng `spring.data.redis.*`.
- TLS config có thể ở `ssl.enabled` hoặc nhóm thuộc tính tương ứng theo bản Boot.
- Sentinel/Cluster/lettuce pool metadata cần kiểm version.
- Micrometer metrics và reactive configuration có thể có khác biệt.

Khi nâng framework, đọc **configuration metadata của dependency thực dùng** và chạy integration test. Đừng giữ một YAML cũ không còn binding rồi tưởng timeouts/SSL đã được áp.

### Test cấu hình effective thay vì chỉ grep YAML

Tại runtime có thể kiểm:

```text
redis connectionFactory type
topology mode (standalone/sentinel/cluster)
configured command and connect timeouts
TLS mode / trust policy (redacted)
selected cache names
TTL per region
Caffeine maximumSize/weight per region
source limiter/retry budget
```

**Không phơi password, secret URI hoặc token lên Actuator/public endpoints**. `/actuator/env` và `/actuator/configprops` nếu bật phải có access control/secret sanitization phù hợp.

## 17. Tách Redis connection timeout và command timeout

Một request:

```text
HTTP deadline 250ms
  -> authorization 20ms
  -> L1 GET 1ms
  -> Redis connect/pool/command
  -> fallback source 140ms
  -> response 20ms
```

Nếu Redis command timeout 500ms ở production, request đã hết hạn trước khi fallback. Một policy có thể dành tối đa 40–60ms cho L2 GET, nhưng số chính xác phải đo theo SLO.

Phân biệt:

- **Connect timeout:** thời hạn mở kết nối mới.
- **Command timeout:** thời hạn chờ Redis command.
- **Pool acquire timeout:** thời gian chờ connection từ pool (khi dùng).
- **Overall operation deadline:** toàn logic cache/retry, cần propagate từ HTTP.
- **Source deadline:** thời gian loader còn lại.
- **Retry backoff:** cũng tiêu thời gian trong overall deadline.

**Không mặc định tăng timeout là tăng resilience**. Timeout quá dài có thể giữ threads/connections và làm cache outage lan tới DB.

## 18. Connection pool: tính theo replicas và node, không theo một JVM

Ví dụ:

```text
App replicas                 30 JVM
Lettuce max-active           20 connections / pool
Number of relevant pools     1 per JVM (giả định)
Total potential connections  <=600
```

Nếu Cluster client tạo connections tới nhiều nodes, connections per node và số pool thực tế có thể khác. **Không nhân 30×20 rồi khẳng định đúng Redis client connection count** nếu chưa xem Lettuce/Netty sharing/pooling và topology thật.

Các yếu tố cần đo:

- Connection count per Redis node.
- Active/idle/waiting pool metrics (nếu pooling).
- Pool acquire timeouts.
- Command queue depth/latency.
- Threads/event-loop/CPU.
- Redis maxclients/network limits.
- Autoscaling max replicas và cluster reshard.
- Multiple CacheManagers/ConnectionFactories có tạo duplicate pools hay không.

**Lettuce có thể chia sẻ một kết nối thread-safe cho nhiều operations trong cấu hình phù hợp**; không nên bật pooling chỉ vì “production phải có pool”. Pooling cần thiết trong một số trường hợp (blocking/transaction/dedicated connection) nhưng phải có lý do và load test.

## 19. Redis memory limit là cấu hình server, không phải client pool

Một sơ đồ:

```mermaid
flowchart LR
    APP[Spring Boot: RedisCacheManager TTL] --> CLIENT[Lettuce: connection/pool/timeouts/TLS]
    CLIENT --> NODE[Redis node: maxmemory + eviction policy]
    NODE --> DATA[Keyspace, TTL, evictions]
    APP --> L1[Caffeine: maximumSize/Weight, local TTL]
```

Tăng `lettuce.pool.max-active` không tăng Redis RAM. Tăng Redis `maxmemory` không làm Spring Cache TTL dài hơn. Tăng Caffeine `maximumWeight` không khiến nhiều Redis keys được giữ.

### Kiểm drift cấu hình Redis server

Nếu ops chỉnh:

```text
expected maxmemory-policy = allkeys-lfu
actual node-3 policy      = noeviction
```

thì một shard có thể trả OOM writes khi đầy trong khi các shards khác evict bình thường. Preflight/staging/monitoring cần so **effective Redis server config** với desired state; không chỉ nhìn YAML ứng dụng.

## 20. Redis namespace cần tách environment và application

Một key gợi ý:

```text
prod:catalog:v4:t:tenant-A:product:p42
staging:catalog:v4:t:tenant-A:product:p42
```

Trong lý tưởng, **prod và staging dùng các Redis instances/accounts khác nhau**, không chỉ dựa vào prefix. Key prefix còn là defense in depth để tránh collision khi các dịch vụ share backend một cách có kiểm soát.

Yêu cầu:

- Namespace gồm app/service + environment + region/schema version.
- Tenant/resource/representation scope theo thiết kế security.
- Không chứa raw password/PII.
- Dùng canonical encoding, không concat mơ hồ.
- Redis Cluster hash tags chỉ cho multi-key colocation, không phải tenant security.
- Prefix thay đổi là **cold cache rollout**, phải tính source QPS.
- Cache CLEAR không được xóa toàn bộ namespace của service khác.

**Khác environment phải khác tài nguyên hoặc credentials phù hợp**; một prefix không thể chặn app staging có credential đầy quyền đọc prod keyspace.

## 21. Caffeine L1 capacity là ngân sách nhân theo số JVM

Giả sử:

```text
20 JVM
Caffeine region productCard maximumWeight 40 MiB logical / JVM
Estimated resident bytes / logical byte factor = 1.6 (giả định)
```

L1 logical ceiling:

\[
20\times40 = 800\text{ MiB logical}
\]

Resident footprint minh họa:

\[
800\times1{,}6=1.280\text{ MiB}
\]

Đây chỉ là **mô hình**, không phải Caffeine tự đảm bảo factor 1.6 hay maximumWeight là RAM thật. Phải đo JVM heap và GC bằng workload thật.

### Khi autoscale

Nếu replicas tăng từ 20 lên 40, tổng potential L1 footprint gần gấp đôi; Redis shared memory không tự tăng, nhưng traffic và connections có thể tăng. Những tham số capacity phải được tính **per-JVM, per-tenant, per-Redis-node và cluster-wide** tách biệt.

## 22. Source fallback capacity phải đi cùng config cache

Một hệ thống:

```text
API read QPS          = 30.000/s
Caffeine L1 hit       = 85%
Redis L2 conditional hit = 92%
```

Nguồn bình thường, bỏ qua coalescing/retry:

\[
Q_{L2}=30.000\times(1-0{,}85)=4.500/s
\]

\[
Q_{source}=4.500\times(1-0{,}92)=360/s
\]

Nếu Redis outage:

\[
Q_{\text{fallback candidates}}=4.500/s
\]

Khi thay L1 capacity/TTL, `H_L1` có thể đổi, dẫn tới nguồn chịu tải khác. Vì vậy production config cần đi kèm:

- Source load concurrency limiter.
- Global/cluster source QPS budget.
- Per-attempt timeout và retry limit.
- Single-flight cùng key, failure cooldown.
- Circuit breaker/cache unavailable policy.
- Allowed stale policy theo nghiệp vụ.
- Observability fallback funnel.

**Một change request chỉ sửa `l1-max-entries` nhưng không đánh giá tải nguồn là chưa đủ** đối với service có traffic lớn.

## 23. Phân biệt TTL vật lý và hợp đồng độ mới

Một cached envelope:

```json
{
  "sourceRevision": 42,
  "loadedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:00:30Z",
  "payload": {"productId": "p42", "priceMinor": 250000}
}
```

Có thể có:

- L1 expireAfterWrite = 5s.
- Redis L2 expire = 20s.
- Hard freshness deadline = T+30s.
- Cache entry được put/promote tại T+12s.

Khi promote L2 lên L1 ở T+12s, **không được coi value vừa được nguồn làm mới** và đặt hard deadline mới T+42s. Chỉ TTL vật lý local được chọn theo thời hạn còn lại:

\[
TTL_{L1,\text{effective}}
\le \min(TTL_{L1,\text{configured}},
hardExpiresAt-now)
\]

Nếu Caffeine region dùng fixed expireAfterWrite mà không có expiry per entry, adapter cần **kiểm envelope hardExpiresAt khi đọc** và tránh trả value quá hạn, kể cả entry vật lý còn.

### Biên độ clock skew

Với nhiều JVM, source/server clocks có thể lệch. Nếu freshness SLO nghiêm ngặt, cần một time model đáng tin (source timestamp/monotonic revision, giới hạn clock skew) và không phát lời hứa “exact 30s” nếu hệ thống không bảo đảm đồng hồ.

## 24. TTL khác nhau theo môi trường phải tôn trọng cùng hard bound

Ví dụ:

| Profile | L1 physical TTL | L2 physical TTL | Source hard freshness | Hợp lệ? |
| --- | ---: | ---: | ---: | --- |
| dev | 2s | 5s | 30s | Có |
| test | 60s | 60s | 30s | Chỉ nếu validation chặn usable hit >30s |
| staging | 5s | 20s | 30s | Có |
| prod | 5s | 20s | 30s | Có |
| prod sai | 90s | 180s | 30s | Nguy hiểm nếu không kiểm deadline envelope |

**TTL vật lý dài hơn hard limit không tự động sai** nếu giá trị expired-for-business không bao giờ được trả; nhưng giữ stale bytes tốn RAM và tăng nguy cơ bug. Khi có thể, TTL physical nên được **cap theo hard deadline** để dễ chứng minh.

### Kịch bản test quan trọng

- T0 source value rev42.
- T+25s Redis hit rev42, vẫn trong hard deadline.
- T+31s Redis có thể còn bytes, nhưng adapter phải reject.
- T+32s source rev43 được tải.
- Không phục hồi rev42 từ local L1 chỉ vì L1 TTL reset sau promotion.

## 25. Mỗi loại cache có TTL policy riêng

| Loại kết quả | Freshness/invalidation | Rủi ro nếu TTL quá dài |
| --- | --- | --- |
| ProductCard | Source revision + update event | Giá hiển thị cũ |
| Merchant dashboard | CDC watermark, max age | Số liệu không còn phù hợp |
| Negative NOT_FOUND | Short TTL, invalidate on create | Không thấy object mới |
| Permission ALLOW | Revocation SLO, policy generation | User đã mất quyền vẫn truy cập |
| Stock/checkout critical | Source transaction validation | Bán vượt tồn kho |
| Immutable asset | Content-addressed key | TTL dài có thể phù hợp |
| Idempotency marker | Replay window/durability | Mất marker tạo double effect |
| Lock lease | Ownership token/fencing | TTL không phải cache freshness |

Đừng gom tất cả vào `default-ttl=1h` chỉ vì muốn tối ưu hit rate. Các dữ liệu có **yêu cầu độ mới khác nhau** phải được quản trị riêng. Thay `authorization TTL` theo môi trường cần liên hệ security revocation, không chỉ hiệu năng.

## 26. Spring `CacheManager` cấu hình TTL theo cache name

Với Spring Data Redis, có thể cấu hình TTL theo region bằng `RedisCacheManager`, thay vì một default áp cho mọi cache.

```java
import java.time.Duration;
import java.util.Map;

import org.springframework.cache.CacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
class RedisCachePolicyConfig {
    @Bean("redisCacheManager")
    CacheManager redisCacheManager(RedisConnectionFactory factory) {
        RedisCacheConfiguration base =
            RedisCacheConfiguration.defaultCacheConfig()
                .disableCachingNullValues()
                .prefixCacheNameWith("prod:catalog:v4:");

        return RedisCacheManager.builder(factory)
            .cacheDefaults(base.entryTtl(Duration.ofSeconds(5)))
            .withInitialCacheConfigurations(Map.of(
                "productCard",
                base.entryTtl(Duration.ofSeconds(20)),
                "merchantDashboard",
                base.entryTtl(Duration.ofSeconds(10)),
                "negativeProduct",
                base.entryTtl(Duration.ofSeconds(3))
            ))
            .build();
    }
}
```

**Đây là ví dụ cấu trúc, không phải implementation hoàn chỉnh**: TTL/prefix cần **bind từ validated configuration** theo môi trường, không hard-code `prod` trong một bean chạy mọi profile. Serializer/schema, Redis security, transaction semantics và version Spring Data phải được kiểm. Cấu hình `RedisCacheManager` quyết định TTL **khi put**, còn Redis `maxmemory` là server-side.

### Tên cache chưa cấu hình

Nên quy định cách xử lý cache name lạ: **không âm thầm dùng default TTL dài** với một region mới chứa dữ liệu nhạy cảm. Có thể bật hạn chế tạo cache động theo API/provider hỗ trợ và fail startup nếu một region dùng nhưng không có policy được duyệt.

## 27. Spring Caffeine mỗi region cần một native builder nếu capacity khác nhau

Một `CaffeineCacheManager.setCaffeine(...)` đơn giản thường áp cùng builder cho cache names do manager tạo. Nếu `productCard` giới hạn 20.000 entries còn `merchantDashboard` giới hạn 40 MiB weight, không thể giả manager tự chọn khác nhau từ custom `app.cache.regions`.

Một ví dụ đăng ký native caches:

```java
import java.time.Duration;
import java.util.List;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCache;
import org.springframework.cache.support.SimpleCacheManager;
import org.springframework.context.annotation.Bean;

@Bean("localCacheManager")
CacheManager localCacheManager() {
    Cache<Object, Object> products = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(5))
        .recordStats()
        .build();

    Cache<Object, Object> dashboard = Caffeine.newBuilder()
        .maximumWeight(40L * 1024 * 1024)
        .weigher((Object key, Object value) ->
            calculateLogicalWeight(value))
        .expireAfterWrite(Duration.ofSeconds(2))
        .recordStats()
        .build();

    SimpleCacheManager manager = new SimpleCacheManager();
    manager.setCaches(List.of(
        new CaffeineCache("productCard", products),
        new CaffeineCache("merchantDashboard", dashboard)
    ));
    return manager;
}
```

`calculateLogicalWeight(value)` là hàm **cần triển khai**, có unit test và trọng số không âm/phù hợp API. Đoạn code cần đặt trong `@Configuration` có đầy đủ imports/beans. Đối với production, **thay số hard-coded bằng validated configuration** và không dùng raw mutable DTO có trọng số thay đổi sau put.

**`maximumWeight` tính theo weigher, không phải heap bytes thực**. Một region lớn phải được cân bằng với JVM heap, GC và cgroup RAM.

## 28. `@Cacheable` chỉ cache nếu chọn đúng manager và key scope

Ví dụ:

```java
@Cacheable(
    cacheNames = "productCard",
    cacheManager = "localCacheManager",
    key = "#p0.tenantId().toString() + ':'"
        + " + #p0.productId().toString()"
)
public ProductCard read(ProductKey query) {
    return source.readProduct(
        query.tenantId(), query.productId());
}
```

Cần kiểm:

- Authorization ở một façade luôn chạy **trước cache hit**.
- `ProductKey` chứa tenant/resource/representation cần thiết.
- TTL/capacity áp đúng cache instance từ `localCacheManager`.
- Method gọi qua Spring proxy, không self-invocation.
- Nếu dùng Redis L2, phải có adapter điều phối; hai CacheManagers **không tự tạo tiered cache**.
- Cache miss/error khác domain NOT_FOUND.
- Source fallback có rate/concurrency limit.
- Dùng riêng cache name nếu một region cần behavior khác.

Không vì thay profile từ dev sang prod mà thay đổi **key semantics** hoặc bỏ xác thực tenant.

## 29. ConfigurationProperties: binding kiểu dữ liệu thay vì đọc env var rải rác

Một hướng tốt là bind thành object typed:

```java
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.cache")
public record CachePolicyProperties(
    int schemaVersion,
    boolean enabled,
    RegionSettings productCard,
    RegionSettings merchantDashboard,
    RegionSettings negativeProductLookup
) {
    public record RegionSettings(
        long l1MaxEntries,
        long l1MaxWeight,
        Duration l1Ttl,
        Duration l2Ttl
    ) {}
}
```

Mẫu record trên là **minh họa typing**, không khớp trực tiếp cấu trúc `app.cache.regions.product-card` của YAML phía trên vì map/nested names khác. Một implementation thật phải chọn **một schema binding duy nhất** (ví dụ `Map<String, RegionSettings> regions`) và test effective binding, không copy record này rồi tin Spring tự bind.

### Nguyên tắc

- Prefix rõ, versioned.
- Duration typed thay vì cộng chuỗi `"30s"` thủ công.
- Capacity typed `long` có đơn vị được tài liệu hóa.
- Validation khi bootstrap.
- Không lấy Redis host/password bằng `System.getenv` ở nhiều service classes.
- Không hard-code môi trường bằng `if (profile.equals("prod"))` ở từng cache call.
- Test production/staging profiles có property overrides đúng.

## 30. Ví dụ typed binding khớp schema YAML và kiểm tra khi bootstrap

Một phiên bản khớp cấu trúc `app.cache.regions` hơn:

```java
import java.time.Duration;
import java.util.Map;
import java.util.Objects;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.cache")
public record AppCacheProperties(
    int schemaVersion,
    boolean enabled,
    Map<String, RegionPolicy> regions
) {
    public AppCacheProperties {
        if (schemaVersion < 1) {
            throw new IllegalArgumentException(
                "app.cache.schema-version must be positive");
        }
        regions = Map.copyOf(
            Objects.requireNonNull(regions, "app.cache.regions"));
        if (regions.isEmpty()) {
            throw new IllegalArgumentException("Empty cache region policy");
        }
        regions.forEach((name, policy) -> {
            if (name.isBlank() || policy == null) {
                throw new IllegalArgumentException("Invalid cache region");
            }
            policy.validate(name);
        });
    }

    public record RegionPolicy(
        Long l1MaxEntries,
        Long l1MaxWeight,
        Duration l1Ttl,
        Duration l2Ttl
    ) {
        public void validate(String name) {
            if (l1Ttl == null || l2Ttl == null
                    || l1Ttl.isNegative() || l1Ttl.isZero()
                    || l2Ttl.isNegative() || l2Ttl.isZero()) {
                throw new IllegalArgumentException(
                    "Invalid TTL for cache region " + name);
            }

            boolean byEntries =
                l1MaxEntries != null && l1MaxEntries > 0;
            boolean byWeight =
                l1MaxWeight != null && l1MaxWeight > 0;

            if (byEntries == byWeight) {
                throw new IllegalArgumentException(
                    "Exactly one L1 capacity mode required for " + name);
            }
            if ((l1MaxEntries != null && l1MaxEntries <= 0)
                    || (l1MaxWeight != null && l1MaxWeight <= 0)) {
                throw new IllegalArgumentException(
                    "Non-positive L1 capacity for " + name);
            }
        }
    }
}
```

Cấu hình này có thể map key `product-card` thành một entry trong `Map<String, RegionPolicy>`, đồng thời map `l1-max-entries` thành property Java `l1MaxEntries` theo relaxed binding (cần test đúng Spring Boot version).

### Cần bổ sung gì trong ứng dụng thật?

- Kích hoạt `@ConfigurationPropertiesScan` hoặc `@EnableConfigurationProperties(AppCacheProperties.class)`.
- Validate **region names allowlist** để không tự động tạo cache tùy tên ngoài dự kiến.
- Validate expected regions `product-card`, `merchant-dashboard`, `negative-product-lookup` đều tồn tại.
- Validate hard business freshness và TTL caps riêng.
- Validate `l1MaxWeight` không quá resource RAM/per-pod budget theo sizing policy.
- Validate booleans/empty values/unknown properties theo quy tắc.
- Không log trực tiếp cả configuration object nếu chứa secrets (ví dụ khác).
- Test từ YAML/profile thật, không chỉ unit test constructor.

**Cấu hình parse thành công chưa đồng nghĩa hợp lệ về nghiệp vụ**. Ví dụ TTL 90 phút parse tốt nhưng giá chỉ được stale 30 giây.

## 31. Ràng buộc chéo giữa TTL, capacity và nguồn

Một validation service nên kiểm các điều kiện:

\[
TTL_{L1} \le TTL_{\text{hard}}
\]

\[
TTL_{L2} \le TTL_{\text{hard}}
\]

\[
N_{\text{replicas,max}}\times
M_{L1,\text{estimated}} \le
M_{\text{cluster budget}}
\]

\[
Q_{\text{source physical attempts, p99}}
\le Q_{\text{source allowed}}
\]

Hai bất đẳng thức đầu có thể yêu cầu **runtime envelope validation** nếu physical TTL dài hơn hard freshness theo thiết kế. Bất đẳng thức cuối phải được **đo với traffic thực hoặc workload đại diện**, không thể chứng minh chỉ bằng YAML.

### Ví dụ chính sách validation

```text
productCard:
    business maxAge = 30 seconds
    configured L2 TTL = 20 seconds
    configured L1 TTL = 5 seconds
    -> PASS

negativeProduct:
    negative maxAge = 5 seconds
    configured L2 TTL = 15 seconds
    -> FAIL unless adapter independently enforces maxAge

authorizationDecision:
    revocation objective = 2 seconds
    L1 ALLOW TTL = 1 minute
    generation source not rechecked
    -> FAIL
```

Không nên để “không parse được cấu hình” thành silently disable cache nếu điều đó có thể làm toàn bộ requests đổ xuống DB. Với những phụ thuộc quan trọng, **fail startup có thông báo rõ** hoặc có explicit guarded degraded mode.

## 32. Kiểm tra thông số theo đơn vị, tránh nhầm byte, MiB và milliseconds

Lỗi cấu hình hay gặp:

```text
max-weight: 40             # Người viết nghĩ 40 MiB
max-weight: 41943040       # 40 MiB nếu đơn vị là byte logical
timeout: 500               # milliseconds? seconds? unit binding?
ttl: 30                    # 30 seconds hay 30 minutes?
```

Quy ước tốt:

- Duration properties dùng `5s`, `150ms`, `2m`.
- Memory properties đặt tên rõ `max-weight-bytes` hoặc metadata units.
- Redis memory quota dùng format mà backend chấp nhận và theo Redis instance.
- Nếu dùng `@DataSizeUnit` hoặc typed `DataSize`, kiểm framework binding/version.
- Caffeine weigher phải dùng cùng đơn vị với `maximumWeight`.
- Không tự dùng `long x * 1024 * 1024` nếu có nguy cơ overflow.
- Giới hạn max/min hợp lý, không chỉ kiểm `> 0`.
- Các unit test round-trip cả large values và boundary.

### Test cấu hình sai

```text
TTL = "-5s"                 -> startup must fail
maxEntries = 0              -> startup must fail
maxWeight = 0               -> startup must fail
maxEntries + maxWeight both -> startup must fail
Redis TLS = false in prod   -> policy check must fail
Redis host = localhost prod -> policy check must fail
source bulkhead = -1        -> startup must fail
```

**Nhầm đơn vị là nguyên nhân vận hành thực**, không chỉ vấn đề style YAML.

## 33. Cấu hình kết nối không được gắn cứng với cache data policy

Một anti-pattern:

```java
if (environment.equals("prod")) {
    redisHost = "redis-prod.internal";
    productTtl = Duration.ofHours(1);
    maxEntries = 100000;
} else {
    redisHost = "localhost";
    productTtl = Duration.ofSeconds(5);
    maxEntries = 1000;
}
```

Mã trên ghép **topology, TTL nghiệp vụ và dung lượng** thành một nhánh điều kiện. Khi thêm staging/DR, người vận hành phải chỉnh code thay vì một validated config.

Một hướng tốt:

```text
RedisConnectionProperties:
    topology, endpoint, TLS, credentials reference,
    connect timeout, command timeout, pool

CacheRegionPolicy:
    region, key schema, TTL, max count/weight, admission

SourceFallbackPolicy:
    retry budget, source permits, deadlines, circuit breaker
```

Sau đó mỗi môi trường override từng nhóm **độc lập** theo lý do của nó, không thay hard security semantics.

## 34. Secret injection: không đặt mật khẩu ở `application-prod.yml`

Không nên:

```yaml
spring:
  data:
    redis:
      password: "my-prod-redis-password"
```

Lý do:

- Secret nằm trong Git history/CI logs.
- Người đọc repository không nhất thiết được quyền backend.
- Rotation đòi thay source và redeploy rườm rà.
- Một số hệ thống logging in resolved properties nếu config không được mask.
- Staging có thể vô tình dùng cùng production credential.

Đúng hơn là:

- Secret manager cấp credential theo môi trường và workload identity.
- TLS và hostname verification theo policy.
- ACL scope cho Redis commands/keys đủ dùng.
- Rotation có kế hoạch reconnect, overlap/cutover và test.
- Audit thay đổi secrets qua platform.
- Không xuất secret vào metrics/trace/Actuator/log.
- Test không có credential thì fail có kiểm soát, không tự chuyển sang Redis không auth.

**Một env var cũng là secret-bearing channel**, cần bảo vệ quyền đọc process/config và cách CI/CD inject; không coi env vars tự động bí mật.

## 35. TLS và trust store cần được kiểm ở runtime

Bật một flag `ssl.enabled: true` không đủ nếu:

- Endpoint/certificate hostname không khớp.
- Trust store bị đặt sai.
- Proxy/LB yêu cầu SNI.
- Redis Cluster advertise nodes không thể kết nối qua TLS route.
- Client tắt certificate validation ở dev rồi copy sang prod.
- Certificate rotation chưa được thử.
- Managed Redis có contract TLS khác.

Một production preflight cần xác minh:

```text
TLS enabled? true
Certificate validation enabled? true
Endpoint name verified? true
Trust roots valid/current? true
Redis ACL credential present? yes (redacted)
Connection mode matches backend topology? yes
Command timeout within request budget? yes
```

**Không bật insecure trust-all để “chữa” lỗi chứng chỉ**. Hãy sửa cấu hình PKI/hostname và kiểm đường đi network.

## 36. Redis ACL theo service và namespace

Trong Redis, ACL có thể hạn chế quyền sử dụng commands/key patterns theo deployment. Tuy nhiên:

- Key prefix là logical partition, không tự cấp quyền.
- Redis Cluster hash tag chỉ co-location, không phải ACL.
- Một service credential được phép `GET/SET` mọi key có thể đọc data của service khác nếu namespace dùng chung.
- Một config sai cache key có thể xóa key quan trọng khi `@CacheEvict`.
- Redis snapshots/backups và admin credentials vẫn là đường truy cập cần kiểm soát.

### Tách theo môi trường

```text
dev principal     -> dev Redis instance / least privilege
test principal    -> ephemeral test Redis instance
staging principal -> staging Redis service and prefix
prod principal    -> prod Redis cluster and designated key patterns
```

Nếu cùng backend phục vụ nhiều tenants, application authorization và scoped key vẫn là bắt buộc. Redis ACL thường phân quyền theo application/service, **không tự xác minh người dùng tenant trong JWT**.

## 37. Connection pool exhaustion là một failure mode cần có config riêng

Ví dụ:

```text
30 JVM
per-JVM max connections (assumed) = 25
potential connections = 750
Redis server maxclients = 1000
additional jobs/admin connections = 400
```

Tổng ước tính 1.150 có thể vượt `maxclients`, gây connection errors. Đây chỉ là mô hình minh họa khi mỗi JVM thực sự dùng pool 25 connections; Lettuce thực có thể chia sẻ connection tùy thao tác và Cluster topology.

Cần test:

- Pool-acquire wait/timeout.
- Startup burst khi nhiều pods kết nối cùng lúc.
- Reconnect/failover khi node đổi.
- Connection leaks hoặc blocked operations.
- HPA tăng replicas.
- Số ConnectionFactories/CacheManagers trong service.
- Redis server rejected connections.
- Tác động tới HTTP p99 và source fallback.

**Một pool lớn có thể tăng overload**, không phải lúc nào cũng làm Redis nhanh hơn. Giới hạn theo traffic/command throughput và topology thực.

## 38. Timeout, retry và circuit breaker phải có cấu hình liên quan

Một ví dụ chính sách:

```yaml
app:
  cache-resilience:
    redis-read:
      max-attempts: 2
      overall-budget: 80ms
      jitter-enabled: true
    source-fallback:
      max-concurrent-loads-per-instance: 8
      max-attempts: 1
      max-queue-wait: 10ms
```

Đây là schema **tùy chỉnh cần binding và implementation**, không phải cấu hình tự áp vào Spring/Lettuce hoặc Resilience4j.

### Phải kiểm những gì?

- `maxAttempts` là **tổng số lượt gồm lần đầu**.
- Driver có retry/redirect nội bộ không?
- Connect/command timeout mỗi attempt có nằm trong overall budget?
- Tổng delay+attempt không vượt HTTP deadline.
- Source fallback được limiter bảo vệ khi Redis error.
- Circuit breaker OPEN có giảm Redis attempts?
- Một cache PUT lỗi có cần retry không hay best-effort?
- EVICT after commit có durable retry/consistency protocol không?
- Không retry `INCRBY` mù khi timeout sau side effect.

**Đổi Redis timeout mà không đổi retry/fallback policy có thể tạo bug thời gian và tải nguồn**.

## 39. Cấu hình disable cache cần có chế độ an toàn

Có lúc phải tắt cache:

- Phát hiện cross-tenant cache key collision.
- Schema serialization không tương thích.
- Redis bị lỗi kéo dài.
- Invalidation pipeline chưa an toàn.
- Cần route critical reads tới nguồn để điều tra.

Nhưng `app.cache.enabled=false` **không đồng nghĩa nguồn chịu được toàn bộ traffic**. Nếu 30.000 QPS trước đó có 99% cache hit, bypass có thể tạo gần 30.000 source queries/s nếu không limit.

### Định nghĩa các chế độ

| Mode | Đường đọc | Điều kiện |
| --- | --- | --- |
| `NORMAL` | L1→L2→source | Trạng thái thường |
| `BYPASS_L2` | L1→source có giới hạn | Redis unavailable/sai schema |
| `BYPASS_ALL` | Source có giới hạn | Cache data có lỗi security/correctness |
| `READ_ONLY_CACHE` | Cho GET, hạn chế PUT | Phải thận trọng freshness/evict |
| `DEGRADED` | Stale trong contract hoặc 503 | Nguồn quá tải |
| `DISABLED_UNSAFE_REGION` | Fail-safe với region nhạy cảm | Không lấy data sai để tăng 200 |

Các mode là **mẫu orchestration ứng dụng**, không phải modes có sẵn trong Spring Cache abstraction. Chuyển mode phải có owner, audit, TTL của flag, safe defaults và runbook; không mở rộng quyền authorization khi bypass.

## 40. Phân biệt restart-required và dynamically changeable config

Không phải mọi thay đổi có thể áp “hot”:

| Thành phần | Tác động thay đổi | Chiến lược |
| --- | --- | --- |
| Caffeine maximumSize/Weight | Có thể có policy API thay trực tiếp, nhưng adapter/controller phải quản lý | Pin/version và test |
| Caffeine TTL fixed builder | Cần rebuild cache hoặc expiry policy hỗ trợ chỉnh | Rolling restart, cache generation |
| RedisCacheManager TTL | Thường áp cho writes mới theo cấu hình/bean | Restart/refresh bean có kiểm soát |
| Redis key prefix/schema | Tạo namespace logic mới | Migration/warmup |
| Redis connection credentials | Reconnect/rotation | Coordinated secret rotation |
| Redis topology endpoints | Topology refresh/client recreation | Canary/failover testing |
| Redis server `maxmemory` | Server-side resource policy | Controlled infrastructure change |
| Redis server eviction policy | Tác động toàn keyspace instance | Change control, pressure testing |
| Source bulkhead permits | Có thể dynamic nếu implementation hỗ trợ | Validate and guard budget |

### TTL change không sửa các key đã tồn tại ngay

Nếu trước đó Redis `SET EX 300`, đổi config TTL 30s **không tự làm tất cả keys cũ hết hạn sau 30s**. New writes có thể dùng 30s, old keys vẫn mang expiry cũ.

Nếu chính sách yêu cầu giới hạn tuổi mới áp ngay:

- Giữ hard deadline trong envelope và enforce trên GET.
- Bump cache schema/generation có controlled warmup.
- Targeted invalidate theo cache region.
- Có migration script an toàn **chỉ nếu được phê duyệt**.
- Không mặc định `FLUSHALL` trên shared Redis.

**Một config change có thể có giai đoạn pha trộn old/new entries**, phải được mô tả trong rollout plan.

## 41. Dynamic refresh không được tạo trạng thái nửa cũ nửa mới

Ví dụ một runtime hot-refresh đổi:

```text
Region productCard:
    l1TTL: 5s -> 15s
    l2TTL: 20s -> 60s
    hard freshness: 30s
```

Nếu một bean nhận TTL mới nhưng bean khác vẫn dùng hard deadline cũ, có thể sinh hành vi lạ. Nguy cơ lớn hơn nếu:

- ConnectionFactory đổi endpoint trước CacheManager.
- Cache key prefix đổi nhưng EVICT path vẫn dùng prefix cũ.
- Một JVM đã cập nhật config, JVM khác chưa.
- Request đang in-flight sử dụng lẫn policy cũ/mới.
- Metrics labels không đánh dấu config revision.
- Một cache tier mới mở namespace trước khi source limiter được điều chỉnh.

### Định hướng

- Có **config revision/epoch** cho một tập thay đổi có liên quan.
- Validate full snapshot trước khi activate.
- Swap các components liên quan theo strategy atomic ở scope ứng dụng hoặc rolling release có backward compatibility.
- Không giả một `@RefreshScope` giải quyết mọi side effects/reconnect/old entries.
- Có rollback strategy với behavior khi keyspace có cả version cũ/mới.

**Một hệ thống đang chạy với hai config revisions là bình thường trong rolling deployment**, nhưng phải được thiết kế trước và kiểm thử.

## 42. Quy trình phát hành thay đổi capacity

Ví dụ muốn nâng `productCard L1 maxEntries` từ 20.000 lên 40.000:

1. Ghi problem statement: eviction quá nhiều hay source tải cao?
2. Đo current entries, hit/miss, source QPS, object sizes, heap/GC.
3. Ước lượng memory delta **per JVM** và số replicas lớn nhất.
4. Kiểm pod/container memory limits và restart/OOMKill risk.
5. Dùng staging/load test với distribution tương tự.
6. Chọn canary subset pods có config mới.
7. Đo delta hit rate, heap/GC/p99, Redis traffic, DB load.
8. Theo dõi ít nhất một workload cycle có ý nghĩa.
9. Rollout có giới hạn, không restart toàn bộ pods đồng thời.
10. Nếu GC/heap xấu, rollback; kiểm source impact do cold restarts.
11. Cập nhật desired state/config revision và tài liệu.
12. Sau rollout, kiểm effective configuration trên tất cả replicas.

**Tăng size không chắc tăng hit đáng kể**, đặc biệt khi keys ít reuse hoặc payload quá lớn. Hãy dùng capacity–hit–source curve, không chỉ memory còn trống.

## 43. Quy trình phát hành thay đổi TTL

Ví dụ muốn tăng Redis `productCard` TTL 20s→120s:

1. Xác minh business hard freshness. Nếu max age=30s, cấu hình 120s chỉ có thể chấp nhận nếu adapter chặn value quá 30s.
2. Đo current L2 misses, source QPS, eviction pressure.
3. Ước lượng key residency/memory tăng.
4. Xác định invalidation sau update có reliable không.
5. Xác định old keys, TTL cũ/new keys, per-region migration.
6. Thử stale scenario sau DB commit, event lag, Redis PUT timeout.
7. Có monitoring `served_data_age_seconds`, revision gap.
8. Canary TTL mới với config revision rõ.
9. Dừng rollout nếu memory pressure, stale served hoặc source SLO giảm.
10. Rollback không giả old keys tự đổi TTL: cần hard deadline/generation strategy.

### TTL dài không chữa cache stampede mọi lúc

Dữ liệu có một thời điểm đồng loạt expire có thể vẫn tạo burst ngay cả với TTL dài. Cân nhắc soft refresh, jitter áp vào **physical TTL** khi contract cho phép, admission, single-flight và source bulkhead.

**Jitter không được làm hard deadline vượt giới hạn nghiệp vụ**, và `RedisCacheManager` không mặc định cung cấp một per-entry TTL jitter policy cho mọi provider/version.

## 44. Quy trình đổi Redis endpoint hoặc topology

Một migration từ standalone sang Cluster không nên chỉ sửa `host`. Các bước:

1. Review client mode hỗ trợ topology mới.
2. Kiểm Redis Cluster slot routing, MOVED/ASK, key hash tags.
3. Kiểm TLS/ACL/certificates giữa nodes.
4. Chọn serialization/key prefix/generation migration.
5. Xác định semantics khi cache cold ở Cluster mới.
6. Sizing maxmemory/policy **per shard**, không dùng total cluster RAM giả.
7. Dùng canary với read/write test keys và negative cache.
8. Kiểm cache GET nil vs timeout/CLUSTERDOWN.
9. Kiểm source protection khi cache chưa warm.
10. Đo client reconnect, redis command errors và per-node latency.
11. Có rollback endpoint với dữ liệu cache cũ **chỉ nếu còn hợp lệ**.
12. Không coi replication/backup của Redis cache là nguồn nghiệp vụ.

### Những thứ có thể gãy

- Lua multi-key scripts cần keys cùng hash slot.
- Client cấu hình một node như standalone không route được slots.
- DNS/advertised addresses unreachable.
- Connections/pools tăng theo số nodes.
- Redis ACL/trust store khác.
- Latency/failover behavior khác.
- Source load tăng đột biến khi prefix mới chưa được warm.

**Connectivity preflight phải có functional GET/SET/DEL test ở namespace an toàn**, không chỉ TCP connect.

## 45. Canary và rollback: phải tính cả việc làm lạnh cache

Một rollout config mới có thể:

```text
Deployment A:
    key prefix v3, Redis warm
Deployment B canary:
    key prefix v4, Redis cold
```

Nếu 10% traffic vào canary B, phần đó có thể tạo nhiều source loads dù B không lỗi. Rollback B về A có thể giúp hit rate hồi, nhưng nếu key v3 đã chứa data stale vượt hard deadline thì không nên reuse.

### Canary guardrails

- Cache usable hit ratio.
- API p95/p99.
- Redis GET/SET error rate.
- Actual source physical queries.
- Source limiter rejections.
- Caffeine JVM heap/GC.
- Redis memory/eviction per shard.
- Stale served/minRevision unmet.
- Tenant scope mismatch.
- Config revision adoption.

**Không đẩy 100% traffic trước khi kiểm nguồn còn headroom cho cold cache**. Nếu code đổi schema/value format, rollback compatibility phải được đánh giá riêng.

## 46. Hướng kiểm thử cấu hình dev/test/staging/prod

Một bộ tests:

| Test | Dev | Test/CI | Staging | Prod preflight |
| --- | --- | --- | --- | --- |
| Config binding + validation | Có | Bắt buộc | Có | Bắt buộc |
| TTL/hard freshness cap | Có | Bắt buộc | Có | Bắt buộc |
| Per-cache region size/weight | Có | Bắt buộc | Có | Startup/effective checks |
| Redis endpoint identity | Local | Testcontainer | Staging-only | Prod-only |
| Redis TLS/ACL | Theo local | Cases có/không | Bắt buộc | Bắt buộc |
| Redis Cluster failover | Không nhất thiết | Nightly container | Bắt buộc | Planned game day |
| `maxmemory-policy` pressure | Có trên test Redis | Bắt buộc cô lập | Isolated test cluster | Không destructive |
| GET timeout fallback | Có | Bắt buộc | Chaos controlled | Monitor |
| Key namespace/tenant | Có | Bắt buộc | Bắt buộc | E2E audit |
| Source max load budget | Mock/synthetic | Load tests | Load tests | Alert |
| Secret rotation | Không dùng prod secret | Mock/test | Thử thật | Controlled rollout |
| Config drift detection | Tùy | Contract test | Có | Bắt buộc |
| Canary/rollback | Local sim | Pipeline test | Rehearsal | Change management |

**Production không phải phòng thí nghiệm để chủ động làm Redis hết RAM**. Dùng staging/ephemeral cluster và game day có kế hoạch khi được phê duyệt.

## 47. Spring test: xác nhận property binding và fail-fast

Một bài test minh họa dùng `ApplicationContextRunner` hoặc `@SpringBootTest`. Ví dụ logic cho validator:

```java
import java.time.Duration;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

@Test
void rejectsRegionWithInvalidTtl() {
    var invalid = new AppCacheProperties.RegionPolicy(
        100L, null,
        Duration.ofSeconds(-1),
        Duration.ofSeconds(20)
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> new AppCacheProperties(
            3, true, Map.of("product-card", invalid)
        )
    );
}
```

Đây là **test constructor validation**, chưa chứng minh Spring bind được YAML. Phải có test với `ApplicationContextRunner` và properties theo tên thật:

```text
app.cache.schema-version=3
app.cache.regions.product-card.l1-max-entries=100
app.cache.regions.product-card.l1-ttl=5s
app.cache.regions.product-card.l2-ttl=20s
```

Sau khi context start, assert:

- Key `product-card` có trong map.
- `l1MaxEntries==100`.
- `l1Ttl==PT5S`.
- `l2Ttl==PT20S`.
- Bean CacheManager thực chọn policies này.
- Tình huống bỏ TTL hoặc dùng negative TTL làm startup fail.

**Test constructor và test Spring configuration binding là hai test khác nhau**, cả hai đều có giá trị.

## 48. Integration test: mỗi profile trỏ đúng Redis backend

Một test cấu hình có thể dùng containers riêng biệt:

```text
Container A: Redis for test/dev simulation
Container B: Redis for staging-like simulation

Start Spring app with profile=test:
    app writes safe test key K
    assert K present in Container A
    assert K absent in Container B

Start Spring app with profile=staging-like:
    app writes safe test key K2
    assert K2 present in Container B
    assert K2 absent in Container A
```

Không dùng **production endpoint** trong test. Để tránh phụ thuộc external DNS/credentials, inject endpoints qua `@DynamicPropertySource` hoặc test-specific property overrides.

### Cần xác minh những hành vi gì?

- ConnectionFactory tạo kết nối đúng host/port/topology.
- Cache GET/SET có namespace đúng.
- TTL theo cache region.
- Serializer qua round-trip.
- Credential/TLS test đúng chính sách.
- Fail startup nếu thiếu endpoint ở profile yêu cầu.
- Không fallback về Redis localhost production khi env var thiếu.
- App có quyền vừa đủ, không dùng credential admin để che lỗi.

**Kiểm connection chỉ bằng một ping chưa đủ** nếu cache PUT dùng serialization/prefix/ACL khác.

## 49. Test Redis server memory policy riêng với client config

Trong isolated Redis test node:

```text
maxmemory = 64 MiB
maxmemory-policy = allkeys-lfu

Run app profile=staging-like:
    write enough test values under test prefix
    verify evicted_keys delta >0
    verify reload source works
    verify memory/latency within test bounds
```

Sau đó isolated test `noeviction`:

```text
maxmemory = 64 MiB
maxmemory-policy = noeviction

Write until an allocating SET fails:
    cache PUT error is recorded
    source value is not turned into NOT_FOUND
    retry is bounded, not infinite
```

Một số Redis operations vẫn hoạt động dù near maxmemory; không assert mọi GET/SET cùng lỗi. Và khi `volatile-*` chỉ các keys có TTL là eviction candidates.

**Không chỉnh Redis server policy qua app config giả** rồi tưởng nó có hiệu lực. Test phải kiểm `CONFIG GET`/`INFO` của Redis test instance tương ứng hoặc provider-supported configuration retrieval.

## 50. Observability: báo hiệu effective config mà không lộ secret

Khi incident, cần trả lời:

```text
Service product-service:
    profile=prod
    deployment revision=v1.42.7
    cache policy epoch=2026-12-05-a
    productCard.l1MaxEntries=20000
    productCard.l1Ttl=5s
    productCard.l2Ttl=20s
    redis.mode=cluster
    redis.tls=true
    redis.commandTimeout=100ms
    source.maxConcurrentLoads=8
    redis.user/password=REDACTED
```

Các giá trị có thể được trình bày qua **restricted diagnostics**, metrics cho small finite dimensions hoặc logs startup được redact.

### Cardinality

Không tạo Prometheus label `configEpoch` mới mỗi lần sửa config nếu cardinality không được quản lý; có thể giữ một gauge/info metric một time series active per deployment với bounded labels hoặc dùng deployment metadata ngoài metrics. Không đặt raw endpoint/password, tenant/user IDs làm labels.

### Metrics cần đọc cùng policy

- `cache_lookup_total{tier,region,outcome}`.
- Caffeine entry/weight/evictions, JVM heap/GC.
- Redis memory/evicted_keys/expired_keys per shard.
- Redis GET/PUT timeout/errors.
- Fallback requested/admitted/rejected.
- Source actual QPS/inflight/pool wait.
- API p95/p99, 5xx/degraded.
- Freshness/revision lag.
- Cache scope mismatches/security indicators.

**Một config có thể đúng cú pháp nhưng không đạt SLO khi workload đổi**, nên monitoring luôn cần sau startup.

## 51. Tính toán source pressure khi giảm cache capacity

Giả sử:

```text
Before:
    API QPS = 40.000/s
    L1 hit = 92%
    L2 conditional hit = 95%
    Source safe QPS = 500/s

After change:
    L1 size halved
    Observed L1 hit drops to 80%
    L2 conditional hit remains 95%
```

Ban đầu:

\[
Q_{\text{source,before}}
=40.000(1-0{,}92)(1-0{,}95)
=160/s
\]

Sau đổi:

\[
Q_{\text{source,after}}
=40.000(1-0{,}80)(1-0{,}95)
=400/s
\]

Còn headroom 100/s nếu nguồn thực giữ ngân sách 500/s. Nếu Redis outage:

\[
Q_{\text{fallback candidates}}
=40.000\times0{,}20=8.000/s
\]

Có thể vượt budget **16 lần** nếu không limiter/coalescing. Do đó việc giảm RAM L1 để tiết kiệm chi phí phải đi kèm kiểm **source fallback capacity** và hành vi khi Redis không dùng được.

### Một phép đo tốt hơn

Dùng source **physical attempt** metrics, không chỉ phép tính candidates. Một request có thể cần nhiều queries, hoặc 1.000 requests cùng key được coalesce thành một load; retries có thể tăng số physical attempts.

## 52. Tính toán Caffeine RAM theo replicas và policy

Giả sử `merchantDashboard` dùng `maxWeight=40 MiB logical/JVM` và hệ thống có 30 JVM:

\[
M_{\text{logical,L1,max}}
=30\times40=1.200\ \mathrm{MiB}
\]

Nếu đo được resident footprint factor trung bình 1.8 (giả định riêng):

\[
M_{\text{resident,estimate}}
\approx1.200\times1{,}8=2.160\ \mathrm{MiB}
\]

Đây **không phải giới hạn thật**, vì Caffeine logical weigher có thể không phản ánh object graph, peak allocations và other heap usage.

### Khi tăng replicas

Một autoscaling lên 60 JVM có thể làm tổng L1 budget lý thuyết tăng gấp đôi, dù traffic tổng không đổi. Cần chọn policy per JVM theo:

- Hot set locality mỗi instance.
- Available heap/cgroup limit.
- GC/p99.
- Number of replicas min/max.
- Redis traffic reduction.
- Cost/availability tradeoff.

**Dùng maxWeight 40 MiB không có nghĩa tiến trình chỉ dùng 40 MiB RAM.**

## 53. Capacity Redis Cluster phải tính theo shard

Ví dụ:

```text
Redis Cluster: 3 master shards
Each master maxmemory: 4 GiB
Nominal aggregate master maxmemory: 12 GiB
Shard #1 used: 3.9 GiB
Shard #2 used: 2.0 GiB
Shard #3 used: 2.0 GiB
```

Dù tổng đang dùng khoảng 7.9/12 GiB, shard #1 **gần đầy**, có thể evict/write-error trước các shards khác.

Các khả năng:

- Hash tags co-locate quá nhiều tenant/product keys.
- Một tập hot keys tập trung vào số slots nhất định.
- Shard #1 có payload values lớn hơn.
- Reshard/failover/replica buffers khiến memory behavior thay đổi.
- Source fallback tập trung theo region/tenant, không đồng đều.

### Điều chỉnh

- Kiểm key distribution và hash tag scope.
- Sizing per-shard headroom.
- Xem reshuffling/reshard an toàn.
- Admission/region separation.
- Không khẳng định Redis Cluster tự cân bằng keys theo RAM bytes.
- Đo per-node `used_memory`, `evicted_keys`, `maxmemory-policy`.

**Cluster topology và memory budget phải được kiểm cùng nhau**, không suy từ tổng RAM.

## 54. Key namespace migration không được phá tenant isolation

Một rollout:

```text
old prefix: prod:catalog:v3:
new prefix: prod:catalog:v4:
```

Có thể cần đổi khi:

- Thay serialization/schema.
- Thay logical key dimensions.
- Thay cách cache representation theo permission scope.
- Đổi TTL/freshness policy tới mức entries cũ không còn hợp lệ.

Tuy nhiên, **không tạo prefix kiểu `prod:{tenantId}` nếu tenantId lấy từ header chưa authorize**. Key cần được xây từ authorized tenant/resource/audience.

### Negative caching

Nếu v3 cached NOT_FOUND theo `tenant A` mà v4 bỏ tenant scope, một negative response có thể chặn access hợp lệ của tenant B. Migration phải có tests:

- Same resource ID ở hai tenants.
- U1/U2 với role khác nhau.
- Cache HIT sau revoke.
- Negative results.
- Source version/minRevision.
- Stale fill/invalidation.
- Backward/forward serializer compatibility.

**Thay prefix không tự sửa mọi lỗi security**, phải kiểm authorization trên cache hit.

## 55. Staging không cần dữ liệu thật để đo memory pressure

Khi sản phẩm có dữ liệu nhạy cảm, staging nên dùng:

- Synthetic dataset có key cardinality tương tự.
- Payload sizes/distributions đại diện nhưng không chứa PII.
- Request skew/hot key profile từ **thống kê đã an toàn hóa**, không dump user keys.
- TTL và invalidation traffic tương tự.
- Rate of account/tenant data churn.
- Redis Cluster topology tương đồng.
- Version/serializer chính xác.
- Kịch bản error/failover được cho phép.

**Số lượng keys và payload sizes đại diện quan trọng hơn việc copy dữ liệu production**. Nếu staging dùng vài chục keys nhỏ, test capacity/p99 không chứng minh production behavior.

## 56. Quản lý config drift qua GitOps và runtime inspection

Drift xảy ra khi:

```text
Git desired:
    Redis maxmemory-policy = allkeys-lfu

Node actual:
    maxmemory-policy = volatile-lru

Application desired:
    productCard TTL = 20s

Runtime bean:
    productCard TTL = 300s (old config)
```

Nguyên nhân có thể:

- Ops sửa runtime bằng tay.
- Một pod giữ config cũ trong rolling deploy.
- Env var override bất ngờ.
- Secret/config refresh chưa được propagate.
- Cấu hình Spring key sai version khiến property không bind.
- Redis node được thay bằng instance config không giống baseline.
- Per-cache policy không được áp vì CacheManager bean khác đang được chọn.

### Cơ chế phát hiện

1. Lưu desired config trong version control/config service.
2. Pin image/version và deployment revision.
3. Expose redacted config metadata cho operators.
4. Startup validation trên từng pod.
5. So effective Redis server config với desired state.
6. Alert khi drift ảnh hưởng TLS, maxmemory, TTL, key namespace, pool.
7. Có owner và change control.
8. Tránh tự sửa Redis server runtime liên tục khi drift có nguyên nhân deployment; cần reconcile theo platform design.

**Cấu hình trong YAML là dự định; cấu hình đang hoạt động phải được quan sát và chứng minh**.

## 57. Configuration rollout và TTL shift: migration window

Ví dụ deploy rolling trong 10 phút:

```text
At T0:
    80% JVM still config v1: TTL=20s
    20% JVM config v2: TTL=10s

At T+5m:
    Redis contains entries written by both policies
    Some keys are v1 entries with 20s remaining
    Some keys are v2 entries with 10s remaining
```

Nếu mục tiêu chỉ là performance/TTL giảm dần, việc coexist có thể chấp nhận. Nếu mục tiêu là **khẩn cấp rút ngắn hard freshness từ 20s xuống 5s**, không thể chỉ chờ keys expire theo TTL cũ nếu business yêu cầu áp ngay.

Hướng an toàn:

- Hard freshness trong envelope/validator áp theo policy hiện tại.
- Bump generation/prefix nếu cần không dùng old representation.
- Targeted invalidate hoặc rebuild cache region.
- Không `FLUSHALL` Redis shared.
- Kiểm người dùng đã revoke không thể reuse cached ALLOW.
- Có rollback plan và metrics phân biệt config revisions.

**Thay policy cần migration strategy khi old cached values còn sống**.

## 58. Áp dụng policy với Spring Boot actuator một cách an toàn

Actuator có thể giúp:

- Health/liveness/readiness.
- Metrics/Prometheus.
- Configuration properties introspection khi được bật.
- Environment properties introspection khi được bật.

Nhưng cần phân biệt:

- Redis unavailable có thể là **cache degraded**, không phải mọi endpoint phải stop receiving traffic nếu source fallback đủ budget.
- Readiness xuống khi cache mất có thể khiến toàn bộ pods bị loại khỏi load balancer và làm outage nặng hơn; policy phải theo kiến trúc.
- Authz-critical cache backend mất có thể đòi fail-closed.
- Không mở `env`, `configprops` hoặc endpoint chứa secrets ra Internet.
- Health check `PING` không chứng minh GET/SET serialization, TTL/policy và permission.
- Các readiness checks phải có timeout và không trở thành nguồn traffic gây quá tải Redis.

**Tách operational health của cache và khả năng đáp ứng business request**; một Redis ping thành công không chứng minh cache configuration đúng.

## 59. Khi nào nên fail-fast, fail-open hay degraded?

| Sự cố cấu hình | Cách tiếp cận | Lý do |
| --- | --- | --- |
| Prod không có Redis credential/TLS yêu cầu | Fail startup hoặc blocked deploy | Không chạy insecure |
| Cache region TTL âm / size 0 | Fail startup | Cấu hình vô nghĩa |
| Cache key thiếu tenant scope | Chặn region/deploy | Security correctness |
| Redis GET timeout với best-effort cache | Degraded/bounded source fallback | Availability nếu nguồn chịu được |
| Redis SET timeout sau source READ thành công | Có thể trả source value | Cache PUT thường best effort |
| Redis EVICT sau source COMMIT lỗi | Durable retry/reconciliation | Không cam kết coherence giả |
| Authz cache/permission backend unavailable | Fail-closed nếu không xác minh được | Không cấp quyền mù |
| Redis Cluster DR chưa warm | Rate-limit/warmup/degraded | Bảo vệ nguồn |
| Negative cache TTL không thỏa revocation/creation policy | Fail config validation | Không trả NOT_FOUND giả |
| Redis backend đầy RAM | Evict theo policy hoặc explicit write error | Không phân loại là source NOT_FOUND |

**Fail-open cache là bỏ qua tối ưu hóa để đọc nguồn**, không phải bỏ qua authorization hoặc freshness contract.

## 60. Ma trận test môi trường và lỗi cấu hình

| ID | Scenario | Expected |
| --- | --- | --- |
| 01 | Dev có Redis local riêng | Kết nối local, không dùng prod keyspace |
| 02 | CI test inject ephemeral port | Không hard-code localhost:6379 |
| 03 | Staging TLS enabled | Cert verification đúng |
| 04 | Prod thiếu password/ACL | Startup fail có lý do |
| 05 | Prod host=localhost do thiếu env | Guardrail fail |
| 06 | Old `spring.redis` key không bind trên Boot version mới | Contract test phát hiện |
| 07 | Wrong Redis Cluster/Sentinel mode | Startup/connectivity preflight fail |
| 08 | Wrong SSL truststore/hostname | TLS failure, không trust-all |
| 09 | Redis client pool thấp quá | Pool wait timeout metrics |
| 10 | Pool cao × replicas | Redis maxclients/source analysis |
| 11 | Product TTL cấu hình >hard deadline | Validation/GET guard chặn |
| 12 | Negative TTL dài hơn creation freshness policy | Fail policy |
| 13 | Permission cache ALLOW còn sau revoke | Không trả nhầm permission |
| 14 | Caffeine maxEntries=-1 | Startup fail |
| 15 | maxEntries và maxWeight cùng set | Startup fail |
| 16 | maxWeight logical không tương ứng byte actual | Capacity/load test nêu rõ |
| 17 | Region name không khai policy | Fail/bounded explicit default |
| 18 | CacheManager bean bị chọn sai | Integration test fail |
| 19 | `@Cacheable` self-invocation | Test bắt bypass proxy |
| 20 | L1 và L2 cache keys thiếu tenant ở một tầng | Security test fail |
| 21 | Test Redis `noeviction` full | Cache PUT error, không fake MISS |
| 22 | Redis memory policy drift | Alert/preflight cảnh báo |
| 23 | Redis shard skew | Per-shard capacity metrics |
| 24 | Rolling TTL change | Old/new entries xử lý đúng |
| 25 | Key prefix version bump | Canary cold-cache source budget |
| 26 | Rollback prefix v4→v3 | Không phục vụ stale/invalid data |
| 27 | Redis outage 30s | Bounded fallback/source protection |
| 28 | Redis GET timeout vs MISS | Metrics/outcome khác nhau |
| 29 | Retry amplification do nested layers | Deadline/attempt budget |
| 30 | Source concurrency × max replicas vượt safe limit | Guardrail/load test fail |
| 31 | Local vs global source limiter | Không nhầm 8 permits/JVM với 8 permits cluster |
| 32 | Dynamic config giữa in-flight requests | Snapshot/version semantics rõ |
| 33 | Redis secret rotation | Reconnect without unsafe logging |
| 34 | High-cardinality config revision labels | Metrics bounded |
| 35 | Missing config when cache disabled | Explicit mode và source budget |
| 36 | Production memory pressure test accidentally points to shared Redis | Abort |
| 37 | Source hard revision mismatch | Cache hit rejected |
| 38 | Cache stale after DB update | Invalidation/revision guard |
| 39 | Data source temporary failure | Không tạo business 0/NOT_FOUND |
| 40 | HPA doubles JVMs | RAM/connections/source permits kiểm lại |
| 41 | Managed Redis endpoint DNS change | Client reconnection/routing |
| 42 | Replica failover during rolling deploy | Retry policy và data source correctness |
| 43 | Redis ACL narrows key permissions | Error rõ, không mở rộng quyền mù |
| 44 | Staging dataset tiny | Không kết luận capacity production |
| 45 | Multiple service namespaces on Redis | Không cross-environment |
| 46 | Secret leaked in actuator/log | Test redaction/access control |
| 47 | App restarts all pods at once | Cold-start spike/rollout control |
| 48 | Negative source result genuinely empty | Cache đúng scoped NOT_FOUND |
| 49 | Cached COUNT=0 | HIT value=0, không coi là MISS |
| 50 | Config changing Redis server maxmemory | Change control per node |

Nên chạy **unit/config contract tests mỗi commit**, Redis integration tests trên CI containers, topology/failover/load tests trên staging hoặc game days đã được phê duyệt. Không chạy destructive pressure test trên Redis production chỉ để lấy coverage.

## 61. Runbook: production kết nối nhầm Redis endpoint

Một dấu hiệu: sau deploy, application startup thành công nhưng `cache.GET` mất quyền hoặc staging cache data xuất hiện trong logs.

1. Xác minh deployment revision/profiles **không lộ secrets**.
2. Đối chiếu effective Redis endpoint identity/mode qua restricted diagnostics.
3. Xác minh instance/account/network namespace mong muốn.
4. Ngăn app đọc/ghi cache region sai bằng kill switch/degraded mode an toàn.
5. Kiểm source fallback capacity trước khi bypass toàn bộ cache.
6. Kiểm Redis key prefix và tenant scope ở cả L1/L2.
7. Đánh giá có thể đã ghi đè/xóa key của hệ thống khác không.
8. Xác minh secrets/ACL không bị lạm dụng; rotate nếu cần theo security incident process.
9. Sửa precedence/config injection, không chỉ đổi YAML trong Git.
10. Canary config đúng, kiểm GET/SET/TTL/ACL chức năng trong namespace test.
11. Rollout an toàn, giám sát p99/source QPS.
12. Review quy trình prevent recurrence, thêm startup guard và integration test.

**Không xử lý bằng `FLUSHALL` nếu không có sự cho phép và phạm vi xác định**. Nếu xảy ra cross-tenant disclosure, đây là security incident cần đánh giá và quản lý theo chính sách.

## 62. Runbook: tăng TTL làm cache trả dữ liệu cũ

Một tình huống:

```text
Before: L2 TTL 20s; hard freshness 30s
After:  L2 TTL 300s
Symptom: old product price appears for several minutes
```

Các bước:

1. Xác minh cấu hình mới và mục tiêu change.
2. Kiểm source revision/asOf/hardExpiresAt trong envelope.
3. Kiểm code có **validate** hard deadline trước trả không.
4. Kiểm invalidation event lag/failure.
5. Kiểm old entries còn TTL từ rollout.
6. Ngừng phục vụ stale beyond contract: bypass region/force revision guard.
7. Cân nhắc targeted invalidate hoặc namespace bump có source limiter.
8. Tránh reset hard deadline khi promote L2→L1.
9. Kiểm Redis/Caffeine local stale khác nhau.
10. Canary TTL giảm hợp lệ, verify source p99 và memory headroom.
11. Không đổi business hard freshness bằng env override âm thầm.
12. Thêm integration test T+31s không trả old rev.

**Giảm TTL sau sự cố không đồng nghĩa old Redis entries lập tức đổi expiry**. Cần runtime validation hoặc migration/invalidation plan.

## 63. Runbook: giảm Caffeine capacity khiến DB quá tải

```text
Before:
    L1 maxEntries = 20000
    L1 hit = 92%
After:
    L1 maxEntries = 3000
    L1 hit = 70%
DB source QPS climbs sharply
```

Thao tác:

1. Kiểm config rollout revision, Caffeine stats và JVM heap.
2. Đo L1 miss → Redis L2 hit/miss → actual source loads.
3. Kiểm Redis L2 availability/eviction đang tăng không.
4. Bảo vệ DB bằng source bulkhead và request degradation, không retry vô hạn.
5. Có thể rollback capacity tăng lại, nhưng lưu ý restart làm L1 cold.
6. Nếu RAM thật sự không đủ, xem giảm payload, cache admission, tách region hoặc tăng pod memory có kiểm soát.
7. Kiểm negative cache/value=0 semantics, không fake NOT_FOUND.
8. Xác minh tenant scope/version khi reload.
9. Xem HPA max replicas và total source permits.
10. Cập nhật capacity curve, source budgets và alert sau sự cố.

**Mục tiêu không chỉ phục hồi hit rate**, mà giảm nguồn xuống ngưỡng an toàn mà không thay tính đúng đắn hoặc bảo mật.

## 64. Runbook: Redis noeviction OOM sau đổi policy

Dấu hiệu:

```text
Redis GET mostly healthy
Redis SET returns OOM errors
evicted_keys counter remains near zero
memory near maxmemory
```

Các bước:

1. Đọc `maxmemory` và `maxmemory-policy` **thực** trên node liên quan.
2. Kiểm policy desired vs runtime drift.
3. Xác định keyspaces và key TTL coverage.
4. Phân biệt `noeviction` chủ đích (state critical) với sai cấu hình.
5. Nếu là best-effort cache, chọn policy eviction được phê duyệt hoặc resize backend.
6. Không áp allkeys eviction lên cùng instance chứa idempotency/lock state quan trọng mà chưa review.
7. Throttle cache PUT và source fallback trong lúc điều tra.
8. CacheErrorHandler ghi PUT errors; không biến thành source miss.
9. Kiểm Redis replica/memory buffers, shard skew.
10. Staging test policy trước khi đổi production.
11. Canary đổi server policy theo change control.
12. Theo dõi eviction, OOM, hit ratio và source QPS sau change.

**Một lỗi PUT do RAM đầy khác với GET MISS; dùng đúng taxonomy để không điều trị sai nguyên nhân.**

## 65. Bài tập: thiết kế configuration matrix cho SaaS đa tenant

Một hệ thống:

```text
Service: catalog-and-dashboard

Data:
    productCard: per-tenant shared view, max data age 30s
    merchantDashboard: per-merchant, max data age 15s
    negativeProduct: NOT_FOUND after source verification, max age 5s
    authorization: must reflect revocation within 2s

Application:
    dev: 1 JVM
    CI integration: ephemeral Redis container
    staging: 4 JVM, Redis Cluster with 3 masters
    prod: 30 JVM, Redis Cluster with 6 masters
    max prod autoscale: 60 JVM

Capacity:
    Redis prod per-master maxmemory = 4 GiB
    Caffeine productCard max entries = 20k/JVM
    Caffeine merchantDashboard maxWeight = 40 MiB logical/JVM

Traffic:
    API 40k reads/s
    baseline L1 hit = 92%
    conditional L2 hit = 95%
    DB safe budget = 500 physical reads/s
    HTTP deadline = 250ms

Change proposal:
    prod productCard L1 maxEntries 20k -> 5k
    prod productCard Redis TTL 20s -> 120s
    rotate Redis ACL credential
    move staging from standalone to Cluster
```

### Câu hỏi

1. Những thông số nào là business invariants, không nên override tùy môi trường?
2. TTL Redis 120s có hợp lệ với max data age 30s không? Trong điều kiện nào?
3. Nếu chỉ có physical Redis TTL và không kiểm `hardExpiresAt`, thay đổi này nguy hiểm ra sao?
4. Caffeine `maxEntries=20k` có đo được 20k×size bytes không?
5. Với 60 JVM, tổng count budget L1 là bao nhiêu?
6. `merchantDashboard maxWeight=40 MiB` có phải resident heap 40 MiB/JVM không?
7. Trong Redis Cluster 6 masters, `4 GiB/master` có nghĩa một pool 24 GiB tự cân bằng không?
8. Staging 4 JVM có cần Cluster để test MOVED/ASK/failover không?
9. Vì sao staging có thể dùng Redis memory nhỏ hơn prod nhưng vẫn có ích?
10. Redis credentials nên được cấp ở đâu? Có nên log URI không?
11. Khi rotate ACL, những connection/pool đang sống cần xử lý thế nào?
12. Vì sao thay host sang Cluster không chỉ là đổi DNS?
13. Spring CacheManager có tự đặt `maxmemory-policy` không?
14. Tại sao cần một TTL per-cache-region, không dùng một giờ chung?
15. Khi profile test set TTL 60s nhưng hard maxAge 30s, test cần assert gì?
16. Tại sao Redis `SET EX 120` cũ không tự thành 20s khi rollback?
17. Khi prefix v3→v4, source load có thể tăng như thế nào?
18. Nếu Redis GET timeout, có thể coi đó là MISS để tăng availability không?
19. Nếu source fallback quá tải, có được trả COUNT=0 giả không?
20. Nếu ACL lỗi ở prod, có nên tự chuyển sang connection non-TLS không?
21. Điều gì xảy ra khi Caffeine L1 mất hoàn toàn do restart 30 JVM?
22. Có thể dùng một Redis Cluster chung cho dev/staging/prod chỉ nhờ prefix không?
23. Dùng metric nào đo config drift thực tế?
24. Tại sao pool max-active cần nhân với số replicas và các node/contexts?
25. Hãy lập rollout plan an toàn cho bốn changes ở đề bài.
26. Các tests nào phải là bắt buộc trước release?
27. Khi cache authorization unavailable, khác gì productCard cache unavailable?
28. Một endpoint có cached negative NOT_FOUND, sau CREATE có thể không thấy product trong bao lâu?
29. Hãy đề xuất rollback strategy nếu TTL làm memory pressure tăng.
30. Từ số QPS/hit ratios, tính source loads lúc bình thường và khi Redis outage.

### Lời giải định lượng

Ở baseline:

\[
Q_{L2}=40.000(1-0{,}92)=3.200/s
\]

\[
Q_{\text{source,baseline}}=3.200(1-0{,}95)=160/s
\]

Trong ngân sách DB 500/s. Nếu Redis unavailable, L2 hit=0:

\[
Q_{\text{fallback candidates}}=3.200/s
\]

Cao gấp **20 lần** baseline source loads và **6,4 lần** safe budget; nguồn phải có limiter/coalescing/degraded behavior.

Giả sử giảm L1 entries làm L1 hit còn 75%, trong khi L2 vẫn hit 95%:

\[
Q_{L2,\text{new}}=40.000(1-0{,}75)=10.000/s
\]

\[
Q_{\text{source,new}}=10.000(1-0{,}95)=500/s
\]

DB đã dùng hết safe budget. Nếu Redis outage lúc đó:

\[
Q_{\text{fallback candidates,new}}=10.000/s
\]

**20 lần budget nguồn** nếu không bảo vệ.

Tổng productCard L1 entry ceiling theo count tại 60 JVM:

\[
60\times20.000=1.200.000\text{ entries}
\]

Sau đổi xuống 5k:

\[
60\times5.000=300.000\text{ entries}
\]

Đây không phải bộ đếm số entries thực hoặc bộ nhớ thật; số lượng mỗi JVM tùy traffic/hot set. Nó giúp đánh giá **mức giảm lý thuyết và nguy cơ hit ratio giảm**.

### Hướng thiết kế

- Giữ source hard freshness riêng physical TTL.
- Đặt `app.cache.regions` và `app.source` typed validated.
- Endpoint/credentials từ platform/secret manager, không hard-code.
- Staging dùng Cluster topology tương đồng, synthetic data.
- Source bulkhead và retries có ngân sách.
- Canary một thay đổi chính mỗi lần để dễ attribution.
- Theo dõi config revision, hit/miss, heap/Redis memory, p99, source QPS.
- Rollback có kế hoạch cho old keys, namespace và credential rotation.
- Kiểm authz/tenant scope ngay cả khi cache hit hoặc backend unavailable.

## 66. Checklist vận hành trước khi phê duyệt thay đổi config

- [ ] Tách business invariants khỏi operational tuning.
- [ ] Có mô tả `SERVICE_NAME=DATA_CACHING` và các cache regions liên quan.
- [ ] Dev/test/staging/prod dùng backend hoặc account/namespace phù hợp.
- [ ] Không có secrets production trong repo/YAML mẫu/logs.
- [ ] Redis TLS/ACL/trust policy được xác minh tại runtime.
- [ ] Redis topology đúng standalone/Sentinel/Cluster/proxy.
- [ ] Pool max-active/idle/wait và timeouts có lý do theo load test.
- [ ] Connect/command timeout có giới hạn trong request deadline.
- [ ] Retry budget không nhân requests vô hạn.
- [ ] Source bulkhead tính cả số replicas tối đa.
- [ ] Caffeine maxSize/maxWeight per region có unit rõ.
- [ ] Caffeine weights không bị hiểu là JVM heap bytes.
- [ ] Redis maxmemory và policy được quản trị ở server/node.
- [ ] Redis per-shard headroom và drift được kiểm.
- [ ] TTL L1/L2/negative/permission được phân theo semantics.
- [ ] Hard freshness/revision validation không bị profile override sai.
- [ ] L1 promotion không reset thời điểm dữ liệu nguồn được xác minh.
- [ ] Cache key namespace/version bao phủ environment/service/tenant/view.
- [ ] CacheManager bean được chọn đúng, không giả tự có L1/L2.
- [ ] ConfigurationProperties binding đúng schema/version.
- [ ] Missing/invalid region settings làm startup fail rõ.
- [ ] Enum/types/Duration/DataSize units có contract tests.
- [ ] Có chiến lược old cached entries sau TTL/prefix change.
- [ ] Caffeine/Redis serializer schema migration được kiểm.
- [ ] Redis ACL rotation, Cluster failover đã thử ở staging.
- [ ] Cache disable/bypass có source protection và authorization.
- [ ] Health/readiness/degraded policy rõ khi Redis không hoạt động.
- [ ] Không thực hiện pressure test/FLUSHALL trên shared/prod Redis.
- [ ] Có config revision/fingerprint được redact trong restricted diagnostics.
- [ ] Không biến raw tenant/user/Redis key thành metrics labels.
- [ ] Theo dõi Redis server/client metrics và Caffeine stats riêng.
- [ ] Source actual QPS/inflight, API p99 và freshness được đo.
- [ ] Cân nhắc autoscale impact lên RAM, connections và source limits.
- [ ] Có canary thresholds/abort/rollback owner.
- [ ] Có test cross-tenant/cross-user và negative NOT_FOUND.
- [ ] Có runbook cho timeout, OOM, stale after TTL và config drift.
- [ ] Cấu hình desired/effective được so sau deployment.
- [ ] Các thay đổi được ghi rõ lý do và tác động nguồn/chi phí.

## 67. Bảng quyết định: đổi thông số nào trước?

| Triệu chứng | Bước phân tích trước | Không nên làm ngay |
| --- | --- | --- |
| L1 miss cao, heap còn nhiều | Đo working set, per-JVM hot keys, entry sizes | Tăng maxSize vô hạn |
| L1 hit cao nhưng GC p99 xấu | Đo actual heap/object sizes/GC | Tăng maxWeight |
| L2 miss cao, Redis eviction tăng | Đo memory per shard, TTL, key churn | Tăng TTL mù |
| Redis GET timeout nhiều | Xác định network/pool/command/failover | Tăng timeout toàn bộ |
| Redis SET OOM, GET khỏe | Kiểm maxmemory-policy/noeviction | Coi là cache MISS |
| DB QPS tăng sau deploy | So config revision, hit ratios, physical attempts | Tắt toàn cache không giới hạn |
| Dữ liệu cũ sau TTL change | Kiểm hard deadline/revision/old keys | Chỉ đổi YAML rồi bỏ qua |
| Cluster shard nóng | Đo hash tag/slot mapping, skew | Chỉ tăng RAM toàn cụm |
| Staging test pass, prod lỗi | Kiểm topology/SSL/ACL/workload differences | Khẳng định staging giống prod |
| Prod credential leaked | Security incident/rotate/restrict access | In URL/stacktrace thêm để debug |
| Negative cache 404 lâu | Kiểm creation/invalidation/revocation | Tăng negative TTL |
| Permission backend down | Check authoritative policy/fail-closed | Dùng ALLOW stale vô hạn |

**Đổi đúng thông số đòi hỏi phân loại nguyên nhân và đo end-to-end**, không tối ưu một metric rời rạc.

## 68. Quy trình thực hành: từ cấu hình đến nghiệm thu

Một bài lab hoàn chỉnh có thể thực hiện **trên môi trường dành riêng**:

1. Tạo Spring Boot sample có hai cache regions `productCard` và `merchantDashboard`.
2. Áp `AppCacheProperties` typed với `Map<String, RegionPolicy>`.
3. Đặt common YAML theo business hard freshness.
4. Tạo profile `dev` với Caffeine nhỏ và Redis local test.
5. Tạo `test` dùng Redis Testcontainers riêng, inject endpoint động.
6. Tạo `staging-like` mô phỏng cluster/topology và TLS/ACL khi có điều kiện.
7. Dùng Caffeine native caches khác maxEntries/maximumWeight.
8. Dùng `RedisCacheManager` per-region TTL.
9. Định nghĩa cache-aside adapter L1→L2→source và bounded fallback.
10. Thử product rev1 tại T0, source rev2 tại T+10s.
11. Thử cache hit còn physical TTL nhưng quá hard freshness.
12. Ép Caffeine eviction và xác minh source load đúng.
13. Ép Redis memory pressure trên **dedicated container** và đo `evicted_keys`.
14. Chạy Redis `noeviction` test; assert write error rõ.
15. Inject Redis GET timeout; assert error khác MISS.
16. Khởi động profile prod trong harness thiếu credentials; assert startup fail.
17. Thử old/new key prefix rollout và canary cold-cache.
18. Đo L1/L2 conditional hit, source physical attempts, p99.
19. So capacity curves khi đổi maxSize/TTL.
20. Viết kết quả trong bảng: config revision, profile, memory/TTL/connection, SLO và điều kiện pass/fail.

### Tiêu chí kết quả đạt

- Mỗi profile dùng endpoint/test resource đúng scope.
- Không có secret production trong artifact học.
- Cấu hình invalid không start mù.
- Cache hit không bypass authorization.
- TTL/freshness giới hạn được giữ kể cả lúc migration.
- Redis memory OOM/timeout không giả domain NOT_FOUND.
- Source QPS/latency có rào bảo vệ.
- Có metrics/traces phân biệt MISS, ERROR, eviction và fallback.
- Rollout có thể hủy/rollback mà không làm hỏng keyspace hệ thống khác.

## Kết luận

**Tách cấu hình dung lượng, TTL và kết nối theo môi trường** là bài toán **quản trị chính sách vận hành**, không chỉ tạo bốn file `application-*.yml`. Trong **DATA_CACHING**, cần tách rõ: **dung lượng** Caffeine mỗi JVM/region và Redis mỗi server/shard; **TTL vật lý** với **hard freshness deadline và quyền truy cập**; **kết nối Redis** với topology, TLS, ACL, pools, timeouts và secrets. Dev/test/staging/prod có thể dùng ngân sách khác nhau, nhưng phải giữ các bất biến về source of truth, scope tenant, độ mới, idempotency và authorization.

Với **Spring Cache**, `CacheManager` và provider quyết định TTL/dung lượng thực; dùng typed `ConfigurationProperties`, startup validation và integration tests để tránh cấu hình “có trong YAML nhưng không được áp”. Với **Caffeine**, kiểm maxSize/maxWeight thực trên từng cache/JVM. Với **Redis**, kiểm `maxmemory`, eviction policy và headroom ở từng node. Khi thay TTL, namespace hoặc endpoint, cần **canary, config revision, kiểm old entries, source fallback budget và rollback plan**. Khi backend lỗi, fail-open chỉ được hiểu là **bỏ qua tối ưu hóa cache trong giới hạn an toàn**, không bao giờ bỏ qua quyền, revision hay tính đúng đắn của nguồn.

Cấu hình tốt không chỉ giúp môi trường chạy được, mà còn làm hành vi cache **dự đoán được, kiểm thử được, đo được và phục hồi được** khi lưu lượng, bộ nhớ, Redis topology hoặc yêu cầu nghiệp vụ thay đổi.
