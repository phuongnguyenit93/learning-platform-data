# Theo dõi lưu bền, nhân bản, Sentinel và Cluster trong Redis

## 1. Bài toán: Redis trả PONG nhưng hệ thống vẫn không an toàn

Một nền tảng học tập có API Java phục vụ thông tin khóa học, session, String/Hash tiến độ, Set quyền, Sorted Set xếp hạng, Streams sự kiện và cache có TTL. Hệ sử dụng Redis primary–replica, Sentinel hoặc Redis Cluster để duy trì tính sẵn sàng. Dashboard chỉ hiển thị `PING PONG` và CPU của Redis. Khi xảy ra sự cố, những điều sau vẫn có thể xảy ra dù endpoint còn trả PONG:

- AOF đang báo lỗi ghi hoặc RDB snapshot cuối cùng đã quá cũ; kết quả ghi chưa có mức lưu bền mong muốn.
- Replica còn chạy nhưng mất liên kết với primary, dữ liệu đọc từ replica bị trễ.
- Sentinel trả lời truy vấn nhưng không đủ quorum/đa số để điều phối failover.
- Redis Cluster còn một số primary khỏe nhưng mất slot coverage hoặc một shard không còn replica dự phòng.
- Java client giữ connection tới primary cũ, nhận `READONLY` hoặc `MOVED`, khiến người dùng thấy lỗi dù Redis đã bầu primary mới.

Vì vậy **observability** không chỉ là thu thập thật nhiều metrics. Đó là khả năng suy luận đúng **điều gì đang xảy ra, ảnh hưởng tới ai, mức nguy hiểm và hành động tiếp theo** từ metrics, logs, events, traces và trạng thái topology.

Bài này thuộc chương **Quan sát vận hành** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`, bao quát Redis key–value và các cấu trúc String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication, clustering, Java client và chẩn đoán hiệu năng. Chủ đề trực tiếp là **theo dõi lưu bền, nhân bản, Sentinel và Cluster**. Không có ghi chú đặc biệt bổ sung.

### Kết quả cần đạt

Sau khi học, bạn có thể:

1. Đọc đúng tín hiệu RDB/AOF, nhận biết snapshot/rewrite thất bại và khoảng cách giữa trạng thái runtime với dữ liệu thực sự bền vững.
2. Theo dõi replication theo **cả phía primary và replica**, phân biệt link, offset, lag, backlog, full/partial resync.
3. Phân biệt Sentinel reachability, trạng thái `sdown/odown`, quorum, đa số, failover và discovery của máy khách.
4. Kiểm tra Cluster slot coverage, membership, PFAIL/FAIL, node/replica mapping, redirect và trạng thái phục vụ theo từng shard.
5. Thiết kế dashboard và cảnh báo hạn chế false positives, có severity, duration, owner và runbook rõ ràng.
6. Liên kết Redis metrics với HTTP p95/p99, error rate, cache hit/miss, dữ liệu nghiệp vụ và RPO/RTO.
7. Thực hành quan sát bằng các lệnh **chỉ đọc trạng thái**; chỉ gây lỗi nhân tạo trong lab cô lập.
8. Tránh khẳng định sai rằng `PING`, `INFO` hoặc một `WAIT` phản hồi tốt đã bảo đảm không mất dữ liệu.

## 2. Bản đồ hệ quan sát: dữ liệu, điều phối và trải nghiệm người dùng

Một hệ Redis HA có nhiều tầng chịu trách nhiệm khác nhau:

```text
                       Người dùng / HTTP API
                                 |
                  Java service, Lettuce/Jedis, tracing
                                 |
                     Redis data connection
                +----------------+----------------+
                |                |                |
          Primary Redis    Replica Redis     Redis Cluster shards
          INFO persistence  INFO replication  CLUSTER INFO/NODES
                |                |                |
             RDB/AOF       replication stream   cluster bus/gossip
                |
              Disk / filesystem / storage service

   Sentinel processes (nếu triển khai Sentinel)
         | monitor, quorum, failover, discovery |
         +-----------> Redis primary/replicas   |

Exporter/collector ---> time-series metrics + logs + traces
                                    |
                       dashboard / alerts / on-call runbooks
```

Không phải mọi triển khai đều dùng cả Sentinel **và** Cluster. Sentinel thường quản lý nhóm primary–replica không dùng Cluster; Redis Cluster có cơ chế membership/failover riêng. Bài học so sánh hai mô hình để người học chọn đúng phương pháp quan sát cho topology mình đang chạy.

### 2.1. Năm loại tín hiệu

| Tín hiệu | Ví dụ | Trả lời câu hỏi |
|---|---|---|
| **Metrics** | memory, offsets, cache miss/s, lỗi AOF, slots fail | Tình trạng có đang xấu dần? |
| **Logs** | full resync, AOF write error, promotion | Tại sao và khi nào trạng thái đổi? |
| **Events** | Sentinel `+switch-master`, Cluster role/epoch thay đổi | Đã có một sự kiện điều phối nào? |
| **Traces** | HTTP span → Redis GET → DB fallback | Người dùng chịu ảnh hưởng ở bước nào? |
| **Synthetic probes** | Đọc/ghi key thử với TTL trong lab/namespace riêng | Đường đi từ client tới data node thực sự dùng được? |

Không dựa chỉ vào một tín hiệu. Chẳng hạn log cho biết replica đã nối lại, nhưng app traces vẫn báo `READONLY` vì connection pool chưa refresh: nguyên nhân nằm ở **client routing**, không hẳn ở replication.

### 2.2. Tách control plane và data plane

- **Data plane:** Redis primary/replica nhận GET/SET/HSET/XADD, phục vụ nội dung.
- **Control plane Sentinel:** biết primary group, giám sát và điều phối failover, trả địa chỉ primary hiện được nhận diện.
- **Control plane Cluster:** gossip, slot ownership, configuration epochs, bầu chọn replica.
- **Application/client:** nhận lỗi/redirect, cập nhật connections, retry theo nghiệp vụ.

**Một control plane khỏe không đồng nghĩa data plane ghi được.** Ngược lại, một primary vẫn trả PING không chứng minh HA vẫn còn quorum và các replicas khỏe.

### 2.3. Đặt nhãn theo phạm vi phù hợp

Metrics nên phân biệt:

```text
environment: staging | production
service: learning-api
redis_deployment: learning-cache
redis_instance: stable node identity
role: primary | replica | sentinel
shard: slot group / bounded identifier
availability_zone: zone-a | zone-b | zone-c
```

Không gắn raw Redis key, token, session ID, student ID hoặc URL có dữ liệu nhạy cảm làm time-series label: vừa lộ thông tin vừa làm cardinality tăng không kiểm soát. Nhãn `role` cũng có thể đổi **sau failover**, nên cần ổn định `instance/node-id` để so lịch sử.

## 3. Đọc INFO persistence: nhìn trạng thái lưu bền từ server

Trên Redis data node có quyền quan sát, kiểm tra:

```bash
redis-cli -h 127.0.0.1 -p 6379 INFO persistence
```

**Lệnh này chỉ đọc trạng thái**; ví dụ host/port dành cho Redis lab, phải thay bằng endpoint được phép trong hệ thật. Trên Cluster, cần đọc **từng primary/replica liên quan**, không chỉ một node.

### 3.1. Những trường thường cần theo dõi

| Trường (tùy phiên bản) | Mô tả | Cách diễn giải |
|---|---|---|
| `rdb_bgsave_in_progress` | Có background RDB save đang chạy? | 1 trong quá trình snapshot không tự là lỗi |
| `rdb_last_bgsave_status` | Kết quả lần background RDB gần nhất | `err` cần điều tra nếu RDB nằm trong durability policy |
| `rdb_last_save_time` | Mốc Unix time của snapshot thành công gần nhất | Không so với hiện tại mà bỏ qua tần suất snapshot mong muốn |
| `rdb_last_bgsave_time_sec` | Thời gian của lần save trước | Tăng bất thường gợi ý contention/resource |
| `rdb_changes_since_last_save` | Số thay đổi kể từ last save theo logic Redis | Không phải “số transaction có thể mất” chính xác |
| `rdb_current_bgsave_time_sec` | Thời lượng save đang chạy, nếu có | Phát hiện save bị kéo dài |
| `latest_fork_usec` | Độ trễ fork lần gần đây (microseconds) | Có thể ảnh hưởng tail latency |
| `aof_enabled` | AOF được bật không? | Không đồng nghĩa AOF healthy hoặc đã fsync |
| `aof_rewrite_in_progress` | Có AOF rewrite đang chạy? | Theo dõi CPU/disk/memory |
| `aof_last_bgrewrite_status` | Kết quả lần AOF rewrite gần nhất | `err` cần xem log/storage |
| `aof_last_write_status` | Trạng thái ghi AOF gần đây, khi phiên bản cung cấp | Gặp `err` phải xử lý theo severity |
| `aof_delayed_fsync` | Số lần fsync bị chậm theo Redis | Xem tăng theo thời gian, correlate latency/disk |
| `aof_pending_bio_fsync` | Số công việc fsync nền đang chờ | Tăng kéo dài gợi ý storage bottleneck |
| `aof_current_size` | Kích thước AOF hiện tại (theo cơ chế phiên bản) | Dung lượng, growth, rewrite planning |
| `aof_base_size` | Mốc base size có liên quan tới rewrite | Không là “số byte chưa bền” |

**Không phải mọi Redis version đều có mọi field**, và Redis 7.x hỗ trợ multi-part AOF với cách tổ chức file khác Redis cũ. Tham chiếu `INFO persistence` của bản thực tế trước khi viết exporter/parser.

### 3.2. INFO persistence là ảnh chụp trạng thái

Trường `rdb_last_bgsave_status:ok` có thể phản ánh **lần snapshot trước** thành công, nhưng không nói các writes từ sau snapshot đã được lưu vào snapshot ấy. `aof_enabled:1` chỉ nói cấu hình AOF đang bật, không chứng minh mọi write đã fsync hoặc ổ đĩa sẽ an toàn khi máy hỏng.

Ví dụ:

```text
rdb_last_bgsave_status:ok
rdb_last_save_time:1730000000
rdb_changes_since_last_save:150000
```

Đây là số liệu **minh họa**, không nên dùng mốc Unix time này làm “trạng thái hiện tại”. Câu hỏi đúng là: snapshot bao nhiêu tuổi, lịch tạo snapshot mong muốn là gì, đã có bao nhiêu thay đổi, và nguồn chính/backup của dữ liệu nằm ở đâu?

## 4. Giám sát RDB theo chính sách dữ liệu

RDB snapshot là ảnh của dataset tại một thời điểm. Nó hữu ích cho khởi động/phục hồi, nhưng **không ghi lại từng write sau thời điểm snapshot**.

### 4.1. Ba nhóm kiểm tra RDB

1. **Có chạy theo lịch?** Phân tích `rdb_last_save_time` và khoảng cách giữa các snapshot thành công.
2. **Có hoàn thành thành công?** Xem `rdb_last_bgsave_status` và log lỗi filesystem/fork.
3. **Có gây ảnh hưởng tới vận hành?** Xem duration, `latest_fork_usec`, CPU, RSS, disk I/O, copy-on-write và HTTP p99.

Không cảnh báo `rdb_bgsave_in_progress=1` ngay lập tức, vì đây có thể là hoạt động mong muốn. Cảnh báo khi **quá thời gian mục tiêu, lặp thất bại, chiếm tài nguyên hoặc chất lượng phục vụ giảm**.

### 4.2. RDB freshness được định nghĩa theo chính sách

Giả sử hệ muốn tối đa mỗi 15 phút có một snapshot thành công (chỉ là ví dụ):

\[
\mathrm{RdbAgeSeconds}=t_{\mathrm{now}}-t_{\mathrm{lastSuccess}}
\]

Từ đó có thể cảnh báo nếu RdbAgeSeconds vượt 15 phút cộng dung sai vận hành. Nhưng nếu workload không có write và chính sách snapshot chỉ kích hoạt sau ngưỡng thay đổi, không nên gọi một RDB lâu không đổi là lỗi mà chưa xét cấu hình.

**RDB age không phải RPO thực tế đã đạt.** RPO phụ thuộc hình thức persistence/replication/backup, thời điểm failure, trạng thái disk và nghiệp vụ. Nếu AOF bật, trạng thái RDB riêng có thể không đại diện độ bền chung.

### 4.3. Khi RDB thất bại

Nguyên nhân có thể gồm:

- Disk đầy hoặc filesystem read-only.
- Không đủ memory để fork/copy-on-write.
- Quyền truy cập thư mục/kích thước snapshot.
- Storage latency hoặc I/O errors.
- Container bị giới hạn memory/disk, process bị OOM kill.

Cần đối chiếu logs, system metrics và `INFO persistence`. Nếu thiết lập `stop-writes-on-bgsave-error yes` trong điều kiện save lỗi, Redis có thể từ chối write với lỗi liên quan RDB; đây là **mất khả năng phục vụ write**, không đơn thuần “backup thất bại”.

### 4.4. Dữ liệu test và production không giống nhau

Không kết luận “RDB save 1 giây” từ lab 100 MiB để dự báo server 60 GiB write-heavy. Kích thước dataset, tốc độ write, filesystem, fork/COW và memory headroom phải tương tự môi trường thực mới dùng để capacity planning.

## 5. Giám sát AOF: bật AOF chưa phải dữ liệu an toàn

Append Only File lưu những thay đổi nhằm hỗ trợ phục hồi dữ liệu theo policy. Các mode fsync có đánh đổi chi phí–độ bền. Không phải mọi write đều được đồng bộ xuống disk ngay khi ứng dụng nhận `OK`.

### 5.1. Kịch bản cấu hình khác nhau

```conf
appendonly yes
appendfsync everysec
```

Đây là **ví dụ** cho policy fsync định kỳ, không phải chuẩn bắt buộc. Các mode `always`, `everysec`, `no` có semantics khác nhau; disk/cache/OS/hạ tầng và failover còn ảnh hưởng dữ liệu phục hồi.

Theo dõi cùng lúc:

- `aof_enabled` đúng với policy.
- `aof_last_write_status` nếu có và `aof_last_bgrewrite_status`.
- `aof_delayed_fsync` **delta/rate**, không chỉ một tổng tích lũy.
- `aof_pending_bio_fsync` và `aof_pending_rewrite` khi phiên bản cung cấp.
- Disk utilization/free space, fsync latency, filesystem errors.
- Rewrite progress/duration và tình trạng trước/sau rewrite.

### 5.2. Vì sao AOF rewrite cần quan sát riêng?

Redis có thể rewrite AOF để giảm kích thước log mà vẫn biểu diễn dataset. Trong quá trình rewrite, server sử dụng thêm CPU, memory và I/O; có thể gây tail latency. Rewrite thành công **không có nghĩa** toàn bộ business transactions được giữ đúng ngoài Redis, và rewrite thất bại không đồng nghĩa ứng dụng chắc chắn mất dữ liệu ngay lúc đó.

```text
Normal state:
  aof_rewrite_in_progress:0
  aof_last_bgrewrite_status:ok

