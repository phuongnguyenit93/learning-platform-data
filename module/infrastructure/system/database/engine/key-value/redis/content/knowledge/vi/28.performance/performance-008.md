# Tác động của lưu bền, fork, fsync và sao chép dữ liệu đến hiệu năng Redis

> **Chương:** Hiệu năng  
> **Dịch vụ:** `DATABASE_ENGINE_KEY_VALUE_REDIS`  
> **Phạm vi:** Redis Open Source, các kiểu dữ liệu String/Hash/Set/Sorted Set/Streams, TTL, cache, replication, clustering, persistence và Java Jedis. Chủ đề nhấn mạnh nguồn tăng độ trễ do RDB/AOF, `fork()`, copy-on-write, `fsync`, full/partial replication và thao tác di chuyển dữ liệu. Các lệnh thay đổi trạng thái trong bài chỉ dành cho lab cô lập hoặc môi trường được vận hành phê duyệt.

Redis xử lý dữ liệu chủ yếu trong RAM nên thường có độ trễ thấp, nhưng hiệu năng thực tế không chỉ phụ thuộc độ phức tạp lệnh. Cứ tới lịch tạo RDB, p99 latency của một dịch vụ Java có thể tăng dù `GET` vẫn là thao tác O(1). Khi AOF fsync bị chậm, đường ghi có thể gặp contention ở ổ đĩa. Khi replica mất liên kết đủ lâu, Redis phải chuyển cả dataset trong một **full synchronization**, tiêu thụ mạng, CPU và bộ nhớ. Nếu Redis Cluster đang reshard, từng key còn phải được chuyển giữa primary nodes.

Những hoạt động đó đều có mục đích chính đáng: **durability, availability hoặc mở rộng quy mô**, nhưng mỗi hoạt động phải trả bằng tài nguyên thật. Một thiết kế tốt phải đồng thời bảo vệ **SLO hiệu năng**, **RPO về lượng dữ liệu có thể mất** và **RTO về thời gian khôi phục**, thay vì tắt cơ chế lưu bền để đạt kết quả benchmark đẹp.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt tác động latency của `SAVE`, `BGSAVE`, `BGREWRITEAOF` và AOF append.
2. Giải thích fork pause và copy-on-write (COW) khi parent vẫn xử lý client.
3. Hiểu `write(2)` khác `fsync/fdatasync`, và ý nghĩa `appendfsync always/everysec/no`.
4. Đánh giá hiệu năng AOF rewrite và các tệp base/incremental của Redis 7+.
5. Nhận diện xung đột I/O giữa persistence, backup và workload.
6. Hiểu partial/full replication, `PSYNC`, backlog và diskless replication.
7. Phân biệt sao chép key, di chuyển slot và replication.
8. Dùng `INFO`, `LATENCY`, `SLOWLOG` và chỉ số hệ điều hành để chẩn đoán.
9. Tách network RTT, Jedis pool wait, Java GC và server delay.
10. Thiết kế benchmark so sánh công bằng với percentile latency và RPO.
11. Dự toán memory headroom cho fork/COW, container và Redis Cluster.
12. Xử lý write timeout với idempotency, không retry gây side effect trùng.
13. Xây dựng runbook theo nguyên nhân thay vì đổi config mù quáng.

## 2. Bản đồ những nguồn chi phí

```mermaid
flowchart TD
  A["Java client: SET/GET/XADD"] --> B["Redis main event loop"]
  B --> C["Xử lý trong RAM"]
  B --> D["AOF append/fsync"]
  B --> E["Fork để BGSAVE/BGREWRITEAOF"]
  B --> F["Replication stream"]
  E --> G["Child ghi RDB/AOF base"]
  E --> H["Copy-on-write: RAM, CPU"]
  F --> I["Replica partial/full sync"]
  I --> J["Network, disk, buffers"]
  G --> K["Disk I/O"]
  D --> K
  K --> L["Latency / throughput / timeouts"]
  H --> L
  J --> L
```

| Hoạt động | Có chặn main process? | Chi phí cần đo |
| --- | --- | --- |
| `SAVE` | **Có**, trong thời gian ghi RDB | Toàn bộ command latency và downtime |
| `BGSAVE` | Fork có thể gây pause; child ghi ở nền | `latest_fork_usec`, COW, disk I/O |
| `BGREWRITEAOF` | Fork có thể gây pause; child rewrite ở nền | Fork/COW, file I/O, buffer |
| AOF `appendfsync always` | Fsync theo write batch; có thể tăng write latency | Disk sync time, p99, QPS |
| AOF `everysec` | Thường fsync nền, nhưng `write(2)` vẫn có thể block | `aof_delayed_fsync`, disk await |
| Replication partial | Không tạo full dataset copy | Network, replica lag, backlog |
| Replication full | Có thể fork/tạo/truyền RDB rồi load | RAM/COW, network, replica CPU/disk |
| Redis Cluster reshard | Di chuyển keys/slots | `MOVED`/`ASK`, retries, bandwidth |

Một p99 spike có thể đến từ **nhiều nguồn đồng thời**; đừng mặc định fork và fsync là cùng một hiện tượng.

## 3. Vì sao Redis trong RAM vẫn chịu disk latency?

Redis xử lý logic dữ liệu trong RAM, nhưng khi cần bền vững, hệ thống ghi xuống file RDB hoặc AOF. Ghi file dùng OS page cache, filesystem, device queue và storage. Nếu thiết bị lưu trữ bận, hệ điều hành có thể chặn các thao tác file, gây scheduling delays hoặc làm buffer backlog tăng.

```text
SET -> Redis RAM -> AOF write(2) -> OS page cache
                                      |
                                      v
                               fsync/fdatasync
                                      |
                                      v
                              Storage device
```

`SET` trả thành công khi persistence được cấu hình `everysec` không có nghĩa bytes đó đã fsync trên disk. Nếu cần từng write bền trước response, lựa chọn khác có chi phí latency cao hơn. **Không có chiến lược fsync nào bảo vệ tuyệt đối khỏi xóa nhầm, lỗi storage, hỏng cả máy hay thao tác nghiệp vụ thiếu idempotency.**

## 4. SAVE và BGSAVE: hai cách tạo RDB

RDB là ảnh chụp **point-in-time** của dataset. Hai lệnh:

```redis
SAVE
BGSAVE
```

