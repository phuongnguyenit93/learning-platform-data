# Cache failover, persistence và giới hạn độ bền dữ liệu trên Alibaba Cloud

> **Chương:** Cache và cơ sở dữ liệu NoSQL  
> **Mô-đun:** `CLOUD_PROVIDERS_ALIBABA`  
> **Bối cảnh:** Xây dựng và vận hành ứng dụng Java/Spring Boot trên Alibaba Cloud với VPC, ECS/ACK/SAE, RDS, OSS, cache Redis-compatible, giám sát và kiểm soát chi phí. Bài học tập trung vào khả năng **chuyển đổi khi cache node gặp lỗi (failover)**, **cơ chế lưu trạng thái (persistence)** và **giới hạn bảo đảm độ bền dữ liệu (durability)**.

## 1. Vấn đề thực tế: cache hoạt động tốt, nhưng dữ liệu vừa ghi biến mất

Một hệ thống đặt hàng sử dụng Spring Boot, Alibaba Cloud RDS for MySQL và **Tair/Redis-compatible managed cache**:

- RDS lưu **đơn hàng, thanh toán và tồn kho**.
- Cache lưu danh sách sản phẩm, phiên đăng nhập, rate-limit counter và kết quả truy vấn tốn kém.
- Một instance cache primary được thay thế sau sự cố; replica được nâng thành primary.
- API vẫn có thể truy cập cache sau vài giây hoặc lâu hơn, tùy kiến trúc/dịch vụ.
- Tuy nhiên, một số key mới ghi trước thời điểm sự cố không còn tồn tại.
- Có người kết luận: “Đã bật high availability và backup, vì sao mất dữ liệu?”

Câu trả lời quan trọng: **availability không đồng nghĩa durability**.

- **High availability (HA)** cố gắng duy trì hoặc khôi phục khả năng phục vụ.
- **Replication** nhân bản trạng thái sang nút khác, có thể **bất đồng bộ**.
- **Persistence** ghi dữ liệu từ bộ nhớ xuống lớp lưu trữ theo cơ chế và lịch cụ thể.
- **Backup/restore** là ảnh dữ liệu có thể khôi phục, nhưng thường có khoảng trễ và quy trình phục hồi riêng.
- **Business durability** yêu cầu nghiệp vụ không mất hoặc nhân đôi giao dịch đã được xác nhận; trong phần lớn thiết kế, cần hệ thống lưu trữ bền vững và giao thức xử lý phù hợp, không chỉ cache.

**Kết quả học tập:** Sau bài này, bạn có thể:

1. Phân biệt primary/replica, failover, cache miss, RPO, RTO và khả năng mất acknowledged writes.
2. Giải thích snapshot RDB, AOF, fsync, replication, backup và restore trong hệ sinh thái Redis-compatible.
3. Hiểu giới hạn của managed Tair/Redis trên Alibaba Cloud: topology, phiên bản, edition, Region, cấu hình persistence và SLA phải được kiểm chứng.
4. Phân loại dữ liệu nào có thể chỉ lưu trong cache và dữ liệu nào phải có source of truth bền vững.
5. Thiết kế Spring Boot cache-aside, TTL, invalidation, retry, timeouts và fallback an toàn qua RDS.
6. Chẩn đoán cache failover, replica lag, evictions, stale cache và cache stampede.
7. Thiết kế bài lab kiểm tra **tính sẵn sàng và khả năng mất dữ liệu** bằng số thứ tự ghi giả lập.
8. Phối hợp an toàn, observability, HA/DR, giới hạn chi phí và quy trình rollback.

**Giới hạn sản phẩm:** Alibaba Cloud cung cấp nhiều dòng dịch vụ cache/NoSQL, bao gồm các lựa chọn **Tair** và các phiên bản tương thích Redis với kiến trúc/engine khác nhau. Tính năng persistence, RDB/AOF, backup, read replica, multi-zone, failover, endpoint, command ACL, read-only access và mức durability thực tế **không đồng nhất giữa các edition/version/Region**. Các ví dụ lệnh Redis trong bài chỉ mô tả semantics của engine tương thích; không mặc định mọi lệnh/setting được mở trên managed instance.

## 2. Phân biệt sáu khái niệm thường bị gộp nhầm

| Khái niệm | Câu hỏi | Không bảo đảm |
| --- | --- | --- |
| **Cache hit** | Key có sẵn để đọc nhanh không? | Giá trị có mới nhất/đúng nghiệp vụ không |
| **Replication** | Có bản sao trạng thái ở nút khác không? | Mọi bản ghi đã ACK đều có trên replica |
| **Failover** | Khi primary hỏng có node khác tiếp quản không? | Mất 0 byte dữ liệu hoặc gián đoạn bằng 0 |
| **Persistence** | Trạng thái được ghi xuống disk/media khi nào? | Từng ghi đã ACK đều durable |
| **Backup** | Có bản dữ liệu tại một thời điểm để phục hồi không? | Phục hồi tức thời hoặc RPO=0 |
| **Disaster recovery** | Khi AZ/Region gặp thảm họa có thể phục hồi gì? | Không mất dữ liệu, không thay đổi endpoint |

### 2.1. Availability và durability đo khác nhau

- Availability: tỷ lệ thời gian có thể thực hiện các thao tác được định nghĩa theo SLO.
- Durability: mức bảo toàn dữ liệu trước lỗi process/node/disk/AZ/Region, xét **điểm nào đã báo thành công**.
- Consistency/freshness: dữ liệu đọc có khớp trạng thái nghiệp vụ gần nhất không.
- Latency: tốc độ phản hồi ở điều kiện bình thường và trong quá trình chuyển đổi.
- RTO: thời gian từ sự cố đến mức dịch vụ được khôi phục theo tiêu chí.
- RPO: khoảng mất dữ liệu tối đa chấp nhận, tính từ điểm phục hồi về thời gian.

Một hệ thống có thể failover rất nhanh nhưng mất vài ghi cuối; hoặc có backup gần nhất nhưng cần nhiều thời gian restore.

### 2.2. Định nghĩa “đã ghi thành công”

Khi một client nhận kết quả từ Redis `SET key value`, lệnh đã được node xử lý thành công theo ngữ nghĩa của cơ chế đang dùng. Nó **không mặc nhiên** chứng minh:

- Replica đã nhận update.
- Replica đã ghi xuống persistence.
- Primary đã fsync xuống thiết bị lưu.
- Backup mới nhất chứa key.
- Region DR đã có thay đổi.
- Giao dịch liên quan trong RDS đã commit.

Để đánh giá durability, luôn xác định **acknowledgement boundary** và **failure mode** cụ thể.

## 3. Kiến trúc tổng quan: Spring Boot, RDS và cache quản lý

```mermaid
flowchart LR
    Client["Client"] --> API["Spring Boot API\nECS / ACK / SAE"]
    API --> RDS[("RDS: source of truth\norders/products")]
    API --> EP["Managed cache endpoint"]
    EP --> Primary["Primary / write node"]
    Primary -. "Replication có thể bất đồng bộ" .-> Replica["Replica / standby"]
    Primary -. "Persistence nếu hỗ trợ/bật" .-> Disk["Durable medium / snapshots"]
    Replica -. "Cơ chế riêng theo edition" .-> Disk
    CacheBackup["Managed backups\nkhi hỗ trợ"] -. "Restore path" .-> EP
    API -. "Metrics/traces" .-> Obs["CloudMonitor / SLS / ARMS"]
    Primary -. "Cache metrics" .-> Obs
```

Sơ đồ là **mô hình khái niệm**, không khẳng định Tair edition nào cũng có đúng một primary, một replica, một disk hoặc một URL như hình. Cluster sharding có nhiều primary cho các hash slots; proxy/endpoint và cách backup khác nhau theo dịch vụ.

### 3.1. Quyết định kiến trúc nền tảng

Một quy tắc đơn giản nhưng hiệu quả:

> Nếu cache xóa sạch mà không thể phục hồi được tính đúng đắn nghiệp vụ từ hệ thống khác, nó đang giữ **dữ liệu gốc**, không còn chỉ là cache.

Trong đa số ứng dụng thương mại:

- **RDS** giữ order, payment ledger, inventory truth, idempotency record.
- **OSS** giữ tệp chứng từ hoặc object dài hạn.
- **Tair/Redis** tăng tốc đọc, quản lý dữ liệu tạm và một số trạng thái phân tán có mức chấp nhận rủi ro rõ ràng.
- **Message queue/outbox** giữ sự kiện cần được xử lý lại.
- Không được tự suy “lưu trong Redis và bật HA” tương đương transactional commit của RDS.

## 4. Vai trò của cache và phân loại dữ liệu theo độ bền

