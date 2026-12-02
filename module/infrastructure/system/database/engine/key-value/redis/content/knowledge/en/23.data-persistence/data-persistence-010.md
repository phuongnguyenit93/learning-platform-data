# Đo thời gian khôi phục và chọn chính sách lưu bền Redis theo yêu cầu nghiệp vụ

## 1. Khi Redis chạy lại, nghiệp vụ đã phục hồi chưa?

Redis có thể đóng vai trò cache, session store, kho bộ đếm, Sorted Set, dữ liệu Stream và trạng thái tác vụ trong hệ thống Java. Một sự cố Redis ảnh hưởng từng loại dữ liệu khác nhau: cache catalog có thể dựng lại từ database; mất session làm người dùng đăng nhập lại; mất sự kiện đã thanh toán hoặc một job chưa hoàn tất có thể tạo tổn thất nghiêm trọng.

Redis cung cấp **RDB snapshot**, **AOF (Append Only File)**, replication và các mô hình high availability. Những cơ chế này có mục đích khác nhau. Một node mới trả `PONG` không có nghĩa dữ liệu đã khôi phục đúng, Java đã reconnect, Stream worker đã tiếp tục xử lý hoặc p99 của API đã trở lại ngưỡng chấp nhận được.

**Mục tiêu học tập:** xác định RPO/RTO; chọn policy RDB/AOF theo dữ liệu nghiệp vụ; thiết kế phép đo mất write và thời gian phục hồi bằng bằng chứng độc lập; theo dõi snapshot, fsync, rewrite, failover; kiểm tra restore, TTL, Streams và Java; ra quyết định theo SLO thay vì mặc định “bật AOF là an toàn”.

## 2. RPO và RTO: hai mục tiêu khác nhau

**RPO (Recovery Point Objective)** là khoảng thời gian dữ liệu mới nhất mà doanh nghiệp **chấp nhận có nguy cơ mất** sau sự cố. Ví dụ “RPO mục tiêu 5 giây” là quyết định nghiệp vụ, **không phải** cam kết Redis luôn mất đúng 5 giây hoặc không bao giờ vượt 5 giây.

**RTO (Recovery Time Objective)** là khoảng thời gian tối đa cho phép dịch vụ bị gián đoạn từ sự cố đến khi đạt khả năng phục vụ đã định nghĩa.

```text
Sự cố  T0
  |
  +-- Detect failure
  +-- Promote replica hoặc restart/rebuild node
  +-- Load RDB / replay AOF / resync
  +-- Java reconnect, refresh topology
  +-- Verify dữ liệu, consumer groups, key TTL
  +-- Warm cache, kiểm tra error rate/latency
  |
  v
BUSINESS_READY tại T1

Observed RTO = T1 - T0
```

| Chỉ số | Định nghĩa | Bằng chứng cần |
| --- | --- | --- |
| RPO **mục tiêu** | Mức mất dữ liệu thời gian có thể chấp nhận | Phê duyệt từ sản phẩm/rủi ro |
| RTO **mục tiêu** | Mức gián đoạn tối đa có thể chấp nhận | SLA/SLO và loại workflow |
| RPO **đo được** | Khoảng dữ liệu đã ACK nhưng bị mất sau khôi phục | Nhật ký ACK độc lập và đối soát từng write |
| RTO **đo được** | Thời gian cho tới khi workflow sử dụng được | Timeline của fault controller và application probes |
| Replica lag | Khoảng đồng bộ primary → replica | Metrics replication, offset, write probe |
| Backup age | Độ cũ của bản backup có thể khôi phục | Metadata backup + restore test |

**RPO tốt không suy ra RTO tốt.** Backup đủ mới nhưng cần 2 giờ restore vẫn không đạt RTO 60 giây. **RTO tốt không suy ra RPO tốt.** Failover 10 giây sang replica cũ có thể làm mất các write mới được primary xác nhận.

Không coi số write mất là RPO thời gian: mất 100 write trong 1 giây ở giờ cao điểm khác mất 100 write trong 20 phút.

## 3. Định nghĩa “sẵn sàng” ở ba cấp độ

Một bài đo nên ghi ít nhất ba cột mốc:

1. **Redis availability:** có thể kết nối và nhận phản hồi `PING`.
2. **Data readiness:** kiểm tra được key marker, thao tác đọc/ghi đại diện và dữ liệu/TTL còn đúng; Stream và các cấu trúc cần thiết đã sẵn sàng.
3. **Business readiness:** Java API và worker hoàn tất một workflow thật, đạt ngưỡng tỷ lệ lỗi, throughput và p95/p99 trong cửa sổ đủ ổn định.

```text
T0 failure                         0 s
Redis PING được                     17 s
GET/SET và dữ liệu kiểm chứng tốt    28 s
Java API reconnect                  40 s
API p95 + worker phục hồi ổn định    58 s

Observed business RTO = 58 s (ví dụ)
```

Các số trong ví dụ là **timestamp kể từ cùng T0**. Không cộng 17+28+40+58 thành thời gian khôi phục. Các giai đoạn khởi động, tải dữ liệu và warm-up có thể chồng nhau.

Nếu hệ thống chỉ dùng Redis làm cache, khi Redis khởi động xong nhưng hàng nghìn JVM cùng cache miss làm database chính quá tải, **RTO nghiệp vụ vẫn chưa kết thúc**. Phải tính thời gian warm-up/ổn định tải, không đo riêng thời gian port 6379 mở.

## 4. Các mô hình persistence và giới hạn của chúng

| Chính sách | Cơ chế | Rủi ro mất dữ liệu | Chi phí nổi bật |
| --- | --- | --- | --- |
| Không persistence | RAM đang chạy; có thể còn replica/nguồn dữ liệu khác | Restart không có bản bền có thể mất dữ liệu local | Redis khởi động nhẹ, nhưng rebuild app có thể đắt |
| RDB | Snapshot toàn bộ dataset tại các mốc | Có thể mất phần thay đổi sau snapshot cuối | Fork/copy-on-write, I/O ảnh chụp; load snapshot tương đối thuận tiện |
| AOF everysec | Append log + fsync định kỳ khoảng mỗi giây | Một phần write gần đây có thể mất khi OS/power failure; **không có bảo đảm RPO cứng 1 giây** | Disk writes/fsync, rewrite và replay |
| AOF always | Yêu cầu fsync thường xuyên hơn | Giảm cửa sổ chưa flush, **không** bảo đảm zero loss ở mọi lớp hạ tầng | Write latency và disk IOPS có thể tăng |
| AOF no | Để hệ điều hành quyết định flush | Cửa sổ mất dữ liệu khó giới hạn hơn | Ít ép fsync phía Redis |
| RDB + AOF | Duy trì cả hai cơ chế theo policy | Phụ thuộc fsync/replication/backup; không mặc nhiên bằng 0 | Phải cấp tài nguyên cho cả snapshot và AOF |

