# Redis cluster, hot key và thiết kế phân bố key trên Alibaba Cloud

## 1. Bối cảnh: cluster nhiều shard nhưng ứng dụng vẫn chậm

Nền tảng Orders chạy nhiều microservice trên ECS/ACK và dùng cache Redis-compatible để lưu product detail, cart, session, rate-limit counters và kết quả tra cứu thường xuyên. Một chiến dịch flash sale thu hút hàng trăm nghìn lượt truy cập vào cùng sản phẩm. Giám sát cho thấy một data shard đạt gần giới hạn CPU/network, trong khi ba shard còn lại vẫn rảnh. Đội vận hành tăng số shards nhưng độ trễ không giảm như dự kiến.

Nguyên nhân không nhất thiết là thiếu tổng dung lượng: **một Redis key cụ thể thuộc đúng một hash slot và được phục vụ bởi một shard ở một thời điểm**. Nếu hầu hết request đánh vào `product:42`, tăng shard count không tự chia một key thành nhiều phần. Ngược lại, một key Hash chứa hàng triệu fields có thể quá lớn và làm lệch memory dù lưu lượng truy cập chưa cao.

Trong chương **Cache và cơ sở dữ liệu NoSQL** của module **CLOUD_PROVIDERS_ALIBABA**, bài này sử dụng **Tair (Redis OSS-compatible)** của Alibaba Cloud (gồm Redis Open-Source Edition tương thích và các khả năng Tair Enterprise phù hợp) để học cơ chế Redis Cluster, nhận diện hot/big keys, đặt tên key, chọn hash tag, thiết kế read/write distribution, bảo vệ hệ nguồn RDS/PolarDB và kiểm soát hiệu năng–chi phí.

Sau khi học, người học có thể:

1. Phân biệt **standard**, **cluster**, **proxy mode**, **direct connection mode**, master/replica và read/write splitting.
2. Giải thích **16.384 hash slots**, `CRC16`, quy tắc hash tag `{...}`, `MOVED`/`ASK` và `CROSSSLOT`.
3. Thiết kế key namespace có version, tenant, entity ID và TTL hợp lý để phân tán lưu lượng.
4. Phân biệt **hot key**, **big key**, **data skew** và cache stampede/penetration/avalanche.
5. Dùng metrics, **Top Key Statistics**, `CLUSTER KEYSLOT`, `INFO KEY` và những lệnh đọc ít rủi ro để khoanh vùng sự cố.
6. Chọn biện pháp read-hot như local L1, proxy query cache, read replicas hoặc controlled key replicas; biết trade-off stale data.
7. Xử lý write-hot counters/inventory bằng atomicity, serialization, batching hoặc bucketization có kiểm soát, không đánh đổi tính đúng đắn.
8. Thiết lập VPC, authentication/TLS, client pooling, fallback, failure recovery, alert và dự toán cluster.
9. Chạy một bài lab có phân bố slot, tạo hot/big keys giả lập, chẩn đoán và đo hiệu quả giảm tải.

**Tư duy nền tảng:** Redis là cache/dữ liệu tốc độ cao, không tự thay thế authoritative transaction của RDS/PolarDB, backup hoặc kiểm soát business invariants. “Tăng số shard” chỉ giải quyết một lớp giới hạn.

## 2. Kiến trúc Redis-compatible trên Alibaba Cloud: standard, cluster và proxy

Theo tài liệu **Tair (Redis OSS-compatible)** cập nhật tháng 08/2026, dịch vụ có hai kiểu kiến trúc chính: **Standard** (không chia data thành shards) và **Cluster** (nhiều shards). Mỗi shard thường gồm master node và một hay nhiều replica nodes tùy cấu hình, edition và HA mode.

```mermaid
flowchart TD
    API["Orders API / ACK Pods"] --> MODE{"Connection mode"}
    MODE --> PROXY["Tair Proxy endpoint"]
    MODE --> DIRECT["Redis Cluster-aware client"]
    PROXY --> S1["Shard 1 — Master + replica"]
    PROXY --> S2["Shard 2 — Master + replica"]
    PROXY --> S3["Shard 3 — Master + replica"]
    DIRECT --> S1
    DIRECT --> S2
    DIRECT --> S3
    S1 --> K1["Subset of 16,384 slots"]
    S2 --> K2["Subset of 16,384 slots"]
    S3 --> K3["Subset of 16,384 slots"]
```

**Sơ đồ là mô hình logic**: mode kết nối phụ thuộc instance, không nhất thiết được bật đồng thời. Một số cloud-native cluster chỉ chọn **một** mode khi tạo và không đổi trực tiếp trên instance đang chạy.

| Lựa chọn | Cách hoạt động | Phù hợp | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| **Standard instance** | Một data shard; master + replica khi có HA | Data nhỏ, traffic ổn định, chi phí/vận hành đơn giản | Cả keyspace ở một shard; không scale-out qua slot |
| **Cluster – proxy mode** | Tair Proxy định tuyến key tới shard, client có thể giống Redis single endpoint | Ứng dụng cũ, muốn đơn giản topology và failover | Proxy capabilities khác native Redis; extra hop/limit |
| **Cluster – direct mode** | Client dùng Redis Cluster protocol, route slot trực tiếp tới data shards | Cần giảm proxy hop, dùng cluster-aware client | `MOVED`/`ASK`, nhiều node connections, routing và network |
| **Read/write splitting** | Cho phép read-only nodes phục vụ phần đọc theo chính sách | Read-heavy, chấp nhận replication lag | Read-after-write có thể stale, không giải quyết write-hot |
| **Tair Enterprise** | Edition có thêm khả năng proxy cache, specialized structures theo loại instance | Hot read, cấu trúc dữ liệu đặc thù | Feature và tham số chỉ có ở đúng edition/series/minor version |

### 2.1. Shard, master và replica

**Shard** là tập dữ liệu phục vụ một nhóm hash slots. **Master** xử lý ghi và những read cần nhất quán theo routing, còn **replica** dùng để HA và có thể nhận đọc nếu bật read/write splitting đúng cấu hình. Một số replica chỉ làm dự phòng, **không tự động phục vụ read traffic**; đừng tính mọi replica như read capacity của ứng dụng.

HA failover có thể promote replica thành master. Dù endpoint logic ổn định, client connections đang mở có thể reset; các lệnh đang thực thi có trạng thái không chắc chắn khi connection mất. Với counter/inventory, phải dùng operation idempotency hoặc đối chiếu transaction nguồn trước khi retry.

### 2.2. Proxy mode khác native Redis Cluster

Trong **proxy mode**, client thường chỉ biết một endpoint và proxy định tuyến commands. Tài liệu Tair 2026 cho biết proxy hỗ trợ **một số lệnh đa key xuyên slot** như `MGET`, `MSET`, `DEL`, `EXISTS`, `UNLINK`; phạm vi và atomicity phải kiểm tra theo command. **Không suy ra multi-key transaction/Lua xuyên slots trở nên atomic** nhờ proxy.

Trong **direct mode**, client cần Redis Cluster-aware, nhận `MOVED` hoặc `ASK` khi slot owner thay đổi. `SELECT db1` không được native Redis Cluster hỗ trợ: mặc định dùng database `0`. Proxy mode của Tair có thể hỗ trợ nhiều logical DB theo phiên bản, nhưng **không nên dựa vào logical DB để cô lập tenant hoặc dữ liệu nhạy cảm**.

Với **cloud-native cluster instance**, tài liệu Alibaba Cloud tháng 03/2026 lưu ý proxy/direct mode chỉ có **một mode hoạt động** và không chuyển ngay trên instance đang chạy: cần restore backup sang instance mới chọn mode, rồi đổi cách kết nối ứng dụng. **Classic cluster** có quy trình direct endpoint và giới hạn riêng; đọc đúng loại instance trước khi thay.

### 2.3. Phân biệt scaling tổng thể với giới hạn một shard

```text
Tổng QPS của N shards ≠ bất kỳ một key nào cũng chịu được N × QPS của 1 shard.

Case A: 100.000 keys phân bố đều -> nhiều shards xử lý song song.
Case B: 1 key có 30.000 GET/s -> request tập trung vào 1 shard.
Case C: 1 key chứa 1.000.000 members -> RAM/network/command latency lệch.
```

Số liệu chỉ minh họa. Hiệu năng còn phụ thuộc command complexity, payload, bandwidth, client network và edition/quota.

## 3. Hash slots: từ tên key đến shard

Redis Cluster chia không gian khóa thành **16.384 slots**, đánh số từ `0` đến `16383`. Với key không có hash tag, slot được tính:

```text
slot = CRC16(key_bytes) mod 16384

Key -> hash slot -> node owner của slot -> master/replica theo routing
```

Ví dụ **ba shards phân bổ đều theo slot count**:

| Shard giả định | Slot range | Số slot |
| --- | --- | --- |
| A | 0–5460 | 5.461 |
| B | 5461–10922 | 5.462 |
| C | 10923–16383 | 5.461 |

Đây là **minh họa mapping**, không phải slot assignment cố định của mọi Alibaba Cloud cluster. Khi scale-in/scale-out hoặc reshard, slot ownership thay đổi nhưng **slot ID của một key không đổi** nếu key bytes/hashtag không đổi.

### 3.1. Hash tag `{...}`: chỉ hash một phần của key

Redis Cluster nhận dạng cặp dấu ngoặc nhọn hợp lệ đầu tiên có nội dung **không rỗng** làm **hash tag**. Khi có tag hợp lệ, chỉ chuỗi nằm trong `{...}` được dùng tính hash:

```text
cart:{tenant42:cart567}:items    -> hash "tenant42:cart567"
cart:{tenant42:cart567}:total    -> hash "tenant42:cart567"
cart:{tenant42:cart568}:items    -> hash "tenant42:cart568"

orders:tenant42:order1001       -> hash toàn bộ key
orders:tenant42:order1002       -> hash toàn bộ key
```

Cặp `cart:{tenant42:cart567}:items` và `cart:{tenant42:cart567}:total` có **cùng slot** nên dùng được thao tác đa key yêu cầu same slot khi driver/command hỗ trợ. Nhưng nếu dùng tag `{tenant42}` cho **mọi key của tenant 42**, tất cả key của tenant đó sẽ dồn một slot: traffic của tenant lớn gây hotspot.

### 3.2. Khi nào cần cố ý cùng slot?

- Một Lua script/transaction chỉ được phép chạm keys trong cùng slot.
- Cần `MSET`/`MGET` atomic hoặc multi-key operation theo semantics native Redis Cluster.
- Một nhóm nhỏ keys thuộc **cùng một aggregate**, ví dụ một cart có items + totals, có ranh giới business rõ.

**Không nên** hash tag theo toàn hệ thống `{orders}`, toàn tenant `{tenant42}` hay ngày `{2026-11-29}` nếu có lưu lượng lớn; đây chính là cách phá phân phối slot đồng đều.

