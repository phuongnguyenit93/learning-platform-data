# Đánh giá nhu cầu cụm Redis so với cache cục bộ hoặc Memcached

> **Chương:** Redis phân tán  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Ra quyết định có cơ sở khi chọn Caffeine cache trong JVM, Redis độc lập/Redis có dự phòng, Redis Cluster hoặc Memcached; xác định lúc nào cần thêm độ phức tạp của cache phân tán và cách đánh giá hiệu năng, tính đúng đắn, độ mới, dung lượng, chi phí cùng rủi ro vận hành.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **cache cục bộ**, **shared cache**, **replicated Redis**, **Redis Cluster** và **Memcached phân mảnh phía client**.
2. Xác định các yếu tố khiến một ứng dụng chỉ cần Caffeine L1, cần Redis/Memcached chia sẻ, hay thực sự cần Redis Cluster phân chia hash slot.
3. So sánh latency mạng, tỷ lệ hit, memory duplication, throughput, eviction, TTL và công việc vận hành trên cùng workload.
4. Thiết kế yêu cầu consistency/invalidation khi có nhiều API replicas mà không nhầm khả năng “dùng chung cache” với sự nhất quán tức thời với DB.
5. Hiểu trade-off: Redis hỗ trợ cấu trúc dữ liệu phong phú và các cơ chế deployment/replication/cluster, còn Memcached ưu tiên key–value cache đơn giản, ephemeral và client-side distribution.
6. Tính sơ bộ ngân sách RAM/CPU/network/replication, tải DB khi miss, headroom khi lỗi và chi phí toàn tuyến.
7. Sử dụng Caffeine, Redis và Spring Cache đúng phạm vi; không ngộ nhận một `CacheManager` ghép nhiều provider đã là L1→L2 tự động.
8. Xây dựng benchmark, ma trận quyết định, migration plan và runbook để chứng minh lựa chọn trước khi triển khai production.

## 1. Câu hỏi cần giải quyết không phải “Redis có mạnh hơn Caffeine không?”

Giả sử một hệ thống Spring Boot phát triển từ một process lên 16 pods. Mỗi pod giữ cache của danh mục sản phẩm. Khi số lượng request tăng, đội ngũ đề xuất “chuyển tất cả cache sang Redis Cluster” vì muốn khả năng mở rộng.

Đề xuất đó chưa đủ thông tin. Có ít nhất bốn vấn đề độc lập:

- **Độ trễ:** truy cập RAM trong cùng JVM có thể tránh network RTT; một Redis GET vẫn phải qua socket, command queue và deserialize.
- **Dung lượng:** 16 cache JVM có thể lặp lại cùng working set, làm tổng RAM tăng; shared cache có thể giảm bản sao dữ liệu logic nhưng thêm overhead server.
- **Độ mới:** có 16 L1 riêng thì một DB update không tự xóa entry trên 15 JVM khác. Redis dùng chung cũng không tự đồng bộ với transaction DB.
- **Sẵn sàng và tải:** Redis độc lập có thể thành điểm lỗi chung; Redis HA hoặc Cluster đòi hỏi topology, failover, capacity headroom và quy trình vận hành.

**Lựa chọn đúng phụ thuộc workload và hợp đồng dữ liệu, không phụ thuộc nhãn “distributed” hay “in-memory”.** Một ứng dụng nhỏ có thể dùng Caffeine rất hiệu quả; một ứng dụng lớn có thể dùng Caffeine L1 kết hợp Redis L2; một hệ thống session hoặc ephemeral cache rất đơn giản có thể chọn Memcached.

### Bốn lựa chọn cơ bản

```mermaid
flowchart TB
    API["Nhiều API instances"] --> L["Mỗi JVM có Caffeine L1 riêng"]
    API --> RC["Redis đơn / Redis HA"]
    API --> CL["Redis Cluster: nhiều primary, hash slots"]
    API --> MC["Memcached nodes: client phân phối keys"]
    L -. "Có thể bổ sung L2" .-> RC
    L -. "Có thể bổ sung L2" .-> CL
    L -. "Có thể bổ sung L2" .-> MC
    RC --> DB["Nguồn DB / upstream khi miss"]
    CL --> DB
    MC --> DB
```

Mũi tên tới DB là **logic fallback của ứng dụng**, không có nghĩa Redis hoặc Memcached tự nạp dữ liệu từ DB.

## 2. Phân loại yêu cầu trước khi chọn công nghệ

Hãy viết rõ một bảng yêu cầu thay vì xuất phát từ sản phẩm:

| Yêu cầu | Câu hỏi cần đo/trả lời |
| --- | --- |
| **Access pattern** | Đọc cùng một key từ một pod hay nhiều pod? Hotset thay đổi thường xuyên không? |
| **Working set** | Có bao nhiêu key đang được truy cập lại trong một khoảng hiệu quả? Payload và overhead lớn bao nhiêu? |
| **Latency** | SLO p95/p99 là bao nhiêu? Có bao nhiêu network hop được phép? |
| **Throughput** | GET/SET/s ở đỉnh, tỷ lệ burst, số client và mức lệch hot key? |
| **Freshness** | Được stale tối đa bao lâu sau DB commit? Có read-your-writes không? |
| **Failure policy** | Cache outage cho phép trả stale, đọc DB giới hạn hay phải fail closed? |
| **Capacity** | RAM/heap mỗi pod, shared memory, replication, headroom và giới hạn kích thước item? |
| **Data model** | Chỉ cần GET/SET value hay dùng hash/set/sorted set/script/stream? |
| **Security** | Tenant separation, network isolation, ACL/TLS, secret rotation, dữ liệu được phép lưu? |
| **Operations** | Đội ngũ có quản lý cluster, failover, reshard, backup, monitoring không? |
| **Cost** | Tiền RAM, CPU, network giữa zone, số node, nhân lực vận hành và DB fallback? |

Chưa có câu trả lời cho những hàng này thì “dùng Cluster cho chắc” có thể tạo hệ thống đắt hơn và khó kiểm soát hơn nhưng không cải thiện correctness.

## 3. Phân biệt năm kiến trúc thường bị gọi chung là “cache Redis”

| Mô hình | Keyspace logic | Kết nối từ ứng dụng | Tính chất chính |
| --- | --- | --- | --- |
| **Caffeine local-only** | Một cache độc lập trong mỗi JVM | Truy cập RAM cục bộ | Latency thấp; duplication, inconsistency giữa JVM |
| **Redis standalone** | Một Redis primary | TCP/TLS tới server | Shared cache đơn giản; một primary chịu tải/giới hạn memory |
| **Redis primary–replica + Sentinel/managed HA** | Một keyspace primary, replicas chứa bản sao | Client theo primary/failover | Dự phòng, tùy policy có replica reads; **không tự chia dataset** |
| **Redis Cluster** | 16.384 hash slots phân cho nhiều primaries | Cluster-aware client theo slot owner | Sharding, thêm memory/throughput theo shard, có replica/failover tùy topology |
| **Memcached nodes** | Các item phân tán theo routing của client/proxy | Client gửi key đến node được chọn | Shared ephemeral key-value cache, phân vùng thường do client kiểm soát |

**Điểm quyết định:** cần shared cache không đồng nghĩa phải triển khai Redis Cluster. Một Redis primary managed có HA có thể đủ cho cache nhỏ và vừa; Cluster có ích khi **một primary không còn đáp ứng tốt kích thước/tải** và shardable data phù hợp.

## 4. Caffeine: cache tại chỗ nhanh và đơn giản

Caffeine là thư viện cache in-process cho Java. Một `Cache<K,V>` được nhiều thread trong cùng JVM truy cập thông qua API concurrent của thư viện.

Ưu điểm:

- Lookup hit không có network RTT tới Redis.
- Không phải vận hành Redis server chỉ để lưu một hotset nhỏ.
- Hỗ trợ eviction/admission, `maximumSize`/`maximumWeight`, expiry, loader, statistics và refresh theo các API phù hợp.
- Single-flight/atomic loading theo key trong **cùng cache instance** có thể tránh duplicate source loads.
- Hiệu quả khi hotset thực sự nằm gọn trong heap và mỗi pod dùng lại entry đủ nhiều.

Giới hạn:

- Mỗi JVM có cache riêng; 16 pods có 16 L1 khác nhau.
- Restart/scale-out tạo cache lạnh; có thể làm tăng tải nguồn.
- Caffeine không tự đồng bộ invalidate trên các JVM.
- RAM cache cạnh tranh với heap nghiệp vụ và GC.
- Mất process thì mất cache cục bộ; không có built-in replication cross-process.
- Thread-safe container không làm object cached mutable trở thành thread-safe.

### Ví dụ scope

```text
Pod A (JVM A): Caffeine A -> product p17 revision 12
Pod B (JVM B): Caffeine B -> product p17 revision 11
Pod C (JVM C): Caffeine C -> MISS

Các JVM không tự thấy nhau. Một DB commit không tự làm
Caffeine B nhận revision 12.
```

**Kết luận:** Caffeine rất phù hợp làm L1; để dùng local-only, phải chấp nhận hệ quả về duplication, cold start và invalidation hoặc xây đường đồng bộ riêng.

## 5. Local cache không đồng nghĩa một cache per request

