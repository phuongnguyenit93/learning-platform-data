# Quản lý bộ nhớ với maxmemory và chính sách loại bỏ

> **Chương:** Redis cho cache  
> **Module:** DATA_CACHING

Một dịch vụ Spring Boot sử dụng **Redis làm cache dùng chung** cho nhiều instance. Ban đầu Redis hit rate đạt 96%, độ trễ đọc giảm và database nhẹ hơn. Sau một đợt khuyến mãi, số lượng cache key tăng nhanh. Bộ nhớ Redis tiến sát giới hạn, `evicted_keys` tăng, những key nóng bị nạp lại liên tục và database bắt đầu quá tải. Nhóm vận hành tăng TTL từ 5 phút lên 30 phút với hy vọng cải thiện hit rate; kết quả, bộ nhớ còn căng hơn. Một nhóm khác đặt `maxmemory-policy noeviction` để “giữ cache ổn định” rồi gặp lỗi ghi cache khi đầy.

Vấn đề nằm ở ba khái niệm dễ bị trộn lẫn:

- **`maxmemory`:** ngưỡng bộ nhớ để Redis quyết định phải xử lý áp lực dung lượng theo chính sách đã cấu hình.
- **Eviction:** Redis chọn loại một số key nhằm tạo chỗ khi bộ nhớ bị áp lực.
- **Expiration/TTL:** key hết thời hạn logic và không nên tiếp tục được sử dụng, kể cả khi hệ thống còn nhiều RAM.

Chọn đúng eviction policy không chỉ là “ưu tiên key nóng”. Nó phải phù hợp với **đặc điểm truy cập, thời hạn dữ liệu, loại dữ liệu được phép mất, ngân sách RAM, chi phí tải lại nguồn và yêu cầu nhất quán**. Một cache mất key chỉ nên tạo cache miss và nạp lại; nếu ứng dụng không thể chịu mất key vì eviction, cần xem lại việc dùng Redis cache và phạm vi keyspace.

Bài học thuộc module **DATA_CACHING**: học thiết kế cache để giảm độ trễ và tải nguồn dữ liệu, đồng thời kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán, kết hợp Caffeine, Redis và Spring Cache rồi đo hiệu quả vận hành.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích cách `maxmemory` và `maxmemory-policy` ảnh hưởng đến cache khi Redis gần hết bộ nhớ.
2. Phân biệt **eviction**, **TTL expiration**, **invalidation** và **lỗi ghi do noeviction**.
3. So sánh các chính sách **noeviction, allkeys-lru, allkeys-lfu, allkeys-random, volatile-lru, volatile-lfu, volatile-random, volatile-ttl**.
4. Chọn chính sách theo **hot-key distribution, recency, frequency, TTL, khả năng tái tạo dữ liệu và mức độ nhạy cảm**.
5. Lập **ngân sách bộ nhớ** bao gồm Redis dataset, metadata, overhead, fragmentation, replication/AOF buffers, fork/COW và container memory limit.
6. Kiểm tra Redis bằng `CONFIG GET`, `INFO memory`, `INFO stats`, `MEMORY USAGE`, `TTL/PTTL`, và phân biệt chỉ số phù hợp.
7. Triển khai Spring Cache/RedisCacheManager với TTL, key prefix và fallback mà không coi cache là nguồn sự thật.
8. Thiết kế test và quy trình xử lý sự cố khi eviction tăng, database bị dồn tải hoặc Redis nhận lỗi OOM.

## 2. Sơ đồ quyết định của Redis khi bộ nhớ bị áp lực

~~~mermaid
flowchart TD
    A[Ứng dụng thực hiện thao tác cần thêm bộ nhớ] --> B{Redis vượt ngưỡng maxmemory theo accounting?}
    B -->|Chưa| C[Thực hiện theo semantics lệnh]
    B -->|Có| D{maxmemory-policy?}
    D -->|noeviction| E[Không chủ động đuổi key; lệnh ghi có thể bị từ chối]
    D -->|allkeys-*| F[Chọn nạn nhân từ keyspace theo policy]
    D -->|volatile-*| G[Chọn nạn nhân trong tập key có TTL]
    F --> H{Thu hồi được đủ bộ nhớ?}
    G --> H
    H -->|Có| C
    H -->|Không| E
~~~

Sơ đồ là **mô hình khái niệm**, không mô phỏng chính xác từng lệnh Redis hay thời điểm kiểm tra bộ nhớ của mọi phiên bản. Các chính sách eviction hoạt động khi Redis cần thu hồi bộ nhớ; không phải một job bảo đảm số byte resident luôn nằm dưới `maxmemory` tại mọi mili giây.

Điểm quan trọng:

- Redis không đi hỏi database key nào “quan trọng về nghiệp vụ”. Chính sách nhìn vào thông tin Redis quản lý được: **TTL, recency, frequency hoặc lựa chọn ngẫu nhiên**.
- `maxmemory` không phải một bộ giới hạn **đã bao gồm mọi bộ nhớ của hệ điều hành và mọi transient allocations**.
- Khi không còn key đủ điều kiện hoặc chưa thu hồi đủ bộ nhớ, các lệnh ghi cần thêm bộ nhớ có thể bị từ chối.
- Eviction là tình huống **cache miss được chấp nhận về mặt thiết kế**, nhưng có thể gây tải nguồn nếu xảy ra hàng loạt.

## 3. Hiểu đúng maxmemory

Trong Redis, cấu hình `maxmemory` đặt mức bộ nhớ mục tiêu cho cơ chế eviction:

~~~conf
# Ví dụ cho một Redis cache node, không phải sizing mặc định.
maxmemory 5gb
maxmemory-policy allkeys-lfu
~~~

Khi Redis đang dùng quá ngưỡng theo cách tính của cơ chế eviction, nó sẽ áp dụng `maxmemory-policy` để cố gắng tạo chỗ. **Không nên hiểu `maxmemory 5gb` là hệ điều hành chắc chắn chỉ thấy tiến trình Redis chiếm tối đa 5 GiB RSS**.

### Những tầng giới hạn khác nhau

| Giới hạn/đại lượng | Ai quản lý? | Nghĩa cần nhớ |
| --- | --- | --- |
| `maxmemory` | Redis | Mốc kích hoạt xử lý áp lực bộ nhớ theo eviction policy |
| `used_memory` | Redis accounting | Bộ nhớ Redis phân bổ theo allocator và dữ liệu/overhead được theo dõi |
| `used_memory_rss` | Hệ điều hành/Redis quan sát | Bộ nhớ resident của tiến trình, gồm ảnh hưởng allocator/fragmentation |
| Container memory limit | cgroup/container runtime | Vượt có thể khiến tiến trình bị OOM kill |
| VM/host memory | Hệ điều hành | Phải chia với Redis, OS, sidecars và tiến trình khác |
| Database/storage capacity | Nguồn dữ liệu | Không tự thay đổi chỉ vì tăng RAM cache |

Trong một số cấu hình Redis, `maxmemory 0` nghĩa là không đặt giới hạn eviction rõ ràng. **Không bao giờ dùng điều đó làm bằng chứng Redis có thể tăng RAM vô hạn**: vẫn bị giới hạn bởi máy/container và khả năng cấp phát.

### Kiểm tra cấu hình đang chạy

~~~redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO memory
~~~

Trong dịch vụ Redis managed, một số tham số có thể bị giới hạn quyền sửa; cần dùng parameter group/console hoặc cơ chế của nhà cung cấp. Lệnh `CONFIG GET` hiển thị cấu hình hiệu lực nếu user có quyền, không nhất thiết cho biết lịch sử chỉnh sửa hoặc trạng thái lưu bền vững.

## 4. Bảng đầy đủ các chính sách loại bỏ phổ biến

| Policy | Tập key có thể bị loại | Cách chọn key | Phù hợp khi |
| --- | --- | --- | --- |
| `noeviction` | Không chủ động eviction theo maxmemory | Từ chối một số thao tác ghi khi thiếu chỗ | Không cho mất key do eviction; chấp nhận lỗi ghi và quản trị capacity chủ động |
| `allkeys-lru` | Mọi key | Gần đúng **ít được dùng gần đây nhất** | Recency dự đoán tốt lần đọc kế tiếp |
| `allkeys-lfu` | Mọi key | Gần đúng **ít được truy cập thường xuyên nhất**, có decay | Hot set ổn định hoặc truy cập lệch nhiều |
| `allkeys-random` | Mọi key | Chọn ngẫu nhiên | Workload gần đều hoặc muốn policy đơn giản, chi phí thấp |
| `volatile-lru` | Chỉ key có TTL | LRU tương đối trong nhóm đủ điều kiện | Có chủ đích dành nhóm không TTL khỏi eviction |
| `volatile-lfu` | Chỉ key có TTL | LFU tương đối trong nhóm đủ điều kiện | Hotness có ý nghĩa trên nhóm key expire được |
| `volatile-random` | Chỉ key có TTL | Chọn ngẫu nhiên trong nhóm có TTL | Ít cần tối ưu locality trong nhóm key TTL |
| `volatile-ttl` | Chỉ key có TTL | Ưu tiên key gần hết TTL | Muốn hy sinh bản sắp hết hạn, khi ngữ nghĩa TTL phù hợp |

