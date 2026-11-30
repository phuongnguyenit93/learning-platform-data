# Sử dụng Redis hoặc Tair với Spring Data Redis trên Alibaba Cloud

## 1. Bối cảnh: tích hợp bộ nhớ đệm Redis-compatible vào ứng dụng Java

Một hệ thống học tập trực tuyến chạy Spring Boot trên Alibaba Cloud có các API đọc khóa học, giỏ hàng, bảng xếp hạng, token phiên và tiến độ học tập. Dữ liệu gốc được lưu trong **RDS/PolarDB**; nhiều yêu cầu đọc lặp lại gây tăng p95/p99 của API và áp lực I/O lên database. Một lớp cache dùng Redis hoặc **Tair (Redis OSS-Compatible)** có thể giảm thời gian đáp ứng và giúp hệ thống chịu tải lớn hơn.

Tuy nhiên, Redis/Tair không chỉ là `Map<String,Object>` đặt ngoài process. Mọi thiết kế cần trả lời: key có TTL bao lâu, ai cập nhật cache khi RDS thay đổi, khi Tair failover hoặc cache miss hàng loạt thì điều gì xảy ra, làm sao tránh dữ liệu người dùng bị truy xuất chéo tenant, và khi nào **không nên cache** vì tính đúng đắn quan trọng hơn vài mili-giây.

Trong chương **Tích hợp dịch vụ trong Java** của module **CLOUD_PROVIDERS_ALIBABA**, bài học sử dụng **Spring Boot 3.5, Spring Data Redis, Lettuce**, cùng các kiến trúc **Tair Redis-compatible** trên Alibaba Cloud. Ví dụ hướng tới ứng dụng Spring Boot chạy trên **ECS/ACK**, kết nối qua **VPC** với Tair managed instance, dùng **RAM/ACL, TLS, CloudMonitor, CloudDBA** và kiểm soát chi phí. Với hệ thống mới, luôn xác nhận tên sản phẩm, edition, engine version và cách kết nối trong Console; tên tài liệu Alibaba Cloud đã thay đổi qua các thời kỳ từ **ApsaraDB for Redis** sang **Tair (Redis OSS-Compatible)**.

### 1.1. Sau bài này, người học làm được gì?

1. Phân biệt **Redis OSS**, **Tair Redis-compatible managed service**, **Redis Open-Source Edition** và **Tair Enterprise Edition** theo tính tương thích, vận hành và chi phí.
2. Chọn kiến trúc **standard/master–replica, cluster, read/write splitting**, và **proxy/direct connection mode** phù hợp.
3. Thiết lập **Spring Boot + Spring Data Redis + Lettuce** để kết nối VPC endpoint, có tài khoản/ACL/TLS, timeout và pool được cấu hình.
4. Dùng `StringRedisTemplate` và `RedisTemplate` với **String/JSON serializers an toàn**; tránh Java native deserialization đối với dữ liệu không đáng tin.
5. Dùng **Spring Cache** `@Cacheable`, `@CachePut`, `@CacheEvict` và `RedisCacheManager` với TTL theo loại dữ liệu.
6. Hiểu **cache-aside, invalidation, TTL jitter, negative caching, single-flight, stale read, stampede/penetration/avalanche**.
7. Sử dụng `SET NX PX/EX` hoặc `setIfAbsent(key, value, Duration)` và Lua compare-delete để xây **lease** đúng giới hạn; biết vì sao distributed lock không tự bảo đảm business exactly-once.
8. Phân biệt Pub/Sub với Redis Streams và **ApsaraMQ** theo nhu cầu reliability.
9. Kiểm tra **Redis Cluster hash slots, CROSSSLOT, hot keys, big keys, memory eviction, failover** và sự khác biệt giữa proxy/direct mode.
10. Xây bộ kiểm thử tích hợp, load test, dashboard/alert, quy trình bảo mật, disaster recovery và FinOps.

**Thông điệp chính:** Cache cần có **hợp đồng về tính nhất quán và sự cố**, còn RDS/PolarDB thường là nguồn dữ liệu nghiệp vụ chính. Redis/Tair giúp tăng tốc, nhưng không mặc định biến cache thành database giao dịch an toàn cho mọi loại dữ liệu.

## 2. Redis, Tair và Spring Data Redis: ba vai trò khác nhau

| Thành phần | Vai trò | Những gì cần biết |
| --- | --- | --- |
| **Redis OSS** | Engine và giao thức Redis (RESP), key–value, TTL, strings/hashes/lists/sets/zsets/streams | Tính năng/lệnh theo engine version |
| **Tair (Redis OSS-Compatible)** | Dịch vụ Redis-compatible do Alibaba Cloud quản lý, đa kiến trúc, monitoring, failover và backup | Edition/instance mode khác nhau có lệnh và giới hạn khác nhau |
| **Redis Open-Source Edition trên Alibaba Cloud** | Managed instance sử dụng engine Redis OSS | Nhiều ứng dụng dùng các lệnh Redis phổ biến |
| **Tair Enterprise Edition** | Engine tối ưu cho một số mô hình hiệu năng/dung lượng/feature | TairHash/TairString/extended commands không mặc nhiên có trong `RedisTemplate` |
| **Spring Data Redis** | Abstraction Java cho `RedisConnectionFactory`, `RedisTemplate`, cache/repositories/pubsub/streams | Không là database hoặc managed Redis server |
| **Lettuce** | Redis Java client, synchronous/async/reactive, cluster topology awareness | Spring Boot 3.5 mặc định dùng Lettuce trong `spring-boot-starter-data-redis` |
| **Jedis** | Redis Java client thay thế | Cần cấu hình pool/client; có một số khác biệt với Lettuce ở cluster mode |

### 2.1. Lệnh phổ biến tương thích, extension cần kiểm tra riêng

Ứng dụng dùng `GET`, `SET`, `EXPIRE`, `HSET`, `INCR`, `ZADD` thường có thể chuyển từ Redis OSS sang Tair Redis-compatible bằng cách cập nhật endpoint/credentials phù hợp. Nhưng **không** suy mọi lệnh hoặc tính năng chỉ vì tên “Redis-compatible”: `SELECT`, `EVAL`, multi-key operations, `SCAN`, transactions, pipelines, Streams và Tair-specific modules có hỗ trợ khác nhau theo **architecture, proxy/direct, Redis version, instance edition**.

Ví dụ **TairHash** cho TTL ở mức field là extension của một số phiên bản Tair, **không** phải hành vi của `RedisTemplate.opsForHash()` đối với Redis OSS. Nếu yêu cầu TTL từng field, phải xem edition và API/command support của instance trước khi chọn.

### 2.2. Tại sao dùng managed service?

- Alibaba Cloud quản lý provisioning, replacement/failover trong phạm vi kiến trúc instance, monitoring, backups và capacity changes.
- Application Java vẫn chịu trách nhiệm **network whitelist, authentication, serialization, TTL, source-of-truth, retry, circuit breaker và business fallback**.
- Failover managed **không đồng nghĩa zero errors/zero lost writes**; clients có thể gặp reconnect, transient exceptions hoặc replication lag.

### 2.3. Cache khác authoritative store

```text
RDS/PolarDB (authoritative source)
        |
        | read on cache miss; write business transaction
        v
Spring Boot Orders / Catalog
        |
        | GET/SET/DEL with TTL and key version
        v
Tair Redis-compatible (derived cache)
```

Một `GET` cache miss không được coi là “không có khóa học” cho tới khi đã truy vấn source (trừ khi đó là negative-cache entry có đánh dấu và còn TTL). Khi dữ liệu RDS được cập nhật, cần **invalidate** hoặc cập nhật cache; nếu chỉ cập nhật Redis rồi không commit RDS, một lần cache eviction có thể làm dữ liệu nghiệp vụ “biến mất”.

## 3. Chọn kiến trúc Tair: standard, cluster, read/write splitting

| Kiến trúc Tair | Phù hợp | Khả năng mở rộng | Điều kiện Java cần chú ý |
| --- | --- | --- | --- |
| **Standard master–replica** | Workload nhỏ–trung bình, một keyspace, yêu cầu đơn giản | Scale-up instance; failover master/replica | Kết nối endpoint như Redis standalone |
| **Cluster + proxy mode** | Tải và dữ liệu lớn, muốn proxy tự route shards | Shards; proxy routing, HA theo topology | App thường dùng `RedisStandaloneConfiguration` với **proxy endpoint** |
| **Cluster + direct connection mode** | Cần giảm proxy hop, muốn client tự hiểu Redis Cluster | Sharded data, per-node connections | App cần **RedisClusterConfiguration**, Lettuce/Jedis cluster-aware; MOVED/ASK/slot topology |
| **Read/write splitting** | Nhiều lượt đọc hơn lượt ghi, read replicas có ích | Read throughput theo replica và edition | **Replication lag**; không dùng replica read cho quyết định phải read-your-writes |

Tair Console ghi mode tương ứng với kiến trúc. Một số **cloud-native cluster** chỉ chọn **proxy hoặc direct** tại thời điểm tạo/clone và **không thể đổi mode trực tiếp khi đang chạy**; classic cluster có cách bật/tắt direct endpoint và điều kiện riêng. **Không giả định có thể bấm đổi mode mà không migration/cutover**.

### 3.1. Proxy mode có gì?

App kết nối một **proxy endpoint**. Proxy định tuyến các lệnh tới shard đúng, có thể hỗ trợ features như hotkey caching và failover. Ưu điểm là vận hành client đơn giản, không cần client Redis Cluster cho nhiều ứng dụng. Đổi lại có proxy processing/network hop, giới hạn/chi phí khác với direct. **Proxy endpoint không có nghĩa tất cả multi-key cross-shard transactions đều trở nên atomic**; phải kiểm lệnh hỗ trợ.

### 3.2. Direct connection mode có gì?

Client trực tiếp xử lý hash slots và redirects, tránh proxy hop. Theo tài liệu Tair cập nhật 27/02/2026, **Lettuce 6.3.0.RELEASE+** được liệt kê là client tested cho cluster direct; cần tune TCP keepalive/topology refresh. Nếu client không hỗ trợ Redis Cluster, lỗi `MOVED`, `CROSSSLOT` hoặc không tìm được shard có thể xuất hiện.

### 3.3. Read replicas và consistency

Trong read/write splitting, **replica có độ trễ replication**; một request vừa `SET` lên master có thể đọc giá trị cũ từ replica. Không dùng stale read cho **stock reservation, payment state, login revocation** nếu business yêu cầu nhất quán tức thì. Cache catalog hoặc analytics có thể chấp nhận độ trễ khi contract ghi rõ `stale/checkedAt`.

### 3.4. Cách chọn cho ba use case

- **Product catalog cache nhỏ:** standard hoặc cluster proxy đủ, ưu tiên đơn giản và HA phù hợp.
- **Flash sale 1 triệu SKUs, đọc lớn:** cluster proxy/direct theo đo p99, hot key, shards và client support; có lớp admission control.
- **Session/token revoke:** trước hết xác định security consistency và token model; không dựa vào eventually consistent replica cho các quyết định thu hồi nhạy cảm.

## 4. Chuẩn bị Tair managed instance trên Alibaba Cloud

### 4.1. Thông tin phải lấy từ Console

| Thông số | Nguồn | Ghi chú |
| --- | --- | --- |
| `instanceId`, Region, VPC/vSwitch, Zone | Tair instance details | Cùng VPC với ECS/ACK hoặc có kết nối VPC được duyệt |
| **Connection endpoint** | Connection Information | Dùng **DNS endpoint**, không hardcode VIP/IP có thể đổi khi maintenance |
| **Port** | Connection Information | Thường 6379 nhưng kiểm port thật |
| Connection mode | Standard/Proxy/Direct | Quyết định `host/port` hay Redis cluster topology |
| Account/ACL | Tair account management | Tạo **custom account** theo quyền ứng dụng |
| Password | Secret manager/secure configuration | Không viết trong Git/Kubernetes manifest plaintext |
| TLS enabled / CA chain | TLS settings | TLS bị tắt mặc định ở một số instance; kiểm edition/mode hỗ trợ |
| Client IP whitelist | Tair security/whitelist | IP/CIDR nguồn thực từ ECS/ACK, không phải cứ có VPC là bỏ qua whitelist |
| Engine version/edition | Instance specifications | Xác nhận commands/RESP, Redis 5/6/7, extensions |
| CloudMonitor/CloudDBA | Monitoring/observability | QPS, hit rate, evictions, latency, big/hot keys |

### 4.2. Đường mạng khuyến nghị

```mermaid
flowchart LR
    C["Browser / Mobile"] --> APIG["APIG / ALB TLS + auth"]
    APIG --> APP["Spring Boot Pods trên ACK / ECS"]
    APP -->|"VPC endpoint:6379, ACL + TLS nếu bật"| TAIR["Tair managed instance"]
    APP -->|"DB transaction"| DB[("RDS / PolarDB")]
    SEC["Secrets / RAM / Nacos Config"] -.-> APP
    MET["CloudMonitor / CloudDBA / SLS"] -.-> TAIR
```

Giữ Tair trên VPC endpoint. **Không** mở public endpoint hoặc whitelist `0.0.0.0/0` để sửa lỗi nhanh. Nếu app nằm ở VPC khác, cần VPC connectivity/routing/PrivateLink/CEN theo thiết kế, đồng thời vẫn cấu hình allowlist IP phù hợp.

### 4.3. Authentication và username/password

Tair Redis-compatible hỗ trợ password-only, **username + password** và một số chế độ password-free trong VPC. **Username/password riêng là lựa chọn tốt cho Production** vì phân quyền và truy vết. Trong những hướng dẫn công cụ cũ có chuỗi `username:password` đặt vào trường password; với **Spring Boot/Spring Data Redis**, nên cấu hình **hai trường riêng** `spring.data.redis.username` và `spring.data.redis.password` khi server/account thực hỗ trợ ACL username. Không mặc định trộn chúng vào password nếu client đang phát lệnh Redis AUTH dạng hai tham số.

### 4.4. TLS và certificate

Theo tài liệu Tair TLS cập nhật 07/2026, TLS phải được bật tại instance và **có giới hạn theo edition/architecture/mode**; một số classic direct endpoints không hoạt động cùng TLS. Nếu bật TLS, tải CA chain do Alibaba Cloud cung cấp, cài vào **truststore/SSL bundle** theo policy, xác nhận hostname và certificate chain. Không dùng `disablePeerVerification` hay `trustAll` trong Production.

