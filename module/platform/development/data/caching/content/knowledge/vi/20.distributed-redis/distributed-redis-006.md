# Vai trò của RDB, AOF khi Redis chỉ dùng làm cache

## Mục tiêu học tập

Trong chương **Redis phân tán** của module **DATA_CACHING**, bài học này giải thích cách lựa chọn chính sách **persistence** cho Redis khi Redis là **cache có thể tái tạo từ database, search engine hoặc API nguồn** chứ không phải nguồn dữ liệu có thẩm quyền. Mục tiêu không phải “lưu dữ liệu cache bằng mọi giá”, mà là giảm độ trễ, giảm tải nguồn và phục hồi có kiểm soát, đồng thời không làm mất tính đúng đắn, độ mới hoặc vượt ngân sách RAM/CPU/đĩa.

Sau bài học, bạn có thể:

- Phân biệt rõ **cache dữ liệu có thể tái tạo**, **hệ thống nguồn sự thật** (*source of truth*) và trạng thái không được phép mất.
- Giải thích **RDB snapshot**, **AOF append-only log** và **không persistence**: chúng lưu lại gì, khi nào ghi đĩa và hệ quả khi Redis restart/crash.
- Chọn phương án theo **RTO, mức độ lạnh của cache sau sự cố, khả năng chịu tải nguồn, thời gian reload, độ mới và chi phí vận hành**.
- Hiểu vì sao **AOF/RDB không bảo đảm dữ liệu cache được phục hồi là phiên bản mới nhất của nguồn**, kể cả khi file còn nguyên.
- Nhận diện chi phí **fork, copy-on-write (CoW), disk I/O, fsync, AOF rewrite, startup replay**, và tác động tới Redis latency/p95/p99.
- Phân biệt **persistence, replication, high availability, failover, backup và invalidation** trong Redis standalone/Sentinel/Cluster.
- Cấu hình minh họa `save`, `appendonly`, `appendfsync`, `maxmemory`, kiểm tra `INFO persistence` và thiết kế chạy thử trong môi trường kiểm soát.
- Kết hợp **Caffeine L1, Redis L2, Spring Cache**, single-flight, rate/concurrency limiter, TTL jitter và prewarm để hạn chế **cache cold-start stampede**.
- Xây ma trận kiểm thử crash/restart/recovery, quan sát cache hit, origin QPS, memory, disk/CPU, loading time và stale violations.

## 1. Xác định Redis đang giữ dữ liệu gì trước khi bàn về persistence

Một kiến trúc cache phổ biến:

```text
Client / API
     |
     v
Caffeine L1 tại từng JVM
     | MISS
     v
Redis L2 dùng chung
     | MISS
     v
Database / Search / API nguồn (source of truth)
```

```mermaid
flowchart TD
    A[Client request] --> B{Caffeine L1 HIT?}
    B -->|Có| C[Phục vụ giá trị hợp lệ]
    B -->|Không| D{Redis L2 HIT?}
    D -->|Có| E[Populate L1 theo version/TTL]
    E --> C
    D -->|Không| F[Single-flight và hạn mức gọi nguồn]
    F --> G[Database hoặc API có thẩm quyền]
    G --> H[Ghi cache theo freshness policy]
    H --> C
    I[RDB / AOF nếu được bật] -.-> D
    J[Restart Redis] -.-> I
```

Trong sơ đồ này, **Redis không phải nơi duy nhất nắm dữ liệu**. Nếu Redis mất toàn bộ key:

- Ứng dụng vẫn có thể lấy dữ liệu từ nguồn, nếu nguồn khỏe và còn khả năng phục vụ.
- Một phần request sẽ chậm hơn, vì mất cache hit.
- Nguồn có thể chịu **đột biến đọc** lớn hơn nhiều so với mức bình thường.
- Các refresh, negative cache marker, generation và dependency metadata có thể cần được xây dựng lại theo hợp đồng.

Vì thế, **dữ liệu có thể tái tạo** không đồng nghĩa **mất cache không có tác động**.

### 1.1. Ba câu hỏi phân loại bắt buộc

1. **Nếu Redis trống, có thể tái tạo giá trị bằng nguồn có thẩm quyền không?** Nếu không, dữ liệu đó không chỉ là cache.
2. **Nếu toàn bộ Redis mất sau một sự cố, nguồn có chịu nổi lượng miss trong thời gian cache nóng trở lại không?**
3. **Nếu Redis khôi phục một value cũ hơn trạng thái nguồn hiện tại, ứng dụng có thể phát hiện và từ chối giá trị không hợp lệ không?**

Câu hỏi thứ nhất là về **durability dữ liệu gốc**; thứ hai về **availability/performance**; thứ ba về **consistency/freshness**. RDB/AOF giúp phần nào ở câu hỏi thứ hai, nhưng không tự giải quyết câu hỏi thứ ba.

### 1.2. Những thứ thường bị nhầm là cache

| Dữ liệu trong Redis | Có thể tắt persistence như cache thông thường? | Điều kiện |
| --- | --- | --- |
| Product detail DTO được lấy từ database | Có thể | Database là nguồn đúng; cache miss được xử lý an toàn |
| Search result có thể truy vấn lại | Có thể | Có hạn mức nguồn, invalidation theo index/query |
| Negative cache `NOT_FOUND` | Có thể | Nguồn xác minh trạng thái; TTL riêng, invalidation khi CREATE |
| Distributed lock hoặc lease | Không thể chỉ quyết theo tư duy cache | Cần semantics lease/fencing; restart có thể thay đổi quyền khóa |
| Idempotency record ngăn charge hai lần | **Không** được coi là cache nếu mất gây xử lý trùng | Cần lưu trữ/transaction phù hợp với cam kết nghiệp vụ |
| Queue chứa tác vụ duy nhất chưa xử lý | **Không** nếu mất tác vụ là mất nghiệp vụ | Cần durable queue, cơ chế retry/ack đúng |
| Rate limit counter mang hard quota | Cần phân tích kỹ | Mất counter có thể mở lại quota ngoài dự kiến |
| Session chứa trạng thái duy nhất | Không tự coi là tái tạo được | Cần chính sách đăng nhập/session và mức mất chấp nhận được |
| Version watermark/generation quan trọng | Không thể quên rồi mặc định giá trị ban đầu | Cần nguồn khôi phục và fail-safe |

**Không thay đổi persistence của Redis đang chứa nhiều loại dữ liệu** nếu chưa phân loại từng loại. Có thể cần **tách Redis deployment/instance** cho cache tạm thời và trạng thái đòi hỏi độ bền.

## 2. Redis persistence thực hiện nhiệm vụ gì?

**Persistence** là cơ chế lưu biểu diễn dữ liệu Redis ra storage để có thể tải lại khi Redis process/server khởi động.

Ba lựa chọn nền tảng:

- **Không persistence:** Redis phục vụ trong RAM; khi toàn bộ tiến trình lưu trạng thái mất và không còn bản sao sống, cache phải xây lại.
- **RDB (Redis Database snapshot):** lưu ảnh chụp trạng thái tập dữ liệu ở một thời điểm.
- **AOF (Append Only File):** lưu nhật ký các thao tác thay đổi dữ liệu để khôi phục bằng cách áp dụng lại hoặc tải từ phần cơ sở cộng các lệnh tiếp theo, tùy phiên bản/cấu hình.

Có thể bật RDB, AOF, cả hai hoặc tắt cả hai tùy Redis/configuration. **Không suy rằng Redis mặc định bật hay tắt cơ chế nào**; file cấu hình và dịch vụ managed Redis có thể khác nhau.

### 2.1. Các khái niệm không giống nhau

| Khái niệm | Bảo vệ điều gì? | Điều không tự bảo đảm |
| --- | --- | --- |
| Persistence | Có dữ liệu để **load lại** sau khi process mất | Dữ liệu cache đúng và mới so với nguồn |
| Replication | Có bản sao Redis trên node khác | Bản sao đã nhận mọi write; không có mất dữ liệu |
| High availability/failover | Có node thay thế khi node hiện tại lỗi | Không có gián đoạn hoặc không có stale cache |
| Backup | Khả năng khôi phục về một mốc lưu trữ đã định | Không có dữ liệu mới hơn bản backup |
| Cache invalidation | Loại dữ liệu không còn hợp lệ | Không có event trễ, mất hoặc race refill |
| Source-of-truth durability | Dữ liệu nghiệp vụ không mất ngoài mức cam kết | Không tự tối ưu tốc độ cache |

**RDB/AOF là quyết định về khả năng khôi phục trạng thái Redis**, không phải cơ chế đồng bộ Redis với database gốc.

## 3. RDB: ảnh chụp trạng thái dữ liệu theo thời điểm

RDB lưu một **snapshot** dữ liệu và metadata phù hợp của Redis ra file. Cơ chế phổ biến là Redis tạo tiến trình con qua `fork` để ghi snapshot trong nền, còn tiến trình chính tiếp tục phục vụ lệnh.

```mermaid
sequenceDiagram
    participant C as Redis client
    participant P as Redis primary
    participant S as Background save
    participant D as Storage
    C->>P: SET cache:product:123 v41
    P->>P: Dữ liệu nằm trong RAM
    P->>S: BGSAVE / snapshot trigger
    Note over S: Chụp trạng thái ở mốc snapshot
    S->>D: Ghi RDB
    C->>P: SET cache:product:123 v42
    Note over P: Primary có thể đã phục vụ v42
    Note over D: Snapshot vừa tạo vẫn có thể phản ánh v41
    P-->>C: ACK
```

Sau khi restart, Redis có thể tải dữ liệu từ snapshot đã lưu, nhưng những thay đổi **sau mốc snapshot** không mặc nhiên được giữ nếu không có cơ chế persistence khác.

### 3.1. RDB lưu gì và không lưu gì?

