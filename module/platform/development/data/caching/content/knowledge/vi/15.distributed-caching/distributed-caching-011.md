# Tránh khóa quá lớn và điểm nóng trên một phân mảnh

## 1. Khi mở rộng cache phân tán, nút thắt có thể chuyển từ database sang khóa và phân mảnh

Trong module **DATA_CACHING**, cache giúp giảm độ trễ, giảm tải nguồn dữ liệu và kiểm soát chi phí truy cập. Khi triển khai trên nhiều JVM hoặc nhiều máy chủ, sử dụng **Redis Cluster**, **Caffeine** và **Spring Cache**, hệ thống còn phải quản lý sự đồng thời, độ mới, dung lượng, TTL, eviction và invalidation.

Một thiết kế có thể hoạt động tốt với một Redis node nhưng gặp vấn đề sau khi mở rộng:

- Tất cả request làm mới dữ liệu phải chờ **một khóa toàn cục**, dù mỗi request xử lý một sản phẩm khác nhau.
- Một tenant lớn chiếm hầu hết lưu lượng nhưng mọi key của tenant bị ghim vào **một hash slot** vì cách dùng Redis hash tag.
- Một key cực nóng nhận hàng chục nghìn `GET`/giây. Thêm node Redis nhưng key vẫn thuộc một slot và một node chịu phần lớn công việc.
- Công việc nạp cache trên các instance giữ lock quá lâu, kéo dài hàng đợi; khi lock hết hạn, nhiều loader vẫn chạy và kết quả cũ có thể ghi đè kết quả mới.
- Hệ thống phân vùng sai khiến nhiều task quét dữ liệu dùng một shard, trong khi các shard khác hầu như không hoạt động.

**Hai nguyên nhân chính cần tách bạch:**

1. **Khóa quá lớn (coarse-grained locking):** những công việc độc lập không thể tiến hành đồng thời vì chúng dùng chung một tài nguyên đồng bộ hóa.
2. **Điểm nóng trên một phân mảnh (hot shard/hot slot):** tải khóa, dữ liệu hoặc tác vụ tập trung vào một phân mảnh hoặc node, vượt năng lực của phần đó dù tổng cụm còn tài nguyên rảnh.

Chúng có thể xảy ra cùng lúc nhưng không cùng một bệnh. **Đổi sang lock nhỏ hơn** có thể tăng concurrency nhưng vẫn không chuyển một Redis hot key sang node khác. **Thêm node Redis** có thể tăng dung lượng toàn cụm nhưng không làm một lock toàn cục cho phép xử lý song song.

> Nguyên tắc: định nghĩa **bất biến cần được bảo vệ bằng khóa** và **đơn vị cần được phân phối tải** trước khi chọn độ hạt khóa, hash tag, số shard hoặc cách mở rộng cụm.

## 2. Cần phân biệt key, shard logic, hash slot và node vật lý

Trong hệ thống nhiều tầng, những thuật ngữ sau dễ bị dùng lẫn nhau:

| Khái niệm | Ví dụ | Vai trò | Không nên suy ra |
| --- | --- | --- | --- |
| **Cache key** | `product:t7:42` | Định danh một entry | Mỗi key có một server riêng |
| **Logical shard** | Shard 07 của job warm-up | Nhóm công việc do ứng dụng định nghĩa | Luôn khớp một Redis slot |
| **Redis hash slot** | Một trong **16.384 slot** của Redis Cluster | Đơn vị phân bố key trên cluster | Một slot có thể được chia đồng thời giữa nhiều master |
| **Redis master/node** | Node nhận nhiều hash slot | Phục vụ lệnh của các slot nó sở hữu | Số slot bằng nhau tạo ra tải bằng nhau |
| **Lock key** | `lock:product:t7:42` | Điều phối công việc đang tranh chấp | Có cùng phạm vi với dữ liệu được khóa nếu đặt tên tùy ý |
| **Nguồn chuẩn** | Database/product service | Quyết định giá trị/phiên bản có thẩm quyền | Redis SET tự đồng bộ nguyên tử với nguồn |

Trong **Redis Cluster**, key được gán một hash slot, và tại một thời điểm slot được một master node sở hữu theo trạng thái cluster. Redis Cluster phân bố **slot**, không tự tách một **key nóng** ra nhiều master để cùng xử lý ghi vào key đó.

Một **logical shard** do ứng dụng đặt ra có thể gồm nhiều key/slot; còn một Redis slot có thể chứa nhiều key. Cần biết ta đang tối ưu phân bố **worker**, **key cache** hay **lệnh Redis** để tránh chọn nhầm cơ chế.

### Số lượng key cân bằng vẫn có thể không cân bằng tải

Giả sử mỗi node chứa cùng **200.000 key**, nhưng node A giữ một key được truy vấn **50.000 lần/giây**, còn các key trên node B rất ít được đọc. Hai node có cùng số key nhưng **A có thể quá tải**.

Đừng chỉ nhìn `DBSIZE`, số slot hoặc tổng memory. Cần quan sát **request rate, bytes, độ trễ, giá trị nóng và lệnh đắt** theo node/slot hoặc nhóm key.

## 3. Khóa bảo vệ điều gì: nghiệp vụ, thao tác cache hay công việc nạp?

Khóa trong cache phân tán có nhiều mục tiêu, mỗi mục tiêu có một **critical section** khác nhau:

1. **Chống cache stampede:** nhiều caller cùng miss một key, chỉ một loader nên gọi nguồn trong một khoảng ngắn.
2. **Điều phối refresh/warm-up:** không để nhiều worker chạy trùng một dataset, hoặc trùng một shard.
3. **Bảo vệ thao tác read-modify-write:** tránh các update cạnh tranh trên một trạng thái có thẩm quyền.
4. **Điều phối công việc nền:** tránh hai tiến trình dọn/công bố cùng thế hệ dữ liệu.
5. **Giảm tải nguồn:** giới hạn số request cùng lúc, đôi khi không cần độc quyền tuyệt đối mà chỉ cần semaphore/rate limiter.

Với mục tiêu (1), khóa theo **cache key** thường phù hợp: việc đọc sản phẩm 42 không cần chặn sản phẩm 43. Với mục tiêu (2), khóa theo **dataset/version/shard** có thể phù hợp vì nhiều key cùng thuộc một unit công việc. Với mục tiêu (3), nếu điều kiện nghiệp vụ thực sự cần tính đúng đắn cao, **giao dịch và cập nhật có điều kiện ở nguồn sở hữu** thường là điểm chốt quan trọng hơn một Redis lease.