**Replication không phải persistence.** Replication thường bất đồng bộ, phục vụ high availability và scale đọc; primary ACK một write không chứng minh replica mới đã nhận hoặc đã fsync write đó.

**Persistence không phải backup offsite.** RDB/AOF trên một disk không bảo vệ khi cả disk/máy/vùng gặp sự cố, bị xóa nhầm hoặc dữ liệu logic đã hỏng từ trước.

**AOF không phải transaction log SQL:** việc phát lại lệnh giúp dựng trạng thái Redis nhưng không bao trùm commit của PostgreSQL, Kafka hay email service.

## 5. Từ yêu cầu nghiệp vụ đến cấu hình đề xuất

| Loại dữ liệu | Source of truth | Ví dụ yêu cầu | Điểm khởi đầu để đánh giá |
| --- | --- | --- | --- |
| Cache tài liệu học tập | SQL/object store | Chấp nhận mất toàn cache, API hoạt động lại sau vài phút | RDB hoặc không persistence; cần thử cache stampede |
| Session | Redis/identity store | Tránh logout hàng loạt; phục hồi nhanh | AOF/replica theo RPO, TTL và session consistency |
| View counters có event log gốc | Event store | Có thể replay nếu mất vài phút | RDB hoặc AOF + replay, tùy khối lượng |
| Redis Stream job queue | Có thể chỉ Redis giữ pending | Mất job là không chấp nhận | AOF, replica, idempotency, backup và kiểm tra recovery; có thể cần broker riêng |
| Số dư/thanh toán | Database giao dịch đáng tin | RPO gần 0 theo yêu cầu | Không dùng Redis persistence làm bảo đảm duy nhất; thiết kế ở source of truth |

Đây chỉ là **tình huống minh họa**, không phải SLO mặc định. Cần hỏi:

- Có thể dựng lại dữ liệu từ đâu, trong bao lâu, có đúng từng bản ghi không?
- Một giây lưu lượng cao nhất chứa bao nhiêu write/transaction quan trọng?
- Có giới hạn legal/compliance về mất dữ liệu, backup, retention không?
- Có yêu cầu nhất quán đọc-sau-ghi khi failover hoặc replica read không?
- Mất cả node, cả disk và cả availability zone thuộc phạm vi RTO/RPO không?
- Với Stream, pending entries, consumer groups, TTL và khả năng replay phải giữ đến đâu?
- Disk IOPS/latency, RAM, downtime window, ngân sách phục hồi và chi phí vận hành là bao nhiêu?

## 6. Thiết kế diễn tập có kiểm soát

**Chỉ thực hiện fault injection trên staging/lab được cấp phép.** Không shutdown/kill Redis, xóa RDB/AOF, thay `appendfsync`, `FLUSHALL` hoặc tạo disk pressure trên production/shared node. Các lệnh quan sát trong bài là ví dụ; mọi thao tác gây lỗi cần runbook, phê duyệt và kế hoạch khôi phục riêng.

Giữ cố định các yếu tố trước khi so sánh:

1. Redis phiên bản/edition, topology standalone/Sentinel/Cluster.
2. RAM, CPU, storage, filesystem, disk IOPS và network RTT.
3. Dataset đại diện: số key, kích thước value, phân bố String/Hash/Set/Sorted Set/Streams, TTL và expiration.
4. Ghi/đọc theo thời gian, mức concurrency, rate cập nhật, các job blocking.
5. Cấu hình RDB, `appendonly`, `appendfsync`, lịch AOF rewrite, số replica.
6. Java client, retry/timeout, connection pool, DNS/topology refresh và warm-up.
7. Fault trigger, test duration, mốc đo và điều kiện xác nhận khôi phục.

| Kịch bản | Điều kiểm chứng |
| --- | --- |
| Clean restart | Thời gian load và phục hồi bình thường; **không đại diện** power loss |
| Unclean process termination | Dữ liệu/ACK sau lỗi process, khôi phục file |
| OS/power/disk failure trên lab | Tác động write chưa fsync và storage |
| Primary failover | Detection, promotion, replica lag, Java reconnect |
| Restore sang máy khác | Restore backup thật, secrets/config/ACL/index, throughput sau restore |
| Dữ liệu lớn và đang rewrite | RTO/RPO khi copy-on-write và I/O căng thẳng |

Thử nhiều lần, đo p50/p95/p99 và trường hợp xấu, không chỉ lấy một kết quả “restart nhanh nhất”.

## 7. Đo RPO bằng nhật ký write đã ACK độc lập

**Sai lầm phổ biến:** lưu con số “last write ID” trong chính Redis đang thử, rồi sau restart chỉ đọc lại con số đó. Nếu bản ghi marker cũng mất, phép đo có thể che giấu các write bị mất.

Dùng một generator lưu **nhật ký write đã được client xác nhận** vào nơi **độc lập với Redis** (ví dụ storage/test DB riêng, có quy trình fsync hoặc độ bền đã kiểm chứng).

```text
runId = redis-recovery-20261129-a
writeId = runId + ":" + sequence
key = lab:recovery:<runId>:<sequence>
value = checksum / deterministic payload

WriteRecord:
  sequence, sentAt, ackAt, key, expectedChecksum,
  attemptId, result=ACKED / UNKNOWN / FAILED
```

Ví dụ các lệnh trên Redis **thử nghiệm**:

```redis
SET lab:recovery:runa:000001 "checksum-1"
SET lab:recovery:runa:000002 "checksum-2"
SET lab:recovery:runa:000003 "checksum-3"
```

Trong phép đo này, **không đặt TTL** cho marker đến khi xong đối soát. Nếu key hết hạn theo policy, thiếu key không chứng minh persistence làm mất dữ liệu.

Sau sự cố và phục hồi:

1. Đọc danh sách các write đã **ACK trước T_failure** từ external log.
2. Đọc lại **từng key và checksum**; không chỉ kiểm tra ID cuối hoặc `DBSIZE`.
3. Đếm write thiếu, sai payload, các “lỗ hổng” giữa sequence; phân loại write `UNKNOWN` riêng.
4. Xác định mốc thời gian write cuối đã ACK còn được khôi phục; báo cáo khoảng mất theo thời gian và số lượng.
5. Ghi điều kiện bài thử, loại sự cố, replication lag và trạng thái persistence/rewrite tại thời điểm failure.

```text
acknowledged = số write có reply thành công và external log đã ghi nhận
lostAcked = số write ACKED không tìm thấy/không đúng checksum sau restore
lossRatio = lostAcked / acknowledged
observedLossTime = T_latestAckedBeforeFault - T_lastRecoveredAcked
```

Nếu external log có độ trễ hoặc mất ACK record khi test harness crash, kết quả chỉ là cận dưới của số ACK; **không được khẳng định không mất dữ liệu** khi chứng cứ không đầy đủ.

**Unknown outcome:** client mất kết nối sau khi gửi `SET` có thể không biết lệnh đã commit hay chưa. Không gán trường hợp này thành “Redis làm mất một write đã ACK”; ghi riêng để đánh giá retry/idempotency.

## 8. Đo RTO theo workflow nghiệp vụ

Thiết lập probe bên ngoài Redis và hệ thống chịu sự cố, gắn timestamp cùng clock nguồn đáng tin:

```text
T0 failure injected/detected
T1 Redis port/PING available
T2 key marker + test write/read verified
T3 Java reconnect & pool/topology healthy
T4 Stream consumer can read/ACK test message
T5 API p95/error rate stable over defined window

Observed business RTO = T5 - T0
```

Không chỉ nhìn `PING`. **Readiness** nên kiểm tra dữ liệu quan trọng, khả năng ghi, một workflow (ví dụ API đọc khóa học + xử lý một job test), và p95/p99 dưới tải đại diện. Các mốc T1..T5 có thể chồng nhau, không cộng tất cả khoảng tuyệt đối.

Khi thử Redis làm cache, cần đo cả database hit surge sau restart, tránh kết luận RTO đã đạt nếu Redis lên nhưng SQL quá tải khiến API lỗi.

## 9. Các lệnh quan sát an toàn

Trên Redis đã được cấp quyền:

```redis
INFO server
INFO persistence
INFO replication
INFO memory
INFO stats
LATENCY LATEST
LASTSAVE
```

| Chỉ số thường gặp | Diễn giải cần kiểm chứng |
| --- | --- |
| `rdb_bgsave_in_progress`, `rdb_last_bgsave_status` | Snapshot đang chạy/thành công hay lỗi |
| `rdb_last_save_time` / `LASTSAVE` | Mốc RDB lưu thành công, **không** phải AOF fsync cuối |
| `aof_enabled`, `aof_rewrite_in_progress` | AOF đã bật/trạng thái rewrite |
| `aof_current_size`, `aof_base_size` | Độ lớn AOF theo phiên bản |
| `aof_pending_bio_fsync`, `aof_delayed_fsync` | Dấu hiệu fsync chậm/tồn đọng |
| `used_memory`, `used_memory_rss` | RAM Redis dữ liệu/overhead, không phải file size |
| Replica state/offset/lag | Khả năng replica đã nhận thay đổi |
| `LATENCY LATEST` | Các sự kiện latency Redis quan sát được |

Tên metric có thể khác theo phiên bản/edition; không viết parser giả định mọi trường luôn hiện diện. Phối hợp Redis metrics với disk IOPS/latency, filesystem logs, hệ điều hành, container, Sentinel/Cluster logs và timestamp ứng dụng.

## 10. RDB snapshot: ảnh chụp và khoảng trống giữa các lần lưu

Ví dụ chính sách trong `redis.conf` **chỉ để đọc hiểu**:

```conf
save 900 1
save 300 10
save 60 10000
dbfilename dump.rdb
```

`save 900 1` không có nghĩa “cứ đúng 900 giây luôn chụp ảnh”, mà xét điều kiện đủ thay đổi trong khoảng thời gian tương ứng. RDB thường được tạo qua background save, có chi phí fork/copy-on-write và disk I/O.

Trên Redis thử nghiệm:

```redis
BGSAVE
INFO persistence
LASTSAVE
```

**RPO RDB:** giả sử snapshot thành công lúc 10:00 và máy mất lúc 10:04:30, restore **chỉ bằng snapshot 10:00** có thể thiếu các thay đổi 4 phút 30 giây. Replica/AOF/backup khác có thể giảm mất dữ liệu, nên phải chỉ rõ nguồn phục hồi trong bài đo.

**RTO RDB:** tải nhanh hay chậm tùy kích thước file, tốc độ I/O, RAM, các module/index và mức khởi động ứng dụng. Snapshot có thể làm tăng memory copy-on-write khi nhiều ghi diễn ra, gây áp lực RAM và write latency. Khi `BGSAVE` lỗi, policy như `stop-writes-on-bgsave-error` có thể làm Redis từ chối ghi trong điều kiện tương ứng; không retry vô hạn mà bỏ qua nguyên nhân.

Một file RDB mới tạo **không phải backup đã kiểm chứng** cho đến khi đã thử restore trên môi trường cách ly.

## 11. AOF và độ bền theo chính sách fsync

Ví dụ:

```conf
appendonly yes
appendfsync everysec
```

| Mode | Hành vi | Đánh đổi |
| --- | --- | --- |
| `always` | Yêu cầu fsync chặt hơn theo cơ chế AOF | Giảm write loss window; có thể tăng p99 ghi |
| `everysec` | Fsync theo nhịp khoảng mỗi giây | Có thể mất write gần đây khi sự cố OS/power; **không là cam kết trần đúng một giây** |
| `no` | Để OS flush theo cơ chế của nó | Khó dự đoán mức độ dữ liệu chưa flush |

`appendfsync always` **không bảo đảm zero data loss** trong mọi trường hợp: storage/OS/hypervisor có thể lỗi, cả máy/disk có thể hỏng, và replica được promote có thể thiếu write primary đã ACK.

### AOF rewrite và thời gian startup

```conf
auto-aof-rewrite-percentage 100
auto-aof-rewrite-min-size 64mb
```

Redis có thể rewrite AOF để tạo biểu diễn compact của trạng thái. Redis 7+ thường sử dụng **multi-part AOF**: base file, incremental file(s) và manifest. Không xóa file có vẻ “cũ” thủ công vì có thể làm hỏng chuỗi cần load.

