# Nhân bản Redis và độ trễ khi đọc từ bản sao

> **Chương:** Redis phân tán  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Thiết kế cache có Redis primary và replica để tăng khả năng chịu lỗi hoặc mở rộng lưu lượng đọc, nhưng vẫn kiểm soát độ trễ nhân bản, lựa chọn nơi đọc, nhất quán theo phiên bản, tải nguồn và hành vi khi failover.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích **Redis replication** vận hành như thế nào, phân biệt primary, replica, failover và sharding.
2. Phân biệt **thời gian truyền bản cập nhật từ Redis primary sang replica** với **thời gian từ DB commit đến khi giá trị mới xuất hiện trong Redis**.
3. Nhận diện các tình huống replica trả dữ liệu cũ, trả miss/negative cache sai thời điểm hoặc quan sát dữ liệu quay lùi sau failover.
4. Chọn routing đọc từ primary, replica hoặc nguồn có thẩm quyền theo hợp đồng eventual consistency, read-your-writes và yêu cầu độ mới.
5. Hiểu giới hạn của `WAIT`, replication offset, TTL và các thông số điều kiện ghi với replica; không coi chúng là giao thức nhất quán mạnh.
6. Áp dụng nguyên tắc này trong Redis Cluster, Sentinel, Lettuce, Spring Data Redis và Caffeine L1.
7. Dự toán băng thông/CPU/RAM, phát hiện full resync, replication backlog thiếu và bottleneck trên replica.
8. Thiết kế metric, cảnh báo, benchmark, fault injection và runbook để đo độ trễ bản sao **trên đường đọc thật**.

## 1. Vì sao Redis cần replica?

Một instance Redis có thể phục vụ lượng đọc lớn, nhưng vẫn là một điểm rủi ro nếu phần cứng, process, network hoặc vùng triển khai xảy ra sự cố. Redis replication cho phép giữ những bản sao dữ liệu của primary ở các Redis instance khác.

Hai mục tiêu thường gặp:

- **High availability:** một replica có thể được promote thành primary qua Sentinel/Redis Cluster hoặc quy trình vận hành, giúp phục hồi sau sự cố.
- **Read scaling:** một số request có thể đọc từ replica để giảm tải read trên primary, khi ứng dụng chấp nhận khả năng replica đang trễ.

Các mục tiêu khác bao gồm tách một số workload đọc hoặc tạo nền tảng phục hồi dữ liệu cache. Tuy nhiên, replication có chi phí network, memory và CPU; replica không phải là nguồn dữ liệu nghiệp vụ có thẩm quyền chỉ vì nó chứa bản sao.

### Kiến trúc minh họa

```mermaid
flowchart LR
    API["API / Spring Boot"] --> L1["Caffeine L1"]
    L1 -->|Miss| Router["Redis-aware client"]
    Router -->|Read primary| P["Redis primary"]
    Router -->|Read replica khi được phép| R1["Redis replica A"]
    Router -->|Read replica khi được phép| R2["Redis replica B"]
    P -->|Async replication| R1
    P -->|Async replication| R2
    P -.-> DB["DB nguồn khi cache miss / refresh"]
```

Mũi tên từ Redis đến DB ở sơ đồ biểu thị hành vi **ứng dụng** quyết định đi nguồn khi miss; Redis không tự gọi DB để nạp dữ liệu.

**Nguyên tắc:** replica là bản sao **của Redis primary**, không tự là bản sao trực tiếp của PostgreSQL hay một upstream API.

## 2. Ba khái niệm không được đánh đồng

| Khái niệm | Vai trò | Điều không tự đảm bảo |
| --- | --- | --- |
| **Replication** | Chuyển trạng thái/bản cập nhật từ primary tới replica | Replica luôn bắt kịp tại thời điểm đọc |
| **Sharding / Redis Cluster slots** | Chia các key vào nhiều primary để phân bố dung lượng/tải | Một key được chia đều giữa nhiều primary |
| **Failover** | Đổi vai trò cho replica thay primary không còn khả dụng | Không mất bất kỳ cache write nào đã ACK trước lỗi |

Một primary với hai replica vẫn có **một dataset logic** cho shard đó, được giữ dưới nhiều bản sao; không phải dung lượng logical dataset tăng ba lần. Muốn tăng dung lượng dữ liệu logic, thường phải bổ sung **primary/shard** và phân bố key phù hợp.

Một replica bổ sung có thể nhận read traffic và cải thiện dự phòng, nhưng đồng thời tạo thêm traffic replication và tăng số bản dữ liệu phải giữ trong RAM.

## 3. Redis replication thông thường là bất đồng bộ

Ở chế độ replication thông dụng, khi nhận một lệnh ghi hợp lệ, primary thực thi và phản hồi theo semantics của lệnh. Dữ liệu được truyền tới replica **bất đồng bộ**, nên lúc caller nhận ACK, replica có thể vẫn chưa xử lý bản cập nhật đó.

```mermaid
sequenceDiagram
    participant Writer as API writer
    participant P as Redis primary
    participant R as Redis replica
    participant Reader as API reader
    Writer->>P: SET K = revision 12
    P-->>Writer: OK
    Reader->>R: GET K
    R-->>Reader: revision 11 (chưa bắt kịp)
    P-->>R: Replication stream chứa SET revision 12
    Reader->>R: GET K ở request sau
    R-->>Reader: revision 12
```

Đây là hành vi khả dĩ ngay cả khi tất cả node khỏe. **Replication lag** là độ trễ trước khi replica áp dụng trạng thái mà primary đã có.

Lưu ý quan trọng: một lệnh `SET` lên Redis primary cũng có thể đang ghi lại dữ liệu **đã được load từ DB trước đó**. Vì vậy, replica theo kịp primary không đồng nghĩa Redis đã theo kịp database.

## 4. Một cập nhật nguồn phải đi qua những chặng nào?

Giả sử PostgreSQL là nguồn sản phẩm, Redis là cache L2, Caffeine là L1 tại mỗi JVM.

```text
t0: DB COMMIT revision 42
       |
       |  A. Event/outbox/consumer + cache publication
       v
t1: Redis primary lưu revision 42
       |
       |  B. Redis async replication
       v
t2: Redis replica đã áp dụng revision 42
       |
       |  C. Caffeine L1 invalidate / refresh / version check
       v
t3: Reader ở JVM khác ngừng nhận revision 41
```

Có ít nhất ba nguồn trễ khác nhau:

- **Publication lag:** `t1 - t0`, từ DB commit tới cache primary.
- **Replication lag:** `t2 - t1`, từ primary tới replica.
- **L1 propagation/stale lag:** `t3 - t2` trong một đường phụ thuộc L1 như minh họa.

Những chặng có thể trùng lấp hoặc có nhiều nhánh; không phải lúc nào timeline cũng là một chuỗi đơn giản. Một upper bound kiểu cộng chỉ hợp lý **nếu từng chặng thật sự có upper bound** và thứ tự/điều kiện rõ ràng:

\[
S_{\text{end-to-end}}\lesssim
S_{\text{publish}}+
S_{\text{replicate}}+
S_{\text{L1}}
\]

**Không tự nhận có chặn trên hữu hạn:** nếu event mất, Redis update thất bại, replica bị ngắt kết nối hoặc một L1 không nhận invalidation, thời gian stale có thể vượt mọi chu kỳ mong đợi.

## 5. Replica đọc chậm là một thuộc tính nhất quán, không chỉ latency

Cụm từ “replica đọc chậm” có hai ý khác nhau:

1. **Response latency cao:** `GET` tại replica mất nhiều mili giây vì CPU/network/queue.
2. **Replica lag:** replica trả nhanh nhưng giá trị vẫn là một revision cũ.

Hai chỉ số này **độc lập**. Một Redis GET mất 0,5 ms vẫn có thể trả revision 19 khi primary đã có revision 20. Ngược lại replica đã đủ revision 20 nhưng response mất 70 ms vì network hoặc big key.

| Tình huống | Latency GET | Độ mới | Kết luận |
| --- | --- | --- | --- |
| Replica khỏe, bắt kịp | Thấp | Đủ | Có thể dùng theo read policy |
| Replica lag 5 giây | Thấp | Cũ | Không dùng cho request cần latest/min revision |
| Replica mới, network xa | Cao | Đủ | Đúng dữ liệu nhưng không đạt latency SLO |
| Replica lỗi kết nối | Timeout | Không biết | Không được suy ra key MISS |
| Caffeine L1 stale | Rất thấp | Cũ | Redis replication đã bắt kịp vẫn chưa đủ |

Khi điều tra người dùng “vẫn nhìn thấy dữ liệu cũ”, **đừng chỉ đo Redis command p99**. Cần nhìn source revision, cache revision và nơi request thực sự dừng.

## 6. Các trạng thái đọc phải phân biệt

Một read coordinator không nên chỉ dùng `value != null` để quyết định trả dữ liệu.