- `SAVE` ghi đồng bộ **trong tiến trình chính**: lệnh khác bị chặn trong lúc snapshot. Không dùng làm health check hoặc backup tự động trên production.
- `BGSAVE` yêu cầu Redis **fork child**, child ghi snapshot, parent tiếp tục phục vụ requests, ngoại trừ fork pause và tác động contention.

```text
t0: BGSAVE được yêu cầu
t1: Fork child -> chốt trạng thái snapshot
t2: Child ghi RDB; parent tiếp tục nhận writes
t3: Child hoàn thành RDB, Redis thay thế file đích thành công
```

`BGSAVE` trả thông báo bắt đầu/lên lịch không đồng nghĩa file đã được ghi xong. Kiểm tra `INFO persistence`, `rdb_last_bgsave_status`, `rdb_bgsave_in_progress` và `LASTSAVE`.

**Điểm hay nhầm:** một RDB hoàn tất lúc 10:05 có thể đại diện dữ liệu ở thời điểm fork lúc 10:03. Những write sau t1 **không** nằm trong snapshot đó.

## 5. Fork làm ngừng xử lý trong thời gian ngắn

Để tạo child, hệ điều hành thiết lập không gian địa chỉ và page tables. `fork()` không sao chép toàn bộ dataset ngay, nhưng thao tác này vẫn có phần dừng Redis parent.

```redis
INFO stats
```

Trường:

```text
latest_fork_usec:24000
```

nghĩa fork gần nhất khoảng **24 milliseconds**, vì đơn vị là microseconds. Đây không phải thời gian toàn bộ `BGSAVE`; child có thể ghi RDB hàng chục giây sau đó.

Tốc độ fork phụ thuộc RSS/address space, OS, page-table layout, CPU, hypervisor và memory pressure. Không dùng công thức “fork luôn N ms mỗi GiB” nếu chưa đo trên hạ tầng thật.

### 5.1. Vì sao p99 chịu ảnh hưởng lớn?

Nếu Redis đang nhận 25.000 requests/s, một pause 40 ms có thể xảy ra trong lúc xấp xỉ 1.000 request tới. Không phải cả 1.000 request đều timeout, nhưng queueing tăng nhanh và **tail latency** có thể xấu trong khi average vẫn chấp nhận được.

### 5.2. Fork failure

Fork có thể thất bại vì giới hạn memory/OS hoặc môi trường container. Kiểm tra Redis logs, memory limits, OOM events, `rdb_last_bgsave_status` và cấu hình hệ điều hành theo runbook. Không chỉnh kernel/sysctl trên production chỉ để thử.

## 6. Copy-on-write làm tăng RAM trong lúc child chạy

Ngay sau fork, parent và child thường chia sẻ memory pages. Khi parent sửa trang mà child đang giữ ảnh cũ, OS tạo một trang mới:

```text
Trước update:
Parent ----+---> Page A (chung)
Child  ----+

Sau parent update:
Parent --------> Page A' (mới)
Child  --------> Page A  (cũ)
```

Vì COW hoạt động theo **trang bộ nhớ**, sửa một giá trị nhỏ vẫn có thể sao chép cả trang. Chi phí phụ thuộc số trang được sửa, memory layout, write intensity, thời gian child tồn tại và OS.

| Workload | COW thường chịu tác động |
| --- | --- |
| Nhiều `GET`, rất ít write | Ít trang phải sửa |
| `HSET`/`SET`/`XADD` liên tục | Nhiều trang bị copy |
| Bulk expiration/eviction | Churn cấp phát/giải phóng lớn |
| Active defrag trong giai đoạn có child | Có thể tăng thao tác memory, tùy Redis version/behavior |

Không cộng đơn giản **RSS parent + RSS child** thành tổng RAM vật lý: các trang chia sẻ bị đếm hai lần. Dùng host/cgroup metrics, COW bytes và memory peak.

## 7. Container memory limit khác maxmemory

`maxmemory` điều khiển memory accounting/eviction của Redis, **không phải hard cap cho RSS hoặc cgroup**.

Ví dụ:

| Chỉ số giả định | Giá trị |
| --- | ---: |
| `used_memory` | 7,0 GiB |
| `used_memory_rss` | 8,4 GiB |
| Container memory limit | 9 GiB |
| BGSAVE child/COW/buffers | Cần thêm headroom |

Ở đây Redis có thể chưa chạm `maxmemory` nhưng cgroup đã gần OOMKill. Cần xem `allocator_frag_bytes`, `used_memory_rss`, replication buffers, client buffers, COW và các giới hạn Kubernetes.

**Đừng** coi swap là “RAM mở rộng miễn phí”: page faults khi Redis bị swap có thể khiến latency tăng đột biến.

## 8. AOF: append và fsync là hai giai đoạn khác nhau

AOF ghi những lệnh làm thay đổi dữ liệu để có thể replay khi khởi động lại. Ghi AOF thường qua `write(2)` vào OS page cache; `fsync/fdatasync` yêu cầu đồng bộ ra storage theo semantics filesystem.

Ba policy:

| `appendfsync` | Cách hoạt động | Đánh đổi |
| --- | --- | --- |
| `always` | Fsync thường xuyên theo batch write trước response theo contract Redis | Bền hơn trước crash; write latency có thể cao |
| `everysec` | Fsync khoảng mỗi giây, thường dùng background thread | Cân bằng latency và durability; mất dữ liệu chưa fsync khi crash |
| `no` | Redis không chủ động fsync AOF theo chu kỳ | Phụ thuộc OS flush; cửa sổ chưa lưu có thể dài |

`appendfsync no` **không phải** `appendonly no`: chế độ đầu vẫn ghi AOF vào file descriptor, chỉ không gọi fsync định kỳ.

### 8.1. everysec không là RPO cứng

Ở tình huống bình thường, `everysec` thường được mô tả có thể mất khoảng một giây writes. Nhưng storage stall, OS overload hoặc sự cố lưu trữ bất thường có thể kéo dài thời gian dữ liệu chưa được fsync. Không tuyên bố bảo đảm tuyệt đối “tối đa đúng 1 giây” cho mọi failure mode.

### 8.2. always không nhất thiết fsync riêng từng command

Redis có thể gom nhiều lệnh từ các client thành batch trước khi sync. Số lần fsync trên mỗi giây cần đo bằng thực nghiệm, không bằng số lượng command theo phép đếm ngây thơ.

## 9. Fsync nền vẫn có thể ảnh hưởng main event loop