| Loại dữ liệu | Có thể mất khi failover? | Nguồn khôi phục | Khuyến nghị |
| --- | --- | --- | --- |
| Cache trang sản phẩm | Có, nếu có thể tính lại | RDS/OSS | TTL + cache-aside + fallback |
| Kết quả truy vấn dashboard | Có, nếu tái tạo được | RDS/warehouse | TTL + kiểm soát stampede |
| Session tạm | Tùy UX/security | Identity/session store | Đánh giá logout và auth; không mặc định vô hại |
| Rate-limit counter | Mất có thể cho phép vượt hạn mức | Không phải luôn có | Định nghĩa fail-open/fail-closed theo rủi ro |
| Shopping cart | Thường không nên mất nếu khách đã được hứa giữ | RDS/document store bền vững | Redis chỉ là cache/working set |
| Inventory available quantity | Không | RDS ledger/transaction | Không dùng cache là quyết định cuối |
| Payment state | Không | RDS/payment provider | Transaction + idempotency |
| OTP/one-time token | Mất/đặt lại có thể gây rủi ro | Security workflow | Thiết kế expiration/reissue/fail policy |
| Distributed lock | Mất có thể dẫn tới xử lý đồng thời | Cơ chế lock + fencing/DB | Không coi lock cache là bảo đảm correctness tuyệt đối |
| Queue task chưa ACK | Tùy nghiệp vụ, thường không | Durable broker/outbox | Redis Streams không mặc nhiên thay broker bền vững |
| Precomputed ranking | Có, nếu pipeline tính lại | Source events/data lake | Tái tạo/cập nhật sau failover |

**Câu hỏi bắt buộc cho từng keyspace:** “Nếu mất các ghi trong 5 giây cuối hoặc cả cache, khách hàng/hệ thống có bị mất tiền, trùng giao dịch, vượt quyền hay vi phạm hợp đồng không?”

Nếu có, không thể chỉ dựa vào Redis replication/failover; cần thiết kế dữ liệu gốc và quy trình phục hồi.

## 5. Redis-compatible managed cache trên Alibaba Cloud

Trong tài liệu Alibaba Cloud, dịch vụ và sản phẩm có thể xuất hiện dưới tên **Tair**, **ApsaraDB for Redis** hoặc các loại instance/engine compatibility khác. Cần xác định chính xác:

1. Product/edition, engine version và deployment architecture.
2. Instance là standard/primary-replica, cluster/proxy, read/write splitting hay kiến trúc khác.
3. Có multi-zone không? Replica nằm cùng hay khác Zone?
4. Có persistence (RDB/AOF/engine-specific) không? Ai kiểm soát policy?
5. Có backup thủ công/tự động không? Lịch, retention và restore target nào?
6. Có cho phép `INFO`, `CONFIG GET`, `WAIT`, `ROLE` hoặc các lệnh đặc biệt khác không?
7. Failover tự động hay có bước thủ công? Endpoint/DNS/proxy thay đổi thế nào?
8. SLA, giới hạn kích thước key/value, maximum clients, memory policy và performance tier?
9. Có tùy chọn encryption at rest/in transit, VPC connectivity, private link và ACL nào?
10. Tính năng multi-region/geo replication hoạt động với consistency và RPO ra sao?

**Không suy từ chữ “Redis-compatible” rằng managed edition cho phép thao tác `CONFIG SET appendonly yes`, `SAVE`, `BGSAVE` hoặc `DEBUG` như Redis tự cài trên ECS.** Nhiều lệnh thay đổi engine bị nhà cung cấp quản lý/giới hạn để bảo vệ tính ổn định.

### 5.1. Ranh giới trách nhiệm

Alibaba Cloud có thể quản lý node, replication/failover, hardware và backup theo gói. Nhóm ứng dụng vẫn phải:

- Phân loại dữ liệu và chọn độ bền phù hợp.
- Quản lý key naming, TTL, eviction risk.
- Cấu hình client timeout/retry/reconnect.
- Xử lý mất vài ghi gần nhất và cache miss.
- Kiểm thử failover, stale data và consistency.
- Bảo vệ VPC, RAM, ACL, auth và TLS.
- Theo dõi chi phí, quotas, memory growth và incident response.

## 6. Failover diễn ra như thế nào?

Trong mô hình primary-replica phổ biến:

```mermaid
sequenceDiagram
    participant App as Spring Boot
    participant P as Primary
    participant R as Replica
    participant Ctrl as HA controller
    App->>P: SET cart:t17:1 ...
    P-->>App: OK
    P-->>R: Replicate asynchronously
    Note over P,R: Có thể có độ trễ replication
    P-xP: Lỗi node/kết nối
    Ctrl->>R: Promote replica nếu đủ điều kiện
    Ctrl-->>App: Routing/endpoint update
    App->>R: GET cart:t17:1
    R-->>App: Giá trị, giá trị cũ hoặc miss
```

Một sự kiện `SET` có thể đã được primary ACK nhưng **chưa kịp được replica áp dụng** tại lúc primary gặp sự cố. Replica được nâng thành primary có thể thiếu thay đổi đó, kể cả nếu đường kết nối client đã hoạt động lại.

### 6.1. Các pha của failover

1. **Failure detection:** hệ thống phát hiện primary không đáp ứng hoặc không healthy.
2. **Candidate evaluation:** tìm replica đủ điều kiện; có thể xét lag và các ràng buộc.
3. **Promotion:** đưa replica thành primary.
4. **Traffic redirection:** endpoint/proxy/cluster metadata điều hướng write client tới primary mới.
5. **Client recovery:** reconnect, refresh topology, retry các lệnh an toàn theo ngữ nghĩa.
6. **Convergence:** node cũ trở lại/được thay; replication topology ổn định.
7. **Data reconciliation:** ứng dụng phát hiện key/value stale hoặc thiếu và khôi phục từ nguồn bền vững.

Đây là mô hình logic. Không khẳng định thứ tự và thời lượng cố định của Tair/SAE/ACK/Redis-compatible instance.

### 6.2. Cùng Zone và đa Zone

Multi-zone có thể giảm nguy cơ mất dịch vụ khi một Zone gặp sự cố, nếu kiến trúc thực tế đặt các thành phần vào AZ khác nhau. Nhưng:

- Độ trễ replication cross-zone có thể khác.
- Ghi nhận bởi primary trước khi replica ACK vẫn có thể mất khi failover.
- Ứng dụng/clients, NAT, endpoint và RDS cũng cần HA; cache đa Zone không cứu được API bị đặt một Zone.
- Không nhầm **Zone HA** với **Region DR** hoặc backup độc lập.

## 7. Replica replication: bất đồng bộ và khoảng trống dữ liệu

Redis replication truyền thống thường **bất đồng bộ**. Primary xác nhận thao tác trước khi một hoặc nhiều replica hoàn thành, nên có **replication lag**.

### 7.1. Timeline mất một ghi vừa ACK

```text
T0: Primary nhận SET order-cache:42=v2
T1: Primary trả OK cho app
T2: Primary hỏng trước khi replica nhận/applies v2
T3: Replica được promote
T4: GET order-cache:42 -> v1 hoặc nil
```

Nếu `order-cache:42` là cache thuần, app có thể đọc lại RDS và điền v2. Nếu đó là **payment ledger duy nhất**, hệ thống đã gặp lỗi thiết kế nghiêm trọng: kết quả giao dịch được ACK mà không có source of truth bền vững.

### 7.2. Replica ACK khác durable disk ACK

Một số cơ chế/commands Redis có thể yêu cầu chờ replica xác nhận đã nhận một offset nhất định, ví dụ `WAIT` trên các phiên bản hỗ trợ. Tuy nhiên:

- ACK replication không nhất thiết đồng nghĩa fsync/persistence.
- Một replica nhận write rồi cũng có thể hỏng.
- Lệnh chờ có timeout và có thể chỉ trả số replica xác nhận ít hơn mong muốn.
- Cần kiểm tra khả năng hỗ trợ/giới hạn của managed Tair edition.
- `WAIT` không biến Redis thành một cơ sở dữ liệu có transaction durability/quorum giống hệ thống đồng thuận cho mọi tình huống.

Một số Redis version có những lệnh hoặc khả năng chờ AOF write/ack cụ thể (ví dụ `WAITAOF` khi phiên bản/edition hỗ trợ). Chúng **không mặc định có trên Alibaba Cloud managed instance** và không nên được coi là chứng minh RPO=0 nếu chưa phân tích failure domains và đặc tả chính thức.

### 7.3. Replication không thay backup

Một thao tác sai như `DEL`, `FLUSHDB`, ghi đè key hoặc delete đồng loạt có thể được nhân bản sang replica. Replica khỏe không giúp lấy lại phiên bản trước khi xóa nếu không có backup/versioned data source. **Logical corruption** và **infrastructure failure** là hai loại sự cố khác nhau.

## 8. Persistence RDB: snapshot theo thời điểm

Trong Redis OSS, **RDB (Redis Database snapshot)** là cơ chế tạo ảnh dữ liệu ở một thời điểm và lưu xuống storage. Snapshot có thể kích hoạt theo cấu hình điều kiện/thời gian hoặc bằng lệnh phù hợp, tùy phiên bản/chế độ.

### 8.1. Mô hình nguyên lý

```text
12:00:00  Dataset in memory = state A
12:00:10  RDB snapshot start
12:00:12  New writes B, C, D arrive
12:00:20  Snapshot finishes (reflects snapshot point)
12:01:00  Process/node crashes

Khả năng phục hồi bằng RDB:
  State near snapshot point
  Later writes not in snapshot can be lost
```

Đây là ví dụ nguyên lý, không khẳng định snapshot capture đúng thời điểm nào trên mọi engine/edition. Trong Redis OSS, tạo RDB theo cách thông dụng có liên quan `fork` và copy-on-write; write traffic trong giai đoạn tạo snapshot có thể làm tăng memory/IO pressure.

### 8.2. Ưu điểm và giới hạn