Để nhiều thread dùng chung Caffeine, ứng dụng thường tạo một instance có vòng đời dài:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LocalCacheConfig {
    @Bean
    public Cache<ProductKey, ProductSnapshot> localProducts() {
        return Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(30))
            .recordStats()
            .build();
    }
}
```

Trong ví dụ, `ProductKey`/`ProductSnapshot` là các kiểu ứng dụng; bean singleton mặc định được inject vào service, không khởi tạo lại cho mỗi HTTP request.

**Các nguyên tắc:**

- Key immutable, đủ tenant, locale, projectionVersion và policy input.
- Value immutable hoặc copy-on-read khi ứng dụng có thể mutate.
- Không cache trực tiếp JPA entity mutable/lazy rồi dùng xuyên thread.
- Không dùng `ThreadLocal` với kỳ vọng chia sẻ cache giữa mọi thread.
- `maximumSize` giới hạn entry count, không trực tiếp giới hạn heap bytes.
- `expireAfterWrite` giới hạn tuổi từ lần ghi cache, **không** chứng minh DB không đổi.

Một local cache rất nhanh nhưng chứa dữ liệu sai tenant hoặc cũ không thể được đánh giá là thành công.

## 6. Redis standalone: shared cache không cần sharding

Một Redis primary có thể phục vụ nhiều ứng dụng qua network:

```text
Pod A --\
Pod B ---+--> Redis primary --> cache hit/miss
Pod C --/
```

Lợi ích so với local-only:

- Nhiều JVM dùng chung một cache keyspace.
- Có thể tái sử dụng entry do pod khác populate.
- Không nhân toàn bộ shared dataset theo số API replicas.
- Server quản lý TTL, memory policy, key types, scripting và các tính năng Redis phù hợp.
- Warm-up của một pod mới có thể đi Redis thay vì đánh trực tiếp DB.

Rủi ro:

- Mọi L2 read phụ thuộc network và Redis latency.
- Một primary có giới hạn RAM, CPU, event-loop, network và client connectivity.
- Outage có thể ảnh hưởng tất cả API pods cùng lúc.
- Nếu Redis cache được invalidate sai, toàn fleet cùng nhận ảnh hưởng.
- Redis không tự giải quyết stale giữa DB và cache; source còn là authoritative.
- Một Redis đơn không tự scale dung lượng bằng cách chỉ thêm replica.

**Khi nào thử Redis standalone trước?** Khi cần dữ liệu chia sẻ giữa nhiều JVM và working set/ops còn phù hợp một primary có ngân sách dự phòng rõ. Nếu cần HA, bổ sung phương án Sentinel/managed failover phù hợp thay vì mặc định phải chia 16.384 slot.

## 7. Redis HA khác Redis Cluster

Hai mục tiêu thường gặp:

**Tăng khả năng khôi phục khi primary lỗi**

- Dùng primary–replica với Sentinel hoặc cơ chế managed HA/failover.
- Replica giữ **bản sao** dataset primary.
- Failover có thể promote replica, cập nhật endpoint/role.
- Async replication có thể khiến một số cache writes mới nhất bị mất khi primary lỗi.
- Không biến capacity logical dataset tăng theo số replicas.

**Tăng capacity/throughput bằng sharding**

- Dùng Redis Cluster với nhiều primary sở hữu các hash slots.
- Thêm primary cần phân phối/reshard slot/key.
- Một Redis key/slot vẫn có owner cụ thể; một hot key chưa tự chia tải.
- Các replica gắn với shard để dự phòng hoặc read routing theo policy.
- Client cần hỗ trợ topology, MOVED/ASK, retry giới hạn và địa chỉ node đúng.

Chọn HA khi yêu cầu chính là **tính sẵn sàng**. Cân nhắc Cluster khi **bài toán sharding thật sự tồn tại** và năng lực vận hành đủ để quản lý nó.

## 8. Redis Cluster giải bài toán gì?

Redis Cluster sử dụng 16.384 **hash slots**; mỗi key được ánh xạ vào một slot và mỗi slot có primary sở hữu tại thời điểm đó.

```mermaid
flowchart LR
    A["Client cluster-aware"] --> S["hash slot(key)"]
    S --> P1["Primary 1: nhóm slots"]
    S --> P2["Primary 2: nhóm slots"]
    S --> P3["Primary 3: nhóm slots"]
    P1 -.-> R1["Replica 1"]
    P2 -.-> R2["Replica 2"]
    P3 -.-> R3["Replica 3"]
```

Lợi ích:

1. Phân dataset logic sang nhiều primaries để vượt giới hạn RAM của một primary.
2. Phân QPS và traffic theo các slots, hữu ích nếu key distribution cân bằng.
3. Hỗ trợ điều chỉnh ownership bằng resharding khi thêm/bớt primary.
4. Tùy topology, replication/failover giúp khôi phục shard bị lỗi.
5. Cluster-aware clients có thể khám phá owner và redirect.

Giới hạn và chi phí:

- Nhiều node hơn, topology, deployment, monitoring, backups và incident procedures phức tạp hơn.
- Một số multi-key operations/script/transaction yêu cầu key **cùng hash slot**.
- Hot key/tenant dồn vào một slot không tự được chia chỉ vì cluster có thêm node.
- Resharding có CPU/network/latency/memory overhead.
- Replica lag, failover và bất đồng bộ replication vẫn có thể xảy ra.
- Redis Cluster chỉ hỗ trợ DB index 0, không dùng nhiều logical Redis databases như một chiến lược phân vùng.

**Quan trọng:** Redis Cluster không tự biến cache thành nguồn có consistency mạnh hay transaction với DB.

## 9. Redis Cluster không phải “một Redis server thật lớn”

Một key thường chỉ thuộc một hash slot/primary, thay vì được chia value thành nhiều mảnh trên nhiều primary.

Ví dụ:

```redis
CLUSTER KEYSLOT product:t42:p17
CLUSTER SHARDS
CLUSTER INFO
```

Client phải biết slot owner; khi resharding, có thể nhận:

- `MOVED`: redirect phản ánh ownership mới, client nên refresh mapping.
- `ASK`: redirect tạm trong lúc slot/key đang migrate, không được coi là owner map vĩnh viễn.

Một thao tác nhiều key có thể gặp `CROSSSLOT` nếu key không cùng slot. Hash tag như:

```text
cart:{tenant42:cart17}:items
cart:{tenant42:cart17}:totals
```

giúp đưa các key liên quan vào cùng slot. Nhưng không dùng một hash tag `{tenant42}` cho mọi key của tenant quá lớn, vì có thể tạo hot slot.

**Khi đánh giá Cluster, hãy hỏi workload có cần multi-key atomic operations không, key có lệch tải không và driver có cluster-aware thật không.**

## 10. Memcached: cache key–value phân tán tối giản

Memcached thường được dùng như một dịch vụ cache **ephemeral** cho các item key–value. Đặc điểm nền tảng:

- GET/SET/DELETE, multi-get, thao tác tăng/giảm số và CAS theo giao thức/client phù hợp.
- Tập trung vào data cache dạng value; không có bộ cấu trúc dữ liệu Redis phong phú theo cùng nghĩa.
- Nhiều Memcached nodes có thể được client hoặc proxy dùng để **phân vùng key**.
- Thường không có native data replication/failover giống Redis primary–replica.
- Không dựa vào persistence để khôi phục toàn bộ cache như một database.
- Có cơ chế slab allocation/eviction; hành vi cụ thể theo version/config và workload.
- Một node chết thường khiến các key mà client ánh xạ tới node đó bị miss; ứng dụng phải load từ nguồn và/hoặc thay mapping.

**Ưu điểm:** đơn giản, ít chức năng không dùng, phù hợp các cache value độc lập và chấp nhận mất toàn bộ/số phần cache khi server lỗi.

**Hạn chế:** không nên coi Memcached là lựa chọn tương đương Redis nếu ứng dụng thực sự cần Redis hashes, sorted sets, Lua scripts, streams, pub/sub, persistence hoặc cơ chế failover/replication cụ thể.

## 11. Memcached “cluster” thường do client quyết định ánh xạ

Một nhóm node Memcached có thể hoạt động như:

```text
key K
  -> Client hashing/routing
      -> Node A hoặc Node B hoặc Node C
  -> GET / SET / MISS
```

Việc thêm node D thay đổi routing; các key trước đó ở B có thể được định tuyến sang D, nơi chưa có dữ liệu.

Hai cách ánh xạ minh họa:

```text
Modulo:
  owner(K) = nodes[hash(K) mod N]

Consistent hashing:
  owner(K) = ring.successor(hash(K))
