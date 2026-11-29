# Các chính sách noeviction, allkeys và volatile trong quản lý bộ nhớ Redis

Redis lưu phần lớn dataset đang được sử dụng trong **RAM**. Vì vậy, khi dữ liệu, metadata và các thành phần runtime tăng đến gần giới hạn bộ nhớ, hệ thống phải quyết định: **tiếp tục giữ mọi key và từ chối những thao tác cần thêm bộ nhớ**, hay **chủ động loại bỏ một số key** để dành chỗ cho dữ liệu mới? Redis cung cấp các **chính sách thu hồi key (*eviction policies*)** để trả lời câu hỏi này.

Ba nhóm tư duy quan trọng nhất là:

- **`noeviction`:** không tự đuổi key để tạo chỗ theo cơ chế `maxmemory`; khi thiếu bộ nhớ, một số thao tác ghi có thể trả lỗi OOM.
- **`allkeys-*`:** cho phép chọn **mọi key** làm ứng viên thu hồi, bất kể key có thời hạn TTL hay không.
- **`volatile-*`:** chỉ cho phép chọn **những key có expiration/TTL được thiết lập** làm ứng viên thu hồi; key không TTL không thuộc tập ứng viên của chính sách này.

Sau khi chọn **phạm vi ứng viên**, Redis còn phải chọn **thuật toán**: LRU, LFU, random hoặc ưu tiên TTL gần nhất. Chọn sai chính sách có thể khiến cache miss tăng đột ngột, dữ liệu quan trọng bị mất, hoặc ứng dụng Java gặp hàng loạt lỗi `OOM command not allowed when used memory > 'maxmemory'` dù Redis vẫn còn nhiều key.

Bài thuộc chương **Bộ nhớ và thu hồi** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Nội dung liên hệ Redis String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication/Cluster, Java client và chẩn đoán hiệu năng. Các ví dụ cấu hình thay đổi bộ nhớ chỉ dành cho **Redis lab riêng**, không áp dụng trực tiếp lên production.

**Mục tiêu học tập:**

1. Giải thích `maxmemory`, dataset memory, RSS và giới hạn RAM thực của container/host khác nhau thế nào.
2. Kể tên và so sánh đầy đủ **8 chính sách eviction**: `noeviction`, ba chính sách `allkeys-*` và bốn chính sách `volatile-*`.
3. Hiểu LRU/LFU của Redis là **thuật toán xấp xỉ**, random là chọn ngẫu nhiên, còn `volatile-ttl` ưu tiên key có thời hạn hết sớm trong tập ứng viên.
4. Phân biệt **expiration** tự nhiên khi TTL tới hạn với **eviction** vì áp lực bộ nhớ.
5. Dự đoán lỗi OOM khi `noeviction` hoặc `volatile-*` không có key phù hợp để thu hồi.
6. Chọn chính sách theo cache thuần túy, cache pha dữ liệu quan trọng, session, lock và Streams; không dựa vào một câu khẩu hiệu duy nhất.
7. Đọc `INFO memory`, `INFO stats`, `MEMORY USAGE`; đo hiệu quả cache và viết Java xử lý thiếu bộ nhớ an toàn.

## 1. Redis dùng bộ nhớ cho những thành phần nào?

Redis thường được mô tả là database in-memory, nhưng **bộ nhớ Redis tiêu thụ không chỉ có payload của các String/Hash**. Một tiến trình Redis cần RAM cho:

1. Dữ liệu và cấu trúc lưu key/value, object header, metadata TTL và các cấu trúc index.
2. Bộ nhớ phục vụ execution của lệnh, Lua/Functions hoặc cấu trúc trung gian.
3. Input/output buffers của client, kết nối Pub/Sub và những reply đang chờ gửi.
4. Replication backlog/buffer và dữ liệu cần đồng bộ tới replicas.
5. Bộ nhớ allocator quản lý, fragmentation và một số cache nội bộ.
6. Copy-on-write pages khi fork tạo RDB snapshot hoặc AOF rewrite.
7. Module, index và cấu trúc phụ trợ của bản phân phối Redis đang sử dụng.

```mermaid
flowchart TD
    RAM["RAM/cgroup/host memory"] --> PROC["Redis process"]
    PROC --> DS["Dataset: keys, values, TTL"]
    PROC --> BUF["Client + replication buffers"]
    PROC --> AL["Allocator fragmentation/overhead"]
    PROC --> BG["Fork copy-on-write khi persistence"]
    PROC --> EXT["Modules/index khác nếu có"]
    DS --> E["Eviction policy điều chỉnh một phần dataset"]
    BUF -.-> N["Không phải mọi byte đều được tính như key để eviction"]
```

**Hệ quả:** đặt `maxmemory 2gb` **không có nghĩa** Redis process sẽ không bao giờ dùng hơn 2 GB RSS và không bị OOM killer. Phải dành khoảng trống cho buffer, fragmentation, OS và workload persistence.

### 1.1. Payload bằng 1 KB không có nghĩa key chiếm đúng 1 KB

```redis
SET cache:product:42 "hello"
```

Redis còn phải lưu tên key, metadata, cấu trúc hash table và overhead của allocator. Với hàng triệu key rất nhỏ, **overhead mỗi key** có thể là tỷ trọng đáng kể trong RAM.

Đo bộ nhớ thực:

```bash
redis-cli MEMORY USAGE cache:product:42
```

Kết quả là ước lượng mức bộ nhớ Redis dùng cho key ở điều kiện hiện tại, **không phải kích thước serialized JSON** và không phải phép đo tổng RSS tăng đúng từng byte.

## 2. maxmemory là gì?

`maxmemory` là cấu hình ngưỡng **memory accounting** để Redis quyết định khi nào phải thực hiện eviction hoặc từ chối một số command gây dùng thêm bộ nhớ.

Ví dụ:

```conf
maxmemory 512mb
maxmemory-policy allkeys-lru
```

Nếu không có giới hạn `maxmemory` hữu hạn thích hợp, Redis có thể tiếp tục tăng lượng RAM dataset đến khi gặp giới hạn của host, container hoặc hệ điều hành. `maxmemory 0` trong những hệ Redis 64-bit thông thường biểu thị **không đặt giới hạn Redis bằng tham số này**; không có nghĩa máy có RAM vô hạn.

### 2.1. maxmemory không phải ranh giới RSS cứng

Các khái niệm cần phân biệt:

| Khái niệm | Câu hỏi nó trả lời | Điều không nên suy |
| --- | --- | --- |
| `maxmemory` | Redis được cấu hình ngưỡng điều khiển dataset/eviction bao nhiêu? | Toàn tiến trình không bao giờ vượt ngưỡng |
| `used_memory` | Redis đang hạch toán bao nhiêu bộ nhớ được allocator cấp? | Bằng đúng RSS của OS |
| `used_memory_rss` | OS báo tiến trình Redis đang có bao nhiêu RSS? | Mọi RSS là key có thể thu hồi |
| `used_memory_dataset` | Bao nhiêu phần dùng cho dataset theo thống kê Redis? | Bằng tổng byte payload |
| `mem_not_counted_for_evict` | Bộ nhớ nội bộ không tham gia trực tiếp so sánh eviction theo cách Redis báo | Toàn bộ số đó đều có thể bị bỏ qua khi tính capacity |
| Cgroup/container memory limit | Giới hạn RSS/bộ nhớ được hệ vận hành áp dụng | Redis sẽ chủ động xử lý mọi đợt vượt limit |

Giá trị và sự có mặt của từng field phụ thuộc phiên bản Redis, allocator và bản phân phối.

### 2.2. Vì sao vẫn cần headroom?

Ví dụ **giả định** container có 1 GiB giới hạn bộ nhớ. Nếu đặt `maxmemory 1024mb`, quá trình tạo RDB hoặc nhận reply lớn có thể khiến RSS vượt giới hạn container dù eviction đã hoạt động.

Một kế hoạch capacity hợp lý phải đo workload thật, ước tính overhead, replication, persistence và đặt `maxmemory` **thấp hơn giới hạn bộ nhớ tổng** với khoảng an toàn phù hợp. Không có một tỷ lệ headroom cố định đúng cho mọi hệ thống.

## 3. Hai cơ chế dễ nhầm: expiration và eviction

**Expiration** là việc Redis xem một key đã hết hạn theo thời gian đã cấu hình (TTL). **Eviction** là việc Redis chủ động loại một key để giảm memory usage khi chính sách `maxmemory` yêu cầu.

```text
SET session:42 data EX 60
                 |
                 +--> TTL hết hạn -> expiration
                 |
                 +--> maxmemory pressure + policy chọn key -> eviction
```

Một key có TTL 60 giây **có thể bị evict ở giây thứ 5**, nếu policy cho phép và áp lực bộ nhớ xuất hiện. TTL là **giới hạn thời gian sống tối đa theo cấu hình**, không phải cam kết dữ liệu sẽ luôn tồn tại đủ 60 giây.

Ngược lại, key không TTL vẫn có thể bị evict khi Redis dùng chính sách `allkeys-*`.