**`allkeys-*` không đòi các key phải có TTL.** Tên `allkeys` nghĩa tập ứng viên có thể bao gồm key không có expiration. Ngược lại, `volatile-*` chỉ xét những key **được gắn thời hạn**, bất kể tên key hay việc ứng dụng có gọi đó là “cache” hay không.

### Một quy tắc thực hành

Nếu Redis **chỉ dùng làm cache có thể tái tạo** và phần lớn key không có yêu cầu phải giữ nguyên, `allkeys-lfu` hoặc `allkeys-lru` là hai lựa chọn hợp lý để thử nghiệm. Tuy nhiên **không có policy tốt nhất cho mọi workload**: tính biến động của hot set, phân phối truy cập, nguồn load cost và TTL có thể thay đổi kết luận.

## 5. Tập allkeys và volatile: bẫy lớn nhất

Giả sử Redis có:

~~~text
user-session:1           (không có TTL)
product:42               (TTL 300 giây)
product:43               (TTL 300 giây)
config:feature-flags     (không có TTL)
~~~

Với `volatile-lru` hoặc `volatile-lfu`, **chỉ `product:42` và `product:43` đủ điều kiện**. Redis không biết `user-session:1` có thể là cache hay data quan trọng. Nó chỉ xét việc key đã được cài expiration.

### Điều gì xảy ra khi không còn key có TTL?

~~~text
Tổng bộ nhớ đã vượt maxmemory.
Các key có TTL đều đã bị eviction hoặc không có.
Phần còn lại đều là key không TTL.

volatile-* không có nạn nhân hợp lệ
-> hành vi tương tự noeviction với các thao tác ghi cần thêm RAM.
~~~

Vì vậy chọn `volatile-lru` để “không mất config và session” **không bảo đảm Redis sẽ tiếp tục ghi được khi đầy**. Bất kỳ phần dữ liệu không TTL nào tăng lên đều có thể làm thu hẹp vùng bộ nhớ còn dành cho cache.

### Dữ liệu cần giữ không nên nằm lẫn với cache có thể mất

Nếu một nhóm key chứa trạng thái không được phép biến mất, còn nhóm khác chỉ là cache tái tạo được, một cách tốt hơn thường là **tách Redis instance/deployment và budget** hoặc chọn kiến trúc lưu trữ phù hợp. Không nên lấy `volatile-*` như giải pháp duy nhất cho ranh giới **data durability/business correctness**.

## 6. noeviction: vì sao không phải “không có rủi ro”

`noeviction` không chủ động loại key khi đạt `maxmemory`. Khi Redis cần thêm RAM, một số lệnh ghi có thể trả lỗi kiểu:

~~~text
OOM command not allowed when used memory > 'maxmemory'.
~~~

Thông điệp lỗi cụ thể phụ thuộc phiên bản và lệnh, nhưng ý nghĩa là Redis không thể chấp nhận thao tác cần cấp thêm bộ nhớ theo chính sách hiện tại.

### Rủi ro khi dùng noeviction cho cache

~~~text
Application đọc DB thành công.
Ứng dụng SET Redis để cache.
Redis trả OOM/rejected write.
Application bỏ qua lỗi rồi vẫn coi cache đã được nạp.
Request kế tiếp tiếp tục MISS -> lại đọc DB.
~~~

Nếu ứng dụng không xử lý lỗi cache write, một đợt full memory có thể tạo nhiều nguồn load và retry. Với cache-aside, có thể **trả dữ liệu vừa lấy từ DB cho request hiện tại** dù populate cache thất bại, đồng thời giới hạn các request miss tiếp theo để không làm DB quá tải.

### Khi nào noeviction có thể hợp lý?

- Workload không được phép Redis tự loại key, và **ứng dụng chấp nhận xử lý lỗi ghi** khi thiếu chỗ.
- Có quota và alert đủ sớm, tăng capacity hoặc thu hồi dữ liệu theo quy trình chủ động.
- Redis không đơn thuần là cache có thể tái tạo mà còn giữ trạng thái có chính sách lưu trữ riêng.

**`noeviction` không biến Redis thành database bền vững.** Cần xem persistence, replication, backup, failover và tính toàn vẹn dữ liệu theo contract. “Không bị eviction” khác hoàn toàn “không thể mất dữ liệu”.

## 7. LRU: ưu tiên thời điểm đọc gần đây

**Least Recently Used (LRU)** có ý tưởng:

~~~text
Key A vừa được đọc liên tục.
Key B được đọc cách đây 3 phút.
Key C không được đọc suốt 30 phút.

Khi thiếu RAM, ưu tiên loại C hơn A.
~~~

Redis áp dụng một thuật toán **LRU xấp xỉ dựa trên lấy mẫu**, không phải danh sách LRU tuyệt đối hoàn hảo của tất cả key trong những triển khai phổ biến. Việc lấy mẫu giúp giảm chi phí quản lý so với một cấu trúc chính xác toàn cục.

### Khi LRU có lợi

- Working set thay đổi theo **thời gian gần đây**: tin tức hôm nay, danh mục vừa mở, phân trang đầu các màn hình đang có traffic.
- Một key được đọc gần đây có khả năng được đọc sớm lần nữa.
- Dữ liệu cũ ít được truy cập có thể nạp lại không quá tốn kém.

### Khi LRU có thể không tối ưu

Một job batch quét hàng triệu key một lần có thể làm nhiều key “mới được đọc” dù chúng không thực sự là hot set lâu dài. Truy cập kiểu scan có thể đẩy các key nóng ổn định khỏi cache khi capacity căng.

LRU cũng không tự hiểu **source load cost**: loại một báo cáo đắt tiền hiếm dùng có thể khiến request sau phải tính toán lâu, còn giữ một key rẻ vừa được đọc chỉ vì recency.

## 8. LFU: ưu tiên mức sử dụng thường xuyên

**Least Frequently Used (LFU)** cố gắng giữ key có tần suất sử dụng cao, tránh việc một lần scan làm mọi key lạnh trông “mới”.

~~~text
product:42     -> được đọc nhiều lần trong các cửa sổ gần đây
product:43     -> chỉ đọc một lần
report:rare    -> ít đọc

Khi thiếu RAM, LFU có xu hướng giữ product:42.
~~~

Redis sử dụng bộ đếm tần suất **xấp xỉ**, có điều chỉnh độ nhạy và giảm theo thời gian; nó không lưu một bộ đếm chính xác không giới hạn từ lúc Redis khởi động.

### Những điểm cần chú ý

- **Decay** giúp key từng rất nóng nhưng nay không còn được truy cập dần mất lợi thế.
- Một key vừa nổi tiếng hôm nay cần thời gian/traffic để được ghi nhận là hot; LFU không biết trước tương lai.
- Chính sách sampling có thể khiến thứ tự eviction không đúng tuyệt đối như “ít lượt đọc nhất”.
- Cần quan sát khi có **key-space churn**, batch scan và seasonality; LFU không phải luôn thắng LRU.
- LFU cũng không trực tiếp đo **thời gian tính lại nguồn** hoặc độ quan trọng của tenant.

Redis có các tham số liên quan LFU như `lfu-log-factor` và `lfu-decay-time` trong một số phiên bản/cấu hình. Chỉ điều chỉnh chúng sau khi đo workload thực; thay tham số không giải quyết key thiết kế sai, payload quá lớn hay lỗi TTL.

## 9. Random và volatile-ttl dùng khi nào?

### `allkeys-random` / `volatile-random`

Chọn nạn nhân gần ngẫu nhiên, không cố giữ recency/frequency:

- Có thể chấp nhận khi các key có chi phí/tần suất đọc khá đồng đều hoặc khi cần baseline thử nghiệm.
- Hiệu quả thấp hơn policy phản ánh locality nếu traffic lệch mạnh, vì key rất nóng có thể bị loại.
- `volatile-random` chỉ nhìn những key có TTL; key không TTL vẫn được bảo vệ khỏi eviction nhưng có thể làm cạn nhóm đủ điều kiện.

### `volatile-ttl`

Ưu tiên key có **thời hạn hết hạn gần nhất** trong nhóm có TTL:

~~~text
key A: còn TTL 5 giây
key B: còn TTL 60 giây
key C: còn TTL 10 phút

Khi phải eviction, A là ứng viên tự nhiên hơn C.
~~~

Nhưng TTL phản ánh **thời gian hợp lệ còn lại theo chính sách**, không phản ánh trực tiếp tần suất truy cập hoặc chi phí nạp. Một key rất nóng còn 5 giây vẫn có thể bị loại trước một key lạnh còn 10 phút, gây miss trước thời điểm TTL tự nhiên.