RDB là biểu diễn của dữ liệu Redis tại mốc chụp, gồm key/value và thông tin expiry cần thiết. Nó **không** là snapshot của database nghiệp vụ.

Nếu cache có:

```text
catalog:prod:product:SKU-123 -> sourceVersion=41
TTL còn lại tại thời điểm snapshot: ~180 giây
```

RDB có thể khôi phục entry tương ứng nếu chưa hết hạn khi load. **Không được xem bản khôi phục là dữ liệu nguồn mới nhất**: database có thể đã cập nhật v42 trong lúc Redis không hoạt động.

### 3.2. Điểm mạnh của RDB đối với cache

- Có thể **warm-start một phần lớn key** thay vì để Redis trống sau restart.
- Snapshot thường thích hợp cho kịch bản khôi phục trạng thái nguyên khối và một số loại backup.
- Không cần ghi mọi thao tác thay đổi cache theo cơ chế AOF thông thường.
- Với dữ liệu có thể tái tạo, **mất một phần write sau snapshot** có thể được chấp nhận nếu miss được điều phối.

### 3.3. Đánh đổi khi dùng RDB

- Nếu crash trước snapshot kế tiếp, file không chứa những thay đổi mới nhất.
- Tạo snapshot dùng **CPU, disk bandwidth và memory headroom**; `fork` có thể gây pause khi tạo child, nhất là dataset lớn.
- **Copy-on-write** có thể làm tăng nhu cầu bộ nhớ trong thời gian snapshot khi workload ghi mạnh.
- Disk quá chậm/đầy hoặc snapshot lỗi có thể ảnh hưởng hoạt động, tùy `stop-writes-on-bgsave-error` và cấu hình.
- Redis khôi phục nhiều key **chưa chắc đủ mới** theo dữ liệu nguồn.

### 3.4. Ví dụ cấu hình snapshot

```conf
# Ví dụ để thảo luận, không tự áp dụng trên production.
save 900 1
save 300 10
save 60 10000

dbfilename dump.rdb
dir /var/lib/redis
```

Quy ước `save <seconds> <changes>` cho phép kích hoạt snapshot theo các ngưỡng thời gian và số thay đổi. Những dòng trên là **ví dụ quy tắc**, không phải lời khẳng định mọi phiên bản Redis đều dùng cấu hình mặc định này.

Cần cân đối tần suất snapshot theo **số lần ghi cache, dữ liệu nóng và chi phí disk/fork**. Snapshot quá dày có thể đắt, snapshot quá thưa chỉ giữ được cache state cũ sau crash.

## 4. AOF: ghi nhật ký thao tác thay đổi và replay khi khôi phục

AOF ghi những thao tác thay đổi trạng thái Redis theo một dạng nhật ký lưu trữ. Khi khởi động, Redis có thể tái tạo dataset từ AOF (hoặc tổ hợp base file và phần increment của AOF, tùy phiên bản/cấu hình).

```text
SET product:123 v41
EXPIRE product:123 ...
SET product:123 v42
DEL product:999
...
```

Đây là **minh họa logic**; file AOF thật không nhất thiết là các dòng văn bản như trên, và format/layout thay đổi theo phiên bản Redis.

### 4.1. AOF có thể khôi phục trạng thái gần crash hơn RDB

Nếu cấu hình fsync phù hợp và disk hoạt động đúng, AOF có thể ghi nhận nhiều thay đổi gần thời điểm crash hơn snapshot RDB định kỳ.

Tuy nhiên:

- **Ghi vào file** và **dữ liệu đã được fsync bền xuống thiết bị lưu trữ** không phải một việc.
- Durability phụ thuộc `appendfsync`, OS, disk/storage, rewrite, load và failure mode thực tế.
- AOF là nhật ký thay đổi **Redis cache**, không có quan hệ giao dịch tự động với commit của database gốc.
- Replaying AOF có thể phục hồi **giá trị cache cũ** nếu invalidation đã bị bỏ lỡ.
- Nếu AOF bị lỗi/corrupt, quy trình phục hồi có thể cần thao tác vận hành và mất một phần dữ liệu cache.

### 4.2. Ba chế độ `appendfsync`

| Chế độ | Ý nghĩa khái quát | Đánh đổi |
| --- | --- | --- |
| `always` | Yêu cầu fsync thường xuyên, theo nhịp các lần ghi AOF | I/O và độ trễ write cao hơn; không có lời hứa tuyệt đối không mất trong mọi sự cố |
| `everysec` | Thường fsync khoảng mỗi giây | Cân bằng hiệu năng/độ bền; có thể mất dữ liệu gần crash và không có SLA cứng đúng 1 giây |
| `no` | Để OS quyết định thời điểm flush | Ít chủ động fsync, mất dữ liệu gần crash có thể nhiều hơn |

**Không viết “`everysec` bảo đảm chỉ mất đúng một giây”.** Lịch fsync có thể trễ dưới tải, disk bất thường, failover/corruption hoặc những tình huống khác. Redis documentation và bản triển khai cụ thể phải được kiểm chứng trước khi cam kết RPO.

### 4.3. Tại sao cache-only thường không cần fsync quá chặt?

Nếu mọi value Redis đều có thể lấy lại từ database, mục tiêu chính có thể là **giảm origin burst sau restart**, không phải bảo vệ **mọi cache write cuối cùng**. Một sự khác biệt vài trăm key được phục hồi có thể kém quan trọng hơn việc mọi Redis write phải chờ I/O bền.

Nếu workload có 100.000 lần `SET`/giây và dữ liệu có churn rất cao, AOF với chính sách quá chặt có thể gây:

- Disk bandwidth lớn.
- Fsync latency ảnh hưởng p95/p99 write và toàn pipeline.
- File growth/rewrite pressure.
- Thêm nhu cầu RAM/CPU khi rewrite hoặc load.

AOF vẫn có thể hữu ích khi **warm restart có giá trị cao**, nhưng nên đánh giá ngân sách I/O và chi phí vận hành thay vì bật vì thói quen.

## 5. AOF rewrite và định dạng nhiều file

Nếu AOF chỉ nối thêm vô hạn mọi `SET`/`DEL`, file có thể ngày càng lớn dù dataset hiện tại chỉ có vài trăm nghìn key. Redis có cơ chế **AOF rewrite** để tạo biểu diễn gọn hơn của trạng thái cần phục hồi.

Ví dụ một key bị cập nhật hàng nghìn lần:

```text
SET K v1
SET K v2
SET K v3
...
SET K v10000
```

Khi replay, thông thường trạng thái cuối hợp lệ là `K=v10000`; rewrite có thể biểu diễn lại hiệu quả hơn thay vì giữ toàn bộ lịch sử lệnh không còn cần thiết.

### 5.1. Rewrite không phải “xóa log vô điều kiện”

- Rewrite phải tạo cấu trúc AOF mới đủ để khôi phục dữ liệu tương ứng.
- Trong lúc rewrite, Redis vẫn phục vụ ghi mới và phải phối hợp phần ghi phát sinh.
- Quá trình có thể dùng `fork`/CoW và đáng kể disk I/O.
- Disk capacity cần đủ cho **file hiện tại và file/segment đang tạo** trong các giai đoạn chuyển đổi.
- Không được tùy tiện xóa file AOF active hoặc manifest chỉ vì nhìn thấy nhiều file.

Các Redis hiện đại có thể dùng **multi-part AOF** gồm phần base, phần incremental và manifest. Quy trình vận hành cần theo đúng phiên bản; không giả định lúc nào AOF cũng là **một file appendonly.aof duy nhất**.

### 5.2. RDB preamble trong AOF

Một số cấu hình/phiên bản có thể dùng biểu diễn kiểu RDB cho phần nền của AOF để cải thiện thời gian load hoặc kích thước. Vì vậy, so sánh “AOF luôn phải replay từng SET lịch sử từ đầu” là quá đơn giản.

Khi chọn AOF, phải đo **khối lượng active dataset, tỉ lệ write, rewrite time, startup load time** của cấu hình thật, không suy từ mô hình lý thuyết duy nhất.

### 5.3. Khi cache có churn cao

Một cache query result có TTL 30 giây và hàng triệu lần cập nhật mỗi phút có thể tạo tải ghi AOF lớn, trong khi nhiều entry đã hết hạn trước khi Redis restart.

Câu hỏi vận hành cần đặt ra: **lưu lại bao nhiêu key còn hữu ích sau restart và với chi phí ghi đĩa nào?** Nếu phần lớn cache entry chỉ sống vài giây và có thể tái tạo rẻ, AOF có thể mang lợi ích nhỏ so với overhead.

## 6. So sánh ba lựa chọn cho Redis chỉ giữ cache

| Tiêu chí | Không persistence | RDB | AOF |
| --- | --- | --- | --- |
| Dữ liệu sau restart toàn bộ, không có replica sống | Cache trống | Khôi phục theo snapshot còn phù hợp | Khôi phục theo AOF hợp lệ và cấu hình fsync |
| Khả năng giảm cold miss sau restart | Thấp, cần warmup từ nguồn | Có thể tốt | Có thể tốt |
| Giữ gần các write cuối | Không | Phụ thuộc lần snapshot | Tùy fsync/rewrite/storage |
| I/O disk nền | Ít hơn do không persist cache state | Theo lần snapshot | Theo log/rewrite/fsync |
| Fork/CoW | Không do RDB/AOF persistence tự động | Có thể đáng kể | Có thể đáng kể khi rewrite |
| Thời gian load khi restart | Thường không phải load dataset từ disk | Phụ thuộc RDB/dataset | Phụ thuộc AOF format/dataset |
| Redis write p95/p99 | Không chịu fsync AOF | Có thể chịu ảnh hưởng snapshot | Có thể chịu ảnh hưởng write/fsync/rewrite |
| Nguy cơ phục hồi cache stale | Cache trống nên không hồi sinh entry cũ | Có | Có |
| Độ phức tạp vận hành persistence | Thấp hơn | Theo dõi snapshot/storage | Theo dõi AOF/fsync/rewrite/repair |
| Có bảo đảm consistency với database? | Không | Không | Không |
| Có biến Redis thành nguồn nghiệp vụ đúng? | Không | Không | Không |