Ngay cả với `appendfsync everysec`, background thread thực hiện fsync nhưng `write(2)` từ Redis main process vẫn có thể bị ảnh hưởng bởi:
- Disk queue đầy, writeback hoặc IOPS throttling.
- Fsync đang diễn ra trên cùng file khiến kernel làm write chậm.
- Storage/network volume có latency thất thường.
- Tiến trình backup, AOF rewrite hoặc các container khác tranh disk.
- Filesystem đang xử lý lỗi, disk gần đầy.

```text
Background fsync đang chờ disk
          |
          v
Redis tiếp tục nhận SET/HSET
          |
          v
AOF append/write chịu contention
          |
          v
p99 tăng, một số client timeout
```

Do đó cần đo **AOF metrics + disk await/queue depth + p99 cùng mốc thời gian**, không chỉ nhìn mode `everysec` và suy ra disk I/O không thể gây latency.

## 10. Các metric AOF cần giám sát

```redis
INFO persistence
CONFIG GET appendonly
CONFIG GET appendfsync
```

| Metric | Dùng để |
| --- | --- |
| `aof_enabled` | AOF có bật không? |
| `aof_delayed_fsync` | Phát hiện các lần trì hoãn fsync theo logic Redis |
| `aof_pending_bio_fsync` | Số job fsync nền đang chờ, khi version có field |
| `aof_last_write_status` | Tình trạng lần ghi AOF gần nhất |
| `aof_rewrite_in_progress` | Child rewrite có đang chạy? |
| `aof_rewrite_scheduled` | Rewrite đã được lên lịch? |
| `aof_last_bgrewrite_status` | Kết quả rewrite trước đó |
| `aof_last_cow_size` | Memory COW liên quan rewrite gần nhất |
| `aof_current_size` | Kích thước AOF hiện hành theo Redis |

**Không** lấy `aof_delayed_fsync=125` làm “125 request vừa lỗi trong giây này”: đây có thể là counter tích lũy. Tính delta trên các cửa sổ 1–5 phút và đối chiếu timestamp của latency spike. Field availability còn tùy phiên bản.

## 11. BGREWRITEAOF và chi phí làm gọn log

AOF có thể tăng nhanh khi một key bị thay đổi nhiều lần. `BGREWRITEAOF` tạo biểu diễn mới đủ phục hồi trạng thái hiện tại; quá trình thường dùng **fork child**.

```redis
BGREWRITEAOF
```

Đây là lệnh quản trị, **không chạy thử trên production** chỉ để “xem Redis có nhanh không”.

Trong Redis 7+, AOF thường dùng **multi-part AOF** với base/incremental files và manifest; không áp mô hình một `appendonly.aof` duy nhất của các hướng dẫn cũ cho mọi version.

### 11.1. Những nguồn chi phí

1. Fork pause khi tạo child.
2. COW khi parent tiếp tục xử lý writes.
3. Child ghi base AOF, cạnh tranh I/O.
4. Parent tiếp tục ghi incremental AOF.
5. Xử lý manifest/switch files khi rewrite hoàn tất.
6. Disk space tạm thời và crash recovery.

### 11.2. Tránh chồng job nền nặng

Redis có cơ chế điều phối `BGSAVE`/`BGREWRITEAOF` để tránh hai child persistence nặng chạy chồng theo một số trường hợp. Lệnh có thể **bị từ chối hoặc được lên lịch**, không đồng nghĩa cả hai job đã xong.

```redis
INFO persistence
CONFIG GET auto-aof-rewrite-percentage
CONFIG GET auto-aof-rewrite-min-size
```

Xác minh có auto rewrite rơi vào giờ cao điểm hoặc trùng backup copy không.

## 12. no-appendfsync-on-rewrite: tối ưu có giá

```conf
no-appendfsync-on-rewrite yes
```

Ở những Redis version hỗ trợ, tùy chọn này có thể tạm tránh fsync AOF trên parent khi background save/rewrite đang diễn ra. Điều đó giảm một phần disk contention, **nhưng làm yếu durability** trong cửa sổ tác vụ nền vì phụ thuộc OS flush.

Trước khi thay policy phải có:
- RPO được nghiệp vụ chấp nhận.
- Dữ liệu fsync/disk/p99 chứng minh bottleneck.
- Kế hoạch thử staging, monitor, rollback và restore drill.
- Phê duyệt thay đổi của owner hệ thống.

**Không coi đây là cấu hình “miễn phí thêm 30% throughput”**.

## 13. RDB và AOF có mục tiêu khác nhau

| Tiêu chí | RDB | AOF |
| --- | --- | --- |
| Biểu diễn | Trạng thái dataset tại mốc snapshot | Log writes, có rewrite |
| Tác động đường ghi | Thường tập trung lúc fork/BGSAVE | Append liên tục, fsync theo policy |
| Memory overhead | Fork/COW, child snapshot | Fork/COW khi rewrite, AOF buffers |
| Recovery | Nạp snapshot | Replay log/base+incremental theo version |
| Rủi ro mất write | Writes sau snapshot | Writes chưa fsync theo chính sách |
| Bản backup | Thuận tiện copy bản RDB hoàn chỉnh | Cần xem tập AOF files/manifest |
| Mục tiêu | Snapshot/khôi phục | Durability theo log, hỗ trợ recovery |

Khi bật **cả RDB và AOF**, Redis thường dùng AOF khi khởi động lại vì có thể phản ánh dữ liệu mới hơn. Không copy RDB mới vào thư mục đang bật AOF rồi cho rằng Redis sẽ tự nạp RDB đó.

### 13.1. Bật/tắt AOF không phải thao tác hotfix tùy tiện

Một migration từ RDB sang AOF phải theo quy trình chính thức, không chỉ sửa `appendonly yes` trong file rồi restart. Có thể mất dữ liệu nếu không tạo AOF đúng trước khi thay.

## 14. Latency monitor và SLOWLOG dùng để trả lời câu hỏi khác nhau

```redis
CONFIG GET latency-monitor-threshold
LATENCY LATEST
LATENCY DOCTOR
SLOWLOG GET 10
```

- **LATENCY:** lưu các loại sự kiện độ trễ vượt ngưỡng đã cấu hình, ví dụ fork hoặc AOF latency tùy version.
- **SLOWLOG:** ghi thời gian Redis thực thi commands, không phải network RTT hay thời gian client chờ pool.
- **INFO:** counter/trạng thái tại thời điểm lấy mẫu.
- **Java metrics:** tổng thời gian borrow connection, send/receive, serialization, API overhead.