### 4.5. Kế hoạch triển khai từng bước

1. Chọn Region gần ứng dụng và nhu cầu multi-zone HA, topology/memory/quota.
2. Tạo instance Tair hoặc Redis managed ở **VPC** với billing/account đã duyệt.
3. Tạo application account đúng quyền, lưu secret qua secrets manager/vault.
4. Cấu hình client IP whitelist/SG/routing, kiểm TCP reachability qua private network.
5. Nếu cần TLS và instance hỗ trợ, bật và thiết lập CA; xác minh ảnh hưởng tới direct/proxy endpoint.
6. Ghi endpoint DNS/port/mode vào application config; không commit secrets.
7. Test `PING`/GET/SET trên **lab key riêng**, không chạy `FLUSHALL`/ `KEYS *` trên Production.
8. Bật CloudMonitor, backup policy nếu lưu dữ liệu ngoài pure cache, alerts cho memory/latency/connections.

## 5. Maven và Spring Boot 3.5: kết nối qua Lettuce

### 5.1. Spring Boot starter

Với Spring Boot **3.5.x**, `spring-boot-starter-data-redis` mang Spring Data Redis và **Lettuce**; không cần thêm cả Jedis lẫn Lettuce khi chưa có yêu cầu. Cho phép Spring Boot dependency management quản lý versions, rồi chốt security patch được tổ chức phê duyệt.

```xml
<!-- Trích đoạn pom.xml của Spring Boot project, không phải POM độc lập -->
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-data-redis</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-cache</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<!-- Chỉ cần nếu muốn Lettuce pooling -->
<dependency>
  <groupId>org.apache.commons</groupId>
  <artifactId>commons-pool2</artifactId>
</dependency>
<!-- Ví dụ test -->
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-test</artifactId>
  <scope>test</scope>
</dependency>
```

Trong sản phẩm thật, **không trộn Spring Boot 3.5 với starter dành cho Boot 4** khi chưa kiểm compatibility. Spring Data Redis 3.5 tương ứng Boot 3.5; API serializer/cache configuration có thể thay đổi ở major version mới.

### 5.2. Application YAML cho standard hoặc cluster **proxy endpoint**

```yaml
spring:
  application:
    name: catalog-api
  data:
    redis:
      client-type: lettuce
      host: ${TAIR_HOST:127.0.0.1}
      port: ${TAIR_PORT:6379}
      username: ${TAIR_USERNAME:}
      password: ${TAIR_PASSWORD:}
      database: 0
      connect-timeout: 2s
      timeout: 1s
      ssl:
        enabled: ${TAIR_TLS_ENABLED:false}
      lettuce:
        pool:
          enabled: true
          max-active: 16
          max-idle: 8
          min-idle: 1
          max-wait: 200ms
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
```

Đây là **configuration example** cho môi trường local hoặc Tair standard/proxy; `TAIR_HOST`/credentials phải được inject từ secret/config có quyền. Nếu chưa thêm Micrometer Prometheus registry, endpoint `prometheus` có thể không xuất hiện; **không** public `/actuator/health` chi tiết/metrics khi chứa thông tin nội bộ.

**Timeout:** `connect-timeout` quản lý lập connection, `timeout` quản lý response read/command theo client semantics. Giữ hợp lý với API overall deadline; không đặt `timeout=60s` khi frontend timeout 2s. Pool chỉ có hiệu quả khi cấu hình ứng dụng thực sự tạo pooled connections; Lettuce hỗ trợ shared connections cho một số lệnh, nên không giả định `max-active=16` nghĩa mỗi HTTP request chiếm đúng một connection.

### 5.3. Kết nối cluster **direct mode**

Khi Tair cluster được tạo ở **direct connection mode**, dùng Redis Cluster client/topology:

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      username: ${TAIR_USERNAME:}
      password: ${TAIR_PASSWORD:}
      connect-timeout: 2s
      timeout: 1s
      cluster:
        nodes:
          - ${TAIR_CLUSTER_SEED:redis-direct.example.invalid:6379}
        max-redirects: 5
      lettuce:
        cluster:
          refresh:
            adaptive: true
            period: 30s
```

Đây là **một profile thay thế**, không dùng đồng thời cùng `spring.data.redis.host` của proxy profile trong một deployment. `TAIR_CLUSTER_SEED` là địa chỉ DNS direct cluster thật do Console cung cấp, `example.invalid` là placeholder. Boot dùng **RedisClusterConfiguration** từ `cluster.nodes`; khi client nhận `MOVED/ASK`, Lettuce quản lý topology. Các endpoints/nodes mà client khám phá phải **reachable** từ VPC Pod; không chỉ seed endpoint là đủ.

**Không đặt `spring.data.redis.database: 3`** để cách ly tenant trong Redis Cluster: cluster protocol thường chỉ hỗ trợ DB 0/không cho SELECT như standalone. Một số Tair proxy/edition có hành vi riêng; chọn **key prefix + ACL + cluster/instance isolation** thay vì dựa vào logical database như ranh giới bảo mật.

### 5.4. TLS trên Spring Boot

Khi Tair instance hỗ trợ và đã bật TLS:

```yaml
spring:
  data:
    redis:
      ssl:
        enabled: true
        # bundle: "tair-bundle"  # nếu cấu hình Spring Boot SSL bundle
```

Spring Boot 3.5 hỗ trợ `spring.data.redis.ssl.bundle` để nạp **custom trust material**. Các bước triển khai: lấy CA chain từ Console, quản lý truststore như secret được bảo vệ, cấu hình SSL bundle theo format Boot 3.5 (JKS/PEM), bật server TLS và test handshake/hostname. **Không thêm `trustAll`/disable hostname verification** để vượt chứng chỉ sai. Với direct classic cluster, xác minh TLS compatibility trước khi thay đổi vì một số mode không hỗ trợ TLS đồng thời.

### 5.5. Khi nào cần tự viết `RedisConnectionFactory`?

Ưu tiên **Spring Boot auto-configuration** cho 90% use case. Tự tạo `LettuceConnectionFactory` khi có nhiều Redis instances, custom routing, advanced topology/Netty options, certificate handling hoặc client naming; nếu tự tạo bean, **Boot có thể back off**, nên cần bảo đảm serializer, health/metrics và cache manager cùng dùng đúng factory.

## 6. `StringRedisTemplate` và `RedisTemplate`: chọn abstraction đúng

| Abstraction | Dùng khi | Lưu ý |
| --- | --- | --- |
| `StringRedisTemplate` | Cache chuỗi/JSON, counters, flags, lock tokens | Key/value là String, dễ inspect từ redis-cli |
| `RedisTemplate<K,V>` | Values kiểu Java, hashes, sets/zsets, operations | Phải set key/value/hash serializers rõ |
| `ReactiveStringRedisTemplate` / `ReactiveRedisTemplate` | Reactive WebFlux pipelines | Không block event-loop; connection adaptation đúng |
| `RedisCacheManager` + Spring Cache | `@Cacheable` declarative result caching | Tên cache, TTL, null policy, transaction awareness |
| Spring Data Redis Repository | Entity Redis `@RedisHash`, `@TimeToLive` | Không thay JPA/RDS; index/expiry events có semantics riêng |
| `RedisMessageListenerContainer` | Pub/Sub notifications | Không có durable backlog |
| `StreamOperations` | Redis Streams, consumer groups, ACK | PEL/recovery/stream retention cần vận hành |

### 6.1. CRUD String với TTL

```java
package example.catalog;

import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

@Component
public class CatalogFlagStore {
    private final StringRedisTemplate redis;

    public CatalogFlagStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void putFeatureFlag(String tenantId, String flag, String value) {
        String key = "lab:flag:v1:" + tenantId + ":" + flag;
        redis.opsForValue().set(key, value, Duration.ofMinutes(10));
    }

    public String getFeatureFlag(String tenantId, String flag) {
        return redis.opsForValue().get(
            "lab:flag:v1:" + tenantId + ":" + flag);
    }

    public boolean removeFeatureFlag(String tenantId, String flag) {
        Boolean deleted = redis.delete(
            "lab:flag:v1:" + tenantId + ":" + flag);
        return Boolean.TRUE.equals(deleted);
    }
}
```

Đây là code minh họa thao tác TTL, **chưa có xác thực/validation/encoding key components**; không đưa `tenantId`/flag từ client chưa xác thực thẳng vào key của nhiều tenant. Production nên tạo `KeyBuilder` kiểm normalized identifiers, dùng tenantId từ trusted security context, giới hạn độ dài để tránh key explosion, và áp quyền theo service.

### 6.2. Các thao tác phổ biến với RedisTemplate

```java
// Giả sử StringRedisTemplate redis được inject qua Spring.
redis.opsForValue().set("lab:product:v1:1001", "{\"name\":\"Java\"}",
    java.time.Duration.ofMinutes(5));

Long views = redis.opsForValue().increment("lab:course:views:1001");
redis.opsForHash().put("lab:user:summary:123", "level", "BEGINNER");
redis.opsForSet().add("lab:course:tags:1001", "JAVA", "CLOUD");
redis.opsForZSet().add("lab:leaderboard:daily", "user-123", 105.0);
Long ttlSeconds = redis.getExpire("lab:product:v1:1001",
    java.util.concurrent.TimeUnit.SECONDS);
```

`increment` **không tự đặt TTL**, vì thế counters dùng cho ngày/hạn kỳ phải có **hợp đồng tạo expiry**; đặt `EXPIRE` sau `INCR` hai lệnh có race nếu process crash. Với dữ liệu cần atomic increment+expire dùng Lua script hoặc `SET` create-if-absent cùng TTL với chính sách rõ. Với sorted set có thể dùng score, nhưng **leaderboard** không phải nguồn chính cho điểm thưởng/tiền; dùng authoritative DB ledger và rebuild khi cache evicted.

### 6.3. Pipeline và transaction khác nhau

- **Pipeline:** gửi nhiều lệnh để giảm network round trips; **không đảm bảo atomic** như transaction.
- **MULTI/EXEC:** nhóm lệnh có protocol semantics, nhưng không phải distributed ACID transaction cùng RDS; phải hiểu cluster hash slots.
- **Lua EVAL:** một script thực thi atomic trên một Redis server/shard trong phạm vi hỗ trợ; script chậm làm block shard, và cluster multi-key scripts phải dùng cùng slot.
- **Spring `@Transactional`:** DB transaction không tự gom Redis writes vào cùng transaction RDS; tích hợp Redis transaction support là lựa chọn riêng và không tạo distributed transaction 2PC giữa hai hệ.

## 7. Serialization: tránh Java native serialization với dữ liệu không đáng tin

Spring Data Redis 3.5 reference cảnh báo **`RedisTemplate`/RedisCache mặc định có thể dùng `JdkSerializationRedisSerializer`** cho values; Java native deserialization của payload bị thao túng có thể dẫn tới lỗ hổng nghiêm trọng khi classpath chứa gadget. **Không đưa dữ liệu từ Redis không đáng tin vào Java object deserialization mặc định**. Trong ứng dụng thực, ưu tiên **String/JSON có schema và kiểu cụ thể**, hoặc binary protocol versioned/allowlisted.

### 7.1. String/JSON với ObjectMapper và DTO cố định

```java
package example.catalog;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Repository;

public record CourseView(String id, String title, long version) {}

@Repository
public class CourseCacheRepository {
    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;

    public CourseCacheRepository(
        StringRedisTemplate redis, ObjectMapper mapper) {
        this.redis = redis;
        this.mapper = mapper;
    }

    public void save(CourseView course) throws JsonProcessingException {
        redis.opsForValue().set("lab:course:v1:" + course.id(),
            mapper.writeValueAsString(course), Duration.ofMinutes(5));
    }

    public CourseView find(String id) throws JsonProcessingException {
        String json = redis.opsForValue().get("lab:course:v1:" + id);
        return json == null ? null : mapper.readValue(json, CourseView.class);
    }
}
```

Mục đích là chỉ deserialize vào `CourseView.class`, **không bật Jackson default typing cho type names lấy từ Redis**. Các top-level types cần tách file Java theo quy tắc Java compiler. Với DTO thay đổi theo schema, key namespace `v1/v2` hoặc JSON schemaVersion, kiểm tương thích trước rollout; khi phát hiện payload lỗi có thể evict **đúng key** rồi đọc source, không `FLUSHALL`.

### 7.2. `RedisTemplate<String,CourseView>` với serializer kiểu tường minh

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.data.redis.serializer.Jackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.StringRedisSerializer;

@Configuration
class TypedRedisConfig {
    @Bean
    RedisTemplate<String, CourseView> courseRedisTemplate(
            RedisConnectionFactory factory, ObjectMapper mapper) {
        RedisTemplate<String, CourseView> template = new RedisTemplate<>();
        template.setConnectionFactory(factory);
        template.setKeySerializer(new StringRedisSerializer());
        template.setHashKeySerializer(new StringRedisSerializer());
        template.setValueSerializer(
            new Jackson2JsonRedisSerializer<>(mapper, CourseView.class));
        template.setHashValueSerializer(
            new Jackson2JsonRedisSerializer<>(mapper, CourseView.class));
        template.afterPropertiesSet();
        return template;
    }
}
```

API `new Jackson2JsonRedisSerializer<>(ObjectMapper, Class<T>)` thuộc **Spring Data Redis 3.5.x**. Khi có nhiều DTO types hoặc cache methods trả nhiều lớp, **một typed serializer cho một DTO không deserialize tất cả types**; hãy tạo templates/cache configs theo type hoặc dùng JSON envelope codec có schema/allowlisted type mapping, tránh chấp nhận polymorphic class names từ dữ liệu không tin cậy.

### 7.3. Kiểu key và namespace

```text
app:env:tenant:domain:version:entity-id

catalog:prod:t-045:course:v2:1001
orders:stg:t-001:operation:v1:op-1007
analytics:prod:daily:leaderboard:v3:2026-11-29
```

Không đặt PII/email/phone hay full bearer token trong Redis keys vì keys xuất hiện trong logs, metrics, key analysis. Namespace giúp versioning và cleanup theo prefix, nhưng **không thay isolation**; nhiều tenant dùng chung instance vẫn cần authn/authz ở app và khả năng Redis account/key-pattern ACL theo edition.