**Không suy “volatile-ttl luôn tối ưu” chỉ vì Redis dùng nhiều TTL.** Nó phù hợp khi gần hết hạn là một tín hiệu hợp lý về giá trị giữ lại, và tập key có TTL đủ lớn để eviction hoạt động.

## 10. Expiration khác eviction và invalidation

| Hiện tượng | Nguyên nhân | `evicted_keys`? | Người đọc có thể thấy gì? |
| --- | --- | --- | --- |
| **Expiration** | Đã quá TTL | Không phải eviction counter | Key không còn hợp lệ, GET miss |
| **Eviction** | Áp lực bộ nhớ + policy | Thường tăng eviction counter | Key bị loại dù TTL có thể còn |
| **Invalidation** | Ứng dụng/event xóa hoặc đổi generation | Không tính như maxmemory eviction | Miss hoặc đọc namespace/version mới |
| **Cache chưa có key** | Chưa từng load hoặc cold start | Không | Miss |
| **Redis lỗi mạng** | Connection/timeout | Không nhất thiết | Lỗi cache, không được coi là ABSENT |

Redis có thể hết hạn key khi được truy cập (*passive expiration*) hoặc trong công việc quét expiration (*active expiration*). Không nên xem TTL như lời hứa Redis sẽ giải phóng toàn bộ memory **chính xác tại mili giây deadline**. Đối với đường đọc, key đã hết hạn không được phục vụ như value còn hợp lệ.

### Một entry có thể bị eviction trước TTL

~~~text
T=00s  SET product:42 EX 300
T=20s  Redis gần maxmemory; policy chọn product:42 để eviction
T=21s  GET product:42 -> MISS, dù TTL gốc là 300 giây.
~~~

Ứng dụng **không được phụ thuộc vào việc cache key tồn tại đủ TTL** để bảo đảm nghiệp vụ. TTL là giới hạn tuổi của entry; eviction có thể làm mất entry sớm hơn. Nếu một thao tác cần trạng thái không được mất trong 5 phút, đừng dùng TTL của cache làm cam kết tồn tại.

## 11. Thiết kế ngân sách RAM trước khi chọn policy

Giả sử một node/container dành **8 GiB memory limit** cho Redis và các overhead liên quan. Bạn định đặt:

~~~text
Container memory limit           = 8 GiB
maxmemory Redis                  = 5 GiB
Headroom sơ bộ còn lại           = 3 GiB
~~~

**Đây là con số ví dụ**, không phải khuyến nghị 5/8 cho mọi hệ thống. Ngân sách 3 GiB còn lại phải xét:

- Allocator fragmentation và khác biệt giữa Redis allocated memory với RSS.
- Client input/output buffers, connection buffers và các cấu trúc vận hành.
- Replication backlog và buffers nếu có replica.
- AOF/persistence buffers nếu bật.
- Fork/copy-on-write trong một số chế độ persistence, tùy workload ghi.
- Bộ nhớ phục vụ hệ điều hành, TLS/sidecar, monitoring và các tiến trình dùng chung giới hạn.
- Transient allocations khi xử lý command lớn, Lua/function, serialization hoặc batch.

Khi Redis dưới container limit nhưng RSS tăng quá cao, **cgroup OOM kill vẫn có thể xảy ra**. `maxmemory` không phải tường chắn tuyệt đối cho mọi loại bộ nhớ.

### Công thức hoạch định sơ bộ

\[
\mathrm{MemoryBudget}
\geq \mathrm{EvictableDataset}
+ \mathrm{RedisOverhead}
+ \mathrm{RSS/FragmentationHeadroom}
+ \mathrm{Replication/PersistenceHeadroom}
+ \mathrm{TransientHeadroom}
\]

Không lấy tỷ lệ cố định từ một blog rồi áp dụng ở mọi môi trường. Hãy đo `used_memory`, `used_memory_rss`, `mem_not_counted_for_evict`, tải ghi/replication và RSS peak trong điều kiện gần production.

## 12. Đọc INFO memory mà không nhầm các con số

Lệnh:

~~~redis
INFO memory
MEMORY STATS
~~~

Một số trường thường gặp:

| Trường/tín hiệu | Hiểu như thế nào | Tránh hiểu nhầm |
| --- | --- | --- |
| `used_memory` | Bộ nhớ được Redis allocator theo dõi cho dữ liệu và cấu trúc liên quan | Không bằng RSS của OS |
| `used_memory_human` | Giá trị `used_memory` được định dạng dễ đọc | Không phải một metric độc lập |
| `used_memory_peak` | Đỉnh allocated memory trong khoảng server đã theo dõi | Không phải peak RSS |
| `used_memory_rss` | Bộ nhớ resident theo OS | Có thể lớn hơn allocated memory vì fragmentation/overhead |
| `maxmemory` | Giới hạn cấu hình cho eviction logic | Không phải hard cgroup limit |
| `maxmemory_policy` | Chính sách hiện đang dùng | Không phản ánh tập key thực tế có TTL hay không |
| `mem_fragmentation_ratio` | Chỉ số gợi ý quan hệ RSS/allocated memory | Cần xem allocator và kích thước dữ liệu trong ngữ cảnh |
| `mem_not_counted_for_evict` | Một số vùng đệm liên quan replication/AOF không tính trong tiêu chí eviction | Không nên mặc định chúng không chiếm RAM thật |
| `allocator_*` hoặc memory overhead breakdown | Tùy phiên bản Redis, phân tích allocated memory | Tên field và định nghĩa có thể khác theo phiên bản |

Trong nhiều cấu hình Redis, cơ chế eviction bỏ qua một phần **buffer cho replication/AOF** để tránh vòng lặp: Redis eviction làm phát sinh write traffic, write traffic tạo thêm buffer, rồi lại kích hoạt eviction. Do đó có thể dùng **ước lượng**:

\[
\mathrm{MemoryConsideredForEviction}
\approx \mathrm{used\_memory}-\mathrm{mem\_not\_counted\_for\_evict}
\]

Đây là cách diễn giải vận hành, **không phải hợp đồng chính xác cho mọi phiên bản hoặc toàn bộ command path**. Đồng thời `mem_not_counted_for_evict` vẫn chiếm bộ nhớ thực, cần có headroom.

### RSS cao không nhất thiết do cache leak

Redis đã giải phóng nhiều key nhưng `used_memory_rss` vẫn cao có thể liên quan allocator giữ các page và fragmentation. Nếu RSS gần cgroup limit, nó vẫn là rủi ro vận hành dù logically evictable dataset không lớn. Hãy quan sát **xu hướng** và số liệu allocator/OS trước khi kết luận memory leak.

### OOM kill khác lỗi noeviction

- **Redis trả lỗi OOM cho write:** server còn chạy, một số thao tác bị từ chối theo policy/capacity.
- **Container OOM kill:** kernel/container runtime kết thúc tiến trình vì vượt giới hạn memory thực.

Hai sự cố có dấu vết và cách xử lý khác nhau. Đừng chỉ tìm Redis OOM error để kết luận node không bị cgroup OOM.

## 13. Ước tính kích thước một key bằng MEMORY USAGE

Đo một key đại diện:

~~~redis
SET product:v2:tenant:acme:id:42 \
  '{"id":42,"name":"Keyboard","price":149000}' EX 300

MEMORY USAGE product:v2:tenant:acme:id:42
PTTL product:v2:tenant:acme:id:42
~~~

Dấu `\\` ở ví dụ chỉ để trình bày lệnh nhiều dòng; trong Redis CLI thực tế có thể viết `SET` trên một dòng. `MEMORY USAGE` trả số byte Redis ước lượng dùng cho key/value và một phần overhead được tính theo encoding. Với các collection lớn, sampling có thể ảnh hưởng kết quả; nên lấy các key đại diện cho nhiều loại và kích thước, không chỉ một key nhỏ nhất.

### Tại sao payload 1 KiB có thể tốn hơn 1 KiB?

- Redis object/key metadata và allocator overhead.
- Kích thước **key string**; prefix tenant/schema/filter dài có chi phí.
- Encoding/hashtable/skiplist/intset/listpack của những loại dữ liệu khác nhau.
- TTL metadata và cấu trúc expiration khi có expiration.
- Fragmentation và các buffer không quy trực tiếp cho từng key.

Không nên suy dung lượng Redis bằng công thức duy nhất `N × kích thước JSON`. Ví dụ 1 triệu key, mỗi value 1 KiB, còn key string/metadata vài chục hoặc nhiều byte có thể tạo overhead đáng kể. Kiểm tra **average/p95/p99 key size**, histogram value size và cardinality theo cache group.

### Key quá dài và cardinality cao

~~~text
product:v2:tenant:acme:id:42         -> key ngắn, dùng lại nhiều lần.
search:v2:tenant:acme:q:<random-id>  -> key khác mỗi request.
~~~