**Không persistence** không có nghĩa Redis “luôn nhanh hơn” trong mọi trường hợp. Nó có thể giảm I/O persistence, nhưng khi restart, **nguồn dữ liệu** và API có thể chậm hoặc quá tải do cache lạnh. Ngược lại, bật AOF/RDB không làm mọi request hit nhanh hơn vì việc ghi disk có thể tác động tới latency.

### 6.1. Lựa chọn không phải RDB hoặc AOF trong mọi trường hợp

Một service có thể:

- Tắt cả hai khi dữ liệu hoàn toàn tái tạo được và cold-start có kiểm soát.
- Bật **RDB** khi cần warm-start tương đối nhanh nhưng chấp nhận mất cập nhật giữa các snapshot.
- Bật **AOF** khi giá trị của trạng thái cache gần crash đủ cao để bù chi phí I/O.
- Bật cả RDB và AOF nếu chính sách backup/recovery có lý do, sau khi hiểu **thứ tự Redis dùng nguồn persistence để load** và tác động I/O.
- Dùng deployment/namespace riêng cho cache và trạng thái cần bền.

Không thể chọn một phương án chỉ từ câu “Redis dùng làm cache” nếu **origin không thể chịu tải khi cache mất**.

## 7. Khi tắt persistence là quyết định hợp lý

Ví dụ một cache có:

- Dữ liệu nguồn là database có backup/HA và có quyền truy cập đọc.
- Redis chỉ chứa DTO, query result, negative marker có TTL ngắn.
- Caffeine L1 ở các pod có thể hấp thụ một phần read khi Redis restart.
- Ứng dụng có single-flight, origin rate/concurrency limit và bounded queue.
- Cache warmup/preload theo ngân sách, không tạo request storm.
- SLO chấp nhận giảm hit rate một khoảng ngắn sau sự cố.

Khi đó **tắt persistence** có thể giảm disk write, rewrite/fork overhead và đơn giản hóa recovery. Nhưng vẫn phải chuẩn bị:

```text
Redis empty -> nhiều L1 misses hỏi L2 -> nhiều L2 misses
              -> origin load tăng -> miss latency tăng
```

### 7.1. Rủi ro nếu chỉ nhìn “dữ liệu tái tạo được”

Một nguồn chỉ cho phép 2.000 read/s, trong khi Redis bình thường hấp thụ 20.000 read/s. Khi Redis trống, không thể “tự động đọc lại hết” mà vẫn giữ SLO nếu không có backpressure và warmup.

**Có thể tái tạo được** là tính chất dữ liệu. **Tái tạo được đúng lúc, đúng tốc độ và đúng chi phí** là tính chất kiến trúc. Hai điều phải được đánh giá riêng.

### 7.2. Redis replication không tự giải quyết mọi lần mất cache

Nếu chỉ một primary lỗi và replica còn dữ liệu, failover có thể giữ nhiều cache entries ngay cả khi persistence bị tắt. Nhưng khi **toàn deployment restart**, replica đồng loạt mất trạng thái hoặc sự cố vùng ảnh hưởng nhiều node, cache có thể lạnh.

Không thiết kế “tắt persistence nhưng replicas luôn giữ cache” như một bảo đảm tuyệt đối. Phải thử **restart một node**, **restart toàn cluster** và **failover khi replication lag**.

## 8. RDB có thể hữu ích như một phương án warm-start

Giả sử Redis L2 chứa một hot set lớn và database nguồn không đủ headroom để tải lại tất cả cùng lúc. Một snapshot RDB được tạo định kỳ có thể làm Redis restart với **nhiều key còn hiệu lực**, giảm lượng miss đột ngột.

Nhưng nên đặt câu hỏi:

- Trong snapshot, bao nhiêu key sẽ **đã hết TTL** khi Redis trở lại?
- Bao nhiêu key thuộc **thế hệ cache cũ** hoặc đã invalidation?
- Bao nhiêu key **thật sự hot** sau restart, thay vì chỉ nhiều key ít dùng?
- Snapshot mất bao lâu để ghi? Có ảnh hưởng p95/p99 của Redis?
- Phục hồi RDB mất bao lâu trên cùng loại disk/container?
- Có đủ disk và memory headroom để fork/snapshot khi traffic ghi cao?

### 8.1. Dữ liệu nóng khác dữ liệu nhiều

RDB chứa 5 triệu key chưa chắc hữu ích hơn 100.000 key hot. Nếu 4,9 triệu key là query một lần rồi không tái sử dụng, Redis có thể khôi phục nhiều RAM nhưng hit rate tăng ít.

**Ưu tiên đo phần traffic được hấp thụ sau restart**, không chỉ `DBSIZE` hoặc số bytes của snapshot.

### 8.2. Ảnh chụp cũ không đồng nghĩa giá trị sai

Một snapshot cũ có thể chứa entry v41 nhưng Redis cache key cũng có TTL chỉ 30 giây. Nếu hệ thống restart vài giờ sau, entry hết hạn sẽ không được phục vụ như còn hợp lệ.

Ngược lại, nếu TTL dài và source commit v42 nhưng sự kiện invalidation không còn được nhận, v41 vẫn có thể được phục hồi và phục vụ **trong phần TTL còn lại**. Vì vậy, phải kiểm tra **cả expiry và source-version/freshness contract**.

## 9. AOF có thật sự cần thiết để giữ từng cache update?

Câu hỏi không phải “AOF có bền hơn RDB không?” mà là “**mỗi update cache được giữ thêm** có giá trị vận hành bao nhiêu?”

Giả sử:

```text
Một Product v41 đã có trong RDB.
Một lượt refresh cập nhật Product v42 vào Redis.
Redis crash trước snapshot RDB kế tiếp.
```

- Với **RDB-only**, có thể load lại v41 từ snapshot nếu còn hợp lệ.
- Với **AOF phù hợp**, có thể load lại v42 nếu thao tác đó đã được lưu an toàn.
- Với **no persistence**, Redis trống và sẽ phải lấy lại từ nguồn.
- Trong mọi trường hợp, nếu nguồn đã lên v43, cả v41 lẫn v42 đều là cache candidate cũ.

AOF giúp khôi phục **nhiều thay đổi của Redis hơn**, chứ không biến dữ liệu Redis trở thành authority của nguồn.

### 9.1. Chi phí của một AOF write không chỉ là số bytes

- Ghi append vào storage.
- Fsync theo `appendfsync`.
- Bật rewrite khi file tăng.
- Copy-on-write memory trong rewrite.
- Tải startup nếu file/segment lớn.
- Disk quota, persistence corruption, alerting và vận hành sửa file.
- Ảnh hưởng đến request latency khi disk chậm.

Nếu origin read rẻ và cache tự nóng nhanh, AOF có thể **không đáng**. Nếu origin rate-limited, Redis phục vụ khối lượng lớn và restart hiếm nhưng rất tốn tiền, AOF có thể là lựa chọn cần cân nhắc sau thử tải.

## 10. Ước lượng ảnh hưởng của cold cache tới nguồn

Một phương án định lượng đơn giản:

- Redis L2 nhận `Q` logical lookups/s sau khi L1 miss.
- Redis bình thường có hit rate `hWarm`.
- Redis vừa restart trống có hit rate `hCold` trong cửa sổ đầu.
- Cửa sổ phục hồi quan tâm có độ dài `T` giây.

Với mô hình **mỗi L2 miss tương ứng một origin-path lookup**, số lượt đi đường nguồn tăng thêm ước lượng:

```text
Additional origin-path lookups
  ≈ Q × (hWarm - hCold) × T
```

Ví dụ minh họa:

```text
Q = 10.000 L2 lookups/s
hWarm = 90% = 0,90
hCold = 10% = 0,10
T = 120 giây

Additional origin-path lookups
  ≈ 10.000 × (0,90 - 0,10) × 120
  = 960.000 lượt đi đường nguồn
```

**960.000 không nhất thiết là số database RPC thực**, vì:

- Single-flight có thể gộp nhiều miss cùng key thành một loader.
- Rate/concurrency limiter có thể từ chối hoặc xếp hàng một phần request.
- Origin retries có thể tăng số RPC.
- Caffeine L1, traffic mix và L2 hit rate thay đổi liên tục trong 120 giây.
- Background prewarm cũng có thể tạo origin calls ngoài request người dùng.

Dùng con số như **upper-level demand estimate**, rồi đo **origin RPC attempts** thực tế trong load test.

### 10.1. So sánh lợi ích của persistence

Nếu snapshot/RDB phục hồi một phần hot set và nâng hit rate giai đoạn đầu từ 10% lên 75%:

```text
Origin-path demand giảm so với Redis trống
 ≈ Q × (0,75 - 0,10) × T
 = 10.000 × 0,65 × 120
 = 780.000 lượt trong cửa sổ giả định
```

Giá trị kinh tế của **780.000 lượt đường nguồn tránh được** phải so với **disk/CPU/memory overhead**, thời gian Redis load snapshot và mức giá trị thực của các key đã phục hồi.

**Đừng đánh giá persistence chỉ bằng kích thước RDB/AOF.** Một snapshot 2 GiB có thể khôi phục 2 GiB key nhưng hầu hết không được dùng; một snapshot nhỏ hơn có thể đủ giữ hot set quan trọng.

## 11. Persistence không bảo đảm dữ liệu phục hồi còn đúng

Một race rất quan trọng:

```mermaid
sequenceDiagram
    participant DB as Source database
    participant R as Redis cache
    participant P as Persistence
    participant E as Invalidation consumer
    DB->>R: Cache product v41
    R->>P: Snapshot/AOF ghi nhận v41
    DB->>DB: Commit product v42
    Note over R,E: Redis offline, consumer bỏ lỡ event v42
    R->>P: Restart và load cache v41
    Note over R: v41 vẫn chưa hết TTL
    DB-->>R: Nguồn hiện tại là v42
    Note over R: Nếu không revalidate, reader có thể nhận v41
```

**RDB/AOF bảo vệ trạng thái Redis khỏi mất do restart ở mức tương ứng, không bảo vệ cache khỏi stale data khi nguồn thay đổi**. Mất cache hoàn toàn có thể tạo **miss an toàn hơn** (đọc lại nguồn), trong khi khôi phục value cũ có thể tạo **hit sai** nếu thiếu giao thức freshness.

### 11.1. Điều gì bảo vệ tính đúng đắn?

Tùy hợp đồng nghiệp vụ:

- **TTL/hard freshness deadline** gắn với lần xác nhận nguồn, không reset tùy tiện khi load/copy.
- **Source version** đi cùng payload của một snapshot đáng tin.
- **Invalidation event** có cơ chế replay hoặc reconciliation khi Redis offline.
- **Generation/high-watermark/tombstone** để không đưa lại giá trị thuộc thế hệ cũ.
- **Đường đọc có thẩm quyền** cho quyết định quyền, thanh toán hoặc tồn kho quan trọng.
- **Rebuild/flush có kiểm soát** khi không thể xác minh cache khôi phục.

### 11.2. TTL đã hết trong lúc Redis offline

Redis lưu thông tin expiry cần thiết để khôi phục semantics thời hạn, không nên hiểu Redis restart là “mỗi key lại được một TTL đầy đủ từ đầu”. Một key đã hết thời hạn theo đồng hồ sẽ không được phục vụ như còn hợp lệ sau load.

Tuy nhiên:

- TTL còn hiệu lực **không bảo đảm source version còn mới**.
- Mốc thời gian và clock skew cần xem xét khi downtime/khởi động trên host khác.
- Restore từ file sao lưu cũ có thể dẫn đến rất nhiều key đã hết hạn, nên warm-start không đạt kỳ vọng.
- Negative cache marker và search result cũng có thể đã sai theo dữ liệu nguồn dù TTL chưa hết.

### 11.3. Persistence và quyền truy cập dữ liệu

Nếu cache chứa entitlement/permission snapshot, khôi phục một bản quyền cũ có thể nguy hiểm hơn cache miss. Không bật persistence rồi xem mọi entry đã hồi phục là đáng tin với quyết định phân quyền. Nơi quyết định quan trọng cần nguồn có thẩm quyền hoặc cơ chế epoch/version mạnh.

## 12. Replication và Sentinel/Cluster không thay thế hoàn toàn persistence

Trong triển khai phân tán, có thể có:

```text
            +------------------+
Writes ---> | Redis primary    |
            +------------------+
                    |
          async replication
                    |
            +------------------+
Reads? <--- | Redis replica    |
            +------------------+
```

Replication sao chép trạng thái Redis qua node khác để cải thiện availability hoặc phân tải. **Độ trễ replication và failover** có nghĩa một số cache writes cuối có thể chưa đến replica.

### 12.1. Khác biệt quan trọng

- **Replication:** giữ bản sao sống trên node khác, nhưng không bảo đảm mọi write đã được replica nhận trước ACK của primary.
- **Persistence:** giữ dữ liệu ở storage để node có thể load sau restart.
- **Sentinel/Cluster failover:** chọn/định tuyến sang node thay thế; không tự xác minh sourceVersion.
- **Application cache logic:** quyết định MISS, fallback và version/freshness.

Ngay cả khi Redis có replica, vẫn cần xử lý miss/đọc lại nguồn sau failover. Ứng dụng không được giả định mọi key đã viết ở primary đều xuất hiện ở replica ngay lập tức.

### 12.2. Tắt persistence trong replicated topology

Nếu Redis đóng vai trò cache hoàn toàn có thể tái tạo, có thể cân nhắc tắt persistence **sau khi phân tích topology và cơ chế restart**. Cần đặc biệt thận trọng khi primary tự khởi động lại **trống** trong lúc replica còn dữ liệu: orchestration/replication topology có thể dẫn đến tình huống trạng thái trống thay thế bản sao mong muốn.

Phải kiểm thử shutdown/restart/failover thật, không chỉ tắt hai dòng cấu hình rồi mặc định replication sẽ giải quyết mọi trường hợp.

### 12.3. Redis Cluster

Redis Cluster phân mảnh key theo slot, với primary/replica theo shard:

- Persistence được quản lý theo **node và deployment**, không phải một file duy nhất đại diện toàn cluster.
- RDB/AOF của một shard không phải ảnh chụp transaction nhất quán **trên toàn cluster**.
- Một số key đã khôi phục ở shard A, shard B lạnh hoặc chưa sẵn sàng; application phải chịu partial cache availability.
- Hash tag đặt các key liên quan vào cùng slot khi cần multi-key atomicity, nhưng không tạo transaction Redis ↔ database.
- Rebalancing/failover có thể ảnh hưởng cache hit/latency; theo dõi cả per-shard load.

### 12.4. Managed Redis

Dịch vụ Redis managed có thể áp:

- Cơ chế snapshot/backup riêng hoặc chính sách durability bị ràng buộc.
- Giới hạn quyền dùng `CONFIG SET` hoặc sửa `redis.conf`.
- Persistent disks và failover không giống Redis tự vận hành.
- Tự động reshard/restart/upgrade, SLA/RPO/RTO theo nhà cung cấp.

Không hướng dẫn người vận hành “tắt AOF bằng lệnh” khi môi trường không cho phép. Cần xem cấu hình/khả năng từ provider và đo ảnh hưởng thực tế.

## 13. Chi phí bộ nhớ khi RDB/AOF chạy nền: fork và CoW

Một Redis process có dataset lớn có thể phải `fork` tiến trình con để tạo snapshot hoặc rewrite AOF. Cơ chế copy-on-write (CoW) cho phép các trang nhớ được chia sẻ lúc đầu, nhưng khi parent tiếp tục ghi vào một trang sau fork, hệ điều hành có thể phải tạo bản sao trang đó để child vẫn thấy trạng thái snapshot.

```text
T0  Redis dùng 8 GiB RAM cho dataset
T1  Fork child để snapshot/rewrite
T2  Primary vẫn xử lý nhiều SET/DEL
T3  Những trang bị sửa phát sinh CoW
T4  Memory sử dụng có thể tăng đáng kể trước khi child hoàn tất
```

**Không phải cứ fork là RAM sẽ tăng gấp đôi**. Mức CoW phụ thuộc số trang bị thay đổi, thời gian child sống, access pattern, allocator và OS. Nhưng với dataset lớn và write rate cao, **headroom phải được thiết kế**, nếu không có thể gặp OOM/swap/p99 tăng.

### 13.1. Ba loại chi phí khác nhau

| Chi phí | Dấu hiệu |
| --- | --- |
| Fork pause | Event loop có thể bị ngắt ngắn khi tạo child |
| Copy-on-write memory | RSS/CoW tăng trong thời gian snapshot/rewrite |
| Disk I/O | Latency cao khi ghi RDB/AOF, cạnh tranh với I/O khác |

AOF `everysec` cũng phát sinh sync I/O định kỳ; AOF rewrite có thêm khối lượng đọc/ghi lớn. Các chi phí này có thể xuất hiện khi cache có **write churn cao**, dù key/value đều có thể tái tạo.

### 13.2. Ngân sách RAM không chỉ bằng `maxmemory`

`maxmemory` giới hạn theo cách Redis tính memory phục vụ eviction; nhưng container/VM vẫn cần headroom cho:

- Fork/CoW của snapshot/rewrite.
- Replication buffers, client output buffers, allocator fragmentation.
- Redis process/OS/native overhead.
- Cấu trúc persistence và các temporary buffers.
- Workload burst hoặc data migration.

Không đặt `maxmemory` bằng **toàn bộ container memory limit** rồi mặc định an toàn khi BGSAVE/rewrite.

### 13.3. Khi thấy OOM lúc BGSAVE/AOF rewrite

Hãy kiểm tra:

- Redis `used_memory`, `used_memory_rss` và CoW metrics nếu phiên bản hỗ trợ.
- `latest_fork_usec`, thời gian BGSAVE/rewrite và disk throughput.
- Write QPS, thay đổi value lớn, key churn.
- Headroom giữa `maxmemory`, RSS và container limit.
- Có job snapshot/rewrite chạy lúc peak traffic không?
- Có thể giảm tần suất persistence hoặc tách cache-only deployment không?

Không vội “tăng TTL để giảm write” nếu làm mất freshness. Giảm write churn phải đi cùng kiểm soát tính đúng đắn.

## 14. Disk I/O, fsync và cơ chế xử lý lỗi persistence

Với RDB/AOF bật, Redis có thể gặp các lỗi vốn không xuất hiện ở cùng mức trong cache thuần RAM:

- Disk full/quota exceeded.
- Permission/storage mount sai.
- File system read-only hoặc I/O errors.
- AOF write/fsync lag.
- BGSAVE thất bại.
- AOF rewrite bị ngắt.
- Startup cần xử lý file hỏng hoặc thiếu.
- Storage bandwidth bị chia sẻ với tác vụ khác.

### 14.1. `stop-writes-on-bgsave-error`

Redis có cấu hình liên quan việc **dừng nhận write** khi snapshot theo chính sách bị lỗi. Nếu bật cơ chế này, một sự cố disk có thể khiến các lệnh ghi cache bị từ chối.

