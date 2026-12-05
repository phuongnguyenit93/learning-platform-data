# Tác động của khởi động lại, phục hồi và đồng bộ bản sao

## 1. Redis sống lại không có nghĩa cache đã sẵn sàng

Một hệ thống dùng **Redis phân tán** có thể có nhiều ứng dụng Java, Caffeine L1 trong từng JVM, Redis L2 dùng chung, database nguồn và một hoặc nhiều Redis replica. Khi Redis khởi động lại, chuyển vai trò primary, phục hồi từ RDB/AOF hoặc đồng bộ lại bản sao, ứng dụng có thể nhìn thấy những hiện tượng rất khác nhau:

- **Miss hàng loạt:** Redis chạy được nhưng nhiều khóa không còn, khiến database/API nguồn phải nạp lại.
- **Dữ liệu lùi phiên bản:** một replica chưa nhận write cuối cùng được promote, hoặc bản khôi phục chứa value cũ.
- **Timeout và lỗi kết nối:** client còn giữ kết nối tới node cũ, đang reconnect hoặc chưa biết topology mới.
- **Tải phục hồi đột biến:** full synchronization, AOF replay, warm-up và các request thật cùng cạnh tranh CPU, RAM, disk, network.
- **Không đồng nhất giữa L1/L2:** Caffeine của một pod còn giá trị cũ dù Redis mới đã cập nhật hoặc ngược lại.

Ví dụ, database đã lưu sản phẩm `SKU-42` ở `revision=43`. Redis primary từng chứa 43, replica mới nhận tới 42. Nếu primary bị mất và replica được chọn để phục vụ, request có thể đọc `revision=42` từ Redis sau failover. Nếu hệ thống không kiểm tra revision hoặc không có invalidation đáng tin, cache hit này có thể sai dù Redis báo trạng thái “healthy”.

Đây là bài thuộc chương **Redis phân tán** của module **DATA_CACHING**. Mục tiêu của module là thiết kế cache giảm độ trễ và tải nguồn nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; áp dụng Caffeine, Redis và Spring Cache, sau đó đo hiệu quả vận hành. Trọng tâm của bài là **hành vi lúc sự cố và phục hồi**, không chỉ cấu hình Redis chạy ổn trong ngày bình thường.

Sau bài, bạn cần:

1. Phân biệt Redis **restart**, **restart mất dữ liệu**, **restore từ persistence**, **replica resynchronization** và **failover**.
2. Giải thích ảnh hưởng của **RDB, AOF, TTL và eviction** đến dữ liệu cache sau khởi động lại.
3. Hiểu đồng bộ **bất đồng bộ**, replication offset, partial resync và full resync.
4. Nhận ra rủi ro **mất write đã được ACK**, stale replica reads và tính nhất quán L1/L2.
5. Lập kế hoạch phục hồi có ngân sách tải nguồn, readiness, warm-up và fallback.
6. Theo dõi đúng metric và diễn tập restart/failover có kiểm soát trước khi production.

## 2. Mô hình dữ liệu và vai trò của từng thành phần

```mermaid
flowchart LR
    U["Người dùng"] --> LB["Load balancer"]
    LB --> A["App A / Caffeine L1"]
    LB --> B["App B / Caffeine L1"]
    A --> P["Redis primary / L2"]
    B --> P
    P -. "Replication bất đồng bộ" .-> R["Redis replica"]
    A --> DB["Database nguồn sự thật"]
    B --> DB
    W["Writer / API cập nhật"] --> DB
    W -. "Invalidation sau commit" .-> P
```

Ở đây:

- **Database** giữ dữ liệu có thẩm quyền; Redis là bản sao **có thể xây dựng lại** để tối ưu đường đọc.
- **Primary Redis** xử lý write cache; replica nhận luồng đồng bộ, có thể được dùng cho dự phòng hoặc phục vụ read nếu kiến trúc cho phép.
- **Caffeine L1** nằm trong heap của từng JVM. Khởi động Redis không tự xóa L1, nhưng cũng không làm L1 biết revision mới.
- **Client** (ví dụ Lettuce qua Spring Data Redis) phải tìm đúng địa chỉ/role sau failover, tự quản lý timeout và reconnect.

Không phải mọi cài đặt đều có hai tầng cache, Redis replica hoặc một database duy nhất. Khi đánh giá sự cố, phải vẽ **đúng topology thật**: Redis standalone, Sentinel hay Cluster; số replica; đường đọc primary/replica; các vùng khác nhau có chung nguồn hay không.

### 2.1. Phân biệt ba vai trò của Redis

| Redis đang dùng làm gì? | Mức chấp nhận mất key | Điều phải kiểm soát |
| --- | --- | --- |
| **Cache-aside thuần túy** | Có thể chấp nhận nếu nguồn tái tạo được | Nguồn chịu miss, không nạp dữ liệu cũ, khôi phục hit rate |
| **Cache cho dữ liệu đắt để tính lại** | Mất key có chi phí phục hồi lớn | Persistence/replica, warm-up, định cỡ CPU/IO/API phụ thuộc |
| **Kho lưu trạng thái quan trọng** | Mất write/key có thể gây sai nghiệp vụ | Durability, transaction/idempotency/HA cần phân tích như **data store**, không chỉ “cache” |

Một hệ thống có thể dùng Redis cho cache sản phẩm **và** session/queue/counter. Không được dùng chính sách “mất hết key cũng được” của cache sản phẩm cho mọi namespace Redis đang chia sẻ.

## 3. Bốn dạng gián đoạn dễ bị gọi chung là “Redis restart”

| Tình huống | Dữ liệu Redis sau sự kiện | Đường đọc ứng dụng | Rủi ro chính |
| --- | --- | --- | --- |
| **Process restart, có file persistence hợp lệ** | Phục hồi từ dữ liệu đã ghi ra disk theo chế độ cấu hình | Kết nối lại; có thể gặp value đã cũ/hết TTL | Recovery latency, một số write chưa persist, stale cache |
| **Process restart, không có persistence** | Keyspace có thể trống nếu không còn nguồn dữ liệu trong RAM | L2 miss hàng loạt | Cold-cache stampede xuống DB/API |
| **Mất primary, replica được promote** | Tùy dữ liệu replica đã nhận tại thời điểm chuyển vai trò | Client đổi endpoint/role, có thể gặp lỗi tạm | Replica lag, mất write đã ACK trên primary cũ |
| **Replica reconnect và resync** | Replica bắt kịp bằng partial hoặc full sync | Primary có thể tiếp tục phục vụ; replica read có thể trễ | Băng thông/RAM/CPU, độ cũ khi chưa bắt kịp |

Ngoài ra, một tình huống **mạng bị phân vùng** không đồng nghĩa process Redis chết: primary có thể vẫn chạy nhưng ứng dụng không truy cập được. Nếu client tự bypass Redis để đọc database không giới hạn, một sự cố mạng có thể trở thành **database outage**.

### Dòng thời gian ví dụ

```text
t0: Redis primary khỏe; L2 hit rate 96%.
t1: Redis primary mất kết nối hoặc restart.
t2: Các pod ghi nhận timeout; L1 vẫn hit một phần.
t3: Redis chấp nhận kết nối lại nhưng có thể đang/đã phục hồi keyspace.
t4: L2 miss tăng; database nhận thêm loader.
t5: Warm-up và lazy load đưa hot keys trở lại.
t6: Hit rate, p95/p99 và tải nguồn dần trở về mức mục tiêu.
```

Không suy rằng thời điểm **t3** bằng thời điểm **t6**. Redis trả lời `PING` có nghĩa một đường kết nối tới server hoạt động; nó **không chứng minh cache đã ấm, replica đã bắt kịp hoặc dữ liệu đang đúng revision**.

## 4. Redis giữ dữ liệu trong RAM; persistence là một lựa chọn

Redis phục vụ dữ liệu chủ yếu từ bộ nhớ. Có thể cấu hình persistence để lưu trạng thái ra disk, thường với:

- **RDB snapshots:** ảnh chụp dữ liệu ở một số thời điểm.
- **AOF (Append Only File):** ghi lại các thao tác thay đổi dữ liệu để tái dựng trạng thái, với chính sách `fsync` và rewrite phù hợp.
- **Kết hợp RDB + AOF**, hoặc tắt persistence khi workload cho phép mất key.

**Không có lựa chọn miễn phí**: lưu bền hơn thường tiêu tốn disk/IO, thời gian khôi phục và năng lực vận hành. Với Redis chỉ làm cache có thể tái tạo, không có persistence đôi khi là lựa chọn có chủ đích; nhưng khi Redis mất toàn bộ dữ liệu, nguồn phải đủ năng lực nạp lại.

| Chính sách | Khi restart có thể nhận được gì? | Đánh đổi |
| --- | --- | --- |
| Không persistence | Server có thể bắt đầu với keyspace rỗng | Khởi động nhẹ hơn về mặt nạp từ disk, nhưng cache lạnh và tăng miss |
| RDB | Trạng thái tại snapshot thành công gần nhất | Có thể thiếu thay đổi sau snapshot, chi phí snapshot và copy-on-write |
| AOF | Replay thay đổi theo phần đã được ghi bền đúng chính sách | Ghi disk/fsync, thời gian replay/recovery, có thể mất phần tail |
| RDB + AOF | Khả năng phục hồi tùy file và chế độ được cấu hình | Thêm overhead, cần test cụ thể phiên bản và tình huống lỗi |

Với Redis dùng như cache, “khôi phục từ file” không nhất thiết **tốt hơn luôn luôn** “bắt đầu trống”: file có thể chứa snapshot cũ, key schema cũ hoặc dữ liệu đã vượt mốc hợp lệ nghiệp vụ. Phải đánh giá **khả năng tái tạo và tính mới** cùng với chi phí phục hồi.

## 5. RDB snapshot: phục hồi một mốc, không phải từng write