```redis
INFO persistence
BGREWRITEAOF
```

`BGREWRITEAOF` chỉ thực hành trên Redis thử nghiệm. Rewrite tiêu tốn I/O, CPU và bộ nhớ; benchmark với workload ghi, AOF size và tình huống rewrite đang chạy. Thời gian load phụ thuộc phiên bản, kích thước dữ liệu và định dạng base/incremental; không mặc định AOF luôn chậm hơn RDB theo cùng một tỷ lệ cố định.

## 12. Khi bật đồng thời RDB và AOF

```conf
save 900 1
save 300 10
appendonly yes
appendfsync everysec
```

Bật cả hai có thể cung cấp snapshot thuận tiện để backup và AOF để có điểm phục hồi mới hơn. Nhưng phải cấp RAM/copy-on-write, disk headroom và IOPS cho cả hai; đánh giá các lỗi snapshot/rewrite và startup khi AOF hiện diện.

Khi cả hai được bật, Redis **thường ưu tiên AOF** để load trạng thái mới hơn lúc khởi động. Cơ chế nạp thực tế còn phụ thuộc version và cấu trúc AOF; không tự ghép một RDB bất kỳ với một AOF bất kỳ rồi cho rằng tạo đúng snapshot.

`aof-use-rdb-preamble yes` (trong bản Redis hỗ trợ) dùng phần **RDB preamble cho base AOF** sau rewrite; nó **khác** với bật lịch RDB snapshot qua `save`. Ba khái niệm phải tách bạch: RDB snapshots, AOF logging/fsync, và AOF rewrite với RDB-format base.

**Dù chọn RDB + AOF**, phải đo khôi phục thực sự, chứ không chỉ kiểm tra hai dòng config đã được bật.

## 13. WAIT và WAITAOF: mức xác nhận bổ sung, không phải phép màu

Redis cung cấp các lệnh tăng mức xác nhận của write trên những triển khai hỗ trợ.

### WAIT — chờ replica xác nhận đã nhận write

```redis
SET lab:durability:example "value-1"
WAIT 1 1000
```

`WAIT numreplicas timeout` đợi số replica tối thiểu đã **xác nhận nhận** các write trước đó trên **cùng kết nối** trong phạm vi thời gian mili giây. Ví dụ đợi tối đa 1.000 ms để ít nhất một replica báo đã nhận cập nhật, tùy trạng thái topology.

**Giới hạn:** `WAIT` **không chứng minh replica đã fsync write xuống đĩa**, không bảo đảm replica đó sẽ được promote, cũng không tạo transaction đồng bộ tuyệt đối. Giá trị trả về là **số replica thực sự xác nhận**, phải so sánh với yêu cầu; không coi lệnh luôn thành công chỉ vì không ném exception.

### WAITAOF — chờ xác nhận AOF fsync theo cấu hình hỗ trợ

Redis 7.2+ có `WAITAOF` trên những triển khai phù hợp. Dạng sử dụng:

```redis
SET lab:durability:aof "value-2"
WAITAOF 1 1 1000
```

Thứ tự các tham số là `numlocal numreplicas timeout`: ví dụ yêu cầu local AOF fsync và một replica AOF, chờ tối đa 1.000 ms. Kết quả thể hiện số lượng local/replica đã đạt mức xác nhận theo lệnh; **phải kiểm tra reply và tính năng thực tế**. Nếu deployment không bật AOF hoặc không hỗ trợ `WAITAOF`, không thể “gọi lệnh rồi tin rằng dữ liệu đã chắc chắn bền”.

**WAITAOF không thay thế thiết kế RPO/RTO:** mất cả vùng, sự cố disk, topology failover, hoặc side effect ở SQL/HTTP vẫn cần phục hồi riêng. Sử dụng thêm round-trip/chờ I/O có thể tăng p99 nên chỉ áp dụng khi nghiệp vụ yêu cầu và đã benchmark.

### Quy tắc khi ứng dụng Java dùng các lệnh chờ

- Ghi và `WAIT`/`WAITAOF` trên **cùng connection** theo thứ tự đúng.
- Kiểm tra số replica/độ bền thực tế mà reply xác nhận.
- Chọn timeout trong **deadline tổng** của request.
- Nếu timeout/mất reply sau khi gửi `SET`, trạng thái write có thể **không xác định**; tránh retry mù với thao tác không idempotent như `INCR`.
- Theo dõi ảnh hưởng tới throughput, p95/p99 và backlog fsync.

## 14. Replication, Sentinel và Cluster: giảm downtime nhưng không tự khắc phục RPO

Một node Redis primary có thể replication tới replica:

```text
Java -> primary: SET key newValue -> ACK
             |
             +-- replication async --> replica A
             +-- replication async --> replica B

primary chết khi replica A/B chưa nhận write
        |
        v
promotion -> có thể thiếu write đã ACK
```

**Sentinel** hoặc **Redis Cluster** có thể tự động phát hiện failure và chọn primary mới theo cơ chế riêng. Chúng có ích cho availability, nhưng **không bảo đảm tất cả các write được ACK trước lỗi sẽ xuất hiện trên primary mới**.

Trong diễn tập failover cần đo:

1. Thời điểm primary bị lỗi và thời điểm hệ thống phát hiện.
2. Thời điểm replica được promote và service discovery/topology cập nhật.
3. Thời điểm Java client reconnect, xử lý `READONLY`/`MOVED`/`ASK` hoặc lỗi chuyển vai trò.
4. Các write đã ACK trước sự cố **còn trên primary mới** và những write mất.
5. Độ trễ, lỗi trong khoảng chuyển vai và thời điểm consumer/service phục hồi.

### min-replicas-to-write không phải bảo đảm đồng bộ

Các cấu hình như `min-replicas-to-write` và `min-replicas-max-lag` có thể khiến primary từ chối write nếu không có đủ replica đáp ứng điều kiện lag. Điều đó **giảm rủi ro** ghi khi replica không đủ khỏe, nhưng không biến replication bất đồng bộ thành commit đồng bộ tuyệt đối và không bảo vệ được mọi cửa sổ failover.

### RTO ở Redis Cluster khác standalone

Cluster thường cần định tuyến lại slot, refresh topology, chuyển connection pool, và chờ state ổn định. Một client không cluster-aware có thể gặp `MOVED`/`ASK` và thất bại, dù cluster đã có primary phục vụ. Vì vậy phải đo **Java API readiness**, không chỉ kiểm tra server Redis trả `PONG`.

