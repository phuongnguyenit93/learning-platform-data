# Định cỡ trạng thái và chi phí khôi phục khi thay đổi quy mô

## 1. Vấn đề: thêm worker không tự làm state nhỏ đi hoặc khôi phục nhanh hơn

Trong **DATA_PROCESSING**, pipeline đọc, chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp bằng Java Collections/Stream API, đồng thời phải giải quyết batch, streaming, xử lý phân tán, cửa sổ thời gian, điều tiết tải và tính đúng khi xảy ra lỗi.

Trong một batch hữu hạn, `HashMap<GroupKey, Totals>` thường được giải phóng sau khi run hoàn tất. Với **streaming có trạng thái**, một hệ thống có thể giữ nhiều triệu khóa trong ngày hoặc tháng: ảnh hiện hành của đơn hàng, dedup ID, giá trị tổng theo nhóm, các cửa sổ chưa đóng, timer, bảng join đợi sự kiện tương ứng, và vị trí nguồn cần để replay.

Giả sử một pipeline có **640 MiB live state** trên hai worker. Khi tăng thành ba worker, người vận hành kỳ vọng CPU và độ trễ giảm. Nhưng phải trả lời:

- Những **shard/key-group** nào phải đổi owner và có bao nhiêu byte cần chuyển?
- State có nằm trong heap Java, native memory, RocksDB, SSD hay kho checkpoint từ xa?
- Dung lượng **live state** khác thế nào với **dung lượng checkpoint**, **trạng thái tạm khi di chuyển** và **RAM cần cho restore**?
- Khi một worker ngừng đột ngột, cần bao lâu để **phát hiện lỗi → lấy state → replay → chạy bình thường**?
- Nếu backlog tiếp tục tăng lúc khôi phục, có đủ thông lượng để **đuổi kịp nguồn** không?
- Retry, repartition và thay đổi parallelism có làm **tính trùng bản ghi** hoặc **lùi revision** không?
- Khi **scale-in**, tổng state có thực sự nằm vừa trên số worker ít hơn, kể cả headroom và key nóng?

Chủ đề bài học không chỉ là “chia tổng số byte cho số worker”. Ta cần một mô hình **định cỡ trạng thái, phương án gán shard, chi phí di chuyển, khả năng khôi phục và các bất biến dữ liệu** có thể đo/kiểm thử.

**Kết luận định hướng:** thay đổi số worker có thể giảm tải trung bình cho mỗi worker, nhưng **không tự giảm tổng lượng state logic**, không tự chia được hot key, và có thể gây downtime/lag nếu phải di chuyển dữ liệu lớn. Chỉ scale khi **placement, resource budget, restore và commit protocol** đã được kiểm chứng.

## 2. “Trạng thái” gồm nhiều lớp, không phải một HashMap

Để định cỡ đúng, phải biết **state được sử dụng để làm gì** và có thể tái tạo từ nguồn nào.

| Loại state | Khóa ví dụ | Giá trị ví dụ | Vì sao tồn tại |
| --- | --- | --- | --- |
| **Entity/current state** | `(tenantId,orderId)` | Revision, region, amount, deleted | Chọn ảnh hiện hành, biết đóng góp cũ để retract |
| **Aggregate state** | `(tenantId,region)` | `(sumCents,count)` | Tổng hợp tăng dần theo nhóm |
| **Window state** | `(groupKey,windowStart)` | Accumulator, dữ liệu dở dang | Tổng hợp theo event-time/processing-time window |
| **Dedup state** | `(sourceId,eventId)` | Fingerprint hoặc mốc đã xử lý | Không đếm bản gửi lại trong phạm vi retention |
| **Join state** | `(joinKey,side)` | Event chờ match, version, timeout | Join hai luồng không đồng bộ |
| **Timer metadata** | `(key,timestamp,timerType)` | Callback/expiry | Kích hoạt đóng cửa sổ, timeout hoặc TTL |
| **Source progress** | `(source,partition)` | Next offset/commit position | Khôi phục vị trí đọc phù hợp với state |
| **Output/commit metadata** | `(run,partition,resultVersion)` | Commit ID, fencing token | Tránh duplicate side effects |
| **Buffer và in-flight** | Stage/queue/worker | Event chưa commit, RPC pending | Điều tiết tải, chưa chắc là state bền vững |

**Không phải tất cả nằm trong một state backend.** Source offset có thể ở coordinator, timer trong operator runtime, dedup ở embedded store, sink metadata trong database. Tuy vậy, **mọi phần có liên quan đến tính đúng** phải được khôi phục theo một ranh giới nhất quán.

### 2.1. Ví dụ state hiện hành theo khóa

Một đơn hàng có revision:

~~~text
E01: (tenant=A, order=DH01), revision=1, region=HCM, amount=10000
E02: (tenant=A, order=DH01), revision=2, region=HN,  amount=13000
E03: (tenant=A, order=DH01), revision=3, deleted=true
~~~

Nếu công bố doanh thu của **đơn hiện hành không bị xóa**, state cần nhớ ít nhất phiên bản có thẩm quyền của DH01. Khi E02 đến, pipeline **rút** đóng góp HCM cũ rồi **cộng** đóng góp HN mới; E03 phải rút đóng góp HN. Nếu chỉ checkpoint `sum/count` mà bỏ entity revision/tombstone, một E01 được replay muộn có thể **phục sinh đơn**.

State không chỉ ảnh hưởng hiệu năng mà còn bảo vệ **ngữ nghĩa nghiệp vụ**. Không được cắt state để giảm RAM rồi giả định dedup/retraction vẫn đúng.

### 2.2. Live state, stored state và checkpoint khác nhau

- **Live logical state:** dữ liệu đang có hiệu lực theo hợp đồng, ví dụ N ảnh đơn hiện hành và các window chưa đóng.
- **In-memory footprint:** heap/native allocations, cache, hash buckets, object headers, serializer buffers, direct buffers; có thể **lớn hơn payload logic**.
- **Local persisted state:** SST files, WAL, embedded DB hoặc snapshot local; có thể chứa phiên bản cũ/compaction debt.
- **Remote checkpoint:** bản lưu bền vững dùng để phục hồi; dung lượng phụ thuộc full/incremental snapshot, compression và metadata.
- **Transferred bytes:** lượng thực sự di chuyển qua mạng khi rescale/restore, có thể ít hơn, bằng hoặc lớn hơn live state.
- **Temporary peak state:** thời điểm hai owner cùng giữ bản sao, hoặc snapshot + delta + restore cùng tồn tại.

**Không đồng nhất `state_size_bytes` với `heap_used_bytes`.** Một engine RocksDB có phần lớn state trên SSD nhưng vẫn dùng RAM cho block cache, memtable, index và network buffers. Ngược lại một `HashMap` Java có overhead lớn hơn kích thước serialized key/value.

## 3. Cần những số đo gì để định cỡ?

Một bài toán sizing cần ít nhất năm nhóm thông tin.

### 3.1. Quy mô theo khóa

| Metric | Ý nghĩa |
| --- | --- |
| `active_entity_keys` | Số thực thể cần nhớ ảnh hiện hành |
| `aggregate_group_keys` | Số nhóm tổng còn tồn tại |
| `open_window_keys` | Số cửa sổ theo khóa chưa được dọn |
| `dedup_entries` | Số event ID còn trong dedup horizon |
| `pending_join_keys` | Những key đang đợi nguồn còn lại |
| `timers_scheduled` | Số timer runtime phải theo dõi |
| `keys_added_per_second` / `keys_expired_per_second` | State có tăng dài hạn hay ổn định? |
| `hot_key_fraction` | Một vài key chiếm bao nhiêu phần lưu lượng |

Một map có **100 triệu key** mỗi key nhỏ có thể nặng hơn một map có 1 triệu key với value lớn; đồng thời workload cập nhật có thể tập trung vào 1% key dù bộ nhớ phân bố khá đều. **Cân bằng byte không đồng nghĩa cân bằng CPU.**

### 3.2. Dung lượng lưu

Đo bằng các nguồn có thẩm quyền tùy engine:

- Heap/live bytes và GC overhead trên worker.
- Native/off-heap memory, state-store cache, memtable, index.
- Local disk usage, WAL/SST, compaction backlog.
- Full checkpoint bytes; incremental delta bytes **theo từng chu kỳ**, không chỉ tổng.
- Network bytes đọc/ghi khi checkpoint, restore và rescale.
- Temporary/staging space và headroom khi snapshot hoặc phân vùng lại.