| Ưu điểm | Giới hạn |
| --- | --- |
| Ảnh dữ liệu tương đối gọn, thuận tiện phục hồi | Có thể mất các ghi từ snapshot gần nhất |
| Có thể phù hợp backup/checkpoint | Không có bằng chứng mọi write ACK đã nằm trong snapshot |
| Thường ít thao tác disk liên tục hơn AOF always fsync | Snapshot có thể gây áp lực CPU, memory COW và I/O |
| Hữu ích kiểm tra khả năng restore | Không tự thay thế replication hoặc DR |

Không chạy `SAVE/BGSAVE/CONFIG SET save` trên Alibaba Cloud managed production khi không có tài liệu hỗ trợ và phê duyệt. Dùng chức năng backup/persistence của dịch vụ quản lý nếu được cung cấp.

### 8.3. Restore RDB là khôi phục trạng thái, không tua lại nghiệp vụ

Nếu snapshot không chứa `session:123` hoặc `cart:456` mới được ghi, sau restore key có thể không tồn tại. Nếu snapshot chứa key đã bị xóa về sau, restore có thể làm **sống lại dữ liệu cũ**. Với security tokens, việc tái xuất hiện token đã thu hồi là rủi ro. Không xem snapshot restore là thao tác vô hại đối với authentication/rate limit.

## 9. Persistence AOF: nhật ký các lệnh ghi

**Append Only File (AOF)** trong Redis OSS ghi lại lịch sử lệnh thay đổi dữ liệu hoặc biểu diễn tương ứng của các thao tác ghi để phục hồi dataset. AOF có thể được rewrite nhằm giảm kích thước; cách tổ chức tệp và rewrite thay đổi theo Redis version.

### 9.1. So sánh các chính sách fsync trong Redis OSS

| Chính sách | Ý tưởng | Đánh đổi/giới hạn |
| --- | --- | --- |
| `appendfsync always` | Cố gắng đồng bộ AOF theo từng write/batch thích hợp | Latency/IO overhead cao; không thay guarantee hệ thống storage/hardware |
| `appendfsync everysec` | Fsync định kỳ xấp xỉ mỗi giây | Có thể mất các lệnh mới ghi chưa được fsync khi sự cố; thời lượng không phải SLA tuyệt đối |
| `appendfsync no` | Để OS quyết định flushing | Cửa sổ mất dữ liệu có thể lớn hơn/khó dự đoán |

**Không suy rằng “everysec” bảo đảm chỉ mất tối đa đúng 1 giây trong mọi lỗi.** Lịch trình, tải, OS, filesystem, fsync failures và event recovery có thể làm tình hình phức tạp hơn. `always` cũng không giải quyết replica promotion thiếu dữ liệu hoặc logic corruption.

### 9.2. AOF rewrite và rủi ro

AOF rewrite hợp nhất trạng thái thành biểu diễn ngắn hơn để giảm dung lượng. Trong quá trình này có thể có:

- Tăng memory/CPU/disk IO.
- Nhu cầu disk space headroom.
- Rewrite chậm khi dataset lớn hoặc nhiều writes.
- Rủi ro nếu storage đầy hoặc persistence operation báo lỗi.
- Sự khác biệt tệp AOF giữa Redis versions.

Một managed Tair instance có thể che toàn bộ tầng storage/persistence hoặc dùng cơ chế riêng; hãy kiểm tra thông số dịch vụ thay vì cấu hình AOF như self-managed Redis.

## 10. RDB, AOF, replication và backup: bảng đối chiếu

| Cơ chế | Mục đích chính | Phụ thuộc gì? | Giới hạn nổi bật |
| --- | --- | --- | --- |
| Primary-replica replication | HA và một số khả năng phân phối đọc | Network, replication stream, replica | Lag và loss khi promote |
| RDB snapshot | Khôi phục trạng thái ở một thời điểm | Snapshot thành công, file bền vững | Mất thay đổi sau snapshot |
| AOF | Replay dữ liệu ghi theo policy | Log write và fsync/storage | Mất write chưa durable, IO overhead |
| Managed backup | Restore khi lỗi logic/infra theo phạm vi sản phẩm | Lịch, retention, storage, restore support | RPO theo điểm backup; RTO có thể dài |
| Cross-Zone HA | Giảm failure domain một Zone | Topology AZ, failover, endpoint | Không bảo đảm zero-data-loss |
| Cross-Region DR | Phục hồi khi Region bị sự cố | Replication/backup/network/plan | Lag, cost và cutover |
| RDS durable transaction | Nguồn dữ liệu nghiệp vụ | Commit/durability engine, HA/backups | Cần backup và đúng cấu hình RDS |
| Outbox + durable queue | Xử lý event sau DB commit | RDS transaction + delivery/retry | At-least-once, phải idempotent |

**Kết luận cần nhớ:** bật persistence **không tự động** khiến Redis key biến thành dữ liệu tuyệt đối không mất. Bất kỳ guarantee nào cũng phải gắn với cấu hình, điểm ACK, trường hợp lỗi và cơ chế restore thực tế.

## 11. HA, backup và DR: ba bài toán phục hồi khác nhau

### 11.1. High availability

Mục tiêu: khi primary/cache node mất, traffic được chuyển tới node còn khả năng phục vụ. Cần theo dõi:

- Thời gian phát hiện failure.
- Thời gian promote/routing.
- Tỷ lệ request lỗi timeout trong lúc chuyển.
- Client reconnect và topology refresh.
- Sự nhất quán của dataset sau failover.

### 11.2. Backup và restore

Mục tiêu: phục hồi dữ liệu bị xóa/corrupt hoặc toàn bộ cache cần khôi phục. Đánh giá:

- Lịch backup và thời hạn lưu.
- Có backup đa Zone/Region/độc lập không?
- Backup có được mã hóa/giới hạn quyền không?
- Restore cùng instance hay instance mới?
- Quá trình restore có ghi đè dataset đang phục vụ không?
- Thời gian restore tương ứng dung lượng thực?
- Có thể xác minh checksum/key count/sample dữ liệu sau restore không?

### 11.3. Disaster recovery đa Region

Một Region có vấn đề đòi hỏi cả ứng dụng, RDS, OSS, network, identity, DNS, monitoring và cache hoạt động ở nơi khác. “Cache có bản copy ở Region B” không đủ để ứng dụng khôi phục nếu DB nguồn chưa đồng bộ.

Với cache tái tạo được, đôi khi **xây dựng lại cache từ RDS/OSS tại DR Region** đơn giản và an toàn hơn yêu cầu replication dữ liệu cache xuyên Region với độ bền mạnh. Tuy nhiên cần đánh giá warm-up traffic, database load và RTO.

## 12. RPO và RTO không phải một con số mặc định

Giả sử order API chịu được cache miss nhưng không thể mất payment event:

| Thành phần | RPO yêu cầu | RTO yêu cầu | Cách đánh giá |
| --- | --- | --- | --- |
| Product cache | Có thể tái tạo toàn bộ | Đủ nhanh để không quá tải DB | Cache warm-up, fallback |
| Shopping cart | Theo hợp đồng UX | Theo SLO đăng nhập/cart | Bản bền vững hoặc checkpoint |
| Rate limit | Có thể mất counter? Tùy abuse risk | Phục hồi kiểm soát truy cập | Fail-open/closed theo risk |
| Order row | RPO gần 0 theo kiến trúc giao dịch | Theo SLO order processing | RDS transaction, backups/HA |
| Payment ledger | Yêu cầu rất nghiêm ngặt | Phải khớp reconciliation | Durable ledger, idempotency |

**Phương pháp đo RPO:** ghi một chuỗi số thứ tự đơn điệu có timestamp và lưu **bằng chứng bên ngoài cache** trong một nguồn bền vững; sau failover/restore xem số thứ tự cao nhất còn tồn tại. Không đánh giá bằng cách “GET một key may mắn còn”.

**Phương pháp đo RTO:** đo từ **thời điểm hệ thống bắt đầu không đáp ứng tiêu chí phục vụ** đến **thời điểm phục hồi đủ tiêu chí**, ví dụ 99% GET/SET thành công, p95 latency dưới ngưỡng, không chỉ thời điểm control plane đánh dấu failover hoàn tất.

## 13. Cache eviction và TTL cũng làm mất dữ liệu dù không có sự cố

Một Redis-compatible cache có thể chủ động xóa key vì:

- TTL hết hạn.
- Max memory và eviction policy (ví dụ các họ `allkeys-*` hoặc `volatile-*` tùy engine).
- User/application gọi `DEL`, `UNLINK`, `EXPIRE` hoặc ghi đè.
- Cleanup/flush, migration, restore.
- Cluster resharding/race/config misoperation gây trạng thái ngoài kỳ vọng.
- Logic chính sách namespace/tenant trong code.

### 13.1. Eviction khác expiration

| Hiện tượng | Tác nhân | Điều cần theo dõi |
| --- | --- | --- |
| Expiration | TTL của key | TTL design, cache miss rate |
| Eviction | Thiếu memory và policy | `evicted_keys`, used memory, memory fragmentation |
| Deletion | Ứng dụng/ops | Audit/application logs |
| Failover gap | Replication/persistence lag | Primary-replica logs/metrics, missing recent writes |
| Restore stale | Backup cũ | Snapshot timestamp, restore audit |
| Stale cache | Invalidation/race | Version, updated_at, DB compare |

Nếu cache chứa dữ liệu không thể tái tạo, **TTL hoặc eviction** đã đủ chứng minh cấu hình là không phù hợp ngay cả khi persistence cực mạnh.