During rewrite:
  aof_rewrite_in_progress:1
  disk/write load rises

After rewrite:
  aof_rewrite_in_progress:0
  inspect last status, size and logs
```

### 5.3. Phân biệt ba kiểu cảnh báo

| Tín hiệu | Mức xử lý gợi ý | Vì sao |
|---|---|---|
| AOF được tắt nhưng policy yêu cầu bật | **Critical về cấu hình/durability** | Policy không được đáp ứng |
| AOF write status lỗi | **Critical** nếu Redis là nguồn dữ liệu cần bền vững | Có nguy cơ write failures hoặc mất khả năng ghi |
| AOF rewrite error một lần | **Warning/critical tùy hệ quả** | Điều tra, nhưng không đồng nhất với write-path thất bại |
| Fsync delayed tăng kéo dài cùng disk latency | **Warning**, nâng mức nếu ảnh hưởng SLO/RPO | Storage pressure hoặc fsync đang chậm |
| AOF size tăng nhanh, free disk sắp hết | **Warning sớm**, cảnh báo critical trước khi hết | Tránh outage từ storage exhaustion |

Các severity trên là **khung thiết kế**, không phải ngưỡng mặc định của Redis. Hệ cache tái dựng được có cách đánh đổi khác hệ dùng Redis như kho trạng thái quan trọng.

### 5.4. Đừng suy RPO từ một counter fsync

`aof_delayed_fsync` tăng cho biết có fsync chậm theo cơ chế Redis, **không cho biết chính xác bao nhiêu bản ghi của nghiệp vụ chắc chắn sẽ mất**. Phải đối chiếu write timestamps, ACK semantics, policy fsync, persistence status, backup/replication và bài kiểm thử restore.

## 6. Lưu bền: thiết kế SLI và điều kiện cảnh báo

Một nhóm vận hành nên viết **persistence policy** trước khi viết alert. Ví dụ:

```text
Dataset learning-cache:
  Source of truth = PostgreSQL
  Redis = cache có thể rebuild
  Persistence = best effort theo yêu cầu phục hồi nhanh

Dataset learning-session:
  Redis = trạng thái phiên với RTO ngắn
  Persistence/replication policy = theo rủi ro chấp nhận
  RPO = một giá trị do sản phẩm quyết định

Dataset payments-ledger:
  Source of truth = transactional database/ledger
  Redis = đọc tăng tốc, không tự bảo đảm exactly-once
```

Những chính sách trên là ví dụ để phân biệt mức ưu tiên, không phải khuyến nghị luôn lưu session quan trọng chỉ trong Redis. **Không dùng Redis replication hay AOF như sự thay thế đương nhiên cho backup và ledger giao dịch.**

### 6.1. SLI persistence nên có

| SLI | Cách tính/nguồn | Khi nào có ý nghĩa |
|---|---|---|
| RDB last-success age | now − `rdb_last_save_time` | Khi policy yêu cầu snapshot định kỳ |
| RDB failed save count | Event log/kết quả save theo khoảng | Phát hiện lỗi lặp, kết hợp `rdb_last_bgsave_status` |
| RDB save duration | `rdb_last_bgsave_time_sec`, log/timer | Theo dõi write burst/fork/storage |
| AOF enabled compliance | `aof_enabled` so với desired state | Phát hiện configuration drift |
| AOF write health | `aof_last_write_status` nếu có | Xác định write-path durability |
| AOF delayed fsync rate | Δ`aof_delayed_fsync` / Δt | Phát hiện storage lag kéo dài |
| Disk-free headroom | Bytes còn trống, tốc độ tăng AOF/RDB | Phòng tránh hết dung lượng |
| Fork stall | `latest_fork_usec`, Redis/HTTP latency | Liên hệ persistence với p99 |
| Restore exercise success | Kết quả diễn tập restore đã ghi | Bằng chứng phục hồi thực, không chỉ metrics |

**Nếu policy không sử dụng RDB**, cảnh báo “snapshot quá cũ” sẽ sai. Nếu AOF tắt có chủ đích trên cache có thể tái tạo, `aof_enabled:0` không tự là incident. Alert phải đọc cùng cấu hình mong muốn.

### 6.2. Ngưỡng nên theo mục tiêu thay vì copy một giá trị chung

Ví dụ có RDB policy “snapshot thành công tối đa mỗi 15 phút khi có thay đổi đủ ngưỡng”:

- **Informational:** snapshot đang chạy trong duration bình thường.
- **Warning:** khoảng cách tới snapshot kỳ vọng kéo dài, hoặc save gần nhất lỗi.
- **Critical:** có write failures do persistence, không còn phương án khôi phục theo RPO, storage sắp cạn trong thời gian xử lý incident.

Cần có khoảng giữ điều kiện như 2–5 phút, hysteresis và suppression khi maintenance được phê duyệt. Nhưng **không trì hoãn quá lâu** đối với lỗi write path rõ ràng.

### 6.3. Cảnh báo không đồng nghĩa dữ liệu đã mất

Sự kiện “AOF write error” là **rủi ro hoặc lỗi trong đường lưu bền**, không chứng minh đã mất những business transactions cụ thể. Ngược lại, metrics đẹp cũng không chứng minh mất dữ liệu là bất khả thi. Độ bền cần được kiểm chứng bằng snapshot/AOF restore, backups và đối soát nguồn có thẩm quyền.

## 7. INFO replication: quan sát primary và replica từ hai phía

Trên mỗi Redis data node:

```bash
redis-cli -h 127.0.0.1 -p 16379 INFO replication
redis-cli -h 127.0.0.1 -p 16380 INFO replication
```

Trong lab, giả sử cổng 16379 là primary và 16380 là replica. Trong production, **đừng giả định vai trò từ một hostname/port cố định**: Sentinel/Cluster failover có thể đã thay role.

### 7.1. Ví dụ INFO trên primary

```text
# Replication
role:master
connected_slaves:1
slave0:ip=127.0.0.1,port=16380,state=online,offset=1800000,lag=1
master_failover_state:no-failover
master_replid:abcdef...
master_repl_offset:1810000
repl_backlog_active:1
repl_backlog_size:1048576
repl_backlog_first_byte_offset:760000
repl_backlog_histlen:1048576
```

Đây là **mẫu minh họa**, không phải đầu ra của một Redis đang được truy vấn. Có thể xuất hiện trường khác hoặc thiếu trường tùy Redis version/cấu hình.

| Trường | Cách đọc | Sai lầm phổ biến |
|---|---|---|
| `role:master` | Node được hỏi đang là primary | Suy cả cluster chỉ có một primary |
| `connected_slaves` | Số replicas đang được primary ghi nhận kết nối | Coi 1 replica là bằng chứng đủ HA qua AZ |
| `slave0:...state=online` | Primary nhìn thấy replica đang online | Coi online là 0 lag/đã fsync |
| `slave0:...offset=...` | Offset replica báo đã nhận/xử lý theo giao thức | Coi offset là số bản ghi |
| `slave0:...lag=...` | Thời gian kể từ lần phản hồi ACK thích hợp (giây) | Coi là latency từng write |
| `master_repl_offset` | Offset hiện tại của primary trong replication stream | Trừ offsets của các history khác nhau |
| `master_replid` | Replication history identifier | Bỏ qua khi so offsets qua failover |
| `repl_backlog_size` | Dung lượng backlog cấu hình | Coi luôn là lượng history đang có |
| `repl_backlog_histlen` | Backlog history thực đang giữ | Coi là disk log bền vững |

### 7.2. Ví dụ INFO trên replica

```text
# Replication
role:slave
master_host:127.0.0.1
master_port:16379
master_link_status:up
master_last_io_seconds_ago:0
master_sync_in_progress:0
slave_repl_offset:1800000
slave_read_only:1
connected_slaves:0
```

Đọc:

- `master_link_status:up`: replica thấy link tới upstream đang hoạt động.
- `master_last_io_seconds_ago`: thời gian từ I/O gần đây với master, **không phải replica data age tuyệt đối**.
- `master_sync_in_progress:1`: đang trong đồng bộ ban đầu/full sync theo thông tin hiện tại; replica có thể chưa sẵn sàng để nhận read traffic.
- `slave_repl_offset`: vị trí replica trong stream, cần cùng replication history khi so.
- `slave_read_only:1`: replica được cấu hình read-only, nên không nhận ghi ứng dụng thông thường.

Tên `master`/`slave` xuất hiện trong Redis wire protocol và một số field legacy; trong giải thích sử dụng **primary/replica**. Không nhầm tên field cũ với role khác.

### 7.3. Kết hợp ROLE thay vì tin một hostname

```bash
redis-cli -p 16379 ROLE
redis-cli -p 16380 ROLE
```

`ROLE` trả role và thông tin liên quan. Nó hữu ích kiểm tra lúc incident nhưng vẫn là **snapshot**, có thể thay đổi giữa hai câu lệnh vì failover. Một app không nên tự biến một lần `ROLE master` thành lời hứa endpoint sẽ luôn writable.

## 8. Đo replication lag đúng: bytes, seconds và độ mới dữ liệu

Khái niệm “replica lag” cần định nghĩa. Có ít nhất ba góc nhìn không tương đương:

1. **Replication offset distance:** primary hiện ở offset bao xa so với replica trong cùng history.
2. **ACK age:** bao lâu chưa nhận xác nhận mới từ replica theo INFO `lag` hoặc timestamp I/O.
3. **Business data freshness:** một write cụ thể mất bao lâu để đọc thấy tại replica, hoặc dữ liệu đọc cũ hơn phiên bản nào.

### 8.1. Offset distance là bytes của replication stream

Giả sử một primary cho biết:

```text
master_repl_offset = 8,500,000
replica offset     = 8,100,000
```

Khi cả hai offsets thuộc **cùng replication history/ID hợp lệ**:

\[
\text{offsetGap}=8.500.000-8.100.000=400.000
\]

Chênh lệch là **400.000 byte tiến độ replication stream** theo cách Redis đánh offset, **không phải 400.000 writes**, cũng không phải “replica chậm 400.000 ms”.

### 8.2. Vì sao không đổi bytes sang seconds một cách tùy tiện?

Trong khoảng ngắn có thể ước tính:

\[
\text{estimatedCatchupSeconds}
\approx
\frac{\text{offsetGapBytes}}{\text{effectiveReplicationRateBytesPerSecond}}
\]

Đây là **mô hình gần đúng**, không phải dữ liệu Redis cung cấp trực tiếp và chỉ có ý nghĩa khi biết tốc độ tiếp nhận so với tốc độ primary đang tiếp tục ghi. Nếu tốc độ ghi mới bằng hoặc vượt khả năng áp dụng stream trên replica, **gap có thể không bao giờ thu hẹp** dù link vẫn up.

### 8.3. ACK lag không phản ánh đầy đủ consistency

`lag=1` trong dòng replica trên primary không chứng minh GET trên replica luôn thấy write của giây gần nhất. Nó phản ánh một cơ chế ACK/heartbeat, không là percentile replication latency từng write. Để kiểm tra business freshness:

1. Ghi một synthetic version/sequence vào primary ở **namespace được phép**, có TTL.
2. Đọc version đó ở replica theo read policy với timeout/budget.
3. Ghi khoảng thời gian/sequence gap quan sát được.
4. Tách riêng lỗi replication với lỗi Java client routing.

**Không làm synthetic write mới mỗi giây bằng key mới không TTL** trên production: sẽ tích lũy rác và tự tạo workload. Nếu cần probe trong production, phải được chủ hệ thống chấp thuận, dùng namespace riêng và expiry.

### 8.4. Sau failover cần so đúng history

Primary mới có thể dùng replication ID/offset/history khác primary cũ. So sánh số học hai offsets không cùng history dẫn tới kết luận vô nghĩa. Metrics pipeline nên gắn stable node ID, role, upstream và replication ID/epoch, đồng thời **reset diễn giải lag khi topology thay đổi**.

### 8.5. Không đo replica bằng GET một key ngẫu nhiên

Nếu key tình cờ không thay đổi trong nhiều giờ, một replica mất liên kết từ 10 phút trước vẫn có thể trả đúng value đó. Phải có sequence/version được cập nhật có kiểm soát hoặc quan sát offsets/connection states. PING và GET trên key bất biến chỉ chứng minh process/trạng thái cũ còn hiện diện.

## 9. Backlog, partial resync và full sync: theo dõi khả năng bắt kịp

Redis replication sử dụng backlog và replication IDs/offsets để hỗ trợ **partial resynchronization (PSYNC)** khi replica mất link trong thời gian không quá dài. Nếu history cần thiết không còn hoặc replication history khác, replica có thể phải **full synchronization** qua snapshot.

### 9.1. Các tín hiệu cần kết hợp

```text
Primary:
  repl_backlog_active
  repl_backlog_size
  repl_backlog_histlen
  repl_backlog_first_byte_offset
  master_replid / master_repl_offset
  connected_slaves, replica states

Replica:
  master_link_status
  master_sync_in_progress
  master_last_io_seconds_ago
  slave_repl_offset
  sync remaining progress fields, nếu được cung cấp

Logs/events:
  partial resynchronization accepted
  full resynchronization / RDB transfer
  replication connection lost and restored