Hàng triệu key không được đọc lại có thể chiếm RAM và làm chính sách eviction liên tục đuổi nhau. Trước khi tăng `maxmemory`, hãy xác minh có thể chuẩn hóa key, loại khỏi cache các truy vấn không tái sử dụng, giới hạn per-tenant admission hoặc giảm payload.

## 14. LRU/LFU là thuật toán xấp xỉ: maxmemory-samples

Redis thường chọn key eviction thông qua **lấy mẫu một tập ứng viên**; với LRU/LFU, chất lượng xấp xỉ chịu ảnh hưởng của kích thước mẫu và workload. Cấu hình liên quan:

~~~redis
CONFIG GET maxmemory-samples
~~~

Trong những phiên bản có hỗ trợ, có thể đặt ví dụ:

~~~conf
maxmemory-samples 10
~~~

**Không có con số 10 tối ưu cho mọi cụm.** Mẫu lớn có thể cải thiện chất lượng lựa chọn nạn nhân khi eviction, nhưng cũng tăng công việc tìm ứng viên. Khi không có eviction hoặc memory còn dư, điều chỉnh tham số này thường không phải ưu tiên đầu tiên.

### Vì sao số lượng mẫu không thể sửa mọi vấn đề?

Nếu cache key là request ID ngẫu nhiên, 99% key chỉ được đọc một lần, mọi LRU/LFU đều khó tạo nhiều hit. Nếu value quá lớn, một vài entry có thể chiếm phần lớn RAM. Nếu Redis chứa những key không TTL nhưng dùng `volatile-lru`, thuật toán có thể **không có đủ ứng viên**. Những vấn đề đó cần sửa **key, admission, capacity hoặc phân nhóm cache**, không phải tăng `maxmemory-samples`.

### Điều chỉnh LFU có chủ đích

Các tùy chọn như `lfu-log-factor` và `lfu-decay-time` điều khiển cách Redis ghi nhận/giảm độ nóng của key trong những phiên bản hỗ trợ. Nếu hot set thay đổi nhanh theo chiến dịch, tốc độ decay có thể ảnh hưởng hiệu quả; nếu hot set ổn định, các tham số khác có thể thích hợp. Nhưng cần **đo hit/miss và origin load** trong điều kiện lặp lại được trước khi thay.

## 15. Cấu hình redis.conf, CONFIG SET và phạm vi hiệu lực

Một cấu hình dành cho Redis chuyên làm cache:

~~~conf
# Các giá trị minh họa cho môi trường có đủ memory headroom.
maxmemory 5gb
maxmemory-policy allkeys-lfu
maxmemory-samples 10
~~~

Có thể kiểm tra cấu hình runtime:

~~~redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
CONFIG GET maxmemory-samples
~~~

Trong môi trường thí nghiệm có quyền quản trị, Redis có thể cho đổi runtime:

~~~redis
CONFIG SET maxmemory 5368709120
CONFIG SET maxmemory-policy allkeys-lfu
~~~

**Cẩn trọng:**

1. `CONFIG SET` thay đổi cấu hình đang chạy **ngay lập tức** nếu server cho phép; nó có thể khiến Redis bắt đầu eviction ngay khi bộ nhớ hiện tại đã cao.
2. Tùy cách triển khai, thay đổi runtime có thể **không tồn tại sau restart**. Cấu hình bền vững nên được quản lý qua file/config management/parameter group của nền tảng.
3. `CONFIG REWRITE` không phải lúc nào cũng được hỗ trợ hoặc được cấp quyền ở managed Redis; không dùng nó như bước bắt buộc.
4. Với Redis Cluster, các node có **memory limits riêng**; đặt một lần trên một node không nhất thiết cấu hình toàn cụm.
5. Trước khi đổi `allkeys-*`, xác minh **mọi loại key** trong instance đó thật sự được phép mất do eviction.

**Không đổi maxmemory-policy của production chỉ để xem điều gì xảy ra.** Thí nghiệm ở môi trường cô lập hoặc canary được cho phép, có kế hoạch rollback và đo ảnh hưởng nguồn.

## 16. Thí nghiệm nhỏ: nhìn sự khác nhau giữa TTL và eviction

Một thí nghiệm ở Redis **riêng dành cho test**:

~~~redis
# Trước khi thay config, kiểm tra endpoint thuộc môi trường test.
CONFIG GET maxmemory
CONFIG GET maxmemory-policy

# Giả sử node test có RAM phù hợp và không chứa dữ liệu quan trọng.
CONFIG SET maxmemory-policy allkeys-lru
CONFIG SET maxmemory 10485760

SET demo:product:42 '{"id":42}' EX 300
SET demo:config:static 'small-value'

TTL demo:product:42
TTL demo:config:static

INFO memory
INFO stats
~~~

`TTL` thường trả:

- Số giây còn lại nếu key có expiration.
- `-1` nếu key **tồn tại nhưng không có expiration**.
- `-2` nếu key **không tồn tại**.

`PTTL` tương tự nhưng đơn vị mili giây. Khi `allkeys-lru` gây eviction, **cả `demo:product:42` và `demo:config:static` đều có thể được chọn**, vì cả hai nằm trong tập allkeys. Với `volatile-lru`, chỉ key được đặt expiration đủ điều kiện.

### Cách tạo memory pressure trong test

Có thể viết một chương trình nạp các key thử nghiệm với payload có giới hạn cho tới khi memory gần maxmemory, rồi quan sát `evicted_keys` và những key nào còn lại. **Không dùng `FLUSHALL`, `FLUSHDB` hoặc tải bộ nhớ có thể làm cạn Redis production**. Những lệnh trên chỉ minh họa thao tác kiểm tra/cấu hình, không yêu cầu thực thi trong bài học này.

### Điều không nên kết luận từ một lần thí nghiệm

LRU/LFU lấy mẫu, nên một test với năm key nhỏ không đủ đánh giá policy tốt nhất. Cần workload có **phân phối hotness**, giá trị payload, TTL và tốc độ ghi gần thực tế, chạy nhiều lần và so sánh khoảng ổn định.

## 17. Spring Cache: RedisCacheManager điều khiển TTL, không điều khiển toàn bộ RAM Redis

Trong Spring Boot, `@Cacheable` dùng cache abstraction và `RedisCacheManager` điều khiển cách entry được đặt key/value và TTL. Tuy nhiên **`maxmemory` và eviction policy là cấu hình của Redis server**, không phải thuộc tính của annotation `@Cacheable`.

Ví dụ:

~~~java
import java.time.Duration;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
class ProductCacheConfig {

    @Bean
    RedisCacheManager redisCacheManager(RedisConnectionFactory factory) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .computePrefixWith(name -> "app:v2:" + name + "::")
                .disableCachingNullValues()
                .entryTtl(Duration.ofMinutes(5));

        RedisCacheConfiguration productDetails =
            defaults.entryTtl(Duration.ofMinutes(5));

        RedisCacheConfiguration categoryPages =
            defaults.entryTtl(Duration.ofSeconds(60));

        return RedisCacheManager.builder(factory)
            .cacheDefaults(defaults)
            .withInitialCacheConfigurations(Map.of(
                "productDetails", productDetails,
                "categoryPages", categoryPages))
            .build();
    }
}
~~~

Ví dụ dùng các API điển hình của Spring Data Redis; cần xác minh dependency, cache serialization và chính sách transaction/version trong ứng dụng thật. `computePrefixWith` không tự bảo đảm tenant isolation nếu key không chứa tenant hoặc cache value phụ thuộc quyền.

### Hai tầng cấu hình khác nhau

| Spring / ứng dụng | Redis server |
| --- | --- |
| `@Cacheable("productDetails")` chọn cache group | `maxmemory` giới hạn dung lượng Redis theo policy |
| RedisCacheManager đặt entry TTL | `maxmemory-policy` chọn key để eviction khi memory pressure |
| Prefix/version/serializer của key/value | Redis memory accounting, eviction/expiration và allocator |
| Xử lý miss, loader, permission, negative result | Key vẫn có thể bị loại trước khi TTL hết |

**Spring Cache không bảo đảm key được giữ tới hết TTL.** Một cache hit có thể biến thành miss vì eviction trước deadline; loader phải luôn có đường nạp lại từ nguồn đúng.

### Null và negative cache

`disableCachingNullValues()` không biến `Optional.empty` thành exception và cũng không thay việc phân biệt FOUND/ABSENT/EMPTY/ERROR ở tầng nghiệp vụ. Nếu muốn cache “không tìm thấy” trong thời gian ngắn, dùng result type/sentinel tường minh với TTL riêng; không cache timeout như một ABSENT giả.

## 18. Redis trong mô hình Caffeine L1 + Redis L2

~~~mermaid
flowchart LR
    R[Request] --> A[Caffeine L1 trên JVM]
    A -->|MISS| B[(Redis L2)]
    B -->|MISS vì TTL/eviction/invalidation| C[(Database/API)]
    C --> B
    B --> A
~~~