Đối với Redis chỉ làm cache, điều đó có thể đáng ngạc nhiên: **database nguồn vẫn khỏe**, nhưng `SET` cache lại lỗi vì không thể tạo snapshot. Phải quyết định:

- Có muốn Redis tiếp tục phục vụ cache reads không?
- Khi cache writes thất bại, request có thể lấy dữ liệu từ nguồn và không cache được không?
- Hệ thống có cảnh báo disk/persistence lỗi rõ ràng không?
- Nếu tắt dừng-write, đội ngũ có chấp nhận mất khả năng lưu snapshot mà không che giấu sự cố không?

**Không mặc định khuyên tắt safety flag** cho mọi Redis deployment; nếu instance đang giữ dữ liệu không thể tái tạo thì tác động hoàn toàn khác.

### 14.2. AOF `appendfsync always` có làm cache “an toàn nhất” không?

Nó tăng mức cố gắng flush bền theo từng write, nhưng:

- Không làm cache data thành mới nhất so với source.
- Không giải quyết race giữa invalidation và stale refill.
- Có thể làm Redis write path chậm đáng kể khi disk yếu.
- Không tạo transaction đồng bộ với database.
- Không loại bỏ mọi failure mode của disk/hardware/replication.

Độ an toàn nghiệp vụ của cache phụ thuộc **hợp đồng dữ liệu và source**, không chỉ cường độ fsync.

## 15. Ví dụ cấu hình A: Redis cache không persistence

**Chỉ dùng trong môi trường/instance đã xác nhận mọi key có thể tái tạo, không chứa state nghiệp vụ duy nhất.** Ví dụ `redis.conf`:

```conf
# Tắt snapshot tự động.
save ""

# Tắt append-only persistence.
appendonly no

# Ngân sách cache: chỉ là ví dụ, không phải toàn RAM container.
maxmemory 2gb
maxmemory-policy allkeys-lfu
```

Ý nghĩa:

- `save ""` vô hiệu hóa **các trigger snapshot tự động** do `save`, không bảo đảm không bao giờ có hoạt động RDB tạm thời do replication hoặc lệnh vận hành.
- `appendonly no` tắt AOF persistence.
- `maxmemory` và `allkeys-lfu` cho phép eviction dữ liệu cache theo chính sách khi tới ngân sách.
- Sau **mất toàn bộ trạng thái process và không còn replica còn dữ liệu**, cache có thể trống; cần origin fallback và warmup.

`allkeys-lfu` là một policy eviction phù hợp để cân nhắc khi có hot/cold skew; hiệu quả thực phụ thuộc workload và cấu hình. Không suy nó hoàn hảo trong mọi trace.

### 15.1. Ràng buộc quan trọng

- Tắt persistence không có nghĩa Redis không bao giờ ghi bất kỳ file nào trong mọi hoạt động quản trị/replication.
- Lệnh `BGSAVE` thủ công vẫn có semantics riêng nếu operator thực thi.
- Nếu dùng Redis managed, quyền/config có thể khác.
- Nếu instance đang chứa lock, queue hoặc idempotency state, đây có thể là cấu hình **không hợp lệ**.
- Trước thay đổi production, cần test recovery cả primary và replicas.

## 16. Ví dụ cấu hình B: RDB định kỳ để giảm cold-start

```conf
# Minh họa snapshot; điều chỉnh thresholds sau đo đạc.
save 300 1000
save 900 1

appendonly no

maxmemory 2gb
maxmemory-policy allkeys-lfu

# Nếu dùng RDB thực tế, cần giám sát disk và trạng thái save.
dbfilename dump.rdb
dir /var/lib/redis
```

Tác dụng:

- Tạo snapshot theo các ngưỡng được cấu hình.
- Có dữ liệu để load khi Redis restart nếu RDB hợp lệ.
- Chấp nhận các thay đổi sau snapshot chưa chắc được giữ.
- Cần đo `rdb_last_bgsave_status`, thời gian snapshot, fork/CoW, disk/IOPS và cold-start hit rate.

### 16.1. Có nên tạo snapshot đúng trước deployment?

Có thể có ích trong một số quy trình có kiểm soát, nhưng không bảo đảm snapshot chứa dữ liệu **sẽ còn mới khi deploy hoàn tất**. Nếu rollout làm key schema từ k2 sang k3, snapshot k2 có thể ít giá trị cho pod k3.

Vì thế:

- Định nghĩa key schema/codec compatibility trước.
- Tính TTL và hotness còn lại khi restart.
- Đo load time và Redis readiness, không chờ hệ thống phục vụ client khi chưa sẵn sàng.
- Không cho prewarm đẩy database vượt ngân sách ngay sau deploy.

## 17. Ví dụ cấu hình C: AOF để giữ nhiều cache state hơn

```conf
# Minh họa AOF; cần đánh giá disk/fsync/rewrite đầy đủ.
appendonly yes
appendfsync everysec

# Có thể chọn thêm RDB theo mục tiêu vận hành.
save ""

maxmemory 2gb
maxmemory-policy allkeys-lfu

# Rewrite thresholds là ví dụ, kiểm tra theo Redis version/config.
auto-aof-rewrite-percentage 100
auto-aof-rewrite-min-size 64mb
```

Ưu điểm có thể đạt:

- Khôi phục thêm nhiều update cache gần crash so với snapshot RDB thưa.
- Giảm warmup load khi Redis restart và AOF được load thành công.
- Có thể hỗ trợ phục hồi nội dung cache phức tạp nếu key/value chưa hết hạn.

Đánh đổi:

- Append write/fsync I/O liên tục.
- AOF growth và rewrite.
- Fork/CoW/disk space khi rewrite.
- Startup load/corruption handling.
- Có thể khôi phục value stale khi database thay đổi mà invalidation không được quan sát.

**Không tự áp dụng bộ cấu hình này vào cluster thật.** Các node/shard cần topology, disk, container headroom, backup, failover policy và tests phù hợp.

### 17.1. Những điều phải xác nhận trước khi bật AOF

- Redis version và layout AOF thực tế (single/multi-part).
- Available disk và write bandwidth.
- Redis `appendfsync` hiện hành và phần có thể thay đổi trong managed environment.
- Thời gian AOF rewrite trong workload nặng.
- Startup reload time với dataset hiện tại.
- Mức cache hit phục hồi và số origin requests tránh được.
- Corrupt-file recovery runbook và backup/rollback.

Nếu nguồn có thể trả dữ liệu trong vài giây và Redis vừa restart trống cũng không ảnh hưởng SLO, AOF thường có ít giá trị hơn so với chi phí nó thêm vào.

## 18. Đọc cấu hình và telemetry trước khi quyết định

Để biết một Redis node thật sự đang chạy chính sách nào, ưu tiên các command kiểm tra **read-only**, khi quyền cho phép:

```redis
CONFIG GET save
CONFIG GET appendonly
CONFIG GET appendfsync
CONFIG GET maxmemory
CONFIG GET maxmemory-policy

INFO persistence
INFO memory
INFO stats
```

**Lưu ý:** managed Redis có thể giới hạn `CONFIG GET`/`CONFIG SET`; nếu không có quyền, dùng công cụ provider và mô tả cấu hình deployment.

### 18.1. Những trường nên xem trong `INFO persistence`

| Ví dụ metric Redis | Ý nghĩa theo mục tiêu điều tra |
| --- | --- |
| `rdb_bgsave_in_progress` | Có snapshot nền đang chạy? |
| `rdb_last_bgsave_status` | Lần snapshot gần nhất thành công? |
| `rdb_last_bgsave_time_sec` | Thời gian save gần nhất |
| `rdb_changes_since_last_save` | Quy mô thay đổi từ lần snapshot theo metric |
| `aof_enabled` | AOF đang bật? |
| `aof_rewrite_in_progress` | Có rewrite đang chạy? |
| `aof_last_bgrewrite_status` | Trạng thái lần rewrite gần nhất |
| `aof_current_size` | Quy mô AOF đang theo dõi |
| `aof_base_size` | Quy mô tham chiếu cho rewrite |
| `aof_delayed_fsync` | Chỉ báo fsync bị trễ (nếu phiên bản cung cấp) |
| `loading` | Redis đang trong pha tải dữ liệu? |

Tên/khả năng một số field có thể khác theo Redis version và provider; **không giả định mọi field luôn tồn tại**. Hãy lấy telemetry từ node/shard thực tế trước khi xây alert.

### 18.2. Bộ metric vận hành cần có

- Redis `used_memory`, RSS, fragmentation và headroom container.
- Persistence fork time/CoW memory, snapshot duration và error.
- AOF fsync delay, rewrite duration, disk free/IOPS/latency.
- Startup duration, thời gian Redis sẵn sàng, key count/usable hot set.
- L1/L2 hit rate riêng, **Redis L2 miss/timeout** theo workload ứng dụng.
- Origin QPS, active connections, retries, timeout và circuit breaker.
- API response p50/p95/p99, error rate và số request bị overload.
- Expired/evicted keys, TTL distribution, stale served và invalidation lag.
- Replication lag, failover count và trạng thái per-shard.

### 18.3. Redis INFO không thay chỉ số của service

Redis `keyspace_hits` và `keyspace_misses` có phạm vi server, có thể bao gồm nhiều ứng dụng/metadata lookups. Để đo Redis L2 hit của catalog, hãy instrument **Redis adapter** theo logical lookup của ứng dụng.

Nếu một pod có L1 Caffeine hit 95%, Redis chỉ nhìn thấy 5% lookup còn lại. Không chia số Redis keyspace hits cho tổng HTTP requests rồi tự coi là hit rate toàn hệ thống.

## 19. Caffeine L1 và Spring Cache khi Redis phục hồi

Một kiến trúc hai tầng có thể có:

```text
[API / Spring application]
           |
       Caffeine L1
           |
        Redis L2
           |
      Origin database
```