Nhiều Redis OSS có `latency-monitor-threshold=0` là **monitor tắt**. Khi đó `LATENCY LATEST` trống **không chứng minh** không có latency spike.

### 14.1. Bật monitor trên lab có quyền

```redis
CONFIG SET latency-monitor-threshold 5
LATENCY LATEST
LATENCY HISTORY fork
```

Ngưỡng `5` tính bằng milliseconds. Đây là **thay đổi runtime**, không chạy trên production nếu chưa được phép. Event names có thể khác theo version; đọc `LATENCY LATEST` trước khi yêu cầu history một event.

## 15. Đo client RTT và intrinsic latency của host

Trên Redis lab, có thể dùng:

```bash
redis-cli -h 127.0.0.1 -p 6379 --latency
redis-cli -h 127.0.0.1 -p 6379 --latency-history
```

Đây là **RTT quan sát tại nơi chạy CLI**: gồm network, server và scheduling. Không nhầm với p99 của toàn bộ request HTTP Java.

```bash
redis-cli --intrinsic-latency 10
```

Lệnh `--intrinsic-latency` đo jitter/scheduler delay của host khi chạy **trực tiếp trên host mục tiêu**, không cần kết nối Redis, có thể tiêu CPU. Tránh chạy stress measurement trên máy production đang quá tải.

### 15.1. Java p99 không phải Redis server p99

```text
API latency = connection pool wait + network RTT
            + Redis processing/queueing + response transfer
            + serialization + JVM GC/application overhead
```

Nếu Redis LATENCY không có event mà Java pool wait tăng mạnh, cần xem queueing/pool saturation trước khi thay `appendfsync`.

## 16. INFO stats, memory và persistence: đọc cùng lúc

```redis
INFO stats
INFO memory
INFO persistence
INFO cpu
```

| Field | Ý nghĩa vận hành |
| --- | --- |
| `latest_fork_usec` | Microseconds của lần fork gần nhất |
| `used_memory` | Redis allocator accounting |
| `used_memory_rss` | Resident bytes process Redis theo OS |
| `allocator_frag_bytes` | External fragmentation, khi có field |
| `rdb_bgsave_in_progress` | Có BGSAVE child đang chạy |
| `rdb_last_bgsave_time_sec` | Duration của lần BGSAVE hoàn tất |
| `rdb_last_cow_size` | COW bytes liên quan BGSAVE gần nhất |
| `rdb_last_bgsave_status` | Kết quả BGSAVE trước đó |
| `aof_rewrite_in_progress` | Có AOF rewrite child đang chạy |
| `aof_last_cow_size` | COW của AOF rewrite gần nhất |
| `instantaneous_ops_per_sec` | Tốc độ command gần đây |
| `used_cpu_user`/`used_cpu_sys` | CPU tích lũy; phải tính delta |

**Phân biệt:** `latest_fork_usec` là phần pause tạo child, `rdb_last_bgsave_time_sec` là thời gian child làm việc. Một giá trị nhỏ không phủ định giá trị còn lại lớn.

## 17. Nhân bản bất đồng bộ: sao chép stream liên tục

Redis primary thường ACK write trước khi replica chắc chắn nhận và áp dụng thay đổi. Sau đó primary truyền replication stream tới replica.

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Primary
    participant R as Replica
    C->>P: SET k v2
    P->>P: Cập nhật RAM
    P-->>C: OK
    P-->>R: Replication stream
    R->>R: Áp dụng v2
    R-->>P: ACK replication offset
```

Chi phí bình thường:
- Primary encode/gửi replication traffic.
- Network bandwidth và buffers.
- Replica áp dụng writes, dùng CPU/RAM riêng.
- Lag khi network hoặc replica đang quá tải.

Replica reads có thể **stale**. Một replica lag lớn không chỉ là vấn đề performance: khi failover tới replica cũ, acknowledged writes trên primary cũ có thể bị mất.

## 18. PSYNC, backlog và tránh full copy không cần thiết

Khi replica reconnect, Redis cố dùng `PSYNC` với replication ID/offset để nhận **chỉ phần dữ liệu còn thiếu** nếu primary còn đủ history trong replication backlog.

```mermaid
flowchart TD
 A["Replica reconnect"] --> B{"replid/history và backlog đủ?"}
 B -->|Có| C["Partial PSYNC: truyền phần thiếu"]
 B -->|Không| D["Full sync: tạo/truyền RDB"]
 D --> E["Replica load dataset và áp dụng writes buffer"]
 C --> F["Replica theo kịp"]
 E --> F