### 3.3. Kiểm tra slot và node đích

```bash
# Chỉ dùng với endpoint/credential lab được phép.
# Với direct connection dùng redis-cli -c để xử lý redirect.
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  CLUSTER KEYSLOT 'cart:{tenant42:cart567}:items'
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  CLUSTER KEYSLOT 'cart:{tenant42:cart567}:total'

# Với Tair proxy mode (chỉ khi instance hỗ trợ):
redis-cli -h REDIS_PROXY_HOST -p 6379 \
  INFO KEY 'cart:{tenant42:cart567}:items'
```

Hai lệnh `CLUSTER KEYSLOT` đầu phải trả **cùng một số slot**. `INFO KEY` là lệnh mở rộng của Tair Proxy, có thể trả `slot` và `node_index`. Dùng credential từ secret store hoặc biến môi trường được bảo vệ; **không đưa mật khẩu vào command line, log hay bài nộp**. Nếu dùng TLS, áp dụng flags/certificate phù hợp với endpoint và client.

## 4. Thiết kế tên key: namespace, cardinality và vòng đời

Một key schema hữu ích phải phục vụ cả **truy vấn nghiệp vụ**, **phân bố tải**, **chi phí memory**, **quản lý TTL** và **migration**. Gợi ý:

```text
<service>:<env>:<tenant>:<entity-type>:<entity-id>:<schema-version>
```

Ví dụ:

| Key | Value | TTL | Dùng để làm gì? |
| --- | --- | --- | --- |
| `catalog:prod:t42:product:1001:v3` | JSON nhỏ hoặc MessagePack | 10 phút ± jitter | Cache product detail |
| `orders:prod:t42:order:5001:v1` | Summary DTO | 30 giây | Cache đọc order (nguồn đúng là RDS) |
| `cart:prod:{t42:cart321}:items` | Hash của cart321 | 2 giờ theo hoạt động | Atomic update cùng aggregate |
| `cart:prod:{t42:cart321}:total` | Amount summary | 2 giờ | Same slot với items |
| `session:prod:t42:user:901` | Session token hash/opaque data | Theo session policy | Session lookup |
| `ratelimit:prod:t42:user901:window202611290930` | Counter nhỏ | Kết thúc window | Phân bố theo user/time |
| `stats:prod:sku1001:stripe:05` | Counter shard 05 | Theo retention | Ghi phân tán nếu cho phép eventual aggregate |

**Sử dụng `{...}` có chủ ý.** Hệ thống lưu toàn bộ cart ở một key lớn có thể tăng big-key risk; chia từng cart theo ID thường tốt, nhưng một cart bất thường vẫn phải có limit số dòng.

### 4.1. Key names mang tính hợp đồng

Trước khi phát hành một thay đổi key schema từ v1 sang v2:

1. Ghi rõ component tạo key, consumer đọc key, TTL, owner và mức nhạy cảm.
2. Dùng **namespace/version** để tránh hai ứng dụng ghi vào cùng key nhưng schema khác.
3. Chọn migration: dual-read có fallback, dual-write có kiểm soát hoặc warm-up v2.
4. Đánh giá tỷ lệ cache misses khi rollout gây thêm tải DB nguồn.
5. Không xóa v1 sớm khi còn Pod cũ; chỉ cleanup theo plan/quota.

**Tránh PII trong key** (email, số điện thoại, token raw) vì key có thể nằm trong logs, metrics và diagnostic Top Key; dùng surrogate ID/HMAC khi cần.

### 4.2. Cardinality và data skew

Một field `tenantId` có 10 tenant, trong đó tenant lớn nhất chiếm 90% traffic. Nếu hash theo tenant, 90% tải sẽ vào một slot/shard. Nếu hash theo **entity ID có đủ cardinality** (hàng triệu product/order/user IDs), traffic có cơ hội phân bố tốt hơn. Tuy nhiên sản phẩm trending `product:1001` vẫn có thể hot dù các product IDs khác phân bố đồng đều.

| Cách đặt key | Cơ hội phân bố | Nguy cơ |
| --- | --- | --- |
| `order:<unique-order-id>` | Tốt nếu order IDs đa dạng | Một order cực hot vẫn tập trung |
| `product:<product-id>` | Tốt ở tổng thể; hot SKU vẫn single shard | Hot key read QPS |
| `{tenant42}:order:<id>` | **Kém**: toàn tenant cùng slot | Tenant lớn gây nóng một shard |
| `cart:{tenant42:cart321}:items` | Theo từng cart, keys liên quan cùng slot | Cart khổng lồ vẫn big key |
| `rate:<tenant>:<user>:<window>` | Theo user/window | Nếu một user quá hot, counter vẫn nóng |
| `rate:<tenant>:<global-window>` | Một key mỗi window | Toàn traffic cùng counter và slot |

## 5. Hot key, big key, data skew và cache stampede khác nhau thế nào?

| Vấn đề | Định nghĩa | Dấu hiệu | Ví dụ |
| --- | --- | --- | --- |
| **Hot key** | Một key nhận request read/write quá cao hoặc có traffic bytes lớn | QPS/CPU/bandwidth lệch shard | `product:1001` được đọc 20.000 lần/s |
| **Big key** | Value hoặc collection của một key chiếm nhiều RAM/bytes/members | Memory skew, slow `HGETALL`, network spikes | Hash một user chứa hàng triệu order IDs |
| **Data skew** | Lượng key/memory/traffic phân bố không đều giữa shards | Shard A 90% RAM, B/C 30% | Hash tag quá rộng hoặc vài big keys |
| **Cache penetration** | Query key không tồn tại liên tục đi xuyên cache xuống DB | Miss rate cao cho unknown IDs | Bot hỏi `product:-999` |
| **Cache breakdown/stampede** | Key phổ biến hết TTL cùng lúc, nhiều callers rebuild | DB QPS đột ngột tăng sau expiry | Hot product cache expired |
| **Cache avalanche** | Rất nhiều keys hết TTL hoặc cache service mất hàng loạt | DB miss burst trên nhiều keys | Warmed keys cùng TTL 10 phút |

Không có một ngưỡng kích thước “big key” tuyệt đối cho mọi kiểu dữ liệu và instance. Tài liệu Top Key Statistics năm 2026 cho một số Tair memory-optimized minor versions định nghĩa threshold mặc định như **500 MB tổng memory** hoặc **1 MB trung bình mỗi field**, trong khi hot-key QPS mặc định là **5.000 QPS** khi tính năng hỗ trợ. Đây là **ngưỡng của công cụ**, không phải ngưỡng an toàn phổ quát; một key nhỏ 3.000 QPS vẫn có thể làm instance nhỏ nghẽn.

### 5.1. Vì sao big key nguy hiểm ngay cả khi ít truy cập?

- `HGETALL`, `SMEMBERS`, `LRANGE 0 -1` trên collection khổng lồ có thể tạo payload lớn và block shard.
- Key lớn làm shard memory vượt xa shards khác; eviction hoặc OOM xảy ra dù tổng cluster còn RAM.
- Migration/reshard và serialization/deserialization tốn CPU/bandwidth; một key là đơn vị di chuyển nhỏ nhất.
- `DEL` key lớn có thể tạo spike; dùng `UNLINK` khi driver/engine hỗ trợ để giải phóng bộ nhớ không đồng bộ.
- Log/tracing ghi raw value lớn làm tăng chi phí và rò rỉ dữ liệu.

### 5.2. Vì sao một hot key không được tự phân tán khi thêm shard?

Trong Redis Cluster, một key chỉ thuộc **một hash slot**, và một slot chỉ có **một owner master tại một thời điểm**. Reshard có thể **chuyển** slot chứa hot key sang shard mới, nhưng không **nhân bản chính key** để chia read requests. Tăng node count tốt cho keyspace lớn đa dạng, không giải quyết tận gốc một key có lượng truy cập đơn lẻ vượt giới hạn shard.

## 6. Chẩn đoán hot/big keys trong Alibaba Cloud Console

Theo tài liệu Tair tháng 08/2026, ưu tiên chức năng **Top Key Statistics** thay vì chạy toàn bộ lệnh scan trong Production. Quy trình:

1. Mở **Tair (Redis OSS-compatible) Console → Instances**, chọn đúng Region/instance ID.
2. Chọn **CloudDBA → Top Key Statistics** (giao diện mới có thể ghi Real-time Key Analysis); xem hot keys theo **QPS**, **traffic**, big keys theo **memory** hoặc **member count**.
3. Xem lịch sử quanh thời điểm lỗi, chọn đúng data node/shard, ghi timestamp, top key hashes, CPU, network, connections và latency.
4. Dùng **Performance Monitoring** so CPU/memory/read QPS/write QPS/bandwidth **giữa shards**. Kiểm tra có một shard vượt 90% trong khi shards khác còn thấp không.
5. Nếu memory lệch nhưng key count tương đối đều, nghi **big keys**; nếu key count cũng lệch, nghi **key naming/hash tags hoặc partitioning**.
6. Xem **Slow Logs**, commands statistics và application traces để xác định `HGETALL`, `KEYS`, script nặng hay `GET` nhỏ nhưng lặp nhiều lần.
7. Thử mitigation trên lab/canary; đo lại tại cùng workload trước khi nâng sản phẩm/instance.

### 6.1. Giới hạn của công cụ Top Key

- Chỉ thống kê các keys được **client truy cập gần đây**; không phải danh sách mọi key trong database.
- Với một số editions, hiển thị top **50 hot keys** theo QPS và nhiều top big keys theo cấu trúc/threshold; phiên bản cũ có giới hạn nhỏ hơn.
- Dữ liệu lịch sử trong tài liệu có thể giữ **4 ngày**; sau restart/failover thống kê có thể bị reset.
- Tính năng **Offline Full Key Analysis** dùng RDB backup, không real-time, có độ trễ và không được hỗ trợ trên mọi disk-based instance.
- Các tính năng high-traffic detection, Hot Key cache hoặc hotkey threshold phụ thuộc Redis OSS edition/Tair Enterprise, series và engine minor version.

Không tuyên bố “không có hot key” chỉ vì bảng Top Key rỗng: có thể chưa được truy cập, chưa đủ ngưỡng hoặc tính năng chưa hỗ trợ.

### 6.2. Lệnh chỉ đọc và rủi ro khi chạy

```bash
# Với credential qua REDISCLI_AUTH được cấp từ secret manager; không lộ trong log.
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 INFO
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 CLUSTER INFO
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 CLUSTER SLOTS
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 CLUSTER KEYSLOT 'product:1001'

# Trên đúng key lab đã xác minh:
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 TYPE 'catalog:lab:product:1001'
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 TTL 'catalog:lab:product:1001'
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 STRLEN 'catalog:lab:product:1001'
```

