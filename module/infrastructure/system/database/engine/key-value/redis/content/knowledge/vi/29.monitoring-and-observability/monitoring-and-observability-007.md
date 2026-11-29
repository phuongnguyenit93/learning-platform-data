# Xuất số liệu và xây dựng bảng giám sát Redis

Redis có thể trả lời `PING` trong khi API Java vẫn timeout, số lần cache miss tăng khiến database quá tải hoặc replica bắt đầu mất kết nối. Một dashboard chỉ hiển thị “Redis up” và lượng RAM sử dụng sẽ bỏ lỡ nhiều vấn đề quan trọng. Để vận hành Redis có bằng chứng, cần xây dựng hệ thống thu thập **metric đúng nguồn, đúng đơn vị, đúng instance, đúng thời điểm**, rồi trình bày, cảnh báo và đối chiếu với trải nghiệm ứng dụng.

Bài học thuộc chương **Quan sát vận hành**, trong mô-đun Redis về String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication, Redis Cluster, Java client và chẩn đoán hiệu năng. Chủ đề trực tiếp là **xuất số liệu và xây dựng bảng giám sát**: lấy `INFO` và những tín hiệu Redis cần thiết, chuyển sang metric có cấu trúc bằng exporter, lưu time series bằng Prometheus, tạo bảng giám sát Grafana và thiết kế cảnh báo hữu ích.

Ví dụ dùng Redis Open Source và Redis exporter cho Prometheus, nhưng cách suy nghĩ vẫn áp dụng nếu tổ chức dùng OpenTelemetry Collector, VictoriaMetrics hay hệ thống quan sát khác. **Không coi các metric Prometheus trong ví dụ là API cố định của Redis**: tên metric và nhãn phụ thuộc exporter, version, cờ cấu hình và môi trường triển khai.

> **Giới hạn thực hành:** Các lệnh Docker/Redis trong bài chỉ phục vụ lab cô lập. Không thay Redis ACL, cổng mạng, cấu hình persistence, `maxmemory` hay quy tắc alert production khi chưa có quyền và quy trình thay đổi. Không công khai endpoint `/metrics` ra Internet hoặc gửi secret, tên key chứa dữ liệu cá nhân vào labels.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Phân biệt metric, log, trace và nhận biết mỗi loại giúp quan sát Redis ở tầng nào.
2. Phân biệt metric dạng **counter, gauge, histogram, percentile** và dùng `rate`/`increase` đúng cách.
3. Thu thập `INFO server`, `clients`, `memory`, `stats`, `commandstats`, `latencystats`, `cpu`, `persistence`, `replication`, `keyspace`.
4. Hiểu đường đi Redis → Redis exporter → Prometheus → Grafana → cảnh báo → runbook.
5. Cấu hình một scrape target Redis exporter mẫu và xác minh exporter có thực sự đọc được Redis.
6. Thiết kế dashboard Redis theo health, throughput, memory, cache efficiency, latency, network, persistence và replication.
7. Hiểu tại sao `up=1` chưa đủ để kết luận Redis đích khỏe, và vì sao thiếu target không đồng nghĩa metric 0.
8. Tính command/s, cache hit ratio, eviction rate và memory ratio bằng công thức đúng.
9. Tránh dashboard sai sau restart, failover, Redis Cluster resharding hoặc thay đổi role.
10. Theo dõi end-to-end p95/p99 từ Java song song với thời gian thực thi command phía Redis.
11. Định nghĩa label ít cardinality, tránh theo từng key/user/request.
12. Thiết kế alert có severity, thời gian duy trì `for`, dấu hiệu liên quan và runbook.
13. Thực hành lab Redis và exporter, truy cập `/metrics`, tạo một số thao tác để quan sát metric thay đổi.
14. Kết hợp dữ liệu exporter với Redis Sentinel, Cluster, SLOWLOG, LATENCY và host telemetry để xử lý sự cố.

## 2. Monitoring và observability khác nhau ở đâu?

**Monitoring** hỏi những câu đã biết: Redis còn kết nối được không, bộ nhớ có vượt ngưỡng không, có tăng timeout không?

**Observability** giúp điều tra câu hỏi chưa biết trước: tại sao HTTP p99 tăng dù Redis command p99 thấp, vì sao chỉ một shard bị nóng, hay tại sao failover Redis đã hoàn thành nhưng Java vẫn không thể ghi?

Ba tín hiệu bổ sung lẫn nhau:

| Tín hiệu | Ví dụ | Hữu ích cho | Không tự trả lời |
| --- | --- | --- | --- |
| **Metrics** | `used_memory`, requests/s, retry rate | Xu hướng, ngưỡng, cảnh báo | Một request cụ thể sai ở đâu |
| **Logs** | Redis restart, Sentinel `+switch-master`, `SLOWLOG` | Bối cảnh sự kiện | Tỷ lệ lỗi thực tế trên hàng triệu request |
| **Traces** | HTTP → Java → Redis → database | Đường đi end-to-end | Toàn bộ hệ thống có đang gần giới hạn RAM |

Một hệ thống quan sát hiệu quả phải ghép ít nhất **Redis server**, **Java/client**, **host/network** và **topology**. Không dùng một bảng Grafana xanh làm bằng chứng rằng hệ thống không có lỗi consistency hay stale reads.

## 3. Kiến trúc thu thập số liệu

```mermaid
flowchart LR
    P["Redis primary"] -->|"INFO / commands"| EP["Exporter primary"]
    R["Redis replica"] -->|"INFO / commands"| ER["Exporter replica"]
    EP -->|"/metrics HTTP"| TS["Prometheus / TSDB"]
    ER -->|"/metrics HTTP"| TS
    J["Java app metrics"] --> TS
    H["Host/container metrics"] --> TS
    TS --> G["Grafana dashboard"]
    TS --> A["Alert rules"]
    A --> O["On-call / runbook"]
    P --> L["Redis logs / SLOWLOG"]
    J --> T["Traces / logs"]
```

### 3.1. Redis không mặc định là HTTP Prometheus exporter

Redis cung cấp giao thức lệnh và các lệnh như `INFO`, `PING`, `ROLE`. **Redis exporter** là tiến trình riêng kết nối Redis, truy vấn những nguồn được phép, chuyển số liệu sang định dạng Prometheus và phục vụ HTTP `/metrics`.

Prometheus scrape endpoint theo chu kỳ, lưu sample dưới dạng time series; Grafana truy vấn Prometheus để vẽ panel. Cảnh báo thường do Prometheus rules/Alertmanager hoặc nền tảng alert tương ứng thực thi.

### 3.2. Hệ thống quan sát cũng có thể hỏng

Có ít nhất ba trường hợp:

```text
Prometheus -> Exporter: OK, Exporter -> Redis: OK
  up = 1, redis_up = 1

Prometheus -> Exporter: OK, Exporter -> Redis: ERROR
  up = 1, redis_up = 0

Prometheus -> Exporter: ERROR
  up = 0, redis_up có thể không có sample mới
```

Tên `redis_up` thuộc cách đặt tên của một số exporter, không phải Redis `INFO` field. Nếu một Redis node **không xuất hiện trong discovery**, đôi khi không có cả `up=0`; phải đối chiếu với **inventory các node mong đợi**.

## 4. Chọn SLI/SLO trước khi làm dashboard

SLI là chỉ số đo chất lượng dịch vụ; SLO là mục tiêu đã chọn cho chỉ số đó.

Ví dụ mang tính minh họa cho một dịch vụ giỏ hàng dùng Redis:

- 99,9% thao tác Redis client quan trọng hoàn tất trong 20 ms theo đo lường **tại Java**.
- Tỷ lệ Redis command errors/timeouts trong khoảng giám sát thấp hơn giới hạn đã thống nhất.
- Primary và đủ replica phục vụ failover theo topology mong đợi.
- Cache hit ratio duy trì mức phù hợp workload, và database fallback không vượt khả năng hệ thống.