### 13.2. Không để memory policy quyết định tính đúng của payment

Không dùng Redis key kiểu `payment:verified:...` làm nguồn duy nhất cho một giao dịch, vì key có thể hết hạn/evict/restore. Luôn có transaction và ledger bền vững để xác định trạng thái; cache chỉ tăng tốc read nếu kết quả có thể invalidated/rebuilt.

## 14. Cache-aside: mô hình an toàn khi cache có thể mất toàn bộ

**Cache-aside** đọc cache trước, miss thì lấy dữ liệu từ RDS, điền lại cache.

```mermaid
flowchart TD
    Request["GET /products/42"] --> ReadCache["GET cache key"]
    ReadCache --> Hit{"Cache hit?"}
    Hit -->|Có| Return["Return cached projection"]
    Hit -->|Không hoặc cache unavailable| RDS["Query RDS source of truth"]
    RDS --> Found{"Found?"}
    Found -->|Có| Put["Optional SET TTL\nbest-effort"]
    Put --> Return
    Found -->|Không| Negative["Short negative cache\nnếu policy cho phép"]
    Negative --> NotFound["Return 404"]
```

### 14.1. Write path

Với cập nhật sản phẩm:

1. Validate input/authorization.
2. Update RDS trong transaction.
3. Sau commit, invalidation cache key (hoặc version-based cache).
4. Trường hợp invalidate thất bại, hệ thống phải có TTL/event reconciliation.
5. Mọi request sau đó có thể đọc lại RDS khi key không còn.

**Không xóa cache trước khi DB commit rồi coi dữ liệu bảo đảm đồng bộ**: một reader khác có thể repopulate giá trị cũ trong lúc transaction chưa xong.

### 14.2. Sau-commit invalidation không phải tuyệt đối

Ngay cả `@TransactionalEventListener(phase=AFTER_COMMIT)` có thể bị mất nếu process crash sau DB commit trước khi handler chạy. Nếu hệ thống cần đảm bảo invalidation cuối cùng, dùng **transactional outbox** trong RDS và consumer idempotent, hoặc versioned keys, TTL ngắn và reconciliation.

### 14.3. In-flight race

```text
T1 Reader A: cache miss; đọc DB version=10
T2 Writer B: DB commit version=11; DEL cache
T3 Reader A: SET cache value version=10
T4 Reader C: đọc stale version=10
```

Một `DEL` sau commit **không ngăn** reader đã đọc DB cũ repopulate sau đó. Với yêu cầu freshness mạnh, cân nhắc compare-and-set bằng version, namespace key theo version, invalidate theo event có thứ tự, TTL ngắn và kiểm tra DB version ở đường đọc nhạy cảm. Không dùng cache cho quyết định thanh toán/tồn kho cuối cùng.

## 15. Ví dụ Spring Boot sử dụng RedisTemplate theo cache-aside

Ví dụ tập trung vào nguyên tắc: **cache là best-effort** và source of truth nằm trong repository bền vững. Các type `ProductRepository`, `ProductRecord` và `ProductDto` là abstraction do ứng dụng định nghĩa, chưa phải chương trình độc lập có thể build.

```java
import java.time.Duration;
import java.util.Optional;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductCacheService {

    private final StringRedisTemplate redis;
    private final ProductRepository products;
    private final ProductJsonCodec codec;

    public ProductCacheService(
            StringRedisTemplate redis,
            ProductRepository products,
            ProductJsonCodec codec) {
        this.redis = redis;
        this.products = products;
        this.codec = codec;
    }

    public Optional<ProductDto> getProduct(String tenantId, long productId) {
        // Key phải bắt nguồn từ tenant đã xác thực/ủy quyền.
        String key = "shop:tenant:" + tenantId + ":product:" + productId;
        try {
            String cached = redis.opsForValue().get(key);
            if (cached != null) {
                return Optional.of(codec.decode(cached));
            }
        } catch (DataAccessException cacheUnavailable) {
            // Cache outage: tiếp tục đọc RDS nếu SLO và capacity cho phép.
            // Log/metric có kiểm soát tại tầng observability.
        }

        Optional<ProductRecord> record = products
                .findVisibleByTenantAndId(tenantId, productId);

        if (record.isEmpty()) {
            return Optional.empty();
        }

        ProductDto dto = ProductDto.from(record.get());
        try {
            redis.opsForValue().set(
                    key,
                    codec.encode(dto),
                    Duration.ofMinutes(5));
        } catch (DataAccessException cacheUnavailable) {
            // Không làm hỏng kết quả RDS vì cache write thất bại.
        }
        return Optional.of(dto);
    }
}
```

**Các giới hạn cần lưu ý:**

- Đây là ví dụ **cache-aside cơ bản**, có thể trả stale vì race ở mục 14.
- Không dùng `tenantId` client tự gửi nếu chưa xác thực ownership.
- Không cache nguyên secrets/PII nhạy cảm mà thiếu encryption/access controls.
- `ProductJsonCodec` cần schema/version validation; dữ liệu cache có thể thuộc release cũ.
- Không để `catch` im lặng trong production: tăng metric, structured log có rate limit, alert.
- Tùy Redis client/driver/version, exception khi timeout/network có thể là loại khác; xây adapter/fallback có kiểm thử.
- Không trả DTO từ cache trước khi **kiểm tra authorization** theo chính sách ứng dụng. Trong code trên, giả định tenant được xác thực từ context và key chỉ chứa projection đã được kiểm soát.

### 15.1. Tại sao không cache trong chính Java Map?

In-memory Map của một instance Spring Boot biến mất khi restart, và replicas khác không nhìn thấy. Nó có thể hữu ích làm L1 cache ngắn hạn, nhưng nếu thêm L1 phải giải quyết invalidation, giới hạn memory và đồng bộ giữa nhiều ECS/ACK/SAE instances. Không đánh đồng L1 cache với Tair/RDS.

## 16. Kết nối Redis client khi failover

Redis client Java thường dùng **Lettuce** (non-blocking core, tích hợp Spring Data Redis) hoặc **Jedis** tùy hệ sinh thái. Khi primary đổi, client cần:

- Reconnect theo cấu hình.
- Refresh topology/cluster slots khi cần.
- Không giữ mãi địa chỉ node cũ nếu endpoint/role thay đổi.
- Chọn timeout và số lần retry có giới hạn.
- Phân biệt read-only replica với write primary.
- Tự xử lý lại request nghiệp vụ nếu command outcome không rõ.

### 16.1. Các lỗi có thể quan sát

| Lỗi/triệu chứng | Nguyên nhân cần xem | Phản ứng |
| --- | --- | --- |
| Connect timeout | Endpoint/DNS/VPC/SG hoặc failover | Timeout ngắn, bounded retry, monitor |
| Connection reset | Node/proxy đổi kết nối | Reconnect, không retry side effect mù |
| `READONLY` khi write | Client đang tới replica | Refresh routing/role |
| `MOVED`/`ASK` | Cluster slot migration/redirection | Cluster-aware client, topology refresh |
| Increased latency | Failover, retry storm, saturation | Rate limit, circuit breaker |
| Key miss sau failover | Chưa replicate hoặc evicted/expired | Cache-aside rebuild từ RDS |
| Key cũ sau failover | Replica stale / race / restore | Version/freshness policy |
| Auth failure | ACL/password/TLS rotation | Credential update, không tắt auth |

Các error messages cụ thể phụ thuộc Redis version, proxy và driver. Trong managed Tair, endpoint có thể che đi nhiều routing detail; kiểm chứng bằng logs và client behavior của edition thực tế.

### 16.2. Timeout và retry cho Spring Boot

Một ví dụ **khung cấu hình** Spring Boot sử dụng Spring Data Redis:

```properties
spring.data.redis.host=${CACHE_HOST}
spring.data.redis.port=${CACHE_PORT:6379}
spring.data.redis.username=${CACHE_USERNAME:}
spring.data.redis.password=${CACHE_PASSWORD:}
spring.data.redis.timeout=2s
spring.data.redis.connect-timeout=2s

# TLS cần bật/thiết lập theo endpoint và Spring Boot version phù hợp.
# Ví dụ property dưới đây phải kiểm tra với Spring Boot/driver đang dùng:
spring.data.redis.ssl.enabled=true
```

**Quan trọng:**

- Property names và hình thức cấu hình standalone/sentinel/cluster khác nhau theo Spring Boot/driver versions.
- Không bật TLS tới endpoint không hỗ trợ hoặc tắt certificate validation để “kết nối cho nhanh”.
- Không ghi password/token trong source, Dockerfile hoặc log.
- Nếu dùng topology cluster/proxy, **không** chuyển mọi node/endpoint thành một standalone host tùy tiện.
- Timeout 2 giây là minh họa; điều chỉnh bằng latency network nội bộ, SLO và failover measurements.
- Connection pool/retry ở Lettuce/Jedis cần cấu hình riêng dựa trên edition và cách sử dụng sync/reactive.

### 16.3. Retry có thể lặp side effect

Nếu client gửi `INCR quota:tenantA`, primary thực hiện, nhưng connection hỏng trước khi client nhận reply, client **không biết** lệnh đã được thực hiện hay chưa. Retry `INCR` có thể tăng **hai lần**. Với `SET key value` cùng value thì retry thường ít tác động hơn, nhưng TTL, concurrency và conditional options có thể khác.