Các lệnh `CLUSTER *`, `INFO KEY` có thể bị hạn chế theo proxy/engine/version và ACL. `STRLEN` chỉ dành cho `string`; với `hash/list/set/zset/stream` dùng `HLEN/LLEN/SCARD/ZCARD/XLEN` để đếm phần tử.

```bash
# Chỉ chạy lab hoặc cửa sổ giám sát có phê duyệt:
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 --bigkeys
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 --memkeys
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 --hotkeys
```

Các chế độ `--bigkeys/--memkeys/--hotkeys` quét keyspace và có thể tốn tài nguyên/không chính xác, tùy Redis version và thiết lập tracking. Tránh `KEYS *`, `MONITOR` kéo dài, `DEBUG OBJECT` hoặc `MEMORY USAGE` trên collection khổng lồ ở Production. Nếu cần scan, dùng `SCAN` incremental với rate limit và xem mỗi shard trong direct cluster.

## 7. Giảm read-hot: cache gần ứng dụng, phân bản và proxy query cache

Một sản phẩm hot có 20.000 `GET product:1001` mỗi giây, mỗi response 4 KiB. Chỉ riêng payload có thể tương đương khoảng **78 MiB/s** từ shard (20.000 × 4 KiB), trước overhead/protocol. Phần lớn kết quả không thay đổi giữa các requests, vì vậy **giảm số lần gọi vào shard** có thể hiệu quả hơn tăng tổng số shards.

### 7.1. Lựa chọn theo yêu cầu fresh data

| Biện pháp | Tác động | Độ mới dữ liệu | Mức phức tạp |
| --- | --- | --- | --- |
| **Local L1 cache** trong từng API Pod | Nhiều GET dừng ngay ở process, giảm Redis QPS | Có cửa sổ stale theo TTL/invalidation | Trung bình, phải xử lý đa Pods |
| **Tair Proxy Query Cache** | Proxy cache result của hot requests, giảm tải data shard | Có thể stale trong thời gian cache | Thấp–trung bình nếu edition hỗ trợ |
| **Read/write splitting** | Đẩy một phần read tới read-only nodes của shard | Phụ thuộc replica lag và routing | Trung bình, cần kiểm chứng consistency |
| **Controlled replica keys** | Tạo nhiều bản copy cùng content ở keys thuộc slots khác nhau | Stale nếu đồng bộ copies chậm | Cao, cần app code/version |
| **CDN/HTTP cache** | Đẩy read gần client hơn nếu data public/cacheable | Cache headers/TTL | Phù hợp catalog public, không dùng cho dữ liệu riêng |
| **Rate limiting/queue** | Hạn chế traffic quá mức, bảo vệ DB/cache | Có thể trả 429/degrade | Phải công bố giới hạn và UX |

### 7.2. L1 cache trong ACK Pods

```text
API request -> Caffeine/L1 cache (TTL 200–500 ms ví dụ)
                  |
                  +-- hit -> trả kết quả tại Pod
                  |
                  +-- miss -> Redis/Tair Cluster
                                   |
                                   +-- hit -> trả và warm L1
                                   +-- miss -> RDS/PolarDB source -> fill cache
```

**Ưu điểm:** mỗi Pod có thể hấp thụ nhiều lượt đọc cùng sản phẩm trong một khoảng ngắn. **Nhược điểm:** nhiều Pods có bản sao khác nhau, invalidate theo event có độ trễ, memory process tăng và khi HPA scale-out sẽ có đợt cold cache.

Với product detail ít thay đổi, TTL 300 ms–vài giây có thể là trade-off hợp lý. Với inventory/payment balance, không dùng L1 eventual cache để quyết định **có còn hàng, có đủ tiền hoặc có được thu phí**.

Để giảm rebuild đồng thời: dùng singleflight ở **mỗi Pod** cho cùng key (một request load, các request khác chờ kết quả) và đặt TTL ngẫu nhiên/jitter cho L1. Giới hạn kích thước L1 và cảnh báo heap usage khi có hàng triệu keys.

### 7.3. Tair Proxy Query Cache

Theo tài liệu **Tair Proxy features** tháng 04/2026, Tair Enterprise memory-optimized/persistent memory-optimized trong những mode hỗ trợ có thể bật tham số **`query_cache_enabled`**. Proxy cache **request và kết quả**, không sao chép nguyên toàn bộ key vào proxy. Theo cấu hình được hỗ trợ, `query_cache_expire` có khoảng **100–60.000 ms**, mặc định 1.000 ms; cache bị disabled theo mặc định.

**Cảnh báo nhất quán:** khi backend value thay đổi, proxy cached response **không được cập nhật ngay**; các request trong TTL có thể đọc stale. Không bật cho stock, limit, payment hoặc user privileges nếu yêu cầu strong read consistency. Kiểm tra edition/engine version và giới hạn per-thread memory trước khi dùng:

```text
query_cache_enabled: 1          # tham số Tair Proxy, CHỈ minh họa
query_cache_expire: 300         # 300 ms (không phải mọi instance hỗ trợ)
query_cache_mode: 0            # chỉ cache hotkey do shard phát hiện
```

Đây **không phải YAML apply trực tiếp**. Thay đổi thông qua parameter configuration của đúng instance theo change management. Có thể dùng lệnh Tair-specific `QUERYCACHE INFO`/`QUERYCACHE KEYS` khi instance hỗ trợ để xem hoạt động; không áp dụng trên Redis OSS/direct mode.

### 7.4. Copy hot key sang nhiều slots (chỉ khi chấp nhận stale)

Thay vì một `catalog:product:1001`, thử nhiều bản:

```text
catalog:product:1001:replica:0
catalog:product:1001:replica:1
catalog:product:1001:replica:2
catalog:product:1001:replica:3
```

Các key này không dùng cùng hash tag nên có **khả năng** rơi ở nhiều slots/shards; phải dùng `CLUSTER KEYSLOT` xác minh, vì khác tên không bảo đảm khác shard. Client chọn replica dựa trên `hash(userId) % 4` hoặc chọn được điều phối; không để mọi client chọn `replica:0`.

**Khó nhất là nhất quán:** khi product đổi giá, phải update/invalidate cả 4 bản. Giải pháp tốt hơn trong một số hệ thống là lưu dữ liệu theo **immutable versioned keys** và dùng một pointer/currentVersion có TTL ngắn; nhưng pointer bản thân cũng có thể hot. Nếu business không chịu stale, tránh replica keys cho giá cuối/stock và đọc nguồn có transaction.

### 7.5. Chọn hành động theo loại read-hot

| Workload | Ưu tiên | Tránh |
| --- | --- | --- |
| Trending product/catalog public | CDN/HTTP, L1 TTL ngắn, Tair query cache có điều kiện | Ép mọi request xuống một shard |
| Session lookup | Key theo session ID, L1 rất ngắn nếu policy cho phép | L1 lâu khiến logout/revoke không hiệu lực |
| Stock quantity | Đọc cached hints, xác nhận bằng transaction nguồn khi checkout | Quyết định oversell từ stale cache |
| Config flags | Versioned L1 + invalidation | Dùng cache cũ cho quyền truy cập nghiêm ngặt |
| Global leaderboard | Paginate/top-N và precompute | `ZRANGE 0 -1` liên tục trên sorted set khổng lồ |

## 8. Write-hot: counter, inventory và yêu cầu nguyên tử

**Write-hot khác read-hot.** Thêm L1 cache không giảm `INCR` thật. Nếu mọi request mua sản phẩm 1001 đều thao tác `DECR stock:1001`, cùng một key và một shard sẽ tiếp nhận toàn bộ write traffic.

### 8.1. Rate-limit counter có thể phân tán theo user/window

Thay `rate:global:202611290930` bằng:

```text
rate:api:prod:t42:user901:202611290930
rate:api:prod:t42:user902:202611290930
rate:api:prod:t42:user903:202611290930
```

Mỗi user/window là một key nên tải tự nhiên phân bố. Tuy nhiên **global rate limit cho cả tenant** không thể được đảm bảo chỉ bằng việc đếm rời rạc rồi cộng bất đồng bộ nếu yêu cầu giới hạn cứng. Có thể dùng token bucket ở edge/gateway, phân tầng quotas hoặc rate limiting service có consistency đã định nghĩa.

### 8.2. Stripe counters cho thống kê không cần tức thời

Một `views:sku1001` tăng 50.000 lần/s có thể chia thành `views:sku1001:stripe:0..15` và cộng dồn khi báo cáo:

```text
write event -> stripeIndex = stableHash(eventId) % 16
           -> INCR views:sku1001:stripe:<index>

read approximate total:
           -> sum(GET all stripe keys)
```

Đặt keys **không có hashtag chung `{sku1001}`** nếu mục tiêu là trải slots! `MGET` đa slot trong native Redis Cluster có thể trả CROSSSLOT; ứng dụng dùng pipelined individual GET theo slot/node, hoặc Tair Proxy multi-key feature đúng mode. Tổng qua nhiều slots **không phải một atomic snapshot**: trong lúc đọc, writers vẫn tăng; chỉ phù hợp telemetry/views với độ trễ/chấp nhận sai số đã định nghĩa.

### 8.3. Flash-sale inventory cần độ chính xác cao

Một stock counter không thể đơn giản tách thành 16 stripes rồi đọc `SUM` để quyết định còn hàng: hai người mua có thể cùng thấy đủ và tạo **overselling**.

Những lựa chọn thực tế:

1. **RDS/PolarDB authoritative transaction:** sử dụng row lock hoặc conditional update để bảo đảm `stock >= qty`; Redis chỉ làm read cache/hint.
2. **Atomically decrement trên một shard:** dùng Lua/single-key atomic operation có điều kiện; hiệu quả khi throughput trong giới hạn shard, có cơ chế idempotent request ID.
3. **Preallocated stock buckets:** phân bổ stock vào các buckets/partitions có tổng không vượt tồn kho và giao mỗi request tới bucket phù hợp; cần phân phối quota và reconciliation chính xác, nhiều độ phức tạp.
4. **Serialize qua queue:** event từ gateway vào MNS/RocketMQ/consumer partitions theo SKU, một hoặc ít workers xử lý authoritative stock theo thứ tự; tăng latency nhưng kiểm soát overselling.

**Không dùng Redis `DECR` đơn lẻ để tạo charge/order một lần duy nhất.** Nếu client timeout sau khi DECR đã thành công, retry DECR có thể giảm kho hai lần. Thiết kế idempotency ledger/request ID và transaction nguồn; nếu dùng Lua, tất cả keys liên quan phải cùng slot theo Redis Cluster và script vẫn không thay ACID với RDS/payment.

### 8.4. Lua trong cùng hash slot: ví dụ ràng buộc