## 8. Spring Cache: `@Cacheable`, `@CacheEvict` và `RedisCacheManager`

Spring Cache phù hợp với phương thức **đọc từ RDS có thể cache**: lần đầu truy vấn nguồn, các lần sau trả từ Tair trong TTL. Nó là abstraction ở **Spring service boundary**, không phải tính năng tự tạo source-of-truth hay consistency.

### 8.1. Cấu hình TTL, typed JSON và SCAN

```java
package example.catalog;

import java.time.Duration;
import java.util.Map;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.BatchStrategies;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.cache.RedisCacheWriter;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.serializer.Jackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.RedisSerializationContext;
import org.springframework.data.redis.serializer.RedisSerializer;

@Configuration
@EnableCaching
public class CatalogCacheConfig {
    @Bean
    RedisCacheManager cacheManager(
            RedisConnectionFactory factory, ObjectMapper mapper) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(2))
                .disableCachingNullValues()
                .computePrefixWith(name -> "catalog:prod:v1:" + name + "::")
                .serializeValuesWith(
                    RedisSerializationContext.SerializationPair.fromSerializer(
                        RedisSerializer.string()));

        RedisCacheConfiguration courseViews = defaults
            .entryTtl(Duration.ofMinutes(5))
            .serializeValuesWith(
                RedisSerializationContext.SerializationPair.fromSerializer(
                    new Jackson2JsonRedisSerializer<>(
                        mapper, CourseView.class)));

        return RedisCacheManager.builder(
                RedisCacheWriter.nonLockingRedisCacheWriter(
                    factory, BatchStrategies.scan(1000)))
            .cacheDefaults(defaults)
            .withInitialCacheConfigurations(
                Map.of("courseViews", courseViews))
            .transactionAware()
            .enableStatistics()
            .build();
    }
}
```

Mẫu dùng Spring Data Redis 3.5. Cache `courseViews` lưu **CourseView** typed JSON, còn cấu hình mặc định trên chỉ dành cho String values. **Không** dùng một serializer typed cho hàng chục DTO khác nhau; kiểm name/type/schema mỗi cache. `BatchStrategies.scan(1000)` giúp tránh default `KEYS` khi clear cache lớn, nhưng Tair proxy/cluster có giới hạn lệnh theo mode; phải thử trên edition thật. `@CacheEvict(allEntries=true)` vẫn là thao tác nặng nếu hàng triệu keys: ưu tiên evict đúng key.

### 8.2. Service với read cache và write invalidation

```java
package example.catalog;

import org.springframework.cache.annotation.Cacheable;
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseService {
    private final CourseRepository source;

    public CourseService(CourseRepository source) {
        this.source = source;
    }

    @Cacheable(
        cacheNames = "courseViews",
        key = "#tenantId + ':' + #courseId",
        unless = "#result == null"
    )
    public CourseView getCourse(String tenantId, String courseId) {
        // source truy vấn RDS và luôn lọc theo tenant đã xác thực.
        return source.loadView(tenantId, courseId);
    }

    @Transactional
    @CacheEvict(
        cacheNames = "courseViews",
        key = "#tenantId + ':' + #courseId"
    )
    public void rename(String tenantId, String courseId, String newTitle) {
        source.renameCourse(tenantId, courseId, newTitle);
        // CacheManager.transactionAware() trì hoãn evict tới after-commit
        // khi có Spring transaction; đây không phải distributed transaction.
    }
}
```

`CourseRepository` cần cài đặt và `CourseView` đã nêu ở mục 7; ví dụ này là **fragment ứng dụng**, không compile độc lập. Với Spring AOP, gọi `this.getCourse(...)` trong cùng class có thể bypass `@Cacheable`. `transactionAware()` chỉ điều phối cache operations so với Spring transaction, **không cung cấp ACID giữa RDS và Redis**; crash sau commit trước evict vẫn để stale cache cho tới TTL.

### 8.3. `@CachePut`, `sync=true` và null policy

| Cơ chế | Sử dụng | Cảnh báo |
| --- | --- | --- |
| `@Cacheable` | Đọc khi miss, hit trả cache | Giá trị stale giữa các lần invalidation |
| `@CachePut` | Luôn gọi method và ghi kết quả vào cache | DB write/cache put không tự cùng transaction |
| `@CacheEvict` | Xóa entry sau cập nhật | Thứ tự commit, key expression, cross-Pod local cache |
| `sync=true` | Provider có thể đồng bộ load theo key | Không mặc nhiên là distributed lock giữa các ACK Pods |
| `unless="#result == null"` | Tránh ghi null | Có thể không kết hợp hợp lệ với `sync=true` trong một số providers |

Spring Data Redis `RedisCacheManager` mặc định là **non-locking RedisCacheWriter**, các thao tác multi-command như `putIfAbsent` hoặc clear có thể overlap. Có locking writer nhưng khóa có thể ở **mức cache**, không theo từng entry, khiến throughput giảm. Với anti-stampede trên nhiều Pods, thiết kế single-flight/lease riêng khi thực sự cần (mục 12–13).

## 9. TTL, cache invalidation và data freshness

### 9.1. TTL không tự đồng bộ dữ liệu với RDS

`SET key value EX 300` giới hạn thời gian tồn tại của một entry kể từ lúc ghi. Nếu RDS đổi sau một giây, entry cũ có thể được trả tới gần 299 giây nữa nếu không evict. Redis phân biệt `TTL key=-1` (tồn tại nhưng không expiry) và `TTL key=-2` (không tồn tại). Tair còn có thể **evict key sớm hơn TTL** vì memory pressure theo `maxmemory-policy`.

| Dữ liệu | TTL lab tham khảo | Cách invalidation/độ stale |
| --- | --- | --- |
| Metadata khóa học | 5 phút | Evict sau tác giả chỉnh sửa |
| Giá/khuyến mãi hiển thị | 30–60 giây | Version/cache invalidate, checkout kiểm nguồn |
| Search recommendations | 5–15 phút | Background refresh, eventual consistency |
| Negative-cache not-found | 10–30 giây | Evict khi entity được tạo |
| Session revocation | Theo security policy | Không tự cho phép stale authorization |
| Stock reservation | Không coi cache là nguồn sự thật | RDS atomic transaction/stock ledger |
| Distributed lock lease | Vài giây có TTL | Fencing/idempotency, không phải business transaction |

Đây là **giá trị minh họa**, không phải mặc định Alibaba Cloud. Chọn dựa trên data volatility, business impact, cache memory, RDS cost và p99.

### 9.2. TTL jitter để tránh avalanche

Nếu hàng triệu keys được nạp gần đồng thời và đều hết hạn sau 300 giây, RDS có thể chịu một trận cache miss lớn. Rải TTL:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

Duration base = Duration.ofMinutes(4);
int extra = ThreadLocalRandom.current().nextInt(0, 61);
Duration ttl = base.plusSeconds(extra); // 240..300 seconds
redis.opsForValue().set(key, json, ttl);
```

Trong ví dụ trên **max TTL không vượt 300 giây**. Nếu business cần TTL tối thiểu 300 giây, chọn `300..360s` nhưng phải chấp nhận max stale dài hơn. TTL jitter phân tán expirations nhưng **không bảo đảm chống mọi hot-key breakdown**.

### 9.3. TTL và TTI

Spring Data Redis hỗ trợ TTI-like behavior (`enableTimeToIdle()`) khi có TTL, dùng access pattern phù hợp và Redis command support; **đọc bằng GET thông thường có thể không reset TTL**. Không bật TTI nếu các paths `@Cacheable` và `RedisTemplate` cùng truy cập key mà chưa thống nhất semantics. Tair command support theo edition/mode cần kiểm trước.

### 9.4. Cache-aside: mô hình khuyến nghị cho read model

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Course API
    participant C as Tair
    participant D as RDS
    U->>A: GET /courses/1001
    A->>C: GET catalog:...:1001
    alt Cache hit
        C-->>A: CourseView JSON
    else Cache miss
        C-->>A: nil
        A->>D: SELECT course
        D-->>A: CourseView
        A->>C: SET key JSON EX 300
    end
    A-->>U: DTO
```

**Write:** cập nhật RDS trước, sau commit evict đúng key; lần đọc kế tiếp nạp lại. **Read:** cache miss mới query RDS, set TTL, không biến cache miss thành `not found` nếu chưa kiểm source. Một `null` kết quả có thể được negative-cache với marker riêng/TTL ngắn nếu đã xác minh entity không tồn tại.

### 9.5. Những pattern thường gặp

| Pattern | Phù hợp | Rủi ro |
| --- | --- | --- |
| Cache-aside | Service tự điều phối đọc/evict | Stale window khi DB update |
| Read-through | Cache tier/proxy có loader | Không phải tính năng tự có từ Tair endpoint |
| Write-through | Ghi DB và cache theo flow có kiểm soát | Không tự có distributed ACID |
| Write-behind | Deferred source write | Mất writes nếu queue không bền; không dùng cho payment |
| Refresh-ahead | Hot data có lịch làm mới | Thêm load và coordination |
| Stale-while-revalidate | Read-only có SLA stale hợp lệ | Phải công bố timestamp/max-stale |

### 9.6. Evict sau commit và outbox

Nếu **invalidate trước DB commit**, một reader có thể cache giá trị cũ rồi giữ tới TTL. Nếu **invalidate sau commit**, process có thể crash giữa hai bước. Với yêu cầu cao, dùng **transactional outbox** cùng RDS write, phát `CourseUpdated(version=8)` qua broker (RocketMQ/SMQ), consumer evict đúng keys; cần retry/DLQ và version checks. **Ngay cả outbox cũng không tạo atomic RDS–Redis transaction**; reconciliation/TTL vẫn cần.

## 10. Cache stampede, penetration và avalanche

### 10.1. Ba tình huống khác nhau

| Lỗi | Hiện tượng | Ví dụ |
| --- | --- | --- |
| **Cache penetration** | Repeated requests cho keys không tồn tại, cache luôn miss, DB phải đọc | Bot gọi nhiều course IDs không hợp lệ |
| **Cache breakdown/stampede** | Một hot key hết hạn, rất nhiều threads cùng đọc DB | Course `1001` trong livestream |
| **Cache avalanche** | Nhiều keys expire/failover đồng loạt, DB chịu burst | 1 triệu keys đều TTL 300s |

### 10.2. Phương án bảo vệ

- **Negative caching:** cache marker `NOT_FOUND` TTL 10–30 giây sau khi RDS xác nhận; không coi null do DB timeout là not-found. Evict ngay khi tạo entity mới.
- **Single-flight per key:** chỉ một loader tiến hành DB read khi key miss, các callers khác chờ ngắn với bounded queue/timeout; local single-flight chỉ giải quyết trong một Pod.
- **Distributed lease:** cache loader lấy lease `SET key token NX PX`, nạp RDS và set cache, rồi release có kiểm ownership; không tự bảo đảm chính xác tuyệt đối khi lease hết giữa chừng.
- **TTL jitter:** rải expirations; kết hợp refresh-ahead cho hot catalog.
- **Admission control:** rate limit/cache miss QPS và DB bulkhead, tránh để Redis outage làm cạn RDS connections.
- **Stale-while-revalidate:** chỉ dùng cho dữ liệu được phép stale, có `lastUpdatedAt/maxStale`.
- **Bloom filter:** có thể giảm false lookups trên tập key tương đối ổn định; cần handle false positives và cập nhật khi thêm/xóa entities.

### 10.3. Tính capacity khi cache mất

```text
Read requests             = 10,000/s
Normal cache hit ratio    = 95%
Normal RDS reads          ≈ 500/s
Cache outage hit ratio    ≈ 0%
Potential RDS reads       ≈ 10,000/s (20x)
```

Không có lý do RDS tự chịu được **20 lần** tải chỉ vì cache hỏng. Khi fallback đọc DB, phải có **DB limiter/circuit breaker** hoặc trả degraded `503` cho requests vượt ngân sách; không vô hạn retry Redis rồi retry RDS.

## 11. Race conditions và kiểm soát dữ liệu cũ

### 11.1. Race: cache stale được ghi sau một lần invalidation

```mermaid
sequenceDiagram
    participant R as Reader A
    participant C as Tair
    participant D as RDS
    participant W as Writer B
    R->>C: GET course:1001 (miss)
    C-->>R: nil
    R->>D: SELECT course (version 7)
    D-->>R: version 7
    W->>D: UPDATE course to version 8; COMMIT
    W->>C: DEL course:1001
    R->>C: SET course:1001 version 7, EX 300
    Note over C: Stale version 7 lives until TTL
```

Đây là **stale reinsertion**: dù đã evict sau commit, reader đọc trước commit nhưng set cache **sau evict**. TTL hạn chế thời gian sai nhưng không xóa race. Không thể khẳng định “write DB rồi DEL cache” bảo đảm strong consistency.

### 11.2. Ba cấp giải pháp

1. **Eventual consistency có TTL:** chấp nhận stale vài giây/phút với catalog, kiểm `maxStale`.
2. **Versioned keys:** lưu `course:v8:id` và tham chiếu version trong RDS hoặc metadata; reader chỉ dùng version đã xác thực, bỏ entry cũ. Có thêm truy cập/version sync để thiết kế.
3. **Conditional cache write/CAS:** sau đọc DB, chỉ set cache nếu version hiện tại không vượt version ứng viên; dùng Lua/transaction hoặc cách đồng bộ được phép trên shard. Cần đảm bảo version nguồn monotonic và quy tắc xử lý concurrency.

**Đừng dùng Redis cache version làm chủ sở hữu thứ tự nghiệp vụ** nếu RDS là source of truth. Version cần đến từ DB transaction/aggregate, và invalidation events có thể out-of-order.

### 11.3. Read-your-writes và payment/stock

Một user vừa chỉnh sửa tên khóa học kỳ vọng thấy tên mới ngay; có thể bypass cache cho request đầu sau write hoặc thực hiện DB read. Với **payment, stock reservation hoặc revoke session**, độ stale có thể tạo rủi ro lớn hơn lợi ích cache: ưu tiên authoritative database hoặc một protocol security/consistency đã chứng minh; **không lấy việc cache hit làm bằng chứng giao dịch thành công**.

### 11.4. TTL và keyspace notifications không phải event journal