Nếu dùng một `HashMap` trong Java, có thể lấy sampling/heap dump **trên dữ liệu đại diện** để ước lượng overhead; không dùng kích thước JSON serialized làm bằng chứng về heap.

### 3.3. Thông lượng và độ trễ

Đo `input_events/s`, `processed_events/s`, `source_lag`, `checkpoint_duration`, `restore_throughput`, `state_read/write_latency`, `GC_pause`, `network_utilization`, `disk_IOPS` và `p95/p99 end-to-end latency`. Khi restore, tốc độ quan trọng là **thông lượng bền vững có thể đạt khi nhiều worker cùng khôi phục**, không phải tốc độ đỉnh của một file download.

### 3.4. Tính tái lập

Phải biết snapshot/checkpoint thuộc:

- `jobId`, `ruleVersion`, `schemaVersion`, code/operator version;
- source generation, topic/partition và vị trí offset theo từng partition;
- watermark/timer state và window policy khi có;
- partitioner/key serializer/hash version, key-group assignment;
- sink transaction/commit ID và fencing/owner epoch;
- reference/dimension version cho join;
- trạng thái của các phần đầu vào đã commit.

Nếu dữ liệu hoặc code đổi nghĩa, **đọc lại được bytes cũ** vẫn chưa bảo đảm tạo cùng kết quả.

## 4. Ước lượng memory: không lấy tổng state chia đơn giản cho số worker

Một mô hình thực dụng cho worker `w`:

\[
M_{\mathrm{required},w}\approx
\alpha_w S_{\mathrm{owned},w}
+M_{\mathrm{runtime},w}
+M_{\mathrm{buffers},w}
+M_{\mathrm{migration},w}
+M_{\mathrm{reserve},w}.
\]

Trong đó:

- `S_owned,w` là số byte state **logic/serialized** thuộc worker;
- `α_w` là hệ số chuyển từ state bytes sang footprint thực tế theo **backend và dữ liệu đo được**, không là hằng số toàn ngành;
- `M_runtime` gồm JVM, thư viện, thread stacks, metadata;
- `M_buffers` gồm queue, join/window buffers, network, operator in-flight;
- `M_migration` là overhead tạm khi nhận/gửi shard, snapshot, compaction;
- `M_reserve` để tránh sát ngưỡng và vẫn hoạt động khi burst/GC/checkpoint.

Một **effective state budget** tính từ giới hạn bộ nhớ sẽ là:

\[
S_{\mathrm{budget},w}
\le
\frac{M_{\mathrm{limit},w}
-M_{\mathrm{runtime}}
-M_{\mathrm{buffers}}
-M_{\mathrm{migration}}
-M_{\mathrm{reserve}}}{\alpha_w}
\]

nếu mẫu đo thực tế hỗ trợ mô hình gần tuyến tính và các đại lượng không bị đếm đôi.

### 4.1. Ví dụ tính ngân sách

Giả sử mỗi worker có giới hạn RAM là **768 MiB**. Đã dành riêng **128 MiB** cho runtime/buffers/headroom theo một tình huống **ổn định chưa di chuyển** và hệ số footprint **α=1,5**:

\[
S_{\mathrm{budget}}\approx
\frac{768-128}{1.5}
\approx426.7\ \mathrm{MiB}.
\]

Ta đặt ngưỡng thiết kế **420 MiB serialized-state tương đương** mỗi worker, thấp hơn cận tính toán một chút. Các con số này **chỉ dùng cho ví dụ**, không phải cấu hình RAM gợi ý cho production.

**Quan trọng:** 420 MiB chỉ là **budget ổn định** theo giả thiết. Trong rescale, có thể cần thêm bộ nhớ để giữ **state cũ và state đang nhận** đồng thời; cần một kế hoạch migration rõ, không lấy 420 làm bảo đảm peak memory khi copy shard.

### 4.2. Một key có thể lớn hơn một shard

Có engine chia state thành key-groups/shards và phân bổ lại những đơn vị đó. Nhưng nếu **một key đơn lẻ** chứa rất nhiều dữ liệu (ví dụ một session/join key tích lũy hàng triệu sự kiện), việc thêm worker **không** chia nhỏ key đó khi yêu cầu thứ tự/update nguyên tử theo key.

Cần phân biệt:

- **Số partition vật lý** của nguồn.
- **Số key-groups/shards** có thể điều phối.
- **Số worker/task** đang sở hữu key-groups.
- **Độ lớn và update rate của mỗi key hoặc shard**.

Nếu có 8 shard nhưng tăng từ 8 lên 32 worker, không phải 32 worker đều được chia state có ích: nhiều worker có thể không có shard, trừ khi thay đổi cách chia một cách hợp lệ.

## 5. Sharding, placement và key-group là ranh giới chuyển state

Hãy xem mỗi shard là **đơn vị di chuyển và phục hồi**, gồm một tập key có cùng ownership theo partitioner. Một state layout:

~~~text
Source partitions -> keyBy(OrderKey) -> state shards/key-groups
                                     -> Worker 0: S0,S3,S5
                                     -> Worker 1: S1,S2,S4
~~~

Một phương án scale-out sang ba worker:

~~~text
Worker 0: S0
Worker 1: S1,S4
Worker 2: S2,S3,S5
~~~

Những shard chuyển owner phải được **copy/restore**, có khả năng cần di chuyển timer/dedup state và gắn lại nguồn/đầu ra. Đưa mỗi key về owner mới mà **chỉ chuyển aggregate sum** là sai nếu còn phải chọn revision, retract và dedup.

### 5.1. Vì sao cần shard ổn định?

Một công thức phân phối ngây thơ như `hash(key) % workerCount` có thể chuyển rất nhiều key khi `workerCount` đổi. Dùng **logical shards/key-groups** ổn định rồi ánh xạ shards sang workers cho phép quản lý di chuyển ở mức đơn vị rõ ràng.

Không phải engine nào cũng dùng công thức shard giống nhau; key-group max parallelism, serializer, hash function và khả năng rescale có thể bị cố định bởi cấu hình/phiên bản. **Không đổi key serializer hoặc partitioner** một cách tùy tiện trong lúc khôi phục nếu state chưa được migrate theo một quy trình tương thích.

### 5.2. Chi phí placement không chỉ là bộ nhớ

Một phương án gán shard tốt thường xét đồng thời:

- `stateBytes` cần giữ và chuyển.
- `eventsPerSecond`, CPU/time mỗi event, hot key.
- Chênh lệch source locality/network.
- SSD IOPS, compaction, checkpoint write/read bandwidth.
- Tenant isolation và giới hạn truy cập.
- Chi phí di chuyển khi chuyển từ placement cũ.
- Mức độ đồng thời của recovery và headroom tạm.
- Khả năng rollback, fencing và ảnh hưởng tới SLA.

Cân bằng **byte** mà bỏ qua `eventsPerSecond` có thể đặt mọi shard nóng vào cùng một worker, gây lag dù state size tương đối nhỏ.

## 6. Scale-out, scale-in và rebalance khác nhau thế nào?

| Thao tác | Điều thay đổi | Rủi ro chính |
| --- | --- | --- |
| **Scale-out** | Thêm worker/slot, chuyển một phần shard | Network restore, checkpoint, owner handover, tạm giữ bản sao |
| **Scale-in** | Giảm worker, gom shard về worker còn lại | Không đủ RAM/disk/CPU, backlog, thời gian draining |
| **Rebalance** | Đổi owner hoặc layout ở cùng số worker | Migration không cần thiết, jitter, hotspot mới |
| **Restart cùng layout** | Worker cũ mất, khôi phục trên worker thay thế | Restore từ checkpoint và replay |
| **Upgrade code/schema** | Có thể giữ số worker nhưng đổi state format | Serializer compatibility, data migration, rollback |
| **Change key partitioner** | Thay cách key tới shard | Có thể cần repartition toàn state, tăng mạnh chi phí |

### 6.1. Scale-out không tự giảm tổng state

Với tổng state logic 640 MiB, thêm worker từ 2 lên 3 **không làm 640 thành 430**. Kỳ vọng hợp lý là **phân bố lại** khoảng 640 MiB và giảm mức sử dụng của một số worker, nếu shard đủ nhỏ để chuyển và có tài nguyên phù hợp.