```lua
-- Pseudocode Lua chỉ minh họa atomic single-shard stock guard.
-- KEYS[1] = stock count, KEYS[2] = request marker (cùng hash tag).
-- ARGV[1] = quantity, ARGV[2] = marker TTL seconds.
if redis.call('EXISTS', KEYS[2]) == 1 then
    return 'DUPLICATE'
end
local stock = tonumber(redis.call('GET', KEYS[1]) or '0')
local qty = tonumber(ARGV[1])
if not qty or qty <= 0 then return 'INVALID' end
if stock < qty then return 'SOLD_OUT' end
redis.call('DECRBY', KEYS[1], qty)
redis.call('SET', KEYS[2], 'RESERVED', 'EX', tonumber(ARGV[2]))
return 'RESERVED'
```

Hai keys phải cùng tag, ví dụ `stock:{tenant42:sku1001}:available` và `stock:{tenant42:sku1001}:req:<requestId>`, nên cùng slot. **Đây là demo logic, chưa đủ Production**: cần TTL phù hợp, validation, ledger lâu dài, xử lý lỗi client sau khi script chạy, restock/cancel/reconcile, không dùng Redis như bản ghi tiền hoặc nguồn tồn kho duy nhất.

## 9. Tách big keys, quản lý collection và offload dữ liệu

**Big key là vấn đề về cấu trúc và dung lượng một key**, khác trường hợp một key nhỏ rất hot. Những hướng xử lý:

| Loại | Anti-pattern | Cách cải tiến |
| --- | --- | --- |
| String | Lưu file ảnh/PDF/giấy tờ lớn | Đưa payload vào OSS, Redis chỉ giữ object ID, metadata nhỏ |
| Hash | `user:42:all-orders` chứa hàng triệu fields | Chia theo user+tháng, bucket/scope, lưu dữ liệu gốc ở DB |
| List | Queue phình vô hạn do consumer lỗi | Dùng MNS/RocketMQ, giới hạn queue length và checkpoint |
| Set | Một set chứa toàn bộ active users của site | Partition theo tenant/time và batch cleanup |
| Sorted Set | Leaderboard khổng lồ, mỗi lần gọi `ZRANGE 0 -1` | Pagination/top-N, phân league/region/window |
| Stream | `XADD` tăng mãi, không có trimming | Retention/consumer group, `MAXLEN` có kiểm soát |

### 9.1. Phân Hash lớn thành nhiều keys

```text
BAD:
  orders:all:2026         -> Hash nhiều triệu fields

BETTER:
  orders:t42:2026-11:bucket:00
  orders:t42:2026-11:bucket:01
  ...
  orders:t42:2026-11:bucket:31
```

Bucket index theo hash(orderId) giúp tránh toàn bộ data dồn một slot. **Không đặt tag `{t42:2026-11}` trên mọi bucket**, vì như vậy 32 buckets vẫn cùng slot. Việc tách dữ liệu làm thay đổi cách list, sort và range query; nếu business cần SQL `WHERE`, nên để RDS/PolarDB lưu full dataset và Redis chỉ cache từng record.

### 9.2. Tránh lệnh quét/blocking trên Production

```text
Tránh: KEYS *, HGETALL huge-hash, SMEMBERS huge-set, LRANGE 0 -1
Ưu tiên: SCAN, HSCAN, SSCAN, ZSCAN với COUNT có kiểm soát;
         pagination, smaller values, set TTL, UNLINK khi phù hợp.
```

`SCAN` không bảo đảm snapshot nhất quán khi keyspace thay đổi, có thể trả trùng hoặc bỏ sót tùy thời điểm. Nếu dùng `SCAN` để migrate/cleanup, phải implement idempotency và checkpoint. `UNLINK` giảm blocking khi xóa, nhưng không phải thao tác khôi phục và có thể làm mất dữ liệu cache; chỉ dùng đúng key đã phê duyệt.

### 9.3. Compression và schema

JSON object 50 KiB có thể giảm kích thước nhờ schema tối giản, Protobuf/MessagePack hoặc compression; nhưng CPU serialize/decompress, network và memory fragmentation vẫn quan trọng. Benchmark p95 latency end-to-end trước khi bật compression đại trà, không chỉ nhìn bytes tiết kiệm.

## 10. Cache penetration, breakdown và avalanche: ba dạng miss khác nhau

### 10.1. Cache penetration: key không tồn tại

Bot liên tục truy vấn `GET /products/invalid-id`. Cache miss → RDS query trả 404 → lần sau vẫn miss → RDS chịu tải không cần thiết.

Biện pháp: **input validation**, negative caching có TTL ngắn (ví dụ marker `NOT_FOUND` 15–60 giây), Bloom filter nếu keyspace đủ ổn định và có chiến lược cập nhật khi dữ liệu mới xuất hiện, rate-limit tại gateway. **Bloom filter có false positives** (có thể cho qua ID không tồn tại) và việc xóa/update cần xử lý riêng; không dùng làm nguồn xác thực quyền truy cập.

### 10.2. Cache breakdown/stampede: hot key hết hạn

```text
T0: hot product:1001 cache hết TTL
T1: 5.000 concurrent GET -> cache miss
T2: 5.000 callers đều SELECT RDS product:1001
T3: DB connection pool đầy, latency spike
```

Giải pháp:

- **Singleflight** trong mỗi Pod và/hoặc distributed rebuild lease với TTL có giới hạn.
- **Stale-while-revalidate** đối với dữ liệu có thể cũ, có hard deadline và quyền trả stale rõ.
- **Cache warming** trước flash sale, nhưng không tạo hàng loạt keys cùng TTL.
- **Rate-limit/backpressure** trên DB fallback và circuit breaker khi nguồn quá tải.
- **Jitter TTL** và logical expiration để tránh nhiều workers cùng rebuild.

### 10.3. Cache avalanche: nhiều keys hết hạn đồng thời

Ví dụ job warm-up tạo 100.000 product keys lúc 09:00, tất cả `EX 600`. Lúc 09:10, gần như đồng thời tất cả hết hạn → DB bị flood. Giải pháp: TTL jitter theo key, phân tán warm-up, ưu tiên app fallbacks không vượt database capacity, cache prefetch cho top products và thực hành chaos khi cache unavailable.

**Không tăng TTL mọi key lên “vô hạn” để chữa avalanche:** dữ liệu có thể sai, không được invalidate và tăng chi phí memory; hãy phân loại freshness và failure handling.

### 10.4. Distributed rebuild lock: giới hạn rõ

```text
SET cache:rebuild:product1001 <random-token> NX PX 3000
```

Chỉ một builder nhận `OK`; các callers khác chờ có timeout hoặc trả stale. Khi release lock phải **so đúng token rồi xóa nguyên tử** bằng Lua/primitive được hỗ trợ; không `DEL` khóa của worker khác khi lease đã hết và được cấp lại. Với RDS side effects hoặc inventory, lock Redis có TTL **không thay** transaction/idempotency/fencing của authoritative database.

## 11. TTL, eviction và key lifecycle ảnh hưởng trực tiếp đến phân bố tải

### 11.1. TTL theo nhu cầu nghiệp vụ

| Dữ liệu | TTL minh họa | Chọn dựa trên |
| --- | --- | --- |
| Product catalog public | 5–20 phút, có jitter | Tần suất thay đổi giá/mô tả và invalidation |
| Stock display hint | Vài giây hoặc push invalidation | Không dùng làm nguồn quyết định checkout |
| Order summary | 10–60 giây | Read-after-write và session consistency |
| Session | Theo idle/hard timeout của chính sách bảo mật | Logout/revocation, hết hạn |
| User rate-limit window | Đến khi kết thúc window + buffer | Không giữ counter vô hạn |
| Negative cache | 15–60 giây | Mức chấp nhận trễ khi ID mới xuất hiện |
| Leaderboard | Theo chu kỳ cập nhật | Trade-off freshness/compute |

Các thời gian trên là **ví dụ để thử**, không phải default Alibaba Cloud. Mỗi key cần owner, TTL hoặc chính sách cleanup, điều kiện invalidate và phương án nếu nguồn cache mất.

### 11.2. Phân tán TTL bằng jitter

```text
TTL_base = 600 seconds
Jitter   = random integer in [0, 120]
TTL_real = 600 + Jitter
```

Giá trị ngẫu nhiên giúp tránh expiry cùng một giây. Nếu cần hard deadline của token/session, **không làm rộng TTL ngẫu nhiên vượt hạn bảo mật**; dùng `TTL_base - jitter` hoặc expiration timestamp chính thức.

### 11.3. Expiration khác eviction

**Expiration:** key hết hạn do TTL. **Eviction:** Redis/Tair giải phóng key khi tiến gần giới hạn memory theo `maxmemory-policy` hoặc cơ chế dịch vụ. Với `allkeys-lru` một hot key có thể được giữ nhưng cold keys bị đẩy ra; với `volatile-ttl`, chỉ keys có TTL mới thuộc tập eviction; lựa chọn khác nhau ảnh hưởng cache misses và data durability.

Nếu cache chứa rate-limit counters hoặc session state quan trọng, eviction không được xem như hoạt động vô hại. Tránh dùng một instance duy nhất vừa làm LRU cache có thể rơi dữ liệu, vừa làm authoritative queue/lock/session state không có cơ chế phục hồi.

### 11.4. Không dồn mọi key vào cùng nhóm TTL và hashtag

Đặt tên `{2026-11-29}:product:<id>` để “dọn dễ” nhưng khiến **mọi product cùng một slot**. TTL/jitter giải quyết thời điểm expiry, **không sửa sai phân bố hash slots**. Hãy tách namespace/prefix để tìm và quản lý bằng công cụ, không dùng một tag chung chỉ để xóa nhanh toàn bộ ngày.

## 12. Read/write splitting và consistency khi cluster có replicas

Khi bật **read/write splitting**, Tair có thể đưa read requests tới read-only replicas để tăng read QPS trên một shard. Tuy nhiên replication bất đồng bộ có thể gây lag; khi lưu lượng ghi cao hoặc failover xảy ra, một read từ replica có thể trả dữ liệu cũ.

| Truy vấn | Hành vi mong muốn | Giải pháp |
| --- | --- | --- |
| GET catalog công khai | Chấp nhận stale vài giây | Read replica / L1 / proxy query cache có hạn TTL |
| GET session sau logout | Phải phản ánh revoke kịp thời | Không dùng stale replica cho quyền nếu không có cơ chế invalidate |
| GET inventory trước thanh toán | Không được oversell | Recheck stock ở authoritative RDS/transaction |
| INCR rate counter | Cần giới hạn theo user/window | Xác định chỉ master xử lý ghi, có chính sách retry/dedup |
| Lua script nhiều keys | Atomicity trong một shard | Hash tags đúng scope và kiểm tra script supported |

**Đừng nhầm read replica của từng shard với việc tăng số shards.** Replicas chia read load cho dữ liệu hiện có, shards chia keyspace; hai phép scale giải quyết hai bottlenecks khác nhau. Hot **write** vẫn vào master của một shard và không được giải quyết bằng replicas.