Không có một SLO mặc định áp dụng cho mọi Redis. Redis chạy trên loopback để cache String khác Redis Cluster phục vụ nhiều vùng hoặc Redis Streams có blocking consumers.

### 4.1. “Healthy” cần xét nhiều tầng

| Tầng | Câu hỏi | Metric/nguồn |
| --- | --- | --- |
| User/API | HTTP p95/p99, error có tăng không? | Java/Gateway |
| Redis client | Command RTT, timeout, retry? | Lettuce/Micrometer/OTel |
| Redis server | Command time, memory, clients? | INFO/LATENCY/SLOWLOG |
| Redis topology | Primary/replica/slot có đúng không? | INFO replication/Cluster/Sentinel |
| Host | CPU throttling, disk I/O, memory OOM? | Node/container exporter |
| Observability | Collector/exporter có mất dữ liệu không? | `up`, scrape errors, TSDB |

Nếu API p99 vi phạm SLO nhưng Redis `PING` vẫn xanh, người vận hành phải còn đủ thông tin để khoanh vùng vấn đề.

## 5. INFO: nguồn số liệu nguyên thủy

Trên Redis instance có quyền truy vấn:

```bash
redis-cli INFO server
redis-cli INFO clients
redis-cli INFO memory
redis-cli INFO stats
redis-cli INFO commandstats
redis-cli INFO latencystats
redis-cli INFO cpu
redis-cli INFO persistence
redis-cli INFO replication
redis-cli INFO keyspace
```

Các section và field thay đổi theo phiên bản/tính năng. `INFO latencystats` có ý nghĩa khi Redis version và cấu hình latency tracking hỗ trợ; không giả định mọi Redis 5.x/6.x đều có cùng metric.

### 5.1. Bảng mapping metric quan trọng

| INFO section | Redis field ví dụ | Mục đích |
| --- | --- | --- |
| `server` | `redis_version`, `uptime_in_seconds` | Phiên bản, restart |
| `clients` | `connected_clients`, `blocked_clients` | Connection, blocking |
| `memory` | `used_memory`, `used_memory_rss`, `maxmemory`, `lazyfree_pending_objects` | Memory/capacity |
| `stats` | `total_commands_processed`, `evicted_keys`, `expired_keys` | Workload/cache |
| `stats` | `keyspace_hits`, `keyspace_misses` | Cache lookup |
| `stats` | `total_net_input_bytes`, `total_net_output_bytes` | Network traffic |
| `commandstats` | `cmdstat_get:calls/usec/usec_per_call` | Chi phí từng command |
| `latencystats` | Các percentile theo command | Server command latency |
| `persistence` | `rdb_bgsave_in_progress`, trạng thái AOF | Durability/IO |
| `replication` | `role`, `master_repl_offset`, `master_link_status` | Replication/HA |
| `cpu` | `used_cpu_user`, `used_cpu_sys` | CPU tích lũy |
| `keyspace` | `db0:keys=...,expires=...,avg_ttl=...` | Phân bố key/TTL theo DB |

### 5.2. INFO chỉ là snapshot, không phải lịch sử

`INFO` trả trạng thái tại thời điểm truy vấn. Muốn biết sự thay đổi qua 24 giờ cần **scrape liên tục** vào time-series database. Nếu chỉ chạy `redis-cli INFO` khi có incident, có thể đã mất các dữ liệu xảy ra ngay trước sự cố.

Để điều tra nên lưu timestamp, instance ID, role, Redis version và trạng thái deployment cùng sample.

### 5.3. Một INFO node không đại diện toàn Cluster

Redis Cluster chia keyspace theo **16.384 slot**. `INFO memory` trên primary A không tổng hợp memory của B/C. `DBSIZE` trên A không đếm mọi key thuộc cluster. Muốn quan sát toàn Cluster phải scrape từng primary/replica và gán nhãn instance chính xác.

## 6. Counter, gauge và histogram

| Kiểu | Ví dụ | Nên dùng |
| --- | --- | --- |
| **Counter** | Tổng command, keyspace hits, evicted keys | `rate` hoặc `increase` |
| **Gauge** | Used memory, connected clients, blocked clients | Giá trị hiện tại, max/avg over time |
| **Histogram** | Phân bố command/client latency | Các buckets hoặc native histogram |
| **State/enum** | Role, link up/down, persistence status | 0/1 hoặc label trạng thái |

### 6.1. Counter sẽ reset

`total_commands_processed` tăng trong vòng đời process, có thể reset sau restart hoặc thao tác reset stats. Một ví dụ:

```text
t0: total_commands_processed = 10.000.000
t1: total_commands_processed = 10.015.000
delta trong 15 giây = 15.000
throughput ~1.000 commands/s
```

Nếu Redis restart giữa t0/t1, lấy hiệu thô có thể âm. Prometheus `rate`/`increase` giúp xử lý counter reset theo thuật toán của nó, nhưng **mất sample và đổi nhãn** vẫn có thể ảnh hưởng độ chính xác.

### 6.2. Gauge không được hiểu là counter

`used_memory` là lượng RAM tại thời điểm lấy mẫu. `rate(used_memory)` cho tốc độ thay đổi bytes/s, **không phải phần trăm RAM đang sử dụng**.

### 6.3. Percentile cần cách tổng hợp đúng

Lấy p99 Redis GET của ba node rồi tính trung bình sẽ **không ra p99 toàn cluster**. Cần histogram có thể gộp đúng, hoặc đo ở phía application/gateway với đủ dữ liệu và nhãn.

SLOWLOG duration, LATENCY monitor event và Java RTT đo **những tầng khác nhau**; không dùng trực tiếp một chỉ số thay cho chỉ số khác.

## 7. Inventory và nhãn: ai đang được giám sát?

Trước khi triển khai exporter, ghi lại:

```text
environment
service
redis_cluster / sentinel_master_name
node_id / stable instance identity
host / port / advertised address
Redis version
current role
shard/slot ownership
failure domain / availability zone
persistence mode
maxmemory & maxmemory-policy
primary-replica relationships
```

### 7.1. Nhãn tốt và nhãn gây hại

Nhãn tương đối ít giá trị và phù hợp:

```text
environment="prod"
service="checkout"
redis_cluster="checkout-redis"
redis_node="redis-a"
command="GET"
db="db0"
```

Nhãn nguy hiểm nếu gắn từng request:

```text
user_id="..."
session_id="..."
request_id="..."
redis_key="user:123456789:cart"
email="..."
full_url_with_token="..."
```

Một tổ hợp name+labels tạo một time series mới. Mỗi user/key thành label có thể tạo hàng triệu series, tốn RAM/CPU/đĩa của Prometheus và làm lộ metadata.

### 7.2. Role phải là trạng thái động

Sau Sentinel hoặc Cluster failover, primary A có thể thành replica và replica B thành primary. Nếu job Prometheus gắn nhãn tĩnh `role="primary"` cho A, dashboard sẽ trở nên sai.

Giữ `redis_node`/`instance` ổn định, lấy role từ Redis `INFO replication` hoặc cơ chế discovery phù hợp và làm rõ timestamp vai trò thay đổi.

## 8. Redis exporter: mô hình triển khai

Một dự án exporter cộng đồng phổ biến là `oliver006/redis_exporter`. Exporter có version và danh sách metric riêng, không thuộc Redis server mặc định.

Có thể triển khai:

- **Một exporter trên mỗi Redis instance:** cô lập lỗi, dễ gắn nhãn instance.
- **Multi-target exporter:** một endpoint phục vụ nhiều Redis targets theo cấu hình/relabeling của exporter, tiết kiệm process nhưng đòi discovery và phân quyền cẩn thận.
- **Collector trung gian:** tích hợp metrics vào nền tảng quan sát đang dùng.

### 8.1. Vì sao exporter phải có quyền tối thiểu?