| Kết quả | Nghĩa | Phản ứng thường phù hợp |
| --- | --- | --- |
| `VALID_HIT` | Value đáp ứng key/schema/revision/freshness | Trả từ tầng đang đọc |
| `HIT_BUT_STALE` | Có value nhưng revision thấp hơn yêu cầu | Bỏ qua replica/L1; thử primary hoặc source |
| `MISS` | Key không tồn tại/hết hạn/đã bị evict | Thử tầng khác hoặc load nguồn có giới hạn |
| `NEGATIVE_HIT` | Nguồn đã xác nhận NOT_FOUND theo cache policy | Chỉ trả 404 nếu negative entry còn hợp lệ |
| `REPLICA_UNAVAILABLE` | Không kết nối được hoặc timeout | Routing/fallback theo chính sách lỗi |
| `UNKNOWN_AFTER_TIMEOUT` | Không biết command ghi đã được thực thi chưa | Không retry mù hoặc kết luận state chưa đổi |
| `SCHEMA_MISMATCH` | Value không tương thích code hiện tại | Bypass/invalidate có kiểm soát |

**Đặc biệt:** một replica vừa bị lag có thể trả **MISS** cho key mới được tạo trên primary; nếu ứng dụng coi đó là bằng chứng DB không có entity, nó có thể trả 404 sai. Tương tự replica có thể còn negative cache `NOT_FOUND` sau khi entity vừa được CREATE và primary đã cập nhật.

## 7. Đường đọc primary và replica khác nhau thế nào?

### 7.1. Chỉ đọc Redis primary

```text
API -> GET Redis primary -> HIT / MISS / ERROR
```

Ưu điểm:

- Không có phần lag **giữa Redis primary và replica** trong kết quả được đọc.
- Một read ngay sau một `SET` thành công trên **cùng primary chưa failover**, với đúng routing và không có write cạnh tranh, có thể thấy write đó.
- Dễ vận hành min revision hơn trong nhiều cache use cases.

Giới hạn:

- Primary có thể đang stale **so với DB** do publication lag.
- Primary vẫn có thể bị ghi đè bởi loader cũ nếu ứng dụng dùng unconditional `SET`.
- Failover/partition có thể đổi primary và làm mất một số cache writes chưa nhân bản.
- Hot key và read traffic lớn cùng chia sẻ CPU/network với write/replication workload.

**Không mô tả “đọc primary Redis” như một phép đọc tuyến tính hóa với DB transaction**.

### 7.2. Đọc từ replica

```text
API -> read routing -> Redis replica -> HIT / STALE / MISS / ERROR
```

Ưu điểm:

- Có thể giảm read QPS trên primary.
- Tận dụng bản sao ở vị trí mạng thuận lợi trong một số topology.
- Một số workload hiển thị cho phép eventual consistency.

Giới hạn:

- Có thể trả giá trị cũ hoặc miss đối với write mới.
- Nhiều replica có lag khác nhau; hai request liên tiếp có thể thấy revision **giảm**.
- Failover và resync có thể gây timeout hoặc topology churn.
- Đọc từ replica không miễn phí: CPU, RAM, băng thông và client connections tăng.

**Khuyến nghị:** chỉ đưa nhóm đọc được phép stale tới replica; giữ một đường primary/authoritative fallback khi request yêu cầu phiên bản tối thiểu.

## 8. Eventual consistency có nghĩa gì ở cache?

Trong ngữ cảnh Redis replication, **eventual consistency** có thể diễn giải: nếu primary dừng thay đổi và kết nối/replication tiếp tục hoạt động bình thường, replica có thể dần hội tụ về trạng thái của primary.

Nó **không** cam kết:

- Mọi read sau một write ACK đều thấy bản mới.
- Mọi replica hội tụ trong đúng 50 ms hay 5 giây.
- Reader không bao giờ thấy revision quay lùi khi chuyển replica.
- Mọi write ACK trước failover đều được giữ.
- Cache luôn bằng PostgreSQL khi DB có update ngoài cache.

Một hệ thống hiển thị nội dung gợi ý có thể chấp nhận stale vài giây. Nhưng các luồng phân quyền, hạn mức, đặt hàng hoặc xác nhận giao dịch thường không được dùng một replica cache cũ làm bằng chứng cuối cùng.

Hợp đồng đọc phải do nghiệp vụ xác định; bản thân Redis replication không quyết định nó.

## 9. Read-your-writes: đọc lại sau khi chính mình vừa ghi

Giả sử user cập nhật tên sản phẩm:

```text
PUT /products/p17
  -> DB commit revision 51
  -> publish Redis primary revision 51
  -> HTTP 200 trả revision 51

GET /products/p17 ngay sau đó
  -> API instance khác
  -> Redis replica revision 50
  -> trả tên cũ nếu không có read guard
```

Đây là lỗi với yêu cầu **read-your-writes**.

Một mẫu giải quyết:

1. Source DB cấp một **revision tăng đơn điệu** theo resource/aggregate.
2. PUT trả revision đã commit (ví dụ 51).
3. Client/HTTP session mang `minimumRevision=51` ở lượt GET kế tiếp.
4. L1/Caffeine hoặc Redis replica chỉ là hit hợp lệ nếu entry revision ≥ 51.
5. Nếu replica quá cũ, thử Redis primary.
6. Nếu primary cũng chưa phản ánh DB commit, đọc nguồn có thẩm quyền hoặc chờ có deadline.
7. Không âm thầm hạ minimum revision khi timeout.

```mermaid
flowchart TD
    A["GET key với minRevision=51"] --> B["Caffeine L1"]
    B --> C{"revision >= 51?"}
    C -- "Có và hợp lệ" --> Z["Trả kết quả"]
    C -- "Không" --> D["Redis replica / Redis L2"]
    D --> E{"revision >= 51?"}
    E -- "Có và hợp lệ" --> Z
    E -- "Không" --> F["Redis primary"]
    F --> G{"revision >= 51?"}
    G -- "Có và hợp lệ" --> Z
    G -- "Không / lỗi" --> H["Đọc DB đủ thẩm quyền hoặc lỗi theo deadline"]
```

**Giới hạn:** min revision bảo vệ ít nhất phiên bản client đã ghi; nó không chứng minh không có revision 52 của người dùng khác. Với yêu cầu latest/linearizable phải dùng read contract mạnh hơn ở nguồn phù hợp.

## 10. Monotonic reads: tránh nhìn thấy revision đi lùi

Ngay cả khi user không ghi, hai lần đọc liên tiếp có thể bị router chuyển qua hai replica khác nhau:

```text
Request A -> Replica R1 -> revision 80
Request B -> Replica R2 -> revision 78
Request C -> Replica R1 -> revision 80
```

User nhìn thấy trạng thái quay về quá khứ. Điều này có thể xảy ra khi R1 và R2 có tốc độ replication khác nhau.

Để giữ **monotonic reads** cho một session:

- Theo dõi high-watermark revision cao nhất session từng nhận.
- Mọi lượt đọc kế tiếp mang `minimumRevision` đó.
- Skip value cũ ở replica/L1; thử primary/source hoặc đợi có deadline.
- Nếu nguồn/resource được delete/recreate, dùng version/incarnation ID đủ rõ để không so revision thuộc đời khác.
- Không dùng timestamp từ clock của API làm một revision thay cho thứ tự do nguồn xác nhận.

Cơ chế này có chi phí metadata và có thể giảm tỷ lệ replica hit, nhưng mang lại hợp đồng quan sát nhất quán hơn cho user.

## 11. Redis replication vận hành bằng luồng thay đổi

Một replica kết nối tới primary, đồng bộ dữ liệu và tiếp tục nhận những thay đổi mới.

Ở mức khái niệm:

1. Replica kết nối và thương lượng trạng thái replication.
2. Nếu có đủ lịch sử replication phù hợp, quá trình có thể **partial resynchronization**.
3. Nếu không thể nối tiếp, cần **full synchronization** của dataset.
4. Replica liên tục áp dụng stream thay đổi khi kết nối ổn định.
5. Có thể có độ trễ do network, CPU, buffer, backpressure hoặc sự cố kết nối.

```mermaid
flowchart TD
    A["Replica reconnect"] --> B{"Có thể partial resync?"}
    B -- "Có: offset/backlog phù hợp" --> C["Nhận phần stream còn thiếu"]
    B -- "Không" --> D["Full resync: truyền snapshot và thay đổi liên quan"]
    C --> E["Áp dụng replication stream"]
    D --> E
    E --> F["Replica bắt kịp primary khi đủ năng lực"]
```

Cơ chế thực tế phụ thuộc phiên bản Redis, cấu hình và thời điểm thay đổi; đây là sơ đồ khái niệm, không phải protocol trace chi tiết.

## 12. PSYNC, replication ID, offset và backlog