Cũng cần nhớ hiệu ứng **state growth**: sau scale-out, nếu thêm nhiều key hoặc giữ dedup dài hơn, tổng state có thể tiếp tục tăng. Phải mô hình hóa tốc độ tăng chứ không chỉ chụp một ảnh hiện tại.

### 6.2. Scale-in phải kiểm tra tính khả thi

Nếu tổng live state 640 MiB và mỗi worker chỉ có **420 MiB effective state budget**, **một worker** không thể chứa toàn bộ state theo giả định trên:

\[
640 > 420.
\]

Dù thuật toán placement tốt thế nào, đó là **ràng buộc dung lượng**. Trước khi giảm từ hai worker xuống một, phải tăng capacity, giảm state bằng một **chính sách dữ liệu hợp lệ**, hoặc chấp nhận kiến trúc storage khác đã được kiểm chứng.

Một kế hoạch scale-in không được chỉ dựa trên CPU thấp ở thời điểm quan sát; state, retention, peak memory, network và thời gian replay mới quyết định nó có an toàn không.

## 7. Mô hình chi phí di chuyển state

Gọi `owner_old(s)`, `owner_new(s)` là owner của shard s trước và sau rebalance. Lượng state cần di chuyển logic:

\[
B_{\mathrm{moved}}=
\sum_{s:\ owner_{old}(s)\ne owner_{new}(s)}
stateBytes(s).
\]

Trong thực tế, byte **truyền qua mạng** có thể khác:

- Checkpoint incremental có thể tái sử dụng file đã có hoặc tải chỉ phần delta.
- Compression có thể làm giảm transfer bytes.
- Cần gửi thêm metadata, index, WAL hoặc phần chênh lệch trong thời gian chuyển.
- Một shard có thể được copy tới nhiều replica.
- Rebalance thất bại và thử lại có thể truyền cùng state nhiều lần.

### 7.1. Ước lượng thời gian di chuyển

Một lower bound theo network/shared storage throughput:

\[
T_{\mathrm{transfer,ideal}}\gtrsim
\frac{B_{\mathrm{moved}}}
{BW_{\mathrm{effective}}}.
\]

Nếu chuyển **230 MiB** và đạt **100 MiB/s** bền vững trên ranh giới đang xét, riêng thời gian truyền lý tưởng đã khoảng **2,3 giây**. Hệ thống thật còn có phát hiện/cấp quyền, snapshot, checksum, restore index, timer, replay, GC, checkpoint và công bố.

Nếu ba worker cùng đọc checkpoint từ một kho có **băng thông tổng 100 MiB/s**, không được tính mỗi worker có 100 MiB/s độc lập. Phải đo **bottleneck chia sẻ**. Với shard nhỏ, chi phí cố định mỗi file/task có thể chiếm đáng kể hơn byte chuyển.

### 7.2. Cân bằng state với giảm lượng phải chuyển

Một thuật toán cân bằng từ đầu có thể chuyển rất nhiều shard dù tải cũ vẫn chấp nhận được. Khi rescale, có thể dùng **migration-aware placement**:

1. Bảo đảm không worker nào vượt budget.
2. Giảm skew **byte, CPU, update rate** theo mục tiêu.
3. Ưu tiên giữ owner cũ nếu vẫn đáp ứng ràng buộc.
4. Giới hạn tổng moved bytes mỗi đợt.
5. Chuyển theo waves với quota băng thông và headroom.
6. Chỉ tăng quy mô tiếp khi metric/quality gate đạt.

**Tối ưu placement là bài toán nhiều mục tiêu.** Ví dụ Java ở phần 12 dùng greedy theo byte để minh họa; nó **không** tối ưu toàn cục chi phí di chuyển, không tự cân bằng CPU và không tự quản lý transfer.

## 8. Cần đồng thời đo khả năng khôi phục và khả năng đuổi kịp backlog

Khôi phục sau worker failure không chỉ là tải state xuống máy.

Một đường phục hồi điển hình:

~~~mermaid
flowchart TD
    A["Worker mất kết nối / timeout"] --> B["Phát hiện lỗi, xác định owner mới"]
    B --> C["Đọc checkpoint có thẩm quyền"]
    C --> D["Restore keyed state, timer, window, dedup"]
    D --> E["Khôi phục source positions cùng checkpoint"]
    E --> F["Replay phần log chưa commit"]
    F --> G["Bắt kịp lag và xử lý dữ liệu mới"]
    G --> H["Sink commit/publish, tiến tới trạng thái ổn định"]
    B --> I["Fencing owner cũ, chặn commit trễ"]
    I --> H
~~~

Tổng thời gian phục hồi có thể mô tả gần đúng:

\[
T_{\mathrm{recover}}\approx
T_{\mathrm{detect}}+
T_{\mathrm{assign}}+
T_{\mathrm{download}}+
T_{\mathrm{rehydrate}}+
T_{\mathrm{replay}}+
T_{\mathrm{warmup}}+
T_{\mathrm{commit}}.
\]

Các giai đoạn có thể chồng lấp, nên không coi công thức là SLA của mọi engine. Để lập kế hoạch bảo thủ, tính đường găng và băng thông thực tế; kiểm tra lại bằng fault injection.

### 8.1. Ví dụ restore và replay

Một shard có:

- **200 MiB** bytes cần restore từ checkpoint.
- Tốc độ restore hiệu dụng **50 MiB/s** trên node đó.
- **120.000 event** cần replay sau checkpoint.
- Tốc độ replay bền vững **20.000 event/s**.
- Chi phí phát hiện/cấp quyền/khởi động giả định **2 giây**.

Ước lượng tuần tự:

\[
T_{\mathrm{download}}\approx200/50=4\,s
\]

\[
T_{\mathrm{replay}}\approx120000/20000=6\,s
\]

\[
T_{\mathrm{total,illustrative}}\approx2+4+6=12\,s
\]

**12 giây chỉ là ước lượng theo giả thiết.** Nếu phải restore timer/index, verify checksum, xử lý lỗi sink hoặc replay đi kèm external join, thời gian cao hơn. Một số engine có thể pipeline nhiều bước, nhưng vẫn cần đo recovery end-to-end.

### 8.2. Bài toán catch-up

Giả sử sau restore, nguồn tiếp tục tạo `λ=12.000 event/s` cho shard, còn worker xử lý ổn định được `μ=20.000 event/s`. Nếu tồn đọng `L=120.000 event`, tốc độ **giảm backlog** lý tưởng là:

\[
\mu-\lambda=8.000\ event/s.
\]

Thời gian bắt kịp nếu cả hai tốc độ giữ nguyên:

\[
T_{\mathrm{catchup}}\approx
\frac{L}{\mu-\lambda}
=\frac{120000}{8000}=15\ s.
\]

Nếu `μ≤λ`, backlog **không tự giảm** trong mô hình ổn định; hệ thống có thể restore thành công nhưng **không trở lại SLA**. Scale-out phải tăng năng lực xử lý thật sự của **shard/key nóng**, hoặc giảm tải nguồn theo hợp đồng, không chỉ cộng RAM cho state.

### 8.3. Đừng dùng throughput đỉnh để tính RTO

Restore 1 GiB trong 10 giây ở một lần chạy đơn lẻ **không** chứng minh khi **10 worker đồng loạt restart** vẫn đạt 10 giây. Shared checkpoint store, object request limits, network, CPU decompress, disk IOPS và authentication đều có thể là bottleneck. Cần đo recovery khi **một worker chết**, **nhiều worker chết** và **scale giữa tải đỉnh**.

## 9. Checkpoint đầy đủ và checkpoint tăng dần

### 9.1. Full checkpoint

Một full checkpoint tạo ảnh state tại một ranh giới nhất quán. Ưu điểm: cách hiểu restore có thể đơn giản hơn. Nhược điểm: nếu state rất lớn, chi phí **đọc/ghi và thời gian lưu trữ** mỗi lần checkpoint có thể cao.

### 9.2. Incremental checkpoint

Incremental checkpoint lưu **những phần thay đổi** hoặc các file mới, có thể tham chiếu dữ liệu trạng thái đã có từ checkpoint trước. Điều này thường giảm byte ghi trong từng lần, nhưng:

- Restore có thể cần **nhiều file/delta/metadata** hoặc một cấu trúc file đã compact.
- Phải quản lý **dependency/retention** của các checkpoint được tham chiếu.
- Checkpoint nhỏ mỗi lần **không** bảo đảm restore nhỏ hoặc nhanh.
- Nếu key-heavy update liên tục làm nhiều file thay đổi, lượng delta vẫn lớn.
- Compaction, upload, metadata, network và checksum ảnh hưởng chi phí.

**Không kết luận “incremental checkpoint 10 MiB ⇒ chỉ restore 10 MiB”.** Có thể phải nạp lại toàn bộ trạng thái tương đương 200 MiB cộng phần chênh.

### 9.3. Thời gian checkpoint và tần suất

Chọn chu kỳ checkpoint là một đánh đổi:

- **Quá thưa:** replay sau crash có thể dài, RTO tăng và retention log có thể không đủ.
- **Quá dày:** I/O checkpoint cạnh tranh với xử lý thường, tăng overhead/sink transactions.
- **Checkpoint bị treo:** state tiếp tục tăng, lần checkpoint sau lớn hơn hoặc backlog tăng.
- **Checkpoint không nhất quán:** dữ liệu và source offsets không cùng lát cắt, gây mất/nhân đôi sau replay.

Một kế hoạch dùng `checkpoint_interval` cần theo dõi **thời gian hoàn thành checkpoint, số lần fail, độ tuổi checkpoint gần nhất, bytes và thời gian restore**, không chỉ đặt số giây.

## 10. State, source offsets và sink commit phải đi cùng nhau

Một checkpoint logic có thể mang:

~~~yaml
checkpoint:
  checkpoint_id: cp-2026-11-29-00042
  rule_version: order-summary-v3
  state_schema_version: entity-v2
  key_serializer_version: key-v1
  shard_mapping_version: assignment-17
  source:
    orders_partition_0_next_offset: 1200
    orders_partition_1_next_offset: 900
  keyed_state:
    entity_revision: included
    regional_sum_count: included
    dedup_horizon: included
    open_windows_and_timers: included
  sink:
    committed_result_version: 42
~~~

Các tên trường chỉ là **metadata minh họa**, không phải định dạng chuẩn chung. Nếu checkpoint nói “next offset 1200” thì state phải thể hiện **tất cả dữ liệu có thẩm quyền trước vị trí 1200 đã được xử lý tương ứng**, theo mô hình nguồn và engine.

### 10.1. Mất dữ liệu vì checkpoint đi trước state

~~~text
Offset 1199 đã đọc, enqueue vào RAM
Source commit nextOffset = 1200
Worker chết trước khi áp state/sink cho 1199
Restore bắt đầu đọc ở 1200
-> 1199 không còn được xử lý: MẤT ĐÓNG GÓP
~~~

Một queue trong RAM không phải commit. Read/enqueue/process/commit cần được phân biệt.

### 10.2. Tính trùng vì state đi trước checkpoint

~~~text
Event 1199 đã cộng vào aggregate và sink
Checkpoint source vẫn ở 1199
Worker chết
Replay lại event 1199
-> Nếu không có transaction/dedup/idempotent sink: CỘNG TRÙNG
~~~

Không thể chỉ “cộng đúng” trong Java mà tránh lỗi này. Engine/store cần giao thức checkpoint và sink tương thích, hoặc **idempotent output** theo khóa và version.

### 10.3. Khi thay owner cần fencing

Worker A sở hữu shard S3, có epoch 41, bị pause dài. Scheduler cấp shard cho worker B epoch 42; B restore và commit một bản mới. A tỉnh lại và cố ghi dữ liệu từ epoch 41.

Cần **fencing token / lease epoch / conditional commit** tại chỗ phát side effect. Chỉ kiểm tra “A đang chạy?” ở scheduler không đủ; khi lease hết, A vẫn có thể tiếp tục RPC nếu không bị ngăn ở sink/state store.

Một mô hình đúng không buộc mọi hệ thống phải có một dạng token duy nhất, nhưng **phải có cách loại ghi trễ từ owner không còn thẩm quyền**.

## 11. Backpressure trong lúc rescale hoặc phục hồi

Thay đổi scale thường làm throughput suy giảm tạm thời:

- Worker đang xuất/nhập state cần CPU, đĩa và network.
- Một số shard tạm dừng nhận event hoặc giữ chúng ở broker/queue.
- Reducer hoặc sink chờ trạng thái nhất quán.
- Rebalance có thể đưa các key nóng tới worker mới chưa warm cache.

Với streaming, khi downstream chậm, **backpressure** có thể lan lên reader. Nhưng **broker retention** vẫn có giới hạn; sự kiện mới có thể tiếp tục được publisher ghi vào log.

### 11.1. Giữ backlog ở nơi an toàn

Ưu tiên buffer có độ bền/retention phù hợp hoặc pause source theo cơ chế connector hỗ trợ. Không mở rộng `ArrayDeque`/`LinkedBlockingQueue` vô hạn để vượt qua quá trình restore.

Nếu một partition bị pause 20 phút ở tốc độ đầu vào 5.000 event/s, có thể có khoảng **6 triệu event** cần xử lý bù, chưa tính burst và retry. Phải kiểm tra:

- Log retention có giữ đủ đến khi worker bắt kịp?
- Lượng backlog có vượt throughput catch-up không?
- State TTL/watermark có loại nhầm event đến muộn sau khi resume?
- Việc tạo thêm retry có làm tăng tải sink trong lúc phục hồi?

### 11.2. Watermark khác checkpoint

**Watermark** mô tả tiến độ event time theo một chính sách; **source offset** mô tả vị trí log; **checkpoint** lưu state và vị trí nguồn đã xử lý. Khi scale, không được nhảy watermark theo processing time mới nhất để “đuổi kịp”, bởi sự kiện event time cũ chưa xử lý có thể vẫn nằm trong broker.

Nếu watermark tiến quá xa, window state có thể bị dọn trước khi đọc hết backlog. Cần xác định chính sách idle partition, allowed lateness và late correction cùng engine thực tế.

## 12. Java 17: mô phỏng placement và lượng state cần chuyển khi scale

Ví dụ dưới đây là **một chương trình Java 17 độc lập**. Nó mô hình hóa 6 shard có state khác nhau, gán vào 2 worker rồi tính phương án mới trên 3 worker.

Mục tiêu học tập:

1. Xác minh **tổng state không đổi** khi đổi worker count.
2. Kiểm tra **effective state budget** theo worker.
3. Ước lượng **moved bytes** khi owner thay đổi.
4. Phát hiện scale-in bất khả thi theo tổng budget.
5. Không coi phép cân bằng dung lượng là giải pháp hot key/CPU hay migration production.

### 12.1. Bộ dữ liệu minh họa

| Shard | Live state | Key count | Update rate (event/s) |
| --- | ---: | ---: | ---: |
| S0 | 200 MiB | 50.000 | 10.000 |
| S1 | 150 MiB | 40.000 | 8.000 |
| S2 | 100 MiB | 30.000 | 5.000 |
| S3 | 80 MiB | 25.000 | 4.000 |
| S4 | 60 MiB | 18.000 | 3.000 |
| S5 | 50 MiB | 15.000 | 2.000 |
| **Tổng** | **640 MiB** | **178.000** | **32.000** |

Mọi worker có **effective budget 420 MiB**, đã giả định trừ phần overhead ổn định như phần 4. Một thuật toán **greedy lớn trước, đặt vào worker hiện đang ít byte nhất còn đủ chỗ** được dùng để minh họa placement. Đây là **heuristic**, có thể thất bại dù tồn tại lời giải khác và không tối thiểu hóa số byte cần chuyển.

### 12.2. Mã chạy độc lập

~~~java
import java.util.*;

public final class StateRescalingPlanner {
    private StateRescalingPlanner() {}

    private static final long MiB = 1024L * 1024L;

    public record Shard(
            String id,
            long stateBytes,
            long keyCount,
            long eventsPerSecond) {
        public Shard {
            if (id == null || id.isBlank()
                    || stateBytes < 0 || keyCount < 0
                    || eventsPerSecond < 0) {
                throw new IllegalArgumentException("Invalid shard");
            }
        }
    }

    public record Worker(
            String id,
            long effectiveStateBudgetBytes) {
        public Worker {
            if (id == null || id.isBlank()
                    || effectiveStateBudgetBytes <= 0) {
                throw new IllegalArgumentException("Invalid worker");
            }
        }
    }