Exporter thường đọc `INFO`, có thể dùng `PING`, `CLIENT LIST`, `SLOWLOG LEN`, `CONFIG GET` hoặc các lệnh khác tùy bản và tính năng bật. Không có một Redis ACL chung phù hợp mọi exporter.

- Kiểm tra lệnh thật exporter đang yêu cầu trên phiên bản được chọn.
- Tạo credential riêng, giới hạn ACL và đường network tới Redis.
- Không cấp quyền xóa key, failover hoặc đổi config chỉ vì cần metrics.
- Hạn chế ai đọc `/metrics`: tên node, DB size và metadata có thể nhạy cảm.
- Nếu bật module/key-level collectors, đo overhead và kiểm tra cardinality trước.

### 8.2. Một exporter không tự hiểu toàn topology

Nếu một exporter kết nối seed Redis Cluster, điều đó không tự bảo đảm mọi primary/replica đã được scrape. Muốn dashboard toàn Cluster cần **target inventory** và metric theo từng node hoặc collector thật sự hỗ trợ discovery toàn topology.

## 9. Lab Docker: một Redis và exporter

Đây là lab nhỏ, không có password/persistence production. Docker network chỉ dùng cho các container trong lab. Image Redis `7.4` là ví dụ phiên bản cố định; tag exporter `latest` chỉ phù hợp cho thử nghiệm nhanh, **production nên pin image digest/phiên bản đã kiểm thử**.

### Bước 1. Tạo network và Redis

```bash
docker network create redis-observe-lab

docker run -d --name redis-observe-node \
  --network redis-observe-lab \
  redis:7.4 redis-server --save "" --appendonly no
```

### Bước 2. Chạy exporter

```bash
docker run -d --name redis-observe-exporter \
  --network redis-observe-lab \
  -p 127.0.0.1:9121:9121 \
  -e REDIS_ADDR=redis://redis-observe-node:6379 \
  oliver006/redis_exporter:latest
```

- `REDIS_ADDR` là cách chỉ định Redis target được exporter này sử dụng trên nhiều phiên bản; xác nhận với tag thật nếu thay đổi.
- `-p 127.0.0.1:9121:9121` chỉ cho host truy cập exporter qua loopback.
- Không expose Redis client port ra Internet.
- Managed Redis/production cần TLS, ACL, credential và cấu hình exporter phù hợp.

### Bước 3. Đọc metrics

```bash
curl -fsS http://127.0.0.1:9121/metrics
```

Những tên thường gặp (minh họa; phải kiểm tra output thật):

```text
redis_up 1
redis_connected_clients 1
redis_memory_used_bytes ...
redis_commands_processed_total ...
redis_keyspace_hits_total ...
redis_keyspace_misses_total ...
```

### Bước 4. Đối chiếu nguồn INFO

```bash
docker exec redis-observe-node redis-cli INFO clients
docker exec redis-observe-node redis-cli INFO memory
docker exec redis-observe-node redis-cli INFO stats
docker logs --tail 50 redis-observe-exporter
```

Nếu exporter HTTP vẫn trả 200 nhưng `redis_up` bằng 0, kiểm tra network Docker, địa chỉ Redis target, ACL, Redis log và cấu hình exporter.

### Bước 5. Dọn lab

```bash
docker rm -f redis-observe-exporter redis-observe-node
docker network rm redis-observe-lab
```

Chỉ xóa các container/network **do bạn tạo cho lab**. Không chạy `FLUSHALL` trên môi trường khác.

## 10. Prometheus: scrape và phân biệt hai loại availability

Ví dụ cấu hình `prometheus.yml` khi Prometheus chạy **trên host lab**, exporter bind port 9121 loopback:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: redis-exporter
    scrape_interval: 15s
    static_configs:
      - targets:
          - "127.0.0.1:9121"
        labels:
          environment: lab
          service: redis-learning
          redis_node: redis-observe-node
```

Nếu Prometheus chạy trong container **khác**, `127.0.0.1` trỏ chính container đó. Cần dùng địa chỉ exporter có thể truy cập từ Prometheus, ví dụ `redis-observe-exporter:9121` trên cùng Docker network.

### 10.1. `up` khác `redis_up`

- `up{job="redis-exporter"}`: Prometheus HTTP scrape exporter thành công?
- `redis_up`: exporter có kết nối/truy vấn Redis đích được không?
- Exporter-specific metrics khác (nếu có) giúp xem last scrape error, scrape duration.

Có thể `up=1` nhưng `redis_up=0`. Dashboard chỉ dùng `up` sẽ đánh dấu Redis khỏe sai.

### 10.2. Thiếu target khác target down

Nếu một Redis node không nằm trong Prometheus service discovery, cả `up` và `redis_up` của node ấy có thể **không có series**. Hệ thống phải so target list với desired-state inventory; không tự hiểu “không thấy metric” là 0 hoặc “không có lỗi”.

### 10.3. Scrape interval có chi phí

15 giây chỉ là ví dụ. Scrape quá dày làm tăng exporter/Redis/TSDB overhead; quá thưa bỏ qua biến động ngắn và làm giá trị rate kém ổn định. Spike vài mili giây phải đo qua histogram/event latency/client telemetry phù hợp, không chờ INFO gauge 15 giây mới mong thấy đầy đủ.

## 11. PromQL: health và throughput

Tên metric dưới đây được viết theo các tên phổ biến của một số Redis exporter. **Không copy nguyên vào production nếu chưa xác minh `/metrics` và labels.**

### 11.1. Prometheus scrape exporter thành công?

```promql
up{job="redis-exporter"}
```

### 11.2. Exporter có đọc Redis được?

```promql
redis_up{job="redis-exporter"}
```

Hiển thị riêng từng `redis_node` hoặc `instance`. Một node Redis down trong Cluster không nên bị che bởi hai node còn sống khi dashboard chỉ hiện trung bình.

### 11.3. Commands/s theo node

Nếu exporter có `redis_commands_processed_total`:

```promql
rate(redis_commands_processed_total{job="redis-exporter"}[5m])
```

Đây là số Redis commands/s, **không phải số HTTP requests/s**. Một request Java có thể gọi nhiều Redis commands, và exporter cũng có thể gửi command để lấy số liệu.

### 11.4. Tổng theo service

```promql
sum by (service) (
  rate(redis_commands_processed_total{job="redis-exporter"}[5m])
)
```

Chỉ gộp đúng các node/service. Tổng command/s trên primary và replica có thể bao gồm những loại hoạt động khác nhau, không đồng nghĩa business write/s.

## 12. PromQL: tỷ lệ cache hit và eviction

### 12.1. Cache hit ratio theo cửa sổ

Với exporter có counters `redis_keyspace_hits_total` và `redis_keyspace_misses_total`:

```promql
increase(redis_keyspace_hits_total[5m])
/
clamp_min(
  increase(redis_keyspace_hits_total[5m])
  + increase(redis_keyspace_misses_total[5m]),
  1
)
```

Kết quả gần 0–1. Dashboard có thể nhân 100 để hiển thị %. Khi workload rất ít lookup, hit ratio không có nhiều ý nghĩa; nên vẽ thêm tổng lookup/s.

Redis keyspace hits/misses không đồng nghĩa Java local cache hit/miss hoặc HTTP CDN cache hit/miss.

### 12.2. Evicted keys/s

```promql
rate(redis_evicted_keys_total[5m])
```

Eviction có thể là hành vi bình thường khi Redis dùng `allkeys-lru` làm cache. Không cảnh báo critical chỉ vì thấy một key bị evict; đối chiếu memory pressure, hit ratio, backend load và SLO.

### 12.3. Expired khác evicted

- **Expired:** key hết TTL, thuộc lifecycle dữ liệu.
- **Evicted:** key bị loại vì chính sách `maxmemory`.
- **Deleted:** ứng dụng gọi `DEL`/`UNLINK` hoặc thao tác xóa khác.

Không cộng ba sự kiện rồi đặt tên “memory error”. TTL có thể hết đồng loạt gây cache stampede dù eviction bằng 0.

## 13. PromQL: memory và maxmemory

Ví dụ tên metric exporter thường gặp:

```promql
redis_memory_used_bytes
redis_memory_max_bytes
redis_memory_used_rss_bytes
```

### 13.1. Phần trăm theo giới hạn Redis

```promql
redis_memory_used_bytes
/
clamp_min(redis_memory_max_bytes, 1)
```

**Phải lọc `maxmemory=0`:** Redis `maxmemory 0` thường nghĩa không đặt giới hạn logic. Dùng phép chia với 1 lúc này chỉ để tránh lỗi số học, **không tạo ra tỷ lệ % hợp lệ**.

Một ví dụ lọc instance có maxmemory dương:

```promql
(
  redis_memory_used_bytes
  / clamp_min(redis_memory_max_bytes, 1)
)
and on(instance)
(redis_memory_max_bytes > 0)
```

Biểu thức match giả định các series có label `instance` thống nhất. Nếu môi trường gán thêm nhãn khác, kiểm tra cách vector matching thực tế.

### 13.2. Redis memory khác RSS host

- `used_memory`: Redis allocator accounting.
- `used_memory_rss`: resident memory tiến trình.
- `maxmemory`: logic Redis dùng cho eviction/rejection.
- Host/container RAM limit: giới hạn hệ điều hành hoặc cgroup.

Redis có thể cần headroom cho replica buffers, AOF/RDB fork/COW, allocator fragmentation và lazy freeing. Vì vậy không nên nâng `maxmemory` bằng đúng toàn bộ RAM host chỉ vì dashboard còn khoảng trống.

### 13.3. Dashboard memory tối thiểu

Vẽ cạnh nhau:

- Used memory, maxmemory.
- Used memory RSS và host/container memory limit.
- Eviction rate, expired rate.
- Keyspace hits/misses.
- Lazyfree pending objects.
- CPU, memory fragmentation và persistence activity.

Nhìn các tín hiệu cùng nhau mới phân biệt cache working set quá lớn với RSS cao do allocator hoặc background free chưa hoàn tất.

## 14. Thiết kế dashboard theo luồng điều tra

Một dashboard có thể có các hàng:

```text
Redis / Overview
  1. Availability & node inventory
  2. Application latency / errors
  3. Throughput / command mix
  4. Cache efficiency / eviction
  5. Memory & host headroom
  6. Clients & network
  7. Persistence & replication
  8. Redis Cluster / Sentinel
  9. Events, logs, links and runbooks