Redis sử dụng thông tin về **replication ID** và **offset** để xác định lịch sử luồng nhân bản. Một primary giữ replication backlog (một vùng lịch sử replication) để replica bị ngắt ngắn hạn có cơ hội tiếp tục từ vị trí trước đó.

Các ý chính:

- **Offset** biểu diễn vị trí trong replication stream, không trực tiếp là Unix timestamp.
- **Replication ID** giúp xác định stream history mà offset thuộc về; chỉ so số offset giữa các lịch sử không liên quan có thể gây hiểu nhầm.
- **Backlog** phải đủ giữ đoạn stream bị bỏ lỡ để có thể partial resync.
- Nếu replica offline lâu hoặc backlog không còn đoạn cần thiết, replica có thể phải full resync.
- Một failover có thể thay đổi replication history và đòi hỏi logic theo replication ID.

### Offset gap không phải độ trễ giây

Giả sử:

```text
Primary offset: 100.000.000
Replica offset:  88.000.000

Gap = 12.000.000 bytes trong stream (đơn giản hóa)
```

Chênh lệch có ý nghĩa về **byte chưa bắt kịp** trong cùng history, nhưng không thể tự quy đổi thành “replica lag 12 giây”.

Với lưu lượng ghi 6 MiB/s **ổn định**, một gap 12 MiB tương ứng gần 2 giây dữ liệu theo mô hình lý tưởng; nhưng khi write burst, compression/protocol overhead, stalled replica hoặc failover, phép quy đổi có thể sai rất xa.

**Phải đo đồng thời:** offset gap, throughput stream, last I/O, reconnect/full sync, và tốt nhất là độ trễ revision từ write tới thời điểm replica đọc được.

## 13. Full resync tốn những gì?

Khi partial resynchronization không đủ, primary và replica có thể cần chuyển một bản snapshot ban đầu, rồi áp các thay đổi đến trong thời gian sync.

Những chi phí cần dự trù:

- CPU để tạo/chuyển snapshot theo cơ chế Redis và cấu hình persistence/diskless sync.
- RAM, copy-on-write pressure hoặc temporary buffers khi có fork/snapshot.
- Network bandwidth để chuyển dataset.
- CPU và RAM trên replica để nhận/khôi phục dữ liệu.
- Replication backlog và buffered writes trong khi snapshot chuyển.
- Thời gian replica chưa sẵn sàng đáp ứng read contract.
- Ảnh hưởng p95/p99 Redis primary, app và DB khi fallback.

**Không coi full resync như một operation miễn phí hoặc chỉ “copy file”.** Khi dataset lớn và write rate cao, quá trình sync có thể tạo hiệu ứng dây chuyền.

### Bài toán headroom

Một primary có 20 GiB dataset trong RAM và một replica mới tham gia có thể khiến network và memory temporary tăng đáng kể. Trước khi thêm replica, cần kiểm tra:

1. Nút primary còn memory/CPU headroom.
2. Băng thông tới replica phù hợp traffic hiện có.
3. Replica có RAM đủ cho dataset và overhead.
4. Các policy persistence/replication buffer không đẩy node vào OOM.
5. Có khả năng throttle/warm-up hoặc chọn thời điểm ít tải.
6. Có alarm về sync progress, replication lag và client errors.

## 14. Tính backlog cho khoảng mất kết nối

Một cách ước lượng sơ bộ:

\[
B_{\text{needed}} \gtrsim
W_{\text{replication bytes/sec}}\times
T_{\text{disconnection}}
+\text{headroom}
\]

Giả sử replication stream ghi trung bình **4 MiB/s**, muốn chịu một lần replica disconnect **120 giây** bằng partial resync trong trường hợp tốc độ ổn định:

\[
B_{\text{base}}=4\times120=480\text{ MiB}
\]

Đây chỉ là **lượng stream ước lượng**. Backlog thực cần dựa trên peak write bursts, nhiều lần reconnect, safety margin và các giới hạn tài nguyên. Dữ liệu replication byte không nhất thiết bằng kích thước value logic trong Redis.

### Nếu backlog quá nhỏ?

1. Replica ngắt kết nối.
2. Primary tiếp tục nhận ghi và stream history tiến lên.
3. Đến khi replica quay lại, phần stream còn thiếu không còn trong backlog.
4. Replica phải full sync thay vì partial.
5. Snapshot transfer có thể làm primary/replica tăng CPU, RAM, network.
6. Trong khi sync, read routing phải tránh replica chưa đáp ứng hợp đồng độ mới.

**Không chỉnh backlog dựa vào một phép tính trung bình duy nhất** mà bỏ qua headroom và peak burst thực tế.

## 15. Redis Cluster: replica gắn với shard, không thay shard

Trong Redis Cluster, các primary sở hữu các hash slot; replica theo primary tương ứng. Ví dụ:

```text
Shard A: primary A -> replica A1, A2
Shard B: primary B -> replica B1, B2
Shard C: primary C -> replica C1, C2

16.384 slots được chia cho các primary.
Replica giữ bản sao dataset của primary mà nó theo.
```

Khi thêm replica A3, hệ thống có thêm bản sao của **shard A**, không tự mở rộng logical keyspace sang một shard mới. Khi thêm primary D và reshard slot từ A/B/C, dữ liệu của các slot chuyển sang D phải được di chuyển qua quy trình cluster; đây là **resharding**, không chỉ replication.

### Read routing trong Redis Cluster

Mặc định, nhiều cluster clients gửi read tới primary. Muốn dùng replica cho read, cần cấu hình **read preference/routing** và driver hỗ trợ; với giao thức Redis Cluster, một kết nối tới replica dùng để đọc có thể cần lệnh `READONLY` theo semantics cluster.

```redis
CLUSTER SHARDS
CLUSTER SLOTS
CLUSTER NODES
INFO replication
```

Những lệnh trên giúp quan sát topology/role theo phiên bản Redis; không nên tự parse một kết quả rồi hardcode slot ownership trong business code.

**Cảnh báo:** một command nhiều key phải tuân thủ quy tắc slot; đọc từ replica không làm `MGET` cross-slot tự trở thành một transaction hợp lệ trên Redis Cluster.

## 16. Redis Sentinel: discovery và failover khác Cluster sharding

Redis Sentinel giúp giám sát primary/replica và hỗ trợ tự động phát hiện/failover trong mô hình phù hợp. Redis Cluster còn cung cấp hash-slot sharding và cơ chế quản lý topology riêng.

| Nội dung | Sentinel + primary/replica | Redis Cluster |
| --- | --- | --- |
| Phân chia keyspace thành 16.384 slot | Không phải chức năng của Sentinel | Có |
| Giám sát và failover primary | Sentinel điều phối theo mô hình đó | Cluster quản lý failover theo topology của nó |
| Replica lag | Có thể xảy ra | Có thể xảy ra |
| Read routing tới replica | Cần client/app cấu hình | Cần client/app cấu hình |
| Bảo đảm synchronous replication mặc định | Không | Không |
| Đọc từ Redis bảo đảm đúng DB commit | Không | Không |

**Không đặt cả Sentinel và Cluster vào cùng một mô hình như thể hai hệ thống hoàn toàn tương đương về discovery, slot routing hoặc failover.** Chọn theo topology và driver thực tế.

## 17. READONLY và read preference: dùng có chủ đích

Trong Redis Cluster, các replica có thể được dùng cho các lệnh đọc theo giao thức hỗ trợ read-only. Lệnh `READONLY` báo cho node rằng client chấp nhận đọc từ replica; nó **không** tạo một ràng buộc “replica luôn fresh”.

```redis
READONLY
GET product:t42:p17
READWRITE
```

Đây là mô tả protocol trên một connection cluster phù hợp, **không phải** hướng dẫn gửi trực tiếp tới mọi Redis node trong production. Driver cluster-aware thường xử lý các thao tác cần thiết.

### Cần phân biệt hai chế độ

- **Replica-preferred:** ưu tiên replica, có thể fallback primary theo driver khi không có replica phù hợp.
- **Replica-only:** cố đọc replica và có thể báo lỗi khi replica unavailable.

Semantics cụ thể phụ thuộc thư viện và cấu hình read preference. Chọn chế độ dựa trên freshness/availability SLO, không mặc định ưu tiên replica cho mọi key.

### Không có một read preference phù hợp tất cả endpoint

Một API có thể có:

- GET danh mục: replica-preferred khi cho phép eventual consistency.
- GET sau PUT: primary/source path với minimum revision.
- POST confirm order: nguồn có thẩm quyền, không dùng replica cache cũ để ra quyết định.
- GET recommendation: replica hoặc snapshot đã duyệt, có fallback ít rủi ro.
- GET quyền truy cập: fail-closed hoặc kiểm tra nguồn đáng tin.

## 18. Lettuce: minh họa cấu hình đọc từ replica

Một ví dụ Java API theo mô hình Lettuce Redis Cluster:

```java
import io.lettuce.core.ReadFrom;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;
import java.util.List;

// Seed nodes và URI cụ thể cần cấu hình TLS/ACL theo môi trường.
RedisClusterClient client =
    RedisClusterClient.create("redis://redis-seed.internal:6379");

StatefulRedisClusterConnection<String, String> connection =
    client.connect();

// Chỉ áp cho workload chấp nhận replica lag.
connection.setReadFrom(ReadFrom.REPLICA_PREFERRED);

String value =
    connection.sync().get("product:t42:p17");

// Đóng ở shutdown của bean, không phải cuối mỗi request.
connection.close();
client.shutdown();
```

Đây là ví dụ **định hướng API**, không phải cấu hình production hoàn chỉnh. Cần xác minh kiểu read preference, topology refresh, TLS, authentication, timeout và availability theo **phiên bản Lettuce đang dùng**.

**Lưu ý:** `ReadFrom.REPLICA_PREFERRED` có thể làm một lệnh GET tới replica và nhận revision cũ dù primary đã được cập nhật. Không sử dụng cùng policy cho những read yêu cầu version tối thiểu mà không có bước validation/bypass.

### Một đường đọc có minimum revision

```java
public ProductSnapshot readWithFloor(ProductKey key, long minRevision) {
    ProductSnapshot local = l1.getIfPresent(key);
    if (acceptable(local, key, minRevision)) {
        return local;
    }

    ProductSnapshot replicaValue = readRedisReplica(key);
    if (acceptable(replicaValue, key, minRevision)) {
        return replicaValue;
    }

    ProductSnapshot primaryValue = readRedisPrimary(key);
    if (acceptable(primaryValue, key, minRevision)) {
        return primaryValue;
    }

    // Redis primary có thể chưa được publish từ DB.
    return readAuthoritativeSourceAtLeast(key, minRevision);
}
```

Các phương thức ở đây là **pseudocode của ứng dụng**; cần có timeout, Redis error classification, authorization, negative cache và source budget. Nó không tự thực thi một consistency guarantee nếu `readAuthoritativeSourceAtLeast` chỉ truy cập read replica PostgreSQL vẫn đang lag.

## 19. Spring Data Redis: chỉ cấu hình CacheManager chưa đủ

Spring Cache có thể trừu tượng hóa GET/PUT/EVICT, nhưng không quyết định hộ ứng dụng giá trị stale có chấp nhận được hay không.

Một cấu hình sử dụng Redis thường phải trả lời:

1. `RedisConnectionFactory` đang dùng Lettuce hay Jedis?
2. Deployment là standalone, Sentinel hay Cluster?
3. Client có bật read-from-replica không và bật ở scope nào?
4. RedisCacheManager/RedisTemplate dùng serializer và key prefix nào?
5. TTL, cache key, projection version và invalidation được đặt ở đâu?
6. Một method `@Cacheable` có cần read-your-writes hoặc current revision không?
7. Khi replica lag, read path có fallback tới primary/source không?
8. Có Caffeine L1 không, và liệu nó còn stale khi Redis đã bắt kịp?

Ví dụ annotation:

```java
@Cacheable(
    cacheNames = "product-display",
    key = "#tenantId + ':' + #productId + ':' + #locale"
)
public ProductView readForDisplay(
        String tenantId,
        String productId,
        String locale) {
    return repository.loadDisplay(tenantId, productId, locale);
}
```

**Chỉ annotation này không tự chứng minh** việc GET sẽ tới primary hay replica, có so source revision, có chia hai tầng hay không. Những việc đó phụ thuộc CacheManager/provider và service design.

Nếu nhóm request cần các consistency contract khác nhau, nên dùng **read coordinator/facade riêng** thay vì áp một global replica preference cho mọi cache name rồi hy vọng đủ an toàn.

## 20. Caffeine L1 cộng với Redis replica: stale có thể tích lũy

Giả sử Redis primary và replica cuối cùng đã bắt kịp nhưng một JVM vẫn có entry Caffeine cũ.

```text
t=00s DB commit rev22
t=01s Redis primary publish rev22
t=03s Redis replica apply rev22
t=04s JVM A L1 vẫn giữ rev21, TTL còn 40s
t=05s API đọc tại JVM A -> L1 HIT rev21
```

Đây là lỗi **ngoài replication lag**: ứng dụng dừng tại L1, không hề liên hệ Redis. Thêm một replica hoặc làm replication nhanh hơn không sửa được sự kiện L1 bỏ lỡ invalidation.

### Rủi ro cấp lại thời hạn

```text
t=00 Redis replica có rev21, TTL còn 2s
t=01 Caffeine L1 miss -> load rev21 từ replica
      ứng dụng vô tình cấp L1 full TTL 60s
t=02 Redis key rev21 hết hạn
t=40 L1 vẫn trả rev21 nếu không có guard khác
```

**Remaining TTL của Redis không chứng minh độ mới so với DB**, nhưng truyền deadline/remaining TTL hợp lệ khi populate lên L1 giúp tránh kéo dài một vòng đời đã sắp hết.

Cơ chế cần kết hợp:

- Source revision/generation trong value.
- Event/outbox invalidation hoặc resync giữa các L1.
- TTL/expiry ở từng tầng, có điều kiện không gia hạn stale.
- Minimum revision ở đường đọc khi nghiệp vụ cần.
- Metrics stale-served ở API, không chỉ `INFO replication`.

## 21. TTL và replication: hiểu đúng miền trách nhiệm

Redis quản lý expiry của key theo TTL/deadline. Trong topology primary/replica, expiry và lệnh xóa cần được phối hợp qua replication để không để các bản sao phân kỳ quá mức; không nên tự giả định mọi replica chạy một bộ đếm “TTL riêng hoàn toàn độc lập” như hai Redis độc lập.

Với cache application, cần phân biệt:

- **Expiry:** key không còn được phục vụ như hit hợp lệ theo Redis policy.
- **Replication delay:** replica chưa áp dụng bản cập nhật/DELETE từ primary.
- **Source update:** database đã thay đổi nhưng có thể chưa có Redis invalidation.
- **L1 expiry:** Caffeine có deadline riêng và chỉ phản ánh những gì nó đã nạp.
- **Eviction:** key bị loại do memory policy, có thể trước TTL.

```redis
SET product:t42:p17 "serialized-revision-22" PX 60000
PTTL product:t42:p17
```

`PTTL` cho thời gian còn lại của **key Redis tại node đã thực hiện lệnh**, không chứng minh source đã không đổi. Trong Redis Cluster và read-from-replica, cần lưu ý node nhận lệnh, read routing, replication lag và metadata của value.

### Negative cache và DELETE

Một replica có thể còn entry `NOT_FOUND` trong lúc primary đã nhận kết quả CREATE, hoặc còn value trước DELETE. Nếu trả negative hit từ replica ngay sau source CREATE/DELETE mà không có revision/generation guard, user có thể thấy 404 hoặc value không còn hợp lệ.

**Không cache timeout thành NOT_FOUND**; phân biệt lỗi transport với một xác nhận entity thực sự không tồn tại từ nguồn.

## 22. WAIT là gì và không phải là gì?

Redis có lệnh `WAIT` dùng để chờ một số replica báo đã nhận/xử lý replication tới offset cần thiết cho những write của client theo semantics của lệnh.

Ví dụ:

```redis
SET product:t42:p17 "revision-22" PX 60000
WAIT 1 200
```

Diễn giải mức khái niệm:

- Lệnh `SET` đã được gửi tới primary.
- `WAIT 1 200` yêu cầu đợi **ít nhất một replica** xác nhận mức replication cần thiết hoặc timeout 200 ms.
- Kết quả của `WAIT` là **số replica đã xác nhận** theo điều kiện; caller phải kiểm tra xem có đạt ngưỡng mong muốn không.
- `WAIT` cần được đặt trong đúng **ngữ cảnh client/connection** gắn với những write cần chờ; không được tùy ý gửi qua một connection khác rồi nghĩ rằng nó chờ write trước đó.
- Trong Redis Cluster, phạm vi là theo node/stream liên quan, không tạo barrier toàn bộ cluster hay toàn DB.

### Điều WAIT **không** bảo đảm

1. Không biến Redis thành một kho **strongly consistent** theo nghĩa tổng quát.
2. Không làm DB transaction và Redis cache publication trở thành atomic.
3. Không đảm bảo **mọi** replica đã bắt kịp khi chỉ chờ một replica.
4. Không đảm bảo client kế tiếp được route tới **chính replica** đã ACK.
5. Không đảm bảo write đã được fsync bền vững trên đĩa của mọi node.
6. Không loại bỏ khả năng mất dữ liệu trong các kịch bản failover/partition.
7. Không khiến một Caffeine L1 khác tự invalidate.
8. Không tạo read-your-writes cho user nếu read path vẫn không kiểm revision.

**Vì vậy:** `WAIT` có thể tăng khả năng replica đã nhận một số update và giúp một số yêu cầu durability/visibility mềm, nhưng **không phải** thay thế cho version-aware reads hoặc nguồn có thẩm quyền.