Redis `expired` notifications không bảo đảm gửi cho subscribers đang offline, không phải stream bền vững. Spring Data Redis Repository có thể tạo **phantom copy** để hỗ trợ `RedisKeyExpiredEvent`, tăng storage và yêu cầu cấu hình notifications; các sự kiện bị mất khi app tắt. Không sử dụng key expiration event làm **nguồn duy nhất** để hoàn tiền, hủy đơn hay thông báo SLA bắt buộc.

## 12. Redis Cluster hash slots, CROSSSLOT và multi-key operations

### 12.1. Key phân bổ vào các shards như thế nào?

Redis Cluster chia keyspace thành **16.384 hash slots**. Mỗi key được gán slot dựa trên CRC16 hoặc phần **hash tag** trong dấu `{...}`. Nhiều key nằm khác slots có thể ở các shards khác nhau; multi-key commands/Lua muốn atomic thường phải **trên cùng slot**.

```text
orders:{order-1001}:status
orders:{order-1001}:items
orders:{order-1001}:lock
                  ^^^^^
                  hash tag chung -> cùng slot

orders:order-1001:status
orders:order-1002:status
  có thể ở slots khác nhau
```

Hash tag là **công cụ locality**, không phải isolation/security. Đặt **mọi key** cùng hash tag `{global}` sẽ dồn cả workload vào một shard → hot shard, phá mục tiêu cluster. Chỉ group keys thực sự cần thao tác cùng slot, ví dụ một aggregate/order.

### 12.2. `CROSSSLOT` xử lý thế nào?

Nếu `MGET keyA keyB`, `MULTI/EXEC` hoặc script dùng keys thuộc slots khác nhau và mode không hỗ trợ routing đặc biệt, có thể thấy `CROSSSLOT Keys in request don't hash to the same slot`. Cách xử lý:

- Thiết kế hash tags chung **khi các keys thuộc một transaction logic**.
- Với batch đọc keys khác slots, chia thành **per-key/per-slot reads** và aggregate kết quả ở application; **không hứa atomic snapshot**.
- Không chuyển sang proxy mode chỉ để “làm biến mất” CROSSSLOT mà không đọc Tair command limitations; proxy có thể route một số commands nhưng không tạo ACID across shards.
- Kiểm `SELECT` và database index theo mode: Redis Cluster thường dùng DB 0.

### 12.3. Pipeline, SCAN và xóa keys

Pipeline giảm round trips, không tự sắp xếp atomic theo nhiều shards. `SCAN` lấy dữ liệu từng batch, **không phải snapshot nhất quán** và có thể lặp/bỏ entries khi keyspace thay đổi; hạn chế dùng cho business reconciliation. Tránh `KEYS *`, `FLUSHALL`, `FLUSHDB` trên production instance; các lệnh này có thể bị hạn chế và gây downtime. Khi cần cleanup theo version, dùng TTL, key namespace rotation hoặc background SCAN + unlink trong thời gian được phép.

### 12.4. Client topology và failover

Với Lettuce direct cluster:

- Bật **adaptive/periodic topology refresh** và kiểm client version hỗ trợ.
- Theo dõi **MOVED/ASK redirects**, connection/reconnect failures, DNS TTL, TCP keepalive và node IP reachability.
- Khi Tair thay đổi shards/master/endpoint, client phải cập nhật topology; không hardcode VIP cũ.
- Không retry mọi command mutating không idempotent ngay sau network timeout: `INCR` có thể đã được thực hiện dù response mất.

## 13. Distributed lease và giới hạn của Redis lock

Một số workloads muốn **một worker làm background refresh** cho mỗi hot key hoặc hạn chế chạy đồng thời export. Redis có thể cung cấp một **lease có TTL**, không phải distributed transaction. Dùng `SET lockKey ownerToken NX PX expiry` hoặc Spring `setIfAbsent(key,token,Duration)`; **không viết `SETNX` rồi `EXPIRE` hai lệnh** vì crash ở giữa có thể tạo lock không hết hạn.

### 13.1. Acquire lease bằng Spring Data Redis

```java
package example.catalog;

import java.time.Duration;
import java.util.UUID;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisLease {
    private final StringRedisTemplate redis;
    public RedisLease(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public String tryAcquire(String key, Duration ttl) {
        if (ttl == null || ttl.isZero() || ttl.isNegative()) {
            throw new IllegalArgumentException("TTL must be positive");
        }
        String token = UUID.randomUUID().toString();
        Boolean ok = redis.opsForValue().setIfAbsent(key, token, ttl);
        return Boolean.TRUE.equals(ok) ? token : null;
    }
}
```

`key` phải được xây bởi application từ trusted tenant/workload identifiers; không cho public client tự chọn global lock keys. Nếu Redis timeout **sau khi set NX thành công** nhưng trước khi client nhận response, kết quả **UNKNOWN**; không dùng một token mới để tự coi mình đã acquire. Token ở local có thể bị mất khi caller xử lý exception; lease tự hết hạn, nhưng việc mất quyền sở hữu phải được tính vào workflow.

### 13.2. Release lease đúng owner bằng Lua

```lua
-- KEYS[1] = lock key; ARGV[1] = owner token
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
else
    return 0
end
```

Không gọi `DEL lockKey` vô điều kiện: worker A có thể ngủ quá TTL, worker B acquire lease mới, rồi A tỉnh dậy và xóa lock của B. Dùng Spring Data Redis:

```java
import java.util.List;
import org.springframework.data.redis.core.script.DefaultRedisScript;

private static final String RELEASE_LUA =
    "if redis.call('GET', KEYS[1]) == ARGV[1] " +
    "then return redis.call('DEL', KEYS[1]) else return 0 end";

DefaultRedisScript<Long> script = new DefaultRedisScript<>();
script.setScriptText(RELEASE_LUA);
script.setResultType(Long.class);
Long removed = redis.execute(script, List.of(lockKey), ownerToken);
// 1 = removed own lease; 0 = not owner/already expired.
```

Snippet giả định `redis`, `lockKey` và `ownerToken` trong một service có quyền, không phải Java file độc lập. Một key trong script an toàn hơn cross-slot; với nhiều keys, phải cùng Redis Cluster slot và phù hợp Tair edition. Redis Lua chạy atomic đối với shard, **không tạo atomicity với RDS hoặc external APIs**.

### 13.3. Lease hết khi worker còn chạy: vẫn có thể ghi trùng

```text
A acquired lease (ttl 5s), bắt đầu viết RDS và bị GC pause 8s.
Lease A hết hạn; B acquired cùng key, bắt đầu xử lý.
A tiếp tục sau GC, vẫn ghi RDS dù không còn lease.
```

**Fencing token** là phiên bản tăng đơn điệu từ nguồn đáng tin, được resource đích kiểm tra: ghi `UPDATE ... WHERE version < incoming_fence` (hoặc rule cụ thể), reject stale worker A. Random UUID owner token trong Redis lease **không phải fencing counter**; nếu business exactly-once quan trọng, dùng **RDS unique constraints/idempotency ledger**, version checks và transactional outbox. Đừng quảng cáo “Redis lock bảo đảm payment không double-charge”.

### 13.4. Không lạm dụng lock

Nếu chỉ muốn tránh 20 Pods cùng gọi một catalog read, local single-flight + TTL jitter/cache refresh có thể đủ; distributed lock thêm round trips, contention và failover complexity. Khi cần locks trên nhiều regions hoặc tài nguyên có hậu quả tài chính, đánh giá cơ chế coordination mạnh hơn (DB lease với fencing, queue single consumer per key) thay vì dùng một Redis `SETNX` đơn giản.

## 14. Redis data structures, Pub/Sub, Streams và lựa chọn ApsaraMQ

### 14.1. Chọn kiểu dữ liệu

| Data structure | API Spring Data Redis | Tình huống |
| --- | --- | --- |
| String | `opsForValue()` | Cache JSON, counters, flags, leases |
| Hash | `opsForHash()` | Object properties nhỏ, per-field updates |
| Set | `opsForSet()` | Tag membership, distinct active IDs |
| Sorted Set | `opsForZSet()` | Leaderboard, scheduling order theo score |
| List | `opsForList()` | Queue đơn giản trong một key khi có lý do |
| Stream | `opsForStream()` | Append log với consumer groups/Pending Entries List |
| Bitmaps/HyperLogLog | `opsForValue()`/specialized operations | Compact counters/membership, sai số/semantics khác |

Không tạo **big hashes/zsets** chứa hàng triệu phần tử cho một key; shard CPU/network sẽ bị skew. Tài liệu Tair có giới hạn/tối ưu theo kiểu dữ liệu; dùng paging, per-entity partitioning và size budget.

### 14.2. Pub/Sub không có backlog

```java
// StringRedisTemplate redis
redis.convertAndSend("lab:catalog:changed", "course:1001:v8");
```

Subscriber có thể dùng `RedisMessageListenerContainer`. Redis Pub/Sub phát event tới **subscribers đang online**, không lưu backlog cho consumers offline; khi disconnect, message có thể **mất** đối với subscriber đó. Dùng để **cache invalidation hint** hoặc ephemeral notifications có thể được reconcile, **không dùng làm event journal duy nhất** cho thanh toán/đơn hàng.

### 14.3. Redis Streams có consumer group và pending list

Redis Streams giữ records trong stream trong giới hạn trimming/retention đã cấu hình. `XREADGROUP` cho nhóm consumers, record chưa ACK nằm trong **Pending Entries List (PEL)**; consumer crash cần recovery/claim pending, không chỉ đọc `>` mãi. `XACK` thường phải sau business commit; duplicate processing vẫn có thể xảy ra.

Ví dụ Spring Data Redis:

```java
// redis: StringRedisTemplate hoặc RedisTemplate với String codecs phù hợp.
import java.util.Map;
import org.springframework.data.redis.connection.stream.MapRecord;

MapRecord<String, String, String> record =
    org.springframework.data.redis.connection.stream.StreamRecords
        .newRecord()
        .in("lab:course:events")
        .ofMap(Map.of("eventId", "evt-1001-v8",
                     "type", "CourseUpdated"));
redis.opsForStream().add(record);
```

Đây là producer fragment; consumer phải tạo group theo version, chọn `ReadOffset.lastConsumed()`, dùng idempotent effect, ACK và quan sát PEL/lag. Tair cluster/command support cho Streams và integration mode phải kiểm theo instance. Nếu luồng events có **nhiều services, retry/DLQ/retention governance**, ApsaraMQ for RocketMQ/Kafka/SMQ thường phù hợp hơn việc tự xây toàn bộ quản trị message streams trên Redis.

## 15. Xử lý timeout, failover và fallback an toàn

Redis là **remote dependency**, không phải collection nội bộ JVM. Một ứng dụng trên ACK có thể gặp `RedisConnectionFailureException`, command timeout, `MOVED`/topology changes, `WRONGPASS`, `NOPERM`, `OOM command not allowed` hoặc `CROSSSLOT`.

| Triệu chứng | Nguyên nhân thường gặp | Phản ứng |
| --- | --- | --- |
| Connection refused/timeout | VPC, whitelist, SG, endpoint, maintenance | Kiểm network, bounded reconnect/retry |
| DNS lookup failed | Sai endpoint hoặc resolver | Kiểm DNS/VPC, dùng hostname Console thay VIP |
| `WRONGPASS`/`NOAUTH` | Username/password hoặc secret rotation sai | Stop retry vô hạn; sửa credential |
| `NOPERM` | ACL thiếu quyền key/command | Quyền tối thiểu cho account đúng use case |
| TLS handshake error | CA/hostname/mode không tương thích | Sửa truststore/certificate, không `trustAll` |
| `MOVED`/`ASK` | Direct cluster topology thay đổi | Lettuce cluster-aware, topology refresh |
| `CROSSSLOT` | Multi-key khác hash slots | Hash tags đúng aggregate hoặc split commands |
| `READONLY` | Write tới replica/chuyển master | Refresh topology, retry chỉ khi an toàn |
| `OOM`/evictions | Memory limit, eviction policy, big keys | Đo usage/policy, capacity/TTL/key design |
| Slow command | Big key, hot shard, Lua, network | Slow log/CloudDBA, tối ưu workload |
| `SerializationException` | Mismatch JSON schema/DTO | Evict đúng key khi safe, reload source |

### 15.1. Fail-open hay fail-closed?

- **Catalog metadata:** Tair lỗi có thể đọc RDS **với limiter** hoặc trả stale result có timestamp khi business cho phép.
- **Recommendations:** có thể trả danh sách hạn chế/empty với `degraded=true`.
- **Session/token revocation:** fail-open có thể là **bypass security**; dựa vào authoritative check theo policy.
- **Stock reservation/payment:** không được coi Redis cache miss/timeout là stock/payment thành công; xác thực RDS ledger.
- **Distributed lease:** không acquire được thì **không tự chạy job** cần exclusivity.

### 15.2. Không retry `INCR` hoặc `LPUSH` mù quáng

Sau timeout, Redis server có thể đã thực thi `INCR` hoặc `ZINCRBY` nhưng response không về. Retry tạo **effect thêm lần hai**. `GET` thường retry bounded được; `SET sameValue` có thể idempotent về value nhưng **reset TTL**; `PUBLISH` retry có thể phát hai thông báo. Với money/points use cases, dùng **event ID + RDS unique ledger/conditional writes**, không lấy Redis atomic increment làm bảo đảm exactly-once toàn hệ thống.

### 15.3. Circuit breaker và fallback cần bảo vệ RDS

Khi Redis bị outage, cho 20 Pods đồng loạt fallback DB không giới hạn sẽ tạo cache avalanche ngay ở RDS. Dùng DB bulkhead/concurrency cap, bounded timeouts, circuit breaker và response degradation phù hợp. Không chồng `Lettuce reconnect`, Spring Retry, Resilience4j và client retries vô hạn. Với Redis timeout, trả `503` cho noncritical workload khi RDS đang overload có thể an toàn hơn giả một kết quả thành công.

## 16. CloudMonitor/CloudDBA và số liệu ứng dụng