Đừng nhầm **mutex** với **rate limit**. Một lock cho phép một worker chạy cùng lúc nhưng một worker vẫn có thể gọi DB hàng nghìn lần/giây. Ngược lại, rate limiter cho phép một số worker chạy nhưng giới hạn tổng QPS; nó không bảo đảm một key chỉ có một loader.

## 4. Race và nghẽn hàng đợi do dùng một khóa toàn cục

Giả sử tám request đồng thời muốn load tám sản phẩm khác nhau. Code minh họa dùng một khóa chung:

~~~java
synchronized (globalCacheLoadLock) {
    ProductView value = cache.getIfPresent(key);
    if (value == null) {
        value = repository.load(key);
        cache.put(key, value);
    }
    return value;
}
~~~

Trong **một JVM**, monitor này tuần tự hóa cả những key không liên quan. Request nạp sản phẩm A mất 50 ms có thể khiến B, C, D... đợi dù chúng có thể dùng các hàng/partition database khác nhau.

~~~mermaid
sequenceDiagram
    participant A as Request A / key 42
    participant B as Request B / key 43
    participant C as Request C / key 44
    participant G as Một global mutex
    participant D as DB
    A->>G: Acquire
    G-->>A: Granted
    A->>D: Load key 42 (50 ms)
    B->>G: Acquire -> WAIT
    C->>G: Acquire -> WAIT
    D-->>A: key 42
    A->>G: Release
    G-->>B: Granted
    B->>D: Load key 43
    Note over B,C: Key khác vẫn bị chặn vì chung khóa
~~~

Nếu critical section mất **50 ms**, thông lượng lý tưởng của một lock tuần tự chỉ khoảng:

\[
\frac{1}{0{,}05\ \mathrm{s}}=20\ \text{lượt/giây}
\]

cho **những lần phải đi qua section đó**, chưa tính overhead. Đầu vào 200 request/giây không thể được đáp ứng ổn định bằng chỉ một section tuần tự 50 ms nếu mọi request đều phải giữ lock. Hàng đợi tăng và p99 xấu đi.

**Điều kiện quan trọng:** phép tính này chỉ dùng cho mô hình một critical section xử lý tuần tự; không nên áp vào tổng throughput khi nhiều request cache hit **bỏ qua lock**, hoặc khi DB load được thực hiện ngoài critical section.

### Global distributed lock còn đắt hơn

Nếu `lock:cache-load` là **một Redis lock key chung cho toàn cluster**, những tiến trình trên nhiều JVM cũng phải cạnh tranh cùng lock, tạo thêm round trip, retry và timeout. Lúc Redis lock key trở thành hot key, vấn đề **khóa quá rộng** đồng thời góp phần tạo **hot slot**.

## 5. Chọn độ hạt khóa: global, tenant, shard hay key?

| Độ hạt | Ví dụ lock key | Lợi ích | Hạn chế |
| --- | --- | --- | --- |
| Toàn hệ thống | `lock:cache-refresh` | Dễ hiểu, tránh job trùng toàn cục | Chặn mọi công việc độc lập; một điểm nóng |
| Theo dataset/version | `lock:catalog:t7:v12` | Phù hợp công bố một dataset | Batch lớn giữ quyền lâu, tenant nóng làm chờ |
| Theo tenant | `lock:tenant:t7` | Cô lập các tenant khác | Mọi key trong cùng tenant vẫn bị tuần tự hóa |
| Theo shard logic | `lock:warm:t7:v12:s07` | Tải nhiều shard song song có kiểm soát | Shard lệch tải; quản lý ownership/checkpoint |
| Theo cache key | `lock:product:t7:42` | Key độc lập có thể load song song | Nhiều lock key, retry và bookkeeping; hot key vẫn tranh |
| Lock striping | `lock:bucket:07` | Giới hạn số object lock | Hai key khác nhau có thể đụng cùng bucket gây chờ giả |

**Chọn đơn vị nhỏ nhất còn bảo vệ được bất biến**. Nếu thao tác cập nhật hai key phải nguyên tử cùng nhau, dùng hai lock độc lập chưa chắc đủ; cần protocol thứ tự khóa hoặc giao dịch/thiết kế dữ liệu phù hợp. Nếu chỉ nạp một key để hiển thị, lock toàn bộ catalog thường quá rộng.

Không nên tạo hàng triệu `ReentrantLock` trong một map không có giới hạn/dọn dẹp chỉ để dùng local per-key lock. Trong một JVM, **Caffeine `Cache.get(key, loader)`** hoặc cơ chế single-flight giúp phối hợp loader cùng key mà không buộc ứng dụng tự quản lý từng object khóa suốt đời. Phạm vi đó vẫn chỉ là **cache instance cục bộ**.

## 6. Thay global lock bằng per-key single-flight khi bài toán là nạp một key

Một luồng cache-aside đơn giản nhưng dễ nạp trùng:

~~~java
ProductView value = cache.getIfPresent(key);
if (value == null) {
    value = repository.load(key);
    cache.put(key, value);
}
return value;
~~~

Hai thread có thể cùng thấy MISS. Nếu chỉ cần gom loader trên **một JVM**, dùng API kết hợp:

~~~java
Cache<String, ProductView> cache = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(60))
        .recordStats()
        .build();

ProductView get(String key) {
    return cache.get(key, repository::load);
}
~~~

Caffeine xử lý việc nạp theo key trong phạm vi cùng cache instance theo ngữ nghĩa API. Những key độc lập có khả năng tiến triển độc lập hơn so với một global mutex do ứng dụng tự dựng.

Nhưng nếu có **12 JVM**, mỗi JVM đều miss Redis L2, vẫn có thể tới **12 lượt load DB** cho cùng key. Đó là ranh giới giữa **local single-flight** và **distributed coordination**; muốn giảm tải giữa các JVM cần thêm cơ chế khác nếu số liệu cho thấy cần.

### Spring Cache không tự tạo khóa cluster-wide

~~~java
@Cacheable(
    cacheNames = "productById",
    key = "#tenantId + ':' + #productId",
    sync = true
)
public ProductView load(String tenantId, long productId) {
    return repository.load(tenantId, productId);
}
~~~

`sync = true` yêu cầu backend hỗ trợ cách đồng bộ nạp phù hợp; với Caffeine trong một JVM có thể tận dụng atomic loading. Nhưng **không được coi đây là distributed lock** cho toàn bộ các instance Spring Boot, hay cơ chế bảo vệ tính đúng đắn xuyên database và cache. Cần kiểm tra cache manager, provider/version và semantics thực tế.