## 23. Điều kiện min-replicas-to-write không phải per-write quorum commit

Redis có những tùy chọn nhằm hạn chế primary chấp nhận write khi không có đủ replica có trạng thái kết nối/lag đáp ứng ngưỡng được cấu hình, chẳng hạn:

```text
min-replicas-to-write
min-replicas-max-lag
```

Các lựa chọn này có thể giúp **từ chối write khi replication health xấu rõ ràng**, nhưng không đồng nghĩa mỗi write đã được nhiều replica ACK trước khi primary trả thành công.

Phân biệt:

- **Health-based admission:** có đủ replica được xem là đang kết nối/bắt kịp theo cửa sổ health.
- **Per-write acknowledgment:** caller chủ động đợi một lượng replica xác nhận offset của write, ví dụ qua `WAIT`.
- **Durability:** dữ liệu được giữ qua restart/crash và cơ chế persistence tương ứng.
- **Business correctness:** value Redis không được ghi lùi so với DB source revision.

Không gộp bốn khái niệm này thành chữ “quorum” rồi khẳng định consistency mạnh.

## 24. Tại sao replica có thể mất bản cập nhật khi failover?

Một chuỗi sự kiện:

```text
t0 Primary P có revision 30; replica R có revision 30
t1 Client SET revision 31 tới P
t2 P ACK cho client, R chưa kịp nhận revision 31
t3 P gặp sự cố không thể phục hồi tức thời
t4 Hệ thống promote R thành primary
t5 Reader tới primary mới R thấy revision 30
```

**Kết quả:** Redis có thể mất bản cập nhật cache mới được ACK trên primary cũ. Điều đó không nhất thiết mất dữ liệu nghiệp vụ nếu DB là nguồn có thẩm quyền; nhưng read-your-writes dựa vào Redis đơn thuần có thể bị vi phạm cho đến khi cache được repair.

Một hệ thống cache đúng cần:

- Không dùng Redis cache làm commit log duy nhất cho nghiệp vụ quan trọng.
- Có khả năng rebuild từ database hoặc nguồn có thẩm quyền.
- Mang source revision/generation trong payload.
- Khi source revision tối thiểu cao hơn cache, bypass/refresh từ nguồn.
- Tách lỗi failover, replication lag và publication lag trong metric.

**Đừng suy rằng WAIT trả đủ replica ở một thời điểm sẽ loại bỏ mọi tổn thất có thể xảy ra trong mọi failure topology.** Sự an toàn phụ thuộc đường failover, persistence, ACKs và node được promote.

## 25. Đọc replica giúp scale read, nhưng tốn tài nguyên

Giả sử một primary nhận 30.000 GET/s và nhiều SET/s. Chuyển 15.000 GET/s tới hai replica có thể giảm read CPU/network trên primary. Tuy nhiên:

- Primary vẫn cần gửi replication stream cho cả hai replica.
- Replica chịu read QPS mới và chi phí apply replication.
- Connection/network đi tới replica có thể qua zone khác.
- Replica có thể lag nếu CPU/network bị read traffic chiếm quá nhiều.
- Client serialization/deserialization và memory/GC vẫn tồn tại ở ứng dụng.
- Thêm replica làm tăng số bản dataset và tổng RAM của fleet.

### Ước lượng network replication

Giả sử primary tạo replication traffic khoảng **20 MiB/s** cho mỗi replica trong một cửa sổ ổn định. Với hai replica:

\[
B_{\text{primary outgoing,replication}}\approx
2\times20 =40\ \text{MiB/s}
\]

Đây là **replication egress logic** đơn giản, chưa gồm protocol, resync, TLS, networking overhead hoặc kết nối khác. Nếu primary/network đã gần saturation, thêm replica có thể khiến chính lag tăng.

**Không dùng “nhiều replica hơn” làm cách xử lý duy nhất khi một hot key gây quá tải.** Caffeine L1, HTTP caching hoặc thiết kế traffic khác có thể giảm QPS tới Redis hiệu quả hơn nếu dữ liệu cho phép.

## 26. Replica địa lý xa: trade-off network và độ mới

Một replica ở vùng mạng xa có thể giúp dịch vụ địa phương giảm latency so với gọi Redis primary ở vùng khác, nhưng:

- Replication stream qua WAN có RTT và variability cao.
- Network partition có thể làm replica tạm ngừng bắt kịp.
- Nếu replica phục vụ read trong partition, nó có thể rất cũ.
- Sau reconnect có thể phải partial hoặc full resync.
- Response latency từ API tới replica gần thấp **không nói gì** về lag từ primary xa.
- Chính sách residency/security của dữ liệu có thể cấm nhân bản qua một số vùng.

### Hai SLO độc lập

Ví dụ:

- **GET latency SLO:** p99 đọc Redis replica dưới 10 ms.
- **Freshness SLO:** không trả revision cũ hơn 5 giây sau DB commit trên nhóm API được yêu cầu.

Một replica ở gần API có thể đạt SLO thứ nhất mà không đạt thứ hai. Nếu cần bound độ mới nghiêm ngặt, sử dụng version validation, event và nguồn có thẩm quyền thay vì chỉ dựa vào vị trí mạng.

## 27. Ước lượng cửa sổ stale theo tần suất cập nhật

Một mô hình rất đơn giản:

- Một key được source cập nhật đều khoảng **30 giây/lần**.
- Redis primary đã được cập nhật ngay theo giả định.
- Replica luôn trễ đúng **2 giây** cho mỗi update.
- Request phân bố đều theo thời gian và không có L1.

Trong mỗi chu kỳ 30 giây, gần 2 giây request có thể thấy revision cũ trên replica:

\[
P_{\text{stale,idealized}} \approx
\frac{2}{30}=6{,}67\%
\]

**Đây không phải xác suất stale đo được ở production.** Thực tế lag không hằng, update/read không đều, nhiều key có hotness khác, write bursts và cache L1 thêm stale. Tỷ lệ stale phải đo trên traffic/revision thực thay vì áp công thức lý tưởng này vào SLO.

**Điểm học thuật:** replication lag trung bình 2 giây có thể gây tỷ lệ stale đáng kể nếu key được cập nhật thường xuyên; không nên đánh giá chỉ bằng một con số p50 lag.

## 28. Quan sát replication bằng lệnh Redis

Các lệnh có ích cho điều tra:

```redis
INFO replication
ROLE
INFO stats
INFO memory
INFO clients
CLUSTER SHARDS
```

`CLUSTER SHARDS` dùng khi topology là Redis Cluster và phiên bản hỗ trợ; `INFO replication` và `ROLE` giúp xem role/replication state trên node phù hợp.

### Một số trường phổ biến

| Trường / chỉ số | Giúp trả lời điều gì? | Giới hạn |
| --- | --- | --- |
| `role` | Node là master/primary hay slave/replica theo output | Không nói dữ liệu mới nhất tới đâu |
| `connected_slaves` trên primary | Có bao nhiêu replica kết nối | Connected không đồng nghĩa đã bắt kịp |
| `master_repl_offset` | Offset luồng replication ở primary | Không phải timestamp DB commit |
| `slave_repl_offset`/offset replica | Vị trí replica đã xử lý/ghi nhận theo phiên bản | Cần so cùng replication history |
| `master_link_status` trên replica | Link tới primary có đang up/down? | Up không chứng minh replication lag = 0 |
| `master_last_io_seconds_ago` | Lần I/O gần nhất trên link cách bao lâu | Không trực tiếp là stale age của key |
| `master_sync_in_progress` | Replica có đang full sync hay không | Không thay metrics về completion/availability |
| Replication backlog size/active | Khả năng partial resync | Không thay phép đo peak write bandwidth |
| `sync_full`/`sync_partial_*` | Tần suất full/partial sync theo các INFO fields khả dụng | Cần xem version, counter delta |
| Replica reconnect/error | Đường replication có ổn định? | Client-side reads có thể lỗi riêng |
| `used_memory`/RSS | Capacity áp lực | Replication buffers/COW có thể làm vượt dự toán |

**Đừng suy:** `master_link_status:up` → “có thể đọc replica với strong consistency”. Nó chỉ là một tín hiệu vận hành.

### Metrics của ứng dụng

Redis không biết nguồn DB vừa commit revision nào. Muốn đo source freshness phải instrument application:

- Source revision/commit event ID.
- Cache envelope revision tại Redis primary.
- Revision quan sát được tại replica.
- Revision được người dùng nhận sau Caffeine L1.
- Event publication/invalidation lag.
- Số lần bypass replica do revision thấp.
- Số lần fallback tới primary/DB và chi phí tương ứng.

## 29. Đo lag bằng offset khác đo lag theo thời gian

Có ba phép đo hay dùng:

### A. Offset gap

\[
\Delta_{\text{offset}}=
\text{primaryOffset}-\text{replicaOffset}
\]