Đây là **ambiguous outcome**; không giải quyết bằng “retry 3 lần” cho mọi command. Với side effects quan trọng, dùng idempotency key và durable transaction/business ledger; không lưu accounting quan trọng chỉ trong counter cache.

## 17. Spring Cache abstraction và TTL

Spring Cache có thể dùng annotation như `@Cacheable`, `@CacheEvict`, `@CachePut` nhưng annotation **không tự định nghĩa**:

- Policy persistence của Tair.
- RPO khi failover.
- Giới hạn memory/eviction.
- TTL nếu chưa cấu hình cache manager.
- Tính đúng đắn trong race giữa transaction và invalidation.
- Phân quyền theo tenant.
- Fallback khi Redis client gặp lỗi.

### 17.1. Ví dụ annotation

```java
@Cacheable(
    cacheNames = "product-details",
    key = "#tenantId + ':' + #productId")
public ProductDto load(String tenantId, long productId) {
    return productRepository.loadAuthorized(tenantId, productId);
}

@CacheEvict(
    cacheNames = "product-details",
    key = "#tenantId + ':' + #productId")
public void invalidate(String tenantId, long productId) {
    // Việc gọi method phải xảy ra sau DB commit theo thiết kế.
}
```

**Lưu ý:**

- `@Cacheable` thường chạy qua Spring proxy; self-invocation có thể bỏ qua interceptor.
- Key phải được tạo từ trusted tenant scope.
- Các method ở đây là mã minh họa, không có class/import/repository đầy đủ.
- TTL phải cấu hình trên RedisCacheManager theo phiên bản Spring Data Redis, không ngầm định annotation áp TTL.
- Nếu method chạy trong transaction, cache eviction có thể diễn ra trước commit tùy cấu hình; không coi annotation tự bảo đảm atomicity giữa RDS và Redis.

### 17.2. TTL và jitter

Nếu 100.000 key cùng expire ở đúng mốc 12:00, RDS có thể chịu **thundering herd**. Có thể phân tán TTL: `baseTTL + random(0, jitter)`, kèm cache warm-up/rate limit.

Ví dụ:

```text
Base TTL: 300 seconds
Jitter: 0..60 seconds
Effective TTL: 300..360 seconds
```

Đây là minh họa. Không áp jitter cho token bảo mật nếu làm dài thời gian hợp lệ vượt chính sách. Với dữ liệu nhạy cảm/authorization, thời hạn hết hiệu lực phải được tôn trọng và có thể cần kiểm chứng trực tiếp từ durable state.

## 18. Cache stampede khi toàn bộ cache mất sau failover

Giả sử cache mất 90% key và 5.000 requests/giây tiếp tục truy cập sản phẩm. Nếu mọi request miss rồi đồng loạt query RDS, hệ thống có thể **chuyển sự cố cache thành sự cố database**.

### 18.1. Các kỹ thuật giảm tải

1. **Request coalescing (single-flight)** ở mỗi instance để cùng một key chỉ có một query đang chạy.
2. **Jittered TTL** tránh nhiều key hết hạn đồng thời.
3. **Concurrency limit** và bulkhead cho database fallback.
4. **Stale-while-revalidate** cho dữ liệu cho phép stale, với TTL và business policy rõ.
5. **Pre-warm** các key hot sau restore, theo tốc độ giới hạn.
6. **Negative caching** ngắn cho key không tồn tại, tránh query miss lặp lại.
7. **Circuit breaker** cho cache: lỗi cache thì bypass có kiểm soát, không block tất cả requests.
8. **Load shedding** có chủ đích nếu RDS đã quá tải; không tạo hàng triệu retry tự động.
9. **Outbox/event rebuild** cho projections đòi consistency tốt hơn.
10. **Dashboard fallback QPS** để phát hiện khi RDS bị ảnh hưởng.

### 18.2. Không dùng phân tán lock đơn giản để bảo đảm an toàn tuyệt đối

Một lock cache `SET lock:key token NX PX 30000` có thể tránh nhiều worker rebuild cùng lúc, nhưng khi lock TTL hết, failover mất lock hoặc mạng bị partition, **hai worker vẫn có thể cùng xử lý**. Nếu nghiệp vụ cần đảm bảo không có hai chủ sở hữu đồng thời, cần fencing token có thứ tự được validate bởi resource owner hoặc cơ chế giao dịch/lease bền vững phù hợp.

Với cache warming (không gây side effect), đôi khi chấp nhận duplicate rebuild để giảm độ phức tạp. Với chuyển tiền, không dùng một Redis lock làm bằng chứng duy nhất của mutual exclusion.

## 19. Redis Cluster, sharding và failover từng shard

Trong cấu hình clustered, các key được phân bố theo hash slots/shards. Failover có thể xảy ra **một shard/primary** thay vì toàn bộ hệ thống.

### 19.1. Điều client cần biết

- Cluster-aware clients hỗ trợ `MOVED` và `ASK` redirections khi phù hợp.
- Các thao tác nhiều key có thể có ràng buộc cùng hash slot.
- Key hash tags như `{tenant-17}` có thể ép một nhóm key vào cùng slot khi dùng Redis Cluster, nhưng lạm dụng có thể tạo **hot shard**.
- Shard rebalancing/resharding có thể tăng latency và chuyển dữ liệu.
- Endpoint proxy/cluster mode của managed service có hành vi khác nhau; không tự giả định tất cả Redis cluster commands được hỗ trợ giống Redis OSS.

### 19.2. Ví dụ key names

```text
product:42:v5
tenant:17:product:42:v5
session:opaque-session-id
rate:tenant:17:20261129T1200
cart:tenant:17:user:opaque-id
```

Không nhét email, số điện thoại, token hoặc password vào key. Tên key có thể xuất hiện trong access logs/diagnostics/snapshots. Prefix theo tenant giúp phân tích nhưng **không thay authorization** và RAM/ACL. Nếu dùng hash tags, cần giải thích mục đích multi-key atomicity và đánh giá phân bố slot.

## 20. Consistency khi đọc replica

Một số managed cache cung cấp tùy chọn read replica hoặc read/write splitting. Nếu client đọc từ replica:

- Ghi vào primary xong đọc ngay replica có thể thấy giá trị cũ.
- Một session không mặc nhiên đạt **read-your-writes**.
- Replica lag có thể lớn hơn khi network/compute chịu tải.
- Failover có thể đảo vai trò và đổi routing.
- Redis TTL/expiration và replication semantics cần xét theo engine/version.

Nếu API yêu cầu đọc ngay giá trị vừa cập nhật, cân nhắc đọc primary, version check hoặc source of truth từ RDS. Không dùng replica-read để xác nhận payment commit.

## 21. Observability: metrics và signals cần theo dõi

| Tín hiệu | Ý nghĩa | Rủi ro khi bỏ qua |
| --- | --- | --- |
| Cache hit/miss ratio | Hiệu quả cache | RDS overload do misses |
| Memory used/maxmemory | Áp lực lưu trữ | Eviction/OOM command errors |
| Evicted keys | Cache đang loại key vì policy | Mất dữ liệu cache ngoài TTL dự kiến |
| Expired keys | Key hết TTL | Cần tách khỏi failover loss |
| Connected clients | Kết nối hiện hoạt | Connection storm sau failover |
| Client timeout/error | Khả năng phục vụ | API latency/5xx |
| Primary/replica role | Topology và failover | Write vào read-only node |
| Replication lag/offset | Khoảng trễ bản sao khi metric hỗ trợ | Mất các ghi gần nhất khi promote |
| Persistence last success | RDB/AOF job health khi được exposed | Restore point có thể cũ |
| Backup last success | Freshness backup managed | Không đạt RPO backup |
| CPU/IOPS/network | Nút đang nghẽn | Latency, lag, snapshot pressure |
| Big keys/hot keys | Một key/slot chiếm tải/bộ nhớ | Fragmentation/hot shard |
| RDS fallback QPS | Hậu quả cache miss | Database cascade failure |
| API p95/p99 and 5xx | SLO người dùng | Control plane khỏe nhưng app lỗi |
| Cost/storage growth | Chi phí memory, replicas, backups | Vượt budget |

### 21.1. Redis commands kiểm tra read-only

Trong Redis OSS hoặc instance hỗ trợ tương ứng:

```bash
# Các lệnh thực tế phụ thuộc quyền, phiên bản, CLI và TLS.
# Không ghi password vào CLI command/history.
redis-cli -h <approved-host> -p <approved-port> PING
redis-cli -h <approved-host> -p <approved-port> INFO replication
redis-cli -h <approved-host> -p <approved-port> INFO persistence
redis-cli -h <approved-host> -p <approved-port> INFO memory
redis-cli -h <approved-host> -p <approved-port> INFO stats
```

**Không khẳng định managed Tair cho phép mọi mục INFO hoặc trả cùng field.** Nếu bị chặn, dùng CloudMonitor/Console/official API tương ứng. Với TLS, dùng Redis CLI có hỗ trợ TLS và kiểm tra certificate; không bỏ TLS hoặc đặt password trực tiếp trên command line để vượt lỗi.

### 21.2. Một số counters nguyên lý

Redis OSS có thể công bố các trường như:

```text
role
connected_slaves / connected_replicas (name/version-dependent)
master_repl_offset
slave_repl_offset / replica offset (name/version-dependent)
rdb_last_bgsave_status
aof_last_write_status
used_memory
maxmemory
evicted_keys
expired_keys
keyspace_hits
keyspace_misses
```