```

Ví dụ workload thay đổi stream 30 MiB/s, replica mất kết nối 10 giây: đã có khoảng **300 MiB** stream trong khoảng mất link, với giả định tốc độ đều. Nếu backlog chỉ 64 MiB, partial PSYNC có thể không còn phần đầu cần thiết.

```redis
CONFIG GET repl-backlog-size
INFO replication
INFO stats
```

Quan sát `repl_backlog_size`, `repl_backlog_histlen`, `sync_full`, `sync_partial_ok` và `sync_partial_err`. **Backlog dùng RAM**, không tăng vô hạn và không phải durable business event log.

## 19. Full synchronization tạo nhiều chi phí cùng lúc

Một full sync có thể diễn ra khi:
- Replica vừa khởi tạo và chưa có dataset.
- Replica mất kết nối quá lâu, backlog thiếu dữ liệu.
- Replication ID/history không còn phù hợp.
- Network chập chờn hoặc replica restart liên tục.

Trong cơ chế phổ biến, primary tạo/truyền ảnh RDB của dataset, buffer writes mới, replica nạp ảnh và áp dụng phần thay đổi tiếp theo.

| Thành phần | Chi phí |
| --- | --- |
| Primary | Fork/COW, CPU, network và replication buffers |
| Child/RDB | Disk I/O hoặc stream dữ liệu tùy mode |
| Replica | Nhận dataset lớn, nạp vào RAM, áp dụng buffered writes |
| Mạng | Truyền cỡ dataset và phần thay đổi thêm |
| Java client | Có thể gặp p99 tăng trên primary và stale/unavailable reads trên replica |

Một replica reconnect có thể tạo fork pause trên primary **đang phục vụ ứng dụng bình thường**. Không coi full sync là thao tác “chỉ ảnh hưởng replica”.

## 20. Diskless replication: giảm disk, không xóa fork

Khi bật `repl-diskless-sync` trên Redis OSS có hỗ trợ, child có thể stream RDB trực tiếp qua mạng tới replica thay vì ghi file RDB trung gian trên disk primary.

```redis
CONFIG GET repl-diskless-sync
CONFIG GET repl-diskless-sync-delay
```

**Có thể có lợi khi disk chậm**, nhưng vẫn có:
- `fork()` và COW.
- Truyền dataset lớn qua network.
- CPU/memory buffers.
- Replica load và đuổi kịp writes.
- Đợi gom các replica trong khoảng `repl-diskless-sync-delay` nếu có cấu hình.

Đừng khẳng định “diskless sync luôn nhanh hơn”; phải đo disk latency, network throughput và thời gian khôi phục thực.

## 21. Replication buffers và nguy cơ memory pressure

Một replica chậm khiến primary phải giữ data đang chờ gửi trong output buffers. Redis có giới hạn cho client/replica buffers; quá nhiều pending bytes có thể buộc disconnect, lại dẫn tới full sync lặp.

```redis
CONFIG GET client-output-buffer-limit
INFO clients
INFO replication
```

Tăng buffer limit có thể giảm disconnect nhưng **tăng RAM**. Giảm quá thấp có thể làm sync chập chờn. Tối ưu cần xét write throughput, network quality, backlog sizing, memory headroom và replication lag.

### 21.1. WAIT và WAITAOF tăng latency có chủ ý

`WAIT numreplicas timeout` chờ replica ACK cho write trước đó **trên cùng connection**. `WAITAOF numlocal numreplicas timeout` (Redis 7.2+) chờ xác nhận fsync AOF theo contract. Cả hai có thể tăng latency, nhưng giúp đạt mức bảo vệ dữ liệu cao hơn trong một số failure modes; **không** cung cấp strong consistency hay zero-loss tuyệt đối sau mọi failover.

Không đánh dấu `WAIT` thiếu ACK là “SET tự rollback”. Redis có thể đã ghi trên primary.

## 22. Redis Cluster resharding là một dạng copy dữ liệu khác

Redis Cluster có 16.384 hash slots. Trong resharding, operator chuyển key/slot từ primary nguồn sang primary đích. Điều này có thể tạo:

- Serialization, transfer và deserialization cho key lớn.
- CPU/memory allocations trên source/destination.
- Network bandwidth và thay đổi replication của mỗi shard.
- Các redirect `MOVED`, `ASK` và retry `TRYAGAIN`.
- Client slot-map refresh và tăng RTT.

```text
Trước: slot 4200 -> Primary P1
Đang di chuyển: P1 (migrating), P2 (importing), keys dần được chuyển
Sau: slot 4200 -> Primary P2
```

**Không** tự chạy `MIGRATE`/`CLUSTER SETSLOT` trên production để kiểm tra performance. Resharding cần staging, rate limit, quan sát p99 và rollback plan.

### 22.1. COPY khác replication/full sync

`COPY source destination [REPLACE]` sao chép một key trong Redis instance theo semantics lệnh, khác với:
- `MIGRATE`: chuyển dữ liệu giữa instances.
- Primary→replica replication: truyền thay đổi liên tục.
- Full sync: chuyển dataset.
- RDB backup: lưu bản snapshot ra storage.

Tên “copy” giống nhau nhưng tác động và correctness contract khác nhau.

## 23. Pipeline và batching: giảm RTT nhưng không làm I/O biến mất

Pipeline gom nhiều lệnh gửi trước khi nhận replies:

```text
Không pipeline: SET -> RTT -> SET -> RTT -> SET -> RTT
Pipeline:       SET, SET, SET -> gửi -> nhận một chuỗi replies
```

Pipeline có thể tăng throughput và giảm network RTT overhead. Nhưng:
- BGSAVE vẫn phải fork.
- AOF vẫn ghi các thay đổi.
- Replication vẫn phải truyền stream.
- Pipeline lớn tăng command queue/output buffers, có thể làm p99 lệnh khác xấu hơn.
- Pipeline **không phải transaction** và không tự tạo idempotency.

Khi benchmark, điều chỉnh batch size theo error budget, memory và percentile, không chỉ dùng QPS cao nhất.

## 24. Java Jedis: đọc metric an toàn

Ví dụ Java với `JedisPool` chỉ **đọc INFO**, không thay persistence:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class RedisPerfProbe {
    private final JedisPool pool;

    public RedisPerfProbe(JedisPool pool) {
        this.pool = Objects.requireNonNull(pool);
    }

    public Snapshot sample() {
        long started = System.nanoTime();
        try (Jedis jedis = pool.getResource()) {
            long borrowed = System.nanoTime();

            Map<String, String> persistence = parse(jedis.info("persistence"));
            Map<String, String> stats = parse(jedis.info("stats"));
            Map<String, String> memory = parse(jedis.info("memory"));

            return new Snapshot(
                (borrowed - started) / 1_000_000.0,
                (System.nanoTime() - borrowed) / 1_000_000.0,
                persistence, stats, memory
            );
        }
    }

    private static Map<String, String> parse(String info) {
        Map<String, String> result = new HashMap<>();
        if (info == null) return result;
        for (String line : info.split("\\r?\\n")) {
            if (line.isEmpty() || line.startsWith("#")) continue;
            int colon = line.indexOf(':');
            if (colon < 0) continue;
            result.put(line.substring(0, colon).trim(),
                       line.substring(colon + 1).trim());
        }
        return result;
    }

    public record Snapshot(double borrowMs, double infoMs,
                           Map<String, String> persistence,
                           Map<String, String> stats,
                           Map<String, String> memory) {
        public Snapshot {
            Objects.requireNonNull(persistence);
            Objects.requireNonNull(stats);
            Objects.requireNonNull(memory);
        }
    }
}
```

`record` yêu cầu Java 16+; Java 8/11 có thể dùng class. API cụ thể tùy Jedis version. Đây là **probe**, không phải benchmark end-user p99: nó dùng nhiều INFO round trips và đo pool borrow tách khỏi thời gian đọc INFO.

### 24.1. Metrics Redis Cluster phải lấy từng node

Một `INFO persistence` trên một seed node không đại diện toàn bộ Cluster. Thu thập theo từng primary/replica, node ID và slot ownership.

## 25. Timeout sau write: cẩn thận double side effects

Giả sử Java gửi:

```redis
DECRBY stock:{sku17} 1
```