Có ích tìm replica không bắt kịp stream, nhưng phải so cùng replication ID/history và đúng thời điểm lấy mẫu. Hai INFO call không đồng thời có thể cho chênh lệch không chính xác theo thời gian thực.

### B. Health/last ACK

Dựa vào trạng thái link và thời gian kể từ ACK/I/O của replica. Có ích để phát hiện disconnected/stalled replication, nhưng **không trực tiếp cho biết giá trị một key đang cũ bao lâu so với DB**.

### C. End-to-end version visibility

1. Source hoặc write path cấp revision R và ghi nhận mốc commit.
2. Application publish snapshot có revision R lên Redis primary.
3. Một probe đọc replica theo cùng key và kiểm revision R.
4. Đo thời gian từ primary publication tới visibility ở replica.
5. Đo riêng từ DB commit tới visibility trên read path đầy đủ, gồm Caffeine.

**Cách C gần nhất với mục tiêu correctness/freshness**, nhưng phải làm probe an toàn, không chứa dữ liệu nhạy cảm và không tạo tải đáng kể.

### Cảnh báo clock skew

Nếu so timestamp từ các node có đồng hồ lệch, đo `lag_ms` có thể âm hoặc sai. Ưu tiên sequence/revision đáng tin để kiểm trạng thái; sử dụng timestamp từ một miền thời gian đủ đồng bộ nếu cần tính độ trễ tường minh.

## 30. Xử lý replica stale mà không tạo DB avalanche

Một hệ thống có thể đặt rule:

```text
L1 hit hợp lệ? -> return
L1 stale/miss -> read Redis replica
Replica >= minRevision? -> return
Replica < minRevision? -> try Redis primary
Primary >= minRevision? -> return
Else -> source DB trong deadline và load budget
```

Nhưng **đừng bỏ qua ngân sách**:

- Nhiều request cùng phát hiện replica stale có thể đổ về primary một lúc.
- Khi primary failover, nhiều GET timeout có thể cùng fallback DB.
- Những key khác nhau stale đồng thời tạo workload nhiều key; per-key single-flight không ngăn được tổng QPS.
- Retry replica/primary liên tục có thể giữ thread/pending queue quá hạn.
- Khi L1 bị invalidate hàng loạt, DB load tăng đột ngột dù Redis vẫn khỏe.

Cần:

1. Request deadline dùng chung.
2. Budget per-JVM và toàn cluster cho fallback tới primary/DB.
3. Per-key coalescing trong phạm vi có ích.
4. Circuit breaker cho Redis và nguồn.
5. Rate limit, bounded queue và load shedding.
6. Phân biệt stale payload **được phép** với dữ liệu nhạy cảm phải fail-closed.
7. Đo tỷ lệ `replica_rejected_revision` để biết chi phí consistency.

## 31. Java pseudocode: envelope có revision và routing có kiểm tra

Một cache envelope minh họa:

```java
public record ProductCacheEnvelope(
        String tenantId,
        String productId,
        String projectionVersion,
        long sourceRevision,
        String name) {}
```

Read coordinator ở mức pseudocode:

```java
public final class VersionAwareRedisReader {
    private final ProductLocalCache l1;
    private final RedisReplicaReader replica;
    private final RedisPrimaryReader primary;
    private final ProductRepository source;
    private final SourceLoadBudget budget;

    public ProductCacheEnvelope read(
            ProductKey key, long minimumRevision) {

        ProductCacheEnvelope value = l1.find(key);
        if (acceptable(value, key, minimumRevision)) {
            return value;
        }

        value = replica.findWithinDeadline(key);
        if (acceptable(value, key, minimumRevision)) {
            l1.putWithRemainingLifetime(key, value);
            return value;
        }

        value = primary.findWithinDeadline(key);
        if (acceptable(value, key, minimumRevision)) {
            l1.putWithRemainingLifetime(key, value);
            return value;
        }

        try (SourcePermit permit = budget.tryAcquireOrThrow()) {
            ProductSnapshot current =
                source.loadAtLeastRevision(key, minimumRevision);

            ProductCacheEnvelope result = toEnvelope(current);
            publishIfGenerationCurrent(key, result);
            return result;
        }
    }
}
```

Đây là **pseudocode kiến trúc**; các interface, methods và classes do ứng dụng cần hiện thực. Những điều ví dụ cố tình không giấu:

- Redis timeout phải là một loại lỗi riêng, không bị biến thành NOT_FOUND.
- Source budget/deadline cần bao phủ nhiều JVM và nhiều key.
- `acceptable` kiểm tenant/schema/TTL/min revision, không chỉ so revision.
- Negative cache cần result type riêng và CREATE/DELETE invalidation.
- `publishIfGenerationCurrent` cần conditional publication thật; `SET` mù có thể ghi lùi.
- Khi cache entry trống, generation marker/revision floor phải được bảo vệ nếu yêu cầu mạnh.
- Caffeine L1 không được tự cấp lại tuổi quá hạn của payload lấy từ Redis.
- Method repository phải thực sự đọc nguồn đáp ứng min revision, không đơn thuần dùng read replica DB lag.

## 32. Đừng để cache update cũ ghi lùi primary rồi nhân bản sang replica

Một race:

```mermaid
sequenceDiagram
    participant L as Cache loader A
    participant DB as DB
    participant W as Writer B
    participant P as Redis primary
    participant R as Redis replica
    L->>DB: Load revision 40
    W->>DB: COMMIT revision 41
    W->>P: Publish revision 41
    P-->>R: Replicate revision 41
    DB-->>L: Result revision 40 (late)
    L->>P: SET revision 40 (unconditional)
    P-->>R: Replicate revision 40
    Note over P,R: Cả primary và replica đều có thể quay về bản cũ!
```

Nếu đo chỉ replica offset lag, hai node có thể **bắt kịp hoàn toàn** nhưng vẫn cùng chứa revision 40 — sai so với DB revision 41. Đây là **publication correctness bug**, không phải replication lag.

Bảo vệ:

- Source revision tăng đơn điệu hoặc generation.
- Atomic version-aware conditional put tại Redis, cùng source revision floor.
- Không hồi sinh bản cũ khi entry vừa bị delete/evict và không còn revision marker.
- Event invalidation được phát sau commit, có outbox nếu cần độ tin cậy.
- Caffeine L1 và read path từ chối value thấp hơn min revision.
- Test loader hoàn tất muộn hơn writer, kể cả lúc Redis failover.

**Mục tiêu:** giữ thứ tự nghiệp vụ, không chỉ thứ tự command tới Redis.

## 33. Replica lag với negative cache và xóa key

Hai biến thể đáng chú ý:

### Entity vừa được CREATE

```text
Redis primary: product K = PRESENT revision 2
Redis replica: product K = NOT_FOUND revision 1
Client đọc replica: 404 sai nếu không có generation/min revision
```

### Entity vừa bị DELETE

```text
Redis primary: K đã bị invalidated hoặc tombstone revision 9
Redis replica: K = PRESENT revision 8
Client đọc replica: có thể trả entity đã bị xóa
```

Với dữ liệu ít rủi ro, ứng dụng có thể chấp nhận một khoảng stale có giới hạn. Với quyền truy cập, danh sách hạn chế hoặc dữ liệu giao dịch, đọc replica cũ có thể là lỗi nghiêm trọng.

**Tombstone và incarnation ID** có thể cần khi một entity bị xóa rồi tạo lại cùng ID, hoặc khi revision được reset qua đời resource. Một lệnh `DEL` đơn thuần xóa cache entry nhưng không lưu rằng revision nào là tối thiểu chấp nhận được sau đó.

## 34. Test replication lag bằng controlled fault injection

Nên có bộ kiểm thử nhiều cấp:

| Kịch bản | Cách tạo | Điều cần chứng minh |
| --- | --- | --- |
| Replica bắt kịp | Ghi value revision R, đọc primary/replica | Giá trị hội tụ khi link khỏe |
| Replica trì hoãn | Dùng network delay hoặc controlled pause trong môi trường test | Đọc replica có thể stale nhưng read guard không trả sai |
| Read-your-writes | PUT rev R rồi GET ở API instance khác | Không nhận revision thấp hơn R |
| Monotonic reads | R1 mới hơn R2, route hai request | Session không nhìn thấy revision đi lùi |
| Primary cache chưa publish | DB commit R, Redis primary còn R-1 | Fallback nguồn có thẩm quyền khi cần |
| Caffeine stale | L1 giữ R-1 khi Redis replica đã R | Invalidation/min revision bảo vệ |
| Negative cache CREATE | Replica còn NOT_FOUND | Không trả 404 sai cho request có min revision |
| DELETE/RECREATE | Replica còn entity đời trước | Generation/tombstone đủ để chặn |
| Read replica timeout | Chặn connection tới replica | Fallback có deadline và budget |
| Full resync | Ngắt replica đủ lâu để không partial resync trong test | Monitor sync progress, không route read nhạy cảm |
| Failover | Cắt primary ở staging với write đang bay | Không suy dữ liệu ACK đều còn; repair từ DB |
| WAIT timeout | Chặn replica ACK | Ứng dụng đọc số ACK, không coi timeout là rollback |
| Heavy read on replica | Tăng replica GET QPS có kiểm soát | Replication lag, CPU/network và p99 được đo |
| Replica across zones | Thêm network latency/jitter | Tách GET RTT khỏi data staleness |
| DB loader race | Loader R-1 hoàn tất sau commit R | Conditional publication không ghi lùi |
| 10.000 key cùng stale | Traffic đột ngột nhiều key | Global source budget bảo vệ DB |