    public record Placement(
            Map<String, String> ownerByShard,
            Map<String, Long> bytesByWorker) {
        public Placement {
            ownerByShard = Map.copyOf(ownerByShard);
            bytesByWorker = Map.copyOf(bytesByWorker);
        }
    }

    public record Migration(
            String shardId,
            String oldOwner,
            String newOwner,
            long bytesToMove) {}

    public static Placement planGreedy(
            List<Shard> shards,
            List<Worker> workers) {

        Objects.requireNonNull(shards, "shards");
        Objects.requireNonNull(workers, "workers");
        if (workers.isEmpty()) {
            throw new IllegalArgumentException("No worker");
        }

        List<Shard> orderedShards = new ArrayList<>(shards);
        orderedShards.sort(
                Comparator.comparingLong(Shard::stateBytes)
                          .reversed()
                          .thenComparing(Shard::id));

        List<Worker> orderedWorkers = new ArrayList<>(workers);
        orderedWorkers.sort(Comparator.comparing(Worker::id));

        Map<String, Long> usage = new TreeMap<>();
        Map<String, Long> budget = new HashMap<>();
        Set<String> workerIds = new HashSet<>();
        for (Worker worker : orderedWorkers) {
            if (!workerIds.add(worker.id())) {
                throw new IllegalArgumentException(
                        "Duplicate worker ID");
            }
            usage.put(worker.id(), 0L);
            budget.put(
                    worker.id(),
                    worker.effectiveStateBudgetBytes());
        }

        Map<String, String> owners = new HashMap<>();
        Set<String> shardIds = new HashSet<>();

        for (Shard shard : orderedShards) {
            if (!shardIds.add(shard.id())) {
                throw new IllegalArgumentException(
                        "Duplicate shard ID");
            }

            // Chọn worker nhẹ nhất còn đủ chỗ.
            // Tie-breaker là worker ID: kết quả deterministic.
            Worker choice = null;
            for (Worker worker : orderedWorkers) {
                long used = usage.get(worker.id());
                long capacity = budget.get(worker.id());
                if (shard.stateBytes() > capacity - used) {
                    continue;
                }
                if (choice == null
                        || used < usage.get(choice.id())
                        || (used == usage.get(choice.id())
                                && worker.id().compareTo(
                                        choice.id()) < 0)) {
                    choice = worker;
                }
            }

            if (choice == null) {
                throw new IllegalStateException(
                        "Greedy cannot place shard " + shard.id()
                        + " within budgets; inspect feasibility");
            }

            long newUsage = Math.addExact(
                    usage.get(choice.id()), shard.stateBytes());
            usage.put(choice.id(), newUsage);
            owners.put(shard.id(), choice.id());
        }

        return new Placement(owners, usage);
    }

    public static List<Migration> migrations(
            List<Shard> shards,
            Placement before,
            Placement after) {

        Objects.requireNonNull(shards, "shards");
        Objects.requireNonNull(before, "before");
        Objects.requireNonNull(after, "after");

        List<Migration> changes = new ArrayList<>();
        for (Shard shard : shards) {
            String oldOwner =
                    before.ownerByShard().get(shard.id());
            String newOwner =
                    after.ownerByShard().get(shard.id());

            if (oldOwner == null || newOwner == null) {
                throw new IllegalArgumentException(
                        "Missing owner for " + shard.id());
            }
            if (!oldOwner.equals(newOwner)) {
                changes.add(new Migration(
                        shard.id(), oldOwner, newOwner,
                        shard.stateBytes()));
            }
        }

        changes.sort(Comparator.comparing(Migration::shardId));
        return List.copyOf(changes);
    }

    private static long totalState(List<Shard> shards) {
        long sum = 0L;
        for (Shard shard : shards) {
            sum = Math.addExact(sum, shard.stateBytes());
        }
        return sum;
    }

    private static long totalPlaced(Placement plan) {
        long sum = 0L;
        for (long used : plan.bytesByWorker().values()) {
            sum = Math.addExact(sum, used);
        }
        return sum;
    }

    private static void printPlacement(
            String name, Placement plan) {
        System.out.println(name);
        new TreeMap<>(plan.bytesByWorker())
                .forEach((worker, bytes) ->
                        System.out.println(
                                "  " + worker + " = "
                                        + bytes / MiB + " MiB"));
    }

    public static void main(String[] args) {
        List<Shard> shards = List.of(
                new Shard("S0", 200 * MiB, 50000, 10000),
                new Shard("S1", 150 * MiB, 40000, 8000),
                new Shard("S2", 100 * MiB, 30000, 5000),
                new Shard("S3", 80 * MiB, 25000, 4000),
                new Shard("S4", 60 * MiB, 18000, 3000),
                new Shard("S5", 50 * MiB, 15000, 2000));

        long stateBudget = 420 * MiB;

        List<Worker> beforeWorkers = List.of(
                new Worker("W0", stateBudget),
                new Worker("W1", stateBudget));
        List<Worker> afterWorkers = List.of(
                new Worker("W0", stateBudget),
                new Worker("W1", stateBudget),
                new Worker("W2", stateBudget));

        Placement before =
                planGreedy(shards, beforeWorkers);
        Placement after =
                planGreedy(shards, afterWorkers);

        printPlacement("BEFORE", before);
        printPlacement("AFTER", after);

        List<Migration> changes =
                migrations(shards, before, after);
        long moved = 0L;
        for (Migration migration : changes) {
            moved = Math.addExact(
                    moved, migration.bytesToMove());
            System.out.printf(
                    "%s: %s -> %s, %d MiB%n",
                    migration.shardId(),
                    migration.oldOwner(),
                    migration.newOwner(),
                    migration.bytesToMove() / MiB);
        }

        long originalTotal = totalState(shards);
        if (originalTotal != 640 * MiB
                || totalPlaced(before) != originalTotal
                || totalPlaced(after) != originalTotal
                || moved != 230 * MiB) {
            throw new AssertionError(
                    "State coverage or migration mismatch");
        }

        for (long used : after.bytesByWorker().values()) {
            if (used > stateBudget) {
                throw new AssertionError("Worker over budget");
            }
        }

        double idealTransferSeconds =
                moved / (100.0 * MiB);

        System.out.println("TOTAL = "
                + originalTotal / MiB + " MiB");
        System.out.println("MOVED = "
                + moved / MiB + " MiB");
        System.out.printf(
                java.util.Locale.ROOT,
                "IDEAL_TRANSFER = %.2f s%n",
                idealTransferSeconds);

        // Scale-in xuống 1 worker không thể chứa 640 MiB
        // trong state budget 420 MiB, bất kể placement.
        if (originalTotal <= stateBudget) {
            throw new AssertionError(
                    "Expected capacity infeasibility");
        }
    }
}
~~~

### 12.3. Kết quả kỳ vọng

~~~text
BEFORE
  W0 = 330 MiB
  W1 = 310 MiB
AFTER
  W0 = 200 MiB
  W1 = 210 MiB
  W2 = 230 MiB
S2: W1 -> W2, 100 MiB
S3: W0 -> W2, 80 MiB
S5: W0 -> W2, 50 MiB
TOTAL = 640 MiB
MOVED = 230 MiB
IDEAL_TRANSFER = 2.30 s
~~~

Sau scale-out, tổng state vẫn **640 MiB**. Tải byte cân hơn nhưng **230 MiB** trạng thái đã đổi owner.

### 12.4. Vì sao không gọi đây là giải pháp placement production?

**Greedy chỉ dựa vào byte:** mã không dùng `keyCount` hay `eventsPerSecond` trong quyết định, dù chúng được lưu để nhấn mạnh **CPU/throughput skew**. Nó cũng không tối thiểu hóa moved bytes so với placement cũ.

**Không giải bài toán bin packing tối ưu:** nếu greedy không tìm được chỗ cho một shard, **không chứng minh mọi phương án đều bất khả thi**. Chỉ có ràng buộc tổng 640 MiB > một budget 420 MiB là bằng chứng chắc chắn scale-in xuống một worker không thể đáp ứng theo mô hình này.

**Không phản ánh peak memory:** ví dụ chỉ kiểm tra placement **trước** và **sau**. Trong khi copy, source và destination có thể giữ cùng shard một thời gian; phải đo bộ nhớ tạm, mốc cutover và thứ tự waves.