RDB lưu ảnh chụp dữ liệu tại một thời điểm nhất định. Khi Redis restart và load RDB hợp lệ, những thay đổi xảy ra **sau ảnh chụp cuối chưa được ghi bền** có thể không xuất hiện trong dữ liệu khôi phục.

```text
t0: RDB snapshot chứa product:SKU-42 = revision 41.
t1: Redis nhận SET product:SKU-42 revision 42.
t2: Redis process/disk xảy ra sự cố trước snapshot RDB tiếp theo.
t3: Redis nạp file RDB cũ khi restart.

Trạng thái phục hồi có thể là revision 41, dù trước t2
client đã từng đọc revision 42 từ Redis.
```

Đây là một **kịch bản có thể xảy ra**, không phải cam kết mất write trong mọi sự cố. Mức độ phụ thuộc thời điểm snapshot thành công, file thực có trên disk và cấu hình.

### 5.1. RDB ảnh hưởng hiệu năng như thế nào?

Trong quá trình tạo snapshot, Redis thường dùng cơ chế process con và **copy-on-write** trên các hệ thống hỗ trợ. Khi dữ liệu đang bị cập nhật mạnh, các page thay đổi trong khi snapshot diễn ra có thể làm tăng áp lực RAM; tạo RDB cũng dùng disk IO và CPU.

Với cache dung lượng lớn, cần theo dõi:

- Thời gian và tình trạng của lần snapshot gần nhất.
- Disk capacity và IO bandwidth.
- Bộ nhớ peak khi tạo bản chụp, đặc biệt nếu workload có nhiều write.
- Thời gian đọc RDB lúc khởi động.
- RDB có còn tương thích với cấu hình dữ liệu và thời gian sống cache hay không.

**Đừng cấu hình tạo snapshot dày đặc chỉ vì muốn “không mất cache”** mà không đo tác động p95/p99, RAM và IO của Redis.

## 6. AOF: giảm cửa sổ mất write bằng đánh đổi ghi disk

AOF tái dựng trạng thái Redis từ những thao tác đã được ghi vào log. Độ bền của bản ghi phụ thuộc chính sách **appendfsync** và tình trạng hệ thống lưu trữ. Các chế độ thường được nhắc đến:

| Chế độ | Ý tưởng | Đánh đổi |
| --- | --- | --- |
| `always` | Yêu cầu đồng bộ ghi thường xuyên, theo mỗi thao tác ghi phù hợp | Thường tăng độ trễ và số lần fsync; vẫn phải xét lỗi phần cứng/hạ tầng |
| `everysec` | Thường đồng bộ ghi vào disk theo chu kỳ khoảng một giây | Cân bằng hiệu năng/độ bền; có thể mất tail chưa fsync khi crash |
| `no` | Để hệ điều hành quyết định lịch flush | Ít kiểm soát thời điểm ghi bền; cửa sổ mất dữ liệu có thể lớn hơn |

Không nên diễn giải `everysec` thành một **SLA cứng tuyệt đối đúng 1 giây** cho mọi tình huống; scheduler, IO, lỗi process/OS và cấu hình cụ thể ảnh hưởng kết quả thực tế.

### 6.1. AOF rewrite là một hoạt động cần dự toán

Khi AOF tăng lớn, Redis có thể **rewrite** để tạo biểu diễn gọn hơn của trạng thái dữ liệu hiện tại. Rewrite giúp giảm kích thước và chi phí khôi phục trong nhiều trường hợp, nhưng:

- Cần tài nguyên CPU, RAM/copy-on-write và disk.
- Có thể cạnh tranh với traffic người dùng và đồng bộ replica.
- Quá trình rewrite không phải lý do để xóa khóa cache hoặc ngừng kiểm soát TTL.
- Nếu disk đầy hoặc rewrite lỗi, cần có alert và runbook; không tự mặc định Redis vẫn duy trì mức độ bền mong muốn.

Các cơ chế và định dạng AOF có thể khác giữa phiên bản Redis. **Đọc và kiểm thử chính xác cấu hình đang triển khai**; không suy từ một ví dụ Redis đơn node sang toàn bộ cluster.

### 6.2. Persistence không xác thực phiên bản nguồn

Nếu database có `revision 43` nhưng Redis file phục hồi có `revision 42`, việc AOF/RDB load thành công không làm 42 trở thành đúng. Để dùng Redis như cache, cần **TTL, invalidation đáng tin hoặc version/generation check** nếu hợp đồng không cho phép trả bản cũ.

## 7. TTL sau restart: thời gian sống không bắt đầu lại từ đầu

Đối với key có expiration, Redis lưu thông tin để xác định thời điểm hết hạn, không phải coi mỗi lần khởi động lại là một `SET EX` mới. Do đó, những khóa đã quá thời hạn khi Redis không hoạt động có thể **không còn hợp lệ sau khi phục hồi**, dù chúng có mặt trong dữ liệu lưu bền.

```text
12:00:00  SET catalog:home V42 EX 60
12:00:15  Redis dừng.
12:02:00  Redis khởi động lại và phục hồi dữ liệu.

Key đã vượt mốc hết hạn theo thời gian thực:
  không được coi còn 45 giây TTL vì server chỉ chạy 15 giây.
```

### 7.1. Hậu quả khi một lượng lớn TTL cùng hết

- Nhiều mục được restore nhưng đã expired → gần giống cold cache.
- Request miss hàng loạt dù “restore RDB thành công”.
- Background expiration/cleanup và nạp lại tạo tải CPU/IO.
- Các vùng cache có TTL đồng bộ (không jitter) dễ tạo một đợt **expiration storm**.

Khi định cỡ thời gian phục hồi, hãy xét **độ dài downtime so với TTL phân bố trên keyspace**. Một cache có phần lớn TTL 30 giây không thể kỳ vọng vẫn ấm sau 10 phút ngừng Redis, dù persistence được bật.

### 7.2. Clock skew là rủi ro riêng

Expiration gắn với thời gian, vì vậy điều chỉnh đồng hồ hệ thống quá lớn hoặc các node có clock lệch đáng kể có thể làm dữ liệu hết hạn sớm/muộn so với kỳ vọng. Cần đồng bộ thời gian của host/VM và test kịch bản restart; đừng dựa vào việc restart như một cách gia hạn TTL.

### 7.3. Eviction khác expiration

Một entry có thể mất vì:

- TTL đến hạn (`EXPIRED` theo ý nghĩa nghiệp vụ của expiration).
- Redis đạt ngưỡng `maxmemory` và áp dụng chính sách loại bỏ phù hợp.
- Ứng dụng `DEL`/invalidate hoặc thay namespace.
- Redis restart không phục hồi được key vì không có persistence/đã mất write.

**Không thể suy mọi cache miss sau restart đều do thiếu RDB/AOF**. Hãy kiểm tra TTL, eviction, key namespace, client routing và trạng thái replica trước khi chọn cách khắc phục.

## 8. Replication bất đồng bộ: primary và replica không phải một bản duy nhất tức thời

Redis replication thông thường sao chép dữ liệu từ **primary** sang **replica** theo luồng **bất đồng bộ**. Khi primary nhận và ACK một write, replica **có thể chưa áp dụng** write đó.

```mermaid
sequenceDiagram
    participant W as Writer
    participant P as Redis primary
    participant R as Redis replica
    participant C as Reader đọc replica
    W->>P: SET product:SKU-42 = revision 43
    P-->>W: OK
    Note over P,R: Replication đang trễ
    C->>R: GET product:SKU-42
    R-->>C: revision 42
    P-->>R: Replication stream chứa revision 43
    C->>R: GET lần sau
    R-->>C: revision 43
```

Nếu ứng dụng cho phép đọc từ replica, có thể gặp **stale reads**, kể cả khi primary vẫn khỏe. Khi client chuyển từ primary vừa thấy 43 sang replica đang giữ 42, nó có thể vi phạm **monotonic reads** nếu không truyền ngưỡng phiên bản.

### 8.1. Các thuật ngữ cần biết

| Thuật ngữ | Vai trò |
| --- | --- |
| **Replication offset** | Vị trí trong luồng replication mà một node đã xử lý/ghi nhận theo giao thức |
| **Replication ID** | Định danh lịch sử replication để xác định tính tương thích khi tiếp tục đồng bộ |
| **Replication backlog** | Vùng lưu lịch sử luồng để replica mất kết nối ngắn có thể bắt kịp một phần |
| **PSYNC** | Giao thức hỗ trợ đồng bộ phần còn thiếu khi điều kiện cho phép |
| **Partial resynchronization** | Replica nhận phần luồng còn thiếu, không cần tải lại toàn bộ dữ liệu |
| **Full resynchronization** | Replica nhận một bản dữ liệu nền đầy đủ rồi áp dụng luồng write tiếp nối |

**Replication offset không phải version của product.** Nó biểu diễn tiến độ một luồng replication; không nên lấy offset của hai node không thuộc cùng lịch sử replication để so sánh tùy tiện, và không dùng offset như thay thế `dataRevision` của database.

## 9. Khi replica reconnect: partial sync hay full sync?

Giả sử replica tạm mất kết nối với primary:

```mermaid
flowchart TD
    A["Replica reconnect"] --> B["PSYNC: gửi replication ID và offset đã biết"]
    B --> C{"Primary còn lịch sử tương thích trong backlog?"}
    C -->|Có| D["Partial resync: truyền phần luồng còn thiếu"]
    C -->|Không| E["Full resync: tạo/chuyển snapshot nền"]
    D --> F["Replica catch up đến offset hiện hành"]
    E --> G["Nạp dataset và áp dụng write buffer tiếp nối"]
    G --> F
    F --> H["Theo dõi lag và mức cho phép đọc replica"]
```

### 9.1. Partial resync: thường nhẹ hơn

Nếu primary còn đủ replication backlog và lịch sử ID/offset tương thích, replica có thể nhận những thay đổi còn thiếu mà không cần tải lại toàn bộ keyspace. Tải mạng và CPU thường thấp hơn full sync, nhưng vẫn phải xét số write tích lũy.