**Không thực hiện thao tác phá kết nối primary hoặc full resync trên production chỉ để test**. Dùng staging/chaos environment được kiểm soát, có mục tiêu, workload mô phỏng và phương án phục hồi.

## 35. Tạo test xác định thay vì dựa vào sleep

Một test read-your-writes đáng tin không nên chỉ:

```text
SET K revision 10
sleep(50ms)
GET từ replica
assert == 10
```

Vì 50 ms không phải một hợp đồng replication time. Test đó có thể pass trên máy local và fail dưới CI/network congestion.

Hãy thử:

1. Thiết lập primary và replica trong môi trường test.
2. Ghi revision R và **xác nhận primary đã nhận**.
3. Điều khiển network/proxy hoặc một test seam để replica cố ý còn R-1.
4. Gọi read coordinator với `minimumRevision=R`.
5. Assert response **không** trả R-1, mà fallback primary/source hoặc lỗi đúng.
6. Cho replica bắt kịp, assert eventual convergence.
7. Đặt request deadline ngắn để kiểm tra behavior khi replica không bao giờ bắt kịp.

Với race loader/write, dùng `CountDownLatch`/controlled Future ở Java để giữ loader R-1, commit R, sau đó cho loader R-1 hoàn tất; không trông chờ race tự xuất hiện.

**Test phải xác minh behavior và invariant**, không chỉ “replica cuối cùng trả cùng String”.

## 36. Một SLO freshness cần được diễn đạt thế nào?

Một ví dụ SLO **có điều kiện rõ**:

> Trong nhóm API đọc danh mục đã xác định, 99,9% update được phản ánh ở response trong vòng 10 giây sau DB commit; với request yêu cầu minimum revision, không trả phiên bản thấp hơn mức đó, mà fallback hoặc lỗi có chủ đích.

SLO này đòi hỏi:

- Có mốc DB commit/source revision đáng tin.
- Đo end-to-end visibility tới response, không chỉ Redis replica offset.
- Có phạm vi endpoint/key/tenant được thống kê.
- Có logic khi event/replica disconnected hoặc worker không hoạt động.
- Có tách request cho phép stale và request cần min revision.
- Có error budget và cảnh báo đủ sớm.

Một metric “replica offset gap p95 = 0” không đủ chứng minh SLO này, vì Redis primary và L1 vẫn có thể stale do đường publication/invalidation.

### Cảnh báo hai chiều

**Cảnh báo kỹ thuật:**

- Replica link down hoặc full resync lặp lại.
- Offset gap tăng liên tục.
- Replica ACK/I/O age tăng.
- CPU/network/memory p99 trên primary/replica chạm ngưỡng.
- Redis command timeout/reconnect tăng.

**Cảnh báo nghiệp vụ:**

- Source commit→cache visibility chậm vượt budget.
- `replica_rejected_revision_total` đột biến.
- `stale_served_total` vượt tỷ lệ cho phép.
- Read-your-writes fallback/errors tăng.
- DB QPS tăng do replica stale và forced bypass.

## 37. Tính toán ngân sách read scaling và nguồn fallback

Một hệ thống có:

- 10 API replicas với Caffeine L1.
- 20.000 API request/s.
- 75% request hit L1; 25% cần Redis L2.
- Trong số request tới L2, 80% được router đưa tới Redis replica; phần còn lại tới Redis primary.
- DB nhận refill khi cả cache miss hoặc value bị từ chối do revision.
- Khi có sự cố replica, ứng dụng dự kiến fallback sang primary; primary chỉ có thêm ngân sách 2.000 GET/s ở giai đoạn đó.

Tính lưu lượng bình thường:

\[
Q_{\text{L2}}=20.000\times0{,}25=5.000/s
\]

\[
Q_{\text{replica}}=5.000\times0{,}80=4.000/s
\]

\[
Q_{\text{primary normal}}=5.000\times0{,}20=1.000/s
\]

Nếu replica outage và cả 4.000/s được chuyển sang primary, primary có thể phải nhận **thêm 4.000 GET/s**, gấp đôi phần headroom 2.000/s đã dự trù.

**Bài học:** replica đọc giúp scale khi khỏe, nhưng fallback primary phải có **rate limit/bulkhead**. Nếu primary cũng lỗi hoặc revision không đủ, DB fallback cần budget độc lập, không chuyển cả 4.000/s thẳng xuống database.

## 38. Case study: phân quyền và catalog không nên dùng cùng read policy

Một hệ thống có Redis Cluster, một replica cho mỗi primary, Caffeine L1 tại 12 JVM. Có hai nhóm:

### A. Catalog hiển thị

- Được phép stale đến một giới hạn đã định.
- High read QPS, ít cập nhật.
- Value có source revision/schema.
- Có thể cân nhắc `replica-preferred` để giảm tải primary.
- Event invalidation và L1 TTL giảm stale, refresh có giới hạn.
- Khi replica timeout, dùng L1 hợp lệ hoặc bounded fallback.

### B. Quyết định quyền truy cập

- Một quyền bị thu hồi phải được thực thi theo yêu cầu bảo mật.
- Không được cho phép dựa trên một replica cache có thể chưa nhận lệnh revoke.
- TTL ngắn hoặc `WAIT` không tự thay một nguồn quyết định có thẩm quyền.
- Read path có thể bypass cache hoặc dùng version/authorization service được thiết kế cho consistency cần thiết.
- Khi không xác minh được trạng thái, fail closed theo hợp đồng an toàn.

**Kết luận case:** dùng một global Redis read preference để replica phục vụ **mọi nhóm dữ liệu** là một anti-pattern. Policy phải gắn với tính chất dữ liệu và hậu quả của stale.

## 39. Runbook khi ứng dụng đọc bản cũ từ Redis replica

### Bước 1 — Xác định “cũ ở đâu”

1. Lấy key/cache group và source revision hiện hành theo quyền truy cập hợp lệ.
2. Đọc/quan sát revision tại Redis primary.
3. Đọc/quan sát revision tại replica được request route tới.
4. Kiểm tra Caffeine L1 của API instance thực sự xử lý request.
5. So timeline DB commit, Redis publish, replica apply và L1 invalidate.

**Không kết luận “replica lag” trước khi biết Redis primary đã có phiên bản mới hay chưa.**

### Bước 2 — Đánh giá replication health

1. Xem `INFO replication` và `ROLE` trên node liên quan.
2. Kiểm tra link up/down, offset, backlog, full/partial sync events.
3. Kiểm tra primary/replica CPU, network, memory và read workload.
4. Xem reconnect, command timeout, topology changes và failover.
5. Đối chiếu driver read preference: request có thật sự đi replica không?

### Bước 3 — Bảo vệ correctness và nguồn

1. Nếu endpoint có min revision, tạm route tới primary/source theo budget.
2. Nếu dữ liệu nhạy cảm, tránh stale fallback trái contract.
3. Giới hạn retry và số request chuyển sang primary/DB.
4. Không xóa sạch cache hàng loạt nếu chưa dự trù DB avalanche.
5. Khi có failover, kiểm tra source revision và repair cache nếu đã mất write.

### Bước 4 — Phục hồi và hậu kiểm

1. Chờ replica bắt kịp, xác minh bằng revision probe và read path.
2. Tránh đưa replica đang full sync/lag lớn vào nhóm read nhạy cảm.
3. Đo source commit→API visibility sau khi phục hồi.
4. Đánh giá lại backlog/network/capacity và read preference.
5. Bổ sung test mất event, full resync, failover và monotonic read.

**Không khuyến nghị một lệnh thủ công “sửa tất cả replica” thiếu xác nhận topology**. Chạy Redis admin commands có thể thay role/mất khả dụng; quy trình vận hành phải được review theo cluster thực tế.

## 40. Những anti-pattern phổ biến