### 12.1. Multi-key commands và tính nguyên tử

| Tác vụ | Native direct Redis Cluster | Tair Proxy mode |
| --- | --- | --- |
| `GET key` | Route theo slot | Proxy route |
| `MGET k1 k2` khi khác slot | `CROSSSLOT` | Một số mode/versions hỗ trợ cross-slot `MGET` |
| `MULTI/EXEC` trên keys khác slots | Không hợp lệ | Không coi proxy là distributed atomic transaction |
| Lua `EVAL` keys khác slots | Không hợp lệ | Tùy khả năng hỗ trợ; không dựa vào cross-slot atomic |
| `CLUSTER KEYSLOT` | Kiểm tra slot | Tùy command support |
| `INFO KEY` | Không phải lệnh Redis native | Tair Proxy-specific |

**Một thao tác proxy có khả năng tách nhiều requests xuống các shards không đồng nghĩa có snapshot/transaction atomic xuyên shards.** Khi nghiệp vụ cần multi-record consistency, đặt data liên quan trong một aggregate slot **có giới hạn** hoặc dùng database giao dịch phù hợp.

## 13. Scaling, resharding và migration: không chữa hot key bằng may rủi

### 13.1. Khi nào tăng số shards?

Tăng shards phù hợp khi **nhiều key khác nhau** đang tăng cả data size, CPU và QPS, đa số shards tiến gần capacity, và key distribution có cardinality đủ lớn. Nếu một shard quá nóng do một hot key, thêm shards không bảo đảm giảm QPS của key đó.

```text
Trước: 4 shards × 4 GiB, slot distribution đúng
Tăng lên 8 shards:
  -> một phần hash slots được chuyển sang các shards mới
  -> nhiều keys phân bố đều hơn
  -> key product:1001 vẫn thuộc một slot duy nhất
```

### 13.2. Resharding là hoạt động có rủi ro

Tùy edition/architecture, Alibaba Cloud có chức năng **Change Configuration / Add Shards**. Trong lúc migration, client direct có thể nhận `MOVED`, `ASK`, `TRYAGAIN`, connection resets hoặc latency tăng; proxy mode có thể che một số topology changes nhưng không loại bỏ rủi ro O&M.

Các bước:

1. Xác định baseline per-shard CPU, memory, QPS, bandwidth, p95/p99 latency, errors.
2. Rà keys lớn/hot, vì di chuyển một big key hoặc gây spike trong reshard có thể kéo dài.
3. Xác minh edition/Region, quota, worker/client topology, mode và change window.
4. Trên Staging thử Redis Cluster-aware client với MOVED/ASK, reconnect/backoff/jitter.
5. Thay cấu hình cluster theo Console, quan sát migration events và ứng dụng.
6. Kiểm tra slot coverage, memory distribution và endpoint/connection behavior.
7. Thử phương án giảm tải/quay về topology theo khả năng sản phẩm; không giả định có nút rollback an toàn cho mọi migration.

Với **cloud-native cluster**, proxy/direct mode không thể đổi trực tiếp trên instance đang hoạt động theo tài liệu 2026; phải lập kế hoạch restore sang instance mới. Không chuyển client library sang direct mode khi endpoint vẫn là proxy mà chưa kiểm chứng protocol.

### 13.3. Multi-key compatibility trong migration

Một ứng dụng legacy chạy Redis standard có thể dùng `MGET` khác slots hoặc `SELECT 1`. Khi chuyển sang native Redis Cluster direct, các lệnh này có thể lỗi. **Chạy compatibility inventory** trước migration: commands, Lua scripts, data types, default DB index, pipelining, transactions và library phiên bản. Nếu cần proxy cho compatibility, xem chính xác tính năng Tair đang mua; không tự suy luận proxy xử lý mọi multi-key atomic.

## 14. High availability và durability: cache cũng có failure modes

Một Tair cluster có master/replica thường cung cấp HA trong shard theo mode triển khai. Khi master lỗi, replica phù hợp có thể được promote. Tuy nhiên:

- Có thể ngắt connections, tăng latency, mất một phần thao tác chưa được replication xác nhận.
- Client đang retry lệnh thay đổi trạng thái phải xử lý **ambiguous outcome**; ví dụ `INCR` đã thành công nhưng response mất.
- Với direct mode, client phải cập nhật slot ownership `MOVED`/`ASK`; với proxy, endpoints/connection pool phải reconnect.
- AZ/Region failure domain phụ thuộc single-/multi-zone deployment và phương án disaster recovery, không chỉ số replica.
- Persistence/backup tính năng Tair theo edition không thay RDS/PolarDB và business backup nếu Redis được dùng giữ dữ liệu quan trọng.

### 14.1. Cache miss khi cluster unavailable

```mermaid
flowchart TD
    REQ["Orders API request"] --> REDIS{"Tair available?"}
    REDIS -->|Hit| HIT["Return cached result"]
    REDIS -->|Miss / timeout| LIMIT["Circuit breaker + request budget"]
    LIMIT --> DB{"RDS/PolarDB healthy?"}
    DB -->|Có| SOURCE["Read source, return result; best-effort refill"]
    DB -->|Không| SAFE["Controlled degradation / 503 / stale if allowed"]
```

**Không cho mọi Redis timeout tự động đẩy toàn bộ QPS xuống DB**. Với fallback, dùng concurrency cap, cache stale hợp lệ, rate limit và bulkheads để tránh cache outage kéo sập database.

### 14.2. Dữ liệu không được mất

**Cart/session/stock/rate-limit** có yêu cầu khác với product cache. Nếu giỏ hàng là dữ liệu nghiệp vụ duy nhất nằm trong Redis, mất dữ liệu sau failover/eviction có thể ảnh hưởng người dùng. Cân nhắc durable DB/write-through/outbox, persistence và backup theo RPO/RTO. Đối với checkout/payment, authoritative transactions phải ở nguồn có consistency và khả năng phục hồi được kiểm thử.

## 15. Thiết kế VPC, authentication, TLS, RAM và quyền Redis

### 15.1. Luồng kết nối private trong Alibaba Cloud

```mermaid
flowchart LR
    CLIENT["Client public"] --> ALB["ALB / API Gateway"]
    ALB --> ACK["Orders API — ACK/ECS in VPC"]
    ACK --> TAIR["Tair private endpoint\nproxy/direct theo cấu hình"]
    ACK --> DB["RDS/PolarDB authoritative"]
    TAIR --> SHARD["Master/replica shards"]
```

Trong thiết kế thông thường, **chỉ ứng dụng backend** kết nối Tair qua private endpoint/VPC, không mở Redis trực tiếp cho Internet hoặc trình duyệt. Kiểm tra Region, VPC/vSwitch, Security Group/ACL, IP whitelist, DNS và port thực tế. Với **direct mode**, các client có thể cần truy cập **nhiều địa chỉ node/shard** do topology discovery; không chỉ cho phép đi tới một VIP/endpoint rồi giả định mọi kết nối sẽ hoạt động.

### 15.2. Quyền cloud khác quyền lệnh Redis

| Lớp | Bảo vệ | Sai lầm thường gặp |
| --- | --- | --- |
| **RAM** | Ai được tạo/xóa instance, sửa config, endpoint, backup, whitelist | Cho runtime app quyền quản trị Tair API |
| **Network/IP whitelist** | Client source IP hoặc SG được phép vào endpoint | Mở `0.0.0.0/0` để chữa lỗi timeout |
| **Redis authentication/ACL** | User/password và tập lệnh/key patterns theo engine/version | Dùng một admin user cho toàn bộ microservices |
| **TLS** | Mã hóa kết nối client–service nếu mode hỗ trợ | Đổi sang plain TCP khi gặp certificate error |
| **Application authorization** | User nào được xem product/cart/tenant | Coi namespace Redis là ranh giới bảo mật tenant |
| **Audit/logging** | Thay đổi config và lệnh nhạy cảm theo khả năng dịch vụ | In raw key/token/password trong log |

ACL theo Redis version và edition có thể hạn chế commands/key patterns. Với Tair/Redis OSS-compatible, kiểm tra `AUTH`/`ACL`, engine version và account type trước khi dùng cú pháp trong Redis OSS thuần. Không để AccessKey hoặc Redis password trong Docker image, Helm chart công khai, `redis-cli -a...` trong shell history hay source code.

### 15.3. TLS và direct mode

Với **classic cluster direct endpoint**, tài liệu tháng 08/2026 nêu điều kiện bật direct mode bao gồm **TLS phải disabled**. Đây là ràng buộc của **đường chức năng cụ thể**, không phải lý do bỏ yêu cầu encryption ở toàn tổ chức. Nếu chính sách bảo mật bắt buộc TLS, chọn kiến trúc proxy/edition/connection method đáp ứng và kiểm tra tài liệu hiện tại; không ép bật direct chỉ vì benchmark thấp hơn vài ms.

Với các mode khác, xác minh port, CA certificate, TLS mode và client compatibility trước triển khai. Hệ thống có network private vẫn có thể phải dùng TLS theo policy nội bộ.

### 15.4. Multi-tenant isolation

Đặt tiền tố `tenantId` trong key giúp **quản lý namespace**, nhưng không ngăn tenant A đọc key tenant B nếu app cho phép truyền key tùy ý. Bắt buộc kiểm tra tenant identity ở API, không lấy `tenantId` tin cậy từ input chưa xác thực; nếu cần bảo mật cứng, tách Redis accounts/instance, encryption và access policy theo tài khoản.

## 16. Client Spring Boot/Lettuce: proxy và direct phải cấu hình khác nhau

### 16.1. Chọn connection mode theo instance

Với Spring Boot 3 + Spring Data Redis/Lettuce, cấu hình **proxy mode** có dạng single endpoint:

```yaml
# application-proxy.yaml (minh họa, không phải endpoint thật)
spring:
  data:
    redis:
      host: ${TAIR_PROXY_HOST}
      port: ${TAIR_PROXY_PORT:6379}
      username: ${TAIR_USERNAME}
      password: ${TAIR_PASSWORD}
      timeout: 2s
      connect-timeout: 2s
      ssl:
        enabled: true
      lettuce:
        pool:
          max-active: 16
          max-idle: 8
          min-idle: 2
```

`ssl.enabled: true` chỉ phù hợp khi endpoint/port thật **đã bật TLS**. Khi chưa có TLS cần cấu hình đúng theo mode cho phép và chính sách an ninh, không copy YAML rồi mong kết nối được. Các biến lấy từ secret/config system an toàn; không dùng user/pass có quyền quản trị cho app.

Với **direct mode**, client phải biết topology cluster:

```yaml
# application-direct.yaml (chỉ minh họa cơ chế cluster-aware)
spring:
  data:
    redis:
      cluster:
        nodes:
          - ${TAIR_CLUSTER_SEED_HOST}:${TAIR_CLUSTER_PORT:6379}
        max-redirects: 5
      username: ${TAIR_USERNAME}
      password: ${TAIR_PASSWORD}
      timeout: 2s
```

Seed endpoint phải trả về thông tin topology mà **Lettuce có thể truy cập**. Với direct, app có thể mở connections tới nhiều shard VIPs/hosts, xử lý `MOVED`/`ASK`, và phải định kỳ refresh cluster topology khi reshard/failover. Không dùng cùng một client ở proxy mode với thuộc tính cluster-aware mà chưa kiểm tra khuyến nghị của Alibaba Cloud cho instance đó.

**Ghi chú về code:** Hai tệp YAML là **ví dụ cấu hình thay thế nhau**, không ghép cả `host` và `cluster.nodes` trong một profile rồi kỳ vọng Spring Boot tự chọn đúng. Các field Spring Boot, Lettuce và TLS/ACL cần xác minh theo phiên bản app thực tế.

### 16.2. Pipelining, pooling và timeout

| Thành phần | Khuyến nghị |
| --- | --- |
| Connections | Dùng connection reuse, có max và idle limit; không tạo TCP/TLS mỗi GET |
| Command timeout | Ngắn hơn HTTP request deadline; phân biệt connect timeout và command timeout |
| Retry | Bounded exponential backoff với jitter; không retry `INCR/DECR` mù quáng khi outcome không rõ |
| Pipelining | Batch operations giảm RTT, nhưng trong direct mode phải chia theo node/slot; không coi batch là atomic |
| Multi-key | `MGET/MSET` yêu cầu same-slot trên direct; proxy support khác theo phiên bản |
| Serialization | JSON/MessagePack/Protobuf schema version, max value size, không serialize object graph vô hạn |
| HPA scaling | Max Pod replicas × max connections phải phù hợp proxy/data-node limits |
| Health checks | Không đặt Redis lỗi nhỏ vào liveness khiến tất cả API Pods restart đồng loạt |

### 16.3. Cache-aside với TTL jitter (Java pseudocode)

```java
// Pseudocode Java, giả định redis và productRepository là abstractions của app.
ProductDto getProduct(String tenantId, long productId) {
    String key = "catalog:prod:" + tenantId + ":product:" + productId + ":v3";

    try {
        String cached = redis.get(key);
        if (cached != null) {
            if (cached.equals("__NOT_FOUND__")) return null;
            return decodeAndValidate(cached);
        }
    } catch (RedisTimeoutException err) {
        // Không đẩy vô hạn mọi request xuống DB;
        // áp dụng circuit breaker / concurrency limiter ở tầng repository.
        metrics.increment("cache_timeout");
    }

    // Singleflight theo key tại mỗi Pod hoặc tầng rebuild có lease.
    return singleflight.run(key, () -> {
        ProductDto product = productRepository.findOne(tenantId, productId);
        if (product == null) {
            safeCacheWrite(key, "__NOT_FOUND__", 20); // seconds, minh họa
            return null;
        }
        int ttlSeconds = 600 + secureRandom.nextInt(121);
        safeCacheWrite(key, encode(product), ttlSeconds);
        return product;
    });
}
```

Đây là **pseudocode định hướng**, không phải class Java compile sẵn: `singleflight`, `safeCacheWrite`, `RedisTimeoutException` phải được khai báo/cấu hình theo thư viện thật. Khi cache trả dữ liệu cũ do L1/Tair Proxy hoặc read replica, TTL jitter không đủ để đạt read-after-write; cần invalidation/revision đúng business.

### 16.4. Key invalidation khi Orders thay trạng thái

Tốt hơn việc để `orders:prod:t42:order:5001` stale suốt 10 phút sau `PAID` là có **event invalidation** sau commit RDS/PolarDB, với retry/outbox được bảo vệ. Đối với dữ liệu quan trọng, endpoint trả ngay authoritative status từ DB hoặc kiểm tra revision. Một event invalidate bị mất vẫn có TTL là cơ chế giới hạn stale window, không phải bảo đảm cập nhật tức thời.

## 17. Quy trình benchmark: đo theo key, shard và end-to-end latency

### 17.1. Cần có hai loại workload

1. **Uniform workload:** ví dụ 100.000 product keys được truy cập gần đều, để kiểm tra tổng cluster throughput.
2. **Skewed workload:** 90% GET vào một product key, 10% vào các key khác, để mô phỏng viral/flash sale.

So sánh số **requests/s**, p50/p95/p99 latency, errors, CPU/bandwidth từng shard, connections, evictions, DB fallbacks và tỷ lệ cache hit. Không chỉ so QPS toàn cluster vì hot shard có thể timeout trong khi nhiều shards còn rảnh.

### 17.2. Sinh tải lab có giới hạn

```text
prepare:
  create 10,000 small keys (100–500 bytes each) with TTL varied
  record CLUSTER KEYSLOT of representative keys
  verify shard distribution and no production data

uniform:
  20 clients × 1,000 requests each, random keys
  collect p50/p95/p99 + shard CPU/traffic

skewed:
  20 clients × 1,000 requests each
  90% GET same product key; 10% random keys
  collect p50/p95/p99 + hottest shard stats

mitigated:
  enable application L1 singleflight (within controlled TTL)
  repeat same skewed workload
  compare Redis request count, data freshness and p95/p99
```

Không chạy các mức tải này khi chưa có quota hoặc ngân sách. Các số là gợi ý lab **nhỏ**, không mô tả kết quả chắc chắn; máy benchmark và network path cũng ảnh hưởng số đo. Nếu dùng `redis-benchmark`, kiểm tra tính tương thích cluster direct/proxy, cách command tạo key và randomization; **không** dùng benchmark single-key rồi báo cáo là cluster chịu tải đồng đều.

### 17.3. Kiểm tra hash tag và phân bố keys

```bash
# Trong cluster lab với key mẫu, thay HOST/PORT và credential.
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  CLUSTER KEYSLOT 'cart:{t42:cart321}:items'
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  CLUSTER KEYSLOT 'cart:{t42:cart321}:total'
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  CLUSTER KEYSLOT 'cart:{t42:cart322}:items'

# Không dùng hash tag cố định cho toàn tenant:
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  CLUSTER KEYSLOT 'orders:{t42}:order:1001'
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  CLUSTER KEYSLOT 'orders:{t42}:order:1002'
```

Hai keys của cùng cart phải có slot giống nhau; hai keys `orders:{t42}:...` cũng giống nhau dù order ID khác — đây là **dấu hiệu thiết kế không tốt** khi tenant lớn. Keys khác tag có thể trùng slot ngẫu nhiên; chỉ dùng thống kê đủ nhiều để đánh giá phân bố.

### 17.4. Thử multi-key và CROSSSLOT trên direct mode

```bash
# Chỉ dùng trong lab:
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  MGET 'cart:{t42:cart321}:items' 'cart:{t42:cart321}:total'

# Trên native direct cluster, hai keys khác slot thường báo CROSSSLOT:
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  MGET 'catalog:lab:product:1001' 'cart:{t42:cart321}:items'
```

Phần demo có thể trả nil nếu keys chưa được khởi tạo nhưng vẫn chứng minh slot validation. **Không chạy phần “CROSSSLOT phải lỗi” bằng proxy mode rồi kết luận sai:** proxy Tair có thể có support khác cho `MGET` đa slot.

## 18. Quan sát và cảnh báo: từ shard CPU tới lỗi nghiệp vụ

### 18.1. Bộ metrics cần thu

| Metric | Nguồn | Tín hiệu |
| --- | --- | --- |
| CPU utilization theo shard | Tair Performance Monitoring / CloudMonitor | Một shard nóng trong khi others idle |
| Memory used/max theo shard | Data node metrics | Big keys, thiếu TTL, eviction pressure |
| Key count theo shard | Key statistics/INFO | Uneven distribution theo key naming |
| Read/write QPS theo shard | Tair metrics | Read-hot vs write-hot, spike |
| Inbound/outbound bandwidth | Instance/shard/network | Payload/big key hoặc traffic amplification |
| Connected clients/proxy connections | Proxy/data node metrics | App HPA hoặc connection leaks |
| Evicted/expired keys | Redis INFO/metrics | Memory policy và TTL synchronization |
| Slowlog/blocking commands | CloudDBA/Slow Log | `HGETALL`, Lua script, `KEYS` gây stall |
| Hot key QPS/top key | Top Key Statistics | Xác định key và loại operation nóng |
| Cache hit/miss rate | App metrics | Breakdown/penetration/avalanche |
| RDS QPS/connection pool | RDS/PolarDB monitoring | Cache miss storm xuống DB |
| p95/p99 application latency/5xx | ALB/APM/SLS | Tác động thực tới người dùng |
| Failover/reconnect/redirects | Tair events và client logs | Slot changes, connection resilience |

### 18.2. Ngưỡng và SLO

Một công cụ mặc định phát hiện hot key ở **5.000 QPS** không có nghĩa chỉ cảnh báo từ 5.000 QPS. Đặt SLO và ngưỡng theo instance size, command mix và read/write ratio. Ví dụ **tham khảo, cần hiệu chỉnh**:

- CPU một shard tăng trên 70–80% kéo dài trong nhiều phút và cao gấp nhiều lần shard median.
- Read p99 của API tăng trên SLO dù instance aggregate CPU thấp.
- `evicted_keys` tăng bất thường, hit ratio giảm và backend DB queries tăng đồng thời.
- Một key chiếm tỷ lệ lớn trong tổng QPS/traffic của shard, dù chưa chạm 5.000 QPS.
- Tăng `CROSSSLOT`, `MOVED`, timeout hoặc reconnect sau deployment/migration.

Quan sát **CPU, network, memory và application requests cùng khoảng thời gian** để tránh kết luận nhầm. Một shard có CPU cao vì Lua script O(N), không nhất thiết do hot key GET.

### 18.3. Log nhạy cảm

Key có thể chứa customer IDs, session identifiers hoặc product information. Khi xuất Top Key/Slow Log, nên hash/mask ID nhạy cảm, tránh dump raw values hoặc JWT/token trong SLS/incident ticket. Cấu hình log retention, quyền auditor và bucket backup riêng.

## 19. FinOps: cluster lớn không đồng nghĩa chi phí tối ưu

Chi phí Alibaba Cloud Tair/Redis-compatible thay đổi theo Region, edition, node/shard specification, cloud-native/classic deployment, HA mode, billing method và feature phụ trợ:

| Nhóm chi phí | Nguyên nhân | Tối ưu |
| --- | --- | --- |
| Shards/master/replica nodes | Nhiều node và RAM/compute trong từng shard | Đo phân phối theo shard trước khi scale |
| Read/write splitting | Read-only nodes/proxy resources theo configuration | Chỉ bật nếu thật sự read-heavy |
| Tair Enterprise features | Specialized structure, proxy cache/edition fee | So lợi ích vs upgrade edition |
| Memory/disk storage | Keys và values/overhead, fragmentation/persistence | TTL, limit collection size, offload BLOB → OSS |
| Traffic/bandwidth | Key payload, cross-AZ/Region path, egress | Giảm repeated reads bằng L1/CDN, nén có kiểm chứng |
| Observability | CloudMonitor/SLS/DAS, log retention | Sampling, hạn chế raw key/value |
| Backup/DR | Snapshot, cross-region copies, restore tests | Retention đúng RPO/RTO |
| Database nguồn | DB miss storms khi cache hỏng | Singleflight, rate limit, warmed cache |
| Application operations | Incident response, data migration và test | Chuẩn hóa key naming, runbook, alerts |

### 19.1. Công thức sơ bộ

```text
Monthly_cluster_cost ≈
   sum(shard_node_hours × price_by_spec)
 + sum(replica_or_readonly_node_hours × applicable_price)
 + supported_proxy/edition charges
 + storage/backup/network/logging

End_to_end_cost = Monthly_cluster_cost + RDS/PolarDB fallback load
                + ECS/ACK app resources + operations
```

Ví dụ: bốn shards đều 25% CPU nhưng một key chiếm 90% traffic ở shard A. Tăng lên tám shards có thể **tăng giá** trong khi shard chứa key hot vẫn quá tải. Nếu L1 làm giảm 80% Redis GET của key đó (số giả định từ lab), có thể cải thiện SLO mà không phải tăng shard count. So sánh hóa đơn **sau khi đo**, không áp một đơn giá USD chung cho mọi Region.

### 19.2. Hệ quả của key replication

Giả sử một value 128 KiB được copy thành 16 keys để phân phối đọc, riêng value data đã tăng từ 128 KiB lên 2 MiB (chưa tính metadata/fragmentation). Khi update, có thêm 16 writes và nguy cơ cache invalidation chậm. Với bộ dữ liệu lớn, chọn L1/proxy caching hoặc giảm payload trước khi tạo hàng nghìn replicas của một key.

## 20. Runbook sự cố: một Redis shard nóng làm Orders API timeout

### Giai đoạn A — Khoanh vùng và giữ an toàn

1. Ghi **Region, instance ID, architecture, mode (proxy/direct), edition, number of shards** và thời điểm sự cố.
2. Xác định ảnh hưởng nghiệp vụ: catalog chậm, checkout lỗi, rate limiter trả sai, hay Redis unavailable.
3. Giữ snapshot dashboard **per-shard CPU, memory, QPS, bandwidth, connections**, application p99/5xx và RDS QPS cùng một khoảng thời gian.
4. Nếu traffic bất thường do bot/flash sale, áp rate limit ở ALB/API Gateway và circuit breaker, không lập tức xóa key hoặc tăng shard.
5. Nếu có nguy cơ overselling, **không bỏ qua kiểm tra stock trong RDS/PolarDB** chỉ vì Redis đang quá tải; có thể hạ lưu lượng checkout theo business policy.
6. Đóng băng thay đổi Redis key schema/TTL hoặc node configuration không liên quan để dễ điều tra.

### Giai đoạn B — Xác định loại lệch tải

| Quan sát | Kết luận ưu tiên kiểm tra | Bước tiếp |
| --- | --- | --- |
| Một shard CPU/read QPS cao, memory tương đương shards khác | **Read-hot key** | Top Key Statistics, L1/proxy cache, read splitting |
| Một shard CPU/write QPS cao | **Write-hot key** | INCR/DECR/Lua frequency, giới hạn serial operations |
| Một shard RAM cao, key count tương tự các shard còn lại | **Big key** hoặc nhiều values lớn | Offline key analysis, Top Big Keys, HLEN/ZCARD |
| Một shard key count cao hơn hẳn | **Key distribution/tag skew** | `CLUSTER KEYSLOT`, kiểm tra tags và app key builder |
| Tất cả shards QPS tăng đột ngột cùng lúc, DB QPS cũng tăng | **Cache avalanche/traffic surge** | TTL jitter, fallback limit, rate-limit |
| Redis QPS giảm nhưng RDS QPS tăng và miss rate lên cao | **Cache breakdown/penetration** | Singleflight, negative cache, source validation |
| Sau reshard, `MOVED`/timeouts tăng | **Topology/client mismatch** | Client cluster refresh, endpoint mode và ACL/VPC |
| CPU/latency cao nhưng không hot key nổi bật | **Slow command/script** | Slow Log, O(N) commands, large response payload |

### Giai đoạn C — Hạ nhiệt có kiểm soát

**Read-hot:** bật cache ngắn hạn ở app L1, giảm response payload, tối ưu CDN nếu dữ liệu public, cân nhắc Tair proxy query cache có điều kiện hoặc read replicas. Phải xác nhận **độ trễ cập nhật dữ liệu** người dùng chấp nhận.

**Write-hot:** giới hạn input rate, tách theo user/entity hoặc batching nếu semantics cho phép; với stock chuyển sang queue/transaction nguồn. Không nhân stock key tùy tiện rồi làm mất atomicity.

**Big key:** thay lệnh truy vấn full collection bằng pagination/SCAN, giới hạn cardinality, offload large BLOB sang OSS và cleanup qua migration có checkpoint. Không `DEL`/HGETALL toàn bộ key Production để chẩn đoán nhanh.

**Data skew do hash tag:** sửa key builder ở bản release mới, dùng namespace v2, warm-up/migrate có kiểm soát và TTL old keys. Không thay hash tag đồng loạt ngay lúc cao điểm mà chưa đo DB miss spike.

### Giai đoạn D — Xác minh và quyết định scale

1. So sánh p95/p99, 5xx, timeouts, CPU/bandwidth của **shard nóng**, hit/miss ratio và RDS load trước/sau.
2. Kiểm tra tính đúng đắn: giá, session/logout, stock, duplicate orders và rate-limit business rules.
3. Nếu tải phân bố rộng và mọi shards tiếp tục sát giới hạn, mới đề xuất scale shards/spec hoặc read-only nodes theo bài toán cụ thể.
4. Nếu có reshard, quan sát MOVED/ASK/TRYAGAIN và kiểm tra mode client/endpoint, slot coverage, application errors.
5. Ghi timeline, thay đổi đã làm, rủi ro stale data, kế hoạch rollback và owner cho preventive action.

### Giai đoạn E — Phòng ngừa

Chuẩn hóa key ownership, schema version, TTL+jitter, per-shard monitoring, cảnh báo hot/big key, capacity test skewed traffic và DR rehearsal. Cài pre-merge checks hoặc review architecture để phát hiện `{tenant}`/`{global}` tag đặt sai chỗ.

## 21. Bài thực hành: phân bố hash slots và giảm hot key có đo đạc

### 21.1. Điều kiện lab

Sử dụng một **Tair/Redis OSS-compatible cluster riêng cho lab**, có ít nhất **ba shards** nếu quota/budget cho phép; kết nối qua proxy hoặc direct mode phù hợp. Thực hiện từ ECS/ACK Pod lab cùng VPC, Redis client có quyền cần thiết và credential lấy từ secret manager.

**Không chạy traffic generator trên Production, không truy vấn `MONITOR` kéo dài, không dùng `FLUSHDB`/`FLUSHALL`, không xóa key ngoài prefix lab.** Tên host, user và password trong ví dụ là placeholders. Nếu chưa có cluster và quyền, thực hiện bài thiết kế + phân tích expected results; không báo như đã benchmark thật.

### 21.2. Nhiệm vụ A — Khảo sát cluster

1. Ghi Region, edition (Redis OSS/Tair Enterprise), architecture, shard count, HA mode, proxy/direct connection mode và endpoint.
2. Chạy `INFO`, `CLUSTER INFO`, `CLUSTER SLOTS` nếu mode cho phép; lưu `slot coverage`.
3. Đọc **Performance Monitoring** ghi per-shard CPU/QPS/memory/traffic baseline.
4. Kiểm tra client có hỗ trợ `MOVED`/`ASK` nếu ở direct mode; lưu một sơ đồ key → slot → shard.
5. Rà IP whitelist, TLS, ACL, TTL policy và giới hạn/giá trước khi sinh dữ liệu.

### 21.3. Nhiệm vụ B — Chứng minh hash tag

Tạo ít key nhỏ trong prefix `lab:` (thời gian lưu ngắn và không chứa dữ liệu thật):

```bash
# Dùng endpoint lab và một credential bảo mật, không đưa password lên argv.
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  SET 'lab:cart:{t42:cart321}:items' '2-products' EX 600
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  SET 'lab:cart:{t42:cart321}:total' '150000' EX 600
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  SET 'lab:cart:{t42:cart322}:items' '1-product' EX 600

redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  CLUSTER KEYSLOT 'lab:cart:{t42:cart321}:items'
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  CLUSTER KEYSLOT 'lab:cart:{t42:cart321}:total'
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  CLUSTER KEYSLOT 'lab:cart:{t42:cart322}:items'
```

Kết luận cần đạt: hai keys cùng cart321 có slot bằng nhau. Key cart322 có tag khác và **thường** khác slot; nếu trùng do hash collision thì đổi cart ID và đo lại. Với direct Redis Cluster, `MGET` của hai keys cùng cart có thể được thực hiện cùng slot; `MGET` giữa các cart khác slot gây `CROSSSLOT`.

### 21.4. Nhiệm vụ C — Tạo phân bố lệch giả lập

Thiết kế hai nhóm:

```text
Group GOOD:
  lab:order:100001, lab:order:100002, ... lab:order:110000
  -> nhiều unique keys, không có hashtag chung

Group BAD:
  lab:{tenant42}:order:100001, lab:{tenant42}:order:100002, ...
  -> toàn bộ keys cùng hash tag, một slot duy nhất
```

Tạo số lượng **đủ nhỏ** so với quota lab, set TTL 300–900 giây; dùng script/app client có thể batch với concurrency giới hạn. Đếm phân bố slots bằng `CLUSTER KEYSLOT` và xem metrics của data nodes.

**Điều cần chứng minh:** group BAD sẽ dồn vào một slot; group GOOD thường trải nhiều slots. Không cần tạo một triệu keys để học bài. Tập key có tag cố định có thể không làm CPU nóng ngay nếu traffic thấp, nhưng làm tăng rủi ro khi tenant có nhiều request.

### 21.5. Nhiệm vụ D — Hot key read và cách giảm