**Backlog size nên được định cỡ theo dữ liệu thay đổi, không chỉ số key.** Ước tính sơ bộ:

```text
requiredBacklogBytes ≈
    peakReplicationBytesPerSecond
    × expectedDisconnectionSeconds
    × safetyFactor
```

Ví dụ minh họa: primary tạo trung bình 5 MiB/s luồng replication trong khoảng bận, muốn replica có thể gián đoạn 30 giây với hệ số dự phòng 2:

```text
5 MiB/s × 30 s × 2 = 300 MiB backlog (ước tính)
```

Con số này **không phải bảo đảm partial resync**: kích thước backlog, write burst, lịch sử replication ID, vai trò node và thời gian reconnect thực tế còn quyết định. Không dùng QPS Redis trừu tượng thay cho **số byte của luồng replication**.

### 9.2. Full resync: tốn tài nguyên và thời gian

Khi backlog không đủ hoặc lịch sử replication không phù hợp, replica có thể cần full synchronization. Tùy Redis và cấu hình, quá trình này bao gồm việc tạo/chuyển snapshot dữ liệu nền (có thể dùng cơ chế diskless sync) và áp dụng các thay đổi phát sinh trong thời gian chuyển dữ liệu.

Những nguồn lực bị ảnh hưởng:

1. **Primary CPU/RAM:** tạo snapshot có thể cần fork/copy-on-write và xử lý write đang diễn ra.
2. **Network bandwidth:** chuyển phần lớn dataset, có thể lên nhiều GiB.
3. **Replica CPU/RAM/IO:** nạp dataset và bắt kịp luồng bổ sung.
4. **Thời gian lag:** replica chưa bắt kịp, không phù hợp làm nguồn đọc mới nếu yêu cầu dữ liệu gần primary.
5. **Tải ứng dụng:** nếu failover, reconfiguration, warm-up và full sync cùng diễn ra, p95/p99 có thể xấu hơn nhiều.

Đừng coi “bật thêm replica” luôn miễn phí: mỗi replica có chi phí RAM, replication bandwidth và khả năng gây áp lực lên primary khi cần full sync.

### 9.3. Đo partial/full resync trong môi trường thật

Mục tiêu không chỉ là replica reconnect được, mà là **bao lâu** nó bắt kịp, **primary có giữ SLO** trong lúc sync và **cache reads có bị trả sai** khi replica chưa sẵn sàng.

Khi chạy nhiều replica trên cùng hệ thống lưu trữ hoặc mạng, hãy kiểm thử tình huống **nhiều replica full sync đồng thời**: aggregate bandwidth/IO có thể là nút thắt thay vì từng replica riêng lẻ.

## 10. Failover: có thể mất write Redis đã từng được ACK

Đây là kịch bản quan trọng nhất nếu ứng dụng kỳ vọng Redis replication giữ chính xác mọi cache update:

```mermaid
sequenceDiagram
    participant C as Cache writer
    participant P as Redis primary
    participant R as Redis replica
    participant S as Failover controller
    C->>P: SET K = V43
    P-->>C: OK
    Note over P,R: Replica chỉ mới có V42
    P--xR: Mất kết nối trước khi truyền V43
    Note over P: Primary bị sự cố
    S->>R: Promote replica thành primary mới
    C->>R: GET K
    R-->>C: V42
    Note over C: Write V43 được ACK trên primary cũ nhưng không còn trong primary mới
```

Đây là **một tình huống có thể xảy ra**, không phải khẳng định mọi failover đều mất write. Redis replication bất đồng bộ không tự cung cấp bảo đảm linearizable/durable toàn hệ thống cho mọi write mà primary đã ACK.

### 10.1. Mất cache write khác với mất database write

Nếu `V43` chỉ là **giá trị cache**, database nguồn đã commit revision 43 trước đó và đường nạp lại được bảo vệ, một cache miss có thể tải lại V43. Nhưng có hai nguy cơ:

- Primary mới vẫn giữ **V42** và trả một **cache hit stale**, không phải miss.
- L1 Caffeine hoặc replica DB có thể chứa dữ liệu cũ; nạp lại không chắc lấy được V43 nếu không kiểm tra `minRevision`/nguồn phù hợp.

Nếu Redis đang được dùng như nguồn duy nhất của một write nghiệp vụ, tình huống mất write có mức độ nghiêm trọng khác hẳn. Không suy “Redis là cache nên mọi dữ liệu Redis đều tái tạo được” nếu ứng dụng thực tế có lưu dữ liệu quan trọng tại đó.

### 10.2. Điều gì xảy ra với primary cũ khi quay lại?

Trong một cơ chế failover được điều phối, node cũ có thể cần được **reconfigure thành replica** của primary mới và đồng bộ theo lịch sử mới. Không được mặc định dữ liệu “V43 duy nhất trên primary cũ” sẽ tự được merge đúng vào primary mới như một transaction conflict-free.

Ứng dụng không nên viết tới địa chỉ primary cũ được hard-code sau failover. Đường kết nối phải theo role/cluster topology hiện hành; nếu có split-brain/partition, cần tuân thủ hợp đồng của cơ chế điều phối và giới hạn khả năng ghi sai phía.

## 11. `WAIT` và các giới hạn của xác nhận replication

Redis có lệnh `WAIT` yêu cầu chờ một số replica báo đã nhận tiến độ sao chép của những write trước đó trên **cùng kết nối client** theo hợp đồng lệnh:

```redis
# Trong một phiên kết nối tới primary:
SET product:SKU-42 "{\"revision\":43}" EX 300
WAIT 1 200
```

`WAIT 1 200` yêu cầu chờ tối đa 200 ms để ít nhất một replica xác nhận tiến độ replication liên quan. **Giá trị trả về là số replica thực sự xác nhận**, có thể nhỏ hơn số yêu cầu:

```text
SET ... -> OK
WAIT 1 200 -> 1    # đã nhận đủ số xác nhận cần theo WAIT

hoặc

WAIT 1 200 -> 0    # chưa nhận đủ trong cửa sổ chờ
```

Các con số chỉ minh họa; nếu không có replica phù hợp, lệnh cũng có thể không đạt ngưỡng. Ứng dụng **phải kiểm tra giá trị trả về** nếu định dùng ngưỡng này trong chính sách.

### 11.1. `WAIT` có phải “commit đồng thuận” không?

**Không.** `WAIT` tăng mức chắc chắn dữ liệu đã đến một số replica, nhưng không tự:

- Biến Redis thành một consensus-based store linearizable.
- Bảo đảm replica được chọn khi failover là replica đã nhận đúng write.
- Bảo đảm write đã được **fsync bền vững** trên mọi disk.
- Tạo transaction nguyên tử với database PostgreSQL/MySQL.
- Đảm bảo một replica đọc ngay sau đó đã ứng dụng đủ dữ liệu theo mọi đường routing của client.

Redis có thêm cơ chế như `WAITAOF` trong các phiên bản hỗ trợ để chờ xác nhận fsync AOF với phạm vi nhất định. Nó cũng **không thay thế** một giao thức commit liên hệ database bên ngoài hoặc làm mọi failover tuyến đọc đều linearizable. Kiểm tra phiên bản Redis, cấu hình AOF và contract của client nếu muốn dùng.

### 11.2. Cấu hình hạn chế write khi quá ít replica bắt kịp

Các tùy chọn Redis như `min-replicas-to-write` và `min-replicas-max-lag` có thể khiến primary **từ chối write** khi không có đủ replica đáp ứng ngưỡng lag. Điều này giảm một số rủi ro thiếu replica nhưng đánh đổi **availability của write** khi phân vùng mạng.

Chúng **không** biến replication thành đồng bộ hoặc bảo đảm không mất một write nào khi failover. Phải đánh giá phù hợp với Redis đang phục vụ **cache tái tạo được** hay dữ liệu cần độ bền cao.

## 12. Sentinel failover: địa chỉ primary là thông tin có thể thay đổi

Redis Sentinel có thể giám sát primary/replica và phối hợp failover theo cơ chế cấu hình. Khái quát:

```text
1. Sentinel quan sát primary không phản hồi trong cửa sổ theo dõi.
2. Các Sentinel phối hợp xác định sự cố đủ điều kiện.
3. Chọn một replica phù hợp để promote thành primary.
4. Các replica còn lại được cấu hình theo primary mới.
5. Client cần khám phá lại primary và reconnect.
```

**Quorum của Sentinel liên quan đến phát hiện lỗi/điều phối failover, không có nghĩa mỗi lệnh SET là một quorum write.** Không được gán bảo đảm durability/linearizability của một consensus data store cho Redis Sentinel chỉ từ tên “quorum”.

### 12.1. Những cửa sổ bất khả dụng thực tế

- Client kết nối primary cũ bị timeout hoặc nhận lỗi trong lúc failover.
- Một số connection pool giữ socket cũ hoặc cần thời gian refresh topology.
- Replica vừa promote có thể thiếu write cuối hoặc đang bận đồng bộ cấu hình.
- Request đọc có thể trả bản cũ nếu client cho phép replica read.
- Retry từ nhiều pod cùng đến primary mới tạo đợt **reconnect và cache miss**.

Vì vậy, “Sentinel có failover” không tương đương “API luôn phản hồi trong 5 ms”. Cần đo **detection + promotion + client reconnection + thời gian hội tụ cache**.

### 12.2. Client cần dùng cơ chế nhận diện primary phù hợp

Với Spring Data Redis/Lettuce, nên dùng cấu hình Sentinel-aware và tên master logic nếu topology đang là Sentinel. Không hard-code “IP của Redis primary cũ” vào client rồi hy vọng driver tự tìm node mới nếu không được cấu hình để làm vậy.

Ví dụ cấu hình Spring Boot theo mô hình Sentinel:

```yaml
spring:
  data:
    redis:
      sentinel:
        master: mymaster
        nodes:
          - redis-sentinel-1.example.internal:26379
          - redis-sentinel-2.example.internal:26379
          - redis-sentinel-3.example.internal:26379
      timeout: 300ms
      connect-timeout: 300ms
```

Tên host và timeout ở đây là **ví dụ minh họa**, không phải cấu hình triển khai thật; bảo mật/ACL, TLS, pooling và khả năng retry cần định nghĩa riêng. Cú pháp property phụ thuộc phiên bản Spring Boot; trong triển khai thực, phải kiểm tra binding configuration và test failover của phiên bản đang dùng.

## 13. Redis Cluster failover và di chuyển slot

Redis Cluster phân vùng dữ liệu theo **hash slot**. Mỗi master phụ trách một nhóm slot, có thể có replica. Khi node/đường mạng lỗi:

- Một số slot có thể tạm không phục vụ được tới khi topology hội tụ.
- Một replica đủ điều kiện có thể được promote theo cơ chế cluster.
- Client cần xử lý **routing/redirect** như `MOVED`, `ASK` trong tình huống liên quan đến slot/node thay đổi, tùy trạng thái và thao tác.
- Một số vùng dữ liệu còn truy cập được trong khi những slot khác bị ảnh hưởng.

**Không coi Redis Cluster là một Redis duy nhất với transaction cross-shard.** Nhiều lệnh/script nguyên tử cần các key liên quan thuộc cùng hash slot; failover của một shard không làm các shard khác có chung lịch sử commit.

### 13.1. Cache key và hash tag

```text
product:{tenant-A:SKU-42}:entry
product:{tenant-A:SKU-42}:floor
```

Hai key cùng hash tag có thể nằm cùng slot để script version/floor kiểm tra rồi ghi nguyên tử trong phạm vi Redis hỗ trợ. Nhưng nếu **mọi** sản phẩm đều dùng tag `{all-products}`, bạn có thể dồn tải vào một slot nóng. Chọn ranh giới atomic nhỏ, phù hợp phân bố.

### 13.2. Khi Cluster vừa khôi phục

Không chỉ kiểm tra “cluster_state:ok”. Cần xác nhận:

- Client nhận diện đủ các slot và node mới.
- Request tới từng vùng cache quan trọng hoạt động.
- Replication và failover còn đang gây lag hay không.
- L2 hit rate, eviction, timeout và latency đã về ngưỡng.
- Cache L1 vẫn không trả bản sai revision của các slot vừa chuyển vai trò.

“Cluster chạy lại” là mốc **hạ tầng**, còn “đường đọc đạt SLO và đúng dữ liệu” là mốc **ứng dụng**.

## 14. Đọc từ replica: giảm tải primary nhưng tăng rủi ro độ cũ

Nhiều hệ thống chọn đọc từ replica để tăng thông lượng, giảm tải primary hoặc cải thiện độ trễ theo vùng mạng. Khi replication bất đồng bộ, cách này có **đánh đổi tính mới**.

| Đường đọc | Lợi ích tiềm năng | Nguy cơ khi có restart/resync |
| --- | --- | --- |
| **Chỉ primary** | Thường bám theo trạng thái hiện hành của primary Redis tại thời điểm xử lý lệnh | Primary failover có thể mất write; Redis chưa chắc đồng bộ với DB nguồn |
| **Replica ưu tiên** | Phân tán read, giảm tải primary | Replica lag; routing có thể chuyển sang node chưa bắt kịp |
| **Replica theo vị trí địa lý** | Giảm network RTT cho ứng dụng ở xa | Network partition làm độ cũ tăng, khác biệt giữa region |
| **L1 Caffeine trước Redis** | Nhanh nhất với hit nội bộ | L1 độc lập theo pod, có thể bỏ lỡ invalidation của cả primary và replica |

Ví dụ:

```text
Request 1: GET K qua primary -> revision 43
Request 2: GET K qua replica -> revision 42

Người dùng đã đọc lùi phiên bản.
```

Nếu API yêu cầu **monotonic reads**, request sau có thể mang `minRevision=43`; khi replica trả 42, ứng dụng phải từ chối giá trị đó và đọc một nguồn đủ mới hoặc báo không thể đáp ứng trong deadline.

### 14.1. Chọn replica read theo loại dữ liệu

- **Nội dung công khai ít thay đổi:** có thể chấp nhận replica lag ngắn, kết hợp TTL và giới hạn stale.
- **Giá hiển thị chưa phải giá chốt đơn:** có thể cho phép stale theo chính sách, nhưng phải xác minh ở bước giao dịch.
- **Quyền truy cập vừa bị thu hồi, số dư, tồn kho đã cam kết:** không mặc định dùng replica lag như nguồn quyết định duy nhất.
- **Read-your-writes:** cần watermark từ lần ghi, cùng session/request context, và tuyến nguồn có thể đáp ứng ngưỡng.

Không giả định đọc từ primary Redis là **linearizable với database nguồn**. Nếu database vừa commit nhưng invalidation/update Redis chưa tới, primary Redis vẫn có thể mang bản cũ.

### 14.2. Replica reconnect không làm dữ liệu cũ lập tức biến mất khỏi L1

Một replica có thể đã bắt kịp primary, nhưng Caffeine L1 ở một pod vẫn giữ revision cũ. Việc replica đồng bộ thành công **chỉ cập nhật trạng thái Redis replica**, không gửi phép màu xóa mọi object trong JVM. Cần invalidation theo region/generation, listener event đáng tin hoặc kiểm tra ngưỡng tại đường đọc.

## 15. Cache hai tầng trong giai đoạn failover: đừng chỉ nhìn Redis

Với Caffeine L1 + Redis L2, một số trạng thái có thể cùng xuất hiện:

```text
Database:                  SKU-42 revision 43
Redis primary mới:         SKU-42 revision 42
App A / Caffeine L1:       SKU-42 revision 43
App B / Caffeine L1:       SKU-42 revision 41
```

Nếu App A nạp giá trị từ Redis mới rồi ghi đè không điều kiện vào L1, nó có thể **hạ revision từ 43 về 42**. Nếu App B hit L1 mà không kiểm tra version, nó có thể trả 41 dù nguồn đã tới 43.

### 15.1. Sử dụng version envelope cho dữ liệu cache

```json
{
  "schemaVersion": 2,
  "generation": 18,
  "dataRevision": 43,
  "loadedAt": "2026-12-05T03:00:00Z",
  "payload": {
    "sku": "SKU-42",
    "priceVnd": 1690000
  }
}
```

Đây là cấu trúc minh họa, không phải định dạng bắt buộc. Ba mốc có mục đích khác nhau:

- `dataRevision`: phiên bản dữ liệu từ nguồn có thẩm quyền.
- `schemaVersion`: cách diễn giải dữ liệu và serializer.
- `generation`: thế hệ cache/namespace còn được phép đọc sau cutover.

**`loadedAt` không thay thế data revision.** Đồng hồ các node có thể lệch, một giá trị mới tải từ replica DB chậm vẫn có timestamp nạp “rất mới” nhưng data revision cũ.

### 15.2. Quy tắc đọc có mức phiên bản tối thiểu

```text
read(K, requiredSchema, activeGeneration, minRevision):
    l1 = Caffeine.getIfPresent(K)
    if l1 matches schema/generation and l1.revision >= minRevision:
        return l1.value

    l2 = Redis.get(K)
    if l2 matches schema/generation and l2.revision >= minRevision:
        promoteToL1WithoutDowngradingRevision(l2)
        return l2.value

    source = readAuthoritativeSource(K, minRevision, withinDeadline)
    if source cannot satisfy minRevision:
        return RETRY_OR_CONSISTENCY_UNAVAILABLE

    publishOnlyIfVersionAndGenerationStillValid(source)
    return source.value
```

Đây là **mã giả**, không tự thực thi trong Caffeine/Redis. Nếu client chưa biết revision 43, `minRevision=0` không chứng minh bản 42 là mới nhất; hợp đồng mạnh hơn có thể yêu cầu đọc nguồn ở một số đường nghiệp vụ.

**Không lấy `max` giữa revision của các bản ghi khác nhau** nếu nguồn chỉ đánh số riêng từng record. Watermark phải gắn đúng key/phạm vi; consistency của một bundle nhiều khóa cần snapshot ID có ý nghĩa nghiệp vụ.

### 15.3. Lỗi mutable reference vẫn tồn tại ở L1

Caffeine thường giữ Java object theo tham chiếu. Sau khi Redis phục hồi, dữ liệu deserialize từ L2 rồi cache ở L1 có thể là một DTO chứa `ArrayList` mutable. Caller sửa list này sẽ thay dữ liệu trong L1 **mà không có write Redis nào**. Dùng immutable snapshot hoặc defensive copy ở biên cache, độc lập với kế hoạch replication/failover.

## 16. Khôi phục không được tạo “stale fill” mới

Trong lúc Redis mất kết nối, loader A đã đọc giá trị cũ từ database replica, nhưng chưa ghi được L2. Writer B commit revision mới ở database chính và phát invalidation. Khi Redis kết nối lại, A retry `SET` kết quả cũ:

```mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as Database
    participant W as Writer B
    participant R as Redis vừa phục hồi
    A->>DB: SELECT K -> revision 42
    Note over A: Chưa publish vì Redis outage
    W->>DB: COMMIT K revision 43
    W-->>R: Nâng floor/generation, invalidate K
    A->>R: Retry SET K = revision 42
    Note over R: Nếu SET vô điều kiện thì stale fill!
```

**Restart, reconnect và full resync không tự loại bỏ loader cũ còn chạy trong JVM.** Một thao tác invalidate có thể đã được thực hiện đúng nhưng loader đến muộn đưa giá trị lỗi thời trở lại, bắt đầu một TTL mới.

Một thiết kế chống ghi lùi có thể dùng:

```text
cacheEntry(K) = {payload, dataRevision, generation}
floorRevision(K) = revision tối thiểu đã biết sau commit

onCommittedUpdate(K, revision 43):
    publish durable invalidation intent
    atomically in Redis when reachable:
        floorRevision(K) = max(existingFloor, 43)
        delete entry nếu entry.revision < 43

onLateCacheFill(K, revision 42):
    atomically check:
        42 >= floorRevision(K)?
        42 >= cachedRevision(K)?
        generation còn hiệu lực?
    nếu không => reject, không PUT
```

Một script Lua trên Redis hoặc cơ chế CAS phù hợp có thể thực hiện so sánh-ghi nguyên tử trong **cùng Redis server/hash slot**. Nhưng:

1. Floor có thể bị mất khi Redis restart không có persistence, khi eviction hoặc khi failover chọn replica chưa nhận update. **Không xem fence chỉ lưu trong Redis không bền là bằng chứng vĩnh viễn của commit database**.
2. Vẫn có khoảng thời gian **DB commit xong nhưng event/floor chưa tới Redis**.
3. Nếu một pod không nhận được generation mới vì network partition, nó có thể tiếp tục trả L1 cũ.
4. Redis Lua không làm database và Redis thành một transaction nguyên tử.

Với nghiệp vụ cần read-your-writes, truyền ngưỡng revision từ commit tới request hoặc đọc nguồn thẩm quyền để chặn bản cũ ngay cả khi Redis chưa hội tụ.

## 17. Tính tải database khi Redis mất dữ liệu

Một nguồn cache lạnh có thể làm **số lượt tải nguồn tăng gấp nhiều lần**.

Giả sử một API có các số liệu minh họa:

```text
Peak API request rate Q = 2.000 request/s
L1 conditional hit rate bình thường = 60%
L2 hit rate trên số miss L1 = 90%
Single-flight chưa được tính, mỗi miss L2 nạp một lần
Mỗi loader tạo 2 SQL queries ở database

Khi Redis khỏe:
  L1 miss = 2.000 × (1 - 0,60) = 800 request/s
  L2 miss = 800 × (1 - 0,90)   = 80 loader/s
  DB operations = 80 × 2       = 160 query/s

Khi Redis L2 trống nhưng L1 còn ấm:
  L1 miss = 800/s
  L2 miss có thể gần 800/s trong thời gian đầu
  DB operations có thể gần 1.600 query/s

Khi cả L1 và L2 đều lạnh:
  L1 miss ≈ 2.000/s
  DB operations lý thuyết ≈ 4.000 query/s

Mức tải DB giai đoạn đầu so với bình thường:
  4.000 / 160 = 25 lần
```

Đây là **mô hình giả định**, không phải benchmark. Thực tế có thể bớt tải nhờ single-flight/batching/L1 còn nóng, hoặc tăng vì retry, replica lag, query fan-out và nhiều pod cùng preload.

### 17.1. Vì sao không thể chỉ “tăng connection pool”?

Nếu database an toàn ở 400 query/s tại p99 mục tiêu nhưng cold-cache đòi 4.000 query/s, số kết nối tăng gấp mười **không tạo thêm CPU/IO capacity**. Ngược lại, query chờ có thể tích lũy, tăng memory/thread/lock contention và gây timeout lan sang giao dịch.

**Queue chỉ chuyển tải theo thời gian.** Nếu đầu vào duy trì cao hơn năng lực xử lý, queue sẽ tăng vô hạn nếu không có giới hạn nhận việc hoặc giảm nhu cầu.

### 17.2. Ngân sách tải theo nguồn

Giả sử `Q_safe_DB=400` SQL query/s được đo bằng load test ở mức SLO:

| Nhóm công việc | Ngân sách minh họa |
| --- | ---: |
| Giao dịch và tác vụ quan trọng, không cache | 150 query/s |
| Cache miss từ request thật | 170 query/s |
| Warm-up/refresh background | 50 query/s |
| Headroom | 30 query/s |
| **Tổng** | **400 query/s** |

Các số chỉ minh họa. Để thực thi được, cần quy đổi **SQL query/loader** và giám sát traffic từ mọi service. Một semaphore 20 loader ở **mỗi pod** không bảo đảm toàn cụm dưới 400 query/s nếu có 30 pod; cần quota theo cụm hoặc điều phối phía nguồn.

## 18. Single-flight, bounded loaders và warm-up theo đợt

Khi L2 lạnh, nhiều request cùng đọc một hot key có thể gây **cache stampede**:

```text
10 pod × 100 request cùng K ≠ 1.000 loader bắt buộc

Nhưng cũng không tự bằng 1 loader:
  Single-flight trong mỗi JVM có thể giảm còn tối đa khoảng 10 loader,
  còn coordination phân tán và điều kiện version quyết định further coalescing.
```

Một chiến lược thực tế kết hợp:

1. **Single-flight theo khóa** trong mỗi JVM để gộp các request đang chờ cùng dữ liệu.
2. **Giới hạn concurrency loader** để không mở vô hạn query/connection.
3. **Rate limit/QPS quota** để nguồn không bị dồn tải ngay cả khi loader rất nhanh.
4. **Bounded queue và deadline** để loại bỏ công việc quá hạn.
5. **Hot-set warm-up** ưu tiên khóa có nhiều lượt đọc/chi phí miss cao.
6. **Chống ghi lùi bằng version/fencing** khi nhiều loader cạnh tranh và failover.
7. **Backoff + jitter** cho retry, không cho phép nhiều pod cùng refresh mọi khóa ngay.

### 18.1. Warm-up phải tách critical và background

```mermaid
flowchart TD
    A["Redis kết nối lại / namespace mới"] --> B["Xác minh role, topology và tình trạng load"]
    B --> C["Nạp critical hot set trong source quota"]
    C --> D{"Đạt ngưỡng phục vụ đã định?"}
    D -->|Có| E["Mở/ramp traffic theo đợt"]
    D -->|Chưa| F["Giữ degraded hoặc chưa ready theo hợp đồng"]
    E --> G["Background warm-up có bounded concurrency/rate"]
    F --> G
    G --> H["Theo dõi hit rate, p99 và DB query/s"]
    H --> I{"Nguồn còn headroom?"}
    I -->|Có| J["Tăng dần warm-up nếu cần"]
    I -->|Không| K["Giảm tốc hoặc dừng background load"]
```

Nếu Redis được dùng chung và đã có những khóa hợp lệ, **không tự `FLUSHALL` để warm lại**. Kiểm tra các khóa/namespace cần thiết và chỉ nạp mục thiếu hoặc không đạt revision/generation.

### 18.2. Một bản đồ mức độ ưu tiên

| Nhóm dữ liệu | Hành động khi cache vừa phục hồi |
| --- | --- |
| Tính đúng đắn cực quan trọng | Đọc/kiểm chứng ở nguồn có thẩm quyền; fail-closed nếu không thể xác minh |
| Hot keys công khai có thể tái tạo | Preload có quota; request thật có thể dùng stale trong hard limit đã duyệt |
| Khóa ít dùng | Lazy load khi request tới, không prewarm hàng loạt |
| Giá trị schema/generation cũ | Không publish như data mới; dọn có kiểm soát |
| Dữ liệu cá nhân/tenant | Giữ key scope và quyền; không warm vào cache chung sai phân vùng |

## 19. Readiness, liveness và mốc “phục hồi”

Một ứng dụng không nhất thiết phải đợi **toàn bộ cache ấm** mới được phục vụ. Cần xác định rõ:

- **Liveness:** process có còn hoạt động không; không nên lặp restart vô hạn chỉ vì Redis tạm lạnh.
- **Readiness:** có đủ điều kiện nhận request theo hợp đồng hiện tại? Có thể cần Redis reachable, nhóm critical warmed hoặc một fallback nguồn an toàn.
- **Degraded readiness:** một số chức năng công khai có thể chạy nhưng checkout/quyền truy cập bị hạn chế theo chính sách.
- **Recovery complete:** không chỉ kết nối thành công mà còn đáp ứng p95/p99, lỗi, tỷ lệ dữ liệu đúng và tải DB/Redis mục tiêu.

Ví dụ:

```text
Startup pod:
  1. Khởi tạo app và kiểm tra cấu hình.
  2. Kiểm tra Redis client có route đúng không.
  3. Nếu cần, nạp 100 critical keys có timeout 5 giây.
  4. Bật readiness hoặc degraded theo kết quả.
  5. Warm phần còn lại có source quota, không block vô hạn.
```

Đây là một **ví dụ chính sách**, không phải giá trị chuẩn. Nếu Redis là cache tăng tốc thuần túy và DB còn đủ capacity, app có thể ready dù Redis tạm không truy cập được. Nếu mọi request bắt buộc dùng Redis cho session/quyền, chính sách readiness khác hẳn.

## 20. Spring Data Redis và Lettuce: reconnect không phải nhất quán

Trong Java, client như Lettuce (thường được Spring Data Redis sử dụng theo cấu hình phù hợp) có khả năng quản lý kết nối và hỗ trợ topology khi được cấu hình đúng. Nhưng ứng dụng phải tự định nghĩa **hành vi khi lệnh lỗi, timeout hoặc kết quả chưa đạt version**.

### 20.1. Ba tình huống khác nhau ở `RedisTemplate`

1. `get` trả null khi key không tồn tại: cache miss hợp lệ.
2. `get` ném lỗi kết nối/timeout: Redis không truy cập được hoặc lệnh không hoàn thành xác định.
3. `get` trả value có `revision 42` nhưng request cần `revision 43`: cache hit về mặt key nhưng **không hợp lệ về tính mới**.

**Không gộp cả ba thành “cache miss nên cứ đọc DB không giới hạn”.** Tình huống 2 cần circuit breaker/timeout/quota fallback; tình huống 3 cần chính sách consistency, còn tình huống 1 chỉ là lazy load bình thường.

### 20.2. Wrapper đọc có giới hạn tải nguồn