Tất cả chỉ là **danh mục tham khảo**, không cam kết cùng có ở Tair managed edition. Offset chênh lệch cần hiểu theo topology và thời điểm; không tự chuyển offset bytes thành “số giây mất dữ liệu” nếu không có mô hình đo phù hợp.

## 22. Cảnh báo và SLO của cache

Nên có bốn nhóm cảnh báo:

**Availability:**
- Client timeout/connection errors tăng trên nền baseline.
- Instance failover event; số nodes healthy giảm.
- API 5xx và p95/p99 vượt SLO.
- Application circuit breaker đang bypass cache.

**Freshness/durability:**
- Replica lag vượt ngưỡng áp dụng được.
- Backup/persistence job cuối thất bại hoặc quá cũ.
- Bản ghi test sequence sau failover thiếu dữ liệu.
- Cache stale events vượt giới hạn theo business version.

**Capacity:**
- Used memory gần ngưỡng thực.
- Evicted keys tăng khác với expiration bình thường.
- Hot keys/large values hoặc connection count tăng mạnh.
- RDS fallback QPS và connection pool saturation.

**Security/cost:**
- ACL/authentication failures, network policy changes.
- Backup encryption/retention drift.
- Memory/replica/storage tier và monitoring bill vượt budget.

Không dùng một alert `PING OK` để khẳng định SLA ứng dụng đạt; keyspace có thể thiếu và API vẫn 500 dù cache endpoint đang trả PONG.

## 23. Runbook khi cache failover

### 23.1. Nhận diện

1. Ghi **thời điểm UTC**, cache instance, edition, Region, topology, VPC endpoint và app release.
2. Kiểm tra managed service events/alarm: primary thay đổi? shard nào bị ảnh hưởng?
3. Phân tích API latency, 5xx, Redis client timeouts, reconnect errors, RDS load.
4. Xác định phạm vi: chỉ đọc lỗi, chỉ ghi lỗi hay tất cả commands?
5. Kiểm tra security change, auth rotation, maintenance event và network connectivity.

### 23.2. Ổn định traffic

- Bật fallback tới RDS **chỉ nếu có capacity**.
- Áp bulkhead/rate limit/load shedding để tránh đẩy toàn bộ cache misses vào DB.
- Không retry vô hạn; dùng bounded exponential backoff và jitter.
- Phân biệt idempotent cache reads/writes với commands có side effects (`INCR`, stream ack, lock).
- Nếu cần, giảm tạm các workload rebuild/report không quan trọng để dành capacity cho API chính.
- Không tự mở public endpoint hoặc tắt auth/TLS chỉ để khôi phục nhanh.

### 23.3. Xác minh dữ liệu

- Dùng sample keys và business ID không chứa PII.
- So sánh cache value version với RDS/nguồn gốc.
- Tính cache miss ratio trước/sau.
- Với kết quả ghi mới gần thời điểm lỗi, dùng durable operation log/sequences để xác định **cửa sổ có khả năng mất**.
- Kiểm tra những key có chức năng security (revocation, rate limits, OTP) có cần fail-closed hoặc revalidation không.
- Không khôi phục cache từ backup cũ rồi cho phép token đã thu hồi hợp lệ trở lại mà chưa đánh giá.

### 23.4. Phục hồi lâu dài

- Kiểm tra topology healthy, replica catch-up và persistence/backup status.
- Warm những key hot ở tốc độ giới hạn, bảo vệ RDS.
- Chạy synthetic GET/SET với test namespace và TTL để xác nhận đường đọc/ghi.
- Dọn incident-specific bypass sau khi metric ổn định.
- Ghi observed RTO/RPO, dữ liệu mất/stale, sự cố application impact và action items.

## 24. Runbook khi persistence hoặc backup thất bại

Một số triệu chứng:

- Managed backup cuối cùng không thành công hoặc đến muộn.
- Persistence status trong engine nếu được expose báo lỗi.
- Storage/disk pressure làm snapshot/AOF rewrite thất bại.
- Restore thử không thể hoàn tất hoặc dữ liệu không đúng.

Quy trình:

1. Kiểm tra control plane event và metrics theo quyền được cấp.
2. Đọc tài liệu edition về persistence/backup job và hạn mức.
3. Đánh giá dung lượng dataset, big keys, memory fragmentation, network/IOPS.
4. Không cố chạy `CONFIG SET appendfsync always` hay `BGSAVE` trên managed production theo cảm tính.
5. Nếu cần restore, xác định **restore target riêng** khi dịch vụ hỗ trợ, thay vì ghi đè instance đang phục vụ.
6. Chọn backup point cụ thể, đánh giá RPO/TTL/token/security implications.
7. Thử kết nối, key sampling, metadata, data provenance.
8. Cân nhắc rebuild từ RDS nếu cache thuần và restore cũ có nguy cơ sai nghiệp vụ.
9. Ghi chính xác thời điểm snapshot, phiên bản engine, số key và thời lượng restore.
10. Cập nhật lịch/retention/alert và kế hoạch DR.

**Backup thành công ≠ restore đã được kiểm chứng.** Thử phục hồi định kỳ vào môi trường cô lập là yêu cầu quan trọng cho hệ thống có dữ liệu cache không dễ tái tạo.

## 25. Failover test: đo RPO/RTO mà không phá production

**Chỉ làm trên lab/staging được phê duyệt.** Không tự dùng các lệnh gây failover, kill process, ngắt mạng, `FLUSHALL` hoặc thao tác quản trị trên production để làm bài tập. Nếu edition/permission không hỗ trợ test failover chính thức, dùng mô phỏng lỗi kết nối ở phía client hoặc test restore mà không gây lỗi managed instance.

### 25.1. Thiết kế dữ liệu test

Tạo key namespace riêng với số thứ tự:

```text
failover-lab:run-20261129:seq:000001
failover-lab:run-20261129:seq:000002
failover-lab:run-20261129:seq:000003
...
```

Lưu **bảng chứng cứ bên ngoài cache** (RDS lab hoặc log bền vững) gồm:

```text
run_id
sequence_number
write_started_at_utc
cache_ack_at_utc (null nếu không ACK)
write_result
cache_node_or_endpoint
read_after_recovery_result
note
```

Không tự ghi key trực tiếp vào raw log chứa secret; chỉ dùng dữ liệu giả và ID synthetic.

### 25.2. Sơ đồ đo

```mermaid
sequenceDiagram
    participant W as Synthetic writer
    participant C as Lab managed cache
    participant DB as RDS lab evidence
    participant R as Recovery observer
    loop Bounded test writes
      W->>C: SET seq key with TTL
      C-->>W: ACK or error
      W->>DB: Persist outcome, seq, timestamp
    end
    Note over C: Approved failover simulation/event
    R->>C: Reconnect + GET known keys
    C-->>R: Present or missing
    R->>DB: Record observations
    R->>R: Compute observed RTO and loss window
```

**Thứ tự ghi log phải đủ để phân biệt outcome bất định:** nếu cache thực hiện `SET` nhưng client timeout trước reply, trạng thái ghi không biết chắc. Đừng phân loại như “đã chắc chắn không ghi”. Với test mạnh hơn, ghi planned sequence trước, ACK status sau, và xử lý missing ACK riêng.

### 25.3. Các câu hỏi khi phân tích

- Những sequence **đã ACK** cuối cùng có còn không?
- Có dữ liệu chưa ACK nhưng thực tế xuất hiện không?
- Key mất vì failover hay vì TTL đã hết hạn trong thời gian test?
- Có key bị evict vì cache chạm memory limit không?
- Observed RTO bắt đầu/kết thúc bằng tiêu chí nào?
- Client cần refresh endpoint/topology thủ công không?
- API fallback làm RDS latency thay đổi thế nào?
- Có số lần retry tạo side effect trùng không?

### 25.4. Giới hạn phép đo

Một lần test không chứng minh RPO/RTO cao nhất trong mọi lỗi. Failover theo bảo trì có thể khác lỗi storage corruption/Zone outage. Test cần ghi failure mode, topology, tải, dataset size và thời điểm. Đối chiếu kết quả với SLA/tài liệu edition, không hứa “luôn mất tối đa N mili giây” từ một thử nghiệm nhỏ.

## 26. Lab 1: cache-aside và tái tạo key từ RDS

**Mục tiêu:** chứng minh cache có thể mất toàn bộ dữ liệu mà ứng dụng vẫn không mất order/product source of truth.

### 26.1. Chuẩn bị

- RDS MySQL lab chứa `products(id, tenant_id, name, price, version)` với dữ liệu giả.
- Managed Tair/Redis-compatible lab có quyền tối thiểu; không dùng production cache.
- Spring Boot demo với `spring-boot-starter-data-redis` và JDBC/JPA.
- Application identity chỉ có quyền cần thiết vào RDS/cache.
- Thông số endpoint/TLS/ACL lấy từ môi trường thực, không hardcode secrets.

### 26.2. Test cases

1. Gọi GET sản phẩm lần đầu: cache miss, RDS query, best-effort cache set.
2. Gọi lại: cache hit, giảm query RDS.
3. Xóa **một key lab cụ thể**, không `FLUSHDB/FLUSHALL`.
4. Gọi GET: app fallback RDS và rebuild đúng.
5. Mô phỏng cache không truy cập được qua client adapter/network test được phép.
6. Quan sát API vẫn trả thông tin đúng nếu RDS còn capacity.
7. Update RDS, invalidate sau commit; xác minh không phục vụ stale quá giới hạn.
8. Tạo hai GET đồng thời trong race đã mô tả, ghi nhận khả năng stale và sửa bằng version/TTL nếu cần.