Khi Redis restart trống, Caffeine của những pod **không restart** có thể tiếp tục phục vụ một phần hot key còn TTL. Pod mới triển khai đồng thời có L1 lạnh nên có thể khuếch đại tải xuống Redis và nguồn.

### 19.1. Spring Cache không tự tạo L1+L2 chỉ bằng annotation

```java
@Cacheable(
    cacheNames = "product-detail",
    key = "#tenantId + ':' + #sku"
)
public ProductSnapshot loadProduct(String tenantId, String sku) {
    return repository.loadFromSource(tenantId, sku);
}
```

`@Cacheable` sử dụng provider/`CacheManager` được cấu hình; nó không tự tạo đường Caffeine L1 → Redis L2 nếu bạn không có adapter/điều phối tương ứng.

**Khi Redis trống**, cách xử lý nên nằm ở đường cache-aside/loader được bảo vệ, ví dụ:

1. L1 hit hợp lệ → trả.
2. L1 miss, Redis L2 hit hợp lệ → populate L1 với remaining freshness TTL.
3. Redis L2 miss → single-flight, rate/concurrency admission tới nguồn.
4. Nguồn trả snapshot + sourceVersion → conditional publish L2 và L1 theo hợp đồng.
5. Redis unavailable → fallback/fail-safe theo loại dữ liệu, không cache lỗi thành NOT_FOUND.

### 19.2. Pseudocode khôi phục an toàn

```text
readProduct(key):
    value = caffeineL1.getIfPresent(key)
    if valid(value):
        return value

    value = redisL2.get(key)
    if valid(value):
        caffeineL1.putWithRemainingLifetime(key, value)
        return value

    return singleFlight(key, () -> {
        if (!originLimiter.tryAcquire()):
            return permittedStaleFallbackOrReject()

        candidate = source.readSnapshotWithVersion(key)
        validate(candidate)

        redisL2.conditionalPublish(candidate)
        caffeineL1.putWithRemainingLifetime(key, candidate)

        return candidate
    })
```

**Đây là pseudocode hợp đồng**, không phải một API Caffeine/Spring có tên y hệt. Nó nhấn mạnh hai điểm:

- Persistence chỉ ảnh hưởng **Redis có value sau restart hay không**.
- Dữ liệu khôi phục và dữ liệu mới nạp vẫn phải qua **validation, TTL/version và chính sách nạp nguồn**.

### 19.3. Không kéo dài tuổi dữ liệu vì cache được khôi phục

Một Redis entry v41 được khôi phục từ RDB/AOF, rồi ứng dụng copy vào Caffeine L1 với `expireAfterWrite(5m)`. Nếu source freshness deadline chỉ còn 30 giây, L1 không được cấp thêm 5 phút mới từ thời điểm copy.

Hãy mang `validUntil`/hard deadline cùng payload và dùng **remaining TTL**, hoặc kiểm tra deadline trong đường đọc khi phù hợp. Đây là yêu cầu freshness **độc lập** với bật/tắt RDB/AOF.

## 20. Khởi động lạnh: single-flight, limiter và prewarm

Một cache mất toàn bộ dữ liệu sau restart có thể tạo **cache stampede** ngay khi mở lại lưu lượng.

```mermaid
flowchart TD
    A[Redis restart: cache lạnh] --> B[Nhiều L1 misses từ các pod]
    B --> C[Redis L2 miss hàng loạt]
    C --> D{Single-flight theo key}
    D --> E[Loại bớt loads trùng]
    E --> F[Rate + concurrency limiter]
    F --> G{Còn ngân sách nguồn?}
    G -->|Có| H[Gọi nguồn với deadline]
    H --> I[Ghi lại cache hợp lệ]
    G -->|Không| J[Fallback hợp lệ hoặc reject có kiểm soát]
```

### 20.1. Vì sao single-flight cần cả trên key và ngân sách tổng?

Single-flight gộp nhiều request hỏi **cùng một key** trong phạm vi điều phối. Nhưng nếu 50.000 key khác nhau đều miss, vẫn có thể có hàng chục nghìn origin loads độc lập.

Cần thêm:

- **Rate limit** số lượt bắt đầu gọi nguồn/giây.
- **Concurrency limit** số lượt gọi nguồn đang chạy.
- **Bounded queue** và timeout, tránh chờ vô hạn.
- **Retry backoff có jitter**; retry cũng dùng ngân sách nguồn.
- **Circuit breaker** khi origin đang lỗi.
- Chính sách **stale fallback** chỉ trong hard freshness SLA được phép.

### 20.2. Prewarm có ngân sách

Một job prewarm không nên đồng loạt gửi `MGET`/DB query cho mọi key đã từng có. Nên:

1. Chọn hot keys bằng dữ liệu access pattern (không phải lấy tùy tiện toàn namespace cũ).
2. Phân bổ budget riêng cho prewarm, thấp hơn hoặc tách khỏi request tương tác.
3. Tránh tạo một key nóng trong nhiều pod cùng lúc.
4. Tuân thủ TTL/sourceVersion/invalidation.
5. Dừng hoặc giảm tốc khi origin CPU/QPS/p99 vượt ngưỡng.
6. Quan sát warmup progress theo **traffic hit phục hồi**, không chỉ tổng key được nạp.

Nếu source rate-limited ở 500 read/s, prewarm 50.000 keys trong 1 giây là không khả thi dù dữ liệu có thể tái tạo.

### 20.3. Đừng để warmup làm cache sai

Snapshot phục hồi nhiều value cũ, còn job prewarm lại đọc dữ liệu từ replica trễ. Nếu chỉ `SET` không điều kiện, loader cũ có thể ghi đè v42 bằng v41.

Với dữ liệu yêu cầu không ghi lùi, dùng **sourceVersion, generation/fencing và conditional publish**. Cold-start protection phải giữ cả performance và correctness.

## 21. Đánh giá RTO và RPO theo nghĩa cache

**RTO** (*Recovery Time Objective*) và **RPO** (*Recovery Point Objective*) vẫn là ngôn ngữ hữu ích, nhưng cần áp dụng đúng:

- Với một database nguồn, RPO là mức dữ liệu nghiệp vụ được phép mất.
- Với **cache-only Redis**, mất toàn bộ cache entries có thể chấp nhận về dữ liệu nhưng không chấp nhận về **thời gian phục hồi hiệu năng**.

Do đó nên đặt thêm các SLO rõ hơn:

```text
Redis ready time sau restart       <= ngưỡng vận hành
L2 hit rate đạt lại 80%            <= 5 phút (ví dụ)
Origin QPS khi warmup              <= ngân sách nguồn
API p99 trong warmup               <= ngưỡng suy giảm cho phép
Stale data violations              = 0 theo domain (nếu yêu cầu)
Cache load/decode errors           <= ngưỡng
```

Các con số chỉ là **mẫu SLO để thảo luận**, không phải khuyến nghị mặc định.

### 21.1. Một snapshot gần nhất không nhất thiết cải thiện RTO

RDB còn đó, nhưng nếu Redis cần nhiều phút đọc file và phục hồi dataset rất lớn, việc Redis trở lại phục vụ client có thể chậm hơn kịch bản khởi động trống rồi làm nóng dần có kiểm soát.

Cần đo **time to ready** và **time to useful hit rate**, không đồng nhất “có file persistence” với “khôi phục nhanh”.

### 21.2. Một RPO cache chặt không tự tốt hơn

Giữ mọi cache update cuối cùng có thể tốn nhiều fsync hơn lợi ích. Nếu nguồn là authority, câu hỏi thực tế là: “**khôi phục thêm những cache entries nào thực sự giảm tải sau sự cố?**”

Một vài entry mất gần crash có thể không quan trọng nếu chúng là cold keys. Ngược lại, mất key hot có thể gây stampede. Đặt chính sách theo **lợi ích phục vụ**, không chỉ số lệnh Redis được bền hóa.

## 22. Test crash/restart và failover có kiểm soát

Không chỉ đọc `redis.conf` rồi kết luận chiến lược thành công. Phải thử nghiệm trong staging với workload giống thực tế.

### 22.1. Test A — không persistence, restart toàn deployment

```text
1. Xác nhận mọi key đang test đều là cache tái tạo được.
2. Bật Redis với save "" và appendonly no.
3. Warm hot set có giới hạn; ghi hit rate và origin QPS baseline.
4. Mô phỏng mất toàn Redis node/cluster ở môi trường test.
5. Khởi động lại từ trạng thái trống theo topology.
6. Đo Redis ready, L2 hit rate, origin RPC/s, API p95/p99.
7. Xác minh single-flight, limiter, fallback và độ mới.
```

**PASS:** không mất dữ liệu nghiệp vụ, không vỡ origin budget, request có hành vi quá tải đúng hợp đồng, cache nóng lại trong giới hạn và không serve stale trái phép.

### 22.2. Test B — RDB snapshot cũ

```text
1. Nạp cache từ sourceVersion v41.
2. Chụp RDB trong môi trường test.
3. Database commit v42; đưa event invalidation vào pipeline.
4. Redis offline và restart từ RDB cũ theo kịch bản.
5. Đo số key còn TTL/đã expire và tỷ lệ hit phục hồi.
6. Kiểm tra reader không được serve v41 trái hợp đồng.
7. Đo thời gian RDB load và origin burst còn lại.
```

**PASS:** RDB giúp khôi phục key khi có ích, nhưng expired/stale entry không được coi hợp lệ chỉ vì có trong snapshot.

### 22.3. Test C — AOF `everysec` và lỗi storage

```text
1. Bật AOF trong staging với disk/quota thực tế.
2. Tạo workload SET/DEL/expiry tương tự production.
3. Đo Redis write p95/p99, disk IOPS, fsync delay và AOF growth.
4. Mô phỏng crash/restart trong các mốc khác nhau.
5. Xác nhận số key có thể khôi phục, thời gian load.
6. Tạo AOF rewrite khi có nhiều write, theo dõi fork/CoW/RSS.
7. Thử disk full/storage error ở môi trường test có quy trình rollback.
```