```java
import com.github.benmanes.caffeine.cache.Cache;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;
import java.util.concurrent.Semaphore;

final class ProductCacheReader {
    private final Cache<String, VersionedProduct> l1;
    private final StringRedisTemplate redis;
    private final ProductRepository repository;
    private final Semaphore sourceSlots = new Semaphore(12);

    ProductCacheReader(
            Cache<String, VersionedProduct> l1,
            StringRedisTemplate redis,
            ProductRepository repository) {
        this.l1 = l1;
        this.redis = redis;
        this.repository = repository;
    }

    ProductView read(String sku, long minRevision) {
        // Ví dụ dành cho dữ liệu công khai; key thật còn có tenant/schema.
        String key = "product:s2:g18:" + sku;
        VersionedProduct local = l1.getIfPresent(key);
        if (usable(local, minRevision)) {
            return local.value();
        }

        try {
            String json = redis.opsForValue().get(key);
            if (json != null) {
                VersionedProduct shared = decode(json); // domain mapper riêng
                if (usable(shared, minRevision)) {
                    // Giả định code publish L1 không được hạ version.
                    promoteToL1IfNotOlder(key, shared);
                    return shared.value();
                }
            }
        } catch (DataAccessException redisFailure) {
            recordRedisUnavailable(redisFailure);
            // Lỗi Redis khác với key không tồn tại.
        }

        return loadSourceWithBudget(sku, minRevision);
    }

    private ProductView loadSourceWithBudget(String sku, long minRevision) {
        if (!sourceSlots.tryAcquire()) {
            throw new FallbackOverloadedException("No source capacity");
        }
        try {
            VersionedProduct fresh =
                repository.readAuthoritativeWithTimeout(sku);
            if (fresh.dataRevision() < minRevision) {
                throw new ConsistencyUnavailableException(
                    "Source behind required revision");
            }
            // Không SET Redis vô điều kiện sau failover:
            // Đường publish cần version/generation fence riêng.
            return fresh.value();
        } finally {
            sourceSlots.release();
        }
    }

    private boolean usable(VersionedProduct v, long minRevision) {
        return v != null
            && v.schemaVersion() == 2
            && v.generation() == 18
            && v.dataRevision() >= minRevision;
    }
}
```

**Đây là ví dụ kiến trúc, không phải class chạy độc lập:** `VersionedProduct`, `ProductView`, `ProductRepository`, `decode`, `promoteToL1IfNotOlder`, `recordRedisUnavailable` và các exception là thành phần do ứng dụng định nghĩa. Nó minh họa **phân biệt Redis failure với miss, kiểm soát quota nguồn và version**.

Giới hạn bắt buộc hiểu:

- `Semaphore(12)` chỉ giới hạn loader **trong một JVM**. 20 pod vẫn có thể tới 240 loader đồng thời, chưa kể service khác.
- `tryAcquire` từ chối ngay khi không còn slot; endpoint cần mapping lỗi/fallback theo SLO.
- Timeout của Redis và JDBC/HTTP client phải được cấu hình **ở driver**, không chỉ timeout request HTTP.
- Không có single-flight trong snippet; production có thể thêm theo khóa để giảm tải trùng.
- Không tự cache dữ liệu từ nguồn **sau khi đọc xong** nếu chưa kiểm soát stale fill và generation.
- Nếu dữ liệu/endpoint có hợp đồng đòi bản mới nhất chứ không chỉ `minRevision`, phải chọn tuyến đọc/phiên bản đáng tin phù hợp; snippet không tự cấp linearizability.

### 20.3. Cấu hình client theo topology

| Topology | Cấu hình client cần hiểu |
| --- | --- |
| **Standalone** | Một endpoint Redis; reconnect đúng host, có timeout và pool/connection limit |
| **Sentinel** | Tên logical master và danh sách Sentinel; khám phá primary mới khi failover |
| **Cluster** | Client cluster-aware, cập nhật slot map, xử lý redirect/topology |
| **Replica reads** | Read preference và giới hạn stale; không chọn replica chỉ vì gần hơn nếu request cần revision mới |

**Không nên cấu hình standalone tới một địa chỉ primary cụ thể** trong khi hạ tầng thực tế dùng Sentinel/Cluster và có thể đổi node sau failover. Với Spring Cache `@Cacheable`, policy lỗi cache phụ thuộc cache manager và error handling; annotation **không tự bảo đảm failover transparency, distributed single-flight hoặc version fences**.

## 21. Kiểm tra trạng thái Redis bằng lệnh chỉ đọc

Trong một đợt sự cố, ưu tiên bắt đầu bằng **các lệnh quan sát**, không thay đổi topology/dữ liệu của production trước khi hiểu nguyên nhân.

```redis
PING
ROLE
INFO server
INFO replication
INFO persistence
INFO stats
INFO memory
INFO clients
INFO commandstats
```

Các lệnh được gửi tới **đúng node/endpoint** theo cấu hình. Không phải lệnh nào cũng được ACL cho phép ở mọi môi trường. Ý nghĩa:

| Lệnh | Dùng để xem |
| --- | --- |
| `PING` | Node có trả lời lệnh cơ bản qua kết nối hiện tại không |
| `ROLE` | Vai trò primary/replica và một số thông tin replication |
| `INFO replication` | Role, replica link, offsets/backlog và tiến độ sync |
| `INFO persistence` | Loading, trạng thái RDB/AOF, thời gian/trạng thái lưu bền |
| `INFO stats` | Tổng hit/miss tại Redis, expired/evicted keys, lệnh và lỗi tùy phiên bản |
| `INFO memory` | RAM, fragmentation, eviction pressure |
| `INFO clients` | Số client, blocked clients, giới hạn kết nối |
| `INFO commandstats` | Số lượng/thời gian các loại lệnh theo khả năng thống kê |

Trong Redis Cluster:

```redis
CLUSTER INFO
CLUSTER NODES
```

Khi dùng Sentinel, thực hiện lệnh quan sát tại **đúng endpoint Sentinel**, ví dụ:

```redis
SENTINEL masters
SENTINEL replicas mymaster
```

Các lệnh ví dụ không nên chạy mù trên mọi node mà không hiểu topology; đặc biệt, không dùng lệnh thay role/clear dữ liệu làm bước “kiểm tra”.

### 21.1. Các trường cần hiểu, không học thuộc tên cứng

- `master_link_status`: replica có còn liên lạc với primary không.
- `master_sync_in_progress`: đang thực hiện đồng bộ nền theo tình trạng node.
- `master_repl_offset` và offset ở replica: giúp phân tích tiến độ trong cùng lịch sử replication.
- `repl_backlog_size`, `repl_backlog_active`: kích thước/trạng thái backlog cho partial resync.
- `rdb_last_bgsave_status` và trạng thái AOF: sức khỏe persistence theo dữ liệu INFO hiện có.
- `loading`, `used_memory`, `evicted_keys`, `expired_keys`: đầu mối phân tích restore và cold misses.

Tên field/ý nghĩa chi tiết có thể thay đổi theo **phiên bản Redis và role**; một số tên lịch sử vẫn chứa chữ `slave`. Hãy dựa vào output thật và tài liệu phiên bản chạy, không so offset thô từ **hai primary không cùng lịch sử replication**.

### 21.2. Vì sao `INFO keyspace_hits` không bằng hit rate ứng dụng?

Redis có thể phục vụ nhiều vùng cache và các câu lệnh nội bộ, trong khi Caffeine L1 hit không tới Redis. Do đó:

```text
App L1 hit:       không tạo GET ở Redis
App L1 miss:
  Redis L2 hit:   có thể tăng Redis keyspace_hits
  Redis L2 miss:  có thể tăng Redis keyspace_misses
```

Hit rate Redis không thay thế **hit rate theo vùng dữ liệu/endpoint** hoặc các metric source load của ứng dụng. Một Redis vừa restore có thể hit 95% nhưng vẫn phục vụ revision cũ trong một số khóa nhạy cảm.

## 22. Dashboard, cảnh báo và tiêu chí phục hồi

| Nhóm | Metric gợi ý | Câu hỏi |
| --- | --- | --- |
| Redis health | `redis_up`, reconnects, command errors | Node/đường kết nối có thật sự ổn định? |
| Recovery | `redis_loading`, RDB/AOF status, restore duration | Có đang load dữ liệu? Disk có lỗi/đầy? |
| Replication | link state, lag bytes/time, full/partial sync events | Replica có bắt kịp không, full sync có thường xuyên? |
| Failover | failover count/duration, role transitions | Client mất phục vụ bao lâu trong một đợt chuyển role? |
| Cluster | slot coverage, redirect/error counts | Những vùng key quan trọng có thể truy cập? |
| Cache L1/L2 | hit/miss theo tầng và region | Lạnh ở JVM, Redis hay cả hai? |
| Source | DB/API query rate, pool wait, p95/p99, errors | Cache loss có kéo theo source outage không? |
| Freshness | stale age, minRevision rejects, generation mismatch | Có trả dữ liệu lùi hoặc quá cũ không? |
| Fencing | stale fills rejected, floor/version mismatch | Loader cũ đã bị chặn phù hợp chưa? |
| Warm-up | hot keys loaded, queue depth, source quota usage | Phục hồi đang tiến triển hay bị kẹt? |
| User impact | API success/error, p95/p99, degraded duration | Người dùng chịu ảnh hưởng gì? |

Các tên metric là **gợi ý quan sát**, không phải tất cả Redis/Caffeine/Spring Boot đều xuất sẵn. Không gắn từng cache key hoặc user ID vào label time-series gây cardinality cao; dùng cache region, tier, role, app version và trạng thái lỗi.

### 22.1. Ba thời gian phục hồi nên đo riêng

1. **Redis service recovery time:** từ lỗi tới khi endpoint/role/topology phục vụ lệnh.
2. **Cache effectiveness recovery time:** từ lỗi tới khi L1/L2 hit rate và DB load trở về mục tiêu.
3. **Data correctness recovery time:** từ lỗi tới khi version/generation/invalidation giữa các tầng đáp ứng hợp đồng.