## 15. Sao lưu, phục hồi và diễn tập disaster recovery

### Persistence khác backup

RDB/AOF nằm trên node đang chạy chủ yếu phục vụ **khởi động lại node**. Backup phục vụ những kịch bản như mất ổ đĩa, xóa nhầm key, dữ liệu bị thay đổi sai, ransomware hoặc mất vùng hạ tầng.

Một kế hoạch backup tối thiểu gồm:

- Lịch tạo bản backup; nguồn và loại file (RDB, AOF hoặc snapshot của nền tảng).
- **Backup consistency:** bản sao được tạo bằng phương pháp đảm bảo file nhất quán; với AOF đa phần cần manifest và các file liên quan.
- Storage tách máy/zone hoặc tài khoản theo mô hình rủi ro; quyền truy cập giới hạn, mã hóa và retention phù hợp.
- Checksum, ngày giờ, Redis version, config, module compatibility, encryption keys/secrets và thông tin topology.
- Cách tìm bản backup mới nhất **đã được xác minh**, không lấy “file tồn tại” làm chứng cứ đủ.
- Quy trình phục hồi thử trên môi trường cách ly và đối soát dữ liệu.

**Không** copy ngẫu nhiên các file AOF đang ghi hoặc xóa các incremental file do tưởng đã cũ. Trên Redis 7+, các file AOF cùng manifest cần được xử lý như **một tập nhất quán** theo phiên bản/backup tool. Bản backup snapshot của storage cũng phải có cơ chế bảo đảm tính nhất quán mà nền tảng đã chứng minh.

### Recovery drill nên kiểm chứng gì?

1. Tạo bản backup bằng quy trình chuẩn trên môi trường thử nghiệm.
2. Chuyển bản backup sang node/volume khác.
3. Khởi động Redis tương thích bằng cấu hình phù hợp, không dùng lại đường dẫn dữ liệu production.
4. Kiểm tra các key mẫu, value checksum, TTL, Streams, groups, bộ đếm, modules.
5. Chạy API/worker kiểm chứng và đo thời gian **từ lúc cần restore đến BUSINESS_READY**.
6. Ghi thời điểm backup, phiên bản, checksum, kết quả, sai lệch và các bước chạy thủ công.
7. Tập xử lý trường hợp bản backup cuối hỏng/mất: có bản trước, offsite, event replay hay không?

**Đừng dùng restore trực tiếp lên Redis production để “thử nhanh”**. Restore là thao tác có thể thay thế trạng thái; phải có môi trường cách ly hoặc quy trình chuyển đổi/rollback đã được duyệt.

## 16. TTL và eviction: vì sao key thiếu sau restore chưa chắc là lỗi RDB/AOF?

Redis TTL dùng thời hạn hết hạn gắn với key. Khi restore dữ liệu, các key có hạn đã qua có thể biến mất khi được nạp/truy cập theo ngữ nghĩa Redis; đó có thể là **hành vi đúng của expiration**, không phải write loss do persistence.

Ví dụ lab:

```redis
SET lab:recovery:ttl "temporary" EX 30
TTL lab:recovery:ttl
PTTL lab:recovery:ttl
```

Nếu mất kết nối 2 phút rồi khởi động lại, việc key hết hạn là đúng. Tương tự:

- `DEL`/`UNLINK` chủ động xóa dữ liệu.
- `XTRIM` cắt entry Stream.
- `EXPIRE` áp TTL cho toàn key; Streams và consumer group biến mất khi key bị xóa.
- Chính sách `maxmemory` có thể eviction key trong phạm vi policy.
- Cache rebuild có thể chủ động invalidate một namespace.

**Phép đo RPO cần key marker không có TTL và không bị nghiệp vụ xóa.** Sau đó đo TTL/eviction **riêng** để xác định ứng dụng xử lý đúng dữ liệu tạm thời.

Các cấu trúc List/Hash/Sorted Set cũng cần đối soát **nội dung**, không chỉ số lượng key. Ví dụ Sorted Set cần kiểm tra member/score, Stream cần kiểm tra ID/payload và trạng thái group/pending.

## 17. Streams và job queue sau phục hồi

Nếu Redis là nền tảng queue, thành công của `GET healthkey` chưa nói gì về những công việc đang dang dở.

Một bài kiểm thử Streams nên gồm:

```redis
XADD lab:recovery:jobs * type encode jobId job-42
XGROUP CREATE lab:recovery:jobs group:worker 0 MKSTREAM
XREADGROUP GROUP group:worker worker-a COUNT 1 STREAMS lab:recovery:jobs >
XPENDING lab:recovery:jobs group:worker
```

**Thứ tự setup thực tế:** nếu group đã tồn tại sẽ báo lỗi, vì vậy chỉ tạo group một lần trên test namespace. Đoạn lệnh minh họa key/group mới; giữ nguyên một entry pending trước sự cố để sau restore kiểm tra recovery.

Sau khi Redis phục hồi:

1. Kiểm tra entry, Stream ID, consumer group và PEL có mặt hay không theo chính sách retention.
2. Nếu worker-a chết trước ACK, cho worker phục hồi xem `XPENDING` và dùng `XAUTOCLAIM` khi đáp ứng idle-time và phiên bản.
3. Đối soát tác vụ có side effect bên ngoài đã xảy ra hay chưa.
4. Chỉ `XACK` khi nghiệp vụ đã ghi kết quả an toàn; xử lý duplicate bằng idempotency.
5. Kiểm tra liệu AOF/RDB/replica có còn entry bị mất do failover hoặc trim, không chỉ khẳng định “Stream key còn”.

Ví dụ:

```redis
XAUTOCLAIM lab:recovery:jobs group:worker worker-b 60000 0-0 COUNT 10
```

Một consumer group tự biết pending **không đồng nghĩa worker tự động khởi động lại hoặc tác vụ chắc chắn hoàn tất**. Cần worker supervisor, dead-letter queue, retry budget và business reconciliation.

### Reliable List queue

Với `BLMOVE ready processing RIGHT LEFT timeout`, recovery phải kiểm tra **cả ready và processing list**, cùng các lease/receipt do app quản lý. Nếu chỉ đo `LLEN ready = 0` có thể báo queue rỗng trong khi hàng nghìn job đang treo ở processing.