1. Upload/cache một `lab:catalog:product:1001` nhỏ, TTL đủ dài để không hết trong khi đo.
2. Tạo hai loại traffic: uniform (nhiều product IDs) và skewed (90% GET cùng key); **rate-limit generator** và dừng nếu p99 hoặc CPU vượt ngưỡng lab.
3. Xem Top Key Statistics/CPU per shard và kiểm tra liệu 1 key có nằm top QPS không.
4. Bật **L1 cache có TTL ngắn và singleflight trong ứng dụng thử nghiệm**; chạy lại cùng profile tải.
5. Nếu có Tair Enterprise proxy query cache và được phép, đo thêm một run có cache; ghi rõ stale window.
6. So Redis GET count, hottest-shard CPU, p95/p99 app latency, cache freshness và nguồn DB.

**Không tăng traffic để cố vượt threshold 5.000 QPS** nếu quota không đủ; có thể dùng mô phỏng 100–500 QPS và đo skew tại client hoặc metric tổng. Không dùng một Redis benchmark read miss để kết luận cache hit performance.

### 21.6. Nhiệm vụ E — Big key và an toàn cleanup

1. Tạo **một Hash nhỏ** 100–1.000 fields trong prefix lab, không tạo key hàng trăm MB.
2. Đọc `HLEN`, `TYPE`, `TTL`; so `HGET field` với `HSCAN` nhiều trang.
3. Giải thích vì sao `HGETALL` trên Hash thật hàng triệu fields có nguy cơ block/huge payload.
4. Đề xuất schema `lab:orders:<month>:bucket:<N>` thay cho `lab:all-orders`.
5. Xóa **chỉ key lab đã được xác nhận** bằng `UNLINK` nếu engine hỗ trợ; kiểm tra TTL/key còn lại.

### 21.7. Nhiệm vụ F — Cache stampede và failure mode

1. Tạo key hot, giảm TTL lab và cho nhiều callers đọc khi key expired.
2. Đo số RDS/mock backend reads trên một cache miss cùng lúc.
3. Bổ sung **singleflight**, TTL jitter và negative cache cho unknown product, đo lại.
4. Giả lập Tair timeout trong **mock/staging**, xem circuit breaker có tránh DB fallback storm không.
5. Ghi rủi ro nếu read replicas/proxy cache trả stale product data; không dùng experiment trên thanh toán thật.

### 21.8. Ma trận nghiệm thu

| Test | Kịch bản | Điều kiện đạt |
| --- | --- | --- |
| T01 | Inventory cluster | Có mode, edition, 3+ shards (nếu đủ quota) và baseline |
| T02 | Hash slots | 16.384 slots, key mapping được giải thích chính xác |
| T03 | Hash tag cùng cart | Items và total cùng slot |
| T04 | Hash tag toàn tenant | Nhiều order keys bị dồn cùng slot; nêu anti-pattern |
| T05 | Direct multi-key | `MGET` cross-slot lỗi theo native protocol |
| T06 | Proxy capability | Nêu khác biệt cross-slot theo Tair edition/mode |
| T07 | Uniform workload | Per-shard metrics có phân bố và QPS ứng dụng |
| T08 | Hot-key workload | Tìm được key/slot/node nóng hoặc bằng chứng mô phỏng |
| T09 | L1/proxy mitigation | Redis requests/shard load giảm, freshness được đo |
| T10 | Read-only replicas | Giải thích replication lag và không cải thiện write-hot |
| T11 | Write-hot inventory | Có idempotency/transaction hoặc queue, không oversell |
| T12 | Big-key analysis | Biết HLEN/SCAN, tránh HGETALL khổng lồ |
| T13 | Cache breakdown | Singleflight/negative caching giảm backend fanout |
| T14 | Redis unavailable | Có circuit breaker và fallback có giới hạn |
| T15 | Security | Private endpoint, ACL/TLS theo mode, không lộ credential |
| T16 | FinOps | Đánh giá shards/nodes, RAM, TTL và cost khi scale |
| T17 | Cleanup | Chỉ xóa keys lab, không còn tài nguyên vượt retention |

**Bằng chứng nộp:** sơ đồ cluster và slot, key schema và hash tags, script tải giới hạn, kết quả Top Key/per-shard metrics, latency trước/sau, mô tả consistency/stock, lệnh chẩn đoán, security checklist và cost estimate. Với phần không có môi trường chạy, ghi rõ **kết quả dự kiến**, không mô tả là đã thực thi trên Alibaba Cloud.

## 22. Checklist thiết kế Production

- [ ] Đã chọn Standard hay Cluster dựa trên cardinality, data size, QPS, read/write mix, không chỉ tổng RAM.
- [ ] Biết mode proxy/direct, giới hạn feature và khả năng client xử lý `MOVED/ASK/CROSSSLOT`.
- [ ] Không trộn cấu hình client direct/proxy hoặc chuyển mode cloud-native mà không có migration plan.
- [ ] Key schema có service/env/tenant/entity ID/version, không chứa secret/PII raw.
- [ ] Không dùng hash tag toàn tenant/global khiến nhiều keys dồn một slot.
- [ ] Chỉ dùng hash tag same-slot cho nhóm keys thật sự cần atomic multi-key operations.
- [ ] Key cardinality đủ cao; có review trường hợp hot SKU/user và limits trên collection.
- [ ] Có TTL/expiration/invalidation owner, jitter đúng policy và negative cache khi phù hợp.
- [ ] Có giải pháp stampede/penetration/avalanche và DB fallback được giới hạn.
- [ ] Hot reads có L1/proxy query cache/read replicas nếu stale tolerance cho phép.
- [ ] Hot writes và inventory được bảo vệ bằng idempotency, authoritative DB/queue/transaction.
- [ ] Không coi proxy multi-key support là distributed atomicity.
- [ ] Tránh big keys, `HGETALL` hoặc `KEYS *` trên Production; migration dùng SCAN/UNLINK an toàn.
- [ ] Có Top Key Statistics/per-shard metrics và cảnh báo trước khi shards saturate.
- [ ] Các phép đo gồm p95/p99 application latency, Redis shard CPU, DB fallback và error rate.
- [ ] Có HA/master-replica, network/TLS, ACL, client reconnect và thử nghiệm failover.
- [ ] Redis cache không giữ bản duy nhất của dữ liệu giao dịch quan trọng nếu chưa có durability/DR phù hợp.
- [ ] RAM và Redis permissions tách biệt; app chỉ có quyền và key patterns cần thiết.
- [ ] Có runbook resharding, topology change, credential rotation và controlled cleanup.
- [ ] FinOps tính shards/replicas/edition/network/backup/logging và downstream DB cost.
- [ ] Có load test cả **uniform và skewed key distribution**, không chỉ benchmark throughput tổng.

## 23. Tài liệu Alibaba Cloud và Redis tham khảo

Ưu tiên kiểm tra tài liệu chính thức **Tair (Redis OSS-compatible)** theo đúng Region, edition, instance architecture và minor version đang dùng. Những giới hạn ở bài phản ánh tài liệu công bố đến **11/2026**, có thể được thay đổi khi nâng cấp:

- [Tair — Service architectures](https://www.alibabacloud.com/help/en/redis/product-overview/product-architecture) — standard/cluster, master/replica, read/write split (08/2026).
- [Tair — Cluster architecture](https://www.alibabacloud.com/help/en/redis/product-overview/cluster-master-replica-instances) — proxy/direct modes và cluster HA (08/2026).
- [Tair — Core terms](https://www.alibabacloud.com/help/en/redis/product-overview/terms) — 16.384 slots, số shards và node definitions.
- [Tair — Handle data skew](https://www.alibabacloud.com/help/en/redis/user-guide/deal-with-data-skew-issues) — nguyên nhân uneven memory/key counts và hash tags.
- [Tair — Query slot or node for a key](https://www.alibabacloud.com/help/en/redis/support/query-the-data-node-and-slot-of-a-key) — `CLUSTER KEYSLOT` và `INFO KEY` (08/2026).
- [Tair — Top Key Statistics](https://www.alibabacloud.com/help/en/redis/user-guide/use-the-real-time-key-statistics-feature) — hot/big key QPS/memory thresholds và history (08/2026).
- [Tair — Identify and handle large keys and hotkeys](https://www.alibabacloud.com/help/en/redis/user-guide/identify-and-handle-large-keys-and-hotkeys) — chẩn đoán, split keys, replica keys và tránh O(N).
- [DAS — Top Key Analysis](https://www.alibabacloud.com/help/en/das/user-guide/key-analysis) — thống kê hot/big keys theo Redis/Tair.
- [Tair — Proxy features](https://www.alibabacloud.com/help/en/redis/product-overview/features-of-proxy-nodes) — cross-slot commands, proxy query cache và stale responses (04/2026).
- [Tair — Direct connection mode](https://www.alibabacloud.com/help/en/redis/user-guide/use-a-private-endpoint-to-connect-to-an-apsaradb-for-redis-instance) — cluster-aware clients, routing, MOVED/ASK (02/2026).
- [Tair — Manage direct endpoints](https://www.alibabacloud.com/help/en/redis/user-guide/manage-direct-address/) — classic mode TLS/upgrade/zone limits (08/2026).
- [Tair — Cloud-native proxy/direct switching](https://www.alibabacloud.com/help/en/redis/support/why-am-i-unable-to-switch-between-the-proxy-mode-and-the-direct-connection-mode-when-i-use-cloud-disk-based-cluster-instances) — phải restore sang instance mới (03/2026).
- [Tair — Change architecture](https://www.alibabacloud.com/help/en/redis/user-guide/change-the-architecture-of-an-instance) — standard↔cluster migration limits (08/2026).
- [Tair — High CPU troubleshooting](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-high-cpu-utilization-on-an-apsaradb-for-redis-instance) — per-shard CPU và hotkeys (08/2026).
- [Tair — High traffic troubleshooting](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-high-traffic-usage-on-an-apsaradb-for-redis-instance) — key skew, slow SQL-equivalent commands và QPS throttling (2026).
- [Tair — High memory troubleshooting](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-the-high-memory-usage-of-an-apsaradb-for-redis-instance) — TTL, memory pressure và evictions (2026).
- [Tair — Common connection errors](https://www.alibabacloud.com/help/en/redis/support/common-errors-and-troubleshooting) — CROSSSLOT, READONLY, DNS/whitelist và TLS (2026).
- [Redis documentation — Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) — key hash slots, hashtags, MOVED/ASK và topology.
- [Redis documentation — Key eviction](https://redis.io/docs/latest/develop/reference/eviction/) — TTL và maxmemory policies.

**Ghi chú thực hành:** Tên Redis key, các endpoint, traffic profile, TTL, QPS và giá trị threshold trong bài chỉ dùng để minh họa; lệnh thay đổi dữ liệu phải chạy trên tài nguyên lab. Kết quả business vẫn do RDS/PolarDB hoặc hệ thống giao dịch có độ tin cậy phù hợp bảo đảm. **Thiết kế key tốt giúp phân bố tải, nhưng không tự loại bỏ hot key khi một thực thể được truy cập quá nhiều; phải kết hợp observability, cache hợp lý, rate limiting và thiết kế consistency.**