| Chỉ số | Tầng đo | Khi bất thường |
| --- | --- | --- |
| Cache hit/miss ratio | Spring Cache/app | Miss cao gây RDS QPS tăng |
| Redis/Tair QPS per instance/shard | Managed Tair metrics | Hot traffic, quota/capacity |
| Redis GET/SET p95/p99 | Lettuce/ARMS | Network/slow command/GC |
| Used memory/utilization | Tair node/shard | Evictions/OOM, uneven shards |
| `evicted_keys`, `expired_keys` | Tair | Evicted trước TTL hoặc avalanche |
| Active connections/denied connections | Client/Tair | Connection storm, pool/limit |
| Command error/timeout/redirect count | App/Lettuce | ACL/CROSSSLOT/failover |
| In/out bandwidth | Managed instance | Big payload/network bottleneck |
| Hot keys, big keys | CloudDBA | Shard skew, blocking HGETALL |
| Replica replication lag | Tair read splitting | Stale reads/read-your-writes |
| Slow logs/CPU/IO | Tair | Scripts/commands hoặc memory churn |
| RDS CPU/IO/connections | Authoritative DB | Stampede khi cache miss |
| Business stale data | Application audit | Missed invalidation/version bug |
| Instance cost/backup/storage | Billing | Overprovisioning/expensive tier |

Metric names trong bảng là **khái niệm**, không nhất thiết là nguyên tên CloudMonitor/Micrometer hiện có. Spring Data Redis `RedisCacheManager.enableStatistics()` cung cấp cache hits/misses cục bộ khi bật, không tự đo đúng hit rate toàn ACK cluster. Nếu dùng SLS/ARMS/OpenTelemetry, đặt labels **low-cardinality** (`service,command,cacheName,region,result`), không đưa raw customer ID, Redis key hay payload vào metrics.

### 16.1. CloudDBA tìm big/hot keys

Tair cung cấp **Top Key Statistics**, **Real-time Key Statistics** và **Offline Full Key Analysis** với phạm vi theo edition/instance. Một hot key bị 100.000 requests/s có thể làm một shard quá tải dù toàn cluster còn RAM. Big hashes/zsets có thể chiếm CPU khi `HGETALL`/delete, hoặc làm network saturation. Xem command footprint, count/member size, shard skew, slow log; không chỉ tăng RAM.

### 16.2. Alert có hành động

- Warning memory >70–80% lâu hoặc tăng nhanh; hiệu chỉnh theo edition và eviction policy.
- Critical `evicted_keys` tăng + cache hit ratio giảm + RDS QPS tăng.
- Redis p99 GET > SLO budget, connection/reconnect failures liên tục trong 5 phút.
- `WRONGPASS`/`NOPERM`/`CROSSSLOT` xuất hiện sau rollout; điều tra config.
- Session/tenant isolation error hoặc stale stock/payment state → **correctness incident**, không chỉ “cache miss”.

Ngưỡng là **ví dụ**, không phải mặc định Alibaba Cloud. Ghi incident UTC timeline, Tair instance ID đã masking, endpoint mode, relevant Request IDs/traces, key prefix/category và change versions; không in raw Redis URI kèm password.

## 17. Bảo mật VPC, TLS, ACL và multi-tenancy

| Lớp | Cần làm | Không nên |
| --- | --- | --- |
| VPC/SG/Whitelist | Chỉ cho private ECS/ACK source CIDRs | Mở public endpoint hoặc `0.0.0.0/0` |
| TLS | CA bundle và hostname verification nếu edition hỗ trợ | `trustAll`/disable peer check |
| Authentication | Custom Redis account/password, rotation | Hardcode root password trong Git |
| Authorization | Redis ACL/key patterns hoặc tách instance | Một admin account dùng mọi service |
| Control plane | RAM least privilege cho Tair Console/OpenAPI | Runtime workload được sửa whitelist/toàn instance |
| Secrets | Secret Manager/K8s encrypted secret/approved injection | In `redis://user:pass@host` vào logs |
| Multi-tenant | Tenant key prefix từ trusted security context | Tin raw `tenantId` từ user chưa xác thực |
| Serialization | Typed DTO/JSON validation và size limits | Untrusted Java native deserialization |
| Observability | Mask PII, TTL/retention phù hợp | Raw email/token/session payload trong logs |
| Backup | Quyền download/restore hẹp và mã hóa | Public backup hoặc snapshot từ prod ra lab tự do |

**RAM** kiểm soát ai quản lý managed Tair instance (control plane); **Redis ACL/account** kiểm soát lệnh/keys của kết nối ứng dụng (data plane). RAM role tốt không tự thay Redis authentication. Với password-free VPC option, càng cần network isolation và identity controls ở app.

### 17.1. TLS phải được bật cả ở server

Bật TLS trên Tair Console **nếu architecture/edition hỗ trợ**, tải CA đúng, cài SSL bundle ở Spring Boot, test certificate hostname. Một số classic direct mode không tương thích TLS; kiểm mode trước khi bật, tránh outage. Reuse connections để giảm TLS handshake overhead; không tạo `RedisClient` mỗi HTTP request.

### 17.2. Secret rotation

Kiểm account và policy có hỗ trợ overlapping credentials không. Khi rotate password, ứng dụng có thể giữ connections cũ còn sống rồi fail khi reconnect; thực hiện staged rollout/canary và có rollback. Không log old/new secrets, không hardcode Redis URI trong config map công khai.

### 17.3. Dữ liệu nhạy cảm và xóa

Không lưu full access tokens, OTP secrets hoặc PII không cần thiết trong cache. Với sessions, dùng TTL, revocation policy, encryption/access controls đúng nhu cầu; một key cache bị evict **không phải** sự kiện security revocation có audit. Khi xóa dữ liệu cá nhân, kiểm cache keys, replicas, backup/archive retention và restore policies để không làm tái xuất dữ liệu.

## 18. Failover, backup và disaster recovery

### 18.1. HA không đồng nghĩa zero lost writes

Tair master–replica, cluster và multi-zone options hỗ trợ failover theo topology, nhưng clients có thể gặp timeout/reconnect, replication lag hoặc **unknown write outcome**. Với cache thuần, RDS/PolarDB là nguồn để rebuild. Với Tair giữ dữ liệu gần-authoritative, phải xác định **RPO/RTO và persistence** chứ không mặc định managed Redis luôn bền tuyệt đối.

### 18.2. RDB, AOF và PITR

Theo tài liệu Tair 2026, **RDB snapshots** hỗ trợ backups định kỳ (tùy instance, chính sách mặc định thường mỗi ngày); **AOF** ghi các writes giúp giảm data loss window so snapshot-only nhưng không mặc nhiên zero loss; **PITR/Tair-Binlog** có ở một số Tair Enterprise editions/modes, không universal. Backup retention, restore destinations và khả năng phục hồi từng key tùy edition; trước khi dựa vào tính năng hãy xem instance class và Console.

### 18.3. Với cache thuần, rebuild có khi an toàn hơn restore

Restore một bản snapshot cũ có thể đưa **giá/permission/session đã hết hiệu lực** trở lại. Với derived catalog cache, thường chọn **key namespace rotation + gradual warmup từ RDS** thay vì restore outdated cache. Nếu dữ liệu như Stream/lease là nguồn cần giữ, cần source journal/backup/recovery thiết kế riêng và test tương thích.

### 18.4. Diễn tập recovery

1. Chốt RPO/RTO và loại dữ liệu (cache/authoritative/ephemeral queue).
2. Kiểm backup policy/retention/edition/TLS/ACL và cutover plan.
3. Restore vào **lab/new instance**, không overwrite Production tùy tiện.
4. Kiểm keys, TTL, serializer versions, instance endpoint/permissions.
5. Canary application reconnect, đo hit ratio, p99 và RDS fallback QPS.
6. Bật incremental warmup/rollout; giữ rollback và cleanup theo policy.

**Multi-zone không thay multi-region**: nếu Region unavailable, cần DR về data source, routing, replication và conflict resolution; không giả định `RedisTemplate` tự replicate qua Regions.

## 19. Performance tuning: pool, payload, key distribution

### 19.1. Connection budget

```text
Connections to Tair ≈
   (per-Pod effective connections × Pods)
 + other service connections
 + operator/monitoring clients
```

Ví dụ 40 Pods × 16 connections = **640** từ một Deployment. Với **direct cluster**, client mở connection tới nhiều shards nên thực tế có thể lớn hơn. Đo server-side connections/limits, max-wait/pool utilization. Lettuce có shared connections cho nhiều nonblocking operations; `max-active` không phải số requests tối đa app có thể phục vụ.

### 19.2. Big keys và payload

Tránh cache raw image/video lớn; lưu **OSS object key** và metadata trong Redis. Chia big hashes/zsets theo page/entity/time-window. Các thao tác `HGETALL`, `SMEMBERS`, `LRANGE 0 -1` trên key cực lớn gây latency và network burst; chọn paging/limited range. Khi xóa keys lớn, `UNLINK` có thể phù hợp hơn `DEL` nếu engine/mode hỗ trợ; kiểm docs và quota.

### 19.3. Pipeline và topology

Pipeline giảm network round trips của các lệnh độc lập, **không là transaction**. Với Redis Cluster direct, phân nhóm per slot/shard hoặc dùng individual operations; không hứa atomic snapshot toàn shards. Với Lua scripts, giữ script ngắn; một script dài có thể block shard. Hạn chế `KEYS` và full-instance SCAN trên Production.

### 19.4. Đo trước khi scale-up

Khi Redis p99 tăng, xem: (1) client pool wait/timeout/TLS; (2) hot/big keys, skew, CPU/memory/evictions; (3) latency RDS khi miss; (4) serialization payload/network; (5) shard count/topology. Chỉ sau đó chọn nâng cấu hình Tair hoặc chuyển cluster/direct theo benchmark/operational cost; không áp kết quả Redis local benchmark nguyên xi lên Tair VPC+proxy+TLS.

## 20. FinOps: chọn edition, TTL và size theo workload

### 20.1. Tair/Redis managed editions không chỉ khác RAM

Tair Redis-compatible có các choices như **Redis Open-Source Edition**, **Tair DRAM**, **persistent memory-optimized** và **ESSD/SSD-based** tùy Region/edition và sản phẩm. DRAM có latency thấp và hiệu năng cao hơn cho một số workloads; persistent memory/disk tiers ưu tiên một tỷ lệ **dung lượng/giá/độ bền** khác. Đừng suy mọi instance cùng `maxmemory-policy`: tài liệu Tair 03/2026 ghi:

- Redis Open-Source Edition và một số **Tair DRAM** dùng `volatile-lru` mặc định.
- **Tair persistent memory-optimized** có thể mặc định `noeviction`.
- Một số **ESSD/SSD-based** không hỗ trợ data eviction như DRAM.

Điều này ảnh hưởng trực tiếp tới application: cache thuần có thể chấp nhận eviction khi đầy; dữ liệu cần bảo tồn lại phải **fail writes có kiểm soát** hoặc tăng capacity. **Không mặc định** `volatile-lru` ở mọi tier và **không dùng eviction làm biện pháp delete đảm bảo**. Kiểm `maxmemory-policy`, supported commands và service limits trên instance thực.

### 20.2. Ước lượng kích thước bộ nhớ

Giả sử ứng dụng cache **2 triệu course summaries**, trung bình JSON payload **1 KiB**, key khoảng **80 bytes**:

```text
Raw JSON payload ≈ 2,000,000 × 1 KiB ≈ 1.91 GiB
Key bytes        ≈ 2,000,000 × 80 B  ≈ 0.15 GiB
Raw total        ≈ 2.06 GiB (chưa có Redis object/hash allocator overhead)
```

**2.06 GiB không phải instance size đề xuất**. Cần tính Redis metadata, allocator fragmentation, replication/snapshot buffers, connection memory, hot/cold data distribution, TTL/expiry, growth và failover headroom. Cluster sharding có key skew làm một shard đầy trước khi tổng memory đầy. Đo `MEMORY USAGE` trên sample keys trong lab (nếu command cho phép) rồi ngoại suy với safety factor và monitoring.

### 20.3. Cache hit-rate và tiết kiệm DB

```text
Inbound reads:         20,000/s
Hit ratio:             95%
Expected source reads: 20,000 × 5% = 1,000/s

Nếu hit ratio giảm còn 70%:
Source reads:          20,000 × 30% = 6,000/s
```

DB reads tăng **6 lần** dù user traffic không đổi. Đó là lý do phải đặt alert theo **miss-rate và RDS QPS**, không chỉ Tair memory. Hit rate có thể bị ảnh hưởng khi giảm TTL, thay prefix/schema, deploy version mới hoặc Tair failover/eviction.

### 20.4. Những hạng mục billing cần tách

| Hạng mục | Tác động | Cách tối ưu |
| --- | --- | --- |
| Instance/spec/edition | Memory, throughput, proxy/shard, HA | Chọn theo p99, eviction rate và growth |
| Cluster shards/replicas | Capacity và failover | Đừng tăng shards nếu hotkey vẫn cùng slot |
| Data persistence/backup/PITR | Storage và phục hồi | Bảo vệ dữ liệu cần thiết, tránh backup thừa |
| VPC/public/cross-region traffic | Networking/egress | Cùng Region/VPC nếu phù hợp data residency |
| Application ACK/ECS instances | Connection pools/CPU/serialization | Shared Lettuce client, bounded pools |
| RDS/PolarDB fallback traffic | Cache miss/incident cost | TTL, warmup và DB admission control |
| CloudMonitor/SLS/ARMS | Metrics/traces/log retention | Low-cardinality tags, sampling/redaction |
| App engineering/operational work | Rule tuning, failover, rebuild | Runbook, tests, change control |

Giá phụ thuộc **Region, edition, tính năng, số replicas/backup và billing model**; không áp một con số USD cố định. Với lab pay-as-you-go, đặt **budget alert** và cleanup checklist. Trước khi mua reserved instance/long-term subscription, đo workload mẫu và headroom.

### 20.5. Tỷ lệ chi phí trên business success

Một Redis cluster rẻ nhưng 5% cache writes bị OOM có thể làm RDS overload và mất doanh thu. Ngược lại cluster DRAM rất lớn không giải quyết **application key leak** hoặc missing TTL. So sánh theo **tổng chi phí trên một business operation hoàn tất đúng**, p95/p99, failure recovery và human operations, không chỉ cost/GiB.

## 21. Troubleshooting và runbook thực tế

### 21.1. Cây quyết định