```

### 9.2. Backlog window là dung lượng, không phải TTL cố định

Ví dụ backlog 64 MiB, replication stream phát trung bình 8 MiB/s:

\[
T_{\text{window}}\approx\frac{64}{8}=8\ \text{giây}
\]

Nếu replica rớt mạng hơn cửa sổ history hữu dụng, nguy cơ full sync tăng. Nhưng đây chỉ là ước tính dựa **write stream rate trung bình**; burst traffic, backlog lifecycle, replication IDs và bytes phát sinh thực tế ảnh hưởng kết quả.

### 9.3. Full sync có thể là sự kiện hiệu năng nghiêm trọng

Một replica 50 GiB cần full sync có thể kéo theo:

- Snapshot/fork hoặc diskless sync trên primary.
- Network transfer lớn, CPU/TLS/serialization.
- Disk/RAM trên replica để tải và áp dụng snapshot.
- Replication buffer tăng trong lúc primary vẫn nhận writes.
- Read readiness của replica bị trì hoãn.

Nếu nhiều replicas đồng loạt full sync sau AZ outage, performance của primary có thể xấu đi dù các Redis processes vẫn reachable. Cần cảnh báo **full-sync frequency/duration**, memory headroom, disk/network saturation và replica catch-up time, không chỉ “link up”.

### 9.4. Không chỉnh backlog chỉ dựa một lần disconnect

Khi full sync lặp:

1. Tìm nguyên nhân network flaps, OOM, reconnect, primary restart hoặc history mismatch.
2. Đo peak replication byte rate và duration của disconnect.
3. Tính backlog cần thiết với headroom hợp lý.
4. Xem memory budget và điều kiện resync trên production-like staging.
5. Sau điều chỉnh, kiểm tra tần suất partial vs full sync cùng RTO và RAM.

Tăng `repl-backlog-size` không giới hạn có thể gây memory pressure. Không mặc định “backlog càng lớn càng tốt”.

## 10. Cảnh báo replication: quan sát mức dự phòng, không chỉ thời điểm mất link

| Tình huống | Ý nghĩa | Cảnh báo gợi ý |
|---|---|---|
| Replica link down kéo dài | Không nhận update từ primary | Warning/critical tùy read SLA, RPO |
| Primary chỉ còn 0 live replicas | Không còn bản sao online | **Critical về redundancy** nếu policy yêu cầu HA |
| Replica `master_sync_in_progress:1` lâu | Full sync hoặc initial sync chậm | Warning; nâng khi quá budget |
| Offset gap tăng liên tục | Replica không theo kịp tốc độ write | Warning trước khi vỡ RPO |
| ACK age tăng cùng link không khỏe | Mạng/replica có vấn đề | Điều tra network/CPU |
| Full resync liên tục | Backlog/network/restarts không ổn định | Warning/critical theo tác động |
| Replicas đều ở cùng AZ với primary | Correlated-failure risk | Alert cấu hình, không chờ outage |
| Replica read p99 tăng | Read clients bị ảnh hưởng | SLO alert, gắn với lag/CPU |
| Primary đổi vai trò bất ngờ | Có failover hoặc thao tác quản trị | Ghi event, kiểm tra RPO/RTO |

**Cảnh báo “0 replicas” cần đối chiếu số replicas mong muốn.** Hệ standalone chủ đích không có replica thì 0 là đúng cấu hình, còn dịch vụ yêu cầu HA với hai replicas thì mất replica đầu tiên cũng đáng cảnh báo sớm.

### 10.1. Không gộp lag của tất cả node thành một số

“Average replica lag 2 giây” có thể che một replica lag 30 giây và các replica còn lại 0 giây. Dashboard cần hiển thị **worst replica**, per-primary mapping, zone/role, last link change và dữ liệu đọc của app đang đi tới replica nào.

### 10.2. Tín hiệu nào quan trọng cho failover?

Một replica có link `up` nhưng đã lag nhiều và không đủ điều kiện promote, hoặc nằm cùng AZ với primary, không tạo ra HA thực. Đánh giá:

- Candidate còn sống ở failure domain khác?
- Replica đủ mới theo failover policy?
- Control plane (Sentinel/Cluster) có đủ quyền chọn ứng viên?
- Ứng dụng có thể kết nối primary mới từ mọi zone?
- Sau promotion, vùng còn lại có đủ CPU/RAM/network?

**Replication health + failover authority + client reachability** là ba lớp độc lập cần được quan sát.

## 11. Sentinel: giám sát control plane của nhóm primary–replica

Redis Sentinel theo dõi Redis primary và replicas, tham gia phát hiện lỗi, phối hợp failover khi đủ điều kiện và trả lời các máy khách về primary hiện hành của **logical master group**.

```text
               Sentinel S1 :26379
              /        |         \
        Sentinel S2   monitor    Sentinel S3
          :26380        |           :26381
                        |
              logical name "mymaster"
                        |
         Primary Redis A :16379
             |             |
         Replica B      Replica C
           :16380        :16381

Java client:
  hỏi Sentinel về "mymaster" -> tìm Redis primary hiện tại
  GET/SET/HSET trực tiếp tới Redis data node, không tới Sentinel
```

Sentinel có thể trả lời `PING` trong khi nhóm không đủ Sentinel để thực hiện failover; hoặc Sentinel đã công bố primary mới nhưng Java connection pool vẫn trỏ tới old primary. Vì vậy dashboard Sentinel không thể thay dashboard client.

### 11.1. Các lệnh quan sát quan trọng

Chạy **trên Sentinel process** (ví dụ cổng 26379), không phải trên Redis primary cổng 16379:

```bash
redis-cli -p 26379 PING
redis-cli -p 26379 SENTINEL masters
redis-cli -p 26379 SENTINEL master mymaster
redis-cli -p 26379 SENTINEL replicas mymaster
redis-cli -p 26379 SENTINEL sentinels mymaster
redis-cli -p 26379 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 26379 SENTINEL ckquorum mymaster
```

| Lệnh | Ý nghĩa | Điều không nên suy ra |
|---|---|---|
| `PING` | Sentinel process còn phản hồi | Failover có đủ quorum/majority |
| `SENTINEL masters` | Các primary groups Sentinel biết | Mỗi group đang được Java truy cập đúng |
| `SENTINEL master mymaster` | Trạng thái/flags/epoch nhóm | Group nhất thiết healthy ở mọi Sentinel |
| `SENTINEL replicas mymaster` | Replicas Sentinel thấy | Replicas đã nhận mọi write |
| `SENTINEL sentinels mymaster` | Các peers Sentinel đã biết | Mọi peer đang sống và có thể bỏ phiếu |
| `get-master-addr-by-name` | Endpoint primary mà Sentinel hiện nhận diện | Endpoint reachable từ Java hoặc không đổi tức thời |
| `SENTINEL ckquorum` | Kiểm tra điều kiện quorum/majority theo view hiện tại | Bảo đảm failover trong mọi mạng partition |

Không hardcode số phần tử phản hồi của `SENTINEL master` như một API luôn ổn định qua mọi Redis version/RESP implementation. Khi thu thập tự động, dùng client/exporter hiểu được cấu trúc và bảo tồn tên field đúng.

### 11.2. Quorum không giống số Sentinel đang trả PONG

Giả sử ba Sentinels S1/S2/S3 theo dõi `mymaster` với quorum=2:

- S1 trả PONG cho monitoring chưa chứng minh S1 thấy S2/S3.
- Đủ **quorum** để đánh dấu *objective down* không nhất thiết đồng nghĩa một phía có **majority** để bầu leader failover.
- Với ba Sentinels đủ thẩm quyền, majority thường là **hai**; nếu chỉ còn một Sentinel tách mạng, ứng dụng có thể vẫn hỏi địa chỉ cũ nhưng cluster không thể tự failover bình thường.
- Các process đặt trên cùng VM không tạo ra ba failure domains.

Sử dụng `SENTINEL ckquorum mymaster` trên nhiều Sentinels và bổ sung monitor mạng/peer reachability. Không dùng một kết quả bất biến làm cam kết rằng quorum sẽ còn đầy đủ khi AZ khác hỏng.

### 11.3. Các cờ trạng thái và mốc thời gian

Khi đọc `SENTINEL master mymaster` hoặc logs, lưu ý:

- `flags` có thể chứa các trạng thái như `s_down`, `o_down`, master/replica context.
- `down-after-milliseconds` là ngưỡng phát hiện lỗi cơ sở, **không phải RTO cuối cùng**.
- `failover-timeout` liên quan các giai đoạn/quản lý failover, không bảo đảm ứng dụng phục hồi đúng tại deadline này.
- `config-epoch` giúp phân biệt thế hệ cấu hình và primary change.
- Thông tin `num-slaves`/`num-other-sentinels` có thể cho biết topology Sentinel nhìn thấy, không chứng minh mọi node đó healthy.

Để tính thời gian lỗi, cần timestamp events và metric từ ứng dụng Java, không chỉ một snapshot command.

## 12. Sentinel events: ghi nhận chuỗi chuyển primary

Sentinel công bố các sự kiện trên Pub/Sub channels như:

```text
+sdown
-sdown
+odown
-odown
+try-failover
+elected-leader
+selected-slave
+promoted-slave
+switch-master
+failover-end
```

Tên và sự xuất hiện từng sự kiện phụ thuộc tình huống/phiên bản. Không mọi failover nhất thiết phát đúng từng dòng theo cùng thứ tự mà một người quan sát nhìn thấy.

### 12.1. Theo dõi thủ công trong lab

```bash
redis-cli -h 127.0.0.1 -p 26379 SUBSCRIBE +switch-master
```

Có thể dùng `PSUBSCRIBE *` trên Sentinel **chỉ khi** lab cô lập và thật sự cần quan sát tất cả events; trên môi trường thật subscription/logging cần giới hạn để tránh overhead và lộ thông tin topology. Nhấn Ctrl+C để thoát CLI.

Một payload `+switch-master` có dạng khái niệm:

```text
mymaster 127.0.0.1 16379 127.0.0.1 16380
```

Tức logical name, old host/port, new host/port. Địa chỉ mới là **vị trí Redis data node**, không phải nơi ứng dụng gửi mọi lệnh qua Sentinel như proxy.

### 12.2. Dựng timeline failover

```text
t0  Primary A mất khả năng phục vụ write
t1  S1 ghi +sdown
t2  Sentinel đạt +odown với đủ điều kiện
t3  Replica B được promote
t4  +switch-master A -> B
t5  Java Sentinel-aware client phát hiện topology mới
t6  Java SET/HSET thành công trên B
```

Tách:

\[
\mathrm{ControlPlaneFailover}=t_4-t_0
\]

\[
\mathrm{ClientWriteRecovery}=t_6-t_0
\]

Khoảng `t6−t4` giúp phát hiện client pool vẫn trỏ old primary, mạng/firewall không cho phép kết nối B hoặc TLS/ACL chưa sẵn sàng. Đồng hồ trên các máy phải được đồng bộ đủ tốt nếu dùng timestamp chéo host; ưu tiên trace/run ID và kiểm tra sai số clock.

### 12.3. Pub/Sub events không bền vững

Nếu monitoring bị ngắt đúng lúc `+switch-master` xảy ra, nó có thể **bỏ lỡ sự kiện**. Redis Pub/Sub không cung cấp replay lịch sử như durable event log. Vì vậy:

- Event listener là tín hiệu nhanh để refresh/topology audit.
- **Polling trạng thái Sentinel và client connection** vẫn cần khi muốn tính correctness.
- Nên ghi sự kiện vào hệ log/event lưu trữ riêng nếu cần audit sau incident.
- Không phụ thuộc chỉ vào `+switch-master` để Java tái kết nối.

### 12.4. Alert Sentinel phải theo impact

| Trạng thái | Cần ghi nhận | Severity gợi ý |
|---|---|---|
| Một Sentinel process chết, còn đủ điều kiện HA | Mất redundancy của control plane | Warning |
| `ckquorum` báo thiếu quorum/majority | Không thể tự failover an toàn | Critical nếu HA là yêu cầu |
| `+sdown` của primary | Có nghi ngờ lỗi từ một Sentinel | Alert có thời gian xác minh |
| `+odown` và chưa chọn được primary trong RTO | Failover bị chậm/bế tắc | Critical |
| `+switch-master` | Đã có primary change | Event, nâng thành incident nếu app write lỗi |
| Java vẫn gửi write tới old primary | Data plane chưa phục hồi | Critical theo write SLO |
| Sentinel reply một IP không reachable từ ứng dụng | Discovery address sai/NAT/TLS | Critical đối với app |

**Không tạo page nghiêm trọng cho mọi `+sdown` ngắn** nếu môi trường có network jitter và control plane phục hồi trong error budget; nhưng cũng không im lặng khi quorum mất lâu mà Redis primary hiện vẫn healthy, vì sự cố tiếp theo sẽ không được failover.

## 13. Cảnh báo Sentinel theo *desired topology* và failure domains

Theo dõi:

1. Số Sentinel processes mong muốn và thực tế đang reachable.
2. Vị trí AZ/host của từng Sentinel, không chỉ count.
3. Peer discovery và khả năng giao tiếp giữa Sentinels.
4. `ckquorum` từ nhiều vantage points.
5. Replica candidates: số lượng, freshness, `replica-priority` theo cấu hình.
6. Địa chỉ primary trả về có reachable từ Java ở từng AZ.
7. Thời gian từ primary failure đến Java first successful write.
8. Old primary khi rejoin có được reconfigure làm replica đúng không.
9. Lệnh write bị timeout/unknown outcome có được reconciliation không.

### 13.1. Quorum có thể mất trong lúc data path vẫn xanh

```text
Redis A primary: PONG, SET OK
Sentinel S1: PONG
Sentinel S2: DOWN
Sentinel S3: DOWN
```

Một hệ thống chỉ dùng HTTP health có thể báo xanh, nhưng **khả năng tự phục hồi trước lỗi primary tiếp theo đã suy giảm nghiêm trọng**. Đây là lý do phải tách alert “hiện dịch vụ mất” khỏi alert “không còn fault tolerance”.

### 13.2. Cẩn trọng với announced addresses và ACL

Sentinel trả `127.0.0.1` có thể hợp lệ trong lab cùng một host nhưng sai khi Java chạy trong container khác. Monitor nên thử **discovery rồi kết nối data endpoint từ mạng ứng dụng**; chỉ chạy truy vấn từ host Sentinel chưa đủ. Nếu Sentinel và Redis có ACL/TLS riêng, đo lỗi auth ở cả hai hop, không lưu password/raw secret trong logs/metrics.

### 13.3. Không dùng quản trị thay cho quan sát

Các lệnh như `SENTINEL FAILOVER`, `SENTINEL RESET` hoặc `REPLICAOF NO ONE` làm thay đổi topology. Chúng **không** phải lệnh health check. Trong runbook hãy đọc trạng thái và xác minh dữ liệu trước; chỉ người có quyền và phương án fencing/recovery mới được can thiệp.

## 14. Runbook ngắn: Sentinel phát hiện lỗi nhưng ứng dụng chưa phục hồi

Tình huống: Sentinel đã phát `+switch-master`, nhưng Java nhận `READONLY`/timeout.

1. Truy vấn `get-master-addr-by-name` ở ít nhất hai Sentinel còn khỏe.
2. Kiểm tra `ROLE`/`INFO replication` tại **endpoint mới** từ đúng mạng Java chạy.
3. Kiểm tra DNS/announced host, routing, firewall, TLS certificate và credentials data node.
4. Kiểm tra Lettuce/Jedis/Spring connection factory có **Sentinel-aware** hay vẫn dùng hardcoded primary.
5. Kiểm tra pool có loại stale sockets và refresh topology sau `READONLY` hay không.
6. Đo first successful write và tỷ lệ lỗi theo thời gian; không chỉ xem Sentinel event.
7. Phân loại requests `INCR`/`XADD` bị timeout: kết quả có thể không rõ, **không replay mù**.
8. Khi phục hồi, ghi RTO thực tế, đánh giá write loss theo source of truth và bổ sung kiểm thử.

Không kết luận “failover thành công nên không mất dữ liệu”. Redis replication mặc định bất đồng bộ; một write primary từng ACK có thể chưa có trên replica được promote.

## 15. Redis Cluster: giám sát slots và trạng thái toàn cụm

Redis Cluster phân bố keyspace thành **16.384 hash slots**, đánh số 0–16383. Mỗi primary được gán những slots nhất định và có thể có một hoặc nhiều replica. Cluster không phải một primary đơn lẻ mà mọi GET/SET đi tới cùng host.

```text
              Redis Cluster (16384 slots)
               /          |          \
         Primary A     Primary B     Primary C
        slots 0-5460  5461-10922   10923-16383
             |             |             |
          Replica A     Replica B      Replica C
             |             |             |
                Cluster bus / gossip