**PASS:** hoạt động write, replay, rewrite và failure handling nằm trong ngân sách; code vẫn coi cache miss/error là tình trạng có thể xử lý chứ không gây sai dữ liệu.

### 22.4. Test D — failover khi replica trễ

```text
1. Có primary và replica Redis theo topology test.
2. Tạo loạt cache SET đủ nhanh để có lag quan sát được.
3. Mô phỏng primary failure, để replica được promote.
4. Kiểm tra key nào có thể bị mất/khôi phục khác nhau.
5. Quan sát ứng dụng đọc đúng sourceVersion/TTL.
6. Đo API errors, L2 miss burst, origin QPS và thời gian recovery.
```

**PASS:** failover không bị coi là bằng chứng mọi write đã có, và origin fallback không vượt giới hạn.

## 23. Ma trận kiểm thử sự cố và tính đúng đắn

| Sự cố / thử nghiệm | Điều phải xác minh |
| --- | --- |
| Redis restart khi no persistence | Cache có thể trống; app vẫn fallback an toàn |
| Redis restart sau RDB snapshot | Load key/TTL đúng, không reset hard freshness tùy tiện |
| RDB bỏ lỡ last writes | Miss hoặc value cũ được xử lý theo version/SLA |
| AOF replay sau crash | Không giả định replay bảo đảm mọi write cuối |
| AOF rewrite dưới write-heavy load | Disk/CoW và p99 không vượt ngưỡng |
| Disk full khi persistence bật | Redis errors/stop-writes được cảnh báo và xử lý |
| RDB BGSAVE lỗi | Cache-only failure policy đúng; không che dữ liệu nghiệp vụ |
| Cả primary và replicas restart | Nguồn có thể absorb cold cache theo rate limit |
| Failover với replica lag | Redis L2 miss/stale hợp đồng được xử lý |
| DB commit trong Redis downtime | Không phục vụ value cũ sau phục hồi ngoài SLA |
| TTL hết trong thời gian Redis offline | Expired value không được tính là hit hợp lệ |
| Negative marker NOT_FOUND được khôi phục | CREATE/RESTORE invalidation hoạt động |
| Cached price được copy L2→L1 | L1 không kéo dài remaining hard freshness |
| Prewarm 50.000 key | Có quota nguồn và không làm nghẽn request tương tác |
| 500 request cùng hot key miss | Single-flight giảm duplicate loads trong phạm vi có hỗ trợ |
| Nhiều key đồng loạt miss | Global rate/concurrency limiter giữ origin budget |
| Caffeine pod còn dữ liệu nhưng Redis trống | L1 hit và Redis L2 miss được đo riêng |
| Redis Cluster một shard lạnh | Fallback cục bộ đúng key/slot |
| Serializer/key schema đổi sau deploy | Recovery không đọc nhầm payload cũ |
| Cache chứa PII và RDB/AOF giữ file | Access/retention/security policy được bảo đảm |
| No persistence nhưng instance có idempotency state | Phát hiện thiết kế sai, không triển khai |
| Metrics không đủ sample sau restart | Không báo hit rate 100% khi denominator bằng 0 |

## 24. Bảo mật, backup và retention khi dữ liệu cache được ghi ra disk

Một cache có thể chứa product price, phiên người dùng, profile, quyền hoặc thông tin cá nhân. Khi bật persistence:

- RDB/AOF tạo bản sao bytes của cache trên storage.
- File backup có thể tồn tại **lâu hơn TTL của Redis entry** nếu chính sách retention khác nhau.
- Một value đã bị DEL khỏi Redis có thể từng xuất hiện trong snapshot hoặc phần AOF cũ trước rewrite/rotation.
- Backup/recovery có thể đưa lại dữ liệu nhạy cảm hoặc stale nếu không kiểm soát.

Do đó cần:

1. Phân loại dữ liệu và nhu cầu lưu trữ trên disk.
2. Quy định mã hóa storage/backup, quyền truy cập, truyền dữ liệu và quản lý khóa mã hóa.
3. Xác định retention và quy trình purge/rotation khi nghiệp vụ/pháp lý yêu cầu.
4. Tránh ghi raw token/secret/PII vào Redis key.
5. Kiểm tra quyền truy cập file RDB/AOF và snapshot managed service.
6. Trong recovery, xác minh source freshness, tenant/permission và deletion policies.

**Tắt RDB/AOF thường làm giảm phạm vi bản sao lưu lâu dài**, nhưng không tự loại bỏ mọi rủi ro: replication, swap/core dump, log, OS/managed-service snapshot hoặc backup khác có thể vẫn chứa dữ liệu. Phải xem threat model và nền tảng cụ thể.

## 25. Ma trận quyết định cho Redis chỉ dùng làm cache

| Điều kiện hệ thống | Phương án nên thử nghiệm trước | Lý do |
| --- | --- | --- |
| Cache rất ngắn hạn, source chịu được cold-start | **Không persistence** | Giảm I/O và độ phức tạp |
| Cache hot set lớn, restart làm nguồn quá tải | **RDB** hoặc prewarm có giới hạn | Giữ nhiều key hữu ích sau restart |
| Snapshot thưa không giữ đủ hot set; I/O budget dư | **AOF everysec** để so sánh | Có thể khôi phục thêm gần-crash cache writes |
| Write churn cực cao, value sống vài giây | **Không persistence/RDB rất thận trọng** | AOF có thể ghi nhiều dữ liệu sớm hết hạn |
| Source có hard quota, cold miss không chịu được | **Kiểm chứng RDB/AOF + limiter + HA** | Persistence đơn độc không đủ |
| Value nhạy cảm không muốn tồn tại lâu trên disk | **Tách deployment và đánh giá no persistence** | Giảm footprint dữ liệu lưu trữ, nhưng cần security khác |
| Có queue/idempotency/session không tái tạo | **Tách nguồn bền**, không gọi đó là cache-only | Sai kiến trúc nếu mất state gây hậu quả nghiệp vụ |
| Multi-AZ Redis Cluster, failover thường xuyên | **Đo replication + persistence theo shard** | Topology/lag ảnh hưởng hơn một lựa chọn config |
| Managed Redis chỉ hỗ trợ một số chế độ | **Theo chính sách provider đã xác minh** | Không giả định chỉnh config tùy ý |

### 25.1. Công thức quyết định đơn giản

Đừng coi persistence là mục tiêu tự thân. Hãy định nghĩa:

```text
Giá trị lợi ích recovery
  ≈ (origin workload tránh được sau restart)
   + (user latency/SLO violations tránh được)
   + (thời gian warmup rút ngắn)

Chi phí persistence
  ≈ disk + CPU + CoW memory headroom
   + write latency/tail effects
   + startup/rewrite/ops/security complexity
```

Những đại lượng này không cùng đơn vị; đội ngũ cần quy đổi theo **ngân sách chi phí, tần suất sự cố, SLA và risk appetite**. Không tự điền một số “điểm” rồi xem như chứng minh toán học.

### 25.2. Sự kiện hiếm vẫn có chi phí lớn

Nếu restart toàn Redis chỉ xảy ra mỗi quý nhưng mỗi lần làm database quá tải 30 phút, RDB/AOF hoặc warmup tốt có thể đáng đầu tư. Nếu Redis restart thường xuyên do deploy, việc giải quyết **quy trình vận hành** có thể hiệu quả hơn việc tăng fsync.

Cần phân biệt **giảm xác suất sự cố** và **giảm hậu quả khi sự cố xảy ra**.

## 26. Những sai lầm hay gặp

| Nhận định sai | Vì sao sai? | Cách hiểu đúng |
| --- | --- | --- |
| “Redis là cache nên luôn tắt persistence” | Origin có thể không chịu nổi cold-start | Đánh giá recoverability và SLO |
| “Bật AOF là cache luôn mới” | AOF ghi thao tác Redis, không đồng bộ commit DB | TTL, invalidation và sourceVersion riêng |
| “RDB lưu mọi write tới thời điểm crash” | Snapshot tại mốc đã tạo | Có khoảng thiếu thay đổi giữa snapshot |
| “AOF everysec mất tối đa đúng một giây” | Fsync, OS, storage, rewrite và failure mode | Không cam kết tuyệt đối |
| “AOF luôn phải replay hàng triệu lệnh cũ” | Có rewrite/multi-part AOF và base representation | Kiểm tra version/layout thật |
| “Tắt cả hai thì cache luôn trống sau failover” | Replica còn sống có thể giữ state | Phân biệt node failover và total restart |
| “Có replica thì không cần test cold cache” | Replica/cluster vẫn có thể cùng mất hoặc lag | Test full restart/failover |
| “RDB/AOF snapshot là backup DB nguồn” | Chỉ lưu cache state Redis | Backup database ở nơi có thẩm quyền |
| “Load RDB tự reset TTL mọi key” | Redis có expiry metadata | Không cấp full freshness mới sau load |
| “Key còn TTL nghĩa là source còn đúng” | Nguồn có thể đổi khi Redis offline | SourceVersion/invalidation/reconciliation |
| “Fork snapshot không cần thêm RAM” | Copy-on-write có thể dùng nhiều memory | Chừa headroom và đo CoW |
| “AOF rewrite không tốn I/O” | Rewrite tạo dữ liệu/segment mới | Giám sát disk, CPU, fork |
| “maxmemory = RAM container là an toàn” | Còn fragmentation, buffers, CoW, OS | Headroom ngoài maxmemory |
| “stop-writes-on-bgsave-error lỗi là Redis chết hẳn” | Tùy config, write có thể bị từ chối | Phân loại cache error, vận hành disk |
| “Mỗi cache miss là một DB RPC” | Single-flight và retry thay số calls | Đo origin RPC thực |
| “Spring @Cacheable tự phục hồi nhiều tầng” | CacheManager/provider khác nhau | Adapter L1/L2 rõ ràng |
| “Cache restored luôn tốt hơn cache empty” | Restored value có thể stale | Kiểm tra freshness/epoch |
| “Persistence đủ để tránh stampede” | Cache vẫn có miss, TTL và invalidation | Single-flight + limiters |
| “RDB/AOF chỉ có tác động runtime, không bảo mật” | File giữ bytes và tồn tại sau TTL | Storage/backup retention controls |
| “INFO Redis cho biết hit rate riêng catalog” | Server có nhiều workload | Instrument app Redis adapter |
| “Mọi shard có RDB/AOF là snapshot global” | Persist trên node, không atomic cross-cluster | Thiết kế per-slot consistency |