```mermaid
flowchart TD
    START["Java application Redis failure"] --> A{"Kết nối được VPC endpoint?"}
    A -->|Không| NET["Check VPC, SG, whitelist, DNS, TLS, port"]
    A -->|Có| B{"Authentication/ACL ok?"}
    B -->|Không| AUTH["Check username/password/account ACL, secret rotation"]
    B -->|Có| C{"Cluster mode đúng?"}
    C -->|Không| MODE["Proxy=standalone, Direct=cluster; topology/slot"]
    C -->|Có| D{"Latency hay dữ liệu sai?"}
    D -->|Latency| PERF["Hot/big keys, pool, memory, slow logs"]
    D -->|Dữ liệu sai| DATA["TTL, stale race, serializers, source vs cache versions"]
    PERF --> FIX["Canary fix + load test + metrics"]
    DATA --> FIX
    FIX --> AUDIT["Document incident, rollback, cleanup"]
```

### 21.2. Bảng lỗi nhanh

| Triệu chứng | Đầu mối kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Spring Boot startup Redis connection fails | Host/port, Tair allowlist, VPC route | Không mở Internet; sửa source CIDR/endpoint |
| Local Redis chạy, Tair không | Private endpoint từ laptop không reachable | Bastion/VPN/approved tunnel, không public dài hạn |
| `WRONGPASS` với custom account | Username/password separate vs legacy format | Đối chiếu loại tài khoản, AUTH và client config |
| TLS `certificate_unknown` | CA/truststore, hostname/SNI | Download đúng chain, cấu hình SSL bundle |
| Direct cluster trả `MOVED` | App dùng standalone connection factory | Dùng `spring.data.redis.cluster.nodes`, topology refresh |
| Proxy endpoint bị cấu hình cluster | Client cố đọc cluster topology từ proxy | Chọn standalone profile cho proxy |
| `CROSSSLOT` trong MGET/script | Keys khác slots | Hash tag đúng aggregate, hoặc split batch |
| Redis `OOM` nhưng cluster tổng RAM thấp | Hot shard, big keys, maxmemory policy | Per-shard metrics, re-shard/key redesign |
| `@Cacheable` luôn MISS | Self invocation, prefix/key mismatches | Kiểm Spring proxy, SpEL, serializer, cache name |
| `ClassCastException` ở cache | Typed serializer không đúng DTO | Cache schema/version, key-specific evict, migration |
| Cache stale sau update | Evict trước commit/crash/invalidation missed | After-commit, TTL, outbox/reconcile |
| Key biến mất trước TTL | Eviction do memory | `evicted_keys`, `maxmemory-policy`, capacity |
| `TTL=-1` nhiều keys | Bỏ quên expiry khi SET/INCR/HSET | Rule TTL/cleanup, kiểm data model |
| RDS CPU tăng 10x khi Tair down | Cache stampede, unlimited DB fallback | DB limiter, stale cache policy, gradual warmup |
| Chậm sau Tair reshard/failover | Direct topology stale, reconnect storm | Refresh topology, connection backoff |
| `INCR` bị cộng hai lần sau timeout | Retry mutating command blindly | Idempotent business ledger, conditional write |
| Session hủy nhưng vẫn valid | Replica stale read hoặc cache TTL sai | Auth authoritative verification, fail-closed |
| Pub/Sub subscriber bỏ sót event | Offline window, no retention | Durable broker/Stream+ACK và reconciliation |
| `SCAN` chậm/keys lặp | Keyspace thay đổi, cluster fan-out | Background bounded cleanup; không dùng làm snapshot |

### 21.3. Runbook: ứng dụng không kết nối được Tair

1. Thu thập **Region/VPC/vSwitch, Console endpoint, port, architecture/mode**, Pod/ECS source IP và UTC time.
2. Kiểm DNS resolve endpoint (không hardcode VIP), TCP routing/SG/IP whitelist.
3. Kiểm account type, Redis AUTH username/password và ACL; rotation/expired secret.
4. Kiểm TLS mode và CA chain/certificate hostname; **không disable peer validation**.
5. Với direct cluster, kiểm reachability tới từng data shard theo topology, `MOVED/ASK`.
6. Test `PING` và lab-scoped `GET/SET` bằng approved client trong VPC; không `FLUSHALL`/dump secrets.
7. Sau sửa, canary một Pod rồi kiểm redis p99, reconnect count, API errors và RDS fallback.

### 21.4. Runbook: cache miss hàng loạt, RDS sắp quá tải

1. Kiểm `cache_hit_ratio` và `evicted_keys/expired_keys`, so với deploy/TTL/key prefix changes.
2. Kiểm Tair memory/p99/connection errors và RDS CPU/active connections.
3. **Giới hạn số DB fallback reads**, không để cả cluster đổ vào source.
4. Đặt stale result (nếu business cho phép) hoặc degrade 503 cho noncritical reads.
5. Với prefix thay đổi, dùng **gradual warmup**/background preload, không `FLUSHALL`.
6. Với hot keys, single-flight/refresh-ahead, bounded Redis lease và backoff.
7. Sau hồi phục, đối soát version freshness, business correctness và metrics; ghi lessons learned.

### 21.5. Runbook: sau failover đọc thấy dữ liệu cũ

1. Xác định current primary/replicas và read-splitting mode, replication lag metrics.
2. Kiểm `ReadFrom` của Lettuce, liệu app có đọc từ replica khi cần read-your-writes?
3. Kiểm cache data version vs authoritative RDS, không overwrite new DB state bằng Redis stale.
4. Với security/payment/stock, fail-closed hoặc authoritative read; đừng chữa bằng nâng TTL.
5. Test topology refresh/reconnect, event/invalidation repair, có owner và recovery SLA.

## 22. Bài thực hành: Spring Boot Catalog API với Tair Redis-compatible

### 22.1. Mục tiêu và phạm vi

Triển khai một Catalog API gồm hai đường đọc: **RDS authoritative source** và **Tair cache**. Thử TTL, `@Cacheable`, `@CacheEvict`, JSON serialization, stale reads, cache miss burst, direct/proxy differences và failure fallback. Nên bắt đầu với Redis OSS local/mock cho phần Spring Data Redis, sau đó kết nối **Alibaba Cloud Tair lab** nếu có quyền.

```text
Environment:           Staging/lab account, approved Region/VPC
Application:           Spring Boot 3.5 + Spring Data Redis + Lettuce
Datasource:            RDS MySQL test hoặc in-memory repository mock
Cache:                 Redis OSS local hoặc Tair Redis-compatible lab instance
Mode 1:                Standard/proxy endpoint, RedisStandaloneConfiguration
Mode 2 (optional):     Direct cluster endpoint, RedisClusterConfiguration
Credentials:           Custom Redis account least privilege; never root secrets
Network:               Private VPC, exact client IP whitelist, TLS if supported
Monitoring:            Tair CloudMonitor + CloudDBA + Micrometer/ARMS optional
Data:                  20 course IDs / 2 fake tenants / no real PII
Budget:                Explicit max-QPS/duration and instance cleanup owner
```

Nếu không có lab account/Tair instance, nộp code/config và **expected results**, ghi `NOT EXECUTED`; không tự mở public endpoint, tạo cloud tài nguyên hoặc giả lập ảnh Console thật. Các command dưới đây chỉ để học viên tự chạy trong môi trường được phép, **chưa được thực thi** khi soạn tài liệu.

### 22.2. Bước A — Tạo dữ liệu và source repository

1. Tạo bảng `courses` trong RDS lab hoặc fake repository có `tenant_id`, `course_id`, `title`, `version`, `updated_at`.
2. Tạo 20 khóa học giả lập, gồm cùng `course_id=1001` ở **hai tenants**, có titles khác nhau để kiểm isolation.
3. Có endpoint `GET /v1/courses/{id}` lấy tenant từ JWT/lab principal **đã xác thực**, không tin raw query param khi production.
4. Tạo method `CourseRepository.loadView(tenant,id)` và counter `source_reads_total` để đo số lần cache miss gọi DB.
5. Chỉ sử dụng cached DTO tối thiểu (`id,title,version`), không cache email/thông tin thanh toán.

### 22.3. Bước B — Kết nối standard/proxy

1. Lấy **VPC endpoint/port** của Tair instance từ Console; kiểm đúng Region/VPC với ECS/ACK.
2. Thêm nguồn IP/CIDR thực của Pod/ECS vào allowlist theo policy; dùng custom account/read-write đúng key prefixes.
3. Nếu đã bật TLS và mode hỗ trợ, nạp CA/SSL bundle; kiểm hostname.
4. Dùng `application.yml` mục 5 với `TAIR_HOST`, `TAIR_PORT`, `TAIR_USERNAME`, `TAIR_PASSWORD` inject từ secrets.
5. Chạy local Redis hoặc Tair lab `PING`/GET/SET, xác minh Spring Boot startup và `RedisHealthIndicator` nếu actuator được bật.

**Lưu ý khi không dùng username:** Nếu instance dùng chế độ **password-only** hoặc Redis local không có ACL username, hãy **bỏ hoàn toàn `spring.data.redis.username`** từ profile thay vì để chuỗi rỗng nếu driver/server hiểu `AUTH username password` khác `AUTH password`.

### 22.4. Bước C — Typed JSON và TTL

1. Dùng `CourseCacheRepository` ở mục 7, ghi key `lab:course:v1:1001` với TTL 5 phút.
2. `GET` từ cùng Spring instance trả đúng `CourseView` typed JSON.
3. Từ công cụ Redis được cấp quyền, xem `TTL` của **lab key**; còn thời gian sau `SET`, giảm dần, và sau expiry trả `-2`.
4. Ghi bằng serializer v2/một DTO khác trên namespace mới; xác nhận không deserialize payload cũ thành class sai.
5. Kiểm dữ liệu chứa ký tự tiếng Việt/Unicode và JSON escaped characters.
6. Kiểm `RedisTemplate<String,CourseView>` typed serializer hoạt động với `StringRedisSerializer` keys.

**Không** dùng `KEYS *`, `FLUSHALL` hoặc dump toàn bộ Production keys để xác minh lab. Chỉ đọc keys có prefix `lab:`.

### 22.5. Bước D — Spring Cache hit/miss

1. Bật `@EnableCaching`, `CatalogCacheConfig` mục 8.
2. Gọi `GET /v1/courses/1001` hai lần cùng tenant. Kỳ vọng **lần đầu DB read, lần sau cache hit**.
3. Gọi cùng ID dưới tenant khác; trả đúng dữ liệu riêng, không đọc shared key.
4. Ghi `source_reads_total` và Redis cache local hit/miss counters (nếu enabled).
5. Dùng method `rename` có transaction RDS và `@CacheEvict`, sau đó GET; phải thấy version mới từ DB.
6. Test `CourseService` self-invocation không qua Spring proxy để hiểu vì sao annotation có thể không chạy; sửa qua injected bean/architecture.
7. Test `@Cacheable` với `courseId` không tồn tại; không lưu null khi `disableCachingNullValues` và `unless` có hiệu lực.

### 22.6. Bước E — TTL jitter và avalanche

1. Tạo **1.000 lab keys** với TTL cố định 60s (không gây tải Production), ghi expired/miss histogram sau 60s.
2. Tạo 1.000 keys khác với TTL random **45–60s**, giữ maximum stale dưới 60s.
3. So số keys expire và số RDS reads/1-second bucket của hai policy.
4. Xác nhận jitter làm **phân bố** expiry/miss; không hứa peak luôn thấp hơn trong một sample nhỏ.
5. Kiểm `evicted_keys`: nếu Tair pressure, keys có thể mất **trước TTL**, làm test phải diễn giải theo thực trạng.

### 22.7. Bước F — Cache penetration và negative caching

1. Gửi 100 requests tìm `courseId=does-not-exist` với fake DB.
2. Không negative cache, mỗi miss có thể gọi DB; đo `source_reads_total`.
3. Thêm marker `NOT_FOUND` riêng TTL **10 giây**, chỉ sau khi DB **thật sự xác nhận không tồn tại**, không sau timeout.
4. Lặp requests; verify DB reads giảm, 404 vẫn đúng.
5. Tạo entity có cùng ID; invalidate negative marker và verify GET trả entity mới.
6. Không cache error `RDS_UNAVAILABLE` dưới dạng `NOT_FOUND`; đó là sai business state.

### 22.8. Bước G — Cache stampede khi hot key hết hạn

1. Warm cache `course:1001`, cho TTL ngắn 5s trong lab.
2. Khi key hết hạn, gửi **20 concurrent GET** từ 2 Pods/processes.
3. Đếm số source DB reads và Redis SET attempts; không giả định `@Cacheable` tự dedup across Pods.
4. Thử local single-flight/lease `SET NX EX` với token, fallback bounded wait; so DB reads.
5. Mô phỏng loader bị pause quá lease TTL, một loader khác acquire; hiểu tại sao lease alone không đảm bảo exactly-once.
6. Với source-of-truth mutation, dùng RDS conditional version/idempotency thay vì tin lease.

### 22.9. Bước H — Proxy vs direct cluster (nâng cao, tuỳ quyền)

1. **Không đổi mode** của instance Production. Nếu có hai lab instances/clone đã được duyệt, tạo profile proxy (host/port) và profile direct (cluster.nodes).
2. Kiểm `RedisClusterConfiguration` + Lettuce topology refresh ở direct, endpoint reachability to shards và `MOVED/ASK`.
3. Tạo `orders:{order-1001}:status` và `orders:{order-1001}:items`; verify cùng hash slot nếu client expose `CLUSTER KEYSLOT`.
4. Thử `MGET` hai keys khác slots trong **direct test** và ghi nhận `CROSSSLOT` nếu engine/command restriction tương ứng.
5. Không chọn `database=3` để cách ly tenant trong Redis Cluster; kiểm DB0.
6. Đo p95/p99 small GET ở mỗi mode dưới cùng workload/TLS/instance specs, không kết luận “direct luôn nhanh hơn” từ một số đo.

### 22.10. Bước I — Failover/Redis outage có kiểm soát

1. Trong **lab**, chặn kết nối của một app instance tới mock Redis hoặc tắt local Redis; không gây failover thật cho Production.
2. Gửi 10 GET Catalog; đo timeout, circuit breaker và DB fallback concurrency.
3. Nếu RDS mock chỉ cho **5 concurrent reads**, xác nhận request thừa được giới hạn/degraded, không tạo 100 DB connections.
4. Khôi phục Redis; canary reconnect và dần warm cache, đo hit rate/p99.
5. Test mutation `INCR` timeout response ambiguous bằng fake Redis; không tự retry và cộng hai lần.
6. Ghi rõ nếu dữ liệu là session/revocation thì fallback phải theo security policy, không trả valid session giả.