## 7. Redis Cluster: hiểu hash slot trước khi chọn key

Redis Cluster sử dụng **16.384 hash slot** để phân bố key. Theo mặc định, Redis tính slot từ CRC16 của key và lấy theo số slot; các key phân bố qua các slot, rồi slot được gán cho master node.

Redis hỗ trợ **hash tag**: khi key có một cặp ngoặc nhọn chứa phần không rỗng thích hợp, phần **bên trong** được dùng để xác định slot. Nhờ vậy, nhiều key khác nhau có thể cố ý được đặt **trong cùng slot** để phục vụ các thao tác multi-key hoặc Lua cần collocation.

Ví dụ:

~~~redis
CLUSTER KEYSLOT product:t7:42
CLUSTER KEYSLOT product:t7:43

CLUSTER KEYSLOT product:{t7}:42
CLUSTER KEYSLOT product:{t7}:43
~~~

Hai key cuối có hash tag `{t7}`, nên **cùng slot**, dù ID sản phẩm khác. Hai key đầu **không bắt buộc** cùng slot. Việc sử dụng ngoặc nhọn chỉ có ý nghĩa định tuyến khi tuân theo quy tắc hash tag của Redis Cluster; không nên đoán slot từ vị trí tên khóa.

### Hash tag là công cụ, không phải mặc định tốt cho mọi tenant

Nếu ứng dụng đặt tất cả 500.000 sản phẩm của tenant `t7` vào:

~~~text
product:{tenant:t7}:1
product:{tenant:t7}:2
product:{tenant:t7}:3
...
~~~

toàn bộ key mang cùng hash tag `tenant:t7` và bị ghim vào **một slot**. Một tenant rất lớn có thể làm slot/node đó quá tải trong khi các node khác rảnh.

Có thể muốn dùng chung slot để chạy một giao dịch hoặc Lua trên nhiều key liên quan. Đó là một **đánh đổi có chủ đích**, không phải lý do để collocate mọi key của tenant.

## 8. Điểm nóng ở key, slot, node và shard logic: chẩn đoán phải đúng cấp

~~~mermaid
flowchart TD
    K1["Một cache key cực nóng"] --> S1["Hash slot S"]
    K2["Nhiều key cùng hash tag tenant"] --> S1
    S1 --> N1["Redis master A"]
    S2["Các slot khác"] --> N1
    S3["Các slot khác"] --> N2["Redis master B"]
    S4["Các slot khác"] --> N3["Redis master C"]
    N1 --> H["CPU / latency / network cao"]
    N2 --> Q["Còn năng lực"]
    N3 --> Q
~~~

Các dạng lệch tải khác nhau:

1. **Hot key:** một key đơn lẻ nhận phần lớn GET/SET. Cả khi slot có nhiều key, key này vẫn là một điểm nóng.
2. **Hot slot:** nhiều key bị ghim vào một slot, ví dụ cùng hash tag, khiến tổng tải của slot cao.
3. **Hot node:** node sở hữu nhiều slot bận hoặc có phần cứng/điều kiện mạng kém; không nhất thiết có một slot đặc biệt nóng.
4. **Hot application shard:** partition của queue/worker gánh quá nhiều công việc, dù Redis key đã phân bố đều.
5. **Hot lock:** nhiều request tranh cùng lock key, làm tăng retry và thời gian chờ, đôi khi tạo điểm nóng Redis riêng.

**Reshard Redis** có thể chuyển toàn bộ slot sang node khác để cân bằng node, nhưng **không chia một slot đang hot thành hai slot**, và không làm nhiều lệnh ghi vào một key trở thành phân tán. Cần thiết kế lại key/partition hoặc kiến trúc đọc/ghi nếu điểm nóng nằm ngay trong slot/key.

## 9. Vì sao phân bố theo số key không đủ: đo skew theo tải

Giả sử một cụm có **4 master** phục vụ tổng **80.000 GET/giây**. Nếu phân bố đều, trung bình mỗi master xử lý khoảng **20.000 GET/giây**. Nhưng thực tế:

| Master | GET/giây (minh họa) | Tỷ lệ tổng tải |
| --- | ---: | ---: |
| A | 56.000 | 70% |
| B | 10.000 | 12,5% |
| C | 8.000 | 10% |
| D | 6.000 | 7,5% |

Có thể định nghĩa **load skew factor**:

\[
\mathrm{Skew}=
\frac{\max_i(\text{tải đo trên node }i)}
{\operatorname{avg}_i(\text{tải đo trên các node})}.
\]

Với số liệu minh họa, \(\mathrm{Skew}=56{,}000/20{,}000=2{,}8\). Điều đó cho thấy nút A gánh **2,8 lần** mức trung bình theo metric GET/s. Dù vậy, GET/s không phản ánh đầy đủ chi phí: một lệnh xử lý value 2 MB hoặc Lua dài có thể tốn tài nguyên hơn nhiều GET nhỏ.

Nên phân tích đồng thời:

- Redis commands/s theo **node**, và khi có công cụ phù hợp theo **slot** hoặc key fingerprint.
- CPU, p95/p99 latency, network in/out, bytes read/written và bộ nhớ node.
- Phân bố key count **và** request count; keyspace có cân bằng không?
- Tỷ lệ lệnh theo loại: GET, MGET, SET, Lua/EVAL, scan/batch.
- Tải từ lock acquisition/retry, cùng TTL expiry, eviction và client reconnect.
- Lưu lượng theo tenant/product group, nhưng tránh log raw ID nhạy cảm hoặc label metric có cardinality cực cao.

Không áp một ngưỡng skew duy nhất cho mọi cluster; phải gắn với SLO latency và headroom của từng node.

## 10. Thiết kế key để tách tenant nóng mà không phá ngữ nghĩa

Nếu tenant lớn bị ghim vào một slot do `{tenant:t7}`, một lựa chọn là phân **bucket** ổn định theo entity:

~~~text
bucket = stableHash(productId) mod 16

product:{t7:b00}:42
product:{t7:b07}:43
product:{t7:b11}:44
...
~~~

Ở đây `b00`, `b07`... là minh họa; bucket thực tế phải được tính bằng thuật toán ổn định. Mỗi hash tag dạng `{t7:bXX}` có thể rơi vào một hash slot khác; **không được mặc định 16 bucket chắc chắn nằm trên 16 slot khác nhau hoặc trên 16 node**, vì mapping hash có thể va chạm, và cụm có thể có ít node hơn.

Các ràng buộc:

- Hàm hash, encoding, số bucket và phiên bản key phải **ổn định giữa JVM và các lần deploy**.
- Tenant/locale/schema vẫn phải nằm trong namespace nếu ảnh hưởng kết quả hoặc quyền.
- Thay đổi số bucket từ 16 lên 32 làm thay đổi vị trí của nhiều key; cần kế hoạch **migration, dual-read hoặc versioned namespace** có TTL/cleanup.
- Các thao tác yêu cầu nhiều key cùng slot có thể **không còn thực hiện được bằng cùng một Lua/MULTI**, nếu các key bị tách sang các slot khác.
- Nếu thật sự cần cập nhật nhiều key nguyên tử, xem xét **gom dữ liệu có bất biến chung vào một đơn vị** hoặc giữ chúng cùng slot một cách giới hạn, không collocate toàn bộ tenant.

### Redis Cluster và multi-key operations

Một số thao tác nhiều key yêu cầu các key liên quan ở cùng slot; nếu không, client/server có thể trả `CROSSSLOT` hoặc không thực hiện như mong đợi. Vì vậy **phân tán nhiều key hơn** và **atomicity giữa các key** có đánh đổi trực tiếp. Không nên tự sửa lỗi CROSSSLOT bằng cách bọc tất cả key trong một hash tag toàn cục: cách đó có thể tạo hot slot cực lớn.

## 11. Chuyển hash slot không giống thay đổi phân vùng logic

Redis Cluster quản lý việc gán các slot cho node và có quy trình resharding. Di chuyển slot có thể hữu ích nếu một master chứa **nhiều slot bận** hơn master khác, còn cụm có năng lực dư.

Nhưng khi mọi thao tác của tenant đều mang hash tag `{tenant:t7}`, việc chuyển slot đó chỉ **di chuyển điểm nóng** sang node khác. Nó không phân tán được khối lượng của tenant qua nhiều master.

Nếu ứng dụng dùng logical shard theo `stableHash(key) mod N`, tăng N từ 8 lên 16 sẽ **đổi ownership của nhiều key/task**; đó là migration ở tầng ứng dụng chứ không đồng nghĩa với Redis Cluster tự đổi cách hash key.

Các lựa chọn và rủi ro:

| Thay đổi | Khi hữu ích | Vẫn chưa giải quyết |
| --- | --- | --- |
| Reshard slot Redis | Node A nhiều slot bận, node B rảnh | Một hot slot không thể chia nhỏ trong lúc giữ nguyên key names |
| Thêm Redis master | Cluster thiếu tổng CPU/memory/throughput | Hot key/slot vẫn nằm trên một master |
| Bỏ hash tag quá rộng | Nhiều key bị collocate vô ích | Hot key đơn lẻ và quy trình cần atomic cross-key |
| Bucket hash tag theo entity | Một tenant chiếm một slot | Migration, slot collisions, tính nhất quán nhiều key |
| Shard job/worker | Một queue worker bị quá tải | Hot Redis key vẫn không giảm |
| L1 gần caller | GET lặp ở key cực nóng | Invalidation local, RAM và độ cũ |

Trước khi sửa key scheme, đo xem **chi phí tập trung ở chính key, slot, node hay job coordination**. Nếu chẩn đoán sai, việc di chuyển có thể chỉ làm tăng cache miss và tạo đợt tải lại.

## 12. Hot key không thể “shard bằng hash” đơn giản như nhiều key độc lập

Một key `product:t7:42` rất nóng có thể nhận mọi truy vấn dù các key khác đã được phân bố đều. Hashing vẫn đưa **một key** về **một slot**.

Đối với **đọc nhiều, ghi ít**, có thể cân nhắc:

- **Caffeine L1** tại từng JVM để giảm lượt GET Redis; cần TTL/phiên bản và invalidation cho các L1.
- **Near-cache/local memoization** cho các dữ liệu công khai hoặc dữ liệu cho phép cũ trong ngưỡng.
- Nếu hệ thống Redis và mô hình nhất quán cho phép, **read replica** có thể nhận một phần lượt đọc; phải chấp nhận/kiểm soát replication lag và định tuyến đúng.
- **Bản sao read-only theo key có phiên bản** ở các slot khác nhau, cùng chiến lược fanout/đổi generation; phức tạp hơn và cần chứng minh không đọc phiên bản cũ.
- **Giảm payload** hoặc tách dữ liệu lớn; không tự động sao chép nhiều lần cùng object khổng lồ.

Đối với **ghi nhiều vào một key**, nhân nhiều bản sao có thể làm khó bảo đảm đúng hơn. Nếu đó là bộ đếm thống kê **không cần chính xác tức thời**, có thể chia counter thành nhiều bucket rồi tổng hợp. Nhưng **quota tiền, tồn kho hoặc hạn mức cứng** không được tách counter rồi cho phép tiêu thụ độc lập mà thiếu cơ chế giữ bất biến tổng.

### Ví dụ với các bucket counter

~~~text
analytics:views:{campaign-42:b0}
analytics:views:{campaign-42:b1}
analytics:views:{campaign-42:b2}
analytics:views:{campaign-42:b3}
~~~

Nếu các bucket nằm ở những slot khác nhau, tổng view có thể được cộng bằng nhiều lượt đọc, chấp nhận dữ liệu cập nhật không cùng thời điểm. Đây là mẫu cho **analytics eventual consistency**, không phải lời giải bảo đảm một số dư chính xác tại thời điểm chốt giao dịch.

## 13. Distributed lock theo key: công thức đúng chưa đủ nếu không có fencing

Redis có thể dùng lease cho cache load hoặc refresh:

~~~redis
SET lock:product:t7:42 unique-token NX PX 3000
~~~

`NX` yêu cầu lock chưa tồn tại; `PX 3000` đặt thời hạn 3 giây để phục hồi nếu owner chết. Đây là **lease**, không phải khóa tồn tại vô hạn.

Luồng xử lý đúng tối thiểu:

~~~text
1. GET cache key -> HIT thì trả.
2. Nếu MISS, thử lấy lock theo đúng cache key.
3. Nếu có lock: kiểm tra lại cache; nếu vẫn MISS thì load nguồn.
4. Ghi value với TTL, xử lý version nếu cần.
5. Release lock bằng compare-token-and-delete nguyên tử.
6. Nếu không có lock: backoff/chờ giới hạn, đọc lại cache,
   hoặc trả fallback phù hợp thay vì spin liên tục.
~~~

### Giải phóng lock an toàn

~~~lua
-- KEYS[1] = lock key; ARGV[1] = token riêng của owner
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

Không được `DEL` lock key vô điều kiện. Nếu owner A hết lease và B vừa nhận lease mới, A chạy xong muộn có thể xóa nhầm lock của B.