### 3.1. Đọc TTL đúng cách

```bash
redis-cli SET lab:mem:004:temp value EX 120
redis-cli TTL lab:mem:004:temp
redis-cli TTL lab:mem:004:missing
redis-cli PTTL lab:mem:004:temp
```

`TTL` thường trả:

- Một số giây không âm: thời gian còn lại, với cách làm tròn theo đơn vị.
- `-1`: key có tồn tại nhưng **không có expiration**.
- `-2`: key **không tồn tại**.

`PTTL` cung cấp thời gian theo mili giây. **Không xem TTL=-2 là bằng chứng key đã bị evict**: key có thể chưa từng được tạo, đã `DEL` hoặc hết hạn tự nhiên.

### 3.2. Bảng so sánh

| Tiêu chí | Expiration | Eviction |
| --- | --- | --- |
| Tác nhân | Thời hạn key đã tới | Áp lực bộ nhớ và policy |
| Có cần `maxmemory`? | Không | Thường gắn với ngưỡng này |
| Có thể xóa key không TTL? | Không, trừ thao tác khác | **Có** với `allkeys-*` |
| Key có TTL nhưng chưa hết hạn vẫn bị mất? | Chưa theo expiration | **Có thể** bị eviction |
| Counter đáng theo dõi | `expired_keys` | `evicted_keys` |
| Ý nghĩa sản phẩm | Hết vòng đời theo thời gian | Mất giá trị cache/dataset vì memory pressure |

## 4. Tổng quan đầy đủ tám chính sách maxmemory-policy

Redis hỗ trợ các chính sách phổ biến sau:

| Chính sách | Tập key ứng viên | Cách chọn | Khi không có đủ key để thu hồi |
| --- | --- | --- | --- |
| `noeviction` | **Không chọn key** để eviction | Từ chối một số ghi khi vượt ngưỡng | Có thể trả OOM |
| `allkeys-lru` | Mọi key | Gần giống Least Recently Used | Có thể OOM nếu không giải phóng đủ |
| `allkeys-lfu` | Mọi key | Gần giống Least Frequently Used | Có thể OOM nếu không giải phóng đủ |
| `allkeys-random` | Mọi key | Chọn ngẫu nhiên | Có thể OOM nếu không giải phóng đủ |
| `volatile-lru` | Chỉ key **có TTL** | Xấp xỉ LRU | Có thể OOM nếu thiếu eligible keys |
| `volatile-lfu` | Chỉ key **có TTL** | Xấp xỉ LFU | Có thể OOM nếu thiếu eligible keys |
| `volatile-random` | Chỉ key **có TTL** | Chọn ngẫu nhiên | Có thể OOM nếu thiếu eligible keys |
| `volatile-ttl` | Chỉ key **có TTL** | Ưu tiên key có TTL còn lại ngắn hơn trong ứng viên được xem xét | Có thể OOM nếu thiếu eligible keys |

**Có 8 chính sách**, không phải 9: Redis không có chính sách tiêu chuẩn tên `allkeys-ttl`.

### 4.1. Hai câu hỏi để phân loại nhanh

1. **Redis có được xóa key không TTL không?**
   - `allkeys-*`: có.
   - `volatile-*`: không, chỉ những key có expiration đủ điều kiện.
   - `noeviction`: không chọn key để eviction.
2. **Trong tập được phép xóa, thuật toán chọn key nào?**
   - `lru`: gần đây ít được truy cập.
   - `lfu`: tần suất truy cập ước lượng thấp.
   - `random`: ngẫu nhiên.
   - `ttl`: thời hạn còn lại ngắn hơn, **chỉ có với volatile-ttl**.

```mermaid
flowchart TD
    M["Memory pressure vượt ngưỡng eviction"] --> P{"maxmemory-policy"}
    P -->|"noeviction"| E["Không chọn victim; write cần memory có thể OOM"]
    P -->|"allkeys-*"| A["Ứng viên: mọi key"]
    P -->|"volatile-*"| V["Ứng viên: key có expiration"]
    A --> SEL["Chọn bằng LRU/LFU/random"]
    V --> Q{"Có eligible keys?"}
    Q -->|"Có"| VS["Chọn bằng LRU/LFU/random/TTL"]
    Q -->|"Không"| O["Có thể trả OOM"]
    SEL --> DEL["Evict key đủ điều kiện"]
    VS --> DEL
    DEL --> RET["Thử đáp ứng yêu cầu memory; có thể cần thêm eviction"]
```

## 5. noeviction: ưu tiên giữ key, chấp nhận lỗi ghi

```conf
maxmemory 512mb
maxmemory-policy noeviction
```

Khi `maxmemory` bị vượt theo cơ chế hạch toán của Redis, `noeviction` **không tự chọn key để xóa nhằm tạo chỗ**. Những lệnh cần thêm bộ nhớ mà Redis đánh dấu có rủi ro OOM có thể bị từ chối, chẳng hạn:

```text
OOM command not allowed when used memory > 'maxmemory'.
```

### 5.1. noeviction không đồng nghĩa mọi lệnh đều bị chặn

Trong tình huống memory pressure:

- `GET` một key đang tồn tại thường vẫn có thể thực hiện.
- `DEL` key có thể giải phóng bộ nhớ.
- `EXPIRE` hoặc expiration tự nhiên vẫn có thể làm key biến mất theo thời gian.
- Một số thao tác thay đổi không làm tăng bộ nhớ có thể tiếp tục được xử lý, phụ thuộc Redis command và trạng thái thực tế.
- Những lệnh ghi có khả năng cần thêm memory có thể nhận OOM.

Không viết test theo giả định **tất cả** lệnh ghi đều thất bại ngay khi `used_memory > maxmemory`. Cơ chế kiểm tra memory, loại command và mức overhead thực tế đều quan trọng.

### 5.2. Khi nào nên dùng?

`noeviction` thường phù hợp hơn `allkeys-*` khi Redis giữ **state không thể tự ý đánh mất**, ví dụ bộ đếm nghiệp vụ, một số key điều phối hoặc dữ liệu có yêu cầu không được Redis tự xóa chỉ vì thiếu RAM.

Tuy nhiên nó **không biến Redis thành durable database tuyệt đối**: crash, persistence hỏng, replication lag hoặc thao tác `DEL` vẫn có thể làm mất dữ liệu. Và hệ thống phải có kế hoạch xử lý **lỗi ghi** cùng cảnh báo capacity.

### 5.3. Ứng dụng gặp OOM nên làm gì?

1. Ghi nhận **Redis command error** chính xác, khác với timeout mạng.
2. Không retry vô hạn cùng một lệnh khi không có thay đổi về bộ nhớ.
3. Giảm/tạm ngừng tạo dữ liệu không cần thiết, kiểm tra memory/traffic.
4. Với dữ liệu quan trọng, báo trạng thái ghi thất bại rõ ràng hoặc áp dụng chính sách fail-closed.
5. Cân nhắc tăng RAM/scale/giảm dataset hoặc thiết kế lại TTL sau khi kiểm chứng.

**Không** tự đổi policy của production sang `allkeys-lru` để “sửa OOM” khi trong dataset có state quan trọng không được xóa.

## 6. allkeys: mọi key đều có thể là victim

Nhóm `allkeys-*` phù hợp nhất khi Redis được xem là một **cache có thể xây dựng lại** từ database/API/source of truth khác.

Ví dụ:

```redis
SET cache:product:42 "v1"
SET cache:product:43 "v1" EX 600
```

Với `allkeys-lru`, `allkeys-lfu` hoặc `allkeys-random`, **cả hai key đều có thể bị thu hồi**. Key đầu không TTL **không được bảo vệ**.

### 6.1. allkeys-lru

```conf
maxmemory-policy allkeys-lru
```

Ý tưởng: những key **ít được truy cập gần đây** dễ bị chọn hơn những key thường được đọc gần đây. Phù hợp với workload có **tính cục bộ theo thời gian** (*temporal locality*): người dùng thường lặp lại truy vấn một nhóm sản phẩm hoặc session đang hoạt động.

Redis sử dụng **xấp xỉ LRU dựa trên sampling/metadata**, không quản lý một danh sách LRU chính xác cho tất cả key theo mô hình sách giáo khoa. Vì vậy có thể có key vừa truy cập vẫn bị evict trong điều kiện lấy mẫu và thay đổi tải.

### 6.2. allkeys-lfu

```conf
maxmemory-policy allkeys-lfu
```

Ý tưởng: những key có **tần suất truy cập ước lượng thấp** dễ bị thu hồi hơn key được sử dụng thường xuyên.

Phù hợp với một số workload có **hot set ổn định**, ví dụ các cấu hình, catalog, danh mục sản phẩm được truy cập liên tục. LFU của Redis cũng **là xấp xỉ**, với bộ đếm theo cách mã hóa và decay chứ không phải đếm chính xác từng lần GET từ ngày đầu tiên.

### 6.3. allkeys-random

```conf
maxmemory-policy allkeys-random
```