**Không thực hiện migration:** việc tính `oldOwner != newOwner` không chuyển bytes, không xử lý checksum, checkpoint, source offset, timer, state store hay sink commit. Một deployment phải sử dụng cơ chế state restore/rescale được engine hỗ trợ.

**Không coi 2,3 giây là RTO:** đó chỉ là **lower bound truyền state** với 100 MiB/s giả định, không bao gồm detection, scheduling, restore CPU, replay, warmup và backpressure.

**Không bảo đảm every key unique:** một shard chứa nhiều key và chương trình sizing không kiểm tra state schema/partitioner; trong hệ thực, phải bảo đảm key-groups không giao nhau, source partitions đầy đủ và không xử lý cùng event hai lần.

## 13. Tại sao scale-out có thể không cải thiện throughput?

Một ví dụ:

~~~text
Shard S0: 200 MiB, 10.000 events/s
Shard S1: 150 MiB,  8.000 events/s
Shard S2: 100 MiB,  5.000 events/s
...
~~~

Giả sử worker W0 sau scale chỉ giữ S0; nếu riêng S0 đã cần 95% CPU của worker, W0 **vẫn nóng**. Thêm W3 mà không có cách chia S0 sẽ không giảm tải trên owner S0.

Cần phân biệt:

- **Memory skew:** một worker giữ quá nhiều byte state.
- **Compute skew:** một worker xử lý quá nhiều event/giây hoặc event quá đắt.
- **Hot key:** một key đơn lẻ tạo nhiều update, không thể chia độc lập nếu cần thứ tự.
- **Source partition skew:** một partition log có phần lớn lưu lượng.
- **Sink skew:** một nhóm output cùng khóa ghi vào một hàng/partition đích.

Tối ưu có thể gồm **local pre-aggregation**, chia shard theo một partitioner mới **có migration an toàn**, tách state thực thể và state aggregate thành hai stage, hoặc thay đổi grain/chiến lược join được nghiệp vụ cho phép.

### 13.1. Không tự salt khóa state của thực thể

Nếu pipeline theo dõi latest revision của `(tenantId,orderId)`, hai revision phải được đối chiếu tại cùng owner hoặc một cơ chế thứ tự có thẩm quyền. Chia ngẫu nhiên cùng OrderKey sang hai shard để cân CPU có thể làm mỗi nơi giữ một bản hiện hành, rồi **cộng hai lần**.

Nếu aggregate `sum/count` có thể merge, có thể dùng **partial pre-aggregation** ở nhiều worker, rồi merge theo `GroupKey`, nhưng phải giải quyết **dedup/revision/retraction** ở tầng thực thể trước khi phát delta.

## 14. Khi nào cần lưu nhiều dữ liệu hơn để giảm thời gian khôi phục?

Tối ưu restore không đồng nghĩa **giảm mọi bản sao**. Một số kiến trúc chủ động giữ:

- Checkpoint bền vững ở storage từ xa.
- Local cache/state replica để tăng tốc failover.
- WAL/change log cho phép replay state gần nhất.
- Snapshot base + delta logs.
- Metadata/lineage để tái tạo từ nguồn.

**Đổi lại:** tiêu thụ thêm storage, network, chi phí sao chép và phải quản lý consistency. Một hot standby có thể rút ngắn RTO nhưng vẫn cần fencing nếu active worker sống lại sau timeout.

### 14.1. Local recovery hay remote restore?

| Trường hợp | Lợi ích có thể có | Ràng buộc |
| --- | --- | --- |
| Local files còn sau process restart trên cùng node | Tránh tải lại toàn bộ | Node/disk vẫn tồn tại, files nhất quán |
| Checkpoint remote | Phục hồi dù node mất | Network/storage bandwidth, restore time |
| Replica/warm standby | Failover nhanh hơn | Chi phí lưu, tiến độ replicate, fencing |
| Replay từ event log | Có thể tái dựng state từ đầu hoặc snapshot cũ | Nguồn giữ đủ lịch sử, CPU và thời gian replay |
| Incremental restore | Tái sử dụng các file không đổi | Phụ thuộc backend, checksum, reference chain |

Không thể “replay toàn bộ log từ đầu” nếu retention nguồn đã xóa một phần hoặc event chứa giá trị không đủ tái dựng state. Nếu chọn phương án replay-only, phải tính **thời gian dựng lại toàn bộ state**, không chỉ độ trễ đọc 1 event.

## 15. TTL và compaction ảnh hưởng sizing lẫn correctness

### 15.1. TTL không phải thao tác miễn phí

Giảm thời hạn giữ dedup IDs, window state hoặc tombstones có thể giảm `stateBytes`, nhưng đổi ngữ nghĩa:

- Dedup ID hết hạn trước khi nguồn retry cũ → bản sao có thể được tính như mới.
- Tombstone bị xóa trước khi revision cũ đến → thực thể đã xóa có thể bị phục sinh.
- Window state bị dọn trước khi late event được chấp nhận → thiếu cập nhật hoặc phải chạy correction.
- Join state bị loại quá sớm → sự kiện ghép muộn trở thành unmatched.

**Sửa retention để giảm memory là sửa hợp đồng xử lý dữ liệu**, không chỉ là cấu hình hệ thống. Cần đánh giá replay horizon, late-data SLA, nguồn và chính sách đính chính.

### 15.2. Storage compaction và checkpoint

Với embedded state store, xóa logic không chắc lập tức giảm dung lượng file: compaction/garbage collection có thể diễn ra sau. Có thể thấy:

~~~text
Logical live entries giảm
Storage bytes không giảm ngay
Compaction CPU/disk tăng tạm
Checkpoint delta hoặc restore bytes thay đổi theo file layout
~~~

Đo cả **live-key count, local storage, compaction backlog, checkpoint bytes và restore latency**. Đừng chọn scale-in chỉ vì dashboard logical state size vừa giảm mà chưa xét footprint thật.

## 16. Chi phí khi thay đổi mã, schema và cấu hình parallelism

Thay đổi quy mô có thể diễn ra đồng thời với deploy. Một số engine yêu cầu snapshot/savepoint tương thích để khôi phục state cũ với code mới.

### 16.1. Serializer và state schema

Thay `OrderKey(String tenantId,String orderId)` thành một khóa chỉ có `orderId` sẽ gộp các tenant; **đây là thay đổi ngữ nghĩa**, không phải một tối ưu serializer. Thay cách encode key có thể thay hash/partitioner, khiến state cũ không được tìm thấy ở key mới.

Cần:

1. Định nghĩa version của state schema và serializer.
2. Kiểm tra engine hỗ trợ upgrade/migration theo phiên bản nào.
3. Nếu cần, viết **state migration** có đối soát.
4. Thực hiện checkpoint/savepoint có thẩm quyền.
5. Kiểm thử restore từ snapshot cũ với code mới trên dữ liệu đại diện.
6. Có kế hoạch rollback không làm lệch sink/result version.

### 16.2. Cấu hình số key-groups

Một engine có thể dùng số key-groups tối đa cố định khi tạo job; tăng parallelism **vượt số đơn vị chia khả dụng** có thể không mang lại lợi ích và đôi khi không được hỗ trợ nếu không thay cấu hình hoặc migrate state.

Do đó **số worker mới** không đủ để suy ra **số shard có thể phân bổ**. Trước rescale, cần xác nhận cách engine ánh xạ key → key-group, tính ổn định của mapping và ràng buộc max parallelism cụ thể.

## 17. Quy trình scale có thể kiểm toán

Một kế hoạch thực tế nên có **cửa vào, điểm cắt, kiểm chứng và khả năng rollback**.

### 17.1. Trước khi scale

1. Ghi nhận `jobId/ruleVersion/stateSchema`, input source generations, key partitioner.
2. Chụp số liệu `stateBytes` theo shard/worker, update rate, CPU/heap/GC/SSD.
3. Đo checkpoint size/duration, restore throughput và source lag.
4. Chốt ràng buộc RAM/disk/CPU/network/tenant và headroom migration.
5. Tính placement mục tiêu, moved bytes, shard skew và expected catch-up.
6. Xác minh **snapshot/offset/watermark/sink commit** có thể khôi phục.
7. Kiểm tra source log retention và snapshot/reference data còn sẵn.
8. Đặt chất lượng đầu ra và ngưỡng rollback có thể quan sát.

### 17.2. Trong lúc scale