Ba khoảng này có thể khác nhau đáng kể. Việc `PING` thành công sớm chỉ giải quyết một phần thứ nhất.

### 22.2. RTO và RPO của cache

- **RTO (Recovery Time Objective):** mục tiêu thời gian phục hồi chức năng/hiệu năng sau sự cố.
- **RPO (Recovery Point Objective):** mức mất thay đổi đã ghi được phép chấp nhận trong khôi phục.

Với cache thuần, có thể chấp nhận mất **toàn bộ cache entries** (RPO cache rất rộng) nếu còn database nguồn; nhưng vẫn phải bảo vệ **tính đúng đắn** và **RTO của API**. Không được dùng RPO cache rộng để biện minh cho trả dữ liệu sai nghiệp vụ sau failover.

Với session, token revocation hoặc counter quan trọng đặt trong Redis, RPO có thể là yêu cầu nghiêm ngặt hơn; đừng gom vào cùng mức chấp nhận mất cache sản phẩm.

## 23. Runbook khôi phục an toàn

### Pha A — Xác nhận tình trạng, tránh khuếch đại lỗi

1. Xác định là **Redis restart, lost keyspace, failover, replica resync hay network partition**.
2. Khoanh vùng: một node, một slot, toàn cluster, một region hay chỉ một pool client?
3. Quan sát `ROLE`, `INFO replication/persistence`, lỗi client và metrics DB trước khi hành động.
4. Bảo vệ database bằng rate limit, concurrency limit, circuit breaker và queue hữu hạn.
5. Giảm/tạm dừng **background refresh/warm-up** nếu nguồn đã gần bão hòa.

### Pha B — Phục hồi hạ tầng có kiểm soát

1. Dùng quy trình vận hành riêng cho topology **standalone/Sentinel/Cluster**.
2. Xác minh node có vai trò đúng, các replica liên kết và các slot cần thiết có route.
3. Quan sát RDB/AOF load, disk IO, RAM và full sync trước khi mở quá nhiều traffic.
4. Kiểm tra client có reconnect/refresh topology đúng và timeout không tích lũy vô hạn.
5. Tránh thao tác phá dữ liệu như `FLUSHALL`, `FLUSHDB`, xóa file persistence hoặc buộc failover nhiều lần nếu chưa được phê duyệt theo runbook.

### Pha C — Phục hồi cache và kiểm soát tính mới

1. Kiểm tra schema/generation hiện hành và những vùng dữ liệu còn hợp lệ.
2. Nạp **critical hot set** theo quota nguồn, không tải toàn database nếu không cần.
3. Những endpoint quan trọng xác minh từ nguồn; không trả cache stale ngoài hợp đồng.
4. Replay/reconcile invalidation bị lỡ nếu dùng outbox hoặc event log bền vững.
5. Áp version/fencing để kết quả nạp cũ không ghi đè bản mới.
6. Ramp traffic hoặc background warm theo p99, nguồn còn headroom và tỷ lệ miss.

### Pha D — Xác nhận đã thật sự hồi phục

1. Redis/replica có đúng role, sync state và lỗi lệnh trong ngưỡng không?
2. Đường đọc hot keys có phục vụ đúng schema/revision/generation không?
3. Hit rate theo tầng, DB QPS và API p95/p99 có trở về SLO không?
4. L1 từng offline có bắt kịp invalidation/generation không?
5. Có source load, retry backlog hoặc full sync tiếp tục gây đỉnh tải không?
6. Ghi lại thời gian RTO thực, tải nguồn đỉnh và nguyên nhân root cause cho lần sau.

**Một runbook thành công phải kết thúc bằng trạng thái ứng dụng đạt hợp đồng**, không phải chỉ “Redis đã lên”.

## 24. Diễn tập có kiểm soát: restart, failover, resync, outage

Không kiểm thử bằng cách phá Redis production dùng chung hoặc xóa dữ liệu của dịch vụ khác. Sử dụng **môi trường tách biệt hoặc namespace kiểm thử**, traffic replay và fault injection có khả năng khôi phục.

### 24.1. Restart không persistence

```text
Setup:
  Redis test có dữ liệu cache tái tạo được.
  Persistence tắt ở riêng instance test.
  L1 và DB test đã sẵn.

Action:
  Restart Redis test; không giữ data trong RAM.

Assert:
  Redis có thể trở lại với keyspace lạnh.
  Ứng dụng phân biệt cache MISS với lỗi kết nối.
  Source loader bị giới hạn trong quota.
  Hot set hồi phục và API đáp ứng degraded policy.
```

### 24.2. Restart có RDB/AOF và TTL

```text
Setup:
  Key A có TTL dài, key B chỉ có TTL 10 giây.
  Tạo persistence test hợp lệ.

Action:
  Dừng Redis test lâu hơn 10 giây; restart.

Assert:
  Không tự kỳ vọng key B còn TTL mới 10 giây.
  Các key quá hạn không được xem như hit hợp lệ.
  Dữ liệu còn lại đúng namespace/schema/version dự kiến.
  Đo restore duration, CPU/disk và lượng miss sau phục hồi.
```

### 24.3. Replica mất liên lạc: partial và full resync

```text
Case partial:
  Ngắt replica ngắn trong lúc primary có write vừa phải.
  Backlog được cấu hình đủ trong test.
  Reconnect, ghi nhận partial resync và thời gian catch-up.

Case full:
  Ngắt đủ lâu hoặc tạo điều kiện backlog không còn phù hợp.
  Reconnect, ghi nhận full resync và resource peak.

Assert:
  Có khả năng phân biệt partial/full bằng observability.
  Primary phục vụ trong ngưỡng SLO đã định.
  Replica read không được coi là fresh trước khi đạt ngưỡng.
```

Không nên khẳng định test full sync **chắc chắn xảy ra** chỉ dựa vào vài giây chờ; cần kiểm tra replication ID/offset/backlog và topology thực tế.

### 24.4. Primary failover khi replica chậm

```text
Primary đã ACK Redis cache write V43.
Replica chưa nhận V43 (giữ V42).
Giả lập primary mất và failover theo môi trường test.

Assert:
  Client nhận biết role/topology mới.
  Nếu cache quay về V42, ứng dụng không trả 42
  cho request yêu cầu minRevision 43.
  DB nguồn vẫn giữ revision đúng theo transaction.
  Cache được sửa lại bằng nạp hợp lệ, không ghi lùi.
```

Đây là **fault test của một rủi ro có thể xảy ra**, không nên mô phỏng mất dữ liệu thật trong môi trường dùng chung hoặc cố tình phá primary production.

### 24.5. Reconnect đồng thời của nhiều pod

```text
20 pod mất Redis trong 30 giây.
Redis trở lại; các pod bắt đầu retry và warm.

Assert:
  Connection/retry storm nằm trong cấu hình giới hạn.
  Warm-up không chiếm hết DB/API quota.
  Không có queue vô hạn; request hết deadline được xử lý.
  L2 hit rate cải thiện và p99 hội tụ.
```

### 24.6. Loader đến muộn sau invalidate

```text
F1 đọc DB revision 42, bị giữ trước Redis SET.
Writer COMMIT revision 43 và nâng generation/floor.
Redis được restart/reconnect, F2 nạp revision 43.
Cho F1 tiếp tục.

Assert:
  F1 không ghi đè dữ liệu 43 bằng 42 trong phạm vi cam kết.
  Số late stale fill bị từ chối được ghi nhận.
```

### 24.7. Caffeine L1 lệch Redis L2

```text
App A giữ revision 43 trong L1.
Redis sau failover giữ revision 42.
App B giữ revision 41 trong L1.

Assert:
  App A không hạ 43 xuống 42 khi repair L1.
  Request có minRevision 43 tới B không trả 41/42.
  Invalidation và generation được cập nhật/catch up.
```

## 25. Đánh đổi vận hành và chi phí

| Lựa chọn | Lợi ích | Đánh đổi và điều cần đo |
| --- | --- | --- |
| Không persistence cho cache tái tạo được | Ít overhead ghi disk; đơn giản hơn ở một số mô hình | Cold start toàn phần, DB/API cần năng lực phục hồi |
| RDB | Phục hồi nhiều key từ snapshot | Snapshot có thể cũ; fork/COW, disk, startup load |
| AOF | Có thể giảm phần thay đổi bị mất tùy fsync | Ghi IO, replay/rewrite và chi phí vận hành |
| Nhiều replica | HA/read throughput, cơ hội resync/failover | RAM/network, full sync, replica lag và write durability giới hạn |
| Replication backlog lớn hơn | Tăng cơ hội partial resync sau đứt mạng | Tốn thêm memory, cần ước lượng theo byte/s và downtime |
| Đọc replica | Phân phối read load | Stale reads, read regression; cần watermark/policy |
| Caffeine L1 trước Redis | Giảm network latency/QPS Redis | Mỗi pod có bản riêng, invalidation phức tạp |
| Warm hot set | Giảm cold misses sớm | Tải nguồn lúc phục hồi; cần quota và đúng khóa |
| Source fallback | Duy trì một phần API khi Redis lỗi | Có thể làm DB outage nếu không giới hạn |
| Strong freshness check | Chặn bản cache cũ | Tăng latency, thêm tuyến xác thực và khả năng fail-closed |

### 25.1. Không chỉ so chi phí RAM Redis với disk persistence

Một đánh giá TCO nên bao gồm:

```text
TotalCost ≈
    Redis compute + memory
  + replication network + disk persistence
  + Redis operations/monitoring
  + DB/API capacity reserve cho cache loss
  + chi phí outage/recovery và tác động SLO
```