Redis chọn victim tương đối ngẫu nhiên trong tập toàn bộ key. Nó không cố bảo vệ key có hit rate cao. Policy này có thể phù hợp nếu truy cập key gần như đồng đều, hoặc làm baseline benchmark, nhưng với workload có hot keys rõ rệt, LRU/LFU thường đáng đánh giá hơn.

### 6.4. "allkeys" không có nghĩa lúc nào cũng evict thành công

Nếu chỉ còn rất ít key nhưng mỗi lệnh cố tạo một object cực lớn, hoặc bộ nhớ đang bị chi phối bởi buffer/overhead không thể giảm đủ qua eviction, Redis **vẫn có thể thất bại hoặc trả lỗi OOM**. Không xem allkeys như bảo đảm tuyệt đối rằng mọi write được chấp nhận.

## 7. volatile: chỉ key có TTL mới nằm trong tập ứng viên

Nhóm `volatile-*` thu hồi **những key đã đặt expiration**. Từ “volatile” ở đây **không** nói về String có kiểu volatile, không nói về dữ liệu chưa fsync, và không phải một Redis data type riêng.

Ví dụ:

```redis
SET orders:processed:count 9421
SET cache:search:popular "..." EX 120
SET cache:product:42 "..." EX 600
```

Nếu policy là `volatile-lru`, hai key `cache:*` có TTL có thể bị evict khi áp lực bộ nhớ xuất hiện; key `orders:processed:count` **không TTL** không thuộc nhóm ứng viên eviction.

**Điều kiện thực sự là metadata expiration**, không phải tên key bắt đầu bằng `cache:`. Một key `cache:*` không TTL sẽ **không được chọn** bởi `volatile-*`; ngược lại key `orders:*` vô tình có TTL **có thể bị chọn**.

### 7.1. volatile-lru

```conf
maxmemory-policy volatile-lru
```

Trong các key có TTL, Redis ưu tiên các key tương đối **ít được truy cập gần đây** theo xấp xỉ LRU.

### 7.2. volatile-lfu

```conf
maxmemory-policy volatile-lfu
```

Trong các key có TTL, Redis ưu tiên key có **tần suất sử dụng ước lượng thấp**. Một key không TTL có hit rate rất thấp vẫn không thuộc tập ứng viên.

### 7.3. volatile-random

```conf
maxmemory-policy volatile-random
```

Chọn ngẫu nhiên trong nhóm key có expiration; không xem xét mức độ phổ biến của key theo thuật toán LRU/LFU.

### 7.4. volatile-ttl

```conf
maxmemory-policy volatile-ttl
```

Ưu tiên những key có **thời gian còn lại trước expiration ngắn hơn** trong tập key có TTL. Redis sử dụng cơ chế chọn ứng viên của mình, không hứa sẽ luôn chọn **key có PTTL nhỏ nhất toàn database** ở mọi lần eviction.

**Điểm quan trọng:** volatile-ttl không đơn giản là expiration chủ động. Key có TTL còn 30 giây có thể bị evict ngay vì memory pressure, dù chưa tới deadline.

## 8. Bẫy lớn của volatile-*: không còn key có TTL

Giả sử Redis có:

```text
permanent:inventory = 100 MB, không TTL
permanent:ranking   = 300 MB, không TTL
cache:temp           =  20 MB, TTL 600 giây
maxmemory            = 350 MB
policy               = volatile-lru
```

Khi memory pressure xảy ra, Redis có thể evict `cache:temp` để giải phóng khoảng 20 MB. Nhưng nếu **các key không TTL đã chiếm quá mức cho phép**, thì dù toàn bộ key TTL bị xóa, Redis vẫn không có thêm ứng viên để giải phóng đủ bộ nhớ. Khi đó một lệnh cần bộ nhớ mới **có thể nhận lỗi OOM**.

```mermaid
flowchart TD
    A["Memory pressure"] --> B{"Policy volatile-*"}
    B --> C{"Có key với expiration?"}
    C -->|"Có"| D["Chọn victim theo LRU/LFU/random/TTL"]
    D --> E["Evict rồi kiểm tra còn thiếu memory?"]
    E -->|"Có"| C
    E -->|"Không"| F["Tiếp tục lệnh theo ngữ nghĩa Redis"]
    C -->|"Không"| G["Không còn candidate; write có thể OOM"]
```

**Vì vậy volatile-* không bảo đảm mọi key quan trọng đều ghi thành công**. Nó đổi lấy việc bảo vệ các key không TTL khỏi **maxmemory eviction**, nhưng chấp nhận khả năng từ chối ghi khi RAM không đủ.

### 8.1. volatile không phải giải pháp miễn phí cho dữ liệu pha trộn

Chọn volatile khi:

1. Key có thể tự mất sớm **đều được đặt TTL** đúng cách.
2. Key không TTL thực sự cần được bảo vệ khỏi eviction.
3. Có giới hạn dung lượng và kế hoạch capacity cho phần dữ liệu không TTL.
4. Ứng dụng đã chuẩn bị cho OOM khi không còn eligible keys.

Nếu một team chỉ quên đặt TTL cho một phần key cache, chúng sẽ trở thành **không đủ điều kiện eviction** trong nhóm volatile và có thể chiếm bộ nhớ lâu dài.

## 9. Ví dụ thời gian sống và chính sách: cùng key, hai điều kiện

Tạo các key:

```redis
SET lab:mem:004:a valueA
SET lab:mem:004:b valueB EX 600
SET lab:mem:004:c valueC EX 60
```

| Chính sách | Key a không TTL | Key b TTL 600 | Key c TTL 60 |
| --- | --- | --- | --- |
| `noeviction` | Không evict | Không evict | Không evict, nhưng vẫn có thể **expire** |
| `allkeys-lru` | Ứng viên | Ứng viên | Ứng viên |
| `allkeys-lfu` | Ứng viên | Ứng viên | Ứng viên |
| `allkeys-random` | Ứng viên | Ứng viên | Ứng viên |
| `volatile-lru` | Không là ứng viên | Ứng viên | Ứng viên |
| `volatile-lfu` | Không là ứng viên | Ứng viên | Ứng viên |
| `volatile-random` | Không là ứng viên | Ứng viên | Ứng viên |
| `volatile-ttl` | Không là ứng viên | Ứng viên | Thường được ưu tiên nếu xét cùng tập mẫu |

**Đây là bảng eligible candidates**, không phải tiên đoán key nào **chắc chắn bị xóa đầu tiên**. Kết quả phụ thuộc kích thước key, trạng thái usage, thời điểm TTL, số key và sampling.

### 9.1. TTL bị xóa thì chuyện gì xảy ra?

```redis
PERSIST lab:mem:004:b
TTL lab:mem:004:b
```

Nếu `PERSIST` thành công, key b không còn expiration. Dưới `volatile-*`, b **không còn là ứng viên eviction**. Dưới `allkeys-*`, b vẫn là ứng viên.

### 9.2. TTL được thêm muộn

```redis
EXPIRE lab:mem:004:a 300
```

Sau khi expiration được đặt thành công, key a trở thành **eligible** cho `volatile-*`. Không có metadata “đã tạo theo quy tắc cache” nào khác tự bảo vệ key này.

## 10. LRU: gần nhất được dùng không đồng nghĩa sống mãi

**Least Recently Used** là ý tưởng rằng dữ liệu mới được truy cập gần đây thường có xác suất được truy cập lại cao. Redis không cần duy trì một linked list LRU chính xác chứa toàn bộ key. Nó dùng metadata và **sampling** để tạo hành vi gần với LRU, tiết kiệm RAM/CPU.

```text
Key A: lâu không truy cập
Key B: vừa GET
Key C: vừa GET
maxmemory pressure

LRU lý tưởng: chọn A
Redis xấp xỉ: thường ưu tiên A, nhưng không có cam kết tuyệt đối
```

### 10.1. LRU phù hợp với workload nào?

- Một tập sản phẩm hoặc trang tin được đọc nhiều trong một khoảng gần đây.
- Cache query theo phiên tìm kiếm mà nhu cầu thay đổi nhanh.
- Các đối tượng đang active được truy cập liên tục, trong khi đối tượng cũ ít được đọc.

LRU có thể chịu ảnh hưởng **scan một lần qua nhiều key**: các object chỉ vừa được đọc một lần vẫn được xem là “gần đây”, có thể đẩy các object vốn hữu ích ra khỏi cache.

### 10.2. maxmemory-samples

```bash
redis-cli CONFIG GET maxmemory-samples
```

`maxmemory-samples` điều chỉnh số lượng mẫu Redis xem xét khi chọn victim trong những chính sách sử dụng sampling. Số mẫu cao hơn thường giúp lựa chọn sát với mục tiêu thuật toán hơn, nhưng có thể tăng CPU/latency. Đây là tham số phải **benchmark** với workload; không có con số tối ưu phổ quát.

### 10.3. OBJECT IDLETIME

Trong cấu hình LRU phù hợp, `OBJECT IDLETIME key` có thể hỗ trợ kiểm tra metadata thời gian key không được truy cập. Không phải mọi policy/mode đều có metadata tương tự; khi dùng LFU, Redis có thể không hỗ trợ `OBJECT IDLETIME` theo cùng cách.