Redis L2 chịu memory pressure thì **L2 hit rate giảm**, nhưng những request hit Caffeine L1 có thể chưa thấy vấn đề ngay. Khi L1 TTL hết hoặc instance mới được deploy, request bắt đầu xuống Redis, gặp miss, rồi dồn tới database.

### Tại sao tăng Caffeine L1 không luôn là lời giải?

- Mỗi JVM giữ bản sao riêng, tổng heap và GC tăng theo số instance.
- L1 hit có thể che dấu **Redis L2 đang eviction quá mức** cho đến khi cold-start/failover.
- Cache L1 nhiều instance cần invalidation sau commit; Redis DEL không tự xóa RAM của JVM khác.
- Promotion L2 → L1 có thể **reset TTL và phục vụ snapshot quá hạn** nếu không mang source hardDeadline.

Trong nhiều tầng, theo dõi **L1 hit rate**, **L2 hit rate có điều kiện trên L1 miss** và **origin load** riêng. Không chỉ xem một Redis hit rate toàn cụm mà bỏ qua request đã được L1 phục vụ.

## 19. Eviction có thể gây cache stampede

Giả sử product:42 là hot key, 2.000 read/giây. Redis eviction key vì `maxmemory` dù TTL còn 4 phút; cùng lúc nhiều Caffeine L1 instance cũng vừa hết hạn.

~~~text
T0  Redis eviction product:42.
T1  40 JVM cùng gặp L1 MISS product:42.
T2  Cả 40 JVM Redis L2 MISS.
T3  40 loaders cùng hỏi DB về product:42.
T4  DB quá tải, timeout, các request retry.
~~~

**Eviction là nguồn tạo miss ngoài TTL**, nên TTL jitter **không đủ** chống trường hợp này. Các biện pháp cần phối hợp:

- **Single-flight theo key trong từng JVM** để một pod không chạy hàng trăm loader trùng.
- **Giới hạn concurrent source loads toàn service/cụm** để tránh hàng chục pod cùng làm DB quá tải.
- **Cache Redis L2 shared**, khi một loader đã điền lại, loader khác nên kiểm tra lại nếu cơ chế cho phép.
- **Retry budget, backoff, circuit breaker** cho lỗi nguồn.
- **Warm-up có chọn lọc** sau Redis restart/failover, không nạp toàn bộ keyspace.
- Theo dõi eviction rate theo thời gian và giảm capacity pressure nếu đợt miss xảy ra thường xuyên.

Distributed lock không tự tạo dữ liệu đúng và không thay thế version/fencing. Nếu một loader cũ hoàn tất sau commit/invalidation, nó vẫn có thể ghi dữ liệu stale, kể cả khi đã giành lock.

## 20. Redis Cluster, replica và memory budget theo node

Trong Redis Cluster, keyspace được phân phối theo **hash slots** giữa các primary shard. Mỗi Redis node có memory accounting và giới hạn `maxmemory` của mình theo cấu hình; không mặc định:

~~~text
Cluster có 3 primary shards, mỗi shard maxmemory 5 GiB
=> mọi key đều có thể dùng chung 15 GiB linh hoạt như một pool duy nhất.
~~~

Thực tế, một hash slot/shard có thể bị **skew**: shard A chứa nhiều key hoặc value lớn hơn B/C; A eviction trong khi B còn dư. Dữ liệu ở A không tự chuyển sang B chỉ vì B rảnh.

### Replica cũng cần RAM

Nếu mỗi primary có một replica, dataset được giữ tại replica như một bản sao. Tài nguyên vật lý cần tính cả primary + replica, replication buffers, failover, persistence nếu bật. Không lấy số primary × `maxmemory` làm toàn bộ chi phí RAM cụm.

### Khi failover

- Replica được thăng primary có thể mang memory/headroom và trạng thái keyspace khác trong cửa sổ chuyển đổi.
- Một số write/TTL/eviction state có thể chịu ảnh hưởng của cơ chế replication/failover và semantics nhất quán của Redis.
- Sau failover, application reconnect, cache hit/miss và nguồn tải có thể biến động.
- Cần kiểm tra policy/limit đang hiệu lực trên các node, không dựa vào cấu hình của một node duy nhất.

**Redis replication không cung cấp read-your-writes mạnh tự động với mọi replica.** Với dữ liệu phải thấy ngay sau commit, dùng nguồn/version barrier phù hợp; cache key tồn tại ở replica không chứng minh nó mới nhất.

## 21. Source load cost quan trọng không kém hit rate

Khi chọn policy, câu hỏi không chỉ là “bao nhiêu hit?” mà còn “một miss tốn bao nhiêu tiền/tài nguyên?”.

Giả sử hai loại key:

| Loại | Read pattern | Giá trị khi giữ lại |
| --- | --- | --- |
| Product detail | 5.000 reads/s, mỗi DB load 10 ms | Giảm số lượt query lớn |
| Monthly report | 1 read/giờ, mỗi lần tính mất 2 phút | Hiếm dùng nhưng mỗi lần miss rất đắt |

Policy LRU/LFU chủ yếu dựa trên recency/frequency, **không biết báo cáo tính lại đắt hơn**. Vì vậy việc chọn policy có thể cần kết hợp **kiến trúc phân vùng cache group**, admission policy, khả năng làm mới trước và TTL riêng. Có thể đặt báo cáo quan trọng trong một Redis instance/cache tier riêng nếu cần bảo đảm capacity cho nó.

### Mô hình nguồn tải

Gọi:

- `Q` = read QPS tại application.
- `h_1` = L1 hit rate trên toàn bộ read.
- `h_2` = L2 hit rate trên số lượt L1 miss.

Trong mô hình một request miss tạo một origin load, bỏ qua retry/single-flight:

\[
Q_{\mathrm{origin}} = Q(1-h_1)(1-h_2)
\]

Với `Q=2.000/s` và `h_1=80\%`:

| L2 hit (có điều kiện) | Origin loads/s | Ý nghĩa |
| ---: | ---: | --- |
| 95% | 20 | Redis còn working set hữu ích |
| 80% | 80 | Origin load gấp 4 lần so với hàng đầu |
| 50% | 200 | Origin load gấp 10 lần |

**Một thay đổi hit rate nhỏ có thể rất quan trọng** khi QPS cao hoặc miss tốn nhiều tài nguyên. Nhưng origin load thực còn phụ thuộc số follower gộp, retry, batching, source route và lỗi.

### Đặt chi phí CPU/GC vào phương trình

Redis memory lớn có thể giảm DB QPS nhưng tăng RAM rental; Redis L2 hit có chi phí network/deserialize, Caffeine L1 hit có thể giảm allocations nhưng tăng retained heap và GC. Nên đánh giá **latency p95/p99 + origin QPS + Redis memory/CPU + JVM heap/GC + network cost + freshness** cùng nhau.

## 22. Chọn policy theo phân phối truy cập thực tế

Một decision matrix:

| Đặc điểm workload | Policy đáng thử | Vì sao | Rủi ro phải test |
| --- | --- | --- | --- |
| Chỉ cache tái tạo được, hot set bền theo tần suất | `allkeys-lfu` | Giữ key được đọc nhiều lần | Key nóng mới cần đủ traffic để tăng điểm |
| Hot set thay nhanh theo recency | `allkeys-lru` | Ưu tiên đọc gần đây | Một batch scan có thể đẩy mất hot keys lâu dài |
| Các key gần như đồng đều và không có locality rõ | `allkeys-random` | Đơn giản, làm baseline | Có thể loại key hữu ích tình cờ |
| Dữ liệu không TTL phải không bị eviction vì lý do quản trị đã thiết kế | `volatile-lru`/`volatile-lfu` | Chỉ eviction các key TTL | Không có key TTL hoặc thiếu headroom dẫn tới lỗi write |
| TTL còn lại là tín hiệu hy sinh phù hợp | `volatile-ttl` | Loại key gần expiration | Một key cực nóng sắp hết TTL vẫn có thể bị đuổi |
| Không được tự eviction và application chịu lỗi ghi đúng cách | `noeviction` | Không chủ động loại mapping | OOM/rejected writes khi memory đầy |

**Đây là điểm xuất phát để thử nghiệm, không phải xếp hạng tuyệt đối.**

### Một luồng chọn policy bằng câu hỏi

~~~mermaid
flowchart TD
    A[Redis keyspace có tất cả key đều tái tạo được?] -->|Không| B[Phân tách dữ liệu cần giữ khỏi cache nếu có thể]
    A -->|Có| C{Có locality đáng kể?}
    B --> D{Dữ liệu không TTL có phải được bảo vệ?}
    D -->|Có và không thể tách| E[Thử volatile-* và test khi hết key TTL]
    D -->|Không| C
    C -->|Frequency/hot set bền| F[Benchmark allkeys-lfu]
    C -->|Recency/hot set mới| G[Benchmark allkeys-lru]
    C -->|Gần đều| H[Benchmark allkeys-random làm baseline]
    F --> I[Đo hit, origin QPS, memory, p99, stale]
    G --> I
    H --> I
    E --> I
~~~