```

| Nhóm | Panel chính | Câu hỏi |
| --- | --- | --- |
| Health | Exporter up, Redis up, uptime/restart | Node nào không khả dụng? |
| Application | Java Redis p95/p99, HTTP error | Người dùng chịu ảnh hưởng gì? |
| Load | Commands/s, bytes/s, command distribution | Tải thay đổi ra sao? |
| Cache | Hit ratio, miss/s, evictions/s | Cache có đang phát huy tác dụng? |
| Memory | Used/max/RSS/fragmentation/lazyfree | Có nguy cơ OOM hoặc eviction? |
| CPU | Redis CPU, host throttling | Có thiếu CPU không? |
| Network | In/out, retransmits, client buffers | Có nghẽn truyền dữ liệu? |
| Persistence | RDB/AOF status, fork/COW | Có công việc nền tốn tài nguyên? |
| Replication | Role, link, offsets, full sync | Replica có khỏe không? |
| Cluster | Slots, owner, per-shard load | Có hot shard/failover không? |

**Dashboard không nên mở mặc định “All environments”** và trộn Redis dev với production. Bộ lọc nên gồm environment, service, logical cluster, node, time range và command khi phù hợp.

## 15. Latency: Redis server khác Java client

Một API Java chịu tổng thời gian gần đúng:

\[
T_{\mathrm{client}}
\approx
T_{\mathrm{queue}}
+T_{\mathrm{request\ network}}
+T_{\mathrm{server\ wait}}
+T_{\mathrm{server\ execute}}
+T_{\mathrm{response\ network}}
+T_{\mathrm{decode}}
\]

Redis `SLOWLOG` tập trung vào thời gian thực thi command phía server, ngưỡng tính **microsecond**. `LATENCY` event monitor có threshold **millisecond**; `LATENCY HISTOGRAM`/`INFO latencystats` giúp xem phân bố command phía server trên phiên bản hỗ trợ.

Java client RTT bao gồm các phần ngoài Redis command execution như network, queue, GC và response decode.

### 15.1. Panel latency nên có

- p95/p99 HTTP/API endpoint.
- p95/p99 Redis command **theo Java**.
- Server-side command histogram/latencystats nếu có.
- SLOWLOG entries và LATENCY events, kèm timestamp.
- Redis CPU, network RTT, Java GC/event-loop lag.
- Retry/timeout theo operation và node.

### 15.2. Ví dụ chênh lệch latency

```text
Redis GET server p99: 0,15 ms
Java Redis GET p99: 80 ms
HTTP p99: 120 ms
```

Cần kiểm tra queue/pipeline, network, response size, Java event-loop/GC hoặc topology redirect; không quy ngay thành “Redis GET chậm”.

### 15.3. SLOWLOG trống không chứng minh không có sự cố

```bash
redis-cli CONFIG GET slowlog-log-slower-than
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
redis-cli LATENCY DOCTOR
redis-cli INFO latencystats
```

SLOWLOG có threshold và buffer hữu hạn; không đo toàn bộ client RTT. Không bật `MONITOR` hoặc SLOWLOG threshold 0 liên tục trên Redis production bận nếu chưa đánh giá chi phí/bảo mật.

## 16. Clients, output buffer và network

```bash
redis-cli INFO clients
redis-cli CLIENT LIST
redis-cli INFO stats
```

Theo dõi:

- `connected_clients` và giới hạn connection.
- `blocked_clients` theo đúng workload.
- Connections bị từ chối và lỗi command.
- Input/output buffers, slow consumers.
- Network input/output bytes/s.
- Java connection acquire wait, pending commands, retries, timeouts.
- TLS/network RTT và host retransmission.

**`blocked_clients > 0` không luôn là lỗi**: `BLPOP` và `XREAD BLOCK` có chủ đích chờ dữ liệu. Cần biết consumer workload trước khi đặt cảnh báo.

Một triệu socket connection không chắc tăng throughput; tạo client/connection mới mỗi HTTP request có thể làm tăng churn và latency. Với Lettuce, phải thiết kế reuse/lifecycle và tránh block event-loop trong callback.

## 17. Persistence: RDB, AOF và fork

```bash
redis-cli INFO persistence
redis-cli INFO memory
redis-cli LATENCY LATEST
```

Một dashboard persistence nên quan sát:

- RDB background save đang chạy và kết quả lần lưu gần nhất.
- AOF có được bật không, rewrite/fsync có chậm hoặc báo lỗi không.
- Fork latency, copy-on-write (COW) memory và disk I/O.
- Used memory/RSS và p99 ứng dụng trong cùng cửa sổ thời gian.
- Đường backup/restore theo yêu cầu RPO/RTO của dịch vụ.

Không đặt alert AOF disabled cho **mọi** Redis: một instance cache có thể được thiết kế không persistence. Ngược lại, Redis lưu state quan trọng có lỗi RDB/AOF là rủi ro dù vẫn trả lời `PING`.

Fork/COW hoặc disk fsync chậm có thể gây spike không hiện thành một command chậm rõ trong SLOWLOG. Đối chiếu Redis `INFO persistence`, `LATENCY` events, host CPU/disk, memory RSS và p99 Java trước khi kết luận.

**Không tắt persistence production chỉ để cải thiện p99** khi chưa phân tích rủi ro mất dữ liệu.

## 18. Replication: theo dõi link, lag và backlog

Redis replication mặc định bất đồng bộ. `master_link_status:up` không tự chứng minh replica đã nhận và áp dụng tất cả ghi mới nhất.

### 18.1. Trên primary

```bash
redis-cli INFO replication
```

Các trường có thể có:

```text
role:master
connected_slaves:2
master_replid:...
master_repl_offset:...
repl_backlog_active:1
repl_backlog_size:...
repl_backlog_histlen:...
slave0:ip=...,port=...,state=online,offset=...,lag=...
```

Mẫu trên chỉ minh họa tên trường; không phải output đo thực tế.

### 18.2. Trên replica

```bash
redis-cli INFO replication
```

Theo dõi:

- `master_link_status` up/down.
- `master_sync_in_progress`.
- `master_last_io_seconds_ago`.
- Read/applied replication offsets theo Redis version.
- Replication ID/lịch sử để so offset đúng.
- Full sync và partial resync trong lúc reconnect.

### 18.3. Byte lag không phải time lag

Nếu primary và replica còn cùng lịch sử replication, chênh offset là tín hiệu về **byte replication stream cần bắt kịp**, không phải số key, transaction hay giây. Hai mẫu lấy ở hai thời điểm khác nhau có thể cho chênh lệch biến động; failover có thể thay replication ID.

Một phép ước lượng cửa sổ backlog:

\[
\mathrm{backlog\_window\_seconds}
\approx
\frac{\mathrm{backlog\_histlen\ bytes}}
{\mathrm{replication\_stream\ bytes/s}}
\]

Giá trị phụ thuộc write rate và backlog còn giữ, chỉ giúp đánh giá khả năng partial sync sau outage; **không phải cam kết phục hồi hoặc staleness SLA**.

Dashboard cần kết hợp link, replication offsets, backlog, sync state và data version nếu ứng dụng có metric.

## 19. Redis Cluster: theo dõi từng primary và slot

Redis Cluster phân phối keyspace vào **16.384 hash slot**. Mỗi primary sở hữu một tập slot; một Redis seed node không đại diện memory/QPS của cả Cluster.

```bash
redis-cli CLUSTER INFO
redis-cli CLUSTER NODES
redis-cli CLUSTER SLOTS
redis-cli CLUSTER SHARDS
```

`CLUSTER SHARDS` có từ Redis 7.0 trở lên.

| Panel | Mục tiêu |
| --- | --- |
| Cluster state / slot coverage | Biết Cluster có đủ slot phục vụ |
| `cluster_slots_assigned/ok/pfail/fail` | Nhận biết slot bất thường |
| Node IDs, role, owner/slot ranges | Phát hiện failover hoặc reshard |
| Memory và CPU từng primary | Tìm hot shard |
| Commands/s và p99 theo primary | Tìm tải lệch |
| Replica link/offset theo shard | Đánh giá HA và lag |
| MOVED/ASK/TRYAGAIN phía Java | Quan sát topology đổi |
| Network giữa các node | Xem reshard/full sync có gây tải |

### 19.1. Một ví dụ lỗi quan sát

```text
Primary A: used_memory 26 GiB, 80000 ops/s, gần giới hạn
Primary B: used_memory  6 GiB,  5000 ops/s, khỏe
Primary C: used_memory 10 GiB, 12000 ops/s, khỏe
```

Nếu chỉ scrape B, dashboard báo “Redis khỏe” dù A sắp hết RAM. Các số chỉ minh họa; luôn theo dõi **từng primary/replica và topology**.

### 19.2. Slot đều không chắc tải đều

Bốn primary cùng 4096 slot vẫn có thể dùng RAM và QPS rất khác nhau vì big keys/hot keys/hash tags. Reshard có thể dời một hot slot sang node khác, không tự chia một hot key ra nhiều node.

Giữ node identity ổn định, gán role và slot ownership **theo trạng thái động**. Không hard-code dải slot vào dashboard rồi dùng mãi sau reshard.

## 20. Redis Sentinel: giám sát khả năng failover

Sentinel quản lý HA cho Redis primary–replica không sharding. Một primary có thể còn khỏe nhưng tập Sentinel đã mất quorum/majority để tự động failover.

```bash
redis-cli -h sentinel-host -p 26379 SENTINEL master mymaster
redis-cli -h sentinel-host -p 26379 SENTINEL replicas mymaster
redis-cli -h sentinel-host -p 26379 SENTINEL sentinels mymaster
redis-cli -h sentinel-host -p 26379 SENTINEL CKQUORUM mymaster
redis-cli -h sentinel-host -p 26379 \
  SENTINEL get-master-addr-by-name mymaster