Java Cluster-aware client:
  key -> slot -> primary đang sở hữu slot
  khi failover/reshard -> refresh topology + redirect
```

### 15.1. CLUSTER INFO

Trên **Redis Cluster data node**:

```bash
redis-cli -h 127.0.0.1 -p 7000 CLUSTER INFO
```

Ví dụ đầu ra minh họa:

```text
cluster_state:ok
cluster_slots_assigned:16384
cluster_slots_ok:16384
cluster_slots_pfail:0
cluster_slots_fail:0
cluster_known_nodes:6
cluster_size:3
cluster_current_epoch:42
cluster_my_epoch:40
```

| Field | Ý nghĩa | Bẫy quan sát |
|---|---|---|
| `cluster_state` | Đánh giá trạng thái cluster theo node đang hỏi | `ok` không có nghĩa mọi replica dự phòng còn khỏe |
| `cluster_slots_assigned` | Số slots được gán owner | 16384 chưa chứng minh tất cả phục vụ được |
| `cluster_slots_ok` | Slots khỏe theo view node | Cần xác nhận trên nhiều nodes |
| `cluster_slots_pfail` | Slots gắn với node bị nghi lỗi | PFAIL có thể là quan sát cục bộ |
| `cluster_slots_fail` | Slots gắn với node bị đánh dấu FAIL | Có thể mất availability/đang failover |
| `cluster_known_nodes` | Tổng nodes node đang biết | Có thể bao gồm node không khỏe |
| `cluster_size` | Số primary groups giữ slots theo view cluster | Không phải tổng primary + replica |
| `cluster_current_epoch` | Epoch cấu hình cluster | Phục vụ phân tích topology changes |
| `cluster_my_epoch` | Epoch gắn với node hiện tại | Không phải application transaction version |

Trong network partition, hai nodes có thể có các góc nhìn chưa hội tụ. Không dùng một `CLUSTER INFO` duy nhất để tuyên bố mọi node đang đồng ý về toàn bộ topology.

### 15.2. Cluster healthy không đồng nghĩa còn đủ HA

Ví dụ Primary A đang giữ slots và sống, nhưng Replica A vừa chết:

```text
cluster_state:ok
cluster_slots_ok:16384
```

Cluster vẫn phục vụ requests trên các slots, nhưng A **không còn bản sao dự phòng**. Nếu A tiếp tục chết, shard đó có nguy cơ không thể tự failover. Dashboard cần thêm **replica count per primary**, lag, AZ placement và cảnh báo mất redundancy.

### 15.3. cluster-require-full-coverage

Với `cluster-require-full-coverage yes`, mất khả năng phục vụ một phần slots có thể khiến toàn cluster không nhận các commands thông thường theo chính sách. Với `no`, Cluster có thể tiếp tục phục vụ **slots còn được phục vụ** khi chỉ thiếu coverage.

**Không nhầm với quorum:** `cluster-require-full-coverage no` không tạo lại dữ liệu slots mất, không cho phép minority partition ghi mãi, và không thay thế nguyên tắc majority/election.

Alert nên phân biệt:

- **Full outage:** data plane không ghi/đọc được phần lớn workload vì Cluster state/quorum.
- **Partial outage:** chỉ những slots/shards cụ thể lỗi, với impact theo user/key family.
- **Degraded redundancy:** mọi slots còn phục vụ nhưng một số primary không có replica.

### 15.4. Chỉ báo p99 theo shard

Nếu 80% traffic vào Primary A, tổng average latency có thể che Primary B/C khỏe và A bão hòa. Theo dõi p99, error, CPU, bytes và client redirects theo **bounded shard group**. Không gắn một label cho từng Redis key/user ID.

## 16. CLUSTER NODES, SHARDS và khả năng failover

### 16.1. CLUSTER NODES

```bash
redis-cli -p 7000 CLUSTER NODES
```

Một dòng có dạng khái quát:

```text
node-id host:port@bus-port flags master-id ping-sent pong-recv epoch link-state slots
```

Đừng suy role từ số thứ tự dòng hoặc port. Đọc `flags`, `master-id`, assigned slots và epoch.

| Flag | Diễn giải | Cần làm |
|---|---|---|
| `master` | Primary theo node view | Xác định slots và replicas của nó |
| `slave` | Replica (legacy protocol name) | Xác định upstream master ID và sức khỏe replication |
| `myself` | Chính node trả lời | Không nhầm với primary duy nhất |
| `fail?` | PFAIL (possible failure) | Đối chiếu nhiều node, network và timeout |
| `fail` | FAIL theo thông tin cluster | Xác minh slot coverage và failover |
| `handshake` | Node đang được giới thiệu/kết nối | Theo dõi join progress |
| `noaddr` | Chưa biết địa chỉ phù hợp | Xem announce/network/discovery |
| `nofailover` | Replica không được phép tự failover theo cấu hình | Cảnh báo thiếu ứng viên nếu là replica duy nhất |

**PFAIL khác FAIL**: PFAIL là nghi ngờ từ một node, FAIL cần các điều kiện báo cáo/lý giải theo giao thức Cluster. Không tự promote replica chỉ vì một node xuất hiện `fail?`; quá trình election có yêu cầu về majority primaries.

### 16.2. CLUSTER SHARDS và CLUSTER SLOTS

```bash
redis-cli -p 7000 CLUSTER SHARDS
redis-cli -p 7000 CLUSTER SLOTS
```

`CLUSTER SHARDS` (Redis 7.0+) trình bày nhóm shard, slots, nodes/roles và thông tin liên quan; `CLUSTER SLOTS` trả topology theo slot ranges, phục vụ routing. Với Redis version không hỗ trợ `SHARDS`, dùng `SLOTS`/`NODES` theo API sẵn có.

Các reply có thể là cấu trúc RESP nested; **không tự viết parser theo “dòng thứ ba luôn là primary”**. Dùng exporter hoặc client library được kiểm thử.

### 16.3. Thiết kế bảng owner theo slot group

| Shard | Primary ID | Slots | Replicas | AZ primary | AZ replicas | Health |
|---|---|---|---|---|---|---|
| A | id-A | 0–5460 | id-A1 | AZ-1 | AZ-2 | Healthy |
| B | id-B | 5461–10922 | id-B1 | AZ-2 | AZ-3 | Healthy |
| C | id-C | 10923–16383 | id-C1 | AZ-3 | AZ-1 | Healthy |

Đây là topology **mẫu**, không phải kết quả lệnh. Trong production, tự cập nhật bảng từ discovery và inventory AZ; theo dõi khi primary được promote. Đừng coi `id-A` hoặc hostname cố định đại diện cho vai trò primary mãi mãi.

### 16.4. Điều kiện có ứng viên không đủ để bảo đảm failover

Redis Cluster cần majority primary votes để elect replica hợp lệ trong auto failover. Một replica còn sống nhưng bị partition khỏi majority, lag quá nhiều theo policy, hoặc bị cấm failover **có thể không được promote**.

Một alert “primary down” nên có các nhánh:

1. Có replica candidate đủ khỏe không?
2. Có majority primary votes không?
3. Slots đang ở PFAIL, FAIL hay đã được gán primary mới?
4. Client đã cập nhật topology và gửi write thành công chưa?
5. Những nodes còn sống có đủ capacity sau failover không?

### 16.5. Quan sát configuration epoch và old primary

Sau failover, cluster có thể quảng bá chủ sở hữu slots và config epoch mới. Old primary khi rejoin có thể trở thành replica. Cần kiểm tra:

- Không có hai endpoint mà Java tiếp tục coi là writable owner cho cùng slot.
- Role/epoch hội tụ khi mạng phục hồi.
- Old primary không ghi độc lập ngoài topology.
- Những writes đã ACK nhưng chưa replicate cần được đối soát nếu nghiệp vụ yêu cầu.

Cluster replication chủ yếu bất đồng bộ, **không tự hợp nhất** business conflicts như CRDT/multi-primary database.

## 17. Cluster bus, network và góc nhìn theo failure domain

Redis Cluster dùng cluster bus giữa các nodes để trao đổi gossip, failure reports và thông tin điều phối. Cổng bus mặc định thường là **data port + 10000** (ví dụ 7000 → 17000) nếu không cấu hình port riêng.

### 17.1. Redis PING không đủ

Một Redis node có thể trả PING trên cổng dữ liệu trong khi:

- Không liên lạc được với các cluster peers trên bus.
- Đang nằm ở minority partition.
- Slot ownership chưa hội tụ.
- Client không reach được các host/port được quảng bá qua `MOVED`.
- Không còn replicas theo policy.

Do đó monitor cần kết hợp `CLUSTER INFO`, `CLUSTER NODES`, cluster bus TCP health và application-level requests.

### 17.2. Giám sát AZ placement

```text
AZ-1: Primary A + Replica C
AZ-2: Primary B + Replica A
AZ-3: Primary C + Replica B
```

Đây là một bố trí vòng chéo cho ba shards, giúp tránh mất primary và replica cùng shard khi một AZ ngừng hoạt động. Dù vậy cần đo:

- CPU/network/memory trên AZ còn lại sau promotion.
- Replicas ở vùng khác thực sự đủ mới để elect.
- Majority có tiếp tục được duy trì?
- Java apps trong từng AZ kết nối được endpoint mới?
- Số bản sao mỗi shard **sau** AZ loss là bao nhiêu?

Trong Kubernetes, hai pods khác tên nhưng cùng node/AZ không tạo ra hai failure domains. Monitor placement bằng inventory labels ổn định, không suy ra từ tên pod.

### 17.3. Cảnh báo split-brain phải đi cùng bằng chứng

Hai nodes có thể báo role master trong một cluster hoàn toàn khỏe vì **mỗi node sở hữu slots khác nhau**. Điều kiện nguy hiểm là xung đột ownership/epoch/clients đối với **cùng hash slots**, không phải “có nhiều role master”.

Một detector phải so **slot ranges + primary node IDs + epochs qua nhiều views**, và cần tránh kết luận sai trong giai đoạn resharding khi một slot đang migrating/importing.

## 18. Ứng dụng Java: MOVED/ASK/READONLY là tín hiệu quan sát

Cluster-aware client như Lettuce `RedisClusterClient` hoặc Jedis Cluster client quản lý slot routing và có thể refresh topology. Trong quá trình resharding/failover, ứng dụng có thể gặp:

```text
MOVED slot host:port       -> node hiện tại không giữ slot
ASK slot host:port         -> chuyển tiếp tạm khi resharding; cần ASKING
CLUSTERDOWN               -> cluster không phục vụ theo state/policy
TRYAGAIN                  -> tình trạng tạm thời liên quan xử lý cluster
READONLY                  -> write tới node không writable
Timeout/connection reset  -> outcome command có thể không rõ
```

### 18.1. Đếm redirects không đủ

`MOVED` tăng trong một đợt resharding có kế hoạch có thể là bình thường nếu client refresh nhanh và HTTP SLO vẫn đạt. Nhưng `MOVED` lặp vô hạn cùng endpoint cũ và p99 tăng có thể chỉ ra lỗi slot cache hoặc announced address.

Theo dõi ít nhất:

| Metric ứng dụng | Tác dụng |
|---|---|
| Redis command latency p50/p95/p99 theo command/key family | Hiểu request nào bị ảnh hưởng |
| `MOVED` / `ASK` count & rate | Đo topology churn/resharding |
| `CLUSTERDOWN` / `TRYAGAIN` / `READONLY` rate | Phân loại failure |
| Topology refresh count và nguyên nhân | Client có phản ứng đúng? |
| Reconnection success/failure & duration | RTO client |
| Request deadline/timeout/queue depth | Tránh retry storm |
| Unknown-result writes | Cần đối soát và chống trùng |
| First successful write after failover | Đo recovery người dùng thực |

### 18.2. Không retry mọi lệnh như nhau

Nếu Java gửi `INCR`, server có thể đã tăng counter rồi connection mất trước reply. Khi client retry qua primary mới, kết quả có thể bị tăng hai lần; nếu write cũ không đến replica mới, có thể có write loss. Phải dùng **request ID/idempotency/ledger** với dữ liệu quan trọng.

`GET` thường dễ retry hơn trong phạm vi freshness policy. `SET key value EX ttl` cũng không idempotent tuyệt đối khi TTL thay đổi hoặc có concurrent writers. Monitor nên phân biệt `operation_class=read/idempotent_write/non_idempotent_write`, không gắn raw keys làm labels.

### 18.3. Thử nghiệm synthetic probe theo shard

Nếu chỉ probe một key thuộc Primary A, Primary B bị lỗi có thể không bị phát hiện. Trên staging, có thể chọn một key lab (TTL) cho **mỗi shard**, xác định slot qua:

```bash
redis-cli -p 7000 CLUSTER KEYSLOT 'lab:observe:{A}:health'
redis-cli -p 7000 CLUSTER KEYSLOT 'lab:observe:{B}:health'
redis-cli -p 7000 CLUSTER KEYSLOT 'lab:observe:{C}:health'
```

**Lưu ý:** hash tags A/B/C không tự đảm bảo trúng mỗi shard khác nhau. Phải kiểm tra slot ownership hiện tại và chọn key tương ứng. Trong production, chỉ phát write probes khi có quyền, TTL giới hạn, tần suất thấp và không ảnh hưởng source of truth.

## 19. Liên kết Redis health với SLI/SLO, RPO và RTO nghiệp vụ

Không có một con số “Redis healthy 100%” áp dụng cho mọi workload. Cache bài học, phiên đăng nhập, điểm xếp hạng và event stream có rủi ro khác nhau khi Redis lỗi.

### 19.1. Những chỉ số hướng người dùng

| Nhu cầu | SLI phù hợp | Vì sao Redis metric chưa đủ |
|---|---|---|
| Mở khóa học nhanh | HTTP p95/p99, error rate | GET Redis có thể nhanh nhưng cache miss làm DB chậm |
| Lưu tiến độ | Tỉ lệ xác nhận write, unknown-result writes | Redis SET OK chưa đồng nghĩa workflow end-to-end commit |
| Đọc quyền truy cập | Freshness và authorization correctness | Replica stale có thể giữ quyền cũ |
| Leaderboard | Latency ZRANGE và độ mới được chấp nhận | Sorted Set replica lag ảnh hưởng điểm |
| Nhận sự kiện học tập | End-to-end event lag, pending, ACK/duplicates | `XADD` thành công chưa chứng minh consumer đã xử lý |
| Dịch vụ sau failover | Time-to-first-success, error budget | Redis election thành công chưa bảo đảm Java reconnect |

Trong báo cáo, **tách SLO giao diện/API** và **sức khỏe Redis dependency**. Khi mất Redis cache, API có thể vẫn phục vụ từ database nhưng chậm; khi mất Redis session authoritative, có thể không phục vụ được dù DB vẫn khỏe.

### 19.2. RPO: thước đo mất dữ liệu được phép

**Recovery Point Objective (RPO)** là mức tổn thất dữ liệu chấp nhận khi có sự cố. Thường được mô tả theo thời gian hoặc số event/bản ghi kinh doanh.

Không suy RPO trực tiếp từ:

- `aof_enabled:1` hoặc `rdb_last_bgsave_status:ok`.
- `master_link_status:up`.
- Redis `WAIT 1 1000` trả 1.
- Sentinel đã phát `+switch-master`.
- Cluster đã báo `cluster_state:ok`.

Muốn có bằng chứng, dùng các write event IDs/versions từ nguồn có thẩm quyền, diễn tập restore/failover và **đối soát dữ liệu còn lại**. Redis replication mặc định bất đồng bộ; failover không bảo đảm RPO=0.

### 19.3. RTO: ứng dụng thực sự phục hồi lúc nào?

**Recovery Time Objective (RTO)** là khoảng gián đoạn chấp nhận. Ví dụ:

```text
t0  primary chết
t1  Sentinel/Cluster xác định sự cố
t2  primary mới được promote
t3  topology được quảng bá
t4  Java client connect/auth xong
t5  request ghi thuộc shard bị lỗi thành công
```

RTO phục vụ người dùng được đo đến `t5`, không chỉ tới `t2`. Nếu Redis đã promote sau 8 giây nhưng connection pool cần thêm 22 giây để làm mới, user-facing write recovery khoảng 30 giây.

### 19.4. Error budget và multiwindow alerts

Một SLO HTTP availability có thể được giám sát qua các cửa sổ ngắn và dài để phân biệt incident cấp tính với lỗi nền liên tục. Đối với Redis, thêm **infrastructure risk alerts** không nhất thiết đã gây user errors, chẳng hạn một shard mất replica. Không page cùng severity chỉ dựa một spike `PFAIL` ngắn nếu không ảnh hưởng đến SLO.

Ví dụ mục tiêu (chỉ minh họa):

```text
API course page:
  p99 < 200ms tại peak
  error ratio < 0.1% theo khoảng đánh giá