Nếu dữ liệu **không thể tái tạo** hoặc bị ràng buộc durable semantics, cần đánh giá riêng việc dùng Redis làm storage, persistence/failover và không chỉ eviction. Không đặt một `allkeys-*` policy cho keyspace chứa trạng thái mất một key là mất nghiệp vụ.

## 23. Bẫy “volatile là an toàn” và chuyện mixed workload

Một Redis node có hai nhóm:

~~~text
Group A: hàng triệu cache key có TTL, có thể tái tạo.
Group B: vài nghìn key không TTL, chứa trạng thái quan trọng.
~~~

Chọn `volatile-lru` khiến Group B không bị loại **bởi eviction**, nhưng không giải quyết các vấn đề:

1. Nếu Group B tiếp tục tăng, RAM còn cho Group A giảm.
2. Khi Group A đã bị loại gần hết, các write mới có thể bị từ chối.
3. Một bug khiến cache key quên `EX/TTL` sẽ làm key đó **không còn trong tập eviction**.
4. Redis restart, operator error hoặc failover vẫn có thể ảnh hưởng dữ liệu Group B.
5. Cùng CPU/network/memory limit, traffic cache Group A có thể làm suy giảm các thao tác quan trọng của Group B.

**Khuyến nghị kiến trúc:** nếu phân loại dữ liệu khác nhau rõ rệt về khả năng mất, TTL, SLO và độ nhạy cảm, tách instance/cluster, cấu hình memory và quyền quản trị thường dễ kiểm soát hơn việc trộn tất cả vào một keyspace.

### Lỗi quên expiration

~~~redis
SET product:v2:tenant:acme:id:42 '{"id":42}' EX 300

# Một nhánh code khác vô tình SET lại không có EX:
SET product:v2:tenant:acme:id:42 '{"id":42}'

TTL product:v2:tenant:acme:id:42
~~~

Theo semantics `SET` thông thường, thao tác ghi không kèm expiration/`KEEPTTL` có thể **bỏ TTL trước đó**. Nếu policy là `volatile-lru`, key này không còn là ứng viên eviction sau thao tác ấy.

Cần test mọi đường điền cache: `@Cacheable`, `@CachePut`, warm-up, refresh, admin script, write-through. Đừng giả định chỉ cần cấu hình TTL ở một code path là toàn bộ ứng dụng đều giữ TTL.

## 24. TTL, jitter và dung lượng: giới hạn tuổi không phải bảo đảm giữ key

TTL có ba vai trò khác nhau:

- **Freshness bound theo chính sách:** không dùng một snapshot quá thời hạn được phép.
- **Giảm footprint:** key không dùng sẽ dần hết hạn.
- **Điều tiết miss/refresh:** khi expiration xảy ra, loader có thể cần nạp lại.

Tăng TTL từ 5 lên 30 phút thường có thể làm nhiều key tồn tại lâu hơn trong cache, tăng lượng RAM cần để giữ working set. Nếu `maxmemory` không đổi, eviction có thể tăng, đặc biệt khi cardinality cao hoặc hot set lớn hơn bộ nhớ sẵn có.

### TTL jitter

Nếu 100.000 key được warm cùng thời điểm, cùng TTL đúng 300 giây, chúng có thể hết hạn tập trung sau 5 phút. Dùng TTL trong khoảng 240–300 giây hoặc một phân phối đã định nghĩa có thể dàn thời điểm hết hạn:

~~~java
long baseSeconds = 300;
long jitterSeconds = ThreadLocalRandom.current().nextLong(0, 61);
long ttlSeconds = baseSeconds - jitterSeconds; // 240..300
~~~

Ví dụ chọn **subtractive jitter** vì 300 giây là giới hạn tuổi sau ghi: mọi TTL không vượt 300 giây. Với additive jitter, một số entry sống **lâu hơn** base TTL, chỉ chấp nhận nếu hợp đồng freshness cho phép.

### TTL per-key không đủ chống stale repopulation

~~~text
T1  Loader A đọc DB version 8.
T2  Writer commit version 9 và invalidate Redis.
T3  Loader A SET version 8 EX 300 sau invalidation.
~~~

Key mới có TTL 300 giây, nhưng **dữ liệu vẫn cũ**. Cần nguồn đọc đủ mới, source version/generation và quy tắc publish nguyên tử để loader cũ không ghi lùi. Eviction policy chỉ quyết định key nào bị mất khi RAM căng; nó không biết data version.

## 25. Quan sát sức khỏe Redis cache bằng một dashboard

| Metric | Nguồn quan sát | Tín hiệu |
| --- | --- | --- |
| `used_memory` / `maxmemory` | `INFO memory` | Độ gần ngưỡng eviction theo accounting |
| `used_memory_rss` và cgroup memory | OS/container + Redis | Rủi ro OOM kill/fragmentation |
| `mem_not_counted_for_evict` | `INFO memory` nếu có | Buffer không nằm trong tiêu chí eviction |
| `evicted_keys` | `INFO stats` | Tích lũy số key bị eviction |
| `expired_keys` | `INFO stats` | Tích lũy số key hết hạn do TTL |
| `keyspace_hits`/`keyspace_misses` | `INFO stats` | Redis-level hit/miss, không gồm L1 |
| `instantaneous_ops_per_sec` | `INFO stats` | Mức tải Redis gần hiện tại |
| `rejected_connections` / command errors | `INFO stats` / logs theo phiên bản | Kết nối/lệnh gặp vấn đề; phân loại thêm |
| `used_cpu_user` / `used_cpu_sys` | `INFO cpu` | CPU tích lũy; cần tính delta/time |
| `dbN:keys` và `dbN:expires` | `INFO keyspace` | Số key và số key có TTL trong logical DB |
| `redis_rtt_p95_p99` | Application/client tracing | Độ trễ thực từ JVM, gồm mạng/queue |
| `origin_load_qps` | Application/database | Áp lực nguồn sau eviction |
| Caffeine L1 hit/miss/evictions | JVM metrics | Redis miss có bị L1 che giấu? |
| `cache_write_failures_total` | Application | Noeviction/OOM/network/serialization |
| `cache_value_age_seconds` / stale hit | Application | Cache đủ mới hay chỉ còn key? |

**Counter tích lũy phải dùng delta/rate theo cửa sổ**, không nhìn số `evicted_keys=1,000,000` rồi khẳng định hiện tại đang eviction mạnh. Ví dụ:

\[
\mathrm{eviction\ rate}
=\frac{\mathrm{evicted\_keys}(t_2)-\mathrm{evicted\_keys}(t_1)}
{t_2-t_1}
\]

### Hai lỗi đo lường hay gặp

1. `keyspace_hits/misses` của Redis đếm các lookup ở Redis, **không bao gồm** request đã hit Caffeine L1. Tỷ lệ đó không phải hit rate end-to-end.
2. `evicted_keys` tăng là dấu hiệu áp lực memory, nhưng **mức độ ảnh hưởng** phụ thuộc key bị loại có thật sự được đọc lại không. Cần nối eviction với `origin_load_qps` và p95/p99.

### Gợi ý cảnh báo

- Tỷ lệ memory gần `maxmemory` **và eviction rate tăng**, kèm origin QPS tăng.
- RSS/cgroup memory gần limit dù `used_memory` nhìn còn dư.
- Redis write errors/OOM bắt đầu xuất hiện.
- Redis L2 hit rate giảm đột ngột sau deploy/key schema change.
- Origin load tăng nhanh hơn traffic read, báo hiệu cache churn/stampede.
- Cache stale/version mismatch hoặc invalidation lag vượt freshness contract.

Ngưỡng alert cần dựa trên **baseline, peak traffic và capacity budget** của từng cụm; không cố định một tỷ lệ 80%/90% cho mọi sản phẩm.

## 26. Runbook xử lý sự cố Redis đầy bộ nhớ

### Bước 1 — Xác định loại sự cố

~~~text
Symptom A: evicted_keys tăng; SET còn thành công.
  -> Có memory pressure và eviction đang diễn ra.

Symptom B: Redis trả OOM/rejected writes.
  -> Không thu hồi được đủ chỗ hoặc policy không eviction.

Symptom C: Redis process/container bị OOM kill.
  -> Vượt memory limit thực tế, không chỉ eviction threshold.
~~~

Đọc `INFO memory`, `INFO stats`, container memory và application error logs; phân biệt network timeout/Redis unavailable khỏi cache miss bình thường.

### Bước 2 — Bảo vệ nguồn trước khi “tối ưu cache”

Khi eviction tăng, nhiều cache miss có thể đổ xuống database:

- Giới hạn số source loads đồng thời, nhất là các key khác nhau.
- Dùng single-flight theo key ở JVM và retry budget ở cấp nguồn.
- Tạm dừng **warm-up/refresh batch** không thiết yếu.
- Bật/điều chỉnh circuit breaker và timeout; không retry vô hạn.
- Nếu còn giá trị stale trong **grace đã cho phép**, có thể fallback theo contract; không trả stale cho dữ liệu tài chính/quyền nhạy cảm một cách tùy ý.