### 26.3. Ma trận nghiệm thu

| Test | Kết quả mong đợi |
| --- | --- |
| Cache hit | Giảm RDS read, giá trị đúng |
| Cache miss | Đọc nguồn bền vững, điền lại cache |
| Cache unavailable | Timeout bounded; không chờ vô hạn |
| Key expired | Không mất business record |
| Key evicted | App rebuild được |
| DB changed | Stale window được kiểm soát |
| Tenant boundary | Không đọc key/data tenant khác |
| Large traffic after flush lab | Có bulkhead/limit cho fallback |
| Observability | Có hit/miss/error/fallback metrics |
| Restore từ backup cũ | Không ghi đè business truth bằng cache stale |

## 27. Lab 2: persistence, backup và restore có kiểm chứng

Chỉ dùng những tính năng **được managed edition hỗ trợ** và environment lab:

1. Xem chế độ persistence/backup thực tế trong Console hoặc API read-only.
2. Ghi backup schedule, last successful backup, retention và restore options.
3. Tạo 50–100 key **test có TTL rõ** và ghi external sequence evidence.
4. Kích hoạt backup thủ công **nếu được cấp quyền và sản phẩm hỗ trợ**, hoặc đợi scheduled backup.
5. Lưu timestamp backup point thực tế.
6. Thêm một số key sau thời điểm backup point.
7. Restore vào **instance đích lab riêng** nếu dịch vụ hỗ trợ; không overwrite source đang phục vụ.
8. So sánh key trong/ngoài backup point, TTL còn lại và token/test key behavior.
9. Kiểm tra key không tồn tại có thật sự thuộc “sau snapshot” hay đã expire.
10. Ghi restore elapsed time, dữ liệu bảo toàn, missing writes và chi phí phát sinh.

**Nếu tính năng backup của edition không tương thích với thao tác này, ghi rõ "unsupported" thay vì sử dụng Redis OSS commands để tạo backup ngoài đường quản lý.**

## 28. Lab 3: mô phỏng failover và kiểm tra Spring Boot client

Một bài thử client-side an toàn hơn phá managed node:

1. Dùng proxy lab hoặc fault injection được phê duyệt để làm Redis client mất kết nối tạm thời.
2. Chỉ kiểm thử trên app lab với RDS/Redis test.
3. Gửi cả GET cache-only và cache-aside GET để quan sát sự khác biệt.
4. Đo Redis timeout, số lần retry, p95 latency, circuit breaker và RDS fallback QPS.
5. Kiểm tra client reconnect sau khi bỏ fault.
6. Với Redis Cluster test, nếu có quyền và môi trường cho phép, quan sát client phản ứng topology updates, không tự phá cluster.
7. Thử một `INCR` synthetic với connection outcome bất định để thảo luận duplicate side effects.
8. Chạy synthetic sequence test trên **managed failover được cho phép** nếu tổ chức có môi trường riêng và quy trình chính thức.
9. Đánh giá observed loss window/RTO theo dữ liệu test, không đoán.
10. Xóa key/instance lab theo retention/approval; không để lại chi phí.

### 28.1. Điều cần tránh

- Không kill node Tair production.
- Không `FLUSHALL`, `FLUSHDB` hoặc `KEYS *` trên production.
- Không chạy `MONITOR`/`DEBUG` kéo dài trên managed instance khi có thể ảnh hưởng hiệu năng hoặc vi phạm quyền.
- Không thay persistence config trên shared staging nếu có người khác đang dùng.
- Không tắt TLS/password/ACL để “đỡ lỗi kết nối”.
- Không dùng dữ liệu thanh toán thật trong thử nghiệm mất ghi.

## 29. Quy tắc bảo mật cho cache lưu dữ liệu nhiều tenant

Managed cache là hạ tầng chứa dữ liệu, không phải vùng nhớ công khai.

- **Network:** VPC/private endpoint, security rules/allowlist theo source hợp lệ. Không mở public Redis port nếu không có yêu cầu có kiểm soát.
- **Authentication:** ACL/user/password/credentials theo khả năng edition, secrets manager/rotation.
- **Encryption:** TLS in transit; encryption at rest/backup theo lựa chọn supported và phân loại dữ liệu.
- **Tenant isolation:** prefix key từ trusted identity + authorization tại app; không tự coi prefix là access control mạnh.
- **Sensitive data:** giảm thiểu PII, token, payment payload trong key/value, log, snapshot hoặc backup.
- **Serialization:** dữ liệu cache có version/schema; không deserialize Java native object tùy ý từ nguồn không tin cậy.
- **Command restrictions:** app không cần quyền `FLUSHALL`, `CONFIG`, `EVAL` tùy ý hoặc quản trị instance; kiểm tra ACL support thực tế.
- **Operational audit:** theo dõi thay đổi endpoint, policies, instance scaling, failover, backup/restore và người có quyền.
- **Failover security semantics:** key revocation/rate-limit/OTP có thể biến mất hoặc sống lại từ backup; định nghĩa fail-open/fail-closed phù hợp với risk.
- **DR privacy:** backup/replication sang Zone/Region phải tuân thủ data residency và retention.

Đặc biệt, không sử dụng cache entry bị miss để tự động **cho phép** truy cập với logic “không thấy blacklist nghĩa là user hợp lệ” nếu rủi ro cho phép vượt chính sách. Chọn kiểm tra nguồn bền vững hoặc fail-closed theo tình huống bảo mật.

## 30. Chi phí, dung lượng và lựa chọn kiến trúc

Các khoản cần dự toán:

| Thành phần | Tác động chi phí |
| --- | --- |
| Memory capacity | Dung lượng cấp cho dataset + headroom |
| Replicas/HA | Bản sao có thể tiêu thụ thêm tài nguyên/gói |
| Multi-Zone | Kiến trúc HA và network theo edition |
| Persistence/backup | Storage, snapshots, IO và policy retention |
| Cross-Region DR | Network/replication/restore resources |
| Shards/proxy | Throughput tiers, node count và quản lý |
| App fallback | RDS read QPS tăng khi cache mất |
| SLS/CloudMonitor/ARMS | Logs, metrics, tracing và alerting |
| VPC/egress | Route/NAT/traffic nếu kiến trúc dùng |
| Upgrade/maintenance | Overprovision/headroom và giai đoạn cutover |

**Không áp một bảng giá cố định cho mọi Tair/Redis-compatible edition.** Xem billing mode, Region, instance specification và bảng giá hiện hành.

### 30.1. Capacity không chỉ là tổng kích thước values

```text
Memory need ≈
    sum(serialized key/value bytes)
  + key/Redis object metadata overhead
  + allocator fragmentation
  + replication/backlog/network buffers
  + client buffers
  + temporary overhead khi rewrite/snapshot nếu áp dụng
  + headroom cho hot writes/scale
```

Kích thước overhead khác nhau theo engine, key distribution, encoding, version và workload. Không lấy `50 GB dữ liệu RDS` rồi mua đúng `50 GB cache`: chỉ cache working set cần thiết, đo serialized values và overhead.

### 30.2. Chi phí khi cache phục hồi

Sau failover/flush của lab, hit ratio giảm có thể kéo hàng loạt request xuống RDS. Ngay cả khi cache resource-time không đổi, **RDS CPU/IOPS, query latency và log volume** có thể tăng mạnh. Đặt cost/health guardrails cho quá trình warm-up, tránh toàn bộ hệ thống sụp chỉ vì một lớp tăng tốc bị mất.

## 31. Những hiểu lầm phổ biến cần sửa

1. **“Có replica là không thể mất acknowledged writes.”** Sai: replication có thể bất đồng bộ; promotion có thể thiếu ghi.
2. **“Có AOF everysec nghĩa là RPO đúng 1 giây trong mọi sự cố.”** Không có bảo đảm như vậy khi chưa định nghĩa lỗi và engine/storage.
3. **“Có RDB snapshot thì mọi giá trị đều mới.”** Snapshot phản ánh một điểm trước đó.
4. **“Backup chính là HA.”** Restore cần thời gian và thường không cùng đường serving.
5. **“HA chính là DR đa Region.”** Zone/Region failures khác nhau.
6. **“Redis SET OK nghĩa là order transaction commit.”** Không liên quan nếu RDS chưa commit.
7. **“Mất cache là mất đơn hàng.”** Chỉ đúng khi đã thiết kế sai và không có source of truth.
8. **“TTL chỉ tối ưu memory.”** TTL là một phần semantics về thời hạn dữ liệu.
9. **“Failover xong là mọi client tự dùng primary mới.”** Phụ thuộc endpoint/client/topology/retry.
10. **“Retry mọi Redis command là an toàn.”** Không với outcome bất định và side effects.
11. **“Distributed lock trên Redis đủ để bảo đảm exactly-once payment.”** Không.
12. **“RDS có thể chịu toàn bộ tải khi cache mất.”** Phải đo và giới hạn fallback QPS.
13. **“Redis Streams tự bảo đảm mọi message không thể mất.”** Phụ thuộc persistence/replication/ack semantics và durable architecture.
14. **“Bật backup xong là đã hoàn thành DR.”** Cần test restore và runbook.
15. **“Tair tương thích Redis nghĩa là mọi Redis command có thể dùng.”** Phụ thuộc edition/ACL/API.