```bash
redis-cli OBJECT IDLETIME cache:product:42
```

Không coi nó là một công cụ đo lịch sử truy cập tuyệt đối hoặc thử trên mọi key production mỗi giây.

## 11. LFU: tần suất sử dụng với decay

**Least Frequently Used** ưu tiên giữ lại những key được dùng thường xuyên trong một khoảng thời gian. Redis triển khai **bộ đếm truy cập dạng xấp xỉ** và cơ chế giảm độ quan trọng của các lần truy cập cũ (**decay**).

```text
Key A: 10.000 lượt truy cập rải đều
Key B: 1 lượt truy cập
Key C: từng rất hot một tháng trước, gần đây ít được dùng

LFU có decay nhằm tránh C được bảo vệ mãi chỉ nhờ lịch sử cũ
```

### 11.1. Hai cấu hình liên quan

```text
lfu-log-factor
lfu-decay-time
```

- `lfu-log-factor` ảnh hưởng tốc độ bộ đếm tần suất tăng theo cơ chế xác suất.
- `lfu-decay-time` điều chỉnh tốc độ suy giảm metadata tần suất theo thời gian, với đơn vị/giá trị cụ thể theo Redis.

Đọc cấu hình:

```bash
redis-cli CONFIG GET lfu-log-factor
redis-cli CONFIG GET lfu-decay-time
```

Không mặc định thay hai tham số khi chỉ vừa thấy cache hit thấp một buổi. Cần biết **phân bố tần suất truy cập**, thay đổi traffic theo mùa và cách metadata LFU được cập nhật trên phiên bản Redis.

### 11.2. OBJECT FREQ

```bash
redis-cli OBJECT FREQ cache:product:42
```

Trong chế độ LFU, lệnh có thể hiển thị **counter tần suất đã mã hóa/ước lượng**. Đây **không phải số request GET chính xác** từ lúc key được tạo. Khi policy không dùng LFU, lệnh có thể không cung cấp kết quả theo ngữ nghĩa đó.

### 11.3. Khi nào LFU đáng thử hơn LRU?

LFU thường đáng benchmark nếu:

- Có tập key rất hot, mức phổ biến tương đối ổn định.
- Workload có các lượt scan làm nhiều key mới được đọc một lần.
- Các key thường xuyên được truy cập cần giữ lâu ngay cả khi tạm ít request.

Tuy nhiên hot set thay đổi cực nhanh có thể làm LRU phản ứng nhanh hơn. Chọn bằng số đo **hit ratio, latency, evictions và chi phí compute lại**, không bằng nhãn “LFU thông minh hơn LRU”.

## 12. volatile-ttl: gần hết hạn không đồng nghĩa ít giá trị

Policy `volatile-ttl` ưu tiên key có TTL còn lại ngắn trong tập được phép, vì theo trực giác key sắp hết hạn sẽ sớm tự biến mất.

```text
A: TTL 5 giây
B: TTL 500 giây
C: không có TTL

volatile-ttl:
  A/B là ứng viên
  C không là ứng viên
  A thường được ưu tiên trong những ứng viên xem xét
```

Nhưng TTL **không phản ánh giá trị kinh doanh**:

- Session sắp hết hạn vẫn có thể đang trong một thao tác xác nhận thanh toán.
- Cache sắp hết hạn có thể rất đắt để tính lại.
- Key có TTL dài có thể không bao giờ được đọc nữa.

Vì vậy `volatile-ttl` phù hợp hơn khi **thời hạn còn lại** có tương quan thực sự với khả năng tái sử dụng, chứ không phải lựa chọn mặc định tốt nhất.

### 12.1. Không suy Redis luôn lấy TTL nhỏ nhất toàn bộ keyspace

Redis dùng cấu trúc và cơ chế chọn ứng viên tối ưu cho performance, không cung cấp một sort toàn bộ key theo `PTTL` ở mỗi eviction. Kết quả giữa những lần chạy lab có thể khác nhau.

## 13. Nên chọn policy nào theo loại workload?

| Workload | Policy đáng xem xét | Vì sao | Cảnh báo |
| --- | --- | --- | --- |
| Cache thuần túy, có thể rebuild mọi key | `allkeys-lru` hoặc `allkeys-lfu` | Cho phép toàn bộ cache cạnh tranh bộ nhớ | Mọi key có thể mất, kể cả không TTL |
| Cache hot-set ổn định | `allkeys-lfu` | Có thể giữ key truy cập thường xuyên tốt hơn | Tuning decay và thay đổi pattern |
| Cache truy cập gần đây là quan trọng nhất | `allkeys-lru` | Phản ứng theo recency | Scan pollution |
| Workload key tương đối đồng đều | `allkeys-random` (cần benchmark) | Đơn giản, ít cần phân biệt heat | Có thể evict key hot bất ngờ |
| Redis chứa dữ liệu quan trọng không TTL + cache TTL | `volatile-lru` hoặc `volatile-lfu` | Bảo vệ key không TTL khỏi maxmemory eviction | Có thể OOM khi thiếu key TTL |
| Cache TTL chủ yếu để báo mức hữu ích còn lại | `volatile-ttl` | Đẩy key gần expiry đi trước | TTL không chắc phản ánh tần suất sử dụng |
| Hệ thống state không được tự xóa key | `noeviction` | Không tự evict key | Phải xử lý write OOM/capacity |
| Redis Streams giữ event phải xử lý | Thường `noeviction`/tách instance | Không muốn Redis tự xóa cả Stream key | Retention `XTRIM` và nguồn bền vững riêng |
| Rate limit/session/auth/lock | Phụ thuộc hợp đồng an toàn, thường **không dùng eviction tùy tiện** | Mất key có thể thay đổi quyết định quyền/nghiệp vụ | TTL không thay thế correctness |

**Không có policy tốt nhất cho mọi hệ thống.** Đôi khi lựa chọn đúng là **tách hai Redis deployments**: một dùng `allkeys-lfu` cho cache, một dùng `noeviction` cho state cần kiểm soát chặt.

## 14. Tại sao không nên trộn cache và dữ liệu cần giữ trong cùng instance?

Hãy xét hệ thống có:

```text
cache:product:*       có thể rebuild
inventory:sku:*       trạng thái tồn kho quan trọng
orders:events         Redis Stream chứa sự kiện cần consumer
session:auth:*        session ảnh hưởng quyền truy cập
```

Nếu đặt `allkeys-lru`, **mọi key** đều có thể bị xóa do memory pressure, kể cả inventory, Stream key hoặc session. Điều này rất nguy hiểm nếu ứng dụng không được thiết kế để các key đó biến mất.

Nếu đặt `volatile-lru` và quên TTL trên cache, cache không TTL có thể chiếm RAM đến mức những thao tác ghi mới thất bại.

Nếu đặt `noeviction`, cache không được thu hồi tự động, khiến các ghi nghiệp vụ quan trọng nhận lỗi khi RAM đầy.

### 14.1. Tách theo workload và rủi ro

```mermaid
flowchart LR
    APP["Java services"] --> C["Redis cache pool"]
    APP --> S["Redis state pool"]
    C --> CP["maxmemory + allkeys-lfu/lru"]
    S --> SP["capacity plan + noeviction"]
    C --> DB["DB/API là nguồn dữ liệu để rebuild"]
    S --> TR["Nguồn transaction/backup/đối soát"]
```

Đây là mô hình thiết kế, không phải khẳng định mọi ứng dụng đều cần hai cluster. Nhưng tách workload giúp có:

- Chính sách eviction riêng.
- SLO/RTO khác nhau, ít ảnh hưởng lẫn nhau.
- Giới hạn RAM, monitoring và phân quyền riêng.
- Khả năng scale hot cache mà không làm rủi ro state.

### 14.2. Redis DB number không phải cách tách maxmemory-policy

Trên Redis standalone, `SELECT 0` và `SELECT 1` là các logical databases của **cùng tiến trình**. Chúng **không có maxmemory-policy riêng cho từng DB**. Trong Redis Cluster, thông thường chỉ database `0` được hỗ trợ.

Không “bảo vệ” state bằng cách để ở DB1 và đặt cache ở DB0 rồi dùng `allkeys-lru`: eviction policy vận hành ở phạm vi Redis instance.

## 15. noeviction và OOM không giống mất dữ liệu do eviction

Trên Redis primary với policy `noeviction`, khi write trả OOM:

```text
SET critical:counter 1  -> có thể OOM nếu cần thêm memory
GET critical:counter    -> có thể đọc giá trị trước đó
DEL old:unused:key      -> có thể giải phóng bộ nhớ
```

Điều quan trọng là ứng dụng **không được báo thành công** khi lệnh ghi đã bị Redis từ chối.

### 15.1. Lỗi từng lệnh trong pipeline

```text
Pipeline:
  SET cache:k1 ...       -> success
  SET critical:k2 ...    -> OOM error
  GET cache:k1           -> success
```