~~~mermaid
flowchart TD
    A["Chốt checkpoint/savepoint hợp lệ"] --> B["Lập kế hoạch owner mới"]
    B --> C["Giới hạn migration waves / network"]
    C --> D["Copy / restore state + timer + offsets"]
    D --> E["Fencing owner cũ, activate owner mới"]
    E --> F["Replay từ vị trí chốt"]
    F --> G["Xác minh sum/count/lag/checkpoint"]
    G --> H{"PASS?"}
    H -- "Có" --> I["Mở lưu lượng và ghi nhận topology mới"]
    H -- "Không" --> J["Dừng publish, điều tra hoặc rollback có kiểm soát"]
~~~

Sơ đồ là trình tự **logic**, không phải yêu cầu mọi engine có đúng các lệnh đó. Một số nền tảng thực hiện rescale bằng restart từ savepoint; một số cho handover online; một số cần checkpoint barrier. Chọn giao thức **có thật của hệ thống đang chạy**.

### 17.3. Sau khi scale

- Đối soát tổng active entities và group sum/count theo một snapshot tham chiếu.
- Theo dõi `source_lag` có giảm hay tiếp tục tăng.
- Kiểm tra checkpoint mới hoàn thành và restore từ topology mới có hoạt động.
- Kiểm tra không có duplicated partial/result version hoặc worker cũ ghi đè.
- So sánh p95/p99 processing latency, CPU, memory, disk I/O, GC, network.
- Theo dõi hot shard/partition, retry storm, backlog và sink commit latency.
- Ghi nhận số moved bytes thực tế so với ước lượng và lý do lệch.

**Không kết luận scale thành công** chỉ vì UI hiển thị số replica mới. Cần chứng minh hệ thống **trở về trạng thái ổn định và dữ liệu vẫn đúng**.

## 18. Metric tối thiểu cho sizing và recovery

| Metric | Câu hỏi vận hành |
| --- | --- |
| `state_bytes_live_by_shard` | Shard nào nặng nhất? |
| `state_bytes_physical_by_worker` | RAM/disk thật của backend ra sao? |
| `state_keys_by_type` | Entity, dedup, aggregate, join, timer bao nhiêu? |
| `state_growth_bytes_per_hour` | Khi nào chạm giới hạn theo xu thế? |
| `update_events_per_shard` | Shard nóng có nghẽn CPU? |
| `cpu_utilization`, `gc_pause` | Worker có đủ headroom? |
| `heap_used` / `native_used` / `disk_free` | Có đủ chỗ cho peak migration? |
| `checkpoint_size_full/delta` | Bản chốt lớn bao nhiêu? |
| `checkpoint_duration` / `checkpoint_failures` | Có chốt kịp khi tải cao không? |
| `last_successful_checkpoint_age` | Nếu crash bây giờ, replay bao xa? |
| `restore_bytes` / `restore_throughput` | Tải state bền vững mất bao lâu? |
| `replay_events` / `replay_rate` | Backlog sau checkpoint có bắt kịp? |
| `source_lag_by_partition` | Có partition nào không theo kịp? |
| `rebalance_moved_bytes` / `migration_duration` | Scale tốn bao nhiêu? |
| `shard_ownership_epoch` / `fencing_rejects` | Owner cũ có bị chặn commit? |
| `backpressure_time` / `queue_age` | Lag có chuyển sang buffer/broker? |
| `watermark_lag` / `late_event_count` | Rescale làm late data tăng không? |
| `sink_commit_latency` / `duplicate_rejects` | Output có bị ghi lại hay chậm? |
| `result_reconciliation_error` | Sum/count có khớp snapshot tham chiếu? |
| `recovery_RTO_p95` | Thời gian phục hồi thực tế ở mức xấu ra sao? |

Theo dõi **đỉnh và phân bố per-shard**, không chỉ trung bình toàn cụm. Một worker có 200 MiB state và 99% CPU có thể chậm hơn worker 400 MiB và 20% CPU; mục tiêu scale phụ thuộc workload.

## 19. Ma trận kiểm thử trước khi tin vào kế hoạch rescale

| Tình huống | Tiêu chí PASS |
| --- | --- |
| Cùng tập shard, đổi 2→3 worker | Tổng byte và tập shard không đổi |
| Mọi worker trong steady state | Không vượt effective state budget |
| Dữ liệu shard rỗng | Không tạo lỗi chia 0/hạch toán sai |
| Shard lớn hơn budget bất kỳ worker | Không cố gán; báo blocker |
| Tổng bytes vượt tổng budget | Không báo placement hợp lệ |
| Greedy thất bại nhưng có thể có lời giải khác | Không kết luận bất khả thi tuyệt đối |
| Scale-in 2→1 với 640 MiB >420 MiB | Từ chối theo ràng buộc tổng |
| Worker memory gần ngưỡng | Kiểm tra peak migration/headroom, không chỉ final placement |
| Nhiều key nhóm nhưng ít event | Đo state bytes, tránh tối ưu nhầm CPU |
| Một hot key có phần lớn event | Thêm worker không tự giải quyết hot key |
| Checkpoint full lớn | Đo restore/replay thật, không chỉ snapshot bytes |
| Incremental checkpoint nhỏ | Không giả định restore nhỏ bằng delta gần nhất |
| Source log retention ngắn hơn downtime | Chặn restore/replay không đủ dữ liệu |
| Crash trước source offset commit | Replay không bỏ sót event |
| Crash sau sink write trước checkpoint | Không nhân đôi output |
| Owner cũ tỉnh lại sau lease expiry | Fencing chặn commit cũ |
| Rebalance cùng OrderKey qua worker khác | Revision/tombstone/dedup giữ nguyên tính đúng |
| Timer/open-window state di chuyển | Không phát trùng/mất cửa sổ |
| Watermark khi pause/replay | Không bỏ late event sai chính sách |
| Partition nguồn thay đổi | State/cursor mapping tương thích và đủ coverage |
| Rule/schema serializer đổi | State restore/migration đúng phiên bản |
| Tăng/giảm workers nhiều lần | Không leak state hoặc nhân output |
| Checkpoint store bị giới hạn throughput | RTO đo khi nhiều worker phục hồi |
| Mất node chứa state local | Restore từ remote/bản dự phòng đúng |
| Rescale khi source đang burst | Backpressure và catch-up không mất dữ liệu |
| Sink chậm hoặc quota cứng | Scale compute không làm vượt quota hoặc sai checkpoint |
| Reconciliation với baseline | Sum/count và khóa nghiệp vụ tương đương |

### 19.1. Kiểm thử tính chất

Với những shard không giao nhau và một checkpoint nhất quán:

1. **State conservation:** tổng live state logic theo shard không thay đổi chỉ do đổi owner; các byte vật lý/overhead có thể đổi.
2. **Ownership uniqueness:** tại ranh giới commit, mỗi shard/key-group có đúng **một owner có thẩm quyền**; owner cũ bị fencing nếu còn chạy.
3. **Coverage:** tập shard sau rescale bao phủ đúng các key trước rescale, không thiếu và không nhân bản.
4. **Partition invariance:** trên cùng input/rule, output theo `GroupKey` không đổi khi phân vùng/worker count đổi, với phép toán phù hợp.
5. **Replay equivalence:** khôi phục checkpoint rồi replay phần log hợp lệ cho cùng state nghiệp vụ như xử lý liên tục một lần.
6. **Output idempotency:** cùng partition hoặc event được xử lý lại không tạo đóng góp phụ ở sink.
7. **Window/timer integrity:** không bỏ hoặc phát trùng window do state/timer bị migrate sai.
8. **Capacity constraint:** cả steady state và peak migration đều nằm trong budget thực tế đã xác nhận.

Độ bằng nhau cần được hiểu theo kiểu số: `long` có `Math.addExact` giúp phát hiện tràn; `BigDecimal` có scale cần được chuẩn hóa nếu kiểm tra biểu diễn; `double` có sai số phụ thuộc thứ tự merge, nên cần tolerance hoặc thuật toán số/tái lập được định nghĩa.

### 19.2. Ví dụ assertion độc lập cho planner Java

~~~java
// Đặt trong phương thức test với shards như ví dụ phần 12.
var two = StateRescalingPlanner.planGreedy(
        shards, java.util.List.of(
                new StateRescalingPlanner.Worker(
                        "W0", 420L * 1024 * 1024),
                new StateRescalingPlanner.Worker(
                        "W1", 420L * 1024 * 1024)));