Redis có thể đã xử lý lệnh nhưng client timeout do fork pause, network hoặc failover. Retry ngay có thể **trừ tồn kho hai lần**.

Quy trình nghiệp vụ:
1. Mỗi write có `operationId` ổn định.
2. Có dedup/idempotency trong database có thẩm quyền hoặc thiết kế atomic phù hợp.
3. Khi timeout, ghi trạng thái **UNKNOWN** thay vì chắc chắn FAILED.
4. Đối soát kết quả trước khi retry thao tác có side effect.
5. Retry có deadline, exponential backoff và concurrency limits.
6. Khi dùng `WAIT`, giữ cùng physical connection tới đúng primary cho write và WAIT.

Không biến sự cố persistence thành **retry storm** khiến Redis vốn đang chậm càng chậm hơn.

## 26. Thiết kế benchmark công bằng

| Phase trên lab/staging | Cấu hình/mục tiêu | Phải đo |
| --- | --- | --- |
| A | Baseline read/write, không thêm job | QPS, p50/p95/p99/p999 |
| B | AOF `everysec` | p99, fsync/disk queue, RPO |
| C | AOF `always` | Write latency và durability |
| D | BGSAVE trên read-heavy load | fork µs, child time, COW |
| E | BGSAVE trên write-heavy load | Peak COW/RSS, p99 |
| F | Partial PSYNC reconnect | Gap/backlog, bytes network |
| G | Full sync/diskless | Disk, network, memory, sync time |
| H | Cluster resharding | MOVED/ASK, retries, p99 |

**Giữ cố định** Redis version, dataset, key sizes, read/write ratio, pipeline, RTT, CPU/RAM/IOPS, JVM/GC, số connection và load-generator placement. Báo cả error/timeout, không chỉ successful QPS.

Không đánh giá “tắt AOF có QPS cao hơn” như một chiến thắng nếu yêu cầu RPO bắt buộc vẫn như cũ. Hai phase có durability khác nhau **không thể so chỉ bằng tốc độ**.

### 26.1. Warmup và repeated runs

Để cache/allocator/JVM ổn định, chạy nhiều lần với cùng workload, theo dõi background jobs. Không trộn các mẫu lúc RDB đang chạy với lúc không chạy rồi lấy một average che sự cố p99.

## 27. Case study A: fork pause và p99

**Số liệu hoàn toàn minh họa**:

- 40.000 requests/giây.
- BGSAVE fork mất 50 ms.
- p99 bình thường 2 ms, nhưng trong giai đoạn fork có mẫu 60 ms.

Ước lượng request đến trong khoảng pause:

\[
40{,}000 \times 0.050 = 2{,}000\;\text{requests}
\]

Đó **không phải** đúng 2.000 request timeout; kết quả thực tế còn phụ thuộc queue, client deadlines và pool. Điều này cho thấy ngay cả pause ngắn cũng có thể khiến tail latency tăng rõ trong workload nhiều QPS.

### 27.1. Điều tra

```redis
INFO stats
INFO persistence
LATENCY LATEST
```

So timestamp `latest_fork_usec` và event `fork` với p99; theo dõi COW/RSS và disk. Nếu fork pause là nguồn chính, đánh giá dataset size, CPU/VM, memory layout và scaling/sharding.

## 28. Case study B: AOF fsync tăng khi có backup

Một AOF `everysec` hoạt động ổn định tới lúc cron copy dữ liệu qua cùng volume. Khi copy bắt đầu, disk queue tăng, `aof_delayed_fsync` tăng, write p99 xấu.

Điều nên kiểm tra:
1. Fsync latency/IOPS của volume; tác vụ khác dùng disk.
2. Delta `aof_delayed_fsync`.
3. `aof_rewrite_in_progress` và BGSAVE schedule.
4. Container I/O throttling và disk free.
5. Lịch backup có thể chuyển sang giờ ít tải, sao chép từ replica hoặc dùng storage tốt hơn không?

**Không hạ `appendfsync` xuống `no` ngay**; đó là thay đổi durability, phải do owner RPO duyệt.

## 29. Case study C: Replica full sync lặp

Một replica ngắt mạng nhiều lần. Backlog quá nhỏ so với lượng write stream nên mỗi lần reconnect đều full sync. Primary cứ fork/truyền RDB, memory peak và network bùng lên.

Các hướng xử lý:
- Kiểm tra logs và `sync_full`/`sync_partial_err` delta.
- Khắc phục network instability và replica restart trước.
- Sizing `repl-backlog-size` theo peak update stream và thời gian disconnect dự kiến.
- Kiểm tra output buffers và RAM.
- Benchmark diskless sync nếu disk bottleneck rõ rệt.
- Nếu cần thay cluster topology, thực hiện trong maintenance window.

**Tăng backlog không chữa kết nối rớt do TLS/ACL hoặc replica OOM**; phải tìm đúng nguyên nhân.

## 30. Runbook khi Redis timeout hàng loạt

1. Xác định node/shard, time window, request loại nào và SLO bị vi phạm.
2. So Java pool wait/RTT/GC với Redis p99 và host CPU.
3. Đọc `INFO persistence`, `INFO stats`, `INFO memory`, `INFO replication`.
4. Xem `LATENCY LATEST`, `SLOWLOG GET 10` và cấu hình monitor.
5. Nếu trùng fork, phân biệt **pause fork** và **I/O/COW trong child**.
6. Nếu AOF counters tăng, điều tra disk, filesystem, backup/rewrite contention.
7. Nếu sync counters tăng, kiểm tra backlog, replica link và network.
8. Nếu Cluster đang reshard, theo dõi `MOVED`/`ASK` và retry.
9. Kiểm tra container OOM, disk full/inodes, network volume và OS errors.
10. Không tự giảm fsync/tắt persistence/đổi role trên production khi chưa đánh giá RPO.
11. Thay đổi một yếu tố có kiểm soát, có rollback và đo lại p99/error rate.
12. Sau sự cố, đối soát write outcomes và diễn tập backup/restore nếu có rủi ro durability.

## 31. Lab an toàn chỉ đọc metrics

**Điều kiện:** Redis OSS lab riêng hoặc endpoint cho phép đọc metrics. Không stress Redis chung, không chạy `FLUSHALL`, không chủ động kill primary, không thay role hay tắt AOF.

### 31.1. Thu thập baseline