### 22.11. Bước J — Bảo mật, ACL, TLS và backup

1. Dùng custom Redis account chỉ được commands/key patterns cần thiết; thử command bị cấm trên lab và xác nhận `NOPERM`.
2. Test sai password/CA/endpoint và xác minh báo lỗi đúng nguyên nhân, không giảm security để “sửa nhanh”.
3. Kiểm secrets không xuất hiện trong JVM startup logs, Actuator env, Helm values hoặc Git.
4. Xác nhận traffic đi **VPC endpoint** và source IP whitelist có hạn, không public.
5. Kiểm Tair backup/restore policy phù hợp edition, RPO/RTO; **chỉ test restore tới new lab instance** nếu có quyền và ngân sách.
6. Dọn accounts/test keys/new instances theo approval, không xóa dữ liệu người khác.

### 22.12. Bước K — FinOps và dashboard

1. Thu thập Redis GET/SET p95/p99, hit/miss, `evicted_keys`, memory/shard, active connections và RDS reads.
2. Dự toán 2 triệu keys × average payload + metadata/safety factor thay vì mua theo raw JSON bytes.
3. So tài nguyên Tair standard vs cluster/DRAM/PMEM theo p99, consistency requirements, failover, backup và giá.
4. Tạo cost alert cho lab; dừng các load generators khi đã đạt mục tiêu kiểm thử.
5. Viết kết luận **“mô hình này dùng cache-aside”**, nêu timeout/fallback, RPO/RTO và known limitations.

### 22.13. Biểu mẫu nộp kết quả

```text
Environment/Region/Tair edition/engine version/architecture:
Spring Boot/Spring Data Redis/Lettuce versions:
Connection mode and endpoint type (never print secrets):
VPC/IP whitelist/TLS/ACL verification:
DTO and serializers/key namespace/cache names:
TTL/jitter/negative cache settings and observed TTL:
Cache hit/miss and authoritative DB read counts:
Write transaction/eviction behavior and stale race finding:
Hot key/stampede metrics and single-flight/lease limits:
Direct-mode slot/CROSSSLOT behavior if tested:
Tair p95/p99, memory, evictions, connections, hot/big key results:
Failover/reconnect/circuit/fallback and RDS concurrency:
Security findings, observability dashboards, cost estimates:
Cleanup: lab instances/keys/accounts and budget status:
Status for each test: EXECUTED / EXPECTED / NOT EXECUTED:
```

## 23. Kiểm thử có thể lặp lại: serialization, TTL, tenant isolation và failure

### 23.1. Unit test KeyBuilder, không cần kết nối Redis

Một `KeyBuilder` là nơi **tập trung hóa key convention, validation và namespace version**:

```java
package example.catalog;

import java.util.Objects;
import java.util.regex.Pattern;

public final class CacheKeys {
    private static final Pattern SAFE_ID =
        Pattern.compile("[A-Za-z0-9_-]{1,64}");

    private CacheKeys() {}

    private static String safe(String component) {
        Objects.requireNonNull(component, "component");
        if (!SAFE_ID.matcher(component).matches()) {
            throw new IllegalArgumentException("Unsafe cache key component");
        }
        return component;
    }

    public static String course(String environment, String tenantId,
                                String courseId) {
        return "catalog:" + safe(environment) + ":" + safe(tenantId)
            + ":course:v1:" + safe(courseId);
    }
}
```

Test:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CacheKeysTest {
    @Test
    void includesTenantAndVersion() {
        assertEquals("catalog:stg:t001:course:v1:1001",
            CacheKeys.course("stg", "t001", "1001"));
        assertNotEquals(
            CacheKeys.course("stg", "t001", "1001"),
            CacheKeys.course("stg", "t002", "1001"));
    }

    @Test
    void rejectsUnsafeCharacters() {
        assertThrows(IllegalArgumentException.class,
            () -> CacheKeys.course("prod", "../other", "1001"));
    }
}
```

**Lưu ý:** Key format `catalog:env:tenant:course:v1:id` ở đây là chuẩn ví dụ. Để Spring Cache và manual `RedisTemplate` tương tác cùng key, phải **dùng cùng KeyBuilder/prefix/serializer**; không mặc định `@Cacheable` key expression và `CacheKeys.course` tạo key giống nhau. Tenant ID phải lấy từ authenticated context; validation key **không thay authorization**.

### 23.2. Integration test `StringRedisTemplate` trên lab Redis

```java
package example.catalog;

import static org.assertj.core.api.Assertions.assertThat;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.redis.core.StringRedisTemplate;

@SpringBootTest
class RedisTtlIntegrationTest {
    @Autowired StringRedisTemplate redis;

    @Test
    void setWithTtlAndReadBack() {
        String key = "lab:test:v1:ttl:case001";
        try {
            redis.opsForValue().set(key, "ok", Duration.ofSeconds(30));
            assertThat(redis.opsForValue().get(key)).isEqualTo("ok");
            Long ttl = redis.getExpire(key, TimeUnit.SECONDS);
            assertThat(ttl).isNotNull();
            assertThat(ttl).isBetween(1L, 30L);
        } finally {
            redis.delete(key); // Chỉ xóa đúng lab key
        }
    }
}
```

Test này **đòi một Redis/Tair server thật** ở test profile, không tự tạo instance. Chạy bằng approved local/mock Redis hoặc Tair sandbox. Không để CI connect vào **Production Tair** chỉ vì đã inject `TAIR_HOST` ở runner environment. TTL assertion có thể cần biên sai số nhỏ nếu test runner chậm/GC pause; đừng giữ 1s TTL rồi viết test sleep không ổn định.

### 23.3. Integration test Spring Cache

Một test nên chuẩn bị fake `CourseRepository` đếm calls:

```text
Given source.loadView(t001,1001) -> version 7, counter starts at 0.
When getCourse(t001,1001) twice:
  expect counter=1; both results version 7.

When source.renameCourse commits version 8 via proxied service:
  expect redis cache key invalidated/updated according to policy.
When getCourse(t001,1001) again:
  expect counter=2, result version 8.

When getCourse(t002,1001):
  expect a different cache key and t002's own data.