var three = StateRescalingPlanner.planGreedy(
        shards, java.util.List.of(
                new StateRescalingPlanner.Worker(
                        "W0", 420L * 1024 * 1024),
                new StateRescalingPlanner.Worker(
                        "W1", 420L * 1024 * 1024),
                new StateRescalingPlanner.Worker(
                        "W2", 420L * 1024 * 1024)));

var migration =
        StateRescalingPlanner.migrations(shards, two, three);

long movedBytes = migration.stream()
        .mapToLong(StateRescalingPlanner.Migration::bytesToMove)
        .sum();

if (movedBytes != 230L * 1024 * 1024
        || three.ownerByShard().size() != shards.size()) {
    throw new AssertionError("Unexpected rescale plan");
}
~~~

Đoạn này chỉ kiểm tra **heuristic placement trong RAM**, không phải test restore, checkpoint hay tính đúng nghiệp vụ. Muốn kiểm chứng end-to-end, cần giả lập mất worker, thay owner, replay, sink timeout, rollback và so kết quả với bản tính tham chiếu từ input snapshot có thể tái lập.

## 20. Bài tập thực hành có đáp án

Một pipeline có **640 MiB state logic** trên **6 shard** như phần 12. Hai worker ban đầu có effective budget **420 MiB/worker**. Hệ thống muốn thêm worker, rồi có ý định scale-in khi giảm tải.

**Câu hỏi 1.** Thêm worker từ 2 lên 3 có làm tổng live state giảm từ 640 MiB xuống 320 MiB không?

**Đáp án:** **Không.** Tổng state nghiệp vụ vẫn 640 MiB nếu không đổi đầu vào/TTL/rule. Ta chỉ thay đổi cách sở hữu và lượng state phải di chuyển.

**Câu hỏi 2.** Placement minh họa sau scale là gì?

**Đáp án:** `W0=200 MiB`, `W1=210 MiB`, `W2=230 MiB`. Tổng bằng 640 MiB, mỗi worker nằm trong budget 420 MiB **ở steady state**.

**Câu hỏi 3.** Bao nhiêu state cần đổi owner theo phương án đó?

**Đáp án:** `S2=100 MiB`, `S3=80 MiB`, `S5=50 MiB`, tổng **230 MiB**. Byte truyền thật có thể khác do compression, checkpoint layout và retry.

**Câu hỏi 4.** 100 MiB/s có nghĩa migration chắc chắn xong trong 2,3 giây?

**Đáp án:** **Không.** 2,3 giây là ước lượng lý tưởng cho phần truyền 230 MiB nếu đạt throughput đó. Nó chưa gồm snapshot, restore, replay, owner fencing, warmup và checkpoint.

**Câu hỏi 5.** Có thể scale-in xuống một worker budget 420 MiB không?

**Đáp án:** Không theo mô hình state này: **640 MiB > 420 MiB**. Phải thay budget/kiến trúc hoặc giảm state theo **chính sách dữ liệu hợp lệ** trước.

**Câu hỏi 6.** Checkpoint gần nhất ghi 200 MiB, restore bền vững 50 MiB/s và còn 120.000 event replay ở 20.000 event/s. Ước lượng tuần tự cơ bản?

**Đáp án:** Khoảng **4 giây restore + 6 giây replay = 10 giây**, chưa tính phát hiện, khởi động, warmup và sink. Nếu cộng thêm 2 giây overhead minh họa thì khoảng **12 giây**. Cần đo thực nghiệm.

**Câu hỏi 7.** Trong lúc catch-up, worker xử lý 20.000 event/s, nguồn tiếp tục 12.000 event/s và còn 120.000 backlog. Mất bao lâu để bắt kịp ở tốc độ ổn định?

**Đáp án:** Tốc độ giảm backlog là **8.000 event/s**; khoảng **15 giây**. Nếu worker chỉ đạt 10.000 event/s, backlog không tự giảm dưới nguồn 12.000 event/s.

**Câu hỏi 8.** Một incremental checkpoint có delta cuối là 8 MiB; có thể kết luận restore chỉ tải 8 MiB không?

**Đáp án:** **Không.** Restore có thể cần baseline, nhiều delta, file SST và metadata; phải đo byte và thời gian khôi phục thật.

**Câu hỏi 9.** S0 là shard có ít byte hơn nhiều shard khác nhưng chiếm 80% CPU. Thêm RAM và chia các shard còn lại có chắc sửa được lag của S0 không?

**Đáp án:** **Không.** Đây là **compute/hot-key skew**. Cần xử lý placement theo update rate, chia toán tử theo cách bảo toàn thứ tự state, pre-aggregate an toàn hoặc thay kiến trúc.

**Câu hỏi 10.** Vì sao cần fencing khi worker A mất lease và worker B restore cùng shard?

**Đáp án:** A có thể tỉnh lại sau GC pause/network partition và phát side effect cũ. Fencing ở commit/sink ngăn A ghi đè trạng thái do B đã công bố.

**Câu hỏi 11.** Có nên giảm TTL dedup từ bảy ngày còn một giờ chỉ để giảm state?

**Đáp án:** Chỉ khi **replay/late-data horizon và hợp đồng nghiệp vụ** cho phép, hoặc có cơ chế chống trùng khác. Nếu nguồn có thể replay event sau hai ngày, giảm TTL có thể làm tính trùng.

**Câu hỏi 12.** Nếu dashboard báo “3 workers RUNNING”, làm sao kết luận scale thành công?

**Đáp án:** Cần kiểm tra đủ **shard ownership, checkpoint mới, source lag và catch-up, restore khả thi, peak memory, sink commit, sum/count đối soát và p95/p99 latency**. Số worker chỉ là một tín hiệu về topology.

## 21. Checklist triển khai và vận hành

Trước khi quyết định tăng/giảm quy mô, hãy xác nhận:

- **State inventory:** Có định nghĩa entity/window/dedup/join/timer/source/sink state và retention cho từng loại?
- **Sizes:** Có số đo live/physical/checkpoint bytes theo **shard và worker**, không chỉ tổng cụm?
- **Budget:** Có headroom heap/native/disk/network/GC và **peak migration**, không chỉ steady state?
- **Placement:** Shard đủ nhỏ để cân tải? Partitioner/key serializer/max parallelism có tương thích?
- **Skew:** Có dữ liệu events/s, CPU/key và hot partition? Có shard nào không thể chia?
- **Restore:** Có số đo checkpoint load, state rehydrate, WAL/delta dependencies và replay throughput?
- **RTO:** Có tính cả detect/assign/restore/replay/catch-up/sink; test multi-worker failure?
- **Retention:** Source log có đủ dài để replay sau checkpoint cũ hoặc downtime?
- **Consistency:** Source positions, keyed state, timers/watermark và sink commit có cùng ranh giới?
- **Ownership:** Có lease/epoch/fencing để ngăn worker cũ ghi sau handover?
- **Retry:** Partial/event gửi lại có bị cộng trùng không; idempotent sink đã được kiểm chứng?
- **Scale-in:** Tổng state và peak usage có nằm trong ngân sách worker còn lại?
- **Versioning:** Rule, state schema, key serializer, dimension versions có hợp đồng migration?
- **Backpressure:** Khi restore, backlog ở broker/queue có bền vững và trong retention không?
- **Monitoring:** Có moved bytes, checkpoint age, source lag, restore RTO, state growth và reconciliation?
- **Rollback:** Có snapshot/savepoint hợp lệ và đường về topology cũ không làm lùi kết quả?
- **Verification:** Đã thử scale 2→3→2, crash sau commit, mất owner, update/tombstone, hot key và late event?

**Kết luận:** **Định cỡ trạng thái** là bài toán đồng thời về **số khóa, loại state, footprint của backend, memory/disk headroom và tốc độ tăng**, còn **chi phí khôi phục khi thay đổi quy mô** là bài toán **placement, lượng state phải chuyển, checkpoint, source replay, owner handover và khả năng bắt kịp backlog**. Trong DATA_PROCESSING, số worker chỉ là một tham số: muốn mở rộng pipeline Java Collections/Stream API sang streaming/phân tán an toàn, phải bảo vệ **tính nhất quán state–source–sink, phiên bản dữ liệu và quyền sở hữu**, đồng thời đo RTO, skew và kết quả nghiệp vụ trước khi kết luận một lần scale là thành công.