```

Với mapping modulo đơn giản từ 4 lên 5 nodes, tỷ lệ key đổi owner có thể rất lớn (xấp xỉ 80% trong mô hình hash đều và thứ tự node nhất quán). Với consistent hashing cân bằng, trong mô hình lý tưởng, thêm node thứ năm có thể chỉ làm khoảng **1/5 keyspace** đổi chủ.

**Không coi các tỷ lệ này là bảo đảm của mọi client Memcached**: hashing algorithm, node order, weights, replication tại proxy nếu có và thực tế phân bố key đều ảnh hưởng kết quả.

### Khác Redis Cluster

Redis Cluster có slot ownership và giao thức reshard/redirect ở cụm. Memcached thông thường không tự có một lớp slot/resharding tương đương; client/proxy cần chịu trách nhiệm routing, mapping agreement, rollout và cold-miss behavior.

## 12. Bảng so sánh chức năng cốt lõi

| Tiêu chí | Caffeine local | Redis standalone/HA | Redis Cluster | Memcached |
| --- | --- | --- | --- | --- |
| Nơi lưu | Heap mỗi JVM | Redis server/process riêng | Nhiều Redis primaries | Một hoặc nhiều Memcached nodes |
| Shared giữa API pods | Không | Có | Có | Có qua routing thống nhất |
| Network cho hit | Không ở L1 | Có | Có | Có |
| Memory duplication | Theo số JVM | Theo replication/topology | Theo primary + replicas | Theo số bản client/proxy chọn; mặc định chỉ item owner |
| TTL/eviction | Có | Có | Có mỗi shard | Có |
| Dữ liệu phức tạp | Java objects tùy app | Redis String/Hash/Set/... | Redis types, kèm giới hạn slot | Chủ yếu opaque item + operations đơn giản |
| Phân vùng nhiều node | Không tự có | Không | Hash slots/resharding | Client/proxy hashing |
| Replica/failover native | Không | Theo HA deployment | Theo cluster deployment | Không mặc định có replication tương tự |
| Persistence | Không như cache file bền vững | Có cơ chế tùy cấu hình | Có cơ chế theo Redis node | Cache ephemeral, không dựa vào native persistence |
| Quản lý consistency với DB | Ứng dụng | Ứng dụng | Ứng dụng | Ứng dụng |
| Thích hợp | L1 hotset, một JVM | L2 shared vừa quy mô | L2 cần horizontal sharding | Shared ephemeral key–value đơn giản |

**Lưu ý:** “Có tính năng” không có nghĩa tính năng ấy mặc nhiên bật, đủ bền vững hoặc đúng mọi phiên bản/managed provider. Hãy kiểm tra môi trường sản xuất cụ thể.

## 13. Độ trễ: RAM cùng JVM và network hop khác nhau

Một local hit của Caffeine thường tránh:

- TCP/TLS round-trip.
- Socket/connection pool wait.
- Redis/Memcached server queue.
- Network payload transfer.
- Deserialize từ wire representation nếu object đã là DTO bất biến trong JVM.

Một remote cache hit thường phải trả các chi phí trên, dù có thể rất nhanh khi server gần và payload nhỏ.

Mô hình minh họa:

\[
T_{\text{L1-hit}}\approx T_{\text{local-lookup}} + T_{\text{validation}}
\]

\[
T_{\text{L2-hit}}\approx T_{\text{pool/queue}} +
T_{\text{network RTT}}+
T_{\text{server}}+
T_{\text{transfer}}+
T_{\text{decode}}
\]

\[
T_{\text{miss}}\approx T_{\text{L1 miss}} +
T_{\text{L2 miss}}+
T_{\text{source load}}+
T_{\text{populate}}
\]

Không có một hằng số “Caffeine nhanh hơn Redis X lần” đúng cho mọi workload. Kết quả thay đổi theo key size, serialization, network zone, GC, concurrency, Redis hot key và hit rate.

### Vì sao p99 quan trọng hơn chỉ trung bình?

Một hệ thống có p50 Redis GET 1 ms nhưng p99 80 ms trong lúc reshard/failover có thể làm API mất SLO. Caffeine có thể giảm số request đến Redis, nhưng khi cache hết TTL đồng loạt, toàn bộ request miss vẫn có thể thấy p99 nguồn rất cao.

**Đo end-to-end API p95/p99, không chỉ ping Redis hoặc benchmark một GET 16-byte.**

## 14. Tỷ lệ hit theo tầng: không được cộng trực tiếp

Với Caffeine L1 và Redis L2:

- `H_1`: tỷ lệ hit tại L1 trên toàn bộ lượt đọc.
- `H_2`: tỷ lệ hit L2 **trong số lượt L1 miss**.

Khi đó:

\[
P(\text{đi tới L2})=1-H_1
\]

\[
P(\text{đi tới nguồn})=(1-H_1)(1-H_2)
\]

Ví dụ:

- 20.000 API cache lookups/s.
- L1 hit 80%.
- L2 hit 90% **trên 4.000 lượt L1 miss/s**.

\[
Q_{\text{L2}}=20.000\times0{,}2=4.000/s
\]

\[
Q_{\text{source}}=4.000\times0{,}1=400/s
\]

Hệ thống có thể giảm khoảng 98% source reads theo giả định một lookup ứng với một request và không có refresh/prefetch bổ sung. Nhưng **đừng nói hit rate tổng bằng 80% + 90% = 170%**.

### Khi chỉ có Redis L2

Nếu bỏ Caffeine, Redis nhận gần toàn bộ 20.000 lookups/s thay vì 4.000. Điều này có thể tăng chi phí CPU/network và làm Redis trở thành bottleneck. Ngược lại, nếu L1 dùng quá nhiều heap và invalidation phức tạp, bỏ L1 có thể làm kiến trúc dễ quản lý hơn. **Đo cả hai phương án.**

## 15. Capacity: RAM cục bộ nhân theo số JVM

Giả sử shared working set có:

- 300.000 key đang được truy cập lại.
- Footprint logic bình quân 2 KiB/key **theo giả định**.
- 12 API replicas.
- Tạm bỏ qua metadata, GC, allocator, compression và các entry không trùng.

Một bản:

\[
M_{\text{logical}}=300.000\times2\ \text{KiB}
\approx585{,}94\ \text{MiB}
\]

Nếu tất cả JVM cuối cùng đều nạp toàn bộ working set:

\[
M_{\text{12 JVMs}}\approx12\times585{,}94
\approx7.031{,}25\ \text{MiB}
\approx6{,}87\ \text{GiB}
\]

Trong đó 2 KiB là footprint **giả định**; nếu đây chỉ là serialized payload, heap Java có thể lớn hơn vì object headers, references, Strings, maps, indexes và metadata Caffeine.

Một shared Redis giữ dataset một lần theo logical keys, nhưng nếu có replica, số **physical copies** tăng; Redis object overhead/allocator, buffers và fragmentation cũng tốn RAM.

**Không thể khẳng định Redis rẻ hơn local về tổng RAM chỉ từ một phép nhân.** Local cache có thể chỉ giữ hot subset 5–10% ở mỗi pod, khi đó duplication thấp; shared Redis cũng cần headroom và nodes hoạt động liên tục.

## 16. Capacity: shared cache và bản sao dự phòng

Giả sử cần lưu dataset Redis có footprint resident 8 GiB trên một primary, chưa tính peak buffers và fragmentation.

- **Một primary:** một bản logic, nhưng có rủi ro availability.
- **Một primary + một replica:** có ít nhất hai bản dataset, mức RAM vật lý thường tăng mạnh.
- **Hai primaries + một replica mỗi shard:** có hai shards chia dataset và hai replicas nhân bản tương ứng, vẫn là hai bản vật lý của mỗi mảnh logic nếu cân đều.
- **Thêm replica:** tăng dự phòng và khả năng đọc nếu dùng read routing, **không** tăng logical keyspace của shard.

Cách tính sơ bộ:

\[
M_{\text{fleet}}\approx
M_{\text{logical}}\times (1+R)
+M_{\text{metadata,buffers,headroom}}
\]

trong đó `R` là số replicas trung bình cho mỗi shard. Phép tính giả định phân bố cân đối; production phải đo từng node, không dùng tổng trung bình để che một hot shard sắp đầy.

### Headroom quan trọng hơn “còn bao nhiêu RAM”

Cần dự trù:

- Eviction/noeviction policy và `maxmemory`.
- Replication buffers/backlog, client output buffers.
- Persistence/RDB/AOF overhead nếu bật.
- Copy-on-write và temporary allocations trong một số quy trình snapshot.
- Memory fragmentation/RSS.
- Slot migration, failover, resync.
- Tăng dataset trong cửa sổ tăng trưởng dự báo.

Scale-in/shard movement có thể khiến node đích vượt capacity **trước khi** trạng thái cân bằng mới hoàn tất.

## 17. Memcached memory: item size và slab allocation

Memcached tập trung vào lưu trữ key–value trong RAM. Nhưng không nên coi mọi MiB RAM cấp cho Memcached đều biến thành item payload hữu ích.

Một số điểm cần kiểm tra theo version/config:

- Item có thể bị giới hạn kích thước tối đa; cấu hình mặc định phổ biến khoảng **1 MiB/item**, có thể điều chỉnh.
- Memory được quản lý qua các **slab classes** có kích thước chunk khác nhau.
- Overhead item metadata và internal fragmentation ảnh hưởng effective capacity.
- Eviction có thể xảy ra khi slab class tương ứng đầy, dù tổng memory còn hiện tượng phân bố không lý tưởng.
- Các chính sách LRU/segmented-LRU và slab reassignment có thể khác giữa phiên bản/config.
- Khi node restart, dữ liệu ephemeral không nên được coi là bền vững như một hệ thống dữ liệu nguồn.

### Ví dụ item quá lớn

Nếu một `catalogSnapshot` dài 1,5 MiB nhưng Memcached item limit hiện tại là 1 MiB, thao tác lưu có thể thất bại. Redis String có giới hạn và overhead khác; Caffeine có thể giữ object lớn nhưng trả giá bằng heap/GC.

Không dùng **“Memcached quá nhỏ”** làm kết luận chung: phải kiểm tra item limit config, số trường truy cập và khả năng tách payload thành summary/detail. Tăng item limit có thể kéo theo overhead, risk về hot item và latency.

## 18. TTL: cùng tên, khác semantics và clock

Cả ba công nghệ hỗ trợ expiration, nhưng semantics không được mặc định giống nhau.

### Caffeine

- `expireAfterWrite`: tuổi kể từ lần ghi/update theo policy.
- `expireAfterAccess`: idle duration.
- `refreshAfterWrite` trên loading cache: đủ tuổi để refresh theo lượt truy cập/trigger, không phải cron chạy mọi key.
- Dựa trên ticker đo elapsed time trong JVM, có thể dùng fake ticker khi test.

### Redis

- TTL ở key, hỗ trợ đơn vị giây/millisecond tùy command.
- Các thao tác `EXPIRE`, `PEXPIRE`, `TTL`, `PTTL`, `SET ... EX/PX` có semantics riêng.
- Expiry và eviction không đồng nhất.
- Đọc từ replica có thể gặp lag so với primary; TTL không xác nhận source DB revision.

### Memcached

- Expiration thường biểu diễn **bằng giây**.
- Với protocol phổ biến, giá trị thời gian **tối đa 30 ngày** được hiểu là khoảng tương đối; lớn hơn 30 ngày được hiểu là **Unix timestamp tuyệt đối**.
- Giá trị `0` thường có nghĩa không có expiry theo thời gian, **không** có nghĩa item được bảo đảm tồn tại mãi: vẫn có thể bị eviction hoặc mất khi restart.
- Cần kiểm tra cách client chuyển Duration → Memcached exptime, đặc biệt khi TTL dài.

**Bẫy:** truyền số “31 ngày tính bằng giây” vào một client Memcached rồi coi đó là TTL tương đối có thể làm item hết hạn sai. Khi port từ Redis sang Memcached, test kỹ các ranh giới TTL.

## 19. Eviction và cache admission: chọn đúng working set

Ba loại cache đều có thể bỏ entry khi thiếu memory nhưng chính sách khác nhau:

- **Caffeine:** cache policy/admission của thư viện và eviction theo maximumSize/Weight; phù hợp tối ưu local hotset.
- **Redis:** các policy như noeviction, allkeys/volatile eviction variants với hành vi khác nhau theo config và phiên bản; cần chọn theo workload và correctness.
- **Memcached:** dựa trên quản lý slabs và eviction policy theo class/phiên bản; thường tập trung key–value ephemeral.

### Một lỗi thiết kế phổ biến

Cấu hình Redis `noeviction` và giả định bộ nhớ “đầy thì cache tự loại key ít dùng”. Khi vượt ngưỡng, write có thể bị từ chối thay vì tự xóa entry như kỳ vọng. Ngược lại, chọn eviction mà không đo hot-key loss có thể tạo DB miss storm.

### Cache admission và hotness

Nếu API nhận 1 triệu product IDs nhưng chỉ 30.000 IDs được đọc thường xuyên, không nhất thiết cache tất cả. Có thể:

1. Giữ hotset trong Caffeine L1.
2. Giữ working set rộng hơn trong Redis/Memcached L2.
3. Không cache transient/one-off payload quá lớn.
4. Ưu tiên versioned immutable summary có tỷ lệ tái sử dụng cao.
5. Chống stampede khi entry nóng bị eviction.

Đo eviction rate cùng miss→source rate; một cache tràn liên tục có thể tốn nhiều hơn việc không cache các key lạnh.

## 20. Tính nhất quán: chia sẻ cache không có nghĩa DB và cache nguyên tử

Các hệ thống nói trên vẫn là **cache**; database hoặc upstream là nguồn có thẩm quyền theo giả định bài học.

Một transaction DB:

```text
t0: DB COMMIT product rev11
t1: invalidation event được phát
t2: Redis/Memcached được invalidate hoặc cập nhật
t3: Caffeine ở pod A nhận event
t4: Caffeine ở pod B nhận event
```

Có nhiều cửa sổ stale:

- Event bị chậm/mất.
- Redis primary chưa được cập nhật.
- Redis replica chưa bắt kịp primary.
- Caffeine L1 chưa nhận invalidation.
- Loader cũ hoàn tất sau invalidate, vô tình put lại revision cũ.
- Một client Memcached vẫn dùng mapping cũ sau scale-out.

**Redis Cluster không xóa các cửa sổ này.** Nó giúp sharding, không đưa DB và cache vào cùng atomic commit.

### Khi cần độ mới

- Dùng source revision/generation trong cached value.
- Với read-your-writes, request mang minimumRevision.
- Invalidate sau commit qua event/outbox có kiểm soát.
- Reject stale candidates khi populate; cần fencing/marker đủ bền nếu entry đã bị invalidate hoặc evict.
- Với dữ liệu nhạy cảm, đọc nguồn có thẩm quyền hoặc fail closed.
- Định nghĩa staleness SLO từ **DB commit tới response**, không chỉ TTL của cache.

## 21. Local-only có thực sự sai consistency hơn shared cache?

Một local cache có 10 JVM và TTL 10 giây có thể tạo các phiên bản khác nhau giữa JVM. Một Redis shared cache dùng chung có thể giảm số bản logic, nhưng:

- Nếu Redis lưu bản cũ vì event invalidation bị mất, **mọi JVM** có thể cùng nhận bản cũ.
- Nếu Redis Cluster replica lag và client đọc replica, một request có thể thấy revision thấp.
- Nếu Redis value được viết bởi loader cũ sau DB commit, cluster replication có thể lan truyền **bản sai**.
- Nếu Caffeine nằm trước Redis, Redis đã fresh cũng không giúp request đang L1 hit stale.

Do đó **một shared cache giảm duplication của keyspace, không thay thế version-aware correctness**.

### Hợp đồng consistency theo loại dữ liệu

| Loại dữ liệu | Chấp nhận stale? | Lựa chọn đọc |
| --- | --- | --- |
| Catalog public ít thay đổi | Có thể trong giới hạn | Caffeine hoặc L1+shared L2 |
| Nội dung gợi ý | Thường có thể | Local/Redis/Memcached tùy scale |
| Giá hiển thị tham khảo | Có thể ngắn, cần nhãn hợp đồng | Snapshot có revision, invalidate |
| Giá khi thanh toán | Không nên lấy cache làm bằng chứng cuối | Đọc/khóa nguồn giao dịch |
| Quyền truy cập, thu hồi quyền | Hậu quả stale cao | Authoritative validation/fail closed |
| Trạng thái đặt hàng | Yêu cầu theo nghiệp vụ | Source of truth, cache chỉ hỗ trợ |
| Cấu hình bất biến theo version | Có thể dùng dài nếu version rõ | Local hoặc shared, versioned keys |

Không được biến lựa chọn sản phẩm thành lựa chọn về tính đúng đắn một cách gián tiếp.

## 22. Invalidation khi có nhiều JVM là một chi phí thực

Với Caffeine local-only, một DB UPDATE có thể yêu cầu xóa đúng key ở tất cả JVM đang giữ nó.

Có thể dùng:

- Message broker với consumer group/partitioning theo topology ứng dụng.
- Một pub/sub channel với rủi ro bỏ lỡ khi instance offline.
- Polling revision/generation định kỳ.
- Versioned key và pointer hiện hành được truy cập qua nguồn đáng tin.
- TTL ngắn như một lớp giới hạn stale mềm, không đủ nếu event phải không được mất.

Redis pub/sub thường không cung cấp lưu trữ bền vững như một outbox/queue chuyên dụng, nên **không dựa vào một notification pub/sub đơn lẻ** nếu bắt buộc mọi pod offline đều nhận được update. Memcached tự nó cũng không phải một event bus để broadcast invalidation.

**Điểm chi phí:** local-only tiết kiệm Redis infrastructure nhưng có thể tăng event transport, invalidation logic, monitoring và bug surface.

## 23. Write-through, cache-aside và bản ghi nguồn

Một câu hỏi trước khi chọn provider: **ai chịu trách nhiệm cập nhật cache khi DB thay đổi?**

### Cache-aside

```text
GET -> L1 -> L2 -> DB -> populate cache
DB UPDATE -> invalidate/update L2 và các L1 bị ảnh hưởng
```

Dễ bắt đầu nhưng phải giải quyết miss burst, loader hoàn tất muộn và event delivery.

### Write-through / update-after-commit

```text
DB transaction COMMIT revision R
-> publish/invalidate cache with R
-> request khác kiểm tra R
```

Cần xác định thứ tự commit và quyền sở hữu revision. Ghi Redis trước DB commit có thể làm người đọc thấy value chưa commit hoặc thất bại giữa các bước.

### Read-through

Một layer/provider đứng trước source thực hiện lookup/load; có thể đơn giản hóa code nhưng không làm cache+DB atomic và không tự xử lý toàn cluster.

**Không chọn Redis vì “nó transaction hơn Memcached” rồi suy ra DB+Redis nhất quán.** Atomic Redis commands/scripts chỉ trong phạm vi Redis phù hợp, không làm thành distributed ACID transaction với database.

## 24. Memcached CAS và Redis conditional update: không tự giải quyết stale DB

Memcached có cơ chế **CAS (compare-and-swap)** để update item dựa trên token được đọc trước đó theo protocol. Redis có nhiều cách thực hiện compare/update nguyên tử trong phạm vi Redis như Lua scripts hoặc transactions thích hợp.

Nhưng cả hai đều gặp bài toán:

```text
Loader A đọc DB revision 10
Writer B COMMIT revision 11
B invalidate cache
A hoàn tất chậm rồi ghi revision 10
```

Một CAS so với entry hiện có có thể tránh ghi đè khi token đã thay đổi, nhưng **khi key bị xóa/evict** hoặc khi không có marker source revision, CAS/token không nhất thiết biết revision tối thiểu nào hợp lệ.

Cần:

- Source revision monotonic.
- Generation/fencing token được lưu đủ bền hoặc versioned keys.
- Conditional publish với logic source revision.
- Read path từ chối value dưới minRevision.
- Test race với cache trống, DELETE/RECREATE và failover.

**Ứng dụng chịu trách nhiệm correctness** bất kể Caffeine, Redis hay Memcached.

## 25. High availability và failure domain: tránh điểm lỗi chung

Local-only có đặc tính failure rất khác remote cache:

| Sự cố | Caffeine local-only | Redis standalone | Redis HA/Cluster | Memcached phân tán |
| --- | --- | --- | --- | --- |
| Một API pod restart | Pod đó cold; pod khác còn L1 | Shared dataset còn nếu Redis khỏe | Shared dataset còn nếu cluster khỏe | Shared dataset còn ở nodes khỏe |
| Một cache node chết | Không áp dụng nút server chung | Có thể mất toàn L2 | Có thể failover shard/rediscovery, mất một số writes | Item thuộc node đó có thể mất/không tra được |
| Network app→cache hỏng | Local hit vẫn được | Remote reads lỗi | Có thể lỗi theo zone/node | Có thể lỗi theo node |
| DB chậm, cache còn nóng | Local hits tiếp tục | Remote hits tiếp tục | Remote hits nếu cluster khỏe | Remote hits nếu nodes khỏe |
| Tăng số API pods | Thêm nhiều L1 lạnh | Shared L2 có thể giảm cold DB miss | Shared L2 có thể giảm cold DB miss | Shared L2 có thể giảm cold DB miss |
| Global cache flush nhầm | Mỗi pod phải bị ảnh hưởng riêng | Có thể ảnh hưởng cả fleet | Có thể ảnh hưởng cả fleet | Có thể ảnh hưởng tập key theo node/pool |

**Lưu ý:** cache node outage không phải lý do để toàn bộ traffic rơi thẳng xuống DB. Cần source load budget, circuit breaker, load shedding và phân loại stale được phép.

### Replication không bảo đảm không mất cache writes

Redis replication phổ biến bất đồng bộ; khi failover, write đã được primary ACK có thể chưa tới replica được promote. Cache phải có khả năng rebuild/repair từ source. Memcached thông thường chấp nhận mất item khi node chết. Caffeine mất khi JVM kết thúc.

## 26. Redis Cluster có thể tệ hơn standalone nếu key skew

Giả sử ba primary chia đều 16.384 slots, nhưng một key `homepage:global` nhận 90.000 GET/s trong tổng 120.000 GET/s. Mọi request tới key này tập trung vào **một slot owner**. Chuyển slot sang primary mới chỉ chuyển hotspot, không phân tán key.

Các cách đánh giá:

1. Đo QPS/hot key theo cache group, shard/slot hoặc sampling an toàn.
2. Kiểm tra Caffeine L1 có thể giảm remote GET cho hot key hay không.
3. Cân nhắc CDN/HTTP cache nếu dữ liệu public và policy cho phép.
4. Cân nhắc replica reads nếu chấp nhận replication lag.
5. Thay data model hoặc tạo controlled sharding của logical key khi business cho phép.
6. Không đẩy mọi tenant lớn vào cùng hash tag rộng.

**Không suy từ “3 primary = 3× throughput”** nếu workload có một hot key, big values, cross-slot fan-out hoặc network bottleneck.

## 27. Cache stampede: cả ba lựa chọn đều có thể dồn tải nguồn

Một key vừa hết TTL:

- **Caffeine L1:** nhiều thread cùng JVM có thể coalesce load với `Cache.get(key, loader)`, nhưng nhiều JVM không chia sẻ same-flight.
- **Redis L2:** khi một key shared miss, nhiều JVM có thể cùng load DB nếu không phối hợp.
- **Memcached:** nhiều clients có thể thấy miss cùng lúc; thao tác `add`/CAS hoặc lock coalescing cần thiết kế đúng timeout/fencing.
- **Redis Cluster:** phân bố key không tự giảm stampede của **cùng một key**.

Một circuit breaker/source bulkhead và per-key single-flight là hai bảo vệ khác nhau:

| Bảo vệ | Mục tiêu |
| --- | --- |
| Per-key single-flight | Tránh nhiều source loads cùng key |
| Global source concurrency/QPS | Giới hạn tải nhiều key khác nhau |
| TTL jitter | Rải đợt expiry đồng thời |
| Refresh-ahead khi hợp lệ | Giảm cold miss trên hot key |
| Negative caching có kiểm chứng | Tránh lặp load cho entity thực sự không tồn tại |
| Load shedding | Tránh nguồn sụp khi cache unavailable |

Một distributed lock không tự làm mọi cache value đúng revision; lock lease timeout và loader cũ vẫn có thể tạo write race.

## 28. Chi phí network: cache cục bộ có lợi thế cấu trúc

Giả sử một API có:

- 25.000 requests/s.
- Mỗi request cần một payload cache 2 KiB.
- Nếu không có L1, tất cả request phải thử shared L2.
- Với L1, 85% request dừng ở Caffeine.

Không có L1:

\[
B_{\text{L2,payload}}\approx
25.000\times2\text{ KiB}
\approx48{,}83\ \text{MiB/s}
\]

Với L1 hit 85%:

\[
Q_{\text{L2}}=25.000\times0{,}15=3.750/s
\]

\[
B_{\text{L2,payload}}\approx
3.750\times2\text{ KiB}
\approx7{,}32\ \text{MiB/s}
\]

Mức chênh lệch payload downstream là khoảng **6,67 lần** theo giả định. Chưa tính protocol, Redis result headers, request bytes, TLS, retries, replication, cross-zone cost hoặc việc không phải L2 lookup nào cũng hit.

### Khi L1 không hữu ích?

Nếu pod nhận mostly unique keys, L1 hit rate chỉ 2% và heap/GC pressure lớn, nó có thể không tiết kiệm đáng kể network. Thử admission/maximumWeight nhỏ hơn hoặc bỏ L1 cho nhóm cache đó. **Không bắt buộc mọi endpoint có hai tầng cache.**

## 29. Chi phí tổng không chỉ là tiền RAM

Một mô hình đủ thực dụng:

\[
C_{\text{monthly}}\approx
C_{\text{RAM/instances}}+
C_{\text{CPU}}+
C_{\text{network}}+
C_{\text{operations}}+
C_{\text{DB misses}}+
C_{\text{engineering/oncall}}
\]

Trong đó:

- **Caffeine:** tăng heap RAM/GC của API, nhân theo replicas; có chi phí invalidation và restart coldness.
- **Redis standalone/HA:** RAM/CPU/nodes, replication, persistence nếu bật, managed pricing, network và vận hành.
- **Redis Cluster:** thêm nhiều node/replica, networking và công việc reshard/failover/monitoring; có thể giảm vertical scaling bottleneck.
- **Memcached:** cache server RAM/CPU/network, client hashing, cold miss khi node thay đổi, chi phí khi mất node; có thể đơn giản hơn cho key–value thuần túy.

**Đừng tự gán một mức tiền/GB cố định** khi chưa biết cloud provider, deployment mode, data residency và tier mạng. Hãy lấy đơn giá chính thức của hạ tầng đang dùng và đo GiB-hour, vCPU-hour, MiB transfer, DB queries và incidents thực.

### “Giảm số node” không luôn giảm chi phí tổng

Một Redis node tiết kiệm được có thể làm hit rate giảm và DB QPS tăng. Chỉ một lần database quá tải cũng có chi phí vận hành và rủi ro lớn hơn tiền RAM tiết kiệm.

## 30. Tính chi phí node khi mở rộng và co cụm

Giả sử dataset Redis logic chiếm 12 GiB resident, hai replicas theo chính sách dự phòng.

Nếu có 3 primary chia đều:

\[
M_{\text{per primary,base}}\approx12/3=4\ \text{GiB}
\]

Với mỗi primary có 1 replica, tổng bản dữ liệu cơ sở:

\[
M_{\text{fleet,base}}\approx12\times2=24\ \text{GiB}
\]

Khi thêm primary thứ tư và cân đều slots, mỗi primary giữ trung bình khoảng 3 GiB dataset; total logical data vẫn 12 GiB, số bản vật lý theo số replicas vẫn xấp xỉ 24 GiB, nhưng số node và overhead cố định tăng.

Khi rút primary mà không tính headroom, các primaries còn lại phải nhận thêm dữ liệu. Cần kiểm tra maxmemory, eviction, RSS, replication buffers và workload spike chứ không chỉ chia số GiB cho số nodes.

**Một node mới không tự cân dataset:** Redis Cluster cần reshard/migration phù hợp; Memcached cần mapping rollout/cold miss strategy; Caffeine L1 trên pod mới bắt đầu lạnh.

## 31. Tính toán sức chịu tải nguồn khi shared cache gặp lỗi

Một hệ thống có:

- 20.000 API requests/s.
- Caffeine L1 hit 75%.
- Shared L2 hit 92% trong số L1 misses.
- DB bình thường nhận cache refill theo mô hình một request = một lookup.
- Trong outage L2, mọi L1 miss có thể phải fallback nguồn.
- DB chỉ chịu thêm **800 reads/s** ngoài tải thông thường.

Bình thường:

\[
Q_{\text{L2}}=20.000\times0{,}25=5.000/s
\]

\[
Q_{\text{DB,normal}}=5.000\times0{,}08=400/s
\]

Nếu L2 outage và toàn bộ 5.000/s được chuyển DB:

\[
Q_{\text{DB,outage}} \approx5.000/s
\]

Tăng khoảng 12,5 lần so với refill bình thường và vượt **additional fallback budget** 800/s nếu hiểu đây là ngân sách tăng thêm.

**Thiết kế an toàn:**

- Dùng L1 hợp lệ tiếp tục phục vụ.
- Giới hạn DB fallback theo global/per-JVM/per-tenant budget.
- Không retry Redis vô hạn trước khi fallback.
- Trả degraded response hoặc fail fast theo dữ liệu được phép.
- Với quyền truy cập/giá quyết định, không trả stale nếu trái hợp đồng.
- Tính trường hợp L1 tiếp tục expire/evict trong outage dài: DB demand có thể còn tăng.

Đó là lý do khả năng phục hồi phải được kiểm thử cùng capacity DB, không chỉ đo Redis availability.

## 32. Bảng quyết định: lựa chọn bắt đầu theo workload

| Bối cảnh | Lựa chọn nên thử trước | Điều kiện phải chứng minh |
| --- | --- | --- |
| Một JVM, hotset nhỏ, đọc nhiều, ít update | Caffeine | Heap/GC, bounded staleness, source load |
| Nhiều JVM nhưng mỗi instance chỉ đọc hotset riêng | Caffeine local hoặc L1 chọn lọc | Duplication thấp, invalidation phù hợp |
| Nhiều pods dùng chung cùng key, dataset vừa | Redis standalone/managed HA | Một primary đủ throughput/RAM |
| Redis primary chạm capacity nhưng key phân bố đều | Redis Cluster | Shardable keys, client/topology/reshard |
| Shared cache chỉ có GET/SET, chấp nhận mất item/node | Memcached | Client hashing, cold miss budget, TTL/item limits |
| Dataset không cần bền vững, fan-out nhiều key nhỏ | Memcached hoặc Redis theo benchmark | MGET/multi-get, client API và network |
| Cần Redis hash/set/zset/scripts hoặc pub/sub | Redis phù hợp chức năng | Atomicity/same-slot, load, durability policy |
| Hot key cực lớn và p99 nhạy cảm | Caffeine L1 trước shared L2 | Revision/invalidation, capacity/GC |
| Cần HA nhưng dataset vừa một primary | Redis HA/Sentinel/managed | Failover time, async loss, endpoint discovery |
| Cần strict read-your-writes sau DB commit | Authoritative/version-aware read | Không xem cache product như bảo đảm ACID |
| Tạm thời chỉ có 2 pods, ngân sách vận hành hạn chế | Local hoặc managed shared cache đơn giản | Đủ nhu cầu thực; tránh overengineering |

Đây là **điểm bắt đầu thử nghiệm**, không phải khẳng định tuyệt đối. Với workload cụ thể, một lựa chọn “đơn giản hơn” có thể nhanh hơn/ít tiền hơn một cluster nhiều tính năng.

## 33. Chọn Redis Cluster chỉ khi vượt giới hạn thích hợp

Trước khi mở Redis Cluster, hãy kiểm tra:

1. **RAM:** dataset + overhead/headroom có thực sự vượt một primary phù hợp không?
2. **CPU/QPS:** một primary có trở thành bottleneck dưới workload đo được không?
3. **Network:** băng thông giữa API, Redis, replicas có phải nút thắt?
4. **Hotness:** key/slot phân bố đều đủ để thêm shards có ý nghĩa không?
5. **Operation semantics:** có dùng multi-key transaction/script cross-slot khó phân mảnh?
6. **Capacity growth:** dự báo dữ liệu/tải tăng có cần horizontal scaling trong thời gian đủ dài?
7. **Availability:** vấn đề chính chỉ là failover hay thực sự cần sharding?
8. **Client maturity:** Lettuce/Jedis/framework có hỗ trợ Cluster, topology refresh, MOVED/ASK không?
9. **Operations:** có runbook migration, reshard, failover, backup, metric và incident response không?
10. **Cost:** thêm nodes có rẻ hơn việc tối ưu keyspace, TTL, admission, L1 và query DB không?

**Không dùng Redis Cluster để chữa một hot key duy nhất hoặc một truy vấn DB N+1**. Phải sửa đúng bottleneck ở tầng gây ra chi phí.

## 34. Java Spring: một read coordinator rõ ràng hơn cấu hình mơ hồ

Một kiến trúc hybrid có thể giữ **Caffeine L1** và **Redis/Memcached L2** sau một interface:

```java
public interface SharedCachePort<K, V> {
    CacheLookup<V> find(K key, long minimumRevision);
    void putIfCurrent(K key, V value, long sourceRevision);
    void invalidate(K key, long generation);
}
```

Đây là **hợp đồng ứng dụng**, không phải API chuẩn của Redis hoặc Memcached. Kiểu `CacheLookup<V>` cần phân biệt ít nhất `HIT`, `MISS`, `STALE`, `NEGATIVE_HIT` và `ERROR`.

Read coordinator:

```java
public final class ProductReadCoordinator {
    private final LocalProductCache l1;
    private final SharedCachePort<ProductKey, ProductSnapshot> l2;
    private final ProductRepository source;
    private final SourceLoadBudget budget;