## 27. Checklist trước khi đổi persistence trên một Redis deployment

1. **Phân loại toàn bộ Redis keys:** dữ liệu có thật sự tái tạo từ nguồn không?
2. **Xác định ownership:** service nào ghi/đọc, tenant/domain và TTL/codec.
3. **Phân tích mức chịu tải nguồn:** origin QPS/connection/CPU, retry và quota.
4. **Đo baseline:** Redis hot hit rate, origin QPS, API mean/p95/p99, write QPS.
5. **Định nghĩa recovery SLO:** thời gian Redis ready và hit rate hồi phục.
6. **Định nghĩa correctness:** sourceVersion, hard freshness, invalidation lag và read-after-write.
7. **Kiểm tra topology:** standalone, primary/replica, Sentinel, Cluster, managed service.
8. **Kiểm tra cấu hình thực:** `save`, `appendonly`, `appendfsync`, `maxmemory` và provider defaults.
9. **Đo tài nguyên persistence:** fork/CoW, disk, fsync, rewrite, startup load time.
10. **Kiểm tra disk/backup retention:** nhất là với PII/session dữ liệu nhạy cảm.
11. **Thử no persistence trong staging:** full restart, L2 cold miss, origin overload.
12. **Thử RDB:** snapshot có bao nhiêu hot key còn hợp lệ sau recovery?
13. **Thử AOF:** rewrite/fsync pressure có đáng so với thêm cache hits không?
14. **Thử failover:** replica lag, partial shard outage và cache invalidation.
15. **Tích hợp origin protection:** single-flight, limiter, bounded queue, breaker và backoff.
16. **Tổ chức prewarm có kiểm soát:** không làm nhiễu request tương tác.
17. **Viết runbook rollback:** khi disk lỗi, AOF corrupt, load chậm hoặc origin overload.
18. **Ra quyết định bằng SLO và chi phí:** không dựa vào niềm tin “persist nhiều sẽ tốt”.

## 28. Bài tập tình huống

Một nền tảng catalog có 8 pod Java, mỗi pod dùng **Caffeine L1**, và một **Redis L2** dùng chung với primary/replicas. Database catalog là **source of truth**. Redis hiện chứa khoảng 4 triệu key DTO/query có TTL từ 30 giây tới 30 phút; trong đó một số key cực nóng. Khi Redis khỏe, các pod tạo tổng **10.000 lượt hỏi L2/giây**, với L2 hit rate 90%. Sau khi Redis restart lạnh, hit rate trong hai phút đầu chỉ đạt 10%.

Nhóm muốn chọn trong ba phương án:

```text
A. save "" + appendonly no
B. RDB mỗi vài phút với workload threshold phù hợp
C. AOF appendfsync everysec, có AOF rewrite
```

Ngoài ra, Redis đôi khi dùng để lưu **idempotency key của thanh toán**, một vài sản phẩm thay đổi giá khi Redis đang offline, và hạ tầng có hard container memory limit.

**Câu hỏi:**

1. Nếu Redis trống thì database có bị mất dữ liệu nghiệp vụ không? Những ảnh hưởng nào vẫn xảy ra?
2. Vì sao không thể tắt persistence của **toàn deployment** nếu idempotency state thanh toán là bản duy nhất bảo vệ không xử lý trùng?
3. RDB giúp giảm cold-start bằng cách nào? Những write nào có thể không nằm trong snapshot?
4. AOF khác RDB ở phương thức lưu như thế nào? `everysec` có bảo đảm không mất quá đúng một giây không?
5. Nếu 4 triệu key có TTL rất ngắn và hiếm khi được đọc lại, RDB/AOF có thể tốn kém mà giúp ít về hit rate không?
6. Với `Q=10.000/s`, `hWarm=90%`, `hCold=10%` và `T=120s`, tính số origin-path lookups tăng thêm trong mô hình đơn giản.
7. Vì sao con số câu 6 không nhất thiết bằng số database RPC thực sự?
8. Nếu RDB phục hồi được hot set và khiến `hCold=75%`, có thể giảm bao nhiêu lượt origin-path trong 120 giây so với Redis trống 10%?
9. Vì sao cache v41 được khôi phục từ RDB sau khi DB commit v42 có thể nguy hiểm dù key chưa hết TTL?
10. TTL đã hết hạn trong thời gian Redis offline có được reset đầy đủ khi khởi động không?
11. Khi BGSAVE/AOF rewrite, `fork` và CoW có thể tạo vấn đề gì với container memory?
12. Vì sao `maxmemory=100% container RAM` có thể làm Redis gặp OOM dù cache eviction đã bật?
13. Nếu AOF bị disk full, cần kiểm tra những metric và cách xử lý nào?
14. Có replica còn sống thì phương án A luôn giữ được dữ liệu sau mọi failover/restart không?
15. Caffeine ở các pod giúp gì khi Redis restart? Tại sao rolling deploy đồng thời có thể làm tình hình tệ hơn?
16. Hãy chọn chính sách thử nghiệm đầu tiên cho cache-only workload sau khi **tách idempotency state** sang hệ lưu trữ phù hợp, và giải thích điều kiện đổi quyết định.
17. Hãy đề xuất sáu metric và bốn fault-injection tests để xác nhận phương án đáp ứng SLO, tính đúng đắn và chi phí.

### Gợi ý đối chiếu

1. Không, nếu database là authority; nhưng hit rate, p99 và origin QPS có thể suy giảm mạnh.
2. Mất key idempotency có thể khiến xử lý thanh toán trùng; cần tách và áp durability/transaction theo cam kết.
3. RDB load ảnh chụp trạng thái, không nhất thiết chứa các thay đổi sau snapshot gần nhất.
4. AOF lưu nhật ký thao tác Redis với chính sách fsync; `everysec` không có lời hứa tuyệt đối mất tối đa đúng một giây trong mọi failure mode.
5. Có. Key hết hạn hoặc không được dùng sau restart mang lợi ích hồi phục rất thấp.
6. `10.000 × (0,90 - 0,10) × 120 = 960.000` lượt đường nguồn tăng thêm theo mô hình.
7. Single-flight gộp miss, limiter chặn/chờ, retry/prewarm tạo thêm calls và workload thay đổi.
8. `10.000 × (0,75 - 0,10) × 120 = 780.000` lượt đường nguồn tránh được trong giả định.
9. Persistence không đồng bộ dữ liệu nguồn; cần version/invalidation/reconciliation/hard TTL.
10. Không nên hiểu như thế: Redis có metadata expiry, key đã hết hạn không được coi hit hợp lệ; nhưng TTL còn không đồng nghĩa source mới.
11. Fork có thể pause; ghi mạnh sau fork tạo CoW, tăng RSS và rủi ro OOM.
12. Redis cần headroom cho CoW, buffers, fragmentation, OS và native memory.
13. Kiểm tra disk free/IOPS, `INFO persistence`, fsync delay, rewrite/BGSAVE status và Redis write errors; có runbook fallback/rollback.
14. Không. Replication có thể lag, failover có thể mất writes, full deployment restart vẫn có thể lạnh.
15. L1 còn TTL giúp giảm requests xuống L2; nếu mọi pod cùng restart thì L1 lạnh, tạo nguồn tải cao.
16. Sau khi tách state quan trọng, **A (không persistence)** là ứng viên thử nếu origin budget và warmup SLO cho phép. Nếu không đạt, thử **B (RDB)** rồi cân nhắc **C (AOF)** khi lợi ích giữ thêm cache state lớn hơn disk/CPU overhead.
17. Có thể chọn L2 hit rate sau restart, origin QPS, API p99, Redis load time, snapshot/rewrite time, CoW memory, disk/fsync latency, stale served; test full restart, RDB cũ + DB update, AOF rewrite/disk full, failover replica lag.

## Ghi nhớ

**Khi Redis chỉ giữ dữ liệu cache có thể tái tạo, RDB và AOF là tùy chọn vận hành để giảm chi phí khôi phục cache, không phải yêu cầu bảo vệ nguồn dữ liệu nghiệp vụ.** Tắt persistence có thể giảm I/O, fork/CoW và độ phức tạp, nhưng phải chịu được cache lạnh sau restart; RDB giúp warm-start từ snapshot định kỳ; AOF có thể giữ thêm thay đổi gần crash bằng nhật ký và chính sách fsync, đổi lại có disk/CPU/rewrite overhead. **Cả RDB lẫn AOF đều không bảo đảm dữ liệu cache được phục hồi còn mới so với database nguồn**: TTL, sourceVersion, invalidation và reconciliation vẫn bắt buộc theo hợp đồng. Trong Redis phân tán, replication/failover khác persistence và cũng không thay bảo vệ origin. Hãy lựa chọn dựa trên **khả năng tái tạo, mức tăng origin QPS khi lạnh, RTO/SLO, p95/p99, memory/disk headroom, bảo mật file và stale violations**, rồi xác minh bằng fault injection trước khi cấu hình production.