## 18. Java: probe đọc dữ liệu sau restart có deadline

Mã minh họa sau sử dụng Jedis để **quan sát phục hồi** trên Redis thử nghiệm. Một công cụ điều phối diễn tập riêng phải ghi timestamp T0 khi sự cố xảy ra; chương trình này chỉ đo khoảng từ lúc probe bắt đầu cho đến lúc key marker đọc được, **không tự đo đầy đủ RTO nghiệp vụ**.

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.exceptions.JedisConnectionException;

import java.util.concurrent.TimeUnit;

public class RedisRecoveryProbe {
    public static void main(String[] args) throws InterruptedException {
        final String key = "lab:recovery:baseline";
        final String expected = "ready";
        final long start = System.nanoTime();
        final long deadline = start + TimeUnit.MINUTES.toNanos(5);
        final long pollEveryMillis = 250;

        while (System.nanoTime() < deadline) {
            try (Jedis jedis = new Jedis("localhost", 6379)) {
                String ping = jedis.ping();
                if ("PONG".equals(ping)) {
                    String value = jedis.get(key);
                    if (expected.equals(value)) {
                        long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                                System.nanoTime() - start);
                        System.out.println("DATA_READY after "
                                + elapsedMs + " ms since probe start");
                        return;
                    }
                    // Missing marker may be real data loss: record separately.
                    System.out.println("Redis reachable, marker=" + value);
                }
            } catch (JedisConnectionException ex) {
                System.out.println("Redis not reachable yet");
            }
            Thread.sleep(pollEveryMillis);
        }
        throw new IllegalStateException("DATA_NOT_READY before deadline");
    }
}
```

**Chuẩn bị:** trên Redis lab, đặt `SET lab:recovery:baseline ready` trước khi chạy recovery drill và **không gắn TTL**. Nếu khôi phục từ snapshot cũ hơn việc tạo marker, test thất bại có thể phản ánh mất dữ liệu đã ACK — phải phân loại riêng, không chỉ cho rằng server chưa lên.

**Hạn chế của ví dụ:**

- Chỉ kết nối tới localhost standalone; production Cluster/Sentinel cần client/topology phù hợp.
- Mỗi lần polling tạo connection mới để giữ ví dụ độc lập; production nên dùng managed pool và metrics, không poll quá dày.
- Không xác thực ACL/TLS hay toàn bộ dataset, không kiểm tra API latency, consumer group và worker.
- Chỉ có một marker nên không đo chính xác RPO; phải dùng **external ACK ledger** như mục 7.
- Mốc thời gian từ probe start, không từ failure controller. Phải đồng bộ hai nguồn thời gian nếu tính RTO.

## 19. Benchmark: đo latency và chi phí ngoài RPO/RTO

Độ bền cao hơn thường tiêu tốn tài nguyên. Mỗi phương án cần một bộ đo cùng tải:

| Chỉ số | Phương pháp |
| --- | --- |
| Write p50/p95/p99 | Đo client-side theo loại lệnh và payload; tách network/Redis/disk |
| Read p95/p99 | Đo GET/MGET/Hash/Sorted Set/Stream theo dataset tương ứng |
| Throughput | Số write/read thành công mỗi giây với concurrency cố định |
| BGSAVE duration | Metrics `INFO persistence`, snapshot logs |
| AOF rewrite duration | Metrics rewrite, kích thước AOF trước/sau |
| Disk IOPS/fsync delay | OS metrics, disk latency, `aof_delayed_fsync` |
| RSS, copy-on-write, memory peak | Redis memory + OS metrics; chú ý snapshot/rewrite |
| Cold start/recovery load | Từ process launch đến DATA_READY |
| Business RTO | Từ failure T0 đến app ổn định |
| Observed RPO | External ACK ledger đối chiếu sau restore |
| Error rate / unknown outcomes | Logs client, timeout/connection failure, failover |

Đo riêng giai đoạn **steady state**, **RDB snapshot**, **AOF rewrite**, **restart/reload** và **failover**. Nếu chỉ đo Redis trống với 100 key thì không đại diện cho nhiều GB dataset, stream backlog và hàng chục JVM reconnect cùng lúc.

### Ví dụ kết quả **giả định** (không phải benchmark Redis chính thức)

| Chính sách trong cùng bài lab | Write p99 | Business RTO | Observed RPO | Đánh giá theo mục tiêu |
| --- | ---: | ---: | ---: | --- |
| RDB mỗi đợt snapshot | 5 ms | 42 s | 160 s | Không đạt RPO ≤ 5 s |
| AOF everysec | 8 ms | 55 s | 2 s | Đạt ví dụ RPO ≤ 5 s, RTO ≤ 60 s |
| AOF always | 26 ms | 57 s | 0 s trong lần thử | Cần xem p99 ngân sách và thử nhiều lần |
| Failover sang replica có lag | 9 ms trước lỗi | 18 s | 4 s | RTO tốt nhưng cần bảo vệ window write loss |

**Không suy từ một lần “observed RPO = 0” ra cam kết “RPO luôn 0”.** Chạy lại nhiều lần, thay đổi kịch bản và có sai số/độ tin cậy thống kê. Việc lựa chọn là theo **SLO của nghiệp vụ**, không phải so sánh số nào nhỏ nhất trong bảng mô phỏng.

## 20. Decision tree: chọn chính sách dựa trên điều kiện cụ thể

```text
Dữ liệu có nguồn tái tạo đáng tin cậy?
   |
   +-- Có -> Thời gian rebuild + tải nguồn có đạt RTO?
   |          |
   |          +-- Có  -> Thử không persistence hoặc RDB + cache warm plan
   |          +-- Không -> RDB/AOF để giảm rebuild, benchmark restore
   |
   +-- Không -> RPO được phép mất bao nhiêu?
                |
                +-- Nhiều phút -> RDB có thể phù hợp nếu restore đạt SLO
                |
                +-- Vài giây -> Thử AOF everysec + replica/backup
                |
                +-- Rất nhỏ  -> AOF always/WAITAOF với ràng buộc phù hợp,
                              cân nhắc source of truth/broker/DB mạnh hơn
   |
   v
Đã đạt RPO/RTO trong clean + crash + failover + restore offsite?
   |
   +-- Chưa -> chỉnh kiến trúc/config hoặc yêu cầu nghiệp vụ
   |
   +-- Rồi -> kiểm tra p99 ghi, CPU, RAM, disk, backup, runbook
               |
               v
          Triển khai có giám sát + diễn tập định kỳ