## 32. Production checklist cho cache HA và durability

- [ ] Xác nhận đúng Alibaba Cloud cache product, edition, engine version, Region và topology.
- [ ] Ghi rõ Redis-compatible commands/persistence/backup/failover features được hỗ trợ.
- [ ] Mỗi keyspace có owner, source of truth, TTL và độ mất dữ liệu chấp nhận được.
- [ ] Payment/order/inventory correctness không phụ thuộc duy nhất vào cache.
- [ ] Có RDS durable transaction, idempotency và outbox nếu nghiệp vụ cần.
- [ ] HA topology và failure domains (node, Zone, Region) được xem xét.
- [ ] RPO/RTO được định nghĩa cho **nghiệp vụ**, không chỉ tên sản phẩm.
- [ ] Backup schedule, retention và restore-to-test được kiểm chứng.
- [ ] Hiểu replication lag, ACK boundary và khả năng missing acknowledged writes.
- [ ] Cấu hình memory/TTL/eviction policy phù hợp tính chất key.
- [ ] Không đặt security-critical state duy nhất vào key có thể expire/evict.
- [ ] Spring Boot client có timeout, retry bounded, topology refresh và circuit breaker phù hợp.
- [ ] Không retry mù các lệnh `INCR`/stream side effects khi outcome không rõ.
- [ ] Có cache-aside fallback và RDS bulkhead/rate limit để tránh stampede.
- [ ] Có invalidation sau DB commit, versioning hoặc outbox chống stale race.
- [ ] Metrics cache hit/miss, evictions, memory, clients, latency, errors được theo dõi.
- [ ] Quan sát primary/replica role, replication lag, failover, persistence/backup khi edition hỗ trợ.
- [ ] Có cảnh báo RDS load tăng vì cache miss/fallback.
- [ ] VPC/private endpoint, ACL/TLS, RAM/secret và encryption phù hợp.
- [ ] Thử nghiệm restore/failover có dữ liệu synthetic, không phá production.
- [ ] Có runbook rollback, warm-up, security revalidation và DR.
- [ ] Sizing memory/replicas/backups/network/monitoring và ngân sách được tính.
- [ ] Failover test ghi observed loss/RTO, không khẳng định guarantee vượt bằng chứng.
- [ ] Sau nâng cấp engine/edition/client, test lại reconnect, topology, persistence và recovery.

## 33. Câu hỏi ôn tập và đồ án

1. Replication khác persistence và backup ở những điểm nào?
2. Vì sao primary trả `OK` cho `SET` rồi failover vẫn có thể mất key?
3. Vai trò của replica lag trong RPO là gì?
4. Vì sao `WAIT` (nếu hỗ trợ) không mặc nhiên chứng minh dữ liệu đã fsync?
5. RDB snapshot và AOF có trade-off gì về độ trễ mất dữ liệu và IO?
6. Vì sao `appendfsync everysec` không bảo đảm mất đúng tối đa một giây?
7. Có những nguồn gây mất key nào ngoài failover?
8. Vì sao cache TTL có thể ảnh hưởng bảo mật, không chỉ tốc độ?
9. Tại sao primary/replica HA không bảo vệ khỏi lỗi `DEL` nhầm dữ liệu?
10. Khi nào restore cache từ snapshot cũ có thể “hồi sinh” một security token?
11. RPO/RTO phải được đo theo tiêu chí app nào?
12. Vì sao mọi key cache phải có nguồn tái tạo hoặc durability contract rõ?
13. Cache-aside hoạt động thế nào khi cache unavailable?
14. Vì sao invalidation sau DB commit vẫn có thể mất khi process crash?
15. Một reader chậm có thể repopulate stale cache sau invalidation bằng cách nào?
16. Khi nào cần versioned keys/outbox/TTL ngắn?
17. Vì sao bật cache fallback không giới hạn có thể làm RDS sập?
18. Sự khác biệt giữa `expired_keys` và `evicted_keys`?
19. Redis client cần làm gì khi primary đổi hoặc cluster slot move?
20. Tại sao retry `INCR` sau timeout có thể tạo double increment?
21. Trong Redis Cluster, dùng hash tags có thể tạo hot shard ra sao?
22. Vì sao read replica có thể vi phạm read-your-writes?
23. Tại sao một bản backup thành công chưa chứng minh khôi phục được?
24. Khi nào nên rebuild cache từ RDS thay vì restore backup cũ?
25. Những rủi ro chi phí khi cache vừa phục hồi và hit ratio giảm?
26. Vì sao không tự mở `CONFIG SET`/`BGSAVE` trên managed Tair production?
27. Mỗi môi trường staging/prod cần tách quyền/backup/retention ra sao?
28. Các bằng chứng nào giúp kết luận observed RTO/RPO của một lần failover?
29. Thế nào là ambiguous write outcome?
30. Điều gì làm một thiết kế multi-zone vẫn mất khả năng phục vụ nếu RDS/SAE chỉ chạy một Zone?

**Đồ án tổng hợp:** Nền tảng bán hàng trên Alibaba Cloud dùng Spring Boot chạy ở ACK/SAE, RDS lưu đơn hàng/tồn kho, OSS giữ hóa đơn, Tair/Redis-compatible cache phục vụ sản phẩm, cart và rate limiting. Giả định 2.000 RPS bình thường, 8.000 RPS peak, TTL sản phẩm 5 phút, cache hit 95%, RDS chỉ chịu thêm tối đa 400 fallback reads/giây.

Hãy xây dựng:

1. **Phân loại keyspace**: mất được hay không, nguồn bền vững, TTL, eviction policy.
2. **Topology**: primary/replica/shards/multi-Zone theo edition thực, endpoint và client mode.
3. **Durability matrix**: các cửa sổ mất ghi có thể xảy ra với RDB/AOF/replication/backup, ghi rõ giả định.
4. **Business RPO/RTO**: định nghĩa cho cache và order API riêng.
5. **Read/write architecture**: cache-aside, RDS commit, invalidation, stale race và outbox.
6. **Failure handling**: bounded retry, circuit breaker, RDS bulkhead, load shedding.
7. **Spring Boot client config**: Redis topology, TLS, timeout và auth secrets.
8. **Testing**: synthetic sequence, failover/restore staging, RTO/RPO và request SLO.
9. **Monitoring**: cache errors, replication lag, memory eviction, backup freshness, RDS fallback QPS.
10. **Cost/DR**: replicas, backups, warm-up, Region outage, budget/cleanup.

**Gợi ý tính tải:** 2.000 RPS với 95% hit tương ứng khoảng 100 cache-miss reads/giây nếu mỗi request có một phép tra cache và mọi miss đều đi DB. Khi cache hỏng hoàn toàn, không có bulkhead thì có thể tới khoảng 2.000 fallback reads/giây, **vượt giới hạn 400**. Do đó cần circuit breaker, concurrency cap, rate limit/stale safe responses hoặc giải pháp khác. Giả định này chưa tính retry và các truy vấn phụ.

**Tiêu chí đạt:** người học không còn đồng nhất HA với durability, đo được failover impact, phân loại dữ liệu đúng, bảo vệ RDS khi cache mất và không hứa một guarantee cao hơn khả năng backup/replication của nền tảng.

## 34. Tài liệu chính thức cần đối chiếu

Trước khi cấu hình thật trên Alibaba Cloud, đối chiếu tài liệu **đúng product/edition/Region/engine version**:

- **Alibaba Cloud Tair / ApsaraDB for Redis overview:** instance architectures, managed cache types, compatibility và feature matrix.
- **Alibaba Cloud cache high availability / automatic failover:** primary/replica, multi-zone, failover trigger, endpoint behavior, maintenance events.
- **Alibaba Cloud cache persistence / backup and restoration:** hỗ trợ RDB/AOF hoặc engine-specific persistence, backup schedule, retention, restore destinations và limitations.
- **Alibaba Cloud Tair Redis Cluster / read-only replicas:** shards, proxy/cluster mode, redirect behavior, topology changes và lag.
- **Alibaba Cloud CloudMonitor / SLS / ARMS:** metrics, alerts, instance events và application tracing.
- **Alibaba Cloud VPC / Security Groups / RAM / KMS:** private connectivity, authentication, encryption và least privilege.
- **Redis Documentation — Persistence:** RDB, AOF, fsync, rewrite và trade-offs.
- **Redis Documentation — Replication / WAIT / cluster specification:** asynchronous replication, failover, hash slots, MOVED/ASK và command compatibility.
- **Spring Data Redis / Lettuce / Jedis:** connection management, timeouts, cluster topology refresh, Spring Cache và serialization.
- **Spring Boot / RDS / Messaging:** JDBC transaction, cache-aside, outbox, idempotency, session design và observability.

**Nguyên tắc cuối cùng:** **Failover ưu tiên khôi phục khả năng phục vụ; replication và persistence giảm rủi ro mất trạng thái nhưng có giới hạn; backup/restore cung cấp đường khôi phục theo điểm dữ liệu; tính bền vững nghiệp vụ phải bắt đầu từ source of truth, giao dịch và idempotency.** Trên Alibaba Cloud, hãy thiết kế cache như lớp tăng tốc có thể suy giảm, đo RPO/RTO bằng bằng chứng thực, và chuẩn bị cho tình huống mọi key cache đều cần được tái tạo.