    public ProductSnapshot read(
            ProductKey key, long minimumRevision) {
        ProductSnapshot local = l1.find(key);
        if (acceptable(local, key, minimumRevision)) {
            return local;
        }

        CacheLookup<ProductSnapshot> shared =
            l2.find(key, minimumRevision);

        if (shared.isValidHit()) {
            ProductSnapshot value = shared.value();
            l1.putWithRemainingDeadline(key, value);
            return value;
        }

        if (shared.isInfrastructureError()) {
            // Chỉ fallback khi nguồn có capacity và policy cho phép.
            return guardedSourceFallback(key, minimumRevision);
        }

        try (SourcePermit permit = budget.acquireOrThrow()) {
            ProductSnapshot current =
                source.loadAtLeastRevision(key, minimumRevision);
            l2.putIfCurrent(key, current, current.revision());
            l1.putIfCurrent(key, current);
            return current;
        }
    }
}
```

**Pseudocode:** interfaces, error handling, authorization, deadline, negative cache, generation fencing và transactional guarantees còn phải được hiện thực cụ thể.

Điểm quan trọng: ứng dụng có thể đổi **SharedCachePort** từ Redis sang Memcached trong một số use cases mà không gộp toàn bộ business semantics vào driver. Nhưng nếu sử dụng Redis data structures/scripts, portability có giới hạn thật và phải được ghi nhận.

## 35. Spring Cache không tự thiết lập L1 → L2

Một `@Cacheable` đơn giản:

```java
@Cacheable(
    cacheNames = "product-view",
    key = "#tenantId + ':' + #productId + ':' + #locale"
)
public ProductSnapshot findProduct(
        String tenantId, String productId, String locale) {
    return repository.load(tenantId, productId, locale);
}
```

Hành vi thực phụ thuộc `CacheManager` đã cấu hình. **Không được suy rằng** ghép `CaffeineCacheManager` và `RedisCacheManager` vào `CompositeCacheManager` sẽ tự tạo đường:

```text
Caffeine miss -> Redis hit -> populate Caffeine -> return
```

`CompositeCacheManager` chủ yếu chọn/delegate provider cache theo cache name và thứ tự manager; nó **không mặc nhiên là một cascading two-level cache adapter**.

Nếu cần L1→L2:

1. Viết read coordinator/custom Cache adapter có semantics rõ.
2. Kiểm tra cache names/key serialization giữa các tầng.
3. Xác định TTL, remaining deadline, negative cache và error classification.
4. Xử lý after-commit invalidation tới cả L1/L2.
5. Dùng source revision/generation để chống stale.
6. Test các đường L1 hit, L1 miss/L2 hit, cả hai miss, Redis outage, eviction và race.

Tương tự, một cache manager của Spring không tự cấp Memcached topology/consistent hashing hoặc cache invalidation across JVM.

## 36. Ví dụ Spring Boot Redis: cấu hình theo topology

Với Spring Boot sử dụng namespace `spring.data.redis` ở những phiên bản tương ứng, một cấu hình **Redis standalone** có thể là:

```yaml
spring:
  data:
    redis:
      host: redis.example.internal
      port: 6379
      connect-timeout: 1s
      timeout: 250ms