Redis topology:
  mọi shard có >= 1 replica trên failure domain khác
  client failover recovery < 30s khi mất 1 primary (staging-tested)

Persistence:
  AOF/RDB policy khớp desired state
  backups có restore exercise định kỳ
```

Các mục tiêu phải được sản phẩm và đội vận hành thông qua; không có Redis default nào tự quy định “RTO luôn 30 giây”.

## 20. Từ redis-cli đến metrics collector: cách thu thập không tự phá hệ

### 20.1. Thứ tự ưu tiên nguồn dữ liệu

1. Redis `INFO persistence`, `INFO replication`, `INFO stats`/`commandstats` và `ROLE` cho server states.
2. Sentinel `SENTINEL ...` cho nhóm primary–replica được Sentinel quản lý.
3. Redis Cluster `CLUSTER INFO/NODES/SHARDS` cho slot ownership và membership.
4. Client library metrics/traces cho latency, redirect, timeout, cache, first-success.
5. System metrics (node/container/disk/network) cho underlying resource.
6. Event/log/backup jobs cho failure timeline và restore evidence.

Công cụ như redis_exporter, RedisInsight, Prometheus/Grafana, OpenTelemetry, Micrometer có thể hỗ trợ tùy môi trường, nhưng **không phải trường INFO nào cũng biến thành cùng một tên Prometheus metric trên mọi exporter**. Phải xác nhận phiên bản exporter và mapping.

### 20.2. Tránh scrape quá dày hoặc commands tốn chi phí

Thu thập `INFO` và topology ở chu kỳ hợp lý, ví dụ 15–60 giây tùy SLO/kích thước hệ, trong khi client-side failure counters có thể xuất ngay trong request path. Không chạy `CLUSTER NODES`, `MONITOR`, `KEYS *` hoặc deep SCAN trên mọi node mỗi 100 ms để “quan sát thời gian thực”.

**Không lấy MONITOR làm hệ thống thu metrics sản xuất**: nó có thể tạo overhead lớn và lộ keys/payloads. Nếu cần chẩn đoán sâu, giới hạn thời gian, quyền, sampling và ràng buộc bảo mật.

### 20.3. Counter, gauge và timestamp khác nhau

| Loại | Ví dụ | Cách xử lý |
|---|---|---|
| Counter | `aof_delayed_fsync`, `expired_keys`, `total_commands_processed` | Dùng Δ/rate; xử lý reset khi restart |
| Gauge | `connected_slaves`, `cluster_slots_ok`, `aof_rewrite_in_progress` | So với desired state/threshold |
| Timestamp | `rdb_last_save_time` | Lấy current time − event time; xét policy |
| String state | `master_link_status:up/down`, `aof_last_write_status` | Chuẩn hóa 1/0 hoặc state labels ổn định |
| Event | Sentinel `+switch-master`, failover logs | Ghi timestamp, correlation ID, node/epoch |
| Histogram | Java Redis client latency, HTTP request latency | Đo percentile đúng cách, bao gồm failures riêng |

Nếu exporter reset counter do Redis restart, dùng metric rate/increase có khả năng nhận biết reset; không tự trừ hai samples một cách mù quáng rồi báo âm hoặc spike ảo.

### 20.4. Collector mất kết nối không đồng nghĩa Redis chắc chắn chết

Một scrape `up=0` có thể do:

- Redis thực sự unreachable.
- Collector/Prometheus endpoint bị mất mạng.
- ACL/TLS credentials sai.
- Collector quá tải hoặc timeout quá ngắn.
- Vantage point không thể reach riêng một AZ.

**Cần alert “telemetry missing” riêng** và xác minh qua nhiều vantage points trước khi kết luận Redis đang down. Mất hoàn toàn telemetry cũng là một sự cố cần xử lý, nhưng không nên tự gây failover chỉ vì exporter lỗi.

### 20.5. Ví dụ schema metric do nhóm tự định nghĩa

```text
learning_redis_node_up{deployment,instance,az,role} 0|1
learning_redis_aof_write_healthy{deployment,instance} 0|1
learning_redis_aof_delayed_fsync_total{deployment,instance}
learning_redis_rdb_last_success_timestamp_seconds{deployment,instance}
learning_redis_replica_link_up{deployment,instance,upstream} 0|1
learning_redis_replication_offset_gap_bytes{deployment,upstream,replica}
learning_redis_sentinel_quorum_healthy{deployment,master_name} 0|1
learning_redis_cluster_slots_ok{deployment,instance}
learning_redis_cluster_slots_fail{deployment,instance}
learning_redis_primary_replicas_online{deployment,primary_id}
learning_redis_client_write_errors_total{service,type}
learning_redis_client_failover_recovery_seconds{service,group}
```

**Đây là tên metrics tự đề xuất**, không phải tên chính thức trong INFO hoặc tên chắc chắn do một Redis exporter cụ thể phát ra. Khi triển khai, hãy map có kiểm thử từ fields/commands tương ứng và document các trường biến đổi sau failover.

### 20.6. PromQL minh họa — chỉ khi collector cung cấp series tương ứng

```promql
# RDB success timestamp quá 20 phút; chỉ dùng với instance có RDB policy.
(time() - learning_redis_rdb_last_success_timestamp_seconds) > 1200

# Fsync bị chậm trong cửa sổ 5 phút (metric do collector xuất).
increase(learning_redis_aof_delayed_fsync_total[5m]) > 0

# Primary không có replica online; chỉ alert nếu policy yêu cầu replica.
learning_redis_primary_replicas_online == 0