```redis
PING
INFO server
INFO stats
INFO memory
INFO persistence
INFO replication
CONFIG GET appendonly
CONFIG GET appendfsync
CONFIG GET save
CONFIG GET repl-backlog-size
CONFIG GET latency-monitor-threshold
```

Ghi Redis version, policy, `latest_fork_usec`, COW, AOF counters, sync counters, memory và replica link. Nếu thiếu quyền `CONFIG GET`, dùng thông tin được cấp, không mở ACL tùy tiện.

### 31.2. Đọc latency events

```redis
LATENCY LATEST
LATENCY DOCTOR
SLOWLOG GET 10
```

Không thấy event với threshold=0 nghĩa monitor chưa bật, không phải “Redis không chậm”. Trên lab được phép có thể dùng:

```redis
CONFIG SET latency-monitor-threshold 5
```

Đây là thay đổi runtime **tùy chọn**, không bắt buộc cho lab chỉ đọc.

### 31.3. Dữ liệu minh họa rất nhỏ

Chỉ trên Redis lab:

```redis
SET lab:perf:008:item demo
HSET lab:perf:008:stats read 3 write 2
SADD lab:perf:008:tags latency durability
EXPIRE lab:perf:008:item 600
GET lab:perf:008:item
```

Lab nhỏ có thể **không tạo bất kỳ fork/latency event mới nào**, điều đó bình thường. Mục tiêu là biết cách quan sát, không tạo outage.

### 31.4. BGSAVE tùy chọn trên instance cô lập

Chỉ khi lab quản trị cho phép:

```redis
LASTSAVE
BGSAVE
INFO persistence
LASTSAVE
```

Chờ `rdb_bgsave_in_progress` về 0, đọc `rdb_last_bgsave_status`, phân biệt thời gian child với `latest_fork_usec`. Không spam BGSAVE hoặc dùng `SAVE` trên Redis phục vụ user.

### 31.5. Dọn đúng key lab

```redis
UNLINK lab:perf:008:item
UNLINK lab:perf:008:stats
UNLINK lab:perf:008:tags
```

Không `FLUSHDB` hoặc xóa snapshot/AOF.

## 32. Những nhầm lẫn cần tránh

| Hiểu sai | Kết quả xấu | Cách đúng |
| --- | --- | --- |
| Redis RAM nên disk không ảnh hưởng GET | Bỏ qua contention | Đo fork/fsync/disk và p99 |
| BGSAVE hoàn toàn không chặn client | Bỏ qua fork pause | `latest_fork_usec` và LATENCY |
| BGSAVE started nghĩa backup hoàn tất | Copy RDB chưa hợp lệ | Trạng thái child + LASTSAVE |
| `SAVE` nhanh vì không fork | Chặn toàn instance | Tránh SAVE production |
| COW chỉ bằng bytes của key vừa sửa | Ước lượng RAM sai | COW theo memory pages |
| RSS parent+child là RAM dùng gấp đôi | Sizing sai | Shared pages/PSS/cgroup |
| maxmemory bằng cgroup limit vẫn an toàn | OOMKilled | Chừa RSS/COW headroom |
| AOF everysec tuyệt đối mất tối đa 1 giây | RPO không được kiểm chứng | Xem failure modes |
| appendfsync no nghĩa tắt AOF | Hiểu sai durability | AOF còn ghi, không fsync định kỳ |
| Background fsync không làm Redis chậm | Bỏ disk write contention | Đo IO và AOF counters |
| BGREWRITEAOF không fork | Thiếu RAM/disk budget | Theo dõi rewrite/COW |
| Redis 7+ luôn chỉ một file AOF | Backup thiếu thành phần | Multi-part AOF + manifest |
| RDB full sync là backup offsite | Thiếu disaster recovery | Backup/restore riêng |
| Diskless replication không còn fork | Đánh giá sai CPU/COW | Fork/network vẫn có |
| Backlog là durable audit log | Mất event | Buffer vòng, không thay log nghiệp vụ |
| Chỉ cần thêm replicas là QPS luôn tăng | Bỏ network/sync buffers | Capacity test |
| `COPY` bằng replication | Lẫn lộn semantics | COPY một key vs stream dataset |
| SLOWLOG trống nghĩa không có fork spike | Bỏ sót events | LATENCY/host/app metrics |
| Một INFO counter dương là sự cố hiện tại | False alert | Lấy delta/time window |
| Timeout sau INCR là chưa ghi | Double effect khi retry | Idempotency/reconciliation |
| Tắt AOF để tăng throughput là tối ưu miễn phí | Mất durability | Review RPO/SLO |
| Stress/reshard production để học | Outage/data loss | Lab/staging cô lập |

## 33. Câu hỏi tự kiểm tra

**1.** Vì sao `GET` O(1) vẫn có thể gặp latency spike khi `BGSAVE`?

**2.** `SAVE` và `BGSAVE` khác nhau về blocking và thời điểm phản hồi thế nào?

**3.** `latest_fork_usec=15000` tương ứng bao nhiêu milliseconds?

**4.** COW là gì, vì sao write-heavy workload thường có rủi ro COW cao hơn?

**5.** Vì sao `maxmemory=8GiB` không bảo đảm container 8GiB đủ chạy Redis?

**6.** `write(2)` khác `fsync` về dữ liệu nằm ở page cache hay bền trên storage?

**7.** So sánh AOF `always`, `everysec`, `no` theo performance/durability.

**8.** `appendfsync no` có phải tắt AOF không?

**9.** AOF everysec có cam kết mất tối đa đúng 1 giây trong mọi storage failure không?

**10.** `aof_delayed_fsync` tăng trùng p99, cần kiểm tra gì?

**11.** BGREWRITEAOF làm tăng CPU/RAM/I/O theo cơ chế nào?

**12.** Redis 7+ multi-part AOF có thành phần nào khác với file AOF cũ?

**13.** `no-appendfsync-on-rewrite yes` đánh đổi điều gì?

**14.** Vì sao `SLOWLOG` trống không chứng minh không có fork/disk latency?

**15.** Khi latency monitor tắt, `LATENCY LATEST` trống có ý nghĩa gì?

**16.** Partial PSYNC khác full resynchronization thế nào?

**17.** Replication backlog có thể dùng thay backup/audit log không?

**18.** Diskless replication giảm chi phí gì và vẫn phải trả chi phí gì?

**19.** Một replica reconnect có thể khiến primary p99 xấu dù client chỉ ghi primary không?

**20.** `MOVED`, `ASK` và `TRYAGAIN` liên quan gì tới resharding?