```

Một cấu hình **Redis Cluster** thường cần seed nodes:

```yaml
spring:
  data:
    redis:
      cluster:
        nodes:
          - redis-a.example.internal:6379
          - redis-b.example.internal:6379
          - redis-c.example.internal:6379
      connect-timeout: 1s
      timeout: 250ms
```

**Không dùng cả hai block cùng lúc** nếu framework/property binding gây mâu thuẫn; đây là hai phương án ví dụ. Cần kiểm tra metadata **đúng Spring Boot/Lettuce version** vì namespace/property/options thay đổi giữa release.

Production phải bổ sung TLS, ACL/secrets, advertised node addresses phù hợp container/network, topology refresh, pool (nếu thực sự cần), retry/redirect budget và serializer.

**Thêm cluster.nodes không tự biến Redis standalone đang chạy thành một Cluster.** Server phải thực sự được cấu hình Cluster, có slot ownership và các node có thể kết nối được với nhau.

## 37. Dùng Memcached từ Java: tập trung vào hợp đồng client

Một client Memcached cần ít nhất:

- Danh sách endpoint/proxy với service discovery.
- Hashing algorithm và mapping version nhất quán giữa các API instances.
- Connect/read timeout.
- Chính sách xác thực/TLS tùy provider/client hỗ trợ.
- Serialization và item size/TTL conventions.
- `get`/`set`/`delete`/CAS, multi-get và retry semantics phù hợp.
- Logging/metrics và fallback/source load budget.

Pseudocode tránh phụ thuộc một SDK riêng:

```java
public Optional<ProductSnapshot> findFromMemcached(ProductKey key) {
    String stableKey = encodeKey(key);
    byte[] payload = memcachedClient.get(stableKey);
    if (payload == null) {
        return Optional.empty();
    }
    return Optional.of(decodeVersionedSnapshot(payload));
}
```

**Chú ý:** một production client không nên trả `null` cho cả timeout và miss mà không cho caller biết nguyên nhân. Dùng result type rõ ràng cho `MISS` vs `ERROR` và tự kiểm tra version của value.

Khi thêm Memcached node, tất cả clients cần nhìn cùng mapping và rollout có kế hoạch. Với consistent hashing, lượng key phải đổi owner có thể giảm nhưng phần key mới vẫn lạnh nếu không migrate; nguồn DB có thể bị dồn tải.

## 38. Case study A: service cấu hình tham chiếu nhỏ

Bối cảnh:

- Một service Spring Boot gồm 3 JVM.
- Bộ cấu hình 5 MiB, được đọc 50.000 lần/giây trên toàn fleet.
- Mỗi lần publish cấu hình có một `rulesVersion` bất biến.
- Config thay đổi vài lần/ngày, application đọc nguyên bộ.
- Sau publish, reader cần dùng version đã được công bố; rollback phải hỗ trợ.

Phương án đáng thử:

**Caffeine local-only với versioned immutable snapshot**, nạp mới khi generation pointer thay đổi, có cơ chế công bố version đáng tin và fallback. Tổng payload nhân ba khoảng 15 MiB chưa tính heap overhead, nhỏ hơn nhiều so với ngân sách memory của phần lớn JVM phù hợp.

Lợi ích:

- Không có network hop cho hot read.
- Không cần Redis Cluster để chia 5 MiB dataset.
- Có thể giữ nhiều version ngắn hạn phục vụ rollback.
- Invalidation chuyển sang đổi generation pointer thay vì sửa object mutable.

Rủi ro cần kiểm soát:

- Ba JVM nhận generation update không đồng thời.
- Một JVM offline có thể bỏ lỡ notification.
- Loader cũ không được ghi ngược generation mới.
- Source phải đủ khả dụng để nạp version chưa có.

**Kết luận case:** Redis Cluster sẽ khó biện minh chỉ vì có ba JVM. Có thể vẫn dùng Redis nhỏ làm nguồn phát version/cache L2 nếu phù hợp điều kiện, nhưng đó là quyết định khác với sharding.

## 39. Case study B: product catalog lớn, nhiều API replicas

Bối cảnh:

- 30 JVM, mỗi JVM chỉ có ngân sách L1 khoảng 100 MiB.
- Dataset chung 40 GiB gồm hàng triệu product summaries.
- Hotset 2–3 GiB tập trung theo tenant.
- Nhiều JVM đọc cùng các sản phẩm.
- API có DB fallback, nhưng DB không chịu được toàn bộ read traffic khi Redis miss.
- Có update vài nghìn product/s cần invalidation.

Khả năng lựa chọn:

1. **Caffeine L1 có giới hạn:** giữ hot subset mỗi JVM.
2. **Shared Redis L2:** giữ working set rộng hơn; nguồn được giảm QPS.
3. **Redis Cluster** nếu một primary không đủ RAM/throughput với headroom và key distribution phù hợp.
4. **Memcached** cũng có thể hợp lý nếu thực sự chỉ cần opaque GET/SET và chấp nhận ephemeral/cache-miss model, nhưng phải tính node remapping/failure và operational support.

Khi đánh giá Redis Cluster:

- Phân bố key theo hash slots có cân đều byte/QPS không?
- Một tenant lớn có hot slot do hash tag quá rộng không?
- Có multi-key operations cross-slot gây lỗi không?
- Cần bao nhiêu primary/replica cho memory headroom và failover?
- Resharding mất bao lâu, gây tăng p99 và network bao nhiêu?
- Có test Redis outage + source bulkhead không?

**Kết luận case:** shared distributed L2 có thể cần thiết; Redis Cluster là một khả năng sau khi sizing, không phải mặc định chỉ vì có 30 JVM.

## 40. Case study C: cache ephemeral độc lập, chấp nhận mất

Bối cảnh:

- Một hệ thống recommendation cache 10 triệu result độc lập, mỗi item nhỏ.
- Không cần sorted set, scripting, persistence hay stream.
- Source có thể rebuild từng item với giới hạn QPS.
- Mất một phần node cache chấp nhận được nếu fallback được điều tiết.
- Item TTL ngắn, workload chủ yếu GET/SET.

**Memcached** có thể là ứng viên tốt nếu client multi-get/consistent hashing và quản trị nodes hoạt động ổn định. Nó không tự giảm yêu cầu phải có:

- Source load budget khi một node mất.
- TTL/exptime đúng, không vô tình dùng mốc tuyệt đối.
- Serialization version và tenant key scope.
- Observability per-node, client mapping và item-size check.
- Kế hoạch thêm/bớt node và cold-cache recovery.

Một **Redis standalone hoặc Redis Cluster** vẫn có thể thắng nếu hệ thống có đội vận hành Redis trưởng thành hoặc cần những tính năng thực tế khác. So benchmark và tổng chi phí, không chọn theo định kiến “Memcached chỉ đơn giản nên luôn rẻ”.

## 41. Case study D: session hoặc trạng thái nhạy cảm

Một team muốn lưu session và quyền truy cập trong “cache vì nhanh”.

Cần phân biệt:

- Session token, revocation, expiry và authorization rules có thể tác động an toàn/bảo mật.
- Lưu trạng thái trong Caffeine local-only có thể gây inconsistency khi request chuyển pods.
- Memcached không có native replication/persistence mặc định; mất node có thể khiến session mất.
- Redis HA có thể phục vụ shared session-like state, nhưng async replication/failover vẫn có giới hạn mất write.
- Redis Cluster sharding chỉ cần khi capacity/throughput/thông tin session thật sự yêu cầu phân vùng và operations phù hợp.

**Không coi bất kỳ cache nào là chứng cứ duy nhất cho quyền truy cập hoặc transaction nghiệp vụ khi domain đòi hỏi bảo đảm mạnh hơn.** Có thể dùng store/session framework và cơ chế revocation/durability được thiết kế riêng; cache chỉ là thành phần hỗ trợ hiệu năng.

## 42. Benchmark: kiểm chứng trên cùng workload

Để đánh giá công bằng, xây bốn phương án:

1. Caffeine local-only.
2. Caffeine L1 + Redis standalone/managed HA L2.
3. Caffeine L1 + Redis Cluster L2.
4. Caffeine L1 + Memcached L2.

Nếu đội ngũ muốn đánh giá remote-only, thêm biến thể Redis/Memcached không có L1. **Đừng so Caffeine hit hoàn toàn local với Redis toàn miss rồi kết luận hệ thống sau ưu việt hơn.**

### Workload cần tái hiện

- Số JVM, threads và connection/network zone thực tế.
- Key cardinality, hotness distribution (Zipf-like nếu phản ánh traffic).
- Payload size p50/p95/p99 và serializer.
- Read/write ratio; update và invalidation rate.
- TTL/refresh/eviction, versioned keys và negative hits.
- L1/L2 hit rates có điều kiện.
- Cold start/rolling deploy/scale-out.
- DB fallback capacity, query time và connection pool.
- Một shard/node lỗi, network partition có kiểm soát.
- Redis resharding/replica lag hoặc Memcached node remapping nếu phương án có.

### Metrics tối thiểu

| Nhóm | Metrics |
| --- | --- |
| API | RPS, errors, p50/p95/p99, deadline exceeded |
| Caffeine | Hit/miss, load count, eviction, heap/GC, refresh |
| Shared cache | Conditional hit rate, GET/SET latency, timeout, throughput |
| Network | Bytes/s giữa app↔cache và replica replication, cross-zone |
| Capacity | Physical memory/RSS, item size, key count, eviction |
| Consistency | Revision mismatch, stale-served, invalidation delay |
| Recovery | Node failover time, reconnect, cold refill, DB load |
| Cost | GiB-hour, vCPU-hour, network transfer, engineering effort |
| Cluster | Slots/owner, MOVED/ASK, reshard progress, hot slots |
| Memcached | Item eviction, command counters, slab distribution, mapping churn |

**Công cụ đo:** Caffeine `recordStats()`, Micrometer/JFR/JVM metrics, Redis `INFO stats/memory/clients` và latency tools, Memcached stats/slabs theo client/provider, tracing và test ở API. Các tên metric cụ thể cần được đối chiếu với stack/version thực.

## 43. Fault injection: hãy làm hỏng cache trước khi chọn

Một lựa chọn chỉ tốt khi biết nó sẽ làm gì lúc cache hỏng.

| Kịch bản | Câu hỏi nghiệm thu |
| --- | --- |
| Restart một JVM | L1 cold có làm DB tăng đột biến không? |
| Scale API 10→20 pods | Cache replication/duplication và warm-up thay đổi thế nào? |
| Redis standalone down | Tất cả app có đổ vào DB cùng lúc không? |
| Redis failover | Routing refresh đúng không, có mất cache revision không? |
| Redis Cluster reshard | MOVED/ASK, p99 và multi-key path ra sao? |
| Redis replica lag | Read-your-writes có bị vi phạm không? |
| Memcached node mất | Key thuộc node đó được refill có giới hạn không? |
| Memcached thêm node | Clients có thống nhất hashing map không? |
| Bulk invalidation | Có stampede/avalanche không? |
| Key quá lớn | Có memory/GC spike hoặc item-size error không? |
| Outbox event trễ | L1/L2 có phục vụ stale trái chính sách không? |
| Loader cũ hoàn tất muộn | Version guard có chặn ghi lùi không? |
| Cache timeout | Có phân biệt error với miss và NOT_FOUND không? |
| DB chậm cùng cache lỗi | Circuit breaker/bulkhead có giữ hệ thống ổn định không? |

**Thực hiện trên staging hoặc môi trường thử có kiểm soát.** Không chủ động làm sập production để chứng minh failover.

## 44. Lộ trình chuyển đổi không gây cache avalanche

### A. Từ Caffeine local-only sang shared L2

1. Đo working set, memory và invalidation hiện tại.
2. Xác định key schema, tenant scope và serializer dùng chung.
3. Thêm shared L2 **sau L1** trong read coordinator.
4. Canary một nhóm traffic; khi L1 miss thử L2 rồi mới DB.
5. Populate L2/L1 với TTL còn lại, revision/generation rõ ràng.
6. Giới hạn refill QPS, đặc biệt lúc toàn fleet deploy.
7. Đo API p99, DB QPS và stale-served; mở rộng traffic dần.
8. Chỉ bỏ hệ thống cũ khi roll-back có thể thực hiện an toàn.

### B. Từ Redis standalone sang Redis Cluster

1. Xác nhận nút thắt là memory/QPS thật, không phải một hot key.
2. Kiểm tra mọi command/script/multi-key cần same-slot.
3. Xác định cluster-aware client, slot mapping và advertised network addresses.
4. Chuẩn bị topology, security, monitoring, failover/runbook.
5. Định nghĩa kế hoạch chuyển key/data hoặc dual-generation cutover tùy provider.
6. Không tự ghi hai owner ngoài cơ chế cluster mà không có version fencing.
7. Canary, benchmark resharding, điều tiết network/memory/DB fallback.
8. Theo dõi MOVED/ASK, hot slots, p99 và replica lag.
9. Xác minh toàn bộ slot ownership/data integrity trước khi decommission endpoint cũ.

### C. Từ Redis sang Memcached

1. Xác định các Redis features không có tương đương: hashes, scripts, sorted sets, pub/sub, persistence...
2. Thiết kế value serialization/TTL, đặc biệt exptime dài.
3. Kiểm tra item limit, key naming và client-side hashing.
4. Đo multi-get, data transfer, hotset, slab usage và eviction.
5. Kiểm soát client mapping rollout giữa pods và cache cold miss.
6. Chuyển từng nhóm key có thể rebuild, không dùng Memcached thay nguồn nghiệp vụ.
7. Test mất node, thêm node và circuit breaker/source load budget.

### D. Khi nên giảm độ phức tạp

Nếu Redis Cluster chỉ dùng 5% capacity nhưng có nhiều sự cố topology, hãy đánh giá kiến trúc nhỏ hơn bằng số liệu. **Scale-in có kế hoạch** cần kiểm tra memory headroom và di chuyển shard/slot đúng quy trình; không tắt node còn sở hữu key mà mong driver tự cứu.

## 45. Ma trận quyết định có trọng số

Đừng đưa điểm số như một kết luận khách quan nếu trọng số do người đánh giá đặt. Hãy công bố giả định:

| Tiêu chí | Ví dụ trọng số | Cách đo |
| --- | ---: | --- |
| Độ trễ API p99 | 25% | Load test end-to-end |
| Độ mới / correctness | 25% | Revision tests, stale-served SLO |
| Khả năng chịu lỗi | 15% | Outage/failover test và DB budget |
| Chi phí hạ tầng | 15% | RAM/CPU/network/month theo provider |
| Độ phức tạp vận hành | 10% | Runbooks, incidents, deploy/scale |
| Khả năng tăng trưởng | 10% | Capacity model 6–12 tháng |

Tổng trọng số bằng 100%. Chấm từng phương án 1–5 theo bằng chứng đo được, nhân trọng số và so sánh. Ví dụ có thể dùng:

\[
\mathrm{Score}(A)=\sum_i w_i \times s_i(A)
\]

**Điều kiện loại trước khi chấm:** một giải pháp vi phạm bảo mật hoặc freshness bắt buộc không được “bù điểm” bằng latency rẻ hơn.

### Quyết định có thể khác giữa hai nhóm cache

- `feature-flags:v4`: Caffeine local versioned snapshot.
- `product-summary`: Caffeine L1 + Redis L2.
- `recommendation-ephemeral`: Memcached hoặc Redis sau benchmark.
- `checkout-price`: source-authoritative read, cache chỉ hỗ trợ hiển thị.

**Không bắt buộc toàn platform dùng đúng một cache provider cho mọi loại dữ liệu.**

## 46. Bài tập tính toán: có cần Redis Cluster không?

Một hệ thống có:

- 12 Spring Boot replicas.
- 300.000 hot keys, footprint serialized giả định 2 KiB/key.
- Mỗi replica Caffeine có thể giữ tối đa 40.000 hot keys.
- 24.000 API lookups/s; Caffeine hit 75%.
- Nếu cần L2, một Redis standalone có hit rate 90% trên L1 misses.
- Một payload L2 trung bình 2 KiB.
- DB chỉ có ngân sách **1.000 additional loads/s** khi hệ thống sự cố.
- Một Redis primary đủ capacity lưu khoảng 8 GiB *dataset* có headroom theo giả định đã kiểm chứng, nhưng QPS phải benchmark.
- Nếu dùng Redis HA, có một replica cho primary.
- Nếu dùng Memcached với bốn nodes, thêm node thứ năm sẽ thay đổi mapping theo consistent hashing cân bằng.

### Câu hỏi

1. Hotset logic là bao nhiêu MiB/GiB theo giả định 2 KiB/key?
2. Nếu mỗi JVM giữ 40.000 entry × 2 KiB, có bao nhiêu MiB payload local mỗi JVM và bao nhiêu trên 12 JVM?
3. Bao nhiêu request/s tới Redis L2 khi L1 hit 75%?
4. Bao nhiêu request/s còn tới DB nếu L2 hit 90% trong L1 misses?
5. Redis L2 payload traffic GET/s theo giả định, chưa tính network overhead?
6. Dataset 300.000×2 KiB có vượt khả năng 8 GiB của một primary không? Từ dữ liệu đó có đủ lý do triển khai Redis Cluster không?
7. Nếu Redis outage, có bao nhiêu L1 misses/s có thể rơi xuống DB? Có vượt 1.000 additional loads/s không?
8. Nếu dùng Memcached bốn nodes rồi thêm node thứ năm, trong mô hình ideal consistent hashing khoảng bao nhiêu key có thể đổi owner?
9. Một primary + một replica chứa bao nhiêu **bản vật lý** của logical dataset; tại sao không cộng dồn thành dung lượng logic?
10. Nếu hệ thống có một hot key chiếm 50% Redis QPS, vì sao thêm primary hoặc Memcached node không tự chia tải key đó?
11. Với read-your-writes sau DB commit, bạn cần cơ chế gì bất kể chọn cache nào?
12. Ba fault tests quan trọng nhất trước khi chốt phương án là gì?

### Gợi ý đáp án

**1. Dataset:**

\[
M=300.000\times2\text{ KiB}
=600.000\text{ KiB}
\approx585{,}94\text{ MiB}
\approx0{,}572\text{ GiB}
\]

**2. Caffeine local copies:**

\[
40.000\times2\text{ KiB}\approx78{,}125\text{ MiB/JVM}
\]

\[
12\times78{,}125\approx937{,}5\text{ MiB}
\]

Đây chỉ là serialized-equivalent payload, không phải actual JVM heap footprint.

**3. L2 QPS:**

\[
24.000\times(1-0{,}75)=6.000/s
\]

**4. DB refill QPS:**

\[
6.000\times(1-0{,}90)=600/s
\]

**5. Payload traffic nếu 6.000 L2 lookup đều chuyển 2 KiB value:**

\[
6.000\times2\text{ KiB}\approx11{,}72\text{ MiB/s}
\]

Nhưng thực tế chỉ L2 **hits** trả full value; với hit rate 90%, payload hit khoảng `5.400×2 KiB ≈10,55 MiB/s`, cộng misses/headers/retries. Câu trả lời đúng phải phân biệt demand và value transfer.

**6. Có cần Cluster?** Dataset logic khoảng 0,572 GiB, nhỏ hơn 8 GiB theo giả định. **Chưa đủ lý do** chỉ từ RAM; cần benchmark CPU/QPS/network/HA. Redis managed standalone/HA có thể đủ.

**7. Redis outage:** khoảng 6.000 L1 misses/s, vượt additional DB budget 1.000/s. Cần L1 stale policy, source bulkhead, load shedding hoặc fallback khác.

**8. Memcached remap:** với consistent hashing cân bằng, thêm node thứ năm chuyển xấp xỉ 1/5 keyspace, tức khoảng 60.000 key trong mô hình ideal. Nếu cold, phải budget refill.

**9. HA replication:** hai bản physical, dataset logic vẫn một bản. RAM thực gấp lên cùng overhead/headroom, nhưng logical capacity không tăng.

**10. Hot key:** một key thường có một owner. Chuyển owner không chia một hot key thành nhiều owner. Dùng local L1, read replicas nếu hợp lệ, CDN hoặc redesign.

**11. Consistency:** nguồn cấp revision/generation, after-commit invalidation/outbox, minRevision trên read path hoặc source-authoritative validation. TTL và shared cache không đủ.

**12. Tests:** cache outage + bounded DB fallback; race source update/invalidation/loader; scale-out/remap/reshard cùng latency và consistency. Có thể thêm replica lag/failover, hot-key burst và warm-up.

## 47. Runbook đánh giá và chọn kiến trúc

### Preflight

1. Ghi rõ data types, access patterns, hotset và nguồn dữ liệu.
2. Xác định SLO p95/p99, freshness, availability và error policy.
3. Kiểm tra memory duplication của các JVM và khả năng shared L2.
4. Đo Redis/Memcached/Caffeine hiện tại nếu đã có, không suy từ ví dụ benchmark.
5. Liệt kê Redis-only features và constraints Memcached/item TTL.
6. Xác định cần HA hay cần sharding để scale capacity.
7. Dự toán toàn fleet RAM/CPU/network/replication và DB miss rate.

### Canary và benchmark

1. Chạy cùng key distribution, payload và concurrency.
2. So các phương án local-only, Redis standalone/HA, Redis Cluster, Memcached.
3. Đo L1/L2 conditional hits, source loads, byte transfer và p99.
4. Kiểm tra lỗi cache, reconnect, node loss, reshard/remapping.
5. Đối chiếu source revision/stale-served, không chỉ throughput.
6. Xác nhận security/tenant/key scope và cấu hình TLS/ACL.

### Go/no-go

Chỉ chấp nhận phương án nếu:

- Correctness/freshness/security đạt ràng buộc bắt buộc.
- P95/p99 đạt SLO dưới peak và failure tests.
- Source DB không vượt load budget trong cache outage.
- Memory/CPU/network/headroom đủ cho growth và failover.
- Có runbook/monitoring/ownership cho topology đang chọn.
- Tổng chi phí và migration risk được chấp nhận có căn cứ.

### Sau triển khai

Theo dõi hit rate theo từng tầng, DB QPS, stale age, memory/evictions, Redis hot slots, Memcached remapping, client retries, p99 và incidents. Xem lại lựa chọn khi workload đổi; không xem quyết định cache là bất biến.

## 48. Anti-pattern: dấu hiệu đang chọn quá nhiều hoặc quá ít hệ thống

| Anti-pattern | Vấn đề | Cách tiếp cận |
| --- | --- | --- |
| “Có 5 pods nên nhất định phải Redis Cluster” | Số pods không chứng minh cần sharding | Đo shared working set, QPS và memory |
| “Một Redis replica là thêm capacity logic” | Replica nhân bản dataset | Thêm primary/reshard khi cần |
| “Caffeine local-only luôn nhanh nhất nên không cần gì khác” | Multi-JVM duplication và invalidation | Xem shared L2/cơ chế version |
| “Memcached có cluster nên auto failover data” | Client-side routing không tự replication | Thiết kế node loss/cache refill |
| “Redis Cluster tự xử lý DB consistency” | Source update còn race, outbox lag | Revision/fencing/invalidation |
| “Memcached item TTL 31 ngày như TTL relative” | Có thể bị hiểu thành timestamp tuyệt đối | Test expiration semantics |
| “Pool nhiều connection luôn tăng throughput” | Nhiều sockets nhưng server vẫn nghẽn | Benchmark client/server và backpressure |
| “Thêm shards sẽ chia một hot key” | Một key/slot owner | L1, read replicas hợp lệ, redesign |
| “Caffeine hit 99% nghĩa là dữ liệu đúng” | Có thể stale hoặc sai tenant | Revision/stale-served metrics |
| “Chỉ đo Redis GET latency” | Bỏ qua API/DB/network/GC/failover | E2E measurement |
| “CompositeCacheManager tự cascading L1→L2” | Chỉ delegate provider theo name | Custom coordinator/adapter |
| “Redis timeout = cache miss” | Biến outage thành DB avalanche | MISS/ERROR riêng, bounded fallback |
| “Không cần runbook vì cache có thể xóa hết” | Global flush tạo stampede | Controlled invalidation/warm-up |
| “HA replica ACK đồng nghĩa commit không mất” | Redis async replication có giới hạn | Source-of-truth và repair |
| “Tăng TTL để sửa miss mà bỏ qua stale” | Vi phạm freshness contract | TTL + invalidation/version |
| “Bỏ Redis bằng Memcached không ảnh hưởng code” | Data structures, protocol, TTL và routing khác | Feature inventory + canary |

## 49. Checklist nghiệm thu cuối bài

- [ ] Phân biệt rõ cache trong JVM, shared Redis/Memcached và Redis Cluster.
- [ ] Không coi một Redis primary–replica HA là sharded Redis Cluster.
- [ ] Đã xác định source of truth và hợp đồng độ mới của từng nhóm key.
- [ ] Đã đo hotset, key size p50/p95/p99 và số bản L1 theo replicas.
- [ ] Đã tính heap/GC Caffeine và remote cache network RTT/cpu.
- [ ] Có data version/key namespace đủ tenant/locale/schema.
- [ ] Không trả mutable cached object gây race giữa requests.
- [ ] Có per-key single-flight và global source load budget.
- [ ] Có TTL/eviction/admission hợp lý theo hotness.
- [ ] Biết Redis/Memcached có thể mất cache entries khi outage/restart.
- [ ] Đã kiểm tra Memcached exptime, item size và slab memory theo config.
- [ ] Đã kiểm tra Redis data structures cần dùng thực tế.
- [ ] Redis Cluster multi-key/hash-slot/hot-key limits đã được đánh giá.
- [ ] Cluster-aware client xử lý MOVED/ASK/topology refresh nếu dùng Cluster.
- [ ] Memcached client hashing mapping thống nhất nếu dùng nhiều nodes.
- [ ] Có kế hoạch thêm/bớt node, reshard/remap và cold-cache warm-up.
- [ ] Có after-commit invalidation hoặc versioned generation cho dữ liệu thay đổi.
- [ ] Có minRevision/read-your-writes nếu nghiệp vụ yêu cầu.
- [ ] L1 và L2 không reset TTL của bản cũ trái hợp đồng.
- [ ] Có fallback policy khi Redis/Memcached timeout, không biến lỗi thành MISS.
- [ ] Đã test Redis failover, replica lag và Memcached node loss theo phương án.
- [ ] Đã test bulk invalidation và loader ghi lùi sau DB commit.
- [ ] Có conditional L1/L2 hit metrics và source DB QPS.
- [ ] Có p95/p99 end-to-end, stale-served và cost metrics.
- [ ] Đã tính replication physical RAM, buffers, headroom và network transfer.
- [ ] Không chọn Cluster chỉ vì nhãn “distributed”; có bottleneck cần sharding thật.
- [ ] Có quyết định được ghi bằng số liệu, assumptions và rollback/runbook.

## Kết luận

**Caffeine cục bộ, Redis và Memcached giải quyết các bài toán cache khác nhau, không có một lựa chọn tốt nhất cho mọi hệ thống.** Caffeine đặc biệt hữu ích để giữ hotset và giảm network trong từng JVM; Redis standalone/HA phù hợp khi cần shared cache với khả năng quản lý keyspace phong phú; Redis Cluster đáng cân nhắc khi cần phân bố dataset/tải vượt giới hạn một primary; Memcached có thể phù hợp với shared key–value cache đơn giản, ephemeral và chấp nhận key loss khi node thay đổi.

Quyết định trong DATA_CACHING nên được đưa ra từ **workload thực, source-freshness contract, memory/network/CPU budgets, failure behavior, operational cost và benchmark end-to-end**. Nhiều khi phương án hiệu quả nhất là **Caffeine L1 nhỏ + shared L2 vừa đủ**, với key/revision rõ ràng, invalidation sau DB commit và source load budget. Chỉ thêm Redis Cluster khi lợi ích sharding đo được lớn hơn chi phí topology, multi-key constraints, resharding và vận hành — và chỉ chọn Memcached khi những giới hạn ephemeral, TTL, item size và client-side routing phù hợp nghiệp vụ.