Pipeline không transaction, nên OOM của một lệnh không tự rollback những lệnh đã chạy trước. Nếu client mất kết nối trong khi gửi batch, một số write chưa có reply có trạng thái **UNKNOWN**, khác với một Redis OOM error đã nhận.

### 15.2. Lỗi trong MULTI/EXEC và Lua

Không dùng Redis transaction/Lua để tự suy sẽ rollback mọi write nếu thiếu RAM. Redis không cung cấp rollback kiểu SQL cho lỗi runtime trong transaction hoặc script. Có thể cần:

- Kiểm tra điều kiện trước khi cập nhật.
- Giữ script ngắn, giới hạn đầu vào.
- Idempotency và cơ chế reconciliation.
- Nguồn sự thật có transaction cho nghiệp vụ cần bảo đảm mạnh.

**Eviction có thể tạo side effect trên các key khác** ngoài key đang được ghi. Đừng đặt giả định transaction ghi một key chỉ ảnh hưởng đúng key đó trong môi trường có áp lực bộ nhớ.

## 16. Redis Streams, consumer groups và evictions

Redis Streams có thể dùng như event log/hàng đợi, với entry IDs, consumer groups và trạng thái pending/ACK. Nếu toàn bộ Stream key bị evict bởi `allkeys-*`:

- Entries trong Stream đó có thể mất khỏi Redis dataset.
- Consumer group metadata gắn với key cũng có thể mất.
- Worker không thể dùng `XREADGROUP` để tự replay những entry đã bị xóa khỏi source.
- Một producer/consumer có thể quan sát key hoặc group không còn tồn tại như dự kiến.

Trong nghiệp vụ cần giữ sự kiện tới khi xử lý, **đừng dựa vào eviction policy để quyết định retention**.

Thay vào đó, thiết kế retention có chủ đích:

```redis
XADD jobs:events MAXLEN ~ 100000 * type CREATED id 42
```

`MAXLEN ~` giới hạn độ dài xấp xỉ để quản lý dung lượng Stream. Nhưng **trimming vẫn có thể xóa entry mà consumer chậm chưa xử lý**. Cần thống nhất retention, PEL, backlog, thời gian offline và nhu cầu replay; nếu cần không mất event, cân nhắc broker bền vững/transactional outbox.

### 16.1. TTL trên Stream làm nó eligible trong volatile-*

Nếu gọi:

```redis
EXPIRE jobs:events 3600
```

Stream trở thành ứng viên của `volatile-*`. Redis có thể evict **cả key Stream** trước khi TTL hết nếu áp lực RAM xuất hiện. Không gắn TTL cho một Stream quan trọng chỉ vì muốn “tự dọn” mà không xét hệ quả.

## 17. Session, rate limit, lock và tính đúng khi eviction

Một key không phải chỉ có giá trị cache; việc key bị mất có thể thay đổi **quyết định nghiệp vụ**.

| Mẫu sử dụng | Khi key bị evict bất ngờ | Điều cần cân nhắc |
| --- | --- | --- |
| Session đăng nhập | Người dùng bị đăng xuất sớm, hoặc logic fallback sai | Ràng buộc session/fail-safe |
| Rate-limit counter | Counter reset sớm, có thể vượt quota | Không dựa vào key dễ evict cho giới hạn an toàn |
| Idempotency marker | Retry cũ có thể thực thi lại | Retention marker đủ dài, nguồn durable |
| Lock key | Lock biến mất sớm, hai worker có thể cùng chạy | Cần fencing/idempotency, không coi Redis lock tuyệt đối |
| Inventory counter | Mất số lượng khả dụng | Nguồn transaction chính, không dùng allkeys tùy tiện |
| Config cache | Có thể đọc lại nguồn | Thường thích hợp cho cache eviction |

TTL hợp lệ **không** biến một lock/idempotency marker thành dữ liệu an toàn để Redis evict trước TTL. Nếu thuật toán correctness dựa vào key sống đủ thời gian, lựa chọn policy phải phản ánh ràng buộc đó.

### 17.1. Fail-open hay fail-closed

Với cache sản phẩm, lỗi Redis có thể chuyển sang đọc DB. Với rate limit bảo vệ API hoặc authorization, đọc lại từ nguồn hoặc từ chối tạm thời có thể an toàn hơn **cho phép tự do**.

Chính sách fail-open/fail-closed phải được quyết định bằng hợp đồng bảo mật và trải nghiệm sản phẩm, không do một khối `catch (Exception) { return true; }` tùy tiện.

## 18. Quan sát tình trạng bộ nhớ bằng INFO memory

Trên Redis được phép truy vấn:

```bash
redis-cli INFO memory
```

Các field thường hữu ích:

| Field | Cách diễn giải |
| --- | --- |
| `used_memory` | Bộ nhớ được Redis allocator hạch toán |
| `used_memory_human` | Bản định dạng dễ đọc |
| `used_memory_rss` | RSS theo OS |
| `used_memory_peak` | Đỉnh memory accounting đã quan sát |
| `used_memory_dataset` | Ước lượng phần dataset |
| `maxmemory` | Ngưỡng bộ nhớ cấu hình |
| `maxmemory_policy` | Policy đang áp dụng |
| `mem_not_counted_for_evict` | Phần memory không được tính trực tiếp để quyết định eviction theo thống kê |
| `allocator_frag_ratio` | Gợi ý tình trạng fragmentation của allocator |

**Không chỉ nhìn `used_memory_human` rồi kết luận đủ an toàn.** Một service có thể còn dataset headroom nhưng RSS hoặc cgroup memory đã gần giới hạn do buffers, fork và fragmentation.

### 18.1. Đọc cấu hình hiệu lực

```bash
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli CONFIG GET maxmemory-samples
redis-cli CONFIG GET lfu-log-factor
redis-cli CONFIG GET lfu-decay-time
```

Các lệnh trên có thể bị ACL/managed Redis hạn chế. Nếu có `NOPERM`, dùng metric từ công cụ quan sát/nhà cung cấp được cấp quyền thay vì tự nâng quyền.

### 18.2. MEMORY STATS và MEMORY USAGE

```bash
redis-cli MEMORY STATS
redis-cli MEMORY USAGE cache:product:42
```

`MEMORY STATS` cung cấp các thống kê memory khác theo phiên bản. `MEMORY USAGE` là công cụ điều tra một key, có thể tốn CPU khi đối tượng lớn; không chạy quét `MEMORY USAGE` hàng triệu key trên production theo vòng lặp không giới hạn.

## 19. INFO stats: phân biệt evicted_keys và expired_keys

```bash
redis-cli INFO stats
```

Đọc tối thiểu:

- `evicted_keys`: số key bị Redis thu hồi vì cơ chế memory eviction.
- `expired_keys`: số key bị loại vì hết hạn.
- `keyspace_hits` và `keyspace_misses`: số lần tra cứu key trúng/trượt ở mức Redis thống kê.
- Những trường liên quan request/error/rejected connections nếu phiên bản hỗ trợ.

### 19.1. Hit ratio và giới hạn diễn giải

Một chỉ số tham khảo:

\[
\text{Redis keyspace hit ratio} =
\frac{\text{keyspace\_hits}}
{\text{keyspace\_hits}+\text{keyspace\_misses}}
\]

Tính trên **delta trong một cửa sổ quan sát** thường hữu ích hơn đọc counter tích lũy từ lúc Redis chạy. Tuy nhiên đây **không** tự đồng nhất với cache hit ratio nghiệp vụ:

- Một request có thể gọi nhiều Redis commands.
- Một số key miss là bình thường, ví dụ `SET NX` hoặc kiểm tra idempotency.
- Client-side L1 cache có thể phục vụ hit trước khi request tới Redis.
- Redis keyspace stats là thống kê của server, không phải kết quả cache của từng API.

### 19.2. Hai kiểu biểu hiện rất khác nhau

```text
allkeys-lru:
  evicted_keys tăng mạnh
  keyspace_misses tăng
  DB backend QPS tăng

noeviction / volatile không còn key TTL:
  evicted_keys thấp hoặc đứng yên
  OOM errors tăng
  writes fail
```

Đừng chỉ cảnh báo khi `evicted_keys` cao. Với `noeviction`, bộ đếm eviction bằng 0 **có thể đi kèm outage do OOM**.

## 20. Keyspace notifications: nhìn thấy eviction nhưng không có replay

Nếu cần giám sát sự kiện key bị thu hồi, Redis có thể phát **keyspace notifications** khi được cấu hình.

Trong Redis **lab riêng**:

```bash
redis-cli CONFIG SET notify-keyspace-events Ee
```

Ký tự `E` bật dạng keyevent notifications, `e` liên quan evicted events. Trên kết nối subscriber riêng:

```bash
redis-cli SUBSCRIBE '__keyevent@0__:evicted'
```

Khi Redis evict key ở DB0, subscriber đang online có thể nhận tên key. Những thông báo này thuộc cơ chế Pub/Sub:

- **Không lưu bền và không replay** cho subscriber offline.
- Có overhead, cần đánh giá tải và quyền trước khi bật.
- Không phải bảng kiểm toán xác nhận key nào đã được mọi consumer xử lý.
- Trong Redis Cluster, phải xét node/DB0 tương ứng; không mặc định một subscription đơn theo dõi mọi primary.

Nếu cần lịch sử phục hồi hoặc audit, thu thập metric/log bền vững của ứng dụng thay vì chỉ dựa vào notifications.

## 21. Redis Cluster và replication: giới hạn theo node

Trong Redis Cluster, mỗi primary chịu trách nhiệm những hash slots riêng và có memory pressure **của node đó**. Một Cluster có tổng RAM rất lớn vẫn có thể gặp lỗi/evictions trên **một hot primary**.

```text
Primary A: nhiều key hot ở slot tập trung -> gần maxmemory
Primary B: còn nhiều RAM trống
Primary C: còn nhiều RAM trống
```

`allkeys-lru` không tự chuyển Redis key của primary A sang RAM của B để né eviction. Muốn thay đổi phân bố, cần thiết kế hash tags và **resharding/scale** đúng quy trình.

### 21.1. Eviction ảnh hưởng key trong slot

Nếu một key thuộc slot do primary A sở hữu bị evict, key đó biến mất khỏi dataset của primary A. Trạng thái xóa được truyền qua replication theo cơ chế Redis; replica không phải một cache dự phòng để tự phục hồi key vừa bị evict.

Không dựa vào Redis replicas như **bản backup immutable của key bị allkeys-lru đuổi**.

### 21.2. Replica và maxmemory

Redis replicas có thể được cấu hình để **không tự áp dụng eviction theo maxmemory** như primary trong chế độ replica; lựa chọn như `replica-ignore-maxmemory` cần được hiểu theo phiên bản và deployment.

Lý do là tránh để replica tự quyết định xóa key khác primary, gây lệch dataset. Nhưng điều đó cũng có nghĩa **replica vẫn có thể dùng nhiều RAM/RSS**, phải được capacity planning và giám sát riêng. Không giả định replica là một bản sao có memory cap tuyệt đối.

### 21.3. Failover không làm dữ liệu đã evict tự quay lại

Nếu một key cache bị eviction trên primary và sự thay đổi đã được nhân bản, replica được thăng cấp không tự khôi phục key từ quá khứ. Nếu quá trình failover làm một số ghi gần đây không được đồng bộ, dataset có thể khác nhau do replication lag; đó là vấn đề **durability/consistency** riêng, không phải “eviction rollback”.

### 21.4. Hash tags và hot slots

Nếu hàng triệu key cache dùng cùng `{tenant-global}`, chúng bị tập trung vào một slot/primary. Dù tổng Cluster còn RAM, primary đó vẫn chịu evictions hoặc OOM. Hãy chọn tag theo aggregate hợp lý và đo heat/load per slot.

## 22. Persistence: eviction không thay thế retention hoặc backup

RDB và AOF được dùng để xây lại dataset theo trạng thái đã lưu. Nếu Redis đã evict một key và trạng thái xóa được phản ánh trong persistence, **không thể kỳ vọng restart tự mang key đó trở lại**.

### 22.1. RDB và AOF có giải quyết hết nguy cơ mất key không?

Không. Persistence không tạo bản sao lịch sử không thể thay đổi:

- Snapshot mới có thể không còn key đã bị evict.
- AOF có thể ghi lại tác động xóa hoặc sau rewrite biểu diễn dataset đã thiếu key.
- Backup cũ có thể chứa giá trị trước eviction, nhưng restore cả instance về mốc cũ có rủi ro làm mất các thay đổi hợp lệ mới hơn.

**Cache nên có cách rebuild.** State nghiệp vụ cần phương án backup/restore và source of truth độc lập phù hợp, không dựa vào policy như một bảo đảm bền vững.

### 22.2. Fork copy-on-write cần RAM bổ sung

Khi Redis thực hiện `BGSAVE` hoặc `BGREWRITEAOF`, copy-on-write có thể tăng nhu cầu RAM trong giai đoạn dataset đang thay đổi. `maxmemory` không bảo đảm chặn mọi page copy của OS. Nếu container thiếu headroom, process có thể bị OOM killer dù policy đã evict key.

Vì vậy cần giám sát **used_memory, RSS, cgroup usage, fork/COW memory và I/O** cùng nhau.

## 23. Java/Spring Data Redis: xử lý cache miss và OOM

Ứng dụng Java thường truy cập Redis qua Lettuce, Jedis hoặc Spring Data Redis. Với một cache **có thể rebuild**, code nên xem cache miss là tình huống bình thường. Redis OOM **không giống cache miss**: đó là lỗi operation Redis, cần phân loại.

### 23.1. Ví dụ cache sản phẩm có TTL

```java
import java.time.Duration;
import java.util.Optional;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ProductCache {
    private final StringRedisTemplate redis;

    public ProductCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public Optional<String> readCachedProduct(String productId) {
        String key = cacheKey(productId);
        return Optional.ofNullable(redis.opsForValue().get(key));
    }

    public boolean tryCacheProduct(String productId, String json) {
        try {
            redis.opsForValue().set(
                cacheKey(productId), json, Duration.ofMinutes(5));
            return true;
        } catch (DataAccessException ex) {
            // Cache write là tối ưu hóa: báo metric/cache degraded;
            // KHÔNG nói business transaction đã thất bại chỉ vì cache write.
            return false;
        }
    }

    private String cacheKey(String id) {
        if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid product ID");
        }
        return "cache:product:" + id;
    }
}
```

**Giới hạn của ví dụ:**

- Nó thể hiện trường hợp cache là tối ưu hóa, không phải nguồn sự thật. Service phải tải giá trị thật từ DB/API khi cache miss và xác định riêng hành vi khi đọc Redis lỗi.
- `DataAccessException` có thể gói Redis OOM, lỗi mạng, permission hoặc tình huống khác; **không gom chúng thành cùng một nguyên nhân trong logs/metrics**.
- Không log payload JSON chứa PII hoặc exception có credentials.
- Không tự động retry vô hạn khi policy là `noeviction` và RAM vẫn đầy.
- TTL 5 phút không bảo đảm key sống 5 phút nếu `allkeys-*` hoặc `volatile-*` được bật.

### 23.2. Với dữ liệu nghiệp vụ quan trọng, đừng bỏ qua OOM

```java
// SAI với dữ liệu quan trọng:
try {
    redis.opsForValue().set("inventory:sku9", "20");
} catch (DataAccessException ex) {
    // Swallow: API vẫn trả SUCCESS dù Redis từ chối ghi.
}
```

Nếu Redis đang là nguồn trạng thái quan trọng, lỗi ghi phải đi qua policy nghiệp vụ: từ chối, đối soát, retry có điều kiện, hoặc sử dụng DB transaction chính. Không được coi lỗi memory là một cache miss để bỏ qua.

### 23.3. Timeout không đồng nghĩa OOM

Nếu Redis **trả Error Reply OOM**, ứng dụng biết command đó bị Redis từ chối theo ngữ nghĩa lệnh. Nếu client **timeout sau khi gửi lệnh**, outcome có thể **không chắc chắn** dù Redis đã thực thi. Phân loại riêng:

```text
CONFIRMED_SUCCESS
CONFIRMED_OOM_ERROR
CONFIRMED_OTHER_REDIS_ERROR
UNKNOWN_NETWORK_OUTCOME
```

Với `INCR`, `LPUSH` hoặc `XADD`, không retry mù khi outcome UNKNOWN; cần idempotency/operation ID.

## 24. Lab cô lập: quan sát noeviction, allkeys và volatile

Lab sử dụng Redis riêng, **không cần chạy script/Gradle/Python hoặc tạo file dự án mới**. Chỉ dùng trên máy được phép có Docker và Redis CLI. Các cổng/tên container là ví dụ để tránh nhầm production.

### 24.1. Khởi động Redis thử nghiệm giới hạn RAM

```bash
docker run -d --name redis-memory-lab \
  -p 127.0.0.1:16379:6379 \
  redis:7.4 redis-server \
    --save "" \
    --appendonly no \
    --maxmemory 16mb \
    --maxmemory-policy allkeys-lru
```

Image `redis:7.4` chỉ là ví dụ Redis 7.x, **không phải khẳng định phiên bản mới nhất**. Redis lab tắt RDB/AOF, vì vậy restart có thể làm mất dữ liệu thử; hoàn toàn không phù hợp với production quan trọng.

Kiểm tra:

```bash
redis-cli -p 16379 PING
redis-cli -p 16379 CONFIG GET maxmemory
redis-cli -p 16379 CONFIG GET maxmemory-policy
redis-cli -p 16379 INFO memory
```

### 24.2. Chuyển policy trong lab

```bash
redis-cli -p 16379 CONFIG SET maxmemory-policy allkeys-lru
redis-cli -p 16379 CONFIG GET maxmemory-policy
```