Nếu Redis restart ít xảy ra nhưng mỗi lần khiến DB quá tải và hỏng các giao dịch quan trọng, chi phí **dự phòng và khôi phục** có thể lớn hơn chi phí bật persistence/replica phù hợp. Ngược lại, bật AOF nặng cho một cache dễ tái tạo có thể tiêu tốn IO mà không cải thiện đáng kể khả năng phục vụ.

## 26. Những nhầm lẫn phổ biến

| Nhận định sai | Điều đúng hơn |
| --- | --- |
| “Redis `PING` được là cache phục hồi hoàn tất.” | Chỉ biết endpoint phản hồi; chưa biết keyspace, lag, hit rate và freshness. |
| “Redis restart lúc nào cũng xóa hết key.” | Phụ thuộc persistence và tình trạng file; có thể còn khóa hoặc trạng thái cũ. |
| “Có RDB/AOF là giữ mọi write.” | Có cửa sổ mất thay đổi và rủi ro IO/failure theo cấu hình. |
| “TTL được reset sau restart.” | Expiration bám theo thời gian hết hạn; key có thể đã quá hạn trong lúc server dừng. |
| “Replica luôn giống primary khi primary ACK.” | Replication thường bất đồng bộ, replica có thể lag. |
| “Failover không bao giờ mất write đã ACK.” | Replica được promote có thể chưa nhận write cuối. |
| “`WAIT` là commit quorum tuyến tính mạnh.” | Đợi replica ACK luồng replication; không có bảo đảm consensus/DB transaction. |
| “Sentinel quorum nghĩa là mọi SET được quorum commit.” | Quorum của Sentinel dùng cho phát hiện/điều phối failover, không phải xác nhận từng write. |
| “Đứt replica là reconnect sẽ chỉ tải phần thiếu.” | Nếu backlog/lịch sử không đủ thì cần full resync. |
| “Full sync miễn phí khi thêm replica.” | Có chi phí RAM, CPU, IO và mạng. |
| “Replica đã sync xong thì mọi L1 tự mới.” | Caffeine L1 trong từng JVM không tự invalidated. |
| “Redis sau failover luôn trả miss nếu mất write.” | Có thể trả **cache hit của giá trị cũ**, nguy hiểm hơn miss. |
| “Có `maxmemory` là phục hồi không cần xét RAM.” | Restore, replication và COW có memory peak; eviction còn làm mất dữ liệu. |
| “Redis lỗi thì tất cả đọc DB là xong.” | Cache outage có thể đẩy DB vượt công suất và tạo retry storm. |
| “Warm hết database sẽ phục hồi nhanh nhất.” | Có thể làm nguồn quá tải, chèn khóa ít dùng và eviction khóa hot. |
| “Đổi Redis primary đủ để mọi request đúng.” | Cần client routing, version/invalidation, load limits và SLO ứng dụng. |

## 27. Tự kiểm tra

**Câu 1.** Redis không bật persistence và bị restart toàn phần. Vì sao cần kế hoạch định cỡ database ngay cả khi Redis khởi động lại nhanh?

**Câu 2.** Một key có TTL 60 giây được ghi lúc 12:00, Redis dừng lúc 12:00:15 rồi restart lúc 12:02. Có được coi key còn 45 giây TTL không?

**Câu 3.** Redis primary ACK `V43`, replica chưa nhận nên còn `V42`. Nếu replica được promote sau sự cố, người dùng có thể thấy gì?

**Câu 4.** `WAIT 1 200` trả về 0. Điều này có chứng minh lệnh `SET` trước đó chưa chạy hoặc đã rollback không?

**Câu 5.** Replica bị ngắt mạng 30 giây. Điều kiện nào giúp nó partial resync thay vì full resync? Backlog nên ước tính theo đơn vị nào?

**Câu 6.** Một Redis replica đã catch-up lên 43, nhưng Caffeine L1 của App B vẫn giữ 42. Replica resync có tự xóa L1 của B không?

**Câu 7.** Redis sau restore giữ key cache revision 42, database nguồn đã là 43. “Restore thành công” có chứng minh dữ liệu đúng không?

**Câu 8.** Với 2.000 request/s, L1 hit 60%, L2 conditional hit 90% và hai SQL queries mỗi miss L2, DB QPS lý thuyết bình thường là bao nhiêu? Nếu cả L1/L2 lạnh thì bao nhiêu trước coalescing?

**Câu 9.** Vì sao một Redis L2 `GET` timeout khác với `GET` thành công trả null? Có nên cho cả hai nhánh bypass nguồn không giới hạn không?

**Câu 10.** Loader cũ đã đọc revision 42 trước Redis outage. Writer commit revision 43, sau đó loader cũ reconnect và `SET` 42. Làm sao ngăn lỗi?

**Câu 11.** Vì sao không nên chỉ nhìn `keyspace_hits` của Redis để kết luận cache ứng dụng đã phục hồi?

**Câu 12.** Khi Redis Cluster một slot bị failover, client cần làm gì? Có được coi tất cả slot cùng có một transaction nguyên tử không?

**Câu 13.** Redis báo healthy, nhưng DB query/s vẫn gấp 10 lần và API p99 vượt SLO. Có thể tuyên bố kết thúc incident không?

**Câu 14.** Nếu source chỉ chịu 400 query/s an toàn, cold-cache tạo nhu cầu 4.000 query/s, tăng queue vô hạn có giải quyết được không?

### Đáp án gợi ý

1. Redis có thể trở lại với keyspace rỗng, mọi miss dồn xuống nguồn; cần quota, warm-up, fallback và dự phòng.
2. **Không.** Key đã vượt thời hạn expiration khi Redis dừng, không được reset TTL vì restart.
3. Có thể thấy `V42` dù primary cũ đã ACK `V43`; cần policy version/freshness và khôi phục từ nguồn nếu Redis là cache.
4. **Không.** `SET` có thể đã chạy; `WAIT` chỉ chưa đạt số replica xác nhận trong thời gian chờ.
5. Primary cần giữ lịch sử replication ID/offset tương thích và đủ backlog; ước tính theo **bytes/giây × thời gian ngắt**, có headroom.
6. **Không.** L1 của từng JVM cần invalidation/catch-up hoặc kiểm tra version riêng.
7. **Không.** Persistence phục hồi trạng thái Redis theo file/luồng, không xác minh trạng thái mới nhất của database.
8. Bình thường: `2.000 × 0,40 × 0,10 × 2 = 160 SQL/s`. Hai tầng lạnh: `2.000 × 2 = 4.000 SQL/s` trong mô hình lý tưởng.
9. Timeout là lỗi kết nối/trạng thái thực thi không rõ; null là miss hợp lệ; cả hai đường fallback phải có quota và error policy rõ.
10. Dùng revision/generation floor và điều kiện publish nguyên tử, tránh stale fill; không chỉ `SET NX` hoặc TTL.
11. Redis không thấy hit Caffeine L1, có thể gộp nhiều namespace, và hit không chứng minh revision đúng; cần metric theo tầng, nguồn, API và freshness.
12. Dùng client cluster-aware cập nhật topology/redirect; Redis Cluster không tạo atomic transaction tùy ý qua nhiều shard.
13. **Không.** Recovery ứng dụng phải đáp ứng hit rate, nguồn, p99/error và consistency contract.
14. **Không.** Queue chỉ tích lũy công việc khi arrival rate vượt service rate; cần admission/quota, coalescing, fallback/degrade hoặc tăng công suất thật.

## 28. Checklist trước production

- [ ] Đã xác định Redis là **cache tái tạo được** hay có lưu state quan trọng không thể mất.
- [ ] Biết topology thật: standalone, Sentinel, Cluster; primary/replica và read routing.
- [ ] RDB/AOF và fsync được chọn theo RPO/RTO, chi phí IO/RAM và khả năng nguồn tái tạo cache.
- [ ] Có phép thử restart với persistence bật/tắt; xác minh TTL và schema/generation sau restore.
- [ ] Theo dõi offset/backlog, link status, full/partial resync và độ trễ replica.
- [ ] Không xem `WAIT`/replication ACK như một transaction đồng thuận với database.
- [ ] Client nhận đúng primary/slot sau failover và có timeout/retry hữu hạn.
- [ ] L1 Caffeine và L2 Redis có chính sách invalidation/version/catch-up.
- [ ] Các request quan trọng có minRevision/nguồn có thẩm quyền khi cần read-your-writes.
- [ ] Loader đến muộn sau restart không được ghi lùi revision/generation.
- [ ] Source fallback có single-flight, concurrency/rate limit, bounded queue và deadline.
- [ ] Warm-up tập hot keys theo quota, không nạp toàn bộ không phân biệt ưu tiên.
- [ ] Readiness/liveness được thiết kế theo SLO và tình trạng cache; không restart loop vô hạn.
- [ ] Dashboard phân biệt **service recovery**, **hit-rate recovery** và **correctness recovery**.
- [ ] Diễn tập failover, replica lag, full sync, network partition và reconnect đồng thời.
- [ ] Runbook không yêu cầu `FLUSHALL`/phá dữ liệu production để chẩn đoán.
- [ ] Đã ghi nhận chi phí của replica, persistence, DB reserve và recovery time.

**Kết luận:** Trong **DATA_CACHING**, Redis phân tán có thể giúp giảm độ trễ và tải nguồn rất lớn, nhưng **restart, restore, replica resynchronization và failover là những sự kiện có tác động khác nhau**. RDB/AOF quyết định khả năng phục hồi keyspace và chi phí IO; PSYNC/backlog quyết định việc đồng bộ một phần hay toàn phần; replication bất đồng bộ nghĩa là replica có thể trễ và failover có thể làm lộ lại giá trị cũ. Vì vậy, một chiến lược production cần kết hợp **client topology awareness, TTL/invalidation đúng, version/fencing, giới hạn tải nguồn, hot-set warm-up, metric và diễn tập lỗi**. Chỉ khi Redis chạy lại *và* dữ liệu cache đáp ứng hợp đồng, API trở về SLO và database không bị quá tải, ta mới có thể coi quá trình phục hồi đã hoàn tất.