# Cluster có slots fail theo ít nhất một view node.
max by (deployment) (learning_redis_cluster_slots_fail) > 0
```

Các biểu thức chỉ minh họa **logic alert trên metric namespace tự đặt**. Cần bổ sung scoping theo deployment/desired policy, `for` duration, silences, absence detection, exporter version và điều kiện tránh false positives trước khi dùng trong hệ thật.

### 20.7. Tại sao tính rate theo node ID tốt hơn chỉ host/role?

Role primary/replica thay đổi sau failover. Nếu lưu metric `redis_latency{role="primary"}` mà không có node identity, lúc role chuyển, biểu đồ có thể ghép dữ liệu từ hai hosts khác nhau thành một chuỗi và che thời điểm đổi primary.

Lưu stable node/instance ID, process start time, upstream/master name, AZ, slot owner và config epoch theo topology. Khi node thực sự bị thay thế, báo cáo phải ghi lại mapping để có thể điều tra trước/sau failover.

## 21. Thiết kế dashboard để trả lời câu hỏi vận hành

Một dashboard tốt phải cho phép on-call trả lời trong vài chục giây: **người dùng bị lỗi gì, node/shard nào, dữ liệu còn an toàn không và control plane có thể tự phục hồi không?**

### 21.1. Dashboard tổng quan

<text>Ý tưởng bố cục (bảng là thiết kế, không phải dashboard đã triển khai):</text>

| Hàng | Panel | Nội dung chính |
|---|---|---|
| 1 | User impact | HTTP availability, write success rate, p95/p99, Redis dependency errors |
| 1 | Topology status | Primary/replica mapping, Sentinel masterName hoặc Cluster shards |
| 2 | Persistence | AOF/RDB healthy, last successful snapshot/rewrite, disk headroom |
| 2 | Replication | Worst gap, link downs, full sync count, replicas per primary |
| 3 | Control plane | Sentinel quorum/last switch hoặc Cluster slots ok/pfail/fail |
| 3 | Java clients | READONLY/MOVED/ASK/CLUSTERDOWN, reconnect, unknown writes |
| 4 | Resources | Per-node CPU, RSS, disk I/O, network, event-loop/GC nếu cần |
| 4 | Incident timeline | Alerts, failover events, deploys, backup jobs, recovery times |

Không gom chung metrics thuộc Sentinel và Cluster trên cùng một deployment nếu topology thực chỉ sử dụng một trong hai. Có thể dùng dashboard template với selector `mode=sentinel|cluster` để hiện đúng panel.

### 21.2. Persistence dashboard

Các panel nên có:

1. Desired persistence policy: RDB/AOF enabled, fsync policy, backup cadence.
2. RDB last save timestamp và tuổi snapshot thành công.
3. RDB/AOF status, duration của save/rewrite và số lần lỗi.
4. AOF delayed fsync increments, pending fsync work và disk latency.
5. Disk free, bytes growth, RSS/fragmentation và fork latency.
6. Restore test gần nhất: kết quả, ngày thực hiện và tính toàn vẹn dữ liệu.

Đừng hiển thị chỉ một ô “AOF OK” màu xanh: nó không phản ánh snapshot age, disk capacity hoặc backup restoreability.

### 21.3. Replication dashboard

Nên có bảng dạng:

| Primary | Replica | AZ | Link | Offset gap | ACK age | Sync | Read p99 |
|---|---|---|---|---:|---:|---|---|
| P1 | R1 | B | up | 2 KiB | 1s | steady | 3ms |
| P1 | R2 | C | up | 20 MiB | 3s | catching up | 25ms |
| P2 | R3 | A | down | unknown | unavailable | disconnected | timeout |

**Toàn bộ số liệu là ví dụ.** “unknown” khi link down tốt hơn việc hiển thị giả `0` offset gap rồi khiến on-call tưởng không lag. Kèm sparkline trends để thấy replica đang bắt kịp hay tụt dần.

### 21.4. Sentinel dashboard

Với mỗi master group:

- Current primary host/port và thời điểm chuyển gần nhất.
- Kết quả `ckquorum` từ các Sentinel quan sát.
- Reachability và AZ của S1/S2/S3.
- `sdown/odown` events và event switch-master.
- Replica candidates và trạng thái sync.
- Client write readiness sau promotion, reconnect duration và READONLY rate.

Nếu dashboard có nút dẫn đến lệnh thay đổi topology, phải phân quyền riêng; trang monitor mặc định nên chỉ đọc.

### 21.5. Cluster dashboard

- `cluster_slots_assigned/ok/pfail/fail` ở nhiều nodes.
- Số primary/replica, mappings và location qua AZ.
- Những shards có **0 live replicas**.
- Flags `fail?`/`fail` và configuration epochs.
- Per-shard read/write p99, commands/s, bytes, CPU/RSS.
- Client MOVED/ASK/CLUSTERDOWN/TRYAGAIN/READONLY và refresh.
- Mất coverage theo thời gian và số HTTP requests thuộc shard lỗi.

Hiển thị tổng 16.384 slots có coverage có thể tạo cảm giác “100%” trong khi một shard đang mất replica, vì vậy dự phòng phải là một panel độc lập.

## 22. Alert design: chia severity theo *ảnh hưởng* và *mức dự phòng*

Alert không nên chỉ là biểu thức ngưỡng. Mỗi alert cần:

1. **What:** tình trạng cụ thể, node/group/shard.
2. **Why it matters:** ảnh hưởng user, mất redundancy hay rủi ro durability.
3. **Evidence:** metrics/events và thời gian quan sát.
4. **Owner:** đội chịu trách nhiệm, người liên hệ escalation.
5. **Next step:** runbook đọc trạng thái, tuyệt đối tránh lệnh phá hoại trong thông báo.
6. **Recovery condition:** bằng chứng nào để tắt alert.

### 22.1. Ma trận cảnh báo gợi ý

| Điều kiện | Severity minh họa | Dấu hiệu phụ cần quan sát |
|---|---|---|
| AOF write error với dữ liệu cần durable | Critical | Redis write errors, storage logs, disk |
| Snapshot cuối quá cũ so với RDB policy | Warning/Critical theo RPO | Changes count, lịch snapshot, AOF state |
| Disk dự báo cạn trước ngưỡng xử lý | Warning → Critical | Growth rate, rewrite/snapshot cần headroom |
| Primary mất tất cả replicas khi HA bắt buộc | Critical về redundancy | AZ, replica health, lag |
| Replica link down kéo dài | Warning → Critical | Read SLA, backlog window, last ACK |
| Full resync lặp và tăng p99 | Warning | Network/RAM/RDB/CPU |
| Sentinel `ckquorum` thất bại | Critical về HA | Peer network, AZ |
| Sentinel failover xảy ra nhưng Java write vẫn lỗi | Critical về availability | READONLY/timeout, endpoint/auth |
| Cluster slots fail/uncovered | Critical hoặc partial outage | Full-coverage policy và business impact |
| Cluster `fail?` xuất hiện chớp nhoáng | Info/Warning | Peer views, network flaps |
| Java `CLUSTERDOWN` rate tăng | Critical nếu vượt SLO | Cluster INFO, majority, slots |
| Một shard CPU cao, p99 tăng | Warning/critical theo SLO | Hot key, payload, commandstats |
| Exporter mất scrape | Telemetry warning | Collector/network/auth trước khi suy Redis chết |

Severity phải gắn với **deployment policy**. Cache disposable không nhất thiết page ngay vì AOF disabled. Với kho lưu state không thể tái dựng, việc AOF disabled trái chính sách lại là vấn đề nghiêm trọng.

### 22.2. Khoảng giữ điều kiện và tránh alert flapping

- Dùng `for` duration để loại nhiễu ngắn ở các chỉ số như link down, PFAIL hoặc delayed fsync.
- Dùng multiple windows để bắt sự cố cấp tính và suy giảm lâu dài.
- Với lỗi write-path hoặc disk critical, không trì hoãn vượt thời gian có thể cứu sự cố.
- Với planned maintenance, gắn change window/owner và silence **có thời hạn**, tránh che incidents ngoài phạm vi.
- Nhóm các alerts con về một incident topology thay vì page on-call hàng chục lần cho cùng một failover.

### 22.3. Tránh alert dựa trên những số liệu không tương đương

**Sai:** “replica lag 1s = dữ liệu tối đa trễ 1s” chỉ từ field ACK age.

**Sai:** “cluster_state ok = mọi shard còn replica”.

**Sai:** “AOF enabled = RPO zero”.

**Sai:** “Sentinel PONG = đủ quorum để promote”.

**Sai:** “Exporter up = Java có thể SET”.

**Đúng:** kết hợp những metrics này với **mô hình failure cụ thể và synthetic/application evidence**.

### 22.4. Alert message nên có hành động rõ ràng

Ví dụ một nội dung cảnh báo có thể là:

> Redis Cluster deployment learning-cache: shard B không còn replica online 6 phút; primary vẫn phục vụ slots 5461–10922. Ảnh hưởng hiện tại: chưa có HTTP 5xx tăng, nhưng mất dự phòng. Kiểm tra CLUSTER NODES, INFO replication, AZ placement và kế hoạch rebuild replica; không ép failover.

Khác với “Redis unhealthy!”, cảnh báo này giúp đội vận hành tránh thực hiện một lệnh nguy hiểm trong sự cố chưa rõ nguyên nhân.

## 23. Bộ lệnh đọc trạng thái an toàn cho on-call

Các lệnh bên dưới là **mẫu dùng trên lab hoặc endpoint được cấp quyền quan sát**. Trước khi chạy trên hệ thật, xác minh deployment, cổng, TLS/ACL và quy định bảo mật. Không sao chép password vào shell history hoặc screenshot.

### 23.1. Redis data node (ví dụ localhost:16379)

```bash
redis-cli -h 127.0.0.1 -p 16379 PING
redis-cli -h 127.0.0.1 -p 16379 ROLE
redis-cli -h 127.0.0.1 -p 16379 INFO persistence
redis-cli -h 127.0.0.1 -p 16379 INFO replication
redis-cli -h 127.0.0.1 -p 16379 INFO memory
redis-cli -h 127.0.0.1 -p 16379 INFO stats
redis-cli -h 127.0.0.1 -p 16379 SLOWLOG LEN
redis-cli -h 127.0.0.1 -p 16379 LATENCY LATEST
```

Không áp dụng câu “PING PONG” làm kết luận cuối. Nếu các lệnh `INFO` báo tình trạng bất thường, đối chiếu log/server storage metrics, đánh giá command p99 từ ứng dụng.

### 23.2. Replica (ví dụ localhost:16380)

```bash
redis-cli -h 127.0.0.1 -p 16380 ROLE
redis-cli -h 127.0.0.1 -p 16380 INFO replication
redis-cli -h 127.0.0.1 -p 16380 INFO persistence
```

Nếu replica link down, kiểm tra `master_host/master_port`, trạng thái sync, credential/tls tới upstream và network từ **chính host replica**, không chỉ từ laptop.

### 23.3. Sentinel (ví dụ localhost:26379)

```bash
redis-cli -h 127.0.0.1 -p 26379 SENTINEL get-master-addr-by-name mymaster
redis-cli -h 127.0.0.1 -p 26379 SENTINEL master mymaster
redis-cli -h 127.0.0.1 -p 26379 SENTINEL replicas mymaster
redis-cli -h 127.0.0.1 -p 26379 SENTINEL sentinels mymaster
redis-cli -h 127.0.0.1 -p 26379 SENTINEL ckquorum mymaster
```

Nếu endpoint discovery khác giữa các Sentinels, có thể đang trong hội tụ sau failover hoặc có network/config inconsistency. Đừng tự “chọn nhiều phiếu nhất” rồi force một node thành primary.

### 23.4. Redis Cluster (ví dụ localhost:7000)

```bash
redis-cli -h 127.0.0.1 -p 7000 CLUSTER INFO
redis-cli -h 127.0.0.1 -p 7000 CLUSTER NODES
redis-cli -h 127.0.0.1 -p 7000 CLUSTER SHARDS
redis-cli -h 127.0.0.1 -p 7000 CLUSTER SLOTS
```

`CLUSTER SHARDS` cần Redis 7.0+. Với cluster version khác, dùng command phù hợp. Nếu có fail/partition, hỏi **hơn một healthy seed** để đối chiếu views. Không dùng `CLUSTER FAILOVER`, `CLUSTER RESET` hoặc `CLUSTER MEET` như lệnh kiểm tra.

### 23.5. Log tập trung

Từ event/log infrastructure được cấp quyền, tra:

```text
timestamp, deployment, node_id, role, AZ
RDB save/rewrite succeeded or failed
AOF write error / delayed fsync / disk full
replica link lost/recovered, full or partial resync
Sentinel sdown/odown/switch-master
Cluster PFAIL/FAIL and epoch changes
Java READONLY/CLUSTERDOWN/timeout and reconnect
```

Không cần log nguyên raw Redis command/key/value để hiểu phần lớn sự cố. Raw payloads có thể chứa token, user IDs, tiến độ học tập; dùng metadata và request IDs đã được bảo vệ.

## 24. Case study: Redis trả PONG nhưng AOF bị lỗi

### 24.1. Kịch bản

Redis phục vụ trạng thái tiến độ ngắn hạn. Người vận hành thấy:

```text
PING -> PONG
aof_enabled:1
aof_last_write_status:err
aof_delayed_fsync: tăng
disk_free: rất thấp
HTTP progress-write error rate: tăng
```

Đây là kịch bản minh họa, không phải log thực tế. Nếu exporter không có field `aof_last_write_status` trên phiên bản đang chạy, dùng nguồn evidence thay thế phù hợp; **không được gán mặc định healthy**.

### 24.2. Đọc tín hiệu theo thứ tự

1. `PING` chứng minh server trả lời, **không chứng minh persistence và write path khỏe**.
2. `aof_enabled:1` chứng minh AOF được bật, không chứng minh ghi AOF đang thành công.
3. `aof_last_write_status:err` là bằng chứng có vấn đề ghi AOF, cần xem log/disk ngay.
4. `aof_delayed_fsync` tăng cho biết độ trễ fsync theo cơ chế Redis; cùng disk pressure củng cố giả thuyết I/O bottleneck.
5. HTTP write errors tăng xác nhận ảnh hưởng đến ứng dụng, không chỉ rủi ro tiềm ẩn.

### 24.3. Runbook an toàn

1. Xác minh đang ở đúng Redis instance và dữ liệu nào cần độ bền.
2. Đọc `INFO persistence`, `INFO memory`, storage metrics và error logs.
3. Xác định disk full, filesystem read-only, I/O failures, permissions hoặc OOM.
4. Kiểm tra backup/restore point và khả năng chuyển ứng dụng sang degraded mode/fail-closed.
5. Hạn chế thay đổi cấu hình/đặt lại AOF không có runbook; cần người có thẩm quyền xử lý filesystem và persistence.
6. Sau khôi phục, xác minh write path, AOF status, disk headroom và một diễn tập restore phù hợp.
7. Đối soát những write có kết quả không rõ với nguồn nghiệp vụ.

**Không nên:** `FLUSHALL`, xóa thủ công AOF/RDB hoặc tắt persistence để “làm alert xanh”. Những thao tác này có thể làm mất dữ liệu và phá bằng chứng điều tra.

### 24.4. Khi nào coi incident đã đóng?

Không chỉ vì `PING` trả lại PONG. Điều kiện đóng nên gồm:

- Lỗi disk/write path được xử lý; AOF status khỏe theo policy.
- Redis write/API SLO phục hồi.
- Đã kiểm tra còn đủ disk/free memory cho rewrite/snapshot tương lai.
- Các event có kết quả không rõ đã được đánh dấu đối soát.
- Có nguyên nhân gốc và action ngăn tái diễn.

## 25. Case study: replica down và Sentinel vẫn tìm thấy primary

### 25.1. Kịch bản

Giả sử nhóm `mymaster` có một primary và hai replicas. Cả hai replicas mất liên kết do network policy sai, trong khi:

```text
Primary:
  PING -> PONG
  connected_slaves:0

Replica 1:
  master_link_status:down

Sentinel:
  get-master-addr-by-name mymaster -> old primary
  ckquorum mymaster -> OK (còn đủ Sentinel)