**21.** Lệnh `COPY` có sao chép toàn cluster không?

**22.** Jedis timeout sau `DECRBY` có nên retry ngay không?

**23.** `WAIT` trả 0 có nghĩa write trước đã rollback chưa?

**24.** Cần metric nào để phân biệt fork, fsync và replica full sync?

**25.** Vì sao benchmark giữa AOF off và always không nên chỉ so QPS?

### Đáp án gợi ý

1. Fork pause, child disk/COW/CPU contention và queueing.
2. SAVE ghi trên main process, BGSAVE fork child và trả trước khi hoàn tất.
3. 15 ms.
4. Parent sửa trang shared thì OS tạo bản sao; nhiều writes thay nhiều trang.
5. RSS/buffers/COW và memory khác Redis maxmemory có thể vượt cgroup.
6. Write vào page cache có thể chưa bền, fsync yêu cầu đồng bộ storage.
7. Always mạnh hơn nhưng chậm; everysec cân bằng; no phụ thuộc OS flush.
8. Không, AOF vẫn append nhưng không gọi fsync định kỳ.
9. Không, storage stalls và failure modes có thể kéo dài.
10. Disk await, queue, AOF rewrite, OS filesystem và timestamps.
11. Fork child, ghi base AOF, COW khi parent write, disk contention.
12. Base/incremental files và manifest.
13. Giảm disk contention nhưng tăng rủi ro dữ liệu chưa fsync.
14. SLOWLOG chỉ đo thời gian chạy command, không tất cả events/network.
15. Không có dữ liệu đo, không chứng minh latency bằng 0.
16. Partial truyền thiếu bytes; full truyền snapshot/dataset.
17. Không, backlog là buffer vòng trong RAM.
18. Giảm disk trung gian, vẫn fork/COW/network và replica load.
19. Có, full sync dùng tài nguyên primary.
20. Redirect/retry khi slot/key đang di chuyển.
21. Không, COPY là thao tác key trong instance.
22. Không, outcome có thể đã thành công; cần operationId.
23. Không, WAIT thiếu ACK không rollback.
24. `latest_fork_usec`/LATENCY fork; `aof_delayed_fsync`/disk; `sync_full`/replication.
25. Hai cấu hình khác RPO, phải báo cùng durability mục tiêu.

## 34. Checklist vận hành

| Hạng mục | Cần xác nhận | Bằng chứng |
| --- | --- | --- |
| SLO | p95/p99/p999 và error budget | Metrics ứng dụng |
| RPO/RTO | Mất tối đa bao lâu và restore bao nhanh | Business policy/drill |
| Persistence | RDB/AOF và policy thực tế | `INFO`, `CONFIG GET` |
| Fork | Pause và tần suất | `latest_fork_usec`, LATENCY |
| COW | Peak memory khi child | `rdb_last_cow_size`, `aof_last_cow_size` |
| Disk | IOPS, await, throughput, free space | Host/volume metrics |
| Fsync | Delayed fsync và write status | `INFO persistence` delta |
| AOF rewrite | Lịch và duration | `aof_rewrite_in_progress` |
| RDB save | Snapshot thành công? | LASTSAVE/status |
| Replication | Sync full/partial và replica lag | `INFO replication/stats` |
| Backlog | Đủ peak byte rate × loss duration | Stream throughput |
| Diskless | Có benchmark trên staging | CPU/network/disk results |
| Cluster | Routing/resharding thay đổi? | MOVED/ASK counts |
| Memory | Cgroup headroom và OOM | RSS/OS metrics |
| Java | Pool wait, RTT, GC và retry budget | JVM telemetry |
| Idempotency | Timeout sau write được reconcile? | Operation-ID tests |
| Backup | Bản sao độc lập đã restore test? | Backup report |
| Cấu hình | Có change approval và rollback | Change record |
| Validation | So cùng workload và durability contract | Benchmark report |

## Tài liệu tham khảo

- [Redis persistence — RDB, AOF, fsync, fork và COW](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis diagnosing latency — fork, AOF, THP, disk và intrinsic latency](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/)
- [Redis replication — partial/full sync, PSYNC và diskless](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis INFO — stats, persistence, memory, replication](https://redis.io/docs/latest/commands/info/)
- [Redis SAVE](https://redis.io/docs/latest/commands/save/)
- [Redis BGSAVE](https://redis.io/docs/latest/commands/bgsave/)
- [Redis BGREWRITEAOF](https://redis.io/docs/latest/commands/bgrewriteaof/)
- [Redis LASTSAVE](https://redis.io/docs/latest/commands/lastsave/)
- [Redis LATENCY LATEST](https://redis.io/docs/latest/commands/latency-latest/)
- [Redis LATENCY HISTORY](https://redis.io/docs/latest/commands/latency-history/)
- [Redis LATENCY DOCTOR](https://redis.io/docs/latest/commands/latency-doctor/)
- [Redis SLOWLOG](https://redis.io/docs/latest/commands/slowlog/)
- [Redis CONFIG GET](https://redis.io/docs/latest/commands/config-get/)
- [Redis WAIT](https://redis.io/docs/latest/commands/wait/)
- [Redis WAITAOF](https://redis.io/docs/latest/commands/waitaof/)
- [Redis COPY](https://redis.io/docs/latest/commands/copy/)
- [Redis MIGRATE](https://redis.io/docs/latest/commands/migrate/)
- [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis Jedis client](https://redis.io/docs/latest/develop/clients/jedis/)
- [Redis Cloud persistence options](https://redis.io/docs/latest/operate/rc/databases/configuration/data-persistence/)

**Ghi nhớ:** Redis xử lý dữ liệu trong RAM, nhưng **lưu bền và sao chép dữ liệu vẫn tiêu CPU, RAM, disk I/O và network thật**. `SAVE` chặn main process; `BGSAVE` và `BGREWRITEAOF` dùng fork/child để giảm thời gian chặn nhưng vẫn tạo **fork pause, COW và disk contention**. AOF `fsync` đánh đổi **độ trễ với mức dữ liệu có thể mất**; không giảm durability chỉ để tăng QPS. PSYNC partial tránh copy dataset khi backlog đủ, còn full/diskless sync và Cluster resharding có chi phí lớn. Khi tối ưu hãy kết hợp **INFO, LATENCY, disk/network/cgroup, Java metrics, p99, RPO/RTO, backup, idempotency và rollback plan**; không phán đoán từ một counter hay average đơn lẻ.