### Lease hết hạn trong khi owner còn chạy

~~~text
T1: A lấy lock 3 giây, đọc v1 và bị pause.
T2: DB commit v2; key cache được invalidate.
T3: Lease A hết hạn; B lấy lock, đọc v2, SET v2.
T4: A tiếp tục, SET v1 sau B.
~~~

Token-safe unlock **không ngăn** A viết v1 sau khi mất ownership. Khi đúng đắn về phiên bản quan trọng, cần **fencing token/monotonic generation tại nơi nhận kết quả**, conditional publish hoặc đọc từ nguồn có bảo đảm phù hợp. Một random token xác thực owner cho thao tác release **không tự là fencing token tăng đơn điệu**.

Nếu Redis failover hoặc mạng phân vùng làm hai worker cùng tưởng mình có quyền, lock đơn giản trên một instance **không chứng minh mutual exclusion tuyệt đối** trong mọi lỗi. Với bất biến nghiệp vụ cao, dùng transaction/constraint tại nguồn có thẩm quyền thay vì trao quyền quyết định cho lock cache.

## 14. Không tạo vòng lặp tranh lock làm chính slot khóa càng nóng

Một anti-pattern của distributed lock:

~~~text
while not acquireLock(K):
    retry immediately
~~~

Với 1.000 request cùng tranh key nóng, mỗi request liên tục gửi `SET NX`, khiến lock key/slot nhận hàng loạt lệnh thất bại, tăng CPU Redis và network. Bản thân **cơ chế chống stampede trở thành nguồn tải mới**.

Thiết kế tốt hơn:

- **Single-flight local trước**: gom follower trong mỗi JVM, hạn chế số client thật sự tranh Redis.
- **Backoff + jitter**: chờ có giới hạn và rải thời điểm retry; không busy-spin.
- **Đọc lại cache khi chờ**: nếu owner đã ghi value, follower không cần lấy lock nữa.
- **Timeout và fallback**: không tạo hàng đợi vô hạn; xử lý stale value chỉ khi nghiệp vụ cho phép.
- **Giới hạn số waiter/concurrency** và bảo vệ DB khi lock holder lỗi.
- **Tách khóa độc lập**: không dùng một lock cho mọi tenant/key; nhưng cũng không tạo nhiều lock key không giới hạn cho traffic bất thường.

Đếm riêng `lock_attempts`, `lock_failed`, `wait_duration`, `lease_expired` và `source_load_count`. Một hệ thống có source QPS thấp nhưng hàng triệu lock retries/giây vẫn có thể làm Redis mất ổn định.

## 15. Minh họa Java/Spring: phối hợp per-key có giới hạn

Đoạn code sau tập trung vào **hình dạng của giao thức**, không phải thư viện distributed lock hoàn chỉnh:

~~~java
public final class RedisLoadCoordinator {
    private final StringRedisTemplate redis;