```

**Không** test với `new CourseService(repo)` nếu mục tiêu là kiểm Spring AOP annotation: đối tượng new thủ công không có caching proxy. Inject bean từ `ApplicationContext`, setup cache manager đúng profile và cleanup only lab keys.

### 23.4. Mock fault injection mà không đụng Production

| Test | Mô phỏng | Điều kiện đạt |
| --- | --- | --- |
| Cache unavailable | Local Redis stop hoặc proxy giả timeout | App giữ RDS fallback **bounded** hoặc trả degraded status đúng |
| Bad Redis password | Wrong credentials trong test profile | Startup/command báo auth error, không retry vô hạn |
| Deserialization mismatch | Key chứa JSON schema cũ | Handle validation/evict đúng key rồi reload |
| Hot key expired | 20 concurrent requests miss cùng key | Đo DB loader count, không tuyên bố local `sync=true` bảo vệ across Pods |
| Database unavailable | Cache miss khi DB down | Trả 503/unknown, không negative-cache là NOT_FOUND |
| Replica lag | Fake read-from-replica trả version cũ | Business source check khi cần read-your-writes |
| Lease expired | A pause quá TTL, B acquire mới | Stale writer bị fencing/DB condition chặn |
| Redis timeout after INCR | Mock commit rồi mất response | Không tự retry và cộng hai lần |
| Cross-slot command | Direct Redis Cluster với keys khác slots | Fail/rework key design, không disable guards |

### 23.5. Tiêu chuẩn đạt qua ba mức kiểm tra

1. **Correctness:** không cross-tenant cache leakage, không stock/payment success giả, write invalidation đúng trong phạm vi đã công bố.
2. **Resilience:** Tair outage không làm RDS mất kiểm soát; app biết phân biệt `not found` với `unavailable`, timeout/retry bounded.
3. **Performance:** accepted reads p95/p99 đạt SLO và hit rate giúp giảm RDS reads; workload không tạo hot/big keys hay connections vượt budget.

Lấy **dữ liệu đo có timestamps và instance profile**; không nộp sơ đồ dự kiến rồi đánh dấu đã benchmark.

## 24. Ma trận nghiệm thu 45 tiêu chí

| Mã | Trọng tâm | Điều kiện PASS |
| --- | --- | --- |
| T01 | Phân biệt Redis/Tair | Biết managed Redis-compatible vs OSS client và extensions |
| T02 | Standard mode | Dùng Redis standalone connection với managed endpoint |
| T03 | Cluster proxy | App dùng proxy endpoint với connection model phù hợp |
| T04 | Cluster direct | App dùng Redis Cluster topology-aware client |
| T05 | Change mode | Biết cloud-native mode có giới hạn cutover/clone |
| T06 | VPC network | Endpoint/SG/whitelist đúng, không mở public bừa |
| T07 | Credentials | Custom account, username/password theo AUTH mode |
| T08 | TLS | SSL bundle/CA/hostname verification khi instance hỗ trợ |
| T09 | Boot starter | Boot 3.5 + Spring Data Redis + Lettuce tương thích |
| T10 | Timeouts | Connect/read timeout bounded theo API deadline |
| T11 | Pool sizing | Per-Pod × replicas phù hợp Tair connection budget |
| T12 | `StringRedisTemplate` | GET/SET với TTL đúng |
| T13 | Typed `RedisTemplate` | Keys String, values CourseView JSON đúng |
| T14 | Serialization security | Không deserialize native Java từ untrusted payload |
| T15 | JSON versioning | Key namespace/version hoặc schema migration rõ |
| T16 | `@Cacheable` | Lần đầu DB read, lần hai hit theo cùng key |
| T17 | `@CacheEvict` | After-commit invalidation theo transaction policy |
| T18 | Proxy/AOP | Không nhầm self invocation với proxied call |
| T19 | Null-cache policy | Không cache null quá lâu hoặc nhầm unknown với not-found |
| T20 | TTL | Có expiry theo business freshness, `TTL=-1/-2` được hiểu |
| T21 | TTL jitter | Expiry rải và max stale vẫn theo policy |
| T22 | Cache-aside | Miss đi RDS, update authoritative trước invalidate |
| T23 | Stale race | Nhận diện read old → DB commit → DEL → stale SET |
| T24 | Multi-tenant keys | Cùng courseId nhưng tenant khác không chia data |
| T25 | Negative cache | Chỉ cache NOT_FOUND sau source xác nhận, TTL ngắn |
| T26 | Stampede | Hot key expiry không làm RDS overload |
| T27 | Avalanche | Cache outage có bounded RDS fallback |
| T28 | Cluster hash slots | Biết hash tags và 16.384 slots |
| T29 | CROSSSLOT | Multi-key same slot hoặc split operations |
| T30 | Scan/keys | Tránh `KEYS *` và `FLUSHALL` trên production |
| T31 | Hot/big keys | CloudDBA phát hiện shard skew, data model tối ưu |
| T32 | Redis lease | `setIfAbsent` có TTL, owner token random |
| T33 | Lua release | Compare token rồi DEL, không xóa lease người khác |
| T34 | Fencing | Worker quá TTL không thể ghi stale business update |
| T35 | Pub/Sub | Biết subscriber offline có thể mất event |
| T36 | Redis Streams | Hiểu PEL/ACK/recovery, không coi đúng 1 lần |
| T37 | Eviction policy | Biết volatile-lru/noeviction khác theo edition |
| T38 | HA | Biết failover có transient errors/replica lag |
| T39 | Backup/PITR | RDB/AOF/PITR theo edition/retention, có restore drill |
| T40 | Security | RAM control plane, Redis ACL data plane, private TLS |
| T41 | Monitoring | Cache hit/miss, p99, memory/evictions, per-shard metrics |
| T42 | Error runbook | WRONGPASS/NOPERM/MOVED/OOM/CROSSSLOT có cách xử lý |
| T43 | FinOps | Có sizing payload+overhead, cost/editions và alerts |
| T44 | Lab reliability | Không load-test hoặc failover Production; có mock/sandbox |
| T45 | Cleanup | Keys/secrets/instances lab được dọn theo approval |

### 24.1. Các anti-pattern điển hình

| Anti-pattern | Rủi ro | Cách cải thiện |
| --- | --- | --- |
| Dùng `RedisTemplate` default JDK serialization với bytes không tin | Deserialization attack | Typed JSON/allowlisted schema |
| Một key `course:1001` dùng chung mọi tenant | Cross-tenant data exposure | Trusted tenantId + namespaced keys |
| Dùng Tair cluster direct với standalone client | MOVED/ASK failures | Cluster-aware Lettuce config |
| Dùng proxy endpoint như native Redis Cluster | Topology/discovery sai | Standalone/proxy config |
| Dựa `database=5` để cách ly tenant trên Cluster | SELECT unsupported/isolation yếu | Key prefixes + ACL/instance |
| `KEYS *` hoặc `FLUSHALL` để làm sạch Production | Block/delete rộng | SCAN controlled, TTL/version rotation |
| Không TTL cho mọi cache keys | Memory creep/evictions | TTL policy theo domain |
| Evict cache trước DB commit | Reader có thể repopulate stale data | After-commit + version/invalidation repair |
| Redis failure là `not found` | 404 sai, security/business bugs | Phân biệt unavailable/unknown |
| Redis cache là nguồn duy nhất cho payment/stock | Mất dữ liệu hoặc oversell | RDS ledger/transaction |
| `@Cacheable(sync=true)` được coi distributed lock | Concurrent loads across Pods | Explicit single-flight/lease/bulkhead |
| `DEL lock` không kiểm owner | Xóa lease của worker mới | Lua compare-and-delete |
| Cache miss fallback DB unlimited | Cache outage làm sập RDS | Bounded fallback/circuit/rate limit |
| Token Redis `INCR` retry sau timeout | Double count | Idempotency ledger/conditional update |
| Pub/Sub làm queue giao dịch quan trọng | Mất messages khi subscriber offline | ApsaraMQ/Streams với durable policy |
| Bật TLS client mà server không hỗ trợ | Handshake errors | Kiểm edition/mode/CA |
| Fix TLS bằng `trustAll` | Nguy cơ MITM/credential leak | Proper CA truststore |
| Mở public Tair endpoint để debug | Security exposure | Private VPC/bastion/approved tunnel |
| Giám sát tổng cluster memory, không xem từng shard | Hot shard đầy sớm | Per-shard metrics/CloudDBA |

## 25. Checklist Production: Spring Data Redis kết nối Tair an toàn

### 25.1. Kiến trúc và hiệu năng

- [ ] Đã xác định **Redis OSS / Redis Open-Source Edition / Tair Enterprise Edition** đúng nhu cầu command, latency và chi phí.
- [ ] Đã chọn **standard, cluster proxy, cluster direct hoặc read/write splitting** theo workload thực và hỗ trợ của edition.
- [ ] Có source-of-truth rõ: RDS/PolarDB cho payment, orders, stock và các cập nhật nghiệp vụ bắt buộc.
- [ ] Có số liệu capacity/QPS, hit ratio, p95/p99, memory per-shard, shard skew, peak/burst và tăng trưởng dự báo.
- [ ] Tair VPC endpoint đúng Region/VPC; application dùng **DNS hostname**, không hardcode VIP.
- [ ] Nếu mode **proxy**, app dùng standalone/proxy connection configuration.
- [ ] Nếu mode **direct cluster**, app dùng Redis Cluster-aware Lettuce, topology refresh, reachable shard IPs.
- [ ] Đã kiểm `SELECT`, `CROSSSLOT`, `SCAN`, transactions/Lua và command restrictions theo mode.
- [ ] Redis Cluster hash tags chỉ dùng cho các keys cần cùng slot, không gom toàn bộ traffic vào một tag.
- [ ] Có connection pool/shared client/timeout tương thích với ACK HPA replicas và Tair max connections.
- [ ] Có key namespace/version, TTL, dữ liệu gọn, không có big/hot keys chưa được xử lý.
- [ ] Không dùng cache cho raw media/large payloads; ảnh/video trong OSS, Redis giữ metadata/pointers.
- [ ] Đo p95/p99 của endpoint **qua VPC+TLS/proxy topology thật**, không suy từ local Redis benchmarks.

### 25.2. Data correctness, caching và fallback

- [ ] `RedisTemplate`/Spring Cache có **String/typed JSON serializer**; không deserialize native Java từ payload không tin cậy.
- [ ] Spring Cache `@EnableCaching`, `@Cacheable`, `@CacheEvict` chạy qua Spring proxy, không bypass self-invocation.
- [ ] Các cacheNames/DTO/version/SpEL keys đã được review và có test schema compatibility.
- [ ] Key có tenant isolation từ **trusted authorization context**, không chỉ rely on key prefixes.
- [ ] TTL được chọn theo allowed staleness; cache updates có after-commit invalidation hoặc repair/reconciliation.
- [ ] Có xử lý stale reinsertion race, versioning hoặc max-stale bound cho data critical.
- [ ] Có negative cache TTL ngắn và phân biệt `NOT_FOUND` với `REDIS/RDS_UNAVAILABLE`.
- [ ] Hot key có single-flight/refresh-ahead/capped load, không để RDS stampede khi key hết hạn.
- [ ] TTL jitter không vượt business freshness maximum.
- [ ] Redis outage có **bounded DB fallback**, circuit breaker/retry budget và degraded contract đúng.
- [ ] Dùng `SET NX` với TTL + owner token và Lua compare-delete nếu cần lease.
- [ ] Với external side effects, có RDS idempotency ledger/version/fencing; không xem lease là exactly-once.
- [ ] Pub/Sub chỉ dùng cho ephemeral notifications; critical events có durable broker/outbox hoặc Stream recovery design.
- [ ] Không auto-retry `INCR`, `LPUSH`, `ZINCRBY` hoặc other non-idempotent commands sau unknown outcome.

### 25.3. Bảo mật, độ bền và phục hồi

- [ ] IP whitelist/SG/NetworkPolicy theo nguồn ECS/ACK chính xác, không public mở rộng.
- [ ] Có custom application Redis account, ACL theo commands/keys và secret rotation plan.
- [ ] RAM policies cho Tair **control plane** không được cấp tràn cho application runtime.
- [ ] TLS/CA/hostname verification được bật nếu edition/mode hỗ trợ; không disable verification.
- [ ] Secrets không có trong Git, plaintext Helm values, logs hoặc Actuator public endpoints.
- [ ] PII/session/authentication data có retention, encryption/authorization và deletion/revocation policy.
- [ ] Có RPO/RTO, HA failover/read replica consistency contract, backup/restore drill theo edition.
- [ ] Nếu cache chỉ là derived data, có phương án rebuild từ RDS/PolarDB không phục hồi stale auth/price keys.
- [ ] Nếu sử dụng PITR, đã xác nhận **instance class/Region/edition/retention** hỗ trợ trước khi dựa vào tính năng.
- [ ] Có quy trình controlled cutover/new instance khi thay đổi cluster mode/Region hoặc major engine version.

### 25.4. Observability, FinOps và change management

- [ ] Có cache hit/miss, Redis QPS/latency, evictions/expiry, memory per-shard, connections, error codes.
- [ ] Có CloudDBA big/hot key review, RDS miss load alerts và app-side timeout/circuit metrics.
- [ ] SLS/ARMS logs có correlation IDs, no raw secrets/PII và retention hợp lệ.
- [ ] Có canary test trước khi đổi TTL, key schema, serializer, eviction policy hoặc topology.
- [ ] Đã tính capacity theo **payload + metadata + fragmentation + replication buffers + headroom**.
- [ ] Tài nguyên Tair/ACK/RDS/monitoring có cost allocation labels, budget alerts và cleanup plan.
- [ ] Có runbook network/auth, cluster topology, cache miss avalanche, stale data, evictions/OOM, failover.
- [ ] Có integration tests và chaos tests trong lab; không gây outage/benchmark trên production.
- [ ] Kết quả nghiệm thu và các giới hạn đã biết được ghi lại cùng exact version/profile.

## 26. Tài liệu chính thức tham khảo (Alibaba Cloud và Spring)

Các tài liệu được đối chiếu với thông tin **năm 2026**. Tair có nhiều editions và mode khác nhau; tính năng hoặc giới hạn có thể thay đổi theo Region, kernel minor version và cấu hình instance. Khi triển khai, **Console instance cụ thể và tài liệu product API đúng version** quyết định hành vi thực tế; các ví dụ ở đây không thay cho kiểm thử.

### 26.1. Alibaba Cloud Tair / Redis-compatible: tổng quan và kết nối

- [What is Tair (Redis OSS-compatible)?](https://www.alibabacloud.com/help/en/redis/product-overview/what-is-apsaradb-for-redis) — các edition, standard/cluster/read-write splitting và lựa chọn mode (2026).
- [Tair connection prerequisites](https://www.alibabacloud.com/help/en/redis/user-guide/connection-preparation) — VPC/IP allowlist/SG, ECS/ACK access (05/2026).
- [Connect using client code](https://www.alibabacloud.com/help/en/redis/user-guide/use-a-client-to-connect-to-an-apsaradb-for-redis-instance) — Redis clients Java Jedis/Lettuce/Spring Data Redis, accounts và port (08/2026).
- [Authentication methods](https://www.alibabacloud.com/help/en/redis/user-guide/logon-methods) — password-only, username/password, password-free VPC, whitelists (05/2026).
- [View Tair endpoints](https://www.alibabacloud.com/help/en/redis/user-guide/view-endpoints) — hostname/VIP, endpoint/port, public vs private (08/2026).
- [Manage public endpoints](https://www.alibabacloud.com/help/en/redis/user-guide/apply-for-a-public-endpoint-for-an-apsaradb-for-redis-instance/) — why VPC is recommended (08/2026).
- [Enable TLS encryption](https://www.alibabacloud.com/help/en/redis/user-guide/enable-tls-encryption) — supported architectures, CA, mode-specific restrictions (07/2026).
- [Connect with TLS client code](https://www.alibabacloud.com/help/en/redis/user-guide/use-a-client-to-connect-to-an-apsaradb-for-redis-instance-that-has-ssl-encryption-enabled) — certificates/hostname/client parameters (07/2026).

### 26.2. Tair cluster, quotas và vận hành

- [Cluster architecture and proxy/direct modes](https://www.alibabacloud.com/help/en/redis/product-overview/cluster-master-replica-instances) — shard/proxy/direct/HA (08/2026).
- [Direct connection mode for cluster clients](https://www.alibabacloud.com/help/en/redis/user-guide/use-a-private-endpoint-to-connect-to-an-apsaradb-for-redis-instance) — Redis Cluster protocol, client versions, Lettuce compatibility (02/2026).
- [Switching proxy/direct in cloud-native clusters](https://www.alibabacloud.com/help/en/redis/support/why-am-i-unable-to-switch-between-the-proxy-mode-and-the-direct-connection-mode-when-i-use-cloud-disk-based-cluster-instances) — restore/clone/cutover restrictions (03/2026).
- [Command limits for cluster/read-write splitting](https://www.alibabacloud.com/help/en/redis/developer-reference/limits-on-commands-supported-by-cluster-and-read-write-splitting-instances) — SELECT, scripts, multi-key/cross-slot limitations (10/2026).
- [Redis and Tair limits](https://www.alibabacloud.com/help/en/redis/product-overview/limits) — key structures and sizing considerations (03/2026).
- [Identify and handle large/hot keys](https://www.alibabacloud.com/help/en/redis/user-guide/identify-and-handle-large-keys-and-hotkeys) — CloudDBA statistics and mitigation.
- [Tair observability](https://www.alibabacloud.com/help/en/redis/product-overview/observability) — real-time/offline analysis and monitoring.
- [Default eviction policies](https://www.alibabacloud.com/help/en/redis/support/how-does-apsaradb-for-redis-evict-data-by-default) — DRAM/Redis vs PMEM/SSD policies (03/2026).
- [Troubleshoot memory usage](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-the-high-memory-usage-of-an-apsaradb-for-redis-instance) — OOM/fragmentation, key management (08/2026).
- [Backup and restoration solutions](https://www.alibabacloud.com/help/en/redis/user-guide/backup-and-restoration-solutions/) — RDB/AOF/Tair-Binlog, PITR by edition (08/2026).
- [Automatic and manual backup](https://www.alibabacloud.com/help/en/redis/user-guide/automatic-or-manual-backup) — policy and retention (06/2026).
- [Restore to a point in time](https://www.alibabacloud.com/help/en/redis/user-guide/use-data-flashback-to-restore-data-by-point-in-time) — edition-specific PITR prerequisites/limits (06/2026).

### 26.3. Spring Boot 3.5 và Spring Data Redis 3.5

- [Spring Boot 3.5 — Working with NoSQL technologies](https://docs.spring.io/spring-boot/3.5/reference/data/nosql.html) — Lettuce default, `spring.data.redis.*`, SSL bundles, auto-configuration.
- [Spring Boot 3.5 — Common application properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/) — cluster.nodes, connect/command timeouts, Lettuce pool/topology refresh.
- [Spring Data Redis 3.5 — RedisTemplate and serialization](https://docs.spring.io/spring-data/data-redis/reference/3.5/redis/template.html) — operations, serializer options and Java native deserialization warning.
- [Spring Data Redis — Redis Cache](https://docs.spring.io/spring-data/redis/reference/redis/redis-cache.html) — RedisCacheManager, TTL/TTI, SCAN, cache writer, statistics.
- [Spring Data Redis 3.5 — Typed JSON serializer API](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/serializer/Jackson2JsonRedisSerializer.html) — explicit ObjectMapper/DTO constructor.
- [Spring Data Redis 3.5 — Streams](https://docs.spring.io/spring-data/data-redis/reference/3.5/redis/redis-streams.html) — XREADGROUP, PEL, acknowledgment and recovery.
- [Spring Data Redis 3.5 — Pub/Sub](https://docs.spring.io/spring-data/redis/reference/3.5/redis/pubsub.html) — RedisMessageListenerContainer and delivery semantics.
- [Spring Data Redis 3.5 — Repository TTL](https://docs.spring.io/spring-data/redis/reference/3.5/redis/redis-repositories/expirations.html) — `@TimeToLive`, expiration/keyspace events, phantom copies and limitations.

## 27. Tổng kết: lựa chọn và vận hành Redis/Tair cho Java service

| Tình huống | Lựa chọn hợp lý | Điểm kiểm tra quan trọng |
| --- | --- | --- |
| App nhỏ, cache catalog ít dữ liệu | Tair standard + Lettuce + Spring Cache | TTL, JSON typed, RDS source |
| Cluster managed muốn dễ dùng | Tair cluster **proxy** + standalone config | Proxy endpoint, command support |
| Throughput/latency cần client route shards | Cluster **direct** + Lettuce RedisCluster | Topology, hash slots, MOVED/ASK, TLS/mode |
| Đọc rất nhiều từ replicas | Read/write splitting khi cho phép stale | Replication lag/read-your-writes |
| Business-critical updates | RDS/PolarDB transaction, Redis derived cache | Idempotency, versioning, after-commit eviction |
| Hot cache keys/stampede | TTL jitter, single-flight, bounded DB fallback | CloudDBA hot keys, safe lease, no overload |
| Notifications không quan trọng | Redis Pub/Sub hoặc ephemeral event | Consumer offline có thể mất |
| Durable event processing | ApsaraMQ hoặc Streams có owner/recovery design | DLQ, retention, ACK/idempotent effect |
| Cache data cần restore | Tair persistence/backup theo edition | RPO/RTO, stale data on restoration |
| Production đa tenant | Trusted tenant keys + ACL/VPC/TLS | Không cross-tenant, no leaked PII |

**Kết luận:** Với Spring Boot trên Alibaba Cloud, `spring-boot-starter-data-redis` và Lettuce cho phép sử dụng **Tair Redis OSS-compatible** với phần lớn lệnh Redis phổ biến. Nhưng thiết kế Production phải đúng **mode kết nối (proxy/direct), TTL/serialization, cache consistency, failure semantics, RDS fallback, Redis ACL/TLS và metrics theo shard**. Cache có thể bị evict, hết hạn hoặc gián đoạn; vì vậy **business source of truth và idempotency** phải được bảo vệ độc lập. Tối ưu thành công không chỉ là tăng cache hit ratio mà còn là giữ **dữ liệu đúng, p99 ổn định, khả năng khôi phục và tổng chi phí có thể kiểm soát**.