```

**Lưu ý:** đường đi này là **hướng thử nghiệm ban đầu**, không phải quy tắc quyết định tự động. Ví dụ nếu ứng dụng có nhiều replica, một sự cố primary được xử lý nhanh nhưng replica lag; nếu muốn RPO nhỏ hơn cần đánh giá cả replication protocol và độ bền nguồn dữ liệu chính, không chỉ tăng tần suất snapshot.

### Tối ưu theo giá trị dữ liệu

- Dữ liệu dễ rebuild: ưu tiên availability, tự chữa cache, tránh gây tải SQL đột ngột.
- Dữ liệu quan trọng nhưng có event log gốc: ưu tiên replay, idempotency, checkpoint và định kỳ đối soát.
- Dữ liệu chỉ tồn tại trong Redis: cần thiết kế backup/restore, multiple failure domains, RPO và recovery testing chặt hơn.
- Dữ liệu cần bảo đảm pháp lý/tiền: xác định hệ thống giao dịch chủ đạo, không dùng giả định “Redis replication + AOF = tuyệt đối không mất”.

## 21. Runbook ứng phó sự cố và trở lại phục vụ

Một runbook nên xác định người chịu trách nhiệm, quyền thao tác, ngưỡng RTO/RPO và cách chuyển người phụ trách khi thử nghiệm không đạt.

1. **Detect:** nhận cảnh báo, ghi mốc T0, nhận diện node/shard/region bị ảnh hưởng.
2. **Contain:** ngừng thao tác gây hại, chặn vòng retry gây bão, không tùy tiện xóa file persistence.
3. **Choose recovery:** failover an toàn nếu có replica; nếu không, phục hồi từ file/bản backup đã xác minh.
4. **Preserve evidence:** giữ log, metrics, snapshot và timeline để xác định những write ACK bị mất.
5. **Restore service:** kiểm tra topology, ACL/TLS, data readiness, API/worker readiness.
6. **Reconcile:** đối chiếu transaction/event/Streams, xác định các message trùng hoặc mất, backfill từ source of truth nếu có.
7. **Warm and monitor:** tăng lưu lượng dần, theo dõi DB overload/cache stampede, error rate, p95/p99.
8. **Close incident:** công bố observed RPO/RTO và các bất thường, ghi action items và kế hoạch thử lại.

Không tuyên bố DONE chỉ vì service lên. Phải nêu dữ liệu đã phục hồi đến mốc nào và những yêu cầu chưa được xử lý.

## 22. Lỗi phổ biến và cách xử lý

| Triệu chứng | Nguyên nhân/hiểu sai | Cách xử lý |
| --- | --- | --- |
| Redis `PING` được nhưng API vẫn timeout | Java reconnect/pool/warm cache chưa xong | Đo BUSINESS_READY, không chỉ port availability |
| Observed RPO luôn bằng 0 dù crash bất ngờ | Probe log/marker cũng nằm trong Redis | Dùng external ACK ledger, kiểm từng checksum |
| `LASTSAVE` mới nên tin AOF an toàn | LASTSAVE là RDB snapshot time | Xem metrics AOF và external recovery test |
| RDB restore mất write gần nhất | Snapshot cũ hơn thời điểm lỗi | Đo backup age, cân nhắc AOF/replay |
| AOF everysec mất hơn 1 giây | Fsync trễ, lỗi OS/storage, write workload, crash type | Không dùng 1 giây là SLO cứng, đo p99 fsync |
| AOF always làm write p99 quá cao | Disk sync latency/IOPS | Benchmark, chọn hardware/policy phù hợp |
| Startup nạp AOF rất lâu | Dataset/log lớn hoặc disk chậm | Rewrite/restore drill, kiểm tra format/manifest |
| Rewrite gây RAM/latency spike | Fork và copy-on-write/disk contention | Đo memory peak, schedule và headroom |
| File AOF bị lỗi sau “dọn log cũ” | Xóa incremental/manifest tùy tiện | Chỉ thao tác bằng công cụ/runbook phù hợp |
| Có replica nhưng failover mất write đã ACK | Replication async, lag | Đo lag và ACK loss, xem WAIT/WAITAOF khi phù hợp |
| Key TTL thiếu sau restart | Deadline đã đến, expire/eviction | Phân biệt mất dữ liệu với lifecycle bình thường |
| Stream còn key nhưng worker không chạy | Group pending/consumer recovery không thực hiện | XPENDING/XAUTOCLAIM, idempotency, worker supervisor |
| `DBSIZE` khớp nhưng dữ liệu sai | Mất/sai value, trùng hoặc khác key | Đối soát từng key/checksum, không chỉ đếm |
| Có backup nhưng DR chậm | Chưa thử restore/download, thiếu secrets/config | Diễn tập offsite restore, version compatibility |
| Retry của Java tạo hai lần xử lý | Timeout sau write có outcome không rõ | Operation ID, idempotency, đối soát |
| `WAIT` trả thấp hơn replica yêu cầu | Replication chưa bắt kịp trước timeout | Kiểm reply, không coi wait là bảo đảm toàn bộ |
| Test chỉ trên Redis rỗng nên đạt RTO | Không có workload/dataset lớn | Benchmark với size, write rate, topology thật |
| RTO tốt nhưng DB chính quá tải | Cache stampede sau restart | Warm-up, single-flight, rate limit và fallback |

## 23. Bài thực hành: đo lường có bằng chứng

### Bài A — Tính RPO từ write ledger

Tạo một bảng external log giả định gồm 10 write, có `sequence`, `ackAt` và checksum. Cho sự cố xảy ra sau write #10; sau restore chỉ còn đúng các write #1–#7.

1. Tính số ACK bị mất: **3 write**.
2. Nếu ACK #7 lúc 12:00:05, ACK #10 lúc 12:00:08, observed loss window khoảng **3 giây** theo mốc ACK.
3. Vì sao không thể suy số write mất từ `DBSIZE` nếu có key thuộc ứng dụng khác?
4. Nếu write #9 còn nhưng #8 mất, phải báo cáo như thế nào?
5. Những write không nhận ACK trước khi lỗi nên phân loại thế nào?

### Bài B — Đo thời gian ba cấp

Giả sử T0 = 0, Redis PING lúc 12s, GET/SET kiểm tra lúc 20s, Java reconnect lúc 35s, API ổn định lúc 65s.

1. Tính Redis availability 12s, data readiness 20s, business RTO 65s.
2. Với RTO mục tiêu 60s, kết luận **không đạt** dù Redis đã lên.
3. Đề xuất năm thước đo giúp tìm bottleneck: load AOF, network reconnect, cache miss, SQL throughput, p99.
4. Vì sao không cộng 12+20+35+65?

### Bài C — So sánh policies trong staging

Dùng cùng dataset/workload và lập kế hoạch bốn thử nghiệm: RDB, AOF everysec, AOF always, RDB+AOF. Với mỗi chế độ, thu thập:

- Write/read p99 trước lỗi, trong snapshot/rewrite.
- Bản ghi ACK ở external ledger, số/độ cũ dữ liệu mất.
- Redis load time, API business RTO, mức dùng RAM/disk.
- Số lần test, kịch bản crash/failover/restore.
- Chi phí và lý do chọn chính sách theo một RPO/RTO được phê duyệt.

**Không thực hiện fault injection trên Redis production.**

### Bài D — Restore backup và kiểm tra TTL/Streams

Dựng Redis lab có một String bền, một key TTL 30 giây, Sorted Set và một Stream có consumer group/entry pending. Tạo backup theo hướng dẫn môi trường lab rồi phục hồi trên node cách ly.

1. Kiểm tra String và score Sorted Set.
2. Đánh giá key TTL hết hạn sau 2 phút gián đoạn: đó có phải mất dữ liệu ngoài ý muốn?
3. Kiểm tra Stream ID/PEL, giải thích cách worker khác resume.
4. Đo chênh lệch thời gian snapshot/backup đến lúc API của ứng dụng test phục hồi.
5. Nêu dữ liệu nào cần được đọc lại từ source of truth trước khi phục vụ.

### Bài E — Đề xuất policy cho nền tảng học tập

Một hệ thống có 5 triệu cache entries, 50.000 session và Stream hàng đợi gửi email. Database chính giữ dữ liệu bài học, nhưng Stream không có nguồn replay khác.

- Chia ba nhóm theo giá trị dữ liệu và khả năng tái tạo.
- Đề xuất ban đầu RDB/AOF/replica và nơi giữ bản backup.
- Định nghĩa RPO/RTO riêng cho mỗi nhóm.
- Lập kịch bản mất primary, restore từ backup, warm-up 20 JVM.
- Nêu vì sao có thể cần outbox cho email thay vì phụ thuộc duy nhất vào Stream.
- Định nghĩa dashboard: snapshot/fsync, lag, lost ACK, pending, API p99.

## 24. Câu hỏi tự kiểm tra

1. RPO và RTO khác nhau ở đối tượng đo nào?
2. Vì sao RTO cần bao gồm Java reconnect và cache warm-up?
3. Vì sao RDB snapshot 5 phút trước không bảo đảm RPO 5 giây?
4. AOF everysec có cam kết không bao giờ mất quá 1 giây write không?
5. `appendfsync always` có thể tăng loại chi phí nào?
6. Replication bất đồng bộ khác backup offsite ở điểm nào?
7. `WAIT` bảo đảm replica đã fsync write chưa?
8. `WAITAOF` yêu cầu kiểm tra kết quả gì?
9. RDB + AOF có nghĩa Redis tự gộp bất kỳ hai file backup tùy ý không?
10. Tại sao Redis 7 multi-part AOF không nên bị dọn file thủ công?
11. Thử clean restart có thay thế được power-failure test không?
12. Tại sao cần lưu nhật ký write ACK độc lập với Redis đang thử?
13. Nếu write #100 còn nhưng #99 mất, tại sao chỉ đọc write cuối là không đủ?
14. Mất key đã hết TTL có nên tính là RPO loss không?
15. Vì sao Stream key còn nhưng pending worker vẫn phải được phục hồi?
16. Tại sao business RTO có thể lớn hơn Redis startup time nhiều lần?
17. Những workload nào cần đo p99 trong lúc BGSAVE/rewrite?
18. Khi mất toàn node/zone, dữ liệu AOF trên cùng host có đủ không?
19. Vì sao side effect ngoài Redis vẫn cần idempotency sau phục hồi?
20. Khi nào nên chọn database/queue khác làm nguồn dữ liệu chính?

## 25. Tổng kết

**Đo khôi phục Redis phải bắt đầu từ yêu cầu nghiệp vụ.** RPO mô tả khoảng mất dữ liệu có thể chấp nhận; RTO mô tả khoảng gián đoạn tối đa. Để biết hệ thống có đạt hay không, cần **external ACK ledger** đối soát write, fault controller ghi mốc sự cố và application probes đo tới thời điểm **BUSINESS_READY** — không chỉ `PING`.

**RDB** thích hợp làm snapshot/backup theo mốc, đổi lại có khoảng trống dữ liệu giữa các snapshot. **AOF** ghi lại thay đổi với chính sách fsync và có thể phục hồi gần hiện tại hơn, nhưng tiêu tốn I/O, cần rewrite và không miễn nhiễm lỗi disk/replication. **Replication/Sentinel/Cluster** giúp availability nhưng không bảo đảm mọi write đã ACK tồn tại ở primary mới. **Backup độc lập và restore drill** cần thiết để xử lý các sự cố lớn hoặc xóa nhầm dữ liệu.

Đối với Redis/Java, phải đo cả **latency ghi**, snapshot/rewrite, network/failover, cache stampede, session/TTL và trạng thái **Stream consumer groups/pending**. Hãy chọn policy sau khi diễn tập trên dữ liệu đại diện, so sánh kết quả với RPO/RTO đã được phê duyệt và duy trì runbook phục hồi có kiểm chứng.

### Tài liệu tham khảo

- Redis Docs — [Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/): RDB, AOF, rewrite và lựa chọn.
- Redis command reference — [BGSAVE](https://redis.io/docs/latest/commands/bgsave/), [BGREWRITEAOF](https://redis.io/docs/latest/commands/bgrewriteaof/), [LASTSAVE](https://redis.io/docs/latest/commands/lastsave/).
- Redis command reference — [INFO](https://redis.io/docs/latest/commands/info/), [WAIT](https://redis.io/docs/latest/commands/wait/), [WAITAOF](https://redis.io/docs/latest/commands/waitaof/).
- Redis Docs — [Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/), [High availability with Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/).
- Redis Docs — [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/), [Streams](https://redis.io/docs/latest/develop/data-types/streams/).