Lệnh `CONFIG SET` ở đây **chỉ được phép trên Redis lab riêng**. Trong production, thay đổi policy có thể làm **toàn bộ cache hoặc state bắt đầu bị thu hồi** và tác động tức thì đến mọi service. Thay đổi runtime cũng không tự bảo đảm giữ nguyên qua lần restart deployment.

### 24.3. Nạp nhiều key có TTL để tạo memory pressure

Ví dụ dùng **Bash** trên máy lab (không chạy bên trong dự án):

```bash
payload=$(head -c 4096 /dev/zero | tr '\0' 'x')

for i in $(seq 1 5000); do
  redis-cli -p 16379 SET "lab:mem:004:cache:$i" "$payload" EX 600 > /dev/null
done

redis-cli -p 16379 INFO memory
redis-cli -p 16379 INFO stats
```

Nhiều key xấp xỉ 4 KB có thể vượt 16 MB khi tính thêm metadata, nên Redis có thể bắt đầu evict. **Con số key còn tồn tại và nạn nhân không cố định** vì policy xấp xỉ, overhead, client/Redis version và thời điểm chạy.

Nếu máy không dùng Bash hoặc `head`/`tr`, hãy dùng một ứng dụng Redis client nhỏ tạo payload có kích thước tương đương, không cần làm thay đổi file của module.

### 24.4. So sánh allkeys-lru và allkeys-lfu

Trong lab, lần lượt:

```bash
redis-cli -p 16379 CONFIG SET maxmemory-policy allkeys-lru
redis-cli -p 16379 INFO stats
redis-cli -p 16379 CONFIG SET maxmemory-policy allkeys-lfu
redis-cli -p 16379 INFO stats
```

**Để có phép so sánh có ý nghĩa**, chạy cùng một workload đọc/ghi trên **các dataset ban đầu tương đương**, đo delta `evicted_keys`, keyspace hits/misses, latency và DB fallback QPS. Chỉ đổi policy giữa một dataset đã nóng sẵn **không phải benchmark công bằng** vì metadata usage/counters và trạng thái cache khác nhau.

### 24.5. Chứng minh volatile chỉ chọn key có TTL

Trên Redis lab sạch hoặc đã reset có kiểm soát, tạo key không TTL:

```bash
redis-cli -p 16379 CONFIG SET maxmemory-policy volatile-lru
redis-cli -p 16379 SET lab:mem:004:permanent important
redis-cli -p 16379 SET lab:mem:004:temporary temporary EX 600
redis-cli -p 16379 TTL lab:mem:004:permanent
redis-cli -p 16379 TTL lab:mem:004:temporary
```

Tạo áp lực bộ nhớ bằng nhiều key có TTL như mục 24.3. Trong điều kiện không có thao tác xóa/expire khác, key `permanent` **không được chọn bởi volatile eviction**, còn những key `temporary` có expiration là ứng viên.

Để thấy giới hạn, cần một lab có **nhiều key không TTL chiếm phần lớn maxmemory** và rất ít key TTL. Sau khi những key TTL có thể evict đều hết, một write cần memory có thể báo OOM.

**Cảnh báo:** không dùng ví dụ này để cố làm Redis production hết bộ nhớ; chỉ chạy trong instance cô lập.

### 24.6. Quan sát OOM với noeviction

Trên dataset thử nghiệm riêng, bật:

```bash
redis-cli -p 16379 CONFIG SET maxmemory-policy noeviction
redis-cli -p 16379 INFO memory
```

Nếu đã chạm giới hạn, thử ghi một key đủ lớn:

```bash
redis-cli -p 16379 SET lab:mem:004:new "$payload"
```

Redis có thể trả `OOM command not allowed when used memory > 'maxmemory'`. Nếu dataset chưa đủ lớn, lệnh vẫn thành công; đó **không phải bug của noeviction**. Không hạ `maxmemory` xuống mức quá nhỏ để làm thử trên một instance đang chia sẻ với ứng dụng khác.

### 24.7. Reset dữ liệu giữa các bài

Vì lab chạy với `--save ""` và `--appendonly no`, có thể dừng/restart container lab để tạo trạng thái sạch **nếu xác minh container này là môi trường thử riêng**:

```bash
docker restart redis-memory-lab
```

Không được suy restart Redis production sẽ xóa toàn bộ dữ liệu; điều này ở lab là do **cố tình tắt persistence**. Không dùng `FLUSHALL`/`FLUSHDB` trên Redis dùng chung để làm sạch.

### 24.8. Dọn container

```bash
docker stop redis-memory-lab
docker rm redis-memory-lab
```

Chỉ dọn container tên `redis-memory-lab` mà bạn đã tạo và xác minh không phục vụ dữ liệu ngoài phạm vi thực hành.

## 25. Thiết kế benchmark và cách đọc kết quả

Một benchmark đáng tin nên cố định:

1. Phiên bản Redis, allocator, cấu hình `maxmemory` và giới hạn cgroup.
2. Số lượng key, phân bố kích thước value, số key có TTL/không TTL.
3. Distribution của request, ví dụ uniform hay Zipfian/hot set.
4. Tỷ lệ GET/SET/DEL/EXPIRE và kích thước reply.
5. Client concurrency, network RTT và read/write path.
6. Có hay không RDB/AOF background work, replication, Cluster.
7. Thời gian warmup và cửa sổ đo riêng.

### 25.1. Bảng ghi nhận cho mỗi policy

| Chỉ số | allkeys-lru | allkeys-lfu | volatile-lru | noeviction |
| --- | --- | --- | --- | --- |
| Memory used/RSS | Đo | Đo | Đo | Đo |
| Evicted keys/s | Đo | Đo | Đo | Kỳ vọng không do maxmemory eviction |
| Expired keys/s | Đo | Đo | Đo | Đo |
| Redis keyspace hit ratio | Đo | Đo | Đo | Đo |
| Backend DB QPS | Đo | Đo | Đo | Đo |
| OOM errors/s | Đo | Đo | Đo | Đo |
| Request p95/p99 | Đo | Đo | Đo | Đo |
| CPU/cgroup memory | Đo | Đo | Đo | Đo |

Không điền số đo giả định rồi gọi đó là kết quả thực nghiệm. Với `noeviction`, throughput có thể trông tốt cho request đọc **đến khi ghi bắt đầu thất bại**; phải đo cả tỷ lệ lỗi.

### 25.2. “Eviction rate cao” có phải luôn xấu?

Không nhất thiết. Trong cache thuần túy có giới hạn RAM, eviction là hành vi **được thiết kế**. Vấn đề là eviction có đẩy ra **key đắt để rebuild hoặc key hot** đến mức hit ratio và latency nghiệp vụ vượt SLO hay không.

Ngược lại, eviction bằng 0 trong instance `noeviction` có thể đi cùng lỗi OOM nghiêm trọng. Phải đặt metric trong ngữ cảnh policy và mục đích sử dụng Redis.

## 26. Runbook khi Redis tăng memory hoặc trả OOM

Nếu một dịch vụ Java bắt đầu gặp lỗi memory:

1. **Xác minh endpoint:** Redis standalone, primary/replica hay Cluster shard nào? Có nhầm môi trường không?
2. **Đọc policy và maxmemory:** `CONFIG GET maxmemory`, `CONFIG GET maxmemory-policy` bằng account được phép.
3. **Đo memory thực:** `INFO memory`, used vs RSS, buffers, fragmentation, peak, giới hạn container/host.
4. **Đọc stats:** delta `evicted_keys`, `expired_keys`, hit/miss, OOM command errors trong logs/metrics.
5. **Đánh giá eligible keys:** nếu `volatile-*`, tỷ lệ key có TTL đã đúng thiết kế chưa? Có cache không TTL bị bỏ quên không?
6. **Xem workload:** value rất lớn, key cardinality tăng, pipeline output buffer, Pub/Sub slow client, Streams/backlog, Lua hoặc module index.
7. **Kiểm tra persistence:** có fork/COW tăng RSS, AOF rewrite, RDB snapshot đồng thời không?
8. **Đánh giá scope dữ liệu:** cache rebuild được hay state không được phép mất? Không đổi policy trước khi trả lời.
9. **Giảm tải có kiểm soát:** backpressure, giới hạn concurrency, cache admission, TTL, compaction/trimming hợp đồng.
10. **Capacity/architecture:** tăng RAM, phân tán hot keys, shard lại, tách cache với state hoặc rebuild cache từ nguồn.
11. **Kiểm thử lại:** staging với cùng traffic shape và memory cap, theo dõi p95/p99, hit rate và OOM rate.
12. **Lưu runbook:** nguyên nhân, thời điểm bắt đầu, thay đổi policy/capacity và hướng phục hồi.

### 26.1. Không chữa OOM bằng FLUSHALL

`FLUSHALL` xóa toàn bộ dữ liệu Redis trong phạm vi command, có thể gây mất state nghiệp vụ. Nó không phải biện pháp xử lý mặc định cho production OOM. Thay vào đó xác định **namespace/cache keys có quyền thu hồi**, chính sách TTL và source để rebuild.

### 26.2. Không tự tăng maxmemory bằng đúng RAM host