| Anti-pattern | Rủi ro | Thay thế |
| --- | --- | --- |
| “Replica là bản mới nhất vì GET rất nhanh” | Latency thấp vẫn có thể stale | Đo source revision và lag |
| “Primary ACK nghĩa là replica đã ghi” | Async replication | Chọn read contract thích hợp |
| “WAIT 1 nghĩa là mọi replica đều fresh” | Chỉ đợi số replica/offset cụ thể | Version-aware read, route đúng replica |
| “WAIT tạo strong consistency với DB” | Redis và DB không chung transaction | Source/version/invalidation |
| “min-replicas-to-write là per-write quorum” | Health admission không phải commit ACK | Hiểu scope cấu hình |
| Dùng replica cho read-your-writes không guard | Có thể trả revision cũ | Minimum revision + primary/source fallback |
| Chuyển replica ngẫu nhiên giữa request | Monotonic reads bị lùi | Session revision watermark |
| Chỉ đo offset gap | Không thấy DB publication lag hoặc L1 stale | E2E freshness metrics |
| So offset khác replication history | Kết luận lag sai | Kiểm replication ID/epoch |
| Thêm replica để tăng storage logic | Dataset vẫn nhân bản, không shard | Thêm primary nếu cần dung lượng |
| Bật replica-read cho mọi endpoint | Quyền/giá có thể stale | Read routing theo data contract |
| Full resync mà vẫn route sensitive reads | Replica chưa đủ trạng thái | Health gate và read fallback |
| Tăng TTL L1 khi lấy từ replica cũ | Stale bị kéo dài | Remaining deadline + source revision |
| Timeout Redis biến thành 404 | Lỗi hạ tầng bị hiểu là không tồn tại | Phân loại MISS/ERROR |
| Bypass toàn tải xuống DB lúc replica lỗi | Cache outage kéo DB sập | Global load budget/bulkhead |
| Loader cũ put vào primary sau commit | Primary và replica cùng stale | Atomic revision/generation fencing |
| Tin Redis failover giữ mọi write ACK | Có thể mất cache update chưa replicate | Rebuild/repair từ nguồn |
| Chỉ tăng number replicas khi lag | Thêm replication/network/memory overhead | Phân tích CPU/network/backlog và read load |

## 41. Checklist thiết kế đọc từ Redis replica

- [ ] Xác định Redis topology: standalone replication, Sentinel hay Cluster.
- [ ] Phân biệt replica với shard/primary; biết mỗi replica theo primary nào.
- [ ] Đọc rõ async replication semantics và giới hạn khi primary ACK.
- [ ] Có hợp đồng consistency/freshness cho từng cache group/endpoint.
- [ ] Không dùng replica cho quyết định cần nguồn có thẩm quyền chỉ vì latency.
- [ ] Có read-your-writes/minRevision và monotonic-read policy nếu cần.
- [ ] L1 Caffeine không bỏ qua source revision khi request yêu cầu dữ liệu mới.
- [ ] Redis primary và replica mang cùng schema/version key hợp lệ.
- [ ] Đường đọc phân biệt MISS, STALE, NEGATIVE_HIT và ERROR.
- [ ] Có timeout/attempt budget và fallback primary/source trong request deadline.
- [ ] Bounded fallback bảo vệ primary và DB trong replica outage.
- [ ] Không nhầm offset gap với số giây source staleness.
- [ ] Replication health được quan sát bằng link/offset/ACK/sync events.
- [ ] Có headroom network, memory, CPU cho replica và full resync.
- [ ] Backlog được sizing theo peak write stream và thời gian disconnect dự kiến.
- [ ] WAIT được hiểu đúng phạm vi client/offset, không bị coi là transaction DB.
- [ ] min-replicas policy không bị nhầm thành synchronous commit.
- [ ] TTL/invalidation/negative cache xử lý CREATE/DELETE và replica lag.
- [ ] Có revision/generation fencing khi cache loader hoàn tất muộn.
- [ ] Redis Cluster client xử lý replica read routing và topology/failover.
- [ ] Không hardcode node addresses hoặc bypass client slot map khi reshard.
- [ ] Có metric source commit→Redis primary→replica→L1/read response.
- [ ] Có cảnh báo stale-served, revision rejection, replica lag, failover và DB QPS.
- [ ] Đã test primary write ACK khi replica chậm, full sync và failover.
- [ ] Đã test read-your-writes, monotonic reads, negative cache và loader race.
- [ ] Có runbook để giảm replica reads/điều tiết fallback khi health xấu.

## 42. Bài thực hành tổng hợp: chọn nơi đọc và tính độ trễ

Giả sử một hệ thống:

- PostgreSQL là nguồn có thẩm quyền.
- Redis Cluster có 3 primary, mỗi primary có 2 replica.
- 10 JVM chạy Caffeine L1.
- 15.000 API GET/s; 80% dừng ở L1, 20% tới Redis L2.
- 70% Redis reads được route tới replica cho nhóm catalog.
- Một key được cập nhật đều mỗi 30 giây; replica áp dụng chậm khoảng 2 giây trong mô hình lý tưởng.
- Primary tạo replication stream 5 MiB/s cho mỗi replica; replica có thể mất kết nối 90 giây.
- Một endpoint sau PUT bắt buộc thấy ít nhất sourceRevision 120.
- DB chỉ còn ngân sách 500 additional reads/s cho cache fallbacks.

### Câu hỏi

1. Số GET/s tới Redis L2 là bao nhiêu? Bao nhiêu GET/s trong đó đi replica theo cấu hình?
2. Nếu replica lỗi toàn bộ và ứng dụng chuyển hết replica traffic sang DB, tải bổ sung có vượt 500/s không?
3. Nếu replication stream 5 MiB/s, backlog base cho 90 giây mất kết nối là bao nhiêu, chưa tính headroom?
4. Một key cập nhật mỗi 30 giây, lag đúng 2 giây, với request phân bố đều: tỷ lệ đọc rơi vào cửa sổ stale lý tưởng khoảng bao nhiêu?
5. Nếu GET ở replica mất 0,7 ms nhưng trả revision 119, có đáp ứng request yêu cầu minRevision 120 không?
6. Nếu Redis primary đã rev120 nhưng Caffeine L1 vẫn rev119, nên sửa routing Redis hay đường đọc L1?
7. Nếu SET rev120 nhận ACK trên primary, có thể khẳng định mọi replica đều rev120 không?
8. `WAIT 1 200` giúp gì? Nó có bảo đảm GET từ một replica bất kỳ thấy rev120 không?
9. Vì sao offset gap = 0 chưa đủ chứng minh cache đã phản ánh DB commit?
10. Những metric và fault tests nào phải đạt trước khi cho phép replica-read trên production?

### Gợi ý đáp án

**1. L2 và replica QPS:**

\[
Q_{\text{L2}}=15.000\times(1-0{,}80)=3.000/s
\]

\[
Q_{\text{replica}}=3.000\times0{,}70=2.100/s
\]

**2. Fallback:** 2.100 reads/s vượt budget 500/s hơn 4 lần; cần primary/DB bulkhead, circuit breaker, shed hoặc fallback hợp lệ có giới hạn.

**3. Backlog base:**

\[
5\text{ MiB/s}\times90s=450\text{ MiB}
\]

Cần headroom cho burst và đủ tài nguyên, không dùng 450 MiB làm con số cấu hình cuối.

**4. Stale fraction lý tưởng:** `2/30 ≈ 6,67%` theo những giả định nêu; production phải đo phân bố thật.

**5. Revision:** không; trả rev119 trái minRevision120 dù latency thấp. Thử primary/source hoặc lỗi đúng.

**6. L1:** Redis replication có thể đã khỏe; cần invalidation/version validation trong đường đọc L1, không chỉ đổi replica routing.

**7. ACK primary:** không; replication async.

**8. WAIT:** chờ số replica xác nhận replication offset theo semantics và timeout, trả count thực. Nó không bảo đảm mọi replica, không đảm bảo routing đúng replica đã ACK và không bảo đảm DB transaction atomic.

**9. Offset gap:** Redis primary có thể vẫn rev119 vì outbox/consumer chưa publish rev120; các replica bắt kịp rev119 không có nghĩa đạt freshness với DB.

**10. Tests/metric:** read-after-write min revision, monotonic read, replica slowdown/disconnect, full resync, failover, Caffeine stale, loader old version race; đo read path revisions, replication link/offset, source commit→primary→replica→API lag, Redis errors, DB QPS và API p95/p99.

## Kết luận

**Redis replication cho phép tăng khả năng chịu lỗi và mở rộng một phần lưu lượng đọc, nhưng bản sao không mặc định nhất quán tức thời với primary và càng không mặc định nhất quán với database.** Redis GET từ replica có thể trả rất nhanh nhưng vẫn là một revision cũ; sau failover, một số cache writes đã ACK có thể không còn ở primary mới.

Một thiết kế DATA_CACHING vững cần **định nghĩa hợp đồng đọc theo nghiệp vụ, đo riêng publication lag và replication lag, route replica có chủ đích, dùng source revision/minimum revision khi cần, bảo vệ Caffeine L1 khỏi stale, điều tiết primary/DB fallback và kiểm thử failover/full resync bằng fault injection**. Khi đó Redis replica giúp hệ thống chịu tải tốt hơn mà vẫn kiểm soát tính đúng đắn, độ mới, độ trễ và chi phí vận hành.