```

**Ứng dụng có thể vẫn ghi thành công** nếu primary không có guard yêu cầu replicas, nhưng hệ đang **mất dự phòng dữ liệu**. Sentinel có quorum không nghĩa có replica thích hợp để promote nếu primary chết ngay lúc đó.

### 25.2. Giải thích ba lớp

- **Data plane:** primary vẫn phục vụ lệnh, chưa có outage tức thời.
- **Replication plane:** không có live copy cập nhật; rủi ro mất dữ liệu/failover tăng.
- **Control plane:** Sentinel processes còn đủ quorum, nhưng **không thể tự tạo replica mới có dữ liệu**.

Nếu cấu hình `min-replicas-to-write` yêu cầu số replica tối thiểu, primary có thể từ chối write khi không đủ replica hợp lệ. Cần kiểm tra policy trước khi kết luận server vẫn ghi được.

### 25.3. Các bước điều tra

1. Xác minh `INFO replication` ở primary và từng replica; role/upstream đúng chưa?
2. Tìm thời điểm link down và network/config changes gần nhất.
3. Kiểm tra DNS, firewall, ACL masteruser/masterauth, TLS từ replica tới primary.
4. Xem replication IDs/offsets/backlog để dự đoán partial vs full resync.
5. Theo dõi full sync nếu cần; xác nhận replica đã bắt kịp và có đủ resources.
6. Kiểm tra replicas thuộc các AZ khác primary, tránh cùng failure domain.
7. Xác nhận read clients không còn lấy dữ liệu stale ngoài policy.

### 25.4. Cách viết alert

Một cảnh báo hữu ích:

> learning-session mất 2/2 replicas online trong 3 phút; primary còn nhận TCP nhưng không còn candidate failover. Kiểm tra INFO replication trên ba nodes và kết nối replication. Nguy cơ: write availability/durability khi primary tiếp tục lỗi. Không tự promote replica chưa sync.

### 25.5. Nếu Sentinel báo +switch-master nhưng Java vẫn lỗi

Chuyển sang runbook phần 14: xem endpoint mới có được công bố/reachable không, data ACL/TLS, READONLY và stale connection pool. Đồng thời đo event RPO bằng nguồn dữ liệu chính: **một replica được promote không chứng minh toàn bộ writes cũ đều tồn tại**.

## 26. Case study: Cluster healthy một phần nhưng người dùng vẫn lỗi

### 26.1. Kịch bản mất một primary có replica

Redis Cluster ba primaries, ba replicas. Primary B mất kết nối; sau một lúc Replica B được promote. Một số requests tới slots của B bị `CLUSTERDOWN`/timeouts trong giai đoạn chuyển đổi, còn các requests slots A/C vẫn bình thường.

Telemetry minh họa:

```text
At T0: CLUSTER NODES flags for B become fail?
At T1: B reaches FAIL; client errors on B slots rise
At T2: Replica B becomes primary (new node ID/epoch)
At T3: CLUSTER INFO returns state ok / slots ok
At T4: Java first write for B slots succeeds
```

**T3 khác T4**. Monitoring tốt lưu cả sự kiện cluster phục hồi và thời điểm người dùng thực sự được phục vụ.

### 26.2. Nếu cluster_state vẫn ok nhưng shard không còn replica?

Đây là một sự cố **degraded redundancy**, không phải slot outage ngay. Trigger cảnh báo replica coverage và placement. Không tạo ticket “Cluster down” nếu mọi slots vẫn có primary phục vụ.

### 26.3. Nếu một số slots không có owner?

Đọc `CLUSTER INFO`, `CLUSTER NODES` và full coverage policy:

- Với `cluster-require-full-coverage yes`, thiếu coverage có thể ảnh hưởng toàn cluster.
- Với `no`, phần slots khỏe có thể tiếp tục phục vụ nếu còn điều kiện majority/cluster state cho phép.
- Các slots mất không tự phục hồi chỉ bằng thay policy.

Tầng ứng dụng cần đo lỗi theo **slot group/user segment**. Tổng HTTP success rate có thể che một tập học viên luôn thất bại khi data của họ thuộc shard lỗi.

### 26.4. Phân biệt MOVE/ASK với cluster outage

Trong resharding có kế hoạch, redirect `ASK` có thể tăng nhưng API vẫn khỏe. Nếu `MOVED` lặp nhiều và latency tăng bất thường, kiểm tra client topology refresh, routing, announced IP/port, NAT và TLS. Không cứ thấy redirect là chạy `CLUSTER FAILOVER`.

### 26.5. Khi mất một AZ

Nếu có replica đặt khác AZ, và majority primary votes còn, shard có thể tự bầu primary mới. Nhưng AZ còn lại phải chịu thêm tải:

- Monitor CPU/RSS/network per node sau promotion.
- Tính số replica còn lại cho các shards khác sau AZ loss.
- Kiểm tra full sync khi khôi phục replicas.
- Kiểm tra Java seed endpoints, advertised addresses và TLS từ AZ còn sống.
- Ghi RTO per shard, error budget, unknown writes/RPO.

Không dùng `CLUSTER FAILOVER TAKEOVER` hoặc sửa nodes.conf để ép topology khi chưa hiểu partition: có thể gây split-brain và khó đối soát.

## 27. Java: thu thập INFO đúng đường và ghi metrics an toàn

Trong ứng dụng Java, monitoring command Redis cần **thời gian giới hạn, quyền đọc trạng thái và tần suất thấp**. Ví dụ dùng Lettuce để đọc INFO từ **một node được chỉ định**:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisInfoReaderDemo {
    public static void main(String[] args) {
        // Lab endpoint; trong prod lấy từ topology/config được quản lý.
        RedisClient client = RedisClient.create("redis://127.0.0.1:16379");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> commands = connection.sync();

            // Text gồm các dòng key:value, có thể khác theo phiên bản.
            String persistence = commands.info("persistence");
            String replication = commands.info("replication");

            System.out.println("Persistence section has "
                    + persistence.length() + " characters");
            System.out.println("Replication section has "
                    + replication.length() + " characters");
        } finally {
            client.shutdown();
        }
    }
}
```

Đây là ví dụ lab tối thiểu cho Lettuce hỗ trợ `info(String section)`, không phải collector production hoàn chỉnh. **Không in toàn bộ INFO thường xuyên trong logs**; production nên dùng exporter/monitoring pipeline chuẩn, hạn chế thông tin topology bị ghi công khai.

### 27.1. Vì sao đọc đúng một node chưa đủ?

Trong Redis Cluster, `info("persistence")` trên node 7000 chỉ mô tả **node 7000**, không cho bạn trạng thái RDB/AOF của những primaries khác. Cần node discovery, per-node metrics và stable labels. Trong Sentinel, node primary có thể chuyển sau failover, cần re-discovery để không tiếp tục quan sát nhầm old primary.

### 27.2. Chuyển INFO thành gauge/counter nên làm rõ trạng thái thiếu

Ví dụ collector tự định nghĩa:

```text
Input:
  aof_last_write_status:ok
  rdb_last_bgsave_status:err

Output:
  learning_redis_aof_write_healthy = 1
  learning_redis_rdb_last_save_healthy = 0
  learning_redis_exporter_scrape_success = 1
```

Nếu INFO thiếu trường do Redis version khác, **không chuyển mặc định thành 0 lỗi hoặc 1 khỏe**. Báo trạng thái unavailable/missing mapping và cảnh báo telemetry mismatch riêng.

### 27.3. Dùng System.nanoTime cho duration của client call

```java
long startNanos = System.nanoTime();
boolean ok = false;
try {
    // sampleCall.run() là lời gọi thực do ứng dụng định nghĩa.
    sampleCall.run();
    ok = true;
} finally {
    long elapsedNanos = System.nanoTime() - startNanos;
    // metrics là abstraction tự định nghĩa; ghi histogram và status.
    metrics.recordRedisOperation("INFO_REPLICATION", elapsedNanos, ok);
}
```

Đây là **đoạn code minh họa trong class có sẵn**, không phải API chính thức của Lettuce/Micrometer. Với async/future, đo lúc completion thay vì lúc submit. Đồng thời đo timeout/reconnect và xếp chúng vào loại lỗi phù hợp; không chỉ lấy latency của các calls thành công.

### 27.4. Security và tác động của collector

- Không log INFO có địa chỉ/private topology vào endpoint công khai.
- Dùng ACL read-only phù hợp, không cấp `CONFIG SET`/`CLUSTER FAILOVER` cho metrics collector.
- Không polling INFO quá dày tới mức tạo thêm CPU/network load.
- Theo dõi chính collector: scrape errors, latency, missed scrapes, version drift.
- Bảo vệ TLS/auth và rotate secret có kế hoạch cho collector.
- Khi collector bị lỗi, **không tự trigger failover** chỉ vì mất metric.

## 28. Bài thực hành theo tình huống (có đáp án định hướng)

Các bài sau dùng **số liệu giả định** hoặc lệnh chỉ đọc trên Redis lab cô lập. Không chạy fault injection, restart, xóa dữ liệu hoặc thay topology trên production. Nhiệm vụ là **diễn giải tín hiệu và chọn phép kiểm chứng tiếp theo**, không phải nhớ một lệnh cứu hộ.

### Bài 1 — Redis PONG nhưng RDB thất bại

```text
PING -> PONG
rdb_last_bgsave_status:err
rdb_bgsave_in_progress:0
HTTP GET p99 vẫn bình thường
```

**Yêu cầu:** có thể đánh dấu hệ hoàn toàn healthy không? Cần xem điều gì?

**Đáp án:** Không nếu policy yêu cầu snapshot. PING chỉ cho biết process đang trả lời. Kiểm tra log BGSAVE, free disk/RAM, permission, `stop-writes-on-bgsave-error`, tuổi snapshot và backup/restore. HTTP GET bình thường chưa chứng minh write path/durability khỏe.

### Bài 2 — AOF bật nhưng lỗi ghi

```text
aof_enabled:1
aof_last_write_status:err
disk_free < ngưỡng ứng cứu
```

**Yêu cầu:** điều kiện nào đáng page người trực nếu Redis lưu trạng thái không tái tạo được?

**Đáp án:** AOF write error là rủi ro durability/write availability cao, có thể cần Critical ngay theo policy. Kiểm tra disk logs/filesystem và write errors, không tắt AOF/xóa file để “khắc phục nhanh”.

### Bài 3 — Tuổi snapshot

Snapshot thành công cuối lúc 10:00, hiện 10:26; policy yêu cầu snapshot tối đa mỗi 15 phút khi có thay đổi đáng kể.

**Yêu cầu:** tính age và xác định dữ liệu nào cần thêm để quyết định alert.

**Đáp án:** 26 phút. Cần `rdb_changes_since_last_save`, lịch save, RDB status, AOF/backup policy và thời gian dung sai. Nếu có nhiều thay đổi và không có snapshot đúng hạn, cảnh báo phù hợp.

### Bài 4 — Số lần fsync delayed

`aof_delayed_fsync` tăng từ 120 lên 180 trong 60 giây.

**Yêu cầu:** tính tốc độ tăng và giải thích có thể suy “60 business writes bị mất” không.

**Đáp án:** 60 increments/phút, trung bình 1 increment/giây. Không thể suy số business writes bị mất; kiểm tra disk fsync latency, AOF status và application errors.

### Bài 5 — Replica offset gap

Trong cùng replication history, primary offset 8.000.000, replica offset 7.750.000.

**Yêu cầu:** gap và đơn vị?

**Đáp án:** 250.000 byte replication stream. Không phải 250.000 commands hoặc 250.000 ms.

### Bài 6 — Đổi offsets qua failover

Trước failover primary A có replication ID X offset 10 triệu; sau failover B có history mới và offset 9,8 triệu.

**Yêu cầu:** có thể kết luận B “mất đúng 200.000 writes”?

**Đáp án:** Không. Offset là tiến độ byte và cần cùng replication history để so có nghĩa. Muốn đo data loss, dùng event IDs/ledger và kiểm chứng theo nguồn có thẩm quyền.

### Bài 7 — Online nhưng replica chậm

`master_link_status:up`, `master_sync_in_progress:0`, offset gap tăng liên tục và read p99 tăng.

**Yêu cầu:** kết luận?

**Đáp án:** Link đang hoạt động nhưng replica có thể không theo kịp. Xem write rate, replica CPU/network, reads đang dồn tới replica và offset trend, không chốt “replication khỏe” chỉ từ `up`.

### Bài 8 — Tính backlog window

Backlog 128 MiB, replication stream 16 MiB/s ổn định, replica rớt mạng 15 giây.

\[
T\approx128/16=8\ \text{giây}
\]

**Yêu cầu:** full sync có khả năng xảy ra không?

**Đáp án:** Có, 15 giây vượt cửa sổ ước tính 8 giây; nhưng còn phụ thuộc history/backlog lifecycle và bursts. Xác minh bằng logs và `INFO replication`, không cam kết chắc chắn.

### Bài 9 — Zero replicas

Primary A phục vụ SET bình thường nhưng `connected_slaves:0`; desired replicas = 2.

**Yêu cầu:** cần page mức nào?

**Đáp án:** Cảnh báo mất redundancy quan trọng, thường Critical theo policy HA; client có thể vẫn ghi nhưng hệ không còn live replica candidate. Kiểm tra location/network/replication và write guard.

### Bài 10 — Một Sentinel trả lời, hai Sentinel mất mạng

Ba Sentinels theo dõi `mymaster`, quorum=2. S1 còn PING, S2/S3 unreachable.

**Yêu cầu:** có thể đảm bảo tự failover nếu primary chết?

**Đáp án:** Không. Sentinel S1 có thể trả endpoint cũ nhưng không đủ quorum/majority để failover bình thường. `SENTINEL ckquorum` và peer network là tín hiệu chính.

### Bài 11 — Sự kiện +switch-master

Sentinel báo primary chuyển từ A sang B ở T+9s; Java first successful SET ở T+31s.

**Yêu cầu:** tính client recovery time từ lỗi T0 và phần trễ sau switch.

**Đáp án:** 31 giây từ T0; 22 giây sau switch. Điều tra stale pool sockets, reconnect policy, endpoint reachability, TLS/auth và retries.

### Bài 12 — Mất sự kiện Pub/Sub

Listener Sentinel disconnect 30 giây ngay lúc failover.

**Yêu cầu:** có thể replay `+switch-master` từ Redis Pub/Sub không?

**Đáp án:** Không. Dùng kiểm tra trạng thái `get-master-addr-by-name` và error-driven reconnect/topology refresh; nếu cần audit thì lưu events ở hệ durable riêng.

### Bài 13 — Cluster 16384 slots vẫn mất replica

`cluster_slots_ok:16384`, `cluster_state:ok`; một primary không còn live replica.

**Yêu cầu:** healthy hay degraded?

**Đáp án:** Data path có thể healthy hiện tại, nhưng HA bị degraded vì thiếu replica. Cần cảnh báo redundant coverage và phục hồi bản sao; không gọi “toàn bộ hệ an toàn”.

### Bài 14 — PFAIL so với FAIL

Node A đọc `fail?` đối với B, node C vẫn thấy B online.

**Yêu cầu:** có phải đã đủ bằng chứng B bị cluster-wide FAIL không?

**Đáp án:** Chưa. PFAIL là nghi ngờ cục bộ; cần đối chiếu view nhiều nodes, failure reports và quorum/majority conditions.

### Bài 15 — Thiếu một phần slots

Cluster còn majority nhưng 500 slots không được phục vụ. Policy `cluster-require-full-coverage no`.

**Yêu cầu:** 500 slots tự hồi phục nhờ policy này không?

**Đáp án:** Không. Những slots khỏe có thể tiếp tục phục vụ theo điều kiện Cluster, nhưng slots thiếu vẫn lỗi; cần phục hồi primary/bản sao dữ liệu và đánh giá blast radius.

### Bài 16 — MOVED tăng trong resharding

Trong maintenance, `MOVED` tăng mạnh, HTTP p99 vẫn đạt SLO và client topology refresh thành công.

**Yêu cầu:** có nên page và ép CLUSTER FAILOVER không?

**Đáp án:** Không chỉ vì redirect tăng. Đây có thể là churn mong đợi. Theo dõi duration, retries, p99/errors và giới hạn theo maintenance window; không dùng lệnh thay topology để chữa metric.

### Bài 17 — Exporter down nhưng Redis up

Prometheus scrape failed, nhưng Java requests vẫn hoàn tất và Redis trả `ROLE/INFO` từ một vantage point khác.

**Yêu cầu:** alert nào chính xác?