Nếu nguyên nhân là copy-on-write, client buffers hoặc fragmentation, tăng `maxmemory` có thể làm Redis tiến gần cgroup/OS OOM killer hơn. Cần đo và giữ headroom.

## 27. Những hiểu nhầm phổ biến

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “noeviction nghĩa Redis không bao giờ xóa key.” | TTL expiration, DEL và thao tác khác vẫn có thể xóa |
| “noeviction nghĩa mọi ghi luôn thành công.” | Một số ghi có thể bị từ chối vì OOM |
| “allkeys chỉ evict key có TTL.” | `allkeys-*` có thể evict **mọi key** |
| “volatile nghĩa key chưa được fsync.” | `volatile-*` nghĩa key **đã đặt expiration** |
| “Key bắt đầu cache: luôn eligible cho volatile.” | Tên key không quyết định; cần TTL |
| “Key không TTL không bao giờ bị xóa.” | `allkeys-*` có thể thu hồi key không TTL |
| “Có TTL 10 phút thì Redis phải giữ ít nhất 10 phút.” | Eviction có thể loại key trước hạn |
| “volatile-lru đủ candidates ngay cả khi toàn bộ key không TTL.” | Không có candidate thì có thể OOM |
| “volatile-ttl luôn chọn key có TTL thấp nhất toàn DB.” | Selection có sampling/điều kiện thực tế |
| “allkeys-ttl là policy mặc định của Redis.” | Không thuộc 8 policy chuẩn |
| “LRU của Redis là danh sách LRU tuyệt đối.” | Redis dùng xấp xỉ LRU |
| “LFU lưu tổng số GET chính xác.” | LFU dùng counter xấp xỉ và decay |
| “LFU luôn tốt hơn LRU.” | Phụ thuộc distribution của workload |
| “maxmemory là hard cap của RSS.” | Buffer, fragmentation, fork/COW vẫn có thể làm RSS cao |
| “used_memory và used_memory_rss phải bằng nhau.” | Là các số đo khác bản chất |
| “evicted_keys=0 chứng minh không có memory issue.” | noeviction có thể tạo OOM hàng loạt |
| “expired_keys và evicted_keys là cùng một chỉ số.” | Expiration và eviction có trigger khác |
| “Redis Cluster tự chuyển key khỏi shard đầy sang shard rảnh.” | Phải phân bố slot/reshard theo quy trình |
| “Replica là backup cho key đã bị evict.” | Xóa key được phản ánh qua replication |
| “Bật AOF ngăn cache key bị evict.” | Persistence không tắt eviction |
| “XTRIM thay thế hoàn toàn bảo đảm xử lý Stream.” | Trimming vẫn có thể làm mất entry chưa được xử lý |
| “Cache OOM có thể bỏ qua ngay cả với inventory.” | Cần phân loại dữ liệu quan trọng và cache |
| “Bắt mọi Redis exception rồi retry INCR là an toàn.” | Timeout có outcome UNKNOWN; có thể tăng hai lần |
| “Đổi policy bằng CONFIG SET trên một DB riêng.” | Policy ở phạm vi Redis instance |
| “Keyspace notifications là audit log bền vững.” | Pub/Sub không replay |
| “Tăng maxmemory tới sát RAM host luôn an toàn.” | Cần headroom cho OS, buffers và fork |

## 28. Câu hỏi tự kiểm tra và tình huống thiết kế

1. Redis giữ những nhóm dữ liệu nào trong RAM ngoài payload của String/Hash?
2. `maxmemory` khác RSS và container memory limit thế nào?
3. Phân biệt expiration và eviction bằng hai ví dụ có TTL.
4. Viết tên đầy đủ **8 chính sách** của Redis. Có chính sách `allkeys-ttl` không?
5. `noeviction` làm gì khi bộ nhớ bị vượt? Lệnh đọc/xóa có nhất thiết bị chặn không?
6. `allkeys-lru` và `volatile-lru` khác nhau ở **tập key ứng viên** thế nào?
7. `allkeys-lfu` khác `allkeys-lru` ở ý tưởng xếp hạng victim ra sao?
8. Vì sao Redis LRU/LFU được gọi là approximate?
9. `allkeys-random` có bảo đảm giữ những key hot không?
10. `volatile-ttl` có ưu tiên key gần hết hạn không? Có bảo đảm chọn TTL nhỏ nhất toàn DB không?
11. Một key `cache:product:42` không có TTL có eligible dưới `volatile-lfu` không?
12. Nếu gọi `PERSIST` trên key có TTL, điều gì thay đổi dưới `volatile-*`?
13. Redis có 90% RAM bị chiếm bởi key không TTL và policy `volatile-random`: chuyện gì xảy ra khi các key TTL đã bị evict hết?
14. Khi nào `allkeys-lfu` đáng benchmark hơn `allkeys-lru`?
15. `lfu-decay-time` và `lfu-log-factor` ảnh hưởng metadata theo ý nghĩa gì?
16. `maxmemory-samples` liên quan đến lựa chọn victim thế nào và vì sao cần benchmark?
17. Vì sao `OBJECT FREQ` không tương đương số GET chính xác?
18. Một Redis cache có `evicted_keys` cao nhưng p99 và DB QPS ổn: có nhất thiết là sự cố không?
19. Một Redis `noeviction` có `evicted_keys=0` nhưng hàng nghìn OOM: kết luận ra sao?
20. Chỉ ra `INFO memory` và `INFO stats` dùng để đọc những field nào.
21. Vì sao tăng `maxmemory` lên đúng giới hạn RAM Docker có thể làm process bị OOM killer?
22. Khi Redis tạo RDB/AOF rewrite, copy-on-write ảnh hưởng headroom thế nào?
23. Nếu một Stream key bị evict, consumer group và pending state có được tự phục hồi không?
24. Session và idempotency marker có thích hợp làm key eligible eviction khi chưa hết TTL không?
25. Tại sao không được trộn inventory và cache tự thu hồi trong cùng instance `allkeys-lru` nếu inventory là state quan trọng?
26. Đặt cache ở Redis DB0, state ở DB1 có tạo maxmemory-policy riêng không?
27. Mô tả phương án tách cache instance và state instance cùng SLO khác nhau.
28. Trong Java, vì sao Redis OOM khác cache miss và khác network timeout?
29. Vì sao retry `INCR` sau timeout có thể gây duplicate mặc dù policy là `noeviction`?
30. Redis Cluster có một primary dùng RAM cao, primary khác còn RAM trống: allkeys-lru có tự di chuyển key không?
31. `replica-ignore-maxmemory` có thể ảnh hưởng memory behavior của replica ra sao?
32. Vì sao Redis Keyspace notification không phải nguồn audit bền vững?
33. Thiết kế lab chứng minh một key không TTL không bị chọn bởi `volatile-lru` nhưng có thể bị chọn bởi `allkeys-lru`.
34. Thiết kế bảng benchmark so sánh allkeys-lru, allkeys-lfu, volatile-lfu và noeviction dưới cùng traffic shape.
35. Một nhóm cho rằng “tăng maxmemory không giới hạn sẽ sửa hết OOM”. Hãy nêu ít nhất bốn rủi ro.
36. Thiết kế runbook khi Redis cache bắt đầu gây DB fallback QPS tăng đột ngột.
37. Nếu policy `volatile-ttl`, hãy giải thích tại sao key cache tốn công tính lại vẫn có thể bị evict trước key ít hữu ích.
38. Với rate limiter bảo vệ đăng nhập, nguy cơ gì xảy ra khi counter bị evict sớm? Đề xuất policy/kiến trúc an toàn.
39. Một OOM trong transaction Redis có rollback toàn bộ các lệnh đã chạy không? Vì sao cần reconciliation?
40. Đề xuất tiêu chí chọn eviction policy cho hệ thống có Redis Streams, cache sản phẩm và trạng thái giỏ hàng.

**Ghi nhớ:** `maxmemory-policy` xác định Redis **có chọn key để thu hồi hay không**, **tập key nào được chọn** và **cách ưu tiên victim**. `noeviction` giữ key khỏi **maxmemory eviction** nhưng có thể làm lệnh ghi OOM; `allkeys-lru/lfu/random` cho phép thu hồi **mọi key**, kể cả key không TTL; `volatile-lru/lfu/random/ttl` chỉ chọn key **đã có expiration**, và nếu không còn ứng viên Redis có thể lại trả OOM. LRU/LFU của Redis là **xấp xỉ**; TTL expiration khác eviction và TTL không bảo đảm key sống đủ thời lượng. Hãy chọn policy theo khả năng **xây dựng lại dữ liệu và hậu quả mất key**, đo `used_memory`/RSS, `evicted_keys`/`expired_keys`, hit/miss, OOM và p95/p99. Trong Redis Cluster, cân nhắc memory **theo primary/shard**; với Java, phân loại Redis OOM, cache miss và timeout/UNKNOWN. Nếu cache có thể evict nhưng dữ liệu nghiệp vụ không thể mất, **tách workload/policy** thường an toàn hơn cố tìm một cấu hình chung cho mọi key.