```

Những panel quan trọng:

- Sentinel process online và danh sách peers nó đã khám phá.
- Quorum/majority có đủ điều kiện failover không.
- Các event `+sdown`, `+odown`, leader election, `+switch-master`.
- Địa chỉ primary hiện được Sentinel công bố.
- Replica priority/link/offset và khả năng được chọn promote.
- Thời gian Java client reconnect và lỗi ứng dụng trở lại baseline.

**Sentinel quorum không phải số replica đã ACK từng lệnh ghi.** Đây là hai tầng độc lập.

### 20.1. Đặt annotation thời điểm chuyển vai trò

```text
T0      Primary A không phản hồi
T0+...  Sentinel SDOWN / ODOWN
T0+...  B được promote thành primary mới
T0+...  Java phát hiện endpoint B
T0+...  HTTP p99/errors trở lại baseline
```

Không kết thúc incident chỉ vì log có `+switch-master`. Recovery phía Redis có thể sớm hơn recovery phía application.

## 21. Java Lettuce và Micrometer: đo RTT client

Redis exporter không biết Java phải xếp hàng, retry, deserialize hoặc fallback DB bao lâu. Java cần metric end-to-end của Redis operation với nhãn hữu hạn.

Ví dụ Java 17 (cần khai báo dependency Lettuce và Micrometer):

```java
import io.lettuce.core.api.sync.RedisCommands;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class ObservedProfileRepository {
    private final RedisCommands<String, String> redis;
    private final Timer getTimer;

    public ObservedProfileRepository(
            RedisCommands<String, String> redis,
            MeterRegistry registry
    ) {
        this.redis = redis;
        this.getTimer = Timer.builder("app.redis.command.duration")
                .description("Client-observed Redis GET duration")
                .tag("command", "GET")
                .tag("component", "profile-cache")
                .publishPercentileHistogram()
                .register(registry);
    }

    public String getProfile(String userId) {
        String key = "cache:profile:" + userId;
        // Không tạo label chứa userId hoặc full Redis key.
        return getTimer.record(() -> redis.get(key));
    }
}
```

Timer này đo lời gọi Redis đồng bộ **từ góc nhìn Java**, không phải riêng Redis server execution. Không dùng API sync trên event loop của ứng dụng reactive.

### 21.1. PromQL trên histogram phía ứng dụng

Nếu Micrometer Prometheus registry xuất metric histogram `app_redis_command_duration_seconds_bucket`:

```promql
histogram_quantile(
  0.99,
  sum by (le, component) (
    rate(app_redis_command_duration_seconds_bucket[5m])
  )
)
```

Kết quả tính bằng **giây**; dashboard có thể hiển thị ms sau quy đổi. Tên metric thực tế và buckets phụ thuộc registry, cấu hình histogram và version. Cần kiểm tra endpoint metric mà ứng dụng đang xuất thay vì giả định mọi metric tự có sẵn.

### 21.2. Tách cache hit, miss và lỗi

- **Hit:** Redis GET trả value.
- **Miss:** Redis GET trả null; đây có thể là thành công về kỹ thuật.
- **Timeout:** Command không trả kịp.
- **Connection error:** Không kết nối được Redis.
- **Deserialize error:** Value/schema không giải mã được.
- **Fallback error:** DB/API nguồn không đáp ứng.

Không biến cache miss hợp lệ thành Redis error rate. Kết hợp lookup miss với DB query latency để giải thích API p99.

Nên gắn label `command`, `component`, `outcome` với tập giá trị hữu hạn; không gắn `user_id`, `request_id`, `session_id`, key name hoặc exception text.

## 22. SLOWLOG, LATENCY và log bổ sung metric

```bash
redis-cli SLOWLOG GET 10
redis-cli SLOWLOG LEN
redis-cli LATENCY LATEST
redis-cli LATENCY HISTORY command
redis-cli LATENCY DOCTOR
redis-cli LATENCY HISTOGRAM
redis-cli INFO latencystats
```

- `SLOWLOG` ghi command chạy chậm theo threshold **microsecond**.
- `LATENCY` event monitor ghi spike theo threshold **millisecond**.
- `LATENCY HISTOGRAM` và `INFO latencystats` cho thống kê command nếu phiên bản/cấu hình hỗ trợ.
- Redis log cho sự kiện restart, persistence, replication, failover.
- Java trace cho HTTP → Redis → DB và các nút thắt sau cache miss.

### 22.1. SLOWLOG trống không có nghĩa request nhanh

SLOWLOG không tính toàn bộ network/client queue; có threshold và buffer hữu hạn. Java GET 100 ms trong khi Redis GET server p99 0,1 ms có thể xuất phát từ network, pool, GC, event-loop hoặc TLS.

Không bật `MONITOR` hoặc `SLOWLOG 0` thường trực trên production bận khi chưa đo overhead, quyền và rủi ro lộ thông tin.

## 23. Alert rules: từ metric thành hành động

Một alert tốt cần mô tả condition, severity, ảnh hưởng, thời gian duy trì, dashboard và runbook.

Các quy tắc YAML Prometheus sau **chỉ minh họa**, phải xác minh metric names và labels qua endpoint exporter thật:

```yaml
groups:
  - name: redis-observability
    rules:
      - alert: RedisExporterDown
        expr: up{job="redis-exporter"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Không scrape được Redis exporter"
          description: "Kiểm tra exporter, network và Prometheus."

      - alert: RedisTargetUnavailable
        expr: redis_up{job="redis-exporter"} == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Exporter không kết nối được Redis"
          description: "Kiểm tra Redis, ACL và endpoint."

      - alert: RedisHighMemory
        expr: |
          (
            redis_memory_used_bytes
            / clamp_min(redis_memory_max_bytes, 1)
          > 0.85)
          and on(instance)
          (redis_memory_max_bytes > 0)
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Redis dùng trên 85% maxmemory"
          description: "Kiểm tra RSS, evictions và headroom."

      - alert: RedisUnexpectedEvictions
        expr: rate(redis_evicted_keys_total[5m]) > 5
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Redis eviction tăng liên tục"
          description: "Đối chiếu policy, hit ratio và app SLO."
```

Ngưỡng **85%** và **5 evictions/s** là ví dụ, không phải cấu hình universal. Với Redis cache LRU, eviction có thể bình thường; với Redis state quan trọng, yêu cầu nghiêm ngặt hơn.

### 23.1. Điều kiện duy trì `for`

- Lỗi availability critical thường cần thời gian phát hiện ngắn theo RTO.
- Memory/eviction spike ngắn có thể cần cửa sổ dài để giảm noise.
- Thiếu exporter là suy giảm observability; cần báo riêng lỗi Redis.
- Node bị mất khỏi discovery cần kiểm tra số target kỳ vọng; không tự biến nó thành `redis_up=0`.

### 23.2. Tránh alert storm

Một outage toàn vùng có thể làm nhiều exporter/Redis node cùng báo lỗi. Dùng labels service/cluster/zone và cơ chế grouping/silencing hợp lý, nhưng không bỏ mất tín hiệu một primary cụ thể đang down.

## 24. Xây Grafana dashboard theo lớp

Một quy trình thực hành tổng quát:

1. Thêm Prometheus data source có quyền truy cập phù hợp.
2. Tạo dashboard theo environment/service.
3. Thêm biến lọc Redis node, cluster, time range.
4. Thêm panel Health từ `up`/`redis_up`.
5. Thêm panel Throughput từ `rate(redis_commands_processed_total[5m])`.
6. Thêm panel Memory `redis_memory_used_bytes` và `redis_memory_max_bytes`, xử lý maxmemory 0.
7. Thêm panel Cache hit ratio, misses/s, evictions/s và DB fallback.
8. Thêm panel Java RTT p95/p99 và server command latency khi có metric.
9. Thêm panel Persistence, Replication và Cluster/Sentinel cho topology tương ứng.
10. Thêm annotations deploy/failover/reshard cùng link logs, traces và runbooks.
11. Đặt đơn vị và legends rõ; nghiệm thu với Redis target up/down và missing target.

### 24.1. Ví dụ định nghĩa panel

| Thuộc tính | Gợi ý |
| --- | --- |
| Tiêu đề | Redis memory used / maxmemory |
| Data source | Prometheus |
| Query | `redis_memory_used_bytes`, `redis_memory_max_bytes` |
| Unit | Bytes (GiB khi cần) |
| Series | Tách theo instance/Redis node |
| Warning | Theo headroom thực, không mặc định 85% cho mọi service |
| Context | maxmemory-policy, role, environment |
| Link | Redis memory incident runbook |

Không cộng memory của nhiều primary rồi so với maxmemory của **một** primary. Tổng capacity cần tổng giới hạn tương ứng, đồng thời vẫn giữ panel per-node để không che shard nóng.

## 25. Bảo mật exporter và giới hạn dữ liệu nhạy cảm

Metric không chỉ là số vô hại: tên service, địa chỉ internal node, lượng request, key namespace hoặc metadata người dùng có thể tiết lộ thông tin vận hành.

Biện pháp thiết kế:

1. Không public HTTP `/metrics` lên Internet; chỉ cho Prometheus/collector kết nối.
2. Dùng Redis ACL identity riêng với quyền quan sát **tối thiểu** theo những lệnh exporter thực sự sử dụng.
3. Dùng TLS khi topology yêu cầu và không truyền secret qua URL/label/log.
4. Lưu Redis/exporter credentials trong secret manager hoặc cơ chế bảo mật tương đương.
5. Không export tên key, user, email, session hay request ID vào label.
6. Kiểm tra log exporter/Prometheus/Grafana để tránh ghi password hoặc connection URI chứa secret.
7. Giới hạn ai được xem/sửa dashboard, alert rule và datasource.
8. Bảo vệ quyền chạy `SLOWLOG GET`/`CLIENT LIST`, vì chúng có thể tiết lộ metadata nhạy cảm.
9. Cân nhắc rủi ro metadata của những metric tùy chọn theo module/tenant.
10. Theo dõi phiên bản Redis exporter và bản vá bảo mật như mọi thành phần production khác.

### 25.1. Exporter không nên scan toàn keyspace mặc định

Tính năng thu metric theo từng key hoặc script tùy chỉnh có thể:

- Gây tăng CPU Redis do `SCAN`/đọc value.
- Tạo cardinality hàng triệu series.
- Rò rỉ tên key/tenant.
- Khiến exporter scrape quá lâu và trễ mọi panel.

Ưu tiên metric **mức instance, command, database và shard**. Nếu thật sự cần theo nhóm dữ liệu, chọn **một số namespace đã được duyệt** và đo overhead.

## 26. Scrape interval, retention và chi phí của pipeline

Ba biến số quan trọng:

- **Scrape interval:** thời gian giữa các lần lấy sample.
- **Retention:** thời gian lưu time series.
- **Cardinality:** số tổ hợp metric name + labels.

Một Redis exporter có thể nhẹ ở 1 node nhưng rất tốn kém khi nhân lên hàng trăm node cùng nhiều buckets histogram, module metrics và label động.

### 26.1. Không có interval tốt nhất cho mọi chỉ số

- Health/availability: nên đủ nhanh để phát hiện lỗi theo RTO đã định.
- Memory/clients: nhiều workload chỉ cần khoảng 10–30 giây hoặc tùy điều kiện.
- Configuration/version: biến động ít, không cần lấy mẫu dày.
- Latency spike vài mili giây: INFO gauge scrape thưa không giữ được; dùng histogram/event monitor/client telemetry.
- Audit/failover: cần logs hoặc event stream có timestamp, không chỉ sampling.

Các khoảng thời gian trên chỉ là ví dụ định hướng. Dùng scrape duration thực tế và khả năng TSDB để chọn.

### 26.2. Scrape có thể ảnh hưởng Redis

Exporter gửi commands, phân tích response và xuất HTTP text; tổng chi phí không bằng 0. Theo dõi:

- Scrape duration và lỗi HTTP/exporter.
- Redis commands/s do exporter tạo.
- CPU/RAM của exporter.
- Prometheus TSDB ingest/storage.
- Số label/series và high-cardinality growth.
- Network bytes và thời gian scrape bị timeout.

Không giảm interval xuống 1 giây trên mọi node chỉ vì muốn biểu đồ “mượt”.

### 26.3. Đồng bộ thời gian và dữ liệu thiếu

Cần đồng bộ đồng hồ Java host, Redis host, exporter, Prometheus, logs và traces. Nếu chúng lệch phút, sự kiện failover và p99 tăng có thể bị gán sai thứ tự.

Không tự điền mọi missing series bằng giá trị 0. **Không có sample** khác **gauge bằng 0**, cũng khác **target down** và **metric không được hỗ trợ trên version Redis hiện tại**.

## 27. Case study: cache eviction làm HTTP p99 tăng

Giả sử hệ thống giỏ hàng có số liệu minh họa:

```text
redis_up:                 1
used_memory/maxmemory:   94%
evictions/s:             từ 2 lên 170
Redis GET server p99:    0,2 ms
Java Redis GET p99:      3 ms
Cache hit ratio:         từ 0,97 xuống 0,76
HTTP /cart p99:         từ 70 ms lên 650 ms
Database pool:          gần giới hạn
```

### 27.1. Phân tích bằng chứng

Redis vẫn trả GET rất nhanh và exporter báo khỏe. Nhưng Redis thiếu memory cho working set, evict nhiều key; ứng dụng thường xuyên cache miss và phải truy vấn database.

Chuỗi bằng chứng:

```text
memory pressure
  -> evictions tăng
  -> keyspace misses tăng
  -> database fallback tăng
  -> HTTP p99 tăng
```

Chỉ tối ưu `GET` hoặc tăng CPU Redis không nhất thiết cải thiện HTTP.

### 27.2. Hành động có kiểm soát

- Kiểm tra `maxmemory`, eviction policy và headroom host.
- Tìm big/hot keys, TTL và lượng dữ liệu cần giữ thật sự.
- Giảm kích thước payload cache, kiểm soát thời gian sống và key cardinality.
- Dùng TTL jitter hoặc single-flight để tránh rebuild đồng loạt.
- Tăng RAM/reshard khi workload có thể hưởng lợi, bảo đảm replica/persistence headroom.
- Đo lại hit ratio, eviction, DB load, Java/HTTP p99.

**Không** tăng maxmemory bằng đúng toàn bộ RAM của host rồi coi đã có capacity, vì còn replication buffers, allocator và COW.

## 28. Case study: Redis failover xong, Java vẫn timeout

Một Redis Cluster đã promote replica, Redis dashboard báo `cluster_state:ok`, nhưng Java API vẫn báo connection error hoặc `MOVED` liên tục.

### 28.1. Những nguồn cần kiểm tra

- Redis Cluster logs và mốc failover.
- `CLUSTER NODES`/`CLUSTER SHARDS`, primary mới và slot owner.
- Redis `redis_up` và role của node mới.
- Client Java topology refresh, reconnect, `MOVED`/`ASK` count, timeouts.
- Địa chỉ Redis announce có truy cập được từ mạng Java không.
- DNS/TLS/ACL, container network policy.
- Replica resync và tài nguyên sau promotion.
- API requests/s, p95/p99 và error rate.

### 28.2. Phân biệt hai RTO

**Redis-side RTO** là thời gian hệ thống có primary mới sẵn sàng theo topology. **Application-side RTO** là thời gian Java client đã kết nối đúng, request thật thành công và error/latency trở lại giới hạn.

Nếu chỉ đọc `cluster_state:ok`, dashboard không đủ chứng minh người dùng đã phục hồi. Cần annotation cả hai mốc và kiểm tra dữ liệu/consistency.

## 29. Runbook: điều tra khi API báo Redis chậm

```mermaid
flowchart TD
    Start["API p99 hoặc timeout tăng"] --> Impact["Xem Java/HTTP impact và thời điểm"]
    Impact --> Health{"Exporter up và Redis up?"}
    Health -->|"Không"| Conn["Kiểm tra process, ACL, DNS, network, role"]
    Health -->|"Có"| Server["Xem INFO memory/clients, commands, latency"]
    Server --> Cause{"Big key, eviction, hot shard?"}
    Cause -->|"Có"| Data["Điều tra key size, TTL, cache policy, query"]
    Cause -->|"Không"| Infra["Xem Java GC/queue, network, RDB/AOF, replication"]
    Conn --> Evidence["Ghép logs, traces và metrics"]
    Data --> Evidence
    Infra --> Evidence
    Evidence --> Change["Thay đổi một yếu tố với điều kiện dừng"]
    Change --> Verify["Đo lại p99, errors, CPU, memory, correctness"]
```

### 29.1. Quy trình thực tế

1. Xác định service/API, environment, node và khoảng thời gian bị ảnh hưởng.
2. Kiểm tra có thiếu metric không, phân biệt exporter down với Redis down.
3. Xem Redis role, Cluster/Sentinel và mọi thay đổi topology gần đây.
4. So server latency với Java RTT cùng command và timestamp.
5. Xem throughput, keyspace misses/evictions, memory và CPU/host throttling.
6. Xem RDB/AOF/fork, replica full sync và network khi có spike.
7. Dùng SLOWLOG/LATENCY hoặc trace theo quyền và mức tải được phép.
8. Đưa ra giả thuyết có thể xác minh, thay một yếu tố ở staging hoặc theo change plan.
9. Đo lại p99, throughput, error, RSS/eviction và tính đúng đắn dữ liệu.
10. Ghi incident timeline, root cause, rollback và hành động phòng ngừa.

Không kết luận nguyên nhân chỉ từ hai đồ thị trùng thời gian; cần kiểm tra các giải thích thay thế và bằng chứng phù hợp.

## 30. Những sai lầm thiết kế dashboard phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ dùng exporter `up` | Redis down bị che | Thêm `redis_up` và app metrics |
| Chỉ scrape seed Redis Cluster | Không phát hiện hot shard | Scrape từng primary/replica |
| Gắn nhãn role tĩnh | Sai sau failover | Role động và annotation |
| Tính memory % khi `maxmemory=0` | Phần trăm vô nghĩa | Dùng giới hạn có ý nghĩa |
| `rate` trên memory gauge để hiển thị RAM | Sai đơn vị | Giá trị trực tiếp |
| Trung bình các p99 | Sai percentile tổng | Histogram có thể gộp |
| Không xét counter reset | Rate âm/spike ảo | `rate`, `increase` |
| Label từng key/user | Cardinality và rò rỉ metadata | Labels hữu hạn |
| Không có metric Java | Thiếu end-to-end impact | Client Timer/tracing |
| SLOWLOG trống nên Redis khỏe | Bỏ qua queue/network | LATENCY, INFO và client metrics |
| Alert mọi eviction | Nhiễu cho cache LRU | Baseline và DB fallback |
| Alert AOF disabled cho mọi instance | Sai với cache không persistence | Service-specific config |
| Không kiểm tra target missing | Node biến mất khỏi monitoring | Desired-state inventory |
| Không ghi đơn vị | Nhầm µs, ms, seconds, bytes | Dashboard units rõ |
| Không có runbook | On-call xử lý chậm | Gắn alert/dashboard links |
| Chạy MONITOR thường trực | Overhead và nguy cơ lộ data | Công cụ có kiểm soát |

## 31. Câu hỏi tự kiểm tra có đáp án

**Câu 1.** `up=1` nhưng `redis_up=0` cho biết điều gì?

**Đáp án:** Exporter HTTP được Prometheus scrape nhưng exporter không đọc được Redis target; kiểm tra ACL, network, endpoint hoặc Redis service.

**Câu 2.** Cluster cần sáu node nhưng có năm series `redis_up=1`. Có thể tuyên bố 100% khỏe?

**Đáp án:** Không. Node còn lại có thể bị mất khỏi discovery. Cần so inventory và target list.

**Câu 3.** `total_commands_processed` là counter hay gauge?

**Đáp án:** Counter; dùng `rate`/`increase` và xét reset.

**Câu 4.** `used_memory` là gauge. `rate(used_memory)` là phần trăm RAM đã dùng?

**Đáp án:** Không. Rate là tốc độ thay đổi bytes/s, không phải tỷ lệ.

**Câu 5.** Khi `maxmemory=0`, có được tính used/max để hiển thị %?

**Đáp án:** Không. Không có maxmemory hữu hạn; phải dùng giới hạn host/container hoặc mục tiêu khác.

**Câu 6.** Vì sao không lấy trung bình p99 của ba primary?

**Đáp án:** Percentile không cộng/trung bình được như giá trị số học; cần histogram hoặc đo ở tầng tập trung.

**Câu 7.** Redis GET server p99 thấp nhưng HTTP p99 cao. Có thể do đâu?

**Đáp án:** Network, Java GC/queues, client reconnect, cache miss dẫn đến DB fallback hoặc bottleneck service khác.

**Câu 8.** Eviction tăng có luôn là sự cố?

**Đáp án:** Không. Cache dùng LRU có thể eviction bình thường; cần xem hit ratio, DB load và app SLO.

**Câu 9.** Role exporter tĩnh `primary` có thể sai sau failover?

**Đáp án:** Có. Role Redis thay đổi động, không nên hard-code.

**Câu 10.** Có nên dùng key name hoặc user ID làm Prometheus label cho mọi GET?

**Đáp án:** Không. Cardinality và rủi ro dữ liệu tăng mạnh.

**Câu 11.** Redis SLOWLOG trống, có chứng minh client không bị chậm không?

**Đáp án:** Không. SLOWLOG chỉ đo server command execution vượt threshold và không đo toàn bộ network/client path.

**Câu 12.** Một replica `master_link_status:up` có đảm bảo đã nhận mọi ghi không?

**Đáp án:** Không. Replication bất đồng bộ, cần xem tiến độ và yêu cầu consistency.

**Câu 13.** AOF disabled luôn là lỗi?

**Đáp án:** Không. Cache không persistence có thể là thiết kế chủ đích; Redis lưu state quan trọng cần yêu cầu khác.

**Câu 14.** `for: 10m` có báo ngay khi lỗi xuất hiện trong một phút không?

**Đáp án:** Không. Điều kiện cần duy trì đủ lâu theo rule evaluation trước khi firing.

**Câu 15.** Chỉ thấy một Redis seed node khỏe đã đủ cho Cluster chưa?

**Đáp án:** Chưa. Phải theo dõi node/shard và slot coverage.

**Câu 16.** Redis failover thành công nhưng Java API còn lỗi. Nên kiểm tra gì?

**Đáp án:** Client topology refresh/reconnect, announce addresses, DNS/TLS/ACL, latency và API error rate.

## 32. Checklist nghiệm thu dashboard production

1. Có inventory/expected node count theo service, environment và cluster.
2. Scrape tất cả primary, replica, Sentinel/Cluster components cần thiết.
3. Phân biệt `up`, `redis_up` và missing target.
4. Tên metric và labels khớp exporter/version đang dùng.
5. ACL exporter tối thiểu, HTTP metrics không public, secrets an toàn.
6. Không xuất key/user/token/session/request ID làm label.
7. Counter/gauge/histogram được dùng đúng phép toán.
8. Counter reset và missing samples được xử lý.
9. `maxmemory=0` không làm memory ratio sai.
10. Units: bytes, ops/s, seconds, ms/µs, % rõ ràng.
11. Có health/role/uptime/restart theo node.
12. Có memory, RSS, eviction, TTL/expired, lazyfree.
13. Có throughput/command mix và network.
14. Có Java RTT/HTTP SLO, errors, retries và DB fallback.
15. Có server latency metrics/SLOWLOG/LATENCY phù hợp.
16. Có client connections, blocked clients và output buffers.
17. Có RDB/AOF/fork/COW theo yêu cầu durability của service.
18. Có replication link/offset/sync status/backlog.
19. Có Cluster slot coverage và per-shard memory/QPS.
20. Có Sentinel quorum/election/switch-master khi dùng Sentinel.
21. Có alert severity/`for`/owner/runbook/dashboard link.
22. Đã test exporter down, Redis down, target missing và restart.
23. Có annotation deploy, failover, reshard, config change.
24. Scrape overhead/cardinality/TSDB retention đã được đo.
25. Sau incident hoặc tuning, có so p99, errors và correctness.
26. Dashboard được phân quyền và có người chịu trách nhiệm cập nhật.

## 33. Ghi nhớ

- **`INFO` cho số liệu nguyên thủy, không tự giữ lịch sử.** Cần exporter/collector và time-series database.
- **`up` khác `redis_up`**; exporter scrape được không đảm bảo Redis target khỏe.
- **Missing target khác metric bằng 0**; phải kiểm tra inventory mong đợi.
- **Counter dùng `rate`/`increase`, gauge dùng giá trị hiện tại.**
- **`maxmemory=0` không cho phép tính phần trăm used/maxmemory như một giới hạn hợp lệ.**
- **Không lấy trung bình p99 giữa các node** để giả định p99 toàn Cluster.
- **Role, slot owner và topology thay đổi sau failover/reshard.** Metric phải theo từng node/primary/replica.
- **Eviction/miss làm tăng DB fallback và HTTP p99 dù Redis GET vẫn nhanh.**
- **SLOWLOG/LATENCY không thay Java telemetry**: client RTT còn queue/network/GC/deserialize.
- **Không gắn key/user/request ID vào metric labels**, tránh high cardinality và lộ thông tin.
- **Alert cần hành động và runbook**, không chỉ một con số vượt ngưỡng.
- **Giám sát cũng có thể hỏng**; cần theo dõi scrape và coverage.
- **Mục tiêu cuối là SLO ứng dụng**, không phải giữ mọi ô Grafana màu xanh.

Xuất số liệu và xây dựng bảng giám sát Redis tốt nghĩa là có chuỗi bằng chứng từ **Redis node, hiệu năng command, memory, replication và topology** tới **Java client, API và trải nghiệm người dùng**, đủ để phát hiện sớm, chẩn đoán chính xác, xử lý có kiểm soát và chứng minh sự cố đã được khắc phục.

### Tài liệu tham khảo

- [Redis INFO](https://redis.io/docs/latest/commands/info/)
- [Redis latency diagnosis](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/)
- [Redis SLOWLOG](https://redis.io/docs/latest/commands/slowlog/)
- [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)
- [Redis exporter, dự án cộng đồng](https://github.com/oliver006/redis_exporter)
- [Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Grafana dashboards](https://grafana.com/docs/grafana/latest/dashboards/)