### Bước 3 — Kiểm tra nguyên nhân memory pressure

- Key count/car­dinality tăng? Namespace mới có sinh key theo request ID không?
- Payload/giá trị p95/p99 có tăng sau thay đổi serializer không?
- TTL của các nhóm có bị bỏ quên vì `SET` không có `EX`?
- Có key không TTL nằm trong một `volatile-*` policy không?
- Redis `maxmemory` vừa giảm, hoặc container limit vừa thay đổi?
- Một shard Redis Cluster bị skew trong khi shard khác còn dư?
- Replication backlog/AOF buffer/RSS/COW tăng?
- Lượng key warm-up/refresh tăng sau deploy?

Trong production, ưu tiên công cụ **sampling và thống kê bounded**; không dùng `KEYS *` hoặc script duyệt toàn bộ keyspace trên đường nóng để “tìm key lớn” một cách tùy tiện.

### Bước 4 — Chọn hành động ít rủi ro nhất

Có thể giảm cardinality/admission, rút TTL của nhóm ít quan trọng, giới hạn payload, tách cache group, tăng memory **khi host/container thật sự có headroom**, hoặc thay đổi policy sau đánh giá. Nếu dùng managed Redis, triển khai thay đổi qua cấu hình được hỗ trợ và phương án rollback.

**Không tự động `FLUSHALL`/`FLUSHDB` để chữa eviction.** Xóa tất cả key có thể làm toàn bộ request miss, gây cache stampede và làm nguồn sập đúng lúc hệ thống đang yếu.

### Bước 5 — Xác nhận phục hồi

Đo lại:

~~~text
Eviction rate giảm hoặc nằm trong ngân sách có thể chấp nhận.
Redis write errors không còn tăng.
RSS/container memory có headroom.
Source QPS/latency trở về vùng an toàn.
L1/L2 hit và API p95/p99 đạt SLO.
Số stale/version mismatch không tăng.
~~~

Viết postmortem bằng dữ liệu trước/sau, không kết luận “tăng RAM là xong” nếu key cardinality hoặc TTL bug vẫn còn.

## 27. Benchmark chính sách eviction trên workload mô phỏng

Một phép so sánh có kiểm soát nên có **cùng dataset, cùng Redis version, maxmemory, payload, traffic, TTL và request mix**:

| Nhóm thử | Policy | Cần so sánh |
| --- | --- | --- |
| A | `allkeys-lru` | Hiệu quả với recency và scan |
| B | `allkeys-lfu` | Bảo vệ hot keys lâu dài |
| C | `allkeys-random` | Baseline không ưu tiên locality |
| D | `volatile-lru` | Hành vi khi chỉ một phần key có TTL |
| E | `volatile-ttl` | Điều gì xảy ra khi key nóng sắp hết TTL |
| F | `noeviction` | Write errors khi gần đầy, khả năng fallback |

### Thí nghiệm ba pha

1. **Pha nạp:** seed một tập key có size distribution phù hợp, ghi rõ tỷ lệ TTL/non-TTL.
2. **Pha warm:** traffic theo Zipf-like hotness hoặc trace lịch sử được ẩn danh; cho cache đạt working set ổn định.
3. **Pha pressure:** tăng key cardinality hoặc giảm memory trong **test**, ghi metrics theo thời gian; có thể thêm một scan burst và chuyển hot set.

Thu thập:

- Redis hit/miss rate, `evicted_keys`/s và `expired_keys`/s.
- Origin load QPS, DB CPU/latency và số source errors.
- Redis CPU, RSS, memory, command latency.
- Caffeine L1 hit, API p50/p95/p99, JVM CPU/GC.
- Số key thật sự được dùng lại sau eviction, stale response và cache write errors.

**Đừng kết luận bằng một lần chạy.** LRU/LFU xấp xỉ và traffic biến động có thể làm kết quả nhiễu; chạy lại nhiều lần. Nếu chạy benchmark cùng nguồn production, hạn chế tải/chia vùng để không ảnh hưởng người dùng.

### Thử nghiệm phải có kiểu dữ liệu khác nhau

- **Đều:** key được đọc tương đối đồng đều.
- **Lệch mạnh:** số ít key chiếm phần lớn request.
- **Scan burst:** một tác vụ duyệt nhiều key lạnh một lần.
- **Hot set shift:** sản phẩm mới nổi lên rồi cũ đi.
- **Update-heavy:** nhiều invalidation/refresh.
- **Payload lớn:** một số key lớn chiếm phần lớn memory.
- **Multi-tenant:** tenant lớn có khả năng lấn ngân sách của tenant nhỏ.

Không policy nào tự có fairness per tenant. Nếu một tenant lớn đẩy hết hot key của tenant nhỏ, cần **phân vùng cache/budget/admission** phù hợp.

## 28. Kiểm thử tự động cho eviction và cache correctness

| Kịch bản | Kỳ vọng |
| --- | --- |
| Redis memory còn dư, key có TTL | GET hit trước expiration nếu không có invalidation/eviction |
| Redis gần maxmemory với `allkeys-lru` | Có thể eviction cả key không TTL |
| `volatile-lru` nhưng keyspace không có TTL | Lệnh ghi cần bộ nhớ có thể bị từ chối thay vì eviction |
| `noeviction` khi memory đầy | Application xử lý Redis write error, không trả dữ liệu nguồn sai |
| `allkeys-lfu` với hot key và cold scan | Đo hot-key retention theo nhiều lần chạy, không yêu cầu eviction order tuyệt đối |
| Key có TTL 300 giây nhưng bị eviction sớm | Request sau có thể nạp lại chính xác từ nguồn |
| Loader Redis miss rồi DB timeout | Không cache lỗi timeout thành `ABSENT` |
| Product negative cache có TTL | Khi INSERT commit, invalidate negative entry đúng contract |
| Redis L2 eviction trong hệ thống 20 JVM | Source load concurrency nằm trong budget |
| L1 có bản cũ, L2 đã reload bản mới | Version barrier/invalidation ngăn trả stale khi yêu cầu |
| Loader v8 hoàn tất sau commit v9 | Không ghi lùi v9 do stale repopulation |
| Redis replica failover | Ứng dụng xử lý reconnect/miss/timeout, không phụ thuộc cache làm nguồn sự thật |
| Redis Cluster skew một shard | Quan sát eviction riêng từng node, không chỉ số tổng |
| Serializer/namespace đổi v1→v2 | Không đọc nhầm payload không tương thích; footprint hai namespace được tính |
| RSS vượt headroom dù `used_memory` chưa chạm maxmemory | Alert về cgroup/RSS hoạt động |
| SET cập nhật entry không kèm expiration | Test bắt được key trở thành không TTL |

### Bài test giả lập eviction trong adapter

Một cách kiểm tra đơn vị không cần làm đầy Redis thật:

~~~java
// Pseudocode dùng repository/cache adapter giả định.
when(redisCache.get(productKey)).thenReturn(null); // Simulate miss/eviction.
when(repository.load(productKey)).thenReturn(productVersion11);

ProductDto result = service.getProduct(productKey);

assertEquals(11, result.version());
verify(repository, times(1)).load(productKey);
verify(redisCache).putWithTtl(eq(productKey), eq(productVersion11), any());
~~~

Test này xác nhận **đường xử lý miss**, không chứng minh Redis policy thực sự eviction đúng. Cần integration test với Redis riêng/giới hạn RAM để kiểm tra `maxmemory-policy` và hành vi write errors.

### Không test bằng cách làm tràn production

Không giảm `maxmemory` xuống vài MiB hoặc chạy vòng `SET` hàng triệu key trên cụm production chỉ để xem eviction. Sử dụng Redis test container/instance chuyên dụng; kiểm tra resource limit của chính môi trường test để không làm host chung OOM.

## 29. Case study: hit rate giảm dù maxmemory đã lớn

**Bối cảnh giả định:**

~~~text
Redis cache node:
  Container memory limit:       8 GiB
  Redis maxmemory:              5 GiB
  Policy:                       allkeys-lru
  Current used_memory:          gần 5 GiB
  Traffic:                      8.000 requests/s
  Redis key count:              6 triệu key
  Key shape:                    search:v2:tenant:q:random-filter:page
  evicted_keys rate:            tăng mỗi phút
~~~

Nhóm đề xuất tăng Redis maxmemory lên 7,5 GiB để giữ thêm key. Nhưng điều tra cho thấy:

1. Phần lớn search key chỉ được truy cập **một lần** do filter tổ hợp gần như ngẫu nhiên.
2. Một số value 500 KiB bị ghi từ query rất lớn nhưng đọc lại cực ít.
3. TTL 30 phút khiến hàng triệu key lạnh tồn tại đủ lâu để cạnh tranh bộ nhớ với top product.
4. Redis RSS và replication/AOF buffers đã có lúc tăng đáng kể.
5. Cold-start application tạo thêm `GET` và populate cùng key ở nhiều JVM.