    public RedisLoadCoordinator(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public boolean tryAcquire(String lockKey, String token) {
        return Boolean.TRUE.equals(
                redis.opsForValue().setIfAbsent(
                        lockKey, token, Duration.ofSeconds(3)));
    }

    public Long release(String lockKey, String token) {
        String lua = """
                if redis.call('GET', KEYS[1]) == ARGV[1] then
                    return redis.call('DEL', KEYS[1])
                end
                return 0
                """;
        DefaultRedisScript<Long> script =
                new DefaultRedisScript<>(lua, Long.class);
        return redis.execute(script, List.of(lockKey), token);
    }
}
~~~

Cần imports và cấu hình `StringRedisTemplate`/serializer tương ứng; snippet mô tả hai thao tác phối hợp. Trong Redis Cluster, script trên chỉ đụng **một lock key** nên không gặp yêu cầu collocate nhiều key; nếu script được mở rộng để đọc/ghi value key cùng lúc, mọi key nó chạm đến cần ở **cùng hash slot** theo quy tắc cluster.

Bên gọi vẫn phải:

1. Lấy key có đủ tenant/namespace; dùng token ngẫu nhiên riêng cho mỗi lần lấy lock.
2. Kiểm tra lại cache sau khi lấy lock.
3. Đặt timeout cho loader; không tự tin loader luôn kết thúc trước 3 giây.
4. Bắt lỗi nguồn, retry có giới hạn và không coi timeout là NOT_FOUND.
5. Khi mất lease, không công bố kết quả sai; có cơ chế version/fencing nếu yêu cầu.
6. Khi không lấy được lock, dùng backoff và giới hạn số follower; không spin.
7. Đặt TTL khác nhau cho lock và value; value TTL phụ thuộc ngân sách độ mới.
8. Đo contention và kiểm thử pause/crash/failover.

**Không mở rộng khóa per-key thành một khóa bao mọi truy vấn** chỉ để làm code gọn hơn; nó có thể tạo bottleneck toàn cụm lớn hơn chi phí duplicate load ban đầu.

## 16. Khi công việc thực sự nhiều key: phối hợp theo shard có budget

Không phải mọi bài toán đều nên khóa per-key. Một tác vụ làm nóng danh mục 200.000 key có thể chia thành **32 shard logic**, mỗi shard là một đơn vị công việc có owner/checkpoint. Nhưng chỉ cho **4 shard active toàn cụm** để giữ DB QPS trong ngưỡng.

~~~text
dataset = popular-products
sourceVersion = 1843
shardCount = 32
shard(key) = stableHash(canonicalKey) mod 32

lock:warm:popular-products:v1843:s00
lock:warm:popular-products:v1843:s01
...
lock:warm:popular-products:v1843:s31
~~~

~~~mermaid
flowchart LR
    J["Một generation warm-up v1843"] --> Q["32 shard jobs"]
    Q --> A["Worker A: shard 00"]
    Q --> B["Worker B: shard 01"]
    Q --> C["Worker C: shard 02"]
    A --> R[("Redis staging")]
    B --> R
    C --> R
    R --> V["Verify từng shard"]
    V --> P["Publish khi đủ & đúng version"]
~~~

Một lock cho **toàn dataset** có thể khiến job kéo dài; một lock cho **từng key** có thể tạo hàng trăm nghìn lần acquire/release và overhead không cần thiết. **Shard-level lease** là điểm cân bằng nếu shard đủ độc lập để retry.

Các yêu cầu cần thiết:

- Tập shard và hàm hash ổn định trong cùng phiên bản job; không làm mất/trùng key khi đổi schema/worker.
- Mỗi shard có trạng thái `PENDING`, `RUNNING`, `DONE`, `FAILED`; checkpoint và retry idempotent.
- Không công bố cả generation khi mới có vài shard hoàn thành, trừ khi hợp đồng chấp nhận partial.
- Kiểm tra nguồn snapshot/version khi job kéo dài; staging theo generation để worker cũ không đè dữ liệu đang phục vụ.
- Giới hạn concurrency **toàn cụm** và QPS thực tế, không chỉ lock từng shard.
- Nếu tenant t7 lớn bất thường, có thể cần **nhiều shard cho riêng tenant đó** hoặc cân bằng bằng kích thước/tải dự kiến thay vì số key thuần túy.

Shard logic của job có thể phân bố khác Redis hash slots. **Không nên nhầm “32 shard công việc” với “32 Redis slots”**.

## 17. Redis hash tag có thể làm cả khóa lẫn dữ liệu cùng nóng

Nếu lock key và value key vô tình dùng **cùng hash tag quá rộng**:

~~~text
product:{tenant:t7}:1
product:{tenant:t7}:2
lock:refresh:{tenant:t7}:1
lock:refresh:{tenant:t7}:2
~~~

toàn bộ key này nằm cùng Redis hash slot. Những `GET/SET` sản phẩm và `SET NX` lock cùng tạo tải lên một slot/node. **Dù đã có per-product lock logic**, cách key hashing vẫn khiến mọi thao tác tập trung vật lý.

Không phải lúc nào cũng cần đặt lock và value trên cùng slot. Nếu giao thức khóa thao tác lock key riêng biệt, còn dữ liệu cache đọc/ghi bằng lệnh khác, hai key có thể ở những slot khác nhau. Nếu muốn **một Lua script atomically kiểm tra lock token rồi ghi value**, hai key cần collocate trong Redis Cluster; khi đó lựa chọn hash tag phải giữ nhóm liên quan nhỏ nhất có thể.

Ví dụ bố trí có chủ ý:

~~~text
product:{t7:product42}:value
lock:{t7:product42}:value
product:{t7:product43}:value
lock:{t7:product43}:value
~~~

Cặp key cùng sản phẩm được đặt cùng slot để có thể dùng thao tác hai key (nếu cần); sản phẩm 42 và 43 không bị **cố tình** ghim cùng slot bằng tag tenant rộng. Tuy vậy, hash slot của hai tag khác nhau vẫn **có thể trùng** do chỉ có 16.384 slot.

## 18. Thêm node, re-shard hoặc thêm Caffeine: chọn theo nguồn của bottleneck

Một số khuyến nghị nên đối chiếu với dữ liệu trước khi thay đổi:

| Dấu hiệu | Hướng khắc phục nên thử | Sai lầm thường gặp |
| --- | --- | --- |
| Nhiều key độc lập chờ cùng lock | Giảm lock granularity; single-flight theo key | Thêm Redis node dù lock logic vẫn toàn cục |
| Một tenant lớn có một hash tag chung | Bucket key theo entity; đánh giá multi-key atomicity | Di chuyển slot mà tưởng đã tách tenant |
| Một cache key có GET rất cao | Caffeine L1/near-cache, read replicas theo freshness | Tăng số slot mà vẫn giữ nguyên key |
| Một key có cập nhật cực nhiều | Tối ưu mô hình dữ liệu; bucket nếu semantics cho phép | Shard counter giữ bất biến tiền/quota mà không điều phối |
| Một master có nhiều slot bận, không có một hot slot | Redis reshard hoặc thêm capacity | Viết lại key scheme quá sớm |
| Job warm-up dồn một worker | Chia shard logic, coordinator và rate limit | Cho mọi worker cùng warm toàn dataset |
| Lock request nhiều hơn source load | Local coalescing, backoff/jitter và giới hạn waiter | Retry `SET NX` tức thì |
| p99 cao vì payload lớn | Giảm payload/serialization, batch phù hợp | Tăng số lock hoặc replica không liên quan |
| DB quá tải khi cache miss | Single-flight, TTL jitter, admission, bulkhead | Chỉ tăng Redis cluster size |

**Khả năng scale và tính đúng đắn luôn có trade-off.** Chia nhỏ key cho phép phân tán throughput nhưng có thể làm mất atomicity nhiều key. Collocate key giúp thực hiện một số thao tác nguyên tử, nhưng tăng khả năng hot slot. Quyết định phải dựa trên bất biến nghiệp vụ và giới hạn SLO.

## 19. Kiểm soát độ mới khi phân mảnh và di chuyển key

Thay đổi key scheme hoặc node không được làm đường đọc nhầm version/tenant:

1. **Version namespace** khi đổi key format, ví dụ `product:v2:...` sang `product:v3:...`, tránh reader cũ đọc schema mới không tương thích.
2. **Migration có bước**: canary, dual-read có phân biệt version hoặc backfill có kiểm soát; không đồng thời ghi trùng không có quy tắc chọn nguồn.
3. **Invalidation đầy đủ**: writer phải biết key cũ/mới, L1/L2 và các biểu diễn danh sách/tổng hợp liên quan tới dữ liệu vừa sửa.
4. **Stale loader**: request đọc giá trị trước commit và SET sau invalidation có thể làm dữ liệu cũ hồi sinh; lock theo slot không tự giải quyết.
5. **Source truth**: read replica trễ vẫn có thể cung cấp giá trị cũ khi cache miss; cần bảo đảm freshness theo nghiệp vụ.
6. **Distributed lease**: giữ đúng ownership và fencing khi công bố, ngay cả trong failover, không chỉ kiểm tra lock tại lúc bắt đầu.
7. **Không dùng cache cho quyết định quan trọng**: giá chốt, số dư, tồn kho giữ hàng, quyền thu hồi phải được kiểm tra/ghi tại nguồn có thẩm quyền.

Nếu chuyển key từ một slot sang nhiều slot, thao tác invalidation cũng có thể trở thành **fanout** nhiều key/node. Cần đo số message, retry, lag và điểm dữ liệu còn cũ chứ không chỉ đo GET throughput sau migration.

## 20. Quan sát đúng: contention và hotspot phải có metric riêng

Một hệ thống tốt cần nhìn thấy cả **mức tranh lock** lẫn **phân bố tải**, vì một vấn đề có thể che vấn đề kia:

| Nhóm | Metric và dấu hiệu | Câu hỏi |
| --- | --- | --- |
| Lock | Attempts/s, acquire success/failure, wait p95/p99 | Có nhiều follower chờ cùng khóa không? |
| Lease | TTL còn lại, expired-while-working, renew failures | Worker cũ có thể vẫn ghi sau mất quyền không? |
| Cache loading | Concurrent loads per key/group, source load amplification | Đã giảm nạp trùng thật chưa? |
| Redis topology | Slot ownership, master CPU, commands/s, network | Có node/slot quá tải trong khi node khác rảnh? |
| Hot key | Top key fingerprints/nhóm truy cập, value size | Một key hay nhiều key tạo tải? |
| Load skew | Max/avg QPS giữa node, theo loại lệnh | Mức lệch tải có giảm khi đổi partition không? |
| Bộ nhớ | Used memory, eviction, TTL expirations, large values | Dữ liệu có phân bố theo byte hợp lý không? |
| Độ trễ | Redis p95/p99, API end-to-end p95/p99 | Người dùng có thực sự nhanh hơn? |
| Độ mới | Source version, stale-read count, invalidation lag | Có đánh đổi sai tính đúng đắn lấy throughput không? |
| Job shard | Queue depth, active tasks, completed/failed per shard | Một shard logic có đang trở thành bottleneck? |
| Nguồn chuẩn | DB QPS, connection pool, timeout, p99 | Cache nóng có làm nguồn chịu tải xấu hơn? |

### Tránh tự tạo hotspot bằng hệ thống quan sát

Không ghi một metric label cho **mỗi Redis key** hay **mỗi user ID**. Cardinality rất lớn có thể làm monitoring quá tải. Dùng sampling, nhóm tenant/endpoint, băm ẩn danh key phù hợp và công cụ chẩn đoán tại Redis khi cần, có bảo vệ quyền truy cập log.

Nếu chỉ quan sát CPU Redis tổng cụm, một node bị quá tải có thể bị che bởi mức CPU trung bình rất thấp. Cần dashboard theo từng master/node và một báo cáo về load skew, không chỉ tỷ lệ slot đã phân bố.

## 21. Bài kiểm thử có kiểm soát: trước/sau khóa hạt nhỏ và tái phân mảnh

### Kịch bản A — Global lock khiến key độc lập chờ nhau

1. Tạo 100 key khác nhau, source loader mỗi key mất khoảng 30 ms trong fake repository.
2. Cho nhiều luồng đồng thời gọi API qua một global lock.
3. Đo số load/s, lock wait p99 và API p99.
4. Đổi sang atomic per-key loading ở cùng Caffeine instance.
5. Xác minh các key độc lập có thể tiến triển song song và source vẫn trong concurrency budget.

### Kịch bản B — Mười JVM cùng miss một key

1. Dùng Redis key đang trống; nhiều instance đồng thời gọi một hot key.
2. Với chỉ local single-flight, đo mỗi JVM có thể thực hiện một lần load nguồn.
3. Thử distributed per-key coordination có backoff.
4. Đo DB QPS **và** số `SET NX`/lock retries để chắc không chuyển bottleneck sang slot khóa.

### Kịch bản C — Lease hết hạn và stale write

1. A lấy lease, đọc v1 rồi tạm dừng lâu hơn TTL.
2. Nguồn commit v2; B lấy lease mới và ghi v2.
3. Thả A để nó thử ghi v1.
4. Xác minh token-safe release không xóa nhầm lock của B, và **fencing/conditional publish** chặn kết quả cũ nếu hợp đồng yêu cầu.

### Kịch bản D — Tenant hash tag tạo hot slot

1. Tạo nhiều key có cùng tag `{tenant:t7}`, và một tenant t7 có traffic lớn.
2. Dùng công cụ chẩn đoán đo slot ownership và master tải cao.
3. Phân bucket theo entity với key version mới, đảm bảo không phá các thao tác cần multi-key atomicity.
4. Đo commands/s/CPU/p99 từng node và stale-read trong giai đoạn migration.
5. Kiểm tra slot collisions và mapping bucket thực tế thay vì giả định đã phân đều.

### Kịch bản E — Một hot key cực lớn

1. Một key đơn lẻ nhận GET/s rất cao.
2. Thử Redis reshard slot chứa key: xác minh thao tác chỉ **di chuyển** tải, không chia key thành nhiều slot.
3. Thử L1 Caffeine cho read-mostly workload cùng TTL/invalidation phù hợp.
4. Đo Redis QPS, JVM heap/GC, độ cũ và API p99.

### Kịch bản F — Batch warm-up theo logical shard

1. Chạy job nạp 100.000 key với một global lock; đo thời gian READY.
2. Chia thành 32 shard logic nhưng giới hạn 4 active workers toàn cụm.
3. Cho một worker crash và một worker khác nhận shard sau lease.
4. Xác minh không publish dataset thiếu hoặc công bố đè generation mới.
5. So sánh source QPS peak và duration, kiểm tra bất kỳ shard nào trở thành điểm nóng.

Dùng barrier/latch, fake nguồn và hooks tại GET/SET/lock/publish để chủ động tạo race. **Không chỉ chạy nhiều request rồi hy vọng lỗi xuất hiện**.

## 22. Tình huống thiết kế tổng hợp: một tenant chiếm 75% traffic

Một cụm Redis Cluster có **4 master** và các dịch vụ Spring Boot dùng Caffeine L1. Dataset sản phẩm của tenant t7 được lưu bằng `product:{tenant:t7}:ID` vì đội kỹ thuật muốn tiện chạy lệnh nhóm theo tenant. Tenant t7 chiếm 75% tổng traffic và các request cập nhật cache đều dùng `lock:tenant:t7`.

Quan sát:

- Một master có CPU/p99 cao; các master khác rảnh.
- Hash tag `{tenant:t7}` đặt toàn bộ sản phẩm tenant vào cùng slot.
- Lock tenant-level khiến các request cập nhật **các ID khác nhau** vẫn phải xếp hàng.
- Khi deploy nhiều instance, mọi JVM còn cùng tranh lock và chạy nạp dữ liệu từ nguồn.
- Dữ liệu hiển thị trên vài JVM có độ cũ khác nhau vì invalidation L1 chưa đầy đủ.

Một phương án cải thiện theo tầng:

1. **Tách nguyên nhân:** đo lock wait, commands/s theo node, hot key và source load. Không mặc định chỉ thêm Redis node.
2. **Thu hẹp lock:** các lượt làm mới từng sản phẩm dùng per-key single-flight/local atomic loader; chỉ dùng dataset/shard lock cho tác vụ nhóm thật sự.
3. **Tái thiết kế hash tag:** bỏ tag theo toàn tenant cho những key không cần cùng slot; có thể bucket theo product ID, đồng thời rà soát lệnh multi-key/Lua.
4. **Giữ bất biến:** thao tác yêu cầu nhiều key atomic phải được tổ chức thành một nhóm nhỏ, hoặc đưa vào nguồn chuẩn với transaction thích hợp.
5. **Bảo vệ hot key:** dùng Caffeine L1 cho product đọc nhiều và cập nhật ít, định nghĩa TTL/invalidation rõ.
6. **Điều phối warming:** shard job ổn định với lease, rate limiter và generation; không để mỗi JVM nạp toàn tenant.
7. **Rollout an toàn:** versioned key, canary, quan sát old/new namespaces và cleanup theo TTL.
8. **Đánh giá sau triển khai:** so Redis master skew, p95/p99, lock attempts, DB QPS, eviction và stale-read rate.

Nếu hot traffic thực ra chỉ dồn vào **một product ID**, việc chia 16 bucket theo entity sẽ không chia tải của product đó. Cần near-cache, read replicas có bảo đảm phù hợp hoặc thay đổi luồng đọc, thay vì chỉ tăng số bucket.

## 23. Checklist quyết định và hợp đồng vận hành

Một cấu hình minh họa ở mức thiết kế, **không phải YAML chạy trực tiếp trong Spring/Redis**:

~~~yaml
service: DATA_CACHING
topology:
  primaryCache: redis-cluster
  localCache: caffeine-per-jvm
  redisHashSlots: 16384
keyPolicy:
  dimensions: [schemaVersion, tenantId, entityId]
  hashTag: smallest-required-atomic-group
  hotTenant: bucket-by-entity-when-cross-key-atomicity-not-required
lockPolicy:
  cacheLoad: local-single-flight-first
  distributed: per-key-only-when-measured-necessary
  batchWarmup: per-logical-shard-lease
  leaseToken: unique-per-acquire
  release: atomic-compare-token-delete
  staleWriter: fenced-at-publish-when-required
  followerBehavior: bounded-backoff-and-reread
loadControl:
  sourceQpsBudget: explicit
  maxActiveWarmupShards: bounded
  lockRetryRate: bounded
consistency:
  authority: source-service
  invalidate: after-commit-with-cross-instance-policy
  criticalDecisions: authoritative-command
migration:
  keySchema: versioned
  rollout: canary-then-gradual
  oldNamespace: ttl-and-cleanup
observe:
  - lock-wait-p99
  - lease-expiration
  - per-node-qps-cpu-latency
  - hot-key-and-hot-slot-samples
  - source-load-amplification
  - api-p99
  - stale-read-rate
~~~

Trước khi triển khai, trả lời được:

1. **Critical section nào thật sự cần độc quyền?** Một key, một nhóm key hay cả dataset?
2. **Có khóa nào đang chặn các key độc lập?** Đo wait p99 và số request thực sự phải chờ.
3. **Điểm nóng ở key, slot, node hay logical worker shard?** Có metric theo cấp đúng không?
4. **Hash tag có đang ghim cả tenant vào một slot?** Những lệnh nào thực sự cần collocate?
5. **Có vi phạm multi-key atomicity nếu chia key không?** Đã xác định điểm giữ bất biến chưa?
6. **Distributed lease hết hạn thì sao?** Có token-safe release, fencing và fallback?
7. **Có giảm được nạp trùng mà không tăng lock retries quá mức?** Đã đo hai mặt chưa?
8. **Thêm node hoặc reshard có giải quyết đúng nút thắt không?** Hot slot/key có còn nguyên không?
9. **TTL, invalidation, L1 và replica có thể trả dữ liệu cũ bao lâu?** Có đúng ngân sách độ mới không?
10. **Thử nghiệm có điều kiện lỗi chưa?** Pause, timeout, failover, key migration và rollout?

## 24. Câu hỏi tự kiểm tra

1. Vì sao một `synchronized` bọc toàn bộ `get → DB → put` có thể làm p99 cao dù mọi key độc lập?
2. Đối với cache loader một key trong một JVM, API Caffeine nào giúp tránh nạp trùng tốt hơn global mutex?
3. Vì sao `@Cacheable(sync = true)` không tự giải quyết phối hợp giữa nhiều JVM?
4. Redis Cluster có bao nhiêu hash slots? Điều gì quyết định slot của key có hash tag?
5. Tại sao `product:{tenant:t7}:1` và `product:{tenant:t7}:2` bị ghim cùng slot?
6. Thêm master có chia một hot key hoặc một hot slot thành nhiều chỗ ghi không?
7. Điều gì xảy ra với tính atomic multi-key nếu tách các key trước đây cùng slot sang nhiều bucket?
8. Khi 1.000 request cùng tranh một lock key, cách polling nào có thể làm hotspot tệ hơn?
9. Vì sao random owner token dùng release lock không tự bảo đảm chống stale writer?
10. Khi nào counter có thể chia bucket, và khi nào không thể vì bất biến nghiệp vụ?
11. Skew factor max/avg theo GET/s có giới hạn gì khi payload/lệnh khác nhau?
12. Những metric nào cần cùng theo dõi để phân biệt lock contention với hot Redis node?

## 25. Kết luận: phân phối đúng tải và khóa đúng phạm vi

**Khóa càng rộng càng dễ tuần tự hóa công việc độc lập; phân mảnh càng lệch càng dễ để một node quá tải trong khi phần còn lại rảnh.** Hai hiện tượng có quan hệ nhưng phải được chẩn đoán riêng bằng lock wait, source load, hot key, hash slot, node CPU và request p99.

Trong **DATA_CACHING**, hãy dùng Caffeine atomic loading cho tranh chấp theo key trong JVM, Redis lock/lease theo phạm vi công việc nhỏ nhất đủ bảo vệ, và phân bố Redis Cluster dựa trên request/byte/CPU chứ không chỉ số key. Hash tag là công cụ collocation hữu ích cho một số thao tác nhiều key, nhưng cũng có thể ghim cả tenant vào một slot; Redis reshard không biến một hot key thành nhiều key tự động.

Cuối cùng, **đồng bộ tải không thay thế tính đúng đắn**: khi lock mất hạn, worker cũ vẫn có thể ghi; khi key được phân tán, atomicity nhiều key có thể mất; khi L1/replica chậm, cache vẫn có thể trả bản cũ. Cần fencing, kiểm soát phiên bản, invalidation và nguồn có thẩm quyền đúng nơi. Thiết kế tốt là thiết kế **tăng concurrency có kiểm soát, phân bố tải thật sự, giữ bất biến và chứng minh hiệu quả bằng kiểm thử cùng số liệu vận hành**.