**Đáp án:** Telemetry unavailable/exporter issue, cần khắc phục; chưa đủ bằng chứng Redis service down. Kiểm tra ACL/TLS, exporter process và network.

### Bài 18 — Key synthetic probe trỏ nhầm shard

Monitoring tạo 3 keys mang tag A, B, C nhưng `CLUSTER KEYSLOT` cho thấy cả ba rơi vào cùng một slot range.

**Yêu cầu:** vì sao đó là coverage test sai?

**Đáp án:** Chúng chỉ kiểm tra một shard dù tên khác. Phải map keys theo slot ownership thực tế để mỗi probe bao phủ shard tương ứng, có TTL/namespace/permission rõ ràng.

### Bài 19 — Java timeout sau INCR

Java gửi `INCR views:{42}`, Redis có thể đã thực thi nhưng reply mất đúng lúc failover.

**Yêu cầu:** retry có an toàn không? Nên ghi metric gì?

**Đáp án:** Không retry vô điều kiện vì có thể double increment hoặc write cũ đã mất qua failover. Ghi unknown-result write count, request ID, reconciliation outcome và client error, không chỉ command p99.

### Bài 20 — Thiết kế dashboard tổng hợp

Một hệ có Redis Cluster ba primaries và một replica mỗi primary. Product yêu cầu p99 API 250 ms, tự hồi phục khi mất một host và không đánh mất giao dịch có nguồn DB.

**Yêu cầu:** đề xuất 6 panels, 4 alerts và 1 runbook.

**Đáp án định hướng:** Panels user p99/errors, slot coverage, primary–replica/AZ mapping, persistence/backup, replication lag/full sync, Java routing/redirect; alerts mất slot, mất replica, AOF/disk lỗi theo policy, write recovery chậm; runbook đọc Cluster/INFO từ nhiều nodes, xác minh Java first success, xử lý authority và đối soát với DB ledger.

## 29. Câu hỏi tự kiểm tra

1. Vì sao Redis `PING PONG` chưa chứng minh dữ liệu đã bền vững?
2. Những loại tín hiệu nào nên kết hợp với Redis metrics để biết ảnh hưởng người dùng?
3. Data plane và control plane khác nhau ở điểm nào?
4. Sentinel và Redis Cluster khác nhau về cơ chế xác định primary như thế nào?
5. Vì sao không nên sử dụng một dashboard duy nhất cho mọi topology?
6. `INFO persistence` giúp tìm những trường trạng thái nào của RDB?
7. `rdb_last_bgsave_status:ok` có chứng minh mọi write sau snapshot đã được lưu trong RDB không?
8. Tuổi snapshot cần được đánh giá cùng điều kiện policy nào?
9. Vì sao RDB age quá lớn chưa chắc là incident nếu RDB không được dùng?
10. Những nguyên nhân phổ biến khiến BGSAVE thất bại là gì?
11. `stop-writes-on-bgsave-error` có thể làm thay đổi write availability như thế nào?
12. `aof_enabled:1` có chứng minh fsync thành công không?
13. `aof_last_write_status:err` nên được phân biệt với rewrite error ra sao?
14. `aof_delayed_fsync` là counter hay gauge? Nên nhìn tuyệt đối hay delta?
15. Vì sao không suy số business writes bị mất từ số lần fsync delayed?
16. Vì sao cần quan sát disk free và rewrite I/O dù AOF status hiện vẫn OK?
17. `INFO replication` trên primary và replica cho biết những góc nhìn khác nhau nào?
18. `connected_slaves:1` có chứng minh primary có dự phòng ở AZ khác không?
19. `master_link_status:up` có nghĩa mọi GET replica luôn mới nhất không?
20. Replication offset gap đo theo byte hay theo số lệnh?
21. Vì sao không thể trừ offsets của hai replication histories khác nhau?
22. ACK lag khác với độ mới business data thế nào?
23. Lý do nào khiến replica link up nhưng offset gap vẫn tăng?
24. Backlog size và write rate ảnh hưởng khả năng partial resync ra sao?
25. Full resync có thể gây những chi phí CPU/RAM/network/storage nào?
26. Vì sao một replica online vẫn có thể không phù hợp để promote?
27. Khi primary còn chạy mà mất tất cả replicas, alert nên tập trung vào điều gì?
28. `SENTINEL get-master-addr-by-name` trả về điều gì?
29. `SENTINEL ckquorum` và PING Sentinel giải quyết hai câu hỏi khác nhau thế nào?
30. Phân biệt Sentinel `+sdown`, `+odown` và `+switch-master`.
31. Tại sao một Sentinel còn trả lời nhưng toàn hệ không thể failover?
32. Sentinel Pub/Sub có thể replay các event bị lỡ không?
33. Vì sao Java Sentinel-aware client vẫn có thể mất kết nối sau `+switch-master`?
34. Đo RTO từ sự cố tới thời điểm promote hay tới Java first successful write thì phản ánh user tốt hơn?
35. Redis Cluster có bao nhiêu hash slots?
36. `cluster_slots_assigned` và `cluster_slots_ok` khác nhau thế nào?
37. `cluster_state:ok` có chứng minh mỗi shard còn ít nhất một replica không?
38. Flag `fail?`/PFAIL khác `fail`/FAIL ở điểm nào?
39. Vì sao Cluster majority dựa trên primary votes chứ không dựa tổng processes?
40. Khi một shard mất primary và tất cả replicas, có thể lấy dữ liệu từ shard khác để tự phục hồi không?
41. `cluster-require-full-coverage no` có giúp tạo lại slot owner đã mất không?
42. Mất một AZ phải đo gì ngoài việc còn đủ primary và replica?
43. Trong Cluster, `MOVED` và `ASK` khác nhau như thế nào?
44. Vì sao p99 theo từng shard hữu ích hơn chỉ xem CPU trung bình toàn cluster?
45. `READONLY`/timeout sau failover có thể xuất phát từ client connection pool như thế nào?
46. Tại sao không retry `INCR`/`XADD` vô điều kiện sau timeout?
47. Nếu metric exporter mất scrape, có thể kết luận Redis đã chết không?
48. Vì sao không dùng raw user ID/Redis key làm time-series labels?
49. Vì sao metrics tên `learning_redis_*` trong bài không phải tên Redis exporter bắt buộc?
50. Khi nào được coi một incident persistence/replication/failover đã **thực sự** kết thúc?

## 30. Checklist vận hành và kết luận

### 30.1. Checklist trước khi triển khai monitoring

| Nhóm | Cần xác nhận |
|---|---|
| **Scope** | Redis deployment nào, standalone/Sentinel/Cluster, owner và môi trường |
| **Data criticality** | Cache tái tạo hay dữ liệu cần source of truth/ledger |
| **Policy** | RDB/AOF/backup/RPO/RTO và replica counts mong muốn |
| **Identity** | Stable node ID, primary group, upstream, shard và AZ |
| **Metrics** | INFO persistence/replication; Sentinel/Cluster commands phù hợp |
| **App telemetry** | HTTP p95/p99/errors, Redis client errors/reconnects |
| **Collector** | Phiên bản/exporter field mapping, auth, scrape interval và timeout |
| **Dashboards** | User impact, persistence, replication, control plane, topology |
| **Alerts** | Severity, threshold/duration, owner, suppression, runbook |
| **Security** | Read-only privileges, TLS, secret rotation, không lộ raw keys/PII |
| **Resilience** | Collector và monitoring có đủ vantage points không |
| **Testing** | Lab failover/restore, có log thời điểm và expected signals |

### 30.2. Checklist trong một incident

```text
[ ] Xác minh deployment/node IDs và timestamp của sự cố
[ ] Đo phạm vi ảnh hưởng người dùng, API/write path, p99 và error rate
[ ] Đọc INFO persistence trên nodes liên quan
[ ] Xác định AOF/RDB errors, disk pressure và backup status
[ ] Đọc INFO replication từ cả primary và replica
[ ] Kiểm tra offset/history, link, full sync và số replicas còn sống
[ ] Nếu Sentinel: kiểm tra master name, ckquorum, peers, switch-master
[ ] Nếu Cluster: kiểm tra slots ok/pfail/fail, NODES/SHARDS, majority
[ ] Kiểm tra dữ liệu ở client: READONLY, MOVED, ASK, timeout/reconnect
[ ] Phân biệt data plane loss và degraded redundancy
[ ] Không chạy FLUSHALL, RESET, FAILOVER TAKEOVER để làm health check
[ ] Phân loại những writes có outcome không rõ và bảo vệ idempotency
[ ] Ghi incident timeline, node/epoch/role changes và người xử lý
```

### 30.3. Checklist xác nhận khôi phục

```text
[ ] User-facing API p99/error rate trở lại SLO qua cửa sổ đủ dài
[ ] Java write path đã thành công tại primary/shard hiện hành
[ ] Redis persistence status khớp policy và không còn write error
[ ] Disk/RAM headroom đủ cho snapshot/rewrite và sự cố kế tiếp
[ ] Replica links up, offset gap/lag trở lại budget, full sync kết thúc
[ ] Sentinel quorum/majority sẵn sàng nếu có dùng Sentinel
[ ] Cluster slot coverage/ownership khỏe và không mất replica bất ngờ
[ ] Các nodes sau failover có đúng role và AZ/failure-domain placement
[ ] Unknown-result writes đã được đối soát theo source of truth
[ ] Restore/backup evidence được cập nhật nếu incident liên quan dữ liệu
[ ] Alert được đóng bằng evidence, không chỉ bằng PING
[ ] Postmortem có root cause, detection gap và preventive actions
```

### 30.4. Bảng quyết định nhanh

| Tín hiệu chính | Diễn giải đầu tiên | Phép kiểm tra kế tiếp |
|---|---|---|
| PING OK, AOF write error | Data node còn sống nhưng durability/write-path có vấn đề | INFO persistence, disk, logs, app writes |
| RDB snapshot quá cũ | Policy có thể không đạt | Last save, changes, schedule, AOF/backup |
| Replica link down | Mất đồng bộ/dự phòng | INFO hai phía, network, auth, backlog |
| Offset gap tăng | Replica không bắt kịp | Write rate, replica CPU/network, sync |
| Full sync liên tục | Replication history không tái sử dụng được ổn định | Backlog, disconnects, primary restart |
| Sentinel PONG, ckquorum lỗi | Control plane chưa đủ failover authority | Peer connectivity/AZ |
| Sentinel switch-master, Java READONLY | Client đang dùng endpoint lỗi thời | Primary discovery, pool refresh, TLS |
| Cluster slots fail | Thiếu khả năng phục vụ một số slots | NODES, SHARDS, replicas, coverage policy |
| Cluster ok, 0 replica cho một shard | Mất redundancy | Placement, rebuild candidate |
| MOVED storm | Topology churn hoặc client refresh lỗi | Client routing, announced endpoints |
| Exporter down, app vẫn OK | Telemetry mất/đo sai | Collector/network/credentials |
| API p99 cao, Redis metrics tốt | Queue/serialization/DB/network | Distributed tracing và app metrics |

### 30.5. Tóm tắt những điều dễ nhầm

- **Lưu bền:** RDB/AOF status là tín hiệu cần thiết nhưng không thay diễn tập restore hoặc business RPO.
- **Nhân bản:** link up, online, offset và ACK lag không đồng nghĩa replica có mọi write mới nhất.
- **Sentinel:** control plane còn phản hồi không chứng minh quorum/majority và Java write path đã phục hồi.
- **Redis Cluster:** đủ 16.384 slots và `cluster_state:ok` không chứng minh có đủ replica qua các AZ.
- **Ứng dụng:** failover thành công ở Redis không tự bảo đảm retry an toàn, không mất write hoặc p99 HTTP đạt SLO.
- **Quan sát:** số liệu chỉ có ích khi gắn với desired topology, thresholds, blast radius, owner, runbook và bằng chứng khôi phục.

**Kết luận:** Theo dõi Redis trong vận hành phải đồng thời trả lời ba câu hỏi: **hệ có đang phục vụ người dùng không, dữ liệu có được bảo vệ theo chính sách không, và hệ còn đủ khả năng tự phục hồi trước lỗi tiếp theo không?** Bằng cách kết hợp `INFO persistence`, `INFO replication`, các lệnh Sentinel/Cluster, logs/events, telemetry từ Java và thí nghiệm có kiểm soát, đội kỹ thuật có thể phát hiện sự cố sớm, phân biệt các lớp lỗi và đưa ra hành động đúng mà không làm mất thêm dữ liệu.

### Tài liệu Redis chính thức và tham khảo

- [Redis INFO](https://redis.io/docs/latest/commands/info/) — các nhóm trường persistence, replication, memory, stats và commandstats.
- [Redis ROLE](https://redis.io/docs/latest/commands/role/) — vai trò primary/replica và offsets.
- [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — RDB/AOF, fsync policy và phục hồi.
- [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — replication IDs, offsets, backlog và PSYNC.
- [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/) — quorum, failover, events và client discovery.
- [SENTINEL CKQUORUM](https://redis.io/docs/latest/commands/sentinel-ckquorum/) — kiểm tra điều kiện quorum/majority.
- [SENTINEL GET-MASTER-ADDR-BY-NAME](https://redis.io/docs/latest/commands/sentinel-get-master-addr-by-name/) — endpoint primary hiện được Sentinel nhận diện.
- [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) — failure detection, slot ownership và failover.
- [CLUSTER INFO](https://redis.io/docs/latest/commands/cluster-info/) — thống kê cluster state/slot coverage.
- [CLUSTER NODES](https://redis.io/docs/latest/commands/cluster-nodes/) — node identity, flags, roles và epochs.
- [CLUSTER SHARDS](https://redis.io/docs/latest/commands/cluster-shards/) và [CLUSTER SLOTS](https://redis.io/docs/latest/commands/cluster-slots/) — topology cho routing.
- [WAIT](https://redis.io/docs/latest/commands/wait/) và [WAITAOF](https://redis.io/docs/latest/commands/waitaof/) — giới hạn của cơ chế chờ xác nhận.
- [Redis latency monitoring](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency-monitor/) và [SLOWLOG](https://redis.io/docs/latest/commands/slowlog/) — quan sát latency Redis server.
- [Lettuce Java client](https://redis.io/docs/latest/develop/clients/lettuce/) — kết nối, Redis commands và thông tin client.