### Phương án thử nghiệm

- Không cache các query có cardinality quá cao/khả năng tái sử dụng gần như bằng 0.
- Tách cache group hoặc namespace với TTL ngắn/size limit cho search, giữ product hot set trong budget riêng nếu cần.
- Chuẩn hóa filter/query key, giới hạn payload bằng pagination/summary.
- So sánh `allkeys-lfu` và `allkeys-lru` dưới **cùng traffic**.
- Điều chỉnh source load budget và single-flight để chống stampede.
- Nếu vẫn thiếu RAM sau khi giảm churn, cân nhắc tăng capacity theo đo RSS/headroom và chi phí.

**Không thể biết trước policy nào thắng chỉ từ case study này.** Điểm chắc chắn là tăng `maxmemory` mà không xử lý key cardinality có thể chỉ trì hoãn sự cố.

## 30. Bài tập tình huống có đáp án gợi ý

### Bài A — Volatile policy và key không TTL

Redis dùng `volatile-lru`. Mọi key có TTL đều đã bị eviction; còn lại các key không TTL chiếm gần hết memory. Một lệnh `SET new:key value` cần thêm RAM sẽ thế nào?

**Gợi ý:** có thể bị từ chối vì policy không còn key đủ điều kiện, tương tự noeviction trên phần dữ liệu còn lại. Cần headroom, tách workload hoặc sửa TTL/retention.

### Bài B — LRU hay LFU sau một đợt scan?

Một tập key sản phẩm được đọc thường xuyên, còn một tác vụ batch quét 1 triệu key lạnh một lần. Policy nào đáng benchmark để giảm tác động của scan?

**Gợi ý:** `allkeys-lfu` có thể giữ hot set bền hơn trước scan so với LRU. Nhưng đo thực tế, vì Redis dùng approximation và workload có thể thay đổi.

### Bài C — Eviction trước TTL

Một key được `SET EX 600` lúc 10:00 nhưng bị evict lúc 10:02. Có vi phạm TTL contract không?

**Gợi ý:** không; TTL là thời gian hợp lệ **tối đa**, không phải thời gian chắc chắn được lưu. Request sau phải xử lý miss và nạp lại.

### Bài D — maxmemory và cgroup

Redis có `maxmemory=5 GiB` trong container `6 GiB` nhưng `used_memory_rss` tiến sát 6 GiB khi AOF/replication hoạt động. Có thể yên tâm vì `used_memory<5 GiB`?

**Gợi ý:** không. RSS/replication/persistence overhead có thể khiến container OOM kill; phải đo headroom và điều chỉnh kiến trúc/config.

### Bài E — Tính nguồn tải

Ứng dụng có Q=2.000 read/s, h1=80% và L2 hit từ 95% giảm xuống 50% do eviction. Tính origin loads/s theo mô hình mỗi miss là một load.

**Gợi ý:** trước: `2000×0,2×0,05=20`/s; sau: `2000×0,2×0,5=200`/s, tăng **10 lần**. Có single-flight thì số load thật có thể khác.

### Bài F — TTL bị xóa khi SET lại

Một code path ghi `SET product:key value EX 300`, nhưng code path khác dùng `SET product:key newValue` không EX. Với `volatile-lfu`, hệ quả gì?

**Gợi ý:** key có thể mất expiration, không còn trong tập đủ điều kiện volatile eviction và tồn tại quá lâu. Cần kiểm thử tất cả write paths/TTL, xem xét `KEEPTTL` khi semantics phù hợp.

### Bài G — Read-your-writes

User cập nhật sản phẩm version 19; Redis L2 eviction version cũ, loader mới lại đọc replica version 18 rồi cache nó. Có phải eviction policy gây sai dữ liệu?

**Gợi ý:** policy gây miss, nhưng **nguyên nhân stale** là loader đọc nguồn chưa đủ mới và thiếu version barrier. Dùng mốc commit/primary/replica watermark.

### Bài H — Cache có dữ liệu không được phép mất

Một Redis instance giữ cả trạng thái session quan trọng và cache sản phẩm có thể tái tạo. Có nên chuyển sang `allkeys-lru` để giảm lỗi ghi khi RAM đầy?

**Gợi ý:** không trước khi xác minh sessions có được phép bị eviction hay không. Cần tách hai loại dữ liệu hoặc thiết kế durability/availability riêng; allkeys có thể loại cả session.

### Bài I — Chọn giữa hai phương án

Đổi `allkeys-lru` sang `allkeys-lfu` khiến hit rate tăng 2 điểm, nhưng Redis CPU tăng và những key mới sau campaign có latency cao trong 1 phút đầu. Đã chắc LFU là lựa chọn tốt hơn?

**Gợi ý:** chưa. So sánh origin QPS, chi phí CPU/memory, hot-set shift, p95/p99 người dùng, stale/error rate và kết quả lặp nhiều lần.

## 31. Checklist vận hành production

- [ ] Xác định Redis đang **chỉ chứa cache tái tạo được** hay còn dữ liệu phải tồn tại; không trộn policy tùy tiện.
- [ ] Ghi rõ `maxmemory`, `maxmemory-policy` và cách cấu hình bền vững của từng Redis node/cluster.
- [ ] Đo `used_memory`, `used_memory_rss`, `mem_not_counted_for_evict` (nếu có) và cgroup RSS/headroom.
- [ ] Cân nhắc replication/AOF/persistence, fork/COW, allocator fragmentation, network buffers và tải ghi.
- [ ] Chọn giữa `allkeys-*`, `volatile-*` và `noeviction` theo loại key thực sự có/không TTL.
- [ ] Nhận diện volatile policy **không có nạn nhân** khi bộ nhớ key không TTL tăng.
- [ ] Không coi `noeviction` là durability; application xử lý Redis write OOM đúng cách.
- [ ] Không coi TTL là cam kết key sẽ tồn tại đến deadline; eviction có thể xảy ra sớm.
- [ ] Tất cả đường `SET`, `@Cacheable`, refresh, warm-up có TTL/prefix/schema phù hợp.
- [ ] Key không chứa request ID/nonce ngẫu nhiên nếu không có khả năng được dùng lại.
- [ ] Đo payload/value memory p50/p95/p99 và giới hạn key/value kích thước quá lớn.
- [ ] Không cache timeout/exception thành `ABSENT` hoặc dữ liệu thành công giả.
- [ ] Có policy source timeout, retry budget, circuit breaker và single-flight khi Redis miss tăng.
- [ ] Tính memory budget theo primary shard và replica, không coi Cluster là một pool RAM toàn cục.
- [ ] Có invalidation/update sau commit, version/generation và ngăn stale repopulation.
- [ ] Caffeine L1 và Redis L2 có hit/miss/TTL/eviction/metrics riêng; không nhầm denominator.
- [ ] Theo dõi `evicted_keys` và `expired_keys` bằng rate, không nhìn counter tích lũy đơn lẻ.
- [ ] Đo Redis CPU/RSS, RTT, origin QPS, DB connection pool và API p95/p99 trên cùng timeline.
- [ ] Khi đổi policy, kiểm thử workload skew/scan/hot-set shift/payload lớn và chạy nhiều lần.
- [ ] Thay đổi production qua config management/canary, có rollback và tránh eviction hàng loạt ngoài ý muốn.
- [ ] Không sử dụng `FLUSHALL` hoặc vòng `KEYS *` trên production làm “bài test capacity” tùy tiện.
- [ ] Có runbook phân biệt eviction pressure, lỗi Redis write OOM và container OOM kill.

## Tổng kết

**Quản lý bộ nhớ Redis với `maxmemory` và chính sách loại bỏ** là lựa chọn giữa **những bản sao nào nên giữ** khi RAM có giới hạn. `allkeys-lru` quan tâm recency, `allkeys-lfu` ưu tiên frequency tương đối, `allkeys-random` không dùng locality; các chính sách `volatile-*` chỉ chọn key có TTL, còn `noeviction` không chủ động loại key nhưng có thể khiến ghi bị từ chối. Không policy nào thay thế việc thiết kế **cache key, TTL, size, dữ liệu có thể tái tạo và ngân sách nguồn**.

Hãy nhớ **eviction khác expiration**: key có thể bị loại **trước TTL** do thiếu chỗ, và một key còn TTL không chứng minh snapshot nguồn vẫn đúng sau cập nhật. `maxmemory` cũng **không phải hard RSS limit**: cần tính allocator overhead, replication/AOF, copy-on-write và container headroom. Với Caffeine L1, Redis L2 và Spring Cache, đừng chỉ đo Redis hit rate; hãy quan sát **L1/L2 hit có điều kiện, eviction/expiration rate, origin QPS, bộ nhớ/CPU Redis, JVM GC, p95/p99, lỗi ghi và độ mới dữ liệu**. Một cache thành công là cache tiết kiệm tài nguyên **mà vẫn trả kết quả đúng**, không phải cache giữ được nhiều key nhất.
